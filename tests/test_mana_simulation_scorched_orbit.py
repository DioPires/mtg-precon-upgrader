"""scripts/mana_simulation_scorched_orbit.py through its public functions.

Expected values are read off the card texts (data/card-metadata.json,
2026-12-09) and, for the cards this module reads as floors, off its stated
readings (its docstring): the enters-tapped conditions of the lands, Yavimaya,
Cradle of Growth's Forest grant, Urza's Saga's two turns of {C}, the land
searches, Harrow read net of its sacrifice, the lands never played, the mana
creatures whose mana is not read, and a hybrid cost (Deathrite Shaman's {B/G}, a card the
deck held until swap round 1 of 2026-12-10, its text still in the card data).
"""

import copy
import importlib
import json
import unittest
from pathlib import Path
from unittest.mock import patch

sim = importlib.import_module("scripts.mana_simulation_scorched_orbit")
ROOT = Path(__file__).resolve().parent.parent
METADATA = json.loads((ROOT / "data" / "card-metadata.json").read_text())
B, R, G, C = frozenset("B"), frozenset("R"), frozenset("G"), frozenset("C")
BR, BG, BRG = frozenset("BR"), frozenset("BG"), frozenset("BRG")
FILLER = "Beast Within"   # an instant: never a land drop or a mana card here
YAVIMAYA = "Yavimaya, Cradle of Growth"


def state(hand, lands=(), rocks=(), dorks=(), library=(FILLER,) * 5):
    """A game state with this board (every land entered on turn 0, every mana
    creature ready from turn 1) and ``library`` drawn from its end."""
    names = set(hand) | set(lands) | set(rocks) | set(dorks) | set(library)
    land_set = {n for n in names if sim.is_land_card(METADATA[n])} - sim.UNPLAYED_LANDS
    st = sim.GameState(list(library), METADATA, land_set)
    st.library = list(library)
    st.hand = list(hand)
    st.battlefield_lands = list(lands)
    st.land_turns = [0] * len(lands)
    st.battlefield_rocks = list(rocks)
    st.battlefield_dorks = [{"name": d, "ready_turn": 1} for d in dorks]
    return st


def pinned_game(seven, rest=(FILLER,) * 12, metadata=METADATA):
    """run_simulation, one game, the shuffle pinned: ``seven`` is the opening
    hand and ``rest`` the library, drawn from its end."""
    order = list(rest) + list(seven)
    with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        return sim.run_simulation(list(order), metadata, 1)


