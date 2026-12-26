"""scripts/mana_simulation_hidden_legion.py through its public functions.

Expected values are read off the card texts in data/card-metadata.json
(2026-12-21) and the module's own choices, which its docstring states: which
land it plays first (untapped first, then a fetch land, then two points for
each colour the land would make (Reflecting Pool: what it would copy from the
lands out) and three for Command Tower, Mana Confluence and City of Brass,
ties by the later name), which land a fetch
finds (the most colours the board lacks first, then untapped, then the most
colours), and which Forest-typed land Three Visits and Nature's Lore find
(untapped first, then the most colours the board lacks). Each game runs
through _run_chunk, the function the exporter calls (twice for this deck:
the mana figures and the engine figures), with the shuffle pinned.
The Ur-Dragon's colour identity is {W}{U}{B}{R}{G}.
"""

import importlib
import json
import unittest
from pathlib import Path
from unittest.mock import patch

sim = importlib.import_module("scripts.mana_simulation_hidden_legion")
ROOT = Path(__file__).resolve().parent.parent
METADATA = json.loads((ROOT / "data" / "card-metadata.json").read_text())
# An instant of the deck ({W}), not a changeling: never a land drop, a mana
# card or a creature here.
FILLER = "Swords to Plowshares"


def pinned_game(seven, rest=(FILLER,) * 12, metadata=METADATA):
    """_run_chunk, one game, the shuffle pinned: ``seven`` is the opening hand
    and ``rest`` the library, drawn from its end (turn 1 draws ``rest[-1]``)."""
    order = list(rest) + list(seven)
    with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        return sim._run_chunk((list(order), metadata, 1))


def turns(stats, *ts):
    """Mana on each of turns ``ts``."""
    return [stats["mana_by_turn"][t][0] for t in ts]


def colours(stats, t):
    """(W, U, B, R, G): the mana of each colour on turn ``t``."""
    return tuple(stats[f"{c}_by_turn"][t][0] for c in "wubrg")


