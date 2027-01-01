"""The exporter's own whole-game tests that the schema can say, replayed through
the Blood goldfish: every listed binary (``goldfish_run.STAGES``).

    uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_goldfish_replayed.py

Each test runs unchanged, but the record it is handed is the binary's: so its own
literals judge the binary first. Once it has ended, the record, the questions and the
counts of work are held to Python's. Its game goes to the binary as it was dealt, a
hand and a library.

Of the sixteen of REPLAYED ten hold a figure of the game; a wrong record can fail the
other six only by its difference from Python's (mutations_goldfish_step1_run8.txt).

Which tests: bench/goldfish_test_inventory.py. 37 deal their own game ("now"); the
ten others take what Python's generator gives them ("unpinned"), and the hand that
each game started from is replayed. Two play thousands of games, each its own run of
the binary: only with BLOOD_PARITY_GAMES at the export's 10,000 or more, and then this
file took 294 s with step 3's first binary and 23 counters of searches, and 831 s with its
second and 44 (goldfish_replayed_step3_run2.txt, _run3.txt; the counting is quicker since: 452 s for
147 tests with four binaries in step 5, goldfish_replayed_step5_figures-1_run1.txt); in step 2, of 49 tests on two binaries, 145 s and 106 s
(goldfish_replayed_run1.txt, _run2.txt). The rest replace a function inside the game or hold what the tables do not
(``goldfish_tables.Unsupported``), and the inventory counts those refusals.
"""

import importlib
import sys
from dataclasses import asdict
from functools import wraps
from unittest.mock import patch

import pytest

import goldfish_reference
import goldfish_run
import goldfish_tables
import goldfish_trace
import run
from goldfish_records import EXPORTED, GOLDFISH_GAMES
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
# Those with a part of the tables that came with zada-hedron-grinder: the binary before it refuses them.
SINCE_ZADA = {
    "ManaModelGoldfishTests.test_a_cast_trigger_adds_mana_for_the_next_spell": 1,
    "ManaRoundOneGoldfishTests.test_a_reachable_combo_line_keeps_its_mana_creature_home": 1,
    "ManaRoundTwoGoldfishTests.test_a_reachable_assembly_keeps_its_mana_creature_home": 1,
    "ManaRoundThreeGoldfishTests.test_a_cast_never_held_back_still_keeps_the_gate_when_it_can": 1,
    "ManaRoundThreeGoldfishTests.test_a_filler_pays_with_the_payment_that_keeps_the_gate": 1,
    "ManaRoundThreeGoldfishTests.test_a_line_piece_keeps_the_rest_of_its_line": 1,
    "HeldForComboTests.test_a_held_spell_with_a_land_back_is_still_played_as_its_land": 16,
    "HeldForComboTests.test_a_permanent_tutor_is_held_by_a_table_lines_slot_alone": 32,
    "HeldForComboTests.test_a_permanent_tutor_is_held_by_an_alternative_alone": 32,
    "HeldForComboTests.test_one_reading_of_the_routes_decides_the_hold_and_the_paid_mulligans_keep": 32,
    "HeldForComboTests.test_reassembling_skeleton_is_cast_on_turn_two_as_the_line_piece_it_is": 16,
    "HeldForComboTests.test_the_soul_stone_is_cast_on_turn_two_and_makes_black": 16,
    "CommanderBeforeDearerSourceTests.test_a_credited_reducer_dearer_than_the_commander_still_goes_first": 32,
    "CommanderBeforeDearerSourceTests.test_a_reducer_can_make_the_commander_the_cheaper": 32,
    # What Python's generator deals them.
    "SpellLandCardCompositionExportTests.test_zada_publishes_valakut_awakening_as_a_land": 16,
    "MonteCarloAssemblyTests.test_fast_two_card_combo_with_tutors_scores_high": 1500,
    "MonteCarloAssemblyTests.test_tutors_strictly_increase_assembly": 3000,
}
# Those with a part that came with broodfire-hatchery.
SINCE_BROODFIRE = {
    "ManaModelGoldfishTests.test_a_typed_fetch_puts_a_land_of_its_types_onto_the_battlefield": 1,
    "CombatModifierGoldfishTests.test_a_mana_creature_aggravated_assault_needs_stays_home_for_it": 1,
    "CombatModifierGoldfishTests.test_aggravated_assault_is_paid_from_the_remaining_pool": 2,
    "CombatModifierGoldfishTests.test_aggravated_assault_repeats_while_the_pool_allows": 2,
    "CombatModifierGoldfishTests.test_annie_doubles_the_aurelia_and_tifa_triggers": 4,
    "CombatModifierGoldfishTests.test_aurelia_adds_one_extra_combat_per_turn": 2,
    "CombatModifierGoldfishTests.test_four_combat_phases_is_the_cap": 1,
    "CombatModifierGoldfishTests.test_raphael_doubles_every_phase": 2,
    "CombatModifierGoldfishTests.test_tifa_needs_a_printed_power_seven_attacker": 2,
    "CombatModifierGoldfishTests.test_tifa_only_triggers_from_the_first_combat_phase": 1,
    "CombatModifierGoldfishTests.test_unconfigured_deck_runs_one_unmodified_combat": 2,
    "CombatModifierGoldfishTests.test_xenagos_doubles_one_attacker_per_phase": 1,
    "CombatModifierGoldfishTests.test_zopandrel_compounds_across_the_turns_combat_phases": 2,
    "CommanderBeforeDearerSourceTests.test_the_great_henge_waits_only_above_the_commanders_cost": 48,
}