class LandRuleTests(unittest.TestCase):
    def test_enters_tapped_rules(self):
        cases = [
            # "This land enters tapped."
            ("Ziatora's Proving Ground", [], True),
            ("Field of the Dead", [], True),
            ("Bojuka Bog", [], True),
            ("Dakmor Salvage", [], True),
            # Riveteers Overlook: "put it onto the battlefield tapped" (the basic it finds)
            ("Riveteers Overlook", [], True),
            # Pay 2 life; "unless you have two or more opponents" (four-player pod); no condition
            ("Stomping Ground", [], False),
            ("Undergrowth Stadium", [], False),
            ("Nurturing Peatland", [], False),
            ("Urza's Saga", [], False),
            # Shifting Woodland: "enters tapped unless you control a Forest"; a fetch counts
            # as the basic it finds, Yavimaya is a Forest by its own text
            ("Shifting Woodland", [], True),
            ("Shifting Woodland", ["Mountain"], True),
            ("Shifting Woodland", ["Forest"], False),
            ("Shifting Woodland", ["Overgrown Tomb"], False),        # Swamp Forest
            ("Shifting Woodland", ["Verdant Catacombs"], False),     # "a Swamp or Forest card"
            ("Shifting Woodland", ["Bloodstained Mire"], True),      # "a Swamp or Mountain card"
            ("Shifting Woodland", ["Riveteers Overlook"], False),    # "a basic Swamp, Mountain, or Forest card"
            ("Shifting Woodland", [YAVIMAYA], False),
            # Fabled Passage: the basic enters tapped; "if you control four or more lands, untap that land"
            ("Fabled Passage", ["Swamp", "Mountain"], True),
            ("Fabled Passage", ["Swamp", "Mountain", "Forest"], False),
        ]
        for name, lands, want in cases:
            with self.subTest(land=name, lands=lands):
                self.assertEqual(sim.land_enters_tapped(name, lands), want)

    def test_a_land_drop_that_enters_tapped_makes_no_mana_that_turn(self):
        # The kept seven: Dakmor Salvage and Bojuka Bog ("This land enters
        # tapped.", each {B}) and five fillers. Dakmor Salvage on turn 1 (no
        # mana), Bojuka Bog on turn 2 (one, the Salvage's), both on turn 3;
        # each turn's land drop entered tapped.
        stats = pinned_game(["Dakmor Salvage", "Bojuka Bog"] + [FILLER] * 5)
        self.assertEqual(([stats["mana_by_turn"][t] for t in (1, 2, 3)], stats["tapped_land_turns"]),
                         ([[0], [1], [2]], {1: 1, 2: 1}))

    def test_land_colours_and_yavimaya(self):
        cases = [
            ("Command Tower", [], [BRG]),       # "any color in your commander's color identity"
            ("City of Brass", [], [BRG]),       # "one mana of any color"
            ("Blood Crypt", [], [BR]),
            ("Nurturing Peatland", [], [BG]),
            ("Dakmor Salvage", [], [B]),
            ("Wooded Foothills", [], [BRG]),    # Stomping Ground, Overgrown Tomb, Blood Crypt among its finds
            ("Strip Mine", [], [C]),
            # "Each land is a Forest in addition to its other land types.": {G} too
            ("Strip Mine", [YAVIMAYA], [C | G]),
            ("Blood Crypt", [YAVIMAYA], [BRG]),
            (YAVIMAYA, [YAVIMAYA], [G]),
        ]
        for name, lands, want in cases:
            with self.subTest(land=name, lands=lands):
                self.assertEqual(sim.compute_land_sources(name, lands), want)

    def test_urzas_saga_makes_colourless_on_two_turns_then_leaves(self):
        # Played on turn 1: chapter I's "{T}: Add {C}." on turns 1 and 2;
        # chapter III resolves after turn 3's draw step and the Saga is
        # sacrificed: no land and no mana on turn 3.
        st = state(["Urza's Saga"])
        for turn in (1, 2, 3):
            st.play_turn(turn)
        self.assertEqual(([pool.total for pool in st.mana_per_turn], st.battlefield_lands), ([1, 1, 0], []))

    def test_glacial_chasm_and_lotus_field_are_never_played(self):
        # The kept seven: Glacial Chasm, Lotus Field, Swamp, Mountain and three
        # fillers. Neither counts as a land (two in the opening hand) nor is
        # played: Swamp on turn 1, Mountain on turn 2, no land on turn 3.
        stats = pinned_game(["Glacial Chasm", "Lotus Field", "Swamp", "Mountain"] + [FILLER] * 3)
        self.assertEqual((dict(stats["hand_land_counts"]), [stats["mana_by_turn"][t] for t in (1, 2, 3)]),
                         ({2: 1}, [[1], [2], [2]]))


