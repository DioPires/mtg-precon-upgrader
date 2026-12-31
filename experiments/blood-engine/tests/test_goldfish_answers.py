"""The benchmark of an answer of figures against the same binary's of records (bench/goldfish_answers.py), through its
command line. The order of the samples, the ratios, the intervals and the verdict are ``compare_stages.py``'s
(tests/test_compare_stages.py), its results file ``compare.py``'s (tests/test_bench.py), and a sample end to end is
``goldfish_compare.py``'s (tests/test_goldfish_bench.py).

    uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_goldfish_answers.py
"""

import json
import subprocess
import sys

import pytest

import goldfish_answers
import goldfish_run
import run

LABEL = goldfish_run.WITH_FIGURES[-1]
SHA1 = goldfish_run.STAGES[LABEL].sha1
OF_THE_BINARY = {"cycles", "cpu_s", "wall_s", "peak_bytes", "instructions"}
TO_THE_END = {"end_to_end_cpu_s", "python_cpu_s", "engine_cpu_s", "end_to_end_wall_s", "driver_peak_mib", "peak_mib",
              "end_to_end_peak_mib"}


def compared(monkeypatch, out, *options: str) -> tuple[dict, object]:
    """The script's main in this process, on anvil-chorus at 32 games: its file, and what it left with: an exit code
    or message, or a fault that it did not see."""
    monkeypatch.setattr(sys, "argv", ["goldfish_answers.py", "--decks", "anvil-chorus", "--games", "32", "--json",
                                      str(out), *options])
    code = None
    try:
        goldfish_answers.main()
    except (SystemExit, Exception) as left:
        code = left.code if isinstance(left, SystemExit) else repr(left)
    return json.loads(out.read_text()) if out.exists() else {}, code


def listed(monkeypatch, path, script: str) -> str:
    """A binary of the test's own that sends figures and plays anvil-chorus: a shell script, the listed one $GOLDFISH,
    with the request in "$1"."""
    path.write_text(f"#!/bin/sh\nGOLDFISH='{run.binary_of(LABEL, stages=goldfish_run.STAGES)}'\nset -- \"$(cat)\"\n"
                    f'case "$1" in *\'"answer":"figures"\'*) {script} ;; esac\nprintf %s "$1" | "$GOLDFISH"\n')
    path.chmod(0o755)
    monkeypatch.setitem(goldfish_run.STAGES, path.name,
                        run.Stage("0" * 8, path.parent, (), path, run.sha1(path.read_bytes())))
    monkeypatch.setitem(goldfish_run.PLAYS, path.name, ("anvil-chorus",))
    monkeypatch.setattr(goldfish_run, "WITH_FIGURES", (path.name,))
    return path.name


@pytest.mark.parametrize("options, measures, judged", [
    ([], OF_THE_BINARY, {"cycles", "cpu_s"}), (["--end-to-end"], TO_THE_END, {"end_to_end_cpu_s"})],
    ids=["the binary alone", "end to end"])
