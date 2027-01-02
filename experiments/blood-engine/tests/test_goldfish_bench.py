"""The goldfish's instruments: the count of each condition's outcomes, the
inventory of the exporter's own tests, the fields that its games show and Python's
timings (bench/goldfish_*.py). Where one runs a binary, the stand-in for one
(goldfish_stand_in.py) plays in its place.

    uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_goldfish_bench.py
"""

import copy
import dataclasses
import importlib
import json
import os
import pickle
import subprocess
import sys
from pathlib import Path

import pytest

import goldfish_baseline
import goldfish_compare
import goldfish_fields
import goldfish_parity
import goldfish_reach
import goldfish_reference
import goldfish_run
import goldfish_schema
import goldfish_tables
import goldfish_test_inventory
import python_baseline
import run
from goldfish_labels import BENCH, bench_with
from goldfish_stand_in import program
from goldfish_wire import Orders, Seeded, Start

def script(name: str, *args, timeout: float | None = None, **settings) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(BENCH / name), *map(str, args)], capture_output=True, text=True,
                          env=os.environ | settings, timeout=timeout)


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
    hands = sites["commander_mulligan_goldfish", "if", "not should_goldfish_mulligan(hand, library, context)"]
    paid = sites["commander_mulligan_goldfish", "if", "attempt > 1"]
    games = [game for chunk in goldfish_reference.export_chunks(32)
             for game in goldfish_reference.play(goldfish_reference.load(deck_id), chunk)[0]]
    # Each hand is asked, the third too, which is kept whatever the answer.
    assert sum(hands.values()) == sum(game.shuffles for game in games)
    assert paid["true"] == sum(game.shuffles == 3 for game in games) > 0
    assert f"{deck_id}, 32 games, in a line: " in done.stdout
    # A file that is there is kept.
    assert "is there already" in script("goldfish_reach.py", "--deck", deck_id, "--json", out).stderr
    assert "unrecognized arguments: -k x" in script("goldfish_reach.py", "--deck", deck_id, "-k", "x", "--json",
                                                    out).stderr


def test_a_counting_copy_that_plays_other_games_is_refused():
    # Not reached end to end: the exporter's own source plays the exporter's games.
    changed = goldfish_reach.SOURCE.replace("    if attempt > 1:\n", "    if attempt > 0:\n")
    assert changed != goldfish_reach.SOURCE
    with pytest.raises(SystemExit, match="anvil-chorus: the counting copy plays other games than the exporter"):
        goldfish_reach.reach("anvil-chorus", 32, changed)


def test_the_reach_of_the_games_of_tests(tmp_path):
    out = tmp_path / "reach.json"
    # A game that the test plays, from a hand and no library, of ten turns; what builds its deck is no game.
    one = tmp_path / "test_one_game.py"
    one.write_text("""import goldfish_reference
from goldfish_wire import Dealt, Start
def test_one_game():
    deck = goldfish_reference.load("anvil-chorus")
    deck = deck._replace(decklist=["Plains"] * 7)
    dealt = Dealt(games=[Start(hand=[deck.names.index("Plains")] * 7, library=[])])
    assert goldfish_reference.play(deck, dealt)[0][0].turns[9][0] == 7
def test_no_game():
    pass
""")
    done = script("goldfish_reach.py", "--tests", one, "-k", "one_game", "--json", out)
    assert (done.returncode, done.stderr) == (0, "")
    report = json.loads(out.read_text())
    assert report["games"] == 1
    sites = {(site["function"], site["kind"], site["text"]): site["outcomes"] for site in report["sites"]}
    assert sites["commander_mulligan_goldfish", "if", "attempt > 1"] == {"true": 0, "false": 0}      # it is dealt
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


def parity(folder: Path, plays: Path, *args, timeout: float | None = None) -> subprocess.CompletedProcess:
    """goldfish_parity.py on a label of the test's, with 32 games for the export's."""
    bench = bench_with(folder, "goldfish_parity", "import goldfish_reference\n"
                       "goldfish_reference.exporter.GOLDFISH_GAMES = 32", one=plays)
    return script(bench, "--label", "one", "--chunks", 3, "--games", 20, "--first-seed", 5, *args,
                  "--json", folder / "parity.json", timeout=timeout)


def test_further_games_are_held_to_pythons(tmp_path, stand_in):
    done = parity(tmp_path, stand_in)
    assert (done.returncode, done.stderr) == (0, "")
    report = json.loads((tmp_path / "parity.json").read_text())
    assert (report["games"], report["seeds"]) == (60, [5, 7])       # of which the records and the counts are
    deck = goldfish_reference.load("anvil-chorus")
    games = [game for seed in (5, 6, 7) for game in goldfish_reference.play(deck, Seeded(seed=seed, games=20))[0]]
    shown = report["games_not_zero"]
    assert shown["lands"] == sum(any(turn[0] for turn in game.turns) for game in games) == 60
    assert shown["line 0"] == sum(game.assembly[0] is not None for game in games)
    assert shown["comboLethal"] == 0
    assert ("one, anvil-chorus: 60 games off the seeds 5 to 7: every record, digest and count of work is Python's, but "
            "for the tries of a search, in no part of a game more than Python's\n") in done.stdout
    # The export's 16 chunks of two games beside them; each asked for twice.
    assert report["figures"] == {"chunks": 19, "games": 92, "deals": ["orders", "dealt"]}
    assert "the figures of each of the 19 chunks, the export's 16 among them, are those of Python's" in done.stdout


