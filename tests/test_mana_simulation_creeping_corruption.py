"""scripts/mana_simulation_creeping_corruption.py through its public functions.

Expected values are read off the card costs (data/card-metadata.json,
2026-11-30): Vraska, Betrayal's Sting costs {4}{B}{B/P} and Tezzeret's Gambit
{3}{U/P} ("{U/P} can be paid with either {U} or 2 life"). A Phyrexian symbol
is paid with 2 life, free in mana, and a two-colour hybrid symbol is one mana
that either of its colours pays (owner decision 2026-11-30).

The land, rock and creature tests read the card texts in
data/card-metadata.json (2026-12-21) and the module's own choices, which its
docstring states: which land it plays first (untapped first, then a fetch
land, then two points for each colour the land would make, ties by the later
name), which land a fetch finds (the most colours the board lacks first, then
the most colours, then untapped), and Turbulent Moor untapped from the third
land drop (kept, plan decision 3). Atraxa's colour identity is {W}{U}{B}{G}.
"""

import importlib
import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sim = importlib.import_module("scripts.mana_simulation_creeping_corruption")
ROOT = Path(__file__).resolve().parent.parent
METADATA = json.loads((ROOT / "data" / "card-metadata.json").read_text())
VRASKA, GAMBIT = "Vraska, Betrayal's Sting", "Tezzeret's Gambit"
# A sorcery of the deck ({1}{B}): never a land drop or a mana card here.
FILLER = "Night's Whisper"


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
    """(W, U, B, G): the mana of each colour on turn ``t``."""
    return tuple(stats[f"{c}_by_turn"][t][0] for c in "wubg")


def pool(mana):
    """One mana of each letter of ``mana`` (C colourless)."""
    return sim.ManaPool([frozenset({c}) for c in mana])


def castable(hand, mana):
    """The castable-spell check (can_cast_from_hand) on ``hand``."""
    state = SimpleNamespace(hand=list(hand), land_set=set(), metadata=METADATA)
    return sim.can_cast_from_hand(state, pool(mana))


class SymbolCostTests(unittest.TestCase):
    def test_a_phyrexian_symbol_is_paid_with_life(self):
        cases = ((VRASKA, "{4}{B}{B/P}", (("CCCCB", True), ("CCCCC", False), ("CCCB", False))),
                 (GAMBIT, "{3}{U/P}", (("CCC", True), ("CC", False))))
        for name, cost, pools in cases:
            self.assertEqual(METADATA[name]["mana_cost"], cost)
            for mana, want in pools:
                with self.subTest(card=name, pool=mana):
                    self.assertEqual(castable([name], mana) == [name], want)

    def test_a_hybrid_symbol_is_one_mana_of_either_colour(self):
        # No card of the deck holds one: {1}{W/U}, read by the rule.
        pips = sim.parse_mana_cost("{1}{W/U}")
        self.assertEqual(pips["total"], 2)
        for mana, want in (("CW", True), ("CU", True), ("BU", True), ("CB", False), ("CC", False), ("W", False)):
            with self.subTest(pool=mana):
                self.assertEqual(pool(mana).can_cast(pips), want)


