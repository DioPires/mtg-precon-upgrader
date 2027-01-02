"""The script that runs the old branch's tests (bench/old_suite.py), on a repository made up here: two stage tables, a
compiler that is a shell script, and a suite of one test. What it does with the branch itself is a run of its own
(bench/results/old_suite_run3.txt).

    uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_old_suite.py
"""

import hashlib
import re
import subprocess
import sys
from pathlib import Path
from typing import NamedTuple

import pytest

import run
from goldfish_stand_in import program

SCRIPT = run.EXPERIMENT / "bench" / "old_suite.py"
# A "binary" is the source that it is built from, and the flags. It builds with a cache that holds nothing, in the
# temporary folder of the run, and there alone.
COMPILER = """#!/bin/sh
[ "$1" = --version ] && echo "blood VERSION (#26b18274, store vintage #33f2e756)" && exit
for last; do :; done
[ "$BLOOD_TOOLCHAIN_AUTO" = 0 ] && [ -z "$(ls "$BLOOD_CACHE_DIR")" ] || exit 9
case "$BLOOD_CACHE_DIR" in "$TMPDIR"/*) ;; *) exit 9;; esac
echo object > "$BLOOD_CACHE_DIR/object"
FAULT
{ cat source.blood; echo "$*" | sed 's/ -o .*//'; } > "$last"
"""
RUN = """from pathlib import Path
from typing import NamedTuple
EXPERIMENT = Path(__file__).resolve().parents[1]
class Stage(NamedTuple):
    commit: str
    folder: Path
    flags: tuple
    binary: Path
    sha1: str
STAGES = {STAGES}
"""
STAGE = '{{"{label}": Stage("{commit}", EXPERIMENT / "{folder}", {flags}, EXPERIMENT / "build" / "{label}", "{sha1}")}}'


class Made(NamedTuple):
    done: subprocess.CompletedProcess
    log: str
    temporary: Path

    def left(self) -> list[Path]:
        return [each for each in self.temporary.iterdir() if each.name.startswith("old-suite-")]


def sha1(text: str) -> str:
    return hashlib.sha1(text.encode()).hexdigest()


def ran(tmp_path: Path, test: str = "", version: str = "0.0.26", commit: str | None = None,
        recorded: str | None = None, fault: str = "", head: str | None = None, hook: str | None = None,
        source: str = "repository") -> Made:
    """The script on a repository whose first table has one binary of its first commit, and whose second has one of its
    second commit, built with a flag. ``commit`` and ``recorded`` stand in the second table for what is right; ``fault``
    is a line of the compiler; ``head`` stands for the commit that is asked for; ``hook`` is what the clone's git runs
    once it has checked one out; ``source`` is the folder that is cloned."""
    repository, blood, temporary = tmp_path / "repository", tmp_path / "blood", tmp_path / "temporary"
    temporary.mkdir()
    blood.write_text(COMPILER.replace("VERSION", version).replace("FAULT", fault))
    blood.chmod(0o755)
    here = repository / "experiments" / "blood-engine"

    def committed(**files: str) -> str:
        for name, text in files.items():
            path = here / name.replace("__", "/")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.with_suffix(path.suffix or ".py").write_text(text)
        for command in (["add", "-A"], ["-c", "user.name=a", "-c", "user.email=a@b", "commit", "-qm", "x"]):
            subprocess.run(["git", "-C", repository, *command], check=True)
        return subprocess.run(["git", "-C", repository, "rev-parse", "HEAD"], capture_output=True, text=True,
                              check=True).stdout.strip()
    repository.mkdir()
    subprocess.run(["git", "init", "-q", repository], check=True)
    (repository / ".gitignore").write_text("__pycache__/\n.pytest_cache/\n/experiments/blood-engine/build/\n")
    (here / "engine").mkdir(parents=True)
    (here / "engine" / "source.blood").write_text("first\n")
    first = committed()
    (here / "engine" / "source.blood").write_text("second\n")
    second = committed()
    (here / "engine" / "source.blood").write_text("today's\n")
    one = STAGE.format(label="one", commit=first[:8], folder="engine", flags="()", sha1=sha1("first\nbuild\n"))
    two = STAGE.format(label="two", commit=commit or second[:8], folder="engine", flags='("--lto", "thin")',
                       sha1=recorded or sha1("second\nbuild --lto thin\n"))
    made = committed(
        adapter__run=RUN.replace("{STAGES}", one),
        adapter__goldfish_run=f"from run import EXPERIMENT, Stage\nSTAGES = {two}\n",
        tests__test_it=("import os\nfrom pathlib import Path\nHERE = Path(__file__).resolve().parents[1]\n"
                        "def test_it():\n    assert os.environ['BLOOD_PARITY_GAMES'] == '7'\n"
                        "    assert (HERE / 'build' / 'two').read_text() == 'second\\nbuild --lto thin\\n'\n" + test))
    committed(tests__test_it="def test_of_a_later_commit():\n    assert False\n")
    out, settings = tmp_path / "log.txt", {"TMPDIR": str(temporary)}
    if hook is not None:
        hooks = tmp_path / "hooks"
        hooks.mkdir()
        program(hooks / "post-checkout", f"#!/bin/sh\n{hook}\n")
        settings |= {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "core.hooksPath",
                     "GIT_CONFIG_VALUE_0": str(hooks)}
    done = subprocess.run([sys.executable, str(SCRIPT), "--log", str(out), "--games", "7", "--repository",
                           str(tmp_path / source), "--commit", head or made, "--blood", str(blood)], capture_output=True,
                          text=True, env=run.os.environ | settings)
    return Made(done, out.read_text() if out.exists() else "", temporary)


