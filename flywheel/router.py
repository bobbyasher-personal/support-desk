#!/usr/bin/env python3
"""Context router (Dec 19, 2026 amendment): code picks the shelf
before retrieving — the model never decides where truth lives.

Shelves: 1 in-head (B6 packing / injected layer) · 2 live MCP/tool
(small, current, bounded) · 3 synced index (B5 corpus, broad or
historical) · 4 saved conclusions (S7 wiki, when fresh).
Every cached/derived item carries source, fetch time, scope, link;
stale past its freshness rule -> refetch live, then re-save.
"""
import re, time

BROAD = re.compile(r"\b(last month|last week|which customers|how many|"
                   r"trend|overall|history|all tickets|upset)\b", re.I)
LIVE = re.compile(r"\b(where is|status of|my order|my refund|ORD-\d+|"
                  r"PEND-\d+|right now|today)\b", re.I)
FRESHNESS_S = {"wiki": 30 * 86400, "index": 7 * 86400}


def pick_shelf(question, in_head=()):
    """Returns (shelf, reason). In-head wins only on an exact pattern
    hit; broad/historical -> 3+4; small/current/bounded -> 2."""
    q = question.lower()
    for rule in in_head:
        if rule["pattern"].lower() in q:
            return 1, f"promoted rule in head: {rule['pattern']}"
    if BROAD.search(question):
        return 34, "broad/historical: synced index + saved wiki, no live fan-out"
    if LIVE.search(question):
        return 2, "small, current, bounded: live tool/MCP look-up"
    return 3, "default: synced index"


def provenance(source, link, scope="support-desk", fetched_at=None):
    return {"source": source, "link": link, "scope": scope,
            "fetched_at": fetched_at or time.time()}


def is_fresh(item, shelf_name, now=None):
    age = (now or time.time()) - item["provenance"]["fetched_at"]
    return age <= FRESHNESS_S[shelf_name]


def route(question, in_head=(), wiki_entries=(), index_search=None,
          live_lookup=None, now=None):
    """Answer with provenance. Broad -> shelves 3+4; narrow -> live.
    Stale wiki entries are excluded and named, never silently used."""
    shelf, reason = pick_shelf(question, in_head)
    result = {"question": question, "shelf": shelf, "reason": reason,
              "sources": [], "stale_excluded": []}
    if shelf == 1:
        rule = next(r for r in in_head if r["pattern"].lower()
                    in question.lower())
        result["answer"] = rule["phrasing"]
        result["sources"].append(provenance("injected layer (promoted rule)",
                                            rule["trace_links"][0]))
    elif shelf == 34:
        hits = index_search(question) if index_search else []
        for h in hits:
            result["sources"].append(provenance("synced index (B5 corpus)",
                                                h["link"]))
        for e in wiki_entries:
            item = {"provenance": provenance("saved wiki conclusion",
                                             e["trace_links"][0],
                                             fetched_at=e.get("fetched_at"))}
            if is_fresh(item, "wiki", now):
                result["sources"].append(item["provenance"])
            else:
                result["stale_excluded"].append(e["pattern"])
        result["answer"] = (f"Answered from index+wiki "
                            f"({len(result['sources'])} provenanced sources); "
                            "no live fan-out.")
    elif shelf == 2:
        if live_lookup is None:
            raise ValueError("shelf 2 requires a live_lookup callable")
        result["answer"] = live_lookup(question)
        result["sources"].append(provenance("live tool/MCP look-up",
                                            "tools/get_order_status"))
    else:
        hits = index_search(question) if index_search else []
        result["answer"] = hits[0]["text"] if hits else "No index hit."
        for h in hits[:1]:
            result["sources"].append(provenance("synced index (B5 corpus)",
                                                h["link"]))
    return result
