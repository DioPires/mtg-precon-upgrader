#!/usr/bin/env python3
"""Time the Blood goldfish against Python's, as the export plays it: 10,000
games a deck, in its 16 chunks.

    uv run python experiments/blood-engine/bench/goldfish_compare.py [--patched CHECKOUT --further FILE]
        [--label LABEL] [--answers records figures audited] [--games N] [--pairs N] [--json OUT]

Sides
- pinned     this checkout's scripts/export_simulation_results.py;
- patched    another checkout's, with a speed-up patch, by this same script there;
- shuffled   the Blood binary, which shuffles by its own generator from the
             export's seeds: how an export would run it;
- recorded   the Blood binary on the libraries that Python's shuffles gave: the
             same games as Python's, but it reads 10,000 libraries first.
The last two are the binary's answer of records. ``--answers`` names what it is timed
sending, for a label that sends more: "figures", each chunk's in place of its games'
records (goldfish_wire.py), as shuffled-figures and recorded-figures; "audited", figures
with the records of one chunk of the run, the one that ``goldfish_wire.audit_of``
chooses, as shuffled-audited and recorded-audited: with 16 processes one of them has it.
Such a label has to be named (``--label figures-1 --answers records figures``): without
``--label`` it is one that sends records alone.

Before anything is timed every side plays the games once. Every side but
``shuffled``, which plays others, must give the same record of every game: the
patched exporter is admitted by that, and by the further games that FILE says it
played as the pinned one did (goldfish_parity.py --same-as, once and kept): of the
same deck, both exporters as they stand, and by goldfish_parity.py's own number of
chunks and seeds, each chunk as long as the export's (100,000 games beside 10,000).
FILE is needed, and its deck, seeds and games are looked at before any game is played;
so ``--games`` is then a multiple of the export's 16 chunks.

Layouts, each a fresh process of this script (--side):
- one_core   the 16 chunks one after another, Blood's in one process;
- processes  16 processes of a chunk each, no more at once than the export has.
``--side`` is this script's own: it times nothing without the sha1 of the exporter that
the comparison admitted (``--admitted``), and only that exporter.

Figures
- engine      Python, inside the calls of ``_run_goldfish_chunk``; Blood, its
              processes, start, request and answer included. With 16 processes
              the CPU of Python's pool from its start to its end; no wall time.
              With an answer of figures the binary makes them, and they are in it:
              no figure to set beside an engine's that sends records.
- loop        Blood's games alone, by its own timer (one core).
- end_to_end  from the deck's context in memory to the merged result in memory:
              for Blood the tables, the request, its answer's checks and the
              chunks' lists, made of the games or of the figures, are in it, all
              of them Python's work.
- peak        the highest resident size of the process that plays, Python's with
              its imports and card data; with 16 processes the sum of theirs, each
              read as the process ends, idle ones too. An upper bound of what they
              held at once: their peaks need not meet, and shared pages count in each.
- processes   how many processes that is.
- driver_peak the same of the Python process that asks Blood or the pool. On one
              core Python's plays too, and this is its peak with the merge in it.
- end_to_end_peak  all of a side's processes: that one's alone where it plays, else
              the sum of the two, an upper bound again.

The sides alternate, and so does which goes first. The first round is a warm-up,
kept in the file and left out of the figures. The file is written again after each
sample, so a run that is cut short leaves those it took. Every sample must give the same
values: a fingerprint of each chunk's lists, sorted, and its counts, taken after the
clock has stopped, or the script stops. It is one for all sides that play Python's
games, and another for all that shuffle themselves. It shows that two chunks hold the
same values, not that they are of the same games: that is shown before, by the records
of every game, which a binary is asked for whatever it is timed sending. CPU is user
and system time. A comparison is pair by pair: the median of the ratios, and their
range; of figures and of an audit beside the records of the same deals too.
"""

import argparse
import json
import multiprocessing
import os
import re
import resource
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from multiprocessing.util import Finalize
from pathlib import Path

import compare
import python_baseline

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "adapter"))

