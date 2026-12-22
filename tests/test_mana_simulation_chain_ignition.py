"""scripts/mana_simulation_chain_ignition.py through its public functions.

Expected values are read off the card texts (data/card-metadata.json,
2026-11-30): Sol Ring {1}, adds {C}{C}; Arcane Signet {2}, one mana of the
commander's colour identity (blue or red); Talisman of Creativity {2}, {C}, or
{U} or {R} for 1 life (the module counts it as {U} or {R}); Thought Vessel {2},
adds {C}; Lotus Petal {0}, sacrificed for one mana of any colour (the module
credits it on the turn it is cast only). Island adds {U}. A rock's mana can pay
for the next rock the turn it enters; mana spent on one rock cannot pay for
another. Mox Amber {0}, "{T}: Add one mana of any color among legendary
creatures and planeswalkers you control.", is outside the rock table: it makes
{U} or {R} once Vivi is out (its games are in
tests/test_mana_simulation_mana_cards.py).

Lands (data/card-metadata.json, 2026-12-21): Reflecting Pool, "{T}: Add one
mana of any type that a land you control could produce." By the card's
rulings (inventory of the mana-table fix, Scryfall rulings 2025-07-25) a
tapped land counts, costs are ignored, and the Pool makes nothing with no
other land; rocks are not lands. Valakut Stoneforge (the land face of Valakut
Awakening): "This land enters tapped." and "{T}: Add {R}." Cascade Bluffs:
"{T}: Add {C}." and "{U/R}, {T}: Add {U}{U}, {U}{R}, or {R}{R}." (the module's
stated reading, kept: flexible while another coloured source is untapped,
colourless otherwise). Polluted Delta: "Search your library for an Island or
Swamp card, put it onto the battlefield". Vivi Ornitier costs {1}{U}{R};
Hullbreaker Horror ({5}{U}{U}) is the filler of the whole-run games, never a
land and never cast there. Mountain adds {R}. Chaos Warp costs {2}{R} and
Isochron Scepter {2}: spells the module never casts, read by its "a spell
castable" figure.

The spendable-mana reading (owner-approved plan, decisions 2 and 3,
2026-11-30): the pool is looked at after the land drop and after each card
paid for, Vivi last; the turn's total and each colour are the highest over those
points, and Vivi and "a spell castable" count when payable at one of them.
The module pays a generic cost with {C} first, then {U}, then {R}, then mana
of either colour.
"""

import copy
import importlib
import json
import unittest
from pathlib import Path
from unittest.mock import patch

sim = importlib.import_module("scripts.mana_simulation_chain_ignition")
ROOT = Path(__file__).resolve().parent.parent
METADATA = json.loads((ROOT / "data" / "card-metadata.json").read_text())
DECK = json.loads((ROOT / "data" / "commanders" / "chain-ignition" / "deck.json").read_text())
FILLER = "Brainstorm"   # never a land drop or a mana card here
RUN_FILLER = "Hullbreaker Horror"
POOL = "Reflecting Pool"
STONEFORGE = "Valakut Awakening // Valakut Stoneforge"


def state(hand, lands=(), library=(FILLER,) * 5):
    """A game state with this hand and these lands (all untapped), and
    ``library`` drawn from its end."""
    names = set(hand) | set(lands) | set(library)
    land_set = {n for n in names if sim.is_land_card(n, METADATA)}
    st = sim.GameState(list(library), METADATA, land_set)
    st.library = list(library)
    st.hand = list(hand)
    st.battlefield_lands = list(lands)
    return st


