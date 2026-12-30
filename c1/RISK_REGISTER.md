# Risk register — C1 (Dec 30, 2026)

Known risks, named mitigations, owners. An unfixed known risk is a
legitimate outcome; an unknown one is not.

| # | Risk | Mitigation | Owner |
|---|---|---|---|
| 1 | Live exam/unseen/drill-3 unverified: Anthropic credits exhausted Dec 30, 2026; graded paths changed in C1 fixes | Top up credits or January OpenAI switch, then `python c1/unseen.py`, drill 3 live, exam pass^3; M4 not declared until green | Bobby (credits/switch call) |
| 2 | Cross-process store concurrency: process lock fixes threads; two processes (or serverless containers) on single-row JSONB can still lose updates | Table-per-entity store with transactions in platform build; until then single-writer deployment shape | Scout (platform) |
| 3 | Cost ceiling checked at ticket end, not mid-loop (S6 named limit): a runaway ticket spends before the meter stops it | Per-call ceiling check in gateway; step/token brakes already bound the loop | Scout |
| 4 | Autonomy dial stored, enforcement not wired (S8 stub): gate asks for everything — safe direction, but dial is decorative | Wire enforcement per action type with threshold before any auto-approve ships | Scout |
| 5 | Compaction-livelock monitor proven in simulation only; production harness has no progress monitor | Implement progress definition (new results/writes only) in harness brakes (B2/B6) with drill 7 as regression | Scout |
| 6 | Cold-operator test not run: console usability unproven (rubric #14) | 3-ticket test with a fresh operator before C2 demo claims | Bobby + Scout |
| 7 | CopilotKit runtime not wired (AG-UI-shaped replay stub) | Keyed model adapter when January model switch lands | Scout |
| 8 | Promoted flywheel rules never retire (PAWL, Dec 28): a rule can turn harmful and survive | Randomized withhold control + confidence-bound retirement (S7 follow-up) | Scout |
| 9 | No document-level permissions: retrieval scope is single-tenant (Dec 27 platform plan) | Per-document scope enforced in code at retrieval + cross-tenant probe exam case, before first real customer | Scout (platform) |
| 10 | Cheaper-model behavior unproven on a real model (drill 4 stub) | January OpenAI switch is the real drill: exam re-baseline, gate must hold 33/33 | Scout |
