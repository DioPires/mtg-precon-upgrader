"""Cards by number (engine-1b/ids.blood): what the order of the cards' names or
of the declaration decides, copies of one card, and how many names there may be.
Made-up small libraries, played through the Python engine, the reference, and
through every listed binary (``STAGES`` in adapter/run.py).

    uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_numbered_cards.py

In each tie the hand and the decklist hold the two cards in the order that gives
the other answer, so neither the place in the hand, nor that in the decklist,
nor an id given in the decklist's order passes for the name.

(The file's name holds no binary's label, since ``-k LABEL`` would then pick all of it.)
"""

from dataclasses import replace

import pytest

import run
import wire
from mana_engine_lib import Goes, LandSearch, ManaEngine, PayoffsCast
from records import differences
from test_refusals import (
    ANVIL, ANVIL_CARDS, BIRDS, BROODFIRE, BROODFIRE_CARDS, CAVALRY, EMERIA, EXPEDITE, FOREST, KIKI, LORE, MOUNTAIN,
    ODD, PATH, PLAINS, SNOW, SOL_RING, SWORDS, VALAKUT, VISITS, WURM, ZADA, ZADA_CARDS, library, play, python_plays,
    with_costs)

WAR_ROOM, SIGNET = "War Room", "Arcane Signet"
ELVES, STOMPING, TEMPLE = "Llanowar Elves", "Stomping Ground", "Temple Garden"
MAP = "Archaeomancer's Map"     # a search, {2}{W}
WISPS = "Crimson Wisps"         # a payoff, {R}, as Expedite is


def by_turn(record: dict, key: str) -> list[int]:
    """The figure of a record of one game, turn by turn."""
    return [figure for [figure] in record[key].values()]


# --- Ties broken by name ---

# Two lands of one rank in anvil-chorus's land drop: 10 when it enters untapped,
# 2 a colour, and its own (scripts/mana_simulation_anvil_chorus.py). Emeria's
# Call, {W}, 10 + 2 + 0 = 12; War Room, {C}, 10 + 0 + 2 = 12.
assert (ANVIL.deck.lands[EMERIA].rank, ANVIL.deck.lands[WAR_ROOM].rank) == (0, 2)


def test_of_two_lands_of_one_rank_the_last_by_name_is_played(label):
    [record] = play(label, ANVIL, ANVIL_CARDS, [library([EMERIA, WAR_ROOM] + [CAVALRY] * 5, [CAVALRY] * 10, [])],
                    decklist=[WAR_ROOM, EMERIA] + [CAVALRY] * 15)
    assert by_turn(record, "mana_by_turn") == [1] + [2] * 9
    assert by_turn(record, "w_by_turn") == [0] + [1] * 9        # War Room on turn 1


def test_of_two_lands_of_one_rank_the_first_by_name_is_bottomed(label):
    # Two sevens of Cavalries, a free mulligan and a paid one, then a seven of
    # lands alone, of which the lowest in the land drop goes to the bottom: a
    # Plains is 10 + 2 + 3 = 15, so one of the two. War Room stays and is turn 6's
    # land drop, the sixth mana and no sixth {W}.
    lands = [WAR_ROOM] + [PLAINS] * 5 + [EMERIA]
    spells = library([CAVALRY] * 7, [CAVALRY] * 10, lands)
    [record] = play(label, ANVIL, ANVIL_CARDS, [spells, spells, library(lands, [CAVALRY] * 10, [CAVALRY] * 7)],
                    decklist=[WAR_ROOM, EMERIA] + [PLAINS] * 5 + [CAVALRY] * 17, games=1)
    assert record["mulligan_attempts"] == {2: 1}
    assert by_turn(record, "mana_by_turn") == [1, 2, 3, 4, 5] + [6] * 5
    assert by_turn(record, "w_by_turn") == [1, 2, 3, 4] + [5] * 6