SIDES = ("pinned", "patched", "shuffled", "recorded")
DEALS = ("shuffled", "recorded")                    # those of them that Blood plays
ANSWERS = ("records", "figures", "audited")         # what Blood sends; "audited": figures, and a chunk's records too
# "shuffled" asks for records, "shuffled-figures" and "shuffled-audited" for the others.
ASKING = tuple(f"{deal}-{answer}" for answer in ANSWERS[1:] for deal in DEALS)
SAME_GAMES = ("pinned", "patched", "recorded")
LAYOUTS = ("one_core", "processes")
HERE = Path(__file__).resolve()
MIB = 1 << 20


def asks(side: str) -> tuple[str, str]:
    """What a side plays, one of ``SIDES``, and what it asks for, one of ``ANSWERS``."""
    plays, _, answer = side.partition("-")
    return plays, answer or "records"


# --- One side, once, in a process of its own ---


def own_peak() -> int:
    return compare.peak_bytes(resource.getrusage(resource.RUSAGE_SELF))


def python_chunk(chunk) -> dict:
    """In a process of the pool, or this one."""
    from goldfish_reference import exporter
    return exporter._run_goldfish_chunk(chunk)


def tell_the_peak_at_the_end(folder: str) -> None:
    """In a process of the pool, as it starts: as it ends, it leaves its peak in ``folder``."""
    Finalize(None, lambda: (Path(folder) / str(os.getpid())).write_text(str(own_peak())), exitpriority=0)


def play_python(reference, deck, chunks, layout: str) -> tuple[list[dict], dict]:
    asked = [(deck.decklist, deck.context, chunk.games, deck.threshold, chunk.seed) for chunk in chunks]
    wall, cpu = time.perf_counter(), compare.cpu_s()
    if layout == "one_core":
        played = list(map(python_chunk, asked))
        return played, {"engine_cpu_s": compare.cpu_s() - cpu, "engine_wall_s": time.perf_counter() - wall,
                        "peak_mib": own_peak() / MIB, "processes": 1}
    with tempfile.TemporaryDirectory() as folder:
        with multiprocessing.Pool(workers(reference), tell_the_peak_at_the_end, [folder]) as pool:
            played = pool.map(python_chunk, asked)
            pool.close()
            pool.join()
        cpu = compare.cpu_s() - cpu
        peaks = [int(each.read_text()) for each in Path(folder).iterdir()]
    return played, {"engine_cpu_s": cpu, "peak_mib": sum(peaks) / MIB, "processes": len(peaks)}


def play_blood(reference, deck, deals, layout: str, binary: Path, answer: str) -> tuple[list[dict], dict]:
    import goldfish_merge
    import goldfish_run
    import run
    from goldfish_tables import tables_of
    from goldfish_wire import audit_of, request_of
    seen = compare.watch_binaries(run)
    tables = tables_of(deck.decklist, deck.context, deck.threshold)
    audited = audit_of(reference.exporter.GOLDFISH_SEED, len(deals)) if answer == "audited" else None

    def play(first: int, chunks: list) -> goldfish_run.Result:
        """The run's chunks from ``first`` on: the one that is audited, if it is of them."""
        return goldfish_run.played(binary, request_of(
            tables, chunks, answer="records" if answer == "records" else "figures",
            audit=audited - first if audited in range(first, first + len(chunks)) else None))
    if layout == "one_core":
        results = [play(0, deals)]
    else:
        with ThreadPoolExecutor(workers(reference)) as pool:
            results = list(pool.map(play, range(len(deals)), [[chunk] for chunk in deals]))
    chunks = [goldfish_merge.chunk_of_either(chunk) for result in results for chunk in result.answer.chunks]
    details = {"engine_cpu_s": sum(each["cpu_s"] for each in seen), "peak_mib": compare.peak_sum(seen) / MIB,
               "processes": len(seen)}
    if layout == "one_core":
        details |= {"engine_wall_s": seen[0]["wall_s"], "loop_wall_s": sum(results[0].loop_ns) / 1e9}
    return chunks, details


