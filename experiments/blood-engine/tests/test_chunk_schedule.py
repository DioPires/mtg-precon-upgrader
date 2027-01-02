"""A request's chunks on several threads (engine-1b/main.blood, "The chunk
schedule"): whatever the threads, the answer, the timer lines and the refusal
are those of the chunks played one after another. Every listed binary
(``STAGES`` in adapter/run.py) plays each case on one thread, and one that plays
on several on those of ``counts`` too. What it writes is held against texts and
figures written out by hand, before anything reads its records.

    uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_chunk_schedule.py

In most cases an earlier chunk is the longest by far, so that on several threads
it ends after the later ones: an answer told as the chunks end would differ.

(The file's name holds no binary's label, since ``-k LABEL`` would then pick all of it.)
"""

import os
import re
import subprocess
import time
from dataclasses import replace

import pytest

import run
import wire
from records import named
from test_record_arrays import WIDE, of_much_mana, timed, too_much
from test_refusals import (
    ANVIL, ANVIL_CARDS, CAVALRY, ODD, PATH, PLAINS, SNOW, SWORDS, TOWER, ZADA_CARDS, library, with_costs)

EXPORTERS = 16      # chunks, and the threads of the benchmark
MOST = 64
THREADED = [label for label, stage in run.STAGES.items() if stage.threaded]
LONG = 3_000        # games of the chunk that is to end last; the others have one or two
REPEATS = 20        # of a request on one number of threads (results.md, Change 6, says what that shows)
FARMER = "Stoic Farmer"
OVERFLOWS = "{18446744073709551615}{1}"     # 2^64 - 1, and one more: the binary stops where it reads it
CARDS = with_costs(ANVIL_CARDS, {SWORDS: ODD, PATH: SNOW, FARMER: OVERFLOWS})


def counts(label: str) -> list[int]:
    """The threads that a binary is tested on: one; two, and three, which do not
    divide the chunks; the benchmark's; and as many as it takes, more than there
    are chunks."""
    return [1, 2, 3, EXPORTERS, MOST] if run.STAGES[label].threaded else [1]


# --- The chunks of the cases: one library a game, dealt as given ---


def dealt(lands: int, tenth: str = CAVALRY) -> list[str]:
    """An opening hand of so many Plains, kept, and no spell that they pay for;
    ``tenth`` is drawn on turn 10. Every library holds the same cards."""
    others = [each for each in (SWORDS, PATH, FARMER, CAVALRY) if each != tenth]
    return library([PLAINS] * lands + [CAVALRY] * (7 - lands), [CAVALRY] * 9 + [tenth],
                   [*others, *[PLAINS] * (4 - lands), *[CAVALRY] * lands])


def chunk(*libraries: list[str], games: int | None = None) -> wire.Chunk:
    return wire.Chunk(games=len(libraries) if games is None else games, deals=wire.given(dealt(2), libraries))


def asked(*chunks: wire.Chunk, mode: str = "chunk") -> wire.Request:
    return wire.build_request(ANVIL, dealt(2), CARDS, list(chunks), mode)


def last_game(tenth: str) -> wire.Chunk:
    """Many games, the last of which draws the card on its last turn."""
    return chunk(*[dealt(3)] * (LONG - 1), dealt(3, tenth))


def not_priced(symbol: str) -> str:
    return (f"mana_simulation_anvil_chorus: {symbol} in {symbol} is not priced here: this module reads numbers, {{X}}, "
            "W, two-colour hybrid symbols and Phyrexian symbols (2 life)\n")


# --- What stands in the chunks' order ---


@pytest.mark.parametrize("mode, kept", [
    pytest.param("chunk", [("3", LONG), ("2", 1), ("4", 2), ("2", 1)], id="chunk"),
    pytest.param("per_game", [("3", 1)] * LONG + [("2", 1), ("4", 1), ("4", 1), ("2", 1)], id="per_game"),
])
def test_answers_and_timer_lines_stand_in_the_request_s_order(mode, kept, label):
    # Told apart by the lands in the hands kept, and by how many games kept them.
    request = asked(chunk(*[dealt(3)] * LONG), chunk(dealt(2)), chunk(dealt(4), dealt(4)), chunk(dealt(2)), mode=mode)
    for threads in counts(label):
        done = run.answered(request, label, threads)
        assert timed(done) == "chunk 0 timed\nchunk 1 timed\nchunk 2 timed\nchunk 3 timed\n", threads
        assert re.findall(r'"hand_land_counts":{"(.)":([0-9]+)}', done.stdout) == [
            (lands, str(games)) for lands, games in kept], threads
        assert done.returncode == 0


