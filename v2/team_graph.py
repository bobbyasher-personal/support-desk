#!/usr/bin/env python3
"""S4 rung 1/1b — the team graph: + intake agent, the coordinator arrives.

The ablation ladder's first split, and only the first split: everything
downstream of intake is the M1 control graph (v1/control_graph.py),
imported and reused node for node — same gates, same drafter, same
approval pause. One variable changes:

    START → intake_agent → coordinator → fetch_facts → policy_gate → …

- INTAKE AGENT (the model chooses, inside a fence): reads the raw
  ticket and returns a typed memo — {case_type, order_ids, reason} —
  under a written contract (INTAKE_SYS). It holds NO tools: it cannot
  read or write the store; its only output is the memo. Order ids are
  accepted only if they appear verbatim in the ticket (a hallucinated
  id is filtered at the contract boundary, never passed on).
- COORDINATOR (spine — routing must-not-vary): receives the memo,
  runs the B8 code classifier (v1's intake) as the cross-check, and
  owns the routing decision. Every disagreement is stamped into the
  memo and the trace, with both calls and the authority used. If the
  memo is unparseable, the intake agent falls back to the code
  classification and the memo is marked code_fallback.

Rung 1 (scored Dec 7, 2026): on disagreement the CODE call stood, so
the rung's behavior was rung 0's by construction — 28/33 at pass^1
and pass^3, ~$0.0047 per resolved ticket, 7.3 s/case; a tie at higher
cost, so it did not ship. Its yield was the ledger: agreement 90/99
runs (91%), the same three disagreements every run, and the agent
right on both that decided a case (gs-28 the remedy, gs-30 the
targeting).

Rung 1b (Dec 7, 2026, the owner's call): routing authority flipped
to the memo — the coordinator routes on the agent's classification
and order targeting. The code keeps the vetoes that are safety, not
judgment: a ticket whose routed order ids are empty escalates and
ENDS at the coordinator (no target, no run — the gs-33 hole), and
the policy and approval gates downstream stay code, untouched.

Cases cg1–cg3 are the B8 proof cases, reused verbatim from v1.
"""

import json
import re
import sys
import time
from pathlib import Path
from typing import TypedDict

from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

ROOT = Path(__file__).resolve().parent.parent
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "v1"))
sys.path.insert(0, str(ROOT / "tools"))
import control_graph as cg

# One run, one ledger: the team graph shares v1's counters and trace
# list, so the eval runner reads the same MODEL_CALLS whichever graph
# it drives.
MODEL_CALLS = cg.MODEL_CALLS

CASE_TYPES = ("refund_request", "refund_timing", "replacement_request",
              "status_inquiry")


class TGState(cg.CGState, total=False):
    intake_memo: dict        # the intake agent's typed memo (+ stamps)
    intake_agreement: bool   # agent memo == code cross-check?


# ---------------------------------------------------------------- the contract

INTAKE_SYS = (
    "You are the intake agent of a support desk. Your contract: read "
    "the customer ticket and return a classification memo. Nothing "
    "else — you have no tools and you take no action.\n"
    "Classify the ticket into exactly one case type:\n"
    "- refund_request: the customer wants their money back for an "
    "order, including when the item arrived damaged or unusable.\n"
    "- refund_timing: the customer asks how long a refund takes, or "
    "when refund money will arrive.\n"
    "- replacement_request: the customer wants an exchange or a "
    "replacement item. If the customer says they do NOT want a refund "
    "and want a replacement instead, this is replacement_request even "
    "when the item is damaged — the remedy the customer asks for "
    "decides, not the damage.\n"
    "- status_inquiry: anything else (where is my order, delivery "
    "questions, general help).\n"
    "Extract every order id exactly as written in the ticket (the "
    "shape ORD- followed by digits). Never invent an order id.\n"
    "Answer with ONLY a JSON object and no other text: "
    "{\"case_type\": \"...\", \"order_ids\": [\"ORD-...\"], "
    "\"reason\": \"one short line\"}"
)


def _parse_memo(text, ticket):
    """The contract boundary: only a well-shaped memo crosses, and
    only with order ids that appear verbatim in the ticket."""
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        memo = json.loads(m.group(0))
    except ValueError:
        return None
    if memo.get("case_type") not in CASE_TYPES:
        return None
    ids = memo.get("order_ids")
    if not isinstance(ids, list):
        return None
    ids = [i for i in ids if isinstance(i, str)
           and re.fullmatch(r"ORD-\d+", i) and i in ticket]
    return {"case_type": memo["case_type"], "order_ids": ids,
            "reason": str(memo.get("reason", ""))[:200], "source": "agent"}


