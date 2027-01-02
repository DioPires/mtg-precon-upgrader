"""mutate_held.py [TITLE ...]: each edit of EDITS by itself in a copy of adapter/, bench/, goldfish/ and tests/, for the
test named beside it: what the source test of `Library` catches, what the test of a stopped run does, and how the turns
of a game's questions were once read. The binaries stay the listed ones, so an edit of a .blood file is seen by a test
that reads the source alone. Of each test that fails, the lines that say why. In a new temporary folder, which this run
makes and takes away. With pytest, from the repository root. Exit 1 if a TITLE is none of them, if one fails under no
edit, and if under an edit the cases of the test that fail are not those of CASES, each and no other (the test as a
whole where it has none there), if one fails otherwise than at an assertion or a `pytest.fail`, or if anything ends in
an error: a fixture that fails is no failure of the test. How a case failed is read from the text of pytest's summary
line. HAND_MADE are two such runs that have to be refused, each run by its title alone, and end with exit 1."""
import os, shutil, subprocess, sys, tempfile
from pathlib import Path

BASE = Path("experiments/blood-engine").resolve()
sys.path.insert(0, str(BASE / "bench/results/goldfish_step2_scripts"))
import outcome

# A test by its full name, and which of its cases.
LIBRARY = ("tests/test_goldfish_blood.py::test_the_library_is_changed_by_its_own_functions_alone", "")
STOPPED = ("tests/test_goldfish_pairs.py::test_a_run_that_is_stopped_tells_the_samples_it_had", "")
TURNS = ("tests/test_goldfish_blood.py::test_a_line_s_card_that_is_cast_is_looked_for_in_the_library", "sets-1")
UNDER = "        game.library.put_under(card)\n"
GAME, HATCH, LINES, OWN = (f"goldfish/{name}.blood" for name in ("game", "hatch", "lines", "library"))
STAGES = "bench/compare_stages.py"
UNHEARD = (STAGES, '    heard = signal.signal(signal.SIGTERM, lambda *_: sys.exit("stopped"))\n',
           "    heard = signal.getsignal(signal.SIGTERM)\n")
HAND_MADE = ("made by hand: a fixture of the test fails", "made by hand: another case than the one meant fails")
EDITS = {
    "no edit": (LIBRARY, STOPPED, TURNS),
    "a field is written from another file": (
        LIBRARY, (GAME, UNDER, UNDER + "        game.library.held.insert(card)\n")),
    "the library under another name": (
        LIBRARY, (GAME, UNDER, UNDER + "        let all = mut game.library\n        all.cards.clear()\n")),
    "a field is read from another file": (
        LIBRARY, (LINES, "missing.among(library.held())", "missing.among(library.held)")),
    "a function of another file that empties one": (
        LIBRARY, (HATCH, "priv fn Game.hatch_one(",
                  "fn emptied(mut of: Library) { of.cards.clear() }\npriv fn Game.hatch_one(")),
    "a card is counted out from another file": (
        LIBRARY, (GAME, UNDER, UNDER + "        game.library.leaves(card)\n")),
    "a card that hatches is not counted out": (
        LIBRARY, (OWN, "            library.leaves(card)\n            break\n", "            break\n")),
    "the lines are handed the library to change": (
        LIBRARY, (GAME, "assembly_costs(tables.lines[line], zones, game.library,",
                  "assembly_costs(tables.lines[line], zones, mut game.library,"),
        (LINES, "    line: AssemblyLine,\n    zones: Zones,\n    library: Library,\n",
         "    line: AssemblyLine,\n    zones: Zones,\n    mut pile: Library,\n"),
        (LINES, "library.held().contains(fetch.member)", "pile.held().contains(fetch.member)"),
        (LINES, "    lacking.clear()\n    // Python asks every slot",
         "    pile.cards.clear()\n    lacking.clear()\n    // Python asks every slot")),
    "the handler before it is not put back": (
        STOPPED, (STAGES, "        signal.signal(signal.SIGTERM, heard)\n", "        pass\n")),
    "the samples of a deck that is stopped are not told": (
        STOPPED, (STAGES, '        print(json.dumps({"deck": deck_id, "samples before it stopped": samples}), '
                          "flush=True)\n", "")),
    "SIGTERM is not heard": (STOPPED, UNHEARD),
    "a turn is read as its first digit": (
        TURNS, ("tests/test_goldfish_blood.py", 'question.split(" ")[1].split(":")[0]', 'question.split(" ")[1][0]')),
    HAND_MADE[0]: (
        STOPPED, ("tests/test_goldfish_pairs.py", '@pytest.mark.parametrize("name", ["TERM", "INT"])\n',
                  '@pytest.fixture(autouse=True)\ndef broken():\n    assert False\n\n\n'
                  '@pytest.mark.parametrize("name", ["TERM", "INT"])\n')),
    HAND_MADE[1]: (STOPPED, UNHEARD),
}
# The cases of its test that an edit has to fail, where the test has cases.
CASES = {
    "the handler before it is not put back": ("[TERM]", "[INT]"),
    "the samples of a deck that is stopped are not told": ("[TERM]", "[INT]"),
    "SIGTERM is not heard": ("[TERM]",),
    "a turn is read as its first digit": ("[sets-1-left to the end]",),
    HAND_MADE[0]: ("[TERM]", "[INT]"),
    HAND_MADE[1]: ("[INT]",),
}


