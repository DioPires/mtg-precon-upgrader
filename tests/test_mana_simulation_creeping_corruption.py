"""scripts/mana_simulation_creeping_corruption.py through its simulation run.

Expected values are worked by hand from the card texts and costs
(data/card-metadata.json, 2026-11-30 and 2026-12-21), quoted in each class,
and from the readings the module's docstring states. The rules the module
plays (scripts/mana_engine_lib.py):

- The land drop: a land that would enter untapped; then the most colours no
  land out makes, The Seedcore's counted; then a real land before Agadeem's
  Awakening; then the most colours, the most kinds of mana ({C} one of them)
  and the later name. So The Seedcore goes first of all, and of the deck's
  three basics the Swamp, then the Island, then the Forest.
- A fetch land finds by the same order, but of lands that bring as many new
  colours one that costs no life first, and goes down as the land it finds, by
  its own name.
- A turn casts, each once, Sol Ring, Arcane Signet, Llanowar Elves, Elves of
  Deep Shadow, Noble Hierarch, Birds of Paradise, Bloom Tender, Glistening
  Sphere, and nothing else.
- A cost takes its coloured symbols first, each from the mana of the fewest
  colours that makes it. Generic then takes {C}; then The Seedcore's mana; then
  mana of one colour, in the order W, U, B, R, G; then wider mana, the fewest
  colours first, among equals as they stand (the lands in the order they came
  out, the rocks, the creatures).

A Phyrexian symbol is paid with 2 life, free in mana, and a two-colour hybrid
symbol is one mana that either of its colours pays (owner decision
2026-11-30). Atraxa's colour identity is {W}{U}{B}{G}.
"""

import importlib
import itertools
import json
import random
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.mana_engine_lib import BIT
from tests.test_mana_simulation_mana_cards import left_pays

sim = importlib.import_module("scripts.mana_simulation_creeping_corruption")
ROOT = Path(__file__).resolve().parent.parent
METADATA = json.loads((ROOT / "data" / "card-metadata.json").read_text())
BLANK = "Blank Card"   # no card of the game: never a land, a mana source or a castable spell; mana value 0
METADATA[BLANK] = {"type_line": "Sorcery"}
SOL_RING, SIGNET, SPHERE = "Sol Ring", "Arcane Signet", "Glistening Sphere"
LLANOWAR, DEEP_SHADOW, HIERARCH = "Llanowar Elves", "Elves of Deep Shadow", "Noble Hierarch"
BIRDS, TENDER = "Birds of Paradise", "Bloom Tender"
SEEDCORE, POOL, MOOR = "The Seedcore", "Reflecting Pool", "Turbulent Moor"
BASTION, NEXUS, CITADEL = "Karn's Bastion", "Inkmoth Nexus", "Seaside Citadel"
AGADEEM = "Agadeem's Awakening // Agadeem, the Undercrypt"
DELTA, STRAND, CATACOMBS = "Polluted Delta", "Flooded Strand", "Verdant Catacombs"
HEATH, FLATS, PASSAGE = "Windswept Heath", "Marsh Flats", "Fabled Passage"


def dealt(hand, draws=(), bottom=()):
    """A deck in the order it is dealt from its end: ``hand`` padded with
    blanks, the draws of turns 1, 2, ... in order, blanks after them, and
    ``bottom``, from the bottom up, where a search finds it and no draw
    reaches it."""
    return [*bottom, *[BLANK] * (14 - len(draws)), *reversed(draws), *[BLANK] * (7 - len(hand)), *reversed(hand)]


def shuffled_to(*orders):
    """Each shuffle deals the next of ``orders``, the last one for good."""
    left = list(orders)
    return patch.object(random, "shuffle",
                        lambda cards: cards.__setitem__(slice(None), left.pop(0) if left[1:] else left[0]))


def played(hand, draws=(), bottom=(), metadata=METADATA):
    """The record of one game dealt so."""
    order = dealt(hand, draws, bottom)
    with shuffled_to(order):
        return sim.ENGINE.run_simulation(list(order), metadata, 1)


def kept(*orders):
    """The game, its opening hand kept, that these shuffles deal: its lands in
    the order they came out, its turn's points and its library are in no
    figure of the record."""
    with shuffled_to(*orders):
        return sim.ENGINE.commander_mulligan(list(orders[-1]), METADATA, {
            card for card in orders[-1] if "Land" in METADATA.get(card, {}).get("type_line", "")})


def lands_out(hand, draws=(), bottom=(), turns=10):
    """The lands of one game dealt so, in the order they came out."""
    game = kept(dealt(hand, draws, bottom))
    for turn in range(1, turns + 1):
        game.play_turn(turn)
    return game.lands


def on(stats, *turns):
    """(mana, white, blue, black, green) on each of ``turns``."""
    return [tuple(stats[key][t][0] for key in ("mana_by_turn", "w_by_turn", "u_by_turn", "b_by_turn", "g_by_turn"))
            for t in turns]


def mana(stats, *turns):
    return [stats["mana_by_turn"][t][0] for t in turns]


def castable(hand, *turns, draws=(), metadata=METADATA):
    """Whether a spell in the hand is castable on each of ``turns``."""
    stats = played(hand, draws, metadata=metadata)
    return [stats["castable_spell_by_turn"][t] for t in turns]


def mulligans(stats):
    (taken,) = stats["mulligan_attempts"]
    return taken


class SymbolCostTests(unittest.TestCase):
    """Vraska, Betrayal's Sting {4}{B}{B/P}; Tezzeret's Gambit {3}{U/P}
    ("{U/P} can be paid with either {U} or 2 life"). Karn's Bastion, Inkmoth
    Nexus and, for a spell that is no Phyrexian creature, The Seedcore make
    {C}; Sol Ring {1}, "{T}: Add {C}{C}."."""

    def test_a_phyrexian_symbol_is_paid_with_life(self):
        vraska, gambit = "Vraska, Betrayal's Sting", "Tezzeret's Gambit"
        self.assertEqual([METADATA[card]["mana_cost"] for card in (vraska, gambit)], ["{4}{B}{B/P}", "{3}{U/P}"])
        # T1: the Swamp pays Sol Ring. T2: {B}{C}{C}{C}, one short. T3:
        # {B}{C}{C}{C}{C}: castable, its {B/P} paid with life.
        self.assertEqual(castable(["Swamp", BASTION, NEXUS, SOL_RING, vraska], 2, 3), [0, 1])
        # T1: the Seedcore pays Sol Ring. T3: five {C}, no {B}.
        self.assertEqual(castable([SEEDCORE, BASTION, NEXUS, SOL_RING, vraska], 3), [0])
        # T2: {C}{C}. T3: {C}{C}{C}, and 2 life for the {U/P}.
        self.assertEqual(castable([SEEDCORE, BASTION, NEXUS, gambit], 2, 3), [0, 1])

    def test_a_hybrid_symbol_is_one_mana_of_either_colour(self):
        # No card of the deck holds one: a made-up sorcery of {1}{W/U}. T1:
        # one mana, never. T2: with a {W} (Godless Shrine: {W} or {B}) or a
        # {U} among two; {C}{B} and {C}{C} have neither.
        probe = {**METADATA, "Probe": {"type_line": "Sorcery", "mana_cost": "{1}{W/U}", "cmc": 2, "colors": []}}
        self.assertEqual(sim.ENGINE.parse_mana_cost("{1}{W/U}")["total"], 2)   # a game reads only whether it is zero
        for lands, want in (((BASTION, "Godless Shrine"), 1), ((BASTION, "Island"), 1), (("Swamp", "Island"), 1),
                            ((BASTION, "Swamp"), 0), ((BASTION, NEXUS), 0)):
            with self.subTest(lands=lands):
                self.assertEqual(castable([*lands, "Probe"], 1, 2, metadata=probe), [0, want])


