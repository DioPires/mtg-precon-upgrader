#!/usr/bin/env python3
"""Run the tests of the old branch's head: those that hold the binaries landed so far to
the Python that they were ported from, which is not on this branch (README.md, The
tests, of three kinds).

    uv run --with pytest python experiments/blood-engine/bench/old_suite.py --log OUT

Three steps, in a temporary folder:
- a clone of this repository at ``OLD_HEAD``, the head of the branch `worktree-blood-engine`,
  which is kept for good. It holds no built file;
- each binary that either stage table there lists (``run.STAGES``,
  ``goldfish_run.STAGES``), built from the commit that the table names, with its flags, by
  Blood ``BLOOD_VERSION``, and held to the sha1 that the table records. Each has a cache of
  its own that is empty before it: the compiler reads the installed toolchain, which is not in
  the cache, and the commit's source, and no object of another build. How many files the
  cache holds before and after is said, and a build that puts none there stops the run: it
  compiled nothing. A label whose entry names no commit could not be built again: the run
  stops and names it. There is none;
- the whole suite, at ``GAMES`` games a deck, as README.md there says.

A step that fails stops the run, with its name or the binary's label and what the command
said, and exit code 1. However the run ends the clone is then removed, if its commit was
checked out and git finds no changed and no new file in it that is not ignored, whatever the
user's git is set to show; else it is left where it is and the run says so, names its folder
on stderr and ends with exit code 3. It is left too where git cannot tell, and said where it
cannot be removed: then the exit code is that of what had failed before, and 3 if nothing
had. Otherwise the exit code is pytest's. OUT, a new file, gets all that is said, with
the loads and times; the clone is written TREE there, the temporary folder WORK, the folder of
such folders TMP, that of this Python PYTHON and the home folder ~.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import NamedTuple

import compare
import python_baseline

OLD_HEAD = "2134abe2f1eb712bd9f0662fada4927aaadabc11"
BLOOD_VERSION = "0.0.26"
GAMES = 320
BLOOD = Path.home() / ".blood" / "bin" / "blood"
EXPERIMENT = Path("experiments/blood-engine")
# Run in the clone: its two tables, each binary with its folder and file as the clone has them.
TABLES = """import json, sys
sys.path.insert(0, sys.argv[1])
import goldfish_run, run
print(json.dumps([{"label": label, **stage._asdict(), "folder": str(stage.folder), "binary": str(stage.binary)}
                  for stages in (run.STAGES, goldfish_run.STAGES) for label, stage in stages.items()]))
