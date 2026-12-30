"""scripts/mana_simulation_hidden_legion.py through its public functions.

Expected values are read off the card texts in data/card-metadata.json
(2026-12-21) and the module's own choices, which its declaration and the shared
engine state (scripts/mana_engine_lib.py: LandPlace): which land it plays
first (one with mana that turn: untapped, and with something to make it from;
then the most colours that no land out makes, then the most colours, then the
most kinds of mana, {C} one of them, ties by the later name; Reflecting Pool by
what it would copy from the lands out),
which land a fetch finds (the same order, but of lands that bring as many new
colours one that costs no life first), and which Forest-typed land Three Visits
and Nature's Lore find (the same order). Each game runs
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
DECK = json.loads((ROOT / "data" / "commanders" / "hidden-legion" / "deck.json").read_text())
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
        # is a type. With no other land out it goes after a Swamp, Bonders'
        # Enclave and even Path of Ancestry, which enters tapped.
        cases = {
            # Swamp on turn 1; the Pool on turn 2 copies {B}.
            "beside a Swamp": (["Reflecting Pool", "Swamp"], [1, 2], (0, 0, 2, 0, 0)),
            # Path of Ancestry ("This land enters tapped. {T}: Add one mana of
            # any color in your commander's color identity.") on turn 1,
            # tapped; the Pool on turn 2 copies its five colours.
            "beside Path of Ancestry": (["Reflecting Pool", "Path of Ancestry"], [0, 2], (2, 2, 2, 2, 2)),
            # Bonders' Enclave: "{T}: Add {C}."; the Pool copies {C}.
            "beside Bonders' Enclave": (["Reflecting Pool", "Bonders' Enclave"], [1, 2], (0, 0, 0, 0, 0)),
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
        # nothing: a Swamp ("{T}: Add {B}.") is the turn-1 land drop (one
        # mana), the Pool comes down on turn 2 and copies {B} (two black mana).
        stats = pinned_game(["Reflecting Pool", "Swamp"] + [FILLER] * 5)
        self.assertEqual((turns(stats, 1, 2), colours(stats, 2)), ([1, 2], (0, 0, 2, 0, 0)))

    def test_a_fetch_ranks_its_finds_by_what_the_reflecting_pool_really_makes(self):
        # Turn 1 Swamp, turn 2 Reflecting Pool (it copies {B}), turn 3 Flooded
        # Strand is drawn and played: the board makes B only, so Hallowed
        # Fountain (W, U: two colours the board lacks) goes before the Island,
        # which costs no life. (Were the Pool of every colour, the Island.)
        # Turn 3: the Swamp's {B}, {W} or {U}, and the Pool's one of the three.
        rest = ["Island", "Hallowed Fountain"] + [FILLER] * 8 + ["Flooded Strand", FILLER, FILLER]
        stats = pinned_game(["Swamp", "Reflecting Pool"] + [FILLER] * 5, rest)
        self.assertEqual((turns(stats, 1, 2, 3), colours(stats, 3)), ([1, 2, 3], (2, 2, 2, 0, 0)))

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
        # Turn 1: Forest (Indatha Triome enters tapped) and Sol Ring off it.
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
        # Bonders' Enclave: "{T}: Add {C}." Swamp first, then the
        # Enclave: two mana on turn 2, one of them black.
        stats = pinned_game(["Bonders' Enclave", "Swamp"] + [FILLER] * 5)
        self.assertEqual((turns(stats, 1, 2), colours(stats, 2)), ([1, 2], (0, 0, 1, 0, 0)))

    def test_a_fetch_land_goes_as_the_land_it_finds_by_its_own_name(self):
        # A fetch land and another land in the kept seven; the library's one
        # land is an Island (Flooded Strand: "a Plains or Island card"; Fabled
        # Passage: "a basic land card ... onto the battlefield tapped", fewer
        # than four lands out). The Strand's {U}: before Boseiju, {G}, by name,
        # after a Swamp, and after Watery Grave, of two colours. The Passage's,
        # tapped: after the Swamp. Turn 1's (W, U, B, R, G), and the mana of
        # turns 1 and 2.
        for fetch, other, turn_one, mana in (
                ("Flooded Strand", "Boseiju, Who Endures", (0, 1, 0, 0, 0), [1, 2]),
                ("Flooded Strand", "Swamp", (0, 0, 1, 0, 0), [1, 2]),
                ("Flooded Strand", "Watery Grave", (0, 1, 1, 0, 0), [1, 2]),
                ("Fabled Passage", "Swamp", (0, 0, 1, 0, 0), [1, 1])):
            with self.subTest(fetch=fetch, other=other):
                stats = pinned_game([fetch, other] + [FILLER] * 5, ["Island"] + [FILLER] * 12)
                self.assertEqual((colours(stats, 1), turns(stats, 1, 2)), (turn_one, mana))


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


# {5}{R}{G}, a Dragon: {4}{R}{G} after the eminence, less with a cost reducer
# out. A filler, neither a mana card nor a changeling: the module never casts it,
# so it changes no mana and no count of changelings. A game whose mana pays for
# it (from T4, with the Elf counters) has a castable spell from then on; none
# here reads that figure on such a turn.
ATARKA = "Atarka, World Render"


def drawn_game(seven, draws=(), bottom=(), metadata=METADATA):
    """pinned_game with ``seven`` padded with Atarka as the opening hand,
    ``draws`` drawn on turns 1, 2, ... in that order, Atarka after them, and
    ``bottom`` at the library's bottom, never drawn."""
    return pinned_game(list(seven) + [ATARKA] * (7 - len(seven)),
                       list(bottom) + [ATARKA] * (14 - len(draws)) + list(reversed(draws)), metadata)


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
    Changeling Outcast {B}, changeling (a Dragon: {B} after eminence); basics
    one mana of their colour.
    Equal land-drop ranks go by name, last name first: Swamp, Plains,
    Mountain, Island, Forest. Generic takes {C}, then mana of one
    colour in the order W, U, B, R, G, then wider mana. The deck's basics: one
    Swamp, two Plains, two Mountains, one Island, three Forests."""

    # Five lands in the seven, three Forests drawn on turns 5 to 7: eight lands
    # by turn 8, played Swamp, Plains, Mountain, Island, Forest, Plains, Forest
    # x2; every colour, the Swamp the only black.
    LANDS = ["Swamp", "Plains", "Plains", "Mountain", "Island"]
    LAND_DRAWS = [ATARKA] * 4 + ["Forest"] * 3

    def test_lands_that_pay_for_a_signet_do_not_also_cast_the_ur_dragon(self):
        # Turn 8: eight lands, one short of nine; Arcane Signet drawn, paid
        # with the two Plains: six lands and the Signet's one, 7. The
        # Ur-Dragon is castable at neither point (old reading: eight lands
        # and the Signet, 9); the total is 8. Turn 9 (no land left): eight
        # lands and the Signet, 9 with every colour: castable.
        stats = drawn_game(self.LANDS, draws=self.LAND_DRAWS + ["Arcane Signet"])
        self.assertEqual((turns(stats, 8, 9), stats["commander_castable_turn"],
                          [stats["ur_castable_by_turn"][t] for t in (8, 9)]),
                         ([8, 9], [9], [0, 1]))

    def test_sol_ring_cast_off_one_land_casts_the_ur_dragon_that_turn(self):
        # The kept seven: Plains, Plains, Mountain, Island, Forest, Changeling
        # Outcast; the Swamp is drawn on turn 5, Forests on turns 6 and 7, Sol
        # Ring on turn 8. Lands: Plains, Mountain, Island, Forest, the Swamp
        # (turn 5, it pays the Outcast), Plains, Forest x2. Turn 8: eight lands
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
        # Nine lands by turn 9 (SpendableManaTests: Swamp, Plains, Mountain,
        # Island, Forest, Plains, Forest, the second Mountain on turn 8, the
        # last Forest on turn 9), every colour: the Ur-Dragon's nine mana is
        # payable on turn 9. The engine is ready then only with a changeling on
        # the battlefield: the Outcast, cast on turn 1, is; the Inversion is in
        # the hand. Mana, Ur-Dragon, engine, changelings on turn 9.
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
        # The Servant is cast on turn 3 (Swamp, Plains, Mountain: its {R} from
        # the Mountain). Turn 8: eight lands, every colour, pay
        # {3}{W}{U}{B}{R}{G}: castable on turn 8 (without the Servant it needs
        # nine mana, which no turn has).
        stats = drawn_game(self.LANDS + ["Dragonlord's Servant"], draws=self.LAND_DRAWS)
        self.assertEqual((turns(stats, 8, 9), stats["commander_castable_turn"],
                          [stats["ur_castable_by_turn"][t] for t in (7, 8, 9)]),
                         ([8, 8], [8], [0, 1, 1]))

    def test_dragonlord_s_servant_still_needs_every_colour(self):
        # The same with the Island left out and the second Mountain in its
        # place: eight lands (Swamp, Plains, Plains, Mountain, Mountain, Forest
        # x3), no blue. The Servant on turn 3; eight mana pay no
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
        # Dragonlord's Servant and a filler; no green. Turn 1: Swamp, Sol Ring.
        # Turn 2: Plains (4, no red). Turn 3: Mountain; the Servant ({1}{R}).
        # The second Mountain is drawn on turn 4; the Island, whose {U} is
        # missing, goes before it. (A) The second Plains drawn on turn 5,
        # Morophon on turn 6: turns 5 and 6 Plains and Mountain, six lands and
        # Sol Ring, 8; Morophon's {5} leaves 3: the Ur-Dragon's {3} is payable
        # on turn 6. (B) Morophon drawn on turn 5, no sixth land: five lands
        # and Sol Ring, 7; Morophon leaves 2: not payable on turn 5; turn 6 (no
        # land): 7 with both out, payable.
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


def by_turn(stats, key, last):
    """A figure of the one game on turns 1 to ``last``."""
    return [stats[key][t][0] if isinstance(stats[key][t], list) else stats[key][t] for t in range(1, last + 1)]


def probe(card, **fields):
    """The card data with ``fields`` of ``card`` made up."""
    return {**METADATA, card: {"cmc": 2, "colors": [], "oracle_text": "", **METADATA.get(card, {}), **fields}}


CHANGELING = "Changeling (This card is every creature type.)"


class FetchTests(unittest.TestCase):
    """A fetch land is sacrificed as it is played. Flooded Strand: "Search
    your library for a Plains or Island card, put it onto the battlefield";
    Fabled Passage: "Search your library for a basic land card, put it onto
    the battlefield tapped, then shuffle. Then if you control four or more
    lands, untap that land." Which land it takes is the module's choice:
    one that enters untapped, then the most colours the board lacks, then one
    that costs no life, then the most colours, then the later name. Hallowed
    Fountain (Plains Island), Watery Grave (Island Swamp), Steam Vents (Island
    Mountain) and Overgrown Tomb (Swamp Forest) enter untapped for 2 life;
    Raugrin Triome (Island Mountain Plains) enters tapped."""

    def test_fabled_passages_land_untaps_from_four_lands(self):
        # The Passage is played on the turn it is drawn, after two or three
        # Swamps; it finds the Island. Four lands with it: untapped, 4 mana on
        # T4 (3 if tapped). Three: tapped, 2 on T3 (3 if untapped) and 3 on T4.
        for swamps, mana in ((3, [1, 2, 3, 4, 4]), (2, [1, 2, 2, 3, 3])):
            with self.subTest(swamps=swamps):
                stats = drawn_game(["Swamp"] * swamps, draws=[ATARKA] * swamps + ["Fabled Passage"], bottom=["Island"])
                self.assertEqual(by_turn(stats, "mana_by_turn", 5), mana)

    def test_a_fetch_land_finds_only_the_lands_its_text_names(self):
        # T1 the fetch land, T2 Bonders' Enclave, drawn. The library's one
        # other land is found, untapped by the Strand (1, 2) and tapped by the
        # Passage (0, 2), or it is not and the fetch land is gone (0, 1).
        found = {}
        for fetch in ("Flooded Strand", "Fabled Passage"):
            for land in ("Plains", "Island", "Swamp", "Mountain", "Forest", "Hallowed Fountain", "Overgrown Tomb"):
                found.setdefault(fetch, {})[land] = by_turn(
                    drawn_game([fetch], [ATARKA, "Bonders' Enclave"], [land]), "mana_by_turn", 2)
        none = [0, 1]
        self.assertEqual(found, {
            "Flooded Strand": {"Plains": [1, 2], "Island": [1, 2], "Swamp": none, "Mountain": none, "Forest": none,
                               "Hallowed Fountain": [1, 2], "Overgrown Tomb": none},
            "Fabled Passage": {"Plains": [0, 2], "Island": [0, 2], "Swamp": [0, 2], "Mountain": [0, 2],
                               "Forest": [0, 2], "Hallowed Fountain": none, "Overgrown Tomb": none}})

    def test_with_as_many_new_colours_it_takes_the_land_that_enters_untapped(self):
        # T1 a Mountain, T2 the Strand drawn. Of {W}, {U} and {R} the board
        # lacks {W} and {U}: both lands add two colours. The Fountain, though
        # it makes fewer in all, enters untapped: 2 mana on T2 (the Triome: 1).
        for bottom in (["Raugrin Triome", "Hallowed Fountain"], ["Hallowed Fountain", "Raugrin Triome"]):
            with self.subTest(bottom=bottom):
                stats = drawn_game(["Mountain", "Mountain"], draws=[ATARKA, "Flooded Strand"], bottom=bottom)
                self.assertEqual(by_turn(stats, "mana_by_turn", 3), [1, 2, 3])

    def test_of_lands_that_bring_as_many_colours_one_that_costs_no_life(self):
        # T1 a Mountain, T2 the Strand drawn: the Island and Steam Vents both
        # add {U} alone and enter untapped: the Island ({R} 1 on T2; the Vents:
        # 2). On an empty board the Vents add {R} too, and are found.
        for bottom in (["Island", "Steam Vents"], ["Steam Vents", "Island"]):
            with self.subTest(bottom=bottom):
                stats = drawn_game(["Mountain", "Mountain"], draws=[ATARKA, "Flooded Strand"], bottom=bottom)
                self.assertEqual((by_turn(stats, "mana_by_turn", 2), by_turn(stats, "r_by_turn", 2)), ([1, 2], [1, 1]))
                self.assertEqual(colours(drawn_game(["Flooded Strand"], bottom=bottom), 1), (0, 1, 0, 1, 0))

    def test_among_equals_it_takes_the_later_name(self):
        # T1 the Strand, on an empty board: the Grave and the Fountain add two
        # colours each, untapped, for 2 life. T1's (W, U, B, R, G).
        for bottom in (["Watery Grave", "Hallowed Fountain"], ["Hallowed Fountain", "Watery Grave"]):
            with self.subTest(bottom=bottom):
                self.assertEqual(colours(drawn_game(["Flooded Strand"], bottom=bottom), 1), (0, 1, 1, 0, 0))

    def test_a_fetch_land_with_nothing_to_find_leaves_the_battlefield(self):
        # T1 the Strand: no Plains or Island in the library. T2, T3 Swamps. T4
        # the Passage finds the Forest, the third land: tapped, 2 mana (3 if
        # the Strand had stayed, the first of four). T5: 3.
        stats = drawn_game(["Flooded Strand"], [ATARKA, "Swamp", "Swamp", "Fabled Passage"], ["Forest"])
        self.assertEqual((by_turn(stats, "mana_by_turn", 5), stats["tapped_land_turns"]),
                         ([0, 1, 2, 2, 3], {1: 0, 2: 0}))

    def test_the_land_a_fetch_land_finds_leaves_the_library(self):
        # One Plains in the library. T1 the Strand takes it (the Passage's
        # would enter tapped); T2 the Passage finds nothing; T3, no land: the
        # one Plains. (Still in the library: the Passage's tapped find makes
        # 2.)
        stats = drawn_game(["Flooded Strand", "Fabled Passage"], bottom=["Plains"])
        self.assertEqual(by_turn(stats, "mana_by_turn", 3), [1, 1, 1])

    def test_the_land_a_fetch_land_finds_is_the_turns_land_drop(self):
        # T1 the fetch land, its find tapped or not; T2 Bonders' Enclave,
        # drawn, untapped.
        for fetch, land, tapped in (("Fabled Passage", "Island", 1), ("Flooded Strand", "Raugrin Triome", 1),
                                    ("Flooded Strand", "Hallowed Fountain", 0)):
            with self.subTest(fetch=fetch, land=land):
                stats = drawn_game([fetch], [ATARKA, "Bonders' Enclave"], [land])
                self.assertEqual(stats["tapped_land_turns"], {1: tapped, 2: 0})


class ReflectingPoolTests(unittest.TestCase):
    """"{T}: Add one mana of any type that a land you control could produce."
    Swamp {B}, Forest {G}, Bonders' Enclave {C}, Watery Grave {U} or {B},
    Steam Vents {U} or {R}, Stomping Ground {R} or {G}, Plains {W}."""

    def test_its_place_in_the_land_drop_is_that_of_the_colours_it_would_make(self):
        # T1 Watery Grave; the Pool then makes {U} or {B}, no new colour. T2:
        # after Steam Vents, drawn, for its {R}; before a Swamp, of one colour.
        # T3, the Vents out, three colours: before Blood Crypt, of two; after
        # Flooded Strand, whose Plains brings {W}. Lands out as (W, U, B, R, G)
        # on the last turn.
        for draws, want in (([ATARKA, "Steam Vents"], (0, 2, 1, 1, 0)), ([ATARKA, "Swamp"], (0, 2, 2, 0, 0)),
                            ([ATARKA, "Steam Vents", "Blood Crypt"], (0, 3, 2, 2, 0)),
                            ([ATARKA, "Steam Vents", "Flooded Strand"], (1, 2, 1, 1, 0))):
            with self.subTest(draws=draws):
                stats = drawn_game(["Watery Grave", "Reflecting Pool"], draws, ["Plains"])
                self.assertEqual(colours(stats, len(draws)), want)

    def test_a_pool_copies_no_other_pool(self):
        # Beside another Pool alone it makes nothing: no Sol Ring. Beside a
        # Swamp each of two makes {B}.
        alone = drawn_game(["Reflecting Pool"] * 2 + ["Sol Ring"])
        beside = drawn_game(["Reflecting Pool"] * 2 + ["Swamp"])
        self.assertEqual((by_turn(alone, "mana_by_turn", 3), by_turn(beside, "mana_by_turn", 3), colours(beside, 3)),
                         ([0, 0, 0], [1, 2, 3], (0, 0, 3, 0, 0)))

    def test_beside_a_coloured_and_a_colourless_land_it_makes_the_colour(self):
        # Made-up costs: the Priest of Titania {2}, Elvish Archdruid {3}, the
        # Outcast {G}. T1 Swamp, T2 the Pool: both pay the Priest. T3 the
        # Enclave: {B}{B}{C} and the Priest's {G}. The Archdruid takes {C},
        # {B} and {B}, and {G} pays the Outcast that turn. (The Pool read as
        # {B} or {C}, wider than {G}: {G} is spent and the Outcast waits for
        # T4.) T4, no land: three lands, and three Elves for each of the two.
        metadata = {**METADATA, **{name: {**METADATA[name], "mana_cost": cost} for name, cost in (
            ("Priest of Titania", "{2}"), ("Elvish Archdruid", "{3}"), ("Changeling Outcast", "{G}"))}}
        stats = drawn_game(["Swamp", "Reflecting Pool", "Bonders' Enclave", "Priest of Titania", "Elvish Archdruid",
                            "Changeling Outcast"], metadata=metadata)
        self.assertEqual((by_turn(stats, "mana_by_turn", 4), by_turn(stats, "changelings_by_turn", 4)),
                         ([1, 2, 4, 9], [0, 0, 1, 1]))

    def test_a_land_found_later_in_the_turn_adds_nothing_to_it_that_turn(self):
        # A floor. T1 Swamp, T2 the Pool ({B}), T3 the Forest: it pays Three
        # Visits' {G}, the Swamp its {1}. Stomping Ground is found: its {R} is
        # the turn's one, though the Pool, unspent, could copy it. T4: two.
        stats = drawn_game(["Swamp", "Reflecting Pool", "Three Visits"], [ATARKA, ATARKA, "Forest"],
                           ["Stomping Ground"])
        self.assertEqual((by_turn(stats, "mana_by_turn", 4), by_turn(stats, "r_by_turn", 4)),
                         ([1, 2, 3, 4], [0, 0, 1, 2]))


class CavernTests(unittest.TestCase):
    """Cavern of Souls: "As this land enters, choose a creature type. / {T}: Add
    {C}. / {T}: Add one mana of any color. Spend this mana only to cast a
    creature spell of the chosen type". The type is Dragon, The Ur-Dragon's:
    any colour for him, for a Dragon creature and for a creature with
    changeling ("This card is every creature type"), {C} for any other spell.
    It is the first land played here. His eminence takes {1} off the Dragon
    spells, the changelings among them. The Atarkas around the hand, {4}{R}{G}
    so, are castable in the Ur-Dragon's game alone, from its six mana of T4 on;
    that test reads no figure of castable spells."""

    def test_its_colour_pays_a_dragon_creature_spell_and_no_other(self):
        # T1 Cavern, T2 Island, T3 no land: {U}, and any colour for a Dragon
        # creature, else {C}. A creature with changeling is cast, and castable
        # on that turn alone; the others stay in the hand.
        for spell, castable, out in (
                ("Changeling Outcast", [1, 0, 0], [1, 1, 1]),   # changeling creature, {B}
                ("Realmwalker", [0, 1, 0], [0, 1, 1]),          # changeling creature, {2}{G}, here {1}{G}
                ("Mirror Entity", [0, 1, 0], [0, 1, 1]),        # changeling creature, {2}{W}, here {1}{W}
                ("Nameless Inversion", [0, 0, 0], [0, 0, 0]),   # changeling instant, {1}{B}, here {B}
                ("Hatchery Sliver", [0, 0, 0], [0, 0, 0]),      # Sliver creature, {1}{G}
                ("Counterspell", [0, 0, 0], [0, 0, 0]),         # instant, {U}{U}
                ("Dragon Tempest", [0, 0, 0], [0, 0, 0])):      # enchantment, {1}{R}
            with self.subTest(spell=spell):
                stats = drawn_game(["Cavern of Souls", "Island", spell])
                self.assertEqual((by_turn(stats, "castable_spell_by_turn", 3),
                                  by_turn(stats, "changelings_by_turn", 3)), (castable, out))

    def test_its_colour_pays_a_dragon_by_its_type_line(self):
        # T1: the Cavern's {C} pays Sol Ring. T2 Plains, T3 the third land:
        # {W}{C}{C}, that land's colour and the Cavern's, which is the second
        # {R} of Lathliss {4}{R}{R}, a Dragon creature, here {3}{R}{R}, but not
        # the second {U} of Kindred Discovery {3}{U}{U}, an enchantment.
        for spell, land, castable in (("Lathliss, Dragon Queen", "Mountain", 1), ("Kindred Discovery", "Island", 0)):
            with self.subTest(spell=spell):
                stats = drawn_game(["Cavern of Souls", "Plains", land, "Sol Ring", spell])
                self.assertEqual((by_turn(stats, "mana_by_turn", 3), stats["castable_spell_by_turn"][3]),
                                 ([2, 4, 5], castable))

    def test_it_pays_no_green_for_another_mana_card(self):
        # T1 Cavern, T2 Island: {U} and {C} pay no {1}{G}, for a Sliver, an
        # Elf or a sorcery (its Forest in the library). T3 and T4, no land: 2.
        # (Cast on T2: 3 on T3.)
        for card in ("Manaweft Sliver", "Priest of Titania", "Nature's Lore"):
            with self.subTest(card=card):
                stats = drawn_game(["Cavern of Souls", "Island", card], bottom=["Forest"])
                self.assertEqual((by_turn(stats, "mana_by_turn", 4), by_turn(stats, "castable_spell_by_turn", 4)),
                                 ([1, 2, 2, 2], [0, 0, 0, 0]))

    def test_it_pays_the_ur_dragon_and_the_colour_figures_count_it(self):
        # T1: the Cavern, one mana that counts for each colour, pays Sol Ring.
        # One of each basic but the Swamp by T5, Forests on T6 and T7. T6: six
        # lands and {C}{C}, 8. T7: 9, the Cavern's the one {B}: The Ur-Dragon
        # {4}{W}{U}{B}{R}{G}.
        stats = drawn_game(["Cavern of Souls", "Plains", "Mountain", "Island", "Forest", "Sol Ring"],
                           draws=[ATARKA] * 5 + ["Forest"] * 2)
        self.assertEqual((colours(stats, 1), turns(stats, 6, 7), stats["commander_castable_turn"],
                          [stats["ur_castable_by_turn"][t] for t in (6, 7)]), ((1, 1, 1, 1, 1), [8, 9], [7], [0, 1]))

    def test_it_pays_generic_mana_before_a_land_of_one_colour(self):
        # T1 Cavern, T2 Forest: 2. Sol Ring drawn: the Cavern's {C} pays it,
        # {G}{C}{C}, 3, and {G} and a {C} pay Priest of Titania {1}{G}. T3, no
        # land: two lands, {C}{C} and the Priest's {G}, 5. (The Forest spent on
        # the Ring: no {G} for the Priest, 4 on T3.)
        stats = drawn_game(["Cavern of Souls", "Forest", "Priest of Titania"], draws=[ATARKA, "Sol Ring"])
        self.assertEqual(turns(stats, 1, 2, 3), [1, 3, 5])

    def test_a_reflecting_pool_beside_it_makes_any_colour_for_any_spell(self):
        # "{T}: Add one mana of any type that a land you control could
        # produce": the Cavern could produce any colour, and the Pool's own
        # mana has no restriction. T1 Cavern, T2 the Pool. Cyclonic Rift
        # {1}{U}, an instant: the Pool's {U} and the Cavern's {C}.
        # Counterspell {U}{U}: one {U} alone.
        for spell, castable in (("Cyclonic Rift", [0, 1]), ("Counterspell", [0, 0])):
            with self.subTest(spell=spell):
                stats = drawn_game(["Cavern of Souls", "Reflecting Pool", spell])
                self.assertEqual((by_turn(stats, "castable_spell_by_turn", 2), colours(stats, 2)),
                                 (castable, (2, 2, 2, 2, 2)))


class ManaCreatureTests(unittest.TestCase):
    """Priest of Titania {1}{G}, "Creature — Elf Druid", "{T}: Add {G} for
    each Elf on the battlefield."; Elvish Archdruid {1}{G}{G}, {G} "for each
    Elf you control"; Wirewood Channeler {3}{G}, as many of any one colour;
    Bloom Tender {1}{G}, "For each color among permanents you control, add one
    mana of that color." (the creature cards' here). Changelings are Elves:
    Realmwalker {2}{G} and Firdoch Core {3}, an artifact that makes one mana,
    cost {1} less (The Ur-Dragon's eminence). A mana creature makes mana from
    the turn after it is cast."""

    def test_an_elf_counter_counts_itself_and_the_changelings(self):
        # T3 (T4, T5) the creature's one mana joins the lands' and Realmwalker
        # is out by then; the turn after, it counts two. The Channeler's two
        # are of any one colour: {W} 2.
        cases = {   # the creature, its Forests: the mana of turns 1-6, {W} on turn 6
            ("Priest of Titania", 3): ([1, 2, 4, 5, 5, 5], 0),
            ("Elvish Archdruid", 3): ([1, 2, 3, 5, 5, 5], 0),
            ("Wirewood Channeler", 4): ([1, 2, 3, 4, 6, 6], 2)}
        got = {}
        for creature, forests in cases:
            stats = drawn_game(["Forest"] * forests + [creature, "Realmwalker"])
            got[creature, forests] = (by_turn(stats, "mana_by_turn", 6), stats["w_by_turn"][6][0])
        self.assertEqual(got, cases)

    def test_an_elf_counter_counts_an_artifact_changeling(self):
        # T2 the Priest, T3 four mana: the Core at {2}. T4, no land: three
        # Forests, the Core and the Priest's two, 6 (5 if only creatures
        # counted).
        stats = drawn_game(["Forest"] * 3 + ["Priest of Titania", "Firdoch Core"])
        self.assertEqual(by_turn(stats, "mana_by_turn", 4), [1, 2, 4, 6])

    def test_an_elf_counter_counts_elves_only(self):
        # T2 Manaweft Sliver (the Priest, at {2} too, comes after it by name),
        # T3, four mana, the counter. T4, no land: three Forests, the Sliver's
        # one mana and the counter's: one, or two beside a Sliver that is an
        # Elf too, made up.
        counters = ("Priest of Titania", "Elvish Archdruid", "Wirewood Channeler")
        cases = {(counter, type_line): mana for counter in counters
                 for type_line, mana in (("Creature — Sliver", 5), ("Creature — Sliver Druid", 5),
                                         ("Creature — Sliver Elf", 6))}
        got = {(counter, type_line): by_turn(drawn_game(["Forest"] * 3 + [counter, "Manaweft Sliver"],
                                                        metadata=probe("Manaweft Sliver", type_line=type_line)),
                                             "mana_by_turn", 4)[3] for counter, type_line in cases}
        self.assertEqual(got, cases)

    def test_an_elf_cast_later_in_the_turn_adds_nothing_that_turn(self):
        # A floor. T1 Mountain; T2 Forest: the Priest. T3: {R}, {G} and the
        # Priest's {G}, 3: Dragonlord's Servant ({1}{R}: Dragon spells cost
        # {1} less). T4, 3 mana: Three Tree Mascot drawn, a changeling: {2}
        # less eminence and the Servant, nothing: cast, and T4 stays at 3 (the
        # Priest does not count it). T5: {R}, {G} and the Priest's two, 4: the
        # Mascot turns one of them into another colour and adds none.
        stats = drawn_game(["Mountain", "Forest", "Priest of Titania", "Dragonlord's Servant"],
                           draws=[ATARKA] * 3 + ["Three Tree Mascot"])
        self.assertEqual((by_turn(stats, "mana_by_turn", 5), by_turn(stats, "changelings_by_turn", 5)),
                         ([1, 2, 3, 3, 4], [0, 0, 0, 1, 1]))

    def test_bloom_tender_counts_no_colour_of_a_card_that_is_no_creature(self):
        # T2 the Tender, T3 Firdoch Core, made blue here: an artifact, not a
        # creature. T4, no land: two Forests, the Core's one mana of any
        # colour and the Tender's {G}: 4, {U} once (5 and twice if counted).
        stats = drawn_game(["Forest", "Forest", "Bloom Tender", "Firdoch Core"],
                           metadata=probe("Firdoch Core", colors=["U"]))
        self.assertEqual((by_turn(stats, "mana_by_turn", 4), by_turn(stats, "u_by_turn", 4)),
                         ([1, 2, 3, 4], [0, 0, 1, 1]))

    def test_mana_creatures_are_cast_by_their_printed_cost(self):
        # T2, two Forests: the Priest and the Mascot drawn cost {2} each as
        # printed, and the Priest's name comes first; the Mascot, {1} after
        # eminence, waits for T3. T4, no land: two Forests and {G} for each
        # Elf, the Priest and the Mascot, 4.
        stats = drawn_game(["Forest", "Forest", "Priest of Titania"], draws=[ATARKA, "Three Tree Mascot"])
        self.assertEqual((by_turn(stats, "mana_by_turn", 4), by_turn(stats, "changelings_by_turn", 4)),
                         ([1, 2, 3, 4], [0, 0, 1, 1]))


class SliverAndMascotTests(unittest.TestCase):
    """Manaweft Sliver {1}{G}, "Creature — Sliver": "Sliver creatures you
    control have "{T}: Add one mana of any color."" Three Tree Mascot {2},
    "Artifact Creature — Shapeshifter": "Changeling (This card is every
    creature type.) / {1}: Add one mana of any color. Activate only once each
    turn." Every changeling creature is a Sliver: Changeling Outcast {B},
    Realmwalker {2}{G}; Firdoch Core {3}, a Kindred Artifact, is no creature.
    The Ur-Dragon's eminence takes {1} off the Mascot, Realmwalker and the
    Core. A creature taps from the turn after it is cast (CR 302.6); the
    Mascot's ability has no {T}. No land is
    drawn beyond the ones a game names."""

    def read(self, stats, last):
        """The mana of turns 1 to ``last``, and each turn's five colours."""
        return by_turn(stats, "mana_by_turn", last), [colours(stats, t) for t in range(1, last + 1)]

    def test_a_sliver_cast_before_it_taps_on_the_turn_it_is_cast(self):
        # T1 Swamp: the Outcast. T2 Forest: both lands pay the Sliver, and the
        # Outcast, out since T1, taps at once: one mana of any colour, the
        # turn's only {W}. The Sliver itself does not: {W} once. T3: {B}, {G}
        # and one of any colour from each of the two.
        stats = drawn_game(["Swamp", "Forest", "Changeling Outcast", "Manaweft Sliver"])
        self.assertEqual(self.read(stats, 3), ([1, 2, 4], [(0, 0, 1, 0, 0), (1, 1, 1, 1, 1), (2, 2, 3, 2, 3)]))

    def test_a_sliver_cast_after_it_taps_from_the_next_turn(self):
        # T2 the Sliver. T3: three Forests and its mana; two Forests pay
        # Realmwalker ({1}{G}), which leaves {G} and its mana: {W} once, so
        # Realmwalker makes none yet. T4, no land: three Forests and two.
        stats = drawn_game(["Forest"] * 3 + ["Manaweft Sliver", "Realmwalker"])
        self.assertEqual(self.read(stats, 4), (
            [1, 2, 4, 5], [(0, 0, 0, 0, 1), (0, 0, 0, 0, 2), (1, 1, 1, 1, 4), (2, 2, 2, 2, 5)]))

    def test_only_a_sliver_creature_is_given_the_tap(self):
        # T2 the Sliver, T3 the Core at {2}, a Sliver and no creature. T4, no
        # land: three Forests, the Sliver's mana and the Core's own one, 5 (6
        # were it given another). Dragonlord's Servant ({1}{R}), T3, is a
        # creature, a Goblin Shaman, and no Sliver. T4, no land: {R}, {G} and
        # the Sliver's, 3.
        core = drawn_game(["Forest"] * 3 + ["Manaweft Sliver", "Firdoch Core"])
        servant = drawn_game(["Mountain", "Forest", "Manaweft Sliver", "Dragonlord's Servant"])
        self.assertEqual((by_turn(core, "mana_by_turn", 4), by_turn(servant, "mana_by_turn", 4)),
                         ([1, 2, 4, 5], [1, 2, 3, 3]))

    def test_the_mascot_turns_a_lands_mana_into_any_colour_once_a_turn(self):
        # T1 Forest: the Mascot, which leaves nothing to pay {1}. T2: two
        # Forests: 2 mana, never 3, one of them of any colour. T3: 3, and
        # still one: once a turn.
        stats = drawn_game(["Forest"] * 3 + ["Three Tree Mascot"])
        self.assertEqual(self.read(stats, 3), ([1, 2, 3], [(0, 0, 0, 0, 1), (1, 1, 1, 1, 2), (1, 1, 1, 1, 3)]))

    def test_the_mascot_converts_on_the_turn_it_is_cast(self):
        # No {T}, so no summoning sickness. Drawn on T2: one Forest pays it,
        # the other its {1}: {W} on T2.
        stats = drawn_game(["Forest"] * 2, draws=[ATARKA, "Three Tree Mascot"])
        self.assertEqual(self.read(stats, 2), ([1, 2], [(0, 0, 0, 0, 1), (1, 1, 1, 1, 2)]))

    def test_the_mascots_mana_casts_a_card(self):
        # T1 Forest: the Mascot. T2: two Forests, one turned into the {B} of
        # Changeling Outcast: two changelings out.
        stats = drawn_game(["Forest"] * 2 + ["Three Tree Mascot", "Changeling Outcast"])
        self.assertEqual(by_turn(stats, "changelings_by_turn", 2), [1, 2])

    def test_the_mascot_converts_for_one_of_the_cards_of_a_turn(self):
        # T1 Plains: the Mascot at {1}. T2: {W}{W}, one of them turned into the
        # {G} of Priest of Titania ({1}{G}). T3, no land: {W}{W} and her
        # {G}{G}, two Elves, 4. Changeling Outcast ({B}) and Taurean Mauler
        # ({1}{R} after the eminence) each want a colour that only the Mascot
        # makes, and 4 pay for both: one of the two is cast. T4, no land: 5
        # with a third Elf, and the other is cast.
        stats = drawn_game(["Plains"] * 2 + ["Three Tree Mascot", "Priest of Titania", "Changeling Outcast",
                                             "Taurean Mauler"])
        self.assertEqual((by_turn(stats, "mana_by_turn", 4), by_turn(stats, "changelings_by_turn", 4)),
                         ([1, 2, 4, 5], [1, 1, 2, 3]))

    def test_the_mascots_mana_pays_for_a_spell_once(self):
        # Made-up spells of the hand off two Forests and the Mascot, T2: {W}{G}
        # is castable, {W}{W} is not (one use), and {W}{G}{G} is not: the mana
        # it makes is the one that paid {1}, which its own output cannot be.
        got = {cost: by_turn(drawn_game(["Forest"] * 2 + ["Three Tree Mascot", "Probe"], metadata=probe(
            "Probe", type_line="Sorcery", mana_cost=cost)), "castable_spell_by_turn", 2)[1]
               for cost in ("{W}{G}", "{W}{W}", "{W}{G}{G}")}
        self.assertEqual(got, {"{W}{G}": 1, "{W}{W}": 0, "{W}{G}{G}": 0})

    def test_a_creatures_mana_pays_for_the_mascots_ability(self):
        # Priest of Titania made up at {B}. T1 Swamp: the Priest. T2, no land:
        # {B} and her {G}, of which one pays the Mascot ({1}). T3: {B}, and
        # {G}{G} for two Elves. A made-up {W}{B}{G} is castable: the Swamp's
        # is the only {B}, so one of the Priest's two pays the {1} for {W}.
        # {W}{U}{B} is not.
        got = {}
        for cost in ("{W}{B}{G}", "{W}{U}{B}"):
            cards = probe("Probe", type_line="Sorcery", mana_cost=cost)
            cards["Priest of Titania"] = {**cards["Priest of Titania"], "mana_cost": "{B}", "cmc": 1}
            stats = drawn_game(["Swamp", "Priest of Titania", "Three Tree Mascot", "Probe"], metadata=cards)
            got[cost] = self.read(stats, 3)[0], colours(stats, 3), stats["castable_spell_by_turn"][3]
        self.assertEqual(got, {"{W}{B}{G}": ([1, 2, 3], (1, 1, 2, 1, 3), 1),
                               "{W}{U}{B}": ([1, 2, 3], (1, 1, 2, 1, 3), 0)})

    def test_beside_the_sliver_the_mascot_taps_and_converts(self):
        # T1 Forest: the Mascot. T2: two Forests pay the Sliver, and the
        # Mascot, a Sliver out since T1, taps for one mana of any colour. T3,
        # no land: {G}{G}, one of any colour from each, and one {G} turned
        # into any: 4, three of them {W}. A made-up {W}{W}{W}{G} is castable
        # on T3, {W}{W}{W}{W} is not.
        got = {}
        for cost in ("{W}{W}{W}{G}", "{W}{W}{W}{W}"):
            stats = drawn_game(["Forest"] * 2 + ["Three Tree Mascot", "Manaweft Sliver", "Probe"],
                               metadata=probe("Probe", type_line="Sorcery", mana_cost=cost))
            got[cost] = self.read(stats, 3), stats["castable_spell_by_turn"][3]
        mana = [1, 2, 4], [(0, 0, 0, 0, 1), (1, 1, 1, 1, 2), (3, 3, 3, 3, 4)]
        self.assertEqual(got, {"{W}{W}{W}{G}": (mana, 1), "{W}{W}{W}{W}": (mana, 0)})


