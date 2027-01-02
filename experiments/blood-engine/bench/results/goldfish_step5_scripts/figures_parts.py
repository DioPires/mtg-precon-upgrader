"""figures_parts.py LABEL OUT.json REPEATS [DECK ...]: how the CPU and the wall time of an end-to-end run on one core
divide where the binary sends figures: adapter_parts.py's clock, laps and rounds, for the export's 10,000 games in 16
chunks on the binary's own shuffles. Each sample is a process of its own; a round takes every deck and mode once, and
turns the order round at every other. Round 0 is a warm-up. From the repository root. Nothing of the adapter is changed.
The modes:

plain   the adapter's own functions, as the benchmark calls them, with a clock at the start and the end alone
parts   the same statements, of goldfish_run.played, run.started and goldfish_wire.decoded, written out here with a
        reading of the clocks after each; what they return is held against the plain one's by its fingerprint

After the samples the table: medians (least to most), a share of the same sample's whole, Python's CPU and the binary's;
"what the parts leave out" is the whole of a sample less all of its parts."""
import json, os, resource, subprocess, sys, time
from datetime import UTC, datetime
from pathlib import Path
from statistics import median
from adapter_parts import DECKS, MIB, Laps, cpu_of

BINARY = "the binary waited for, its answer read off the pipe"


def plain(deck, deals, binary, exporter):
    import goldfish_merge, goldfish_run
    from goldfish_tables import tables_of
    from goldfish_wire import request_of

    def play():
        request = request_of(tables_of(deck.decklist, deck.context, deck.threshold), deals, answer="figures")
        return list(map(goldfish_merge.chunk_of_either, goldfish_run.played(binary, request).answer.chunks))
    return exporter.merge_goldfish_stats(play())


