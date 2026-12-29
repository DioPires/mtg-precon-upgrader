"""What a goldfish game reads that is not its deal, as tables: the part
``tables`` of a goldfish request (goldfish_wire.py).

``tables_of`` builds them from what the exporter's own set-up gives
(``build_goldfish_context``) and from its module-level tables. ``SET_UP`` declares
all of that: every key there is, each with the kind of its value (goldfish_schema.py),
with ``Only(value)``, where the port plays this value and no other, or with
``Unread(why)``, where no game that the port plays depends on it. One walk holds
the whole set-up against it before any of it is used, entries for cards that the
deck does not have among it. What it does not declare is refused: ``Unsupported``,
whose message names the path to it. The schema is that of anvil-chorus; a later
deck adds what it needs.

``canonical`` holds tables, whoever made them, against the same schema: they are
taken when the set-up that they stand for (``set_up_of``) is one of ``SET_UP`` and
is encoded as these very tables. So no table is taken that ``tables_of`` cannot
give, but for one part: which cards a ``Reducer`` matches cannot be led back to its
filter, which the tables do not hold (nor what it reads: a card's type line, whether
it is a changeling and whether it is colourless). Of that part the rule is in
``together``, with those that a reader of the tables relies on.

Rules of the encoding (those of wire.py, and)
- A card is a number: its place in ``cards``, which is sorted by name, by code
  point as Python compares texts. So the smaller number has the smaller name,
  and a tie that Python breaks by name is broken by comparing numbers. Copies of
  a card are one number. The commander is a card, in the decklist or not. A name
  that an exporter's table holds and that is no card of the deck can never be on
  the battlefield and is left out.
- A set of colours is a text of their letters in the order WUBRGC, "" for none.
- Every whole number of the tables is from 0 to 2^31 - 1 (``MOST``). So is every
  sum that a game makes of them: ``together`` names each.
"""

from collections import Counter
from collections.abc import Callable, Collection, Iterator
from dataclasses import asdict, astuple, dataclass, fields, is_dataclass
from typing import Annotated, Literal

import run
from goldfish_schema import (MOST, ByName, Each, Flag, Items, Keys, Letters, OneOf, Only, Refused, Text, Unread, Whole,
                             below, held, kind_of, walked)

exporter = run.exporter

COLOURS = "WUBRGC"
LAND_TYPES = ("Plains", "Island", "Swamp", "Mountain", "Forest")
MOST_CARDS = 256                # a card's number fits a byte
NO_ATTACK = 99                  # the turns until a permanent with no combat value attacks (combatReadyTurn)
Unsupported = Refused           # the set-up holds what the port does not play
NAME = Text(least=1)
Name = Annotated[str, NAME]
Colours = Annotated[str, Letters(COLOURS)]
LAND_TYPE = OneOf(tuple(map(Only, LAND_TYPES)))
LandTypes = Annotated[list[str], Each(list, LAND_TYPE, once=True)]


# --- The tables ---


@dataclass(frozen=True, kw_only=True)
class Cost:
    """Mana to pay. Python's ``total`` is the sum of the seven."""
    generic: int
    W: int
    U: int
    B: int
    R: int
    G: int
    C: int


@dataclass(frozen=True, kw_only=True)
class Untapped:
    kind: Literal["untapped"] = "untapped"


@dataclass(frozen=True, kw_only=True)
class Tapped:
    kind: Literal["tapped"] = "tapped"


@dataclass(frozen=True, kw_only=True)
class NeedsLegendaryCreature:
    """Tapped unless a permanent of ours is legendary and a creature."""
    kind: Literal["needs_legendary_creature"] = "needs_legendary_creature"


@dataclass(frozen=True, kw_only=True)
class NeedsLandType:
    """Tapped unless a land of ours has one of ``types``."""
    kind: Literal["needs_land_type"] = "needs_land_type"
    types: LandTypes


Entry = Untapped | Tapped | NeedsLegendaryCreature | NeedsLandType