class LandTests(unittest.TestCase):
    def test_path_of_ancestry_and_seaside_citadel_enter_tapped_with_their_colours(self):
        # Path of Ancestry: "This land enters tapped. {T}: Add one mana of any
        # color in your commander's color identity." Seaside Citadel: "This
        # land enters tapped. {T}: Add {G}, {W}, or {U}." Path ranks first (4
        # colours to 3). Turn 1: Path, tapped, no mana; turn 2: Citadel,
        # tapped, Path's one mana of W/U/B/G; turn 3: both.
        stats = pinned_game(["Path of Ancestry", "Seaside Citadel"] + [FILLER] * 5)
        self.assertEqual(
            (turns(stats, 1, 2, 3), colours(stats, 2), colours(stats, 3), stats["tapped_land_turns"]),
            ([0, 1, 2], (1, 1, 1, 1), (2, 2, 1, 2), {1: 1, 2: 1}))

    def test_reflecting_pool_makes_a_type_another_land_could_produce(self):
        # "{T}: Add one mana of any type that a land you control could
        # produce." Alone it makes nothing; a tapped land counts; colourless
        # is a type; The Seedcore could produce any colour ("{T}: Add one
        # mana of any color. Spend this mana only to cast Phyrexian creature
        # spells.": the Pool copies the type, not the restriction). With no
        # other land out it ranks as a land of no colour (10), under a basic
        # (12) and over Path of Ancestry (tapped, 8); with Inkmoth Nexus and
        # The Seedcore ({C}, 10) the later name goes first.
        cases = {
            # Swamp first; then the Pool copies {B}.
            "beside a Swamp": (["Reflecting Pool", "Swamp"], [1, 2], (0, 0, 2, 0)),
            # The Pool first (nothing); Path enters tapped and the Pool copies it.
            "beside a tapped Path of Ancestry": (["Reflecting Pool", "Path of Ancestry"], [0, 1], (1, 1, 1, 1)),
            # Inkmoth Nexus: "{T}: Add {C}."; the Pool copies {C}.
            "beside Inkmoth Nexus": (["Reflecting Pool", "Inkmoth Nexus"], [0, 2], (0, 0, 0, 0)),
            # The Seedcore first ({C}); then the Pool makes any of W/U/B/G.
            "beside The Seedcore": (["Reflecting Pool", "The Seedcore"], [1, 2], (1, 1, 1, 1)),
            # Sol Ring ({1}) cannot be paid by a Pool alone: no mana on turns 1 and 2.
            "alone, with Sol Ring": (["Reflecting Pool", "Sol Ring"], [0, 0], (0, 0, 0, 0)),
        }
        got = {}
        for label, (cards, _mana, _colours) in cases.items():
            stats = pinned_game(cards + [FILLER] * 5)
            got[label] = (cards, turns(stats, 1, 2), colours(stats, 2))
        self.assertEqual(got, cases)

    def test_a_fetch_ranks_its_finds_by_what_the_reflecting_pool_really_makes(self):
        # Turn 1 Godless Shrine ({W} or {B}), turn 2 Reflecting Pool (it
        # copies W/B), turn 3 Polluted Delta is drawn and played: the board
        # makes W and B, so Breeding Pool (Forest Island: U, G, two colours
        # the board lacks) goes before Indatha Triome (Plains Swamp Forest:
        # one, G). Breeding Pool enters untapped (pay 2 life). Turn 3: three
        # mana, the Pool now copying W/U/B/G.
        rest = ["Indatha Triome", "Breeding Pool"] + [FILLER] * 8 + ["Polluted Delta", FILLER, FILLER]
        stats = pinned_game(["Godless Shrine", "Reflecting Pool"] + [FILLER] * 5, rest)
        self.assertEqual((turns(stats, 1, 2, 3), colours(stats, 3)), ([1, 2, 3], (2, 2, 2, 2)))

    def test_a_fetched_land_enters_by_its_own_rule(self):
        # Each fetch land is the turn-1 land drop (it ranks over a Swamp), and
        # the library holds one land it can find. Indatha Triome and Zagoth
        # Triome: "This land enters tapped." Turbulent Moor: tapped while fewer
        # than two other lands are out (the module's third-land rule, kept).
        # Fabled Passage: "put it onto the battlefield tapped ... Then if you
        # control four or more lands, untap that land." A tapped find makes no
        # mana on turn 1 and counts as a tapped land drop; the Swamp is turn
        # 2's drop. Last case: Swamp, Island, then Marsh Flats drawn on turn
        # 3 finds Turbulent Moor with two other lands out: untapped.
        cases = {
            "Verdant Catacombs": ("Indatha Triome", [0, 2], {1: 1, 2: 0}),
            "Polluted Delta": ("Zagoth Triome", [0, 2], {1: 1, 2: 0}),
            "Marsh Flats": ("Turbulent Moor", [0, 2], {1: 1, 2: 0}),
            "Fabled Passage": ("Island", [0, 2], {1: 1, 2: 0}),
        }
        got = {}
        for fetch, (find, _mana, _tapped) in cases.items():
            stats = pinned_game([fetch, "Swamp"] + [FILLER] * 5, [find] + [FILLER] * 12)
            got[fetch] = (find, turns(stats, 1, 2), stats["tapped_land_turns"])
        third = pinned_game(["Swamp", "Island"] + [FILLER] * 5,
                            ["Turbulent Moor"] + [FILLER] * 9 + ["Marsh Flats", FILLER, FILLER])
        got["third land"] = turns(third, 1, 2, 3)
        cases["third land"] = [1, 2, 3]
        self.assertEqual(got, cases)

    def test_a_land_with_no_entry_stops_the_run_before_it_is_drawn(self):
        # A made-up land at the bottom of the library, under thirteen
        # fillers: the seven and ten draws never reach it. The run stops on
        # it all the same, naming the card and the module. (Every land of the
        # deck is played through the run by the mana-table guard,
        # tests/test_mana_simulation_tables.py.)
        probe = dict(METADATA, **{"Probe Land": {"type_line": "Land", "mana_cost": "", "cmc": 0.0,
                                                  "oracle_text": "{T}: Add {C}.", "colors": []}})
        with self.assertRaisesRegex(ValueError, "mana_simulation_creeping_corruption.*Probe Land"):
            pinned_game(["Swamp"] * 3 + [FILLER] * 4, ["Probe Land"] + [FILLER] * 13, metadata=probe)

    def test_colourless_lands_still_read(self):
        # Karn's Bastion, Inkmoth Nexus and The Seedcore: "{T}: Add {C}." (The
        # Seedcore's any colour is for Phyrexian creature spells only:
        # restricted mana, not read). Turns 1 to 3: one, two, three mana, none
        # of a colour.
        stats = pinned_game(["Karn's Bastion", "Inkmoth Nexus", "The Seedcore"] + [FILLER] * 4)
        self.assertEqual((turns(stats, 1, 2, 3), colours(stats, 3)), ([1, 2, 3], (0, 0, 0, 0)))

    def test_a_fetch_land_is_played_before_a_basic_by_name(self):
        # Each fetch land and a Swamp in the kept seven; the library's one
        # land is a basic the fetch can find ("Search your library for an
        # Island or Swamp card" and so on; Fabled Passage "a basic land
        # card ... onto the battlefield tapped", with fewer than four lands
        # out). Turn 1 plays the fetch, which finds that basic; turn 2 the
        # Swamp. Turn 1's (W, U, B, G), and the mana of turns 1 and 2.
        cases = {"Polluted Delta": ("Island", (0, 1, 0, 0), [1, 2]),
                 "Flooded Strand": ("Plains", (1, 0, 0, 0), [1, 2]),
                 "Verdant Catacombs": ("Forest", (0, 0, 0, 1), [1, 2]),
                 "Windswept Heath": ("Forest", (0, 0, 0, 1), [1, 2]),
                 "Marsh Flats": ("Plains", (1, 0, 0, 0), [1, 2]),
                 "Fabled Passage": ("Island", (0, 0, 0, 0), [0, 2])}
        for fetch, (find, turn_one, mana) in cases.items():
            with self.subTest(fetch=fetch):
                stats = pinned_game([fetch, "Swamp"] + [FILLER] * 5, [find] + [FILLER] * 12)
                self.assertEqual((colours(stats, 1), turns(stats, 1, 2)), (turn_one, mana))

    def test_a_fetch_land_is_played_before_an_untapped_dual(self):
        # Flooded Strand and Watery Grave (Land — Island Swamp; "As this land
        # enters, you may pay 2 life. If you don't, it enters tapped.") in
        # the kept seven; the library's one land is an Island, the Strand's
        # only find ("a Plains or Island card"). The fetch ranks first: turn
        # 1 is the Island alone, blue only; turn 2 adds the Grave. Turn 1's
        # (W, U, B, G), and the mana of turns 1 and 2.
        stats = pinned_game(["Flooded Strand", "Watery Grave"] + [FILLER] * 5, ["Island"] + [FILLER] * 12)
        self.assertEqual((colours(stats, 1), turns(stats, 1, 2)), ((0, 1, 0, 0), [1, 2]))


