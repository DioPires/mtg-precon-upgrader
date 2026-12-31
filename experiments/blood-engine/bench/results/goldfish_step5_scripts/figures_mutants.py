"""figures_mutants.py [NAME ...]: whether the tests of the answer of figures see a fault. Each mutant is one change of
the adapter, of the benchmark or of the tests' stand-in for a binary, made in a copy of this folder in a directory of
its own; the tests named for it are run there and must fail, by an assertion or an error of their own and not for want
of a test. Nothing here is changed. From the repository root, with pytest:

    uv run --with pytest python experiments/blood-engine/bench/results/goldfish_step5_scripts/figures_mutants.py

First each group of tests is run on the copy as it is, and must pass. Exit code 1 when a mutant is not seen."""
import os, re, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
FOLDER = Path("experiments/blood-engine")
WIRE, FIGURES, SCHEMA, MERGE, RUN, BENCH, STAND_IN = (
    "adapter/goldfish_wire.py", "adapter/goldfish_figures.py", "adapter/goldfish_schema.py",
    "adapter/goldfish_merge.py", "adapter/goldfish_run.py", "bench/goldfish_compare.py", "tests/goldfish_stand_in.py")
PARITY, FURTHER = "bench/goldfish_parity.py", "wrong_figure or exports"
OWN, TIMED, BLOOD = "test_goldfish_figures.py", "test_goldfish_bench.py", "test_goldfish_figures_blood.py"
REQUEST, SENT, AUDIT, WRONG, KIND, HAND, PUBLISHED = (
    "for_no_answer", "is_what_it_was", "audit", "no_games_give", "past_a_bound", "by_hand", "published")
ACCEPT = "not random"

