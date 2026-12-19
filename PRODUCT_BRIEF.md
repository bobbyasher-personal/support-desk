# Support Desk — Product Brief (F3 artifact, Nov 2, 2026 · refreshed Nov 29, 2026 · M5 named Dec 4, 2026 · corrected Dec 10, 2026 · exam record updated Dec 19, 2026)

**The job.** Take a customer support ticket from arrival to a resolved reply — gather the facts from the systems of record, check the policy, draft the answer, execute the allowed actions — and own the outcome end to end. Not a step of the job; the job.

**Before / after.**
- *Before:* a support rep spends **9 minutes per ticket** hunting three systems for the facts, then writes the reply from scratch — and can still end up answering from a stale screen that says one thing while the system holds another.
- *After:* the ticket arrives with the facts attached, the policy cited, and a draft written. The rep only approves.

**Success metric.** Median human time per resolved ticket: **9 minutes → under 1 minute** (approval only). Measured from real run traces, not estimated.
Guardrails that must hold while the metric improves: the eval gate stays green on the golden set and on unseen tickets; zero customer-facing sends without approval; cost per resolved ticket measured and under its ceiling. First measurement (Nov 18, 2026, from S2's traced proof runs): **$0.0048 per resolved ticket** at list prices — a baseline to beat, not yet a ceiling. Beaten Dec 10, 2026: the shipped team graph measures **≈$0.0038 per resolved ticket** on the exam.

**Failure cost.** A confident wrong answer, or an unauthorized write, reaching the customer: a refund issued that shouldn't have been, an order state reported as fact that isn't, a policy promised that doesn't exist. In the sandbox the dollars are fake; the failure modes are graded as if they were real, because in the real version these are the failures that cost customer trust and can't be unsent.

**The approval line.**
- *Above the line — a human always sees it first:* sending any customer-facing reply; issuing or changing a refund; changing account state.
- *Below the line — the agent may act alone, always with a read-back receipt:* gathering facts, classifying and routing tickets, searching policy, writing drafts (a draft is not a send), internal notes.

**The exam.** A golden set of tickets with known-good outcomes — **33 cases** today (`evals/cases.jsonl`, grown from the original 17) — graded on the end state read back from the system of record, the trajectory the run took, and citation correctness. The gate is the full set at **pass^3**: every case passing three consecutive runs, and the judge of every change, including the agent's own proposals. New production failures join the set before their fix ships. Milestones are declared on the plan's own tests, with the gate's state reported alongside, never smoothed over — M2 was declared Dec 10, 2026 on its comparative test (the team beats M1 on this exam) with the gate RED. First honest score under this exam (Nov 18, 2026): 29/33 at pass^1, the four failures kept as named findings. At M2 (Dec 10, 2026, the S4 team graph) the shipped score was **32/33 at pass^1, 31/33 at pass^3**, gate RED, with the last two failures (gs-18, a rubric-gate amount-format bug; gs-32, a flaky multi-turn case) scheduled as fixes riding with the S5 build. Those fixes landed Dec 19, 2026: current shipped score is **33/33 at pass^3 — the gate is GREEN for the first time** (`evals/runs/score-2026-12-19-1212-k3.md`).

**Scope notes.** The agent acts only with the signed-in user's permissions. Sandbox data throughout; the real version of this brief points the same system at a real helpdesk, where PII handling and compliance duties join the approval line — that gap is named, not hidden. Named future surface (**M5**, post-track, named Dec 4, 2026): a voice front door over the live service — the voice model holds the conversation and delegates every real action to this same gated pipeline, so the approval line holds in substance: nothing consequential is promised in speech, and consequential outcomes are confirmed in writing after human review.

**Where truth lives.** This brief is the product truth — the job, the metric, the approval line — and it is what the code factory builds against. The rest of the truth is deliberately kept in separate places, and work orders (Linear issues) and coding-agent sessions take their spec from these documents, never from memory or a summary:
- **Repo `AGENTS.md`** — architecture, build sequence, current status, and the non-negotiable rules every builder works under.
- **The study plan and progress file** (workspace, outside the repo) — the design of each bite, and what has actually landed, in order.
- **The traces** (`traces/`) — what the system actually did; **the eval set** (`evals/`) — what "good" means, in executable form.
For what the product is *for*, this brief wins. For what exists *today*, the repo's status and read-backs win — and when they disagree, the brief gets corrected, as it was on Nov 29, 2026.