class LandTests(unittest.TestCase):
    def test_reflecting_pool_makes_a_type_another_land_could_produce(self):
        # "{T}: Add one mana of any type that a land you control could
        # produce." Alone it makes nothing; a tapped land counts; colourless
        # is a type. With no other land out it ranks 10, under a Swamp (12)
        # and level with Path of Ancestry (tapped, five colours: 10) and
        # Bonders' Enclave ({C}: 10), which it beats on the later name.
        cases = {
            # Swamp on turn 1; the Pool on turn 2 copies {B}.
            "beside a Swamp": (["Reflecting Pool", "Swamp"], [1, 2], (0, 0, 2, 0, 0)),
            # Path of Ancestry ("This land enters tapped. {T}: Add one mana of
            # any color in your commander's color identity.") on turn 2,
            # tapped: the Pool copies its five colours.
            "beside a tapped Path of Ancestry": (["Reflecting Pool", "Path of Ancestry"], [0, 1],
                                                 (1, 1, 1, 1, 1)),
            # Bonders' Enclave: "{T}: Add {C}."; the Pool copies {C}.
            "beside Bonders' Enclave": (["Reflecting Pool", "Bonders' Enclave"], [0, 2], (0, 0, 0, 0, 0)),
            # Sol Ring ({1}) cannot be paid by a Pool alone.
            "alone, with Sol Ring": (["Reflecting Pool", "Sol Ring"], [0, 0], (0, 0, 0, 0, 0)),
        }
        got = {}
        for label, (cards, _mana, _colours) in cases.items():
            stats = pinned_game(cards + [FILLER] * 5)
            got[label] = (cards, turns(stats, 1, 2), colours(stats, 2))
        self.assertEqual(got, cases)

    def test_the_land_drop_ranks_reflecting_pool_by_what_it_would_make(self):
        # Reflecting Pool: "{T}: Add one mana of any type that a land you
        # control could produce." On an empty battlefield it would make
        # nothing, so it ranks 10 (untapped) and a Swamp ("{T}: Add {B}.")
        # 10 + 2 = 12: the Swamp is the turn-1 land drop (one mana), the Pool
        # comes down on turn 2 and copies {B} (two black mana).
        stats = pinned_game(["Reflecting Pool", "Swamp"] + [FILLER] * 5)
        self.assertEqual((turns(stats, 1, 2), colours(stats, 2)), ([1, 2], (0, 0, 2, 0, 0)))

    def test_a_fetch_ranks_its_finds_by_what_the_reflecting_pool_really_makes(self):
        # Turn 1 Swamp (12 over the Pool's 10), turn 2 Reflecting Pool (it
        # copies {B}), turn 3 Flooded Strand is drawn and played: the board makes B
        # only, so Raugrin Triome (Island Mountain Plains: U, R, W, three
        # colours the board lacks) goes before Hallowed Fountain (W, U: two).
        # The Triome "enters tapped": turn 3 has the Swamp's {B} and the
        # Pool's one mana of B/U/R/W.
        rest = ["Raugrin Triome", "Hallowed Fountain"] + [FILLER] * 8 + ["Flooded Strand", FILLER, FILLER]
        stats = pinned_game(["Swamp", "Reflecting Pool"] + [FILLER] * 5, rest)
        self.assertEqual((turns(stats, 1, 2, 3), colours(stats, 3)), ([1, 2, 2], (1, 1, 2, 1, 0)))

    def test_a_searched_triome_enters_tapped(self):
        # Three Visits: "Search your library for a Forest card, put it onto
        # the battlefield"; Nature's Lore: "... put that card onto the
        # battlefield". Each Triome: "This land enters tapped." Plains on
        # turn 1, Forest on turn 2; Plains and Forest pay the spell's {1}{G}
        # and the library's one Forest card, the Triome, enters tapped: two
        # mana on turn 2, three on turn 3. Both land drops entered untapped.
        cases = {
            ("Three Visits", "Ketria Triome"): ([1, 2, 3], {1: 0, 2: 0}),
            ("Nature's Lore", "Indatha Triome"): ([1, 2, 3], {1: 0, 2: 0}),
            ("Three Visits", "Zagoth Triome"): ([1, 2, 3], {1: 0, 2: 0}),
        }
        got = {}
        for spell, triome in cases:
            stats = pinned_game(["Plains", "Forest", spell] + [FILLER] * 4, [triome] + [FILLER] * 12)
            got[(spell, triome)] = (turns(stats, 1, 2, 3), stats["tapped_land_turns"])
        self.assertEqual(got, cases)

    def test_the_tapped_land_drop_figure_reads_the_land_drop(self):
        # Turn 1: Forest (12; Indatha Triome ranks 6) and Sol Ring off it.
        # Turn 2 draws Three Visits; the land drop is Indatha Triome ("This
        # land enters tapped."); Forest and Sol Ring pay Three Visits, which
        # puts the library's basic Forest onto the battlefield untapped. The
        # turn's land drop entered tapped: counted on turn 2. The mana (the
        # turn's highest point): turn 1, {C}{C} after Sol Ring, 2; turn 2,
        # the Forest and Sol Ring before Three Visits, 3 (the found Forest
        # and a {C} after it, 2).
        stats = pinned_game(["Forest", "Indatha Triome", "Sol Ring"] + [FILLER] * 4,
                            ["Forest"] + [FILLER] * 10 + ["Three Visits", FILLER])
        self.assertEqual((turns(stats, 1, 2), stats["tapped_land_turns"]), ([2, 3], {1: 0, 2: 1}))

    def test_a_land_with_no_entry_stops_the_run_before_it_is_drawn(self):
        # A made-up land at the bottom of the library, under thirteen
        # fillers: the seven and ten draws never reach it. The run stops on
        # it all the same, naming the card and the module. (Every land of the
        # deck is played through the run by the mana-table guard,
        # tests/test_mana_simulation_tables.py.)
        probe = dict(METADATA, **{"Probe Land": {"type_line": "Land", "mana_cost": "", "cmc": 0.0,
                                                  "oracle_text": "{T}: Add {C}.", "colors": []}})
        with self.assertRaisesRegex(ValueError, "mana_simulation_hidden_legion.*Probe Land"):
            pinned_game(["Swamp"] * 3 + [FILLER] * 4, ["Probe Land"] + [FILLER] * 13, metadata=probe)

    def test_a_colourless_land_still_reads(self):
        # Bonders' Enclave: "{T}: Add {C}." Swamp first (12 to 10), then the
        # Enclave: two mana on turn 2, one of them black.
        stats = pinned_game(["Bonders' Enclave", "Swamp"] + [FILLER] * 5)
        self.assertEqual((turns(stats, 1, 2), colours(stats, 2)), ([1, 2], (0, 0, 1, 0, 0)))

    def test_a_fetch_land_is_played_before_a_basic_by_name(self):
        # Each fetch land and a Swamp in the kept seven; the library's one
        # land is an Island (Flooded Strand: "a Plains or Island card";
        # Fabled Passage: "a basic land card ... onto the battlefield
        # tapped", fewer than four lands out). Turn 1 plays the fetch, which
        # finds the Island; turn 2 the Swamp. Turn 1's (W, U, B, R, G), and
        # the mana of turns 1 and 2.
        cases = {"Flooded Strand": ((0, 1, 0, 0, 0), [1, 2]),
                 "Fabled Passage": ((0, 0, 0, 0, 0), [0, 2])}
        for fetch, (turn_one, mana) in cases.items():
            with self.subTest(fetch=fetch):
                stats = pinned_game([fetch, "Swamp"] + [FILLER] * 5, ["Island"] + [FILLER] * 12)
                self.assertEqual((colours(stats, 1), turns(stats, 1, 2)), (turn_one, mana))

    def test_a_fetch_land_is_played_before_an_untapped_dual(self):
        # Flooded Strand and Watery Grave (Land — Island Swamp; "As this land
        # enters, you may pay 2 life. If you don't, it enters tapped.") in
        # the kept seven; the library's one land is an Island, the Strand's
        # only find ("a Plains or Island card"). The fetch ranks first: turn
        # 1 is the Island alone, blue only; turn 2 adds the Grave. Turn 1's
        # (W, U, B, R, G), and the mana of turns 1 and 2.
        stats = pinned_game(["Flooded Strand", "Watery Grave"] + [FILLER] * 5, ["Island"] + [FILLER] * 12)
        self.assertEqual((colours(stats, 1), turns(stats, 1, 2)), ((0, 1, 0, 0, 0), [1, 2]))