def workers(reference) -> int:
    return min(reference.exporter.GOLDFISH_CHUNKS, os.cpu_count() or 4)


def deals_of(side: str, seeded: list, orders: Path) -> list:
    from goldfish_wire import Orders
    return seeded if asks(side)[0] != "recorded" else [Orders(**each) for each in json.loads(orders.read_text())]


def exporter_sha1() -> str:
    import goldfish_reference
    import goldfish_run
    return goldfish_run.run.sha1(Path(goldfish_reference.exporter.__file__).read_bytes())


def play_side(side: str, layout: str, deck_id: str, games: int, label: str, orders: Path, admitted: str) -> dict:
    # Not at the top: the pool's processes import this file, and the export's own do not pay for these.
    import goldfish_merge
    import goldfish_reference
    import goldfish_run
    import run
    if exporter_sha1() != admitted:
        sys.exit(f"{side}: the exporter here is not the one admitted, {admitted}")
    deck = goldfish_reference.load(deck_id)
    deals = deals_of(side, goldfish_reference.export_chunks(games), orders)
    plays, answer = asks(side)
    binary = run.binary_of(label, stages=goldfish_run.STAGES) if plays in DEALS else None
    wall, cpu = time.perf_counter(), compare.cpu_s()
    chunks, details = (play_blood(goldfish_reference, deck, deals, layout, binary, answer) if binary else
                       play_python(goldfish_reference, deck, deals, layout))
    goldfish_reference.exporter.merge_goldfish_stats(chunks)
    wall, cpu = time.perf_counter() - wall, compare.cpu_s() - cpu
    driver = own_peak() / MIB
    alone = layout == "one_core" and not binary         # the process that plays is this one
    return {"end_to_end_wall_s": wall, "end_to_end_cpu_s": cpu, **details, "driver_peak_mib": driver,
            "end_to_end_peak_mib": driver if alone else driver + details["peak_mib"],
            "fingerprint": python_baseline.fingerprint(list(map(goldfish_merge.in_order, chunks)))}


def games_of_side(side: str, deck_id: str, games: int, label: str, orders: Path) -> dict:
    """The fingerprint of every game's record, and for ``pinned`` the libraries of its shuffles, left in ``orders``."""
    from dataclasses import asdict

    import goldfish_reference
    import goldfish_run
    import run
    from goldfish_tables import tables_of
    from goldfish_wire import request_of
    deck = goldfish_reference.load(deck_id)
    deals = deals_of(side, goldfish_reference.export_chunks(games), orders)
    if side in ("pinned", "patched"):
        played, taken = zip(*(goldfish_reference.play(deck, chunk) for chunk in deals))
        if side == "pinned":
            orders.write_text(json.dumps(list(map(asdict, taken))))
    else:
        played = goldfish_run.played(run.binary_of(label, stages=goldfish_run.STAGES), request_of(
            tables_of(deck.decklist, deck.context, deck.threshold), deals)).answer.chunks
    return {"exporter_sha1": exporter_sha1(),
            "games": python_baseline.fingerprint([[asdict(game) for game in chunk] for chunk in played])}


# --- The comparison ---


