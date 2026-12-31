"""The goldfish's instruments: the count of each condition's outcomes, the
inventory of the exporter's own tests, the fields that its games show and Python's
timings (bench/goldfish_*.py).

    uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_goldfish_bench.py
"""

import copy
import dataclasses
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import NamedTuple

import pytest

import goldfish_baseline
import goldfish_compare
import goldfish_fields
import goldfish_parity
import goldfish_reach
import goldfish_reference
import goldfish_run
import goldfish_tables
import goldfish_test_inventory
import python_baseline
import run
from goldfish_wire import Seeded

BENCH = run.EXPERIMENT / "bench"


def script(name: str, *args, **settings) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(BENCH / name), *map(str, args)], capture_output=True, text=True,
                          env=os.environ | settings)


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
    assert "unrecognized arguments: -k x" in script("goldfish_reach.py", "--deck", deck_id, "-k", "x", "--json",
                                                    out).stderr


def test_a_counting_copy_that_plays_other_games_is_refused():
    # Not reached end to end: the exporter's own source plays the exporter's games.
    changed = goldfish_reach.SOURCE.replace("hand_only) and attempt < 2:", "hand_only) and attempt < 1:")
    assert changed != goldfish_reach.SOURCE
    with pytest.raises(SystemExit, match="anvil-chorus: the counting copy plays other games than the exporter"):
        goldfish_reach.reach("anvil-chorus", 32, changed)


def test_the_reach_of_the_games_of_tests(tmp_path):
    out = tmp_path / "reach.json"
    # A game that the test plays, on one binary, from a hand and no library, of ten turns; what builds its deck is no
    # game.
    done = script("goldfish_reach.py", "--tests", BENCH.parent / "tests" / "test_goldfish_blood.py", "-k",
                  f"two_copies_of_a_reducer and {goldfish_run.ZADA}", "--json", out)
    assert (done.returncode, done.stderr) == (0, "")
    report = json.loads(out.read_text())
    assert report["games"] == 1
    sites = {(site["function"], site["kind"], site["text"]): site["outcomes"] for site in report["sites"]}
    assert sites["commander_mulligan_goldfish", "if", "attempt >= 2"] == {"true": 0, "false": 0}     # it is dealt
    assert sites["simulate_goldfish_game", "for", "range(1, NUM_TURNS + 1)"] == {"empty": 0, "exhausted": 1}
    assert "the tests' decks, 1 games, in a line: " in done.stdout


def test_what_is_called_outside_a_game_is_not_counted():
    # Not reached end to end: a set-up's calls would only make a count too high.
    with goldfish_reach.counted(TOY, "play") as sites:
        assert goldfish_reach.exporter.first([1]) is True
        assert list(goldfish_reach.exporter.every([1])) == [1]
    assert not any(any(site["outcomes"].values()) for site in sites)


def test_the_reach_of_failing_tests_is_none(tmp_path):
    failing = tmp_path / "test_failing.py"
    failing.write_text("def test_no():\n    assert False\n")
    done = script("goldfish_reach.py", "--tests", failing, "--json", tmp_path / "reach.json")
    assert done.returncode == 1
    assert "the tests ended with" in done.stderr


# --- Further games ---


def test_further_games_are_held_to_pythons(tmp_path):
    out = tmp_path / "parity.json"
    done = script("goldfish_parity.py", "--chunks", 3, "--games", 20, "--first-seed", 5, "--json", out)
    assert (done.returncode, done.stderr) == (0, "")
    report = json.loads(out.read_text())
    assert (report["games"], report["seeds"]) == (60, [5, 7])
    deck = goldfish_reference.load("anvil-chorus")
    games = [game for seed in (5, 6, 7) for game in goldfish_reference.play(deck, Seeded(seed=seed, games=20))[0]]
    shown = report["games_not_zero"]
    assert shown["lands"] == sum(any(turn[0] for turn in game.turns) for game in games) == 60
    assert shown["line 0"] == sum(game.assembly[0] is not None for game in games)
    assert shown["comboLethal"] == 0
    assert "every record, digest and count of work is Python's" in done.stdout


