"""violations.py [TITLE ...]: each assertion of the acceptance tests of figures (test_goldfish_figures_blood.py), of
the test of each trace and deal (test_goldfish_same_answers.py) and of the further games' figures
(test_goldfish_bench.py) seen to fail by itself. Each entry of EDITS is one violation, made in a copy of adapter/,
bench/ and tests/: mostly of the stand-in for a binary (tests/goldfish_stand_in.py), which is a label in the copy,
after the listed ones. The tests named for it are run there on the stand-in, and an assertion on the line that the
entry names must fail; what else fails is counted and must be an assertion too. First the same tests run on the copy
as it is, and must pass. In new temporary folders, which this run makes and takes away. With pytest, from the
repository root. Exit code 1 when an entry's assertion does not fail."""
import os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

BASE = Path("experiments/blood-engine").resolve()
sys.path.insert(0, str(BASE / "bench/results/goldfish_step2_scripts"))
import outcome

STAND_IN, MERGE, PARITY = "tests/goldfish_stand_in.py", "adapter/goldfish_merge.py", "bench/goldfish_parity.py"
FIGURES, SAME, BENCH = (f"tests/test_goldfish_{each}.py" for each in ("figures_blood", "same_answers", "bench"))
LISTED = '''
# Added to a copy by violations.py.
import tempfile
sys = __import__("sys"); sys.path.insert(0, str(run.EXPERIMENT / "tests"))
import goldfish_stand_in
_folder = Path(tempfile.mkdtemp(dir=run.EXPERIMENT))
_binary = goldfish_stand_in.script(_folder, STAGES[BROODFIRE].binary)
STAGES["stand-in"] = run.Stage("none", _folder, (), _binary, run.sha1(_binary.read_bytes()))
PLAYS["stand-in"] = PLAYS[BROODFIRE]
WITH_FIGURES += ("stand-in",)
'''
SAYS = '    json.dump(said, sys.stdout, separators=(",", ":"))'
TIMES = "    sys.stderr.write(done.stderr)\n"
RECORDS = "        sys.stdout.write(done.stdout)\n"
MORE_MANA = 'said["chunks"][0]["available_mana"][-1]["values"][-1] += 1'     # which no rule of the adapter sees
CANON = "assert canon(goldfish_merge.chunk_of_figures(figures)) == canon("
DEFAULT = '    answer = request.pop("answer", "records")\n'
REFUSED = 'assert (done.returncode, done.stdout) == (run.REFUSED, ""), done.stderr'
ONE_LINE = "assert len(done.stderr.splitlines()) == 1 and word in done.stderr"


def figures(change: str) -> tuple[str, str, str]:
    """Of an answer of figures, before it is written."""
    return STAND_IN, SAYS, f"    {change}\n{SAYS}"


def refusals(old: str, new: str) -> tuple[str, str, str]:
    return STAND_IN, old, new


