"""The answer of figures on the adapter's side (adapter/goldfish_wire.py, "The answer
of figures"): what of a request and of an answer is refused (goldfish_figures.py),
and the exporter's chunk made of the figures (goldfish_merge.py). Python's own games,
and a stand-in for a binary that sends figures (goldfish_stand_in.py), are what it is
run on; test_goldfish_figures_blood.py runs the Blood ones.

    uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_goldfish_figures.py
"""

import copy
import json
import re
import sys
from collections import Counter
from collections.abc import Callable
from dataclasses import asdict, replace
from typing import NamedTuple

import pytest

import goldfish_fields
import goldfish_figures
import goldfish_merge
import goldfish_reference
import goldfish_run
import goldfish_stand_in
import goldfish_wire
import run
from goldfish_records import GOLDFISH_GAMES, canon, published
from goldfish_schema import Refused
from goldfish_tables import AssemblyLine, ComboLine, Piece, Tables, tables_of
from goldfish_wire import Answer, Dealt, Game, Orders, Request, Seeded, Start, audit_of, encode, request_of

DECKS = {deck_id: goldfish_reference.load(deck_id) for deck_id in goldfish_run.PLAYS[goldfish_run.BROODFIRE]}
TABLES_OF = {deck_id: tables_of(deck.decklist, deck.context, deck.threshold) for deck_id, deck in DECKS.items()}
ANVIL = TABLES_OF["anvil-chorus"]


# --- Four games by hand ---

# A deck of two assembly lines and a combo line, of games of three turns: a board is meaningful from a pressure of 4, or
# of 3 with the commander, and 6 damage is lethal.
FREE = replace(ANVIL.cards[0].cost, **{mana: 0 for mana in vars(ANVIL.cards[0].cost)})
SMALL = replace(ANVIL, turns=3, meaningful_pressure=4, lethal_damage=6,
                assembly_lines=[AssemblyLine(slots=[[0]], fetches=[]), AssemblyLine(slots=[[1]], fetches=[])],
                combo_lines=[ComboLine(pieces=[Piece(card=2, cost=FREE, cast_from_hand=False, supplies=[])], ready=[],
                                       haste_static=[], haste_equip=[], haste_instants=[])])
