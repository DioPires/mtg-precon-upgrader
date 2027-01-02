"""The one walker of what crosses the goldfish's boundary (adapter/goldfish_schema.py),
driven over all that is declared: for every path of the set-up, of a request and
of an answer, each of a list of wrong values is put there, and the encoder or the
decoder is to refuse it and to name the path. No Blood binary is run.

Not reached end to end: the exporter gives one well-formed set-up a deck, and
Python's games are right answers.

    uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_goldfish_schema.py
"""

import copy
import json
import types
from collections import Counter, OrderedDict
from collections.abc import Callable, Iterator
from dataclasses import asdict, is_dataclass, replace
from typing import NamedTuple
from unittest.mock import patch

import pytest

import goldfish_reference
import goldfish_schema
import goldfish_tables
import goldfish_wire
from goldfish_figures import figures_from
from goldfish_schema import ByName, Each, Items, Keys, OneOf, Record, Refused, Unread, held, parts
from goldfish_stand_in import COUNTS, HISTOGRAMS, figures_of
from goldfish_wire import Answer, Audit, Dealt, FiguresAnswer, Seeded, Start

exporter = goldfish_reference.exporter
ZADA = goldfish_reference.load("zada-hedron-grinder")


# --- What is declared, and where a right value has it ---


def declared(kind, path: str = "") -> Iterator[tuple[str, object]]:
    """Every path that ``kind`` declares, with the kind there: "*" for any member of
    a container or a dict by name, "|N" for the parts of alternative N."""
    if isinstance(kind, OneOf):
        for number, each in enumerate(kind.kinds):
            yield from list(declared(each, f"{path}|{number}"))[1:]
        yield path, kind
        return
    yield path, kind
    match kind:
        case Keys() | Record():
            for key, each in kind.keys.items():
                yield from declared(each, f"{path}.{key}")
        case Items():
            for index, each in enumerate(kind.kinds):
                yield from declared(each, f"{path}.{index}")
        case Each() | ByName():
            yield from declared(kind.kind, f"{path}.*")


class Spot(NamedTuple):
    path: str           # as declared
    keys: tuple         # to it, in the value
    kind: object


def spots(value, kind, path: str = "", keys: tuple = ()) -> Iterator[Spot]:
    """Every part of a right ``value``."""
    yield Spot(path, keys, kind)
    if isinstance(kind, OneOf):
        for number, each in enumerate(kind.kinds):
            try:
                held("", value, each)
            except Refused:
                continue
            yield from list(spots(value, each, f"{path}|{number}", keys))[1:]
        return
    for key, part, of in parts(value, kind):
        yield from spots(part, of, f"{path}.{'*' if isinstance(kind, (Each, ByName)) else key}", (*keys, key))


def changed(value, keys: tuple, change: Callable):
    """``value`` with ``change`` made of the part that ``keys`` lead to; nothing of
    ``value`` itself is touched."""
    if not keys:
        return change(value)
    key, *rest = keys
    if isinstance(value, dict):
        return {name: changed(each, rest, change) if name == key else each for name, each in value.items()}
    if is_dataclass(value):
        clone = copy.copy(value)
        object.__setattr__(clone, key, changed(getattr(value, key), rest, change))
        return clone
    made = type(value)._make if hasattr(value, "_make") else type(value)        # a named tuple is made so
    return made([changed(each, rest, change) if index == key else each for index, each in enumerate(value)])


# --- The wrong values ---


class Twice(str):
    """A key that a dict holds beside the same text, and JSON writes a second time."""
    __eq__, __hash__ = object.__eq__, object.__hash__


class OtherList(list):
    pass


class OtherText(str):
    """Equal to the same text, and of the same hash."""


def of_other_text(value):
    """``value``, a container, with its first text as an ``OtherText``."""
    if isinstance(value, dict):
        first = next(iter(value))
        return {OtherText(key) if key is first else key: part for key, part in value.items()}
    first = next(each for each in value if type(each) is str)
    return type(value)([OtherText(each) if each is first else each for each in value])


def with_more(record):
    clone = copy.copy(record)
    object.__setattr__(clone, "more", 0)
    return clone


HALF = "Z\ud800"         # a surrogate with no other: a text of Python's that UTF-8 cannot write
ANYWHERE = {
    "a bool": True, "a float": 1.0, "NaN": float("nan"), "inf": float("inf"), "a number below 0": -1,
    "a huge number": 2**70, "a text": "Ｗñ", "a text of half a letter": HALF, "a dict": {"a": 1},
    "a complex number": 1j, "None": None, "a list": [7j],
}


