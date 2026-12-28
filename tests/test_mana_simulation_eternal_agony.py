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
URBORG = "Urborg, Tomb of Yawgmoth"
COFFERS = "Cabal Coffers"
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


if __name__ == "__main__":
    unittest.main()
