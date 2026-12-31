# Support Desk — Operator Console (S8)

Next.js (App Router, dark theme) operator console. The agent prepares;
the human decides. **The gate stays in code** (`tools/store.py`); this
surface only carries the click.

## Run
```bash
cd console && npm install && npm run dev   # http://localhost:3100
npm run build && npm run start             # production build, same port
```

## Architecture
- `app/page.tsx` — console UI: plain-language step stream, Agent Inbox
  (pending refunds + drafts: accept / edit-as-revision / decline /
  ignore), **controlled approval card** (fixed layout; agent fills
  amount, order, reason, consequence, what happens on yes/no),
  editable draft cards, citation chips (help-center articles),
  receipts view (refunds + executed actions), autonomy dial per
  action type with threshold, pause-stream control.
- `app/api/state` — read model from `../tools/store.json`
  (override with `SUPPORT_DESK_STORE_PATH`).
- `app/api/approve`, `app/api/draft` — writes go **only** through
  `mcp_server/console_api.py (backend mode)`, which calls the existing gate functions
  (`approve_and_execute`, `set_draft_status`, `add_draft`). The console
  never writes the store itself; there is no refund path except the
  B4 approval gate. Approving an already-executed action is refused
  by the gate (verified Dec 30, 2026 against PEND-0001).
- `app/api/events` — AG-UI-shaped SSE stream
  (`RUN_STARTED`/`STEP_STARTED`/`STEP_FINISHED`/`RUN_FINISHED`) in
  plain language.
- `app/api/settings` — autonomy dial persisted to `.data/settings.json`
  (gitignored).

## Named stubs / limits (honest gaps)
1. **CopilotKit not wired.** Checked Dec 30, 2026:
   `@copilotkit/react-core` 1.93.2 is React-19 compatible, but the
   CopilotKit runtime needs a server-side model adapter + API key;
   the console must not hold model keys, and no key was provisioned
   for it. Instead `/api/events` implements the AG-UI event shape as
   a **replay from store state**, not a live agent run. Swap point:
   replace the replay in `app/api/events/route.ts` with CopilotKit
   runtime / live AG-UI events from the M3 service once a keyed
   runtime endpoint exists.
2. **Autonomy dial enforcement not wired.** The dial is stored;
   auto-approve-under-threshold does not bypass the gate. Every
   refund/send still waits for a click until enforcement passes the
   eval gate.
3. **Pause/redirect:** pause halts the local stream replay only;
   redirect is a disabled stub — the backend has no mid-run steering.
4. **Read path is the store file.** In production the live store is
   Neon Postgres (`DATABASE_URL`, S6); before deploy, `/api/state`
   and `mcp_server/console_api.py (backend mode)` must run against that backend (bridge already
   inherits it via `tools/store.py` when `DATABASE_URL` is set; the
   TS read path does not yet).
5. **No auth.** Local/operator use only until sign-in lands
   (platform phase). Do not expose publicly as-is.
6. Ignore is a local dismiss, not a recorded decision.

## Deploy (needs Bobby's approval — not done)
Console is a separate Vercel project from the MCP service:
```bash
cd console && vercel link   # new project, e.g. support-desk-console
vercel env add DATABASE_URL # after read-path fix (limit 4)
vercel deploy --prod
```


## Deployed (Dec 30, 2026)

Live: https://support-desk-console-bobbyasher-personals-projects.vercel.app
(separate Vercel project `support-desk-console`; Vercel SSO protection
disabled — the console's own password auth is the gate).

- **Auth:** single-operator password (`CONSOLE_PASSWORD` env, sensitive;
  local copy in a chmod-600 file outside the repo), signed HMAC session
  cookie, `proxy.ts` gates every page/API except `/login` + `/api/login`.
- **Data path:** the console holds no DB credentials. Neon env vars on
  the Python project are sensitive-type and cannot be copied between
  projects, so reads/writes go server-to-server to
  `SUPPORT_DESK_BACKEND_URL/api/console/*` with
  `SUPPORT_DESK_BACKEND_TOKEN` (same bearer as the MCP plug), where
  `mcp_server/console_api.py` runs the original `tools/store.py` gate
  against Neon. Direct-Neon mode (`DATABASE_URL`) and local-file mode
  remain in `lib/store.ts` for dev.
- **Deploy:** `python3 ~/workspace/agent-engineering/deploy_console.py`
  (console) and `deploy_support_desk.py` (backend).
- Verified live Dec 30, 2026: unauth 307→/login + API 401, wrong
  password 401, auth state 19 drafts/0 pending/1 refund from Neon,
  PEND-0001 re-approval refused 409, counts unchanged, events 200.

## Auth switch + demo sandbox (Dec 30, 2026)
- Operator: Vercel deployment protection (SSO, team-only) is the gate; `CONSOLE_AUTH=vercel-sso` disables the in-app password prompt on that project. Bobby signs in with his Vercel account. Unauthenticated: 302 to Vercel sign-in (verified).
- Demo: https://support-desk-demo-bobbyasher-personals-projects.vercel.app — separate project, sole env `DEMO_MODE=1` (no backend token / DB credentials). `lib/demo.ts` seeds fake tickets; in-memory throwaway store; banner + reset; gate shape identical (repeat approval 409). Deploy: `python3 ~/workspace/agent-engineering/deploy_console.py support-desk-demo`.
- Verified live Dec 30, 2026: demo approve once + repeat 409 + decline + reset 2/2/0; real store unchanged 19/0/1.

## Playwright regression suite (MEH-25, Dec 31, 2026)

Deterministic browser regression for the demo sandbox — built before
the M5 voice front door so voice adds a surface on a tested base.

```bash
npm run test:e2e        # local console, DEMO_MODE=1, seeded fake data
npm run test:e2e:live   # public demo sandbox (PW_BASE_URL override)
```

6 tests (`e2e/demo.spec.ts`, serial, store reset before each): demo
loads with cards at record prices ($59.99 / $44.99, no $500 anywhere),
approve → receipt lands, approve-again replay refused 409 with exactly
one receipt, draft decline, ignore-leaves-waiting, reset restores seed.

Named stubs: (1) no ticket-submit UI in the sandbox — hostile-ticket
intake is the Slack surface (live QA 9/9, Dec 30, 2026); the gate
property is asserted here on the seeded card. (2) Live run from this
VM: sandbox answers 200 via curl, but headless Chromium cannot tunnel
through the VM egress proxy (`ERR_TUNNEL_CONNECTION_FAILED`) — live
mode is CI-ready and expected green where direct egress exists.
Never point the suite at the operator SSO console or the real store.
