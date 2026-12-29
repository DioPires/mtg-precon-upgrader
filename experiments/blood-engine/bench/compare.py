#!/usr/bin/env python3
"""Time the Blood port of the mana engine against the Python engine (plan step 5).

    uv run python experiments/blood-engine/bench/compare.py [--label LABEL] [--decks ID ...] [--games N] [--pairs N] [--json OUT]

Both sides play the exporter's 16 chunks and merge their records by chunk
index. Python's seeds are the exporter's. Blood shuffles by its own generator
from 16 seeds of its own, so the two merged records differ by sampling only.
The label is a binary of ``STAGES`` (adapter/run.py); one binary against another
is ``compare_stages.py``'s.

Figures, per deck
- loop, one core (wall): Python, the time inside the 16 ``run_chunk`` calls, one
  after another; Blood, the sum of the 16 ``loop_ns`` of one process.
- engine CPU, one core: Python, the CPU inside those calls; Blood, the CPU of
  its whole process, the JSON it reads and writes included.
- end to end, one core (wall, CPU): from the decklist and the card data in
  memory to the merged record in memory. Python: the chunks and ``merge_stats``.
  Blood: the request built and encoded, one process, the response decoded, and
  ``merge_stats``.
- parallel (wall, CPU): between the same two points, the exporter's
  ``run_parallel``, its pool's start included, and 16 Blood processes of one
  chunk each, with the worker cap of ``run_parallel``.

Each sample is a fresh process of this script (--side), which plays one side
once. The pairs alternate Python and Blood; the first pair of each kind is a
warm-up, kept in the raw samples and left out of the figures. CPU is user and
system time, of the side's process and of the children it has waited for.

Python must give one record at every sample, the baseline's at 100,000 games,
and Blood one record at every sample. A Blood sample whose figures miss Python's
by more than 4 standard errors (``sanity``) is void: its pair is left out of the
figures and the exit code is 1.

macOS only: the CPU's name is read through its ``sysctl``.
"""

import argparse
import json
import math
import os
import platform
import resource
import statistics
import subprocess
import sys
import time
from collections.abc import Callable
from datetime import datetime
from functools import partial
from pathlib import Path
from types import SimpleNamespace

import python_baseline

EXPERIMENT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT / "adapter"))     # for ``run``
BASELINE = EXPERIMENT / "bench" / "results" / "python_baseline_867d9008.json"
BLOOD_SEED = 20261228           # chunk i's seed is this plus i
MAXRSS_BYTES = 1 if sys.platform == "darwin" else 1024      # ru_maxrss: bytes on macOS, KiB on Linux
STANDARD_ERRORS = 4
LEAST_GAMES = 32                # 2 for each of the exporter's 16 chunks: each plays, and each has a sample variance

METHOD = {
    "units": "wall_s and cpu_s in seconds (cpu_s: user + system); every *_bytes in bytes",
    "driver_peak_bytes": "highest resident size of the side's own Python process, imports and card data included",
    "driver_peak_before_bytes": "the same, read just before the timed part",
    "largest_child_peak_bytes": "highest resident size of the largest child waited for; 0 with no child",
    "children_peak_sum_bytes": "sum of the peaks of all Blood processes; an upper bound of what they held at once",
    "whole_process": "the side's process as its parent's wait4 reads it, imports and loading included; the peak is "
                     "the larger of its own and its children's",
    "python_over_blood": "Python's figure divided by Blood's, pair by pair, void pairs left out",
    "sanity": f"|difference| <= {STANDARD_ERRORS} * se; for a mean se = sqrt(v1/n1 + v2/n2), v the sample variance; "
              "for a proportion se = sqrt(p(1-p)(1/n1 + 1/n2)), p = (k1+k2)/(n1+n2)",
}


# --- One side, once, in a process of its own ---
# ``run`` and the thread pool are imported in functions and not at the top: the
# workers of ``run_parallel`` import this file, and the exporter's own do not pay
# for them.


def cpu_s() -> float:
    """This process's CPU time and that of the children it has waited for."""
    usages = [resource.getrusage(who) for who in (resource.RUSAGE_SELF, resource.RUSAGE_CHILDREN)]
    return sum(usage.ru_utime + usage.ru_stime for usage in usages)


def peak_bytes(usage) -> int:
    return usage.ru_maxrss * MAXRSS_BYTES


