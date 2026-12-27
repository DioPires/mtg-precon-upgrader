#!/usr/bin/env python3
"""List every published simulation value that differs between a git revision
and the working tree.

    uv run python scripts/compare_mana_simulations.py REVISION [--deck ID]

Each deck that both sides have is exported twice by
scripts/export_simulation_results.py; one that only one side has is not
exported, is reported as that and counts as one that differs. The
revision's side runs the revision's own exporter, modules and data, unpacked
into a temporary folder. The working tree's side runs this checkout as it
stands, uncommitted edits included. Both write into temporary folders, removed
at the end of the run, a failed or interrupted one included: no simulation.json
of the working tree is written.

A published value is a leaf of the deck's simulation.json, named by its path
(specialMetrics.engineReadiness.byTurn.6). metadata.generatedAt is not compared.

--json prints one Document, declared below. Exit code: 0 when no deck differs,
1 when a deck differs, 2 when an export failed or the arguments are wrong.
"""

import argparse
import contextlib
import functools
import json
import os
import signal
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path
from typing import Literal, NotRequired, TypedDict

Side = Literal["revision", "workingTree"]


class Difference(TypedDict):
    """One path of simulation.json with the value each side holds there; a
    side that lacks the key is left out."""
    path: str
    revision: NotRequired[object]
    workingTree: NotRequired[object]


class Failure(TypedDict):
    side: Side
    # The last lines the exporter printed; when it exited 0 without a readable
    # simulation.json, the last of them is this script's own and says so.
    error: list[str]


class Deck(TypedDict):
    deck: str
    onlyIn: Side | None  # The one side that has the deck, which is then not exported
    differences: list[Difference]  # Empty when an export failed
    failures: list[Failure]


class Summary(TypedDict):
    compared: int  # Decks with no failed export, those on one side only included
    differ: int  # Those on one side only included
    onOneSideOnly: int
    failedExports: int


class Document(TypedDict):
    """What --json prints; the printed text is made from the same parts."""
    revision: str  # As given
    commit: str
    workingTree: str
    decks: list[Deck]
    summary: Summary


ROOT = Path(__file__).resolve().parent.parent
EXPORTER = Path("scripts") / "export_simulation_results.py"
NOT_COMPARED = ("metadata", "generatedAt")
# The two sides, as a person reads them.
SIDES: dict[Side, str] = {"revision": "at the revision", "workingTree": "in the working tree"}
ERROR_LINES = 12
STOP_SIGNALS = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)


def stop(received, frame) -> None:
    """End the run by unwinding it, so that the temporary folder goes; a second
    signal does not cut that short."""
    for number in STOP_SIGNALS:
        signal.signal(number, signal.SIG_IGN)
    sys.exit(128 + received)


@functools.cache
def git_environment() -> dict[str, str]:
    """The environment less the variables that git itself lists as pointing it
    at another repository than the current folder's."""
    listed = subprocess.run(["git", "rev-parse", "--local-env-vars"], stdout=subprocess.PIPE, text=True, check=True)
    return {name: value for name, value in os.environ.items() if name not in listed.stdout.split()}


def git(*arguments) -> subprocess.CompletedProcess:
    """git run on the repository of this checkout."""
    return subprocess.run(["git", *arguments], cwd=ROOT, env=git_environment(), stdout=subprocess.PIPE, text=True)


def resolve_commit(revision: str) -> str | None:
    """The full id of the commit a revision names, None when there is none."""
    done = git("rev-parse", "--verify", "--quiet", "--end-of-options", f"{revision}^{{commit}}")
    return done.stdout.strip() or None


def unpack(commit: str, folder: Path) -> Path:
    """The commit's files in `folder`, with no worktree registered in git."""
    archive = folder / "revision.tar"
    git("archive", "--format=tar", "--output", archive, commit).check_returncode()
    with tarfile.open(archive) as files:
        files.extractall(folder / "revision", filter="data")
    return folder / "revision"


def deck_ids(root: Path) -> set[str]:
    return {path.parent.name for path in (root / "data" / "commanders").glob("*/deck.json")}


def export(root: Path, deck_id: str, output_dir: Path, folder: Path) -> tuple[object, list[str]]:
    """One deck exported by the exporter under `root` into `output_dir`: its
    simulation, or None and the last lines the exporter printed. What the
    exporter leaves besides goes to `folder`."""
    environment = {name: value for name, value in os.environ.items() if name != "PYTHONPATH"}
    # Bytecode goes to the temporary folder: none is written beside the
    # scripts, and none left there by an earlier version is run.
    environment["PYTHONPYCACHEPREFIX"] = str(folder / "bytecode")
    # An exporter that is killed leaves its temporary files, such as the socket
    # folder of its worker pool.
    environment["TMPDIR"] = str(folder)
    exporter = subprocess.Popen(
        [sys.executable, "-u", str(root / EXPORTER), "--deck", deck_id, "--output-dir", str(output_dir)],
        cwd=root, env=environment, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        start_new_session=True)
    try:
        output, _ = exporter.communicate()
    except BaseException:
        # Interrupted: end the exporter with its simulation workers, and wait
        # until all have closed the pipe, or one could still write to the
        # folder while it is removed.
        with contextlib.suppress(ProcessLookupError, PermissionError):
            os.killpg(exporter.pid, signal.SIGKILL)
        exporter.communicate()
        raise
    lines = [line for line in output.splitlines() if line.strip()]
    if not exporter.returncode:
        simulation = output_dir / deck_id / "simulation.json"
        try:
            return json.loads(simulation.read_text()), []
        except OSError as error:
            lines.append(f"no readable {simulation.name}: {error.strerror}")
        except ValueError as error:
            lines.append(f"no readable {simulation.name}: {error}")
    return None, lines[-ERROR_LINES:]


