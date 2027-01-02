"""adapter_parts.py OUT.json REPEATS [DECK ...]: how the CPU and the wall time of an end-to-end run on one core divide:
bench/goldfish_compare.py's own clock, from the tables to the merged figures, of the export's 10,000 games in 16 chunks,
on the binary's own shuffles ("shuffled") and on Python's recorded libraries ("recorded"). Each sample is a process of
its own; a round takes every deck, kind of deal and mode once, and turns the order round at every other. Round 0 is a
warm-up. From the repository root. Nothing of the adapter is changed. The modes:

plain    the adapter's own functions, as the benchmark calls them, with a clock at the start and the end alone
parts    the same statements, of goldfish_run.played, run.started and goldfish_wire.decoded, written out here with a
         reading of the clocks after each; what they return is held against the plain one's by its fingerprint
no_gc    plain, with Python's collector of cycles switched off for all that is timed, from the tables to the merge
memory   parts, under tracemalloc: what Python holds after each part, and the most within it; and, after the clock,
         what a collection frees of it. Its times are not used
pieces   by themselves, once the answer is there: json.loads with and without the hook that refuses a key twice, with
         and without the collector; and held on each field of the games by itself

A reading is of this process's CPU time and highest resident size (getrusage) and of the wall clock; around the binary
the children's CPU time too. The collector's own time is told by gc.callbacks, by the wall clock."""
import gc, json, os, re, resource, subprocess, sys, tempfile, time, tracemalloc
from datetime import UTC, datetime
from pathlib import Path
B = "experiments/blood-engine/"; sys.path[:0] = [B + "adapter", B + "bench"]
DECKS = ("anvil-chorus", "zada-hedron-grinder", "broodfire-hatchery")
DEALS, MODES = ("shuffled", "recorded"), ("plain", "parts", "no_gc", "memory", "pieces")
LABEL, MIB = "broodfire-2", 1 << 20


def cpu_of(who: int) -> float:
    used = resource.getrusage(who)
    return used.ru_utime + used.ru_stime


class Laps:
    """The clocks' readings by part, in order: a part is what ran since the reading before."""

    def __init__(self, memory: bool):
        self.memory, self.parts, self.collected = memory, [], 0.0
        if memory:
            tracemalloc.start()
        else:
            gc.callbacks.append(self.collecting)
        self.last = self.read()

    def collecting(self, phase: str, _):
        now = time.perf_counter()
        if phase == "start":
            self.began = now
        else:
            self.collected += now - self.began

    def read(self):
        used = resource.getrusage(resource.RUSAGE_SELF)
        return used.ru_utime + used.ru_stime, time.perf_counter(), self.collected, used.ru_maxrss

    def lap(self, part: str, **more):
        now = self.read()
        found = {"part": part, "cpu_s": now[0] - self.last[0], "wall_s": now[1] - self.last[1],
                 "collector_s": now[2] - self.last[2], "peak_rss_mib": now[3] / MIB, **more}
        if self.memory:
            held, most = tracemalloc.get_traced_memory()
            found |= {"held_mib": held / MIB, "most_mib": most / MIB}
            tracemalloc.reset_peak()
        self.parts.append(found)
        self.last = self.read()


def plain(deck, deals, binary, exporter):
    import goldfish_merge, goldfish_run
    from goldfish_tables import tables_of
    from goldfish_wire import request_of

    def play():
        tables = tables_of(deck.decklist, deck.context, deck.threshold)
        results = [goldfish_run.played(binary, request_of(tables, deals))]
        return [goldfish_merge.chunk_of(games) for result in results for games in result.answer.chunks]
    chunks = play()
    return exporter.merge_goldfish_stats(chunks)