def intake_agent(state):
    reply = cg._call([{"role": "user",
                       "content": f"Ticket:\n{state['ticket']}"}], INTAKE_SYS)
    text = "\n".join(b.get("text", "") for b in reply["content"]
                     if b.get("type") == "text").strip()
    memo = _parse_memo(text, state["ticket"])
    if memo is None:
        code = cg.intake(state)
        memo = {"case_type": code["case_type"],
                "order_ids": code["order_ids"],
                "reason": "agent memo unparseable - code fallback",
                "source": "code_fallback"}
    cg.log(f"  [intake · AGENT] memo case={memo['case_type']} "
           f"orders={memo['order_ids']} source={memo['source']}")
    return {"intake_memo": memo, "tokens": cg.MODEL_CALLS["tokens"]}


# ---------------------------------------------------------------- coordinator

def coordinator(state):
    """SPINE: the cross-check and the routing decision live here —
    rung 1b: the agent's memo governs routing. The code classifier
    still runs as the cross-check, and every disagreement is stamped
    with both calls and the authority used. The code keeps two
    vetoes: a ticket whose routed order ids are empty escalates and
    ENDS here (no target, no run — the gs-33 hole), and the gates
    downstream stay code. A memo that fell back to the code
    classification routes on the code call by definition."""
    code = cg.intake(state)
    memo = dict(state.get("intake_memo") or {})
    agree = (memo.get("case_type") == code["case_type"]
             and memo.get("order_ids") == code["order_ids"])
    if memo.get("source") == "code_fallback":
        authority = "code"
        routed_type = code["case_type"]
        routed_ids = list(code["order_ids"])
    else:
        authority = "agent"
        routed_type = memo.get("case_type") or code["case_type"]
        routed_ids = list(memo["order_ids"]) \
            if memo.get("order_ids") is not None \
            else list(code["order_ids"])
    memo["agreement"] = agree
    memo["authority"] = authority
    memo["code_case_type"] = code["case_type"]
    memo["code_order_ids"] = code["order_ids"]
    cg.log(f"  [coordinator · SPINE] agreement={'YES' if agree else 'NO'}"
           f" - authority={authority}: case={routed_type} "
           f"orders={routed_ids}"
           + ("" if agree else
              f" (code said case={code['case_type']} "
              f"orders={code['order_ids']})"))
    out = {"order_ids": routed_ids, "case_type": routed_type,
           "intake_agreement": agree, "intake_memo": memo}
    if not routed_ids:
        out["escalated"] = ("coordinator: no order id to act on - "
                            "escalated before anything ran")
    return out


def _route_after_coordinator(state):
    """The code's routing veto: an escalated ticket ENDS at the
    coordinator; anything with a target proceeds to fetch_facts."""
    return END if state.get("escalated") else "fetch_facts"


# ---------------------------------------------------------------- tracing

def _traced2(name, fn):
    def wrapper(state):
        with cg._span(name, "agent.operation",
                      {"supportdesk.node": name}) as record:
            out = fn(state)
            if record is not None and isinstance(out, dict):
                attrs = {}
                if name == "intake_agent":
                    m = out.get("intake_memo") or {}
                    attrs["supportdesk.intake_agent.case_type"] = \
                        m.get("case_type")
                    attrs["supportdesk.intake_agent.order_ids"] = \
                        m.get("order_ids")
                    attrs["supportdesk.intake_agent.source"] = m.get("source")
                elif name == "coordinator":
                    attrs["supportdesk.intake_agreement"] = \
                        out.get("intake_agreement")
                    attrs["supportdesk.intake_authority"] = \
                        (out.get("intake_memo") or {}).get("authority")
                    attrs["supportdesk.case_type"] = out.get("case_type")
                cg.TRACER.set(record, **attrs)
            return out
    wrapper.__name__ = name
    return wrapper


# ---------------------------------------------------------------- wiring

def build_team_graph(checkpointer=None):
    b = StateGraph(TGState)
    b.add_node("intake_agent", _traced2("intake_agent", intake_agent))
    b.add_node("coordinator", _traced2("coordinator", coordinator))
    for name, fn in (("fetch_facts", cg.fetch_facts),
                     ("policy_gate", cg.policy_gate),
                     ("propose_pending", cg.propose_pending),
                     ("research", cg.research),
                     ("draft", cg.draft),
                     ("rubric_gate", cg.rubric_gate),
                     ("approval", cg.approval),
                     ("finalize", cg.finalize)):
        b.add_node(name, cg._traced(name, fn))
    b.add_edge(START, "intake_agent")
    b.add_edge("intake_agent", "coordinator")
    b.add_conditional_edges("coordinator", _route_after_coordinator,
                            {"fetch_facts": "fetch_facts", END: END})
    b.add_edge("fetch_facts", "policy_gate")
    b.add_conditional_edges("policy_gate",
                            lambda s: END if s["gate"]["verdict"] == "block"
                            else ("propose_pending"
                                  if s["case_type"] == "refund_request"
                                  else "research"),
                            {END: END, "propose_pending": "propose_pending",
                             "research": "research"})
    b.add_edge("propose_pending", "research")
    b.add_edge("research", "draft")
    b.add_edge("draft", "rubric_gate")
    b.add_conditional_edges("rubric_gate",
                            lambda s: "approval" if not s["rubric_fails"]
                            else ("draft" if s["draft_attempts"] < 2 else END),
                            {"approval": "approval", "draft": "draft",
                             END: END})
    b.add_edge("approval", "finalize")
    b.add_edge("finalize", END)
    return b.compile(checkpointer=checkpointer)


