"""scripts/mana_simulation_eternal_agony.py through its simulation run.

Expected values are read off the card texts (data/card-metadata.json,
2026-12-21):
- Blightstep Pathway // Searstep Pathway: front face "{T}: Add {B}.", back
  face "{T}: Add {R}."; one face is played, and it stays that face. The face
  is the goldfish's rule (approved mana-table plan): the one that adds a
  commander colour ({B} or {R}) the lands on the battlefield lack, the front
  face on a tie.
- Mount Doom: "{T}, Pay 1 life: Add {B} or {R}." Exotic Orchard: "Add one
  mana of any color that a land an opponent controls could produce", read as
  the commander's colours, {B} or {R}, as the approved plan reads it in every
  deck (a goldfish has no opponents).
- Turbulent Crater (Land — Swamp Mountain): "({T}: Add {B} or {R}.)" and
  "enters tapped unless your opponents control eight or more lands", which
  the module reads as untapped from the fourth land drop (DEC-946).
- Crypt Ghast ({3}{B}): "Whenever you tap a Swamp for mana, add an additional
  {B}." Blood Crypt, Smoldering Marsh and Turbulent Crater are Swamps (Land —
  Swamp Mountain); Urborg, Tomb of Yawgmoth: "Each land is a Swamp in
  addition to its other land types." Blood Crypt: "As this land enters, you
  may pay 2 life" (paid: untapped). Smoldering Marsh: "enters tapped unless
  you control two or more basic lands." Command Tower: one mana of the
  commander's colours.
- Leechridden Swamp: "This land enters tapped." Bloodstained Mire puts the
  land it finds "onto the battlefield" and says nothing of tapped: the land
  enters as its own text says.
- Ash Barrens, Shivan Gorge: "{T}: Add {C}."

The module counts {B}, {R}, {C} and flexible ({B} or {R}) mana; the colour
figures are black plus flexible and red plus flexible. It credits Crypt
Ghast from the turn it is cast (kept: left to the spendable-mana change).

Each case runs the module's simulation (``_run_chunk``, the function the
exporter's ``run_parallel`` runs for each chunk) with the random generator
seeded, or with the shuffle pinned where the library order decides the case.
"""

import importlib
import json
import random
import unittest
from pathlib import Path
from unittest.mock import patch

sim = importlib.import_module("scripts.mana_simulation_eternal_agony")
ROOT = Path(__file__).resolve().parent.parent
METADATA = json.loads((ROOT / "data" / "card-metadata.json").read_text())
# An enchantment the deck runs, {5}{B}: never a land drop or a mana card here.
FILLER = "Wound Reflection"
PATHWAY = "Blightstep Pathway // Searstep Pathway"
MIRE = "Bloodstained Mire"
SEED = 0xDEC1115
GAMES = 10


def seeded_run(deck, games=GAMES, metadata=METADATA):
    """The module's simulation run on ``deck``, the random generator seeded."""
    random.seed(SEED)
    return sim._run_chunk((list(deck), metadata, games))


def pinned_game(seven, rest=(FILLER,) * 12, metadata=METADATA):
    """The module's simulation run, one game, the shuffle pinned: ``seven`` is
    the opening hand and ``rest`` the library, drawn from its end."""
    order = list(rest) + list(seven)
    with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        return sim._run_chunk((list(order), metadata, 1))


def first_turns(stats, key, upto):
    return [stats[key][t][0] for t in range(1, upto + 1)]


