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
- Valgavoth, Harrower of Souls costs {2}{B}{R}. Sol Ring {1}: "{T}: Add
  {C}{C}."; Arcane Signet {2}: one mana of the commander's colours;
  Talisman of Indulgence {2}: "{T}: Add {C}." and "{T}: Add {B} or {R}."
  (counted as {B} or {R}). Toxic Deluge costs {2}{B} and Lightning Greaves
  {2}: spells the module never casts, read by its "a spell castable" figure.
- Rakdos Signet {2}: "{1}, {T}: Add {B}{R}." On the turn it is cast, one
  mana left after its {2} pays its {1} and becomes {B}{R}; with none left it
  adds nothing. On later turns the module keeps its stand-in, one mana of
  either colour. Bloodchief Ascension costs {B}: never cast, read by "a spell
  castable".

The module counts {B}, {R}, {C} and flexible ({B} or {R}) mana; the colour
figures are black plus flexible and red plus flexible. Under the
spendable-mana reading (owner-approved plan, decisions 2 and 3, 2026-11-30)
the pool is looked at after the land drop and after each card paid for; the
turn's total and each colour are the highest over those points, and
Valgavoth and "a spell castable" count when payable at one of them. Crypt
Ghast's extra {B} counts from the turn after it is cast: the lands that pay
for it are spent, and the module does not credit a Swamp left untapped
after it (a floor). A generic cost is paid with {C} first, then {B}, then
{R}, then mana of either colour.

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
        # module breaks the tie by name), turn 5 the Marsh. Turn 4: the four
        # lands (Blood Crypt and the Crater {B} or {R}, the Swamps {B}: 4
        # mana, black 4, red 2) pay Crypt Ghast, leaving nothing. Turn 5:
        # every land is a Swamp, each adds its mana and one more {B}: Blood
        # Crypt, the Crater and the Marsh {B} or {R} plus {B}, the Swamps
        # {B}{B}: 10, black 10, red 3.
        # (B) Urborg, Command Tower, Swamp, Mountain and Crypt Ghast. Turn 1
        # Urborg, turn 2 Command Tower, turn 3 the Swamp, turn 4 the
        # Mountain; turn 4's four mana (Urborg {B}, Command Tower {B} or
        # {R}, Swamp {B}, Mountain {R}: 4, black 3, red 2) cast Crypt Ghast.
        # Turn 5 (no land): with Urborg every land is a Swamp: Urborg
        # {B}{B}, Command Tower {B} or {R} plus {B}, Swamp {B}{B}, Mountain
        # {R}{B}: 8 mana, black 7, red 2.
        a = pinned_game(["Blood Crypt", "Swamp", "Swamp", "Smoldering Marsh", "Turbulent Crater",
                         "Crypt Ghast", FILLER])
        b = pinned_game(["Urborg, Tomb of Yawgmoth", "Command Tower", "Swamp", "Mountain",
                         "Crypt Ghast", FILLER, FILLER])
        self.assertEqual(
            ((first_turns(a, "mana_by_turn", 5), a["b_by_turn"][4], a["r_by_turn"][4],
              a["b_by_turn"][5], a["r_by_turn"][5]),
             (b["mana_by_turn"][4], b["b_by_turn"][4], b["r_by_turn"][4],
              b["mana_by_turn"][5], b["b_by_turn"][5], b["r_by_turn"][5])),
            (([1, 2, 3, 4, 10], [4], [2], [10], [3]),
             ([4], [3], [2], [8], [7], [2])))


def turn_three_draws(card):
    """A library whose turn-3 draw is ``card``, every other draw a filler."""
    return [FILLER] * 9 + [card, FILLER, FILLER]