def test_each_binary_is_built_from_its_commit_and_the_suite_run_on_them(tmp_path):
    made = ran(tmp_path)
    assert made.done.returncode == 0, made.done.stderr
    assert [line.rpartition("; ")[2] for line in made.log.splitlines() if line.startswith("built ")] == [
        "files in its cache: 0 before, 1 after"] * 2
    assert re.search("\n2 binaries in [0-9]+ s, each from an empty cache and with the sha1 that its table records\n",
                     made.log)
    assert "\n1 passed in " in made.log and "exit code 0 after " in made.log
    assert made.left() == [] and "is removed\n" in made.log
    assert str(tmp_path) not in made.log and "TREE/experiments/blood-engine/engine" in made.log
    assert made.log == made.done.stdout


def test_a_failing_suite_is_told_by_the_exit_code_and_the_clone_is_removed(tmp_path):
    made = ran(tmp_path, "    assert False\n")
    assert made.done.returncode == 1 and "1 failed in " in made.log
    assert made.left() == []


def test_a_clone_with_a_new_file_is_left(tmp_path):
    made = ran(tmp_path, "    (HERE / 'new').write_text('')\n")
    assert made.done.returncode == 3
    assert "not removed, for it is not as it was checked out: TREE\n?? experiments/blood-engine/new\n" in made.log
    assert [(each / "tree/experiments/blood-engine/new").exists() for each in made.left()] == [True]


# What a test of the suite does to the clone it is run in.
GIT = ("    import subprocess\n"
       "    subprocess.run(['git', '-C', HERE, 'config', 'status.showUntrackedFiles', 'no'], check=True)\n")
NO_INDEX = "    (HERE.parents[1] / '.git' / 'index').write_bytes(b'not an index')\n"


def test_a_clone_with_a_new_file_is_left_where_git_is_set_to_show_none(tmp_path):
    made = ran(tmp_path, GIT + "    (HERE / 'folder').mkdir()\n    (HERE / 'folder' / 'new').write_text('')\n")
    assert made.done.returncode == 3 and "\n1 passed in " in made.log
    assert "is not as it was checked out: TREE\n?? experiments/blood-engine/folder/new\n" in made.log
    assert [(each / "tree/experiments/blood-engine/folder/new").exists() for each in made.left()] == [True]