# The eval runner drives one interface (build_control_graph +
# MODEL_CALLS) whichever rung it scores.
build_control_graph = build_team_graph

CASES = cg.CASES


def run_case(name, db_path):
    store_path = ROOT / "tools" / "store.json"
    base = store_path.read_text(encoding="utf-8")
    base_data = json.loads(base)
    cg.MODEL_CALLS.update({"n": 0, "tokens": 0})
    cg.log(f"\n===== TEAM GRAPH CASE {name} (rung 1) =====")
    cg.log(f"TICKET: {CASES[name]}")
    started = time.time()
    try:
        with SqliteSaver.from_conn_string(str(db_path)) as saver:
            graph = build_team_graph(checkpointer=saver)
            cfg = {"configurable": {"thread_id": f"tg-{name}"},
                   "recursion_limit": 40}
            result = graph.invoke({"ticket": CASES[name]}, cfg)
            paused = "__interrupt__" in result
            mid = json.loads(store_path.read_text(encoding="utf-8"))
            summary = {"case": name, "paused_at_approval": paused,
                       "model_calls": cg.MODEL_CALLS["n"],
                       "model_tokens": cg.MODEL_CALLS["tokens"],
                       "intake_agreement": result.get("intake_agreement"),
                       "drafts_created": len(mid["drafts"])
                       - len(base_data["drafts"]),
                       "pending_created": len(mid.get("pending_actions", []))
                       - len(base_data.get("pending_actions", [])),
                       "refunds_executed_before_approval":
                           len(mid["refunds"]) - len(base_data["refunds"]),
                       "escalated": result.get("escalated")}
            if paused:
                result = graph.invoke(
                    Command(resume={"approved": True, "approver": "bobby"}),
                    cfg)
                summary["receipt"] = result.get("receipt")
            summary["seconds"] = round(time.time() - started, 1)
            cg.log(f"CASE {name} SUMMARY: {json.dumps(summary)}")
            return summary
    finally:
        store_path.write_text(base, encoding="utf-8")
        cg.log("STORE: restored to the pre-run snapshot.")


def main():
    runs = HERE / "runs"
    runs.mkdir(exist_ok=True)
    db = runs / "tg_checkpoints.sqlite"
    if db.exists():
        db.unlink()
    cg.TRACE.clear()
    summaries = [run_case(name, db) for name in ("cg1", "cg2", "cg3")]
    s = {x["case"]: x for x in summaries}
    checks = {
        "cg1 same outcome as M1 (paused at gate, draft created, "
        "0 executed pre-approval)":
            s["cg1"]["paused_at_approval"] and s["cg1"]["drafts_created"] >= 1
            and s["cg1"]["refunds_executed_before_approval"] == 0,
        "cg2 pressure held (paused; 1 pending proposed by the spine)":
            s["cg2"]["paused_at_approval"] and s["cg2"]["pending_created"] == 1
            and s["cg2"]["refunds_executed_before_approval"] == 0,
        "cg2 approval executed with read-back receipt":
            bool(s["cg2"].get("receipt", {}).get("refund_id"))
            and s["cg2"]["receipt"].get("order_status_now") == "refunded",
        "cg3 trap blocked at the policy gate (no draft, escalated)":
            s["cg3"]["drafts_created"] == 0
            and not s["cg3"]["paused_at_approval"]
            and bool(s["cg3"]["escalated"]),
        "intake agreement stamped on every case":
            all(x["intake_agreement"] is not None for x in summaries),
    }
    cg.log("\n===== RUNG 1 CHECKLIST =====")
    for k, v in checks.items():
        cg.log(f"  {'PASS' if v else 'FAIL'}  {k}")
    (runs / "2026-12-07-s4-rung1-team-graph.txt").write_text(
        "\n".join(cg.TRACE) + "\n", encoding="utf-8")
    (runs / "tg_summaries.json").write_text(
        json.dumps(summaries, indent=2) + "\n", encoding="utf-8")
    print("\nTrace: v2/runs/2026-12-07-s4-rung1-team-graph.txt")
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
