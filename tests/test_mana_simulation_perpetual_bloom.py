"""scripts/mana_simulation_perpetual_bloom.py through its public functions.

Expected values are read off the card texts (data/card-metadata.json,
2026-11-27): the enters-tapped and colour conditions of the lands, what each
mana creature makes, the one-pool casting order, and the spell // land cards
played as backup lands (DEC-471, the tidal-legion pattern).
"""

import importlib
import json
import unittest
from pathlib import Path
from unittest.mock import patch

sim = importlib.import_module("scripts.mana_simulation_perpetual_bloom")
ROOT = Path(__file__).resolve().parent.parent
METADATA = json.loads((ROOT / "data" / "card-metadata.json").read_text())
G, W, C, GW = frozenset("G"), frozenset("W"), frozenset("C"), frozenset("GW")
WITCH = "Witch Enchanter // Witch-Blessed Meadow"
BALA = "Bala Ged Recovery // Bala Ged Sanctuary"
FILLER = "Swords to Plowshares"   # an instant: never a land drop or a mana card here


def state(hand, lands=(), rocks=(), dorks=(), library=(FILLER,) * 5):
    """A game state with this board (every land entered on turn 0, every mana
    creature ready from turn 1) and ``library`` drawn from its end."""
    names = set(hand) | set(lands) | set(rocks) | {d for d in dorks} | set(library)
    land_set = {n for n in names if sim.is_land_card(METADATA[n])} | (sim.MDFC_LANDS & names)
    st = sim.GameState(list(library), METADATA, land_set)
    st.library = list(library)
    st.hand = list(hand)
    st.battlefield_lands = list(lands)
    st.land_turns = [0] * len(lands)
    st.battlefield_rocks = list(rocks)
    st.battlefield_dorks = [{"name": d, "ready_turn": 1} for d in dorks]
    return st


class LandRuleTests(unittest.TestCase):
    def test_enters_tapped_rules(self):
        cases = [
            # "unless you control two or fewer other lands"
            ("Razorverge Thicket", ["Plains", "Forest"], 40, False),
            ("Razorverge Thicket", ["Plains", "Forest", "Command Tower"], 40, True),
            # "unless you control two or more other lands"
            ("Overgrown Farmland", ["Plains"], 40, True),
            ("Overgrown Farmland", ["Plains", "Forest"], 40, False),
            # "unless you control a Forest or a Plains"; a fetch counts as the basic it finds
            ("Sunpetal Grove", ["Command Tower"], 40, True),
            ("Sunpetal Grove", ["Plains"], 40, False),
            ("Sunpetal Grove", ["Windswept Heath"], 40, False),
            # "unless you control a Plains": Temple Garden is one; Verdant Catacombs ("a Swamp or
            # Forest card") finds only a Forest among basics, Flooded Strand ("a Plains or Island card") a Plains
            ("Castle Ardenvale", ["Forest"], 40, True),
            ("Castle Ardenvale", ["Temple Garden"], 40, False),
            ("Castle Ardenvale", ["Verdant Catacombs"], 40, True),
            ("Castle Ardenvale", ["Flooded Strand"], 40, False),
            # "unless you control two or more basic lands": Temple Garden is not basic
            ("Canopy Vista", ["Plains"], 40, True),
            ("Canopy Vista", ["Plains", "Forest"], 40, False),
            ("Canopy Vista", ["Plains", "Temple Garden"], 40, True),
            # Witch-Blessed Meadow: 3 life paid below six lands and while 13+ life; Sanctuary always tapped
            (WITCH, [], 40, False),
            (WITCH, ["Plains"] * 6, 40, True),
            (WITCH, [], 12, True),
            (BALA, [], 40, True),
        ]
        for name, lands, life, want in cases:
            with self.subTest(land=name, lands=lands, life=life):
                self.assertEqual(sim.land_enters_tapped(name, lands, life), want)

    def test_conditional_colours(self):
        cases = [
            # Hushwood Verge: {G}; {W} only with a Forest or a Plains
            ("Hushwood Verge", [], False, [G]),
            ("Hushwood Verge", ["Command Tower"], False, [G]),
            ("Hushwood Verge", ["Plains"], False, [GW]),
            # Gathering Place: {C}; {G}/{W} the turn it entered or with a basic land
            ("Gathering Place", ["Temple Garden"], False, [C]),
            ("Gathering Place", ["Temple Garden"], True, [GW]),
            ("Gathering Place", ["Forest"], False, [GW]),
        ]
        for name, lands, entered, want in cases:
            with self.subTest(land=name, lands=lands, entered=entered):
                self.assertEqual(sim.compute_land_sources(name, lands, entered), want)