# By title: the file, the text there and what is put for it; the tests' file and -k; the line of the assertion.
EDITS = {
    # The answer before the adapter reads it.
    "a key more in a chunk": (*figures('said["chunks"][0]["more"] = 1'), FIGURES, "before_the_adapter",
                              "assert found.keys() == expected.keys()"),
    "a mana more, before the adapter": (*figures(MORE_MANA), FIGURES, "before_the_adapter",
                                        "assert {key: found[key] for key in found if found[key] != expected[key]}"),
    "the audit under another number": (*figures('if audit: said["audit"]["chunk"] = 0'), FIGURES, "before_the_adapter",
                                       'assert said == {"version": 1, "chunks": list(map(figures_of, chunks))'),
    # The same games.
    "a mana more in the export's games": (*figures(MORE_MANA), FIGURES, "exports_games", CANON),
    "the first chunk in every place, in the merge": (
        MERGE, "return list(map(chunk_of_either, chunks))", "return [chunk_of_either(chunks[0])] * len(chunks)",
        FIGURES, "exports_games", "assert json.dumps(goldfish_merge.sections(plays.deck, found.chunks))"),
    "a mana more off own shuffles": (*figures(MORE_MANA), FIGURES, "own_shuffles", CANON),
    "the audited games the other way round": (
        *figures('if audit is not None: said["audit"]["games"].reverse()'), FIGURES, "own_shuffles",
        "assert (found.audit.chunk, found.audit.games) == (audit, records[audit])"),
    "a mana more where no audit is asked for": (*figures(f"if audit is None: {MORE_MANA}"), FIGURES, "own_shuffles",
                                                "assert plays.figures(seeded) == replace(found, audit=None)"),
    "a mana more from after the mulligan": (*figures(
        f'if len(chunks) > 1 and asked["chunks"][1]["kind"] == "dealt": {MORE_MANA.replace("[0]", "[1]", 1)}'),
        FIGURES, "each_kind_of_deal", CANON),
    "two audited games of a deal that change places, both of one shuffle": (
        *figures('if audit == 0: of = said["audit"]["games"]; a, *_, b = [number for number, game in enumerate(of) '
                 'if game["shuffles"] == 1]; of[a], of[b] = of[b], of[a]'), FIGURES, "each_kind_of_deal",
        "assert (found.audit and found.audit.games) == expected"),
    **{f"a mana more, {change}": (*figures(MORE_MANA), FIGURES, f"other_turns and {change}", CANON)
       for change in ("turns-1", "assembly_lines", "combo_lines")},
    "a mana more in a random deck": (*figures(MORE_MANA), FIGURES, "at_random", CANON),
    # The refusals.
    "any answer is taken": (*refusals('if answer not in ("records", "figures"):', "if False:"), FIGURES, "a_refusal",
                            REFUSED),
    "figures with a trace are taken": (*refusals('request.get("trace") != "off"', "False"), FIGURES, "a_refusal",
                                       REFUSED),
    "any audit is taken": (*refusals('type(audit) is not int or not 0 <= audit < len(request["chunks"])', "False"),
                           FIGURES, "a_refusal", REFUSED),
    "an audit of records is taken": (*refusals('if answer != "figures":', "if False:"), FIGURES, "a_refusal", REFUSED),
    "a refusal that does not say of what": (*refusals("print(message, file", 'print("no", file'), FIGURES, "a_refusal",
                                            ONE_LINE),
    "a refusal of two lines": (*refusals("print(message, file", 'print(message + "\\nno", file'), FIGURES, "a_refusal",
                               ONE_LINE),
    "a key that is there twice is taken": (*refusals("if key in dict(pairs[:number]):", "if False:"), FIGURES, "twice",
                                           "assert (done.returncode, done.stdout, len(done.stderr.splitlines()))"),
    "a key twice, and not which": (*refusals("message = str(wrong)", 'message = "a key that is there twice"'), FIGURES,
                                   "twice", "assert key in done.stderr"),
    "a text that has the key once, in the test": (
        FIGURES, "text = json.dumps(raw(**FIGURES, audit=0))", "text = json.dumps(raw(**FIGURES))", FIGURES, "twice",
        "assert len(twice) == len(text) + len("),
    "a name that is an object is taken": (*refusals('if key in ("trace", "role") and isinstance(value, dict):',
                                                    "if False:"), FIGURES, "spelt", REFUSED),
    "a name that is an object, and not which": (*refusals('f"{key}: a name that is', '"a name that is'), FIGURES,
                                                "spelt", "assert len(done.stderr.splitlines()) == 1 and field in"),
    "another version is not refused by the exit code": (
        *refusals("file=sys.stderr)\n        return 2", "file=sys.stderr)\n        return 0"), FIGURES,
        "another_version", 'assert (done.returncode, done.stdout) == (run.REFUSED, "")'),
    "the answer is refused before the version": (*refusals('["version"]) != 1:', '["version"]) == 3:'), FIGURES,
                                                 "another_version", 'assert done.stderr == "a request of version 2'),
    "a text that is not JSON stops the reader": (*refusals("except ValueError as wrong:", "except KeyError as wrong:"),
                                                 FIGURES, "no_request", REFUSED),
    "a request with no version stops the reader": (
        *refusals('if not isinstance(asked, dict) or "version" not in asked:', "if False:"), FIGURES, "no_request",
        REFUSED),
    "a key that is not there, and not which": (*refusals('f"{key}: not there"', '"no"'), FIGURES, "no_request",
                                               "assert len(done.stderr.splitlines()) == 1 and named in"),
    "exit code 1 beside the small answer": (*refusals("    return 0\n", "    return int(bool(chunks))\n"), FIGURES,
                                            "small_answer", "assert done.returncode == 0 and re.fullmatch("),
    "another line beside the small answer": (
        *figures('if chunks: print("done", file=sys.stderr)'), FIGURES, "small_answer",
        "assert done.returncode == 0 and re.fullmatch("),
    "exit code 1 beside the answer of no chunk": (*refusals("    return 0\n", "    return int(not chunks)\n"), FIGURES,
                                                  "small_answer", "assert none.returncode == 0"),
    "a timer line beside the answer of no chunk": (
        *figures('if not chunks: print("chunk 0 loop_ns 1", file=sys.stderr)'), FIGURES, "small_answer",
        'assert none.stderr == ""'),
    "a space after a comma": (*refusals('separators=(",", ":")', 'separators=(", ", ":")'), FIGURES, "small_answer",
                              "assert done.stdout == ("),
    "null for no chunk": (*figures('said["chunks"] = said["chunks"] or None'), FIGURES, "small_answer",
                          "assert none.stdout =="),
    "records asked for by name are refused": (*refusals(
        DEFAULT, '    answer = {None: "records", "figures": "figures"}.get(request.pop("answer", None))\n'), FIGURES,
        "right_beside", "assert (plain.returncode, said.returncode, said.stdout) == (0, 0, plain.stdout)"),
    "the last chunk's audit is refused": (*refusals('audit < len(request["chunks"]):',
                                                    'audit < len(request["chunks"]) - 1:'), FIGURES, "right_beside",
                                          "assert done.returncode == 0, done.stderr"),
    "the audit left out": (*figures('said.pop("audit", None)'), FIGURES, "right_beside",
                           'assert json.loads(done.stdout).keys() == {"version", "chunks"'),
    # A chunk with a fault.
    "a part of an answer": (STAND_IN, RECORDS, '        sys.stdout.write(done.stdout or "{")\n', FIGURES, "is_named",
                            "assert (figures.returncode, figures.stdout) == (records.returncode, records.stdout)"),
    "a timer line for the chunk with the fault": (
        STAND_IN, TIMES, '    sys.stderr.write(done.stderr.replace("deal:", "chunk 1 loop_ns 1\\ndeal:"))\n', FIGURES,
        "is_named", "assert len(figures.stderr.splitlines()) == 2"),
    "a timer line of another form": (STAND_IN, TIMES, '    sys.stderr.write(done.stderr.replace("loop_ns", "ns"))\n',
                                     FIGURES, "is_named", 'assert re.fullmatch("chunk 0 loop_ns [0-9]+", timer)'),
    "another message where figures are asked for": (
        STAND_IN, TIMES, '    sys.stderr.write(done.stderr.replace("game 1", "game 0" if figures else "game 1"))\n',
        FIGURES, "is_named", "assert message == records.stderr.splitlines()[-1]"),
    "another game named": (STAND_IN, TIMES, '    sys.stderr.write(done.stderr.replace("game 1", "game 0"))\n', FIGURES,
                           "is_named", 'assert message.startswith("deal: game 1 ")'),
    # The same answers of records.
    **{f"another answer to {what}": (STAND_IN, RECORDS,
                                     f'        sys.stdout.write(done.stdout + (" " if {when} else ""))\n', SAME,
                                     "named and stand-in", 'assert same, f"{kind}, trace {trace}: {now}')
       for what, when in {"the trace digest": 'asked["trace"] == "digest"',
                          "the trace full": 'asked["trace"] == "full"',
                          "libraries": 'asked["chunks"][0]["kind"] == "orders"',
                          "hands dealt": 'asked["chunks"][0]["kind"] == "dealt"'}.items()},
    "another answer where records are named": (
        STAND_IN, RECORDS, '        sys.stdout.write(done.stdout + (" " if \'"answer"\' in text else ""))\n', SAME,
        "named and stand-in", 'assert same, f"{kind}, trace {trace}, records asked for by name'),
    "another answer where a null is given": (
        SAME, "found[1] ==", 'found[1] + b" " ==', SAME, "a_null", 'assert same, f"null for'),
    # The further games' figures.
    "the figures from after the mulligan not asked for": (
        PARITY, "for deals in (orders, Dealt(games=starts))", "for deals in (orders,)", BENCH, "wrong_figure",
        "assert done.returncode == 1"),
    "the kind of deal not said": (PARITY, '(f"{key}, of {deals.kind},"', '(f"{key}"', BENCH, "wrong_figure",
                                  "assert f\"seed {seed}: the figures' available_mana, of {kind}, is not"),
    "a hand the other way round": (
        PARITY, "hand=[number_of[card] for card in hand]", "hand=[number_of[card] for card in hand[::-1]]", BENCH,
        "wrong_figure and dealt", "assert done.returncode == 1"),
}


