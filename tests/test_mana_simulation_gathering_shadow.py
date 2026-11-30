"""scripts/mana_simulation_gathering_shadow.py through its public functions.

Expected values are read off the card costs (data/card-metadata.json,
2026-11-30): The Great Goblin costs {1}{B/R}{B/R}, and a two-colour hybrid
symbol is one mana that either of its colours pays (owner decision
2026-11-30).
"""

import importlib
import json
import unittest
from pathlib import Path
from types import SimpleNamespace

sim = importlib.import_module("scripts.mana_simulation_gathering_shadow")
ROOT = Path(__file__).resolve().parent.parent
METADATA = json.loads((ROOT / "data" / "card-metadata.json").read_text())
GOBLIN = "The Great Goblin"


def castable(hand, mana):
    """The castable-spell check (can_cast_from_hand) on ``hand`` with one
    mana of each letter of ``mana`` (C colourless)."""
    state = SimpleNamespace(hand=list(hand), land_set=set(), metadata=METADATA)
    return sim.can_cast_from_hand(state, sim.ManaPool([frozenset({c}) for c in mana]))


class HybridCostTests(unittest.TestCase):
    def test_a_hybrid_symbol_is_one_mana_of_either_colour(self):
        self.assertEqual(METADATA[GOBLIN]["mana_cost"], "{1}{B/R}{B/R}")
        self.assertEqual(sim.parse_mana_cost(METADATA[GOBLIN]["mana_cost"])["total"], 3)
        for mana, want in (("BRC", True), ("BBB", True), ("RRC", True), ("UBC", False), ("BCC", False),
                           ("BR", False)):
            with self.subTest(pool=mana):
                self.assertEqual(castable([GOBLIN], mana) == [GOBLIN], want)


if __name__ == "__main__":
    unittest.main()