class RockAndCreatureTests(unittest.TestCase):
    def test_glistening_sphere_makes_no_mana_the_turn_it_is_cast(self):
        # "This artifact enters tapped." ... "{T}: Add one mana of any color."
        # Swamp, Island, Forest on turns 1 to 3; the three pay its {3} on turn
        # 3: three lands that turn, four mana from turn 4.
        stats = pinned_game(["Swamp", "Island", "Forest", "Glistening Sphere"] + [FILLER] * 3)
        self.assertEqual(turns(stats, 1, 2, 3, 4), [1, 2, 3, 4])

    def test_bloom_tender_makes_the_colours_of_the_creatures_out(self):
        # "Vivid — {T}: For each color among permanents you control, add one
        # mana of that color." Lands and the rocks here are colourless; Bloom
        # Tender and Elves of Deep Shadow are green (Elves of Deep Shadow makes
        # {B}, but its colour is green): Tender adds {G} only.
        # Swamp, then Forest: with Tender alone, Swamp and Forest pay its
        # {1}{G} on turn 2; turn 3 has Swamp, Forest and Tender's {G}. With
        # Elves of Deep Shadow too, the Elves take turn 2's {G} and Tender is
        # cast on turn 3; turn 4 has Swamp, Forest, the Elves' {B} and
        # Tender's {G}.
        alone = pinned_game(["Forest", "Swamp", "Bloom Tender"] + [FILLER] * 4)
        elves = pinned_game(["Forest", "Swamp", "Bloom Tender", "Elves of Deep Shadow"] + [FILLER] * 3)
        self.assertEqual(
            (turns(alone, 3), colours(alone, 3), turns(elves, 3, 4), colours(elves, 4)),
            ([3], (0, 0, 1, 2), [3, 4], (0, 0, 2, 2)))


if __name__ == "__main__":
    unittest.main()