class LandTests(unittest.TestCase):
    def test_path_of_ancestry_and_seaside_citadel_enter_tapped_with_their_colours(self):
        # Path of Ancestry: "This land enters tapped. {T}: Add one mana of any
        # color in your commander's color identity." Seaside Citadel: "This
        # land enters tapped. {T}: Add {G}, {W}, or {U}." Path ranks first (4
        # colours to 3). T1: Path, tapped, no mana. T2: the Citadel, tapped,
        # Path's one mana of W/U/B/G. T3: both.
        stats = played(["Path of Ancestry", CITADEL])
        self.assertEqual((on(stats, 1, 2, 3), stats["tapped_land_turns"]),
                         ([(0, 0, 0, 0, 0), (1, 1, 1, 1, 1), (2, 2, 2, 1, 2)], {1: 1, 2: 1}))

    def test_reflecting_pool_makes_a_type_another_land_could_produce(self):
        # "{T}: Add one mana of any type that a land you control could
        # produce." Alone it makes nothing; a tapped land counts; colourless
        # is a type; The Seedcore could produce any colour ("{T}: Add one
        # mana of any color. Spend this mana only to cast Phyrexian creature
        # spells.": the Pool copies the type, not the restriction). With no
        # other land out it goes after Path of Ancestry too, which enters
        # tapped and brings colours.
        for hand, want in (
                # The Swamp; then the Pool copies {B}.
                ([POOL, "Swamp"], [(1, 0, 0, 1, 0), (2, 0, 0, 2, 0)]),
                # Path, tapped; then the Pool copies it, untapped by now.
                ([POOL, "Path of Ancestry"], [(0, 0, 0, 0, 0), (2, 2, 2, 2, 2)]),
                # Inkmoth Nexus: "{T}: Add {C}."; the Pool copies {C}.
                ([POOL, NEXUS], [(1, 0, 0, 0, 0), (2, 0, 0, 0, 0)]),
                # The Seedcore; then each of the two makes any of W/U/B/G.
                ([POOL, SEEDCORE], [(1, 1, 1, 1, 1), (2, 2, 2, 2, 2)]),
                # Sol Ring ({1}) cannot be paid by a Pool alone.
                ([POOL, SOL_RING], [(0, 0, 0, 0, 0), (0, 0, 0, 0, 0)])):
            with self.subTest(hand=hand):
                self.assertEqual(on(played(hand), 1, 2), want)

    def test_turbulent_moor_enters_untapped_from_the_fourth_land(self):
        # "This land enters tapped unless your opponents control eight or more
        # lands." is read as three other lands out. T1: the Swamp (the Moor
        # would enter tapped). T2: the Moor, tapped. T3: both, {W} or {B} from
        # it.
        stats = played([MOOR, "Swamp"])
        self.assertEqual((on(stats, 1, 2, 3), stats["tapped_land_turns"]),
                         ([(1, 0, 0, 1, 0), (1, 0, 0, 1, 0), (2, 1, 0, 2, 0)], {1: 0, 2: 1}))
        # Drawn on T3, beside the Swamp and the Island: tapped. On T4, beside
        # a Forest too: untapped.
        self.assertEqual((on(played(["Swamp", "Island"], [BLANK] * 2 + [MOOR]), 3),
                          on(played(["Swamp", "Island", "Forest"], [BLANK] * 3 + [MOOR]), 4)),
                         ([(2, 0, 1, 1, 0)], [(4, 1, 1, 2, 1)]))

    def test_agadeem_always_enters_untapped(self):
        # "As this land enters, you may pay 3 life. If you don't, it enters
        # tapped. {T}: Add {B}.": always paid. {B} on T1, {B}{B} from T2 on.
        stats = played([AGADEEM, AGADEEM])
        self.assertEqual((on(stats, 1, 2, 3), stats["tapped_land_turns"]),
                         ([(1, 0, 0, 1, 0), (2, 0, 0, 2, 0), (2, 0, 0, 2, 0)], {1: 0, 2: 0}))

    def test_a_land_with_no_entry_stops_the_run_before_it_is_drawn(self):
        # A made-up land at the bottom of the library, which no draw reaches.
        # The run stops on it all the same, naming the card and the module.
        # (Every land of the deck is played through the run by the mana-table
        # guard, tests/test_mana_simulation_tables.py.)
        probe = {**METADATA, "Probe Land": {"type_line": "Land", "mana_cost": "", "cmc": 0.0,
                                            "oracle_text": "{T}: Add {C}.", "colors": []}}
        with self.assertRaisesRegex(ValueError, "mana_simulation_creeping_corruption.*Probe Land"):
            played(["Swamp"] * 3, bottom=["Probe Land"], metadata=probe)

    def test_colourless_lands_and_the_seedcore(self):
        # Karn's Bastion and Inkmoth Nexus: "{T}: Add {C}." The Seedcore's any
        # colour, for Phyrexian creature spells only, counts in the colour
        # figures (owner decision 3, 2026-12-30); it goes down first.
        self.assertEqual(on(played([BASTION, NEXUS]), 1, 2), [(1, 0, 0, 0, 0), (2, 0, 0, 0, 0)])
        self.assertEqual(on(played([BASTION, SEEDCORE]), 1, 2), [(1, 1, 1, 1, 1), (2, 1, 1, 1, 1)])


class LandDropTests(unittest.TestCase):
    """The order of the module docstring above, one difference a game."""

    def test_each_place_goes_before_the_next(self):
        # Untapped: Command Tower, four new colours; then no colour is new:
        # Watery Grave and the Delta, which finds Breeding Pool, of two; the
        # Swamp, of one; the Bastion, of none. Tapped: the Path, of four, the
        # Citadel, of three, and Blooming Marsh, "This land enters tapped
        # unless you control two or fewer other lands.", drawn on T4. T1 to T5
        # one mana more each, T6 to T8 a tapped land each: T9 (no land) eight.
        hand = ["Command Tower", DELTA, "Watery Grave", "Swamp", BASTION]
        draws = ["Path of Ancestry", CITADEL, BLANK, "Blooming Marsh"]
        for held in (hand, hand[::-1]):
            with self.subTest(hand=held):
                self.assertEqual(lands_out(held, draws, ["Breeding Pool"]),
                                 ["Command Tower", "Watery Grave", "Breeding Pool", "Swamp", BASTION,
                                  "Path of Ancestry", CITADEL, "Blooming Marsh"])
                self.assertEqual(mana(played(held, draws, ["Breeding Pool"]), *range(1, 10)),
                                 [1, 2, 3, 4, 5, 5, 6, 7, 8])

    def test_reflecting_pool_stands_where_what_it_would_make_does(self):
        # T1 nothing: after the Swamp. T2 {B}, no new colour: after the
        # Island. T3 {U} and {B}: before Darkslick Shores by its name, after
        # Watery Grave.
        for other, order in (("Darkslick Shores", [POOL, "Darkslick Shores"]),
                             ("Watery Grave", ["Watery Grave", POOL])):
            with self.subTest(beside=other):
                self.assertEqual(lands_out([POOL, "Swamp", "Island"], [BLANK, BLANK, other]),
                                 ["Swamp", "Island", *order])

    def test_new_colours_then_colours_then_kinds_then_the_later_name(self):
        for hand, draws, bottom, want in (
                # Four colours: the Pool copies the Orchard from T2 on.
                (["City of Brass", "Command Tower", "Exotic Orchard", POOL], [], [],
                 ["Exotic Orchard", POOL, "Command Tower", "City of Brass"]),
                (["Exotic Orchard", "Exotic Orchard", POOL], [], [], ["Exotic Orchard", POOL, "Exotic Orchard"]),
                # Fetch lands. T1 the Passage's basic is tapped, the others
                # find two colours for life: the Heath, by name. T2 {U}{B}
                # missing: the Catacombs and the Flats find the Shrine for
                # {B}, two colours; the Strand and the Delta the free Island,
                # one. T3 {U}: the Flats the Fountain. T4 nothing: the Delta
                # the Island, before the Strand by name. T5 the Strand Breeding
                # Pool, before the Passage's Forest.
                ([PASSAGE, STRAND, FLATS, DELTA, CATACOMBS, HEATH], [],
                 ["Temple Garden", "Forest", "Breeding Pool", "Godless Shrine", "Hallowed Fountain", "Island"],
                 ["Temple Garden", "Godless Shrine", "Hallowed Fountain", "Island", "Breeding Pool", "Forest"]),
                # A pain land makes {C} too: the Coast, the River ({B} new)
                # and, once {W} is out, the Wastes. The Moor is untapped and the
                # Thicket tapped once three lands are out.
                (["Razorverge Thicket", MOOR, "Underground River", "Watery Grave", "Yavimaya Coast"],
                 ["Temple Garden", "Overgrown Tomb", "Llanowar Wastes", "Hallowed Fountain", "Godless Shrine"], [],
                 ["Yavimaya Coast", "Underground River", "Temple Garden", "Llanowar Wastes", "Watery Grave", MOOR,
                  "Overgrown Tomb", "Hallowed Fountain", "Godless Shrine", "Razorverge Thicket"]),
                # From the fourth land on the Shores, the Sanctum and the
                # Marsh enter tapped.
                (["Blooming Marsh", "Botanical Sanctum", "Caves of Koilos", "Darkslick Shores", "Godless Shrine"],
                 ["Brushland", "Breeding Pool"], [],
                 ["Caves of Koilos", "Breeding Pool", "Brushland", "Godless Shrine", "Darkslick Shores",
                  "Botanical Sanctum", "Blooming Marsh"]),
                # T2 {B} is new, and no colour of the Sanctum's.
                (["Blooming Marsh", "Botanical Sanctum", "Breeding Pool"], [], [],
                 ["Breeding Pool", "Blooming Marsh", "Botanical Sanctum"]),
                (["Overgrown Tomb", "Razorverge Thicket"], [], [], ["Razorverge Thicket", "Overgrown Tomb"]),
                # Agadeem's Awakening brings {B} no more: the Bastion, a real
                # land. It brings it where no Swamp is out: before the Bastion.
                ([AGADEEM, "Forest", "Island", "Swamp", BASTION], [], [],
                 ["Swamp", "Island", "Forest", BASTION, AGADEEM]),
                ([AGADEEM, "Forest", BASTION], [], [], ["Forest", AGADEEM, BASTION]),
                # The Seedcore, four colours and {C}; the Pool copies them all.
                ([NEXUS, BASTION, SEEDCORE], [], [], [SEEDCORE, BASTION, NEXUS]),
                ([NEXUS, BASTION, POOL], [], [], [BASTION, POOL, NEXUS]),
                ([POOL, SEEDCORE, "Command Tower"], [], [], [SEEDCORE, POOL, "Command Tower"]),
                # Three colours, tapped.
                (["Indatha Triome", CITADEL, "Zagoth Triome"], [], [], ["Zagoth Triome", CITADEL, "Indatha Triome"]),
                # Two colours, tapped: beside the Path, one land, the Moor.
                (["Path of Ancestry", MOOR], [], [], ["Path of Ancestry", MOOR])):
            with self.subTest(hand=hand):
                self.assertEqual(lands_out(hand, draws, bottom), want)

    def test_a_fetch_land_goes_as_the_land_it_finds_by_its_own_name(self):
        # Flooded Strand finds the library's one land. The Island: one colour,
        # after Watery Grave ({U} or {B}). Hallowed Fountain, two: after the
        # Grave by its own name, before Darkslick Shores.
        for other, find, want in (("Watery Grave", "Island", [(1, 0, 1, 1, 0), (2, 0, 2, 1, 0)]),
                                  ("Watery Grave", "Hallowed Fountain", [(1, 0, 1, 1, 0), (2, 1, 2, 1, 0)]),
                                  ("Darkslick Shores", "Hallowed Fountain", [(1, 1, 1, 0, 0), (2, 1, 2, 1, 0)])):
            with self.subTest(beside=other, find=find):
                self.assertEqual(on(played([STRAND, other], bottom=[find]), 1, 2), want)

    def test_the_place_of_each_fetch_land(self):
        # T1: Yavimaya Coast, two colours and {C}; four fetch lands that find
        # Hallowed Fountain, by name; the Catacombs, which find a basic; the
        # Passage, whose basic is tapped.
        library = ["Island", "Swamp", "Forest", "Hallowed Fountain"]
        for first, then in itertools.combinations(
                ["Yavimaya Coast", HEATH, DELTA, FLATS, STRAND, CATACOMBS, PASSAGE], 2):
            with self.subTest(first=first, then=then):
                game = kept(dealt([then, first], bottom=library))
                game.play_turn(1)
                self.assertEqual([card for card in game.hand if card != BLANK], [then])


