"""summary.py RUNS ... : what step 4's tables say of runs of bench/goldfish_compare.py, off their samples. RUNS is a
run's JSON file, or some of one deck joined by "+", whose rounds are then pooled: every median is of all their rounds
together, never of the runs' medians. RUNS,RUNS: how the medians of the second differ from the first's. Nothing is
timed.

Of each layout: medians (least to most) of the four sides, the warm-up left out; the multiples, a Python over the
side, round by round; the same of the wall time end to end over the quiet rounds alone, and, of pooled runs, for each
run; the multiples by the sides' medians alone; Python's part of Blood's CPU time end to end, a sample's whole less
its binaries'. A round is quiet by the rule of goldfish_step2_scripts/quiet.py: each of its samples, the four sides',
was taken at a one-minute load under 18, the machine's cores. A figure is rounded once, from the median itself: "104x
(103.7x)" is the median to a whole number and to a place more, neither made from the other.

It stops at a run that is not whole (each side once in each round and layout), a round that is there twice, a run
given twice, and runs pooled that did not measure the same: the deck, the games and pairs, the binary (label, flags
and sha1), the Python, each side's exporter, the games each side was let in by (their digest, and that of the patched
Python's further ones) and the results."""
import json, sys
from pathlib import Path
from statistics import median

CORES = 18
SIDES = {"pinned": "Python, pinned", "patched": "Python, patched", "shuffled": "Blood, its own shuffles",
         "recorded": "Blood, Python's games"}
PYTHONS, BLOODS = ("pinned", "patched"), ("shuffled", "recorded")
LAYOUTS = ("one_core", "processes")
CPU, WHOLE, WALL, PEAK = "engine_cpu_s", "end_to_end_cpu_s", "end_to_end_wall_s", "end_to_end_peak_mib"
OWN, ASKS = "peak_mib", "driver_peak_mib"
FIGURES = {CPU: "Engine alone, CPU s", WHOLE: "End to end, CPU s", WALL: "End to end, wall s", PEAK: "End to end, peak "
           "memory, MiB, the processes' peaks added, an upper bound", OWN: "Peak memory of what plays, MiB",
           ASKS: "Peak memory of the Python process that asks, MiB"}


def read(path: str) -> dict:
    """A run's rounds by layout and number, each its samples by side."""
    with open(path) as file:
        report = json.load(file)
    if report["cpu_count"] != CORES:
        sys.exit(f"{path}: {report['cpu_count']} cores, not {CORES}")
    rounds, results = {layout: {} for layout in LAYOUTS}, {}
    for each in report["samples"]:
        sides = rounds[each["layout"]].setdefault(each["round"], {})
        if each["side"] in sides:
            sys.exit(f"{path}: {each['layout']}, round {each['round']} has {each['side']} twice")
        sides[each["side"]] = each
        results.setdefault(each["side"], set()).add(each["fingerprint"])
    for layout, found in rounds.items():
        if found.keys() != set(range(report["pairs"] + 1)) or any(sides.keys() != SIDES.keys()
                                                                  for sides in found.values()):
            sys.exit(f"{path}: {layout} is not {report['pairs']} rounds and a warm-up of the four sides")
        del found[0]
    let_in = {side: dict(report["admitted"][side]) for side in SIDES}
    return {"started": report["started"], "rounds": rounds, "alike": {
        **{key: report[key] for key in ("deck", "games", "pairs", "binary", "python")}, "results": results,
        "exporters": {side: by.pop("exporter_sha1") for side, by in let_in.items()}, "admitted games": let_in}}


def pooled(asked: str) -> tuple[list[str], dict]:
    """The runs' names, and by layout all their rounds, by the run's place and the round's number."""
    paths = asked.split("+")
    runs = [read(path) for path in paths]
    if len({run["started"] for run in runs}) < len(runs):
        sys.exit(f"{asked}: one run twice")
    for path, run in zip(paths, runs):
        for key, value in run["alike"].items():
            if value != runs[0]["alike"][key]:
                sys.exit(f"{path}: other {key} than {paths[0]}")
    return [Path(path).stem for path in paths], {
        layout: {(place, number): sides for place, run in enumerate(runs)
                 for number, sides in run["rounds"][layout].items()} for layout in LAYOUTS}


def is_quiet(sides: dict) -> bool:
    return all(each["loadavg_before"][0] < CORES for each in sides.values())


def times(ratio: float, whole: bool = False) -> str:
    size = max(ratio, 1 / ratio)
    places = 0 if size >= 99.95 or whole and size >= 9.95 else 1 if size >= 9.995 or whole else 2
    said = f"{size:.{places}f}"
    return f"{'-' if ratio < 1 and float(said) != 1 else ''}{said}x"