@dataclass(frozen=True, kw_only=True)
class LandSearch:
    """The lands that a spell finds as it resolves (Python's ``landRamp``)."""
    to_battlefield: int         # count
    to_hand: int                # toHand
    basic_only: bool
    types: LandTypes            # allowedSubtypes; empty: any land
    enters_tapped: bool


@dataclass(frozen=True, kw_only=True)
class Card:
    """One card, from its profile (``build_goldfish_profile``) and from what
    the context says of its name."""
    name: Name                  # for what a refusal says; no game reads it
    mana_value: int             # cmc
    cost: Cost                  # manaCost
    colours: Colours            # colors: those of the face on the battlefield
    is_land: bool               # played as a land, a modal card's land face among them
    is_permanent: bool
    is_creature: bool           # "Creature" in typeWords
    is_legendary: bool          # "Legendary" in typeWords
    is_interaction: bool
    is_threat: bool
    is_draw: bool
    makes: Annotated[list[str], Each(list, Letters(COLOURS, least=1))]     # manaAtoms: a set of colours for each mana
    mana_delay: int             # manaSourceDelay, 0 for none: turns until it makes mana
    taps_for_mana: bool         # manaTapsSelf
    vigilance: bool
    enters_tapped: bool         # tapped as it resolves: entersTapped, or a {T} draw activated at once
    entry: Entry | None         # landEntry: how the land enters; never None for a land
    land_types: LandTypes       # landTypes: on the battlefield
    library_land: bool          # what a land search sees: libraryLand, libraryBasic, librarySubtypes
    library_basic: bool
    library_types: LandTypes
    search: LandSearch | None   # landRamp; None for a card that finds no land
    draws: int                  # immediateDraw
    impact: int
    combat: int                 # the goldfish's combat value, by mana value: not the printed power
    tap_used: bool              # tapUsed: convoke never taps it
    reserved: bool              # in reservedPieces: never cast
    mulligan_keep: bool         # in mulliganKeep
    line_member: bool           # in lineMembers
    early: bool                 # in earlyCasts


@dataclass(frozen=True, kw_only=True)
class Reducer:
    """A permanent that takes ``generic`` mana off each spell it matches, once
    for each copy out. ``matches``: the cards that its filter matches
    (``spell_matches_reducer``, a pure function of the card's data);
    ``matches_every_type``: those it matches while a card of
    ``every_type_cards`` is out, the first among them."""
    card: int
    generic: int
    matches: list[int]
    matches_every_type: list[int]


@dataclass(frozen=True, kw_only=True)
class AssemblyLine:
    """A combo whose assembly is watched. Each slot: its member cards. It is
    filled by a member in the hand or on the battlefield and by nothing else: a
    line that a tutor fills is refused."""
    slots: Annotated[list[list[int]], Each(list, Each(list, Whole()), least=1)]


@dataclass(frozen=True, kw_only=True)
class Tables:
    turns: int                  # NUM_TURNS
    lethal_damage: int          # GOLDFISH_LETHAL_DAMAGE_PROXY
    meaningful_pressure: int    # the game's argument meaningful_threshold
    commander: int
    commander_colours: Colours
    cards: list[Card]
    decklist: list[int]         # every copy, in the decklist's order: what a seeded game shuffles
    reducers: list[Reducer]     # by card, one a card
    convoke: list[int]          # the cards with convoke, by number: none with a reducer
    every_type_cards: list[int]     # allCreatureTypes, by number
    assembly_lines: list[AssemblyLine]


TABLES = kind_of(Tables)


# --- The schema of the set-up ---

WHOLE, FLAG, TEXT = Whole(), Flag(), Text()
COLOUR = OneOf(tuple(map(Only, COLOURS)))
METHOD_TEXT = Unread("the method text's")
SET_UP_ALONE = Unread("read by the set-up alone")
NO_IMPRINT = Unread("an imprint's, which is refused")
NO_COMMANDER_ENGINE = Unread("a copy, hatch, deploy or cascade engine's, which are refused")
NO_COST_OBJECT = Unread("a combo line's or a tutor's extra cost's, which are refused")


