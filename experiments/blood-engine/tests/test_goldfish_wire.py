"""The wire of the goldfish: its deals, its encoding and the checks of an answer
(adapter/goldfish_wire.py, goldfish_run.py). A Python script stands in for the
binary, which answers what Python's own games give.

    uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_goldfish_wire.py
"""

import copy
import json
import re
import sys
from dataclasses import asdict, fields, replace

import pytest

import goldfish_fields
import goldfish_reference
import goldfish_run
import goldfish_tables
import run
from goldfish_schema import Only, Refused
from goldfish_tables import (PROFILE, AssemblyLine, ComboLine, CopyEngine, Crack, EggMaker, EntryTrigger, Fetch, God,
                             Haste, LandSearch, LimitedMana, ManaOnCast, NeedsLandType, OtherLandsAtMost, Piece, Supply,
                             Tapped, TokenMaker, canonical, tables_of)
from goldfish_wire import TURN_FIELDS, Answer, Dealt, Orders, Request, Seeded, Start, checked, encode, request_of

ANVIL = goldfish_reference.load("anvil-chorus")
TABLES = tables_of(ANVIL.decklist, ANVIL.context, ANVIL.threshold)
DECK = TABLES.decklist
ZADA = goldfish_reference.load("zada-hedron-grinder")
WITH_LINES = tables_of(ZADA.decklist, ZADA.context, ZADA.threshold)
BROOD = goldfish_reference.load("broodfire-hatchery")
HATCHING = tables_of(BROOD.decklist, BROOD.context, BROOD.threshold)
PLAINS = ANVIL.names.index("Plains")
SOL_RING = ANVIL.names.index("Sol Ring")


# --- The deals ---


def swapped(order: list[int]) -> list[int]:
    """One more Plains in the place of the Sol Ring: the same cards, but not the same copies."""
    return [PLAINS if card == SOL_RING else card for card in order]


@pytest.mark.parametrize("deals, message", [
    (Orders(games=[[DECK], [DECK, swapped(DECK)]]), "deal: game 1 is not a permutation of the decklist: too many of "
                                                    f"[{PLAINS}], too few of [{SOL_RING}]"),
    (Orders(games=[[DECK[1:]]]), "game 0 is not a permutation"),
    (Orders(games=[[DECK + [PLAINS]]]), "game 0 is not a permutation"),
    (Orders(games=[[DECK], []]), "games: 1=[] is not a list of 1 to 3"),
    (Orders(games=[[DECK] * 4]), " is not a list of 1 to 3"),
    (Orders(games=[]), "games=[] is not a list of 1 or more"),
    (Seeded(seed=1, games=0), "games=0 is not a whole number from 1 to"),
    (Dealt(games=[Start(hand=DECK[:7], library=swapped(DECK)[7:])]), "game 0 is not a permutation"),
    (Dealt(games=[Start(hand=DECK[:7], library=DECK[6:])]), "game 0 is not a permutation"),
    # What Python takes for a card's number, a kind or a count, and is none.
    (Orders(games=[[[True if card == 1 else card for card in DECK]]]), "games: 0: 0: 18=True is not a whole number"),
    (Dealt(games=[Start(hand=DECK[:7], library=[float(card) for card in DECK[7:]])]),
     f"games: 0: library: 0={float(DECK[7])!r} is not a whole number"),
    (Orders(kind="dealt", games=[[DECK]]), "kind='dealt' is not 'orders'"),
    (Seeded(kind="", seed=1, games=1), "kind='' is not 'seeded'"),
    ({"kind": "seeded", "seed": 1, "games": 1},
     "={'kind': 'seeded', 'seed': 1, 'games': 1} is not an instance of Seeded or an instance of Orders or an "
     "instance of Dealt"),
    (Seeded(seed=-1, games=1), "seed=-1 is not a whole number from 0 to 9223372036854775807"),
    (Seeded(seed=2**63, games=1), "seed=9223372036854775808 is not"),
    (Seeded(seed=True, games=1), "seed=True is not"),
    (Seeded(seed=1, games=1.0), "games=1.0 is not a whole number"),
    (Seeded(seed=1, games=-1), "games=-1 is not a whole number"),
])
def test_deals_that_the_decklist_cannot_give(deals, message):
    # Not reached end to end: recorded deals are the decklist's.
    with pytest.raises(ValueError, match=re.escape(message)):
        request_of(TABLES, [Seeded(seed=1, games=1), deals])
    # Python's side refuses the same.
    with pytest.raises(ValueError, match="deal.*" + re.escape(message.removeprefix("deal: "))):
        goldfish_reference.play(ANVIL, deals)


def test_a_deck_with_no_first_seven():
    # Not reached end to end: the decks have 99 cards.
    six = DECK[:6]
    for deals in (Seeded(seed=1, games=1), Orders(games=[[six]])):
        with pytest.raises(ValueError, match="deal: a decklist of 6 cards has no first 7"):
            checked(deals, six)
    whole = Dealt(games=[Start(hand=six, library=[])])      # dealt already
    assert checked(whole, six) is whole


def test_deals_that_it_can():
    # Not reached end to end: the control of the cases above.
    assert DECK[7] and 1 in DECK                    # so the cases above differ from it by type alone
    for deals in (Seeded(seed=0, games=3), Seeded(seed=2**63 - 1, games=1), Orders(games=[[DECK[::-1]], [DECK] * 3]),
                  Dealt(games=[Start(hand=DECK[90:], library=DECK[:90])])):
        assert checked(deals, DECK) is deals


# --- The request ---


