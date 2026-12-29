"""scripts/mana_simulation_creeping_corruption.py through its simulation run.

Expected values are worked by hand from the card texts and costs
(data/card-metadata.json, 2026-11-30 and 2026-12-21), quoted in each class,
and from the readings the module's docstring states. The rules the module
plays (scripts/mana_engine_lib.py):

- The land drop: 10 for a land that would enter untapped, 5 for a fetch land
  and 2 for each colour the land would make; the highest goes, among equals
  the later name. So a basic goes before The Seedcore, and of the deck's
  three basics the Swamp first, then the Island, then the Forest.
- A fetch land finds the land that makes the most colours the lands out lack,
  then the most colours, then the one nearest to the library's bottom.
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
import json
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.mana_engine_lib import BIT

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
    return patch.object(sim.random, "shuffle",
                        lambda cards: cards.__setitem__(slice(None), left.pop(0) if left[1:] else left[0]))


def played(hand, draws=(), bottom=(), metadata=METADATA):
    """The record of one game dealt so."""
    order = dealt(hand, draws, bottom)
    with shuffled_to(order):
        return sim.run_simulation(list(order), metadata, 1)


def kept(*orders):
    """The game, its opening hand kept, that these shuffles deal: its lands in
    the order they came out, its turn's points and its library are in no
    figure of the record."""
    with shuffled_to(*orders):
        return sim.commander_mulligan(list(orders[-1]), METADATA, {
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
        self.assertEqual(sim.parse_mana_cost("{1}{W/U}")["total"], 2)   # a game reads only whether it is zero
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
        # other land out it ranks as a land of no colour (10), under a basic
        # (12) and over Path of Ancestry (tapped, 8); with Inkmoth Nexus and
        # The Seedcore ({C}, 10) the later name goes first.
        for hand, want in (
                # The Swamp; then the Pool copies {B}.
                ([POOL, "Swamp"], [(1, 0, 0, 1, 0), (2, 0, 0, 2, 0)]),
                # The Pool (nothing); Path enters tapped and the Pool copies it.
                ([POOL, "Path of Ancestry"], [(0, 0, 0, 0, 0), (1, 1, 1, 1, 1)]),
                # Inkmoth Nexus: "{T}: Add {C}."; the Pool copies {C}.
                ([POOL, NEXUS], [(0, 0, 0, 0, 0), (2, 0, 0, 0, 0)]),
                # The Seedcore ({C}); then the Pool makes any of W/U/B/G.
                ([POOL, SEEDCORE], [(1, 0, 0, 0, 0), (2, 1, 1, 1, 1)]),
                # Sol Ring ({1}) cannot be paid by a Pool alone.
                ([POOL, SOL_RING], [(0, 0, 0, 0, 0), (0, 0, 0, 0, 0)])):
            with self.subTest(hand=hand):
                self.assertEqual(on(played(hand), 1, 2), want)

    def test_turbulent_moor_enters_untapped_from_the_third_land(self):
        # Kept: "This land enters tapped unless your opponents control eight or
        # more lands." is read as two other lands out. T1: the Swamp (12; the
        # Moor, tapped, 4). T2: the Moor, tapped. T3: both, {W} or {B} from it.
        stats = played([MOOR, "Swamp"])
        self.assertEqual((on(stats, 1, 2, 3), stats["tapped_land_turns"]),
                         ([(1, 0, 0, 1, 0), (1, 0, 0, 1, 0), (2, 1, 0, 2, 0)], {1: 0, 2: 1}))
        # Drawn on T3, beside the Swamp and the Island: untapped.
        self.assertEqual(on(played(["Swamp", "Island"], [BLANK, BLANK, MOOR]), 3), [(3, 1, 1, 2, 0)])

    def test_agadeem_always_enters_tapped(self):
        # Kept: "As this land enters, you may pay 3 life. If you don't, it
        # enters tapped. {T}: Add {B}.": never paid. Tapped on T1 and T2 beside
        # nothing else, mana from the turn after.
        stats = played([AGADEEM, AGADEEM])
        self.assertEqual((on(stats, 1, 2, 3), stats["tapped_land_turns"]),
                         ([(0, 0, 0, 0, 0), (1, 0, 0, 1, 0), (2, 0, 0, 2, 0)], {1: 1, 2: 1}))

    def test_a_land_with_no_entry_stops_the_run_before_it_is_drawn(self):
        # A made-up land at the bottom of the library, which no draw reaches.
        # The run stops on it all the same, naming the card and the module.
        # (Every land of the deck is played through the run by the mana-table
        # guard, tests/test_mana_simulation_tables.py.)
        probe = {**METADATA, "Probe Land": {"type_line": "Land", "mana_cost": "", "cmc": 0.0,
                                            "oracle_text": "{T}: Add {C}.", "colors": []}}
        with self.assertRaisesRegex(ValueError, "mana_simulation_creeping_corruption.*Probe Land"):
            played(["Swamp"] * 3, bottom=["Probe Land"], metadata=probe)

    def test_colourless_lands_still_read(self):
        # Karn's Bastion, Inkmoth Nexus and The Seedcore: "{T}: Add {C}." (The
        # Seedcore's any colour is for Phyrexian creature spells only: the
        # colour figures do not count it.)
        self.assertEqual(on(played([BASTION, NEXUS, SEEDCORE]), 1, 2, 3),
                         [(1, 0, 0, 0, 0), (2, 0, 0, 0, 0), (3, 0, 0, 0, 0)])


class LandDropTests(unittest.TestCase):
    """The ranks (module docstring above): 18 an untapped land of four
    colours; 16 Reflecting Pool making three; 15 a fetch land; 14, 12 and 10 an
    untapped land of two colours, of one and of none; 8, 6, 4 and 2 a tapped
    land of four, three, two colours and of one."""

    def test_each_rank_goes_before_the_next(self):
        # Blooming Marsh, "This land enters tapped unless you control two or
        # fewer other lands.", drawn on T4, and Agadeem on T5. The Delta finds
        # Breeding Pool. T1 to T5 one mana more each, T6 to T9 a tapped land
        # each: T10 (no land) nine lands.
        hand = ["Command Tower", DELTA, "Watery Grave", "Swamp", BASTION]
        draws = ["Path of Ancestry", CITADEL, BLANK, "Blooming Marsh", AGADEEM]
        for held in (hand, hand[::-1]):
            with self.subTest(hand=held):
                self.assertEqual(lands_out(held, draws, ["Breeding Pool"]),
                                 ["Command Tower", "Breeding Pool", "Watery Grave", "Swamp", BASTION,
                                  "Path of Ancestry", CITADEL, "Blooming Marsh", AGADEEM])
                self.assertEqual(mana(played(held, draws, ["Breeding Pool"]), *range(1, 11)),
                                 [1, 2, 3, 4, 5, 5, 6, 7, 8, 9])

    def test_reflecting_pool_ranks_by_what_it_would_make(self):
        # T1: the Heath (15; the Pool alone, 10) finds Indatha Triome, {W},
        # {B} or {G}: the Pool, 16, goes before the Catacombs, 15, on T2, and
        # after City of Brass, 18, drawn.
        triomes = ["Indatha Triome", "Zagoth Triome"]
        self.assertEqual(lands_out([POOL, CATACOMBS, HEATH], bottom=triomes), ["Indatha Triome", POOL, "Zagoth Triome"])
        self.assertEqual(lands_out([POOL, CATACOMBS, HEATH], [BLANK, "City of Brass"], triomes),
                         ["Indatha Triome", "City of Brass", POOL, "Zagoth Triome"])

    def test_the_later_name_goes_first_among_equals(self):
        for hand, draws, bottom, want in (
                # Four colours: the Pool copies the Orchard from T2 on.
                (["City of Brass", "Command Tower", "Exotic Orchard", POOL], [], [],
                 ["Exotic Orchard", POOL, "Command Tower", "City of Brass"]),
                (["Exotic Orchard", "Exotic Orchard", POOL], [], [], ["Exotic Orchard", POOL, "Exotic Orchard"]),
                # Fetch lands: the Heath's find lacks {U}{B}, the Catacombs'
                # {B}, and the Passage has a basic left.
                ([PASSAGE, STRAND, FLATS, DELTA, CATACOMBS, HEATH], [],
                 ["Temple Garden", "Forest", "Breeding Pool", "Godless Shrine", "Hallowed Fountain", "Island"],
                 ["Temple Garden", "Breeding Pool", "Godless Shrine", "Hallowed Fountain", "Island", "Forest"]),
                # Two colours: the Moor, untapped once two lands are out; the
                # Thicket tapped (4) once three are.
                (["Razorverge Thicket", MOOR, "Underground River", "Watery Grave", "Yavimaya Coast"],
                 ["Temple Garden", "Overgrown Tomb", "Llanowar Wastes", "Hallowed Fountain", "Godless Shrine"], [],
                 ["Yavimaya Coast", "Watery Grave", "Underground River", MOOR, "Temple Garden", "Overgrown Tomb",
                  "Llanowar Wastes", "Hallowed Fountain", "Godless Shrine", "Razorverge Thicket"]),
                (["Blooming Marsh", "Botanical Sanctum", "Caves of Koilos", "Darkslick Shores", "Godless Shrine"],
                 ["Brushland", "Breeding Pool"], [],
                 ["Godless Shrine", "Darkslick Shores", "Caves of Koilos", "Brushland", "Breeding Pool",
                  "Botanical Sanctum", "Blooming Marsh"]),
                # The lands of two colours tapped from the fourth on, untapped.
                (["Blooming Marsh", "Botanical Sanctum", "Breeding Pool"], [], [],
                 ["Breeding Pool", "Botanical Sanctum", "Blooming Marsh"]),
                (["Overgrown Tomb", "Razorverge Thicket"], [], [], ["Razorverge Thicket", "Overgrown Tomb"]),
                (["Forest", "Island", "Swamp"], [], [], ["Swamp", "Island", "Forest"]),
                # No colour: the Pool, then the Seedcore; beside it the Pool
                # makes four.
                ([NEXUS, BASTION, SEEDCORE], [], [], [SEEDCORE, BASTION, NEXUS]),
                ([NEXUS, BASTION, POOL], [], [], [POOL, BASTION, NEXUS]),
                ([POOL, SEEDCORE, "Command Tower"], [], [], ["Command Tower", POOL, SEEDCORE]),
                ([POOL, SEEDCORE], [], [], [SEEDCORE, POOL]),
                # Three colours, tapped.
                (["Indatha Triome", CITADEL, "Zagoth Triome"], [], [], ["Zagoth Triome", CITADEL, "Indatha Triome"]),
                # Two colours, tapped: beside the Path, one land, the Moor.
                (["Path of Ancestry", MOOR, AGADEEM], [], [], ["Path of Ancestry", MOOR, AGADEEM])):
            with self.subTest(hand=hand):
                self.assertEqual(lands_out(hand, draws, bottom), want)

    def test_a_fetch_land_is_played_before_an_untapped_dual(self):
        # Flooded Strand and Watery Grave (Land — Island Swamp; "As this land
        # enters, you may pay 2 life. If you don't, it enters tapped."); the
        # library's one land is an Island. The fetch ranks first, though the
        # Grave's name is the later: T1 the Island alone, T2 the Grave too.
        self.assertEqual(on(played([STRAND, "Watery Grave"], bottom=["Island"]), 1, 2),
                         [(1, 0, 1, 0, 0), (2, 0, 2, 1, 0)])

    def test_the_place_of_each_fetch_land(self):
        # On T1, 15 each: of any two the later name, and each before Yavimaya
        # Coast, the latest name among the untapped lands of two colours (14).
        # On T2, two of them held and Indatha or Zagoth Triome found: after
        # Reflecting Pool making three colours (16). The Passage finds basics
        # alone, so the Pool makes one (12) and goes after it.
        library = ["Island", "Swamp", "Forest", "Hallowed Fountain"]

        def held_after(turns, hand, bottom):
            game = kept(dealt(hand, bottom=bottom))
            for turn in range(1, turns + 1):
                game.play_turn(turn)
            return [card for card in game.hand if card != BLANK]
        for first, later in ((HEATH, (CATACOMBS, DELTA, FLATS, STRAND, PASSAGE, "Yavimaya Coast")),
                             (CATACOMBS, (DELTA, FLATS, STRAND, PASSAGE, "Yavimaya Coast")),
                             (DELTA, (FLATS, STRAND, PASSAGE, "Yavimaya Coast")),
                             (FLATS, (STRAND, PASSAGE, "Yavimaya Coast")), (STRAND, (PASSAGE, "Yavimaya Coast")),
                             (PASSAGE, ("Yavimaya Coast",))):
            for then in later:
                with self.subTest(first=first, then=then):
                    self.assertEqual(held_after(1, [then, first], library), [then])
        for fetch, triome, held in ((HEATH, "Indatha Triome", HEATH), (CATACOMBS, "Indatha Triome", CATACOMBS),
                                    (DELTA, "Zagoth Triome", DELTA), (FLATS, "Indatha Triome", FLATS),
                                    (STRAND, "Indatha Triome", STRAND), (PASSAGE, "Indatha Triome", POOL)):
            with self.subTest(fetch, beside=POOL):
                self.assertEqual(held_after(2, [fetch, fetch, POOL], [triome, *library]), [held])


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
        # T1: the Flats go, no Plains or Swamp in the library. T2: the Swamp.
        stats = played([FLATS, "Swamp"], bottom=["Forest"])
        self.assertEqual((mana(stats, 1, 2, 3), stats["tapped_land_turns"]), ([0, 1, 1], {1: 0, 2: 0}))

    def test_it_finds_the_most_missing_colours_then_the_most_colours(self):
        # T1: a land; T2: the fetch land, drawn. ``library`` from the bottom
        # up. What the land out lacks, and what is found:
        tower, triome = "Command Tower", "Zagoth Triome"
        fountain, grave, tomb, breeding = "Hallowed Fountain", "Watery Grave", "Overgrown Tomb", "Breeding Pool"
        garden, shrine = "Temple Garden", "Godless Shrine"
        for fetch, out, library, found in (
                # {W}: the Fountain alone makes it.
                (DELTA, triome, ["Swamp", grave, fountain], fountain),
                # {U}{B}: the Grave makes both.
                (DELTA, garden, ["Island", breeding, grave], grave),
                # The Grave gone: one of them each; Breeding Pool, two colours.
                (DELTA, garden, ["Swamp", breeding], breeding),
                # Nothing: the most colours, though the Triome enters tapped.
                (DELTA, tower, ["Island", breeding, triome], triome),
                # {W}.
                (STRAND, triome, ["Island", breeding, shrine], shrine),
                # {W}{U}: both; one each: the nearest to the bottom.
                (STRAND, tomb, ["Island", shrine, fountain], fountain),
                (STRAND, tomb, ["Island", shrine, breeding], shrine),
                (STRAND, tomb, ["Island", breeding, shrine], breeding),
                (STRAND, tower, ["Island", breeding], breeding),
                # {B}: the Swamp, before a dual that makes no {B}.
                (CATACOMBS, CITADEL, ["Forest", breeding, "Swamp"], "Swamp"),
                # {B}{G}: both; one each: the Grave, two colours.
                (CATACOMBS, fountain, ["Forest", breeding, tomb], tomb),
                (CATACOMBS, fountain, ["Swamp", grave, garden], grave),
                (CATACOMBS, tower, ["Swamp", garden], garden),
                # {W}: the Moor, though it enters tapped.
                (HEATH, triome, ["Forest", breeding, MOOR], MOOR),
                # {W}{G}.
                (HEATH, grave, ["Forest", shrine, garden], garden),
                (HEATH, grave, ["Forest", breeding, fountain], breeding),
                (HEATH, tower, ["Forest", shrine], shrine),
                # {B}.
                (FLATS, CITADEL, [garden, fountain, "Swamp"], "Swamp"),
                # {W}{B}: the Moor, both; the Fountain and the Tomb one each.
                (FLATS, breeding, ["Swamp", fountain, MOOR], MOOR),
                (FLATS, breeding, ["Swamp", fountain, tomb], fountain),
                (FLATS, tower, ["Swamp", grave], grave),
                # {B}; {B}{G}: one each, the nearest to the bottom.
                (PASSAGE, CITADEL, ["Island", "Forest", "Swamp"], "Swamp"),
                (PASSAGE, fountain, ["Island", "Forest", "Swamp"], "Forest"),
                (PASSAGE, fountain, ["Island", "Swamp"], "Swamp"),
                (PASSAGE, tower, ["Island", "Forest", "Swamp"], "Island")):
            with self.subTest(fetch=fetch, beside=out, library=library):
                self.assertEqual(lands_out([out, SPHERE], [BLANK, fetch], library), [out, found])

    def test_how_a_land_would_enter_decides_nothing(self):
        # No land out: the Moor, tapped, and the Shrine, two missing colours
        # each: the nearest to the bottom. T1: no mana; or one.
        for library, first in (([MOOR, "Godless Shrine"], 0), (["Godless Shrine", MOOR], 1)):
            with self.subTest(library=library):
                self.assertEqual(mana(played([FLATS, "Swamp"], bottom=library), 1, 2), [first, 2])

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

    def test_the_seedcore_is_counted_as_making_no_colour(self):
        # The Seedcore and the Citadel ({G}, {W} or {U}) out: {B} is missing,
        # and the Swamp goes before Breeding Pool. With Reflecting Pool, which
        # copies the Seedcore's any colour, none is: Breeding Pool, wider.
        library = ["Breeding Pool", "Swamp"]
        self.assertEqual(lands_out([SEEDCORE, CITADEL], [BLANK, BLANK, CATACOMBS], library),
                         [SEEDCORE, CITADEL, "Swamp"])
        self.assertEqual(lands_out([SEEDCORE, POOL], [BLANK, BLANK, CATACOMBS], library),
                         [SEEDCORE, POOL, "Breeding Pool"])

    def test_a_fetched_land_enters_by_its_own_rule(self):
        # Each fetch land is the T1 land drop (it ranks over the Swamp).
        # Indatha Triome and Zagoth Triome: "This land enters tapped."
        # Turbulent Moor: tapped while fewer than two other lands are out
        # (kept). Fabled Passage's basic is tapped with fewer than four lands
        # out. A tapped find makes no mana on T1 and counts as a tapped land
        # drop; the Swamp is T2's.
        for fetch, find in ((CATACOMBS, "Indatha Triome"), (DELTA, "Zagoth Triome"), (FLATS, MOOR),
                            (PASSAGE, "Island")):
            with self.subTest(fetch=fetch):
                stats = played([fetch, "Swamp"], bottom=[find])
                self.assertEqual((mana(stats, 1, 2), stats["tapped_land_turns"]), ([0, 2], {1: 1, 2: 0}))
        # The Swamp, the Island, then the Flats, drawn on T3: the Moor finds
        # two other lands out and enters untapped.
        self.assertEqual(mana(played(["Swamp", "Island"], [BLANK, BLANK, FLATS], [MOOR]), 1, 2, 3), [1, 2, 3])

    def test_fabled_passage_untaps_its_land_as_the_fourth(self):
        # Three lands out by T3, then the Passage: the Forest is the fourth,
        # untapped: T4 four mana. On T3, the third: tapped, two; T4 three.
        self.assertEqual(mana(played(["Swamp", "Island", "Watery Grave"], [BLANK] * 3 + [PASSAGE], ["Forest"]), 3, 4),
                         [3, 4])
        self.assertEqual(mana(played(["Swamp", "Island"], [BLANK] * 2 + [PASSAGE], ["Forest"]), 3, 4), [2, 3])

    def test_a_fetch_land_is_played_before_a_basic_by_name(self):
        # Each fetch land and the Swamp; the library's one land is one the
        # fetch can find: Hallowed Fountain (Land — Plains Island, "{T}: Add
        # {W} or {U}"; untapped for 2 life), Godless Shrine (Land — Plains
        # Swamp, {W} or {B}). T1: the fetch land's find; T2: the Swamp too.
        for fetch, find, first, second in (
                (DELTA, "Island", (1, 0, 1, 0, 0), 2), (STRAND, "Hallowed Fountain", (1, 1, 1, 0, 0), 2),
                (CATACOMBS, "Forest", (1, 0, 0, 0, 1), 2), (HEATH, "Forest", (1, 0, 0, 0, 1), 2),
                (FLATS, "Godless Shrine", (1, 1, 0, 1, 0), 2), (PASSAGE, "Island", (0, 0, 0, 0, 0), 2)):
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
            found.append([(len(point.pool), *(sum(1 for made in point.pool if made & BIT[colour]) for colour in "WUBG"))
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
        # Watery Grave ({U} or {B}, untapped for 2 life), the Swamp, the
        # Island, the Forest on T1 to T4; the Sphere drawn on T4: paid with the
        # three basics, the Grave is left, one mana and no white. T5 (no land):
        # the lands and its one: Atraxa then and not on T4.
        stats = played(["Watery Grave", "Swamp", "Island", "Forest"], [BLANK] * 3 + [SPHERE])
        self.assertEqual((on(stats, 4, 5), stats["commander_castable_turn"]),
                         ([(4, 0, 2, 2, 1), (5, 1, 3, 3, 2)], [5]))
        # The point after it is paid for: the Grave's one, nothing of its own.
        game = kept(dealt(["Watery Grave", "Swamp", "Island", "Forest"], [BLANK] * 3 + [SPHERE]))
        for turn in (1, 2, 3, 4):
            game.play_turn(turn)
        self.assertEqual([len(point.pool) for point in game.points], [4, 1])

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
    commander's colours; Sol Ring {1}, "{T}: Add {C}{C}."; Plague Stinger
    {1}{B}; Glistener Elf {G}; Lightning Greaves {2} (never cast by the
    module); Hallowed Fountain {W} or {U}, Godless Shrine {W} or {B}, Watery
    Grave {U} or {B} (each untapped for 2 life, which the module pays).

    No hand of this deck casts Atraxa with mana a rock nets the turn it is
    cast: her cost is all coloured and Sol Ring, the rock that nets mana,
    makes {C}. A test asserts that missing colour; another that Arcane
    Signet casts her the turn it is cast by making the {G} the lands lack.
    The castable-spell check skips rocks and mana creatures; a spell can
    still be castable only before the module's own casts, when a rock is
    paid with its colour (Glistener Elf before Sol Ring)."""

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

    def test_lands_that_pay_for_sol_ring_do_not_also_cast_a_spell(self):
        # T1: the Swamp, Sol Ring, Plague Stinger ({1}{B}). After the land
        # drop: {B}, one short; after Sol Ring, paid with the Swamp: {C}{C},
        # no {B}. No point casts the Stinger.
        hand = ["Swamp", SOL_RING, "Plague Stinger"]
        self.assertEqual((mana(played(hand), 1), castable(hand, 1)), ([2], [0]))

    def test_a_spell_payable_only_after_sol_ring_counts(self):
        # T1: the Swamp, Sol Ring, Lightning Greaves ({2}). After the land
        # drop: {B}, one short; after Sol Ring: {C}{C} pays the Greaves.
        self.assertEqual(castable(["Swamp", SOL_RING, "Lightning Greaves"], 1), [1])

    def test_a_spell_payable_only_before_sol_ring_counts(self):
        # T1: the Forest, Sol Ring, Glistener Elf ({G}). After the land drop
        # the Forest's {G} pays the Elf; the Forest then pays Sol Ring:
        # {C}{C}, no {G}. The turn has a castable spell at its first point.
        hand = ["Forest", SOL_RING, "Glistener Elf"]
        self.assertEqual((mana(played(hand), 1), castable(hand, 1)), ([2], [1]))

    def test_generic_mana_takes_colourless_mana_before_a_land_that_stands_first(self):
        # T1: the Swamp pays Sol Ring. T2: the Island, Arcane Signet drawn;
        # {B}{U}{C}{C}: its {2} takes {C}{C}, leaving {B}, {U} and the Signet's
        # one: Anguished Unmaking {1}{W}{B} castable. ({B} and {U}, which stand
        # first: {C}{C} and the Signet's one do not pay it.)
        hand, draws = ["Swamp", "Island", SOL_RING, "Anguished Unmaking"], [BLANK, SIGNET]
        self.assertEqual((mana(played(hand, draws), 1, 2), castable(hand, 2, draws=draws)), ([2, 4], [1]))

    def test_generic_mana_takes_one_colour_in_the_order_wubrg(self):
        # The Swamp, then the Island; Sol Ring, drawn on T2, takes the Island's
        # {U}: {B}{C}{C} pays Phyresis Outbreak {2}{B}, not Flux Channeler
        # {2}{U}. (The Swamp, which stands first: the other way round.)
        got = {spell: castable(["Swamp", "Island", spell], 2, draws=[BLANK, SOL_RING])
               for spell in ("Phyresis Outbreak", "Flux Channeler")}
        self.assertEqual(got, {"Phyresis Outbreak": [1], "Flux Channeler": [0]})