class FetchLandTests(unittest.TestCase):
    """Polluted Delta "Search your library for an Island or Swamp card, put it
    onto the battlefield"; Flooded Strand a Plains or Island; Verdant Catacombs
    a Swamp or Forest; Windswept Heath a Forest or Plains; Marsh Flats a
    Plains or Swamp; Fabled Passage "a basic land card, put it onto the
    battlefield tapped ... Then if you control four or more lands, untap that
    land." The deck holds no Plains card but its typed lands."""

    def test_each_finds_the_lands_of_its_two_types_and_no_other(self):
        # One land in the library: the fetch land puts it out on T1, or, with
        # nothing to find, no land at all. The deck's lands with a land type,
        # off their type lines: Island; Swamp; Forest; Breeding Pool (Forest
        # Island); Temple Garden (Forest Plains); Overgrown Tomb (Swamp
        # Forest); Watery Grave (Island Swamp); Hallowed Fountain (Plains
        # Island); Godless Shrine and Turbulent Moor (Plains Swamp); Zagoth
        # Triome (Swamp Forest Island); Indatha Triome (Plains Swamp Forest);
        # The Seedcore (Sphere), which no fetch land names.
        lands = ["Island", "Swamp", "Forest", "Breeding Pool", "Temple Garden", "Overgrown Tomb", "Watery Grave",
                 "Hallowed Fountain", "Godless Shrine", MOOR, "Zagoth Triome", "Indatha Triome", SEEDCORE]
        for fetch, found in (
                (DELTA, ["Island", "Swamp", "Breeding Pool", "Overgrown Tomb", "Watery Grave", "Hallowed Fountain",
                         "Godless Shrine", MOOR, "Zagoth Triome", "Indatha Triome"]),
                (STRAND, ["Island", "Breeding Pool", "Temple Garden", "Watery Grave", "Hallowed Fountain",
                          "Godless Shrine", MOOR, "Zagoth Triome", "Indatha Triome"]),
                (CATACOMBS, ["Swamp", "Forest", "Breeding Pool", "Temple Garden", "Overgrown Tomb", "Watery Grave",
                             "Godless Shrine", MOOR, "Zagoth Triome", "Indatha Triome"]),
                (HEATH, ["Forest", "Breeding Pool", "Temple Garden", "Overgrown Tomb", "Hallowed Fountain",
                         "Godless Shrine", MOOR, "Zagoth Triome", "Indatha Triome"]),
                (FLATS, ["Swamp", "Temple Garden", "Overgrown Tomb", "Watery Grave", "Hallowed Fountain",
                         "Godless Shrine", MOOR, "Zagoth Triome", "Indatha Triome"]),
                (PASSAGE, ["Island", "Swamp", "Forest"])):
            with self.subTest(fetch=fetch):
                out = [lands_out([fetch, SPHERE], bottom=[land]) for land in lands]
                self.assertEqual([land for game in out for land in game], found)
                self.assertEqual(max(map(len, out)), 1)

    def test_a_fetch_land_with_nothing_to_find_makes_no_mana(self):
        # T1: the Flats go, no Plains or Swamp in the library. T2: the Island,
        # drawn.
        stats = played([FLATS], [BLANK, "Island"], ["Forest"])
        self.assertEqual((mana(stats, 1, 2, 3), stats["tapped_land_turns"]), ([0, 1, 1], {1: 0, 2: 0}))

    def test_it_finds_an_untapped_land_the_most_missing_colours_then_a_free_one(self):
        # T1: a land; T2: the fetch land, drawn. ``library`` from the bottom
        # up. What the land out lacks, and what is found:
        tower, triome = "Command Tower", "Zagoth Triome"
        fountain, grave, tomb, breeding = "Hallowed Fountain", "Watery Grave", "Overgrown Tomb", "Breeding Pool"
        garden, shrine = "Temple Garden", "Godless Shrine"
        for fetch, out, library, found in (
                # {W}: the Fountain alone makes it.
                (DELTA, triome, ["Swamp", grave, fountain], fountain),
                # {U}{B}: the Grave makes both, for its life.
                (DELTA, garden, ["Island", breeding, grave], grave),
                # The Grave gone: one of them each; the Swamp costs no life.
                (DELTA, garden, ["Swamp", breeding], "Swamp"),
                # Nothing: the Island costs no life, the Triome enters tapped.
                (DELTA, tower, ["Island", breeding, triome], "Island"),
                # {W}.
                (STRAND, triome, ["Island", breeding, shrine], shrine),
                # {W}{U}: both; one each: no life; one each for life: the
                # later name.
                (STRAND, tomb, ["Island", shrine, fountain], fountain),
                (STRAND, tomb, ["Island", shrine, breeding], "Island"),
                (STRAND, tomb, [shrine, breeding], shrine),
                (STRAND, tower, ["Island", breeding], "Island"),
                # {B}: the Swamp, before a dual that makes no {B}.
                (CATACOMBS, CITADEL, ["Forest", breeding, "Swamp"], "Swamp"),
                # {B}{G}: both; one each.
                (CATACOMBS, fountain, ["Forest", breeding, tomb], tomb),
                (CATACOMBS, fountain, ["Swamp", grave, garden], "Swamp"),
                (CATACOMBS, tower, ["Swamp", garden], "Swamp"),
                # {W}: the Moor would make it, but enters tapped.
                (HEATH, triome, ["Forest", breeding, MOOR], "Forest"),
                # {W}{G}; one each for life: the later name.
                (HEATH, grave, ["Forest", shrine, garden], garden),
                (HEATH, grave, ["Forest", breeding, fountain], "Forest"),
                (HEATH, grave, [breeding, fountain], fountain),
                # {W}: both enter tapped; the Triome makes three colours.
                (HEATH, tomb, [MOOR, "Indatha Triome"], "Indatha Triome"),
                # {B}.
                (FLATS, CITADEL, [garden, fountain, "Swamp"], "Swamp"),
                # {W}{B}: the Moor, both, enters tapped; the Fountain and the
                # Tomb one each.
                (FLATS, breeding, ["Swamp", fountain, MOOR], "Swamp"),
                (FLATS, breeding, [fountain, tomb], tomb),
                (FLATS, tower, ["Swamp", grave], "Swamp"),
                # {B}; {B}{G}: one each, the later name.
                (PASSAGE, CITADEL, ["Island", "Forest", "Swamp"], "Swamp"),
                (PASSAGE, fountain, ["Island", "Forest", "Swamp"], "Swamp"),
                (PASSAGE, fountain, ["Island", "Forest"], "Forest"),
                (PASSAGE, tower, ["Island", "Forest", "Swamp"], "Swamp")):
            for bottom in (library, library[::-1]):
                with self.subTest(fetch=fetch, beside=out, library=bottom):
                    self.assertEqual(lands_out([out, SPHERE], [BLANK, fetch], bottom), [out, found])

    def test_an_untapped_land_first(self):
        # No land out: the Moor, tapped, and the Shrine, two missing colours
        # each: the Shrine, wherever it lies.
        for library in ([MOOR, "Godless Shrine"], ["Godless Shrine", MOOR]):
            with self.subTest(library=library):
                self.assertEqual(mana(played([FLATS, "Swamp"], bottom=library), 1, 2), [1, 2])

    def test_the_colours_of_rocks_and_creatures_are_not_counted(self):
        # Out on T3: the Swamp and the Forest, {W} and {U} missing. In the
        # library a land of the more of them, and, nearer to the bottom, one of
        # fewer. Arcane Signet ({W}, {U}, {B} or {G}; paid on T2) or, for the
        # Forest's {G}, the Birds of Paradise beside them change nothing.
        for fetch, low, found in ((DELTA, "Overgrown Tomb", "Island"), (STRAND, "Breeding Pool", "Hallowed Fountain"),
                                  (CATACOMBS, "Overgrown Tomb", "Temple Garden"),
                                  (HEATH, "Overgrown Tomb", "Temple Garden"),
                                  (FLATS, "Overgrown Tomb", "Godless Shrine"), (PASSAGE, "Swamp", "Island")):
            for card in (SIGNET, BIRDS):
                with self.subTest(fetch=fetch, beside=card):
                    self.assertEqual(lands_out(["Swamp", "Forest", card], [BLANK, BLANK, fetch], [low, found]),
                                     ["Swamp", "Forest", found])

    def test_what_reflecting_pool_really_makes_is_counted(self):
        # T1: Godless Shrine ({W} or {B}). T2: Reflecting Pool (it copies
        # {W}/{B}). T3: Polluted Delta: the lands make {W} and {B}, so Breeding
        # Pool (Forest Island: {U}, {G}, both missing) goes before Indatha
        # Triome (Plains Swamp Forest: one, {G}). Three mana, the Pool now
        # copying {W}, {U}, {B} and {G}.
        stats = played(["Godless Shrine", POOL], [BLANK, BLANK, DELTA], ["Indatha Triome", "Breeding Pool"])
        self.assertEqual((mana(stats, 1, 2), on(stats, 3)), ([1, 2], [(3, 2, 2, 2, 2)]))

    def test_the_seedcore_is_counted_as_making_every_colour(self):
        # The Seedcore and the Citadel ({G}, {W} or {U}) out: no colour is
        # missing, and the Forest costs no life. With the Bastion in its place
        # {B} is: Overgrown Tomb.
        library = ["Overgrown Tomb", "Forest"]
        for first, found in ((SEEDCORE, "Forest"), (BASTION, "Overgrown Tomb")):
            with self.subTest(first=first):
                self.assertEqual(lands_out([first, CITADEL], [BLANK, BLANK, CATACOMBS], library),
                                 [first, CITADEL, found])

    def test_a_fetched_land_enters_by_its_own_rule(self):
        # Each fetch land is the T1 land drop.
        # Indatha Triome and Zagoth Triome: "This land enters tapped."
        # Turbulent Moor: tapped while fewer than three other lands are out.
        # Fabled Passage's basic is tapped with fewer than four lands
        # out. A tapped find makes no mana on T1 and counts as a tapped land
        # drop; Karn's Bastion is T2's draw.
        for fetch, find in ((CATACOMBS, "Indatha Triome"), (DELTA, "Zagoth Triome"), (FLATS, MOOR),
                            (PASSAGE, "Island")):
            with self.subTest(fetch=fetch):
                stats = played([fetch], [BLANK, BASTION], [find])
                self.assertEqual((mana(stats, 1, 2), stats["tapped_land_turns"]), ([0, 2], {1: 1, 2: 0}))
        # The Swamp, the Island, then the Flats, drawn on T3: the Moor finds
        # two other lands out and enters tapped. With the Forest out too, on
        # T4, it enters untapped.
        self.assertEqual((mana(played(["Swamp", "Island"], [BLANK] * 2 + [FLATS], [MOOR]), 1, 2, 3),
                          mana(played(["Swamp", "Island", "Forest"], [BLANK] * 3 + [FLATS], [MOOR]), 3, 4)),
                         ([1, 2, 2], [3, 4]))

    def test_fabled_passage_untaps_its_land_as_the_fourth(self):
        # Three lands out by T3, then the Passage: the Forest is the fourth,
        # untapped: T4 four mana. On T3, the third: tapped, two; T4 three.
        self.assertEqual(mana(played(["Swamp", "Island", "Watery Grave"], [BLANK] * 3 + [PASSAGE], ["Forest"]), 3, 4),
                         [3, 4])
        self.assertEqual(mana(played(["Swamp", "Island"], [BLANK] * 2 + [PASSAGE], ["Forest"]), 3, 4), [2, 3])

    def test_a_fetch_land_against_a_basic(self):
        # Each fetch land and the Swamp; the library's one land is one the
        # fetch can find: Hallowed Fountain (Land — Plains Island, "{T}: Add
        # {W} or {U}"; untapped for 2 life), Godless Shrine (Land — Plains
        # Swamp, {W} or {B}). One of two colours goes first, one of a basic by
        # its own name, and the Passage, whose basic enters tapped, second.
        swamp = (1, 0, 0, 1, 0)
        for fetch, find, first, second in (
                (DELTA, "Island", swamp, 2), (STRAND, "Hallowed Fountain", (1, 1, 1, 0, 0), 2),
                (CATACOMBS, "Forest", (1, 0, 0, 0, 1), 2), (HEATH, "Forest", (1, 0, 0, 0, 1), 2),
                (FLATS, "Godless Shrine", (1, 1, 0, 1, 0), 2), (PASSAGE, "Island", swamp, 1)):
            with self.subTest(fetch=fetch):
                stats = played([fetch, "Swamp"], bottom=[find])
                self.assertEqual((on(stats, 1), mana(stats, 2)), ([first], [second]))


