"""M4.5 reliability core (MEH-26/27/28, Dec 31, 2026).

Transactional proof of the Codex-review acceptance tests, stdlib only
(SQLite). Simulated provider; no live payments. Named stub: porting
this schema to Neon Postgres + real IdP wiring + deploy needs explicit
authorization; semantics here are the contract that port must keep.
"""
import hashlib, hmac, json, sqlite3, time, uuid

class ReliabilityError(Exception): pass
class AuthError(ReliabilityError): pass

SCHEMA = """
CREATE TABLE IF NOT EXISTS orders(order_id TEXT PRIMARY KEY, amount REAL, status TEXT);
CREATE TABLE IF NOT EXISTS actions(action_id TEXT PRIMARY KEY, order_id TEXT, amount REAL,
  version INTEGER, proposal_hash TEXT, status TEXT, expires_at REAL);
CREATE TABLE IF NOT EXISTS approvals(id INTEGER PRIMARY KEY AUTOINCREMENT, action_id TEXT,
  approver TEXT, proposal_hash TEXT, decided_at REAL);
CREATE TABLE IF NOT EXISTS refunds(refund_id TEXT PRIMARY KEY, action_id TEXT UNIQUE,
  order_id TEXT, amount REAL, provider_ref TEXT UNIQUE, status TEXT);
CREATE TABLE IF NOT EXISTS events(event_id TEXT PRIMARY KEY, kind TEXT, payload TEXT,
  status TEXT, attempts INTEGER, lease_until REAL, error TEXT);
CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, actor TEXT,
  event TEXT, detail TEXT);
CREATE TABLE IF NOT EXISTS provider(ref TEXT PRIMARY KEY, amount REAL, status TEXT);
"""

def _hash(order_id, amount, version):
    return hashlib.sha256(f"{order_id}|{amount}|{version}".encode()).hexdigest()

