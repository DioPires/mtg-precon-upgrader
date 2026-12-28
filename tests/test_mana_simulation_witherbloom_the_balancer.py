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
  counts its mana creatures of cost {G} and, for the others, an estimate of
  min(t - 2, 5) creatures on turn t (its stated heuristic). Sol Ring {1}: "{T}: Add
  {C}{C}."; Arcane Signet {2}: one mana of the commander's colours; Llanowar
  Elves {G}: "{T}: Add {G}.", summoning sick the turn it is cast. Bastion of
  Remembrance costs {2}{B} and Swiftfoot Boots {2}: spells the module never
  casts, read by its "a spell castable" figure. Forest adds {G}.

The module counts {B}, {G}, {C} and flexible ({B} or {G}) mana; the colour
figures are black plus flexible and green plus flexible. Under the
spendable-mana reading (owner-approved plan, decisions 2 and 3, 2026-11-30)
the pool is looked at after the land drop and after each card paid for; the
turn's total and each colour are the highest over those points, and
Witherbloom (with the creatures out at that point) and "a spell castable"
count when payable at one of them. A generic cost is paid with {C} first,
then {B}, then {G}, then mana of either colour.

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
        # A deck of 99 copies: every hand keeps seven of them, one is played
        # each turn, tapped. Turn t has t - 1 untapped lands: 0, 1, 2, 3
        # mana on turns 1 to 4, both land drops tapped, in every game.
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
                     [black] * GAMES, [green] * GAMES, {1: GAMES, 2: GAMES}, {0: GAMES}))


FOUR_LANDS = ["Swamp", "Forest", "Swamp", "Forest"] + [FILLER] * 3


def turn_five_draws(card):
    """A library whose turn-5 draw is ``card``, every other draw a filler."""
    return [FILLER] * 7 + [card] + [FILLER] * 4


class SpendableManaTests(unittest.TestCase):
    """The turn's record is read at its points (module docstring). On turn
    5 the module counts three creatures besides its mana creatures of cost {G}
    (min(5 - 2, 5)): Witherbloom costs {3}{B}{G} with none of them; on turn 6, four:
    {2}{B}{G}."""

    def test_lands_that_pay_for_a_rock_do_not_also_cast_witherbloom_that_turn(self):
        # Four lands ({B}{B}{G}{G}) by turn 4; turn 5 draws Arcane Signet.
        # Turn 5: the lands (4) pay the Signet, which adds one (3): the
        # {3}{B}{G} is payable at neither point. Turn 6 (no land): the lands
        # and the Signet, 5, payable: the Signet counts from the next turn.
        stats = pinned_game(FOUR_LANDS, turn_five_draws("Arcane Signet"))
        self.assertEqual((turns(stats, "mana_by_turn", 6)[3:], stats["commander_castable_turn"]),
                         ([[4], [4], [5]], [6]))

    def test_sol_ring_cast_off_one_land_casts_witherbloom_that_turn(self):
        # Turn 5 draws Sol Ring. Turn 5: four lands (4); a Swamp pays Sol
        # Ring, which adds {C}{C}: {B}{G}{G}{C}{C} (5) pay {3}{B}{G} that
        # turn. Turn 6: the lands and Sol Ring, 6.
        stats = pinned_game(FOUR_LANDS, turn_five_draws("Sol Ring"))
        self.assertEqual((turns(stats, "mana_by_turn", 6)[3:], stats["commander_castable_turn"]),
                         ([[4], [5], [6]], [5]))

    def test_a_mana_creature_lowers_the_cost_only_from_the_point_it_is_paid_for(self):
        # Turn 5 draws Llanowar Elves. Turn 5: four lands (4) and no mana
        # creature: {3}{B}{G} (5) is not payable. A Forest pays the Elves:
        # 3 left, one creature more: {2}{B}{G} (4) is not payable either.
        # Turn 6: the lands and the Elves ({G}), 5, one mana creature:
        # {1}{B}{G}, payable.
        stats = pinned_game(FOUR_LANDS, turn_five_draws("Llanowar Elves"))
        self.assertEqual((turns(stats, "mana_by_turn", 6)[3:], stats["commander_castable_turn"]),
                         ([[4], [4], [5]], [6]))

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


if __name__ == "__main__":
    unittest.main()
