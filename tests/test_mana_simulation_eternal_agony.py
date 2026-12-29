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

A mana is {B}, {R}, {C} or either of {B} and {R}; the last counts in both
colour figures. Under the spendable-mana reading (owner-approved plan, decisions 2 and 3, 2026-11-30)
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

import dataclasses
import importlib
import json
import random
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch

sim = importlib.import_module("scripts.mana_simulation_eternal_agony")
ROOT = Path(__file__).resolve().parent.parent
METADATA = json.loads((ROOT / "data" / "card-metadata.json").read_text())
# An enchantment the deck runs, {5}{B}: never a land drop or a mana card here.
FILLER = "Wound Reflection"
PATHWAY = "Blightstep Pathway // Searstep Pathway"
MIRE = "Bloodstained Mire"
URBORG = "Urborg, Tomb of Yawgmoth"
COFFERS = "Cabal Coffers"
BLANK = "Blank Card"   # made up: never a land, a mana source or a castable spell; mana value 0
METADATA[BLANK] = {"type_line": "Sorcery"}
CRYPT, CLIFFS, SUMMIT = "Blood Crypt", "Blackcleave Cliffs", "Dragonskull Summit"
RIDGE, MARSH, CRATER = "Haunted Ridge", "Smoldering Marsh", "Turbulent Crater"
PEAK, CASTLE, LEECHRIDDEN = "Tainted Peak", "Castle Locthwain", "Leechridden Swamp"
ASH, GORGE = "Ash Barrens", "Shivan Gorge"
SOL_RING, SIGNET, RAKDOS_SIGNET = "Sol Ring", "Arcane Signet", "Rakdos Signet"
TALISMAN, GHAST = "Talisman of Indulgence", "Crypt Ghast"
CAIRNS, TOWER = "Graven Cairns", "Phyrexian Tower"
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
        # Urborg, turn 2 Command Tower, turn 3 the Mountain (beside Urborg it
        # makes {B} or {R}), turn 4 the Swamp; turn 4's four mana (Urborg {B},
        # Command Tower and Mountain {B} or {R}, Swamp {B}: 4, black 4, red 2)
        # cast Crypt Ghast. Turn 5 (no land): with Urborg every land is a
        # Swamp: Urborg and the Swamp {B}{B}, Command Tower and the Mountain
        # {B} or {R} plus {B}: 8 mana, black 8, red 2.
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
             ([4], [4], [2], [8], [8], [2])))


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
        # Five Swamps and Sol Ring in the seven, two more Swamps drawn on turns
        # 1 and 2, Crypt Ghast ({3}{B}) drawn on turn 7. Turn 1: a Swamp pays Sol
        # Ring. Turn 7: seven Swamps and Sol Ring (9, black 7). The Ghast is
        # paid with {C}{C} and two Swamps; five Swamps are left (5, black 5):
        # the lands that pay for it are spent, and the module gives the five
        # left no extra {B} that turn (a floor: had it, 10). Turn 8 (no
        # land): seven Swamps with the Ghast's extra {B} and Sol Ring, 16,
        # black 14.
        stats = pinned_game(["Swamp"] * 5 + ["Sol Ring", FILLER],
                            [FILLER] * 6 + ["Crypt Ghast"] + [FILLER] * 4 + ["Swamp", "Swamp"])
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


def drawn_game(hand, draws=()):
    """One game: ``hand`` and fillers are the opening seven, ``draws`` the
    cards drawn on turns 1, 2, ...; every later draw is a filler."""
    return pinned_game(list(hand) + [FILLER] * (7 - len(hand)),
                       [FILLER] * (12 - len(draws)) + list(reversed(draws)))


def turn(stats, t):
    """Turn ``t``'s (mana, black, red)."""
    return stats["mana_by_turn"][t][0], stats["b_by_turn"][t][0], stats["r_by_turn"][t][0]


