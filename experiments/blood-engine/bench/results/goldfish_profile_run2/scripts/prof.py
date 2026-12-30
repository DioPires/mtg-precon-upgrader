"""prof.py BINARY REQUEST OUTDIR RUNS: each run a fresh process of BINARY, watched by `sample` at 1 ms until it ends.
Of what `sample` writes the call graph is kept; its header, with the machine's paths and process numbers, is not."""
import datetime, gzip, json, os, pathlib, subprocess, sys
binary, request, out, runs = sys.argv[1], sys.argv[2], pathlib.Path(sys.argv[3]), int(sys.argv[4])
out.mkdir()
for n in range(1, runs + 1):
    path, load = out / f"anvil-chorus_run{n}.txt", os.getloadavg()[0]
    with open(request, "rb") as stdin:
        p = subprocess.Popen([binary], stdin=stdin, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    subprocess.run(["sample", str(p.pid), "60", "1", "-mayDie", "-file", str(path)],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    p.stderr.read()
    _, status, usage = os.wait4(p.pid, 0)
    assert status == 0
    text = path.read_text()
    path.unlink()
    graph = text[text.index("Call graph:\n"):text.index("\nTotal number in stack")]
    (out / f"{path.name}.gz").write_bytes(gzip.compress(graph.encode(), mtime=0))
    row = {"run": n, "utc": datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds"), "load_before": load,
           "cpu_s": round(usage.ru_utime + usage.ru_stime, 4), "peak_bytes": usage.ru_maxrss}
    with open(out / "runs.jsonl", "a") as f: f.write(json.dumps(row) + "\n")
    print(row)