def wrong_values(value, kind) -> Iterator[tuple[str, Callable]]:
    """What is put in the place of ``value``, by what it is."""
    for said, wrong in ANYWHERE.items():
        yield said, lambda _, wrong=wrong: wrong
    if type(value) is int:
        yield "the same as a float", float
    if type(value) is int and value in (0, 1):
        yield "the same as a bool", bool
    if type(value) is bool:
        yield "0 for a bool", lambda _: 0
        yield "1 for a bool", lambda _: 1
    if type(value) is str:
        yield "a subclass of text", OtherText
    if isinstance(value, (str, list, tuple, set, frozenset, dict)) and value and not hasattr(value, "_make"):
        yield "an empty one", lambda each: type(each)()
    if isinstance(value, (list, tuple, set, frozenset, dict)) and any(type(each) is str for each in value) and (
            not hasattr(value, "_make")):       # whose one text is not carried
        yield "a subclass of text in it", of_other_text
    if isinstance(value, (list, tuple, set, frozenset)):
        for said, other in {"a tuple": tuple, "a list, as it is": list, "a set": set, "a frozenset": frozenset,
                            "a subclass of list": OtherList, "a Counter": Counter,
                            "a dict of them": lambda each: dict(enumerate(each))}.items():
            if other is not type(value):
                yield said, other
    if isinstance(value, dict):
        yield "a Counter", Counter
        yield "an OrderedDict", OrderedDict
        yield "a list of pairs", lambda each: list(each.items())
        yield "a key that is no text", lambda each: each | {1: next(iter(each.values()), 0)}
        if isinstance(kind, ByName):
            yield "an empty key", lambda each: each | {"": next(iter(each.values()), 0)}
            yield "a key of half a letter", lambda each: each | {HALF: next(iter(each.values()), 0)}
        yield "a key twice", lambda each: each | {Twice(key): part for key, part in list(each.items())[:1]}
        if isinstance(kind, (Keys, OneOf)):
            yield "a key more", lambda each: each | {"more": 0}
            for key in value:
                yield f"no {key}", lambda each, key=key: {name: part for name, part in each.items() if name != key}
        if value and all(isinstance(part, dict) and part.get("name") == name for name, part in value.items()):
            yield "a name that is not the key", lambda each: {name + "'": part for name, part in each.items()}
    if is_dataclass(value):
        yield "a dict of its fields", lambda each: dict(vars(each))
        yield "a look-alike", lambda each: types.SimpleNamespace(**vars(each))
        yield "a subclass", lambda each: type("Other", (type(each),), {})(**vars(each))
        yield "a field more", with_more


# --- The three things that cross, right ---


EVERY_MANA = dict.fromkeys(("generic", *goldfish_tables.COLOURS), 1)


def hybrid(value) -> None:
    """Each cost in it, a cost that has a hybrid symbol too."""
    if isinstance(value, dict) and "total" in value and "hybrid" not in value:
        value |= {"hybrid": [frozenset("RG")], "total": value["total"] + 1}
    for each in value.values() if isinstance(value, dict) else value if isinstance(value, list) else ():
        hybrid(each)


def engines(names: list[str]) -> dict:
    """The engines that zada-hedron-grinder has not, of its cards: another in each place that names one."""
    cards = iter(names)

    def one(*keys: str) -> dict:
        return {key: next(cards) for key in keys}

    def some(*keys: str) -> dict:
        return {key: {next(cards)} for key in keys}
    return {
        "hatchEngine": {
            "activationCost": EVERY_MANA, "sorceryOutletCost": EVERY_MANA, "maxEggsPerTurn": 1,
            "maxHatchesPerTurn": 3, "sorceryOutletDraw": 2, "untapStepActivations": 3,
            "entryEggNames": {next(cards): 2},
            **one("sorceryOutletName", "untapperName", "untapperRequiresName", "untapStepName",
                  "entryEggDoublerName", "legendaryTriggerDoublerName"),
            **some("instantOutletNames", "limitedOutletNames", "combatOutletNames", "tokenDoublerNames",
                   "extraHatchNames", "landfallEggNames", "combatHatchNames")},
        "hasteSources": {**some("printedHasteNames", "entryGatedNames"), "staticNames": set(),
                         "staticPairs": [(names[0], names[1])]},
        "combatModifiers": {
            "maxCombatPhases": 3, "powerGateThreshold": 4, "paidCombatCost": EVERY_MANA,
            "exertCombatNames": set(), **one("legendaryTriggerDoublerName", "paidCombatName"),
            **some("teamDoublerNames", "largestDoublerNames", "doubleStrikeGrantNames", "extraCombatAttackerNames",
                   "powerGatedCombatNames")}}