class BloomTenderTests(unittest.TestCase):
    def test_bloom_tender_makes_the_colours_of_the_creatures_out(self):
        # "Vivid — {T}: For each color among permanents you control, add one
        # mana of that color." Lands are colourless; Bloom Tender is green,
        # Changeling Outcast ({B}) black. Nameless Inversion is a Kindred
        # Instant: not a permanent. Turn 1 Command Tower; turn 2 the second
        # land, which with the Tower pays Tender's {1}{G}; turn 3 Tender adds
        # one mana of each colour among the creatures out. Changeling Outcast
        # is cast on turn 1 ({B}) off the Tower; Nameless Inversion stays in
        # the hand.
        cases = {
            # Tower (W/U/B/R/G), Forest, Tender's {G}.
            "alone": (["Command Tower", "Forest", "Bloom Tender"], [3], (1, 1, 1, 1, 3)),
            # Tower, Swamp, Tender's {B} and {G}.
            "with Changeling Outcast": (["Command Tower", "Swamp", "Bloom Tender", "Changeling Outcast"], [4],
                                        (1, 1, 3, 1, 2)),
            # Tower, Swamp, Tender's {G}.
            "with Nameless Inversion": (["Command Tower", "Swamp", "Bloom Tender", "Nameless Inversion"], [3],
                                        (1, 1, 2, 1, 2)),
        }
        got = {}
        for label, (cards, _mana, _colours) in cases.items():
            stats = pinned_game(cards + [FILLER] * (7 - len(cards)))
            got[label] = (cards, turns(stats, 3), colours(stats, 3))
        self.assertEqual(got, cases)


ATARKA = "Atarka, World Render"   # {5}{R}{G}, a Dragon ({4}{R}{G} after eminence): never castable here


def drawn_game(seven, draws=()):
    """pinned_game with ``seven`` padded with Atarka as the opening hand and
    ``draws`` drawn on turns 1, 2, ... in that order, Atarka after them."""
    return pinned_game(list(seven) + [ATARKA] * (7 - len(seven)),
                       [ATARKA] * (14 - len(draws)) + list(reversed(draws)))


