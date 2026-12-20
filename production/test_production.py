#!/usr/bin/env python3
"""S6 offline checks — no model, no API, no cost.

The production pack's promises, each read back from the store:
a duplicate write returns the original and creates nothing; a
duplicate inbox event is absorbed so exactly one run happens; a
timer fires into the inbox once and not before it is due; crossing
the cost ceiling raises with receipts; the batch dry-run's report
numbers add up. Run: python3 production/test_production.py
"""

import atexit
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "tools"))

import batch  # noqa: E402
import gateway  # noqa: E402
import inbox  # noqa: E402
import store as store_mod  # noqa: E402
import timers  # noqa: E402

# Snapshot/restore like every suite: the live store keeps only real
# history, whatever these checks do. atexit so even a crash restores.
STORE = ROOT / "tools" / "store.json"
_base = STORE.read_text(encoding="utf-8")
atexit.register(lambda: STORE.write_text(_base, encoding="utf-8"))

failures = []


def check(label, condition, detail=""):
    print(f"{'PASS' if condition else 'FAIL'}: {label}"
          + (f" - {detail}" if detail and not condition else ""))
    if not condition:
        failures.append(label)


def counts():
    s = store_mod.load_store()
    return {k: len(s.get(k, [])) for k in
            ("drafts", "pending_actions", "inbox", "timers", "cost_ledger")}


before = counts()

# --- idempotent writes: duplicate returns the original ---------------------
d1 = store_mod.add_draft("TKT-S6", "first draft", idempotency_key="draft:s6:1")
d2 = store_mod.add_draft("TKT-S6", "RETRY with different words",
                         idempotency_key="draft:s6:1")
check("duplicate draft key returns the original record",
      d2["draft_id"] == d1["draft_id"] and d2["draft_text"] == "first draft")
check("duplicate draft created nothing",
      counts()["drafts"] == before["drafts"] + 1)

p1 = store_mod.add_pending_action(
    {"type": "refund", "order_id": "ORD-3101", "amount": 49.99,
     "reason": "s6 test"}, idempotency_key="refund:s6:1")
p2 = store_mod.add_pending_action(
    {"type": "refund", "order_id": "ORD-3101", "amount": 49.99,
     "reason": "s6 test retry"}, idempotency_key="refund:s6:1")
check("duplicate pending key returns the original action",
      p2["action_id"] == p1["action_id"])
check("duplicate pending created nothing (gate sees one action)",
      counts()["pending_actions"] == before["pending_actions"] + 1)
check("keyless writes still work (backward compatible)",
      store_mod.add_draft("TKT-S6", "no key")["draft_id"] != d1["draft_id"])

# --- inbox: duplicate event absorbed, exactly one run ----------------------
rec, created = inbox.receive("evt:s6:1", "ticket", {"ticket": "hello"})
check("first event lands", created and rec["status"] == "received")
rec2, created2 = inbox.receive("evt:s6:1", "ticket", {"ticket": "hello retry"})
check("duplicate event absorbed, original returned",
      not created2 and rec2["payload"]["ticket"] == "hello")
runs = 0
while True:
    event = inbox.claim_next()
    if event is None:
        break
    runs += 1
    inbox.complete(event["event_id"], {"outcome": "resolved"})
check("duplicate event -> exactly one run", runs == 1, f"runs={runs}")
check("inbox read-back: one done, none waiting",
      inbox.counts().get("done") == 1 and "received" not in inbox.counts())

# failed events are claimable again, attempts counted
inbox.receive("evt:s6:2", "ticket", {"ticket": "flaky"})
event = inbox.claim_next()
inbox.fail(event["event_id"], "provider outage (simulated)")
event = inbox.claim_next()
check("failed event re-claimed with attempt count",
      event is not None and event["attempts"] == 2)
inbox.complete(event["event_id"], {"outcome": "resolved"})

# --- timers: demo follow-up fires once, not before due ---------------------
timer, created = timers.schedule(
    "followup:TKT-S6", "2026-12-22T09:00:00Z", "follow_up",
    {"ticket_ref": "TKT-S6", "note": "no reply in 48h — nudge"})
timer2, created2 = timers.schedule(
    "followup:TKT-S6", "2026-12-22T09:00:00Z", "follow_up", {"note": "retry"})
check("scheduling the same follow-up twice returns the original",
      created and not created2 and timer2["key"] == timer["key"])
check("not-yet-due timer does not fire",
      timers.tick("2026-12-21T09:00:00Z") == [])
fired = timers.tick("2026-12-22T09:00:01Z")
check("due timer fires into the inbox once",
      fired == ["timer:followup:TKT-S6"], str(fired))
check("second tick fires nothing (already fired)",
      timers.tick("2026-12-23T09:00:00Z") == [])
event = inbox.claim_next()
check("the follow-up is claimable exactly once",
      event is not None and event["kind"] == "follow_up"
      and inbox.claim_next() is None)
inbox.complete(event["event_id"], {"outcome": "nudged"})

# --- gateway: meter + ceiling with receipts --------------------------------
meter = gateway.Meter(ceiling_usd=0.01)
entry = meter.record("TKT-S6", gateway.DEFAULT_MODEL, 2000, 400)
check("ledger entry priced from named constants ($1/$5 per MTok)",
      entry["cost_usd"] == 0.004, str(entry))
check("under ceiling: check returns spend, no raise",
      meter.check("TKT-S6") == 0.004)
meter.record("TKT-S6", gateway.DEFAULT_MODEL, 2000, 400)
meter.record("TKT-S6", gateway.DEFAULT_MODEL, 2000, 400)
try:
    meter.check("TKT-S6")
    check("crossing the ceiling raises", False, "no exception")
except gateway.CeilingExceeded as exc:
    check("crossing the ceiling raises with receipts",
          exc.spent_usd == 0.012 and len(exc.receipts) == 3
          and exc.ticket_ref == "TKT-S6", str(exc))
check("another ticket's spend is its own (attribution)",
      meter.spent_usd("TKT-OTHER") == 0)

# --- batch dry-run: report numbers add up ----------------------------------
# Fresh inbox/ledger slice: run on top of the test state but measure
# only the batch's own deltas via its report.
report = batch.run_batch(limit=100, dry_run=True)
check("batch received 100 tickets + 10 injected duplicates",
      report["events_received"] == 110, str(report))
check("all 10 duplicates absorbed", report["duplicates_absorbed"] == 10)
check("100 tickets processed exactly once",
      report["tickets_processed"] == 100)
check("resolved + escalated = processed",
      report["resolved"] + report["escalated"] == 100)
check("unknown-order quarter escalated, rest resolved (stub rules)",
      report["escalated"] == 25 and report["resolved"] == 75, str(report))
check("cost per resolved = total / resolved",
      abs(report["cost_per_resolved_usd"]
          - round(report["total_cost_usd"] / 75, 6)) < 1e-9)
check("dry-run is labeled as a dry run", report["dry_run"] is True
      and "DRY RUN" in batch.render_report(report))

print()
if failures:
    print(f"{len(failures)} FAILURE(S): {failures}")
    sys.exit(1)
print("ALL CHECKS PASSED")
