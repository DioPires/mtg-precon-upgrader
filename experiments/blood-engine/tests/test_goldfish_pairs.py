"""The benchmark of one Blood goldfish against another (bench/goldfish_pairs.py),
through its command line, on labels of the tests' own (goldfish_labels.py). The order of
the samples, the ratios, the intervals and the verdict are ``compare_stages.py``'s
(tests/test_compare_stages.py), its results file ``compare.py``'s (tests/test_bench.py).

    uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_goldfish_pairs.py
"""

import json
import os
import re
import signal
import subprocess
import sys

import pytest

import compare_stages
import goldfish_pairs
import goldfish_run
import run
from goldfish_labels import bench_with, listed
from goldfish_stand_in import timed_once_answered

DECKS = ["anvil-chorus", "zada-hedron-grinder", "broodfire-hatchery"]
MIB = 2 ** 20


def compared(monkeypatch, out, before: str, now: str, *options: str, pairs: int = 1) -> tuple[dict, object]:
    """goldfish_pairs.py's main in this process, at 32 games: its file and what it left with."""
    monkeypatch.setattr(sys, "argv", ["goldfish_pairs.py", "--before", before, "--now", now, "--games", "32",
                                      "--pairs", str(pairs), "--json", str(out), *options])
    code = None
    try:
        goldfish_pairs.main()
    except SystemExit as left:
        code = left.code
    return json.loads(out.read_text()) if out.exists() else {}, code


@pytest.fixture
def plain(monkeypatch, tmp_path, keeping) -> str:
    """A label that plays as the stand-in does."""
    return listed(monkeypatch, tmp_path / "plain", keeping)


def test_the_command_line_reports_every_deck_that_both_play_with_its_control(tmp_path, keeping):
    bench = bench_with(tmp_path, "goldfish_pairs", one=keeping, other=keeping)
    for asked, decks in (([], DECKS), (["--decks", "broodfire-hatchery"], ["broodfire-hatchery"])):
        out, before, now = tmp_path / str(len(asked)) / "pairs.json", "one", "other"
        done = timed_once_answered([sys.executable, bench, "--before", before, "--now", now, *asked,
                                    "--games", "320", "--pairs", "2", "--json", str(out)])
        assert done.returncode == 0, done.stderr
        report = json.loads(out.read_text())
        assert (report["before"], report["now"], report["games"], report["pairs"], report["threads"]) == (
            before, now, 320, 2, 1)
        assert report["binaries"] == {label: {
            "commit": "0" * 8, "flags": [], "sha1": run.sha1(keeping.read_bytes())} for label in (before, now)}
        assert [each["deck"] for each in report["decks"]] == decks
        for deck in report["decks"]:
            assert [(each["pair"], each["warm_up"], each["kind"], each["side"], each["label"])
                    for each in deck["samples"]] == [
                (0, True, "change", "before", before), (0, True, "change", "now", now),
                (0, True, "control", "before", before), (0, True, "control", "again", before),
                (1, False, "change", "now", now), (1, False, "change", "before", before),
                (1, False, "control", "again", before), (1, False, "control", "before", before),
                (2, False, "control", "before", before), (2, False, "control", "again", before),
                (2, False, "change", "before", before), (2, False, "change", "now", now)]
            for each in deck["samples"]:
                assert len(each["loadavg_before"]) == len(each["loadavg_after"]) == 3
                assert 0.001 < each["cpu_s"] < 1 and 0.001 < each["wall_s"] < 60
                assert MIB < each["peak_bytes"] < 20 * MIB
                assert 10**6 < each["cycles"] and 10**7 < each["instructions"] < 10**10
            assert deck["same_bytes"] is True and re.fullmatch("[0-9a-f]{64}", deck["records_sha256"])
            assert deck["figures"].keys() == set(compare_stages.MEASURES)
            assert deck["figures"]["cycles"]["verdict"] == "too few pairs"
        # Another deck is another game, and has records of its own.
        assert len({deck["records_sha256"] for deck in report["decks"]}) == len(decks)
        assert done.stdout.count("the answers are the same bytes") == len(decks)