class SpendableManaTests(unittest.TestCase):
    """The turn's record is read at its points (module docstring)."""

    THREE_LANDS = ["Swamp", "Mountain", "Swamp"] + [FILLER] * 4

    def test_lands_that_pay_for_a_rock_do_not_also_cast_valgavoth_that_turn(self):
        # Swamp, Mountain, Swamp on turns 1-3; turn 3 draws Arcane Signet.
        # Turn 3: three lands (3) pay the Signet, which adds one (2):
        # Valgavoth's {2}{B}{R} is payable at neither point. Turn 4 (no
        # land): the lands and the Signet, 4, Valgavoth payable: the
        # Signet's mana counts from the following turn.
        stats = pinned_game(self.THREE_LANDS, turn_three_draws("Arcane Signet"))
        self.assertEqual((first_turns(stats, "mana_by_turn", 4), stats["commander_castable_turn"]),
                         ([1, 2, 3, 4], [4]))

    def test_sol_ring_cast_off_one_land_casts_valgavoth_that_turn(self):
        # Turn 3 draws Sol Ring. Turn 3: {B}{B}{R} (3); a Swamp pays Sol
        # Ring, which adds {C}{C}: {B}{R}{C}{C} (4) pay Valgavoth that turn.
        # Turn 4: the lands and Sol Ring, 5.
        stats = pinned_game(self.THREE_LANDS, turn_three_draws("Sol Ring"))
        self.assertEqual((first_turns(stats, "mana_by_turn", 4), stats["commander_castable_turn"]),
                         ([1, 2, 4, 5], [3]))

    def test_each_colour_is_read_at_its_own_highest_point(self):
        # The kept seven: Swamp, Swamp, Talisman of Indulgence and four
        # fillers. Turn 2: two Swamps ({B}{B}: 2 black, no red) pay the
        # Talisman, which adds {B} or {R} (1 black, 1 red): 2 mana, 2 black,
        # 1 red, at different points. Turn 3: two Swamps and the Talisman:
        # 3, 3 black, 1 red.
        stats = pinned_game(["Swamp", "Swamp", "Talisman of Indulgence"] + [FILLER] * 4)
        self.assertEqual(
            (first_turns(stats, "mana_by_turn", 3), first_turns(stats, "b_by_turn", 3),
             first_turns(stats, "r_by_turn", 3)),
            ([1, 2, 3], [1, 2, 3], [0, 1, 1]))

    def test_black_is_read_at_its_highest_point_when_a_rock_raises_it(self):
        # The kept seven: Ash Barrens ({C}), Sol Ring, Arcane Signet and four
        # fillers. Turn 1: the Barrens (1, no black) pays Sol Ring ({C}{C},
        # 2); Sol Ring's mana pays the Signet, which adds {B} or {R} (1,
        # black 1). The record: 2 mana, black 1 (from the last point).
        stats = pinned_game(["Ash Barrens", "Sol Ring", "Arcane Signet"] + [FILLER] * 4)
        self.assertEqual((stats["mana_by_turn"][1], stats["b_by_turn"][1]), ([2], [1]))

    def test_crypt_ghast_adds_no_black_the_turn_it_is_cast(self):
        # Six Swamps and Sol Ring in the seven, a seventh Swamp drawn on turn
        # 2, Crypt Ghast ({3}{B}) drawn on turn 7. Turn 1: a Swamp pays Sol
        # Ring. Turn 7: seven Swamps and Sol Ring (9, black 7). The Ghast is
        # paid with {C}{C} and two Swamps; five Swamps are left (5, black 5):
        # the lands that pay for it are spent, and the module gives the five
        # left no extra {B} that turn (a floor: had it, 10). Turn 8 (no
        # land): seven Swamps with the Ghast's extra {B} and Sol Ring, 16,
        # black 14.
        stats = pinned_game(["Swamp"] * 6 + ["Sol Ring"],
                            [FILLER] * 6 + ["Crypt Ghast"] + [FILLER] * 4 + ["Swamp", FILLER])
        self.assertEqual(([stats["mana_by_turn"][t][0] for t in (7, 8)], [stats["b_by_turn"][t][0] for t in (7, 8)]),
                         ([9, 16], [7, 14]))

    def test_a_spell_counts_as_castable_only_when_payable_at_one_point(self):
        # (A) The kept seven: Swamp, Mountain, Arcane Signet, Toxic Deluge
        # ({2}{B}) and three fillers. Turn 2: Swamp and Mountain (2) pay the
        # Signet (1): Toxic Deluge is payable at neither point. Turn 3 (no
        # land): the lands and the Signet, 3 with black: it is. (B) The kept
        # seven: Swamp, Sol Ring, Lightning Greaves ({2}) and four fillers.
        # Turn 1: the Swamp (1) cannot pay the Greaves; it pays Sol Ring,
        # whose {C}{C} can.
        signet = pinned_game(["Swamp", "Mountain", "Arcane Signet", "Toxic Deluge"] + [FILLER] * 3)
        sol_ring = pinned_game(["Swamp", "Sol Ring", "Lightning Greaves"] + [FILLER] * 4)
        self.assertEqual(([signet["castable_spell_by_turn"][t] for t in (1, 2, 3)],
                          sol_ring["castable_spell_by_turn"][1]),
                         ([0, 0, 1], 1))

    def test_rakdos_signet_adds_nothing_the_turn_no_mana_is_left_to_pay_its_one(self):
        # The kept seven: Mountain, Mountain, Rakdos Signet, Bloodchief
        # Ascension and three fillers. Turn 2: two Mountains ({R}{R}, 2) pay
        # the Signet; nothing is left for its {1}: no black that turn, and
        # the Ascension is payable at no point. Turn 3 (no land): the
        # Mountains and the Signet (stand-in): 3, 1 black, the Ascension
        # payable.
        stats = pinned_game(["Mountain", "Mountain", "Rakdos Signet", "Bloodchief Ascension"] + [FILLER] * 3)
        self.assertEqual((first_turns(stats, "mana_by_turn", 3), first_turns(stats, "b_by_turn", 3),
                          [stats["castable_spell_by_turn"][t] for t in (1, 2, 3)]),
                         ([1, 2, 3], [0, 0, 1], [0, 0, 1]))

    def test_rakdos_signet_turns_a_spare_mana_into_black_and_red_the_turn_it_is_cast(self):
        # The kept seven: three Mountains, Bloodchief Ascension and three
        # fillers; turn 3 draws Rakdos Signet. Turn 3: three Mountains
        # ({R}{R}{R}, 3, no black) pay the Signet's {2}; the {R} left pays its
        # {1}: {B}{R} (2, 1 black), and the Ascension is payable at that
        # point.
        stats = pinned_game(["Mountain"] * 3 + ["Bloodchief Ascension"] + [FILLER] * 3,
                            turn_three_draws("Rakdos Signet"))
        self.assertEqual((stats["mana_by_turn"][3], stats["b_by_turn"][3], stats["castable_spell_by_turn"][3]),
                         ([3], [1], 1))

    def test_rakdos_signet_turns_a_colourless_mana_left_into_black_and_red(self):
        # Ash Barrens ("{T}: Add {C}.") and Sol Ring ({1}; "{T}: Add {C}{C}.")
        # in the kept seven; turn 2 draws Rakdos Signet ({2}; "{1}, {T}: Add
        # {B}{R}.") and no land. Turn 1: the Barrens pays Sol Ring. Turn 2:
        # {C}{C}{C} (3, no black) pay the Signet's {2}; the {C} left pays its
        # {1}: {B}{R} (2, 1 black, 1 red). Turn 2: 3, 1 black, 1 red.
        stats = pinned_game(["Ash Barrens", "Sol Ring"] + [FILLER] * 5,
                            [FILLER] * 10 + ["Rakdos Signet", FILLER])
        self.assertEqual((stats["mana_by_turn"][2], stats["b_by_turn"][2], stats["r_by_turn"][2]),
                         ([3], [1], [1]))

    def test_rakdos_signet_with_black_and_red_left_keeps_either_colour(self):
        # Swamp, Mountain and Sol Ring in the kept seven; turn 2 draws Rakdos
        # Signet. Turn 1: a land pays Sol Ring. Turn 2: both lands and Sol
        # Ring ({B}{R}{C}{C}, 4) before the Signet; its {2} takes {C}{C},
        # leaving {B}{R}; either pays its {1} for {B}{R}: {B}{B}{R} or
        # {B}{R}{R} (3), so 2 black or 2 red at that point. Turn 2: 4, 2
        # black, 2 red.
        stats = pinned_game(["Swamp", "Mountain", "Sol Ring"] + [FILLER] * 4,
                            [FILLER] * 10 + ["Rakdos Signet", FILLER])
        self.assertEqual((stats["mana_by_turn"][2], stats["b_by_turn"][2], stats["r_by_turn"][2]),
                         ([4], [2], [2]))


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