def watch_binaries(run) -> list[dict]:
    """What each process of the binary takes from here on, in the order they
    end. ``run`` starts them through ``subprocess.run``, which tells no
    resource usage: this process gives it one that does."""
    seen = []

    def watched_run(command, *, input, capture_output, encoding):
        request = input.encode(encoding)
        start = time.perf_counter()
        process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        with process.stdin as stdin, process.stdout as stdout, process.stderr as stderr:
            stdin.write(request)        # the binary reads all of it before it writes
            stdin.close()
            out, err = stdout.read(), stderr.read()
        _, status, usage = os.wait4(process.pid, 0)
        process.returncode = os.waitstatus_to_exitcode(status)
        seen.append({"wall_s": time.perf_counter() - start, "cpu_s": usage.ru_utime + usage.ru_stime,
                     "peak_bytes": peak_bytes(usage), "request_bytes": len(request),
                     "response_bytes": len(out)})
        return subprocess.CompletedProcess(command, process.returncode, out.decode(encoding), err.decode(encoding))
    run.subprocess = SimpleNamespace(run=watched_run)
    return seen


def peak_sum(binaries: list[dict]) -> int:
    return sum(each["peak_bytes"] for each in binaries)


def blood_chunks(run, games: int) -> list:
    return [run.wire.Chunk(games=size, deals=run.wire.Seeded(seed=BLOOD_SEED + i))
            for i, (_, size) in enumerate(run.seeded_chunks(games))]


def python_one_core(run, engine, decklist, metadata, games):
    loop = {"loop_s": 0.0, "loop_cpu_s": 0.0}

    def timed_chunk(args):
        wall, cpu = time.perf_counter(), time.process_time()
        record = engine.run_chunk(args)
        loop["loop_s"] += time.perf_counter() - wall
        loop["loop_cpu_s"] += time.process_time() - cpu
        return record
    sim = SimpleNamespace(_run_chunk=timed_chunk, merge_stats=engine.merge_stats)
    return python_baseline.run_single(run.exporter, sim, decklist, metadata, games), loop


def blood_one_core(run, engine, decklist, metadata, games, binary):
    binaries = watch_binaries(run)
    chunks, loop_ns = run.played(
        binary, run.wire.build_request(engine, decklist, metadata, blood_chunks(run, games), "chunk"))
    record = engine.merge_stats([record for [record] in chunks])
    return record, {"loop_s": sum(loop_ns) / 1e9, "binaries": binaries}


def python_parallel(run, engine, decklist, metadata, games):
    return run.exporter.run_parallel(engine.run_chunk, engine.merge_stats, decklist, metadata, games), {}


def blood_parallel(run, engine, decklist, metadata, games, binary):
    from concurrent.futures import ThreadPoolExecutor

    def play(chunk):
        [[record]], _ = run.played(binary, run.wire.build_request(engine, decklist, metadata, [chunk], "chunk"))
        return record
    binaries = watch_binaries(run)
    with ThreadPoolExecutor(min(run.exporter.MANA_SIM_CHUNKS, os.cpu_count() or 4)) as pool:    # run_parallel's cap
        records = list(pool.map(play, blood_chunks(run, games)))
    return engine.merge_stats(records), {"binaries": binaries}


SIDES = {side.__name__: side for side in (python_one_core, blood_one_core, python_parallel, blood_parallel)}


def outcomes(record: dict) -> dict:
    """The figures the sanity check reads: a mean, and counts of games. The
    games are those the record observed."""
    mana = record["mana_by_turn"][4]
    games = len(mana)
    found = {"mana_by_turn_4": {"n": games, "mean": statistics.fmean(mana), "variance": statistics.variance(mana)},
             "commander_by_turn_4": {"n": games, "count": record["commander_by_turn"][4]},
             "curve_out_games": {"n": games, "count": record["curve_out_games"]}}
    if "engine_ready_by_turn" in record:        # zada-hedron-grinder
        found["engine_ready_by_turn_4"] = {"n": games, "count": record["engine_ready_by_turn"][4]}
    return found


def play_side(side: str, deck_id: str, games: int, label: str) -> dict:
    import run
    play = SIDES[side]
    if side.startswith("blood"):
        play = partial(play, binary=run.binary_of(label))       # checked here, before the clocks
    engine, decklist, metadata = run.load(deck_id)
    before = peak_bytes(resource.getrusage(resource.RUSAGE_SELF))
    wall, cpu = time.perf_counter(), cpu_s()
    record, details = play(run, engine, decklist, metadata, games)
    wall, cpu = time.perf_counter() - wall, cpu_s() - cpu
    return {"wall_s": wall, "cpu_s": cpu, **details,
            "driver_peak_before_bytes": before,
            "driver_peak_bytes": peak_bytes(resource.getrusage(resource.RUSAGE_SELF)),
            "largest_child_peak_bytes": peak_bytes(resource.getrusage(resource.RUSAGE_CHILDREN)),
            "children_peak_sum_bytes": peak_sum(details.get("binaries", [])),
            "fingerprint": python_baseline.fingerprint(record), "outcomes": outcomes(record)}


# --- The comparison ---


