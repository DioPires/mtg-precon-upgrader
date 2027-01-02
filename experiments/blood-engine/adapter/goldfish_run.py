"""Run a Blood goldfish binary on a request (goldfish_wire.py)."""

import re
import subprocess
from dataclasses import replace
from pathlib import Path
from typing import NamedTuple

import run
from goldfish_merge import check_audit
from goldfish_wire import Answer, FiguresAnswer, Game, Request, decoded, sent

# Every goldfish binary by its label, as ``run.STAGES`` has the mana engine's, run by
# ``run.binary_of(label, stages=STAGES)``. Built in ``folder`` by ``blood build FLAGS -o BINARY``.
ANVIL, ZADA, BROODFIRE, FIGURES, STRICT = "anvil-2", "zada-3", "broodfire-2", "figures-1", "strict-1"
INSERT, PASSES, TRIES, PAYABLE = "insert-1", "passes-1", "tries-1", "payable-1"
FETCHES, ZONES, LIBRARY, SETS = "fetches-1", "zones-1", "library-1", "sets-1"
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
    # broodfire-hatchery's game beside them, and the counts of ``goldfish_trace.Searches``.
    BROODFIRE: run.Stage("78d35e91", run.EXPERIMENT / "goldfish", ("--lto", "thin"),
                         run.EXPERIMENT / "goldfish" / "build" / "broodfire-2" / "goldfish",
                         "b31b5f4b392f55d77a6bf54281f6edd92df6b25d"),
    # The same games, and the answer of figures beside that of records (goldfish_wire.py).
    FIGURES: run.Stage("55809d15", run.EXPERIMENT / "goldfish", ("--lto", "thin"),
                       run.EXPERIMENT / "goldfish" / "build" / "figures-1" / "goldfish",
                       "389370737dbbfb3b2976552b63b0f70799c56dc9"),
    # The same, and a request held to the contract at two places more: a name spelt as an object, and an audit past the
    # contract's bound, are refused.
    STRICT: run.Stage("6bb0c4b2", run.EXPERIMENT / "goldfish", ("--lto", "thin"),
                      run.EXPERIMENT / "goldfish" / "build" / "strict-1" / "goldfish",
                      "79c42bb54ba01e2c7da013b39ced3630c8838379"),
    # The same games; the lists of a search for a payment are put in order as they are filled, not sorted after.
    INSERT: run.Stage("b34d8916", run.EXPERIMENT / "goldfish", ("--lto", "thin"),
                      run.EXPERIMENT / "goldfish" / "build" / "insert-1" / "goldfish",
                      "35bd7227353acad881d2294aac0f87f7047708e3"),
    # The same games; within a question the order of its mana, the marks of a path and the sources in use are made once.
    PASSES: run.Stage("6f68b42a", run.EXPERIMENT / "goldfish", ("--lto", "thin"),
                      run.EXPERIMENT / "goldfish" / "build" / "passes-1" / "goldfish",
                      "f5eb5ba4e679fef2e5d36b62a2401e56bd050493"),
    # The same games and payments, and fewer tries: a search for a payment ends with the first that pays.
    TRIES: run.Stage("6103e827", run.EXPERIMENT / "goldfish", ("--lto", "thin"),
                     run.EXPERIMENT / "goldfish" / "build" / "tries-1" / "goldfish",
                     "e798da8d0a45dd9ebbf1bbff04e757c28e0b9d1c"),
    # The same games and payments, and fewer tries yet: whether a cost is payable is asked of the first try alone.
    PAYABLE: run.Stage("eacd794c", run.EXPERIMENT / "goldfish", ("--lto", "thin"),
                       run.EXPERIMENT / "goldfish" / "build" / "payable-1" / "goldfish",
                       "ee9535ea83bc6379a93f12ac36675e0c20af2f6b"),
    # The same games, payments and tries; the library is looked through for an open slot of an assembly line only once
    # a tutor for it is in the hand.
    FETCHES: run.Stage("16bc5a17", run.EXPERIMENT / "goldfish", ("--lto", "thin"),
                       run.EXPERIMENT / "goldfish" / "build" / "fetches-1" / "goldfish",
                       "0ab5f4da606ea4890da89d7f1c0e0ccd82ad5af2"),
    # The same; the hand and the battlefield are read into sets once for all the lines that are priced together.
    ZONES: run.Stage("ce9736f9", run.EXPERIMENT / "goldfish", ("--lto", "thin"),
                     run.EXPERIMENT / "goldfish" / "build" / "zones-1" / "goldfish",
                     "a7077519df1278f6fcae6d15b8b6a2c1aa782c3f"),
    # The same; which cards the library holds is kept as they leave it, and asked for a piece or a tutor's card.
    LIBRARY: run.Stage("ecc4f5ad", run.EXPERIMENT / "goldfish", ("--lto", "thin"),
                       run.EXPERIMENT / "goldfish" / "build" / "library-1" / "goldfish",
                       "dbcaa338cd7e9cd3548c871f9e8047274ed2e91b"),
    # The same; a line's cards are sets, held against those of the hand, the battlefield and the library.
    SETS: run.Stage("db131c66", run.EXPERIMENT / "goldfish", ("--lto", "thin"),
                    run.EXPERIMENT / "goldfish" / "build" / "sets-1" / "goldfish",
                    "15227df3a7597c6f27ccad90d8fea44cb13675c2"),
}
# The binaries of the catch-up's steps (roadmap.md), which read version 2 of the contract, in a table of their own in the
# same form: each plays a part of today's rules and refuses the rest (goldfish/unplayed.blood), but for one rule, how mana
# added is counted (README.md, The binaries of the catch-up's steps). No benchmark takes a label of this table
# (``of_today``): its tests and its step's check run it. The binary that plays all of today's rules gets its
# row in ``STAGES``.
RULES = "rules-1"
STEPS = {
    # Step 3: who a payment is for, the order of lands, the tie by life; games dealt from after their mulligan.
    RULES: run.Stage("1a6caa6b", run.EXPERIMENT / "goldfish", ("--lto", "thin"),
                     run.EXPERIMENT / "goldfish" / "build" / "rules-1" / "goldfish",
                     "750d6b506f6ac950cf573d1a1bbf3bcd74157026"),
}
# The decks whose tables each reads: a binary refuses the fields that came after it.
PLAYS = {ANVIL: ("anvil-chorus",), ZADA: ("anvil-chorus", "zada-hedron-grinder"),
         **dict.fromkeys((BROODFIRE, FIGURES, STRICT, INSERT, PASSES, TRIES, PAYABLE, FETCHES, ZONES, LIBRARY, SETS),
                         ("anvil-chorus", "zada-hedron-grinder", "broodfire-hatchery"))}