class SpendableManaTests(unittest.TestCase):
    """The turn's record is read at its points: after the land drop (a fetch
    land's find included), and after each card the module pays for (rocks,
    a land search, mana creatures, cost reducers, changelings), from what is
    left of the turn's one pool plus the mana of what entered. The Ur-Dragon
    figures (castable this turn; castable with a changeling out) and "a spell
    castable" each hold at one point, with that point's pool, creatures,
    hand and cost reducers. Card texts: The Ur-Dragon {4}{W}{U}{B}{R}{G}
    ("Other Dragon spells you cast cost {1} less"); Sol Ring {1}, "{T}: Add
    {C}{C}."; Arcane Signet {2}, one mana of the commander's colours;
    Changeling Outcast {B}, changeling (a Dragon: {B} after eminence); Sinew
    Sliver {1}{W}; Sylvia Brightspear {2}{W}, a Human Knight (no Dragon, no
    discount), never cast by the module; basics one mana of their colour.
    Equal land-drop ranks go by name, last name first: Swamp, Plains,
    Mountain, Island, Forest. Generic mana is paid with the narrowest
    sources, in the order the lands were played. The deck's basics: one
    Swamp, two Plains, two Mountains, one Island, three Forests."""

    # Five lands in the seven, three Forests drawn on turns 5 to 7: eight
    # lands by turn 8, played Swamp, Plains, Plains, Mountain, Island,
    # Forest x3; every colour, the Swamp the only black.
    LANDS = ["Swamp", "Plains", "Plains", "Mountain", "Island"]
    LAND_DRAWS = [ATARKA] * 4 + ["Forest"] * 3

    def test_lands_that_pay_for_a_signet_do_not_also_cast_the_ur_dragon(self):
        # Turn 8: eight lands, one short of nine; Arcane Signet drawn, paid
        # with the Swamp and a Plains: six lands and the Signet's one, 7. The
        # Ur-Dragon is castable at neither point (old reading: eight lands
        # and the Signet, 9); the total is 8. Turn 9 (no land left): eight
        # lands and the Signet, 9 with every colour: castable.
        stats = drawn_game(self.LANDS, draws=self.LAND_DRAWS + ["Arcane Signet"])
        self.assertEqual((turns(stats, 8, 9), stats["commander_castable_turn"],
                          [stats["ur_castable_by_turn"][t] for t in (8, 9)]),
                         ([8, 9], [9], [0, 1]))

    def test_sol_ring_cast_off_one_land_casts_the_ur_dragon_that_turn(self):
        # The kept seven: Plains, Plains, Mountain, Island, Forest, Changeling
        # Outcast; the Swamp is drawn on turn 5, Forests on turns 6 and 7,
        # Sol Ring on turn 8. Lands: Plains, Plains, Mountain, Island, the
        # Swamp (turn 5, it pays the Outcast), Forest x3. Turn 8: eight lands
        # (8); Sol Ring is paid with the first Plains: seven lands (every
        # colour) and {C}{C}, 9: the Ur-Dragon is castable on turn 8, with a
        # changeling out at that point. The total: 9 (not 10).
        stats = drawn_game(["Plains", "Plains", "Mountain", "Island", "Forest", "Changeling Outcast"],
                           draws=[ATARKA] * 4 + ["Swamp", "Forest", "Forest", "Sol Ring"])
        self.assertEqual((turns(stats, 8), stats["commander_castable_turn"], stats["ur_castable_by_turn"][8],
                          stats["engine_ready_by_turn"][8]),
                         ([9], [8], 1, 1))

    def test_lands_that_pay_for_a_changeling_do_not_also_ready_the_engine(self):
        # The second Mountain is drawn on turn 8 and played then (Mountain
        # before Forest by name), the last Forest on turn 9: nine lands. Turn
        # 9: the Ur-Dragon castable after the land drop with no changeling
        # out; Changeling Outcast, drawn, is paid with the Swamp, which
        # leaves 8. No point has both: the engine figure is 0 on turn 9; the
        # Ur-Dragon figure 1.
        stats = drawn_game(self.LANDS, draws=self.LAND_DRAWS + ["Mountain", "Changeling Outcast"])
        self.assertEqual((turns(stats, 9), stats["ur_castable_by_turn"][9], stats["engine_ready_by_turn"][9],
                          stats["changelings_by_turn"][9]),
                         ([9], 1, 0, [1]))

    def test_each_colour_is_taken_at_its_own_highest_point(self):
        # Turn 2: Swamp, Plains, then Arcane Signet paid with both: {B} and
        # {W} before it, one mana of any colour after it. The record: 2
        # mana, one of each colour.
        stats = drawn_game(["Swamp", "Plains", "Arcane Signet"])
        self.assertEqual((turns(stats, 2), colours(stats, 2)), ([2], (1, 1, 1, 1, 1)))

    def test_a_spell_castable_before_the_turn_s_changeling_counts(self):
        # Turn 1: Swamp (before the Plains by name), Changeling Outcast.
        # After the land drop {B} casts the Outcast: the turn has a castable
        # spell, though none is left in the hand once it is cast.
        stats = drawn_game(["Swamp", "Plains", "Changeling Outcast"])
        self.assertEqual(stats["castable_spell_by_turn"][1], 1)

    def test_lands_that_pay_for_sol_ring_do_not_also_cast_a_spell(self):
        # Turn 1: Plains, Sol Ring, Sinew Sliver ({1}{W}, not a Dragon).
        # After the land drop: {W}, one short; after Sol Ring, paid with the
        # Plains: {C}{C}, no {W}. No point casts the Sliver.
        stats = drawn_game(["Plains", "Sol Ring", "Sinew Sliver"])
        self.assertEqual((turns(stats, 1), stats["castable_spell_by_turn"][1]), ([2], 0))

    def test_a_spell_payable_only_after_sol_ring_counts(self):
        # The kept seven: Swamp, Plains, Sylvia Brightspear ({2}{W}); turn 2
        # draws Sol Ring. Turn 2: {B}{W} (2) cannot pay Sylvia; the Swamp
        # pays Sol Ring: {W}{C}{C} (3) can. Turn 1: {B}, no.
        stats = drawn_game(["Swamp", "Plains", "Sylvia Brightspear"], draws=[ATARKA, "Sol Ring"])
        self.assertEqual([stats["castable_spell_by_turn"][t] for t in (1, 2)], [0, 1])


