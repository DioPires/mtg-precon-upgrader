#!/usr/bin/env python3
"""Time one Blood goldfish against another: the change before against the change now,
beside a control, by the method of the mana engine's ``compare_stages.py``.

    uv run python experiments/blood-engine/bench/goldfish_pairs.py --before LABEL --now LABEL [--decks ID ...]
        [--games N] [--pairs N] [--json OUT]

A label is a binary of ``goldfish_run.STAGES``; without --decks every deck that both
play (``PLAYS``). A sample is one fresh process on one thread, which plays the export's
16 chunks off its own shuffles from the export's seeds, with the trace off: 100,000
games, ten times the export's, unless --games says otherwise. The order of the pairs,
the clocks, the intervals, the control and the verdict are ``compare_stages.py``'s own:
cycles decide.

Every sample's exit code and times are looked at. An answer is held against the
contract the first time that a label gives its bytes: it holds what they held then.
``records_sha256``, which has to be the same for both, is the digest of its games.
"""

import sys
from dataclasses import asdict
from pathlib import Path

import compare_stages
import python_baseline

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "adapter"))

import goldfish_reference
import goldfish_run
import run
from goldfish_tables import tables_of
from goldfish_wire import decoded, encode, request_of


def bench_deck(deck_id: str, games: int, pairs: int, labels: dict[str, str]) -> dict:
    """``labels``: the label of each side."""
    deck = goldfish_reference.load(deck_id)
    request = request_of(tables_of(deck.decklist, deck.context, deck.threshold),
                         goldfish_reference.export_chunks(games))
    text = encode(request)

    def play(label: str) -> tuple[dict, str]:
        """A sample, and the text of its answer."""
        done, took = compare_stages.timed(label, run.binary_of(label, stages=goldfish_run.STAGES), text)
        goldfish_run.times_of(done, len(request.chunks))
        return took, done.stdout

    def fingerprint(answer: str) -> str:
        return python_baseline.fingerprint(
            [[asdict(game) for game in chunk] for chunk in decoded(answer, request).chunks])
    return {"deck": deck_id, **compare_stages.in_pairs(deck_id, pairs, labels, play, fingerprint)}


def main():
    parser = compare_stages.options(goldfish_run.STAGES, "Time one Blood goldfish against another, beside a control")
    args = parser.parse_args()
    both = [deck_id for deck_id in goldfish_run.PLAYS[args.before] if deck_id in goldfish_run.PLAYS[args.now]]
    args.decks = args.decks or both
    if alone := [deck_id for deck_id in args.decks if deck_id not in both]:
        parser.error(f"argument --decks: {args.before} and {args.now} do not both play {', '.join(alone)}")
    with python_baseline.results_file(parser, args.json) as write:
        compare_stages.bench(args, write, bench_deck, goldfish_run.STAGES)


if __name__ == "__main__":
    main()
