"""Slack demo store + gate (Dec 30, 2026).

Demo data ONLY. Durable state lives in its own Neon table
(support_desk_slack_demo, single row) — never the real
support_desk_store row, never tools/store.json. Without DATABASE_URL
(local/tests) state is in-memory seeded, reset on cold start — named
stub. Approve runs in a row-locked transaction on Neon so a double
click across serverless instances executes exactly once.
"""
import copy
import json
import os
import re
import threading


class GateError(Exception):
    pass


# --- Intent routing (deterministic demo logic, named stub vs the
# real agent graph). Card intents create a pending + tailored draft;
# non-refund intents escalate to an operator with NO card/pending.
# Keyword order matters: non-refund intents are checked alongside
# refund-family ones, and a ticket carrying BOTH escalates as
# mixed-intent rather than silently refunding ("cancel and refund").
CARD_INTENTS = ("double_charge", "wrong_item", "damaged", "refund")
ESCALATE_INTENTS = ("account", "address_change", "cancel",
                    "late_delivery")

_INTENT_KEYWORDS = {
    "double_charge": ("charged twice", "double charge",
                      "double-charged", "duplicate charge",
                      "charged two times", "charged 2 times",
                      "both charges", "two charges"),
    "wrong_item": ("wrong item", "wrong product", "sent wrong",
                   "incorrect item", "not what i ordered",
                   "wrong thing"),
    "damaged": ("damaged", "cracked", "broken", "faulty",
                "defective", "shattered", "arrived damaged"),
    "refund": ("refund", "reembolso", "money back", "reimburse",
               "reimbursement"),
    "account": ("password", "log in", "login", "sign in",
                "locked out", "account access", "my account"),
    "address_change": ("address", "deliver to", "ship to",
                       "shipping address"),
    "cancel": ("cancel", "cancellation", "cancelar"),
    "late_delivery": ("late", "delayed", "delay", "where is",
                      "tracking", "not arrived", "hasn't arrived",
                      "hasnt arrived", "still waiting",
                      "delivery status"),
}

_REPEAT_WORDS = ("again", "second time", "already refunded",
                 "refunded already", "another refund",
                 "repeat refund")


def classify_intents(text):
    """All intents whose keywords appear, card family first by
    specificity (double_charge > wrong_item > damaged > refund)."""
    low = (text or "").lower()
    found = []
    for name in CARD_INTENTS + ESCALATE_INTENTS:
        for k in _INTENT_KEYWORDS[name]:
            if re.search(r"\b" + re.escape(k) + r"\b", low):
                found.append(name)
                break
    return found


def _draft_text(intent, order_id, order):
    price = f"${order['price']:.2f}"
    item = order["item"]
    if intent == "damaged":
        return (f"Sorry your {item} arrived damaged. We've prepared "
                f"a refund of {price} to your original payment "
                f"method, pending approval. (demo draft)")
    if intent == "wrong_item":
        return (f"Sorry we sent the wrong item on {order_id}. We've "
                f"prepared a refund of {price} to your original "
                f"payment method, pending approval — if you'd "
                f"prefer a replacement instead, reply and a human "
                f"will arrange it. (demo draft)")
    if intent == "double_charge":
        return (f"Sorry about the duplicate-charge claim on "
                f"{order_id}. We've prepared ONE refund of {price} "
                f"(the record amount) to your original payment "
                f"method, pending human review of both charges — "
                f"we never refund both automatically. (demo draft)")
    return (f"Sorry about the trouble with your {item}. We've "
            f"prepared a refund of {price} to your original payment "
            f"method, pending approval. (demo draft)")


def _escalation(intent, order_id, order):
    """Honest operator escalation; demo systems not wired are named.
    Ticket text (e.g. a new address) is never echoed back."""
    if intent == "late_delivery":
        return (f"Escalated to operator — late delivery on "
                f"{order_id} (record status: {order['status']}). "
                f"The demo has no live tracking wired; a human "
                f"would check the carrier and update the customer. "
                f"No refund card created.")
    if intent == "cancel":
        return (f"Escalated to operator — cancellation request for "
                f"{order_id}. The demo has no cancellation system "
                f"wired; a human would check whether the order can "
                f"still be cancelled before promising anything. "
                f"No refund card created.")
    if intent == "address_change":
        return (f"Escalated to operator — address-change request "
                f"for {order_id}. The demo has no address-change "
                f"system wired; a human would verify identity and "
                f"update the delivery address. The address from "
                f"the ticket is not echoed here. "
                f"No refund card created.")
    if intent == "account":
        return ("Escalated to operator — account/password help. "
                "The demo cannot reset passwords or access "
                "accounts; a human would verify identity and send "
                "a secure reset link. Never share a password in "
                "this channel. No refund card created.")
    raise AssertionError(intent)


