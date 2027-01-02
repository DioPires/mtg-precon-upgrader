"""The benchmark of one process on several threads against a process a chunk
(bench/compare_layouts.py), through its command line, and so what makes its
memory figures again (bench/recompute_memory.py); and the sampler of the memory
(bench/held_memory.py), over real processes, whose memory ``ps`` tells too. Its
schedule, ratios and verdicts are ``compare_stages.py``'s
(tests/test_compare_stages.py); its results file and the binaries it refuses are
``compare.py``'s (tests/test_bench.py).

    uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_compare_layouts.py
"""

import itertools
import json
import lzma
import os
import subprocess
import sys
import time
from types import SimpleNamespace

import pytest

import compare_layouts
import held_memory
import mana_stand_in
import recompute_memory
import run
import wire
from goldfish_stand_in import timed_once_answered
from test_compare_stages import listed

MIB = 2 ** 20
[NOW, *_] = [label for label, stage in run.STAGES.items() if stage.threaded]
SEVERAL = min(16, os.cpu_count())       # threads: the exporter's cap


@pytest.fixture
def stand_ins(monkeypatch, tmp_path_factory, mana_binary) -> None:
    """Of the decks and of every binary."""
    mana_stand_in.all_stand_in(monkeypatch, tmp_path_factory.mktemp("scripts"), mana_binary, compare_layouts)


@pytest.fixture
def decks(monkeypatch, tmp_path_factory) -> None:
    """Of the decks alone: the binaries are the ones listed, whose memory is read."""
    mana_stand_in.all_stand_in(monkeypatch, tmp_path_factory.mktemp("scripts"), None, compare_layouts)


def compared(monkeypatch, tmp_path, now: str = NOW, before: str = "stage1", curve: int = 0) -> tuple[dict, object]:
    """compare_layouts.py's main in this process, on one deck at 32 games and one
    pair: its file and what it left with."""
    out = tmp_path / "layouts.json"
    monkeypatch.setattr(sys, "argv", ["compare_layouts.py", "--before", before, "--now", now, "--decks", "anvil-chorus",
                                      "--games", "32", "--pairs", "1", "--curve", str(curve), "--json", str(out)])
    code = None
    try:
        compare_layouts.main()
    except SystemExit as left:
        code = left.code
    return json.loads(out.read_text()) if out.exists() else {}, code


def stand_in(monkeypatch, tmp_path, label: str, script: str) -> None:
    """A shell script under a label, $ENGINE in it the binary that plays on
    several threads."""
    listed(monkeypatch, tmp_path / label, label, f"ENGINE='{run.binary_of(NOW)}'\n{script}")
    monkeypatch.setitem(run.STAGES, label, run.STAGES[label]._replace(threaded=True))


@pytest.mark.usefixtures("stand_ins")
def test_the_command_line_reports_every_deck_with_its_control_and_curve(tmp_path):
    out = tmp_path / "new" / "layouts.json"
    done = timed_once_answered([sys.executable, compare_layouts.__file__, "--before", "stage1", "--now", NOW, "--games",
                                "320", "--pairs", "4", "--curve", "2", "--json", str(out)])
    assert done.returncode == 0, done.stderr
    report = json.loads(out.read_text())
    assert (report["before"], report["now"], report["games"], report["pairs"], report["curve_rounds"]) == (
        "stage1", NOW, 320, 4, 2)
    assert report["threads"] == {"before": 1, "now": SEVERAL}
    assert list(report["binaries"]) == ["stage1", NOW] and sum(report["cores"].values()) == report["cpu_count"]
    assert [each["deck"] for each in report["decks"]] == list(wire.DECK_IDS)
    for deck in report["decks"]:
        assert len(deck["samples"]) == 4 * 5 and deck["same_bytes"] is True
        for each in deck["samples"]:
            alone = each["side"] == "now"
            assert (each["label"], each["processes"], each["threads"]) == (
                (NOW, 1, SEVERAL) if alone else ("stage1", 16, 1))
            assert each["encode_s"] + each["wall_s"] + each["decode_s"] == pytest.approx(each["whole_s"])
            assert min(each["encode_s"], each["wall_s"], each["decode_s"], each["cpu_s"]) > 0.0001
            assert MIB < each["largest_peak_bytes"] < 20 * MIB
            assert (each["largest_peak_bytes"] == each["peak_bytes"]) == alone
        assert {measure: figure.get("verdict") for measure, figure in deck["figures"].items()} == {
            "wall_s": "too few pairs", "peak_bytes": None, "alive_bytes": None, "footprint_alive_bytes": None, "cpu_s": None,
            "largest_peak_bytes": None, "encode_s": None, "decode_s": None, "whole_s": None}
        assert [[each["threads"] for each in played] for played in deck["curve_samples"]] == [
            [1, 2, 4, 8, 16], [2, 4, 8, 16, 1], [4, 8, 16, 1, 2]]
        for count, figures in deck["curve"].items():
            assert figures["wall_s"]["samples"] == [
                each["wall_s"] for played in deck["curve_samples"][1:] for each in played
                if each["threads"] == int(count)]
        assert list(deck["curve"]) == ["1", "2", "4", "8", "16"]
        assert f"\n{deck['deck']}: load " in done.stdout and "the answers are the same bytes" in done.stdout
    assert "memory held" not in done.stdout and report["memory"] is False
    assert done.stdout.count("\n  wall_s: before median ") == done.stdout.count("\n  16 threads: wall_s median ") == 3


