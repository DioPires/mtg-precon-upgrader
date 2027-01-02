#!/usr/bin/env python3
"""The wire between the Python mana engine's callers and the Blood port of it
(engine/): the request the binary reads on stdin and the response it writes on
stdout, both JSON in UTF-8. The dataclasses below are the contract;
engine/wire.blood mirrors them.

    uv run python experiments/blood-engine/adapter/wire.py --deck ID --chunk N --games G --mode per_game|chunk [--seeded]

prints one request: the exporter's chunk N at G games, with the deals Python's
own run of it makes, or with its seed.

Rules of the encoding
- One dataclass is one JSON object: its fields are the keys, all of them always
  written, no other key ever. The binary refuses an unknown key, and a missing
  one unless its type admits null (Blood's derived decoder reads that as null).
- No meaning hangs on the order of an object's keys. What has an order is an
  array: ``lands``, ``rocks``, ``searches``, ``creatures`` and ``figures`` are
  arrays of objects with a ``name``, in the declaration's order, no name twice.
  ``payoffs``, ``goes``, ``decklist``, ``chunks`` and ``orders`` are in order
  too. ``cards`` is in the decklist's order of first copies; nothing reads it.
- ``str | None`` is a text or null; ``int`` a whole number from 0 to 2^63 - 1,
  but ``Land.rank``, which may be negative; ``float`` a number with a decimal
  point.
- ``Entry`` and ``Deals`` are tagged objects: the key ``kind`` names the
  variant, the other keys are that variant's fields.
- A field of the engine's declaration that is not here is at its default: the
  adapter refuses any other value, since the port does not play it. So each
  rock is a mulligan source, stays and enters untapped, and each creature is a
  castable spell and no mulligan source.

The binary's side
- Exit 0: stdout holds one ``Response``. stderr holds one line a chunk, in
  order, and nothing else: ``chunk INDEX loop_ns NANOSECONDS`` (both decimal,
  INDEX from 0), the wall time of what Python's ``run_simulation`` does for the
  chunk: the land and type line checks, the cost cache and the games. Since
  ``threads`` those checks and the tables made from the card data are made once
  for the request, before its first chunk, and are in no chunk's time.
- Exit 2: the request is refused. stdout is empty and stderr's last line is the
  message; before it stand the lines of the chunks played before the refusal.
  Any other exit is a crash, 101 a program that stopped itself (an index out of
  bounds, a number too large): stdout is empty then too.
- ``BLOOD_THREADS`` in the environment, since ``threads`` (a binary before it
  does not read it): on how many threads the chunks are played, each chunk on
  one: a whole number from 1 to 64 in decimal digits, no sign, blank or leading
  zero; not set, 1. Any other value is refused (exit 2), once stdin is read and
  before the request is.
- On several threads stdout is, byte for byte, what it is on one, and so are the
  chunks that have a line on stderr, their order, the message and the exit, but
  for the last case below. Every chunk is played, and nothing is written before
  the last has ended. Then come the lines, those of the chunks before the lowest
  one that is refused and none after it, though it was played; and that chunk's
  message, whichever was refused first. The chunks' times overlap: their sum is
  no time that passed. A program that stops itself leaves no chunk's line, where
  on one thread those of the chunks before stand; and it stops (101) even where
  an earlier chunk is refused, where on one thread it is never reached (2).
- Refused, beside what does not decode (the message names the field): a name
  twice in a table or in ``cards`` (the message holds the name); and, with
  "deal" in the message, a deal that is not a permutation of the decklist's
  positions (one out of range or twice, a length that differs), a game that
  finds no deal left, and deals left once a chunk's games are played.
- Refused by a binary that holds cards as numbers (``engine-1b/``; Python and
  stage 1 play it): a decklist of more than 256 different names.
- Refused since ``records`` (Python and the binaries listed before it play it):
  a decklist whose cards make more than 65,535 mana together, every copy
  counted.
- Both are told at the start of each run of the simulation, before its first
  game: one run a chunk in the mode "chunk", of no games too, and one a game in
  "per_game". So the timer lines of chunks of no games in "per_game" that stand
  before the first game come first, and a request in "per_game" that plays no
  game is not refused. Of several faults found there the first in this order is
  named: a land with no entry, a card with no type line (both below), too many
  names, too much mana.
- Refused since ``payment`` (the binaries listed before it play it), as Python's
  declaration refuses it, or the adapter, before anything is played: ``colours`` that
  are none, twice there or not in the order WUBRG; a ``makes`` that holds no
  mana, or a word that is not "C" or some of the deck's colours, none twice; a
  land of more than one mana; a declared cost that is not symbols alone, has
  two halves or {X}, or holds a hybrid symbol of no colour of the deck; and a
  figure named as a key that every record of the deck has.
- Refused as Python refuses them, with its message or one that holds the same
  card name or ``{symbol}``: a land with no entry in ``lands``, before the
  chunk's first game (``ManaEngine.land``); a decklist card that ``cards``
  lacks, or whose type line, or whose back face's, is null or has no front half
  (``type_line_fault``: "NAME: no type line in the card data"); a symbol that is
  not priced (``parse_mana_cost``) and a mana card with no cost
  (``printed_cost``), once a game reads it.

The response
    {"chunks": [[RECORD, ...], ...]}
One array a chunk, in the request's order: a record for each game in the mode
"per_game", one record for the chunk in the mode "chunk". RECORD is what
``new_record`` (scripts/mana_engine_lib.py) makes for the deck, under the same
keys: ``mana_by_turn``, ``X_by_turn`` and ``zero_X_by_turn`` for each colour X
of the deck in small letters, ``hand_land_counts``, ``mulligan_attempts``,
``commander_castable_turn``, ``commander_by_turn``, ``castable_spell_by_turn``,
``curve_out_games``, ``tapped_land_turns``, and each figure's name.
- A mapping by turn is an object whose keys are the turns as decimal texts, all
  of them always written: "1" to "10" ("1" and "2" in ``tapped_land_turns``).
  Its values are arrays of whole numbers, one a game, in ``mana_by_turn`` and
  ``X_by_turn``, and whole numbers in the rest.
- ``hand_land_counts`` and ``mulligan_attempts`` are Counters: an object whose
  keys are the numbers counted, as decimal texts, and only those counted once
  or more ({"0": 1} for one game that took no mulligan).
- ``commander_castable_turn`` is an array of turns; empty for a game in which
  the commander was never payable.
"""