class RockCastTests(unittest.TestCase):
    def test_every_rock_the_deck_runs_is_cast(self):
        # Three Islands, no land drop. Each rock of the rock table that the
        # deck lists, alone in the hand, is cast. The turn's points, as
        # ({U}, {C}, either colour) counts: the three Islands, then what is
        # left of them after the rock's cost plus the rock's mana; with Lotus
        # Petal, whose mana can be Vivi's {R}, a third: she is paid for
        # ({1}{U}{R}) and one {U} is left. It reads
        # the module's point list, not a run result: the point after the
        # rock is the state no run result shows (a turn's figures are its
        # highest points), and it is what each rock's cost and mana come
        # down to.
        deck_rocks = sorted({c["name"] for c in DECK["decklist"]} & set(sim.ROCK_DEFS))
        expected = {"Arcane Signet": [(3, 0, 0), (1, 0, 1)], "Lotus Petal": [(3, 0, 0), (3, 0, 1), (1, 0, 0)],
                    "Sol Ring": [(3, 0, 0), (2, 2, 0)], "Talisman of Creativity": [(3, 0, 0), (1, 0, 1)],
                    "Thought Vessel": [(3, 0, 0), (1, 1, 0)]}
        self.assertEqual(deck_rocks, sorted(expected))
        for rock in deck_rocks:
            with self.subTest(rock=rock):
                st = state([rock], lands=["Island"] * 3)
                st.play_turn()
                points = [(p.U, p.C, p.flexible) for p in st.points_per_turn[-1]]
                self.assertEqual((st.battlefield_rocks, rock in st.hand, points),
                                 ([rock], False, expected[rock]))

    def test_a_rock_is_cast_only_when_its_cost_is_paid(self):
        cases = [
            # Exactly the cost: cast.
            ("Lotus Petal", 0, True),            # {0}
            ("Sol Ring", 1, True),               # {1}
            ("Arcane Signet", 2, True),          # {2}
            ("Talisman of Creativity", 2, True),  # {2}
            ("Thought Vessel", 2, True),         # {2}
            # One mana short: not cast.
            ("Sol Ring", 0, False),
            ("Arcane Signet", 1, False),
            ("Talisman of Creativity", 1, False),
            ("Thought Vessel", 1, False),
        ]
        for rock, islands, cast in cases:
            with self.subTest(rock=rock, islands=islands):
                st = state([rock], lands=["Island"] * islands)
                st.play_turn()
                self.assertEqual(rock in st.battlefield_rocks, cast)

    def test_mana_spent_on_a_rock_does_not_pay_for_the_next(self):
        cases = [
            # Two Islands pay Arcane Signet; its one mana alone cannot pay
            # Thought Vessel's {2}.
            (2, ["Arcane Signet", "Thought Vessel"], ["Arcane Signet"]),
            # Island pays Sol Ring; Sol Ring's {C}{C} pays Arcane Signet.
            (1, ["Sol Ring", "Arcane Signet"], ["Sol Ring", "Arcane Signet"]),
            # No land: Lotus Petal's one mana pays Sol Ring.
            (0, ["Lotus Petal", "Sol Ring"], ["Lotus Petal", "Sol Ring"]),
        ]
        for islands, hand, want in cases:
            with self.subTest(islands=islands, hand=hand):
                st = state(hand, lands=["Island"] * islands)
                st.play_turn()
                self.assertEqual(st.battlefield_rocks, want)

    def test_a_card_outside_the_rock_table_is_not_cast_as_a_rock(self):
        # Mox Amber (in the deck, outside the table) and Fellwar Stone (not in
        # the deck) are not in the rock table. With three Islands the Mox
        # ({0}) leaves the hand by its own step, with a point of its own (the
        # same three {U}), and the Stone stays in it. The hand, the rocks out
        # and the points are the state no run result shows: with no
        # legendary creature out the Mox makes no mana.
        for card, in_hand, points in (("Mox Amber", False, [3, 3]), ("Fellwar Stone", True, [3])):
            with self.subTest(card=card):
                st = state([card], lands=["Island"] * 3)
                st.play_turn()
                self.assertEqual((st.battlefield_rocks, card in st.hand, [p.U for p in st.points_per_turn[-1]],
                                  [p.total for p in st.points_per_turn[-1]]), ([], in_hand, points, points))

    def test_mox_amber_makes_mana_the_turn_vivi_is_cast(self):
        # Two Islands and a Mountain, 3; the Mox ({0}) adds nothing yet; Vivi
        # ({1}{U}{R}) takes all three, and the Mox then makes one {U} or {R}.
        # The points, as ({U}, {R}, {C}, either colour): the last is the
        # state no run result shows, below the turn's highest.
        st = state(["Mox Amber"], lands=["Island", "Island", "Mountain"])
        st.play_turn()
        self.assertEqual([(p.U, p.R, p.C, p.flexible) for p in st.points_per_turn[-1]],
                         [(2, 1, 0, 0), (2, 1, 0, 0), (0, 0, 0, 1)])