def test_the_request_on_the_wire():
    # Not reached end to end: a binary says what it plays, not what it read.
    chunks = [Seeded(seed=5, games=2), Orders(games=[[DECK]]), Dealt(games=[Start(hand=DECK[:7], library=DECK[7:])])]
    request = json.loads(encode(request_of(TABLES, chunks, "full")))
    assert list(request) == ["version", "trace", "tables", "chunks"]
    assert (request["version"], request["trace"]) == (2, "full")
    assert request["chunks"] == [{"kind": "seeded", "seed": 5, "games": 2}, {"kind": "orders", "games": [[DECK]]},
                                 {"kind": "dealt", "games": [{"hand": DECK[:7], "library": DECK[7:]}]}]
    assert request["tables"]["decklist"] == DECK
    ardenvale = next(card for card in request["tables"]["cards"] if card["name"] == "Castle Ardenvale")
    assert ardenvale["entry"] == {"kind": "needs_land_type", "types": ["Plains"]}
    assert (ardenvale["makes"], ardenvale["search"]) == (["W"], None)


def test_what_says_nothing_is_not_sent():
    # Not reached end to end: a binary says what it plays, not what it read.
    def keys(value) -> set[str]:
        if isinstance(value, dict):
            return value.keys() | {key for part in value.values() for key in keys(part)}
        return {key for part in value for key in keys(part)} if isinstance(value, list) else set()
    later = {"combo_lines", "mana_on_cast", "copy_engine", "fetches"}
    sent, more = (json.loads(encode(request_of(tables, []))) for tables in (TABLES, WITH_LINES))
    assert later & keys(sent) == set()
    assert later <= keys(more)
    # What is a list in Python's tables too, or none, is there all the same.
    bare = replace(TABLES, reducers=[], convoke=[], **of_card("Stoic Farmer", search=None))
    bare = json.loads(encode(request_of(bare, [])))["tables"]
    assert (bare["reducers"], bare["convoke"], bare["cards"][STOIC]["search"]) == ([], [], None)
    half = replace(WITH_LINES, combo_lines=[], mana_on_cast=[], copy_engine=None, assembly_lines=[
        WITH_LINES.assembly_lines[0], AssemblyLine(slots=[[0]], fetches=[])])
    half = json.loads(encode(request_of(half, [])))["tables"]
    assert later & half.keys() == set()
    assert ["fetches" in line for line in half["assembly_lines"]] == [True, False]
    # Nor to the other two what broodfire-hatchery's alone has.
    latest = {"top_tutors", "cracks", "reserves", "gods", "symbols", "greatest_power", "powers",
              "entry_triggers", "haste_sources",
              "hatch_engine", "combat_modifiers", "haste_equip", "RG"}
    assert latest & (keys(sent) | keys(more)) == {"top_tutors"}         # which anvil-chorus has too
    assert latest <= keys(json.loads(encode(request_of(HATCHING, []))))
    # A mana for one kind of spell is zada-hedron-grinder's alone.
    assert ["limited_mana" in keys(json.loads(encode(request_of(tables, [])))) for tables in (
        TABLES, WITH_LINES, HATCHING)] == [False, True, False]


def number(name: str) -> int:
    return ANVIL.names.index(name)


def of_card(of: str, **changes) -> dict:
    return dict(cards=[replace(card, **changes) if card.name == of else card for card in TABLES.cards])


def of_reducer(**changes) -> dict:
    first, *others = TABLES.reducers
    return dict(reducers=[replace(first, **changes), *others])


def of_line(*slots: list[int]) -> dict:
    return dict(assembly_lines=[replace(TABLES.assembly_lines[0], slots=list(slots))])


FREE = replace(TABLES.cards[SOL_RING].cost, generic=0)


def combo(ready=(), static=(), haste=(), **piece) -> dict:
    """Anvil-chorus with a line of the Sol Ring alone."""
    held = dict(card=SOL_RING, cost=FREE, cast_from_hand=False, supplies=[]) | piece
    return dict(combo_lines=[ComboLine(pieces=[Piece(**held)], ready=[*ready], haste_static=[*static],
                                       haste_equip=[], haste_instants=[Haste(card=card, cost=FREE) for card in haste])])


def fetched(tutor: int, member: int) -> dict:
    return dict(assembly_lines=[AssemblyLine(slots=[[STOIC]], fetches=[
        [Fetch(tutor=tutor, member=member, cost=FREE)]])])


def copies(copied=(), creatures=(), makers=(), spells=(), **more) -> dict:
    return more | dict(copy_engine=CopyEngine(spells=[*(spells or copied)], copied=[*copied], creatures=[*creatures],
                                       makers=[*makers]))


def supply(card: int, mana: int = 0) -> Supply:
    return Supply(card=card, role="tutor", cost=replace(FREE, generic=mana))


def limited(**changes) -> dict:
    """Anvil-chorus with a Sol Ring whose two mana are for two of its cards, and colourless for anything else."""
    return dict(every_type_cards=[], limited_mana=[
        LimitedMana(**dict(card=SOL_RING, spells=[0, 1], others=["C", "C"]) | changes)])


def tutor(**changes) -> dict:
    return dict(top_tutors=[replace(TABLES.top_tutors[0], **changes)])


# Of a deck with a card more, whose numbers are others: nothing that names one, but the tutor and what it finds.
NUMBERS_OF_THEIR_OWN = dict(
    commander=0, decklist=[], reducers=[], convoke=[], every_type_cards=[], mulligan_lands=[], mulligan_source_lands=[],
    assembly_lines=[], top_tutors=TABLES.top_tutors)
