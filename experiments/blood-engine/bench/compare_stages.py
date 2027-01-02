#!/usr/bin/env python3
"""Time one Blood binary against another: the change before against the change
now, beside a control.

    uv run python experiments/blood-engine/bench/compare_stages.py --before LABEL --now LABEL [--decks ID ...] [--games N] [--pairs N] [--json OUT]

A label is a binary of ``STAGES`` (adapter/run.py). A sample is one fresh process
of the binary that plays the benchmark's request (``compare.blood_chunks``: the
exporter's 16 chunks, seeded) under ``/usr/bin/time -l``, on one thread. The
request is encoded once a deck, before the first sample, and each answer is held
against the contract (``run.decoded``) outside the timed part.

Each number has two pairs: the change, ``before`` and ``now``, and the control,
``before`` and the same binary again. Four numbers in a row hold every order
once (``schedule``): which pair runs first, and which side in both. Number 0 is a
warm-up, kept in the raw samples and left out of the figures.

The ratio of a pair is the other side's figure over ``before``'s. A deck's
figure is the median of its ratios with a 95% interval (``interval``: bootstrap
over the pairs). The verdict on a deck (``verdict``) sets the change's interval
beside the control's, for cycles, which decide, and for CPU time; under 20 pairs
there is none. The other measures are given without one.

Every answer holds the same records, or the run stops. Answers of other bytes
are told, not refused: the contract gives an object's keys no order. macOS only:
``time -l`` gives cycles and instructions there.
"""

import argparse
import json
import math
import os
import random
import re
import resource
import signal
import statistics
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
from pathlib import Path

import compare
import python_baseline

TIME = "/usr/bin/time"
RESAMPLES = 10_000
RESAMPLING_SEED = 20261229
LEAST_PAIRS = 20                # for a verdict
TOO_FEW = "too few pairs"
TIMED = {"peak_bytes": "maximum resident set size", "instructions": "instructions retired",
         "cycles": "cycles elapsed"}            # ``time -l``'s names
MEASURES = ("cycles", "cpu_s", "wall_s", "peak_bytes", "instructions")
JUDGED = ("cycles", "cpu_s")    # the first decides
THREADS = 1                     # of every process: these are the figures of one core
KINDS = {"change": "now", "control": "again"}   # a pair's side beside ``before``

METHOD = {
    "cpu_s": "user + system time in seconds, off getrusage in microseconds (time -l prints hundredths): the binary's "
             "and that of time itself, a few milliseconds",
    "wall_s": "seconds from the start of time to its end, the request written and the answer read",
    "peak_bytes": "time -l's maximum resident set size of the binary, in bytes",
    "cycles, instructions": "time -l's cycles elapsed and instructions retired of the binary",
    "ratio": "now / before, and before again / before in the control, pair by pair",
    "interval": f"95%: the 2.5th and 97.5th percentiles of the medians of {RESAMPLES} resamples of the pairs' ratios, "
                f"drawn with replacement by random.Random({RESAMPLING_SEED})",
    "verdict": "gain: the change's interval lies wholly below the control's; loss: wholly above; else within the "
               f"noise; {TOO_FEW}: under {LEAST_PAIRS}",
}


def sample(label: str, request, text: str) -> tuple[dict, list]:
    """One process of the label's binary on ``request``, encoded in ``text``:
    what it took, and its records."""
    import run
    done, took = timed(label, run.binary_of(label), text)       # checked here, before the clocks
    chunks, _ = run.decoded(done.stdout, done.stderr, done.returncode, request)
    return took, chunks


def timed(label: str, binary: Path, text: str) -> tuple[subprocess.CompletedProcess, dict]:
    """One process of the label's binary on the request ``text``: what it wrote,
    not yet held against the contract, and what it took. Its answer's sha1 is of
    the bytes as it wrote them."""
    import run
    env = run.on_threads(THREADS)
    with tempfile.NamedTemporaryFile("r") as told:      # the binary's stderr stays its own
        load, cpu, wall = os.getloadavg(), children_cpu_s(), time.perf_counter()
        done = subprocess.run([TIME, "-l", "-o", told.name, binary], input=text.encode(), capture_output=True, env=env)
        answer = done.stdout
        done.stdout, done.stderr = answer.decode(), done.stderr.decode()
        wall, cpu = time.perf_counter() - wall, children_cpu_s() - cpu
        usage = told.read()
    return done, {
        "label": label, "loadavg_before": load, "loadavg_after": os.getloadavg(), "wall_s": wall, "cpu_s": cpu,
        **{key: int(re.search(rf"(\d+)  {name}$", usage, re.MULTILINE)[1]) for key, name in TIMED.items()},
        "answer_sha1": run.sha1(answer)}