"""


class Said:
    """What is said, on stdout and in the log alike."""

    def __init__(self, log, folder: Path):
        self.log = log
        # A temporary folder has two names where the one that it is given is a link; the longer path first.
        self.names = [(str(path), name) for of, name in (
            (folder / "tree", "TREE"), (folder, "WORK"), (Path(tempfile.gettempdir()), "TMP"),
            (Path(sys.prefix), "PYTHON"), (Path.home(), "~"))
                      for path in (of.resolve(), of)]

    def __call__(self, text: str) -> None:
        for path, name in self.names:
            text = text.replace(path, name)
        print(text, flush=True)
        self.log.write(text + "\n")
        self.log.flush()


def asked(label: str, what: str, *command, **how) -> bytes:
    """What the command writes, or the end of the run with what it said."""
    done = subprocess.run(list(map(str, command)), capture_output=True, **how)
    if done.returncode:
        said = "\n".join(text for each in (done.stderr, done.stdout) if (text := each.decode(errors="replace").strip()))
        sys.exit(f"{label}: {what} ended with exit code {done.returncode}\n{said}")
    return done.stdout


def cloned(repository: Path, commit: str, tree: Path) -> None:
    asked("the clone", "git clone", "git", "clone", "--quiet", "--shared", "--no-checkout", repository, tree)
    asked("the clone", f"git checkout of {commit}", "git", "-C", tree, "checkout", "--quiet", "--detach", commit)


def files_in(folder: Path) -> int:
    return sum(each.is_file() for each in folder.rglob("*"))


class Built(NamedTuple):
    sha1: str
    cached: tuple[int, int]     # the files in its cache before and after


def built(stage: dict, tree: Path, folder: Path, blood: Path) -> Built:
    """Build a listed binary from its own commit, into its place in the clone and with nothing in the cache."""
    label = stage["label"]
    source, cache = folder / "source" / label, folder / "cache" / label
    source.mkdir(parents=True)
    cache.mkdir(parents=True)
    part = Path(stage["folder"]).relative_to(tree.resolve())
    files = asked(label, "git archive", "git", "-C", tree, "archive", stage["commit"], part)
    asked(label, "tar", "tar", "-x", "-C", source, input=files)
    binary = Path(stage["binary"])
    binary.parent.mkdir(parents=True, exist_ok=True)
    before = files_in(cache)
    asked(label, "not built, the compiler", blood, "build", *stage["flags"], "-o", binary, cwd=source / part,
          env=os.environ | {"BLOOD_CACHE_DIR": str(cache), "BLOOD_TOOLCHAIN_AUTO": "0"})
    return Built(asked(label, "shasum", "shasum", binary).decode().split()[0], (before, files_in(cache)))


def build_all(tree: Path, folder: Path, blood: Path, said: Said) -> None:
    stages = json.loads(asked("the clone's tables of binaries", "Python", sys.executable, "-c", TABLES,
                              tree / EXPERIMENT / "adapter", cwd=tree))
    if there := [stage["label"] for stage in stages if Path(stage["binary"]).exists()]:
        sys.exit(f"built before anything was: {', '.join(there)}")
    if lost := [stage["label"] for stage in stages if not re.fullmatch("[0-9a-f]{8,40}", stage["commit"])]:
        sys.exit(f"listed without a commit, so not to be built again: {', '.join(lost)}")
    began = time.perf_counter()
    for stage in stages:
        sha1, (before, after) = built(stage, tree, folder, blood)
        said(f"built {stage['label']} from {stage['commit']}, {stage['folder']}, flags {stage['flags']}: {sha1}; "
             f"files in its cache: {before} before, {after} after")
        if before or not after:
            sys.exit(f"{stage['label']}: not compiled from nothing into a cache of its own")
        if sha1 != stage["sha1"]:
            sys.exit(f"{stage['label']}: the sha1 recorded is {stage['sha1']}")
    said(f"{len(stages)} binaries in {time.perf_counter() - began:.0f} s, each from an empty cache and with the sha1 "
         "that its table records")


def suite(tree: Path, games: int, said: Said) -> int:
    command = ["python", "-m", "pytest", "-q", str(EXPERIMENT / "tests")]
    said(f"BLOOD_PARITY_GAMES={games} {' '.join(command)}")
    with subprocess.Popen([sys.executable, *command[1:]], cwd=tree, text=True, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, env=os.environ | {"BLOOD_PARITY_GAMES": str(games)}) as running:
        for line in running.stdout:
            said(line.rstrip("\n"))
    return running.returncode


def cleared(folder: Path, said: Said, code: int, checked_out: bool) -> int:
    """Remove the clone with what is beside it, or leave and name it where its commit was not ``checked_out``, whatever
    git would say of it, and where git finds something in it or cannot tell. The exit code of the run, whose own is
    ``code``."""
    tree = folder / "tree"
    there = tree.exists()
    if there and not checked_out:
        said(f"not removed, for its commit was not checked out: {tree}")
        print(f"the folder: {folder}", file=sys.stderr)
        return 3
    try:
        changed = there and asked("the clone", "git status", "git", "-C", tree, "status", "--porcelain",
                                  "--untracked-files=all", "--ignored=no").decode(errors="replace").rstrip()
        if not changed:
            shutil.rmtree(folder)
    except (SystemExit, OSError) as fault:
        said(f"not removed, for it could not be looked at or taken away: {tree}\n{fault}")
        code = code or 3
    else:
        if not changed:
            said("the clone was as it was checked out, but for what git ignores, and is removed" if there else
                 "there is no clone, and the temporary folder is removed")
            return code
        said(f"not removed, for it is not as it was checked out: {tree}\n{changed}")
        code = 3
    print(f"the folder: {folder}", file=sys.stderr)
    return code


def moment() -> str:
    return f"{compare.timestamp()}, load {' '.join(f'{load:.2f}' for load in os.getloadavg())}"


def main():
    parser = argparse.ArgumentParser(description="Run the old branch's tests at its head, on binaries built anew")
    parser.add_argument("--log", type=Path, required=True, metavar="OUT", help="Write what is said to this new file")
    parser.add_argument("--games", type=python_baseline.positive, default=GAMES,
                        help=f"Games a deck of the parity tests (default: {GAMES})")
    for name, value in (("repository", python_baseline.PROJECT_ROOT), ("commit", OLD_HEAD), ("blood", BLOOD)):
        parser.add_argument(f"--{name}", type=type(value) if name == "commit" else Path, default=value,
                            help=argparse.SUPPRESS)
    args = parser.parse_args()
    version = asked("the compiler", "blood --version", args.blood, "--version").decode().strip()
    if version.split()[:2] != ["blood", BLOOD_VERSION]:
        sys.exit(f"{version}: the binaries are of Blood {BLOOD_VERSION}")
    args.log.parent.mkdir(parents=True, exist_ok=True)
    with open(args.log, "x") as log:
        folder = Path(tempfile.mkdtemp(prefix="old-suite-"))
        tree, said, code, checked_out = folder / "tree", Said(log, folder), 1, False
        said(f"old_suite.py: commit {args.commit}, {version}, Python {sys.version.split()[0]}\nbegun {moment()}")
        try:
            cloned(args.repository, args.commit, tree)
            checked_out = True
            build_all(tree, folder, args.blood, said)
            began = time.perf_counter()
            said(f"the suite, begun {moment()}")
            code = suite(tree, args.games, said)
            said(f"the suite ended with exit code {code} after {time.perf_counter() - began:.0f} s, {moment()}")
        except SystemExit as stopped:
            said(str(stopped.code))
        finally:
            code = cleared(folder, said, code, checked_out)
    sys.exit(code)


if __name__ == "__main__":
    main()