class HeldInstantTests(unittest.TestCase):
    """The module casts the changelings that are permanents. It casts no
    instant or sorcery except its two land searches, so Nameless Inversion
    stays in the hand. Card texts: Nameless Inversion {1}{B}, "Kindred Instant — Shapeshifter",
    "Changeling (This card is every creature type.) Target creature gets
    +3/-3 and loses all creature types until end of turn."; a Dragon spell,
    so {B} after the Ur-Dragon's eminence, as Changeling Outcast ({B}, no
    generic mana to take off), a creature, is: each game is played with one,
    then with the other, on the same lands, unless the test says otherwise."""

    def test_a_held_instant_stays_in_the_hand(self):
        # Turn 1: Swamp (before the Plains by name), {B}, which pays either
        # card; turn 2: Plains; no third land. The Outcast is cast on turn 1:
        # a castable spell that turn, none left in the hand after it (Atarka,
        # {4}{R}{G}, never is). The Inversion is not cast: still in the hand
        # on turns 2 and 3, castable off the Swamp. A spell castable on turns
        # 1 to 3; changelings on the battlefield on turns 1 to 3.
        cases = {"Changeling Outcast": ([1, 0, 0], [1, 1, 1]),
                 "Nameless Inversion": ([1, 1, 1], [0, 0, 0])}
        got = {}
        for card in cases:
            stats = drawn_game(["Swamp", "Plains", card])
            got[card] = ([stats["castable_spell_by_turn"][t] for t in (1, 2, 3)],
                         [stats["changelings_by_turn"][t][0] for t in (1, 2, 3)])
        self.assertEqual(got, cases)

    def test_a_held_instant_does_not_ready_the_engine(self):
        # Nine lands by turn 9 (SpendableManaTests: Swamp, Plains, Plains,
        # Mountain, Island, Forest x2, the second Mountain on turn 8, the last
        # Forest on turn 9), every colour: the Ur-Dragon's nine mana is
        # payable on turn 9. The engine is ready then only with a changeling
        # on the battlefield: the Outcast, cast on turn 1, is; the Inversion
        # is in the hand. Mana, Ur-Dragon, engine, changelings on turn 9.
        cases = {"Changeling Outcast": ([9], 1, 1, [1]),
                 "Nameless Inversion": ([9], 1, 0, [0])}
        got = {}
        for card in cases:
            stats = drawn_game(SpendableManaTests.LANDS + [card],
                               draws=SpendableManaTests.LAND_DRAWS + ["Mountain"])
            got[card] = (turns(stats, 9), stats["ur_castable_by_turn"][9], stats["engine_ready_by_turn"][9],
                         stats["changelings_by_turn"][9])
        self.assertEqual(got, cases)

    def test_a_held_instant_is_not_an_elf_on_the_battlefield(self):
        # Priest of Titania {1}{G}, "Creature — Elf Druid": "{T}: Add {G} for
        # each Elf on the battlefield." Turn 1: Swamp, {B} (the Outcast is
        # cast). Turn 2: Forest; {B}{G} pay the Priest. Turn 3: no land; the
        # Swamp's {B}, the Forest's {G} and the Priest's {G} for each Elf: the
        # Priest and the Outcast (every creature type), 4 mana, 3 green; the
        # Priest alone beside an Inversion in the hand, 3 mana, 2 green.
        cases = {"Changeling Outcast": ([4], (0, 0, 1, 0, 3)),
                 "Nameless Inversion": ([3], (0, 0, 1, 0, 2))}
        got = {}
        for card in cases:
            stats = drawn_game(["Swamp", "Forest", "Priest of Titania", card])
            got[card] = (turns(stats, 3), colours(stats, 3))
        self.assertEqual(got, cases)

    def test_only_a_permanent_changeling_is_put_on_the_battlefield(self):
        # Made-up {B} changelings, one for each type line, off a turn-1 Swamp:
        # a permanent is on the battlefield at the end of the turn; an
        # instant or sorcery never is. A creature with an Adventure is a
        # creature card (its front half's type), so a permanent. The mana
        # cost is the front half's too: {B}, which the Swamp pays, never the
        # back half's {1}{G}. Turn 2 has no land and draws Atarka: the Swamp's
        # {B} has a castable spell only if the made-up card is still in the
        # hand, so not for a permanent, cast on turn 1. Changelings on the
        # battlefield on turn 1, a spell castable on turn 2.
        cases = {
            "Creature — Shapeshifter": (1, 0),
            "Kindred Artifact — Shapeshifter": (1, 0),
            "Kindred Enchantment — Shapeshifter": (1, 0),
            "Creature — Shapeshifter // Instant — Adventure": (1, 0),
            "Kindred Instant — Shapeshifter": (0, 1),
            "Kindred Sorcery — Shapeshifter": (0, 1),
        }
        got = {}
        for type_line in cases:
            probe = dict(METADATA, **{"Probe Changeling": {
                "type_line": type_line, "mana_cost": "{B} // {1}{G}" if "//" in type_line else "{B}", "cmc": 1.0,
                "oracle_text": "Changeling (This card is every creature type.)", "colors": ["B"]}})
            stats = pinned_game(["Swamp", "Probe Changeling"] + [ATARKA] * 5, [ATARKA] * 14, metadata=probe)
            got[type_line] = (stats["changelings_by_turn"][1][0], stats["castable_spell_by_turn"][2])
        self.assertEqual(got, cases)

    def test_firdoch_core_is_still_cast(self):
        # Firdoch Core {3}, "Kindred Artifact — Shapeshifter": {2} after
        # eminence. Turn 2: Swamp and Plains pay it: on the battlefield.
        stats = drawn_game(["Swamp", "Plains", "Firdoch Core"])
        self.assertEqual([stats["changelings_by_turn"][t][0] for t in (1, 2)], [0, 1])

    def test_a_held_instant_spends_no_mana(self):
        # The Inversion ({B}, cheaper than Firdoch Core's {2}) is drawn on
        # turn 2. Swamp and Plains, two mana, pay the Core that turn: one
        # changeling out. "{T}: Add one mana of any color.": turn 3, with no
        # land, has the Swamp, the Plains and the Core, 3 mana. Had the
        # Inversion taken the {B}, the Core would not be out on turn 2, and
        # turn 3 would have 2 mana.
        stats = drawn_game(["Swamp", "Plains", "Firdoch Core"], draws=[ATARKA, "Nameless Inversion"])
        self.assertEqual((stats["changelings_by_turn"][2], turns(stats, 3)), ([1], [3]))


