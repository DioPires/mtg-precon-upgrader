"""scripts/mana_simulation_tidal_legion.py through its public functions.

Expected values are read off the card texts (scripts/card_lookup.py,
2026-11-30): Sol Ring {1}, adds {C}{C}; Arcane Signet {2} and Commander's
Sphere {3}, one mana of the commander's color identity (blue); Thought Vessel
{2}, adds {C}; Patchwork Banner {3}, one mana of any color (the module counts
it as {U}, the one colour this deck uses). Island
adds {U}. A rock's mana can pay for the next rock the turn it enters; mana
spent on one rock cannot pay for another.

Lands (data/card-metadata.json, 2026-12-21): "{T}: Add {U}." on Island,
Mystic Sanctuary, Rivendell, Lonely Sandbar, Cephalid Coliseum, Seat of the
Synod and Soporific Springs (the land face of Sink into Stupor); "{T}: Add
{C}." on Fountainport, Reliquary Tower, Command Beacon, Ash Barrens and Three
Tree City (its {2} ability is not read: the module's floor).
"""

import copy
import importlib
import json
import unittest
from pathlib import Path
from unittest.mock import patch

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
                st.play_turn()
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
                st.play_turn()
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
                st.play_turn()
                self.assertEqual(st.battlefield_rocks, want)

    def test_a_card_outside_the_rock_table_is_not_cast_as_a_rock(self):
        # Everflowing Chalice, Worn Powerstone and Basalt Monolith are not in
        # the rock table (the deck runs none of them): with three Islands each
        # stays in the hand.
        for card in ("Everflowing Chalice", "Worn Powerstone", "Basalt Monolith"):
            with self.subTest(card=card):
                st = state([card], lands=["Island"] * 3)
                st.play_turn()
                self.assertEqual((st.battlefield_rocks, card in st.hand), ([], True))



# A card of the deck ({4}{U}{U}) that is neither a land, a rock nor a payoff,
# and that two or three Islands cannot cast.
COSTLY = "Harmonized Crescendo"


def pinned_game(seven, draws=()):
    """run_simulation (the function the exporter's chunks run), one game, the
    shuffle pinned: ``seven`` padded with COSTLY is the opening hand and
    ``draws`` the draws of turns 1, 2, ... in order, then COSTLY."""
    seven = list(seven) + [COSTLY] * (7 - len(seven))
    order = [COSTLY] * 12 + list(reversed(draws)) + seven
    with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        return sim.run_simulation(list(order), METADATA, 1)


class OnePoolTests(unittest.TestCase):
    """Legal casts (spendable-mana plan, stage 2): the turn's rocks, the
    commander and the payoffs are paid from one pool, so mana spent on one
    does not pay for another, and a payoff that was cast leaves the hand.
    Card texts: Namor the Sub-Mariner {1}{U}{U}, a legendary creature;
    Arcane Signet {2}, one mana of the commander's colours ({U}); Rivendell
    "enters tapped unless you control a legendary creature. {T}: Add {U}.";
    Deeproot Pilgrimage {1}{U}, an enchantment; Lullmage Mentor {1}{U}{U}, a
    creature; Island {U}. The module casts Namor once it can pay for him after
    its rocks; the turn's mana record is still the board at the end of the
    turn (stage 3 changes that reading)."""

    def test_mana_spent_on_a_rock_does_not_pay_for_the_commander(self):
        # Turns 1-3: an Island each (Rivendell would enter tapped). Turn 3
        # draws Arcane Signet: two Islands pay it; the third Island and the
        # Signet are {U}{U}, one short of Namor. Turn 4: Rivendell enters
        # tapped (no legendary creature): three Islands and the Signet, 4;
        # they pay Namor. Turn 5: Rivendell too, 5.
        stats = pinned_game(["Island", "Island", "Island", "Rivendell"], draws=[COSTLY, COSTLY, "Arcane Signet"])
        self.assertEqual([stats["mana_by_turn"][t][0] for t in (3, 4, 5)], [4, 4, 5])

    def test_mana_spent_on_the_commander_does_not_pay_for_a_payoff(self):
        # Turn 2: two Islands pay Deeproot Pilgrimage (one payoff). Turn 3:
        # three Islands pay Namor; nothing is left for Lullmage Mentor, drawn
        # that turn. Turn 4: four Islands pay the Mentor (two payoffs). The
        # engine figure counts the turns with two payoffs out.
        stats = pinned_game(["Island"] * 4 + ["Deeproot Pilgrimage"], draws=[COSTLY, COSTLY, "Lullmage Mentor"])
        self.assertEqual([stats["engine_ready_by_turn"][t] for t in (2, 3, 4)], [0, 0, 1])

    def test_a_payoff_that_was_cast_leaves_the_hand(self):
        # Turn 2: two Islands pay Deeproot Pilgrimage. From then on the hand
        # holds only Harmonized Crescendo ({4}{U}{U}), which two Islands
        # cannot cast: no castable spell on turns 1 to 3.
        stats = pinned_game(["Island", "Island", "Deeproot Pilgrimage"])
        self.assertEqual([stats["castable_spell_by_turn"][t] for t in (1, 2, 3)], [0, 0, 0])


class LandEntryTests(unittest.TestCase):
    """Every land of the deck is played through the run by the mana-table
    guard (tests/test_mana_simulation_tables.py)."""

    def test_a_land_with_no_entry_stops_the_run_before_it_is_drawn(self):
        # A made-up land at the bottom of the library, under thirteen
        # fillers: the seven and ten draws never reach it. run_simulation
        # (the function the exporter's chunks run), the shuffle pinned, stops
        # on it all the same, naming the card and the module.
        metadata = copy.deepcopy(METADATA)
        metadata["Made-up Land"] = {"type_line": "Land", "oracle_text": "{T}: Add {C}.", "cmc": 0}
        order = ["Made-up Land"] + [FILLER] * 13 + ["Island"] * 3 + [FILLER] * 4
        with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
            with self.assertRaisesRegex(ValueError, r"mana_simulation_tidal_legion: Made-up Land"):
                sim.run_simulation(list(order), metadata, 1)


if __name__ == "__main__":
    unittest.main()