# What a card costs. A hybrid symbol has a key of its own, and no kind here.
COST = Keys({"generic": WHOLE, **dict.fromkeys(COLOURS, WHOLE), "total": WHOLE, "X": Only(0)})

# How a land enters.
ENTRY = OneOf((Only(None), Only(("untapped",)), Only(("tapped",)), Only(("legendaryCreature",)),
               Items((Only("anyType"), Each(frozenset, LAND_TYPE)))))

# What a spell's land search finds.
SEARCH = Keys({"count": WHOLE, "toHand": WHOLE, "basicOnly": FLAG, "allowedSubtypes": Each(set, LAND_TYPE),
               "entersTapped": FLAG, "perType": Only([]), "sharedType": Only(False)})

# A card's profile (``build_goldfish_profile``), and the keys that
# ``build_goldfish_context``, or a cast with {X}, adds to some (``ADDED``).
ADDED = {
    "tapUsed": FLAG,
    "manaReserve": Only(False), "landEngineHeld": Only(False), "stationBody": Only(False), "xPaid": Only(0),
    "urzaKeep": Unread("Urza's, whose board term is refused"),
}
PROFILE = Keys({
    "name": NAME, "typeLine": TEXT, "typeWords": Each(frozenset, NAME), "colors": Each(frozenset, COLOUR),
    "manaCost": COST, "manaAtoms": Each(list, Each(frozenset, COLOUR, least=1)),
    "manaSourceDelay": OneOf((Only(None), WHOLE)), "landEntry": ENTRY,
    "landTypes": Each(frozenset, LAND_TYPE), "librarySubtypes": Each(set, LAND_TYPE),
    "landRamp": OneOf((Only(None), SEARCH)),
    **dict.fromkeys(("cmc", "immediateDraw", "impact", "combat"), WHOLE),
    **dict.fromkeys((
        "isLand", "isPermanent", "isThreat", "isDraw", "isInteraction", "manaTapsSelf", "vigilance", "entersTapped",
        "drawTapsSelf", "libraryLand", "libraryBasic", "changeling", "isColorless"), FLAG),
    "manaOnce": Only([]), "onceLeaves": Only(False), "onceRearm": Only(None), "manaBoard": Only([]),
    "manaOnCast": Only([]), "manaLandfall": Only([]), "manaOneColour": Only(False), "manaTurns": Only(None),
    "imprint": Only(None), "landEntryCost": Only(None), "landFaces": Only(None), "landFetch": Only(None),
    "landCrack": Only(None), "eachLandIs": Only(None), "landGrant": Only(None), "enchantsLandType": Only(None),
    "neverPlayed": Only(False), "landSwap": Only(False), "conditionalCreature": Only(False),
    "creatureDevotion": Only(None),
    "landOutputs": Unread("Reflecting Pool's, whose board term is refused"),
    "printedPower": Unread("The Great Henge's, a combat modifier's or a land engine's, which are refused"),
    "devotionSymbols": Unread("a devotion's, and what reads one is refused"),
    "subtypes": Unread("a land's that enters by a reveal, which is refused"),
    "isBasic": Unread("copied to a land's record for the rule of one that enters by a count of basic lands, which "
                      "is refused"),
    "targetsOnlyCreature": NO_COMMANDER_ENGINE, "tokenCreatures": NO_COMMANDER_ENGINE,
    "libraryTypeWords": NO_COST_OBJECT,
    "wastedAhead": SET_UP_ALONE, "tapAbility": SET_UP_ALONE, "libraryColors": SET_UP_ALONE,
    "libraryChangeling": SET_UP_ALONE, "manaVerdicts": METHOD_TEXT, **ADDED}, frozenset(ADDED))

