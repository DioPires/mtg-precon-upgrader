"""Run a Blood goldfish binary on a request (goldfish_wire.py)."""

import re
from pathlib import Path
from typing import NamedTuple

import run
from goldfish_wire import Answer, Request, decoded, sent

# Every goldfish binary by its label, as ``run.STAGES`` has the mana engine's: the
# tests run each of them, by ``run.binary_of(label, stages=STAGES)``. Built in
# ``folder`` by ``blood build FLAGS -o BINARY``.
ANVIL, ZADA = "anvil-2", "zada-3"
STAGES = {
    # anvil-chorus, the whole game. Its first binary, "anvil", did
    # less than Python at five places (results-stage2.md, "Step 1, after its first review"); its source has no commit.
    ANVIL: run.Stage("80294ccc", run.EXPERIMENT / "goldfish", ("--lto", "thin"),
                     run.EXPERIMENT / "goldfish" / "build" / "anvil-2" / "goldfish",
                     "87212baa3f4d4af40cdcc580175acd6edba62a95"),
    # zada-hedron-grinder's game beside it. Its first two binaries, "zada" and "zada-2", did less than Python at some
    # places (results-stage2.md, "Step 2, after its first review"); their source has no commit.
    ZADA: run.Stage("0d4fe4a6", run.EXPERIMENT / "goldfish", ("--lto", "thin"),
                    run.EXPERIMENT / "goldfish" / "build" / "zada-3" / "goldfish",
                    "d2910bcb8afa4c34303e830abed6331c9a4fc851"),
}
# The decks whose tables each reads: a binary refuses the fields that came after it.
PLAYS = {ANVIL: ("anvil-chorus",), ZADA: ("anvil-chorus", "zada-hedron-grinder")}


class Result(NamedTuple):
    answer: Answer
    loop_ns: list[int]          # each chunk's games, wall time


def played(binary: Path, request: Request) -> Result:
    """The binary's answer. The request is held against the contract before it is
    sent, wherever it comes from, and the answer before any of it is used."""
    done = run.started(binary, sent(request))
    if done.returncode:
        raise run.BloodError(done.returncode, done.stderr)
    timed = re.fullmatch("".join(rf"chunk {index} loop_ns ([0-9]+)\n" for index in range(len(request.chunks))),
                         done.stderr)
    if not timed:
        raise ValueError(f"stderr is not one line for each of {len(request.chunks)} chunks, in order: "
                         f"{done.stderr!r}")
    return Result(decoded(done.stdout, request), [int(ns) for ns in timed.groups()])
