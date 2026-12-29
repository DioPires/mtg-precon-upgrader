"""prof.py BINARY REQDIR OUTDIR RUNS: each run is one fresh process of BINARY on a deck's request, watched by
`sample` at 1 ms until it ends. Writes OUTDIR/DECK_runN.txt and appends a line a run to OUTDIR/runs.jsonl."""
import json, os, pathlib, resource, subprocess, sys, datetime
binary, req, out, runs = sys.argv[1], pathlib.Path(sys.argv[2]), pathlib.Path(sys.argv[3]), int(sys.argv[4])
for n in range(1, runs + 1):
    for deck in ("anvil-chorus", "zada-hedron-grinder", "broodfire-hatchery"):
        path = out / f"{deck}_run{n}.txt"
        assert not path.exists()
        load = os.getloadavg()[0]
        with open(req / f"{deck}.json", "rb") as stdin:
            p = subprocess.Popen([binary], stdin=stdin, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        subprocess.run(["sample", str(p.pid), "60", "1", "-mayDie", "-file", str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        err = p.stderr.read().decode()
        _, status, u = os.wait4(p.pid, 0)
        assert status == 0
        loops = [int(l.split()[-1]) for l in err.splitlines()]
        row = {"deck": deck, "run": n, "utc": datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds"),
               "load_before": load, "load_after": os.getloadavg()[0], "cpu_s": round(u.ru_utime + u.ru_stime, 4),
               "peak_bytes": u.ru_maxrss, "loops_wall_s": sum(loops) / 1e9, "chunks": len(loops)}
        with open(out / "runs.jsonl", "a") as f: f.write(json.dumps(row) + "\n")
        print(row)