def set_up(tutor: bool = False) -> dict:
    """zada-hedron-grinder's, with what it lacks: a value for each key that may be
    missing, a land search, a card that makes every creature every type, a land that
    a legendary creature lets in untapped, convoke, a card's reducer for which the
    deck has no card; and what broodfire-hatchery's has: a fetch land, a hybrid symbol,
    a creature by devotion, a trigger as a creature enters, a spell that the greatest
    power makes cheaper, haste from an Equipment, and three engines. Of two pairs that no
    deck may have together it has the one, its own, and with ``tutor`` the other: a mana
    for one kind of spell and a commander who copies spells, or a card that makes every
    creature every type and a tutor for the next draw."""
    context = copy.deepcopy(ZADA.context)
    first, *_, last = context["profiles"].values()
    last["landRamp"] = {"count": 1, "toHand": 1, "basicOnly": True, "allowedSubtypes": {"Mountain"},
                        "entersTapped": True, "perType": [], "sharedType": False}
    context["spellCostReducers"]["allCreatureTypes"] = (last["name"] if tutor else "Absent",)
    context["profiles"]["Mountain"]["landEntry"] = ("legendaryCreature",)
    for card in (first, last):
        card.update(tapUsed=False, manaReserve=card is last, landEngineHeld=False, stationBody=False, xPaid=0,
                    urzaKeep=True, everyCreatureType=tutor and card is last)
    context["spellCostReducers"]["reducers"].update({
        "Absent": {"amount": 1, "spells": "creature", "creatureType": "Elf"},
        "Absent too": {"amount": "convoke", "self": True}, first["name"]: {"amount": "convoke", "self": True},
        last["name"]: {"amount": "greatestPower", "self": True}})
    context["profiles"]["Mountain"]["landCrack"] = {
        "count": 1, "toHand": 0, "basicOnly": True, "allowedSubtypes": {"Mountain"}, "entersTapped": False,
        "untapIf": None, "perType": [], "sharedType": False}
    last.update(conditionalCreature=True, creatureDevotion=(frozenset("RG"), 7))
    context["comboLines"][0]["readyHaste"]["equip"] = {"Skullclamp": last["manaCost"]}
    hybrid(context)
    context.update(engines(sorted(context["profiles"])))
    if tutor:
        context["profiles"]["Cavern of Souls"]["oneKind"] = context["copyEngine"] = context["hatchEngine"] = None
        context["topTutors"] = {"Expedite": frozenset({"Impact Tremors", "Goblin Recruiter"})}
    return {"decklist": ZADA.decklist, "context": context, "meaningful_threshold": ZADA.threshold,
            "the mana engine": goldfish_tables.engine_values(),
            "the exporter": {name: vars(exporter)[name] for name in goldfish_tables.MODULE.keys} | {
                "CREATURE_ENTRY_TRIGGERS": {first["name"]: {"counters": 1, "draws": 1}},
                "ENTRY_TRIGGER_DOUBLER": last["name"]}}


def tables_of(whole: dict):
    with patch.dict(vars(exporter), whole["the exporter"]), patch.dict(vars(exporter.mana_engine_lib),
                                                                       whole["the mana engine"]):
        return goldfish_tables.tables_of(whole["decklist"], whole["context"], whole["meaningful_threshold"])


TABLES = tables_of(set_up())
DECK = TABLES.decklist
SEEDED = Seeded(seed=94, games=2)      # whose first mulligan asks a question
CHUNKS = [SEEDED, goldfish_reference.play(ZADA, SEEDED)[1], Dealt(games=[Start(hand=DECK[:7], library=DECK[7:])] * 2)]
REQUEST = goldfish_wire.request_of(TABLES, CHUNKS, "full")
WITH_TUTOR = tables_of(set_up(tutor=True))
OTHER_REQUEST = goldfish_wire.request_of(WITH_TUTOR, CHUNKS, "full")
GAMES = [goldfish_reference.play(ZADA, deals, "full")[0] for deals in CHUNKS]


def request_of(whole):
    return goldfish_wire.request_of(whole.tables, whole.chunks, whole.trace, whole.answer, whole.audit)


def answer_of(whole):
    return goldfish_wire.decoded(json.dumps(whole), REQUEST)


FOR_FIGURES = goldfish_wire.request_of(TABLES, CHUNKS, answer="figures", audit=1)
UNTRACED = [[replace(game, mulligan=None, work=None) for game in games] for games in GAMES]
FIGURES = {"version": 2, "chunks": [figures_of(list(map(asdict, games))) for games in UNTRACED],
           "audit": {"chunk": 1, "games": list(map(asdict, UNTRACED[1]))}}


def figures_answer_of(whole):
    return goldfish_wire.decoded(json.dumps(whole), FOR_FIGURES)


# Each with the right values that wrong ones are put into: together they have every path that is declared.
TREES = {
    "the set-up": ([set_up(), set_up(tutor=True)], goldfish_tables.SET_UP, tables_of),
    "the request": ([REQUEST, OTHER_REQUEST], goldfish_wire.REQUEST, request_of),
    "the answer": ([asdict(Answer(chunks=GAMES))], goldfish_wire.ANSWER, answer_of),
    "the answer of figures": ([FIGURES], goldfish_wire.FIGURES_ANSWERS[True], figures_answer_of),
}
ON_WIRE = ("the answer", "the answer of figures")


# --- What is right after all, by hand ---

