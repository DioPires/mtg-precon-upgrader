"""scripts/mana_simulation_chain_ignition.py through its public functions.

Expected values are read off the card texts (data/card-metadata.json,
2026-11-30): Sol Ring {1}, adds {C}{C}; Arcane Signet {2}, one mana of the
commander's colour identity (blue or red); Talisman of Creativity {2}, {C}, or
{U} or {R} for 1 life (the module counts it as {U} or {R}); Thought Vessel {2},
adds {C}; Lotus Petal {0}, sacrificed for one mana of any colour (the module
credits it on the turn it is cast only). Island adds {U}. A rock's mana can pay
for the next rock the turn it enters; mana spent on one rock cannot pay for
another. Mox Amber {0}, "{T}: Add one mana of any color among legendary
creatures and planeswalkers you control.", makes {U} or {R} once Vivi is out
(kept: the deck's other legendary cards are not read) and is no mana source for
a mulligan (more of its games are in
tests/test_mana_simulation_mana_cards.py).

Lands (data/card-metadata.json, 2026-12-21): Reflecting Pool, "{T}: Add one
mana of any type that a land you control could produce." By the card's
rulings (inventory of the mana-table fix, Scryfall rulings 2025-07-25) a
tapped land counts, costs are ignored, and the Pool makes nothing with no
other land; rocks are not lands. Valakut Stoneforge (the land face of Valakut
Awakening): "This land enters tapped." and "{T}: Add {R}." Cascade Bluffs:
"{T}: Add {C}." and "{U/R}, {T}: Add {U}{U}, {U}{R}, or {R}{R}." Polluted
Delta: "Search your library for an Island or Swamp card, put it onto the
battlefield". Vivi Ornitier costs {1}{U}{R};
Hullbreaker Horror ({5}{U}{U}) is the filler of the whole-run games, never a
land and never cast there. Mountain adds {R}.

The spendable-mana reading (owner-approved plan, decisions 2 and 3,
2026-11-30): the pool is looked at after the land drop and after each card
paid for, Vivi last; the turn's total and each colour are the highest over those
points, and Vivi and "a spell castable" count when payable at one of them.
The module pays a generic cost with {C} first, then Cavern of Souls' mana
(CavernOfSoulsTests), then {U}, then {R}, then mana of either colour; with
Cascade Bluffs out every way to pay stays open.
"""

import copy
import importlib
import itertools
import json
import random
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.test_mana_simulation_mana_cards import left_pays

sim = importlib.import_module("scripts.mana_simulation_chain_ignition")
import mana_engine_lib
ROOT = Path(__file__).resolve().parent.parent
METADATA = json.loads((ROOT / "data" / "card-metadata.json").read_text())
DECK = json.loads((ROOT / "data" / "commanders" / "chain-ignition" / "deck.json").read_text())
RUN_FILLER = "Hullbreaker Horror"
BLANK = "Filler Card"   # no card of the game: never a land, a mana source or a castable spell
METADATA[BLANK] = {"type_line": "Sorcery"}
POOL = "Reflecting Pool"
STONEFORGE = "Valakut Awakening // Valakut Stoneforge"
SPRINGS = "Sink into Stupor // Soporific Springs"
PEAK = "Pinnacle Monk // Mystic Peak"
LABORATORY = "Hydroelectric Specimen // Hydroelectric Laboratory"
OTAWARA = "Otawara, Soaring City"
PATHWAY = "Riverglide Pathway // Lavaglide Pathway"
BLUFFS, VERGE, SNARL = "Cascade Bluffs", "Riverpyre Verge", "Frostboil Snarl"


def dealt(hand, draws=(), bottom=()):
    """A deck in the order it is dealt from its end: ``hand`` padded with
    blanks, the draws of turns 1, 2, ... in order, blanks after them, and
    ``bottom``, from the bottom up, where a fetch land finds it and no draw
    reaches it."""
    return [*bottom, *[BLANK] * (14 - len(draws)), *reversed(draws), *[BLANK] * (7 - len(hand)), *reversed(hand)]