@pytest.mark.parametrize("more, code", [("", 3), ("    assert False\n", 1)])
def test_a_clone_that_git_cannot_look_at_is_left_and_the_first_fault_stands(tmp_path, more, code):
    made = ran(tmp_path, NO_INDEX + more)
    assert made.done.returncode == code and f"the suite ended with exit code {int(bool(more))} after " in made.log
    assert ("\nnot removed, for it could not be looked at or taken away: TREE\n"
            "the clone: git status ended with exit code 128\n") in made.log
    assert ".git/index: " in made.log and str(tmp_path) not in made.log
    assert [(each / "tree/experiments/blood-engine/tests/test_it.py").exists() for each in made.left()] == [True]
    assert made.done.stderr == f"the folder: {made.left()[0]}\n"


def test_a_failing_compiler_is_told_beside_a_clone_that_cannot_be_looked_at(tmp_path):
    made = ran(tmp_path, fault=FAILS.replace("MORE", 'echo not > "$(dirname "$last")/../../../.git/index";'))
    assert made.done.returncode == 1 and len(made.left()) == 1
    first = "\ntwo: not built, the compiler ended with exit code 4\n"
    then = "\nthe clone: git status ended with exit code "
    assert 0 < made.log.index(first) < made.log.index(then)


def test_a_clone_that_cannot_be_taken_away_is_told(tmp_path):
    made = ran(tmp_path, "    (HERE / 'build').chmod(0o500)\n")
    [folder] = made.left()
    (folder / "tree/experiments/blood-engine/build").chmod(0o700)       # pytest clears the folder
    assert made.done.returncode == 3 and "\n1 passed in " in made.log
    assert "could not be looked at or taken away: TREE\n[Errno 13] Permission denied: " in made.log
    assert made.done.stderr == f"the folder: {folder}\n"


NOT_CHECKED_OUT = "\nnot removed, for its commit was not checked out: TREE\n"


def test_a_clone_whose_commit_is_not_there_is_left_and_named(tmp_path):
    made = ran(tmp_path, head="0" * 40)
    assert len(made.left()) == 1
    [folder] = made.left()
    assert made.done.returncode == 3 and (folder / "tree" / ".git").is_dir()
    assert f"\nthe clone: git checkout of {'0' * 40} ended with exit code 128\nfatal: " in made.log
    assert made.log.endswith(NOT_CHECKED_OUT) and made.done.stderr == f"the folder: {folder}\n"


def test_a_repository_that_is_not_there_is_told_and_nothing_is_left(tmp_path):
    made = ran(tmp_path, source="another")
    assert made.done.returncode == 1 and made.left() == [] and made.done.stderr == ""
    assert "\nthe clone: git clone ended with exit code 128\nfatal: " in made.log
    assert made.log.endswith("\nthere is no clone, and the temporary folder is removed\n")


# A hook that fails: git has the commit's files in place by then, and fails too.
@pytest.mark.parametrize("more, files", [
    ("echo kept > experiments/blood-engine/new; ", {"new": "kept\n"}),
    # What git ignores, and so calls the clone as it was checked out.
    ("mkdir experiments/blood-engine/build; echo kept > experiments/blood-engine/build/new; ", {"build/new": "kept\n"}),
    ("", {})], ids=["that leaves a file", "that leaves a file that git ignores", "that leaves none"])
def test_a_clone_whose_checkout_failed_is_left_with_all_that_is_in_it(tmp_path, more, files):
    made = ran(tmp_path, hook=f"{more}echo refused >&2; exit 1")
    assert len(made.left()) == 1
    [folder] = made.left()
    here = folder / "tree" / "experiments" / "blood-engine"
    assert made.done.returncode == 3 and (here / "tests" / "test_it.py").exists()
    assert {name: (here / name).read_text() for name in files} == files
    assert " ended with exit code 1\nrefused\n" in made.log and "built " not in made.log
    assert made.log.endswith(NOT_CHECKED_OUT) and made.done.stderr == f"the folder: {folder}\n"


