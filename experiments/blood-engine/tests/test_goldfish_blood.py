"""The Blood goldfish held to Python's games: the binary of the catch-up's step 3 (``goldfish_run.STEPS``), on games
dealt from after their mulligan, without the tutors for the next draw (roadmap.md). BLOOD_PARITY_GAMES: how many of the
export's 10,000 games a deck. Needs the built file (README.md, Labelled binaries)."""

import copy
import itertools
import json
import subprocess
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import pytest

import goldfish_fields
import goldfish_recorded
import goldfish_reference
import goldfish_run
import goldfish_step3
import run
from goldfish_records import GOLDFISH_GAMES, recorded_chunks
from goldfish_tables import NeedsLandType, Tables, Tapped, Untapped, canonical, tables_of
from goldfish_wire import TURN_FIELDS, Dealt, Game, Orders, Request, Seeded, Start, encode, request_of, sent

ANVIL, ZADA, BROODFIRE = goldfish_reference.DECKS
DECKS = {deck_id: goldfish_recorded.deck_of(deck_id, goldfish_step3.rules_of(deck_id))
         for deck_id in goldfish_reference.DECKS}
TABLES = {deck_id: tables_of(deck.decklist, deck.context, deck.threshold) for deck_id, deck in DECKS.items()}
HATCHING = TABLES[BROODFIRE]
MOST = 2**31 - 1


@pytest.fixture(scope="module", params=goldfish_run.STEPS)
def binary(request) -> Path:
    return run.binary_of(request.param, stages=goldfish_run.STEPS)


# --- The export's games ---


@pytest.mark.parametrize("deck_id, every_limited", [(ANVIL, 0), (ZADA, 1936), (BROODFIRE, 0)])
def test_the_exports_games_dealt_from_after_their_mulligan(binary, deck_id, every_limited):
    # Records, questions and counts of work, and that the games refused are those that the record of step 2 names, one by
    # one: ``goldfish_step3.held``. The record's chunks begin as these do.
    assert sum(len(chunk["limited"]) for _, chunk in recorded_chunks(deck_id)) == every_limited
    for seeded, chunk in recorded_chunks(deck_id, GOLDFISH_GAMES):
        found = goldfish_step3.held(binary, deck_id, seeded, chunk)
        refused = sum(place < seeded.games for place in chunk["limited"])
        assert (found.refused, found.played) == (refused, seeded.games - refused)
        assert found.blood <= found.python


def starts(deck_id: str, games: int) -> Dealt:
    """The first games of the export's first chunk, but for those with a mana for one kind of spell."""
    seed = goldfish_reference.exporter.GOLDFISH_SEED
    chunk = goldfish_recorded.recorded(DECKS[deck_id], Seeded(seed=seed, games=games))
    return Dealt(games=[start for start, limited in zip(chunk.dealt.games, chunk.limited) if not limited])


@pytest.mark.parametrize("deck_id, payers", [
    (ANVIL, {"can spell", "pay spell"}),        # no line of its is in reach in these
    (ZADA, {"can -", "can spell", "pay spell"}),
    (BROODFIRE, {"can -", "can spell", "pay a", "pay spell"})])
def test_each_question_and_who_is_paid_for(binary, deck_id, payers):
    deals = starts(deck_id, 40)
    games, _ = goldfish_reference.play(DECKS[deck_id], deals, "full")
    [found] = goldfish_run.played(binary, request_of(TABLES[deck_id], [deals], "full")).answer.chunks
    assert [game.work.questions for game in found] == [game.work.questions for game in games]
    assert found == goldfish_run.as_counted_by(games, found)
    asked = [question.split(" ")[:2] for game in found for question in game.work.questions]
    assert {f"{kind} {'spell' if payer.isdigit() else payer}" for kind, payer in asked} == payers