MANY, HORN, STOIC, LAST = len(TABLES.cards), TABLES.reducers[0], number("Stoic Farmer"), len(TABLES.reducers) - 1
SPELL = next(index for index, card in enumerate(TABLES.cards) if not card.is_permanent)     # an instant or sorcery
SEARCH = TABLES.cards[STOIC].search
FEEBLE = dict(cards=[replace(card, combat=0) for card in TABLES.cards])
# What is changed of the tables, the path to the fault and the words for it.
APART = {
    # What a reader relies on.
    "a commander that is no card": (dict(commander=MANY), "commander", f"={MANY} is not a place in {MANY} cards"),
    "a card of the decklist": (dict(decklist=[*DECK[1:], MANY]), "decklist 98", "is not a place in"),
    "a card with convoke": (dict(convoke=[500]), "convoke 0", "=500 is not a place in"),
    "a card of every type": (dict(every_type_cards=[500]), "every_type_cards 0", "=500 is not a place in"),
    "a card of a slot": (of_line([0], [1, 500]), "assembly_lines 0 slots 1 1", "=500 is not a place in"),
    "a reducer's card": (of_reducer(card=500), "reducers 0 card", "=500 is not a place in"),
    "a card it matches": (of_reducer(matches=[500]), "reducers 0 matches 0", "=500 is not a place in"),
    "a card it matches then": (of_reducer(matches_every_type=[*HORN.matches, 500]),
                               f"reducers 0 matches_every_type {len(HORN.matches)}", "=500 is not a place in"),
    "cards in another order": (dict(cards=TABLES.cards[::-1]), "cards", "is not in name order, each once"),
    "a card twice": (dict(cards=[TABLES.cards[0], *TABLES.cards]), "cards", "is not in name order, each once"),
    "a card with no name": (of_card(ANVIL.names[0], name=""), "cards 0 name",
                            "='' is not a UTF-8 text of 1 or more letters"),
    "two reducers for a card": (dict(reducers=[*TABLES.reducers, TABLES.reducers[-1]]), f"reducers {LAST + 1} card",
                                "is not a card with one reducer"),
    "a reducer with convoke": (dict(convoke=[*TABLES.convoke, HORN.card]), f"convoke {len(TABLES.convoke)}",
                               f"={HORN.card} is not a card with no reducer"),
    "a match that is none beside a card of every type": (
        of_reducer(matches_every_type=HORN.matches_every_type[1:]), "reducers 0 matches_every_type",
        f"is not all that it matches anyway, [{HORN.matches[0]}] among them"),
    "a line with no slot": (of_line(), "assembly_lines 0 slots", "=[] is not a list of 1 or more"),
    "a mana of no colour": (of_card("Sol Ring", makes=["C", ""]), f"cards {SOL_RING} makes 1",
                            "='' is not a text of 1 or more letters of WUBRGC"),
    "a land that enters in no way": (of_card("Plains", entry=None), f"cards {PLAINS} entry",
                                     "=None is not how a land enters: Plains"),
    "a land of the library's alone": (of_card("Sol Ring", library_land=True), f"cards {SOL_RING} entry",
                                      "=None is not how a land enters: Sol Ring"),
    "a cost past 32 bits": (of_card("Sol Ring", cost=replace(FREE, generic=2**31 - 1, C=1)), f"cards {SOL_RING} cost",
                            "=2147483648 is not a cost of 2147483647 mana or less: Sol Ring"),
    "damage past 32 bits": (of_card("Sol Ring", combat=2**28), "cards", "is not 2147483647 or less: the deck's damage"),
    "the commander's damage past 32 bits": (of_card(ANVIL.names[TABLES.commander], combat=2**28), "cards",
                                            "is not 2147483647 or less: the deck's damage over 10 turns"),
    "pressure past 32 bits": (of_card("Sol Ring", impact=2**31 - 1), "cards",
                              "is not 2147483647 or less: its pressure"),
    "mana made at once past 32 bits": (
        dict(decklist=[SOL_RING] * 2**16) | of_card("Sol Ring", makes=["C"] * 2**15), "cards",
        "=2147483648 is not 2147483647 or less: the mana that the deck makes at once"),
    "a card's mana and lands past 32 bits": (
        of_card("Stoic Farmer", makes=["C"], search=replace(SEARCH, to_battlefield=2**31 - 1)), "cards",
        "=2147483648 is not 2147483647 or less: a card's mana with the lands that it finds"),
    "a reduction past 32 bits": (
        dict(reducers=[replace(each, generic=2**30) for each in TABLES.reducers[:2]]), "reducers",
        "=2147483648 is not 2147483647 or less: the mana that the deck's reducers take off a spell"),
    "a reduction by copies past 32 bits": (
        of_reducer(generic=2**30) | dict(decklist=[HORN.card, *DECK]), "reducers", "or less: the mana that the deck's"),
    "a turn past 32 bits": (dict(turns=2**31 - 99) | FEEBLE, "turns",
                            "=2147483648 is not 2147483647 or less: the last turn"),
    "a turn to make mana past 32 bits": (
        of_card("Sol Ring", mana_delay=2**31 - 10), "turns", "=2147483648 is not 2147483647 or less: the last turn"),
    # The same of what completes a combo, and of what a commander copies.
    **{said: (change, path, "=500 is not a place in") for said, change, path in (
        ("a card of a combo", combo(card=500), "combo_lines 0 pieces 0 card"),
        ("a card that brings one", combo(supplies=[supply(STOIC), supply(500)]),
         "combo_lines 0 pieces 0 supplies 1 card"),
        ("a card to be ready", combo(ready=[500]), "combo_lines 0 ready 0"),
        ("a card that gives haste", combo(static=[500]), "combo_lines 0 haste_static 0"),
        ("an instant that does", combo(haste=[500]), "combo_lines 0 haste_instants 0 card"),
        ("a tutor", fetched(500, STOIC), "assembly_lines 0 fetches 0 0 tutor"),
        ("what a tutor takes", fetched(STOIC, 500), "assembly_lines 0 fetches 0 0 member"),
        ("a card that adds mana", dict(mana_on_cast=[ManaOnCast(card=500, makes=["R"])]), "mana_on_cast 0 card"),
        ("a spell", copies(spells=[500]), "copy_engine spells 0"),
        ("a spell that is copied", copies(copied=[500], spells=[0]), "copy_engine copied 0"),
        ("a creature", copies(creatures=[500]), "copy_engine creatures 0"),
        ("a card that makes tokens", copies(makers=[TokenMaker(card=500, tokens=1)]), "copy_engine makers 0 card"))},
    "a line past 32 bits": (combo(supplies=[supply(STOIC, 2**31 - 5)]), "combo_lines",
                            "is not 2147483647 or less: a card with all that a line can cost"),
    "copies past 32 bits": (copies(makers=[TokenMaker(card=STOIC, tokens=2**31 - 1)], top_tutors=[]), "copy_engine",
                            "is not 2147483647 or less: the creatures that a spell is copied for"),
    "a card to be ready that is no piece": (combo(ready=[STOIC]), "context comboLines 0 readyPieces 0",
                                            "='Stoic Farmer' is not a piece of the line"),
    "a piece that brings itself": (combo(supplies=[supply(SOL_RING)]),
                                   "context comboLines 0 deliveries Sol Ring 0 card",
                                   "='Sol Ring' is not a card that is no piece of the line"),
    "tutors for a slot too many": (
        dict(assembly_lines=[replace(fetched(SOL_RING, STOIC)["assembly_lines"][0], slots=[[0], [1]])]),
        "context assemblyLines 0 fetches", "is not a list of tutors for each of 2 slots"),
    # What no set-up is encoded as, said by none of the rules above.
    "tutors of no slot": (dict(assembly_lines=[AssemblyLine(slots=[[STOIC]], fetches=[[]])]),
                          "assembly_lines 0 fetches", "=[[]] is not as its set-up is encoded, []"),
    "a permanent that is copied": (copies(copied=[SOL_RING], top_tutors=[]), "copy_engine spells",
                                   "is not as its set-up is encoded"),
    "copied spells in another order": (copies(creatures=[1, 0], top_tutors=[]), "copy_engine creatures 0",
                                       "as its set-up is encoded"),
    "mana as spells are cast in another order": (
        dict(mana_on_cast=[ManaOnCast(card=card, makes=["R"]) for card in (1, 0)]), "mana_on_cast 0 card",
        "as its set-up is encoded"),
    "matches in another order": (of_reducer(matches=HORN.matches[::-1]), "reducers 0 matches 0", "as its set-up is"),
    "a match twice": (of_reducer(matches=[HORN.matches[0], *HORN.matches]), "reducers 0 matches", "as its set-up is"),
    "reducers in another order": (dict(reducers=TABLES.reducers[::-1]), "reducers 0 card", "as its set-up is encoded"),
    "convoke twice": (dict(convoke=TABLES.convoke * 2), "convoke", "as its set-up is encoded"),
    "a card of every type twice": (dict(every_type_cards=TABLES.every_type_cards * 2), "every_type_cards",
                                   "as its set-up is encoded"),
    "a card of a slot twice": (of_line([3, 3]), "assembly_lines 0 slots 0", "=[3, 3] is not as its set-up is encoded"),
    # What came with version 2.
    **{said: (change, path, "=500 is not a place in") for said, change, path in (
        ("a land of the mulligan", dict(mulligan_lands=[500]), "mulligan_lands 0"),
        ("a source among them", dict(mulligan_source_lands=[500]), "mulligan_source_lands 0"),
        ("a card of limited mana", limited(card=500), "limited_mana 0 card"),
        ("a spell that it pays for", limited(spells=[STOIC, 500]), "limited_mana 0 spells 1"),
        ("a tutor for the next draw", tutor(card=500), "top_tutors 0 card"),
        ("what it finds", tutor(finds=[STOIC, 500]), "top_tutors 0 finds 1"))},
    "a land of the mulligan that is played as none": (dict(mulligan_lands=[SOL_RING]), "mulligan_lands 0",
                                                      f"={SOL_RING} is not a card that is played as a land"),
    "a source that is no land of the mulligan": (
        dict(mulligan_lands=[], mulligan_source_lands=[PLAINS]), "mulligan_source_lands 0",
        f"={PLAINS} is not one of mulligan_lands"),
    "lands of the mulligan in another order": (
        dict(mulligan_lands=TABLES.mulligan_lands[::-1]), "mulligan_lands 0", "as its set-up is encoded"),
    "a land that is a source beside the lands": (
        of_card("Plains", mulligan_source=True), f"cards {PLAINS} mulligan_source",
        "=True is not False, of a land or of a card that is no permanent: Plains"),
    "a spell that is a source": (of_card(ANVIL.names[SPELL], mulligan_source=True), f"cards {SPELL} mulligan_source",
                                 "=True is not False, of a land or of a card that is no permanent: "),
    "limited mana that is nothing for anything else": (limited(others=[]), "limited_mana 0 others",
                                                       "=[] is not a list of 1 or more"),
    "a limited mana of no other colour": (limited(others=["C", ""]), "limited_mana 0 others 1",
                                          "='' is not a text of 1 or more letters"),
    "limited mana of fewer others than it makes": (
        limited(others=["C"]), "context profiles Sol Ring oneKind",
        "is not a mana for anything else for each that the card makes"),
    "limited mana beside a card of every type": (
        limited() | dict(every_type_cards=TABLES.every_type_cards), "context profiles everyCreatureType",
        "=['Maskwood Nexus'] is not an empty list of cards that make every creature every type"),
    "limited mana of one card twice": (dict(every_type_cards=[], limited_mana=limited()["limited_mana"] * 2),
                                       "limited_mana", "is not as its set-up is encoded"),
    "its spells in another order": (limited(spells=[STOIC, 0]), "limited_mana 0 spells 0", "as its set-up is encoded"),
    "a tutor that stays out": (tutor(card=SOL_RING), "top_tutors 0 card",
                               f"={SOL_RING} is not a card that is used up as it is cast"),
    "a tutor that finds nothing": (tutor(finds=[]), "top_tutors 0 finds", "=[] is not a list of 1 or more"),
    "a tutor beside a commander who copies": (copies(), "context topTutors",
                                              "=['Enlightened Tutor'] is not an empty list of such tutors, beside"),
    "a tutor beside one who draws no more": (
        dict(cards=sorted([*TABLES.cards, replace(TABLES.cards[SOL_RING], name="Theater of Horrors")],
                          key=lambda card: card.name)) | NUMBERS_OF_THEIR_OWN, "context topTutors",
        "=['Theater of Horrors'] is not an empty list of cards that take the next draw away"),
    "land types in another order": (of_card("Plains", land_types=["Forest", "Plains"]),
                                    f"cards {PLAINS} land_types 0", "='Forest' is not as its set-up is encoded"),
}


