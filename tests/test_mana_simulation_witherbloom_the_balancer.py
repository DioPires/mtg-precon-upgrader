"""scripts/mana_simulation_witherbloom_the_balancer.py through its simulation run.

Expected values are read off the card texts (data/card-metadata.json,
2026-12-21):
- Crypt of Agadeem, Memorial to Folly, Hagra Broodpit (the land face of Hagra
  Mauling // Hagra Broodpit): "This land enters tapped." and "{T}: Add {B}."
- Hissing Quagmire: "This land enters tapped." and "{T}: Add {B} or {G}."
- Krosan Verge, Myriad Landscape: "This land enters tapped." and
  "{T}: Add {C}."; each also searches for basic or typed lands, which a deck
  holding only copies of it cannot find.
- Tainted Wood: "{T}: Add {C}." and "{T}: Add {B} or {G}. Activate only if
  you control a Swamp." (a land with the Swamp type: Swamp, Overgrown Tomb).
- Exotic Orchard: "Add one mana of any color that a land an opponent controls
  could produce": read as the commander's colours, {B} or {G}, as the
  approved mana-table plan reads it in every deck (a goldfish has no
  opponents).
- Underground Mortuary: "This land enters tapped."; Verdant Catacombs puts the
  land it finds "onto the battlefield" and says nothing of tapped, so the land
  enters as its own text says. Swamp: "({T}: Add {B}.)", untapped.
- Bojuka Bog: "This land enters tapped." and "{T}: Add {B}."
- High Market, Phyrexian Tower: "{T}: Add {C}." (their sacrifice abilities
  need a creature to sacrifice).

- Witherbloom, the Balancer costs {6}{B}{G}, "Affinity for creatures (This
  spell costs {1} less to cast for each creature you control.)"; the module
  counts its mana creatures of cost {G} and, for the others, the number it
  declares for the turn: none on turns 1 and 2, one on 3 and 4, two from 5 on
  (owner decision 2026-12-29). Sol Ring {1}: "{T}: Add {C}{C}."; Arcane Signet {2}: one mana of the commander's colours; Llanowar
  Elves {G}: "{T}: Add {G}.", summoning sick the turn it is cast. Bastion of
  Remembrance costs {2}{B} and Swiftfoot Boots {2}: spells the module never
  casts, read by its "a spell castable" figure. Forest adds {G}.

The module's declaration is played by scripts/mana_engine_lib.py. A mana is
{B}, {G}, {C} or one of either colour, which counts in both colour figures.
Under the
spendable-mana reading (owner-approved plan, decisions 2 and 3, 2026-11-30)
the pool is looked at after the land drop and after each card paid for; the
turn's total and each colour are the highest over those points, and
Witherbloom (with the creatures out at that point) and "a spell castable"
count when payable at one of them. A generic cost is paid with {C} first,
then {B}, then {G}, then mana of either colour.

Each case runs the module's simulation (``_run_chunk``, the function the
exporter's ``run_parallel`` runs for each chunk, or ``run_simulation``, which
it calls) with the random generator seeded, or with the shuffle pinned where
the library order decides the case.
"""

import importlib
import json
import random
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.test_mana_engine_lib import copied_repo

sim = importlib.import_module("scripts.mana_simulation_witherbloom_the_balancer")
ROOT = Path(__file__).resolve().parent.parent
METADATA = json.loads((ROOT / "data" / "card-metadata.json").read_text())
# A sorcery the deck runs, {5}{B}{B}{B}: never a land drop or a mana card here.
FILLER = "Afterlife from the Loam"
HAGRA = "Hagra Mauling // Hagra Broodpit"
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


def turns(stats, key, upto):
    return [stats[key][t] for t in range(1, upto + 1)]


class TappedLandTests(unittest.TestCase):
    def test_a_land_that_enters_tapped_makes_no_mana_the_turn_it_enters(self):
        # A deck of 99 copies, one played each turn, tapped. Seven of them are
        # too many lands, on every hand; the spell // land card is a source that
        # is no land on its front face, and the first hand is kept. Turn t has
        # t - 1 untapped lands: 0, 1, 2, 3 mana on turns 1 to 4, both land drops
        # tapped, in every game.
        # Colours on turn 2 (one untapped land): black and green as the card's
        # {T} ability adds.
        cases = {
            "Crypt of Agadeem": (1, 0),
            "Memorial to Folly": (1, 0),
            HAGRA: (1, 0),
            "Bojuka Bog": (1, 0),
            "Hissing Quagmire": (1, 1),
            "Krosan Verge": (0, 0),
            "Myriad Landscape": (0, 0),
        }
        for card, (black, green) in cases.items():
            with self.subTest(card=card):
                stats = seeded_run([card] * 99)
                self.assertEqual(
                    (turns(stats, "mana_by_turn", 4), stats["b_by_turn"][2], stats["g_by_turn"][2],
                     stats["tapped_land_turns"], dict(stats["mulligan_attempts"])),
                    ([[0] * GAMES, [1] * GAMES, [2] * GAMES, [3] * GAMES],
                     [black] * GAMES, [green] * GAMES, {1: GAMES, 2: GAMES}, {0 if card == HAGRA else 2: GAMES}))


FIVE_LANDS = ["Swamp", "Forest", "Swamp", "Forest", "Swamp"] + [FILLER] * 2


def turn_five_draws(card):
    """A library whose turn-5 draw is ``card``, every other draw a filler."""
    return [FILLER] * 7 + [card] + [FILLER] * 4