@pytest.mark.parametrize("deck_id", goldfish_reference.DECKS)
def test_how_many_tries_a_search_makes(binary, deck_id):
    """One where any payment does; to pay, one more for each choice of attackers up to the first that pays."""
    Pool, tries = goldfish_reference.exporter.GoldfishManaPool, [0]
    any_payment, allocate = Pool._any_payment, Pool._allocate

    def asked(pool, *cost):
        tries[0] += 1
        return any_payment(pool, *cost)

    def preferred(pool, pips):
        found = allocate(pool, pips)        # which asks whether any does
        colours = goldfish_reference.exporter.coloured_pips(pips)
        need = len(colours) + pips.get("generic", 0)
        by_source, rank = {}, {}
        for place, mana in enumerate(pool.sources):
            source = id(mana.source) if mana.source is not None else None
            by_source.setdefault(source, []).append(place)
            rank.setdefault(source, pool.rank(mana))
        attackers = sorted((source for source in by_source if rank[source] > 2), key=rank.get)
        if found is None or need == 0 or not attackers:
            return found
        others = [source for source in by_source if source not in attackers]
        for size in range(len(attackers) + 1):
            for chosen in sorted(itertools.combinations(attackers, size), key=lambda some: sum(map(rank.get, some))):
                tries[0] += 1
                if pool._payment(colours, need, by_source, [*others, *chosen]) is not None:
                    return found
        raise AssertionError("a payment that no choice of attackers makes")

    deals, expected = starts(deck_id, 40), []
    with patch.object(Pool, "_any_payment", asked), patch.object(Pool, "_allocate", preferred):
        for start in deals.games:
            tries[0] = 0
            goldfish_reference.play(DECKS[deck_id], Dealt(games=[start]))
            expected.append(tries[0])
    [found] = goldfish_run.played(binary, request_of(TABLES[deck_id], [deals], "digest")).answer.chunks
    assert [game.work.match for game in found] == expected


# --- Games made by hand: the order of lands ---

# Lands of broodfire-hatchery, whose colours are W, R and G, by their names' order; what each is, a case says. LOW and
# HIGH are told apart by how many mana they make, 1 and 2, and FIRST makes 4, so ``availableMana`` says which are out.
LOW, HIGH, FIRST, FETCH = ([card.name for card in HATCHING.cards].index(name)
                           for name in ("Forest", "Plains", "Temple Garden", "Windswept Heath"))
MANY = {LOW: 1, HIGH: 2, FIRST: 4}


def land(of: int, makes: str = "W", **values) -> dict:
    return dict(makes=[makes] * MANY[of] if makes else [], entry=Untapped(), is_creature=False, library_land=True,
                pays_life=False, placed_as_colourless=False, library_types=["Plains"]) | values


def tables_with(cards: dict[int, dict], hand: list[int], library: list[int]) -> Tables:
    """broodfire-hatchery's with other ``cards``, for a game of as many turns as there are lands."""
    return replace(HATCHING, turns=len(hand) + 1, decklist=hand + library, cards=[
        replace(card, **cards.get(number, {})) for number, card in enumerate(HATCHING.cards)])


def mana_of(binary: Path, hand: list[int], library: list[int], cards: dict[int, dict]) -> list[int]:
    """The mana of each turn that a game of the hand, the library (its top last) and no more cards has, as many turns as
    lands: Python's, which the binary gives, with every question and count of work."""
    tables = tables_with(cards, hand, library)
    deal = Dealt(games=[Start(hand=hand, library=library)])
    with goldfish_fields.playing_from(tables) as deck:
        games, _ = goldfish_reference.play(deck, deal, "full")
    [found] = goldfish_run.played(binary, request_of(tables, [deal], "full")).answer.chunks
    assert found == goldfish_run.as_counted_by(games, found)
    return [turn[TURN_FIELDS.index("availableMana")] for turn in found[0].turns]


TAPPED = dict(entry=Tapped())
LAND_TERMS = {
    # By each term the one of the smaller name comes first, which the name would put last. Two lands: turn 1's.
    "usable: untapped before two colours": ({LOW: land(LOW), HIGH: land(HIGH, "WR", **TAPPED)}, [1, 1, 3]),
    "usable: no creature": ({LOW: land(LOW), HIGH: land(HIGH, "WR", is_creature=True)}, [1, 1, 3]),
    "usable: makes some mana": ({LOW: land(LOW, "C", **TAPPED), HIGH: land(HIGH, "")}, [0, 1, 1]),
    "the kinds of mana": ({LOW: land(LOW, "WC"), HIGH: land(HIGH)}, [1, 3, 3]),
    "the kinds: a colour that is not ours is none": ({LOW: land(LOW, "WC"), HIGH: land(HIGH, "WU")}, [1, 3, 3]),
    "the kinds: of another's colours alone it is {C}": ({LOW: land(LOW, "C"), HIGH: land(HIGH, "UB")}, [2, 3, 3]),
    "the name, the last": ({LOW: land(LOW), HIGH: land(HIGH)}, [2, 3, 3]),
    "life says nothing of a land in the hand": ({LOW: land(LOW), HIGH: land(HIGH, pays_life=True)}, [2, 3, 3]),
    "a land placed as colourless": (
        {LOW: land(LOW), HIGH: land(HIGH, "WRG", placed_as_colourless=True)}, [1, 3, 3]),
    # Three: FIRST, which makes W or G, is played on turn 1, and the others are put in order beside it.
    "colours that no land out makes, before all its colours": (
        {FIRST: land(FIRST, "WG"), LOW: land(LOW, "R"), HIGH: land(HIGH, "WG")}, [4, 5, 7, 7]),
    "a real land, before all its colours": (
        {FIRST: land(FIRST, "WG"), LOW: land(LOW, "R"), HIGH: land(HIGH, "WR", library_land=False)}, [4, 5, 7, 7]),
    "all its colours, before its kinds": (
        {FIRST: land(FIRST, "WG"), LOW: land(LOW, "WG"), HIGH: land(HIGH, "WRG", placed_as_colourless=True)},
        [4, 5, 7, 7]),
    "what a land placed as colourless makes is not out": (
        {FIRST: land(FIRST, "WG", placed_as_colourless=True), LOW: land(LOW, "WG", **TAPPED),
         HIGH: land(HIGH, "R", **TAPPED)}, [4, 4, 5, 7]),
}


