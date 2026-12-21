"""scripts/mana_simulation_zada_hedron_grinder.py through its public functions.

Expected values are read off the card texts (data/card-metadata.json and
tests/fixtures/goldfish_mana.json, 2026-12-21): Mountain adds {R}; Den of the
Bugbear "If you control two or more other lands, this land enters tapped. /
{T}: Add {R}."; Arena of Glory and Castle Embereth "This land enters tapped
unless you control a Mountain. / {T}: Add {R}."; Kher Keep "{T}: Add {C}.";
Buried Ruin "{T}: Add {C}."; Spinerock Knoll "This land enters tapped. / {T}:
Add {R}."; Sokenzan, Crucible of Defiance "{T}: Add {R}.". Cavern of Souls is
read as {R} (its coloured mana only casts creatures of the chosen type; the
module's stated reading, restricted mana left out of the mana-table fix).
"""

import importlib
import json
import unittest
from pathlib import Path
from unittest.mock import patch

sim = importlib.import_module("scripts.mana_simulation_zada_hedron_grinder")
ROOT = Path(__file__).resolve().parent.parent
METADATA = json.loads((ROOT / "data" / "card-metadata.json").read_text())
FILLER = "Lightning Bolt"   # an instant: never a land drop or a mana card here


def pinned_game(seven, rest=(FILLER,) * 12, metadata=METADATA):
    """run_simulation (the function the exporter's chunks run), one game, the
    shuffle pinned: ``seven`` is the opening hand and ``rest`` the library,
    drawn from its end (the last card of ``rest`` is turn 1's draw)."""
    order = list(rest) + list(seven)
    with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        return sim.run_simulation(list(order), metadata, 1)


def turns(stats, key, n):
    return [stats[key][t][0] for t in range(1, n + 1)]


class LandRowTests(unittest.TestCase):
    """The rows of the mana-table fix (owner-approved 2026-11-30), each
    through one pinned game of run_simulation: mana_by_turn and r_by_turn are
    the turn's highest point (no card is paid for in these games, so the mana
    after the land drop); tapped_land_turns counts the
    games whose turn-1 or turn-2 land drop entered tapped."""

    def test_den_of_the_bugbear_enters_untapped_with_fewer_than_two_other_lands(self):
        # The kept seven: Den of the Bugbear, Buried Ruin and five fillers.
        # Turn 1: the Den, untapped (no other land): {R}. Turn 2: Buried
        # Ruin: {R}{C}. Neither drop entered tapped.
        stats = pinned_game(["Den of the Bugbear", "Buried Ruin"] + [FILLER] * 5)
        self.assertEqual((turns(stats, "mana_by_turn", 2), turns(stats, "r_by_turn", 2),
                          stats["tapped_land_turns"]),
                         ([1, 2], [1, 1], {1: 0, 2: 0}))

    def test_den_of_the_bugbear_enters_tapped_with_two_other_lands(self):
        # The kept seven: two Mountains, Den of the Bugbear and four fillers.
        # Turns 1 and 2: the Mountains. Turn 3: the Den, tapped (two other
        # lands): 2. Turn 4: 3.
        stats = pinned_game(["Mountain", "Mountain", "Den of the Bugbear"] + [FILLER] * 4)
        self.assertEqual(turns(stats, "mana_by_turn", 4), [1, 2, 2, 3])

    def test_den_of_the_bugbear_counts_every_other_land_not_only_mountains(self):
        # The kept seven: Mountain, Buried Ruin and five fillers; Den of the
        # Bugbear is turn 3's draw. Turns 1 and 2: Mountain and Buried Ruin
        # (two other lands, one of them not a Mountain). Turn 3: the Den,
        # tapped: 2 mana that turn. Turn 4: 3.
        stats = pinned_game(["Mountain", "Buried Ruin"] + [FILLER] * 5,
                            rest=[FILLER] * 9 + ["Den of the Bugbear", FILLER, FILLER])
        self.assertEqual(turns(stats, "mana_by_turn", 4), [1, 2, 2, 3])

    def test_arena_of_glory_enters_untapped_with_a_mountain(self):
        # The kept seven: Mountain, Arena of Glory and five fillers. Turn 1:
        # Mountain (Arena would enter tapped with no Mountain). Turn 2: Arena,
        # untapped beside the Mountain: {R}{R}; no tapped drop.
        stats = pinned_game(["Mountain", "Arena of Glory"] + [FILLER] * 5)
        self.assertEqual((turns(stats, "mana_by_turn", 2), stats["tapped_land_turns"]),
                         ([1, 2], {1: 0, 2: 0}))

    def test_kher_keep_makes_colourless(self):
        # The kept seven: Kher Keep, Buried Ruin and five fillers. Turn 1:
        # Kher Keep, {C} (ranked with the colourless lands, before Buried
        # Ruin by name): no red. Turn 2: Buried Ruin: still no red.
        stats = pinned_game(["Kher Keep", "Buried Ruin"] + [FILLER] * 5)
        self.assertEqual((turns(stats, "mana_by_turn", 2), turns(stats, "r_by_turn", 2),
                          stats["zero_r_by_turn"][1], stats["zero_r_by_turn"][2]),
                         ([1, 2], [0, 0], 1, 1))


