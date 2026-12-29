"""``Seeded`` deals (engine/deals.blood): the seed alone decides a chunk's
games, in both output modes.

    uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_seeded.py
"""

import pytest

import run
import wire
from records import differences

GAMES = 200


@pytest.fixture(scope="module", params=wire.DECK_IDS)
def deck(request):
    return run.load(request.param)


def played(deck, label: str, mode: str, *seeds: int) -> list[list[dict]]:
    """The records of one process that plays a chunk for each seed."""
    chunks = [wire.Chunk(games=GAMES, deals=wire.Seeded(seed=seed)) for seed in seeds]
    return run.run_blood(wire.build_request(*deck, chunks, mode), label).chunks


def test_a_seed_gives_its_record_and_another_seed_another(deck, label):
    [first], [other], [again] = played(deck, label, "chunk", 7, 8, 7)
    assert not differences(first, again)        # whatever the process played between
    [[later]] = played(deck, label, "chunk", 7)
    assert not differences(first, later)        # and in another process
    assert differences(first, other)


def test_a_seeded_chunk_is_its_games_merged(deck, label):
    engine, _, _ = deck
    [games] = played(deck, label, "per_game", 7)
    [[whole]] = played(deck, label, "chunk", 7)
    assert len(games) == GAMES
    assert not differences(engine.merge_stats(games), whole)