class OneColourTests(unittest.TestCase):
    """Wirewood Channeler {3}{G}: "{T}: Add X mana of any one color, where X
    is the number of Elves on the battlefield." The total and each colour
    count all X; a cost is paid with one colour of them. Realmwalker {2}{G},
    Taurean Mauler {2}{R} and Changeling Outcast {B} are Elves; eminence
    takes {1} off the first two (the Outcast has no generic mana). Lands enter one a turn, the later name
    first but Command Tower before a basic. T4's four lands pay the Channeler
    unless a game says otherwise."""

    # Atarka with no cost, so never a castable spell: the filler of the games
    # that read "a spell castable".
    COSTLESS = probe(ATARKA, mana_cost="")

    def test_the_channeler_brings_the_ur_dragon_one_missing_colour_not_two(self):
        # Plains, Island, three Forests and an Island, one a turn; T3
        # Realmwalker at {1}{G}. Two Elves: two mana from T5 (7, 8, 9). T7,
        # {4}{W}{U}{B}{R}{G} with nine: a Plains drawn leaves {B} and {R} to
        # the Channeler, a Swamp {R} alone. A changeling is out.
        cases = {"Plains": ([1, 2, 3, 4, 7, 8, 9], [0] * 7, [0] * 7),
                 "Swamp": ([1, 2, 3, 4, 7, 8, 9], [0] * 6 + [1], [0] * 6 + [1])}
        got = {}
        for land in cases:
            stats = drawn_game(["Forest", "Forest", "Island", "Plains", "Forest", "Realmwalker", "Wirewood Channeler"],
                               draws=[ATARKA] * 5 + ["Island", land])
            got[land] = tuple(by_turn(stats, key, 7) for key in ("mana_by_turn", "ur_castable_by_turn",
                                                                 "engine_ready_by_turn"))
        self.assertEqual(got, cases)

    def test_beside_another_elf_counter_it_still_brings_one_colour(self):
        # Plains, Island, Forest, the land drawn on T4, Forest. T3 the Priest
        # of Titania {1}{G}; T4 five mana: the Channeler, the Priest's {G}
        # left. T5 five lands, {G}{G} and two of one colour: 9. With a Swamp
        # {R} alone is missing: payable, then Realmwalker is paid for. T6, no
        # land, three Elves: 5, 3 and 3: a changeling is out, ready. With an
        # Island {B} and {R} are missing on both turns.
        cases = {"Swamp": ([1, 2, 3, 5, 9, 11], [0, 0, 0, 0, 1, 1], [0, 0, 0, 0, 0, 1]),
                 "Island": ([1, 2, 3, 5, 9, 11], [0] * 6, [0] * 6)}
        got = {}
        for land in cases:
            stats = drawn_game(["Forest", "Forest", "Island", "Plains", "Priest of Titania", "Realmwalker",
                                "Wirewood Channeler"], draws=[ATARKA] * 3 + [land])
            got[land] = tuple(by_turn(stats, key, 6) for key in ("mana_by_turn", "ur_castable_by_turn",
                                                                 "engine_ready_by_turn"))
        self.assertEqual(got, cases)

    def test_what_is_left_after_a_coloured_symbol_is_of_that_colour(self):
        # Plains, Island, two Forests; T3 Realmwalker. T5, no land: six mana,
        # two of them the Channeler's. Dragonlord's Servant {1}{R}: her {R}
        # and the Plains. Island, two Forests and {R} are left. Changeling
        # Outcast {B} waits for T6 (four lands and two Elves: 6); Taurean
        # Mauler, {R} with the Servant out, is paid (T6 three Elves: 7).
        cases = {"Changeling Outcast": ([1, 2, 3, 4, 6, 6], [0, 0, 1, 1, 1, 2]),
                 "Taurean Mauler": ([1, 2, 3, 4, 6, 7], [0, 0, 1, 1, 2, 2])}
        got = {}
        for card in cases:
            stats = drawn_game(["Forest", "Forest", "Island", "Plains", "Dragonlord's Servant", "Realmwalker",
                                "Wirewood Channeler"], draws=[ATARKA] * 4 + [card])
            got[card] = (by_turn(stats, "mana_by_turn", 6), by_turn(stats, "changelings_by_turn", 6))
        self.assertEqual(got, cases)

    def test_its_colour_stays_open_until_a_coloured_symbol_takes_it(self):
        # Four Forests; T2 Realmwalker. T5, no land: {G}{G}{G}{G} and two of
        # one colour, and the Priest of Titania drawn, paid before the
        # changelings: at {1}{G} by two Forests, at a made-up {5} by the
        # Forests and one of the two. Either way {B} is left for Changeling
        # Outcast, the second changeling, the same turn.
        got = {}
        for cost in ("{1}{G}", "{5}"):
            stats = drawn_game(["Forest"] * 4 + ["Realmwalker", "Wirewood Channeler", "Changeling Outcast"],
                               draws=[ATARKA] * 4 + ["Priest of Titania"],
                               metadata=probe("Priest of Titania", mana_cost=cost))
            got[cost] = (by_turn(stats, "mana_by_turn", 5), by_turn(stats, "changelings_by_turn", 5))
        self.assertEqual(got, dict.fromkeys(got, ([1, 2, 3, 4, 6], [0, 1, 1, 1, 2])))

    def test_two_left_after_generic_mana_are_still_of_one_colour(self):
        # Four Forests; T2 Realmwalker. T5, no land: {G}{G}{G}{G} and two of
        # one colour, 6. The Priest of Titania drawn, {1}{G}, is paid by two
        # Forests; two Forests and the two are left. The Outcast's made-up
        # {W}{U} asks two colours of the two and waits; {W}{W} asks one: it
        # is the second changeling.
        cases = {"{W}{U}": ([1, 2, 3, 4, 6], [0, 1, 1, 1, 1]), "{W}{W}": ([1, 2, 3, 4, 6], [0, 1, 1, 1, 2])}
        got = {}
        for cost in cases:
            stats = drawn_game(["Forest"] * 4 + ["Realmwalker", "Wirewood Channeler", "Changeling Outcast"],
                               draws=[ATARKA] * 4 + ["Priest of Titania"],
                               metadata=probe("Changeling Outcast", mana_cost=cost))
            got[cost] = (by_turn(stats, "mana_by_turn", 5), by_turn(stats, "changelings_by_turn", 5))
        self.assertEqual(got, cases)

    def test_generic_mana_takes_it_before_a_later_source_of_any_colour(self):
        # Four Forests; T2 Firdoch Core at {2}, an Elf that makes one mana of
        # any colour from then on. T3 four mana: the Channeler. T4: four
        # Forests, the Core and two of one colour, and the Priest of Titania
        # drawn, a made-up {5}: the Forests and one of the two. The other and
        # the Core pay the Outcast's made-up {W}{U}, the second changeling
        # (two of one colour would not).
        metadata = {**probe("Priest of Titania", mana_cost="{5}"),
                    "Changeling Outcast": {**METADATA["Changeling Outcast"], "mana_cost": "{W}{U}"}}
        stats = drawn_game(["Forest"] * 4 + ["Firdoch Core", "Wirewood Channeler", "Changeling Outcast"],
                           draws=[ATARKA] * 3 + ["Priest of Titania"], metadata=metadata)
        self.assertEqual((by_turn(stats, "mana_by_turn", 4), by_turn(stats, "changelings_by_turn", 4)),
                         ([1, 2, 4, 7], [0, 1, 1, 2]))

    def test_each_colour_is_tried_for_a_cost_another_source_shares(self):
        # Command Tower and three Forests; T2 Realmwalker. T5, no land: the
        # Tower's one mana of any colour, {G}{G}{G} and two of one colour. The
        # one spell in the hand, made up: {W}{B}{B} is {W} from the Tower and
        # {B}{B}; {W}{U}{B} asks two colours of the two.
        cases = {"{W}{B}{B}": 1, "{W}{W}{B}": 1, "{U}{U}{B}": 1, "{W}{U}{B}": 0}
        self.assertEqual({cost: self.castable_on_turn_5(["Command Tower"] + ["Forest"] * 3, cost) for cost in cases},
                         cases)

    def test_it_pays_two_hybrid_symbols_with_one_colour(self):
        # Four Forests, whose {G} pays none of these symbols (made up: no
        # card of the deck has a hybrid symbol), and two mana of one colour.
        cases = {"{R/U}{R/W}": 1, "{R/U}{B/W}": 0, "{B/W}{R/W}": 1}
        self.assertEqual({cost: self.castable_on_turn_5(["Forest"] * 4, cost) for cost in cases}, cases)

    def test_a_spell_of_five_colours_needs_four_from_elsewhere(self):
        # Sliver Legion {W}{U}{B}{R}{G}, no changeling, the one spell in the
        # hand: Plains, Island, two Forests and two of one colour are six
        # mana. The lands make three of the colours and the Channeler one of
        # {B} and {R}.
        lands = ["Plains", "Island", "Forest", "Forest"]
        stats = drawn_game(lands + ["Realmwalker", "Wirewood Channeler", "Sliver Legion"], metadata=self.COSTLESS)
        self.assertEqual((by_turn(stats, "mana_by_turn", 5), stats["castable_spell_by_turn"][5]), ([1, 2, 3, 4, 6], 0))

    def castable_on_turn_5(self, lands, cost):
        """Whether T5 pays for an instant of a made-up cost, the one spell
        in the hand by then."""
        metadata = {**self.COSTLESS, FILLER: {**METADATA[FILLER], "mana_cost": cost}}
        stats = drawn_game(lands + ["Realmwalker", "Wirewood Channeler", FILLER], metadata=metadata)
        self.assertEqual((by_turn(stats, "mana_by_turn", 5), by_turn(stats, "changelings_by_turn", 5)),
                         ([1, 2, 3, 4, 6], [0, 1, 1, 1, 1]))
        return stats["castable_spell_by_turn"][5]

    def test_generic_mana_spent_first_can_cost_the_ur_dragon_a_colour(self):
        # A kept limit: generic mana is paid in one order, whatever is to be
        # paid next. Swamp, Plains, Mountain, Island, Forest; T5 the Priest
        # of Titania, T6 Elvish Archdruid, T7 (9 mana: the Ur-Dragon payable from the five lands
        # and four {G}) the Channeler. T8: five lands, {G}{G}{G} twice and
        # three of one colour, 14: payable, no changeling out. Then Taurean
        # Mauler at {1}{R}: the Mountain and the Plains, so {W} and {R} are
        # both missing and the engine is ready on T9 (four Elves: 17) only.
        # The cards allow T8: the Mountain and a {G} pay the Mauler.
        stats = drawn_game(["Swamp", "Plains", "Mountain", "Island", "Forest", "Priest of Titania",
                            "Elvish Archdruid"], draws=["Wirewood Channeler"] + [ATARKA] * 6 + ["Taurean Mauler"])
        self.assertEqual([by_turn(stats, key, 9) for key in ("mana_by_turn", "ur_castable_by_turn",
                                                             "engine_ready_by_turn")],
                         [[1, 2, 3, 4, 5, 6, 9, 14, 17], [0] * 6 + [1] * 3, [0] * 8 + [1]])

    def test_generic_mana_spent_first_can_take_a_land_of_any_colour(self):
        # The same limit. Command Tower, three Forests; T2 Realmwalker, T3
        # Taurean Mauler at {1}{R}. T5, no land: the four lands and three of
        # one colour. The Priest of Titania, a made-up {3}{G}, takes the
        # Forests and the Tower, which stands first; the Outcast's made-up
        # {W}{U} waits for T6 (four lands, four {G} and four of one colour:
        # 12). The cards allow T5: one of the three for the Priest's {3}.
        metadata = {**probe("Priest of Titania", mana_cost="{3}{G}"),
                    "Changeling Outcast": {**METADATA["Changeling Outcast"], "mana_cost": "{W}{U}"}}
        stats = drawn_game(["Command Tower"] + ["Forest"] * 3 + ["Realmwalker", "Wirewood Channeler",
                                                                 "Changeling Outcast"],
                           draws=[ATARKA] * 2 + ["Taurean Mauler", ATARKA, "Priest of Titania"], metadata=metadata)
        self.assertEqual((by_turn(stats, "mana_by_turn", 6), by_turn(stats, "changelings_by_turn", 6)),
                         ([1, 2, 3, 4, 7, 12], [0, 1, 2, 2, 2, 3]))