def pinned_game(seven, rest=(RUN_FILLER,) * 12):
    """run_simulation, one game, the shuffle pinned: ``seven`` is the opening
    hand and ``rest`` the library, drawn from its end (turn 1 draws
    ``rest[-1]``)."""
    order = list(rest) + list(seven)
    with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        return sim.run_simulation(list(order), METADATA, 1)


def by_turn(stats, key, turns):
    return [stats[key][t] for t in turns]


class ReflectingPoolTests(unittest.TestCase):
    def test_the_pool_reads_the_other_lands_tapped_ones_included(self):
        # The kept seven: Reflecting Pool, Valakut Awakening // Valakut
        # Stoneforge and five fillers. Turn 1: the Pool (the modal land is
        # played last); it is the only land, so it makes nothing. Turn 2:
        # Valakut Stoneforge enters tapped; the Pool makes {R}, the one type
        # the Stoneforge could produce. Turn 3: the Stoneforge {R} and the
        # Pool {R}: two red, no blue.
        stats = pinned_game([POOL, STONEFORGE] + [RUN_FILLER] * 5)
        self.assertEqual(
            (by_turn(stats, "mana_by_turn", (1, 2, 3)), by_turn(stats, "r_by_turn", (1, 2, 3)),
             by_turn(stats, "u_by_turn", (1, 2, 3)), stats["tapped_land_turns"]),
            ([[0], [1], [2]], [[0], [1], [2]], [[0], [0], [0]], {1: 0, 2: 1}))

    def test_beside_an_island_the_pool_makes_blue_only(self):
        # The kept seven: Reflecting Pool, Island and five fillers. Turn 1:
        # Island (a Pool with no other land would make nothing), one blue.
        # Turn 2: the Pool makes {U}, the one type the Island could produce:
        # two blue, no red.
        stats = pinned_game([POOL, "Island"] + [RUN_FILLER] * 5)
        self.assertEqual(
            (by_turn(stats, "mana_by_turn", (1, 2)), by_turn(stats, "u_by_turn", (1, 2)),
             by_turn(stats, "r_by_turn", (1, 2))),
            ([[1], [2]], [[1], [2]], [[0], [0]]))

    def test_a_rock_is_not_a_land_the_pool_copies(self):
        # The kept seven: Reflecting Pool, Lotus Petal, Sol Ring, Arcane
        # Signet and three fillers; no land is drawn. Turn 1: the Pool, which
        # makes nothing with no other land (0); Lotus Petal ({0}) adds one
        # mana of either colour (1, blue possible); it pays Sol Ring ({1}),
        # which adds {C}{C} (2, no blue); they pay Arcane Signet ({2}), which
        # adds one of either colour (1). Highest: 2 mana, 1 blue. Turn 2:
        # Sol Ring and Signet, 3, one of them blue.
        stats = pinned_game([POOL, "Lotus Petal", "Sol Ring", "Arcane Signet"] + [RUN_FILLER] * 3)
        self.assertEqual((by_turn(stats, "mana_by_turn", (1, 2)), by_turn(stats, "u_by_turn", (1, 2))),
                         ([[2], [3]], [[1], [1]]))

    def test_the_pool_reads_the_types_a_land_could_produce_not_what_it_is_counted_as(self):
        # Cavern of Souls: "{T}: Add {C}." and "{T}: Add one mana of any
        # color. Spend this mana only to cast a creature spell of the chosen
        # type": the module counts its mana as {C} (kept), yet it could
        # produce every colour, so the Pool beside it makes {U} or {R}.
        # Riptide Laboratory could produce {C} only: the Pool makes {C}.
        # Turn 2, both lands out untapped: (mana, blue, red).
        cavern = pinned_game([POOL, "Cavern of Souls"] + [RUN_FILLER] * 5)
        lab = pinned_game([POOL, "Riptide Laboratory"] + [RUN_FILLER] * 5)
        self.assertEqual(
            ((cavern["mana_by_turn"][2], cavern["u_by_turn"][2], cavern["r_by_turn"][2]),
             (lab["mana_by_turn"][2], lab["u_by_turn"][2], lab["r_by_turn"][2])),
            (([2], [1], [1]), ([2], [0], [0])))


