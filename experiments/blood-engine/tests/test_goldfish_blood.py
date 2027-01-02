"""The Blood goldfish against Python's (goldfish/, adapter/goldfish_run.py): every
listed binary (``goldfish_run.STAGES``; -k LABEL picks one), on each deck that it plays
(``goldfish_run.PLAYS``).

    uv run --with pytest python -m pytest -v -s experiments/blood-engine/tests/test_goldfish_blood.py

Then other decks, to show what those decks' own games do not: their tables without one
field at a time, and with values drawn at random.

BLOOD_PARITY_GAMES sets the games a deck, the export's 10,000 at most: only those
are held to the committed figures, fewer to an export of as many run now.
BLOOD_RANDOM_DECKS sets how many decks are drawn at random (default: 40).
BLOOD_PYTHON_PROCESSES sets how many processes play Python's games of those, ahead
of their tests (default: 8; 0: none, each game is played in its test, where a
count of what Python does can see it).

Python plays its own seeded games; the binary plays the libraries that their
shuffles gave. A game is compared whole: every figure of every turn, the assembly
lines, the libraries it took and, where the trace is on, its questions and its
counts of work.
"""

import copy
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from collections import Counter
from collections.abc import Callable, Iterable, Iterator
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, replace
from functools import cache, partial
from itertools import combinations_with_replacement
from math import sqrt
from pathlib import Path
from statistics import fmean, variance
from typing import NamedTuple

import pytest

import goldfish_decks
import goldfish_fields
import goldfish_merge
import goldfish_reference
import goldfish_run
import run
from goldfish_records import GOLDFISH_GAMES, RANDOM_DECKS, published
from goldfish_tables import (
    MOST, AssemblyLine, CombatModifiers, ComboLine, Fetch, HasteSources, HatchEngine, NeedsLandType, Piece, Reducer,
    Tables, TokenMaker, tables_of)
from goldfish_wire import TURN_FIELDS, Dealt, Game, Orders, Request, Seeded, Start, encode, request_of

DECKS = {deck_id: goldfish_reference.load(deck_id) for deck_id in goldfish_run.PLAYS[goldfish_run.BROODFIRE]}
TABLES_OF = {deck_id: tables_of(deck.decklist, deck.context, deck.threshold) for deck_id, deck in DECKS.items()}
ANVIL, TABLES = DECKS["anvil-chorus"], TABLES_OF["anvil-chorus"]
ZADA, WITH_LINES = DECKS["zada-hedron-grinder"], TABLES_OF["zada-hedron-grinder"]
HATCHING = TABLES_OF["broodfire-hatchery"]
DECK = TABLES.decklist
PLAINS, SOL_RING, STOIC = map(ANVIL.names.index, ("Plains", "Sol Ring", "Stoic Farmer"))
MANY = len(TABLES.cards)


@pytest.fixture(scope="module", params=goldfish_run.STAGES)
def label(request):
    return request.param


@pytest.fixture(scope="module")
def binary(label):
    return run.binary_of(label, stages=goldfish_run.STAGES)


@pytest.fixture(scope="module", params=goldfish_run.playing("broodfire-hatchery"))
def hatching(request):
    """Each binary that takes the engines of broodfire-hatchery."""
    return run.binary_of(request.param, stages=goldfish_run.STAGES)


class Plays(NamedTuple):
    """A deck that a binary plays."""
    label: str
    deck: goldfish_reference.Deck
    tables: Tables

    @property
    def binary(self) -> Path:
        return run.binary_of(self.label, stages=goldfish_run.STAGES)

    def answers(self, request: Request, python: list[list[Game]]) -> bool:
        """Whether the binary's games are Python's, with the searches where it counts them."""
        return answers(self.binary, request, python)


def answers(binary: Path, request: Request, python: list[list[Game]]) -> bool:
    found = goldfish_run.played(binary, request).answer.chunks
    return found == [goldfish_run.as_counted_by(binary, games, own) for games, own in zip(python, found, strict=True)]


PLAYS = [Plays(label, DECKS[deck_id], TABLES_OF[deck_id])
         for label, decks in goldfish_run.PLAYS.items() for deck_id in decks]


def each_with(of: Callable[[Plays], Iterable[tuple]]) -> list:
    """The parameters of a test of every deck that a binary plays with each case that ``of`` gives of it, whose
    first part names it."""
    return [pytest.param(plays, *case[1:], id=f"{plays.label}-{plays.deck.deck_id}-{case[0]}")
            for plays in PLAYS for case in of(plays)]


@pytest.fixture(scope="module", params=PLAYS, ids=lambda plays: f"{plays.label}-{plays.deck.deck_id}")
def plays(request):
    return request.param


def test_every_binary_plays_what_is_listed():
    # Not reached end to end: a binary missing here would have no test.
    assert goldfish_run.PLAYS.keys() == goldfish_run.STAGES.keys()


# --- The same games ---


@cache
def exports(deck_id: str) -> tuple[list, list, float]:
    """Python's games of the export's chunks, the libraries that their shuffles gave and the CPU they took."""
    seeded = goldfish_reference.export_chunks(GOLDFISH_GAMES)
    begun = time.process_time()
    games, orders = map(list, zip(*(goldfish_reference.play(DECKS[deck_id], chunk, "digest") for chunk in seeded)))
    return games, orders, time.process_time() - begun


def test_the_exports_games_and_the_published_figures(plays, monkeypatch):
    # A setting: how many games an export plays.
    monkeypatch.setattr(goldfish_reference.exporter, "GOLDFISH_GAMES", GOLDFISH_GAMES)
    label, deck, tables = plays
    games, orders, python = exports(deck.deck_id)
    assert sum(map(len, games)) == GOLDFISH_GAMES
    loads = os.getloadavg()[0]
    traced = goldfish_run.played(plays.binary, request_of(tables, orders, "digest"))
    games = [goldfish_run.as_counted_by(plays.binary, *each) for each in zip(games, traced.answer.chunks, strict=True)]
    for index, chunk in enumerate(games):                       # by chunk and by game, so that a failure is short
        for number, game in enumerate(chunk):
            assert traced.answer.chunks[index][number] == game, f"chunk {index}, game {number}"
    assert traced.answer.chunks == games
    plain = goldfish_run.played(plays.binary, request_of(tables, orders))
    assert [[asdict(game) | {"work": None} for game in chunk] for chunk in games] == [
        [asdict(game) for game in chunk] for chunk in plain.answer.chunks]
    assert json.dumps(goldfish_merge.sections(deck, plain.answer.chunks)) == published(deck)
    print(f"\n{label}, {deck.deck_id}: {GOLDFISH_GAMES} games in {len(orders)} chunks: parity, fidelity, "
          "published figures")
    print("  sha256 of the binary's games in play order, each as its answer's JSON:", hashlib.sha256(json.dumps(
        [asdict(game) for chunk in traced.answer.chunks for game in chunk]).encode()).hexdigest())
    print("  work, all games:", {name: sum(getattr(game.work, name) for chunk in traced.answer.chunks for game in chunk)
                                 for name in ("asked", "match", "refresh_pool", "combo_line_costs",
                                              "assembly_tutor_cost")})
    timed, digested = (sum(result.loop_ns) / 1e6 for result in (plain, traced))
    print(f"  the binary's games: {timed:.1f} ms, with the digest {digested:.1f} ms; "
          f"Python's CPU, recording the trace and the deals: {python:.1f} s; load {loads:.1f}")


def test_each_question_and_each_kind_of_deal(plays):
    _, deck, tables = plays
    seeded = Seeded(seed=5, games=60)
    games, orders = goldfish_reference.play(deck, seeded, "full")
    kept = [game[0] for game in orders.games if len(game) == 1]
    hands = Dealt(games=[Start(hand=order[:-8:-1], library=order[:-7]) for order in kept])
    dealt, _ = goldfish_reference.play(deck, hands, "full")
    alone = [Orders(games=[game]) for game in orders.games]     # no game leaves the next one anything
    found = goldfish_run.played(plays.binary, request_of(
        tables, [orders, hands, *alone, orders], "full")).answer.chunks
    games, dealt = (goldfish_run.as_counted_by(plays.binary, *each) for each in ((games, found[0]), (dealt, found[1])))
    for game, played in zip(games, found[0]):
        for number, (question, asked) in enumerate(zip(game.work.questions, played.work.questions)):
            assert asked == question, f"question {number}"
        assert played == game
    assert found == [games, dealt, *([game] for game in games), games]
    assert {game.shuffles for game in games} == {1, 2, 3} and all(game.work.questions for game in games)


@pytest.mark.parametrize("plays", [each for each in PLAYS if each.label in goldfish_run.FEWER_TRIES],
                         ids=lambda plays: f"{plays.label}-{plays.deck.deck_id}")
def test_how_many_tries_a_search_makes(plays, monkeypatch):
    """As many as its answer hangs on, worked out off Python's own: the mana that each was allowed, and whether it
    paid. Elsewhere the count is held only to be no more than Python's."""
    # Who looks on for the preferred payment once the first try has paid.
    looks_on = ("can_cast", "pay") if plays.label == goldfish_run.TRIES else ("pay",)
    pool = goldfish_reference.exporter.GoldfishManaPool
    allocate, payment = pool._allocate, pool._payment
    searches = []                       # of each, who asks, and its tries

    def searched(pool, pips):
        searches.append((sys._getframe(1).f_code.co_name, []))
        return allocate(pool, pips)

    def tried(pool, colours, need, by_source, allowed):
        found = payment(pool, colours, need, by_source, allowed)
        searches[-1][1].append((set(allowed), found is not None))
        return found

    def needed(asks: str, tries: list) -> int:
        if not tries:
            return 0
        [(every, pays), *rest] = tries
        if not pays or rest[0][0] == every or asks not in looks_on:
            return 1                    # it pays by no try; no creature is there to choose; or that it pays is all
        return 1 + [pays for _, pays in rest].index(True) + 1
    monkeypatch.setattr(pool, "_allocate", searched)
    monkeypatch.setattr(pool, "_payment", tried)
    orders, expected, made = [], [], 0
    for seed in range(40):
        searches.clear()
        [game], order = goldfish_reference.play(plays.deck, Seeded(seed=seed, games=1), "digest")
        assert {asks for asks, _ in searches} == {"can_cast", "pay"}
        orders.append(order)
        expected.append(sum(needed(*search) for search in searches))
        made += game.work.match
    found = goldfish_run.played(plays.binary, request_of(plays.tables, orders, "digest")).answer.chunks
    assert [game.work.match for [game] in found] == expected
    assert 0 < sum(expected) < made


@cache
def without(deck_id: str, field: str) -> tuple[list[Game], Orders]:
    """Python's games of the deck's tables without it: once for all the binaries that play them."""
    with goldfish_fields.playing_from(dict(goldfish_fields.variants(TABLES_OF[deck_id]))[field]) as deck:
        return goldfish_reference.play(deck, Seeded(seed=14599011, games=20), "digest")


@pytest.mark.parametrize("plays, field, changed", each_with(lambda plays: (
    (field, field, changed) for field, changed in goldfish_fields.variants(plays.tables))))
