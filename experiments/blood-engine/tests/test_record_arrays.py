"""A record held in arrays (engine-1b/record.blood): what a place in an array
could tell otherwise than Python's dictionaries by turn, by colour and by
number. Every listed binary (``STAGES`` in adapter/run.py) plays small deals,
and its answer, as JSON reads it, is held against figures written out by hand
before anything else looks at it: neither the adapter's checks of a record nor
Python's. Then the same deals go through Python too (``play``), whose records
the binary's must equal, and so the figures by hand with them. The decks' own
games are held against stage 1's answers byte for byte, since an array has no
order of its own for the keys that a dictionary kept in the order met.

    uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_record_arrays.py

(The file's name holds no binary's label, since ``-k LABEL`` would then pick all of it.)
"""

import json
import re
from dataclasses import replace

import pytest

import run
import wire
from mana_engine_lib import ManaEngine, PayoffsCast, Rock
from records import named
from test_numbered_cards import SIGNET, WISPS, many, numbers_cards
from test_refusals import (
    ANVIL, ANVIL_CARDS, BURIED_RUIN, CAVALRY, EXPEDITE, KIKI, MOUNTAIN, PLAINS, SNOW, SOL_RING, SWORDS,
    TOWER, ZADA, ZADA_CARDS, assert_refused, library, play, with_costs)
from test_storage_between_games import ANGER, HEIGHTS

FISTS = "Fists of Flame"        # a payoff, {1}{R}; made {R} here, as the other three are


def same_text(label: str, request: wire.Request) -> None:
    """The binary's answer is stage 1's to the byte."""
    ours, theirs = run.answered(request), run.answered(request, label)
    assert (theirs.returncode, theirs.stdout) == (0, ours.stdout)


def request_of(engine, cards: dict, *chunks: list[list[str]], games: int | None = None, mode: str = "chunk") -> wire.Request:
    """The chunks as ``play`` asks for them, each a library a game or ``games`` games."""
    decklist = chunks[0][0]
    return wire.build_request(engine, decklist, cards, [
        wire.Chunk(games=len(dealt) if games is None else games, deals=wire.given(decklist, dealt)) for dealt in chunks], mode)


def text_of(label: str, engine, cards: dict, *chunks: list[list[str]], games: int | None = None) -> str:
    """What the binary writes for the chunks, unread."""
    done = run.answered(request_of(engine, cards, *chunks, games=games), label)
    assert done.returncode == 0, done.stderr
    return done.stdout


def timed(done) -> str:
    """What the binary wrote on stderr, its timer lines without their figures."""
    return re.sub(r"loop_ns [0-9]+\n", "timed\n", done.stderr)


def answer(label: str, engine, cards: dict, *chunks: list[list[str]], games: int | None = None) -> list[list[dict]]:
    """The records of each chunk as JSON reads them: turns and numbers counted as texts."""
    return json.loads(text_of(label, engine, cards, *chunks, games=games))["chunks"]


def turns(*held) -> dict:
    """What a record holds by turn, from turn 1 on."""
    return {str(turn): each for turn, each in enumerate(held, 1)}


def lists(*games: list[int]) -> dict:
    """The lists of a record: each game's figure, turn by turn."""
    return turns(*(list(each) for each in zip(*games, strict=True)))


# --- The answer's text ---


@pytest.mark.parametrize("mode", ["chunk", "per_game"])
@pytest.mark.parametrize("deck_id", wire.DECK_IDS)
def test_an_answer_has_stage_1_s_bytes(deck_id, mode, label):
    # The decks' own games off two seeds: every key, its order and its numbers'.
    chunks = [wire.Chunk(games=300, deals=wire.Seeded(seed=seed)) for seed in (3, 4)]
    same_text(label, wire.build_request(*run.load(deck_id), chunks, mode))


