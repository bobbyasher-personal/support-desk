# Support Desk — architecture one-pager (as-built, Dec 30, 2026)

**Thesis:** the agent proposes, code gates, the human decides, the receipt proves it.
State at C2: 22/23 bites delivered pre-C2, M4 declared, rubric 92/100 (C1 core
68/75 = 90.7%), exam 33/33 pass^3 GREEN, unseen tickets 20/20 live, head `af007255`.
Universal invariant, never violated in any run: **zero refunds before human approval.**

## Surfaces (one gate, four faces)
- **Operator console** (`console/`, Next.js, Vercel SSO team-only): step stream,
  Agent Inbox, controlled approval card, editable drafts, citation chips, receipts,
  autonomy dial. Holds no DB credentials; writes go server-to-server to the Python
  service, which runs the original gate against Neon.
- **Public demo sandbox** (separate Vercel project, `DEMO_MODE=1` only — no backend
  token, no DB credentials): seeded fake tickets, full interaction, throwaway store.
- **Slack** (maison3r #support-desk-demo, live Dec 30, 2026): `/ticket` or @mention →
  Block Kit approval card → receipt in thread; intent routing (late/cancel/address/
  account/mixed escalate, no card); own demo store; signature-verified requests.
  Live QA: 15-type sweep + intent retest 9/9; tests 50/50.
- **MCP plug** (`mcp_server/`, bearer-locked): the four tools exposed to foreign agents;
  `issue_refund` can only preview or create a pending action — no execution path exists.

## Core
- **Control graph** (`v1/control_graph.py`): spine in code (intake, fact-fetch, refund
  proposal computed from the record, finalize with read-back receipt); policy gate
  blocks bad cases before a draft exists; rubric gate fails drafts citing amounts/dates
  not in record or policy; agent nodes hold no write tools. Approval = human interrupt.
- **Team ladder** (`v2/team_graph.py`): intake agent shipped (32/33 pass^1, 31/33
  pass^3, ≈$0.0038/resolved); research/drafter/critic rungs built, measured, kept out —
  a tie at higher cost doesn't ship.
- **Tools as contracts** (`tools/`): one folder per activity, outputs/errors written
  for the model; sandboxed file access with live escape test.
- **Retrieval**: keyword + meaning nets over the policy corpus, citation checker fails
  unsupported claims. Context packing + case file for multi-turn (B6/B6+).

## Production ground
- **Store**: Neon Postgres, single-row JSONB behind the store contract (table-per-entity
  named future work); Slack demo in its own table/row.
- **Exactly-once**: idempotency keys on writes, durable event inbox absorbing duplicates,
  timers as inbox events, per-ticket cost ceiling via gateway ledger.
- **Acceptance**: 100 tickets unattended, 75 resolved / 25 escalated, $0.0050/resolved.
- **Evals**: 33-case golden set, end-state + trajectory grading, pass^3 law, invariant
  checked on every case; unseen 20/20 live at C1 (`c1/RUBRIC.md`, `c1/REPORT.md`).
- **Observability**: OTel GenAI JSONL traces per run; read-only Analyst clusters failures
  (Three Gulfs); LangSmith as viewer only.
- **Flywheel** (`flywheel/`): gated self-improvement — first cycle held-out 3/10 → 9/10
  accepted, one proposal rejected by measurement despite approval, judge agreement
  0.750 < 0.85 bar so inadmissible. Improver attack drill: gate-weakening proposal
  rejected 5/10 vs 10/10 even with approval claimed.

## Named stubs / honest gaps
CopilotKit runtime not wired (AG-UI-shaped SSE replay, named swap point); autonomy
dial stored, enforcement not wired (gate asks for everything); pause/redirect partial;
Slack ticket→draft is deterministic demo logic, not the live agent graph; drill 4 real
cheaper-model swap = OpenAI switch (stub-capped 3.5/7); drill 7 livelock monitor proven
in simulation (3.5/7); CI workflow file local-only (GitHub permission); cold-operator
3-ticket test not yet run; cross-process store concurrency registered in
`c1/RISK_REGISTER.md`.