# Those that read version 1 of the contract (goldfish_wire.py), a record: they play the rules of the exporter that they
# were ported from, at commit 867d9008, and refuse every request of today. Their tests run at the head of the branch
# that they were made on (bench/old_suite.py).
OF_VERSION_1 = (ANVIL, ZADA, BROODFIRE, FIGURES, STRICT, INSERT, PASSES, TRIES, PAYABLE, FETCHES, ZONES, LIBRARY, SETS)


def of_today(deck_id: str | None = None) -> list[str]:
    """The labels that read the contract as it is, in the order of the table: those that
    play the deck, where one is named. There is none before the port plays today's rules."""
    return [label for label in STAGES
            if label not in OF_VERSION_1 and (deck_id is None or deck_id in PLAYS[label])]


def as_counted_by(games: list[Game], found: list[Game]) -> list[Game]:
    """Python's games as a binary answers them, whose answer is ``found``: each part with ``found``'s count of
    the tries of its searches for a payment, if that is not more than Python's, and none only where Python makes none.
    A binary leaves out those whose answer is known (results-stage2.md, "Tries of the search that the port leaves
    out"); Python's are those of a search that remembers nothing (``goldfish_trace.recorded``)."""
    def counted(ours, theirs):
        if ours and theirs and min(ours.match, 1) <= theirs.match <= ours.match:
            return replace(ours, match=theirs.match)
        return ours
    return [replace(game, mulligan=counted(game.mulligan, own.mulligan), work=counted(game.work, own.work))
            for game, own in zip(games, found)] + games[len(found):]


class Result(NamedTuple):
    answer: Answer | FiguresAnswer
    loop_ns: list[int]          # each chunk's games, wall time


def played(binary: Path, request: Request) -> Result:
    """The binary's answer, of the kind that ``request.answer`` asks for: ``answer.chunks``
    holds a chunk's games or its figures, and ``goldfish_merge.chunk_of_either`` takes
    each. The request is held against the contract before it is sent, wherever it comes
    from. What the answer is held to before any of it is used depends on its kind:

    - of records: each value of each game, and each game's figures against each other
      and against the request (``goldfish_wire.game_fault``);
    - of figures: each chunk's sums, by themselves (``goldfish_figures.RULES``). No game
      is seen, and figures that some games could give pass, those of this chunk or not;
    - of figures with ``request.audit``: beside that, the one audited chunk's games as an
      answer of records has them, and its figures against those games.
    """
    done = run.started(binary, sent(request))
    loop_ns = times_of(done, len(request.chunks))
    answer = decoded(done.stdout, request)
    if request.audit is not None:
        check_audit(answer)
    return Result(answer, loop_ns)


def times_of(done: subprocess.CompletedProcess, chunks: int) -> list[int]:
    """Each chunk's time, as a process that played them all told it. Refused: one that did not end with 0, or
    that said something else."""
    if done.returncode:
        raise run.BloodError(done.returncode, done.stderr)
    timed = re.fullmatch("".join(rf"chunk {index} loop_ns ([0-9]+)\n" for index in range(chunks)), done.stderr)
    if not timed:
        raise ValueError(f"stderr is not one line for each of {chunks} chunks, in order: {done.stderr!r}")
    return [int(ns) for ns in timed.groups()]
