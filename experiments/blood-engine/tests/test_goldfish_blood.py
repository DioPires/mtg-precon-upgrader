"""The Blood goldfish against Python's (goldfish/, adapter/goldfish_run.py): every
listed binary (``goldfish_run.STAGES``; -k LABEL picks one).

    uv run --with pytest python -m pytest -v -s experiments/blood-engine/tests/test_goldfish_blood.py

Then other decks, to show what anvil-chorus's own games do not: its tables without one
field at a time, and with values drawn at random.

BLOOD_PARITY_GAMES sets the games a deck, the export's 10,000 at most: only those
are held to the committed figures, fewer to an export of as many run now.
BLOOD_RANDOM_DECKS sets how many decks are drawn at random (default: 40).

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
import time
from dataclasses import asdict, replace
from math import sqrt
from statistics import fmean, variance

import pytest

import goldfish_decks
import goldfish_fields
import goldfish_merge
import goldfish_reference
import goldfish_run
import run
import wire
from goldfish_records import GOLDFISH_GAMES, RANDOM_DECKS, published
from goldfish_tables import MOST, AssemblyLine, Reducer, tables_of
from goldfish_wire import TURN_FIELDS, Dealt, Orders, Seeded, Start, request_of

ANVIL = goldfish_reference.load("anvil-chorus")
TABLES = tables_of(ANVIL.decklist, ANVIL.context, ANVIL.threshold)
DECK = TABLES.decklist
PLAINS, SOL_RING, STOIC = map(ANVIL.names.index, ("Plains", "Sol Ring", "Stoic Farmer"))
MANY = len(TABLES.cards)


@pytest.fixture(scope="module", params=goldfish_run.STAGES)
def label(request):
    return request.param


@pytest.fixture(scope="module")
def binary(label):
    return run.binary_of(label, stages=goldfish_run.STAGES)


# --- The same games ---


@pytest.fixture(scope="module")
def exports():
    """Python's games of the export's chunks, the libraries that their shuffles gave and the CPU they took."""
    seeded = goldfish_reference.export_chunks(GOLDFISH_GAMES)
    begun = time.process_time()
    games, orders = map(list, zip(*(goldfish_reference.play(ANVIL, chunk, "digest") for chunk in seeded)))
    return games, orders, time.process_time() - begun


def test_the_exports_games_and_the_published_figures(label, binary, exports, monkeypatch):
    # A setting: how many games an export plays.
    monkeypatch.setattr(goldfish_reference.exporter, "GOLDFISH_GAMES", GOLDFISH_GAMES)
    games, orders, python = exports
    assert sum(map(len, games)) == GOLDFISH_GAMES
    loads = os.getloadavg()[0]
    traced = goldfish_run.played(binary, request_of(TABLES, orders, "digest"))
    for index, chunk in enumerate(games):                       # by chunk and by game, so that a failure is short
        for number, game in enumerate(chunk):
            assert traced.answer.chunks[index][number] == game, f"chunk {index}, game {number}"
    assert traced.answer.chunks == games
    plain = goldfish_run.played(binary, request_of(TABLES, orders))
    assert [[asdict(game) | {"work": None} for game in chunk] for chunk in games] == [
        [asdict(game) for game in chunk] for chunk in plain.answer.chunks]
    assert json.dumps(goldfish_merge.sections(ANVIL, plain.answer.chunks)) == published(ANVIL)
    print(f"\n{label}: {GOLDFISH_GAMES} games in {len(orders)} chunks: parity, fidelity, published figures")
    print("  sha256 of the binary's games in play order, each as its answer's JSON:", hashlib.sha256(json.dumps(
        [asdict(game) for chunk in traced.answer.chunks for game in chunk]).encode()).hexdigest())
    print("  work, all games:", {name: sum(getattr(game.work, name) for chunk in traced.answer.chunks for game in chunk)
                                 for name in ("asked", "match", "refresh_pool", "assembly_tutor_cost")})
    timed, digested = (sum(result.loop_ns) / 1e6 for result in (plain, traced))
    print(f"  the binary's games: {timed:.1f} ms, with the digest {digested:.1f} ms; "
          f"Python's CPU, recording the trace and the deals: {python:.1f} s; load {loads:.1f}")


def test_each_question_and_each_kind_of_deal(binary):
    seeded = Seeded(seed=5, games=60)
    games, orders = goldfish_reference.play(ANVIL, seeded, "full")
    kept = [game[0] for game in orders.games if len(game) == 1]
    hands = Dealt(games=[Start(hand=order[:-8:-1], library=order[:-7]) for order in kept])
    dealt, _ = goldfish_reference.play(ANVIL, hands, "full")
    alone = [Orders(games=[game]) for game in orders.games]     # no game leaves the next one anything
    found = goldfish_run.played(binary, request_of(TABLES, [orders, hands, *alone, orders], "full")).answer.chunks
    for game, played in zip(games, found[0]):
        for number, (question, asked) in enumerate(zip(game.work.questions, played.work.questions)):
            assert asked == question, f"question {number}"
        assert played == game
    assert found == [games, dealt, *([game] for game in games), games]
    assert {game.shuffles for game in games} == {1, 2, 3} and all(game.work.questions for game in games)


@pytest.mark.parametrize("field, changed", list(goldfish_fields.variants(TABLES)))
def test_a_deck_without_one_field(binary, field, changed):
    """Each field of the tables put to a value that says nothing (bench/goldfish_fields.py): other games, on
    which the two agree again."""
    with goldfish_fields.playing_from(changed) as deck:
        games, orders = goldfish_reference.play(deck, Seeded(seed=14599011, games=20), "digest")
    assert goldfish_run.played(binary, request_of(changed, [orders], "digest")).answer.chunks == [games]


@pytest.mark.parametrize("turns", [0, 1])
def test_a_game_of_no_turns_and_of_one(binary, turns):
    changed = replace(TABLES, turns=turns)
    with goldfish_fields.playing_from(changed) as deck:
        games, orders = goldfish_reference.play(deck, Seeded(seed=1, games=5), "full")
    assert goldfish_run.played(binary, request_of(changed, [orders], "full")).answer.chunks == [games]
    assert {len(game.turns) for game in games} == {turns}


@pytest.mark.parametrize("seed", range(RANDOM_DECKS))
def test_a_deck_drawn_at_random(binary, seed):
    changed = goldfish_decks.at_random(seed, TABLES)
    with goldfish_fields.playing_from(changed) as deck:
        games, orders = goldfish_reference.play(deck, Seeded(seed=seed, games=10), "full")
    found = goldfish_run.played(binary, request_of(changed, [orders], "full")).answer.chunks
    for number, (question, asked) in enumerate(zip(*(game.work.questions for game in (games[0], found[0][0])))):
        assert asked == question, f"question {number} of the first game"
    assert found == [games]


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
    assert goldfish_run.played(binary, request_of(tables, [orders], "full")).answer.chunks == [games]


# --- Games worked out by hand, for what the decks above do not show ---


FREE = replace(TABLES.cards[SOL_RING].cost, generic=0)
OTHERS = [number for number in range(MANY) if number not in (PLAINS, TABLES.commander)][:4]
CREATURE = dict(cost=FREE, is_creature=True, is_permanent=True, search=None)       # it costs nothing


def one_hand(binary, hand: list[int], cards: dict[int, dict], **changes) -> list[str]:
    """A game from a hand and no library, of cards of which only what is said is not the Stoic Farmer's (or the
    Plains' and the commander's own): the binary gives Python's, whose payments are returned."""
    own = {PLAINS, TABLES.commander}
    said = {number: replace(TABLES.cards[number if number in own else STOIC], name=TABLES.cards[number].name, **values)
            for number, values in cards.items()}
    nothing = dict(reducers=[], convoke=[], every_type_cards=[], assembly_lines=[])
    changed = replace(TABLES, cards=[said.get(number, card) for number, card in enumerate(TABLES.cards)],
                      decklist=hand, **nothing | changes)
    deal = Dealt(games=[Start(hand=hand, library=[])])
    with goldfish_fields.playing_from(changed) as deck:
        games, _ = goldfish_reference.play(deck, deal, "full")
    found = goldfish_run.played(binary, request_of(changed, [deal], "full")).answer.chunks[0][0]
    assert found.work.questions == games[0].work.questions
    assert found == games[0]
    return [question for question in games[0].work.questions if question.startswith("pay")]