class SpendableManaTests(unittest.TestCase):
    """The turn's record is read at its points (module docstring). From turn
    5 on the module counts two creatures besides its mana creatures of cost
    {G}: Witherbloom costs {4}{B}{G} with none of them."""

    def test_lands_that_pay_for_a_rock_do_not_also_cast_witherbloom_that_turn(self):
        # Five lands by turn 5, which draws Arcane Signet. Turn 5: the lands
        # (5) pay the Signet, which adds one (4): the {4}{B}{G} is payable at
        # neither point. Turn 6 (no land): the lands and the Signet, 6,
        # payable: the Signet counts from the next turn.
        stats = pinned_game(FIVE_LANDS, turn_five_draws("Arcane Signet"))
        self.assertEqual((turns(stats, "mana_by_turn", 6)[3:], stats["commander_castable_turn"]),
                         ([[4], [5], [6]], [6]))

    def test_sol_ring_cast_off_one_land_casts_witherbloom_that_turn(self):
        # Turn 5 draws Sol Ring. Turn 5: five lands (5); a Swamp pays Sol
        # Ring, which adds {C}{C}: {B}{B}{G}{G}{C}{C} (6) pay {4}{B}{G} that
        # turn. Turn 6: the lands and Sol Ring, 7.
        stats = pinned_game(FIVE_LANDS, turn_five_draws("Sol Ring"))
        self.assertEqual((turns(stats, "mana_by_turn", 6)[3:], stats["commander_castable_turn"]),
                         ([[4], [6], [7]], [5]))

    def test_a_mana_creature_lowers_the_cost_only_from_the_point_it_is_paid_for(self):
        # Turn 5 draws Llanowar Elves. Turn 5: five lands (5) and no mana
        # creature: {4}{B}{G} (6) is not payable. A Forest pays the Elves:
        # 4 left, one creature more: {3}{B}{G} (5) is not payable either.
        # Turn 6: the lands and the Elves ({G}), 6, one mana creature:
        # {3}{B}{G}, payable.
        stats = pinned_game(FIVE_LANDS, turn_five_draws("Llanowar Elves"))
        self.assertEqual((turns(stats, "mana_by_turn", 6)[3:], stats["commander_castable_turn"]),
                         ([[4], [5], [6]], [6]))

    def test_each_colour_is_read_at_its_own_highest_point(self):
        # The kept seven: Swamp, Swamp, Arcane Signet and four fillers. Turn
        # 2: two Swamps ({B}{B}: 2 black, no green) pay the Signet, which
        # adds {B} or {G} (1 black, 1 green): 2 mana, 2 black, 1 green, at
        # different points. Turn 3: two Swamps and the Signet: 3, 3 black,
        # 1 green.
        stats = pinned_game(["Swamp", "Swamp", "Arcane Signet"] + [FILLER] * 4)
        self.assertEqual(
            (turns(stats, "mana_by_turn", 3), turns(stats, "b_by_turn", 3), turns(stats, "g_by_turn", 3)),
            ([[1], [2], [3]], [[1], [2], [3]], [[0], [1], [1]]))

    def test_black_is_read_at_its_highest_point_when_a_rock_raises_it(self):
        # The kept seven: Forest, Sol Ring, Arcane Signet and four fillers.
        # Turn 1: the Forest ({G}, no black) pays Sol Ring ({C}{C}), which
        # pays the Signet ("one mana of any color in your commander's color
        # identity": {B} or {G}). The record: 2 mana (after Sol Ring), 1
        # black (after the Signet).
        stats = pinned_game(["Forest", "Sol Ring", "Arcane Signet"] + [FILLER] * 4)
        self.assertEqual((stats["mana_by_turn"][1], stats["b_by_turn"][1]), ([2], [1]))

    def test_a_spell_counts_as_castable_only_when_payable_at_one_point(self):
        # (A) The kept seven: Swamp, Forest, Arcane Signet, Bastion of
        # Remembrance ({2}{B}) and three fillers. Turn 2: {B}{G} (2) pay the
        # Signet (1): the Bastion is payable at neither point. Turn 3 (no
        # land): the lands and the Signet, 3 with black: it is. (B) The kept
        # seven: Forest, Sol Ring, Swiftfoot Boots ({2}) and four fillers.
        # Turn 1: the Forest (1) cannot pay the Boots; it pays Sol Ring,
        # whose {C}{C} can.
        signet = pinned_game(["Swamp", "Forest", "Arcane Signet", "Bastion of Remembrance"] + [FILLER] * 3)
        sol_ring = pinned_game(["Forest", "Sol Ring", "Swiftfoot Boots"] + [FILLER] * 4)
        self.assertEqual((turns(signet, "castable_spell_by_turn", 3), sol_ring["castable_spell_by_turn"][1]),
                         ([0, 0, 1], 1))


class ExoticOrchardTests(unittest.TestCase):
    def test_exotic_orchard_makes_one_mana_of_the_commanders_colours(self):
        # 99 Exotic Orchards: one untapped land on turn 1, one mana, {B} or {G}.
        stats = seeded_run(["Exotic Orchard"] * 99)
        self.assertEqual((stats["mana_by_turn"][1], stats["b_by_turn"][1], stats["g_by_turn"][1],
                          stats["tapped_land_turns"]),
                         ([1] * GAMES, [1] * GAMES, [1] * GAMES, {1: 0, 2: 0}))


class TaintedWoodTests(unittest.TestCase):
    def test_tainted_wood_adds_black_or_green_beside_a_swamp(self):
        # Turn 1 plays the other land (it ranks above Tainted Wood), turn 2
        # Tainted Wood, untapped. Turn 2's two lands: beside a Swamp, {B} and
        # {B} or {G}: 2 mana, black 2, green 1. Beside Overgrown Tomb (a Swamp
        # Forest, {B} or {G}): black 2, green 2. Beside a Forest (no Swamp):
        # {G} and {C}: black 0, green 1.
        cases = {"Swamp": (2, 2, 1), "Overgrown Tomb": (2, 2, 2), "Forest": (2, 0, 1)}
        for other, (total, black, green) in cases.items():
            with self.subTest(beside=other):
                stats = pinned_game([other, "Tainted Wood"] + [FILLER] * 5)
                self.assertEqual((stats["mana_by_turn"][2], stats["b_by_turn"][2], stats["g_by_turn"][2]),
                                 ([total], [black], [green]))


class FetchTests(unittest.TestCase):
    def test_a_fetched_land_enters_as_its_own_text_says(self):
        # Hand: Verdant Catacombs and Bojuka Bog (two lands: the hand is
        # kept). Turn 1 plays the Catacombs, which finds the library's one
        # Swamp or Forest card. Underground Mortuary enters tapped: turn 1
        # has 0 mana and a tapped land drop. A Swamp enters untapped: 1 mana,
        # {B}. Turn 2 plays Bojuka Bog, tapped: the found land's one mana,
        # and a tapped drop.
        cases = {"Underground Mortuary": ([0], [0], [1], {1: 1, 2: 1}),
                 "Swamp": ([1], [1], [1], {1: 0, 2: 1})}
        for found, (turn_1, black_1, turn_2, tapped) in cases.items():
            with self.subTest(found=found):
                stats = pinned_game(["Verdant Catacombs", "Bojuka Bog"] + [FILLER] * 5,
                                    rest=[found] + [FILLER] * 12)
                self.assertEqual((stats["mana_by_turn"][1], stats["b_by_turn"][1],
                                  stats["mana_by_turn"][2], stats["tapped_land_turns"]),
                                 (turn_1, black_1, turn_2, tapped))


def colours(stats, t):
    """Turn ``t``'s (mana, black, green)."""
    return stats["mana_by_turn"][t][0], stats["b_by_turn"][t][0], stats["g_by_turn"][t][0]