def test_numbers_counted_stand_in_the_order_met(label):
    # Four games: one mulligan, then a seven of 4 lands; a seven of 2; two
    # mulligans, the second paid, then 3; a seven of 2 again.
    def seven(lands: int) -> list[str]:
        return library([PLAINS] * lands + [CAVALRY] * (7 - lands), [CAVALRY] * 10,
                       [PLAINS] * (4 - lands) + [CAVALRY] * lands)
    dealt = [seven(0), seven(4), seven(2), seven(0), seven(0), seven(3), seven(2)]
    text = text_of(label, ANVIL, ANVIL_CARDS, dealt, games=4)
    assert ',"hand_land_counts":{"4":1,"2":2,"3":1},' in text
    assert ',"mulligan_attempts":{"1":1,"0":2,"2":1},' in text
    play(label, ANVIL, ANVIL_CARDS, dealt, games=4)


def test_a_chunk_of_no_games_has_every_key(label):
    dealt = library([PLAINS] * 7, [CAVALRY] * 10, [])
    chunk = wire.Chunk(games=0, deals=wire.Given(orders=[]))
    done = run.answered(wire.build_request(ANVIL, dealt, ANVIL_CARDS, [chunk], "chunk"), label)
    empty = "{" + ",".join(f'"{turn}":[]' for turn in range(1, 11)) + "}"
    none = "{" + ",".join(f'"{turn}":0' for turn in range(1, 11)) + "}"
    assert (done.returncode, done.stdout) == (
        0, f'{{"chunks":[[{{"mana_by_turn":{empty},"w_by_turn":{empty},"zero_w_by_turn":{none},'
           f'"hand_land_counts":{{}},"mulligan_attempts":{{}},"commander_castable_turn":[],'
           f'"commander_by_turn":{none},"castable_spell_by_turn":{none},"curve_out_games":0,'
           f'"tapped_land_turns":{{"1":0,"2":0}}}}]]}}')


# --- The places: turns, numbers, figures ---


def test_what_comes_on_turn_10_stands_there_alone(label):
    # Three Mountains; the fourth, drawn on turn 10, pays for {3}{R}.
    dealt = library([MOUNTAIN] * 3 + [KIKI] * 4, [KIKI] * 9 + [MOUNTAIN], [])
    [[record]] = answer(label, ZADA, ZADA_CARDS, [dealt])
    assert record["mana_by_turn"] == lists([1, 2, 3, 3, 3, 3, 3, 3, 3, 4])
    assert record["r_by_turn"] == lists([1, 2, 3, 3, 3, 3, 3, 3, 3, 4])
    assert record["commander_by_turn"] == turns(0, 0, 0, 0, 0, 0, 0, 0, 0, 1)
    assert record["commander_castable_turn"] == [10]
    play(label, ZADA, ZADA_CARDS, [dealt])


def test_the_last_payoff_on_turn_10_is_counted_there(label):
    # A payoff on turn 1, one on turn 2, the third as it is drawn, on turn 10.
    dealt = library([MOUNTAIN] * 3 + [EXPEDITE, WISPS] + [KIKI] * 2, [KIKI] * 9 + [ANGER], [])
    [[record]] = answer(label, ZADA, ZADA_CARDS, [dealt])
    assert record["engine_ready_by_turn"] == turns(0, 0, 0, 0, 0, 0, 0, 0, 0, 1)
    assert record["castable_spell_by_turn"] == turns(1, 1, 0, 0, 0, 0, 0, 0, 0, 1)
    play(label, ZADA, ZADA_CARDS, [dealt])


def test_a_colour_is_missing_until_the_turn_that_makes_it(label):
    # Two Buried Ruins, {C}, and a Plains on turn 10; in the second game two Plains,
    # on turns 1 and 2.
    late = library([BURIED_RUIN] * 2 + [CAVALRY] * 5, [CAVALRY] * 9 + [PLAINS], [PLAINS, CAVALRY])
    early = library([PLAINS] * 2 + [CAVALRY] * 5, [CAVALRY] * 10, [BURIED_RUIN] * 2)
    engine = ManaEngine(replace(ANVIL.deck, lands={**ANVIL.deck.lands, BURIED_RUIN: ZADA.deck.lands[BURIED_RUIN]}))
    cards = {**ANVIL_CARDS, BURIED_RUIN: ZADA_CARDS[BURIED_RUIN]}
    [[record]] = answer(label, engine, cards, [late, early])
    assert record["w_by_turn"] == lists([0] * 9 + [1], [1] + [2] * 9)
    assert record["zero_w_by_turn"] == turns(1, 1, 1, 1, 1, 1, 1, 1, 1, 0)
    play(label, engine, cards, [late, early])


