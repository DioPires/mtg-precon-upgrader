#!/usr/bin/env python3
"""Which of the exporter's own tests play a whole goldfish game that a ``dealt``
request can replay (adapter/goldfish_wire.py), and which cannot, and why.

    uv run --with pytest python experiments/blood-engine/bench/goldfish_test_inventory.py [PYTEST_ARG ...] --json OUT

Runs the tests with ``simulate_goldfish_game`` watched. For each test that calls
it, at each call: what of the exporter the test has replaced; the hand and library
the game starts from; and what its context holds that the schema of
goldfish_tables.py does not (``beyond``). A test is then of the first group that
holds:

- spies     it replaces a function that a game reaches and that is not the deal's
            (the mulligan, the shuffle): the binary has none to replace;
- never     a game holds what none of the three decks does: the encoder refuses it;
- unpinned  a game's hand and library are not the test's: it takes what Python's
            generator gives, so there is no deal of the test's to replay;
- later     a game holds what one of the three decks does (broodfire-hatchery), and
            the schema does not yet;
- schema    the encoder refuses for another reason;
- now       every game replays.

What is not seen: whether a test reads something beside the record (the library it
passed, after the game), games played in another process (a pool's), and games of
a test that replaces ``simulate_goldfish_game`` itself. "later" is by kind of
value: a kind that a later deck has can still hold a value that no deck has. For
each test, of any group: ``deal_pinned``, whether each of its games is dealt by the
test; ``tables_changed``, the exporter's tables that it changes;
``also_replaced``, the functions that it replaces and no game reaches; and
``refused``, how many of its games the encoder refuses.
"""

import argparse
import copy
import sys
from collections import Counter
from pathlib import Path
from types import FunctionType
from unittest.mock import patch

import python_baseline

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "adapter"))

import goldfish_reference
import goldfish_tables
from goldfish_reach import functions_of_a_game
from goldfish_schema import Keys, Only, Refused, held, same
from goldfish_tables import (COMBO_LINE, CONTEXT, COST, DELIVERY, ENTRY, FETCH, PROFILE, READY_HASTE, REDUCER,
                             SEARCH, USE, Unsupported)

exporter = goldfish_reference.exporter
TESTS = [str(python_baseline.PROJECT_ROOT / "tests" / name)
         for name in ("test_export_simulation_results_helpers.py", "test_combo_assembly.py")]
DEAL = {"commander_mulligan_goldfish", "random.shuffle"}
GROUPS = ("now", "later", "schema", "unpinned", "never", "spies")
IN_A_GAME = functions_of_a_game().keys()


def beyond(context: dict) -> set[str]:
    """The kinds of value of a context that the schema refuses."""
    found = set()

    def compare(where: str, there: dict, schema: Keys) -> None:
        found.update(f"{where} {key}" for key, value in there.items() if key not in schema.keys
                     or isinstance(schema.keys[key], Only) and not same(value, schema.keys[key].value))

    def tried(what: str, value, kind) -> None:
        try:
            held("", value, kind)
        except Refused:
            found.add(what)
    compare("context", context, CONTEXT)
    found |= {f"combat modifier {key}" for key, value in (context["combatModifiers"] or {}).items() if value}
    for name, profile in context["profiles"].items():
        compare("card", profile, PROFILE)
        cost = profile["manaCost"]
        tried("card cost " + ("{X}" if cost["X"] else "hybrid"), cost, COST)
        entry = profile["landEntry"]
        tried(f"land entry {entry and entry[0]}", entry, ENTRY)
        if profile["landRamp"] is not None:
            tried("land search", profile["landRamp"], SEARCH)
        if name in exporter.CREATURE_ENTRY_TRIGGERS:
            found.add("CREATURE_ENTRY_TRIGGERS")
    for entry in (context["spellCostReducers"] or {"reducers": {}})["reducers"].values():
        tried(f"reducer {entry['amount'] if isinstance(entry['amount'], str) else 'of another shape'}", entry, REDUCER)
    for line in context["assemblyLines"]:
        for fetch in (fetch for tutors in line["fetches"] for fetch in tutors):
            compare("tutor of an assembly line", fetch, FETCH)
            compare("tutor's use", fetch["use"], USE)
        if any(slot["isCommander"] for slot in line["slots"]):
            found.add("assembly slot that the commander fills")
    for line in context["comboLines"]:
        compare("combo line", line, COMBO_LINE)
        compare("combo line haste", line["readyHaste"], READY_HASTE)
        for way in (way for ways in line["deliveries"].values() for way in ways):
            compare("way to a piece", way, DELIVERY)
            compare("tutor's use", way["use"] or {}, USE)       # a cast from the graveyard has none
            tried(f"way to a piece by {way['role']}", way["role"], DELIVERY.keys["role"])
    return found