def as_it_should(code: int, told: list[str], test: str, cases: tuple[str, ...]) -> bool:
    """Of a run's exit code and the lines that name what failed: under no edit, which has no cases, nothing, and under
    one each case that is meant, once and at an assertion, no other case and no error."""
    if not cases:
        return code == 0 and not told
    return code == 1 and len(told) == len(cases) and all(
        any(line.startswith(f"FAILED {test}{case} - ") for line in told) for case in cases) and all(
        any(each in line for each in ("AssertionError", " - assert", " - Failed: ")) for line in told)


if unknown := [title for title in sys.argv[1:] if title not in EDITS]:
    sys.exit(f"no such edit: {unknown}; those there are: {list(EDITS)}")
wrong = False
with tempfile.TemporaryDirectory() as work:
    for number, (title, parts) in enumerate(EDITS.items()):
        if title not in (sys.argv[1:] or EDITS.keys() - set(HAND_MADE)):
            continue
        tests, edits = ([part for part in parts if len(part) == size] for size in (2, 3))
        engine = Path(work) / str(number) / "experiments/blood-engine"
        for folder in ("adapter", "bench", "goldfish", "tests"):
            shutil.copytree(BASE / folder, engine / folder,
                            ignore=shutil.ignore_patterns("results", "build", "__pycache__"))
        for name in ("engine", "goldfish/build", "bench/results"):
            (engine / name).symlink_to(BASE / name)
        for name in ("scripts", "data"):
            (engine.parents[1] / name).symlink_to(BASE.parents[1] / name)
        for file, text, new in edits:
            source = (engine / file).read_text()
            if source.count(text) != 1:
                sys.exit(f"{file}: {source.count(text)} times: {text}")
            (engine / file).write_text(source.replace(text, new))
        print(f"{title}:", flush=True)
        for test, which in tests:
            done = subprocess.run(
                ["uv", "run", "--with", "pytest", "python", "-B", "-m", "pytest", "-q", "-rfE", "--tb=short",
                 "--no-header", "-p", "no:cacheprovider", test, "-k", which],
                cwd=engine, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                env={**os.environ, "COLUMNS": "300"})
            said = outcome.masked(done.stdout).splitlines()
            why = [line[:300].rstrip() for line in said if line.startswith(("E  ", "FAILED ", "ERROR "))]
            told = [line for line in why if line.startswith(("FAILED ", "ERROR "))]
            right = as_it_should(done.returncode, told, test, CASES.get(title, ("",)) if edits else ())
            wrong |= not right
            print(f"  exit code {done.returncode}; {said[-1]}; {'as it should' if right else 'NOT AS IT SHOULD'}",
                  *why, sep="\n      ", flush=True)
sys.exit(wrong)