def test_a_game_that_differs_stops_the_run():
    # Not reached end to end: no game of the binary differs.
    deck = goldfish_reference.load("anvil-chorus")
    games, _ = goldfish_reference.play(deck, Seeded(seed=5, games=3))
    other = [games[0], games[2], games[1]]
    assert goldfish_parity.first_difference(games, games) is None
    assert goldfish_parity.first_difference(games, other) == 1
    of = goldfish_parity.Played(seed=5, difference=None, counts=goldfish_parity.Counter(), records="")
    with pytest.raises(SystemExit, match="seed 6: game 1 is not Python's"):
        goldfish_parity.total([of, of._replace(seed=6, difference=1)])


def test_another_exporter_is_held_to_the_pinned_ones_further_games(tmp_path):
    pinned, told = tmp_path / "pinned.json", tmp_path / "told.json"
    done = script("goldfish_parity.py", "--chunks", 2, "--games", 20, "--first-seed", 5, "--json", pinned)
    assert (done.returncode, done.stderr) == (0, "")
    same = checkout(tmp_path / "same", COMMENTED)
    done = parity_of(same, "--same-as", pinned, "--json", told)
    assert (done.returncode, done.stderr) == (0, "")
    assert "this Python, anvil-chorus: 40 games off the seeds 5 to 6: every record and library is the pinned" in (
        done.stdout)
    ours, theirs = (json.loads(path.read_text()) for path in (pinned, told))
    assert (theirs["records"], theirs["same_as"]) == (ours["records"], ours["exporter_sha1"])
    assert theirs["exporter_sha1"] != ours["exporter_sha1"] and theirs["sha1"] is None      # no binary
    # The records by hand, each game's work left out.
    deck = goldfish_reference.load("anvil-chorus")
    played = [goldfish_reference.play(deck, Seeded(seed=seed, games=20)) for seed in (5, 6)]
    assert ours["records"] == python_baseline.fingerprint([python_baseline.fingerprint(
        [[dataclasses.asdict(game) for game in games], orders.games]) for games, orders in played])
    # One that plays the same game off another library: a second shuffle.
    other = checkout(tmp_path / "other", ("        random.shuffle(library)\n        hand = ",
                                          "        random.shuffle(library)\n        random.random()\n        hand = "))
    done = parity_of(other, "--same-as", pinned, "--json", tmp_path / "other.json")
    assert done.returncode == 1
    assert "anvil-chorus: this checkout's Python gives other games than the pinned one" in done.stderr
    assert not (tmp_path / "other.json").exists()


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
        *(f"cards.cost.{pip}" for pip in (*"UBRGC", "RG")), "cards.mana_delay", "cards.tap_used"}
    assert not any(each["records_or_traces"] for each in found.values() if each["constant"])
    assert all(each["records"] <= each["records_or_traces"] for each in found.values())
    # Each field of a card is there, but its name: a cost, an entry and a search by their parts.
    names = {field.split(":")[0].removeprefix("cards.").split(".")[0] for field in found if field.startswith("cards.")}
    assert names == {field.name for field in dataclasses.fields(goldfish_tables.Card)} - {"name"}
    assert "  cards.cost.U: record 0, record or trace 0 (says nothing as it is)" in done.stdout


def test_the_fields_that_a_decks_lines_have():
    # Not reached end to end here: its games are 320 for each field (goldfish_fields_run4).
    deck = goldfish_reference.load("zada-hedron-grinder")
    tables = goldfish_tables.tables_of(deck.decklist, deck.context, deck.threshold)
    changed = dict(goldfish_fields.variants(tables))
    assert {field for field in changed if field.startswith("combo_lines")} == {"combo_lines", *(
        f"combo_lines.{field}" for field in (
            "ready", "haste_static", "haste_equip", "haste_equip.cost", "haste_instants", "haste_instants.cost",
            "pieces.cost", "pieces.cast_from_hand", "pieces.supplies", "pieces.supplies.cost",
            "pieces.supplies.role: all tutor", "pieces.supplies.role: all recursion"))}
    # The deck has no Equipment that gives haste.
    assert {field for field in changed if field.startswith("combo_lines") and changed[field] == tables} == {
        "combo_lines.haste_equip", "combo_lines.haste_equip.cost"}