def in_parts(deck, deals, binary, exporter, laps, sizes):
    import goldfish_figures as f, goldfish_merge, goldfish_run, goldfish_wire as w, run, wire
    from goldfish_tables import tables_of
    lap = laps.lap
    tables = tables_of(deck.decklist, deck.context, deck.threshold)
    lap("the tables made (tables_of)")
    request = w.request_of(tables, deals, answer="figures")
    lap("the request checked as it is made")
    said = w.sent(request)
    lap("the request checked again as it is sent")
    text = wire.encode(said)
    sizes["request_bytes"] = len(text)
    lap("the request written as JSON")
    # run.started and subprocess.run, their text read off the bytes by the same function
    with subprocess.Popen([binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          encoding="utf-8", env=run.on_threads(1)) as process:
        lap("the process started")
        stdout, stderr = process.communicate(text)
    lap(BINARY, children_cpu_s=cpu_of(resource.RUSAGE_CHILDREN))
    done = subprocess.CompletedProcess(process.args, process.returncode, stdout, stderr)
    sizes["answer_bytes"] = len(done.stdout)
    sizes["loops_s"] = sum(goldfish_run.times_of(done, len(request.chunks))) / 1e9
    lap("the rest")
    answer = json.loads(done.stdout, object_pairs_hook=run.object_of)   # goldfish_wire.decoded and figures_decoded
    lap("the answer parsed (json.loads)")
    w.held("the answer", answer, w.FIGURES_ANSWERS[False])
    lap("each value held against the contract (held)")
    if len(answer["chunks"]) != len(request.chunks):
        raise ValueError("the answer does not hold a chunk for each of the request")
    found = list(map(f.figures_from, answer["chunks"]))
    lap("the figures made objects (figures_from)")
    for number, (figures, dealt) in enumerate(zip(found, request.chunks)):
        if fault := f.figures_fault(figures, request.tables, w.games_of(dealt)):
            raise ValueError(f"chunk {number}: {fault}")
    lap("each chunk's rules checked (figures_fault)")
    chunks = [goldfish_merge.chunk_of_either(figures) for figures in w.FiguresAnswer(chunks=found).chunks]
    lap("the figures made the exporter's lists (chunk_of_figures)")
    merged = exporter.merge_goldfish_stats(chunks)
    lap("the merge (merge_goldfish_stats)")
    return merged


def child(label: str, deck_id: str, mode: str) -> dict:
    import goldfish_reference as r, goldfish_run, goldfish_merge, python_baseline, run
    deck, deals = r.load(deck_id), r.export_chunks()
    binary = run.binary_of(label, stages=goldfish_run.STAGES)
    sizes, laps = {}, Laps(False) if mode == "parts" else None
    cpu, wall, children = cpu_of(resource.RUSAGE_SELF), time.perf_counter(), cpu_of(resource.RUSAGE_CHILDREN)
    merged = in_parts(deck, deals, binary, r.exporter, laps, sizes) if laps else plain(deck, deals, binary, r.exporter)
    found = {"cpu_s": cpu_of(resource.RUSAGE_SELF) - cpu, "wall_s": time.perf_counter() - wall,
             "binary_cpu_s": cpu_of(resource.RUSAGE_CHILDREN) - children,
             "peak_rss_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / MIB,
             "fingerprint": python_baseline.fingerprint(merged)}
    return found | {"parts": laps.parts, **sizes} if laps else found


def spread(values, places=4) -> str:
    return f"{median(values):.{places}f} ({min(values):.{places}f} to {max(values):.{places}f})"


def table(samples: list[dict]) -> None:
    by = {mode: [each for each in samples if each["mode"] == mode and each["round"]] for mode in ("plain", "parts")}
    loads = [each["load_before"] for group in by.values() for each in group]
    prints = {each["fingerprint"] for group in by.values() for each in group}
    print(f"\n## {samples[0]['deck']}: {len(by['parts'])} samples a mode, load {min(loads):.1f} to {max(loads):.1f}; "
          f"{len(prints)} result; request {by['parts'][0]['request_bytes']} letters, answer "
          f"{by['parts'][0]['answer_bytes']}")
    for mode, group in by.items():
        print(f"{mode}: CPU s, Python {spread([e['cpu_s'] for e in group])}, the binary "
              f"{spread([e['binary_cpu_s'] for e in group])}; wall s {spread([e['wall_s'] for e in group])}; Python's "
              f"highest resident MiB {spread([e['peak_rss_mib'] for e in group], 1)}")
    whole = [each["cpu_s"] + each["binary_cpu_s"] for each in by["parts"]]
    rows = {part["part"]: [each["parts"][place]["cpu_s"] for each in by["parts"]]
            for place, part in enumerate(by["parts"][0]["parts"])}
    rows["what the parts leave out"] = [e["cpu_s"] - sum(p["cpu_s"] for p in e["parts"]) for e in by["parts"]]
    rows["Python, all of it"] = [each["cpu_s"] for each in by["parts"]]
    rows["the binary"] = [each["binary_cpu_s"] for each in by["parts"]]
    rows["the whole"] = whole
    print("| Part | CPU ms | share of the whole |\n|---|---|---|")
    for part, values in rows.items():
        print(f"| {part} | {spread([1000 * v for v in values], 2)} | "
              f"{spread([100 * v / w for v, w in zip(values, whole)], 1)}% |")


def main() -> None:
    label, out, repeats, decks = sys.argv[1], Path(sys.argv[2]), int(sys.argv[3]), sys.argv[4:] or DECKS
    with open(out, "x") as kept:
        report = {"started": datetime.now(UTC).isoformat(timespec="seconds"), "python": sys.version, "binary": label,
                  "samples": []}
        cells = [(deck, mode) for mode in ("plain", "parts") for deck in decks]
        for number in range(repeats + 1):
            for deck, mode in cells if number % 2 else reversed(cells):
                load = os.getloadavg()[0]
                done = subprocess.run([sys.executable, "-B", __file__, "child", label, deck, mode],
                                      stdout=subprocess.PIPE, text=True)
                if done.returncode:
                    sys.exit(f"{deck}, {mode}: exit code {done.returncode}")
                report["samples"].append({"deck": deck, "mode": mode, "round": number, "load_before": load,
                                          **json.loads(done.stdout)})
        report["ended"] = datetime.now(UTC).isoformat(timespec="seconds")
        json.dump(report, kept, indent=1)
    print(report["started"], "to", report["ended"])
    for deck in decks:
        table([each for each in report["samples"] if each["deck"] == deck])


if __name__ == "__main__":
    if sys.argv[1] == "child":
        print(json.dumps(child(*sys.argv[2:])))
    else:
        main()