def engine(name: str, **changes) -> dict:
    return {name: replace(getattr(HATCHING, name), **changes)}


NO_PLACE = f"=500 is not a place in {len(HATCHING.cards)} cards"
HENGE = HATCHING.greatest_power[0]
# The same of broodfire-hatchery's tables.
HATCH_APART = {
    **{said: (change, path, NO_PLACE) for said, change, path in (
        ("a fetch land", dict(cracks=[replace(HATCHING.cracks[0], card=500)]), "cracks 0 card"),
        ("a card whose mana is spent late", dict(reserves=[500]), "reserves 0"),
        ("a god", dict(gods=[replace(HATCHING.gods[0], card=500)]), "gods 0 card"),
        ("a card with symbols", dict(symbols=[replace(HATCHING.symbols[0], card=500)]), "symbols 0 card"),
        ("a card for the greatest power", dict(greatest_power=[500]), "greatest_power 0"),
        ("one that sees creatures enter", engine("entry_triggers", cards=[EntryTrigger(card=500, counters=1, draws=1)]),
         "entry_triggers cards 0 card"),
        ("its doubler", engine("entry_triggers", doubler=500), "entry_triggers doubler"),
        ("a card of a pair", engine("haste_sources", pairs=[[0, 500]]), "haste_sources pairs 0 1"),
        ("an outlet", engine("hatch_engine", instant_outlets=[500]), "hatch_engine instant_outlets 0"),
        ("the outlet that draws", engine("hatch_engine", sorcery_outlet=500), "hatch_engine sorcery_outlet"),
        ("a maker of Eggs", engine("hatch_engine", entry_eggs=[EggMaker(card=500, eggs=1)]),
         "hatch_engine entry_eggs 0 card"),
        ("a card that doubles power", engine("combat_modifiers", team_doublers=[500]),
         "combat_modifiers team_doublers 0"),
        ("a combat that is paid for", engine("combat_modifiers", paid_combat=500), "combat_modifiers paid_combat"))},
    "a power for some of the cards": (dict(powers=HATCHING.powers[1:]), "powers", "is not as its set-up is encoded"),
    "powers that nothing reads": (dict(greatest_power=[], combat_modifiers=None), "powers",
                                  "is not as its set-up is encoded"),
    "symbols with no god": (dict(gods=[]), "symbols", "is not as its set-up is encoded"),
    "fetch lands in another order": (dict(cracks=HATCHING.cracks[::-1]), "cracks 0 card", "as its set-up is encoded"),
    "a card with two reductions": (dict(convoke=[HENGE]), "greatest_power 0",
                                   f"={HENGE} is not a card with no reducer"),
    "Eggs past 32 bits": (engine("hatch_engine", most_activations=2**31 - 1), "hatch_engine",
                          "is not 2147483647 or less: the cards that its Eggs could hatch"),
    "counters past 32 bits": (engine("entry_triggers", cards=[EntryTrigger(card=HENGE, counters=2**20, draws=1)]),
                              "cards", "is not 2147483647 or less: the deck's damage over 10 turns"),
    "combats past 32 bits": (engine("combat_modifiers", most_phases=30), "cards", "or less: the deck's damage"),
    "an ability past 32 bits": (
        engine("combat_modifiers", paid_combat_cost=replace(FREE, generic=2**31 - 1)), "combo_lines",
        "is not 2147483647 or less: a card with all that a line can cost"),
}