# An assembly line (``build_combo_assembly_lines``) and one of its slots. A line
# has a list of tutors for each slot.
SLOT = Keys({"members": Each(list, NAME), "isCommander": Only(False), "noPriority": SET_UP_ALONE})
LINE = Keys({"slots": Each(list, SLOT, least=1), "fetches": Each(list, Only([])), **dict.fromkeys(
    ("name", "pieces", "requiresCommander", "description", "xRefused"), METHOD_TEXT)})

# A deck's entry in SPELL_COST_REDUCERS, and one of its reducers: a permanent
# with a filter, or a spell with convoke.
FILTERED = {"amount": WHOLE, "spells": OneOf(tuple(map(Only, sorted(exporter.SPELL_COST_REDUCER_FILTERS))))}
CONVOKE = Keys({"amount": Only("convoke"), "self": Only(True)})
REDUCER = OneOf((Keys(FILTERED | {"creatureType": NAME}, frozenset({"creatureType"})), CONVOKE))
REDUCERS = Keys({"reducers": ByName(REDUCER), "allCreatureTypes": Each(tuple, NAME), "notModeled": METHOD_TEXT},
                frozenset({"allCreatureTypes", "notModeled"}))

# ``build_goldfish_context``'s result.
CONTEXT = Keys({
    "profiles": ByName(PROFILE, own="name"),        # convoke is looked up by the one, the board by the other
    "commanderName": NAME, "commanderColors": Each(list, COLOUR, once=True),
    "assemblyLines": Each(list, LINE), "spellCostReducers": OneOf((Only(None), REDUCERS)),
    **dict.fromkeys(("mulliganKeep", "reservedPieces", "lineMembers", "earlyCasts"), Each(frozenset, NAME)),
    "comboLines": Only([]), "handOnlyPieces": Only(frozenset()),
    **dict.fromkeys((
        "cascade", "copyEngine", "tokenEngine", "deployEngine", "drawEngines", "amassEngine", "hatchEngine",
        "tokenMakers", "lifeGainEngine", "hasteSources", "combatModifiers", "pingEngine", "landEngine"), Only(None)),
    "imprintKeep": NO_IMPRINT, "heldAlternatives": NO_IMPRINT,
    "castSubstitutes": METHOD_TEXT, "earlyMoved": METHOD_TEXT,
})

# Every value of the exporter's module, not a function or a class, that a
# function a game can reach names.
MODULE = Keys({
    "NUM_TURNS": WHOLE, "GOLDFISH_LETHAL_DAMAGE_PROXY": WHOLE,
    "CAST_TURN_ACTIVATION_DRAW": ByName(WHOLE),     # in ``Card.enters_tapped``; the set-up has it in immediateDraw
    "SPELL_COST_REDUCER_COLOURS": ByName(OneOf(tuple(map(Only, "WUBRG")))),     # in ``Reducer.matches``
    "COLOR_SYMBOLS": Only(COLOURS),                 # the order of a cost's pips
    "CREATURE_ENTRY_TRIGGERS": ByName(Keys({"counters": WHOLE, "draws": WHOLE})),   # ``together`` refuses its cards
    "ENTRY_TRIGGER_DOUBLER": Unread("of CREATURE_ENTRY_TRIGGERS, whose cards are refused"),
    "COST_KEYS": NO_COST_OBJECT, "HYBRID_PIPS": NO_COST_OBJECT,
    "PIECE_SUPPLY": Unread("a combo line's, which is refused"),
    "LOTUS_TOKEN": Unread("the life-gain engine's and a combo line's, which are refused"),
    "X_SPELL_DRAW": Unread("a cost's with {X}, which is refused"),
    "X_SPELL_MIN_X": Unread("a cost's with {X}, which is refused"),
    "CARD_TYPE_WORDS": Unread("a board term's, which is refused"),
    "LAND_SUBTYPE_COLORS": Unread("a board term's or a search's for lands that share a type, which are refused"),
    "gate_tags_lib": NO_COMMANDER_ENGINE,           # PERMANENT_TYPE_WORDS, for a cascade
})

