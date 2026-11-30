"""scripts/mana_simulation_tidal_legion.py through its public functions.

Expected values are read off the card texts (scripts/card_lookup.py,
2026-11-30): Sol Ring {1}, adds {C}{C}; Arcane Signet {2} and Commander's
Sphere {3}, one mana of the commander's color identity (blue); Thought Vessel
{2}, adds {C}; Patchwork Banner {3}, one mana of any color (the module counts
it as {U}, the one colour this deck uses). Island
adds {U}. A rock's mana can pay for the next rock the turn it enters; mana
spent on one rock cannot pay for another.
"""

import importlib
import json
import unittest
from pathlib import Path

sim = importlib.import_module("scripts.mana_simulation_tidal_legion")
ROOT = Path(__file__).resolve().parent.parent
METADATA = json.loads((ROOT / "data" / "card-metadata.json").read_text())
DECK = json.loads((ROOT / "data" / "commanders" / "tidal-legion" / "deck.json").read_text())
FILLER = "Swords to Plowshares"   # never a land drop or a mana card here


def state(hand, lands=(), library=(FILLER,) * 5):
    """A game state with this hand and these lands (all untapped), and
    ``library`` drawn from its end."""
    names = set(hand) | set(lands) | set(library)
    land_set = {n for n in names if sim.is_land_card(METADATA[n].get("type_line", ""))}
    st = sim.GameState(list(library), METADATA, land_set)
    st.library = list(library)
    st.hand = list(hand)
    st.battlefield_lands = list(lands)
    return st


class RockCastTests(unittest.TestCase):
    def test_every_rock_the_deck_runs_is_cast(self):
        # Three Islands, no land drop. Each rock of the rock table that the
        # deck lists, alone in the hand, is cast. The module records the
        # turn's mana as everything the board makes, the Islands that paid for
        # the rock included (its convention, not the card text): the three
        # Islands ({U} each) plus the rock's mana, as ({U}, {C}) counts.
        deck_rocks = sorted({c["name"] for c in DECK["decklist"]} & set(sim.ROCK_DEFS))
        expected = {"Arcane Signet": (4, 0), "Commander's Sphere": (4, 0), "Patchwork Banner": (4, 0),
                    "Sol Ring": (3, 2), "Thought Vessel": (3, 1)}
        self.assertEqual(deck_rocks, sorted(expected))
        for rock in deck_rocks:
            with self.subTest(rock=rock):
                st = state([rock], lands=["Island"] * 3)
                st.play_turn(3)
                pool = st.mana_per_turn[-1]
                self.assertEqual((st.battlefield_rocks, rock in st.hand, (pool.U, pool.C)),
                                 ([rock], False, expected[rock]))

    def test_a_rock_is_cast_only_when_its_cost_is_paid(self):
        cases = [
            # Exactly the cost: cast.
            ("Sol Ring", 1, True),               # {1}
            ("Arcane Signet", 2, True),          # {2}
            ("Thought Vessel", 2, True),         # {2}
            ("Commander's Sphere", 3, True),     # {3}
            ("Patchwork Banner", 3, True),       # {3}
            # One mana short: not cast.
            ("Arcane Signet", 1, False),
            ("Thought Vessel", 1, False),
            ("Commander's Sphere", 2, False),
            ("Patchwork Banner", 2, False),
        ]
        for rock, islands, cast in cases:
            with self.subTest(rock=rock, islands=islands):
                st = state([rock], lands=["Island"] * islands)
                st.play_turn(3)
                self.assertEqual(rock in st.battlefield_rocks, cast)

    def test_mana_spent_on_a_rock_does_not_pay_for_the_next(self):
        cases = [
            # Two Islands pay Arcane Signet; its {U} alone cannot pay
            # Commander's Sphere's {3}.
            (2, ["Arcane Signet", "Commander's Sphere"], ["Arcane Signet"]),
            # Island pays Sol Ring; Sol Ring's {C}{C} pays Arcane Signet.
            (1, ["Sol Ring", "Arcane Signet"], ["Sol Ring", "Arcane Signet"]),
            # As above, then two Islands and the Signet's {U} pay Commander's Sphere.
            (3, ["Sol Ring", "Arcane Signet", "Commander's Sphere"],
             ["Sol Ring", "Arcane Signet", "Commander's Sphere"]),
        ]
        for islands, hand, want in cases:
            with self.subTest(islands=islands, hand=hand):
                st = state(hand, lands=["Island"] * islands)
                st.play_turn(3)
                self.assertEqual(st.battlefield_rocks, want)

    def test_a_card_outside_the_rock_table_is_not_cast_as_a_rock(self):
        # Everflowing Chalice, Worn Powerstone and Basalt Monolith are not in
        # the rock table (the deck runs none of them): with three Islands each
        # stays in the hand.
        for card in ("Everflowing Chalice", "Worn Powerstone", "Basalt Monolith"):
            with self.subTest(card=card):
                st = state([card], lands=["Island"] * 3)
                st.play_turn(3)
                self.assertEqual((st.battlefield_rocks, card in st.hand), ([], True))


if __name__ == "__main__":
    unittest.main()
