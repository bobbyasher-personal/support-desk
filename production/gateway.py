"""S6 — the gateway: one door for model spend, metered per ticket.

The month-end bill nobody can attribute is the failure this prevents.
Every model call is recorded in one ledger ("cost_ledger" in the
store) against the ticket it served, priced from named constants, so
"which tickets cost what" is a read-back, not a guess.

On top of the meter sits a hard per-ticket ceiling. Cross it mid-run
and check() raises CeilingExceeded carrying that ticket's ledger
receipts — the run stops and a human decides with evidence. It never
burns on hoping, and it never silently downgrades to a cheaper model
and produces worse work nobody knows about.

STUB, named as a stub: this is the metering shape, in-process. The
deployed door is Vercel AI Gateway (decided Nov 1, 2026), which
meters at the network edge; the ledger fields here are what it must
still answer per ticket.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import store as store_mod  # noqa: E402

# List prices, USD per million tokens. claude-haiku-4-5 is the model
# this product runs (v0/agent.py MODEL); unknown models price at the
# Haiku rate and say so in the ledger entry rather than guessing.
PRICE_PER_MTOK = {
    "claude-haiku-4-5-20251001": {"input": 1.00, "output": 5.00},
}
DEFAULT_MODEL = "claude-haiku-4-5-20251001"

# A normal ticket costs ~$0.004 (S4: $0.0038/resolved). The ceiling is
# ~25x that: generous for a hard case, a hard stop for a loop.
DEFAULT_CEILING_USD = 0.10


class CeilingExceeded(Exception):
    """A ticket crossed its cost ceiling. Carries the receipts so the
    escalation a human reads shows exactly what was spent, on what."""

    def __init__(self, ticket_ref: str, spent_usd: float,
                 ceiling_usd: float, receipts: list):
        super().__init__(
            f"ticket {ticket_ref} spent ${spent_usd:.4f}, over its "
            f"${ceiling_usd:.2f} ceiling — stopped and escalated "
            f"with {len(receipts)} ledger receipts")
        self.ticket_ref = ticket_ref
        self.spent_usd = spent_usd
        self.ceiling_usd = ceiling_usd
        self.receipts = receipts


def price_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    rates = PRICE_PER_MTOK.get(model, PRICE_PER_MTOK[DEFAULT_MODEL])
    return (input_tokens * rates["input"]
            + output_tokens * rates["output"]) / 1_000_000


class Meter:
    """Records model calls per ticket and enforces the ceiling."""

    def __init__(self, ceiling_usd: float = DEFAULT_CEILING_USD):
        self.ceiling_usd = ceiling_usd

    def record(self, ticket_ref: str, model: str,
               input_tokens: int, output_tokens: int) -> dict:
        entry = {
            "ticket_ref": ticket_ref,
            "model": model,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "cost_usd": round(price_usd(model, input_tokens, output_tokens), 6),
        }
        if model not in PRICE_PER_MTOK:
            entry["priced_as"] = DEFAULT_MODEL
        with store_mod.lock():
            store = store_mod.load_store()
            store.setdefault("cost_ledger", []).append(entry)
            store_mod.save_store(store)
        return entry

    def receipts(self, ticket_ref: str) -> list:
        return [e for e in store_mod.load_store().get("cost_ledger", [])
                if e["ticket_ref"] == ticket_ref]

    def spent_usd(self, ticket_ref: str) -> float:
        return round(sum(e["cost_usd"] for e in self.receipts(ticket_ref)), 6)

    def check(self, ticket_ref: str) -> float:
        """The ticket's spend so far — or CeilingExceeded, with
        receipts, the moment it crosses. Call after every model call."""
        spent = self.spent_usd(ticket_ref)
        if spent > self.ceiling_usd:
            raise CeilingExceeded(ticket_ref, spent, self.ceiling_usd,
                                  self.receipts(ticket_ref))
        return spent