@pytest.mark.parametrize("tables, faults, fault", [
    (tables, faults, fault) for tables, faults in ((TABLES, APART), (HATCHING, HATCH_APART)) for fault in faults])
def test_tables_that_no_set_up_gives(tables, faults, fault):
    # Not reached end to end: those of the exporter's set-up are given by one.
    change, path, words = faults[fault]
    changed = replace(tables, **change)
    with pytest.raises(Refused, match=re.escape(words)) as refusal:
        request_of(changed, [Seeded(seed=1, games=1)])
    assert refusal.value.path[:2] == ["the request", "tables"]
    # A rule of the set-up that the tables stand for has the path to that one's part.
    assert " ".join(map(str, refusal.value.path[2:])) == path
    # Python does not play them either.
    with pytest.raises(Refused, match=re.escape(words)) as python, goldfish_fields.playing_from(changed):
        pass
    assert python.value.path == ["the tables", *refusal.value.path[2:]]


def test_tables_built_by_hand_that_a_set_up_gives():
    """The control of the cases above, and what a field left out of
    ``goldfish_tables.set_up_of`` fails: each field of a card with another value."""
    # Not reached end to end: a built case changes one field or two.
    stoic = TABLES.cards[STOIC]
    others = {"name": "Stoic Farmhand", "cost": replace(FREE, U=1, B=2, R=3, G=4, C=5), "colours": "UG",
              "makes": ["WU", "WU", "C"], "entry": NeedsLandType(types=["Island", "Forest"]),
              "land_types": ["Swamp", "Mountain"], "library_types": ["Island"],
              "search": LandSearch(to_battlefield=2, to_hand=3, basic_only=False, types=[], enters_tapped=False)}
    for field in fields(stoic):
        now = getattr(stoic, field.name)
        other = others.get(field.name, not now if isinstance(now, bool) else 7)
        entry = {"entry": Tapped()} if field.name in ("is_land", "library_land") else {}
        changed = replace(TABLES, **of_card("Stoic Farmer", **{field.name: other} | entry))
        assert changed != TABLES and request_of(changed, []).tables is changed
    for changes in (of_line([], [1, 2]), dict(assembly_lines=[]), dict(reducers=[]), dict(turns=3, lethal_damage=1),
                    dict(meaningful_pressure=0), dict(commander_colours="WUBRG"), dict(commander=0),
                    of_card("Sol Ring", cost=replace(FREE, generic=2**31 - 1)), of_reducer(generic=5, matches=[]),
                    # The most that each sum may be.
                    of_card("Sol Ring", mana_delay=2**31 - 11), dict(turns=2**31 - 100) | FEEBLE,
                    of_card("Stoic Farmer", search=replace(SEARCH, to_battlefield=2**31 - 1)),
                    of_card("Plains", entry=OtherLandsAtMost(lands=3)),
                    combo([SOL_RING], [HORN.card], [STOIC], cast_from_hand=True, supplies=[
                        supply(STOIC, 2**31 - 100), supply(HORN.card)]),
                    fetched(SOL_RING, STOIC), dict(mana_on_cast=[ManaOnCast(card=0, makes=["WU", "R"])]),
                    copies(top_tutors=[]), copies([SPELL], [0, STOIC], [
                        TokenMaker(card=1, tokens=2), TokenMaker(card=SPELL, tokens=1)], top_tutors=[]),
                    limited(), limited(spells=[], others=["WU", "R"]), tutor(finds=[0, STOIC]), dict(top_tutors=[]),
                    dict(mulligan_lands=[PLAINS], mulligan_source_lands=[]),
                    dict(reducers=[replace(HORN, generic=2**31 - 1)]),
                    # 2^31 - 1 mana at once.
                    dict(decklist=[SOL_RING] * (2**16 - 1) + [STOIC], cards=[
                        replace(card, makes=["C"] * {SOL_RING: 2**15, STOIC: 2**15 - 1}[index])
                        if index in (SOL_RING, STOIC) else card for index, card in enumerate(TABLES.cards)])):
        changed = replace(TABLES, **changes)
        assert changed != TABLES and request_of(changed, []).tables is changed


