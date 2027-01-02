#!/usr/bin/env python3
"""Time Python's goldfish (scripts/export_simulation_results.py) as the export
runs it: its 10,000 games a deck, in its 16 chunks.

    uv run python experiments/blood-engine/bench/goldfish_baseline.py [--decks ID ...] [--samples N] [--json OUT]

Two sides, each sample of one a fresh process of this script (--side):
- one_core   ``_run_goldfish_chunk`` for each chunk, one after another;
- processes  the export's pool of processes, its start included.
Both then merge (``merge_goldfish_stats``). Timed: from the deck's context in
memory to the merged result in memory; the imports and the set-up are outside.
CPU is user and system time, the pool's processes included. Peak memory is the
highest resident size of the side's own process and of the largest process of its
pool, imports and set-up included; what the pool's held at once is not measured.

The sides alternate, and so does which of them goes first. The first sample of
each is a warm-up, kept in the file and left out of the figures. Every sample of
a deck must give the same merged result, or the script stops.
"""

import argparse
import json
import multiprocessing
import os
import platform
import resource
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import compare
import python_baseline

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "adapter"))

DECKS = python_baseline.DECKS
SIDES = ("one_core", "processes")
MIB = 1 << 20


def play_side(side: str, deck_id: str, games: int) -> dict:
    # Not at the top: the pool's processes import this file, and the export's own do not pay for these.
    import goldfish_reference
    exporter = goldfish_reference.exporter
    deck = goldfish_reference.load(deck_id)
    chunks = [(deck.decklist, deck.context, chunk.games, deck.threshold, chunk.seed)
              for chunk in goldfish_reference.export_chunks(games)]
    wall, cpu = time.perf_counter(), compare.cpu_s()
    if side == "one_core":
        results = [exporter._run_goldfish_chunk(chunk) for chunk in chunks]
    else:
        with multiprocessing.Pool(min(exporter.GOLDFISH_CHUNKS, os.cpu_count() or 4)) as pool:
            results = pool.map(exporter._run_goldfish_chunk, chunks)
            pool.close()
            pool.join()         # so that their CPU and memory are read below
    merged = exporter.merge_goldfish_stats(results)
    wall, cpu = time.perf_counter() - wall, compare.cpu_s() - cpu
    own, largest = (compare.peak_bytes(resource.getrusage(who))
                    for who in (resource.RUSAGE_SELF, resource.RUSAGE_CHILDREN))
    return {"wall_s": wall, "cpu_s": cpu, "own_peak_mib": own / MIB, "largest_process_peak_mib": largest / MIB,
            "fingerprint": python_baseline.fingerprint(merged)}


def sample(side: str, deck_id: str, games: int) -> dict:
    load = os.getloadavg()
    done = subprocess.run([sys.executable, __file__, "--side", side, "--decks", deck_id, "--games", str(games)],
                          stdout=subprocess.PIPE, text=True, check=True)
    return {"side": side, "loadavg_before": load, "loadavg_after": os.getloadavg(), **json.loads(done.stdout)}


def bench_deck(deck_id: str, games: int, count: int) -> dict:
    return result_of(deck_id, [{"warm_up": number == 0, **sample(side, deck_id, games)} for number in range(count + 1)
                               for side in (SIDES if number % 2 else reversed(SIDES))])


def result_of(deck_id: str, samples: list[dict]) -> dict:
    """The deck's samples with their figures, once all give the same merged result."""
    if len({each["fingerprint"] for each in samples}) != 1:
        sys.exit(f"{deck_id}: the samples do not all give the same result")
    figures = {side: {key: python_baseline.summary([each[key] for each in samples
                                                    if each["side"] == side and not each["warm_up"]])
                      for key in ("cpu_s", "wall_s", "own_peak_mib", "largest_process_peak_mib")} for side in SIDES}
    return {"deck": deck_id, "fingerprint": samples[0]["fingerprint"], "figures": figures, "samples": samples}


def show(result: dict) -> None:
    print(f"\n{result['deck']}:")
    for side, figures in result["figures"].items():
        loads = [each["loadavg_before"][0] for each in result["samples"]
                 if each["side"] == side and not each["warm_up"]]
        print(f"  {side}: one-minute load before a sample {min(loads):.1f} to {max(loads):.1f}; "
              + "; ".join(f"{key} {figure['median']:.2f} ({figure['min']:.2f} to {figure['max']:.2f})"
                          for key, figure in figures.items()), flush=True)


def main():
    parser = argparse.ArgumentParser(description="Time Python's goldfish as the export runs it")
    parser.add_argument("--decks", nargs="+", choices=DECKS, default=list(DECKS), metavar="ID")
    parser.add_argument("--games", type=python_baseline.positive, default=10_000, help="Games a deck (default: 10000)")
    parser.add_argument("--samples", type=python_baseline.positive, default=10,
                        help="Samples of each side, beside the warm-up (default: 10)")
    parser.add_argument("--json", type=Path, metavar="OUT", help="Also write every sample to this new file")
    parser.add_argument("--side", choices=SIDES, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.side:
        print(json.dumps(play_side(args.side, args.decks[0], args.games)))
        return
    with python_baseline.results_file(parser, args.json) as write:
        report = {"command": " ".join(["python", *sys.argv]),
                  "started": datetime.now(UTC).isoformat(timespec="seconds"),
                  "python": sys.version, "platform": platform.platform(), "cpu_count": os.cpu_count(),
                  "games": args.games, "samples": args.samples, "decks": []}
        for deck_id in args.decks:
            report["decks"].append(bench_deck(deck_id, args.games, args.samples))
            show(report["decks"][-1])
            write(report)


if __name__ == "__main__":
    main()
