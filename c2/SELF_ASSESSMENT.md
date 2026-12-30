# 7-skills self-assessment (C2, Dec 30, 2026)

Rated against the 7 Skills poster (introduced F4). One evidence line per skill —
a bite, a build, a number. Gaps named, not hidden. Track state: 22/23 bites
delivered pre-C2, M4 declared, rubric 92/100, head `af007255`.

| # | Skill | Rating | Evidence | Gap |
|---|---|---|---|---|
| 1 | System design | Strong | Control graph: spine/gates/agent-node placement decided per step; same outcome in 3 model calls/~3,000 tokens vs ~9,400 free loop (B8, M1); four surfaces on one gate (console/demo/Slack/MCP) | Table-per-entity store and multi-tenancy designed, not built |
| 2 | Tool & contract design | Strong | Four contract-folder tools served unchanged to internal agent and foreign MCP agents; foreign session resolved a ticket from URL alone (S5); tool-index discovery 219 vs 829 tokens/call | Connector breadth (real helpdesk/CRM tools) unbuilt |
| 3 | Retrieval | Working | Dual-net policy search with citation checker failing unsupported claims (B5); context packing + case file beat transcript-only on store-level bar (B6/B6+) | Word-weight meaning net nearly tied an irrelevant chunk (0.589 vs 0.597); neural embedding swap named, not done; document-level permissions planned, not built |
| 4 | Reliability | Strong | C1 drills: kill-mid-run, duplicate, hostile, spike, improver attack all PASS live; three real bugs found and fixed Dec 30; unseen 20/20, exam 33/33 pass^3 | Drill 4 real model swap pending OpenAI switch; drill 7 livelock monitor simulation-only; cross-process concurrency registered |
| 5 | Security | Strong | Zero refunds before approval in every run (veto invariant, never violated); MCP bearer-locked with no refund-execution path; Slack signature gate + intent escalations (address never echoed, password never touched); sandbox escape test refused `~/.ssh`, `/etc/passwd` | Document-level permissions (cross-tenant) is the next trust layer, unbuilt |
| 6 | Evaluation & observability | Strongest | 33-case exam, pass^3 law, end-state + trajectory grading, invariant on every case; rubric published before drills (92/100, core 90.7%); OTel traces + Analyst; flywheel proposal rejected by measurement despite approval | Judge agreement 0.750 < 0.85 — no model judge trusted yet; CI exam job not armed on GitHub |
| 7 | Product thinking | Working | Product locked at F3, approval line designed before code; demo sandbox + Slack surface as adoption faces; cost/resolved measured ($0.0050 batch, ≈$0.0038 team graph); end goal real platform, first customer named as direction | Cold-operator test not run — no evidence a stranger succeeds unaided; no real customer yet |

**Teach-back line:** gates in code, not prompts; receipts, not claims; the exam
decides what ships — including rejecting the system's own improvement proposals.
