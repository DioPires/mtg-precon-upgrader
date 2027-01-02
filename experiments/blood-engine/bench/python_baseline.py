#!/usr/bin/env python3
"""Time the Python mana engine (scripts/mana_engine_lib.py) as the exporter runs it.

    uv run python experiments/blood-engine/bench/python_baseline.py [--deck ID] [--games N] [--reps N] [--json OUT]

Per deck, after one discarded warm-up of each:
- single: the exporter's seeded chunks one after another in this process, and
  the merge; wall and CPU time.
- parallel: the exporter's own run_parallel, its pool's start-up included;
  wall time.
Imports and data loading are timed apart. Every run of a deck, warm-ups and
parallel runs included, must give the same merged record, or the script stops.
"""

import argparse
import hashlib
import importlib
import json
import os
import platform
import statistics
import sys
import tempfile
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

DECKS = ("anvil-chorus", "zada-hedron-grinder", "broodfire-hatchery")


def positive(text: str) -> int:
    number = int(text)
    if number < 1:
        raise argparse.ArgumentTypeError("must be 1 or more")
    return number


@contextmanager
def results_file(parser: argparse.ArgumentParser, path: Path | None) -> Iterator[Callable[[dict], None]]:
    """What writes a run's report to ``path``, or nowhere without one. The file
    is made here, before the run measures, so a path that is there already, a
    run's that is still on among them, is refused at the start. The report can
    be written again as it grows, each time whole to a file beside ``path`` that
    then takes its place: a write that fails leaves the report before it. A run
    that stops before its first leaves no file."""
    if path is None:
        yield lambda report: None
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        path.touch(exist_ok=False)
    except FileExistsError:
        parser.error(f"argument --json: {path} is there already, and a results file is never overwritten: "
                     "give the run a name of its own")

    def write(report: dict) -> None:
        # A new file at a name nothing has: what stands beside ``path`` stays.
        file = tempfile.NamedTemporaryFile("w", dir=path.parent, prefix=f"{path.name}.", suffix=".part", delete=False)
        try:
            with file:
                file.write(json.dumps(report, indent=1) + "\n")
                file.flush()
                os.fchmod(file.fileno(), path.stat().st_mode)       # made readable by its owner alone
                os.fsync(file.fileno())
            os.replace(file.name, path)
        except BaseException:
            Path(file.name).unlink(missing_ok=True)
            raise
    try:
        yield write
    finally:
        if path.stat().st_size == 0:
            path.unlink()


def deck_data(deck_id: str) -> dict:
    """The deck's file."""
    with open(PROJECT_ROOT / "data" / "commanders" / deck_id / "deck.json") as f:
        return json.load(f)


def load(exporter, sim, deck_id: str) -> tuple[list[str], dict]:
    """The decklist and card data, read and checked as the exporter does."""
    with open(exporter.METADATA_FILE) as f:
        metadata = json.load(f)
    deck = deck_data(deck_id)
    decklist = sim.build_decklist(deck)
    exporter.check_type_lines(decklist, deck["commander"], metadata)
    return decklist, metadata


def run_single(exporter, sim, decklist: list[str], metadata: dict, games: int) -> dict:
    """exporter.run_parallel without its pool: same chunk sizes, seeds and order."""
    base, remainder = divmod(games, exporter.MANA_SIM_CHUNKS)
    sizes = [base + (i < remainder) for i in range(exporter.MANA_SIM_CHUNKS)]
    return sim.merge_stats([
        exporter._run_seeded_chunk((sim._run_chunk, exporter.MANA_SIM_SEED + i, decklist, metadata, size))
        for i, size in enumerate(sizes) if size > 0])


