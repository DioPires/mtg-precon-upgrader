"""The goldfish's instruments: the count of each condition's outcomes, the
inventory of the exporter's own tests, the fields that its games show and Python's
timings (bench/goldfish_*.py).

    uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_goldfish_bench.py
"""

import copy
import dataclasses
import json
import subprocess
import sys

import pytest

import goldfish_baseline
import goldfish_fields
import goldfish_reach
import goldfish_reference
import goldfish_tables
import goldfish_test_inventory
import python_baseline
import run

BENCH = run.EXPERIMENT / "bench"


def script(name: str, *args) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(BENCH / name), *map(str, args)], capture_output=True, text=True)


# --- The outcomes of the conditions ---

TOY = """
def play(cards, deep):
    total = 0
    if not first(cards):
        return idle(cards), next(given(cards), total)
    for card in cards:
        if card and (card > 3 or deep):
            total += card if card % 2 else 0
        elif not card:
            total += 100
    while total > 100:
        total -= 1
    return [each for each in every(cards) if each > 1 if each < 5], total

def first(cards):
    for card in cards:
        if card:
            return True
    return False

def idle(cards):
    for card in cards:
        def own():
            return card
        for again in cards:
            break
    return cards

def given(cards):
    for card in cards:
        yield card

def every(cards):
    for card in cards:
        yield card

def never_named(cards):
    return cards or 1
"""


def test_each_outcome_of_a_hand_worked_function_is_counted():
    # Not reached end to end: the exporter's functions number thousands of outcomes, and only made-up ones can be
    # counted by hand.
    exporter = goldfish_reach.exporter
    before = dict(vars(exporter))
    with goldfish_reach.counted(TOY, "play") as sites:
        assert exporter.play([1, 0, 4, 5], False) == ([4], 100)
        assert exporter.play([], True) == ([], 0)
        assert exporter.play([0, 0], False) == ([0, 0], 0)
    assert vars(exporter) == before
    counts = {(site["line"], site["kind"], site["text"]): site["outcomes"] for site in sites}
    assert counts == {
        (4, "if", "not first(cards)"): {"true": 2, "false": 1},
        (6, "for", "cards"): {"empty": 0, "exhausted": 1},                      # the first play's alone
        (7, "if", "card and (card > 3 or deep)"): {"true": 2, "false": 2},      # 4 and 5; 1 and 0
        (7, "operand", "card"): {"true": 3, "false": 1},
        (7, "operand", "card > 3 or deep"): {"true": 2, "false": 1},            # not read for the 0
        (7, "operand", "card > 3"): {"true": 2, "false": 1},
        (7, "operand", "deep"): {"true": 0, "false": 1},                        # for the 1 alone
        (8, "choice", "card % 2"): {"true": 1, "false": 1},
        (9, "if", "not card"): {"true": 1, "false": 1},
        (11, "while", "total > 100"): {"true": 5, "false": 1},                  # 105 to 101; then 100
        (13, "filter", "each > 1"): {"true": 2, "false": 2},
        (13, "filter", "each < 5"): {"true": 1, "false": 1},
        (16, "for", "cards"): {"empty": 1, "exhausted": 1, "left": 1},          # the second, third and first play
        (17, "if", "card"): {"true": 1, "false": 2},
        (22, "for", "cards"): {"empty": 1, "exhausted": 1},                     # what is in it leaves the inner one
        (25, "for", "cards"): {"empty": 0, "exhausted": 0, "left": 2},
        (30, "for", "cards"): {"empty": 1, "exhausted": 0, "left": 1},          # asked for one card alone
        (34, "for", "cards"): {"empty": 0, "exhausted": 1, "left": 0},
    }