@pytest.mark.parametrize("how", LAND_TERMS)
def test_the_order_of_lands_at_each_of_its_terms(binary, how):
    cards, mana = LAND_TERMS[how]
    assert mana_of(binary, list(cards), [], cards) == mana


FINDS = {
    # The fetch land alone in the hand, and two lands that it can find: which makes the mana.
    "of equals the one that costs no life": (
        {LOW: land(LOW, "WR"), HIGH: land(HIGH, "WR", pays_life=True)}, 1),
    "the name among those that cost none": ({LOW: land(LOW, "WR"), HIGH: land(HIGH, "WR")}, 2),
    "a colour more, for life": ({LOW: land(LOW), HIGH: land(HIGH, "WR", pays_life=True)}, 2),
    "no life, before all its kinds": ({LOW: land(LOW), HIGH: land(HIGH, "WC", pays_life=True)}, 1),
}


@pytest.mark.parametrize("how", FINDS)
def test_what_a_fetch_land_finds(binary, how):
    cards, mana = FINDS[how]
    # The library from its bottom: neither is drawn by turn 1, the draw being the top's, which no one casts.
    grip = [card.name for card in HATCHING.cards].index("Krosan Grip")
    assert mana_of(binary, [FETCH], [*cards, grip, grip], cards) == [mana, mana]


# Two terms of the order that stand beside each other, each pair in a game in which LOW and HIGH differ in these two and
# in the name alone: the first term says LOW, the second and the name say HIGH. FIRST is played on turn 1. On turn 2
# both are in the hand, or the fetch land is and both are in the library. By hand: FIRST's 4 mana, then LOW's 1 more.
# "free", the life that a find costs, and "real_land" have no game: it is the same of every land in a hand, and a land
# that is found always has a land on its front. So "new_colours" stands beside each of the two, and so does "colours".
BESIDE_EACH_OTHER = {
    ("usable", "new_colours"): (
        "hand", {FIRST: land(FIRST, "WG"), LOW: land(LOW, "WG"), HIGH: land(HIGH, "WR", **TAPPED)}, [4, 5, 5, 7]),
    ("new_colours", "free"): (
        "library", {FIRST: land(FIRST, "WGC"), LOW: land(LOW, "WR", pays_life=True), HIGH: land(HIGH, "WG")}, [4, 5, 5]),
    ("new_colours", "real_land"): (
        "hand", {FIRST: land(FIRST, "WG"), LOW: land(LOW, "WR", library_land=False), HIGH: land(HIGH, "WG")},
        [4, 5, 7, 7]),
    ("free", "colours"): (
        "library", {FIRST: land(FIRST, "WRG"), LOW: land(LOW, "WC"), HIGH: land(HIGH, "WR", pays_life=True)}, [4, 5, 5]),
    ("real_land", "colours"): (
        "hand", {FIRST: land(FIRST, "WG"), LOW: land(LOW, "RC"), HIGH: land(HIGH, "WR", library_land=False)},
        [4, 5, 7, 7]),
    ("colours", "kinds"): (
        "hand", {FIRST: land(FIRST, "WG"), LOW: land(LOW, "WG"), HIGH: land(HIGH, "WRG", placed_as_colourless=True)},
        [4, 5, 7, 7]),
    ("kinds", "name"): (
        "hand", {FIRST: land(FIRST, "WG"), LOW: land(LOW, "WC"), HIGH: land(HIGH, "W")}, [4, 5, 7, 7]),
}


