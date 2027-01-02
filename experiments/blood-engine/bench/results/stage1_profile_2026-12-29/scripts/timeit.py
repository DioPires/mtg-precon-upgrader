"""timeit.py REQDIR OUT.jsonl RUNS LABEL=BINARY ...: each run is one fresh process of a binary on a deck's 16-chunk
request (100,000 games), under /usr/bin/time -l; the binaries take turns within each run. One line a run."""
import datetime, hashlib, json, os, pathlib, re, subprocess, sys
req, out, runs = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), int(sys.argv[3])
bins = dict(a.split("=", 1) for a in sys.argv[4:])
assert not out.exists()
def field(err, name): return int(re.search(rf"(\d+)\s+{name}", err)[1])
with open(out, "x") as f:
    for run in range(1, runs + 1):
        for deck in ("anvil-chorus", "zada-hedron-grinder", "broodfire-hatchery"):
            for label, path in bins.items():
                load = os.getloadavg()[0]
                done = subprocess.run(["/usr/bin/time", "-lp", path], stdin=open(req / f"{deck}.json", "rb"), capture_output=True)
                assert done.returncode == 0, (label, done.stderr[-300:])
                err = done.stderr.decode()
                t = {k: float(re.search(rf"^{k} ([\d.]+)", err, re.M)[1]) for k in ("real", "user", "sys")}
                f.write(json.dumps({"label": label, "deck": deck, "run": run,
                    "utc": datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds"), "load_before": round(load, 1),
                    "wall_s": t["real"], "cpu_s": round(t["user"] + t["sys"], 3),
                    "instructions": field(err, "instructions retired"), "cycles": field(err, "cycles elapsed"),
                    "peak_rss_bytes": field(err, "maximum resident set size"), "peak_footprint_bytes": field(err, "peak memory footprint"),
                    "loops_wall_s": sum(int(l.split()[-1]) for l in err.splitlines() if l.startswith("chunk ")) / 1e9,
                    "response_sha1": hashlib.sha1(done.stdout).hexdigest(), "response_bytes": len(done.stdout),
                    "binary_sha1": hashlib.sha1(pathlib.Path(path).read_bytes()).hexdigest()}) + "\n"); f.flush()
