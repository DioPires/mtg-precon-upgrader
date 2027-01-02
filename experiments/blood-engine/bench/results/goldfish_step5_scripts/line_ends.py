"""line_ends.py TEST_FILE: test_goldfish_same_answers.py, or an earlier form of it, on two programs around broodfire-2
whose answers differ in bytes that Python's text mode does not show: a line feed after each "turns": for the label
before, a carriage return and a line feed for the one after. The control: a line feed from both. Neither changes what
the JSON says. At 320 games, with pytest, from the repository root."""
import os, subprocess, sys, tempfile
from pathlib import Path

BASE = Path("experiments/blood-engine")
sys.path.insert(0, str(BASE / "bench/results/goldfish_step2_scripts"))
import outcome

AROUND = """#!{python}
import subprocess, sys
done = subprocess.run(["{binary}"], input=sys.stdin.buffer.read(), capture_output=True)
sys.stdout.buffer.write(done.stdout.replace(b'"turns":', b'"turns":' + {end}))
sys.stderr.buffer.write(done.stderr)
sys.exit(done.returncode)
"""
RUNNER = """
import sys
from pathlib import Path
sys.path[:0] = [f"experiments/blood-engine/{folder}" for folder in (
    "adapter", "bench", "tests", "bench/results/goldfish_step2_scripts")]
import pytest, goldfish_run, outcome, run
listed = goldfish_run.STAGES[goldfish_run.BROODFIRE]
goldfish_run.STAGES.clear()
for label, binary in zip(("first", "second"), map(Path, sys.argv[2:])):
    goldfish_run.STAGES[label] = listed._replace(binary=binary, sha1=run.sha1(binary.read_bytes()))
    goldfish_run.PLAYS[label] = goldfish_run.PLAYS[goldfish_run.BROODFIRE]
sys.exit(pytest.main(["-q", "-p", "no:cacheprovider", "--no-header", sys.argv[1]], plugins=[outcome]))
"""


def tested(file: str, binaries: list[Path]) -> str:
    done = subprocess.run(["uv", "run", "--with", "pytest", "python", "-c", RUNNER, file, *map(str, binaries)],
                          env={**os.environ, "BLOOD_PARITY_GAMES": "320"}, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True)
    said = outcome.masked(done.stdout)
    found, lines = outcome.verdict(said)
    if (found == "SURVIVES") != (done.returncode == 0):
        return f"INVALID, exit code {done.returncode}\n{said[-900:]}"
    return "\n    ".join([found, *(lines[:1] or said.splitlines()[-1:])])


with tempfile.TemporaryDirectory() as work:
    binaries = {}
    for name, end in (("lf", b"\n"), ("lf_again", b"\n"), ("crlf", b"\r\n")):
        binaries[name] = Path(work) / name
        binaries[name].write_text(AROUND.format(
            python=sys.executable, binary=(BASE / "goldfish/build/broodfire-2/goldfish").resolve(), end=end))
        binaries[name].chmod(0o755)
    print("a line feed from both:", tested(sys.argv[1], [binaries["lf"], binaries["lf_again"]]), sep="\n    ")
    print("a carriage return more from the second:", tested(sys.argv[1], [binaries["lf"], binaries["crlf"]]),
          sep="\n    ")
