#!/usr/bin/env python3
"""Which fields of anvil-chorus's tables (adapter/goldfish_tables.py) its games
show: Python plays from the tables alone, with one field at a time put to a value
that says nothing, and the games that change are counted.

    uv run python experiments/blood-engine/bench/goldfish_fields.py [--games N] --json OUT

``playing_from`` is how Python plays from tables: the context is made of them, and
so is each value of the exporter's module that ``MODULE`` names. What the tables do
not hold is not there to be read: a game that asks for it stops, a key that the
schema calls ``Unread``, a type word that no field holds and a default that a
function took from the module at import (``DEFAULTED``) among it. A game's one other
input, ``spell_matches_reducer``, a pure function of a card's data, is answered
from ``Reducer.matches`` and ``matches_every_type``.

A field that no game shows is not proven by parity: the port can read it wrongly
and give the same records and traces. It needs a built case.
"""

import argparse
import os
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import fields, replace
from pathlib import Path
from unittest.mock import patch

import python_baseline

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "adapter"))

import goldfish_reference
from goldfish_schema import Keys, Unread, below
from goldfish_tables import (CONTEXT, LINE, MODULE, OF_A_FILTER, PROFILE, SEARCH, SLOT, Tables, Untapped, canonical,
                             set_up_of, tables_of)
from goldfish_wire import Game, Seeded

exporter = goldfish_reference.exporter
DECK_ID = "anvil-chorus"
SEEDS = (14599011, 7)           # the export's first, and one that is none of its


# --- Python on tables ---


class NotHeld:
    """In the place of a value that the tables do not hold: any use stops the game."""

    def __init__(self, name: str):
        object.__setattr__(self, "_name", name)

    def _stop(self, *_):
        raise AssertionError(f"a game uses {object.__getattribute__(self, '_name')}, which the tables do not hold")

    __bool__ = __call__ = __eq__ = __getattribute__ = __getitem__ = __iter__ = __len__ = _stop
    __hash__ = None


class Closed(dict):
    """A dict of the set-up that holds the keys of its schema that a game may
    read; a read of any other stops the game."""

    # What the exporter itself asks for with ``get``. A key that is Unread stops the game there too.
    MAY_LACK = {"givesUp"} | {key for key in PROFILE.may_lack if not isinstance(PROFILE.keys[key], Unread)}

    def __missing__(self, key):
        raise AssertionError(f"a game reads {key!r}, which the tables do not hold")

    def get(self, key, default=None):
        return default if key in self.MAY_LACK and key not in self.keys() else self[key]

    def __contains__(self, key):
        raise AssertionError(f"a game asks whether {key!r} is there")


class TypeWords:
    """A card's ``typeWords``, of which the tables hold ``KNOWN``: to ask for any
    other word, or for all of them, stops the game."""

    KNOWN = {"Creature", "Legendary", "Land"}

    def __init__(self, words: frozenset[str]):
        self.words = words

    def __contains__(self, word):
        if word not in self.KNOWN:
            raise AssertionError(f"a game asks whether a card is of type {word!r}, which the tables do not hold")
        return word in self.words

    def __ge__(self, words):                    # ``{...} <= typeWords``
        return all([word in self for word in words])

    def _stop(self, *_):
        raise AssertionError("a game asks for all of a card's types, which the tables do not hold")

    __and__ = __rand__ = __eq__ = __iter__ = __len__ = _stop
    __hash__ = None


# The functions a game can reach whose default is a value of ``MODULE``: it was
# bound at import, so that putting another in the module does not change it.
DEFAULTED = ("entry_trigger_times",)


def closed(schema: Keys, values: dict, **others) -> Closed:
    """``values``, of the kind ``schema``, without the keys that the tables do not hold."""
    return Closed({key: value for key, value in values.items()
                   if key not in OF_A_FILTER and not isinstance(schema.keys[key], Unread)}, **others)


def context_of(tables: Tables) -> dict:
    """The context that a game plays from, from the tables and nothing else."""
    context = set_up_of(tables)["context"]
    config, filtered = context["spellCostReducers"], {tables.cards[each.card].name: each for each in tables.reducers}
    return closed(
        CONTEXT, context, profiles={name: closed(
            PROFILE, profile, typeWords=TypeWords(profile["typeWords"]),
            landRamp=profile["landRamp"] and closed(SEARCH, profile["landRamp"]),
            isBasic=NotHeld("isBasic"))         # copied to a land's record, and there read by nothing that is played
            for name, profile in context["profiles"].items()},
        assemblyLines=[closed(LINE, line, slots=[closed(SLOT, slot) for slot in line["slots"]])
                       for line in context["assemblyLines"]],
        spellCostReducers=config | {"reducers": {name: entry | {"spells": filtered[name]} if name in filtered else entry
                                                 for name, entry in config["reducers"].items()}})


