"""The tables of the binaries: ``STAGES`` of adapter/run.py, the mana engine's, and that of
adapter/goldfish_run.py. Each binary that either lists is a record, which plays the rules
that it was ported from and is held to them at the head of its branch (bench/old_suite.py);
here it is held to its sha1, as built there and kept (README.md, Labelled binaries), and started
on a request with nothing to play. Those of the catch-up's steps (``goldfish_run.STEPS``) are held
to theirs here too, and to Python's games in tests/test_goldfish_blood.py. What becomes of a binary that is not built, is another or
changes during a run is told by the benchmarks' command lines: tests/test_bench.py and
tests/test_compare_stages.py. The request's deck is made up (mana_stand_in.py).

    uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_stages.py
"""

import sys

import pytest

import compare
import goldfish_reference
import goldfish_run
import mana_stand_in
import run
import wire
from goldfish_stand_in import program
from goldfish_tables import tables_of
from goldfish_wire import Seeded, request_of


@pytest.fixture
def deck(monkeypatch) -> None:
    mana_stand_in.installed(monkeypatch.setattr, monkeypatch.setitem)


def nothing_to_play() -> wire.Request:
    return wire.build_request(*run.load("anvil-chorus"), [], "chunk")


@pytest.mark.usefixtures("deck")
@pytest.mark.parametrize("label", run.STAGES)
def test_a_listed_binary_of_the_mana_engine_plays_nothing(label):
    # ``run_blood`` refuses another than the one recorded.
    assert run.run_blood(nothing_to_play(), label).chunks == []


@pytest.mark.parametrize("label, stages", [(label, stages) for stages in (
    run.STAGES, goldfish_run.STAGES, goldfish_run.STEPS) for label in stages])
def test_a_listed_binary_is_the_one_recorded(label, stages):
    assert run.binary_of(label, stages=stages) == stages[label].binary
    # And another would be told.
    other = stages | {label: stages[label]._replace(sha1="0" * 40)}
    with pytest.raises(ValueError, match=f"^{label}: .* has the sha1 {stages[label].sha1}, not the one recorded, "
                                         "0{40}$"):
        run.binary_of(label, stages=other)


@pytest.mark.parametrize("label", goldfish_run.OF_VERSION_1)
def test_a_binary_of_version_1_refuses_a_request_of_today(label):
    deck = goldfish_reference.load("anvil-chorus")
    request = request_of(tables_of(deck.decklist, deck.context, deck.threshold), [Seeded(seed=1, games=1)])
    with pytest.raises(run.BloodError) as refusal:
        goldfish_run.played(run.binary_of(label, stages=goldfish_run.STAGES), request)
    assert refusal.value.returncode == run.REFUSED
    assert "version 2" in refusal.value.message and "version 1" in refusal.value.message


def test_the_binaries_of_version_1_are_all_there_are():
    """Until the port plays today's rules: the first label that does is not put among them, and is then told here."""
    assert goldfish_run.OF_VERSION_1 == tuple(goldfish_run.STAGES) == tuple(goldfish_run.PLAYS)
    assert goldfish_run.of_today() == goldfish_run.of_today("anvil-chorus") == []


def test_a_label_of_today_is_told_by_the_decks_that_it_plays(monkeypatch):
    # Not reached end to end before there is one.
    monkeypatch.setitem(goldfish_run.STAGES, "new", None)
    monkeypatch.setitem(goldfish_run.PLAYS, "new", ("anvil-chorus",))
    assert goldfish_run.of_today() == goldfish_run.of_today("anvil-chorus") == ["new"]
    assert goldfish_run.of_today("zada-hedron-grinder") == []


def side(name: str) -> None:
    """One side of compare.py, as its command line plays it."""
    with pytest.MonkeyPatch.context() as patched:
        patched.setattr(sys, "argv", ["compare.py", "--side", name, "--decks", "anvil-chorus", "--games", "32"])
        compare.main()


@pytest.mark.usefixtures("deck")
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
    path = program(tmp_path / "mana-engine", f"#!/bin/sh\necho >> '{tmp_path}/started'\n")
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
    with pytest.raises(ValueError, match="stage1: .*/goldfish has the sha1 [0-9a-f]{40}, not the one recorded, "
                                         "dea1f302"):
        run.binary_of(run.STAGE_1, stages={run.STAGE_1: recorded})


@pytest.mark.usefixtures("deck")
def test_a_binary_is_told_its_threads_and_not_left_to_the_caller_s(monkeypatch, tmp_path):
    # Not told by the real binaries, whose answers are the same on any number of
    # threads. The one here writes what it is told; the caller has a setting of its own.
    path = program(tmp_path / "mana-engine", "#!/bin/sh\necho $BLOOD_THREADS\n")
    stage = run.STAGES[run.STAGE_1]._replace(binary=path, sha1=run.sha1(path.read_bytes()), threaded=True)
    monkeypatch.setitem(run.STAGES, "other", stage)
    monkeypatch.setenv("BLOOD_THREADS", "7")
    assert run.answered(nothing_to_play(), "other").stdout == "1\n"
    assert run.answered(nothing_to_play(), "other", threads=16).stdout == "16\n"


@pytest.mark.usefixtures("deck")
def test_a_binary_of_one_thread_is_not_started_for_several():
    # It would play on one, and its figures would stand as those of several.
    with pytest.raises(ValueError, match="stage1 plays on one thread, not on 16"):
        run.answered(nothing_to_play(), run.STAGE_1, 16)
