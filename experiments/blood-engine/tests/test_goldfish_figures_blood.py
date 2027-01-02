"""The Blood binaries that send a chunk's figures (goldfish/, adapter/goldfish_wire.py,
"The answer of figures"): the figures are those of Python's own games, and of the same
binary's records, and what is no request for them is refused.

They run each of ``goldfish_run.WITH_FIGURES``, the labels of ``STAGES`` that are not in
``WITHOUT_FIGURES``. The further games are bench/goldfish_parity.py's.

    uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_goldfish_figures_blood.py
"""

import json
import re
import subprocess
from collections.abc import Iterator
from dataclasses import asdict, replace
from pathlib import Path
from typing import NamedTuple

import pytest

import goldfish_decks
import goldfish_fields
import goldfish_merge
import goldfish_reference
import goldfish_run
import run
from goldfish_records import GOLDFISH_GAMES, RANDOM_DECKS, canon, published
from goldfish_stand_in import figures_of
from goldfish_tables import Tables, tables_of
from goldfish_wire import Dealt, FiguresAnswer, Game, Orders, Seeded, Start, audit_of, encode, request_of


class Plays(NamedTuple):
    """A deck that a binary plays."""
    label: str
    deck: goldfish_reference.Deck
    tables: Tables

    @property
    def binary(self) -> Path:
        return run.binary_of(self.label, stages=goldfish_run.STAGES)

    def figures(self, chunks: list, tables: Tables | None = None, audit: int | None = None) -> FiguresAnswer:
        return goldfish_run.played(self.binary, request_of(
            tables or self.tables, chunks, answer="figures", audit=audit)).answer

    def records(self, chunks: list, tables: Tables | None = None) -> list[list[Game]]:
        return goldfish_run.played(self.binary, request_of(tables or self.tables, chunks)).answer.chunks


DECKS = {deck_id: goldfish_reference.load(deck_id) for deck_id in dict.fromkeys(
    deck_id for label in goldfish_run.WITH_FIGURES for deck_id in goldfish_run.PLAYS[label])}
PLAYS = [Plays(label, DECKS[deck_id], tables_of(DECKS[deck_id].decklist, DECKS[deck_id].context,
                                                DECKS[deck_id].threshold))
         for label in goldfish_run.WITH_FIGURES for deck_id in goldfish_run.PLAYS[label]]
DRAWS = {"anvil-chorus": ("at_random",), "zada-hedron-grinder": ("at_random", "with_lines", "short_of_a_colour"),
         "broodfire-hatchery": ("at_random", "with_lines", "short_of_a_colour", "with_engines")}


@pytest.fixture(scope="module", params=PLAYS, ids=lambda plays: f"{plays.label}-{plays.deck.deck_id}")
def plays(request):
    return request.param


@pytest.fixture(scope="module", params=goldfish_run.WITH_FIGURES)
def binary(request):
    return run.binary_of(request.param, stages=goldfish_run.STAGES)


def the_same(answer: FiguresAnswer, games: list[list[Game]]) -> None:
    """The exporter's chunks of the figures are those of the games, sorted: by value, by type, and chunk by chunk."""
    for number, (figures, chunk) in enumerate(zip(answer.chunks, games, strict=True)):
        assert canon(goldfish_merge.chunk_of_figures(figures)) == canon(
            goldfish_merge.in_order(goldfish_merge.chunk_of(chunk))), f"chunk {number}"


# --- The same games ---


def test_the_answer_before_the_adapter_reads_it(plays):
    """What the binary writes of Python's own games, against ``goldfish_stand_in.figures_of``, which sums them up apart
    from the adapter: a wrong number is seen here also where a rule of the adapter's would refuse it first."""
    games, orders = zip(*(goldfish_reference.play(plays.deck, Seeded(seed=seed, games=60)) for seed in (3, 4)))
    asked = encode(request_of(plays.tables, list(orders), answer="figures", audit=1))
    done = subprocess.run([plays.binary], input=asked, capture_output=True, encoding="utf-8", check=True)
    said, chunks = json.loads(done.stdout), [[asdict(game) for game in chunk] for chunk in games]
    for number, chunk in enumerate(chunks):
        found, expected = said["chunks"][number], figures_of(chunk)
        assert found.keys() == expected.keys()
        assert {key: found[key] for key in found if found[key] != expected[key]} == {}, f"chunk {number}"
    assert said == {"version": 1, "chunks": list(map(figures_of, chunks)), "audit": {"chunk": 1, "games": chunks[1]}}


