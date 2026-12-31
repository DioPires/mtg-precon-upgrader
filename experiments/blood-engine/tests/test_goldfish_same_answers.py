"""Each listed goldfish binary (``goldfish_run.STAGES``) after the one before it, on
every deck that both play: the same bytes for the same request, off the binary's own
shuffles from the export's seeds, with the trace off.

    uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_goldfish_same_answers.py

It covers what no comparison with Python does: the binary's own generator, whose
games are others than Python's. BLOOD_PARITY_GAMES sets the games a deck (default:
100000). The chunks are played by one process, and by a process each, with both
binaries: the answers of those are the parts of the one's, so no chunk leaves the next
one anything. What is compared is the bytes as they were written, not their text, whose
ends of a line Python would make alike; the text is held against the contract. No two
binaries play broodfire-hatchery yet. A binary that is to write its answer in another
form needs another test than this one.
"""

import subprocess
from itertools import pairwise

import pytest

import goldfish_reference
import goldfish_run
import run
from goldfish_tables import tables_of
from goldfish_wire import Request, decoded, encode, request_of
from records import GAMES

HEAD, TAIL = b'{"version":1,"chunks":[', b"]}"


def answer(label: str, request: Request) -> bytes:
    """The binary's answer to a request, as it wrote it."""
    done = subprocess.run([run.binary_of(label, stages=goldfish_run.STAGES)], input=encode(request).encode(),
                          capture_output=True, env=run.on_threads(1))
    done.stderr = done.stderr.decode()
    goldfish_run.times_of(done, len(request.chunks))
    return done.stdout


@pytest.mark.parametrize("before, now, deck_id", [
    (before, now, deck_id) for before, now in pairwise(goldfish_run.STAGES)
    for deck_id in goldfish_run.PLAYS[before] if deck_id in goldfish_run.PLAYS[now]])
def test_a_binary_answers_as_the_one_before_it(before, now, deck_id):
    deck = goldfish_reference.load(deck_id)
    tables = tables_of(deck.decklist, deck.context, deck.threshold)
    chunks = goldfish_reference.export_chunks(GAMES)
    assert sum(chunk.games for chunk in chunks) == GAMES
    whole = request_of(tables, chunks)
    expected, found = answer(before, whole), answer(now, whole)
    # By chunk, so that a failure is short; then whole.
    parts = []
    for number, chunk in enumerate(chunks):
        alone, other = (answer(label, request_of(tables, [chunk])) for label in (before, now))
        assert alone.startswith(HEAD) and alone.endswith(TAIL)
        same = alone == other
        assert same, f"chunk {number}, seed {chunk.seed}, by itself: {now} answers otherwise than {before}"
        parts.append(alone.removeprefix(HEAD).removesuffix(TAIL))
    joined = HEAD + b",".join(parts) + TAIL
    for label, answered in ((before, expected), (now, found)):
        same = answered == joined
        assert same, f"{label}'s answer to all chunks is not the parts that it gave chunk by chunk"
    decoded(found.decode(), whole)
