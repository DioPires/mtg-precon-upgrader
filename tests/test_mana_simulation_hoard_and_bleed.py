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
- Talisman of Indulgence {2}: "{T}: Add {C}." and "{T}: Add {B} or {R}."
  (the module counts it as {B} or {R}). Ashnod's Altar costs {3} and
  Lightning Greaves {2}: spells the module never casts, read by its "a spell
  castable" figure. Swamp adds {B}, Mountain {R}.
- Spire of Industry: "{T}: Add {C}." and "{T}, Pay 1 life: Add one mana of
  any color. Activate only if you control an artifact." Lotus Petal: "{T},
  Sacrifice this artifact: Add one mana of any color." Phyrexian Reclamation
  costs {B}: never cast here, read by "a spell castable".

The spendable-mana reading (owner-approved plan, decisions 2 and 3,
2026-11-30): the pool is looked at after the land drop and after each card
paid for; the turn's total and each colour are the highest over those
points, and Smaug and "a spell castable" count when payable at one of them.
The module pays a generic cost with {C} first, then {B}, then {R}, then
mana of either colour.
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
        # makes nothing with no other land (0); Lotus Petal ({0}) adds one
        # mana of either colour (1, black possible); it pays Sol Ring ({1}),
        # which adds {C}{C} (2, no black); they pay Arcane Signet ({2}),
        # which adds one of either colour (1). Highest: 2 mana, 1 black.
        # Turn 2: Sol Ring and Signet, 3, one of them black. Smaug's
        # {3}{B}{R} is never payable.
        stats = pinned_game([POOL, "Lotus Petal", "Sol Ring", "Arcane Signet"] + [FILLER] * 3)
        self.assertEqual(
            (by_turn(stats, "mana_by_turn", (1, 2)), by_turn(stats, "b_by_turn", (1, 2)),
             stats["commander_castable_turn"]),
            ([[2], [3]], [[1], [1]], []))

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


FOUR_LANDS = ["Swamp", "Mountain", "Swamp", "Mountain"] + [FILLER] * 3


def turn_four_draws(card):
    """The library under FOUR_LANDS: turn 4 draws ``card``, every other draw
    is a filler."""
    return [FILLER] * 8 + [card] + [FILLER] * 3


