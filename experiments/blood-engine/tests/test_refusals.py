"""When a card's cost is read, and which fault a refusal names: made-up
declarations and card data played through the Python engine, the reference, and
through every listed binary (``STAGES`` in adapter/run.py).

    uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_refusals.py

Python prices a card when a game first reads its cost: ``Cards.printed_cost``
for a mana card about to be cast, ``Cards.spell`` for every card in the hand at
each point of a turn, up to the first point that pays for one of them
(``ManaEngine.castable``). A cost that no game reads refuses nothing. Each case
is one of the three decks' declarations, changed where it says so, on a small
library dealt in a given order. Python and the binary must both play the case to
the same record or both refuse it, naming the cards and symbols that the case
states. Beside each case that refuses nothing stands a contrasting one, in which
the same card in the same data is read and refused.
"""

import re
from dataclasses import replace
from unittest.mock import patch

import pytest

import mana_engine_lib
import run
import wire
from mana_engine_lib import Goes, Land, ManaEngine, Rock
from records import differences, named

# Symbols that the engine refuses to price: a generic hybrid one and snow.
ODD, SNOW = "{2/W}", "{S}"

ANVIL, _, ANVIL_CARDS = run.load("anvil-chorus")        # white alone; Plains ranks above the other lands
PLAINS, SWORDS, PATH = "Plains", "Swords to Plowshares", "Path to Exile"        # the last two {W}
CAVALRY = "Moonshaker Cavalry"      # {5}{W}{W}{W}: no hand below ever pays for it
FARMER = "Stoic Farmer"             # {3}{W}, a search: a Plains card, to the hand and not to be played that turn
EMERIA = "Emeria's Call // Emeria, Shattered Skyclave"      # an ordinary land, no spell, by the declaration
SOL_RING = "Sol Ring"

ZADA, _, ZADA_CARDS = run.load("zada-hedron-grinder")
MOUNTAIN, KIKI = "Mountain", "Kiki-Jiki, Mirror Breaker"    # {2}{R}{R}{R}: three Mountains never pay for it
BURIED_RUIN = "Buried Ruin"         # {C}
VALAKUT = "Valakut Awakening // Valakut Stoneforge"     # a land declared a castable spell too; ranks last
EXPEDITE = "Expedite"               # a payoff, {R}

BROODFIRE, _, BROODFIRE_CARDS = run.load("broodfire-hatchery")
FOREST, WURM = "Forest", "Worldspine Wurm"      # {8}{G}{G}{G}: no hand below ever pays for it
LORE, VISITS = "Nature's Lore", "Three Visits"  # searches, {1}{G} each: a Forest card onto the battlefield
BIRDS = "Birds of Paradise"         # a mana creature, {G}


def with_costs(cards: dict, costs: dict[str, str | None]) -> dict:
    """The card data with other mana costs."""
    return {**cards, **{name: {**cards[name], "mana_cost": cost} for name, cost in costs.items()}}


def library(hand: list[str], draws: list[str], bottom: list[str]) -> list[str]:
    """The seven cards of the opening hand, those of the ten turns and those
    that no turn draws, each in the order drawn. The top is the list's end."""
    assert (len(hand), len(draws)) == (7, 10)
    return [*hand, *draws, *bottom][::-1]


def python_plays(engine, cards: dict, decklist: list[str], libraries: list[list[str]], games: int) -> dict:
    """The games, each library dealt as it stands."""
    deals = iter(libraries)
    with patch.object(mana_engine_lib.random, "shuffle", lambda dealt: dealt.__setitem__(slice(None), next(deals))):
        return engine.run_simulation(decklist, cards, games)