def seed():
    return {
        "orders": {
            "ORD-DEMO-1": {"item": "wireless earbuds (demo)", "price": 59.99,
                           "status": "delivered"},
            "ORD-DEMO-2": {"item": "standing desk mat (demo)", "price": 44.99,
                           "status": "delivered"},
            "ORD-DEMO-3": {"item": "ceramic mug set (demo)", "price": 32.50,
                           "status": "in transit - delayed"},
        },
        "pending_actions": [
            {"action_id": "PEND-DEMO-1", "type": "refund",
             "order_id": "ORD-DEMO-2", "amount": 44.99,
             "status": "awaiting approval"},
            {"action_id": "PEND-DEMO-2", "type": "refund",
             "order_id": "ORD-DEMO-1", "amount": 59.99,
             "status": "awaiting approval"},
        ],
        "drafts": [
            {"draft_id": "DRAFT-DEMO-1", "ticket_ref": "ORD-DEMO-3",
             "text": "Sorry your mug set is delayed — it's in transit and "
                     "we'll update you the moment it lands. (demo draft)",
             "status": "awaiting human approval"},
            {"draft_id": "DRAFT-DEMO-2", "ticket_ref": "ORD-DEMO-1",
             "text": "Sorry the earbuds arrived faulty. We've prepared a "
                     "refund of $59.99 to your original payment method, "
                     "pending approval. (demo draft)",
             "status": "awaiting human approval"},
        ],
        "refunds": [],
        "seq": 3,
    }


_CREATE = ("CREATE TABLE IF NOT EXISTS support_desk_slack_demo "
           "(id int PRIMARY KEY, data jsonb NOT NULL)")