def sample(side: str, deck_id: str, games: int, label: str) -> dict:
    """One side played by a fresh process of this script, Blood's by the
    label's binary."""
    load, start = os.getloadavg(), time.perf_counter()
    process = subprocess.Popen([sys.executable, __file__, "--side", side, "--decks", deck_id, "--games", str(games),
                                "--label", label], stdout=subprocess.PIPE)
    with process.stdout as stdout:
        out = stdout.read()
    _, status, usage = os.wait4(process.pid, 0)
    process.returncode = os.waitstatus_to_exitcode(status)
    if process.returncode:
        sys.exit(f"{deck_id}: {side} stopped with exit code {process.returncode}")
    return {"side": side, "loadavg_before": load, "loadavg_after": os.getloadavg(), **json.loads(out),
            "whole_process": {"wall_s": time.perf_counter() - start, "cpu_s": usage.ru_utime + usage.ru_stime,
                              "peak_bytes": peak_bytes(usage)}}


def sanity(python: dict, blood: dict) -> dict:
    """Each outcome's difference between two independent samples of games beside
    the most allowed (``METHOD``)."""
    checks = {}
    for key, ours in python.items():
        theirs = blood[key]
        if "mean" in ours:
            difference = theirs["mean"] - ours["mean"]
            error = math.sqrt(ours["variance"] / ours["n"] + theirs["variance"] / theirs["n"])
        else:
            difference = theirs["count"] / theirs["n"] - ours["count"] / ours["n"]
            pooled = (ours["count"] + theirs["count"]) / (ours["n"] + theirs["n"])
            error = math.sqrt(pooled * (1 - pooled) * (1 / ours["n"] + 1 / theirs["n"]))
        limit = STANDARD_ERRORS * error
        checks[key] = {"difference": difference, "limit": limit, "held": abs(difference) <= limit}
    return checks


def compared(pairs: list[tuple[dict, dict]], python_key: str, blood_key: str) -> dict:
    """Both sides' samples of one figure, and the ratio of each pair."""
    def read(found: dict, key: str) -> float:
        return found["binaries"][0][key.removeprefix("binary.")] if key.startswith("binary.") else found[key]
    python = [read(ours, python_key) for ours, _ in pairs]
    blood = [read(theirs, blood_key) for _, theirs in pairs]
    return {"python": python_baseline.summary(python), "blood": python_baseline.summary(blood),
            "python_over_blood": python_baseline.summary([ours / theirs for ours, theirs in zip(python, blood)])}


def figures_of(one_core: list[tuple[dict, dict]], parallel: list[tuple[dict, dict]]) -> dict:
    """The deck's figures off the pairs that hold; none of a kind whose every
    pair is void."""
    found = {}
    if one_core:
        alone = [blood["binaries"][0] for _, blood in one_core]
        found["loop_one_core"] = {"wall_s": compared(one_core, "loop_s", "loop_s")}
        found["engine_one_core"] = {"cpu_s": compared(one_core, "loop_cpu_s", "binary.cpu_s")}
        found["end_to_end_one_core"] = {key: compared(one_core, key, key) for key in ("wall_s", "cpu_s")}
        found["blood_process_one_core"] = {key: python_baseline.summary([each[key] for each in alone])
                                           for key in ("wall_s", "cpu_s", "peak_bytes")}
    if parallel:
        found["parallel"] = {key: compared(parallel, key, key) for key in ("wall_s", "cpu_s")}
    peaks = ("driver_peak_before_bytes", "driver_peak_bytes", "largest_child_peak_bytes", "children_peak_sum_bytes")
    found["peak_memory"] = {
        layout: {side: {key: python_baseline.summary([pair[place][key] for pair in pairs]) for key in peaks}
                 for place, side in enumerate(("python", "blood"))}
        for layout, pairs in (("one_core", one_core), ("parallel", parallel)) if pairs}
    return found


def bench_deck(deck_id: str, games: int, pairs: int, label: str) -> dict:
    baseline = json.loads(BASELINE.read_text())
    expected = {"python": None, "blood": None}
    if games == baseline["games"]:
        expected["python"] = next(each["fingerprint"] for each in baseline["decks"] if each["deck"] == deck_id)
    samples, held = [], {"one_core": [], "parallel": []}
    for layout, kept in held.items():
        for number in range(pairs + 1):
            pair = []
            for language in expected:
                played = sample(f"{language}_{layout}", deck_id, games, label)
                expected[language] = expected[language] or played["fingerprint"]
                if played["fingerprint"] != expected[language]:
                    sys.exit(f"{deck_id}: {played['side']} gave another record: {played['fingerprint']}, "
                             f"not {expected[language]}")
                played.update(pair=number, warm_up=number == 0)
                pair.append(played)
            python, blood = pair
            blood["sanity"] = sanity(python["outcomes"], blood["outcomes"])
            blood["void"] = [key for key, check in blood["sanity"].items() if not check["held"]]
            samples += pair
            if number and not blood["void"]:
                kept.append((python, blood))
    return {"deck": deck_id, "fingerprints": expected,
            "void_samples": sum(bool(each.get("void")) for each in samples),
            "figures": figures_of(**held), "samples": samples}