def test_a_deck_without_one_field(plays, field, changed):
    """Each field of the tables put to a value that says nothing (bench/goldfish_fields.py): other games, on
    which the two agree again."""
    games, orders = without(plays.deck.deck_id, field)
    assert plays.answers(request_of(changed, [orders], "digest"), [games])


@pytest.mark.parametrize("turns", [0, 1])
def test_a_game_of_no_turns_and_of_one(plays, turns):
    changed = replace(plays.tables, turns=turns)
    with goldfish_fields.playing_from(changed) as deck:
        games, orders = goldfish_reference.play(deck, Seeded(seed=1, games=5), "full")
    assert plays.answers(request_of(changed, [orders], "full"), [games])
    assert {len(game.turns) for game in games} == {turns}


PROCESSES = int(os.environ.get("BLOOD_PYTHON_PROCESSES", "8"))


@pytest.fixture(scope="module")
def pythons_games(request):
    """``goldfish_decks.games_of``: what this run asks of it is played ahead, by ``PROCESSES`` of them."""
    if not PROCESSES:
        yield goldfish_decks.games_of
        return
    of_the_test = [item.callspec.params for item in request.session.items
                   if getattr(item, "originalname", "") == "test_a_deck_drawn_at_random"]
    pool = ProcessPoolExecutor(PROCESSES)
    played = {which: pool.submit(goldfish_decks.games_of, *which) for which in dict.fromkeys(
        (params["plays"].deck.deck_id, params["draw"], params["seed"]) for params in of_the_test)}
    yield lambda *which: played[which].result()
    pool.shutdown(cancel_futures=True)


def drawn(plays: Plays) -> Iterable[tuple]:
    """How a deck's tables are drawn at random, and the seeds."""
    lines = ("with_lines", "short_of_a_colour") if plays.tables.combo_lines else ()
    engines = ("with_engines",) if plays.tables.hatch_engine else ()
    return ((f"{draw}-{seed}", draw, seed) for draw in ("at_random", *lines, *engines)
            for seed in (*range(RANDOM_DECKS), *FURTHER.get(draw, ())))


# Decks that show what none of the first forty does: two ways that cost as much, in their order (52); a second copy of a
# line's card that is being cast, in the hand (79) or out (658); a commander who is a piece that recursion could return
# (215); mana of a used source beside as good a mana of none (259).
FURTHER = {"with_lines": (52, 215, 658), "short_of_a_colour": (79, 259)}


@pytest.mark.parametrize("plays, draw, seed", each_with(drawn))
def test_a_deck_drawn_at_random(pythons_games, plays, draw, seed):
    changed, games, orders = pythons_games(plays.deck.deck_id, draw, seed)
    found = goldfish_run.played(plays.binary, request_of(changed, [orders], "full")).answer.chunks
    for number, (question, asked) in enumerate(zip(*(game.work.questions for game in (games[0], found[0][0])))):
        assert asked == question, f"question {number} of the first game"
    assert found == [goldfish_run.as_counted_by(plays.binary, games, found[0])]


@pytest.mark.parametrize("medallion, horn", [("colourless", "noncreature"), ("colourless7", "artifact"),
                                             ("instantSorcery", "nonartifact"), ("x", "creature")])
def test_other_reducers_and_a_tap_that_draws_nothing(binary, medallion, horn):
    # The set-up changed, not the tables: Python asks each spell what the binary reads from Reducer.matches, by every
    # filter but a colour's, which the deck has; and Sol Ring, here of mana value 7, for its {T} draw of the turn it is
    # cast, which CAST_TURN_ACTIVATION_DRAW does not have. Arcane Signet reads as a sorcery: the deck casts none.
    context = copy.deepcopy(ANVIL.context)
    reducers = context["spellCostReducers"]["reducers"]
    reducers["Pearl Medallion"] = {"amount": 2, "spells": medallion}
    reducers["Herald's Horn"] = {"amount": 1, "spells": horn, "creatureType": "Dwarf"}
    context["profiles"]["Sol Ring"].update(drawTapsSelf=True, cmc=7)
    context["profiles"]["Arcane Signet"]["typeLine"] = "Sorcery"
    changed = ANVIL._replace(context=context)
    seeded = Seeded(seed=3, games=100)
    games, orders = goldfish_reference.play(changed, seeded, "full")
    assert games != goldfish_reference.play(ANVIL, seeded, "full")[0]
    tables = tables_of(changed.decklist, context, changed.threshold)
    assert answers(binary, request_of(tables, [orders], "full"), [games])


# --- Games worked out by hand, for what the decks above do not show ---


FREE = replace(TABLES.cards[SOL_RING].cost, generic=0)
OTHERS = [number for number in range(MANY) if number not in (PLAINS, TABLES.commander)][:4]
CREATURE = dict(cost=FREE, is_creature=True, is_permanent=True, search=None)       # it costs nothing


def one_hand(binary, hand: list[int], cards: dict[int, dict], **changes) -> list[str]:
    """The payments of ``game_of_a_hand``."""
    return [question for question in game_of_a_hand(binary, hand, cards, **changes).work.questions
            if question.startswith("pay")]


def game_of_a_hand(binary, hand: list[int], cards: dict[int, dict], library: list[int] | None = None,
                   mulligans: bool = False, **changes) -> Game:
    """A game from a hand and no library, or this one, whose last card is its top, of cards of which only what is said
    is not the Stoic Farmer's (or the Plains' and the commander's own): Python's, which the binary gives. With
    ``mulligans`` the seven cards are drawn three times, each time the same, and one of them is put under."""
    own = {PLAINS, TABLES.commander}
    said = {number: replace(TABLES.cards[number if number in own else STOIC], name=TABLES.cards[number].name, **values)
            for number, values in cards.items()}
    nothing = dict(reducers=[], convoke=[], every_type_cards=[], assembly_lines=[])
    changed = replace(TABLES, cards=[said.get(number, card) for number, card in enumerate(TABLES.cards)],
                      decklist=hand + (library or []), **nothing | changes)
    deal = (Orders(games=[[library + hand] * 3]) if mulligans else
            Dealt(games=[Start(hand=hand, library=library or [])]))
    with goldfish_fields.playing_from(changed) as deck:
        games, _ = goldfish_reference.play(deck, deal, "full")
    found = goldfish_run.played(binary, request_of(changed, [deal], "full")).answer.chunks[0][0]
    assert found.work.questions == games[0].work.questions
    assert [found] == goldfish_run.as_counted_by(binary, games, [found])
    return games[0]


def test_a_spell_that_is_never_held_back_asks_again(binary):
    # A line's own card with convoke, {W}{U}, a white and blue creature to tap and one blue mana: the first way to pay
    # leaves {W}, which fails with a hold and, asked again, without; the second leaves {U}.
    creature, spell, *_ = OTHERS
    pays = one_hand(binary, [PLAINS, creature, spell], {
        PLAINS: dict(makes=["U"]), creature: CREATURE | dict(colours="WU", combat=0),
        spell: dict(cost=replace(FREE, W=1, U=1), line_member=True)},
        convoke=[spell], assembly_lines=[AssemblyLine(slots=[[PLAINS]], fetches=[])])
    assert [pay.split(" ", 2)[2] for pay in pays[1:4]] == ["0W 0 no", "0W - no", "0U 0 1:m::0:0"]


def test_a_commander_that_completes_a_line_as_she_is_cast(binary):
    # She is neither in the hand nor on the battlefield: the line of her alone is held for her own payment.
    she = TABLES.commander
    assert one_hand(binary, [PLAINS], {PLAINS: dict(makes=["W"]), she: dict(line_member=True, cost=replace(FREE, W=1))},
                    assembly_lines=[AssemblyLine(slots=[[she]], fetches=[])]) == ["pay 1:m:W0t:: 0W 0 1:m::0:0"]


def test_two_copies_of_a_reducer(binary):
    # Each takes {1} off the {3}: one is left, which the Plains pays.
    reducer, spell, *_ = OTHERS
    pays = one_hand(binary, [PLAINS, reducer, reducer, spell], {
        PLAINS: dict(makes=["W"]), reducer: CREATURE, spell: dict(cost=replace(FREE, generic=3))},
        reducers=[Reducer(card=reducer, generic=1, matches=[spell], matches_every_type=[spell])])
    assert pays[2:] == ["pay 1:m:W0t:: 1 - 1:m::0:0"]


def test_of_two_payments_with_as_much_combat_the_one_with_the_least_attacker(binary):
    # {W}{U}{R} from four attackers, in play in this order: 2 combat for W and U, 2 for R, 3 for U and R, 1 for W. Two
    # pairs pay, each with 4 combat; the pairs are tried in the order of combat, 1 and 3 before 2 and 2.
    cards = {number: CREATURE | dict(makes=makes, combat=combat, mana_value=place, mana_delay=1, taps_for_mana=True)
             for place, (number, makes, combat) in enumerate(zip(OTHERS, (["W", "U"], ["R"], ["U", "R"], ["W"]),
                                                                 (2, 2, 3, 1)))}
    pays = one_hand(binary, [*OTHERS, STOIC], cards | {
        STOIC: dict(cost=replace(FREE, W=1, U=1, R=1), search=None),
        TABLES.commander: dict(cost=replace(FREE, generic=9))})
    assert pays[4:] == ["pay 2:m:W0o4t,U0o4t,R1o4t,U2o5t,R2o5t,W3o3t:: 0WUR - 2:m:W0o4t,U0o4t,R1o4t:2,3:2,3"]


@pytest.mark.parametrize("attack", [False, True])
def test_of_twenty_equal_sources_the_first_pay(binary, attack):
    # More than sixteen: up to that many equal keys an unstable sort may leave in their order. As creatures that
    # could attack, from their second turn, each is a choice of its own, all with the same combat.
    source, spell, *_ = OTHERS
    kind = CREATURE | dict(combat=1, mana_delay=1) if attack else dict(cost=FREE, search=None, is_permanent=True)
    pays = one_hand(binary, [source] * 20 + [spell], {
        source: kind | dict(makes=["G"], taps_for_mana=True), spell: dict(cost=replace(FREE, generic=2)),
        TABLES.commander: dict(cost=replace(FREE, generic=30))})
    assert pays[20].endswith(":0,1:0,1") and len(pays) == 21


def test_of_two_symbols_as_scarce_the_first_is_paid_first(binary):
    # Fourteen pips that as many sources pay, and four scarcer. {W} before {U}: the seven {W} take white and blue
    # sources, and are moved to the white and red ones as the seven {U} need those: no blue and red one is used.
    both, white, blue, green = OTHERS
    kind = dict(cost=FREE, search=None, is_permanent=True, taps_for_mana=True)
    pays = one_hand(binary, [both] * 8 + [white] * 8 + [blue] * 8 + [green] * 4 + [STOIC], {
        both: kind | dict(makes=["WU"], mana_value=0), white: kind | dict(makes=["WR"], mana_value=1),
        blue: kind | dict(makes=["UR"], mana_value=2), green: kind | dict(makes=["G"], mana_value=3),
        STOIC: dict(cost=replace(FREE, W=7, U=7, G=4), search=None), TABLES.commander: dict(cost=replace(FREE, B=9))})
    used = ",".join(map(str, [*range(14), *range(24, 28)]))
    assert pays[28].endswith(f":{used}:{used}") and len(pays) == 29