# By name: the file, the text there and what is put for it; the tests' file and -k.
MUTANTS = {
    # The request.
    "the answer always written": (WIRE, "if key not in SILENT or each != SILENT[key]}", "}", OWN, SENT),
    "any text for an answer": (WIRE, 'AnswerKind = Literal["records", "figures"]', "AnswerKind = str", OWN, REQUEST),
    "an answer that may be null": (WIRE, 'AnswerKind = Literal["records", "figures"]',
                                   'AnswerKind = Literal["records", "figures", None]', OWN, REQUEST),
    "figures with a trace": (WIRE, 'if request.answer == "figures" and request.trace != "off":', "if False:", OWN,
                             REQUEST),
    "an audit of records": (WIRE, 'if request.audit is not None and request.answer != "figures":', "if False:",
                            OWN, REQUEST),
    "an audit out of range": (WIRE, "request.audit >= len(request.chunks)", "request.audit > len(request.chunks)", OWN,
                              REQUEST),
    "the first chunk audited always": (WIRE, "return first_seed % chunks", "return 0", OWN, "by_default"),
    # The answer.
    "an audit left out": (WIRE, 'True: Keys(FIGURES_ANSWER.keys | {"audit": kind_of(Audit, on_wire=True)})',
                          "True: FIGURES_ANSWER", OWN, AUDIT),
    "an audit not asked for": (WIRE, 'FIGURES_ANSWER.keys.items() if key != "audit"', "FIGURES_ANSWER.keys.items()",
                               OWN, "another_shape"),
    "another chunk's records": (WIRE, "if number != request.audit:", "if False:", OWN, AUDIT),
    "an audit of other games": (WIRE, 'if len(games) != games_of(request.chunks[number]):', "if False:", OWN, AUDIT),
    "an audited game unread": (WIRE, "if fault := game_fault(", "if False and game_fault(", OWN, AUDIT),
    "chunks uncounted": (WIRE, 'if len(said["chunks"]) != len(request.chunks):', "if False:", OWN, "another_shape"),
    "a key twice": (WIRE, "json.loads(stdout, object_pairs_hook=run.object_of)", "json.loads(stdout)", OWN,
                    "twice"),
    "the audit not compared": (RUN, "if request.audit is not None:", "if False:", OWN, AUDIT),
    "the audited figures by their sums alone": (MERGE, "if repr(of_figures[key]) != repr(found)",
                                                "if key not in of_figures", OWN, AUDIT),
    "another chunk's name": (WIRE, 'ValueError(f"chunk {number}: {fault}")', 'ValueError(f"chunk 0: {fault}")', OWN,
                             "is_named"),
    # The types and bounds.
    "numbers of any type": (SCHEMA, "set(map(type, value)) == {int} and ", "", OWN, KIND),
    "numbers below the least": (SCHEMA, "self.kind.least <= min(value)", "True", OWN, KIND),
    "numbers past the most": (SCHEMA, "max(value) <= self.kind.most", "True", OWN, KIND),
    "a count of no game": (FIGURES, "Row(list, Whole(least=1))", "Row(list, Whole())", OWN, KIND),
    # A part of a rule; the rules whole are taken out by the tests themselves.
    **{f"{field} may fall": (FIGURES, f'"{field}", ' if field != "cumulative_damage" else ', "cumulative_damage"):',
                             "" if field != "cumulative_damage" else "):", OWN, WRONG)
       for field in ("ramp", "threats", "cumulative_damage")},
    "lands may fall": (FIGURES, 'in ("lands", "ramp", ', 'in ("ramp", ', OWN, WRONG),
    "pressure may fall": (FIGURES, '"threats", "pressure", "cum', '"threats", "cum', OWN, WRONG),
    "one game behind": (FIGURES, "> games\n", "> games + 1\n", OWN, WRONG),
    "boards of enough pressure": (FIGURES, "max(enough, two, nearly", "max(two, nearly", OWN, WRONG),
    "boards of two threats": (FIGURES, "max(enough, two, nearly", "max(enough, nearly", OWN, WRONG),
    "boards of the commander": (FIGURES, "max(enough, two, nearly + commander - figures.games)", "max(enough, two)",
                                OWN, WRONG),
    "boards of nearly enough": (FIGURES, "two + min(nearly, enough + commander)", "two + enough + commander", OWN,
                               WRONG),
    "boards the commander explains": (FIGURES, "two + min(nearly, enough + commander)", "two + nearly", OWN, WRONG),
    "a line's turns": (FIGURES, "*counts_by_turn(figures)):\n        if len", "*()):\n        if len", OWN, WRONG),
    "a line's games": (FIGURES, "for line, by_turn in enumerate(figures.assembled))", "for line, by_turn in ())", OWN,
                       WRONG),
    "a rule that refuses games": (FIGURES, "if behind(combat, damage):", "if behind(damage, combat):", OWN, PUBLISHED),
    "a statement that is not there": (FIGURES, '"game.damage = 0"', '"game.damage = 1"', OWN, "statement"),
    # The conversion.
    "whole numbers for the floats": (MERGE, "float if field in FLOATS else int) for", "int) for", OWN, HAND),
    "each value once": (MERGE, "map(repeat, map(kind, found.values), found.counts)",
                        "map(repeat, map(kind, found.values), [1] * len(found.counts))", OWN, HAND),
    "lists unsorted": (MERGE, "{turn: sorted(values) for", "{turn: values for", OWN, HAND),
    "turns cut short": (MERGE, "dict(zip(turns, found, strict=True))", "dict(zip(turns, found))", OWN, "make_no_chunk"),
    "the exporter's turns for an audit": (MERGE, "turns = len(figures.lands) ", "turns = None ", OWN, "other_turns"),
    "the ramp's list for the lands": (MERGE, "for each in getattr(figures, key)])",
                                      'for each in getattr(figures, key.replace("lands", "ramp"))])', OWN, PUBLISHED),
    "a line's turn late": (MERGE, "map(by_turn, figures.assembled)", "map(by_turn, figures.assembled[::-1])", OWN,
                           HAND),
    # The benchmark.
    "values in play order": (BENCH, "map(goldfish_merge.in_order, chunks)", "chunks", TIMED, "beside_the_others"),
    "the audit asked of each process": (
        BENCH, "audit=audited - first if audited in range(first, first + len(chunks)) else None", "audit=audited and 0",
        TIMED, "what_each_process"),
    "every answer of figures": (BENCH, 'answer="records" if answer == "records" else "figures"', 'answer="figures"',
                                TIMED, "what_each_process"),
    "other values let through": (BENCH, 'sys.exit(f"{side}: a sample gives other values than it must")', "pass", TIMED,
                                 "beside_the_records or ratio"),
    "a label that sends none": (BENCH, "args.label not in goldfish_run.WITH_FIGURES", "False", TIMED, "does_not_send"),
    # The further games.
    "the further games' figures not asked for": (PARITY, "with_figures = binary is not None and",
                                                 "with_figures = False and", TIMED, FURTHER),
    "the export's figures not asked for": (PARITY, "export_chunks(exporter.GOLDFISH_GAMES) if with_figures else []",
                                           "export_chunks(exporter.GOLDFISH_GAMES)[:0]", TIMED, FURTHER),
    "a wrong figure let through": (PARITY, "if each.figures is not None:", "if False:", TIMED, FURTHER),
    "the export's chunks unchecked": (PARITY, "for _ in checked(pool.imap(of_chunk, exports)):",
                                      "for _ in pool.imap(of_chunk, exports):", TIMED, FURTHER),
    # The acceptance tests, on a stand-in with a fault.
    "stand-in: lands for ramp": (STAND_IN, '"lands", "ramp"', '"ramp", "lands"', BLOOD, "exports_games"),
    "stand-in: a line a turn late": (STAND_IN, "for turn in range(1, turns + 1)]", "for turn in range(turns)]", BLOOD,
                                     "exports_games"),
    "stand-in: counts of one": (STAND_IN, "[column.count(value) for value in values]", "[1 for value in values]", BLOOD,
                                "own_shuffles"),
    "stand-in: null taken": (STAND_IN, 'if answer not in ("records", "figures"):',
                             'if answer not in ("records", "figures", None):', BLOOD, "refusal"),
    "stand-in: a trace taken": (STAND_IN, 'request.get("trace") != "off"', "False", BLOOD, "refusal"),
    "stand-in: any audit taken": (STAND_IN, "not 0 <= audit < len(request[\"chunks\"])", "False", BLOOD, "refusal"),
    "stand-in: an audit of records taken": (STAND_IN, 'if answer != "figures":', "if False:", BLOOD, "refusal"),
    "stand-in: the next chunk audited": (STAND_IN, '"games": chunks[audit]', '"games": chunks[audit - 1]', BLOOD,
                                         "own_shuffles"),
    "stand-in: a partial answer": (STAND_IN, "sys.stdout.write(done.stdout)", "sys.stdout.write(done.stdout or '{')",
                                   BLOOD, "is_named"),
    "stand-in: the last fault named": (STAND_IN, "sys.stderr.write(done.stderr)",
                                       "sys.stderr.write(done.stderr.replace('game 1', 'game 0'))", BLOOD, "is_named"),
}
# The acceptance tests run where a label sends figures: in the copy the stand-in is one.
LISTED = '''
# Added to a copy by figures_mutants.py.
import tempfile as _tempfile
sys = __import__("sys"); sys.path.insert(0, str(run.EXPERIMENT / "tests"))
import goldfish_stand_in as _stand_in
_folder = Path(_tempfile.mkdtemp(dir=run.EXPERIMENT))
_binary = _stand_in.script(_folder, STAGES[BROODFIRE].binary)
STAGES["stand-in"] = run.Stage("none", _folder, (), _binary, run.sha1(_binary.read_bytes()))
PLAYS["stand-in"] = PLAYS[BROODFIRE]
WITH_FIGURES += ("stand-in",)
'''


