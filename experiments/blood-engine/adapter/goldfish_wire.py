"""The wire between the callers of Python's goldfish
(scripts/export_simulation_results.py, ``simulate_goldfish_game``) and the Blood
port of it (goldfish/): the request the binary reads on stdin and the answer it
writes on stdout, both JSON in UTF-8. The dataclasses here and those of
goldfish_tables.py are the contract; goldfish/wire.blood mirrors them, and
goldfish_schema.py holds every request and answer against them. The rules of the
encoding are wire.py's, but for the whole numbers' ranges, which are said here;
goldfish_tables.py adds two.

Whole numbers. Of ``tables``, a card's number and a game's ``turns`` and
``shuffles``: 0 to 2^31 - 1. A chunk's ``seed``: 0 to 2^63 - 1; its ``games``: 1
to 2^31 - 1. ``Work``'s ``digest``: 0 to 2^32 - 1; its counts: 0 to 2^63 - 1. None
is written with a decimal point or an exponent.

The request (``Request``)
- ``version`` is ``VERSION``. The binary refuses any other, whatever else the
  request holds, and says both numbers. ``VERSION`` goes up with a change after
  which the two sides would misread each other: another encoding, or another
  meaning of what is written the same.
- ``trace``: "off"; "digest", each game's ``Work`` with no ``questions``; "full",
  with them.
- ``tables``: goldfish_tables.py. All chunks are games of the one deck. Its fields
  of which that file says ``LEFT_OUT`` are not there when they say nothing.
- ``chunks``: ``Deals``, one of three kinds. A library is an array of card
  numbers, its last the top, drawn first.
    ``Seeded``   ``games`` games that the binary shuffles for, by its own
                 generator, seeded once for the chunk with ``seed``. Each
                 shuffle starts from ``tables.decklist`` in its order.
    ``Orders``   a game for each entry of ``games``: the libraries that its one
                 to three shuffles gave, in order. The first is what the first
                 hand is drawn from, and each mulligan takes the next.
    ``Dealt``    a game for each entry of ``games``, from after its mulligan:
                 the ``hand`` in its order and the ``library`` under it.
                 Together they are the decklist, as an order of ``Orders`` is. A
                 test of the exporter may deal other cards than the decklist it
                 passes: its replay gives the dealt cards as the decklist, beside
                 the test's own context and threshold. The game is the same: it
                 reads its decklist in the mulligan alone, which ``Dealt``
                 replaces.

The binary's side
- Exit 0: stdout holds one ``Answer``. stderr holds one line a chunk, in order,
  and nothing else: ``chunk INDEX loop_ns NANOSECONDS`` (both decimal, INDEX from
  0), the wall time of the chunk's games.
- Exit 2: the request is refused. stdout is empty and stderr's last line is the
  message. Chunks are played in order, so the message is that of the first chunk
  with a fault, whatever is wrong with a later one. Any other exit is a crash.
- Refused, beside what does not decode:
  - another ``version``;
  - tables that do not hold together: a card number that is not a place in
    ``cards``; ``cards`` out of name order, or more than 256; a land with no
    entry; a letter or a land type that there is not; a number past 2^31 - 1, and,
    of the sums that ``goldfish_tables.together`` holds, a cost's total, the mana
    that the deck makes at once and the last turn with what is added to it. The
    adapter sends none that ``tables_of`` cannot give (``goldfish_tables.canonical``,
    asked by ``request_of`` and again as a request is sent), so a reader may rely
    on the rest: ``together`` names it. One part is not held: the cards that a
    ``Reducer`` matches may be those of no filter of the exporter's, since the
    tables do not say the filter (tables built by hand; ``tables_of`` asks the
    exporter);
  - with "deal" in the message: a card that is no number; a deck of fewer than 7
    cards for ``Seeded`` or ``Orders``; a library of ``Orders``, or a hand and
    library of ``Dealt`` taken together, that is not a permutation of the
    decklist, copies counted; no library, or more than three, for a game of
    ``Orders``; a game that asks for a library it was not given, or that leaves
    one over; a chunk of no games;
  - with "total" in the message: a game whose pressure or damage, a turn's or all
    of it, passes 2^31 - 1 (``together`` keeps the adapter's requests from it).

The answer
    {"version": 1, "chunks": [[GAME, ...], ...]}
No object of it holds a key twice, or one that is not named here.
One array a chunk, in the request's order, a GAME a game, in play order:
- ``shuffles``: the libraries that the game drew a hand from: 1 to 3, or 0 for a
  game of ``Dealt``;
- ``turns``: for each turn from 1, an array of the whole numbers that
  ``TURN_FIELDS`` names, in its order: what ``simulate_goldfish_game`` returns for
  the turn (``by_turn``), ``combat`` and ``cumulativeDamage`` among them, which are
  floats with whole values in Python;
- ``assembly``: for each of ``tables.assembly_lines``, the turn it was first
  assembled in, or null (``assembly_turn``);
- ``work``: null when ``trace`` is "off", else ``Work`` (goldfish_trace.py). Its
  ``searches`` are not there in the answer of a binary from before they were counted
  (``goldfish_run.as_counted_by``), which then says nothing of them.
"""