class CastOrderTests(unittest.TestCase):
    """A turn casts, each once and from what the ones before it leave: Sol Ring
    {1}, Arcane Signet {2}, Llanowar Elves {G}, Elves of Deep Shadow {G}, Noble
    Hierarch {G}, Birds of Paradise {G}, Bloom Tender {1}{G}, Glistening
    Sphere {3}. Each game holds two neighbours of that order and the mana for
    one of them. Figures: (mana, white, blue, black, green)."""

    def test_two_neighbours_and_mana_for_one(self):
        two = ["Forest", "Temple Garden"]       # T1 the Garden, {W} or {G}; T2 the Forest
        cases = {
            # T1: the Forest pays Sol Ring, whose {C}{C} pay the Signet, one of
            # any colour. (The Signet first: not payable, no white.)
            (SOL_RING, SIGNET): (["Forest", SOL_RING, SIGNET], [], {1: (2, 1, 1, 1, 1)}),
            # T2: the two lands pay the Signet, whose one pays the Elves, drawn.
            # T3: two lands, the Signet and the Elves. (The Elves first: the
            # Garden left cannot pay the Signet: T2 no black, T3 3.)
            (SIGNET, LLANOWAR): ([*two, SIGNET], [BLANK, LLANOWAR], {2: (2, 1, 1, 1, 2), 3: (4, 2, 1, 1, 4)}),
            # T1: the Forest pays Llanowar Elves. T2: {G}{G}. (Deep Shadow:
            # {G}{B}.)
            (LLANOWAR, DEEP_SHADOW): (["Forest", LLANOWAR, DEEP_SHADOW], [], {1: (1, 0, 0, 0, 1), 2: (2, 0, 0, 0, 2)}),
            # T2: {G}{B}. (The Hierarch: {G}, {W} or {U}, no black.)
            (DEEP_SHADOW, HIERARCH): (["Forest", DEEP_SHADOW, HIERARCH], [], {2: (2, 0, 0, 1, 1)}),
            # T2: {G} and {G}, {W} or {U}. (The Birds: black 1.)
            (HIERARCH, BIRDS): (["Forest", HIERARCH, BIRDS], [], {2: (2, 1, 1, 0, 2)}),
            # T2: the Forest pays the Birds, drawn; the Garden left cannot pay
            # the Tender. T3: two lands and the Birds. (The Tender on T2: its
            # {G}, no blue.)
            (BIRDS, TENDER): ([*two, TENDER], [BLANK, BIRDS], {2: (2, 1, 0, 0, 2), 3: (3, 2, 1, 1, 3)}),
            # T3: the Forest and the Island pay the Tender, the Swamp is left.
            # T4: three lands and its {G}. (The Sphere, all three: white 1.)
            (TENDER, SPHERE): (["Swamp", "Island", "Forest", SPHERE, TENDER], [],
                               {3: (3, 0, 1, 1, 1), 4: (4, 0, 1, 1, 2)}),
        }
        for (first, second), (hand, draws, want) in cases.items():
            for held in (hand, hand[::-1]):
                with self.subTest(first=first, then=second, hand=held):
                    self.assertEqual(on(played(held, draws), *want), list(want.values()))

    def test_the_points_of_three_turns(self):
        # T1: the Garden pays Sol Ring: {C}{C}; no {G} for the creatures. T2:
        # the Garden, the Swamp, {C}{C}: the Garden pays Llanowar Elves; no
        # {G} for the Tender; the Sphere takes {C}{C} and the Swamp, tapped.
        # T3: the Garden, the Swamp, the Forest, {C}{C}, the Sphere's one of
        # any colour and the Elves' {G}, seven: the Tender takes the Forest's
        # {G} and a {C}; five left. T4 (no land): the seven and its {G}.
        game, found = kept(dealt([SPHERE, TENDER, LLANOWAR, SOL_RING, "Forest", "Swamp", "Temple Garden"])), []
        for turn in (1, 2, 3, 4):
            game.play_turn(turn)
            found.append([(len(point.pools[0]), *(
                sum(1 for made in point.pools[0] if made & BIT[colour]) for colour in "WUBG"))
                          for point in game.points])
        self.assertEqual(found, [[(1, 1, 0, 0, 1), (2, 0, 0, 0, 0)],
                                 [(4, 1, 0, 1, 1), (3, 0, 0, 1, 0), (0, 0, 0, 0, 0)],
                                 [(7, 2, 1, 2, 4), (5, 2, 1, 2, 3)],
                                 [(8, 2, 1, 2, 5)]])


