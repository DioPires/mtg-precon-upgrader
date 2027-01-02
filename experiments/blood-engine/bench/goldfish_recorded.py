#!/usr/bin/env python3
"""The export's 10,000 games of each deck as the exporter's Python plays them, recorded for
the steps of the catch-up that hold a binary to them (roadmap.md): each game in both kinds of
deal, the libraries of its shuffles (``Orders``) and from after its mulligan (``Dealt``), with
its record, and the questions and the counts of work of each of its two parts.

    uv run python experiments/blood-engine/bench/goldfish_recorded.py [--against FILE] --json OUT

What is kept is no game: the libraries of 10,000 games are some 3.5 MB a deck, and Python gives
a game again from its seed. OUT holds, for each deck as it is and for each that has a tutor for
the next draw without it (``goldfish_reference.without_top_tutors``, the rule that steps 3 and 4
are held to), and for each of the export's 16 chunks, the sha256 of each of the parts of its
games (``PARTS``): who plays a chunk again knows by them that it is the one recorded. Then the
sums of the counts of work, and how many games show each field of a record.

``limited``, of a deck with mana for one kind of spell: the games, by chunk and by their place in
it, in which a mana of such a card is in a pool after the mulligan, and those in which one is in
a pool of the mulligan. In no other game of ``Dealt`` is there a difference between a port that
knows that mana and one that does not, so step 3 is held to all but the first.

With --against all that is kept of a deck is held to FILE, an earlier run's: each of its
chunks, and the sums. The first that differs stops the run. What FILE holds is looked at before
a game is played (``kept``): a file that has not every deck, by each of its rules and with each
of its chunks, in the order that they are played in, is refused.
"""

import argparse
import json
import multiprocessing
import os
import sys
from collections import Counter
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict, replace
from pathlib import Path
from typing import NamedTuple
from unittest.mock import patch

import compare
import python_baseline

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "adapter"))

import goldfish_parity
import goldfish_reference
import run
from goldfish_schema import ByName, Each, Keys, Only, OneOf, Refused, Text, Unread, Whole, held
from goldfish_trace import Work
from goldfish_wire import Dealt, Game, Orders, Seeded, Trace

RULES = AS_IT_IS, WITHOUT_TUTORS = "as it is", "without top tutors"


class Recorded(NamedTuple):
    """A chunk of the export's games."""
    orders: Orders
    dealt: Dealt
    games: list[Game]
    limited: list[bool]             # by game, whether a mana for one kind of spell is ever in its pool
    limited_mulligan: list[bool]    # and in one of its mulligan's


# What a chunk is told by: each has to be as recorded.
PARTS = {
    "orders": lambda chunk: chunk.orders.games,
    "dealt": lambda chunk: list(map(asdict, chunk.dealt.games)),
    "records": lambda chunk: [asdict(replace(game, mulligan=None, work=None)) for game in chunk.games],
    "mulligans": lambda chunk: [asdict(game.mulligan) for game in chunk.games],
    "works": lambda chunk: [asdict(game.work) for game in chunk.games],
}


# What a run keeps, which FILE is held to.
COUNTS, GAMES_OF_A_CHUNK = ByName(Whole()), Each(list, Whole(), once=True)
DECK = Keys({
    "deck": OneOf(tuple(map(Only, goldfish_reference.DECKS))), "rules": OneOf(tuple(map(Only, RULES))),
    "games": Whole(), "work": Keys({"mulligan": COUNTS, "work": COUNTS}), "games_not_zero": COUNTS,
    "chunks": Each(list, Keys({"seed": Whole(), "games": Whole(), **dict.fromkeys(PARTS, Text(ascii=True, least=64)),
                               **dict.fromkeys(("limited", "limited_mulligan"), GAMES_OF_A_CHUNK)}),
                   *[goldfish_reference.exporter.GOLDFISH_CHUNKS] * 2)})


def kept(path: Path, asked: list[tuple[str, str]]) -> list[dict]:
    """The decks of an earlier run's file, once they are those that are ``asked`` for and nothing of them is missing."""
    facts = Unread("the run's own")
    try:
        decks = held(str(path), json.loads(path.read_text(), object_pairs_hook=run.object_of), Keys({
            **dict.fromkeys(("command", "started", "loadavg_before", "python", "exporter_sha1", "ended",
                             "loadavg_after"), facts), "decks": Each(list, DECK, *[len(asked)] * 2)}))["decks"]
    except Refused as refusal:
        sys.exit(str(refusal))
    except ValueError as fault:         # no JSON, or an object with a key twice, of which json keeps the last
        sys.exit(f"{path}: {fault}")
    if [(deck["deck"], deck["rules"]) for deck in decks] != asked:
        sys.exit(f"{path}: the decks and rules are not those that are played, in their order: {asked}")
    return decks


@contextmanager
def limited_mana() -> Iterator[list[dict[str, bool]]]:
    """By game that Python plays meanwhile, whether a mana for one kind of spell is in a pool as it is read from the
    board, the one way for such a mana to be in one: after the mulligan ("work") and in it ("mulligan")."""
    exporter, games = goldfish_reference.exporter, []
    refresh, mulligan = exporter.refresh_pool, exporter.commander_mulligan_goldfish
    now = ["mulligan"]

    def refreshed(pool, *args):
        found = refresh(pool, *args)
        games[-1][now[0]] |= any(getattr(mana, "limit", None) is not None for mana in found.sources)
        return found

    def dealt(*args):
        games.append({"mulligan": False, "work": False})
        now[0] = "mulligan"
        try:
            return mulligan(*args)
        finally:
            now[0] = "work"
    with (patch.object(exporter, "refresh_pool", refreshed),
          patch.object(exporter, "commander_mulligan_goldfish", dealt)):
        yield games