NO_COMBO = replace(SMALL, combo_lines=[])
# Lands, ramp, threats, mana, pressure, combat, damage so far; the commander, a threat, a meaningful board, lethal
# damage, a combo.
RECORDS = [
    {"shuffles": 1, "turns": [[1, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0],
                              [2, 1, 1, 3, 3, 0, 0, 1, 1, 1, 0, 0],
                              [3, 1, 2, 4, 7, 3, 3, 1, 1, 1, 0, 1]], "assembly": [3, None], "work": None},
    {"shuffles": 1, "turns": [[1, 1, 0, 2, 0, 0, 0, 0, 0, 0, 0, 0],
                              [1, 1, 0, 2, 2, 0, 0, 0, 0, 0, 0, 0],
                              [2, 1, 1, 3, 3, 2, 2, 0, 1, 0, 0, 0]], "assembly": [None, None], "work": None},
    {"shuffles": 3, "turns": [[0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
                              [1, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0],
                              [1, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0]], "assembly": [None, None], "work": None},
    {"shuffles": 2, "turns": [[1, 1, 1, 3, 5, 1, 1, 1, 1, 1, 0, 0],
                              [2, 1, 2, 4, 9, 5, 6, 1, 1, 1, 1, 1],
                              [3, 2, 2, 6, 9, 5, 11, 1, 1, 1, 1, 1]], "assembly": [2, 1], "work": None}]
FIGURES = {
    "games": 4,
    "lands": [{"values": [0, 1], "counts": [1, 3]}, {"values": [1, 2], "counts": [2, 2]},
              {"values": [1, 2, 3], "counts": [1, 1, 2]}],
    "ramp": [{"values": [0, 1], "counts": [2, 2]}, {"values": [0, 1], "counts": [1, 3]},
             {"values": [0, 1, 2], "counts": [1, 2, 1]}],
    "threats": [{"values": [0, 1], "counts": [3, 1]}, {"values": [0, 1, 2], "counts": [2, 1, 1]},
                {"values": [0, 1, 2], "counts": [1, 1, 2]}],
    "available_mana": [{"values": [0, 1, 2, 3], "counts": [1, 1, 1, 1]},
                       {"values": [1, 2, 3, 4], "counts": [1, 1, 1, 1]},
                       {"values": [1, 3, 4, 6], "counts": [1, 1, 1, 1]}],
    "pressure": [{"values": [0, 5], "counts": [3, 1]}, {"values": [0, 2, 3, 9], "counts": [1, 1, 1, 1]},
                 {"values": [0, 3, 7, 9], "counts": [1, 1, 1, 1]}],
    "combat": [{"values": [0, 1], "counts": [3, 1]}, {"values": [0, 5], "counts": [3, 1]},
               {"values": [0, 2, 3, 5], "counts": [1, 1, 1, 1]}],
    "cumulative_damage": [{"values": [0, 1], "counts": [3, 1]}, {"values": [0, 6], "counts": [3, 1]},
                          {"values": [0, 2, 3, 11], "counts": [1, 1, 1, 1]}],
    "commander_cast": [1, 2, 2], "first_threat": [1, 2, 3], "meaningful_board": [1, 2, 2], "lethal_proxy": [0, 1, 1],
    "combo_lethal": [0, 1, 2], "assembled": [[0, 1, 2], [1, 1, 1]]}
CHUNK = {
    "lands": {1: [0, 1, 1, 1], 2: [1, 1, 2, 2], 3: [1, 2, 3, 3]},
    "ramp": {1: [0, 0, 1, 1], 2: [0, 1, 1, 1], 3: [0, 1, 1, 2]},
    "threats": {1: [0, 0, 0, 1], 2: [0, 0, 1, 2], 3: [0, 1, 2, 2]},
    "available_mana": {1: [0, 1, 2, 3], 2: [1, 2, 3, 4], 3: [1, 3, 4, 6]},
    "pressure": {1: [0, 0, 0, 5], 2: [0, 2, 3, 9], 3: [0, 3, 7, 9]},
    "combat": {1: [0.0, 0.0, 0.0, 1.0], 2: [0.0, 0.0, 0.0, 5.0], 3: [0.0, 2.0, 3.0, 5.0]},
    "cumulative_damage": {1: [0.0, 0.0, 0.0, 1.0], 2: [0.0, 0.0, 0.0, 6.0], 3: [0.0, 2.0, 3.0, 11.0]},
    "commander_cast": Counter({1: 1, 2: 2, 3: 2}), "first_threat": Counter({1: 1, 2: 2, 3: 3}),
    "meaningful_board": Counter({1: 1, 2: 2, 3: 2}), "lethal_proxy": Counter({1: 0, 2: 1, 3: 1}),
    "combo_lethal": Counter({1: 0, 2: 1, 3: 2}), "table_kill": Counter(),
    "combo_assembled": [{1: 0, 2: 1, 3: 2}, {1: 1, 2: 1, 3: 1}]}
FOUR = Seeded(seed=1, games=4)


@pytest.fixture
def binary(tmp_path):
    """What makes a stand-in that reads a request and prints ``said``, whatever was asked."""
    def made(said, chunks: int = 1):
        script = tmp_path / "goldfish"
        text = said if isinstance(said, str) else json.dumps(said)
        timers = "".join(f"chunk {index} loop_ns 5\n" for index in range(chunks))
        script.write_text(f"#!{sys.executable}\nimport json, sys\njson.load(sys.stdin)\n"
                          f"sys.stdout.write({text!r}); sys.stderr.write({timers!r})\n")
        script.chmod(0o755)
        return script
    return made


def one(figures: dict, **more) -> dict:
    return {"version": 1, "chunks": [figures]} | more


def edited(edit: Callable) -> dict:
    figures = copy.deepcopy(FIGURES)
    return edit(figures) or figures


def test_the_figures_and_the_chunk_of_four_games_by_hand(binary, monkeypatch):
    # Not reached end to end: a chunk of a binary's is too long to be written by hand.
    assert goldfish_stand_in.figures_of(RECORDS) == FIGURES     # the reference that the other tests use
    found = goldfish_run.played(binary(one(FIGURES)), request_of(SMALL, [FOUR], answer="figures"))
    assert found.loop_ns == [5]
    [figures] = found.answer.chunks
    assert asdict(figures) == FIGURES
    monkeypatch.setattr(goldfish_reference.exporter, "NUM_TURNS", 3)
    assert canon(goldfish_merge.chunk_of_figures(figures)) == canon(CHUNK)
    # And the records' chunk is that one, its lists sorted.
    games = [Game(**game) for game in RECORDS]
    assert canon(goldfish_merge.in_order(goldfish_merge.chunk_of(games))) == canon(CHUNK)
    assert canon(goldfish_merge.chunk_of(games)) != canon(CHUNK)


def test_figures_of_other_turns_than_the_exporters_make_no_chunk():
    # Not reached end to end: every caller is inside ``playing_from`` where the turns are not the export's.
    with pytest.raises(ValueError, match="zip"):
        goldfish_merge.chunk_of_figures(goldfish_figures.figures_from(FIGURES))


# --- The request ---


def test_what_an_answer_of_records_is_asked_with_is_what_it_was():
    # Not reached end to end: a binary says what it plays, not what it read. One from before figures reads no other key.
    plain, said = request_of(ANVIL, [FOUR]), request_of(ANVIL, [FOUR], answer="records", audit=None)
    assert encode(plain) == encode(said)
    assert list(json.loads(encode(plain))) == ["version", "trace", "tables", "chunks"]
    asked = json.loads(encode(request_of(ANVIL, [FOUR, FOUR], answer="figures")))
    assert (asked.pop("answer"), "audit" in asked) == ("figures", False)
    assert asked == json.loads(encode(request_of(ANVIL, [FOUR, FOUR])))
    audited = json.loads(encode(request_of(ANVIL, [FOUR, FOUR], answer="figures", audit=0)))
    assert (audited["answer"], audited["audit"]) == ("figures", 0)


@pytest.mark.parametrize("asked, said", [
    (dict(answer="figure"), "the request: answer='figure' is not 'records' or 'figures'"),
    (dict(answer=None), "the request: answer=None is not 'records' or 'figures'"),
    (dict(answer=""), "the request: answer='' is not"), (dict(answer=True), "the request: answer=True is not"),
    (dict(answer=["figures"]), "the request: answer=['figures'] is not"),
    (dict(answer="figures", trace="digest"), "answer: figures, which hold no work, with the trace 'digest'"),
    (dict(answer="figures", trace="full"), "answer: figures, which hold no work, with the trace 'full'"),
    (dict(audit=0), "audit: of chunk 0, with the answer 'records'"),
    (dict(answer="figures", audit=1), "audit: 1 is not a place in 1 chunks"),
    (dict(answer="figures", audit=0, chunks=[]), "audit: 0 is not a place in 0 chunks"),
    (dict(answer="figures", audit=-1), "the request: audit=-1 is not"),
    (dict(answer="figures", audit=True), "the request: audit=True is not"),
    (dict(answer="figures", audit=0.0), "the request: audit=0.0 is not"),
    (dict(answer="figures", audit=[0]), "the request: audit=[0] is not")])
def test_a_request_for_no_answer_that_there_is_is_not_sent(binary, asked, said):
    # Not reached end to end: every caller asks for one that there is. The binary here would answer.
    made = dict(tables=SMALL, chunks=[FOUR], trace="off") | asked
    with pytest.raises(ValueError, match="^" + re.escape(said)):
        request_of(**made)
    with pytest.raises(ValueError, match="^" + re.escape(said)):
        goldfish_run.played(binary(one(FIGURES)), Request(**made))


def test_the_chunk_that_is_audited_by_default():
    # Not reached end to end: worked by hand. 14,599,011 is 16 times 912,438, and 3.
    assert [audit_of(14599011, 16), audit_of(14599027, 16), audit_of(14599012, 16), audit_of(5, 1)] == [3, 3, 4, 0]


# --- What is no answer of figures ---


def put(*path_and_value) -> Callable:
    """An edit of the figures: the value at the end of a path of keys and places."""
    *path, last, value = path_and_value

    def edit(figures):
        for key in path:
            figures = figures[key]
        figures[last] = value
    return edit


# Of another type or past a bound, which the walk refuses with the path to it; without the walk, taken.
OF_NO_KIND = {
    "a bool for a value": (put("ramp", 0, "values", 1, True), "ramp: 0: values: 1=True is not a whole number from 0"),
    "a float for a value": (put("combat", 1, "values", 1, 5.0), "combat: 1: values: 1=5.0 is not a whole number"),
    "a value below 0": (put("available_mana", 0, "values", 0, -1), "available_mana: 0: values: 0=-1 is not"),
    "a value of 32 bits": (put("available_mana", 2, "values", 3, 2**31),
                           "available_mana: 2: values: 3=2147483648 is not"),
    "a count of no game": (put("available_mana", 0, {"values": [0, 1, 2, 3, 4], "counts": [1, 1, 1, 1, 0]}),
                           "available_mana: 0: counts: 4=0 is not a whole number from 1"),
    "a float for a count": (put("available_mana", 0, "counts", 0, 1.0), "available_mana: 0: counts: 0=1.0 is not"),
    "a bool for a count": (put("lands", 0, "counts", 0, True), "lands: 0: counts: 0=True is not"),
    "a bool for the games of a turn": (put("commander_cast", 0, True), "commander_cast: 0=True is not"),
    "a float for the games of a turn": (put("combo_lethal", 2, 2.0), "combo_lethal: 2=2.0 is not"),
    "games below 0": (put("assembled", 0, 0, -1), "assembled: 0: 0=-1 is not"),
    "a float for the games": (put("games", 4.0), "games=4.0 is not a whole number from 1"),
}


@pytest.mark.parametrize("how", OF_NO_KIND)
def test_figures_of_another_type_or_past_a_bound(binary, monkeypatch, how):
    # Not reached end to end: a right binary writes none.
    edit, said = OF_NO_KIND[how]
    program, request = binary(one(edited(edit))), request_of(SMALL, [FOUR], answer="figures")
    with pytest.raises(Refused, match="^" + re.escape(f"the answer: chunks: 0: {said}")):
        goldfish_run.played(program, request)
    walk = goldfish_wire.held
    monkeypatch.setattr(goldfish_wire, "held", lambda where, value, kind: (
        value if where == "the answer" else walk(where, value, kind)))
    goldfish_run.played(program, request)


@pytest.mark.parametrize("answer, said", [
    ([], "the answer=[] is not"),
    ({"version": 1}, "the answer: keys that are not known: []; keys that are not there: ['chunks']"),
    ({"version": 2, "chunks": [FIGURES]}, "the answer: version=2 is not 1"),
    (one(FIGURES, more=0), "the answer: keys that are not known: ['more']"),
    (one(FIGURES, audit=None), "the answer: keys that are not known: ['audit']"),
    (one(FIGURES, audit={"chunk": 0, "games": RECORDS}), "the answer: keys that are not known: ['audit']"),
    (one(RECORDS), "the answer: chunks: 0="),               # what an answer of records holds
    (one(FIGURES | {"shuffles": 1}), "the answer: chunks: 0: keys that are not known: ['shuffles']"),
    (one({key: each for key, each in FIGURES.items() if key != "ramp"}),
     "the answer: chunks: 0: keys that are not known: []; keys that are not there: ['ramp']"),
    (one(FIGURES | {"lands": [[0, 1]] * 3}), "the answer: chunks: 0: lands: 0=[0, 1] is not"),
    (one(FIGURES | {"lands": [{"values": [0]}] * 3}), "the answer: chunks: 0: lands: 0: keys that are not known"),
    (one(FIGURES | {"assembled": [0, 0]}), "the answer: chunks: 0: assembled: 0=0 is not a list"),
    ({"version": 1, "chunks": []}, "the answer: the figures of 0 chunks, not of 1"),
    ({"version": 1, "chunks": [FIGURES] * 2}, "the answer: the figures of 2 chunks, not of 1")],
    ids=str)
def test_an_answer_of_another_shape(binary, answer, said):
    # Not reached end to end, as above.
    with pytest.raises(ValueError, match="^" + re.escape(said)):
        goldfish_run.played(binary(answer), request_of(SMALL, [FOUR], answer="figures"))


def test_figures_that_say_something_twice(binary):
    # Not reached end to end, as above.
    text = json.dumps(one(FIGURES))
    for key in ("version", "games", "lands", "values", "assembled"):
        twice = re.sub(f'"{key}": ', f'"{key}": 1, "{key}": ', text, count=1)
        assert twice != text
        with pytest.raises(ValueError, match="a key is there twice"):
            goldfish_run.played(binary(twice), request_of(SMALL, [FOUR], answer="figures"))


# --- What no chunk of games gives, a rule at a time ---


def histogram(*sorted_values: int) -> dict:
    values = sorted(set(sorted_values))
    return {"values": values, "counts": [sorted_values.count(value) for value in values]}


def by(**changes) -> Callable:
    """An edit: by field, by turn from 1, the values of the four games, or how many games."""
    def edit(figures):
        for field, turns in changes.items():
            for turn, value in turns.items():
                figures[field][turn - 1] = histogram(*value) if isinstance(value, tuple) else value
    return edit


class Wrong(NamedTuple):
    rule: str           # of goldfish_figures.RULES, the one that refuses it and no other does
    edit: Callable
    said: str
    tables: Tables = SMALL


NEVER = "never_behind_the_turn_before"
WRONG = {
    "a game too few": Wrong("the_games_asked_for", lambda _: goldfish_stand_in.figures_of(RECORDS[:3]),
                            "games: 3, not the 4 asked for"),
    "a turn more": Wrong("the_turns_and_lines_of_the_tables", lambda figures: figures["available_mana"].append(
        histogram(9, 9, 9, 9)), "available_mana: 4 turns, not 3"),
    "a turn less of a count": Wrong("the_turns_and_lines_of_the_tables", put("combo_lethal", [0, 1]),
                                    "combo_lethal: 2 turns, not 3"),
    "a turn less of a line": Wrong("the_turns_and_lines_of_the_tables", put("assembled", 1, [1, 1]),
                                   "assembled, line 1: 2 turns, not 3"),
    "a line more": Wrong("the_turns_and_lines_of_the_tables", lambda figures: figures["assembled"].append([0, 0, 0]),
                         "assembled: 3 lines, not 2"),
    "a line less": Wrong("the_turns_and_lines_of_the_tables", put("assembled", [[0, 1, 2]]),
                         "assembled: 1 lines, not 2"),
    "a value with no count": Wrong("a_count_for_each_value", put("available_mana", 0, "values", [0, 1, 2, 3, 4]),
                                   "available_mana of turn 1: 5 values and 4 counts"),
    "a count with no value": Wrong("a_count_for_each_value", put("available_mana", 1, "values", [1, 2, 3]),
                                   "available_mana of turn 2: 3 values and 4 counts"),
    "values that fall": Wrong("values_that_rise", put("available_mana", 0, "values", [1, 0, 2, 3]),
                              "available_mana of turn 1: values that do not rise"),
    "a value twice": Wrong("values_that_rise", put("available_mana", 2, "values", [1, 3, 3, 6]),
                           "available_mana of turn 3: values that do not rise"),
    "a game in no count": Wrong("counts_of_every_game", put("available_mana", 1, "counts", [1, 1, 1, 2]),
                                "available_mana of turn 2: counts of 5 games, not of 4"),
    "more games than there are": Wrong("no_more_than_the_games", by(combo_lethal={3: 5}),
                                       "combo_lethal of turn 3: 5 games of 4"),
    "more games than there are, of a line": Wrong("no_more_than_the_games", put("assembled", 1, [1, 1, 5]),
                                                  "assembled, line 1, of turn 3: 5 games of 4"),
    "a commander who leaves": Wrong("what_stays_true", by(commander_cast={3: 1}),
                                    "commander_cast of turn 3: 1, after 2 the turn before"),
    "a combo that leaves": Wrong("what_stays_true", by(combo_lethal={2: 2, 3: 1}),
                                 "combo_lethal of turn 3: 1, after 2 the turn before"),
    "a line that comes apart": Wrong("what_stays_true", put("assembled", 0, [0, 2, 1]),
                                     "assembled, line 0, of turn 3: 1, after 2 the turn before"),
    "a board that is no longer meaningful": Wrong("what_stays_true", by(meaningful_board={2: 3}),
                                                  "meaningful_board of turn 3: 2, after 3 the turn before"),
    "a combo of a deck with none": Wrong("no_combo_without_a_line", lambda _: None,
                                         "combo_lethal: [0, 1, 2], of a deck with no combo line", NO_COMBO),
    "a first threat too few": Wrong("a_threat_where_one_is_out", by(first_threat={2: 1}),
                                    "first_threat of turn 2: 1, not the 2 games with a threat"),
    "a lethal game too many": Wrong("lethal_from_the_damage_on", by(lethal_proxy={3: 2}),
                                    "lethal_proxy of turn 3: 2, not the 1 games with 6 damage"),
    "a first combat of another damage": Wrong("the_first_combat_is_all_the_damage", by(combat={1: (0, 0, 0, 2)}),
                                              "cumulative_damage of turn 1: not that of its combat"),
    "damage that does not add up": Wrong("damage_adds_up", by(cumulative_damage={3: (0, 2, 4, 11)}),
                                         "cumulative_damage of turn 3: 17 in all, not 6 and the 10 of its combat"),
    "lands that leave": Wrong(NEVER, by(lands={3: (0, 2, 3, 3)}), "lands of turn 3: a game of fewer than any"),
    "ramp that leaves": Wrong(NEVER, by(ramp={3: (0, 0, 1, 2)}), "ramp of turn 3: a game of fewer than any"),
    "a threat that leaves": Wrong(NEVER, by(threats={3: (0, 1, 1, 1)}), "threats of turn 3: a game of fewer than any"),
    "pressure that falls": Wrong(NEVER, by(pressure={3: (0, 3, 7, 8)}), "pressure of turn 3: a game of fewer than any"),
    "damage that falls": Wrong(NEVER, by(cumulative_damage={3: (1, 5, 5, 5)}, lethal_proxy={3: 0}),
                               "cumulative_damage of turn 3: a game of fewer than any"),
    "less damage than a combat": Wrong("damage_holds_its_combat", by(cumulative_damage={3: (0, 1, 4, 11)}),
                                       "cumulative_damage of turn 3: a game of less than any of its combat's"),
    "too little damage of the least": Wrong(
        "the_least_damage", by(combat={1: (1, 1, 1, 1), 3: (1, 1, 1, 5)}, cumulative_damage={
            1: (1, 1, 1, 1), 2: (1, 1, 1, 6), 3: (1, 2, 3, 11)}),
        "cumulative_damage of turn 3: a game of 1, less than the least before and the least of its combat, 2"),
    "too much damage of the most": Wrong(
        "the_most_damage", by(combat={1: (0, 0, 0, 0), 2: (0, 0, 3, 3), 3: (0, 0, 3, 3)}, cumulative_damage={
            1: (0, 0, 0, 0), 2: (0, 0, 3, 3), 3: (0, 0, 3, 9)}, lethal_proxy={2: 0, 3: 1}),
        "cumulative_damage of turn 3: a game of 9, more than the most before and the most of its combat, 6"),
    # Turn 3's two of a pressure of 4 alone; its two of two threats; and three of 3, all with the commander.
    "too few meaningful boards for the pressure": Wrong(
        "meaningful_boards", by(threats={3: (0, 1, 1, 2)}, meaningful_board={2: 1, 3: 1}),
        "meaningful_board of turn 3: 1, not 2 to "),
    "too few meaningful boards for the threats": Wrong(
        "meaningful_boards", by(pressure={3: (0, 3, 3, 9)}, meaningful_board={2: 1, 3: 1}),
        "meaningful_board of turn 3: 1, not 2 to "),
    "too few meaningful boards for the commander": Wrong(
        "meaningful_boards", by(commander_cast={3: 4}), "meaningful_board of turn 3: 2, not 3 to 4"),
    "more meaningful boards than a pressure of one less": Wrong(
        "meaningful_boards", by(meaningful_board={1: 2}), "meaningful_board of turn 1: 2, not 1 to 1"),
    "more meaningful boards than the commander explains": Wrong(
        "meaningful_boards", by(pressure={1: (0, 0, 3, 5)}, commander_cast={1: 0}, meaningful_board={1: 2}),
        "meaningful_board of turn 1: 2, not 1 to 1"),
}


def test_every_rule_has_a_wrong_summary():
    # Not reached end to end: a rule missing here would have no test.
    assert {wrong.rule for wrong in WRONG.values()} == {rule.__name__ for rule in goldfish_figures.RULES}


def test_each_statement_that_makes_a_rule_true_is_in_the_port():
    # Not reached end to end: a change of the port that keeps every game may take one away, and the rule is then to be
    # read again. The comments of the rules quote them.
    def words(text: str) -> str:
        return " ".join(text.split())
    source = (run.EXPERIMENT / "adapter" / "goldfish_figures.py").read_text().split("# --- The rules ---")[1]
    comments = words(" ".join(line.removeprefix("#") for line in source.splitlines() if line.startswith("#")))
    port = words(" ".join(file.read_text() for file in (run.EXPERIMENT / "goldfish").glob("*.blood")))
    quoted = re.findall('"([^"]+)"', comments)
    assert len(quoted) > 15
    assert [statement for statement in quoted if statement not in port] == []


@pytest.mark.parametrize("how", WRONG)
def test_figures_that_no_games_give(binary, monkeypatch, how):
    # Not reached end to end: a right binary gives none. Each is refused by its one rule, and taken without it.
    rule, edit, said, tables = WRONG[how]
    program, request = binary(one(edited(edit))), request_of(tables, [FOUR], answer="figures")
    with pytest.raises(ValueError, match="^" + re.escape(f"chunk 0: {said}")):
        goldfish_run.played(program, request)
    others = tuple(each for each in goldfish_figures.RULES if each.__name__ != rule)
    assert len(others) == len(goldfish_figures.RULES) - 1
    monkeypatch.setattr(goldfish_figures, "RULES", others)
    goldfish_run.played(program, request)


def test_the_chunk_with_a_fault_is_named(binary):
    # Not reached end to end, as above.
    said = {"version": 1, "chunks": [FIGURES, FIGURES, edited(by(first_threat={1: 0}))]}
    with pytest.raises(ValueError, match="^chunk 2: first_threat of turn 1"):
        goldfish_run.played(binary(said, 3), request_of(SMALL, [FOUR] * 3, answer="figures"))


# --- The audit ---


@pytest.fixture
def of_three_turns(monkeypatch):
    monkeypatch.setattr(goldfish_reference.exporter, "NUM_TURNS", 3)


def audited(chunk: int = 1, games=RECORDS, **more) -> dict:
    return {"version": 1, "chunks": [FIGURES, FIGURES], "audit": {"chunk": chunk, "games": games} | more}


def test_an_audited_chunk_has_its_games(binary, of_three_turns):
    # Not reached end to end: the stand-in's, below, and the binaries' are no games by hand.
    request = request_of(SMALL, [FOUR, FOUR], answer="figures", audit=1)
    found = goldfish_run.played(binary(audited(), 2), request).answer
    assert (found.audit.chunk, list(map(asdict, found.audit.games))) == (1, RECORDS)


AUDITS = {
    "no records": (one(FIGURES) | {"chunks": [FIGURES] * 2}, "the answer: keys that are not known: []; keys that are "
                                                             "not there: ['audit']"),
    "null": (audited() | {"audit": None}, "the answer: audit=None is not"),
    "another chunk's": (audited(0), "audit: the records of chunk 0, not of chunk 1"),
    "of a chunk that there is not": (audited(2), "audit: the records of chunk 2, not of chunk 1"),
    "of a chunk below 0": (audited(-1), "the answer: audit: chunk=-1 is not"),
    "of a bool": (audited(True), "the answer: audit: chunk=True is not"),
    "of the chunk twice": (json.dumps(audited()).replace('"chunk": 1', '"chunk": 1, "chunk": 1'),
                           "a key is there twice"),
    "twice": (json.dumps(audited())[:-1] + f', "audit": {json.dumps(audited()["audit"])}}}', "a key is there twice"),
    "a list of two": (audited() | {"audit": [audited()["audit"]] * 2}, "the answer: audit=[{"),
    "a game too few": (audited(games=RECORDS[:3]), "audit: 3 games, not the 4 of chunk 1"),
    "a game too many": (audited(games=[*RECORDS, RECORDS[0]]), "audit: 5 games, not the 4 of chunk 1"),
    "a game that no game gives": (audited(games=[*RECORDS[:3], RECORDS[3] | {"shuffles": 0}]),
                                  "chunk 1, game 3: shuffles: 0, not one of [1, 2, 3]"),
    "a game of another type": (audited(games=[*RECORDS[:3], RECORDS[3] | {"shuffles": True}]),
                               "the answer: audit: games: 3: shuffles=True is not"),
    "figures of another field": (audited() | {"chunks": [FIGURES, FIGURES | {"lands": FIGURES["ramp"]}]},
                                 "chunk 1: lands, which are not those of its records"),
    "a count of another line": (audited() | {"chunks": [FIGURES, FIGURES | {"assembled": FIGURES["assembled"][::-1]}]},
                                "chunk 1: combo_assembled, which are not those of its records"),
    "another game's records": (audited(games=[*RECORDS[:3], RECORDS[0]]),
                               "chunk 1: ramp, which are not those of its records"),
}


@pytest.mark.parametrize("how", AUDITS)
def test_an_audit_that_is_not_what_was_asked_for(binary, of_three_turns, how):
    # Not reached end to end: a right binary sends none.
    said, words = AUDITS[how]
    with pytest.raises(ValueError, match="^" + re.escape(words)):
        goldfish_run.played(binary(said, 2), request_of(SMALL, [FOUR, FOUR], answer="figures", audit=1))


def test_what_an_audit_sees_and_the_figures_alone_do_not(binary, of_three_turns):
    # Not reached end to end, as above: the controls of the last three. Without the audit each is taken; so is one of
    # another chunk than the audited one.
    crossed = FIGURES | {"assembled": FIGURES["assembled"][::-1]}
    for chunks, audit in (([FIGURES, crossed], None), ([crossed, FIGURES], 1)):
        said = {"version": 1, "chunks": chunks} | ({"audit": audited()["audit"]} if audit else {})
        goldfish_run.played(binary(said, 2), request_of(SMALL, [FOUR, FOUR], answer="figures", audit=audit))


# --- Python's own games ---


@pytest.fixture(scope="module")
def stand_in(tmp_path_factory):
    return goldfish_stand_in.script(tmp_path_factory.mktemp("stand-in"),
                                    run.binary_of(goldfish_run.BROODFIRE, stages=goldfish_run.STAGES))


def the_same(answer, games: list[list[Game]]) -> None:
    """The exporter's chunks of the figures are those of the games, sorted: by value, by type, and chunk by chunk."""
    assert len(answer.chunks) == len(games)
    for number, (figures, chunk) in enumerate(zip(answer.chunks, games)):
        assert canon(goldfish_merge.chunk_of_figures(figures)) == canon(
            goldfish_merge.in_order(goldfish_merge.chunk_of(chunk))), f"chunk {number}"


@pytest.mark.parametrize("deck_id", DECKS)
def test_the_published_figures_by_way_of_a_chunks(stand_in, deck_id, monkeypatch):
    monkeypatch.setattr(goldfish_reference.exporter, "GOLDFISH_GAMES", GOLDFISH_GAMES)      # a setting
    deck, tables, seeded = DECKS[deck_id], TABLES_OF[deck_id], goldfish_reference.export_chunks(GOLDFISH_GAMES)
    games, orders = map(list, zip(*(goldfish_reference.play(deck, chunk) for chunk in seeded)))
    recorded = goldfish_run.played(stand_in, request_of(tables, orders, answer="figures")).answer
    the_same(recorded, games)
    expected = published(deck)
    assert json.dumps(goldfish_merge.sections(deck, recorded.chunks)) == expected
    # A chunk of either kind; and one in another's place is seen.
    assert json.dumps(goldfish_merge.sections(deck, [*recorded.chunks[:8], *games[8:]])) == expected
    if GOLDFISH_GAMES > 160:        # of fewer, a chunk may be of the same figures as the next
        one = next(one for one in range(15) if len(games[one]) == len(games[one + 1]))
        with_one_twice = [*recorded.chunks[:one], recorded.chunks[one + 1], *recorded.chunks[one + 1:]]
        assert json.dumps(goldfish_merge.sections(deck, with_one_twice)) != expected
    # The binary's own shuffles, each kind of answer, and the audit by the default choice.
    audit = audit_of(seeded[0].seed, len(seeded))
    own = goldfish_run.played(stand_in, request_of(tables, seeded, answer="figures", audit=audit)).answer
    records = goldfish_run.played(stand_in, request_of(tables, seeded)).answer
    assert type(records) is Answer and own.audit.chunk == audit
    the_same(own, records.chunks)
    assert own.audit.games == records.chunks[audit]


@pytest.mark.parametrize("deck_id", DECKS)
def test_each_kind_of_deal_a_chunk_of_one_game_and_no_chunk(stand_in, deck_id):
    deck, tables = DECKS[deck_id], TABLES_OF[deck_id]
    games, orders = goldfish_reference.play(deck, Seeded(seed=5, games=30))
    kept = [game[0] for game in orders.games if len(game) == 1]
    hands = Dealt(games=[Start(hand=order[:-8:-1], library=order[:-7]) for order in kept])
    dealt, _ = goldfish_reference.play(deck, hands)
    chunks = [orders, hands, *(Orders(games=[game]) for game in orders.games)]
    found = goldfish_run.played(stand_in, request_of(tables, chunks, answer="figures", audit=1)).answer
    the_same(found, [games, dealt, *([game] for game in games)])
    assert found.audit.games == dealt
    assert goldfish_run.played(stand_in, request_of(tables, [], answer="figures")).answer.chunks == []


@pytest.mark.parametrize("deck_id", DECKS)
@pytest.mark.parametrize("change", [dict(turns=0), dict(turns=1), dict(assembly_lines=[]), dict(combo_lines=[])],
                         ids=lambda change: "-".join(f"{field}-{value}" for field, value in change.items()))
def test_other_turns_and_no_lines(stand_in, deck_id, change):
    changed = replace(TABLES_OF[deck_id], **change)
    with goldfish_fields.playing_from(changed) as deck:
        games, orders = goldfish_reference.play(deck, Seeded(seed=1, games=20))
    found = goldfish_run.played(stand_in, request_of(changed, [orders], answer="figures", audit=0)).answer
    with goldfish_fields.playing_from(changed):
        the_same(found, [games])
    [figures] = found.chunks
    assert {len(figures.lands), len(figures.lethal_proxy)} == {changed.turns}
    assert list(map(len, figures.assembled)) == [changed.turns] * len(changed.assembly_lines)


@pytest.mark.parametrize("label", goldfish_run.WITHOUT_FIGURES)
def test_a_binary_from_before_figures_refuses_the_request(label):
    with pytest.raises(run.BloodError) as refusal:
        goldfish_run.played(run.binary_of(label, stages=goldfish_run.STAGES),
                            request_of(ANVIL, [Seeded(seed=1, games=1)], answer="figures"))
    assert refusal.value.returncode == run.REFUSED
    assert "answer" in refusal.value.message and len(refusal.value.message.splitlines()) == 1
