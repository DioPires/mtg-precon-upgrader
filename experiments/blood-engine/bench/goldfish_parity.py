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
its counts of work. The first chunk that differs stops the run.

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
from collections.abc import Iterable
from dataclasses import asdict, replace
from functools import partial
from pathlib import Path
from typing import NamedTuple

import compare
import python_baseline

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "adapter"))

import goldfish_reference
import goldfish_run
import run
from goldfish_tables import tables_of
from goldfish_wire import TURN_FIELDS, Game, Seeded, request_of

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


class Played(NamedTuple):
    seed: int
    difference: int | None      # the first game in which the binary differs
    counts: Counter
    records: str                # the fingerprint of Python's records and libraries


def play(deck_id: str, binary: Path | None, games: int, seed: int) -> Played:
    deck = goldfish_reference.load(deck_id)
    python, orders = goldfish_reference.play(deck, Seeded(seed=seed, games=games), "digest" if binary else "off")
    request = binary and request_of(tables_of(deck.decklist, deck.context, deck.threshold), [orders], "digest")
    difference = binary and first_difference(goldfish_run.as_counted_by(binary, python),
                                             goldfish_run.played(binary, request).answer.chunks[0])
    records = [asdict(replace(game, work=None)) for game in python]
    return Played(seed, difference, shown(python), python_baseline.fingerprint([records, orders.games]))


def total(played: Iterable[Played]) -> tuple[Counter, str]:
    found, records = Counter(), []
    for each in played:
        if each.difference is not None:
            sys.exit(f"seed {each.seed}: game {each.difference} is not Python's")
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
    with python_baseline.results_file(parser, args.json) as write:
        load = os.getloadavg()
        with multiprocessing.Pool(min(args.chunks, 16, os.cpu_count() or 4)) as pool:
            counts, records = total(pool.imap(partial(play, args.deck, binary, args.games), seeds))
            pool.close()
            pool.join()
        games = args.chunks * args.games
        if pinned and records != pinned["records"]:
            sys.exit(f"{args.deck}: this checkout's Python gives other games than the pinned one")
        write({"command": " ".join(["python", *sys.argv]), "ended": compare.timestamp(), "loadavg_before": load,
               "deck": args.deck, "exporter_sha1": run.sha1(Path(exporter.__file__).read_bytes()),
               "sha1": binary and goldfish_run.STAGES[args.label].sha1, "same_as": pinned and pinned["exporter_sha1"],
               "games": games, "seeds": [seeds.start, seeds.stop - 1], "records": records, "games_not_zero": counts})
        print(f"{'this Python' if pinned else args.label}, {args.deck}: {games} games off the seeds {seeds.start} to "
              f"{seeds.stop - 1}: every record{' and library' if pinned else ', digest and count of work'} is "
              f"{'the pinned ' if pinned else ''}Python's")
        for name, count in counts.items():
            print(f"  {name}: not zero in {count} games")


if __name__ == "__main__":
    main()
