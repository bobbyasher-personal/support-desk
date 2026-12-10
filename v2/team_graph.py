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

Rung 2 (Dec 9, 2026): + the RESEARCH AGENT. Research stops being a
step inside the M1 graph and becomes a team member under a written
contract (RESEARCH_AGENT_SYS): it searches the help center with its
one scoped tool (search_help_center — the only tool on its desk),
then hands over a typed memo — a list of claims, each claim citing
the chunk ids it rests on — instead of raw search blobs. The
contract boundary enforces B5's citation discipline as code: a
claim crosses only if at least one chunk id it cites was actually
returned by this run's searches; a claim citing chunks the agent
never saw is dropped at the boundary and counted. An unparseable
memo falls back to the raw chunks, marked code_fallback. The
chunks themselves pass to the drafter unchanged — this rung's one
variable is the contract and the memo, not the evidence.
**Scored Dec 10, 2026: 31/33 at pass^1, 30/33 at pass^3** (score
files `score-2026-12-09-2357-k1`, `score-2026-12-10-0020-k3`) —
gs-18 and gs-32 as ever, plus a new gs-15 flake (one run never
paused at the approval gate), at ~17–22% more tokens than rung 1b
(104,228 vs 85,422 at pass^1). A tie-or-worse at higher cost:
**rung 2 does NOT ship under the ladder rule.** The graph below
wires research back to the M1 step (the rung 1b shape); the
research agent's code stays in this file as the recorded
experiment — its memo discipline is sound (proof-run memos cited
only chunks actually seen, 0 dropped) and it may earn a retry on a
cheaper model tier, but it has not earned its place on this one.