class UrDragonCostReducerTests(unittest.TestCase):
    """The Ur-Dragon is checked at each point with the cost reducers on the
    battlefield at that point. Dragonlord's Servant ({1}{R}): "Dragon spells
    you cast cost {1} less to cast." Morophon, the Boundless ({7}), its type
    the module's Dragon: "Spells of the chosen type you cast cost
    {W}{U}{B}{R}{G} less to cast. This effect reduces only the amount of
    colored mana you pay." Morophon is a changeling, so a Dragon spell: the
    Ur-Dragon's eminence makes it {6}, {5} with the Servant out. The
    Ur-Dragon is a Dragon spell ({4}{W}{U}{B}{R}{G}; its eminence reduces
    only other Dragons): {3}{W}{U}{B}{R}{G} with the Servant, {4} with
    Morophon, {3} with both. Lands: as SpendableManaTests (eight lands,
    every colour, by turn 8; none after), or the boards each test names,
    from the deck's basics, Hallowed Fountain ({W} or {U}, untapped for 2
    life, ranked first) and Bonders' Enclave ({C}). No green on a board
    keeps the Ur-Dragon's own {G} unpayable until Morophon is out."""

    LANDS = SpendableManaTests.LANDS
    LAND_DRAWS = SpendableManaTests.LAND_DRAWS

    def test_dragonlord_s_servant_makes_the_ur_dragon_castable_with_eight_lands(self):
        # The Servant is cast on turn 4 (Swamp, Plains, Plains, Mountain: its
        # {R} from the Mountain). Turn 8: eight lands, every colour, pay
        # {3}{W}{U}{B}{R}{G}: castable on turn 8 (without the Servant it
        # needs nine mana, which no turn has).
        stats = drawn_game(self.LANDS + ["Dragonlord's Servant"], draws=self.LAND_DRAWS)
        self.assertEqual((turns(stats, 8, 9), stats["commander_castable_turn"],
                          [stats["ur_castable_by_turn"][t] for t in (7, 8, 9)]),
                         ([8, 8], [8], [0, 1, 1]))

    def test_dragonlord_s_servant_still_needs_every_colour(self):
        # The same with the Island left out and the second Mountain in its
        # place: eight lands (Swamp, Plains, Plains, Mountain, Mountain,
        # Forest x3), no blue. The Servant on turn 4; eight mana pay no
        # {3}{W}{U}{B}{R}{G} on any turn.
        stats = drawn_game(["Swamp", "Plains", "Plains", "Mountain", "Mountain", "Dragonlord's Servant"],
                           draws=self.LAND_DRAWS)
        self.assertEqual((turns(stats, 8), stats["commander_castable_turn"],
                          [stats["ur_castable_by_turn"][t] for t in (8, 9, 10)]),
                         ([8], [], [0, 0, 0]))

    def test_morophon_makes_the_ur_dragon_cost_four_from_the_point_after_it(self):
        # Morophon ({6} after eminence). Turn 6: six lands pay it; nothing is
        # left at the point after it. Turn 7: seven lands pay the Ur-Dragon's
        # {4} (its coloured mana reduced away): castable on turn 7 (without
        # Morophon it needs nine mana, which no turn has).
        stats = drawn_game(self.LANDS + ["Morophon, the Boundless"], draws=self.LAND_DRAWS)
        self.assertEqual((stats["commander_castable_turn"],
                          [stats["ur_castable_by_turn"][t] for t in (6, 7)]),
                         ([7], [0, 1]))

    # No green. The kept seven: Hallowed Fountain, Swamp, Plains, Plains,
    # Mountain, Sol Ring and a filler (five lands: six would be a
    # mulligan). Turn 1: the Fountain, Sol Ring off it. Turns 2 to 4: Swamp,
    # Plains, Plains; the second Mountain is drawn on turn 4, the Island on
    # turn 5: turns 5 to 7 Mountain, Mountain, Island.
    NO_GREEN = ["Hallowed Fountain", "Swamp", "Plains", "Plains", "Mountain", "Sol Ring"]

    def test_with_morophon_out_the_ur_dragon_is_payable_with_exactly_four(self):
        # (A) Bonders' Enclave drawn on turn 6 and played on turn 8, Morophon
        # drawn on turn 8: eight lands and Sol Ring, 10, no green (no
        # Ur-Dragon). Morophon's {6} leaves 4: the Ur-Dragon's {4} is payable
        # at that point. (B) No Enclave, Morophon drawn on turn 7: seven
        # lands and Sol Ring, 9; Morophon leaves 3: not payable on turn 7;
        # turn 8 (no land): 9 with Morophon out, payable.
        four = drawn_game(self.NO_GREEN, draws=[ATARKA] * 3 + ["Mountain", "Island", "Bonders' Enclave", ATARKA,
                                                              "Morophon, the Boundless"])
        three = drawn_game(self.NO_GREEN, draws=[ATARKA] * 3 + ["Mountain", "Island", ATARKA,
                                                               "Morophon, the Boundless"])
        self.assertEqual(((turns(four, 8), [four["ur_castable_by_turn"][t] for t in (7, 8)],
                           four["commander_castable_turn"]),
                          (turns(three, 7), [three["ur_castable_by_turn"][t] for t in (7, 8)],
                           three["commander_castable_turn"])),
                         (([10], [0, 1], [8]), ([9], [0, 1], [8])))

    def test_with_the_servant_and_morophon_out_the_ur_dragon_is_payable_with_exactly_three(self):
        # The kept seven: Swamp, Plains, Mountain, Island, Sol Ring,
        # Dragonlord's Servant and a filler; no green. Turn 1: Swamp, Sol
        # Ring. Turn 2: Plains (4, no red). Turn 3: Mountain; the Servant
        # ({1}{R}). The second Mountain is drawn on turn 4 and played then
        # (before the Island by name). (A) The second Plains drawn on turn 5,
        # Morophon on turn 6: turns 5 and 6 Plains and Island, six lands and
        # Sol Ring, 8; Morophon's {5} leaves 3: the Ur-Dragon's {3} is
        # payable on turn 6. (B) Morophon drawn on turn 5, no sixth land:
        # five lands and Sol Ring, 7; Morophon leaves 2: not payable on turn
        # 5; turn 6 (no land): 7 with both out, payable.
        seven = ["Swamp", "Plains", "Mountain", "Island", "Sol Ring", "Dragonlord's Servant"]
        three = drawn_game(seven, draws=[ATARKA] * 3 + ["Mountain", "Plains", "Morophon, the Boundless"])
        two = drawn_game(seven, draws=[ATARKA] * 3 + ["Mountain", "Morophon, the Boundless"])
        self.assertEqual(((turns(three, 6), [three["ur_castable_by_turn"][t] for t in (5, 6)],
                           three["commander_castable_turn"]),
                          (turns(two, 5), [two["ur_castable_by_turn"][t] for t in (5, 6)],
                           two["commander_castable_turn"])),
                         (([8], [0, 1], [6]), ([7], [0, 1], [6])))