class SpendableManaTests(unittest.TestCase):
    """The turn's record is read at its points (module docstring)."""

    def test_lands_that_pay_for_a_rock_do_not_also_cast_smaug_that_turn(self):
        # FOUR_LANDS: Swamp, Swamp, Mountain, Mountain on turns 1-4; turn 4
        # draws Arcane Signet. Turn 4: four lands (4), two of them pay the
        # Signet, which adds one (3): Smaug's {3}{B}{R} is payable at
        # neither point. Turn 5 (no land): four lands and the Signet, 5,
        # Smaug payable: the Signet's mana counts from the following turn.
        stats = pinned_game(FOUR_LANDS, turn_four_draws("Arcane Signet"))
        self.assertEqual((by_turn(stats, "mana_by_turn", (4, 5)), stats["commander_castable_turn"]),
                         ([[4], [5]], [5]))

    def test_sol_ring_cast_off_one_land_casts_smaug_that_turn(self):
        # FOUR_LANDS; turn 4 draws Sol Ring. Turn 4: four lands (4); a
        # Swamp pays Sol Ring, which adds {C}{C}: {B}, {R}{R}, {C}{C} (5)
        # pay Smaug's {3}{B}{R} that turn. Turn 5: four lands and Sol Ring, 6.
        stats = pinned_game(FOUR_LANDS, turn_four_draws("Sol Ring"))
        self.assertEqual((by_turn(stats, "mana_by_turn", (4, 5)), stats["commander_castable_turn"]),
                         ([[5], [6]], [4]))

    def test_lotus_petal_counts_on_the_turn_it_is_used(self):
        # FOUR_LANDS; turn 4 draws Lotus Petal ({0}). Turn 4: four lands
        # (4), then the Petal's one mana of either colour (5): Smaug is
        # payable. Turn 5: the Petal is gone, 4.
        stats = pinned_game(FOUR_LANDS, turn_four_draws("Lotus Petal"))
        self.assertEqual((by_turn(stats, "mana_by_turn", (4, 5)), stats["commander_castable_turn"]),
                         ([[5], [4]], [4]))

    def test_a_sacrificed_lotus_petal_is_no_artifact_for_spire_of_industry_later(self):
        # The kept seven: Spire of Industry, Mountain, Lotus Petal, Phyrexian
        # Reclamation and three fillers. Turn 1: Spire (it makes both colours
        # and outranks the Mountain). By the card, Spire's "{T}, Pay 1 life:
        # Add one mana of any color. Activate only if you control an
        # artifact." works while the Petal is out: Spire's {B}, then the
        # Petal's {B} (2, 2 black). The module's stated floor reads Spire's
        # gate before the turn's casts, with no artifact: {C} (1); the Petal
        # ({0}) is sacrificed for one mana of either colour: {C} and {B} or
        # {R} (2, 1 black), the Reclamation payable. Turn 2: the Mountain; the
        # Petal is gone, so no artifact: Spire {C} and {R} (2, no black), the
        # Reclamation payable at no point.
        stats = pinned_game(["Spire of Industry", "Mountain", "Lotus Petal", "Phyrexian Reclamation"]
                            + [FILLER] * 3)
        self.assertEqual((by_turn(stats, "mana_by_turn", (1, 2)), by_turn(stats, "b_by_turn", (1, 2)),
                          by_turn(stats, "castable_spell_by_turn", (1, 2))),
                         ([[2], [2]], [[1], [0]], [1, 0]))

    def test_an_artifact_land_turns_on_spire_of_industry(self):
        # As above with Great Furnace (Artifact Land, "{T}: Add {R}.") for
        # the Mountain. Turn 1 as above (2, 1 black, the Reclamation
        # payable). Turn 2: the Furnace is an artifact, so Spire makes one
        # mana of any colour: Spire's {B} and the Furnace's {R} (2, 1 black),
        # Phyrexian Reclamation ({B}) payable.
        stats = pinned_game(["Spire of Industry", "Great Furnace", "Lotus Petal", "Phyrexian Reclamation"]
                            + [FILLER] * 3)
        self.assertEqual((by_turn(stats, "mana_by_turn", (1, 2)), by_turn(stats, "b_by_turn", (1, 2)),
                          by_turn(stats, "castable_spell_by_turn", (1, 2))),
                         ([[2], [2]], [[1], [1]], [1, 1]))

    def test_the_artifact_lands_are_the_deck_s_artifact_lands(self):
        # Spire of Industry's gate counts the lands whose type line has
        # Artifact: Great Furnace, Vault of Whispers, Treasure Vault.
        deck = json.loads((ROOT / "data" / "commanders" / "hoard-and-bleed" / "deck.json").read_text())
        artifact_lands = {e["name"] for e in deck["decklist"]
                          if {"Artifact", "Land"} <= set(METADATA[e["name"]]["type_line"].split())}
        self.assertEqual((artifact_lands, getattr(sim, "ARTIFACT_LANDS", None)),
                         ({"Great Furnace", "Vault of Whispers", "Treasure Vault"},) * 2)

    def test_each_colour_is_read_at_its_own_highest_point(self):
        # The kept seven: Swamp, Swamp, Talisman of Indulgence and four
        # fillers. Turn 1: Swamp (1 mana, 1 black, no red); the Talisman's
        # {2} is not payable. Turn 2: two Swamps ({B}{B}: 2 black, no red)
        # pay the Talisman, which adds {B} or {R} (1, 1 black, 1 red): 2
        # mana, 2 black, 1 red, at different points. Turn 3: two Swamps and
        # the Talisman: 3, 3 black, 1 red.
        stats = pinned_game(["Swamp", "Swamp", "Talisman of Indulgence"] + [FILLER] * 4)
        self.assertEqual(
            (by_turn(stats, "mana_by_turn", (1, 2, 3)), by_turn(stats, "b_by_turn", (1, 2, 3)),
             by_turn(stats, "r_by_turn", (1, 2, 3))),
            ([[1], [2], [3]], [[1], [2], [3]], [[0], [1], [1]]))

    def test_smaug_is_payable_at_one_point_never_from_colours_of_two(self):
        # The kept seven: five Swamps and two fillers; turn 5 draws Talisman
        # of Indulgence. Turn 5: five Swamps (5 mana, no red), two of them
        # pay the Talisman ({B}{B}{B} and {B} or {R}: 4 mana, 1 red). The
        # turn's highest figures (5 mana, 5 black, 1 red) would pay Smaug's
        # {3}{B}{R}; neither point does. Turn 6 (no land): five Swamps and
        # the Talisman, 6 with red: payable.
        stats = pinned_game(["Swamp"] * 5 + [FILLER] * 2, [FILLER] * 7 + ["Talisman of Indulgence"] + [FILLER] * 4)
        self.assertEqual(
            ((stats["mana_by_turn"][5], stats["b_by_turn"][5], stats["r_by_turn"][5]),
             stats["commander_castable_turn"]),
            (([5], [5], [1]), [6]))

    def test_a_spell_counts_as_castable_only_when_payable_at_one_point(self):
        # (A) The kept seven: Swamp, Mountain, Arcane Signet, Ashnod's Altar
        # ({3}) and three fillers. Turn 2: Swamp and Mountain (2) pay the
        # Signet (1): the Altar is payable at neither point. Turn 3 (no
        # land): the lands and the Signet, 3: the Altar is. (B) The kept
        # seven: Swamp, Sol Ring, Lightning Greaves ({2}) and four fillers.
        # Turn 1: the Swamp (1) cannot pay the Greaves; it pays Sol Ring,
        # whose {C}{C} can.
        signet = pinned_game(["Swamp", "Mountain", "Arcane Signet", "Ashnod's Altar"] + [FILLER] * 3)
        sol_ring = pinned_game(["Swamp", "Sol Ring", "Lightning Greaves"] + [FILLER] * 4)
        self.assertEqual((by_turn(signet, "castable_spell_by_turn", (1, 2, 3)),
                          sol_ring["castable_spell_by_turn"][1]),
                         ([0, 0, 1], 1))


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