# All that ``tables_of`` is given.
SET_UP = Keys({"decklist": Each(list, NAME), "context": CONTEXT, "meaningful_threshold": WHOLE,
               "the exporter": MODULE})


# --- From the set-up to the tables ---


def refused(value, said: str, *path) -> Unsupported:
    """What a kind cannot say: ``path`` leads to ``value``, which is to be ``said``."""
    refusal = Refused(value, said)
    refusal.path = list(path)
    return refusal


def cost_of(name: str, cost: dict) -> Cost:
    paid = {kind: cost[kind] for kind in ("generic", *COLOURS)}
    if cost["total"] != sum(paid.values()):
        raise refused(cost, "a cost whose total is the sum of its mana", "context", "profiles", name, "manaCost")
    return Cost(**paid)


def entry_of(rule: tuple | None) -> Entry | None:
    match rule:
        case None:
            return None
        case ("untapped",):
            return Untapped()
        case ("tapped",):
            return Tapped()
        case ("legendaryCreature",):
            return NeedsLegendaryCreature()
        case ("anyType", types):
            return NeedsLandType(types=in_order(types))


def in_order(types: Collection[str]) -> list[str]:
    return [each for each in LAND_TYPES if each in types]


def letters(colours: Collection[str]) -> str:
    return "".join(colour for colour in COLOURS if colour in colours)


def search_of(search: dict | None) -> LandSearch | None:
    return None if search is None else LandSearch(
        to_battlefield=search["count"], to_hand=search["toHand"], basic_only=search["basicOnly"],
        types=in_order(search["allowedSubtypes"]), enters_tapped=search["entersTapped"])


def card_of(name: str, profile: dict, context: dict, module: dict) -> Card:
    return Card(
        name=name, mana_value=profile["cmc"], cost=cost_of(name, profile["manaCost"]),
        colours=letters(profile["colors"]), is_land=profile["isLand"], is_permanent=profile["isPermanent"],
        is_creature="Creature" in profile["typeWords"], is_legendary="Legendary" in profile["typeWords"],
        is_interaction=profile["isInteraction"], is_threat=profile["isThreat"], is_draw=profile["isDraw"],
        makes=list(map(letters, profile["manaAtoms"])), mana_delay=profile["manaSourceDelay"] or 0,
        taps_for_mana=profile["manaTapsSelf"], vigilance=profile["vigilance"],
        # As resolve_cast_effects reads it.
        enters_tapped=profile["entersTapped"] or (
            profile["drawTapsSelf"] and bool(module["CAST_TURN_ACTIVATION_DRAW"].get(name))),
        entry=entry_of(profile["landEntry"]), land_types=in_order(profile["landTypes"]),
        library_land=profile["libraryLand"], library_basic=profile["libraryBasic"],
        library_types=in_order(profile["librarySubtypes"]), search=search_of(profile["landRamp"]),
        draws=profile["immediateDraw"], impact=profile["impact"], combat=profile["combat"],
        tap_used=profile.get("tapUsed", False), reserved=name in context["reservedPieces"],
        mulligan_keep=name in context["mulliganKeep"], line_member=name in context["lineMembers"],
        early=name in context["earlyCasts"])


def card_names(context: dict) -> list[str]:
    """The names of the deck's cards, each in the place of its number."""
    return sorted(context["profiles"])


def numbers(names: list[str], cards: Collection[str]) -> list[int]:
    return sorted(names.index(card) for card in set(cards) & set(names))


def reductions(names: list[str], profiles: dict, config: dict | None,
               matches: Callable[[str, dict, dict, bool], bool]) -> tuple[list[Reducer], list[int], list[int]]:
    """The deck's reducers, its cards with convoke and those that make every
    creature every type. ``matches``: whether the reducer of a name, with its entry,
    takes mana off a card, by its profile; and whether while every creature is
    every type."""
    if config is None:
        return [], [], []
    reducers, convoke = [], []
    for number, name in enumerate(names):
        entry = config["reducers"].get(name)
        if entry is None:
            continue
        if entry["amount"] == "convoke":
            convoke.append(number)
            continue
        plain, every_type = ([number for number, card in enumerate(names)
                              if matches(name, entry, profiles[card], every)] for every in (False, True))
        reducers.append(Reducer(card=number, generic=entry["amount"], matches=plain, matches_every_type=every_type))
    return reducers, convoke, numbers(names, config.get("allCreatureTypes", ()))