class OnePoolTests(unittest.TestCase):
    """Legal casts (spendable-mana plan, stage 2): the turn's plays (rocks,
    ramp, mana creatures, cost reducers, changelings) are paid from one pool,
    so mana spent on one card does not pay for another, and a rock's or an
    untapped found land's mana joins that pool as it enters. Card texts:
    Sol Ring {1}, "{T}: Add {C}{C}."; Nature's Lore {1}{G}, "Search your
    library for a Forest card, put that card onto the battlefield" (a basic
    Forest enters untapped; Overgrown Tomb, a Swamp Forest, enters untapped
    for 2 life, which the module pays); Priest of Titania {1}{G}, "{T}: Add
    {G} for each Elf on the battlefield.", from the turn after it enters;
    Realmwalker {2}{G} and Changeling Outcast {B}, changelings, so Dragon
    spells, which the Ur-Dragon's eminence makes cost {1} less ({1}{G} and
    {B}); Forest {G}, Plains {W}. The turn's record is its highest point
    (stage 3): after the land drop, or after a card, from what is left."""

    def test_mana_spent_on_a_rock_does_not_pay_for_a_ramp_spell(self):
        # Turn 1: the Forest pays Sol Ring; its {C}{C} cannot pay Nature's
        # Lore's {G}: {C}{C} after Sol Ring, 2. Turn 2: no land; the Forest
        # and Sol Ring, 3; {G}{C} pay Nature's Lore, which finds the
        # library's Forest: {C}{G}, 2. Had the Lore been cast on turn 1,
        # turn 2 would start at 4.
        stats = pinned_game(["Forest", "Sol Ring", "Nature's Lore"] + [FILLER] * 4,
                            ["Forest"] + [FILLER] * 12)
        self.assertEqual(turns(stats, 1, 2), [2, 3])

    def test_mana_spent_on_a_rock_does_not_pay_for_a_changeling(self):
        # Turn 1: the Forest pays Sol Ring; {C}{C} cannot pay Realmwalker's
        # {1}{G}: no changeling out. Turn 2: the Forest and a {C} pay it.
        stats = pinned_game(["Forest", "Sol Ring", "Realmwalker"] + [FILLER] * 4)
        self.assertEqual([stats["changelings_by_turn"][t][0] for t in (1, 2)], [0, 1])

    def test_mana_spent_on_a_mana_creature_does_not_pay_for_a_changeling(self):
        # Turn 1: Forest, {G}: neither card. Turn 2: the second Forest; {G}{G}
        # pay Priest of Titania, nothing is left for Realmwalker. Turn 3: no
        # land; the two Forests and the Priest (one Elf: {G}) pay it.
        stats = pinned_game(["Forest", "Forest", "Priest of Titania", "Realmwalker"] + [FILLER] * 3)
        self.assertEqual([stats["changelings_by_turn"][t][0] for t in (1, 2, 3)], [0, 0, 1])

    def test_mana_spent_on_a_cost_reducer_does_not_pay_for_a_changeling(self):
        # Dragonlord's Servant {1}{R}: "Dragon spells you cast cost {1} less
        # to cast." Turn 1: Mountain (ranked above the Forest by name), {R}:
        # neither card. Turn 2: the Forest; {R}{G} pay the Servant, nothing
        # is left for Realmwalker (now {G}). Turn 3: no land; the Forest's
        # {G} pays it.
        stats = pinned_game(["Forest", "Mountain", "Dragonlord's Servant", "Realmwalker"] + [FILLER] * 3)
        self.assertEqual([stats["changelings_by_turn"][t][0] for t in (1, 2, 3)], [0, 0, 1])

    def test_an_untapped_land_a_ramp_spell_finds_pays_for_the_next_card(self):
        # Turn 1: Plains (ranked above the Forest by name): {W}. Turn 2: the
        # Forest; {W}{G} pay Nature's Lore, which finds Overgrown Tomb,
        # untapped; its {B} pays Changeling Outcast.
        stats = pinned_game(["Forest", "Plains", "Nature's Lore", "Changeling Outcast"] + [FILLER] * 3,
                            ["Overgrown Tomb"] + [FILLER] * 12)
        self.assertEqual([stats["changelings_by_turn"][t][0] for t in (1, 2)], [0, 1])


if __name__ == "__main__":
    unittest.main()
