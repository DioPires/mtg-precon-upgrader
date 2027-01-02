"""Games that share their storage (engine-1b/scratch.blood): what one game, turn
or step leaves in a list must not reach the next. The games of a chunk are
played one after another, so here a game that leaves much behind comes before
one that has less. Played through the Python engine, the reference, which makes
every list anew, and through every listed binary (``STAGES`` in adapter/run.py).

    uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_storage_between_games.py

In most cases a chunk holds two games, and the figures of the second are written
out: a list a turn holds one figure a game, the second game's last.

(The file's name holds no binary's label, since ``-k LABEL`` would then pick all of it.)
"""

from collections import Counter
from dataclasses import replace

import pytest

import run
import wire
from mana_engine_lib import Goes, LandSearch, ManaEngine, Tapped
from records import differences
from test_numbered_cards import ELVES, MAP, SIGNET, STOMPING, TEMPLE, WAR_ROOM, WISPS
from test_refusals import (
    ANVIL, ANVIL_CARDS, BIRDS, BROODFIRE, BROODFIRE_CARDS, BURIED_RUIN, CAVALRY, EXPEDITE, FOREST, KIKI, LORE,
    MOUNTAIN, PLAINS, SOL_RING, SWORDS, VISITS, WURM, ZADA, ZADA_CARDS, library, play, with_costs)

ANGER = "Ancestral Anger"       # a payoff, {R}, as Expedite and Crimson Wisps are
SOLEMN = "Solemn Simulacrum"    # a search: a basic land onto the battlefield tapped
KARPLUSAN = "Karplusan Forest"  # {R} or {G}
HEIGHTS = "Windbrisk Heights"   # enters tapped: the lowest of anvil-chorus's lands in the land drop


def by_turn(record: dict, key: str, game: int = 0) -> list[int]:
    """One game's figure, turn by turn."""
    return [figures[game] for figures in record[key].values()]


def counted(record: dict, key: str) -> list[int]:
    """The games counted, turn by turn."""
    return list(record[key].values())


def in_turn(label: str, engine, cards: dict, *games: list[str]) -> dict:
    """One chunk of these games, each a library of the same cards."""
    assert all(Counter(game) == Counter(games[0]) for game in games)
    [record] = play(label, engine, cards, list(games))
    return record


# --- A game's zones ---


def test_the_lands_rocks_and_hand_of_a_game_do_not_stay(label):
    # The first game: a Plains pays for the Sol Ring, whose two pay for the
    # Signet, and seven Plains come down. The second: two Plains, and nothing but
    # Cavalries is drawn. The Swords, castable all the first game, is in no hand
    # of the second.
    rich = library([PLAINS] * 3 + [SOL_RING, SIGNET, SWORDS, CAVALRY], [PLAINS] * 4 + [CAVALRY] * 6, [CAVALRY] * 8)
    bare = library([PLAINS] * 2 + [CAVALRY] * 5, [CAVALRY] * 10, [PLAINS] * 5 + [SOL_RING, SIGNET, SWORDS])
    record = in_turn(label, ANVIL, ANVIL_CARDS, rich, bare)
    assert by_turn(record, "mana_by_turn") == [2, 5, 6, 7, 8, 9, 10, 10, 10, 10]
    assert by_turn(record, "mana_by_turn", 1) == [1] + [2] * 9
    assert counted(record, "castable_spell_by_turn") == [1] * 10


def test_the_mana_creatures_of_a_game_do_not_stay(label):
    # {G} on turn 1 pays for the Birds, which pay for the Elves beside two
    # Forests; the second game draws neither.
    rich = library([FOREST] * 2 + [BIRDS, ELVES] + [WURM] * 3, [WURM] * 10, [WURM] * 2)
    bare = library([FOREST] * 2 + [WURM] * 5, [WURM] * 10, [BIRDS, ELVES])
    record = in_turn(label, BROODFIRE, BROODFIRE_CARDS, rich, bare)
    assert by_turn(record, "mana_by_turn") == [1, 3] + [4] * 8
    assert by_turn(record, "mana_by_turn", 1) == [1] + [2] * 9