class DiscountTests(unittest.TestCase):
    """What a Dragon spell costs. The Ur-Dragon's eminence: "other Dragon
    spells you cast cost {1} less"; Dragonlord's Servant {1}{R}: "Dragon
    spells you cast cost {1} less"; Morophon, the Boundless {7} (its type the
    module's Dragon): "cost {W}{U}{B}{R}{G} less ... only the amount of
    colored mana". A changeling is a Dragon: Taurean Mauler {2}{R},
    Realmwalker {2}{G}, Graveshifter {3}{B}, Changeling Outcast {B}. Equal
    land-drop ranks go by name, last name first."""

    def changelings(self, *args, **kwargs):
        return drawn_game(*args, **kwargs)["changelings_by_turn"]

    def test_eminence_discounts_a_dragon_that_is_no_changeling(self):
        # Lathliss, Dragon Queen {4}{R}{R}, "Legendary Creature — Dragon": five
        # Mountains pay {3}{R}{R}. She is no changeling, so she stays in the
        # hand: castable on T6 too.
        stats = drawn_game(["Mountain"] * 5 + ["Lathliss, Dragon Queen"])
        self.assertEqual((by_turn(stats, "castable_spell_by_turn", 6), by_turn(stats, "changelings_by_turn", 6)),
                         ([0, 0, 0, 0, 1, 1], [0] * 6))

    def test_no_reducer_discounts_another_kind(self):
        # T2 the Servant, the turn's one castable spell. Sylvia Brightspear
        # {2}{W}, a Human Knight: two lands never pay her.
        stats = drawn_game(["Mountain", "Plains", "Dragonlord's Servant", "Sylvia Brightspear"])
        self.assertEqual(by_turn(stats, "castable_spell_by_turn", 4), [0, 1, 0, 0])
        # T6 six Swamps pay Morophon. The Priest, an Elf, keeps her {G}, which
        # no Swamp pays (at {1} she would be cast on T7: 8 mana on T8).
        stats = drawn_game(["Swamp"] * 5 + ["Morophon, the Boundless", "Priest of Titania"], draws=["Swamp"])
        self.assertEqual((by_turn(stats, "changelings_by_turn", 8), by_turn(stats, "mana_by_turn", 8)),
                         ([0, 0, 0, 0, 0, 1, 1, 1], [1, 2, 3, 4, 5, 6, 6, 6]))

    def test_the_servant_discounts_a_changeling_from_the_moment_it_is_out(self):
        # T1 Swamp, T2 Mountain. In the first game they pay the Servant on T2
        # and, T3, Graveshifter at {1}{B} ({2}{B} without the Servant). In the
        # second T3 is a Forest and the Servant is drawn: {R} from the
        # Mountain, {1} from the Swamp; the Forest pays Realmwalker at {G}
        # ({1}{G} without it).
        next_turn = drawn_game(["Swamp", "Mountain", "Dragonlord's Servant", "Graveshifter"])
        at_once = drawn_game(["Swamp", "Mountain", "Forest", "Realmwalker"],
                             draws=[ATARKA] * 2 + ["Dragonlord's Servant"])
        self.assertEqual([by_turn(stats, "changelings_by_turn", 3) for stats in (next_turn, at_once)], [[0, 0, 1]] * 2)

    def test_morophon_takes_off_coloured_mana_and_never_more_than_there_is(self):
        # Six Swamps by T6 pay Morophon at {6}; nothing is left. The Mauler
        # costs {1} now, its {R} gone and the {W}, {U}, {B} and {G} it does
        # not have taken off nothing: not cast on T6, cast on T7 off a Swamp.
        stats = drawn_game(["Swamp"] * 5 + ["Morophon, the Boundless", "Taurean Mauler"], draws=["Swamp"])
        self.assertEqual((by_turn(stats, "mana_by_turn", 7), by_turn(stats, "changelings_by_turn", 7)),
                         ([1, 2, 3, 4, 5, 6, 6], [0, 0, 0, 0, 0, 1, 2]))

    def test_eminence_takes_nothing_off_a_cost_with_no_generic_mana(self):
        # T2 two Forests pay the Priest. T3 the Swamp drawn: the Outcast takes
        # its {B} and nothing else, so two Forests and the Priest's {G} are
        # left for Realmwalker at {1}{G}.
        stats = drawn_game(["Forest", "Forest", "Priest of Titania", "Realmwalker", "Changeling Outcast"],
                           draws=[ATARKA] * 2 + ["Swamp"])
        self.assertEqual((by_turn(stats, "mana_by_turn", 3), by_turn(stats, "changelings_by_turn", 3)),
                         ([1, 2, 4], [0, 0, 2]))

    def test_the_servant_takes_nothing_off_a_cost_with_no_generic_mana(self):
        # T2 two Mountains pay the Servant. T3 the Swamp drawn: the Outcast
        # takes its {B} and nothing else, so each Mountain pays a Mauler at
        # {R}.
        stats = drawn_game(["Mountain", "Mountain", "Dragonlord's Servant", "Changeling Outcast"]
                           + ["Taurean Mauler"] * 2, draws=[ATARKA] * 2 + ["Swamp"])
        self.assertEqual((by_turn(stats, "mana_by_turn", 3), by_turn(stats, "changelings_by_turn", 3)),
                         ([1, 2, 3], [0, 0, 3]))

    def test_the_servant_is_cast_before_morophon(self):
        # Five Swamps; T6 the Mountain drawn: {R} and a Swamp pay the Servant,
        # and four Swamps do not pay Morophon at {5}: he waits for T7. (He
        # first, at {6}: out on T6.)
        stats = drawn_game(["Swamp"] * 5 + ["Dragonlord's Servant", "Morophon, the Boundless"],
                           draws=[ATARKA] * 5 + ["Mountain"])
        self.assertEqual((by_turn(stats, "mana_by_turn", 7), by_turn(stats, "changelings_by_turn", 7)),
                         ([1, 2, 3, 4, 5, 6, 6], [0, 0, 0, 0, 0, 0, 1]))

    def test_what_both_reducers_take_off_adds_up(self):
        # T2 two Mountains pay the Servant, T5 five pay Morophon at {5}.
        # Nothing is left, and the Mauler drawn costs nothing: {1} off for the
        # eminence, {1} for the Servant, {R} for Morophon.
        stats = drawn_game(["Mountain"] * 5 + ["Dragonlord's Servant", "Morophon, the Boundless"],
                           draws=[ATARKA] * 4 + ["Taurean Mauler"])
        self.assertEqual(by_turn(stats, "changelings_by_turn", 5), [0, 0, 0, 0, 2])