def test_a_binary_that_refuses_ends_the_run(tmp_path):
    # Told by a process of the pool, which hands its refusal on.
    refuses = program(tmp_path / "refuses", "#!/bin/sh\ncat > /dev/null\necho 'no such deal' >&2\nexit 2\n")
    try:
        done = parity(tmp_path, refuses, timeout=60)
    except subprocess.TimeoutExpired:
        pytest.fail("the run does not end")
    assert done.returncode == 1 and "BloodError: exit 2: no such deal" in done.stderr
    assert not (tmp_path / "parity.json").exists()


@pytest.mark.parametrize("key, told", [
    ("mulligan", "the answer: chunks: 0: 0: keys that are not known: ['other']; keys that are not there: ['mulligan']"),
    ("combo_lethal", "the answer: chunks: 0: keys that are not known: ['other']; keys that are not there: "
                     "['combo_lethal']")], ids=["of records", "of figures"])
def test_an_answer_that_is_refused_ends_the_run(key, told, tmp_path, stand_in):
    # The binary ends well; a process of the pool finds a key missing in what it wrote.
    other = program(tmp_path / "other", f"""#!/bin/sh\n'{stand_in}' | sed 's/"{key}":/"other":/'\n""")
    try:
        done = parity(tmp_path, other, timeout=60)
    except subprocess.TimeoutExpired:
        pytest.fail("the run does not end")
    assert done.returncode == 1 and done.stderr.endswith(f"goldfish_schema.Refused: {told}\n")
    assert not (tmp_path / "parity.json").exists()


def faults_of_the_harness() -> set[type]:
    """Every exception that a module of adapter/ or bench/ defines."""
    modules = [importlib.import_module(path.stem) for folder in ("adapter", "bench")
               for path in sorted((run.EXPERIMENT / folder).glob("*.py"))]
    return {each for module in modules for each in vars(module).values()
            if isinstance(each, type) and issubclass(each, BaseException) and each.__module__ == module.__name__}


def refused_in_a_list() -> goldfish_schema.Refused:
    with pytest.raises(goldfish_schema.Refused) as refusal:
        goldfish_schema.held("here", {"a": [1, 2.0]}, goldfish_schema.Keys(
            {"a": goldfish_schema.Each(list, goldfish_schema.Whole())}))
    return refusal.value


FAULTS = {
    run.BloodError: (run.BloodError(2, "no such deal"), "exit 2: no such deal",
                     {"returncode": 2, "message": "no such deal"}),
    goldfish_schema.Refused: (refused_in_a_list(), "here: a: 1=2.0 is not a whole number from 0 to 2147483647",
                              {"value": 2.0, "kind": goldfish_schema.Whole(), "path": ["here", "a", 1]}),
}


def test_every_fault_of_the_harness_is_handed_on_by_a_process_of_a_pool():
    # A pool waits for ever on one that it cannot read back.
    assert faults_of_the_harness() == FAULTS.keys()
    for kind, (fault, told, holds) in FAULTS.items():
        try:
            found = pickle.loads(pickle.dumps(fault))
        except TypeError as lost:
            pytest.fail(f"{kind.__name__} is not read back: {lost}")
        assert (type(found), str(found), vars(found)) == (kind, told, holds)


def test_a_label_of_version_1_is_not_held_to_todays_python(tmp_path, stand_in):
    done = script("goldfish_parity.py", "--label", goldfish_run.SETS, "--chunks", 1, "--games", 2, "--json",
                  tmp_path / "out")
    assert (done.returncode, done.stdout) == (2, "") and "--label: invalid choice: 'sets-1'" in done.stderr
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("part", ["mulligan", "work"])
@pytest.mark.parametrize("pythons, tries, told", [
    (5, 5, None), (5, 1, None), (0, 0, None), (5, 6, 1), (5, 0, 1), (0, 1, 1),
], ids=["as many", "one", "none as Python", "one more than Python's", "none", "one where Python makes none"])
def test_a_count_of_tries_that_cannot_be_is_told(part, pythons, tries, told):
    """A binary leaves out tries of a search: its count is taken for Python's from one try to all of them, and
    no try where Python makes none, in each part of a game. ``told`` is the game that differs."""
    games, _ = goldfish_reference.play(goldfish_reference.load("anvil-chorus"), Seeded(seed=5, games=2), "digest")
    python, found = ([games[0], dataclasses.replace(games[1], **{part: dataclasses.replace(
        getattr(games[1], part), match=count)})] for count in (pythons, tries))
    assert goldfish_parity.first_difference(goldfish_run.as_counted_by(python, found), found) == told


def test_another_count_than_that_of_the_tries_is_told():
    # Not reached end to end: no game of the stand-in differs.
    games, _ = goldfish_reference.play(goldfish_reference.load("anvil-chorus"), Seeded(seed=5, games=2), "digest")
    other = [games[0], dataclasses.replace(games[1], work=dataclasses.replace(
        games[1].work, refresh_pool=games[1].work.refresh_pool - 1))]
    assert goldfish_parity.first_difference(goldfish_run.as_counted_by(games, other), other) == 1


# A stand-in that sends the figures of one chunk with a mana more in some games of the last turn, which no rule sees.
WRONG_IN_ONE_CHUNK = """#!{python}
import json, subprocess, sys
text = sys.stdin.read()
asked = json.loads(text)
done = subprocess.run([{binary!r}], input=text, capture_output=True, encoding="utf-8")
sys.stderr.write(done.stderr)
if asked.get("answer") == "figures" and asked["chunks"][0]["games"] == {games!r}:
    said = json.loads(done.stdout)
    said["chunks"][0]["available_mana"][-1]["values"][-1] += 1
    done.stdout = json.dumps(said)
sys.stdout.write(done.stdout)
sys.exit(done.returncode)
"""