class RockAndCreatureTests(unittest.TestCase):
    """Glistening Sphere {3} "This artifact enters tapped." ... "{T}: Add one
    mana of any color."; Llanowar Elves {G} "{T}: Add {G}."; Elves of Deep
    Shadow {G} "{T}: Add {B}. This creature deals 1 damage to you." (life is
    not tracked); Noble Hierarch {G} "{T}: Add {G}, {W}, or {U}."; Birds of
    Paradise {G} "{T}: Add one mana of any color."; Bloom Tender {1}{G}
    "Vivid — {T}: For each color among permanents you control, add one mana of
    that color." """

    def test_glistening_sphere_makes_no_mana_the_turn_it_is_cast(self):
        # The Swamp, the Island and the Forest on T1 to T3 pay it on T3: three
        # mana that turn, no white. From T4 on its one of any colour: Atraxa,
        # {G}{W}{U}{B}, is castable, and it stays untapped.
        stats = played(["Swamp", "Island", "Forest", SPHERE])
        self.assertEqual((on(stats, 1, 2, 3, 4, 5), stats["commander_castable_turn"]),
                         ([(1, 0, 0, 1, 0), (2, 0, 1, 1, 0), (3, 0, 1, 1, 1), (4, 1, 2, 2, 2), (4, 1, 2, 2, 2)], [4]))

    def test_glistening_sphere_adds_nothing_the_turn_it_is_cast_with_a_land_spare(self):
        # Watery Grave ({U} or {B}, untapped for 2 life), the Forest, the
        # Swamp, the Island on T1 to T4; the Sphere drawn on T4: paid with the
        # three basics, the Grave is left, one mana and no white. T5 (no land):
        # the lands and its one: Atraxa then and not on T4.
        stats = played(["Watery Grave", "Swamp", "Island", "Forest"], [BLANK] * 3 + [SPHERE])
        self.assertEqual((on(stats, 4, 5), stats["commander_castable_turn"]),
                         ([(4, 0, 2, 2, 1), (5, 1, 3, 3, 2)], [5]))
        # The point after it is paid for: the Grave's one, nothing of its own.
        game = kept(dealt(["Watery Grave", "Swamp", "Island", "Forest"], [BLANK] * 3 + [SPHERE]))
        for turn in (1, 2, 3, 4):
            game.play_turn(turn)
        self.assertEqual([len(point.pools[0]) for point in game.points], [4, 1])

    def test_each_creature_makes_its_mana_from_the_turn_after_it_is_cast(self):
        # The last land the card costs is played on the turn it is cast: the
        # lands' mana alone that turn, its own beside it on the next (no land
        # then): (mana, white, blue, black, green).
        for creature, lands, cast, after in (
                (LLANOWAR, ["Forest"], (1, 0, 0, 0, 1), (2, 0, 0, 0, 2)),
                (DEEP_SHADOW, ["Forest"], (1, 0, 0, 0, 1), (2, 0, 0, 1, 1)),
                (HIERARCH, ["Forest"], (1, 0, 0, 0, 1), (2, 1, 1, 0, 2)),
                (BIRDS, ["Forest"], (1, 0, 0, 0, 1), (2, 1, 1, 1, 2)),
                (TENDER, ["Swamp", "Forest"], (2, 0, 0, 1, 1), (3, 0, 0, 1, 2))):
            with self.subTest(creature=creature):
                self.assertEqual(on(played([*lands, creature]), len(lands), len(lands) + 1), [cast, after])

    def test_a_creature_is_not_cast_without_its_green_or_a_mana_short(self):
        # The Swamp makes no {G}; the Forest alone is one short of the Tender.
        for creature, land in ((LLANOWAR, "Swamp"), (DEEP_SHADOW, "Swamp"), (HIERARCH, "Swamp"), (BIRDS, "Swamp"),
                               (TENDER, "Forest")):
            with self.subTest(creature=creature):
                self.assertEqual(mana(played([land, creature]), 1, 2, 3), [1, 1, 1])

    def test_bloom_tender_makes_the_colours_of_the_creatures_out(self):
        # Swamp, then Forest: the Tender, alone, is green: {G}. With Elves of
        # Deep Shadow, a green card that makes {B}: the Elves take T2's {G}
        # and the Tender is cast on T3; T4: the lands, the Elves' {B} and the
        # Tender's {G} alone.
        self.assertEqual(on(played(["Forest", "Swamp", TENDER]), 3), [(3, 0, 0, 1, 2)])
        hand = ["Forest", "Swamp", TENDER, DEEP_SHADOW]
        self.assertEqual(on(played(hand), 3, 4), [(3, 0, 0, 2, 1), (4, 0, 0, 2, 2)])
        # Every mana creature of the deck is green, so no game of its cards
        # shows what it reads: with the Elves' card data made black and green,
        # {B}{G}, five mana. Atraxa in the command zone, Arcane Signet and the
        # lands add no colour (a floor: a permanent of another colour that the
        # module does not cast is not read).
        both = {**METADATA, DEEP_SHADOW: {**METADATA[DEEP_SHADOW], "colors": ["B", "G"]}}
        self.assertEqual(on(played(hand, metadata=both), 3, 4), [(3, 0, 0, 2, 1), (5, 0, 0, 3, 2)])


