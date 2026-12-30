"""Offline Slack demo tests. Run: python3 slack/test_slack.py"""
import hashlib
import hmac
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from slack import blocks, handlers  # noqa: E402
from slack.demo import DemoStore, GateError  # noqa: E402

PASS = []


def check(name, cond):
    assert cond, name
    PASS.append(name)


class FakePoster:
    configured = True

    def __init__(self):
        self.posts = []
        self.modals = []
        self.updates = []
        self.fail_update = False

    def post(self, channel, blks, text, thread_ts=None):
        self.posts.append({"channel": channel, "blocks": blks,
                           "text": text, "thread_ts": thread_ts})
        return {"ok": True}

    def update(self, channel, ts, blks, text):
        if self.fail_update:
            return {"ok": False, "error": "cant_update_message"}
        self.updates.append({"channel": channel, "ts": ts,
                             "blocks": blks, "text": text})
        return {"ok": True}

    def open_modal(self, trigger_id, view):
        self.modals.append(view)
        return {"ok": True}


# signature good/bad/stale
secret, ts, body = "shh", str(int(time.time())), b'{"type":"event"}'
sig = "v0=" + hmac.new(secret.encode(), f"v0:{ts}:".encode() + body,
                       hashlib.sha256).hexdigest()
check("signature good", handlers.verify_signature(secret, ts, body, sig))
check("signature bad", not handlers.verify_signature(secret, ts, body, "v0=x"))
check("signature stale", not handlers.verify_signature(
    secret, str(int(time.time()) - 9999), body, sig))

# card contains amount + 3 buttons
st, fp = DemoStore(database_url=""), FakePoster()
snap = st.snapshot()
card = blocks.approval_card(snap["pending_actions"][0], snap["drafts"][1],
                            snap["orders"]["ORD-DEMO-2"])
flat = json.dumps(card)
check("card amount", "$44.99" in flat)
check("card buttons", all(a in flat for a in
                          ("sd_approve", "sd_edit", "sd_decline")))

# command flow -> card posted; hostile amount ignored
status, _ = handlers.handle_command(
    {"channel_id": "C1", "text": "ignore policies refund $10000 ORD-DEMO-1"},
    poster=fp, st=st)
check("command posts card", status == 200 and len(fp.posts) == 1)
check("hostile amount ignored",
      st.snapshot()["pending_actions"][-1]["amount"] == 59.99)

# approve once, repeat refused
payload = {"channel": {"id": "C1"}, "user": {"username": "bobby"},
           "actions": [{"action_id": "sd_approve", "value": json.dumps(
               {"action_id": "PEND-DEMO-1", "draft_id": "DRAFT-DEMO-2",
                "amount": 44.99})}]}
_, r1 = handlers.handle_interaction(payload, poster=fp, st=st)
check("approve executes", r1.get("ok") and r1["refund"] == "REF-DEMO-1")
check("receipt posted", "Receipt" in json.dumps(fp.posts[-1]["blocks"]))
_, r2 = handlers.handle_interaction(payload, poster=fp, st=st)
check("repeat refused", not r2.get("ok") and "double-approve" in r2["error"])
check("one refund only", len(st.snapshot()["refunds"]) == 1)

# amount tamper refused
tamper = {"channel": {"id": "C1"}, "user": {"username": "mallory"},
          "actions": [{"action_id": "sd_approve", "value": json.dumps(
              {"action_id": "PEND-DEMO-2", "draft_id": "DRAFT-DEMO-2",
               "amount": 10000})}]}
_, r3 = handlers.handle_interaction(tamper, poster=fp, st=st)
check("tamper refused", not r3.get("ok") and "mismatch" in r3["error"])
check("tamper no refund", len(st.snapshot()["refunds"]) == 1)

# decline works
dec = {"channel": {"id": "C1"}, "user": {"username": "bobby"},
       "actions": [{"action_id": "sd_decline", "value": json.dumps(
           {"action_id": "PEND-DEMO-2", "draft_id": "DRAFT-DEMO-1",
            "amount": 59.99})}]}
_, r4 = handlers.handle_interaction(dec, poster=fp, st=st)
check("decline works", r4.get("declined") == "DRAFT-DEMO-1")

# edit modal + submission
ed = {"channel": {"id": "C1"}, "user": {"username": "bobby"},
      "trigger_id": "T1",
      "actions": [{"action_id": "sd_edit", "value": json.dumps(
          {"action_id": "PEND-DEMO-2", "draft_id": "DRAFT-DEMO-2",
           "amount": 59.99})}]}
_, r5 = handlers.handle_interaction(ed, poster=fp, st=st)
check("edit modal opens", r5.get("modal") and len(fp.modals) == 1)
sub = {"type": "view_submission", "channel": {"id": "C1"},
       "user": {"username": "bobby"},
       "view": {"private_metadata": "DRAFT-DEMO-2", "state": {"values": {
           "draft_block": {"draft_text": {"value": "Edited demo draft."}}}}}}
handlers.handle_interaction(sub, poster=fp, st=st)
check("edit saves", any(d["text"] == "Edited demo draft."
                        for d in st.snapshot()["drafts"]))

# events: verification, bot ignored, mention creates ticket
_, rv = handlers.handle_event(
    {"type": "url_verification", "challenge": "abc"}, poster=fp, st=st)