import argparse
import json
import sys
from collections.abc import Iterable, Mapping
from dataclasses import MISSING, dataclass, fields
from pathlib import Path
from typing import Literal, get_args

PROJECT_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import mana_engine_lib as engine_lib

DECK_IDS = ("anvil-chorus", "zada-hedron-grinder", "broodfire-hatchery")
Mode = Literal["per_game", "chunk"]


# --- The declaration ---


@dataclass(frozen=True, kw_only=True)
class Untapped:
    kind: Literal["untapped"] = "untapped"


@dataclass(frozen=True, kw_only=True)
class Tapped:
    kind: Literal["tapped"] = "tapped"


@dataclass(frozen=True, kw_only=True)
class NeedsLand:
    kind: Literal["needs_land"] = "needs_land"
    types: str                  # land types, one blank between two
    count: int


@dataclass(frozen=True, kw_only=True)
class NeedsOtherLands:
    kind: Literal["needs_other_lands"] = "needs_other_lands"
    count: int


@dataclass(frozen=True, kw_only=True)
class AtMostOtherLands:
    kind: Literal["at_most_other_lands"] = "at_most_other_lands"
    count: int


Entry = Untapped | Tapped | NeedsLand | NeedsOtherLands | AtMostOtherLands


@dataclass(frozen=True, kw_only=True)
class Land:
    name: str
    makes: str                  # one mana, a word: "W", "RGW", "C"
    rank: int
    entry: Entry
    types: str                  # "" for none
    castable: bool


@dataclass(frozen=True, kw_only=True)
class Rock:
    name: str
    cost: str                   # "{2}"
    makes: str                  # a word a mana: "C C"


@dataclass(frozen=True, kw_only=True)
class LandSearch:
    name: str
    finds: str                  # land types, one blank between two
    goes: list[Literal["tapped", "battlefield", "hand", "wait"]]    # the engine's Goes, by member name