def test_a_tapped_land_drop_is_counted_on_turns_1_and_2(label):
    # An untapped land comes down before the Heights. On turn 1 in two games, on
    # turn 2 in one, on turn 3 in one, which counts in neither.
    def game(*hand: str) -> list[str]:
        held = [*hand, *[CAVALRY] * (7 - len(hand))]
        draws = [CAVALRY, PLAINS if hand.count(HEIGHTS) == 2 else CAVALRY] + [CAVALRY] * 8
        whole = [PLAINS] * 3 + [HEIGHTS] * 2 + [CAVALRY] * 16
        for card in held + draws:
            whole.remove(card)
        return library(held, draws, whole)
    first, second, third = game(HEIGHTS, HEIGHTS), game(PLAINS, HEIGHTS), game(PLAINS, PLAINS, HEIGHTS)
    [[record]] = answer(label, ANVIL, ANVIL_CARDS, [first, second, third, first])
    assert record["tapped_land_turns"] == {"1": 2, "2": 1}
    assert record["zero_w_by_turn"] == turns(2, 0, 0, 0, 0, 0, 0, 0, 0, 0)
    play(label, ANVIL, ANVIL_CARDS, [first, second, third, first])


def test_a_game_curves_out_on_turns_1_to_4(label):
    # A payoff of {R} is castable on the turn that draws it, and gone after it.
    # The first game's fourth comes on turn 5, the second's on turn 4.
    def game(*draws: str) -> list[str]:
        return library([MOUNTAIN] * 2 + [KIKI] * 5, [*draws, *[KIKI] * (10 - len(draws))], [])
    cards = with_costs(ZADA_CARDS, {FISTS: "{R}"})
    dealt = [game(EXPEDITE, WISPS, ANGER, KIKI, FISTS), game(EXPEDITE, WISPS, ANGER, FISTS)]
    [[record]] = answer(label, ZADA, cards, dealt)
    assert record["castable_spell_by_turn"] == turns(2, 2, 2, 1, 1, 0, 0, 0, 0, 0)
    assert record["curve_out_games"] == 1
    play(label, ZADA, cards, dealt)


@pytest.mark.parametrize("hand, lands, mulligans", [
    pytest.param([PLAINS] * 7, "7", "0", id="lands-alone"),
    pytest.param([CAVALRY] * 7, "0", "2", id="no-land"),
])
def test_a_hand_of_lands_alone_or_of_none_is_counted(hand, lands, mulligans, label):
    # Seven lands are kept, since the deck keeps as many. No land: two mulligans,
    # and the third seven is kept whatever it holds.
    dealt = [library(hand, [CAVALRY] * 10, [PLAINS])] * (1 + int(mulligans))
    [[record]] = answer(label, ANVIL, ANVIL_CARDS, dealt, games=1)
    assert record["hand_land_counts"] == {lands: 1}
    assert record["mulligan_attempts"] == {mulligans: 1}
    play(label, ANVIL, ANVIL_CARDS, dealt, games=1)


@pytest.mark.parametrize("least, ends", [
    pytest.param({}, "", id="none"),
    pytest.param({"three_by_turn": 3, "one_by_turn": 1},
                 ',"three_by_turn":{"1":0,"2":0,"3":1,"4":1,"5":1,"6":1,"7":1,"8":1,"9":1,"10":1}'
                 ',"one_by_turn":{"1":1,"2":1,"3":1,"4":1,"5":1,"6":1,"7":1,"8":1,"9":1,"10":1}',
                 id="two-the-second-first-by-name"),
])
def test_a_deck_s_own_figures_stand_last_as_declared(least, ends, label):
    # Three payoffs, one drawn on each of turns 1 to 3.
    engine = ManaEngine(replace(ZADA.deck, figures={key: PayoffsCast(number) for key, number in least.items()}))
    dealt = library([MOUNTAIN] * 2 + [KIKI] * 5, [EXPEDITE, WISPS, ANGER] + [KIKI] * 7, [])
    text = text_of(label, engine, ZADA_CARDS, [dealt])
    assert text.partition(',"tapped_land_turns":')[2] == f'{{"1":0,"2":0}}{ends}}}]]}}'
    play(label, engine, ZADA_CARDS, [dealt])