PROFILE, FETCH = ".context.profiles.*", ".context.assemblyLines.*.fetches.*.*"
COMBO, DELIVERY = ".context.comboLines.*", ".context.comboLines.*.deliveries.*.*"
FLAGS = {
    "the set-up": {f"{PROFILE}.{key}" for key in (
        "isLand", "isPermanent", "isThreat", "isDraw", "isInteraction", "manaTapsSelf", "vigilance", "entersTapped",
        "drawTapsSelf", "libraryLand", "libraryBasic", "changeling", "isColorless", "targetsOnlyCreature", "tapUsed",
        "landRamp|1.basicOnly", "landRamp|1.entersTapped", "landCrack|1.basicOnly", "manaReserve",
        "conditionalCreature", "placedAsColourless", "paysLife", "everyCreatureType")} | {
            ".context.spellCostReducers|1.reducers.*|1.self", f"{FETCH}.use.frontPermanent",
            f"{DELIVERY}.use.frontPermanent"},
    "the request": {f".tables.cards.*.{key}" for key in (
        "is_land", "is_permanent", "is_creature", "is_legendary", "is_interaction", "is_threat", "is_draw",
        "taps_for_mana", "vigilance", "enters_tapped", "library_land", "library_basic", "tap_used", "reserved",
        "mulligan_keep", "line_member", "early", "placed_as_colourless", "pays_life", "mulligan_source",
        "search|0.basic_only", "search|0.enters_tapped")} | {
            ".tables.combo_lines.*.pieces.*.cast_from_hand", ".tables.cracks.*.basic_only"},
    "the answer": set(),
    "the answer of figures": set(),
}
SETS = {        # the names of an engine's cards
    "hatchEngine": ("instantOutletNames", "limitedOutletNames", "combatOutletNames", "tokenDoublerNames",
                    "extraHatchNames", "landfallEggNames", "combatHatchNames"),
    "hasteSources": ("printedHasteNames", "entryGatedNames"),
    "combatModifiers": ("teamDoublerNames", "largestDoublerNames", "doubleStrikeGrantNames",
                        "extraCombatAttackerNames", "powerGatedCombatNames")}
ONES = {        # and of its one card of a kind
    "hatchEngine": ("sorceryOutletName", "untapperName", "untapperRequiresName", "untapStepName",
                    "entryEggDoublerName", "legendaryTriggerDoublerName"),
    "combatModifiers": ("legendaryTriggerDoublerName", "paidCombatName")}
ABILITY_COSTS = {".context.hatchEngine|1.activationCost", ".context.hatchEngine|1.sorceryOutletCost",
                 ".context.combatModifiers|1.paidCombatCost"}
