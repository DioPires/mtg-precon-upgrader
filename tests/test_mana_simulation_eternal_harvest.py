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
- Bojuka Bog: "This land enters tapped." and "{T}: Add {B}."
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