class UrborgTests(unittest.TestCase):
    """"Each land is a Swamp in addition to its other land types.": while
    Urborg is on the battlefield each land there, itself included, can tap for
    {B} beside what it makes, and a card that asks for a Swamp sees one. Cards
    in the hand or the library keep their printed types. Urborg is played
    before every land but the Mire; ties between lands go to the later name."""

    def test_lands_that_make_no_black_pay_black_costs_beside_urborg(self):
        # Necropotence costs {B}{B}{B}; Urborg and two Mountains, one a turn:
        # the three lands pay it on turn 3. Sign in Blood costs {B}{B}; the
        # Pathway beside Urborg's {B} is played as its {R} face, and is a
        # Swamp: payable on turn 2, which also has a red.
        self.assertEqual([METADATA[c]["mana_cost"] for c in ("Necropotence", "Sign in Blood")], ["{B}{B}{B}", "{B}{B}"])
        mountains = drawn_game([URBORG, "Mountain", "Mountain", "Necropotence"])
        pathway = drawn_game([URBORG, PATHWAY, "Sign in Blood"])
        self.assertEqual(([mountains["castable_spell_by_turn"][t] for t in (1, 2, 3)], turn(mountains, 3)),
                         ([0, 0, 1], (3, 3, 2)))
        self.assertEqual(([pathway["castable_spell_by_turn"][t] for t in (1, 2)], turn(pathway, 2)),
                         ([0, 1], (2, 2, 1)))

    def test_a_land_that_makes_no_coloured_mana_makes_black_beside_urborg(self):
        # Each "{T}: Add {C}." (Graven Cairns' filter is not played). Turn 1
        # Urborg, turn 2 the land: two mana, both {B}.
        for land in ("Ash Barrens", "Graven Cairns", "Phyrexian Tower", "Shivan Gorge"):
            with self.subTest(land=land):
                self.assertEqual(turn(drawn_game([URBORG, land]), 2), (2, 2, 0))

    def test_cabal_coffers_taps_as_a_swamp_when_its_own_ability_makes_less(self):
        # "{2}, {T}: Add {B} for each Swamp you control.", read as that many
        # {B} less the {2}. Urborg on turn 1, the Coffers on turn 2, a Swamp
        # on turns 3 and 4. Turn 2: two Swamps, the ability nets nothing; as a
        # Swamp the Coffers makes {B}: 2. Turn 3: three Swamps, one either
        # way: 3. Turn 4: four Swamps, two: 3 + 2.
        stats = drawn_game([URBORG], [FILLER, COFFERS, "Swamp", "Swamp"])
        self.assertEqual([turn(stats, t) for t in (1, 2, 3, 4)], [(1, 1, 0), (2, 2, 0), (3, 3, 0), (5, 5, 0)])

    def test_each_card_that_asks_for_a_swamp_sees_urborg(self):
        # Urborg is the only land out when the other enters on turn 2.
        # Dragonskull Summit ("enters tapped unless you control a Swamp or a
        # Mountain") and Castle Locthwain ("a Swamp"): untapped. Tainted Peak
        # ("Add {B} or {R}. Activate only if you control a Swamp"): a red too.
        for land, want in (("Dragonskull Summit", (2, 2, 1)), ("Castle Locthwain", (2, 2, 0)),
                           ("Tainted Peak", (2, 2, 1))):
            with self.subTest(land=land):
                stats = drawn_game([URBORG], [FILLER, land])
                self.assertEqual((turn(stats, 2), stats["tapped_land_turns"][2]), (want, 0))

    def test_urborg_makes_no_land_basic(self):
        # Smoldering Marsh ("enters tapped unless you control two or more
        # basic lands") after Urborg and Ash Barrens: Swamps, neither basic:
        # tapped on turn 3. Turn 4: Urborg {B}, the Barrens {B}, the Marsh {B}
        # or {R}.
        stats = drawn_game([URBORG], [FILLER, "Ash Barrens", "Smoldering Marsh"])
        self.assertEqual((turn(stats, 3), turn(stats, 4)), ((2, 2, 0), (3, 3, 1)))

    def test_no_land_is_a_swamp_before_urborg_is_out(self):
        # Mountain, then Ash Barrens, no black; Urborg drawn on turn 3 makes
        # both, already out, Swamps that same turn.
        drawn = drawn_game(["Mountain", "Ash Barrens"], [FILLER, FILLER, URBORG])
        self.assertEqual([turn(drawn, t) for t in (1, 2, 3)], [(1, 0, 1), (2, 0, 1), (3, 3, 1)])
        # Urborg in the hand on turn 1, when the Mire is played first and
        # finds the Mountain: no black. Turn 2 plays Urborg.
        held = pinned_game([MIRE, URBORG] + [FILLER] * 5, ["Mountain"] + [FILLER] * 12)
        self.assertEqual([turn(held, t) for t in (1, 2)], [(1, 0, 1), (2, 2, 1)])

    def test_urborg_makes_no_library_card_a_swamp(self):
        # The Mire searches for "a Swamp or Mountain card". Urborg in the
        # library has no land type: nothing is found on turn 1. With Urborg
        # out on turn 1, the Mire drawn on turn 2 does not find Ash Barrens:
        # Urborg's mana alone. With a Mountain there it finds that, a Swamp
        # once on the battlefield.
        def mire_on_turn_two(library):
            return pinned_game([URBORG] + [FILLER] * 6, library + [FILLER] * 10 + [MIRE, FILLER])
        self.assertEqual(turn(pinned_game([MIRE] + [FILLER] * 6, [URBORG] + [FILLER] * 12), 1), (0, 0, 0))
        self.assertEqual(turn(mire_on_turn_two(["Ash Barrens"]), 2), (1, 1, 0))
        self.assertEqual(turn(mire_on_turn_two(["Ash Barrens", "Mountain"]), 2), (2, 2, 1))

    def test_the_land_drop_and_the_fetch_count_the_black_urborg_gives(self):
        # Turn 2 beside Urborg: the Mountain makes {B} or {R}, the Swamp {B}:
        # the Mountain is played.
        self.assertEqual(turn(drawn_game([URBORG, "Swamp", "Mountain"]), 2), (2, 2, 1))
        # Urborg and two Mountains: all three make black, two make red. Turn
        # 4's Mire takes the scarcer red, the Mountain: three reds, not two.
        fetch = pinned_game([URBORG, "Mountain", "Mountain"] + [FILLER] * 4,
                            ["Swamp", "Mountain"] + [FILLER] * 8 + [MIRE] + [FILLER] * 3)
        self.assertEqual(turn(fetch, 4), (4, 4, 3))

    def test_a_land_that_gains_only_black_keeps_its_place_in_the_land_drop(self):
        # Beside Urborg a land that makes {C} makes {B}, no more than a Swamp,
        # and is not basic.
        # Urborg, Ash Barrens, two Swamps and Smoldering Marsh ("enters tapped
        # unless you control two or more basic lands"): the Swamps on turns 2
        # and 3, the Marsh untapped on turn 4, the first red; the Barrens on
        # turn 5.
        marsh = drawn_game([URBORG, "Ash Barrens", "Swamp", "Swamp", "Smoldering Marsh"])
        self.assertEqual([turn(marsh, t) for t in range(1, 6)],
                         [(1, 1, 0), (2, 2, 0), (3, 3, 0), (4, 4, 1), (5, 5, 1)])

    def test_a_mountain_is_played_before_a_land_that_makes_one_colour_beside_urborg(self):
        # Urborg, a land that makes {C}, a Mountain and Rakdos Charm
        # ({B}{R}): the Mountain, {B} or {R}, on turn 2 pays the Charm with
        # Urborg.
        self.assertEqual(METADATA["Rakdos Charm"]["mana_cost"], "{B}{R}")
        for land in ("Phyrexian Tower", "Shivan Gorge"):
            with self.subTest(land=land):
                charm = drawn_game([URBORG, land, "Mountain", "Rakdos Charm"])
                self.assertEqual((turn(charm, 2), charm["castable_spell_by_turn"][2]), ((2, 2, 1), 1))

    def test_the_pathway_keeps_the_goldfish_s_rule_beside_urborg(self):
        # Urborg and a Mountain are out, both colours: a tie, the front face,
        # {B} (a floor: the back, a Swamp too, would make {B} or {R}).
        self.assertEqual(turn(drawn_game([URBORG, "Mountain"], [FILLER, FILLER, PATHWAY]), 3), (3, 3, 1))

    def test_the_colours_of_each_turn_with_urborg_out(self):
        # Turn 1 Urborg: {B}. Turn 2 Shivan Gorge: {B}. Turn 3 the Mountain:
        # {B} or {R}. Turn 4 (no land) draws Talisman of Indulgence ({2}; {B}
        # or {R}): before it (3, 3, 1); its {2} takes the two {B} (generic
        # takes mana of one colour first), leaving the Mountain and the
        # Talisman, (2, 2, 2). The turn, each at its highest: (3, 3, 2).
        # Turn 5: the four, (4, 4, 2).
        stats = drawn_game([URBORG], [FILLER, "Shivan Gorge", "Mountain", "Talisman of Indulgence"])
        self.assertEqual([turn(stats, t) for t in range(1, 6)],
                         [(1, 1, 0), (2, 2, 0), (3, 3, 1), (3, 3, 2), (4, 4, 2)])

    def test_crypt_ghast_adds_one_black_to_the_black_a_land_makes_beside_urborg(self):
        # Urborg, Ash Barrens and two Swamps pay Crypt Ghast ({3}{B}) on turn
        # 4. Turn 5 (no land): each land {B} and one more {B}.
        stats = drawn_game([URBORG, "Ash Barrens", "Swamp", "Swamp", "Crypt Ghast"])
        self.assertEqual((turn(stats, 4), turn(stats, 5)), ((4, 4, 0), (8, 8, 0)))

    def test_crypt_ghast_counts_coffers_and_cairns_as_swamps_beside_urborg(self):
        # "Whenever you tap a Swamp for mana, add an additional {B}.": one for
        # each tap, whatever the land made.
        # (A) Urborg and three Swamps pay the Ghast ({3}{B}) on turn 4. Turn 5,
        # Cabal Coffers: the four other lands, {B}{B} each: 8; the Coffers'
        # five Swamps less 2, and one more: 4. 12.
        # (B) The Coffers tapped as a Swamp. Turn 1: Urborg pays Sol Ring,
        # whose {C}{C} pays Arcane Signet. Turn 2, the Coffers: {B}{B}{C}{C}
        # and the Signet, 5, pay the Ghast. Turn 3 (no land): Urborg {B}{B},
        # the Coffers {B}{B}, {C}{C} and the Signet's {B} or {R}: 7.
        # (C) Urborg, Graven Cairns and two Swamps pay the Ghast on turn 4.
        # Turn 5 (no land): four lands, {B}{B} each.
        cases = {"A": ([COFFERS, "Swamp", "Swamp", "Swamp"], 4, (4, 4, 0), (12, 12, 0)),
                 "B": ([COFFERS, "Sol Ring", "Arcane Signet"], 2, (5, 3, 1), (7, 5, 1)),
                 "C": (["Graven Cairns", "Swamp", "Swamp"], 4, (4, 4, 0), (8, 8, 0))}
        for case, (cards, cast, before, after) in cases.items():
            with self.subTest(case=case):
                stats = drawn_game([URBORG, "Crypt Ghast"] + cards)
                self.assertEqual((turn(stats, cast), turn(stats, cast + 1)), (before, after))

    def test_coffers_and_cairns_are_no_swamps_for_crypt_ghast_without_urborg(self):
        # Three Swamps and Graven Cairns pay the Ghast on turn 4. Turn 5, the
        # Coffers: the Swamps {B}{B} each, the Coffers' three Swamps less 2,
        # Cairns {C}: 8, 7 of it black.
        stats = drawn_game(["Swamp", "Swamp", "Swamp", "Graven Cairns", "Crypt Ghast"], [FILLER] * 4 + [COFFERS])
        self.assertEqual((turn(stats, 4), turn(stats, 5)), ((4, 3, 0), (8, 7, 0)))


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