def children_cpu_s() -> float:
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return usage.ru_utime + usage.ru_stime


def interval(ratios: list[float]) -> dict:
    """The median of ``ratios`` and its 95% interval (``METHOD``)."""
    generator = random.Random(RESAMPLING_SEED)
    medians = sorted(statistics.median(generator.choices(ratios, k=len(ratios))) for _ in range(RESAMPLES))
    tail = math.floor(0.025 * RESAMPLES)
    return {"median": statistics.median(ratios), "low": medians[tail], "high": medians[-1 - tail]}


def verdict(change: dict, control: dict, pairs: int) -> str:
    """What the change's interval says beside the control's, each off so many
    pairs."""
    if pairs < LEAST_PAIRS:
        return TOO_FEW
    if change["high"] < control["low"]:
        return "gain"
    if change["low"] > control["high"]:
        return "loss"
    return "within the noise"


def figures_of(pairs: dict[str, list[tuple[dict, dict]]], measures: tuple[str, ...] = MEASURES,
               judged: tuple[str, ...] = JUDGED) -> dict:
    """The deck's figures off its timed pairs, by kind: ``before``'s sample and
    the other side's."""
    found = {}
    for measure in measures:
        found[measure] = {"before": python_baseline.summary([before[measure] for before, _ in pairs["change"]]),
                          "now": python_baseline.summary([now[measure] for _, now in pairs["change"]])}
        for kind, taken in pairs.items():
            ratios = [other[measure] / before[measure] for before, other in taken]
            found[measure][kind] = {**interval(ratios), "ratios": ratios}
        if measure in judged:
            found[measure]["verdict"] = verdict(found[measure]["change"], found[measure]["control"],
                                                len(pairs["change"]))
    return found


def schedule(number: int) -> list[tuple[str, tuple[str, str]]]:
    """The number's two pairs in the order they run, each with its sides in
    theirs. Over 0, 1, 2 and 3, and every four on: the change first twice, then
    the control twice; ``before`` first, then the other side, in turn."""
    pairs = [(kind, ("before", other) if number % 2 == 0 else (other, "before")) for kind, other in KINDS.items()]
    return pairs if number // 2 % 2 == 0 else pairs[::-1]


def bench_deck(deck_id: str, games: int, pairs: int, labels: dict[str, str]) -> dict:
    """``labels``: the label of each side."""
    import run
    engine, decklist, metadata = run.load(deck_id)
    request = run.wire.build_request(engine, decklist, metadata, compare.blood_chunks(run, games), "chunk")
    text = run.wire.encode(request)
    return {"deck": deck_id, **in_pairs(deck_id, pairs, labels, lambda label: sample(label, request, text))}


def in_pairs(deck_id: str, pairs: int, labels: dict[str, str], play: Callable[[str], tuple[dict, object]],
             fingerprint: Callable[[object], str] = python_baseline.fingerprint, told_by: str = "answer_sha1",
             **figures: tuple[str, ...]) -> dict:
    """The deck's samples in the order of the schedule and what they say: ``play``
    gives a label's sample and its records, of which ``fingerprint`` makes the
    digest, once for each of the label's answers. ``told_by`` is what of a sample tells
    one answer from another. A deck that stops before its end, by SIGTERM or Ctrl-C too,
    prints the samples it had as one line of JSON."""
    samples, kept = [], {kind: [] for kind in KINDS}
    answers, records = {label: [] for label in labels.values()}, None    # what tells each label's answers apart
    heard = signal.signal(signal.SIGTERM, lambda *_: sys.exit("stopped"))
    try:
        for number in range(pairs + 1):
            for kind, sides in schedule(number):
                pair = {}
                for side in sides:
                    label = labels[side]
                    pair[side], played = play(label)
                    samples.append({"pair": number, "warm_up": number == 0, "kind": kind, "side": side, **pair[side]})
                    if pair[side][told_by] not in answers[label]:
                        answers[label].append(pair[side][told_by])
                        found = fingerprint(played)
                        records = records or found
                        if found != records:
                            sys.exit(f"{deck_id}: {label} gives other records than the first sample, "
                                     f"{labels['before']}'s")
                if number:
                    kept[kind].append((pair["before"], pair[KINDS[kind]]))
    except BaseException:       # the results file gets a deck once it is whole: what was measured is told here
        print(json.dumps({"deck": deck_id, "samples before it stopped": samples}), flush=True)
        raise
    finally:
        signal.signal(signal.SIGTERM, heard)
    return {"records_sha256": records, told_by: answers,
            "same_bytes": len(set().union(*answers.values())) == 1, "figures": figures_of(kept, **figures),
            "samples": samples}


