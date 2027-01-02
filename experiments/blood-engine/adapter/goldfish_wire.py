"""The wire between the callers of Python's goldfish
(scripts/export_simulation_results.py, ``simulate_goldfish_game``) and the Blood
port of it (goldfish/): the request the binary reads on stdin and the answer it
writes on stdout, both JSON in UTF-8. The dataclasses here and those of
goldfish_tables.py are the contract; goldfish/wire.blood mirrors them, and
goldfish_schema.py holds every request and answer against them. The type of a
chunk's figures, and what is checked of them, is goldfish_figures.py's. The rules
of the encoding are wire.py's, but for the whole numbers' ranges, which are said
here; goldfish_tables.py adds two.

Whole numbers. Of ``tables``, a card's number and a game's ``turns`` and
``shuffles``: 0 to 2^31 - 1. A chunk's ``seed``: 0 to 2^63 - 1; its ``games``: 1
to 2^31 - 1. ``Work``'s ``digest``: 0 to 2^32 - 1; its counts: 0 to 2^63 - 1. A
number of a chunk's figures: 0 to 2^31 - 1, ``games`` and each of ``counts`` from 1.
``audit`` and an answer's ``chunk``: 0 to 2^31 - 1. None is written with a decimal
point or an exponent.

The request (``Request``)
- ``version`` is ``VERSION``. The binary refuses any other, whatever else the
  request holds, and says both numbers. ``VERSION`` goes up with a change after
  which the two sides would misread each other: another encoding, or another
  meaning of what is written the same. Version 2 came with other rules of the game:
  tables with more in them (goldfish_tables.py), a trace that says who is paid for and
  what limits a mana, other counters, and the mulligan's work apart from the game's
  (goldfish_trace.py). The binaries that read version 1 are ``goldfish_run.OF_VERSION_1``.
- ``trace``: "off"; "digest", the ``Work`` of each part of a game with no
  ``questions``; "full", with them.
- ``tables``: goldfish_tables.py. All chunks are games of the one deck. Its fields
  of which that file says ``LEFT_OUT`` are not there when they say nothing.
- ``answer``: "records" or "figures", what stdout holds ("The answer", below). Not
  there, it is "records", and the text "records" is taken as the same. The adapter
  leaves it out then. Any other value is refused, null too.
- ``audit``: of an answer of figures, the number of one chunk, its place in
  ``chunks`` from 0, whose records are sent as well. Not there when none is asked
  for, and never null. Off by default; where nothing else chooses the chunk,
  ``audit_of`` does: the run's first seed modulo its number of chunks.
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
- Exit 0: stdout holds one answer, of the kind that the request's ``answer`` says,
  an ``Answer`` or a ``FiguresAnswer``. stderr holds one line a chunk, in order,
  and nothing else: ``chunk INDEX loop_ns NANOSECONDS`` (both decimal, INDEX from
  0), the wall time of the chunk's games. What is made of them for the answer, a
  chunk's figures too, is after it.
- Exit 2: the request is refused. stdout is empty and stderr's last line is the
  message. Chunks are played in order, so the message is that of the first chunk
  with a fault, whatever is wrong with a later one. The timer lines of the chunks
  before it stand above the message; the chunk with the fault has none. Any other
  exit is a crash.
- Refused, beside what does not decode:
  - another ``version``;
  - with "answer" in the message: an ``answer`` that is not one of the two texts;
    "figures" with a ``trace`` other than "off";
  - with "audit" in the message: an ``audit`` that is no whole number, that is not a
    place in ``chunks``, or beside an answer of records.
    All of these are said before a chunk is played: stderr holds the message alone.
    Beside another fault found before play, such as tables that do not hold together
    or a deal that does not decode, either may be the one said; another ``version``
    is said before them all;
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
- Refused by the binaries of the catch-up's steps (``goldfish_run.STEPS``) and by none
  after them: a request with nothing wrong in it that needs a rule which the binary
  does not play yet (goldfish/unplayed.blood), but for one rule, how mana added is
  counted (README.md, The binaries of the catch-up's steps). Each message ends in
  ": this binary does not play that yet" and begins with one of these:
  - "deals: a mulligan", of ``Seeded`` and ``Orders``, until step 6. The one message
    with "deal" in it that tells of no fault in a deal;
  - "tables: top_tutors: a tutor for the next draw", of tables with one, until step 5;
  - "tables: limited_mana: mana for one kind of spell, in a pool", until step 4: of no
    tables, but of the first game in which such a mana would come into the pool.

The answer
No object of it holds a key twice, or one that is not named here; the order of an
object's keys says nothing.

The answer of records (``Answer``)
    {"version": 2, "chunks": [[GAME, ...], ...]}
One array a chunk, in the request's order, a GAME a game, in play order:
- ``shuffles``: the libraries that the game drew a hand from: 1 to 3, or 0 for a
  game of ``Dealt``;
- ``turns``: for each turn from 1, an array of the whole numbers that
  ``TURN_FIELDS`` names, in its order: what ``simulate_goldfish_game`` returns for
  the turn (``by_turn``), ``combat`` and ``cumulativeDamage`` among them, which are
  floats with whole values in Python;
- ``assembly``: for each of ``tables.assembly_lines``, the turn it was first
  assembled in, or null (``assembly_turn``);
- ``mulligan``: the ``Work`` (goldfish_trace.py) of the game's mulligan; null when
  ``trace`` is "off", and for a game of ``Dealt``, which has none;
- ``work``: null when ``trace`` is "off", else the ``Work`` of the game from after its
  mulligan, which is that of the same game of ``Dealt``.

The answer of figures (``FiguresAnswer``)
    {"version": 2, "chunks": [FIGURES, ...]}
or, of a request with ``audit``,
    {"version": 2, "chunks": [FIGURES, ...], "audit": {"chunk": INDEX, "games": [GAME, ...]}}
One FIGURES a chunk, in the request's order. What a chunk's games gave, game by game
summed up: which game gave what is not in it. T below is ``tables.turns``; an array
"by turn" has T members, turn 1's first, and is empty for a T of 0. FIGURES is an
object (goldfish_figures.py, ``Figures``) of these 14 keys and no other:
- ``games``: how many games the chunk has;
- ``lands``, ``ramp``, ``threats``, ``available_mana``, ``pressure``, ``combat``,
  ``cumulative_damage``: each by turn, a histogram of what one field of a record is
  on the turn in the chunk's games. These are the keys as they are written. The
  fields, by their names in ``TURN_FIELDS`` and in the same order, are ``lands``,
  ``ramp``, ``threats``, ``availableMana``, ``pressure``, ``combat`` and
  ``cumulativeDamage``:
      {"values": [0, 1, 4], "counts": [310, 300, 15]}
  ``values``: each value that some game has, once, rising; ``counts``: as long, for
  each of them the number of games that have it, 1 or more. The counts add up to
  ``games``;
- ``commander_cast``, ``first_threat``, ``meaningful_board``, ``lethal_proxy``,
  ``combo_lethal``: each by turn, the number of games whose record has a 1 in
  ``commanderCast``, ``firstThreat``, ``meaningfulBoard``, ``lethalProxy``,
  ``comboLethal``;
- ``assembled``: for each of ``tables.assembly_lines``, by turn, the number of games
  in which the line was first assembled in that turn or an earlier one.
Of a chunk of 3 games, two turns and one assembly line:
    {"games": 3, "lands": [{"values": [1], "counts": [3]}, {"values": [1, 2], "counts": [1, 2]}],
     ..., "commander_cast": [0, 2], ..., "assembled": [[0, 1]]}
``audit`` is there if and only if the request has it: ``chunk`` is the number that
the request gives, and ``games`` the records of that chunk's games, each a GAME as it
is in the answer to the same request with both ``answer`` and ``audit`` taken out (its
``work`` and ``mulligan`` null). It is one object, so that no second chunk's can be there.
"""

