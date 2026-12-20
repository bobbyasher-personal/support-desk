"""S6 — timers: the agent sets a follow-up, plain code watches the clock.

"No reply in 48 hours -> nudge the customer" is a row in a table, not
a process sitting awake. A cheap scheduler calls tick() whenever it
likes (cron, a request, a batch loop); tick turns every due timer
into an inbox event and marks it fired. The model wakes only when
that event is claimed. Polling with the model would be 1,440
wake-ups a day burning context on nothing — this is the alternative.

Scheduling is idempotent by key: setting the same follow-up twice
returns the original timer. Firing is idempotent too: the inbox
event_id is derived from the timer key, so even if tick runs twice
(or crashes between firing and marking), the inbox absorbs the
duplicate and exactly one follow-up run happens.

Records live in the store dict under "timers".
Status flow: pending -> fired. Not-yet-due timers are untouched.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import inbox  # noqa: E402
import store as store_mod  # noqa: E402


def schedule(key: str, due_at_iso: str, kind: str, payload: dict):
    """Set a timer. Returns (record, created); a repeat key returns
    the original timer unchanged."""
    store = store_mod.load_store()
    timers = store.setdefault("timers", [])
    for record in timers:
        if record["key"] == key:
            return record, False
    record = {
        "key": key,
        "due_at": due_at_iso,
        "kind": kind,
        "payload": payload,
        "status": "pending",
        "fired_event_id": None,
    }
    timers.append(record)
    store_mod.save_store(store)
    return record, True


def tick(now_iso: str) -> list:
    """Fire every due timer into the inbox. Returns the event ids
    created (absorbed duplicates are not listed — they already ran).

    ISO timestamps compare correctly as strings when they share a
    format/offset, which is the contract here: callers pass UTC ISO.
    """
    store = store_mod.load_store()
    due = [t for t in store.get("timers", [])
           if t["status"] == "pending" and t["due_at"] <= now_iso]
    fired = []
    for timer in due:
        event_id = f"timer:{timer['key']}"
        _, created = inbox.receive(event_id, timer["kind"], timer["payload"])
        # Re-read: receive() saved its own copy of the store.
        store = store_mod.load_store()
        for record in store.get("timers", []):
            if record["key"] == timer["key"]:
                record["status"] = "fired"
                record["fired_event_id"] = event_id
        store_mod.save_store(store)
        if created:
            fired.append(event_id)
    return fired
