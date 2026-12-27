"""scripts/mana_simulation_broodfire_hatchery.py through its public functions.

Expected values are read off the card costs (data/card-metadata.json,
2026-11-30): Raph & Mikey, Troublemakers costs {5}{R/G}{R/G}, and a two-colour
hybrid symbol is one mana that either of its colours pays (owner decision
2026-11-30). Costs named "Probe" are made up: no other card of the deck has a
hybrid symbol.

The tapped-land-drop case reads the card texts in the same file
(2026-12-21): Jetmir's Garden "This land enters tapped."; Nature's Lore
({1}{G}) "Search your library for a Forest card, put that card onto the
battlefield, then shuffle." (untapped); Temple Garden, a Forest, "As this
land enters, you may pay 2 life. If you don't, it enters tapped." (paid);
Llanowar Elves ({G}) "{T}: Add {G}.", from the turn after it is cast. The
"tapped land drop" figure counts the land the turn's land drop put onto the
battlefield when it entered tapped; a land a ramp spell finds does not count
(approved mana-table plan, decision 1).
"""

import copy
import importlib
import json
import unittest
from pathlib import Path
from unittest.mock import patch

sim = importlib.import_module("scripts.mana_simulation_broodfire_hatchery")
ROOT = Path(__file__).resolve().parent.parent
METADATA = json.loads((ROOT / "data" / "card-metadata.json").read_text())
DECK = json.loads((ROOT / "data" / "commanders" / "broodfire-hatchery" / "deck.json").read_text())
RAPH = "Raph & Mikey, Troublemakers"
FILLER = "Worldspine Wurm"   # {8}{G}{G}{G}: never a land drop or a mana card here


def pinned_game(seven, rest=(FILLER,) * 13, metadata=METADATA):
    """run_simulation (the function the exporter's chunks run), one game, the
    shuffle pinned: ``seven`` is the opening hand and ``rest`` the library,
    drawn from its end (the last card of ``rest`` is turn 1's draw)."""
    order = list(rest) + list(seven)
    with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        return sim.run_simulation(list(order), metadata, 1)


class HybridCostTests(unittest.TestCase):
    """What pays a two-colour hybrid symbol (the module's stated rule): after
    the coloured symbols and before the generic mana, each in the order
    printed, from the source of the fewest colours that makes one of its two;
    among equals the source that stands first (lands in play order). Lands:
    Command Beacon {C}; Forest {G}, Mountain {R}, Plains {W}; Stomping Ground
    {R} or {G}. Equal land-drop ranks go by name, last name first, and the
    land of more colours is played first."""

    LANDS = {"C": "Command Beacon", "R": "Mountain", "G": "Forest", "W": "Plains"}

    def test_a_hybrid_symbol_is_one_mana_of_either_colour(self):
        # Five Command Beacons and Raph & Mikey in the seven, the last two
        # lands drawn on turns 1 and 2: seven lands on turn 7, one mana each,
        # and until then too few for the seven the card costs. {5} is the
        # Beacons'; each {R/G} takes {R} or {G}, never {C} or {W}.
        self.assertEqual(METADATA[RAPH]["mana_cost"], "{5}{R/G}{R/G}")
        self.assertEqual(sim.parse_mana_cost(METADATA[RAPH]["mana_cost"])["total"], 7)
        for lands, want in (("CCCCCRG", 1), ("CCCCCGG", 1), ("CCCCCRR", 1), ("CCCCCCC", 0),
                            ("CCCCCCR", 0), ("CCCCCWR", 0)):
            with self.subTest(lands=lands):
                names = [self.LANDS[letter] for letter in lands]
                stats = drawn(names[:5] + [RAPH], draws=names[5:])
                self.assertEqual((mana(stats, *range(1, 8)), [stats["castable_spell_by_turn"][t] for t in range(1, 8)]),
                                 ([1, 2, 3, 4, 5, 6, 7], [0, 0, 0, 0, 0, 0, want]))

    def check(self, cost, lands, castable):
        """Whether a made-up sorcery costing ``cost`` is castable on each turn
        that draws and plays the next of ``lands``. (The seven, with no land,
        is mulliganed twice, dealt the same, and kept with a Wurm bottomed.)"""
        metadata = {**METADATA, "Probe": {"type_line": "Sorcery", "mana_cost": cost, "cmc": len(lands)}}
        stats = drawn(["Probe"], draws=lands, metadata=metadata)
        self.assertEqual((mana(stats, *range(1, len(lands) + 1)),
                          [stats["castable_spell_by_turn"][t] for t in range(1, len(lands) + 1)]),
                         (list(range(1, len(lands) + 1)), castable))

    def test_a_hybrid_symbol_takes_the_narrowest_source(self):
        # {R/G} takes the Mountain (one colour) before Stomping Ground (two),
        # which stands first; Stomping Ground's {G} is left for {G/W}.
        # (Stomping Ground spent on {R/G}: the Mountain does not pay {G/W}.)
        self.check("{R/G}{G/W}", ["Stomping Ground", "Mountain"], [0, 1])

    def test_among_equal_sources_a_hybrid_symbol_takes_the_first(self):
        # {R/G} takes the Forest, turn 1's land; the Mountain's {R} is left
        # for {R/W}. (The Mountain spent: the Forest does not pay {R/W}.)
        self.check("{R/G}{R/W}", ["Forest", "Mountain"], [0, 1])

    def test_a_hybrid_symbol_is_paid_after_the_coloured_symbols(self):
        # {G} takes the Forest, {R/G} the Mountain. ({R/G} first: it takes
        # the Forest, which stands first, and the Mountain does not pay {G}.)
        self.check("{R/G}{G}", ["Forest", "Mountain"], [0, 1])

    def test_a_hybrid_symbol_is_paid_before_the_generic_mana(self):
        # {R/W} takes the Plains, {1} the Forest. ({1} first: it takes the
        # Plains, {W} before {G}, and the Forest does not pay {R/W}.)
        self.check("{1}{R/W}", ["Plains", "Forest"], [0, 1])

    def test_a_payable_cost_can_be_refused(self):
        # The stated limit of paying one symbol after another: {G} takes the
        # first Forest, {R/G} the second, and the Mountain does not pay
        # {G/W}; the Mountain on {R/G} would have paid the cost.
        self.check("{R/G}{G}{G/W}", ["Forest", "Forest", "Mountain"], [0, 0, 0])


