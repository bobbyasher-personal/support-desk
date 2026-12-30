"""Console backend API (S8): the operator console's server-side door.

The console (separate Vercel project) holds no database credentials —
Neon env vars are sensitive-type and cannot be copied between
projects. Instead the console calls this endpoint server-to-server
with the same bearer token as the MCP plug. All writes go through
tools/store.py — the original B4 gate code, not a port.
"""

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tools import store as store_mod  # noqa: E402

SETTINGS_CREATE = (
    "CREATE TABLE IF NOT EXISTS support_desk_console_settings "
    "(id int PRIMARY KEY, data jsonb NOT NULL)"
)
DEFAULT_SETTINGS = {"autonomy": {
    "refund": {"mode": "ask", "thresholdUsd": 50},
    "send_reply": {"mode": "ask", "thresholdUsd": 0},
    "account_change": {"mode": "ask", "thresholdUsd": 0}}}


def _settings_read():
    url = os.environ.get("DATABASE_URL")
    if not url:
        return DEFAULT_SETTINGS
    import psycopg
    with psycopg.connect(url) as conn:
        with conn.cursor() as cur:
            cur.execute(SETTINGS_CREATE)
            cur.execute("SELECT data FROM support_desk_console_settings WHERE id = 1")
            row = cur.fetchone()
        conn.commit()
    return {**DEFAULT_SETTINGS, **row[0]} if row else DEFAULT_SETTINGS


def _settings_write(data):
    url = os.environ.get("DATABASE_URL")
    if url:
        import psycopg
        with psycopg.connect(url) as conn:
            with conn.cursor() as cur:
                cur.execute(SETTINGS_CREATE)
                cur.execute(
                    "INSERT INTO support_desk_console_settings (id, data) "
                    "VALUES (1, %s::jsonb) ON CONFLICT (id) DO UPDATE "
                    "SET data = EXCLUDED.data", (json.dumps(data),))
            conn.commit()
    return data


def handle(method, path, body):
    """Pure-ish handler: (status, dict). Tested offline."""
    if method == "GET" and path.endswith("/state"):
        s = store_mod.load_store()
        return 200, {
            "pending": [a for a in s.get("pending_actions", [])
                        if a["status"] == "awaiting approval"],
            "executed": [a for a in s.get("pending_actions", [])
                         if a["status"] != "awaiting approval"],
            "drafts": [d for d in s.get("drafts", [])
                       if d["status"] == "awaiting human approval"],
            "allDrafts": s.get("drafts", []),
            "refunds": s.get("refunds", []),
            "orders": s.get("orders", {}),
            "articles": s.get("help_articles", []),
            "settings": _settings_read(),
        }
    if method == "POST" and path.endswith("/approve"):
        try:
            record = store_mod.approve_and_execute(
                body["action_id"], body.get("approver") or "operator")
            return 200, {"ok": True, "record": record}
        except store_mod.GateError as e:
            return 409, {"ok": False, "error": str(e)}
    if method == "POST" and path.endswith("/draft"):
        try:
            if body.get("op") == "decide":
                if body.get("status") not in ("approved", "declined"):
                    return 400, {"ok": False, "error": "status must be approved|declined"}
                return 200, {"ok": True, "record": store_mod.set_draft_status(
                    body["draft_id"], body["status"])}
            if body.get("op") == "revise":
                return 200, {"ok": True, "record": store_mod.add_draft(
                    body["ticket_ref"], body["draft_text"],
                    revision_of=body.get("draft_id"))}
            return 400, {"ok": False, "error": "unknown op"}
        except store_mod.GateError as e:
            return 409, {"ok": False, "error": str(e)}
    if method == "GET" and path.endswith("/settings"):
        return 200, _settings_read()
    if method == "POST" and path.endswith("/settings"):
        return 200, _settings_write({"autonomy": body.get("autonomy")})
    return 404, {"ok": False, "error": "not found"}


async def app(scope, receive, send):
    assert scope["type"] == "http"
    token = os.environ.get("SUPPORT_DESK_MCP_TOKEN")
    headers = {k.decode().lower(): v.decode() for k, v in scope["headers"]}
    if not token or headers.get("authorization") != f"Bearer {token}":
        payload = json.dumps({"ok": False, "error": "unauthorized"}).encode()
        await send({"type": "http.response.start", "status": 401,
                    "headers": [(b"content-type", b"application/json")]})
        await send({"type": "http.response.body", "body": payload})
        return
    raw = b""
    while True:
        msg = await receive()
        raw += msg.get("body", b"")
        if not msg.get("more_body"):
            break
    body = json.loads(raw) if raw else {}
    try:
        status, data = handle(scope["method"], scope["path"], body)
    except Exception as e:  # surface as JSON, never a stack page
        status, data = 500, {"ok": False, "error": f"{type(e).__name__}: {e}"}
    payload = json.dumps(data).encode()
    await send({"type": "http.response.start", "status": status,
                "headers": [(b"content-type", b"application/json")]})
    await send({"type": "http.response.body", "body": payload})