class BojukaBogTests(unittest.TestCase):
    """"This land enters tapped." and "{T}: Add {B}.": a land of one colour
    wherever the module asks what colours a land makes. Land drop (its stated
    order): untapped before tapped, then both colours, one colour, no colour;
    ties go to the later name."""

    def test_the_bog_is_played_before_a_tapped_land_of_no_colour(self):
        # Krosan Verge and Myriad Landscape: tapped, "{T}: Add {C}." Turn 1
        # the Bog, tapped; turn 2 the other land, tapped: the Bog's {B}; turn
        # 3 (no land): {B}{C}.
        for other in ("Krosan Verge", "Myriad Landscape"):
            with self.subTest(other=other):
                stats = pinned_game(["Bojuka Bog", other] + [FILLER] * 5)
                self.assertEqual([colours(stats, t) for t in (1, 2, 3)], [(0, 0, 0), (1, 1, 0), (2, 1, 0)])

    def test_the_bog_is_played_after_an_untapped_land_and_a_tapped_land_of_both_colours(self):
        # High Market ("{T}: Add {C}.", untapped) on turn 1, the Bog tapped on
        # turn 2: {C} on both. Hissing Quagmire (tapped, {B} or {G}) on turn 1,
        # the Bog on turn 2: the Quagmire's one mana. Turn 3: both lands.
        cases = {"High Market": [(1, 0, 0), (1, 0, 0), (2, 1, 0)],
                 "Hissing Quagmire": [(0, 0, 0), (1, 1, 1), (2, 2, 1)]}
        for other, want in cases.items():
            with self.subTest(other=other):
                stats = pinned_game(["Bojuka Bog", other] + [FILLER] * 5)
                self.assertEqual([colours(stats, t) for t in (1, 2, 3)], want)

    def test_the_bog_ties_with_a_tapped_land_of_one_colour(self):
        # Castle Locthwain ("enters tapped unless you control a Swamp", "{T}:
        # Add {B}."), tapped on turn 1: a tie, the later name first, the
        # Castle. Turn 2 draws and plays the Swamp: {B}{B}. Turn 3 the Bog,
        # tapped: still two. (The Bog on turn 1 would leave the Castle for turn
        # 3, untapped beside the Swamp: three.) Turn 4: three.
        stats = pinned_game(["Bojuka Bog", "Castle Locthwain"] + [FILLER] * 5,
                            rest=[FILLER] * 10 + ["Swamp", FILLER])
        self.assertEqual([colours(stats, t) for t in (1, 2, 3, 4)],
                         [(0, 0, 0), (2, 2, 0), (2, 2, 0), (3, 3, 0)])

    def test_verdant_catacombs_counts_the_bog_as_black(self):
        # Swamp, Forest and the Bog on turns 1 to 3: two black lands, one
        # green. Turn 4 draws the Catacombs, which takes the basic of the
        # scarcer colour, the Forest: {B}{B}{G}{G}. Without the Bog's black
        # the tie would go to the Swamp: {B}{B}{B}{G}.
        stats = pinned_game(["Swamp", "Forest", "Bojuka Bog"] + [FILLER] * 4,
                            rest=["Swamp", "Forest"] + [FILLER] * 8 + ["Verdant Catacombs"] + [FILLER] * 3)
        self.assertEqual(colours(stats, 4), (4, 2, 2))

    def test_a_paid_mulligan_bottoms_a_land_of_no_colour_before_the_bog(self):
        # Two hands of fillers go back; the third, seven lands, bottoms the
        # land the land drop ranks last: Krosan Verge (tapped, {C}), not the
        # Bog. Swamps on turns 1 to 5, the Bog on turn 6: turn 7 has six {B}.
        # (The Bog on the bottom: the Verge's {C} instead, five {B}.)
        lands = ["Swamp"] * 5 + ["Bojuka Bog", "Krosan Verge"]
        orders = [lands + [FILLER] * 19, lands + [FILLER] * 19, [FILLER] * 19 + lands]
        shuffles = iter(orders)
        with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), next(shuffles))):
            stats = sim._run_chunk((list(orders[0]), METADATA, 1))
        self.assertEqual((dict(stats["mulligan_attempts"]), colours(stats, 7)), ({2: 1}, (6, 6, 0)))


class LandEntryTests(unittest.TestCase):
    """Every land of the deck is played through the run by the mana-table
    guard (tests/test_mana_simulation_tables.py)."""

    def test_a_land_with_no_entry_stops_the_run_before_it_is_drawn(self):
        # A made-up land, held by no table of the module, at the bottom of
        # the library under thirteen fillers: the seven and ten draws never
        # reach it. The run stops on it all the same, naming the card.
        probe = {"type_line": "Land", "mana_cost": "", "cmc": 0.0,
                 "oracle_text": "{T}: Add {C}.", "colors": []}
        metadata = dict(METADATA, **{"Probe Land": probe})
        with self.assertRaisesRegex(ValueError, "mana_simulation_witherbloom_the_balancer.*Probe Land"):
            pinned_game(["Swamp"] * 3 + [FILLER] * 4, rest=["Probe Land"] + [FILLER] * 13, metadata=metadata)

    def test_a_colourless_land_still_reads(self):
        for card in ("High Market", "Phyrexian Tower"):
            with self.subTest(card=card):
                stats = seeded_run([card] * 99)
                self.assertEqual((stats["mana_by_turn"][1], stats["b_by_turn"][1], stats["g_by_turn"][1]),
                                 ([1] * GAMES, [0] * GAMES, [0] * GAMES))

    def test_verdant_catacombs_is_still_played_first_by_name(self):
        # Hand: Swamp and Verdant Catacombs; the library's one Swamp or Forest
        # card is a Forest. Turn 1 plays the Catacombs (the module plays a
        # fetch first) and finds the Forest: {G}, no {B}. Turn 2 adds the
        # Swamp.
        stats = pinned_game(["Swamp", "Verdant Catacombs"] + [FILLER] * 5,
                            rest=["Forest"] + [FILLER] * 12)
        self.assertEqual((stats["b_by_turn"][1], stats["g_by_turn"][1], stats["mana_by_turn"][2]),
                         ([0], [1], [2]))


BLANK = "Filler Card"   # no card of the game: never a land, a mana source or a castable spell
METADATA[BLANK] = {"type_line": "Sorcery"}
LLANOWAR, DEEP_SHADOW, BIRDS = "Llanowar Elves", "Elves of Deep Shadow", "Birds of Paradise"
CUB, TENDER, VITALITY = "Badgermole Cub", "Bloom Tender", "Enduring Vitality"
SOL_RING, SIGNET, VISITS = "Sol Ring", "Arcane Signet", "Three Visits"
WOOD, MIRE, MARKET, CATACOMBS = "Tainted Wood", "Twilight Mire", "High Market", "Verdant Catacombs"
TOMB, MORTUARY = "Overgrown Tomb", "Underground Mortuary"


def dealt(hand, draws=(), bottom=()):
    """A deck in the order it is dealt from its end: ``hand`` padded with
    blanks, the draws of turns 1, 2, ... in order, blanks after them, and
    ``bottom``, from the bottom up, where a search finds it and no draw
    reaches it."""
    return [*bottom, *[BLANK] * (14 - len(draws)), *reversed(draws), *[BLANK] * (7 - len(hand)), *reversed(hand)]


def played(hand, draws=(), bottom=()):
    """The record of one game dealt so."""
    order = dealt(hand, draws, bottom)
    with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        return sim.run_simulation(list(order), METADATA, 1)


def game_of(hand, draws=(), bottom=()):
    """One game dealt so, no turn played: the lands out, in the order they came
    out, and what she costs at a point are in no figure of the record."""
    order = dealt(hand, draws, bottom)
    with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        return sim.commander_mulligan(list(order), METADATA, {*order} & {*sim.DECK.lands})


def lands_out(hand, draws=(), bottom=()):
    """The lands of one game of lands and blanks dealt so, in the order they
    came out, one a turn."""
    game = game_of(hand, draws, bottom)
    for turn in range(1, len(hand) + len(draws) + 1):
        game.play_turn(turn)
    return game.lands


def on(stats, *which):
    """(mana, black, green) on each of the turns ``which``."""
    return [colours(stats, t) for t in which]


def mulligans(stats):
    (taken,) = stats["mulligan_attempts"]
    return taken