def played(hand, draws=(), bottom=(), last=4):
    """The record of one game dealt so, as (mana, blue, red) on turns 1 to
    ``last``, and the record itself."""
    order = dealt(hand, draws, bottom)
    with patch.object(random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        stats = sim.ENGINE.run_simulation(list(order), METADATA, 1)
    return [tuple(stats[key][t][0] for key in ("mana_by_turn", "u_by_turn", "r_by_turn"))
            for t in range(1, last + 1)], stats


def kept(hand, draws=(), bottom=(), last=1):
    """The same game itself after turns 1 to ``last``: the cards out, the
    cards in the hand and the turn's points are in no figure of the record."""
    order = dealt(hand, draws, bottom)
    with patch.object(random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        game = sim.ENGINE.commander_mulligan(list(order), METADATA, {*order} & {*LandOrderTests.ORDER})
    for turn in range(1, last + 1):
        game.play_turn(turn)
    return game


def points(game):
    """The mana of each point of the game's last turn, as ({U}, {R}, {C}, {U}
    or {R}) counts."""
    bit = mana_engine_lib.BIT
    return [tuple(point.pools[0].count(mana) for mana in (bit["U"], bit["R"], bit["C"], bit["U"] | bit["R"]))
            for point in game.points]


def castable(hand, last, draws=()):
    """Whether a spell in the hand is payable on each of turns 1 to
    ``last``."""
    stats = played(hand, draws)[1]
    return [stats["castable_spell_by_turn"][t] for t in range(1, last + 1)]


class RockCastTests(unittest.TestCase):
    """The texts of the rocks are above. An Island is played a turn; Vivi
    Ornitier ({1}{U}{R}) is cast after the rocks, from what they leave."""

    ROCKS = ["Arcane Signet", "Lotus Petal", "Sol Ring", "Talisman of Creativity", "Thought Vessel"]

    def test_every_rock_the_deck_runs_is_cast(self):
        # Three Islands, the rock drawn on T3. The turn's points: the three
        # Islands, then what is left once the rock is paid for plus its mana;
        # Lotus Petal's is Vivi's {R}, a third point: she is paid for and one
        # {U} is left. The points after the rock are in no figure of the
        # record (a turn's figures are its highest points), and they are what
        # each rock's cost and mana come down to. The Petal is used up.
        expected = {"Arcane Signet": [(3, 0, 0, 0), (1, 0, 0, 1)],
                    "Lotus Petal": [(3, 0, 0, 0), (3, 0, 0, 1), (1, 0, 0, 0)],
                    "Sol Ring": [(3, 0, 0, 0), (2, 0, 2, 0)], "Talisman of Creativity": [(3, 0, 0, 0), (1, 0, 0, 1)],
                    "Thought Vessel": [(3, 0, 0, 0), (1, 0, 1, 0)]}
        names = {card["name"] for card in DECK["decklist"]}
        self.assertEqual(sorted(names & set(sim.ENGINE.rock_defs) - {"Mox Amber"}),
                         self.ROCKS)
        self.assertEqual(sorted(expected), self.ROCKS)
        for rock in self.ROCKS:
            with self.subTest(rock=rock):
                game = kept(["Island"] * 3, [BLANK, BLANK, rock], last=3)
                self.assertEqual((rock in game.hand, game.rocks, points(game)),
                                 (False, [] if rock == "Lotus Petal" else [rock], expected[rock]))

    def test_a_rock_is_cast_only_when_its_cost_is_paid(self):
        # As many Islands as the rock costs: cast on the turn of the last one,
        # its mana there on the next. One Island fewer, the rock drawn on T1
        # (a paid mulligan bottoms a rock the hand cannot cast): never cast,
        # in the hand on T3.
        for rock, cost, after in (("Sol Ring", 1, 3), ("Arcane Signet", 2, 3), ("Talisman of Creativity", 2, 3),
                                  ("Thought Vessel", 2, 3)):
            with self.subTest(rock=rock, islands=cost):
                self.assertEqual(kept(["Island"] * cost + [rock], last=cost).rocks, [rock])
                self.assertEqual(played(["Island"] * cost + [rock])[0][cost][0], after)
            with self.subTest(rock=rock, islands=cost - 1):
                game = kept(["Island"] * (cost - 1), [rock], last=3)
                self.assertEqual((game.rocks, rock in game.hand), ([], True))
        # Lotus Petal ({0}), no land: cast on T1.
        self.assertEqual([figures[0] for figures in played(["Lotus Petal"])[0]], [1, 0, 0, 0])

    def test_mana_spent_on_a_rock_does_not_pay_for_the_next(self):
        # Two Islands pay the Signet on T2; its one mana cannot pay the
        # Vessel's {2}: the Vessel on T3 (3 mana, 1 left and {C}); T4: 4.
        hand = ["Island", "Island", "Arcane Signet", "Thought Vessel"]
        self.assertEqual([kept(hand, last=turn).rocks for turn in (1, 2, 3)],
                         [[], ["Arcane Signet"], ["Arcane Signet", "Thought Vessel"]])
        self.assertEqual(played(hand)[0], [(1, 1, 0), (2, 2, 1), (3, 3, 1), (4, 3, 1)])

    def test_a_rocks_mana_pays_for_the_next_rock_the_turn_it_enters(self):
        # T1, one Island: it pays Sol Ring, whose {C}{C} pay the Signet. T2:
        # {U}, {C}{C} and the Signet's one. No land: Lotus Petal's one pays
        # Sol Ring.
        self.assertEqual(kept(["Island", "Sol Ring", "Arcane Signet"]).rocks, ["Sol Ring", "Arcane Signet"])
        self.assertEqual(played(["Island", "Sol Ring", "Arcane Signet"], last=2)[0], [(2, 1, 1), (4, 2, 1)])
        self.assertEqual(kept(["Lotus Petal", "Sol Ring"]).rocks, ["Sol Ring"])
        self.assertEqual(played(["Lotus Petal", "Sol Ring"], last=2)[0], [(2, 1, 1), (2, 0, 0)])

    def test_the_order_in_which_the_rocks_are_cast(self):
        # Riptide Laboratory ({C}) and the four rocks, in either order in the
        # hand. T1: {C}; the Petal, 2; it stays while the {C} pays Sol Ring, 3;
        # {C}{C} pay the Signet, two mana of {U} or {R}; they pay the Vessel.
        # T2 (no land): {C}, {C}{C}, the Signet's one and {C}: 5.
        rocks = ["Lotus Petal", "Sol Ring", "Arcane Signet", "Thought Vessel"]
        for hand in (rocks, rocks[::-1]):
            with self.subTest(hand=hand):
                self.assertEqual(played(["Riptide Laboratory", *hand], last=2)[0], [(3, 2, 2), (5, 1, 1)])
        # T2: {C}{C} pay one of two rocks that cost {2}: the Signet or the
        # Talisman before the Vessel, whichever way they are held.
        for first, second in itertools.permutations(("Talisman of Creativity", "Thought Vessel")):
            with self.subTest(first=first):
                self.assertEqual(kept(["Riptide Laboratory", "Cavern of Souls", first, second], last=2).rocks,
                                 ["Talisman of Creativity"])

    def test_the_points_show_the_order_of_two_rocks(self):
        # An Island, Lotus Petal and Mox Amber ({0} each), T1: {U}; the Mox,
        # out first, adds nothing without Vivi: {U}; the Petal's one. The Petal
        # is used up. Two Islands, the Signet and the Talisman ({2} each, one
        # of {U} or {R} each): the Signet alone on T2, the Talisman in the
        # hand; T3 (no land): the Islands pay it, two of either are left. The
        # points and the rocks out are in no figure of the record.
        for hand in itertools.permutations(("Lotus Petal", "Mox Amber")):
            with self.subTest(hand=hand):
                game = kept(["Island", *hand])
                self.assertEqual((points(game), game.rocks, set(game.hand)),
                                 ([(1, 0, 0, 0), (1, 0, 0, 0), (1, 0, 0, 1)], ["Mox Amber"], {BLANK}))
        for hand in itertools.permutations(("Arcane Signet", "Talisman of Creativity")):
            with self.subTest(hand=hand):
                game = kept(["Island", "Island", *hand], last=2)
                self.assertEqual((points(game), game.rocks, set(game.hand)),
                                 ([(2, 0, 0, 0), (0, 0, 0, 1)], ["Arcane Signet"], {BLANK, "Talisman of Creativity"}))
                game = kept(["Island", "Island", *hand], last=3)
                self.assertEqual((points(game), game.rocks),
                                 ([(2, 0, 0, 1), (0, 0, 0, 2)], ["Arcane Signet", "Talisman of Creativity"]))

    def test_mox_amber_alone_and_a_card_that_is_no_rock_of_the_deck(self):
        # Three Islands. Fellwar Stone (not in the deck) stays in the hand,
        # no point of its own and no rock out. Mox Amber ({0}) leaves it, with a point of its
        # own, the same three {U}: with no legendary creature out it makes no
        # mana. The hand, the rocks out and the points are in no figure of the
        # record.
        for card, in_hand, out, seen in (("Mox Amber", False, ["Mox Amber"], [(3, 0, 0, 0)] * 2),
                                         ("Fellwar Stone", True, [], [(3, 0, 0, 0)])):
            with self.subTest(card=card):
                game = kept(["Island"] * 3, [BLANK, BLANK, card], last=3)
                self.assertEqual((card in game.hand, game.rocks, points(game)), (in_hand, out, seen))

    def test_mox_amber_makes_mana_the_turn_vivi_is_cast(self):
        # Two Islands and a Mountain, 3; the Mox ({0}) adds nothing yet; Vivi
        # ({1}{U}{R}) takes all three, and the Mox then makes one {U} or {R}:
        # a point below the turn's highest, in no figure of the record.
        game = kept(["Island", "Island", "Mountain"], [BLANK, BLANK, "Mox Amber"], last=3)
        self.assertEqual(points(game), [(2, 1, 0, 0), (2, 1, 0, 0), (0, 0, 0, 1)])


def pinned_game(seven, rest=(RUN_FILLER,) * 12):
    """run_simulation, one game, the shuffle pinned: ``seven`` is the opening
    hand and ``rest`` the library, drawn from its end (turn 1 draws
    ``rest[-1]``)."""
    order = list(rest) + list(seven)
    with patch.object(random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        return sim.ENGINE.run_simulation(list(order), METADATA, 1)


def by_turn(stats, key, turns):
    return [stats[key][t] for t in turns]


class ReflectingPoolTests(unittest.TestCase):
    def test_the_pool_reads_the_other_lands_tapped_ones_included(self):
        # The kept seven: Reflecting Pool, Valakut Awakening // Valakut
        # Stoneforge and five fillers. Turn 1: the Stoneforge, tapped (the
        # Pool, the only land, would make nothing). Turn 2: the Pool makes
        # {R}, the one type the Stoneforge could produce, and so does the
        # Stoneforge: two red, no blue; turn 3 the same.
        stats = pinned_game([POOL, STONEFORGE] + [RUN_FILLER] * 5)
        self.assertEqual(
            (by_turn(stats, "mana_by_turn", (1, 2, 3)), by_turn(stats, "r_by_turn", (1, 2, 3)),
             by_turn(stats, "u_by_turn", (1, 2, 3)), stats["tapped_land_turns"]),
            ([[0], [2], [2]], [[0], [2], [2]], [[0], [0], [0]], {1: 1, 2: 0}))

    def test_a_tapped_land_is_copied_the_turn_it_enters(self):
        # Turn 1 an Island, turn 2 the Pool, {U}. Turn 3, the Stoneforge
        # drawn, tapped: two mana still, the Pool's now {U} or {R}.
        stats = pinned_game(["Island", POOL] + [RUN_FILLER] * 5, [RUN_FILLER] * 11 + [STONEFORGE] + [RUN_FILLER] * 2)
        self.assertEqual([by_turn(stats, key, (2, 3)) for key in ("mana_by_turn", "u_by_turn", "r_by_turn")],
                         [[[2], [2]], [[2], [2]], [[0], [1]]])

    def test_beside_an_island_the_pool_makes_blue_only(self):
        # The kept seven: Reflecting Pool, Island and five fillers. Turn 1:
        # Island (a Pool with no other land would make nothing), one blue.
        # Turn 2: the Pool makes {U}, the one type the Island could produce:
        # two blue, no red.
        stats = pinned_game([POOL, "Island"] + [RUN_FILLER] * 5)
        self.assertEqual(
            (by_turn(stats, "mana_by_turn", (1, 2)), by_turn(stats, "u_by_turn", (1, 2)),
             by_turn(stats, "r_by_turn", (1, 2))),
            ([[1], [2]], [[1], [2]], [[0], [0]]))

    def test_a_rock_is_not_a_land_the_pool_copies(self):
        # The kept seven: Reflecting Pool, Lotus Petal, Sol Ring, Arcane
        # Signet and three fillers; no land is drawn. Turn 1: the Pool, which
        # makes nothing with no other land (0); Lotus Petal ({0}) adds one
        # mana of either colour (1, blue possible); it pays Sol Ring ({1}),
        # which adds {C}{C} (2, no blue); they pay Arcane Signet ({2}), which
        # adds one of either colour (1). Highest: 2 mana, 1 blue. Turn 2:
        # Sol Ring and Signet, 3, one of them blue.
        stats = pinned_game([POOL, "Lotus Petal", "Sol Ring", "Arcane Signet"] + [RUN_FILLER] * 3)
        self.assertEqual((by_turn(stats, "mana_by_turn", (1, 2)), by_turn(stats, "u_by_turn", (1, 2))),
                         ([[2], [3]], [[1], [1]]))

    def test_the_pool_reads_the_types_a_land_could_produce_not_what_it_is_counted_as(self):
        # Cavern of Souls: "{T}: Add {C}." and "{T}: Add one mana of any
        # color. Spend this mana only to cast a creature spell of the chosen
        # type": it could produce every colour, so the Pool beside it makes
        # {U} or {R}, and both lands count for each colour. Riptide Laboratory
        # could produce {C} only: the Pool makes {C}. Turn 2, both lands out
        # untapped: (mana, blue, red). The Pool's own mana has no restriction:
        # beside the Cavern it is the {U} of Arcane Denial {1}{U}, an instant,
        # and the one free colour of Prismari Charm {U}{R}, which needs two.
        cavern = pinned_game([POOL, "Cavern of Souls"] + [RUN_FILLER] * 5)
        lab = pinned_game([POOL, "Riptide Laboratory"] + [RUN_FILLER] * 5)
        self.assertEqual(
            ((cavern["mana_by_turn"][2], cavern["u_by_turn"][2], cavern["r_by_turn"][2]),
             (lab["mana_by_turn"][2], lab["u_by_turn"][2], lab["r_by_turn"][2])),
            (([2], [2], [2]), ([2], [0], [0])))
        self.assertEqual([castable([POOL, "Cavern of Souls", spell], 2)
                          for spell in ("Arcane Denial", "Prismari Charm")], [[0, 1], [0, 0]])


class CascadeBluffsTests(unittest.TestCase):
    def test_cascade_bluffs_beside_one_other_land(self):
        # "{T}: Add {C}." and "{U/R}, {T}: Add {U}{U}, {U}{R}, or {R}{R}.":
        # {C}, or two mana, each {U} or {R}, for the {U} or {R} of another
        # card. The Bluffs and one other land in the kept seven, both out and
        # untapped on turn 2: (mana, blue, red). An Island's {U} pays. Riptide
        # Laboratory's {C} does not: two {C}. Reflecting Pool makes {U} or {R}
        # (the Bluffs could produce both), which pays.
        cases = [("Island", ([2], [2], [2])),
                 ("Riptide Laboratory", ([2], [0], [0])),
                 (POOL, ([2], [2], [2]))]
        for other, want in cases:
            with self.subTest(other=other):
                stats = pinned_game(["Cascade Bluffs", other] + [RUN_FILLER] * 5)
                self.assertEqual((stats["mana_by_turn"][2], stats["u_by_turn"][2], stats["r_by_turn"][2]), want)


def turn_two_draws(card):
    """A library whose turn-2 draw is ``card``, every other draw a filler."""
    return [RUN_FILLER] * 10 + [card, RUN_FILLER]


class SpendableManaTests(unittest.TestCase):
    """The turn's record is read at its points (module docstring).

    A rock that nets mana the turn it is cast can cast Vivi that turn: Lotus
    Petal, beside an Island and a Mountain, does (its test). Sol Ring paid
    with one of an Island and a Mountain leaves Vivi a colour short (its
    test)."""

    def test_lands_that_pay_for_a_rock_do_not_also_cast_vivi_that_turn(self):
        # The kept seven: Island, Mountain, Arcane Signet and four fillers.
        # Turn 1: Mountain; the Signet's {2} is not payable. Turn 2: Island
        # ({U}{R}, 2) pays the Signet, which adds one (1): Vivi's {1}{U}{R}
        # is payable at neither point. Turn 3 (no land): the lands and the
        # Signet, 3, Vivi payable: the Signet counts from the following turn.
        stats = pinned_game(["Island", "Mountain", "Arcane Signet"] + [RUN_FILLER] * 4)
        self.assertEqual((by_turn(stats, "mana_by_turn", (2, 3)), stats["commander_castable_turn"]),
                         ([[2], [3]], [3]))

    def test_sol_ring_off_one_land_raises_the_total_and_leaves_vivi_a_colour_short(self):
        # The kept seven: Island, Mountain and five fillers; turn 2 draws Sol
        # Ring. Turn 2: Island and Mountain ({U}{R}, 2); the Island pays Sol
        # Ring, which adds {C}{C}: {R}{C}{C} (3), no blue, so Vivi is not
        # payable. Turn 3 (no land): {U}{R}{C}{C}, 4, Vivi payable.
        stats = pinned_game(["Island", "Mountain"] + [RUN_FILLER] * 5, turn_two_draws("Sol Ring"))
        self.assertEqual(
            ((by_turn(stats, "mana_by_turn", (2, 3)), stats["u_by_turn"][2], stats["r_by_turn"][2]),
             stats["commander_castable_turn"]),
            (([[3], [4]], [1], [1]), [3]))

    def test_lotus_petal_counts_on_the_turn_it_is_used(self):
        # The kept seven: Island, Mountain and five fillers; turn 2 draws
        # Lotus Petal ({0}). Turn 2: {U}{R} (2), then the Petal's one mana of
        # either colour (3): Vivi is payable. Turn 3: the Petal is gone, 2.
        stats = pinned_game(["Island", "Mountain"] + [RUN_FILLER] * 5, turn_two_draws("Lotus Petal"))
        self.assertEqual((by_turn(stats, "mana_by_turn", (2, 3)), stats["commander_castable_turn"]),
                         ([[3], [2]], [2]))

    def test_each_colour_is_read_at_its_own_highest_point(self):
        # The kept seven: Island, Island, Talisman of Creativity and four
        # fillers. Turn 1: Island (1 mana, 1 blue, no red). Turn 2: two
        # Islands ({U}{U}: 2 blue, no red) pay the Talisman, which adds {U}
        # or {R} (1, 1 blue, 1 red): 2 mana, 2 blue, 1 red, at different
        # points. Turn 3: two Islands and the Talisman: 3, 3 blue, 1 red.
        stats = pinned_game(["Island", "Island", "Talisman of Creativity"] + [RUN_FILLER] * 4)
        self.assertEqual(
            (by_turn(stats, "mana_by_turn", (1, 2, 3)), by_turn(stats, "u_by_turn", (1, 2, 3)),
             by_turn(stats, "r_by_turn", (1, 2, 3))),
            ([[1], [2], [3]], [[1], [2], [3]], [[0], [1], [1]]))


class MoxAmberTests(unittest.TestCase):
    """More of its games: tests/test_mana_simulation_mana_cards.py."""

    def test_it_makes_nothing_that_vivi_is_not_there_for(self):
        # Cascade Bluffs ({C} alone) and Riptide Laboratory ({C}): the Mox,
        # out from T1, neither makes {U} or {R} nor lets the Bluffs do so.
        self.assertEqual(played([BLUFFS, "Riptide Laboratory", "Mox Amber"], last=3)[0],
                         [(1, 0, 0), (2, 0, 0), (2, 0, 0)])

    def test_vivi_then_the_mox_the_turn_after_a_rock_is_cast_instead(self):
        # Mountain, Island, Island. T3: the Signet drawn takes {U}{U}; {R} and
        # its one do not pay Vivi, payable before it. T4: 4 pay her. T5: 3
        # lands, the Signet and the Mox.
        figures, stats = played(["Island", "Mountain", "Island", "Mox Amber"], [BLANK, BLANK, "Arcane Signet"], last=5)
        self.assertEqual((figures, stats["commander_castable_turn"]),
                         ([(1, 0, 1), (2, 1, 1), (3, 2, 2), (4, 3, 2), (5, 4, 3)], [3]))

    def test_it_is_no_mana_source_and_no_castable_spell(self):
        # Its {0} takes no mana, so a hand of it and three Islands never has a
        # castable spell. An Island and the Mox, though the hand can cast it:
        # one source, mulliganed twice (dealt the same again). An Island and
        # the Petal, or Sol Ring: kept. The rocks of {2}: an Island does not
        # cast them.
        self.assertEqual(castable(["Island"] * 3 + ["Mox Amber"], 4), [0, 0, 0, 0])
        for card, mulligans in (("Mox Amber", 2), ("Lotus Petal", 0), ("Sol Ring", 0), ("Arcane Signet", 2),
                                ("Talisman of Creativity", 2), ("Thought Vessel", 2)):
            with self.subTest(beside_an_island=card):
                self.assertEqual(dict(played(["Island", card])[1]["mulligan_attempts"]), {mulligans: 1})


class MulliganTests(unittest.TestCase):
    def test_a_hand_of_more_than_five_lands_goes_back(self):
        for lands, mulligans in ((2, 0), (5, 0), (6, 2), (7, 2)):
            with self.subTest(lands=lands):
                self.assertEqual(dict(played(["Island"] * lands)[1]["mulligan_attempts"]), {mulligans: 1})

    def test_what_a_paid_mulligan_bottoms(self):
        # Two sevens of blanks are mulliganed; the third is kept and bottoms
        # one card, read off the kept game's library. A card that is no mana
        # source goes first, the dearest, and the Mox is none: not the dearest
        # rock. With no such card, the dearest rock of a hand of fewer than
        # five lands. With five, a land: a real one before a spell // land
        # card.
        rocks = ["Lotus Petal", "Sol Ring", "Arcane Signet"]
        for seven, bottom in ((["Island"] * 3 + [*rocks, "Mox Amber"], "Mox Amber"),
                              (["Island"] * 3 + [*rocks, "Mox Amber", "Curiosity"][1:], "Curiosity"),
                              (["Island"] * 4 + rocks, "Arcane Signet"),
                              (["Island"] * 4 + [SPRINGS, "Sol Ring", "Arcane Signet"], "Island")):
            with self.subTest(seven=seven):
                self.assertEqual(bottomed(seven)[:2], (2, bottom))


def bottomed(seven):
    """A game kept on the paid mulligan with ``seven``: the mulligans taken,
    the card at the library's bottom, the cards left in the hand."""
    rest = [BLANK] * 14
    deals = iter([rest + [BLANK] * 7, rest + [BLANK] * 7, rest + list(seven)])
    with patch.object(random, "shuffle", lambda cards: cards.__setitem__(slice(None), next(deals))):
        game = sim.ENGINE.commander_mulligan(rest + list(seven), METADATA, {*seven} & {*LandOrderTests.ORDER})
    return game.mulligan_attempt, game.library[0], len(game.hand)


class CommanderTests(unittest.TestCase):
    """Vivi Ornitier {1}{U}{R}: payable, then cast from what the rocks leave,
    once a game."""

    def test_three_lands_pay_her_only_with_each_colour(self):
        # A land a turn. {U} and {R} and any third; none of one colour.
        for lands, want in ((["Island", "Mountain", "Riptide Laboratory"], [3]),
                            (["Island", "Island", "Mountain"], [3]),
                            (["Island", "Island", "Riptide Laboratory"], []),
                            (["Mountain", "Mountain", "Mountain"], []),
                            (["Shivan Reef", "Riptide Laboratory", "Island"], [3])):
            with self.subTest(lands=lands):
                self.assertEqual(played(lands)[1]["commander_castable_turn"], want)

    def test_she_is_cast_once_and_leaves_what_she_does_not_take(self):
        # T3 three lands pay her: nothing left. T4 a fourth: all four at both
        # points, and no second cast.
        hand = ["Island", "Mountain", "Island", "Mountain"]
        self.assertEqual([points(kept(hand, last=turn)) for turn in (3, 4)],
                         [[(1, 2, 0, 0), (0, 0, 0, 0)], [(2, 2, 0, 0)]])


class CavernOfSoulsTests(unittest.TestCase):
    """"As this land enters, choose a creature type. / {T}: Add {C}. / {T}: Add
    one mana of any color. Spend this mana only to cast a creature spell of the
    chosen type". The type is Wizard, Vivi's (owner, 2026-12-29): {U} or {R} for
    her and for a Wizard creature, {C} for any other spell. Riptide Laboratory
    makes {C} (played twice here, made up: the deck has one)."""

    def test_its_colour_pays_a_wizard_creature_spell_and_no_other(self):
        # T1 the Cavern, T2 and T3 {C} each: 1, 2 and 3 mana, one of them {U}
        # or {R} for a Wizard creature alone.
        for spell, want in (
                ("Harmonic Prodigy", [0, 1, 1]),            # Human Wizard, {1}{R}
                ("Samut, Tyrant of Naktamun", [0, 1, 1]),   # legendary Human Wizard, {1}{U}
                ("Trinket Mage", [0, 0, 1]),                # Human Wizard, {2}{U}
                ("Veyran, Voice of Duality", [0, 0, 0]),    # Efreet Wizard, {1}{U}{R}: one mana is not both
                ("Geist of Saint Thalia", [0, 0, 0]),       # Spirit Cleric creature, {1}{U}
                ("Tandem Lookout", [0, 0, 0]),              # Human Scout creature, {2}{U}
                ("Wizard's Staff", [0, 0, 0]),              # Equipment, {1}{U}
                ("Arcane Denial", [0, 0, 0]),               # instant, {1}{U}
                ("Lightning Bolt", [0, 0, 0])):             # instant, {R}
            with self.subTest(spell=spell):
                figures, stats = played(["Cavern of Souls", "Riptide Laboratory", "Riptide Laboratory", spell], last=3)
                self.assertEqual((figures, [stats["castable_spell_by_turn"][t] for t in (1, 2, 3)]),
                                 ([(1, 1, 1), (2, 1, 1), (3, 1, 1)], want))

    def test_it_pays_either_colour_of_vivi(self):
        # T1 the Island or Mountain, T2 the Cavern, T3 {C}: the Cavern is the
        # other colour of Vivi {1}{U}{R}, cast on T3; T4 the three lands and
        # Mox Amber beside her, 4. With {C} twice the Cavern is one colour of
        # her two: never.
        for land, want in (("Island", ([3], [1, 2, 3, 4])), ("Mountain", ([3], [1, 2, 3, 4])),
                           ("Riptide Laboratory", ([], [1, 2, 3, 3]))):
            with self.subTest(beside=land):
                figures, stats = played(["Cavern of Souls", land, "Riptide Laboratory", "Mox Amber"])
                self.assertEqual((stats["commander_castable_turn"], [mana for mana, _, _ in figures]), want)

    def test_it_pays_generic_mana_after_colourless_and_before_a_mountain(self):
        # T2: the Cavern and one other land; Sol Ring {1}, drawn, adds
        # {C}{C}: 3. Beside a Mountain the Cavern pays the Ring, and {R}{C}{C}
        # pay Chaos Warp {2}{R}, an instant. Beside Riptide Laboratory its {C}
        # does, and the Cavern's {U} and {C}{C} pay Trinket Mage {2}{U}. (Each
        # Ring paid by the other land: neither spell.)
        for land, spell in (("Mountain", "Chaos Warp"), ("Riptide Laboratory", "Trinket Mage")):
            with self.subTest(beside=land):
                deal = ["Cavern of Souls", land], [BLANK, "Sol Ring"]
                self.assertEqual(([mana for mana, _, _ in played(*deal, last=2)[0]],
                                  left_pays(sim, spell, 2, *deal, metadata=METADATA)), ([1, 3], True))

    def test_a_basic_goes_down_before_it_and_pays_a_one_mana_spell(self):
        # A player plays the basic first, and so does the land drop: on T1 it
        # pays Brainstorm {U} or Lightning Bolt {R}, which the Cavern never
        # could. T2 the Cavern.
        for basic, spell, figures in (("Island", "Brainstorm", [(1, 1, 0), (2, 2, 1)]),
                                      ("Mountain", "Lightning Bolt", [(1, 0, 1), (2, 1, 2)])):
            with self.subTest(basic=basic):
                seen, stats = played(["Cavern of Souls", basic, spell], last=2)
                self.assertEqual((seen, stats["castable_spell_by_turn"][1]), (figures, 1))

    def test_it_goes_down_before_a_land_that_makes_colourless_alone(self):
        # T1 the Island, which pays Sol Ring {1}: {C}{C}, 2. T2 the Cavern: 4,
        # and {U}, the Cavern's {R} and {C} pay Vivi {1}{U}{R}. T3 Riptide
        # Laboratory: 5. (The Laboratory on T2: no {R}, and Vivi on T3.)
        figures, stats = played(["Island", "Cavern of Souls", "Riptide Laboratory", "Sol Ring"], last=3)
        self.assertEqual((stats["commander_castable_turn"], [mana for mana, _, _ in figures]), ([2], [2, 4, 5]))

    def test_it_goes_down_before_a_reflecting_pool_with_nothing_to_copy(self):
        # Reflecting Pool with no other land out makes nothing. T1 the Cavern:
        # 1. T2 the Pool, {U} or {R}: 2. (The Pool first: 0.)
        self.assertEqual(played(["Cavern of Souls", POOL], last=2)[0], [(1, 1, 1), (2, 2, 2)])

    def test_it_goes_down_before_a_land_that_would_enter_tapped(self):
        # Turbulent Springs {U} or {R}, tapped with fewer than three other
        # lands out. T1 the Cavern, the one untapped land. T2 the Springs,
        # tapped: 1. T3: 2. (The Springs first: 0, then 2.)
        self.assertEqual(played(["Cavern of Souls", "Turbulent Springs"], last=3)[0],
                         [(1, 1, 1), (1, 1, 1), (2, 2, 2)])


class PathwayTests(unittest.TestCase):
    """Riverglide Pathway, "{T}: Add {U}." // Lavaglide Pathway, "{T}: Add
    {R}.": the face it is played as stays (owner decision 2026-12-30). The
    order chooses it: the colour that no land out makes; where both are missing
    or neither, the one that fewer of the hand's other lands make, else the
    front. In the hand it is a land of both."""

    def test_the_face_it_is_played_as_is_the_one_it_keeps(self):
        # T1 the Pathway, two missing colours to one, {U}; T2 the Mountain
        # drawn, T3 none: {U} from it each turn. No land in the hand: the front.
        self.assertEqual(played([PATHWAY], [BLANK, "Mountain"], last=3)[0], [(1, 1, 0), (2, 1, 1), (2, 1, 1)])
        self.assertEqual(played([PATHWAY], [BLANK, "Island"], last=3)[0], [(1, 1, 0), (2, 2, 0), (2, 2, 0)])

    def test_of_two_missing_colours_the_one_the_hand_does_not_make(self):
        # T1 the Pathway. The colours of the other lands held: an Island's
        # {U}; Polluted Delta's find's; Soporific Springs', the land of a spell;
        # {U} of two to {R} of one. The Delta would find the Island, {U}, not
        # Turbulent Springs, an Island Mountain that enters tapped on turn 1.
        for held, library, want in (
                (["Island"], [], (1, 0, 1)), ([OTAWARA], [], (1, 0, 1)), ([SPRINGS], [], (1, 0, 1)),
                (["Polluted Delta"], ["Island"], (1, 0, 1)), (["Island", "Mountain", OTAWARA], [], (1, 0, 1)),
                (["Polluted Delta"], ["Island", "Turbulent Springs"], (1, 0, 1)),
                (["Mountain"], [], (1, 1, 0)), ([STONEFORGE], [], (1, 1, 0)), (["Island", "Mountain"], [], (1, 1, 0)),
                (["Polluted Delta"], [], (1, 1, 0)), (["Riptide Laboratory"], [], (1, 1, 0)),
                (["Cavern of Souls"], [], (1, 1, 0))):
            for hand in ([PATHWAY, *held], [*held, PATHWAY]):
                with self.subTest(hand=hand, library=library):
                    self.assertEqual(played(hand, [], library, last=1)[0], [want])
        # Lightning Bolt {R} is paid at once, Brainstorm {U} by the Island.
        self.assertEqual([castable([PATHWAY, "Island", spell], 2) for spell in ("Lightning Bolt", "Brainstorm")],
                         [[1, 1], [0, 1]])

    def test_of_two_colours_out_the_one_the_hand_does_not_make(self):
        # T1 the Mountain, T2 the Island, T3 the Pathway, of two colours, with
        # an Island or a Mountain held.
        for held, want in (("Island", (3, 1, 2)), ("Mountain", (3, 2, 1))):
            with self.subTest(held=held):
                self.assertEqual(played(["Island", "Mountain"], [BLANK, BLANK, PATHWAY], last=3)[0][-1], (3, 2, 1))
                self.assertEqual(played(["Island", "Mountain", held], [BLANK, BLANK, PATHWAY], last=3)[0][-1], want)

    def test_the_face_that_makes_the_missing_colour(self):
        # Drawn on the turn after the lands named: beside {U} the back, beside
        # {R} or both the front. T3 or T4, no land: the same mana.
        for out, want in ((["Island"], (2, 1, 1)), (["Mountain"], (2, 1, 1)), (["Island", "Mountain"], (3, 2, 1)),
                          (["Island", "Island"], (3, 2, 1))):
            with self.subTest(out=out):
                turn = len(out) + 1
                self.assertEqual(played(out, [BLANK] * len(out) + [PATHWAY], last=turn + 1)[0][-2:], [want, want])

    def test_reflecting_pool_copies_the_face_that_is_out_alone(self):
        # "Any type that a land you control could produce": Riverglide Pathway
        # on the battlefield has no {R}. T1 its {U}, T2 the Pool's. Beside an
        # Island it is Lavaglide Pathway, and the Pool makes {U} or {R}.
        self.assertEqual(played([PATHWAY, POOL], last=2)[0], [(1, 1, 0), (2, 2, 0)])
        self.assertEqual(played(["Island"], [BLANK, PATHWAY, POOL], last=3)[0], [(1, 1, 0), (2, 1, 1), (3, 2, 2)])


class RiverpyreVergeTests(unittest.TestCase):
    """"{T}: Add {R}. {T}: Add {U}. Activate only if you control an Island or
    a Mountain." One mana, {R} or, beside a land of either type, {U} or {R}.
    Its place in the land drop is that of the mana it would make then.
    Figures as (mana, blue, red) on turns 1, 2, ..."""

    def test_its_blue_needs_an_island_or_a_mountain(self):
        # The Verge on T1, alone: {R}. T2 the other land: Otawara, Soaring
        # City makes {U} and has no type; Turbulent Springs (Island Mountain)
        # is enough while tapped.
        for other, second in ((OTAWARA, (2, 1, 1)), ("Riptide Laboratory", (2, 0, 1)), ("Island", (2, 2, 1)),
                              ("Mountain", (2, 1, 2)), ("Turbulent Springs", (1, 1, 1))):
            with self.subTest(beside=other):
                self.assertEqual(played([VERGE, other], last=2)[0], [(1, 0, 1), second])

    def test_its_mana_pays_one_symbol_of_either_colour(self):
        # Mana Drain {U}{U}: beside an Island the Verge is the second {U};
        # beside Otawara it is not. Prismari Charm {U}{R}: beside a Mountain
        # it is the {U}, beside an Island the {R}; beside Riptide Laboratory
        # there is no {U}.
        for other, spell, want in (("Island", "Mana Drain", [0, 1]), (OTAWARA, "Mana Drain", [0, 0]),
                                   ("Mountain", "Prismari Charm", [0, 1]), ("Island", "Prismari Charm", [0, 1]),
                                   ("Riptide Laboratory", "Prismari Charm", [0, 0])):
            with self.subTest(beside=other, spell=spell):
                self.assertEqual(castable([VERGE, other, spell], 2), want)

    def test_its_place_is_that_of_the_mana_it_makes(self):
        # With no other land out it makes {R} alone. T1: before an Island or a
        # Mountain, of one colour too, by its name; after Command Tower and
        # Steam Vents, of both.
        for other, want in (("Island", [(1, 0, 1), (2, 2, 1)]), ("Command Tower", [(1, 1, 1), (2, 1, 2)]),
                            ("Steam Vents", [(1, 1, 1), (2, 2, 2)])):
            with self.subTest(beside=other):
                self.assertEqual(played([other, VERGE], last=2)[0], want)
        self.assertEqual(kept([VERGE, "Mountain"]).hand.count("Mountain"), 1)
        # T2, Steam Vents out, it makes both: before the Mountain.
        self.assertEqual(kept([VERGE, "Steam Vents", "Mountain"], last=2).lands, ["Steam Vents", VERGE])


class CascadeBluffsReadingTests(unittest.TestCase):
    """"{T}: Add {C}. {U/R}, {T}: Add {U}{U}, {U}{R}, or {R}{R}.": the second
    is paid with a {U} or an {R} that another card made. Its place in the land
    drop is that of the mana it would make then. (mana, blue, red) by turn."""

    def test_a_blue_or_a_red_mana_pays_for_two(self):
        cases = {
            # Either colour pays its cost.
            "red alone": ([BLUFFS, "Mountain"], [(1, 0, 1), (2, 2, 2)]),
            # T3: the Mountain pays, {U} and two of either; or the Island does.
            "two sources": ([BLUFFS, "Island", "Mountain"], [(1, 0, 1), (2, 2, 2), (3, 3, 3)]),
            "a rock": ([BLUFFS, "Riptide Laboratory", "Arcane Signet"], [(1, 0, 0), (2, 1, 1), (3, 2, 2)]),
            # Valakut Stoneforge, tapped on T2, is no source until T3.
            "a tapped land": ([BLUFFS, STONEFORGE], [(1, 0, 0), (1, 0, 0), (2, 2, 2)]),
            # The Petal's {U} or {R} pays the turn it is cast; it is gone on T2.
            "Lotus Petal": ([BLUFFS, "Lotus Petal"], [(2, 2, 2), (1, 0, 0)]),
        }
        for label, (hand, want) in cases.items():
            with self.subTest(label):
                self.assertEqual(played(hand, last=len(want))[0], want)

    def test_colourless_mana_and_mana_for_creature_spells_alone_do_not(self):
        cases = {
            # T1 the Cavern, which counts for both colours. Its coloured mana
            # casts creature spells alone and pays no {U/R} of an ability.
            "Cavern of Souls": ([BLUFFS, "Cavern of Souls"], [(1, 1, 1), (2, 1, 1)]),
            "Sol Ring": ([BLUFFS, "Sol Ring"], [(2, 0, 0), (3, 0, 0)]),
            # T1: Bluffs {C} pays Sol Ring, {C}{C} the Signet, whose {U} or
            # {R} is the turn's one, the Bluffs being tapped; T2, no land: the
            # Signet pays the Bluffs, beside {C}{C}.
            "a rock of the turn": ([BLUFFS, "Sol Ring", "Arcane Signet"], [(2, 1, 1), (4, 2, 2)]),
        }
        for label, (hand, want) in cases.items():
            with self.subTest(label):
                self.assertEqual(played(hand, last=2)[0], want)

    def test_its_two_mana_are_two_of_one_colour_or_one_of_each(self):
        # The Island's {U} pays: {U}{U} for Mana Drain, {U}{R} for Prismari
        # Charm, {R}{R} for Crackle with Power ({X} as 0).
        for spell, want in (("Mana Drain", [0, 1]), ("Prismari Charm", [0, 1]), ("Crackle with Power", [0, 1])):
            with self.subTest(spell=spell):
                self.assertEqual(castable([BLUFFS, "Island", spell], 2), want)

    def test_the_turn_that_reads_vivi_as_payable_casts_her(self):
        # {1}{U}{R}. T3: the Mountain's {R} pays the Bluffs, whose {U} and {R}
        # and the Laboratory's {C} pay for her. Mox Amber makes its mana beside
        # her from T4 on: the three lands' and its one.
        figures, stats = played([BLUFFS, "Mountain", "Riptide Laboratory", "Mox Amber"])
        self.assertEqual((stats["commander_castable_turn"], figures),
                         ([3], [(1, 0, 1), (2, 2, 2), (3, 2, 2), (4, 3, 3)]))

    def test_its_place_is_that_of_the_mana_it_makes(self):
        # With no coloured source out it makes {C} alone: T1 after an Island,
        # Command Tower and, by its name, Riptide Laboratory. T2, the Mountain
        # out, it makes both colours: before the Island, of one.
        for other, want in (("Island", [(1, 1, 0), (2, 2, 2)]), ("Command Tower", [(1, 1, 1), (2, 2, 2)])):
            with self.subTest(beside=other):
                self.assertEqual(played([other, BLUFFS], last=2)[0], want)
        self.assertEqual(kept([BLUFFS, "Riptide Laboratory"]).hand.count("Riptide Laboratory"), 0)
        self.assertEqual(kept([BLUFFS, "Island", "Mountain"], last=2).hand.count("Island"), 1)


class FrostboilSnarlTests(unittest.TestCase):
    """"As this land enters, you may reveal an Island or Mountain card from
    your hand. If you don't, this land enters tapped. {T}: Add {U} or {R}."
    (mana, blue, red) by turn."""

    def test_an_island_or_mountain_card_in_the_hand_lets_it_enter_untapped(self):
        # It then goes before the Island or the Mountain, on T1; Turbulent
        # Springs (Island Mountain), held on T1, enters tapped on T2.
        for other, second in (("Island", (2, 2, 1)), ("Mountain", (2, 1, 2)), ("Turbulent Springs", (1, 1, 1))):
            with self.subTest(in_hand=other):
                figures, stats = played([other, SNARL], last=2)
                self.assertEqual((figures, stats["tapped_land_turns"][1]), ([(1, 1, 1), second], 0))

    def test_without_one_it_enters_tapped(self):
        # Beside Otawara, Riptide Laboratory (no land type) and Valakut
        # Awakening, a red card and no Mountain, it is tapped: played on T2,
        # after the first two, and on T1 before the third, a spell // land
        # card.
        for other, want, tapped in ((OTAWARA, [(1, 1, 0), (1, 1, 0), (2, 2, 1)], {1: 0, 2: 1}),
                                    ("Riptide Laboratory", [(1, 0, 0), (1, 0, 0), (2, 1, 1)], {1: 0, 2: 1}),
                                    (STONEFORGE, [(0, 0, 0), (1, 1, 1), (2, 1, 2)], {1: 1, 2: 1})):
            with self.subTest(in_hand=other):
                figures, stats = played([other, SNARL], last=3)
                self.assertEqual((figures, stats["tapped_land_turns"]), (want, tapped))

    def test_the_hand_is_what_counts_not_the_battlefield(self):
        # T1 the Island; T2 the Snarl drawn, no other land in the hand:
        # tapped. Steam Vents, a later name, is played on T1 and is no longer
        # there to reveal on T2.
        self.assertEqual(played(["Island"], [BLANK, SNARL], last=3)[0], [(1, 1, 0), (1, 1, 0), (2, 2, 1)])
        self.assertEqual(played([SNARL, "Steam Vents"], last=3)[0], [(1, 1, 1), (1, 1, 1), (2, 2, 2)])


class PollutedDeltaTests(unittest.TestCase):
    """"Search your library for an Island or Swamp card": Island, Steam Vents
    ("you may pay 2 life. If you don't, it enters tapped", always paid here)
    or Turbulent Springs. The Delta is the land drop of the turn it is drawn.
    It finds a land that enters untapped; of those the one that makes the most
    colours no land out makes; of those one that costs no life. ``bottom``:
    the library from the bottom up, which changes no find. (mana, blue, red)
    of the Delta's turn."""

    def found(self, hand, bottom):
        """The Delta is drawn on the turn after the lands in ``hand`` are
        out."""
        turn = len(hand) + 1
        return played(hand, [BLANK] * len(hand) + ["Polluted Delta"], bottom, last=turn)[0][-1]

    def either_way(self, hand, library, want):
        for bottom in (library, library[::-1]):
            with self.subTest(out=hand, bottom=bottom):
                self.assertEqual(self.found(hand, bottom), want)

    def test_while_red_is_missing_steam_vents_for_its_life(self):
        # No land out: two new colours to the Island's one. An Island and
        # Otawara out: {R} to none. ({U} 3 and {R} 0 with the Island.)
        self.either_way([], ["Island", "Steam Vents"], (1, 1, 1))
        self.either_way(["Island", OTAWARA], ["Island", "Steam Vents"], (3, 3, 1))

    def test_where_both_bring_as_many_new_colours_the_island_which_costs_no_life(self):
        # {U} alone missing, or no colour. (With the Vents {R} would be one
        # more each time.)
        self.either_way(["Mountain", "Mountain"], ["Island", "Steam Vents"], (3, 1, 2))
        self.either_way(["Island", "Mountain", "Mountain"], ["Island", "Steam Vents"], (4, 2, 2))
        self.either_way(["Island", "Island", "Mountain"], ["Island", "Steam Vents"], (4, 3, 1))

    def test_an_untapped_land_before_a_tapped_one_that_brings_more_colours(self):
        # Turbulent Springs enters tapped before eight lands of the opponents,
        # here before turn 4: on T1 to T3 the Island. T4: both untapped, no
        # colour missing, neither costs life: the Springs, of two colours.
        self.either_way([], ["Turbulent Springs", "Island"], (1, 1, 0))
        self.either_way(["Mountain", "Island"], ["Turbulent Springs", "Island"], (3, 2, 1))
        self.either_way(["Mountain", "Island", "Island"], ["Turbulent Springs", "Island"], (4, 3, 2))

    def test_what_the_verge_makes_now_is_what_counts(self):
        # Otawara and the Verge ({R}: no Island or Mountain out): neither
        # colour is missing. The Island costs no life, and opens the Verge's
        # {U}: {U} 3, {R} 1.
        self.either_way([OTAWARA, VERGE], ["Steam Vents", "Island"], (3, 3, 1))

    def test_a_rock_changes_no_find(self):
        # T2 the Signet, of both colours. T3: the lands out make {U} alone, so
        # {R} is missing: Steam Vents and not the Island.
        self.assertEqual(played(["Island", "Island", "Arcane Signet"], [BLANK] * 2 + ["Polluted Delta"],
                                ["Steam Vents", "Island"])[0][2], (4, 4, 2))

    def test_the_land_found_enters_by_its_own_rule_and_leaves_the_library(self):
        # T1: Turbulent Springs, tapped. A second Delta (made up: the deck has
        # one) finds nothing on T2: no land, no tapped land drop.
        figures, stats = played(["Polluted Delta"], [BLANK, "Polluted Delta"], ["Turbulent Springs"], last=2)
        self.assertEqual((figures, stats["tapped_land_turns"]), ([(0, 0, 0), (1, 1, 1)], {1: 1, 2: 0}))


class SpellLandTests(unittest.TestCase):
    """Valakut Stoneforge ("This land enters tapped. {T}: Add {R}."), Mystic
    Peak, Soporific Springs and Hydroelectric Laboratory ("you may pay 3 life.
    If you don't, it enters tapped", always paid here): the back faces of four
    spells, played as lands alone."""

    def test_which_land_they_are_played_before(self):
        # T1: Soporific Springs, untapped, before Turbulent Springs, tapped;
        # after an Island, of the same {U}; and before Riptide Laboratory,
        # which brings no colour. T2, an Island out: after the Laboratory, a
        # real land.
        self.assertEqual(played([SPRINGS, "Turbulent Springs"], last=2)[0], [(1, 1, 0), (1, 1, 0)])
        self.assertEqual(kept([SPRINGS, "Island"]).lands, ["Island"])
        self.assertEqual(kept([SPRINGS, "Riptide Laboratory"]).lands, [SPRINGS])
        self.assertEqual(kept(["Island", SPRINGS, "Riptide Laboratory"], last=2).lands,
                         ["Island", "Riptide Laboratory"])

    def test_the_four_alone_the_last_name_first(self):
        # T1 Soporific Springs {U} (the three untapped ones bring a colour
        # each); T2 the Peak {R}; T3 the Laboratory {U}; T4 the Stoneforge,
        # tapped.
        figures, stats = played([LABORATORY, SPRINGS, PEAK, STONEFORGE])
        self.assertEqual((figures, stats["tapped_land_turns"]),
                         ([(1, 1, 0), (2, 1, 1), (3, 2, 1), (3, 2, 1)], {1: 0, 2: 0}))

    def test_each_is_a_castable_spell_by_its_front_half(self):
        # T1 to T5 Mountain, Island (the colour missing), two Mountains and
        # an Island, each before the card:
        # Valakut Awakening {2}{R}, Sink into Stupor {1}{U}{U}, Pinnacle Monk
        # {3}{R}{R}, Hydroelectric Specimen {2}{U}. Ojer Axonil, a creature that
        # becomes a land, is a spell too, at {2}{R}{R}.
        for card, turn in ((STONEFORGE, 3), (SPRINGS, 5), (PEAK, 5), (LABORATORY, 3),
                           ("Ojer Axonil, Deepest Might // Temple of Power", 4)):
            with self.subTest(card=card):
                self.assertEqual(castable(["Island", "Mountain"] * 2 + [card], 5, ["Mountain"]),
                                 [int(each >= turn) for each in range(1, 6)])


class LandEntryTests(unittest.TestCase):
    """Every land of the deck is played through the run by the mana-table
    guard (tests/test_mana_simulation_tables.py)."""

    def test_how_many_lands_each_entry_rule_asks_for(self):
        # Each land drawn and played on turn n, after n - 1 others of no type,
        # and the mana of that turn: n untapped, n - 1 tapped. "Eight or more
        # lands" of the opponents: three others here.
        plain = ["Riptide Laboratory", "Cavern of Souls", OTAWARA]
        cases = {"Turbulent Springs": [0, 1, 2, 4], "Stormcarved Coast": [0, 1, 3, 4], "Spirebluff Canal": [1, 2, 3, 3],
                 "Sulfur Falls": [0, 1, 2, 3], SNARL: [0, 1, 2, 3], STONEFORGE: [0, 1, 2, 3],
                 **dict.fromkeys((PEAK, SPRINGS, LABORATORY, "Training Center", "Steam Vents"), [1, 2, 3, 4])}
        for land, want in cases.items():
            with self.subTest(land=land):
                self.assertEqual([played(plain[:n - 1], [BLANK] * (n - 1) + [land], last=n)[0][-1][0]
                                  for n in (1, 2, 3, 4)], want)

    def test_sulfur_falls_enters_untapped_beside_either_type(self):
        for first, mana in (("Island", 2), ("Mountain", 2), ("Steam Vents", 2), (OTAWARA, 1), (VERGE, 1)):
            with self.subTest(beside=first):
                self.assertEqual(played([first], [BLANK, "Sulfur Falls"], last=2)[0][1][0], mana)

    def test_a_colourless_land_still_reads_colourless(self):
        # Riptide Laboratory "{T}: Add {C}.", twice in the kept seven (made
        # up: the deck has one): turns 1 and 2 make 1 and 2, neither colour.
        stats = pinned_game(["Riptide Laboratory"] * 2 + [RUN_FILLER] * 5)
        self.assertEqual((by_turn(stats, "mana_by_turn", (1, 2)), by_turn(stats, "u_by_turn", (1, 2)),
                          by_turn(stats, "r_by_turn", (1, 2))),
                         ([[1], [2]], [[0], [0]], [[0], [0]]))

    def test_a_land_with_no_entry_stops_the_run_before_it_is_drawn(self):
        # A made-up land at the bottom of the library, under thirteen
        # fillers: the seven and ten draws never reach it. The run stops on
        # it all the same, naming the card and the module.
        metadata = copy.deepcopy(METADATA)
        metadata["Made-up Land"] = {"type_line": "Land", "oracle_text": "{T}: Add {C}.", "cmc": 0}
        order = ["Made-up Land"] + [RUN_FILLER] * 13 + ["Island"] * 3 + [RUN_FILLER] * 4
        with patch.object(random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
            with self.assertRaisesRegex(ValueError, r"mana_simulation_chain_ignition: Made-up Land"):
                sim.ENGINE.run_simulation(list(order), metadata, 1)

    def test_a_fetchland_goes_as_the_land_it_finds_by_its_own_name(self):
        # The kept seven: Polluted Delta, Mountain and five fillers; the
        # library's one Island card is a basic Island. Turn 1: the Delta, a
        # land of one new colour as the Mountain is, by its later name; it
        # finds the Island, untapped: one blue, no red. Turn 2: Mountain: one
        # of each.
        stats = pinned_game(["Polluted Delta", "Mountain"] + [RUN_FILLER] * 5, ["Island"] + [RUN_FILLER] * 12)
        self.assertEqual((by_turn(stats, "u_by_turn", (1, 2)), by_turn(stats, "r_by_turn", (1, 2))),
                         ([[1], [1]], [[0], [1]]))


class LandOrderTests(unittest.TestCase):
    """The land drop's order, written lowest first: a fetch land with nothing
    to find; a land with no mana this turn, one that would enter tapped or has
    nothing to copy; then the fewer colours no land out makes; a spell // land
    card before a real land; the fewer colours; the fewer kinds of mana ({C} of
    Shivan Reef and Cascade Bluffs is one); a tie goes to the later name.
    Cavern of Souls counts as no colour, and above Riptide Laboratory for its
    three kinds. Frostboil Snarl is tapped in every list: no neighbour of it
    there is an Island or Mountain card."""

    TWO_COLOURS = ["City of Brass", "Command Tower", "Exotic Orchard", "Fiery Islet", "Mana Confluence"]
    # On an empty battlefield, where Reflecting Pool makes nothing, Cascade
    # Bluffs {C} and Riverpyre Verge {R}, and no library holds an Island.
    REAL = [
        "Polluted Delta",
        POOL,
        SNARL, "Stormcarved Coast", "Sulfur Falls", "Turbulent Springs",
        BLUFFS, "Riptide Laboratory", "Cavern of Souls"]
    COLOURED = [
        "Island", "Mountain", OTAWARA, VERGE,
        *TWO_COLOURS, PATHWAY, "Spirebluff Canal", "Steam Vents",
        "Training Center", "Shivan Reef"]
    ORDER = [*REAL[:2], STONEFORGE, *REAL[2:], LABORATORY, PEAK, SPRINGS, *COLOURED]

    # The paid mulligan's: every real land before a spell // land card, and
    # the Pool, with nothing to copy yet, among the untapped lands all the same.
    BOTTOM_ORDER = [REAL[0], *REAL[2:6], POOL, *REAL[6:], *COLOURED, STONEFORGE, LABORATORY, PEAK, SPRINGS]

    # On turn 4 beside three Shivan Reefs: no colour is new; Spirebluff Canal
    # and, with no Island or Mountain out, Sulfur Falls enter tapped, and the
    # Verge makes {R} alone; the Bluffs make {U} or {R}, and the Pool copies
    # the Reefs' {C} too.
    LATE_ORDER = [
        STONEFORGE, SNARL, "Spirebluff Canal", "Sulfur Falls",
        LABORATORY, PEAK, SPRINGS,
        "Riptide Laboratory", "Cavern of Souls",
        "Island", "Mountain", OTAWARA, VERGE,
        *TWO_COLOURS, PATHWAY, "Steam Vents", "Stormcarved Coast",
        "Training Center", "Turbulent Springs",
        BLUFFS, POOL, "Shivan Reef"]

    def held(self, hand, bottom=(), last=1):
        return sorted(card for card in kept(hand, bottom=bottom, last=last).hand if card != BLANK)

    def test_the_first_land_drop_takes_the_higher_of_two_lands(self):
        # Off the played game's hand: the record does not say which of two
        # lands of the same mana was played.
        for lower, higher in zip(self.ORDER, self.ORDER[1:]):
            for hand in ([lower, higher], [higher, lower]):
                with self.subTest(hand=hand):
                    self.assertEqual(self.held(hand), [lower])

    def test_the_fourth_land_drop_takes_the_higher_of_two_lands(self):
        # Three Reefs (made up: the deck has one) go first.
        for lower, higher in zip(self.LATE_ORDER, self.LATE_ORDER[1:]):
            with self.subTest(lower=lower, higher=higher):
                hand = ["Shivan Reef"] * 3 + [higher, lower]
                self.assertEqual((self.held(hand, last=3), self.held(hand, last=4)),
                                 (sorted([lower, higher]), [lower]))

    def test_the_snarl_beside_an_island_stands_among_the_lands_of_both_colours(self):
        # Untapped then: after Fiery Islet and before Mana Confluence by name,
        # so before the one and after the other in the land drop.
        for other, played_first in (("Fiery Islet", SNARL), ("Mana Confluence", "Mana Confluence")):
            for hand in ([other, SNARL, "Island"], [SNARL, other, "Island"]):
                with self.subTest(hand=hand):
                    self.assertEqual(self.held(hand), sorted({*hand} - {played_first}))

    def test_the_bluffs_count_the_pool_that_would_copy_them(self):
        # T1 Riptide Laboratory, T2 the Pool: {C}{C}. T3 the Bluffs or an
        # Island, drawn: beside the Bluffs the Pool makes {U} or {R}, which
        # opens the Bluffs' own, two missing colours to one. (The Island: no
        # {R}.)
        self.assertEqual(played(["Riptide Laboratory", POOL], [BLANK, BLUFFS, "Island"], last=3)[0],
                         [(1, 0, 0), (2, 0, 0), (3, 2, 2)])

    def test_the_pool_beside_an_island_stands_among_the_lands_of_one_colour(self):
        # The Delta goes first and finds the Island; the Pool then makes {U}:
        # by name after Otawara, and before every land of both colours.
        for lower, higher in ((OTAWARA, POOL), (POOL, BLUFFS)):
            for hand in ([lower, higher], [higher, lower]):
                with self.subTest(hand=hand):
                    self.assertEqual(self.held(["Polluted Delta", *hand], ["Island"], 2), [lower])

    def test_a_paid_mulligan_bottoms_the_lower_of_two_lands(self):
        # Either of the two held six times, but for the Pathway: a second copy
        # stops the run.
        for lower, higher in zip(self.BOTTOM_ORDER, self.BOTTOM_ORDER[1:]):
            for seven in ([lower] + [higher] * 6, [higher] + [lower] * 6):
                if seven.count(PATHWAY) > 1:
                    continue
                with self.subTest(lower=lower, higher=higher, seven=seven[1]):
                    self.assertEqual(bottomed(seven), (2, lower, 6))

    def test_the_orders_name_every_land_of_the_deck(self):
        # No game shows a land left out: the tests above would compare it with
        # nothing.
        lands = {entry["name"] for entry in DECK["decklist"] if "Land" in METADATA[entry["name"]]["type_line"]
                 and METADATA[entry["name"]].get("layout") != "transform"}
        self.assertEqual((sorted(self.ORDER), sorted(self.BOTTOM_ORDER), sorted(self.LATE_ORDER)),
                         (sorted(lands), sorted(lands), sorted(lands - {"Polluted Delta"})))


class DeckTests(unittest.TestCase):
    def test_the_decklist_and_its_composition(self):
        # Counted by hand in deck.json, 2026-12-28: 25 single lands, five
        # Islands and three Mountains, five rocks, 61 other cards, Mox Amber
        # among them. A swap that moves these counts updates them by hand. No
        # run shows them all: the console prints the lands, rocks and spells,
        # not how many of each basic nor which cards are the rocks.
        cards = sim.ENGINE.build_decklist(DECK)
        kinds = sim.ENGINE.classify_cards(cards, METADATA)
        self.assertEqual((len(cards), [cards.count(basic) for basic in ("Island", "Mountain")],
                          {kind: len(names) for kind, names in kinds.items()}, sorted(kinds["rocks"])),
                         (99, [5, 3], {"lands": 33, "rocks": 5, "spells": 61}, RockCastTests.ROCKS))
        self.assertIn("Mox Amber", kinds["spells"])
        self.assertEqual({LABORATORY, PEAK, SPRINGS, STONEFORGE} - set(kinds["lands"]), set())


if __name__ == "__main__":
    unittest.main()
