"""scripts/mana_simulation_the_white_forge.py through its public functions.

Expected values are read off the card texts (scripts/card_lookup.py,
2026-11-30): Sol Ring {1}, adds {C}{C}; Arcane Signet {2}, adds one mana of
the commander's color identity (white); The Mind Stone {1}{W}, adds {W};
White Auracite {2}{W}{W}, adds {W}. Plains adds {W}, Darksteel Citadel {C}.
A rock's mana can pay for the next rock the turn it enters; mana spent on one
rock cannot pay for another.
"""

import importlib
import json
import unittest
from pathlib import Path

sim = importlib.import_module("scripts.mana_simulation_the_white_forge")
ROOT = Path(__file__).resolve().parent.parent
METADATA = json.loads((ROOT / "data" / "card-metadata.json").read_text())
DECK = json.loads((ROOT / "data" / "commanders" / "the-white-forge" / "deck.json").read_text())
FILLER = "Swords to Plowshares"   # never a land drop or a mana card here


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
        # Four Plains, no land drop. Each rock of the rock table that the deck
        # lists, alone in the hand, is cast. The module records the turn's
        # mana as everything the board makes, the Plains that paid for the
        # rock included (its convention, not the card text): the four Plains
        # ({W} each) plus the rock's mana from its text, as ({W}, {C}) counts.
        deck_rocks = sorted({c["name"] for c in DECK["decklist"]} & set(sim.ROCK_DEFS))
        expected = {"Arcane Signet": (5, 0), "Sol Ring": (4, 2), "The Mind Stone": (5, 0),
                    "White Auracite": (5, 0)}
        self.assertEqual(deck_rocks, sorted(expected))
        for rock in deck_rocks:
            with self.subTest(rock=rock):
                st = state([rock], lands=["Plains"] * 4)
                st.play_turn(4)
                pool = st.mana_per_turn[-1]
                self.assertEqual((st.battlefield_rocks, rock in st.hand, (pool.W, pool.C)),
                                 ([rock], False, expected[rock]))

    def test_a_rock_is_cast_only_when_its_cost_is_paid(self):
        cases = [
            # Exactly the cost: cast.
            ("Sol Ring", ["Plains"], [], True),                                  # {1}
            ("Arcane Signet", ["Plains", "Plains"], [], True),                   # {2}
            ("The Mind Stone", ["Plains", "Darksteel Citadel"], [], True),       # {1}{W}
            ("White Auracite", ["Plains", "Plains"], ["Sol Ring"], True),        # {2}{W}{W}
            # One mana short, or the colour missing: not cast.
            ("Arcane Signet", ["Plains"], [], False),
            ("The Mind Stone", ["Plains"], [], False),
            ("The Mind Stone", ["Darksteel Citadel"], ["Sol Ring"], False),      # no {W}
            ("White Auracite", ["Plains"] * 3, [], False),
            ("White Auracite", ["Plains", "Darksteel Citadel"], ["Sol Ring"], False),  # one {W}
        ]
        for rock, lands, rocks, cast in cases:
            with self.subTest(rock=rock, lands=lands, rocks=rocks):
                st = state([rock], lands=lands, rocks=rocks)
                st.play_turn(4)
                self.assertEqual(rock in st.battlefield_rocks, cast)

    def test_mana_spent_on_a_rock_does_not_pay_for_the_next(self):
        cases = [
            # Two Plains pay Arcane Signet; two Plains and its {W} are three,
            # one short of White Auracite.
            (["Plains"] * 4, ["Arcane Signet", "White Auracite"], ["Arcane Signet"]),
            # Plains pays Sol Ring; Sol Ring's {C}{C} pays Arcane Signet.
            (["Plains"], ["Sol Ring", "Arcane Signet"], ["Sol Ring", "Arcane Signet"]),
            # Plains: Sol Ring; {C}{C}: Arcane Signet; Plains and the Signet's
            # {W}: The Mind Stone; its {W} alone cannot pay White Auracite.
            (["Plains", "Plains"], ["Sol Ring", "Arcane Signet", "The Mind Stone", "White Auracite"],
             ["Sol Ring", "Arcane Signet", "The Mind Stone"]),
        ]
        for lands, hand, want in cases:
            with self.subTest(lands=lands, hand=hand):
                st = state(hand, lands=lands)
                st.play_turn(4)
                self.assertEqual(st.battlefield_rocks, want)

    def test_a_card_outside_the_rock_table_is_not_cast_as_a_rock(self):
        # Mind Stone, Pearl Medallion and Basalt Monolith are not in the rock
        # table (the deck runs none of them): with four Plains each stays in
        # the hand.
        for card in ("Mind Stone", "Pearl Medallion", "Basalt Monolith"):
            with self.subTest(card=card):
                st = state([card], lands=["Plains"] * 4)
                st.play_turn(4)
                self.assertEqual((st.battlefield_rocks, card in st.hand), ([], True))


if __name__ == "__main__":
    unittest.main()