# The same of what a deck with more than one combat a turn has.


@pytest.mark.parametrize("copies, later, dealt", [(True, False, 3), (False, False, 4), (True, True, 4)],
                         ids=["twins", "two cards", "a copy that entered later"])
def test_a_creature_kept_home_that_is_as_one_that_attacked_attacks_in_the_next_combat(hatching, copies, later, dealt):
    # Two creatures of power 1 that tap for {R}{R}, and one more combat for {R}, each time. In turn 3 the first attacks
    # and the second stays home for the {R}: 1. What it leaves would keep the second home again, 1, for one combat more,
    # 2. But Python asks whether it is among the first attackers by what it is (10591 to 10595), and a second copy that
    # entered with the first is as it is: both attack in the second combat, 2, with no mana left for a third.
    first, second, sells, blank = OTHERS
    second = first if copies else second
    creature = CREATURE | dict(combat=1, mana_delay=1, makes=["R", "R"], taps_for_mana=True, vigilance=False)
    drawn = [second if later else blank, blank]          # the last is the first drawn, in turn 1
    game = game_of_a_hand(
        hatching,
        [first, blank if later else second, sells], {
            first: creature, second: creature, sells: CREATURE | dict(is_creature=False, combat=0),
            blank: dict(cost=replace(FREE, generic=30)), TABLES.commander: dict(cost=replace(FREE, generic=30))},
        library=drawn, powers=[0] * MANY, combat_modifiers=CombatModifiers(
            most_phases=4, team_doublers=[], largest_doublers=[], double_strikes=[], extra_combats=[], gated_combats=[],
            gate_power=7, legendary_doubler=None, paid_combat=sells, paid_combat_cost=replace(FREE, R=1)))
    assert game.turns[2][TURN_FIELDS.index("combat")] == dealt


def test_only_the_attackers_up_to_the_first_of_enough_power_are_looked_at(hatching):
    # Three creatures for nothing, of printed power 1, 7 and 0, attack from turn 2, the first two turns' combats one
    # after another; with the first among them each turn adds a combat, since the second has the 7. The third is not
    # looked at: 2 a turn, for 9 turns. In the added combat the three are looked for among the first's attackers.
    gated, strong, weak, _ = OTHERS
    game = game_of_a_hand(
        hatching, [gated, strong, weak], {**{card: CREATURE | dict(combat=1, vigilance=False) for card in OTHERS[:3]},
                                        TABLES.commander: dict(cost=replace(FREE, generic=30))},
        powers=[{gated: 1, strong: 7}.get(card, 0) for card in range(MANY)], combat_modifiers=CombatModifiers(
            most_phases=4, team_doublers=[], largest_doublers=[], double_strikes=[], extra_combats=[],
            gated_combats=[gated], gate_power=7, legendary_doubler=None, paid_combat=None, paid_combat_cost=FREE))
    assert [turn[TURN_FIELDS.index("combat")] for turn in game.turns] == [0] + [6] * 9
    assert (game.work.searches.powers_compared, game.work.searches.first_attackers) == (18, 27)


def test_haste_for_a_spell_that_is_no_permanent_is_looked_for_on_an_empty_battlefield(hatching):
    # A deck without lands, whose commander costs {30}: the spell, for nothing, resolves with nothing out.
    spell = OTHERS[0]
    game = game_of_a_hand(
        hatching, [spell], {
            spell: dict(cost=FREE, search=None, is_permanent=False, is_creature=False),
            TABLES.commander: dict(cost=replace(FREE, generic=30))},
        haste_sources=HasteSources(printed=[spell], entering=[], pairs=[]))
    assert {tuple(turn) for turn in game.turns} == {(0,) * len(TURN_FIELDS)}
    assert (game.work.searches.set_entry_ready_turn, game.work.searches.team_haste_active) == (1, 0)


# broodfire-hatchery's own tables, but for the cards of the deck: what Python looks for though it is known.


def of_the_hatchery(binary: Path, hand: list[str], library: list[str], tables: Tables = HATCHING) -> Game:
    """A game from this hand and this library, whose first card is its top: Python's, which the binary gives."""
    numbers = [card.name for card in tables.cards].index
    deal = Dealt(games=[Start(hand=list(map(numbers, hand)), library=list(map(numbers, reversed(library))))])
    changed = replace(tables, decklist=deal.games[0].hand + deal.games[0].library)
    with goldfish_fields.playing_from(changed) as deck:
        [game], _ = goldfish_reference.play(deck, deal, "full")
    [[found]] = goldfish_run.played(binary, request_of(changed, [deal], "full")).answer.chunks
    assert found.work.searches == game.work.searches        # by itself, so that a failure names the count
    assert [found] == goldfish_run.as_counted_by(binary, [game], [found])
    return game


HELD = ["Krosan Grip"] * 12         # never cast


def test_an_outlet_is_looked_for_with_no_egg_left_for_it(hatching):
    # Off Sol Ring and a land a turn: she, {1}{R}{G}{W}, and Skullclamp, {1}, in turn 3, High Market in turn 4. From
    # then on she makes an Egg for {2} and the Clamp kills it for {1}, each turn: none is left for the Market, which is
    # looked for all the same (10437) before it is asked whether there is one (10441). Without the Clamp the Market
    # has it: its {T}, a payment of nothing, once a turn.
    hand = ["Sol Ring", "Forest", "Mountain", "Plains", "High Market"]
    clamped, bare = (of_the_hatchery(hatching, [*hand, *clamp, *HELD[:3 - len(clamp)]], HELD)
                     for clamp in (["Skullclamp"], []))
    for game, taps in ((clamped, 0), (bare, 7)):
        assert game.work.searches.limited_outlet == 7
        assert sum(asked.startswith("pay ") and asked.split(" ")[2] == "0" for asked in game.work.questions) == taps


def test_an_added_combat_of_a_deck_with_no_egg_and_with_nobody_at_home(hatching):
    # Aurelia, {2}{R}{R}{W}{W}, off four lands and Sol Ring in turn 4, attacks from turn 5 and adds a combat each time,
    # six: the cards that add a hatch are counted in each (9329), with no Egg there, and she is looked for among the
    # attackers of the first (10595), where all that could attack did.
    game = of_the_hatchery(
        hatching,
        ["Sol Ring", "Mountain", "Mountain", "Plains", "Plains", "Aurelia, the Warleader", *HELD[:1]], HELD)
    assert [turn[TURN_FIELDS.index("combat")] for turn in game.turns] == [0] * 4 + [14] * 6
    searches = game.work.searches
    assert (searches.extra_hatches_combat, searches.first_attackers, searches.hatch_from_library) == (6, 6, 0)


def test_how_a_land_that_a_fetch_land_finds_enters_is_asked_twice(hatching):
    # Sacred Foundry, here tapped unless a Forest is out. Turn 1: Windswept Heath, the one land, is scored by the one
    # land that it finds, and is played: each time the Foundry is judged once as it is found and once more (6791), four
    # questions, and it enters tapped. Turn 2: Command Tower, drawn, is scored and is played: two more, and two lands
    # make mana.
    foundry = [card.name for card in HATCHING.cards].index("Sacred Foundry")
    changed = replace(HATCHING, cards=[replace(card, entry=NeedsLandType(types=["Forest"])) if number == foundry
                                       else card for number, card in enumerate(HATCHING.cards)])
    game = of_the_hatchery(hatching, ["Windswept Heath", *HELD[:6]],
                           ["Krosan Grip", "Command Tower", *HELD[:9], "Sacred Foundry"], changed)
    assert [turn[TURN_FIELDS.index("availableMana")] for turn in game.turns[:2]] == [0, 2]
    searches = game.work.searches
    assert (searches.crack_target, searches.crack_target_entry, searches.land_enters_tapped) == (2, 2, 6)


def test_a_deck_without_the_single_cards_that_its_engines_name(hatching):
    """What doubles a trigger, untaps the commander or sells a combat is looked for in a deck that lacks it too."""
    changed = replace(
        HATCHING, entry_triggers=replace(HATCHING.entry_triggers, doubler=None),
        hatch_engine=replace(HATCHING.hatch_engine, untapper=None, untapper_requires=None, entry_doubler=None,
                             untap_step=None, legendary_doubler=None, sorcery_outlet=None),
        combat_modifiers=replace(HATCHING.combat_modifiers, paid_combat=None, legendary_doubler=None))
    with goldfish_fields.playing_from(changed) as deck:
        games, orders = goldfish_reference.play(deck, Seeded(seed=14599011, games=80), "digest")
    assert answers(hatching,
                   request_of(changed, [orders], "digest"), [games])
    for name in ("entry_trigger_times", "untapper", "engine_hold_combat", "assault_hold_combat"):
        assert sum(getattr(game.work.searches, name) for game in games) > 0, name


def test_a_commander_who_is_no_permanent_is_cast_and_never_there(hatching):
    """She makes no Egg, but what another card lays hatches: Python asks for her permanent and finds none (9382,
    10460)."""
    changed = replace(HATCHING, cards=[replace(card, is_permanent=False) if number == HATCHING.commander else card
                                       for number, card in enumerate(HATCHING.cards)])
    with goldfish_fields.playing_from(changed) as deck:
        games, orders = goldfish_reference.play(deck, Seeded(seed=14599011, games=80), "digest")
    assert answers(hatching,
                   request_of(changed, [orders], "digest"), [games])
    assert sum(game.work.searches.hatch_from_library for game in games) > 0


# The same of what a deck with combo lines has.


@pytest.fixture(scope="module", params=goldfish_run.playing("zada-hedron-grinder"))
def with_lines(request):
    return run.binary_of(request.param, stages=goldfish_run.STAGES)


def line_of(card: int, cost=FREE, cast_from_hand: bool = False) -> dict:
    """A combo of this one card."""
    return dict(combo_lines=[ComboLine(pieces=[Piece(card=card, cost=cost, cast_from_hand=cast_from_hand, supplies=[])],
                                       ready=[], haste_static=[], haste_equip=[], haste_instants=[])])


@pytest.mark.parametrize("haste, searches", [([], False), (["Lightning Greaves"], True),
                                             (["Rhythm of the Wild"], True),
                                             (["Lightning Greaves", "Rhythm of the Wild"], True)],
                         ids=["neither", "greaves", "rhythm", "both"])
