"""Decks for a goldfish game that no list of cards gives: a deck's tables with
their values drawn at random, within what goldfish_tables.py declares. What such a
game is worth is that Python plays it too, and that it decides by what no game of
the deck itself shows (bench/goldfish_fields.py)."""

import random
from dataclasses import replace
from functools import cache

import goldfish_fields
import goldfish_reference
from goldfish_tables import (COLOURS, COMBAT_CARD, COMBAT_CARDS, HATCH_CARD, HATCH_CARDS, LAND_TYPES, AssemblyLine,
                             Card, CombatModifiers, ComboLine, CopyEngine, Cost, Crack, EggMaker, EntryTrigger,
                             EntryTriggers, Fetch, God, Haste, HasteSources, HatchEngine, LandSearch, ManaOnCast,
                             NeedsLandType, NeedsLegendaryCreature, OtherLandsAtMost, Piece, Reducer, Supply, Symbols,
                             Tables, Tapped, TokenMaker, Untapped, tables_of)
from goldfish_wire import Game, Orders, Seeded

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
    for card in (card for card in cards(6) if card not in tables.greatest_power):
        matched = cards(len(numbers))
        reducers.append(Reducer(card=card, generic=rng.randrange(3), matches=some(rng, matched, 0.6),
                                matches_every_type=matched))
    reducing = {reducer.card for reducer in reducers}
    return replace(
        tables, cards=changed, commander=rng.choice(numbers),
        commander_colours="".join(some(rng, "WUBRG", 0.4)), meaningful_pressure=rng.randrange(8), reducers=reducers,
        # Of a small deck a game draws every card.
        decklist=rng.choice([tables.decklist, rng.choices(numbers, k=rng.randrange(7, 40))]),
        convoke=[card for card in cards(25) if card not in {*reducing, *tables.greatest_power}],
        every_type_cards=cards(3),
        # She copies no permanent.
        copy_engine=tables.copy_engine and of_spells(tables.copy_engine, changed),
        assembly_lines=[AssemblyLine(slots=[cards(12) for _ in range(rng.randrange(1, 4))], fetches=[])
                        for _ in range(rng.randrange(4))])


# --- What zada-hedron-grinder's tables have beside ---


def of_spells(engine: CopyEngine, cards: list[Card]) -> CopyEngine:
    """The engine without the spells that are permanents now."""
    return replace(engine, **{field: [card for card in getattr(engine, field) if not cards[card].is_permanent]
                              for field in ("spells", "copied")})


def cheap(rng: random.Random) -> Cost:
    """What a turn's mana may or may not pay."""
    return Cost(**dict.fromkeys(COLOURS, 0) | {"generic": rng.randrange(4), rng.choice(COLOURS): rng.randrange(2)})


def combo_line(rng: random.Random, cards: list[int]) -> ComboLine:
    pieces = rng.sample(cards, rng.randrange(1, 4))
    others = [card for card in cards if card not in pieces]
    return ComboLine(
        pieces=[Piece(card=piece, cost=cheap(rng), cast_from_hand=rng.random() < 0.2, supplies=[
            Supply(card=card, role=rng.choice(["tutor", "tutor", "recursion"]), cost=cheap(rng))
            for card in rng.choices(others, k=rng.randrange(6))]) for piece in pieces],
        ready=rng.sample(pieces, rng.randrange(len(pieces) + 1)) if rng.random() < 0.6 else [],
        haste_static=rng.sample(cards, rng.randrange(4)), haste_equip=[],
        haste_instants=[Haste(card=card, cost=cheap(rng)) for card in rng.sample(cards, rng.randrange(5))])


