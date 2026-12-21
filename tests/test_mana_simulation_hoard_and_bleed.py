"""scripts/mana_simulation_hoard_and_bleed.py through its public functions.

Expected values are read off the card texts (data/card-metadata.json,
2026-12-21) and, for the cards this module reads as stand-ins, off its stated
readings (its docstring):
- Reflecting Pool: "{T}: Add one mana of any type that a land you control
  could produce." By the card's rulings (inventory of the mana-table fix,
  Scryfall rulings 2025-07-25) a tapped land counts, costs are ignored, and
  the Pool makes nothing with no other land; rocks are not lands.
- Bojuka Bog: "This land enters tapped." and "{T}: Add {B}."
- Smoldering Marsh: "This land enters tapped unless you control two or more
  basic lands." Turbulent Crater: "This land enters tapped unless your
  opponents control eight or more lands." (the module's stated reading,
  DEC-929: from the fourth land drop). Bloodstained Mire: "Search your library
  for a Swamp or Mountain card, put it onto the battlefield" (not tapped: the
  land enters by its own rule).
- Sol Ring {1}, "{T}: Add {C}{C}."; Arcane Signet {2}, one mana of the
  commander's colour identity (black or red); Lotus Petal {0}, one mana of
  any colour, credited on the turn it is cast only (the module's docstring).
- Smaug, Wicked Worm costs {3}{B}{R}. Mycosynth Lattice ({6}) is the filler:
  never a land and never cast here.
"""

import copy
import importlib
import json
import unittest
from pathlib import Path
from unittest.mock import patch

sim = importlib.import_module("scripts.mana_simulation_hoard_and_bleed")
ROOT = Path(__file__).resolve().parent.parent
METADATA = json.loads((ROOT / "data" / "card-metadata.json").read_text())
FILLER = "Mycosynth Lattice"
POOL = "Reflecting Pool"


def pinned_game(seven, rest=(FILLER,) * 12, metadata=METADATA):
    """run_simulation, one game, the shuffle pinned: ``seven`` is the opening
    hand and ``rest`` the library, drawn from its end (turn 1 draws
    ``rest[-1]``)."""
    order = list(rest) + list(seven)
    with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        return sim.run_simulation(list(order), metadata, 1)


def by_turn(stats, key, turns):
    return [stats[key][t] for t in turns]


class ReflectingPoolTests(unittest.TestCase):
    def test_the_pool_reads_the_other_lands_tapped_ones_included(self):
        # The kept seven: Reflecting Pool, Bojuka Bog and five fillers. Turn
        # 1: the Pool (untapped, Bog enters tapped); it is the only land, so
        # it makes nothing. Turn 2: Bog enters tapped; the Pool makes {B},
        # the one type Bog could produce. Turn 3: Bog {B} and the Pool {B}:
        # two black, no red.
        stats = pinned_game([POOL, "Bojuka Bog"] + [FILLER] * 5)
        self.assertEqual(
            (by_turn(stats, "mana_by_turn", (1, 2, 3)), by_turn(stats, "b_by_turn", (1, 2, 3)),
             by_turn(stats, "r_by_turn", (1, 2, 3)), stats["tapped_land_turns"]),
            ([[0], [1], [2]], [[0], [1], [2]], [[0], [0], [0]], {1: 0, 2: 1}))

    def test_beside_a_swamp_the_pool_makes_black_only(self):
        # The kept seven: Reflecting Pool, Swamp and five fillers. Turn 1:
        # Swamp (a Pool with no other land would make nothing), one black.
        # Turn 2: the Pool makes {B}, the one type the Swamp could produce:
        # two black, no red.
        stats = pinned_game([POOL, "Swamp"] + [FILLER] * 5)
        self.assertEqual(
            (by_turn(stats, "mana_by_turn", (1, 2)), by_turn(stats, "b_by_turn", (1, 2)),
             by_turn(stats, "r_by_turn", (1, 2))),
            ([[1], [2]], [[1], [2]], [[0], [0]]))

    def test_a_rock_is_not_a_land_the_pool_copies(self):
        # The kept seven: Reflecting Pool, Lotus Petal, Sol Ring, Arcane
        # Signet and three fillers; no land is drawn. Turn 1: the Pool, which
        # makes nothing with no other land; Lotus Petal ({0}) pays Sol Ring
        # ({1}), whose {C}{C} pay Arcane Signet ({2}). The turn's record (the
        # module's end-of-turn board): Sol Ring {C}{C}, Signet one, Petal one
        # (its own turn): 4, which cannot pay Smaug's {3}{B}{R}. Turn 2: Sol
        # Ring and Signet, 3. Smaug is never castable.
        stats = pinned_game([POOL, "Lotus Petal", "Sol Ring", "Arcane Signet"] + [FILLER] * 3)
        self.assertEqual(
            (by_turn(stats, "mana_by_turn", (1, 2)), by_turn(stats, "b_by_turn", (1, 2)),
             stats["commander_castable_turn"]),
            ([[4], [3]], [[2], [1]], []))

    def test_the_pool_reads_the_types_a_land_could_produce_not_what_it_is_counted_as(self):
        # The Mycosynth Gardens: "{T}: Add {C}." and "{1}, {T}: Add one mana
        # of any color.": the module counts its mana as {C}, yet it could
        # produce every colour (costs ignored), so the Pool beside it makes
        # {B} or {R}. Treasure Vault ("{T}: Add {C}.") could produce {C}
        # only: the Pool makes {C}. Turn 2, both lands out untapped: (mana,
        # black, red).
        gardens = pinned_game([POOL, "The Mycosynth Gardens"] + [FILLER] * 5)
        vault = pinned_game([POOL, "Treasure Vault"] + [FILLER] * 5)
        self.assertEqual(
            ((gardens["mana_by_turn"][2], gardens["b_by_turn"][2], gardens["r_by_turn"][2]),
             (vault["mana_by_turn"][2], vault["b_by_turn"][2], vault["r_by_turn"][2])),
            (([2], [1], [1]), ([2], [0], [0])))


