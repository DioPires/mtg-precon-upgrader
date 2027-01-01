#!/usr/bin/env python3
"""Hold the Blood goldfish to Python's on further games, many at once: the tests
(tests/test_goldfish_blood.py) play the export's own.

    uv run python experiments/blood-engine/bench/goldfish_parity.py [--label LABEL] [--chunks N] [--games N]
        [--first-seed N] --json OUT
    uv run python CHECKOUT/experiments/blood-engine/bench/goldfish_parity.py --same-as THAT_FILE --json OUT

A chunk is ``--games`` games of one seed, from ``--first-seed`` on; by default 160
chunks of 625 games, off the seeds after the export's sixteen. In each, Python
plays, and the binary plays the libraries that Python's shuffles gave. A game is
compared whole: its record, the libraries it took, the CRC-32 of its questions and
its counts of work; of a label that leaves out tries of a search
(``goldfish_run.FEWER_TRIES``) the count of those is to be no more than Python's. The
first chunk that differs stops the run.

A label that sends figures (``goldfish_run.WITH_FIGURES``) is asked for those too, with no
trace, chunk by chunk, and of the export's own chunks beside the further ones: once of the
same libraries (``Orders``), and once of the same games from after their mulligans
(``Dealt``), the libraries and hands that Python's own mulligans gave. Each is to be the
exporter's chunk of Python's games, its lists sorted, by value and by type. An answer of
figures shows no game, so this run on each deck is what such a label is accepted by. The
label has to be named: without ``--label`` it is one from before them, and no figure is
looked at. For the 100,000 games after the export's, and in figures the export's 10,000 too:

    uv run python experiments/blood-engine/bench/goldfish_parity.py --deck DECK --label figures-1 --json OUT

With --same-as it is another checkout's Python, with a speed-up patch, that is held to
the pinned one on the same seeds: it must give the records and the libraries of
that report (``records``, their fingerprint), and no binary is asked. The trace is
off: it counts calls that a patch may leave out.

Printed and written: by field of a turn and by assembly line, in how many games it
is not zero (a line: is ever assembled), since a field that is zero in every game
is not shown to agree.
"""

import argparse
import json
import multiprocessing
import os
import sys
from collections import Counter
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from dataclasses import asdict, replace
from functools import partial
from pathlib import Path
from typing import NamedTuple
from unittest.mock import patch

import compare
import python_baseline

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "adapter"))

import goldfish_merge
import goldfish_reference
import goldfish_run
import run
from goldfish_figures import Figures
from goldfish_tables import tables_of
from goldfish_wire import TURN_FIELDS, Dealt, Deals, Game, Orders, Seeded, Start, request_of

DECKS = goldfish_run.PLAYS[goldfish_run.BROODFIRE]      # those that the port plays
CHUNKS = 160


def shown(games: list[Game]) -> Counter:
    """By figure, the games in which it is not zero."""
    found = Counter({name: 0 for name in (*TURN_FIELDS, *(f"line {line}" for line in range(len(games[0].assembly))))})
    for game in games:
        found.update(field for field, column in zip(TURN_FIELDS, zip(*game.turns)) if any(column))
        found.update(f"line {line}" for line, turn in enumerate(game.assembly) if turn is not None)
    return found


def first_difference(python: list[Game], blood: list[Game]) -> int | None:
    pairs = enumerate(zip(python, blood, strict=True))
    return next((number for number, (ours, theirs) in pairs if ours != theirs), None)


@contextmanager
def starts_of(deck: goldfish_reference.Deck) -> Iterator[list[Start]]:
    """Each game that Python plays meanwhile, from after its mulligan."""
    exporter, starts = goldfish_reference.exporter, []
    number_of, mulligan = {name: number for number, name in enumerate(deck.names)}, exporter.commander_mulligan_goldfish

    def noted(*args) -> tuple[list[str], list[str]]:
        library, hand = mulligan(*args)
        starts.append(Start(hand=[number_of[card] for card in hand], library=[number_of[card] for card in library]))
        return library, hand
    with patch.object(exporter, "commander_mulligan_goldfish", noted):
        yield starts


class Played(NamedTuple):
    seed: int
    difference: int | None      # the first game in which the binary differs
    figures: str | None         # the first part of the chunk in which its figures do, and the kind of deal
    counts: Counter
    records: str                # the fingerprint of Python's records and libraries


