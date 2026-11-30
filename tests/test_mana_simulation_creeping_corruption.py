"""scripts/mana_simulation_creeping_corruption.py through its public functions.

Expected values are read off the card costs (data/card-metadata.json,
2026-11-30): Vraska, Betrayal's Sting costs {4}{B}{B/P} and Tezzeret's Gambit
{3}{U/P} ("{U/P} can be paid with either {U} or 2 life"). A Phyrexian symbol
is paid with 2 life, free in mana, and a two-colour hybrid symbol is one mana
that either of its colours pays (owner decision 2026-11-30).
"""

import importlib
import json
import unittest
from pathlib import Path
from types import SimpleNamespace

sim = importlib.import_module("scripts.mana_simulation_creeping_corruption")
ROOT = Path(__file__).resolve().parent.parent
METADATA = json.loads((ROOT / "data" / "card-metadata.json").read_text())
VRASKA, GAMBIT = "Vraska, Betrayal's Sting", "Tezzeret's Gambit"


def pool(mana):
    """One mana of each letter of ``mana`` (C colourless)."""
    return sim.ManaPool([frozenset({c}) for c in mana])


def castable(hand, mana):
    """The castable-spell check (can_cast_from_hand) on ``hand``."""
    state = SimpleNamespace(hand=list(hand), land_set=set(), metadata=METADATA)
    return sim.can_cast_from_hand(state, pool(mana))


class SymbolCostTests(unittest.TestCase):
    def test_a_phyrexian_symbol_is_paid_with_life(self):
        cases = ((VRASKA, "{4}{B}{B/P}", (("CCCCB", True), ("CCCCC", False), ("CCCB", False))),
                 (GAMBIT, "{3}{U/P}", (("CCC", True), ("CC", False))))
        for name, cost, pools in cases:
            self.assertEqual(METADATA[name]["mana_cost"], cost)
            for mana, want in pools:
                with self.subTest(card=name, pool=mana):
                    self.assertEqual(castable([name], mana) == [name], want)

    def test_a_hybrid_symbol_is_one_mana_of_either_colour(self):
        # No card of the deck holds one: {1}{W/U}, read by the rule.
        pips = sim.parse_mana_cost("{1}{W/U}")
        self.assertEqual(pips["total"], 2)
        for mana, want in (("CW", True), ("CU", True), ("BU", True), ("CB", False), ("CC", False), ("W", False)):
            with self.subTest(pool=mana):
                self.assertEqual(pool(mana).can_cast(pips), want)


if __name__ == "__main__":
    unittest.main()