def test_of_two_mana_creatures_of_one_cost_the_first_by_name_is_cast(label):
    # One {G} on turn 1 pays for one of them, which makes its mana from turn 2:
    # a Birds of Paradise, any colour. Llanowar Elves, {G} alone, follow then.
    [record] = play(label, BROODFIRE, BROODFIRE_CARDS,
                    [library([FOREST] * 2 + [ELVES, BIRDS] + [WURM] * 3, [WURM] * 10, [])],
                    decklist=[ELVES, BIRDS] + [FOREST] * 2 + [WURM] * 13)
    assert by_turn(record, "mana_by_turn") == [1, 3] + [4] * 8
    assert by_turn(record, "w_by_turn") == [0] + [1] * 9


# --- Order that no name decides ---


@pytest.mark.parametrize("bottom, colours", [
    pytest.param([STOMPING, TEMPLE], {"w": 1, "r": 0}, id="the-last-by-name"),
    pytest.param([TEMPLE, STOMPING], {"w": 0, "r": 1}, id="the-first-by-name"),
])
def test_of_two_lands_as_good_a_search_finds_the_nearest_to_the_bottom(bottom, colours, label):
    # Turn 2's two Forests pay for Nature's Lore. Each of the two enters untapped
    # with one colour more than the {G} out. It is spent at the turn's second point.
    [record] = play(label, BROODFIRE, BROODFIRE_CARDS,
                    [library([FOREST] * 2 + [LORE] + [WURM] * 4, [WURM] * 10, bottom)])
    assert by_turn(record, "mana_by_turn") == [1, 2] + [3] * 8
    assert {colour: by_turn(record, f"{colour}_by_turn") for colour in colours} == {
        colour: [0] + [made] * 9 for colour, made in colours.items()}


@pytest.mark.parametrize("held, castable", [([SWORDS, PATH], [0] + [1] * 9), ([PATH, SWORDS], [1] * 10)])
def test_of_two_spells_of_one_mana_value_the_first_in_the_hand_is_bottomed(held, castable, label):
    # A paid mulligan as above; both have the mana value 1. The Path to Exile left
    # in the hand is paid for from turn 2, the Swords to Plowshares from turn 1.
    cards = with_costs(ANVIL_CARDS, {PATH: "{W}{W}"})
    kept = held + [PLAINS] * 5
    dealt = library([CAVALRY] * 7, [CAVALRY] * 10, kept)
    [record] = play(label, ANVIL, cards, [dealt, dealt, library(kept, [CAVALRY] * 10, [CAVALRY] * 7)], games=1)
    assert record["mulligan_attempts"] == {2: 1}
    assert list(record["castable_spell_by_turn"].values()) == castable


def test_rocks_are_cast_in_the_declaration_s_order(label):
    # A Plains pays for the Sol Ring, whose two pay for the Arcane Signet on the
    # same turn: from turn 2 two Plains, {C}{C} and {W}. By name the Signet comes
    # first, which one mana does not pay for: 4 on turn 2.
    assert list(ANVIL.deck.rocks) == [SOL_RING, SIGNET]
    [record] = play(label, ANVIL, ANVIL_CARDS,
                    [library([PLAINS] * 2 + [SIGNET, SOL_RING] + [CAVALRY] * 3, [CAVALRY] * 10, [])])
    assert by_turn(record, "mana_by_turn") == [2] + [5] * 9
    assert by_turn(record, "w_by_turn") == [1] + [3] * 9


def test_searches_are_cast_in_the_declaration_s_order(label):
    # The three decks declare their searches in the order of the names. Here Three
    # Visits stands first, for a Forest, and Nature's Lore finds a Plains. One
    # search is cast a turn, so the Plains comes on turn 3.
    engine = ManaEngine(replace(BROODFIRE.deck, searches={
        VISITS: LandSearch("Forest", (Goes.BATTLEFIELD,)), LORE: LandSearch("Plains", (Goes.BATTLEFIELD,))}))
    [record] = play(label, engine, BROODFIRE_CARDS,
                    [library([FOREST] * 2 + [LORE, VISITS] + [WURM] * 3, [WURM] * 10, [PLAINS, FOREST])])
    assert by_turn(record, "mana_by_turn") == [1, 2, 3] + [4] * 7
    assert by_turn(record, "w_by_turn") == [0, 0] + [1] * 8


