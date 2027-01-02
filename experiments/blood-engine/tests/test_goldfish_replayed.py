"""The exporter's own whole-game tests that the schema can say, each game played again
from the tables that its request would hold (adapter/goldfish_tables.py), off the hand and
the library that it started with. No Blood binary plays the exporter's rules of today: it is
Python that plays them here, from the tables and nothing else (``goldfish_fields.playing_from``).

    uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_goldfish_replayed.py

Each test runs unchanged, but the record it is handed is that of the game played again: so its
own literals judge that one first. Once it has ended, the record, the questions and the
counts of work are held to those of the game it asked for.

Which tests: bench/goldfish_test_inventory.py (goldfish_test_inventory_catchup_run1.txt). ``DEALT``
deal their own game, and the ten of ``UNPINNED`` take what Python's generator gives them:
the hand that each game started from is played again. Forty-seven of them were on the list
before main's rules. Two play thousands of games: only with BLOOD_PARITY_GAMES at the
export's 10,000. The rest replace a function inside the game or hold what the tables do not
(``goldfish_tables.Unsupported``), and the inventory counts those refusals.

Of the 26 games of tests/test_top_tutors.py eleven are here; the others, by what the tables do not hold:
one-shot mana (05), a land that makes mana only on some boards (08, 08b), a card that takes the
next draw away (09), the ping engine (10 to 10e), an engine or a card of eternal-agony (11,
15) and of perpetual-bloom (12 to 12c, 17). Its three tests that play no game hold which decks have
such a tutor, and what is refused: both are held for the three decks in test_goldfish_tables.py.
"""

import importlib
import sys
from dataclasses import asdict
from functools import wraps
from unittest.mock import patch

import pytest

import goldfish_fields
import goldfish_reference
import goldfish_tables
import goldfish_trace
from goldfish_records import EXPORTED, GOLDFISH_GAMES
from goldfish_wire import TURN_FIELDS, Dealt, Game, Request, Start, request_of

exporter = goldfish_reference.exporter
# By test, how many games it plays.
DEALT = {
    "TurnOneDrawTests.test_the_goldfish_plays_the_land_its_turn_1_draw_took": 2,
    "ManaModelGoldfishTests.test_a_land_face_is_played_and_enters_tapped": 1,
    "ManaModelGoldfishTests.test_a_mana_creature_attacks_when_the_lands_pay": 1,
    "ManaModelGoldfishTests.test_a_mana_creature_tapped_for_a_spell_does_not_attack": 1,
    "ManaModelGoldfishTests.test_cultivate_puts_one_land_onto_the_battlefield_and_one_in_hand": 1,
    "ManaRoundOneGoldfishTests.test_an_untapped_land_from_a_ramp_spell_joins_the_turns_mana": 1,
    "ManaRoundTwoGoldfishTests.test_a_vigilant_mana_creature_is_not_tapped_while_lands_pay": 1,
    "ManaRoundThreeGoldfishTests.test_a_vigilant_mana_creature_pays_and_attacks": 1,
    "LandEntryReadingsGoldfishTests.test_genesis_device_puts_one_basic_tapped_as_it_enters": 1,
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
    # Since main's rules: what a pool remembers, the mulligan's rule, and the tutors for the next draw.
    "GoldfishPoolAnswerTests.test_a_cost_the_turn_holds_is_paid_from_the_mana_that_came_since": 1,
    "GoldfishMulliganRuleTests.test_the_second_seven_is_judged_and_the_third_is_kept_whatever_it_holds": 4,
    "TopTutorGameTests.test_01_one_piece_missing": 1,
    "TopTutorGameTests.test_02_two_pieces_missing": 1,
    "TopTutorGameTests.test_03_mana_our_own_turn_spent_does_not_pay": 1,
    "TopTutorGameTests.test_04_another_tutor_in_the_hand_supplies_the_second_piece": 1,
    "TopTutorGameTests.test_04b_one_tutor_in_one_end_step": 1,
    "TopTutorGameTests.test_06_a_mana_creature_that_attacked_does_not_pay": 1,
    "TopTutorGameTests.test_06b_a_vigilant_creature_whose_mana_was_spent_does_not_pay_again": 1,
    "TopTutorGameTests.test_07_the_card_goes_over_the_next_draw": 1,
    "TopTutorGameTests.test_13_a_commander_still_in_the_command_zone_counts": 1,
    "TopTutorGameTests.test_14_not_cast_once_a_combo_line_is_complete": 1,
    "TopTutorGameTests.test_16_between_assembly_cards_a_combo_piece_comes_first": 1,
}
UNPINNED = {
    "TurnOneDrawTests.test_the_goldfish_methodology_states_the_turn_1_draw": 16,
    "ManaShareFigureTests.test_enrich_result_hands_the_mana_counts_to_threat_density": 16,
    "HealthFlagsFromRolesTests.test_each_role_flags_by_the_table_as_primary_and_as_secondary": 128,
    "HealthFlagsFromRolesTests.test_the_card_text_is_not_a_fallback": 16,
    "HealthFlagsFromRolesTests.test_the_face_on_the_battlefield_and_each_copy_decide_the_count": 16,
    "HealthFlagsFromRolesTests.test_the_goldfish_threat_flag_reads_neither_a_group_name_nor_a_role": 32,
    "HealthFlagsFromRolesTests.test_the_groupings_never_move_the_health_counts": 96,
    "CompositionExportTests.test_zada_publishes_valakut_awakening_as_a_land": 16,
    "MonteCarloAssemblyTests.test_fast_two_card_combo_with_tutors_scores_high": 1500,
    "MonteCarloAssemblyTests.test_tutors_strictly_increase_assembly": 3000,
}