def test_what_gives_haste_readies_the_commander_the_turn_she_enters(hatching, haste, searches):
    # The other two pieces of her line, Thornbite Staff and Ashnod's Altar, are cast by turn 3, off a land a turn and
    # Sol Ring; the first Plains comes in turn 4, and she, {1}{R}{G}{W}, with it. The line is ready that turn where the
    # Greaves can be put on her, for {0}, or the enchantment is out, and a turn later without.
    game = of_the_hatchery(
        hatching,
        ["Forest", "Sol Ring", "Thornbite Staff", "Ashnod's Altar", *haste, "Path to Exile", "Swords to Plowshares"],
        ["Mountain", "Mountain", "Mountain", "Plains", *HELD[:8]])
    cast, ready = ([turn[TURN_FIELDS.index(field)] for turn in game.turns] for field in (
        "commanderCast", "comboLethal"))
    assert cast == [0] * 3 + [1] * 7
    assert ready == ([0] * 3 + [1] * 7 if haste else [0] * 4 + [1] * 6)
    assert bool(game.work.searches.payable_assignments_search) == searches


@pytest.mark.parametrize("cast_from_hand", [False, True])
def test_a_piece_that_is_out_and_has_to_be_cast(with_lines, cast_from_hand):
    # It costs nothing and is cast in turn 1: the combo is there after that turn's combat, or never.
    piece = OTHERS[0]
    game = game_of_a_hand(with_lines, [piece], {piece: CREATURE}, **line_of(piece, cast_from_hand=cast_from_hand))
    assert [turn[TURN_FIELDS.index("comboLethal")] for turn in game.turns] == [int(not cast_from_hand)] * 10


def test_a_second_copy_of_a_piece_that_is_out_is_not_paid_for(with_lines):
    # Two copies for {W} each, and one Plains: turn 1 casts the one and keeps the other. The combo is there at once,
    # though the line has the copy in the hand for {W}{W}, more than the Plains ever makes.
    piece = OTHERS[0]
    game = game_of_a_hand(with_lines, [PLAINS, piece, piece], {
        PLAINS: dict(makes=["W"]), piece: CREATURE | dict(cost=replace(FREE, W=1)),
        TABLES.commander: dict(cost=replace(FREE, generic=30))}, **line_of(piece, replace(FREE, W=2)))
    assert [turn[TURN_FIELDS.index("comboLethal")] for turn in game.turns] == [1] * 10


def test_a_way_to_complete_a_line_that_a_later_one_betters_is_left_out(with_lines):
    # Two cards lack, and three tutors in the hand find them: the first by {W} or {1}{W}, the second by {1} or {5}, the
    # cheapest of each being one card. {W} with {5} is found first; {1}{W} with {1}, found next, is less of it; {1}{W}
    # with {5} is more. The pool of turn 1 is asked for the commander, then for {2}{W} alone, twice.
    first, second, both, other, dear = [
        number for number in range(MANY) if number not in (PLAINS, TABLES.commander)][:5]
    line = AssemblyLine(slots=[[first], [second]], fetches=[
        [Fetch(tutor=other, member=first, cost=replace(FREE, W=1, generic=1)),
         Fetch(tutor=both, member=first, cost=replace(FREE, W=1))],
        [Fetch(tutor=dear, member=second, cost=replace(FREE, generic=5)),
         Fetch(tutor=both, member=second, cost=replace(FREE, generic=1))]])
    game = game_of_a_hand(
        with_lines, [PLAINS, both, other, dear], {
            PLAINS: dict(makes=["W"]), TABLES.commander: dict(cost=replace(FREE, generic=30)),
            **{card: dict(reserved=True) for card in (first, second, both, other, dear)}},
        library=[first, second] + [PLAINS] * 10, assembly_lines=[line])
    assert [question.split(" ")[2] for question in game.work.questions if question.startswith("can 1:")] == [
        "30", "2W", "2W"]


def turns_that_ask_for(game: Game, cost: str) -> set[int]:
    """The turns in which the pool is asked whether it can pay this."""
    return {int(question.split(" ")[1].split(":")[0]) for question in game.work.questions
            if question.startswith("can") and question.split(" ")[2] == cost}


@pytest.mark.parametrize("hand, library, turns", [
    (1, [], set()), (0, [1], set()), (0, [1, 1], {1}), (0, [0, 1], {1}), (0, [0] * 10 + [1], set(range(1, 11)))],
    ids=["dealt", "drawn", "drawn with a second copy left", "left", "left to the end"])
def test_a_line_s_card_that_is_cast_is_looked_for_in_the_library(with_lines, hand, library, turns):
    # The line's one card is a spell for nothing, no permanent: it is cast the turn it is in the hand, and is out of
    # every zone that the line looks in. The tutor for it, {W}, is never paid: no land. The pool is asked for it in
    # each turn that ends with a copy left to find.
    card, tutor, blank, _ = OTHERS
    game = game_of_a_hand(
        with_lines, [card] * hand + [tutor], {
            card: dict(cost=FREE, search=None, is_permanent=False, is_creature=False), tutor: dict(reserved=True),
            **{number: dict(cost=replace(FREE, generic=30)) for number in (blank, TABLES.commander)}},
        library=[blank] * 10 + [card if each else blank for each in reversed(library)], assembly_lines=[AssemblyLine(
            slots=[[card]], fetches=[[Fetch(tutor=tutor, member=card, cost=replace(FREE, W=1))]])])
    assert turns_that_ask_for(game, "0W") == turns


@pytest.mark.parametrize("copies, mulligans, turns", [(1, False, {1, 2}), (2, False, {1, 2, 3}), (1, True, {1, 2})],
                         ids=["the last", "one of two", "the last, put under by a mulligan"])
def test_a_line_s_card_that_hatches_and_is_no_permanent_is_gone_from_the_library(hatching, copies, mulligans, turns):
    # The line's one card, no permanent, lies third from the top, a second copy at the bottom; or it is drawn with no
    # land and put under, being the dearest. Its tutor, {W}, is in the hand and no mana is ever made. She, what kills an
    # Egg and an Egg, for her {T}, cost nothing: one is made and hatches each turn from the second. The pool is asked
    # for the {W} before it does, and after while a copy is left.
    card, tutor, outlet, blank = OTHERS
    dear = dict(cost=replace(FREE, generic=30), is_creature=False)
    game = game_of_a_hand(
        hatching, [tutor, outlet, card] + [blank] * 4 if mulligans else [tutor, outlet], {
            card: dict(cost=FREE, mana_value=9, search=None, is_permanent=False, is_creature=False),
            tutor: dict(reserved=True), outlet: CREATURE | dict(is_creature=False, combat=0), blank: dear,
            TABLES.commander: dict(cost=FREE)},
        library=[card if copies == 2 else blank] + [blank] * 8 + [blank if mulligans else card] + [blank] * 2,
        mulligans=mulligans, assembly_lines=[AssemblyLine(
            slots=[[card]], fetches=[[Fetch(tutor=tutor, member=card, cost=replace(FREE, W=1))]])],
        hatch_engine=HatchEngine(
            creatures=[card], activation_cost=FREE, most_activations=1, most_hatches=1, instant_outlets=[outlet],
            limited_outlets=[], combat_outlets=[], sorcery_outlet=None, sorcery_outlet_cost=FREE,
            sorcery_outlet_draws=0, entry_eggs=[], entry_doubler=None, landfall_eggs=[], token_doublers=[],
            extra_hatches=[], combat_hatches=[], legendary_doubler=None, untapper=None, untapper_requires=None,
            untap_step=None, untap_step_activations=0))
    assert turns_that_ask_for(game, "0W") == turns


def test_no_payment_keeps_each_of_two_lines(with_lines):
    # Turn 1: {W} and {U} are there, a tutor in the hand completes one line for {W} and another the other for {U}. The
    # {1} spell can be paid beside either, but every payment of it takes one of the two: it is not cast. At the turn's
    # end both lines are assembled, and turn 2 has nothing to keep.
    first, second, both, other, spell, white, blue = [
        number for number in range(MANY) if number not in (PLAINS, TABLES.commander)][:7]
    source = dict(cost=FREE, search=None, is_permanent=True, taps_for_mana=True)
    game = game_of_a_hand(
        with_lines, [white, blue, both, other, spell], {
            white: source | dict(makes=["W"]), blue: source | dict(makes=["U"]),
            spell: dict(cost=replace(FREE, generic=1), search=None),
            TABLES.commander: dict(cost=replace(FREE, generic=30)),
            **{card: dict(reserved=True) for card in (first, second, both, other)}},
        library=[first, second] + [both] * 10, assembly_lines=[
            AssemblyLine(slots=[[member]], fetches=[[Fetch(tutor=tutor, member=member, cost=cost)]])
            for member, tutor, cost in ((first, both, replace(FREE, W=1)), (second, other, replace(FREE, U=1)))])
    assert game.assembly == [1, 1]
    assert [question for question in game.work.questions if question.startswith("pay")][2:] == [
        "pay 1:m:W0t,U1t:: 1 0W;0U no", "pay 2:m:W0o6t,U1o6t:: 1 - 2:m:U1o6t:0:0"]


def test_a_payment_that_keeps_a_line_takes_one_large_attacker_before_two_small_ones(with_lines):
    # {2} with a piece of {W} in the hand, in turn 2, from four attackers: 6 combat for W and C, 7 for C and C, 1 and
    # 1 for C each. The first alone is preferred, and takes the line's W; then the second alone (rank 10) and not
    # the two small ones (rank 4 each, 8 together).
    spell, piece = [number for number in range(MANY) if number not in (PLAINS, TABLES.commander, *OTHERS)][:2]
    cards = {number: CREATURE | dict(makes=makes, combat=combat, mana_value=place, mana_delay=1, taps_for_mana=True)
             for place, (number, makes, combat) in enumerate(zip(OTHERS, (["W", "C"], ["C", "C"], ["C"], ["C"]),
                                                                 (6, 7, 1, 1)))}
    pays = one_hand(with_lines, [*OTHERS, spell, piece], cards | {
        spell: dict(cost=replace(FREE, generic=2), search=None), piece: dict(reserved=True),
        TABLES.commander: dict(cost=replace(FREE, generic=30))}, **line_of(piece, replace(FREE, W=1)))
    assert pays[4] == "pay 2:m:W0o8t,C0o8t,C1o9t,C1o9t,C2o3t,C3o3t:: 2 0W 2:m:W0o8t,C0o8t,C2o3t,C3o3t:1:1"


