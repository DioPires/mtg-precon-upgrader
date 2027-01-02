#!/usr/bin/env python3
"""The binary of the catch-up's step 3 against Python, game by game (roadmap.md): the export's
games, each dealt from after Python's mulligan, by the exporter without the tutors for the next
draw (``goldfish_reference.without_top_tutors``).

    uv run python experiments/blood-engine/bench/goldfish_step3.py [--games N] [--against FILE] [LABEL]

Of anvil-chorus and broodfire-hatchery every game; of zada-hedron-grinder those in which no mana
for one kind of spell comes into the pool after the mulligan, and of each of the others that the
binary refuses it, asked for alone, and gives no answer. Which those are is said by FILE, a run
of goldfish_recorded.py, game by game: Python has to find the same ones as it plays the chunk, and
so has the binary. Of a game that is played: its record, the number and the digest of its
questions, and every count of work, each equal to Python's; but the tries of a search for a payment
(``match``), which may be fewer than those of Python with nothing remembered
(``goldfish_run.as_counted_by``). The first chunk in which one is not stops the run.

FILE has to hold the export's own chunks, each by its seed and its number of games, and no limited
game past a chunk's last (``told_by``). Each chunk is held to it before the binary sees it: by its
seed and its games with a mana for one kind of spell, those after the mulligan and those in it; and
by the five hashes of its parts where it is played whole, since a hash is of all its games. Of the
10,000 games each chunk is whole. Fewer are spread over the 16 chunks as the export spreads its own
(``export_chunks``), so 9,999 are fifteen whole chunks and the first 624 games of the last, and 700
the first 44 games of twelve chunks and the first 43 of four. Where the beginning of a chunk is
played, no hash is compared: its games are held to those alone that Python plays in the same run.
Each deck's line says how many chunks there were of each.
"""

import argparse
import multiprocessing
import os
import sys
from pathlib import Path
from typing import NamedTuple

import compare
import goldfish_recorded
import goldfish_reference
import goldfish_run
import run
from goldfish_tables import tables_of
from goldfish_wire import Dealt, Game, Request, Seeded, sent

RECORD = Path(__file__).resolve().parent / "results" / "goldfish_recorded_catchup_run1.json"

# A game with what the step leaves out is refused, and says so.
LEFT_OUT = "tables: limited_mana: mana for one kind of spell, in a pool: this binary does not play that yet"

# The games with such a mana, as the record and ``goldfish_recorded.Recorded`` name them: after the mulligan, and in it.
LIMITED = "limited", "limited_mulligan"


class Held(NamedTuple):
    """Of a chunk, or of a deck's chunks together."""
    played: int         # games equal to Python's
    refused: int
    python: int         # tries
    blood: int
    fewer: int          # games with fewer tries than Python's
    whole: int          # chunks held to the record's five hashes
    begun: int          # chunks of which the beginning alone was played, which no hash tells

    def plus(self, other: "Held") -> "Held":
        return Held(*map(sum, zip(self, other)))


def rules_of(deck_id: str) -> str:
    """The rules that the deck is played by here: as it is, where it has no tutor for the next draw."""
    tutors = goldfish_reference.load(deck_id).context["topTutors"]
    return goldfish_recorded.WITHOUT_TUTORS if tutors else goldfish_recorded.AS_IT_IS


def request_of(deck: goldfish_reference.Deck, starts: list, trace: str = "digest") -> Request:
    return Request(trace=trace, tables=tables_of(deck.decklist, deck.context, deck.threshold),
                   chunks=[Dealt(games=starts)])


def told_by(path: Path) -> dict[tuple[str, str], list[dict]]:
    """What a run of goldfish_recorded.py tells of each deck's chunks, by the deck and its rules, once they are those
    of the export. Were one shorter, a whole chunk of it would pass for the beginning of another."""
    decks, export = goldfish_recorded.kept(path, goldfish_recorded.asked_for()), goldfish_reference.export_chunks()
    for deck in decks:
        for number, (chunk, seeded) in enumerate(zip(deck["chunks"], export, strict=True)):
            where = f"{path}: {deck['deck']}, {deck['rules']}, chunk {number}"
            if (chunk["seed"], chunk["games"]) != (seeded.seed, seeded.games):
                sys.exit(f"{where}: {chunk['games']} games of seed {chunk['seed']}, where the export plays "
                         f"{seeded.games} of seed {seeded.seed}")
            for part in LIMITED:
                if past := [game for game in chunk[part] if game >= seeded.games]:
                    sys.exit(f"{where}: {part}: there is no game {past[0]}")
    return {(deck["deck"], deck["rules"]): deck["chunks"] for deck in decks}


def difference(python: list[Game], blood: list[Game], places: list[int]) -> str | None:
    """The first game that is not Python's, by its place in the chunk, or None. ``places``: each game's."""
    for place, ours, theirs in zip(places, goldfish_run.as_counted_by(python, blood), blood, strict=True):
        if ours != theirs:
            return f"game {place}: Python's {ours}\nthe binary's {theirs}"
    return None