def after_the_mulligan(deck: goldfish_reference.Deck, orders: Orders) -> list[Start]:
    """The start of each game, apart from goldfish_parity.py: its last library has the hand on top, and a paid mulligan
    puts one card of that, by the exporter's own choice, under the rest."""
    exporter, starts = goldfish_reference.exporter, []
    for *earlier, library in orders.games:
        under, hand = library[:-7], library[:-8:-1]
        if len(earlier) == 2:
            [low] = exporter.goldfish_bottom_cards([deck.names[card] for card in hand], 1,
                                                   [deck.names[card] for card in under], deck.context)
            hand.remove(deck.names.index(low))
            under.insert(0, deck.names.index(low))
        starts.append(Start(hand=hand, library=under))
    return starts


@pytest.mark.parametrize("kind", ["orders", "dealt"])
@pytest.mark.parametrize("seed, games", [(7, 20), (14599013, 2)])       # the last further chunk; the export's third
def test_a_wrong_figure_in_a_later_chunk_stops_the_run(tmp_path, stand_in, seed, games, kind):
    deck = goldfish_reference.load("anvil-chorus")
    _, orders = goldfish_reference.play(deck, Seeded(seed=seed, games=games))
    deals = orders.games if kind == "orders" else list(map(dataclasses.asdict, after_the_mulligan(deck, orders)))
    wrong = tmp_path / "wrong"
    wrong.write_text(WRONG_IN_ONE_CHUNK.format(python=sys.executable, binary=str(stand_in), games=deals))
    wrong.chmod(0o755)
    done = parity(tmp_path, wrong)
    assert done.returncode == 1
    assert f"seed {seed}: the figures' available_mana, of {kind}, is not that of Python's games" in done.stderr
    assert not (tmp_path / "parity.json").exists()


def test_a_game_that_differs_stops_the_run():
    # Not reached end to end: no game of the binary differs.
    deck = goldfish_reference.load("anvil-chorus")
    games, _ = goldfish_reference.play(deck, Seeded(seed=5, games=3))
    other = [games[0], games[2], games[1]]
    assert goldfish_parity.first_difference(games, games) is None
    assert goldfish_parity.first_difference(games, other) == 1
    of = goldfish_parity.Played(seed=5, difference=None, figures=None, counts=goldfish_parity.Counter(), records="")
    with pytest.raises(SystemExit, match="seed 6: game 1 is not Python's"):
        goldfish_parity.total([of, of._replace(seed=6, difference=1)])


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
        *(f"cards.cost.{pip}" for pip in (*"UBRGC", "RG")), "cards.mana_delay", "cards.tap_used",
        # No land is placed as colourless, and each card's own lines are as the first find alone.
        "cards.placed_as_colourless", "top_tutors.finds: the first alone"}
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


