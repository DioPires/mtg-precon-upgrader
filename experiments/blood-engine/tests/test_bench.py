"""The benchmark of Blood against Python (bench/compare.py; Blood against Blood:
tests/test_compare_stages.py), the shuffles' share of it
(bench/shuffle_share.py) and the baseline it reads (bench/python_baseline.py),
through their command lines but where a test says otherwise.

    uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_bench.py

They need the binary, but for the Python baseline's.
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
from types import SimpleNamespace

import pytest

import compare
import compare_stages
import python_baseline
import run
import shuffle_share
import wire

GAMES = 3200
SECONDS = {"loop_one_core": ["wall_s"], "engine_one_core": ["cpu_s"], "end_to_end_one_core": ["wall_s", "cpu_s"],
           "parallel": ["wall_s", "cpu_s"]}
MIB = 2 ** 20


def compared(monkeypatch, tmp_path, *options: str) -> tuple[dict, object]:
    """compare.py's main in this process, one timed pair: its file and what it
    left with. The sides still run in processes of their own."""
    out = tmp_path / "new" / "compare.json"
    monkeypatch.setattr(sys, "argv", ["compare.py", "--pairs", "1", "--json", str(out), *options])
    code = None
    try:
        compare.main()
    except SystemExit as left:
        code = left.code
    return json.loads(out.read_text()) if out.exists() else {}, code


def test_the_command_line_reports_every_figure_of_every_deck(tmp_path):
    out = tmp_path / "compare.json"
    done = subprocess.run([sys.executable, compare.__file__, "--games", str(GAMES), "--pairs", "1", "--json", str(out)],
                          capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    report = json.loads(out.read_text())
    assert (report["games"], report["pairs"], report["cpu_count"] > 0) == (GAMES, 1, True)
    assert report["binaries"] == {"stage1": {"commit": "f7ee7534", "flags": [],
                                             "sha1": "0914dc2b4ec2a3483313b11c9c8d7ba7c621e138"}}
    assert report["blood"].startswith("blood 0.0.26")
    assert [each["deck"] for each in report["decks"]] == list(wire.DECK_IDS)
    for deck in report["decks"]:
        assert deck["deck"] in done.stdout
        assert deck["void_samples"] == 0
        figures = deck["figures"]
        assert {name: list(figures[name]) for name in SECONDS} == SECONDS
        for name, keys in SECONDS.items():
            for key in keys:
                timing = figures[name][key]
                # 3,200 games: between a thousandth of a second and a minute.
                assert all(0.001 < timing[side]["median"] < 60 for side in ("python", "blood")), (name, key)

        # Two pairs of each layout, the first a warm-up; Python before Blood.
        assert [(each["side"], each["pair"], each["warm_up"]) for each in deck["samples"]] == [
            (f"{language}_{layout}", pair, pair == 0) for layout in ("one_core", "parallel") for pair in (0, 1)
            for language in ("python", "blood")]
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
        python, blood = (each for each in deck["samples"][2:4])
        assert python["loop_s"] <= python["wall_s"] and python["loop_cpu_s"] <= python["cpu_s"]
        assert blood["loop_s"] <= blood["binaries"][0]["wall_s"] <= blood["wall_s"]
        assert blood["binaries"][0]["cpu_s"] <= blood["cpu_s"]


def test_the_figures_come_from_the_samples_they_name():
    # Not reached end to end: a real run's times are not known beforehand. The
    # real sides run in test_the_command_line_reports_every_figure_of_every_deck.
    # Two pairs on one core and one in parallel, each number made up and there once
    # in its pair, the ratios worked by hand.
    def side(base, *binaries, **loops):
        return {**loops, "wall_s": base + 1, "cpu_s": base + 2, "driver_peak_before_bytes": base + 3,
                "driver_peak_bytes": base + 4, "largest_child_peak_bytes": base + 5,
                "children_peak_sum_bytes": base + 6,
                "binaries": [dict(zip(("wall_s", "cpu_s", "peak_bytes"), each)) for each in binaries]}
    one_core = [(side(99, loop_s=10, loop_cpu_s=9), side(19, (5, 3, 600), loop_s=4)),
                (side(39, loop_s=24, loop_cpu_s=28), side(9, (6, 7, 800), loop_s=3))]
    parallel = [(side(29), side(4, (1, 1, 1), (1, 1, 1)))]
    found = compare.figures_of(one_core, parallel)

    def samples(name, key):
        return [found[name][key][each]["samples"] for each in ("python", "blood", "python_over_blood")]
    assert samples("loop_one_core", "wall_s") == [[10, 24], [4, 3], [2.5, 8.0]]
    assert samples("engine_one_core", "cpu_s") == [[9, 28], [3, 7], [3.0, 4.0]]
    assert samples("end_to_end_one_core", "wall_s") == [[100, 40], [20, 10], [5.0, 4.0]]
    assert samples("end_to_end_one_core", "cpu_s") == [
        [101, 41], [21, 11], [pytest.approx(4.809524), pytest.approx(3.727273)]]
    assert samples("parallel", "wall_s") == [[30], [5], [6.0]]
    assert samples("parallel", "cpu_s") == [[31], [6], [pytest.approx(5.166667)]]
    assert found["loop_one_core"]["wall_s"]["python_over_blood"] == {
        "median": 5.25, "min": 2.5, "max": 8.0, "samples": [2.5, 8.0]}
    assert {key: each["samples"] for key, each in found["blood_process_one_core"].items()} == {
        "wall_s": [5, 6], "cpu_s": [3, 7], "peak_bytes": [600, 800]}
    memory = {layout: {language: {key: each["samples"] for key, each in peaks.items()}
                       for language, peaks in sides.items()} for layout, sides in found["peak_memory"].items()}
    keys = ("driver_peak_before_bytes", "driver_peak_bytes", "largest_child_peak_bytes", "children_peak_sum_bytes")
    assert memory == {
        "one_core": {"python": dict(zip(keys, ([102, 42], [103, 43], [104, 44], [105, 45]))),
                     "blood": dict(zip(keys, ([22, 12], [23, 13], [24, 14], [25, 15])))},
        "parallel": {"python": dict(zip(keys, ([32], [33], [34], [35]))),
                     "blood": dict(zip(keys, ([7], [8], [9], [10])))}}


def side_alone(monkeypatch, capsys, side: str, label: str) -> dict:
    """What a side's own command line prints, run in this process."""
    monkeypatch.setattr(run, "subprocess", subprocess)      # the side puts its own in place
    monkeypatch.setattr(sys, "argv", ["compare.py", "--side", side, "--decks", "anvil-chorus", "--games", "32",
                                      "--label", label])
    compare.main()
    return json.loads(capsys.readouterr().out)


