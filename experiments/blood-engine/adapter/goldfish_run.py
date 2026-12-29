"""Run a Blood goldfish binary on a request (goldfish_wire.py)."""

import re
from pathlib import Path
from typing import NamedTuple

import run
from goldfish_wire import Answer, Request, decoded, sendable

# Every goldfish binary by its label, as ``run.STAGES`` has the mana engine's.
STAGES: dict[str, run.Stage] = {}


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