def played(hand, draws=(), bottom=(), metadata=METADATA):
    """One game: ``hand`` and blanks are the opening seven, ``draws`` the cards
    drawn on turns 1, 2, ..., blanks after them, and ``bottom``, from the
    bottom up, where a search finds it and no draw reaches it."""
    return pinned_game(list(hand) + [BLANK] * (7 - len(hand)),
                       [*bottom, *[BLANK] * (14 - len(draws)), *reversed(draws)], metadata)


def on(stats, *turns):
    """(mana, black, red) on each of ``turns``."""
    return [turn(stats, t) for t in turns]


def castable(stats, *turns):
    return [stats["castable_spell_by_turn"][t] for t in turns]


class LandDropTests(unittest.TestCase):
    """Which of the lands in the hand is played. The module's order: the Mire,
    Urborg, an untapped land that always makes both colours, one that does on
    a condition (Tainted Peak beside a Swamp among them), a Mountain beside
    Urborg, Tainted Peak with no Swamp, any other untapped land, a land of
    both colours that would enter tapped, a tapped land of one colour. Among
    equals the later name. Each game holds two lands that change places if the
    order did, and reads a turn that shows which came first."""

    def games(self, cases):
        for name, (hand, draws, turns, want) in cases.items():
            with self.subTest(name):
                self.assertEqual(on(played(hand, draws), *turns), want)

    def test_urborg_goes_before_a_land_of_both_colours(self):
        # T1 Urborg: {B}. T2 the other.
        for land in (CRYPT, "Sulfurous Springs"):
            with self.subTest(land=land):
                self.assertEqual(on(played([URBORG, land]), 1, 2), [(1, 1, 0), (2, 2, 1)])

    def test_the_mire_goes_before_urborg(self):
        # T1: the Mire finds the Mountain, {R}. T2: Urborg, and the Mountain
        # makes {B} or {R}.
        self.assertEqual(on(played([MIRE, URBORG], bottom=["Mountain"]), 1, 2), [(1, 0, 1), (2, 2, 1)])

    def test_a_land_that_always_makes_both_colours_goes_before_turbulent_crater(self):
        # Tainted Peak, then the Mountains (the Crater would enter tapped). T4:
        # with three lands out the Crater would be untapped too. It is a Swamp,
        # beside which the Peak would make {B} or {R}: (4, 2, 4). The other
        # land is none: {C}{R}{R} and its {B} or {R}; the Pathway, with red
        # there and no black, its front {B}. The Crater has the later name, so
        # at one place it would go first.
        for land, want in (("Command Tower", (4, 1, 3)), ("Exotic Orchard", (4, 1, 3)), ("Luxury Suite", (4, 1, 3)),
                           ("Mount Doom", (4, 1, 3)), ("Sulfurous Springs", (4, 1, 3)), (PATHWAY, (4, 1, 2))):
            with self.subTest(land=land):
                game = played([PEAK, "Mountain", "Mountain", CRATER], [BLANK, BLANK, BLANK, land])
                self.assertEqual(on(game, 3, 4), [(3, 0, 2), want])

    def test_a_land_that_always_makes_both_colours_goes_before_one_on_a_condition(self):
        self.games({
            # T1 the Peak, T2 the Mountain. T3: Haunted Ridge (two lands out)
            # and Dragonskull Summit (a Mountain) would be untapped; Blood
            # Crypt goes, a Swamp, and the Peak makes {B} or {R}: B 2, R 3;
            # after the other land the Peak would still make {C}: (3, 1, 2).
            "Blood Crypt, Haunted Ridge": ([PEAK, "Mountain", RIDGE], [BLANK, BLANK, CRYPT], [3], [(3, 2, 3)]),
            "Blood Crypt, Dragonskull Summit": ([PEAK, "Mountain", SUMMIT], [BLANK, BLANK, CRYPT], [3], [(3, 2, 3)]),
            # T4: two basics out, Smoldering Marsh, a Swamp, would be untapped
            # and give the Peak its colours: (4, 2, 4).
            "Command Tower, Smoldering Marsh": (
                [PEAK, "Mountain", "Mountain", MARSH], [BLANK, BLANK, BLANK, "Command Tower"], [4], [(4, 1, 3)]),
            # T2: the Pathway beside Urborg's black, its red face, a Swamp too:
            # {B} or {R}. T3 the Peak. The Peak first, the Pathway would find
            # both colours there and be its front {B}: (3, 3, 1).
            "the Pathway, Tainted Peak beside a Swamp": ([URBORG, PEAK, PATHWAY], [], [2, 3], [(2, 2, 1), (3, 3, 2)]),
        })

    def test_blackcleave_cliffs_goes_before_a_mountain_beside_urborg(self):
        # T1 Urborg, T2 the Cliffs, untapped, then the Mountains: T5, every
        # land but Urborg {B} or {R}. After the Mountains the Cliffs would
        # enter tapped on T5: (4, 4, 3).
        self.assertEqual(on(played([URBORG, CLIFFS] + ["Mountain"] * 3), 5), [(5, 5, 4)])

    def test_an_untapped_land_of_both_colours_goes_before_tainted_peak_with_no_swamp(self):
        # The land beside a {C} of the Peak would leave that turn no black.
        self.games({
            "Cliffs": ([CLIFFS, PEAK], [], [1], [(1, 1, 1)]),
            "Summit": (["Mountain", SUMMIT], [BLANK, PEAK], [2], [(2, 1, 2)]),
            "Ridge": (["Mountain"] * 2 + [RIDGE], [BLANK, BLANK, PEAK], [3], [(3, 1, 3)]),
            "Marsh": (["Mountain"] * 2 + [MARSH], [BLANK, BLANK, PEAK], [3], [(3, 1, 3)]),
            "Crater": (["Mountain"] * 3 + [CRATER], [BLANK] * 3 + [PEAK], [4], [(4, 1, 4)]),
        })

    def test_tainted_peak_goes_before_a_land_of_one_colour(self):
        # T1: the Peak's {C}.
        self.games({"Swamp": ([PEAK, "Swamp"], [], [1], [(1, 0, 0)]),
                    "Mountain": ([PEAK, "Mountain"], [], [1], [(1, 0, 0)])})

    def test_a_land_that_gains_only_black_beside_urborg_goes_after_a_swamp(self):
        # Urborg, the Swamps on T2 and T3, the Marsh untapped on T4 (two basic
        # lands); the other land on T5: {B}, or for Cabal Coffers the five
        # Swamps less two. Played before a Swamp, it would leave one basic land
        # out on T4: the second Swamp, not the Marsh: (4, 4, 0).
        for land, last in (("Graven Cairns", (5, 5, 1)), ("Phyrexian Tower", (5, 5, 1)), (GORGE, (5, 5, 1)),
                           (COFFERS, (7, 7, 1)), (CASTLE, (5, 5, 1))):
            with self.subTest(land=land):
                self.assertEqual(on(played([URBORG, land, "Swamp", "Swamp", MARSH]), 4, 5), [(4, 4, 1), last])

    def test_an_untapped_land_goes_before_one_that_would_enter_tapped(self):
        # T1: Ash Barrens' {C}, the first name of all, before each land that
        # nothing yet out lets in untapped.
        for land in (SUMMIT, RIDGE, MARSH, CRATER, CASTLE, LEECHRIDDEN):
            with self.subTest(land=land):
                self.assertEqual(on(played([land, ASH]), 1), [(1, 0, 0)])
        # The Cliffs, tapped with three lands out, after the Barrens on T4.
        cliffs = played(["Swamp"] * 3 + [ASH], [BLANK] * 3 + [CLIFFS])
        self.assertEqual(on(cliffs, 4, 5, 6), [(4, 3, 0), (4, 3, 0), (5, 4, 1)])

    def test_a_tapped_land_of_both_colours_goes_before_one_of_black(self):
        # Both enter tapped, T1 and T2. T2 shows the first: {B} or {R}.
        for land in (SUMMIT, RIDGE):
            with self.subTest(land=land):
                self.assertEqual(on(played([land, LEECHRIDDEN]), 1, 2), [(0, 0, 0), (1, 1, 1)])

    def test_among_equals_the_later_name_goes_first(self):
        self.games({
            # Untapped, of one colour or none: Swamp, Shivan Gorge, Phyrexian
            # Tower, Mountain, Graven Cairns, Castle Locthwain, Cabal Coffers,
            # Ash Barrens.
            "Swamp, Shivan Gorge": (["Swamp", GORGE], [], [1], [(1, 1, 0)]),
            "Shivan Gorge, Mountain": ([GORGE, "Mountain"], [], [1], [(1, 0, 0)]),
            "Phyrexian Tower, Mountain": (["Phyrexian Tower", "Mountain"], [], [1], [(1, 0, 0)]),
            "Mountain, Graven Cairns": (["Mountain", "Graven Cairns"], [], [1], [(1, 0, 1)]),
            "Graven Cairns, Castle Locthwain": (["Swamp", "Graven Cairns", CASTLE], [], [2], [(2, 1, 0)]),
            # With one Swamp out the Coffers net nothing.
            "Castle Locthwain, Cabal Coffers": (["Swamp", CASTLE, COFFERS], [], [2], [(2, 2, 0)]),
            "Cabal Coffers, Ash Barrens": ([COFFERS, ASH], [], [1], [(0, 0, 0)]),
            # Cabal Coffers with three Swamps out would net {B}, and no more
            # than the Mountain's one mana: the Mountain on T4.
            "Mountain, Cabal Coffers that nets": (["Swamp"] * 3 + ["Mountain", COFFERS], [], [4, 5],
                                                  [(4, 3, 1), (5, 4, 1)]),
            # Tapped, of both colours: the Crater on T1, then Shivan Gorge and
            # Phyrexian Tower. T4: no basic land, the Marsh is tapped. The
            # Marsh first, the Crater would be untapped on T4 (three others).
            "Turbulent Crater, Smoldering Marsh": (
                [CRATER, MARSH], [BLANK, GORGE, "Phyrexian Tower"], [4, 5], [(3, 1, 1), (4, 2, 2)]),
        })