class TappedLandDropTests(unittest.TestCase):
    def test_a_tapped_land_drop_counts_when_a_ramp_spell_finds_an_untapped_land(self):
        # Forest, Jetmir's Garden, Llanowar Elves, Nature's Lore; Temple
        # Garden at the bottom of the library. Turn 1: the Forest (untapped)
        # and the Elves. Turn 2: the Garden, tapped, is the land drop; the
        # Forest and the Elves cast Nature's Lore, which finds Temple Garden,
        # untapped. Mana (the turn's highest point): 1; then the Forest and
        # the Elves, 2, before the Lore (Temple Garden's one after it); then
        # all four, 4. The turn-2 land drop entered tapped: 0 and 1.
        stats = pinned_game(["Forest", "Jetmir's Garden", "Llanowar Elves", "Nature's Lore"] + [FILLER] * 3,
                            rest=["Temple Garden"] + [FILLER] * 13)
        self.assertEqual(([stats["mana_by_turn"][t][0] for t in (1, 2, 3)], stats["tapped_land_turns"]),
                         ([1, 2, 4], {1: 0, 2: 1}))


def mana(stats, *ts):
    return [stats["mana_by_turn"][t][0] for t in ts]


class OnePoolTests(unittest.TestCase):
    """Legal casts (spendable-mana plan, stage 2): the turn's mana cards are
    paid from one pool, so mana spent on one card does not pay for another,
    and a rock's or an untapped found land's mana joins that pool as it
    enters. Card texts (data/card-metadata.json): Sol Ring {1}, "{T}: Add
    {C}{C}."; Arcane Signet {2}, one mana of the commander's colours ({R},
    {G} or {W}); Three Visits {1}{G}, "Search your library for a Forest
    card, put it onto the battlefield" (a basic Forest enters untapped);
    Llanowar Elves {G}, "{T}: Add {G}.", from the turn after it enters;
    Forest {G}, Mountain {R}. The turn's record is its highest point (stage
    3): after the land drop, or after a mana card, from what is left."""

    def test_mana_spent_on_a_rock_does_not_pay_for_a_ramp_spell(self):
        # Turn 1: the Forest's {G} pays Sol Ring; its {C}{C} cannot pay Three
        # Visits' {G}: {G} before Sol Ring, {C}{C} after it, 2 ({G} 1). Turn
        # 2: no land; the Forest and Sol Ring, 3 ({G} 1); {G} and {C} pay
        # Three Visits, which finds the library's Forest: {C}{G}, 2 ({G} 1).
        # Had Three Visits been cast on turn 1, turn 2 would start at 4.
        stats = pinned_game(["Forest", "Sol Ring", "Three Visits"] + [FILLER] * 4,
                            rest=["Forest"] + [FILLER] * 13)
        self.assertEqual((mana(stats, 1, 2), [stats["g_by_turn"][t][0] for t in (1, 2)]),
                         ([2, 3], [1, 1]))

    def test_mana_spent_on_a_rock_does_not_pay_for_a_mana_creature(self):
        # Turn 1: the Forest pays Sol Ring; {C}{C} cannot pay Llanowar
        # Elves' {G}: 2 after Sol Ring. Turn 2: the Forest and Sol Ring, 3;
        # the Forest pays the Elves, which make nothing that turn. Turn 3: 4.
        stats = pinned_game(["Forest", "Sol Ring", "Llanowar Elves"] + [FILLER] * 4)
        self.assertEqual(mana(stats, 1, 2, 3), [2, 3, 4])

    def test_a_rocks_mana_pays_for_the_next_rock(self):
        # Turn 1: the Forest pays Sol Ring and its {C}{C} pays Arcane Signet:
        # 1, then {C}{C}, then the Signet's one, so 2. Turn 2 (no land): the
        # Forest, Sol Ring and the Signet, 4 (3 had the Signet waited).
        stats = pinned_game(["Forest", "Sol Ring", "Arcane Signet"] + [FILLER] * 4)
        self.assertEqual(mana(stats, 1, 2), [2, 4])

    def test_an_untapped_land_a_ramp_spell_finds_pays_for_the_next_card(self):
        # Turn 1: the Mountain (ranked above the Forest by name): {R}, no
        # {G} for the Elves. Turn 2: the Forest; {R}{G} pay Three Visits,
        # which finds the library's Forest untapped; its {G} pays Llanowar
        # Elves: 2 before Three Visits, then 1, then 0. Turn 3: Mountain, two
        # Forests and the Elves, 4.
        stats = pinned_game(["Forest", "Mountain", "Three Visits", "Llanowar Elves"] + [FILLER] * 3,
                            rest=["Forest"] + [FILLER] * 13)
        self.assertEqual(mana(stats, 1, 2, 3), [1, 2, 4])


