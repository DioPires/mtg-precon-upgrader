"""Which mana pays a cost and what is left of the pool (engine-1b/pay.blood):
what a payment that works in a kept list could do otherwise than Python, which
makes a new one at each step. Played through the Python engine, the reference,
and through every listed binary (``STAGES`` in adapter/run.py).

    uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_paying.py

A pool is written out as the mana of a rock at {0}, cast on turn 1 with no land
out. What pays for it, or does not, shows in two ways:

- a spell in the hand: whether a point of the turn pays for it, turn by turn;
- a second rock at the cost under test, then a mana creature at a cost that only
  the right rest of the pool pays: cast on turn 1 or not, by turn 2's mana.

(The file's name holds no binary's label, since ``-k LABEL`` would then pick all of it.)
"""

from dataclasses import replace

import pytest

from mana_engine_lib import ManaEngine, Rock
from test_numbered_cards import ELVES, SIGNET, by_turn
from test_refusals import (
    BIRDS, BROODFIRE, BROODFIRE_CARDS, FOREST, ODD, PATH, SOL_RING, SWORDS, WURM, castable_turns, library, play,
    with_costs)

NEVER = "{30}"      # more than any pool here holds


def engine_of(pool: str, cost: str = NEVER, makes: str = "C", **changes) -> ManaEngine:
    """broodfire-hatchery with a rock at {0} that makes ``pool`` and one at
    ``cost`` that makes ``makes``, one mana."""
    return ManaEngine(replace(BROODFIRE.deck, **changes,
                              rocks={SOL_RING: Rock("{0}", pool), SIGNET: Rock(cost, makes)}))


def payable(label: str, pool: str, *costs: str) -> bool:
    """Whether ``pool`` pays for one of the spells of these costs, in the hand
    in this order: the same on each of the ten turns, whose pools are alike."""
    spells = [SWORDS, PATH][:len(costs)]
    cards = with_costs(BROODFIRE_CARDS, dict(zip(spells, costs, strict=True)))
    dealt = library([SOL_RING, SIGNET, *spells] + [WURM] * (5 - len(spells)), [WURM] * 10, [])
    [record] = play(label, engine_of(pool), cards, [dealt])
    assert by_turn(record, "mana_by_turn") == [len(pool.split())] * 10
    [turns] = {tuple(castable_turns(record))}
    assert turns in ((0,) * 10, (1,) * 10)
    return turns == (1,) * 10


def cast_from_the_rest(label: str, pool: str, cost: str, creatures: dict[str, str], makes: str = "C") -> int:
    """How many of the mana creatures, each at its cost, the cheapest first and
    of two as dear the first by name, turn 1 casts from what ``cost`` leaves of
    ``pool`` and, after it, the second rock's mana. Turn 2 has the pool, that
    mana and one for each creature (Birds of Paradise and Llanowar Elves)."""
    dealt = library([SOL_RING, SIGNET, *creatures] + [WURM] * (5 - len(creatures)), [WURM] * 10, [])
    [record] = play(label, engine_of(pool, cost, makes), with_costs(BROODFIRE_CARDS, creatures), [dealt])
    whole = len(pool.split()) + 1
    cast = by_turn(record, "mana_by_turn")[1] - whole
    assert 0 <= cast <= len(creatures)
    return cast


# --- The coloured symbols ---


@pytest.mark.parametrize("pool, cost, pays", [
    # Of {W}'s two sources the one of fewer colours, so {W/U} is left for {U/B}.
    pytest.param("WU W", "{W}{U/B}", True, id="from-the-source-of-the-fewest-colours"),
    # {U} has one source, {W} two: {U} first, or {W} would take that one.
    pytest.param("WU WB", "{W}{U}", True, id="the-scarcest-colour-first"),
    # {W} has 3 sources for 3, {U} 2 for 1: {W} first, though {U} has the fewer.
    # {U} first would take the {W/U}.
    pytest.param("WU WB W UB", "{W}{W}{W}{U}", True, id="scarce-for-what-it-needs"),
    # {W} 3 for 2, {U} 2 for 1: {W} takes the first. Then {W} has 2 for the one it
    # still needs, {U} 1 for 1: {U}. Set against the two it needed at first, {W}
    # would tie with {U} and take the {W/U} that is left.
    pytest.param("WU WU WB", "{W}{W}{U}", True, id="scarce-for-what-it-still-needs"),
    pytest.param("W WU", "{W}{U}{U}", False, id="too-few-mana"),
    pytest.param("W W U", "{W}{U}{U}", False, id="too-few-of-a-colour"),
])
def test_coloured_symbols_are_paid_scarcest_first(pool, cost, pays, label):
    assert payable(label, pool, cost) is pays


