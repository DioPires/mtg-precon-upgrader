"""scripts/mana_simulation_broodfire_hatchery.py through its public functions.

Expected values are read off the card costs (data/card-metadata.json,
2026-11-30): Raph & Mikey, Troublemakers costs {5}{R/G}{R/G}, and a two-colour
hybrid symbol is one mana that either of its colours pays (owner decision
2026-11-30).

The tapped-land-drop case reads the card texts in the same file
(2026-12-21): Jetmir's Garden "This land enters tapped."; Nature's Lore
({1}{G}) "Search your library for a Forest card, put that card onto the
battlefield, then shuffle." (untapped); Temple Garden, a Forest, "As this
land enters, you may pay 2 life. If you don't, it enters tapped." (paid);
Llanowar Elves ({G}) "{T}: Add {G}.", from the turn after it is cast. The
"tapped land drop" figure counts the land the turn's land drop put onto the
battlefield when it entered tapped; a land a ramp spell finds does not count
(approved mana-table plan, decision 1).
"""

import copy
import importlib
import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sim = importlib.import_module("scripts.mana_simulation_broodfire_hatchery")
ROOT = Path(__file__).resolve().parent.parent
METADATA = json.loads((ROOT / "data" / "card-metadata.json").read_text())
RAPH = "Raph & Mikey, Troublemakers"
FILLER = "Worldspine Wurm"   # {8}{G}{G}{G}: never a land drop or a mana card here


def pinned_game(seven, rest=(FILLER,) * 13, metadata=METADATA):
    """run_simulation (the function the exporter's chunks run), one game, the
    shuffle pinned: ``seven`` is the opening hand and ``rest`` the library,
    drawn from its end (the last card of ``rest`` is turn 1's draw)."""
    order = list(rest) + list(seven)
    with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        return sim.run_simulation(list(order), metadata, 1)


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



class TappedLandDropTests(unittest.TestCase):
    def test_a_tapped_land_drop_counts_when_a_ramp_spell_finds_an_untapped_land(self):
        # Forest, Jetmir's Garden, Llanowar Elves, Nature's Lore; Temple
        # Garden at the bottom of the library. Turn 1: the Forest (untapped)
        # and the Elves. Turn 2: the Garden, tapped, is the land drop; the
        # Forest and the Elves cast Nature's Lore, which finds Temple Garden,
        # untapped. Mana: 1, then the Forest, the Elves and Temple Garden, 3,
        # then all four, 4. The turn-2 land drop entered tapped: 0 and 1.
        stats = pinned_game(["Forest", "Jetmir's Garden", "Llanowar Elves", "Nature's Lore"] + [FILLER] * 3,
                            rest=["Temple Garden"] + [FILLER] * 13)
        self.assertEqual(([stats["mana_by_turn"][t][0] for t in (1, 2, 3)], stats["tapped_land_turns"]),
                         ([1, 3, 4], {1: 0, 2: 1}))


def mana(stats, *ts):
    return [stats["mana_by_turn"][t][0] for t in ts]


class OnePoolTests(unittest.TestCase):
    """Legal casts (spendable-mana plan, stage 2): the turn's mana cards are
    paid from one pool, so mana spent on one card does not pay for another,
    and a rock's or an untapped found land's mana joins that pool as it
    enters. Card texts (data/card-metadata.json): Sol Ring {1}, "{T}: Add
    {C}{C}."; Arcane Signet {2}, one mana of the commander's colours ({R},
    {G} or {W}); Three Visits {1}{G}, "Search your library for a Forest
    card, put it onto the battlefield" (a basic Forest enters untapped);
    Llanowar Elves {G}, "{T}: Add {G}.", from the turn after it enters;
    Forest {G}, Mountain {R}. The turn's mana record is still the board at
    the end of the turn (stage 3 changes that reading)."""

    def test_mana_spent_on_a_rock_does_not_pay_for_a_ramp_spell(self):
        # Turn 1: the Forest's {G} pays Sol Ring; its {C}{C} cannot pay Three
        # Visits' {G}: 3 ({G} 1). Turn 2: no land; {G} and {C} pay Three
        # Visits, which finds the library's Forest: 4 ({G} 2).
        stats = pinned_game(["Forest", "Sol Ring", "Three Visits"] + [FILLER] * 4,
                            rest=["Forest"] + [FILLER] * 13)
        self.assertEqual((mana(stats, 1, 2), [stats["g_by_turn"][t][0] for t in (1, 2)]),
                         ([3, 4], [1, 2]))

    def test_mana_spent_on_a_rock_does_not_pay_for_a_mana_creature(self):
        # Turn 1: the Forest pays Sol Ring; {C}{C} cannot pay Llanowar
        # Elves' {G}. Turn 2: the Forest pays the Elves, which make nothing
        # that turn: 3. Turn 3: 4.
        stats = pinned_game(["Forest", "Sol Ring", "Llanowar Elves"] + [FILLER] * 4)
        self.assertEqual(mana(stats, 1, 2, 3), [3, 3, 4])

    def test_a_rocks_mana_pays_for_the_next_rock(self):
        # Turn 1: the Forest pays Sol Ring and its {C}{C} pays Arcane Signet:
        # the Forest, Sol Ring and the Signet, 4.
        stats = pinned_game(["Forest", "Sol Ring", "Arcane Signet"] + [FILLER] * 4)
        self.assertEqual(mana(stats, 1), [4])

    def test_an_untapped_land_a_ramp_spell_finds_pays_for_the_next_card(self):
        # Turn 1: the Mountain (ranked above the Forest by name): {R}, no
        # {G} for the Elves. Turn 2: the Forest; {R}{G} pay Three Visits,
        # which finds the library's Forest untapped; its {G} pays Llanowar
        # Elves: 3. Turn 3: Mountain, two Forests and the Elves, 4.
        stats = pinned_game(["Forest", "Mountain", "Three Visits", "Llanowar Elves"] + [FILLER] * 3,
                            rest=["Forest"] + [FILLER] * 13)
        self.assertEqual(mana(stats, 1, 2, 3), [1, 3, 4])


class LandEntryTests(unittest.TestCase):
    """Every land of the deck is played through the run by the mana-table
    guard (tests/test_mana_simulation_tables.py)."""

    def test_a_land_with_no_entry_stops_the_run_before_it_is_drawn(self):
        # A made-up land at the bottom of the library, under thirteen
        # fillers: the seven and ten draws never reach it. The run stops on
        # it all the same, naming the card and the module.
        metadata = copy.deepcopy(METADATA)
        metadata["Made-up Land"] = {"type_line": "Land", "oracle_text": "{T}: Add {C}.", "cmc": 0}
        with self.assertRaisesRegex(ValueError, r"mana_simulation_broodfire_hatchery: Made-up Land"):
            pinned_game(["Forest"] * 3 + [FILLER] * 4, rest=["Made-up Land"] + [FILLER] * 13,
                        metadata=metadata)


if __name__ == "__main__":
    unittest.main()