class PathwayTests(unittest.TestCase):
    def test_the_pathway_is_played_as_one_face_for_the_game(self):
        # (A) The Pathway and a Mountain: turn 1 plays the Pathway (an
        # untapped land of either colour ranks first) on an empty
        # battlefield: both colours lacking, the front face, {B}. Turn 2 adds
        # the Mountain: black 1, red 1.
        # (B) Two Swamps; turn 2 draws the Pathway. Turn 1: a Swamp. Turn 2:
        # the Pathway beside {B}: the back face, {R}: black 1, red 1. Turn 3
        # adds the other Swamp; the Pathway stays {R}: black 2, red 1.
        # (C) Swamp and Mountain; turn 3 draws the Pathway. Both colours are
        # out: the front face, {B}: black 2, red 1 on turn 3.
        a = pinned_game([PATHWAY, "Mountain"] + [FILLER] * 5)
        b = pinned_game(["Swamp", "Swamp"] + [FILLER] * 5, rest=[FILLER] * 10 + [PATHWAY, FILLER])
        c = pinned_game(["Swamp", "Mountain"] + [FILLER] * 5, rest=[FILLER] * 9 + [PATHWAY, FILLER, FILLER])
        self.assertEqual(
            ((first_turns(a, "b_by_turn", 2), first_turns(a, "r_by_turn", 2)),
             (first_turns(b, "b_by_turn", 3), first_turns(b, "r_by_turn", 3)),
             (first_turns(c, "b_by_turn", 3), first_turns(c, "r_by_turn", 3))),
            (([1, 1], [0, 1]),
             ([1, 1, 2], [0, 1, 1]),
             ([1, 1, 2], [0, 1, 1])))

    def test_the_pathway_reads_what_the_lands_on_the_battlefield_make(self):
        # Tainted Peak ("{T}: Add {C}." and "{T}: Add {B} or {R}. Activate
        # only if you control a Swamp."), a Swamp and Necropotence
        # ({B}{B}{B}); turn 3 draws the Pathway. Turn 1: Tainted Peak (it
        # outranks the Swamp alone), {C}. Turn 2: the Swamp; the Peak now
        # makes {B} or {R}. Turn 3: both colours are out: a tie, the front
        # face, {B}: black 3, red 1, and Necropotence is castable.
        stats = pinned_game(["Tainted Peak", "Swamp", "Necropotence"] + [FILLER] * 4,
                            rest=[FILLER] * 9 + [PATHWAY, FILLER, FILLER])
        self.assertEqual((first_turns(stats, "b_by_turn", 3), stats["r_by_turn"][3],
                          stats["castable_spell_by_turn"][3]),
                         ([0, 2, 3], [1], 1))


class LandColourTests(unittest.TestCase):
    def test_mount_doom_and_exotic_orchard_make_black_or_red(self):
        # 99 copies: one untapped land on turn 1, one mana, {B} or {R}.
        for card in ("Mount Doom", "Exotic Orchard"):
            with self.subTest(card=card):
                stats = seeded_run([card] * 99)
                self.assertEqual((stats["mana_by_turn"][1], stats["b_by_turn"][1], stats["r_by_turn"][1]),
                                 ([1] * GAMES, [1] * GAMES, [1] * GAMES))

    def test_turbulent_crater_makes_black_or_red_from_the_fourth_land(self):
        # 99 copies: the first three enter tapped, the fourth untapped. Mana
        # on turns 1 to 5: 0, 1, 2, 4, 5; on turn 2, one {B} or {R}; both
        # turn-1 and turn-2 land drops tapped.
        stats = seeded_run(["Turbulent Crater"] * 99)
        self.assertEqual(
            ([stats["mana_by_turn"][t] for t in range(1, 6)], stats["b_by_turn"][2], stats["r_by_turn"][2],
             stats["tapped_land_turns"]),
            ([[0] * GAMES, [1] * GAMES, [2] * GAMES, [4] * GAMES, [5] * GAMES],
             [1] * GAMES, [1] * GAMES, {1: GAMES, 2: GAMES}))


class CryptGhastTests(unittest.TestCase):
    def test_crypt_ghast_adds_black_for_each_swamp_tapped(self):
        # (A) Blood Crypt, two Swamps, Smoldering Marsh, Turbulent Crater and
        # Crypt Ghast. Lands by rank: turn 1 Blood Crypt, turns 2 and 3 the
        # Swamps, turn 4 Turbulent Crater (untapped as the fourth land; it
        # and the Marsh, untapped beside two basics, rank equal, and the
        # module breaks the tie by name), turn 5 the Marsh. Turn 4's four
        # mana cast Crypt Ghast. Every land is a Swamp: each adds its mana
        # and one more {B}. Turn 4: Blood Crypt and Turbulent Crater {B} or
        # {R} plus {B} each, the Swamps {B}{B} each: 8 mana, black 8, red 2.
        # Turn 5 adds the Marsh: 10, black 10, red 3.
        # (B) Urborg, Command Tower, Swamp, Mountain and Crypt Ghast. Turn 1
        # Urborg, turn 2 Command Tower, turn 3 the Swamp, turn 4 the
        # Mountain; turn 4's four mana cast Crypt Ghast. With Urborg every
        # land is a Swamp: Urborg {B}{B}, Command Tower {B} or {R} plus {B},
        # Swamp {B}{B}, Mountain {R}{B}: 8 mana, black 7, red 2.
        a = pinned_game(["Blood Crypt", "Swamp", "Swamp", "Smoldering Marsh", "Turbulent Crater",
                         "Crypt Ghast", FILLER])
        b = pinned_game(["Urborg, Tomb of Yawgmoth", "Command Tower", "Swamp", "Mountain",
                         "Crypt Ghast", FILLER, FILLER])
        self.assertEqual(
            ((first_turns(a, "mana_by_turn", 5), a["b_by_turn"][4], a["r_by_turn"][4],
              a["b_by_turn"][5], a["r_by_turn"][5]),
             (b["mana_by_turn"][4], b["b_by_turn"][4], b["r_by_turn"][4])),
            (([1, 2, 3, 8, 10], [8], [2], [10], [3]),
             ([8], [7], [2])))


