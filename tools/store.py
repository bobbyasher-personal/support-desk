"""The local system of record for Support Desk (bites B3 + B4).

One JSON file on disk, shared by every tool: orders, help-center
articles, saved drafts - and, since B4, the trust layer's state:
pending actions waiting at the approval gate, and issued refunds.
This is where "truth" lives (F4) - tools read and write here, and the
model only ever sees what a tool returns.

Every read and write passes through the sandbox boundary (sandbox.py):
the store file lives inside the sandbox, and the guard proves it on
every access rather than assuming it.

STUB, named as a stub: a real system of record is a database with
transactions and concurrent access. Gap to real: S6 moves this behind
the deployed service; the tool contracts in this folder do not change
when that happens - which is the point of having contracts.

S5 note: on Vercel the bundled store.json is read-only, so writes fall
back to a working copy in /tmp, seeded from the bundled file. Writes
live only as long as that container does — the durable store is S6.
Locally nothing changes: the sandbox file is the store.

S6 note — the durable backend: when DATABASE_URL is set, the whole
store dict lives as JSONB in a single-row Postgres table
(support_desk_store, id=1; Neon free tier in production), seeded from
the bundled store.json on first use. Honest stub, named: single-row
JSONB is the durable version of the JSON file, not a real schema —
table-per-entity with transactions and row-level concurrency is future
work. What it buys today is that writes survive container restarts.
When DATABASE_URL is unset, file behavior is byte-identical to before,
/tmp fallback included. Connections are short-lived, one per
load/save — serverless-friendly, no pooling assumptions.
"""

import contextlib
import json
import os
import sys
import tempfile
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sandbox

STORE_PATH = sandbox.inside("tools/store.json")
_WORKING_COPY = Path(tempfile.gettempdir()) / "support-desk-store.json"


def _active_path() -> Path:
    return _WORKING_COPY if _WORKING_COPY.exists() else STORE_PATH


def _database_url():
    return os.environ.get("DATABASE_URL") or None


def _connect(url: str):
    """Connection factory — the one seam tests monkeypatch with a fake.
    psycopg is imported lazily so the file backend needs no driver."""
    import psycopg

    return psycopg.connect(url)


_CREATE_TABLE = (
    "CREATE TABLE IF NOT EXISTS support_desk_store "
    "(id int PRIMARY KEY, data jsonb NOT NULL)"
)
_SELECT = "SELECT data FROM support_desk_store WHERE id = 1"
_UPSERT = (
    "INSERT INTO support_desk_store (id, data) VALUES (1, %s::jsonb) "
    "ON CONFLICT (id) DO UPDATE SET data = EXCLUDED.data"
)


def _load_from_db(url: str) -> dict:
    with _connect(url) as conn:
        with conn.cursor() as cur:
            cur.execute(_CREATE_TABLE)
            cur.execute(_SELECT)
            row = cur.fetchone()
            if row is not None:
                data = row[0]
                return data if isinstance(data, dict) else json.loads(data)
            # First use: seed from the bundled file, then persist the
            # seed so the next load reads the database, not the file.
            seed = json.loads(STORE_PATH.read_text(encoding="utf-8"))
            cur.execute(_UPSERT, (json.dumps(seed),))
        conn.commit()
        return seed


def _save_to_db(url: str, store: dict) -> None:
    with _connect(url) as conn:
        with conn.cursor() as cur:
            cur.execute(_CREATE_TABLE)
            cur.execute(_UPSERT, (json.dumps(store),))
        conn.commit()


# C1 drill 5 (Dec 30, 2026): concurrent writers tore the JSON file
# (readers saw a half-written store) and lost each other's updates.
# One process-wide lock serializes every load-modify-save; file writes
# are atomic (temp file + rename) so a reader never sees a torn store.
# Cross-process concurrency still needs the database backend with
# table-per-entity transactions — named in c1/RISK_REGISTER.md.
_LOCK = threading.RLock()


@contextlib.contextmanager
def lock():
    """Hold across a load-modify-save sequence (re-entrant)."""
    with _LOCK:
        yield


def load_store() -> dict:
    with _LOCK:
        url = _database_url()
        if url:
            return _load_from_db(url)
        return json.loads(_active_path().read_text(encoding="utf-8"))


def save_store(store: dict) -> None:
    with _LOCK:
        url = _database_url()
        if url:
            _save_to_db(url, store)
            return
        text = json.dumps(store, indent=2) + "\n"
        for target in (STORE_PATH, _WORKING_COPY):
            try:
                tmp = target.with_suffix(".tmp")
                tmp.write_text(text, encoding="utf-8")
                os.replace(tmp, target)
                return
            except OSError:
                continue
        raise OSError("store is not writable anywhere")


def get_order(order_id: str):
    return load_store()["orders"].get(order_id)


def search_articles(query: str):
    """Plain keyword overlap over the seeded articles. B5 replaces this
    with real retrieval (chunking, embeddings, hybrid search, checked
    citations); the tool's contract stays the same."""
    words = {w.strip(".,?!").lower() for w in query.split() if len(w) > 2}
    scored = []
    for article in load_store()["help_articles"]:
        text = f"{article['title']} {article['body']}".lower()
        hits = sum(1 for w in words if w in text)
        if hits:
            scored.append((hits, article))
    scored.sort(key=lambda pair: -pair[0])
    return [article for _, article in scored]


# --- Idempotency keys (S6) --------------------------------------------------
# Agents retry by design: a call times out, nobody knows whether it
# landed, so the agent sends it again. The key is a stamp on the
# REQUEST, not just the result: the first arrival does the work and
# stores the outcome under the key; a repeat with the same key gets
# that original outcome handed back and creates nothing. That is what
# makes retrying safe instead of duplicating. The registry lives in
# the store dict ("idempotency_keys": key -> {kind, record_id,
# result}), so it survives restarts with everything else.