def test_a_build_that_compiles_nothing_stops_the_run(tmp_path):
    made = ran(tmp_path, fault='[ "$last" != "${last%two}" ] && rm "$BLOOD_CACHE_DIR/object"')
    assert made.done.returncode == 1 and "; files in its cache: 0 before, 0 after\n" in made.log
    assert "\ntwo: not compiled from nothing into a cache of its own\n" in made.log
    assert "the suite, begun" not in made.log and made.left() == []


@pytest.mark.parametrize("wrong, told", [
    (dict(recorded="0" * 40), f"two: the sha1 recorded is {'0' * 40}\n"),
    (dict(commit="PENDING"), "listed without a commit, so not to be built again: two\n")])
def test_a_binary_that_cannot_be_the_one_listed_stops_the_run(tmp_path, wrong, told):
    made = ran(tmp_path, **wrong)
    assert made.done.returncode == 1 and told in made.log
    assert "the suite, begun" not in made.log and made.left() == []


# The second binary's alone: the compiler tells it by its flag.
FAILS = """case "$*" in *thin*) echo "$last: no such type" >&2; echo "in $BLOOD_CACHE_DIR"; MORE exit 4;; esac"""


def test_a_compiler_that_fails_is_told_with_the_label_and_the_clone_is_removed(tmp_path):
    made = ran(tmp_path, fault=FAILS.replace("MORE", ""))
    assert made.done.returncode == 1
    assert ("\ntwo: not built, the compiler ended with exit code 4\n"
            "TREE/experiments/blood-engine/build/two: no such type\nin WORK/cache/two\n") in made.log
    assert str(tmp_path) not in made.log and str(tmp_path) not in made.done.stderr
    assert "the suite, begun" not in made.log and made.left() == []


def test_a_clone_that_a_failing_compiler_wrote_in_is_left_and_named(tmp_path):
    made = ran(tmp_path, fault=FAILS.replace("MORE", 'echo > "$(dirname "$last")/../new";'))
    assert made.done.returncode == 3 and "\ntwo: not built, the compiler ended with exit code 4\n" in made.log
    assert "not removed, for it is not as it was checked out: TREE\n?? experiments/blood-engine/new\n" in made.log
    [folder] = made.left()
    assert (folder / "tree/experiments/blood-engine/new").exists() and made.done.stderr == f"the folder: {folder}\n"


def test_a_commit_that_is_not_there_is_told(tmp_path):
    made = ran(tmp_path, commit="0" * 8)
    assert made.done.returncode == 1 and made.left() == []
    assert "\ntwo: git archive ended with exit code 128\nfatal: not a valid object name: 00000000\n" in made.log


def test_tables_that_cannot_be_read_are_told(tmp_path):
    made = ran(tmp_path, recorded='" + {}[__import__("sys").prefix] + "')
    assert made.done.returncode == 1 and made.left() == []
    assert "\nthe clone's tables of binaries: Python ended with exit code 1\nTraceback " in made.log
    assert "\nKeyError: 'PYTHON'\n" in made.log
    assert str(tmp_path) not in made.log and sys.prefix not in made.log


def test_a_log_that_is_there_is_kept(tmp_path):
    (tmp_path / "log.txt").write_text("an earlier run's\n")
    made = ran(tmp_path)
    assert made.done.returncode == 1 and "FileExistsError" in made.done.stderr
    assert made.log == "an earlier run's\n" and made.left() == []


@pytest.mark.parametrize("version", ["0.0.27", "0.0.261", "10.0.26"])
def test_another_compiler_builds_nothing(tmp_path, version):
    made = ran(tmp_path, version=version)
    assert made.done.returncode == 1
    assert f"blood {version} (#26b18274, store vintage #33f2e756): the binaries are of Blood 0.0.26" in made.done.stderr
    assert made.log == "" and made.left() == []
