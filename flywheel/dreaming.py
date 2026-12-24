#!/usr/bin/env python3
"""Context loop, step 2: the dreaming pass.

Notes are claims, traces are the record. Dreaming verifies each note
against its linked trace (file exists; trace outcome agrees), links
verified notes into wiki entries (applicability + outcome + trace
link — WikiTrace, arXiv:2611.14320), and promotes a pattern into the
small injected layer only after >= PROMOTE_AFTER independently
verified notes agree on it. Unverified notes are quarantined with a
reason, never silently dropped and never promoted.

Use-time check: `check_at_use(entry)` re-opens the trace link before
a lesson is trusted — vague, conflicting, or failed-run lessons must
descend to the evidence first.
"""
import json, os, collections

PROMOTE_AFTER = 2


def trace_outcome(trace_link):
    """Read outcome from a JSONL trace's root span; None if unreadable."""
    path = trace_link
    if not os.path.exists(path):  # repo-relative link, any cwd
        alt = os.path.join(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__))), trace_link)
        if os.path.exists(alt):
            path = alt
    try:
        with open(path) as fh:
            for line in fh:
                span = json.loads(line)
                attrs = span.get("attributes", {})
                if "supportdesk.outcome" in attrs:
                    return attrs["supportdesk.outcome"]
    except (OSError, json.JSONDecodeError):
        return None
    return None


def verify_note(note):
    """(ok, reason). Outcome vocabulary: note 'resolved' matches trace
    'approved'/'resolved'; escalated/rejected must match exactly-ish."""
    outcome = trace_outcome(note["trace_link"])
    if outcome is None:
        return False, "trace link unreadable or carries no outcome"
    ok_map = {"resolved": {"approved", "resolved"},
              "escalated": {"escalated"},
              "rejected": {"rejected", "approval_rejected"}}
    if outcome not in ok_map[note["outcome"]]:
        return False, f"outcome mismatch: note={note['outcome']} trace={outcome}"
    return True, "verified against trace"


def dream(notes, wiki_dir):
    """Verify, write wiki pages (one per pattern, single writer = this
    pass), return (entries, quarantined, promoted_rules)."""
    os.makedirs(wiki_dir, exist_ok=True)
    by_pattern = collections.defaultdict(list)
    quarantined = []
    for note in notes:
        ok, reason = verify_note(note)
        if ok:
            by_pattern[note["pattern"]].append(note)
        else:
            quarantined.append({**note, "quarantine_reason": reason})
    entries, promoted = [], []
    for pattern, group in sorted(by_pattern.items()):
        entry = {
            "pattern": pattern,
            "applicability": group[0]["applicability"],
            "outcome": group[0]["outcome"],
            "verified_fact": group[0]["verified_fact"],
            "phrasing": group[0]["phrasing"],
            "trace_links": [n["trace_link"] for n in group],
            "evidence_count": len(group),
            "promoted": len(group) >= PROMOTE_AFTER,
        }
        entries.append(entry)
        slug = "".join(c if c.isalnum() else "-" for c in pattern.lower())
        with open(os.path.join(wiki_dir, slug.strip("-") + ".md"), "w") as fh:
            fh.write(f"# {pattern}\n\n- Applicability: {entry['applicability']}\n"
                     f"- Outcome: {entry['outcome']} "
                     f"({entry['evidence_count']} verified notes)\n"
                     f"- Verified fact: {entry['verified_fact']}\n"
                     f"- Phrasing that landed: {entry['phrasing']}\n"
                     f"- Promoted to injected layer: {entry['promoted']}\n"
                     "- Evidence (trace links, checked at use time):\n"
                     + "".join(f"  - {t}\n" for t in entry["trace_links"]))
        if entry["promoted"]:
            promoted.append(entry)
    return entries, quarantined, promoted


def injected_layer(promoted):
    """The small layer injected for future tickets: proven rules only,
    details demoted to wiki links left behind."""
    lines = ["Learned rules (verified against traces; wiki has detail):"]
    for e in promoted:
        lines.append(f"- [{e['pattern']}] {e['verified_fact']} "
                     f"Say: \"{e['phrasing']}\" (applies: {e['applicability']})")
    return "\n".join(lines)


def check_at_use(entry):
    """WikiTrace use-time check: descend to evidence before trusting."""
    for link in entry["trace_links"]:
        if trace_outcome(link) is None:
            return False, f"evidence link dead at use time: {link}"
    if entry["outcome"] != "resolved":
        return False, "lesson came from a non-resolved run; read traces first"
    return True, "evidence live at use time"
