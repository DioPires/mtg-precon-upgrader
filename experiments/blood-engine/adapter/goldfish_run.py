"""Run a Blood goldfish binary on a request (goldfish_wire.py)."""

import re
from pathlib import Path
from typing import NamedTuple

import run
from goldfish_wire import Answer, Request, decoded, sendable

# Every goldfish binary by its label, as ``run.STAGES`` has the mana engine's: the
# tests run each of them, by ``run.binary_of(label, stages=STAGES)``. Built in ``folder`` by ``blood build FLAGS -o BINARY``.
ANVIL = "anvil-2"
STAGES = {
    # anvil-chorus, the whole game. The commit is written once the source has one. Its first binary, "anvil", did
    # less than Python at five places (results-stage2.md, "Step 1, after its first review"); its source has no commit.
    ANVIL: run.Stage("PENDING", run.EXPERIMENT / "goldfish", ("--lto", "thin"),
                     run.EXPERIMENT / "goldfish" / "build" / "anvil-2" / "goldfish",
                     "87212baa3f4d4af40cdcc580175acd6edba62a95"),
}


class Result(NamedTuple):
    answer: Answer
    loop_ns: list[int]          # each chunk's games, wall time


def played(binary: Path, request: Request) -> Result:
    """The binary's answer. The request is held against the contract before it is
    sent, wherever it comes from, and the answer before any of it is used."""
    done = run.started(binary, sendable(request))
    if done.returncode:
        raise run.BloodError(done.returncode, done.stderr)
    timed = re.fullmatch("".join(rf"chunk {index} loop_ns ([0-9]+)\n" for index in range(len(request.chunks))),
                         done.stderr)
    if not timed:
        raise ValueError(f"stderr is not one line for each of {len(request.chunks)} chunks, in order: "
                         f"{done.stderr!r}")
    return Result(decoded(done.stdout, request), [int(ns) for ns in timed.groups()])