class DeployTests(unittest.TestCase):
    """The module casts each changeling permanent it can pay for, cheapest
    first. Firdoch Core {3} ({2} after eminence) makes one mana at once;
    Changeling Outcast {B}; Realmwalker {2}{G}; Taurean Mauler {2}{R}; Three
    Tree Mascot {2} and Morophon {7}, cast before the others by their own
    rules, are changelings too, Dragonlord's Servant is not."""

    def test_the_cheapest_is_cast_first(self):
        # T1 Swamp; T2 Plains, the Outcast drawn: it takes {B}, and {W} does
        # not pay the Core, which waits for T3. (The Core first: its mana pays
        # the Outcast, both out on T2.)
        stats = drawn_game(["Swamp", "Plains", "Firdoch Core"], draws=[ATARKA, "Changeling Outcast"])
        self.assertEqual(by_turn(stats, "changelings_by_turn", 3), [0, 1, 2])

    def test_equal_costs_go_by_name(self):
        # T2: two Forests pay the Core or Realmwalker: the Core, so 3 mana on
        # T3 (2 had Realmwalker been cast), which pay Realmwalker.
        for hand in (["Firdoch Core", "Realmwalker"], ["Realmwalker", "Firdoch Core"]):
            with self.subTest(hand=hand):
                stats = drawn_game(["Forest", "Forest"] + hand)
                self.assertEqual((by_turn(stats, "mana_by_turn", 3), by_turn(stats, "changelings_by_turn", 3)),
                                 ([1, 2, 3], [0, 1, 2]))

    def test_the_cheapest_is_read_with_the_reducers_out(self):
        # Morophon made up at {2}{U}. T1-T3 Swamps; T4 Fabled Passage's Island,
        # untapped as the fourth land, and a Swamp pay him, the Core drawn: two
        # Swamps are left, the Mauler costs {1}
        # and the Core {2} ({3} each as printed, the Core the earlier name).
        # The Mauler is cast and the Core waits for T5. (The Core first: its
        # mana pays the Mauler: three out on T4.)
        stats = drawn_game(["Swamp"] * 3 + ["Fabled Passage", "Morophon, the Boundless", "Taurean Mauler"],
                           draws=[ATARKA] * 3 + ["Firdoch Core"], bottom=["Island"],
                           metadata=probe("Morophon, the Boundless", mana_cost="{2}{U}"))
        self.assertEqual((by_turn(stats, "mana_by_turn", 5), by_turn(stats, "changelings_by_turn", 5)),
                         ([1, 2, 3, 4, 4], [0, 0, 0, 2, 3]))

    def test_a_mana_creature_that_is_a_changeling_counts_as_one(self):
        # T1: any land pays the Mascot at {1}. The Servant, T2, is none.
        stats = drawn_game(["Mountain", "Mountain", "Three Tree Mascot", "Dragonlord's Servant"])
        self.assertEqual(by_turn(stats, "changelings_by_turn", 3), [1, 1, 1])

    def test_only_a_card_with_changeling_is_cast(self):
        # Made up, {B}, off a Swamp: a Shapeshifter with changeling is cast on
        # T1, one without it stays in the hand, castable on T2.
        got = {text: drawn_game(["Swamp", "Swamp", "Probe"], metadata=probe(
            "Probe", type_line="Creature — Shapeshifter", mana_cost="{B}", oracle_text=text))
               for text in (CHANGELING, "You may have this creature enter as a copy of a creature.")}
        self.assertEqual([(by_turn(stats, "changelings_by_turn", 2), by_turn(stats, "castable_spell_by_turn", 2))
                          for stats in got.values()], [([1, 1], [1, 0]), ([0, 0], [1, 1])])

    def test_a_changeling_whose_cost_takes_no_mana_is_not_cast(self):
        # Made up: no cost, {0}, a Phyrexian symbol alone (paid with life), and
        # {X} alone, the one of the four that counts as a castable spell.
        for cost, castable in (("", 0),("{0}", 0), ("{G/P}", 0), ("{X}", 1)):
            with self.subTest(cost=cost):
                stats = drawn_game(["Swamp", "Swamp", "Probe"], metadata=probe(
                    "Probe", type_line="Creature — Shapeshifter", mana_cost=cost, oracle_text=CHANGELING))
                self.assertEqual((by_turn(stats, "changelings_by_turn", 2),
                                  by_turn(stats, "castable_spell_by_turn", 2)), ([0, 0], [castable] * 2))