def test_ways_and_mana_of_equal_order_keep_the_order_they_were_in(with_lines):
    # More than sixteen of either: up to that many equal keys an unstable sort may leave in their order. Twenty-six
    # tutors find one card, ten for two mana and sixteen for three, mixed, and what no one asks for is within another:
    # the pool of {W} is asked for those of two, and then for those of three, each in their order.
    card, *tutors = [number for number in range(MANY) if number not in (PLAINS, TABLES.commander)][:27]
    twos = ["".join(pair) for pair in combinations_with_replacement("RBWU", 2)]
    threes = [one + rest for one in ("", *"UWRB") for rest in map("".join, combinations_with_replacement(
        "CG", 3 - len(one)))]
    mixed = [threes[0], *(cost for pair in zip(threes[1:11], twos) for cost in pair), *threes[11:]]
    game = game_of_a_hand(
        with_lines, [PLAINS, *tutors], {
            PLAINS: dict(makes=["W"]), TABLES.commander: dict(cost=replace(FREE, generic=30)),
            **{number: dict(reserved=True) for number in (card, *tutors)}},
        library=[card] + [PLAINS] * 10, assembly_lines=[AssemblyLine(slots=[[card]], fetches=[[
            Fetch(tutor=tutor, member=card, cost=replace(FREE, **Counter(cost)))
            for tutor, cost in zip(tutors, mixed, strict=True)]])])
    asked = [question.split(" ")[2] for question in game.work.questions if question.startswith("can 1:")]
    assert asked[1:27] == ["0" + "".join(sorted(cost, key="WUBRGC".index)) for cost in twos + threes]
    # Twenty attackers in turn 2, the first of {W} and {C}, the others of {C}: {1} beside a piece of {W} in the hand.
    # The first alone is preferred, by its {W}, which the line needs; then of the twenty {C} its own.
    first, source, spell, piece = OTHERS
    kind = CREATURE | dict(combat=1, mana_delay=1, taps_for_mana=True)
    pays = one_hand(with_lines, [first] + [source] * 19 + [spell, piece], {
        first: kind | dict(makes=["W", "C"], mana_value=0), source: kind | dict(makes=["C"], mana_value=1),
        spell: dict(cost=replace(FREE, generic=1), search=None), piece: dict(reserved=True),
        TABLES.commander: dict(cost=replace(FREE, generic=30))}, **line_of(piece, replace(FREE, W=1)))
    assert pays[20].endswith(" 1 0W 2:m:W0o3t," + ",".join(f"C{number}o3t" for number in range(1, 20)) + ":0:0")


@pytest.mark.parametrize("type_line, waits", [("Sorcery", True), ("Kindred", False)])
def test_a_card_that_targets_a_creature_and_is_no_instant_or_sorcery(with_lines, type_line, waits):
    # The set-up changed, not the tables, which do not say what a card that is no permanent is: only an instant or a
    # sorcery that targets a creature alone waits in the hand for the commander, and is copied. Expedite, {R}.
    context = copy.deepcopy(ZADA.context)
    expedite = context["profiles"]["Expedite"]
    assert (expedite["typeLine"], expedite["isPermanent"], expedite["targetsOnlyCreature"]) == ("Instant", False, True)
    expedite["typeLine"] = type_line
    changed = ZADA._replace(context=context)
    tables = tables_of(changed.decklist, context, changed.threshold)
    number = [card.name for card in tables.cards].index("Expedite")
    assert (number in tables.copy_engine.copied, number in tables.copy_engine.spells) == (waits, waits)
    games, orders = goldfish_reference.play(changed, Seeded(seed=3, games=200), "full")
    assert (games == goldfish_reference.play(ZADA, Seeded(seed=3, games=200), "full")[0]) == waits
    assert answers(with_lines, request_of(tables, [orders], "full"), [games])


# --- Seeded chunks ---


def test_a_seeded_chunk(binary):
    """Its games are no deal of Python's: what is held is that the seed alone decides them."""
    chunks = [Seeded(seed=2**63 - 1, games=40), Seeded(seed=0, games=40), Seeded(seed=2**63 - 1, games=41)]
    first, other, again = goldfish_run.played(binary, request_of(TABLES, chunks, "digest")).answer.chunks
    assert again[:40] == first != other
    assert len({json.dumps(asdict(game)) for game in first + other + again[40:]}) == 81


@pytest.mark.parametrize("place", [0, 49, 98])
def test_a_place_of_the_decklist_is_drawn_as_often_as_any(binary, place):
    # One land among 98 spells of {3} and more. No seven is kept before the third, whose card for the bottom is a
    # spell: on turn t the land is among the first 7 + t cards of a library of 99, and is played.
    decklist = [STOIC] * 98
    decklist.insert(place, PLAINS)
    games = 5000
    [played] = goldfish_run.played(binary, request_of(
        replace(TABLES, decklist=decklist), [Seeded(seed=place, games=games)])).answer.chunks
    assert {game.shuffles for game in played} == {3}
    lands = TURN_FIELDS.index("lands")
    for turn in range(1, 11):
        share = (7 + turn) / 99
        assert abs(fmean(game.turns[turn - 1][lands] for game in played) - share) < 5 * sqrt(
            share * (1 - share) / games), f"turn {turn}"


def figures(games: list, tables: Tables) -> dict[str, list[int]]:
    """A number a game for each thing that a record says of it."""
    turns = {f"{field}, turn {turn}": [game.turns[turn - 1][place] for game in games]
             for place, field in enumerate(TURN_FIELDS) for turn in range(1, tables.turns + 1)}
    lines = {f"line {line} by turn {turn}": [(game.assembly[line] or MOST) <= turn for game in games]
             for line in range(len(tables.assembly_lines)) for turn in range(1, tables.turns + 1)}
    return turns | lines | {f"{count} shuffles": [game.shuffles == count for game in games] for count in (1, 2, 3)}


def test_the_binarys_own_shuffles_play_as_pythons_do(plays):
    """The seeds of an export, for the binary to shuffle by: other games than Python's, whose mean of every figure is
    within five standard errors of Python's. The adapter holds each of them to what a game can be."""
    label, deck, tables = plays
    seeded = goldfish_run.played(plays.binary, request_of(tables, goldfish_reference.export_chunks(GOLDFISH_GAMES)))
    python, own = (figures([game for chunk in chunks for game in chunk], tables)
                   for chunks in (exports(deck.deck_id)[0], seeded.answer.chunks))
    off = {}
    for name, ours in python.items():
        error = sqrt((variance(ours) + variance(own[name])) / len(ours))
        difference = fmean(own[name]) - fmean(ours)
        if abs(difference) > 5 * error:
            off[name] = (difference, error)
    assert off == {}
    assert python != own
    print(f"\n{label}, {deck.deck_id}: {len(python)} figures of {GOLDFISH_GAMES} games of the binary's own shuffles: "
          "each mean within 5 standard errors of Python's")


# --- Refusals: requests as no caller sends them, past the adapter's own checks ---


def answered(binary, text: str) -> subprocess.CompletedProcess:
    return subprocess.run([binary], input=text, capture_output=True, encoding="utf-8")


def raw(*path_and_value) -> dict:
    """The smallest request, as JSON's values, with one value put to another."""
    return put(SMALLEST, *path_and_value)


def put(request: dict, *path_and_value) -> dict:
    """A copy of the request with one value put to another: ``path`` of keys and places, then the value, or
    ``DROP``."""
    request = copy.deepcopy(request)
    *path, last, value = path_and_value
    held = request
    for key in path:
        held = held[key]
    if value is DROP:
        del held[last]
    else:
        held[last] = value
    return request


DROP = object()
LANDS = [card for card in DECK if TABLES.cards[card].is_land]
SPELLS = [card for card in DECK if not TABLES.cards[card].is_land]
# Drawn from the end: seven spells are never kept, three lands and four spells are.
NO_LANDS = LANDS + SPELLS
KEPT = LANDS[3:] + SPELLS[4:] + LANDS[:3] + SPELLS[:4]
SMALLEST = json.loads(encode(request_of(TABLES, [Orders(games=[[KEPT]])])))
CARD, CHUNK = ("tables", "cards", STOIC), ("chunks", 0)
NAMES = [card.name for card in TABLES.cards]
CARDS = SMALLEST["tables"]["cards"]
OUT_OF_ORDER = [CARDS[1], CARDS[0], *CARDS[2:]]
SIX = DECK[:6]


def with_deals(**deals) -> dict:
    return raw(*CHUNK, deals)


def more_cards(count: int) -> dict:
    return raw("tables", "cards", CARDS + [CARDS[-1] | {"name": f"~{index:03}"} for index in range(count - len(CARDS))])


def mana_at_once(last: int) -> dict:
    """A deck that makes 2^31 - 2^15 + ``last`` mana, each card of it in play once a copy."""
    request = raw("tables", "decklist", [SOL_RING] * (2**16 - 1) + [STOIC]) | {"chunks": []}
    for card, mana in ((SOL_RING, 2**15), (STOIC, last)):
        request["tables"]["cards"][card]["makes"] = ["C"] * mana
    return request


NO_CARD = {f"{'.'.join(map(str, path))}: {number}": (raw("tables", *path, number), f"tables: {number} is not a place")
           for number in (MANY, 256 + PLAINS, 2**32 + PLAINS, 2**63)
           for path in (("commander",), ("decklist", 3), ("convoke", 0), ("every_type_cards", 0),
                        ("reducers", 0, "card"), ("reducers", 0, "matches", 0),
                        ("reducers", 0, "matches_every_type", 0), ("assembly_lines", 0, "slots", 1, 0))}
TOO_MUCH = {f"{'.'.join(map(str, path))} past 2^31 - 1": (raw(*path, MOST + 1), f"tables: {MOST + 1} is past {MOST}")
            for path in (("tables", "turns"), ("tables", "lethal_damage"), ("tables", "meaningful_pressure"),
                         ("tables", "reducers", 0, "generic"),
                         *((*CARD, field) for field in ("mana_value", "mana_delay", "draws", "impact", "combat")),
                         *((*CARD, "search", field) for field in ("to_battlefield", "to_hand")))}
UNREAD = {
    "nothing": ("", "at byte 0"), "half of it": (json.dumps(SMALLEST)[:-1], f"at byte {len(json.dumps(SMALLEST)) - 1}"),
    "more after it": (json.dumps(SMALLEST) + "{}", "expected the end of the input"),
    "a key that there is not": (raw("tables", "mulligans", 1), "mulligans"),
    "no commander": (raw("tables", "commander", DROP), "commander"),
    "a key twice": (json.dumps(SMALLEST).replace('"turns":', '"turns": 9, "turns":', 1), "turns"),
    "a text for a flag": (raw(*CARD, "early", "no"), "early"),
    "a number with a point": (raw("tables", "turns", 10.5), "turns"),
    "a number below 0": (raw(*CARD, "combat", -1), "combat"),
    "a number of 33 bits": (raw(*CARD, "combat", 2**32), "combat"),
    "a trace that there is not": (raw("trace", "all"), "trace"),
    # What the port does not play has no words on the wire.
    "an entry that there is not": (raw(*CARD, "entry", {"kind": "pay_life"}), "`kind`: expected Entry"),
    "an entry with a key more": (raw(*CARD, "entry", {"kind": "tapped", "life": 2}), "life"),
    "a card with one-shot mana": (raw(*CARD, "mana_once", True), "mana_once"),
}
VERSIONS = {"another version": (raw("version", 2), "of version 2: this binary reads version 1"),
            "another version, and nothing else of it": ('{"version": 7}', "of version 7: this binary reads version 1")}