class SeedcoreTests(unittest.TestCase):
    """The Seedcore: "{T}: Add {C}." and "{T}: Add one mana of any color. Spend
    this mana only to cast Phyrexian creature spells." For any other spell its
    mana is colourless, so it pays generic right after {C}, before mana of one
    colour (owner decision 9, 2026-12-28; until then after it)."""

    def test_atraxa_takes_the_one_colour_the_lands_lack(self):
        # Atraxa, Praetors' Voice {G}{W}{U}{B}, Legendary Creature — Phyrexian
        # Angel Horror. T1 to T4: the Swamp, the Island, the Forest, the
        # Seedcore: its {W}. It counts in no colour figure.
        stats = played([SEEDCORE, "Island", "Swamp", "Forest"])
        self.assertEqual((stats["commander_castable_turn"], on(stats, 3, 4)),
                         ([4], [(3, 0, 1, 1, 1), (4, 0, 1, 1, 1)]))

    def test_with_two_colours_missing_atraxa_is_never_castable(self):
        # Underground River ({U} or {B}), the Swamp, the Island and the
        # Seedcore: {W} and {G} are missing, and it makes one of them.
        self.assertEqual(played([SEEDCORE, "Island", "Swamp", "Underground River"])["commander_castable_turn"], [])

    def test_reflecting_pool_beside_it_makes_the_second(self):
        # T1: the Swamp (the Pool, alone, ranks as no colour). T2: the Pool,
        # {B} (the later name; the Island is a tie). T3: the Island: the Pool
        # {U} or {B}. T4: the Seedcore: the Pool any colour, free of the
        # restriction: {W} and {G}, and Atraxa.
        stats = played([SEEDCORE, POOL, "Island", "Swamp"])
        self.assertEqual((stats["commander_castable_turn"], on(stats, 2, 3, 4)),
                         ([4], [(2, 0, 0, 2, 0), (3, 0, 2, 2, 0), (4, 1, 2, 2, 1)]))

    def test_which_spells_in_the_hand_its_colour_pays_for(self):
        # T1: the Island. T2: the Seedcore. A colour the Island lacks is there
        # for a Phyrexian creature: Blightbelly Rat {1}{B}, Skrelv, Defector
        # Mite {W} (a Legendary Artifact Creature) and Glistener Elf {G}; not
        # for Grateful Apparition {1}{W}, a Spirit, Fauna Shaman {1}{G}, an Elf
        # Shaman, Skrelv's Hive {1}{W}, an enchantment, or Night's Whisper
        # {1}{B}, a sorcery. {1}{U}, Experimental Augury's, it pays for any.
        for spell, want in (("Blightbelly Rat", 1), ("Skrelv, Defector Mite", 1), ("Glistener Elf", 1),
                            ("Grateful Apparition", 0), ("Fauna Shaman", 0), ("Skrelv's Hive", 0),
                            ("Night's Whisper", 0), ("Experimental Augury", 1)):
            with self.subTest(spell=spell):
                self.assertEqual(castable([SEEDCORE, "Island", spell], 1, 2), [0, want])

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
        # T1 to T4: Breeding Pool, the Island, the Seedcore, Karn's Bastion.
        # Arcane Signet, drawn on T4, takes the {C} and the Seedcore's: the two
        # others and the Signet's one are left. T5: Glistening Sphere, drawn,
        # takes the {C}, the Seedcore's and the Island's {U}: Breeding Pool and
        # the Signet's are. (mana, white, blue, black, green) at each point.
        game, found = kept(dealt(["Breeding Pool", "Island", SEEDCORE, BASTION], [BLANK] * 3 + [SIGNET, SPHERE])), []
        for turn in range(1, 6):
            game.play_turn(turn)
            found.append([(len(point.pool), *(sum(1 for made in point.pool if made & BIT[colour]) for colour in "WUBG"))
                          for point in game.points])
        self.assertEqual(found[3:], [[(4, 0, 2, 0, 1), (3, 1, 3, 1, 2)], [(5, 1, 3, 1, 2), (2, 1, 2, 1, 2)]])

    def test_it_pays_generic_mana_while_two_basics_could(self):
        # T1 to T5: Yavimaya Coast and Breeding Pool ({G} or {U} each), the
        # Island, the Forest, the Seedcore. T4: no {W} or {B}. T5: Arcane
        # Signet drawn, no {C}: the Seedcore, colourless for an artifact, and
        # the Island pay it. The Coast, the Pool, the Forest and the Signet are
        # left, one mana of {W} or {B}: no Atraxa. T6: all five lands and the
        # Signet, 6: the Seedcore and the Signet make {W}{B}. (Known limit: the
        # Island and the Forest could have paid the Signet and left the
        # Seedcore to Atraxa on T5; no payment looks ahead.)
        stats = played(["Yavimaya Coast", "Breeding Pool", "Island", "Forest", SEEDCORE], [BLANK] * 4 + [SIGNET])
        self.assertEqual((mana(stats, 1, 2, 3, 4, 5, 6), [stats["commander_by_turn"][t] for t in (4, 5, 6)]),
                         ([1, 2, 3, 4, 5, 6], [0, 0, 1]))

    def test_it_pays_generic_and_keeps_green_for_a_mana_creature(self):
        # T1: the Forest pays Llanowar Elves. T2: the Forest, the Seedcore and
        # the Elves, 3; Sol Ring drawn: the Seedcore pays its {1}, leaving
        # {G}{G} and {C}{C}, 4. {G}{G} pays Elves of Deep Shadow and Noble
        # Hierarch. T3: two lands, Sol Ring's two and three creatures, 7; the
        # colours: {G} from the Forest, the Elves and the Hierarch. (A {G}
        # spent on Sol Ring: one creature fewer, 6.)
        stats = played(["Forest", SEEDCORE, LLANOWAR, DEEP_SHADOW, HIERARCH], [BLANK, SOL_RING])
        self.assertEqual((mana(stats, 1, 2), on(stats, 3)), ([1, 4], [(7, 1, 1, 1, 3)]))

    def test_it_pays_a_phyrexian_creatures_colour_not_its_generic(self):
        # Vishgraz, the Doomhive {2}{W}{B}{G}, a Phyrexian creature. T1 to T5:
        # the Swamp, the Island, the Forest, the Seedcore, Karn's Bastion
        # ({C}). Only the Seedcore makes {W}: with the Swamp and the Forest it
        # pays the coloured symbols, and the Island and the Bastion pay {2}.
        # (Generic paid first: the Bastion and the Seedcore, no {W}.) Anguished
        # Unmaking {1}{W}{B}, an instant, has no {W}.
        got = {spell: castable(["Swamp", "Island", "Forest", SEEDCORE, BASTION, spell], 4, 5)
               for spell in ("Vishgraz, the Doomhive", "Anguished Unmaking")}
        self.assertEqual(got, {"Vishgraz, the Doomhive": [0, 1], "Anguished Unmaking": [0, 0]})

    def beside(self, land):
        """Which of Flux Channeler {2}{U} and Bloated Contaminator {2}{G}, a
        Phyrexian creature, is castable on turn 3, when Sol Ring is drawn, with
        the Seedcore played before ``land`` and after it. One land is no hand
        to keep: of the third seven, the same cards, Wurmquake {4}{G}{G} goes to
        the bottom."""
        return {(spell, first): castable([first, spell, "Wurmquake"], 3, draws=[BLANK, second, SOL_RING])
                for spell in ("Flux Channeler", "Bloated Contaminator")
                for first, second in ((land, SEEDCORE), (SEEDCORE, land))}

    def test_it_pays_generic_before_mana_of_one_colour(self):
        # Sol Ring takes the Seedcore's mana, colourless for an artifact,
        # whichever was played first: the Island's {U} and {C}{C} pay the
        # Channeler. No {G} is left for the Contaminator (known limit: the
        # Island could have paid Sol Ring; no payment looks ahead).
        self.assertEqual(self.beside("Island"), {
            ("Flux Channeler", "Island"): [1], ("Flux Channeler", SEEDCORE): [1],
            ("Bloated Contaminator", "Island"): [0], ("Bloated Contaminator", SEEDCORE): [0]})

    def test_it_pays_generic_after_a_colourless_land(self):
        # Sol Ring takes the {C} of Karn's Bastion, whichever was played first:
        # the Seedcore and {C}{C} pay the Contaminator, not the Channeler.
        self.assertEqual(self.beside(BASTION), {
            ("Flux Channeler", BASTION): [0], ("Flux Channeler", SEEDCORE): [0],
            ("Bloated Contaminator", BASTION): [1], ("Bloated Contaminator", SEEDCORE): [1]})

    def test_it_pays_generic_before_wider_mana(self):
        # Sol Ring takes the Seedcore: Breeding Pool ({G} or {U}) and {C}{C}
        # pay either spell. (The Pool spent: no {U} for the Channeler.) So does
        # Reflecting Pool, which copies the Seedcore's colours without the
        # restriction.
        for land in ("Breeding Pool", POOL):
            with self.subTest(land=land):
                self.assertEqual(self.beside(land), {
                    ("Flux Channeler", land): [1], ("Flux Channeler", SEEDCORE): [1],
                    ("Bloated Contaminator", land): [1], ("Bloated Contaminator", SEEDCORE): [1]})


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
                # Five lands: the one the land drop ranks last on an empty
                # battlefield, the earlier name among equals: Agadeem (2); the
                # Moor (tapped, 4); Karn's Bastion, before the Pool, which
                # copies nothing yet (10 each).
                (["Swamp", "Island", AGADEEM, CITADEL, POOL, LLANOWAR, BIRDS], AGADEEM),
                (["Swamp", "Island", MOOR, CITADEL, POOL, LLANOWAR, BIRDS], MOOR),
                (["Swamp", POOL, BASTION, DELTA, "Brushland", LLANOWAR, BIRDS], BASTION)):
            with self.subTest(seven=seven):
                game = kept(blanks, blanks, [BLANK] * 14 + seven[::-1])
                self.assertEqual((game.library[0], sorted([*game.hand, bottom])), (bottom, sorted(seven)))


