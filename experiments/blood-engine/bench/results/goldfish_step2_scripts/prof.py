"""prof.py BINARY REQUEST OUTDIR RUNS DECK: each run a fresh process of BINARY, watched by `sample` at 1 ms until it
ends. Of what `sample` writes the call graph is kept; its header, with the machine's paths and process numbers,
is not. A run that `sample` saw nothing of, its graph empty, is told and made once more.
OUTDIR is made: it must not be there. From the repository root."""
import datetime, gzip, json, os, pathlib, subprocess, sys, tempfile
binary, request, out, runs = sys.argv[1], sys.argv[2], pathlib.Path(sys.argv[3]), int(sys.argv[4])
deck = sys.argv[5]
if deck not in {path.parent.name for path in pathlib.Path("data/commanders").glob("*/deck.json")}:
    raise SystemExit(f"no deck of the repository: {deck}")
out.mkdir()
listed = open(out / "runs.jsonl", "x")
n, empty = 1, 0
while n <= runs:
    load = os.getloadavg()[0]
    with tempfile.TemporaryDirectory() as work, open(request, "rb") as stdin:
        sampled = pathlib.Path(work) / "sampled.txt"
        p = subprocess.Popen([binary], stdin=stdin, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        sampler = subprocess.run(["sample", str(p.pid), "60", "1", "-mayDie", "-file", str(sampled)],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        p.stderr.read()
        _, status, usage = os.wait4(p.pid, 0)
        if status:
            raise SystemExit(f"the binary ended with the wait status {status}")
        if sampler.returncode or not sampled.exists():
            raise SystemExit(f"the sampler ended with {sampler.returncode}, a file: "
                             f"{sampled.exists()}: {sampler.stderr}")
        text = sampled.read_text()
    graph = text[text.index("Call graph:\n"):text.index("\nTotal number in stack")]
    if not graph.removeprefix("Call graph:\n").strip():
        empty += 1
        print(f"run {n}: sample saw nothing of it; made once more", flush=True)
        if empty > runs:
            raise SystemExit(f"{empty} runs without a sample")
        continue
    with open(out / f"{deck}_run{n}.txt.gz", "xb") as kept: kept.write(gzip.compress(graph.encode(), mtime=0))
    row = {"run": n, "utc": datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds"), "load_before": load,
           "cpu_s": round(usage.ru_utime + usage.ru_stime, 4), "peak_bytes": usage.ru_maxrss}
    listed.write(json.dumps(row) + "\n")
    listed.flush()
    print(row)
    n += 1