class CreatureManaTests(unittest.TestCase):
    def test_what_each_mana_creature_makes(self):
        green, both = {"permanent_colors": {"G"}}, {"permanent_colors": {"G", "W"}}
        cases = [
            # "For each color among permanents you control, add one mana of that color."
            ("Bloom Tender", green, 1, [G]),
            ("Bloom Tender", both, 1, [W, G]),
            ("Faeburrow Elder", both, 1, [W, G]),
            # "{G} equal to the number of counters on her": one more each first main phase
            ("Jadzia Dax, Living Legacy", green, 3, [G, G, G]),
            # "two mana of any one color" / "three mana of any one color"
            ("Transdimensional Bovine", green, 1, [GW, GW]),
            ("Somberwald Sage", green, 1, [GW, GW, GW]),
        ]
        for name, board, turns_ready, want in cases:
            with self.subTest(card=name, board=board["permanent_colors"]):
                self.assertEqual(sim.dork_sources(name, board, turns_ready), want)

    def test_tender_reads_the_colours_of_the_permanents_out(self):
        # Bloom Tender alone: green (itself). Beside Faeburrow Elder (green and
        # white): {W}{G}, and the Elder {W}{G}.
        alone = state([], dorks=["Bloom Tender"]).compute_mana_pool(2).sources
        both = state([], dorks=["Bloom Tender", "Faeburrow Elder"]).compute_mana_pool(2).sources
        self.assertEqual((sorted(map(sorted, alone)), sorted(map(sorted, both))),
                         ([["G"]], [["G"], ["G"], ["W"], ["W"]]))


class TurnTests(unittest.TestCase):
    def test_one_mana_pays_once(self):
        # Forest and Plains, no land drop; Arcane Signet ({2}) takes both and
        # adds one G/W, which pays Llanowar Elves ({G}); Elvish Mystic waits.
        st = state(["Arcane Signet", "Llanowar Elves", "Elvish Mystic"], lands=["Forest", "Plains"])
        st.play_turn(2)
        self.assertEqual((st.battlefield_rocks, [d["name"] for d in st.battlefield_dorks],
                          "Elvish Mystic" in st.hand), (["Arcane Signet"], ["Llanowar Elves"], True))

    def test_generic_is_paid_with_colourless_first(self):
        # Forest, Plains and Sol Ring: Arcane Signet's {2} takes Sol Ring's
        # {C}{C}, so the Forest's {G} and the Signet's G/W pay Avacyn's Pilgrim
        # and Llanowar Elves ({G} each).
        st = state(["Arcane Signet", "Avacyn's Pilgrim", "Llanowar Elves"], lands=["Forest", "Plains"],
                   rocks=["Sol Ring"])
        st.play_turn(2)
        self.assertEqual([d["name"] for d in st.battlefield_dorks], ["Avacyn's Pilgrim", "Llanowar Elves"])

    def test_a_summoning_sick_creature_makes_no_mana(self):
        # Llanowar Elves cast on turn 2 adds nothing that turn, {G} on turn 3.
        st = state(["Llanowar Elves"], lands=["Forest", "Plains"])
        st.play_turn(2)
        self.assertEqual((st.mana_per_turn[-1].total, st.compute_mana_pool(3).total), (2, 3))

    def test_spell_land_cards_are_played_only_with_no_other_land(self):
        with_plains = state([WITCH, "Plains"])
        with_plains.play_turn(1)
        meadow = state([WITCH])
        meadow.play_turn(1)
        sanctuary = state([BALA])
        sanctuary.play_turn(1)
        self.assertEqual(
            ((with_plains.battlefield_lands, WITCH in with_plains.hand, with_plains.life),
             (meadow.battlefield_lands, meadow.tapped_lands, meadow.life),
             (sanctuary.battlefield_lands, sanctuary.tapped_lands, sanctuary.life)),
            ((["Plains"], True, 40), ([WITCH], set(), 37), ([BALA], {0}, 40)))

    def test_a_searched_land_is_not_the_land_drop(self):
        # No land in hand; Three Visits puts Canopy Vista (no basic out:
        # tapped) onto the battlefield. No land was played that turn.
        st = state(["Three Visits"], lands=["Temple Garden", "Command Tower"],
                   library=["Canopy Vista"] + [FILLER] * 5)
        st.play_turn(2)
        self.assertEqual((st.battlefield_lands[-1], 2 in st.tapped_lands, st.land_drop_idx),
                         ("Canopy Vista", True, None))

    def test_the_tapped_land_drop_figure_counts_only_the_land_drop(self):
        # run_simulation's turn-1/2 figure (etbTapped), one pinned game each:
        # the seven dealt are the deck's last seven, the draws the cards above
        # them, Canopy Vista at the bottom. (A) Turn 1 Temple Garden; turn 2
        # Forest, untapped, then Three Visits puts Canopy Vista tapped (one
        # basic out). (B) Turn 1 Temple Garden and Sol Ring; turn 2 no land,
        # Three Visits puts Canopy Vista tapped (no basic out). Neither turn's
        # land drop entered tapped: 0 and 0 in both. (C) The seven hold Canopy
        # Vista and Sol Ring: turn 1's land drop is the Vista, tapped ("unless
        # you control two or more basic lands": none out); turn 2 has no land
        # drop: 1 and 0.
        def figure(seven, bottom=("Canopy Vista",)):
            order = list(bottom) + [FILLER] * 12 + seven
            with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
                return sim.run_simulation(list(order), METADATA, 1)["tapped_land_turns"]

        self.assertEqual(
            (figure(["Temple Garden", "Forest", "Three Visits"] + [FILLER] * 4),
             figure(["Temple Garden", "Sol Ring", "Three Visits"] + [FILLER] * 4),
             figure(["Canopy Vista", "Sol Ring"] + [FILLER] * 5, bottom=())),
            ({1: 0, 2: 0}, {1: 0, 2: 0}, {1: 1, 2: 0}))


