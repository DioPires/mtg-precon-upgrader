"""scripts/mana_simulation_gathering_shadow.py through its public functions.

Expected values are read off the card costs (data/card-metadata.json,
2026-11-30): The Great Goblin costs {1}{B/R}{B/R}, and a two-colour hybrid
symbol is one mana that either of its colours pays (owner decision
2026-11-30).

The land tests read the card texts in data/card-metadata.json (2026-12-21)
and the simulation's own choices: which land it plays first (a fetch land
always, else untapped first, then two points for each colour the land would
make, ties by the later name), which land a fetch finds (with two lands or
fewer out a shock land for the scarcest colour, else a basic of the scarcest
colour, else the first it can find), and Turbulent Springs and Turbulent
Wetlands untapped from the fourth land drop (DEC-688 / DEC-946).
"""

import importlib
import json
import unittest
from pathlib import Path
from unittest.mock import patch

sim = importlib.import_module("scripts.mana_simulation_gathering_shadow")
ROOT = Path(__file__).resolve().parent.parent
METADATA = json.loads((ROOT / "data" / "card-metadata.json").read_text())
DECK = json.loads((ROOT / "data" / "commanders" / "gathering-shadow" / "deck.json").read_text())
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


LORD = "Sauron, Lord of the Rings"   # {5}{U}{B}{R}: a filler no turn here can cast, never a castable spell


def drawn_game(seven, draws=(), bottom=()):
    """pinned_game with ``seven`` padded with the filler LORD as the opening
    hand and ``draws`` drawn on turns 1, 2, ... in that order, LORD after;
    ``bottom``, from the bottom up, lies under them, where a search finds it
    and no draw reaches it."""
    return pinned_game(list(seven) + [LORD] * (7 - len(seven)),
                       list(bottom) + [LORD] * (14 - len(draws)) + list(reversed(draws)))


def castable(stats, last):
    """Whether a spell in the hand is payable on each of turns 1 to ``last``."""
    return [stats["castable_spell_by_turn"][t] for t in range(1, last + 1)]


class HybridCostTests(unittest.TestCase):
    def test_a_hybrid_symbol_is_one_mana_of_either_colour(self):
        # A land a turn: Swamp {B}, Mountain {R}, Otawara, Soaring City {U},
        # The Grey Havens and Rogue's Passage {C}. Three lands pay {1} and two
        # of {B} or {R}, or do not, from turn 3 on.
        self.assertEqual(METADATA[GOBLIN]["mana_cost"], "{1}{B/R}{B/R}")
        self.assertEqual(sim.parse_mana_cost(METADATA[GOBLIN]["mana_cost"])["total"], 3)
        land = {"B": ["Swamp"] * 3, "R": ["Mountain"] * 2, "U": ["Otawara, Soaring City"],
                "C": ["The Grey Havens", "Rogue's Passage"]}
        for mana, want in (("BRC", 1), ("BBB", 1), ("RRC", 1), ("UBC", 0), ("BCC", 0), ("BR", 0)):
            with self.subTest(lands=mana):
                lands = [land[colour][mana[:place].count(colour)] for place, colour in enumerate(mana)]
                self.assertEqual(castable(drawn_game([*lands, GOBLIN]), 4), [0, 0, want, want])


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