class LandsOutTests(unittest.TestCase):
    """The lands of one game in the order they came out, where no figure of the
    record tells which of two lands of the same mana came first. The order is
    LandDropTests'."""

    def lands_out(self, hand, draws):
        """The lands out after a turn for each of ``hand`` and ``draws``."""
        order = [BLANK] * (14 - len(draws)) + list(reversed(draws)) + list(hand)
        self.assertEqual(len(hand), 7)
        with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
            game = sim.commander_mulligan(list(order), METADATA, {
                card for card in order if "Land" in METADATA.get(card, {}).get("type_line", "")})
        for number in range(1, len(hand) + len(draws) + 1):
            game.play_turn(number)
        return game.lands

    def test_the_lands_that_always_make_both_colours_by_the_later_name(self):
        self.assertEqual(self.lands_out(
            ["Luxury Suite", "Mount Doom", "Sulfurous Springs", "Command Tower", "Exotic Orchard", BLANK, BLANK],
            [PATHWAY, CRYPT]),
            ["Sulfurous Springs", "Mount Doom", "Luxury Suite", "Exotic Orchard", "Command Tower", CRYPT, PATHWAY])

    def test_the_lands_of_both_colours_on_a_condition(self):
        # T4, three lands out, none a Swamp or a Mountain: the Crater and the
        # Ridge would be untapped. T5: the Crater is a Swamp: the Peak and the
        # Summit too. T8: the Marsh (no basic land) and the Cliffs (more than
        # two others) would enter tapped: Ash Barrens first.
        self.assertEqual(self.lands_out(
            ["Exotic Orchard", "Command Tower", CRATER, "Mount Doom", PEAK, BLANK, BLANK],
            [SUMMIT, CLIFFS, RIDGE, ASH, MARSH]),
            ["Mount Doom", "Exotic Orchard", "Command Tower", CRATER, PEAK, RIDGE, SUMMIT, ASH, MARSH, CLIFFS])
        # T2, beside Blood Crypt: the Peak, the Summit and the Cliffs would all
        # be untapped. T4: the Cliffs, the last, would enter tapped: Ash Barrens
        # goes before them.
        self.assertEqual(self.lands_out([SUMMIT, CLIFFS, CRYPT, PEAK, ASH, BLANK, BLANK], [])[:5],
                         [CRYPT, PEAK, SUMMIT, ASH, CLIFFS])

    def test_the_lands_of_one_colour_or_none(self):
        # The Castle would be untapped from T2 on, beside the Swamp.
        self.assertEqual(self.lands_out(
            [CASTLE, TOWER, GORGE, COFFERS, CAIRNS, BLANK, BLANK], ["Swamp", "Mountain", ASH, LEECHRIDDEN]),
            ["Swamp", GORGE, TOWER, "Mountain", CAIRNS, CASTLE, COFFERS, ASH, LEECHRIDDEN])

    def test_the_same_lands_beside_urborg(self):
        # The Mountain makes both colours there, and goes first.
        self.assertEqual(self.lands_out(
            [CASTLE, TOWER, "Mountain", GORGE, CAIRNS, BLANK, BLANK], [URBORG, "Swamp", COFFERS, ASH, LEECHRIDDEN]),
            [URBORG, "Mountain", "Swamp", GORGE, TOWER, CAIRNS, CASTLE, COFFERS, ASH, LEECHRIDDEN])


