#!/usr/bin/env python3
"""Count the outcomes of every condition that Python's goldfish games can reach
(scripts/export_simulation_results.py), those inside a line among them, which
coverage does not see.

    uv run python experiments/blood-engine/bench/goldfish_reach.py --deck ID [--games N] --json OUT
    uv run --with pytest python experiments/blood-engine/bench/goldfish_reach.py --tests FILE ... [PYTEST_ARG ...]
        --json OUT

The functions that ``simulate_goldfish_game`` can reach are compiled again, in
memory, from a copy of their syntax tree in which each condition also counts
itself, and stand in the exporter's place while the export's chunks are played.
No file of the exporter is written. The games must be those of the exporter as it
is, records, questions and counts of work alike, or the script stops.

With --tests it is the games that these tests have Python play, all together; the
tests must pass. What they play from tables (``goldfish_fields.playing_from``) asks
a table in the place of ``spell_matches_reducer``, which is then not counted.
What a function is called for outside a game is counted in neither.

A site is one of these, with how often it gave each of its outcomes ("true" and
"false" but for a loop):
- operand   an operand of ``and`` or ``or``, each time it is read: a line with
            one ``and`` has two sites;
- choice    the condition of ``A if CONDITION else B``;
- filter    an ``if`` of a comprehension or a generator expression;
- if, while the statement's condition, each time it is read;
- for       a loop statement: "empty", no item; "exhausted", every item, one or
            more; and, only where the loop holds a ``break`` or a ``return`` that
            leaves it, or a ``yield`` after which nobody may ask for more, "left",
            before its end.
Not counted: a ``while`` left by ``break``; how many items a comprehension's own
loop had; an ``assert``; an exception and what catches it.
"""

import argparse
import ast
import enum
import functools
import inspect
import json
import os
import sys
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

import python_baseline

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "adapter"))

import goldfish_reference

exporter = goldfish_reference.exporter
SOURCE = inspect.getsource(exporter)
GAME = "simulate_goldfish_game"


def functions_of_a_game(source: str = SOURCE, start: str = GAME) -> dict[str, ast.AST]:
    """The functions and classes of ``source`` that a game can reach, by name:
    those named by ``start``, by those it names, and so on."""
    defined = {node.name: node for node in ast.parse(source).body if isinstance(node, (ast.FunctionDef, ast.ClassDef))}
    found, todo = {}, [start]
    while todo:
        name = todo.pop()
        if name not in found:
            found[name] = defined[name]
            todo += {node.id for node in ast.walk(defined[name]) if isinstance(node, ast.Name)} & defined.keys()
    return found


def can_be_left(loop: ast.For) -> bool:
    """Whether a ``break`` of its own, a ``return`` or a ``yield`` can end it before its last item."""
    def leaves(node: ast.AST, breaks: bool) -> bool:
        match node:
            case ast.Return() | ast.Yield():
                return True
            case ast.Break():
                return breaks
            case ast.FunctionDef():                 # its returns are its own
                return False
            case ast.For() | ast.While():           # and so are a loop's breaks, but in its ``else``
                return any(leaves(each, False) for each in node.body) or any(
                    leaves(each, breaks) for each in node.orelse)
        return any(leaves(each, breaks) for each in ast.iter_child_nodes(node))
    return any(leaves(each, True) for each in loop.body)


class Counting(ast.NodeTransformer):
    """Put a count of its outcomes into each condition of a tree."""

    def __init__(self, source: str, sites: list[dict]):
        self.source, self.sites = source, sites

    def site(self, kind: str, node: ast.expr, call: str = "saw_outcome", outcomes=("true", "false")) -> ast.expr:
        text = " ".join(ast.get_source_segment(self.source, node).split())
        self.sites.append({"function": self.function, "line": node.lineno, "column": node.col_offset, "kind": kind,
                           "text": text, "outcomes": dict.fromkeys(outcomes, 0)})
        counted = ast.Call(ast.Name(call, ast.Load()), [ast.Constant(len(self.sites) - 1), self.visit(node)], [])
        return ast.copy_location(counted, node)

    def visit_BoolOp(self, node):
        node.values = [self.site("operand", value) for value in node.values]
        return node

    def visit_IfExp(self, node):
        node.test = self.site("choice", node.test)
        node.body, node.orelse = self.visit(node.body), self.visit(node.orelse)
        return node

    def visit_comprehension(self, node):
        node.iter, node.ifs = self.visit(node.iter), [self.site("filter", test) for test in node.ifs]
        return node

    def visit_If(self, node):
        node.test = self.site(type(node).__name__.lower(), node.test)
        node.body, node.orelse = ([self.visit(each) for each in block] for block in (node.body, node.orelse))
        return node

    visit_While = visit_If

    def visit_For(self, node):
        outcomes = ("empty", "exhausted", *(["left"] if can_be_left(node) else []))
        node.iter = self.site("for", node.iter, "saw_items", outcomes)
        node.body, node.orelse = ([self.visit(each) for each in block] for block in (node.body, node.orelse))
        return node


