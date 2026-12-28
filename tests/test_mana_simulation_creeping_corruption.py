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
        # Seedcore's any colour is for Phyrexian creature spells only: the
        # colour figures do not count it). Turns 1 to 3: one, two, three mana,
        # none of a colour.
        stats = pinned_game(["Karn's Bastion", "Inkmoth Nexus", "The Seedcore"] + [FILLER] * 4)
        self.assertEqual((turns(stats, 1, 2, 3), colours(stats, 3)), ([1, 2, 3], (0, 0, 0, 0)))

    def test_a_fetch_land_is_played_before_a_basic_by_name(self):
        # Each fetch land and the deck's one Swamp in the kept seven; the
        # library's one land is one of the deck's lands the fetch can find
        # ("Search your library for an Island or Swamp card" and so on; Fabled
        # Passage "a basic land card ... onto the battlefield tapped", with
        # fewer than four lands out). The deck holds no Plains: Flooded Strand
        # ("a Plains or Island card") finds Hallowed Fountain (Land — Plains
        # Island, "{T}: Add {W} or {U}"; untapped for 2 life) and Marsh Flats
        # ("a Plains or Swamp card") Godless Shrine (Land — Plains Swamp, {W}
        # or {B}). Turn 1 plays the fetch, which finds that land; turn 2 the
        # Swamp. Turn 1's (W, U, B, G), and the mana of turns 1 and 2.
        cases = {"Polluted Delta": ("Island", (0, 1, 0, 0), [1, 2]),
                 "Flooded Strand": ("Hallowed Fountain", (1, 1, 0, 0), [1, 2]),
                 "Verdant Catacombs": ("Forest", (0, 0, 0, 1), [1, 2]),
                 "Windswept Heath": ("Forest", (0, 0, 0, 1), [1, 2]),
                 "Marsh Flats": ("Godless Shrine", (1, 0, 1, 0), [1, 2]),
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

    def test_glistening_sphere_adds_no_colour_the_turn_it_is_cast_with_a_land_spare(self):
        # Watery Grave ({U} or {B}, untapped for 2 life; it ranks first),
        # Swamp, Island, Forest on turns 1 to 4; Glistening Sphere ({3})
        # drawn on turn 4. Turn 4: four lands (4, no white); the Swamp, the
        # Island and the Forest pay the Sphere, the Grave is left (1); the
        # Sphere entered tapped: no white that turn. Turn 5 (no land): the
        # lands and the Sphere's one mana of any colour: 5, white 1.
        stats = pinned_game(["Watery Grave", "Swamp", "Island", "Forest"] + [FILLER] * 3,
                            [FILLER] * 9 + ["Glistening Sphere"] + [FILLER] * 3)
        self.assertEqual((turns(stats, 4, 5), [colours(stats, t)[0] for t in (4, 5)]), ([4, 5], [0, 1]))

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


SWARMLORD = "Phyrexian Swarmlord"   # {4}{G}{G}: a filler no turn here can cast, never a castable spell


def drawn_game(seven, draws=()):
    """pinned_game with ``seven`` padded with the filler SWARMLORD as the
    opening hand and ``draws`` drawn on turns 1, 2, ... in that order,
    SWARMLORD after them."""
    return pinned_game(list(seven) + [SWARMLORD] * (7 - len(seven)),
                       [SWARMLORD] * (14 - len(draws)) + list(reversed(draws)))


class SpendableManaTests(unittest.TestCase):
    """The turn's record is read at its points: after the land drop (a fetch
    land's find included), and after each rock or mana creature the module
    pays for, from what is left of the turn's pool plus the rock's mana (a
    mana creature, and Glistening Sphere, make none that turn). Card texts:
    Atraxa, Praetors' Voice {G}{W}{U}{B}; Arcane Signet {2}, one mana of the
    commander's colours; Sol Ring {1}, "{T}: Add {C}{C}."; Plague Stinger
    {1}{B}; Glistener Elf {G}; Lightning Greaves {2} (never cast by the
    module); Swamp {B}, Island {U}, Forest {G} (the deck's one of each);
    Hallowed Fountain {W} or {U}, Godless Shrine {W} or {B}, Watery Grave
    {U} or {B} (each untapped for 2 life, which the module pays). Land-drop
    ranks: a two-colour untapped land 14, a basic 12; equal ranks go by
    name, last name first. Generic takes {C}, then The Seedcore's restricted
    mana, then mana of one colour in the order W, U, B, R, G, then wider mana.

    No hand of this deck casts Atraxa with mana a rock nets the turn it is
    cast: her cost is all coloured and Sol Ring, the rock that nets mana,
    makes {C}. A test asserts that missing colour; another that Arcane
    Signet casts her the turn it is cast by making the {G} the lands lack.
    The castable-spell check skips rocks and mana creatures; a spell can
    still be castable only before the module's own casts, when a rock is
    paid with its colour (Glistener Elf before Sol Ring)."""

    def test_lands_that_pay_for_a_signet_do_not_also_cast_atraxa(self):
        # Turn 3: Hallowed Fountain, Swamp, Island, no {G}; Arcane Signet
        # drawn, paid with the Swamp and the Island: the Fountain and the
        # Signet's one, 2. Not castable on turn 3; the total is 3 (not 4).
        # Turn 4 (no land left): the three lands and the Signet, 4 with
        # {G}{W}{U}{B}.
        stats = drawn_game(["Hallowed Fountain", "Swamp", "Island"], draws=[SWARMLORD] * 2 + ["Arcane Signet"])
        self.assertEqual((turns(stats, 3, 4), [stats["commander_by_turn"][t] for t in (3, 4)]),
                         ([3, 4], [0, 1]))

    def test_sol_ring_raises_the_total_but_makes_no_colour_for_atraxa(self):
        # Turn 3: Hallowed Fountain, Swamp, Island; Sol Ring drawn, paid with
        # the Island: the Fountain, the Swamp and {C}{C}, 4. No point has
        # {G}: Atraxa is not castable.
        stats = drawn_game(["Hallowed Fountain", "Swamp", "Island"], draws=[SWARMLORD] * 2 + ["Sol Ring"])
        self.assertEqual((turns(stats, 3), colours(stats, 3)[3], stats["commander_by_turn"][3]), ([4], 0, 0))

    def test_a_signet_cast_that_turn_makes_the_missing_green(self):
        # Turns 1 to 5: Watery Grave, Hallowed Fountain, Godless Shrine,
        # Swamp, Island, no {G}; Arcane Signet drawn on turn 5, paid with the
        # Swamp and the Island: the three shock lands ({U}{B}, {W}{U},
        # {W}{B}) and the Signet's one mana, {G} among it: Atraxa is
        # castable on turn 5, not on turn 4. The total: 5.
        stats = drawn_game(["Watery Grave", "Hallowed Fountain", "Godless Shrine", "Swamp", "Island"],
                           draws=[SWARMLORD] * 4 + ["Arcane Signet"])
        self.assertEqual((turns(stats, 5), [stats["commander_by_turn"][t] for t in (4, 5)]), ([5], [0, 1]))

    def test_each_colour_is_taken_at_its_own_highest_point(self):
        # Turn 2: Swamp, Island, then Arcane Signet paid with both: {B} and
        # {U} before it, one of W/U/B/G after it. The record: 2 mana, one of
        # each colour.
        stats = drawn_game(["Swamp", "Island", "Arcane Signet"])
        self.assertEqual((turns(stats, 2), colours(stats, 2)), ([2], (1, 1, 1, 1)))

    def test_lands_that_pay_for_sol_ring_do_not_also_cast_a_spell(self):
        # Turn 1: Swamp, Sol Ring, Plague Stinger ({1}{B}). After the land
        # drop: {B}, one short; after Sol Ring, paid with the Swamp: {C}{C},
        # no {B}. No point casts the Stinger.
        stats = drawn_game(["Swamp", "Sol Ring", "Plague Stinger"])
        self.assertEqual((turns(stats, 1), stats["castable_spell_by_turn"][1]), ([2], 0))

    def test_a_spell_payable_only_after_sol_ring_counts(self):
        # Turn 1: Swamp, Sol Ring, Lightning Greaves ({2}). After the land
        # drop: {B}, one short; after Sol Ring: {C}{C} pays the Greaves.
        stats = drawn_game(["Swamp", "Sol Ring", "Lightning Greaves"])
        self.assertEqual(stats["castable_spell_by_turn"][1], 1)

    def test_a_spell_payable_only_before_sol_ring_counts(self):
        # Turn 1: Forest, Sol Ring, Glistener Elf ({G}). After the land drop
        # the Forest's {G} pays the Elf; the Forest then pays Sol Ring:
        # {C}{C}, no {G}. The turn has a castable spell at its first point.
        stats = drawn_game(["Forest", "Sol Ring", "Glistener Elf"])
        self.assertEqual((turns(stats, 1), stats["castable_spell_by_turn"][1]), ([2], 1))

    def test_generic_mana_takes_colourless_mana_before_a_land_that_stands_first(self):
        # Turn 1: the Swamp pays Sol Ring. Turn 2: Island, Arcane Signet
        # drawn; {B}{U}{C}{C}: its {2} takes {C}{C}, leaving {B}, {U} and the
        # Signet's {W}: Anguished Unmaking {1}{W}{B} castable. ({B} and {U},
        # which stand first: {C}{C} and the Signet's one do not pay it.)
        stats = drawn_game(["Swamp", "Island", "Sol Ring", "Anguished Unmaking"], draws=[SWARMLORD, "Arcane Signet"])
        self.assertEqual((turns(stats, 1, 2), stats["castable_spell_by_turn"][2]), ([2, 4], 1))

    def test_generic_mana_takes_one_colour_in_the_order_wubrg(self):
        # Swamp, then Island; Sol Ring drawn on turn 2 takes the Island's
        # {U}: {B}{C}{C} pays Phyresis Outbreak {2}{B}, not Flux Channeler
        # {2}{U}. (The Swamp, which stands first: the other way round.)
        got = {spell: drawn_game(["Swamp", "Island", spell], draws=[SWARMLORD, "Sol Ring"])["castable_spell_by_turn"][2]
               for spell in ("Phyresis Outbreak", "Flux Channeler")}
        self.assertEqual(got, {"Phyresis Outbreak": 1, "Flux Channeler": 0})

    # The Seedcore: "{T}: Add {C}.", or one mana of any colour for a Phyrexian
    # creature spell only. For any other spell its mana is colourless, so it pays
    # generic right after {C}, before mana of one colour (owner decision 9,
    # 2026-12-28; until then after it).

    def test_the_seedcore_pays_generic_mana_while_two_basics_could(self):
        # T1 to T5: Yavimaya Coast and Breeding Pool ({G} or {U} each),
        # Island, Forest, the Seedcore. T4: no {W} or {B}. T5: Arcane Signet
        # drawn, no {C}: the Seedcore, colourless for an artifact, and the
        # Island pay it. The Coast, the Pool, the Forest and the Signet are
        # left, one mana of {W} or {B}: no Atraxa. T6: all five lands and the
        # Signet, 6: the Seedcore and the Signet make {W}{B}. (Known limit:
        # the Island and the Forest could have paid the Signet and left the
        # Seedcore to Atraxa on T5; no payment looks ahead.)
        stats = drawn_game(["Yavimaya Coast", "Breeding Pool", "Island", "Forest", "The Seedcore"],
                           draws=[SWARMLORD] * 4 + ["Arcane Signet"])
        self.assertEqual((turns(stats, 1, 2, 3, 4, 5, 6), [stats["commander_by_turn"][t] for t in (4, 5, 6)]),
                         ([1, 2, 3, 4, 5, 6], [0, 0, 1]))

    def test_the_seedcore_pays_generic_and_keeps_green_for_a_mana_creature(self):
        # T1: the Forest pays Llanowar Elves ({G}, "{T}: Add {G}."). T2: the
        # Forest, the Seedcore and the Elves, 3; Sol Ring drawn: the Seedcore
        # pays its {1}, leaving {G}{G} and {C}{C}, 4. {G}{G} pays Elves of
        # Deep Shadow ({G}, "Add {B}") and Noble Hierarch ({G}, "Add {G}, {W},
        # or {U}"). T3: two lands, Sol Ring's two and three creatures, 7; the
        # colours: {G} from the Forest, the Elves and the Hierarch. (A {G}
        # spent on Sol Ring: one creature fewer, 6.)
        stats = drawn_game(["Forest", "The Seedcore", "Llanowar Elves", "Elves of Deep Shadow", "Noble Hierarch"],
                           draws=[SWARMLORD, "Sol Ring"])
        self.assertEqual((turns(stats, 1, 2, 3), colours(stats, 3)), ([1, 4, 7], (1, 1, 1, 3)))

    def test_the_seedcore_pays_a_phyrexian_creatures_colour_not_its_generic(self):
        # Vishgraz, the Doomhive {2}{W}{B}{G}, a Phyrexian creature. T1 to T5:
        # Swamp, Island, Forest, the Seedcore, Karn's Bastion ({C}). Only the
        # Seedcore makes {W}: with the Swamp and the Forest it pays the
        # coloured symbols, and the Island and the Bastion pay {2}. (Generic
        # paid first: the Bastion and the Seedcore, no {W}.) Anguished
        # Unmaking {1}{W}{B}, an instant, has no {W}.
        got = {spell: [drawn_game(["Swamp", "Island", "Forest", "The Seedcore", "Karn's Bastion", spell]
                                  )["castable_spell_by_turn"][t] for t in (4, 5)]
               for spell in ("Vishgraz, the Doomhive", "Anguished Unmaking")}
        self.assertEqual(got, {"Vishgraz, the Doomhive": [0, 1], "Anguished Unmaking": [0, 0]})

    def seedcore_beside(self, land):
        """Which of Flux Channeler {2}{U} and Bloated Contaminator {2}{G}, a
        Phyrexian creature, is castable on turn 3, when Sol Ring is drawn, with
        the Seedcore played before ``land`` and after it."""
        return {(spell, first): drawn_game([first, spell], draws=[SWARMLORD, second, "Sol Ring"]
                                           )["castable_spell_by_turn"][3]
                for spell in ("Flux Channeler", "Bloated Contaminator")
                for first, second in ((land, "The Seedcore"), ("The Seedcore", land))}

    def test_the_seedcore_pays_generic_before_mana_of_one_colour(self):
        # Sol Ring takes the Seedcore's mana, colourless for an artifact,
        # whichever was played first: the Island's {U} and {C}{C} pay the
        # Channeler. No {G} is left for the Contaminator (known limit: the
        # Island could have paid Sol Ring; no payment looks ahead).
        self.assertEqual(self.seedcore_beside("Island"), {
            ("Flux Channeler", "Island"): 1, ("Flux Channeler", "The Seedcore"): 1,
            ("Bloated Contaminator", "Island"): 0, ("Bloated Contaminator", "The Seedcore"): 0})

    def test_the_seedcore_pays_generic_after_a_colourless_land(self):
        # Sol Ring takes the {C} of Karn's Bastion, whichever was played first:
        # the Seedcore and {C}{C} pay the Contaminator, not the Channeler.
        self.assertEqual(self.seedcore_beside("Karn's Bastion"), {
            ("Flux Channeler", "Karn's Bastion"): 0, ("Flux Channeler", "The Seedcore"): 0,
            ("Bloated Contaminator", "Karn's Bastion"): 1, ("Bloated Contaminator", "The Seedcore"): 1})

    def test_the_seedcore_pays_generic_before_wider_mana(self):
        # Sol Ring takes the Seedcore: Breeding Pool ({G} or {U}) and {C}{C}
        # pay either spell. (The Pool spent: no {U} for the Channeler.) So does
        # Reflecting Pool, which copies the Seedcore's colours without the
        # restriction.
        for land in ("Breeding Pool", "Reflecting Pool"):
            with self.subTest(land=land):
                self.assertEqual(self.seedcore_beside(land), {
                    ("Flux Channeler", land): 1, ("Flux Channeler", "The Seedcore"): 1,
                    ("Bloated Contaminator", land): 1, ("Bloated Contaminator", "The Seedcore"): 1})


class CommanderTurnTests(unittest.TestCase):
    """commander_castable_turn: for each game in which Atraxa, {G}{W}{U}{B},
    is payable on one of the ten turns, the first such turn; a game in which
    she never is adds nothing."""

    LANDS = ["Hallowed Fountain", "Swamp", "Island"]   # turns 1 to 3: {W} or {U}, {B}, {U}; no {G}

    def test_a_game_records_the_first_turn_atraxa_is_payable(self):
        # Turn 4 adds the Forest: {G}, {W} (the Fountain), {U} (the Island)
        # and {B}. She stays payable on turns 5 to 10: one entry all the same.
        stats = drawn_game(self.LANDS + ["Forest"])
        self.assertEqual(stats["commander_castable_turn"], [4])

    def test_a_game_that_never_pays_for_atraxa_records_no_turn(self):
        # No land or other card of the game makes {G}.
        stats = drawn_game(self.LANDS)
        self.assertEqual(stats["commander_castable_turn"], [])

    def test_merged_chunks_keep_each_games_turn_in_chunk_order(self):
        # No fixed game reaches the merge: a run is one chunk. The Forest
        # drawn on turn 5, never, and in the opening hand.
        chunks = [drawn_game(self.LANDS, draws=[SWARMLORD] * 4 + ["Forest"]), drawn_game(self.LANDS),
                  drawn_game(self.LANDS + ["Forest"])]
        self.assertEqual(sim.merge_stats(chunks)["commander_castable_turn"], [5, 4])


if __name__ == "__main__":
    unittest.main()