@pytest.mark.parametrize("deck_id", goldfish_reference.DECKS)
def test_the_reach_of_a_decks_games(deck_id, tmp_path):
    # The script stops unless the counting copy plays the exporter's own games: records, questions, counts of work.
    out = tmp_path / "reach.json"
    done = script("goldfish_reach.py", "--deck", deck_id, "--games", 32, "--json", out)
    assert (done.returncode, done.stderr) == (0, "")
    report = json.loads(out.read_text())
    assert (report["games"], report["seeds"][0]) == (32, 14599011)
    sites = {(site["function"], site["kind"], site["text"]): site["outcomes"] for site in report["sites"]}
    # Each game goes through its ten turns once.
    assert sites["simulate_goldfish_game", "for", "range(1, NUM_TURNS + 1)"] == {"empty": 0, "exhausted": 32}
    mulligan = sites["commander_mulligan_goldfish", "operand", "attempt < 2"]
    kept = sites["commander_mulligan_goldfish", "if", "attempt >= 2"]
    games = [game for chunk in goldfish_reference.export_chunks(32)
             for game in goldfish_reference.play(goldfish_reference.load(deck_id), chunk)[0]]
    assert mulligan["true"] == sum(game.shuffles - 1 for game in games)
    assert kept["true"] == sum(game.shuffles == 3 for game in games)
    assert f"{deck_id}, 32 games, in a line: " in done.stdout
    # A file that is there is kept.
    assert "is there already" in script("goldfish_reach.py", "--deck", deck_id, "--json", out).stderr


def test_a_counting_copy_that_plays_other_games_is_refused():
    # Not reached end to end: the exporter's own source plays the exporter's games.
    changed = goldfish_reach.SOURCE.replace("hand_only) and attempt < 2:", "hand_only) and attempt < 1:")
    assert changed != goldfish_reach.SOURCE
    with pytest.raises(SystemExit, match="anvil-chorus: the counting copy plays other games than the exporter"):
        goldfish_reach.reach("anvil-chorus", 32, changed)


# --- The fields that the games show ---


def test_the_fields_that_a_decks_games_show(tmp_path):
    out = tmp_path / "fields.json"
    done = script("goldfish_fields.py", "--games", 10, "--json", out)
    assert (done.returncode, done.stderr) == (0, "")
    found = {each["field"]: each for each in json.loads(out.read_text())["fields"]}
    # Known beforehand: a game of eleven turns is none of ten; without mana nothing is cast; no card costs {U}.
    for field, constant, all_change in (("turns + 1", False, True), ("cards.makes", False, True),
                                        ("cards.cost.U", True, False)):
        assert (found[field]["constant"], found[field]["records"]) == (constant, 20 if all_change else 0), field
    # Read off the deck: white and colourless costs, no mana source that waits a turn, no {T} ability that is used.
    assert {field for field, each in found.items() if each["constant"]} == {
        *(f"cards.cost.{pip}" for pip in "UBRGC"), "cards.mana_delay", "cards.tap_used"}
    assert not any(each["records_or_traces"] for each in found.values() if each["constant"])
    assert all(each["records"] <= each["records_or_traces"] for each in found.values())
    # Each field of a card is there, but its name: a cost, an entry and a search by their parts.
    names = {field.split(":")[0].removeprefix("cards.").split(".")[0] for field in found if field.startswith("cards.")}
    assert names == {field.name for field in dataclasses.fields(goldfish_tables.Card)} - {"name"}
    assert "  cards.cost.U: record 0, record or trace 0 (says nothing as it is)" in done.stdout


# --- The inventory ---


def test_the_inventory_puts_each_test_in_its_group(tmp_path):
    out = tmp_path / "inventory.json"
    file = python_baseline.PROJECT_ROOT / "tests" / "test_export_simulation_results_helpers.py"
    done = script("goldfish_test_inventory.py", file, "-k",
                  "test_a_land_face_is_played_and_enters_tapped or test_no_hatch_without_the_commander or "
                  "test_combat_celebrant or test_aurelia_adds or test_zada_publishes_valakut or "
                  "test_the_goldfish_methodology_states_the_turn_1_draw or "
                  "test_a_coloured_export_hands_each_turn_its_own_games", "--json", out)
    assert done.returncode == 0, done.stdout[-2000:]
    found = {name.split("::", 1)[1]: test for name, test in json.loads(out.read_text())["tests"].items()}
    # Read off each test: what it replaces and changes, and whether it deals its own hand.
    for test, group, why, tables, others, pinned in (
            ("ManaModelGoldfishTests::test_a_land_face_is_played_and_enters_tapped", "now", [], [], [], True),
            ("CombatModifierGoldfishTests::test_aurelia_adds_one_extra_combat_per_turn", "later",
             ["context combatModifiers", "context hasteSources", "context hatchEngine"], [], [], True),
            ("CombatModifierGoldfishTests::test_combat_celebrant_exerts_every_other_turn_and_sits_out", "never",
             ["combat modifier exertCombatNames"], ["COMBAT_MODIFIERS"], [], True),
            ("TurnOneDrawTests::test_the_goldfish_methodology_states_the_turn_1_draw", "unpinned", [],
             ["GOLDFISH_GAMES"], [], False),
            ("ExportManaCountsWiringTests::test_a_coloured_export_hands_each_turn_its_own_games", "never", [],
             ["GOLDFISH_GAMES", "NUM_GAMES"], ["compute_threat_density", "derive_assessment", "run_parallel"], False),
            ("HatchEngineGoldfishTests::test_no_hatch_without_the_commander", "spies", ["hatch_from_library"], [], [],
             True)):
        each = found[test]
        assert (each["group"], each["tables_changed"], each["also_replaced"], each["deal_pinned"]) == (
            group, tables, others, pinned), test
        assert set(why) <= set(each["for"]), test
    assert found["SpellLandCardCompositionExportTests::test_zada_publishes_valakut_awakening_as_a_land"][
        "group"] == "unpinned"
    assert f"{len(found)} tests play a whole game" in done.stdout