class SpendableManaTests(unittest.TestCase):
    """The turn's record is read at its points: after the land drop (a fetch
    land's find included), and after each rock or mana creature the module
    pays for, from what is left of the turn's pool plus the rock's mana (a
    mana creature, and Glistening Sphere, make none that turn). Card texts:
    Atraxa, Praetors' Voice {G}{W}{U}{B}; Arcane Signet {2}, one mana of the
    commander's colours; Sol Ring {1}, "{T}: Add {C}{C}."; Hallowed Fountain
    {W} or {U}, Godless Shrine {W} or {B}, Watery Grave {U} or {B} (each
    untapped for 2 life, which the module pays).

    No hand of this deck casts Atraxa with mana a rock nets the turn it is
    cast: her cost is all coloured and Sol Ring, the rock that nets mana,
    makes {C}. A test asserts that missing colour; another that Arcane
    Signet casts her the turn it is cast by making the {G} the lands lack."""

    def test_lands_that_pay_for_a_signet_do_not_also_cast_atraxa(self):
        # T3: the Fountain, the Swamp, the Island, no {G}; Arcane Signet,
        # drawn, takes the Island and the Swamp: the Fountain and the Signet's
        # one, 2. Not castable; the total is 3 (not 4). T4 (no land left): the
        # three lands and the Signet, 4 with {G}{W}{U}{B}.
        stats = played(["Hallowed Fountain", "Swamp", "Island"], [BLANK] * 2 + [SIGNET])
        self.assertEqual((mana(stats, 3, 4), [stats["commander_by_turn"][t] for t in (3, 4)]), ([3, 4], [0, 1]))

    def test_sol_ring_raises_the_total_but_makes_no_colour_for_atraxa(self):
        # T3: the same lands; Sol Ring, drawn, takes the Island: the Fountain,
        # the Swamp and {C}{C}, 4. No point has {G}: Atraxa is not castable.
        stats = played(["Hallowed Fountain", "Swamp", "Island"], [BLANK] * 2 + [SOL_RING])
        self.assertEqual((on(stats, 3), stats["commander_by_turn"][3]), ([(4, 1, 2, 1, 0)], 0))

    def test_a_signet_cast_that_turn_makes_the_missing_green(self):
        # T1 to T5: Watery Grave, Hallowed Fountain, Godless Shrine, the
        # Swamp, the Island, no {G}; Arcane Signet, drawn on T5, takes the
        # Island and the Swamp: the three shock lands ({U}{B}, {W}{U}, {W}{B})
        # and the Signet's one, {G} among it: Atraxa is castable on T5, not on
        # T4. The total: 5.
        stats = played(["Watery Grave", "Hallowed Fountain", "Godless Shrine", "Swamp", "Island"],
                       [BLANK] * 4 + [SIGNET])
        self.assertEqual((mana(stats, 5), [stats["commander_by_turn"][t] for t in (4, 5)]), ([5], [0, 1]))

    def test_each_colour_is_taken_at_its_own_highest_point(self):
        # T2: the Swamp, the Island, then Arcane Signet paid with both: {B} and
        # {U} before it, one of W/U/B/G after it: 2 mana, one of each colour.
        self.assertEqual(on(played(["Swamp", "Island", SIGNET]), 2), [(2, 1, 1, 1, 1)])
        # Two Swamps: {B}{B} before it, the other three colours after it.
        self.assertEqual(on(played(["Swamp", "Swamp", SIGNET]), 2), [(2, 1, 1, 2, 1)])

    def test_generic_mana_takes_colourless_mana_before_a_land_that_stands_first(self):
        # T1: the Swamp pays Sol Ring. T2: the Island, Arcane Signet drawn;
        # {B}{U}{C}{C}: its {2} takes {C}{C}, leaving {B}, {U} and the Signet's
        # one: Anguished Unmaking's {1}{W}{B}. ({B} and {U}, which stand first:
        # {C}{C} and the Signet's one do not pay it.)
        deal = ["Swamp", "Island", SOL_RING], [BLANK, SIGNET]
        self.assertEqual((mana(played(*deal), 1, 2), left_pays(sim, "Anguished Unmaking", 2, *deal, metadata=METADATA)),
                         ([2, 4], True))

    def test_generic_mana_takes_one_colour_in_the_order_wubrg(self):
        # The Swamp, then the Island; Sol Ring, drawn on T2, takes the Island's
        # {U}: {B}{C}{C} pays Phyresis Outbreak {2}{B}, not Flux Channeler
        # {2}{U}. (The Swamp, which stands first: the other way round.)
        got = {spell: left_pays(sim, spell, 2, ["Swamp", "Island"], [BLANK, SOL_RING], metadata=METADATA)
               for spell in ("Phyresis Outbreak", "Flux Channeler")}
        self.assertEqual(got, {"Phyresis Outbreak": True, "Flux Channeler": False})


