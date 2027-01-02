"""The benchmark of Blood against Blood (bench/compare_stages.py), through its
command line. Its results file, and the binaries it refuses before the first
sample, are ``compare.py``'s (tests/test_bench.py). A stand-in plays in the place of the
decks and of each binary that it times, which play the rules of the old branch
(mana_stand_in.py); the goldfish's benchmark of pairs, whose samples, ratios and verdicts are
this one's, has tests of its own (tests/test_goldfish_pairs.py).

    uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_compare_stages.py
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

import compare_stages
import mana_stand_in
import run
import wire
from goldfish_stand_in import timed_once_answered

MIB = 2 ** 20
# The sha1 of stage 1's file here (mana_stand_in.LABEL), by shasum, and the sha256 of what the stand-in of a binary
# records of 320 games of each deck made up there: bench/results/stand_in_records_catchup_run2.txt, whose script plays
# without the stand-in.
STAGE_1_SHA1 = "259e621bee5fc1b653ac1380a1723db144a378d4"
RECORDS_SHA256 = {
    "anvil-chorus": "e2ec6267455a2a840752a75f41832068edebe87a28d4522ed42147f3dc1f13b6",
    "zada-hedron-grinder": "3e576f21dab42c9eeabb22b6c6415d28071f4c04c8589585df13b436755d8353",
    "broodfire-hatchery": "5f14a6e7a5655429ab845372378802eecc49d8c5f7e78aa7a866ca3bd63ba593"}


@pytest.fixture(autouse=True)
def stand_ins(monkeypatch, tmp_path_factory, mana_binary) -> None:
    mana_stand_in.all_stand_in(monkeypatch, tmp_path_factory.mktemp("scripts"), mana_binary, compare_stages)


def compared(monkeypatch, tmp_path, before: str, now: str, pairs: int = 1) -> tuple[dict, object]:
    """compare_stages.py's main in this process, on one deck at 32 games: its
    file and what it left with."""
    out = tmp_path / "stages.json"
    monkeypatch.setattr(sys, "argv", ["compare_stages.py", "--before", before, "--now", now, "--decks", "anvil-chorus",
                                      "--games", "32", "--pairs", str(pairs), "--json", str(out)])
    code = None
    try:
        compare_stages.main()
    except SystemExit as left:
        code = left.code
    return json.loads(out.read_text()) if out.exists() else {}, code


def listed(monkeypatch, path, label: str, script: str) -> None:
    """A binary of the test's own under a label: a shell script, stage 1's binary
    $ENGINE in it."""
    path.write_text(f"#!/bin/sh\nENGINE='{run.binary_of(run.STAGE_1)}'\n{script}\n")
    path.chmod(0o755)
    monkeypatch.setitem(run.STAGES, label, run.Stage("0" * 8, path.parent, (), path, run.sha1(path.read_bytes())))


def test_the_command_line_reports_every_deck_with_its_control(tmp_path):
    out = tmp_path / "new" / "stages.json"
    done = timed_once_answered([sys.executable, compare_stages.__file__, "--before", "stage1", "--now", "stage1",
                                "--games", "320", "--pairs", "4", "--json", str(out)])
    assert done.returncode == 0, done.stderr
    report = json.loads(out.read_text())
    assert (report["before"], report["now"], report["games"], report["pairs"]) == ("stage1", "stage1", 320, 4)
    assert report["threads"] == 1
    assert report["binaries"]["stage1"]["sha1"] == STAGE_1_SHA1
    assert [each["deck"] for each in report["decks"]] == list(wire.DECK_IDS)
    for deck in report["decks"]:
        # A warm-up and four numbers, each with a pair of the change and one of
        # the control. Which pair and which side runs first: every order once in
        # the four.
        assert [(each["pair"], each["warm_up"], each["kind"], each["side"]) for each in deck["samples"]] == [
            (0, True, "change", "before"), (0, True, "change", "now"),
            (0, True, "control", "before"), (0, True, "control", "again"),
            (1, False, "change", "now"), (1, False, "change", "before"),
            (1, False, "control", "again"), (1, False, "control", "before"),
            (2, False, "control", "before"), (2, False, "control", "again"),
            (2, False, "change", "before"), (2, False, "change", "now"),
            (3, False, "control", "again"), (3, False, "control", "before"),
            (3, False, "change", "now"), (3, False, "change", "before"),
            (4, False, "change", "before"), (4, False, "change", "now"),
            (4, False, "control", "before"), (4, False, "control", "again")]
        for each in deck["samples"]:
            assert len(each["loadavg_before"]) == len(each["loadavg_after"]) == 3
            # 320 games: a few milliseconds and mebibytes, tens of millions of
            # cycles, each of which ends more than one instruction.
            assert 0.001 < each["cpu_s"] < 1 and 0.001 < each["wall_s"] < 60
            assert MIB < each["peak_bytes"] < 20 * MIB
            assert 10**6 < each["cycles"] < each["instructions"] < 10**10
            assert [each["answer_sha1"]] == deck["answer_sha1"]["stage1"]
        assert deck["same_bytes"] is True and deck["records_sha256"] == RECORDS_SHA256[deck["deck"]]
        for measure in ("cycles", "cpu_s", "wall_s", "peak_bytes", "instructions"):
            figure = deck["figures"][measure]
            for kind in ("change", "control"):
                assert len(figure[kind]["ratios"]) == 4
                assert min(figure[kind]["ratios"]) <= figure[kind]["low"] <= figure[kind]["median"]
                assert figure[kind]["median"] <= figure[kind]["high"] <= max(figure[kind]["ratios"])
            assert figure.get("verdict") == ("too few pairs" if measure in ("cycles", "cpu_s") else None)
        assert f"\n{deck['deck']}: load " in done.stdout and "the answers are the same bytes" in done.stdout
    assert done.stdout.count("\n  verdict: too few pairs, 20 or more give one\n") == 3
    assert not any(word in done.stdout for word in (": gain", ": loss", ": within the noise"))


# What a stand-in for time writes, sample by sample, in the order above: cycles.
# The warm-up's four are of another size; the control's numbers differ from the
# change's in every pair.
CYCLES = [7, 7000, 7000, 7,
          50, 100, 440, 400,        # 1: now, before; again, before
          200, 180, 200, 60,        # 2: before, again; before, now
          120, 100, 80, 100,        # 3: again, before; now, before
          500, 450, 200, 200]       # 4: before, now; before, again


def timed_as(monkeypatch, tmp_path, cycles: list[int]) -> None:
    """Puts a stand-in in the place of ``time -l``, which is the machine's: it
    writes these cycles, one a sample, half as many instructions and peaks of 3
    bytes, and plays the binary."""
    stand_in, count = tmp_path / "time", tmp_path / "count"
    stand_in.write_text(f"""#!/bin/sh