def test_the_command_line_times_figures_against_records_and_records_again(options, measures, judged, tmp_path):
    out, decks = tmp_path / "answers.json", ["zada-hedron-grinder", "anvil-chorus"]
    done = subprocess.run([sys.executable, goldfish_answers.__file__, *options, "--decks", *decks, "--games", "320",
                           "--pairs", "1", "--json", str(out)], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    report = json.loads(out.read_text())
    assert (report["before"], report["now"], report["again"]) == ("records", "figures", "records")
    assert (report["end_to_end"], report["games"], report["pairs"], report["threads"]) == (bool(options), 320, 1, 1)
    assert {label: each["sha1"] for label, each in report["binaries"].items()} == {LABEL: SHA1}
    assert [each["deck"] for each in report["decks"]] == decks
    for deck in report["decks"]:
        assert [(each["pair"], each["kind"], each["side"], each["answer"], each["label"])
                for each in deck["samples"]] == [
            (0, "change", "before", "records", LABEL), (0, "change", "now", "figures", LABEL),
            (0, "control", "before", "records", LABEL), (0, "control", "again", "records", LABEL),
            (1, "change", "now", "figures", LABEL), (1, "change", "before", "records", LABEL),
            (1, "control", "again", "records", LABEL), (1, "control", "before", "records", LABEL)]
        assert deck["figures"].keys() == measures
        assert {measure: figure["verdict"] for measure, figure in deck["figures"].items() if "verdict" in figure} == (
            dict.fromkeys(judged, "too few pairs"))
        for each in deck["samples"]:
            assert len(each["loadavg_before"]) == len(each["loadavg_after"]) == 3
            assert all(each[measure] > 0 for measure in measures)
            # An answer's bytes have a sha1; end to end none are seen, and a sample has the sha256 of its values.
            assert ("answer_sha1" in each, len(each.get("fingerprint", ""))) == ((False, 64) if options else (True, 0))
            if options:
                assert each["end_to_end_cpu_s"] == pytest.approx(each["python_cpu_s"] + each["engine_cpu_s"])
            else:       # 320 games are some 105,000 characters of records and some 40,000 of figures
                assert each["peak_bytes"] < 20 * 2**20
    # Another deck is another game, and has values of its own.
    assert len({deck["records_sha256"] for deck in report["decks"]}) == 2
    assert done.stdout.count("; the same values in every sample\n") == 2


def test_a_dearer_answer_of_figures_is_a_loss(monkeypatch, tmp_path):
    # Many times the cycles of 32 games, where figures are asked for.
    slow = listed(monkeypatch, tmp_path / "slow", "i=0; while [ $i -lt 20000 ]; do i=$((i+1)); done")
    report, code = compared(monkeypatch, tmp_path / "answers.json", "--label", slow, "--pairs", "20")
    assert (code, [deck["deck"] for deck in report["decks"]]) == (None, ["anvil-chorus"])
    assert {measure: figure["verdict"] for measure, figure in report["decks"][0]["figures"].items()
            if "verdict" in figure} == {"cycles": "loss", "cpu_s": "loss"}


def test_figures_of_other_games_are_not_timed(monkeypatch, tmp_path):
    # The export's seeds 14599011 to 14599026 become 24599011 and on, where figures are asked for.
    other = listed(monkeypatch, tmp_path / "other",
                   'set -- "$(printf %s "$1" | sed "s/\\"seed\\":1/\\"seed\\":2/g")"')
    assert compared(monkeypatch, tmp_path / "answers.json", "--label", other, "--pairs", "1") == (
        {}, "anvil-chorus: figures gives other records than the first sample, records's")


def test_end_to_end_each_side_is_asked_for_its_own_answer(monkeypatch, tmp_path):
    asked, really = [], subprocess.run

    def noted(command, *args, **options):
        if "--side" in command:
            asked.append(command[command.index("--side") + 1])
        return really(command, *args, **options)
    monkeypatch.setattr(goldfish_answers.subprocess, "run", noted)
    report, code = compared(monkeypatch, tmp_path / "answers.json", "--end-to-end", "--pairs", "1")
    assert (code, [deck["deck"] for deck in report["decks"]]) == (None, ["anvil-chorus"])
    assert asked == ["shuffled", "shuffled-figures", "shuffled", "shuffled",
                     "shuffled-figures", "shuffled", "shuffled", "shuffled"]


def test_a_sample_that_stops_ends_the_run(monkeypatch, tmp_path, capfd):
    # Not reached with the listed exporter: the side is given another's sha1.
    monkeypatch.setattr(goldfish_answers.goldfish_compare, "exporter_sha1", lambda: "0" * 40)
    assert compared(monkeypatch, tmp_path / "answers.json", "--end-to-end") == (
        {}, "anvil-chorus: shuffled stopped with exit code 1")
    assert "the exporter here is not the one admitted" in capfd.readouterr().err


def test_a_label_that_sends_records_alone_is_refused(monkeypatch, tmp_path, capsys):
    assert compared(monkeypatch, tmp_path / "answers.json", "--label", "broodfire-2") == ({}, 2)
    assert "--label: invalid choice: 'broodfire-2'" in capsys.readouterr().err
