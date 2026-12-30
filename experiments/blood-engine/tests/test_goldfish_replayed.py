"""The exporter's own whole-game tests that the schema can say, replayed through
the Blood goldfish: every listed binary (``goldfish_run.STAGES``).

    uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_goldfish_replayed.py

Each test runs unchanged, but the record it is handed is the binary's: so its own
literals judge the binary first. Once it has ended, the record, the questions and the
counts of work are held to Python's. Its game goes to the binary as it was dealt, a
hand and a library.

Ten of the sixteen hold a figure of the game; a wrong record can fail the other six
only by its difference from Python's (mutations_goldfish_step1_run8.txt).

Which tests: bench/goldfish_test_inventory.py. Nine deal their own game ("now");
the seven others take what Python's generator gives them ("unpinned"), and the hand
that each game started from is replayed. The rest replace a function inside the game
or hold what the tables do not (``goldfish_tables.Unsupported``), and the inventory
counts those refusals.
"""

import importlib
import sys
from dataclasses import asdict
from unittest.mock import patch

import pytest

import goldfish_reference
import goldfish_run
import goldfish_tables
import goldfish_trace
import run
from goldfish_wire import TURN_FIELDS, Dealt, Start, request_of

exporter = goldfish_reference.exporter
# By test, how many games it plays.
REPLAYED = {
    "TurnOneDrawTests.test_the_goldfish_plays_the_land_its_turn_1_draw_took": 2,
    "ManaModelGoldfishTests.test_a_land_face_is_played_and_enters_tapped": 1,
    "ManaModelGoldfishTests.test_a_mana_creature_attacks_when_the_lands_pay": 1,
    "ManaModelGoldfishTests.test_a_mana_creature_tapped_for_a_spell_does_not_attack": 1,
    "ManaModelGoldfishTests.test_cultivate_puts_one_land_onto_the_battlefield_and_one_in_hand": 1,
    "ManaRoundOneGoldfishTests.test_an_untapped_land_from_a_ramp_spell_joins_the_turns_mana": 1,
    "ManaRoundTwoGoldfishTests.test_a_vigilant_mana_creature_is_not_tapped_while_lands_pay": 1,
    "ManaRoundThreeGoldfishTests.test_a_vigilant_mana_creature_pays_and_attacks": 1,
    "LandEntryReadingsGoldfishTests.test_genesis_device_puts_one_basic_tapped_as_it_enters": 1,
    # What Python's generator deals them.
    "TurnOneDrawTests.test_the_goldfish_methodology_states_the_turn_1_draw": 16,
    "ManaShareFigureTests.test_enrich_result_hands_the_mana_counts_to_threat_density": 16,
    "HealthFlagsFromRolesTests.test_each_role_flags_by_the_table_as_primary_and_as_secondary": 128,
    "HealthFlagsFromRolesTests.test_the_card_text_is_not_a_fallback": 16,
    "HealthFlagsFromRolesTests.test_the_face_on_the_battlefield_and_each_copy_decide_the_count": 16,
    "HealthFlagsFromRolesTests.test_the_goldfish_threat_flag_reads_neither_a_group_name_nor_a_role": 32,
    "HealthFlagsFromRolesTests.test_the_groupings_never_move_the_health_counts": 96,
}


@pytest.fixture(scope="module")
def helpers():
    # The tests take the exporter by this name: theirs is the one that the reference plays.
    with patch.dict(sys.modules, {"scripts.export_simulation_results": exporter}):
        return importlib.import_module("tests.test_export_simulation_results_helpers")


def replaying(binary, replayed: list):
    """Python's ``simulate_goldfish_game``, each game of which the binary plays again from the hand and the library
    it started with. What the binary gives is returned, in Python's shape, and beside Python's own put in
    ``replayed``."""
    play = exporter.simulate_goldfish_game

    def simulate(decklist, context, threshold):
        starts, mulligan = [], exporter.commander_mulligan_goldfish

        def dealt(*args):
            library, hand = mulligan(*args)
            starts.append(([*hand], [*library]))
            return library, hand
        with patch.object(exporter, "commander_mulligan_goldfish", dealt), goldfish_trace.recorded() as recorder:
            recorder.begin()
            python = goldfish_reference.game_of(*play(decklist, context, threshold), 0, recorder.work(True))
        [(hand, library)] = starts
        names = goldfish_tables.card_names(context)
        hand, library = ([names.index(card) for card in cards] for cards in (hand, library))
        tables = goldfish_tables.tables_of([names[card] for card in hand + library], context, threshold)
        request = request_of(tables, [Dealt(games=[Start(hand=hand, library=library)])], "full")
        [[found]] = goldfish_run.played(binary, request).answer.chunks
        replayed.append((found, python))
        by_turn = {turn: {field: float(value) if field in goldfish_reference.FLOATS else value
                          for field, value in zip(TURN_FIELDS, values)}
                   for turn, values in enumerate(found.turns, 1)}
        return by_turn, found.assembly
    return simulate


@pytest.mark.parametrize("label", goldfish_run.STAGES)
@pytest.mark.parametrize("test", REPLAYED)
def test_the_binary_passes_the_exporters_own_test(helpers, label, test):
    group, name = test.split(".")
    binary, replayed = run.binary_of(label, stages=goldfish_run.STAGES), []
    with patch.object(exporter, "simulate_goldfish_game", replaying(binary, replayed)):
        getattr(helpers, group)(name).debug()
    # Only now, so that it is the exporter's own test that judges the binary's record first.
    assert len(replayed) == REPLAYED[test]
    for found, python in replayed:
        assert asdict(found) == asdict(python), "the binary's record is not Python's"