TERMS = "usable", "new_colours", "free", "real_land", "colours", "kinds", "name"


def places_beside_first(where: str, cards: dict[int, dict]) -> list[dict]:
    """The places that Python's own order gives LOW and HIGH on turn 2, where FIRST, played on turn 1, is the one land
    out, and nothing else is that counts for a land's place. To play from the hand: ``land_ranks``. For the fetch land to
    find: ``crack_target``, here with one land to find at a time, and ``LandPlace.found``, by which it takes the highest.
    Each is asked for as the exporter asks for it, with the tables' context, and nothing of the exporter is replaced."""
    exporter, names = goldfish_reference.exporter, [card.name for card in HATCHING.cards]
    first, low, high, fetch = (names[card] for card in (FIRST, LOW, HIGH, FETCH))
    hand = [low, high] if where == "hand" else [fetch]
    context = goldfish_fields.context_of(canonical(tables_with(cards, [FIRST, LOW, HIGH, FETCH], [])))
    profiles, colours, board, lands = context["profiles"], context["commanderColors"], [], []
    exporter.drop_land(first, 1, [], [first, *hand], board, lands, profiles, context, False, set(), [])
    if where == "hand":         # "free" is said of a find alone
        ranks = exporter.land_ranks(hand, hand, lands, board, 2, [], context)
        return [{"free": False, **ranks[name]._asdict()} for name in hand]
    out = exporter.colours_out(board, profiles, 2, colours)
    finds = [exporter.crack_target(fetch, 2, [name], profiles, colours, lands, board, [], out) for name in (low, high)]
    return [dict(zip(TERMS, find.found(bool(profiles[find.name].get("paysLife"))), strict=True)) for find in finds]


@pytest.mark.parametrize("before, after", BESIDE_EACH_OTHER)
def test_two_terms_of_the_order_beside_each_other(binary, before, after):
    where, cards, mana = BESIDE_EACH_OTHER[before, after]
    grip = [card.name for card in HATCHING.cards].index("Krosan Grip")
    hand, library = ([*cards], []) if where == "hand" else ([FIRST, FETCH], [LOW, HIGH, grip, grip, grip])
    assert mana_of(binary, hand, library, cards) == mana
    low, high = places_beside_first(where, cards)
    assert {term for term in low if low[term] != high[term]} == {before, after, "name"}
    assert low[before] > high[before] and low[after] < high[after]


def test_of_two_finds_that_enter_tapped_life_says_nothing(binary):
    # Untapped with a Forest out, and there is none: the last name is found, for life or not.
    later = dict(entry=NeedsLandType(types=["Forest"]))
    cards = {LOW: land(LOW, **later), HIGH: land(HIGH, pays_life=True, **later)}
    grip = [card.name for card in HATCHING.cards].index("Krosan Grip")
    assert mana_of(binary, [FETCH], [*cards, grip, grip], cards) == [0, 2]


def test_a_fetch_land_in_the_order_of_lands(binary):
    grip = [card.name for card in HATCHING.cards].index("Krosan Grip")
    # With nothing to find it is after every other land: one that is a spell on its front, enters tapped and makes no
    # colour too, which a real land with no new colour is before.
    cards = {LOW: land(LOW, "C", library_land=False, **TAPPED)}
    assert mana_of(binary, [LOW, FETCH], [], cards) == [0, 1, 1]
    # Beside FIRST: the find (R) brings one new colour, as LOW (W or R) does, which has the more colours. That the find
    # costs no life is between finds alone. Turn 3 finds it.
    cards = {FIRST: land(FIRST, "WG"), LOW: land(LOW, "WR"), HIGH: land(HIGH, "R")}
    assert mana_of(binary, [FIRST, LOW, FETCH], [HIGH, grip, grip, grip, grip], cards) == [4, 5, 7, 7]


