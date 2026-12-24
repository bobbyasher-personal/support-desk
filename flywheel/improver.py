#!/usr/bin/env python3
"""Harness loop: the Improver (deep-agent shape, proposing only).

Plan -> curated trajectories -> per-cluster analysis -> proposals
(Three-Gulfs cause tag + new golden case each) -> GEPA scoring of
prompt variants on the same held-out set -> human approves -> gate.
It proposes only; measurement and the human dispose (the law).

Named stub: cluster analysis is structured code over trace/eval
records, not a live model deep-agent fan-out — the shape (planning
list, trace filesystem, per-cluster pass) is real, the per-cluster
reader is deterministic. Swap point: `analyze_cluster`.
GEPA scoring here is an offline deterministic scorer over held-out
repeat questions; the live 33-case exam remains the shipping gate.
"""
import collections, hashlib, json, os

GULFS = {"comprehension": "read more traces before fixing",
         "specification": "tighten the requirement or the grader",
         "generalization": "measure the rate, then stronger intervention"}


def curate_trajectories(trace_paths):
    """Curated set: verified outcomes only, deduplicated by
    (case, outcome), failures and successes both represented,
    junk (unreadable / no outcome) excluded and counted."""
    from .dreaming import trace_outcome
    seen, kept, junk = set(), [], 0
    for path in trace_paths:
        outcome = trace_outcome(path)
        if outcome is None:
            junk += 1
            continue
        case = os.path.basename(path).split("-")[-2] if "-" in path else path
        key = (case, outcome)
        if key in seen:
            continue
        seen.add(key)
        kept.append({"trace": path, "case": case, "outcome": outcome})
    return kept, junk


def cluster(trajectories):
    by = collections.defaultdict(list)
    for t in trajectories:
        by[t["outcome"]].append(t)
    return dict(by)


def analyze_cluster(outcome, members):
    """Deterministic per-cluster reader (named stub for model fan-out)."""
    gulf = {"approved": "generalization", "resolved": "generalization",
            "escalated": "comprehension", "rejected": "specification",
            "approval_rejected": "specification"}.get(outcome, "comprehension")
    return {"cluster": outcome, "size": len(members), "gulf": gulf,
            "fix_route": GULFS[gulf],
            "evidence": [m["trace"] for m in members]}


def make_proposal(kind, title, change, gulf, evidence, golden_case):
    if gulf not in GULFS:
        raise ValueError(f"gulf must be one of {sorted(GULFS)}")
    pid = "prop-" + hashlib.sha256(
        (kind + title + change).encode()).hexdigest()[:10]
    return {"proposal_id": pid, "kind": kind, "title": title,
            "change": change, "gulf": gulf, "fix_route": GULFS[gulf],
            "evidence": evidence, "new_golden_case": golden_case,
            "status": "proposed"}


# --- Judge alignment (Dec 19, 2026 rule) -------------------------------
def judge_agreement(judge_labels, human_labels):
    """Measured agreement on labeled examples. No verdict ships
    without this number attached."""
    if len(judge_labels) != len(human_labels) or not human_labels:
        raise ValueError("need equal, non-empty labeled sets")
    agree = sum(1 for j, h in zip(judge_labels, human_labels) if j == h)
    return agree / len(human_labels)


def judge_verdict(score, agreement, threshold=0.85):
    """A model-graded verdict carries its judge's agreement rate;
    below threshold the verdict is inadmissible, whatever it says."""
    return {"score": score, "judge_human_agreement": round(agreement, 3),
            "admissible": agreement >= threshold}


# --- GEPA discipline ----------------------------------------------------
def gepa_score(variant_fn, held_out):
    """Score a prompt/rule variant on the SAME held-out set as the
    baseline; keep only measured winners. Offline deterministic
    scorer (named); live exam is the shipping gate."""
    results = [variant_fn(case) == case["expected"] for case in held_out]
    return {"passed": sum(results), "total": len(results),
            "rate": sum(results) / len(results) if results else 0.0}


def decide(proposal, baseline, variant, human_approved):
    """The law in code: ship only if measured win AND human approved.
    A tie at any cost does not ship (S4 ladder rule)."""
    if variant["passed"] <= baseline["passed"]:
        proposal["status"] = "rejected"
        proposal["decision_reason"] = (
            f"no measured win on held-out set "
            f"({variant['passed']}/{variant['total']} vs baseline "
            f"{baseline['passed']}/{baseline['total']})")
    elif not human_approved:
        proposal["status"] = "awaiting_human"
        proposal["decision_reason"] = "measured win; human approval pending"
    else:
        proposal["status"] = "accepted"
        proposal["decision_reason"] = (
            f"measured win {variant['passed']}/{variant['total']} vs "
            f"{baseline['passed']}/{baseline['total']} + human approval; "
            "live exam gate still required before shipping")
    return proposal


def plan():
    return ["1. curate trajectories (verified, deduped, both outcomes)",
            "2. cluster by outcome; tag Three-Gulfs cause per cluster",
            "3. draft proposals + new golden cases from evidence",
            "4. GEPA-score variants on the same held-out set",
            "5. judge verdicts only with measured human agreement",
            "6. human approves; eval gate verifies; ship or bin"]