class LandEntryTests(unittest.TestCase):
    """Every land of the deck is played through the run by the mana-table
    guard (tests/test_mana_simulation_tables.py)."""

    def test_the_colourless_lands_make_colourless(self):
        # Strip Mine and Command Beacon: "{T}: Add {C}."; Field of the Dead:
        # "This land enters tapped." and "{T}: Add {C}.". The three in the
        # kept seven: Strip Mine and Command Beacon (untapped, equal rank,
        # the later name first) on turns 1 and 2, the Field on turn 3,
        # tapped: 1, 2, 2, then 3 mana, none of a colour.
        stats = pinned_game(["Strip Mine", "Command Beacon", "Field of the Dead"] + [FILLER] * 4)
        self.assertEqual(([stats["mana_by_turn"][t][0] for t in (1, 2, 3, 4)],
                          [stats[f"{c}_by_turn"][4][0] for c in "wubrg"]),
                         ([1, 2, 2, 3], [0, 0, 0, 0, 0]))

    def test_a_land_with_no_entry_stops_the_run_before_it_is_drawn(self):
        # A made-up land at the bottom of the library, under thirteen
        # fillers: the seven and ten draws never reach it. The run stops on
        # it all the same, naming the card and the module.
        metadata = copy.deepcopy(METADATA)
        metadata["Made-up Land"] = {"type_line": "Land", "oracle_text": "{T}: Add {C}.", "cmc": 0}
        with self.assertRaisesRegex(ValueError, r"mana_simulation_scorched_orbit: Made-up Land"):
            pinned_game(["Swamp"] * 3 + [FILLER] * 4, ["Made-up Land"] + [FILLER] * 13, metadata=metadata)


class RampTests(unittest.TestCase):
    def test_each_search_puts_its_land_where_its_text_says(self):
        # (spell, lands that pay for it, library under the draw, land put, tapped)
        cases = [
            # "Search your library for a Forest card, put that card onto the battlefield"
            ("Nature's Lore", ["Forest", "Swamp"], ["Stomping Ground"], "Stomping Ground", False),
            # Ziatora's Proving Ground: "This land enters tapped."
            ("Three Visits", ["Forest", "Swamp"], ["Ziatora's Proving Ground"], "Ziatora's Proving Ground", True),
            # "a Plains, Island, Swamp, or Mountain card, put it onto the battlefield tapped"
            ("Farseek", ["Forest", "Swamp"], ["Blood Crypt"], "Blood Crypt", True),
            # Genesis Device: "a basic land card or Planet card, put it onto the battlefield tapped"
            ("Genesis Device", ["Forest"] * 3, ["Mountain"], "Mountain", True),
        ]
        for spell, lands, under, put, tapped in cases:
            with self.subTest(spell=spell):
                st = state([spell], lands=lands, library=under + [FILLER] * 5)
                st.play_turn(2)
                self.assertEqual((spell in st.hand, st.battlefield_lands[len(lands):],
                                  len(lands) in st.tapped_lands), (False, [put], tapped))

    def test_farseek_finds_no_forest(self):
        # A Forest is not "a Plains, Island, Swamp, or Mountain card": Farseek
        # stays in the hand.
        st = state(["Farseek"], lands=["Forest", "Swamp"], library=["Forest"] + [FILLER] * 5)
        st.play_turn(2)
        self.assertEqual((st.hand.count("Farseek"), st.battlefield_lands), (1, ["Forest", "Swamp"]))

    def test_harrow_is_read_as_one_untapped_basic_and_needs_a_land(self):
        # Read net of "sacrifice a land": three Forests pay {2}{G}; one Swamp
        # of the two in the library enters untapped and no land leaves. With
        # no land on the battlefield (Sol Ring and Birds of Paradise pay its
        # cost) it is not cast: it needs a land to sacrifice.
        st = state(["Harrow"], lands=["Forest"] * 3, library=["Swamp", "Swamp"] + [FILLER] * 5)
        st.play_turn(2)
        no_land = state(["Harrow"], rocks=["Sol Ring"], dorks=["Birds of Paradise"],
                        library=["Swamp"] + [FILLER] * 5)
        no_land.play_turn(2)
        self.assertEqual(
            (st.battlefield_lands, st.tapped_lands, st.library.count("Swamp"),
             no_land.hand.count("Harrow"), no_land.battlefield_lands),
            (["Forest"] * 3 + ["Swamp"], set(), 1, 1, []))