@pytest.fixture(scope="module")
def helpers():
    # The tests take the exporter by this name: theirs is the one that the reference plays.
    with patch.dict(sys.modules, {"scripts.export_simulation_results": exporter}):
        return [importlib.import_module(f"tests.{name}") for name in (
            "test_export_simulation_results_helpers", "test_combo_assembly", "test_top_tutors")]


def of_the_tables(play, request: Request) -> list[Game]:
    """The games of a request of one chunk, by Python's ``play`` from its tables."""
    [deals] = request.chunks
    with goldfish_fields.playing_from(request.tables) as deck, patch.object(exporter, "simulate_goldfish_game", play):
        return goldfish_reference.play(deck, deals, request.trace)[0]


def replaying(replayed: list, again=of_the_tables):
    """Python's ``simulate_goldfish_game``, each game of which ``again`` plays again from the hand and the library
    it started with. What that gives is returned, in Python's shape, and beside Python's own put in
    ``replayed``."""
    play = exporter.simulate_goldfish_game

    @wraps(play)
    def simulate(decklist, context, threshold):
        starts, mulligan = [], exporter.commander_mulligan_goldfish

        def dealt(*args):
            library, hand = mulligan(*args)
            starts.append(([*hand], [*library]))
            return library, hand
        names = goldfish_tables.card_names(context)
        with patch.object(exporter, "commander_mulligan_goldfish", dealt), goldfish_trace.recorded(names) as recorder:
            found = play(decklist, context, threshold)
            # It is played again from the hand that was kept: the work of keeping it is none of that game's.
            _, work = recorder.works(True)
        python = goldfish_reference.game_of(*found, 0, None, work)
        [(hand, library)] = starts
        hand, library = ([names.index(card) for card in cards] for cards in (hand, library))
        tables = goldfish_tables.tables_of([names[card] for card in hand + library], context, threshold)
        request = request_of(tables, [Dealt(games=[Start(hand=hand, library=library)])], "full")
        [found] = again(play, request)
        replayed.append((found, python))
        by_turn = {turn: {field: float(value) if field in goldfish_reference.FLOATS else value
                          for field, value in zip(TURN_FIELDS, values)}
                   for turn, values in enumerate(found.turns, 1)}
        return by_turn, found.assembly
    return simulate


@pytest.mark.parametrize("test, games", [(test, games) for tests in (DEALT, UNPINNED) for test, games in tests.items()
                                         if games < 1000 or GOLDFISH_GAMES == EXPORTED])
def test_the_tables_pass_the_exporters_own_test(helpers, test, games):
    group, name = test.split(".")
    replayed: list = []
    with patch.object(exporter, "simulate_goldfish_game", replaying(replayed)):
        [tests] = [vars(module)[group] for module in helpers
                   if group in vars(module) and vars(module)[group].__module__ == module.__name__]
        tests(name).debug()
    # Only now, so that it is the exporter's own test that judges the record first.
    assert len(replayed) == games
    for found, python in replayed:
        assert asdict(found) == asdict(python), "the record from the tables is not Python's"


@pytest.mark.parametrize("change, said", [
    (lambda game: game.turns[1].__setitem__(0, 9), "AssertionError"),       # the second turn's lands
    (lambda game: game.work.questions.append(""), "the record from the tables is not Python's")],
    ids=["a figure", "a question"])
def test_another_record_fails_the_exporters_own_test_or_the_comparison(helpers, change, said):
    # Not reached end to end: the control of the test above.
    def wrong(play, request):
        games = of_the_tables(play, request)
        change(games[0])
        return games
    replayed: list = []
    name = "test_the_goldfish_plays_the_land_its_turn_1_draw_took"
    with patch.object(exporter, "simulate_goldfish_game", replaying(replayed, wrong)), pytest.raises(
            AssertionError) as failed:
        vars(helpers[0])["TurnOneDrawTests"](name).debug()
        for found, python in replayed:
            assert asdict(found) == asdict(python), "the record from the tables is not Python's"
    assert said in repr(failed.value)


# --- Two hands of the exporter's tests that replace functions inside the game, which no request can hold ---


def deals(combats: list[float], decklist: list[str], context: dict, hand: list[str],
          library: list[str]) -> None:
    """Whether the turns' combats deal this in the game from this hand by its tables; then, whether its record,
    questions and counts are Python's."""
    replayed: list = []
    play = replaying(replayed)
    with patch.object(exporter, "commander_mulligan_goldfish", lambda *_: ([*library], [*hand])):
        by_turn, _ = play(decklist, context, 6)
    assert [by_turn[turn]["combat"] for turn in range(1, 7)] == combats
    [(found, python)] = replayed
    assert asdict(found) == asdict(python), "the record from the tables is not Python's"


def test_a_hatch_draws_and_its_card_waits_for_the_next_turn(helpers):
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
    deals([0, 0, 9, 22, 31, 40], decklist, context, hand, library)


def test_elesh_norn_doubles_the_trigger_her_own_entry_included(helpers):
    """The hand of GreatHengeEntryTests' test of that name, which holds that she has 5 of combat in turn 3, and the
    One Drop that she drew, cast the same turn, 3. Both attack from turn 4, and nothing else can be cast."""
    huge = "Probe Henge Huge"
    hand = ["Forest"] * 4 + ["The Great Henge", "Elesh Norn, Mother of Machines", huge]
    library = [huge] * 30 + ["Probe Henge One Drop", huge, huge, huge]
    context = exporter.build_goldfish_context(hand + library, {"decklist": []}, vars(helpers[0])["HENGE_METADATA"],
                                              "Probe Dragon Commander", ["G"], "synthetic-henge", made_up=True)
    deals([0, 0, 0, 8, 8, 8], hand + library, context, hand, library)