@pytest.mark.parametrize("chunks, text", [
    pytest.param([], '{"chunks":[]}', id="no-chunk"),
    pytest.param([chunk(), chunk(), chunk()], '{"chunks":[[],[],[]]}', id="chunks-of-no-games"),
])
def test_an_answer_with_no_record_is_whole(chunks, text, label):
    for threads in counts(label):
        done = run.answered(asked(*chunks, mode="per_game"), label, threads)
        assert (done.returncode, done.stdout) == (0, text), threads


@pytest.mark.parametrize("mode", ["chunk", "per_game"])
@pytest.mark.parametrize("deck_id", wire.DECK_IDS)
def test_a_chunk_s_records_are_those_it_has_alone(deck_id, mode, label):
    # Stage 1's, a process a chunk, joined by hand. Chunks of other sizes, each off
    # its own seed but the last, which has the first one's.
    whole = wire.build_request(*run.load(deck_id), [
        wire.Chunk(games=games, deals=wire.Seeded(seed=seed))
        for games, seed in [(300, 1), *((20 + index, index) for index in range(2, EXPORTERS)), (300, 1)]], mode)
    alone = [run.answered(replace(whole, chunks=[each])).stdout for each in whole.chunks]
    texts = [each.removeprefix('{"chunks":[').removesuffix("]}") for each in alone]
    assert texts[0] == texts[-1] and len(set(texts)) == EXPORTERS - 1
    for threads in counts(label):
        assert run.answered(whole, label, threads).stdout == '{"chunks":[' + ",".join(texts) + "]}", threads


# --- How many threads ---


def on_setting(label: str, request: wire.Request, setting: str | None) -> subprocess.CompletedProcess:
    """The binary with ``BLOOD_THREADS`` as given, or without it: ``run.answered``
    always sets it, to a number."""
    others = {name: value for name, value in os.environ.items() if name != "BLOOD_THREADS"}
    return subprocess.run([run.binary_of(label)], input=wire.encode(request), capture_output=True, encoding="utf-8",
                          env=others if setting is None else {**others, "BLOOD_THREADS": setting})


@pytest.mark.parametrize("label", THREADED)
@pytest.mark.parametrize("setting, threads", [
    pytest.param(None, 1, id="unset"), pytest.param("1", 1, id="one"), pytest.param("2", 2, id="two"),
    pytest.param("16", EXPORTERS, id="sixteen")])
def test_chunks_overlap_where_several_threads_are_asked_for_and_only_there(setting, threads, label):
    # What it sees is overlap, not how many play at once: two threads would do for 16.
    # Chunks that never overlap take no more than the process's own time together,
    # and those of which n at most play at once no more than n times that, however
    # busy the machine is. Three plays, since a slow start hides an overlap, as that
    # of a file just built, which macOS checks when it first runs. How many did play
    # at once, off an instrumented build: results.md, Change 6.
    request = wire.build_request(*run.load("broodfire-hatchery"), [
        wire.Chunk(games=LONG, deals=wire.Seeded(seed=seed)) for seed in range(EXPORTERS)], "chunk")
    overlapped = []
    for _ in range(3):
        start = time.perf_counter_ns()
        done = on_setting(label, request, setting)
        wall = time.perf_counter_ns() - start
        loops = sum(map(int, re.findall(r"loop_ns ([0-9]+)\n", done.stderr)))
        assert done.returncode == 0
        assert loops <= threads * wall
        overlapped.append(loops > wall)
    assert any(overlapped) == (threads > 1)


@pytest.mark.parametrize("label", THREADED)
@pytest.mark.parametrize("setting", ["", "0", "65", "-1", "+4", " 4", "4 ", "04", "1e1", "four", "99999999999999999999"])
def test_a_setting_that_is_no_number_of_threads_is_refused(setting, label):
    # Blood's own pool would take one thread a processor for the most of these.
    done = on_setting(label, asked(chunk(dealt(2))), setting)
    assert (done.returncode, done.stdout, done.stderr) == (
        run.REFUSED, "", "BLOOD_THREADS is not a number from 1 to 64\n")


