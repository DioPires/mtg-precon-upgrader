"""Every listed binary (``STAGES`` in adapter/run.py) plays the benchmark's
chunks, off its own shuffles, to stage 1's records.

    uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_same_records.py

It covers what the parity test does not: Blood's generator and several chunks in
one process. BLOOD_PARITY_GAMES sets the games a deck (default: 100000). Whether
the answers are the same bytes too is printed and not required: the contract
gives an object's keys no order. A binary that plays a request's chunks on
several threads plays them on 16 as well: there too it must end with 0, tell a
time for each chunk, in order, and nothing else, and give stage 1's records, and
its answer must be the bytes that it writes on one.

It goes through ``run.answered``: ``run_blood`` hands no bytes on, and no command
line holds the answers to a request a chunk against stage 1's.
"""

from dataclasses import replace

import pytest

import compare
import run
import wire
from records import GAMES, differences
from test_record_arrays import timed


@pytest.mark.parametrize("deck_id", wire.DECK_IDS)
def test_a_binary_gives_stage_1_s_records(deck_id, label, capsys):
    whole = wire.build_request(*run.load(deck_id), compare.blood_chunks(run, GAMES), "chunk")
    assert len(whole.chunks) == min(GAMES, 16)
    same_bytes = {}
    requests = {"one request": [whole],
                "a request a chunk": [replace(whole, chunks=[chunk]) for chunk in whole.chunks]}
    for layout, played in requests.items():
        same = []
        for number, request in enumerate(played):
            stage_1 = run.answered(request)
            answers = {threads: run.answered(request, label, threads)
                       for threads in ((1, 16) if run.STAGES[label].threaded else (1,))}
            same.append(stage_1.stdout == answers[1].stdout)
            expected = run.decoded(stage_1.stdout, stage_1.stderr, stage_1.returncode, request).chunks
            for threads, done in answers.items():
                where = f"{layout}, request {number}, {threads} threads"
                assert (done.returncode, timed(done)) == (
                    0, "".join(f"chunk {index} timed\n" for index in range(len(request.chunks)))), where
                found = run.decoded(done.stdout, done.stderr, done.returncode, request).chunks
                for chunk, ([theirs], [ours]) in enumerate(zip(expected, found, strict=True)):
                    assert not differences(theirs, ours), f"{where}, chunk {chunk}"
                assert done.stdout == answers[1].stdout, where
        same_bytes[layout] = f"{sum(same)} of {len(same)}"
    with capsys.disabled():
        print(f"\n{label} and {run.STAGE_1}, {deck_id}, {GAMES} games: the same records; answers of the same bytes: "
              + ", ".join(f"{layout} {count}" for layout, count in same_bytes.items()))
