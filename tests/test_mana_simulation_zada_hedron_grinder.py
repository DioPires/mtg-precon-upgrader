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
    the board's mana at the end of each turn; tapped_land_turns counts the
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