@contextmanager
def counted(source: str = SOURCE, start: str = GAME) -> Iterator[list[dict]]:
    """The sites of the functions of ``source`` that ``start`` can reach, counted
    in each call of ``start`` while they stand in the exporter's place."""
    sites, under_way = [], []

    def saw_outcome(site: int, value):
        if under_way:
            sites[site]["outcomes"]["true" if value else "false"] += 1
        return value

    def saw_items(site: int, items: Iterable) -> Iterator:
        outcome = "empty"
        try:
            for item in items:
                outcome = "exhausted"
                yield item
        except GeneratorExit:           # the interpreter drops a loop's iterator as the loop is left
            outcome = "left"
            raise
        finally:
            # Not by ``+=``: a KeyError in a generator that is dropped would only be printed, and the count lost.
            if under_way:
                seen = sites[site]["outcomes"]
                seen[outcome] = seen.get(outcome, 0) + 1
    counting, body = Counting(source, sites), []
    for name, node in sorted(functions_of_a_game(source, start).items(), key=lambda item: item[1].lineno):
        # An enum made anew has members that are none of those that the exporter's tables (PIECE_SUPPLY) are keyed by.
        # The other classes a game reaches are safe to make anew: their objects are made in the game.
        if not isinstance(vars(exporter).get(name), enum.EnumType):
            counting.function = name
            body.append(counting.visit(node))
    code = compile(ast.fix_missing_locations(ast.Module(body, [])), "a counting copy of the exporter", "exec")
    with patch.dict(vars(exporter), {"saw_outcome": saw_outcome, "saw_items": saw_items}):
        exec(code, vars(exporter))
        game = vars(exporter)[start]

        @functools.wraps(game)
        def counted_game(*args):
            under_way.append(True)
            try:
                return game(*args)
            finally:
                under_way.pop()
        vars(exporter)[start] = counted_game
        yield sites


def reach(deck_id: str, games: int, source: str = SOURCE) -> dict:
    deck = goldfish_reference.load(deck_id)
    chunks = goldfish_reference.export_chunks(games)
    expected = [goldfish_reference.play(deck, chunk, "digest") for chunk in chunks]
    with counted(source) as sites:
        found = [goldfish_reference.play(deck, chunk, "digest") for chunk in chunks]
    if found != expected:
        sys.exit(f"{deck_id}: the counting copy plays other games than the exporter")
    return {"deck": deck_id, "games": games, "seeds": [chunk.seed for chunk in chunks], "sites": sites}


def reach_of_tests(pytest_args: list[str]) -> dict:
    """The sites of the games that the tests play. The exporter's own tests, where one imports them, are given this
    exporter."""
    import pytest
    with patch.dict(sys.modules, {"scripts.export_simulation_results": exporter}), counted() as sites:
        code = pytest.main([*pytest_args, "-q", "-p", "no:cacheprovider"])
    if code:
        sys.exit(f"the tests ended with {code!r}")
    [games] = [site for site in sites if site["function"] == GAME and site["text"] == "range(1, NUM_TURNS + 1)"]
    return {"deck": "the tests' decks", "games": sum(games["outcomes"].values()), "sites": sites}


def show(report: dict) -> None:
    """The counts by kind, and each site read that did not give every outcome."""
    inline = ("operand", "choice", "filter")
    for name, kinds in (("in a line", inline), ("statements", ("if", "while", "for"))):
        sites = [site for site in report["sites"] if site["kind"] in kinds]
        read = [site for site in sites if any(site["outcomes"].values())]
        full = sum(all(site["outcomes"].values()) for site in read)
        print(f"{report['deck']}, {report['games']} games, {name}: {len(sites)} sites in reach, {len(read)} read, "
              f"{full} with every outcome, {len(read) - full} without one or more")
    for site in report["sites"]:
        seen = {outcome: count for outcome, count in site["outcomes"].items() if count}
        if seen and (unseen := [outcome for outcome in site["outcomes"] if outcome not in seen]):
            print(f"  {site['line']}:{site['column']} {site['function']}, {site['kind']}, "
                  f"never {' nor '.join(unseen)} "
                  f"({', '.join(f'{outcome} {count}' for outcome, count in seen.items())}): {site['text'][:100]}")


def main():
    parser = argparse.ArgumentParser(description="Count the outcomes of the conditions a goldfish game reads")
    what = parser.add_mutually_exclusive_group(required=True)
    what.add_argument("--deck", choices=goldfish_reference.DECKS)
    what.add_argument("--tests", nargs="+", metavar="FILE", help="The games of these tests, not a deck's")
    parser.add_argument("--games", type=python_baseline.positive, default=exporter.GOLDFISH_GAMES,
                        help="Games, over the export's 16 chunks (default: the export's 10000)")
    parser.add_argument("--json", type=Path, required=True, metavar="OUT", help="Write every site to this new file")
    args, others = parser.parse_known_args()
    if others and not args.tests:
        parser.error(f"unrecognized arguments: {' '.join(others)}")
    with python_baseline.results_file(parser, args.json) as write:
        load = os.getloadavg()
        report = {"command": " ".join(["python", *sys.argv]), "loadavg_before": load,
                  **(reach_of_tests([*args.tests, *others]) if args.tests else reach(args.deck, args.games))}
        write(report)
        show(report)


if __name__ == "__main__":
    main()