def play(label: str, engine, cards: dict, *chunks: list[list[str]], refused: set[str] = frozenset(),
         decklist: list[str] | None = None, games: int | None = None) -> list[dict]:
    """The chunks, each a library a game (or ``games`` games, for those that take
    mulligans), through Python and through one request to the label's binary:
    both play them to the same records, or, where ``refused`` names something,
    both refuse and name that, after as many chunks played. Python's records."""
    records, error = [], None
    decklist = decklist or chunks[0][0]
    try:
        for libraries in chunks:
            records.append(python_plays(engine, cards, decklist, libraries, games or len(libraries)))
    except ValueError as raised:
        error = raised
    request = wire.build_request(engine, decklist, cards, [
        wire.Chunk(games=games or len(libraries), deals=wire.given(decklist, libraries)) for libraries in chunks], "chunk")
    if refused:
        assert error is not None, "Python plays it"
        assert named(str(error), decklist) == refused
        assert_refused(run.answered(request, label), refused, decklist, played=len(records))
    else:
        assert error is None, f"Python refuses it: {error}"
        for ours, [theirs] in zip(records, run.run_blood(request, label).chunks, strict=True):
            assert not differences(ours, theirs)
    return records


def assert_refused(done, refused: set[str], decklist: list[str], played: int = 0) -> None:
    """Refused with no output. Stderr's last line says why; before it stands the
    timer line of each chunk played. ``done`` is ``run.answered``'s: the error
    that ``run_blood`` raises does not tell what a refusal left on stdout."""
    assert (done.returncode, done.stdout) == (run.REFUSED, "")
    *timers, why = done.stderr.splitlines()
    assert named(why, decklist) == refused
    assert re.fullmatch("".join(rf"chunk {index} loop_ns [0-9]+\n" for index in range(played)),
                        "".join(f"{line}\n" for line in timers))


def castable_turns(record: dict) -> list[int]:
    return list(record["castable_spell_by_turn"].values())


# --- A cost that no game reads ---

HAND = [PLAINS] * 3 + [CAVALRY] * 4


def undrawn(name: str) -> list[str]:
    """Three Plains and fourteen Cavalries drawn, the card below them."""
    return library(HAND, [CAVALRY] * 10, [name])


def drawn_last(name: str) -> list[str]:
    """The same cards, this one drawn on turn 10."""
    return library(HAND, [CAVALRY] * 9 + [name], [CAVALRY])


@pytest.mark.parametrize("name, cost, refused", [
    pytest.param(SWORDS, ODD, ODD, id="an-unpriced-spell"),
    pytest.param(FARMER, "", FARMER, id="a-blank-mana-card"),
])
def test_a_card_that_no_game_draws_refuses_nothing(name, cost, refused, label):
    # Ten turns draw seventeen cards and nothing searches, so the eighteenth is
    # in no hand. Drawn as the last of the seventeen, it is refused.
    cards = with_costs(ANVIL_CARDS, {name: cost})
    [record] = play(label, ANVIL, cards, [undrawn(name)])
    assert castable_turns(record) == [0] * 10
    assert list(record["mana_by_turn"].values()) == [[1], [2]] + [[3]] * 8
    play(label, ANVIL, cards, [drawn_last(name)], refused={refused})


# Emeria's Call as a land that is a castable spell too and that the Farmer finds,
# ranked above the Plains.
FOUND = ManaEngine(replace(ANVIL.deck, lands={
    **ANVIL.deck.lands, EMERIA: Land("W", 4, types="Plains", castable=True)}))


def test_an_unpriced_card_only_in_a_later_point_s_hand_refuses_nothing_once_the_first_pays(label):
    # Four Plains, a land drop each, and no other land but the Emeria's Call at
    # the library's bottom. Turn 4's first point has four mana and pays for the
    # Swords. The Farmer, then cast for the four, finds the Emeria's Call, which
    # goes to the hand and is there at the second point alone: turn 5's land drop
    # takes it, the one land in the hand, before that turn's first point. Its
    # land drop is all it is ever used for, and no point after the first is
    # priced on turn 4.
    assert ANVIL.deck.searches[FARMER].goes == (Goes.WAIT,)
    cards = with_costs(ANVIL_CARDS, {EMERIA: ODD})

    def game(spell):
        return library([PLAINS] * 4 + [spell, FARMER, CAVALRY], [CAVALRY] * 10, [CAVALRY, EMERIA])
    [record] = play(label, FOUND, cards, [game(SWORDS)])
    assert castable_turns(record) == [1] * 10
    assert list(record["mana_by_turn"].values()) == [[1], [2], [3], [4]] + [[5]] * 6
    # A Cavalry for the Swords: turn 4's first point pays for nothing, so the
    # second is priced, and the Emeria's Call is in its hand.
    play(label, FOUND, cards, [game(CAVALRY)], refused={ODD})


