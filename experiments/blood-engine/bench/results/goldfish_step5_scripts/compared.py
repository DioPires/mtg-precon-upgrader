"""compared.py [--pool] RUN.json ...: tables of runs of bench/goldfish_compare.py with --answers, off their samples: by
deck and layout, for each of Blood's sides (own shuffles or Python's games, by what it was asked to send) the multiples
of the pinned and the patched Python over it, round by round, and of the same deals' records over it; the wall time and
the CPU time end to end over the quiet rounds alone too, by the rule of goldfish_step2_scripts/quiet.py: every sample
of the round, all sides', at a one-minute load under 18. Then Python's part of the CPU time end to end, a sample's
whole less its binaries'. Medians (least to most), the warm-up left out. "12x" is less than what it is set beside,
"-1.2x" more. With --pool the runs, of one deck, are then shown as one, of all their rounds, by the sides that each
has. Nothing is timed. It stops at a run that is not whole, each side once in each round and layout, at one named
twice, and, to pool them, at runs of other decks, sizes, binaries or exporters."""
import json, sys
from pathlib import Path
from statistics import median

CORES, PYTHONS, LAYOUTS = 18, ("pinned", "patched"), ("one_core", "processes")
CPU, WALL, PEAK, ENGINE = "end_to_end_cpu_s", "end_to_end_wall_s", "end_to_end_peak_mib", "engine_cpu_s"
ROWS = {ENGINE: "The engine alone, CPU s", CPU: "End to end, CPU s", WALL: "End to end, wall s",
        PEAK: "End to end, peak MiB, added, an upper bound", "peak_mib": "Peak MiB of what plays",
        "driver_peak_mib": "Peak MiB of the Python process that asks", "loop_wall_s": "The games by their timer, s"}


def times(ratio: float) -> str:
    """How many times less, or with a minus sign how many times more."""
    signed = ratio if ratio >= 1 else -1 / ratio
    return f"{signed:.0f}x" if abs(signed) >= 99.5 else f"{signed:.1f}x" if abs(signed) >= 9.95 else f"{signed:.2f}x"


def spread(values: list[float], show) -> str:
    return f"{show(median(values))} ({show(min(values))} to {show(max(values))})"


def rounds_of(path: Path, report: dict, layout: str, sides: list[str]) -> dict:
    """A run's rounds without the warm-up, by the run's path and their number: a sample of each side."""
    rounds = {}
    for each in report["samples"]:
        if each["layout"] == layout:
            of = rounds.setdefault((path, each["round"]), {})
            if each["side"] in of:
                sys.exit(f"{path}: {layout}, round {each['round']} has {each['side']} twice")
            of[each["side"]] = each
    if ({number for _, number in rounds} != set(range(report["pairs"] + 1))
            or any(of.keys() != set(sides) for of in rounds.values())):
        sys.exit(f"{path}: {layout} is not {report['pairs']} rounds and a warm-up of {len(sides)} sides")
    del rounds[path, 0]
    return rounds


def show(layout: str, rounds: dict, sides: list[str]) -> None:
    load = {number: max(each["loadavg_before"][0] for each in of.values()) for number, of in rounds.items()}
    quiet = [number for number in rounds if load[number] < CORES]
    loads = [each["loadavg_before"][0] for of in rounds.values() for each in of.values()]
    first = next(iter(rounds.values()))
    print(f"\n## {layout}: load before a sample {min(loads):.0f} to {max(loads):.0f}; {len(quiet)} of "
          f"{len(rounds)} rounds quiet")
    for side in sorted(sides, key=lambda side: (side not in PYTHONS, side.partition("-")[0] == "recorded")):
        print(f"{side}:")
        for key, title in ROWS.items():
            if key not in first[side]:
                continue
            said = [spread([of[side][key] for of in rounds.values()], lambda v: f"{v:.3f}")]
            others = [each for each in PYTHONS if each in sides and each != side]
            if side in PYTHONS:
                others = [each for each in others if each == "pinned"]
            elif "-" in side and side.partition("-")[0] in sides:
                others.append(side.partition("-")[0])
            for other in others:
                if key in first[other]:
                    over = {number: of[other][key] / of[side][key] for number, of in rounds.items()}
                    said.append(f"{other} over it {spread(list(over.values()), times)}")
                    if key in (WALL, CPU) and quiet:
                        said[-1] += f", quiet {spread([over[number] for number in quiet], times)}"
            print(f"  {title}: " + "; ".join(said))
        if side not in PYTHONS:
            share = [100 * (1 - of[side][ENGINE] / of[side][CPU]) for of in rounds.values()]
            print(f"  Python's part of the CPU time end to end: {spread(share, lambda v: f'{v:.1f}%')}")


def sides_of(report: dict) -> list[str]:
    return list(dict.fromkeys(each["side"] for each in report["samples"]))


pool = sys.argv[1] == "--pool"
runs = [(path, json.loads(path.read_text())) for path in (Path(name).resolve() for name in sys.argv[1 + pool:])]
if len({path for path, _ in runs}) != len(runs):
    sys.exit("a run is named twice")
for path, report in runs:
    print(f"# {path.name}: {report['deck']}, {report['games']} games, {report['pairs']} rounds, "
          f"{report['binary']['label']} {report['binary']['sha1'][:8]}, {report['started']} to {report['ended']}")
    for layout in LAYOUTS:
        show(layout, rounds_of(path, report, layout, sides_of(report)), sides_of(report))
    print()
if pool:
    if len({json.dumps([report[key] for key in ("deck", "games", "binary")]) for _, report in runs}) != 1:
        sys.exit("not runs of one deck, one size and one binary")
    if len({json.dumps(report["admitted"], sort_keys=True) for _, report in runs}) != 1:
        sys.exit("not runs of the same exporters: they admitted others")
    common = [side for side in sides_of(runs[0][1]) if all(side in sides_of(report) for _, report in runs)]
    print(f"# The {len(runs)} runs of {runs[0][1]['deck']} as one, by the sides that each has")
    for layout in LAYOUTS:
        show(layout, {number: of for path, report in runs
                      for number, of in rounds_of(path, report, layout, sides_of(report)).items()}, common)
    print()