class CastOrderTests(unittest.TestCase):
    """A turn casts, each once and from what the ones before it leave: Sol Ring
    {1}, Arcane Signet {2}, Llanowar Elves {G}, Elves of Deep Shadow {G}, Birds
    of Paradise {G}, Three Visits {1}{G}, Badgermole Cub {1}{G}, Bloom Tender
    {1}{G}, Enduring Vitality {1}{G}{G}. Each game holds two neighbours of that
    order and the mana for one of them. Figures: (mana, black, green)."""

    def test_two_neighbours_and_mana_for_one(self):
        cases = {
            # T1: the Forest pays Sol Ring, whose {C}{C} pay the Signet ({B}
            # or {G}): 2, B 1, G 1. (The Signet first: not payable, T1 (2, 0, 1).)
            (SOL_RING, SIGNET): (["Forest", SOL_RING, SIGNET], [], [], {1: (2, 1, 1)}),
            # T2: two Forests pay the Signet, whose one pays the Elves, drawn.
            # T3: two Forests, the Signet, the Elves: 4. (The Elves first: the
            # one Forest left cannot pay the Signet: T2 no black, T3 3.)
            (SIGNET, LLANOWAR): (["Forest", "Forest", SIGNET], [BLANK, LLANOWAR], [], {2: (2, 1, 2), 3: (4, 1, 4)}),
            # T1: the Forest pays Llanowar Elves. T2: {G}{G}. (Deep Shadow:
            # {G}{B}.)
            (LLANOWAR, DEEP_SHADOW): (["Forest", LLANOWAR, DEEP_SHADOW], [], [], {1: (1, 0, 1), 2: (2, 0, 2)}),
            # T1: Deep Shadow. T2: {G}{B}. (The Birds: one of either, G 2.)
            (DEEP_SHADOW, BIRDS): (["Forest", DEEP_SHADOW, BIRDS], [], [], {1: (1, 0, 1), 2: (2, 1, 1)}),
            # T2: two Forests; one pays the Birds, drawn; the other cannot pay
            # Three Visits. T3: two Forests and the Birds, 3; they pay it, and
            # the Forest found is untapped. T4: 4. (Three Visits first: its
            # Forest pays the Birds, T3 4.)
            (BIRDS, VISITS): (["Forest", "Forest", VISITS], [BLANK, BIRDS], ["Forest"],
                              {2: (2, 0, 2), 3: (3, 1, 3), 4: (4, 1, 4)}),
            # T2: two Forests pay Three Visits, which finds the Tomb, {B} or
            # {G}: B 1. (The Cub: no black.)
            (VISITS, CUB): (["Forest", "Forest", VISITS, CUB], [], [TOMB], {2: (2, 1, 2), 3: (3, 1, 3)}),
            # T1: Llanowar Elves. T2: {G}{G}{G} pay the Cub, one left. T3: two
            # Forests, the Elves, and the Cub's two (its land and the Elves):
            # 5. (The Tender: its {G}, 4.)
            (CUB, TENDER): (["Forest", "Forest", LLANOWAR, CUB, TENDER], [], [], {2: (3, 0, 3), 3: (5, 0, 5)}),
            # T3: three Forests pay the Tender, drawn, one left. T4: three
            # Forests and its {G}: 4, no black. (The Vitality: {B} or {G}, B 1.)
            (TENDER, VITALITY): (["Forest"] * 3 + [VITALITY], [BLANK, BLANK, TENDER], [],
                                 {3: (3, 0, 3), 4: (4, 0, 4)}),
        }
        for (first, second), (hand, draws, bottom, want) in cases.items():
            for held in (hand, hand[::-1]):
                with self.subTest(first=first, then=second, hand=held):
                    self.assertEqual(on(played(held, draws, bottom), *want), list(want.values()))

    def test_the_points_of_a_turn_with_a_rock_a_search_and_a_creature(self):
        # T1: a Forest pays Llanowar Elves. T2: two Forests and the Elves,
        # {G}{G}{G}; Sol Ring, drawn: {G}{G}{C}{C}; Three Visits ({C}, {G})
        # finds the Tomb: {G}{C} and {B} or {G}; the Cub ({C}, {G}): the
        # Tomb's one. The turn: 4 mana, B 1, G 3. A spell counts as castable
        # when one of the four pays for it: Eternal Witness {1}{G}{G} the
        # first, Parallel Lives {3}{G} the second, Cauldron of Essence
        # {1}{B}{G} the third; Pitiless Plunderer {3}{B}, four mana and a
        # black, none.
        for spell, castable in (("Eternal Witness", 1), ("Parallel Lives", 1), ("Cauldron of Essence", 1),
                                ("Pitiless Plunderer", 0)):
            with self.subTest(spell=spell):
                stats = played(["Forest", "Forest", LLANOWAR, VISITS, CUB, spell], [BLANK, SOL_RING], [TOMB])
                self.assertEqual((on(stats, 1, 2), turns(stats, "castable_spell_by_turn", 2)),
                                 ([(1, 0, 1), (4, 1, 3)], [0, castable]))


class ManaCreatureTests(unittest.TestCase):
    """Llanowar Elves {G} "{T}: Add {G}."; Elves of Deep Shadow {G} "{T}: Add
    {B}. This creature deals 1 damage to you." (life is not tracked); Birds of
    Paradise {G} "{T}: Add one mana of any color."; Badgermole Cub {1}{G} "When
    this creature enters, earthbend 1." (a land becomes a creature) and
    "Whenever you tap a creature for mana, add an additional {G}."; Bloom
    Tender {1}{G}, one mana of each colour among the permanents (green, its
    own; a black one is not read); Enduring Vitality {1}{G}{G} "Creatures you
    control have '{T}: Add one mana of any color.'" (its own one is read)."""

    def test_each_makes_its_mana_from_the_turn_after_it_is_cast(self):
        # As many Forests as the card costs, the last one played on the turn
        # it is cast: their mana alone that turn, and the card's beside it on
        # the next (no land then): (mana, black, green).
        cases = {LLANOWAR: (1, (2, 0, 2)), DEEP_SHADOW: (1, (2, 1, 1)), BIRDS: (1, (2, 1, 2)),
                 CUB: (2, (3, 0, 3)), TENDER: (2, (3, 0, 3)), VITALITY: (3, (4, 1, 4))}
        for creature, (cost, after) in cases.items():
            with self.subTest(creature=creature):
                self.assertEqual(on(played(["Forest"] * cost + [creature]), cost, cost + 1),
                                 [(cost, 0, cost), after])

    def test_a_creature_is_not_cast_a_mana_short(self):
        # One Forest fewer than the card costs: the Forests' mana for good.
        for creature, cost in ((CUB, 2), (TENDER, 2), (VITALITY, 3)):
            with self.subTest(creature=creature):
                self.assertEqual(turns(played(["Forest"] * (cost - 1) + [creature] + [SIGNET] * (cost == 2)),
                                       "mana_by_turn", 4)[2:], [[cost - 1]] * 2)

    def test_the_cub_counts_the_other_mana_creatures_and_no_rock(self):
        # T1: the Forest pays Sol Ring, {C}{C}. T2: {G}{G}{C}{C}, 4, pay the
        # Elves and the Cub. T3: the lands and Sol Ring, 4; the Elves; one
        # more for the Cub's land and one for the Elves: 7, G 5 (8 with Sol
        # Ring counted).
        stats = played(["Forest", "Forest", SOL_RING, CUB, LLANOWAR])
        self.assertEqual(on(stats, 1, 2, 3, 4), [(2, 0, 1), (4, 0, 2), (7, 0, 5), (7, 0, 5)])

    def test_the_cub_counts_a_creature_from_the_turn_it_makes_mana(self):
        # T2: the Cub. T3: two Forests and its land's one, 3; Deep Shadow,
        # drawn, is cast. T4: 3, its {B}, and one more {G} for tapping it: 5.
        stats = played(["Forest", "Forest", CUB], [BLANK, BLANK, DEEP_SHADOW])
        self.assertEqual(on(stats, 2, 3, 4), [(2, 0, 2), (3, 0, 3), (5, 1, 4)])


