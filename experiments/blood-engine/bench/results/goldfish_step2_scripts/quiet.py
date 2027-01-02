"""quiet.py COMPARE_JSON ... (bench/goldfish_compare.py): the wall time end to end by the load, for each layout of each
run. One rule for all of them: a round is quiet where every one of its samples, the four sides', was taken at a 1-minute
load under 18, this machine's cores; every other round is not. A multiple is a Python over the side, round by round; the
median of the group's rounds, then the least and the most."""
import json, sys
from statistics import median

CORES = 18
for path in sys.argv[1:]:
    report = json.load(open(path))
    assert report["cpu_count"] == CORES
    print(f"{path.rsplit('/', 1)[-1]}, {report['binary']['label']}, begun {report['started']}")
    for layout in report["figures"]:
        rounds = {}
        for sample in report["samples"]:
            if sample["layout"] == layout and sample["round"]:          # round 0 warms up
                rounds.setdefault(sample["round"], {})[sample["side"]] = sample
        print(f"  {layout}")
        for title, is_quiet in (("quiet", True), ("not", False)):
            group = {n: sides for n, sides in rounds.items()
                     if all(each["loadavg_before"][0] < CORES for each in sides.values()) is is_quiet}
            if not group:
                print(f"    {title}: no round")
                continue
            loads = [each["loadavg_before"][0] for sides in group.values() for each in sides.values()]
            print(f"    {title}: {len(group)} rounds ({', '.join(map(str, sorted(group)))}), load {min(loads):.1f} to "
                  f"{max(loads):.1f}")
            for side in ("shuffled", "recorded"):
                for python in ("pinned", "patched"):
                    over = [sides[python]["end_to_end_wall_s"] / sides[side]["end_to_end_wall_s"]
                            for sides in group.values()]
                    print(f"      {side} over {python}: {median(over):.2f}x ({min(over):.2f}x to {max(over):.2f}x)")