class Core:
    def __init__(self, path=":memory:", secret=b"test-secret", now=time.time):
        self.db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self.secret, self.now = secret, now

    # --- Phase 1: approval authority ---
    def mint(self, identity, role, ttl=3600):
        body = f"{identity}|{role}|{self.now()+ttl}"
        sig = hmac.new(self.secret, body.encode(), hashlib.sha256).hexdigest()
        return f"{body}|{sig}"

    def verify(self, token):
        if not token: raise AuthError("authentication unavailable: denied")
        try:
            identity, role, exp, sig = token.rsplit("|", 3)
            body = f"{identity}|{role}|{exp}"
        except ValueError: raise AuthError("unverified identity: denied")
        good = hmac.new(self.secret, body.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, good): raise AuthError("unverified identity: denied")
        if float(exp) < self.now(): raise AuthError("credential expired: denied")
        if role != "operator": raise AuthError(f"role '{role}' cannot approve")
        return identity

    def _audit(self, actor, event, detail):
        self.db.execute("INSERT INTO audit(ts,actor,event,detail) VALUES(?,?,?,?)",
                        (self.now(), actor, event, detail))

    # --- Phase 2: transactional state ---
    def add_order(self, order_id, amount):
        self.db.execute("INSERT INTO orders VALUES(?,?,'paid')", (order_id, amount))

    def propose(self, order_id, ttl=3600):
        row = self.db.execute("SELECT * FROM orders WHERE order_id=?", (order_id,)).fetchone()
        if not row or row["status"] != "paid": raise ReliabilityError("order not eligible")
        aid, ver = f"ACT-{uuid.uuid4().hex[:8]}", 1
        h = _hash(order_id, row["amount"], ver)
        self.db.execute("INSERT INTO actions VALUES(?,?,?,?,?,'awaiting',?)",
                        (aid, order_id, row["amount"], ver, h, self.now()+ttl))
        self._audit("agent", "proposed", aid)
        return {"action_id": aid, "amount": row["amount"], "version": ver, "proposal_hash": h}

    def revise(self, action_id, amount):
        """Changed proposal: version+hash move; prior decision no longer binds."""
        a = self._action(action_id); ver = a["version"]+1
        h = _hash(a["order_id"], amount, ver)
        self.db.execute("UPDATE actions SET amount=?,version=?,proposal_hash=? WHERE action_id=?",
                        (amount, ver, h, action_id))
        return {"action_id": action_id, "amount": amount, "version": ver, "proposal_hash": h}

    def _action(self, action_id):
        a = self.db.execute("SELECT * FROM actions WHERE action_id=?", (action_id,)).fetchone()
        if not a: raise ReliabilityError(f"no action {action_id}")
        return a

    def approve(self, token, action_id, proposal_hash, crash=None):
        approver = self.verify(token)
        self.db.execute("BEGIN IMMEDIATE")
        try:
            a = self._action(action_id)
            if a["status"] != "awaiting":
                raise ReliabilityError(f"action is '{a['status']}', cannot execute again")
            if a["expires_at"] < self.now():
                raise ReliabilityError("action expired: new decision required")
            if proposal_hash != a["proposal_hash"]:
                raise ReliabilityError("proposal changed: new decision required")
            order = self.db.execute("SELECT * FROM orders WHERE order_id=?",
                                    (a["order_id"],)).fetchone()
            if order["status"] != "paid":
                raise ReliabilityError("eligibility recheck failed at execution")
            # Conditional transition: exactly one worker wins.
            cur = self.db.execute(
                "UPDATE actions SET status='executing' WHERE action_id=? AND status='awaiting'",
                (action_id,))
            if cur.rowcount != 1: raise ReliabilityError("concurrent approval lost")
            self.db.execute("INSERT INTO approvals(action_id,approver,proposal_hash,decided_at)"
                            " VALUES(?,?,?,?)", (action_id, approver, proposal_hash, self.now()))
            self._audit(approver, "approved", action_id)
            if crash == "after_commit":  # approval durable, execution not started
                self.db.execute("COMMIT"); raise ReliabilityError("simulated crash after commit")
            refund = self._execute(a, crash)
            self.db.execute("COMMIT")
            return refund
        except Exception:
            if self.db.in_transaction: self.db.execute("ROLLBACK")
            raise

    def _execute(self, a, crash=None):
        ref = f"prov-{a['action_id']}"  # stable provider idempotency key
        existing = self.db.execute("SELECT * FROM provider WHERE ref=?", (ref,)).fetchone()
        if not existing:
            self.db.execute("INSERT INTO provider VALUES(?,?,'issued')", (ref, a["amount"]))
            if crash == "after_provider":
                # Provider succeeded; receipt not yet recorded locally.
                self.db.execute("COMMIT"); raise ReliabilityError("simulated crash after provider success")
        rid = f"REF-{a['action_id']}"
        self.db.execute("INSERT OR IGNORE INTO refunds VALUES(?,?,?,?,?,'issued')",
                        (rid, a["action_id"], a["order_id"], a["amount"], ref))
        self.db.execute("UPDATE orders SET status='refunded' WHERE order_id=?", (a["order_id"],))
        self.db.execute("UPDATE actions SET status='executed' WHERE action_id=?", (a["action_id"],))
        self._audit("system", "executed", rid)
        return {"refund_id": rid, "amount": a["amount"], "provider_ref": ref}

    def recover_actions(self):
        """Reconcile executing actions against provider outcome; never blind-retry."""
        out = []
        for a in self.db.execute("SELECT * FROM actions WHERE status='executing'").fetchall():
            ref = f"prov-{a['action_id']}"
            prov = self.db.execute("SELECT * FROM provider WHERE ref=?", (ref,)).fetchone()
            self.db.execute("BEGIN IMMEDIATE")
            try:
                refund = self._execute(a)  # idempotent: reuses provider ref if issued
                self._audit("system", "recovered", f"{a['action_id']} provider={'issued' if prov else 'absent'}")
                self.db.execute("COMMIT"); out.append(refund)
            except Exception:
                if self.db.in_transaction: self.db.execute("ROLLBACK")
                raise
        return out

    # --- Phase 3: event leases / dead letters ---
    def receive(self, event_id, kind, payload):
        cur = self.db.execute("INSERT OR IGNORE INTO events VALUES(?,?,?,'received',0,0,NULL)",
                              (event_id, kind, json.dumps(payload)))
        return cur.rowcount == 1

    def claim(self, lease=30):
        self.db.execute("BEGIN IMMEDIATE")
        try:
            row = self.db.execute(
                "SELECT * FROM events WHERE status IN ('received','failed') "
                "OR (status='claimed' AND lease_until<?) ORDER BY rowid LIMIT 1",
                (self.now(),)).fetchone()
            if not row: self.db.execute("COMMIT"); return None
            self.db.execute("UPDATE events SET status='claimed',attempts=attempts+1,lease_until=? "
                            "WHERE event_id=?", (self.now()+lease, row["event_id"]))
            self.db.execute("COMMIT")
            return dict(row)
        except Exception:
            if self.db.in_transaction: self.db.execute("ROLLBACK")
            raise

    def settle(self, event_id, ok, error=None, max_attempts=3):
        row = self.db.execute("SELECT * FROM events WHERE event_id=?", (event_id,)).fetchone()
        status = "done" if ok else ("dead" if row["attempts"] >= max_attempts else "failed")
        self.db.execute("UPDATE events SET status=?,error=? WHERE event_id=?",
                        (status, error, event_id))
        self._audit("worker", f"event-{status}", event_id)
        return status

    def counts(self, table):
        return self.db.execute(f"SELECT COUNT(*) c FROM {table}").fetchone()["c"]