import json
from collections import Counter
from dataclasses import dataclass
from typing import Annotated, Literal

import run
import wire
from goldfish_figures import Figures, figures_fault, figures_from
from goldfish_schema import LEFT_OUT, Each, Keys, Whole, below, held, kind_of
from goldfish_tables import Tables, canonical, on_the_wire
from goldfish_trace import Searches, Work, digest_of

VERSION = 2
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
AnswerKind = Literal["records", "figures"]
SILENT = {"answer": "records", "audit": None}       # of a request, what is not written where it is this


@dataclass(frozen=True, kw_only=True)
class Request:
    version: Literal[VERSION] = VERSION
    trace: Trace
    tables: Tables
    answer: AnswerKind = SILENT["answer"]
    audit: int | None = SILENT["audit"]
    chunks: list[Deals]


# --- The answer ---


@dataclass(frozen=True, kw_only=True)
class Game:
    shuffles: Annotated[int, Whole(most=MOST_SHUFFLES)]
    turns: Annotated[list[list[int]], Each(list, Each(list, Whole(), least=len(TURN_FIELDS), most=len(TURN_FIELDS)))]
    assembly: Annotated[list[int | None], Each(list, kind_of(Annotated[int, Whole(least=1)] | None))]
    mulligan: Work | None
    work: Work | None


@dataclass(frozen=True, kw_only=True)
class Answer:
    version: Literal[VERSION] = VERSION
    chunks: list[list[Game]]


@dataclass(frozen=True, kw_only=True)
class Audit:
    chunk: int
    games: list[Game]


@dataclass(frozen=True, kw_only=True)
class FiguresAnswer:
    version: Literal[VERSION] = VERSION
    chunks: list[Figures]
    audit: Annotated[Audit | None, LEFT_OUT] = None