def test_the_fields_that_a_decks_engines_have():
    # Not reached end to end here, as above. Each part of the tables' engines is there, and each says something.
    deck = goldfish_reference.load("broodfire-hatchery")
    tables = goldfish_tables.tables_of(deck.decklist, deck.context, deck.threshold)
    changed = dict(goldfish_fields.variants(tables))
    parts = ("haste_sources", "hatch_engine", "combat_modifiers")
    assert {field for field in changed if field.startswith(("cracks", "reserves", "gods", "symbols", "greatest_power",
                                                            "powers", "entry_triggers", *parts))} == {
        "cracks", "cracks.basic_only", "cracks.types", "reserves", "gods", "gods.least", "symbols", "greatest_power",
        "powers", "entry_triggers", "entry_triggers.doubler", "entry_triggers.cards.counters",
        "entry_triggers.cards.draws", *parts,
        *(f"{part}.{field.name}" for part in parts for field in dataclasses.fields(getattr(tables, part)))}
    # No fetch land finds only basic lands.
    assert [field for field in changed if field.startswith(("cracks", *parts)) and changed[field] == tables] == [
        "cracks.basic_only"]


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
            ("CombatModifierGoldfishTests::test_aurelia_adds_one_extra_combat_per_turn", "now", [], [], [], True),
            ("CombatModifierGoldfishTests::test_combat_celebrant_exerts_every_other_turn_and_sits_out", "never",
             ["combatModifiers exertCombatNames"], ["COMBAT_MODIFIERS"], [], True),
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
    context = copy.deepcopy(goldfish_reference.load("zada-hedron-grinder").context)
    assert goldfish_test_inventory.beyond(context) == set()
    line, other = context["comboLines"][:2]
    line["startPiece"] = line["pieces"][0]
    way = next(way for ways in other["deliveries"].values() for way in ways)
    way.update(role="permission", feeders=["Entomb"], use=None)
    fetch = next(fetch for tutors in context["assemblyLines"][0]["fetches"] for fetch in tutors)
    fetch["kinds"], fetch["use"]["extra"] = ("creature",), "discard"
    assert goldfish_test_inventory.beyond(context) == {
        "combo line startPiece", "way to a piece feeders", "way to a piece by permission",
        "tutor of an assembly line kinds", "tutor's use extra"}
    context = copy.deepcopy(goldfish_reference.load("broodfire-hatchery").context)
    assert goldfish_test_inventory.beyond(context) == set()
    context["combatModifiers"]["exertCombatNames"] = context["hasteSources"]["staticNames"] = {"Fervor"}
    context["hatchEngine"]["newKey"], context["profiles"]["Flooded Strand"]["landCrack"]["count"] = 1, 2
    assert goldfish_test_inventory.beyond(context) == {
        "combatModifiers exertCombatNames", "hasteSources staticNames", "hatchEngine newKey", "fetch land count"}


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


MULLIGAN = "    attempt = 0{}\n    while True:\n        library = list(decklist)"
COMMENTED = (MULLIGAN.format(""), MULLIGAN.format("  # ."))      # another exporter that plays the same games


def parity_of(folder: Path, *args) -> subprocess.CompletedProcess:
    return script(folder / BENCH.relative_to(python_baseline.PROJECT_ROOT) / "goldfish_parity.py", *args)