def differences(values: dict[Side, object], path: tuple[str, ...] = ()) -> list[Difference]:
    """The published values that differ below `path`, where each side holds
    `values`; a side that lacks the key is left out. Two values are the same
    when their JSON text is."""
    if path == NOT_COMPARED:
        return []
    kinds = {type(value) if isinstance(value, (dict, list)) and value else None for value in values.values()}
    if kinds in ({dict}, {list}):  # A filled object, or a filled list, on each side that has the key
        items = {side: value if isinstance(value, dict) else dict(enumerate(value)) for side, value in values.items()}
        return [difference for key in dict.fromkeys(key for held in items.values() for key in held)
                for difference in differences({side: held[key] for side, held in items.items() if key in held},
                                              (*path, str(key)))]
    if len(values) == len(SIDES) and len({json.dumps(value) for value in values.values()}) == 1:
        return []
    return [Difference(path=".".join(path), **values)]


def compare_deck(deck_id: str, roots: dict[Side, Path], folder: Path) -> Deck:
    """One deck compared, `roots` being the sides that have it."""
    if len(roots) < len(SIDES):
        return Deck(deck=deck_id, onlyIn=next(iter(roots)), differences=[], failures=[])
    simulations, failures = {}, []
    for side, root in roots.items():
        simulation, error = export(root, deck_id, folder / f"{side}-exports", folder)
        if simulation is None:
            failures.append(Failure(side=side, error=error))
        else:
            simulations[side] = simulation
    return Deck(deck=deck_id, onlyIn=None, differences=[] if failures else differences(simulations),
                failures=failures)


def shown(difference: Difference, side: Side) -> str:
    """The value one side holds, a filled object or list by its size."""
    if side not in difference:
        return "absent"
    value = difference[side]
    if value and isinstance(value, (dict, list)):
        return f"{'an object' if isinstance(value, dict) else 'a list'} of {len(value)}"
    return json.dumps(value, ensure_ascii=False)


def print_deck(deck: Deck) -> None:
    for failure in deck["failures"]:
        print(f"{deck['deck']}: export failed {SIDES[failure['side']]}")
        for line in failure["error"]:
            print(f"    {line}")
    if deck["onlyIn"]:
        print(f"{deck['deck']}: only {SIDES[deck['onlyIn']]}")
    elif not deck["failures"]:
        count = len(deck["differences"])
        print(f"{deck['deck']}: {count or 'no'} difference{'s' if count > 1 else ''}")
    for difference in deck["differences"]:
        print(f"  {difference['path']}: {shown(difference, 'revision')} -> {shown(difference, 'workingTree')}")
    sys.stdout.flush()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("revision", metavar="REVISION", help="Any name git resolves to a commit")
    parser.add_argument("--deck", dest="deck_ids", action="append", metavar="ID",
                        help="Compare only this deck. Repeat to select several (default: every deck of "
                             "either side)")
    parser.add_argument("--json", action="store_true", help="Print the result as one JSON document")
    arguments = parser.parse_args()

    commit = resolve_commit(arguments.revision)
    if commit is None:
        parser.error(f"git finds no commit for revision: {arguments.revision}")

    for number in STOP_SIGNALS:
        if signal.getsignal(number) is not signal.SIG_IGN:  # Ignored under nohup: stays so
            signal.signal(number, stop)

    decks: list[Deck] = []
    # A short name: a worker pool's socket is $TMPDIR/mana-*/pymp-*/sock-*, and
    # its path may hold 103 bytes on macOS, 48 of them the usual $TMPDIR.
    with tempfile.TemporaryDirectory(prefix="mana-") as name:
        folder = Path(name)
        try:
            roots: dict[Side, Path] = {"revision": unpack(commit, folder), "workingTree": ROOT}
        except (OSError, subprocess.CalledProcessError, tarfile.TarError) as error:
            parser.error(f"cannot unpack revision {arguments.revision}: {error}")
        held = {side: deck_ids(root) for side, root in roots.items()}
        known = set().union(*held.values())
        requested = set(arguments.deck_ids or known)
        if requested - known:
            parser.error(f"unknown deck: {', '.join(sorted(requested - known))}")
        if not arguments.json:
            print(f"Revision {arguments.revision} ({commit}) -> working tree {ROOT}", flush=True)
        for deck_id in sorted(requested):
            sides = {side: root for side, root in roots.items() if deck_id in held[side]}
            decks.append(compare_deck(deck_id, sides, folder))
            if not arguments.json:
                print_deck(decks[-1])

    one_sided = sum(deck["onlyIn"] is not None for deck in decks)
    summary = Summary(compared=sum(not deck["failures"] for deck in decks),
                      differ=one_sided + sum(bool(deck["differences"]) for deck in decks),
                      onOneSideOnly=one_sided,
                      failedExports=sum(len(deck["failures"]) for deck in decks))
    if arguments.json:
        print(json.dumps(Document(revision=arguments.revision, commit=commit, workingTree=str(ROOT), decks=decks,
                                  summary=summary), indent=2, ensure_ascii=False))
    else:
        print(f"Decks compared: {summary['compared']}. Decks that differ: {summary['differ']} "
              f"(on one side only: {one_sided}). Failed exports: {summary['failedExports']}.")
    return 2 if summary["failedExports"] else 1 if summary["differ"] else 0


if __name__ == "__main__":
    sys.exit(main())
