#!/usr/bin/env python3
"""Which fields of a deck's tables (adapter/goldfish_tables.py) its games
show: Python plays from the tables alone, with one field at a time put to a value
that says nothing, and the games that change are counted.

    uv run python experiments/blood-engine/bench/goldfish_fields.py [--deck ID] [--games N] --json OUT

``playing_from`` is how Python plays from tables: the context is made of them, and
so is each value of the exporter's module that ``MODULE`` names. What the tables do
not hold is not there to be read: a game that asks for it stops, a key that the
schema calls ``Unread`` and a type word that no field holds among it. The default that
``entry_trigger_times`` took from the module at import is the tables' too. A game's one
other input, ``spell_matches_reducer``, a pure function of a card's data, is answered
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
from goldfish_schema import Keys, Only, Unread, below
from goldfish_tables import (COLOURS, COMBAT_CARD, COMBO_LINE, CONTEXT, DELIVERY, FETCH, HATCH_CARD, LINE, MODULE,
                             OF_A_FILTER, OF_COPIES, OF_DEVOTION, OF_POWER, PROFILE, READY_HASTE, SEARCH, SLOT, USE,
                             Cost, LandSearch, Tables, Untapped, canonical, set_up_of, tables_of, triggers_as_set_up)
from goldfish_wire import Game, Seeded

exporter = goldfish_reference.exporter
DECKS = goldfish_reference.DECKS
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
    MAY_LACK = {"givesUp", "onEntry"} | {key for key in PROFILE.may_lack if not isinstance(PROFILE.keys[key], Unread)}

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


class TypeLine(TypeWords):
    """Of a card's ``typeLine``, what the tables hold for a copy engine. They do not say
    whether one of its spells is an instant or a sorcery: it is said to be the first."""

    KNOWN = {"Creature", "Instant", "Sorcery"}


def closed(schema: Keys, values: dict, **others) -> Closed:
    """``values``, of the kind ``schema``, without the keys that the tables do not hold
    or, of a card, hold for some engines alone."""
    of_some = {*OF_A_FILTER, *OF_COPIES, *OF_POWER, *OF_DEVOTION}
    return Closed({key: value for key, value in values.items()
                   if key not in of_some and not isinstance(schema.keys[key], Unread)}, **others)


def of_engines(profile: dict, tables: Tables) -> dict:
    """What the tables hold of a card for the engines that they have."""
    keys = [*(OF_COPIES if tables.copy_engine else ()), *(OF_POWER if tables.powers else ()),
            *(OF_DEVOTION if tables.gods else ())]
    line = {"typeLine": TypeLine(profile["typeLine"])} if tables.copy_engine or tables.hatch_engine else {}
    return {key: profile[key] for key in keys} | line


def closed_deliveries(line: dict) -> dict:
    return {piece: [closed(DELIVERY, each, use=closed(USE, each["use"])) for each in ways]
            for piece, ways in line["deliveries"].items()}


def context_of(tables: Tables) -> dict:
    """The context that a game plays from, from the tables and nothing else."""
    context = set_up_of(tables)["context"]
    config, filtered = context["spellCostReducers"], {tables.cards[each.card].name: each for each in tables.reducers}
    return closed(
        CONTEXT, context, profiles={name: closed(
            PROFILE, profile, typeWords=TypeWords(profile["typeWords"]),
            landRamp=profile["landRamp"] and closed(SEARCH, profile["landRamp"]),
            landCrack=profile["landCrack"] and Closed(profile["landCrack"]),
            isBasic=NotHeld("isBasic"),         # copied to a land's record, and there read by nothing that is played
            **of_engines(profile, tables)) for name, profile in context["profiles"].items()},
        assemblyLines=[closed(LINE, line, slots=[closed(SLOT, slot) for slot in line["slots"]], fetches=[
            [closed(FETCH, each, use=closed(USE, each["use"])) for each in tutors] for tutors in line["fetches"]])
                       for line in context["assemblyLines"]],
        comboLines=[closed(COMBO_LINE, line, readyHaste=closed(READY_HASTE, line["readyHaste"]),
                           deliveries=closed_deliveries(line)) for line in context["comboLines"]],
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
    context["mulliganProfiles"] = context["profiles"]

    def matches(entry: dict, profile: dict, every_type: bool = False) -> bool:
        reducer = entry["spells"]
        return names.index(profile["name"]) in (reducer.matches_every_type if every_type else reducer.matches)
    values = {name: NotHeld(name) for name in MODULE.keys} | {
        **{name: kind.value for name, kind in MODULE.keys.items() if isinstance(kind, Only)},
        "DRAW_STOPPERS": frozenset(),           # none is in a deck that has a tutor for the next draw
        "NUM_TURNS": tables.turns, "GOLDFISH_LETHAL_DAMAGE_PROXY": tables.lethal_damage,
        **(own := triggers_as_set_up(names, tables.entry_triggers)),
        "entry_trigger_times": lambda permanents, doubler=own["ENTRY_TRIGGER_DOUBLER"], times=(
            exporter.entry_trigger_times): times(permanents, doubler),
        "spell_matches_reducer": matches}
    with patch.dict(vars(exporter), values):
        yield goldfish_reference.Deck("of tables", (), [names[card] for card in tables.decklist], context,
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
            for part in fields(LandSearch) if any(card.search for card in tables.cards) else ():
                yield f"cards.search.{part.name}", cards(lambda card, part=part.name: replace(
                    card, search=card.search and without(card.search, part)))
        elif each.name != "name":               # no game reads it
            # A mulligan's lands are lands, and its other sources permanents; a limited mana is one that a card makes.
            nothing = {"is_permanent": {"mulligan_source": False}}.get(each.name, {})
            lists = {"is_land": dict(mulligan_lands=[], mulligan_source_lands=[]),
                     "makes": dict(limited_mana=[])}.get(each.name, {})
            yield f"cards.{each.name}", replace(cards(
                lambda card, field=each.name, nothing=nothing: replace(without(card, field), **nothing)), **lists)
    yield "reducers.generic", replace(tables, reducers=[without(each, "generic") for each in tables.reducers])
    yield "reducers.matches", replace(tables, reducers=[without(each, "matches") for each in tables.reducers])
    yield "reducers.matches_every_type: as matches", replace(
        tables, reducers=[replace(each, matches_every_type=each.matches) for each in tables.reducers])
    yield "convoke", without(tables, "convoke")
    yield "every_type_cards", without(tables, "every_type_cards")
    yield "mulligan_lands", replace(tables, mulligan_lands=[], mulligan_source_lands=[])
    yield "mulligan_source_lands", without(tables, "mulligan_source_lands")
    if tables.limited_mana:
        yield "limited_mana", without(tables, "limited_mana")
        yield "limited_mana.spells", replace(tables, limited_mana=[
            without(each, "spells") for each in tables.limited_mana])
        yield "limited_mana.others: as it makes", replace(tables, limited_mana=[
            replace(each, others=tables.cards[each.card].makes) for each in tables.limited_mana])
    if tables.top_tutors:
        yield "top_tutors", without(tables, "top_tutors")
        yield "top_tutors.finds: the first alone", replace(tables, top_tutors=[
            replace(each, finds=each.finds[:1]) for each in tables.top_tutors])
    yield "assembly_lines.slots: each line's first left out", replace(
        tables, assembly_lines=[replace(line, slots=line.slots[1:], fetches=line.fetches[1:])
                                for line in tables.assembly_lines])
    if tables.combo_lines:
        yield from line_variants(tables)
    if tables.mana_on_cast:
        yield "mana_on_cast", without(tables, "mana_on_cast")
    if engine := tables.copy_engine:
        yield "copy_engine", replace(tables, copy_engine=None)
        yield "copy_engine.spells: as copied", replace(tables, copy_engine=replace(engine, spells=engine.copied))
        for field in ("copied", "creatures", "makers"):
            yield f"copy_engine.{field}", replace(tables, copy_engine=without(engine, field))
    yield from engine_variants(tables)


def engine_variants(tables: Tables) -> Iterator[tuple[str, Tables]]:
    """Those of what broodfire-hatchery's tables have beside the others'."""
    for field, parts in (("cracks", ("basic_only", "types")), ("reserves", ()), ("greatest_power", ())):
        if held := getattr(tables, field):
            yield field, without(tables, field)
            for part in parts:
                yield f"{field}.{part}", replace(tables, **{field: [without(each, part) for each in held]})
    if tables.gods:
        yield "gods", replace(tables, gods=[], symbols=[])
        yield "gods.least", replace(tables, gods=[without(god, "least") for god in tables.gods])
        yield "symbols", without(tables, "symbols")
    if tables.powers:
        yield "powers", replace(tables, powers=[0] * len(tables.powers))
    if triggers := tables.entry_triggers:
        yield "entry_triggers", replace(tables, entry_triggers=None)
        yield "entry_triggers.doubler", replace(tables, entry_triggers=replace(triggers, doubler=None))
        for part in ("counters", "draws"):
            yield f"entry_triggers.cards.{part}", replace(tables, entry_triggers=replace(
                triggers, cards=[without(each, part) for each in triggers.cards]))
    for name in ("haste_sources", "hatch_engine", "combat_modifiers"):
        if engine := getattr(tables, name):
            yield name, replace(tables, **{name: None})
            for field in fields(engine):
                value = getattr(engine, field.name)
                nothing = (Cost(**dict.fromkeys(("generic", *COLOURS), 0)) if isinstance(value, Cost)
                           else None if field.name in {*HATCH_CARD, *COMBAT_CARD} else NOTHING[type(value)])
                yield f"{name}.{field.name}", replace(tables, **{name: replace(engine, **{field.name: nothing})})


def line_variants(tables: Tables) -> Iterator[tuple[str, Tables]]:
    """Those of what completes a line."""
    free = replace(tables.cards[0].cost, **dict.fromkeys(("generic", *COLOURS), 0))

    def combos(change) -> Tables:
        return replace(tables, combo_lines=[change(line) for line in tables.combo_lines])

    def pieces(change) -> Tables:
        return combos(lambda line: replace(line, pieces=[change(piece) for piece in line.pieces]))

    def fetches(change) -> Tables:
        return replace(tables, assembly_lines=[replace(line, fetches=[
            [change(fetch) for fetch in tutors] for tutors in line.fetches]) for line in tables.assembly_lines])
    yield "assembly_lines.fetches", replace(
        tables, assembly_lines=[without(line, "fetches") for line in tables.assembly_lines])
    yield "assembly_lines.fetches.cost", fetches(lambda fetch: replace(fetch, cost=free))
    yield "combo_lines", without(tables, "combo_lines")
    for field in ("ready", "haste_static", "haste_equip", "haste_instants"):
        yield f"combo_lines.{field}", combos(lambda line, field=field: without(line, field))
    for field in ("haste_equip", "haste_instants"):
        yield f"combo_lines.{field}.cost", combos(lambda line, field=field: replace(
            line, **{field: [replace(each, cost=free) for each in getattr(line, field)]}))
    yield "combo_lines.pieces.cost", pieces(lambda piece: replace(piece, cost=free))
    for field in ("cast_from_hand", "supplies"):
        yield f"combo_lines.pieces.{field}", pieces(lambda piece, field=field: without(piece, field))
    yield "combo_lines.pieces.supplies.cost", pieces(lambda piece: replace(
        piece, supplies=[replace(each, cost=free) for each in piece.supplies]))
    for role in ("tutor", "recursion"):
        yield f"combo_lines.pieces.supplies.role: all {role}", pieces(lambda piece, role=role: replace(
            piece, supplies=[replace(each, role=role) for each in piece.supplies]))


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
    parser = argparse.ArgumentParser(description="Which fields of a deck's tables its games show")
    parser.add_argument("--deck", choices=DECKS, default=DECKS[0])
    parser.add_argument("--games", type=python_baseline.positive, default=160,
                        help=f"Games of each of the seeds {SEEDS} (default: 160)")
    parser.add_argument("--json", type=Path, required=True, metavar="OUT", help="Write every field to this new file")
    args = parser.parse_args()
    with python_baseline.results_file(parser, args.json) as write:
        load = os.getloadavg()
        deck = goldfish_reference.load(args.deck)
        found = shown(tables_of(deck.decklist, deck.context, deck.threshold), args.games)
        write({"command": " ".join(["python", *sys.argv]), "loadavg_before": load, "deck": args.deck, "seeds": SEEDS,
               "fields": found})
        print(f"{args.deck}: of {found[0]['games']} games, those that change when a field says nothing")
        for each in found:
            print(f"  {each['field']}: record {each['records']}, record or trace {each['records_or_traces']}"
                  + (" (says nothing as it is)" if each["constant"] else ""))


if __name__ == "__main__":
    main()
