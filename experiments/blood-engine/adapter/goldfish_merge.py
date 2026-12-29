"""From the games of the wire to the exporter's published figures: a chunk's
games as ``_run_goldfish_chunk`` returns them, and the exporter's own merge and
what follows it run on such chunks."""

import multiprocessing
from collections import Counter
from unittest.mock import patch

from goldfish_reference import FLOATS, Deck, exporter
from goldfish_wire import TURN_FIELDS, Game

LISTS = {"lands": "lands", "ramp": "ramp", "threats": "threats", "available_mana": "availableMana",
         "pressure": "pressure", "combat": "combat", "cumulative_damage": "cumulativeDamage"}
COUNTS = {"commander_cast": "commanderCast", "first_threat": "firstThreat", "meaningful_board": "meaningfulBoard",
          "lethal_proxy": "lethalProxy", "combo_lethal": "comboLethal"}


def chunk_of(games: list[Game]) -> dict:
    """What ``_run_goldfish_chunk`` returns for a chunk of these games, in their
    order. ``table_kill`` is a ping engine's, which no deck of the port has."""
    turns = range(1, exporter.NUM_TURNS + 1)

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


def sections(deck: Deck, chunks: list[list[Game]]) -> tuple[dict, dict]:
    """The ``goldfish`` and ``comboAssembly`` sections of the deck's
    simulation.json from the games of the export's chunks, by
    ``compute_goldfish_section``, whose pool of processes is handed them."""
    class Played:
        def __init__(self, _workers): pass
        def __enter__(self): return self
        def __exit__(self, *_): pass

        def map(self, _play, asked):
            if [games for _, _, games, *_ in asked] != list(map(len, chunks)):
                raise ValueError(f"the export's chunks do not have the games of these: {list(map(len, chunks))}")
            return list(map(chunk_of, chunks))
    with patch.object(multiprocessing, "Pool", Played):
        return exporter.compute_goldfish_section(*deck.section_args)