TABLE_FAULTS = {
    "cards out of name order": (raw("tables", "cards", OUT_OF_ORDER),
                                f'"{NAMES[0]}", card 1, is not after "{NAMES[1]}"'),
    "a card twice": (raw("tables", "cards", 1, "name", NAMES[0]), f'"{NAMES[0]}", card 1, is not after "{NAMES[0]}"'),
    "257 cards": (more_cards(257), "257 different cards"),
    "a land with no entry": (raw("tables", "cards", PLAINS, "entry", None), "how does Plains, a land, enter?"),
    "a card that is a land in the library, with no entry": (raw(*CARD, "library_land", True),
                                                            "how does Stoic Farmer, a land, enter?"),
    "a mana of no such colour": (raw(*CARD, "makes", ["WX"]), 'tables: "WX" is not of the letters WUBRGC'),
    "a card of no such colour": (raw(*CARD, "colours", "w"), 'tables: "w" is not of the letters'),
    "a commander of no such colour": (raw("tables", "commander_colours", "W1"), 'tables: "W1" is not of the letters'),
    "a land type that there is not": (raw(*CARD, "land_types", ["Desert"]), 'tables: "Desert" is no land type'),
    "the same in the library": (raw(*CARD, "library_types", ["Desert"]), 'tables: "Desert" is no land type'),
    "the same to search for": (raw(*CARD, "search", "types", ["plains"]), 'tables: "plains" is no land type'),
    "the same to enter with": (raw(*CARD, "entry", {"kind": "needs_land_type", "types": [""]}),
                               'tables: "" is no land type'),
    "a cost past 2^31 - 1": (raw(*CARD, "cost", dict.fromkeys("WUBRGC", 2**31 // 7 + 1) | {"generic": 2**31 // 7 + 1}),
                             "mana, past 2147483647: Stoic Farmer"),
    "a last turn past 2^31 - 1 with 99 added": (raw("tables", "turns", MOST - 98), "2147483648 as the last turn"),
    "a last turn past it with a card's delay": (raw(*CARD, "mana_delay", MOST - 9), "2147483648 as the last turn"),
    "the same with the commander's, who is not in the decklist": (
        raw("tables", "cards", TABLES.commander, "mana_delay", MOST - 9), "2147483648 as the last turn"),
    "2^31 mana at once": (mana_at_once(2**15), "2147483648 mana that the deck makes at once"),
}
DEAL_FAULTS = {
    "a card that there is not": (with_deals(kind="orders", games=[[DECK[:-1] + [MANY]]]),
                                 f"game 0 has {MANY}, which is no card's number"),
    "a card that a byte would take for another": (with_deals(kind="orders", games=[[DECK[:-1] + [DECK[-1] + 256]]]),
                                                  f"game 0 has {DECK[-1] + 256}, which is no card's number"),
    "a card that is no number": (with_deals(kind="orders", games=[[DECK[:-1] + ["Plains"]]]), "games"),
    "a card in a hand that is none": (with_deals(kind="dealt", games=[{"hand": [1.5], "library": DECK}]), "hand"),
    "a card in a library below 0": (with_deals(kind="dealt", games=[{"hand": [], "library": [-1]}]), "library"),
    "a copy too many": (with_deals(kind="orders", games=[[KEPT], [[PLAINS if card == SOL_RING else card
                                                                   for card in KEPT]]]),
                        f"game 1 is not a permutation of the decklist: too many of {PLAINS}"),
    "a card short": (with_deals(kind="orders", games=[[KEPT[1:]]]), "98 cards for its 99"),
    "a hand's card in the library too": (with_deals(kind="dealt", games=[{"hand": DECK[:7], "library": DECK[6:]}]),
                                         "not a permutation of the decklist: too many of"),
    "a hand and a library a card short": (with_deals(kind="dealt", games=[{"hand": DECK[:7], "library": DECK[8:]}]),
                                          "98 cards for its 99"),
    "no library": (with_deals(kind="orders", games=[[KEPT], []]), "game 1 asks for a library after its 0"),
    "a library too few": (with_deals(kind="orders", games=[[NO_LANDS]]), "game 0 asks for a library after its 1"),
    "a library over": (with_deals(kind="orders", games=[[KEPT, KEPT]]), "game 0 leaves 1 libraries over"),
    "four libraries": (with_deals(kind="orders", games=[[NO_LANDS] * 4]), "game 0 leaves 1 libraries over"),
    "no games in orders": (with_deals(kind="orders", games=[]), "a chunk of no games"),
    "no games dealt": (with_deals(kind="dealt", games=[]), "a chunk of no games"),
    "no games of a seed": (with_deals(kind="seeded", seed=1, games=0), "a chunk of no games"),
    "a game too many to count": (with_deals(kind="seeded", seed=1, games=MOST + 1),
                                 f"a chunk of {MOST + 1} games passes {MOST}"),
    "a seed below 0": (with_deals(kind="seeded", seed=-1, games=1), "seed"),
    "six cards and a seed": (raw("tables", "decklist", SIX) | {"chunks": [{"kind": "seeded", "seed": 1, "games": 1}]},
                             "a decklist of 6 cards has no first 7"),
    "six cards and an order": (raw("tables", "decklist", SIX) | {"chunks": [{"kind": "orders", "games": [[SIX]]}]},
                               "a decklist of 6 cards has no first 7"),
}
FAULTS = UNREAD | VERSIONS | NO_CARD | TOO_MUCH | TABLE_FAULTS | DEAL_FAULTS


@pytest.mark.parametrize("how", FAULTS)
def test_a_refusal(binary, how):
    # Not reached through the adapter: it refuses each of them before it is sent.
    request, words = FAULTS[how]
    done = answered(binary, request if isinstance(request, str) else json.dumps(request))
    assert (done.returncode, done.stdout) == (run.REFUSED, ""), done.stderr
    assert len(done.stderr.splitlines()) == 1
    assert words in done.stderr
    assert ("deal" in done.stderr) == (how in DEAL_FAULTS)


# Of the deck with combo lines.
LINED = json.loads(encode(request_of(WITH_LINES, [])))
BIRGI = WITH_LINES.mana_on_cast[0].card
COMBO, ENGINE = ("tables", "combo_lines", 0), ("tables", "copy_engine")
FETCH = ("tables", "assembly_lines", 0, "fetches")
FAR = dict.fromkeys(["generic", *"WUBRGC"], 0) | {"generic": MOST, "R": 1}
LINE_FAULTS = {
    **{f"{'.'.join(map(str, path))}: {number}": (put(LINED, "tables", *path[1:], number),
                                                 f"tables: {number} is not a place")
       for number in (len(WITH_LINES.cards), 2**63) for path in (
           (*COMBO, "pieces", 1, "card"), (*COMBO, "pieces", 0, "supplies", 1, "card"), (*COMBO, "ready", 0),
           (*COMBO, "haste_static", 1), (*COMBO, "haste_instants", 1, "card"), (*FETCH, 1, 0, "tutor"),
           (*FETCH, 1, 0, "member"), (*ENGINE, "spells", 1),
           (*ENGINE, "copied", 0), (*ENGINE, "creatures", 3), (*ENGINE, "makers", 0, "card"),
           ("tables", "mana_on_cast", 0, "card"))},
    **{f"{'.'.join(map(str, path))} past 2^31 - 1": (put(LINED, *path, FAR), f"2147483648 mana, past {MOST}")
       for path in ((*COMBO, "pieces", 1, "cost"), (*COMBO, "pieces", 0, "supplies", 1, "cost"),
                    (*COMBO, "haste_instants", 1, "cost"), (*FETCH, 1, 0, "cost"))},
    "too many tokens": (put(LINED, *ENGINE, "makers", 0, "tokens", MOST + 1), f"{MOST + 1} is past {MOST}"),
    "too many other lands": (put(LINED, "tables", "cards", 0, "entry", {"kind": "other_lands_at_most",
                                                                        "lands": MOST + 1}), "is past"),
    "a mana as a spell is cast of no such colour": (put(LINED, "tables", "mana_on_cast", 0, "makes", ["r"]),
                                                    '"r" is not of the letters'),
    "2^31 mana as spells are cast": (put(LINED, "tables", "decklist", [BIRGI] * 2**16),
                                     "mana that the deck makes at once: this port counts to"),
    "fetches for a slot too few": (put(LINED, *FETCH, 3, DROP), "tables: fetches for 3 slots of a line of 4"),
    "a role that there is not": (put(LINED, *COMBO, "pieces", 0, "supplies", 0, "role", "permission"), "role"),
    # What the encoder refuses by Python's name of it (tests/test_goldfish_tables.py) has no word on the wire.
    **{f"a line's {word}": (put(LINED, *COMBO, word, 1), word)
       for word in ("start_piece", "min_x", "needs_creature", "extra_cost")},
    # As the exporter has a tutor that is bargained, and one that a card in the graveyard needs first.
    **{f"a way's {word}, {value}": (put(LINED, *COMBO, "pieces", 0, "supplies", 0, word, value), word)
       for word, value in (("route", "bargain"), ("route", "battlefield"), ("kinds", ["bargain"]),
                           ("feeders", ["Entomb"]))},
    **{f"a card's {word}": (put(LINED, "tables", "cards", 0, word, value), word)
       for word, value in (("mana_reserve", True), ("mana_once", ["C"]), ("once_leaves", True),
                           ("mana_one_colour", True), ("mana_board", ["extra"]), ("mana_landfall", ["G"]),
                           ("mana_turns", 3), ("imprint", 1), ("land_fetch", 1), ("land_crack", 1), ("rank", 1.5),
                           ("conditional_creature", True), ("creature_devotion", 1))},
    "a hybrid symbol of other colours": (put(LINED, "tables", "cards", 0, "cost", "GW", 1), "GW"),
    "a cost with {X}": (put(LINED, "tables", "cards", 0, "cost", "X", 1), "X"),
    "a slot that the commander fills": (put(LINED, "tables", "assembly_lines", 0, "is_commander", True),
                                        "is_commander"),
    "a reduction read off the board": (put(LINED, "tables", "reducers", [
        {"card": 0, "amount": "greatestPower", "matches": [], "matches_every_type": []}]), "amount"),
    **{f"the deck's {word}": (put(LINED, "tables", word, 1), word)
       for word in ("cascade", "token_engine", "deploy_engine", "draw_engines", "amass_engine", "token_makers",
                    "life_gain_engine", "ping_engine", "land_engine", "held_activations")},
}
# What broodfire-hatchery's tables have beside: the binary from before them refuses the word.
SINCE_BROODFIRE = {
    "a hybrid symbol": (put(LINED, "tables", "cards", 0, "cost", "RG", 1), "RG"),
    "a line's haste_equip": (put(LINED, *COMBO, "haste_equip", []), "haste_equip"),
    **{f"the deck's {word}": (put(LINED, "tables", word, value), word) for word, value in (
        ("cracks", []), ("reserves", []), ("gods", []), ("symbols", []), ("greatest_power", []),
        ("powers", [0] * len(WITH_LINES.cards)), ("entry_triggers", None), ("haste_sources", None),
        ("hatch_engine", None), ("combat_modifiers", None))},
}


@pytest.mark.parametrize("part", ["combo_lines", "mana_on_cast", "copy_engine"])
def test_a_binary_from_before_a_part_of_the_tables_refuses_it(part):
    # Not reached through the adapter's tests of a deck: PLAYS lists none that a binary does not play.
    done = answered(run.binary_of(goldfish_run.ANVIL, stages=goldfish_run.STAGES), json.dumps(
        raw("tables", part, LINED["tables"][part])))
    assert (done.returncode, done.stdout) == (run.REFUSED, "")
    assert part in done.stderr


@pytest.mark.parametrize("how", SINCE_BROODFIRE)
def test_the_binary_from_before_the_engines_refuses_their_words(how):
    # Not reached through the adapter, as above. The control: the one after it takes each.
    request, word = SINCE_BROODFIRE[how]
    before, since = (answered(run.binary_of(label, stages=goldfish_run.STAGES), json.dumps(request))
                     for label in (goldfish_run.ZADA, goldfish_run.BROODFIRE))
    assert (before.returncode, before.stdout, len(before.stderr.splitlines())) == (run.REFUSED, "", 1)
    assert word in before.stderr
    assert (since.returncode, since.stderr) == (0, "")


@pytest.mark.parametrize("how", LINE_FAULTS)
def test_a_refusal_of_a_deck_with_combo_lines(with_lines, how):
    # Not reached through the adapter, as above.
    request, words = LINE_FAULTS[how]
    done = answered(with_lines, json.dumps(request))
    assert (done.returncode, done.stdout) == (run.REFUSED, ""), done.stderr
    assert len(done.stderr.splitlines()) == 1
    assert words in done.stderr


def leaves(value, path=()) -> Iterator[tuple]:
    """The path to each number, flag and text of a request's part, and what is there: the last alone of a list."""
    parts = value.items() if isinstance(value, dict) else [*enumerate(value)][-1:] if isinstance(value, list) else None
    if parts is None:
        yield path, value
    for key, part in parts or ():
        yield from leaves(part, (*path, key))


HATCHED = json.loads(encode(request_of(HATCHING, [])))
ENGINES = [word for word in HATCHED["tables"] if word not in LINED["tables"]]


def test_every_value_of_the_engines_is_checked(hatching):
    # Not reached through the adapter, as above: too large a number, no place of a card, no letter of a colour.
    assert ENGINES == ["cracks", "reserves", "gods", "symbols", "greatest_power", "powers", "entry_triggers",
                       "haste_sources", "hatch_engine", "combat_modifiers"]
    paths = [(("tables", word, *path), held) for word in ENGINES for path, held in leaves(HATCHED["tables"][word])]
    assert len(paths) == 68 and answered(hatching, json.dumps(HATCHED)).returncode == 0
    wrong = {int: (MOST + 1, "is not a place in the cards|is past 2147483647|mana, past 2147483647"),
             bool: (1, "expected bool"), str: ("x", 'tables: "x" is (no land type|not of the letters)')}
    for path, held in paths:
        value, words = wrong[type(held)]
        done = answered(hatching, json.dumps(put(HATCHED, *path, value)))
        assert (done.returncode, done.stdout, len(done.stderr.splitlines())) == (run.REFUSED, "", 1), path
        assert re.search(words, done.stderr), (path, done.stderr)


@pytest.mark.parametrize("path, value, words", [
    (("powers",), [0], "tables: 1 powers for 87 cards"), (("powers",), [0] * 88, "tables: 88 powers for 87 cards"),
    (("haste_sources", "pairs", 0), [1], "tables: a pair of 1 cards that give haste"),
    (("haste_sources", "pairs", 0), [1, 2, 3], "tables: a pair of 3 cards that give haste"),
    (("hatch_engine", "eggs"), 1, "eggs"), (("combat_modifiers", "exert_combats"), [], "exert_combats"),
    (("haste_sources", "statics"), [], "statics"), (("cracks", 0, "untap_if"), ["lands", 4], "untap_if"),
    (("cracks", 0, "count"), 2, "count"), (("cracks", 0, "enters_tapped"), True, "enters_tapped"),
    # Of the bounds the last two are of what the trace writes out, and of what the binary shifts by.
    (("cards", 0, "cost", "W"), 101, "tables: a cost of 101 symbols of one kind, past 100: Aggravated Assault"),
    (("cards", 0, "cost", "RG"), 101, "tables: a cost of 101 symbols of one kind, past 100: Aggravated Assault"),
    (("hatch_engine", "activation_cost", "C"), 101, "tables: a cost of 101 symbols of one kind, past 100: an Egg"),
    (("hatch_engine", "token_doublers"), list(range(31)),
     "tables: 31 token doublers: what they make of one Egg is past 2147483647")])
def test_a_refusal_of_a_deck_with_a_hatch_engine(hatching, path, value, words):
    # Not reached through the adapter, as above.
    done = answered(hatching,
                    json.dumps(put(HATCHED, "tables", *path, value)))
    assert (done.returncode, done.stdout, len(done.stderr.splitlines())) == (run.REFUSED, "", 1)
    assert words in done.stderr


def test_what_is_right_beside_those_of_the_engines(hatching):
    """The controls, at the bounds, and a doubler listed twice, which is one."""
    for path, value in ((("cards", 0, "cost", "W"), 100), (("cards", 0, "cost", "RG"), 100),
                        (("hatch_engine", "token_doublers"), [*range(30), 0])):
        done = answered(hatching,
                        json.dumps(put(HATCHED, "tables", *path, value)))
        assert (done.returncode, done.stderr) == (0, "")


def test_thirty_token_doublers_in_a_game_that_makes_no_egg(hatching):
    # As many as either side takes (goldfish_tables.py). They, an outlet and the commander cost nothing: from turn 2 on
    # it is worked out what an Egg would be, 2^30, and she makes none. Past 63 the binary, which shifts by them, would
    # stop; Python has numbers of any size.
    she = HATCHING.commander
    out = [number for number in range(len(HATCHING.cards)) if number != she][:31]
    none = dict.fromkeys(("sorcery_outlet", "entry_doubler", "legendary_doubler", "untapper", "untapper_requires",
                          "untap_step"))
    lists = {name: [] for name in ("limited_outlets", "combat_outlets", "entry_eggs", "landfall_eggs", "extra_hatches",
                                   "combat_hatches")}
    changed = replace(
        TABLES_OF["anvil-chorus"], commander=she, commander_colours="", reducers=[], convoke=[], every_type_cards=[],
        assembly_lines=[], decklist=out, cards=[replace(TABLES.cards[STOIC], name=card.name, cost=FREE, search=None,
                                                       is_permanent=True, is_creature=number == she, combat=0)
                                               for number, card in enumerate(HATCHING.cards)],
        hatch_engine=replace(HATCHING.hatch_engine, creatures=[she], most_activations=0, untap_step_activations=0,
                             instant_outlets=out[:1], token_doublers=out[1:], **none, **lists))
    deal = Dealt(games=[Start(hand=out, library=[])])
    with goldfish_fields.playing_from(changed) as deck:
        games, _ = goldfish_reference.play(deck, deal, "full")
    assert answers(hatching,
                   request_of(changed, [deal], "full"), [games])
    assert games[0].work.searches.hatch_egg_multiplier == 9


def with_a_dear_piece(generic: int) -> Tables:
    """The deck with its first combo line alone, whose Conspicuous Snoop costs so much generic mana. By hand, the line
    costs 19 more at most: Snoop's dearest way 5 (Goblin Matron, {2}{R}{R}{R}), Goblin Recruiter 2 and its dearest 5,
    Impact Tremors 2 and its dearest 4, and an instant's {R} of haste for Snoop. Beside it a card of 5 (Kiki-Jiki)."""
    line, *_ = WITH_LINES.combo_lines
    snoop, *others = line.pieces
    assert WITH_LINES.cards[snoop.card].name == "Conspicuous Snoop"
    return replace(WITH_LINES, combo_lines=[
        replace(line, pieces=[replace(snoop, cost=replace(FREE, generic=generic)), *others])])


def with_one_maker(copied: bool, tokens: int) -> Tables:
    """The deck, with one card that makes tokens, Ancestral Anger, so many each time. It is the only one that the
    commander copies, or none is: what is copied after so many creatures are out would not end."""
    engine = WITH_LINES.copy_engine
    anger = [card.name for card in WITH_LINES.cards].index("Ancestral Anger")
    assert WITH_LINES.decklist.count(anger) == 1 and len(WITH_LINES.decklist) == 99
    return replace(WITH_LINES, copy_engine=replace(engine, copied=[anger] if copied else [], makers=[
        TokenMaker(card=anger, tokens=tokens)]))


@pytest.mark.parametrize("deck_of, most, past, said", [
    # 5 + 19 + the piece's: 2^31 - 1, and one more.
    pytest.param(with_a_dear_piece, 2147483623, 2147483648, "a card with all that a line can cost", id="a line"),
    # 1 + the 100 cards + the tokens, made once.
    pytest.param(partial(with_one_maker, False), 2147483546, 2147483648, "the creatures that a spell is copied for",
                 id="tokens made once"),
    # 101 creatures, each a copy, and the spell itself: 101 + 101 * 21262213 = 2147483614; one token more is 101 more.
    pytest.param(partial(with_one_maker, True), 21262213, 2147483715, "the creatures that a spell is copied for",
                 id="tokens of a spell that is copied")])
def test_a_deck_at_the_bound_of_a_games_sums(with_lines, deck_of, most, past, said):
    """What only the adapter bounds: a deck at it is played, and one past it is not sent. No record shows how many
    tokens there are: the last two show that such a game is played, not their number."""
    at_most = deck_of(most)
    with goldfish_fields.playing_from(at_most) as deck:
        games, orders = goldfish_reference.play(deck, Seeded(seed=14599011, games=200), "full")
    assert answers(with_lines, request_of(at_most, [orders], "full"), [games])
    # The line is asked for with its piece that costs so much.
    assert deck_of != with_a_dear_piece or any("21474836" in question for game in games
                                               for question in game.work.questions)
    with pytest.raises(ValueError, match=f"{past} is not 2147483647 or less: {said}"):
        request_of(deck_of(most + 1), [orders])


def pieces_in_the_hand(binary, *costs: int) -> subprocess.CompletedProcess:
    """A line whose pieces cost so much generic mana, all in the hand of a game: a request as the adapter does not
    send it."""
    pieces = [{"card": card, "cost": dict.fromkeys("WUBRGC", 0) | {"generic": cost}, "cast_from_hand": False,
               "supplies": []} for card, cost in zip(OTHERS, costs)]
    line = {"pieces": pieces, "ready": [], "haste_static": [], "haste_instants": []}
    request = put(raw("tables", "combo_lines", [line]), "tables", "decklist", OTHERS) | {
        "trace": "full", "chunks": [{"kind": "dealt", "games": [{"hand": OTHERS, "library": []}]}]}
    return answered(binary, json.dumps(request))


@pytest.mark.parametrize("costs, asked", [((MOST, 1), "2147483648"), ((MOST, MOST), "4294967294"),
                                          ((MOST, MOST, 1), "4294967295")])
def test_a_line_past_what_the_adapter_sends_that_32_bits_hold(with_lines, costs, asked):
    # Not reached through the adapter, which refuses a line past 2^31 - 1. It is played, with the sum as it is.
    done = pieces_in_the_hand(with_lines, *costs)
    assert done.returncode == 0, done.stderr
    [[game]] = json.loads(done.stdout)["chunks"]
    questions = {question.split(" ")[2] for question in game["work"]["questions"] if question.startswith("can")}
    assert asked in questions


def test_a_line_past_32_bits_stops_the_binary(with_lines):
    # Not reached through the adapter, as above: 2^32 mana. No answer, no games, and not as a refusal ends.
    done = pieces_in_the_hand(with_lines, MOST, MOST, 2)
    assert (done.returncode, done.stdout) == (101, "")
    assert done.stderr.splitlines()[0].startswith("blood trap: integer_overflow in goldfish:goldfish.Cost.plus at ")


def test_what_is_right_beside_those_refusals(with_lines):
    for request in (LINED, put(LINED, *FETCH, DROP), put(LINED, *ENGINE, DROP),
                    put(LINED, "tables", "combo_lines", DROP),
                    put(LINED, *COMBO, "pieces", 1, "cost", FAR | {"generic": MOST - 1}),
                    put(LINED, *ENGINE, "makers", 0, "tokens", MOST)):
        done = answered(with_lines, json.dumps(request))
        assert (done.returncode, done.stderr) == (0, "")


def test_what_is_right_beside_the_refusals(binary):
    """The controls: a request of the same words with no fault, at the bounds where there is one."""
    six = {"hand": SIX, "library": []}
    for request in (raw(*CHUNK, {"kind": "orders", "games": [[KEPT]]}),
                    with_deals(kind="orders", games=[[NO_LANDS, NO_LANDS, NO_LANDS]]), more_cards(256) | {"chunks": []},
                    raw("tables", "decklist", SIX) | {"chunks": [{"kind": "dealt", "games": [six]}]},
                    raw("tables", "turns", MOST - 99) | {"chunks": []}, raw(*CARD, "mana_delay", MOST - 10),
                    mana_at_once(2**15 - 1),
                    raw(*CARD, "cost", dict.fromkeys("WUBRGC", 0) | {"generic": MOST})):
        done = answered(binary, json.dumps(request))
        assert done.returncode == 0, done.stderr
        assert list(json.loads(done.stdout)) == ["version", "chunks"]


def test_the_first_chunk_with_a_fault_is_named(binary):
    chunks = [{"kind": "orders", "games": games} for games in ([[KEPT]], [[KEPT], [KEPT[1:]]], [[KEPT, KEPT]])]
    done = answered(binary, json.dumps(SMALLEST | {"chunks": chunks}))
    timer, message = done.stderr.splitlines()
    assert (done.returncode, done.stdout, timer.rsplit(" ", 1)[0]) == (run.REFUSED, "", "chunk 0 loop_ns")
    assert message == "deal: game 1 is not a permutation of the decklist: 98 cards for its 99"


# --- The most that a record holds ---


def free_creatures(turns: int, *figures: tuple[int, int]) -> dict:
    """A deck of creatures that cost nothing, all in the hand, each of a combat value and an impact."""
    nothing = CARDS[STOIC] | {
        "cost": dict.fromkeys(["generic", *"WUBRGC"], 0), "is_threat": False, "is_draw": False, "makes": [], "draws": 0,
        "mana_delay": 0, "taps_for_mana": False, "vigilance": False, "enters_tapped": False, "search": None,
        "is_interaction": False, "reserved": False, "line_member": False, "early": False}
    cards = [nothing | {"name": f"{index}", "combat": combat, "impact": impact}
             for index, (combat, impact) in enumerate(figures)]
    commander = nothing | {"name": "~", "cost": nothing["cost"] | {"generic": 1}, "combat": 0, "impact": 0}
    return SMALLEST | {
        "tables": SMALLEST["tables"] | {
            "turns": turns, "commander": len(cards), "cards": [*cards, commander], "decklist": list(range(len(cards))),
            "reducers": [], "convoke": [], "every_type_cards": [], "assembly_lines": []},
        "chunks": [{"kind": "dealt", "games": [{"hand": list(range(len(cards))), "library": []}]}]}


def test_the_most_damage_and_pressure_of_a_game(binary):
    # Not reached through the adapter: ``goldfish_tables.together`` keeps every game further below.
    # Worked by hand: a creature cast in turn 1 attacks from turn 2.
    done = answered(binary, json.dumps(free_creatures(2, (MOST - 1, MOST - 2), (1, 2))))
    assert done.returncode == 0, done.stderr
    first, second = (dict(zip(TURN_FIELDS, turn)) for turn in json.loads(done.stdout)["chunks"][0][0]["turns"])
    assert (first["pressure"], first["combat"], first["cumulativeDamage"]) == (2147483647, 0, 0)
    assert (second["pressure"], second["combat"], second["cumulativeDamage"]) == (2147483647, 2147483647, 2147483647)
    for request, message in (
            (free_creatures(3, (MOST - 1, 0), (1, 0)), "total: a game's damage of 4294967294 passes 2147483647"),
            (free_creatures(2, (MOST, 0), (1, 0)), "total: a game's combat damage of 2147483648 passes 2147483647"),
            (free_creatures(1, (0, MOST), (0, 1)), "total: a game's pressure of 2147483648 passes 2147483647")):
        done = answered(binary, json.dumps(request))
        assert (done.returncode, done.stdout, done.stderr) == (run.REFUSED, "", message + "\n")


# --- The table of the binaries ---


def test_a_binary_that_is_not_the_one_listed_is_refused(label):
    # Not reached end to end: every run here is of the one listed. The goldfish's own table, but for the label's sha1.
    listed, other = goldfish_run.STAGES[label], "0" * 40
    stages = goldfish_run.STAGES | {label: listed._replace(sha1=other)}
    with pytest.raises(ValueError, match=f"^{label}: .*/goldfish has the sha1 {listed.sha1}, not the one recorded, "
                                         f"{other}$"):
        run.binary_of(label, stages=stages)


# --- The source ---


def without_comments(source: str) -> str:
    """The source up to each line's `//`, one inside a "string" left as it is."""
    return re.sub(r'("(?:\\.|[^"\\\n])*")|//.*', lambda found: found[1] or "", source)


def times_named(name: str) -> dict[str, int]:
    """How often each file of goldfish/ has the name in its code, its strings included."""
    counts = {path.stem: len(re.findall(rf"\b{name}\b", without_comments(path.read_text())))
              for path in (run.EXPERIMENT / "goldfish").glob("*.blood")}
    return {file: count for file, count in counts.items() if count}


EXITS = run.EXPERIMENT / "bench/results/goldfish_step2_scripts/exits.py"
# A search that ends before what Python counts of it; one fused into one loop where Python has two, with every exit line
# as it stands; and a count that the port once left out.
EARLY_STOPS = {
    "none": ("lines", "", ""),
    "at a piece that nothing brings": (
        "lines", "    trace.searches.zones += missing.len()\n",
        "    if missing.meets(zones.out) { return false }\n    trace.searches.zones += missing.len()\n"),
    "at an open slot with no tutor": (
        "lines", "            lacking.open.push(place)\n        }\n    }\n"
        "    for index in 0..lacking.open.len() {\n        let slot = line.slots[lacking.open[index]]\n",
        "            let slot = line.slots[place]\n"),
    "at a spell that is not copied": ("game", "|| !copying.is_spell { return 0 }",
                                      "|| !copying.is_copied { return 0 }")}


@pytest.mark.parametrize("back", EARLY_STOPS)
def test_every_early_exit_has_a_verdict(tmp_path, back):
    # Not reached end to end: a search that stops early gives the same game. Of these three a counter of the trace
    # would show each; not every search has one (goldfish_trace.py), so every exit keeps a verdict.
    file, text, early = EARLY_STOPS[back]
    for path in (run.EXPERIMENT / "goldfish").glob("*.blood"):
        source = path.read_text()
        assert path.stem != file or not text or source.count(text) == 1
        (tmp_path / path.name).write_text(source.replace(text, early) if path.stem == file and text else source)
    done = subprocess.run([sys.executable, "-B", str(EXITS), str(tmp_path)], capture_output=True, text=True,
                          cwd=run.EXPERIMENT.parent.parent)
    assert (done.returncode, done.stderr.startswith("no verdict: ")) == ((0, False) if back == "none" else (1, True))


def test_a_number_becomes_an_id_in_one_place():
    """A pattern check on the source: it catches an id made of a number where that is written plainly, not one hidden
    on purpose. The compiler does not enforce the rest of what is counted here."""
    # Not reached end to end: a permanent's number and its place on the board are the same until one leaves, which
    # none does but a fetch land. The compiler refuses `CardId { raw }` outside goldfish.ids and any part of `Entries`
    # outside board.blood. The rest is held by name, whatever a call of it looks like: an alias, a parameter or a
    # function kept as a value has to name one of these once more.
    assert times_named("Ordinal") == {}                                     # the trait that makes an id of a number
    assert times_named("namespace goldfish.ids") == {"ids": 1, "board": 1}  # who may write `CardId { raw }`
    # An id's number, which any file could read: the tables by id and the sets of ids; the making of a permanent's.
    # The wire's is no id's: it is the attribute of a field that is read as the text it stands in.
    assert times_named("raw") == {"ids": 13, "board": 1, "wire": 1}
    assert times_named(r"std\.Json\(raw") == {"wire": 1}
    assert times_named("mint_card") == {"ids": 1, "deals": 1, "tables": 2}  # its declaration; the cards of a request
    assert times_named("mint_permanent") == {"board": 3}                    # its declaration, a spell, a land
    assert times_named("Entries") == {"board": 9}                           # its declaration, the board's, a new game's
    # Its declaration; the tables' own and the three readings of a request's numbers.
    assert times_named("Numbers") == {"ids": 10, "tables": 14}
    # Free functions that make ids of numbers: `priv` keeps them in the namespace, not in the file. Each one's
    # declaration and calls, and every use of a `Numbers`, without which none of them can be called.
    assert times_named("card_at") == {"tables": 21}
    assert times_named("cards_at") == {"tables": 10}
    assert times_named("card_set") == {"tables": 21}
    assert times_named("numbers") == {"deals": 3, "ids": 6, "tables": 87, "trace": 6}     # trace: its own list


def test_the_library_is_changed_by_its_own_functions_alone():
    """A pattern check on the source, as the one above: it counts spellings, and a way around library.blood that is
    written otherwise passes. `priv` keeps the three fields of a `Library` in the namespace, which every file of the
    game is in, and not in library.blood, whose functions hold them equal to each other: the compiler holds nothing."""
    # Not reached end to end: a card put into the one and not into the others gives a wrong answer only where a line
    # asks for that card. A field under the name that the game has for its library, or the lines for theirs:
    assert times_named(r"library\.(?:cards|copies|held)(?!\()") == {"library": 17}
    # The library by itself, not a call of one of its functions: the two that are handed it for the lines' costs.
    assert times_named(r"\w+\.library(?![.\w])") == {"game": 2}
    # Its type, as whoever takes one or makes one names it; and who takes one to change it.
    assert times_named("Library") == {"library": 20, "game": 2, "lines": 3}
    assert times_named(r"mut \w+: Library") == {"library": 6}
    # A card that is counted out and not taken: the declaration, and the four ways that a card leaves.
    assert times_named(r"leaves(?=\()") == {"library": 5}