# --- A blank cost, by reader ---


@pytest.mark.parametrize("blank", ["", "  ", None])
def test_a_blank_cost_refuses_a_mana_card(blank, label):
    # The Farmer is in the hand on turn 1, and a search is read there whether or
    # not it can be paid (``Game.cast_search``).
    dealt = library([PLAINS] * 3 + [FARMER] + [CAVALRY] * 3, [CAVALRY] * 10, [])
    play(label, ANVIL, with_costs(ANVIL_CARDS, {FARMER: blank}), [dealt], refused={FARMER})


@pytest.mark.parametrize("blank", ["", "  ", None])
def test_a_blank_cost_of_a_spell_is_passed_over(blank, label):
    # The Swords is in the hand all game, and nothing else there is payable: it
    # is a castable spell from turn 1 at its own cost, refused at an unpriced one
    # and passed over at none.
    dealt = library([PLAINS] * 3 + [SWORDS] + [CAVALRY] * 3, [CAVALRY] * 10, [])
    [record] = play(label, ANVIL, with_costs(ANVIL_CARDS, {SWORDS: blank}), [dealt])
    assert castable_turns(record) == [0] * 10
    [record] = play(label, ANVIL, ANVIL_CARDS, [dealt])
    assert castable_turns(record) == [1] * 10
    play(label, ANVIL, with_costs(ANVIL_CARDS, {SWORDS: ODD}), [dealt], refused={ODD})


@pytest.mark.parametrize("engine, cards, hand, name", [
    # A mana creature: the turn sorts every one in the hand by its cost
    # (``Game.mana_cards``) before it casts any. The cast reads the cost again,
    # off the same memo: no deck of the three has a creature that the sort has
    # not read first.
    pytest.param(BROODFIRE, BROODFIRE_CARDS, [PLAINS] * 3 + [WURM] * 3, BIRDS, id="a-mana-creature"),
    # A payoff: read for the cast at the end of ``Game.play_turn``.
    pytest.param(ZADA, ZADA_CARDS, [BURIED_RUIN] * 3 + [KIKI] * 3, EXPEDITE, id="a-payoff"),
])
def test_a_blank_cost_refuses_a_mana_creature_and_a_payoff(engine, cards, hand, name, label):
    # In the hand on turn 1, beside lands that never make its colour: it is read
    # whether or not it can be paid. ``Cards.spell`` would pass it over. At the
    # library's bottom it is not read.
    cards, big = with_costs(cards, {name: ""}), hand[-1]
    play(label, engine, cards, [library([*hand, name], [big] * 10, [big])], refused={name})
    [record] = play(label, engine, cards, [library([*hand, big], [big] * 10, [name])])
    assert list(record["mana_by_turn"].values()) == [[1], [2]] + [[3]] * 8


def test_a_search_passed_over_as_a_spell_is_refused_once_it_is_to_be_cast(label):
    # broodfire-hatchery alone reads one card both ways: a search counts as a
    # castable spell, and one is cast a turn, Nature's Lore first.
    # Turn 2 draws the blank Three Visits. The Lore is cast for the two Forests'
    # mana, which is the turn's one search, so the Visits is not read as a mana
    # card; the turn's first point pays for the Lore and reads the Visits too, as
    # a spell, and passes over it. Turn 3 has no Lore: the Visits is the search
    # to cast, and its blank cost is refused.
    assert (BROODFIRE.deck.rules.searches_a_turn, BROODFIRE.deck.rules.searches_are_spells) == (1, True)
    assert list(BROODFIRE.deck.searches) == [LORE, VISITS]
    cards = with_costs(BROODFIRE_CARDS, {VISITS: ""})
    play(label, BROODFIRE, cards,
         [library([FOREST] * 2 + [LORE] + [WURM] * 4, [WURM, VISITS] + [WURM] * 8, [FOREST] * 2)], refused={VISITS})
    # A Lore for every turn from 2 to 10, nine of them, each putting a Forest out:
    # drawn on turn 10, the Visits is passed over there and no turn follows. Two
    # Forests in the hand, so 1, 2 + 1 and one more a turn.
    [record] = play(label, BROODFIRE, cards, [
        library([FOREST] * 2 + [LORE] * 5, [LORE] * 4 + [WURM] * 5 + [VISITS], [FOREST] * 9)])
    assert list(record["mana_by_turn"].values()) == [[1], [2], [3], [4], [5], [6], [7], [8], [9], [10]]