class LandEntryTests(unittest.TestCase):
    def test_how_many_lands_each_entry_rule_asks_for(self):
        # Each land drawn and played on turn n, after n - 1 others, and the
        # mana of that turn: n untapped, n - 1 tapped. The others are of no
        # type: Rogue's Passage, The Grey Havens, Otawara, Soaring City; for
        # Smoldering Marsh ("unless you control two or more basic lands")
        # basics. "Eight or more lands" of the opponents: three others.
        plain, basics = ["Rogue's Passage", "The Grey Havens", "Otawara, Soaring City"], ["Island", "Mountain", "Swamp"]
        cases = {
            "Turbulent Wetlands": (plain, [0, 1, 2, 4]), "Turbulent Springs": (plain, [0, 1, 2, 4]),
            "Stormcarved Coast": (plain, [0, 1, 3, 4]),        # "two or more other lands"
            "Darkslick Shores": (plain, [1, 2, 3, 3]), "Blackcleave Cliffs": (plain, [1, 2, 3, 3]),   # "two or fewer"
            "Smoldering Marsh": (basics, [0, 1, 3, 4]),
            # An Island or a Swamp, a Swamp or a Mountain, an Island or a
            # Mountain: none of them.
            "Drowned Catacomb": (plain, [0, 1, 2, 3]), "Dragonskull Summit": (plain, [0, 1, 2, 3]),
            "Sulfur Falls": (plain, [0, 1, 2, 3]),
            # Always tapped, and always untapped (3 life; three opponents).
            **dict.fromkeys(("Barad-dûr", "Bojuka Bog", "Minas Morgul, Dark Fortress"), (basics, [0, 1, 2, 3])),
            **dict.fromkeys(("The Black Gate", "Morphic Pool", "Luxury Suite", "Training Center"),
                            (plain, [1, 2, 3, 4]))}
        for land, (others, want) in cases.items():
            with self.subTest(land=land):
                self.assertEqual([turns(drawn_game(others[:n - 1], [LORD] * (n - 1) + [land]), n)[0]
                                  for n in (1, 2, 3, 4)], want)

    def test_a_check_land_enters_untapped_beside_either_type(self):
        # Turn 2, after a basic or a nonbasic land of one of the types asked
        # for: 2 mana; after the basic of neither: 1.
        cases = {"Drowned Catacomb": (("Island", "Swamp", "Steam Vents", "Blood Crypt"), "Mountain"),
                 "Dragonskull Summit": (("Swamp", "Mountain", "Watery Grave", "Steam Vents"), "Island"),
                 "Sulfur Falls": (("Island", "Mountain", "Watery Grave", "Blood Crypt"), "Swamp")}
        for land, (either, neither) in cases.items():
            for first in (*either, neither):
                with self.subTest(land=land, beside=first):
                    self.assertEqual(turns(drawn_game([first], [LORD, land]), 2), [2 if first in either else 1])


class GloomlakeVergeTests(unittest.TestCase):
    """"{T}: Add {U}. {T}: Add {B}. Activate only if you control an Island or
    a Swamp." One mana, {U} or, beside a land of either type, {U} or {B}.
    Beside Urborg: UrborgTests."""

    def test_its_black_needs_an_island_or_a_swamp(self):
        # Turn 2, the Verge and one other land, each played on its turn (12
        # each beside no land; the later name first, so the other land). As
        # (mana, U, B, R). Otawara, Soaring City makes {U} and has no type;
        # a Mountain is neither.
        cases = {"Otawara, Soaring City": (2, 2, 0, 0), "Mountain": (2, 1, 0, 1), "Island": (2, 2, 1, 0),
                 "Swamp": (2, 1, 2, 0)}
        for other, want in cases.items():
            with self.subTest(beside=other):
                stats = drawn_game(["Gloomlake Verge", other])
                self.assertEqual((*turns(stats, 2), *colours(stats, 2)), want)

    def test_it_is_read_on_each_turns_board(self):
        # Alone on turn 1: {U}. The Swamp drawn and played on turn 2 opens
        # the {B} of the Verge already out.
        stats = drawn_game(["Gloomlake Verge"], draws=[LORD, "Swamp"])
        self.assertEqual((colours(stats, 1), turns(stats, 2), colours(stats, 2)), ((1, 0, 0), [2], (1, 2, 0)))

    def test_a_tapped_land_of_the_type_is_enough(self):
        # Turbulent Wetlands (Island Swamp) ranks 4 while it would enter
        # tapped: the Verge first, then the Wetlands, tapped, turn 2: one
        # mana, the Verge's, {U} or {B}.
        stats = drawn_game(["Gloomlake Verge", "Turbulent Wetlands"])
        self.assertEqual((turns(stats, 1, 2), colours(stats, 1), colours(stats, 2), stats["tapped_land_turns"]),
                         ([1, 1], (1, 0, 0), (1, 1, 0), {1: 0, 2: 1}))

    def test_its_mana_pays_one_symbol_of_either_colour(self):
        # Feed the Swarm {1}{B} and Counterspell {U}{U}, the Verge the only
        # source of {B} or the second of {U}. Beside an Island it pays either,
        # beside Otawara, Soaring City the second alone; Claim the Precious
        # {1}{B}{B} takes a second source of {B}.
        for other, third, spell, want in (("Island", LORD, "Feed the Swarm", [0, 1, 1]),
                                          ("Otawara, Soaring City", LORD, "Feed the Swarm", [0, 0, 0]),
                                          ("Island", LORD, "Counterspell", [0, 1, 1]),
                                          ("Island", "Otawara, Soaring City", "Claim the Precious", [0, 0, 0]),
                                          ("Island", "Takenuma, Abandoned Mire", "Claim the Precious", [0, 0, 1])):
            with self.subTest(beside=(other, third), spell=spell):
                self.assertEqual(castable(drawn_game(["Gloomlake Verge", other, spell], draws=[LORD, LORD, third]), 3),
                                 want)

    def test_its_place_in_the_land_drop_is_that_of_what_it_makes_now(self):
        # Turn 2, the Verge or Takenuma, Abandoned Mire ({B}: 12). Beside
        # Blood Crypt (Swamp Mountain) the Verge would make two colours (14):
        # it is played, (1, 2, 1). Beside Training Center ({U} or {R}, no
        # type) one (12): Takenuma, the later name, (1, 1, 1).
        for first, want in (("Blood Crypt", (1, 2, 1)), ("Training Center", (1, 1, 1))):
            with self.subTest(beside=first):
                self.assertEqual(colours(drawn_game([first, "Gloomlake Verge", "Takenuma, Abandoned Mire"]), 2), want)