def test_of_two_colours_as_scarce_the_first_is_paid_first(label):
    # {W} and {U} have two sources each. {W} takes the {W/U}, {U} the {U/R}, and
    # {W/B} is left: that pays {B}. {U} first would leave the {U/R}.
    assert cast_from_the_rest(label, "WU WB UR", "{W}{U}", {ELVES: "{B}"}) == 1
    assert cast_from_the_rest(label, "WU WB UR", "{W}{U}", {ELVES: "{R}"}) == 0


def test_of_two_sources_as_good_the_first_pays(label):
    assert cast_from_the_rest(label, "WU WB", "{W}", {ELVES: "{B}"}) == 1
    assert cast_from_the_rest(label, "WU WB", "{W}", {ELVES: "{U}"}) == 0


def test_the_mana_that_pays_leaves_the_others_as_they_stood(label):
    # {W} takes the {W}. The {W/B} then stands before the {W/U}: it pays the
    # Birds' {W}, and the {W/U} the Elves' {U}.
    assert cast_from_the_rest(label, "W WB WU", "{W}", {BIRDS: "{W}", ELVES: "{U}"}) == 2
    assert cast_from_the_rest(label, "W WB WU", "{W}", {BIRDS: "{W}", ELVES: "{B}"}) == 1


# --- The hybrid symbols ---


@pytest.mark.parametrize("pool, cost, pays", [
    pytest.param("R", "{W/R}", True, id="its-second-colour"),
    pytest.param("G C", "{W/R}", False, id="neither-colour"),
    # In the order printed, each taking the first that fits: {U/B} takes the {U}
    # and {W/U} the {W}. The other way round {W/U} takes the {U}, and {U/B} is not
    # paid though the {W} was free: Python's known limit.
    pytest.param("U W", "{U/B}{W/U}", True, id="in-the-order-printed"),
    pytest.param("U W", "{W/U}{U/B}", False, id="in-the-order-printed-a-known-limit"),
    # {R/G} first in the pool, but the {W/B} takes the {W}, of one colour.
    pytest.param("WR W", "{W/B}{R/G}", True, id="from-the-source-of-the-fewest-colours"),
    # {R/W} first would take the {W} that {W} needs.
    pytest.param("W R", "{R/W}{W}", True, id="after-the-coloured-symbols"),
    pytest.param("W", "{1}{W/U}", False, id="counted-in-what-a-cost-takes"),
])
def test_hybrid_symbols_are_paid_after_the_coloured_ones(pool, cost, pays, label):
    assert payable(label, pool, cost) is pays


# --- Generic, and the order of what is left ---


@pytest.mark.parametrize("pool, cost, paid, unpaid", [
    pytest.param("W C", "{1}", "{W}", None, id="colourless-first"),
    pytest.param("WU U", "{1}", "{W}", "{U}{U}", id="one-colour-before-two"),
    pytest.param("WUB WU", "{1}", "{B}", None, id="two-colours-before-three"),
    pytest.param("G W", "{1}", "{G}", "{W}", id="of-one-colour-in-the-order-of-the-colours"),
    pytest.param("UB WU", "{1}", "{W}", "{B}", id="among-equals-as-they-stand"),
    # The same after fifteen {C}. A sort may keep equals in order in a short list
    # alone: Blood's unstable one does so up to sixteen.
    pytest.param("UB WU" + " C" * 15, "{16}", "{W}", "{B}", id="among-equals-in-a-long-pool"),
    # Taken: the {C}, then {W}, {U}; the {B} is left.
    pytest.param("B U W C", "{3}", "{B}", "{U}", id="as-many-as-the-cost-says"),
    # The {W/U} pays {W}, or nothing would, and generic takes the {R}.
    pytest.param("WU R G", "{1}{W}", "{G}", "{R}", id="after-the-symbols"),
    pytest.param("R W", "{R}", "{W}", "{R}", id="none"),
])
def test_generic_takes_the_mana_that_does_least(pool, cost, paid, unpaid, label):
    assert cast_from_the_rest(label, pool, cost, {ELVES: paid}) == 1
    if unpaid:
        assert cast_from_the_rest(label, pool, cost, {ELVES: unpaid}) == 0


def test_what_is_left_stands_in_the_order_generic_takes_it(label):
    # Python's example (``pay``): {G}{G}{B} less {G} leaves {B}{G}, though the cost
    # has no generic, and {B/G} then takes the {B}: the Birds. The Elves at {1}{B}
    # find none. As the pool stood, {B/G} would take the {G} and both be cast.
    assert cast_from_the_rest(label, "G G B", "{G}", {BIRDS: "{B/G}", ELVES: "{1}{B}"}) == 1
    assert cast_from_the_rest(label, "G G B", "{G}", {BIRDS: "{B/G}", ELVES: "{1}{G}"}) == 2


