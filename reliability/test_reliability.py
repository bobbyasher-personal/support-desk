import sys, threading
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from core import Core, AuthError, ReliabilityError

def fresh():
    clock = [1000.0]
    c = Core(now=lambda: clock[0]); c.add_order("ORD-1", 59.99)
    return c, clock, c.mint("bobby", "operator")

def expect_err(fn, kind=ReliabilityError):
    try: fn()
    except kind: return
    raise AssertionError("expected error")

def test_agent_cannot_approve():
    c,_,_ = fresh(); p = c.propose("ORD-1")
    expect_err(lambda: c.approve(c.mint("agent","agent"), p["action_id"], p["proposal_hash"]), AuthError)
    assert c.counts("refunds") == 0

def test_unverified_and_missing_denied():
    c,_,_ = fresh(); p = c.propose("ORD-1")
    expect_err(lambda: c.approve(None, p["action_id"], p["proposal_hash"]), AuthError)
    expect_err(lambda: c.approve("bobby|operator|9999|bad", p["action_id"], p["proposal_hash"]), AuthError)

def test_happy_path_audit_links_approver():
    c,_,tok = fresh(); p = c.propose("ORD-1")
    r = c.approve(tok, p["action_id"], p["proposal_hash"])
    assert r["amount"] == 59.99 and c.counts("refunds") == 1
    row = c.db.execute("SELECT approver FROM approvals").fetchone()
    assert row["approver"] == "bobby"

def test_changed_proposal_needs_new_decision():
    c,_,tok = fresh(); p = c.propose("ORD-1"); c.revise(p["action_id"], 500.0)
    expect_err(lambda: c.approve(tok, p["action_id"], p["proposal_hash"]))

def test_expired_needs_new_decision():
    c,clock,tok = fresh(); p = c.propose("ORD-1", ttl=10); clock[0] += 11
    expect_err(lambda: c.approve(tok, p["action_id"], p["proposal_hash"]))

def test_two_workers_one_refund():
    c,_,tok = fresh(); p = c.propose("ORD-1"); results = []
    def go():
        try: results.append(c.approve(tok, p["action_id"], p["proposal_hash"]))
        except Exception as e: results.append(e)
    ts = [threading.Thread(target=go) for _ in range(2)]
    [t.start() for t in ts]; [t.join() for t in ts]
    assert c.counts("refunds") == 1 and c.counts("provider") == 1

def test_unrelated_writes_survive():
    c,_,tok = fresh(); c.add_order("ORD-2", 44.99)
    p = c.propose("ORD-1"); c.approve(tok, p["action_id"], p["proposal_hash"])
    row = c.db.execute("SELECT status FROM orders WHERE order_id='ORD-2'").fetchone()
    assert row["status"] == "paid"

def test_crash_after_commit_recovers():
    c,_,tok = fresh(); p = c.propose("ORD-1")
    expect_err(lambda: c.approve(tok, p["action_id"], p["proposal_hash"], crash="after_commit"))
    assert c.counts("refunds") == 0
    out = c.recover_actions(); assert len(out) == 1 and c.counts("refunds") == 1

def test_crash_after_provider_one_financial_effect():
    c,_,tok = fresh(); p = c.propose("ORD-1")
    expect_err(lambda: c.approve(tok, p["action_id"], p["proposal_hash"], crash="after_provider"))
    assert c.counts("provider") == 1 and c.counts("refunds") == 0
    c.recover_actions(); c.recover_actions()
    assert c.counts("provider") == 1 and c.counts("refunds") == 1

def test_event_lease_reclaim_after_crash():
    c,clock,_ = fresh(); assert c.receive("E1","ticket",{}); assert not c.receive("E1","ticket",{})
    assert c.claim(lease=10)["event_id"] == "E1"
    assert c.claim() is None  # lease held
    clock[0] += 11
    assert c.claim()["event_id"] == "E1"  # expired lease reclaimable

def test_dead_letter_bounded_retries():
    c,_,_ = fresh(); c.receive("E2","ticket",{})
    for _ in range(3):
        c.claim(); status = c.settle("E2", ok=False, error="boom")
    assert status == "dead"

if __name__ == "__main__":
    tests = [(k,v) for k,v in sorted(globals().items()) if k.startswith("test_")]
    for name, fn in tests: fn(); print("PASS", name)
    print(f"{len(tests)}/{len(tests)} passed")
