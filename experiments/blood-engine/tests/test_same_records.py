"""Every listed binary (``STAGES`` in adapter/run.py) plays the benchmark's
chunks, off its own shuffles, to stage 1's records.

    uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_same_records.py

It covers what the parity test does not: Blood's generator and several chunks in
one process. BLOOD_PARITY_GAMES sets the games a deck (default: 100000). Whether
the answers are the same bytes too is printed and not required: the contract
gives an object's keys no order.

It goes through ``run.answered``: ``run_blood`` hands no bytes on, and no command
line holds the answers to a request a chunk against stage 1's.
"""

from dataclasses import replace

import pytest

import compare
import run
import wire
from records import GAMES, differences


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
            expected, found = (run.answered(request, each) for each in (run.STAGE_1, label))
            same.append(expected.stdout == found.stdout)
            expected, found = (run.decoded(each.stdout, each.stderr, each.returncode, request).chunks
                               for each in (expected, found))
            for chunk, ([theirs], [ours]) in enumerate(zip(expected, found, strict=True)):
                assert not differences(theirs, ours), f"{layout}, request {number}, chunk {chunk}"
        same_bytes[layout] = f"{sum(same)} of {len(same)}"
    with capsys.disabled():
        print(f"\n{label} and {run.STAGE_1}, {deck_id}, {GAMES} games: the same records; answers of the same bytes: "
              + ", ".join(f"{layout} {count}" for layout, count in same_bytes.items()))
