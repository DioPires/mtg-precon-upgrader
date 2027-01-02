"""Run the Blood engine on a wire request, and record the deals of a Python run
for one."""

import hashlib
import importlib
import json
import os
import re
import subprocess
import sys
from collections import Counter
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from functools import partial
from itertools import accumulate
from pathlib import Path
from typing import NamedTuple
from unittest.mock import patch

EXPERIMENT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(EXPERIMENT.parents[1] / "scripts"), str(EXPERIMENT / "bench")]

import export_simulation_results as exporter
import mana_engine_lib
import python_baseline
import wire

REFUSED = 2                     # the binary's exit code for a request it refuses


class Stage(NamedTuple):
    """A binary that the tests and the benchmarks can run."""
    commit: str                 # the one whose ``folder`` it is built from
    folder: Path
    flags: tuple[str, ...]      # of ``blood build``, beside -o
    binary: Path
    sha1: str
    threaded: bool = False      # whether it plays a request's chunks on several threads


# Every binary by its label (README.md, Labelled binaries: how one is built and
# added). The tests run each of them; ``run_blood`` and all above it take the
# label.
STAGE_1 = "stage1"
STAGES = {
    STAGE_1: Stage("f7ee7534", EXPERIMENT / "engine", (), EXPERIMENT / "engine" / "mana-engine",
                   "0914dc2b4ec2a3483313b11c9c8d7ba7c621e138"),
    # Stage 1's source, linked with thin LTO.
    "lto": Stage("f7ee7534", EXPERIMENT / "engine", ("--lto", "thin"),
                 EXPERIMENT / "engine-1b" / "build" / "lto" / "mana-engine",
                 "24d00a1dc191b97505a92a9b7b5bf6ea796c1c33"),
    # Cards by number, not by name.
    "ids": Stage("67fb268b", EXPERIMENT / "engine-1b", ("--lto", "thin"),
                 EXPERIMENT / "engine-1b" / "build" / "ids" / "mana-engine",
                 "05f511b16b2d8556a92670f293950b9a38ccfde4"),
    # Lists kept from game to game, not made anew.
    "buffers": Stage("5406b85f", EXPERIMENT / "engine-1b", ("--lto", "thin"),
                     EXPERIMENT / "engine-1b" / "build" / "buffers" / "mana-engine",
                     "6ce3437c47b6f49b2d1526b7f54f66cced41bdda"),
    # Payment in a kept list, not in new ones.
    "payment": Stage("dbb479e9", EXPERIMENT / "engine-1b", ("--lto", "thin"),
                     EXPERIMENT / "engine-1b" / "build" / "payment" / "mana-engine",
                     "11f21cb3ce792afd88d6a0232e973dc9929c50f3"),
    # Records in arrays, not in dictionaries and lists by turn.
    "records": Stage("f0bda3a8", EXPERIMENT / "engine-1b", ("--lto", "thin"),
                     EXPERIMENT / "engine-1b" / "build" / "records" / "mana-engine",
                     "5ba75ad1986f2f221e198b71cdb1a279a6668eba"),
    # A request's chunks on several threads, where it is asked for them.
    "threads": Stage("ed02aa8d", EXPERIMENT / "engine-1b", ("--lto", "thin"),
                     EXPERIMENT / "engine-1b" / "build" / "threads" / "mana-engine",
                     "acf305fbaf1ecb2bbe4be869d3309106bda5c057", threaded=True),
}


def sha1(of: bytes) -> str:
    return hashlib.sha1(of).hexdigest()


def fault(label: str, stages: dict[str, Stage] = STAGES) -> str | None:
    """Why the label's binary is not the one that ``stages`` records, or None."""
    stage = stages[label]
    if not stage.binary.exists():
        return f"{label}: {stage.binary} is not built (README.md, Build and run)"
    if (found := sha1(stage.binary.read_bytes())) != stage.sha1:
        return f"{label}: {stage.binary} has the sha1 {found}, not the one recorded, {stage.sha1}"
    return None


SEEN = set()        # the entries, each with its file's time and size, that this process has seen to hold