def show(result: dict) -> None:
    loads = [each["loadavg_before"][0] for each in result["samples"]]
    print(f"\n{result['deck']}: load {min(loads):.0f} to {max(loads):.0f}; the answers are "
          f"{'the same bytes' if result['same_bytes'] else 'the same records but not the same bytes'}")
    for measure, figure in result["figures"].items():
        print(f"  {line_of(measure, figure)}")
    print(f"  {conclusion(result['figures'])}", flush=True)


def line_of(measure: str, figure: dict) -> str:
    return (f"{measure}: before median {figure['before']['median']:.4g}, now {figure['now']['median']:.4g}; "
            + "; ".join(f"{kind} {figure[kind]['median']:.4f} ({figure[kind]['low']:.4f} to "
                        f"{figure[kind]['high']:.4f})" for kind in KINDS)
            + (f": {figure['verdict']}" if "verdict" in figure else ""))


def conclusion(figures: dict) -> str:
    cycles, cpu = (figures[measure]["verdict"] for measure in JUDGED)
    if cycles == TOO_FEW:
        return f"verdict: {cycles}, {LEAST_PAIRS} or more give one"
    return f"verdict: {cycles}; " + ("CPU time agrees" if cpu == cycles else
                                     f"cycles and CPU time disagree: by CPU time it is {cpu}")


def bench(args: argparse.Namespace, write: Callable[[dict], None], play: Callable[..., dict] = bench_deck,
          stages: dict | None = None) -> None:
    """``play``: ``bench_deck``, or another benchmark's own, on the binaries of its ``stages``."""
    labels = {"before": args.before, "now": args.now, "again": args.before}
    both = list(dict.fromkeys(labels.values()))
    report = {**compare.machine(), "before": args.before, "now": args.now, "binaries": compare.binaries(both, stages),
              "games": args.games, "pairs": args.pairs, "threads": THREADS, "method": METHOD}
    compare.bench_decks(report, args.decks, both, lambda deck_id: play(deck_id, args.games, args.pairs, labels),
                        show, write, stages)
    if args.json:
        print(f"\nWritten: {args.json}")


def options(stages: dict, description: str) -> argparse.ArgumentParser:
    """The command line of a benchmark of two of ``stages``."""
    parser = argparse.ArgumentParser(description=description)
    for side, which in (("before", "The change before, and the control"), ("now", "The change now")):
        parser.add_argument(f"--{side}", required=True, choices=stages, metavar="LABEL",
                            help=f"{which}: one of {', '.join(stages)}")
    parser.add_argument("--decks", nargs="+", choices=python_baseline.DECKS, metavar="ID",
                        help="Decks to time (default: all that both play)")
    parser.add_argument("--games", type=compare.games_argument, default=100_000,
                        help=f"Games a run, {compare.LEAST_GAMES} or more (default: 100000)")
    parser.add_argument("--pairs", type=python_baseline.positive, default=LEAST_PAIRS,
                        help=f"Timed pairs (default: {LEAST_PAIRS}, the fewest that give a verdict)")
    parser.add_argument("--json", type=Path, metavar="OUT", help="Also write every sample to this new file")
    return parser


def main():
    import run
    parser = options(run.STAGES, "Time one Blood binary against another, beside a control")
    parser.set_defaults(decks=python_baseline.DECKS)
    args = parser.parse_args()
    with python_baseline.results_file(parser, args.json) as write:
        bench(args, write)


if __name__ == "__main__":
    main()
