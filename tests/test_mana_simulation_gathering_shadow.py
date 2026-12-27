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


LORD = "Sauron, Lord of the Rings"   # {5}{U}{B}{R}: a filler no turn here can cast, never a castable spell


def drawn_game(seven, draws=()):
    """pinned_game with ``seven`` padded with the filler LORD as the opening
    hand and ``draws`` drawn on turns 1, 2, ... in that order, LORD after."""
    return pinned_game(list(seven) + [LORD] * (7 - len(seven)),
                       [LORD] * (14 - len(draws)) + list(reversed(draws)))


class SpendableManaTests(unittest.TestCase):
    """The turn's record is read at its points: after the land drop (a fetch
    land's find included), and after each rock the module pays for, from
    what is left of the turn's pool plus the rock's mana. Card texts:
    Sauron, the Dark Lord {3}{U}{B}{R}; Arcane Signet {2}, one mana of the
    commander's colours; Sol Ring {1}, "{T}: Add {C}{C}."; Talisman of
    Dominance {2}, "{T}: Add {U} or {B}."; Orcish Bowmasters {1}{B};
    Palantír of Orthanc {3} (an artifact with no mana ability, never cast by
    the module); Swamp {B}, Mountain {R}, Island {U} (the deck holds two
    Swamps, two Mountains, one Island). Equal land-drop ranks go by name,
    last name first: Swamp, Mountain, then Island. Generic takes {C}, then
    mana of one colour in the order W, U, B, R, G, then wider mana. This module
    casts no mana card but rocks, which the castable-spell check skips."""

    FIVE_LANDS = ["Swamp", "Swamp", "Mountain", "Mountain", "Island"]

    def test_lands_that_pay_for_a_signet_do_not_also_cast_sauron(self):
        # Turn 5: five lands, one short of Sauron; Arcane Signet drawn, paid
        # with the Island and a Swamp: a Swamp, two Mountains and the Signet's
        # one, 4.
        # Not castable on turn 5; the total is 5 (not 6). Turn 6 (no land
        # left): five lands and the Signet, 6 with {U}{B}{R}: castable.
        stats = drawn_game(self.FIVE_LANDS, draws=[LORD] * 4 + ["Arcane Signet"])
        self.assertEqual((turns(stats, 5, 6), stats["commander_castable_turn"]), ([5, 6], [6]))

    def test_sol_ring_cast_off_one_land_casts_sauron_that_turn(self):
        # Watery Grave ({U} or {B}), Swamp, two Mountains and the Island.
        # Turn 5: Sol Ring drawn, paid with the Island: the Grave, the Swamp,
        # two Mountains and {C}{C}, 6 with {U}{B}{R}: Sauron is castable on
        # turn 5. The total is 6 (not 7).
        stats = drawn_game(["Watery Grave", "Swamp", "Mountain", "Mountain", "Island"], draws=[LORD] * 4 + ["Sol Ring"])
        self.assertEqual((turns(stats, 5), stats["commander_castable_turn"]), ([6], [5]))

    def test_each_colour_is_taken_at_its_own_highest_point(self):
        # Turn 2: Swamp, Mountain, then Talisman of Dominance paid with both:
        # {B}{R} before it, {U} or {B} after it. The record: 2 mana, {U} 1
        # (after), {B} 1, {R} 1 (before).
        stats = drawn_game(["Swamp", "Mountain", "Talisman of Dominance"])
        self.assertEqual((turns(stats, 2), colours(stats, 2)), ([2], (1, 1, 1)))

    def test_lands_that_pay_for_sol_ring_do_not_also_cast_a_spell(self):
        # Turn 1: Swamp, Sol Ring, Orcish Bowmasters ({1}{B}). After the land
        # drop: {B}, one short; after Sol Ring, paid with the Swamp:
        # {C}{C}, no {B}. No point casts the Bowmasters.
        stats = drawn_game(["Swamp", "Sol Ring", "Orcish Bowmasters"])
        self.assertEqual((turns(stats, 1), stats["castable_spell_by_turn"][1]), ([2], 0))

    def test_a_spell_payable_only_after_sol_ring_counts(self):
        # Swamp and Mountain on turns 1 and 2; Sol Ring drawn on turn 2.
        # Turn 2: {B}{R} (2) cannot pay Palantír of Orthanc ({3}); the Swamp
        # pays Sol Ring: {R}{C}{C} (3) can. Turn 1: {B}, no.
        stats = drawn_game(["Swamp", "Mountain", "Palantír of Orthanc"], draws=[LORD, "Sol Ring"])
        self.assertEqual([stats["castable_spell_by_turn"][t] for t in (1, 2)], [0, 1])

    def test_generic_mana_takes_colourless_mana_before_a_land_that_stands_first(self):
        # Turn 1: the Swamp pays Sol Ring. Turn 2: Mountain, Arcane Signet
        # drawn; {B}{R}{C}{C}: its {2} takes {C}{C}, leaving {B}, {R} and the
        # Signet's {U}: Ringsight {1}{U}{B} castable. ({B} and {R}, which
        # stand first: {C}{C} and the Signet's one do not pay it.)
        stats = drawn_game(["Swamp", "Mountain", "Sol Ring", "Ringsight"], draws=[LORD, "Arcane Signet"])
        self.assertEqual((turns(stats, 1, 2), stats["castable_spell_by_turn"][2]), ([2, 4], 1))

    def test_generic_mana_takes_one_colour_in_the_order_wubrg(self):
        # Mountain, then Island; Sol Ring drawn on turn 2 takes the Island's
        # {U}: {R}{C}{C} pays Orcish Siegemaster {2}{R}, not Windfall {2}{U}.
        # (The Mountain, which stands first: the other way round.)
        got = {spell: drawn_game(["Mountain", "Island", spell], draws=[LORD, "Sol Ring"])["castable_spell_by_turn"][2]
               for spell in ("Orcish Siegemaster", "Windfall")}
        self.assertEqual(got, {"Orcish Siegemaster": 1, "Windfall": 0})


if __name__ == "__main__":
    unittest.main()