def is_refused(binary: Path, request: Request) -> bool:
    """Whether the binary refuses it as what the step leaves out. False where it answers."""
    done = run.started(binary, sent(request))
    if done.returncode == 0:
        return False
    if (done.returncode, done.stdout, done.stderr.splitlines()[-1:]) != (run.REFUSED, "", [LEFT_OUT]):
        raise run.BloodError(done.returncode, done.stderr)
    return True


def held(binary: Path, deck_id: str, chunk: Seeded, told: dict) -> Held:
    """The chunk played by both, or a ValueError that says where they differ. ``told``: what the record tells of it,
    or of a longer one that begins as it does."""
    where = f"{deck_id}, seed {chunk.seed}"
    deck = goldfish_recorded.deck_of(deck_id, rules_of(deck_id))
    recorded = goldfish_recorded.recorded(deck, chunk)
    limits = {part: [place for place, there in enumerate(getattr(recorded, part)) if there] for part in LIMITED}
    limited, found = limits["limited"], {"seed": chunk.seed, **limits}
    begun = chunk.games < told["games"]     # the beginning of a longer one, whose hashes are of all its games
    if begun:
        told = told | {part: [place for place in told[part] if place < chunk.games] for part in LIMITED}
    else:
        found |= {"games": chunk.games, **goldfish_recorded.told(recorded)}
    if any(told[part] != value for part, value in found.items()):
        raise ValueError(f"{where}: not the chunk that was recorded")
    # As the game is dealt, it has no mulligan and no shuffle.
    places = [place for place in range(chunk.games) if place not in limited]
    python = [Game(shuffles=0, turns=game.turns, assembly=game.assembly, mulligan=None, work=game.work)
              for game in map(recorded.games.__getitem__, places)]
    starts = [recorded.dealt.games[place] for place in places]
    try:
        [blood] = goldfish_run.played(binary, request_of(deck, starts)).answer.chunks if starts else [[]]
    except run.BloodError as fault:
        raise ValueError(f"{where}: a game is not played in which Python has no mana for one kind of spell: {fault}")
    if fault := difference(python, blood, places):
        raise ValueError(f"{where}: {fault}")
    for place in limited:
        try:
            refused = is_refused(binary, request_of(deck, [recorded.dealt.games[place]]))
        except run.BloodError as fault:
            raise ValueError(f"{where}, game {place}: not refused as what the step leaves out is: {fault}")
        if not refused:
            raise ValueError(f"{where}, game {place}: played, with a mana for one kind of spell")
    tries = [(ours.work.match, theirs.work.match) for ours, theirs in zip(python, blood)]
    return Held(len(python), len(limited), sum(ours for ours, _ in tries), sum(theirs for _, theirs in tries),
                sum(theirs < ours for ours, theirs in tries), int(not begun), int(begun))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("label", nargs="?", default=goldfish_run.RULES, choices=goldfish_run.STEPS)
    parser.add_argument("--games", type=int, default=goldfish_reference.exporter.GOLDFISH_GAMES)
    parser.add_argument("--against", type=Path, default=RECORD, metavar="FILE")
    parser.add_argument("--workers", type=int, default=min(8, os.cpu_count() or 1))
    args = parser.parse_args()
    chunks = goldfish_reference.export_chunks(args.games)
    if not 1 <= args.games <= goldfish_reference.exporter.GOLDFISH_GAMES:
        parser.error(f"--games: {args.games} is not a number of the export's games")
    told = told_by(args.against)
    try:
        binary = run.binary_of(args.label, stages=goldfish_run.STEPS)
    except ValueError as fault:
        sys.exit(str(fault))
    print(f"{args.label}, sha1 {goldfish_run.STEPS[args.label].sha1}; {compare.timestamp()}, load {os.getloadavg()[0]:.1f}")
    with multiprocessing.get_context("spawn").Pool(args.workers) as pool:
        for deck_id in goldfish_reference.DECKS:
            known = told[deck_id, rules_of(deck_id)]
            try:
                found = pool.starmap(held, [(binary, deck_id, chunk, each) for chunk, each in zip(chunks, known)])
            except ValueError as fault:
                sys.exit(str(fault))
            total = Held(*[0] * len(Held._fields))
            for each in found:
                total = total.plus(each)
            # Python makes no try where every game is refused.
            ratio = f"{100 * total.blood / total.python:.1f}%" if total.python else "no ratio"
            print(f"{deck_id}, {rules_of(deck_id)}: {total.played} games equal: records, questions, counts of work; "
                  f"{total.refused} refused, those that {args.against.name} names. Tries {total.blood} for Python's {total.python}, "
                  f"{ratio}: fewer in {total.fewer} games, more in none. Chunks: {total.whole} whole, each held to its five "
                  f"hashes there; {total.begun} of which the beginning was played, held to Python in this run alone",
                  flush=True)
    print(f"{compare.timestamp()}, load {os.getloadavg()[0]:.1f}")


if __name__ == "__main__":
    main()