echo >> "{count}"
cycles=$(echo {' '.join(map(str, cycles))} | cut -d ' ' -f $(wc -l < "{count}"))
printf '%s  %s\\n' 3 'maximum resident set size' $((cycles / 2)) 'instructions retired' $cycles 'cycles elapsed' > "$3"
exec "$4"
""")
    stand_in.chmod(0o755)
    monkeypatch.setattr(compare_stages, "TIME", str(stand_in))


def test_the_ratios_are_those_of_the_samples_in_their_pairs(monkeypatch, tmp_path):
    timed_as(monkeypatch, tmp_path, CYCLES)
    report, code = compared(monkeypatch, tmp_path, "stage1", "stage1", pairs=4)
    [deck] = report["decks"]
    assert code is None and [each["cycles"] for each in deck["samples"]] == CYCLES
    figures = deck["figures"]
    # now over before, and before again over before; the warm-up is in neither.
    assert figures["cycles"]["change"]["ratios"] == pytest.approx([0.5, 0.3, 0.8, 0.9])
    assert figures["cycles"]["control"]["ratios"] == pytest.approx([1.1, 0.9, 1.2, 1.0])
    assert (figures["cycles"]["change"]["median"], figures["cycles"]["control"]["median"]) == (
        pytest.approx(0.65), pytest.approx(1.05))
    assert figures["cycles"]["before"]["samples"] == [100, 200, 100, 500]
    assert figures["cycles"]["now"]["samples"] == [50, 60, 80, 450]
    assert figures["instructions"]["now"]["samples"] == [25, 30, 40, 225]
    assert figures["peak_bytes"]["change"]["ratios"] == [1, 1, 1, 1]


def test_a_slower_binary_is_a_loss_and_the_faster_one_a_gain(monkeypatch, tmp_path, capsys):
    # The same engine after the shell has counted to 20,000: many times the
    # cycles of 32 games, in the same process. 20 pairs, the fewest that give a
    # verdict.
    listed(monkeypatch, tmp_path / "slow", "slow", 'i=0; while [ $i -lt 20000 ]; do i=$((i+1)); done; exec "$ENGINE"')
    for before, now, expected in (("stage1", "slow", "loss"), ("slow", "stage1", "gain")):
        (tmp_path / expected).mkdir()
        report, code = compared(monkeypatch, tmp_path / expected, before, now, pairs=20)
        assert code is None and list(report["binaries"]) == [before, now]
        [deck] = report["decks"]
        assert {measure: deck["figures"][measure]["verdict"] for measure in ("cycles", "cpu_s")} == {
            "cycles": expected, "cpu_s": expected}
        assert f"\n  verdict: {expected}; CPU time agrees\n" in capsys.readouterr().out


# compare_stages.py's command line with the label "large" more, whose binary is the first argument; then the largest of
# its children, as the kernel has it.
WITH_LARGE = f"""import resource, sys
from pathlib import Path
sys.path[:0] = {[str(Path(run.__file__).parent), str(Path(compare_stages.__file__).parent), str(Path(__file__).parent)]}
import compare_stages, mana_stand_in, run
mana_stand_in.installed()
stages = mana_stand_in.stages_of(Path(sys.argv.pop(1)))
run.STAGES.update(stages)
large = Path(sys.argv.pop(1))
run.STAGES["large"] = run.Stage("0" * 8, large.parent, (), large, run.sha1(large.read_bytes()))
compare_stages.main()
print(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
"""


def test_the_peak_and_the_times_are_the_binary_s(monkeypatch, tmp_path, mana_binary):
    # A process that holds 256 MiB, sleeps a second and has the engine play peaks
    # at that and what a bare Python takes, some 10 MiB: were it told in KiB, at
    # a thousandth. The second is wall time and no CPU time. In a Python of its own,
    # whose children are this run's alone: no other test's can be the largest.
    large, out = tmp_path / "large", tmp_path / "stages.json"
    listed(monkeypatch, large, "large", f"""exec {sys.executable} -c '
import subprocess, sys, time
held = b"1" * (256 * 2**20)
time.sleep(1)
sys.exit(subprocess.run([sys.argv[1]]).returncode)' "$ENGINE" """)
    done = subprocess.run([sys.executable, "-c", WITH_LARGE, mana_binary, large, "--before", "stage1", "--now",
                           "large", "--decks", "anvil-chorus", "--games", "32", "--pairs", "1", "--json", out],
                          capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    found = [each for each in json.loads(out.read_text())["decks"][0]["samples"] if each["side"] == "now"]
    assert len(found) == 2 and all(256 * MIB < each["peak_bytes"] < 300 * MIB for each in found)
    assert max(each["peak_bytes"] for each in found) == int(done.stdout.splitlines()[-1])
    assert all(each["cpu_s"] < 1 < each["wall_s"] for each in found)


@pytest.mark.parametrize("change, same_time, same_size", [
    pytest.param('sed "s/# one$/# two/" "$0" > "$0.new"; cat "$0.new" > "$0"', False, True, id="its-time"),
    pytest.param('echo "# more" >> "$0"; touch -r "$0.time" "$0"', True, False, id="its-size"),
])
def test_a_binary_replaced_during_the_run_is_not_started_again(change, same_time, same_size, monkeypatch, tmp_path):
    # It replaces itself in its first sample, plays that one and leaves a line.
    path, started = tmp_path / "replaced", tmp_path / "started"
    listed(monkeypatch, path, "replaced", f'{{ echo >> "{started}"; {change}; exec "$ENGINE"; }}\n# one')
    (tmp_path / "replaced.time").touch()
    for each in (path, tmp_path / "replaced.time"):
        os.utime(each, ns=(10**18, 10**18))
    before = path.stat()
    with pytest.raises(ValueError, match="^replaced: .* has the sha1 [0-9a-f]{40}, not the one recorded, "):
        compared(monkeypatch, tmp_path, "replaced", "replaced")
    assert started.read_text() == "\n"
    after = path.stat()
    assert (after.st_mtime_ns == before.st_mtime_ns, after.st_size == before.st_size) == (same_time, same_size)


def test_a_binary_is_timed_on_one_thread_whatever_the_caller_s_setting(monkeypatch, tmp_path):
    listed(monkeypatch, tmp_path / "told", "told", f'echo $BLOOD_THREADS >> "{tmp_path}/threads"; exec "$ENGINE"')
    monkeypatch.setenv("BLOOD_THREADS", "7")
    _, code = compared(monkeypatch, tmp_path, "told", "told")
    assert (code, (tmp_path / "threads").read_text()) == (None, "1\n" * 8)


def test_other_bytes_of_the_same_records_are_compared_and_told(monkeypatch, tmp_path, capsys):
    # A blank more in every answer of one binary; and in the answers of another
    # from its third sample on.
    listed(monkeypatch, tmp_path / "blank", "blank", 'printf " "; exec "$ENGINE"')
    count = tmp_path / "count"
    listed(monkeypatch, tmp_path / "unsteady", "unsteady",
           f'echo >> "{count}"; if [ $(wc -l < "{count}") -gt 2 ]; then printf " "; fi; exec "$ENGINE"')
    for before, now, texts in (("stage1", "blank", {"stage1": 1, "blank": 1}),
                               ("unsteady", "unsteady", {"unsteady": 2})):
        (tmp_path / now).with_suffix(".run").mkdir()
        report, code = compared(monkeypatch, (tmp_path / now).with_suffix(".run"), before, now)
        [deck] = report["decks"]
        assert (code, deck["same_bytes"]) == (None, False)
        assert {label: len(sha1s) for label, sha1s in deck["answer_sha1"].items()} == texts
        assert "the answers are the same records but not the same bytes" in capsys.readouterr().out


def test_an_answer_s_bytes_are_those_that_the_binary_wrote(monkeypatch, tmp_path):
    # Not how Python's text mode reads them, which takes both ends of a line for one.
    for name, end in (("lf", r"\n"), ("crlf", r"\r\n")):
        listed(monkeypatch, tmp_path / name, name, f'"$ENGINE"; printf "{end}"')
    report, code = compared(monkeypatch, tmp_path, "lf", "crlf")
    [deck] = report["decks"]
    assert (code, deck["same_bytes"]) == (None, False)


@pytest.mark.parametrize("now, script", [
    # Stage 1 on other seeds: 20261228 to 20261243 become 30261228 and on.
    pytest.param("other", 'sed "s/\\"seed\\":2/\\"seed\\":3/g" | "$ENGINE"', id="from-the-first-sample"),
    pytest.param("late", 'echo >> "$COUNT"; if [ $(wc -l < "$COUNT") -gt 1 ]; then '
                         'sed "s/\\"seed\\":2/\\"seed\\":3/g" | "$ENGINE"; else exec "$ENGINE"; fi',
                 id="from-the-second"),
])
def test_binaries_of_other_records_are_not_compared(now, script, monkeypatch, tmp_path):
    monkeypatch.setenv("COUNT", str(tmp_path / "count"))
    listed(monkeypatch, tmp_path / now, now, script)
    report, code = compared(monkeypatch, tmp_path, "stage1", now)
    assert (report, code) == ({}, f"anvil-chorus: {now} gives other records than the first sample, stage1's")


# --- The verdict ---


def judged(monkeypatch, tmp_path, change: list[int], control: list[int], now: str = "stage1") -> dict:
    """The deck's figures of a run whose pairs have these ratios of cycles, in
    thousandths: ``before`` takes 1,000 cycles in each. The samples stand in the
    order of the schedule, which the first test spells out."""
    cycles = [1000] * 4         # the warm-up
    for number, (new, again) in enumerate(zip(change, control, strict=True), 1):
        cycles += [(1000, new, 1000, again), (new, 1000, again, 1000),
                   (1000, again, 1000, new), (again, 1000, new, 1000)][number % 4]
    timed_as(monkeypatch, tmp_path, cycles)
    report, code = compared(monkeypatch, tmp_path, "stage1", now, pairs=len(change))
    assert code is None
    return report["decks"][0]["figures"]


@pytest.mark.parametrize("change, expected, control, beside", [
    # Of 1, 2, 3 a resample's median is 1 when two or three of its three draws
    # are: 3 * 1/9 * 2/3 + 1/27 = 7/27, far above 2.5%; so is 3. Alike ratios:
    # every resample's median is theirs.
    pytest.param([1000, 2000, 3000], (2.0, 1.0, 3.0), [900] * 3, (0.9, 0.9, 0.9), id="three-pairs"),
    # 0.9 twice, 1 five times, 1.1 twice: a resample's median is 0.9 when five or
    # more of its nine draws are, at 2 in 9 a draw:
    #   (126*2^5*7^4 + 84*2^6*7^3 + 36*2^7*7^2 + 9*2^8*7 + 2^9) / 9^9 = 3.04%,
    # over the 2.5% that a 95% interval leaves out at each end and under the 5%
    # of a 90% one, whose ends would both be 1. So is 1.1.
    # One stray of nine: five or more draws at 1 in 9 a draw,
    #   (126*8^4 + 84*8^3 + 36*8^2 + 9*8 + 1) / 9^9 = 0.14%. (The mean is 12.)
    pytest.param([900] * 2 + [1000] * 5 + [1100] * 2, (1.0, 0.9, 1.1), [1000] * 8 + [100_000], (1.0, 1.0, 1.0),
                 id="nine-pairs"),
    # 0.9 three times of thirteen: seven or more of thirteen draws at 3 in 13,
    #   (1716*3^7*10^6 + 1287*3^8*10^5 + 715*3^9*10^4 + 286*3^10*10^3 + ...) / 13^13 = 1.57%,
    # under 2.5%, and over the 1% of a 98% interval.
    pytest.param([900] * 3 + [1000] * 7 + [1100] * 3, (1.0, 1.0, 1.0), [1000] * 13, (1.0, 1.0, 1.0),
                 id="thirteen-pairs"),
])
def test_the_interval_is_the_middle_95_percent_of_resampled_medians(change, expected, control, beside,
                                                                    monkeypatch, tmp_path):
    cycles = judged(monkeypatch, tmp_path, change, control)["cycles"]
    assert [(cycles[kind]["median"], cycles[kind]["low"], cycles[kind]["high"]) for kind in ("change", "control")] == [
        expected, beside]


# The interval of ten pairs at one ratio and ten at another is from the one to
# the other: each is a resample's median when eleven or more of its twenty draws
# are, at 1 in 2 a draw: 41%. The control's is 0.98 to 1.02 throughout.
@pytest.mark.parametrize("ratios, low, high, expected", [
    ([900, 979], 0.9, 0.979, "gain"),
    ([900, 980], 0.9, 0.98, "within the noise"),        # it touches the control's lower end
    ([950, 1050], 0.95, 1.05, "within the noise"),      # around it
    ([990, 1010], 0.99, 1.01, "within the noise"),      # inside it
    ([1020, 1100], 1.02, 1.1, "within the noise"),      # it touches the control's upper end
    ([1021, 1100], 1.021, 1.1, "loss"),
])
def test_a_verdict_needs_the_change_s_interval_clear_of_the_control_s(ratios, low, high, expected, monkeypatch,
                                                                      tmp_path, capsys):
    cycles = judged(monkeypatch, tmp_path, ratios * 10, [980, 1020] * 10)["cycles"]
    assert (cycles["change"]["low"], cycles["change"]["high"]) == (low, high)
    assert (cycles["control"]["low"], cycles["control"]["high"]) == (0.98, 1.02)
    assert cycles["verdict"] == expected and f"\n  verdict: {expected}; " in capsys.readouterr().out


def test_nineteen_pairs_are_too_few_for_a_verdict(monkeypatch, tmp_path):
    # Half the cycles in every pair, which at twenty is a gain.
    assert judged(monkeypatch, tmp_path, [500] * 19, [1000] * 19)["cycles"]["verdict"] == "too few pairs"


def test_cycles_decide_and_a_disagreement_with_cpu_time_is_told(monkeypatch, tmp_path, capsys):
    # The stand-in tells half the cycles for a binary that the shell's counting
    # makes take many times the CPU time, which is the kernel's figure.
    listed(monkeypatch, tmp_path / "slow", "slow", 'i=0; while [ $i -lt 20000 ]; do i=$((i+1)); done; exec "$ENGINE"')
    figures = judged(monkeypatch, tmp_path, [500] * 20, [1000] * 20, now="slow")
    assert (figures["cycles"]["verdict"], figures["cpu_s"]["verdict"]) == ("gain", "loss")
    assert ("\n  verdict: gain; cycles and CPU time disagree: by CPU time it is loss\n"
            in capsys.readouterr().out)