def binary_of(label: str, threads: int = 1, stages: dict[str, Stage] = STAGES) -> Path:
    """The path of the label's binary, for whatever starts it on so many threads:
    refused unless it is the one that ``stages`` records and can play on them. A file is hashed once a process, and again
    once its time or size is another, so that a caller can have it done before its clock starts."""
    stage = stages[label]
    if threads > 1 and not stage.threaded:
        raise ValueError(f"{label} plays on one thread, not on {threads}")
    file = stage.binary.stat() if stage.binary.exists() else None
    seen = file and (stage, file.st_mtime_ns, file.st_size)
    if seen not in SEEN:
        if found := fault(label, stages):
            raise ValueError(found)
        SEEN.add(seen)
    return stage.binary


class BloodError(Exception):
    """A non-zero exit of the binary: ``message`` is its stderr."""

    def __init__(self, returncode: int, message: str):
        super().__init__(f"exit {returncode}: {message}")
        self.returncode, self.message = returncode, message

    def __reduce__(self):       # for a pool, which waits for ever on a fault that it cannot hand on
        return BloodError, (self.returncode, self.message)


class Result(NamedTuple):
    chunks: list[list[dict]]    # wire.Response's records in Python's shape
    loop_ns: list[int]          # each chunk's loop wall time


def on_threads(threads: int) -> dict[str, str]:
    """The environment for a binary that is to play on so many threads: this
    process's, whose own ``BLOOD_THREADS``, if any, is not passed on."""
    return {**os.environ, "BLOOD_THREADS": str(threads)}


def answered(request: wire.Request, label: str = STAGE_1, threads: int = 1) -> subprocess.CompletedProcess:
    """What the label's binary writes for ``request``, unread."""
    return started(binary_of(label, threads), request, threads)


def started(binary: Path, request: wire.Request, threads: int = 1) -> subprocess.CompletedProcess:
    return subprocess.run([binary], input=wire.encode(request), capture_output=True, encoding="utf-8",
                          env=on_threads(threads))


def run_blood(request: wire.Request, label: str = STAGE_1) -> Result:
    """The records of the label's binary for ``request``: turns and counted
    numbers as integers, Counters as Counters."""
    return played(binary_of(label), request)


def played(binary: Path, request: wire.Request, threads: int = 1) -> Result:
    """``run_blood``, on so many threads, for a caller with a clock running:
    ``binary`` is what ``binary_of`` gave it before the clock started."""
    done = started(binary, request, threads)
    return decoded(done.stdout, done.stderr, done.returncode, request)


def decoded(stdout: str, stderr: str, returncode: int, request: wire.Request) -> Result:
    """The binary's answer to ``request``, all of it held against the contract
    (wire.py) before any of it is used: a ``ValueError`` names what differs."""
    if returncode:
        raise BloodError(returncode, stderr)
    timed = re.fullmatch("".join(rf"chunk {index} loop_ns ([0-9]+)\n" for index in range(len(request.chunks))), stderr)
    if not timed:
        raise ValueError(f"stderr is not one line for each of {len(request.chunks)} chunks, in order: {stderr!r}")
    response = json.loads(stdout, object_pairs_hook=object_of)
    if type(response) is not dict or response.keys() != {"chunks"}:
        raise ValueError("the response is not an object with the one key 'chunks'")
    if not is_list(response["chunks"], len(request.chunks)):
        raise ValueError(f"the response does not hold {len(request.chunks)} chunks")
    shape = {**mana_engine_lib.standard_record(request.deck.colours),
             **{figure.name: mana_engine_lib.counts() for figure in request.deck.figures}}
    chunks = []
    for index, (chunk, records) in enumerate(zip(request.chunks, response["chunks"])):
        count, games = (chunk.games, 1) if request.mode == "per_game" else (1, chunk.games)
        if not is_list(records, count):
            raise ValueError(f"chunk {index} does not hold {count} records")
        holds = invariants(request.deck, games)
        chunks.append([restored(record, shape, holds, request.deck, games) for record in records])
    return Result(chunks, [int(ns) for ns in timed.groups()])