class Bench:
    def __init__(self, args: argparse.Namespace, orders: Path):
        self.args, self.orders = args, orders
        self.python = [side for side in SIDES if side not in DEALS and (side != "patched" or args.patched)]
        self.sides = [*self.python, *(side for side in DEALS + ASKING if asks(side)[1] in args.answers)]
        self.exporters = {}     # by side, the sha1 of the one that was admitted

    def asked(self, side: str, layout: str) -> dict:
        script = self.args.patched / HERE.relative_to(python_baseline.PROJECT_ROOT) if side == "patched" else HERE
        done = subprocess.run([
            sys.executable, str(script), "--side", side, "--layout", layout, "--deck", self.args.deck,
            "--games", str(self.args.games), "--label", self.args.label, "--orders", self.orders,
            *(["--admitted", self.exporters[side]] if self.exporters else [])],
            stdout=subprocess.PIPE, text=True)
        if done.returncode:
            sys.exit(f"{self.args.deck}: {side}, {layout} stopped with exit code {done.returncode}")
        return json.loads(done.stdout)

    def further(self) -> dict:
        """The patched checkout's further games, refused unless they are the ones asked for."""
        from goldfish_parity import CHUNKS
        from goldfish_reference import exporter
        first, chunks = exporter.GOLDFISH_SEED + exporter.GOLDFISH_CHUNKS, exporter.GOLDFISH_CHUNKS
        if self.args.games % chunks:
            sys.exit(f"--games {self.args.games} is not {chunks} equal chunks: no report is of chunks as long as each")
        asked = {"deck": self.args.deck, "seeds": [first, first + CHUNKS - 1],
                 "games": CHUNKS * self.args.games // chunks}
        report = json.loads(self.args.further.read_text())
        found = {key: report.get(key) for key in asked}
        if found != asked:
            sys.exit(f"{self.args.further} is of {found}, not of {asked}")
        if not re.fullmatch("[0-9a-f]{64}", str(report.get("records"))):
            sys.exit(f"{self.args.further} has no fingerprint of its records")
        return report

    def admitted(self) -> dict:
        further = self.args.patched and self.further()
        # Each kind of deal by the binary's records, whatever it is to send when it is timed.
        found = {side: self.asked(side, "games") for side in (*self.python, *DEALS)}
        for side in set(SAME_GAMES) & found.keys():
            if found[side]["games"] != found["pinned"]["games"]:
                sys.exit(f"{self.args.deck}: {side} plays other games than pinned: it is not timed")
        if further:
            if [further["same_as"], further["exporter_sha1"]] != [
                    found[side]["exporter_sha1"] for side in ("pinned", "patched")]:
                sys.exit(f"{self.args.further} is not of these two exporters")
            found["patched"]["further"] = {key: further[key] for key in ("deck", "games", "seeds", "records")}
        self.exporters = {side: found[asks(side)[0]]["exporter_sha1"] for side in self.sides}
        return found

    def samples(self, layout: str) -> Iterator[dict]:
        for number in range(self.args.pairs + 1):
            for side in (self.sides if number % 2 else reversed(self.sides)):
                load = os.getloadavg()
                yield {"layout": layout, "side": side, "round": number, "loadavg_before": load,
                       **self.asked(side, layout), "loadavg_after": os.getloadavg()}


def figures_of(samples: list[dict]) -> dict:
    """A layout's figures by side, each beside the pinned side's, and beside the same deals' with an
    answer of records, once every sample gives what it must."""
    of = {side: [each for each in samples if each["side"] == side] for side in SIDES + ASKING}
    first = {}          # by whether they play Python's games, the first side's samples
    for side, taken in of.items():
        must = first.setdefault(asks(side)[0] in SAME_GAMES, taken) if taken else []
        if len({each["fingerprint"] for each in taken + must}) > 1:
            sys.exit(f"{side}: a sample gives other values than it must")

    def over(other: str, timed: dict, keys: list[str]) -> dict:
        return {key: python_baseline.summary([each[key] / timed[each["round"]][key]
                                              for each in of[other] if each["round"]])
                for key in keys if key in of[other][0]}
    found = {}
    for side, taken in of.items():
        timed = {each["round"]: each for each in taken if each["round"]}
        if not timed:
            continue
        keys = [key for key in taken[0] if key.endswith(("_s", "_mib")) or key == "processes"]
        loads = [each["loadavg_before"][0] for each in timed.values()]
        found[side] = {"load": [min(loads), max(loads)],
                       **{key: python_baseline.summary([each[key] for each in timed.values()]) for key in keys}}
        found[side]["pinned_over_it"] = over("pinned", timed, keys)
        plays, answer = asks(side)
        if answer != "records" and of[plays]:
            found[side]["records_over_it"] = over(plays, timed, keys)
    return found


def show(layout: str, figures: dict) -> None:
    print(f"\n{layout}:")
    for side, found in figures.items():
        print(f"  {side} (one-minute load before a sample {found['load'][0]:.1f} to {found['load'][1]:.1f})")
        for key, figure in found.items():
            if key in ("load", "pinned_over_it", "records_over_it"):
                continue
            line = f"    {key}: median {figure['median']:.3f} ({figure['min']:.3f} to {figure['max']:.3f})"
            if side != "pinned" and (ratio := found["pinned_over_it"].get(key)):
                line += f"; pinned over it {ratio['median']:.2f} ({ratio['min']:.2f} to {ratio['max']:.2f})"
            if ratio := found.get("records_over_it", {}).get(key):
                line += f"; records over it {ratio['median']:.2f} ({ratio['min']:.2f} to {ratio['max']:.2f})"
            print(line, flush=True)


def main():
    import goldfish_run
    parser = argparse.ArgumentParser(description="Time the Blood goldfish against Python's")
    decks = goldfish_run.PLAYS[goldfish_run.BROODFIRE]       # those that the port plays
    parser.add_argument("--deck", choices=decks, default=decks[0])
    parser.add_argument("--label", choices=goldfish_run.STAGES, default=goldfish_run.BROODFIRE)
    parser.add_argument("--patched", type=Path, metavar="CHECKOUT",
                        help="A checkout with this folder and a patched exporter, to time that too; needs --further")
    parser.add_argument("--further", type=Path, metavar="FILE",
                        help="The patched checkout's report of goldfish_parity.py --same-as")
    parser.add_argument("--games", type=python_baseline.positive, default=10_000, help="Games (default: 10000)")
    parser.add_argument("--pairs", type=python_baseline.positive, default=10,
                        help="Rounds of every side, beside the warm-up (default: 10)")
    parser.add_argument("--answers", nargs="+", choices=ANSWERS, default=["records"],
                        help="What the binary is timed sending: each asked for is a side for each kind of deal "
                             "(default: records)")
    parser.add_argument("--json", type=Path, metavar="OUT", help="Also write every sample to this new file")
    parser.add_argument("--side", choices=SIDES + ASKING, help=argparse.SUPPRESS)
    parser.add_argument("--layout", choices=("games", *LAYOUTS), help=argparse.SUPPRESS)
    parser.add_argument("--orders", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--admitted", metavar="SHA1", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.side:
        if args.layout != "games" and not args.admitted:
            parser.error("--side is this script's own: a side is timed by the comparison, once it is admitted")
        found = (games_of_side(args.side, args.deck, args.games, args.label, args.orders) if args.layout == "games" else
                 play_side(args.side, args.layout, args.deck, args.games, args.label, args.orders, args.admitted))
        print(json.dumps(found))
        return
    if args.answers != ["records"] and args.label not in goldfish_run.WITH_FIGURES:
        parser.error(f"--answers {' '.join(args.answers)}: {args.label} sends records alone")
    if bool(args.further) != bool(args.patched):
        parser.error("--patched and --further go together: a patched exporter is timed once held to further games")
    with python_baseline.results_file(parser, args.json) as write, tempfile.TemporaryDirectory() as folder:
        bench = Bench(args, Path(folder) / "orders.json")
        stage = goldfish_run.STAGES[args.label]
        report = {**compare.machine(), "deck": args.deck, "games": args.games, "pairs": args.pairs,
                  "binary": {"label": args.label, "flags": stage.flags, "sha1": stage.sha1},
                  "answers": args.answers,
                  "admitted": bench.admitted(),
                  "figures": {}, "samples": []}
        for key in ("started", "blood", "cpu", "cpu_count", "deck", "games", "pairs", "binary", "answers",
                    "admitted"):
            print(f"{key}: {report[key]}", flush=True)
        for layout in LAYOUTS:
            for sample in bench.samples(layout):
                report["samples"].append(sample)
                write(report)
            report["figures"][layout] = figures_of([each for each in report["samples"] if each["layout"] == layout])
            report["ended"] = compare.timestamp()
            show(layout, report["figures"][layout])
            write(report)


if __name__ == "__main__":
    main()
