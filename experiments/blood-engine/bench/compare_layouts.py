#!/usr/bin/env python3
"""Time one Blood process on several threads against as many processes as the
exporter starts today, beside a control.

    uv run python experiments/blood-engine/bench/compare_layouts.py --before LABEL --now LABEL [--decks ID ...] [--games N] [--pairs N] [--curve N | --memory] [--json OUT]

Both play the benchmark's request (``compare.blood_chunks``: the exporter's 16
chunks, seeded). ``before`` plays it as ``run_parallel`` lays it out: a process a
chunk, each on one thread, as many at once as its cap allows. ``now`` plays it in
one process, on as many threads (``compare.THREADS``). The control is ``before``
again. The schedule, the ratios, the intervals and what a verdict takes are
``compare_stages.py``'s.

A sample has three parts, one after another, each with its clock: the requests
built and encoded; the binaries, from the first one's start to the last one's
end, each request written and each answer read; the answers decoded, checked and
merged. The second is the whole request as the binaries play it, and has the
verdict on wall time; Python's pool of threads that start the binaries is made
and ended inside it, on both sides. The first and the last are the adapter's.

Memory, in two measures that are never mixed, resident size and footprint
(``held_memory.py`` says what each counts). Of one process the system tells the
peak of both. Of 16 no figure says what they held at once, only an upper bound
and an estimate from below, for each measure:
- at least, under a condition, ``held_least_bytes``, ``footprint_least_bytes``:
  the most that they held together between two sweeps of ``held_memory.py``, or
  the peak of the largest, whichever is more. The first is a lower bound only if
  no living process fell further between two readings than that file allows for,
  which is observed and not shown. Only with ``--memory``;
- at most ``alive_bytes``, ``footprint_alive_bytes``: the largest sum of the
  peaks of processes that were there at one moment, each from before its start to
  after its end;
- ``peak_bytes``, the sum of all their resident peaks, is a looser "at most";
- ``largest_peak_bytes`` is the resident peak of the largest, on its own.
For one process a measure's two figures are one. So ``now`` holds more if its peak
is more than the most that ``before`` can have held; less, under that condition,
if it is less than the estimate; and between the two these measurements do not
say (``memory_verdict``).

``--memory`` plays the same pairs beside the sampler, for a verdict on each
measure of memory and none on time: the sampler keeps a core busy. With ``--json
OUT.json`` every reading of a deck goes to OUT_sweeps_DECK.json.xz, a new file
like OUT.json, off which ``recompute_memory.py`` makes the figures and verdicts
again.

``--curve N`` then plays ``now``'s one process on 1, 2, 4, 8 and 16 threads, a
warm-up and N times each, each round starting with the next of them.
"""

import argparse
import json
import lzma
import os
import statistics
import time
from collections.abc import Callable
from functools import partial
from pathlib import Path

import compare
import compare_stages
import held_memory
import python_baseline

MEMORY = {"resident": ("held_least_bytes", "alive_bytes"), "footprint": ("footprint_least_bytes", "footprint_alive_bytes")}
MEASURES = ("wall_s", "peak_bytes", "alive_bytes", "footprint_alive_bytes", "cpu_s", "largest_peak_bytes", "encode_s",
            "decode_s", "whole_s")
JUDGED = ("wall_s",)
SAMPLED = tuple(least for least, _ in MEMORY.values())      # with --memory
CURVE = (1, 2, 4, 8, 16)

