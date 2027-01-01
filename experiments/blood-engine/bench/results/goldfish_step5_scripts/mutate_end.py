"""mutate_end.py [TITLE ...]: each edit of EDITS by itself in a copy of adapter/, bench/ and tests/, for the tests of
what is said of a label that leaves out tries of a search, of the two bounds of its count, and of a sample's peak. The
first failure of each test is given, a line each. In a new temporary folder, which this run makes and takes away. With
pytest, from the repository root. Exit 1 if an edit does as it should not: the last column says what it should."""
import os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

BASE = Path("experiments/blood-engine").resolve()
sys.path.insert(0, str(BASE / "bench/results/goldfish_step2_scripts"))
import outcome

PARITY, RUN, STAGES, PEAK = ("bench/goldfish_parity.py", "adapter/goldfish_run.py", "bench/compare_stages.py",
                             "tests/test_compare_stages.py")
CLAUSE = "if args.label in goldfish_run.FEWER_TRIES and not pinned else"
BOUNDS = "min(game.work.match, 1) <= own.work.match <= game.work.match"
SAMPLE = '**{key: int(re.search(rf"(\\d+)  {name}$", usage, re.MULTILINE)[1]) for key, name in TIMED.items()}'
PEAK_BYTES = '"peak_bytes": int(re.search(r"(\\d+)  maximum", usage)[1])'
# The edit: the file, its text, the new one, and whether the tests are to fail.
EDITS = {
    "no edit": (PARITY, "", "", False),
    "that tries are left out is never said": (PARITY, CLAUSE, "if False else", True),
    "it is said of every label": (PARITY, CLAUSE, "if not pinned else", True),
    "it is said beside the pinned exporter": (PARITY, CLAUSE, "if args.label in goldfish_run.FEWER_TRIES else", True),
    "no upper bound": (RUN, BOUNDS, "min(game.work.match, 1) <= own.work.match", True),
    "one try more than Python's passes": (RUN, BOUNDS, BOUNDS + " + 1", True),
    # The next one and the last of the bounds change nothing: a count that is Python's is the same either way.
    "all of Python's tries are not let through": (RUN, BOUNDS, BOUNDS.replace("match <= game", "match < game"), False),
    "no lower bound": (RUN, BOUNDS, "own.work.match <= game.work.match", True),
    "one try does not pass": (RUN, BOUNDS, BOUNDS.replace("match, 1)", "match, 2)"), True),
    "no try where Python makes none is not let through": (
        RUN, BOUNDS, BOUNDS.replace("min(game.work.match, 1)", "1"), False),
    "a peak in KiB": (STAGES, SAMPLE, f"{SAMPLE}, {PEAK_BYTES} // 1024", True),
    "a peak of 1,024 times as much": (STAGES, SAMPLE, f"{SAMPLE}, {PEAK_BYTES} * 1024", True),
    "a peak of 1,000 bytes a KiB": (STAGES, SAMPLE, f"{SAMPLE}, {PEAK_BYTES} * 1000 // 1024", True),
    "another test's process held 700 MiB before": (
        PEAK, "MIB = 2 ** 20\n", "MIB = 2 ** 20\nsubprocess.run([sys.executable, '-c', 'b\"1\" * (700 * 2**20)'], "
        "check=True)\n", False),
}

wrong = False
with tempfile.TemporaryDirectory() as work:
    for number, (title, (file, text, new, fails)) in enumerate(EDITS.items()):
        if sys.argv[1:] and title not in sys.argv[1:]:
            continue
        engine = Path(work) / str(number) / "experiments/blood-engine"
        for folder in ("adapter", "bench", "tests"):
            shutil.copytree(BASE / folder, engine / folder, ignore=shutil.ignore_patterns("results", "__pycache__"))
        for name in ("engine", "goldfish", "bench/results"):
            (engine / name).symlink_to(BASE / name)
        for name in ("scripts", "data"):
            (engine.parents[1] / name).symlink_to(BASE.parents[1] / name)
        source = (engine / file).read_text()
        if text and source.count(text) != 1:
            sys.exit(f"{file}: {source.count(text)} times: {text}")
        (engine / file).write_text(source.replace(text, new) if text else source)
        done = subprocess.run(
            ["uv", "run", "--with", "pytest", "python", "-B", "-m", "pytest", "-q", "-rf", "--tb=line", "--no-header",
             "-p", "no:cacheprovider", "tests/test_goldfish_bench.py", "tests/test_compare_stages.py", "-k",
             "leaves_out_tries or count_of_tries or further_games or the_peak_and_the_times"],
            cwd=engine, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            env={**os.environ, "COLUMNS": "300"})
        said = outcome.masked(done.stdout)
        failed = [line[:220] for line in re.findall(r"^FAILED (?:.*/)?(test_\S+\.py.*)$", said, re.M)]
        as_it_should = done.returncode == int(fails) and all("AssertionError" in line or " - assert" in line
                                                             for line in failed)
        wrong |= not as_it_should
        print(f"{title}: exit code {done.returncode}; {said.splitlines()[-1]}; "
              f"{'as it should' if as_it_should else 'NOT AS IT SHOULD'}", *failed, sep="\n    ", flush=True)
sys.exit(wrong)