def test_the_exports_games_and_the_published_figures(plays, monkeypatch):
    # A setting: how many games an export plays.
    monkeypatch.setattr(goldfish_reference.exporter, "GOLDFISH_GAMES", GOLDFISH_GAMES)
    seeded = goldfish_reference.export_chunks(GOLDFISH_GAMES)
    games, orders = map(list, zip(*(goldfish_reference.play(plays.deck, chunk) for chunk in seeded)))
    found = plays.figures(orders)
    the_same(found, games)
    assert json.dumps(goldfish_merge.sections(plays.deck, found.chunks)) == published(plays.deck)
    print(f"\n{plays.label}, {plays.deck.deck_id}: {GOLDFISH_GAMES} games in {len(orders)} chunks: each chunk's "
          "figures are those of Python's games, and the published figures are made of them")


def test_the_binarys_own_shuffles(plays):
    """The figures are of the games that the same binary sends as records, the audited chunk's among them."""
    seeded = goldfish_reference.export_chunks(GOLDFISH_GAMES)
    records, audit = plays.records(seeded), audit_of(seeded[0].seed, len(seeded))
    found = plays.figures(seeded, audit=audit)
    the_same(found, records)
    assert (found.audit.chunk, found.audit.games) == (audit, records[audit])
    assert plays.figures(seeded) == replace(found, audit=None)


def test_each_kind_of_deal_and_a_chunk_of_one_game(plays):
    seeded = Seeded(seed=5, games=60)
    games, orders = goldfish_reference.play(plays.deck, seeded)
    kept = [game[0] for game in orders.games if len(game) == 1]
    hands = Dealt(games=[Start(hand=order[:-8:-1], library=order[:-7]) for order in kept])
    dealt, _ = goldfish_reference.play(plays.deck, hands)
    alone = [Orders(games=[game]) for game in orders.games]     # no chunk leaves the next one anything
    chunks = [orders, hands, *alone, seeded, orders]
    for audit, expected in ((None, None), (0, games), (1, dealt), (2, games[:1]), (len(chunks) - 1, games)):
        found = plays.figures(chunks, audit=audit)
        the_same(found, [games, dealt, *([game] for game in games), *plays.records([seeded]), games])
        assert (found.audit and found.audit.games) == expected


@pytest.mark.parametrize("change", [dict(turns=0), dict(turns=1), dict(assembly_lines=[]), dict(combo_lines=[])],
                         ids=lambda change: "-".join(f"{field}-{value}" for field, value in change.items()))
def test_other_turns_and_no_lines(plays, change):
    changed = replace(plays.tables, **change)
    with goldfish_fields.playing_from(changed) as deck:
        games, orders = goldfish_reference.play(deck, Seeded(seed=1, games=20))
    found = plays.figures([orders, orders], changed, audit=1)
    with goldfish_fields.playing_from(changed):
        the_same(found, [games, games])


def drawn() -> Iterator:
    for plays in PLAYS:
        for draw in DRAWS[plays.deck.deck_id]:
            for seed in range(RANDOM_DECKS):
                yield pytest.param(plays, draw, seed, id=f"{plays.label}-{plays.deck.deck_id}-{draw}-{seed}")


@pytest.mark.parametrize("plays, draw, seed", list(drawn()))
def test_a_deck_drawn_at_random(plays, draw, seed):
    tables, games, orders = goldfish_decks.games_of(plays.deck.deck_id, draw, seed)
    found = plays.figures([orders], tables)
    with goldfish_fields.playing_from(tables):
        the_same(found, [games])


# --- Refusals: requests as no caller sends them, past the adapter's own checks ---


def raw(**more) -> dict:
    """A request of two chunks of anvil-chorus as JSON's values, with keys more or others."""
    return json.loads(encode(request_of(ANVIL, [Seeded(seed=1, games=2)] * 2))) | more


def answered(binary: Path, request: dict) -> subprocess.CompletedProcess:
    return subprocess.run([binary], input=json.dumps(request), capture_output=True, encoding="utf-8")


