"""scripts/mana_simulation_eternal_harvest.py through its public functions.

Expected values are read off the card costs (data/card-metadata.json,
2026-11-30): Fiend Artisan costs {B/G}{B/G}, Birthing Pod {3}{G/P} ("{G/P} can
be paid with either {G} or 2 life"). A two-colour hybrid symbol is one mana
that either of its colours pays, a Phyrexian symbol is paid with 2 life, free
in mana (owner decision 2026-11-30). A mana is {B}, {G}, {C} or either of {B}
and {G}, which counts in both colour figures.

The land and land-search cases (approved mana-table fix, 2026-11-30) read the
card texts in the same file (2026-12-21):
- Crypt of Agadeem, Hagra Broodpit (the land face of Hagra Mauling // Hagra
  Broodpit): "This land enters tapped." and "{T}: Add {B}."
- Darkbore Pathway: front face "{T}: Add {B}.", back face "{T}: Add {G}.";
  one face is played, and it stays that face: the one that adds a commander
  colour ({B} or {G}) the lands on the battlefield lack; on a tie the one
  whose colour fewer of the hand's other lands make, else the front (owner
  decision 2026-12-30).
- Sakura-Tribe Elder ({1}{G}): "Search your library for a basic land card,
  put that card onto the battlefield tapped". Simulacrum Shaper ({1}{G}{G}):
  the same search, "onto the battlefield tapped".
- Dryad Arbor: a Land Creature, "affected by summoning sickness": no mana the
  turn it enters, and it does not enter tapped.
- Underground Mortuary: "This land enters tapped." Vernal Fen: "enters
  tapped unless you control two or more basic lands." Turbulent Fen: "enters
  tapped unless your opponents control eight or more lands", which the module
  reads as untapped once three other lands are out.
  Verdant Catacombs puts the land it finds "onto the battlefield" and says
  nothing of tapped: the land enters as its own text says.
- Bojuka Bog: "This land enters tapped." and "{T}: Add {B}." Agadeem, the
  Undercrypt (the land face of Agadeem's Awakening // Agadeem, the
  Undercrypt): "you may pay 3 life. If you don't, it enters tapped." and
  "{T}: Add {B}."; the module always pays, as for a shock land. Takenuma,
  Abandoned Mire: "{T}: Add {B}." Boseiju, Who Endures: "{T}: Add {G}."
- Hall of Echoes: "{T}: Add {C}."
- Meren of Clan Nel Toth costs {2}{B}{G}. Sol Ring {1}: "{T}: Add {C}{C}.";
  The Soul Stone {1}{B}: "{T}: Add {B}." Swamp adds {B}, Forest {G}.

The spendable-mana reading (owner-approved plan, decisions 2 and 3,
2026-11-30): the pool is looked at after the land drop and after each card
paid for; the turn's total and each colour are the highest over those
points, and Meren and "a spell castable" count when payable at one of them.
A generic cost is paid with {C} first, then {B}, then {G}, then mana of
either colour; with Twilight Mire out every way to pay stays open.

The "tapped land drop" figure (etbTapped) counts the land the turn's land
drop put onto the battlefield (a fetched land included) when it entered
tapped; a land a ramp card finds and a summoning-sick Dryad Arbor do not
count (approved plan).

A case runs the module's simulation (``run_chunk``, the function the
exporter's ``run_parallel`` runs for each chunk) with the random generator
seeded, or with the shuffle pinned where the library order decides the case.
Where no figure of a run shows it (a search with nothing to find, what a
payment leaves), it deals the pinned game with ``commander_mulligan``, plays it
with ``play_turn`` and reads the hand after the last turn and the mana at each
point; a mulligan is read off the hand and the library ``commander_mulligan``
deals.
"""

import importlib
import json
import random
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from tests.test_mana_simulation_mana_cards import left_pays

sim = importlib.import_module("scripts.mana_simulation_eternal_harvest")
ROOT = Path(__file__).resolve().parent.parent
METADATA = json.loads((ROOT / "data" / "card-metadata.json").read_text())
ARTISAN, POD = "Fiend Artisan", "Birthing Pod"
B, G, C = 4, 16, 32   # one mana, as a point's pool writes it (mana_engine_lib, "Payment")
# A planeswalker the deck runs, {4}{B}{B}: never a land drop or a mana card here.
FILLER = "Liliana, Dreadhorde General"
HAGRA = "Hagra Mauling // Hagra Broodpit"
PATHWAY = "Darkbore Pathway"
CATACOMBS = "Verdant Catacombs"
URBORG = "Urborg, Tomb of Yawgmoth"
TAKENUMA = "Takenuma, Abandoned Mire"
BOSEIJU = "Boseiju, Who Endures"
AGADEEM = "Agadeem's Awakening // Agadeem, the Undercrypt"
BLANK = "Blank Card"   # made up: never a land, a mana source or a castable spell; mana value 0
METADATA[BLANK] = {"type_line": "Sorcery"}
ARBOR, TOMB, CASTLE, CEMETERY = "Dryad Arbor", "Overgrown Tomb", "Castle Locthwain", "Woodland Cemetery"
MORTUARY, VERNAL_FEN, MIRE = "Underground Mortuary", "Vernal Fen", "Twilight Mire"
BOG, CRYPT = "Bojuka Bog", "Crypt of Agadeem"
HALL, MARKET = "Hall of Echoes", "High Market"
PHYREXIAN_TOWER, STRONGHOLD = "Phyrexian Tower", "Volrath's Stronghold"
SOL_RING, STONE, ELVES, BIRDS = "Sol Ring", "The Soul Stone", "Llanowar Elves", "Birds of Paradise"
ELDER, SHAPER = "Sakura-Tribe Elder", "Simulacrum Shaper"
DECK_LANDS = {card for card in sim.ENGINE.build_decklist(json.loads((
    ROOT / "data" / "commanders" / "eternal-harvest" / "deck.json").read_text()))
    if "Land" in METADATA[card]["type_line"] or "Land" in METADATA[card].get("back_face", {}).get("type_line", "")}
SEED = 0xDEC1115
GAMES = 10


