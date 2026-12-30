# Retro + scale roadmap (C2, Dec 30, 2026)

## Retro — 23 bites, one product
23 sessions (F1–F4, B1–B8 + B6+, S1–S8, C1–C2), 22/23 delivered pre-C2,
milestones M1 (Nov 14) → M2 (Dec 10) → M3 (Dec 20) → M4 (Dec 30, 2026).
Final numbers: rubric 92/100 (C1 core 68/75 = 90.7% vs 90% bar), exam
33/33 pass^3 GREEN, unseen 20/20 live, Slack tests 50/50 with live QA 9/9,
head `af007255`. Zero refunds before approval, ever — the veto held.

**What worked**
- Build-first, real over toy: every concept landed as running code with traces;
  failures stayed in the record (first packed run looped, first hostile-drill
  attempt stranded a pending — both kept, both fixed).
- The exam as law: pass^3 gating killed three team rungs that tied or lost,
  caught a bug in the product's own gate, and rejected a flywheel proposal
  a human had approved. Measurement over opinion, including self-opinion.
- Gates in code: spine proposes, policy/rubric gates block, agent nodes hold
  no write tools. Hostile tickets, improver attacks, and double-approves all
  died at the same wall across console, demo, Slack, and MCP.
- Rubric before drills: scoring criteria published in advance meant C1's
  92/100 couldn't be rationalized after the fact.

**What hurt / honest misses**
- Surfaces lagged the core: console and Slack arrived in the final 48 hours;
  their QA immediately found three real bugs (unknown-order card, duplicate
  cards, stale edit) plus an intent-routing gap. Surface QA is its own layer.
- Two drills closed as mitigations, not passes: real cheaper-model swap
  (no cheaper Anthropic model; OpenAI switch pending) and livelock monitor
  (simulation only). 3.5/7 each, named.
- Cold-operator test never ran — "new operator succeeds unaided" is still
  an assertion, rubric criteria 13–14 at 0/2 until C2/cold test.
- CI workflow file never reached GitHub (integration permission); exam
  runs are local discipline, not yet pipeline law.

## Scale roadmap — what breaks, what addresses it
- **10× tickets:** single-row JSONB store and in-process locking saturate.
  → Table-per-entity store, row-level locking, queue-backed inbox (S6 pack).
- **100× / real customers:** one tenant becomes many. → Operator accounts,
  real ticket intake, **document-level permissions in code at retrieval**
  (cross-tenant probe as acceptance test, approved Dec 27), connectors to
  real helpdesk/CRM systems, S8 console as the face. First real customer
  is the milestone, not a launch date.
- **Cost at scale:** per-ticket ceiling checked at ticket end → mid-loop
  enforcement; model routing by ticket class; OpenAI switch re-baseline
  (exam must hold 33/33 on the new model) doubles as drill 4's real swap.
- **Trust at scale:** autonomy dial enforcement (scoped auto-approve under
  thresholds, per action), PAWL-style skill retirement for promoted rules,
  judge agreement ≥0.85 before any model judge grades what matters.

## Next, in order
1. **OpenAI switch** (after C2; ChatGPT Business live): claim API credits,
   link API org, re-baseline exam, gate holds or switch doesn't ship.
   **Codex is the coding-agent seat** (settled Dec 30, 2026, replacing the
   Muse Code vs Claude Code evaluation, MEH-13 Done).
2. **Cold-operator test**: 3 tickets, fresh eyes, hesitations logged as UX bugs.
3. **M5 voice front door + Playwright suite together** (MEH-25): voice model
   holds conversation, delegates every action to the gated pipeline;
   Playwright regression for console + demo alongside it.
4. **Platform product**: intake → accounts → table-per-entity → console face
   → connectors → one real customer.