TEXTS = {
    # Any text, for its kind. A name of no card is refused by another rule.
    "the set-up": {".decklist.*", ".context.commanderName", f"{PROFILE}.name", f"{PROFILE}.typeLine",
                   f"{PROFILE}.typeWords.*", ".context.assemblyLines.*.slots.*.members.*",
                   ".context.spellCostReducers|1.allCreatureTypes.*",
                   ".context.spellCostReducers|1.reducers.*|0.creatureType",
                   # Of an engine's cards, one that the deck has not.
                   *(f".context.{engine}|1.{key}.*" for engine, keys in SETS.items() for key in keys),
                   *(f".context.{engine}|1.{key}" for engine, keys in ONES.items() for key in keys),
                   ".context.hasteSources|1.staticPairs.*.0", ".context.hasteSources|1.staticPairs.*.1",
                   ".the exporter.ENTRY_TRIGGER_DOUBLER",
                   *(f".context.{key}.*" for key in ("mulliganKeep", "reservedPieces", "lineMembers", "earlyCasts",
                                                     "handOnlyPieces", "mulliganSources")),
                   ".the exporter.DRAW_STOPPERS.*"},
    "the request": {".tables.cards.*.name"},
    "the answer": set(),
    "the answer of figures": set(),
}
NONE = {
    "the set-up": {f"{PROFILE}.manaSourceDelay", f"{PROFILE}.landRamp", ".context.spellCostReducers",
                   f"{PROFILE}.landEntry",      # of a card that is no land: a rule of its own for the others
                   *(f"{PROFILE}.{key}" for key in (
                       "onceRearm", "manaTurns", "imprint", "landEntryCost", "landFaces", "landFetch", "landCrack",
                       "eachLandIs", "landGrant", "enchantsLandType", "creatureDevotion", "landCrack|1.untapIf",
                       "manaConverts", "oneKind")), ".context.manaDeclaration",
                   *(f".context.{key}" for key in (
                       "cascade", "copyEngine", "tokenEngine", "deployEngine", "drawEngines", "amassEngine",
                       "hatchEngine", "tokenMakers", "lifeGainEngine", "hasteSources", "combatModifiers",
                       "pingEngine", "landEngine")),
                   f"{COMBO}.startPiece", f"{COMBO}.extraCost", f"{FETCH}.use.extra", f"{DELIVERY}.use.extra"},
    "the request": {".audit", ".tables.cards.*.entry", ".tables.cards.*.search", *(f".tables.{field}" for field in (
        "copy_engine", "entry_triggers", "haste_sources", "hatch_engine", "combat_modifiers")),
                    ".tables.entry_triggers|0.doubler",
                    *(f".tables.hatch_engine|0.{field}" for field in (
                        "sorcery_outlet", "entry_doubler", "legendary_doubler", "untapper", "untapper_requires",
                        "untap_step")),
                    ".tables.combat_modifiers|0.legendary_doubler", ".tables.combat_modifiers|0.paid_combat"},
    "the answer": {".chunks.*.*.assembly.*"},
    "the answer of figures": {".audit.games.*.assembly.*", ".audit.games.*.work", ".audit.games.*.mulligan"},
}
EMPTY = {       # what may hold nothing
    "the set-up": {".decklist", ".context.commanderColors", ".context.assemblyLines", f"{PROFILE}.typeLine",
                   ".context.assemblyLines.*.slots.*.members", ".context.spellCostReducers|1.reducers",
                   ".context.spellCostReducers|1.allCreatureTypes", ".the exporter.CAST_TURN_ACTIVATION_DRAW",
                   ".the exporter.CREATURE_ENTRY_TRIGGERS", f"{PROFILE}.landEntry|4.1",
                   ".context.comboLines", ".context.assemblyLines.*.fetches.*", f"{COMBO}.deliveries.*",
                   f"{DELIVERY}.parts", f"{COMBO}.readyPieces", f"{COMBO}.castFromHand",
                   f"{COMBO}.readyHaste.static", f"{COMBO}.readyHaste.instant", f"{COMBO}.readyHaste.equip",
                   *(f".context.{engine}|1.{key}" for engine, keys in SETS.items() for key in keys),
                   ".context.hatchEngine|1.entryEggNames", ".context.hasteSources|1.staticPairs", *ABILITY_COSTS,
                   *(f".context.{key}" for key in ("mulliganKeep", "reservedPieces", "lineMembers", "earlyCasts",
                                                   "handOnlyPieces", "mulliganSources", "mulliganSourceLands",
                                                   "topTutors")), ".the exporter.DRAW_STOPPERS",
                   f"{PROFILE}.oneKind|1.1",
                   *(f"{PROFILE}.{key}" for key in ("typeWords", "colors", "manaAtoms", "manaOnCast", "landTypes",
                                                    "librarySubtypes", "landRamp|1.allowedSubtypes",
                                                    "landCrack|1.allowedSubtypes", "devotionSymbols"))},
    "the request": {".chunks", ".tables.commander_colours", ".tables.reducers", ".tables.reducers.*.matches",
                    ".tables.convoke", ".tables.every_type_cards", ".tables.assembly_lines",
                    ".tables.assembly_lines.*.slots.*", ".tables.assembly_lines.*.fetches.*",
                    ".tables.assembly_lines.*.fetches",     # a line that no tutor fills
                    *(f".tables.{field}" for field in ("combo_lines", "mana_on_cast", "cracks", "reserves",
                                                       "symbols", "greatest_power", "mulligan_source_lands",
                                                       "limited_mana", "top_tutors")), ".tables.cracks.*.types",
                    ".tables.limited_mana.*.spells",
                    *(f".tables.hatch_engine|0.{key}" for key in (
                        "instant_outlets", "limited_outlets", "combat_outlets", "entry_eggs", "landfall_eggs",
                        "token_doublers", "extra_hatches", "combat_hatches")),
                    *(f".tables.haste_sources|0.{key}" for key in ("printed", "entering", "pairs")),
                    *(f".tables.combat_modifiers|0.{key}" for key in (
                        "team_doublers", "largest_doublers", "double_strikes", "extra_combats", "gated_combats")),
                    *(f".tables.combo_lines.*.{key}" for key in (
                        "ready", "haste_static", "haste_equip", "haste_instants", "pieces.*.supplies")),
                    *(f".tables.copy_engine|0.{key}" for key in ("spells", "copied", "creatures", "makers")),
                    *(f".tables.cards.*.{key}" for key in ("colours", "makes", "land_types", "library_types",
                                                           "entry|3.types", "search|0.types"))},
    "the answer": set(),
    "the answer of figures": set(),
}
MAY_LACK = {(PROFILE, f"no {key}") for key in (
    "tapUsed", "manaReserve", "landEngineHeld", "stationBody", "xPaid", "urzaKeep", "placedAsColourless", "paysLife",
    "oneKind", "everyCreatureType")} | {
    (cost, "no hybrid") for cost in (f"{FETCH}.use.useCost",)} | {        # the fetch's own is what is read
    (".context.spellCostReducers", "no allCreatureTypes"), (".context.spellCostReducers", "no notModeled"),
    (".context.spellCostReducers|1.reducers.*", "no creatureType"),
    (".context.hatchEngine|1.entryEggNames", "a dict"),         # {"a": 1}: a card that the deck has not
    } | {(cost, f"no {mana}") for cost in ABILITY_COSTS for mana in EVERY_MANA} | {
    (".the exporter.CAST_TURN_ACTIVATION_DRAW", "a dict"),          # {"a": 1}: a card that draws one
    *((".context.manaDeclaration", said) for said in ("a subclass", "a field more"))}      # read by the set-up alone
