"""scripts/mana_simulation_eternal_harvest.py through its public functions.

Expected values are read off the card costs (data/card-metadata.json,
2026-11-30): Fiend Artisan costs {B/G}{B/G}, Birthing Pod {3}{G/P} ("{G/P} can
be paid with either {G} or 2 life"). A two-colour hybrid symbol is one mana
that either of its colours pays, a Phyrexian symbol is paid with 2 life, free
in mana (owner decision 2026-11-30). The module's pool counts black, green,
colourless and flexible (black or green) mana.

The land and land-search cases (approved mana-table fix, 2026-11-30) read the
card texts in the same file (2026-12-21):
- Crypt of Agadeem, Hagra Broodpit (the land face of Hagra Mauling // Hagra
  Broodpit): "This land enters tapped." and "{T}: Add {B}."
- Darkbore Pathway: front face "{T}: Add {B}.", back face "{T}: Add {G}.";
  one face is played, and it stays that face. The face is the goldfish's
  rule (approved plan): the one that adds a commander colour ({B} or {G})
  the lands on the battlefield lack, the front face on a tie.
- Sakura-Tribe Elder ({1}{G}): "Search your library for a basic land card,
  put that card onto the battlefield tapped". Simulacrum Shaper ({1}{G}{G}):
  the same search, "onto the battlefield tapped".
- Dryad Arbor: a Land Creature, "affected by summoning sickness": no mana the
  turn it enters, and it does not enter tapped.
- Underground Mortuary: "This land enters tapped." Vernal Fen: "enters
  tapped unless you control two or more basic lands." Turbulent Fen: "enters
  tapped unless your opponents control eight or more lands", which the module
  reads as untapped once two other lands are out (its kept third-land rule).
  Verdant Catacombs puts the land it finds "onto the battlefield" and says
  nothing of tapped: the land enters as its own text says.
- Bojuka Bog: "This land enters tapped." and "{T}: Add {B}." Agadeem, the
  Undercrypt (the land face of Agadeem's Awakening // Agadeem, the
  Undercrypt): "you may pay 3 life. If you don't, it enters tapped." and
  "{T}: Add {B}."; the module never pays (its kept reading). Takenuma,
  Abandoned Mire: "{T}: Add {B}." Boseiju, Who Endures: "{T}: Add {G}."
- Hall of Echoes: "{T}: Add {C}."
- Meren of Clan Nel Toth costs {2}{B}{G}. Sol Ring {1}: "{T}: Add {C}{C}.";
  The Soul Stone {1}{B}: "{T}: Add {B}." Bastion of Remembrance costs {2}{B}
  and Altar of Dementia {2}: spells the module never casts, read by its "a
  spell castable" figure. Swamp adds {B}, Forest {G}.

The spendable-mana reading (owner-approved plan, decisions 2 and 3,
2026-11-30): the pool is looked at after the land drop and after each card
paid for; the turn's total and each colour are the highest over those
points, and Meren and "a spell castable" count when payable at one of them.
A generic cost is paid with {C} first, then {B}, then {G}, then mana of
either colour.

The "tapped land drop" figure (etbTapped) counts the land the turn's land
drop put onto the battlefield (a fetched land included) when it entered
tapped; a land a ramp card finds and a summoning-sick Dryad Arbor do not
count (approved plan).

Every simulation case but one runs the module's simulation (``_run_chunk``,
the function the exporter's ``run_parallel`` runs for each chunk) with the
random generator seeded, or with the shuffle pinned where the library order
decides the case. The other, a search with nothing to find, moves no figure of
a run: it deals the pinned game with ``commander_mulligan``, plays it with
``play_turn`` and reads the hand after the last turn and the mana at each
point.
"""

