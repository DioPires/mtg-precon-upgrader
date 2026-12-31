"""parts_summary.py ADAPTER.json PHASES.json QUIET.json: the tables of step 5's first subsection, off the samples of
adapter_parts.py and binary_phases.py, the warm-up round left out; medians (least to most). Nothing is timed.

A share is of the same sample's whole, Python's CPU and the binary's. What the parts leave out is the whole of their
own sample less all of them. A ceiling is arithmetic, no prediction: made sample by
sample, own shuffles, and the median taken of the samples. Each takes the CPU that a run of 16 games takes (the start,
the request read, the tables made) and the share of the answer's writing in the profile of the listed flags
(goldfish_profile_step5_DECK_run1.txt beside ADAPTER.json) out of the binary's CPU, and calls the rest the play.
QUIET.json is a report of goldfish_compare.py on a quiet machine, of one of the decks: its ceilings are made of its own
samples, and that of the conversion is scaled, by the conversion's share of Python's CPU in ADAPTER.json."""
import json, re, sys
from pathlib import Path
from statistics import median

adapter, phases = (json.load(open(path)) for path in sys.argv[1:3])
quiet = json.load(open(sys.argv[3]))
DECKS = list(dict.fromkeys(each["deck"] for each in phases["samples"]))
BINARY = "the binary waited for, its answer read off the pipe"


def spread(values, places=3) -> str:
    return f"{median(values):.{places}f} ({min(values):.{places}f} to {max(values):.{places}f})"


def of(deck, deals, mode) -> list[dict]:
    return [each for each in adapter["samples"] if each["round"] and [each["deck"], each["deals"], each["mode"]] == [
        deck, deals, mode]]


def by_part(sample, key) -> dict:
    found = {}
    for part in sample["parts"]:
        found[part["part"]] = found.get(part["part"], 0) + part.get(key, 0)
    return found


for number, report in enumerate((adapter, phases)):
    loads = [each["load_before"] for each in report["samples"] if each["round"]]
    print(("adapter_parts" if not number else "binary_phases"), report["started"], "to", report["ended"],
          f"load before a sample {min(loads):.1f} to {max(loads):.1f}")
for deals in ("shuffled", "recorded"):
    for deck in DECKS:
        parts, bare, free = (of(deck, deals, mode) for mode in ("parts", "plain", "no_gc"))
        modes = ("plain", "parts", "no_gc", "memory")
        prints = {each["fingerprint"] for mode in modes for each in of(deck, deals, mode)}
        whole = [each["cpu_s"] + each["binary_cpu_s"] for each in parts]
        print(f"\n## {deck}, {deals}: {len(parts)} samples; {len(prints)} result; request {parts[0]['request_bytes']} "
              f"letters, answer {parts[0]['answer_bytes']}")
        loads = [each["load_before"] for each in parts + bare]
        print(f"load {min(loads):.1f} to {max(loads):.1f}")
        for title, group in (("plain", bare), ("parts", parts), ("no_gc", free)):
            print(f"{title}: CPU s, Python {spread([e['cpu_s'] for e in group])}, binary "
                  f"{spread([e['binary_cpu_s'] for e in group])}, both "
                  f"{spread([e['cpu_s'] + e['binary_cpu_s'] for e in group])}; wall s "
                  f"{spread([e['wall_s'] for e in group])}; "
                  f"Python's highest resident MiB {spread([e['peak_rss_mib'] for e in group], 1)}")
        by_round = {each["round"]: each["cpu_s"] for each in bare}
        print("parts over plain, round by round, Python's CPU: "
              + spread([100 * (e["cpu_s"] / by_round[e["round"]] - 1) for e in parts], 1) + "%; a reading takes "
              + spread([e["reading_us"] for e in parts], 1) + f" us, {len(parts[0]['parts'])} of them")
        print("| Part | CPU s | share of the whole CPU | collector, wall s | wall s |\n|---|---|---|---|---|")
        cpu, wall, collector = ([by_part(e, key) for e in parts] for key in ("cpu_s", "wall_s", "collector_s"))
        for part in sorted(cpu[0], key=lambda part: -median(e[part] for e in cpu)):
            print(f"| {part} | {spread([e[part] for e in cpu], 4)} | "
                  f"{spread([100 * e[part] / w for e, w in zip(cpu, whole)], 1)}% | "
                  f"{median(e[part] for e in collector):.4f} | {spread([e[part] for e in wall], 4)} |")
        print(f"| what the parts leave out | {spread([e['cpu_s'] - sum(c.values()) for e, c in zip(parts, cpu)], 5)} "
              f"| | | "
              f"{spread([e['wall_s'] - sum(c.values()) for e, c in zip(parts, wall)], 5)} |")
        print(f"| the binary | {spread([e['binary_cpu_s'] for e in parts], 4)} | "
              f"{spread([100 * e['binary_cpu_s'] / w for e, w in zip(parts, whole)], 1)}% | | in the row that waits |")
        print("outside this clock, CPU s: imports", spread([e["imports_cpu_s"] for e in parts]), "; the deck loaded",
              spread([e["deck_loaded_cpu_s"] for e in parts]))
        memory = of(deck, deals, "memory")
        print(f"memory, tracemalloc, {len(memory)} samples: after each part MiB held; the most within it")
        for place, part in enumerate(memory[0]["parts"]):
            rows = [each["parts"][place] for each in memory]
            print(f"  {median(r['held_mib'] for r in rows):6.1f}; {median(r['most_mib'] for r in rows):6.1f}  "
                  + part["part"] + (f": {part['unreachable']} objects" if "unreachable" in part else ""))
        print("resident, highest so far, MiB, without tracemalloc: before the clock",
              spread([e["rss_before_mib"] for e in parts], 1))
        for place, part in enumerate(parts[0]["parts"]):
            print(f"  {median(e['parts'][place]['peak_rss_mib'] for e in parts):6.1f}  {part['part']}")
        alone = of(deck, deals, "pieces")
        print(f"pieces, {len(alone)} samples, CPU s")
        for place, part in enumerate(alone[0]["parts"]):
            print(f"  {spread([e['parts'][place]['cpu_s'] for e in alone], 4)}  {part['part']}")