def test_the_fields_that_came_with_version_2():
    # Not reached end to end for all three: each says something of a deck that has it.
    for deck_id, has in (("anvil-chorus", {"top_tutors", "top_tutors.finds: the first alone"}),
                         ("zada-hedron-grinder", {"limited_mana", "limited_mana.spells",
                                                  "limited_mana.others: as it makes"}),
                         ("broodfire-hatchery", {"top_tutors", "top_tutors.finds: the first alone"})):
        deck = goldfish_reference.load(deck_id)
        tables = goldfish_tables.tables_of(deck.decklist, deck.context, deck.threshold)
        changed = dict(goldfish_fields.variants(tables))
        assert {field for field in changed if field.startswith(("limited", "top"))} == has
        assert {"mulligan_lands", "mulligan_source_lands"} <= {
            field for field in changed if changed[field] != tables}
        for each in changed.values():       # whatever says nothing, a game can still be asked for
            assert goldfish_tables.canonical(each) is each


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
    assert found["CompositionExportTests::test_zada_publishes_valakut_awakening_as_a_land"][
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
    context["profiles"]["Necropotence"] = context["profiles"]["Sol Ring"] | {
        "name": "Necropotence", "oneKind": goldfish_reference.exporter.OneKind("", frozenset(), frozenset(), ())}
    assert goldfish_test_inventory.beyond(context) == {
        "card oneKind", "tutor for the next draw beside a card that takes it", "combatModifiers exertCombatNames",
        "hasteSources staticNames", "hatchEngine newKey", "fetch land count"}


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


@pytest.fixture(scope="module")
def compare(tmp_path_factory, keeping):
    """goldfish_compare.py with the label "one", which the stand-in plays."""
    bench = bench_with(tmp_path_factory.mktemp("compare"), "goldfish_compare", one=keeping)
    return lambda *args, **settings: script(bench, "--label", "one", *args, **settings)


def values_of(chunks) -> str:
    """The fingerprint of the exporter's chunks by their values: each list in order."""
    return python_baseline.fingerprint([
        {key: {turn: sorted(values) for turn, values in part.items()} if key in (
            "lands", "ramp", "threats", "available_mana", "pressure", "combat", "cumulative_damage") else part
         for key, part in chunk.items()} for chunk in chunks])


def test_every_side_is_timed_in_turn(tmp_path, compare):
    out = tmp_path / "compare.json"
    first = compare("--games", 32, "--pairs", 1)        # in which Python gives the answers that the stand-in keeps
    assert (first.returncode, first.stderr) == (0, "")
    done = compare("--games", 32, "--pairs", 2, "--json", out)
    assert (done.returncode, done.stderr) == (0, "")
    report = json.loads(out.read_text())
    sides = ["python", "shuffled", "recorded"]
    assert [(each["layout"], each["side"], each["round"]) for each in report["samples"]] == [
        (layout, side, number) for layout in ("one_core", "processes")
        for number, order in ((0, sides[::-1]), (1, sides), (2, sides[::-1])) for side in order]
    admitted = report["admitted"]
    assert list(admitted) == sides and admitted["recorded"]["games"] == admitted["python"]["games"]
    assert admitted["shuffled"]["games"] != admitted["python"]["games"]
    assert {each["exporter_sha1"] for each in admitted.values()} == {
        run.sha1(Path(goldfish_reference.exporter.__file__).read_bytes())}
    exporter, anvil = goldfish_reference.exporter, goldfish_reference.load("anvil-chorus")
    values = values_of(exporter._run_goldfish_chunk((anvil.decklist, anvil.context, 2, anvil.threshold, seed))
                       for seed in range(14599011, 14599027))
    found = {side: {each["fingerprint"] for each in report["samples"] if each["side"] == side} for side in sides}
    assert found["python"] == found["recorded"] == {values}
    assert len(found["shuffled"]) == 1 and found["shuffled"] != {values}
    one_core, processes = (report["figures"][layout] for layout in ("one_core", "processes"))
    for side in sides:
        for layout in (one_core, processes):
            assert len(layout[side]["engine_cpu_s"]["samples"]) == 2
            assert layout[side]["engine_cpu_s"]["min"] <= layout[side]["end_to_end_cpu_s"]["max"]
    assert one_core["shuffled"]["loop_wall_s"]["median"] < one_core["shuffled"]["engine_wall_s"]["median"]
    assert one_core["shuffled"]["peak_mib"]["median"] < one_core["shuffled"]["driver_peak_mib"]["median"]
    assert "Python over it" in done.stdout
    # Every process is in the sum: as many of Python's as the pool has, idle ones too; one of the binary's a chunk.
    for side in sides:
        python = side == "python"
        assert one_core[side]["processes"]["samples"] == [1, 1]
        assert processes[side]["processes"]["samples"] == [min(16, os.cpu_count()) if python else 16] * 2
        for figures in (one_core[side], processes[side]):
            played, driver, whole = (figures[f"{key}peak_mib"]["samples"] for key in ("", "driver_", "end_to_end_"))
            assert whole == (driver if python and figures is one_core[side] else list(map(sum, zip(played, driver))))
            assert min(played) > (20 if python else 1) * figures["processes"]["median"]


@pytest.mark.parametrize("layout", ["one_core", "processes"])
def test_a_side_is_timed_only_by_the_comparison(compare, layout):
    # The script, asked as the comparison asks it, but that nothing was admitted, or another.
    alone = compare("--side", "python", "--layout", layout, "--games", 16)
    assert (alone.returncode, alone.stdout) == (2, "") and "--side is this script's own" in alone.stderr
    other = compare("--side", "python", "--layout", layout, "--games", 16, "--admitted", "0" * 40)
    assert (other.returncode, other.stdout) == (1, "")
    assert f"python: the exporter here is not the one admitted, {'0' * 40}" in other.stderr


def test_each_process_of_a_smaller_pool_is_counted(tmp_path, compare):
    # On a machine of three CPUs, one chunk of games: two processes play nothing, and hold memory all the same.
    out = tmp_path / "compare.json"
    done = compare("--games", 1, "--pairs", 1, "--json", out, PYTHON_CPU_COUNT="3")
    assert (done.returncode, done.stderr) == (0, "")
    figures = json.loads(out.read_text())["figures"]["processes"]
    assert (figures["python"]["processes"]["median"], figures["shuffled"]["processes"]["median"]) == (3, 1)
    assert figures["python"]["peak_mib"]["median"] > 3 * 20


def test_a_timing_that_is_cut_short_leaves_its_samples(tmp_path, stand_in):
    # Its last side stops where the pool would start: the samples of one core are taken.
    bench = bench_with(tmp_path, "goldfish_compare", "goldfish_compare.multiprocessing = None", one=stand_in)
    out = tmp_path / "compare.json"
    done = script(bench, "--label", "one", "--games", 32, "--pairs", 1, "--json", out)
    assert done.returncode == 1 and "python, processes stopped with exit code 1" in done.stderr
    report = json.loads(out.read_text())
    assert [(each["layout"], each["side"]) for each in report["samples"]] == [
        ("one_core", side) for side in ("recorded", "shuffled", "python", "python", "shuffled", "recorded")] + [
        ("processes", "recorded"), ("processes", "shuffled")]
    assert list(report["figures"]) == ["one_core"]
    again = script(bench, "--label", "one", "--games", 16, "--json", out)
    assert again.returncode == 2 and "is there already" in again.stderr


def test_a_binary_that_plays_other_games_than_pythons_is_not_timed(tmp_path, stand_in):
    # Two libraries of the first game's chunk change places.
    wrong = program(tmp_path / "wrong", f"""#!{sys.executable}
import json, subprocess, sys
asked = json.load(sys.stdin)
if asked["chunks"][0]["kind"] == "orders":
    asked["chunks"][0]["games"].reverse()
done = subprocess.run([{str(stand_in)!r}], input=json.dumps(asked), capture_output=True, encoding="utf-8")
sys.stdout.write(done.stdout); sys.stderr.write(done.stderr); sys.exit(done.returncode)
""")
    done = script(bench_with(tmp_path, "goldfish_compare", one=wrong), "--label", "one", "--games", 32, "--pairs", 1,
                  "--json", tmp_path / "compare.json")
    assert done.returncode == 1
    assert "anvil-chorus: recorded plays other games than Python: it is not timed" in done.stderr
    assert not (tmp_path / "compare.json").exists()


def test_a_side_that_stops_stops_the_timing(tmp_path):
    stops = program(tmp_path / "stops", "#!/bin/sh\ncat > /dev/null\nexit 101\n")
    done = script(bench_with(tmp_path, "goldfish_compare", one=stops), "--label", "one", "--games", 32, "--pairs", 1)
    assert done.returncode == 1
    assert "anvil-chorus: shuffled, games stopped with exit code 1" in done.stderr


def test_a_ratio_is_of_the_samples_of_one_round():
    # Not reached end to end: only made-up times can be divided by hand.
    def sample(side, number, seconds, print_="a"):
        return {"side": side, "round": number, "engine_cpu_s": seconds, "fingerprint": print_,
                "loadavg_before": [number]}
    samples = [sample("python", 0, 100), sample("shuffled", 0, 1, "b"), sample("python", 1, 8),
               sample("shuffled", 1, 2, "b"), sample("shuffled", 2, 5, "b"), sample("python", 2, 10)]
    found = goldfish_compare.figures_of(samples)
    assert found["shuffled"]["python_over_it"]["engine_cpu_s"]["samples"] == [4, 2]
    assert (found["python"]["engine_cpu_s"]["median"], found["shuffled"]["load"]) == (9, [1, 2])
    # Each side by its own first result; those that play Python's games by Python's.
    for side, print_ in (("shuffled", "c"), ("recorded", "b")):
        with pytest.raises(SystemExit, match=f"{side}: a sample gives other values than it must"):
            goldfish_compare.figures_of([*samples, sample(side, 3, 1, print_)])


def test_each_answer_is_beside_the_records_of_the_same_deals():
    # Not reached end to end, as above.
    def sample(side, number, seconds, print_):
        return {"side": side, "round": number, "engine_cpu_s": seconds, "fingerprint": print_,
                "loadavg_before": [number]}
    samples = [sample(side, number, seconds * number, "own" if side.startswith("shuffled") else "python's")
               for number in (0, 1, 2) for side, seconds in (
                   ("python", 60), ("shuffled", 12), ("recorded", 20), ("shuffled-figures", 3), ("recorded-figures", 4),
                   ("shuffled-audited", 6))]
    found = goldfish_compare.figures_of(samples)
    assert {side: each["records_over_it"]["engine_cpu_s"]["samples"] for side, each in found.items()
            if "records_over_it" in each} == {
        "shuffled-figures": [4, 4], "recorded-figures": [5, 5], "shuffled-audited": [2, 2]}
    assert found["shuffled-figures"]["python_over_it"]["engine_cpu_s"]["samples"] == [20, 20]
    # The values are one for all that play Python's games, and one for all that shuffle, whatever is sent.
    for side, print_ in (("shuffled-figures", "python's"), ("shuffled-audited", "c"), ("recorded-figures", "own")):
        with pytest.raises(SystemExit, match=f"{side}: a sample gives other values than it must"):
            goldfish_compare.figures_of([*samples, sample(side, 3, 1, print_)])
    # With no records timed, the first of those that shuffle says what the others must give.
    alone = [each for each in samples if each["side"] not in ("shuffled", "recorded")]
    assert "records_over_it" not in goldfish_compare.figures_of(alone)["shuffled-figures"]
    with pytest.raises(SystemExit, match="shuffled-audited: a sample gives other values"):
        goldfish_compare.figures_of([*alone, sample("shuffled-audited", 3, 1, "c")])


def test_each_answer_is_timed_beside_the_others(tmp_path, compare):
    out = tmp_path / "compare.json"
    done = compare("--answers", "audited", "records", "figures", "--games", 32, "--pairs", 1, "--json", out)
    assert (done.returncode, done.stderr) == (0, "")
    report = json.loads(out.read_text())
    sides = ["python", "shuffled", "recorded", "shuffled-figures", "recorded-figures", "shuffled-audited",
             "recorded-audited"]
    assert [(each["layout"], each["side"], each["round"]) for each in report["samples"]] == [
        (layout, side, number) for layout in ("one_core", "processes")
        for number, order in ((0, sides[::-1]), (1, sides)) for side in order]
    assert list(report["admitted"]) == sides[:3]
    found = {side: {each["fingerprint"] for each in report["samples"] if each["side"] == side} for side in sides}
    exporter, anvil = goldfish_reference.exporter, goldfish_reference.load("anvil-chorus")
    values = values_of(exporter._run_goldfish_chunk((anvil.decklist, anvil.context, 2, anvil.threshold, seed))
                       for seed in range(14599011, 14599027))
    assert found["python"] == found["recorded"] == found["recorded-figures"] == found["recorded-audited"] == {values}
    assert len(found["shuffled"]) == 1 and found["shuffled"] != {values}
    assert found["shuffled"] == found["shuffled-figures"] == found["shuffled-audited"]
    for layout, processes in (("one_core", 1), ("processes", 16)):
        figures = report["figures"][layout]
        assert {side for side, each in figures.items() if "records_over_it" in each} == set(sides[3:])
        assert figures["shuffled-audited"]["processes"]["median"] == processes
    assert "; records over it" in done.stdout


def test_a_label_of_version_1_is_not_timed():
    done = script("goldfish_compare.py", "--label", goldfish_run.SETS, "--games", 32, "--pairs", 1)
    assert (done.returncode, done.stdout) == (2, "") and "--label: invalid choice: 'sets-1'" in done.stderr
    assert goldfish_run.of_today() == []


@pytest.mark.parametrize("layout, audits", [("one_core", [(3, 16)]), ("processes", [
    (0 if chunk == 3 else None, 1) for chunk in range(16)])])
def test_what_each_process_is_asked_for(stand_in, monkeypatch, layout, audits):
    # Not read off the script: a report does not say what was asked. The run's first seed is 14,599,011.
    asked, played = {}, goldfish_run.played

    def watched(binary, request):
        asked[request.chunks[0].seed] = (request.answer, request.audit, len(request.chunks))
        return played(binary, request)
    monkeypatch.setattr(goldfish_run, "played", watched)
    monkeypatch.setattr(run, "subprocess", run.subprocess)      # which the comparison replaces with its own
    deck = goldfish_reference.load("anvil-chorus")
    goldfish_compare.play_blood(goldfish_reference, deck, goldfish_reference.export_chunks(32), layout, stand_in,
                                "audited")
    assert [asked[seed] for seed in sorted(asked)] == [("figures", *each) for each in audits]
    for answer in ("figures", "records"):
        asked.clear()
        goldfish_compare.play_blood(goldfish_reference, deck, goldfish_reference.export_chunks(32), layout,
                                    stand_in, answer)
        assert set(asked.values()) == {(answer, None, 16 if layout == "one_core" else 1)}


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


# --- Step 4's figures off the samples: the arithmetic of a record, which plays nothing ---

SUMMARY = BENCH / "results/goldfish_step4_scripts/summary.py"


ONE_CORE, PROCESSES = "one_core", "processes"
# By layout, of the four sides in the order of SIDES: the peaks end to end, of what plays, of the process that asks.
PEAKS = {ONE_CORE: ((60, 50, 90, 120), (40, 30, 10, 20), (55, 45, 80, 110)),
         PROCESSES: ((600, 540, 120, 200), (500, 450, 50, 100), (65, 64, 90, 128))}
# Whose load tells whether a round is quiet; the three others' is 2.
LOADED = {ONE_CORE: "patched", PROCESSES: "recorded"}


def made_up_run(path: Path, started: str, rounds: dict, engine: dict) -> dict:
    """A run by layout: ``rounds``, each the four sides' wall seconds and a load; ``engine``, what part of its own CPU
    time each Blood's engine takes. A Python takes twice its wall time in CPU time, Blood once."""
    sides = ("pinned", "patched", "shuffled", "recorded")       # those of the runs of step 4

    def sample(layout, number, side):
        place = sides.index(side)
        # The warm-up is of seconds that no figure may hold.
        row = rounds[layout][number - 1] if number else (10**6, 10**5, 10**-3, 10**-4, 1)
        cpu = row[place] * (2 if place < 2 else 1)
        whole, own, asks = (peaks[place] for peaks in PEAKS[layout])
        return {"layout": layout, "side": side, "round": number, "end_to_end_wall_s": row[place],
                "end_to_end_cpu_s": cpu, "engine_cpu_s": cpu * (1 if place < 2 else engine[layout][place - 2]),
                "end_to_end_peak_mib": whole, "peak_mib": own, "driver_peak_mib": asks,
                "loadavg_before": [row[4] if side == LOADED[layout] else 2, 0, 0],
                "fingerprint": "own" if side == "shuffled" else "python's"}
    admitted = {side: {"exporter_sha1": "patch" if side == "patched" else "pin", "games": f"games of {side}"}
                for side in sides}
    admitted["patched"]["further"] = {"games": 100, "records": "further"}
    report = {"cpu_count": 18, "started": started, "deck": "a deck", "games": 16, "pairs": len(rounds[ONE_CORE]),
              "python": "3.13", "binary": {"label": "one", "flags": [], "sha1": "a"}, "admitted": admitted,
              "samples": [sample(layout, number, side) for layout in (ONE_CORE, PROCESSES)
                          for number in range(len(rounds[ONE_CORE]) + 1) for side in sides]}
    path.write_text(json.dumps(report))
    return report


@pytest.fixture
def two_runs(tmp_path):
    first, second = tmp_path / "first.json", tmp_path / "second.json"
    # Pinned, patched, shuffled, recorded, load. Behind a round, pinned and patched over shuffled; over recorded.
    made_up_run(first, "at 1", {
        ONE_CORE: [(20, 12, 2, 4, 17.9),                    # 10, 6; 5, 3; quiet
                   (20, 8, 1, 2, 18.0),                     # 20, 8; 10, 4; 18.0 is not under 18
                   (360, 200, 4, 5, 40)],                   # 90, 50; 72, 40
        PROCESSES: [(12, 9, 3, 6, 20),                      # 4, 3; 2, 1.5
                    (14, 7, 2, 7, 25),                      # 7, 3.5; 2, 1
                    (18, 6, 1, 3, 19)]},                    # 18, 6; 6, 2
        {ONE_CORE: (1 / 4, 1 / 10), PROCESSES: (1 / 5, 1 / 2)})
    made_up_run(second, "at 2", {
        ONE_CORE: [(150, 100, 5, 10, 3),                    # 30, 20; 15, 10; quiet
                   (120, 60, 3, 8, 30),                     # 40, 20; 15, 7.5
                   (100, 70, 2, 4, 4)],                     # 50, 35; 25, 17.5; quiet
        PROCESSES: [(40, 30, 5, 10, 31),                    # 8, 6; 4, 3
                    (36, 20, 4, 5, 6),                      # 9, 5; 7.2, 4; quiet
                    (22, 16, 2, 1, 18)]},                   # 11, 8; 22, 16
        {ONE_CORE: (1 / 2, 1 / 5), PROCESSES: (1 / 10, 1 / 4)})
    return first, second


def summed_up(asked: str) -> subprocess.CompletedProcess:
    return script(SUMMARY, asked)


def test_the_medians_of_two_runs_are_of_their_rounds_together(two_runs):
    first, second = two_runs
    done = summed_up(f"{first}+{second}")
    assert done.returncode == 0, done.stderr
    one_core, processes = done.stdout.split("\n## ")[1:]
    assert one_core.startswith("first + second, one_core, 6 rounds, load 2.0 to 40.0 before a sample\n")
    assert processes.startswith("first + second, processes, 6 rounds, load 2.0 to 31.0 before a sample\n")

    def holds(text, *lines):
        assert [line for line in lines if line not in text] == []
    # Pinned over shuffled 10, 20, 30, 40, 50, 90: 35. The runs' medians, 20 and 40, would give 30; the sides', 110
    # and 2.5, 44. Patched 6, 8, 20, 20, 35, 50: 20, not 14, nor 26 of 65 and 2.5.
    holds(one_core, "| End to end, wall s | 110.00 (20.00 to 360.00) | 65.00 (8.00 to 200.00) | "
          "2.500 (1.000 to 5.000) | 4.500 (2.000 to 10.000) |",
          "| End to end, CPU s | 220.00 (40.00 to 720.00) | 130.00 (16.00 to 400.00) | 2.500 (1.000 to 5.000) |",
          "end_to_end_wall_s 35x and 20x (35.0x, 20.0x), by the sides' medians 44.0x, 26.0x;",
          "end_to_end_cpu_s 70x and 40x (70.0x, 40.0x), by the sides' medians 88.0x, 52.0x;",
          # Python's 2 over a quarter of Blood's second and then over a half: 80, 160, 720 and 120, 160, 200.
          "shuffled, over pinned and patched: engine_cpu_s 160x and 80x (160x, 80.0x), by the sides' medians 220x, "
          "130x;",
          "end_to_end_peak_mib -1.5x and -1.8x (-1.50x, -1.80x)", "; peak_mib 4.0x and 3.0x (4.00x, 3.00x)",
          "; driver_peak_mib -1.5x and -1.8x (-1.45x, -1.78x)",
          # Three quarters and then a half: 62.5%. The medians' own part, 1.5 of 2.5 s, would be 60%.
          "shuffled: Python's part of the CPU time end to end: 62%, 62.5% (50.0% to 75.0%), s 1.500 (0.750 to 3.000)",
          # Over recorded 5, 10, 15, 15, 25, 72: 15, and 3, 4, 7.5, 10, 17.5, 40: 8.75.
          "end_to_end_wall_s 15x and 8.8x (15.0x, 8.75x), by the sides' medians 24.4x, 14.4x;",
          "recorded, over pinned and patched: engine_cpu_s 175x and 90x (175x, 90.0x)",
          "recorded: Python's part of the CPU time end to end: 85%, 85.0% (80.0% to 90.0%), s 4.050 (1.800 to 8.000)")
    # Over shuffled 4, 7, 8, 9, 11, 18: 8.5, not 8 of the runs' 7 and 9, nor 8 of 20 and 2.5; 3, 3.5, 5, 6, 6, 8: 5.5.
    holds(processes, "| End to end, wall s | 20.00 (12.00 to 40.00) | 12.50 (6.00 to 30.00) | "
          "2.500 (1.000 to 5.000) | 5.500 (1.000 to 10.000) |",
          "end_to_end_wall_s 8.5x and 5.5x (8.50x, 5.50x), by the sides' medians 8.00x, 5.00x;",
          "end_to_end_cpu_s 17x and 11x (17.0x, 11.0x), by the sides' medians 16.0x, 10.0x;",
          "shuffled, over pinned and patched: engine_cpu_s 170x and 80x (170x, 80.0x)",
          "end_to_end_peak_mib 5.0x and 4.5x (5.00x, 4.50x)", "; peak_mib 10x and 9.0x (10.0x, 9.00x)",
          "shuffled: Python's part of the CPU time end to end: 85%, 85.0% (80.0% to 90.0%), s 2.100 (0.800 to 4.500)",
          # Over recorded 2, 2, 4, 6, 7.2, 22: 5; 1, 1.5, 2, 3, 4, 16: 2.5.
          "end_to_end_wall_s 5.0x and 2.5x (5.00x, 2.50x), by the sides' medians 3.64x, 2.27x;",
          "recorded, over pinned and patched: engine_cpu_s 28x and 16x (28.0x, 16.0x)",
          "recorded: Python's part of the CPU time end to end: 62%, 62.5% (50.0% to 75.0%), s 3.250 (0.750 to 7.500)")
    # The quiet rounds. One core: the first run's one, 10; the second's 30 and 50, 40; the three together, 30.
    holds(one_core, "together, wall end to end, all rounds: 6, load 2.0 to 40.0; shuffled over pinned 35.0x (10.0x to "
          "90.0x), over patched 20.0x (6.00x to 50.0x), quoted 35x and 20x (35.0x, 20.0x); recorded over pinned 15.0x "
          "(5.00x to 72.0x), over patched 8.75x (3.00x to 40.0x)",
          "together, wall end to end, quiet rounds: 3, load 2.0 to 17.9; shuffled over pinned 30.0x (10.0x to 50.0x), "
          "over patched 20.0x (6.00x to 35.0x), quoted 30x and 20x (30.0x, 20.0x); recorded over pinned 15.0x "
          "(5.00x to 25.0x), over patched 10.0x (3.00x to 17.5x)",
          "first, wall end to end, all rounds: 3, load 2.0 to 40.0; shuffled over pinned 20.0x (10.0x to 90.0x)",
          "first, wall end to end, quiet rounds: 1, load 2.0 to 17.9; shuffled over pinned 10.0x (10.0x to 10.0x)",
          "second, wall end to end, all rounds: 3, load 2.0 to 30.0; shuffled over pinned 40.0x (30.0x to 50.0x)",
          "second, wall end to end, quiet rounds: 2, load 2.0 to 4.0; shuffled over pinned 40.0x (30.0x to 50.0x), "
          "over patched 27.5x (20.0x to 35.0x)")
    # With 16 processes one round of the second run alone.
    holds(processes, "together, wall end to end, quiet rounds: 1, load 2.0 to 6.0; shuffled over pinned 9.00x (9.00x "
          "to 9.00x), over patched 5.00x (5.00x to 5.00x)", "first, wall end to end, quiet rounds: 0\n",
          "second, wall end to end, quiet rounds: 1, load 2.0 to 6.0; shuffled over pinned 9.00x")


def test_a_figure_is_rounded_once(tmp_path):
    # 1.549 is 1.5, and 17.46 is 17; by way of 1.55 and 17.5 they would be 1.6 and 18.
    for wall, said in ((3.098, "3.1x and 1.5x (3.10x, 1.55x)"), (34.92, "35x and 17x (34.9x, 17.5x)")):
        rounds = [(wall, wall / 2, 1, 1, 1)]
        made_up_run(tmp_path / f"{wall}.json", "at 1", {ONE_CORE: rounds, PROCESSES: rounds},
                    {ONE_CORE: (1, 1), PROCESSES: (1, 1)})
        assert f"quoted {said}" in summed_up(tmp_path / f"{wall}.json").stdout


def test_how_pooled_runs_differ_from_one(two_runs):
    first, second = two_runs
    said = summed_up(f"{first},{first}+{second}").stdout
    # Medians of the first run and of both, CPU s: 40 to 220, 24 to 130, 2 to 2.5, 4 to 4.5. The pairs': 40 to 70.
    assert "one_core, end_to_end_cpu_s: pinned +450.0%, patched +441.7%, shuffled +25.0%, recorded +12.5%\n" in said
    assert "  shuffled, by pairs: over pinned 40.0x to 70.0x (+75.0%), over patched 16.0x to 40.0x (+150.0%)\n" in said
    # 28 to 40, 14 to 25, 2 to 2.5, 6 to 5.5; 14 to 17 and 7 to 11.
    assert "processes, end_to_end_cpu_s: pinned +42.9%, patched +78.6%, shuffled +25.0%, recorded -8.3%\n" in said
    assert "  shuffled, by pairs: over pinned 14.0x to 17.0x (+21.4%), over patched 7.00x to 11.0x (+57.1%)\n" in said


@pytest.mark.parametrize("change, said", [
    (lambda run: run["samples"].pop(), "second.json: processes is not 3 rounds and a warm-up of the four sides"),
    (lambda run: run.update(samples=[each for each in run["samples"] if each["round"] != 2]),
     "second.json: one_core is not 3 rounds and a warm-up of the four sides"),
    (lambda run: run["samples"].append(run["samples"][5]), "second.json: one_core, round 1 has patched twice"),
    (lambda run: run.update(started="at 1"), "one run twice"),
    (lambda run: run.update(deck="another"), "second.json: other deck than"),
    (lambda run: run["binary"].update(sha1="b"), "second.json: other binary than"),
    (lambda run: run.update(python="3.14"), "second.json: other python than"),
    (lambda run: run["admitted"]["pinned"].update(exporter_sha1="another"), "second.json: other exporters than"),
    (lambda run: run["admitted"]["patched"].update(exporter_sha1="another"), "second.json: other exporters than"),
    (lambda run: run["admitted"]["recorded"].update(games="others"), "second.json: other admitted games than"),
    (lambda run: run["admitted"]["patched"]["further"].update(records="others"),
     "second.json: other admitted games than"),
    (lambda run: run["samples"][-1].update(fingerprint="other games"), "second.json: other results than"),
    (lambda run: run.update(cpu_count=8), "second.json: 8 cores, not 18"),
], ids=["a sample less", "a round less", "a round twice", "a run twice", "deck", "binary", "python", "pinned exporter",
        "patched exporter", "admitted games", "further games", "result", "cores"])
def test_runs_that_do_not_pool_are_refused(two_runs, change, said):
    first, second = two_runs
    report = json.loads(second.read_text())
    change(report)
    second.write_text(json.dumps(report))
    done = summed_up(f"{first}+{second}")
    assert (done.returncode, done.stdout) == (1, "")
    assert said in done.stderr


def test_runs_of_other_lengths_are_not_pooled(two_runs, tmp_path):
    rounds = [(4, 2, 1, 1, 1)] * 4
    made_up_run(tmp_path / "longer.json", "at 3", {ONE_CORE: rounds, PROCESSES: rounds},
                {ONE_CORE: (1, 1), PROCESSES: (1, 1)})
    done = summed_up(f"{two_runs[0]}+{tmp_path / 'longer.json'}")
    assert done.returncode == 1 and "longer.json: other pairs than" in done.stderr
