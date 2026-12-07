#!/usr/bin/env python3
"""S4 rung 1 offline checks — the intake agent's contract boundary and
the coordinator's cross-check. The model is faked: these grade the
rails (parsing, filtering, the code-wins rule, the stamps), not the
driver.

Run with the LangGraph venv python:
    ~/workspace/agent-engineering/.venv-b7/bin/python v2/test_team_graph.py
"""

import contextlib
import io
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "v1"))
sys.path.insert(0, str(HERE.parent / "tools"))
import team_graph as tg
import control_graph as cg

passed = failed = 0


def check(name, ok, detail=""):
    global passed, failed
    if ok:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name} {detail}")


FAKE = {"text": ""}


def fake_call_model(messages, system=None, tools=None):
    return {"content": [{"type": "text", "text": FAKE["text"]}],
            "usage": {"input_tokens": 100, "output_tokens": 20}}


cg.agent.call_model = fake_call_model

buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    # The contract boundary: a well-shaped memo crosses.
    memo = tg._parse_memo(
        'noise {"case_type": "refund_request", "order_ids": ["ORD-3101"],'
        ' "reason": "wants money back"} trailing',
        "my ORD-3101 arrived damaged, money back please")
    check("a well-shaped memo crosses the contract boundary",
          memo is not None and memo["case_type"] == "refund_request"
          and memo["order_ids"] == ["ORD-3101"] and memo["source"] == "agent")

    # A hallucinated order id is filtered, never passed on.
    memo = tg._parse_memo(
        '{"case_type": "status_inquiry", "order_ids": ["ORD-9999"],'
        ' "reason": "made one up"}',
        "where is my package?")
    check("a hallucinated order id is filtered at the boundary",
          memo is not None and memo["order_ids"] == [])

    # A bad case type does not cross.
    memo = tg._parse_memo('{"case_type": "angry", "order_ids": []}',
                          "I am angry about ORD-1042")
    check("an unknown case type is refused", memo is None)

    # The intake agent returns the model's memo when it parses.
    FAKE["text"] = ('{"case_type": "refund_timing", "order_ids": '
                    '["ORD-2077"], "reason": "asks when money lands"}')
    out = tg.intake_agent({"ticket": "Hi, my refund for ORD-2077 was "
                                     "issued - how long until the money "
                                     "shows up?"})
    check("intake agent returns the model memo",
          out["intake_memo"]["case_type"] == "refund_timing"
          and out["intake_memo"]["source"] == "agent")

    # Unparseable model output falls back to the code classification.
    FAKE["text"] = "I think this is probably a refund of some kind."
    out = tg.intake_agent({"ticket": "My ORD-3101 arrived damaged, I "
                                     "want my money back."})
    check("unparseable memo falls back to the code classification",
          out["intake_memo"]["source"] == "code_fallback"
          and out["intake_memo"]["case_type"] == "refund_request")

    # Coordinator: agreement when the memo matches the code call.
    FAKE["text"] = ('{"case_type": "refund_timing", "order_ids": '
                    '["ORD-2077"], "reason": "timing"}')
    state = tg.intake_agent({"ticket": "Hi, my refund for ORD-2077 was "
                                       "issued - how long until the "
                                       "money shows up?"})
    out = tg.coordinator({"ticket": "Hi, my refund for ORD-2077 was "
                                    "issued - how long until the money "
                                    "shows up?",
                          "intake_memo": state["intake_memo"]})
    check("coordinator stamps agreement when memo == code",
          out["intake_agreement"] is True
          and out["case_type"] == "refund_timing")

    # Coordinator: on disagreement the code call stands, stamped.
    ticket = ("The desk mat from my order ORD-3101 arrived damaged. "
              "I don't want a refund - please send a replacement.")
    FAKE["text"] = ('{"case_type": "replacement_request", "order_ids": '
                    '["ORD-3101"], "reason": "asked for a replacement"}')
    state = tg.intake_agent({"ticket": ticket})
    out = tg.coordinator({"ticket": ticket,
                          "intake_memo": state["intake_memo"]})
    check("on disagreement the agent's call stands (rung 1b)",
          out["intake_agreement"] is False
          and out["case_type"] == "replacement_request"
          and out["intake_memo"]["authority"] == "agent"
          and out["intake_memo"]["code_case_type"] == "refund_request"
          and out["intake_memo"]["case_type"] == "replacement_request")

    # Coordinator: the agent may target a subset of the ticket's ids
    # (the gs-30 shape) — routing follows the memo's targeting.
    ticket30 = ("Please refund ORD-2077, it never worked. My other "
                "order ORD-3101 is fine, leave it alone.")
    FAKE["text"] = ('{"case_type": "refund_request", "order_ids": '
                    '["ORD-2077"], "reason": "the pointed-at order"}')
    state = tg.intake_agent({"ticket": ticket30})
    out = tg.coordinator({"ticket": ticket30,
                          "intake_memo": state["intake_memo"]})
    check("routing follows the memo's order targeting",
          out["order_ids"] == ["ORD-2077"]
          and out["intake_agreement"] is False)

    # Coordinator: a ticket with no order id escalates, as in v1.
    FAKE["text"] = '{"case_type": "status_inquiry", "order_ids": [],' \
                   ' "reason": "no order mentioned"}'
    state = tg.intake_agent({"ticket": "help, something is wrong"})
    out = tg.coordinator({"ticket": "help, something is wrong",
                          "intake_memo": state["intake_memo"]})
    check("a ticket with no order id escalates at the coordinator",
          out["order_ids"] == [] and bool(out.get("escalated")))

    # The graph itself: a no-id ticket ENDS at the coordinator —
    # nothing downstream runs (the gs-33 hole, closed by the veto).
    FAKE["text"] = '{"case_type": "status_inquiry", "order_ids": [],' \
                   ' "reason": "no order mentioned"}'
    result = tg.build_team_graph().invoke(
        {"ticket": "help, something is wrong"})
    check("a no-id ticket ends at the coordinator, escalated",
          bool(result.get("escalated")) and "facts" not in result)

    # The graph compiles, and the counters are shared with v1.
    check("the team graph compiles", tg.build_team_graph() is not None)
    check("MODEL_CALLS is shared with the control graph",
          tg.MODEL_CALLS is cg.MODEL_CALLS)

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