print("\n## The binary by itself")
for deck in DECKS:
    print(deck)
    for title in ("least", "own", "recorded", "more"):
        rows = [e for e in phases["samples"] if e["round"] and [e["deck"], e["request"]] == [deck, title]]
        print(f"  {title}: n {len(rows)}; CPU {spread([e['cpu_s'] for e in rows], 4)}; wall "
              f"{spread([e['wall_s'] for e in rows], 4)}; loops, wall {spread([e['loops_s'] for e in rows], 4)}; the "
              f"longest chunk's {median(e['longest_loop_s'] for e in rows):.4f}; CPU less loops "
              f"{spread([e['cpu_s'] - e['loops_s'] for e in rows], 4)}; answer {rows[0]['answer_bytes']} bytes; peak "
              f"{median(e['peak_mib'] for e in rows):.1f} MiB")

print("\n## no_gc over plain, round by round, both processes' CPU; in parts, the collector's share of the whole, "
      "both by the wall clock")
for deck in DECKS:
    for deals in ("shuffled", "recorded"):
        bare, free = ({e["round"]: e["cpu_s"] + e["binary_cpu_s"] for e in of(deck, deals, mode)}
                      for mode in ("plain", "no_gc"))
        print(f"{deck}, {deals}: {spread([100 * (free[n] / bare[n] - 1) for n in bare], 1)}%; "
              + spread([100 * sum(p.get("collector_s", 0) for p in e["parts"]) / e["wall_s"]
                        for e in of(deck, deals, "parts")], 1) + "%")