METHOD = {
    "wall_s": "seconds, the binaries: from the first one's start to the last one's end, the requests written and the "
              "answers read",
    "cpu_s": "user + system time of the binaries, summed, in seconds",
    "peak_bytes": "the sum of the binaries' maximum resident set sizes, in bytes: an upper bound of what they held at "
                  "once",
    "alive_bytes, footprint_alive_bytes": "the largest sum of the highest resident sizes, or footprints, of binaries that "
                                          "were there at one moment, each from before its start to after its end: a "
                                          "closer upper bound",
    "held_least_bytes, footprint_least_bytes": "an estimate of what the binaries held at once: what the sampler saw, or "
                                               "the largest binary's highest, whichever is more. A lower bound "
                                               + held_memory.CONDITION,
    "sampled": "resident size and footprint, in bytes: the largest sum over the binaries that were alive between two "
               f"sweeps of held_memory.py, each with what the sweep before read, less {held_memory.FALL}; null where the "
               "sweeps do not say",
    "falls": "resident size and footprint, in bytes: the furthest that a living binary was read below an earlier "
             f"reading, once it held {held_memory.LAUNCHED}; over {held_memory.FALL}, sampled is null",
    "readings": "of binaries that were alive, and of ones that had ended and were not asked for yet",
    "sweeps, sweeps_ms": "how many sweeps found a binary; the median and the longest time from one to the next, in ms",
    "by_process": "each binary: seconds from the first one's start to its own start and end, its highest resident size, "
                  "its highest footprint",
    "memory_verdict": "for each measure. less, under the condition of held_least_bytes: its change lies wholly below 1 and "
                      "below its control; "
                      "more: that of the upper bound wholly above 1 and above its control; else not decided by these "
                      "measurements",
    "largest_peak_bytes": "the largest binary's",
    "encode_s, decode_s": "seconds, the adapter: the requests built and encoded; the answers decoded, checked and "
                          "merged",
    "whole_s": "encode_s + wall_s + decode_s",
    "curve": "one process of now's binary, by its number of threads: the timed rounds, the warm-up left out",
    **{key: compare_stages.METHOD[key] for key in ("ratio", "interval", "verdict")},
}


def play(run, deck: tuple, chunks: list, label: str, threads: int | None) -> tuple[dict, list]:
    """The chunks once, in one process on ``threads`` threads, or with None in a
    process each: what it took, and the records, chunk by chunk."""
    from concurrent.futures import ThreadPoolExecutor

    def timed(text: bytes) -> tuple:
        began = time.perf_counter()
        done, took = compare.watched([binary], text, env, held_memory.highest_footprint)
        return done, took, [began - encoded, time.perf_counter() - encoded, took["peak_bytes"], took["at_its_end"]]
    each_on = threads or compare.THREADS["parallel"]
    binary, env = run.binary_of(label, each_on), run.on_threads(each_on)        # checked here, before the clocks
    load, start = os.getloadavg(), time.perf_counter()
    requests = [run.wire.build_request(*deck, those, "chunk")
                for those in ([chunks] if threads else [[chunk] for chunk in chunks])]
    texts = [run.wire.encode(request).encode() for request in requests]
    encoded = time.perf_counter()
    with ThreadPoolExecutor(compare.WORKERS) as pool:
        ended = list(pool.map(timed, texts))
    answered = time.perf_counter()
    answers = [(done.stdout.decode(), done.stderr.decode(), done.returncode) for done, *_ in ended]
    records = [record for answer, request in zip(answers, requests) for record in run.decoded(*answer, request).chunks]
    deck[0].merge_stats([record for [record] in records])
    decoded = time.perf_counter()
    took, by_process = [each for _, each, _ in ended], [each for *_, each in ended]
    # The chunks' records as text: the same bytes whatever the processes.
    text = ",".join(answer.strip().removeprefix('{"chunks":[').removesuffix("]}") for answer, _, _ in answers)
    return {"label": label, "processes": len(requests), "threads": each_on, "loadavg_before": load,
            "loadavg_after": os.getloadavg(), "wall_s": answered - encoded, "cpu_s": sum(each["cpu_s"] for each in took),
            "peak_bytes": compare.peak_sum(took), "by_process": by_process, **at_most(by_process),
            "largest_peak_bytes": max(each["peak_bytes"] for each in took),
            "encode_s": encoded - start, "decode_s": decoded - answered, "whole_s": decoded - start,
            "answer_sha1": run.sha1(text.encode())}, records


def at_most(by_process: list[list]) -> dict:
    """The upper bound of each measure over the binaries (``METHOD``)."""
    return {most: alive_together([(start, end, highest[place]) for start, end, *highest in by_process])
            for place, (_, most) in enumerate(MEMORY.values())}


