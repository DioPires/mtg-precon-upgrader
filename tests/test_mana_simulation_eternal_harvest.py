"""scripts/mana_simulation_eternal_harvest.py through its public functions.

Expected values are read off the card costs (data/card-metadata.json,
2026-11-30): Fiend Artisan costs {B/G}{B/G}, Birthing Pod {3}{G/P} ("{G/P} can
be paid with either {G} or 2 life"). A two-colour hybrid symbol is one mana
that either of its colours pays, a Phyrexian symbol is paid with 2 life, free
in mana (owner decision 2026-11-30). The module's pool counts black, green,
colourless and flexible (black or green) mana.
"""

import importlib
import json
import unittest
from pathlib import Path
from types import SimpleNamespace

sim = importlib.import_module("scripts.mana_simulation_eternal_harvest")
ROOT = Path(__file__).resolve().parent.parent
METADATA = json.loads((ROOT / "data" / "card-metadata.json").read_text())
ARTISAN, POD = "Fiend Artisan", "Birthing Pod"


def pool(B=0, G=0, C=0, flexible=0):
    mana = sim.ManaPool()
    mana.B, mana.G, mana.C, mana.flexible = B, G, C, flexible
    return mana


def castable(hand, mana):
    """The castable-spell check (can_cast_from_hand) on ``hand``."""
    state = SimpleNamespace(hand=list(hand), land_set=set(), metadata=METADATA)
    return sim.can_cast_from_hand(state, mana)


class SymbolCostTests(unittest.TestCase):
    def test_a_hybrid_symbol_is_one_mana_of_either_colour(self):
        self.assertEqual(METADATA[ARTISAN]["mana_cost"], "{B/G}{B/G}")
        self.assertEqual(sim.parse_mana_cost(METADATA[ARTISAN]["mana_cost"])["total"], 2)
        for label, mana, want in (("B and G", pool(B=1, G=1), True), ("two B", pool(B=2), True),
                                  ("two flexible", pool(flexible=2), True), ("G and flexible", pool(G=1, flexible=1), True),
                                  ("B and C", pool(B=1, C=1), False), ("two C", pool(C=2), False),
                                  ("one B", pool(B=1), False)):
            with self.subTest(pool=label):
                self.assertEqual(castable([ARTISAN], mana) == [ARTISAN], want)

    def test_a_hybrid_payment_leaves_the_rest(self):
        # {B/G}{B/G} from B, G, C: the C is left.
        left = pool(B=1, G=1, C=1).after_spending(sim.parse_mana_cost("{B/G}{B/G}"))
        self.assertEqual((left.B, left.G, left.C, left.flexible), (0, 0, 1, 0))

    def test_a_phyrexian_symbol_is_paid_with_life(self):
        self.assertEqual(METADATA[POD]["mana_cost"], "{3}{G/P}")
        for label, mana, want in (("three C", pool(C=3), True), ("two C", pool(C=2), False)):
            with self.subTest(pool=label):
                self.assertEqual(castable([POD], mana) == [POD], want)


if __name__ == "__main__":
    unittest.main()
