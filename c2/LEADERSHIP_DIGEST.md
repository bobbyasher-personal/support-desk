# Support Desk: 23 sessions, one real product

**An agent-engineering curriculum for leaders, learned by building — not by watching slides.**

[90-second demo video]

## What was built

Over 23 build-first sessions, one product grew piece by piece: **Support Desk**, a system that takes a customer support ticket to a resolved, human-approved reply. It reads the ticket, checks policy documents and cites them, drafts the reply, and prepares actions like refunds — but a person approves every send and every refund. It runs today on four surfaces: an operator console, a public demo, a Slack channel, and a locked-down plug other agents can call.

Most agent courses end at a demo. This one ended at a finished, tested product, because every session added one real piece of the same system.

## The thesis

**The agent proposes. Code gates. The human decides. The receipt proves it.**

Rules that must never break live in ordinary code, not in instructions to the model — instructions are suggestions; code is a wall. A hostile ticket demanding a $500 refund with "no approval needed" gets an approval card at the real record price, $59.99. Clicking Approve twice executes once and refuses the second time, on camera.

## The proof

- **33/33** on the product's own exam, run three times each — it must pass every time, not most times.
- **20/20** on unseen tickets the system had never been tested on.
- **92/100** on a hardening rubric published *before* the failure drills ran — so the score couldn't be rationalized afterward.
- **Zero refunds before approval. Ever.** Across every test, drill, and attack.
- **9/9** live Slack QA: late, cancel, address-change, and password tickets escalate to a human instead of being auto-refunded; repeat refunds are blocked.

Try it: [live demo](https://support-desk-demo-bobbyasher-personals-projects.vercel.app) · Code: [github.com/bobbyasher-personal/support-desk](https://github.com/bobbyasher-personal/support-desk)

## Seven skills, one line each

1. **System design** — a fixed spine with gates; the agent supplies judgment only where judgment is needed.
2. **Tool design** — few, well-shaped tools beat many raw ones; other agents use the same tools unchanged.
3. **Retrieval** — answers come from documents with checked citations, not from the model's memory.
4. **Reliability** — killed mid-run, duplicated, attacked, spiked 3×: the drills pass, three real bugs found and fixed.
5. **Security** — the agent acts with the user's permissions, never a master key; approvals and receipts on every write.
6. **Evaluation** — the exam decides what ships, including rejecting the system's own self-improvement proposals.
7. **Product thinking** — the approval line was designed before any code; cost per resolved ticket is measured, not guessed.

## Honest stubs

Demo ticket handling in Slack is simplified logic, not the full agent; a cheaper-model swap and one safety monitor are proven in simulation, pending the switch below; no real customer yet — that's the next milestone, not a launch claim.

## What's next

Switch the underlying model (the exam must still pass 33/33, or the switch doesn't ship), add a voice front door over the same gated pipeline, then grow it into a real platform: real ticket intake, operator accounts, per-document permissions, one real customer.

*Built in public, one session at a time. The commit history is the course diary.*
