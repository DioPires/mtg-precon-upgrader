"""replayed.py WORKERS: each of edits.py's NEW by itself, built as mutate.py does, against the exporter's own tests that
came with broodfire-hatchery (SINCE_BROODFIRE of tests/test_goldfish_replayed.py), each to its end. By test: how many
edits it fails on, how many of them on a literal of its own, and the first such."""
import os, re, shutil, subprocess, sys, tempfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(1, "experiments/blood-engine/bench/results/goldfish_step2_scripts")
import edits, outcome

BASE = Path("experiments/blood-engine")
RUNNER = """
import sys
from pathlib import Path
sys.path[:0] = ["experiments/blood-engine/adapter", "experiments/blood-engine/bench", "experiments/blood-engine/tests"]
import pytest, goldfish_run, run
binary = Path(sys.argv[1])
stage = goldfish_run.STAGES[goldfish_run.BROODFIRE]._replace(binary=binary, sha1=run.sha1(binary.read_bytes()))
goldfish_run.STAGES[goldfish_run.BROODFIRE] = stage
sys.path.insert(0, "experiments/blood-engine/tests")
import test_goldfish_replayed as tests
names = " or ".join(name.split(".")[1] for name in tests.SINCE_BROODFIRE)
sys.exit(pytest.main(["-q", "-p", "no:cacheprovider", "--no-header", "--tb=line", "-rf",
                      "experiments/blood-engine/tests/test_goldfish_replayed.py", "-k", f"broodfire-2 and ({names})"]))
"""


def tried(work: Path, number: int):
    folder = work / str(number)
    shutil.copytree(BASE / "goldfish", folder, ignore=shutil.ignore_patterns("build"))
    file, text, new = edits.NEW[number]
    path = folder / f"{file}.blood"
    source = path.read_text()
    if source.count(text) != 1:
        raise SystemExit(f"{number}, {file}: {source.count(text)} times: {text}")
    path.write_text(source.replace(text, new))
    env = {**os.environ, "BLOOD_CACHE_DIR": str(Path.home() / ".blood/cache"), "BLOOD_TOOLCHAIN_AUTO": "0",
           "BLOOD_PARITY_GAMES": "320", "COLUMNS": "400"}
    subprocess.run([str(Path.home() / ".blood/bin/blood"), "build", "--lto", "thin", "-o", "bin"], cwd=folder,
                   env=env, check=True, capture_output=True)
    done = subprocess.run(["uv", "run", "--with", "pytest", "python", "-c", RUNNER, str(folder / "bin")], env=env,
                          capture_output=True, text=True)
    return re.findall(r"^FAILED \S*\[(?:\w+)\.(\w+)-\d+-broodfire-2\] - (.*)$", outcome.masked(done.stdout),
                      re.M), done.returncode


failed, own, by_edit = defaultdict(int), defaultdict(list), [set()]
with tempfile.TemporaryDirectory() as work, ThreadPoolExecutor(int(sys.argv[1])) as pool:
    work = Path(work).resolve()
    for number, (found, code) in enumerate(pool.map(lambda number: tried(work, number), range(len(edits.NEW)))):
        if code not in (0, 1) or bool(found) != bool(code):
            raise SystemExit(f"{number}: exit code {code}, {len(found)} tests that fail")
        file, text, new = edits.NEW[number]
        by_edit.append({number} if found else set())
        for test, message in found:
            failed[test] += 1
            if message.startswith("AssertionError") and "is not Python's" not in message:
                own[test].append(f"{file}.blood: {text[:70]!r} -> {new[:70]!r}: {message[:150]}")
print(len(set().union(*by_edit)), "of", len(edits.NEW), "edits fail one or more; the first of a literal, by test")
for test in sorted(failed):
    print(f"{test}: fails on {failed[test]} of {len(edits.NEW)}, on a literal of its own on {len(own[test])}",
          *own[test][:1], sep="\n    ")