def object_of(pairs: list[tuple]) -> dict:
    found = dict(pairs)
    if len(found) != len(pairs):
        raise ValueError(f"a key is there twice in an object: {[key for key, _ in pairs]}")
    return found


def is_list(value, length: int) -> bool:
    return type(value) is list and len(value) == length


def whole_numbers(values: list) -> bool:
    """Whether each is an integer, no bool, of 0 or more."""
    return set(map(type, values)) <= {int} and min(set(values), default=0) >= 0     # of the set: a third of the time


def by_turn(value, turns: int, holds: Callable[[object], bool]) -> bool:
    return (type(value) is dict and value.keys() == {str(turn) for turn in range(1, turns + 1)}
            and all(map(holds, value.values())))


def is_count(value, games: int) -> bool:
    return type(value) is int and 0 <= value <= games


def is_counter(value, most: int, games: int) -> bool:
    """Numbers from 0 to ``most``, each counted once or more, ``games`` in all."""
    return (type(value) is dict and value.keys() <= {str(number) for number in range(most + 1)}
            and all(is_count(counted, games) and counted for counted in value.values())
            and sum(value.values()) == games)


def invariants(deck: wire.ManaDeck, games: int) -> dict[str, Callable[[object], bool]]:
    """What each key of a record of ``games`` games (G) holds on the wire:
    wire.py's shape, in the range of what ``run_simulation`` and ``_deal`` can
    write. ``agreements`` has what one key says of another (marked +).

    mana_by_turn             turns 1-10, each a list of G whole numbers
    X_by_turn                the same
    zero_X_by_turn           turns 1-10, each 0 to G; + the 0s in X_by_turn's list
    hand_land_counts         counts of 1 or more, G in all, of 0 to 7 lands: a
                             seven is kept with ``most_lands`` or fewer, and
                             after the last mulligan six cards are, whatever they are
    mulligan_attempts        counts of 1 or more, G in all, of 0 to MAX_MULLIGANS
    commander_castable_turn  G turns or fewer, each 1 to 10
    commander_by_turn        turns 1-10, each 0 to G; + the games whose
                             commander_castable_turn is that turn or an earlier one
    castable_spell_by_turn   turns 1-10, each 0 to G
    curve_out_games          0 to G; + the games in each of castable_spell_by_turn's
                             turns 1-4, so no more than the least of them, and
                             no fewer than leave out every game that misses one
    tapped_land_turns        turns 1-2, each 0 to G
    a figure (PayoffsCast)   turns 1-10, each 0 to G; + never falls: a payoff
                             stays cast

    ``decoded`` checks the answer's shape, its key set, each key's range and the
    relations marked + here. It does not establish that a record is one the
    engine could have produced. Relations across keys that it does not hold
    include: a colour's mana at most the turn's total; the hand land counts
    against the mulligans (broodfire-hatchery's six lands only after a paid
    mulligan, seven lands only without a paid mulligan); an upper limit on a
    turn's mana; the commander payable only with enough mana. The values
    themselves are established by the parity test, which compares every record
    in full with Python's."""
    turns = mana_engine_lib.NUM_TURNS
    lists = partial(by_turn, turns=turns, holds=lambda value: is_list(value, games) and whole_numbers(value))
    count = partial(is_count, games=games)
    counts = partial(by_turn, turns=turns, holds=count)
    most_lands = max(6, min(7, deck.rules.most_lands))
    return {
        "mana_by_turn": lists,
        **{f"{colour}_by_turn": lists for colour in deck.colours.lower()},
        **{f"zero_{colour}_by_turn": counts for colour in deck.colours.lower()},
        "hand_land_counts": partial(is_counter, most=most_lands, games=games),
        "mulligan_attempts": partial(is_counter, most=mana_engine_lib.MAX_MULLIGANS, games=games),
        "commander_castable_turn": lambda value: (type(value) is list and len(value) <= games and whole_numbers(value)
                                                  and set(value) <= set(range(1, turns + 1))),
        "commander_by_turn": counts,
        "castable_spell_by_turn": counts,
        "curve_out_games": count,
        "tapped_land_turns": partial(by_turn, turns=2, holds=count),
        **{figure.name: counts for figure in deck.figures},
    }


