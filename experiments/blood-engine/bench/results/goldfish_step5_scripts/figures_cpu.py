"""figures_cpu.py OUT.json REPEATS: what Python's side of an answer of figures costs beside that of an answer of
records, by this process's CPU time, with the adapter's own functions. For each deck one answer of broodfire-2: the
export's 10,000 games in 16 chunks, the binary's own shuffles, no trace. That binary sends no figures: their text is
made of its records by tests/goldfish_stand_in.py, before any clock starts, and written with no space. From the
repository root. Paths:

records  goldfish_wire.decoded of the answer's text, goldfish_merge.chunk_of of each chunk
figures  goldfish_wire.decoded of the figures' text, goldfish_merge.chunk_of_figures of each chunk
audited  the same with the records of the chunk that audit_of chooses, and goldfish_merge.check_audit

and after each the exporter's merge. What each gives is held to the same values before it is timed. A round takes each
deck and path once and turns the order round at every other; round 0 is a warm-up, kept in the file and left out of the
medians. Before each sample a collection is asked for. By themselves, in the same rounds, the parts of the figures'
decoded. After the rounds tracemalloc's peak of each path, once; and the rules on 100,000 further games a deck, off the
160 seeds after the export's."""
import argparse, gc, json, os, statistics, sys, time, tracemalloc
from datetime import UTC, datetime
from pathlib import Path

B = Path("experiments/blood-engine")
sys.path[:0] = [str(B / each) for each in ("adapter", "bench", "tests")]
import goldfish_figures, goldfish_merge as merge, goldfish_reference as reference, goldfish_run, goldfish_stand_in
import goldfish_wire as wire, python_baseline, run
from goldfish_schema import held
from goldfish_tables import tables_of

LABEL = goldfish_run.BROODFIRE
PATHS = ("records", "figures", "audited")
exporter = reference.exporter


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def compact(said) -> str:
    return json.dumps(said, separators=(",", ":"))


def followed(path: str, case: dict, lap) -> list[dict]:
    """The path, from the text to the merged lists."""
    answer = wire.decoded(case["texts"][path], case["requests"][path])
    lap("decoded")
    if path == "audited":
        merge.check_audit(answer)
        lap("check_audit")
    chunks = list(map(merge.chunk_of_either, answer.chunks))
    lap("the exporter's chunks")
    exporter.merge_goldfish_stats(chunks)
    lap("merge_goldfish_stats")
    return chunks


def timed(work) -> dict:
    gc.collect()
    parts, last = {}, time.process_time()

    def lap(name: str) -> None:
        nonlocal last
        parts[name] = time.process_time() - last
        last = time.process_time()
    work(lap)
    return parts


def parts_of_figures(case: dict, lap) -> None:
    """``goldfish_wire.decoded`` of figures, in its parts."""
    request = case["requests"]["figures"]
    said = json.loads(case["texts"]["figures"], object_pairs_hook=run.object_of)
    lap("json.loads")
    held("the answer", said, wire.FIGURES_ANSWERS[False])
    lap("held")
    chunks = list(map(goldfish_figures.figures_from, said["chunks"]))
    lap("figures_from")
    for figures, deals in zip(chunks, request.chunks):
        if goldfish_figures.figures_fault(figures, request.tables, wire.games_of(deals)):
            sys.exit("refused")
    lap("the rules")


def peak(path: str, case: dict) -> float:
    gc.collect()
    tracemalloc.start()
    followed(path, case, lambda _: None)
    most = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    return most / 1e6