def test_the_payoffs_and_the_commander_cast_in_a_game_do_not_stay(label):
    # Three payoffs of {R} are what the figure counts. The first game has cast
    # them by turn 2 and its commander, {3}{R}, on turn 4. The second draws its
    # third payoff on turn 4, when its four Mountains go to the commander, which
    # comes first, so it is cast on turn 5. Were the commander out from the game
    # before, turn 4 would cast it; were the payoffs, it would be ready at once.
    rich = library([MOUNTAIN] * 4 + [EXPEDITE, WISPS, ANGER], [KIKI] * 10, [KIKI])
    late = library([MOUNTAIN] * 4 + [EXPEDITE, WISPS, KIKI], [KIKI] * 3 + [ANGER] + [KIKI] * 6, [KIKI])
    record = in_turn(label, ZADA, ZADA_CARDS, rich, late)
    assert counted(record, "engine_ready_by_turn") == [0, 1, 1, 1] + [2] * 6


def test_a_search_finds_nothing_in_the_library_of_the_game_before(label):
    # The first game leaves a Forest at its library's bottom. The second holds all
    # four, so its Nature's Lore finds none on turn 2 and is not cast. With the
    # one left over it would make four mana on turn 3.
    finds = library([FOREST] * 2 + [LORE] + [WURM] * 4, [WURM] * 10, [FOREST] * 2 + [WURM])
    none_left = library([FOREST] * 4 + [LORE] + [WURM] * 2, [WURM] * 10, [WURM] * 3)
    record = in_turn(label, BROODFIRE, BROODFIRE_CARDS, finds, none_left)
    assert by_turn(record, "mana_by_turn") == [1, 2] + [3] * 8
    assert by_turn(record, "mana_by_turn", 1) == [1, 2, 3] + [4] * 7


# --- What a step gathers ---


def test_a_search_weighs_the_lands_out_in_its_own_game(label):
    # Of the two lands, as good on their own, a search prefers the one with a
    # colour not made yet, then the nearest to the bottom. The first game has a
    # Plains out, so the Stomping Ground is found for its {R}. The second has
    # Forests alone, so each brings one new colour and the Temple Garden, at the
    # bottom, is found; were {W} still counted as made, the Stomping Ground.
    with_white = library([PLAINS, FOREST, LORE] + [WURM] * 4, [WURM] * 10, [FOREST, STOMPING, TEMPLE])
    green_alone = library([FOREST] * 2 + [LORE] + [WURM] * 4, [WURM] * 10, [PLAINS, STOMPING, TEMPLE])
    record = in_turn(label, BROODFIRE, BROODFIRE_CARDS, with_white, green_alone)
    assert by_turn(record, "r_by_turn") == [0] + [1] * 9
    assert (by_turn(record, "w_by_turn", 1), by_turn(record, "r_by_turn", 1)) == ([0] + [1] * 9, [0] * 10)


def test_a_search_finds_a_land_of_its_own_library(label):
    # The first game's Lore finds the Stomping Ground, better than the Forest
    # beside it. In the second the Stomping Ground is in the hand, turn 1's land
    # drop, and the library holds the Forest alone.
    first = library([FOREST] * 2 + [LORE] + [WURM] * 4, [WURM] * 10, [FOREST, STOMPING])
    second = library([STOMPING, FOREST, LORE] + [WURM] * 4, [WURM] * 10, [FOREST] * 2)
    record = in_turn(label, BROODFIRE, BROODFIRE_CARDS, first, second)
    assert (by_turn(record, "g_by_turn"), by_turn(record, "r_by_turn")) == ([1, 2] + [3] * 8, [0] + [1] * 9)
    assert (by_turn(record, "g_by_turn", 1), by_turn(record, "r_by_turn", 1)) == ([1, 2] + [3] * 8, [1] * 10)