def copied(folder: Path) -> Path:
    """This checkout in ``folder``: its own files of the experiment's Python, and links to the rest."""
    for name in ("scripts", "data"):
        (folder / name).symlink_to(ROOT / name)
    (folder / "tests").symlink_to(ROOT / "tests")
    made = folder / FOLDER
    made.mkdir(parents=True)
    for name in ("adapter", "bench", "tests"):
        shutil.copytree(ROOT / FOLDER / name, made / name, ignore=shutil.ignore_patterns("results", "__pycache__"))
    (made / "goldfish").symlink_to(ROOT / FOLDER / "goldfish")
    return made


def ran(file: str, key: str, change: tuple[str, str, str] | None = None) -> tuple[int, str]:
    with tempfile.TemporaryDirectory() as folder:
        made = copied(Path(folder))
        if change:
            name, old, new = change
            source = (made / name).read_text()
            if source.count(old) != 1:
                sys.exit(f"{name}: {source.count(old)} times {old!r}")
            (made / name).write_text(source.replace(old, new))
        if file == BLOOD:
            with (made / RUN).open("a") as listed:
                listed.write(LISTED)
        done = subprocess.run(
            [sys.executable, "-B", "-m", "pytest", "-q", "-p", "no:cacheprovider", "--tb=line",
             str(made / "tests" / file), "-k", f"({key}) and ({ACCEPT})"], capture_output=True, text=True, cwd=folder,
            env=os.environ | {"BLOOD_PARITY_GAMES": "320", "BLOOD_RANDOM_DECKS": "1"})
        last = [line for line in done.stdout.splitlines() if re.search("passed|failed|deselected|error", line)][-1:]
        return done.returncode, (last or [done.stdout[-300:] + done.stderr[-300:]])[0]


def main() -> None:
    wanted = {name: MUTANTS[name] for name in sys.argv[1:] or MUTANTS}
    with ThreadPoolExecutor(6) as pool:
        groups = sorted({(file, key) for *_, file, key in wanted.values()})
        for group, (code, said) in zip(groups, pool.map(lambda group: ran(*group), groups)):
            print(f"as it is: {' -k '.join(group)}: {said}", flush=True)
            if code:
                sys.exit("the tests do not pass as they are")
        missed = []
        found = pool.map(lambda each: ran(each[3], each[4], each[:3]), wanted.values())
        for (name, (file, *_)), (code, said) in zip(wanted.items(), found):
            print(f"{'seen' if code == 1 else 'NOT SEEN'}: {name} ({file}): {said}", flush=True)
            missed += [name] if code != 1 else []
    print(f"{len(wanted) - len(missed)} of {len(wanted)} seen")
    sys.exit(bool(missed))


if __name__ == "__main__":
    main()
