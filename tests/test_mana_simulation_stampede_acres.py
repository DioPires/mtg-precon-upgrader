"""scripts/mana_simulation_stampede_acres.py through its public functions.

Expected values are read off the card texts (data/card-metadata.json,
2026-11-29): Sol Ring costs {1} and adds {C}{C}; Arcane Signet costs {2} and
adds one mana of any color in the commander's color identity (Baylen, the
Haymaker: {R}{G}{W}); Chromatic Lantern costs {3}; Forest adds {G}, Plains {W}.
"""

import importlib
import json
import unittest
from pathlib import Path

sim = importlib.import_module("scripts.mana_simulation_stampede_acres")
ROOT = Path(__file__).resolve().parent.parent
METADATA = json.loads((ROOT / "data" / "card-metadata.json").read_text())
DECK = json.loads((ROOT / "data" / "commanders" / "stampede-acres" / "deck.json").read_text())
FILLER = "Swords to Plowshares"   # an instant: never a land drop or a mana card here
BAYLEN = {"generic": 0, "W": 1, "U": 0, "B": 0, "R": 1, "G": 1}   # {R}{G}{W}


def state(hand, lands=(), rocks=(), library=(FILLER,) * 5):
    """A game state with this hand, these lands (all untapped) and rocks, and
    ``library`` drawn from its end."""
    names = set(hand) | set(lands) | set(library)
    land_set = {n for n in names if "Land" in METADATA[n].get("type_line", "")}
    st = sim.GameState(list(library), METADATA, land_set)
    st.library = list(library)
    st.hand = list(hand)
    st.battlefield_lands = list(lands)
    st.battlefield_rocks = list(rocks)
    return st


class RockCastTests(unittest.TestCase):
    def test_every_rock_the_deck_runs_is_cast(self):
        # Forest and Plains, no land drop. Each rock of the rock table that the
        # deck lists, alone in the hand, is paid and put onto the battlefield.
        # The module records the turn's mana as everything the board makes,
        # the lands that paid for the rock included (its convention, not the
        # card text): the two lands plus the rock's mana, Sol Ring ({1}, adds
        # {C}{C}) 4, Arcane Signet ({2}, adds one) 3.
        deck_rocks = sorted({c["name"] for c in DECK["decklist"]} & set(sim.ROCK_DEFS))
        self.assertEqual(deck_rocks, ["Arcane Signet", "Sol Ring"])
        for rock, mana in (("Arcane Signet", 3), ("Sol Ring", 4)):
            with self.subTest(rock=rock):
                st = state([rock], lands=["Forest", "Plains"])
                st.play_turn(2)
                self.assertEqual((st.battlefield_rocks, rock in st.hand, st.mana_per_turn[-1].total),
                                 ([rock], False, mana))

    def test_a_rock_is_cast_only_when_its_cost_is_paid(self):
        # One Forest, no land drop: Sol Ring ({1}) is cast; Arcane Signet ({2})
        # stays in the hand.
        cases = [("Sol Ring", ["Sol Ring"]), ("Arcane Signet", [])]
        for rock, want in cases:
            with self.subTest(rock=rock):
                st = state([rock], lands=["Forest"])
                st.play_turn(2)
                self.assertEqual((st.battlefield_rocks, rock in st.hand), (want, not want))

    def test_signet_makes_a_colour_of_the_commander(self):
        # Forest ({G}) and Plains ({W}) cannot pay Baylen's {R}{G}{W}; with
        # Arcane Signet out, its one mana is the {R}.
        without = state([], lands=["Forest", "Plains"]).compute_mana_pool(3)
        with_signet = state([], lands=["Forest", "Plains"], rocks=["Arcane Signet"]).compute_mana_pool(3)
        self.assertEqual((without.can_cast(BAYLEN), with_signet.can_cast(BAYLEN)), (False, True))

    def test_a_card_outside_the_rock_table_is_not_cast_as_a_rock(self):
        # Chromatic Lantern ({3}) is not in the rock table (the deck does not
        # run it): with three lands it stays in the hand and the turn ends.
        st = state(["Chromatic Lantern"], lands=["Forest", "Plains", "Mountain"])
        st.play_turn(3)
        self.assertEqual((st.battlefield_rocks, "Chromatic Lantern" in st.hand), ([], True))


if __name__ == "__main__":
    unittest.main()