class CastableTests(unittest.TestCase):
    def test_no_mana_card_in_the_hand_is_a_castable_spell(self):
        # As many lands as the card costs, all of the colour it asks for:
        # payable from that turn. A rock and a mana creature never count, nor
        # does Agadeem's Awakening {X}{B}{B}{B}, played as a land; Fauna Shaman
        # {1}{G} does, and Expansion Algorithm {X}{U}{U} for {X} = 0 (kept).
        for card, land, cost, want in (
                (SOL_RING, "Forest", 1, 0), (SIGNET, "Forest", 2, 0), (SPHERE, "Forest", 3, 0),
                (LLANOWAR, "Forest", 1, 0), (DEEP_SHADOW, "Forest", 1, 0), (HIERARCH, "Forest", 1, 0),
                (BIRDS, "Forest", 1, 0), (TENDER, "Forest", 2, 0), (AGADEEM, "Swamp", 3, 0),
                ("Fauna Shaman", "Forest", 2, 1), ("Expansion Algorithm", "Island", 2, 1)):
            with self.subTest(card=card):
                self.assertEqual(castable([land] * (cost + 1) + [card], cost, cost + 1), [want] * 2)


class CompositionTests(unittest.TestCase):
    def test_the_deck_as_published(self):
        # data/commanders/creeping-corruption/deck.json: 37 lands (Agadeem's
        # Awakening among them), the three rocks and the five mana creatures
        # among the rocks, 54 spells. No game reads where a card is counted.
        deck = json.loads((ROOT / "data" / "commanders" / "creeping-corruption" / "deck.json").read_text())
        found = sim.classify_cards(sim.build_decklist(deck), METADATA)
        self.assertEqual({kind: len(names) for kind, names in found.items()}, {"lands": 37, "rocks": 8, "spells": 54})
        self.assertEqual(sorted(found["rocks"]), sorted([SOL_RING, SIGNET, SPHERE, LLANOWAR, DEEP_SHADOW, HIERARCH,
                                                         BIRDS, TENDER]))
        self.assertIn(AGADEEM, found["lands"])


class CommanderTurnTests(unittest.TestCase):
    """commander_castable_turn: for each game in which Atraxa, {G}{W}{U}{B},
    is payable on one of the ten turns, the first such turn; a game in which
    she never is adds nothing."""

    LANDS = ["Hallowed Fountain", "Swamp", "Island"]   # turns 1 to 3: {W} or {U}, {B}, {U}; no {G}

    def test_a_game_records_the_first_turn_atraxa_is_payable(self):
        # T4 adds the Forest: {G}, {W} (the Fountain), {U} (the Island) and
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
            found.append([len(point.pool) for point in game.points])
        self.assertEqual(found, [[1], [2], [3], [4], [4]])

    def test_merged_chunks_keep_each_games_turn_in_chunk_order(self):
        # No fixed game reaches the merge: a run is one chunk. The Forest
        # drawn on turn 5, never, and in the opening hand.
        chunks = [played(self.LANDS, [BLANK] * 4 + ["Forest"]), played(self.LANDS), played(self.LANDS + ["Forest"])]
        self.assertEqual(sim.merge_stats(chunks)["commander_castable_turn"], [5, 4])


if __name__ == "__main__":
    unittest.main()
