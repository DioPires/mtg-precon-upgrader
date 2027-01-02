"""left_out.py: what of the gain of change C's two groups Python could have by leaving the same work out, as arithmetic
on the raw files of the runs, unrounded: the medians of the pairs' ratios of cycles multiplied, the multiples of the
quiet rounds against Python, and the binary's share of the CPU time end to end. Then what goes with it: the part of
sets-1's fall in instructions that is work left out, what fetches-1 saved for each card of the library, and the
seconds behind the wall times with 16 processes. Nothing is timed. From the repository root."""
import json, re
from collections import defaultdict
from math import prod
from pathlib import Path
from statistics import median

RESULTS = Path("experiments/blood-engine/bench/results")
DECKS = ("anvil-chorus", "zada-hedron-grinder", "broodfire-hatchery")
CPU, WALL, BLOOD = "end_to_end_cpu_s", "end_to_end_wall_s", "shuffled-figures"
QUIET = 18          # a one-minute load under this before every sample of a round
BEFORE = {"passes-1": "insert-1", "tries-1": "passes-1", "payable-1": "tries-1", "fetches-1": "payable-1",
          "zones-1": "fetches-1", "library-1": "zones-1", "sets-1": "library-1"}
NOISE = {("anvil-chorus", label) for label in ("zones-1", "library-1", "sets-1")}       # counted as no gain there
FIRST = {"at the least": ("tries-1", "payable-1"), "at the most": ("passes-1", "tries-1", "payable-1")}
ROWS = {"(i) fetches-1 and zones-1": ("fetches-1", "zones-1"),
        "(ii) and all of sets-1": ("fetches-1", "zones-1", "sets-1"),
        "(iii) and library-1": ("fetches-1", "zones-1", "sets-1", "library-1")}


def read(name: str) -> dict:
    return json.loads((RESULTS / f"{name}.json").read_text())


def paired(label: str, deck: str) -> dict:
    """The figures of the label's pairs against the one before it."""
    decks = read(f"goldfish_pairs_step5_{BEFORE[label]}_{label}_run1")["decks"]
    return next(each["figures"] for each in decks if each["deck"] == deck)


def gain(labels: tuple[str, ...], deck: str) -> float:
    """How many times fewer cycles the labels gave, multiplied."""
    return prod(1 / paired(label, deck)["cycles"]["change"]["median"] for label in labels if (deck, label) not in NOISE)


def share(deck: str) -> float:
    """The binary's of the CPU time end to end, in the median of the samples without the warm-up."""
    return median(each["binary_cpu_s"] / (each["binary_cpu_s"] + each["cpu_s"])
                  for each in read("goldfish_figures_parts_step5_sets-1_run1")["samples"]
                  if each["deck"] == deck and each["mode"] == "parts" and each["round"])


def rounds(deck: str, label: str, layout: str) -> list[dict]:
    """The run's rounds without the warm-up: a sample of each side."""
    found = defaultdict(dict)
    for each in read(f"goldfish_compare_step5_{label}_{deck}_run1")["samples"]:
        if each["layout"] == layout and each["round"]:
            found[each["round"]][each["side"]] = each
    return list(found.values())


def over_python(deck: str, python: str) -> float:
    """The median of the quiet rounds' multiples of the exporter over sets-1, CPU time on one core."""
    return median(of[python][CPU] / of[BLOOD][CPU] for of in rounds(deck, "sets-1", "one_core")
                  if max(each["loadavg_before"][0] for each in of.values()) < QUIET)


def least(form: str, deck: str) -> float:
    """The form's fewest instructions of 100,000 games, billion, of its three runs."""
    told = (RESULTS / f"goldfish_line_trial_step5_{form}_run1.txt").read_text()
    return min(map(float, re.search(rf"  {deck}: .*\n    {form}: instructions ([\d., ]+);", told)[1].split(", ")))


def worked(deck: str, what: str) -> float:
    told = (RESULTS / "goldfish_line_work_step5_run1.txt").read_text().partition(f"\n{deck}\n")[2]
    return float(re.search(rf"  {what}: ([\d.]+)", told)[1])


def table(title: str, cells) -> None:
    print(f"{title}: " + " / ".join(cells))


if __name__ == "__main__":
    print(", ".join(DECKS))
    table("The binary's share", (f"{share(deck):.4f}" for deck in DECKS))
    firsts = {name: {deck: gain(labels, deck) for deck in DECKS} for name, labels in FIRST.items()}
    for name, of in firsts.items():
        table(f"The first group's part, {name}", (f"{of[deck]:.4f}" for deck in DECKS))
    for python in ("pinned", "patched"):
        table(f"Measured over the {python} exporter", (f"{over_python(deck, python):.2f}" for deck in DECKS))
    for row, labels in ROWS.items():
        print(row)
        table("  fewer cycles", (f"{gain(labels, deck):.4f}" for deck in DECKS))
        for python in ("pinned", "patched"):
            for name, of in {"this group alone": dict.fromkeys(DECKS, 1.0), **{
                    f"both groups, the first {name}": of for name, of in firsts.items()}}.items():
                table(f"  over the {python} exporter without it, {name}", (
                    f"{over_python(deck, python) / (1 + share(deck) * (gain(labels, deck) * of[deck] - 1)):.2f}"
                    for deck in DECKS))
    print("sets-1's fall in instructions: library-1's form, sets-1's without its passing over, sets-1's, billion")
    for deck in DECKS:
        before, without, now = (least(f"lines-{form}", deck) for form in "cfg")
        print(f"  {deck}: {before}, {without}, {now}: {100 * (without - now) / (before - now):.1f}% is work left out")
    print("fetches-1: for each card of the library that is no longer put into a set; instructions a cycle")
    for deck in DECKS:
        cards = 100_000 * worked(deck, "assembly with an open slot") * worked(deck, "cards: library")
        (cycles, left), (instructions, still) = (
            [paired("fetches-1", deck)[measure][side]["median"] for side in ("before", "now")]
            for measure in ("cycles", "instructions"))
        print(f"  {deck}: {(cycles - left) / cards:.2f} cycles, {(instructions - still) / cards:.2f} instructions; "
              f"{instructions / cycles:.2f} before, {still / left:.2f} now, "
              f"{(instructions - still) / (cycles - left):.2f} of what is gone")
    print("Wall time with 16 processes, s, all 10 rounds: pinned, patched, Blood; the multiples over Blood")
    for deck in DECKS:
        for label in ("payable-1", "sets-1"):
            of = rounds(deck, label, "processes")
            seconds = {side: median(each[side][WALL] for each in of) for side in ("pinned", "patched", BLOOD)}
            over = [median(each[side][WALL] / each[BLOOD][WALL] for each in of) for side in ("pinned", "patched")]
            print(f"  {deck}, {label}: " + ", ".join(f"{each:.3f}" for each in seconds.values())
                  + "; " + ", ".join(f"{each:.2f}x" for each in over))
