#!/usr/bin/env python3
"""S6 store-backend checks — offline, no database, no network.

The durable backend's promises, proven against a fake in-memory
DB-API double monkeypatched over store._connect: an empty table
seeds from the bundled store.json; a save/load round-trips; the
second load reads the saved state, not the seed; and the DB path
never touches the file. With DATABASE_URL unset the file backend
behaves exactly as before. Run: python3 production/test_store_backend.py
"""

import atexit
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "tools"))

import store as store_mod  # noqa: E402

STORE = ROOT / "tools" / "store.json"
_base = STORE.read_text(encoding="utf-8")
atexit.register(lambda: STORE.write_text(_base, encoding="utf-8"))

failures = []


def check(label, condition, detail=""):
    print(f"{'PASS' if condition else 'FAIL'}: {label}"
          + (f" - {detail}" if detail and not condition else ""))
    if not condition:
        failures.append(label)


class FakeCursor:
    """Just enough DB-API for store.py's three statements."""

    def __init__(self, db):
        self.db = db
        self._row = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, sql, params=None):
        self.db["sql"].append(sql)
        if sql.startswith("CREATE TABLE"):
            self.db.setdefault("row", None)
        elif sql.startswith("SELECT"):
            row = self.db.get("row")
            self._row = (json.loads(row),) if row is not None else None
        elif sql.startswith("INSERT"):
            self.db["row"] = params[0]
        else:  # pragma: no cover - a new statement must extend the fake
            raise AssertionError(f"fake does not know SQL: {sql}")

    def fetchone(self):
        return self._row


class FakeConnection:
    def __init__(self, db):
        self.db = db

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def cursor(self):
        return FakeCursor(self.db)

    def commit(self):
        self.db["commits"] = self.db.get("commits", 0) + 1


# --- DB backend: seed-on-empty, round-trip, second load reads saved -------
fake_db = {"sql": []}
real_connect = store_mod._connect
store_mod._connect = lambda url: FakeConnection(fake_db)
os.environ["DATABASE_URL"] = "postgresql://fake.invalid/support_desk"
try:
    seed = json.loads(_base)
    loaded = store_mod.load_store()
    check("empty table seeds from bundled store.json", loaded == seed)
    check("seed was persisted to the table",
          fake_db.get("row") is not None
          and json.loads(fake_db["row"]) == seed)
    check("table created if not exists",
          any(s.startswith("CREATE TABLE IF NOT EXISTS")
              for s in fake_db["sql"]))

    loaded["drafts"].append({"draft_id": "DRAFT-TEST",
                              "ticket_ref": "TKT-DB",
                              "draft_text": "durable",
                              "revision_of": None,
                              "status": "awaiting human approval"})
    store_mod.save_store(loaded)
    again = store_mod.load_store()
    check("save/load round-trip",
          again["drafts"][-1]["draft_id"] == "DRAFT-TEST"
          and len(again["drafts"]) == len(seed["drafts"]) + 1)
    check("second load reads saved state, not the seed",
          again != seed and again == loaded)
    check("DB path never touched the file",
          STORE.read_text(encoding="utf-8") == _base)
    check("writes committed", fake_db.get("commits", 0) >= 2)
finally:
    del os.environ["DATABASE_URL"]
    store_mod._connect = real_connect

# --- File backend unchanged when DATABASE_URL is unset ---------------------
check("file backend loads the bundled store",
      store_mod.load_store() == json.loads(_base))

print()
if failures:
    print(f"{len(failures)} FAILED: {failures}")
    sys.exit(1)
print("ALL CHECKS PASSED")