class MulliganTests(unittest.TestCase):
    """The sources are the lands and, where the hand can cast them, the two
    rocks, Llanowar Elves, Elves of Deep Shadow and Birds of Paradise; the
    other three mana creatures are never one. The first mulligan is free, the
    second bottoms one card; the same seven is dealt each time where nothing
    else is said."""

    def third(self, hand, draws=()):
        """The record of a game whose first two sevens are blanks and whose
        third is ``hand`` and blanks, ``draws`` drawn on turns 1, 2, ...; each
        shuffle orders the same cards."""
        last = dealt(hand, draws)
        orders = iter([[*last[14 - len(draws):], *last[:14 - len(draws)]]] * 2 + [last])
        with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), next(orders))):
            return sim.run_simulation(list(last), METADATA, 1)

    def test_which_cards_keep_a_hand_with_one_land(self):
        # A Forest does not cast Arcane Signet {2}.
        for card, taken in ((SOL_RING, 0), (SIGNET, 2), (LLANOWAR, 0), (DEEP_SHADOW, 0), (BIRDS, 0), (CUB, 2),
                            (TENDER, 2), (VITALITY, 2), (VISITS, 2), ("Swiftfoot Boots", 2)):
            with self.subTest(card=card):
                self.assertEqual(mulligans(played(["Forest", card])), taken)

    def test_a_hand_of_more_than_five_lands_goes_back(self):
        self.assertEqual([mulligans(played(["Swamp"] * lands)) for lands in (5, 6, 7)], [0, 2, 2])

    def test_a_paid_mulligan_keeps_a_source_the_hand_can_cast_over_a_blank(self):
        # Two sevens of blanks go back. The third holds the creature, a Forest
        # and blanks (mana value 0): a blank goes to the bottom. T1: the Forest
        # pays the creature. T2: 2. (On the bottom, for its mana value 1: 1.) A
        # Swamp casts none of the three: the creature goes, and a Forest drawn
        # on T1 finds it gone: T3 2 (3 with it).
        for creature in (LLANOWAR, DEEP_SHADOW, BIRDS):
            with self.subTest(creature=creature):
                self.assertEqual(turns(self.third(["Forest", creature]), "mana_by_turn", 2), [[1], [2]])
                self.assertEqual(turns(self.third(["Swamp", creature], ["Forest"]), "mana_by_turn", 3),
                                 [[1], [2], [2]])

    def test_when_every_card_is_a_source_which_goes(self):
        # Two sevens of blanks go back; every card of the third is a source.
        # Four lands: the sources go first, the highest mana value, then the
        # first drawn: of three Forests, Tainted Wood and the three creatures
        # of {G}, Llanowar Elves, drawn first. T1: Deep Shadow (cast before
        # the Birds). T2: two Forests and its {B}. (A land on the bottom: T1
        # Llanowar Elves, T2 no black.) Five lands: a land, the one the land
        # drop ranks last, the Wood, and all four Forests are played: T4
        # 4 Forests and the two creatures, 6; T5 no more land, 6 (7 with it).
        four = self.third([LLANOWAR, "Forest", "Forest", "Forest", WOOD, DEEP_SHADOW, BIRDS])
        self.assertEqual((mulligans(four), on(four, 1, 2)), (2, [(1, 0, 1), (3, 1, 2)]))
        five = self.third([LLANOWAR, "Forest", WOOD, "Forest", "Forest", "Forest", BIRDS])
        self.assertEqual((mulligans(five), turns(five, "mana_by_turn", 5)), (2, [[1], [3], [5], [6], [6]]))


class CastableTests(unittest.TestCase):
    def test_no_mana_card_in_the_hand_is_a_castable_spell(self):
        # As many lands as the card costs, all of them {G} or {B} as it asks:
        # payable from that turn. A rock, a search and a mana creature never
        # count, nor does Hagra Mauling {2}{B}{B}, played as a land; Swiftfoot
        # Boots {2} and Eternal Witness {1}{G}{G} do.
        for card, land, cost, castable in (
                (SOL_RING, "Forest", 1, 0), (SIGNET, "Forest", 2, 0), (VISITS, "Forest", 2, 0),
                (LLANOWAR, "Forest", 1, 0), (DEEP_SHADOW, "Forest", 1, 0), (BIRDS, "Forest", 1, 0),
                (CUB, "Forest", 2, 0), (TENDER, "Forest", 2, 0), (VITALITY, "Forest", 3, 0), (HAGRA, "Swamp", 4, 0),
                ("Swiftfoot Boots", "Forest", 2, 1), ("Eternal Witness", "Forest", 3, 1)):
            with self.subTest(card=card):
                # Two sources keep each hand: a land more than the card costs.
                stats = played([land] * (cost + 1) + [card])
                self.assertEqual([stats["castable_spell_by_turn"][t] for t in (cost, cost + 1)], [castable] * 2)


class CompositionTests(unittest.TestCase):
    def test_the_deck_as_published(self):
        # data/commanders/witherbloom-the-balancer/deck.json: 37 lands (16
        # basic), the two rocks and the six mana creatures among the rocks,
        # Three Visits among the 54 spells. No game reads where a card is
        # counted.
        deck = json.loads((ROOT / "data" / "commanders" / "witherbloom-the-balancer" / "deck.json").read_text())
        found = sim.classify_cards(sim.build_decklist(deck), METADATA)
        self.assertEqual({kind: len(names) for kind, names in found.items()}, {"lands": 37, "rocks": 8, "spells": 54})
        self.assertEqual(sorted(found["rocks"]), sorted([SOL_RING, SIGNET, LLANOWAR, DEEP_SHADOW, BIRDS, CUB, TENDER,
                                                         VITALITY]))
        self.assertEqual((found["lands"].count("Swamp"), found["lands"].count("Forest"), HAGRA in found["lands"],
                          VISITS in found["spells"]), (10, 6, True, True))