def test_engines_built_by_hand_that_a_set_up_gives():
    # Not reached end to end, as above: the control of the cases of broodfire-hatchery's.
    free = replace(HATCHING.cards[0].cost, **dict.fromkeys(("generic", *goldfish_tables.COLOURS), 0))
    none = dict(cracks=[], reserves=[], gods=[], symbols=[], greatest_power=[], powers=[], entry_triggers=None,
                haste_sources=None, hatch_engine=None, combat_modifiers=None)
    for changes in (none, dict(entry_triggers=None), dict(haste_sources=None), dict(hatch_engine=None),
                    dict(reserves=[0, 5]), dict(cracks=[Crack(card=0, basic_only=True, types=[])]),
                    dict(powers=[7] * len(HATCHING.cards)), dict(gods=[God(card=3, colours="WU", least=0)]),
                    engine("entry_triggers", cards=[EntryTrigger(card=card, counters=2, draws=0) for card in (1, 4)],
                           doubler=None),
                    engine("haste_sources", printed=[1, 2], entering=[], pairs=[[3, 4], [5, 6]]),
                    engine("hatch_engine", activation_cost=replace(free, R=1, G=1), most_activations=0, most_hatches=1,
                           instant_outlets=[], sorcery_outlet=None, sorcery_outlet_cost=free, entry_eggs=[],
                           entry_doubler=None, untapper=None, untap_step=None, legendary_doubler=None),
                    engine("combat_modifiers", most_phases=1, team_doublers=[], paid_combat=None, gate_power=0,
                           legendary_doubler=None, paid_combat_cost=free)):
        changed = replace(HATCHING, **changes)
        assert changed != HATCHING and request_of(changed, []).tables is changed


def test_tables_follow_the_schema_of_the_set_up(monkeypatch):
    # Not reached end to end: the two are one version of the contract. What the set-up may not hold, no request may.
    monkeypatch.setitem(PROFILE.keys, "vigilance", Only(False))
    with pytest.raises(Refused, match="tables: the set-up of these tables: context: profiles: .*: vigilance=True is "):
        request_of(TABLES, [])


@pytest.mark.parametrize("change, path", [
    (dict(commander=True), "commander=True"), (dict(convoke=[1.0]), "convoke: 0=1.0"),
    (of_reducer(matches=[False, *HORN.matches]), "reducers: 0: matches: 0=False"),
    (of_line([True]), "assembly_lines: 0: slots: 0: 0=True")])
def test_tables_are_of_their_types_whoever_asks(change, path):
    # Not reached end to end: each caller's walk is before it. Python takes True for 1.
    with pytest.raises(Refused, match=f"^{re.escape(path)} is not a whole number"):
        canonical(replace(TABLES, **change))


def test_a_trace_that_there_is_not():
    # Not reached end to end: every caller asks for one that there is.
    with pytest.raises(ValueError, match="trace='all' is not 'off' or 'digest' or 'full'"):
        request_of(TABLES, [Seeded(seed=1, games=1)], "all")


# --- The answer, through a process ---


@pytest.fixture
def binary(tmp_path):
    """What makes a stand-in for the binary: it exits ``code`` after writing the
    two texts, once it has read a request of the version."""
    def made(stdout: str = "", stderr: str = "", code: int = 0):
        script = tmp_path / "goldfish"
        script.write_text(f"#!{sys.executable}\nimport json, sys\nassert json.load(sys.stdin)['version'] == 2\n"
                          f"sys.stdout.write({stdout!r}); sys.stderr.write({stderr!r}); sys.exit({code})\n")
        script.chmod(0o755)
        return script
    return made


def answer_of(chunks: list) -> str:
    return json.dumps(asdict(Answer(chunks=chunks)))


@pytest.mark.parametrize("trace", ["off", "digest", "full"])
@pytest.mark.parametrize("deck, tables", [(ANVIL, TABLES), (ZADA, WITH_LINES), (BROOD, HATCHING)],
                         ids=["anvil", "zada", "brood"])
