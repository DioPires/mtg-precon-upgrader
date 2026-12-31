#!/usr/bin/env python3
"""Time the Blood port of the mana engine against the Python engine (plan step 5).

    uv run python experiments/blood-engine/bench/compare.py [--labels LABEL ...] [--decks ID ...] [--games N] [--pairs N] [--json OUT]

Both sides play the exporter's 16 chunks and merge their records by chunk
index. Python's seeds are the exporter's. Blood shuffles by its own generator
from 16 seeds of its own, so the two merged records differ by sampling only.
A label is a binary of ``STAGES`` (adapter/run.py). A run of several times each
against Python and against the first listed, off the same samples; whether one
change is a gain on the one before is ``compare_stages.py``'s to say.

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
- one process (wall, CPU), for the labels that play on several threads: the
  same ``run_parallel`` beside one Blood process that plays the 16 chunks on as
  many threads as that cap allows.

A Blood process plays on one thread everywhere else (``THREADS``).

Each sample is a fresh process of this script (--side), which plays one side
once. In a group, Python and each label play once, in an order that changes from
group to group (``schedule``). The groups are a multiple of twice the sides, so
that each side is equally often at each position and directly after each other
side. Group 0 of each layout is a warm-up, kept in the raw samples and left out
of the figures. CPU is user and system time, of the side's process and of the
children it has waited for.

Python must give one merged record at every sample, the baseline's at 100,000
games, and Blood the same 16 records, chunk by chunk, at every sample, whatever
the label. A Blood sample whose figures miss Python's by more than 4 standard
errors (``sanity``) is void: its group is left out of the figures, for every
side, and the exit code is 1.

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
from collections.abc import Callable, Iterable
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
PYTHON = "python"               # Python's side, beside the labels
PEAKS = ("driver_peak_before_bytes", "driver_peak_bytes", "largest_child_peak_bytes", "children_peak_sum_bytes")
CHUNKS = 16                     # the exporter's MANA_SIM_CHUNKS, which ``play_side`` holds it against
WORKERS = min(CHUNKS, os.cpu_count() or 4)      # run_parallel's cap
# The sides of each layout, Python's and Blood's.
LAYOUTS = {"one_core": ("python_one_core", "blood_one_core"), "parallel": ("python_parallel", "blood_parallel"),
           "one_process": ("python_parallel", "blood_one_process")}
THREADS = {"one_core": 1, "parallel": 1, "one_process": WORKERS}        # of each Blood process
LEAST_GAMES = 32                # 2 for each of the exporter's 16 chunks: each plays, and each has a sample variance

METHOD = {
    "units": "wall_s and cpu_s in seconds (cpu_s: user + system); every *_bytes in bytes",
    "driver_peak_bytes": "highest resident size of the side's own Python process, imports and card data included, "
                         "read before its records are fingerprinted",
    "driver_peak_before_bytes": "the same, read just before the timed part",
    "largest_child_peak_bytes": "highest resident size of the largest child waited for; 0 with no child",
    "children_peak_sum_bytes": "sum of the peaks of all Blood processes; an upper bound of what they held at once",
    "whole_process": "the side's process as its parent's wait4 reads it, imports and loading included; the peak is "
                     "the larger of its own and its children's. All three include the fingerprint of the records, "
                     "and no figure of the comparison uses them",
    "fingerprint": "sha256: of Python's merged record; of a Blood sample's 16 records in the chunks' order, before "
                   "they are merged, as compare_stages.py's records_sha256",
    "pair, position": "a sample's group, in which each side plays once, and its place in it, the first 1",
    "threads": "per layout, of each Blood process: BLOOD_THREADS",
    "positions": "per layout and side, how many of the groups in the figures had it 1st, 2nd and so on",
    "python_over_blood": "Python's figure divided by the label's, group by group, void groups left out",
    "against_first": "the first label's figure divided by this label's, off the same groups; engine_one_core: the CPU "
                     "of both binaries",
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


def watched(command: list, request: bytes, env: dict[str, str],
            last: Callable[[int], int] | None = None) -> tuple[subprocess.CompletedProcess, dict]:
    """One process of a binary: what it wrote, in bytes, and what it took; with
    ``last``, also what that tells of the process at its end."""
    start = time.perf_counter()
    process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
    with process.stdin as stdin, process.stdout as stdout, process.stderr as stderr:
        stdin.write(request)        # the binary reads all of it before it writes
        stdin.close()
        out, err = stdout.read(), stderr.read()
    at_its_end = {"at_its_end": last(process.pid)} if last else {}
    _, status, usage = os.wait4(process.pid, 0)
    process.returncode = os.waitstatus_to_exitcode(status)
    return (subprocess.CompletedProcess(command, process.returncode, out, err),
            {"wall_s": time.perf_counter() - start, "cpu_s": usage.ru_utime + usage.ru_stime,
             "peak_bytes": peak_bytes(usage), "request_bytes": len(request), "response_bytes": len(out), **at_its_end})


def watch_binaries(run) -> list[dict]:
    """What each process of the binary takes from here on, in the order they
    end. ``run`` starts them through ``subprocess.run``, which tells no
    resource usage: this process gives it one that does."""
    seen = []

    def watched_run(command, *, input, capture_output, encoding, env):
        done, took = watched(command, input.encode(encoding), env)
        seen.append(took)
        return subprocess.CompletedProcess(command, done.returncode, done.stdout.decode(encoding),
                                           done.stderr.decode(encoding))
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


def blood_one_core(run, engine, decklist, metadata, games, binary, threads=THREADS["one_core"]):
    binaries = watch_binaries(run)
    chunks, loop_ns = run.played(
        binary, run.wire.build_request(engine, decklist, metadata, blood_chunks(run, games), "chunk"), threads)
    record = engine.merge_stats([record for [record] in chunks])
    return record, {"loop_s": sum(loop_ns) / 1e9, "binaries": binaries, "chunks": chunks}


def python_parallel(run, engine, decklist, metadata, games):
    return run.exporter.run_parallel(engine.run_chunk, engine.merge_stats, decklist, metadata, games), {}


def blood_parallel(run, engine, decklist, metadata, games, binary):
    from concurrent.futures import ThreadPoolExecutor

    def play(chunk):
        [records], _ = run.played(binary, run.wire.build_request(engine, decklist, metadata, [chunk], "chunk"),
                                  THREADS["parallel"])
        return records
    binaries = watch_binaries(run)
    with ThreadPoolExecutor(WORKERS) as pool:
        chunks = list(pool.map(play, blood_chunks(run, games)))
    return engine.merge_stats([record for [record] in chunks]), {"binaries": binaries, "chunks": chunks}


def blood_one_process(run, engine, decklist, metadata, games, binary):
    record, details = blood_one_core(run, engine, decklist, metadata, games, binary, THREADS["one_process"])
    del details["loop_s"]       # its chunks overlap: their loops add up to no time that passed
    return record, details


SIDES = {side.__name__: side for side in (python_one_core, blood_one_core, python_parallel, blood_parallel,
                                          blood_one_process)}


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
    assert run.exporter.MANA_SIM_CHUNKS == CHUNKS
    play = SIDES[side]
    if side.startswith("blood"):
        # Checked here, before the clocks.
        play = partial(play, binary=run.binary_of(label, THREADS[side.removeprefix("blood_")]))
    engine, decklist, metadata = run.load(deck_id)
    before = peak_bytes(resource.getrusage(resource.RUSAGE_SELF))
    wall, cpu = time.perf_counter(), cpu_s()
    record, details = play(run, engine, decklist, metadata, games)
    wall, cpu = time.perf_counter() - wall, cpu_s() - cpu
    # Blood's records before the merge, in which two chunks' differences can cancel.
    # Fingerprinted below, once the peaks are read: its JSON text is no part of them.
    records = details.pop("chunks", record)
    return {"wall_s": wall, "cpu_s": cpu, **details,
            "driver_peak_before_bytes": before,
            "driver_peak_bytes": peak_bytes(resource.getrusage(resource.RUSAGE_SELF)),
            "largest_child_peak_bytes": peak_bytes(resource.getrusage(resource.RUSAGE_CHILDREN)),
            "children_peak_sum_bytes": peak_sum(details.get("binaries", [])),
            "fingerprint": python_baseline.fingerprint(records), "outcomes": outcomes(record)}


# --- The comparison ---


def sample(side: str, deck_id: str, games: int, label: str) -> dict:
    """One side played by a fresh process of this script, Blood's by the
    label's binary."""
    binary = [] if label == PYTHON else ["--labels", label]
    load, start = os.getloadavg(), time.perf_counter()
    process = subprocess.Popen([sys.executable, __file__, "--side", side, "--decks", deck_id, "--games", str(games),
                                *binary], stdout=subprocess.PIPE)
    with process.stdout as stdout:
        out = stdout.read()
    _, status, usage = os.wait4(process.pid, 0)
    process.returncode = os.waitstatus_to_exitcode(status)
    if process.returncode:
        sys.exit(f"{deck_id}: {side} ({label}) stopped with exit code {process.returncode}")
    return {"side": side, "label": label, "loadavg_before": load, "loadavg_after": os.getloadavg(), **json.loads(out),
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


def read(found: dict, key: str) -> float:
    return found["binaries"][0][key.removeprefix("binary.")] if key.startswith("binary.") else found[key]


def ratio(pairs: list[tuple[dict, dict]], key: str, other_key: str) -> dict:
    """The first sample's figure over the other's, pair by pair."""
    return python_baseline.summary([read(first, key) / read(other, other_key) for first, other in pairs])


def compared(pairs: list[tuple[dict, dict]], python_key: str, blood_key: str) -> dict:
    """Both sides' samples of one figure, and the ratio of each pair."""
    return {"python": python_baseline.summary([read(python, python_key) for python, _ in pairs]),
            "blood": python_baseline.summary([read(blood, blood_key) for _, blood in pairs]),
            "python_over_blood": ratio(pairs, python_key, blood_key)}


def figures_of(one_core: list[tuple[dict, dict]], parallel: list[tuple[dict, dict]],
               one_process: list[tuple[dict, dict]] = ()) -> dict:
    """One label's figures on the deck, off Python's sample and its own in each
    group that holds; none of a layout whose every group is void."""
    found = {}
    if one_core:
        alone = [blood["binaries"][0] for _, blood in one_core]
        found["loop_one_core"] = {"wall_s": compared(one_core, "loop_s", "loop_s")}
        found["engine_one_core"] = {"cpu_s": compared(one_core, "loop_cpu_s", "binary.cpu_s")}
        found["end_to_end_one_core"] = {key: compared(one_core, key, key) for key in ("wall_s", "cpu_s")}
        found["blood_process_one_core"] = {key: python_baseline.summary([each[key] for each in alone])
                                           for key in ("wall_s", "cpu_s", "peak_bytes")}
    for layout, pairs in (("parallel", parallel), ("one_process", one_process)):
        if pairs:
            found[layout] = {key: compared(pairs, key, key) for key in ("wall_s", "cpu_s")}
    found["peak_memory"] = {
        layout: {side: {key: python_baseline.summary([pair[place][key] for pair in pairs]) for key in PEAKS}
                 for place, side in enumerate(("python", "blood"))}
        for layout, pairs in (("one_core", one_core), ("parallel", parallel), ("one_process", one_process)) if pairs}
    return found


def against_first(one_core: list[tuple[dict, dict]], parallel: list[tuple[dict, dict]]) -> dict:
    """The ratios of the same figures, the first label's over another's, off
    their samples in each group that holds."""
    found = {}
    if one_core:
        found["loop_one_core"] = {"wall_s": ratio(one_core, "loop_s", "loop_s")}
        found["engine_one_core"] = {"cpu_s": ratio(one_core, "binary.cpu_s", "binary.cpu_s")}
        found["end_to_end_one_core"] = {key: ratio(one_core, key, key) for key in ("wall_s", "cpu_s")}
        found["peak_memory_one_core"] = {key: ratio(one_core, key, key) for key in PEAKS}
    if parallel:
        found["parallel"] = {key: ratio(parallel, key, key) for key in ("wall_s", "cpu_s")}
        found["peak_memory_parallel"] = {key: ratio(parallel, key, key) for key in PEAKS}
    return found


def schedule(sides: list[str], number: int) -> list[str]:
    """The sides in the order in which they play in the group of this number: a
    Williams design. The first row takes the sides 0, 1, k-1, 2, k-2 and so on of
    the k there are, and each group's moves every side on by one. For an odd k
    every second k groups run backwards. So any 2 * k groups in a row have each
    side twice at each position, and twice directly after each other side."""
    k = len(sides)
    first = [0, *(each for step in range(1, k // 2 + 1) for each in dict.fromkeys((step, k - step)))]
    row = [sides[(each + number) % k] for each in first]
    return row[::-1] if k % 2 and number // k % 2 else row


def results_of(groups: dict[str, list[dict]], labels: list[str]) -> dict:
    """What a deck's groups of each layout, samples by side, say: off all but the
    first, the warm-up, and those with a void sample, whichever label's. A layout's
    groups hold the labels that play in it."""
    held = {layout: [group for group in played[1:] if not any(each.get("void") for each in group.values())]
            for layout, played in groups.items()}

    def beside(first: str, other: str, layouts: Iterable[str]) -> dict[str, list[tuple[dict, dict]]]:
        return {layout: [(group[first], group[other]) for group in held[layout] if other in group]
                for layout in layouts}
    return {"positions": {layout: {side: [sum(group[side]["position"] == place for group in held[layout])
                                          for place in range(1, len(played[0]) + 1)]
                                   for side in (PYTHON, *labels) if side in played[0]}
                          for layout, played in groups.items()},
            "figures": {label: figures_of(**beside(PYTHON, label, held)) for label in labels},
            "against_first": {label: against_first(**beside(labels[0], label, ("one_core", "parallel")))
                              for label in labels[1:]}}


def sides_of(labels: list[str]) -> dict[str, list[str]]:
    """Who plays in each layout: Python and every label, and in the last only the
    labels that play on several threads. None of those: no such layout."""
    import run
    playing = {layout: [label for label in labels if THREADS[layout] == 1 or run.STAGES[label].threaded]
               for layout in LAYOUTS}
    return {layout: [PYTHON, *those] for layout, those in playing.items() if those}


def bench_deck(deck_id: str, games: int, pairs: int, labels: list[str]) -> dict:
    baseline = json.loads(BASELINE.read_text())
    expected = {"python": None, "blood": None}
    if games == baseline["games"]:
        expected["python"] = next(each["fingerprint"] for each in baseline["decks"] if each["deck"] == deck_id)
    sides = sides_of(labels)
    samples, groups = [], {layout: [] for layout in sides}
    for layout in groups:
        for number in range(pairs + 1):
            group = {}
            for position, label in enumerate(schedule(sides[layout], number), 1):
                language = "python" if label == PYTHON else "blood"
                played = sample(LAYOUTS[layout][language == "blood"], deck_id, games, label)
                expected[language] = expected[language] or played["fingerprint"]
                if played["fingerprint"] != expected[language]:
                    sys.exit(f"{deck_id}: {played['side']} ({label}) gave another record: {played['fingerprint']}, "
                             f"not {expected[language]}")
                played.update(pair=number, position=position, warm_up=number == 0)
                group[label] = played
            for blood in (group[label] for label in labels if label in group):
                blood["sanity"] = sanity(group[PYTHON]["outcomes"], blood["outcomes"])
                blood["void"] = [key for key, check in blood["sanity"].items() if not check["held"]]
            samples += group.values()
            groups[layout].append(group)
    return {"deck": deck_id, "fingerprints": expected,
            "void_samples": sum(bool(each.get("void")) for each in samples),
            **results_of(groups, labels), "samples": samples}


def show(result: dict) -> None:
    print(f"\n{result['deck']}: {result['void_samples']} void samples")
    for layout, counts in result["positions"].items():
        print(f"  {layout}, groups with each side 1st, 2nd and so on: "
              + ", ".join(f"{side} {'/'.join(map(str, places))}" for side, places in counts.items()))
    for label, figures in result["figures"].items():
        for name, figure in figures.items():
            for key, timing in figure.items():
                if name == "peak_memory":
                    for side, peaks in timing.items():
                        print(f"  {label}: {name} {key} {side}: " + ", ".join(
                            f"{each} {peak['median'] / 2**20:.1f} MiB" for each, peak in peaks.items()))
                elif "python" in timing:
                    print(f"  {label}: {name} {key}: " + ", ".join(
                        f"{side} median {timing[side]['median']:.3f} min {timing[side]['min']:.3f}"
                        for side in ("python", "blood")) + f"; {spread(timing['python_over_blood'])}")
                else:
                    print(f"  {label}: {name} {key}: median {timing['median']:.3f} min {timing['min']:.3f}")
    for label, figures in result["against_first"].items():
        for name, figure in figures.items():
            for key, found in figure.items():
                print(f"  {next(iter(result['figures']))} over {label}: {name} {key}: {spread(found)}")
    sys.stdout.flush()


def spread(ratio: dict) -> str:
    return f"ratio min {ratio['min']:.2f} median {ratio['median']:.2f} max {ratio['max']:.2f}"


def printed(*command: str) -> str:
    return subprocess.run(command, capture_output=True, text=True, check=True).stdout.strip()


def timestamp() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def binaries(labels: list[str], stages: dict | None = None) -> dict[str, dict]:
    """The labels' binaries as ``stages`` records them, ``run.STAGES`` where it is
    not given. The run stops at one that is not built or is another."""
    import run
    stages = stages or run.STAGES
    for label in labels:
        if fault := run.fault(label, stages):
            sys.exit(fault)
    return {label: {"commit": stages[label].commit, "flags": stages[label].flags, "sha1": stages[label].sha1}
            for label in labels}


def machine() -> dict:
    return {"started": timestamp(), "python": sys.version,
            "blood": printed(str(Path.home() / ".blood" / "bin" / "blood"), "--version"),
            "platform": platform.platform(), "cpu": printed("sysctl", "-n", "machdep.cpu.brand_string"),
            "cpu_count": os.cpu_count(), "cores": cores()}


def cores() -> dict[str, int]:
    """The machine's cores of each kind, the fastest first, under macOS's name."""
    levels = [f"hw.perflevel{level}" for level in range(int(printed("sysctl", "-n", "hw.nperflevels")))]
    return {printed("sysctl", "-n", f"{level}.name"): int(printed("sysctl", "-n", f"{level}.physicalcpu"))
            for level in levels}


def bench_decks(report: dict, deck_ids: list[str], labels: list[str], play: Callable[[str], dict],
                show: Callable[[dict], None], write: Callable[[dict], None], stages: dict | None = None) -> None:
    """Each deck's result printed, and the report written with it once the
    binaries are seen to be the same as before (``binaries``)."""
    import run
    for key, value in report.items():
        if key != "method":
            print(f"{key}: {value}")
    report["decks"] = []
    for deck_id in deck_ids:
        result = play(deck_id)
        for label in labels:
            if fault := run.fault(label, stages or run.STAGES):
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
    report = {**machine(), "binaries": binaries(args.labels), "games": args.games, "pairs": args.pairs,
              "threads": {layout: THREADS[layout] for layout in sides_of(args.labels)}, "method": METHOD}
    bench_decks(report, args.decks, args.labels,
                lambda deck_id: bench_deck(deck_id, args.games, args.pairs, args.labels), show, write)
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
    parser.add_argument("--labels", nargs="+", action="extend", choices=run.STAGES, metavar="LABEL",
                        help="The Blood binaries to time, each against Python and against the first: of "
                             f"{', '.join(run.STAGES)} (default: {run.STAGE_1})")
    parser.add_argument("--games", type=games_argument, default=100_000,
                        help=f"Games a run, {LEAST_GAMES} or more (default: 100000)")
    parser.add_argument("--pairs", type=python_baseline.positive,
                        help="Timed groups, in each of which Python and every label play once: a multiple, for "
                             "each layout, of twice its sides, Python one of them (default: the least that is)")
    parser.add_argument("--json", type=Path, metavar="OUT",
                        help="Also write every sample to this new file")
    parser.add_argument("--side", choices=SIDES, help="Internal: play one side of one deck once and print its sample")
    args = parser.parse_args()
    args.labels = args.labels or [run.STAGE_1]
    if len(set(args.labels)) < len(args.labels):
        parser.error("argument --labels: a label is there twice")
    if args.side and len(args.labels) > 1:
        parser.error("argument --side: one label, not more")
    # The least that has each side equally often at each position, in each layout.
    balanced = math.lcm(*(2 * len(sides) for sides in sides_of(args.labels).values()))
    args.pairs = args.pairs or balanced
    if args.pairs % balanced:
        parser.error(f"argument --pairs: must be a multiple of {balanced}, the least that is a multiple of twice the "
                     "sides of each layout, so that each is equally often at each position and after each other")
    if args.side:
        print(json.dumps(play_side(args.side, args.decks[0], args.games, args.labels[0])))
        return
    with python_baseline.results_file(parser, args.json) as write:
        bench(args, write)


if __name__ == "__main__":
    main()