class WitherbloomCostTests(unittest.TestCase):
    """{6}{B}{G}, {1} less for each of Llanowar Elves, Elves of Deep Shadow and
    Birds of Paradise out and for the creatures the module assumes: none on
    turns 1 and 2, one on 3 and 4, two from 5 on (owner decision 2026-12-29;
    the other three mana creatures are among them). She is never cast. The
    first turn a point pays for her:"""

    def first(self, hand, draws=(), bottom=()):
        return played(hand, draws, bottom)["commander_castable_turn"]

    def test_with_no_creature_out(self):
        # Turn 4 with four lands, {C}{C} and the Signet, 7 mana: {5}{B}{G}.
        # Turn 5, not turn 4, with four lands and {C}{C}, 6: {4}{B}{G}. Turn 6
        # with six lands. Never with five, 5 mana.
        four, sixth = ["Swamp", "Forest"] * 2, [BLANK] * 5 + ["Forest"]
        for hand, draws, turn in ((four + [SOL_RING, SIGNET], [], [4]), (four + [SOL_RING], [], [5]),
                                  (four + ["Swamp"], sixth, [6]), (four + ["Swamp"], [], [])):
            with self.subTest(hand=hand, draws=draws):
                self.assertEqual(self.first(hand, draws), turn)

    def test_on_turn_three(self):
        # T1: a Swamp (before the Forest by name) pays Sol Ring, which pays the
        # Signet. T2: two Swamps, {C}{C} and the Signet, 5; {C} and the
        # Signet's {G} pay Three Visits, which finds the Tomb. T3: the Forest;
        # four lands and the rocks' 3: 7 mana, {5}{B}{G}. (With none assumed on
        # turn 3, {6}{B}{G}, turn 4.)
        hand = ["Forest", "Swamp", "Swamp", SOL_RING, SIGNET, VISITS]
        stats = played(hand, bottom=[TOMB])
        self.assertEqual((turns(stats, "mana_by_turn", 3), stats["commander_castable_turn"]), ([[2], [5], [7]], [3]))
        # One and no more, on turn 4 too: three lands, {C}{C} and the Signet,
        # 6 mana, are one short of {5}{B}{G}; turn 5, {4}{B}{G}. (Two assumed
        # on turn 3 or 4: that turn.)
        self.assertEqual(self.first(["Forest", "Swamp", "Swamp", SOL_RING, SIGNET]), [5])

    def test_none_is_assumed_on_turn_two(self):
        # T1: the Swamp (before the Forest by name) pays Sol Ring, {C}{C} the
        # Signet, its {G} Llanowar Elves. T2: Swamp, Forest, {C}{C}, the Signet
        # and the Elves: 6 mana, and {5}{B}{G}. T3 (no land): 6 mana, one more
        # creature: {4}{B}{G}.
        stats = played(["Forest", "Swamp", SOL_RING, SIGNET, LLANOWAR])
        self.assertEqual((turns(stats, "mana_by_turn", 3), stats["commander_castable_turn"]), ([[2], [6], [6]], [3]))

    def test_what_she_costs_at_each_point(self):
        # T1: the Forest, {6}{B}{G}, none assumed; it pays Llanowar Elves, one
        # creature out: {5}{B}{G}. T2 (no land, one point): {5}{B}{G}, none
        # assumed. T3 and T4: one assumed, {4}{B}{G}. T5 to T10: two,
        # {3}{B}{G}.
        def cost(generic):
            return generic, (0, 0, 1, 0, 1), ()      # and {B}{G}: the pips in the order WUBRG, no hybrid
        game, found = game_of(["Forest", LLANOWAR]), []
        for turn in range(1, 11):
            game.play_turn(turn)
            found.append([point.commander for point in game.points])
        self.assertEqual(found, [[cost(6), cost(5)], [cost(5)]] + [[cost(4)]] * 2 + [[cost(3)]] * 6)

    def test_two_are_assumed_at_most(self):
        # Five lands: {4}{B}{G} from turn 5 to turn 10, one mana short. A sixth
        # on any turn from 7 to 10 pays it: two are still assumed.
        for turn in (7, 8, 9, 10):
            with self.subTest(sixth_land=turn):
                self.assertEqual(self.first(FIVE_LANDS[:5], [BLANK] * (turn - 1) + ["Swamp"]), [turn])

    def test_the_published_method_states_the_numbers_assumed(self):
        published = json.loads((ROOT / "data" / "commanders" / "witherbloom-the-balancer" / "simulation.json"
                                ).read_text())
        self.assertIn("a fixed number of other creatures: none on turns 1 and 2, one on turns 3 and 4, two from "
                      "turn 5 on. ", published["commanderTiming"]["method"])
        self.assertIn("scripts/measure_witherbloom_creatures.py", published["commanderTiming"]["method"])

    def test_her_colours_are_never_reduced(self):
        # Ten Forests: ten mana on turn 10 and no {B}.
        self.assertEqual(self.first(["Forest"] * 7, ["Forest"] * 3), [])

    def test_with_one_creature_out(self):
        # Four lands and the creature's one, 5 mana from turn 5 on. Each of
        # the three counted: {3}{B}{G} on turn 5 ({4}{B}{G} on turn 4, 5 mana
        # at most). The other three are among the assumed ones: {4}{B}{G},
        # one short on every turn.
        for creature, turn in ((LLANOWAR, [5]), (DEEP_SHADOW, [5]), (BIRDS, [5]), (CUB, []), (TENDER, []),
                               (VITALITY, [])):
            with self.subTest(creature=creature):
                stats = played(["Swamp", "Forest"] * 2 + [creature])
                self.assertEqual((stats["mana_by_turn"][5], stats["commander_castable_turn"]), ([5], turn))

    def test_with_three_creatures_out(self):
        # T1: the Forest pays Llanowar Elves. T2: {G}{G} pay Deep Shadow and
        # the Birds. T3: {G}{G}{B} and the Birds' one, 4, and three creatures
        # beside the one assumed: {2}{B}{G}. (One of the three not counted:
        # {3}{B}{G}, turn 5.)
        self.assertEqual(self.first(["Forest", LLANOWAR, DEEP_SHADOW, BIRDS]), [3])

    def test_a_creature_cast_this_turn_counts_from_the_point_it_is_paid_for(self):
        # Five lands. Turn 6: 5 mana and {4}{B}{G}; the Birds, drawn, take
        # one mana and one off the cost: 4 and {3}{B}{G}. Turn 7: 6 mana and
        # {3}{B}{G}. (Counted from the turn's start: turn 6.)
        self.assertEqual(self.first(FIVE_LANDS[:5], [BLANK] * 5 + [BIRDS]), [7])