# --- Refusals ---


@pytest.mark.parametrize("mode", ["chunk", "per_game"])
@pytest.mark.parametrize("lowest, why", [
    pytest.param(last_game(SWORDS), not_priced(ODD), id="a-cost-its-last-game-reads"),
    pytest.param(chunk(*[dealt(3)] * LONG, games=LONG + 1), f"no deal is left for a game: {LONG} are given\n",
                 id="no-deal-for-its-last-game"),
    pytest.param(chunk(*[dealt(3)] * (LONG + 1), games=LONG),
                 f"1 of {LONG + 1} deals are left once the games are played\n", id="a-deal-left-after-its-last-game"),
])
def test_of_several_refusals_the_lowest_chunk_s_is_told(lowest, why, mode, label):
    # The chunk after it refuses in its one game, long before. The timer lines are
    # those of the chunks before the one that is told, and none after it, played or not.
    request = asked(chunk(dealt(2)), lowest, chunk(dealt(2, PATH)), chunk(dealt(4)), mode=mode)
    for threads in counts(label):
        for _ in range(REPEATS if threads > 1 else 1):
            done = run.answered(request, label, threads)
            assert (done.returncode, done.stdout, timed(done)) == (run.REFUSED, "", "chunk 0 timed\n" + why), threads


def faulty(fault: str) -> tuple[wire.Request, set[str] | str]:
    """A request in "per_game" whose decklist is refused, with chunks of no games
    before and between those that play: and what the refusal says or names."""
    if fault == "too-much-mana":        # found by each record made
        engine, whole = of_much_mana(65_535, 1)
        cards, why = ZADA_CARDS, too_much(65_536)
    else:                               # found once for all chunks
        engine, whole, cards, why = ANVIL, dealt(2, TOWER), ANVIL_CARDS, {TOWER}
    return wire.build_request(engine, whole, cards, [
        wire.Chunk(games=games, deals=wire.given(whole, [whole] * games)) for games in (0, 0, 1, 0, 1)], "per_game"), why


@pytest.mark.parametrize("fault", ["a-land-with-no-entry", "too-much-mana"])
def test_a_decklist_s_fault_is_told_where_the_first_game_would_be_played(fault, label):
    # Every chunk that plays a game meets it, and none that plays none.
    request, why = faulty(fault)
    nothing = replace(request, chunks=[each for each in request.chunks if not each.games])
    for threads in counts(label):
        done = run.answered(nothing, label, threads)
        assert (done.returncode, done.stdout) == (0, '{"chunks":[[],[],[]]}'), threads
        done = run.answered(request, label, threads)
        if fault == "too-much-mana" and label in WIDE:
            assert done.returncode == 0
            continue
        assert (done.returncode, done.stdout) == (run.REFUSED, ""), threads
        *before, told = timed(done).splitlines(keepends=True)
        assert before == ["chunk 0 timed\n", "chunk 1 timed\n"], threads
        assert (told if isinstance(why, str) else named(told, request.decklist)) == why, threads


# --- A program that stops ---


def test_a_chunk_that_stops_the_program_leaves_no_answer(label):
    # A cost whose symbols add up to 2^64 (README.md, What the binary checks of a
    # request). On one thread the chunks before it have their timer lines; on
    # several no line is written before every chunk has ended.
    request = asked(chunk(dealt(2)), chunk(dealt(2, FARMER)), chunk(dealt(4)), chunk(*[dealt(3)] * LONG))
    for threads in counts(label):
        done = run.answered(request, label, threads)
        assert (done.returncode, done.stdout) == (101, ""), threads
        before = "" if threads > 1 else "chunk 0 timed\n"
        assert timed(done).startswith(f"{before}blood trap: integer_overflow in "), threads


def test_a_chunk_that_stops_the_program_beside_an_earlier_refusal(label):
    # The one case in which the exit is not the same on every number of threads: one
    # thread never comes to the chunk that stops the program, and several play it.
    request = asked(chunk(dealt(2, SWORDS)), chunk(dealt(2, FARMER)))
    for threads in counts(label):
        done = run.answered(request, label, threads)
        assert done.stdout == ""
        if threads == 1:
            assert (done.returncode, done.stderr) == (run.REFUSED, not_priced(ODD))
        else:
            assert done.returncode == 101
            assert done.stderr.startswith("blood trap: integer_overflow in "), threads