def play(deck_id: str, binary: Path | None, figures: bool, chunk: Seeded) -> Played:
    """``figures``: whether the binary is asked for those as well."""
    deck = goldfish_reference.load(deck_id)
    with starts_of(deck) as starts:
        python, orders = goldfish_reference.play(deck, chunk, "digest" if binary else "off")

    def of_the_binary(deals: Deals, **asked) -> list[Game] | Figures:
        tables = tables_of(deck.decklist, deck.context, deck.threshold)
        return goldfish_run.played(binary, request_of(tables, [deals], **asked)).answer.chunks[0]
    difference = None
    if binary:
        found = of_the_binary(orders, trace="digest")
        difference = first_difference(goldfish_run.as_counted_by(binary, python, found), found)
    wrong = next((f"{key}, of {deals.kind}," for deals in (orders, Dealt(games=starts))
                  if (key := goldfish_merge.not_of_the_games(of_the_binary(deals, answer="figures"), python))),
                 None) if figures else None
    records = [asdict(replace(game, work=None)) for game in python]
    return Played(chunk.seed, difference, wrong, shown(python), python_baseline.fingerprint([records, orders.games]))


def checked(played: Iterable[Played]) -> Iterable[Played]:
    for each in played:
        if each.difference is not None:
            sys.exit(f"seed {each.seed}: game {each.difference} is not Python's")
        if each.figures is not None:
            sys.exit(f"seed {each.seed}: the figures' {each.figures} is not that of Python's games")
        yield each


def total(played: Iterable[Played]) -> tuple[Counter, str]:
    found, records = Counter(), []
    for each in checked(played):
        found.update(each.counts)
        records.append(each.records)
    return found, python_baseline.fingerprint(records)


def main():
    exporter = goldfish_reference.exporter
    parser = argparse.ArgumentParser(description="Hold the Blood goldfish to Python's on further games")
    parser.add_argument("--deck", choices=DECKS, default=DECKS[0])
    parser.add_argument("--label", choices=goldfish_run.STAGES, default=goldfish_run.BROODFIRE)
    parser.add_argument("--chunks", type=python_baseline.positive, default=CHUNKS)
    parser.add_argument("--games", type=python_baseline.positive, default=625, help="Games a chunk (default: 625)")
    parser.add_argument("--first-seed", type=int, default=exporter.GOLDFISH_SEED + exporter.GOLDFISH_CHUNKS)
    parser.add_argument("--same-as", type=Path, metavar="FILE",
                        help="The pinned checkout's report, whose games this checkout's Python must give, alone")
    parser.add_argument("--json", type=Path, required=True, metavar="OUT", help="Write the counts to this new file")
    args = parser.parse_args()
    pinned = args.same_as and json.loads(args.same_as.read_text())
    if pinned:
        args.deck, args.first_seed = pinned["deck"], pinned["seeds"][0]
        args.chunks = pinned["seeds"][1] - args.first_seed + 1
        args.games = pinned["games"] // args.chunks
    binary = None if pinned else run.binary_of(args.label, stages=goldfish_run.STAGES)
    seeds = range(args.first_seed, args.first_seed + args.chunks)
    further = [Seeded(seed=seed, games=args.games) for seed in seeds]
    with_figures = binary is not None and args.label in goldfish_run.WITH_FIGURES
    # The export's chunks are held to Python's too, and counted neither in the games of the report nor in its records.
    exports = goldfish_reference.export_chunks(exporter.GOLDFISH_GAMES) if with_figures else []
    with python_baseline.results_file(parser, args.json) as write:
        load = os.getloadavg()
        with multiprocessing.Pool(min(args.chunks, 16, os.cpu_count() or 4)) as pool:
            of_chunk = partial(play, args.deck, binary, with_figures)
            counts, records = total(pool.imap(of_chunk, further))
            for _ in checked(pool.imap(of_chunk, exports)):
                pass
            pool.close()
            pool.join()
        games = args.chunks * args.games
        if pinned and records != pinned["records"]:
            sys.exit(f"{args.deck}: this checkout's Python gives other games than the pinned one")
        write({"command": " ".join(["python", *sys.argv]), "ended": compare.timestamp(), "loadavg_before": load,
               "deck": args.deck, "exporter_sha1": run.sha1(Path(exporter.__file__).read_bytes()),
               "sha1": binary and goldfish_run.STAGES[args.label].sha1, "same_as": pinned and pinned["exporter_sha1"],
               "games": games, "seeds": [seeds.start, seeds.stop - 1], "records": records, "games_not_zero": counts,
               "figures": {"chunks": len(further + exports), "games": sum(each.games for each in further + exports),
                           "deals": [Orders.kind, Dealt.kind]} if with_figures else None})
        print(f"{'this Python' if pinned else args.label}, {args.deck}: {games} games off the seeds {seeds.start} to "
              f"{seeds.stop - 1}: every record{' and library' if pinned else ', digest and count of work'} is "
              f"{'the pinned ' if pinned else ''}Python's"
              + (", but for the tries of a search, in no game more than Python's"
                 if args.label in goldfish_run.FEWER_TRIES and not pinned else ""))
        if with_figures:
            print(f"  the figures of each of the {len(further + exports)} chunks, the export's {len(exports)} among "
                  "them, are those of Python's games, dealt as libraries and from after the mulligan")
        for name, count in counts.items():
            print(f"  {name}: not zero in {count} games")


if __name__ == "__main__":
    main()
