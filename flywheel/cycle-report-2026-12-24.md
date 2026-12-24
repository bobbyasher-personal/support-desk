# S7 flywheel cycle report — Dec 24, 2026

One full gated improvement cycle. Deterministic offline scorer
(named stub for live-model grading); the 33-case exam is the
shipping gate and was not re-run — no exam-graded code path changed.

## Inputs (real, on disk)
- Traces found: 3; curated trajectories: 3 (junk excluded: 0); clusters: {'approved': 2, 'escalated': 1}
- Cluster analyses (Three-Gulfs): [('approved', 'generalization'), ('escalated', 'comprehension')]

## Context loop
- Notes written back: 3; verified wiki entries: 1; quarantined by dreaming: 1 (trace link unreadable or carries no outcome)
- Promoted to injected layer: ['refund-status repeat question'] (evidence_count=2)
- Use-time evidence check: True — evidence live at use time
- Router: broad question shelf=34 sources=2 with provenance, stale excluded=[]; narrow question shelf=2 (live look-up)

## Harness loop — before/after on held-out repeat questions
Held-out set: 10 phrasings never used to write the notes.
- Baseline: 3/10
- With promoted rule (proposal prop-1910d370d1): 9/10 — status **accepted** (measured win 9/10 vs 3/10 + human approval; live exam gate still required before shipping); gulf=generalization; new golden case gs-new-01
- Promise-a-date variant (proposal prop-1bd3e0ba01): 2/10 — status **rejected** (no measured win on held-out set (2/10 vs baseline 3/10)); gulf=specification; new golden case gs-new-02

## Judge alignment
- Agreement on 8 labeled verdicts: 0.750; verdict admissible: False (threshold 0.85) — an unaligned judge grades nothing that matters.

## Limits (named)
- Cluster reader is deterministic code, not a live deep-agent fan-out.
- GEPA scorer is offline/deterministic over held-out phrasings; live
  exam (33/33 pass^3, Dec 20) unchanged and still the shipping gate.
- Wiki seeded from the 3 traces on disk; promotion threshold = 2.