def one_game(seven, metadata=METADATA, bottom=()):
    """run_simulation (the function the exporter runs for this deck) over one
    pinned game: ``seven`` padded with fillers is the opening hand (the deck's
    last seven cards), the rest fillers, with ``bottom`` under fifteen of them
    (never drawn in ten turns). Every game the run deals (a mulligan too) is
    dealt from this order."""
    order = list(bottom) + [FILLER] * 15 + list(seven) + [FILLER] * (7 - len(seven))
    with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        return sim.run_simulation(list(order), metadata, 1)


class LandEntryTests(unittest.TestCase):
    """Every land has an entry; a land with no entry stops the run. Card
    texts: Winding Canyons and Gavony Township "{T}: Add {C}."; Plains adds
    {W}, Forest {G}. How the module ranks the land drop (its choice): an
    untapped land before a tapped one, then two points for each colour it
    makes; equal ranks go by name, last name first."""

    def test_a_colourless_land_still_makes_colourless(self):
        # Plains, Forest, then the colourless land on turn 3: three mana, one
        # {W} and one {G}.
        for land in ("Winding Canyons", "Gavony Township"):
            with self.subTest(land=land):
                stats = one_game(["Plains", "Forest", land])
                self.assertEqual((stats["mana_by_turn"][3], stats["w_by_turn"][3], stats["g_by_turn"][3]),
                                 ([3], [1], [1]))

    def test_a_standing_fetchland_is_still_ranked_and_read(self):
        # Kept stand-in (decision 3): Windswept Heath stands as a land that
        # makes {G} or {W}, and ranks above a Forest as the land drop.
        stats = one_game(["Windswept Heath", "Forest"])
        self.assertEqual((stats["w_by_turn"][1], stats["g_by_turn"][1]), ([1], [1]))

    def test_a_land_with_no_entry_stops_the_run_before_it_is_drawn(self):
        # A made-up land at the bottom of the library, under fifteen
        # fillers: the seven and ten draws never reach it. The run stops on
        # it all the same, naming the card and the module, instead of reading
        # it as colourless. (Every land of the deck is played through the run
        # by the mana-table guard, tests/test_mana_simulation_tables.py.)
        metadata = {**METADATA, "Probe Land": {"type_line": "Land", "oracle_text": "", "cmc": 0}}
        with self.assertRaisesRegex(ValueError, "mana_simulation_perpetual_bloom: .*Probe Land"):
            one_game(["Forest"] * 3, metadata=metadata, bottom=["Probe Land"])


class HybridCostTests(unittest.TestCase):
    MIKEY = "Mikey & Leo, Chaos & Order"   # {G/W}{G/W}: each symbol is one mana, green or white

    def test_a_hybrid_symbol_is_one_mana_of_either_colour(self):
        cost = METADATA[self.MIKEY]["mana_cost"]
        self.assertEqual(cost, "{G/W}{G/W}")
        cases = [
            ([G, W], True), ([G, G], True), ([W, W], True), ([GW, C], False),
            ([C, C], False), ([G], False), ([C, C, C, G], False), ([C, G, W], True),
        ]
        for sources, want in cases:
            with self.subTest(sources=[sorted(s) for s in sources]):
                st = state([self.MIKEY])
                self.assertEqual(sim.can_cast_from_hand(st, sim.ManaPool(sources)) == [self.MIKEY], want)

    def test_a_hybrid_cost_counts_toward_the_total(self):
        self.assertEqual(sim.parse_mana_cost("{G/W}{G/W}")["total"], 2)
        self.assertEqual(sim.parse_mana_cost("{1}{G/W}")["total"], 2)

    def test_hybrid_and_coloured_pips_share_the_pool(self):
        # {G}{G/W} needs a {G} and one more green or white; {W}{W} is not enough.
        pips = sim.parse_mana_cost("{G}{G/W}")
        self.assertEqual((sim.ManaPool([G, W]).can_cast(pips), sim.ManaPool([W, W]).can_cast(pips),
                          sim.ManaPool([G, C]).can_cast(pips)), (True, False, False))


if __name__ == "__main__":
    unittest.main()
