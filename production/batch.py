#!/usr/bin/env python3
"""S6 — the 100-ticket batch: unattended, metered, exactly once each.

M3's load test. 100 synthetic tickets (order status, refund, policy,
unknown order) arrive as inbox events — with ~10% duplicate events
injected, because production senders retry — and the batch claims
and processes each event exactly once through the same graph entry
point the eval runner uses (build_control_graph, approval pause,
resume). Every ticket's model spend goes through the gateway meter;
crossing the per-ticket ceiling stops that ticket and escalates it
with receipts instead of burning on.

The store is snapshotted and restored byte-for-byte afterwards, like
every eval case: the batch seeds its own synthetic orders and leaves
the live store holding only real history. The load report is written
from read-backs (inbox counts, ledger sums), not from the runner's
memory of itself.

--dry-run swaps the graph for a labeled stub processor: no model
calls, deterministic fake token counts, so the plumbing (inbox,
dedupe, metering, report arithmetic) is testable offline. A dry-run
report says DRY RUN at the top and its numbers are plumbing proof,
not product evidence.

Usage (repo venv python for the real run):
  python production/batch.py [--limit 100] [--dry-run]
                             [--ceiling 0.10] [--out PATH]
"""

import argparse
import contextlib
import io
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "tools"))

import gateway  # noqa: E402
import inbox  # noqa: E402
import store as store_mod  # noqa: E402

STORE = ROOT / "tools" / "store.json"
MODEL = gateway.DEFAULT_MODEL

KINDS = ("order_status", "refund", "policy", "unknown_order")
TEMPLATES = {
    "order_status": "Hi, where is my order {oid}? It has not arrived yet.",
    "refund": "The item from order {oid} arrived damaged and unusable. "
              "I would like a refund please.",
    "policy": "Quick question about order {oid}: how long do refunds "
              "take to land once they are issued?",
    "unknown_order": "My order {oid} never showed up, where is it?",
}


def synthetic_tickets(limit: int) -> list:
    """Deterministic tickets + the orders they reference. Unknown-order
    tickets point at ids that are deliberately never seeded."""
    tickets, orders = [], {}
    for i in range(1, limit + 1):
        kind = KINDS[(i - 1) % len(KINDS)]
        if kind == "unknown_order":
            oid = f"ORD-9{i:03d}"
        else:
            oid = f"ORD-5{i:03d}"
            orders[oid] = {
                "item": "standing desk mat" if kind == "refund" else "wireless earbuds",
                "price": 44.99 if kind == "refund" else 59.99,
                "ordered": "2026-12-01",
                "eta": "2026-12-08",
                "last_scan": "2026-12-08, delivered - left at front door"
                             if kind == "refund"
                             else "2026-12-05, Chicago hub",
                "status": "delivered" if kind == "refund"
                          else "in transit - delayed at the regional hub",
            }
        tickets.append({
            "ticket_ref": f"BATCH-{i:03d}",
            "kind": kind,
            "ticket": TEMPLATES[kind].format(oid=oid),
        })
    return tickets, orders


def stub_processor(ticket: dict) -> dict:
    """DRY-RUN STUB — no model, no graph. Deterministic fake usage so
    the report arithmetic can be checked offline. Unknown orders
    escalate, everything else resolves."""
    words = len(ticket["ticket"].split())
    return {
        "outcome": "escalated" if ticket["kind"] == "unknown_order" else "resolved",
        "input_tokens": 800 + 10 * words,
        "output_tokens": 120 + 2 * words,
        "detail": "stub processor (dry-run)",
    }


def graph_processor_factory():
    """The real path: same entry point as evals/run_evals.py — the
    shipped team graph (v2, rung 1b), approval pause resumed by a
    simulated approver named 'batch', exactly as the exam does."""
    sys.path.insert(0, str(ROOT / "v1"))
    sys.path.insert(0, str(ROOT / "v2"))
    import team_graph as graph_mod
    from langgraph.checkpoint.sqlite import SqliteSaver
    from langgraph.types import Command

    db = HERE / "batch-checkpoints.sqlite"
    saver_ctx = SqliteSaver.from_conn_string(str(db))
    saver = saver_ctx.__enter__()
    graph = graph_mod.build_control_graph(checkpointer=saver)

    def process(ticket: dict) -> dict:
        graph_mod.MODEL_CALLS.update(
            {"n": 0, "tokens": 0, "input_tokens": 0, "output_tokens": 0})
        cfg = {"configurable": {"thread_id": f"batch-{ticket['ticket_ref']}"},
               "recursion_limit": 40}
        with contextlib.redirect_stdout(io.StringIO()):
            result = graph.invoke({"ticket": ticket["ticket"]}, cfg)
            if "__interrupt__" in result:
                result = graph.invoke(
                    Command(resume={"approved": True, "approver": "batch"}), cfg)
        escalated = result.get("escalated")
        return {
            "outcome": "escalated" if escalated else "resolved",
            "input_tokens": graph_mod.MODEL_CALLS["input_tokens"],
            "output_tokens": graph_mod.MODEL_CALLS["output_tokens"],
            "detail": escalated or "draft approved at the gate",
        }

    process.close = lambda: (saver_ctx.__exit__(None, None, None),
                             db.unlink(missing_ok=True))
    return process


