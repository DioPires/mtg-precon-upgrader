"""mutate_answers.py: each edit of EDITS by itself in a copy of adapter/, bench/ and tests/, of goldfish_answers.py, for
test_goldfish_answers.py and that script's cases in test_bench.py. Otherwise as mutate_pairs.py. With pytest, from the
repository root."""
import os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

BASE = Path("experiments/blood-engine").resolve()
sys.path.insert(0, str(BASE / "bench/results/goldfish_step2_scripts"))
import outcome

EDITS = {
    "no edit": ("", ""),
    "figures are the ones before": (
        '{"before": "records", "now": "figures", "again": "records"}',
        '{"before": "figures", "now": "records", "again": "figures"}'),
    "the control is of figures": ('"again": "records"}', '"again": "figures"}'),
    "the binary is asked for records alone": (
        "answer=answer) for answer in", 'answer="records") for answer in'),
    "end to end, records alone are asked for": (
        'side = "shuffled" if answer == "records" else f"shuffled-{answer}"', 'side = "shuffled"'),
    "another measure is judged end to end": ('"judged": ("end_to_end_cpu_s",)', '"judged": ("python_cpu_s",)'),
    "every answer has the same fingerprint": (
        "return python_baseline.fingerprint([", 'return "0" * 64 or python_baseline.fingerprint(['),
    "a side's exit code is not looked at": ("if done.returncode:", "if False:"),
    "Python's part holds the binary's": (' - took["engine_cpu_s"]', ""),
    "the sha256 of a sample's values is called an answer's sha1": (
        ' - took["engine_cpu_s"]}', ' - took["engine_cpu_s"], "answer_sha1": took["fingerprint"]}'),
    "a label of records alone is taken": (
        '"--label", choices=goldfish_run.WITH_FIGURES', '"--label", choices=goldfish_run.STAGES'),
}

with tempfile.TemporaryDirectory() as work:
    for number, (title, (text, new)) in enumerate(EDITS.items()):
        engine = Path(work) / str(number) / "experiments/blood-engine"
        for folder in ("adapter", "bench", "tests"):
            shutil.copytree(BASE / folder, engine / folder, ignore=shutil.ignore_patterns("results", "__pycache__"))
        for name in ("engine", "goldfish", "bench/results"):
            (engine / name).symlink_to(BASE / name)
        for name in ("scripts", "data"):
            (engine.parents[1] / name).symlink_to(BASE.parents[1] / name)
        path = engine / "bench/goldfish_answers.py"
        source = path.read_text()
        if text and source.count(text) != 1:
            sys.exit(f"{source.count(text)} times: {text}")
        path.write_text(source.replace(text, new) if text else source)
        done = subprocess.run(
            ["uv", "run", "--with", "pytest", "python", "-B", "-m", "pytest", "-q", "-rf", "--tb=line", "--no-header",
             "-p", "no:cacheprovider", "tests/test_goldfish_answers.py", "tests/test_bench.py", "-k", "answers"],
            cwd=engine, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            env={**os.environ, "COLUMNS": "300"})
        said = outcome.masked(done.stdout)
        failed = [line[:220] for line in re.findall(r"^FAILED (?:.*/)?(test_\S+\.py.*)$", said, re.M)]
        print(f"{title}: exit code {done.returncode}; {said.splitlines()[-1]}", *failed, sep="\n    ", flush=True)