def test_what_of_a_context_is_beyond_the_schema():
    # Not reached in the run above: the tests whose games have either play thousands.
    context = copy.deepcopy(goldfish_reference.load("anvil-chorus").context)
    assert goldfish_test_inventory.beyond(context) == set()
    context["spellCostReducers"]["reducers"].update({"Absent": {"amount": "affinity", "spells": "creature"},
                                                     "Absent too": {"amount": {"W": 1}, "spells": "creature"}})
    context["assemblyLines"][0]["slots"][0]["isCommander"] = True
    assert goldfish_test_inventory.beyond(context) == {
        "reducer affinity", "reducer of another shape", "assembly slot that the commander fills"}


def test_an_inventory_of_failing_tests_is_no_inventory(tmp_path):
    # Not reached end to end on the exporter's tests: they pass.
    failing = tmp_path / "test_failing.py"
    failing.write_text("def test_no():\n    assert False\n")
    done = script("goldfish_test_inventory.py", failing, "--json", tmp_path / "inventory.json")
    assert done.returncode == 1
    assert "test_failing.py::test_no" in done.stderr
    assert not (tmp_path / "inventory.json").exists()


# --- The timings ---


def test_python_is_timed_on_both_sides_in_turn(tmp_path):
    out = tmp_path / "baseline.json"
    done = script("goldfish_baseline.py", "--decks", "anvil-chorus", "--games", 32, "--samples", 2, "--json", out)
    assert (done.returncode, done.stderr) == (0, "")
    [deck] = json.loads(out.read_text())["decks"]
    assert [(each["side"], each["warm_up"]) for each in deck["samples"]] == [
        ("processes", True), ("one_core", True), ("one_core", False), ("processes", False), ("processes", False),
        ("one_core", False)]
    exporter, anvil = goldfish_reference.exporter, goldfish_reference.load("anvil-chorus")
    native = [exporter._run_goldfish_chunk((anvil.decklist, anvil.context, 2, anvil.threshold, seed))
              for seed in range(14599011, 14599027)]
    assert deck["fingerprint"] == python_baseline.fingerprint(exporter.merge_goldfish_stats(native))
    alone, pool = (deck["figures"][side] for side in ("one_core", "processes"))
    for side in (alone, pool):
        assert len(side["cpu_s"]["samples"]) == 2
        assert 20 < side["own_peak_mib"]["median"] < 1000
    # The pool's 16 processes import the exporter each: more CPU than the games alone, and in children.
    assert pool["cpu_s"]["median"] > 2 * alone["cpu_s"]["median"]
    assert alone["largest_process_peak_mib"]["max"] == 0 < 10 < pool["largest_process_peak_mib"]["min"]


def test_samples_that_disagree_stop_the_timing():
    # Not reached end to end: a seeded game is the same in every sample.
    samples = [{"side": side, "warm_up": warm_up, "fingerprint": print_, "cpu_s": 1, "wall_s": 1, "own_peak_mib": 1,
                "largest_process_peak_mib": 1}
               for side, warm_up, print_ in (("processes", True, "a"), ("one_core", True, "a"),
                                             ("one_core", False, "a"), ("processes", False, "b"))]
    with pytest.raises(SystemExit, match="anvil-chorus: the samples do not all give the same result"):
        goldfish_baseline.result_of("anvil-chorus", samples)
    samples[-1]["fingerprint"] = "a"
    assert goldfish_baseline.result_of("anvil-chorus", samples)["fingerprint"] == "a"