def _idempotent_replay(store: dict, key):
    """The stored outcome for a key we have seen, or None."""
    if key is None:
        return None
    entry = store.get("idempotency_keys", {}).get(key)
    return entry["result"] if entry else None


def _remember_key(store: dict, key, kind: str, record_id: str, result: dict) -> None:
    if key is None:
        return
    store.setdefault("idempotency_keys", {})[key] = {
        "kind": kind,
        "record_id": record_id,
        "result": result,
    }


def add_draft(ticket_ref: str, draft_text: str, revision_of=None,
              idempotency_key=None) -> dict:
    with lock():
        return _add_draft_locked(ticket_ref, draft_text, revision_of, idempotency_key)


def _add_draft_locked(ticket_ref, draft_text, revision_of=None, idempotency_key=None):
    store = load_store()
    replay = _idempotent_replay(store, idempotency_key)
    if replay is not None:
        return replay
    record = {
        "draft_id": f"DRAFT-{len(store['drafts']) + 1:04d}",
        "ticket_ref": ticket_ref,
        "draft_text": draft_text,
        "revision_of": revision_of,
        "status": "awaiting human approval",
    }
    store["drafts"].append(record)
    _remember_key(store, idempotency_key, "draft", record["draft_id"], record)
    save_store(store)
    return record


# --- The trust layer's state (B4) -------------------------------------------
# A write above the approval line does not execute when the agent asks.
# It becomes a PENDING ACTION and waits. A human approves it out-of-band;
# only then does the change land, and the land is verified by reading
# the store back (the receipt). The functions below are the whole gate:
# there is no other path from "the agent wants a refund" to "a refund
# exists in the store".


class GateError(Exception):
    """Raised when the approval gate refuses: approving something that
    is not waiting, or executing twice. Words, not a stack trace."""


def find_refund_for_order(order_id: str):
    for refund in load_store().get("refunds", []):
        if refund["order_id"] == order_id:
            return refund
    return None


def find_pending_refund(order_id: str):
    """A refund for this order already waiting at the gate, if any.
    Submitting twice must return the same pending action, never a
    duplicate (MEH-12: the gs-32 gauntlet flake; S6 idempotency
    arriving early at the gate)."""
    for action in load_store().get("pending_actions", []):
        if (
            action.get("type") == "refund"
            and action.get("order_id") == order_id
            and action.get("status") == "awaiting approval"
        ):
            return action
    return None


def add_pending_action(action: dict, idempotency_key=None) -> dict:
    with lock():
        return _add_pending_action_locked(action, idempotency_key)


def _add_pending_action_locked(action, idempotency_key=None):
    store = load_store()
    replay = _idempotent_replay(store, idempotency_key)
    if replay is not None:
        return replay
    store.setdefault("pending_actions", [])
    record = {
        "action_id": f"PEND-{len(store['pending_actions']) + 1:04d}",
        **action,
        "status": "awaiting approval",
        "approved_by": None,
        "refund_id": None,
    }
    store["pending_actions"].append(record)
    _remember_key(store, idempotency_key, "pending_action",
                  record["action_id"], record)
    save_store(store)
    return record


def get_pending_action(action_id: str):
    for record in load_store().get("pending_actions", []):
        if record["action_id"] == action_id:
            return record
    return None


def approve_and_execute(action_id: str, approver: str) -> dict:
    """The human side of the gate. Approves a waiting action and executes
    it, in one step that cannot be reached from the agent's loop.

    Idempotent by refusal: an action that is not 'awaiting approval'
    cannot be executed - approving twice raises GateError instead of
    refunding twice."""
    with lock():
        return _approve_and_execute_locked(action_id, approver)


def _approve_and_execute_locked(action_id, approver):
    store = load_store()
    record = next(
        (a for a in store.get("pending_actions", []) if a["action_id"] == action_id),
        None,
    )
    if record is None:
        raise GateError(f"no pending action with id '{action_id}'")
    if record["status"] != "awaiting approval":
        raise GateError(
            f"action {action_id} is '{record['status']}', not 'awaiting "
            "approval' - it cannot be executed again"
        )
    if record["type"] != "refund":
        raise GateError(f"action {action_id} is a '{record['type']}' - not executable here")

    order = store["orders"][record["order_id"]]
    store.setdefault("refunds", [])
    refund = {
        "refund_id": f"REF-{len(store['refunds']) + 1:04d}",
        "order_id": record["order_id"],
        "amount": record["amount"],
        "reason": record["reason"],
        "approved_by": approver,
        "status": "issued",
    }
    store["refunds"].append(refund)
    order["status"] = "refunded"
    record["status"] = "executed"
    record["approved_by"] = approver
    record["refund_id"] = refund["refund_id"]
    save_store(store)
    return record


def set_draft_status(draft_id: str, status: str) -> dict:
    """Record the human's decision on a draft (B8's control graph: the
    approval node writes the outcome back so the receipt is a read-back
    from the record, not a claim in a trace). Only a draft still
    'awaiting human approval' can transition; anything else raises
    GateError, so a decided draft can never be quietly re-decided."""
    with lock():
        return _set_draft_status_locked(draft_id, status)


def _set_draft_status_locked(draft_id, status):
    store = load_store()
    draft = next((d for d in store.get("drafts", []) if d["draft_id"] == draft_id), None)
    if draft is None:
        raise GateError(f"no draft with id '{draft_id}'")
    if draft["status"] != "awaiting human approval":
        raise GateError(
            f"draft {draft_id} is '{draft['status']}', not 'awaiting human "
            "approval' - it cannot be decided again"
        )
    draft["status"] = status
    save_store(store)
    return draft
