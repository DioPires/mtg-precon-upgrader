"""scripts/mana_simulation_broodfire_hatchery.py through its public functions.

Expected values are read off the card costs (data/card-metadata.json,
2026-11-30): Raph & Mikey, Troublemakers costs {5}{R/G}{R/G}, and a two-colour
hybrid symbol is one mana that either of its colours pays (owner decision
2026-11-30).
"""

import importlib
import json
import unittest
from pathlib import Path
from types import SimpleNamespace

sim = importlib.import_module("scripts.mana_simulation_broodfire_hatchery")
ROOT = Path(__file__).resolve().parent.parent
METADATA = json.loads((ROOT / "data" / "card-metadata.json").read_text())
RAPH = "Raph & Mikey, Troublemakers"


def castable(hand, mana):
    """The castable-spell check (can_cast_from_hand) on ``hand`` with one
    mana of each letter of ``mana`` (C colourless)."""
    state = SimpleNamespace(hand=list(hand), land_set=set(), metadata=METADATA)
    return sim.can_cast_from_hand(state, sim.ManaPool([frozenset({c}) for c in mana]))


class HybridCostTests(unittest.TestCase):
    def test_a_hybrid_symbol_is_one_mana_of_either_colour(self):
        self.assertEqual(METADATA[RAPH]["mana_cost"], "{5}{R/G}{R/G}")
        self.assertEqual(sim.parse_mana_cost(METADATA[RAPH]["mana_cost"])["total"], 7)
        for mana, want in (("CCCCCRG", True), ("CCCCCGG", True), ("CCCCCRR", True), ("CCCCCCC", False),
                           ("CCCCCCR", False), ("CCCCCWR", False)):
            with self.subTest(pool=mana):
                self.assertEqual(castable([RAPH], mana) == [RAPH], want)


if __name__ == "__main__":
    unittest.main()