import importlib
import json
import random
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sim = importlib.import_module("scripts.mana_simulation_eternal_harvest")
ROOT = Path(__file__).resolve().parent.parent
METADATA = json.loads((ROOT / "data" / "card-metadata.json").read_text())
ARTISAN, POD = "Fiend Artisan", "Birthing Pod"
# A planeswalker the deck runs, {4}{B}{B}: never a land drop or a mana card here.
FILLER = "Liliana, Dreadhorde General"
HAGRA = "Hagra Mauling // Hagra Broodpit"
PATHWAY = "Darkbore Pathway"
CATACOMBS = "Verdant Catacombs"
URBORG = "Urborg, Tomb of Yawgmoth"
TAKENUMA = "Takenuma, Abandoned Mire"
BOSEIJU = "Boseiju, Who Endures"
AGADEEM = "Agadeem's Awakening // Agadeem, the Undercrypt"
SEED = 0xDEC1115
GAMES = 10


def pool(B=0, G=0, C=0, flexible=0):
    mana = sim.ManaPool()
    mana.B, mana.G, mana.C, mana.flexible = B, G, C, flexible
    return mana


def castable(hand, mana):
    """The castable-spell check (can_cast_from_hand) on ``hand``."""
    state = SimpleNamespace(hand=list(hand), land_set=set(), metadata=METADATA)
    return sim.can_cast_from_hand(state, mana)


class SymbolCostTests(unittest.TestCase):
    def test_a_hybrid_symbol_is_one_mana_of_either_colour(self):
        self.assertEqual(METADATA[ARTISAN]["mana_cost"], "{B/G}{B/G}")
        self.assertEqual(sim.parse_mana_cost(METADATA[ARTISAN]["mana_cost"])["total"], 2)
        for label, mana, want in (("B and G", pool(B=1, G=1), True), ("two B", pool(B=2), True),
                                  ("two flexible", pool(flexible=2), True), ("G and flexible", pool(G=1, flexible=1), True),
                                  ("B and C", pool(B=1, C=1), False), ("two C", pool(C=2), False),
                                  ("one B", pool(B=1), False)):
            with self.subTest(pool=label):
                self.assertEqual(castable([ARTISAN], mana) == [ARTISAN], want)

    def test_a_hybrid_payment_leaves_the_rest(self):
        # {B/G}{B/G} from B, G, C: the C is left.
        left = pool(B=1, G=1, C=1).after_spending(sim.parse_mana_cost("{B/G}{B/G}"))
        self.assertEqual((left.B, left.G, left.C, left.flexible), (0, 0, 1, 0))

    def test_a_phyrexian_symbol_is_paid_with_life(self):
        self.assertEqual(METADATA[POD]["mana_cost"], "{3}{G/P}")
        for label, mana, want in (("three C", pool(C=3), True), ("two C", pool(C=2), False)):
            with self.subTest(pool=label):
                self.assertEqual(castable([POD], mana) == [POD], want)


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