def ran(edit: tuple | None, file: str, key: str) -> tuple[list[tuple[str, str]], subprocess.CompletedProcess]:
    """The tests on a copy, which is gone after it."""
    with tempfile.TemporaryDirectory() as work:
        engine = Path(work).resolve() / "experiments/blood-engine"
        for folder in ("adapter", "bench", "tests"):
            shutil.copytree(BASE / folder, engine / folder, ignore=shutil.ignore_patterns("results", "__pycache__"))
        for name in ("engine", "goldfish", "bench/results"):
            (engine / name).symlink_to(BASE / name)
        for name in ("scripts", "data", "tests"):
            (engine.parents[1] / name).symlink_to(BASE.parents[1] / name)
        if edit:
            name, old, new = edit
            source = (engine / name).read_text()
            if source.count(old) != 1:
                sys.exit(f"{name}: {source.count(old)} times: {old}")
            (engine / name).write_text(source.replace(old, new))
        if file != BENCH:
            with (engine / "adapter/goldfish_run.py").open("a") as listed:
                listed.write(LISTED)
            key = f"stand-in and ({key})"
        done = subprocess.run(
            ["uv", "run", "--with", "pytest", "python", "-B", "-m", "pytest", "-q", "--tb=line", "--no-header",
             "-p", "no:cacheprovider", file, "-k", key], cwd=engine, capture_output=True, text=True,
            env={**os.environ, "BLOOD_PARITY_GAMES": "320", "BLOOD_RANDOM_DECKS": "1", "COLUMNS": "200"})
        lines = {number: line.strip() for number, line in enumerate((engine / file).read_text().splitlines(), 1)}
        failed = [(lines[int(number)], said) for number, said in re.findall(
            rf"^{re.escape(str(engine / file))}:([0-9]+): (.*)$", done.stdout, re.M)]
        return failed, done