@contextmanager
def playing_from(tables: Tables) -> Iterator[goldfish_reference.Deck]:
    """The deck of ``tables``, for ``goldfish_reference.play``, with the module's
    values from them too while it is entered. Tables that no request can hold are
    refused as a request refuses them."""
    with below("the tables"):
        context = context_of(canonical(tables))
    names = [card.name for card in tables.cards]

    def matches(entry: dict, profile: dict, every_type: bool = False) -> bool:
        reducer = entry["spells"]
        return names.index(profile["name"]) in (reducer.matches_every_type if every_type else reducer.matches)
    values = {name: NotHeld(name) for name in (*MODULE.keys, *DEFAULTED)} | {
        "COLOR_SYMBOLS": MODULE.keys["COLOR_SYMBOLS"].value,
        "NUM_TURNS": tables.turns, "GOLDFISH_LETHAL_DAMAGE_PROXY": tables.lethal_damage,
        "CREATURE_ENTRY_TRIGGERS": {},          # a deck with a card of it has no tables
        "spell_matches_reducer": matches}
    with patch.dict(vars(exporter), values):
        yield goldfish_reference.Deck(DECK_ID, (), [names[card] for card in tables.decklist], context,
                                      tables.meaningful_pressure)


def played(tables: Tables, games: int) -> list[Game]:
    """``games`` games off each of ``SEEDS``, played from ``tables``."""
    with playing_from(tables) as deck:
        return [game for seed in SEEDS
                for game in goldfish_reference.play(deck, Seeded(seed=seed, games=games), "digest")[0]]


# --- One field at a time ---

# What says nothing, by the type of a field; an entry is taken by kind, below.
NOTHING = {bool: False, int: 0, str: "", list: [], type(None): None}


def without(record, field: str):
    """``record`` with nothing in ``field``."""
    return replace(record, **{field: NOTHING[type(getattr(record, field))]})


def variants(tables: Tables) -> Iterator[tuple[str, Tables]]:
    """Each field by name, with the tables that say nothing of it. The numbers of
    the whole game get the next one, since none of them means nothing."""
    def cards(change) -> Tables:
        return replace(tables, cards=[change(card) for card in tables.cards])
    for field in ("turns", "lethal_damage", "meaningful_pressure"):
        yield f"{field} + 1", replace(tables, **{field: getattr(tables, field) + 1})
    yield "commander: another card", replace(tables, commander=(tables.commander + 1) % len(tables.cards))
    yield "commander_colours", without(tables, "commander_colours")
    for each in fields(tables.cards[0]):
        if each.name == "cost":
            for part in fields(tables.cards[0].cost):
                yield f"cards.cost.{part.name}", cards(
                    lambda card, part=part.name: replace(card, cost=without(card.cost, part)))
        elif each.name == "entry":
            for kind in sorted({card.entry.kind for card in tables.cards if card.entry} - {"untapped"}):
                yield f"cards.entry: {kind} as untapped", cards(
                    lambda card, kind=kind: replace(card, entry=Untapped()) if card.entry and card.entry.kind == kind
                    else card)
        elif each.name == "search":
            yield "cards.search", cards(lambda card: replace(card, search=None))
            for part in fields(next(card.search for card in tables.cards if card.search)):
                yield f"cards.search.{part.name}", cards(lambda card, part=part.name: replace(
                    card, search=card.search and without(card.search, part)))
        elif each.name != "name":               # no game reads it
            yield f"cards.{each.name}", cards(lambda card, field=each.name: without(card, field))
    yield "reducers.generic", replace(tables, reducers=[without(each, "generic") for each in tables.reducers])
    yield "reducers.matches", replace(tables, reducers=[without(each, "matches") for each in tables.reducers])
    yield "reducers.matches_every_type: as matches", replace(
        tables, reducers=[replace(each, matches_every_type=each.matches) for each in tables.reducers])
    yield "convoke", without(tables, "convoke")
    yield "every_type_cards", without(tables, "every_type_cards")
    yield "assembly_lines.slots: each line's first left out", replace(
        tables, assembly_lines=[replace(line, slots=line.slots[1:]) for line in tables.assembly_lines])


def shown(tables: Tables, games: int) -> list[dict]:
    """For each field: whether it says nothing as it is (``constant``), and of the
    games those whose record, and whose record or trace, is another without it."""
    expected, found = played(tables, games), []
    for field, changed in variants(tables):
        pairs = list(zip(expected, played(changed, games), strict=True))
        found.append({"field": field, "constant": changed == tables, "games": len(pairs),
                      "records": sum((a.turns, a.assembly) != (b.turns, b.assembly) for a, b in pairs),
                      "records_or_traces": sum(a != b for a, b in pairs)})
    return found


def main():
    parser = argparse.ArgumentParser(description="Which fields of anvil-chorus's tables its games show")
    parser.add_argument("--games", type=python_baseline.positive, default=160,
                        help=f"Games of each of the seeds {SEEDS} (default: 160)")
    parser.add_argument("--json", type=Path, required=True, metavar="OUT", help="Write every field to this new file")
    args = parser.parse_args()
    with python_baseline.results_file(parser, args.json) as write:
        load = os.getloadavg()
        deck = goldfish_reference.load(DECK_ID)
        found = shown(tables_of(deck.decklist, deck.context, deck.threshold), args.games)
        write({"command": " ".join(["python", *sys.argv]), "loadavg_before": load, "deck": DECK_ID, "seeds": SEEDS,
               "fields": found})
        print(f"{DECK_ID}: of {found[0]['games']} games, those that change when a field says nothing")
        for each in found:
            print(f"  {each['field']}: record {each['records']}, record or trace {each['records_or_traces']}"
                  + (" (says nothing as it is)" if each["constant"] else ""))


if __name__ == "__main__":
    main()
