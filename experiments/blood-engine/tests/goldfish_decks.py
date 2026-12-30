"""Decks for a goldfish game that no list of cards gives: anvil-chorus's tables
with their values drawn at random, within what goldfish_tables.py declares. What
such a game is worth is that Python plays it too, and that it decides by what no
game of the deck itself shows (bench/goldfish_fields.py)."""

import random
from dataclasses import replace

from goldfish_tables import (COLOURS, LAND_TYPES, AssemblyLine, Card, Cost, LandSearch, NeedsLandType,
                             NeedsLegendaryCreature, Reducer, Tables, Tapped, Untapped)

FLAGS = ("is_creature", "is_legendary", "is_interaction", "is_threat", "is_draw", "taps_for_mana", "vigilance",
         "enters_tapped", "library_land", "library_basic", "tap_used", "reserved", "mulligan_keep", "line_member",
         "early")


def some(rng: random.Random, of, share: float) -> list:
    return [each for each in of if rng.random() < share]


def entry(rng: random.Random):
    return rng.choice([Untapped(), Tapped(), NeedsLegendaryCreature(),
                       NeedsLandType(types=some(rng, LAND_TYPES, 0.4) or ["Forest"])])


def another(rng: random.Random, card: Card) -> Card:
    """The card with about a third of its values drawn anew. It stays a land or none, and a permanent or none."""
    drawn = {
        "cost": Cost(generic=rng.randrange(4), **{colour: rng.choice([0] * 6 + [1, 1, 2]) for colour in COLOURS}),
        "colours": "".join(some(rng, "WUBRG", 0.4)),
        "makes": ["".join(some(rng, COLOURS, 0.35)) or "W" for _ in range(rng.choice([0, 1, 1, 2, 3]))],
        "mana_value": rng.randrange(8), "mana_delay": rng.randrange(3), "draws": rng.choice([0, 1, 2, 5]),
        "combat": rng.choice([0, 1, 2, 3, 3, 5]), "impact": rng.randrange(4),
        "entry": entry(rng), "land_types": some(rng, LAND_TYPES, 0.3), "library_types": some(rng, LAND_TYPES, 0.3),
        "search": LandSearch(to_battlefield=rng.choice([0, 1, 2, 40]), to_hand=rng.randrange(3),
                             basic_only=rng.random() < 0.3, types=some(rng, LAND_TYPES, 0.3),
                             enters_tapped=rng.random() < 0.5)}
    kept = {field: value for field, value in drawn.items() if rng.random() < 0.4}
    turned = {flag: not getattr(card, flag) for flag in some(rng, FLAGS, 0.15)}
    made = replace(card, **kept, **turned)
    return replace(made, entry=made.entry or drawn["entry"])


def mana_creature(rng: random.Random, card: Card) -> Card:
    """The card as a cheap creature that attacks and taps for mana, so that payments choose among several."""
    return replace(
        card, is_land=False, is_permanent=True, is_creature=True, is_interaction=False, reserved=False,
        cost=Cost(generic=rng.randrange(2), **dict.fromkeys(COLOURS, 0)), taps_for_mana=True, enters_tapped=False,
        mana_delay=1, makes=["".join(some(rng, COLOURS, 0.4)) or "G" for _ in range(rng.choice([1, 1, 2]))],
        combat=rng.randrange(1, 4), vigilance=rng.random() < 0.2)


def at_random(seed: int, tables: Tables) -> Tables:
    rng = random.Random(seed)
    numbers = range(len(tables.cards))

    def cards(most: int) -> list[int]:
        return sorted(rng.sample(numbers, rng.randrange(most)))
    changed = [another(rng, card) for card in tables.cards]
    if creatures := rng.choice([0, 0.4]):
        changed = [mana_creature(rng, card) if rng.random() < creatures else card for card in changed]
    reducers = []
    for card in cards(6):
        matched = cards(len(numbers))
        reducers.append(Reducer(card=card, generic=rng.randrange(3), matches=some(rng, matched, 0.6),
                                matches_every_type=matched))
    reducing = {reducer.card for reducer in reducers}
    return replace(
        tables, cards=changed, commander=rng.choice(numbers),
        commander_colours="".join(some(rng, "WUBRG", 0.4)), meaningful_pressure=rng.randrange(8), reducers=reducers,
        # Of a small deck a game draws every card.
        decklist=rng.choice([tables.decklist, rng.choices(numbers, k=rng.randrange(7, 40))]),
        convoke=[card for card in cards(25) if card not in reducing], every_type_cards=cards(3),
        assembly_lines=[AssemblyLine(slots=[cards(12) for _ in range(rng.randrange(1, 4))])
                        for _ in range(rng.randrange(4))])