class FetchChoiceTests(unittest.TestCase):
    """Which land Bloodstained Mire ("a Swamp or Mountain card") and Polluted
    Delta ("an Island or Swamp card") find: one for the colour of {U}, {B} and
    {R} that the lands and rocks out make least mana of, the first of the
    three among equals. With two lands or fewer out, a shock land that makes
    it: Watery Grave ({U} or {B}), then Steam Vents ({U} or {R}), then Blood
    Crypt ({B} or {R}). Else the basic of that colour. Else the first card it
    can find from the library's bottom. The fetch land is the land drop of the
    turn it is drawn. ``bottom`` is the library from the bottom up; the figures
    are the mana and (U, B, R) of the turn of the fetch."""

    def fetched(self, hand, draws, bottom):
        stats = drawn_game(hand, draws, bottom)
        turn = len(draws) or 1
        return (*turns(stats, turn), colours(stats, turn))

    def test_early_a_shock_land_for_the_scarcest_colour(self):
        none, first, second = ["Rogue's Passage"], [LORD, "Polluted Delta"], ["Blood Crypt", "Steam Vents"]
        cases = {
            # No land out, no colour: blue. The Grave, the last in the library.
            "no land": (["Bloodstained Mire", *none], [], [*second, "Watery Grave"], (1, (1, 1, 0))),
            # An Island out: black (red has none either). The Grave again.
            "black": (["Island", *none], first, [*second, "Watery Grave"], (2, (2, 1, 0))),
            # The Grave out: red. The Vents, not the Crypt.
            "red": (["Watery Grave", *none], first, second, (2, (2, 1, 1))),
            # Swamp and Mountain out, two lands: blue. The Grave, not the
            # Island.
            "two lands": (["Swamp", "Mountain"], [LORD, LORD, "Polluted Delta"], ["Island", "Watery Grave"],
                          (3, (1, 2, 1))),
        }
        for label, (hand, draws, bottom, want) in cases.items():
            with self.subTest(label):
                self.assertEqual(self.fetched(hand, draws, bottom), want)

    def test_early_with_the_first_shock_land_gone_the_other_of_the_colour(self):
        first, gone = ["Rogue's Passage"], [LORD, "Polluted Delta"]
        cases = {
            # Blue, no Grave: the Vents, not the Crypt or the Swamp below.
            "blue": (["Polluted Delta", *first], [], ["Swamp", "Blood Crypt", "Steam Vents"], (1, (1, 0, 1))),
            # Black, no Grave: the Crypt, not the Vents.
            "black": (["Island", *first], gone, ["Swamp", "Steam Vents", "Blood Crypt"], (2, (1, 1, 1))),
            # Red, no Vents: the Crypt, not the Swamp.
            "red": (["Watery Grave", *first], gone, ["Swamp", "Blood Crypt"], (2, (1, 2, 1))),
        }
        for label, (hand, draws, bottom, want) in cases.items():
            with self.subTest(label):
                self.assertEqual(self.fetched(hand, draws, bottom), want)

    def test_early_with_both_shock_lands_of_the_colour_gone_its_basic(self):
        # Blue: the Island, not the Crypt nor Turbulent Springs, which makes
        # {U} and is no shock land. Black: the Swamp, not the Vents nor
        # Smoldering Marsh. Red, with the Mire: the Mountain, not the Grave
        # nor the Marsh.
        cases = {
            "blue": (["Polluted Delta", "Rogue's Passage"], [], ["Swamp", "Blood Crypt", "Turbulent Springs", "Island"],
                     (1, (1, 0, 0))),
            "black": (["Island", "Rogue's Passage"], [LORD, "Polluted Delta"],
                      ["Steam Vents", "Smoldering Marsh", "Swamp"], (2, (1, 1, 0))),
            "red": (["Underground River", "Rogue's Passage"], [LORD, "Bloodstained Mire"],
                    ["Watery Grave", "Swamp", "Smoldering Marsh", "Mountain"], (2, (1, 1, 1))),
        }
        for label, (hand, draws, bottom, want) in cases.items():
            with self.subTest(label):
                self.assertEqual(self.fetched(hand, draws, bottom), want)

    def test_with_three_lands_out_the_basic_of_the_scarcest_colour(self):
        # Two Swamps and a Mountain, no {U}: the Island, not the Grave.
        self.assertEqual(self.fetched(["Swamp", "Swamp", "Mountain"], [LORD] * 3 + ["Polluted Delta"],
                                      ["Watery Grave", "Island"]), (4, (1, 2, 1)))

    def test_among_equal_colours_blue_then_black_then_red(self):
        # Turn 4, one land of each colour out: blue, the Island and not the
        # Swamp. Turn 5, a second of {U}: black, the Swamp and not the
        # Mountain.
        three = ["Otawara, Soaring City", "Takenuma, Abandoned Mire", "Mountain"]
        self.assertEqual(self.fetched(three, [LORD] * 3 + ["Polluted Delta"], ["Swamp", "Island"]), (4, (2, 1, 1)))
        self.assertEqual(self.fetched([*three, "Island"], [LORD] * 4 + ["Bloodstained Mire"], ["Mountain", "Swamp"]),
                         (5, (2, 2, 1)))

    def test_the_mana_of_a_rock_counts(self):
        # Swamp, Mountain, Island and Talisman of Dominance ({U} or {B}), cast
        # on turn 2: {U} 2, {B} 2, {R} 1 on turn 4: the Mire finds the
        # Mountain. (The lands alone: equal, blue, and the Mire, which finds
        # no Island, the Swamp nearest the bottom: (2, 3, 1).)
        self.assertEqual(self.fetched(["Swamp", "Mountain", "Island", "Talisman of Dominance"],
                                      [LORD] * 3 + ["Bloodstained Mire"], ["Swamp", "Mountain"]), (5, (2, 2, 2)))
        # Early: Mountain and Island and Talisman of Indulgence ({B} or {R}):
        # {U} 1, {B} 1, {R} 2 on turn 3: blue, the Vents. (The lands alone:
        # black, the Crypt: (1, 2, 3).)
        self.assertEqual(self.fetched(["Mountain", "Island", "Talisman of Indulgence"],
                                      [LORD] * 2 + ["Polluted Delta"], ["Blood Crypt", "Steam Vents"]),
                         (4, (2, 1, 3)))
        # Colourless mana is of none of the three: with Sol Ring out, an
        # Island and turn 2's Delta: black, the Grave.
        self.assertEqual(self.fetched(["Island", "Sol Ring"], [LORD, "Polluted Delta"],
                                      ["Steam Vents", "Watery Grave"]), (4, (2, 1, 0)))

    def test_with_no_basic_of_the_colour_the_first_from_the_bottom(self):
        # Two Swamps and a Mountain: blue, and the Mire finds no Island card
        # that is basic. Turbulent Springs (Island Mountain, untapped as the
        # fourth land) or the Swamp, whichever lies lower.
        for bottom, want in ((["Turbulent Springs", "Swamp"], (4, (1, 2, 2))),
                             (["Swamp", "Turbulent Springs"], (4, (0, 3, 1)))):
            with self.subTest(bottom=bottom):
                self.assertEqual(self.fetched(["Swamp", "Swamp", "Mountain"], [LORD] * 3 + ["Bloodstained Mire"],
                                              bottom), want)
        # Turn 1, blue: the Mire finds no Island card, and takes the Mountain
        # above the Island, below the Swamp.
        self.assertEqual(self.fetched(["Bloodstained Mire", "Rogue's Passage"], [], ["Island", "Mountain", "Swamp"]),
                         (1, (0, 0, 1)))

    def test_a_land_found_has_left_the_library(self):
        # One card to find: turn 1's Mire takes the Swamp, turn 2's Delta
        # finds nothing: 1 mana on both turns.
        stats = drawn_game(["Bloodstained Mire", "Relic of Sauron"], [LORD, "Polluted Delta"], ["Swamp"])
        self.assertEqual((turns(stats, 1, 2), colours(stats, 2)), ([1, 1], (0, 1, 0)))