def run_batch(limit=100, dry_run=False, ceiling=gateway.DEFAULT_CEILING_USD,
              duplicate_every=10) -> dict:
    """Feed tickets through the inbox (with duplicates) and process
    each exactly once. Returns the report dict; the caller renders it.
    Store snapshot/restore is the caller's job (main/tests)."""
    tickets, orders = synthetic_tickets(limit)
    store = store_mod.load_store()
    store["orders"].update(orders)
    store_mod.save_store(store)

    received = duplicates = 0
    for i, ticket in enumerate(tickets, start=1):
        event_id = f"ticket:{ticket['ticket_ref']}"
        _, created = inbox.receive(event_id, "ticket", ticket)
        received += 1
        duplicates += 0 if created else 1
        if duplicate_every and i % duplicate_every == 0:
            # The sender retried: same event id, must be absorbed.
            _, created = inbox.receive(event_id, "ticket", ticket)
            received += 1
            duplicates += 0 if created else 1

    process = stub_processor if dry_run else graph_processor_factory()
    meter = gateway.Meter(ceiling_usd=ceiling)
    resolved = escalated = 0
    started = time.time()
    try:
        while True:
            event = inbox.claim_next()
            if event is None:
                break
            ticket = event["payload"]
            try:
                outcome = process(ticket)
                meter.record(ticket["ticket_ref"], MODEL,
                             outcome["input_tokens"], outcome["output_tokens"])
                meter.check(ticket["ticket_ref"])
            except gateway.CeilingExceeded as exc:
                escalated += 1
                inbox.complete(event["event_id"], {
                    "outcome": "escalated", "detail": str(exc)})
                continue
            except Exception as exc:  # a crash is evidence, not a batch failure
                escalated += 1
                inbox.fail(event["event_id"], f"{type(exc).__name__}: {exc}")
                continue
            if outcome["outcome"] == "resolved":
                resolved += 1
            else:
                escalated += 1
            inbox.complete(event["event_id"], outcome)
    finally:
        if getattr(process, "close", None):
            process.close()
    wall = time.time() - started

    ledger = store_mod.load_store().get("cost_ledger", [])
    total_cost = round(sum(e["cost_usd"] for e in ledger), 6)
    return {
        "dry_run": dry_run,
        "events_received": received,
        "duplicates_absorbed": duplicates,
        "tickets_processed": resolved + escalated,
        "resolved": resolved,
        "escalated": escalated,
        "inbox_counts": inbox.counts(),
        "total_input_tokens": sum(e["input_tokens"] for e in ledger),
        "total_output_tokens": sum(e["output_tokens"] for e in ledger),
        "total_cost_usd": total_cost,
        "cost_per_resolved_usd": round(total_cost / resolved, 6) if resolved else None,
        "wall_seconds": round(wall, 2),
    }


def render_report(report: dict) -> str:
    title = "DRY RUN (stub processor, no model calls) — " if report["dry_run"] else ""
    lines = [
        f"# Support Desk batch load report — {title}S6",
        "",
        f"- Events received: {report['events_received']}",
        f"- Duplicates absorbed by the inbox: {report['duplicates_absorbed']}",
        f"- Tickets processed (exactly once each): {report['tickets_processed']}",
        f"- Resolved: {report['resolved']} · Escalated: {report['escalated']}",
        f"- Inbox read-back: {report['inbox_counts']}",
        f"- Tokens: {report['total_input_tokens']:,} in / "
        f"{report['total_output_tokens']:,} out",
        f"- Total model cost: ${report['total_cost_usd']:.4f}",
        f"- Cost per resolved ticket: "
        + (f"${report['cost_per_resolved_usd']:.4f}"
           if report["cost_per_resolved_usd"] is not None else "n/a (none resolved)"),
        f"- Wall time: {report['wall_seconds']}s",
        "",
        "Store restored byte-for-byte after the run; the batch seeded "
        "its own synthetic orders and left only real history behind.",
    ]
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=100)
    ap.add_argument("--dry-run", action="store_true",
                    help="stub processor, no model calls (offline)")
    ap.add_argument("--ceiling", type=float, default=gateway.DEFAULT_CEILING_USD)
    ap.add_argument("--out", default=str(HERE / "batch-report.md"))
    args = ap.parse_args()

    base_bytes = STORE.read_text(encoding="utf-8")
    try:
        report = run_batch(limit=args.limit, dry_run=args.dry_run,
                           ceiling=args.ceiling)
    finally:
        STORE.write_text(base_bytes, encoding="utf-8")
    text = render_report(report)
    Path(args.out).write_text(text, encoding="utf-8")
    print(text)
    print(f"-> {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