# What is declared above, as the kinds that ``held`` walks.
DEALS, REQUEST, ANSWER = kind_of(Deals), kind_of(Request), kind_of(Answer, on_wire=True)
FIGURES_ANSWER = kind_of(FiguresAnswer, on_wire=True)
# By whether the request asks for an audit: with it the key is there, and without it is not known.
FIGURES_ANSWERS = {True: Keys(FIGURES_ANSWER.keys | {"audit": kind_of(Audit, on_wire=True)}),
                   False: Keys({key: kind for key, kind in FIGURES_ANSWER.keys.items() if key != "audit"})}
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
    if request.answer == "figures" and request.trace != "off":
        raise ValueError(f"answer: figures, which hold no work, with the trace {request.trace!r}")
    if request.audit is not None and request.answer != "figures":
        raise ValueError(f"audit: of chunk {request.audit}, with the answer {request.answer!r}, which is all records")
    if request.audit is not None and request.audit >= len(request.chunks):
        raise ValueError(f"audit: {request.audit} is not a place in {len(request.chunks)} chunks")
    return request


def request_of(tables: Tables, chunks: list[Deals], trace: Trace = "off", answer: AnswerKind = SILENT["answer"],
               audit: int | None = SILENT["audit"]) -> Request:
    return sendable(Request(trace=trace, tables=tables, answer=answer, audit=audit, chunks=chunks))


def audit_of(first_seed: int, chunks: int) -> int:
    """Which chunk of a run to audit where nothing else chooses: the run's seeds do, so
    that the same run audits the same chunk, and a run off other seeds another."""
    return first_seed % chunks


def sent(request: Request) -> dict:
    """``request``, once it is ``sendable``, as ``wire.encode`` is to write it."""
    said = {**vars(sendable(request)), "tables": on_the_wire(request.tables)}
    return {key: each for key, each in said.items() if key not in SILENT or each != SILENT[key]}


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
    if isinstance(deals, Dealt) and game["mulligan"] is not None:
        return "mulligan: of a game that is dealt from after it"
    return (None if isinstance(deals, Dealt) else work_fault("mulligan", game["mulligan"], trace)) or work_fault(
        "work", game["work"], trace)


def work_fault(part: str, work: dict | None, trace: Trace) -> str | None:
    if trace == "off" or work is None:
        return None if trace == "off" and work is None else f"{part}, with the trace {trace!r}"
    questions = work["questions"]
    if trace == "digest" or questions is None:
        return None if trace == "digest" and questions is None else f"{part}'s questions, with the trace {trace!r}"
    if (len(questions), digest_of(questions)) != (work["asked"], work["digest"]):
        return f"{part}'s questions, which are not those of its count and digest"
    return None


def decoded(stdout: str, request: Request) -> Answer | FiguresAnswer:
    """The answer to ``request``, of the kind that it asks for, held against the
    contract before any of it is used: a ``ValueError`` names what differs. Of
    records that is every game; of figures, each chunk's sums (``figures_fault``) and
    the games of an audited chunk. That those figures are of those games is
    ``goldfish_merge.check_audit``'s."""
    said = json.loads(stdout, object_pairs_hook=run.object_of)
    if request.answer == "figures":
        return figures_decoded(said, request)
    chunks = held("the answer", said, ANSWER)["chunks"]
    if list(map(len, chunks)) != list(map(games_of, request.chunks)):
        raise ValueError("the answer does not hold a game for each game of the request")
    return Answer(chunks=[games_held(number, games, request) for number, games in enumerate(chunks)])


def games_held(number: int, games: list[dict], request: Request) -> list[Game]:
    """The games of the request's chunk ``number``, each once it can be one."""
    for index, game in enumerate(games):
        if fault := game_fault(game, request.tables, request.chunks[number], index, request.trace):
            raise ValueError(f"chunk {number}, game {index}: {fault}")
    return [Game(**{**game, **{part: work_of(game[part]) for part in ("mulligan", "work")}}) for game in games]


def figures_decoded(said, request: Request) -> FiguresAnswer:
    held("the answer", said, FIGURES_ANSWERS[request.audit is not None])
    if len(said["chunks"]) != len(request.chunks):
        raise ValueError(f"the answer: the figures of {len(said['chunks'])} chunks, not of {len(request.chunks)}")
    chunks = list(map(figures_from, said["chunks"]))
    for number, (figures, deals) in enumerate(zip(chunks, request.chunks)):
        if fault := figures_fault(figures, request.tables, games_of(deals)):
            raise ValueError(f"chunk {number}: {fault}")
    if request.audit is None:
        return FiguresAnswer(chunks=chunks)
    number, games = said["audit"]["chunk"], said["audit"]["games"]
    if number != request.audit:
        raise ValueError(f"audit: the records of chunk {number}, not of chunk {request.audit}")
    if len(games) != games_of(request.chunks[number]):
        raise ValueError(f"audit: {len(games)} games, not the {games_of(request.chunks[number])} of chunk {number}")
    return FiguresAnswer(chunks=chunks, audit=Audit(chunk=number, games=games_held(number, games, request)))


def work_of(said: dict | None) -> Work | None:
    return said and Work(**{**said, "searches": Searches(**said["searches"])})
