"""mutate.py: each edit of EDITS by itself in a copy of goldfish/ with kept_attackers.patch applied (beside this file;
the change was not kept), built as the listed binaries are and listed after broodfire-2, as kept-attackers, for two
files of tests at 320 games: test_goldfish_same_answers.py, which holds it to broodfire-2 on the binary's own
shuffles, and test_goldfish_blood.py, which holds it to Python. What each says is told, up to its first assertion
that fails (step 2's outcome.py). After the edits, for the first file alone, three programs around the binary of no
edit: one that writes its answer anew, the control of the two others, which change a number of it only where they are
asked for one chunk, or only where for more. In a new temporary folder, which this run makes and takes away. With
pytest, from the repository root."""
import os, shutil, subprocess, sys, tempfile
from pathlib import Path

BASE = Path("experiments/blood-engine")
PATCH = (BASE / "bench/results/goldfish_step5_scripts/kept_attackers.patch").resolve()
sys.path.insert(0, str(BASE / "bench/results/goldfish_step2_scripts"))
import outcome

BLOOD = Path.home() / ".blood/bin/blood"
FILLED = "    for permanent in game.board.permanents {\n        if !permanent.tapped"
SHUFFLED = "            dealer.rng.shuffle(mut library)\n"
EDITS = {
    "no edit": (),
    "the list is not emptied before it is filled": (("combat", "    attackers.clear()\n" + FILLED, FILLED),),
    "the list is not given back": (("combat", "    game.attackers = move attackers\n", ""),),
    "each library shuffled twice": (("deals", SHUFFLED, SHUFFLED * 2),),
    "each chunk off the next seed": (("deals", ".. } { seed } else", ".. } { seed + 1 } else"),),
}
# The first turn's lands of the last game.
OTHERWISE = """#!{python}
import json, subprocess, sys
asked = sys.stdin.read()
done = subprocess.run(["{binary}"], input=asked, capture_output=True, text=True)
answer = json.loads(done.stdout)
if len(json.loads(asked)["chunks"]) {when}:
    answer["chunks"][-1][-1]["turns"][0][0] += 1
sys.stdout.write(json.dumps(answer, separators=(",", ":")))
sys.stderr.write(done.stderr)
"""
AROUND = {"a program that writes the same answer anew": "== 0", "another answer to one chunk alone": "== 1",
          "another answer to more than one chunk": "> 1"}
RUNNER = """
import sys
from pathlib import Path
BASE = "experiments/blood-engine/"
sys.path[:0] = [BASE + "adapter", BASE + "bench", BASE + "tests", BASE + "bench/results/goldfish_step2_scripts"]
import pytest, goldfish_run, outcome, run
binary, last = Path(sys.argv[1]), goldfish_run.BROODFIRE
goldfish_run.STAGES["kept-attackers"] = goldfish_run.STAGES[last]._replace(
    binary=binary, sha1=run.sha1(binary.read_bytes()))
goldfish_run.PLAYS["kept-attackers"] = goldfish_run.PLAYS[last]
sys.exit(pytest.main(["-q", "-p", "no:cacheprovider", "--no-header", BASE + "tests/" + sys.argv[2], "-k", sys.argv[3]],
                     plugins=[outcome]))
"""
FILES = {"test_goldfish_same_answers.py": "kept-attackers",
         "test_goldfish_blood.py": "kept-attackers and not the_one_listed"}
ENV = {**os.environ, "BLOOD_CACHE_DIR": str(Path.home() / ".blood/cache"), "BLOOD_TOOLCHAIN_AUTO": "0",
       "BLOOD_PARITY_GAMES": "320"}


def tested(binary: Path, file: str) -> str:
    done = subprocess.run(["uv", "run", "--with", "pytest", "python", "-c", RUNNER, str(binary), file, FILES[file]],
                          env=ENV, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    said = outcome.masked(done.stdout)
    found, lines = outcome.verdict(said)
    if (found == "SURVIVES") != (done.returncode == 0):
        return f"{file}: INVALID, exit code {done.returncode}\n      {said[-600:]}"
    return "\n      ".join([f"{file}: {found}", *(lines[:1] or said.splitlines()[-1:])])


def built(folder: Path, edits: tuple) -> Path:
    shutil.copytree(BASE / "goldfish", folder, ignore=shutil.ignore_patterns("build"))
    subprocess.run(["git", "apply", "-p4", PATCH], cwd=folder, check=True)     # -p4: from this folder on
    for file, text, new in edits:
        path = folder / f"{file}.blood"
        source = path.read_text()
        if source.count(text) != 1:
            sys.exit(f"{file}: {source.count(text)} times: {text}")
        path.write_text(source.replace(text, new))
    subprocess.run([BLOOD, "build", "--lto", "thin", "-o", "goldfish"], cwd=folder, env=ENV, check=True,
                   capture_output=True)
    return folder / "goldfish"


with tempfile.TemporaryDirectory() as work:
    for number, (title, edits) in enumerate(EDITS.items()):
        binary = built(Path(work) / str(number), edits)
        print(f"{title}:", *(tested(binary, file) for file in FILES), sep="\n    ", flush=True)
        if number == 0:
            whole = binary
    for number, (title, when) in enumerate(AROUND.items()):
        binary = Path(work) / f"around_{number}"
        binary.write_text(OTHERWISE.format(python=sys.executable, binary=whole, when=when))
        binary.chmod(0o755)
        print(f"{title}:", tested(binary, "test_goldfish_same_answers.py"), sep="\n    ", flush=True)