def line_of(names: list[str], index: int, line: dict) -> AssemblyLine:
    if len(line["fetches"]) != len(line["slots"]):
        raise refused(line["fetches"], f"a list of tutors for each of {len(line['slots'])} slots",
                      "context", "assemblyLines", index, "fetches")
    return AssemblyLine(slots=[numbers(names, slot["members"]) for slot in line["slots"]])


def encoded(set_up: dict, matches: Callable[[str, dict, dict, bool], bool]) -> Tables:
    """The tables of a set-up of the kind ``SET_UP``."""
    decklist, context, module = set_up["decklist"], set_up["context"], set_up["the exporter"]
    names, profiles, commander = card_names(context), context["profiles"], context["commanderName"]
    if strangers := sorted({*decklist, commander} - set(names)):
        raise refused(strangers, "cards with a profile", "the decklist and the commander")
    reducers, convoke, every_type = reductions(names, profiles, context["spellCostReducers"], matches)
    return Tables(
        turns=module["NUM_TURNS"], lethal_damage=module["GOLDFISH_LETHAL_DAMAGE_PROXY"],
        meaningful_pressure=set_up["meaningful_threshold"], commander=names.index(commander),
        commander_colours=letters(context["commanderColors"]),
        cards=[card_of(name, profiles[name], context, module) for name in names],
        decklist=[names.index(name) for name in decklist],
        reducers=reducers, convoke=convoke, every_type_cards=every_type,
        assembly_lines=[line_of(names, index, line) for index, line in enumerate(context["assemblyLines"])])


def tables_of(decklist: list[str], context: dict, threshold: int) -> Tables:
    """The tables of the games ``simulate_goldfish_game(decklist, context,
    threshold)`` plays."""
    set_up = held("the set-up", {"decklist": decklist, "context": context, "meaningful_threshold": threshold,
                                 "the exporter": module_values()}, SET_UP)
    with below("the set-up"):
        tables = encoded(set_up, lambda _, *filtered: exporter.spell_matches_reducer(*filtered))
    with below("the set-up's tables"):
        return canonical(tables)


def module_values() -> dict:
    return {name: vars(exporter)[name] for name in MODULE.keys}


# --- From the tables to the set-up, and what tables may be ---

# What a set-up holds and its tables do not, beside what is ``Unread``: what a reducer's filter reads.
OF_A_FILTER = {"typeLine": "", "changeling": False, "isColorless": False}


def said_alone(schema: Keys) -> dict:
    """The one value of each key of ``schema`` that has one, and None for what is not carried."""
    return {key: rule.value if isinstance(rule, Only) else None for key, rule in schema.keys.items()
            if isinstance(rule, Only) or isinstance(rule, Unread) and key not in schema.may_lack}


def rule_of(entry: Entry | None) -> tuple | None:
    match entry:
        case None:
            return None
        case Untapped():
            return ("untapped",)
        case Tapped():
            return ("tapped",)
        case NeedsLegendaryCreature():
            return ("legendaryCreature",)
        case NeedsLandType():
            return ("anyType", frozenset(entry.types))


