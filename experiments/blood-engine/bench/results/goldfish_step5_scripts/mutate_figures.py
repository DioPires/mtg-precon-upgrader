"""mutate_figures.py: each edit of EDITS by itself in a copy of goldfish/, built as figures-1 is and put in its place,
for test_goldfish_figures_blood.py at 320 games and 2 random decks a draw. What it says is told, up to the first
assertion that fails (step 2's outcome.py), with how many tests failed. In a new temporary folder, which this run makes
and takes away. With pytest, from the repository root."""
import os, shutil, subprocess, sys, tempfile
from pathlib import Path

BASE = Path("experiments/blood-engine")
sys.path.insert(0, str(BASE / "bench/results/goldfish_step2_scripts"))
import outcome

BLOOD = Path.home() / ".blood/bin/blood"
TIMER = '            std.sys.Stdio.eprintln("chunk $index loop_ns ${std.perf.now_ns() - start}")\n'
WRITTEN = "                    records.write_figures(tables, mut out)\n"
HELD = "if held(records.turns[game * turns + turn]) { games += 1 }"
EDITS = {
    "no edit": (),
    "a value is counted once too often": (("figures", "counts.insert_copy(at, 0)", "counts.insert_copy(at, 1)"),),
    "a value is written one too high": (("figures", "out.u64(value.to_u64())", "out.u64(value.to_u64() + 1)"),),
    "two histograms change places": (
        ("figures", '"pressure", |turn| turn.pressure', '"pressure", |turn| turn.available_mana'),
        ("figures", '"available_mana", |turn| turn.available_mana', '"available_mana", |turn| turn.pressure')),
    "two counts change places": (
        ("figures", '"commander_cast", |turn| turn.commander_cast', '"commander_cast", |turn| turn.first_threat'),
        ("figures", '"first_threat", |turn| turn.first_threat', '"first_threat", |turn| turn.commander_cast')),
    "a histogram is of the turn before": (
        ("figures", "field(records.turns[game * turns + turn])",
         "field(records.turns[game * turns + (if turn > 0 { turn - 1 } else { 0 })])"),),
    "a count is of the last turn": (("figures", HELD, HELD.replace("+ turn]", "+ turns - 1]")),),
    "the first game is left out of the histograms": (
        ("figures", "        for game in 0..records.games.len() {\n            let value",
         "        for game in 1..records.games.len() {\n            let value"),),
    "the first game is left out of the counts": (
        ("figures", f"        for game in 0..records.games.len() {{\n            {HELD}",
         f"        for game in 1..records.games.len() {{\n            {HELD}"),),
    "a chunk has a game more": (
        ("figures", 'out.field_u64("games", records.games.len())', 'out.field_u64("games", records.games.len() + 1)'),),
    "values that fall": (("figures", "|known| known < value", "|known| known > value"),),
    "a line counts from the turn after it was assembled": (("figures", "first <= turn", "first < turn"),),
    "a line never assembled counts": (("figures", "first != 0 && ", ""),),
    "a turn's own assemblies alone": (("figures", "first <= turn", "first == turn"),),
    "another line's turns": (
        ("figures", "records.assembly[game * lines + line]", "records.assembly[game * lines + lines - 1 - line]"),),
    "the values are kept from turn to turn": (("figures", "        values.clear()\n        counts.clear()\n", ""),),
    "the audited chunk is the one before": (("main", "audit == .Some(index)", "audit == .Some(index + 1)"),),
    "the audited chunk has the next one's number": (
        ("main", 'out.field_u64("chunk", chunk)', 'out.field_u64("chunk", chunk + 1)'),),
    "an audit of the last chunk and one more": (("wire", "if chunk >= chunks", "if chunk > chunks"),),
    "a null audit is none": (
        ("wire", 'audit: if request.audit == "" {', 'audit: if request.audit == "" || request.audit == "null" {'),),
    "an audit of records passes": (("wire", 'if request.audit != "" {', "if false {"),),
    "figures with a trace pass": (("wire", "if !(request.trace is .Off) {", "if false {"),),
    "another answer is one of records": (
        ("wire", '_ => fail goldfish.Refusal { message: "answer: neither records nor figures" }', "_ => .Records"),),
    "an answer that is not said is of figures": (
        ("wire", 'pub answer: str = "records"', 'pub answer: str = "figures"'),),
    "a timer line before the refusals": (
        ("main", "        let answer = request.wanted()?\n",
         '        std.sys.Stdio.eprintln("chunk 0 loop_ns 1")\n        let answer = request.wanted()?\n'),),
    "the figures are made before the timer line": (
        ("main", TIMER, ""),
        ("main", "                .Records => records.write(tables, mut out),\n",
         "                .Records => {\n        " + TIMER + "                    records.write(tables, mut out)\n"
         "                },\n"),
        ("main", WRITTEN, WRITTEN + "        " + TIMER)),
}
RUNNER = """
import sys
from pathlib import Path
BASE = "experiments/blood-engine/"
sys.path[:0] = [BASE + "adapter", BASE + "bench", BASE + "tests", BASE + "bench/results/goldfish_step2_scripts"]
import pytest, goldfish_run, outcome, run
binary, label = Path(sys.argv[1]), goldfish_run.FIGURES
goldfish_run.STAGES[label] = goldfish_run.STAGES[label]._replace(binary=binary, sha1=run.sha1(binary.read_bytes()))
goldfish_run.WITH_FIGURES = (label,)
sys.exit(pytest.main(["-q", "-p", "no:cacheprovider", "--no-header", BASE + "tests/test_goldfish_figures_blood.py"],
                     plugins=[outcome]))
"""
ENV = {**os.environ, "BLOOD_CACHE_DIR": str(Path.home() / ".blood/cache"), "BLOOD_TOOLCHAIN_AUTO": "0",
       "BLOOD_PARITY_GAMES": "320", "BLOOD_RANDOM_DECKS": "2"}


def tested(binary: Path) -> str:
    done = subprocess.run(["uv", "run", "--with", "pytest", "python", "-c", RUNNER, str(binary)],
                          env=ENV, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    said = outcome.masked(done.stdout)
    found, lines = outcome.verdict(said)
    if (found == "SURVIVES") != (done.returncode == 0):
        return f"INVALID, exit code {done.returncode}\n      {said[-600:]}"
    return "\n      ".join([found, said.splitlines()[-1], *lines[:1]])


def built(folder: Path, edits: tuple) -> Path:
    shutil.copytree(BASE / "goldfish", folder, ignore=shutil.ignore_patterns("build"))
    for file, text, new in edits:
        path = folder / f"{file}.blood"
        source = path.read_text()
        if source.count(text) != 1:
            sys.exit(f"{file}: {source.count(text)} times: {text}")
        path.write_text(source.replace(text, new))
    made = subprocess.run([BLOOD, "build", "--lto", "thin", "-o", "goldfish"], cwd=folder, env=ENV,
                          capture_output=True, text=True)
    if made.returncode:
        sys.exit(made.stdout + made.stderr)
    return folder / "goldfish"


with tempfile.TemporaryDirectory() as work:
    for number, (title, edits) in enumerate(EDITS.items()):
        if sys.argv[1:] and title not in sys.argv[1:]:
            continue
        print(f"{title}:", tested(built(Path(work) / str(number), edits)), sep=" ", flush=True)