def in_parts(deck, deals, binary, exporter, laps, sizes):
    import goldfish_merge, goldfish_run, goldfish_wire as w, run, wire
    from goldfish_tables import tables_of
    lap = laps.lap
    to_text = subprocess.Popen._translate_newlines

    def told_apart(self, *args):
        lap("the binary waited for, its answer read off the pipe", children_cpu_s=cpu_of(resource.RUSAGE_CHILDREN))
        text = to_text(self, *args)
        lap("the answer's bytes made text")
        return text

    def started(request):                                   # run.started and subprocess.run
        said = w.sent(request)
        lap("the request checked again as it is sent")
        text = wire.encode(said)
        sizes["request_bytes"] = len(text)
        lap("the request written as JSON")
        with subprocess.Popen([binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              encoding="utf-8", env=run.on_threads(1)) as process:
            lap("the process started")
            stdout, stderr = process.communicate(text)
        return subprocess.CompletedProcess(process.args, process.returncode, stdout, stderr)

    def decoded(stdout, request):                           # goldfish_wire.decoded
        answer = json.loads(stdout, object_pairs_hook=run.object_of)
        lap("the answer parsed (json.loads)")
        answer = w.held("the answer", answer, w.ANSWER)
        lap("each value held against the contract (held)")
        chunks = answer["chunks"]
        if list(map(len, chunks)) != list(map(w.games_of, request.chunks)):
            raise ValueError("the answer does not hold a game for each game of the request")
        for number, (dealt, games) in enumerate(zip(request.chunks, chunks)):
            for index, game in enumerate(games):
                if fault := w.game_fault(game, request.tables, dealt, index, request.trace):
                    raise ValueError(f"chunk {number}, game {index}: {fault}")
        lap("each game's rules checked (game_fault)")
        found = w.Answer(chunks=[[w.Game(**{**game, "work": w.work_of(game["work"])}) for game in games]
                                 for games in chunks])
        lap("the games made objects (Game)")
        return found

    def played(request):                                    # goldfish_run.played
        done = started(request)
        sizes["answer_bytes"] = len(done.stdout)
        if done.returncode:
            raise run.BloodError(done.returncode, done.stderr)
        timed = re.fullmatch("".join(rf"chunk {index} loop_ns ([0-9]+)\n" for index in range(len(request.chunks))),
                             done.stderr)
        sizes["loops_s"] = sum(map(int, timed.groups())) / 1e9
        lap("the rest")
        return goldfish_run.Result(decoded(done.stdout, request), [int(ns) for ns in timed.groups()])

    def play():
        tables = tables_of(deck.decklist, deck.context, deck.threshold)
        lap("the tables made (tables_of)")
        request = w.request_of(tables, deals)
        lap("the request checked as it is made")
        results = [played(request)]
        lap("the answer's text and objects given back")
        chunks = [goldfish_merge.chunk_of(games) for result in results for games in result.answer.chunks]
        lap("the games made the chunks' figures (chunk_of)")
        return chunks
    subprocess.Popen._translate_newlines = told_apart
    chunks = play()
    lap("the games given back")
    merged = exporter.merge_goldfish_stats(chunks)
    lap("the merge (merge_goldfish_stats)")
    if laps.memory:
        found = gc.collect()
        lap("after the clock: the collector asked", unreachable=found)
    return merged


def pieces(deck, deals, binary) -> list[dict]:
    import goldfish_wire as w, run
    from goldfish_tables import tables_of
    tables = tables_of(deck.decklist, deck.context, deck.threshold)
    text = run.started(binary, w.sent(w.request_of(tables, deals))).stdout
    found = []

    def timed(title, call):
        gc.collect()
        cpu, wall = cpu_of(resource.RUSAGE_SELF), time.perf_counter()
        kept = call()
        found.append({"part": title, "cpu_s": cpu_of(resource.RUSAGE_SELF) - cpu, "wall_s": time.perf_counter() - wall})
        del kept
    timed("json.loads with the hook", lambda: json.loads(text, object_pairs_hook=run.object_of))
    timed("json.loads", lambda: json.loads(text))
    games = [game for chunk in json.loads(text)["chunks"] for game in chunk]
    keys = w.ANSWER.keys["chunks"].kind.kind.keys
    for key, kind in keys.items():
        timed(f"held, of {key}", lambda: [w.held(key, game[key], kind) for game in games] and None)
    del games
    gc.disable()
    timed("json.loads with the hook, no collector", lambda: json.loads(text, object_pairs_hook=run.object_of))
    timed("json.loads, no collector", lambda: json.loads(text))
    return found


def child(deck_id: str, dealt: str, mode: str, orders: str) -> dict:
    begun = cpu_of(resource.RUSAGE_SELF)
    import goldfish_reference as r, goldfish_run, goldfish_merge, python_baseline, run
    from goldfish_wire import Orders
    imported = cpu_of(resource.RUSAGE_SELF)
    deck = r.load(deck_id)
    loaded = cpu_of(resource.RUSAGE_SELF)
    deals = [Orders(**each) for each in json.loads(Path(orders).read_text())] if dealt == "recorded" else (
        r.export_chunks())
    binary = run.binary_of(LABEL, stages=goldfish_run.STAGES)
    found = {"imports_cpu_s": imported - begun, "deck_loaded_cpu_s": loaded - imported,
             "rss_before_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / MIB}
    if mode == "pieces":
        return found | {"parts": pieces(deck, deals, binary)}
    if mode == "no_gc":
        gc.disable()
    sizes = {}
    laps = Laps(mode == "memory") if mode in ("parts", "memory") else None
    cpu, wall, children = cpu_of(resource.RUSAGE_SELF), time.perf_counter(), cpu_of(resource.RUSAGE_CHILDREN)
    merged = in_parts(deck, deals, binary, r.exporter, laps, sizes) if laps else plain(deck, deals, binary, r.exporter)
    found |= {"cpu_s": cpu_of(resource.RUSAGE_SELF) - cpu, "wall_s": time.perf_counter() - wall,
              "binary_cpu_s": cpu_of(resource.RUSAGE_CHILDREN) - children,
              "peak_rss_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / MIB,
              "fingerprint": python_baseline.fingerprint(merged)}
    if laps:
        found |= {"parts": list(laps.parts), **sizes}
        if mode == "parts":
            start = cpu_of(resource.RUSAGE_SELF)
            for _ in range(10_000):
                laps.lap("nothing")
            found["reading_us"] = (cpu_of(resource.RUSAGE_SELF) - start) * 100
    return found


def main() -> None:
    out, repeats, decks = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3:] or DECKS
    with tempfile.TemporaryDirectory() as folder, open(out, "x") as kept:
        import goldfish_compare
        made = [subprocess.Popen([sys.executable, goldfish_compare.HERE, "--side", "pinned", "--layout", "games",
                                  "--deck", deck, "--games", "10000", "--label", LABEL, "--orders",
                                  f"{folder}/{deck}.json"], stdout=subprocess.PIPE) for deck in decks]
        for each in made:
            each.communicate()
            if each.returncode:
                sys.exit("Python's libraries were not recorded")
        print("libraries recorded", datetime.now(UTC).isoformat(timespec="seconds"), os.getloadavg(), flush=True)
        waited = 0
        while os.getloadavg()[0] >= 25 and waited < 60:     # minutes; the rule of README.md
            time.sleep(120)
            waited += 2
        report = {"started": datetime.now(UTC).isoformat(timespec="seconds"), "waited_min": waited,
                  "load_at_start": os.getloadavg(), "python": sys.version, "binary": LABEL, "samples": []}
        cells = [(deck, dealt, mode) for mode in MODES for dealt in DEALS for deck in decks]
        for number in range(repeats + 1):
            for deck, dealt, mode in cells if number % 2 else reversed(cells):
                if mode in ("memory", "pieces") and number > 5:
                    continue
                load = os.getloadavg()[0]
                done = subprocess.run([sys.executable, "-B", __file__, "child", deck, dealt, mode,
                                       f"{folder}/{deck}.json"], stdout=subprocess.PIPE, text=True)
                if done.returncode:
                    sys.exit(f"{deck}, {dealt}, {mode}: exit code {done.returncode}")
                report["samples"].append({"deck": deck, "deals": dealt, "mode": mode, "round": number,
                                          "load_before": load, **json.loads(done.stdout)})
            print("round", number, datetime.now(UTC).isoformat(timespec="seconds"), os.getloadavg(), flush=True)
        report["ended"] = datetime.now(UTC).isoformat(timespec="seconds")
        json.dump(report, kept, indent=1)


if __name__ == "__main__":
    if sys.argv[1] == "child":
        print(json.dumps(child(*sys.argv[2:])))
    else:
        main()