import json
from collections import Counter
from dataclasses import dataclass
from typing import Annotated, Literal

import run
import wire
from goldfish_schema import Each, Whole, below, held, kind_of
from goldfish_tables import Tables, canonical, on_the_wire
from goldfish_trace import Searches, Work, digest_of

VERSION = 1
MOST_SHUFFLES = 3               # the first seven, the free mulligan's and the paid one's
SEVEN = 7                       # a deck of fewer has no hand to shuffle for

TURN_FIELDS = ("lands", "ramp", "threats", "availableMana", "pressure", "combat", "cumulativeDamage", "commanderCast",
               "firstThreat", "meaningfulBoard", "lethalProxy", "comboLethal")


# --- The request ---


@dataclass(frozen=True, kw_only=True)
class Seeded:
    kind: Literal["seeded"] = "seeded"
    seed: Annotated[int, Whole(most=2**63 - 1)]
    games: Annotated[int, Whole(least=1)]


@dataclass(frozen=True, kw_only=True)
class Orders:
    kind: Literal["orders"] = "orders"
    games: Annotated[list[list[list[int]]], Each(list, Each(list, Each(list, Whole()), least=1, most=MOST_SHUFFLES),
                                                 least=1)]


@dataclass(frozen=True, kw_only=True)
class Start:
    """A game of ``Dealt``."""
    hand: list[int]
    library: list[int]


@dataclass(frozen=True, kw_only=True)
class Dealt:
    kind: Literal["dealt"] = "dealt"
    games: Annotated[list[Start], Each(list, kind_of(Start), least=1)]


Deals = Seeded | Orders | Dealt
Trace = Literal["off", "digest", "full"]


@dataclass(frozen=True, kw_only=True)
class Request:
    version: Literal[VERSION] = VERSION
    trace: Trace
    tables: Tables
    chunks: list[Deals]


# --- The answer ---


@dataclass(frozen=True, kw_only=True)
class Game:
    shuffles: Annotated[int, Whole(most=MOST_SHUFFLES)]
    turns: Annotated[list[list[int]], Each(list, Each(list, Whole(), least=len(TURN_FIELDS), most=len(TURN_FIELDS)))]
    assembly: Annotated[list[int | None], Each(list, kind_of(Annotated[int, Whole(least=1)] | None))]
    work: Work | None


@dataclass(frozen=True, kw_only=True)
class Answer:
    version: Literal[VERSION] = VERSION
    chunks: list[list[Game]]


# What is declared above, as the kinds that ``held`` walks.
DEALS, REQUEST, ANSWER = kind_of(Deals), kind_of(Request), kind_of(Answer, on_wire=True)
GAME = kind_of(Game)            # as Python's side gives it


# --- Building a request ---


def games_of(deals: Deals) -> int:
    return deals.games if isinstance(deals, Seeded) else len(deals.games)


def dealable(deals: Deals, decklist: list[int]) -> Deals:
    """``deals``, of the kind declared, once each of its games can be played with
    ``decklist``."""
    if not isinstance(deals, Dealt) and len(decklist) < SEVEN:
        raise ValueError(f"deal: a decklist of {len(decklist)} cards has no first {SEVEN}")
    if isinstance(deals, Seeded):
        return deals
    deck = Counter(decklist)
    for index, game in enumerate(deals.games):
        for cards in game if isinstance(deals, Orders) else [game.hand + game.library]:
            if (dealt := Counter(cards)) != deck:
                raise ValueError(f"deal: game {index} is not a permutation of the decklist: too many of "
                                 f"{sorted(dealt - deck)}, too few of {sorted(deck - dealt)}")
    return deals