class FetchedLandEntryTests(unittest.TestCase):
    def test_a_fetched_smoldering_marsh_enters_by_its_own_rule(self):
        # (A) The kept seven: Bloodstained Mire, Swamp and five fillers; the
        # library's one Swamp or Mountain card is Smoldering Marsh. Turn 1:
        # the Mire finds the Marsh, which enters tapped (no basic land out):
        # no mana, a tapped land drop. Turn 2: Swamp; Marsh and Swamp, 2.
        # (B) The kept seven: Swamp, Mountain and five fillers; turn 3 draws
        # the Mire. Swamp, then Mountain, then the Mire finds the Marsh, which
        # enters untapped (two basic lands out): 3 on turn 3.
        first = pinned_game(["Bloodstained Mire", "Swamp"] + [FILLER] * 5,
                            ["Smoldering Marsh"] + [FILLER] * 12)
        second = pinned_game(["Swamp", "Mountain"] + [FILLER] * 5,
                             ["Smoldering Marsh"] + [FILLER] * 9 + ["Bloodstained Mire", FILLER, FILLER])
        self.assertEqual(
            (by_turn(first, "mana_by_turn", (1, 2)), first["tapped_land_turns"],
             by_turn(second, "mana_by_turn", (1, 2, 3))),
            ([[0], [2]], {1: 1, 2: 0}, [[1], [2], [3]]))

    def test_a_fetched_turbulent_crater_enters_by_its_own_rule(self):
        # (A) The kept seven: Bloodstained Mire, Swamp and five fillers; the
        # library's one Swamp or Mountain card is Turbulent Crater. Turn 1:
        # the Mire finds the Crater, which enters tapped (first land drop):
        # no mana, a tapped land drop. Turn 2: Swamp; 2. (B) The kept seven:
        # Swamp, Mountain, Mountain and four fillers; turn 4 draws the Mire.
        # Swamp, Mountain, Mountain, then the Mire finds the Crater as the
        # fourth land drop: untapped, 4 on turn 4.
        first = pinned_game(["Bloodstained Mire", "Swamp"] + [FILLER] * 5,
                            ["Turbulent Crater"] + [FILLER] * 12)
        second = pinned_game(["Swamp", "Mountain", "Mountain"] + [FILLER] * 4,
                             ["Turbulent Crater"] + [FILLER] * 8 + ["Bloodstained Mire"] + [FILLER] * 3)
        self.assertEqual(
            (by_turn(first, "mana_by_turn", (1, 2)), first["tapped_land_turns"],
             by_turn(second, "mana_by_turn", (1, 2, 3, 4))),
            ([[0], [2]], {1: 1, 2: 0}, [[1], [2], [3], [4]]))


class LandEntryTests(unittest.TestCase):
    """Every land of the deck is played through the run by the mana-table
    guard (tests/test_mana_simulation_tables.py)."""

    def test_a_colourless_land_still_reads_colourless(self):
        # High Market and Treasure Vault: "{T}: Add {C}.", each untapped.
        # Both in the kept seven: turns 1 and 2 make 1 and 2, neither colour.
        stats = pinned_game(["High Market", "Treasure Vault"] + [FILLER] * 5)
        self.assertEqual((by_turn(stats, "mana_by_turn", (1, 2)), by_turn(stats, "b_by_turn", (1, 2)),
                          by_turn(stats, "r_by_turn", (1, 2))),
                         ([[1], [2]], [[0], [0]], [[0], [0]]))

    def test_a_land_with_no_entry_stops_the_run_before_it_is_drawn(self):
        # A made-up land at the bottom of the library, under thirteen
        # fillers: the seven and ten draws never reach it. The run stops on
        # it all the same, naming the card and the module.
        metadata = copy.deepcopy(METADATA)
        metadata["Made-up Land"] = {"type_line": "Land", "oracle_text": "{T}: Add {C}.", "cmc": 0}
        with self.assertRaisesRegex(ValueError, r"mana_simulation_hoard_and_bleed: Made-up Land"):
            pinned_game(["Swamp"] * 3 + [FILLER] * 4, ["Made-up Land"] + [FILLER] * 13, metadata=metadata)

    def test_a_fetchland_is_still_played_first_and_cracked_by_name(self):
        # The kept seven: Prismatic Vista, Swamp and five fillers; the
        # library's one basic land is a Mountain. Turn 1: the Vista (the
        # module plays a fetch land first) finds the Mountain ("a basic land
        # card, put it onto the battlefield"), untapped: one red, no black.
        # Turn 2: Swamp: one of each.
        stats = pinned_game(["Prismatic Vista", "Swamp"] + [FILLER] * 5, ["Mountain"] + [FILLER] * 12)
        self.assertEqual((by_turn(stats, "b_by_turn", (1, 2)), by_turn(stats, "r_by_turn", (1, 2))),
                         ([[0], [1]], [[1], [1]]))


if __name__ == "__main__":
    unittest.main()