def test_a_spell_that_is_never_held_back_asks_again(binary):
    # A line's own card with convoke, {W}{U}, a white and blue creature to tap and one blue mana: the first way to pay
    # leaves {W}, which fails with a hold and, asked again, without; the second leaves {U}.
    creature, spell, *_ = OTHERS
    pays = one_hand(binary, [PLAINS, creature, spell], {
        PLAINS: dict(makes=["U"]), creature: CREATURE | dict(colours="WU", combat=0),
        spell: dict(cost=replace(FREE, W=1, U=1), line_member=True)},
        convoke=[spell], assembly_lines=[AssemblyLine(slots=[[PLAINS]])])
    assert [pay.split(" ", 2)[2] for pay in pays[1:4]] == ["0W 0 no", "0W - no", "0U 0 1:m::0:0"]


def test_a_commander_that_completes_a_line_as_she_is_cast(binary):
    # She is neither in the hand nor on the battlefield: the line of her alone is held for her own payment.
    she = TABLES.commander
    assert one_hand(binary, [PLAINS], {PLAINS: dict(makes=["W"]), she: dict(line_member=True, cost=replace(FREE, W=1))},
                    assembly_lines=[AssemblyLine(slots=[[she]])]) == ["pay 1:m:W0t:: 0W 0 1:m::0:0"]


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


