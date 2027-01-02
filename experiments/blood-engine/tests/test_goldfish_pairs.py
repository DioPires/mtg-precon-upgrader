"""The benchmark of one Blood goldfish against another (bench/goldfish_pairs.py),
through its command line. The order of the samples, the ratios, the intervals and
the verdict are ``compare_stages.py``'s (tests/test_compare_stages.py), its results
file ``compare.py``'s (tests/test_bench.py).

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

BROODFIRE = goldfish_run.BROODFIRE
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


def listed(monkeypatch, path, script: str, label: str = BROODFIRE) -> str:
    """A binary of the test's own that plays anvil-chorus, its label the file's name: a shell script, the label's
    binary $GOLDFISH in it."""
    path.write_text(f"#!/bin/sh\nGOLDFISH='{run.binary_of(label, stages=goldfish_run.STAGES)}'\n{script}\n")
    path.chmod(0o755)
    monkeypatch.setitem(goldfish_run.STAGES, path.name,
                        run.Stage("0" * 8, path.parent, (), path, run.sha1(path.read_bytes())))
    monkeypatch.setitem(goldfish_run.PLAYS, path.name, ("anvil-chorus",))
    return path.name


def test_the_command_line_reports_every_deck_that_both_play_with_its_control(tmp_path):
    for before, decks in ((BROODFIRE, ["anvil-chorus", "zada-hedron-grinder", "broodfire-hatchery"]),
                          (goldfish_run.ZADA, ["anvil-chorus", "zada-hedron-grinder"])):
        out = tmp_path / before / "pairs.json"
        done = subprocess.run([sys.executable, goldfish_pairs.__file__, "--before", before, "--now", BROODFIRE,
                               "--games", "320", "--pairs", "2", "--json", str(out)], capture_output=True, text=True)
        assert done.returncode == 0, done.stderr
        report = json.loads(out.read_text())
        assert (report["before"], report["now"], report["games"], report["pairs"], report["threads"]) == (
            before, BROODFIRE, 320, 2, 1)
        assert report["binaries"] == {label: {
            "commit": goldfish_run.STAGES[label].commit, "flags": ["--lto", "thin"],
            "sha1": goldfish_run.STAGES[label].sha1} for label in (before, BROODFIRE)}
        assert [each["deck"] for each in report["decks"]] == decks
        for deck in report["decks"]:
            assert [(each["pair"], each["warm_up"], each["kind"], each["side"], each["label"])
                    for each in deck["samples"]] == [
                (0, True, "change", "before", before), (0, True, "change", "now", BROODFIRE),
                (0, True, "control", "before", before), (0, True, "control", "again", before),
                (1, False, "change", "now", BROODFIRE), (1, False, "change", "before", before),
                (1, False, "control", "again", before), (1, False, "control", "before", before),
                (2, False, "control", "before", before), (2, False, "control", "again", before),
                (2, False, "change", "before", before), (2, False, "change", "now", BROODFIRE)]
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
def test_a_run_that_is_stopped_tells_the_samples_it_had(monkeypatch, tmp_path, capsys, name):
    """The binary sends the signal as its third sample begins; the deck is in no results file yet."""
    def unheard(*_):
        pytest.fail("nobody hears the signal")
    ran = tmp_path / "ran"
    # A shell starts what it runs in the background with Ctrl-C ignored, and Python leaves it so.
    left = {signal.SIGTERM: signal.signal(signal.SIGTERM, unheard),
            signal.SIGINT: signal.signal(signal.SIGINT, signal.default_int_handler)}
    stops = listed(monkeypatch, tmp_path / "stops",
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


def test_both_are_asked_for_figures(monkeypatch, tmp_path):
    """Where they are asked for, and told of the deck: without the option nothing but the records is."""
    figures, asked = goldfish_run.FIGURES, tmp_path / "asked"
    tee = listed(monkeypatch, tmp_path / "tee", f'tee -a "{asked}" | "$GOLDFISH"', figures)
    monkeypatch.setattr(goldfish_run, "WITH_FIGURES", (figures, tee))
    report, code = compared(monkeypatch, tmp_path / "pairs.json", figures, tee, "--answer", "figures")
    assert (code, [(deck["deck"], deck["answer"], deck["same_bytes"]) for deck in report["decks"]]) == (
        None, [("anvil-chorus", "figures", True)])
    assert asked.read_text().count('"answer":"figures"') == 2       # the warm-up's and the pair's
    [deck], [other] = report["decks"], compared(monkeypatch, tmp_path / "records.json", figures, tee)[0]["decks"]
    assert other["answer"] == "records" and asked.read_text().count('"answer"') == 2
    assert deck["records_sha256"] != other["records_sha256"]


def test_figures_of_other_games_are_not_compared(monkeypatch, tmp_path):
    other = listed(monkeypatch, tmp_path / "other", 'sed "s/\\"seed\\":1/\\"seed\\":2/g" | "$GOLDFISH"',
                   goldfish_run.FIGURES)
    monkeypatch.setattr(goldfish_run, "WITH_FIGURES", (goldfish_run.FIGURES, other))
    assert compared(monkeypatch, tmp_path / "pairs.json", goldfish_run.FIGURES, other, "--answer", "figures") == (
        {}, f"anvil-chorus: other gives other records than the first sample, {goldfish_run.FIGURES}'s")


def test_figures_of_a_binary_that_sends_none_are_refused(monkeypatch, tmp_path, capsys):
    assert compared(monkeypatch, tmp_path / "pairs.json", BROODFIRE, goldfish_run.FIGURES, "--answer", "figures") == (
        {}, 2)
    assert "--answer: broodfire-2 sends no figures" in capsys.readouterr().err


def test_a_deck_that_one_of_them_does_not_play_is_refused(monkeypatch, tmp_path, capsys):
    # A binary that could play both, so that nothing but the table of what each plays refuses it.
    one = listed(monkeypatch, tmp_path / "one", 'exec "$GOLDFISH"')
    report, code = compared(monkeypatch, tmp_path / "pairs.json", one, BROODFIRE,
                            "--decks", "anvil-chorus", "broodfire-hatchery")
    assert (report, code) == ({}, 2)
    assert "--decks: one and broodfire-2 do not both play broodfire-hatchery" in capsys.readouterr().err


def test_a_slower_binary_is_a_loss_by_the_rule_of_the_mana_engine(monkeypatch, tmp_path, capsys):
    # The same goldfish after the shell has counted to 20,000: many times the cycles of 32 games.
    slow = listed(monkeypatch, tmp_path / "slow", 'i=0; while [ $i -lt 20000 ]; do i=$((i+1)); done; exec "$GOLDFISH"')
    report, code = compared(monkeypatch, tmp_path / "pairs.json", BROODFIRE, slow, pairs=20)
    assert (code, [deck["deck"] for deck in report["decks"]]) == (None, ["anvil-chorus"])      # the one that both play
    [deck] = report["decks"]
    assert {measure: figure["verdict"] for measure, figure in deck["figures"].items() if "verdict" in figure} == {
        "cycles": "loss", "cpu_s": "loss"}
    assert "\n  verdict: loss; CPU time agrees\n" in capsys.readouterr().out


def test_binaries_of_other_games_are_not_compared(monkeypatch, tmp_path):
    # The export's seeds 14599011 to 14599026 become 24599011 and on.
    other = listed(monkeypatch, tmp_path / "other", 'sed "s/\\"seed\\":1/\\"seed\\":2/g" | "$GOLDFISH"')
    assert compared(monkeypatch, tmp_path / "pairs.json", BROODFIRE, other) == (
        {}, f"anvil-chorus: other gives other records than the first sample, {BROODFIRE}'s")


def test_the_records_are_told_by_the_digest_of_their_games(monkeypatch, tmp_path):
    # Both digests were worked out in a shell, apart from this code, off texts typed there: a chunk's two games
    # below, 16 times. The first is `shasum -a 256` of the games alone, each object's keys in the alphabet's order and
    # no blank: [[{"assembly":[null],"shuffles":1,"turns":[[0,...],...],"work":null},{"assembly":[10],...}],...]; the
    # second is `shasum` of the answer as it is written here.
    turns = [",".join([f"[{lands}{',0' * 11}]"] * 10) for lands in (0, 1)]
    chunk = (f'[{{"shuffles":1,"turns":[{turns[0]}],"assembly":[null],"work":null}},'
             f'{{"shuffles":2,"turns":[{turns[1]}],"assembly":[10],"work":null}}]')
    (tmp_path / "answer").write_text(f'{{"version":1,"chunks":[{",".join([chunk] * 16)}]}}')
    fixed = listed(monkeypatch, tmp_path / "fixed", f'''cat > /dev/null
i=0; while [ $i -lt 16 ]; do echo "chunk $i loop_ns 1" >&2; i=$((i+1)); done; cat "{tmp_path}/answer"''')
    report, code = compared(monkeypatch, tmp_path / "pairs.json", fixed, fixed)
    assert code is None
    assert report["decks"][0]["records_sha256"] == "3d5bb974c1ecb6841d7c2f777a9d0d65569a0663a1a30ec2bbf3c7774ca638d6"
    assert report["decks"][0]["answer_sha1"] == {"fixed": ["ae4d2432a9ead9020750947a8182f2c14ca13f42"]}


def test_other_bytes_of_the_same_games_are_compared_and_told(monkeypatch, tmp_path, capsys):
    blank = listed(monkeypatch, tmp_path / "blank", 'printf " "; exec "$GOLDFISH"')
    report, code = compared(monkeypatch, tmp_path / "pairs.json", BROODFIRE, blank)
    assert (code, [(deck["deck"], deck["same_bytes"]) for deck in report["decks"]]) == (
        None, [("anvil-chorus", False)])
    [deck] = report["decks"]
    assert {label: len(sha1s) for label, sha1s in deck["answer_sha1"].items()} == {BROODFIRE: 1, "blank": 1}
    assert "the answers are the same records but not the same bytes" in capsys.readouterr().out


@pytest.mark.parametrize("last, refusal, words", [
    ('"$GOLDFISH" 2> /dev/null', ValueError, "stderr is not one line for each of 16 chunks"),
    ('"$GOLDFISH"; exit 2', run.BloodError, "exit 2: "),
    ('"$GOLDFISH" | sed "s/.shuffles.:/&-/"', ValueError, "shuffles=-"),
], ids=["no times", "a refusal", "an answer against the contract"])
def test_each_sample_is_held_against_the_contract(last, refusal, words, monkeypatch, tmp_path):
    # From the second sample on, whose answer the first two have given before.
    count = tmp_path / "count"
    late = listed(monkeypatch, tmp_path / "late",
                  f'echo >> "{count}"; if [ $(wc -l < "{count}") -gt 1 ]; then {last}; else exec "$GOLDFISH"; fi')
    with pytest.raises(refusal, match=words):
        compared(monkeypatch, tmp_path / "pairs.json", BROODFIRE, late)
    assert count.read_text() == "\n\n" and not (tmp_path / "pairs.json").exists()


def test_a_binary_that_changed_during_the_run_leaves_no_figures(monkeypatch, tmp_path):
    # In the last of its two samples, after which nothing starts it.
    count = tmp_path / "count"
    changed = listed(monkeypatch, tmp_path / "changed", f'''{{ echo >> "{count}"
if [ $(wc -l < "{count}") -gt 1 ]; then echo "# more" >> "$0"; fi; exec "$GOLDFISH"; }}''')
    report, code = compared(monkeypatch, tmp_path / "pairs.json", BROODFIRE, changed)
    assert report == {} and code.startswith(
        "anvil-chorus: the binary changed during the run, and its samples are not written: changed: ")