def test_a_search_adds_its_own_lands_mana_alone(label):
    # Turn 2's two Plains and the Sol Ring pay for Archaeomancer's Map, {2}{W}. A
    # Plains was the land drop, so its two Plains go to the hand and make nothing
    # that turn: 4, then 5 and 6 as the two come down.
    dealt = library([PLAINS] * 2 + [SOL_RING, MAP] + [CAVALRY] * 3, [CAVALRY] * 10, [PLAINS] * 2)
    [record] = play(label, ANVIL, ANVIL_CARDS, [dealt])
    assert by_turn(record, "mana_by_turn") == [2, 4, 5] + [6] * 7


def test_a_search_adds_the_mana_of_each_land_it_puts_out(label):
    # Made up: a search at {G} for two Forest cards, both onto the battlefield
    # untapped. Turn 1's Forest pays for it, and the Stomping Ground, {R/G}, and
    # the Temple Garden, {G/W}, make two mana at once; four lands from turn 2.
    engine = ManaEngine(replace(BROODFIRE.deck, searches={
        LORE: LandSearch("Forest", (Goes.BATTLEFIELD, Goes.BATTLEFIELD))}))
    cards = with_costs(BROODFIRE_CARDS, {LORE: "{G}"})
    dealt = library([FOREST] * 2 + [LORE] + [WURM] * 4, [WURM] * 10, [STOMPING, TEMPLE])
    [record] = play(label, engine, cards, [dealt])
    assert by_turn(record, "mana_by_turn") == [2] + [4] * 9
    assert (by_turn(record, "r_by_turn"), by_turn(record, "w_by_turn")) == ([1] * 10, [1] * 10)


def test_the_land_drop_is_a_land_still_in_the_hand(label):
    # Turn 1's Plains ranks above the War Room and is gone on turn 2.
    dealt = library([PLAINS, WAR_ROOM] + [CAVALRY] * 5, [CAVALRY] * 10, [])
    [record] = play(label, ANVIL, ANVIL_CARDS, [dealt])
    assert by_turn(record, "mana_by_turn") == [1] + [2] * 9
    assert by_turn(record, "w_by_turn") == [1] * 10


def test_a_payoff_is_cast_from_the_hand_of_its_own_game(label):
    # The first game ends with three payoffs that its Buried Ruins, {C}, never paid
    # for. The second has the Mountains for them and holds none: nothing is cast,
    # and the figure that counts three payoffs cast stays at none.
    payoffs = [EXPEDITE, WISPS, ANGER]
    unpaid = library([BURIED_RUIN] * 2 + payoffs + [KIKI] * 2, [KIKI] * 10, [MOUNTAIN] * 2 + [KIKI] * 3)
    unheld = library([MOUNTAIN] * 2 + [KIKI] * 5, [KIKI] * 10, [BURIED_RUIN] * 2 + payoffs)
    record = in_turn(label, ZADA, ZADA_CARDS, unpaid, unheld)
    assert by_turn(record, "r_by_turn", 1) == [1] + [2] * 9
    assert counted(record, "castable_spell_by_turn") == [0] * 10
    assert counted(record, "engine_ready_by_turn") == [0] * 10


# --- A turn's points ---


def test_a_turn_is_read_at_its_own_points(label):
    # Turn 1 has two points: the Mountain's mana, with the Expedite in the hand,
    # and none once it is cast. From turn 2 no hand holds a card that three
    # Mountains pay for. A point of turn 1 read again, or its hand left in the
    # point of a later turn, would pay for the Expedite once more.
    dealt = library([MOUNTAIN] * 3 + [EXPEDITE] + [KIKI] * 3, [KIKI] * 10, [])
    [record] = play(label, ZADA, ZADA_CARDS, [dealt])
    assert counted(record, "castable_spell_by_turn") == [1] + [0] * 9
    assert by_turn(record, "mana_by_turn") == [1, 2] + [3] * 8