def test_pythons_own_games_are_an_answer(binary, trace, deck, tables):
    seeded = Seeded(seed=14599011, games=60)
    games, orders = goldfish_reference.play(deck, seeded, trace)
    kept = [game[0] for game in orders.games if len(game) == 1]
    hands = Dealt(games=[Start(hand=order[:-8:-1], library=order[:-7]) for order in kept])
    dealt, _ = goldfish_reference.play(deck, hands, trace)
    request = request_of(tables, [seeded, orders, hands], trace)
    timers = "chunk 0 loop_ns 12\nchunk 1 loop_ns 0\nchunk 2 loop_ns 7\n"
    found = goldfish_run.played(binary(answer_of([games, games, dealt]), timers), request)
    assert found == (Answer(chunks=[games, games, dealt]), [12, 0, 7])
    # A game kept at seven is the same game from its hand and library, but that it has no mulligan.
    assert dealt == [replace(game, shuffles=0, mulligan=None) for game in games if game.shuffles == 1]


def test_a_refusal_and_lines_that_are_no_timers(binary):
    # Not reached end to end: a right binary writes its timers.
    request = request_of(TABLES, [Seeded(seed=1, games=1)])
    games, _ = goldfish_reference.play(ANVIL, request.chunks[0])
    with pytest.raises(run.BloodError) as refusal:
        goldfish_run.played(binary(stderr="chunk 0 loop_ns 5\ndeal: game 3\n", code=2), request)
    assert (refusal.value.returncode, refusal.value.message.splitlines()[-1]) == (run.REFUSED, "deal: game 3")
    for stderr in ("", "chunk 1 loop_ns 5\n", "chunk 0 loop_ns 5\nchunk 1 loop_ns 5\n", "chunk 0 loop_ns 5\nnote\n"):
        with pytest.raises(ValueError, match="stderr is not one line for each of 1 chunks"):
            goldfish_run.played(binary(answer_of([games]), stderr), request)


FIRST = Seeded(seed=1, games=1)
# How a request comes to be that ``request_of`` did not give, and the refusal.
UNCHECKED = {
    "built with another version": (lambda: Request(version=1, trace="off", tables=TABLES, chunks=[FIRST]),
                                   "the request: version=1 is not 2"),
    "built with a bool for a card": (lambda: Request(trace="off", tables=replace(TABLES, commander=True),
                                                     chunks=[FIRST]), "the request: tables: commander=True is not"),
    "built with tables that no set-up gives": (
        lambda: Request(trace="off", tables=replace(TABLES, convoke=TABLES.convoke * 2), chunks=[FIRST]),
        "the request: tables: convoke="),
    "built with a deal of other cards": (
        lambda: Request(trace="off", tables=TABLES, chunks=[Orders(games=[[DECK[1:]]])]), "deal: game 0 is not a perm"),
    "changed: a seed below 0": (lambda: after(lambda request: request.chunks.__setitem__(0, Seeded(seed=-1, games=1))),
                                "the request: chunks: 0: seed=-1 is not"),
    "changed: a card that there is not": (lambda: after(lambda request: request.tables.decklist.append(MANY)),
                                          f"the request: tables: decklist: 99={MANY} is not a place in"),
    "changed: a mana of no colour": (lambda: after(lambda request: request.tables.cards[SOL_RING].makes.append("")),
                                     f"the request: tables: cards: {SOL_RING}: makes: 2='' is not"),
}


def after(change) -> Request:
    """A request that ``request_of`` gave, with ``change`` made of it since."""
    request = request_of(copy.deepcopy(TABLES), [FIRST])
    change(request)
    return request


@pytest.mark.parametrize("how", UNCHECKED)
def test_no_request_is_sent_unchecked(binary, how):
    # Not reached end to end: every caller sends what ``request_of`` gave it. The binary here would answer.
    made, words = UNCHECKED[how]
    games, _ = goldfish_reference.play(ANVIL, FIRST)
    with pytest.raises(ValueError, match="^" + re.escape(words)):
        goldfish_run.played(binary(answer_of([games]), "chunk 0 loop_ns 5\n"), made())
    with pytest.raises(ValueError, match="^" + re.escape(words)):
        encode(made())


def turn_field(turn: int, field: str, value):
    def edit(game):
        game["turns"][turn - 1][TURN_FIELDS.index(field)] = value
    return edit


def field(name: str, value):
    return lambda game: game.update({name: value})


def work(name: str, value, part: str = "work"):
    return lambda game: game[part].update({name: value})


WRONG_GAMES = {
    "a key more": (field("seed", 1), "keys that are not known: ['seed']"),
    "a library left over": (field("shuffles", 1), "shuffles: 1, not one of [2]"),
    "a turn too few": (lambda game: game["turns"].pop(), "9 turns"),
    "a figure too few": (lambda game: game["turns"][3].pop(), "turns: 3="),
    "a float": (turn_field(5, "combat", 6.0), "turns: 4: 5=6.0"),
    "a bool": (turn_field(5, "commanderCast", True), "turns: 4: 7=True"),
    "a number below 0": (turn_field(5, "lands", -1), "turns: 4: 0=-1"),
    "a number of 32 bits": (turn_field(5, "lands", 2**31), "turns: 4: 0=2147483648"),
    "damage that is not the sum": (turn_field(9, "cumulativeDamage", 7), "cumulativeDamage of turn 9: 7, not"),
    "a first threat with none": (turn_field(1, "firstThreat", 1), "firstThreat of turn 1: 1, not 0"),
    "a board said not to be meaningful": (turn_field(10, "meaningfulBoard", 0), "meaningfulBoard of turn 10: 0, not 1"),
    "a lethal turn too early": (turn_field(1, "lethalProxy", 1), "lethalProxy of turn 1: 1, not 0"),
    "a combo of a deck with none": (turn_field(10, "comboLethal", 1), "comboLethal of turn 10: 1, not 0"),
    "a commander that leaves": (turn_field(10, "commanderCast", 0), "commanderCast of turn 10: 0, not 1"),
    "a commander cast twice": (turn_field(10, "commanderCast", 2), "commanderCast of turn 10: 2, not 1"),
    "an assembly line more": (field("assembly", [None, None]), "assembly: [None, None]"),
    "an assembly on turn 11": (field("assembly", [11]), "assembly: [11]"),
    "no work": (field("work", None), "work, with the trace 'full'"),
    "no mulligan's work": (field("mulligan", None), "mulligan, with the trace 'full'"),
    "a digest of other questions of the mulligan": (work("digest", 1, "mulligan"),
                                                    "mulligan's questions, which are not those"),
    "a search of the mulligan that is not counted": (
        lambda game: game["mulligan"]["searches"].pop("castable_sources"), "mulligan: searches"),
    "a count that is no number": (work("match", None), "work: match=None"),
    "a count of 64 bits": (work("match", 2**63), "work: match=9223372036854775808"),
    "a search that is not counted": (lambda game: game["work"]["searches"].pop("card_zone"), "work: searches"),
    "a count of searches below 0": (lambda game: game["work"]["searches"].update(card_zone=-1),
                                    "work: searches: card_zone=-1"),
    "a digest of 33 bits": (work("digest", 2**32), "work: digest=4294967296"),
    "a question more than counted": (work("asked", 1), "work's questions, which are not those"),
    "a digest of other questions": (work("digest", 1), "work's questions, which are not those"),
    "questions that are no texts": (work("questions", [1]), "work: questions: 0=1 is not an ASCII text"),
}


