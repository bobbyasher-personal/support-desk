"""Slack demo handlers: pure functions + ASGI app.

Env only: SLACK_BOT_TOKEN, SLACK_SIGNING_SECRET,
SLACK_DEMO_CHANNEL_ID (optional channel pin). No token -> clear
not-configured response; tests inject a fake poster.
"""
import hashlib
import hmac
import json
import os
import time
import urllib.parse
import urllib.request

from . import blocks
from .demo import DemoStore, GateError

_store = None


def store():
    global _store
    if _store is None:
        _store = DemoStore()
    return _store


def verify_signature(secret, timestamp, raw_body, signature, now=None):
    if not secret or not timestamp or not signature:
        return False
    now = time.time() if now is None else now
    if abs(now - float(timestamp)) > 300:
        return False
    base = f"v0:{timestamp}:".encode() + raw_body
    mine = "v0=" + hmac.new(secret.encode(), base,
                            hashlib.sha256).hexdigest()
    return hmac.compare_digest(mine, signature)


class Poster:
    """Slack Web API via bot token; fake in tests."""

    def __init__(self, token=None):
        self.token = token if token is not None \
            else os.environ.get("SLACK_BOT_TOKEN")

    @property
    def configured(self):
        return bool(self.token)

    def _call(self, method, payload):
        req = urllib.request.Request(
            f"https://slack.com/api/{method}",
            data=json.dumps(payload).encode(),
            headers={"Authorization": f"Bearer {self.token}",
                     "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.loads(r.read())

    def post(self, channel, blks, text, thread_ts=None):
        p = {"channel": channel, "blocks": blks, "text": text}
        if thread_ts:
            p["thread_ts"] = thread_ts
        return self._call("chat.postMessage", p)

    def update(self, channel, ts, blks, text):
        return self._call("chat.update",
                          {"channel": channel, "ts": ts,
                           "blocks": blks, "text": text})

    def open_modal(self, trigger_id, view):
        return self._call("views.open",
                          {"trigger_id": trigger_id, "view": view})


def _ticket_flow(text, channel, poster, st, thread_ts=None):
    if (text or "").strip().lower() in ("reset", "/ticket reset"):
        st.reset()
        poster.post(channel, blocks.message_blocks(
            "Demo sandbox reset: 2 pending refunds, 2 drafts, 0 refunds."),
            "Demo reset", thread_ts)
        return {"ok": True, "reset": True}
    made = st.create_ticket(text)
    if made.get("escalation"):
        poster.post(channel, blocks.message_blocks(made["escalation"]),
                    f"Escalated: {made['intent']}", thread_ts)
        return {"ok": True, "escalated": made["intent"]}
    poster.post(channel, blocks.approval_card(
        made["pending"], made["draft"], made["order"]),
        f"Approval needed: {made['pending']['action_id']}", thread_ts)
    return {"ok": True, "pending": made["pending"]["action_id"],
            "intent": made["intent"]}


def handle_command(form, poster=None, st=None):
    poster = poster or Poster(); st = st or store()
    if not poster.configured:
        return 200, {"response_type": "ephemeral",
                     "text": "Support Desk Slack demo not configured: "
                             "SLACK_BOT_TOKEN missing on the server."}
    channel = form.get("channel_id", "")
    pinned = os.environ.get("SLACK_DEMO_CHANNEL_ID")
    if pinned and channel != pinned:
        return 200, {"response_type": "ephemeral",
                     "text": "Use the dedicated demo channel for /ticket."}
    try:
        result = _ticket_flow(form.get("text", ""), channel, poster, st)
    except GateError as e:
        return 200, {"response_type": "ephemeral", "text": f"Gate: {e}"}
    if result.get("reset"):
        text = "Demo sandbox reset."
    elif result.get("escalated"):
        text = (f"Escalated to operator ({result['escalated']}) — "
                f"no refund card created.")
    else:
        text = "Ticket worked — approval card posted."
    return 200, {"response_type": "ephemeral", "text": text}


def handle_event(body, poster=None, st=None):
    poster = poster or Poster(); st = st or store()
    if body.get("type") == "url_verification":
        return 200, {"challenge": body.get("challenge", "")}
    ev = body.get("event", {})
    if ev.get("bot_id") or ev.get("subtype"):
        return 200, {"ok": True, "ignored": "bot/subtype"}
    if ev.get("type") not in ("app_mention", "message"):
        return 200, {"ok": True, "ignored": ev.get("type")}
    channel = ev.get("channel", "")
    pinned = os.environ.get("SLACK_DEMO_CHANNEL_ID")
    if pinned and channel != pinned:
        return 200, {"ok": True, "ignored": "channel"}
    if not poster.configured:
        return 200, {"ok": False, "error": "not configured"}
    # One @mention fires BOTH app_mention and message.channels.
    # app_mention owns mentions; plain-message path skips them, and a
    # durable channel+ts claim absorbs retries/duplicates either way.
    if ev.get("type") == "message" and "<@" in (ev.get("text") or ""):
        return 200, {"ok": True, "ignored": "mention via app_mention"}
    if ev.get("ts") and not st.claim_event(f"{channel}:{ev['ts']}"):
        return 200, {"ok": True, "ignored": "duplicate event"}
    try:
        _ticket_flow(ev.get("text", ""), channel, poster, st,
                     thread_ts=ev.get("ts"))
    except GateError as e:
        poster.post(channel, blocks.message_blocks(f"Gate: {e}"),
                    "Gate refusal", ev.get("ts"))
    return 200, {"ok": True}


def handle_interaction(payload, poster=None, st=None):
    poster = poster or Poster(); st = st or store()
    channel = (payload.get("channel") or {}).get("id", "")
    user = (payload.get("user") or {}).get("username") or \
        (payload.get("user") or {}).get("id", "operator")
    if payload.get("type") == "view_submission":
        meta_raw = (payload.get("view") or {}).get("private_metadata", "")
        try:
            meta = json.loads(meta_raw)
            if not isinstance(meta, dict):
                meta = {"draft_id": meta_raw}
        except json.JSONDecodeError:
            meta = {"draft_id": meta_raw}
        draft_id = meta.get("draft_id", "")
        vals = (payload.get("view") or {}).get("state", {}).get("values", {})
        text = vals.get("draft_block", {}).get("draft_text", {}) \
            .get("value", "")
        try:
            d = st.revise_draft(draft_id, text)
        except GateError as e:
            return 200, {"response_action": "errors",
                         "errors": {"draft_block": str(e)}}
        chan = meta.get("channel") or channel
        updated = False
        if poster.configured and chan and meta.get("ts"):
            card = st.card_for_draft(draft_id)
            if card:
                try:
                    r = poster.update(
                        chan, meta["ts"],
                        blocks.approval_card(card["pending"],
                                             card["draft"],
                                             card["order"]),
                        f"Approval needed: "
                        f"{card['pending']['action_id']}")
                    updated = bool(r and r.get("ok"))
                except Exception:
                    updated = False
        if poster.configured and chan and not updated:
            poster.post(chan, blocks.message_blocks(
                f"Draft {d['draft_id']} updated:\n{d['text']}"),
                "Draft updated")
        return 200, {"ok": True, "card_updated": updated}
    actions = payload.get("actions") or []
    if not actions:
        return 200, {"ok": True}
    act = actions[0]
    try:
        data = json.loads(act.get("value") or "{}")
    except json.JSONDecodeError:
        data = {}
    aid = act.get("action_id")
    if aid == "sd_approve":
        try:
            record = st.approve(data.get("action_id"),
                                claimed_amount=data.get("amount"),
                                approver=user)
        except GateError as e:
            if poster.configured:
                poster.post(channel, blocks.message_blocks(
                    f"Gate refused: {e}"), "Gate refused")
            return 200, {"ok": False, "error": str(e)}
        if poster.configured:
            poster.post(channel, blocks.receipt_blocks(record),
                        f"Receipt {record['refund']['refund_id']}")
        return 200, {"ok": True, "refund": record["refund"]["refund_id"]}
    if aid == "sd_decline":
        try:
            d = st.decline(data.get("draft_id"))
        except GateError as e:
            return 200, {"ok": False, "error": str(e)}
        if poster.configured:
            poster.post(channel, blocks.message_blocks(
                f"Draft {d['draft_id']} declined by {user}. "
                f"Pending {data.get('action_id')} remains at the gate."),
                "Draft declined")
        return 200, {"ok": True, "declined": d["draft_id"]}
    if aid == "sd_edit":
        snap = st.snapshot()
        draft = next((d for d in snap["drafts"]
                      if d["draft_id"] == data.get("draft_id")), None)
        if draft and poster.configured and payload.get("trigger_id"):
            poster.open_modal(payload["trigger_id"],
                              blocks.edit_modal(
                                  draft, channel,
                                  (payload.get("message") or {})
                                  .get("ts", "")))
            return 200, {"ok": True, "modal": True}
        # Named stub fallback: no trigger/token -> instructions.
        if poster.configured:
            poster.post(channel, blocks.message_blocks(
                "Edit stub: modal unavailable (no trigger). "
                "Decline and re-run /ticket to regenerate the draft."),
                "Edit stub")
        return 200, {"ok": True, "modal": False, "stub": "edit"}
    return 200, {"ok": True, "ignored": aid}


async def app(scope, receive, send):
    assert scope["type"] == "http"
    raw = b""
    while True:
        msg = await receive()
        raw += msg.get("body", b"")
        if not msg.get("more_body"):
            break
    headers = {k.decode().lower(): v.decode()
               for k, v in scope["headers"]}
    secret = os.environ.get("SLACK_SIGNING_SECRET") or os.environ.get("SlACK_SIGNING_SECRET")  # alias: env key typo Dec 30, 2026
    if not secret:
        status, data = 503, {"ok": False,
                             "error": "Slack demo not configured: "
                                      "SLACK_SIGNING_SECRET missing"}
    elif not verify_signature(secret, headers.get("x-slack-request-timestamp"),
                              raw, headers.get("x-slack-signature")):
        status, data = 401, {"ok": False, "error": "bad signature"}
    else:
        path = scope["path"]
        try:
            if path.endswith("/commands"):
                form = {k: v[0] for k, v in
                        urllib.parse.parse_qs(raw.decode()).items()}
                status, data = handle_command(form)
            elif path.endswith("/interactions"):
                form = urllib.parse.parse_qs(raw.decode())
                payload = json.loads(form["payload"][0])
                status, data = handle_interaction(payload)
            else:  # /events
                status, data = handle_event(json.loads(raw) if raw else {})
        except Exception as e:
            status, data = 500, {"ok": False,
                                 "error": f"{type(e).__name__}: {e}"}
    payload = json.dumps(data).encode()
    await send({"type": "http.response.start", "status": status,
                "headers": [(b"content-type", b"application/json")]})
    await send({"type": "http.response.body", "body": payload})