def case_of(deck_id: str, binary: Path) -> dict:
    deck = reference.load(deck_id)
    tables, chunks = tables_of(deck.decklist, deck.context, deck.threshold), reference.export_chunks()
    audit = wire.audit_of(chunks[0].seed, len(chunks))
    requests = {"records": wire.request_of(tables, chunks),
                "figures": wire.request_of(tables, chunks, answer="figures"),
                "audited": wire.request_of(tables, chunks, answer="figures", audit=audit)}
    done = run.started(binary, wire.sent(requests["records"]))
    games = json.loads(done.stdout)["chunks"]
    figures = {"version": 1, "chunks": list(map(goldfish_stand_in.figures_of, games))}
    texts = {"records": done.stdout, "figures": compact(figures),
             "audited": compact(figures | {"audit": {"chunk": audit, "games": games[audit]}})}
    case = {"deck": deck, "tables": tables, "requests": requests, "texts": texts}
    values = {python_baseline.fingerprint(list(map(merge.in_order, followed(path, case, lambda _: None))))
              for path in PATHS}
    if len(values) != 1:
        sys.exit(f"{deck_id}: the paths give other values")
    case["shown"] = {"characters": {path: len(text) for path, text in texts.items()},
                     "pairs": sum(len(each["values"]) for chunk in figures["chunks"]
                                  for field in goldfish_figures.HISTOGRAMS for each in chunk[field]),
                     "chunks": len(games), "games": sum(map(len, games)), "audited_chunk": audit}
    return case


def further(case: dict, binary: Path) -> int:
    """The chunks of 625 further games whose figures the rules refuse: none, or the script stops."""
    chunks = [wire.Seeded(seed=exporter.GOLDFISH_SEED + 16 + index, games=625) for index in range(160)]
    done = run.started(binary, wire.sent(wire.request_of(case["tables"], chunks)))
    for index, games in enumerate(json.loads(done.stdout)["chunks"]):
        figures = goldfish_figures.figures_from(goldfish_stand_in.figures_of(games))
        if fault := goldfish_figures.figures_fault(figures, case["tables"], 625):
            sys.exit(f"further chunk {index}: {fault}")
    return len(chunks) * 625


def main() -> None:
    parser = argparse.ArgumentParser(description="Python's CPU time for an answer of figures and for one of records")
    parser.add_argument("json", type=Path, metavar="OUT.json")
    parser.add_argument("repeats", type=python_baseline.positive, metavar="REPEATS")
    args = parser.parse_args()
    repeats, binary = args.repeats, run.binary_of(LABEL, stages=goldfish_run.STAGES)
    with python_baseline.results_file(parser, args.json) as write:
        report = {"started": now(), "load_at_start": os.getloadavg(), "python": sys.version, "binary": LABEL,
                  "repeats": repeats, "decks": {}, "samples": []}
        cases = {deck_id: case_of(deck_id, binary) for deck_id in reference.DECKS}
        order = [(deck_id, path) for deck_id in cases for path in (*PATHS, "parts of the figures' decoded")]
        for number in range(repeats + 1):
            for deck_id, path in order if number % 2 else reversed(order):
                load, case = os.getloadavg()[0], cases[deck_id]
                parts = timed(lambda lap: followed(path, case, lap) if path in PATHS else parts_of_figures(case, lap))
                report["samples"].append({"deck": deck_id, "path": path, "round": number, "load": load, "cpu_s": parts})
                write(report)           # as each is taken; no clock is on
            print("round", number, now(), os.getloadavg(), flush=True)
        for deck_id, case in cases.items():
            of = {path: [each for each in report["samples"] if each["deck"] == deck_id and each["path"] == path
                         and each["round"]] for _, path in order}
            total = {path: [sum(each["cpu_s"].values()) for each in found] for path, found in of.items()}
            found = report["decks"][deck_id] = case["shown"] | {
                "cpu_ms": {path: {of_all.__name__: 1e3 * of_all(all_) for of_all in (statistics.median, min, max)}
                           for path, all_ in total.items()},
                "parts_median_ms": {path: {part: 1e3 * statistics.median(each["cpu_s"][part] for each in found)
                                           for part in found[0]["cpu_s"]} for path, found in of.items()},
                "records_over": {path: statistics.median(total["records"]) / statistics.median(total[path])
                                 for path in PATHS[1:]},
                "tracemalloc_peak_mb": {path: peak(path, case) for path in PATHS},
                "further_games_taken": further(case, binary)}
            write(report)
            print(deck_id, json.dumps(found, indent=1), flush=True)
        report |= {"ended": now(), "load_at_end": os.getloadavg()}
        write(report)


if __name__ == "__main__":
    main()
