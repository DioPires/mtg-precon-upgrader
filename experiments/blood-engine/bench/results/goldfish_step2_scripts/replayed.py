"""replayed.py WORKERS: each edit of edits.py's NEW by itself, built as mutate.py does, against the exporter's own
tests that came with zada-hedron-grinder (SINCE_ZADA of tests/test_goldfish_replayed.py), each to its end. By test: how
many edits it fails on, how many of them on a literal of its own, and the first such."""
import os, re, shutil, subprocess, sys, tempfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import edits

BASE = Path("experiments/blood-engine")
RUNNER = """
import sys
from pathlib import Path
sys.path[:0] = ["experiments/blood-engine/adapter", "experiments/blood-engine/bench", "experiments/blood-engine/tests"]
import pytest, goldfish_run, run
binary = Path(sys.argv[1])
stage = goldfish_run.STAGES[goldfish_run.ZADA]._replace(binary=binary, sha1=run.sha1(binary.read_bytes()))
goldfish_run.STAGES[goldfish_run.ZADA] = stage
sys.path.insert(0, "experiments/blood-engine/tests")
import test_goldfish_replayed as tests
names = " or ".join(name.split(".")[1] for name in tests.SINCE_ZADA)
sys.exit(pytest.main(["-q", "-p", "no:cacheprovider", "--no-header", "--tb=line", "-rf",
                      "experiments/blood-engine/tests/test_goldfish_replayed.py", "-k", f"zada-3 and ({names})"]))
"""


def tried(work: Path, number: int):
    folder = work / str(number)
    shutil.copytree(BASE / "goldfish", folder, ignore=shutil.ignore_patterns("build"))
    file, text, new = edits.NEW[number]
    path = folder / f"{file}.blood"
    source = path.read_text()
    assert source.count(text) == 1, (number, file, text)
    path.write_text(source.replace(text, new))
    env = {**os.environ, "BLOOD_CACHE_DIR": str(Path.home() / ".blood/cache"), "BLOOD_TOOLCHAIN_AUTO": "0",
           "BLOOD_PARITY_GAMES": "320", "COLUMNS": "400"}
    subprocess.run([str(Path.home() / ".blood/bin/blood"), "build", "--lto", "thin", "-o", "bin"], cwd=folder,
                   env=env, check=True, capture_output=True)
    done = subprocess.run(["uv", "run", "--with", "pytest", "python", "-c", RUNNER, str(folder / "bin")], env=env,
                          capture_output=True, text=True)
    return re.findall(r"^FAILED \S*\[(?:\w+)\.(\w+)-\d+-zada-3\] - (.*)$", done.stdout, re.M), done.returncode


failed, own = defaultdict(int), defaultdict(list)
with tempfile.TemporaryDirectory() as work, ThreadPoolExecutor(int(sys.argv[1])) as pool:
    work = Path(work).resolve()
    for number, (found, code) in enumerate(pool.map(lambda number: tried(work, number), range(len(edits.NEW)))):
        assert code in (0, 1) and bool(found) == bool(code), (number, code)
        file, text, new = edits.NEW[number]
        for test, message in found:
            failed[test] += 1
            if message.startswith("AssertionError") and "is not Python's" not in message:
                own[test].append(f"{file}.blood: {text[:70]!r} -> {new[:70]!r}: {message[:150]}")
for test in sorted(failed):
    print(f"{test}: fails on {failed[test]} of {len(edits.NEW)}, on a literal of its own on {len(own[test])}",
          *own[test][:1], sep="\n    ")