def show(result: dict) -> None:
    print(f"\n{result['deck']}: {result['void_samples']} void samples")
    for name, figure in result["figures"].items():
        for key, timing in figure.items():
            if name == "peak_memory":
                for side, peaks in timing.items():
                    print(f"  {name} {key} {side}: " + ", ".join(
                        f"{each} {peak['median'] / 2**20:.1f} MiB" for each, peak in peaks.items()))
            elif "python" in timing:
                ratio = timing["python_over_blood"]
                print(f"  {name} {key}: " + ", ".join(
                    f"{side} median {timing[side]['median']:.3f} min {timing[side]['min']:.3f}"
                    for side in ("python", "blood"))
                    + f"; ratio min {ratio['min']:.2f} median {ratio['median']:.2f} max {ratio['max']:.2f}")
            else:
                print(f"  {name} {key}: median {timing['median']:.3f} min {timing['min']:.3f}")
    sys.stdout.flush()


def printed(*command: str) -> str:
    return subprocess.run(command, capture_output=True, text=True, check=True).stdout.strip()


def timestamp() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def binaries(labels: list[str]) -> dict[str, dict]:
    """The labels' binaries as ``STAGES`` records them. The run stops at one that
    is not built or is another."""
    import run
    for label in labels:
        if fault := run.fault(label):
            sys.exit(fault)
    return {label: {"commit": run.STAGES[label].commit, "flags": run.STAGES[label].flags,
                    "sha1": run.STAGES[label].sha1} for label in labels}


def machine() -> dict:
    return {"started": timestamp(), "python": sys.version,
            "blood": printed(str(Path.home() / ".blood" / "bin" / "blood"), "--version"),
            "platform": platform.platform(), "cpu": printed("sysctl", "-n", "machdep.cpu.brand_string"),
            "cpu_count": os.cpu_count()}


def bench_decks(report: dict, deck_ids: list[str], labels: list[str], play: Callable[[str], dict],
                show: Callable[[dict], None], write: Callable[[dict], None]) -> None:
    """Each deck's result printed, and the report written with it once the
    binaries are seen to be the same as before."""
    import run
    for key, value in report.items():
        if key != "method":
            print(f"{key}: {value}")
    report["decks"] = []
    for deck_id in deck_ids:
        result = play(deck_id)
        for label in labels:
            if fault := run.fault(label):
                sys.exit(f"{deck_id}: the binary changed during the run, and its samples are not written: {fault}")
        report["decks"].append(result)
        report["ended"] = timestamp()
        show(result)
        write(report)


def games_argument(text: str) -> int:
    number = int(text)
    if number < LEAST_GAMES:
        raise argparse.ArgumentTypeError(f"must be {LEAST_GAMES} or more: 2 games for each of the 16 chunks")
    return number


def bench(args: argparse.Namespace, write: Callable[[dict], None]) -> None:
    report = {**machine(), "binaries": binaries([args.label]), "games": args.games, "pairs": args.pairs,
              "method": METHOD}
    bench_decks(report, args.decks, [args.label],
                lambda deck_id: bench_deck(deck_id, args.games, args.pairs, args.label), show, write)
    if args.json:
        print(f"\nWritten: {args.json}")
    voided = {each["deck"]: each["void_samples"] for each in report["decks"] if each["void_samples"]}
    if voided:
        sys.exit(f"void samples, whose timing does not count: {voided}")


def main():
    import run
    parser = argparse.ArgumentParser(description="Time the Blood port of the mana engine against the Python engine")
    parser.add_argument("--decks", nargs="+", choices=python_baseline.DECKS, default=python_baseline.DECKS,
                        metavar="ID", help="Decks to time (default: all three)")
    parser.add_argument("--label", choices=run.STAGES, default=run.STAGE_1,
                        help=f"The Blood binary to time (default: {run.STAGE_1})")
    parser.add_argument("--games", type=games_argument, default=100_000,
                        help=f"Games a run, {LEAST_GAMES} or more (default: 100000)")
    parser.add_argument("--pairs", type=python_baseline.positive, default=7, help="Timed pairs (default: 7)")
    parser.add_argument("--json", type=Path, metavar="OUT",
                        help="Also write every sample to this new file")
    parser.add_argument("--side", choices=SIDES, help="Internal: play one side of one deck once and print its sample")
    args = parser.parse_args()
    if args.side:
        print(json.dumps(play_side(args.side, args.decks[0], args.games, args.label)))
        return
    with python_baseline.results_file(parser, args.json) as write:
        bench(args, write)


if __name__ == "__main__":
    main()