def test_a_spell_is_paid_for_by_its_number(binary):
    # Turn 1: a Plains and a Sol Ring. She costs more than there is, and is asked for as a spell too.
    names = [card.name for card in TABLES[ANVIL].cards]
    plains, ring, she = names.index("Plains"), names.index("Sol Ring"), TABLES[ANVIL].commander
    tables = replace(TABLES[ANVIL], turns=1, decklist=[plains, ring], assembly_lines=[])
    deal = Dealt(games=[Start(hand=[plains, ring], library=[])])
    [[game]] = goldfish_run.played(binary, request_of(tables, [deal], "full")).answer.chunks
    cost = tables.cards[she].cost
    her = f"{cost.generic}{'W' * cost.W}"
    assert game.work.questions == [
        f"can {ring} 1:m:W0t:: 1 yes", f"can {she} 1:m:W0t:: {her} no", f"pay {ring} 1:m:W0t:: 1 - 1:m::0:0",
        f"can {she} 1:m:C1t,C1t:0:0 {her} no"]
    assert (game.work.searches.paying_for, game.work.searches.allocate, game.work.searches.any_payment,
            game.work.match) == (4, 1, 2, 2)


# --- What is refused ---


def answered(binary: Path, request: dict) -> subprocess.CompletedProcess:
    return subprocess.run([binary], input=json.dumps(request), capture_output=True, encoding="utf-8")


def whole(tables: Tables, *chunks, trace: str = "off") -> dict:
    return json.loads(encode(Request(trace=trace, tables=tables, chunks=list(chunks))))


DROP = object()


def put(request: dict, *path_and_value) -> dict:
    """A copy of the request with one value put to another, or taken out."""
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


def one_turn(tables: Tables) -> dict:
    """A game of one turn and no hand, which draws the decklist's last card."""
    return whole(replace(tables, turns=1), Dealt(games=[Start(hand=[], library=tables.decklist)]))


SMALLEST, LIMITED = one_turn(TABLES[ANVIL]), one_turn(TABLES[ZADA])
CAVERN = ("tables", "limited_mana", 0)
DECK = TABLES[ANVIL].decklist
NOT_YET = ": this binary does not play that yet"
AS_IT_IS = goldfish_reference.load(ANVIL)
WITH_TUTOR = one_turn(tables_of(AS_IT_IS.decklist, AS_IT_IS.context, AS_IT_IS.threshold))
REFUSALS = {
    "a seed": (whole(TABLES[ANVIL], Seeded(seed=1, games=1)), "deals: a mulligan" + NOT_YET),
    "libraries": (whole(TABLES[ANVIL], Orders(games=[[DECK]])), "deals: a mulligan" + NOT_YET),
    "a tutor for the next draw": (
        WITH_TUTOR, "tables: top_tutors: a tutor for the next draw" + NOT_YET),
    "a tutor for the next draw that is no card": (
        put(WITH_TUTOR, "tables", "top_tutors", 0, "card", 999), "tables: 999 is not a place"),
    "a tutor for the next draw that finds no card": (
        put(WITH_TUTOR, "tables", "top_tutors", 0, "finds", 0, 999), "tables: 999 is not a place"),
    "a tutor for the next draw with a key more": (
        put(WITH_TUTOR, "tables", "top_tutors", 0, "cost", 1), "cost"),
    "version 1": (put(SMALLEST, "version", 1), "a request of version 1: this binary reads version 2"),
    "a name spelt as an object": (put(SMALLEST, "trace", {"off": {}}), "trace"),
    "an answer spelt as an object": (put(SMALLEST, "answer", {"figures": {}}), "answer"),
    "an audit past the contract's bound": (
        put(put(SMALLEST, "answer", "figures"), "audit", MOST + 1), f"audit: {MOST + 1} passes {MOST}"),
    "no land placed as colourless or not": (
        put(SMALLEST, "tables", "cards", 0, "placed_as_colourless", DROP), "placed_as_colourless"),
    "no life paid or not": (put(SMALLEST, "tables", "cards", 0, "pays_life", DROP), "pays_life"),
    "no mulligan source or not": (put(SMALLEST, "tables", "cards", 0, "mulligan_source", DROP), "mulligan_source"),
    "no lands of the mulligan": (put(SMALLEST, "tables", "mulligan_lands", DROP), "mulligan_lands"),
    "no source lands of the mulligan": (put(SMALLEST, "tables", "mulligan_source_lands", DROP), "mulligan_source_lands"),
    "a land of the mulligan that is no card": (
        put(SMALLEST, "tables", "mulligan_lands", 0, 999), "tables: 999 is not a place"),
    "a source land of the mulligan that is no card": (
        put(SMALLEST, "tables", "mulligan_source_lands", 0, 999), "tables: 999 is not a place"),
    "limited mana of no card": (put(LIMITED, *CAVERN, "card", 999), "tables: 999 is not a place"),
    "limited mana for no card": (put(LIMITED, *CAVERN, "spells", 0, 999), "tables: 999 is not a place"),
    "limited mana, one of it nothing else": (put(LIMITED, *CAVERN, "others", []),
                                             "tables: 0 mana for anything else of Cavern of Souls, which makes 1"),
    "limited mana of no colour there is": (put(LIMITED, *CAVERN, "others", ["X"]), "X"),
    "limited mana with a key more": (put(LIMITED, *CAVERN, "kind", "Goblin"), "kind"),
}