# --- An unpriced cost on a card that is no spell, or is one beside ---


def test_an_unpriced_cost_on_an_ordinary_land_is_not_read(label):
    # The Emeria's Call is in the hand at the points of turns 1 to 3, while the
    # Plains, ranked higher, are played; a land that is not declared castable has
    # no cost to read. Declared so, and nothing else changed, it is refused.
    dealt = library([PLAINS] * 3 + [EMERIA] + [CAVALRY] * 3, [CAVALRY] * 10, [])
    cards = with_costs(ANVIL_CARDS, {EMERIA: ODD})
    [record] = play(label, ANVIL, cards, [dealt])
    assert list(record["mana_by_turn"].values()) == [[1], [2], [3]] + [[4]] * 7
    lands = {**ANVIL.deck.lands, EMERIA: replace(ANVIL.deck.lands[EMERIA], castable=True)}
    play(label, ManaEngine(replace(ANVIL.deck, lands=lands)), cards, [dealt], refused={ODD})


def test_an_unpriced_cost_on_a_castable_land_is_read_once_a_game_holds_it(label):
    # zada-hedron-grinder's own declaration. Turn 1 plays a Mountain, which ranks
    # above Valakut, so Valakut is in the hand at the turn's point; and at the
    # library's bottom in the second game, where it is not read.
    cards = with_costs(ZADA_CARDS, {VALAKUT: "{2/R}"})
    assert ZADA.deck.lands[VALAKUT].castable
    play(label, ZADA, cards, [library([MOUNTAIN] * 3 + [VALAKUT] + [KIKI] * 3, [KIKI] * 10, [KIKI])],
         refused={"{2/R}"})
    [record] = play(label, ZADA, cards, [library([MOUNTAIN] * 3 + [KIKI] * 4, [KIKI] * 10, [VALAKUT])])
    assert list(record["mana_by_turn"].values()) == [[1], [2]] + [[3]] * 8


def test_a_rock_s_cost_in_the_card_data_is_not_read(label):
    # A rock costs what the declaration says, {1} here. The ring is in the hand at
    # turn 1's first point, where a rock is no spell, and is cast from it:
    #   turn 1 a Plains, {W}, then {C}{C} once it paid; then a Plains more, 2 + 2
    #   and 3 + 2.
    # With no ring among the declared rocks it is a spell like another, and refused.
    dealt = library([PLAINS] * 3 + [SOL_RING] + [CAVALRY] * 3, [CAVALRY] * 10, [])
    cards = with_costs(ANVIL_CARDS, {SOL_RING: ODD})
    [record] = play(label, ANVIL, cards, [dealt])
    assert list(record["mana_by_turn"].values()) == [[2], [4]] + [[5]] * 8
    rocks = {name: rock for name, rock in ANVIL.deck.rocks.items() if name != SOL_RING}
    play(label, ManaEngine(replace(ANVIL.deck, rocks=rocks)), cards, [dealt], refused={ODD})


