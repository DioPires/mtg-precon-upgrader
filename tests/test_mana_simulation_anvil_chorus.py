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


# A card of the deck ({5}{W}{W}{W}) that is neither a land nor a rock, and
# that no board of these games can cast.
COSTLY = "Moonshaker Cavalry"


def figures(stats, key, turns):
    return [stats[key][t][0] if isinstance(stats[key][t], list) else stats[key][t] for t in turns]


class SpendableManaTests(unittest.TestCase):
    """The reading (spendable-mana plan, stage 3, decisions 2 and 3, owner-
    approved 2026-11-30): a turn's figures are read at its points, point 0
    after the land drop and one after each rock the module pays for, each the
    pool left plus the mana of what entered that turn. Total mana and {W}
    each take their own highest point; Fíli the Pathfinder ({3}{W}) and a
    spell in the hand count as castable when one point pays for them. Card
    texts: Plains "{T}: Add {W}."; Arcane Signet {2}, one mana of the
    commander's colour identity ({W}); Sol Ring {1}, "{T}: Add {C}{C}.";
    Generous Gift {2}{W}; Pearl Medallion {2}; Tataru Taru {1}{W}; Moonshaker
    Cavalry {5}{W}{W}{W}; War Room "{T}: Add {C}."."""

    def signet_game(self):
        # The kept seven: three Plains and four Cavalries; turn 3 draws
        # Arcane Signet, turn 4 a fourth Plains.
        return pinned_game(["Plains"] * 3 + [COSTLY] * 4,
                           rest=[COSTLY] * 8 + ["Plains", "Arcane Signet", COSTLY, COSTLY])

    def test_lands_that_pay_for_a_rock_do_not_also_cast_the_commander(self):
        # Turn 3: three Plains (point 0); two pay Arcane Signet, which adds
        # {W}: {W}{W}. Highest point 3, not the four the board makes at the
        # end of the turn, and no point pays Fíli's four.
        stats = self.signet_game()
        self.assertEqual((figures(stats, "mana_by_turn", [3]), figures(stats, "commander_by_turn", [3])),
                         ([3], [0]))

    def test_the_rocks_mana_counts_from_the_next_turn(self):
        # Turn 4: four Plains and the Signet, 5 at point 0, which pays Fíli.
        stats = self.signet_game()
        self.assertEqual((figures(stats, "mana_by_turn", [4]), figures(stats, "commander_by_turn", [3, 4])),
                         ([5], [0, 1]))

    def test_sol_ring_cast_this_turn_casts_the_commander_and_raises_the_total(self):
        # Turn 3: three Plains (point 0: {W}{W}{W}); one pays Sol Ring, which
        # adds {C}{C}: {W}{W}{C}{C}, 4, which pays Fíli. {W} is read at its
        # own highest point, point 0: 3. Turn 4: four Plains and Sol Ring, 6.
        stats = pinned_game(["Plains"] * 3 + [COSTLY] * 4,
                            rest=[COSTLY] * 8 + ["Plains", "Sol Ring", COSTLY, COSTLY])
        self.assertEqual((figures(stats, "mana_by_turn", [3, 4]), figures(stats, "w_by_turn", [3]),
                          figures(stats, "commander_by_turn", [2, 3])), ([4, 6], [3], [0, 1]))

    def test_white_is_read_at_its_highest_point_when_a_rock_raises_it(self):
        # The kept seven: War Room, Sol Ring, Arcane Signet and four
        # Cavalries. Turn 1: War Room ({C}, no {W}) pays Sol Ring ({C}{C}),
        # which pays the Signet ({W}). The record: 2 mana (after Sol Ring),
        # {W} 1 (after the Signet).
        stats = pinned_game(["War Room", "Sol Ring", "Arcane Signet"] + [COSTLY] * 4, rest=[COSTLY] * 12)
        self.assertEqual((figures(stats, "mana_by_turn", [1]), figures(stats, "w_by_turn", [1])), ([2], [1]))

    def test_the_commander_payable_before_a_rock_is_paid_counts(self):
        # The kept seven: four Plains and three Cavalries; turn 4 draws
        # Arcane Signet. Turn 4: four Plains (point 0) pay Fíli's {3}{W}; two
        # then pay the Signet: {W}{W} and its {W}, 3, which do not.
        # Castable on turn 4 (and not on turn 3: three Plains).
        stats = pinned_game(["Plains"] * 4 + [COSTLY] * 3,
                            rest=[COSTLY] * 8 + ["Arcane Signet", COSTLY, COSTLY, COSTLY])
        self.assertEqual(figures(stats, "commander_by_turn", [3, 4]), [0, 1])

    def test_lands_that_pay_for_a_rock_do_not_also_make_a_spell_castable(self):
        # The kept seven: two Plains, Arcane Signet, Generous Gift ({2}{W})
        # and three Cavalries. Turn 2: {W}{W} (point 0) pay the Signet: {W}.
        # Neither point pays the Gift. Turn 3 (no land): two Plains and the
        # Signet pay it.
        stats = pinned_game(["Plains", "Plains", "Arcane Signet", "Generous Gift"] + [COSTLY] * 3,
                            rest=[COSTLY] * 12)
        self.assertEqual(figures(stats, "castable_spell_by_turn", [1, 2, 3]), [0, 0, 1])

    def test_sol_ring_cast_this_turn_makes_a_colourless_spell_castable(self):
        # The kept seven: Plains, Sol Ring, one spell and four Cavalries.
        # Turn 1: the Plains pays Sol Ring: {C}{C} pays Pearl Medallion ({2})
        # but not Tataru Taru ({1}{W}): the {W} that paid for Sol Ring is
        # spent.
        found = {}
        for spell in ("Pearl Medallion", "Tataru Taru"):
            stats = pinned_game(["Plains", "Sol Ring", spell] + [COSTLY] * 4, rest=[COSTLY] * 12)
            found[spell] = figures(stats, "castable_spell_by_turn", [1])
        self.assertEqual(found, {"Pearl Medallion": [1], "Tataru Taru": [0]})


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