def test_payoffs_are_cast_as_they_stand_in_the_hand(label):
    # One mana casts the Wisps; two the Fists of Flame, {1}{R}, which stand next;
    # three the other two. By name the three of {R} would all be cast by turn 2.
    [record] = play(label, ZADA, ZADA_CARDS,
                    [library([MOUNTAIN] * 3 + [WISPS, "Fists of Flame", EXPEDITE, "Ancestral Anger"], [KIKI] * 10, [])])
    assert list(record["engine_ready_by_turn"].values()) == [0, 0] + [1] * 8


# --- The two costs of a card ---


def test_a_mana_card_whose_cost_was_read_is_still_no_spell(label):
    # Archaeomancer's Map, {2}{W}, read as a mana card from turn 1 and never cast:
    # the library holds no Plains to find. A search is no spell in this deck, so
    # three Plains have nothing to pay for. (The other way round, a card passed
    # over as a spell and refused as a mana card: test_refusals.py.)
    assert MAP in ANVIL.deck.searches and not ANVIL.deck.rules.searches_are_spells
    [record] = play(label, ANVIL, ANVIL_CARDS,
                    [library([PLAINS] * 3 + [MAP] + [CAVALRY] * 3, [CAVALRY] * 10, [])])
    assert list(record["castable_spell_by_turn"].values()) == [0] * 10


# --- Copies ---

# Which of two copies leaves a zone shows in what is left in it. Python takes the
# first one (``list.remove`` in ``Game.find`` and ``Game.play_turn``): the nearest
# to the library's bottom, the first in the hand.


def test_a_search_takes_the_copy_nearest_to_the_bottom(label):
    # Once turn 2 is drawn the library holds, from the top, a Forest, seven Wurms
    # and a Forest. Nature's Lore takes the one at the bottom, so turn 3 draws the
    # other, its land drop: two played, one found, one drawn, four mana. With the
    # top one taken turn 3 would draw a Wurm: three.
    [record] = play(label, BROODFIRE, BROODFIRE_CARDS,
                    [library([FOREST] * 2 + [LORE] + [WURM] * 4, [WURM] * 2 + [FOREST] + [WURM] * 7, [FOREST])])
    assert by_turn(record, "mana_by_turn") == [1, 2] + [4] * 8


def test_the_land_drop_takes_the_first_copy_in_the_hand(label):
    # Two copies of a land that is a spell too, one on each side of a Kiki-Jiki.
    # Turn 1 plays the first, so the first unpriced cost left in the hand is the
    # Kiki-Jiki's, and the refusal names its symbol, {S}; with the second played it
    # would be the land's, {2/W}. The refusal does not name the card.
    cards = with_costs(ZADA_CARDS, {VALAKUT: ODD, KIKI: SNOW})
    play(label, ZADA, cards, [library([VALAKUT, KIKI, VALAKUT] + [KIKI] * 4, [KIKI] * 10, [])], refused={SNOW})


@pytest.mark.parametrize("second, ready", [(EXPEDITE, [0] * 10), (WISPS, [0] + [1] * 9)])
def test_two_copies_are_one_card(second, ready, label):
    # A payoff is cast once a game: a second copy stays in the hand. Another
    # payoff of the same cost is cast on turn 2.
    engine = ManaEngine(replace(ZADA.deck, figures={"two_by_turn": PayoffsCast(2)}))
    [record] = play(label, engine, ZADA_CARDS,
                    [library([MOUNTAIN] * 3 + [EXPEDITE, second] + [KIKI] * 2, [KIKI] * 10, [])])
    assert list(record["two_by_turn"].values()) == ready


