"""Python's goldfish on given deals: the reference the Blood port is held to. It is
the one of this checkout's exporter, whose decks are ``exporter.DECKS``.

``play`` plays the games of a ``Deals`` (goldfish_wire.py) with the exporter's own
``simulate_goldfish_game`` and gives each as the binary's answer gives it, a
``Game``, so the two compare by ``==``; and the ``Orders`` that its shuffles gave,
which replay a seeded chunk. The exporter is not changed: ``random.shuffle`` (for
``Orders``) or the mulligan (for ``Dealt``) is replaced while a game is played, and
with a trace its payment search answers each question anew (``goldfish_trace.recorded``).
"""

import random
from contextlib import AbstractContextManager, nullcontext
from typing import NamedTuple
from unittest.mock import patch

import goldfish_tables
import goldfish_trace
import python_baseline
import run
from goldfish_schema import held
from goldfish_trace import Work
from goldfish_wire import GAME, TURN_FIELDS, Dealt, Deals, Game, Orders, Seeded, Trace, checked, games_of

exporter = run.exporter

FLOATS = ("combat", "cumulativeDamage")     # the fields that are floats in Python

DECKS = ("anvil-chorus", "zada-hedron-grinder", "broodfire-hatchery")       # those of the port, of exporter.DECKS


class Deck(NamedTuple):
    """A deck's set-up, by the exporter's own functions."""
    deck_id: str
    section_args: tuple         # of ``compute_goldfish_section``
    decklist: list[str]
    context: dict
    threshold: int              # its meaningful_threshold

    @property
    def names(self) -> list[str]:
        return goldfish_tables.card_names(self.context)


def load(deck_id: str) -> Deck:
    """What ``export_deck`` and ``compute_goldfish_section`` set up before the goldfish plays."""
    _, colours, simulation = exporter.DECKS[deck_id]
    decklist, metadata = python_baseline.load(exporter, simulation, deck_id)
    deck_data = python_baseline.deck_data(deck_id)
    args = (decklist, deck_data, metadata, deck_data["commander"], colours, deck_id)
    return Deck(deck_id, args, decklist, exporter.build_goldfish_context(*args),
                max(exporter.GOLDFISH_MEANINGFUL_PRESSURE_FLOOR,
                    int(round(exporter.compute_avg_cmc(decklist, metadata) * 2))))


def without_top_tutors(deck: Deck) -> Deck:
    """The deck as it plays with no tutor cast at the end of an opponent's turn: its list of
    those (``topTutors``) is empty and a paid mulligan keeps none of them.

    A device for the order of the catch-up's work (roadmap.md): its steps 3 and 4 are held to
    this, and its step 5, which ports that rule, deletes it."""
    tutors = deck.context["topTutors"]
    return deck._replace(context=deck.context | {
        "topTutors": {}, "mulliganKeep": deck.context["mulliganKeep"] - tutors.keys()})


def export_chunks(games: int = exporter.GOLDFISH_GAMES, seed: int = exporter.GOLDFISH_SEED) -> list[Seeded]:
    """The chunks and seeds of the export's games (``compute_goldfish_section``);
    with another ``seed``, further games in the same layout."""
    base, remainder = divmod(games, exporter.GOLDFISH_CHUNKS)
    sizes = [base + (index < remainder) for index in range(exporter.GOLDFISH_CHUNKS)]
    return [Seeded(seed=seed + index, games=size) for index, size in enumerate(sizes) if size]


def game_of(by_turn: dict, assembly: list, shuffles: int, mulligan: Work | None, work: Work | None) -> Game:
    """What ``simulate_goldfish_game`` returned, on the wire: refused when it is
    not of the shape and the types that the wire brings back. The floats that are
    made whole numbers are checked here, and the game as an answer's is."""
    if list(by_turn) != list(range(1, exporter.NUM_TURNS + 1)):
        raise ValueError(f"a record of the turns {list(by_turn)}")
    turns = []
    for turn, record in by_turn.items():
        if tuple(record) != TURN_FIELDS:
            raise ValueError(f"turn {turn} has the fields {list(record)}")
        for field, value in record.items():
            if type(value) is not (float if field in FLOATS else int) or value < 0 or not value.is_integer():
                raise ValueError(f"{field} of turn {turn} is {value!r}, not a whole number of its type")
        turns.append([int(value) for value in record.values()])
    return held("Python's game", Game(shuffles=shuffles, turns=turns, assembly=assembly, mulligan=mulligan, work=work),
                GAME)


def play(deck: Deck, deals: Deals, trace: Trace = "off", remembers: bool = False) -> tuple[list[Game], Orders | None]:
    """The games of ``deals``, and the libraries that their shuffles gave (none for
    ``Dealt``). A seeded chunk is Python's own: its generator, seeded as
    ``_run_goldfish_chunk`` seeds it. ``remembers``: with a trace, whether the payment
    search keeps its answers as the exporter's does by itself, which changes
    ``Work.match`` alone."""
    names = deck.names
    number_of = {name: number for number, name in enumerate(names)}
    checked(deals, [number_of[name] for name in deck.decklist])
    if isinstance(deals, Seeded):
        random.seed(deals.seed)
    games, orders = [], []
    with goldfish_trace.recorded(names, remembers) if trace != "off" else nullcontext() as recorder:
        for index in range(games_of(deals)):
            if recorder:
                recorder.begin()
            dealt = []
            with dealing(deals, index, names, dealt):
                found = exporter.simulate_goldfish_game(deck.decklist, deck.context, deck.threshold)
            if isinstance(deals, Orders) and len(dealt) != len(deals.games[index]):
                raise ValueError(f"deal: game {index} left {len(deals.games[index]) - len(dealt)} libraries over")
            games.append(game_of(*found, len(dealt), *(recorder.works(trace == "full") if recorder else (None, None))))
            orders.append([[number_of[name] for name in library] for library in dealt])
    return games, None if isinstance(deals, Dealt) else Orders(games=orders)


def dealing(deals: Deals, index: int, names: list[str], dealt: list) -> AbstractContextManager:
    """Give the game its deal of ``deals``; each library a hand is drawn from is
    added to ``dealt``."""
    if isinstance(deals, Dealt):
        start = deals.games[index]
        return patch.object(exporter, "commander_mulligan_goldfish", lambda *_: (
            [names[card] for card in start.library], [names[card] for card in start.hand]))
    shuffle = random.shuffle

    def recording(library: list[str]) -> None:
        if isinstance(deals, Seeded):
            shuffle(library)
        elif len(dealt) == len(deals.games[index]):
            raise ValueError(f"deal: game {index} asks for a library after its {len(dealt)}")
        else:
            library[:] = [names[card] for card in deals.games[index][len(dealt)]]
        dealt.append(list(library))
    return patch.object(random, "shuffle", recording)
