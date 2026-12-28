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


URBORG = "Urborg, Tomb of Yawgmoth"


class UrborgTests(unittest.TestCase):
    """"Each land is a Swamp in addition to its other land types.": while
    Urborg is on the battlefield each land there, itself included, can tap for
    {B} beside what it makes, and a card that asks for a Swamp sees one. Cards
    in the hand or the library keep their printed types. Land-drop ranks
    (module docstring above): 10 untapped, plus 2 for each of {U}, {B}, {R}
    the land would make on that board; ties by the later name (Urborg, Swamp,
    Mountain, Island). Colours read (U, B, R)."""

    def test_lands_that_make_no_black_pay_black_costs_beside_urborg(self):
        # Claim the Precious costs {1}{B}{B}. Urborg, Mountain, Island (one a
        # turn): turn 3 pays {B}{B} with two of the three lands and {1} with
        # the third. Without Urborg's sentence there is one {B}: never.
        self.assertEqual(METADATA["Claim the Precious"]["mana_cost"], "{1}{B}{B}")
        stats = drawn_game([URBORG, "Mountain", "Island", "Claim the Precious"])
        self.assertEqual([stats["castable_spell_by_turn"][t] for t in (1, 2, 3)], [0, 0, 1])

    def test_a_land_that_makes_only_colourless_makes_black_beside_urborg(self):
        # Rogue's Passage and The Grey Havens: "{T}: Add {C}." Urborg (12)
        # on turn 1, the other land on turn 2: two mana, each can be {B}.
        for land in ("Rogue's Passage", "The Grey Havens"):
            with self.subTest(land=land):
                stats = drawn_game([URBORG, land])
                self.assertEqual((turns(stats, 1, 2), colours(stats, 1), colours(stats, 2)),
                                 ([1, 2], (0, 1, 0), (0, 2, 0)))

    def test_a_colourless_land_beside_urborg_pays_generic_before_a_dual(self):
        # Beside Urborg, Rogue's Passage makes one colour, {B}: generic mana
        # takes it before mana of two colours. Urborg, a second land and the
        # Passage on turns 1 to 3; the rock is drawn on turn 3, and its {2}
        # takes Urborg's and the Passage's {B}, which leaves the second land
        # and the rock.
        # Mountain ({B} or {R}), Talisman of Creativity ({U} or {R}): {R}{R}
        # pays Moria Marauder. Watery Grave ({U} or {B}), Arcane Signet (any
        # of the three): {U}{U} pays Counterspell. Before the rock there is
        # one {R}, or one {U}: castable on turn 3 only, after the rock.
        self.assertEqual([METADATA[c]["mana_cost"] for c in ("Moria Marauder", "Counterspell")], ["{R}{R}", "{U}{U}"])
        for second, rock, spell in (("Mountain", "Talisman of Creativity", "Moria Marauder"),
                                    ("Watery Grave", "Arcane Signet", "Counterspell")):
            with self.subTest(spell=spell):
                stats = drawn_game([URBORG, "Rogue's Passage", spell], draws=[LORD, second, rock])
                self.assertEqual([stats["castable_spell_by_turn"][t] for t in (1, 2, 3)], [0, 0, 1])

    def test_each_land_that_asks_for_a_swamp_sees_urborg(self):
        # Urborg on turn 1 is the only land out when the other land enters on
        # turn 2; no land here has the printed type Swamp.
        # Drowned Catacomb ("enters tapped unless you control an Island or a
        # Swamp") and Dragonskull Summit ("a Swamp or a Mountain"): untapped.
        # Gloomlake Verge ("{T}: Add {B}. Activate only if you control an
        # Island or a Swamp"): {U} or {B}.
        # As (mana on turn 2, its colours, turn 2's tapped land drops).
        cases = {
            "Drowned Catacomb": (2, (1, 2, 0), 0),
            "Dragonskull Summit": (2, (0, 2, 1), 0),
            "Gloomlake Verge": (2, (1, 2, 0), 0),
        }
        for land, want in cases.items():
            with self.subTest(land=land):
                stats = drawn_game([URBORG], draws=[LORD, land])
                self.assertEqual((stats["mana_by_turn"][2][0], colours(stats, 2), stats["tapped_land_turns"][2]),
                                 want)

    def test_urborg_gives_no_other_land_type_and_makes_no_land_basic(self):
        # Sulfur Falls ("enters tapped unless you control an Island or a
        # Mountain") beside Urborg alone: tapped on turn 2; on turn 3 it makes
        # {U}, {R} or, a Swamp, {B}: (1, 2, 1).
        falls = drawn_game([URBORG], draws=[LORD, "Sulfur Falls"])
        self.assertEqual((turns(falls, 2, 3), falls["tapped_land_turns"][2], colours(falls, 3)),
                         ([1, 2], 1, (1, 2, 1)))
        # Smoldering Marsh ("enters tapped unless you control two or more
        # basic lands") after Urborg and Otawara, Soaring City: both are
        # Swamps, neither is basic: tapped on turn 3. Turn 4: Urborg {B},
        # Otawara {U} or {B}, the Marsh {B} or {R}: (1, 3, 1).
        marsh = drawn_game([URBORG], draws=[LORD, "Otawara, Soaring City", "Smoldering Marsh"])
        self.assertEqual((turns(marsh, 3, 4), colours(marsh, 4)), ([2, 3], (1, 3, 1)))

    def test_no_land_is_a_swamp_before_urborg_is_out(self):
        # Training Center ({U} or {R}: 14) is played on turn 1 before Urborg
        # (12), which stays in the hand: no {B}. Turn 2: Urborg enters, and
        # the Center, already out, is a Swamp that same turn: (1, 2, 1).
        stats = drawn_game([URBORG, "Training Center"])
        self.assertEqual((colours(stats, 1), turns(stats, 1, 2), colours(stats, 2)), ((1, 0, 1), [1, 2], (1, 2, 1)))

    def test_urborg_makes_no_library_card_a_swamp(self):
        # Polluted Delta searches for "an Island or Swamp card". Urborg in the
        # library has no land type: the Delta finds nothing on turn 1, no
        # mana. With Urborg out on turn 1, the Delta drawn on turn 2 does not
        # find a Mountain either: one mana, Urborg's (the module cracks the
        # Delta all the same; kept as a Swamp it would make {B}, a floor). With
        # Mountain and Island there it finds the Island, a Swamp once on the
        # battlefield: (1, 2, 0).
        def deltas_game(hand, bottom):
            # The Delta is turn 2's draw, or in the hand; ``bottom`` the library's bottom.
            draws = [LORD, "Polluted Delta"] if hand == [URBORG] else []
            return pinned_game(hand + [LORD] * (7 - len(hand)),
                               bottom + [LORD] * (14 - len(draws)) + list(reversed(draws)))
        self.assertEqual(turns(deltas_game(["Polluted Delta"], [URBORG]), 1), [0])
        self.assertEqual(turns(deltas_game([URBORG], ["Mountain"]), 1, 2), [1, 1])
        found = deltas_game([URBORG], ["Mountain", "Island"])
        self.assertEqual((turns(found, 2), colours(found, 2)), ([2], (1, 2, 0)))

    def test_the_land_drop_and_a_fetch_count_the_black_urborg_gives(self):
        # Turn 2 beside Urborg: the Island would make {U} or {B} (14), the
        # Swamp {B} (12): the Island is played, (1, 2, 0).
        drop = drawn_game([URBORG, "Swamp", "Island"])
        self.assertEqual(colours(drop, 2), (1, 2, 0))
        # Training Center and Steam Vents (14 each, the later name first),
        # then Urborg: turn 3 has (2, 3, 2). Polluted Delta on turn 4, three
        # lands out: the basic of the scarcest colour, blue on the tie with
        # red: the Island, not the Swamp: 4 mana, (3, 4, 2).
        fetch = pinned_game([URBORG, "Training Center", "Steam Vents"] + [LORD] * 4,
                            ["Swamp", "Island"] + [LORD] * 10 + ["Polluted Delta"] + [LORD] * 3)
        self.assertEqual((colours(fetch, 3), turns(fetch, 4), colours(fetch, 4)), ((2, 3, 2), [4], (3, 4, 2)))

    def test_the_colours_of_each_turn_with_urborg_out(self):
        # Turn 1 Urborg: {B}. Turn 2 Mountain (14, like the Island; the later
        # name). Turn 3 Island. Turn 4 Rogue's Passage. Every land makes {B}
        # too. Turn 5 (no land): Talisman of Creativity ({2}; "{T}: Add {U} or
        # {R}"), not a land, so no {B}: before it 4 mana, (1, 4, 1); its {2}
        # takes the two lands that make one colour, Urborg and the Passage
        # ({B} each); left are the Mountain's {B} or {R}, the Island's {U} or
        # {B} and the Talisman's {U} or {R}: 3 mana, (2, 2, 2). The turn, each
        # at its highest: 4 mana, (2, 4, 2). Turn 6: 5 mana, (2, 4, 2).
        stats = drawn_game([URBORG, "Mountain", "Island", "Rogue's Passage"],
                           draws=[LORD] * 4 + ["Talisman of Creativity"])
        self.assertEqual(turns(stats, 1, 2, 3, 4, 5, 6), [1, 2, 3, 4, 4, 5])
        self.assertEqual([colours(stats, t) for t in range(1, 7)],
                         [(0, 1, 0), (0, 2, 1), (1, 3, 1), (1, 4, 1), (2, 4, 2), (2, 4, 2)])


if __name__ == "__main__":
    unittest.main()
