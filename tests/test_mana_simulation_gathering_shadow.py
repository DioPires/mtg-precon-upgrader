"""scripts/mana_simulation_gathering_shadow.py through its public functions.

Expected values are read off the card costs (data/card-metadata.json,
2026-11-30): The Great Goblin costs {1}{B/R}{B/R}, and a two-colour hybrid
symbol is one mana that either of its colours pays (owner decision
2026-11-30).

The land tests read the card texts in data/card-metadata.json (2026-12-21)
and the module's own choices, which its docstring states: which land it plays
first (a fetch land always, else untapped first, then two points for each
colour the land would make, ties by the later name), which land a fetch finds
(with two lands or fewer a shock land for the scarcest colour, else a basic of
the scarcest colour, else the first it can find), and Turbulent Springs and
Turbulent Wetlands untapped from the fourth land drop (DEC-688 / DEC-946).
"""

import importlib
import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sim = importlib.import_module("scripts.mana_simulation_gathering_shadow")
ROOT = Path(__file__).resolve().parent.parent
METADATA = json.loads((ROOT / "data" / "card-metadata.json").read_text())
GOBLIN = "The Great Goblin"
# A sorcery of the deck ({2}{U}): never a land drop or a mana card here.
FILLER = "Windfall"


def pinned_game(seven, rest=(FILLER,) * 12, metadata=METADATA):
    """run_simulation, one game, the shuffle pinned: ``seven`` is the opening
    hand and ``rest`` the library, drawn from its end (turn 1 draws
    ``rest[-1]``)."""
    order = list(rest) + list(seven)
    with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        return sim.run_simulation(list(order), metadata, 1)


def turns(stats, *ts):
    """Mana on each of turns ``ts``."""
    return [stats["mana_by_turn"][t][0] for t in ts]


def colours(stats, t):
    """(U, B, R): the mana of each colour on turn ``t``."""
    return tuple(stats[f"{c}_by_turn"][t][0] for c in "ubr")


def castable(hand, mana):
    """The castable-spell check (can_cast_from_hand) on ``hand`` with one
    mana of each letter of ``mana`` (C colourless)."""
    state = SimpleNamespace(hand=list(hand), land_set=set(), metadata=METADATA)
    return sim.can_cast_from_hand(state, sim.ManaPool([frozenset({c}) for c in mana]))


class HybridCostTests(unittest.TestCase):
    def test_a_hybrid_symbol_is_one_mana_of_either_colour(self):
        self.assertEqual(METADATA[GOBLIN]["mana_cost"], "{1}{B/R}{B/R}")
        self.assertEqual(sim.parse_mana_cost(METADATA[GOBLIN]["mana_cost"])["total"], 3)
        for mana, want in (("BRC", True), ("BBB", True), ("RRC", True), ("UBC", False), ("BCC", False),
                           ("BR", False)):
            with self.subTest(pool=mana):
                self.assertEqual(castable([GOBLIN], mana) == [GOBLIN], want)


