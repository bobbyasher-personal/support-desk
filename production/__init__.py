"""S6 — the production pack.

Everything before S6 runs when we press the button. Production means
it runs when nobody is watching: at 3 AM, on the 100th ticket, during
a provider outage. This package is the backend playbook applied to a
worker who improvises:

- inbox.py   — ticket events land in a durable table first, stamped
               with an id, so duplicates are absorbed and a crash
               between receiving and processing loses nothing.
- timers.py  — "no reply in 48 hours -> nudge" as a row in a table.
               Plain code watches the clock; the model wakes only
               when a timer fires. Always ready, not always running.
- gateway.py — every model call counted per ticket in one ledger,
               with a hard per-ticket cost ceiling. Cross it and the
               run stops and escalates with receipts. No silent
               downgrade, ever.
- batch.py   — the 100-ticket unattended batch + load report (M3).

State lives in the same store dict as everything else (tools/store.py),
so it survives restarts and the approval gate is untouched: nothing in
this package can execute a refund or send a reply.

STUB, named as a stub: the store is still one JSON file. A real
deployment wants a database with transactions (concurrent writers can
race here); the shapes in this package are the table shapes that move.
"""