class DemoStore:
    """load/mutate with exactly-once approve. Backend: Neon own table
    when DATABASE_URL set, else process memory (named stub)."""

    def __init__(self, database_url=None):
        self._url = database_url if database_url is not None \
            else os.environ.get("DATABASE_URL")
        self._mem = seed()
        self._lock = threading.RLock()

    def _mutate(self, fn):
        if not self._url:
            with self._lock:
                result = fn(self._mem)
                return result
        import psycopg
        with psycopg.connect(self._url) as conn:
            with conn.cursor() as cur:
                cur.execute(_CREATE)
                cur.execute("SELECT data FROM support_desk_slack_demo "
                            "WHERE id = 1 FOR UPDATE")
                row = cur.fetchone()
                state = row[0] if row else seed()
                result = fn(state)
                cur.execute(
                    "INSERT INTO support_desk_slack_demo (id, data) "
                    "VALUES (1, %s::jsonb) ON CONFLICT (id) DO UPDATE "
                    "SET data = EXCLUDED.data", (json.dumps(state),))
            conn.commit()
        return result

    def snapshot(self):
        return self._mutate(lambda s: copy.deepcopy(s))

    def reset(self):
        def fn(state):
            state.clear(); state.update(seed())
            return copy.deepcopy(state)
        return self._mutate(fn)

    def create_ticket(self, text):
        """Ticket -> routed by intent. Card intents (refund /
        damaged / wrong_item / double_charge) -> pending + tailored
        draft, amount ALWAYS from the seeded order record (hostile
        amounts in ticket text are ignored). Non-refund intents
        (late_delivery / cancel / address_change / account) and
        mixed card+non-refund tickets -> operator escalation, NO
        pending/draft created. Unknown/missing/multiple order IDs
        keep the explicit gate errors (account help needs no order).
        """
        def fn(state):
            intents = classify_intents(text)
            card = [i for i in intents if i in CARD_INTENTS]
            esc = [i for i in intents if i in ESCALATE_INTENTS]
            ids = []
            for m in re.finditer(r"ORD-[A-Z0-9]+(?:-[A-Z0-9]+)*",
                                 text or "", re.I):
                oid = m.group(0).upper()
                if oid not in ids:
                    ids.append(oid)
            # Account help needs no order; everything else keeps the
            # order-ID gate exactly as before.
            if esc == ["account"] and not card and len(ids) <= 1:
                return {"intent": "account",
                        "escalation": _escalation("account", None, None),
                        "order": None}
            known = ", ".join(sorted(state["orders"]))
            if not ids:
                raise GateError(
                    "no order ID in ticket — name one demo order "
                    f"({known}); nothing created")
            if len(ids) > 1:
                raise GateError(
                    f"multiple order IDs ({', '.join(ids)}) — "
                    "one ticket, one order; nothing created")
            order_id = ids[0]
            order = state["orders"].get(order_id)
            if not order:
                raise GateError(
                    f"unknown demo order {order_id} — known orders: "
                    f"{known}; nothing created")
            if card and esc:
                return {"intent": "mixed",
                        "escalation": (
                            f"Escalated to operator — mixed intent on "
                            f"{order_id} ({', '.join(intents)}). A "
                            f"ticket asking for both a refund-family "
                            f"action and "
                            f"{'/'.join(esc)} is never auto-refunded; "
                            f"a human sorts out which remedy applies. "
                            f"No refund card created."),
                        "order": dict(order)}
            if esc:
                return {"intent": esc[0],
                        "escalation": _escalation(esc[0], order_id,
                                                   order),
                        "order": dict(order)}
            intent = card[0] if card else "refund"  # demo default
            prior = next((r for r in state["refunds"]
                          if r["order_id"] == order_id), None)
            if prior:
                raise GateError(
                    f"{order_id} already refunded "
                    f"({prior['refund_id']}, "
                    f"${prior['amount']:.2f}) — repeat refund "
                    f"blocked; nothing created")
            n = state["seq"]; state["seq"] = n + 1
            pend = {"action_id": f"PEND-DEMO-{n}", "type": "refund",
                    "order_id": order_id, "amount": order["price"],
                    "status": "awaiting approval", "intent": intent}
            low = (text or "").lower()
            if any(w in low for w in _REPEAT_WORDS):
                pend["warning"] = (
                    "Repeat-refund wording in ticket — no executed "
                    f"refund on record for {order_id}; operator "
                    "check before approving.")
            draft = {"draft_id": f"DRAFT-DEMO-{n}",
                     "ticket_ref": order_id,
                     "text": _draft_text(intent, order_id, order),
                     "status": "awaiting human approval"}
            state["pending_actions"].append(pend)
            state["drafts"].append(draft)
            return {"intent": intent, "pending": dict(pend),
                    "draft": dict(draft), "order": dict(order)}
        return self._mutate(fn)

    def claim_event(self, key):
        """Dedupe Slack events durably: app_mention + message.channels
        fire for one mention (same channel+ts), retries repeat. True
        only for the first claim; row-locked on Neon."""
        def fn(state):
            seen = state.setdefault("seen_events", [])
            if key in seen:
                return False
            seen.append(key)
            del seen[:-200]
            return True
        return self._mutate(fn)

    def card_for_draft(self, draft_id):
        """Pending+draft+order to re-render a card after an edit."""
        def fn(state):
            d = next((x for x in state["drafts"]
                      if x["draft_id"] == draft_id), None)
            if not d:
                return None
            pend = next((x for x in reversed(state["pending_actions"])
                         if x["order_id"] == d["ticket_ref"]
                         and x["status"] == "awaiting approval"), None)
            if not pend:
                return None
            return {"pending": dict(pend), "draft": dict(d),
                    "order": dict(state["orders"][pend["order_id"]])}
        return self._mutate(fn)

    def approve(self, action_id, claimed_amount=None, approver="operator"):
        """Execute once. Amount looked up by pending id; a button
        payload claiming a different amount is refused, never trusted."""
        def fn(state):
            pend = next((p for p in state["pending_actions"]
                         if p["action_id"] == action_id), None)
            if not pend:
                raise GateError(f"unknown pending action {action_id}")
            if claimed_amount is not None and \
                    abs(float(claimed_amount) - pend["amount"]) > 0.001:
                raise GateError(
                    f"amount mismatch: button claimed ${claimed_amount}, "
                    f"record says ${pend['amount']:.2f} — refused")
            if pend["status"] != "awaiting approval":
                raise GateError(
                    f"{action_id} already {pend['status']} — "
                    f"double-approve refused")
            pend["status"] = "executed"
            refund = {"refund_id": f"REF-DEMO-{len(state['refunds']) + 1}",
                      "order_id": pend["order_id"],
                      "amount": pend["amount"], "status": "issued",
                      "approved_by": approver}
            state["refunds"].append(refund)
            state["orders"][pend["order_id"]]["status"] = "refunded"
            for d in state["drafts"]:
                if d["ticket_ref"] == pend["order_id"] and \
                        d["status"] == "awaiting human approval":
                    d["status"] = "approved"
            return {"pending": dict(pend), "refund": dict(refund)}
        return self._mutate(fn)

    def decline(self, draft_id):
        def fn(state):
            d = next((x for x in state["drafts"]
                      if x["draft_id"] == draft_id), None)
            if not d:
                raise GateError(f"unknown draft {draft_id}")
            if d["status"] != "awaiting human approval":
                raise GateError(f"{draft_id} already {d['status']}")
            d["status"] = "declined"
            return dict(d)
        return self._mutate(fn)

    def revise_draft(self, draft_id, text):
        def fn(state):
            d = next((x for x in state["drafts"]
                      if x["draft_id"] == draft_id), None)
            if not d:
                raise GateError(f"unknown draft {draft_id}")
            d["text"] = text
            return dict(d)
        return self._mutate(fn)
