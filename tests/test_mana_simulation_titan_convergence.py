"""scripts/mana_simulation_titan_convergence.py through its public functions.

Expected values are read off the card texts (data/card-metadata.json,
2026-12-02): Darksteel Monolith costs {8} and reads "Indestructible / Once
each turn, you may pay {0} rather than pay the mana cost for a colorless spell
you cast from your hand.": it adds no mana, so it is no mana rock. Sol Ring
{1} adds {C}{C}. Wastes adds {C}.
"""

import importlib
import json
import unittest
from pathlib import Path
from unittest.mock import patch

sim = importlib.import_module("scripts.mana_simulation_titan_convergence")
ROOT = Path(__file__).resolve().parent.parent
METADATA = json.loads((ROOT / "data" / "card-metadata.json").read_text())
MONOLITH = "Darksteel Monolith"
FILLER = "Not of This World"   # an instant: never a land drop or a mana card here


class DarksteelMonolithTests(unittest.TestCase):
    """Darksteel Monolith is a mana value 8 spell to this module, never a
    mana source: the mulligan does not count it, the classification puts it
    among the spells, and a turn does not cast it as a rock."""

    def test_it_is_classified_as_a_spell(self):
        classified = sim.classify_cards([MONOLITH, "Sol Ring", "Wastes"], METADATA)
        self.assertEqual((MONOLITH in classified["spells"], MONOLITH in classified["rocks"],
                          "Sol Ring" in classified["rocks"]), (True, False, True))

    def test_the_mulligan_does_not_count_it_as_a_source(self):
        # One Wastes and the Monolith: one mana source, so the hand is
        # mulliganed; one Wastes and Sol Ring: two, so it is kept.
        with patch.object(sim, "_land_set", {"Wastes"}):
            found = [sim.should_mulligan(["Wastes", card] + [FILLER] * 5) for card in (MONOLITH, "Sol Ring")]
        self.assertEqual(found, [True, False])

    def test_a_turn_never_casts_it_as_a_rock(self):
        # Eight Wastes on the battlefield and the Monolith in the hand: the turn
        # casts no rock, and the Monolith stays in the hand.
        with patch.object(sim, "_land_set", {"Wastes"}):
            state = sim.GameState([FILLER] * 10)
            state.library = [FILLER] * 10
            state.hand = [MONOLITH]
            state.battlefield_lands = ["Wastes"] * 8
            state.play_turn(9)
        self.assertEqual((state.battlefield_rocks, MONOLITH in state.hand), ([], True))