# Of the kind declared, and refused by a rule between parts: with the path to the part that misses it,
ELSEWHERE = {"the set-up": {(".context.profiles", "an empty one"): ("the set-up", "the decklist and the commander"),
                            # The lists of the mulligan's lands, and its profiles, the game's own.
                            (".context.mulliganLands", "an empty one"): (
                                "the set-up's tables", "mulligan_source_lands", 0),
                            **{(".context.mulliganProfiles", said): ("the set-up", "context", "mulliganProfiles")
                               for said in ("an empty one", "a dict", "a name that is not the key")}},
             "the request": {(".tables.cards", "an empty one"): ("the request", "tables", "commander"),
                             (".tables.gods", "an empty one"): ("the request", "tables", "symbols"),
                             (".tables.mulligan_lands", "an empty one"): (
                                 "the request", "tables", "mulligan_source_lands", 0)},
             "the answer": {}, "the answer of figures": {}}
# or in the rule's own words, with no path: how they begin, "{N}" for the key N of the place.
PERMUTATION = "deal: game {3} is not a permutation of the decklist: too many of [], too few of ["
NO_GAME = "the answer does not hold a game for each game of the request"
OTHER_QUESTIONS = "'s questions, which are not those of its count and digest"
ANOTHER_RULE = {
    "the set-up": {
        (".the exporter.SPELL_COST_REDUCER_COLOURS", "an empty one"):
            "SPELL_COST_REDUCERS: unknown filter 'red'"},                 # the exporter's own
    "the request": {
        (".tables.decklist", "an empty one"): "deal: a decklist of 0 cards has no first 7",
        **{(f".chunks.*|{place}", "an empty one"): PERMUTATION
           for place in ("1.games.*.*", "2.games.*.hand", "2.games.*.library")}},
    "the answer": {
        (".chunks", "an empty one"): NO_GAME, (".chunks.*", "an empty one"): NO_GAME,
        (".chunks.*.*.turns", "an empty one"): "chunk {1}, game {2}: 0 turns",
        (".chunks.*.*.assembly", "an empty one"): "chunk {1}, game {2}: assembly: []",
        **{(f".chunks.*.*.{part}{path}", said): f"chunk {{1}}, game {{2}}: {part}{words}"
           for part in ("mulligan", "work") for path, said, words in (
               ("", "None", ", with the trace 'full'"), ("|0.questions", "None", "'s questions, with the trace 'full'"),
               ("|0.questions", "an empty one", OTHER_QUESTIONS),
               ("|0.questions|0.*", "an empty one", OTHER_QUESTIONS))}},
    "the answer of figures": {(path, "an empty one"): words for path, words in {
        ".chunks": "the answer: the figures of 0 chunks, not of 3",
        **{f".chunks.*.{field}": "chunk {1}: {2}: 0 turns, not 10" for field in HISTOGRAMS + COUNTS},
        **{f".chunks.*.{field}.*.{part}": "chunk {1}: {2} of turn " for field in HISTOGRAMS
           for part in ("values", "counts")},
        ".chunks.*.assembled": "chunk {1}: assembled: 0 lines, not ",
        ".chunks.*.assembled.*": "chunk {1}: assembled, line {3}: 0 turns, not 10",
        ".audit.games": "audit: 0 games, not the 2 of chunk 1",
        ".audit.games.*.turns": "chunk 1, game {2}: 0 turns",
        ".audit.games.*.assembly": "chunk 1, game {2}: assembly: []"}.items()}}

# What the set-up holds and the tables do not, read off the exporter: goldfish_tables.py says why for each.
NOT_CARRIED = {
    *(f".context.{key}" for key in ("imprintKeep", "heldAlternatives", "castSubstitutes", "earlyMoved",
                                    "mulliganProfiles.*")),
    f"{PROFILE}.oneKind|1.0", f"{PROFILE}.oneKind|1.2",
    *(f"{PROFILE}.{key}" for key in (
        "landOutputs", "subtypes", "isBasic", "libraryTypeWords", "wastedAhead",
        "tapAbility", "libraryColors", "libraryChangeling", "manaVerdicts", "urzaKeep")),
    *(f"{place}.use.{key}" for place in (FETCH, DELIVERY) for key in (
        "abilityCost", "mode", "targets", "subtypes", "colors", "mvCap", "mvExact", "mvOdd", "bargain", "xCount",
        "credits", "feeds")),
    f"{COMBO}.alternatives", f"{COMBO}.deckCards",
    *(f".context.assemblyLines.*.{key}" for key in ("name", "pieces", "requiresCommander", "description", "xRefused")),
    ".context.assemblyLines.*.slots.*.noPriority", ".context.spellCostReducers|1.notModeled",
    *(f".the exporter.{key}" for key in (
        "LOTUS_TOKEN", "X_SPELL_DRAW", "X_SPELL_MIN_X", "CARD_TYPE_WORDS",
        "LAND_SUBTYPE_COLORS", "gate_tags_lib")),
}

