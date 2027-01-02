"""The benchmark of Blood against Python (bench/compare.py; Blood against Blood:
tests/test_compare_stages.py), the shuffles' share of it
(bench/shuffle_share.py) and the baseline it reads (bench/python_baseline.py),
through their command lines but where a test says otherwise; and the results file, the
binaries refused and the decks kept of every benchmark's run, the goldfish's too.

    uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_bench.py

What they time is not on this branch: a stand-in plays in the place of the old engine's decks and of each of its
binaries (mana_stand_in.py), and one in that of a goldfish (goldfish_labels.py). With the binaries themselves these
tests run at the head of their branch (bench/old_suite.py).
"""

import contextlib
import errno
import itertools
import json
import os
import random
import resource
import subprocess
import sys
import time
from collections import Counter
from types import SimpleNamespace

import pytest

import compare
import compare_layouts
import compare_stages
import goldfish_answers
import goldfish_pairs
import goldfish_run
import mana_stand_in
import python_baseline
import run
import shuffle_share
import wire
from goldfish_labels import bench_with, listed as listed_goldfish
from goldfish_stand_in import program

GAMES = 320
SECONDS = {"loop_one_core": ["wall_s"], "engine_one_core": ["cpu_s"], "end_to_end_one_core": ["wall_s", "cpu_s"],
           "parallel": ["wall_s", "cpu_s"]}
MIB = 2 ** 20
BOTH = list(run.STAGES)[:2]     # stage 1 and the next one listed, whatever its label
THREADED = [label for label, stage in run.STAGES.items() if stage.threaded]
# The sha1 of each label's file (mana_stand_in.LABEL), by shasum; of 32 games of the made-up anvil-chorus the sha256 of
# what Python and what the stand-in of a binary record, and the libraries that Python deals in 160. Each is written down
# from bench/results/stand_in_records_catchup_run2.txt, whose script plays without the stand-in.
SHA1 = {"stage1": "259e621bee5fc1b653ac1380a1723db144a378d4", "lto": "93bc1582a4a0d7a9989890f6fff30db409cf1c6a",
        "ids": "8f519323024439dfeee4da34585e0d0096f5389f", "buffers": "a2815265daa376b2c667fd6ad83ffc60738aab7c",
        "payment": "9a9c4f9fdcb6bd169a6a8dc6c305f46216be5126", "records": "f068a33563b4939c36e439ed1c94450bc54f14dc",
        "threads": "9a2731c4db5f45d549436c3f5d3a24e189f9ecc4"}
PYTHONS = "eb7991ebe1e64a57e5420cf4a3c10d8b51f6478b584521cd4353d97b6ca75190"
BINARYS = "be8a5685f6d05f873c5c4a69629585ac6b49d29253ae43fc050f7fbf033bb3e2"
DEALS_OF_160 = 188
MANA = (compare, compare_stages, compare_layouts, shuffle_share, python_baseline)
SIX = "argument --pairs: must be a multiple of 6, the least that is a multiple of twice the sides of each layout"


@pytest.fixture(autouse=True)
def stand_ins(monkeypatch, tmp_path_factory, mana_binary, keeping) -> None:
    """Every label stands for a stand-in, in this process and in those that the scripts start."""
    folder = tmp_path_factory.mktemp("scripts")
    mana_stand_in.all_stand_in(monkeypatch, folder, mana_binary, *MANA)
    listed_goldfish(monkeypatch, folder / "plain", keeping, decks=("anvil-chorus", "zada-hedron-grinder"))
    for script in (goldfish_answers, goldfish_pairs):
        monkeypatch.setattr(script, "__file__", str(bench_with(folder, script.__name__, plain=keeping)))


def compared(monkeypatch, tmp_path, *options: str) -> tuple[dict, object]:
    """compare.py's main in this process, by default the fewest groups: its file
    and what it left with. The sides still run in processes of their own."""
    out = tmp_path / "new" / "compare.json"
    monkeypatch.setattr(sys, "argv", ["compare.py", "--json", str(out), *options])
    code = None
    try:
        compare.main()
    except SystemExit as left:
        code = left.code
    return json.loads(out.read_text()) if out.exists() else {}, code