@pytest.mark.parametrize("name", ["TERM", "INT"])
def test_a_run_that_is_stopped_tells_the_samples_it_had(monkeypatch, tmp_path, capsys, name, keeping):
    """The binary sends the signal as its third sample begins; the deck is in no results file yet."""
    def unheard(*_):
        pytest.fail("nobody hears the signal")
    ran = tmp_path / "ran"
    # A shell starts what it runs in the background with Ctrl-C ignored, and Python leaves it so.
    left = {signal.SIGTERM: signal.signal(signal.SIGTERM, unheard),
            signal.SIGINT: signal.signal(signal.SIGINT, signal.default_int_handler)}
    stops = listed(monkeypatch, tmp_path / "stops", keeping,
                   f'echo >> "{ran}"; [ $(wc -l < "{ran}") = 3 ] && kill -{name} {os.getpid()}; exec "$GOLDFISH"')
    try:
        with pytest.raises(KeyboardInterrupt) if name == "INT" else pytest.raises(SystemExit, match="^stopped$"):
            monkeypatch.setattr(sys, "argv", ["goldfish_pairs.py", "--before", stops, "--now", stops, "--games", "32",
                                              "--json", str(tmp_path / "pairs.json")])
            goldfish_pairs.main()
        assert signal.getsignal(signal.SIGTERM) is unheard      # the one before it again
    finally:
        for number, handler in left.items():
            signal.signal(number, handler)
    last = capsys.readouterr().out.splitlines()[-1:]
    assert last and last[0].startswith('{"deck": ')
    told = json.loads(last[0])
    assert told["deck"] == "anvil-chorus"
    assert [(each["pair"], each["kind"], each["side"]) for each in told["samples before it stopped"]] == [
        (0, "change", "before"), (0, "change", "now")]
    assert all(each["cycles"] > 10**6 for each in told["samples before it stopped"])


def test_both_are_asked_for_figures(monkeypatch, tmp_path, keeping, plain):
    """Where they are asked for, and told of the deck: without the option nothing but the records is."""
    asked = tmp_path / "asked"
    tee = listed(monkeypatch, tmp_path / "tee", keeping, f'tee -a "{asked}" | "$GOLDFISH"')
    report, code = compared(monkeypatch, tmp_path / "pairs.json", plain, tee, "--answer", "figures")
    assert (code, [(deck["deck"], deck["answer"], deck["same_bytes"]) for deck in report["decks"]]) == (
        None, [("anvil-chorus", "figures", True)])
    assert asked.read_text().count('"answer":"figures"') == 2       # the warm-up's and the pair's
    [deck], [other] = report["decks"], compared(monkeypatch, tmp_path / "records.json", plain, tee)[0]["decks"]
    assert other["answer"] == "records" and asked.read_text().count('"answer"') == 2
    assert deck["records_sha256"] != other["records_sha256"]


OTHER_SEEDS = 'sed "s/\\"seed\\":1/\\"seed\\":2/g" | "$GOLDFISH"'      # the export's 14599011 and on changed


@pytest.mark.parametrize("answer", ["records", "figures"])
def test_binaries_of_other_games_are_not_compared(monkeypatch, tmp_path, keeping, plain, answer):
    other = listed(monkeypatch, tmp_path / "other", keeping, OTHER_SEEDS)
    assert compared(monkeypatch, tmp_path / "pairs.json", plain, other, "--answer", answer) == (
        {}, "anvil-chorus: other gives other records than the first sample, plain's")


def test_a_deck_that_one_of_them_does_not_play_is_refused(monkeypatch, tmp_path, capsys, keeping, plain):
    # A binary that could play both, so that nothing but the table of what each plays refuses it.
    all_of_them = listed(monkeypatch, tmp_path / "all", keeping, decks=tuple(DECKS))
    report, code = compared(monkeypatch, tmp_path / "pairs.json", plain, all_of_them,
                            "--decks", "anvil-chorus", "broodfire-hatchery")
    assert (report, code) == ({}, 2)
    assert "--decks: plain and all do not both play broodfire-hatchery" in capsys.readouterr().err
    report, code = compared(monkeypatch, tmp_path / "pairs.json", plain, all_of_them)
    assert (code, [deck["deck"] for deck in report["decks"]]) == (None, ["anvil-chorus"])      # the one that both play


def test_a_slower_binary_is_a_loss_by_the_rule_of_the_mana_engine(monkeypatch, tmp_path, capsys, keeping, plain):
    # The same goldfish after the shell has counted to 20,000: many times the cycles of 32 games.
    slow = listed(monkeypatch, tmp_path / "slow", keeping,
                  'i=0; while [ $i -lt 20000 ]; do i=$((i+1)); done; exec "$GOLDFISH"')
    report, code = compared(monkeypatch, tmp_path / "pairs.json", plain, slow, pairs=20)
    assert (code, [deck["deck"] for deck in report["decks"]]) == (None, ["anvil-chorus"])      # the one that both play
    [deck] = report["decks"]
    assert {measure: figure["verdict"] for measure, figure in deck["figures"].items() if "verdict" in figure} == {
        "cycles": "loss", "cpu_s": "loss"}
    assert "\n  verdict: loss; CPU time agrees\n" in capsys.readouterr().out


