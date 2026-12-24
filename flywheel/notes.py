#!/usr/bin/env python3
"""Context loop, step 1: structured write-back notes.

Every resolved ticket leaves a "what worked" note. A note is a CLAIM;
the trace it links to is the record (dreaming.py verifies). Salience
rule: rules, facts, traps — never state the store can re-read (order
status, amounts owed); those are fetched live, shelf 2.

Schema (all fields required):
  pattern        the repeatable shape, e.g. "refund-status repeat question"
  verified_fact  fact checked against a tool/cited doc during the run
  phrasing       reply wording that landed (approved without edit)
  applicability  when this note may be used (WikiTrace)
  outcome        resolved | escalated | rejected  (from the trace)
  trace_link     path/id of the run trace — evidence, checked at use time
"""
import hashlib, json, os, time

FIELDS = ("pattern", "verified_fact", "phrasing", "applicability",
          "outcome", "trace_link")
OUTCOMES = {"resolved", "escalated", "rejected"}
# State the store can re-read must never be memorized into a note.
FORBIDDEN = ("order_status", "amount_owed", "refund_state", "balance")


def make_note(**kw):
    missing = [f for f in FIELDS if not str(kw.get(f, "")).strip()]
    if missing:
        raise ValueError(f"note missing fields: {missing}")
    if kw["outcome"] not in OUTCOMES:
        raise ValueError(f"outcome must be one of {sorted(OUTCOMES)}")
    for bad in FORBIDDEN:
        if bad in kw:
            raise ValueError(f"note may not carry store state: {bad}")
    note = {f: kw[f] for f in FIELDS}
    note["note_id"] = "note-" + hashlib.sha256(
        json.dumps(note, sort_keys=True).encode()).hexdigest()[:12]
    note["written_at"] = kw.get("written_at") or time.strftime(
        "%Y-%m-%dT%H:%M:%S%z")
    return note


def write_back(resolved_ticket, trace_link):
    """Build a note from a resolved ticket record (dict with pattern,
    verified_fact, phrasing, applicability, outcome)."""
    return make_note(trace_link=trace_link,
                     **{k: resolved_ticket[k] for k in FIELDS[:-1]})


class NoteStore:
    """Append-only JSONL, single writer enforced by an exclusive lock
    file — two dreaming passes must never write the wiki at once."""

    def __init__(self, path):
        self.path = path

    def append(self, note):
        os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
        lock = self.path + ".lock"
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        try:
            with open(self.path, "a") as fh:
                fh.write(json.dumps(note) + "\n")
        finally:
            os.close(fd); os.unlink(lock)
        return note["note_id"]

    def all(self):
        if not os.path.exists(self.path):
            return []
        with open(self.path) as fh:
            return [json.loads(l) for l in fh if l.strip()]