def deck_of(deck_id: str, rules: str) -> goldfish_reference.Deck:
    if rules not in RULES:
        raise ValueError(f"{rules!r}: no rules that are recorded, which are {', '.join(RULES)}")
    deck = goldfish_reference.load(deck_id)
    return deck if rules == AS_IT_IS else goldfish_reference.without_top_tutors(deck)


def recorded(deck: goldfish_reference.Deck, chunk: Seeded, trace: Trace = "digest") -> Recorded:
    with limited_mana() as limited, goldfish_parity.starts_of(deck) as starts:
        games, orders = goldfish_reference.play(deck, chunk, trace)
    return Recorded(orders, Dealt(games=starts), games, [game["work"] for game in limited],
                    [game["mulligan"] for game in limited])


def told(chunk: Recorded) -> dict[str, str]:
    """What tells this chunk from another."""
    return {part: python_baseline.fingerprint(of(chunk)) for part, of in PARTS.items()}


def counts_of(works: list[Work]) -> dict[str, int]:
    found = Counter()
    for work in works:
        found.update({key: count for key, count in {**asdict(work), **asdict(work.searches)}.items()
                      if key not in ("digest", "questions", "searches")})
    return dict(found)


def play(asked: tuple[str, str, Seeded]) -> dict:
    deck_id, rules, seeded = asked
    chunk = recorded(deck_of(deck_id, rules), seeded)
    return {"seed": seeded.seed, "games": seeded.games, **told(chunk),
            "limited": [number for number, there in enumerate(chunk.limited) if there],
            "limited_mulligan": [number for number, there in enumerate(chunk.limited_mulligan) if there],
            "work": {part: counts_of([getattr(game, part) for game in chunk.games]) for part in ("mulligan", "work")},
            "games_not_zero": goldfish_parity.shown(chunk.games)}


def differs(found: dict, before: dict) -> str | None:
    """The first part of a chunk, or of a deck's entry, that is not as in an earlier run, of those that both have."""
    return next((key for key in before if found[key] != before[key]), None)


def summed(deck_id: str, rules: str, chunks: list[dict]) -> dict:
    """A deck's entry, off its chunks."""
    def total(counts: list[dict]) -> dict:
        found = Counter()
        for each in counts:
            found.update(each)          # which adds, and keeps what is 0
        return dict(found)
    return {"deck": deck_id, "rules": rules, "games": sum(chunk["games"] for chunk in chunks),
            "work": {part: total([chunk["work"][part] for chunk in chunks]) for part in ("mulligan", "work")},
            "games_not_zero": total([chunk["games_not_zero"] for chunk in chunks]),
            "chunks": [{key: value for key, value in chunk.items() if key not in ("games_not_zero", "work")}
                       for chunk in chunks]}


def show(deck: dict) -> None:
    limited, in_mulligans = (sum(len(chunk[key]) for chunk in deck["chunks"])
                             for key in ("limited", "limited_mulligan"))
    print(f"{deck['deck']}, {deck['rules']}: {deck['games']} games; with a mana for one kind of spell in a pool "
          f"after the mulligan {limited}, in one of the mulligan {in_mulligans}")
    for part, counts in deck["work"].items():
        print(f"  {part}, a game:", ", ".join(f"{key} {count / deck['games']:.4g}" for key, count in counts.items()
                                              if count), "; the other counters 0")
    print("  not 0 in so many games:", ", ".join(f"{key} {count}" for key, count in deck["games_not_zero"].items()),
          flush=True)


def asked_for() -> list[tuple[str, str]]:
    """Each deck as it is, and without its tutors for the next draw where it has any."""
    return [(deck_id, rules) for deck_id in goldfish_reference.DECKS for rules in (AS_IT_IS, WITHOUT_TUTORS)
            if rules == AS_IT_IS or goldfish_reference.load(deck_id).context["topTutors"]]


def main():
    exporter = goldfish_reference.exporter
    parser = argparse.ArgumentParser(description="Record the export's games for the catch-up")
    parser.add_argument("--against", type=Path, metavar="FILE", help="An earlier run's file, which this is held to")
    parser.add_argument("--json", type=Path, required=True, metavar="OUT",
                        help="Write what tells them to this new file")
    args = parser.parse_args()
    asked = asked_for()
    before = args.against and kept(args.against, asked)
    with python_baseline.results_file(parser, args.json) as write, multiprocessing.Pool(
            min(exporter.GOLDFISH_CHUNKS, os.cpu_count() or 4)) as pool:
        report = {"command": " ".join(["python", *sys.argv]), "started": compare.timestamp(),
                  "loadavg_before": os.getloadavg(), "python": sys.version,
                  "exporter_sha1": run.sha1(Path(exporter.__file__).read_bytes()), "decks": []}
        for number, (deck_id, rules) in enumerate(asked):
            chunks = []
            seeded = goldfish_reference.export_chunks(exporter.GOLDFISH_GAMES)
            for place, chunk in enumerate(pool.imap(play, [(deck_id, rules, each) for each in seeded])):
                if before and (part := differs(chunk, before[number]["chunks"][place])):
                    sys.exit(f"{deck_id}, {rules}, seed {chunk['seed']}: {part}, not as in {args.against}")
                chunks.append(chunk)
            deck = summed(deck_id, rules, chunks)
            if before and (part := differs(deck, before[number])):
                sys.exit(f"{deck_id}, {rules}: {part}, not as in {args.against}")
            report["decks"].append(deck)
            show(report["decks"][-1])
        report |= {"ended": compare.timestamp(), "loadavg_after": os.getloadavg()}
        write(report)
        if before:
            print(f"every chunk and every sum is as in {args.against.name}")


if __name__ == "__main__":
    main()
