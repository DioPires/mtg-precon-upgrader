"""Each listed goldfish binary (``goldfish_run.STAGES``) after the one before it, on
every deck that both play: the same bytes for the same request, off the binary's own
shuffles from the export's seeds, with the trace off; and, of fewer games, for each
trace, each kind of deal, a request that names its answer and one with nulls.

    uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_goldfish_same_answers.py

It covers what no comparison with Python does: the binary's own generator, whose
games are others than Python's. BLOOD_PARITY_GAMES sets the games a deck (default:
100000). The chunks are played by one process, and by a process each, with both
binaries: the answers of those are the parts of the one's, so no chunk leaves the next
one anything. What is compared is the bytes as they were written, not their text, whose
ends of a line Python would make alike; the text is held against the contract. Figures
are compared too where both binaries send them, with the records of an audited chunk and
without; that they are right is another file's (tests/test_goldfish_figures_blood.py).
"""

import json
import re
import subprocess
from itertools import pairwise

import pytest

import goldfish_reference
import goldfish_run
import run
from goldfish_schema import left_out
from goldfish_tables import Tables, tables_of
from goldfish_wire import Dealt, Request, Seeded, Start, decoded, encode, request_of
from records import GAMES

HEAD, TAIL = b'{"version":1,"chunks":[', b"]}"


PAIRS = [(before, now, deck_id) for before, now in pairwise(goldfish_run.STAGES)
         for deck_id in goldfish_run.PLAYS[before] if deck_id in goldfish_run.PLAYS[now]]


def answer(label: str, request: Request, **more) -> bytes:
    """The binary's answer to a request, as it wrote it; ``more`` is added to the request, or put in place of its own,
    past what the adapter writes."""
    text = json.dumps(json.loads(encode(request)) | more) if more else encode(request)
    done = subprocess.run([run.binary_of(label, stages=goldfish_run.STAGES)], input=text.encode(),
                          capture_output=True, env=run.on_threads(1))
    done.stderr = done.stderr.decode()
    goldfish_run.times_of(done, len(request.chunks))
    return done.stdout


TRIES = re.compile(rb'(?<="match":)[0-9]+')


def without_tries(answered: bytes) -> bytes:
    return TRIES.sub(b"", answered)


def tries(answered: bytes) -> list[int]:
    """By game, how many tries its searches for a payment made."""
    return list(map(int, TRIES.findall(answered)))


@pytest.mark.parametrize("before, now, deck_id", PAIRS)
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


@pytest.mark.parametrize("before, now, deck_id", [pair for pair in PAIRS if pair[0] in goldfish_run.WITH_FIGURES])
def test_a_binary_sends_the_figures_of_the_one_before_it(before, now, deck_id):
    deck = goldfish_reference.load(deck_id)
    tables, chunks = tables_of(deck.decklist, deck.context, deck.threshold), goldfish_reference.export_chunks(GAMES)
    for audit in (None, 1):
        whole = request_of(tables, chunks, answer="figures", audit=audit)
        expected, found = answer(before, whole), answer(now, whole)
        same = found == expected
        assert same, f"figures, audit {audit}: {now} answers otherwise than {before}"
        decoded(found.decode(), whole)


@pytest.mark.parametrize("before, now, deck_id", PAIRS)
def test_each_trace_each_deal_and_an_answer_that_is_named(before, now, deck_id):
    """Of four chunks of 40 games. The binaries from before the searches were counted answer a trace with fewer counts,
    so theirs are compared with the trace off alone; one that leaves out tries that the one before it made has
    fewer, and answers the same beside their count."""
    deck = goldfish_reference.load(deck_id)
    tables = tables_of(deck.decklist, deck.context, deck.threshold)
    seeded = [Seeded(seed=seed, games=40) for seed in range(11, 15)]
    orders = [goldfish_reference.play(deck, chunk)[1] for chunk in seeded]
    dealt = [Dealt(games=[Start(hand=order[-1][:-8:-1], library=order[-1][:-7]) for order in chunk.games])
             for chunk in orders]           # each game's last shuffle, nothing put on the bottom
    deals = {"seeded": seeded, "orders": orders, "dealt": dealt}
    for trace in ["off"] if before in goldfish_run.WITHOUT_SEARCHES else ["off", "digest", "full"]:
        for kind, chunks in deals.items():
            request = request_of(tables, chunks, trace=trace)
            expected, found = answer(before, request), answer(now, request)
            fewer = trace != "off" and now in (goldfish_run.TRIES, goldfish_run.PAYABLE)
            same = found == expected if not fewer else without_tries(found) == without_tries(expected)
            assert same, f"{kind}, trace {trace}: {now} answers otherwise than {before}"
            if fewer:           # or as many: a deck whose creatures make no mana has none to leave out after tries-1
                assert all(map(int.__le__, tries(found), tries(expected)))
            if now in goldfish_run.WITH_FIGURES:
                same = answer(now, request, answer="records") == found
                assert same, f"{kind}, trace {trace}, records asked for by name: otherwise than {before}"


@pytest.mark.parametrize("before, now, deck_id", [pair for pair in PAIRS if pair[1] in goldfish_run.WITH_FIGURES])
def test_a_null_for_what_the_adapter_leaves_out(before, now, deck_id):
    # Not reached through the adapter: it writes no key for what a deck has none of. Both take null for that; a label
    # that comes to refuse it is to be left out here.
    deck = goldfish_reference.load(deck_id)
    request = request_of(tables_of(deck.decklist, deck.context, deck.threshold), [Seeded(seed=11, games=40)])
    written = json.loads(encode(request))["tables"]
    nulls = dict.fromkeys(left_out(Tables) - written.keys())
    assert nulls
    found = [answer(label, request, tables=written | nulls) for label in (before, now)]
    same = found[0] == found[1] == answer(before, request)
    assert same, f"null for {', '.join(sorted(nulls))}: another answer"