HATCHING = goldfish_run.playing("broodfire-hatchery")


@pytest.fixture(scope="module")
def helpers():
    # The tests take the exporter by this name: theirs is the one that the reference plays.
    with patch.dict(sys.modules, {"scripts.export_simulation_results": exporter}):
        return [importlib.import_module(f"tests.{name}") for name in (
            "test_export_simulation_results_helpers", "test_combo_assembly")]


def replaying(binary, replayed: list):
    """Python's ``simulate_goldfish_game``, each game of which the binary plays again from the hand and the library
    it started with. What the binary gives is returned, in Python's shape, and beside Python's own put in
    ``replayed``."""
    play = exporter.simulate_goldfish_game

    @wraps(play)
    def simulate(decklist, context, threshold):
        starts, mulligan = [], exporter.commander_mulligan_goldfish

        def dealt(*args):
            library, hand = mulligan(*args)
            starts.append(([*hand], [*library]))
            recorder.begin()        # the binary is given the hand that was kept: the work of keeping it is none of its
            return library, hand
        with patch.object(exporter, "commander_mulligan_goldfish", dealt), goldfish_trace.recorded() as recorder:
            python = goldfish_reference.game_of(*play(decklist, context, threshold), 0, recorder.work(True))
        [(hand, library)] = starts
        names = goldfish_tables.card_names(context)
        hand, library = ([names.index(card) for card in cards] for cards in (hand, library))
        tables = goldfish_tables.tables_of([names[card] for card in hand + library], context, threshold)
        request = request_of(tables, [Dealt(games=[Start(hand=hand, library=library)])], "full")
        [[found]] = goldfish_run.played(binary, request).answer.chunks
        replayed.append((found, *goldfish_run.as_counted_by(binary, [python], [found])))
        by_turn = {turn: {field: float(value) if field in goldfish_reference.FLOATS else value
                          for field, value in zip(TURN_FIELDS, values)}
                   for turn, values in enumerate(found.turns, 1)}
        return by_turn, found.assembly
    return simulate


@pytest.mark.parametrize("test, games, label", [
    (test, games, label) for tests, labels in (
        (REPLAYED, goldfish_run.STAGES), (SINCE_ZADA, goldfish_run.playing("zada-hedron-grinder")),
        (SINCE_BROODFIRE, HATCHING))
    for test, games in tests.items() for label in labels if games < 1000 or GOLDFISH_GAMES == EXPORTED])