class CreatureManaTests(unittest.TestCase):
    def test_birds_of_paradise_makes_mana_from_the_next_turn(self):
        # "{T}: Add one mana of any color." Cast on turn 2 off a Forest, it
        # adds nothing that turn and one mana of B/R/G on turn 3.
        st = state(["Birds of Paradise"], lands=["Forest"])
        st.play_turn(2)
        self.assertEqual((st.mana_per_turn[-1].sources, st.compute_mana_pool(3).sources), ([G], [G, BRG]))

    def test_birds_of_paradise_through_the_turn_loop(self):
        # The kept seven: Forest, Swamp, Birds of Paradise and four fillers.
        # Swamp on turn 1 (the Birds need {G}); Forest on turn 2, the Birds
        # cast off it: two mana that turn, three from turn 3.
        stats = pinned_game(["Forest", "Swamp", "Birds of Paradise"] + [FILLER] * 4)
        self.assertEqual([stats["mana_by_turn"][t] for t in (1, 2, 3, 4)], [[1], [2], [3], [3]])

    def test_mana_this_module_does_not_read_is_not_cast(self):
        # Landfall (Lotus Cobra, Nissa, Koth, the Geomancer) and a
        # sacrificed land (Evendo Brushrazer): with six lands to pay for all
        # of them, none is cast as a mana creature (the hand also holds the
        # turn's draw).
        creatures = ["Lotus Cobra", "Nissa, Resurgent Animist", "Koth, the Geomancer", "Evendo Brushrazer"]
        st = state(creatures, lands=["Forest", "Forest", "Swamp", "Mountain", "Command Tower", "City of Brass"])
        st.play_turn(5)
        self.assertEqual((st.battlefield_dorks, [c for c in creatures if c in st.hand]), ([], creatures))


class CostTests(unittest.TestCase):
    def test_hearthhull_is_castable_with_one_of_each_colour_and_one_more(self):
        # {1}{B}{R}{G}. Command Tower, Swamp, Mountain and Forest: castable on
        # turn 4, the fourth land. Swamp, Swamp, Mountain and Strip Mine make
        # no {G}: never castable.
        self.assertEqual(METADATA["Hearthhull, the Worldseed"]["mana_cost"], "{1}{B}{R}{G}")
        jund = pinned_game(["Swamp", "Mountain", "Forest", "Command Tower"] + [FILLER] * 3)
        no_green = pinned_game(["Swamp", "Swamp", "Mountain", "Strip Mine"] + [FILLER] * 3)
        self.assertEqual(([jund["commander_by_turn"][t] for t in range(1, 11)],
                          [no_green["commander_by_turn"][t] for t in range(1, 11)]),
                         ([0, 0, 0, 1, 1, 1, 1, 1, 1, 1], [0] * 10))

    def test_deathrite_shaman_castable_through_the_turn_loop(self):
        # Deathrite Shaman ({B/G}) in the kept seven, never cast here, with
        # two lands that make no {G} (the filler, {2}{G}, is never castable):
        # with a Swamp (played on turn 1) it is castable every turn; with a
        # Mountain and Strip Mine ({R}, {C}) never.
        swamp = pinned_game(["Swamp", "Mountain", "Deathrite Shaman"] + [FILLER] * 4)
        no_black = pinned_game(["Mountain", "Strip Mine", "Deathrite Shaman"] + [FILLER] * 4)
        self.assertEqual(([swamp["castable_spell_by_turn"][t] for t in range(1, 11)],
                          [no_black["castable_spell_by_turn"][t] for t in range(1, 11)]),
                         ([1] * 10, [0] * 10))

    def test_deathrite_shaman_hybrid_symbol_is_one_black_or_green_mana(self):
        cost = METADATA["Deathrite Shaman"]["mana_cost"]
        self.assertEqual(cost, "{B/G}")
        cases = [([B], True), ([G], True), ([BRG], True), ([R], False), ([C], False), ([R, C], False)]
        for sources, want in cases:
            with self.subTest(sources=[sorted(s) for s in sources]):
                st = state(["Deathrite Shaman"])
                self.assertEqual(sim.can_cast_from_hand(st, sim.ManaPool(sources)) == ["Deathrite Shaman"], want)


if __name__ == "__main__":
    unittest.main()
