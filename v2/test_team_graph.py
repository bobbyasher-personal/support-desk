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

    # Rung 2: the research memo's contract boundary. Seen ids are
    # the only ids a claim may cite.
    seen = ["refund-timing/c1", "refund-timing/c2"]
    memo = tg._parse_research_memo(
        '{"claims": [{"claim": "refunds land in 5 to 7 business days",'
        ' "chunk_ids": ["refund-timing/c1"]}], "summary": "timing"}',
        seen)
    check("a claim citing a seen chunk crosses the boundary",
          memo is not None and len(memo["claims"]) == 1
          and memo["dropped_claims"] == 0 and memo["source"] == "agent")

    memo = tg._parse_research_memo(
        '{"claims": [{"claim": "refunds are instant",'
        ' "chunk_ids": ["refund-timing/c9"]}], "summary": "made up"}',
        seen)
    check("a claim citing a chunk never seen is dropped, counted",
          memo is not None and memo["claims"] == []
          and memo["dropped_claims"] == 1)

    memo = tg._parse_research_memo(
        '{"claims": [{"claim": "no citation at all", "chunk_ids": []}],'
        ' "summary": "bare"}', seen)
    check("an uncited claim is dropped at the boundary",
          memo is not None and memo["claims"] == []
          and memo["dropped_claims"] == 1)

    memo = tg._parse_research_memo("the policy says refunds take a"
                                   " week or so", seen)
    check("an unparseable research memo does not cross",
          memo is None)

    # Seen ids are parsed out of the raw tool outputs themselves.
    raw = json.dumps({"chunks": [{"chunk_id": "refund-timing/c1",
                                  "text": "x"},
                                 {"chunk_id": "exchanges/c2",
                                  "text": "y"}],
                      "note": "cite"})
    check("seen chunk ids come from the search results",
          tg._seen_chunk_ids([raw]) == ["refund-timing/c1",
                                        "exchanges/c2"])

    # The research agent falls back to raw chunks on prose output.
    FAKE["text"] = "Refunds take 5 to 7 business days."
    out = tg.research_agent({"ticket": "when does my refund land?",
                             "facts": {}})
    check("prose from the research agent falls back, chunks kept",
          out["research_memo"]["source"] == "code_fallback"
          and out["chunks"] == [])

    # Rung 3: the draft-job memo is assembled by code, purely.
    job = tg._build_draft_job(
        {"ticket": "my ORD-3101 arrived damaged, money back",
         "facts": {"ORD-3101": {"price": 49.99, "status": "delivered"}},
         "order_ids": ["ORD-3101"], "chunks": ["chunk-a"],
         "pending_id": "PEND-0099"})
    check("the draft job names the pending action and its amount",
          job["pending"] == {"pending_id": "PEND-0099",
                             "order_id": "ORD-3101", "amount": 49.99}
          and job["fix_notes"] == [] and job["chunks"] == ["chunk-a"])

    job = tg._build_draft_job(
        {"ticket": "where is ORD-1042?",
         "facts": {"ORD-1042": {"price": 24.5, "status": "in transit"}},
         "order_ids": ["ORD-1042"]})
    check("no pending action, no pending in the memo",
          job["pending"] is None)

    job = tg._build_draft_job(
        {"ticket": "t", "facts": {}, "order_ids": [],
         "rubric_fails": ["draft claims $25.00, which is in neither "
                          "the record nor the policy"]})
    check("a retry's memo carries the gate's failures as fix notes",
          job["fix_notes"] == ["draft claims $25.00, which is in "
                               "neither the record nor the policy"])

    rendered = tg._render_draft_job(tg._build_draft_job(
        {"ticket": "my ORD-3101 arrived damaged, money back",
         "facts": {"ORD-3101": {"price": 49.99, "status": "delivered"}},
         "order_ids": ["ORD-3101"], "pending_id": "PEND-0099",
         "rubric_fails": ["no apology"]}))
    check("the rendered memo carries the pending note and fix notes",
          "PEND-0099" in rendered and "AWAITING HUMAN APPROVAL"
          in rendered and "$49.99" in rendered
          and "FAILED the rubric gate" in rendered
          and "no apology" in rendered)

    # The drafter writes words only; code saves through the tool.
    saved_calls = []
    real_tool = cg.agent.TOOL_FUNCS["create_draft_reply"]

    def fake_save(ticket_ref=None, draft_text=None, revision_of=None):
        saved_calls.append((ticket_ref, draft_text))
        return json.dumps({"draft_id": "DRAFT-TEST1",
                           "status": "awaiting human approval"})
    cg.agent.TOOL_FUNCS["create_draft_reply"] = fake_save
    try:
        FAKE["text"] = "Sorry about the damage - your refund is " \
                       "awaiting approval."
        out = tg.drafter_agent(
            {"ticket": "my ORD-3101 arrived damaged, money back",
             "facts": {"ORD-3101": {"price": 49.99,
                                    "status": "delivered"}},
             "order_ids": ["ORD-3101"], "pending_id": "PEND-0099",
             "draft_attempts": 0})
        check("the drafter's text is saved by code, stamped as a job",
              out["draft_text"].startswith("Sorry about the damage")
              and out["draft_id"] == "DRAFT-TEST1"
              and out["draft_attempts"] == 1
              and out["draft_job"]["pending_id"] == "PEND-0099"
              and len(saved_calls) == 1)

        # Boundary: an empty reply is never saved; the attempt counts.
        FAKE["text"] = "   "
        out = tg.drafter_agent(
            {"ticket": "where is ORD-1042?",
             "facts": {"ORD-1042": {"price": 24.5}},
             "order_ids": ["ORD-1042"], "draft_attempts": 1})
        check("an empty reply saves nothing and still counts",
              out["draft_text"] == "" and out["draft_id"] is None
              and out["draft_attempts"] == 2 and len(saved_calls) == 1)
    finally:
        cg.agent.TOOL_FUNCS["create_draft_reply"] = real_tool

    # Rung 4: the critic's verdict boundary.
    v = tg._parse_critic_verdict('{"verdict": "pass"}')
    check("a pass verdict crosses the boundary",
          v == {"verdict": "pass", "reasons": [], "source": "agent"})

    v = tg._parse_critic_verdict(
        '{"verdict": "revise", "reasons": ["the draft says the '
        'refund was issued; the record says it is awaiting approval"]}')
    check("a revise verdict with a concrete reason crosses",
          v is not None and v["verdict"] == "revise"
          and len(v["reasons"]) == 1)

    v = tg._parse_critic_verdict('{"verdict": "revise", "reasons": []}')
    check("a revise verdict with no reasons does not cross",
          v is None)

    v = tg._parse_critic_verdict("the draft looks fine to me")
    check("prose from the critic does not cross", v is None)

    # The critic agent: pass leaves the fix-notes channel alone.
    FAKE["text"] = '{"verdict": "pass"}'
    out = tg.critic_agent({"ticket": "where is ORD-1042?",
                           "draft_text": "On its way.",
                           "facts": {"ORD-1042": {"price": 59.99}},
                           "order_ids": ["ORD-1042"]})
    check("a critic pass stamps the verdict, touches nothing else",
          out["critic_verdicts"][-1]["verdict"] == "pass"
          and out["critic_rejections"] == 0
          and "rubric_fails" not in out)

    # Revise: the reasons become the draft's fix notes, counted.
    FAKE["text"] = ('{"verdict": "revise", "reasons": ["the draft '
                    'promises delivery tomorrow; the record holds '
                    'no such date"]}')
    out = tg.critic_agent({"ticket": "where is ORD-1042?",
                           "draft_text": "It arrives tomorrow.",
                           "facts": {"ORD-1042": {"price": 59.99}},
                           "order_ids": ["ORD-1042"]})
    check("a critic revise hands its reasons to the drafter",
          out["rubric_fails"] == ["the draft promises delivery "
                                  "tomorrow; the record holds no "
                                  "such date"]
          and out["critic_rejections"] == 1)

    # Unparseable: the code fallback is pass, stamped as such.
    FAKE["text"] = "shrug"
    out = tg.critic_agent({"ticket": "t", "draft_text": "d",
                           "facts": {}, "order_ids": []})
    check("an unparseable verdict falls back to pass, stamped",
          out["critic_verdicts"][-1]["verdict"] == "pass"
          and out["critic_verdicts"][-1]["source"] == "code_fallback")

    # Routing: revise loops only inside the attempt budget.
    check("revise with attempts left loops back to draft",
          tg._route_after_critic(
              {"critic_verdicts": [{"verdict": "revise"}],
               "draft_attempts": 1}) == "draft")
    check("revise at the budget limit goes to the rubric gate",
          tg._route_after_critic(
              {"critic_verdicts": [{"verdict": "revise"}],
               "draft_attempts": 2}) == "rubric_gate")
    check("pass goes to the rubric gate",
          tg._route_after_critic(
              {"critic_verdicts": [{"verdict": "pass"}],
               "draft_attempts": 1}) == "rubric_gate")

    # The invariant, as proven while the rung was wired (both
    # checks green at build time, Dec 10, 2026): structurally, no
    # edge ran from the critic to approval or finalize — the
    # rubric gate was the only way on; and live, an always-revise
    # critic consumed exactly the existing budget (two drafts,
    # two rejections) and the run still reached the approval
    # pause only through the rubric gate. Rung 4 did NOT ship
    # (30/33 at pass^1, a 73% rejection rate, gs-29 busted by
    # construction), so the shipped graph carries no critic node;
    # the wiring checks retired with the unwiring, their evidence
    # kept in the module docstring and Linear MEH-10. What stays
    # checked here: the shipped shape itself.
    graph_nodes = set(tg.build_team_graph().get_graph().nodes)
    check("the shipped graph has no critic node (rung 4 kept out)",
          "critic" not in graph_nodes
          and "draft" in graph_nodes)

    # The graph compiles, and the counters are shared with v1.
    check("the team graph compiles", tg.build_team_graph() is not None)
    check("MODEL_CALLS is shared with the control graph",
          tg.MODEL_CALLS is cg.MODEL_CALLS)

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