class CommanderTests(unittest.TestCase):
    """Sauron, the Dark Lord {3}{U}{B}{R}, payable or not; never cast."""

    def test_six_lands_pay_only_with_each_of_the_three_colours(self):
        # A land a turn, 6 mana on turn 6. Three of one mana each: Otawara
        # {U}, Takenuma {B}, Mountain {R}; or one of the three colours missing.
        blue, black = "Otawara, Soaring City", "Takenuma, Abandoned Mire"
        for lands, want in (((blue, black, "Mountain", "Mountain"), [6]),
                            (("Swamp", black, "Mountain", "Mountain"), []),
                            ((blue, "Island", "Mountain", "Mountain"), []), ((blue, black, "Swamp", "Island"), [])):
            with self.subTest(lands=lands):
                stats = drawn_game([*lands, "Rogue's Passage", "The Grey Havens"])
                self.assertEqual((turns(stats, 5, 6, 7), stats["commander_castable_turn"]), ([5, 6, 6], want))

    def test_one_land_of_two_colours_pays_one_of_them(self):
        # Watery Grave pays Sol Ring on turn 1. Two Mountains, Rogue's
        # Passage and a fifth land: 7 mana on turn 5. The Grave is the one
        # source of {U} and of {B} beside The Grey Havens: never. Beside
        # Takenuma, Abandoned Mire (played on turn 2), turn 4 pays: {U}, {B},
        # {R}, and {C}{C} and {R} for the {3}.
        for fifth, want in (("The Grey Havens", []), ("Takenuma, Abandoned Mire", [4])):
            with self.subTest(fifth=fifth):
                stats = drawn_game(["Watery Grave", "Mountain", "Mountain", "Rogue's Passage", fifth, "Sol Ring"])
                self.assertEqual((turns(stats, 4, 5), stats["commander_castable_turn"]), ([6, 7], want))