class SymbolCostTests(unittest.TestCase):
    """Each spell in the opening hand, the lands beside it played one a turn in
    the order named; the turn of the last one is read."""

    def test_a_hybrid_symbol_is_one_mana_of_either_colour(self):
        self.assertEqual(METADATA[ARTISAN]["mana_cost"], "{B/G}{B/G}")
        self.assertEqual(sim.ENGINE.parse_mana_cost(METADATA[ARTISAN]["mana_cost"])["total"], 2)
        for label, lands, want in (
                ("B and G", ["Swamp", "Forest"], 1), ("two B", ["Swamp", "Swamp"], 1),
                ("two flexible", ["Llanowar Wastes", "Command Tower"], 1),
                ("G and flexible", ["Command Tower", "Forest"], 1), ("B and C", ["Swamp", HALL], 0),
                ("two C", [MARKET, HALL], 0)):
            with self.subTest(pool=label):
                self.assertEqual(payable(played([ARTISAN, *lands]), len(lands)), [want])
        # One {B}, T1: two Swamps in the hand, so that it is kept with the
        # Artisan, and one out.
        self.assertEqual(payable(played([ARTISAN, "Swamp", "Swamp"]), 1), [0])

    def test_a_hybrid_payment_leaves_the_rest(self):
        # No mana card of the deck costs a hybrid symbol, so Sakura-Tribe Elder
        # is played at {B/G}{B/G}: T3's {B}, {G} and {C} pay it, the {C} left.
        metadata = {**METADATA, ELDER: {**METADATA[ELDER], "mana_cost": "{B/G}{B/G}"}}
        order = ["Swamp"] + [BLANK] * 9 + [ELDER, BLANK, BLANK] + ["Swamp", "Forest", HALL] + [BLANK] * 4
        with patch.object(random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
            game = sim.ENGINE.commander_mulligan(list(order), metadata, {"Swamp", "Forest", HALL})
        for number in (1, 2, 3):
            game.play_turn(number)
        self.assertEqual([sorted(point.pools[0]) for point in game.points], [[B, G, C], [C]])

    def test_a_phyrexian_symbol_is_paid_with_life(self):
        self.assertEqual(METADATA[POD]["mana_cost"], "{3}{G/P}")
        stats = played([POD, STRONGHOLD, MARKET, HALL])
        self.assertEqual(payable(stats, 2, 3), [0, 1])


def seeded_run(deck, games=GAMES, metadata=METADATA):
    """The module's simulation run on ``deck``, the random generator seeded."""
    random.seed(SEED)
    return sim.ENGINE.run_chunk((list(deck), metadata, games))


def pinned_game(seven, rest=(FILLER,) * 12, metadata=METADATA):
    """The module's simulation run, one game, the shuffle pinned: ``seven`` is
    the opening hand and ``rest`` the library, drawn from its end."""
    order = list(rest) + list(seven)
    with patch.object(random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        return sim.ENGINE.run_chunk((list(order), metadata, 1))


def first_turns(stats, key, upto):
    return [stats[key][t][0] for t in range(1, upto + 1)]


class TappedLandTests(unittest.TestCase):
    def test_a_land_that_enters_tapped_makes_no_mana_the_turn_it_enters(self):
        # A deck of 99 copies, one played each turn, tapped. Seven of the Crypt
        # are too many lands, on every hand; the spell // land card is a source
        # that is no land on its front face, and the first hand is kept. Turn t
        # has t - 1 untapped lands, each {B}: 0, 1, 2, 3 mana on turns 1 to 4,
        # black 1 and green 0 on turn 2, both land drops tapped, in every game.
        for card, mulligans in (("Crypt of Agadeem", 2), (HAGRA, 0)):
            with self.subTest(card=card):
                stats = seeded_run([card] * 99)
                self.assertEqual(
                    ([stats["mana_by_turn"][t] for t in range(1, 5)], stats["b_by_turn"][2],
                     stats["g_by_turn"][2], stats["tapped_land_turns"], dict(stats["mulligan_attempts"])),
                    ([[0] * GAMES, [1] * GAMES, [2] * GAMES, [3] * GAMES],
                     [1] * GAMES, [0] * GAMES, {1: GAMES, 2: GAMES}, {mulligans: GAMES}))


class PathwayTests(unittest.TestCase):
    def test_darkbore_pathway_is_played_as_one_face_for_the_game(self):
        # (A) Darkbore Pathway and a Forest: turn 1 plays the Pathway (it
        # ranks first) on an empty battlefield: both colours lacking, the
        # front face, {B}. Turn 2 adds the Forest: black 1, green 1.
        # (B) Two Swamps; turn 2 draws the Pathway. Turn 1: a Swamp. Turn 2:
        # the Pathway beside {B}: the back face, {G}: black 1, green 1. Turn
        # 3 adds the other Swamp; the Pathway stays {G}: black 2, green 1.
        # (C) Swamp and Forest; turn 3 draws the Pathway. Both colours are
        # out: the front face, {B}: black 2, green 1 on turn 3.
        a = pinned_game([PATHWAY, "Forest"] + [FILLER] * 5)
        b = pinned_game(["Swamp", "Swamp"] + [FILLER] * 5, rest=[FILLER] * 10 + [PATHWAY, FILLER])
        c = pinned_game(["Swamp", "Forest"] + [FILLER] * 5, rest=[FILLER] * 9 + [PATHWAY, FILLER, FILLER])
        self.assertEqual(
            ((first_turns(a, "b_by_turn", 2), first_turns(a, "g_by_turn", 2)),
             (first_turns(b, "b_by_turn", 3), first_turns(b, "g_by_turn", 3)),
             (first_turns(c, "b_by_turn", 3), first_turns(c, "g_by_turn", 3))),
            (([1, 1], [0, 1]),
             ([1, 1, 2], [0, 1, 1]),
             ([1, 1, 2], [0, 1, 1])))

    def test_the_pathway_reads_what_the_lands_on_the_battlefield_make(self):
        # Takenuma, Abandoned Mire ("{T}: Add {B}."), Bojuka Bog and
        # Llanowar Elves ({G}, "{T}: Add {G}."); turn 2 draws the Pathway.
        # Turn 1: Takenuma (untapped; the Bog enters tapped): {B}, and the
        # Elves wait for {G}. Turn 2: the Pathway beside {B}: green is the
        # commander colour the lands lack, the back face, {G}: black 1,
        # green 1, and the Elves are cast. Turn 3: the Bog, tapped; the
        # Elves add {G}: 3 mana, green 2.
        stats = pinned_game(["Takenuma, Abandoned Mire", "Bojuka Bog", "Llanowar Elves"] + [FILLER] * 4,
                            rest=[FILLER] * 10 + [PATHWAY, FILLER])
        self.assertEqual((first_turns(stats, "mana_by_turn", 3), first_turns(stats, "b_by_turn", 3),
                          first_turns(stats, "g_by_turn", 3)),
                         ([1, 2, 3], [1, 1, 1], [0, 1, 2]))


class RampSearchTests(unittest.TestCase):
    def test_the_basic_a_creature_finds_enters_tapped_and_is_not_the_land_drop(self):
        # (A) Forest, Forest, Sakura-Tribe Elder; the library's one basic
        # under it is a Swamp. Turn 1: a Forest. Turn 2: the other Forest
        # (untapped), then the Elder ({1}{G}) finds the Swamp, tapped. Turn 2
        # mana: the two Forests, 2; black 0. Turn 3: three lands, 3. No land
        # drop entered tapped: 0 and 0.
        # (B) Forest, Forest, Sol Ring, Simulacrum Shaper; a Swamp in the
        # library. Turn 1: a Forest (1) pays Sol Ring, which adds {C}{C}
        # (2). Turn 2: the other Forest (untapped): two Forests and Sol Ring
        # (4) pay the Shaper ({1}{G}{G}), whose Swamp enters tapped. No land
        # drop entered tapped: 0 and 0.
        a = pinned_game(["Forest", "Forest", "Sakura-Tribe Elder"] + [FILLER] * 4,
                        rest=["Swamp"] + [FILLER] * 12)
        b = pinned_game(["Forest", "Forest", "Sol Ring", "Simulacrum Shaper"] + [FILLER] * 3,
                        rest=["Swamp"] + [FILLER] * 12)
        self.assertEqual(
            ((first_turns(a, "mana_by_turn", 3), a["b_by_turn"][2], a["tapped_land_turns"]),
             (first_turns(b, "mana_by_turn", 2), b["tapped_land_turns"])),
            (([1, 2, 3], [0], {1: 0, 2: 0}),
             ([2, 4], {1: 0, 2: 0})))

    def test_a_creature_whose_search_would_find_nothing_is_not_cast(self):
        # Three Forests, Sakura-Tribe Elder ({1}{G}) and Simulacrum Shaper
        # ({1}{G}{G}); no draw is a land. The library holds (A) no basic land:
        # the Elder is payable from turn 2, the Shaper on turn 3, and both
        # stay in the hand with the mana unspent. (B) One Swamp: turn 2 casts
        # the Elder, which takes it (tapped); turn 3 has four lands and the
        # Shaper, payable, has nothing left to find. (C) A Forest and a Swamp:
        # the Elder takes the Swamp (black has fewer lands out), and on turn 3
        # the Shaper costs three of the four mana and takes the Forest.
        # A turn's figures are its highest points and no mana card follows
        # these two, so no figure of a run shows the case: the hand and the
        # mana left at each point do.
        cases = [
            ("A", [], ["Sakura-Tribe Elder", "Simulacrum Shaper"], [[1], [2], [3]]),
            ("B", ["Swamp"], ["Simulacrum Shaper"], [[1], [2, 0], [4]]),
            ("C", ["Forest", "Swamp"], [], [[1], [2, 0], [4, 1]]),
        ]
        for case, basics, held, points in cases:
            with self.subTest(case=case):
                order = (basics + [FILLER] * 12 + ["Forest"] * 3
                         + ["Sakura-Tribe Elder", "Simulacrum Shaper"] + [FILLER] * 2)
                with patch.object(random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
                    game = sim.ENGINE.commander_mulligan(list(order), METADATA, {"Forest", "Swamp"})
                seen = []
                for number in (1, 2, 3):
                    game.play_turn(number)
                    seen.append([len(point.pools[0]) for point in game.points])
                self.assertEqual((sorted(c for c in game.hand if c != FILLER), seen), (held, points))


def turn_three_draws(card):
    """A library whose turn-3 draw is ``card``, every other draw a filler."""
    return [FILLER] * 9 + [card, FILLER, FILLER]


class SpendableManaTests(unittest.TestCase):
    """The turn's record is read at its points (module docstring).

    No hand of this deck shows a colour at a higher point after a cast than
    before it: its one coloured rock, The Soul Stone, costs the {B} it adds,
    and its mana creatures make nothing the turn they are cast. The colour
    test asserts the black that only the lands which paid for the Stone
    could add."""

    THREE_LANDS = ["Swamp", "Forest", "Swamp"] + [FILLER] * 4

    def test_lands_that_pay_for_a_rock_do_not_also_cast_meren_that_turn(self):
        # Swamp, Forest, Swamp by turn 3; turn 3 draws The Soul Stone.
        # Turn 3: {B}{B}{G} (3) pay the Stone, which adds {B}: {G}{B} (2):
        # Meren's {2}{B}{G} is payable at neither point. Turn 4 (no land):
        # the lands and the Stone, 4, Meren payable: the Stone's mana counts
        # from the following turn.
        stats = pinned_game(self.THREE_LANDS, turn_three_draws("The Soul Stone"))
        self.assertEqual((first_turns(stats, "mana_by_turn", 4), stats["commander_castable_turn"]),
                         ([1, 2, 3, 4], [4]))

    def test_sol_ring_cast_off_one_land_casts_meren_that_turn(self):
        # Turn 3 draws Sol Ring. Turn 3: {B}{B}{G} (3); a Swamp pays Sol
        # Ring, which adds {C}{C}: {B}{G}{C}{C} (4) pay Meren that turn.
        # Turn 4: the lands and Sol Ring, 5.
        stats = pinned_game(self.THREE_LANDS, turn_three_draws("Sol Ring"))
        self.assertEqual((first_turns(stats, "mana_by_turn", 4), stats["commander_castable_turn"]),
                         ([1, 2, 4, 5], [3]))

    def test_the_lands_that_pay_for_the_soul_stone_add_no_black_beside_it(self):
        # Swamp, Forest, Forest by turn 3; turn 3 draws The Soul Stone.
        # Turn 3: {B}{G}{G} (3: black 1, green 2); the Swamp pays the
        # Stone's {B} and a Forest its {1}; the Stone adds {B}: {G}{B} (2:
        # black 1, green 1). Turn 3: 3 mana, black 1, green 2. Turn 4 (no
        # land): the lands and the Stone, 4: black 2, green 2.
        stats = pinned_game(["Swamp", "Forest", "Forest"] + [FILLER] * 4, turn_three_draws("The Soul Stone"))
        self.assertEqual(
            ([stats[key][t] for t in (3, 4) for key in ("mana_by_turn", "b_by_turn", "g_by_turn")]),
            [[3], [1], [2], [4], [2], [2]])

    def test_generic_mana_takes_one_colour_in_the_order_wubrg(self):
        # Forest and Swamp by turn 2, which draws Sol Ring: it takes the
        # Swamp's {B}. {G}{C}{C} pays Reclamation Sage {2}{G}, not Toxic
        # Deluge {2}{B}.
        got = {spell: left_pays(sim, spell, 2, ["Forest", "Swamp"], [FILLER, "Sol Ring"])
               for spell in ("Reclamation Sage", "Toxic Deluge")}
        self.assertEqual(got, {"Reclamation Sage": True, "Toxic Deluge": False})


def drawn_game(hand, draws=()):
    """One game: ``hand`` and fillers are the opening seven, ``draws`` the
    cards drawn on turns 1, 2, ...; every later draw is a filler."""
    return pinned_game(list(hand) + [FILLER] * (7 - len(hand)),
                       [FILLER] * (12 - len(draws)) + list(reversed(draws)))


def turn(stats, t):
    """Turn ``t``'s (mana, black, green)."""
    return stats["mana_by_turn"][t][0], stats["b_by_turn"][t][0], stats["g_by_turn"][t][0]


class UrborgTests(unittest.TestCase):
    """"Each land is a Swamp in addition to its other land types.": while
    Urborg is on the battlefield each land there, itself included, can tap for
    {B} beside what it makes, and a card that asks for a Swamp sees one. Cards
    in the hand or the library keep their printed types. In the land drop
    Urborg is a land of {B} (owner decision 8, 2026-12-30)."""

    def test_lands_that_make_green_pay_black_costs_beside_urborg(self):
        # Bloodghast costs {B}{B}. Urborg on turn 1, the other land, drawn, on
        # turn 2: {B} and {B} or {G}, payable on turn 2. The Pathway beside Urborg's
        # {B} is played as its {G} face, and is a Swamp. Dryad Arbor is
        # summoning sick on turn 2 (Urborg's {B} alone), payable on turn 3.
        self.assertEqual(METADATA["Bloodghast"]["mana_cost"], "{B}{B}")
        for land in ("Boseiju, Who Endures", "Forest", PATHWAY):
            with self.subTest(land=land):
                stats = drawn_game([URBORG, "Bloodghast"], [FILLER, land])
                self.assertEqual(([stats["castable_spell_by_turn"][t] for t in (1, 2)], turn(stats, 2)),
                                 ([0, 1], (2, 2, 1)))
        arbor = drawn_game([URBORG, "Dryad Arbor", "Bloodghast"])
        self.assertEqual(([arbor["castable_spell_by_turn"][t] for t in (1, 2, 3)], turn(arbor, 2), turn(arbor, 3)),
                         ([0, 0, 1], (1, 1, 0), (2, 2, 1)))

    def test_a_land_that_makes_no_coloured_mana_makes_black_beside_urborg(self):
        # Each "{T}: Add {C}." Turn 1 Urborg, turn 2 the land: two mana, both
        # {B}, which pay Bloodghast ({B}{B}).
        for land in ("Hall of Echoes", "High Market", "Phyrexian Tower", "Volrath's Stronghold"):
            with self.subTest(land=land):
                stats = drawn_game([URBORG, land, "Bloodghast"])
                self.assertEqual((turn(stats, 2), stats["castable_spell_by_turn"][2]), ((2, 2, 0), 1))

    def test_each_land_that_asks_for_a_swamp_sees_urborg(self):
        # Urborg is the only land out when the other enters on turn 2.
        # Woodland Cemetery ("enters tapped unless you control a Swamp or a
        # Forest") and Castle Locthwain ("a Swamp"): untapped.
        for land, want in (("Woodland Cemetery", (2, 2, 1)), ("Castle Locthwain", (2, 2, 0))):
            with self.subTest(land=land):
                stats = drawn_game([URBORG], [FILLER, land])
                self.assertEqual((turn(stats, 2), stats["tapped_land_turns"][2]), (want, 0))

    def test_urborg_makes_no_land_basic(self):
        # Vernal Fen ("enters tapped unless you control two or more basic
        # lands") after Urborg and Hall of Echoes: Swamps, neither basic:
        # tapped on turn 3. Turn 4: Urborg {B}, the Hall {B}, the Fen {B} or
        # {G}.
        stats = drawn_game([URBORG], [FILLER, "Hall of Echoes", "Vernal Fen"])
        self.assertEqual((turn(stats, 3), turn(stats, 4)), ((2, 2, 0), (3, 3, 1)))

    def test_no_land_is_a_swamp_before_urborg_is_out(self):
        # Boseiju ({G}, played before a land that makes {C}) and Hall of
        # Echoes, one a turn, no black; Urborg drawn on turn 3 makes both,
        # already out, Swamps that same turn.
        drawn = drawn_game(["Boseiju, Who Endures", "Hall of Echoes"], [FILLER, FILLER, URBORG])
        self.assertEqual([turn(drawn, t) for t in (1, 2, 3)], [(1, 0, 1), (2, 0, 1), (3, 3, 1)])
        # Urborg in the hand on turn 1, when the Catacombs is played first and
        # finds the Forest: no black. Turn 2 plays Urborg.
        held = pinned_game([CATACOMBS, URBORG] + [FILLER] * 5, ["Forest"] + [FILLER] * 12)
        self.assertEqual([turn(held, t) for t in (1, 2)], [(1, 0, 1), (2, 2, 1)])

    def test_urborg_makes_no_library_card_a_swamp(self):
        # The Catacombs searches for "a Swamp or Forest card". Urborg in the
        # library has no land type: nothing is found on turn 1. With Urborg
        # out on turn 1, the Catacombs drawn on turn 2 does not find Hall of
        # Echoes: Urborg's mana alone. With a Forest there it finds that, a
        # Swamp once on the battlefield.
        def catacombs_on_turn_two(library):
            return pinned_game([URBORG] + [FILLER] * 6, library + [FILLER] * 10 + [CATACOMBS, FILLER])
        self.assertEqual(turn(pinned_game([CATACOMBS] + [FILLER] * 6, [URBORG] + [FILLER] * 12), 1), (0, 0, 0))
        self.assertEqual(turn(catacombs_on_turn_two(["Hall of Echoes"]), 2), (1, 1, 0))
        self.assertEqual(turn(catacombs_on_turn_two(["Hall of Echoes", "Forest"]), 2), (2, 2, 1))

    def test_a_land_that_makes_two_colours_beside_urborg_is_played_before_a_land_of_one(self):
        # Beside Urborg a Forest and Boseiju make {B} or {G}, a Swamp,
        # Takenuma and a land that makes {C} make {B}. Assassin's Trophy costs {B}{G}: the
        # Forest, or Boseiju, on turn 2 pays it with Urborg.
        self.assertEqual(METADATA["Assassin's Trophy"]["mana_cost"], "{B}{G}")
        for land in ("Forest", "Boseiju, Who Endures"):
            for other in ("Swamp", TAKENUMA, "Volrath's Stronghold"):
                with self.subTest(land=land, other=other):
                    stats = drawn_game([URBORG, other, land, "Assassin's Trophy"])
                    self.assertEqual((turn(stats, 2), stats["castable_spell_by_turn"][2]), ((2, 2, 1), 1))

    def test_the_other_lands_keep_their_place_in_the_land_drop_beside_urborg(self):
        # Dryad Arbor, {B} or {G} from the turn after it enters, waits for the
        # Swamp: two mana on turn 2, two on turn 3 (the Arbor is sick), three
        # on turn 4.
        arbor = drawn_game([URBORG, "Dryad Arbor", "Swamp"])
        self.assertEqual([turn(arbor, t) for t in (2, 3, 4)], [(2, 2, 0), (2, 2, 0), (3, 3, 1)])
        # Hall of Echoes makes {B}, no more than a Swamp, and is not basic:
        # the Swamps on turns 2 and 3, Vernal Fen ("tapped unless you control
        # two or more basic lands") untapped on turn 4, the Hall on turn 5.
        hall = drawn_game([URBORG, "Hall of Echoes", "Swamp", "Swamp", "Vernal Fen"])
        self.assertEqual([turn(hall, t) for t in range(1, 6)],
                         [(1, 1, 0), (2, 2, 0), (3, 3, 0), (4, 4, 1), (5, 5, 1)])

    def test_the_searches_count_the_black_urborg_gives(self):
        # Urborg and two Forests out, no colour missing. Turn 4's Catacombs
        # take the Forest, which makes {B} or {G} there, before the Swamp:
        # three greens.
        fetch = pinned_game([URBORG, "Forest", "Forest"] + [FILLER] * 4,
                            ["Swamp", "Forest"] + [FILLER] * 8 + [CATACOMBS] + [FILLER] * 3)
        self.assertEqual(turn(fetch, 4), (4, 4, 3))
        # Urborg and a Forest pay Sakura-Tribe Elder ({1}{G}) on turn 2: it
        # finds the Forest too, tapped. Turn 3 (no land): two greens.
        elder = pinned_game([URBORG, "Forest", "Sakura-Tribe Elder"] + [FILLER] * 4,
                            ["Swamp", "Forest"] + [FILLER] * 12)
        self.assertEqual((turn(elder, 2), turn(elder, 3)), ((2, 2, 1), (3, 3, 2)))

    def test_the_pathway_is_its_front_beside_urborg_with_no_land_in_the_hand(self):
        # Urborg and Boseiju are out, both colours, and no land is left in the
        # hand: a tie, the front face, {B} (a floor: the back, a Swamp too,
        # would make {B} or {G}).
        stats = drawn_game([URBORG, "Boseiju, Who Endures"], [FILLER, FILLER, PATHWAY])
        self.assertEqual(turn(stats, 3), (3, 3, 1))

    def test_the_colours_of_each_turn_with_urborg_out(self):
        # Turn 1 Urborg: {B}. Turn 2 Phyrexian Tower: {B}. Turn 3 Boseiju: {B}
        # or {G}. Turn 4 (no land) draws Sol Ring: before it (3, 3, 1); its
        # {1} takes a {B} (generic takes mana of one colour first), leaving
        # {B}, {B} or {G} and {C}{C}, (4, 2, 1). The turn, each at its
        # highest: (4, 3, 1). Turn 5: the three lands and the Ring, (5, 3, 1).
        stats = drawn_game([URBORG], [FILLER, "Phyrexian Tower", "Boseiju, Who Endures", "Sol Ring"])
        self.assertEqual([turn(stats, t) for t in range(1, 6)],
                         [(1, 1, 0), (2, 2, 0), (3, 3, 1), (4, 3, 1), (5, 3, 1)])


class OneColourLandTests(unittest.TestCase):
    """Takenuma, Bojuka Bog and Agadeem add {B}, Boseiju {G}: lands of one
    colour wherever the module asks what colours a land makes. Land drop:
    untapped before tapped, then the most colours no land out makes, then the
    most colours; ties go to the later name. A search looks for a colour that
    no land out makes; with none missing the later name, the Swamp."""

    def test_takenuma_and_boseiju_are_played_before_a_land_of_no_colour(self):
        # Each other land: untapped, "{T}: Add {C}." Turn 1 Takenuma's {B}, or
        # Boseiju's {G}; turn 2 the other land beside it.
        for land, want in ((TAKENUMA, [(1, 1, 0), (2, 1, 0)]), (BOSEIJU, [(1, 0, 1), (2, 0, 1)])):
            for other in ("Hall of Echoes", "High Market", "Phyrexian Tower", "Volrath's Stronghold"):
                with self.subTest(land=land, other=other):
                    stats = drawn_game([land, other])
                    self.assertEqual([turn(stats, t) for t in (1, 2)], want)

    def test_takenuma_and_boseiju_tie_with_the_untapped_lands_of_one_colour(self):
        # A tie goes to the later name, whatever the colour. Swamp and Forest:
        # the Swamp on turn 1. Takenuma and Forest: Takenuma, the same {B}.
        # Takenuma and Dryad Arbor: Takenuma; the Arbor is sick on turn 2.
        # Boseiju and Swamp: the Swamp. Takenuma, Swamp and Woodland Cemetery
        # ("enters tapped unless you control a Swamp or a Forest"; Takenuma is
        # neither): Takenuma, the Swamp (untapped, before the Cemetery, tapped
        # then), the Cemetery untapped on turn 3.
        cases = {("Swamp", "Forest"): [(1, 1, 0), (2, 1, 1), (2, 1, 1)],
                 (TAKENUMA, "Forest"): [(1, 1, 0), (2, 1, 1), (2, 1, 1)],
                 (TAKENUMA, "Dryad Arbor"): [(1, 1, 0), (1, 1, 0), (2, 1, 1)],
                 (BOSEIJU, "Swamp"): [(1, 1, 0), (2, 1, 1), (2, 1, 1)],
                 (TAKENUMA, "Swamp", "Woodland Cemetery"): [(1, 1, 0), (2, 2, 0), (3, 3, 1)]}
        for hand, want in cases.items():
            with self.subTest(hand=hand):
                stats = drawn_game(hand)
                self.assertEqual([turn(stats, t) for t in (1, 2, 3)], want)

    def test_bojuka_bog_has_the_place_of_a_tapped_land_of_one_colour_and_agadeem_of_an_untapped_one(self):
        # The Bog. Hall of Echoes (untapped, {C}) on turn 1, the Bog tapped on
        # turn 2: {C} on both turns. Underground Mortuary (tapped, {B} or {G})
        # on turn 1, the Bog on turn 2: the Mortuary's one mana. Castle
        # Locthwain ("enters tapped unless you control a Swamp", {B}), tapped
        # on turn 1: a tie, the later name, the Castle; turn 2 draws and plays
        # the Swamp, {B}{B}; turn 3 the Bog, tapped: still two. (The Bog on
        # turn 1 would leave the Castle for turn 3, untapped beside the Swamp:
        # three.) Agadeem goes before each of the three, {B} on turn 1: the
        # Hall's {C} on turn 2; the Mortuary, tapped on turn 2; the Swamp on
        # turn 2 and the Castle, untapped beside it, on turn 3.
        cases = {("Bojuka Bog", "Hall of Echoes"): ([], [(1, 0, 0), (1, 0, 0), (2, 1, 0)]),
                 ("Bojuka Bog", "Underground Mortuary"): ([], [(0, 0, 0), (1, 1, 1), (2, 2, 1)]),
                 ("Bojuka Bog", "Castle Locthwain"): ([FILLER, "Swamp"], [(0, 0, 0), (2, 2, 0), (2, 2, 0)]),
                 (AGADEEM, "Hall of Echoes"): ([], [(1, 1, 0), (2, 1, 0), (2, 1, 0)]),
                 (AGADEEM, "Underground Mortuary"): ([], [(1, 1, 0), (1, 1, 0), (2, 2, 1)]),
                 (AGADEEM, "Castle Locthwain"): ([FILLER, "Swamp"], [(1, 1, 0), (2, 2, 0), (3, 3, 0)])}
        for (land, other), (draws, want) in cases.items():
            with self.subTest(land=land, other=other):
                stats = drawn_game([land, other], draws)
                self.assertEqual([turn(stats, t) for t in (1, 2, 3)], want)

    def test_verdant_catacombs_counts_each_of_them(self):
        # A Swamp and a Forest in the library, no Overgrown Tomb. Takenuma,
        # the Bog or Agadeem on turn 1, the Catacombs drawn on turn 2: green
        # is missing: the Forest, {B}{G}. (Uncounted, both are: the Swamp,
        # {B}{B}.)
        for land in (TAKENUMA, "Bojuka Bog", AGADEEM):
            with self.subTest(land=land):
                stats = pinned_game([land] + [FILLER] * 6, ["Swamp", "Forest"] + [FILLER] * 8 + [CATACOMBS, FILLER])
                self.assertEqual(turn(stats, 2), (2, 1, 1))
        # Swamp, Boseiju, the Catacombs drawn on turn 3: none missing: the
        # Swamp, {B}{B}{G}. (Uncounted, green is: the Forest, {B}{G}{G}.)
        with self.subTest(land=BOSEIJU):
            stats = pinned_game(["Swamp", BOSEIJU] + [FILLER] * 5,
                                ["Swamp", "Forest"] + [FILLER] * 7 + [CATACOMBS] + [FILLER] * 2)
            self.assertEqual(turn(stats, 3), (3, 2, 1))

    def test_a_paid_mulligan_bottoms_a_land_of_no_colour_before_takenuma_and_boseiju(self):
        # Two hands of fillers go back; the third, seven lands, bottoms the
        # land the land drop ranks last, the one that makes {C}. Turn 6 has the
        # other six out: five Swamps and Takenuma, or Boseiju.
        for land, other, want in ((TAKENUMA, "Volrath's Stronghold", (6, 6, 0)), (BOSEIJU, "Hall of Echoes", (6, 5, 1))):
            with self.subTest(land=land):
                lands = ["Swamp"] * 5 + [land, other]
                orders = [lands + [FILLER] * 19, lands + [FILLER] * 19, [FILLER] * 19 + lands]
                shuffles = iter(orders)
                with patch.object(random, "shuffle", lambda cards: cards.__setitem__(slice(None), next(shuffles))):
                    stats = sim.ENGINE.run_chunk((list(orders[0]), METADATA, 1))
                self.assertEqual((dict(stats["mulligan_attempts"]), turn(stats, 6)), ({2: 1}, want))


class DryadArborTests(unittest.TestCase):
    def test_dryad_arbor_makes_no_mana_the_turn_it_enters(self):
        # Forest and Dryad Arbor: turn 1 the Forest (the Arbor, a creature,
        # would make nothing then), turn 2 the Arbor, summoning sick: turn 2
        # makes the Forest's {G} only, 1; turn 3 both, 2. The Arbor does not
        # enter tapped: no tapped land drop.
        stats = pinned_game(["Forest", "Dryad Arbor"] + [FILLER] * 5)
        self.assertEqual((first_turns(stats, "mana_by_turn", 3), stats["tapped_land_turns"]),
                         ([1, 1, 2], {1: 0, 2: 0}))


class FetchTests(unittest.TestCase):
    def test_a_fetched_land_enters_as_its_own_text_says(self):
        # Hand: Verdant Catacombs and Bojuka Bog. Turn 1 plays the Catacombs,
        # which finds the library's one Swamp or Forest card, on an empty
        # battlefield (no basic land, no other land). Turn 2 plays Bojuka
        # Bog, tapped: the found land's one mana. Underground Mortuary,
        # Vernal Fen and Turbulent Fen enter tapped: 0 mana on turn 1, a
        # tapped land drop. Dryad Arbor enters untapped but summoning sick:
        # 0 mana, no tapped drop. A Swamp: 1 mana.
        cases = {"Underground Mortuary": ([0, 1], {1: 1, 2: 1}),
                 "Vernal Fen": ([0, 1], {1: 1, 2: 1}),
                 "Turbulent Fen": ([0, 1], {1: 1, 2: 1}),
                 "Dryad Arbor": ([0, 1], {1: 0, 2: 1}),
                 "Swamp": ([1, 1], {1: 0, 2: 1})}
        for found, (mana, tapped) in cases.items():
            with self.subTest(found=found):
                stats = pinned_game(["Verdant Catacombs", "Bojuka Bog"] + [FILLER] * 5,
                                    rest=[found] + [FILLER] * 12)
                self.assertEqual((first_turns(stats, "mana_by_turn", 2), stats["tapped_land_turns"]),
                                 (mana, tapped))

    def test_a_fetched_fen_enters_untapped_once_its_condition_holds(self):
        # Swamp and Forest on turns 1 and 2; turn 3 draws the Catacombs and
        # plays it. Two basic lands are out: Vernal Fen enters untapped, turn 3
        # makes 3. Two other lands: Turbulent Fen enters tapped, 2. With a
        # second Swamp and the Catacombs a turn later, three other lands: it
        # enters untapped, turn 4 makes 4.
        for found, basics, want in (("Vernal Fen", ["Swamp", "Forest"], [1, 2, 3]),
                                    ("Turbulent Fen", ["Swamp", "Forest"], [1, 2, 2]),
                                    ("Turbulent Fen", ["Swamp", "Swamp", "Forest"], [1, 2, 3, 4])):
            with self.subTest(found=found, beside=basics):
                stats = pinned_game(basics + [FILLER] * (7 - len(basics)), rest=[
                    found, *[FILLER] * (11 - len(basics)), "Verdant Catacombs", *[FILLER] * len(basics)])
                self.assertEqual(first_turns(stats, "mana_by_turn", len(want)), want)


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
        with self.assertRaisesRegex(ValueError, "mana_simulation_eternal_harvest.*Probe Land"):
            pinned_game(["Swamp"] * 3 + [FILLER] * 4, rest=["Probe Land"] + [FILLER] * 13, metadata=metadata)

    def test_a_colourless_land_still_reads(self):
        stats = seeded_run(["Hall of Echoes"] * 99)
        self.assertEqual((stats["mana_by_turn"][1], stats["b_by_turn"][1], stats["g_by_turn"][1]),
                         ([1] * GAMES, [0] * GAMES, [0] * GAMES))

    def test_verdant_catacombs_is_still_played_first_by_name(self):
        # Hand: Swamp and Verdant Catacombs; the library's one Swamp or Forest
        # card is a Forest. Turn 1 plays the Catacombs and finds the Forest:
        # {G}, no {B}. Turn 2 adds the Swamp.
        stats = pinned_game(["Swamp", "Verdant Catacombs"] + [FILLER] * 5,
                            rest=["Forest"] + [FILLER] * 12)
        self.assertEqual((stats["b_by_turn"][1], stats["g_by_turn"][1], stats["mana_by_turn"][2]),
                         ([0], [1], [2]))


def played(hand, draws=(), bottom=(), metadata=METADATA):
    """One game: ``hand`` and blanks are the opening seven, ``draws`` the cards
    drawn on turns 1, 2, ..., blanks after them, and ``bottom``, from the
    bottom up, where a search finds it and no draw reaches it."""
    return pinned_game(list(hand) + [BLANK] * (7 - len(hand)),
                       [*bottom, *[BLANK] * (14 - len(draws)), *reversed(draws)], metadata)


def on(stats, *turns):
    """(mana, black, green) on each of ``turns``."""
    return [turn(stats, t) for t in turns]


def payable(stats, *turns):
    """Whether a spell in the hand counts as castable on each of ``turns``."""
    return [stats["castable_spell_by_turn"][t] for t in turns]


class LandDropTests(unittest.TestCase):
    """Which of the lands in the hand is played: one that makes mana this turn
    (Dryad Arbor makes none and goes with those that enter tapped); then the
    most colours that no land out makes; then a real land before Agadeem and
    Hagra Broodpit; then the most colours, the most kinds of mana, {C} one of
    them, and the later name, each land by what it would make on the turn.
    Each game holds two lands that change places if the order did, and reads a
    turn that shows which came first."""

    def test_the_catacombs_go_before_urborg_by_name(self):
        # T1: the Catacombs find the Forest, {G}. T2: Urborg, and the Forest
        # makes {B} or {G}.
        self.assertEqual(on(played([CATACOMBS, URBORG], bottom=["Forest"]), 1, 2), [(1, 0, 1), (2, 2, 1)])

    def test_urborg_goes_after_a_land_of_both_colours_and_before_a_forest(self):
        # T1 the other, the Pathway as its back, {G}, since Urborg in the hand
        # makes {B}. T2 Urborg: {B}, and {B} from the other too.
        for land, want in (("Command Tower", [(1, 1, 1), (2, 2, 1)]), (TOMB, [(1, 1, 1), (2, 2, 1)]),
                           ("Blooming Marsh", [(1, 1, 1), (2, 2, 1)]), (PATHWAY, [(1, 0, 1), (2, 2, 1)]),
                           ("Forest", [(1, 1, 0), (2, 2, 1)])):
            with self.subTest(land=land):
                self.assertEqual(on(played([URBORG, land]), 1, 2), want)
        # T2, beside the Swamp of T1: Woodland Cemetery is untapped, and makes
        # the {G} that is missing.
        self.assertEqual(on(played(["Swamp", CEMETERY], [BLANK, URBORG]), 2, 3), [(2, 2, 1), (3, 3, 1)])

    def test_a_forest_beside_urborg_is_a_land_of_both_colours(self):
        # T1 Urborg. T2 and T3 the Forests, {B} or {G}, by name before Blooming
        # Marsh, untapped then; T4 Hall of Echoes, before the Marsh, tapped with
        # three lands out. (The Marsh on T2: (4, 4, 3).)
        stats = played([URBORG, "Forest", "Forest", HALL], [BLANK, "Blooming Marsh"])
        self.assertEqual(on(stats, 4), [(4, 4, 2)])

    def test_a_forest_and_boseiju_beside_urborg_go_before_a_land_of_one_colour(self):
        # T2: {B} or {G}. The other would make {B} alone, Dryad Arbor nothing.
        for land in ("Forest", BOSEIJU):
            for other in ("Swamp", TAKENUMA, CASTLE, ARBOR):
                with self.subTest(land=land, other=other):
                    self.assertEqual(on(played([URBORG, land, other]), 2), [(2, 2, 1)])

    def test_a_land_of_one_colour_goes_before_a_land_of_no_colour(self):
        # Volrath's Stronghold has the last name of all. T1: the colour; but
        # before Dryad Arbor, which would make nothing, the Stronghold's {C}.
        for land, want in (("Swamp", (1, 1, 0)), ("Forest", (1, 0, 1)), (TAKENUMA, (1, 1, 0)), (BOSEIJU, (1, 0, 1)),
                           (ARBOR, (1, 0, 0))):
            with self.subTest(land=land):
                self.assertEqual(on(played([land, STRONGHOLD]), 1), [want])
        # Castle Locthwain, untapped beside the Swamp of T1.
        self.assertEqual(on(played(["Swamp", CASTLE], [BLANK, STRONGHOLD]), 2), [(2, 2, 0)])

    def test_a_land_of_no_colour_beside_urborg_is_one_of_black(self):
        # T4 Vernal Fen, untapped beside two basic lands. High Market counts
        # one kind of mana, the {B} that Urborg grants (the {C} that its card
        # prints alone does not count beside it), so it goes after both Swamps
        # by name, and on T5; Volrath's Stronghold before them, on T2, so on T4
        # one basic land is out and the second Swamp is played.
        for land, want in ((MARKET, [(4, 4, 1), (5, 5, 1)]), (STRONGHOLD, [(4, 4, 0), (5, 5, 1)])):
            with self.subTest(land=land):
                self.assertEqual(on(played([URBORG, land, "Swamp", "Swamp", VERNAL_FEN]), 4, 5), want)

    def test_an_untapped_land_of_no_colour_goes_before_a_tapped_land_of_both(self):
        # T1: the {C} of Hall of Echoes, each of the others tapped then.
        for land in ("Deathcap Glade", MORTUARY, "Turbulent Fen", VERNAL_FEN, CEMETERY):
            with self.subTest(land=land):
                self.assertEqual(on(played([land, HALL]), 1), [(1, 0, 0)])
        # Blooming Marsh, tapped with three lands out: the Hall on T4, the Marsh
        # on T5, tapped then too.
        marsh = played(["Swamp"] * 3 + [HALL], [BLANK] * 3 + ["Blooming Marsh"])
        self.assertEqual(on(marsh, 4, 5, 6), [(4, 3, 0), (4, 3, 0), (5, 4, 1)])

    def test_a_tapped_land_of_both_colours_goes_before_a_tapped_land_of_one(self):
        # Both enter tapped, T1 and T2 (no Swamp for the Castle). T2 shows the
        # first: {B} or {G}. Hagra Mauling has a later name than the Glade.
        for land in (HAGRA, CRYPT, BOG, CASTLE):
            with self.subTest(land=land):
                self.assertEqual(on(played(["Deathcap Glade", land]), 1, 2), [(0, 0, 0), (1, 1, 1)])


class LandsOutTests(unittest.TestCase):
    """The lands of one game in the order they came out, where no figure of the
    record tells which of two lands of the same mana came first. The order is
    LandDropTests'."""

    def game(self, hand, draws=(), bottom=()):
        """A game with its opening hand kept."""
        order = [*bottom, *[BLANK] * (14 - len(draws)), *reversed(draws), *hand]
        self.assertEqual(len(hand), 7)
        with patch.object(random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
            return sim.ENGINE.commander_mulligan(list(order), METADATA, {
                card for card in order if "Land" in METADATA[card]["type_line"]})

    def lands_out(self, hand, draws=(), bottom=()):
        """The lands out after a turn for each of ``hand`` and ``draws``."""
        game = self.game(hand, draws, bottom)
        for number in range(1, len(hand) + len(draws) + 1):
            game.play_turn(number)
        return game.lands

    def test_the_lands_of_both_colours_that_always_enter_untapped(self):
        # Llanowar Wastes makes {C} too, and so does Twilight Mire once a {B} or
        # a {G} is there to pay for its colours: on T2; then by name.
        self.assertEqual(self.lands_out(
            [TOMB, "Llanowar Wastes", "Undergrowth Stadium", "Nurturing Peatland", MIRE, BLANK, BLANK],
            [PATHWAY, "Command Tower"]),
            ["Llanowar Wastes", MIRE, "Undergrowth Stadium", TOMB, "Nurturing Peatland", PATHWAY, "Command Tower"])

    def test_the_lands_of_both_colours_on_a_condition(self):
        # T1: the Marsh alone would be untapped among those of both colours. T2:
        # one land out, no basic: the Swamp. T3: two out, a Swamp among them:
        # the Cemetery. T4: three out: Turbulent Fen, then the Glade. T6: Vernal Fen would
        # enter tapped beside one basic land: the Forest first.
        self.assertEqual(self.lands_out(
            ["Swamp", CEMETERY, "Turbulent Fen", "Deathcap Glade", "Blooming Marsh", BLANK, BLANK],
            [VERNAL_FEN, "Forest"]),
            ["Blooming Marsh", "Swamp", CEMETERY, "Turbulent Fen", "Deathcap Glade", "Forest", VERNAL_FEN])

    def test_the_untapped_lands_of_one_colour_or_none(self):
        # The Castle would enter tapped until the Swamp of T2 is out. Dryad
        # Arbor, which makes nothing the turn it enters, comes last.
        self.assertEqual(self.lands_out(
            [CASTLE, ARBOR, "Forest", BOSEIJU, PHYREXIAN_TOWER, BLANK, BLANK],
            [STRONGHOLD, "Swamp", TAKENUMA, MARKET, HALL]),
            ["Forest", "Swamp", TAKENUMA, CASTLE, BOSEIJU, STRONGHOLD, PHYREXIAN_TOWER, MARKET, HALL, ARBOR])

    def test_the_same_lands_beside_urborg(self):
        # The Forest and Boseiju make both colours; every other land {B} alone,
        # by name; Dryad Arbor last.
        self.assertEqual(self.lands_out(
            [URBORG, "Forest", BOSEIJU, ARBOR, CASTLE, BLANK, BLANK], ["Swamp", TAKENUMA, STRONGHOLD, MARKET, HALL]),
            [URBORG, "Forest", BOSEIJU, STRONGHOLD, TAKENUMA, "Swamp", MARKET, HALL, CASTLE, ARBOR])

    def test_the_lands_that_enter_tapped(self):
        # No basic land: Vernal Fen would enter tapped on every turn. Hagra
        # Mauling is a spell too.
        self.assertEqual(self.lands_out([HAGRA, BOG, MORTUARY, VERNAL_FEN, CRYPT, BLANK, BLANK]),
                         [VERNAL_FEN, MORTUARY, CRYPT, BOG, HAGRA])

    def test_the_place_of_every_land(self):
        # Every land of the deck, the first to be played first, with nothing
        # out, beside Urborg, beside a Swamp and a Forest, and beside a second
        # Swamp too: of each two that follow one another, both in the hand, the
        # first is played. The other was drawn first, one card more than a turn
        # draws. What moves: the colours that are missing (both; green; none);
        # on a condition Castle Locthwain (a Swamp), Woodland Cemetery (a Swamp
        # or Forest), Deathcap Glade (two lands), Turbulent Fen (three), Vernal
        # Fen (two basics) and Blooming Marsh (two at most); beside Urborg the
        # Forest, which the Catacombs find, and Boseiju make both colours; and
        # Twilight Mire makes {C} alone with nothing out to pay for a colour.
        colourless_too = [MIRE, "Llanowar Wastes"]
        no_colour = [STRONGHOLD, PHYREXIAN_TOWER, MARKET, HALL]
        for out, places in (
                ([], ["Llanowar Wastes", "Undergrowth Stadium", TOMB, "Nurturing Peatland", PATHWAY, "Command Tower",
                      "Blooming Marsh", CATACOMBS, URBORG, TAKENUMA, "Swamp", "Forest", BOSEIJU, AGADEEM, STRONGHOLD,
                      MIRE, PHYREXIAN_TOWER, MARKET, HALL, CEMETERY, VERNAL_FEN, MORTUARY, "Turbulent Fen",
                      "Deathcap Glade", ARBOR, CRYPT, CASTLE, BOG, HAGRA]),
                ([URBORG], [*colourless_too, CEMETERY, CATACOMBS, "Undergrowth Stadium", TOMB, "Nurturing Peatland",
                            "Forest", PATHWAY, "Command Tower", BOSEIJU, "Blooming Marsh", STRONGHOLD, TAKENUMA,
                            "Swamp", PHYREXIAN_TOWER, MARKET, HALL, CASTLE, AGADEEM, VERNAL_FEN, MORTUARY,
                            "Turbulent Fen", ARBOR, "Deathcap Glade", CRYPT, BOG, HAGRA]),
                (["Swamp", "Forest"], [*colourless_too, CEMETERY, VERNAL_FEN, "Undergrowth Stadium", TOMB,
                                       "Nurturing Peatland", "Deathcap Glade", PATHWAY, "Command Tower",
                                       "Blooming Marsh", CATACOMBS, URBORG, TAKENUMA, "Swamp", "Forest", CASTLE,
                                       BOSEIJU, *no_colour, AGADEEM, MORTUARY, "Turbulent Fen", ARBOR, CRYPT, BOG,
                                       HAGRA]),
                (["Swamp", "Swamp", "Forest"], [
                    *colourless_too, CEMETERY, VERNAL_FEN, "Undergrowth Stadium", "Turbulent Fen", TOMB,
                    "Nurturing Peatland", "Deathcap Glade", PATHWAY, "Command Tower", CATACOMBS, URBORG, TAKENUMA,
                    "Swamp", "Forest", CASTLE, BOSEIJU, *no_colour, AGADEEM, MORTUARY, "Blooming Marsh", ARBOR, CRYPT,
                    BOG, HAGRA])):
            self.assertEqual(DECK_LANDS - set(places), set(out) & {URBORG})
            for first, second in zip(places, places[1:]):
                with self.subTest(out=out, first=first, second=second):
                    game = self.game([BLANK] * 7, [*out, second, first], ["Forest"])
                    for number in range(1, len(out) + 1):
                        game.play_turn(number)
                    game.draw()
                    game.play_turn(len(out) + 1)
                    # The Catacombs find the Forest at the library's bottom.
                    self.assertEqual(game.lands, [*out, "Forest" if first == CATACOMBS else first])

    def test_what_every_land_counts_as_for_a_search(self):
        # The land alone, then the Catacombs. Of black, green is missing: the
        # Forest. Of green: the Swamp, or Overgrown Tomb for its life. Of both:
        # a basic, which costs no life, the Swamp by name. Of none, Twilight
        # Mire alone among them: the Tomb, both colours.
        black = [TAKENUMA, "Swamp", CASTLE, BOG, CRYPT, AGADEEM, HAGRA]
        green = ["Forest", BOSEIJU, ARBOR]
        either = ["Command Tower", "Llanowar Wastes", "Nurturing Peatland", TOMB, "Undergrowth Stadium",
                  "Blooming Marsh", "Deathcap Glade", "Turbulent Fen", MORTUARY, VERNAL_FEN, CEMETERY]
        neither = [HALL, MARKET, PHYREXIAN_TOWER, STRONGHOLD, MIRE]
        self.assertEqual({*black, *green, *either, *neither}, DECK_LANDS - {PATHWAY, CATACOMBS, URBORG})
        for lands, want in ((black, ["Forest", "Forest"]), (green, ["Swamp", TOMB]), (either, ["Swamp", "Forest"]),
                            (neither, [TOMB, TOMB])):
            for land in lands:
                with self.subTest(land=land):
                    self.assertEqual([self.lands_out([BLANK] * 7, [land, CATACOMBS], library)[-1]
                                      for library in (["Forest", "Swamp", TOMB], ["Forest", TOMB])], want)


class LandTests(unittest.TestCase):
    """What each land makes and how it enters, alone and beside others."""

    def test_what_each_land_that_enters_untapped_makes_alone(self):
        both = ("Blooming Marsh", "Command Tower", "Llanowar Wastes", "Nurturing Peatland", TOMB,
                "Undergrowth Stadium")
        makes = {"Swamp": (1, 1, 0), URBORG: (1, 1, 0), TAKENUMA: (1, 1, 0), PATHWAY: (1, 1, 0),
                 AGADEEM: (1, 1, 0), "Forest": (1, 0, 1), BOSEIJU: (1, 0, 1), **dict.fromkeys(both, (1, 1, 1)),
                 MIRE: (1, 0, 0), HALL: (1, 0, 0), MARKET: (1, 0, 0), PHYREXIAN_TOWER: (1, 0, 0), STRONGHOLD: (1, 0, 0)}
        for land, want in makes.items():
            with self.subTest(land=land):
                stats = played([land])
                self.assertEqual((turn(stats, 1), stats["tapped_land_turns"]), (want, {1: 0, 2: 0}))

    def test_a_land_with_a_condition_enters_untapped_once_it_holds(self):
        # Seven blanks, then a land drawn and played a turn, the one named last:
        # the turn it enters, and the next.
        swamp, forest = "Swamp", "Forest"
        cases = {
            # "unless you control two or fewer other lands"
            "Marsh, two others": ([swamp, swamp, "Blooming Marsh"], [(3, 3, 1), (3, 3, 1)]),
            "Marsh, three others": ([swamp] * 3 + ["Blooming Marsh"], [(3, 3, 0), (4, 4, 1)]),
            # "unless you control a Swamp or a Forest": the land type
            "Cemetery, a Swamp": ([swamp, CEMETERY], [(2, 2, 1), (2, 2, 1)]),
            "Cemetery, a Forest": ([forest, CEMETERY], [(2, 1, 2), (2, 1, 2)]),
            "Cemetery, a Swamp not basic": ([MORTUARY, CEMETERY], [(2, 2, 2), (2, 2, 2)]),
            "Cemetery, Dryad Arbor": ([ARBOR, CEMETERY], [(2, 1, 2), (2, 1, 2)]),
            "Cemetery, two lands of neither type": ([TAKENUMA, PATHWAY, CEMETERY], [(2, 1, 1), (3, 2, 2)]),
            # "unless you control two or more other lands"
            "Glade, two others": ([swamp, swamp, "Deathcap Glade"], [(3, 3, 1), (3, 3, 1)]),
            "Glade, one other": ([swamp, "Deathcap Glade"], [(1, 1, 0), (2, 2, 1)]),
            # "unless you control two or more basic lands"
            "Vernal Fen, two basics": ([swamp, forest, VERNAL_FEN], [(3, 2, 2), (3, 2, 2)]),
            "Vernal Fen, one basic of two": ([swamp, MORTUARY, VERNAL_FEN], [(2, 2, 1), (3, 3, 2)]),
            # "unless your opponents control eight or more lands": read as the
            # fourth land or later, not the fourth turn
            "Turbulent Fen, three others": ([swamp] * 3 + ["Turbulent Fen"], [(4, 4, 1), (4, 4, 1)]),
            "Turbulent Fen, two others": ([swamp, swamp, "Turbulent Fen"], [(2, 2, 0), (3, 3, 1)]),
            "Turbulent Fen, two others on turn four": ([swamp, swamp, BLANK, "Turbulent Fen"], [(2, 2, 0), (3, 3, 1)]),
            # "unless you control a Swamp"
            "Castle, a Swamp": ([swamp, CASTLE], [(2, 2, 0), (2, 2, 0)]),
            "Castle, a Swamp not basic": ([TOMB, CASTLE], [(2, 2, 1), (2, 2, 1)]),
            "Castle, a Forest": ([forest, CASTLE], [(1, 0, 1), (2, 1, 1)]),
            "Castle, a land of black that is no Swamp": ([TAKENUMA, CASTLE], [(1, 1, 0), (2, 2, 0)]),
        }
        for name, (draws, want) in cases.items():
            with self.subTest(name):
                self.assertEqual(on(played([], draws), len(draws), len(draws) + 1), want)

    def test_a_land_that_enters_tapped_always_does(self):
        # T3, two Swamps out: nothing from it, and its mana on T4.
        for land, want in ((HAGRA, (3, 3, 0)), (BOG, (3, 3, 0)), (CRYPT, (3, 3, 0)), (MORTUARY, (3, 3, 1))):
            with self.subTest(land=land):
                self.assertEqual(on(played(["Swamp", "Swamp"], [BLANK, BLANK, land]), 3, 4), [(2, 2, 0), want])

    def test_twilight_mire_takes_a_black_or_a_green_for_two_of_either(self):
        # "{T}: Add {C}. {B/G}, {T}: Add {B}{B}, {B}{G}, or {G}{G}." Beside a
        # Swamp, on T2: its {B} pays for two, each {B} or {G}; one pays
        # Llanowar Elves, which the Swamp alone did not on T1. T3 (no land): the
        # {B} or the Elves' {G} pays, so the third mana is {G}, or {B}. Beside
        # High Market, {C}: the Mire is the T1 land, {C}, then two {C}, and the
        # Elves wait.
        for land, want in (("Swamp", [(1, 1, 0), (2, 2, 2), (3, 3, 3)]), (MARKET, [(1, 0, 0), (2, 0, 0), (2, 0, 0)])):
            with self.subTest(beside=land):
                self.assertEqual(on(played([land, MIRE, ELVES]), 1, 2, 3), want)

    def test_twilight_mire_pays_for_the_card_and_for_the_next(self):
        # T3: the Forest pays the Mire, and High Market's {C} and a {B} of the
        # Mire's pay The Soul Stone {1}{B}, drawn. The Mire's {G} is left beside the
        # Stone's {B}: Assassin's Trophy {B}{G}. T4 (no land): the four, the
        # Stone's among them.
        self.assertEqual([METADATA[card]["mana_cost"] for card in (STONE, "Assassin's Trophy")], ["{1}{B}", "{B}{G}"])
        hand, draws = ["Forest", MIRE, MARKET], [BLANK, BLANK, STONE]
        self.assertTrue(left_pays(sim, "Assassin's Trophy", 3, hand, draws, metadata=METADATA))
        self.assertEqual(on(played(hand, draws), 3, 4), [(3, 2, 2), (4, 3, 3)])

    def test_phyrexian_tower_sacrifices_no_creature(self):
        # T2: the Forest, the Tower's {C} and the Elves' {G}: three mana. "{T},
        # Sacrifice a creature: Add {B}{B}" would make black.
        self.assertEqual(on(played(["Forest", ELVES, PHYREXIAN_TOWER]), 2), [(3, 0, 2)])


class DryadArborRuleTests(unittest.TestCase):
    """A Land Creature — Forest Dryad: no mana the turn it enters, never a
    tapped land drop, a Forest that a search and a condition see."""

    def test_it_makes_its_green_from_the_turn_after_it_enters(self):
        # Alone, T1 and T2, neither land drop tapped.
        stats = played([ARBOR])
        self.assertEqual((on(stats, 1, 2), stats["tapped_land_turns"]), ([(0, 0, 0), (1, 0, 1)], {1: 0, 2: 0}))

    def test_it_goes_after_a_land_that_makes_mana(self):
        # T1 Boseiju, though its name is the earlier; T2 the Arbor, sick; T3
        # both.
        self.assertEqual(on(played([ARBOR, BOSEIJU]), 1, 2, 3), [(1, 0, 1), (1, 0, 1), (2, 0, 2)])

    def test_beside_urborg_it_goes_after_a_swamp_and_the_castle(self):
        # It would make {B} or {G}, a missing colour, but not this turn.
        for land in ("Swamp", CASTLE):
            with self.subTest(land=land):
                self.assertEqual(on(played([URBORG, ARBOR, land]), 2, 3, 4), [(2, 2, 0), (2, 2, 0), (3, 3, 1)])

    def test_beside_urborg_a_search_finds_the_forest(self):
        # Urborg, the Forest and the Arbor: no colour is missing, and a Forest
        # beside Urborg makes both, the Swamp {B} alone.
        catacombs = played([URBORG, "Forest", ARBOR], [BLANK] * 3 + [CATACOMBS], ["Swamp", "Forest"])
        self.assertEqual(on(catacombs, 4), [(4, 4, 3)])
        elder = played([URBORG, "Forest", ARBOR], [BLANK] * 3 + [ELDER], ["Swamp", "Forest"])
        self.assertEqual(on(elder, 4, 5), [(3, 3, 2), (4, 4, 3)])

    def test_the_catacombs_find_it_last_and_it_is_sick_then_too(self):
        # T1: the only Forest of the library. T2: Boseiju, drawn, too.
        stats = played([CATACOMBS], [BLANK, BOSEIJU], [ARBOR])
        self.assertEqual((on(stats, 1, 2), stats["tapped_land_turns"]), ([(0, 0, 0), (2, 0, 2)], {1: 0, 2: 0}))
        # Overgrown Tomb and the Swamp, untapped, before it.
        self.assertEqual(on(played([CATACOMBS], bottom=[ARBOR, TOMB]), 1), [(1, 1, 1)])
        self.assertEqual(on(played([CATACOMBS], bottom=["Swamp", ARBOR]), 1), [(1, 1, 0)])


class PathwayFaceTests(unittest.TestCase):
    """"{T}: Add {B}." or, on its back, "{T}: Add {G}.": the face whose colour
    the lands out lack; when they lack both or neither, the one that fewer of
    the hand's other lands make, else the front."""

    def test_the_face_is_the_colour_the_lands_out_lack(self):
        self.assertEqual(on(played([PATHWAY, HALL]), 1), [(1, 1, 0)])                     # both lacking
        self.assertEqual(on(played([HALL], [BLANK, PATHWAY]), 2), [(2, 1, 0)])            # both, beside {C}
        self.assertEqual(on(played(["Swamp"], [BLANK, PATHWAY]), 2), [(2, 1, 1)])         # green lacking
        self.assertEqual(on(played(["Forest"], [BLANK, PATHWAY]), 2), [(2, 1, 1)])        # black lacking
        self.assertEqual(on(played(["Swamp", "Forest"], [BLANK, BLANK, PATHWAY]), 3), [(3, 2, 1)])

    def test_in_the_hand_it_is_a_land_of_both_colours(self):
        # T1: before the Swamp, two missing colours to one: its back, {G}, since
        # the hand makes {B}; before a Forest its front. (After the Swamp: (1, 1, 0).)
        self.assertEqual(on(played([PATHWAY, "Swamp"]), 1, 2), [(1, 0, 1), (2, 1, 1)])
        self.assertEqual(on(played([PATHWAY, "Forest"]), 1, 2), [(1, 1, 0), (2, 1, 1)])

    def test_urborg_leaves_it_the_face_it_was_played_as(self):
        # T1 the front, {B}; T2 Urborg: {B}{B}. As its back, played on T2
        # beside a Swamp, it makes {B} or {G} once Urborg is out, T3.
        self.assertEqual(on(played([PATHWAY], [BLANK, URBORG]), 1, 2), [(1, 1, 0), (2, 2, 0)])
        self.assertEqual(on(played(["Swamp"], [BLANK, PATHWAY, URBORG]), 2, 3), [(2, 1, 1), (3, 3, 1)])

    def test_the_catacombs_count_it_as_the_face_it_was_played_as(self):
        # T2: its front: green is missing: the Forest. Were it of both colours,
        # the later name would be found, the Swamp: (2, 2, 0).
        self.assertEqual(on(played([PATHWAY], [BLANK, CATACOMBS], ["Swamp", "Forest"]), 2), [(2, 1, 1)])


class CatacombsTests(unittest.TestCase):
    """"Search your library for a Swamp or Forest card, put it onto the
    battlefield". It finds a land that makes mana this turn; of those the one
    that makes the most colours no land out makes; of those one that costs no
    life (Overgrown Tomb costs 2). ``bottom`` is written from the library's
    bottom up, which changes no find."""

    def found(self, hand, library, want):
        """The Catacombs are drawn on the turn after the lands in ``hand`` are
        out."""
        number = len(hand) + 1
        for bottom in (library, library[::-1]):
            with self.subTest(out=hand, library=bottom):
                self.assertEqual(on(played(hand, [BLANK] * len(hand) + [CATACOMBS], bottom), number), [want])

    def test_overgrown_tomb_where_it_brings_a_colour_more(self):
        self.found([], ["Swamp", "Forest", TOMB], (1, 1, 1))
        self.found([MARKET], ["Swamp", "Forest", TOMB], (2, 1, 1))
        # Black alone missing, and no Swamp left.
        self.found(["Forest"], ["Forest", TOMB], (2, 1, 2))

    def test_a_basic_where_it_does_the_same_job(self):
        # The colour missing; none missing, the later name. (The Tomb would be
        # of both colours.)
        self.found(["Swamp"], ["Swamp", "Forest", TOMB], (2, 1, 1))
        self.found(["Forest"], ["Swamp", "Forest", TOMB], (2, 1, 1))
        self.found(["Swamp", "Forest"], ["Swamp", "Forest", TOMB], (3, 2, 1))

    def test_a_land_that_would_enter_tapped_last(self):
        # T1: the Swamp, {B}, not one of the Fens or the Mortuary, of both
        # colours.
        for land in (VERNAL_FEN, "Turbulent Fen", MORTUARY):
            self.found([], [land, "Swamp"], (1, 1, 0))
        # T4, no colour missing: the Mortuary after the Forest; Vernal Fen,
        # untapped beside two basics and of both colours, before it.
        self.found(["Swamp", "Forest", MARKET], [MORTUARY, "Forest"], (4, 1, 2))
        self.found(["Swamp", "Forest", MARKET], [VERNAL_FEN, "Forest"], (4, 2, 2))

    def test_with_nothing_to_find_it_goes_last(self):
        # T1: the Swamp; no land of the types is in the library. T2: the
        # Catacombs, nothing.
        stats = played([CATACOMBS, "Swamp"])
        self.assertEqual((on(stats, 1, 2), stats["tapped_land_turns"]), ([(1, 1, 0), (1, 1, 0)], {1: 0, 2: 0}))


class LandSearchTests(unittest.TestCase):
    """Sakura-Tribe Elder ({1}{G}) and Simulacrum Shaper ({1}{G}{G}) put a
    basic land out tapped: of a colour that no land out makes; with none
    missing the Swamp, the later name, and the other when none is left.
    ``bottom`` is written from the library's bottom up."""

    def test_the_elder_finds_the_missing_colour(self):
        cases = {
            # T2 two Forests pay it: no land of black. The turn's black is 0:
            # the Swamp enters tapped.
            "no black": (["Forest", "Forest", ELDER], (), ["Forest", "Swamp"], (2, 3), [(2, 0, 2), (3, 1, 2)]),
            "a tie": (["Swamp", "Forest", ELDER], (), ["Forest", "Swamp"], (3,), [(3, 2, 1)]),
            "a tie of lands of both": (["Command Tower", "Llanowar Wastes", ELDER], (), ["Forest", "Swamp"], (3,),
                                       [(3, 3, 2)]),
            # T3 draws it: two of black, one of green: green is not missing.
            "none missing": (["Swamp", "Swamp", "Forest"], (BLANK, BLANK, ELDER), ["Swamp", "Forest"], (4,),
                                  [(4, 3, 1)]),
            "no Swamp left": (["Forest", "Forest", ELDER], (), ["Forest"], (3,), [(3, 0, 3)]),
            "no Forest left": (["Swamp", "Swamp", "Forest"], (BLANK, BLANK, ELDER), ["Swamp"], (4,), [(4, 3, 1)]),
        }
        for name, (hand, draws, bottom, turns, want) in cases.items():
            with self.subTest(name):
                self.assertEqual(on(played(hand, draws, bottom), *turns), want)

    def test_the_shaper_finds_the_missing_colour(self):
        # T3 casts it.
        for name, hand, bottom, want in (
                ("no black", ["Forest"] * 3, ["Forest", "Swamp"], [(3, 0, 3), (4, 1, 3)]),
                ("a tie", ["Command Tower", "Llanowar Wastes", TOMB], ["Forest", "Swamp"], [(3, 3, 3), (4, 4, 3)]),
                ("none missing", ["Swamp", "Command Tower", "Llanowar Wastes"], ["Swamp", "Forest"],
                 [(3, 3, 2), (4, 4, 2)])):
            with self.subTest(name):
                self.assertEqual(on(played(hand + [SHAPER], bottom=bottom), 3, 4), want)

    def test_neither_finds_a_land_that_is_not_basic(self):
        # "a basic land card": with Overgrown Tomb alone in the library, a Swamp
        # Forest, neither is cast. T4: the three Forests, one point, no mana of
        # theirs spent; the card in the hand, the Tomb in the library.
        for card in (ELDER, SHAPER):
            with self.subTest(card=card):
                order = [TOMB] + [BLANK] * 13 + [card] + [BLANK] * 3 + ["Forest"] * 3
                with patch.object(random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
                    game = sim.ENGINE.commander_mulligan(list(order), METADATA, {"Forest", TOMB})
                self.assertEqual(Counter(game.hand), {"Forest": 3, BLANK: 3, card: 1})
                for number in (1, 2, 3, 4):
                    game.play_turn(number)
                self.assertEqual([sorted(point.pools[0]) for point in game.points], [[G, G, G]])
                self.assertEqual((game.lands, card in game.hand, game.library[0]), (["Forest"] * 3, True, TOMB))

    def test_both_are_cast_in_one_turn_and_the_second_finds_what_the_first_left(self):
        # T1 Swamp; T2 Forest and Llanowar Elves; T3 Hall of Echoes: the Birds
        # take one of the two {G}, so the Shaper waits. T4 Bojuka Bog, tapped,
        # and the Elder drawn: {B}{G}{C}, the Elves' {G} and the Birds' mana pay
        # {1}{G}, then {1}{G}{G}. The Elder finds the Swamp, the Shaper the
        # Forest. T5: six lands, the Elves and the Birds. (One search alone:
        # seven mana.)
        stats = played(["Swamp", "Forest", HALL, BOG, SHAPER], [BLANK, ELVES, BIRDS, ELDER], ["Forest", "Swamp"])
        self.assertEqual(on(stats, 4, 5), [(5, 2, 3), (8, 4, 4)])


class CastOrderTests(unittest.TestCase):
    """A turn casts, each from the mana the ones before it leave: Sol Ring {1},
    The Soul Stone {1}{B}, Llanowar Elves {G}, Birds of Paradise {G},
    Sakura-Tribe Elder {1}{G}, Simulacrum Shaper {1}{G}{G}."""

    def test_sol_ring_goes_first(self):
        # T1: the Forest pays it: {C}{C}. The Elves would leave no mana.
        self.assertEqual(on(played(["Forest", SOL_RING, ELVES]), 1), [(2, 0, 1)])
        # T2: it takes the Swamp's {B} and leaves {G}{C}{C}, which do not pay
        # the Stone. The Stone first: two mana at most.
        self.assertEqual(on(played(["Swamp", "Forest", STONE], [BLANK, SOL_RING]), 2), [(3, 1, 1)])

    def test_the_soul_stone_goes_before_the_elves(self):
        # T2: both lands pay the Stone; T3: {B}{G} and its {B}. The Elves
        # first: (3, 1, 2).
        self.assertEqual(on(played(["Swamp", "Forest", STONE], [BLANK, ELVES]), 3), [(3, 2, 1)])

    def test_the_elves_go_before_the_birds(self):
        # T1: one {G}. T2: the Elves' {G}. The Birds would make black.
        self.assertEqual(on(played(["Forest", ELVES, BIRDS]), 2), [(2, 0, 2)])

    def test_the_mana_creatures_go_before_the_elder(self):
        # T2: two Forests pay the creature, and the Elder waits. T3: the
        # creature's mana. The Elder first, the Swamp it finds: (3, 1, 2).
        for creature, want in ((ELVES, (3, 0, 3)), (BIRDS, (3, 1, 3))):
            with self.subTest(creature=creature):
                self.assertEqual(on(played(["Forest", "Forest", ELDER], [BLANK, creature], ["Swamp"]), 3), [want])

    def test_the_elder_goes_before_the_shaper(self):
        # T4: two Swamps and two Forests pay the Elder ({1}{G}), and one {G} is
        # left: the Shaper waits; the Swamp. T5: the Birds take a {G}: it waits
        # again. T6: both {G} are free, for the Shaper: a Swamp. T7: six lands
        # and the Birds. The Shaper on T4, both would be cast by T5: seven mana
        # on T6.
        stats = played(["Swamp", "Swamp", "Forest", "Forest", SHAPER], [BLANK] * 3 + [ELDER, BIRDS],
                       ["Swamp", "Forest", "Swamp", "Forest"])
        self.assertEqual([turn(stats, t)[0] for t in (4, 5, 6, 7)], [4, 5, 6, 7])


class ManaCardTests(unittest.TestCase):
    """What the rocks and the mana creatures make, and from when."""

    def test_sol_ring_makes_no_colour_from_the_turn_it_is_cast(self):
        self.assertEqual(on(played(["Forest", SOL_RING]), 1, 2), [(2, 0, 1), (3, 0, 1)])

    def test_the_soul_stone_makes_black_alone(self):
        # T2: the Swamp and High Market pay it. T3 (no land).
        self.assertEqual(on(played(["Swamp", MARKET, STONE]), 2, 3), [(2, 1, 0), (3, 2, 0)])

    def test_a_mana_creature_makes_nothing_the_turn_it_is_cast(self):
        # T1: the Forest pays it: {G} before, no mana after. T2 (no land): the
        # Elves' {G}, the Birds' {B} or {G}, "one mana of any color" in this
        # deck's two.
        for creature, second in ((ELVES, G), (BIRDS, B | G)):
            with self.subTest(creature=creature):
                order = [BLANK] * 19 + ["Forest", creature]
                with patch.object(random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
                    game = sim.ENGINE.commander_mulligan(list(order), METADATA, {"Forest"})
                points = []
                for number in (1, 2):
                    game.play_turn(number)
                    points.append([sorted(point.pools[0]) for point in game.points])
                self.assertEqual(points, [[[G], []], [sorted([G, second])]])


class MulliganTests(unittest.TestCase):
    """The sources are the lands and, where the hand can cast them, the two
    rocks, Llanowar Elves and Birds of Paradise. A hand is drawn again at most
    twice; the first is free, the second bottoms one card."""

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
        with patch.object(random, "shuffle", dealt):
            stats = sim.ENGINE.run_chunk((list(deck.elements()), METADATA, 1))
        self.assertEqual(left, [])
        return stats

    def test_which_hands_are_drawn_again(self):
        # A Swamp casts Sol Ring, a Forest the creatures of {G}; neither casts
        # The Soul Stone {1}{B}. The Elder and the Shaper search for a land and
        # Ashnod's Altar is not read: none is a source. More than five lands go
        # back.
        for hand in (["Swamp", SOL_RING], ["Forest", ELVES], ["Forest", BIRDS], ["Swamp", CATACOMBS],
                     ["Swamp", AGADEEM], ["Swamp"] * 5):
            with self.subTest(hand=hand):
                self.assertEqual(self.hands(hand)["mulligan_attempts"], {0: 1})
        for hand in (["Swamp", ELDER], ["Swamp", SHAPER], ["Swamp", "Ashnod's Altar"], ["Swamp"], [ELVES], [],
                     ["Swamp", STONE], ["Swamp", ELVES], ["Swamp", BIRDS], [ELVES, BIRDS], ["Swamp"] * 6,
                     ["Swamp"] * 7):
            with self.subTest(hand=hand):
                self.assertEqual(self.hands(hand, ["Swamp"] * 2)["mulligan_attempts"], {1: 1})

    def test_the_first_is_free(self):
        # The second seven, kept whole: five Swamps, one a turn, Sol Ring and
        # The Soul Stone. T5: 5, {C}{C} and {B}. (One card on the bottom: a
        # Swamp, 7.)
        stats = self.hands([], ["Swamp"] * 5 + [SOL_RING, STONE])
        self.assertEqual((stats["hand_land_counts"], on(stats, 5)), ({5: 1}, [(8, 6, 0)]))

    def test_the_second_bottoms_the_dearest_card_that_is_no_source(self):
        # The third hand holds Bitterblossom ({1}{B}), Entomb ({B}), a Swamp and
        # blanks (mana value 0), and is kept at one source. Bitterblossom goes
        # to the bottom of nine cards and is drawn on T10; Entomb stays,
        # castable on T1. Without it nothing is until T10.
        hand = ["Swamp", "Bitterblossom"]
        with_it = self.hands([], [], hand + ["Entomb"], draws=["Swamp"])
        without = self.hands([], [], hand, draws=["Swamp"])
        self.assertEqual((with_it["mulligan_attempts"], payable(with_it, 1, 2)), ({2: 1}, [1, 1]))
        self.assertEqual(payable(without, *range(1, 11)), [0] * 9 + [1])

    def test_a_source_the_hand_can_cast_stays_while_it_holds_another_card(self):
        # A blank goes, of mana value 0, not the source: it is cast. With no
        # land in the hand the source goes, and the lands drawn are alone.
        for source, lands, number, want, alone in (
                (ELVES, ["Forest"], 2, (2, 0, 2), (1, 0, 1)), (BIRDS, ["Forest"], 2, (2, 1, 2), (1, 0, 1)),
                (SOL_RING, ["Forest"], 1, (2, 0, 1), (1, 0, 1)),
                (STONE, ["Swamp", "Swamp"], 3, (3, 3, 0), (2, 2, 0))):
            with self.subTest(source=source):
                self.assertEqual([on(self.hands([], [], [*lands, source]), number),
                                  on(self.hands([], [], [source], draws=lands), number)], [[want], [alone]])
        # The Elder is none and goes: T2 does not cast it, and the Swamp stays
        # in the library.
        elder = self.hands([], [], ["Forest", "Forest", ELDER], draws=[BLANK] * 8 + ["Swamp"])
        self.assertEqual(on(elder, 3), [(2, 0, 2)])

    def test_a_hand_of_sources_with_five_lands_bottoms_its_lowest_land(self):
        # As the land drop places them on an empty battlefield. The Bog and the
        # Castle would both enter tapped; the Bog's is the earlier name: it
        # goes, and T6 plays the Castle, untapped beside the Swamps.
        tapped = self.hands([], [], [CASTLE, BOG] + ["Swamp"] * 5)
        self.assertEqual((tapped["hand_land_counts"], on(tapped, 6)), ({6: 1}, [(6, 6, 0)]))
        # Dryad Arbor ties the Forests, by the earlier name.
        arbor = self.hands([], [], [ARBOR] + ["Forest"] * 6)
        self.assertEqual((arbor["hand_land_counts"], on(arbor, 6)), ({6: 1}, [(6, 0, 6)]))
        # Five lands and two sources: the Bog, not Sol Ring or The Soul Stone.
        # T1: Sol Ring. T5 (no land): four Swamps, {C}{C} and the Stone's {B}.
        sources = self.hands([], [], [BOG] + ["Swamp"] * 4 + [SOL_RING, STONE])
        self.assertEqual((sources["hand_land_counts"], on(sources, 1, 5)), ({4: 1}, [(2, 1, 0), (7, 5, 0)]))

    def test_a_hand_of_sources_with_four_lands_bottoms_its_dearest_source(self):
        # The Soul Stone, of two. T1 Sol Ring, T3 the Elves; T4: two Swamps, two
        # Forests, {C}{C} and the Elves' {G}.
        stats = self.hands([], [], [ELVES, STONE, SOL_RING, "Swamp", "Swamp", "Forest", "Forest"])
        self.assertEqual((stats["hand_land_counts"], on(stats, 4)), ({4: 1}, [(7, 2, 3)]))


class CostTests(unittest.TestCase):
    """What a turn's mana pays for: with no Twilight Mire out, generic takes
    {C}, then {B}, then {G}, then mana of either colour."""

    def test_the_mana_that_pays_generic(self):
        # Two lands on T1 and T2, and Sol Ring ({1}) on T2: two mana before it,
        # and after it {C}{C} beside the mana it left, which pay {2} and that
        # mana's colour: Toxic Deluge ({2}{B}) or Reclamation Sage ({2}{G}).
        self.assertEqual([METADATA[card]["mana_cost"] for card in ("Toxic Deluge", "Reclamation Sage")],
                         ["{2}{B}", "{2}{G}"])
        for hand, left in ((["Swamp", HALL], (1, 0)), (["Forest", HALL], (0, 1)),      # {C} pays
                           (["Swamp", "Forest"], (0, 1)),                              # {B} pays
                           (["Swamp", "Command Tower"], (1, 1)), (["Forest", "Command Tower"], (1, 1))):
            with self.subTest(hand=hand):
                paid = [left_pays(sim, spell, 2, hand, [BLANK, SOL_RING], metadata=METADATA)
                        for spell in ("Toxic Deluge", "Reclamation Sage")]
                self.assertEqual(tuple(paid), left)

    def test_the_turn_that_pays_for_meren(self):
        # {2}{B}{G}. Four lands with both colours: T4, and four mana on T5 too.
        # Two lands of both colours beside two of {C}: T4. One colour alone, or
        # one land of both beside three of {C}: never.
        both = played(["Swamp", "Swamp", "Forest", MARKET])
        self.assertEqual((both["commander_castable_turn"], on(both, 5)), ([4], [(4, 2, 1)]))
        self.assertEqual([both["commander_by_turn"][t] for t in (3, 4, 10)], [0, 1, 1])
        for hand, want in ((["Command Tower", "Llanowar Wastes", MARKET, HALL], [4]), (["Swamp"] * 5, []),
                           (["Forest"] * 5, []), (["Command Tower", MARKET, HALL, STRONGHOLD], [])):
            with self.subTest(hand=hand):
                self.assertEqual(played(hand)["commander_castable_turn"], want)

    def test_meren_is_never_cast(self):
        # T4: four lands that pay for her, one point, all four mana left. Cast,
        # she would leave a second point, of none.
        order = [BLANK] * 17 + ["Swamp", "Swamp", "Forest", MARKET]
        with patch.object(random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
            game = sim.ENGINE.commander_mulligan(list(order), METADATA, {"Swamp", "Forest", MARKET})
        for number in (1, 2, 3, 4):
            game.play_turn(number)
        self.assertEqual([len(point.pools[0]) for point in game.points], [4])

    def test_a_spell_is_castable_at_its_printed_front_cost(self):
        # Emeritus of Woe {3}{B}, not the {1}{B} of its other half. Overlord of
        # the Balemurk {3}{B}{B}, its impending {1}{B} not read. Deadly Rollick
        # {3}{B}, though free beside a commander. Diabolic Intent {1}{B}, with
        # no creature to sacrifice.
        for spell, want in (("Emeritus of Woe", [0, 0, 0, 1, 1]), ("Overlord of the Balemurk", [0, 0, 0, 0, 1]),
                            ("Deadly Rollick", [0, 0, 0, 1, 1]), ("Diabolic Intent", [0, 1, 1, 1, 1])):
            with self.subTest(spell=spell):
                self.assertEqual(payable(played(["Swamp"] * 5 + [spell]), 1, 2, 3, 4, 5), want)

    def test_x_is_nothing(self):
        # Walking Ballista {X}{X}: castable from T1, with no mana at all (both
        # lands enter tapped).
        self.assertEqual(METADATA["Walking Ballista"]["mana_cost"], "{X}{X}")
        stats = played([BOG, CRYPT, "Walking Ballista"])
        self.assertEqual((on(stats, 1), payable(stats, 1)), ([(0, 0, 0)], [1]))

    def test_a_mana_card_counts_as_a_castable_spell(self):
        # T4: two Swamps and two Forests pay the one drawn.
        for card in (SOL_RING, STONE, ELVES, BIRDS, ELDER, SHAPER):
            with self.subTest(card=card):
                stats = played(["Swamp", "Swamp", "Forest", "Forest"], [BLANK] * 3 + [card])
                self.assertEqual(payable(stats, 3, 4), [0, 1])

    def test_a_spell_that_is_a_land_on_its_back_is_a_castable_spell(self):
        # Agadeem's Awakening {X}{B}{B}{B} and Hagra Mauling {2}{B}{B}, in the
        # hand while the Swamps are played.
        for card, swamps in ((AGADEEM, 3), (HAGRA, 4)):
            with self.subTest(card=card):
                self.assertEqual(payable(played(["Swamp"] * swamps + [card]), swamps - 1, swamps), [0, 1])

    def test_the_composition_counts_the_mana_creatures_among_the_spells(self):
        # No game shows it: the groups are what simulation.json's deckComposition
        # and the console count, and a game plays a card the same in either.
        counted = sim.ENGINE.classify_cards(
            [PATHWAY, CATACOMBS, ARBOR, AGADEEM, HAGRA, SOL_RING, STONE, ELVES, BIRDS, ELDER, SHAPER], METADATA)
        self.assertEqual(counted, {"lands": [PATHWAY, CATACOMBS, ARBOR, AGADEEM, HAGRA],
                                   "rocks": [SOL_RING, STONE], "spells": [ELVES, BIRDS, ELDER, SHAPER]})


if __name__ == "__main__":
    unittest.main()
