"""without_rounds.py RUN1.json RUN2.json FIRST ...: how far a few rounds of the second run move the figures of two runs
of bench/goldfish_compare.py as one: CPU time end to end on one core, own shuffles, figures. All rounds, and then
without the second run's from FIRST on, for each FIRST; each time all of them and the quiet ones (every sample at a
one-minute load under 18). Medians of the rounds' ratios, unrounded but for the fifth digit. Then when each round of
the second run began and ended, in seconds from the first sample, by the samples' own durations alone: they have no
time stamps, and what lies between two samples is not in it. Nothing is timed."""
import json, sys
from statistics import median


def rounds(path):
    of = {}
    for each in json.load(open(path))["samples"]:
        if each["layout"] == "one_core":
            of.setdefault(each["round"], []).append(each)
    return of


def shown(name, chosen):
    cpu = [{each["side"]: each["end_to_end_cpu_s"] for each in of} for of in chosen]
    over = [median(of[side] / of["shuffled-figures"] for of in cpu) for side in ("pinned", "patched", "shuffled")]
    print(f"  {name}, {len(cpu)} rounds: {over[0]:.5g}x and {over[1]:.5g}x less than Python (pinned, patched), "
          f"{over[2]:.5g}x less than records")


first, second = map(rounds, sys.argv[1:3])
for start in (len(second), *map(int, sys.argv[3:])):
    print("all rounds" if start == len(second) else f"without rounds {start} to {len(second) - 1} of the second run")
    kept = [of for run, end in ((first, len(first)), (second, start)) for number, of in run.items() if 0 < number < end]
    shown("both runs", kept)
    shown("quiet", [of for of in kept if max(each["loadavg_before"][0] for each in of) < 18])
at = 0.0
for number, of in second.items():
    print(f"round {number}: {at:.0f} to {(at := at + sum(each['end_to_end_wall_s'] for each in of)):.0f} s, "
          f"load {max(each['loadavg_before'][0] for each in of):.1f}")