class LandTests(unittest.TestCase):
    def test_smoldering_marsh_counts_basic_lands(self):
        # "This land enters tapped unless you control two or more basic
        # lands." Swamp, then Island (12 each; the Marsh ranks 4 while it
        # would enter tapped): the Marsh on turn 3 enters untapped, three
        # mana. Watery Grave, then Blood Crypt (shock lands, Island Swamp and
        # Swamp Mountain, not basic): the Marsh enters tapped, two mana.
        basics = pinned_game(["Island", "Swamp", "Smoldering Marsh"] + [FILLER] * 4)
        shocks = pinned_game(["Watery Grave", "Blood Crypt", "Smoldering Marsh"] + [FILLER] * 4)
        self.assertEqual((turns(basics, 1, 2, 3), turns(shocks, 1, 2, 3)), ([1, 2, 3], [1, 2, 2]))

    def test_a_fetched_land_enters_by_its_own_rule(self):
        # Bloodstained Mire ("a Swamp or Mountain card") and Polluted Delta
        # ("an Island or Swamp card"): "put it onto the battlefield". The
        # fetch land is turn 1's land drop and the library holds one land it
        # can find. Smoldering Marsh with no basic land out: tapped. Turbulent
        # Wetlands and Turbulent Springs ("enters tapped unless your opponents
        # control eight or more lands"): tapped before the fourth land drop. A
        # tapped find makes no mana on turn 1 and counts as a tapped land
        # drop; the Island is turn 2's drop. Watery Grave: untapped (2 life
        # paid). Last case: Swamp, Mountain, Island on turns 1 to 3, then
        # Polluted Delta drawn on turn 4 finds Turbulent Springs as the
        # fourth land: untapped.
        cases = {
            ("Bloodstained Mire", "Smoldering Marsh"): ([0, 2], {1: 1, 2: 0}),
            ("Polluted Delta", "Turbulent Wetlands"): ([0, 2], {1: 1, 2: 0}),
            ("Bloodstained Mire", "Turbulent Springs"): ([0, 2], {1: 1, 2: 0}),
            ("Polluted Delta", "Watery Grave"): ([1, 2], {1: 0, 2: 0}),
        }
        got = {}
        for fetch, find in cases:
            stats = pinned_game([fetch, "Island"] + [FILLER] * 5, [find] + [FILLER] * 12)
            got[(fetch, find)] = (turns(stats, 1, 2), stats["tapped_land_turns"])
        fourth = pinned_game(["Swamp", "Mountain", "Island"] + [FILLER] * 4,
                             ["Turbulent Springs"] + [FILLER] * 8 + ["Polluted Delta"] + [FILLER] * 3)
        got["fourth land"] = turns(fourth, 1, 2, 3, 4)
        cases["fourth land"] = [1, 2, 3, 4]
        self.assertEqual(got, cases)

    def test_a_land_with_no_entry_stops_the_run_before_it_is_drawn(self):
        # A made-up land at the bottom of the library, under thirteen
        # fillers: the seven and ten draws never reach it. The run stops on
        # it all the same, naming the card and the module. (Every land of the
        # deck is played through the run by the mana-table guard,
        # tests/test_mana_simulation_tables.py.)
        probe = dict(METADATA, **{"Probe Land": {"type_line": "Land", "mana_cost": "", "cmc": 0.0,
                                                  "oracle_text": "{T}: Add {C}.", "colors": []}})
        with self.assertRaisesRegex(ValueError, "mana_simulation_gathering_shadow.*Probe Land"):
            pinned_game(["Swamp"] * 3 + [FILLER] * 4, ["Probe Land"] + [FILLER] * 13, metadata=probe)

    def test_colourless_lands_still_read(self):
        # The Grey Havens ("{T}: Add {C}."; its other colours come from
        # legendary creature cards in the graveyard, not tracked) and Rogue's
        # Passage ("{T}: Add {C}."): one, then two mana, none of a colour.
        stats = pinned_game(["The Grey Havens", "Rogue's Passage"] + [FILLER] * 5)
        self.assertEqual((turns(stats, 1, 2), colours(stats, 2)), ([1, 2], (0, 0, 0)))

    def test_a_fetch_land_is_played_before_any_other_land_by_name(self):
        # Each fetch land and Command Tower (untapped, any of the commander's
        # three colours) in the kept seven; the library's one land is a basic
        # the fetch can find (Bloodstained Mire: "a Swamp or Mountain card";
        # Polluted Delta: "an Island or Swamp card"). Turn 1 plays the fetch
        # all the same, which finds that basic: its colour alone, as (U, B,
        # R); turn 2 adds the Tower: 2 mana.
        cases = {"Bloodstained Mire": ("Swamp", (0, 1, 0)), "Polluted Delta": ("Island", (1, 0, 0))}
        for fetch, (find, turn_one) in cases.items():
            with self.subTest(fetch=fetch):
                stats = pinned_game([fetch, "Command Tower"] + [FILLER] * 5, [find] + [FILLER] * 12)
                self.assertEqual((colours(stats, 1), turns(stats, 2)), (turn_one, [2]))


if __name__ == "__main__":
    unittest.main()