class LandTests(unittest.TestCase):
    """What each land makes and how it enters, alone and beside others."""

    def test_what_each_land_that_enters_untapped_makes_alone(self):
        makes = {"Swamp": (1, 1, 0), "Mountain": (1, 0, 1), URBORG: (1, 1, 0),
                 CRYPT: (1, 1, 1), "Command Tower": (1, 1, 1), "Exotic Orchard": (1, 1, 1),
                 "Luxury Suite": (1, 1, 1), "Mount Doom": (1, 1, 1), "Sulfurous Springs": (1, 1, 1),
                 CLIFFS: (1, 1, 1), PATHWAY: (1, 1, 0),
                 ASH: (1, 0, 0), "Graven Cairns": (1, 0, 0), "Phyrexian Tower": (1, 0, 0), GORGE: (1, 0, 0)}
        for land, want in makes.items():
            with self.subTest(land=land):
                stats = played([land])
                self.assertEqual((turn(stats, 1), stats["tapped_land_turns"]), (want, {1: 0, 2: 0}))

    def test_a_land_with_a_condition_enters_untapped_once_it_holds(self):
        # Seven blanks, then a land drawn and played a turn, the one named
        # last: the turn it enters, and the next.
        swamp, mountain = "Swamp", "Mountain"
        cases = {
            # "unless you control two or fewer other lands"
            "Cliffs, two others": ([swamp, swamp, CLIFFS], [(3, 3, 1), (3, 3, 1)]),
            "Cliffs, three others": ([swamp, swamp, swamp, CLIFFS], [(3, 3, 0), (4, 4, 1)]),
            # "unless you control a Swamp or a Mountain": the land type
            "Summit, a Mountain": ([mountain, SUMMIT], [(2, 1, 2), (2, 1, 2)]),
            "Summit, a Swamp": ([swamp, SUMMIT], [(2, 2, 1), (2, 2, 1)]),
            "Summit, a Swamp not basic": ([LEECHRIDDEN, SUMMIT], [(2, 2, 1), (2, 2, 1)]),
            "Summit, neither": ([GORGE, SUMMIT], [(1, 0, 0), (2, 1, 1)]),
            # "unless you control two or more other lands"
            "Ridge, two others": ([swamp, swamp, RIDGE], [(3, 3, 1), (3, 3, 1)]),
            "Ridge, one other": ([swamp, RIDGE], [(1, 1, 0), (2, 2, 1)]),
            # "unless you control two or more basic lands"
            "Marsh, two basics": ([swamp, mountain, MARSH], [(3, 2, 2), (3, 2, 2)]),
            "Marsh, one basic of two": ([swamp, LEECHRIDDEN, MARSH], [(2, 2, 0), (3, 3, 1)]),
            # "unless your opponents control eight or more lands": read as the
            # fourth land or later, not the fourth turn
            "Crater, three others": ([swamp, swamp, swamp, CRATER], [(4, 4, 1), (4, 4, 1)]),
            "Crater, two others": ([swamp, swamp, CRATER], [(2, 2, 0), (3, 3, 1)]),
            "Crater, two others on turn four": ([swamp, swamp, BLANK, CRATER], [(2, 2, 0), (3, 3, 1)]),
            # "unless you control a Swamp"
            "Castle, a Swamp": ([swamp, CASTLE], [(2, 2, 0), (2, 2, 0)]),
            "Castle, a Swamp not basic": ([CRYPT, CASTLE], [(2, 2, 1), (2, 2, 1)]),
            "Castle, a Mountain": ([mountain, CASTLE], [(1, 0, 1), (2, 1, 1)]),
            # "This land enters tapped."
            "Leechridden Swamp, always": ([swamp, swamp, LEECHRIDDEN], [(2, 2, 0), (3, 3, 0)]),
        }
        for name, (draws, want) in cases.items():
            with self.subTest(name):
                stats = played([], draws)
                self.assertEqual(on(stats, len(draws), len(draws) + 1), want)

    def test_tainted_peak_makes_its_colours_beside_a_swamp_alone(self):
        # "{T}: Add {C}. {T}: Add {B} or {R}. Activate only if you control a
        # Swamp." A Mountain is none; a tapped Leechridden Swamp is one, though
        # it makes nothing that turn; Castle Locthwain makes {B} and is none.
        self.assertEqual(on(played([PEAK, "Mountain"]), 1, 2), [(1, 0, 0), (2, 0, 1)])
        self.assertEqual(on(played([PEAK, LEECHRIDDEN]), 1, 2), [(1, 0, 0), (1, 1, 1)])
        self.assertEqual(on(played([CRYPT, PEAK]), 2), [(2, 2, 2)])
        self.assertEqual(on(played([PEAK, CASTLE]), 2, 3), [(1, 0, 0), (2, 1, 0)])


class PathwayFaceTests(unittest.TestCase):
    """"{T}: Add {B}." or, on its back, "{T}: Add {R}.": the face whose colour
    the lands out lack, the front when they lack both or neither."""

    def test_the_face_is_the_colour_the_lands_out_lack(self):
        self.assertEqual(on(played([PATHWAY, ASH]), 1), [(1, 1, 0)])                        # both lacking
        self.assertEqual(on(played(["Swamp", ASH], [BLANK, PATHWAY]), 2), [(2, 1, 1)])          # red lacking
        self.assertEqual(on(played(["Mountain", ASH], [BLANK, PATHWAY]), 2), [(2, 1, 1)])       # black lacking
        both = played(["Swamp", "Mountain"], [BLANK, BLANK, PATHWAY])
        self.assertEqual(on(both, 3), [(3, 2, 1)])

    def test_the_mana_of_a_rock_is_not_a_land_s(self):
        # T1, T2: Swamps, which pay Arcane Signet. T3: the lands lack red,
        # though the Signet makes it: the back. {B}{B}{R} and {B} or {R}.
        stats = played(["Swamp", "Swamp", SIGNET], [BLANK, BLANK, PATHWAY])
        self.assertEqual(on(stats, 3), [(4, 3, 2)])

    def test_tainted_peak_lends_no_colour_while_it_makes_none(self):
        # T1 the Peak, T2 Castle Locthwain, tapped: black, and no Swamp. T3:
        # the lands lack red: the back. Were the Peak read as of both colours,
        # the front: (3, 2, 0).
        self.assertEqual(on(played([PEAK, CASTLE], [BLANK, BLANK, PATHWAY]), 3), [(3, 1, 1)])

    def test_in_the_hand_it_is_a_land_of_both_colours(self):
        # T3: the Pathway before Haunted Ridge, untapped with two lands out.
        # Both colours there: its front, {B}. T4 the Ridge.
        stats = played(["Swamp", "Mountain", RIDGE], [BLANK, BLANK, PATHWAY])
        self.assertEqual(on(stats, 3, 4), [(3, 2, 1), (4, 3, 2)])


class CabalCoffersTests(unittest.TestCase):
    """"{2}, {T}: Add {B} for each Swamp you control.", read as that many {B}
    less two, and never less than none."""

    def test_it_makes_black_for_each_swamp_out_less_two(self):
        # Swamps on the first turns (the later name), the Coffers after them.
        for swamps, want in ((1, (1, 1, 0)), (2, (2, 2, 0)), (3, (4, 4, 0)), (5, (8, 8, 0))):
            with self.subTest(swamps=swamps):
                self.assertEqual(on(played(["Swamp"] * swamps + [COFFERS]), swamps + 1), [want])
        self.assertEqual(on(played([COFFERS, ASH]), 1, 2), [(0, 0, 0), (1, 0, 0)])

    def test_a_mountain_is_no_swamp(self):
        # Two Swamps and the Mountain, then the Coffers: nothing.
        self.assertEqual(on(played(["Swamp", "Swamp", "Mountain", COFFERS]), 4), [(3, 2, 1)])

    def test_a_tapped_swamp_counts_and_so_does_one_that_enters_later(self):
        # T3: the Coffers beside two Swamps: nothing. T4: Leechridden Swamp,
        # tapped, is the third: one {B}. T5: it is untapped.
        stats = played(["Swamp", "Swamp"], [BLANK, BLANK, COFFERS, LEECHRIDDEN])
        self.assertEqual(on(stats, 3, 4, 5), [(2, 2, 0), (3, 3, 0), (4, 4, 0)])