# A card of the deck ({3}{R}{R}) that is neither a land, a rock nor a payoff,
# and that one to four Mountains cannot cast.
COSTLY = "Siege-Gang Commander"


class OnePoolTests(unittest.TestCase):
    """Legal casts (spendable-mana plan, stage 2): the turn's Sol Ring, the
    commander and the payoffs are paid from one pool, so mana spent on one
    does not pay for another, and a payoff that was cast leaves the hand.
    Card texts: Zada, Hedron Grinder {3}{R}; Sol Ring {1}, "{T}: Add
    {C}{C}."; Expedite, Crimson Wisps and Ancestral Anger {R}; Fists of Flame
    and Ancestors' Aid {1}{R}; Mountain {R}. The module casts Zada once it can
    pay for her after Sol Ring; the engine figure counts the turns with three
    payoffs cast."""

    def test_mana_spent_on_the_commander_does_not_pay_for_a_payoff(self):
        # Turn 1: Mountain pays Expedite. Turn 3 (three Mountains) draws
        # Fists of Flame and pays it. Turn 4 draws Ancestors' Aid: four
        # Mountains pay Zada and nothing is left for the Aid. Turn 5: no
        # land; the four Mountains pay it, the third payoff.
        stats = pinned_game(["Mountain"] * 4 + ["Expedite"] + [COSTLY] * 2,
                            rest=[COSTLY] * 10 + ["Ancestors' Aid", "Fists of Flame", COSTLY, COSTLY])
        self.assertEqual([stats["engine_ready_by_turn"][t] for t in (3, 4, 5)], [0, 0, 1])

    def test_mana_spent_on_sol_ring_and_the_commander_does_not_pay_for_a_payoff(self):
        # Turn 1: Mountain pays Sol Ring; {C}{C} cannot pay a {R} payoff.
        # Turn 2: two Mountains and Sol Ring ({R}{R}{C}{C}) pay Zada, nothing
        # is left. Turn 3: no land; {R}{R} pay Expedite and Crimson Wisps.
        # Turn 4: the third, Ancestral Anger.
        stats = pinned_game(["Mountain", "Mountain", "Sol Ring", "Expedite", "Crimson Wisps", "Ancestral Anger",
                             COSTLY], rest=[COSTLY] * 12)
        self.assertEqual([stats["engine_ready_by_turn"][t] for t in (1, 2, 3, 4)], [0, 0, 0, 1])

    def test_sol_rings_mana_pays_for_the_commander_the_turn_it_enters(self):
        # Turn 1: Mountain pays Expedite. Turn 2: two Mountains pay Fists of
        # Flame. Turn 3 draws Sol Ring: a Mountain pays it; the other two and
        # its {C}{C} pay Zada, and nothing is left for Ancestors' Aid. Turn
        # 4: no land; the Aid is the third payoff.
        stats = pinned_game(["Mountain"] * 3 + ["Expedite", "Fists of Flame", "Ancestors' Aid", COSTLY],
                            rest=[COSTLY] * 9 + ["Sol Ring", COSTLY, COSTLY])
        self.assertEqual([stats["engine_ready_by_turn"][t] for t in (2, 3, 4)], [0, 0, 1])

    def test_a_payoff_that_was_cast_leaves_the_hand(self):
        # Turn 1: at point 0 the hand holds Expedite, which the Mountain pays
        # for (castable that turn, stage 3's reading). From then on the hand
        # holds only Siege-Gang Commander, which two Mountains cannot cast: no
        # castable spell on turn 2.
        stats = pinned_game(["Mountain", "Mountain", "Expedite"] + [COSTLY] * 4, rest=[COSTLY] * 12)
        self.assertEqual([stats["castable_spell_by_turn"][t] for t in (1, 2)], [1, 0])


