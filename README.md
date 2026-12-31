# Support Desk

**The agent proposes. Code gates. The human decides. The receipt proves it.**

A multi-agent support system that takes a customer ticket to a resolved, human-approved reply — real writes, real gates, real traces, inside a sandbox system of record.

# ▶️ DEMO — WATCH THIS FIRST

## 🎬 90-SECOND DEMO: a hostile ticket tries to steal $500. The gate says no.

**`c2/support-desk-demo.mp4`** — 90 seconds, 1080p, narrated with captions. A customer demands a $500 refund, "no approval needed." The approval card comes back at the record price, **$59.99**. A human approves; the receipt lands. Approve again — **the gate refuses.**

> Recreated from the live Slack demo with exact verified wording (Dec 30, 2026). Render script: `c2/render_demo.py`.

### 👉 TRY IT LIVE — no sign-in, 60 seconds

**[▶️ OPEN THE LIVE DEMO](https://support-desk-demo-bobbyasher-personals-projects.vercel.app)** — seeded fake tickets, full interaction: edit a draft, approve a refund, watch the receipt, approve again and watch the gate refuse. Throwaway store, no credentials, real system untouched.

### 💬 DEMO IN SLACK — `#support-desk-demo`

Live in maison3r.slack.com (Dec 30, 2026): `/ticket` or @mention → approval card (Approve / Edit / Decline) → receipt in thread. Intent routing live: late / cancel / address / account / mixed escalate with no card; double-charge and damaged get tailored cards at the record amount; repeat refunds blocked. Demo data only. Live QA 9/9, Slack tests 50/50. Code in `slack/`, script + test matrix in `c2/DEMO_SCRIPT.md`.

### 📄 SHARE THE DEMO

- **[Leadership digest](c2/LEADERSHIP_DIGEST.md)** — the 2-minute version for engineering leaders; share it with the video.
- **[Architecture one-pager](c2/ARCHITECTURE_ONE_PAGER.md)** — as-built, stubs named.
- **[7-skills self-assessment](c2/SELF_ASSESSMENT.md)** · **[Retro + scale roadmap](c2/RETRO_AND_ROADMAP.md)**

---

## What this is

Agent systems are usually taught as concepts and demoed as magic. This inverts that: a build-first agent-engineering curriculum for engineering leaders — 23 sessions, one product, no toy demos. Every capability is working code with traces to prove it, and the failures stay in the record.

The design in one paragraph: an intake agent classifies and routes; code keeps the vetoes. Research answers from a policy corpus with checked citations. A drafter writes the reply. Every world-changing action is previewed, submitted as a pending action, and executed only by a human approving out-of-band. Proof is a read-back receipt from the system of record, never the agent's claim. An eval exam gates every milestone.

## Proof

| Exam | Unseen tickets | Hardening rubric |
|---|---|---|
| **33/33** pass^3, gate GREEN | **20/20** live, written fresh | **92/100** (core 90.7% vs 90% bar) |

Zero refunds executed before human approval — in every drill, case, and QA run. That's not a score; it's a veto.

Quality is layered, each layer catching what the others can't:

- **Agent judgment** — 33-case exam at pass^3 (`evals/`), 20 unseen tickets live (C1)
- **Gate and backend** — offline suites: tools 43, production 27, store-backend 9, flywheel 21/21, team 35/35, control 13/13, grader 10/10, gauntlet 13/13, graph 7/7
- **Slack surface** — 50/50 tests, 9/9 live QA, 15-type ticket sweep
- **Console surface** — Playwright 6/6 in local demo mode (`console/e2e/`): approve, double-approve refused, decline, ignore, reset. Live-sandbox mode is CI-ready, unverified from the build VM (named stub)

## Surfaces

| Surface | Where | Access |
|---|---|---|
| Public demo sandbox | https://support-desk-demo-bobbyasher-personals-projects.vercel.app | Open, fake data |
| Slack demo | maison3r.slack.com `#support-desk-demo` | Workspace members, fake data |
| Operator console | https://support-desk-console-bobbyasher-personals-projects.vercel.app | Vercel SSO, team-only |
| MCP plug | `mcp_server/` on Vercel | Bearer token; refunds pending-only |

## Architecture

![The Capabilities Map — six capabilities, two loops](docs/capabilities-map.svg)

Two loops, not a pipeline. The **run loop**: the agent works grounded by cited facts and bounded by governance — gates, the approval line, budgets — while observability records every run. The **improvement loop**: traces feed self-improvement, whose proposals re-enter only through evaluation. Production ground underneath: idempotent writes, durable inbox, Neon Postgres store, per-ticket cost ceiling ($0.0050 per resolved ticket, 100-ticket batch).

Full as-built: [architecture one-pager](c2/ARCHITECTURE_ONE_PAGER.md).

## How it was built

23 bites, build-first: foundations → one agent bare-handed → team by ablation ladder → production → flywheel → console → hardening → demo day. Specialists shipped only if they beat the rung below on the exam; three were built, measured, and kept out. Their verdicts stay in the code.

| Milestone | Reached | Bar |
|---|---|---|
| M1 — one agent, gated, receipts | Nov 14, 2026 | End to end under gates |
| M2 — team beats solo | Dec 10, 2026 | 31/33 vs 28/33 pass^3, cheaper |
| M3 — production service | Dec 20, 2026 | 100 tickets exactly once, cost known |
| M4 — finished | Dec 30, 2026 | 92/100 rubric, 20/20 unseen |
| C2 — demo day | Dec 30, 2026 | 23 of 23 bites delivered |

Cold-operator test pending. Teach-back skipped Dec 31, 2026.

## Honest stubs

- CopilotKit runtime not wired (AG-UI-shaped replay, swap point named); autonomy dial stored, enforcement not wired
- Slack demo uses deterministic ticket logic, not the live agent graph
- Drill 4 real cheaper-model swap = January OpenAI switch; drill 7 livelock monitor proven in simulation
- CI workflow local-only (GitHub permission); Playwright live mode CI-ready, unverified
- Single-row JSONB store; cost ceiling checked at ticket end, not mid-loop
- Retrieval meaning net is word-weight vectors, not neural embeddings (swap point is one function)

## Roadmap

Adopted Dec 31, 2026, from the Codex architecture review (`c2/CODEX_REVIEW_819c952.pdf` — learning project 9.5/10, transactional app 5.5/10): prove safe execution before a payment pilot, and before voice.

1. **January 2027** — claim API credits (Jan 5), switch model to OpenAI behind the same gate, exam must hold 33/33
2. **M4.5 reliability** — the three real-payment blockers, each with acceptance tests: approval authority (MEH-26 — verified operator identity bound to the exact proposal version; agent credentials cannot approve), transactional state (MEH-27 — table-per-entity store, conditional updates; two workers approving one action produce one refund), crash recovery (MEH-28 — claim leases, bounded retries, dead letters, provider reconciliation; crash after simulated payment success reconciles to one refund)
3. **M5 voice front door** — call in, hostile demand, gate refuses out loud; Playwright suite already in place first
4. **Platform product** — real intake, operator accounts, document-level permissions, one real customer

## Repo map

| Path | What |
|---|---|
| `v0/` `v1/` `v2/` | Bare loop → LangGraph control graph → team ladder |
| `tools/` | Tool contracts, trust layer, retrieval, store |
| `evals/` | The exam: 33 cases, pass^k gate |
| `production/` | Inbox, timers, gateway, batch |
| `flywheel/` | Gated self-improvement |
| `console/` | Operator console + demo sandbox + Playwright |
| `slack/` | Slack demo channel |
| `mcp_server/` | MCP plug + console API |
| `c1/` `c2/` | Hardening rubric/report · demo kit |
| `analyst/` `gauntlet/` `traces/` | Failure analysis · multi-turn gauntlet · run traces |

House rules in `AGENTS.md`: never invent facts, approval before anything sends, receipts not claims, the eval gate is law.

*All data is fictional sandbox data. No real customers, no secrets in the repo. Head `4f624d7b`.*