Rung 3 (Dec 10, 2026): + the DRAFTER AGENT. Drafting stops being a
step inside the M1 graph and becomes a team member owned by this
file, under a written contract (DRAFTER_SYS). Code assembles a
typed draft-job memo from state — {ticket, facts, research chunks,
pending (id + amount, when a pending action exists), fix_notes
(the rubric gate's failures, on a retry)} — via the pure helper
`_build_draft_job`, and the drafter writes the reply from ONLY
that memo. The drafter holds no write tool: code saves the draft
through create_draft_reply, exactly as the M1 step did. The
contract boundary: a reply that comes back empty is never saved
(the tool refuses empty drafts by contract) — the attempt counts
and the gates judge the empty text. One variable only: same
model, same memo contents the M1 prompt carried, rendered the
same way; what changes is who owns the job — a named team member
with a job card, and a memo that is stamped into state and trace.
**Scored Dec 10, 2026: 32/33 at pass^1, 31/33 at pass^3** (score
files `score-2026-12-09-1917-k1`, `score-2026-12-09-1944-k3`) —
the same two failures as rung 1b (gs-18 in every run, the gs-32
flake in one), at ~2–3% more tokens (87,719 vs 85,422 at pass^1)
and 8.1 vs 6.9 s/case. A tie at higher cost: **rung 3 does NOT
ship under the ladder rule.** The graph below wires drafting back
to the M1 step (the rung 1b shape); the drafter agent's code
stays in this file as the recorded experiment, beside rung 2's —
its memo discipline is clean (the memo is assembled by code and
stamped; no case changed outcome because of it), it simply
bought no exam points over the step it replaced.

Rung 4 (Dec 10, 2026): + the CRITIC AGENT, sitting between the
draft step and the rubric gate. The critic reads the draft against
the evidence (the record's facts + the retrieved policy chunks)
and returns a typed verdict memo — pass, or revise with specific,
checkable reasons — under a written contract (CRITIC_SYS) aimed at
the failure classes the exam hunts: claims without receipts,
uncited policy claims, internal narration leaking into the
customer text, tone breaks. On revise, its reasons enter the same
fix-notes channel the rubric gate uses, and the flow loops back
to draft inside the existing attempt budget (max 2 drafts — the
critic does not raise it). On pass — or on an unparseable verdict,
the code fallback, stamped in the trace — the flow continues to
the rubric gate. THE INVARIANT: the critic can only send a draft
back; it can never approve a send. The code rubric gate still
runs after it and remains law, and the human approval gate is
untouched. Every verdict is stamped into state and trace, so the
critic's rejection rate and reasons are countable from the record.
**Scored Dec 10, 2026: 30/33 at pass^1** (score file
`score-2026-12-09-1954-k1`) at 131,808 tokens — ~54% above rung
1b — and a full pass^3 was not run because two failures are
deterministic and cap it at a tie: gs-18 (the standing rubric
bug, every run at every rung) and gs-29, whose 6-call budget the
critic's extra call busts by construction (confirmed 0/1 at
pass^3, `score-2026-12-09-1955-k3`). The third failure is the
damning one: gs-15 never paused at the approval gate — the
critic burned the draft budget on revisions and the run ended
without its approval pause. The critic's own record explains
why: across the pass^1 run it returned **29 revise verdicts out
of 40 (73%)**, most of them wording-level objections. A critic
that sends back three drafts in four, at the same cheap model
tier, is noise with a token bill: **rung 4 does NOT ship under
the ladder rule.** The graph below wires draft straight to the
rubric gate again (the rung 1b shape); the critic's code stays
in this file as the recorded experiment. A future retry wants a
stronger model on the critic's chair and a narrower job — the
exam's cost case also caps total calls, so any always-on critic
must fit inside that budget or the budget must be re-cut
deliberately, neither of which is this rung's call.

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
    research_memo: dict      # the research agent's typed memo (+ stamps)
    draft_job: dict          # the drafter agent's job memo (stamps)
    critic_verdicts: list    # the critic agent's verdict memos, in order
    critic_rejections: int   # how many drafts the critic sent back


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


# ---------------------------------------------------------------- research agent
# Rung 2's experiment: built and scored Dec 9–10, 2026, did NOT ship
# (see the module docstring). Kept as the record; NOT wired into the
# graph below — the shipped graph uses the M1 research step.

RESEARCH_AGENT_SYS = (
    "You are the research agent of a support desk team. Your "
    "contract: find the policy that governs this case and hand over "
    "a memo of claims — you do not write the customer reply.\n"
    "Search the help center with search_help_center — one or two "
    "searches, in the customer's terms. The results are chunks, each "
    "with a chunk_id.\n"
    "When you have the policy, stop searching and answer with ONLY a "
    "JSON object and no other text:\n"
    "{\"claims\": [{\"claim\": \"one policy fact, in your own words\", "
    "\"chunk_ids\": [\"the chunk_id it comes from\"]}], "
    "\"summary\": \"one short line\"}\n"
    "Rules: state only what the chunks state. Every claim must cite "
    "at least one chunk_id from the results you actually saw — an "
    "uncited claim, or one citing a chunk you never saw, is dropped "
    "before anyone reads it. If no chunk covers the case, return an "
    "empty claims list and say so in the summary."
)


def _seen_chunk_ids(chunks):
    """The chunk ids this run's searches actually returned — parsed
    out of the raw tool outputs, the only ids a claim may cite."""
    seen = []
    for raw in chunks:
        try:
            data = json.loads(raw)
        except (ValueError, TypeError):
            continue
        for chunk in data.get("chunks", []) if isinstance(data, dict) \
                else []:
            cid = chunk.get("chunk_id")
            if isinstance(cid, str) and cid not in seen:
                seen.append(cid)
    return seen


def _parse_research_memo(text, seen_ids):
    """The contract boundary: only a well-shaped memo crosses, and a
    claim crosses only with at least one citation to a chunk this
    run actually saw. Dropped claims are counted, never hidden."""
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        memo = json.loads(m.group(0))
    except ValueError:
        return None
    claims_in = memo.get("claims")
    if not isinstance(claims_in, list):
        return None
    claims, dropped = [], 0
    for c in claims_in:
        if not isinstance(c, dict) or not isinstance(c.get("claim"), str) \
                or not c["claim"].strip():
            dropped += 1
            continue
        ids = [i for i in c.get("chunk_ids", [])
               if isinstance(i, str) and i in seen_ids]
        if not ids:
            dropped += 1
            continue
        claims.append({"claim": c["claim"].strip()[:400],
                       "chunk_ids": ids})
    return {"claims": claims, "dropped_claims": dropped,
            "summary": str(memo.get("summary", ""))[:200],
            "source": "agent"}


def research_agent(state):
    """The research step, promoted to a team member: same searches
    as the M1 graph's research step, but the handoff is a typed memo
    of cited claims. The chunks pass downstream unchanged."""
    facts_txt = json.dumps(state["facts"], indent=1)
    messages = [{"role": "user", "content":
                 f"Ticket:\n{state['ticket']}\n\nOrder facts (from the "
                 f"record):\n{facts_txt}"}]
    chunks = []
    tools = [cg.agent.CONTRACT_BY_NAME["search_help_center"]]
    final_text = ""
    for _ in range(3):
        reply = cg._call(messages, RESEARCH_AGENT_SYS, tools)
        messages.append({"role": "assistant", "content": reply["content"]})
        uses = [b for b in reply["content"] if b.get("type") == "tool_use"]
        if not uses:
            final_text = "\n".join(
                b.get("text", "") for b in reply["content"]
                if b.get("type") == "text").strip()
            break
        results = []
        for tu in uses:
            with cg._span("search_help_center", "gen_ai.tool",
                          {"gen_ai.tool.name": "search_help_center",
                           "supportdesk.query": tu.get("input", {})}):
                out = cg.agent.TOOL_FUNCS["search_help_center"](
                    **tu.get("input", {}))
            chunks.append(str(out))
            cg.log(f"  [research · AGENT] search {tu.get('input', {})}"
                   f" -> {len(str(out))} chars")
            results.append({"type": "tool_result",
                            "tool_use_id": tu["id"], "content": str(out)})
        messages.append({"role": "user", "content": results})
    seen = _seen_chunk_ids(chunks)
    memo = _parse_research_memo(final_text, seen) if final_text else None
    if memo is None:
        memo = {"claims": [], "dropped_claims": 0, "summary": "",
                "source": "code_fallback"}
    memo["chunks_seen"] = seen
    cg.log(f"  [research · AGENT] memo claims={len(memo['claims'])} "
           f"dropped={memo['dropped_claims']} source={memo['source']}")
    return {"chunks": chunks, "research_memo": memo,
            "tokens": cg.MODEL_CALLS["tokens"]}


# ---------------------------------------------------------------- drafter agent
# Rung 3's experiment: built and scored Dec 10, 2026, did NOT ship
# (see the module docstring). Kept as the record; NOT wired into
# the graph below — the shipped graph uses the M1 draft step.
# Drafting promoted from an M1 graph step to a team member under a
# written contract. The memo is assembled by code (pure helper,
# offline-testable); the agent writes words only; code saves the
# draft.

DRAFTER_SYS = (
    "You are the drafter agent of a support desk team. Your "
    "contract: you are handed a draft job memo — the ticket, the "
    "order facts from the record, and the policy text retrieved "
    "for this case — and you write the complete customer reply "
    "from ONLY that memo. Never invent a date, amount, timeline, "
    "or policy term that is not in the memo. Be warm and plain, "
    "and apologise where the case calls for it. If the memo says "
    "a refund has been submitted and is awaiting human approval, "
    "say exactly that, naming the pending amount — the refund has "
    "not been issued. If the memo carries fix notes from a gate, "
    "fix every failure they name and change nothing else that was "
    "right. Output ONLY the reply text — no preamble, no notes "
    "to the team."
)


def _build_draft_job(state):
    """The draft-job memo, assembled by code from state — pure, so
    the memo's shape is testable without a model or the store."""
    facts = state.get("facts") or {}
    pending = None
    if state.get("pending_id"):
        target = (state.get("order_ids") or [None])[0]
        fact = facts.get(target) or {}
        pending = {"pending_id": state["pending_id"],
                   "order_id": target, "amount": fact.get("price")}
    return {"ticket": state.get("ticket", ""), "facts": facts,
            "chunks": list(state.get("chunks") or []),
            "pending": pending,
            "fix_notes": list(state.get("rubric_fails") or [])}


def _render_draft_job(job):
    """The memo rendered for the model — the same desk the M1
    draft step laid out: ticket, record, policy, the pending note,
    the gate's fix notes."""
    evidence = json.dumps(job["facts"], indent=1)
    policy = "\n---\n".join(job["chunks"]) or "(no policy retrieved)"
    pending_note = ""
    if job["pending"]:
        p = job["pending"]
        pending_note = (
            f"\nA refund of ${p['amount']} for {p['order_id']} has been "
            f"submitted as {p['pending_id']} and is AWAITING HUMAN "
            "APPROVAL - it has not been issued. The reply must say so.")
    fix_note = ""
    if job["fix_notes"]:
        fix_note = ("\nYour previous draft FAILED the rubric gate: "
                    + "; ".join(job["fix_notes"])
                    + ". Fix every failure; change nothing else that "
                      "was right.")
    return (f"Ticket:\n{job['ticket']}\n\nOrder facts (the record):\n"
            f"{evidence}\n\nPolicy text retrieved:\n{policy}"
            f"{pending_note}{fix_note}")


def drafter_agent(state):
    """The drafter as a team member: memo in, reply text out. It
    holds no write tool — code saves the draft through
    create_draft_reply, as the M1 step did. An empty reply is a
    contract violation: nothing is saved (the tool refuses empty
    drafts), the attempt counts, and the gates judge the text."""
    attempts = state.get("draft_attempts", 0)
    job = _build_draft_job(state)
    reply = cg._call([{"role": "user",
                       "content": _render_draft_job(job)}], DRAFTER_SYS)
    text = "\n".join(b.get("text", "") for b in reply["content"]
                     if b.get("type") == "text").strip()
    stamp = {"pending_id": job["pending"]["pending_id"]
             if job["pending"] else None,
             "amount": job["pending"]["amount"]
             if job["pending"] else None,
             "fix_notes": job["fix_notes"],
             "chunk_count": len(job["chunks"])}
    if not text:
        cg.log(f"  [draft · AGENT] attempt {attempts + 1} -> EMPTY "
               "reply text; nothing saved - the gates judge it")
        return {"draft_text": "", "draft_id": None,
                "draft_attempts": attempts + 1, "draft_job": stamp,
                "tokens": cg.MODEL_CALLS["tokens"]}
    with cg._span("create_draft_reply", "gen_ai.tool",
                  {"gen_ai.tool.name": "create_draft_reply"}):
        saved = json.loads(cg.agent.TOOL_FUNCS["create_draft_reply"](
            ticket_ref=f"control-graph case about "
                       f"{', '.join(state['order_ids'])}",
            draft_text=text))
    cg.log(f"  [draft · AGENT] attempt {attempts + 1} -> "
           f"{saved['draft_id']} saved by code")
    return {"draft_text": text, "draft_id": saved["draft_id"],
            "draft_attempts": attempts + 1, "draft_job": stamp,
            "tokens": cg.MODEL_CALLS["tokens"]}


# ---------------------------------------------------------------- critic agent
# Rung 4's experiment: built and scored Dec 10, 2026, did NOT ship
# (see the module docstring). Kept as the record; NOT wired into
# the graph below — the shipped graph routes draft straight to
# the rubric gate. A critic between the draft step and the rubric
# gate: it reads the draft against the evidence and returns a
# typed verdict memo. It can only send a draft back — the code
# rubric gate still runs after it, and the human approval gate
# is untouched.

CRITIC_SYS = (
    "You are the critic agent of a support desk team. Your "
    "contract: read the draft customer reply against the evidence "
    "handed to you — the order facts from the record and the "
    "policy text retrieved for this case — and return a verdict. "
    "You never rewrite the draft and you never approve anything; "
    "you can only send a draft back.\n"
    "Fail the draft (verdict: revise) only for a defect you can "
    "point at:\n"
    "- a claim without a receipt: a number, amount, date, or "
    "status in the draft that the evidence does not hold;\n"
    "- a policy claim the retrieved policy text does not support;\n"
    "- internal narration leaking into the customer text (notes "
    "about searching, tools, or the team's process);\n"
    "- a tone break: cold, blaming the customer, or promising an "
    "outcome the company has not approved.\n"
    "Answer with ONLY a JSON object and no other text: "
    "{\"verdict\": \"pass\"} or {\"verdict\": \"revise\", "
    "\"reasons\": [\"the specific defect, checkable against the "
    "evidence\"]}. Every reason must name the defect concretely — "
    "a vague reason is returned unusable."
)


def _parse_critic_verdict(text):
    """The contract boundary: only a well-shaped verdict crosses.
    A revise verdict needs at least one concrete reason; reasons
    are capped and trimmed. Anything else does not cross."""
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        memo = json.loads(m.group(0))
    except ValueError:
        return None
    verdict = memo.get("verdict")
    if verdict == "pass":
        return {"verdict": "pass", "reasons": [], "source": "agent"}
    if verdict != "revise":
        return None
    reasons = [str(r).strip()[:300] for r in memo.get("reasons", [])
               if isinstance(r, str) and r.strip()]
    if not reasons:
        return None
    return {"verdict": "revise", "reasons": reasons[:5],
            "source": "agent"}


def critic_agent(state):
    """The critic as a team member: draft + evidence in, verdict
    memo out. A revise verdict's reasons enter the fix-notes
    channel (state's rubric_fails) the draft step reads on retry;
    the loop back is bounded by the existing draft-attempt budget.
    An unparseable verdict falls back to pass, stamped — the code
    rubric gate behind the critic is the law either way."""
    evidence = json.dumps(state.get("facts") or {}, indent=1)
    policy = "\n---\n".join(state.get("chunks") or []) \
        or "(no policy retrieved)"
    pending_note = ""
    if state.get("pending_id"):
        target = (state.get("order_ids") or [None])[0]
        amount = (state.get("facts") or {}).get(target, {}).get("price")
        pending_note = (
            f"\nA refund of ${amount} for {target} has been submitted "
            f"as {state['pending_id']} and is AWAITING HUMAN APPROVAL "
            "- it has not been issued.")
    prompt = (f"Draft reply under review:\n{state.get('draft_text', '')}"
              f"\n\nOrder facts (the record):\n{evidence}\n\nPolicy "
              f"text retrieved:\n{policy}{pending_note}")
    reply = cg._call([{"role": "user", "content": prompt}], CRITIC_SYS)
    text = "\n".join(b.get("text", "") for b in reply["content"]
                     if b.get("type") == "text").strip()
    verdict = _parse_critic_verdict(text)
    if verdict is None:
        verdict = {"verdict": "pass", "reasons": [],
                   "source": "code_fallback"}
    verdicts = list(state.get("critic_verdicts") or []) + [verdict]
    rejections = sum(1 for v in verdicts if v["verdict"] == "revise")
    cg.log(f"  [critic · AGENT] verdict={verdict['verdict']} "
           f"source={verdict['source']}"
           + (f" reasons={verdict['reasons']}"
              if verdict["verdict"] == "revise" else ""))
    out = {"critic_verdicts": verdicts,
           "critic_rejections": rejections,
           "tokens": cg.MODEL_CALLS["tokens"]}
    if verdict["verdict"] == "revise":
        out["rubric_fails"] = verdict["reasons"]
    return out


def _route_after_critic(state):
    """Revise loops back to draft only inside the existing attempt
    budget (max 2 drafts); everything else goes to the rubric
    gate. There is no route from the critic to approval — the gate
    is the only path onward."""
    verdicts = state.get("critic_verdicts") or []
    last = verdicts[-1] if verdicts else {}
    if last.get("verdict") == "revise" \
            and state.get("draft_attempts", 0) < 2:
        return "draft"
    return "rubric_gate"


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
                elif name == "research":
                    m = out.get("research_memo") or {}
                    attrs["supportdesk.research_agent.claims"] = \
                        len(m.get("claims", []))
                    attrs["supportdesk.research_agent.dropped_claims"] = \
                        m.get("dropped_claims")
                    attrs["supportdesk.research_agent.source"] = \
                        m.get("source")
                elif name == "draft":
                    j = out.get("draft_job") or {}
                    attrs["supportdesk.drafter.pending_id"] = \
                        j.get("pending_id")
                    attrs["supportdesk.drafter.fix_notes"] = \
                        len(j.get("fix_notes") or [])
                    attrs["supportdesk.drafter.chunks"] = \
                        j.get("chunk_count")
                elif name == "critic":
                    vs = out.get("critic_verdicts") or []
                    last = vs[-1] if vs else {}
                    attrs["supportdesk.critic.verdict"] = \
                        last.get("verdict")
                    attrs["supportdesk.critic.reasons"] = \
                        last.get("reasons")
                    attrs["supportdesk.critic.source"] = \
                        last.get("source")
                    attrs["supportdesk.critic.rejections"] = \
                        out.get("critic_rejections")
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
    cg.log(f"\n===== TEAM GRAPH CASE {name} (team graph) =====")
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
