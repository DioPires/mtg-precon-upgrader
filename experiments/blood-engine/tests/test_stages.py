"""The table of the binaries (``STAGES`` in adapter/run.py). What becomes of a
binary that is not built, is another or changes during a run is told by the
benchmarks' command lines: tests/test_bench.py and tests/test_compare_stages.py.

    uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_stages.py
"""

import sys

import pytest

import compare
import run
import wire


def nothing_to_play() -> wire.Request:
    return wire.build_request(*run.load("anvil-chorus"), [], "chunk")


def test_a_listed_binary_is_the_one_recorded(label):
    # ``run_blood`` refuses another.
    assert run.run_blood(nothing_to_play(), label).chunks == []


def side(name: str) -> None:
    """One side of compare.py, as its command line plays it."""
    with pytest.MonkeyPatch.context() as patched:
        patched.setattr(sys, "argv", ["compare.py", "--side", name, "--decks", "anvil-chorus", "--games", "32"])
        compare.main()


@pytest.mark.parametrize("start", [
    pytest.param(lambda: run.run_blood(nothing_to_play()), id="run_blood"),
    # The entry of the tests that need what ``run_blood`` does not hand on: the
    # answer's bytes, and what a refusal wrote.
    pytest.param(lambda: run.answered(nothing_to_play()), id="answered"),
    pytest.param(lambda: side("blood_one_core"), id="one-core"),
    pytest.param(lambda: side("blood_parallel"), id="parallel"),
])
def test_no_run_starts_another_binary_than_the_one_recorded(start, monkeypatch, tmp_path):
    # As the binary under test or as the one it is compared with. The one here
    # leaves a line when it is started; the request is not read.
    path = tmp_path / "mana-engine"
    path.write_text(f"#!/bin/sh\necho >> '{tmp_path}/started'\n")
    path.chmod(0o755)
    monkeypatch.setitem(run.STAGES, run.STAGE_1, run.STAGES[run.STAGE_1]._replace(binary=path))
    with pytest.raises(ValueError, match="has the sha1 [0-9a-f]{40}, not the one recorded, 0914dc2b"):
        start()
    assert not (tmp_path / "started").exists()


def test_a_table_of_its_own_gives_its_own_binary_and_its_own_check(tmp_path):
    # As the goldfish's (goldfish_run.STAGES). The label is one of ``run.STAGES``
    # too, whose binary is another and is the one recorded there.
    path = tmp_path / "goldfish"
    path.write_text("not the mana engine")
    recorded = run.Stage("0" * 8, tmp_path, (), path, "dea1f3027a06f5941dec4baa0da55531b2a3f282")
    assert run.binary_of(run.STAGE_1, stages={run.STAGE_1: recorded}) == path
    path.write_text("another")
    with pytest.raises(ValueError, match="stage1: .*/goldfish has the sha1 [0-9a-f]{40}, not the one recorded, dea1f302"):
        run.binary_of(run.STAGE_1, stages={run.STAGE_1: recorded})


def test_a_binary_is_told_its_threads_and_not_left_to_the_caller_s(monkeypatch, tmp_path):
    # Not told by the real binaries, whose answers are the same on any number of
    # threads. The one here writes what it is told; the caller has a setting of its own.
    path = tmp_path / "mana-engine"
    path.write_text("#!/bin/sh\necho $BLOOD_THREADS\n")
    path.chmod(0o755)
    stage = run.STAGES[run.STAGE_1]._replace(binary=path, sha1=run.sha1(path.read_bytes()), threaded=True)
    monkeypatch.setitem(run.STAGES, "other", stage)
    monkeypatch.setenv("BLOOD_THREADS", "7")
    assert run.answered(nothing_to_play(), "other").stdout == "1\n"
    assert run.answered(nothing_to_play(), "other", threads=16).stdout == "16\n"


def test_a_binary_of_one_thread_is_not_started_for_several():
    # It would play on one, and its figures would stand as those of several.
    with pytest.raises(ValueError, match="stage1 plays on one thread, not on 16"):
        run.answered(nothing_to_play(), run.STAGE_1, 16)