def drawn(seven, draws=(), bottom=(), metadata=METADATA):
    """pinned_game with ``seven`` padded with fillers as the opening hand,
    ``draws`` drawn on turns 1, 2, ... in that order, fillers after them, and
    ``bottom`` at the library's bottom, never drawn."""
    return pinned_game(list(seven) + [FILLER] * (7 - len(seven)),
                       rest=list(bottom) + [FILLER] * (14 - len(draws)) + list(reversed(draws)), metadata=metadata)


class SpendableManaTests(unittest.TestCase):
    """The turn's record is read at its points: after the land drop, and after
    each mana card the module pays for, from what is left of the turn's one
    pool plus the mana of what entered. Card texts: Atla Palani, Nest Tender
    {1}{R}{G}{W}; Arcane Signet {2}, one mana of the commander's colours; Sol
    Ring {1}, "{T}: Add {C}{C}."; Llanowar Elves {G}, "{T}: Add {G}."
    (summoning sick the turn it enters); Winds of Abandon {1}{W}; Lightning
    Greaves {2} (never cast by the module); Plains {W},
    Mountain {R}, Forest {G}. Equal land-drop ranks go by name, last name
    first: Plains, Mountain, then Forest. Generic takes {C}, then mana of
    one colour in the order W, U, B, R, G, then wider mana.

    No hand of this deck casts Atla with mana Sol Ring nets the turn it is
    cast: Sol Ring is paid with one of the three coloured sources she needs
    (a colourless source would have made her castable before it). A test
    asserts that missing colour; another that Arcane Signet casts her the
    turn it is cast by making the {R} the lands lack."""

    def test_lands_that_pay_for_a_signet_do_not_also_cast_atla(self):
        # Turn 3: Plains, Mountain, Forest, one short of Atla; Arcane Signet
        # drawn and paid with the Plains and the Mountain: the Forest and the
        # Signet's one mana, 2. Not castable on turn 3; the total is 3 (not
        # 4, lands and Signet together). Turn 4 (no land left): the three
        # lands and the Signet, 4 with {R}{G}{W}: castable.
        stats = drawn(["Plains", "Mountain", "Forest"], draws=[FILLER] * 2 + ["Arcane Signet"])
        self.assertEqual((mana(stats, 3, 4), stats["commander_castable_turn"]), ([3, 4], [4]))

    def test_sol_ring_raises_the_total_but_leaves_a_colour_missing(self):
        # Turn 3: Plains, Mountain, Forest; Sol Ring drawn, paid with the
        # Plains: Mountain, Forest and {C}{C}, 4, with no {W}. The total
        # rises to 4 (not 5); Atla is castable at neither point.
        stats = drawn(["Plains", "Mountain", "Forest"], draws=[FILLER] * 2 + ["Sol Ring"])
        self.assertEqual((mana(stats, 3), stats["commander_by_turn"][3]), ([4], 0))

    def test_a_signet_cast_that_turn_makes_the_missing_red(self):
        # Turn 5: three Plains and two Forests, no {R}; Arcane Signet drawn,
        # paid with two Plains: Plains, two Forests and the Signet's one
        # mana, {R} among it: Atla is castable on turn 5. The total: 5.
        stats = drawn(["Plains"] * 3 + ["Forest"] * 2, draws=[FILLER] * 4 + ["Arcane Signet"])
        self.assertEqual((mana(stats, 5), stats["commander_castable_turn"]), ([5], [5]))

    def test_each_colour_is_taken_at_its_own_highest_point(self):
        # Turn 2: Plains, Mountain, then Arcane Signet paid with both: {W}
        # and {R} before it, one mana of R/G/W after it. The record: 2 mana,
        # {W} 1, {R} 1, {G} 1 (after the Signet only).
        stats = drawn(["Plains", "Mountain", "Forest", "Arcane Signet"])
        self.assertEqual([stats[k][2][0] for k in ("mana_by_turn", "w_by_turn", "r_by_turn", "g_by_turn")],
                         [2, 1, 1, 1])

    def test_a_spell_castable_before_the_turn_s_mana_card_counts(self):
        # Turn 1: Forest, Llanowar Elves. After the land drop {G} casts the
        # Elves: the turn has a castable spell (the Elves), though none is
        # left in the hand once they are cast.
        stats = drawn(["Forest", "Forest", "Llanowar Elves"])
        self.assertEqual(stats["castable_spell_by_turn"][1], 1)

    def test_lands_that_pay_for_sol_ring_do_not_also_cast_a_spell(self):
        # Turn 1: Plains, Sol Ring, Winds of Abandon ({1}{W}). After the land
        # drop: {W}, one short; after Sol Ring, paid with the Plains: {C}{C},
        # no {W}. No point of the turn casts Winds of Abandon.
        stats = drawn(["Plains", "Sol Ring", "Winds of Abandon"])
        self.assertEqual((mana(stats, 1), stats["castable_spell_by_turn"][1]), ([2], 0))

    def test_a_spell_payable_only_after_sol_ring_counts(self):
        # Turn 1: Plains, Sol Ring, Lightning Greaves ({2}). After the land
        # drop: {W}, one short; after Sol Ring, paid with the Plains: {C}{C}
        # pays the Greaves.
        stats = drawn(["Plains", "Sol Ring", "Lightning Greaves"])
        self.assertEqual(stats["castable_spell_by_turn"][1], 1)