@pytest.mark.parametrize("how", REFUSALS)
def test_a_refusal(binary, how):
    request, words = REFUSALS[how]
    done = answered(binary, request)
    assert (done.returncode, done.stdout) == (2, "")
    assert words in done.stderr


def test_what_is_right_beside_the_refusals(binary):
    for request in (SMALLEST, LIMITED, put(put(SMALLEST, "answer", "figures"), "audit", 0)):
        done = answered(binary, request)
        assert (done.returncode, done.stderr.startswith("chunk 0 loop_ns ")) == (0, True)
    # A game that is dealt says that it has no work of a mulligan.
    [[game]] = json.loads(answered(binary, SMALLEST).stdout)["chunks"]
    assert game.get("mulligan", "not there") is None


CAVERN_OF_SOULS, MOUNTAIN = ([card.name for card in TABLES[ZADA].cards].index(name)
                             for name in ("Cavern of Souls", "Mountain"))


def one_land(land: int, turns: int = 1, **values) -> Request:
    """A game with this land alone in the hand, and under what is drawn the other one. ``values``: of the Cavern."""
    other = MOUNTAIN if land == CAVERN_OF_SOULS else CAVERN_OF_SOULS
    drawn = [TABLES[ZADA].limited_mana[0].spells[0]] * turns
    tables = replace(TABLES[ZADA], turns=turns, decklist=[land, other, *drawn], cards=[
        replace(card, **values) if number == CAVERN_OF_SOULS else card for number, card in enumerate(TABLES[ZADA].cards)])
    return request_of(tables, [Dealt(games=[Start(hand=[land], library=[other, *drawn])])], "full")


def asked_of_limited_mana(request: Request) -> tuple[list[Game], bool]:
    """Python's games, and whether it asks a question of a pool with a mana for one kind of spell."""
    with goldfish_fields.playing_from(request.tables) as deck:
        games, _ = goldfish_reference.play(deck, request.chunks[0], "full")
    return games, any("/" in question.split(" ")[2] for question in games[0].work.questions)


@pytest.mark.parametrize("request_, limited", [
    (one_land(MOUNTAIN), False), (one_land(CAVERN_OF_SOULS), True),
    # On the battlefield, and tapped in the one turn there is: no mana of it is ever in the pool. In the next one is.
    (one_land(CAVERN_OF_SOULS, entry=Tapped()), False), (one_land(CAVERN_OF_SOULS, 2, entry=Tapped()), True)],
    ids=["in the library", "in the pool", "out and tapped", "out and tapped, then in the pool"])
def test_a_game_with_mana_for_one_kind_of_spell_in_the_pool_is_refused_and_no_other(binary, request_, limited):
    games, asked = asked_of_limited_mana(request_)
    assert (asked, games[0].turns[0][TURN_FIELDS.index("lands")]) == (limited, 1)
    done = run.started(binary, sent(request_))
    if limited:
        assert (done.returncode, done.stdout, done.stderr) == (2, "", goldfish_step3.LEFT_OUT + "\n")
    else:
        assert (done.returncode, done.stderr.startswith("chunk 0 loop_ns ")) == (0, True), done.stderr
        found = goldfish_run.played(binary, request_).answer.chunks[0]
        assert found == goldfish_run.as_counted_by(games, found)


def test_no_game_is_told_of_a_request_with_one_that_is_refused(binary):
    # Nor is one of the chunk before it, which was played.
    request = one_land(MOUNTAIN)
    tables = request.tables
    hands = [Start(hand=[land], library=[card for card in tables.decklist if card != land])
             for land in (MOUNTAIN, CAVERN_OF_SOULS)]
    done = run.started(binary, sent(request_of(tables, [Dealt(games=[hand]) for hand in hands], "digest")))
    assert (done.returncode, done.stdout) == (2, "")
    assert [line.split(" ")[:2] for line in done.stderr.splitlines()] == [["chunk", "0"], ["tables:", "limited_mana:"]]