def checkout(folder, change: tuple[str, str]) -> Path:
    """The files that a side of goldfish_compare.py reads, in a checkout of their own, one text of the exporter
    changed."""
    root = python_baseline.PROJECT_ROOT
    for each in ("scripts", "data/commanders/anvil-chorus", "experiments/blood-engine/adapter",
                 "experiments/blood-engine/bench"):
        shutil.copytree(root / each, folder / each, ignore=shutil.ignore_patterns("results", "__pycache__"))
    for each in ("data/card-metadata.json", "data/game-changers.json"):
        shutil.copy(root / each, folder / each)
    exporter = folder / "scripts" / "export_simulation_results.py"
    source = exporter.read_text()
    assert source.count(change[0]) == 1
    exporter.write_text(source.replace(*change))
    return folder


class Further(NamedTuple):
    checkout: Path      # another exporter that plays the same games
    pinned: Path        # goldfish_parity.py's report of the 320 games that a timing of 32 asks for
    patched: Path       # the other exporter's, with --same-as


@pytest.fixture(scope="module")
def further(tmp_path_factory):
    folder = tmp_path_factory.mktemp("further")
    found = Further(checkout(folder / "patched", COMMENTED), folder / "pinned.json", folder / "patched.json")
    for done in (script("goldfish_parity.py", "--games", 2, "--json", found.pinned),
                 parity_of(found.checkout, "--same-as", found.pinned, "--json", found.patched)):
        assert (done.returncode, done.stderr) == (0, "")
    return found


def test_every_side_is_timed_in_turn(tmp_path, further):
    out = tmp_path / "compare.json"
    done = script("goldfish_compare.py", "--patched", further.checkout, "--further", further.patched, "--games", 32,
                  "--pairs", 2, "--json", out)
    assert (done.returncode, done.stderr) == (0, "")
    report = json.loads(out.read_text())
    assert report["admitted"]["patched"]["further"] == {
        "deck": "anvil-chorus", "games": 320, "seeds": [14599027, 14599186],
        "records": json.loads(further.pinned.read_text())["records"]}
    sides = ["pinned", "patched", "shuffled", "recorded"]
    assert [(each["layout"], each["side"], each["round"]) for each in report["samples"]] == [
        (layout, side, number) for layout in ("one_core", "processes")
        for number, order in ((0, sides[::-1]), (1, sides), (2, sides[::-1])) for side in order]
    admitted = report["admitted"]
    assert admitted["pinned"]["exporter_sha1"] != admitted["patched"]["exporter_sha1"]
    assert {admitted[side]["games"] for side in ("pinned", "patched", "recorded")} == {admitted["pinned"]["games"]}
    assert admitted["shuffled"]["games"] != admitted["pinned"]["games"]
    exporter, anvil = goldfish_reference.exporter, goldfish_reference.load("anvil-chorus")
    merged = python_baseline.fingerprint(exporter.merge_goldfish_stats([
        exporter._run_goldfish_chunk((anvil.decklist, anvil.context, 2, anvil.threshold, seed))
        for seed in range(14599011, 14599027)]))
    found = {side: {each["fingerprint"] for each in report["samples"] if each["side"] == side} for side in sides}
    assert found["pinned"] == found["patched"] == found["recorded"] == {merged}
    assert len(found["shuffled"]) == 1 and found["shuffled"] != {merged}
    one_core, processes = (report["figures"][layout] for layout in ("one_core", "processes"))
    for side in sides:
        for layout in (one_core, processes):
            assert len(layout[side]["engine_cpu_s"]["samples"]) == 2
            assert layout[side]["engine_cpu_s"]["min"] <= layout[side]["end_to_end_cpu_s"]["max"]
    assert one_core["shuffled"]["loop_wall_s"]["median"] < one_core["shuffled"]["engine_wall_s"]["median"]
    assert one_core["shuffled"]["peak_mib"]["median"] < one_core["shuffled"]["driver_peak_mib"]["median"]
    assert "pinned over it" in done.stdout
    # Every process is in the sum: as many of Python's as the pool has, idle ones too; one of Blood's a chunk.
    for side in sides:
        python = side in ("pinned", "patched")
        assert one_core[side]["processes"]["samples"] == [1, 1]
        assert processes[side]["processes"]["samples"] == [min(16, os.cpu_count()) if python else 16] * 2
        for figures in (one_core[side], processes[side]):
            played, driver, whole = (figures[f"{key}peak_mib"]["samples"] for key in ("", "driver_", "end_to_end_"))
            assert whole == (driver if python and figures is one_core[side] else list(map(sum, zip(played, driver))))
            assert min(played) > (20 if python else 1) * figures["processes"]["median"]