class SearchTests(unittest.TestCase):
    """Nature's Lore, Three Visits ({1}{G}): each puts a Forest card onto the
    battlefield (a basic Forest enters untapped)."""

    def test_one_land_search_is_cast_a_turn(self):
        # T1: a Forest pays Sol Ring: {C}{C}, 2. T2: two Forests and Sol Ring,
        # 4; a {C} and a Forest pay one search. The {C} and the Forest left
        # would pay the other: it waits. T3: the third Forest, 4 and Sol Ring, 6 (7 had
        # both been cast on T2); the other search. T4, no land: 7.
        stats = drawn(["Forest"] * 3 + ["Sol Ring", "Nature's Lore", "Three Visits"], bottom=["Forest"] * 3)
        self.assertEqual(mana(stats, 1, 2, 3, 4), [2, 4, 6, 7])

    def test_each_search_finds_a_forest_card_basic_or_not(self):
        # T1 the Mountain (names, last first), T2 the Forest: {R}{G} pay the
        # search. Of a basic Plains and Temple Garden, a Forest Plains, it
        # takes the Garden, untapped: T3, no land, 3 mana, {G} twice.
        for search in ("Nature's Lore", "Three Visits"):
            with self.subTest(search=search):
                stats = drawn(["Forest", "Mountain", search], bottom=["Plains", "Temple Garden"])
                self.assertEqual((mana(stats, 1, 2, 3), [stats["g_by_turn"][t][0] for t in (1, 2, 3)]),
                                 ([1, 2, 3], [0, 1, 2]))

    def test_a_search_finds_no_other_basic(self):
        # T1 the Mountain, T2 the Forest: {R}{G} would pay the search, but the
        # library's one land is no Forest card: it is not cast. T3, no land:
        # 2 mana still. (The basic found: 3.)
        for search in ("Nature's Lore", "Three Visits"):
            for basic in ("Plains", "Mountain"):
                with self.subTest(search=search, library=basic):
                    stats = drawn(["Forest", "Mountain", search], bottom=[basic])
                    self.assertEqual(mana(stats, 1, 2, 3), [1, 2, 2])


