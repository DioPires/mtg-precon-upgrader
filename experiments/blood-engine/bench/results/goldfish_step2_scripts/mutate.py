"""mutate.py WORKERS [NUMBER ...]: each edit of edits.py by itself in a copy of goldfish/, built as the listed binary is
and put in its place for tests/test_goldfish_blood.py at 320 games, up to the first assertion that fails (outcome.py).
An edit counts as caught by that alone; one that only makes the binary stop or refuse, and one that is not built or
whose tests do not run, are said apart. The first line of all is the control, no edit. Python's games are the same for
every edit: the first run of a test keeps them, by the test and its how-manieth call, and the others read them. All of
it is in a new temporary folder, which this run makes and takes away. The tests of the binary before it and of the
source text are left out. With pytest."""
import os, re, shutil, signal, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import edits, outcome

BASE = Path("experiments/blood-engine")
RUNNER = """
import sys
from pathlib import Path
BASE = "experiments/blood-engine/"
sys.path[:0] = [BASE + "adapter", BASE + "bench", BASE + "tests", BASE + "bench/results/goldfish_step2_scripts"]
import os, pickle
import pytest, goldfish_reference, goldfish_run, outcome, run
play, calls, kept = goldfish_reference.play, {}, Path(sys.argv[2])


def kept_play(*args):
    test = os.environ["PYTEST_CURRENT_TEST"].split("::")[1].rsplit(" ", 1)[0].replace("/", "_")
    calls[test] = calls.get(test, 0) + 1
    path = kept / f"{test}_{calls[test]}"
    if path.exists():
        return pickle.loads(path.read_bytes())
    played = play(*args)
    part = path.with_name(f"part_{os.getpid()}")
    part.write_bytes(pickle.dumps(played))
    part.rename(path)
    return played


goldfish_reference.play = kept_play
binary = Path(sys.argv[1])
stage = goldfish_run.STAGES[goldfish_run.ZADA]._replace(binary=binary, sha1=run.sha1(binary.read_bytes()))
goldfish_run.STAGES[goldfish_run.ZADA] = stage
sys.exit(pytest.main(["-q", "-p", "no:cacheprovider", "--no-header", "experiments/blood-engine/tests/"
                      "test_goldfish_blood.py", "-k", "not anvil-2 and not one_place and not from_before and "
                      "not the_one_listed and not early_exit"], plugins=[outcome]))
"""


def tried(work: Path, number: int, edit) -> str:
    folder = work / str(number)
    shutil.copytree(BASE / "goldfish", folder, ignore=shutil.ignore_patterns("build"))
    title = "no edit"
    if edit:
        file, text, new = edit
        path = folder / f"{file}.blood"
        source = path.read_text()
        assert source.count(text) == 1, (number, file, text)
        path.write_text(source.replace(text, new))
        title = f"{file}.blood: {text!r} -> {new!r}"
    env = {**os.environ, "BLOOD_CACHE_DIR": str(Path.home() / ".blood/cache"), "BLOOD_TOOLCHAIN_AUTO": "0",
           "BLOOD_PARITY_GAMES": "320"}
    built = subprocess.run([str(Path.home() / ".blood/bin/blood"), "build", "--lto", "thin", "-o", "bin"], cwd=folder,
                           env=env, capture_output=True, text=True)
    if built.returncode:
        said = outcome.masked(re.sub(r"\x1b\[[0-9;]*m", "", built.stdout + built.stderr))
        return f"{number} INVALID, not built: {title}\n    {said[:300]}"
    test = subprocess.Popen(["uv", "run", "--with", "pytest", "python", "-c", RUNNER, str(folder / "bin"),
                             str(work / "python")], env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)
    try:
        said = test.communicate(timeout=600)[0]
    except subprocess.TimeoutExpired:
        os.killpg(test.pid, signal.SIGKILL)         # this edit's own processes
        test.communicate()
        return f"{number} INVALID, stopped after 600 s: {title}"
    said = outcome.masked(said)
    found, lines = outcome.verdict(said)
    assert (found == "SURVIVES") == (test.returncode == 0), said[-2000:]
    return "\n    ".join([f"{number} {found}: {title}", *(lines or said.splitlines()[-1:])])


every = [None, *edits.read(BASE / "bench/results/mutations_goldfish_step1_run7.txt", BASE / "goldfish"), *edits.NEW]
numbers = list(map(int, sys.argv[2:])) or range(len(every))
with tempfile.TemporaryDirectory() as work, ThreadPoolExecutor(int(sys.argv[1])) as pool:
    work, results = Path(work).resolve(), []
    (work / "python").mkdir()
    for result in pool.map(lambda number: tried(work, number, every[number]), numbers):
        results.append(result)
        print(result, flush=True)
print({word: sum(result.split(" ", 2)[1].startswith(word) for result in results) for word in (
    "fails", "HARNESS", "RAISES", "INVALID", "SURVIVES")}, "of", len(results), "with the control, where it ran")