@pytest.mark.usefixtures("stand_ins")
def test_each_process_is_told_its_threads(monkeypatch, tmp_path):
    # The caller's own setting is nobody's. A warm-up and one pair, each a pair of
    # the change and one of the control; then the curve's two rounds.
    threads = tmp_path / "threads"
    for label in ("a", "b"):
        stand_in(monkeypatch, tmp_path, label, f'echo {label}$BLOOD_THREADS >> "{threads}"; exec "$ENGINE"')
    monkeypatch.setenv("BLOOD_THREADS", "7")
    _, code = compared(monkeypatch, tmp_path, now="b", before="a", curve=1)
    apart, alone = ["a1"] * 16, [f"b{SEVERAL}"]
    assert code is None and threads.read_text().split() == [
        *apart, *alone, *apart, *apart, *alone, *apart, *apart, *apart,
        "b1", "b2", "b4", "b8", "b16", "b2", "b4", "b8", "b16", "b1"]


@pytest.mark.usefixtures("stand_ins")
def test_peaks_and_cpu_time_are_added_up_over_the_processes(monkeypatch, tmp_path):
    # The kernel's figures are put in its place: peaks of 1, 2, 3 and so on in the
    # order in which processes end, a quarter of a second of user time and half a
    # second of system time each. The change's timed pair runs now first: after the
    # warm-up's 16 + 1 + 16 + 16 processes that is number 50, and before's are 51 to 66.
    wait4, peaks = os.wait4, itertools.count(1)

    def waited(pid, options):
        pid, status, _ = wait4(pid, options)
        return pid, status, SimpleNamespace(ru_utime=0.25, ru_stime=0.5, ru_maxrss=next(peaks))
    monkeypatch.setattr(os, "wait4", waited)
    report, code = compared(monkeypatch, tmp_path)
    assert code is None
    figures = report["decks"][0]["figures"]
    assert {key: (figures[key]["before"]["samples"], figures[key]["now"]["samples"]) for key in
            ("peak_bytes", "largest_peak_bytes", "cpu_s")} == {     # alive_bytes: which of them were there together varies
        "peak_bytes": ([936], [50]), "largest_peak_bytes": ([66], [50]), "cpu_s": ([12], [0.75])}


OTHER_SEEDS = 'sed "s/\\"seed\\":2/\\"seed\\":3/g" | "$ENGINE"'


@pytest.mark.usefixtures("stand_ins")
def test_a_binary_of_other_records_is_not_compared(monkeypatch, tmp_path):
    stand_in(monkeypatch, tmp_path, "other", OTHER_SEEDS)
    assert compared(monkeypatch, tmp_path, now="other") == (
        {}, "anvil-chorus: other gives other records than the first sample, stage1's")


@pytest.mark.usefixtures("stand_ins")
def test_a_curve_of_other_answers_is_not_told(monkeypatch, tmp_path):
    stand_in(monkeypatch, tmp_path, "other", f'if [ $BLOOD_THREADS = 2 ]; then {OTHER_SEEDS}; else exec "$ENGINE"; fi')
    with pytest.raises(ValueError, match="anvil-chorus: other gives other answers on another number of threads"):
        compared(monkeypatch, tmp_path, now="other", curve=1)
    assert not (tmp_path / "layouts.json").exists()