class CascadeBluffsTests(unittest.TestCase):
    """"{T}: Add {C}. {U/R}, {T}: Add {U}{U}, {U}{R}, or {R}{R}." Kept reading
    (owner, 2026-12-27): one mana, {U} or {R}, with nothing paid in."""

    def test_it_makes_blue_or_red_alone(self):
        # Turn 1, no other land: Consider {U} is castable. (By the card: {C}
        # alone, not castable; reads high.)
        stats = drawn_game(["Cascade Bluffs", "Consider"], draws=[LORD, "Rogue's Passage"])
        self.assertEqual((turns(stats, 1, 2), colours(stats, 1), castable(stats, 1)), ([1, 2], (1, 0, 1), [1]))

    def test_it_makes_no_two_of_a_colour_the_other_land_lacks(self):
        # Beside an Island: {U}{U} pays Counterspell, and {R}{R} for Moria
        # Marauder is not there. (By the card the Island's {U} pays for {R}{R}:
        # castable; reads low.)
        for spell, want in (("Counterspell", [0, 1, 1]), ("Moria Marauder", [0, 0, 0])):
            with self.subTest(spell=spell):
                self.assertEqual(castable(drawn_game(["Cascade Bluffs", "Island", spell]), 3), want)


class RockTests(unittest.TestCase):
    """{T}: Sol Ring {1}, {C}{C}; Arcane Signet {2}, one mana of {U}, {B} or
    {R}; Talisman of Dominance {2}, {U} or {B}; of Indulgence, {B} or {R}; of
    Creativity, {U} or {R}; Relic of Sauron {4}, two mana of the three; Chrome
    Mox {0}, one of the exiled card's colours (kept reading: of any of the
    three, no card exiled)."""

    def test_the_order_in_which_the_rocks_are_cast(self):
        # Each pair in the hand in either order, where the turn's mana casts
        # one of the two first or alone. The Grey Havens and Rogue's Passage
        # make {C}. As (mana, U, B, R) of the turn named.
        waste = ["The Grey Havens", "Rogue's Passage"]
        cases = (
            # Bojuka Bog, tapped: the Mox pays Sol Ring. (The Ring first: 1.)
            (["Bojuka Bog"], "Chrome Mox", "Sol Ring", 1, (2, 1, 1, 1)),
            # Turn 1: a Swamp pays the Ring, the Ring the Signet: 5 on turn 2,
            # {B} and {R} of the lands. (The Signet first: 4.)
            (["Swamp", "Mountain"], "Sol Ring", "Arcane Signet", 2, (5, 1, 2, 2)),
            # Turn 2: {C}{C} pay one of the two.
            (waste, "Arcane Signet", "Talisman of Dominance", 2, (2, 1, 1, 1)),
            (waste, "Talisman of Dominance", "Talisman of Indulgence", 2, (2, 1, 1, 0)),
            (waste, "Talisman of Indulgence", "Talisman of Creativity", 2, (2, 0, 1, 1)),
        )
        for lands, first, second, turn, want in cases:
            for rocks in ([first, second], [second, first]):
                with self.subTest(rocks=rocks):
                    stats = drawn_game([*lands, *rocks])
                    self.assertEqual((*turns(stats, turn), *colours(stats, turn)), want)
        # The Relic in the opening hand, the Talisman drawn on turn 2, four
        # {C} there (turn 1 the Ring): {2} for the Talisman, then two {C} and
        # {U} or {R}, short of the Relic's {4}. (The Relic first: {U} 2, {B} 2,
        # {R} 2.)
        stats = drawn_game([*waste, "Sol Ring", "Relic of Sauron"], draws=[LORD, "Talisman of Creativity"])
        self.assertEqual((*turns(stats, 2), *colours(stats, 2)), (4, 1, 0, 1))

    def test_what_each_rock_makes(self):
        # Turn 2, off the {C}{C} of The Grey Havens and Rogue's Passage, and
        # Sol Ring's {C}{C} for the Relic: the turn's highest total is the
        # {C} before the rock. Turn 3, no land: two {C} (four with the Ring)
        # and the rock's mana, as (mana, U, B, R).
        waste = ["The Grey Havens", "Rogue's Passage"]
        cases = {"Chrome Mox": (3, 1, 1, 1), "Arcane Signet": (3, 1, 1, 1), "Talisman of Dominance": (3, 1, 1, 0),
                 "Talisman of Indulgence": (3, 0, 1, 1), "Talisman of Creativity": (3, 1, 0, 1),
                 "Sol Ring": (4, 0, 0, 0)}
        for rock, want in cases.items():
            with self.subTest(rock=rock):
                stats = drawn_game([*waste, rock])
                self.assertEqual((*turns(stats, 3), *colours(stats, 3)), want)
        relic = drawn_game([*waste, "Sol Ring", "Relic of Sauron"])
        self.assertEqual((*turns(relic, 3), *colours(relic, 3)), (6, 2, 2, 2))

    def test_dark_ritual_is_not_cast(self):
        # {B}: "Add {B}{B}{B}." A Swamp a turn: 1, 2 mana, and the Ritual still
        # castable from the hand on turn 2 (a floor).
        stats = drawn_game(["Swamp", "Swamp", "Dark Ritual"])
        self.assertEqual((turns(stats, 1, 2), castable(stats, 2)), ([1, 2], [1, 1]))