class BloodstainedMireTests(unittest.TestCase):
    """"Search your library for a Swamp or Mountain card, put it onto the
    battlefield". The module's choice: Blood Crypt while two lands or fewer
    are out; else the basic land of the colour that fewer lands out make, the
    Swamp on a tie; else the Swamp or Mountain card nearest to the library's
    bottom. ``bottom`` is written from there up."""

    def test_blood_crypt_while_at_most_two_lands_are_out(self):
        library = ["Mountain", "Swamp", CRYPT]
        self.assertEqual(on(played([MIRE, ASH], bottom=library), 1), [(1, 1, 1)])
        two_out = played(["Swamp", "Mountain"], [BLANK, BLANK, MIRE], library)
        self.assertEqual(on(two_out, 3), [(3, 2, 2)])
        # Three out, two of black and two of red: the tie goes to the Swamp.
        three_out = played(["Swamp", "Mountain", "Command Tower"], [BLANK] * 3 + [MIRE], library)
        self.assertEqual(on(three_out, 4), [(4, 3, 2)])

    def test_the_basic_of_the_colour_fewer_lands_make(self):
        for hand, library, want in ((["Swamp"] * 3, ["Swamp", "Mountain"], (4, 3, 1)),
                                    (["Mountain"] * 3, ["Mountain", "Swamp"], (4, 1, 3))):
            with self.subTest(hand=hand):
                self.assertEqual(on(played(hand, [BLANK] * 3 + [MIRE], library), 4), [want])
        # T1, no land out, a tie: the Swamp. Of the lands that are no basic,
        # Blood Crypt alone goes before it: not Smoldering Marsh, the deepest,
        # which would enter tapped.
        self.assertEqual(on(played([MIRE, ASH], bottom=[MARSH, "Swamp"]), 1), [(1, 1, 0)])

    def test_the_pathway_counts_as_the_face_it_was_played_as(self):
        # T1: the Pathway's front, {B}. T2: one land of black, none of red: the
        # Mountain. Were it of both colours, the tie would find the Swamp.
        stats = played([PATHWAY, ASH], [BLANK, MIRE], ["Swamp", "Mountain"])
        self.assertEqual(on(stats, 1, 2), [(1, 1, 0), (2, 1, 1)])

    def test_cabal_coffers_counts_for_no_colour(self):
        # T1 Blood Crypt, T2 the Coffers, T3 the Crater and T4 the Marsh, both
        # tapped (two others; no basic). T5: three lands of black and three of
        # red, and the Coffers, which net one {B}: a tie, the Swamp. Then the
        # Coffers count four Swamps, two {B}: three of either colour, {B} and
        # {B}{B}. Counted as black, they would make it the Mountain: (5, 4, 4).
        stats = played([CRYPT, MARSH, CRATER, COFFERS], [BLANK] * 4 + [MIRE], ["Mountain", "Swamp"])
        self.assertEqual(on(stats, 4, 5), [(3, 3, 2), (6, 6, 3)])

    def test_with_no_such_basic_the_land_nearest_to_the_bottom(self):
        # T4: a tie, black, and no Swamp left: Smoldering Marsh, the deepest,
        # untapped beside two basics, not the Mountain above it.
        stats = played(["Swamp", "Mountain", "Command Tower"], [BLANK] * 3 + [MIRE], [MARSH, "Mountain"])
        self.assertEqual(on(stats, 4), [(4, 3, 3)])

    def test_with_nothing_to_find_it_is_the_turn_s_land_drop(self):
        # T1: the Mire first, no land of the types in the library: nothing. The
        # Swamp waits for T2.
        stats = played([MIRE, "Swamp"])
        self.assertEqual((on(stats, 1, 2), stats["tapped_land_turns"]), ([(0, 0, 0), (1, 1, 0)], {1: 0, 2: 0}))


class RockTests(unittest.TestCase):
    """Cast each turn, from what is left: Sol Ring {1}, Arcane Signet, Rakdos
    Signet, Talisman of Indulgence {2}, then Crypt Ghast {3}{B}."""

    def test_sol_ring_pays_for_a_rock_of_two_the_turn_it_is_cast(self):
        # T1: the Swamp pays Sol Ring, whose {C}{C} pays the other, a mana of
        # {B} or {R} for the Signet and the Talisman; nothing is left for the
        # Rakdos Signet's {1}. T2 (no land): four mana, black 2, red 1. Any
        # other order pays for no rock of two on T1: red would be 0.
        for rock, first in ((SIGNET, (2, 1, 1)), (TALISMAN, (2, 1, 1)), (RAKDOS_SIGNET, (2, 1, 0))):
            with self.subTest(rock=rock):
                self.assertEqual(on(played(["Swamp", SOL_RING, rock]), 1, 2), [first, (4, 2, 1)])

    def test_with_mana_for_one_of_two_rocks_the_earlier_is_cast(self):
        # T2: two Mountains pay for one: Arcane Signet makes a black at once,
        # before the Rakdos Signet, which has no mana left for its {1} and goes
        # before the Talisman, which would have made one.
        arcane = played(["Mountain", "Mountain", RAKDOS_SIGNET, SIGNET])
        rakdos = played(["Mountain", "Mountain", RAKDOS_SIGNET, TALISMAN])
        self.assertEqual((on(arcane, 2), on(rakdos, 2)), ([(2, 1, 2)], [(2, 0, 2)]))

    def test_crypt_ghast_is_cast_after_the_rocks(self):
        # Four Swamps; T4 draws the Talisman, the Ghast in the hand. T4: {2}
        # for the Talisman leaves {B}{B} and its mana, one short of the Ghast.
        # T5: five mana, the Ghast. T6: each Swamp {B}{B}, and the Talisman.
        # The Ghast first, T5 would read 8.
        stats = played(["Swamp"] * 4 + [GHAST], [BLANK] * 3 + [TALISMAN])
        self.assertEqual(on(stats, 4, 5, 6), [(4, 4, 1), (5, 5, 1), (9, 9, 1)])


class RakdosSignetTests(unittest.TestCase):
    """"{1}, {T}: Add {B}{R}." The turn it is cast, its {1} is paid by one mana
    of what its {2} left: {C} first; a {B} and a {R}, either; else in the order
    generic is paid. On later turns the module keeps a stand-in: one mana of
    either colour, its {1} not asked for."""

    def test_the_mana_left_pays_its_one(self):
        # T3: three lands of one colour pay {2} and one mana is left, which
        # becomes {B}{R}: Rakdos Charm's cost, payable by neither three mana of
        # one colour nor one of either.
        self.assertEqual(METADATA["Rakdos Charm"]["mana_cost"], "{B}{R}")
        for land, want in (("Swamp", (3, 3, 1)), ("Mountain", (3, 1, 3))):
            with self.subTest(land=land):
                stats = played([land] * 3 + ["Rakdos Charm"], [BLANK, BLANK, RAKDOS_SIGNET])
                self.assertEqual((on(stats, 3), castable(stats, 2, 3)), ([want], [0, 1]))

    def test_a_mana_of_either_colour_left_pays_its_one(self):
        # T1 the Tower, T2 the Swamp and Sol Ring: the {B} pays it, its {C}{C}
        # the Signet, and the Tower's mana left becomes {B}{R}: one red, two
        # had it stayed beside. They pay the Talisman's {2}: T3 (no land) has
        # {B}, {C}{C} and three of either colour, 6; with one mana after the
        # Signet the Talisman would wait for T3: 5.
        stats = played(["Swamp", "Command Tower", RAKDOS_SIGNET, TALISMAN], [BLANK, SOL_RING])
        self.assertEqual(on(stats, 2, 3), [(3, 2, 1), (6, 4, 3)])

    def test_colourless_pays_its_one_before_a_black_and_a_red(self):
        # T1: the Swamp pays Sol Ring. T2 Shivan Gorge, T3 the Mountain and the
        # Signet: of {B}{C}{R}{C}{C} its {2} takes two {C}, its {1} the third:
        # {B}{R}{B}{R}, which pays a made-up {B}{B}{R}{R}. A {C} kept and a mana
        # of either colour in its place would not: {B}{R}{C} and one.
        probe = {**METADATA, "Probe": {"type_line": "Sorcery", "mana_cost": "{B}{B}{R}{R}", "cmc": 4, "colors": []}}
        stats = played(["Swamp", GORGE, "Mountain", SOL_RING, "Probe"], [BLANK, BLANK, RAKDOS_SIGNET], metadata=probe)
        self.assertEqual((on(stats, 3), castable(stats, 2, 3)), ([(5, 2, 2)], [0, 1]))

    def test_a_black_and_a_red_left_are_kept_beside_one_of_either(self):
        # T1: the Swamp pays Sol Ring. T2: the Mountain; {B}{R}{C}{C}, of which
        # {2} takes {C}{C}. {B}{R} and one of either: {B}{B}{R} and {B}{R}{R}
        # (Bedevil, and a made-up {B}{R}{R}) are each payable, and neither was
        # before the Signet.
        self.assertEqual(METADATA["Bedevil"]["mana_cost"], "{B}{B}{R}")
        probe = {**METADATA, "Probe": {"type_line": "Sorcery", "mana_cost": "{B}{R}{R}", "cmc": 3, "colors": []}}
        for spell in ("Bedevil", "Probe"):
            with self.subTest(spell=spell):
                stats = played(["Swamp", "Mountain", SOL_RING, spell], [BLANK, RAKDOS_SIGNET], metadata=probe)
                self.assertEqual((on(stats, 2), castable(stats, 2)), ([(4, 2, 2)], [1]))

    def test_on_later_turns_it_is_one_mana_of_either_colour(self):
        # T2: two Swamps pay it. T3 (no land): {B}{B} and one: three mana, not
        # four; red for Jeska's Will ({2}{R}), black for Necropotence
        # ({B}{B}{B}).
        self.assertEqual([METADATA[card]["mana_cost"] for card in ("Jeska's Will", "Necropotence")],
                         ["{2}{R}", "{B}{B}{B}"])
        for spell in ("Jeska's Will", "Necropotence"):
            with self.subTest(spell=spell):
                stats = played(["Swamp", "Swamp", RAKDOS_SIGNET, spell])
                self.assertEqual((on(stats, 2, 3), castable(stats, 2, 3)), ([(2, 2, 0), (3, 3, 1)], [0, 1]))