def test_a_rock_s_mana_stands_after_what_its_cost_leaves(label):
    # The {C} pays. The {W/B} left stands before the rock's {W/U}, so it pays the
    # Birds' {W}, and the {W/U} the Elves' {U}.
    assert cast_from_the_rest(label, "C WB", "{1}", {BIRDS: "{W}", ELVES: "{U}"}, makes="WU") == 2
    assert cast_from_the_rest(label, "C WB", "{1}", {BIRDS: "{W}", ELVES: "{B}"}, makes="WU") == 1


def test_what_a_search_leaves_is_kept_while_it_finds_its_land(label):
    # {R}{W} pays {R} for Nature's Lore; the {W} stays while the search weighs its
    # land against the mana out. {W}, and the Forest's {G}, pay for the Elves on
    # turn 1: the pool, the Forest and the Elves are four mana on turn 2.
    cards = with_costs(BROODFIRE_CARDS, {"Nature's Lore": "{R}", ELVES: "{W}{G}"})
    dealt = library([SOL_RING, SIGNET, "Nature's Lore", ELVES] + [WURM] * 3, [WURM] * 10, [FOREST])
    [record] = play(label, engine_of("R W"), cards, [dealt])
    assert by_turn(record, "mana_by_turn") == [2] + [4] * 9


# --- Costs that take no mana ---


def test_a_cost_of_no_mana_is_paid_from_an_empty_pool(label):
    # Two rocks that nothing pays for: no mana on any turn. {X} counts 0.
    dealt = library([SOL_RING, SIGNET, SWORDS] + [WURM] * 4, [WURM] * 10, [])
    engine = ManaEngine(replace(BROODFIRE.deck, rocks={SOL_RING: Rock(NEVER, "C"), SIGNET: Rock(NEVER, "C")}))
    for cost, pays in (("{X}", 1), ("{X}{1}", 0)):
        [record] = play(label, engine, with_costs(BROODFIRE_CARDS, {SWORDS: cost}), [dealt])
        assert by_turn(record, "mana_by_turn") == [0] * 10
        assert castable_turns(record) == [pays] * 10


def test_a_phyrexian_symbol_takes_no_mana(label):
    # The {R} and the {C} are both left for the Birds once the Elves are cast.
    assert cast_from_the_rest(label, "W R", "{W}", {ELVES: "{G/P}", BIRDS: "{1}{R}"}) == 2


# --- A payment that fails leaves the pool as it was ---

# {W} takes the {W} and nothing is left that {U/B} fits.
FAILS_PARTWAY = "{W}{U/B}"


@pytest.mark.parametrize("cost, pays", [
    pytest.param("{W}{R}", True, id="nothing-taken"),
    pytest.param("{R}{R}", False, id="nothing-left-over"),
])
def test_a_spell_that_cannot_be_paid_leaves_the_pool_to_the_next(cost, pays, label):
    assert payable(label, "W R", FAILS_PARTWAY, cost) is pays


@pytest.mark.parametrize("cost, cast", [("{W}{R}", 1), ("{R}{R}", 0)])
def test_a_card_that_cannot_be_paid_leaves_the_pool_to_the_next(cost, cast, label):
    # The Birds are tried first: as dear, and before the Elves by name.
    assert cast_from_the_rest(label, "B W R", "{B}", {BIRDS: FAILS_PARTWAY, ELVES: cost}) == cast


@pytest.mark.parametrize("cost, pays", [("{W}{R}", 1), ("{R}{R}", 0)])
def test_a_commander_that_cannot_be_paid_leaves_the_pool_to_the_spells(cost, pays, label):
    dealt = library([SOL_RING, SIGNET, SWORDS] + [WURM] * 4, [WURM] * 10, [])
    [record] = play(label, engine_of("W R", commander_cost=FAILS_PARTWAY, casts_commander=True),
                    with_costs(BROODFIRE_CARDS, {SWORDS: cost}), [dealt])
    assert record["commander_castable_turn"] == []
    assert castable_turns(record) == [pays] * 10


# --- When a cost is read ---


def test_a_hand_is_priced_whole_before_its_first_spell_is_paid(label):
    # At the turn's first point the Forest pays for the Swords, first in the hand:
    # the Path beside it is refused all the same. No earlier point has read it.
    dealt = library([FOREST] * 2 + [SWORDS, PATH] + [WURM] * 3, [WURM] * 10, [])
    play(label, BROODFIRE, with_costs(BROODFIRE_CARDS, {SWORDS: "{G}", PATH: ODD}), [dealt], refused={ODD})
