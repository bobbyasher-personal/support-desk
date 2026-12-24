#!/usr/bin/env python3
"""Offline tests for flywheel v1. Run from repo root:
python3 flywheel/test_flywheel.py"""
import glob, os, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from flywheel import cycle, dreaming, improver, notes as N, router

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRACES = sorted(glob.glob(os.path.join(ROOT, "traces", "*.jsonl")))
passed = 0
def check(name, cond):
    global passed
    assert cond, name
    passed += 1
    print(f"ok {passed}: {name}")

# notes schema
n = N.make_note(pattern="p", verified_fact="f", phrasing="s",
                applicability="a", outcome="resolved", trace_link=TRACES[0])
check("note id minted", n["note_id"].startswith("note-"))
try:
    N.make_note(pattern="p", verified_fact="f", phrasing="s",
                applicability="a", outcome="resolved", trace_link="x",
                order_status="shipped"); check("store state rejected", False)
except ValueError: check("store state rejected", True)
try:
    N.make_note(pattern="p"); check("missing fields rejected", False)
except ValueError: check("missing fields rejected", True)

# dreaming verify/quarantine/promote
with tempfile.TemporaryDirectory() as td:
    store = N.NoteStore(os.path.join(td, "notes.jsonl"))
    for t in TRACES[:2]:
        store.append(N.write_back(
            {"pattern": "refund-status repeat question",
             "verified_fact": "name pending id + amount, never promise date",
             "phrasing": "waiting as PEND-XXXX", "applicability": "refund ask",
             "outcome": "resolved"}, trace_link=t))
    store.append(N.make_note(pattern="bad", verified_fact="x", phrasing="y",
                             applicability="z", outcome="resolved",
                             trace_link="/nonexistent.jsonl"))
    entries, quarantined, promoted = dreaming.dream(
        store.all(), os.path.join(td, "wiki"))
    check("unverifiable note quarantined", len(quarantined) == 1)
    check("pattern promoted at 2 verified", len(promoted) == 1)
    check("wiki page written", os.listdir(os.path.join(td, "wiki")))
    check("injected layer carries rule",
          "refund-status" in dreaming.injected_layer(promoted))
    ok, _ = dreaming.check_at_use(promoted[0])
    check("use-time evidence check passes", ok)
    dead = {**promoted[0], "trace_links": ["/nonexistent.jsonl"]}
    check("dead evidence fails use-time check",
          not dreaming.check_at_use(dead)[0])

# router shelves + provenance + freshness
broad = router.route("which customers were upset last month",
                     wiki_entries=[{**promoted[0], "fetched_at": time.time()}],
                     index_search=lambda q: [{"link": "analyst/wiki/index.md"}])
check("broad -> shelves 3+4 with provenance",
      broad["shelf"] == 34 and len(broad["sources"]) == 2
      and all("fetched_at" in s for s in broad["sources"]))
stale = router.route("which customers were upset last month",
                     wiki_entries=[{**promoted[0],
                                    "fetched_at": time.time() - 40 * 86400}],
                     index_search=lambda q: [{"link": "x"}])
check("stale wiki excluded and named",
      stale["stale_excluded"] == [promoted[0]["pattern"]])
narrow = router.route("where is my order ORD-1042",
                      live_lookup=lambda q: "live")
check("narrow -> live shelf 2", narrow["shelf"] == 2)
check("in-head rule shelf 1",
      router.pick_shelf("refund-status repeat question please",
                        in_head=promoted)[0] == 1)

# improver: curation, proposals, GEPA, judge, decide
curated, junk = improver.curate_trajectories(TRACES + ["/nope.jsonl"])
check("curation excludes junk", junk == 1 and len(curated) >= 1)
base = improver.gepa_score(cycle.baseline_answer, cycle.HELD_OUT)
win = improver.gepa_score(lambda c: cycle.flywheel_answer(c, promoted),
                          cycle.HELD_OUT)
lose = improver.gepa_score(cycle.promise_variant, cycle.HELD_OUT)
check("flywheel beats baseline on held-out", win["passed"] > base["passed"])
check("promise variant loses", lose["passed"] < base["passed"])
p = improver.make_proposal("prompt_edit", "t", "c", "specification",
                           [TRACES[0]], {"id": "gs-new-x"})
improver.decide(p, base, lose, human_approved=True)
check("losing proposal rejected even with approval",
      p["status"] == "rejected")
p2 = improver.make_proposal("context_rule", "t2", "c", "generalization",
                            [TRACES[0]], {"id": "gs-new-y"})
improver.decide(p2, base, win, human_approved=False)
check("win without human waits", p2["status"] == "awaiting_human")
agree = improver.judge_agreement(["a", "b", "a"], ["a", "a", "a"])
check("judge agreement measured", abs(agree - 2 / 3) < 1e-9)
check("unaligned judge inadmissible",
      not improver.judge_verdict(0.99, agree)["admissible"])
check("aligned judge admissible",
      improver.judge_verdict(0.9, 0.9)["admissible"])

print(f"\n{passed}/{passed} flywheel checks PASS")
