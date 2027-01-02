#!/usr/bin/env python3
"""Time an answer of figures against the same binary's answer of records, beside a control: records against
records.

    uv run python experiments/blood-engine/bench/goldfish_answers.py --label LABEL [--end-to-end]
        [--decks ID ...] [--games N] [--pairs N] [--json OUT]

The label is one that reads the contract as it is (``goldfish_run.of_today``). The order of the
pairs, the intervals and the verdict are ``compare_stages.py``'s own, "before" the records and
"now" the figures. Both ways play the export's 16 chunks off the binary's own shuffles from the
export's seeds, on one core:

- without --end-to-end, the binary alone: a sample is its process, timed as goldfish_pairs.py times one, by
  default on 100,000 games. Cycles and CPU time are judged;
- with it, all that a caller pays for: a sample is a process of goldfish_compare.py, its side "shuffled" or
  "shuffled-figures" in the layout one_core, by default on the export's 10,000 games. ``end_to_end_cpu_s`` alone
  is judged: from the deck's context in memory to the exporter's merged result in memory, the binary's CPU time in
  it. ``python_cpu_s`` is that less the binary's, ``engine_cpu_s``.

Every sample must hold the same values, chunk by chunk: each chunk's lists, sorted, and its counts
(``goldfish_merge.in_order``). Of the binary alone an answer is looked at the first time that its bytes come.
"""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

import compare
import compare_stages
import goldfish_compare
import python_baseline

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "adapter"))

import goldfish_merge
import goldfish_reference
import goldfish_run
import run
from goldfish_tables import tables_of
from goldfish_wire import decoded, encode, request_of

SIDES = {"before": "records", "now": "figures", "again": "records"}
END_TO_END = {"told_by": "fingerprint",         # the sha256 of the sample's values, by goldfish_compare.py
              "measures": ("end_to_end_cpu_s", "python_cpu_s", "engine_cpu_s", "end_to_end_wall_s", "driver_peak_mib",
                           "peak_mib", "end_to_end_peak_mib"),
              "judged": ("end_to_end_cpu_s",)}


def of_the_binary(label: str, deck_id: str, games: int, pairs: int) -> dict:
    deck = goldfish_reference.load(deck_id)
    tables, chunks = tables_of(deck.decklist, deck.context, deck.threshold), goldfish_reference.export_chunks(games)
    requests = {answer: request_of(tables, chunks, answer=answer) for answer in ("records", "figures")}
    texts = {answer: encode(request) for answer, request in requests.items()}

    def play(answer: str) -> tuple[dict, tuple[str, str]]:
        done, took = compare_stages.timed(label, run.binary_of(label, stages=goldfish_run.STAGES), texts[answer])
        goldfish_run.times_of(done, len(chunks))
        return took | {"answer": answer}, (answer, done.stdout)

    def fingerprint(played: tuple[str, str]) -> str:
        answer, text = played
        return python_baseline.fingerprint([goldfish_merge.in_order(goldfish_merge.chunk_of_either(chunk))
                                            for chunk in decoded(text, requests[answer]).chunks])
    return compare_stages.in_pairs(deck_id, pairs, SIDES, play, fingerprint)


def end_to_end(label: str, deck_id: str, games: int, pairs: int) -> dict:
    exporter = goldfish_compare.exporter_sha1()

    def play(answer: str) -> tuple[dict, str]:
        side = "shuffled" if answer == "records" else f"shuffled-{answer}"
        load = os.getloadavg()
        done = subprocess.run([sys.executable, goldfish_compare.HERE, "--side", side, "--layout", "one_core",
                               "--deck", deck_id, "--games", str(games), "--label", label, "--admitted", exporter],
                              stdout=subprocess.PIPE, text=True)
        if done.returncode:
            sys.exit(f"{deck_id}: {side} stopped with exit code {done.returncode}")
        took = json.loads(done.stdout)
        return {"label": label, "answer": answer, "loadavg_before": load, "loadavg_after": os.getloadavg(), **took,
                "python_cpu_s": took["end_to_end_cpu_s"] - took["engine_cpu_s"]}, took["fingerprint"]
    return compare_stages.in_pairs(deck_id, pairs, SIDES, play, str, **END_TO_END)


def show(result: dict) -> None:
    loads = [each["loadavg_before"][0] for each in result["samples"]]
    print(f"\n{result['deck']}: load {min(loads):.0f} to {max(loads):.0f}; the same values in every sample")
    for measure, figure in result["figures"].items():
        print(f"  {compare_stages.line_of(measure, figure)}", flush=True)


def main():
    parser = argparse.ArgumentParser(description="Time an answer of figures against the same binary's of records")
    parser.add_argument("--label", choices=goldfish_run.of_today(), required=True)
    parser.add_argument("--end-to-end", action="store_true",
                        help="Time all that a caller pays for, not the binary alone")
    parser.add_argument("--decks", nargs="+", choices=goldfish_reference.DECKS, metavar="ID",
                        help="Decks to time (default: all that the label plays)")
    parser.add_argument("--games", type=compare.games_argument,
                        help="Games a sample (default: 100000 of the binary alone, 10000 end to end)")
    parser.add_argument("--pairs", type=python_baseline.positive, default=compare_stages.LEAST_PAIRS,
                        help=f"Timed pairs (default: {compare_stages.LEAST_PAIRS}, the fewest that give a verdict)")
    parser.add_argument("--json", type=Path, metavar="OUT", help="Also write every sample to this new file")
    args = parser.parse_args()
    play, games = (end_to_end, args.games or 10_000) if args.end_to_end else (of_the_binary, args.games or 100_000)

    def of_deck(deck_id: str) -> dict:
        found = play(args.label, deck_id, games, args.pairs)
        # What tells the answers apart is in the samples, and two forms of an answer have other bytes.
        return {"deck": deck_id, **{key: found[key] for key in ("records_sha256", "figures", "samples")}}
    with python_baseline.results_file(parser, args.json) as write:
        report = {**compare.machine(), **SIDES, "end_to_end": args.end_to_end,
                  "binaries": compare.binaries([args.label], goldfish_run.STAGES), "games": games, "pairs": args.pairs,
                  "threads": compare_stages.THREADS,
                  "method": {key: compare_stages.METHOD[key] for key in ("ratio", "interval", "verdict")}}
        compare.bench_decks(report, args.decks or goldfish_run.PLAYS[args.label], [args.label], of_deck, show, write,
                            goldfish_run.STAGES)
        if args.json:
            print(f"\nWritten: {args.json}")


if __name__ == "__main__":
    main()