class CryptGhastSwampTests(unittest.TestCase):
    """"Whenever you tap a Swamp for mana, add an additional {B}.", from the
    turn after it is cast."""

    def test_a_tapped_swamp_adds_nothing(self):
        # T4: four Swamps pay it. T5: Leechridden Swamp enters tapped: four
        # Swamps, {B}{B} each. T6: five.
        stats = played(["Swamp"] * 4 + [GHAST], [BLANK] * 4 + [LEECHRIDDEN])
        self.assertEqual(on(stats, 4, 5, 6), [(4, 4, 0), (8, 8, 0), (10, 10, 0)])

    def test_a_land_that_is_no_swamp_adds_nothing(self):
        # T1 the Swamp, then the other three, which with it pay the Ghast on
        # T4. T5: {B}{B} from the Swamp and one mana from each of the others.
        # Castle Locthwain makes {B} and is no Swamp.
        self.assertEqual(on(played(["Swamp"] + ["Mountain"] * 3 + [GHAST]), 4, 5), [(4, 1, 3), (5, 2, 3)])
        self.assertEqual(on(played(["Swamp"] * 3 + [CASTLE, GHAST]), 4, 5), [(4, 4, 0), (7, 7, 0)])

    def test_it_waits_for_a_turn_that_pays_for_it(self):
        # T4: four Mountains make no {B}. T5: the Swamp and three Mountains
        # pay it, and a Mountain is left. T6: {B}{B} and four {R}.
        stats = played(["Mountain"] * 4 + [GHAST], [BLANK] * 4 + ["Swamp"])
        self.assertEqual(on(stats, 4, 5, 6), [(4, 0, 4), (5, 1, 4), (6, 2, 4)])


class MulliganTests(unittest.TestCase):
    """The sources are the lands and, where the hand can cast them, the four
    rocks and Crypt Ghast. A hand is drawn again at most twice; the first is
    free, the second bottoms one card."""

    def hands(self, *hands, draws=()):
        """The game whose shuffles deal these seven, in turn; ``draws`` after
        the last. Every shuffle orders the same cards: the last hand's, nine
        more for the draws, and at the library's bottom what only an earlier
        hand holds."""
        sevens = [[*hand, *[BLANK] * (7 - len(hand))] for hand in hands]
        dealt_last = [*[BLANK] * (9 - len(draws)), *reversed(draws), *reversed(sevens[-1])]
        deck = Counter(dealt_last)
        for seven in sevens:
            deck |= Counter(seven)
        left = [[*(deck - Counter(seven)).elements(), *reversed(seven)] for seven in sevens[:-1]]
        left.append([*(deck - Counter(dealt_last)).elements(), *dealt_last])

        def dealt(cards):
            self.assertTrue(left, "a mulligan more than the hands given")
            self.assertEqual(Counter(cards), Counter(left[0]))
            cards[:] = left.pop(0)
        with patch.object(sim.random, "shuffle", dealt):
            stats = sim._run_chunk((list(deck.elements()), METADATA, 1))
        self.assertEqual(left, [])
        return stats

    def test_which_hands_are_drawn_again(self):
        # A Swamp casts Sol Ring, not a rock of {2} nor Crypt Ghast {3}{B}.
        # Mana Vault {1} is not read, and is no source. More than five lands go
        # back.
        for hand in (["Swamp", SOL_RING], ["Swamp", MIRE], ["Swamp"] * 5):
            with self.subTest(hand=hand):
                self.assertEqual(self.hands(hand)["mulligan_attempts"], {0: 1})
        for hand in (["Swamp", "Mana Vault"], ["Swamp", GHAST], ["Swamp"], [SOL_RING], [], ["Swamp", SIGNET],
                     ["Swamp", RAKDOS_SIGNET], ["Swamp", TALISMAN], [SOL_RING, SIGNET], ["Swamp"] * 6, ["Swamp"] * 7):
            with self.subTest(hand=hand):
                self.assertEqual(self.hands(hand, ["Swamp"] * 2)["mulligan_attempts"], {1: 1})

    def test_cabal_coffers_is_no_source_and_one_of_the_five_lands(self):
        # "{2}, {T}: Add {B} for each Swamp you control": beside one land it
        # nets nothing, and Sol Ring ({1}) is the second source there. Known
        # limit, low: beside Urborg ("Each land is a Swamp") it nets nothing
        # either; it makes {B} as a Swamp, which pays for a rock, and is
        # still no source. Two Swamps are two sources without it. It is the sixth land beside five.
        for hand, taken in ((["Swamp", COFFERS], 1), (["Mountain", COFFERS], 1), ([URBORG, COFFERS], 1),
                            ([MIRE, COFFERS], 1), ([COFFERS, SOL_RING], 1), (["Swamp", COFFERS, SIGNET], 1),
                            (["Swamp", COFFERS, SOL_RING], 0), (["Swamp", "Swamp", COFFERS], 0),
                            (["Swamp"] * 4 + [COFFERS], 0), (["Swamp"] * 5 + [COFFERS], 1)):
            with self.subTest(hand=hand):
                self.assertEqual(self.hands(hand, *[["Swamp"] * 2] * taken)["mulligan_attempts"], {taken: 1})

    def test_the_first_is_free(self):
        # The second seven, kept whole: five Swamps, one a turn, Sol Ring and
        # the Talisman. T5: 5, {C}{C} and one of either colour. (One card on
        # the bottom: a Swamp, 7.)
        stats = self.hands([], ["Swamp"] * 5 + [SOL_RING, TALISMAN])
        self.assertEqual((stats["hand_land_counts"], on(stats, 5)), ({5: 1}, [(8, 6, 1)]))

    def test_the_second_bottoms_the_dearest_card_that_is_no_source(self):
        # The third hand holds Sign in Blood ({B}{B}), Bloodchief Ascension
        # ({B}), a Swamp and blanks (mana value 0), and is kept at one source.
        # Sign in Blood goes to the bottom of nine cards and is drawn on T10;
        # the Ascension stays, castable on T1. Without it nothing is until T10.
        hand = ["Swamp", "Sign in Blood"]
        with_it = self.hands([], [], hand + ["Bloodchief Ascension"], draws=["Swamp"])
        without = self.hands([], [], hand, draws=["Swamp"])
        self.assertEqual((with_it["mulligan_attempts"], castable(with_it, 1, 2)), ({2: 1}, [1, 1]))
        self.assertEqual(castable(without, *range(1, 11)), [0] * 9 + [1])

    def test_a_hand_of_sources_with_five_lands_bottoms_its_lowest_land(self):
        # As the land drop places them on an empty battlefield. Castle
        # Locthwain and Leechridden Swamp would both enter tapped; the Castle's
        # is the earlier name: it goes, and T6 plays Leechridden Swamp, tapped.
        lands = self.hands([], [], [CASTLE, LEECHRIDDEN] + ["Swamp"] * 5)
        self.assertEqual((lands["hand_land_counts"], on(lands, 5, 6, 7)), ({6: 1}, [(5, 5, 0), (5, 5, 0), (6, 6, 0)]))
        # Five lands and two rocks: Leechridden Swamp, not a rock. T1: Sol Ring
        # and the Talisman. T5: four Swamps, {C}{C} and the Talisman.
        rocks = self.hands([], [], [LEECHRIDDEN] + ["Swamp"] * 4 + [SOL_RING, TALISMAN])
        self.assertEqual((rocks["hand_land_counts"], on(rocks, 1, 5)), ({4: 1}, [(2, 1, 1), (7, 5, 1)]))

    def test_crypt_ghast_is_a_source_where_the_hand_can_cast_it(self):
        # {3}{B}. Four Swamps cast it: Sign in Blood {B}{B} goes to the bottom,
        # though the Ghast costs more. T4 the Ghast; T5 (no land): eight {B}.
        # With three Swamps it goes: T5 three {B}.
        for swamps, black in ((4, 8), (3, 3)):
            with self.subTest(swamps=swamps):
                stats = self.hands([], [], ["Swamp"] * swamps + [GHAST, "Sign in Blood"])
                self.assertEqual(on(stats, 5), [(black, black, 0)])

    def test_a_hand_of_sources_with_four_lands_bottoms_its_dearest_rock(self):
        # Of the rocks of two, the first drawn: Arcane Signet. T1: Sol Ring's
        # {C}{C} pays the Rakdos Signet, which adds nothing (Arcane Signet would
        # have made a red). T4: four Swamps, {C}{C} and the Rakdos Signet.
        stats = self.hands([], [], [SIGNET, SOL_RING, RAKDOS_SIGNET] + ["Swamp"] * 4)
        self.assertEqual((stats["hand_land_counts"], on(stats, 1, 4)), ({4: 1}, [(2, 1, 0), (7, 5, 1)]))