def profile_of(card: Card) -> dict:
    cost, search = asdict(card.cost), card.search
    return said_alone(PROFILE) | OF_A_FILTER | {
        "name": card.name, "cmc": card.mana_value, "manaCost": {**cost, "total": sum(cost.values()), "X": 0},
        "colors": frozenset(card.colours), "isLand": card.is_land, "isPermanent": card.is_permanent,
        "typeWords": frozenset(word for word, holds in (
            ("Creature", card.is_creature), ("Legendary", card.is_legendary), ("Land", card.is_land)) if holds),
        "isInteraction": card.is_interaction, "isThreat": card.is_threat, "isDraw": card.is_draw,
        "manaAtoms": [frozenset(mana) for mana in card.makes], "manaSourceDelay": card.mana_delay,
        "manaTapsSelf": card.taps_for_mana, "vigilance": card.vigilance, "entersTapped": card.enters_tapped,
        "drawTapsSelf": False,                  # in enters_tapped
        "landEntry": rule_of(card.entry), "landTypes": frozenset(card.land_types), "libraryLand": card.library_land,
        "libraryBasic": card.library_basic, "librarySubtypes": set(card.library_types),
        "landRamp": search and said_alone(SEARCH) | {
            "count": search.to_battlefield, "toHand": search.to_hand, "basicOnly": search.basic_only,
            "allowedSubtypes": set(search.types), "entersTapped": search.enters_tapped},
        "immediateDraw": card.draws, "impact": card.impact, "combat": card.combat, "tapUsed": card.tap_used}


def set_up_of(tables: Tables) -> dict:
    """A set-up whose tables these are, once they hold ``together``. A reducer's
    filter is not theirs to say: any stands there."""
    names = [card.name for card in tables.cards]

    def flagged(field: str) -> frozenset[str]:
        return frozenset(card.name for card in tables.cards if getattr(card, field))
    context = said_alone(CONTEXT) | {
        "profiles": {card.name: profile_of(card) for card in tables.cards},
        "commanderName": names[tables.commander], "commanderColors": list(tables.commander_colours),
        "mulliganKeep": flagged("mulligan_keep"), "reservedPieces": flagged("reserved"),
        "lineMembers": flagged("line_member"), "earlyCasts": flagged("early"),
        "assemblyLines": [said_alone(LINE) | {
            "slots": [said_alone(SLOT) | {"members": [names[card] for card in slot]} for slot in line.slots],
            "fetches": [[] for _ in line.slots]} for line in tables.assembly_lines],
        "spellCostReducers": {
            "reducers": {**{names[each.card]: {"amount": each.generic, "spells": "x"} for each in tables.reducers},
                         **{names[card]: said_alone(CONVOKE) for card in tables.convoke}},
            "allCreatureTypes": tuple(names[card] for card in tables.every_type_cards)}}
    return {"decklist": [names[card] for card in tables.decklist], "context": context,
            "meaningful_threshold": tables.meaningful_pressure, "the exporter": module_values() | {
                "NUM_TURNS": tables.turns, "GOLDFISH_LETHAL_DAMAGE_PROXY": tables.lethal_damage}}


def places(tables: Tables) -> Iterator[tuple[tuple, int]]:
    """Every number of a card, with the path to it."""
    yield ("commander",), tables.commander
    for field in ("decklist", "convoke", "every_type_cards"):
        yield from (((field, index), card) for index, card in enumerate(getattr(tables, field)))
    for number, line in enumerate(tables.assembly_lines):
        yield from ((("assembly_lines", number, "slots", place, index), card) for place, slot in enumerate(line.slots)
                    for index, card in enumerate(slot))
    for number, reducer in enumerate(tables.reducers):
        yield ("reducers", number, "card"), reducer.card
        for field in ("matches", "matches_every_type"):
            yield from ((("reducers", number, field, index), card)
                        for index, card in enumerate(getattr(reducer, field)))