def figures(games: list) -> dict[str, list[int]]:
    """A number a game for each thing that a record says of it."""
    turns = {f"{field}, turn {turn}": [game.turns[turn - 1][place] for game in games]
             for place, field in enumerate(TURN_FIELDS) for turn in range(1, TABLES.turns + 1)}
    lines = {f"line {line} by turn {turn}": [(game.assembly[line] or MOST) <= turn for game in games]
             for line in range(len(TABLES.assembly_lines)) for turn in range(1, TABLES.turns + 1)}
    return turns | lines | {f"{count} shuffles": [game.shuffles == count for game in games] for count in (1, 2, 3)}


def test_the_binarys_own_shuffles_play_as_pythons_do(binary, exports):
    """The seeds of an export, for the binary to shuffle by: other games than Python's, whose mean of every figure is
    within five standard errors of Python's. The adapter holds each of them to what a game can be."""
    seeded = goldfish_run.played(binary, request_of(TABLES, goldfish_reference.export_chunks(GOLDFISH_GAMES)))
    python, own = (figures([game for chunk in chunks for game in chunk])
                   for chunks in (exports[0], seeded.answer.chunks))
    off = {}
    for name, ours in python.items():
        error = sqrt((variance(ours) + variance(own[name])) / len(ours))
        difference = fmean(own[name]) - fmean(ours)
        if abs(difference) > 5 * error:
            off[name] = (difference, error)
    assert off == {}
    assert python != own
    print(f"\n{len(python)} figures of {GOLDFISH_GAMES} games of the binary's own shuffles: "
          "each mean within 5 standard errors of Python's")


# --- Refusals: requests as no caller sends them, past the adapter's own checks ---


def answered(binary, text: str) -> subprocess.CompletedProcess:
    return subprocess.run([binary], input=text, capture_output=True, encoding="utf-8")


def raw(*path_and_value) -> dict:
    """The smallest request, as JSON's values, with one value put to another: ``path`` of keys and places, then the
    value, or ``DROP``."""
    request = copy.deepcopy(SMALLEST)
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
SMALLEST = json.loads(wire.encode(request_of(TABLES, [Orders(games=[[KEPT]])])))
CARD, CHUNK = ("tables", "cards", STOIC), ("chunks", 0)
NAMES = [card.name for card in TABLES.cards]
OUT_OF_ORDER = [asdict(card) for card in (TABLES.cards[1], TABLES.cards[0], *TABLES.cards[2:])]
SIX = DECK[:6]


def with_deals(**deals) -> dict:
    return raw(*CHUNK, deals)


def more_cards(count: int) -> dict:
    cards = [asdict(card) for card in TABLES.cards]
    return raw("tables", "cards", cards + [cards[-1] | {"name": f"~{index:03}"} for index in range(count - len(cards))])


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
    nothing = asdict(TABLES.cards[STOIC]) | {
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


def test_a_number_becomes_an_id_in_one_place():
    """A pattern check on the source: it catches an id made of a number where that is written plainly, not one hidden
    on purpose. The compiler does not enforce the rest of what is counted here."""
    # Not reached end to end: a permanent's number and its place on the board are the same until one leaves, which
    # none does in anvil-chorus. The compiler refuses `CardId { raw }` outside goldfish.ids and any part of `Entries`
    # outside board.blood. The rest is held by name, whatever a call of it looks like: an alias, a parameter or a
    # function kept as a value has to name one of these once more.
    assert times_named("Ordinal") == {}                                     # the trait that makes an id of a number
    assert times_named("namespace goldfish.ids") == {"ids": 1, "board": 1}  # who may write `CardId { raw }`
    # An id's number, which any file could read: the tables by id and the sets of ids; the making of a permanent's.
    assert times_named("raw") == {"ids": 11, "board": 1}
    assert times_named("mint_card") == {"ids": 1, "deals": 1, "tables": 2}  # its declaration; the cards of a request
    assert times_named("mint_permanent") == {"board": 3}                    # its declaration, a spell, a land
    assert times_named("Entries") == {"board": 9}                           # its declaration, the board's, a new game's
    # Its declaration; the tables' own and the three readings of a request's numbers.
    assert times_named("Numbers") == {"ids": 10, "tables": 5}
    # Free functions that make ids of numbers: `priv` keeps them in the namespace, not in the file. Each one's
    # declaration and calls, and every use of a `Numbers`, without which none of them can be called.
    assert times_named("card_at") == {"tables": 5}
    assert times_named("cards_at") == {"tables": 3}
    assert times_named("card_set") == {"tables": 5}
    assert times_named("numbers") == {"deals": 5, "ids": 6, "tables": 19, "trace": 6}     # trace: its own list
