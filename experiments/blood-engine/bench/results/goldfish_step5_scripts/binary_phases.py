"""binary_phases.py OUT.json REPEATS [DECK ...]: what the listed binary's own time holds, one core. Each run a fresh
process, fed from memory, its answer read to the end; decks and requests in turn, the order round at every other round;
round 0 is a warm-up. From the repository root. The requests, all of 16 chunks:

least      16 games of its own shuffles: the start, the request read, the tables made, 16 games, the end
own        the export's 10,000 games, its own shuffles
recorded   the same with Python's recorded libraries, which it reads and checks
more       100,000 games of its own shuffles

"loops" is the sum of the binary's own lines (``chunk N loop_ns``): each chunk's dealer, state and games, and not the
request, the tables or the answer. CPU is the process's, user and system (wait4)."""
import json, os, re, subprocess, sys, tempfile, threading, time
from datetime import UTC, datetime
from pathlib import Path
B = "experiments/blood-engine/"; sys.path[:0] = [B + "adapter", B + "bench"]
import goldfish_reference as r, goldfish_run, goldfish_tables, goldfish_wire as w, run

LABEL = "broodfire-2"


def once(binary, request: bytes) -> dict:
    load, wall = os.getloadavg()[0], time.perf_counter()
    process = subprocess.Popen([binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def feed():
        with process.stdin as stdin:
            stdin.write(request)
    feeder = threading.Thread(target=feed)
    feeder.start()
    size = len(process.stdout.read())
    said = process.stderr.read().decode()
    _, status, used = os.wait4(process.pid, 0)
    wall = time.perf_counter() - wall
    feeder.join()
    if status:
        sys.exit(f"the binary ended with the wait status {status}: {said}")
    loops = re.findall(r"^chunk \d+ loop_ns (\d+)$", said, re.M)
    if len(loops) != 16:
        sys.exit(f"{len(loops)} chunks' lines")
    return {"load_before": load, "wall_s": wall, "cpu_s": used.ru_utime + used.ru_stime, "user_s": used.ru_utime,
            "loops_s": sum(map(int, loops)) / 1e9, "longest_loop_s": max(map(int, loops)) / 1e9,
            "peak_mib": used.ru_maxrss / (1 << 20), "answer_bytes": size, "request_bytes": len(request)}


def main() -> None:
    out, repeats, decks = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3:] or list(r.DECKS)
    binary = run.binary_of(LABEL, stages=goldfish_run.STAGES)
    requests = {}
    for name in decks:
        deck = r.load(name)
        tables = goldfish_tables.tables_of(deck.decklist, deck.context, deck.threshold)
        own = r.export_chunks()
        for title, chunks in (("least", r.export_chunks(16)), ("own", own),
                              ("recorded", [r.play(deck, chunk)[1] for chunk in own]),
                              ("more", r.export_chunks(100_000))):
            requests[name, title] = w.encode(w.request_of(tables, chunks)).encode()
    print("the requests are made", datetime.now(UTC).isoformat(timespec="seconds"), os.getloadavg(), flush=True)
    waited = 0
    while os.getloadavg()[0] >= 25 and waited < 60:
        time.sleep(120)
        waited += 2
    report = {"started": datetime.now(UTC).isoformat(timespec="seconds"), "waited_min": waited,
              "load_at_start": os.getloadavg(), "binary": LABEL, "sha1": run.sha1(binary.read_bytes()), "samples": []}
    with open(out, "x") as kept:
        for number in range(repeats + 1):
            for name, title in requests if number % 2 else reversed(requests):
                report["samples"].append({"deck": name, "request": title, "round": number,
                                          **once(binary, requests[name, title])})
        report["ended"] = datetime.now(UTC).isoformat(timespec="seconds")
        json.dump(report, kept, indent=1)


main()