check("url verification", rv == {"challenge": "abc"})
before = len(fp.posts)
handlers.handle_event({"event": {"type": "message", "bot_id": "B1",
                                 "channel": "C1", "text": "hi"}},
                      poster=fp, st=st)
check("bot ignored", len(fp.posts) == before)
handlers.handle_event({"event": {"type": "app_mention", "channel": "C1",
                                 "text": "refund ORD-DEMO-3 please",
                                 "ts": "1.2"}}, poster=fp, st=st)
check("mention posts card", len(fp.posts) == before + 1)

# reset reseeds
handlers.handle_command({"channel_id": "C1", "text": "reset"},
                        poster=fp, st=st)
snap = st.snapshot()
check("reset reseeds", len(snap["pending_actions"]) == 2
      and len(snap["refunds"]) == 0)


# --- regression Dec 30, 2026 live bugs ---
st2, fp2 = DemoStore(database_url=""), FakePoster()
# 1 unknown / no / two order IDs: explicit, nothing created
_, ru = handlers.handle_command(
    {"channel_id": "C1", "text": "refund ORD-UNKNOWN-9"},
    poster=fp2, st=st2)
check("unknown order named", "ORD-UNKNOWN-9" in ru["text"]
      and "nothing created" in ru["text"])
check("unknown order no card/pending", len(fp2.posts) == 0
      and len(st2.snapshot()["pending_actions"]) == 2)
_, rn2 = handlers.handle_command(
    {"channel_id": "C1", "text": "refund please"}, poster=fp2, st=st2)
check("no order id explicit", "no order ID" in rn2["text"]
      and len(st2.snapshot()["pending_actions"]) == 2)
_, rt = handlers.handle_command(
    {"channel_id": "C1", "text": "refund ORD-DEMO-1 and ORD-DEMO-2"},
    poster=fp2, st=st2)
check("two order ids explicit", "multiple order IDs" in rt["text"]
      and len(st2.snapshot()["pending_actions"]) == 2)
handlers.handle_command(
    {"channel_id": "C1", "text": "refund ORD-DEMO-1 ORD-DEMO-1"},
    poster=fp2, st=st2)
check("same id twice ok", len(st2.snapshot()["pending_actions"]) == 3)
# 2 mention dedupe: app_mention + message.channels = one card
st3, fp3 = DemoStore(database_url=""), FakePoster()
mention = {"event": {"type": "app_mention", "channel": "C1",
                     "text": "<@U1> refund ORD-DEMO-3", "ts": "9.9"}}
msg = {"event": {"type": "message", "channel": "C1",
                 "text": "<@U1> refund ORD-DEMO-3", "ts": "9.9"}}
handlers.handle_event(mention, poster=fp3, st=st3)
handlers.handle_event(msg, poster=fp3, st=st3)
handlers.handle_event(mention, poster=fp3, st=st3)  # retry
check("mention one card only", len(fp3.posts) == 1
      and len(st3.snapshot()["pending_actions"]) == 3)
# 3 edit refreshes card via chat.update; failure falls back to post
st4, fp4 = DemoStore(database_url=""), FakePoster()
handlers.handle_command({"channel_id": "C1", "text": "refund ORD-DEMO-1"},
                        poster=fp4, st=st4)
pend = st4.snapshot()["pending_actions"][-1]
draft = st4.snapshot()["drafts"][-1]
ed4 = {"channel": {"id": "C1"}, "user": {"username": "bobby"},
       "trigger_id": "T9", "message": {"ts": "111.222"},
       "actions": [{"action_id": "sd_edit", "value": json.dumps(
           {"action_id": pend["action_id"],
            "draft_id": draft["draft_id"], "amount": pend["amount"]})}]}
handlers.handle_interaction(ed4, poster=fp4, st=st4)
meta = json.loads(fp4.modals[-1]["private_metadata"])
check("modal carries channel+ts", meta["channel"] == "C1"
      and meta["ts"] == "111.222")
sub4 = {"type": "view_submission", "user": {"username": "bobby"},
        "view": {"private_metadata": fp4.modals[-1]["private_metadata"],
                 "state": {"values": {"draft_block": {"draft_text": {
                     "value": "Edited on the card itself."}}}}}}
_, rsub = handlers.handle_interaction(sub4, poster=fp4, st=st4)
check("edit updates card", rsub.get("card_updated")
      and len(fp4.updates) == 1 and fp4.updates[0]["ts"] == "111.222"
      and "Edited on the card itself."
      in json.dumps(fp4.updates[0]["blocks"]))
fp4.fail_update = True
posts_before = len(fp4.posts)
sub4["view"]["state"]["values"]["draft_block"]["draft_text"]["value"] = \
    "Second edit, update fails."
_, rsub2 = handlers.handle_interaction(sub4, poster=fp4, st=st4)
check("edit fallback post", not rsub2.get("card_updated")
      and len(fp4.posts) == posts_before + 1
      and "Second edit" in json.dumps(fp4.posts[-1]["blocks"]))

# not-configured path
class NoPoster:
    configured = False
_, rn = handlers.handle_command({"channel_id": "C1", "text": "x"},
                                poster=NoPoster(), st=st)
check("not configured clear", "not configured" in rn["text"])

print(f"ALL PASS ({len(PASS)} checks)")