def main() -> int:
    wanted = {title: EDITS[title] for title in sys.argv[1:] or EDITS}
    for file, key in dict.fromkeys(edit[3:5] for edit in wanted.values()):
        _, done = ran(None, file, key)
        print(f"as it is: {Path(file).name} -k '{key}': {(done.stdout or done.stderr).splitlines()[-1]}", flush=True)
        if done.returncode:
            return 1
    missed = 0
    for title, (*edit, file, key, assertion) in wanted.items():
        failed, done = ran(edit, file, key)
        count = int((re.search("([0-9]+) failed", done.stdout) or [0, 0])[1])
        here = [said for line, said in failed if line.startswith(assertion)]
        others = sorted({line for line, _ in failed if not line.startswith(assertion)})
        asserted = len(failed) == count and all(said.startswith(("AssertionError", "assert ")) for _, said in failed)
        seen = bool(here) and asserted
        missed += not seen
        print(f"{'fails there' if seen else 'NOT SEEN'}: {title}: {assertion}\n    "
              f"{len(here)} of {count} failures there; {done.stdout.splitlines()[-1]}", flush=True)
        for line in others:
            print(f"    also at: {line[:150]}")
        if not asserted:
            print(outcome.masked(done.stdout)[-1500:])
    print(f"{len(wanted) - missed} of {len(wanted)} fail at their assertion")
    return bool(missed)


if __name__ == "__main__":
    sys.exit(main())