ANVIL = next(plays.tables for plays in PLAYS if plays.deck.deck_id == "anvil-chorus")
FIGURES = {"answer": "figures"}
FAULTS = {
    **{f"the answer {json.dumps(answer)}": ({"answer": answer}, "answer") for answer in (
        "figure", "", "Figures", "records,figures", None, True, 0, ["figures"], {"kind": "figures"}, {"figures": {}},
        {"figures": None})},
    **{f"figures with the trace {trace}": (FIGURES | {"trace": trace}, "answer") for trace in ("digest", "full")},
    **{f"the audit {json.dumps(audit)}": (FIGURES | {"audit": audit}, "audit") for audit in (
        2, 2**31, 2**63, 2**64 - 1, 2**64, -1, 0.0, 0.5, "", "0", None, True, [0], {"chunk": 0})},
    "an audit of no chunk": (FIGURES | {"audit": 0, "chunks": []}, "audit"),
    "an audit of an answer that is not said": ({"audit": 0}, "audit"),
    "an audit of records": ({"answer": "records", "audit": 0}, "audit"),
}


@pytest.mark.parametrize("how", FAULTS)
def test_a_refusal(binary, how):
    # Not reached through the adapter: it refuses each of them before it is sent.
    more, word = FAULTS[how]
    done = answered(binary, raw(**more))
    assert (done.returncode, done.stdout) == (run.REFUSED, ""), done.stderr
    assert len(done.stderr.splitlines()) == 1 and word in done.stderr       # before a chunk is played


@pytest.mark.parametrize("key, value", [("answer", '"figures"'), ("audit", "0")])
def test_a_key_that_is_there_twice(binary, key, value):
    # Not reached through the adapter: an object of its own cannot hold a key twice.
    text = json.dumps(raw(**FIGURES, audit=0))
    twice = text.replace(f'"{key}": {value}', f'"{key}": {value}, "{key}": {value}')
    assert len(twice) == len(text) + len(f'"{key}": {value}, ')
    done = subprocess.run([binary], input=twice, capture_output=True, encoding="utf-8")
    assert (done.returncode, done.stdout, len(done.stderr.splitlines())) == (run.REFUSED, "", 1)
    assert key in done.stderr


# The label that takes a trace or a role spelt as an object, as each has since step 2, and holds an audit to the number
# of chunks alone. The owner let it stay so and has the next one refuse both (2026-12-31; results-stage2.md, "Known,
# refused from the next label"): a new label runs the two tests that follow.
TAKES_AN_OBJECT = (goldfish_run.FIGURES,)


@pytest.mark.parametrize("field, value", [
    (field, {name: inside}) for field, name in (("trace", "off"), ("role", "tutor")) for inside in ({}, {"x": 1})])
@pytest.mark.parametrize("label", [label for label in goldfish_run.WITH_FIGURES if label not in TAKES_AN_OBJECT])
def test_a_name_that_is_spelt_as_an_object(label, field, value):
    # Not reached through the adapter: it writes a name as text.
    name = f'"{field}": "{next(iter(value))}"'
    plays, text = next((plays, text) for plays in PLAYS if plays.label == label
                       and name in (text := json.dumps(raw(tables=json.loads(encode(request_of(
                           plays.tables, [])))["tables"]))))
    spelt = text.replace(name, f'"{field}": {json.dumps(value)}', 1)
    done = subprocess.run([plays.binary], input=spelt, capture_output=True, encoding="utf-8")
    assert (done.returncode, done.stdout) == (run.REFUSED, ""), done.stderr
    assert len(done.stderr.splitlines()) == 1 and field in done.stderr


@pytest.mark.parametrize("label", [label for label in goldfish_run.WITH_FIGURES if label not in TAKES_AN_OBJECT])
def test_an_audit_past_the_contracts_bound(label):
    """Said before the number of chunks is looked at, which refuses it too where there are not that many: only the
    message tells the two apart in a request that is no larger than a test's."""
    # Not reached through the adapter: it refuses each before it is sent.
    binary = run.binary_of(label, stages=goldfish_run.STAGES)
    for audit, message in ((2**31, "audit: 2147483648 passes 2147483647\n"),
                           (2**64 - 1, "audit: 18446744073709551615 passes 2147483647\n"),
                           (2**31 - 1, "audit: 2147483647 is not a place in 2 chunks\n")):
        done = answered(binary, raw(**FIGURES, audit=audit))
        assert (done.returncode, done.stdout, done.stderr) == (run.REFUSED, "", message)