class MulliganTests(unittest.TestCase):
    def test_which_hands_are_mulliganed(self):
        # The lands and, where the hand can cast them, the rocks are sources:
        # a Swamp casts Chrome Mox {0} and Sol Ring {1}, not the rocks of {2}
        # nor the Relic {4}. More than five lands go back. A hand mulliganed is
        # dealt the same again, and kept after the second.
        hands = [(["Swamp"], 2), (["Swamp", "Chrome Mox"], 0), (["Swamp", "Sol Ring"], 0),
                 (["Swamp", "Arcane Signet"], 2), (["Swamp", "Talisman of Dominance"], 2),
                 (["Swamp", "Talisman of Indulgence"], 2), (["Swamp", "Talisman of Creativity"], 2),
                 (["Swamp", "Relic of Sauron"], 2), (["Swamp", "Polluted Delta"], 0), (["Swamp"] * 5, 0),
                 (["Swamp"] * 6, 2), (["Swamp"] * 7, 2), (["Swamp", "Dark Ritual"], 2),
                 (["Swamp", "Black Market Connections"], 2)]
        for hand, mulligans in hands:
            with self.subTest(hand=hand):
                self.assertEqual(dict(drawn_game(hand)["mulligan_attempts"]), {mulligans: 1})


class LandOrderTests(unittest.TestCase):
    """The land drop's order on an empty battlefield, written lowest first: a
    land that would enter tapped before one that would not, then the fewer
    colours; a fetch land after every other; a tie goes to the later name.
    Entering tapped here: the lands that always do, the three that look for a
    basic land type, Smoldering Marsh, Stormcarved Coast and the two Turbulent
    lands. Gloomlake Verge and Urborg, Tomb of Yawgmoth make one colour here."""

    ORDER = [
        "Barad-dûr", "Bojuka Bog", "Minas Morgul, Dark Fortress",
        "Dragonskull Summit", "Drowned Catacomb", "Smoldering Marsh", "Stormcarved Coast", "Sulfur Falls",
        "Turbulent Springs", "Turbulent Wetlands",
        "Rogue's Passage", "The Grey Havens",
        "Gloomlake Verge", "Island", "Mountain", "Otawara, Soaring City", "Swamp", "Takenuma, Abandoned Mire",
        "The Black Gate", "Urborg, Tomb of Yawgmoth",
        "Blackcleave Cliffs", "Blood Crypt", "Cascade Bluffs", "Darkslick Shores", "Luxury Suite", "Morphic Pool",
        "Mount Doom", "Shivan Reef", "Steam Vents", "Sulfurous Springs", "Training Center", "Underground River",
        "Watery Grave",
        "Command Tower", "Exotic Orchard",
        "Bloodstained Mire", "Polluted Delta"]

    # The same on turn 4 beside Watery Grave (Island Swamp), Exotic Orchard and
    # Command Tower, without those three and the fetch lands: Blackcleave
    # Cliffs, Darkslick Shores and Smoldering Marsh enter tapped beside them,
    # the other lands with a condition untapped, and the Verge makes {U} or
    # {B}.
    LATE_ORDER = [
        "Barad-dûr", "Bojuka Bog", "Minas Morgul, Dark Fortress",
        "Blackcleave Cliffs", "Darkslick Shores", "Smoldering Marsh",
        "Rogue's Passage", "The Grey Havens",
        "Island", "Mountain", "Otawara, Soaring City", "Swamp", "Takenuma, Abandoned Mire", "The Black Gate",
        "Urborg, Tomb of Yawgmoth",
        "Blood Crypt", "Cascade Bluffs", "Dragonskull Summit", "Drowned Catacomb", "Gloomlake Verge", "Luxury Suite",
        "Morphic Pool", "Mount Doom", "Shivan Reef", "Steam Vents", "Stormcarved Coast", "Sulfur Falls",
        "Sulfurous Springs", "Training Center", "Turbulent Springs", "Turbulent Wetlands", "Underground River"]

    def test_the_fourth_land_drop_takes_the_higher_of_two_lands(self):
        # Off the played game's hand: the record does not say which of two
        # lands of the same mana was played. The Mire (which finds the Grave),
        # the Orchard and the Tower on turns 1 to 3, before each of the lands
        # of LATE_ORDER; turn 4 plays the higher of the two held.
        early = {"Watery Grave", "Exotic Orchard", "Command Tower", "Bloodstained Mire", "Polluted Delta"}
        self.assertEqual(sorted(self.LATE_ORDER), sorted(set(self.ORDER) - early))
        for lower, higher in zip(self.LATE_ORDER, self.LATE_ORDER[1:]):
            with self.subTest(lower=lower, higher=higher):
                held = self.held(["Bloodstained Mire", "Exotic Orchard", "Command Tower", higher, lower], [],
                                 ["Watery Grave"])
                self.assertEqual(held[2:4], [sorted([lower, higher]), [lower]])

    def test_beside_urborg_the_places_count_its_black(self):
        # Turn 1 Urborg (12), not Stormcarved Coast, tapped (4). Turn 2 the
        # Island drawn ({U} or {B}: 14), not the Coast, tapped (6). Turn 3 the
        # Coast, untapped beside two lands ({U}, {R} or {B}: 16), and by its
        # later name before the land drawn: Cascade Bluffs (16 too) or Exotic
        # Orchard (16). Turn 4, with the Bluffs held, Command Tower drawn (16)
        # is played first, by its later name.
        coast, bluffs, tower = "Stormcarved Coast", "Cascade Bluffs", "Command Tower"
        self.assertEqual(self.held([URBORG, coast], [LORD, "Island", bluffs, tower])[:4],
                         [[coast], [coast], [bluffs], [bluffs]])
        self.assertEqual(self.held([URBORG, coast], [LORD, "Island", "Exotic Orchard"])[:4],
                         [[coast], [coast], ["Exotic Orchard"], []])

    def held(self, hand, draws, bottom=()):
        """The lands left in the hand after each of turns 1 to 4 of
        drawn_game's game."""
        order = [*bottom, *[LORD] * (13 - len(bottom) - len(draws)), *reversed(draws), *hand, *[LORD] * (7 - len(hand))]
        with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
            game = sim.commander_mulligan(order, METADATA, {*self.ORDER})
        left = []
        for turn in (1, 2, 3, 4):
            game.play_turn(turn)
            left.append(sorted(card for card in game.hand if card != LORD))
        return left

    def test_the_order_names_every_land_of_the_deck(self):
        # No game shows a land left out of ORDER: the test below would compare
        # it with nothing.
        self.assertEqual(sorted(self.ORDER), sorted({entry["name"] for entry in DECK["decklist"]
                                                     if "Land" in METADATA[entry["name"]]["type_line"]}))

    def test_a_paid_mulligan_bottoms_the_lower_of_two_lands(self):
        # Off the kept game: the record does not say which land was bottomed.
        # Two sevens of fillers (no source) are mulliganed; the third deal,
        # seven lands, is kept and bottoms the land the land drop ranks
        # lowest. Each neighbouring pair of ORDER, either of the two held six
        # times.
        rest = [FILLER] * 14
        for lower, higher in zip(self.ORDER, self.ORDER[1:]):
            for seven in ([lower] + [higher] * 6, [higher] + [lower] * 6):
                with self.subTest(lower=lower, higher=higher, seven=seven[1]):
                    deals = iter([rest + [FILLER] * 7, rest + [FILLER] * 7, rest + seven])
                    with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), next(deals))):
                        kept = sim.commander_mulligan(rest + seven, METADATA, set(seven))
                    self.assertEqual((kept.mulligan_attempt, kept.library[0], len(kept.hand)), (2, lower, 6))

    def test_the_land_drop_takes_the_higher_of_two_lands(self):
        # Both in the opening hand, turn 1, as (mana, U, B, R): Command Tower
        # (16) before Luxury Suite (14), which comes before Otawara, Soaring
        # City (12), it before Rogue's Passage (10), and that before Drowned
        # Catacomb, tapped (4), it before Bojuka Bog, tapped (2): on turn 2 the
        # Catacomb makes {U} or {B}.
        order = ["Command Tower", "Luxury Suite", "Otawara, Soaring City", "Rogue's Passage", "Drowned Catacomb"]
        for higher, lower, want in zip(order, [*order[1:], "Bojuka Bog"],
                                       ((1, 1, 1, 1), (1, 0, 1, 1), (1, 1, 0, 0), (1, 0, 0, 0), (0, 0, 0, 0))):
            with self.subTest(higher=higher, lower=lower):
                stats = drawn_game([lower, higher])
                self.assertEqual((*turns(stats, 1), *colours(stats, 1)), want)
        self.assertEqual(colours(drawn_game(["Bojuka Bog", "Drowned Catacomb"]), 2), (1, 1, 0))


class DeckTests(unittest.TestCase):
    def test_the_decklist_and_its_composition(self):
        # Counted by hand in deck.json, 2026-12-28: 35 single lands and two
        # each of Swamp and Mountain, seven rocks, 53 other cards. A swap that
        # moves these counts updates them by hand. No run shows them all: the
        # console prints the lands, rocks and spells, not how many of each
        # basic nor which cards are the rocks.
        cards = sim.build_decklist(DECK)
        kinds = sim.classify_cards(cards, METADATA)
        self.assertEqual((len(cards), [cards.count(basic) for basic in ("Island", "Swamp", "Mountain")],
                          {kind: len(names) for kind, names in kinds.items()}, sorted(kinds["rocks"])),
                         (99, [1, 2, 2], {"lands": 39, "rocks": 7, "spells": 53},
                          ["Arcane Signet", "Chrome Mox", "Relic of Sauron", "Sol Ring", "Talisman of Creativity",
                           "Talisman of Dominance", "Talisman of Indulgence"]))


if __name__ == "__main__":
    unittest.main()