# The paths at which nothing can be put, and why.
UNBREAKABLE = {
    "the set-up": {"": "the adapter makes it of its arguments",
                   ".the exporter": "the adapter makes it of the module",
                   ".the mana engine": "the adapter makes it of that module"},
    "the request": {"": "the adapter makes it", ".version": "the adapter writes it"},
    "the answer": {},
    "the answer of figures": {path: "an audited game has no work" for path, _ in declared(
        goldfish_wire.FIGURES_ANSWERS[True]) if path.startswith((".audit.games.*.work|0",
                                                                 ".audit.games.*.mulligan|0"))},
}
# On the wire a tuple is a list, a Counter an object, and these are nothing.
NOT_JSON = {"a complex number", "a list", "a tuple", "a set", "a frozenset", "a subclass of list", "a list, as it is",
            "a Counter", "an OrderedDict", "a key that is no text", "a subclass of text", "a subclass of text in it"}
ON_NO_WIRE = {"a key twice"}        # two keys of a dict of Python's are never equal


def right(tree: str, spot: Spot, said: str) -> bool:
    """Whether what is put there is as right as what was."""
    path = spot.path
    return (said == "a bool" and path in FLAGS[tree] or said == "a text" and path in TEXTS[tree]
            or said == "None" and path in NONE[tree] or said == "an empty one" and path in EMPTY[tree]
            or tree != "the request" and (path, said) in MAY_LACK)


def at(value, keys: tuple):
    for key in keys:
        value = (value[key] if isinstance(value, (dict, list, tuple)) else
                 getattr(value, key) if is_dataclass(value) else list(value)[key])
    return value


def outcomes(tree: str) -> Iterator[tuple[Spot, str, str]]:
    """What came of each wrong value in each of the tree's right ones."""
    wholes, kind, check = TREES[tree]
    for whole in wholes:
        yield from outcomes_in(tree, whole, kind, check)


def outcomes_in(tree: str, whole, kind, check) -> Iterator[tuple[Spot, str, str]]:
    """Of the first and the last place that has each declared path, and of the first that holds something: "refused",
    or what is wrong with that."""
    places = {}
    for spot in spots(whole, kind):
        places.setdefault(spot.path, []).append(spot)
    for path, found in places.items():
        if path in UNBREAKABLE[tree] or isinstance(found[0].kind, Unread):
            continue
        holding = next((index for index, spot in enumerate(found) if at(whole, spot.keys)), 0)
        for spot in [found[index] for index in sorted({0, holding, len(found) - 1})]:
            value = at(whole, spot.keys)
            for said, change in wrong_values(value, spot.kind):
                if value is None and said == "None" or right(tree, spot, said) or said in (
                        NOT_JSON if tree in ON_WIRE else ON_NO_WIRE):
                    continue
                try:
                    wrong = changed(whole, spot.keys, change)
                except TypeError as error:
                    assert "unhashable" in str(error)       # a set, or a Counter, cannot hold it
                    continue
                try:
                    check(wrong)
                except ValueError as refusal:
                    yield spot, said, named(tree, spot, said, refusal, path_to(tree, whole, spot, said, value))
                except Exception as error:
                    yield spot, said, f"stopped by {error!r:.100}"
                else:
                    yield spot, said, "let through"


def path_to(tree: str, whole, spot: Spot, said: str, value) -> list[tuple]:
    """The path that the refusal of what is put at ``spot`` is to have, key by key:
    to the place itself, or to the part of it that is wrong when what is put there
    is of the right container, by its own index; a set's member has none: any."""
    paths, part = [("the answer" if tree in ON_WIRE else tree,)], whole
    for key in spot.keys:
        keys = range(len(part) + 1) if isinstance(part, (set, frozenset)) else [key]
        paths = [(*path, key) for path in paths for key in keys]
        part = at(part, (key,))
    if (spot.path, said) in ELSEWHERE[tree]:
        return [ELSEWHERE[tree][spot.path, said]]
    into = ()
    if said == "a list" and isinstance(spot.kind, Each) and spot.kind.container is list and spot.kind.least < 2:
        into = [0]
    elif said == "a dict" and isinstance(spot.kind, ByName):
        into = ["a"]
    elif said == "a name that is not the key":
        return [(*path, f"{name}'", "name") for path in paths for name in value]
    elif said == "a subclass of text in it" and isinstance(spot.kind, (Each, Items)):
        first = next(index for index, each in enumerate(value) if type(each) is str)
        into = range(len(value)) if isinstance(value, (set, frozenset)) else [first]
    return [(*path, key) for path in paths for key in into] if into else paths


def named(tree: str, spot: Spot, said: str, refusal: ValueError, paths: list[tuple]) -> str:
    """"refused", once ``refusal`` has the path to the wrong value and no other.
    Two kinds of refusal have none: a key that is there twice (the hook sees an
    object, and not where it is), and ``ANOTHER_RULE``, in its own words."""
    if isinstance(refusal, Refused):
        return "refused" if tuple(refusal.path) in paths else f"refused with another path: {refusal!s:.200}"
    if said == "a key twice":
        return "refused" if "a key is there twice" in str(refusal) else f"refused otherwise: {refusal!s:.200}"
    if (spot.path, said) in ANOTHER_RULE[tree]:
        words = ANOTHER_RULE[tree][spot.path, said].format(*spot.keys)
        return "refused" if str(refusal).startswith(words) else f"refused otherwise: {refusal!s:.200}"
    return f"refused without a path: {refusal!s:.200}"