class Inventory:
    """A pytest plugin: ``games``, by test, what each of its games has."""

    def __init__(self):
        self.games: dict[str, list[dict]] = {}
        self.test = None
        self.failed = []

    def pytest_runtest_setup(self, item):
        self.test = item.nodeid.split("/")[-1]

    def pytest_runtest_logreport(self, report):
        if report.failed:
            self.failed.append(report.nodeid)

    def begin(self) -> None:
        self.real = {name: value for name, value in vars(exporter).items() if not name.startswith("__")}
        self.kept = {name: copy.deepcopy(value) for name, value in self.real.items()
                     if isinstance(value, (dict, set, list))}
        self.pool = dict(vars(exporter.GoldfishManaPool))
        self.shuffle = exporter.random.shuffle

    def replaced(self) -> set[str]:
        now = vars(exporter)
        found = {name for name, value in self.real.items()
                 if now.get(name) is not value or name in self.kept and value != self.kept[name]}
        found |= {f"GoldfishManaPool.{name}" for name, value in vars(exporter.GoldfishManaPool).items()
                  if self.pool.get(name) is not value}
        return found | ({"random.shuffle"} if exporter.random.shuffle is not self.shuffle else set())

    def watch(self, play):
        def watched(decklist, context, threshold):
            replaced, starts = self.replaced(), []
            mulligan = exporter.commander_mulligan_goldfish

            def dealt(*args):
                library, hand = mulligan(*args)
                starts.append(Counter([*library, *hand]))
                return library, hand
            with patch.object(exporter, "commander_mulligan_goldfish", dealt):
                record = play(decklist, context, threshold)
            game = {"replaced": replaced, "pinned": bool(replaced & DEAL), "beyond": beyond(context), "refusal": None,
                    "deck_is_dealt": starts == [Counter(decklist)]}
            try:
                goldfish_tables.tables_of(list(starts[0].elements()), context, threshold)
            except Unsupported as refusal:
                game["refusal"] = str(refusal)[:200]
            self.games.setdefault(self.test, []).append(game)
            return record
        return watched


def parted(games: list[dict]) -> tuple[set[str], set[str], set[str]]:
    """What of the exporter, but the deal, a test replaces: the functions that a
    game reaches, those that none does, and values."""
    replaced = set().union(*(game["replaced"] for game in games)) - DEAL
    functions = {name for name in replaced if "." in name
                 or isinstance(vars(exporter)[name], (FunctionType, type))}
    in_a_game = {name for name in functions if name.split(".")[0] in IN_A_GAME}
    return in_a_game, functions - in_a_game, replaced - functions


def group_of(games: list[dict], later: set[str]) -> tuple[str, list[str]]:
    """A test's group, and what puts it there."""
    spied, _, _ = parted(games)
    if spied:
        return "spies", sorted(spied)
    needs = set().union(*(game["beyond"] for game in games))
    if needs - later:
        return "never", sorted(needs - later)
    if not all(game["pinned"] for game in games):
        return "unpinned", sorted(needs)
    if needs:
        return "later", sorted(each for each in needs if not each.startswith("combat modifier"))   # in "context ..."
    refusals = {game["refusal"] for game in games} - {None}
    return ("schema", sorted(refusals)) if refusals else ("now", [])


def main():
    import pytest
    parser = argparse.ArgumentParser(description="Which whole-game tests a dealt request can replay")
    parser.add_argument("--json", type=Path, required=True, metavar="OUT", help="Write every test to this new file")
    args, pytest_args = parser.parse_known_args()
    with python_baseline.results_file(parser, args.json) as write:
        later = set().union(*(beyond(goldfish_reference.load(deck).context) for deck in goldfish_reference.DECKS))
        inventory = Inventory()
        # The tests import the exporter by this name: they are given the one watched here.
        with (patch.dict(sys.modules, {"scripts.export_simulation_results": exporter}),
              patch.object(exporter, "simulate_goldfish_game", inventory.watch(exporter.simulate_goldfish_game))):
            inventory.begin()
            code = pytest.main([*(pytest_args or TESTS), "-q", "-p", "no:cacheprovider"], [inventory])
        if code:
            sys.exit(f"the tests ended with {code!r}: {inventory.failed}")
        tests = {}
        for test, games in inventory.games.items():
            group, why = group_of(games, later)
            _, others, tables = map(sorted, parted(games))
            tests[test] = {"group": group, "for": why, "games": len(games),
                           "refused": sum(game["refusal"] is not None for game in games), "tables_changed": tables,
                           "also_replaced": others, "deal_pinned": all(game["pinned"] for game in games),
                           "deck_is_dealt": all(game["deck_is_dealt"] for game in games)}
        write({"command": " ".join(["python", *sys.argv]), "later_decks_have": sorted(later),
               "tests": tests})
        print(f"\n{len(tests)} tests play a whole game, {sum(test['games'] for test in tests.values())} games")
        for group in GROUPS:
            of = [test for test in tests.values() if test["group"] == group]
            print(f"{group}: {len(of)} tests, {sum(test['games'] for test in of)} games, "
                  f"{sum(test['refused'] for test in of)} refused by the encoder; tests with none refused: "
                  f"{sum(not test['refused'] for test in of)}")
            for key in ("for", "tables_changed", "also_replaced"):
                print(f"  {key}: {dict(Counter(each for test in of for each in test[key]).most_common())}")
        print("tests with a game whose hand and library are not its decklist:",
              sum(not test["deck_is_dealt"] for test in tests.values()))
        for group in ("now", "later", "schema", "unpinned"):
            print(f"\n{group}:", *(f"  {name.split('::', 1)[1]}: {test['games']} games {test['for']} "
                                   f"{test['tables_changed'] or ''} {test['also_replaced'] or ''}"
                                   for name, test in tests.items()
                                   if test["group"] == group), sep="\n")


if __name__ == "__main__":
    main()