@pytest.mark.parametrize("change, said", [
    ({"deck": "zada-hedron-grinder"}, "is of {'deck': 'zada-hedron-grinder', "),
    ({"seeds": [14599027, 14599027]}, "'seeds': [14599027, 14599027], 'games': 320}, not of "),
    ({"seeds": [14599028, 14599187]}, "'seeds': [14599028, 14599187], 'games': 320}, not of "),
    ({"games": 160}, "'games': 160}, not of {'deck': 'anvil-chorus', 'seeds': [14599027, 14599186], 'games': 320}"),
    ({"records": None}, "told.json has no fingerprint of its records"),
    ({"same_as": "0" * 40}, "is not of these two exporters"),
    ({"exporter_sha1": "0" * 40}, "is not of these two exporters")],
    ids=["another deck", "one seed", "other seeds", "fewer games", "no records", "another pinned one",
         "another patched one"])
def test_further_games_that_are_not_the_ones_asked_for_time_nothing(tmp_path, further, change, said):
    told, out = tmp_path / "told.json", tmp_path / "compare.json"
    told.write_text(json.dumps(json.loads(further.patched.read_text()) | change))
    done = script("goldfish_compare.py", "--patched", further.checkout, "--further", told, "--games", 32,
                  "--pairs", 1, "--json", out)
    assert done.returncode == 1 and said in done.stderr
    assert (done.stdout, out.exists()) == ("", False)


def test_a_patched_exporter_is_not_timed_without_its_further_games(further):
    for alone in (("--patched", further.checkout), ("--further", further.patched)):
        done = script("goldfish_compare.py", *alone, "--games", 32, "--pairs", 1)
        assert (done.returncode, done.stdout) == (2, "")
        assert "--patched and --further go together" in done.stderr
    # The pinned checkout's own report says nothing of a patch.
    done = script("goldfish_compare.py", "--patched", further.checkout, "--further", further.pinned, "--games", 32)
    assert (done.returncode, done.stdout) == (1, "") and "is not of these two exporters" in done.stderr


@pytest.mark.parametrize("games", [33, 47])
def test_chunks_that_no_report_can_match_time_nothing(further, games):
    done = script("goldfish_compare.py", "--patched", further.checkout, "--further", further.patched, "--games", games)
    assert (done.returncode, done.stdout) == (1, "")
    assert f"--games {games} is not 16 equal chunks" in done.stderr


@pytest.mark.parametrize("layout", ["one_core", "processes"])
def test_a_side_is_timed_only_by_the_comparison(further, layout):
    # The patched checkout's script, asked as the comparison asks it, but that nothing was admitted, or another.
    bench = further.checkout / BENCH.relative_to(python_baseline.PROJECT_ROOT) / "goldfish_compare.py"
    alone = script(bench, "--side", "patched", "--layout", layout, "--games", 16)
    assert (alone.returncode, alone.stdout) == (2, "") and "--side is this script's own" in alone.stderr
    pinned = json.loads(further.pinned.read_text())["exporter_sha1"]
    other = script(bench, "--side", "patched", "--layout", layout, "--games", 16, "--admitted", pinned)
    assert (other.returncode, other.stdout) == (1, "")
    assert f"patched: the exporter here is not the one admitted, {pinned}" in other.stderr