def agreements(record: dict, deck: wire.ManaDeck, games: int) -> Iterator[tuple[str, bool]]:
    """The keys of a record in Python's shape that another key bounds, and
    whether each agrees with it (``invariants``, +)."""
    for colour in deck.colours.lower():
        without = {turn: made.count(0) for turn, made in record[f"{colour}_by_turn"].items()}
        yield f"zero_{colour}_by_turn", record[f"zero_{colour}_by_turn"] == without
    first = Counter(record["commander_castable_turn"])
    turns = range(1, mana_engine_lib.NUM_TURNS + 1)
    payable = dict(zip(turns, accumulate(first[turn] for turn in turns)))
    yield "commander_by_turn", record["commander_by_turn"] == payable
    curve = [record["castable_spell_by_turn"][turn] for turn in range(1, 5)]
    yield "curve_out_games", sum(curve) - 3 * games <= record["curve_out_games"] <= min(curve)
    for figure in deck.figures:
        ready = [record[figure.name][turn] for turn in turns]
        yield figure.name, ready == sorted(ready)


def restored(record, shape: dict, holds: dict[str, Callable[[object], bool]], deck: wire.ManaDeck, games: int) -> dict:
    """A record of ``games`` games off the wire, in the shape of Python's."""
    if type(record) is not dict or record.keys() != shape.keys():
        raise ValueError(f"a record is not an object of the keys {sorted(shape)}: {str(record)[:200]}")
    found = {}
    for key, whole in shape.items():
        value = record[key]
        if not holds[key](value):
            raise ValueError(f"{key} is not what a record of {games} games holds: {str(value)[:200]}")
        found[key] = (type(whole)({int(number): each for number, each in value.items()})
                      if isinstance(whole, dict) else value)
    for key, agrees in agreements(found, deck, games):
        if not agrees:
            raise ValueError(f"{key} does not agree with the rest of its record: {str(found[key])[:200]}")
    return found


def load(deck_id: str) -> tuple[mana_engine_lib.ManaEngine, list[str], dict]:
    """A deck's engine, decklist and card data, as the exporter reads them."""
    sim = importlib.import_module(f"mana_simulation_{deck_id.replace('-', '_')}")
    return sim.ENGINE, *python_baseline.load(exporter, sim, deck_id)


@contextmanager
def recorded_deals() -> Iterator[list[list[str]]]:
    """Every library that Python deals meanwhile, as shuffled, whatever
    ``random.shuffle`` is then."""
    libraries = []
    deal = mana_engine_lib.Game.__init__

    def recording(game, *args):
        deal(game, *args)       # shuffles the library and leaves it so
        libraries.append(list(game.library))
    with patch.object(mana_engine_lib.Game, "__init__", recording):
        yield libraries


def seeded_chunks(games: int) -> list[tuple[int, int]]:
    """The seed and the games of each of the exporter's chunks
    (``run_parallel``)."""
    base, remainder = divmod(games, exporter.MANA_SIM_CHUNKS)
    sizes = [base + (i < remainder) for i in range(exporter.MANA_SIM_CHUNKS)]
    return [(exporter.MANA_SIM_SEED + i, size) for i, size in enumerate(sizes) if size]


def play_one_at_a_time(engine: mana_engine_lib.ManaEngine, seed: int, decklist: list[str], metadata: dict,
                       games: int) -> tuple[list[dict], list[list[str]]]:
    """A chunk seeded as the exporter seeds it and played as ``games`` runs of
    one game, the same random stream as one run of them all: a record a game,
    and the libraries dealt."""
    def one_by_one(args):
        decklist, metadata, games = args
        return [engine.run_simulation(decklist, metadata, 1) for _ in range(games)]
    with recorded_deals() as libraries:
        return exporter._run_seeded_chunk((one_by_one, seed, decklist, metadata, games)), libraries