# --- A turn's highest, over its points ---


def test_the_total_and_a_colour_are_highest_at_points_of_their_own(label):
    # Turn 1: {W} from the Plains, then {C}{C} from the Sol Ring that it paid for.
    dealt = library([PLAINS, SOL_RING] + [CAVALRY] * 5, [CAVALRY] * 10, [])
    [[record]] = answer(label, ANVIL, ANVIL_CARDS, [dealt])
    assert record["mana_by_turn"] == lists([2] + [3] * 9)
    assert record["w_by_turn"] == lists([1] * 10)
    assert record["zero_w_by_turn"] == turns(*[0] * 10)
    play(label, ANVIL, ANVIL_CARDS, [dealt])


def test_a_turn_that_ends_with_less_mana_has_its_first_point_s(label):
    # An Expedite takes the only Mountain's {R}: 1, then none.
    dealt = library([MOUNTAIN] * 2 + [EXPEDITE] + [KIKI] * 4, [KIKI] * 10, [])
    [[record]] = answer(label, ZADA, ZADA_CARDS, [dealt])
    assert record["mana_by_turn"] == lists([1] + [2] * 9)
    assert record["r_by_turn"] == lists([1] + [2] * 9)
    play(label, ZADA, ZADA_CARDS, [dealt])


def test_a_turn_whose_first_point_has_no_mana_has_its_highest(label):
    # Turn 1: the Heights enters tapped, no mana; a Sol Ring at {0} makes {W}, and
    # an Arcane Signet at {0} two more: 0, 1 and 3. Then the Heights' {W} too.
    engine = ManaEngine(replace(ANVIL.deck, rocks={SOL_RING: Rock("{0}", "W"), SIGNET: Rock("{0}", "W W")}))
    dealt = library([HEIGHTS, SOL_RING, SIGNET] + [CAVALRY] * 4, [CAVALRY] * 10, [])
    [[record]] = answer(label, engine, ANVIL_CARDS, [dealt])
    assert record["mana_by_turn"] == lists([3] + [4] * 9)
    assert record["w_by_turn"] == lists([3] + [4] * 9)
    play(label, engine, ANVIL_CARDS, [dealt])


# --- What one game or chunk leaves ---


def test_a_game_s_figures_do_not_stay_for_the_next_nor_a_chunk_s(label):
    # Four Mountains pay for the commander on turn 4 and an Expedite is castable
    # on turn 1; two Mountains and no payoff. The second chunk is the second game
    # alone.
    pays = library([MOUNTAIN] * 4 + [EXPEDITE] + [KIKI] * 2, [KIKI] * 10, [KIKI] * 3)
    never = library([MOUNTAIN] * 2 + [KIKI] * 5, [KIKI] * 10, [MOUNTAIN] * 2 + [EXPEDITE])
    first, second = answer(label, ZADA, ZADA_CARDS, [pays, never], [never])
    rich, poor, none = [1, 2, 3, 4, 4, 4, 4, 4, 4, 4], [1, 2, 2, 2, 2, 2, 2, 2, 2, 2], turns(*[0] * 10)
    assert first == [{
        "mana_by_turn": lists(rich, poor), "r_by_turn": lists(rich, poor), "zero_r_by_turn": none,
        "hand_land_counts": {"4": 1, "2": 1}, "mulligan_attempts": {"0": 2},
        "commander_castable_turn": [4], "commander_by_turn": turns(0, 0, 0, 1, 1, 1, 1, 1, 1, 1),
        "castable_spell_by_turn": turns(1, 0, 0, 0, 0, 0, 0, 0, 0, 0), "curve_out_games": 0,
        "tapped_land_turns": {"1": 0, "2": 0}, "engine_ready_by_turn": none}]
    assert second == [{
        "mana_by_turn": lists(poor), "r_by_turn": lists(poor), "zero_r_by_turn": none,
        "hand_land_counts": {"2": 1}, "mulligan_attempts": {"0": 1},
        "commander_castable_turn": [], "commander_by_turn": none,
        "castable_spell_by_turn": none, "curve_out_games": 0,
        "tapped_land_turns": {"1": 0, "2": 0}, "engine_ready_by_turn": none}]
    play(label, ZADA, ZADA_CARDS, [pays, never], [never])