def test_a_rock_s_unpriced_cost_in_the_declaration_is_refused_before_any_chunk(label):
    # Python refuses it as the declaration is made, before there is an engine, so
    # the adapter cannot be given one: the request is a good one with that cost
    # put in on the wire. It holds no chunk and its decklist no ring, so nothing
    # but the engine's construction can read it.
    rocks = {**ANVIL.deck.rocks, SOL_RING: Rock(ODD, "C C")}
    with pytest.raises(ValueError) as raised:
        ManaEngine(replace(ANVIL.deck, rocks=rocks))
    assert named(str(raised.value), []) == {ODD}
    good = wire.build_request(ANVIL, [PLAINS], ANVIL_CARDS, [], "chunk")
    assert run.run_blood(good, label).chunks == []
    rocks = [replace(rock, cost=ODD) if rock.name == SOL_RING else rock for rock in good.deck.rocks]
    assert_refused(run.answered(replace(good, deck=replace(good.deck, rocks=rocks)), label), {ODD}, [])


# --- Two faults at once ---


@pytest.mark.parametrize("first, second, refused", [(SWORDS, PATH, ODD), (PATH, SWORDS, SNOW)])
def test_of_two_unpriced_cards_in_a_hand_the_first_drawn_is_named(first, second, refused, label):
    # Both are in the hand at turn 1's point. The decklist holds them the other
    # way round, so an engine that reads down the decklist names the other.
    dealt = library([PLAINS] * 3 + [first, second] + [CAVALRY] * 2, [CAVALRY] * 10, [])
    play(label, ANVIL, with_costs(ANVIL_CARDS, {SWORDS: ODD, PATH: SNOW}), [dealt], refused={refused},
         decklist=[second, first] + [PLAINS] * 3 + [CAVALRY] * 12)


def test_a_blank_mana_card_is_named_before_an_unpriced_spell(label):
    # Both are in the hand on turn 1, the Swords first: the turn casts its mana
    # cards before its points are priced.
    dealt = library([PLAINS] * 3 + [SWORDS, FARMER] + [CAVALRY] * 2, [CAVALRY] * 10, [])
    play(label, ANVIL, with_costs(ANVIL_CARDS, {SWORDS: ODD, FARMER: ""}), [dealt], refused={FARMER},
         decklist=[SWORDS, FARMER] + [PLAINS] * 3 + [CAVALRY] * 12)


TOWER, BRUSHLAND = "Command Tower", "Brushland"     # lands that anvil-chorus does not declare


@pytest.mark.parametrize("held, untyped, refused", [
    pytest.param([TOWER, BRUSHLAND], [], BRUSHLAND, id="two-lands-with-no-entry-the-first-by-name"),
    pytest.param([SWORDS, PATH], [SWORDS, PATH], SWORDS, id="two-cards-with-no-type-line-the-first-in-the-decklist"),
    pytest.param([SWORDS, TOWER], [SWORDS], TOWER, id="a-land-with-no-entry-before-a-card-with-no-type-line"),
])
def test_of_two_faults_found_before_the_first_game(held, untyped, refused, label):
    # The decklist opens with the two. An unpriced card in every hand of the game
    # shows that none is dealt before.
    decklist = [*held, *[PLAINS] * 3, *[CAVALRY] * 12]
    cards = with_costs(ANVIL_CARDS, {CAVALRY: SNOW})
    cards = {**cards, **{name: {**cards[name], "type_line": None} for name in untyped}}
    play(label, ANVIL, cards, [decklist], refused={refused})


# --- Several chunks ---


def test_a_refusal_in_the_second_chunk_leaves_no_output(label):
    # The first chunk's two games never draw the unpriced Swords and play to a
    # record, alone and as the first of two chunks; the second chunk's game draws
    # it on its last turn. The first chunk is played, as its timer line says, and
    # the whole request is refused.
    cards = with_costs(ANVIL_CARDS, {SWORDS: ODD})
    first = [undrawn(SWORDS)] * 2
    [record] = play(label, ANVIL, cards, first)
    assert record["mulligan_attempts"] == {0: 2}
    play(label, ANVIL, cards, first, first)
    # Python's records are the first chunk's; ``play`` holds the binary to as many timers.
    assert len(play(label, ANVIL, cards, first, [drawn_last(SWORDS)], refused={ODD})) == 1