def test_a_turn_pays_from_its_own_last_point(label):
    # Turn 1 has three points, of one, two and one mana: a Plains, the Sol Ring's
    # {C}{C} and, for those two, the Signet's {W}. Turn 2's one point has five and
    # pays for Archaeomancer's Map, {2}{W}, whose two Plains are turn 3's and
    # turn 4's land drops. Turn 1's last would not pay for it, and no land follow.
    dealt = library([PLAINS] * 2 + [SOL_RING, SIGNET, MAP] + [CAVALRY] * 2, [CAVALRY] * 10, [PLAINS] * 2)
    [record] = play(label, ANVIL, ANVIL_CARDS, [dealt])
    assert by_turn(record, "mana_by_turn") == [2, 5, 6] + [7] * 7


def test_a_point_holds_what_is_left_and_then_what_was_made(label):
    # Of two manas as good for a cost the first in the pool pays, so the order
    # counts. Made-up here: two searches a turn at {1} each, the first for a
    # Forest card, the second for a Plains card, and a Karplusan Forest, {R/G},
    # that enters tapped, so that nothing is paid for on turn 1. Turn 2:
    #   {R/G} from turn 1's land, {W} from a Plains just drawn: the Plains pays
    #   for the first search, whose Temple Garden comes after what is left:
    #   {R/G}, {G/W}: the first of the two pays for the second search, a Plains:
    #   {G/W}, {W}: that pays for a spell of {W}{W}, as neither point before does.
    # With the Temple Garden's mana put first it would have paid, and {R/G}, {W}
    # not have been enough.
    lands = {**BROODFIRE.deck.lands, KARPLUSAN: replace(BROODFIRE.deck.lands[KARPLUSAN], entry=Tapped())}
    engine = ManaEngine(replace(BROODFIRE.deck, lands=lands, searches={
        LORE: LandSearch("Forest", (Goes.BATTLEFIELD,)), VISITS: LandSearch("Plains", (Goes.BATTLEFIELD,))},
        rules=replace(BROODFIRE.deck.rules, searches_a_turn=2, searches_are_spells=False)))
    cards = with_costs(BROODFIRE_CARDS, {LORE: "{1}", VISITS: "{1}", SWORDS: "{W}{W}"})
    dealt = library([KARPLUSAN] * 2 + [LORE, VISITS, SWORDS] + [WURM] * 2, [WURM, PLAINS] + [WURM] * 8, [TEMPLE, PLAINS])
    [record] = play(label, engine, cards, [dealt])
    assert by_turn(record, "mana_by_turn") == [0, 2, 4] + [5] * 7
    assert counted(record, "castable_spell_by_turn") == [0] + [1] * 9


def test_a_land_found_tapped_adds_no_mana_that_turn(label):
    # Solemn Simulacrum's Plains enters tapped. Free here, so that turn 1 casts it
    # with a Plains' mana left: one mana still, and three from turn 2.
    cards = with_costs(ANVIL_CARDS, {SOLEMN: "{0}"})
    dealt = library([PLAINS] * 2 + [SOLEMN] + [CAVALRY] * 4, [CAVALRY] * 10, [PLAINS])
    [record] = play(label, ANVIL, cards, [dealt])
    assert by_turn(record, "mana_by_turn") == [1] + [3] * 9


# --- Mulligans ---


def paid(kept: list[str], rest: list[str]) -> list[list[str]]:
    """The three libraries of a game that takes a paid mulligan: two sevens of
    Cavalries, then the seven ``kept``, of which one goes to the bottom. ``rest``
    is never drawn."""
    bad = library([CAVALRY] * 7, [CAVALRY] * 10, kept + rest)
    return [bad, bad, library(kept, [CAVALRY] * 10, rest + [CAVALRY] * 7)]


