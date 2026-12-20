"""S6 — the event inbox: receive first, process second.

A ticket event (new ticket, customer reply, timer firing) lands here
before anything acts on it. Each event carries an id chosen by the
sender; receiving the same id twice absorbs the duplicate and returns
the original record, so exactly one run ever processes it. If the
process crashes after receiving but before finishing, the event is
still in the table — nothing is lost, and the attempt count says how
many times we have tried.

This is the first of the always-on blocks (Dec 16, 2026): the agent is
always READY because events queue durably, not always RUNNING polling
for them.

Records live in the store dict under "inbox" (a list, oldest first).
Status flow: received -> claimed -> done | failed (failed can be
claimed again; attempts counts claims).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import store as store_mod  # noqa: E402


def receive(event_id: str, kind: str, payload: dict):
    """Land an event in the inbox. Returns (record, created).

    A duplicate event_id is absorbed: the existing record comes back
    with created=False and nothing new is stored — the duplicate
    never becomes a second run."""
    store = store_mod.load_store()
    inbox = store.setdefault("inbox", [])
    for record in inbox:
        if record["event_id"] == event_id:
            return record, False
    record = {
        "event_id": event_id,
        "kind": kind,
        "payload": payload,
        "status": "received",
        "attempts": 0,
        "result": None,
        "error": None,
    }
    inbox.append(record)
    store_mod.save_store(store)
    return record, True


def claim_next():
    """The oldest event still needing work, marked claimed, or None.

    'failed' events are claimable again (that is the retry); 'done'
    and 'claimed' are not handed out twice."""
    store = store_mod.load_store()
    for record in store.get("inbox", []):
        if record["status"] in ("received", "failed"):
            record["status"] = "claimed"
            record["attempts"] += 1
            store_mod.save_store(store)
            return record
    return None


def _settle(event_id: str, status: str, result=None, error=None) -> dict:
    store = store_mod.load_store()
    for record in store.get("inbox", []):
        if record["event_id"] == event_id:
            record["status"] = status
            record["result"] = result
            record["error"] = error
            store_mod.save_store(store)
            return record
    raise KeyError(f"no inbox event with id '{event_id}'")


def complete(event_id: str, result) -> dict:
    """Mark an event done, with the run's result as the receipt."""
    return _settle(event_id, "done", result=result)


def fail(event_id: str, error: str) -> dict:
    """Mark an event failed. It stays claimable; attempts already
    counted the try, so a poison event is visible, not silent."""
    return _settle(event_id, "failed", error=error)


def counts() -> dict:
    """Status tally, read back from the store — receipts, not claims."""
    tally = {}
    for record in store_mod.load_store().get("inbox", []):
        tally[record["status"]] = tally.get(record["status"], 0) + 1
    return tally
