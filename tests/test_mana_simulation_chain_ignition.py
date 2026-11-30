"""scripts/mana_simulation_chain_ignition.py through its public functions.

Expected values are read off the card texts (data/card-metadata.json,
2026-11-30): Sol Ring {1}, adds {C}{C}; Arcane Signet {2}, one mana of the
commander's colour identity (blue or red); Talisman of Creativity {2}, {C}, or
{U} or {R} for 1 life (the module counts it as {U} or {R}); Thought Vessel {2},
adds {C}; Lotus Petal {0}, sacrificed for one mana of any colour (the module
credits it on the turn it is cast only). Island adds {U}. A rock's mana can pay
for the next rock the turn it enters; mana spent on one rock cannot pay for
another. Mox Amber is outside the rock table (it makes mana only with a
legendary creature or planeswalker out, which this model does not track).
"""

import importlib
import json
import unittest
from pathlib import Path

sim = importlib.import_module("scripts.mana_simulation_chain_ignition")
ROOT = Path(__file__).resolve().parent.parent
METADATA = json.loads((ROOT / "data" / "card-metadata.json").read_text())
DECK = json.loads((ROOT / "data" / "commanders" / "chain-ignition" / "deck.json").read_text())
FILLER = "Brainstorm"   # never a land drop or a mana card here


def state(hand, lands=(), library=(FILLER,) * 5):
    """A game state with this hand and these lands (all untapped), and
    ``library`` drawn from its end."""
    names = set(hand) | set(lands) | set(library)
    land_set = {n for n in names if sim.is_land_card(n, METADATA)}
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
        # Islands ({U} each) plus the rock's mana, as ({U}, {C}, either
        # colour) counts.
        deck_rocks = sorted({c["name"] for c in DECK["decklist"]} & set(sim.ROCK_DEFS))
        expected = {"Arcane Signet": (3, 0, 1), "Lotus Petal": (3, 0, 1), "Sol Ring": (3, 2, 0),
                    "Talisman of Creativity": (3, 0, 1), "Thought Vessel": (3, 1, 0)}
        self.assertEqual(deck_rocks, sorted(expected))
        for rock in deck_rocks:
            with self.subTest(rock=rock):
                st = state([rock], lands=["Island"] * 3)
                st.play_turn(3)
                pool = st.mana_per_turn[-1]
                self.assertEqual((st.battlefield_rocks, rock in st.hand, (pool.U, pool.C, pool.flexible)),
                                 ([rock], False, expected[rock]))

    def test_a_rock_is_cast_only_when_its_cost_is_paid(self):
        cases = [
            # Exactly the cost: cast.
            ("Lotus Petal", 0, True),            # {0}
            ("Sol Ring", 1, True),               # {1}
            ("Arcane Signet", 2, True),          # {2}
            ("Talisman of Creativity", 2, True),  # {2}
            ("Thought Vessel", 2, True),         # {2}
            # One mana short: not cast.
            ("Sol Ring", 0, False),
            ("Arcane Signet", 1, False),
            ("Talisman of Creativity", 1, False),
            ("Thought Vessel", 1, False),
        ]
        for rock, islands, cast in cases:
            with self.subTest(rock=rock, islands=islands):
                st = state([rock], lands=["Island"] * islands)
                st.play_turn(3)
                self.assertEqual(rock in st.battlefield_rocks, cast)

    def test_mana_spent_on_a_rock_does_not_pay_for_the_next(self):
        cases = [
            # Two Islands pay Arcane Signet; its one mana alone cannot pay
            # Thought Vessel's {2}.
            (2, ["Arcane Signet", "Thought Vessel"], ["Arcane Signet"]),
            # Island pays Sol Ring; Sol Ring's {C}{C} pays Arcane Signet.
            (1, ["Sol Ring", "Arcane Signet"], ["Sol Ring", "Arcane Signet"]),
            # No land: Lotus Petal's one mana pays Sol Ring.
            (0, ["Lotus Petal", "Sol Ring"], ["Lotus Petal", "Sol Ring"]),
        ]
        for islands, hand, want in cases:
            with self.subTest(islands=islands, hand=hand):
                st = state(hand, lands=["Island"] * islands)
                st.play_turn(3)
                self.assertEqual(st.battlefield_rocks, want)

    def test_a_card_outside_the_rock_table_is_not_cast_as_a_rock(self):
        # Mox Amber (in the deck, outside the table) and Fellwar Stone (not in
        # the deck) are not in the rock table: with three Islands each stays
        # in the hand.
        for card in ("Mox Amber", "Fellwar Stone"):
            with self.subTest(card=card):
                st = state([card], lands=["Island"] * 3)
                st.play_turn(3)
                self.assertEqual((st.battlefield_rocks, card in st.hand), ([], True))


if __name__ == "__main__":
    unittest.main()