@dataclass(frozen=True, kw_only=True)
class Creature:
    name: str
    makes: str


@dataclass(frozen=True, kw_only=True)
class Rules:
    most_lands: int
    searches_a_turn: int
    searches_are_spells: bool


@dataclass(frozen=True, kw_only=True)
class PayoffsCast:
    name: str                   # the record's key
    least: int


@dataclass(frozen=True, kw_only=True)
class ManaDeck:
    deck_id: str
    colours: str                # in the order WUBRG
    commander_cost: str
    rules: Rules
    lands: list[Land]
    rocks: list[Rock]
    searches: list[LandSearch]
    creatures: list[Creature]
    casts_commander: bool
    payoffs: tuple[str, ...]
    figures: list[PayoffsCast]


# --- The card data and the deals ---


@dataclass(frozen=True, kw_only=True)
class BackFace:
    type_line: str | None


@dataclass(frozen=True, kw_only=True)
class Card:
    """One name's entry in the card data. Null is a key the entry lacks. A
    decklist name the card data lacks has no ``Card``."""
    name: str
    type_line: str | None
    mana_cost: str | None
    cmc: float | None           # null counts as 0
    oracle_text: str | None
    colors: list[str] | None
    layout: str | None
    back_face: BackFace | None


@dataclass(frozen=True, kw_only=True)
class Given:
    """The chunk's libraries as shuffled, one a deal, the redeals of a mulligan
    among them, in the order dealt. Each is a permutation of the decklist's
    positions (from 0); the last is the library's top, drawn first."""
    kind: Literal["given"] = "given"
    orders: list[list[int]]


@dataclass(frozen=True, kw_only=True)
class Seeded:
    """The binary shuffles by its own generator, seeded once for the chunk."""
    kind: Literal["seeded"] = "seeded"
    seed: int


Deals = Given | Seeded


@dataclass(frozen=True, kw_only=True)
class Chunk:
    games: int
    deals: Deals


@dataclass(frozen=True, kw_only=True)
class Request:
    mode: Mode
    deck: ManaDeck
    cards: list[Card]
    decklist: list[str]         # every copy
    chunks: list[Chunk]


@dataclass(frozen=True, kw_only=True)
class Response:
    chunks: list[list[dict]]


# --- Building a request ---

ENTRIES = {engine_lib.Untapped: Untapped, engine_lib.Tapped: Tapped, engine_lib.NeedsLand: NeedsLand,
           engine_lib.NeedsOtherLands: NeedsOtherLands, engine_lib.AtMostOtherLands: AtMostOtherLands}


def carried(where: str, value, engine_type: type, wire_type: type) -> dict:
    """The fields of an engine's ``value`` that ``wire_type`` has; refused when
    it is of another type or any other field is not at its default."""
    if type(value) is not engine_type:
        raise ValueError(f"{where}: {value} is not played by the port")
    names = {each.name for each in fields(wire_type)}
    found = {}
    for each in fields(value):
        held = getattr(value, each.name)
        if each.name in names:
            found[each.name] = held
        elif held != (each.default if each.default_factory is MISSING else each.default_factory()):
            raise ValueError(f"{where}: {each.name}={held!r} is not played by the port")
    return found


def entry_of(name: str, entry) -> Entry:
    if type(entry) not in ENTRIES:
        raise ValueError(f"{name}: {entry} is not played by the port")
    return ENTRIES[type(entry)](**vars(entry))


def land_of(name: str, land) -> Land:
    found = carried(name, land, engine_lib.Land, Land)
    if not isinstance(land.makes, str) or len(land.makes.split()) != 1:     # one mana: a word
        raise ValueError(f"{name}: makes={land.makes!r} is not played by the port")
    return Land(name=name, **{**found, "entry": entry_of(name, land.entry)})


def search_of(name: str, search) -> LandSearch:
    found = carried(name, search, engine_lib.LandSearch, LandSearch)
    return LandSearch(name=name, **{**found, "goes": [goes.name.lower() for goes in search.goes]})