class MeasuredCreaturesTests(unittest.TestCase):
    """scripts/measure_witherbloom_creatures.py as its user runs it, in a
    temporary copy with the exporter cut to 16 games of each simulation. The
    deck there is of Forests made up as creatures too: a land drop puts one
    creature more out a turn, and {G} alone never pays for Witherbloom. The
    worked game has a deck of its own, dealt as it is written."""

    DECK_FILE, CARDS = "data/commanders/witherbloom-the-balancer/deck.json", "data/card-metadata.json"

    def measured(self, elves=0, changed_after=False, worked=None):
        repo = copied_repo(self, "witherbloom-the-balancer")
        exporter = repo / "scripts" / "export_simulation_results.py"
        text = exporter.read_text()
        for name, games in (("NUM_GAMES", "100_000"), ("GOLDFISH_GAMES", "10_000")):
            self.assertEqual(text.count(f"\n{name} = {games}\n"), 1)
            text = text.replace(f"\n{name} = {games}\n", f"\n{name} = 16\n")
        metadata = json.loads((repo / self.CARDS).read_text())
        if worked:
            text += "\nrandom.shuffle = lambda cards: None\n"
            metadata["Bear"] = {"type_line": "Creature — Bear", "cmc": 2, "mana_cost": "{1}{G}", "colors": ["G"],
                                "oracle_text": "", "power": "2", "toughness": "2"}
        else:
            metadata["Forest"]["type_line"] = "Basic Land Creature — Forest"
        exporter.write_text(text)
        (repo / self.CARDS).write_text(json.dumps(metadata))
        deck = json.loads((repo / self.DECK_FILE).read_text())

        def run(script, *arguments):
            return subprocess.run([sys.executable, str(repo / "scripts" / script), *arguments], cwd=repo,
                                  capture_output=True, text=True)

        def write(land):
            deck.update(winConditions=[], decklist=[
                {"name": name, "type": "Creature" if name == "Bear" else "Land",
                 "primary_role": "threat" if name == "Bear" else "land"} for name in worked] if worked else [
                {"name": land, "type": "Land", "primary_role": "land", "quantity": 99 - elves},
                {"name": LLANOWAR, "type": "Creature", "primary_role": "ramp", "quantity": elves}])
            (repo / self.DECK_FILE).write_text(json.dumps(deck))
        write("Forest")
        done = run("export_simulation_results.py", "--deck", "witherbloom-the-balancer")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        if changed_after:
            write("Swamp")
        return run("measure_witherbloom_creatures.py")

    def test_the_creatures_out_as_each_turn_begins(self):
        # Turn, games, mean, rounded, declared (none, none, one, one, then
        # two), and the share of games with 0, 1, 2, 3, 4 or more.
        done = self.measured()
        self.assertEqual(done.returncode, 0, done.stderr)
        declared = [0, 0, 1, 1, 2, 2, 2, 2, 2, 2]
        self.assertEqual([line.split() for line in done.stdout.splitlines()[1:]], [
            [str(turn), "16", f"{turn}.00", str(turn), str(declared[turn - 1]),
             *("100.0" if number == min(turn, 4) else "0.0" for number in range(5))] for turn in range(1, 11)])

    def test_a_game_that_casts_creatures_and_then_the_commander(self):
        # Every game is this one: three Bears ({1}{G}), two Forests and two
        # Swamps kept, then a land a turn. The Bears are cast on turns 2, 3
        # and 4, so turns 3, 4 and 5 begin with one, two and three (read
        # after the casts, turn 2 would have one). Her cost {6}{B}{G}, {1}
        # less a creature: 8 on two lands, 7 on three, 6 on four, and 5 on
        # turn 5's five, which cast her: no game is left from turn 6 on.
        opening = ["Forest", "Swamp", "Forest", "Swamp", "Bear", "Bear", "Bear"]
        draws = ["Forest", "Swamp"] * 46
        done = self.measured(worked=[*reversed(draws), *opening])
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual([line.split() for line in done.stdout.splitlines()[1:]], [
            ["1", "16", "0.00", "0", "0", "100.0", "0.0", "0.0", "0.0", "0.0"],
            ["2", "16", "0.00", "0", "0", "100.0", "0.0", "0.0", "0.0", "0.0"],
            ["3", "16", "1.00", "1", "1", "0.0", "100.0", "0.0", "0.0", "0.0"],
            ["4", "16", "2.00", "2", "1", "0.0", "0.0", "100.0", "0.0", "0.0"],
            ["5", "16", "3.00", "3", "2", "0.0", "0.0", "0.0", "100.0", "0.0"],
            *([str(turn), "0"] for turn in range(6, 11))])

    def test_a_creature_the_simulation_counts_by_itself_is_left_out(self):
        # Beside 50 Llanowar Elves, each cast for {G}: a land a turn at most,
        # so no game has three Forests out on turn 2, nor four on turn 3.
        done = self.measured(elves=50)
        self.assertEqual(done.returncode, 0, done.stderr)
        turns_read = [line.split() for line in done.stdout.splitlines()[1:]]
        self.assertEqual((turns_read[1][-2:], turns_read[2][-1]), (["0.0", "0.0"], "0.0"))

    def test_a_simulation_file_of_another_list_stops_the_run(self):
        done = self.measured(changed_after=True)
        self.assertEqual((done.returncode, done.stdout), (1, ""))
        self.assertIn("export the deck first", done.stderr)


class TaintedWoodPlaceTests(unittest.TestCase):
    """"{T}: Add {C}. / {T}: Add {B} or {G}. Activate only if you control a
    Swamp." The module places it in the land drop, and counts it when Verdant
    Catacombs looks for the scarcer colour, as a land of no colour, whatever is
    out (kept)."""

    def test_alone_it_makes_colourless(self):
        self.assertEqual(on(played([WOOD, BIRDS]), 1, 2), [(1, 0, 0), (1, 0, 0)])

    def test_it_waits_for_a_basic_even_beside_a_swamp(self):
        # T1: the Swamp (one colour, before the Forest by name). T2: the
        # Forest, though the Wood would make {B} or {G}. T3: the Wood.
        # (Placed by what it makes: T2 (2, 2, 1).)
        self.assertEqual(on(played(["Forest", WOOD, "Swamp"]), 1, 2, 3), [(1, 1, 0), (2, 1, 1), (3, 2, 2)])

    def test_the_catacombs_do_not_count_it(self):
        # Swamp, Forest and the Wood on turns 1 to 3: one source of each
        # colour. Turn 4: the Catacombs take the Swamp (black first among
        # equals): {B}{B}{G} and the Wood's one. Counted as a black source it
        # would send them for the Forest: (4, 2, 3). (Counted as both colours,
        # still a tie: no game tells that from none.)
        stats = played(["Swamp", "Forest", WOOD], [BLANK] * 3 + [CATACOMBS], ["Swamp", "Forest"])
        self.assertEqual(on(stats, 3, 4), [(3, 2, 2), (4, 3, 2)])

    def test_a_swamp_found_later_in_the_turn_leaves_its_mana_colourless(self):
        # T1: the Forest pays Sol Ring. T2: the Wood: {G}{C}{C}{C}, 4; Three
        # Visits finds the Tomb: {C}{C} and one {B} or {G}, so the Vitality
        # {1}{G}{G} is not payable (it is by the cards: the Wood's {G}). T3:
        # High Market, 6: the Vitality. T4: 7.
        stats = played(["Forest", SOL_RING, WOOD, VISITS, VITALITY], [BLANK, BLANK, MARKET], [TOMB])
        self.assertEqual(turns(stats, "mana_by_turn", 4)[1:], [[4], [6], [7]])