def test_the_binary_passes_the_exporters_own_test(helpers, test, games, label):
    group, name = test.split(".")
    binary, replayed = run.binary_of(label, stages=goldfish_run.STAGES), []
    with patch.object(exporter, "simulate_goldfish_game", replaying(binary, replayed)):
        [tests] = [vars(module)[group] for module in helpers if group in vars(module)]
        tests(name).debug()
    # Only now, so that it is the exporter's own test that judges the binary's record first.
    assert len(replayed) == games
    for found, python in replayed:
        assert asdict(found) == asdict(python), "the binary's record is not Python's"


# --- Two hands of the exporter's tests that replace functions inside the game, which the binary cannot be given ---


def deals(label: str, combats: list[float], decklist: list[str], context: dict, hand: list[str],
          library: list[str]) -> None:
    """Whether the turns' combats deal this in the binary's game from this hand; then, whether its record, questions
    and counts are Python's."""
    replayed: list = []
    play = replaying(run.binary_of(label, stages=goldfish_run.STAGES), replayed)
    with patch.object(exporter, "commander_mulligan_goldfish", lambda *_: ([*library], [*hand])):
        by_turn, _ = play(decklist, context, 6)
    assert [by_turn[turn]["combat"] for turn in range(1, 7)] == combats
    [(found, python)] = replayed
    assert asdict(found) == asdict(python), "the binary's record is not Python's"


@pytest.mark.parametrize("label", HATCHING)
def test_a_hatch_draws_and_its_card_waits_for_the_next_turn_on_the_binary(helpers, label):
    """The hand of GreatHengeHatchTests' test of that name, which holds that turn 2 hatches Bear 37 and that Probe
    Cheap A, drawn off it, is cast with Probe Cheap B in turn 3. By hand, off those: Bear 37 ({9}: 8, and the Henge's
    counter) attacks from turn 3: 9. The two of {1}, of 1 and a counter each, attack from turn 4, with the Bear that
    turn 3 hatches: 9 + 2 + 2 + 9. Each turn after it one Bear more. The commander is tapped for her Egg each turn."""
    harness = vars(helpers[0])["HatchEngineGoldfishTests"]
    metadata = harness._metadata(harness, 1)
    metadata["The Great Henge"] = metadata["Ashnod's Altar"] | {"name": "The Great Henge",
                                                                "type_line": "Legendary Artifact"}
    for name in ("Probe Cheap A", "Probe Cheap B"):
        metadata[name] = metadata["Bear 0"] | {"name": name, "type_line": "Creature \u2014 Elf", "mana_cost": "{1}",
                                               "cmc": 1}
    start = ["Forest"] * 6 + ["Mana Crystal"] * 3
    hand = [*start, "Ashnod's Altar", "The Great Henge"]
    library = [*harness.FILLERS, *harness.BEARS[:37], "Probe Cheap B", "Probe Cheap A", "Bear 37", "Bear 38", "Bear 39"]
    decklist = [*start, *harness.FREE_PERMANENTS, "The Great Henge", "Probe Cheap A", "Probe Cheap B", *harness.BEARS,
                *harness.FILLERS]
    entries = [{"name": name, **vars(helpers[0])["FIXTURE_ROLE"]} for name in decklist]
    context = exporter.build_goldfish_context(decklist, {"decklist": entries}, metadata, harness.COMMANDER, ["G"],
                                              harness.DECK_ID)
    deals(label, [0, 0, 9, 22, 31, 40], decklist, context, hand, library)


@pytest.mark.parametrize("label", HATCHING)
def test_elesh_norn_doubles_the_trigger_her_own_entry_included_on_the_binary(helpers, label):
    """The hand of GreatHengeEntryTests' test of that name, which holds that she has 5 of combat in turn 3, and the
    One Drop that she drew, cast the same turn, 3. Both attack from turn 4, and nothing else can be cast."""
    huge = "Probe Henge Huge"
    hand = ["Forest"] * 4 + ["The Great Henge", "Elesh Norn, Mother of Machines", huge]
    library = [huge] * 30 + ["Probe Henge One Drop", huge, huge, huge]
    context = exporter.build_goldfish_context(hand + library, {"decklist": []}, vars(helpers[0])["HENGE_METADATA"],
                                              "Probe Dragon Commander", ["G"], "synthetic-henge")
    deals(label, [0, 0, 0, 8, 8, 8], hand + library, context, hand, library)
