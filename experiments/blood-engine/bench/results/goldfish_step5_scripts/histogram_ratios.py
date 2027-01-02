"""histogram_ratios.py RUN.json: of a run of histograms.py, by deck, how much more one way takes than another, round by
round: the median of the rounds' own ratios (least to most), which is not the ratio of the two ways' medians, printed
beside it. The warm-up is left out and nothing is timed."""
import json, sys
from statistics import median

for deck in json.load(open(sys.argv[1]))["decks"]:
    rounds = {}
    for each in deck["samples"]:
        if not each["warm_up"]:
            rounds.setdefault(each["round"], {})[each["way"]] = each
    print(f"{deck['deck']}: {len(rounds)} rounds")
    for way, other in (("sorted", "looked for"), ("looked for", "records")):
        for key in ("instructions", "cycles", "cpu_s"):
            more = [100 * (of[way][key] / of[other][key] - 1) for of in rounds.values()]
            medians = [median(of[side][key] for of in rounds.values()) for side in (way, other)]
            print(f"  {way} over {other}, {key}: {median(more):+.1f}% ({min(more):+.1f} to {max(more):+.1f}); "
                  f"of the medians {100 * (medians[0] / medians[1] - 1):+.1f}%")