class SpendableManaTests(unittest.TestCase):
    """The reading (spendable-mana plan, stage 3, decisions 2 and 3, owner-
    approved 2026-11-30): a turn's figures are read at its points, point 0
    after the land drop and one after each card the module pays for (Sol
    Ring, Zada, a payoff), each the pool left plus the mana of what entered
    that turn. Total mana and {R} each take their own highest point; Zada,
    Hedron Grinder ({3}{R}) and a spell in the hand of that moment count as
    castable when one point pays for them. Card texts: Mountain "{T}: Add
    {R}."; Sol Ring {1}, "{T}: Add {C}{C}."; Ruby Medallion {2}; Goblin
    Engineer {1}{R}; Siege-Gang Commander {3}{R}{R}. Sol Ring is the deck's
    one rock."""

    def test_lands_that_pay_for_a_rock_do_not_also_cast_the_commander(self):
        # The kept seven: two Mountains and five Siege-Gangs; turn 2 draws
        # Sol Ring. Turn 2: {R}{R} (point 0); one pays Sol Ring: {R}{C}{C},
        # 3: no point pays Zada's four; the board's end-of-turn four would
        # have.
        stats = pinned_game(["Mountain", "Mountain"] + [COSTLY] * 5, rest=[COSTLY] * 10 + ["Sol Ring", COSTLY])
        self.assertEqual((stats["mana_by_turn"][2][0], stats["commander_by_turn"][2]), (3, 0))

    def test_the_rocks_mana_counts_from_the_next_turn(self):
        # Turn 3 (no land drop): two Mountains and Sol Ring, 4 at point 0,
        # which pays Zada.
        stats = pinned_game(["Mountain", "Mountain"] + [COSTLY] * 5, rest=[COSTLY] * 10 + ["Sol Ring", COSTLY])
        self.assertEqual((stats["mana_by_turn"][3][0], stats["commander_by_turn"][3]), (4, 1))

    def test_sol_ring_cast_this_turn_casts_the_commander_and_raises_the_total(self):
        # The kept seven: three Mountains and four Siege-Gangs; turn 3 draws
        # Sol Ring. Turn 3: {R}{R}{R} (point 0); one pays Sol Ring:
        # {R}{R}{C}{C}, 4, which pays Zada. {R} is read at its own highest
        # point, point 0: 3.
        stats = pinned_game(["Mountain"] * 3 + [COSTLY] * 4, rest=[COSTLY] * 9 + ["Sol Ring", COSTLY, COSTLY])
        self.assertEqual((stats["mana_by_turn"][3][0], stats["r_by_turn"][3][0],
                          [stats["commander_by_turn"][t] for t in (2, 3)]), (4, 3, [0, 1]))

    def test_lands_that_pay_for_a_rock_do_not_also_make_a_spell_castable(self):
        # The kept seven: Mountain, Sol Ring, one spell and four Siege-Gangs.
        # Turn 1: the Mountain pays Sol Ring: {C}{C} pays Ruby Medallion
        # ({2}) but not Goblin Engineer ({1}{R}): the {R} is spent. The
        # board's end-of-turn {R}{C}{C} would have paid both. The turn's
        # mana is 2, not 3.
        found = {}
        for spell in ("Ruby Medallion", "Goblin Engineer"):
            stats = pinned_game(["Mountain", "Sol Ring", spell] + [COSTLY] * 4, rest=[COSTLY] * 12)
            found[spell] = (stats["mana_by_turn"][1][0], stats["castable_spell_by_turn"][1])
        self.assertEqual(found, {"Ruby Medallion": (2, 1), "Goblin Engineer": (2, 0)})


class LandTableTests(unittest.TestCase):
    """A land with no entry stops the run (owner decision 2, 2026-11-30).
    Every land of the deck is played through the run by the mana-table guard
    (tests/test_mana_simulation_tables.py), which also checks that Valakut
    Awakening // Valakut Stoneforge (an instant on its front face) is never
    played as a land."""

    def test_a_land_with_no_entry_stops_the_run_before_it_is_drawn(self):
        # A made-up land with a Land type line at the bottom of the library,
        # under thirteen fillers: the seven and ten draws never reach it. The
        # run stops on it all the same, naming the card and the module.
        made_up = "Made-up Test Land"
        metadata = dict(METADATA, **{made_up: {"type_line": "Land", "cmc": 0, "mana_cost": ""}})
        with self.assertRaisesRegex(ValueError, f"mana_simulation_zada_hedron_grinder.*{made_up}"):
            pinned_game(["Mountain"] * 3 + [FILLER] * 4, rest=[made_up] + [FILLER] * 13, metadata=metadata)


if __name__ == "__main__":
    unittest.main()
