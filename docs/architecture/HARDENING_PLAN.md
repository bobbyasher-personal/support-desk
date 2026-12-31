# Hardening plan (M4.5, MEH-26/27/28)

Phase 1 approval authority → Phase 2 transactional state →
Phase 3 crash recovery. Each phase: small change + acceptance tests
in `reliability/test_reliability.py`.

Acceptance: agent/unverified cannot approve; changed/expired action
needs new decision; two workers approving one action = one refund;
unrelated writes survive; crash after claim / around commit / after
provider success recovers with one financial effect + complete audit.

Implementation: `reliability/core.py` (SQLite transactional core,
stdlib only) proves the semantics deterministically. Porting the
same schema/constraints to Neon Postgres + wiring console auth to a
real identity provider + deploy = named stub, needs explicit
authorization. Existing demo/Slack/exam paths untouched.