def with_lines(seed: int, tables: Tables) -> Tables:
    """``at_random``'s, with lines that cost mana, their tutors and a commander who copies
    spells. What the lines name is a third of the cards, so that games have it."""
    made, rng = at_random(seed, tables), random.Random(-1 - seed)
    numbers = range(len(made.cards))
    held = rng.sample(numbers, len(numbers) // 3)
    copied = [number for number, card in enumerate(made.cards) if not card.is_permanent and rng.random() < 0.4]
    # Those that she copies, and more that she does not.
    spells = sorted({*copied, *some(random.Random(-20_000 - seed), [
        number for number, card in enumerate(made.cards) if not card.is_permanent], 0.4)})
    # A copied spell that makes creatures is copied for each of them the next time: one copy of one of them at most.
    makers = {card for card in rng.sample(numbers, rng.randrange(20)) if card not in copied}
    makers |= {card for card in copied[:1] if made.decklist.count(card) < 2}

    def cards(most: int) -> list[int]:
        return rng.sample(held, rng.randrange(1, most))

    def assembly_line() -> AssemblyLine:
        slots = [sorted(cards(5)) for _ in range(rng.randrange(1, 5))]
        fetches = [[Fetch(tutor=rng.choice(held), member=member, cost=cheap(rng))
                    for member in rng.choices(slot, k=rng.randrange(4))] for slot in slots]
        return AssemblyLine(slots=slots, fetches=fetches if any(fetches) else [])
    return replace(
        made,
        cards=[replace(card, entry=OtherLandsAtMost(lands=rng.randrange(4))) if card.entry and rng.random() < 0.2
               else card for card in made.cards],
        assembly_lines=[assembly_line() for _ in range(rng.randrange(4))],
        combo_lines=[combo_line(rng, held) for _ in range(rng.randrange(5))],
        mana_on_cast=[ManaOnCast(card=card, makes=["".join(some(rng, COLOURS, 0.4)) or "R"
                                                   for _ in range(rng.randrange(1, 3))])
                      for card in sorted(rng.sample(numbers, rng.randrange(6)))],
        copy_engine=CopyEngine(spells=spells, copied=copied, creatures=(
            made.hatch_engine.creatures if made.hatch_engine else some(rng, numbers, 0.5)), makers=[
            TokenMaker(card=card, tokens=rng.randrange(1, 3)) for card in sorted(makers)])
        if rng.random() < 0.7 else None)


def short_of_a_colour(seed: int, tables: Tables) -> Tables:
    """``with_lines``'s, where one colour is scarce, the lines want it and the spells are cheap: the payment that a
    game prefers often takes what a line needs, and another keeps it."""
    made, rng = with_lines(seed, tables), random.Random(-10_000 - seed)
    scarce, *others = rng.sample(COLOURS, 4)
    two = "".join(colour for colour in COLOURS if colour in others[:2])
    three = "".join(colour for colour in COLOURS if colour in others)

    def cost(most: int, pips: int = 0) -> Cost:
        return Cost(**dict.fromkeys(COLOURS, 0) | {"generic": rng.randrange(most), scarce: pips})

    def makes() -> list[str]:
        return [rng.choice([scarce, scarce, two, three]) for _ in range(rng.choice([1, 1, 2, 3]))]

    def card(each: Card) -> Card:
        if each.is_land:
            return replace(each, makes=makes(), mana_delay=0, entry=Untapped(), taps_for_mana=rng.random() < 0.9)
        spell = replace(each, cost=cost(4), reserved=False, is_interaction=False)
        if rng.random() < 0.3:
            return replace(spell, is_creature=True, is_permanent=True, makes=makes(), taps_for_mana=True,
                           mana_delay=1, combat=rng.randrange(1, 4), vigilance=rng.random() < 0.2)
        return replace(spell, makes=[])
    cards = [card(each) for each in made.cards]
    engine = made.copy_engine and of_spells(made.copy_engine, cards)
    held = rng.sample(range(len(cards)), len(cards) // 2)

    def line() -> AssemblyLine:
        slot = sorted(rng.sample(held, 3))
        return AssemblyLine(slots=[slot], fetches=[[
            Fetch(tutor=rng.choice(held), member=rng.choice(slot), cost=cost(3, rng.randrange(1, 3)))
            for _ in range(4)]])
    return replace(made, cards=cards, copy_engine=engine, assembly_lines=[line() for _ in range(3)], combo_lines=[
        ComboLine(pieces=[Piece(card=piece, cost=cost(2, rng.randrange(3)), cast_from_hand=False, supplies=[])
                          for piece in rng.sample(held, 2)], ready=[], haste_static=[],
                  haste_equip=[], haste_instants=[])
        for _ in range(4)])


# --- What broodfire-hatchery's tables have beside ---


def with_engines(seed: int, tables: Tables) -> Tables:
    """``with_lines``'s, with everything of a hatch engine's deck drawn: the commander who makes Eggs, what kills them,
    what each death brings; what gives haste, sees a creature enter, doubles damage and adds combats; fetch lands, gods,
    a reduction by our greatest power, mana that is kept back and {R/G}. Each names cards of a third of the deck."""
    made, rng = with_lines(seed, tables), random.Random(-30_000 - seed)
    numbers = range(len(made.cards))
    held = rng.sample(numbers, len(numbers) // 3)
    cards = [replace(card, cost=replace(card.cost, RG=rng.choice([0, 0, 0, 1, 2]))) for card in made.cards]
    # Cheap enough to be cast, and with something to do as she is.
    cards[made.commander] = replace(cards[made.commander], cost=cheap(rng), is_permanent=True, is_land=False,
                                    is_creature=rng.random() < 0.9)

    def of(most: int, among=None) -> list[int]:
        """So many of these cards or fewer, by number."""
        among = held if among is None else among
        return sorted(rng.sample(among, min(len(among), rng.randrange(most + 1))))

    def one() -> int | None:
        return rng.choice([None, *held, *held])

    def cost() -> Cost:
        """An ability's: seldom for nothing, and with no {R/G}, which is refused there."""
        return rng.choice([cheap(rng), cheap(rng), Cost(**dict.fromkeys(COLOURS, 0) | {"generic": 1})])
    creatures = of(len(numbers), numbers)
    reducing = {*(reducer.card for reducer in made.reducers), *made.convoke}
    greatest = [card for card in of(5, numbers) if card not in reducing]
    gods = [God(card=card, colours="".join(some(rng, COLOURS, 0.4)) or "R", least=rng.randrange(6)) for card in of(12)]
    combats = rng.random() < 0.8 and CombatModifiers(
        most_phases=rng.randrange(5), gate_power=rng.randrange(6), paid_combat_cost=cost(),
        **{field: of(3) for field in COMBAT_CARDS}, **{field: one() for field in COMBAT_CARD})
    return replace(
        made, cards=cards,
        copy_engine=made.copy_engine and replace(of_spells(made.copy_engine, cards), creatures=creatures),
        combo_lines=[replace(line, haste_equip=[Haste(card=card, cost=cheap(rng)) for card in of(4)])
                     for line in made.combo_lines],
        cracks=[Crack(card=card, basic_only=rng.random() < 0.3, types=some(rng, LAND_TYPES, 0.4))
                for card, each in enumerate(cards) if each.is_land and rng.random() < 0.4],
        reserves=of(12, numbers), gods=gods,
        symbols=[Symbols(card=card, symbols=[
            "".join(some(rng, COLOURS, 0.3)) or "G" for _ in range(rng.randrange(1, 4))])
            for card in of(len(numbers), numbers)] if gods else [],
        greatest_power=greatest, powers=[rng.randrange(6) for _ in numbers] if greatest or combats else [],
        entry_triggers=EntryTriggers(cards=[
            EntryTrigger(card=card, counters=rng.randrange(3), draws=rng.randrange(3))
            for card in sorted(rng.sample(held, rng.randrange(1, 4)))], doubler=one()) if rng.random() < 0.7 else None,
        haste_sources=HasteSources(printed=of(8), entering=of(3), pairs=[
            sorted(rng.sample(held, 2)) for _ in range(rng.randrange(3))]) if rng.random() < 0.7 else None,
        hatch_engine=HatchEngine(
            creatures=creatures, activation_cost=cost(), most_activations=rng.randrange(6),
            most_hatches=rng.choice([0, 1, 2, 5, 30]), sorcery_outlet_cost=cost(),
            sorcery_outlet_draws=rng.randrange(3), untap_step_activations=rng.randrange(4),
            entry_eggs=[EggMaker(card=card, eggs=rng.randrange(1, 4)) for card in of(6)],
            **{field: of(3) for field in HATCH_CARDS}, **{field: one() for field in HATCH_CARD}),
        combat_modifiers=combats or None)


# --- Their games ---


@cache
def tables_of_deck(deck_id: str) -> Tables:
    deck = goldfish_reference.load(deck_id)
    return tables_of(deck.decklist, deck.context, deck.threshold)


@cache
def games_of(deck_id: str, draw: str, seed: int) -> tuple[Tables, list[Game], Orders]:
    """A deck's tables drawn by ``draw``, a function of this file, off ``seed``, and Python's ten games of them."""
    made = globals()[draw](seed, tables_of_deck(deck_id))
    with goldfish_fields.playing_from(made) as deck:
        games, orders = goldfish_reference.play(deck, Seeded(seed=seed, games=10), "full")
    return made, games, orders