class SearchTests(unittest.TestCase):
    """Nature's Lore, Three Visits ({1}{G}): each puts a Forest card onto the
    battlefield."""

    def test_two_land_searches_are_cast_in_one_turn(self):
        # T1: a Forest pays Sol Ring: {C}{C}, 2. T2: two Forests and Sol Ring,
        # 4; a {C} and a Forest pay one search, the {C} and the Forest left the
        # other. T3: the third Forest, two found and Sol Ring, 7 (6 had one
        # waited). T4, no land: 7.
        stats = drawn_game(["Forest"] * 3 + ["Sol Ring", "Nature's Lore", "Three Visits"], bottom=["Forest"] * 3)
        self.assertEqual(by_turn(stats, "mana_by_turn", 4), [2, 4, 7, 7])

    def test_a_search_finds_no_other_basic(self):
        # T1 the Mountain, T2 the Forest: {R}{G} would pay the search. The
        # library's one land is no Forest card, so it stays in the hand, a
        # castable spell, and {R}{G} pay Priest of Titania: T3, no land, 3.
        # (The basic found: 3 on T3, 4 on T4. Cast for nothing: no Priest.)
        for search in ("Nature's Lore", "Three Visits"):
            for basic in ("Plains", "Island", "Swamp", "Mountain"):
                with self.subTest(search=search, library=basic):
                    stats = drawn_game(["Forest", "Mountain", search, "Priest of Titania"], bottom=[basic])
                    self.assertEqual((by_turn(stats, "mana_by_turn", 4), by_turn(stats, "castable_spell_by_turn", 4)),
                                     ([1, 2, 3, 3], [0, 1, 1, 1]))