def together(tables: Tables) -> None:
    """The rules between the parts of tables that a reader relies on, each refused
    by its own words. No sum that a game makes of the tables' numbers can pass
    ``MOST``, nor what it counts of their cards and mana: a cost's total, and what
    ``most`` holds below, each at the most that any order of the deck can give.
    Each card of the deck attacks at most once a turn, for its combat value, which
    nothing that the port plays raises; the pressure counts each at most once; and
    each copy of a reducer takes its mana off a spell."""
    names = [card.name for card in tables.cards]
    if len(names) > MOST_CARDS:
        raise refused(len(names), f"{MOST_CARDS} different cards or fewer", "cards")
    if names != sorted(set(names)):
        raise refused(names, "in name order, each once", "cards")
    for path, card in places(tables):
        if card >= len(names):
            raise refused(card, f"a place in {len(names)} cards", *path)
    for number, card in enumerate(tables.cards):
        if card.name in exporter.CREATURE_ENTRY_TRIGGERS:
            raise refused(card.name, "a card that the port plays: it has a trigger as a creature enters "
                                     "(CREATURE_ENTRY_TRIGGERS)", "cards", number, "name")
        if (card.is_land or card.library_land) and card.entry is None:
            raise refused(None, f"how a land enters: {card.name}", "cards", number, "entry")
        if (total := sum(astuple(card.cost))) > MOST:
            raise refused(total, f"a cost of {MOST} mana or less: {card.name}", "cards", number, "cost")
    reducing = set()
    for number, reducer in enumerate(tables.reducers):
        if reducer.card in reducing:
            raise refused(reducer.card, "a card with one reducer", "reducers", number, "card")
        reducing.add(reducer.card)
        if lost := sorted({*reducer.matches} - {*reducer.matches_every_type}):
            raise refused(reducer.matches_every_type, f"all that it matches anyway, {lost} among them",
                          "reducers", number, "matches_every_type")
    for index, card in enumerate(tables.convoke):
        if card in reducing:
            raise refused(card, "a card with no reducer", "convoke", index)
    copies = Counter([*tables.decklist, tables.commander])
    deck = [tables.cards[number] for number in copies.elements()]
    most = (
        ("cards", f"the deck's damage over {tables.turns} turns", tables.turns * sum(card.combat for card in deck)),
        ("cards", "its pressure", sum(card.impact for card in deck)),
        ("cards", "the mana that the deck makes at once", sum(len(card.makes) for card in deck)),
        ("cards", "a card's mana with the lands that it finds",    # what the order of two mana sources reads
         max(len(card.makes) + (card.search.to_battlefield if card.search else 0) for card in deck)),
        ("reducers", "the mana that the deck's reducers take off a spell",
         sum(reducer.generic * copies[reducer.card] for reducer in tables.reducers)),
        ("turns", "the last turn, with what is added to it for a card's first attack or mana",
         tables.turns + max(NO_ATTACK, *(card.mana_delay for card in deck))))
    for field, said, total in most:
        if total > MOST:
            raise refused(total, f"{MOST} or less: {said}", field)


def difference(given, made) -> tuple[list, object, object]:
    """The path to the first part in which two values of one kind differ, and both."""
    pairs = ()
    if is_dataclass(given) and type(given) is type(made):
        pairs = ((field.name, getattr(given, field.name), getattr(made, field.name)) for field in fields(given))
    elif isinstance(given, list) and len(given) == len(made):
        pairs = ((index, *pair) for index, pair in enumerate(zip(given, made)))
    for key, *pair in pairs:
        if pair[0] != pair[1]:
            path, *parts = difference(*pair)
            return [key, *path], *parts
    return [], given, made


def canonical(tables: Tables) -> Tables:
    """``tables``, once they are of the kind that their hints say and what
    ``tables_of`` can give (the docstring above)."""
    walked(tables, TABLES)          # first: to Python 1, 1.0 and True are equal
    together(tables)
    names = [card.name for card in tables.cards]
    reducers = {names[each.card]: each for each in tables.reducers}

    def matches(name: str, _, profile: dict, every_type: bool) -> bool:
        reducer = reducers[name]
        return names.index(profile["name"]) in (reducer.matches_every_type if every_type else reducer.matches)
    again = encoded(held("the set-up of these tables", set_up_of(tables), SET_UP), matches)
    if again != tables:
        path, given, made = difference(tables, again)
        raise refused(given, f"as its set-up is encoded, {made!r:.100}", *path)
    return tables
