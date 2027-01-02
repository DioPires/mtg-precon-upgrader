"""hands.py: the two hands of tests/test_goldfish_replayed.py that are played on the binary against literals, on the
source as it stands and on each edit below by itself, built as mutate.py does. By edit: the turns' combats that a test
finds where they are not the literals. An edit that neither hand sees is the control's like: other tests see it."""
import os, re, shutil, subprocess, sys, tempfile
from pathlib import Path
sys.path.insert(1, "experiments/blood-engine/bench/results/goldfish_step2_scripts")
import outcome

BASE = Path("experiments/blood-engine")
RUNNER = """
import sys
from pathlib import Path
sys.path[:0] = ["experiments/blood-engine/adapter", "experiments/blood-engine/bench", "experiments/blood-engine/tests"]
import pytest, goldfish_run, run
binary = Path(sys.argv[1])
stage = goldfish_run.STAGES[goldfish_run.BROODFIRE]._replace(binary=binary, sha1=run.sha1(binary.read_bytes()))
goldfish_run.STAGES[goldfish_run.BROODFIRE] = stage
sys.exit(pytest.main(["-q", "-p", "no:cacheprovider", "--no-header", "--tb=line",
                      "experiments/blood-engine/tests/test_goldfish_replayed.py", "-k", "on_the_binary"]))
"""
EDITS = {
    "as it stands": None,
    "nothing drawn as a creature enters": ("game", "for _ in 0..each.draws * times { game.draw() }", ""),
    "a doubled trigger draws once": (
        "game", "for _ in 0..each.draws * times { game.draw() }", "for _ in 0..each.draws { game.draw() }"),
    "a doubled trigger puts one counter": (
        "game", "game.board.grow(entered, each.counters * times)", "game.board.grow(entered, each.counters)"),
    "every hatched creature attacks in its turn": (
        "hatch", "if ready_from is .Some(turn) { game.board.make_ready(card, turn, mut game.trace) }",
        "game.board.make_ready(card, game.pool.turn, mut game.trace)"),
}

with tempfile.TemporaryDirectory() as work:
    for number, (name, edit) in enumerate(EDITS.items()):
        folder = Path(work).resolve() / str(number)
        shutil.copytree(BASE / "goldfish", folder, ignore=shutil.ignore_patterns("build"))
        if edit:
            file, text, new = edit
            source = (folder / f"{file}.blood").read_text()
            if source.count(text) != 1:
                raise SystemExit(f"{name}: {source.count(text)} times: {text}")
            (folder / f"{file}.blood").write_text(source.replace(text, new))
        env = {**os.environ, "BLOOD_CACHE_DIR": str(Path.home() / ".blood/cache"), "BLOOD_TOOLCHAIN_AUTO": "0"}
        subprocess.run([str(Path.home() / ".blood/bin/blood"), "build", "--lto", "thin", "-o", "bin"], cwd=folder,
                       env=env, check=True, capture_output=True)
        done = subprocess.run([sys.executable, "-c", RUNNER, str(folder / "bin")], env=env, capture_output=True,
                              text=True)
        if done.returncode not in (0, 1):
            raise SystemExit(f"{name}: exit code {done.returncode}")
        said = outcome.masked(done.stdout)
        print(name, *re.findall(r"^(?:E +)?(assert .*|Assertion.*)$", said, re.M), said.splitlines()[-1], sep="\n    ")