def test_the_command_line_reports_every_figure_of_every_deck(tmp_path):
    out = tmp_path / "compare.json"
    done = subprocess.run([sys.executable, compare.__file__, "--games", str(GAMES), "--json", str(out)],
                          capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    report = json.loads(out.read_text())
    assert (report["games"], report["pairs"], report["cpu_count"] > 0) == (GAMES, 4, True)
    assert report["binaries"] == {"stage1": {"commit": "f7ee7534", "flags": [], "sha1": SHA1["stage1"]}}
    assert report["threads"] == {"one_core": 1, "parallel": 1}
    assert sum(report["cores"].values()) == report["cpu_count"]
    assert report["blood"].startswith("blood 0.0.26")
    assert [each["deck"] for each in report["decks"]] == list(wire.DECK_IDS)
    for deck in report["decks"]:
        assert deck["deck"] in done.stdout
        assert deck["void_samples"] == 0
        [(label, figures)] = deck["figures"].items()
        assert label == "stage1" and {name: list(figures[name]) for name in SECONDS} == SECONDS
        for name, keys in SECONDS.items():
            for key in keys:
                timing = figures[name][key]
                # 320 games: between a thousandth of a second and a minute.
                assert all(0.001 < timing[side]["median"] < 60 for side in ("python", "blood")), (name, key)
                assert f"\n  stage1: {name} {key}: python median " in done.stdout
        assert deck["against_first"] == {}

        # A warm-up and four groups of each layout, twice as many as there are
        # sides; one side first, then the other.
        assert [(each["side"], each["label"], each["pair"], each["position"], each["warm_up"])
                for each in deck["samples"]] == [
            (f"{language}_{layout}", label, pair, position, pair == 0) for layout in ("one_core", "parallel")
            for pair, group in enumerate(["PB", "BP", "PB", "BP", "PB"])
            for position, (language, label) in enumerate(
                ({"P": ("python", "python"), "B": ("blood", "stage1")}[each] for each in group), 1)]
        assert deck["positions"] == {layout: {"python": [2, 2], "stage1": [2, 2]}
                                     for layout in ("one_core", "parallel")}
        zada = {"engine_ready_by_turn_4"} if deck["deck"] == "zada-hedron-grinder" else set()
        for each in deck["samples"]:
            assert len(each["loadavg_before"]) == len(each["loadavg_after"]) == 3
            # A Python process with the exporter in it: tens of MiB, in bytes.
            assert 10 * MIB < each["driver_peak_before_bytes"] <= each["driver_peak_bytes"] < 1024 * MIB
            assert each["whole_process"]["cpu_s"] >= each["cpu_s"]
            assert {outcome["n"] for outcome in each["outcomes"].values()} == {GAMES}
            if each["side"].startswith("blood"):
                assert set(each["sanity"]) == {"mana_by_turn_4", "commander_by_turn_4", "curve_out_games"} | zada
                assert each["void"] == [] and all(check["held"] for check in each["sanity"].values())
                peaks = [binary["peak_bytes"] for binary in each["binaries"]]
                assert len(peaks) == (1 if each["side"] == "blood_one_core" else 16)
                assert all(MIB < peak < 100 * MIB for peak in peaks)
                assert each["largest_child_peak_bytes"] in peaks
            else:
                assert each["children_peak_sum_bytes"] == 0
        blood, python = deck["samples"][2:4]
        assert python["loop_s"] <= python["wall_s"] and python["loop_cpu_s"] <= python["cpu_s"]
        assert blood["loop_s"] <= blood["binaries"][0]["wall_s"] <= blood["wall_s"]
        assert blood["binaries"][0]["cpu_s"] <= blood["cpu_s"]


def test_every_listed_binary_is_timed_on_the_same_records(tmp_path):
    # The binaries as they are listed, however many: with Python, twice as many
    # groups as sides.
    labels, out = list(run.STAGES), tmp_path / "compare.json"
    done = subprocess.run([sys.executable, compare.__file__, "--labels", *labels, "--decks", "anvil-chorus", "--games",
                           "32", "--json", str(out)], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    report = json.loads(out.read_text())
    [deck] = report["decks"]
    sides = ["python", *labels]
    assert (list(report["binaries"]), report["pairs"]) == (labels, 2 * len(sides))
    assert {label: binary["sha1"] for label, binary in report["binaries"].items()} == SHA1
    assert deck.keys() == {"deck", "fingerprints", "void_samples", "positions", "figures", "against_first", "samples"}
    assert deck["void_samples"] == 0
    # In one process on several threads only the binaries that play so, and Python.
    several = ["python", *THREADED]
    assert deck["positions"] == {
        **{layout: {side: [2] * len(sides) for side in sides} for layout in ("one_core", "parallel")},
        "one_process": {side: [2 * len(sides) // len(several)] * len(several) for side in several}}
    assert report["threads"] == {"one_core": 1, "parallel": 1, "one_process": min(16, os.cpu_count())}
    told = {side: {each["fingerprint"] for each in deck["samples"] if each["label"] == side} for side in sides}
    assert told == {"python": {PYTHONS}, **{label: {BINARYS} for label in labels}}
    assert deck["fingerprints"] == {"python": PYTHONS, "blood": BINARYS}
    # Each label against Python; each but the first against the first.
    assert (list(deck["figures"]), list(deck["against_first"])) == (labels, labels[1:])
    for figures in (*deck["figures"].values(), *deck["against_first"].values()):
        assert {name: list(figures[name]) for name in SECONDS} == SECONDS
    assert [label for label, figures in deck["figures"].items() if "one_process" in figures] == THREADED
    assert {each["side"] for each in deck["samples"][2 * len(sides) * (2 * len(sides) + 1):]} == {
        "python_parallel", "blood_one_process"}
    for label in THREADED:
        assert list(deck["figures"][label]["one_process"]) == ["wall_s", "cpu_s"]
        assert f"\n  {label}: one_process wall_s: python median " in done.stdout
    for beside in deck["against_first"].values():
        assert {len(ratio["samples"]) for figure in beside.values() for ratio in figure.values()} == {2 * len(sides)}


def compared_with(tmp_path, mana_binary, labels: list[str],
                  scripts: dict[str, str]) -> tuple[dict, subprocess.CompletedProcess]:
    """compare.py's command line on anvil-chorus at 32 games, on binaries of the
    test's own among its labels: shell scripts, stage 1's binary $ENGINE in them."""
    out, others = tmp_path / "compare.json", {
        label: program(tmp_path / label, f"#!/bin/sh\nENGINE='{mana_binary}'\n{script}\n")
        for label, script in scripts.items()}
    script = mana_stand_in.script_of(tmp_path, "compare", mana_stand_in.stages_of(mana_binary, **others))
    done = subprocess.run([sys.executable, script, "--labels", *labels, "--decks",
                           "anvil-chorus", "--games", "32", "--json", out], capture_output=True, text=True)
    return json.loads(out.read_text()) if out.exists() else {}, done


# Python, plain, large and blank, group by group: 0, the warm-up, and twice as
# many as there are sides.
ORDER = ["PABL", "ALPB", "LBAP", "BPLA", "PABL", "ALPB", "LBAP", "BPLA", "PABL"]
# What large says its loops took, in ns a chunk, 16 chunks a one-core sample: 128 s
# in the warm-up, then 4, 2, 0.5, 1, 0.25, 0.125, 8 and 1 s.
LARGE_NS = "8000000000 250000000 125000000 31250000 62500000 15625000 7812500 500000000 62500000"


def test_each_label_s_samples_are_its_binary_s_at_every_position(tmp_path, mana_binary):
    # Not told with the real binaries: their answers are the same and their times
    # not known beforehand. Three of the test's own, each stage 1 with a mark: the
    # loop time it tells, 1 s a one-core sample for plain and 2 s for blank; large
    # holds 64 MiB, where stage 1 at 32 games takes under 10; blank writes a byte
    # more before each answer.
    def telling(ns, engine='"$ENGINE"'):
        return f'exec 3>&1; {engine} 2>&1 >&3 | sed "s/loop_ns .*/loop_ns {ns}/" >&2'
    holding = f"""{sys.executable} -c '
import subprocess, sys
held = b"1" * (64 * 2**20)
sys.exit(subprocess.run([sys.argv[1]]).returncode)' "$ENGINE" """
    count = tmp_path / "count"
    report, done = compared_with(tmp_path, mana_binary, ["plain", "large", "blank"], {
        "plain": telling(62_500_000),
        "large": f"""echo >> '{count}'; ns=$(echo {LARGE_NS} | cut -d ' ' -f $(wc -l < '{count}'))
{telling("${ns:-1}", holding)}""",
        "blank": f"printf ' '; {telling(125_000_000)}"})
    assert done.returncode == 0, done.stderr
    assert (list(report["binaries"]), report["pairs"]) == (["plain", "large", "blank"], 8)
    [deck] = report["decks"]
    layouts, names = ("one_core", "parallel"), {"P": "python", "A": "plain", "L": "large", "B": "blank"}
    assert [(each["side"].partition("_")[2], each["pair"], each["position"], each["label"])
            for each in deck["samples"]] == [
        (layout, pair, position, names[side]) for layout in layouts for pair, group in enumerate(ORDER)
        for position, side in enumerate(group, 1)]
    answers = {}        # the sizes of a layout's answers, by label
    for each in deck["samples"]:
        binaries, layout = each.get("binaries", []), each["side"].partition("_")[2]
        assert len(binaries) == (0 if each["label"] == "python" else 16 if layout == "parallel" else 1)
        assert all((binary["peak_bytes"] > 64 * MIB) == (each["label"] == "large") for binary in binaries)
        answers.setdefault((layout, each["label"]), set()).add(sum(binary["response_bytes"] for binary in binaries))
    for layout, processes in (("one_core", 1), ("parallel", 16)):
        [size] = answers[layout, "plain"]
        assert (answers[layout, "large"], answers[layout, "blank"]) == ({size}, {size + processes})
    assert deck["positions"] == {layout: {name: [2, 2, 2, 2] for name in names.values()} for layout in layouts}
    for layout in layouts:
        assert (f"\n  {layout}, groups with each side 1st, 2nd and so on: "
                "python 2/2/2/2, plain 2/2/2/2, large 2/2/2/2, blank 2/2/2/2\n") in done.stdout

    # The figures: each binary's own, in the order of the groups, without the
    # warm-up. large's medians are not its means, 2.11 s and a ratio of 2.11.
    loops = {label: figures["loop_one_core"]["wall_s"] for label, figures in deck["figures"].items()}
    assert {label: loop["blood"]["samples"] for label, loop in loops.items()} == {
        "plain": [1] * 8, "large": [4, 2, 0.5, 1, 0.25, 0.125, 8, 1], "blank": [2] * 8}
    assert loops["large"]["blood"]["median"] == 1
    beside = {label: figures["loop_one_core"]["wall_s"] for label, figures in deck["against_first"].items()}
    assert beside == {
        "large": {"median": 1, "min": 0.125, "max": 8, "samples": [0.25, 0.5, 2, 1, 4, 8, 0.125, 1]},
        "blank": {"median": 0.5, "min": 0.5, "max": 0.5, "samples": [0.5] * 8}}
    assert "\n  large: loop_one_core wall_s: python median " in done.stdout
    assert "\n  plain over large: loop_one_core wall_s: ratio min 0.12 median 1.00 max 8.00\n" in done.stdout
    # Under 10 MiB over more than 64, in the parallel layout too.
    for layout in layouts:
        peaks = deck["against_first"]["large"][f"peak_memory_{layout}"]["largest_child_peak_bytes"]
        assert len(peaks["samples"]) == 8 and 0 < peaks["min"] <= peaks["max"] < 10 / 64


@pytest.mark.parametrize("script", [
    # Stage 1 on other seeds: 20261228 to 20261243 become 30261228 and on.
    pytest.param('sed "s/\\"seed\\":2/\\"seed\\":3/g" | "$ENGINE"', id="other-deals"),
    # A game with a tapped land on turn 2 moved from one chunk's count to
    # another's: merged, the records are stage 1's.
    pytest.param(f"""exec {sys.executable} -c '
import json, subprocess, sys
done = subprocess.run([sys.argv[1]], stdin=sys.stdin, capture_output=True, text=True)
answer = json.loads(done.stdout)
counts = [record["tapped_land_turns"] for [record] in answer["chunks"]]
if len(counts) > 1:
    fewer = next(each for each in counts if each["2"] > 0)
    more = next(each for each in counts if each is not fewer and each["2"] < 2)
    fewer["2"] -= 1
    more["2"] += 1
print(json.dumps(answer))
print(done.stderr, end="", file=sys.stderr)' "$ENGINE" """, id="chunks-that-cancel"),
])
def test_labels_of_other_records_are_not_compared(script, tmp_path, mana_binary):
    # Not reached with the real binaries: a listed one has stage 1's records.
    report, done = compared_with(tmp_path, mana_binary, ["stage1", "other"], {"other": script})
    assert (report, done.returncode) == ({}, 1)
    assert done.stderr.startswith("anvil-chorus: blood_one_core (other) gave another record: ")


# --- The schedule ---


@pytest.mark.parametrize("sides, order", [
    ("PA", ["PA", "AP", "PA", "AP", "PA"]),
    ("PAB", ["PAB", "ABP", "BPA", "BAP", "PBA", "APB", "PAB"]),
    ("PABC", ["PACB", "ABPC", "BCAP", "CPBA", "PACB", "ABPC", "BCAP", "CPBA", "PACB"]),
    ("PABCD", ["PADBC", "ABPCD", "BCADP", "CDBPA", "DPCAB", "CBDAP", "DCPBA", "PDACB", "APBDC", "BACPD", "PADBC"]),
])
def test_the_order_of_the_sides_is_a_williams_design(sides, order):
    # The command line does not reach more sides than ``STAGES`` has labels plus
    # Python, and stand-ins to fill the table up would test the stand-ins. The order
    # of two, three and four sides is read off runs too (the command line's test, the
    # void samples' and the one above); no run reads a longer one. The rows are
    # written by hand: the sides 0, 1, k-1, 2, k-2 and so on, all moved on by one
    # from group to group; an odd number's second cycle backwards; then the first
    # again.
    assert ["".join(compare.schedule(list(sides), number)) for number in range(len(order))] == order


@pytest.mark.parametrize("count", range(2, 9))
def test_each_side_is_as_often_at_each_position_and_after_each_other(count):
    # Not reached by the command line: more sides than ``STAGES`` has labels plus
    # Python (stand-ins for the rest would test the stand-ins), and a start at
    # another group than the first. Twice as many groups as sides.
    sides = list(range(count))
    for start in range(2 * count):
        rows = [compare.schedule(sides, number) for number in range(start, start + 2 * count)]
        assert Counter((place, side) for row in rows for place, side in enumerate(row)) == {
            (place, side): 2 for place in range(count) for side in sides}
        assert Counter(pair for row in rows for pair in zip(row, row[1:])) == {
            (one, other): 2 for one in sides for other in sides if one != other}


@pytest.mark.parametrize("count, others, itself", [
    (2, {(2,)}, {2}), (3, {(2, 3), (3, 3)}, {0, 1}), (4, {(2, 2, 4)}, {0}), (5, {(2, 2, 3, 3)}, {0}),
    (6, {(2, 2, 2, 2, 4)}, {0}), (7, {(2, 2, 2, 2, 3, 3)}, {0}), (8, {(2, 2, 2, 2, 2, 2, 4)}, {0})])
def test_what_the_process_before_is_across_the_groups(count, others, itself):
    # Not reached by the command line, as above: more sides than ``STAGES`` has
    # labels plus Python. What README.md says is left uneven: how often a side comes
    # straight after each other one, and after itself, from the warm-up's last
    # process on.
    played = [side for number in range(2 * count + 1) for side in compare.schedule(list(range(count)), number)]
    after = Counter(zip(played[count - 1:], played[count:]))
    assert {tuple(sorted(after[one, side] for one in range(count) if one != side)) for side in range(count)} == others
    assert {after[side, side] for side in range(count)} == itself


# --- The figures ---


def test_the_figures_come_from_the_samples_they_name():
    # Not reached end to end: a real run's times are not known beforehand. The
    # real sides run in test_the_command_line_reports_every_figure_of_every_deck.
    # Three pairs on one core and one in parallel, each number made up and there
    # once in its pair, the ratios worked by hand; no median is its mean.
    def side(base, *binaries, **loops):
        return {**loops, "wall_s": base + 1, "cpu_s": base + 2, "driver_peak_before_bytes": base + 3,
                "driver_peak_bytes": base + 4, "largest_child_peak_bytes": base + 5,
                "children_peak_sum_bytes": base + 6,
                "binaries": [dict(zip(("wall_s", "cpu_s", "peak_bytes"), each)) for each in binaries]}
    one_core = [(side(99, loop_s=10, loop_cpu_s=9), side(19, (5, 3, 600), loop_s=4)),
                (side(39, loop_s=24, loop_cpu_s=28), side(9, (6, 7, 800), loop_s=3)),
                (side(159, loop_s=60, loop_cpu_s=80), side(79, (11, 8, 1600), loop_s=2))]
    parallel = [(side(29), side(4, (1, 1, 1), (1, 1, 1)))]
    one_process = [(side(299), side(9, (1, 1, 1)))]
    found = compare.figures_of(one_core, parallel, one_process)
    assert {"parallel", "one_process"} <= found.keys()

    def samples(name, key):
        return [found[name][key][each]["samples"] for each in ("python", "blood", "python_over_blood")]
    assert samples("loop_one_core", "wall_s") == [[10, 24, 60], [4, 3, 2], [2.5, 8.0, 30.0]]
    assert samples("engine_one_core", "cpu_s") == [[9, 28, 80], [3, 7, 8], [3.0, 4.0, 10.0]]
    assert samples("end_to_end_one_core", "wall_s") == [[100, 40, 160], [20, 10, 80], [5.0, 4.0, 2.0]]
    assert samples("end_to_end_one_core", "cpu_s") == [
        [101, 41, 161], [21, 11, 81], [pytest.approx(4.809524), pytest.approx(3.727273), pytest.approx(1.987654)]]
    assert samples("parallel", "wall_s") == [[30], [5], [6.0]]
    assert samples("parallel", "cpu_s") == [[31], [6], [pytest.approx(5.166667)]]
    assert samples("one_process", "wall_s") == [[300], [10], [30.0]]
    assert samples("one_process", "cpu_s") == [[301], [11], [pytest.approx(27.363636)]]
    assert found["loop_one_core"]["wall_s"]["python_over_blood"] == {
        "median": 8.0, "min": 2.5, "max": 30.0, "samples": [2.5, 8.0, 30.0]}
    assert [found["loop_one_core"]["wall_s"][each]["median"] for each in ("python", "blood")] == [24, 3]
    assert {key: each["samples"] for key, each in found["blood_process_one_core"].items()} == {
        "wall_s": [5, 6, 11], "cpu_s": [3, 7, 8], "peak_bytes": [600, 800, 1600]}
    memory = {layout: {language: {key: each["samples"] for key, each in peaks.items()}
                       for language, peaks in sides.items()} for layout, sides in found["peak_memory"].items()}
    keys = ("driver_peak_before_bytes", "driver_peak_bytes", "largest_child_peak_bytes", "children_peak_sum_bytes")
    assert memory == {
        "one_core": {"python": dict(zip(keys, ([102, 42, 162], [103, 43, 163], [104, 44, 164], [105, 45, 165]))),
                     "blood": dict(zip(keys, ([22, 12, 82], [23, 13, 83], [24, 14, 84], [25, 15, 85])))},
        "parallel": {"python": dict(zip(keys, ([32], [33], [34], [35]))),
                     "blood": dict(zip(keys, ([7], [8], [9], [10])))},
        "one_process": {"python": dict(zip(keys, ([302], [303], [304], [305]))),
                        "blood": dict(zip(keys, ([12], [13], [14], [15])))}}


def test_a_label_is_set_against_the_first_by_the_samples_of_one_group():
    # Not reached end to end: a real run's times are not known beforehand. The
    # processes run in test_each_label_s_samples_are_its_binary_s_at_every_position.
    # The first label's sample, then the other's; each ratio worked by hand, no
    # two alike in a pair, no median its mean.
    def side(*figures):
        keys = ("loop_s", "wall_s", "cpu_s", "driver_peak_before_bytes", "driver_peak_bytes",
                "largest_child_peak_bytes", "children_peak_sum_bytes")
        *own, cpu_s = figures
        return {**dict(zip(keys, own, strict=True)), "binaries": [{"cpu_s": cpu_s}]}
    one_core = [(side(6, 10, 12, 14, 18, 22, 26, 30), side(4, 4, 4, 4, 4, 4, 4, 4)),
                (side(1, 3, 5, 7, 9, 11, 13, 15), side(8, 8, 8, 8, 8, 8, 8, 8)),
                (side(12, 16, 20, 24, 28, 32, 36, 40), side(2, 2, 2, 2, 2, 2, 2, 2))]
    parallel = [(side(9, 17, 19, 21, 23, 25, 27, 9), side(2, 2, 2, 2, 2, 2, 2, 2))]
    found = compare.against_first(one_core, parallel)
    assert {name: {key: each["samples"] for key, each in figure.items()} for name, figure in found.items()} == {
        "loop_one_core": {"wall_s": [1.5, 0.125, 6]},
        "engine_one_core": {"cpu_s": [7.5, 1.875, 20]},
        "end_to_end_one_core": {"wall_s": [2.5, 0.375, 8], "cpu_s": [3.0, 0.625, 10]},
        "peak_memory_one_core": {"driver_peak_before_bytes": [3.5, 0.875, 12], "driver_peak_bytes": [4.5, 1.125, 14],
                                 "largest_child_peak_bytes": [5.5, 1.375, 16],
                                 "children_peak_sum_bytes": [6.5, 1.625, 18]},
        "parallel": {"wall_s": [8.5], "cpu_s": [9.5]},
        "peak_memory_parallel": {"driver_peak_before_bytes": [10.5], "driver_peak_bytes": [11.5],
                                 "largest_child_peak_bytes": [12.5], "children_peak_sum_bytes": [13.5]}}
    assert found["loop_one_core"]["wall_s"] == {"median": 1.5, "min": 0.125, "max": 6, "samples": [1.5, 0.125, 6]}


def test_one_void_sample_leaves_its_group_out_for_every_side():
    # Not reached end to end: a side gives the same records at every sample, and
    # every label the first one's, so in a real run a deck's samples are all void
    # or none (test_a_sample_out_of_bounds_is_void_and_the_run_fails). One core: a
    # warm-up and six groups, of which the second, third and fourth are void by
    # one label, the other or both. Parallel: a warm-up and two, the first void.
    # Every sample: its place in its group, its loop time, and whether it is void.
    def group(python, plain, blank):
        def side(position, loop_s, void=False):
            return {"position": position, "loop_s": loop_s, "loop_cpu_s": 1, "wall_s": loop_s, "cpu_s": 1,
                    **dict.fromkeys(compare.PEAKS, 1), "binaries": [{"wall_s": 1, "cpu_s": 1, "peak_bytes": 1}],
                    "void": ["curve_out_games"] if void else []}
        return {"python": side(*python), "plain": side(*plain), "blank": side(*blank)}
    found = compare.results_of({
        "one_core": [group((1, 1000), (2, 1000), (3, 1000)),
                     group((3, 60), (1, 6), (2, 3)),
                     group((2, 500), (3, 500), (1, 500, True)),
                     group((3, 700), (2, 700, True), (1, 700)),
                     group((2, 900), (1, 900, True), (3, 900, True)),
                     group((1, 80), (3, 4), (2, 16)),
                     group((1, 90), (2, 9), (3, 1))],
        "parallel": [group((1, 1000), (2, 1000), (3, 1000)),
                     group((3, 500), (1, 500), (2, 500, True)),
                     group((2, 70), (3, 7), (1, 14))]}, ["plain", "blank"])
    assert found["positions"] == {
        "one_core": {"python": [2, 0, 1], "plain": [1, 1, 1], "blank": [0, 2, 1]},
        "parallel": {"python": [0, 1, 0], "plain": [0, 0, 1], "blank": [1, 0, 0]}}

    def ratios(figure):
        return figure["loop_one_core"]["wall_s"], figure["parallel"]["wall_s"]
    summary = {label: [{key: each["samples"] for key, each in timing.items()} for timing in ratios(figures)]
               for label, figures in found["figures"].items()}
    assert summary == {
        "plain": [{"python": [60, 80, 90], "blood": [6, 4, 9], "python_over_blood": [10, 20, 10]},
                  {"python": [70], "blood": [7], "python_over_blood": [10]}],
        "blank": [{"python": [60, 80, 90], "blood": [3, 16, 1], "python_over_blood": [20, 5, 90]},
                  {"python": [70], "blood": [14], "python_over_blood": [5]}]}
    assert found["figures"]["blank"]["loop_one_core"]["wall_s"]["python_over_blood"]["median"] == 20    # mean 38.3
    [(label, beside)] = found["against_first"].items()
    assert (label, *ratios(beside)) == ("blank", {"median": 2, "min": 0.25, "max": 9, "samples": [2, 0.25, 9]},
                                        {"median": 0.5, "min": 0.5, "max": 0.5, "samples": [0.5]})


@pytest.mark.parametrize("side, label", [("python_one_core", "python"), ("blood_one_core", "stage1")],
                         ids=["python", "blood"])
def test_a_side_s_peak_leaves_out_its_fingerprint(side, label):
    # A real side, by the call that every sample of a run comes from: the command
    # line's runs at 32 and 320 games are too small to show it. The records of
    # 20,000 games of five colours, as the JSON text that the fingerprint reads,
    # take the process 2 to 7 MiB past the peak that it had when it had played. The
    # kernel tells that whole peak at the process's end; the side's own figure must
    # stand below it by the text. Read after the fingerprint, it stood 0.06 below.
    # The largest gap of three samples: now and then the text fits into memory that
    # the process had freed after decoding, and that sample shows no gap; a peak read
    # after the fingerprint shows none in any.
    found = [compare.sample(side, "broodfire-hatchery", 20_000, label) for _ in range(3)]
    assert max(each["whole_process"]["peak_bytes"] - each["driver_peak_bytes"] for each in found) > MIB
    for each in found:      # so the whole peak is the side's own
        assert each["driver_peak_bytes"] > each["largest_child_peak_bytes"]


def side_alone(monkeypatch, capsys, side: str, label: str) -> dict:
    """What a side's own command line prints, run in this process."""
    monkeypatch.setattr(run, "subprocess", subprocess)      # the side puts its own in place
    monkeypatch.setattr(sys, "argv", ["compare.py", "--side", side, "--decks", "anvil-chorus", "--games", "32",
                                      "--labels", label])
    compare.main()
    return json.loads(capsys.readouterr().out)


@pytest.mark.parametrize("side, processes, threads, peaks", [
    ("blood_one_core", 1, 1, 3), ("blood_parallel", 16, 1, 63), ("blood_one_process", 1, min(16, os.cpu_count()), 3)])
def test_a_side_plays_the_binary_of_its_label_and_adds_the_peaks(side, processes, threads, peaks, monkeypatch,
                                                                 tmp_path, capsys):
    # Not told with the real binaries, whose answers are the same and whose peaks
    # are not known beforehand. The other label's is a shell script that leaves a
    # line, the threads it is told to play on, and plays stage 1. The caller's own
    # setting is not the side's.
    # The kernel's figures are put in its place: a peak of 3 for the first
    # process to end and 4 for each of the others, 3 + 15 * 4 = 63; and a quarter
    # of a second of user time and half a second of system time for each.
    script, played = tmp_path / "mana-engine", tmp_path / "played"
    script.write_text(f"#!/bin/sh\necho $BLOOD_THREADS >> '{played}'\nexec '{run.binary_of(run.STAGE_1)}'\n")
    script.chmod(0o755)
    other = run.STAGES["stage1"]._replace(binary=script, sha1=run.sha1(script.read_bytes()), threaded=True)
    monkeypatch.setitem(run.STAGES, "other", other)
    monkeypatch.setenv("BLOOD_THREADS", "7")
    wait4, peak = os.wait4, itertools.chain([3], itertools.repeat(4))

    def waited(pid, options):
        pid, status, _ = wait4(pid, options)
        return pid, status, SimpleNamespace(ru_utime=0.25, ru_stime=0.5, ru_maxrss=next(peak))
    monkeypatch.setattr(os, "wait4", waited)
    found = side_alone(monkeypatch, capsys, side, "other")
    assert (len(found["binaries"]), played.read_text()) == (processes, f"{threads}\n" * processes)
    assert ("loop_s" in found) == (side == "blood_one_core")
    assert found["children_peak_sum_bytes"] == peaks
    assert {each["cpu_s"] for each in found["binaries"]} == {0.75}


def made_up_request(chunks: list[dict]) -> dict:
    """All that a side sends for zada-hedron-grinder's made-up deck, written here and off the repository's card data,
    without the adapter."""
    metadata = json.loads((run.EXPERIMENT.parents[1] / "data" / "card-metadata.json").read_text())
    spells, land = mana_stand_in.SPELLS, {"makes": "W", "rank": 0, "castable": False}
    return {
        "mode": "chunk",
        "deck": {
            "deck_id": "zada-hedron-grinder", "colours": "W", "commander_cost": "{3}{W}",
            "rules": {"most_lands": 5, "searches_a_turn": 1, "searches_are_spells": False},
            "lands": [{**land, "name": "Plains", "entry": {"kind": "untapped"}, "types": "Basic Plains"},
                      {**land, "name": "Mountain", "entry": {"kind": "tapped"}, "types": ""}],
            "rocks": [], "searches": [], "creatures": [], "casts_commander": False,
            "payoffs": ["Kíli the Resourceful", "Dáin, Lord of the Iron Hills", "Tataru Taru"],
            "figures": [{"name": "engine_ready_by_turn", "least": 1}]},
        "cards": [{"name": name, **{key: metadata[name][key] for key in (
            "type_line", "mana_cost", "cmc", "oracle_text", "colors")}, "layout": None, "back_face": None}
                  for name in ("Plains", "Mountain", *spells)],
        # 57 spells, of which the first two are there twice.
        "decklist": ["Plains"] * 30 + ["Mountain"] * 10 + [*spells, *spells[:2]],
        "chunks": chunks}


def test_a_side_sends_the_declaration_the_deck_and_the_chunks(monkeypatch, tmp_path, capsys):
    """What reaches the binary, which plays by it alone (the tests below)."""
    path = program(tmp_path / "keeps", f"#!/bin/sh\ntee '{tmp_path}/sent' | '{run.binary_of(run.STAGE_1)}'\n")
    monkeypatch.setitem(run.STAGES, "other", run.STAGES["stage1"]._replace(
        binary=path, sha1=run.sha1(path.read_bytes())))
    monkeypatch.setattr(run, "subprocess", subprocess)
    monkeypatch.setattr(sys, "argv", ["compare.py", "--side", "blood_one_core", "--decks", "zada-hedron-grinder",
                                      "--games", "33", "--labels", "other"])
    compare.main()
    capsys.readouterr()
    expected = made_up_request([{"games": 3 if chunk == 0 else 2, "deals": {"kind": "seeded", "seed": 20261228 + chunk}}
                                for chunk in range(16)])
    assert (len(expected["decklist"]), len(expected["cards"])) == (99, 59)
    assert json.loads((tmp_path / "sent").read_text()) == expected


@pytest.mark.parametrize("deck_id", wire.DECK_IDS)
def test_the_declaration_written_down_is_that_of_the_deck_made_up(deck_id):
    """What the stand-in gives in the place of ``wire.deck_of`` is fixed, and the sides of Python play its ``Deck``."""
    made_up = mana_stand_in.Deck(deck_id).ENGINE.deck
    sent = mana_stand_in.carried(made_up)
    assert (sent.deck_id, sent.colours, sent.commander_cost, sent.payoffs, [land.name for land in sent.lands],
            {figure.name: figure.least for figure in sent.figures}) == (
        deck_id, made_up.colours, made_up.commander_cost, made_up.payoffs, list(made_up.lands),
        {name: figure.least for name, figure in made_up.figures.items()})


def test_a_deck_with_no_declaration_written_down_is_refused():
    with pytest.raises(ValueError, match="^tidal-legion: no declaration written down for the stand-in$"):
        mana_stand_in.carried(SimpleNamespace(deck_id="tidal-legion"))


def one_chunk() -> list[dict]:
    return [{"games": 200, "deals": {"kind": "seeded", "seed": 1}}]


def told(asked: dict) -> subprocess.CompletedProcess:
    """What the stand-in's command line makes of a request."""
    return subprocess.run([sys.executable, mana_stand_in.__file__], input=json.dumps(asked), capture_output=True,
                          text=True)


def with_numbers(read: dict) -> dict:
    """An object of an answer with its turns and counted numbers, decimal texts there, as the engine has them."""
    return {int(key) if key.isdecimal() else key: value for key, value in read.items()}


# The sha256 of the records of those 200 games, from the same file as the values at the top.
@pytest.mark.parametrize("change, records", [
    (lambda deck: None, "173205a0a504f58365de70066a7a0338ad0a82eecdf34ba73a8658ae103913cd"),
    (lambda deck: deck["lands"][1].update(entry={"kind": "untapped"}),
     "de8378a64caa7c776a330bb0f32f1b6c6ea48e5698a36207a27baddb231e484b"),
    (lambda deck: deck.update(commander_cost="{6}{W}"),
     "46da5cea21a0982bdad22e00345916246fafd10705eedde825a7d63ad52d7d9d"),
    (lambda deck: deck["figures"][0].update(least=3),
     "01e1e0d7f8d61bb51395c88544b824c5be6de7fbf1d81f72dbc9039af92fc8f6"),
    (lambda deck: deck.update(payoffs=["Kíli the Resourceful"]),
     "a576f8326b22daf0ea7c005f0dfc12f2c788e36f71f0c49b85f266cae0d1bbee")],
    ids=["as it is", "a land that enters otherwise", "a dearer commander", "another figure", "fewer payoffs"])
def test_the_stand_in_plays_the_declaration_that_it_is_sent(change, records):
    asked = made_up_request(one_chunk())
    change(asked["deck"])
    done = told(asked)
    assert done.returncode == 0, done.stderr
    answer = json.loads(done.stdout, object_hook=with_numbers)
    assert python_baseline.fingerprint(answer["chunks"]) == records


TAKES = "is not played by the stand-in, which takes"
OF_A_LAND = "the stand-in reads the keys ['castable', 'entry', 'makes', 'name', 'rank', 'types'], not "
OF_A_CARD = ("the stand-in reads the keys ['back_face', 'cmc', 'colors', 'layout', 'mana_cost', 'name', 'oracle_text', "
             "'type_line'], not ")


@pytest.mark.parametrize("change, says", [
    (lambda asked: asked["deck"]["rules"].update(most_lands=4),
     f"the deck: rules={{'most_lands': 4, 'searches_a_turn': 1, 'searches_are_spells': False}} {TAKES} "
     "{'most_lands': 5, 'searches_a_turn': 1, 'searches_are_spells': False}"),
    (lambda asked: asked["deck"]["lands"][1].update(rank=1), f"Mountain: rank=1 {TAKES} 0"),
    (lambda asked: asked["deck"]["lands"][0].update(castable=True), f"Plains: castable=True {TAKES} False"),
    (lambda asked: asked.update(mode="per_game"), f"the request: mode='per_game' {TAKES} 'chunk'"),
    (lambda asked: asked["deck"].update(casts_commander=True), f"the deck: casts_commander=True {TAKES} False"),
    (lambda asked: asked["deck"].update(rocks=[{"name": "Sol Ring", "cost": "{1}", "makes": "C C"}]),
     f"the deck: rocks=[{{'name': 'Sol Ring', 'cost': '{{1}}', 'makes': 'C C'}}] {TAKES} []"),
    (lambda asked: asked["deck"].update(deck_id="tidal-legion"), "tidal-legion: no deck made up for the stand-in"),
    (lambda asked: asked["deck"]["lands"][1].update(entry={"kind": "needs_other_lands"}),
     "Mountain: entry='needs_other_lands' is not played by the stand-in"),
    (lambda asked: asked["deck"]["lands"][1]["entry"].update(count=2),
     "Mountain's entry: the stand-in reads the keys ['kind'], not ['count', 'kind']"),
    (lambda asked: asked["chunks"][0].update(deals={"kind": "given", "orders": []}),
     "the deals of chunk 0: the stand-in reads the keys ['kind', 'seed'], not ['kind', 'orders']"),
    (lambda asked: asked["chunks"][0]["deals"].update(kind="another"),
     f"the deals of chunk 0: kind='another' {TAKES} 'seeded'"),
    (lambda asked: asked["cards"][0].update(usd=0.1),
     f"Plains: {OF_A_CARD}['back_face', 'cmc', 'colors', 'layout', 'mana_cost', 'name', 'oracle_text', 'type_line', "
     "'usd']"),
    (lambda asked: asked["deck"]["lands"][1].pop("name"),
     f"land 1: {OF_A_LAND}['castable', 'entry', 'makes', 'rank', 'types']"),
    (lambda asked: asked["deck"]["figures"][0].pop("name"),
     "figure 0: the stand-in reads the keys ['least', 'name'], not ['least']"),
    (lambda asked: asked["cards"][1].pop("name"),
     f"card 1: {OF_A_CARD}['back_face', 'cmc', 'colors', 'layout', 'mana_cost', 'oracle_text', 'type_line']"),
    (lambda asked: asked["cards"][2].update(back_face={"type_line": "Land", "oracle_text": "{T}: Add {W}."}),
     "Kíli the Resourceful's back face: the stand-in reads the keys ['type_line'], not ['oracle_text', 'type_line']"),
    (lambda asked: asked["cards"][2].update(back_face={}),
     "Kíli the Resourceful's back face: the stand-in reads the keys ['type_line'], not []"),
    (lambda asked: asked["deck"]["lands"].append({**asked["deck"]["lands"][0], "makes": "C"}),
     "Plains: there twice among the lands"),
    (lambda asked: asked["cards"].append({**asked["cards"][1], "type_line": "Sorcery"}),
     "Mountain: there twice among the cards")],
    ids=["most_lands", "rank", "castable", "mode", "casts_commander", "rocks", "deck_id", "entry", "a key of an entry",
         "deals", "the kind of deals", "a key of a card", "a land without its name", "a figure without its name",
         "a nameless card", "a back face with a key more", "a back face with a key less", "the same land twice",
         "the same card twice"])
def test_the_stand_in_refuses_what_it_does_not_play(change, says):
    asked = made_up_request(one_chunk())
    change(asked)
    done = told(asked)
    assert (done.returncode, done.stdout, done.stderr) == (2, "", f"{says}\n")


def test_a_side_of_several_threads_takes_no_binary_of_one(monkeypatch, tmp_path, capsys):
    with pytest.raises(ValueError, match=f"stage1 plays on one thread, not on {min(16, os.cpu_count())}"):
        side_alone(monkeypatch, capsys, "blood_one_process", run.STAGE_1)


def test_the_label_reaches_the_side_s_process(monkeypatch, tmp_path, capfd):
    # Not told with the real binaries, whose answers are the same. A label that
    # this process alone lists: the real side, in a process of its
    # own, does not know it and says so. Without the label it would play stage 1.
    monkeypatch.setitem(run.STAGES, "other", run.STAGES["stage1"])
    report, code = compared(monkeypatch, tmp_path, "--decks", "anvil-chorus", "--games", "32", "--labels", "other")
    assert (report, code) == ({}, "anvil-chorus: blood_one_core (other) stopped with exit code 2")
    assert "argument --labels: invalid choice: 'other'" in capfd.readouterr().err


def test_a_sample_out_of_bounds_is_void_and_the_run_fails(monkeypatch, tmp_path):
    # The real sides and binaries, and their outcomes. Not reached otherwise: the
    # port's samples hold. No difference at all allowed: every sample of both labels misses.
    monkeypatch.setattr(compare, "STANDARD_ERRORS", 0)
    report, code = compared(monkeypatch, tmp_path, "--decks", "zada-hedron-grinder", "--games", "32", "--labels", *BOTH)
    assert code == "void samples, whose timing does not count: {'zada-hedron-grinder': 28}"
    [deck] = report["decks"]
    assert deck["figures"] == {label: {"peak_memory": {}} for label in BOTH}
    assert deck["against_first"] == {BOTH[1]: {}}
    assert deck["positions"] == {layout: {side: [0, 0, 0] for side in ("python", *BOTH)}
                                 for layout in ("one_core", "parallel")}
    # Three sides' order, written by hand: the warm-up, then twice as many groups.
    names = {"P": "python", "A": BOTH[0], "B": BOTH[1]}
    assert [each["label"] for each in deck["samples"]] == [
        names[side] for side in ("PAB" "ABP" "BPA" "BAP" "PBA" "APB" "PAB") * 2]
    # Every sample of a label, of 7 groups in each of two layouts.
    assert [bool(each.get("void")) for each in deck["samples"]] == [each["label"] != "python" for each in
                                                                    deck["samples"]]


def test_the_bounds_are_four_standard_errors():
    # Not reached end to end: real samples of one binary do not differ by four
    # standard errors on demand, and a miss shows no limit. The real sides run in
    # test_the_command_line_reports_every_figure_of_every_deck and in the void
    # samples' test. Means: se = sqrt(1/100 + 1/100) = 0.141421, the limit 0.565685.
    # Counts: 40 and 60 of 100, p = 0.5, se = sqrt(0.25 * 0.02) = 0.0707107,
    # the limit 0.282843; 35 and 64, p = 0.495, the limit 0.282828.
    def checked(python, blood):
        return compare.sanity({"figure": {"n": 100, **python}}, {"figure": {"n": 100, **blood}})["figure"]
    near = checked({"mean": 4.0, "variance": 1.0}, {"mean": 4.56, "variance": 1.0})
    assert (near["limit"], near["held"]) == (pytest.approx(0.565685, abs=1e-6), True)
    assert not checked({"mean": 4.57, "variance": 1.0}, {"mean": 4.0, "variance": 1.0})["held"]
    near = checked({"count": 40}, {"count": 60})
    assert (near["limit"], near["held"]) == (pytest.approx(0.282843, abs=1e-6), True)
    far = checked({"count": 64}, {"count": 35})
    assert (far["limit"], far["held"]) == (pytest.approx(0.282828, abs=1e-6), False)


def test_another_record_than_the_baseline_s_stops_the_run(monkeypatch, tmp_path):
    # Not reached end to end otherwise: Python's record is the baseline's.
    baseline = tmp_path / "baseline.json"
    baseline.write_text(json.dumps({"games": 32, "decks": [{"deck": "anvil-chorus", "fingerprint": "0" * 64}]}))
    monkeypatch.setattr(compare, "BASELINE", baseline)
    _, code = compared(monkeypatch, tmp_path, "--decks", "anvil-chorus", "--games", "32")
    assert code.startswith("anvil-chorus: python_one_core (python) gave another record: ")
    assert code.endswith("not " + "0" * 64)


@pytest.mark.parametrize("games", ["0", "1", "31"])
def test_too_few_games_are_refused(games):
    done = subprocess.run([sys.executable, compare.__file__, "--games", games], capture_output=True, text=True)
    assert (done.returncode, done.stdout) == (2, "")
    assert "argument --games: must be 32 or more: 2 games for each of the 16 chunks" in done.stderr


@pytest.mark.parametrize("options, told", [
    pytest.param(["--labels", *BOTH, "stage1"], "argument --labels: a label is there twice", id="twice"),
    # A repeated option adds to the list: the check sees all of it.
    pytest.param(["--labels", *BOTH, "--labels", "stage1"], "argument --labels: a label is there twice",
                 id="twice-in-two-options"),
    pytest.param(["--labels", BOTH[0], "--labels", BOTH[1], "--pairs", "4"], SIX, id="two-options-add-up"),
    pytest.param(["--side", "blood_one_core", "--labels", *BOTH], "argument --side: one label, not more",
                 id="a-side-of-two"),
    # Three sides: 4 is twice two, 3 and 9 are multiples of the sides alone.
    *(pytest.param(["--labels", *BOTH, "--pairs", pairs], SIX, id=f"{pairs}-groups")
      for pairs in ("1", "3", "4", "9")),
    # Three sides, and two in the layout of one process: 6 is no multiple of 4.
    pytest.param(["--labels", BOTH[0], THREADED[0], "--pairs", "6"],
                 SIX.replace("6", "12"), id="in-every-layout")])
def test_labels_and_groups_that_do_not_fit_are_refused(options, told):
    done = subprocess.run([sys.executable, compare.__file__, "--decks", "anvil-chorus", "--games", "32", *options],
                          capture_output=True, text=True)
    assert (done.returncode, done.stdout) == (2, "")
    assert told in done.stderr


def test_a_side_that_stops_stops_the_run(monkeypatch, tmp_path):
    # No Python process starts with this setting: the side's own ends with 1.
    monkeypatch.setenv("PYTHONHASHSEED", "none")
    _, code = compared(monkeypatch, tmp_path, "--decks", "anvil-chorus", "--games", "32")
    assert code == "anvil-chorus: python_one_core (python) stopped with exit code 1"


def listed(monkeypatch, label: str, path, sha1: str = "a9993e364706816aba3e25717850c26c9cd0d89d") -> None:
    """The file stands for the label's binary, in this process alone: the sides
    play the real one. The sha1 is that of "abc" (FIPS 180)."""
    monkeypatch.setitem(run.STAGES, label, run.STAGES[label]._replace(binary=path, sha1=sha1))


@pytest.mark.parametrize("changed, labels", [(BOTH[0], BOTH[:1]), (BOTH[1], BOTH)], ids=["alone", "the-second"])
def test_a_binary_that_changes_during_the_run_writes_no_results(changed, labels, monkeypatch, tmp_path):
    # Not reached with the listed file, which no test may change. Another build ends
    # while the run is on: the file changes when the machine is first asked for its
    # load.
    copy = tmp_path / "mana-engine"
    copy.write_bytes(b"abc")

    def load():
        copy.write_bytes(b"after")
        return 0.0, 0.0, 0.0
    listed(monkeypatch, changed, copy)
    monkeypatch.setattr(compare.os, "getloadavg", load)
    report, code = compared(monkeypatch, tmp_path, "--decks", "anvil-chorus", "--games", "32", "--labels", *labels)
    assert report == {}
    # At 32 games a sample can be void too; the change is what stops the run.
    assert code.startswith("anvil-chorus: the binary changed during the run, and its samples are not written: "
                           f"{changed}: ")


@pytest.mark.parametrize("label", BOTH, ids=["the-first", "the-second"])
def test_nothing_runs_without_the_recorded_binary(label, monkeypatch, tmp_path):
    # Not reached with the listed file, which is there and the one recorded.
    copy, both = tmp_path / "mana-engine", ("--labels", *BOTH, "--decks", "anvil-chorus", "--games", "32")
    listed(monkeypatch, label, copy, sha1="0" * 40)
    assert compared(monkeypatch, tmp_path, *both) == ({}, f"{label}: {copy} is not built (README.md, Build and run)")
    copy.write_bytes(b"abc")        # FIPS 180's worked example
    assert compared(monkeypatch, tmp_path, *both) == ({}, (
        f"{label}: {copy} has the sha1 a9993e364706816aba3e25717850c26c9cd0d89d, not the one recorded, "
        "0000000000000000000000000000000000000000"))


@pytest.mark.parametrize("script", [compare, compare_stages, compare_layouts, goldfish_answers, goldfish_pairs,
                                    shuffle_share, python_baseline])
def test_a_results_file_is_never_overwritten(script, tmp_path):
    out = tmp_path / "run1.json"
    out.write_text("an earlier run")
    done = started(script, out)
    assert (done.returncode, done.stdout, out.read_text()) == (2, "", "an earlier run")
    assert f"argument --json: {out} is there already" in done.stderr


SHORTEST = {compare: ["--decks", "anvil-chorus"],
            compare_stages: ["--before", "stage1", "--now", "stage1", "--decks", "anvil-chorus", "--pairs", "1"],
            compare_layouts: ["--before", "stage1", "--now", THREADED[0], "--decks", "anvil-chorus", "--pairs", "1"],
            goldfish_answers: ["--label", "plain", "--decks", "anvil-chorus", "--pairs", "1"],
            goldfish_pairs: ["--before", "plain", "--now", "plain", "--decks", "anvil-chorus", "--pairs", "1"],
            shuffle_share: ["--decks", "anvil-chorus", "--reps", "1"],
            python_baseline: ["--deck", "anvil-chorus", "--reps", "1"]}


def options(script, out) -> list[str]:
    return ["--games", "32", *SHORTEST[script], "--json", str(out)]


def started(script, out) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, script.__file__, *options(script, out)], capture_output=True, text=True)


@pytest.mark.parametrize("script", SHORTEST)
def test_a_second_run_on_the_same_file_is_refused_while_the_first_is_on(script, monkeypatch, tmp_path):
    # Each script asks the machine for its load before its first sample: the
    # second run starts then.
    out, second = tmp_path / "run1.json", []

    def load():
        if not second:
            second.append(started(script, out))
        return 0.0, 0.0, 0.0
    monkeypatch.setattr(os, "getloadavg", load)
    monkeypatch.setattr(sys, "argv", [script.__name__, *options(script, out)])
    # At 32 games a sample of compare.py can be void, which its exit code tells.
    with contextlib.suppress(SystemExit):
        script.main()
    [refused] = second
    assert (refused.returncode, refused.stdout) == (2, "")
    assert f"argument --json: {out} is there already" in refused.stderr
    [deck] = json.loads(out.read_text())["decks"]       # the first run's, whole
    assert deck["deck"] == "anvil-chorus"


@pytest.mark.parametrize("script", SHORTEST)
def test_a_run_that_stops_before_its_first_results_leaves_no_file(script, monkeypatch, tmp_path):
    def load():
        raise OSError("the load average is not to be had")
    monkeypatch.setattr(os, "getloadavg", load)
    monkeypatch.setattr(sys, "argv", [script.__name__, *options(script, tmp_path / "run1.json")])
    with pytest.raises(OSError, match="not to be had"):
        script.main()
    assert list(tmp_path.iterdir()) == []


def test_a_run_that_stops_later_keeps_the_decks_it_has_written(monkeypatch, tmp_path):
    # One deck asks for the load 40 times: before and after each of two sides in
    # five groups in two layouts.
    asked = itertools.count(1)

    def load():
        if next(asked) > 40:
            raise OSError("the load average is not to be had")
        return 0.0, 0.0, 0.0
    monkeypatch.setattr(os, "getloadavg", load)
    with pytest.raises(OSError, match="not to be had"):
        compared(monkeypatch, tmp_path, "--decks", "anvil-chorus", "zada-hedron-grinder", "--games", "32")
    report = json.loads((tmp_path / "new" / "compare.json").read_text())
    [deck] = report["decks"]
    assert (deck["deck"], list(deck["figures"]), deck["against_first"]) == ("anvil-chorus", ["stage1"], {})


@contextlib.contextmanager
def disk_full_from(monkeypatch, asked: int, room):
    """From the ``asked``-th time the script asks for the load, no file of this
    process grows past ``room()`` bytes: the operating system stops a longer
    write partway, as a full disk does."""
    calls, before = itertools.count(1), resource.getrlimit(resource.RLIMIT_FSIZE)

    def load():
        if next(calls) == asked:
            resource.setrlimit(resource.RLIMIT_FSIZE, (room(), before[1]))
        return 0.0, 0.0, 0.0
    monkeypatch.setattr(os, "getloadavg", load)
    try:
        yield
    finally:
        resource.setrlimit(resource.RLIMIT_FSIZE, before)


def test_a_write_that_fails_partway_keeps_the_report_before_it(monkeypatch, tmp_path, capsys):
    # The 80th time is after the last sample of the second deck, whose report is
    # longer than the first deck's. capsys: what is printed goes to no file.
    out, first = tmp_path / "new" / "compare.json", []

    def room():
        first.append(out.read_text())
        return len(first[0]) + 100
    with disk_full_from(monkeypatch, 80, room), pytest.raises(OSError) as failed:
        compared(monkeypatch, tmp_path, "--decks", "anvil-chorus", "zada-hedron-grinder", "--games", "32")
    assert failed.value.errno == errno.EFBIG
    assert out.read_text() == first[0]
    assert [each["deck"] for each in json.loads(first[0])["decks"]] == ["anvil-chorus"]
    assert list(out.parent.iterdir()) == [out]


@pytest.mark.parametrize("script, last", [(compare, 40), (compare_stages, 16), (compare_layouts, 16),
                                          (goldfish_answers, 16), (goldfish_pairs, 16), (shuffle_share, 1),
                                          (python_baseline, 2)])
def test_a_first_write_that_fails_partway_leaves_no_file(script, last, monkeypatch, tmp_path, capsys):
    # ``last``: the last time each script asks for the load, with one deck.
    monkeypatch.setattr(sys, "argv", [script.__name__, *options(script, tmp_path / "run1.json")])
    with disk_full_from(monkeypatch, last, lambda: 100), pytest.raises(OSError) as failed:
        script.main()
    assert failed.value.errno == errno.EFBIG
    assert list(tmp_path.iterdir()) == []


def test_a_report_the_disk_does_not_confirm_is_not_put_in_place(monkeypatch, tmp_path):
    def fsync(descriptor):
        raise OSError(errno.EIO, "the disk did not take it")
    monkeypatch.setattr(os, "fsync", fsync)
    monkeypatch.setattr(sys, "argv", ["python_baseline.py", *options(python_baseline, tmp_path / "run1.json")])
    with pytest.raises(OSError, match="did not take it"):
        python_baseline.main()
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("link", [False, True])
def test_what_stands_beside_the_report_is_left_as_it_was(link, monkeypatch, tmp_path):
    # At a name that can be told ahead: a file, or a link to another file.
    out, beside = tmp_path / "run1.json", tmp_path / f"run1.json.{os.getpid()}.part"
    kept = tmp_path / "notes.txt" if link else beside
    kept.write_text("not the run's")
    if link:
        beside.symlink_to(kept)

    def others() -> dict:
        return {each.name: (each.is_symlink(), each.read_text()) for each in tmp_path.iterdir() if each != out}
    before = others()
    monkeypatch.setattr(sys, "argv", ["python_baseline.py", *options(python_baseline, out)])
    python_baseline.main()
    assert others() == before
    assert [each["deck"] for each in json.loads(out.read_text())["decks"]] == ["anvil-chorus"]
    assert out.stat().st_mode == kept.stat().st_mode        # as any new file's


@pytest.mark.parametrize("games, told", [("0", "must be 32 or more"), ("31", "must be 32 or more")])
def test_too_few_games_of_the_goldfish_are_refused(games, told, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["goldfish_pairs.py", *SHORTEST[goldfish_pairs], "--games", games])
    with pytest.raises(SystemExit):
        goldfish_pairs.main()
    assert told in capsys.readouterr().err


def test_no_goldfish_runs_without_the_recorded_binary(monkeypatch, tmp_path):
    path, stage, out = tmp_path / "goldfish", goldfish_run.STAGES["plain"], tmp_path / "run1.json"
    monkeypatch.setitem(goldfish_run.STAGES, "plain", stage._replace(binary=path, sha1="0" * 40))
    monkeypatch.setattr(sys, "argv", ["goldfish_pairs.py", *options(goldfish_pairs, out)])
    with pytest.raises(SystemExit) as stopped:
        goldfish_pairs.main()
    assert stopped.value.code == f"plain: {path} is not built (README.md, Build and run)"
    path.write_bytes(b"abc")        # FIPS 180's worked example
    with pytest.raises(SystemExit) as stopped:
        goldfish_pairs.main()
    assert stopped.value.code == (
        f"plain: {path} has the sha1 a9993e364706816aba3e25717850c26c9cd0d89d, not the one recorded, "
        "0000000000000000000000000000000000000000")
    assert not out.exists()


# --- The shuffles ---


def test_the_shuffles_are_as_many_as_the_games_deals(tmp_path):
    out = tmp_path / "new" / "shuffles.json"
    done = subprocess.run([sys.executable, shuffle_share.__file__, "--decks", "anvil-chorus", "--games", "160",
                           "--reps", "2", "--json", str(out)], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    report = json.loads(out.read_text())
    assert (report["games"], report["reps"]) == (160, 2)
    [deck] = report["decks"]
    assert (deck["deck"], deck["cards"], deck["deals"]) == ("anvil-chorus", 99, DEALS_OF_160)  # mulligans among them
    assert [len(deck[key]["samples"]) for key in ("loop_cpu_s", "shuffles_cpu_s", "share")] == [2, 2, 2]
    assert len(deck["loadavg_before"]) == 2
    # A small part of the loop, and not none.
    assert 0.01 < deck["share"]["min"] <= deck["share"]["max"] < 0.5
    assert "anvil-chorus: " in done.stdout


def test_a_share_is_the_shuffles_time_over_the_loop_s(monkeypatch, tmp_path):
    # Not reached end to end otherwise: a run's times are not known beforehand.
    # A CPU clock that gains a second at each reading: 1 s for each of the 16
    # chunks, 1 s for all the shuffles.
    out, ticks = tmp_path / "shuffles.json", itertools.count()
    monkeypatch.setattr(time, "process_time", lambda: next(ticks))
    monkeypatch.setattr(sys, "argv", ["shuffle_share.py", "--decks", "anvil-chorus", "--games", "32", "--reps", "1",
                                      "--json", str(out)])
    shuffle_share.main()
    [deck] = json.loads(out.read_text())["decks"]
    assert [deck[key]["samples"] for key in ("loop_cpu_s", "shuffles_cpu_s", "share")] == [[16.0], [1], [0.0625]]


# --- The Python baseline ---


def baseline(monkeypatch, tmp_path, *options: str) -> dict:
    out = tmp_path / "new" / "baseline.json"
    monkeypatch.setattr(sys, "argv", ["python_baseline.py", "--deck", "anvil-chorus", "--reps", "2", "--json", str(out),
                                      *options])
    python_baseline.main()
    return json.loads(out.read_text())


def test_the_baseline_times_a_deck_and_keeps_its_samples(monkeypatch, tmp_path, capsys):
    report = baseline(monkeypatch, tmp_path, "--games", "32")
    assert (report["games"], report["reps"], report["chunks"]) == (32, 2, 16)
    [deck] = report["decks"]
    assert [len(deck[key]["samples"]) for key in ("single_wall_s", "single_cpu_s", "parallel_wall_s")] == [2, 2, 2]
    assert deck["fingerprint"] == PYTHONS and f"fingerprint: {PYTHONS}" in capsys.readouterr().out


def test_a_run_without_a_results_file_prints_alone(monkeypatch, tmp_path, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["python_baseline.py", "--deck", "anvil-chorus", "--reps", "1", "--games", "32"])
    python_baseline.main()
    out = capsys.readouterr().out
    assert "fingerprint: " in out and "Written" not in out
    assert list(tmp_path.iterdir()) == []


def test_the_baseline_stops_on_another_record(monkeypatch, tmp_path):
    # Not reached end to end: a seed makes Python's runs all alike. With no
    # chunk seeded, one stream of games goes on from run to run.
    random.seed(1)
    monkeypatch.setattr(random, "seed", lambda seed: None)
    with pytest.raises(SystemExit, match="^anvil-chorus: single run [0-9]+ gave another record: [0-9a-f]{64}, "
                                         "not [0-9a-f]{64}$"):
        baseline(monkeypatch, tmp_path, "--games", "32")


def test_the_baseline_takes_no_run_of_no_games(monkeypatch, tmp_path, capsys):
    with pytest.raises(SystemExit):
        baseline(monkeypatch, tmp_path, "--games", "0")
    assert "must be 1 or more" in capsys.readouterr().err
