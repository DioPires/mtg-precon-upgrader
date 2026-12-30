"""pairs.py REQUEST PAIRS LABEL=BINARY[@REQUEST] LABEL=BINARY[@REQUEST] [...]: the binaries in turn on one request (or
its own, for one that reads the same deck and seeds in other tables: the answers say whether it does), which goes first
rotating, a fresh process each, after one round left out. Instructions and cycles of the whole process are
`/usr/bin/time -l`'s, CPU is user and system time from the kernel's record of the process, loop is the binary's own
wall time of its games. A ratio is over the first label, round by round. Every sample is printed."""
import hashlib, os, re, statistics, subprocess, sys
request, rounds = sys.argv[1], int(sys.argv[2])
binaries = dict(each.split("=", 1) for each in sys.argv[3:])
for label, path in binaries.items():
    print(label, "sha1", hashlib.sha1(open(path.partition("@")[0], "rb").read()).hexdigest())
def once(path):
    path, _, own = path.partition("@")
    with open(own or request, "rb") as stdin:
        before = os.times()
        done = subprocess.run(["/usr/bin/time", "-l", path], stdin=stdin, capture_output=True)
        after = os.times()
    assert done.returncode == 0, done.stderr
    said = done.stderr.decode()
    count = lambda name: int(re.search(rf"(\d+)\s+{name}", said)[1])
    loops = sum(int(ns) for ns in re.findall(r"loop_ns (\d+)", said))
    return {"instructions": count("instructions retired"), "cycles": count("cycles elapsed"),
            "cpu_ms": 1000 * (after[2] + after[3] - before[2] - before[3]), "loop_ms": loops / 1e6,
            "peak_bytes": count("maximum resident set size")}, hashlib.sha1(done.stdout).hexdigest()
labels, samples, answers = list(binaries), [], {}
for number in range(rounds + 1):
    turn = labels[number % len(labels):] + labels[:number % len(labels)]
    found, load = {}, os.getloadavg()[0]
    for label in turn:
        found[label], sha = once(binaries[label])
        answers.setdefault(label, set()).add(sha)
    if number:
        samples.append(found)
        rounded = {label: {k: round(v, 1) for k, v in found[label].items()} for label in labels}
        print(number, f"load {load:.1f}", rounded)
print("the answers' sha1:", {label: sorted(shas) for label, shas in answers.items()})
for key in samples[0][labels[0]]:
    for label in labels:
        values = [s[label][key] for s in samples]
        line = f"{key:13} {label:14} median {statistics.median(values):,.1f} ({min(values):,.1f} to {max(values):,.1f})"
        if label != labels[0]:
            ratios = [s[label][key] / s[labels[0]][key] for s in samples]
            more = sum(r > 1 for r in ratios)
            line += (f"; over {labels[0]} {statistics.median(ratios):.4f} ({min(ratios):.4f} to {max(ratios):.4f}), "
                     f"more in {more} of {len(ratios)} rounds")
        print(line)