class DeckTests(unittest.TestCase):
    def test_the_decklist_and_its_composition(self):
        # Counted by hand in deck.json, 2026-12-27: 21 nonbasic lands and 16
        # basics (Forest 7, Mountain 5, Plains 4), Sol Ring and Arcane Signet,
        # 60 other cards, the mana creatures and the two land searches among
        # them. A swap that moves these counts updates them by hand. No run
        # shows them all: the console prints the lands, rocks and spells, not
        # how many of each basic nor which cards are the rocks.
        cards = sim.build_decklist(DECK)
        kinds = sim.classify_cards(cards, METADATA)
        self.assertEqual((len(cards), [cards.count(basic) for basic in ("Forest", "Mountain", "Plains")],
                          {kind: len(names) for kind, names in kinds.items()}, sorted(kinds["rocks"])),
                         (99, [7, 5, 4], {"lands": 37, "rocks": 2, "spells": 60}, ["Arcane Signet", "Sol Ring"]))


class LandOrderTests(unittest.TestCase):
    """The land drop's order on turn 1's empty battlefield, written lowest
    first: a land that would enter tapped before one that would not, then the
    fewer colours, then, of the untapped three-colour lands, the four standing
    fetchlands before Command Tower and Exotic Orchard; a tie goes to the
    later name. Entering tapped here: the check lands (none of their types)
    and Jetmir's Garden."""

    ORDER = [
        "Clifftop Retreat", "Rootbound Crag",
        "Jetmir's Garden",
        "Command Beacon", "High Market", "Rogue's Passage",
        "Boseiju, Who Endures", "Eiganjo, Seat of the Empire", "Forest", "Mountain", "Plains",
        "Battlefield Forge", "Bountiful Promenade", "Brushland", "Karplusan Forest", "Sacred Foundry",
        "Stomping Ground", "Temple Garden",
        "Bloodstained Mire", "Flooded Strand", "Windswept Heath", "Wooded Foothills",
        "Command Tower", "Exotic Orchard"]

    def test_the_order_names_every_land_of_the_deck(self):
        # No game shows a land left out of ORDER: the test below would compare
        # it with nothing.
        self.assertEqual(sorted(self.ORDER), sorted({entry["name"] for entry in DECK["decklist"]
                                                     if "Land" in METADATA[entry["name"]]["type_line"]}))

    def test_a_paid_mulligan_bottoms_the_lower_of_two_lands(self):
        # Off the kept game: the record does not say which land was bottomed.
        # Two sevens of Wurms (no source) are mulliganed; the third deal,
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


class LandEntryTests(unittest.TestCase):
    """Every land of the deck is played through the run by the mana-table
    guard (tests/test_mana_simulation_tables.py)."""

    def test_a_land_with_no_entry_stops_the_run_before_it_is_drawn(self):
        # A made-up land at the bottom of the library, under thirteen
        # fillers: the seven and ten draws never reach it. The run stops on
        # it all the same, naming the card and the module.
        metadata = copy.deepcopy(METADATA)
        metadata["Made-up Land"] = {"type_line": "Land", "oracle_text": "{T}: Add {C}.", "cmc": 0}
        with self.assertRaisesRegex(ValueError, r"mana_simulation_broodfire_hatchery: Made-up Land"):
            pinned_game(["Forest"] * 3 + [FILLER] * 4, rest=["Made-up Land"] + [FILLER] * 13,
                        metadata=metadata)


if __name__ == "__main__":
    unittest.main()