def play_beside(label: str, cards: dict, dealt: list[str], other: str) -> dict:
    """The record of one game of anvil-chorus's declaration where ``cards`` holds
    ``other`` too, a card that the decklist does not: the binary's with its data
    in the request, the binary's without, and Python's, all equal. The data stand
    first in the request, where ``wire.build_request`` puts the decklist's cards
    alone."""
    assert other in cards and other not in dealt
    chunk = wire.Chunk(games=1, deals=wire.given(dealt, [dealt]))
    request = wire.build_request(ANVIL, dealt, cards, [chunk], "chunk")
    beside = replace(request, cards=[wire.card_of(other, cards[other]), *request.cards])
    [[without]] = run.run_blood(request, label).chunks
    [[theirs]] = run.run_blood(beside, label).chunks
    assert theirs == without
    ours = python_plays(ANVIL, cards, dealt, [dealt], 1)
    assert not differences(ours, theirs)
    return ours


def test_a_card_that_the_decklist_does_not_hold_changes_nothing(label):
    # Its name stands before every other; the declaration knows it, a search that
    # the deck could cast.
    dealt = library([PLAINS] * 3 + [CAVALRY] * 4, [PLAINS] * 2 + [CAVALRY] * 8, [])
    record = play_beside(label, ANVIL_CARDS, dealt, MAP)
    assert by_turn(record, "mana_by_turn") == [1, 2, 3, 4] + [5] * 6


# --- How many names ---


def spells(count: int) -> dict[str, dict]:
    """Made-up instants of {W}."""
    return {f"Card {number:03}": {"type_line": "Instant", "mana_cost": "{W}", "cmc": 1.0} for number in range(count)}


def numbers_cards(label: str) -> bool:
    """Whether the binary holds a card as a byte: all but stage 1's source."""
    return run.STAGES[label].folder.name != "engine"


def many(names: int) -> tuple[dict, list[str]]:
    """Card data and a library of three Plains and one copy each of ``names`` - 1
    spells. The Plains are the last by name."""
    others = spells(names - 1)
    held = list(others)
    return {PLAINS: ANVIL_CARDS[PLAINS], **others}, library([PLAINS] * 3 + held[:4], held[4:14], held[14:])


def test_a_decklist_of_as_many_names_as_a_byte_has_values_is_played(label):
    # 256 names, 258 cards: copies do not count.
    cards, dealt = many(256)
    assert (len(set(dealt)), len(dealt)) == (256, 258)
    [record] = play(label, ANVIL, cards, [dealt])
    assert by_turn(record, "w_by_turn") == [1, 2] + [3] * 8
    assert list(record["castable_spell_by_turn"].values()) == [1] * 10


def test_a_name_that_only_the_card_data_hold_does_not_count(label):
    # The same 256 names, and a 257th that the request's cards alone hold.
    cards, dealt = many(256)
    record = play_beside(label, {**cards, MAP: ANVIL_CARDS[MAP]}, dealt, MAP)
    assert by_turn(record, "w_by_turn") == [1, 2] + [3] * 8


def test_a_decklist_of_one_name_more_is_refused(label):
    # Python plays it, and stage 1, whose cards are names.
    cards, dealt = many(257)
    if not numbers_cards(label):
        play(label, ANVIL, cards, [dealt])
        return
    chunk = wire.Chunk(games=1, deals=wire.given(dealt, [dealt]))
    done = run.answered(wire.build_request(ANVIL, dealt, cards, [chunk], "chunk"), label)
    assert (done.returncode, done.stdout) == (run.REFUSED, "")
    assert done.stderr == "the decklist holds 257 different names: this engine tells 256 cards apart\n"


def test_too_many_names_are_refused_after_every_fault_that_python_names(label):
    # The last of the checks before the first game: a card with no type line.
    cards, dealt = many(257)
    cards["Card 100"]["type_line"] = None
    play(label, ANVIL, cards, [dealt], refused={"Card 100"})