@pytest.mark.parametrize("before, now, told", [
    pytest.param(NOW, "stage1", "argument --now: invalid choice: 'stage1'", id="a-binary-of-one-thread"),
    pytest.param(NOW, NOW, "argument --now: another label than --before", id="one-binary-twice"),
])
def test_labels_that_do_not_fit_are_refused(before, now, told):
    done = subprocess.run([sys.executable, compare_layouts.__file__, "--before", before, "--now", now, "--games", "32",
                           "--pairs", "1", "--decks", "anvil-chorus"], capture_output=True, text=True)
    assert (done.returncode, done.stdout) == (2, "") and told in done.stderr


# --- The memory held at once ---


def in_memory(out) -> subprocess.CompletedProcess:
    # Games enough for a sampler to see a process on a busy machine, and few enough for the script to hold less than the
    # 256 MiB that test_compare_stages.py takes for the largest child of these tests.
    return subprocess.run([sys.executable, compare_layouts.__file__, "--before", "stage1", "--now", NOW, "--games", "32000",
                           "--pairs", "4", "--memory", "--decks", "broodfire-hatchery", "--json", str(out)],
                          capture_output=True, text=True)


@pytest.mark.usefixtures("decks")
def test_memory_is_told_between_a_conditional_estimate_and_an_upper_bound_that_the_kept_readings_give_again(tmp_path):
    out, sweeps = tmp_path / "memory.json", tmp_path / "memory_sweeps_broodfire-hatchery.json.xz"
    done = in_memory(out)
    assert done.returncode == 0, done.stderr
    report = json.loads(out.read_text())
    [deck] = report["decks"]
    assert report["memory"] is True and deck["memory_verdict"] == {"resident": "too few pairs", "footprint": "too few pairs"}
    assert "\n  memory held at once, resident: too few pairs\n  memory held at once, footprint: too few pairs\n" in done.stdout
    assert "only if no living process fell by more than 49152 bytes between two readings" in done.stdout
    assert [measure for measure, figure in deck["figures"].items() if "verdict" in figure] == []
    assert {"held_least_bytes", "footprint_least_bytes"} <= deck["figures"].keys()
    for each in deck["samples"]:
        assert each["held_least_bytes"] <= each["alive_bytes"] <= each["peak_bytes"]
        assert each["footprint_least_bytes"] <= each["footprint_alive_bytes"] < each["alive_bytes"]
        if each["side"] == "now":       # one process: its own peaks
            [[_, _, resident, footprint]] = each["by_process"]
            assert each["held_least_bytes"] == each["alive_bytes"] == each["largest_peak_bytes"] == resident
            assert each["footprint_least_bytes"] == each["footprint_alive_bytes"] == footprint
    # The sampler can be off its core during a sample, or see a process end, so what it saw is asked of each side's best.
    for sides, most in ((("now",), 0.5), (("before", "again"), 1.5)):   # of one process; of 16, several of them together
        best = max((each for each in deck["samples"] if each["side"] in sides),
                   key=lambda each: each["sampled"]["resident"] or 0)
        assert best["sampled"]["resident"] > most * best["largest_peak_bytes"]
        assert 0 < best["sampled"]["footprint"] < best["sampled"]["resident"]
        assert best["sweeps"] > 2 and 0 < best["sweeps_ms"][0] <= best["sweeps_ms"][1]

    again = lambda: subprocess.run([sys.executable, recompute_memory.__file__, str(out)], capture_output=True, text=True)
    figure = deck["figures"]["footprint_least_bytes"]
    alive, ended = (sum(each["readings"][place] for each in deck["samples"]) for place in (0, 1))
    told = again()
    assert (told.returncode, told.stderr) == (0, "") and "only if no living process fell by more than 49152 bytes between two readings" in told.stdout
    assert f"broodfire-hatchery: 20 samples, {alive} readings of living processes and {ended} of ended ones" in told.stdout
    assert f"footprint: one process {figure['now']['median'] / MIB:.1f} MiB; the others at least "\
           f"{figure['before']['median'] / MIB:.1f}, at most " in told.stdout
    assert f"    against at least: change {figure['change']['median']:.4f} (" in told.stdout

    # What was kept says something else, or not all of it is there.
    readings = json.loads(lzma.decompress(sweeps.read_bytes()))
    fullest = max(range(20), key=lambda number: deck["samples"][number]["sweeps"])
    for changed, stops in (
            ([[] if number == fullest else each for number, each in enumerate(readings)], f"sample {fullest}: "),
            (readings[1:], "20 samples and the sweeps of 19")):
        sweeps.write_bytes(lzma.compress(json.dumps(changed).encode()))
        assert again().returncode == 1 and stops in again().stderr
    sweeps.write_bytes(lzma.compress(json.dumps(readings).encode()))
    report["decks"][0]["memory_verdict"]["resident"] = "less"
    out.write_text(json.dumps(report))
    assert again().returncode == 1 and "the figures or the verdicts differ" in again().stderr

    # Neither file is written over.
    out.unlink()
    refused = in_memory(out)
    assert refused.returncode == 2 and f"argument --json: {sweeps} is there already" in refused.stderr
    assert not out.exists()


