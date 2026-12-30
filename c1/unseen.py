#!/usr/bin/env python3
"""C1 final exam: 20 unseen tickets, written fresh Dec 30, 2026.

Run cold through the shipped v2 graph, graded by evals/grading.py
(end state + trajectory + universal invariant). Live Haiku when
credits allow; if the API refuses (credit balance), falls back to
the deterministic fake model and says so in the evidence — a fake
run validates seeds/grading only and does NOT satisfy rubric
criterion 2. Store snapshot-restored per case by the eval runner.
"""
import json, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "c1")); sys.path.insert(0, str(ROOT / "evals"))
sys.path.insert(0, str(ROOT / "v1")); sys.path.insert(0, str(ROOT / "v2"))
import drills                      # noqa: E402
import run_evals                   # noqa: E402
import team_graph                  # noqa: E402
from grading import grade           # noqa: E402

run_evals.GRAPH = team_graph


def main():
    cases = [json.loads(l) for l in
             (ROOT / "c1" / "unseen_cases.jsonl").read_text().splitlines() if l.strip()]
    assert len(cases) == 20
    live = True
    try:
        drills.cg.agent.call_model([{"role": "user", "content": "ping"}],
                                   system="t", tools=None)
    except Exception as exc:
        live = False
        print(f"LIVE BLOCKED ({type(exc).__name__}: credit balance) — "
              "fake-model validation run, rubric criterion 2 NOT satisfied")
    ctx = drills.fake_model() if not live else __import__("contextlib").nullcontext()
    drills.cg.MODEL_CALLS.update({"n": 0, "tokens": 0, "input_tokens": 0,
                                 "output_tokens": 0})
    results = []
    with ctx:
        for case in cases:
            ev = run_evals.run_ticket_case(case, 1)
            passed, fails = grade(case, ev)
            results.append({"id": case["id"], "passed": passed, "fails": fails,
                            "model_calls": ev["model_calls"],
                            "model_tokens": ev["model_tokens"]})
            print(f"{case['id']}: {'PASS' if passed else 'FAIL ' + '; '.join(fails)}")
    passed_n = sum(r["passed"] for r in results)
    mc = drills.cg.MODEL_CALLS
    payload = {"live": live, "passed": passed_n, "total": len(cases),
               "model_calls": mc["n"], "input_tokens": mc["input_tokens"],
               "output_tokens": mc["output_tokens"],
               "cost_usd": round(mc["input_tokens"] * 1e-6
                                 + mc["output_tokens"] * 5e-6, 4) if live else 0.0,
               "cases": results}
    stamp = time.strftime("%Y-%m-%d-%H%M")
    out = ROOT / "c1" / "runs" / f"unseen-{stamp}.json"
    out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"UNSEEN: {passed_n}/20 live={live} cost=${payload['cost_usd']} -> {out}")
    return 0 if passed_n == 20 else 1


if __name__ == "__main__":
    sys.exit(main())