def spread(values: list, form) -> str:
    return f"{form(median(values))} ({form(min(values))} to {form(max(values))})"


def seconds(key: str, values: list) -> str:
    places = 1 if key.endswith("mib") else 2 if median(values) >= 10 else 3
    return spread(values, lambda value: f"{value:.{places}f}")


def of_side(rounds: dict, side: str, key: str) -> list:
    return [sides[side][key] for sides in rounds.values()]


def over(rounds: dict, python: str, side: str, key: str) -> list:
    return [sides[python][key] / sides[side][key] for sides in rounds.values()]


def quoted(rounds: dict, side: str, key: str) -> str:
    """Over pinned and patched Python, to a whole number and closer."""
    medians = [median(over(rounds, python, side, key)) for python in PYTHONS]
    return " and ".join(times(each, whole=True) for each in medians) + f" ({', '.join(map(times, medians))})"


def loads(rounds: dict) -> str:
    found = [each["loadavg_before"][0] for sides in rounds.values() for each in sides.values()]
    return f"load {min(found):.1f} to {max(found):.1f}"


def walls(title: str, rounds: dict) -> None:
    """The wall time end to end over all the rounds, then over the quiet ones."""
    for kind, group in (("all", rounds), ("quiet", {at: sides for at, sides in rounds.items() if is_quiet(sides)})):
        said = f"{title}, wall end to end, {kind} rounds: {len(group)}"
        print(said + "".join([f", {loads(group)}"] + [
            f"; {side} over pinned {spread(over(group, 'pinned', side, WALL), times)}, over patched "
            f"{spread(over(group, 'patched', side, WALL), times)}, quoted {quoted(group, side, WALL)}"
            for side in BLOODS]) if group else said)


def tables(asked: str) -> None:
    names, layouts = pooled(asked)
    for layout, rounds in layouts.items():
        print(f"\n## {' + '.join(names)}, {layout}, {len(rounds)} rounds, {loads(rounds)} before a sample\n")
        print("| |", " | ".join(SIDES.values()), "|\n|---|---|---|---|---|")
        for key, title in FIGURES.items():
            print(f"| {title} |", " | ".join(seconds(key, of_side(rounds, side, key)) for side in SIDES), "|")
            for number, python in enumerate(PYTHONS, 1):
                print(f"| over {python} " + "| " * number + "|", " | ".join(
                    spread(over(rounds, python, side, key), times) for side in list(SIDES)[number:]), "|")
        print()
        for side in BLOODS:
            print(f"{side}, over pinned and patched:", "; ".join(
                f"{key} {quoted(rounds, side, key)}, by the sides' medians " + ", ".join(times(
                    median(of_side(rounds, python, key)) / median(of_side(rounds, side, key))) for python in PYTHONS)
                for key in FIGURES))
            samples = [sides[side] for sides in rounds.values()]
            parts = [each[WHOLE] - each[CPU] for each in samples]
            shares = [100 * part / each[WHOLE] for part, each in zip(parts, samples)]
            print(f"{side}: Python's part of the CPU time end to end: {median(shares):.0f}%, "
                  + spread(shares, lambda share: f"{share:.1f}%") + ", s " + spread(parts, lambda part: f"{part:.3f}"))
        walls("together" if len(names) > 1 else "the run", rounds)
        for place, name in enumerate(names if len(names) > 1 else []):
            walls(name, {at: sides for at, sides in rounds.items() if at[0] == place})


def moved(first: str, second: str) -> None:
    (was, before), (names, now) = pooled(first), pooled(second)
    print(f"\n## {' + '.join(names)} beside {' + '.join(was)}")

    def change(values) -> str:
        old, new = map(median, values)
        return f"{100 * (new / old - 1):+.1f}%"
    for layout in LAYOUTS:
        both = before[layout], now[layout]
        for key in (CPU, WHOLE, PEAK, OWN):
            print(f"{layout}, {key}:", ", ".join(
                f"{side} {change(of_side(rounds, side, key) for rounds in both)}" for side in SIDES))
            for side in BLOODS:
                print(f"  {side}, by pairs:", ", ".join(
                    f"over {python} {' to '.join(times(median(over(rounds, python, side, key))) for rounds in both)} "
                    f"({change(over(rounds, python, side, key) for rounds in both)})" for python in PYTHONS))


for each in sys.argv[1:]:
    moved(*each.split(",")) if "," in each else tables(each)