@pytest.mark.parametrize("tree", TREES)
def test_every_declared_path_refuses_every_wrong_value(tree):
    found = list(outcomes(tree))
    assert [each for each in found if each[2] != "refused"] == []
    tried = {spot.path for spot, _, _ in found}
    unread = {path for path, kind in declared(TREES[tree][1]) if isinstance(kind, Unread)}
    assert unread == (NOT_CARRIED if tree == "the set-up" else set())
    # Each path that is declared was tried, but for those that are listed and those that are not carried.
    assert {path for path, _ in declared(TREES[tree][1])} == tried | unread | UNBREAKABLE[tree].keys()
    print(f"{tree}: {len(tried)} paths, {len(found)} wrong values refused; {len(unread)} not carried, "
          f"{len(UNBREAKABLE[tree])} that the adapter writes")


@pytest.mark.parametrize("tree", TREES)
def test_what_is_right_is_taken(tree):
    # The control: the values that the wrong ones are put into.
    wholes, _, check = TREES[tree]
    assert list(map(check, wholes)) == {
        "the set-up": [TABLES, WITH_TUTOR], "the request": [REQUEST, OTHER_REQUEST],
        "the answer": [Answer(chunks=GAMES)],
        "the answer of figures": [FiguresAnswer(chunks=list(map(figures_from, FIGURES["chunks"])),
                                                audit=Audit(chunk=1, games=UNTRACED[1]))]}[tree]


def test_what_is_not_carried_changes_nothing():
    [whole, _], kind, check = TREES["the set-up"]
    found = {spot.path: spot for spot in spots(whole, kind) if isinstance(spot.kind, Unread)}
    assert found.keys() == NOT_CARRIED
    # But for the mulligan's profiles, which are to be the game's.
    with pytest.raises(Refused, match="is not an empty list of cards that the mulligan reads otherwise"):
        check(changed(whole, found.pop(".context.mulliganProfiles.*").keys, lambda _: "Ｗñ"))
    for spot in found.values():
        assert check(changed(whole, spot.keys, lambda _: "Ｗñ")) == TABLES, spot


def test_a_hint_with_no_kind_is_no_schema():
    with pytest.raises(KeyError):
        goldfish_schema.kind_of(float)
    with pytest.raises(TypeError, match="no kind there is"):
        held("", 1, "a kind")


def test_a_refusal_with_another_path_is_told():
    # Not reached end to end: the control of the check above, whose refusals all have their path.
    whole = REQUEST
    spot = next(spot for spot in spots(whole, goldfish_wire.REQUEST) if spot.keys == ("tables", "decklist", 1))
    paths = path_to("the request", whole, spot, "a float", 7)
    assert paths == [("the request", "tables", "decklist", 1)]
    for path, said in (([*paths[0]], "refused"), ([*paths[0], 0], "another"), ([*paths[0][:-1], 10], "another"),
                       ([*paths[0][:-1], "1"], "another"), ([*paths[0][:-1]], "another")):
        refusal = Refused(1.0, "a whole number")
        refusal.path = path
        found = named("the request", spot, "a float", refusal, paths)
        assert found == "refused" if said == "refused" else found.startswith("refused with another path"), path
    assert named("the request", spot, "a float", ValueError("no"), paths) == "refused without a path: no"
    # What is wrong inside a list is blamed at its own place, and at no other.
    decklist = Spot(".decklist", ("decklist",), goldfish_tables.SET_UP.keys["decklist"])
    paths = path_to("the set-up", set_up(), decklist, "a subclass of text in it", ZADA.decklist)
    assert paths == [("the set-up", "decklist", 0)]
    refusal = Refused(OtherText("Mountain"), "a text")
    refusal.path = ["the set-up", "decklist", 98]
    assert named("the set-up", decklist, "a subclass of text in it", refusal, paths).startswith("refused with another")


def test_a_dict_that_is_the_only_value_is_so_to_its_types():
    # Not reached end to end: the set-ups' only dicts are empty.
    only = goldfish_schema.Only({1: [2]})
    assert held("x", {1: [2]}, only) == {1: [2]}
    for other in ({1: [2.0]}, {1.0: [2]}, {1: [2], 3: []}, OrderedDict({1: [2]})):
        with pytest.raises(Refused, match="is not "):
            held("x", other, only)


def test_what_a_refusal_says():
    kinds = Keys({"a": Each(list, OneOf((goldfish_schema.Whole(1, 3), goldfish_schema.Text(ascii=True))), 1, 2)})
    for value, said in (({"a": [0]}, "x: a: 0=0 is not a whole number from 1 to 3 or an ASCII text"),
                        ({"a": []}, "x: a=[] is not a list of 1 to 2 (a whole number from 1 to 3 or an ASCII text)"),
                        ({"b": 1}, "x: keys that are not known: ['b']; keys that are not there: ['a']")):
        with pytest.raises(Refused) as refusal:
            held("x", value, kinds)
        assert str(refusal.value) == said