@pytest.mark.parametrize("side, processes, peaks", [("blood_one_core", 1, 3), ("blood_parallel", 16, 63)])
def test_a_side_plays_the_binary_of_its_label_and_adds_the_peaks(side, processes, peaks, monkeypatch, tmp_path, capsys):
    # The other label's is a shell script that leaves a line and plays stage 1.
    # The kernel's figures are put in its place: a peak of 3 for the first
    # process to end and 4 for each of the others, 3 + 15 * 4 = 63; and a quarter
    # of a second of user time and half a second of system time for each.
    script, played = tmp_path / "mana-engine", tmp_path / "played"
    script.write_text(f"#!/bin/sh\necho >> '{played}'\nexec '{run.binary_of(run.STAGE_1)}'\n")
    script.chmod(0o755)
    other = run.STAGES["stage1"]._replace(binary=script, sha1=run.sha1(script.read_bytes()))
    monkeypatch.setitem(run.STAGES, "other", other)
    wait4, peak = os.wait4, itertools.chain([3], itertools.repeat(4))

    def waited(pid, options):
        pid, status, _ = wait4(pid, options)
        return pid, status, SimpleNamespace(ru_utime=0.25, ru_stime=0.5, ru_maxrss=next(peak))
    monkeypatch.setattr(os, "wait4", waited)
    found = side_alone(monkeypatch, capsys, side, "other")
    assert (len(found["binaries"]), len(played.read_text())) == (processes, processes)
    assert found["children_peak_sum_bytes"] == peaks
    assert {each["cpu_s"] for each in found["binaries"]} == {0.75}