class DeckTests(unittest.TestCase):
    def test_the_decklist_and_its_composition(self):
        # Counted by hand in deck.json, 2026-12-27: 30 nonbasic lands and nine
        # basics (Forest 3, Mountain 2, Plains 2, Island 1, Swamp 1), three
        # rocks, 57 other cards. A swap that moves these counts updates them by
        # hand. No run shows them all: the console prints the lands, rocks and
        # spells, not how many of each basic nor which cards are the rocks.
        cards = sim.build_decklist(DECK)
        kinds = sim.classify_cards(cards, METADATA)
        basics = [cards.count(basic) for basic in ("Forest", "Mountain", "Plains", "Island", "Swamp")]
        self.assertEqual((len(cards), basics,
                          {kind: len(names) for kind, names in kinds.items()}, sorted(kinds["rocks"])),
                         (99, [3, 2, 2, 1, 1], {"lands": 39, "rocks": 3, "spells": 57},
                          ["Arcane Signet", "Fellwar Stone", "Sol Ring"]))


class MulliganTests(unittest.TestCase):
    def test_a_seven_with_more_than_five_lands_is_mulliganed(self):
        # Five lands are kept, six are not (dealt the same again, then kept on
        # the paid mulligan).
        found = {lands: dict(drawn_game(["Plains"] * lands)["mulligan_attempts"]) for lands in (5, 6)}
        self.assertEqual(found, {5: {0: 1}, 6: {2: 1}})

    def test_no_mulligan_counts_three_tree_mascot(self):
        # Four Forests and Sol Ring cast each card of the third hand. The one
        # that is no source goes to the bottom, the Mascot {2} ("{1}: Add one
        # mana of any color."), before the dearer Elvish Archdruid {1}{G}{G}.
        rest = [ATARKA] * 14
        seven = ["Forest"] * 4 + ["Sol Ring", "Elvish Archdruid", "Three Tree Mascot"]
        deals = iter([[*seven, *rest], [*seven, *rest], [*rest, *seven]])
        with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), next(deals))):
            kept = sim.commander_mulligan(rest + seven, METADATA, {"Forest"})
        self.assertEqual((kept.mulligan_attempt, kept.library[0]), (2, "Three Tree Mascot"))

    def test_a_mulligan_counts_firdoch_core_where_the_hand_can_cast_it(self):
        # Firdoch Core {3}, {2} by The Ur-Dragon's eminence: two lands cast it,
        # one does not. Else the first of the spells, all of mana value 1.
        spells = ["Worldly Tutor", "Swords to Plowshares", "Path to Exile"]
        for lands, bottom in ((["Forest", "Island", "Plains"], "Worldly Tutor"), (["Forest", "Island"], "Worldly Tutor"),
                              (["Forest"], "Firdoch Core")):
            seven = [*lands, "Firdoch Core", *spells, *spells][:7]
            rest = [ATARKA] * 14
            deals = iter([[*seven, *rest], [*seven, *rest], [*rest, *reversed(seven)]])
            with self.subTest(lands=lands), patch.object(
                    sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), next(deals))):
                kept = sim.commander_mulligan(rest + seven, METADATA, set(lands))
                self.assertEqual((kept.mulligan_attempt, kept.library[0]), (2, bottom))


