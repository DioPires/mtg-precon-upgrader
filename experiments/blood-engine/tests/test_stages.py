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
