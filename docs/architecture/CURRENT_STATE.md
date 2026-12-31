# Current state (M4.5 Phase 0, Dec 31, 2026)

Surfaces: operator console (Vercel SSO), public demo sandbox (throwaway),
Slack demo (own seeded store), MCP (bearer-locked). Agent proposes;
code gates; human approves; receipt proves.

Observed defects (Codex review 819c952, verified in code):
1. Approval authority: console API shares MCP bearer; approver label
   accepted from request body, fallback "operator"
   (`mcp_server/console_api.py`). Service cannot prove who approved.
2. Shared-state writes: Neon single-row JSONB / JSON file, process lock
   only (`tools/store.py`). Cross-process writers can overwrite.
3. Recovery: inbox claim has no lease (`production/inbox.py`); a dead
   worker strands claimed events. No provider idempotency/reconcile.
4. Orphan proposals: pending refund can outlive failed drafting;
   escalation signal exists, execution hold does not.

Plausible risks (not observed): provider success before receipt record
double-pay on blind retry; concurrent double-approve across workers.

Preserved: sandbox/demo/Slack isolation, exam 33/33 path, tool contracts.
