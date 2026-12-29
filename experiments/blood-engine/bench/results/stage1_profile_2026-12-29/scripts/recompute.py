"""recompute.py RESULTS_DIR ENGINE_DIR: the figures of results.md's section on stage 1's profile, off this folder's raw
files. RESULTS_DIR is bench/results/, ENGINE_DIR the sources of commit f7ee7534 (engine/). Shares: each sample's cause as
classify2.py tells it, a share a run, then the runs' median, least and most."""
import collections, gzip, json, pathlib, re, statistics as st, sys, tempfile
results, engine = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
here = results / "stage1_profile_2026-12-29"
DECKS = ("anvil-chorus", "zada-hedron-grinder", "broodfire-hatchery")
GROUPS = {"name lookup": ("name lookup", "name lookup, inlined"), "allocate, free, drop": ("allocate, free, drop",),
          "copies": ("copies", "copies, inlined"), "payment": ("payment",), "shuffle": ("shuffle",)}

def spread(values): return f"{st.median(values):+.1%} ({min(values):+.1%} to {max(values):+.1%})"

with tempfile.TemporaryDirectory() as scratch:
    folders = []
    for name in ("sample", "sample2"):
        folder = pathlib.Path(scratch, name); folder.mkdir(); folders.append(str(folder))
        for packed in (here / name).glob("*.gz"): (folder / packed.stem).write_bytes(gzip.decompress(packed.read_bytes()))
    sys.argv[1:] = [",".join(folders), str(engine)]
    sys.path.insert(0, str(pathlib.Path(__file__).parent))
    import classify2
    print("== Shares of stage 1's samples: median of the runs (least to most); all samples pooled")
    for deck in DECKS:
        runs = []
        for path in classify2.files(deck):
            causes = collections.Counter()
            for n, frames in classify2.load(path): causes[classify2.cause(frames)] += n
            runs.append(causes)
        sizes = [sum(causes.values()) for causes in runs]
        print(f"{deck}: {len(runs)} runs of {min(sizes)} to {max(sizes)} samples")
        for group, causes in GROUPS.items():
            shares = [sum(run[cause] for cause in causes) / size for run, size in zip(runs, sizes)]
            pooled = sum(run[cause] for run in runs for cause in causes) / sum(sizes)
            print(f"  {group:22} {st.median(shares):.1%} ({min(shares):.1%} to {max(shares):.1%}); {pooled:.1%}")

print("== Allocations a game (heap_counts.txt)")
for line in (here / "heap_counts.txt").read_text().splitlines():
    if found := re.match(r"(\S+) games (\d+) heap_allocs (\d+) .*heap_bytes (\d+)", line):
        if found[1] in DECKS: print(f"{found[1]}: {int(found[3]) / int(found[2]):.1f}, {int(found[4]) / int(found[2]) / 1000:.1f} kB")

def timed(file, base):
    """Each label against ``base`` in the same run: cycles and CPU, and each label's spread."""
    rows = [json.loads(line) for line in (here / file).read_text().splitlines()]
    loads = [row["load_before"] for row in rows]
    print(f"== {file}, against {base} run by run: median (least to most); load {min(loads):.0f} to {max(loads):.0f}")
    by = {(row["deck"], row["label"], row["run"]): row for row in rows}
    numbers = sorted({row["run"] for row in rows})
    for label in dict.fromkeys(row["label"] for row in rows):
        for deck in DECKS:
            ours = [by[deck, label, n] for n in numbers]; theirs = [by[deck, base, n] for n in numbers]
            print(f"{label:9} {deck:20} n={len(ours)} CPU median {st.median(row['cpu_s'] for row in ours):.2f} s; "
                  + "; ".join(f"{key} {spread([a[key] / b[key] - 1 for a, b in zip(ours, theirs)])}, "
                              f"most over least {max(row[key] for row in ours) / min(row[key] for row in ours) - 1:.1%}"
                              for key in ("cycles", "cpu_s", "instructions"))
                  + f"; same answer {len({row['response_sha1'] for row in ours + theirs}) == 1}")

timed("build_flags_run1.jsonl", "stage1")
timed("build_flags_run1.jsonl", "thin")
timed("ids_experiment_run1.jsonl", "stage1")

print("== A lookup, ns, by kind of table: median (least to most) of the runs (probe_lookups.txt)")
runs = [re.findall(r"(\S+) (\d+)(?=  |$)", line.split("lookup: ")[1]) for line in
        (here / "probe_lookups.txt").read_text().splitlines() if "picoseconds a lookup" in line]
for place, (kind, _) in enumerate(runs[0]):
    values = [int(run[place][1]) / 1000 for run in runs]
    print(f"{kind}: {st.median(values):.2f} ({min(values):.2f} to {max(values):.2f}), n={len(values)}")

print("== The threads probe, wall ms, by threads (probe_threads.txt)")
walls = collections.defaultdict(list)
for threads, wall in re.findall(r"threads (\d+) .*wall_ms (\d+)", (here / "probe_threads.txt").read_text()): walls[threads].append(int(wall))
for threads, values in walls.items(): print(f"{threads}: {st.median(values)} ({min(values)} to {max(values)}), n={len(values)}")

print("== Blood's one-core CPU over 7 samples, most over least (compare_867d9008_0914dc2b_run2.json)")
for deck in json.loads((results / "compare_867d9008_0914dc2b_run2.json").read_text())["decks"]:
    cpu = [each["binaries"][0]["cpu_s"] for each in deck["samples"] if each["side"] == "blood_one_core" and not each["warm_up"]]
    print(f"{deck['deck']}: {max(cpu) / min(cpu) - 1:.1%}, n={len(cpu)}")
