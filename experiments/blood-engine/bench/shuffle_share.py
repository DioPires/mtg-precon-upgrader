#!/usr/bin/env python3
"""Time the shuffles in the Python engine's games: their share of the loop that
compare.py times.

    uv run python experiments/blood-engine/bench/shuffle_share.py [--decks ID ...] [--games N] [--reps N] [--json OUT]

Each repeat, in this one process and in CPU time: the exporter's 16 seeded
chunks played one after another (compare.py's Python loop), then as many calls
of ``random.shuffle`` on the deck's 99 cards as those games made deals. A game
that took m mulligans was dealt m + 1 times (``ManaEngine._deal``), and each
deal shuffles once (``Game.__init__``). The copy of the decklist that a deal
makes before it shuffles is not in the shuffles' time.
"""

import argparse
import json
import os
import random
import sys
import time
from collections.abc import Callable
from pathlib import Path

import compare
import python_baseline

sys.path.insert(0, str(compare.EXPERIMENT / "adapter"))

import run


def shuffles_cpu_s(library: list[str], shuffles: int) -> float:
    start = time.process_time()
    for _ in range(shuffles):
        random.shuffle(library)
    return time.process_time() - start


def bench_deck(deck_id: str, games: int, reps: int) -> dict:
    engine, decklist, metadata = run.load(deck_id)
    loadavg, loops, shuffles = [], [], []
    for _ in range(reps):
        loadavg.append(os.getloadavg())
        record, loop = compare.python_one_core(run, engine, decklist, metadata, games)
        deals = sum((mulligans + 1) * played for mulligans, played in record["mulligan_attempts"].items())
        loops.append(loop["loop_cpu_s"])
        shuffles.append(shuffles_cpu_s(list(decklist), deals))
    return {"deck": deck_id, "cards": len(decklist), "deals": deals, "loadavg_before": loadavg,
            "loop_cpu_s": python_baseline.summary(loops), "shuffles_cpu_s": python_baseline.summary(shuffles),
            "share": python_baseline.summary([part / whole for part, whole in zip(shuffles, loops)])}


def bench(args: argparse.Namespace, write: Callable[[dict], None]) -> None:
    report = {"python": sys.version, "games": args.games, "reps": args.reps, "decks": []}
    for deck_id in args.decks:
        found = bench_deck(deck_id, args.games, args.reps)
        report["decks"].append(found)
        print(f"{deck_id}: {found['deals']} deals of {found['cards']} cards, " + ", ".join(
            f"{key} median {found[key]['median']:.4f} ({found[key]['min']:.4f} to {found[key]['max']:.4f})"
            for key in ("loop_cpu_s", "shuffles_cpu_s", "share")), flush=True)
    if args.json:
        write(report)
        print(f"Written: {args.json}")


def main():
    parser = argparse.ArgumentParser(description="Time the shuffles in the Python engine's games")
    parser.add_argument("--decks", nargs="+", choices=python_baseline.DECKS, default=python_baseline.DECKS,
                        metavar="ID", help="Decks to time (default: all three)")
    parser.add_argument("--games", type=python_baseline.positive, default=100_000, help="Games a run (default: 100000)")
    parser.add_argument("--reps", type=python_baseline.positive, default=5, help="Repeats (default: 5)")
    parser.add_argument("--json", type=Path, metavar="OUT",
                        help="Also write every sample to this new file")
    args = parser.parse_args()
    with python_baseline.results_file(parser, args.json) as write:
        bench(args, write)


if __name__ == "__main__":
    main()