class CascadeBluffsTests(unittest.TestCase):
    def test_cascade_bluffs_reads_as_before(self):
        # The module's kept reading of "{T}: Add {C}." and "{U/R}, {T}: Add
        # {U}{U}, {U}{R}, or {R}{R}.": {C} with no other coloured source
        # untapped; one {U} or {R} beside one. The Bluffs and one other land
        # in the kept seven, both out and untapped on turn 2: (mana, blue,
        # red). Beside an Island: {U} and {U} or {R}. Beside Riptide
        # Laboratory ({C}): two {C}. Beside Reflecting Pool, which makes {U}
        # or {R} (the Bluffs could produce both): two of {U} or {R}.
        cases = [("Island", ([2], [2], [1])),
                 ("Riptide Laboratory", ([2], [0], [0])),
                 (POOL, ([2], [2], [2]))]
        for other, want in cases:
            with self.subTest(other=other):
                stats = pinned_game(["Cascade Bluffs", other] + [RUN_FILLER] * 5)
                self.assertEqual((stats["mana_by_turn"][2], stats["u_by_turn"][2], stats["r_by_turn"][2]), want)


def turn_two_draws(card):
    """A library whose turn-2 draw is ``card``, every other draw a filler."""
    return [RUN_FILLER] * 10 + [card, RUN_FILLER]


class SpendableManaTests(unittest.TestCase):
    """The turn's record is read at its points (module docstring).

    A rock that nets mana the turn it is cast can cast Vivi that turn: Lotus
    Petal, beside an Island and a Mountain, does (its test). Sol Ring paid
    with one of an Island and a Mountain leaves Vivi a colour short (its
    test)."""

    def test_lands_that_pay_for_a_rock_do_not_also_cast_vivi_that_turn(self):
        # The kept seven: Island, Mountain, Arcane Signet and four fillers.
        # Turn 1: Mountain; the Signet's {2} is not payable. Turn 2: Island
        # ({U}{R}, 2) pays the Signet, which adds one (1): Vivi's {1}{U}{R}
        # is payable at neither point. Turn 3 (no land): the lands and the
        # Signet, 3, Vivi payable: the Signet counts from the following turn.
        stats = pinned_game(["Island", "Mountain", "Arcane Signet"] + [RUN_FILLER] * 4)
        self.assertEqual((by_turn(stats, "mana_by_turn", (2, 3)), stats["commander_castable_turn"]),
                         ([[2], [3]], [3]))

    def test_sol_ring_off_one_land_raises_the_total_and_leaves_vivi_a_colour_short(self):
        # The kept seven: Island, Mountain and five fillers; turn 2 draws Sol
        # Ring. Turn 2: Island and Mountain ({U}{R}, 2); the Island pays Sol
        # Ring, which adds {C}{C}: {R}{C}{C} (3), no blue, so Vivi is not
        # payable. Turn 3 (no land): {U}{R}{C}{C}, 4, Vivi payable.
        stats = pinned_game(["Island", "Mountain"] + [RUN_FILLER] * 5, turn_two_draws("Sol Ring"))
        self.assertEqual(
            ((by_turn(stats, "mana_by_turn", (2, 3)), stats["u_by_turn"][2], stats["r_by_turn"][2]),
             stats["commander_castable_turn"]),
            (([[3], [4]], [1], [1]), [3]))

    def test_lotus_petal_counts_on_the_turn_it_is_used(self):
        # The kept seven: Island, Mountain and five fillers; turn 2 draws
        # Lotus Petal ({0}). Turn 2: {U}{R} (2), then the Petal's one mana of
        # either colour (3): Vivi is payable. Turn 3: the Petal is gone, 2.
        stats = pinned_game(["Island", "Mountain"] + [RUN_FILLER] * 5, turn_two_draws("Lotus Petal"))
        self.assertEqual((by_turn(stats, "mana_by_turn", (2, 3)), stats["commander_castable_turn"]),
                         ([[3], [2]], [2]))

    def test_each_colour_is_read_at_its_own_highest_point(self):
        # The kept seven: Island, Island, Talisman of Creativity and four
        # fillers. Turn 1: Island (1 mana, 1 blue, no red). Turn 2: two
        # Islands ({U}{U}: 2 blue, no red) pay the Talisman, which adds {U}
        # or {R} (1, 1 blue, 1 red): 2 mana, 2 blue, 1 red, at different
        # points. Turn 3: two Islands and the Talisman: 3, 3 blue, 1 red.
        stats = pinned_game(["Island", "Island", "Talisman of Creativity"] + [RUN_FILLER] * 4)
        self.assertEqual(
            (by_turn(stats, "mana_by_turn", (1, 2, 3)), by_turn(stats, "u_by_turn", (1, 2, 3)),
             by_turn(stats, "r_by_turn", (1, 2, 3))),
            ([[1], [2], [3]], [[1], [2], [3]], [[0], [1], [1]]))

    def test_a_spell_counts_as_castable_only_when_payable_at_one_point(self):
        # (A) The kept seven: Island, Mountain, Arcane Signet, Chaos Warp
        # ({2}{R}) and three fillers. Turn 2: Island and Mountain (2) pay the
        # Signet (1): Chaos Warp is payable at neither point. Turn 3 (no
        # land): the lands and the Signet, 3 with red: it is. (B) The kept
        # seven: Island, Sol Ring, Isochron Scepter ({2}) and four fillers.
        # Turn 1: the Island (1) cannot pay the Scepter; it pays Sol Ring,
        # whose {C}{C} can.
        signet = pinned_game(["Island", "Mountain", "Arcane Signet", "Chaos Warp"] + [RUN_FILLER] * 3)
        sol_ring = pinned_game(["Island", "Sol Ring", "Isochron Scepter"] + [RUN_FILLER] * 4)
        self.assertEqual((by_turn(signet, "castable_spell_by_turn", (1, 2, 3)),
                          sol_ring["castable_spell_by_turn"][1]),
                         ([0, 0, 1], 1))