class LandOrderTests(unittest.TestCase):
    """The order in which a paid mulligan bottoms lands, the first to go first:
    a fetch land with nothing to find; a tapped land, then an untapped one; of
    each the fewer colours, then the fewer kinds of mana, {C} one of them; a
    tie goes to the later name. Reflecting Pool makes nothing here and counts
    as untapped all the same; Cavern of Souls counts with every colour and
    {C}."""

    ORDER = [
        "Fabled Passage", "Flooded Strand",
        "Indatha Triome", "Ketria Triome", "Raugrin Triome", "Savai Triome", "Zagoth Triome", "Path of Ancestry",
        "Reflecting Pool", "Bonders' Enclave",
        "Boseiju, Who Endures", "Forest", "Island", "Mountain", "Plains", "Swamp",
        "Blood Crypt", "Breeding Pool", "Godless Shrine", "Hallowed Fountain", "Overgrown Tomb", "Sacred Foundry",
        "Steam Vents", "Stomping Ground", "Temple Garden", "Watery Grave",
        "Adarkar Wastes", "Battlefield Forge", "Karplusan Forest", "Llanowar Wastes", "Underground River",
        "City of Brass", "Command Tower", "Mana Confluence",
        "Cavern of Souls"]

    def test_the_order_names_every_land_of_the_deck(self):
        # No game shows a land left out of ORDER: the test below would compare
        # it with nothing.
        self.assertEqual(sorted(self.ORDER), sorted({entry["name"] for entry in DECK["decklist"]
                                                     if "Land" in METADATA[entry["name"]]["type_line"]}))

    def test_a_paid_mulligan_bottoms_the_lower_of_two_lands(self):
        # Off the kept game: the record does not say which land was bottomed.
        # Two sevens of Atarkas (no source) are mulliganed; the third deal,
        # seven lands, is kept and bottoms the lowest. Each neighbouring pair of ORDER, either of the two held six
        # times.
        rest = [ATARKA] * 14
        for lower, higher in zip(self.ORDER, self.ORDER[1:]):
            for seven in ([lower] + [higher] * 6, [higher] + [lower] * 6):
                with self.subTest(lower=lower, higher=higher, seven=seven[1]):
                    deals = iter([rest + [ATARKA] * 7, rest + [ATARKA] * 7, rest + seven])
                    with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), next(deals))):
                        kept = sim.commander_mulligan(rest + seven, METADATA, set(seven))
                    self.assertEqual((kept.mulligan_attempt, kept.library[0], len(kept.hand)), (2, lower, 6))


if __name__ == "__main__":
    unittest.main()