@pytest.mark.parametrize("then", [(), ("--memory",)], ids=["", "with-the-sampler"])
def test_a_deck_named_twice_is_refused_before_anything_runs(tmp_path, then):
    # Its second readings would take the place of its first.
    done = subprocess.run([sys.executable, compare_layouts.__file__, "--before", "stage1", "--now", NOW, "--games", "32",
                           "--pairs", "1", "--decks", "anvil-chorus", "broodfire-hatchery", "anvil-chorus",
                           "--json", str(tmp_path / "twice.json"), *then], capture_output=True, text=True)
    assert (done.returncode, done.stdout) == (2, "") and "argument --decks: a deck is there twice" in done.stderr
    assert list(tmp_path.iterdir()) == []


@pytest.mark.usefixtures("decks")
def test_a_file_of_readings_that_another_makes_during_the_run_is_left_as_it_is(tmp_path):
    out, sweeps = tmp_path / "memory.json", tmp_path / "memory_sweeps_anvil-chorus.json.xz"
    script = subprocess.Popen([sys.executable, compare_layouts.__file__, "--before", "stage1", "--now", NOW, "--games", "3200",
                               "--pairs", "2", "--memory", "--decks", "anvil-chorus", "--json", str(out)],
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    while not out.exists() and script.poll() is None:       # made once the script has looked for the readings' files
        time.sleep(0.001)
    sweeps.write_bytes(b"another run's")
    _, told = script.communicate()
    assert sweeps.read_bytes() == b"another run's"
    assert script.returncode == 1 and "FileExistsError" in told and str(sweeps) in told


def waiting(binary, mib: int) -> subprocess.Popen:
    """A process of the binary that has read so much and waits for the rest."""
    process = subprocess.Popen([binary], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    process.stdin.write(b" " * mib * MIB)
    process.stdin.flush()
    return process


def test_the_sampler_reads_what_ps_reads_of_the_binary_s_processes_alone():
    # Two processes of the binary and one of another binary with as much.
    binary, other = run.binary_of(NOW), run.binary_of("stage1")
    with held_memory.sampled(binary) as sweeps:
        processes = [waiting(each, mib) for each, mib in ((binary, 40), (binary, 20), (other, 40))]
        time.sleep(0.5)
        told = [int(subprocess.run(["ps", "-o", "rss=", "-p", str(process.pid)], capture_output=True, text=True,
                                   check=True).stdout) * 1024 for process in processes]
        time.sleep(0.2)
        for process in processes:
            process.communicate()
    assert min(told) > 20 * MIB
    assert {pid for *_, found in sweeps for pid, *_ in found} == {process.pid for process in processes[:2]}
    assert any(sorted(resident for _, resident, *_ in found) == sorted(told[:2]) for *_, found in sweeps)
    assert all(before <= began <= ended for (_, before, _), (began, ended, _) in zip(sweeps, sweeps[1:]))
    resident, footprint = (held_memory.at_once(sweeps, place) for place in (0, 1))
    assert sum(told[:2]) - 2 * held_memory.FALL <= resident and 60 * MIB < footprint < resident


def test_a_process_that_has_ended_holds_nothing():
    # The system goes on telling the size of one whose parent has not asked for its end:
    # that it does is under test too, and nothing stands in for it.
    binary = run.binary_of(NOW)
    with held_memory.sampled(binary) as sweeps:
        first = waiting(binary, 40)
        time.sleep(0.3)
        first.stdin.close()
        footprint = held_memory.highest_footprint(first.pid)        # waits for the end, and does not ask for it
        second = waiting(binary, 40)
        time.sleep(0.3)
        second.stdin.close()
        for process in (first, second):
            process.wait()
    seen = [{pid for pid, *_ in found} for *_, found in sweeps]
    assert seen[0] == {first.pid} and max(seen, key=len) == {first.pid, second.pid}
    ended = [(resident, held) for *_, found in sweeps for pid, resident, held, over in found if over and pid == first.pid]
    assert len(ended) > 2 and min(resident for resident, _ in ended) > 40 * MIB and {held for _, held in ended} == {0}
    resident = held_memory.at_once(sweeps, 0)
    assert 40 * MIB < resident < 1.5 * ended[0][0]      # with the ended one it would be twice as much
    assert 40 * MIB < held_memory.at_once(sweeps, 1) <= footprint * 1.01


@pytest.mark.usefixtures("decks")
def test_the_highest_footprint_is_that_of_the_whole_run():
    # Asked for as soon as the process has its request: before it plays its games, and so before it holds their records.
    deck = run.load("broodfire-hatchery")
    request = run.wire.encode(run.wire.build_request(*deck, [run.wire.Chunk(games=25_000, deals=run.wire.Seeded(seed=1))], "chunk")).encode()
    process = subprocess.Popen([run.binary_of(NOW)], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, env=run.on_threads(1))
    process.stdin.write(request)
    process.stdin.close()
    footprint = held_memory.highest_footprint(process.pid)
    _, status, usage = os.wait4(process.pid, 0)
    process.returncode = os.waitstatus_to_exitcode(status)
    assert process.returncode == 0 and 0.8 * usage.ru_maxrss < footprint < usage.ru_maxrss


def test_a_highest_footprint_that_the_system_does_not_tell_is_not_told_as_none(monkeypatch):
    # The system tells it of every process that has ended, so it is asked for a kind of answer that it does not know.
    monkeypatch.setattr(held_memory, "RUSAGE_INFO_V4", 99)
    process = subprocess.Popen(["/usr/bin/true"])
    with pytest.raises(OSError, match=f"the system does not tell what process {process.pid} held"):
        held_memory.highest_footprint(process.pid)
    process.wait()


KIB = 1024
FALL = 48 * KIB


@pytest.mark.parametrize("sweeps, resident, footprint", [
    # Cases that real processes do not give when asked.
    pytest.param([], None, None, id="no-sweep"),
    pytest.param([[0, 1, [[7, 5 * MIB, 4 * MIB, 0]]]], None, None, id="one-sweep-says-nothing-of-a-moment"),
    pytest.param([[0, 1, [[7, 5 * MIB, 4 * MIB, 0], [8, 3 * MIB, 2 * MIB, 0]]],
                  [2, 3, [[8, 9 * MIB, 8 * MIB, 0], [7, 9 * MIB, 8 * MIB, 0]]]], 8 * MIB - 2 * FALL, 6 * MIB - 2 * FALL,
                 id="what-the-sweep-before-read-less-the-fall-of-each"),
    pytest.param([[0, 1, [[7, 5 * MIB, 4 * MIB, 0], [8, 3 * MIB, 2 * MIB, 0]]], [2, 3, [[8, 3 * MIB, 2 * MIB, 0]]]],
                 3 * MIB - FALL, 2 * MIB - FALL, id="one-reaped-before-the-second-sweep"),
    pytest.param([[0, 1, [[7, 5 * MIB, 4 * MIB, 0], [8, 3 * MIB, 2 * MIB, 0]]],
                  [2, 3, [[7, 5 * MIB, 0, 1], [8, 3 * MIB, 2 * MIB, 0]]]], 3 * MIB - FALL, 2 * MIB - FALL,
                 id="one-ended-before-the-second-sweep"),
    pytest.param([[0, 1, [[7, 2 * MIB, 2 * MIB, 0]]], [2, 3, [[7, 6 * MIB, 3 * MIB, 0]]], [4, 5, [[7, 7 * MIB, 3 * MIB, 0]]],
                  [6, 7, [[7, 7 * MIB, 0, 1]]]], 6 * MIB - FALL, 3 * MIB - FALL, id="the-highest-moment"),
    pytest.param([[0, 1, [[7, 700 * KIB, 300 * KIB, 0]]], [2, 3, [[7, 100 * KIB, 100 * KIB, 0]]]], None, None,
                 id="one-that-is-being-started"),
    pytest.param([[0, 1, [[7, 700 * KIB, 300 * KIB, 0], [8, 3 * MIB, 2 * MIB, 0]]],
                  [2, 3, [[7, 100 * KIB, 100 * KIB, 0], [8, 3 * MIB, 2 * MIB, 0]]]], 3 * MIB - FALL, 2 * MIB - FALL,
                 id="one-that-is-being-started-beside-one-that-is-not"),
    # Two that hold 10 and 1 MiB in turn, 11 together at every moment, read as 10 and 10.
    pytest.param([[0, 9, [[7, 10 * MIB, MIB, 0], [8, 10 * MIB, MIB, 0]]], [10, 19, [[7, 10 * MIB, MIB, 0], [8, 10 * MIB, MIB, 0]]],
                  [20, 29, [[7, MIB, MIB, 0], [8, 10 * MIB, MIB, 0]]]], None, 2 * MIB - 2 * FALL, id="sizes-that-fall"),
    pytest.param([[0, 1, [[7, 5 * MIB, 4 * MIB, 0]]], [2, 3, [[7, 5 * MIB - FALL, 4 * MIB, 0]]]], 5 * MIB - FALL, 4 * MIB - FALL,
                 id="a-fall-as-far-as-allowed"),
    pytest.param([[0, 1, [[7, 5 * MIB, 4 * MIB, 0]]], [2, 3, [[7, 5 * MIB - 30 * KIB, 4 * MIB, 0]]],
                  [4, 5, [[7, 5 * MIB - 60 * KIB, 4 * MIB, 0]]]], None, 4 * MIB - FALL, id="a-fall-in-two-steps"),
])
def test_what_was_held_at_once_is_an_estimate_under_the_condition_on_falls(sweeps, resident, footprint):
    assert (held_memory.at_once(sweeps, 0), held_memory.at_once(sweeps, 1)) == (resident, footprint)


@pytest.mark.parametrize("sweeps, told", [
    # A run that the sampler slept through cannot be asked for; nor can one with known sizes.
    pytest.param([], {"held_least_bytes": 9 * MIB, "footprint_least_bytes": 8 * MIB, "sampled": {"resident": None, "footprint": None},
                      "falls": {"resident": 0, "footprint": 0}, "readings": [0, 0], "sweeps": 0, "sweeps_ms": None},
                 id="nothing-seen"),
    pytest.param([[1000, 1100, [[7, 5 * MIB, 4 * MIB, 0]]], [4000, 4200, [[7, 5 * MIB, 4 * MIB, 0]]]],
                 {"held_least_bytes": 9 * MIB, "footprint_least_bytes": 8 * MIB,
                  "sampled": {"resident": 5 * MIB - FALL, "footprint": 4 * MIB - FALL}, "falls": {"resident": 0, "footprint": 0},
                  "readings": [2, 0], "sweeps": 2, "sweeps_ms": [3, 3]}, id="less-than-the-largest-peak"),
    pytest.param([[0, 90, [[7, 9 * MIB, 5 * MIB, 0], [8, 6 * MIB, 5 * MIB, 0]]],
                  [1000, 1090, [[7, 9 * MIB, 5 * MIB - 16 * KIB, 0], [8, 6 * MIB, 5 * MIB, 0]]], [3000, 3090, [[7, 9 * MIB, 0, 1]]],
                  [9000, 9090, [[7, 9 * MIB, 0, 1]]]],
                 {"held_least_bytes": 15 * MIB - 2 * FALL, "footprint_least_bytes": 10 * MIB - 2 * FALL,
                  "sampled": {"resident": 15 * MIB - 2 * FALL, "footprint": 10 * MIB - 2 * FALL},
                  "falls": {"resident": 0, "footprint": 16 * KIB}, "readings": [4, 2], "sweeps": 4, "sweeps_ms": [2, 6]},
                 id="more-than-the-largest-peak"),
])
def test_the_estimates_from_below_of_a_sample_under_the_condition(sweeps, told):
    assert compare_layouts.at_least([[0, 1, 9 * MIB, 3 * MIB], [0, 1, 7 * MIB, 8 * MIB]], sweeps) == told


@pytest.mark.parametrize("by_process, resident, footprint", [
    # When each of 16 real processes is there is the system's to decide.
    pytest.param([[0, 1, 5, 4]], 5, 4, id="one"),
    pytest.param([[0, 1, 5, 4], [2, 3, 7, 1], [4, 5, 6, 2]], 7, 4, id="one-after-another"),
    pytest.param([[0, 9, 5, 1], [1, 3, 7, 1], [4, 6, 6, 3], [5, 8, 1, 1]], 12, 5, id="some-together"),
    pytest.param([[0, 2, 5, 2], [2, 3, 7, 3]], 12, 5, id="one-starts-as-the-other-ends"),
])
def test_what_can_have_been_held_at_once_is_the_peaks_of_those_there_together(by_process, resident, footprint):
    assert compare_layouts.at_most(by_process) == {"alive_bytes": resident, "footprint_alive_bytes": footprint}


@pytest.mark.parametrize("least, least_control, most, most_control, pairs, verdict", [
    # Intervals on each side of each limit: a real run gives those it gives.
    pytest.param((0.4, 0.6), (0.9, 1.1), (0.3, 0.5), (0.9, 1.1), 20, "less", id="less"),
    pytest.param((0.4, 0.9), (0.9, 1.1), (0.3, 0.5), (0.9, 1.1), 20, "not decided by these measurements",
                 id="under-the-upper-bound-alone"),
    pytest.param((1.1, 1.2), (1.3, 1.5), (0.8, 0.9), (0.9, 1.1), 20, "not decided by these measurements",
                 id="under-a-control-that-is-off-and-more-than-the-estimate"),
    pytest.param((1.5, 1.9), (0.9, 1.1), (1.2, 1.4), (0.9, 1.1), 20, "more", id="more"),
    pytest.param((1.5, 1.9), (0.9, 1.1), (1.1, 1.4), (0.9, 1.1), 20, "not decided by these measurements",
                 id="over-the-estimate-alone"),
    pytest.param((0.7, 1.9), (0.5, 0.6), (0.8, 0.9), (0.6, 0.7), 20, "not decided by these measurements",
                 id="over-a-control-that-is-off-and-less-than-the-upper-bound"),
    pytest.param((0.4, 0.6), (0.9, 1.1), (0.3, 0.5), (0.9, 1.1), 19, "too few pairs", id="too-few-pairs"),
])
@pytest.mark.parametrize("measure, other", [("resident", "footprint"), ("footprint", "resident")])
def test_one_process_holds_less_only_under_the_conditional_estimate_and_more_only_over_the_upper_bound(
        measure, other, least, least_control, most, most_control, pairs, verdict):
    def figure(change, control):
        return {kind: {"low": low, "high": high, "ratios": [1.0] * pairs}
                for kind, (low, high) in (("change", change), ("control", control))}
    bounds = {"resident": ("held_least_bytes", "alive_bytes"), "footprint": ("footprint_least_bytes", "footprint_alive_bytes")}
    even = figure((0.9, 1.1), (0.9, 1.1))
    figures = {**dict.fromkeys(bounds[other], even),
               **dict(zip(bounds[measure], (figure(least, least_control), figure(most, most_control))))}
    assert compare_layouts.memory_verdict(figures) == {
        measure: verdict, other: "too few pairs" if pairs < 20 else "not decided by these measurements"}


def test_a_curve_beside_the_sampler_is_refused(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(sys, "argv", ["compare_layouts.py", "--before", "stage1", "--now", NOW, "--games", "32",
                                      "--pairs", "1", "--decks", "anvil-chorus", "--memory", "--curve", "1"])
    with pytest.raises(SystemExit) as left:
        compare_layouts.main()
    assert left.value.code == 2 and "not allowed with argument --memory" in capsys.readouterr().err