@pytest.fixture(scope="module")
def mulliganed():
    """One game with a mulligan, its full trace, and the request that it answers."""
    _, orders = goldfish_reference.play(ANVIL, Seeded(seed=14599011, games=40))
    deals = Orders(games=[next(game for game in orders.games if len(game) == 2)])
    return request_of(TABLES, [deals], "full"), goldfish_reference.play(ANVIL, deals, "full")[0]


@pytest.mark.parametrize("fault", WRONG_GAMES)
def test_an_answer_that_no_game_gives_is_refused(mulliganed, fault):
    # Not reached end to end: a game that Python or a right binary plays gives none.
    request, games = mulliganed
    edit, message = WRONG_GAMES[fault]
    answer = json.loads(answer_of([games]))
    goldfish_run.decoded(json.dumps(answer), request)
    edit(answer["chunks"][0][0])
    with pytest.raises(ValueError, match="(chunk 0, game 0|chunks: 0: 0): " + re.escape(message)):
        goldfish_run.decoded(json.dumps(answer), request)


def test_a_combo_that_is_ready_stays_so():
    # Not reached end to end, as above.
    deals = Orders(games=[[WITH_LINES.decklist]])
    [game], _ = goldfish_reference.play(ZADA, Seeded(seed=1, games=1))
    request, place = request_of(WITH_LINES, [deals]), TURN_FIELDS.index("comboLethal")
    for turns, message in (([0] * 10, None), ([0] * 6 + [1] * 4, None), ([0] * 6 + [1, 0, 1, 1], "of turn 8: 0, not 1"),
                           ([0] * 9 + [2], "of turn 10: 2, not 1")):
        answer = json.loads(answer_of([[game]]))
        answer["chunks"][0][0]["shuffles"] = 1
        for turn, ready in zip(answer["chunks"][0][0]["turns"], turns):
            turn[place] = ready
        if message is None:
            goldfish_run.decoded(json.dumps(answer), request)
            continue
        with pytest.raises(ValueError, match=f"chunk 0, game 0: comboLethal {message}"):
            goldfish_run.decoded(json.dumps(answer), request)


def test_an_answer_of_another_shape_is_refused(mulliganed):
    # Not reached end to end, as above.
    request, games = mulliganed
    [game] = json.loads(answer_of([games]))["chunks"][0]
    for answer in ([], {"version": 2}, {"version": 1, "chunks": [[game]]}, {"version": True, "chunks": [[game]]},
                   {"version": 2.0, "chunks": [[game]]},
                   {"version": 2, "chunks": [[game]], "more": 0}):
        with pytest.raises(ValueError, match="the answer(: version)?(=|: keys that are not)"):
            goldfish_run.decoded(json.dumps(answer), request)
    for chunks in ([], {}, [game], [[]], [[game, game]], [[game], [game]]):
        with pytest.raises(ValueError, match="does not hold a game for each game of the request|the answer: chunks"):
            goldfish_run.decoded(json.dumps({"version": 2, "chunks": chunks}), request)


def test_an_answer_that_says_something_twice_is_refused(mulliganed):
    # Not reached end to end, as above.
    request, games = mulliganed
    answer = answer_of([games])
    for key in ("version", "chunks", "shuffles", "work", "digest"):
        [twice] = {re.sub(f'"{key}": ', f'"{key}": 1, "{key}": ', answer, count=1)}
        assert twice != answer
        with pytest.raises(ValueError, match="a key is there twice"):
            goldfish_run.decoded(twice, request)


def test_work_and_shuffles_are_those_asked_for(mulliganed):
    # Not reached end to end, as above.
    request, games = mulliganed
    game = json.loads(answer_of([games]))["chunks"][0][0]
    deals = request.chunks[0]
    seeded, dealt = Seeded(seed=1, games=1), Dealt(games=[Start(hand=DECK[:7], library=DECK[7:])])
    for trace, chunk, changes, message in (
            ("off", deals, {}, "mulligan, with the trace 'off'"),
            ("off", deals, {"mulligan": None}, "work, with the trace 'off'"),
            ("digest", deals, {}, "mulligan's questions, with the trace 'digest'"),
            ("full", seeded, {"shuffles": 0}, "shuffles: 0, not one of [1, 2, 3]"),
            ("full", dealt, {}, "shuffles: 2, not one of [0]"),
            ("full", dealt, {"shuffles": 0}, "mulligan: of a game that is dealt from after it")):
        with pytest.raises(ValueError, match=re.escape(message)):
            goldfish_run.decoded(json.dumps({"version": 2, "chunks": [[{**game, **changes}]]}),
                                 request_of(TABLES, [chunk], trace))