def fingerprint(record: dict) -> str:
    """sha256 of the record as compact JSON. Keys are sorted before they become
    strings, so turns stand in number order (1, 2, ... 10)."""
    return hashlib.sha256(json.dumps(record, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def summary(samples: list[float]) -> dict:
    return {"median": statistics.median(samples), "min": min(samples), "max": max(samples), "samples": samples}


def bench_deck(exporter, deck_id: str, games: int, reps: int) -> dict:
    sim = importlib.import_module(f"mana_simulation_{deck_id.replace('-', '_')}")
    start = time.perf_counter()
    decklist, metadata = load(exporter, sim, deck_id)
    load_s = time.perf_counter() - start

    load_before = os.getloadavg()
    times = {"single_wall_s": [], "single_cpu_s": [], "parallel_wall_s": []}
    expected = figures = None
    for mode in ("single", "parallel"):
        for rep in range(reps + 1):
            wall, cpu = time.perf_counter(), time.process_time()
            if mode == "single":
                record = run_single(exporter, sim, decklist, metadata, games)
            else:
                record = exporter.run_parallel(sim._run_chunk, sim.merge_stats, decklist, metadata, games)
            wall, cpu = time.perf_counter() - wall, time.process_time() - cpu

            found = fingerprint(record)
            if expected is None:
                expected = found
                figures = {
                    "mean_mana_turn_4": statistics.mean(record["mana_by_turn"][4]),
                    "commander_by_turn_4": record["commander_by_turn"][4],
                    "curve_out_games": record["curve_out_games"],
                }
            elif found != expected:
                sys.exit(f"{deck_id}: {mode} run {rep} gave another record: {found}, not {expected}")
            if rep == 0:
                continue                     # the warm-up
            times[f"{mode}_wall_s"].append(wall)
            if mode == "single":
                times["single_cpu_s"].append(cpu)

    timings = {key: summary(samples) for key, samples in times.items()}
    return {
        "deck": deck_id,
        "load_s": load_s,
        "loadavg_before": load_before,
        "loadavg_after": os.getloadavg(),
        **timings,
        "single_games_per_wall_s": games / timings["single_wall_s"]["median"],
        "single_games_per_cpu_s": games / timings["single_cpu_s"]["median"],
        "fingerprint": expected,
        "figures": figures,
    }


def show(result: dict) -> None:
    print(f"\n{result['deck']}")
    print(f"  data loading: {result['load_s']:.3f} s")
    for when in ("before", "after"):
        print(f"  load average {when}: " + " ".join(f"{load:.2f}" for load in result[f"loadavg_{when}"]))
    for key in ("single_wall_s", "single_cpu_s", "parallel_wall_s"):
        timing = result[key]
        print(f"  {key}: median {timing['median']:.3f}, min {timing['min']:.3f}, max {timing['max']:.3f}  ["
              + ", ".join(f"{sample:.3f}" for sample in timing["samples"]) + "]")
    print(f"  single: {result['single_games_per_wall_s']:.0f} games per wall second, "
          f"{result['single_games_per_cpu_s']:.0f} per CPU second")
    print(f"  fingerprint: {result['fingerprint']}")
    print("  " + ", ".join(f"{key} {value}" for key, value in result["figures"].items()), flush=True)


def bench(args: argparse.Namespace, write: Callable[[dict], None]) -> None:
    # Imports the engine and every deck's mana module.
    start = time.perf_counter()
    import export_simulation_results as exporter
    import_s = time.perf_counter() - start

    report = {
        "python": sys.version,
        "platform": platform.platform(),
        "cpu_count": os.cpu_count(),
        "games": args.games,
        "reps": args.reps,
        "chunks": exporter.MANA_SIM_CHUNKS,
        "parallel_workers": min(exporter.MANA_SIM_CHUNKS, os.cpu_count() or 4),
        "exporter_import_s": import_s,
        "decks": [],
    }
    for key, value in report.items():
        if key != "decks":
            print(f"{key}: {value}")
    for deck_id in args.deck or DECKS:
        result = bench_deck(exporter, deck_id, args.games, args.reps)
        show(result)
        report["decks"].append(result)

    if args.json:
        write(report)
        print(f"\nWritten: {args.json}")


def main():
    parser = argparse.ArgumentParser(description="Time the Python mana engine as the exporter runs it")
    parser.add_argument("--deck", action="append", choices=DECKS, help="Deck to time; repeatable (default: all three)")
    parser.add_argument("--games", type=positive, default=100_000, help="Games a run (default: 100000)")
    parser.add_argument("--reps", type=positive, default=5, help="Timed runs of each kind (default: 5)")
    parser.add_argument("--json", type=Path, metavar="OUT", help="Also write every sample to this new file")
    args = parser.parse_args()
    with results_file(parser, args.json) as write:
        bench(args, write)


if __name__ == "__main__":
    main()