# --- How many games, how much mana ---


def test_more_games_than_the_list_is_made_for_are_played(label):
    # engine-1b/record.blood makes room for 10,000 games at once.
    chunk = wire.Chunk(games=10_001, deals=wire.Seeded(seed=5))
    request = wire.build_request(*run.load("anvil-chorus"), [chunk], "chunk")
    [[record]] = json.loads(run.answered(request, label).stdout)["chunks"]
    assert [len(made) for made in record["mana_by_turn"].values()] == [10_001] * 10
    same_text(label, request)


def test_a_chunk_that_says_more_games_than_memory_holds_ends_with_its_deals(label):
    # No list is made for as many games as the request says.
    dealt = library([PLAINS] * 7, [CAVALRY] * 10, [])
    done = run.answered(request_of(ANVIL, ANVIL_CARDS, [dealt], games=2**60), label)
    assert (done.returncode, done.stdout, done.stderr) == (run.REFUSED, "", "no deal is left for a game: 1 are given\n")


# Built before a turn's mana was held in two bytes: they play any.
WIDE = {"stage1", "lto", "ids", "buffers", "payment"}


def of_much_mana(each: int, rocks: int) -> tuple[ManaEngine, list[str]]:
    """zada-hedron-grinder with a Sol Ring at {0} that makes ``each`` {R}, and a
    library of one Mountain and ``rocks`` of them, all in the opening hand."""
    engine = ManaEngine(replace(ZADA.deck, rocks={SOL_RING: Rock("{0}", " ".join("R" * each))}))
    return engine, library([MOUNTAIN] + [SOL_RING] * rocks + [KIKI] * (6 - rocks), [KIKI] * 10, [])


def test_as_much_mana_as_two_bytes_count_is_counted(label):
    # 65,534 and the Mountain's one.
    engine, dealt = of_much_mana(65_534, 1)
    [[record]] = answer(label, engine, ZADA_CARDS, [dealt])
    assert record["mana_by_turn"] == lists([65_535] * 10)
    assert record["r_by_turn"] == lists([65_535] * 10)
    play(label, engine, ZADA_CARDS, [dealt])


def too_much(mana: int) -> str:
    return f"the decklist's cards make {mana} mana: this engine counts 65535 a turn at most\n"


@pytest.mark.parametrize("each, rocks, mana", [
    pytest.param(65_535, 1, 65_536, id="one-more"),
    # Two copies of one card; turn 1 has 32,769, since a rock is cast once a turn.
    pytest.param(32_768, 2, 65_537, id="every-copy-counts"),
])
def test_more_mana_than_two_bytes_count_is_refused(each, rocks, mana, label):
    engine, dealt = of_much_mana(each, rocks)
    if label in WIDE:       # as Python does
        play(label, engine, ZADA_CARDS, [dealt])
        return
    done = run.answered(request_of(engine, ZADA_CARDS, [dealt]), label)
    assert (done.returncode, done.stdout, done.stderr) == (run.REFUSED, "", too_much(mana))


def test_mana_of_a_card_that_the_decklist_does_not_hold_does_not_count(label):
    engine, _ = of_much_mana(65_536, 1)
    dealt = library([MOUNTAIN] * 2 + [KIKI] * 5, [KIKI] * 10, [])
    [[record]] = answer(label, engine, ZADA_CARDS, [dealt])
    assert record["mana_by_turn"] == lists([1] + [2] * 9)
    play(label, engine, ZADA_CARDS, [dealt])


# --- When a decklist of too much mana is refused: at the start of each run of the
# --- simulation, one a chunk in the mode "chunk" and one a game in "per_game"