class SeedcoreTests(unittest.TestCase):
    """The Seedcore: "{T}: Add {C}." and "{T}: Add one mana of any color. Spend
    this mana only to cast Phyrexian creature spells." For any other spell its
    mana is colourless, so it pays generic right after {C}, before mana of one
    colour (owner decision 9, 2026-12-28; until then after it)."""

    def test_atraxa_takes_the_one_colour_the_lands_lack(self):
        # Atraxa, Praetors' Voice {G}{W}{U}{B}, Legendary Creature — Phyrexian
        # Angel Horror. T1 to T4: the Seedcore, the Swamp, the Island, the
        # Forest: its {W}. It counts in each colour figure.
        stats = played([SEEDCORE, "Island", "Swamp", "Forest"])
        self.assertEqual((stats["commander_castable_turn"], on(stats, 3, 4)),
                         ([4], [(3, 1, 2, 2, 1), (4, 1, 2, 2, 2)]))

    def test_with_two_colours_missing_atraxa_is_never_castable(self):
        # Underground River ({U} or {B}), the Swamp, the Island and the
        # Seedcore: {W} and {G} are missing, and it makes one of them.
        self.assertEqual(played([SEEDCORE, "Island", "Swamp", "Underground River"])["commander_castable_turn"], [])

    def test_reflecting_pool_beside_it_makes_the_second(self):
        # T1: the Seedcore. T2: the Pool, any colour. T3 the Swamp, T4 the
        # Island: Atraxa, two of whose colours the first two pay. The Pool's
        # mana is free of the restriction: it pays the {G} of Fauna Shaman
        # {1}{G}, no Phyrexian.
        stats = played([SEEDCORE, POOL, "Island", "Swamp"])
        self.assertEqual((stats["commander_castable_turn"], on(stats, 2, 3, 4)),
                         ([4], [(2, 2, 2, 2, 2), (3, 2, 2, 3, 2), (4, 2, 3, 3, 2)]))
        self.assertEqual(castable([SEEDCORE, POOL, "Fauna Shaman"], 1, 2), [0, 1])

    def test_which_spells_in_the_hand_its_colour_pays_for(self):
        # T1: the Seedcore. T2: the Island. A colour the Island lacks is there
        # for a Phyrexian creature: Blightbelly Rat {1}{B}, Skrelv, Defector
        # Mite {W} (a Legendary Artifact Creature) and Glistener Elf {G}; not
        # for Grateful Apparition {1}{W}, a Spirit, Fauna Shaman {1}{G}, an Elf
        # Shaman, Skrelv's Hive {1}{W}, an enchantment, or Night's Whisper
        # {1}{B}, a sorcery. {1}{U}, Experimental Augury's, it pays for any.
        for spell, want in (("Blightbelly Rat", [0, 1]), ("Skrelv, Defector Mite", [1, 1]), ("Glistener Elf", [1, 1]),
                            ("Grateful Apparition", [0, 0]), ("Fauna Shaman", [0, 0]), ("Skrelv's Hive", [0, 0]),
                            ("Night's Whisper", [0, 0]), ("Experimental Augury", [0, 1])):
            with self.subTest(spell=spell):
                self.assertEqual(castable([SEEDCORE, "Island", spell], 1, 2), want)

    def test_it_makes_one_mana_of_a_phyrexian_creatures_colours(self):
        # Phyrexian Crusader {1}{B}{B}. The Swamp, the Island, the Seedcore: two
        # {B} and {1} on T3. The Island, the Forest, the Seedcore: one {B}.
        for basic, want in (("Swamp", 1), ("Forest", 0)):
            with self.subTest(beside=basic):
                self.assertEqual(castable([SEEDCORE, "Island", basic, "Phyrexian Crusader"], 3), [want])

    def test_no_mana_creature_is_paid_with_its_colour(self):
        # Llanowar Elves {G}, an Elf Druid: never cast off it, while Sol Ring's
        # {1} is: T1 {C}{C}, T2 three.
        self.assertEqual(mana(played([SEEDCORE, LLANOWAR]), 1, 2, 3), [1, 1, 1])
        self.assertEqual(mana(played([SEEDCORE, SOL_RING]), 1, 2), [2, 3])

    def test_what_a_payment_with_it_leaves(self):
        # T1 to T4: the Seedcore, Breeding Pool, the Island, Karn's Bastion.
        # Arcane Signet, drawn on T4, takes the {C} and the Seedcore's: the two
        # others and the Signet's one are left. T5: Glistening Sphere, drawn,
        # takes the {C}, the Seedcore's and the Island's {U}: Breeding Pool and
        # the Signet's are. (mana, white, blue, black, green) at each point.
        game, found = kept(dealt(["Breeding Pool", "Island", SEEDCORE, BASTION], [BLANK] * 3 + [SIGNET, SPHERE])), []
        for turn in range(1, 6):
            game.play_turn(turn)
            found.append([(len(point.pools[0]), *(
                sum(1 for made in point.pools[0] if made & BIT[colour]) for colour in "WUBG"))
                          for point in game.points])
        self.assertEqual(found[3:], [[(4, 1, 3, 1, 2), (3, 1, 3, 1, 2)], [(5, 2, 4, 2, 3), (2, 1, 2, 1, 2)]])

    def test_it_pays_generic_mana_while_two_basics_could(self):
        # T1 to T5: the Seedcore, Yavimaya Coast and Breeding Pool ({G} or {U}
        # each), the Island, the Forest. T4: one mana of {W} or {B}, the
        # Seedcore's: no Atraxa. T5: Arcane Signet drawn, no {C}: the Seedcore,
        # colourless for an artifact, and the Island pay it. The Coast, the
        # Pool, the Forest and the Signet are left, one mana of {W} or {B}: no
        # Atraxa. T6: all five lands and the Signet, 6: the Seedcore and the
        # Signet make {W}{B}. (Known limit: the Island and the Forest could
        # have paid the Signet and left the Seedcore to Atraxa on T5; no
        # payment looks ahead.)
        stats = played(["Yavimaya Coast", "Breeding Pool", "Island", "Forest", SEEDCORE], [BLANK] * 4 + [SIGNET])
        self.assertEqual((mana(stats, 1, 2, 3, 4, 5, 6), [stats["commander_by_turn"][t] for t in (4, 5, 6)]),
                         ([1, 2, 3, 4, 5, 6], [0, 0, 1]))

    def test_it_pays_generic_and_keeps_green_for_a_mana_creature(self):
        # T1: the Seedcore, which pays for no Llanowar Elves. T2: the Forest,
        # and Sol Ring, drawn: the Seedcore pays its {1}, leaving {G} and
        # {C}{C}, 3. {G} pays the Elves. T3: two lands, Sol Ring's two and the
        # Elves, 5; {G} from the lands and the Elves. (The {G} spent on Sol
        # Ring: no creature, 4.)
        stats = played(["Forest", SEEDCORE, LLANOWAR, DEEP_SHADOW, HIERARCH], [BLANK, SOL_RING])
        self.assertEqual((mana(stats, 1, 2), on(stats, 3)), ([1, 3], [(5, 1, 1, 1, 3)]))

    def test_it_pays_a_phyrexian_creatures_colour_not_its_generic(self):
        # Vishgraz, the Doomhive {2}{W}{B}{G}, a Phyrexian creature. T1 to T5:
        # the Seedcore, the Swamp, the Island, the Forest, Karn's Bastion
        # ({C}). Only the Seedcore makes {W}: with the Swamp and the Forest it
        # pays the coloured symbols, and the Island and the Bastion pay {2}.
        # (Generic paid first: the Bastion and the Seedcore, no {W}.) Anguished
        # Unmaking {1}{W}{B}, an instant, has no {W}.
        got = {spell: castable(["Swamp", "Island", "Forest", SEEDCORE, BASTION, spell], 4, 5)
               for spell in ("Vishgraz, the Doomhive", "Anguished Unmaking")}
        self.assertEqual(got, {"Vishgraz, the Doomhive": [0, 1], "Anguished Unmaking": [0, 0]})

    def beside(self, land):
        """Which of Flux Channeler {2}{U} and Bloated Contaminator {2}{G}, a
        Phyrexian creature, turn 3 still pays for once Sol Ring, drawn, is
        cast, with the Seedcore played before ``land`` and after it. One land is
        no hand to keep: of the third seven, the same cards, Wurmquake {4}{G}{G}
        goes to the bottom."""
        return {(spell, first): left_pays(sim, spell, 3, [first, "Wurmquake"], [BLANK, second, SOL_RING],
                                          metadata=METADATA)
                for spell in ("Flux Channeler", "Bloated Contaminator")
                for first, second in ((land, SEEDCORE), (SEEDCORE, land))}

    def test_it_pays_generic_before_mana_of_one_colour(self):
        # Sol Ring takes the Seedcore's mana, colourless for an artifact,
        # whichever was played first: the Island's {U} and {C}{C} pay the
        # Channeler. No {G} is left for the Contaminator (known limit: the
        # Island could have paid Sol Ring; no payment looks ahead).
        self.assertEqual(self.beside("Island"), {
            ("Flux Channeler", "Island"): True, ("Flux Channeler", SEEDCORE): True,
            ("Bloated Contaminator", "Island"): False, ("Bloated Contaminator", SEEDCORE): False})

    def test_it_pays_generic_after_a_colourless_land(self):
        # Sol Ring takes the {C} of Karn's Bastion, whichever was played first:
        # the Seedcore and {C}{C} pay the Contaminator, not the Channeler.
        self.assertEqual(self.beside(BASTION), {
            ("Flux Channeler", BASTION): False, ("Flux Channeler", SEEDCORE): False,
            ("Bloated Contaminator", BASTION): True, ("Bloated Contaminator", SEEDCORE): True})

    def test_it_pays_generic_before_wider_mana(self):
        # Sol Ring takes the Seedcore: Breeding Pool ({G} or {U}) and {C}{C}
        # pay either spell. (The Pool spent: no {U} for the Channeler.) So does
        # Reflecting Pool, which copies the Seedcore's colours without the
        # restriction.
        for land in ("Breeding Pool", POOL):
            with self.subTest(land=land):
                self.assertEqual(self.beside(land), {
                    ("Flux Channeler", land): True, ("Flux Channeler", SEEDCORE): True,
                    ("Bloated Contaminator", land): True, ("Bloated Contaminator", SEEDCORE): True})


