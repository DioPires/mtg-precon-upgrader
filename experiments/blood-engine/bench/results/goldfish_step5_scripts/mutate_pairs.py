"""mutate_pairs.py [TITLE ...]: each edit of EDITS by itself in a copy of adapter/, bench/ and tests/, for
test_goldfish_pairs.py, the cases of goldfish_pairs.py in test_bench.py, and test_compare_stages.py's test of an
answer's bytes. Every test that fails is named, with the first line of why. In a new temporary folder, which this run
makes and takes away. With pytest, from the repository root."""
import os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

BASE = Path("experiments/blood-engine").resolve()
sys.path.insert(0, str(BASE / "bench/results/goldfish_step2_scripts"))
import outcome

PAIRS = "goldfish_pairs.py"
ANSWER = """        return python_baseline.fingerprint(
            [[asdict(game) for game in chunk] for chunk in decoded(answer, request).chunks])"""
EDITS = {
    "no edit": (PAIRS, "", ""),
    "a sample's exit code and times are not looked at": (
        PAIRS, "        goldfish_run.times_of(done, len(request.chunks))\n", ""),
    "a deck that one does not play is not refused": (PAIRS, "if deck_id not in both]", "if False]"),
    "a deck that one does not play is left out unsaid": (
        PAIRS, "    if alone := [deck_id for deck_id in args.decks if deck_id not in both]:\n",
        "    args.decks = [deck_id for deck_id in args.decks if deck_id in both]\n    if alone := []:\n"),
    "every deck of the first is timed": (PAIRS, " if deck_id in goldfish_run.PLAYS[args.now]]", "]"),
    "every answer has the same fingerprint": (PAIRS, ANSWER, '        return "0" * 64'),
    "an answer is not held against the contract": (
        PAIRS, ANSWER, '        import json\n        return python_baseline.fingerprint(json.loads(answer)["chunks"])'),
    "the digest is taken of the digest": (
        PAIRS, ANSWER, ANSWER.replace("fingerprint(", "fingerprint(python_baseline.fingerprint(") + ")"),
    "the digest is taken of keys as they come": ("python_baseline.py", "sort_keys=True, ", ""),
    "before and now are swapped": (
        "compare_stages.py", '{"before": args.before, "now": args.now, "again": args.before}',
        '{"before": args.now, "now": args.before, "again": args.now}'),
    "the answers are said to be the same bytes": (
        "compare_stages.py", "len(set().union(*answers.values())) == 1", "True"),
    "figures are not asked for": (PAIRS, ", answer=kind)", ")"),
    "the answer that is asked for is dropped": (PAIRS, "kind=args.answer", 'kind="records"'),
    "what sends none is not named": (PAIRS, "{', '.join(none)} sends no figures", "no figures"),
    "figures have the same fingerprint": (
        PAIRS, '        if kind == "figures":\n', '        if kind == "figures":\n            return "0" * 64\n'),
    "figures are asked of a label that sends none": (PAIRS, 'if args.answer == "figures" and', "if False and"),
    "a report that is there is written over": (
        PAIRS, "    with python_baseline.results_file(parser, args.json) as write:\n",
        "    args.json.unlink(missing_ok=True)\n    with python_baseline.results_file(parser, args.json) as write:\n"),
    "a report is written in place": (
        PAIRS, "    with python_baseline.results_file(parser, args.json) as write:\n",
        "    import contextlib, json\n    args.json.touch(exist_ok=False)\n"
        "    with contextlib.nullcontext(lambda report: args.json.write_text(json.dumps(report))) as write:\n"),
    "an answer's sha1 is of its text": (
        "compare_stages.py", "run.sha1(answer)", 'run.sha1(answer.replace(b"\\r\\n", b"\\n"))'),
    "the binaries are not looked at after a deck": (
        "compare.py", "if fault := run.fault(label, stages or run.STAGES):", "if fault := None:"),
}

with tempfile.TemporaryDirectory() as work:
    for number, (title, (file, text, new)) in enumerate(EDITS.items()):
        if sys.argv[1:] and title not in sys.argv[1:]:
            continue
        engine = Path(work) / str(number) / "experiments/blood-engine"
        for folder in ("adapter", "bench", "tests"):
            shutil.copytree(BASE / folder, engine / folder, ignore=shutil.ignore_patterns("results", "__pycache__"))
        for name in ("engine", "goldfish", "bench/results"):
            (engine / name).symlink_to(BASE / name)
        for name in ("scripts", "data"):
            (engine.parents[1] / name).symlink_to(BASE.parents[1] / name)
        path = engine / "bench" / file
        source = path.read_text()
        if text and source.count(text) != 1:
            sys.exit(f"{file}: {source.count(text)} times: {text}")
        path.write_text(source.replace(text, new) if text else source)
        done = subprocess.run(
            ["uv", "run", "--with", "pytest", "python", "-B", "-m", "pytest", "-q", "-rf", "--tb=line", "--no-header",
             "-p", "no:cacheprovider", "tests/test_goldfish_pairs.py", "tests/test_bench.py",
             "tests/test_compare_stages.py", "-k", "goldfish_pairs or s_bytes_are_those"],
            cwd=engine, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            env={**os.environ, "COLUMNS": "300"})
        said = outcome.masked(done.stdout)
        failed = [line[:220] for line in re.findall(r"^FAILED (?:.*/)?(test_\S+\.py.*)$", said, re.M)]
        print(f"{title}: exit code {done.returncode}; {said.splitlines()[-1]}", *failed, sep="\n    ", flush=True)