def alive_together(processes: list[tuple[float, float, int]]) -> int:
    """The largest sum of the peaks of processes there at one moment, each given
    by its start, its end and its peak. It stands at some process's start."""
    return max(sum(peak for start, end, peak in processes if start <= moment <= end) for moment, _, _ in processes)


def at_least(by_process: list[list], sweeps: list[list]) -> dict:
    """The estimate from below of each measure over the binaries, and what the sampler's
    ``sweeps`` say of it (``METHOD``)."""
    apart = [(after - before) / 1e3 for (before, *_), (after, *_) in zip(sweeps, sweeps[1:])]
    ended = [reading[-1] for *_, processes in sweeps for reading in processes]
    seen = [held_memory.at_once(sweeps, place) for place in range(len(MEMORY))]
    return {**{least: max(seen[place] or 0, *(highest[place] for _, _, *highest in by_process))
               for place, (least, _) in enumerate(MEMORY.values())},
            "sampled": dict(zip(MEMORY, seen)),
            "falls": {measure: held_memory.largest_fall(sweeps, place) for place, measure in enumerate(MEMORY)},
            "readings": [ended.count(0), ended.count(1)], "sweeps": len(sweeps),
            "sweeps_ms": [statistics.median(apart), max(apart)] if apart else None}


def beside_the_sampler(run, label: str, keep: list, play: Callable[[], tuple[dict, list]]) -> tuple[dict, list]:
    """``play``'s sample, with what the sampler saw meanwhile, and its records.
    The sampler's sweeps go to ``keep``."""
    with held_memory.sampled(run.binary_of(label)) as sweeps:
        took, records = play()
    keep.append(sweeps)
    return {**took, **at_least(took["by_process"], sweeps)}, records


def memory_verdict(figures: dict) -> dict[str, str]:
    """What the two limits of ``before``'s memory say of ``now``'s, for each
    measure (``METHOD``)."""
    return {measure: between(figures[least], figures[most]) for measure, (least, most) in MEMORY.items()}


def between(least: dict, most: dict) -> str:
    if len(most["change"]["ratios"]) < compare_stages.LEAST_PAIRS:
        return compare_stages.TOO_FEW
    if least["change"]["high"] < min(1, least["control"]["low"]):
        return "less"
    if most["change"]["low"] > max(1, most["control"]["high"]):
        return "more"
    return "not decided by these measurements"


def sweeps_file(report: Path, deck_id: str) -> Path:
    return report.with_name(f"{report.stem}_sweeps_{deck_id}.json.xz")


def bench_deck(deck_id: str, games: int, pairs: int, curve: int, memory: bool, before: str, now: str,
               out: Path | None) -> dict:
    import run
    deck, chunks = run.load(deck_id), compare.blood_chunks(run, games)
    threads = {before: None, now: compare.THREADS["one_process"]}
    alone, sweeps = partial(play, run, deck, chunks), []
    found = compare_stages.in_pairs(
        deck_id, pairs, {"before": before, "now": now, "again": before},
        (lambda label: beside_the_sampler(run, label, sweeps, partial(alone, label, threads[label]))) if memory else
        (lambda label: alone(label, threads[label])),
        measures=MEASURES + SAMPLED if memory else MEASURES, judged=() if memory else JUDGED)
    if memory:
        found["memory_verdict"] = memory_verdict(found["figures"])
        if out:     # a list of sweeps for each sample, in the samples' order
            with lzma.open(sweeps_file(out, deck_id), "xb") as file:        # never over one that is there
                file.write(json.dumps(sweeps, separators=(",", ":")).encode())
    rounds = [[play(run, deck, chunks, now, CURVE[(place + number) % len(CURVE)])[0] for place in range(len(CURVE))]
              for number in range(curve + 1 if curve else 0)]
    if other := {each["answer_sha1"] for each in sum(rounds, [])} - set(found["answer_sha1"][now]):
        raise ValueError(f"{deck_id}: {now} gives other answers on another number of threads: {other}")
    return {"deck": deck_id, **found, "curve": {
        count: {key: python_baseline.summary([each[key] for played in rounds[1:] for each in played
                                              if each["threads"] == count]) for key in ("wall_s", "cpu_s", "peak_bytes")}
        for count in CURVE if rounds}, "curve_samples": rounds}