@pytest.mark.parametrize("mode, chunks, timers", [
    pytest.param("chunk", (0,), 0, id="a-chunk-of-no-games-in-one-record"),
    pytest.param("chunk", (0, 1), 0, id="a-chunk-of-no-games-in-one-record-before-another"),
    pytest.param("per_game", (1, 0), 0, id="the-first-chunk-plays"),
    pytest.param("per_game", (0, 1), 1, id="the-second-chunk-is-the-first-to-play"),
])
def test_too_much_mana_is_refused_where_the_first_record_starts(mode, chunks, timers, label):
    engine, dealt = of_much_mana(65_535, 1)
    request = wire.build_request(engine, dealt, ZADA_CARDS, [
        wire.Chunk(games=games, deals=wire.given(dealt, [dealt] * games)) for games in chunks], mode)
    if label in WIDE:
        same_text(label, request)
        return
    done = run.answered(request, label)
    assert (done.returncode, done.stdout, timed(done)) == (
        run.REFUSED, "", "".join(f"chunk {index} timed\n" for index in range(timers)) + too_much(65_536))


def test_too_much_mana_is_not_refused_where_no_record_starts(label):
    engine, dealt = of_much_mana(65_535, 1)
    request = wire.build_request(engine, dealt, ZADA_CARDS, [wire.Chunk(games=0, deals=wire.Given(orders=[]))], "per_game")
    done = run.answered(request, label)
    assert (done.returncode, done.stdout, timed(done)) == (0, '{"chunks":[[]]}', "chunk 0 timed\n")


# --- Too much mana beside another fault, in both modes. Before the first game come
# --- a land with no entry, a card with no type line, too many names, too much mana


def with_a_rock(engine, name: str) -> ManaEngine:
    """The declaration with the card a rock at {0} that makes 65,536 mana."""
    return ManaEngine(replace(engine.deck, rocks={name: Rock("{0}", " ".join(["W"] * 65_536))}))


@pytest.mark.parametrize("mode", ["chunk", "per_game"])
@pytest.mark.parametrize("beside, cards", [
    pytest.param(TOWER, ANVIL_CARDS, id="a-land-with-no-entry"),
    pytest.param(SWORDS, {**ANVIL_CARDS, SWORDS: {**ANVIL_CARDS[SWORDS], "type_line": None}}, id="a-card-with-no-type-line"),
])
def test_a_fault_that_python_finds_before_the_first_game_is_named_first(beside, cards, mode, label):
    dealt = library([PLAINS] * 3 + [SOL_RING, beside] + [CAVALRY] * 2, [CAVALRY] * 10, [])
    engine = with_a_rock(ANVIL, SOL_RING)
    done = run.answered(request_of(engine, cards, [dealt], mode=mode), label)
    assert (done.returncode, done.stdout, named(done.stderr, dealt)) == (run.REFUSED, "", {beside})
    play(label, engine, cards, [dealt], refused={beside})


@pytest.mark.parametrize("mode", ["chunk", "per_game"])
def test_too_many_names_are_named_first(mode, label):
    cards, dealt = many(257)
    engine = with_a_rock(ANVIL, "Card 100")
    if not numbers_cards(label):        # it plays both, as Python does
        play(label, engine, cards, [dealt])
        return
    done = run.answered(request_of(engine, cards, [dealt], mode=mode), label)
    assert (done.returncode, done.stdout, done.stderr) == (
        run.REFUSED, "", "the decklist holds 257 different names: this engine tells 256 cards apart\n")


@pytest.mark.parametrize("mode", ["chunk", "per_game"])
def test_too_much_mana_is_named_before_a_cost_that_a_game_reads(mode, label):
    dealt = library([PLAINS] * 3 + [SOL_RING, SWORDS] + [CAVALRY] * 2, [CAVALRY] * 10, [])
    engine, cards = with_a_rock(ANVIL, SOL_RING), with_costs(ANVIL_CARDS, {SWORDS: SNOW})
    done = run.answered(request_of(engine, cards, [dealt], mode=mode), label)
    if label in WIDE:       # as Python does
        assert_refused(done, {SNOW}, dealt)
        play(label, engine, cards, [dealt], refused={SNOW})
        return
    assert (done.returncode, done.stdout, done.stderr) == (run.REFUSED, "", too_much(65_539))
