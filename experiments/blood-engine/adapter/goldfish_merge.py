"""From the wire to the exporter's published figures: a chunk's games, or the figures
of them, as ``_run_goldfish_chunk`` returns them, and the exporter's own merge and
what follows it run on such chunks. A chunk made here has the exporter's turns, which
are another deck's inside ``goldfish_fields.playing_from``, unless ``turns`` says how
many."""

import multiprocessing
from collections import Counter
from itertools import chain, repeat
from unittest.mock import patch

from goldfish_figures import Figures, Histogram
from goldfish_reference import FLOATS, Deck, exporter
from goldfish_wire import TURN_FIELDS, FiguresAnswer, Game

LISTS = {"lands": "lands", "ramp": "ramp", "threats": "threats", "available_mana": "availableMana",
         "pressure": "pressure", "combat": "combat", "cumulative_damage": "cumulativeDamage"}
COUNTS = {"commander_cast": "commanderCast", "first_threat": "firstThreat", "meaningful_board": "meaningfulBoard",
          "lethal_proxy": "lethalProxy", "combo_lethal": "comboLethal"}


def numbered(turns: int | None) -> range:
    return range(1, (exporter.NUM_TURNS if turns is None else turns) + 1)


def chunk_of(games: list[Game], turns: int | None = None) -> dict:
    """What ``_run_goldfish_chunk`` returns for a chunk of these games, in their
    order. ``table_kill`` is a ping engine's, which no deck of the port has."""
    turns = numbered(turns)

    def column(turn: int, field: str) -> list:
        place = TURN_FIELDS.index(field)
        values = [game.turns[turn - 1][place] for game in games]
        return [float(value) for value in values] if field in FLOATS else values
    return {
        **{key: {turn: column(turn, field) for turn in turns} for key, field in LISTS.items()},
        **{key: Counter({turn: sum(column(turn, field)) for turn in turns}) for key, field in COUNTS.items()},
        "table_kill": Counter(),
        "combo_assembled": [{turn: sum(first is not None and first <= turn for first in line) for turn in turns}
                            for line in zip(*(game.assembly for game in games))],
    }


def chunk_of_figures(figures: Figures, turns: int | None = None) -> dict:
    """``chunk_of`` the games that these figures are of, but for the order of each
    list, which is sorted: which game gave what is not in them."""
    turns = numbered(turns)

    def by_turn(found: list) -> dict:
        return dict(zip(turns, found, strict=True))

    def column(found: Histogram, kind: type) -> list:
        return [*chain.from_iterable(map(repeat, map(kind, found.values), found.counts))]
    return {
        **{key: by_turn([column(each, float if field in FLOATS else int) for each in getattr(figures, key)])
           for key, field in LISTS.items()},
        **{key: Counter(by_turn(getattr(figures, key))) for key in COUNTS},
        "table_kill": Counter(),
        "combo_assembled": list(map(by_turn, figures.assembled)),
    }


def chunk_of_either(chunk: list[Game] | Figures) -> dict:
    """The exporter's chunk of one of an answer's, of whichever kind."""
    return chunk_of_figures(chunk) if isinstance(chunk, Figures) else chunk_of(chunk)


def in_order(chunk: dict) -> dict:
    """The exporter's chunk with each list sorted: equal for two chunks if they have the
    same values, whether a game of the one is a game of the other or not."""
    return chunk | {key: {turn: sorted(values) for turn, values in chunk[key].items()} for key in LISTS}


def not_of_the_games(figures: Figures, games: list[Game]) -> str | None:
    """The first part of the exporter's chunk that the figures give otherwise than
    these games do, its lists sorted: by its values and by their types."""
    turns = len(figures.lands)                  # of the request's tables, as every game's are by now
    of_figures = chunk_of_figures(figures, turns)
    return next((key for key, found in in_order(chunk_of(games, turns)).items()
                 if repr(of_figures[key]) != repr(found)), None)


def check_audit(answer: FiguresAnswer) -> None:
    """Refuses an audited chunk whose figures are not those of its records."""
    if key := not_of_the_games(answer.chunks[answer.audit.chunk], answer.audit.games):
        raise ValueError(f"chunk {answer.audit.chunk}: {key}, which are not those of its records")


def sections(deck: Deck, chunks: list[list[Game] | Figures]) -> tuple[dict, dict]:
    """The ``goldfish`` and ``comboAssembly`` sections of the deck's
    simulation.json from the export's chunks, as an answer of either kind has them, by
    ``compute_goldfish_section``, whose pool of processes is handed them."""
    class Played:
        def __init__(self, _workers): pass
        def __enter__(self): return self
        def __exit__(self, *_): pass

        def map(self, _play, asked):
            games = [chunk.games if isinstance(chunk, Figures) else len(chunk) for chunk in chunks]
            if [each for _, _, each, *_ in asked] != games:
                raise ValueError(f"the export's chunks do not have the games of these: {games}")
            return list(map(chunk_of_either, chunks))
    with patch.object(multiprocessing, "Pool", Played):
        return exporter.compute_goldfish_section(*deck.section_args)