def show(result: dict) -> None:
    loads = [each["loadavg_before"][0] for each in (*result["samples"], *sum(result["curve_samples"], []))]
    print(f"\n{result['deck']}: load {min(loads):.0f} to {max(loads):.0f}; the answers are "
          f"{'the same bytes' if result['same_bytes'] else 'the same records but not the same bytes'}")
    for measure, figure in result["figures"].items():
        print(f"  {compare_stages.line_of(measure, figure)}")
    if "memory_verdict" in result:
        for measure, verdict in result["memory_verdict"].items():
            print(f"  memory held at once, {measure}: {verdict}")
        print(f"  (what the others held at least is a lower bound, and \"less\" holds, {held_memory.CONDITION})")
    for count, figures in result["curve"].items():
        print(f"  {count} threads: " + ", ".join(
            f"{key} median {figure['median']:.4g} ({figure['min']:.4g} to {figure['max']:.4g})"
            for key, figure in figures.items()))
    print(end="", flush=True)


def bench(args: argparse.Namespace, write: Callable[[dict], None]) -> None:
    report = {**compare.machine(), "before": args.before, "now": args.now,
              "binaries": compare.binaries([args.before, args.now]), "games": args.games, "pairs": args.pairs,
              "curve_rounds": args.curve, "memory": args.memory,
              "threads": {"before": compare.THREADS["parallel"], "now": compare.THREADS["one_process"]}, "method": METHOD}
    compare.bench_decks(report, args.decks, [args.before, args.now],
                        partial(bench_deck, games=args.games, pairs=args.pairs, curve=args.curve, memory=args.memory,
                                before=args.before, now=args.now, out=args.json),
                        show, write)
    if args.json:
        print(f"\nWritten: {args.json}")


def main():
    import run
    parser = argparse.ArgumentParser(description="Time one Blood process on several threads against a process a chunk")
    threaded = [label for label, stage in run.STAGES.items() if stage.threaded]
    parser.add_argument("--before", required=True, choices=run.STAGES, metavar="LABEL",
                        help=f"The binary of a process a chunk, and the control: one of {', '.join(run.STAGES)}")
    parser.add_argument("--now", required=True, choices=threaded, metavar="LABEL",
                        help=f"The binary of one process: one of {', '.join(threaded)}")
    parser.add_argument("--decks", nargs="+", choices=python_baseline.DECKS, default=python_baseline.DECKS,
                        metavar="ID", help="Decks to time (default: all three)")
    parser.add_argument("--games", type=compare.games_argument, default=100_000,
                        help=f"Games a run, {compare.LEAST_GAMES} or more (default: 100000)")
    parser.add_argument("--pairs", type=python_baseline.positive, default=compare_stages.LEAST_PAIRS,
                        help=f"Timed pairs (default: {compare_stages.LEAST_PAIRS}, the fewest that give a verdict)")
    then = parser.add_mutually_exclusive_group()
    then.add_argument("--curve", type=int, default=0, metavar="N",
                      help="Then N timed rounds of now's process on 1, 2, 4, 8 and 16 threads (default: none)")
    then.add_argument("--memory", action="store_true",
                      help="Sample the memory held meanwhile, for a verdict on it and none on time")
    parser.add_argument("--json", type=Path, metavar="OUT", help="Also write every sample to this new file")
    args = parser.parse_args()
    if args.before == args.now:
        parser.error("argument --now: another label than --before")
    if len(set(args.decks)) < len(args.decks):
        parser.error("argument --decks: a deck is there twice")
    if args.memory and args.json:
        for path in (sweeps_file(args.json, deck_id) for deck_id in args.decks):
            if path.exists():
                parser.error(f"argument --json: {path} is there already, and a results file is never overwritten")
    with python_baseline.results_file(parser, args.json) as write:
        bench(args, write)


if __name__ == "__main__":
    main()
