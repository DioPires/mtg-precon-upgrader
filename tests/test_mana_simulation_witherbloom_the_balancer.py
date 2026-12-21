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

The module records each turn's mana as what its untapped lands, rocks and
ready dorks make at the end of the turn, and counts {B}, {G}, {C} and
flexible ({B} or {G}) mana; the colour figures are black plus flexible and
green plus flexible.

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