@pytest.mark.parametrize("first, then, mana", [
    # The highest mana value goes: the first game's Cavalry, 8, the second's
    # Swords. Either way six Plains stay.
    pytest.param([CAVALRY] + [PLAINS] * 6, [SWORDS] + [PLAINS] * 6, [1, 2, 3, 4, 5] + [6] * 5, id="spells"),
    # Five lands or more and no spell: the lowest land goes, the first game's
    # Heights, the second's War Room.
    pytest.param([HEIGHTS] + [PLAINS] * 6, [WAR_ROOM] + [PLAINS] * 6, [1, 2, 3, 4, 5] + [6] * 5, id="lands"),
    # Six lands and a rock: a land goes all the same, the Heights, then the War Room.
    # {W} pays for the Sol Ring on turn 1; then a Plains a turn, up to five.
    pytest.param([HEIGHTS, SOL_RING] + [PLAINS] * 5, [WAR_ROOM, SOL_RING] + [PLAINS] * 5, [2, 4, 5, 6] + [7] * 6,
                 id="lands-before-a-rock"),
    # Four lands and three rocks: the highest rock goes, the first game's Signet,
    # one of the second's Sol Rings. A rock is cast once a turn, copies or not: a
    # Ring on turn 1 leaves {C}{C}; one on turn 2, for one of four mana, leaves
    # three and adds two; then four {C} and a Plains a turn, up to four Plains.
    pytest.param([SIGNET] + [SOL_RING] * 2 + [PLAINS] * 4, [SOL_RING] * 3 + [PLAINS] * 4, [2, 5, 7] + [8] * 7,
                 id="other-sources"),
])
def test_a_mulligan_bottoms_a_card_of_its_own_seven(first, then, mana, label):
    # Each game's ``rest`` is what the other's seven holds and its own does not.
    first_alone, then_alone = (Counter(first) - Counter(then)).elements(), (Counter(then) - Counter(first)).elements()
    deals = [*paid(first, [*then_alone]), *paid(then, [*first_alone])]
    [record] = play(label, ANVIL, ANVIL_CARDS, deals, games=2)
    assert record["mulligan_attempts"] == {2: 2}
    assert by_turn(record, "mana_by_turn", 1) == mana


def test_a_mulliganed_seven_does_not_stay_in_the_hand(label):
    # broodfire-hatchery keeps five lands or fewer, so a seven of six Forests is
    # mulliganed, for free, to one of two. Were the six still in the hand, a land
    # would come down each turn.
    assert BROODFIRE.deck.rules.most_lands == 5
    lands = library([FOREST] * 6 + [WURM], [WURM] * 10, [WURM] * 4)
    kept = library([FOREST] * 2 + [WURM] * 5, [WURM] * 10, [FOREST] * 4)
    [record] = play(label, BROODFIRE, BROODFIRE_CARDS, [lands, kept], games=1)
    assert (record["mulligan_attempts"], record["hand_land_counts"]) == ({1: 1}, {2: 1})
    assert by_turn(record, "mana_by_turn") == [1] + [2] * 9


# --- The decks' own games ---

GAMES = 400


@pytest.mark.parametrize("deck_id", wire.DECK_IDS)
def test_long_games_and_short_ones_in_turn(deck_id, label):
    # Games of the deck as Python shuffles them, by the mana they come to, the
    # richest, the poorest, the second richest and so on: each lean game follows
    # one that put much more out. One chunk of them all, so in one storage. The
    # lists hold a figure a game, in order, so a difference shows its game.
    engine, decklist, metadata = run.load(deck_id)
    records, libraries = run.play_one_at_a_time(engine, 7, decklist, metadata, GAMES)
    dealt = iter(libraries)
    games = [(record, [next(dealt) for _ in range(1 + max(record["mulligan_attempts"]))]) for record in records]
    assert next(dealt, None) is None
    games.sort(key=lambda game: sum(by_turn(game[0], "mana_by_turn")))
    ordered = [games[place // 2 if place % 2 else -1 - place // 2] for place in range(GAMES)]
    totals = [sum(by_turn(record, "mana_by_turn")) for record, _ in ordered]
    assert all(rich >= poor for rich, poor in zip(totals[::2], totals[1::2]))
    assert totals[0] > 3 * totals[1]

    chunk = wire.Chunk(games=GAMES, deals=wire.given(decklist, [each for _, deals in ordered for each in deals]))
    [[whole]] = run.run_blood(wire.build_request(engine, decklist, metadata, [chunk], "chunk"), label).chunks
    assert not differences(engine.merge_stats([record for record, _ in ordered]), whole)