class MulliganTests(unittest.TestCase):
    """The sources are the lands and, where the hand can cast them, the three
    rocks and the five mana creatures. The first mulligan is free, the second
    bottoms one card; the same seven is dealt each time where nothing else is
    said."""

    def test_which_cards_keep_a_hand_with_one_land(self):
        # A land pays {1} or {G}: a Swamp casts Sol Ring, and none of the
        # creatures; a Forest the creatures of {G}, not Bloom Tender {1}{G}.
        for land, card, taken in (
                ("Swamp", SOL_RING, 0), ("Swamp", SIGNET, 2), ("Swamp", SPHERE, 2), ("Swamp", LLANOWAR, 2),
                ("Swamp", BIRDS, 2), ("Forest", LLANOWAR, 0), ("Forest", DEEP_SHADOW, 0), ("Forest", HIERARCH, 0),
                ("Forest", BIRDS, 0), ("Forest", TENDER, 2), ("Swamp", "Swamp", 0), ("Swamp", AGADEEM, 0),
                ("Forest", "Fauna Shaman", 2), ("Swamp", "Lightning Greaves", 2), ("Swamp", BLANK, 2)):
            with self.subTest(land=land, card=card):
                self.assertEqual(mulligans(played([land, card])), taken)

    def test_sources_the_hand_cannot_cast_do_not_keep_it(self):
        # Two creatures that ask for {G}, beside a Swamp: mulliganed twice, one
        # mana all game. With no land: none.
        for lands, made in ((["Swamp"], [1, 1]), ([], [0, 0])):
            with self.subTest(lands=lands):
                stats = played([*lands, LLANOWAR, TENDER])
                self.assertEqual((mulligans(stats), dict(stats["hand_land_counts"]), mana(stats, 1, 10)),
                                 (2, {len(lands): 1}, made))

    def test_a_hand_of_more_than_five_lands_goes_back(self):
        # The third hand gives up one of its lands.
        for lands, taken, kept_lands in ((5, 0, 5), (6, 2, 6), (7, 2, 6)):
            with self.subTest(lands=lands):
                stats = played(["Swamp"] * lands)
                self.assertEqual((mulligans(stats), dict(stats["hand_land_counts"])), (taken, {kept_lands: 1}))

    def test_a_paid_mulligan_keeps_a_source_the_hand_can_cast_over_a_blank(self):
        # Two sevens of blanks go back. The third holds the card, blanks (mana
        # value 0) and the lands that pay for it: a blank goes to the bottom.
        # With one land fewer the card goes, whatever its mana value.
        blanks = [BLANK] * 21
        for card, lands in ((SOL_RING, ["Swamp"]), (SIGNET, ["Swamp", "Swamp"]), (SPHERE, ["Swamp"] * 3),
                            (LLANOWAR, ["Forest"]), (DEEP_SHADOW, ["Forest"]), (HIERARCH, ["Forest"]),
                            (BIRDS, ["Forest"]), (TENDER, ["Swamp", "Forest"])):
            for held, bottom in ((lands, BLANK), (lands[1:], card)):
                with self.subTest(card=card, lands=held):
                    seven = [*held, card, *[BLANK] * (6 - len(held))]
                    self.assertEqual(kept(blanks, blanks, [BLANK] * 14 + seven).library[0], bottom)

    def test_which_card_a_paid_mulligan_puts_on_the_bottom(self):
        # Two sevens of blanks go back; the third, in the order it is drawn:
        blanks = [BLANK] * 21
        for seven, bottom in (
                # A card that is no source, whatever its mana value; of two the
                # dearer.
                (["Swamp", "Island", "Forest", TENDER, SPHERE, SOL_RING, "Swan Song"], "Swan Song"),
                (["Swamp", "Island", "Swan Song", "Wurmquake", SPHERE, SOL_RING, LLANOWAR], "Wurmquake"),
                # All sources, four lands or fewer: the dearest other source,
                # the first drawn among equals.
                (["Swamp", "Island", "Forest", TENDER, SPHERE, SOL_RING, LLANOWAR], SPHERE),
                (["Swamp", "Island", "Forest", "Overgrown Tomb", LLANOWAR, BIRDS, TENDER], TENDER),
                (["Swamp", "Island", "Forest", "Overgrown Tomb", LLANOWAR, BIRDS, HIERARCH], LLANOWAR),
                # Five lands: a real land before Agadeem's Awakening, and of
                # those the one the land drop takes last on an empty
                # battlefield, where the Pool, which copies nothing yet, counts
                # as untapped here: the Citadel, tapped; the Moor, tapped, of
                # two colours; the Delta, with nothing to find; the Pool; the
                # Forest, by name.
                (["Swamp", "Island", AGADEEM, CITADEL, POOL, LLANOWAR, BIRDS], CITADEL),
                (["Swamp", "Island", MOOR, CITADEL, POOL, LLANOWAR, BIRDS], MOOR),
                (["Swamp", POOL, BASTION, DELTA, "Brushland", LLANOWAR, BIRDS], DELTA),
                (["Swamp", POOL, BASTION, "Forest", "Brushland", LLANOWAR, BIRDS], POOL),
                (["Swamp", AGADEEM, "Island", "Forest", "Brushland", LLANOWAR, BIRDS], "Forest")):
            with self.subTest(seven=seven):
                game = kept(blanks, blanks, [BLANK] * 14 + seven[::-1])
                self.assertEqual((game.library[0], sorted([*game.hand, bottom])), (bottom, sorted(seven)))


class CastableTests(unittest.TestCase):
    def test_which_cards_in_the_hand_count(self):
        # As many lands as the card costs, all of the colour it asks for:
        # payable on that turn. A rock and a mana creature are cast then and
        # gone the turn after. Agadeem's Awakening {X}{B}{B}{B}, played as a
        # land once the Swamps are, counts by its spell half, and Expansion
        # Algorithm {X}{U}{U} for {X} = 0 (kept).
        for card, land, cost, want in (
                (SOL_RING, "Forest", 1, [1, 0]), (SIGNET, "Forest", 2, [1, 0]), (SPHERE, "Forest", 3, [1, 0]),
                (LLANOWAR, "Forest", 1, [1, 0]), (DEEP_SHADOW, "Forest", 1, [1, 0]), (HIERARCH, "Forest", 1, [1, 0]),
                (BIRDS, "Forest", 1, [1, 0]), (TENDER, "Forest", 2, [1, 0]), (AGADEEM, "Swamp", 3, [1, 1]),
                ("Fauna Shaman", "Forest", 2, [1, 1]), ("Expansion Algorithm", "Island", 2, [1, 1])):
            with self.subTest(card=card):
                self.assertEqual(castable([land] * (cost + 1) + [card], cost, cost + 1), want)


class CompositionTests(unittest.TestCase):
    def test_the_deck_as_published(self):
        # data/commanders/creeping-corruption/deck.json: 37 lands (Agadeem's
        # Awakening among them), three rocks and 59 spells, the five mana
        # creatures among them. No game reads where a card is counted.
        deck = json.loads((ROOT / "data" / "commanders" / "creeping-corruption" / "deck.json").read_text())
        found = sim.ENGINE.classify_cards(sim.ENGINE.build_decklist(deck), METADATA)
        self.assertEqual({kind: len(names) for kind, names in found.items()}, {"lands": 37, "rocks": 3, "spells": 59})
        self.assertEqual(sorted(found["rocks"]), sorted([SOL_RING, SIGNET, SPHERE]))
        self.assertLessEqual({LLANOWAR, DEEP_SHADOW, HIERARCH, BIRDS, TENDER}, {*found["spells"]})
        self.assertIn(AGADEEM, found["lands"])


class CommanderTurnTests(unittest.TestCase):
    """commander_castable_turn: for each game in which Atraxa, {G}{W}{U}{B},
    is payable on one of the ten turns, the first such turn; a game in which
    she never is adds nothing."""

    LANDS = ["Hallowed Fountain", "Swamp", "Island"]   # turns 1 to 3: {W} or {U}, {B}, {U}; no {G}

    def test_a_game_records_the_first_turn_atraxa_is_payable(self):
        # T4 adds the Island: {U}, {W} (the Fountain), {G} (the Forest) and
        # {B}. She stays payable on T5 to T10: one entry all the same.
        stats = played(self.LANDS + ["Forest"])
        self.assertEqual((stats["commander_castable_turn"], list(stats["commander_by_turn"].values())),
                         ([4], [0, 0, 0, 1, 1, 1, 1, 1, 1, 1]))

    def test_a_game_that_never_pays_for_atraxa_records_no_turn(self):
        # No land or other card of the game makes {G}.
        self.assertEqual(played(self.LANDS)["commander_castable_turn"], [])

    def test_she_is_never_cast(self):
        # Castable on T4, and no payment for her: the points of T4 and T5 are
        # the four lands' alone.
        game, found = kept(dealt(self.LANDS + ["Forest"])), []
        for turn in range(1, 6):
            game.play_turn(turn)
            found.append([len(point.pools[0]) for point in game.points])
        self.assertEqual(found, [[1], [2], [3], [4], [4]])

    def test_merged_chunks_keep_each_games_turn_in_chunk_order(self):
        # No fixed game reaches the merge: a run is one chunk. The Forest
        # drawn on turn 5, never, and in the opening hand.
        chunks = [played(self.LANDS, [BLANK] * 4 + ["Forest"]), played(self.LANDS), played(self.LANDS + ["Forest"])]
        self.assertEqual(sim.ENGINE.merge_stats(chunks)["commander_castable_turn"], [5, 4])


if __name__ == "__main__":
    unittest.main()