def test_another_version_is_said_before_an_answer_that_there_is_not(binary):
    # Not reached through the adapter: it writes its own version alone.
    done = answered(binary, raw(version=2, answer="figure", audit=None))
    assert (done.returncode, done.stdout) == (run.REFUSED, "")
    assert done.stderr == "a request of version 2: this binary reads version 1\n"


NO_REQUESTS = {     # the text, and what the refusal names
    "nothing": ("", ""), "a text cut short": ('{"version": 1, "trace": ', ""), "a list": ("[]", ""),
    "an object of nothing": ("{}", "version"),
    **{f"{key} not there": (json.dumps({name: value for name, value in raw(**FIGURES, audit=0).items()
                                        if name != key}), key) for key in ("version", "trace", "tables", "chunks")}}


@pytest.mark.parametrize("what", NO_REQUESTS)
def test_what_is_no_request_is_refused(binary, what):
    # Not reached through the adapter: it writes a whole request.
    text, named = NO_REQUESTS[what]
    done = subprocess.run([binary], input=text, capture_output=True, encoding="utf-8")
    assert (done.returncode, done.stdout) == (run.REFUSED, ""), done.stderr
    assert len(done.stderr.splitlines()) == 1 and named in done.stderr


def test_a_small_answer_as_it_is_written(binary):
    """Two games of no turn, by hand: nothing to count, and a list for the deck's one assembly line. And no chunk."""
    tables = raw()["tables"] | {"turns": 0}
    done = answered(binary, raw(tables=tables, chunks=[{"kind": "seeded", "seed": 1, "games": 2}], **FIGURES))
    assert done.returncode == 0 and re.fullmatch("chunk 0 loop_ns [0-9]+\n", done.stderr), done.stderr
    assert done.stdout == (
        '{"version":1,"chunks":[{"games":2,"lands":[],"ramp":[],"threats":[],"available_mana":[],"pressure":[],'
        '"combat":[],"cumulative_damage":[],"commander_cast":[],"first_threat":[],"meaningful_board":[],'
        '"lethal_proxy":[],"combo_lethal":[],"assembled":[[]]}]}')
    none = answered(binary, raw(chunks=[], **FIGURES))
    assert none.returncode == 0
    assert none.stderr == ""        # a line a chunk, and there is none
    assert none.stdout == '{"version":1,"chunks":[]}'


def test_what_is_right_beside_the_refusals(binary):
    plain = answered(binary, raw())
    said = answered(binary, raw(answer="records"))
    assert (plain.returncode, said.returncode, said.stdout) == (0, 0, plain.stdout)
    for more in ({}, {"audit": 0}, {"audit": 1}):
        done = answered(binary, raw(**FIGURES, **more))
        assert done.returncode == 0, done.stderr
        assert json.loads(done.stdout).keys() == {"version", "chunks", *(["audit"] if more else [])}


@pytest.mark.parametrize("audit", [{}, {"audit": 0}, {"audit": 2}])
def test_the_first_chunk_with_a_fault_is_named(binary, audit):
    """As with an answer of records: the timer lines of the chunks before it, its message, and no answer."""
    _, orders = goldfish_reference.play(DECKS["anvil-chorus"], Seeded(seed=1, games=3))
    first, *_, last = orders.games
    chunks = [{"kind": "orders", "games": games} for games in (
        [first, last], [first, [last[0][1:]]], [[last[0]] * 4])]
    figures, records = (answered(binary, raw(chunks=chunks, **more)) for more in (FIGURES | audit, {}))
    assert (figures.returncode, figures.stdout) == (records.returncode, records.stdout) == (run.REFUSED, "")
    assert len(figures.stderr.splitlines()) == 2
    timer, message = figures.stderr.splitlines()
    assert re.fullmatch("chunk 0 loop_ns [0-9]+", timer)
    assert message == records.stderr.splitlines()[-1]
    assert message.startswith("deal: game 1 ")