class CostTests(unittest.TestCase):
    """What a turn's mana pays for: generic takes {C}, then {B}, then {R}, then
    mana of either colour."""

    def test_the_mana_that_pays_generic(self):
        # Two lands on T1 and T2, and Sol Ring ({1}) on T2: two mana before it,
        # and after it {C}{C} beside the mana it left, which pay {2} and that
        # mana's colour: Toxic Deluge ({2}{B}) or Jeska's Will ({2}{R}).
        self.assertEqual([METADATA[card]["mana_cost"] for card in ("Toxic Deluge", "Jeska's Will")],
                         ["{2}{B}", "{2}{R}"])
        for hand, left in ((["Swamp", GORGE], (1, 0)), (["Mountain", GORGE], (0, 1)),      # {C} pays
                           (["Swamp", "Mountain"], (0, 1)),                                # {B} pays
                           (["Swamp", "Command Tower"], (1, 1)), (["Mountain", "Command Tower"], (1, 1))):
            with self.subTest(hand=hand):
                paid = [castable(played(hand + [spell], [BLANK, SOL_RING]), 2)[0]
                        for spell in ("Toxic Deluge", "Jeska's Will")]
                self.assertEqual(tuple(paid), left)

    def test_the_turn_that_pays_for_valgavoth(self):
        # {2}{B}{R}. Four lands with both colours: T4, and four mana on T5 too.
        # Black alone, or one land of both colours beside three of {C}: never.
        both = played(["Swamp", "Swamp", "Mountain", GORGE])
        self.assertEqual((both["commander_castable_turn"], on(both, 5)), ([4], [(4, 2, 1)]))
        self.assertEqual([both["commander_by_turn"][t] for t in (3, 4, 10)], [0, 1, 1])
        for hand in (["Swamp"] * 5, ["Command Tower", GORGE, ASH, "Graven Cairns"]):
            with self.subTest(hand=hand):
                self.assertEqual(played(hand)["commander_castable_turn"], [])

    def test_valgavoth_is_never_cast(self):
        # T4: four lands that pay for him, one point, all four mana left. The
        # same declaration with him cast shows what that would leave: a second
        # point, of no mana, and him out.
        casting = sim.mana_engine_lib.ManaEngine(dataclasses.replace(sim.DECK, casts_commander=True))
        order = [BLANK] * 17 + ["Swamp", "Swamp", "Mountain", GORGE]
        for engine, left, out in ((sim.ENGINE, [4], False), (casting, [4, 0], True)):
            with self.subTest(casts_commander=engine.deck.casts_commander):
                with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
                    game = engine.commander_mulligan(list(order), METADATA, {"Swamp", "Mountain", GORGE})
                for number in (1, 2, 3, 4):
                    game.play_turn(number)
                self.assertEqual(([len(point.pool) for point in game.points], game.commander_out), (left, out))

    def test_a_spell_is_castable_at_its_printed_front_cost(self):
        # Exsanguinate {X}{B}{B}: {X} is 0. Unholy Annex {2}{B}, its front door.
        # Bolt Bend {3}{R}, its reduction not read.
        for spell, lands, want in (("Exsanguinate", ["Swamp"] * 4, [0, 1, 1, 1]),
                                   ("Unholy Annex // Ritual Chamber", ["Swamp"] * 4, [0, 0, 1, 1]),
                                   ("Bolt Bend", ["Mountain"] * 4, [0, 0, 0, 1])):
            with self.subTest(spell=spell):
                self.assertEqual(castable(played(lands + [spell]), 1, 2, 3, 4), want)

    def test_mana_vault_counts_as_a_castable_spell_and_is_never_cast(self):
        # {1}: payable on T1; the turns' mana is the lands'.
        stats = played(["Swamp", "Swamp", "Mana Vault"])
        self.assertEqual((castable(stats, 1, 2, 3), on(stats, 1, 2, 3)),
                         ([1, 1, 1], [(1, 1, 0), (2, 2, 0), (2, 2, 0)]))

    def test_no_rock_nor_crypt_ghast_counts_as_a_castable_spell(self):
        # T4: four Swamps could pay each of the four rocks and the Ghast.
        for card in (SOL_RING, SIGNET, RAKDOS_SIGNET, TALISMAN, GHAST):
            with self.subTest(card=card):
                self.assertEqual(castable(played(["Swamp"] * 4, [BLANK] * 3 + [card]), 4), [0])

    def test_the_composition_counts_the_ghast_among_the_spells(self):
        counted = sim.classify_cards(
            [PATHWAY, MIRE, SOL_RING, SIGNET, RAKDOS_SIGNET, TALISMAN, GHAST, "Mana Vault"], METADATA)
        self.assertEqual(counted, {"lands": [PATHWAY, MIRE], "rocks": [SOL_RING, SIGNET, RAKDOS_SIGNET, TALISMAN],
                                   "spells": [GHAST, "Mana Vault"]})


if __name__ == "__main__":
    unittest.main()