def test_each_process_of_a_smaller_pool_is_counted(tmp_path):
    # On a machine of three CPUs, one chunk of games: two processes play nothing, and hold memory all the same.
    out = tmp_path / "compare.json"
    done = script("goldfish_compare.py", "--games", 1, "--pairs", 1, "--json", out, PYTHON_CPU_COUNT="3")
    assert (done.returncode, done.stderr) == (0, "")
    figures = json.loads(out.read_text())["figures"]["processes"]
    assert (figures["pinned"]["processes"]["median"], figures["shuffled"]["processes"]["median"]) == (3, 1)
    assert figures["pinned"]["peak_mib"]["median"] > 3 * 20


def test_a_timing_that_is_cut_short_leaves_its_samples(tmp_path, further):
    # Its last side stops where the pool would start: the samples of one core are taken.
    patched = checkout(tmp_path / "patched", COMMENTED)
    bench = patched / BENCH.relative_to(python_baseline.PROJECT_ROOT) / "goldfish_compare.py"
    source = bench.read_text()
    assert source.count("multiprocessing.Pool(") == 1
    bench.write_text(source.replace("multiprocessing.Pool(", "multiprocessing.NoPool("))
    out = tmp_path / "compare.json"
    done = script("goldfish_compare.py", "--patched", patched, "--further", further.patched, "--games", 32,
                  "--pairs", 1, "--json", out)
    assert done.returncode == 1 and "patched, processes stopped with exit code 1" in done.stderr
    report = json.loads(out.read_text())
    assert [(each["layout"], each["side"]) for each in report["samples"]] == [
        ("one_core", side) for side in ("recorded", "shuffled", "patched", "pinned", "pinned", "patched", "shuffled",
                                        "recorded")] + [("processes", "recorded"), ("processes", "shuffled")]
    assert list(report["figures"]) == ["one_core"]
    again = script("goldfish_compare.py", "--games", 16, "--json", out)
    assert again.returncode == 2 and "is there already" in again.stderr


def test_a_checkout_that_plays_other_games_is_not_timed(tmp_path, further):
    other = checkout(tmp_path / "other", ("hand_only) and attempt < 2:", "hand_only) and attempt < 1:"))
    done = script("goldfish_compare.py", "--patched", other, "--further", further.patched, "--games", 32, "--pairs", 1,
                  "--json", tmp_path / "compare.json")
    assert done.returncode == 1
    assert "anvil-chorus: patched plays other games than pinned: it is not timed" in done.stderr
    assert not (tmp_path / "compare.json").exists()


def test_a_side_that_stops_stops_the_timing(tmp_path, further):
    done = script("goldfish_compare.py", "--patched", tmp_path, "--further", further.patched, "--games", 32,
                  "--pairs", 1)
    assert done.returncode == 1
    assert "anvil-chorus: patched, games stopped with exit code 2" in done.stderr


def test_a_ratio_is_of_the_samples_of_one_round():
    # Not reached end to end: only made-up times can be divided by hand.
    def sample(side, number, seconds, print_="a"):
        return {"side": side, "round": number, "engine_cpu_s": seconds, "fingerprint": print_,
                "loadavg_before": [number]}
    samples = [sample("pinned", 0, 100), sample("shuffled", 0, 1, "b"), sample("pinned", 1, 8),
               sample("shuffled", 1, 2, "b"), sample("shuffled", 2, 5, "b"), sample("pinned", 2, 10)]
    found = goldfish_compare.figures_of(samples)
    assert found["shuffled"]["pinned_over_it"]["engine_cpu_s"]["samples"] == [4, 2]
    assert (found["pinned"]["engine_cpu_s"]["median"], found["shuffled"]["load"]) == (9, [1, 2])
    # Each side by its own first result; those that play Python's games by Python's.
    for side, print_ in (("shuffled", "c"), ("recorded", "b")):
        with pytest.raises(SystemExit, match=f"{side}: a sample gives another merged result than it must"):
            goldfish_compare.figures_of([*samples, sample(side, 3, 1, print_)])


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