class FetchTests(unittest.TestCase):
    def test_a_fetched_land_enters_as_its_own_text_says(self):
        # Hand: Bloodstained Mire and Ash Barrens. Turn 1 plays the Mire,
        # which finds the library's one Swamp or Mountain card, on an empty
        # battlefield (no basic land, no other land). Turn 2 plays Ash
        # Barrens, untapped. Smoldering Marsh, Leechridden Swamp and
        # Turbulent Crater enter tapped: 0 mana on turn 1, a tapped land
        # drop. A Swamp: 1 mana. Turn 2: the found land and Ash Barrens, 2.
        cases = {"Smoldering Marsh": ([0, 2], {1: 1, 2: 0}),
                 "Leechridden Swamp": ([0, 2], {1: 1, 2: 0}),
                 "Turbulent Crater": ([0, 2], {1: 1, 2: 0}),
                 "Swamp": ([1, 2], {1: 0, 2: 0})}
        for found, (mana, tapped) in cases.items():
            with self.subTest(found=found):
                stats = pinned_game([MIRE, "Ash Barrens"] + [FILLER] * 5, rest=[found] + [FILLER] * 12)
                self.assertEqual((first_turns(stats, "mana_by_turn", 2), stats["tapped_land_turns"]),
                                 (mana, tapped))

    def test_a_fetched_land_enters_untapped_once_its_condition_holds(self):
        # Smoldering Marsh: Swamp and Mountain on turns 1 and 2; turn 3
        # draws the Mire: two basic lands are out, the Marsh enters untapped,
        # turn 3 makes 3. Turbulent Crater: Swamp, Swamp, Mountain on turns 1
        # to 3; turn 4 draws the Mire: the Crater is the fourth land,
        # untapped, turn 4 makes 4.
        marsh = pinned_game(["Swamp", "Mountain"] + [FILLER] * 5,
                            rest=["Smoldering Marsh"] + [FILLER] * 9 + [MIRE, FILLER, FILLER])
        crater = pinned_game(["Swamp", "Swamp", "Mountain"] + [FILLER] * 4,
                             rest=["Turbulent Crater"] + [FILLER] * 8 + [MIRE, FILLER, FILLER, FILLER])
        self.assertEqual((first_turns(marsh, "mana_by_turn", 3), first_turns(crater, "mana_by_turn", 4)),
                         ([1, 2, 3], [1, 2, 3, 4]))


class LandEntryTests(unittest.TestCase):
    def test_a_land_with_no_entry_stops_the_run_before_it_is_drawn(self):
        # A made-up land, held by no table of the module, at the bottom of
        # the library under thirteen fillers: the seven and ten draws never
        # reach it. The run stops on it all the same. (Every land of the
        # deck is played through the run by the mana-table guard,
        # tests/test_mana_simulation_tables.py.)
        probe = {"type_line": "Land", "mana_cost": "", "cmc": 0.0,
                 "oracle_text": "{T}: Add {C}.", "colors": []}
        metadata = dict(METADATA, **{"Probe Land": probe})
        with self.assertRaisesRegex(ValueError, "mana_simulation_eternal_agony.*Probe Land"):
            pinned_game(["Swamp"] * 3 + [FILLER] * 4, rest=["Probe Land"] + [FILLER] * 13, metadata=metadata)

    def test_a_colourless_land_still_reads(self):
        for card in ("Ash Barrens", "Shivan Gorge"):
            with self.subTest(card=card):
                stats = seeded_run([card] * 99)
                self.assertEqual((stats["mana_by_turn"][1], stats["b_by_turn"][1], stats["r_by_turn"][1]),
                                 ([1] * GAMES, [0] * GAMES, [0] * GAMES))

    def test_bloodstained_mire_is_still_played_first_by_name(self):
        # Hand: Swamp and Bloodstained Mire; the library's one Swamp or
        # Mountain card is a Mountain. Turn 1 plays the Mire and finds the
        # Mountain: {R}, no {B}. Turn 2 adds the Swamp.
        stats = pinned_game(["Swamp", MIRE] + [FILLER] * 5, rest=["Mountain"] + [FILLER] * 12)
        self.assertEqual((stats["b_by_turn"][1], stats["r_by_turn"][1], stats["mana_by_turn"][2]),
                         ([0], [1], [2]))


if __name__ == "__main__":
    unittest.main()