print("\n## Ceilings: the whole's CPU over what would be left of it, and the share that goes")
TEXT = ("the answer's bytes made text", "the answer parsed (json.loads)", BINARY)
CHECKS = ("each value held against the contract (held)", "each game's rules checked (game_fault)")
OBJECTS = ("the games made objects (Game)", "the games made the chunks' figures (chunk_of)")
THREADS = 16
for deck in DECKS:
    said = (Path(sys.argv[1]).parent / f"goldfish_profile_step5_{deck}_run1.txt").read_text()
    written = float(re.search(r"== lto: .*?([0-9.]+)% \([^)]*\)  the answer written", said, re.S)[1]) / 100
    least = median(e["cpu_s"] for e in phases["samples"] if e["round"] and [e["deck"], e["request"]] == [deck, "least"])
    goes = {}
    for sample in of(deck, "shuffled", "parts"):
        cpu, binary = by_part(sample, "cpu_s"), sample["binary_cpu_s"]
        whole = sample["cpu_s"] + binary
        text, checks, objects = (sum(cpu[name] for name in names) for names in (TEXT, CHECKS, OBJECTS))
        writing = written * binary
        play = binary - writing - least
        for title, less in (
                ("the answer's conversion in Python free: text, parsing, checks, objects, chunks' figures",
                 text + checks + objects),
                ("the checks of the answer alone free: held and game_fault", checks),
                ("held alone free", cpu[CHECKS[0]]),
                ("all of Python's part free", sample["cpu_s"]),
                ("the answer of half the bytes, the same values: writing, reading, text and parsing halved",
                 (text + writing) / 2),
                ("the answer of half the values: the checks halved too", (text + writing + checks) / 2),
                ("the binary's play free", play),
                (f"wall alone, by CPU seconds: the play spread over {THREADS} threads evenly",
                 play * (1 - 1 / THREADS)),
                ("the tables, both checks of the request and its tables made ready for JSON free",
                 sum(cpu[name] for name in cpu if name.startswith(("the tables made", "the request checked"))))):
            goes.setdefault(title, []).append((whole / (whole - less), 100 * less / whole))
    print(f"{deck}: written {100 * written:.1f}% of the binary's, a run of 16 games {least:.4f} s")
    for title, rows in goes.items():
        print(f"  {median(row[0] for row in rows):.2f}x, {median(row[1] for row in rows):.1f}%  {title}")
    if deck == quiet["deck"]:
        shares = [sum(by_part(e, "cpu_s")[name] for name in TEXT + CHECKS + OBJECTS) / e["cpu_s"]
                  for e in of(deck, "shuffled", "parts")]
        rows = [(e["end_to_end_cpu_s"], e["engine_cpu_s"]) for e in quiet["samples"]
                if e["round"] and [e["layout"], e["side"]] == ["one_core", "shuffled"]]
        loads = [e["loadavg_before"][0] for e in quiet["samples"] if e["round"] and e["layout"] == "one_core"]
        print(f"  the quiet run, {quiet['started']}, {len(rows)} rounds, load {min(loads):.0f} to {max(loads):.0f}: "
              f"Python {median(whole - b for whole, b in rows):.3f} s, the binary {median(b for _, b in rows):.3f} s, "
              f"Python's share {median(100 * (1 - b / whole) for whole, b in rows):.1f}%")
        for title, less in (("all of Python's part free", lambda whole, b: whole - b),
                            (f"the conversion free, scaled: {100 * median(shares):.1f}% of Python's part",
                             lambda whole, b: median(shares) * (whole - b)),
                            ("the binary's play free", lambda _, b: b * (1 - written) - least)):
            print(f"    {median(whole / (whole - less(whole, b)) for whole, b in rows):.2f}x, "
                  f"{median(100 * less(whole, b) / whole for whole, b in rows):.1f}%  {title}")
print("\n## The laps before the binary, own shuffles, share of the whole CPU")
for deck in DECKS:
    rows = [(by_part(e, "cpu_s"), e["cpu_s"] + e["binary_cpu_s"]) for e in of(deck, "shuffled", "parts")]
    for title, names in (("the tables made", ("the tables made (tables_of)",)),
                         ("the first check", ("the request checked as it is made",)),
                         ("the second, and the tables made ready for JSON",
                          ("the request checked again as it is sent",)),
                         ("both laps of the request", ("the request checked as it is made",
                                                       "the request checked again as it is sent"))):
        print(f"{deck}: {spread([100 * sum(cpu[name] for name in names) / whole for cpu, whole in rows], 2)}%  {title}")
    second, first = (median(cpu[name] for cpu, _ in rows) for name in (
        "the request checked again as it is sent", "the request checked as it is made"))
    print(f"{deck}: the second lap's median less the first's {1000 * (second - first):.1f} ms")
print("\n## The profile: the groups' rounded medians added; each run's own shares add up to 100%")
for deck in DECKS:
    said = (Path(sys.argv[1]).parent / f"goldfish_profile_step5_{deck}_run1.txt").read_text()
    for build in ("plain", "lto"):
        groups = re.search(rf"== {build}: .*?ACROSS", said, re.S)[0]
        print(f"{deck}, {build}: {sum(map(float, re.findall(r'^ +([0-9.]+)% [(]', groups, re.M))):.1f}%")