def test_the_label_reaches_the_side_s_process(monkeypatch, tmp_path, capfd):
    # A label that this process alone lists: the real side, in a process of its
    # own, does not know it and says so. Without the label it would play stage 1.
    monkeypatch.setitem(run.STAGES, "other", run.STAGES["stage1"])
    report, code = compared(monkeypatch, tmp_path, "--decks", "anvil-chorus", "--games", "32", "--label", "other")
    assert (report, code) == ({}, "anvil-chorus: python_one_core stopped with exit code 2")
    assert "argument --label: invalid choice: 'other'" in capfd.readouterr().err


def test_a_sample_out_of_bounds_is_void_and_the_run_fails(monkeypatch, tmp_path):
    # The real sides and their outcomes. Not reached otherwise: the port's samples
    # hold. No difference at all allowed: every Blood sample misses.
    monkeypatch.setattr(compare, "STANDARD_ERRORS", 0)
    report, code = compared(monkeypatch, tmp_path, "--decks", "zada-hedron-grinder", "--games", str(GAMES))
    assert code == "void samples, whose timing does not count: {'zada-hedron-grinder': 4}"
    [deck] = report["decks"]
    assert deck["figures"] == {"peak_memory": {}}
    assert [bool(each.get("void")) for each in deck["samples"]] == [False, True] * 4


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
    assert code.startswith("anvil-chorus: python_one_core gave another record: ") and code.endswith("not " + "0" * 64)


@pytest.mark.parametrize("games", ["0", "1", "31"])
def test_too_few_games_are_refused(games):
    done = subprocess.run([sys.executable, compare.__file__, "--games", games], capture_output=True, text=True)
    assert (done.returncode, done.stdout) == (2, "")
    assert "argument --games: must be 32 or more: 2 games for each of the 16 chunks" in done.stderr


def test_a_side_that_stops_stops_the_run(monkeypatch, tmp_path):
    # No Python process starts with this setting: the side's own ends with 1.
    monkeypatch.setenv("PYTHONHASHSEED", "none")
    _, code = compared(monkeypatch, tmp_path, "--decks", "anvil-chorus", "--games", "32")
    assert code == "anvil-chorus: python_one_core stopped with exit code 1"


def listed(monkeypatch, path, sha1: str = "a9993e364706816aba3e25717850c26c9cd0d89d") -> None:
    """The file stands for stage 1's binary, in this process alone: the sides
    play the real one. The sha1 is that of "abc" (FIPS 180)."""
    monkeypatch.setitem(run.STAGES, "stage1", run.STAGES["stage1"]._replace(binary=path, sha1=sha1))


def test_a_binary_that_changes_during_the_run_writes_no_results(monkeypatch, tmp_path):
    # Another build ends while the run is on: the file changes when the machine
    # is first asked for its load.
    copy = tmp_path / "mana-engine"
    copy.write_bytes(b"abc")

    def load():
        copy.write_bytes(b"after")
        return 0.0, 0.0, 0.0
    listed(monkeypatch, copy)
    monkeypatch.setattr(compare.os, "getloadavg", load)
    report, code = compared(monkeypatch, tmp_path, "--decks", "anvil-chorus", "--games", "32")
    assert report == {}
    # At 32 games a sample can be void too; the change is what stops the run.
    assert code.startswith("anvil-chorus: the binary changed during the run, and its samples are not written: ")


