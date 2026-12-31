"""histograms.py ROUNDS OUT.json: two ways to count a histogram, by what the binary takes to send figures: "looked
for", the source as it is, where each game's value is looked for among those already found; and "sorted",
by_sorting.patch (beside this file) applied, where a turn's values are sorted and then counted. Each is built as the
listed binary is, in a new temporary folder that this run makes and takes away. 100,000 games of the binary's own
shuffles in the export's 16 chunks, one thread; the figures of either and the records of the first, in turn, the order
turned round every other round, after a warm-up. Printed: medians. OUT.json, a new file: every sample with its loads,
the warm-ups' marked. Every answer of figures must be the same bytes. From the repository root."""
import json, os, shutil, subprocess, sys, tempfile
from pathlib import Path
from statistics import median
BASE = Path("experiments/blood-engine"); sys.path[:0] = [str(BASE / "adapter"), str(BASE / "bench")]
import compare, compare_stages, goldfish_reference as r, goldfish_run, run
from goldfish_tables import tables_of
from goldfish_wire import encode, request_of

PATCH = (BASE / "bench/results/goldfish_step5_scripts/by_sorting.patch").resolve()
ENV = {**os.environ, "BLOOD_CACHE_DIR": str(Path.home() / ".blood/cache"), "BLOOD_TOOLCHAIN_AUTO": "0"}
KEYS = {"instructions": 1e9, "cycles": 1e9, "cpu_s": 1, "peak_bytes": 2**20}


def built(folder: Path, patched: bool) -> Path:
    shutil.copytree(BASE / "goldfish", folder, ignore=shutil.ignore_patterns("build"))
    if patched:
        subprocess.run(["git", "apply", "-p4", PATCH], cwd=folder, check=True)      # -p4: from this folder on
    subprocess.run([Path.home() / ".blood/bin/blood", "build", "--lto", "thin", "-o", "goldfish"], cwd=folder, env=ENV,
                   check=True, stdout=subprocess.DEVNULL)
    return folder / "goldfish"


out = open(sys.argv[2], "x")        # before anything is timed; whole at the end
with tempfile.TemporaryDirectory() as work:
    looked_for, sort = built(Path(work) / "a", False), built(Path(work) / "b", True)
    print("looked for: sha1", run.sha1(looked_for.read_bytes()), "; sorted: sha1", run.sha1(sort.read_bytes()))
    report = {**compare.machine(), "games": 100_000, "rounds": int(sys.argv[1]), "decks": [], "sha1": {
        "looked for": run.sha1(looked_for.read_bytes()), "sorted": run.sha1(sort.read_bytes())}}
    for deck_id in goldfish_run.PLAYS[goldfish_run.FIGURES]:
        deck = r.load(deck_id)
        tables, chunks = tables_of(deck.decklist, deck.context, deck.threshold), r.export_chunks(100_000)
        ways = {"looked for": (looked_for, "figures"), "sorted": (sort, "figures"), "records": (looked_for, "records")}
        samples, took, answers = [], {way: [] for way in ways}, set()
        for number in range(int(sys.argv[1]) + 1):
            for way in ways if number % 2 else reversed(ways):
                binary, answer = ways[way]
                done, found = compare_stages.timed(way, binary, encode(request_of(tables, chunks, answer=answer)))
                goldfish_run.times_of(done, len(chunks))
                if answer == "figures":
                    answers.add(found["answer_sha1"])
                samples.append({"way": way, "round": number, "warm_up": number == 0, **found})
                if number:
                    took[way].append(found)
        if len(answers) != 1:
            sys.exit(f"{deck_id}: the two ways send other figures")
        loads = [each["loadavg_before"][0] for each in sum(took.values(), [])]
        print(f"{deck_id}: load {min(loads):.0f} to {max(loads):.0f}")
        report["decks"].append({"deck": deck_id, "samples": samples})
        for way, timed in took.items():
            of = {key: median(each[key] for each in timed) / unit for key, unit in KEYS.items()}
            print(f"  {way}: instructions {of['instructions']:.3f} billion, cycles {of['cycles']:.3f} billion, CPU "
                  f"{of['cpu_s']:.3f} s, peak {of['peak_bytes']:.1f} MiB", flush=True)
with out:
    json.dump({**report, "ended": compare.timestamp()}, out, indent=1)