def checked(deals: Deals, decklist: list[int]) -> Deals:
    return dealable(held("deal", deals, DEALS), decklist)


def sendable(request: Request) -> Request:
    """``request``, however it came to be, once all of it is what the contract
    says. It is asked again whenever one is written: a list of it may have changed."""
    held("the request", request, REQUEST)
    with below("the request", "tables"):
        canonical(request.tables)
    for deals in request.chunks:
        dealable(deals, request.tables.decklist)
    return request


def request_of(tables: Tables, chunks: list[Deals], trace: Trace = "off") -> Request:
    return sendable(Request(trace=trace, tables=tables, chunks=chunks))


def sent(request: Request) -> dict:
    """``request``, once it is ``sendable``, as ``wire.encode`` is to write it."""
    return {**vars(sendable(request)), "tables": on_the_wire(request.tables)}


def encode(request: Request) -> str:
    return wire.encode(sent(request))


# --- Reading an answer ---


def game_fault(game: dict, tables: Tables, deals: Deals, index: int, trace: Trace) -> str | None:
    """What of a game off the wire, of the kind declared, is not what a game of
    these tables and deals can hold; None when nothing is. The values themselves
    are established by parity."""
    shuffles, turns = game["shuffles"], game["turns"]
    match deals:
        case Seeded():
            expected = range(1, MOST_SHUFFLES + 1)
        case Orders():
            expected = [len(deals.games[index])]
        case Dealt():
            expected = [0]
    if shuffles not in expected:
        return f"shuffles: {shuffles!r}, not one of {list(expected)}"
    if len(turns) != tables.turns:
        return f"{len(turns)} turns"
    before = dict.fromkeys(TURN_FIELDS, 0)
    for number, turn in enumerate((dict(zip(TURN_FIELDS, turn)) for turn in turns), 1):
        threshold = tables.meaningful_pressure
        said = {
            "cumulativeDamage": before["cumulativeDamage"] + turn["combat"],
            "firstThreat": int(turn["threats"] > 0),
            "meaningfulBoard": int(turn["pressure"] >= threshold or turn["threats"] >= 2
                                   or (turn["commanderCast"] == 1 and turn["pressure"] >= threshold - 1)),
            "lethalProxy": int(turn["cumulativeDamage"] >= tables.lethal_damage),
            # Once ready, for good; and never without a line.
            "comboLethal": max(before["comboLethal"], min(turn["comboLethal"], int(bool(tables.combo_lines)))),
            "commanderCast": max(before["commanderCast"], min(turn["commanderCast"], 1)),   # she stays
        }
        for field, value in said.items():
            if turn[field] != value:
                return f"{field} of turn {number}: {turn[field]}, not {value}"
        before = turn
    assembly = game["assembly"]
    if len(assembly) != len(tables.assembly_lines) or any(turn and turn > tables.turns for turn in assembly):
        return f"assembly: {assembly!r}"
    return work_fault(game["work"], trace)


def work_fault(work: dict | None, trace: Trace) -> str | None:
    if trace == "off" or work is None:
        return None if trace == "off" and work is None else f"work, with the trace {trace!r}"
    questions = work["questions"]
    if trace == "digest" or questions is None:
        return None if trace == "digest" and questions is None else f"work's questions, with the trace {trace!r}"
    if (len(questions), digest_of(questions)) != (work["asked"], work["digest"]):
        return "work's questions, which are not those of its count and digest"
    return None


def decoded(stdout: str, request: Request) -> Answer:
    """The answer to ``request``, all of it held against the contract before any
    of it is used: a ``ValueError`` names what differs."""
    answer = held("the answer", json.loads(stdout, object_pairs_hook=run.object_of), ANSWER)
    chunks = answer["chunks"]
    if list(map(len, chunks)) != list(map(games_of, request.chunks)):
        raise ValueError("the answer does not hold a game for each game of the request")
    for number, (deals, games) in enumerate(zip(request.chunks, chunks)):
        for index, game in enumerate(games):
            if fault := game_fault(game, request.tables, deals, index, request.trace):
                raise ValueError(f"chunk {number}, game {index}: {fault}")
    return Answer(chunks=[[Game(**{**game, "work": work_of(game["work"])}) for game in games] for games in chunks])


def work_of(said: dict | None) -> Work | None:
    if said is None:
        return None
    searches = said.get("searches")
    return Work(**{**said, "searches": searches and Searches(**searches)})