def deck_of(deck: engine_lib.ManaDeck) -> ManaDeck:
    if deck.deck_id not in DECK_IDS:
        raise ValueError(f"{deck.deck_id}: the port plays {', '.join(DECK_IDS)} and no other deck")
    found = carried(deck.deck_id, deck, engine_lib.ManaDeck, ManaDeck)
    return ManaDeck(**{
        **found,
        "rules": Rules(**vars(deck.rules)),
        "lands": [land_of(*item) for item in deck.lands.items()],
        "rocks": [Rock(name=name, **carried(name, rock, engine_lib.Rock, Rock)) for name, rock in deck.rocks.items()],
        "searches": [search_of(*item) for item in deck.searches.items()],
        "creatures": [Creature(name=name, **carried(name, creature, engine_lib.Creature, Creature))
                      for name, creature in deck.creatures.items()],
        "figures": [PayoffsCast(name=key, **carried(key, figure, engine_lib.PayoffsCast, PayoffsCast))
                    for key, figure in deck.figures.items()]})


def card_of(name: str, entry: Mapping) -> Card:
    """The entry's values as they stand, a whole ``cmc`` as a float; one of a
    type that ``Card`` does not have is the binary's to refuse. A null that the
    engine does not read as a missing key cannot be carried."""
    for key in ("cmc", "colors", "back_face"):
        if key in entry and entry[key] is None:
            raise ValueError(f"{name}: {key} is null in the card data, which the engine does not read as missing")
    cmc, back = entry.get("cmc"), entry.get("back_face")
    return Card(name=name, type_line=entry.get("type_line"), mana_cost=entry.get("mana_cost"),
                cmc=float(cmc) if type(cmc) is int else cmc, oracle_text=entry.get("oracle_text"),
                colors=entry.get("colors"), layout=entry.get("layout"),
                back_face=None if back is None else BackFace(type_line=back.get("type_line")))


def given(decklist: list[str], libraries: Iterable[list[str]]) -> Given:
    """The deals of ``libraries``, the names in each as shuffled. Copies of a
    card are alike: they take its positions in order."""
    positions: dict[str, list[int]] = {}
    for position, name in enumerate(decklist):
        positions.setdefault(name, []).append(position)
    dealt, orders = sorted(decklist), []
    for library in libraries:
        if sorted(library) != dealt:
            raise ValueError("a recorded library does not hold the decklist's cards")
        left = {name: iter(copies) for name, copies in positions.items()}
        orders.append([next(left[name]) for name in library])
    return Given(orders=orders)


def build_request(engine: engine_lib.ManaEngine, decklist: list[str], metadata: Mapping, chunks: list[Chunk],
                  mode: Mode) -> Request:
    return Request(mode=mode, deck=deck_of(engine.deck),
                   cards=[card_of(name, metadata[name]) for name in dict.fromkeys(decklist) if name in metadata],
                   decklist=decklist, chunks=chunks)


def encode(request: Request) -> str:
    return json.dumps(request, default=vars, ensure_ascii=False, separators=(",", ":"))


def main():
    parser = argparse.ArgumentParser(description="Print one wire request for a chunk of the exporter's run")
    parser.add_argument("--deck", required=True, choices=DECK_IDS)
    parser.add_argument("--chunk", required=True, type=int, metavar="N", help="The chunk's index: its seed")
    parser.add_argument("--games", required=True, type=engine_lib.games_argument, metavar="G", help="Its games")
    parser.add_argument("--mode", required=True, choices=get_args(Mode))
    parser.add_argument("--seeded", action="store_true", help="Send the seed, not the deals of Python's run")
    args = parser.parse_args()

    import run
    if not 0 <= args.chunk < run.exporter.MANA_SIM_CHUNKS:
        parser.error(f"argument --chunk: the exporter's chunks are 0 to {run.exporter.MANA_SIM_CHUNKS - 1}, "
                     f"not {args.chunk}")
    engine, decklist, metadata = run.load(args.deck)
    seed = run.exporter.MANA_SIM_SEED + args.chunk
    if args.seeded:
        deals = Seeded(seed=seed)
    else:
        _, libraries = run.play_one_at_a_time(engine, seed, decklist, metadata, args.games)
        deals = given(decklist, libraries)
    print(encode(build_request(engine, decklist, metadata, [Chunk(games=args.games, deals=deals)], args.mode)))


if __name__ == "__main__":
    main()