class TappedLandTests(unittest.TestCase):
    def test_a_land_that_enters_tapped_makes_no_mana_the_turn_it_enters(self):
        # A deck of 99 copies: every hand keeps seven of them, one is played
        # each turn, tapped. Turn t has t - 1 untapped lands, each {B}: 0, 1,
        # 2, 3 mana on turns 1 to 4, black 1 and green 0 on turn 2, both land
        # drops tapped, in every game.
        for card in ("Crypt of Agadeem", HAGRA):
            with self.subTest(card=card):
                stats = seeded_run([card] * 99)
                self.assertEqual(
                    ([stats["mana_by_turn"][t] for t in range(1, 5)], stats["b_by_turn"][2],
                     stats["g_by_turn"][2], stats["tapped_land_turns"], dict(stats["mulligan_attempts"])),
                    ([[0] * GAMES, [1] * GAMES, [2] * GAMES, [3] * GAMES],
                     [1] * GAMES, [0] * GAMES, {1: GAMES, 2: GAMES}, {0: GAMES}))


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
                with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
                    game = sim.commander_mulligan(list(order), METADATA, {"Forest", "Swamp"})
                for _ in range(3):
                    game.play_turn()
                self.assertEqual((sorted(c for c in game.hand if c != FILLER),
                                  [[p.total for p in turn] for turn in game.points_per_turn]), (held, points))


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

    def test_a_spell_counts_as_castable_only_when_payable_at_one_point(self):
        # (A) The kept seven: Swamp, Forest, The Soul Stone, Bastion of
        # Remembrance ({2}{B}) and three fillers. Turn 2: {B}{G} (2) pay the
        # Stone, which adds {B} (1): the Bastion is payable at neither
        # point. Turn 3 (no land): the lands and the Stone, 3 with black: it
        # is. (B) The kept seven: Forest, Sol Ring, Altar of Dementia ({2})
        # and four fillers. Turn 1: the Forest (1) cannot pay the Altar; it
        # pays Sol Ring, whose {C}{C} can.
        stone = pinned_game(["Swamp", "Forest", "The Soul Stone", "Bastion of Remembrance"] + [FILLER] * 3)
        sol_ring = pinned_game(["Forest", "Sol Ring", "Altar of Dementia"] + [FILLER] * 4)
        self.assertEqual(([stone["castable_spell_by_turn"][t] for t in (1, 2, 3)],
                          sol_ring["castable_spell_by_turn"][1]),
                         ([0, 0, 1], 1))

    def test_generic_mana_takes_one_colour_in_the_order_wubrg(self):
        # Forest and Swamp by turn 2, which draws Sol Ring: it takes the
        # Swamp's {B}. {G}{C}{C} pays Reclamation Sage {2}{G}, not Toxic
        # Deluge {2}{B}.
        got = {spell: pinned_game(["Forest", "Swamp", spell] + [FILLER] * 4,
                                  [FILLER] * 10 + ["Sol Ring", FILLER])["castable_spell_by_turn"][2]
               for spell in ("Reclamation Sage", "Toxic Deluge")}
        self.assertEqual(got, {"Reclamation Sage": 1, "Toxic Deluge": 0})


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
    in the hand or the library keep their printed types. Urborg is played
    before every land but the Catacombs; ties between lands go to the later
    name."""

    def test_lands_that_make_green_pay_black_costs_beside_urborg(self):
        # Bloodghast costs {B}{B}. Urborg on turn 1, the other land on turn 2:
        # {B} and {B} or {G}, payable on turn 2. The Pathway beside Urborg's
        # {B} is played as its {G} face, and is a Swamp. Dryad Arbor is
        # summoning sick on turn 2 (Urborg's {B} alone), payable on turn 3.
        self.assertEqual(METADATA["Bloodghast"]["mana_cost"], "{B}{B}")
        for land in ("Boseiju, Who Endures", "Forest", PATHWAY):
            with self.subTest(land=land):
                stats = drawn_game([URBORG, land, "Bloodghast"])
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
        # Blooming Marsh ("tapped unless you control two or fewer other
        # lands") still goes before the Forest and Boseiju: untapped on turn
        # 2, and four mana on turn 4.
        marsh = drawn_game([URBORG, "Forest", "Boseiju, Who Endures", "Blooming Marsh"])
        self.assertEqual([turn(marsh, t) for t in (2, 3, 4)], [(2, 2, 1), (3, 3, 2), (4, 4, 3)])

    def test_the_searches_count_the_black_urborg_gives(self):
        # Urborg and two Forests: all three make black, two make green. Turn
        # 4's Catacombs takes the scarcer green, the Forest: three greens.
        fetch = pinned_game([URBORG, "Forest", "Forest"] + [FILLER] * 4,
                            ["Swamp", "Forest"] + [FILLER] * 8 + [CATACOMBS] + [FILLER] * 3)
        self.assertEqual(turn(fetch, 4), (4, 4, 3))
        # Urborg and a Forest pay Sakura-Tribe Elder ({1}{G}) on turn 2: two
        # black, one green: it finds the Forest, tapped. Turn 3 (no land):
        # two greens.
        elder = pinned_game([URBORG, "Forest", "Sakura-Tribe Elder"] + [FILLER] * 4,
                            ["Swamp", "Forest"] + [FILLER] * 12)
        self.assertEqual((turn(elder, 2), turn(elder, 3)), ((2, 2, 1), (3, 3, 2)))

    def test_the_pathway_keeps_the_goldfish_s_rule_beside_urborg(self):
        # Urborg and Boseiju are out, both colours: a tie, the front face, {B}
        # (a floor: the back, a Swamp too, would make {B} or {G}).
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
    colour wherever the module asks what colours a land makes. Land drop (its
    order): untapped before tapped, then both colours, one colour, no colour;
    ties go to the later name. A search looks for a Swamp unless more lands
    out make black than green, then for a Forest."""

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

    def test_bojuka_bog_and_agadeem_keep_the_place_of_a_tapped_land_of_one_colour(self):
        # Hall of Echoes (untapped, {C}) on turn 1, the land tapped on turn 2:
        # {C} on both turns. Underground Mortuary (tapped, {B} or {G}) on turn
        # 1, the land on turn 2: the Mortuary's one mana. Castle Locthwain
        # ("enters tapped unless you control a Swamp", {B}), tapped on turn 1:
        # a tie, the later name, the Castle; turn 2 draws and plays the Swamp,
        # {B}{B}; turn 3 the land, tapped: still two. (The land on turn 1
        # would leave the Castle for turn 3, untapped beside the Swamp: three.)
        cases = {"Hall of Echoes": ([], [(1, 0, 0), (1, 0, 0), (2, 1, 0)]),
                 "Underground Mortuary": ([], [(0, 0, 0), (1, 1, 1), (2, 2, 1)]),
                 "Castle Locthwain": ([FILLER, "Swamp"], [(0, 0, 0), (2, 2, 0), (2, 2, 0)])}
        for land in ("Bojuka Bog", AGADEEM):
            for other, (draws, want) in cases.items():
                with self.subTest(land=land, other=other):
                    stats = drawn_game([land, other], draws)
                    self.assertEqual([turn(stats, t) for t in (1, 2, 3)], want)

    def test_verdant_catacombs_counts_each_of_them(self):
        # A Swamp and a Forest in the library, no Overgrown Tomb. Takenuma,
        # the Bog or Agadeem on turn 1, the Catacombs drawn on turn 2: one
        # black land, no green: the Forest, {B}{G}. (Uncounted, none of
        # either: the Swamp, {B}{B}.)
        for land in (TAKENUMA, "Bojuka Bog", AGADEEM):
            with self.subTest(land=land):
                stats = pinned_game([land] + [FILLER] * 6, ["Swamp", "Forest"] + [FILLER] * 8 + [CATACOMBS, FILLER])
                self.assertEqual(turn(stats, 2), (2, 1, 1))
        # Swamp, Boseiju, the Catacombs drawn on turn 3: one black, one green:
        # the Swamp, {B}{B}{G}. (Uncounted, no green: the Forest, {B}{G}{G}.)
        with self.subTest(land=BOSEIJU):
            stats = pinned_game(["Swamp", BOSEIJU] + [FILLER] * 5,
                                ["Swamp", "Forest"] + [FILLER] * 7 + [CATACOMBS] + [FILLER] * 2)
            self.assertEqual(turn(stats, 3), (3, 2, 1))

    def test_sakura_tribe_elder_counts_each_of_them(self):
        # Swamp, Forest and Takenuma, the Bog or Agadeem out by turn 3, which
        # draws the Elder ({1}{G}, payable by the other two lands beside a
        # tapped one): two black, one green: the Forest, tapped. Turn 4 (no
        # land): {B}{B}{G}{G}. (Uncounted, one of each: the Swamp, three {B}.)
        for land in (TAKENUMA, "Bojuka Bog", AGADEEM):
            with self.subTest(land=land):
                stats = pinned_game(["Swamp", "Forest", land] + [FILLER] * 4,
                                    ["Swamp", "Forest"] + [FILLER] * 7 + ["Sakura-Tribe Elder"] + [FILLER] * 2)
                self.assertEqual(turn(stats, 4), (4, 2, 2))
        # Swamp and Boseiju pay the Elder on turn 2: one black, one green: the
        # Swamp, tapped. Turn 3 (no land): {B}{B}{G}.
        with self.subTest(land=BOSEIJU):
            stats = pinned_game(["Swamp", BOSEIJU, "Sakura-Tribe Elder"] + [FILLER] * 4,
                                ["Swamp", "Forest"] + [FILLER] * 10)
            self.assertEqual(turn(stats, 3), (3, 2, 1))

    def test_simulacrum_shaper_counts_each_of_them(self):
        # Undergrowth Stadium and Overgrown Tomb ({B} or {G} each) and
        # Takenuma, the Bog or Agadeem out by turn 3; turn 4 (no land) draws
        # the Shaper ({1}{G}{G}): three black, two green: the Forest, tapped.
        # Turn 5: two of either colour, {B} and {G}: black 3, green 3.
        # (Uncounted, two of each: the Swamp, black 4, green 2.)
        # Undergrowth Stadium, Swamp and Boseiju: two black, two green: the
        # Swamp. Turn 5: {B} or {G}, {B}, {G}, {B}: black 3, green 2.
        both = ["Undergrowth Stadium", "Overgrown Tomb"]
        cases = [(both + [land], (4, 3, 3)) for land in (TAKENUMA, "Bojuka Bog", AGADEEM)]
        for lands, want in cases + [(["Undergrowth Stadium", "Swamp", BOSEIJU], (4, 3, 2))]:
            with self.subTest(lands=lands):
                stats = pinned_game(lands + [FILLER] * 4,
                                    ["Swamp", "Forest"] + [FILLER] * 6 + ["Simulacrum Shaper"] + [FILLER] * 3)
                self.assertEqual(turn(stats, 5), want)

    def test_a_paid_mulligan_bottoms_a_land_of_no_colour_before_takenuma_and_boseiju(self):
        # Two hands of fillers go back; the third, seven lands, bottoms the
        # land the land drop ranks last, the one that makes {C}. Turn 6 has the
        # other six out: five Swamps and Takenuma, or Boseiju.
        for land, other, want in ((TAKENUMA, "Volrath's Stronghold", (6, 6, 0)), (BOSEIJU, "Hall of Echoes", (6, 5, 1))):
            with self.subTest(land=land):
                lands = ["Swamp"] * 5 + [land, other]
                orders = [lands + [FILLER] * 19, lands + [FILLER] * 19, [FILLER] * 19 + lands]
                shuffles = iter(orders)
                with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), next(shuffles))):
                    stats = sim._run_chunk((list(orders[0]), METADATA, 1))
                self.assertEqual((dict(stats["mulligan_attempts"]), turn(stats, 6)), ({2: 1}, want))


class DryadArborTests(unittest.TestCase):
    def test_dryad_arbor_makes_no_mana_the_turn_it_enters(self):
        # Forest and Dryad Arbor: turn 1 the Forest (equal rank, the module
        # breaks the tie by name), turn 2 the Arbor, summoning sick: turn 2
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
        # plays it. Two basic lands are out (Vernal Fen untapped) and two
        # other lands (Turbulent Fen untapped under the module's third-land
        # rule): turn 3 makes 3.
        for found in ("Vernal Fen", "Turbulent Fen"):
            with self.subTest(found=found):
                stats = pinned_game(["Swamp", "Forest"] + [FILLER] * 5,
                                    rest=[found] + [FILLER] * 9 + ["Verdant Catacombs", FILLER, FILLER])
                self.assertEqual(first_turns(stats, "mana_by_turn", 3), [1, 2, 3])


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


if __name__ == "__main__":
    unittest.main()