class LandEntryTests(unittest.TestCase):
    """Every land of the deck is played through the run by the mana-table
    guard (tests/test_mana_simulation_tables.py)."""

    def test_a_colourless_land_still_reads_colourless(self):
        # Riptide Laboratory "{T}: Add {C}."; Cavern of Souls' coloured mana
        # only casts creatures of the chosen type (the module's kept {C}).
        # Both in the kept seven: turns 1 and 2 make 1 and 2, neither colour.
        stats = pinned_game(["Riptide Laboratory", "Cavern of Souls"] + [RUN_FILLER] * 5)
        self.assertEqual((by_turn(stats, "mana_by_turn", (1, 2)), by_turn(stats, "u_by_turn", (1, 2)),
                          by_turn(stats, "r_by_turn", (1, 2))),
                         ([[1], [2]], [[0], [0]], [[0], [0]]))

    def test_a_land_with_no_entry_stops_the_run_before_it_is_drawn(self):
        # A made-up land at the bottom of the library, under thirteen
        # fillers: the seven and ten draws never reach it. The run stops on
        # it all the same, naming the card and the module.
        metadata = copy.deepcopy(METADATA)
        metadata["Made-up Land"] = {"type_line": "Land", "oracle_text": "{T}: Add {C}.", "cmc": 0}
        order = ["Made-up Land"] + [RUN_FILLER] * 13 + ["Island"] * 3 + [RUN_FILLER] * 4
        with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
            with self.assertRaisesRegex(ValueError, r"mana_simulation_chain_ignition: Made-up Land"):
                sim.run_simulation(list(order), metadata, 1)

    def test_a_fetchland_is_still_played_first_and_cracked_by_name(self):
        # The kept seven: Polluted Delta, Mountain and five fillers; the
        # library's one Island card is a basic Island. Turn 1: the Delta (the
        # module plays a fetch land first) finds the Island, untapped: one
        # blue, no red. Turn 2: Mountain: one of each.
        stats = pinned_game(["Polluted Delta", "Mountain"] + [RUN_FILLER] * 5, ["Island"] + [RUN_FILLER] * 12)
        self.assertEqual((by_turn(stats, "u_by_turn", (1, 2)), by_turn(stats, "r_by_turn", (1, 2))),
                         ([[1], [1]], [[0], [1]]))


if __name__ == "__main__":
    unittest.main()