def test_nothing_runs_without_the_recorded_binary(monkeypatch, tmp_path):
    copy = tmp_path / "mana-engine"
    listed(monkeypatch, copy, sha1="0" * 40)
    assert compared(monkeypatch, tmp_path) == ({}, f"stage1: {copy} is not built (README.md, Build and run)")
    copy.write_bytes(b"abc")        # FIPS 180's worked example
    assert compared(monkeypatch, tmp_path) == ({}, (
        f"stage1: {copy} has the sha1 a9993e364706816aba3e25717850c26c9cd0d89d, not the one recorded, "
        "0000000000000000000000000000000000000000"))


@pytest.mark.parametrize("script", [compare, compare_stages, shuffle_share, python_baseline])
def test_a_results_file_is_never_overwritten(script, tmp_path):
    out = tmp_path / "run1.json"
    out.write_text("an earlier run")
    done = started(script, out)
    assert (done.returncode, done.stdout, out.read_text()) == (2, "", "an earlier run")
    assert f"argument --json: {out} is there already" in done.stderr


SHORTEST = {compare: ["--decks", "anvil-chorus", "--pairs", "1"],
            compare_stages: ["--before", "stage1", "--now", "stage1", "--decks", "anvil-chorus", "--pairs", "1"],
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
    # One deck asks for the load 16 times: before and after each side of two
    # pairs in two layouts.
    asked = itertools.count(1)

    def load():
        if next(asked) > 16:
            raise OSError("the load average is not to be had")
        return 0.0, 0.0, 0.0
    monkeypatch.setattr(os, "getloadavg", load)
    with pytest.raises(OSError, match="not to be had"):
        compared(monkeypatch, tmp_path, "--decks", "anvil-chorus", "zada-hedron-grinder", "--games", "32")
    report = json.loads((tmp_path / "new" / "compare.json").read_text())
    assert [each["deck"] for each in report["decks"]] == ["anvil-chorus"]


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
    # The 32nd time is after the last sample of the second deck, whose report is
    # longer than the first deck's. capsys: what is printed goes to no file.
    out, first = tmp_path / "new" / "compare.json", []

    def room():
        first.append(out.read_text())
        return len(first[0]) + 100
    with disk_full_from(monkeypatch, 32, room), pytest.raises(OSError) as failed:
        compared(monkeypatch, tmp_path, "--decks", "anvil-chorus", "zada-hedron-grinder", "--games", "32")
    assert failed.value.errno == errno.EFBIG
    assert out.read_text() == first[0]
    assert [each["deck"] for each in json.loads(first[0])["decks"]] == ["anvil-chorus"]
    assert list(out.parent.iterdir()) == [out]


@pytest.mark.parametrize("script, last", [(compare, 16), (compare_stages, 16), (shuffle_share, 1),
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


# --- The shuffles ---


def test_the_shuffles_are_as_many_as_the_games_deals(tmp_path):
    out = tmp_path / "new" / "shuffles.json"
    done = subprocess.run([sys.executable, shuffle_share.__file__, "--decks", "anvil-chorus", "--games", "160",
                           "--reps", "2", "--json", str(out)], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    report = json.loads(out.read_text())
    assert (report["games"], report["reps"]) == (160, 2)
    [deck] = report["decks"]
    # The deals of the same games, counted as Python makes them.
    engine, decklist, metadata = run.load("anvil-chorus")
    with run.recorded_deals() as libraries:
        for seed, games in run.seeded_chunks(160):
            run.exporter._run_seeded_chunk((engine.run_chunk, seed, decklist, metadata, games))
    assert (deck["deck"], deck["cards"], deck["deals"]) == ("anvil-chorus", 99, len(libraries))
    assert len(libraries) > 160         # a mulligan among them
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
    assert f"fingerprint: {deck['fingerprint']}" in capsys.readouterr().out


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