def test_a_label_of_version_1_is_not_timed(monkeypatch, tmp_path, capsys, plain):
    try:
        found = compared(monkeypatch, tmp_path / "pairs.json", goldfish_run.SETS, plain)
    except run.BloodError as asked:     # it was started
        found = asked
    assert found == ({}, 2)
    assert "argument --before: invalid choice: 'sets-1' (choose from plain)" in capsys.readouterr().err


def test_the_records_are_told_by_the_digest_of_their_games(monkeypatch, tmp_path, keeping):
    # Both digests were worked out in a shell, apart from this code, off texts typed there: a chunk's two games
    # below, 16 times. The first is `shasum -a 256` of the games alone, each object's keys in the alphabet's order and
    # no blank: [[{"assembly":[null],"mulligan":null,"shuffles":1,"turns":[[0,...],...],"work":null},...],...]; the
    # second is `shasum` of the answer as it is written here.
    turns = [",".join([f"[{lands}{',0' * 11}]"] * 10) for lands in (0, 1)]
    chunk = (f'[{{"shuffles":1,"turns":[{turns[0]}],"assembly":[null],"mulligan":null,"work":null}},'
             f'{{"shuffles":2,"turns":[{turns[1]}],"assembly":[10],"mulligan":null,"work":null}}]')
    (tmp_path / "answer").write_text(f'{{"version":2,"chunks":[{",".join([chunk] * 16)}]}}')
    fixed = listed(monkeypatch, tmp_path / "fixed", keeping, f'''cat > /dev/null
i=0; while [ $i -lt 16 ]; do echo "chunk $i loop_ns 1" >&2; i=$((i+1)); done; cat "{tmp_path}/answer"''')
    report, code = compared(monkeypatch, tmp_path / "pairs.json", fixed, fixed)
    assert code is None
    assert report["decks"][0]["records_sha256"] == "3f66efd2fd5d4c57321aa7395483d2b34b4b9a3c17e2870e50f2c324b48b6474"
    assert report["decks"][0]["answer_sha1"] == {"fixed": ["3abf248657e28ff7fea91513037b1af95b886f51"]}


def test_other_bytes_of_the_same_games_are_compared_and_told(monkeypatch, tmp_path, capsys, keeping, plain):
    blank = listed(monkeypatch, tmp_path / "blank", keeping, 'printf " "; exec "$GOLDFISH"')
    report, code = compared(monkeypatch, tmp_path / "pairs.json", plain, blank)
    assert (code, [(deck["deck"], deck["same_bytes"]) for deck in report["decks"]]) == (
        None, [("anvil-chorus", False)])
    [deck] = report["decks"]
    assert {label: len(sha1s) for label, sha1s in deck["answer_sha1"].items()} == {plain: 1, "blank": 1}
    assert "the answers are the same records but not the same bytes" in capsys.readouterr().out


@pytest.mark.parametrize("last, refusal, words", [
    ('"$GOLDFISH" 2> /dev/null', ValueError, "stderr is not one line for each of 16 chunks"),
    ('"$GOLDFISH"; exit 2', run.BloodError, "exit 2: "),
    ('"$GOLDFISH" | sed "s/.shuffles.:/&-/"', ValueError, "shuffles=-"),
], ids=["no times", "a refusal", "an answer against the contract"])
def test_each_sample_is_held_against_the_contract(last, refusal, words, monkeypatch, tmp_path, keeping, plain):
    # From the second sample on, whose answer the first two have given before.
    count = tmp_path / "count"
    late = listed(monkeypatch, tmp_path / "late", keeping,
                  f'echo >> "{count}"; if [ $(wc -l < "{count}") -gt 1 ]; then {last}; else exec "$GOLDFISH"; fi')
    with pytest.raises(refusal, match=words):
        compared(monkeypatch, tmp_path / "pairs.json", plain, late)
    assert count.read_text() == "\n\n" and not (tmp_path / "pairs.json").exists()


def test_a_binary_that_changed_during_the_run_leaves_no_figures(monkeypatch, tmp_path, keeping, plain):
    # In the last of its two samples, after which nothing starts it.
    count = tmp_path / "count"
    changed = listed(monkeypatch, tmp_path / "changed", keeping, f'''{{ echo >> "{count}"
if [ $(wc -l < "{count}") -gt 1 ]; then echo "# more" >> "$0"; fi; exec "$GOLDFISH"; }}''')
    report, code = compared(monkeypatch, tmp_path / "pairs.json", plain, changed)
    assert report == {} and code.startswith(
        "anvil-chorus: the binary changed during the run, and its samples are not written: changed: ")
