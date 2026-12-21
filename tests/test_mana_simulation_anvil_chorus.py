"""scripts/mana_simulation_anvil_chorus.py through its public functions.

Expected values are read off the card texts (data/card-metadata.json and
tests/fixtures/goldfish_mana.json, 2026-12-21): Plains, Eiganjo, Seat of the
Empire and Minas Tirith add {W}; Windbrisk Heights and Emeria, the Sky Ruin
"This land enters tapped." and add {W}; Castle Ardenvale "This land enters
tapped unless you control a Plains." and adds {W}; Three Tree City and War
Room add {C} (Three Tree City's {2} ability is not read, a floor); the land
faces of Emeria's Call, Witch Enchanter and Razorgrass Ambush "As this land
enters, you may pay 3 life. If you don't, it enters tapped." and add {W}.
Two readings are the module's stated stand-ins, kept by the mana-table fix
(owner-approved 2026-11-30): Minas Tirith enters tapped while fewer than two
lands are out (for "unless you control a legendary creature"), and the three
modal land faces always pay the 3 life.
"""

import importlib
import json
import unittest
from pathlib import Path
from unittest.mock import patch

sim = importlib.import_module("scripts.mana_simulation_anvil_chorus")
ROOT = Path(__file__).resolve().parent.parent
METADATA = json.loads((ROOT / "data" / "card-metadata.json").read_text())
FILLER = "Swords to Plowshares"   # an instant: never a land drop or a mana card here


def pinned_game(seven, rest=(FILLER,) * 12, metadata=METADATA):
    """run_simulation (the function the exporter's chunks run), one game, the
    shuffle pinned: ``seven`` is the opening hand and ``rest`` the library,
    drawn from its end (the last card of ``rest`` is turn 1's draw)."""
    order = list(rest) + list(seven)
    with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        return sim.run_simulation(list(order), metadata, 1)


class LandTableTests(unittest.TestCase):
    """A land with no entry stops the run (owner decision 2, 2026-11-30).
    Every land of the deck is played through the run by the mana-table guard
    (tests/test_mana_simulation_tables.py)."""

    def test_a_colourless_land_still_reads_in_a_game(self):
        # The kept seven: War Room, Three Tree City and five fillers. Turn 1:
        # War Room ({C}), turn 2: Three Tree City ({C}): 1 and 2, no white.
        stats = pinned_game(["War Room", "Three Tree City"] + [FILLER] * 5)
        self.assertEqual(([stats["mana_by_turn"][t][0] for t in (1, 2)],
                          [stats["w_by_turn"][t][0] for t in (1, 2)]),
                         ([1, 2], [0, 0]))

    def test_a_land_with_no_entry_stops_the_run_before_it_is_drawn(self):
        # A made-up land with a Land type line at the bottom of the library,
        # under thirteen fillers: the seven and ten draws never reach it. The
        # run stops on it all the same, naming the card and the module.
        made_up = "Made-up Test Land"
        metadata = dict(METADATA, **{made_up: {"type_line": "Land", "cmc": 0, "mana_cost": ""}})
        with self.assertRaisesRegex(ValueError, f"mana_simulation_anvil_chorus.*{made_up}"):
            pinned_game(["Plains"] * 3 + [FILLER] * 4, rest=[made_up] + [FILLER] * 13, metadata=metadata)


if __name__ == "__main__":
    unittest.main()