class LandReadingTests(unittest.TestCase):
    """The order of the land drop: a fetch land; an untapped land of both
    colours, of one, of none; a tapped land of both colours, of one, of none;
    the later name among equals. Hissing Quagmire "enters tapped", {B} or {G};
    Memorial to Folly "enters tapped", {B}; Krosan Verge "enters tapped",
    {C}."""

    def test_twilight_mire_is_a_free_mana_of_either_colour(self):
        # Kept: the card alone makes {C} ("{B/G}, {T}: Add {B}{B}, {B}{G}, or
        # {G}{G}." costs one). T1: one, {B} or {G}, which pays Llanowar Elves.
        # T2: the two.
        self.assertEqual(on(played([MIRE, LLANOWAR]), 1, 2), [(1, 1, 1), (2, 1, 2)])

    def test_the_cemetery_enters_untapped_beside_a_swamp_or_a_forest(self):
        # "This land enters tapped unless you control a Swamp or a Forest."
        for basic, want in (("Swamp", [(1, 1, 0), (2, 2, 1)]), ("Forest", [(1, 0, 1), (2, 1, 2)])):
            with self.subTest(beside=basic):
                self.assertEqual(on(played([basic, "Woodland Cemetery"]), 1, 2), want)

    def test_the_land_drop_plays_each_rank_in_order(self):
        # T1: Verdant Catacombs for a Swamp. T2: Command Tower. T3: the Swamp.
        # T4: High Market. T5 to T7: the Quagmire, the Memorial, the Verge,
        # each tapped on its turn. T8: all seven.
        hand = [CATACOMBS, "Command Tower", "Swamp", MARKET, "Hissing Quagmire"]
        for held in (hand, hand[::-1]):
            with self.subTest(hand=held):
                self.assertEqual(on(played(held, ["Memorial to Folly", "Krosan Verge"], ["Swamp"]), *range(1, 9)),
                                 [(1, 1, 0), (2, 2, 1), (3, 3, 1), (4, 3, 1), (4, 3, 1), (5, 4, 2), (6, 5, 2),
                                  (7, 5, 2)])

    def test_the_order_of_the_lands_of_a_rank(self):
        # The later name first, by what each is that turn. The record tells
        # few of these apart, so the lands out are read: the Marsh is tapped
        # beside three lands, the Glade beside fewer than two, the Cemetery
        # with no Swamp or Forest out, the Castle with no Swamp.
        marsh, glade, cemetery, castle = "Blooming Marsh", "Deathcap Glade", "Woodland Cemetery", "Castle Locthwain"
        for hand, draws, bottom, want in (
                ([marsh, glade, "Llanowar Wastes", TOMB, MIRE], [cemetery, "Command Tower", "Exotic Orchard"], [],
                 [MIRE, TOMB, cemetery, "Llanowar Wastes", "Exotic Orchard", glade, "Command Tower", marsh]),
                ([marsh, "Command Tower"], [], [], ["Command Tower", marsh]),
                ([TOMB, cemetery], [BLANK, MIRE], [], [TOMB, cemetery, MIRE]),
                ([TOMB, cemetery], [BLANK, CATACOMBS], ["Swamp"], [TOMB, "Swamp", cemetery]),
                (["Forest", castle, "Swamp"], [], [], ["Swamp", "Forest", castle]),
                ([MARKET, "Phyrexian Tower", WOOD], [], [], [WOOD, "Phyrexian Tower", MARKET]),
                ([glade, "Hissing Quagmire", MORTUARY, cemetery], [], [],
                 [cemetery, MORTUARY, glade, "Hissing Quagmire"]),
                ([glade, "Hissing Quagmire"], [], [], ["Hissing Quagmire", glade]),
                (["Bojuka Bog", castle, "Crypt of Agadeem", HAGRA, "Memorial to Folly"], [], [],
                 ["Memorial to Folly", HAGRA, "Crypt of Agadeem", castle, "Bojuka Bog"]),
                (["Krosan Verge", "Myriad Landscape"], [], [], ["Myriad Landscape", "Krosan Verge"])):
            with self.subTest(hand=hand, draws=draws):
                self.assertEqual(lands_out(hand, draws, bottom), want)

    def test_the_later_name_goes_first_among_equals(self):
        for held in (["Forest", "Swamp"], ["Swamp", "Forest"]):
            self.assertEqual(on(played(held), 1, 2), [(1, 1, 0), (2, 1, 1)])


class CatacombsTests(unittest.TestCase):
    """Verdant Catacombs: "Search your library for a Swamp or Forest card, put
    it onto the battlefield". With at most two lands out, Overgrown Tomb where
    it is there; else the basic of the colour the lands out make less of, black
    among equals; else the card nearest to the library's bottom."""

    def test_overgrown_tomb_with_at_most_two_lands_out(self):
        library = ["Swamp", "Forest", TOMB]
        for hand, draws, turn, want in ((["Forest", CATACOMBS], [], 1, (1, 1, 1)),
                                        (["Swamp", "Forest"], [BLANK, BLANK, CATACOMBS], 3, (3, 2, 2)),
                                        # Three out, two of them black: the Forest. (The Tomb: B 3.)
                                        (["Swamp", "Forest", "Swamp"], [BLANK] * 3 + [CATACOMBS], 4, (4, 2, 2))):
            with self.subTest(lands_out=turn - 1):
                self.assertEqual(on(played(hand, draws, library), turn), [want])

    def test_the_basic_of_the_scarcer_colour_black_among_equals(self):
        # One black, one green, High Market: the Swamp, wherever the two
        # stand. Beside Deep Shadow too, whose {B} is not counted: T4 5 mana.
        for library in (["Forest", "Swamp"], ["Swamp", "Forest"]):
            for creature, want in ((BLANK, (4, 2, 1)), (DEEP_SHADOW, (5, 3, 1))):
                with self.subTest(library=library, beside=creature):
                    stats = played(["Swamp", "Forest", MARKET, creature], [BLANK] * 3 + [CATACOMBS], library)
                    self.assertEqual(on(stats, 4), [want])
            # Two black, one green: the Forest.
            stats = played(["Swamp", "Forest", "Swamp"], [BLANK] * 3 + [CATACOMBS], library)
            self.assertEqual(on(stats, 4), [(4, 2, 2)])

    def test_no_other_land_goes_before_the_basic(self):
        # T1: the Catacombs before the Forest, no land out: a tie, so black,
        # and the Swamp, untapped, not Underground Mortuary, nearer to the
        # bottom (tapped, T1 no mana). T2: the Forest.
        stats = played(["Forest", CATACOMBS], bottom=[MORTUARY, "Swamp"])
        self.assertEqual(on(stats, 1, 2), [(1, 1, 0), (2, 1, 1)])

    def test_with_no_such_basic_the_card_nearest_to_the_bottom(self):
        # A tie, so black, and no Swamp there. Underground Mortuary, the
        # lowest: tapped, T4 the three lands, T5 four, {B} or {G} among them.
        # The Forest, the lowest: T4 four.
        for library, want in (([MORTUARY, "Forest"], [(3, 1, 1), (4, 2, 2)]),
                              (["Forest", MORTUARY], [(4, 1, 2), (4, 1, 2)])):
            with self.subTest(library=library):
                stats = played(["Swamp", "Forest", MARKET], [BLANK] * 3 + [CATACOMBS], library)
                self.assertEqual(on(stats, 4, 5), want)


class ThreeVisitsTests(unittest.TestCase):
    """More of its games are in tests/test_mana_simulation_mana_cards.py."""

    def test_overgrown_tomb_then_a_forest_then_underground_mortuary(self):
        # T1, T2: Swamp and Forest, {B}{G}, pay it. The Tomb and the Forest
        # are untapped, one more point below the turn's highest: B 1, G 1
        # either way. T3 (no land): three lands, the Tomb's one of either, the
        # Forest's {G}, the Mortuary's (tapped on T2) of either. With none of
        # them left it is not cast: 2.
        for library, want in ((["Forest", MORTUARY, TOMB], (3, 2, 2)), ([TOMB, MORTUARY, "Forest"], (3, 2, 2)),
                              ([MORTUARY, "Forest"], (3, 1, 2)), ([MORTUARY], (3, 2, 2)), (["Swamp"], (2, 1, 1))):
            with self.subTest(library=library):
                self.assertEqual(on(played(["Swamp", "Forest", VISITS], bottom=library), 2, 3), [(2, 1, 1), want])

    def test_the_land_it_finds_pays_this_turn_unless_it_enters_tapped(self):
        # T1: Llanowar Elves. T2: {G}{G}{G} pay it; the one left and the land
        # found pay the Tender, whose {G} is there on T3: 5; the Mortuary is
        # tapped: no Tender on T2, 4 on T3.
        for found, third in ((TOMB, 5), ("Forest", 5), (MORTUARY, 4)):
            with self.subTest(found=found):
                stats = played(["Forest", "Forest", LLANOWAR, VISITS, TENDER], bottom=[found])
                self.assertEqual(turns(stats, "mana_by_turn", 3), [[1], [3], [third]])


if __name__ == "__main__":
    unittest.main()
