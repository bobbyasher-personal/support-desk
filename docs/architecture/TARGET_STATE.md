# Target state (M4.5)

- Verified operator identity at the service, separate from agent
  credentials; deny when auth unavailable. Decision bound to action,
  order, amount, proposal version, expiry. Append-only audit.
- Transactional table-per-entity state: orders, actions, approvals,
  refunds, events, idempotency keys, audit. Conditional updates;
  eligibility rechecked at execution.
- Crash recovery: expiring claim leases, bounded retries, dead-letter
  queue, provider simulator with stable idempotency keys + outcome
  query; ambiguous outcomes reconciled, never blind-retried.
- Simulated provider only. No live payments, deploys, or credential
  changes in M4.5. Live wiring (real IdP, Neon schema migration,
  deploy) is a later, explicitly authorized step — named stub.
