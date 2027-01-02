"""What a goldfish game reads that is not its deal, its mulligan's rules among it, as
tables: the part ``tables`` of a goldfish request (goldfish_wire.py), in version 2 of
the contract.

``tables_of`` builds them from what the exporter's own set-up gives
(``build_goldfish_context``) and from its module-level tables. ``SET_UP`` declares
all of that: every key there is, each with the kind of its value (goldfish_schema.py),
with ``Only(value)``, where the port plays this value and no other, or with
``Unread(why)``, where no game that the port plays depends on it. One walk holds
the whole set-up against it before any of it is used, entries for cards that the
deck does not have among it. What it does not declare is refused: ``Unsupported``,
whose message names the path to it. The schema is that of anvil-chorus,
zada-hedron-grinder and broodfire-hatchery; a later deck adds what it needs.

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
  sum that a game makes of them: ``together`` names each. A cost has at most
  ``MOST_PIPS`` symbols of one kind: they are written out one by one.
- A field with ``LEFT_OUT`` in its hint says nothing when it is empty or None, and is
  then not sent (``on_the_wire``): what a deck has none of takes no words.

Version 2 added what the exporter has come to read since version 1: of a card
``placed_as_colourless``, ``pays_life`` and ``mulligan_source``; ``mulligan_lands`` and
``mulligan_source_lands``; ``limited_mana``; and ``top_tutors``. Refused beside what
version 1 refused, as no deck of the three has any: a card that turns a mana into others
(``manaConverts``); a deck's own order of lands; mana for one kind of spell that is
nothing for any other, or that only the mulligan takes for any mana, or beside a card
that makes every creature every type; and a tutor of ``top_tutors`` beside a card that
takes the next draw away or a commander who copies what is cast.
"""

from collections import Counter
from collections.abc import Callable, Collection, Iterable, Iterator
from dataclasses import asdict, astuple, dataclass, fields, is_dataclass
from typing import Annotated, Literal

import run
from goldfish_schema import (LEFT_OUT, MOST, ByName, Each, Flag, Items, Keys, Letters, OneOf, Only, Refused, Text,
                             Unread, Whole, below, held, kind_of, left_out, same, walked)

exporter = run.exporter

COLOURS = "WUBRGC"
LAND_TYPES = ("Plains", "Island", "Swamp", "Mountain", "Forest")
MOST_CARDS = 256                # a card's number fits a byte
MOST_PIPS = 100                 # of one kind in a cost, whose symbols are written out one by one
NO_ATTACK = 99                  # the turns until a permanent with no combat value attacks (combatReadyTurn)
Unsupported = Refused           # the set-up holds what the port does not play
NAME = Text(least=1)
Name = Annotated[str, NAME]
Colours = Annotated[str, Letters(COLOURS)]
LAND_TYPE = OneOf(tuple(map(Only, LAND_TYPES)))
LandTypes = Annotated[list[str], Each(list, LAND_TYPE, once=True)]
Pips = Annotated[int, Whole(most=MOST_PIPS)]


# --- The tables ---


@dataclass(frozen=True, kw_only=True)
class Cost:
    """Mana to pay. Python's ``total`` is the sum of the eight."""
    generic: int
    W: Pips
    U: Pips
    B: Pips
    R: Pips
    G: Pips
    C: Pips
    RG: Annotated[int, Whole(most=MOST_PIPS), LEFT_OUT] = 0     # the hybrid symbols that red or green pays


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


@dataclass(frozen=True, kw_only=True)
class OtherLandsAtMost:
    """Tapped once more than ``lands`` lands of ours are out before it."""
    kind: Literal["other_lands_at_most"] = "other_lands_at_most"
    lands: int


Entry = Untapped | Tapped | NeedsLegendaryCreature | NeedsLandType | OtherLandsAtMost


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
    placed_as_colourless: bool  # placedAsColourless: no colour that this land makes counts in the order of lands
    pays_life: bool             # paysLife: a fetch land finds it after an equal that costs none
    mulligan_source: bool       # in mulliganSources: beside the lands, what a hand can cast to be kept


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
class Fetch:
    """A way to fill an open slot: ``tutor``, in the hand, takes ``member`` from the
    library for ``cost`` (the tutor's use; the member is not paid)."""
    tutor: int
    member: int
    cost: Cost


@dataclass(frozen=True, kw_only=True)
class AssemblyLine:
    """A combo whose assembly is watched. Each slot: its member cards. It is
    filled by a member in the hand or on the battlefield, or for a cost by one of its
    fetches, each tutor in one slot."""
    slots: Annotated[list[list[int]], Each(list, Each(list, Whole()), least=1)]
    # By slot, in Python's order; none at all for a line that no tutor fills.
    fetches: Annotated[list[list[Fetch]], LEFT_OUT]


@dataclass(frozen=True, kw_only=True)
class Supply:
    """A way to have a combo's piece that is neither in the hand nor on the
    battlefield: ``card``, in the hand, brings it from the library (a tutor) or from
    the graveyard (recursion). ``cost``: its use, and the piece's own."""
    card: int
    role: Literal["tutor", "recursion"]
    cost: Cost


@dataclass(frozen=True, kw_only=True)
class Piece:
    card: int
    cost: Cost                  # of the line's costs: what it costs from the hand
    cast_from_hand: bool        # in castFromHand: on the battlefield it breaks the line
    supplies: list[Supply]      # its deliveries, in Python's order


@dataclass(frozen=True, kw_only=True)
class Haste:
    """An instant in the hand, or an Equipment on the battlefield, that makes one piece ready."""
    card: int
    cost: Cost


@dataclass(frozen=True, kw_only=True)
class ComboLine:
    """A combo that wins the game once all its pieces are there and paid for. A
    card of ``ready`` (readyPieces) has to be out since an earlier turn, or takes
    haste: from a card of ``haste_static`` that is out, for nothing and any number
    of pieces, or from one of ``haste_equip`` or ``haste_instants``, each for one.
    Python's order throughout: it decides which of equal costs is asked for first."""
    pieces: Annotated[list[Piece], Each(list, kind_of(Piece), least=1)]
    ready: Annotated[list[int], Each(list, Whole(), once=True)]
    haste_static: Annotated[list[int], Each(list, Whole(), once=True)]
    haste_equip: Annotated[list[Haste], LEFT_OUT]       # by an Equipment that is out, for its equip cost
    haste_instants: list[Haste]


@dataclass(frozen=True, kw_only=True)
class ManaOnCast:
    """A permanent that adds mana as each spell is cast (manaOnCast)."""
    card: int
    makes: Annotated[list[str], Each(list, Letters(COLOURS, least=1), least=1)]


@dataclass(frozen=True, kw_only=True)
class LimitedMana:
    """A card whose mana is for one kind of spell (oneKind): all that ``makes`` says for a
    spell of ``spells``, and for any other spell and for an ability what ``others`` says, a
    set of colours for each mana of ``makes``, in its order."""
    card: int
    spells: list[int]
    others: Annotated[list[str], Each(list, Letters(COLOURS, least=1), least=1)]


@dataclass(frozen=True, kw_only=True)
class TopTutor:
    """An instant that puts a card of the library on top of it (topTutors), cast at the end
    of the last opponent's turn where that card completes a line."""
    card: int
    finds: Annotated[list[int], Each(list, Whole(), least=1)]   # the cards of the deck's lines that it can find


@dataclass(frozen=True, kw_only=True)
class TokenMaker:
    """A card that makes creature tokens as it resolves (tokenCreatures)."""
    card: int
    tokens: Annotated[int, Whole(least=1)]


@dataclass(frozen=True, kw_only=True)
class CopyEngine:
    """The commander copies a spell of ``copied`` for each other creature of ours
    (the mode per_other_creature). Until she is out those spells stay in the hand.
    With her out, a game counts the creatures at each of ``spells`` that is cast."""
    spells: list[int]           # no permanent, "Instant" or "Sorcery" in typeLine
    copied: list[int]           # those of them with targetsOnlyCreature
    creatures: list[int]        # "Creature" in typeLine: of any face, unlike ``Card.is_creature``
    makers: list[TokenMaker]    # by card


@dataclass(frozen=True, kw_only=True)
class Crack:
    """A fetch land (landCrack): as it is played it finds a land of ``types`` for the
    battlefield and leaves, or stays where there is none to find."""
    card: int
    basic_only: bool
    types: LandTypes            # allowedSubtypes; empty: any land


@dataclass(frozen=True, kw_only=True)
class Symbols:
    """The coloured symbols of a card's cost, by which devotion is counted (devotionSymbols)."""
    card: int
    symbols: Annotated[list[str], Each(list, Letters(COLOURS, least=1), least=1)]


@dataclass(frozen=True, kw_only=True)
class God:
    """A creature only while the devotion to ``colours`` is ``least`` or more (creatureDevotion)."""
    card: int
    colours: Annotated[str, Letters(COLOURS, least=1)]
    least: int


@dataclass(frozen=True, kw_only=True)
class EntryTrigger:
    """A permanent that sees every other creature card enter, puts counters on it and draws."""
    card: int
    counters: int
    draws: int


@dataclass(frozen=True, kw_only=True)
class EntryTriggers:
    """CREATURE_ENTRY_TRIGGERS and ENTRY_TRIGGER_DOUBLER, of the deck's cards."""
    cards: Annotated[list[EntryTrigger], Each(list, kind_of(EntryTrigger), least=1)]
    doubler: int | None         # out, each triggers twice


@dataclass(frozen=True, kw_only=True)
class HasteSources:
    """What makes a creature attack the turn it enters (hasteSources)."""
    printed: list[int]          # it has haste itself
    entering: list[int]         # entryGatedNames: out, for a creature that enters then
    pairs: Annotated[list[list[int]], Each(list, Each(list, Whole(), least=2, most=2))]     # both out, for all


@dataclass(frozen=True, kw_only=True)
class EggMaker:
    card: int
    eggs: Annotated[int, Whole(least=1)]


@dataclass(frozen=True, kw_only=True)
class HatchEngine:
    """The commander makes Eggs, an outlet kills them, and each death puts the top
    creature card of the library onto the battlefield (hatchEngine). A card that the
    deck has not is None, or not in its list."""
    creatures: list[int]        # "Creature" in typeLine: of any face
    activation_cost: Cost       # and the commander's {T}: an Egg
    most_activations: int       # maxEggsPerTurn
    most_hatches: int           # maxHatchesPerTurn
    instant_outlets: list[int]
    limited_outlets: list[int]          # by their {T}, one Egg a turn
    combat_outlets: list[int]           # one Egg at the beginning of combat
    sorcery_outlet: int | None          # Skullclamp: an Egg for a cost, which draws
    sorcery_outlet_cost: Cost
    sorcery_outlet_draws: int
    entry_eggs: list[EggMaker]          # by card: as it enters
    entry_doubler: int | None           # entryEggDoublerName
    landfall_eggs: list[int]            # an Egg at each land drop, of the kind that Skullclamp does not kill
    token_doublers: list[int]
    extra_hatches: list[int]            # each: one more card for each death
    combat_hatches: list[int]           # each hatches as it attacks,
    legendary_doubler: int | None       # twice with this one out
    untapper: int | None                # Thornbite Staff, attached if it is out as she enters: a death untaps her;
    untapper_requires: int | None       # with this outlet out too, the deaths pay for her activations
    untap_step: int | None              # Seedborn Muse: so many activations for nothing on the opponents' turns
    untap_step_activations: int


@dataclass(frozen=True, kw_only=True)
class CombatModifiers:
    """What raises the damage of a combat, and what adds combats (combatModifiers)."""
    most_phases: int                    # maxCombatPhases
    team_doublers: list[int]            # Zopandrel: every attacker, once for each beginning of combat it was out for
    largest_doublers: list[int]         # Xenagos: the largest other attacker that was out before the combat
    double_strikes: list[int]           # doubleStrikeGrantNames: all the damage
    extra_combats: list[int]            # extraCombatAttackerNames: a combat more when it attacks in the first
    gated_combats: list[int]            # powerGatedCombatNames: the same, when an attacker has
    gate_power: int                     # so much printed power
    legendary_doubler: int | None       # out, either of these adds two
    paid_combat: int | None             # Aggravated Assault: a combat more for a cost
    paid_combat_cost: Cost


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
    mulligan_lands: list[int]       # mulliganLands, by number: a hand's lands for its mulligan
    mulligan_source_lands: list[int]    # mulliganSourceLands: those of them that are mana sources
    assembly_lines: list[AssemblyLine]
    combo_lines: Annotated[list[ComboLine], LEFT_OUT]
    mana_on_cast: Annotated[list[ManaOnCast], LEFT_OUT]     # by card
    limited_mana: Annotated[list[LimitedMana], LEFT_OUT]    # by card
    top_tutors: Annotated[list[TopTutor], LEFT_OUT]         # by card
    copy_engine: Annotated[CopyEngine | None, LEFT_OUT]
    cracks: Annotated[list[Crack], LEFT_OUT]                # by card
    # manaReserve: a permanent whose {T} the turn has another use for, so that its mana is spent after the others'.
    reserves: Annotated[list[int], LEFT_OUT]
    gods: Annotated[list[God], LEFT_OUT]                    # by card
    symbols: Annotated[list[Symbols], LEFT_OUT]             # by card, those with any; only with a god
    greatest_power: Annotated[list[int], LEFT_OUT]          # each costs less by the greatest power among our creatures
    # printedPower, of every card: only with a reader, one of ``greatest_power`` or the combat modifiers.
    powers: Annotated[list[int], LEFT_OUT]
    entry_triggers: Annotated[EntryTriggers | None, LEFT_OUT]
    haste_sources: Annotated[HasteSources | None, LEFT_OUT]
    hatch_engine: Annotated[HatchEngine | None, LEFT_OUT]
    combat_modifiers: Annotated[CombatModifiers | None, LEFT_OUT]


TABLES = kind_of(Tables)


# --- The schema of the set-up ---

WHOLE, FLAG, TEXT = Whole(), Flag(), Text()
COLOUR = OneOf(tuple(map(Only, COLOURS)))
METHOD_TEXT = Unread("the method text's")
SET_UP_ALONE = Unread("read by the set-up alone")
NO_IMPRINT = Unread("an imprint's, which is refused")
NO_COMMANDER_ENGINE = Unread("a deploy or cascade engine's, which are refused")
NO_COST_OBJECT = Unread("an extra cost's, which is refused")


# What a card costs, and what an ability of an engine does, which says only the mana there is. Of the hybrid symbols
# {R/G} alone has a kind here.
HYBRID = frozenset("RG")
COST = Keys({"generic": WHOLE, **dict.fromkeys(COLOURS, Whole(most=MOST_PIPS)), "total": WHOLE, "X": Only(0),
             "hybrid": Each(list, Each(frozenset, OneOf(tuple(map(Only, sorted(HYBRID)))), least=2), least=1,
                            most=MOST_PIPS)},
            frozenset({"hybrid"}))
ABILITY_COST = Keys({"generic": Whole(least=1), **dict.fromkeys(COLOURS, Whole(least=1, most=MOST_PIPS))},
                    frozenset(("generic", *COLOURS)))

# How a land enters.
ENTRY = OneOf((Only(None), Only(("untapped",)), Only(("tapped",)), Only(("legendaryCreature",)),
               Items((Only("anyType"), Each(frozenset, LAND_TYPE))), Items((Only("otherLandsAtMost"), WHOLE))))

# What a spell's land search finds.
SEARCH = Keys({"count": WHOLE, "toHand": WHOLE, "basicOnly": FLAG, "allowedSubtypes": Each(set, LAND_TYPE),
               "entersTapped": FLAG, "perType": Only([]), "sharedType": Only(False)})
CRACK = Keys({**SEARCH.keys, "count": Only(1), "toHand": Only(0), "entersTapped": Only(False), "untapIf": Only(None)})

# A card's profile (``build_goldfish_profile``), and the keys that
# ``build_goldfish_context``, or a cast with {X}, adds to some (``ADDED``).
ONE_KIND = Items((METHOD_TEXT, Each(frozenset, NAME), Unread("read beside a card that makes every creature every type, "
                                                            "which is refused with it"),
                  Each(tuple, Each(frozenset, COLOUR, least=1), least=1)), exporter.OneKind)
ADDED = {
    "tapUsed": FLAG, "placedAsColourless": FLAG, "paysLife": FLAG,
    "oneKind": OneOf((Only(None), ONE_KIND)),
    "everyCreatureType": FLAG,          # read beside ``oneKind`` alone: ``encoded`` refuses the two together
    "manaReserve": FLAG, "landEngineHeld": Only(False), "stationBody": Only(False), "xPaid": Only(0),
    "urzaKeep": Unread("Urza's, whose board term is refused"),
}
PROFILE = Keys({
    "name": NAME, "typeLine": TEXT, "typeWords": Each(frozenset, NAME), "colors": Each(frozenset, COLOUR),
    "manaCost": COST, "manaAtoms": Each(list, Each(frozenset, COLOUR, least=1)),
    "manaSourceDelay": OneOf((Only(None), WHOLE)), "landEntry": ENTRY,
    "landTypes": Each(frozenset, LAND_TYPE), "librarySubtypes": Each(set, LAND_TYPE),
    "landRamp": OneOf((Only(None), SEARCH)),
    **dict.fromkeys(("cmc", "immediateDraw", "impact", "combat", "tokenCreatures"), WHOLE),
    **dict.fromkeys((
        "isLand", "isPermanent", "isThreat", "isDraw", "isInteraction", "manaTapsSelf", "vigilance", "entersTapped",
        "drawTapsSelf", "libraryLand", "libraryBasic", "changeling", "isColorless", "targetsOnlyCreature"), FLAG),
    "manaOnce": Only([]), "onceLeaves": Only(False), "onceRearm": Only(None), "manaBoard": Only([]),
    "manaOnCast": Each(list, Each(frozenset, COLOUR, least=1)), "manaLandfall": Only([]),
    "manaOneColour": Only(False), "manaTurns": Only(None), "manaConverts": Only(None),
    "imprint": Only(None), "landEntryCost": Only(None), "landFaces": Only(None), "landFetch": Only(None),
    "landCrack": OneOf((Only(None), CRACK)), "eachLandIs": Only(None), "landGrant": Only(None),
    "enchantsLandType": Only(None),
    "neverPlayed": Only(False), "landSwap": Only(False), "conditionalCreature": FLAG,
    "creatureDevotion": OneOf((Only(None), Items((Each(frozenset, COLOUR, least=1), WHOLE)))),
    "printedPower": WHOLE, "devotionSymbols": Each(tuple, Each(frozenset, COLOUR, least=1)),
    "landOutputs": Unread("Reflecting Pool's, whose board term is refused"),
    "subtypes": Unread("a land's that enters by a reveal, which is refused"),
    "isBasic": Unread("copied to a land's record for the rule of one that enters by a count of basic lands, which "
                      "is refused"),
    "libraryTypeWords": NO_COST_OBJECT,
    "wastedAhead": SET_UP_ALONE, "tapAbility": SET_UP_ALONE, "libraryColors": SET_UP_ALONE,
    "libraryChangeling": SET_UP_ALONE, "manaVerdicts": METHOD_TEXT, **ADDED}, frozenset(ADDED))

# What a tutor or recursion card does for a line (``substitute_use``).
USE = Keys({"useCost": COST, "frontPermanent": FLAG, "extra": Only(None),
            "abilityCost": Unread("of a card that is a piece of its own line, which is refused"),
            **dict.fromkeys(("mode", "targets", "subtypes", "colors", "mvCap", "mvExact", "mvOdd", "bargain", "xCount",
                             "credits", "feeds"), SET_UP_ALONE)})

# An assembly line (``build_combo_assembly_lines``), one of its slots and one of
# its fetches (``assembly_fetches``). A line has a list of tutors for each slot.
SLOT = Keys({"members": Each(list, NAME), "isCommander": Only(False), "noPriority": SET_UP_ALONE})
FETCH = Keys({"card": NAME, "member": NAME, "cost": COST, "use": USE, "kinds": Only(())})
LINE = Keys({"slots": Each(list, SLOT, least=1), "fetches": Each(list, Each(list, FETCH)), **dict.fromkeys(
    ("name", "pieces", "requiresCommander", "description", "xRefused"), METHOD_TEXT)})

# A combo line (``extract_combo_lines``), what can be ready at once in it and one of
# the ways to supply a piece (``combo_deliveries``).
DELIVERY = Keys({"card": NAME, "use": USE, "role": OneOf((Only("tutor"), Only("recursion"))), "route": Only("hand"),
                 "parts": Each(list, COST), "kinds": Only(()), "feeders": Only([])})
READY_HASTE = Keys({"static": Each(list, NAME, once=True), "equip": ByName(COST), "instant": ByName(COST)})
COMBO_LINE = Keys({
    "pieces": Each(list, NAME, least=1, once=True), "costs": Each(list, COST), "deliveries": ByName(
        Each(list, DELIVERY)),
    "readyPieces": Each(list, NAME, once=True), "readyHaste": READY_HASTE, "castFromHand": Each(list, NAME, once=True),
    "startPiece": Only(None), "minX": Only({}), "needsCreature": Only(0), "extraCost": Only(None),
    "alternatives": SET_UP_ALONE, "deckCards": Unread("a cast from the graveyard's, whose role is refused")})

# A deck's entry in SPELL_COST_REDUCERS, and one of its reducers: a permanent
# with a filter, a spell with convoke or one that our greatest power takes mana off.
FILTERED = {"amount": WHOLE, "spells": OneOf(tuple(map(Only, sorted(exporter.SPELL_COST_REDUCER_FILTERS))))}
OF_ITSELF = Keys({"amount": OneOf((Only("convoke"), Only("greatestPower"))), "self": Only(True)})
REDUCER = OneOf((Keys(FILTERED | {"creatureType": NAME}, frozenset({"creatureType"})), OF_ITSELF))
REDUCERS = Keys({"reducers": ByName(REDUCER), "allCreatureTypes": Each(tuple, NAME), "notModeled": METHOD_TEXT},
                frozenset({"allCreatureTypes", "notModeled"}))

# The commander's hatch engine, what gives haste and what changes combat (COMMANDER_HATCH_ENGINES and the like). Each
# may name cards that the deck has not.
NAMES = Each(set, NAME)
HATCH_ENGINE = Keys({
    **dict.fromkeys(("activationCost", "sorceryOutletCost"), ABILITY_COST),
    **dict.fromkeys(("maxEggsPerTurn", "maxHatchesPerTurn", "sorceryOutletDraw", "untapStepActivations"), WHOLE),
    **dict.fromkeys(("instantOutletNames", "limitedOutletNames", "combatOutletNames", "tokenDoublerNames",
                     "extraHatchNames", "landfallEggNames", "combatHatchNames"), NAMES),
    **dict.fromkeys(("sorceryOutletName", "untapperName", "untapperRequiresName", "untapStepName",
                     "entryEggDoublerName", "legendaryTriggerDoublerName"), NAME),
    "entryEggNames": ByName(Whole(least=1))})
HASTE_SOURCES = Keys({"printedHasteNames": NAMES, "entryGatedNames": NAMES, "staticNames": Only(set()),
                      "staticPairs": Each(list, Items((NAME, NAME)))})
COMBAT_MODIFIERS = Keys({
    **dict.fromkeys(("maxCombatPhases", "powerGateThreshold"), WHOLE),
    **dict.fromkeys(("teamDoublerNames", "largestDoublerNames", "doubleStrikeGrantNames", "extraCombatAttackerNames",
                     "powerGatedCombatNames"), NAMES),
    "exertCombatNames": Only(set()), "legendaryTriggerDoublerName": NAME, "paidCombatName": NAME,
    "paidCombatCost": ABILITY_COST})

# ``build_goldfish_context``'s result.
CONTEXT = Keys({
    "profiles": ByName(PROFILE, own="name"),        # convoke is looked up by the one, the board by the other
    "commanderName": NAME, "commanderColors": Each(list, COLOUR, once=True),
    "assemblyLines": Each(list, LINE), "spellCostReducers": OneOf((Only(None), REDUCERS)),
    **dict.fromkeys(("reservedPieces", "lineMembers", "earlyCasts", "mulliganLands", "mulliganSources",
                     "mulliganSourceLands"), Each(frozenset, NAME)), "mulliganKeep": Each(set, NAME),
    "mulliganProfiles": ByName(Unread("the game's own, ``profiles``: ``encoded`` refuses another")),
    # The declaration of the deck's mana simulation: an order of lands of its own is refused by ``encoded``.
    "manaDeclaration": OneOf((Only(None), Unread("read by the set-up alone, but for that",
                                                 exporter.GoldfishDeclaration))),
    "topTutors": ByName(Each(frozenset, NAME, least=1)),
    "comboLines": Each(list, COMBO_LINE), "copyEngine": OneOf((Only(None), Only({"mode": "per_other_creature"}))),
    "handOnlyPieces": Each(frozenset, NAME),        # read for a land's face alone: ``encoded`` refuses one
    "hatchEngine": OneOf((Only(None), HATCH_ENGINE)), "hasteSources": OneOf((Only(None), HASTE_SOURCES)),
    "combatModifiers": OneOf((Only(None), COMBAT_MODIFIERS)),
    **dict.fromkeys(("cascade", "tokenEngine", "deployEngine", "drawEngines", "amassEngine", "tokenMakers",
                     "lifeGainEngine", "pingEngine", "landEngine"), Only(None)),
    "imprintKeep": NO_IMPRINT, "heldAlternatives": NO_IMPRINT,
    "castSubstitutes": METHOD_TEXT, "earlyMoved": METHOD_TEXT,
})

# Which of a line's cards can bring a piece, by the zone it is in and their role: a tutor
# from the library, recursion from the graveyard.
Zone, Supplied = exporter.Zone, exporter.Supply
SUPPLIED = {
    **dict.fromkeys(((zone, role) for zone in (
        Zone.LIBRARY, Zone.HAND, Zone.BATTLEFIELD, Zone.COMMAND_ZONE, Zone.EXILE, Zone.GRAVEYARD)
        for role in ("tutor", "recursion", "permission")), Supplied.NO),
    (Zone.LIBRARY, "tutor"): Supplied.READY, (Zone.GRAVEYARD, "recursion"): Supplied.READY,
    (Zone.LIBRARY, "recursion"): Supplied.WITH_FEEDER,                  # and no delivery has a feeder
    (Zone.GRAVEYARD, "permission"): Supplied.WITH_OTHER_CARDS}          # a role that no delivery has

# Every value of the exporter's module, not a function or a class, that a
# function a game can reach names.
MODULE = Keys({
    "NUM_TURNS": WHOLE, "GOLDFISH_LETHAL_DAMAGE_PROXY": WHOLE,
    "CAST_TURN_ACTIVATION_DRAW": ByName(WHOLE),     # in ``Card.enters_tapped``; the set-up has it in immediateDraw
    "SPELL_COST_REDUCER_COLOURS": ByName(OneOf(tuple(map(Only, "WUBRG")))),     # in ``Reducer.matches``
    "COLOR_SYMBOLS": Only(COLOURS),                 # the order of a cost's pips
    "CREATURE_ENTRY_TRIGGERS": ByName(Keys({"counters": WHOLE, "draws": WHOLE})),
    "ENTRY_TRIGGER_DOUBLER": NAME,
    "COST_KEYS": Only(("generic", *COLOURS)),       # by which two costs are compared
    # The hybrid symbols, by which too: a cost with another than ``HYBRID`` is refused.
    "HYBRID_PIPS": Only(tuple(map(frozenset, ("WU", "UB", "BR", "RG", "GW", "WB", "UR", "BG", "RW", "GU")))),
    "PIECE_SUPPLY": Only(SUPPLIED), "ROLES_FROM_NO_CARD": Only(frozenset({"permission"})),
    "SUMMED_COST_KEYS": Only(frozenset(("generic", *COLOURS, "total"))),
    "BIT": Only({colour: 1 << place for place, colour in enumerate(COLOURS)}),      # a kind of mana as a bit
    "COLOURED": Only(0b011111), "COLOURLESS": Only(0b100000),
    "DRAW_STOPPERS": Each(frozenset, NAME),         # ``encoded`` refuses one beside a tutor of ``topTutors``
    "LAST_OPPONENT": Only(2),
    "LOTUS_TOKEN": Unread("the life-gain engine's and an extra cost's, which are refused"),
    "X_SPELL_DRAW": Unread("a cost's with {X}, which is refused"),
    "X_SPELL_MIN_X": Unread("a cost's with {X}, which is refused"),
    "CARD_TYPE_WORDS": Unread("a board term's, which is refused"),
    "LAND_SUBTYPE_COLORS": Unread("a board term's or a search's for lands that share a type, which are refused"),
    "gate_tags_lib": NO_COMMANDER_ENGINE,           # PERMANENT_TYPE_WORDS, for a cascade
})

# The numbers of the mulligan's rule (``goes_back``), which the mana engine's module has.
ENGINE = Keys({"MAX_MULLIGANS": Only(2), "LEAST_LANDS": Only(1), "MOST_LANDS": Only(5), "LEAST_SOURCES": Only(2)})

# All that ``tables_of`` is given.
SET_UP = Keys({"decklist": Each(list, NAME), "context": CONTEXT, "meaningful_threshold": WHOLE,
               "the exporter": MODULE, "the mana engine": ENGINE})


# --- From the set-up to the tables ---


def refused(value, said: str, *path) -> Unsupported:
    """What a kind cannot say: ``path`` leads to ``value``, which is to be ``said``."""
    refusal = Refused(value, said)
    refusal.path = list(path)
    return refusal


def cost_of(cost: dict, *path) -> Cost:
    """``path`` leads to ``cost``."""
    paid = {kind: cost[kind] for kind in ("generic", *COLOURS)} | {"RG": len(cost.get("hybrid", ()))}
    if cost["total"] != sum(paid.values()):
        raise refused(cost, "a cost whose total is the sum of its mana", *path)
    return Cost(**paid)


def sum_of(*costs: Cost) -> Cost:
    """Paid together (``combine_mana_costs``)."""
    return Cost(**{kind.name: sum(getattr(cost, kind.name) for cost in costs) for kind in fields(Cost)})


def ability_cost_of(cost: dict) -> Cost:
    return Cost(**dict.fromkeys(("generic", *COLOURS), 0) | cost)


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
        case ("otherLandsAtMost", lands):
            return OtherLandsAtMost(lands=lands)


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
        name=name, mana_value=profile["cmc"],
        cost=cost_of(profile["manaCost"], "context", "profiles", name, "manaCost"),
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
        early=name in context["earlyCasts"], placed_as_colourless=profile.get("placedAsColourless", False),
        pays_life=profile.get("paysLife", False), mulligan_source=name in context["mulliganSources"])


def card_names(context: dict) -> list[str]:
    """The names of the deck's cards, each in the place of its number."""
    return sorted(context["profiles"])


def numbers(names: list[str], cards: Collection[str]) -> list[int]:
    return sorted(names.index(card) for card in set(cards) & set(names))


def reductions(names: list[str], profiles: dict, config: dict | None,
               matches: Callable[[str, dict, dict, bool], bool]) -> dict[str, list]:
    """By field of the tables: the deck's reducers, its cards with convoke, those that
    our greatest power takes mana off and those that make every creature every type.
    ``matches``: whether the reducer of a name, with its entry, takes mana off a card,
    by its profile; and whether while every creature is every type."""
    if config is None:
        return {"reducers": [], "convoke": [], "greatest_power": [], "every_type_cards": []}
    reducers, of_itself = [], {"convoke": [], "greatestPower": []}
    for number, name in enumerate(names):
        entry = config["reducers"].get(name)
        if entry is None:
            continue
        if entry["amount"] in of_itself:
            of_itself[entry["amount"]].append(number)
            continue
        plain, every_type = ([number for number, card in enumerate(names)
                              if matches(name, entry, profiles[card], every)] for every in (False, True))
        reducers.append(Reducer(card=number, generic=entry["amount"], matches=plain, matches_every_type=every_type))
    return {"reducers": reducers, "convoke": of_itself["convoke"], "greatest_power": of_itself["greatestPower"],
            "every_type_cards": numbers(names, config.get("allCreatureTypes", ()))}


def number_of(names: list[str], card: str, *path) -> int:
    """The number of a card that a line cannot do without."""
    if card not in names:
        raise refused(card, "a card with a profile", *path)
    return names.index(card)


def line_of(names: list[str], line: dict, *path) -> AssemblyLine:
    if len(line["fetches"]) != len(line["slots"]):
        raise refused(line["fetches"], f"a list of tutors for each of {len(line['slots'])} slots", *path, "fetches")
    members = {member for slot in line["slots"] for member in slot["members"]}

    def fetch_of(fetch: dict, *path) -> Fetch:
        if fetch["card"] in members and not fetch["use"]["frontPermanent"]:
            raise refused(fetch["card"], "a tutor that stays out, being a member of its line's own", *path, "card")
        return Fetch(tutor=number_of(names, fetch["card"], *path, "card"),
                     member=number_of(names, fetch["member"], *path, "member"),
                     cost=cost_of(fetch["cost"], *path, "cost"))
    fetches = [[fetch_of(fetch, *path, "fetches", slot, index) for index, fetch in enumerate(tutors)]
               for slot, tutors in enumerate(line["fetches"])]
    return AssemblyLine(slots=[numbers(names, slot["members"]) for slot in line["slots"]],
                        fetches=fetches if any(fetches) else [])


def combo_of(names: list[str], line: dict, *path) -> ComboLine:
    pieces = line["pieces"]
    if len(line["costs"]) != len(pieces):
        raise refused(line["costs"], f"a cost for each of {len(pieces)} pieces", *path, "costs")
    if len(line["deliveries"]) != len(pieces):
        raise refused(sorted(line["deliveries"]), "the line's pieces", *path, "deliveries")
    for index, piece in enumerate(pieces):
        if piece not in line["deliveries"]:
            raise refused(piece, "a piece with its deliveries", *path, "pieces", index)
    for key in ("readyPieces", "castFromHand"):
        for index, card in enumerate(line[key]):
            if card not in pieces:
                raise refused(card, "a piece of the line", *path, key, index)

    def supply_of(delivery: dict, *path) -> Supply:
        if delivery["card"] in pieces:
            raise refused(delivery["card"], "a card that is no piece of the line", *path, "card")
        parts = [cost_of(part, *path, "parts", index) for index, part in enumerate(delivery["parts"])]
        return Supply(card=number_of(names, delivery["card"], *path, "card"), role=delivery["role"],
                      cost=sum_of(cost_of(delivery["use"]["useCost"], *path, "use", "useCost"), *parts))
    haste = line["readyHaste"]
    return ComboLine(
        pieces=[Piece(card=number_of(names, piece, *path, "pieces", index),
                      cost=cost_of(line["costs"][index], *path, "costs", index),
                      cast_from_hand=piece in line["castFromHand"],
                      supplies=[supply_of(delivery, *path, "deliveries", piece, place)
                                for place, delivery in enumerate(line["deliveries"][piece])])
                for index, piece in enumerate(pieces)],
        ready=[names.index(piece) for piece in line["readyPieces"]],
        haste_static=[number_of(names, card, *path, "readyHaste", "static", index)
                      for index, card in enumerate(haste["static"])],
        haste_equip=[Haste(card=number_of(names, card, *path, "readyHaste", "equip", card),
                           cost=cost_of(cost, *path, "readyHaste", "equip", card))
                     for card, cost in haste["equip"].items()],
        haste_instants=[Haste(card=number_of(names, card, *path, "readyHaste", "instant", card),
                              cost=cost_of(cost, *path, "readyHaste", "instant", card))
                        for card, cost in haste["instant"].items()])


def read_of(profile):
    """A card's profile with None for what no game reads: of ``oneKind``, its words and what it is where every creature
    is every type."""
    return profile if type(profile) is not dict else {
        key: None if isinstance(PROFILE.keys.get(key), Unread)
        else value._replace(**{field: None for field, kind in zip(value._fields, ONE_KIND.kinds) if isinstance(
            kind, Unread)}) if type(value) is exporter.OneKind else value
        for key, value in profile.items()}


def limited_of(names: list[str], profiles: dict) -> list[LimitedMana]:
    found = []
    for number, name in enumerate(names):
        if (mana := profiles[name].get("oneKind")) is None:
            continue
        path = ("context", "profiles", name, "oneKind")
        if len(mana.others) != len(profiles[name]["manaAtoms"]):
            raise refused(mana.others, "a mana for anything else for each that the card makes", *path)
        found.append(LimitedMana(card=number, others=list(map(letters, mana.others)), spells=sorted(
            number_of(names, spell, *path, 1, index) for index, spell in enumerate(mana.spells))))
    if found and (every := sorted(name for name in names if profiles[name].get("everyCreatureType"))):
        raise refused(every, "an empty list of cards that make every creature every type, beside mana for one kind of "
                      "spell", "context", "profiles", "everyCreatureType")
    return found


def tutors_of(names: list[str], context: dict, stoppers: frozenset[str]) -> list[TopTutor]:
    tutors, path = context["topTutors"], ("context", "topTutors")
    if tutors and (there := sorted(stoppers & {*names})):
        raise refused(there, "an empty list of cards that take the next draw away, beside a tutor for it", *path)
    if tutors and context["copyEngine"]:
        raise refused(sorted(tutors), "an empty list of such tutors, beside a commander who copies what is cast", *path)
    return sorted((TopTutor(card=number_of(names, tutor, *path), finds=sorted(
        number_of(names, card, *path, tutor, index) for index, card in enumerate(finds)))
                   for tutor, finds in tutors.items()),
                  key=lambda tutor: tutor.card)


def copies_of(names: list[str], profiles: dict, engine: dict | None) -> CopyEngine | None:
    if engine is None:
        return None
    cards = [profiles[name] for name in names]
    spells = [number for number, card in enumerate(cards) if not card["isPermanent"]
              and ("Instant" in card["typeLine"] or "Sorcery" in card["typeLine"])]
    return CopyEngine(
        spells=spells, copied=[number for number in spells if cards[number]["targetsOnlyCreature"]],
        creatures=creatures_of(names, profiles),
        makers=[TokenMaker(card=number, tokens=card["tokenCreatures"]) for number, card in enumerate(cards)
                if card["tokenCreatures"]])


def creatures_of(names: list[str], profiles: dict) -> list[int]:
    return [number for number, name in enumerate(names) if "Creature" in profiles[name]["typeLine"]]


def gods_of(names: list[str], profiles: dict) -> tuple[list[God], list[Symbols]]:
    gods = []
    for number, name in enumerate(names):
        devotion = profiles[name]["creatureDevotion"]
        if profiles[name]["conditionalCreature"] != (devotion is not None):
            raise refused(devotion, "a devotion, for a creature on a condition and no other",
                          "context", "profiles", name, "creatureDevotion")
        if devotion:
            gods.append(God(card=number, colours=letters(devotion[0]), least=devotion[1]))
    return gods, [Symbols(card=number, symbols=list(map(letters, profiles[name]["devotionSymbols"])))
                  for number, name in enumerate(names) if gods and profiles[name]["devotionSymbols"]]


def triggers_of(names: list[str], module: dict) -> EntryTriggers | None:
    cards = [EntryTrigger(card=number, **module["CREATURE_ENTRY_TRIGGERS"][name]) for number, name in enumerate(names)
             if name in module["CREATURE_ENTRY_TRIGGERS"]]
    return EntryTriggers(cards=cards, doubler=known(names, module["ENTRY_TRIGGER_DOUBLER"])) if cards else None


def known(names: list[str], card: str) -> int | None:
    """The number of a card that the deck need not have."""
    return names.index(card) if card in names else None


def haste_of(names: list[str], config: dict | None) -> HasteSources | None:
    return config and HasteSources(
        printed=numbers(names, config["printedHasteNames"]), entering=numbers(names, config["entryGatedNames"]),
        pairs=[numbers(names, pair) for pair in config["staticPairs"] if {*pair} <= {*names}])


def hatch_engine_of(names: list[str], profiles: dict, engine: dict | None) -> HatchEngine | None:
    return engine and HatchEngine(
        creatures=creatures_of(names, profiles), activation_cost=ability_cost_of(engine["activationCost"]),
        most_activations=engine["maxEggsPerTurn"], most_hatches=engine["maxHatchesPerTurn"],
        sorcery_outlet_cost=ability_cost_of(engine["sorceryOutletCost"]),
        sorcery_outlet_draws=engine["sorceryOutletDraw"], untap_step_activations=engine["untapStepActivations"],
        entry_eggs=[EggMaker(card=number, eggs=engine["entryEggNames"][name]) for number, name in enumerate(names)
                    if name in engine["entryEggNames"]],
        **{field: numbers(names, engine[key]) for field, key in HATCH_CARDS.items()},
        **{field: known(names, engine[key]) for field, key in HATCH_CARD.items()})


def modifiers_of(names: list[str], config: dict | None) -> CombatModifiers | None:
    return config and CombatModifiers(
        most_phases=config["maxCombatPhases"], gate_power=config["powerGateThreshold"],
        paid_combat_cost=ability_cost_of(config["paidCombatCost"]),
        **{field: numbers(names, config[key]) for field, key in COMBAT_CARDS.items()},
        **{field: known(names, config[key]) for field, key in COMBAT_CARD.items()})


# By field of the tables, the key of the set-up that names its cards, or its one card.
HATCH_CARDS = {"instant_outlets": "instantOutletNames", "limited_outlets": "limitedOutletNames",
               "combat_outlets": "combatOutletNames", "landfall_eggs": "landfallEggNames",
               "token_doublers": "tokenDoublerNames", "extra_hatches": "extraHatchNames",
               "combat_hatches": "combatHatchNames"}
HATCH_CARD = {"sorcery_outlet": "sorceryOutletName", "entry_doubler": "entryEggDoublerName",
              "legendary_doubler": "legendaryTriggerDoublerName", "untapper": "untapperName",
              "untapper_requires": "untapperRequiresName", "untap_step": "untapStepName"}
COMBAT_CARDS = {"team_doublers": "teamDoublerNames", "largest_doublers": "largestDoublerNames",
                "double_strikes": "doubleStrikeGrantNames", "extra_combats": "extraCombatAttackerNames",
                "gated_combats": "powerGatedCombatNames"}
COMBAT_CARD = {"legendary_doubler": "legendaryTriggerDoublerName", "paid_combat": "paidCombatName"}


def encoded(set_up: dict, matches: Callable[[str, dict, dict, bool], bool]) -> Tables:
    """The tables of a set-up of the kind ``SET_UP``."""
    decklist, context, module = set_up["decklist"], set_up["context"], set_up["the exporter"]
    names, profiles, commander = card_names(context), context["profiles"], context["commanderName"]
    if strangers := sorted({*decklist, commander} - set(names)):
        raise refused(strangers, "cards with a profile", "the decklist and the commander")
    if lands := sorted(name for name in context["handOnlyPieces"] & profiles.keys() if profiles[name]["isLand"]):
        raise refused(lands, "cards that are never played as a land", "context", "handOnlyPieces")
    if context["manaDeclaration"] is not None and context["manaDeclaration"].land_place is not None:
        raise refused(context["manaDeclaration"].land_place, "None: an order of lands of the deck's own", "context",
                      "manaDeclaration", "land_place")
    reduced = reductions(names, profiles, context["spellCostReducers"], matches)
    gods, symbols = gods_of(names, profiles)
    tables = Tables(
        turns=module["NUM_TURNS"], lethal_damage=module["GOLDFISH_LETHAL_DAMAGE_PROXY"],
        meaningful_pressure=set_up["meaningful_threshold"], commander=names.index(commander),
        commander_colours=letters(context["commanderColors"]),
        cards=[card_of(name, profiles[name], context, module) for name in names],
        decklist=[names.index(name) for name in decklist],
        **{field: [number_of(names, card, "context", key, index) for index, card in enumerate(sorted(context[key]))]
           for field, key in (("mulligan_lands", "mulliganLands"), ("mulligan_source_lands", "mulliganSourceLands"))},
        **reduced,
        assembly_lines=[line_of(names, line, "context", "assemblyLines", index)
                        for index, line in enumerate(context["assemblyLines"])],
        combo_lines=[combo_of(names, line, "context", "comboLines", index)
                     for index, line in enumerate(context["comboLines"])],
        mana_on_cast=[ManaOnCast(card=number, makes=list(map(letters, profiles[name]["manaOnCast"])))
                      for number, name in enumerate(names) if profiles[name]["manaOnCast"]],
        limited_mana=limited_of(names, profiles), top_tutors=tutors_of(names, context, module["DRAW_STOPPERS"]),
        copy_engine=copies_of(names, profiles, context["copyEngine"]),
        cracks=[Crack(card=number, basic_only=crack["basicOnly"], types=in_order(crack["allowedSubtypes"]))
                for number, name in enumerate(names) if (crack := profiles[name]["landCrack"])],
        reserves=[number for number, name in enumerate(names) if profiles[name].get("manaReserve")],
        gods=gods, symbols=symbols,
        powers=[profiles[name]["printedPower"] for name in names]
        if reduced["greatest_power"] or context["combatModifiers"] else [],
        entry_triggers=triggers_of(names, module), haste_sources=haste_of(names, context["hasteSources"]),
        hatch_engine=hatch_engine_of(names, profiles, context["hatchEngine"]),
        combat_modifiers=modifiers_of(names, context["combatModifiers"]))
    # Last: a card that is at fault by itself is told as such. ``PROFILE`` holds the game's profiles; the mulligan's are
    # the same to the types of their parts, so it holds them too.
    read = context["mulliganProfiles"]
    if other := sorted(read.keys() ^ profiles.keys()):
        raise refused(other, "an empty list of cards that one of the mulligan and the game has and the other has not",
                      "context", "mulliganProfiles")
    if read is not profiles and (different := sorted(
            name for name in profiles if not same(read_of(read[name]), read_of(profiles[name])))):
        raise refused(different, "an empty list of cards that the mulligan reads otherwise than the game", "context",
                      "mulliganProfiles")
    return tables


def tables_of(decklist: list[str], context: dict, threshold: int) -> Tables:
    """The tables of the games ``simulate_goldfish_game(decklist, context,
    threshold)`` plays."""
    set_up = held("the set-up", {"decklist": decklist, "context": context, "meaningful_threshold": threshold,
                                 "the exporter": module_values(), "the mana engine": engine_values()}, SET_UP)
    with below("the set-up"):
        tables = encoded(set_up, lambda _, *filtered: exporter.spell_matches_reducer(*filtered))
    with below("the set-up's tables"):
        return canonical(tables)


def module_values() -> dict:
    return {name: vars(exporter)[name] for name in MODULE.keys}


def engine_values() -> dict:
    return {name: vars(exporter.mana_engine_lib)[name] for name in ENGINE.keys}


# --- From the tables to the set-up, and what tables may be ---

# What a set-up holds and its tables do not, beside what is ``Unread``: what a reducer's filter reads (three words of
# the type line are a copy engine's too)
OF_A_FILTER = {"typeLine": "", "changeling": False, "isColorless": False}
# and what only a copy engine does.
OF_COPIES = {"targetsOnlyCreature": False, "tokenCreatures": 0}
# What only some tables hold: a card's power, and its symbols beside a god.
OF_POWER, OF_DEVOTION = {"printedPower": 0}, {"devotionSymbols": ()}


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
        case OtherLandsAtMost():
            return ("otherLandsAtMost", entry.lands)


def paid(cost: Cost) -> dict:
    """A cost as Python has it."""
    mana = asdict(cost)
    hybrid = {"hybrid": [HYBRID] * mana.pop("RG")} if cost.RG else {}
    return {**{kind: mana[kind] for kind in ("generic", *COLOURS)}, "total": sum(astuple(cost)), "X": 0, **hybrid}


def paid_for_ability(cost: Cost) -> dict:
    return {kind: count for kind, count in asdict(cost).items() if count}


def profile_of(card: Card) -> dict:
    search = card.search
    return said_alone(PROFILE) | OF_A_FILTER | OF_COPIES | OF_POWER | OF_DEVOTION | {
        "name": card.name, "cmc": card.mana_value, "manaCost": paid(card.cost), "manaOnCast": [],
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
        "immediateDraw": card.draws, "impact": card.impact, "combat": card.combat, "tapUsed": card.tap_used,
        "manaReserve": False, "landCrack": None, "conditionalCreature": False, "creatureDevotion": None,
        "placedAsColourless": card.placed_as_colourless, "paysLife": card.pays_life, "oneKind": None,
        "everyCreatureType": False}


def copied_by(engine: CopyEngine, number: int) -> dict:
    """Of a card's profile, what the engine reads. One of its spells is an instant or a
    sorcery, no game asks which."""
    return {"targetsOnlyCreature": number in engine.copied, "typeLine": " ".join(
        ["Creature"] * (number in engine.creatures) + ["Instant"] * (number in engine.spells)),
            "tokenCreatures": sum(maker.tokens for maker in engine.makers if maker.card == number)}


def use_of(cost: Cost) -> dict:
    """Of a card that is a member or a piece of no line that it helps, or that stays out."""
    return said_alone(USE) | {"useCost": paid(cost), "frontPermanent": True}


def combo_line_of(names: list[str], line: ComboLine) -> dict:
    return said_alone(COMBO_LINE) | {
        "pieces": [names[piece.card] for piece in line.pieces], "costs": [paid(piece.cost) for piece in line.pieces],
        "castFromHand": [names[piece.card] for piece in line.pieces if piece.cast_from_hand],
        "readyPieces": [names[card] for card in line.ready],
        "readyHaste": said_alone(READY_HASTE) | {
            "static": [names[card] for card in line.haste_static],
            "equip": {names[each.card]: paid(each.cost) for each in line.haste_equip},
            "instant": {names[each.card]: paid(each.cost) for each in line.haste_instants}},
        "deliveries": {names[piece.card]: [said_alone(DELIVERY) | {
            "card": names[supply.card], "role": supply.role, "use": use_of(supply.cost), "parts": []}
            for supply in piece.supplies] for piece in line.pieces}}


def add_to_profiles(profiles: dict[str, dict], names: list[str], tables: Tables) -> None:
    """What the tables hold of a card outside ``Card``."""
    for each in tables.mana_on_cast:
        profiles[names[each.card]]["manaOnCast"] = [frozenset(mana) for mana in each.makes]
    for each in tables.limited_mana:
        profiles[names[each.card]]["oneKind"] = exporter.OneKind(
            None, frozenset(names[spell] for spell in each.spells), None, tuple(map(frozenset, each.others)))
    for card in tables.every_type_cards:
        profiles[names[card]]["everyCreatureType"] = True
    for each in tables.cracks:
        profiles[names[each.card]]["landCrack"] = said_alone(CRACK) | {
            "basicOnly": each.basic_only, "allowedSubtypes": set(each.types)}
    for card in tables.reserves:
        profiles[names[card]]["manaReserve"] = True
    for each in tables.gods:
        profiles[names[each.card]].update(conditionalCreature=True,
                                          creatureDevotion=(frozenset(each.colours), each.least))
    for each in tables.symbols:
        profiles[names[each.card]]["devotionSymbols"] = tuple(map(frozenset, each.symbols))
    for name, power in zip(names, tables.powers):
        profiles[name]["printedPower"] = power
    if tables.copy_engine:
        for number, name in enumerate(names):
            profiles[name].update(copied_by(tables.copy_engine, number))
    elif tables.hatch_engine:
        for card in tables.hatch_engine.creatures:
            profiles[names[card]]["typeLine"] = "Creature"


def engine_keys(names: list[str], engine, cards: dict[str, str], card: dict[str, str]) -> dict:
    """The names of an engine's cards, by the keys of the set-up. One that the deck has not has
    a name of its own there: that of no card."""
    none = names[-1] + "'"
    one = {key: getattr(engine, field) for field, key in card.items()}
    return {**{key: {names[each] for each in getattr(engine, field)} for field, key in cards.items()},
            **{key: none if number is None else names[number] for key, number in one.items()}}


def hatch_engine_as_set_up(names: list[str], engine: HatchEngine | None) -> dict | None:
    return engine and {
        **engine_keys(names, engine, HATCH_CARDS, HATCH_CARD),
        "activationCost": paid_for_ability(engine.activation_cost), "maxEggsPerTurn": engine.most_activations,
        "maxHatchesPerTurn": engine.most_hatches, "sorceryOutletCost": paid_for_ability(engine.sorcery_outlet_cost),
        "sorceryOutletDraw": engine.sorcery_outlet_draws, "untapStepActivations": engine.untap_step_activations,
        "entryEggNames": {names[each.card]: each.eggs for each in engine.entry_eggs}}


def haste_as_set_up(names: list[str], sources: HasteSources | None) -> dict | None:
    return sources and {
        "printedHasteNames": {names[card] for card in sources.printed},
        "entryGatedNames": {names[card] for card in sources.entering}, "staticNames": set(),
        "staticPairs": [tuple(names[card] for card in pair) for pair in sources.pairs]}


def modifiers_as_set_up(names: list[str], modifiers: CombatModifiers | None) -> dict | None:
    return modifiers and {
        **engine_keys(names, modifiers, COMBAT_CARDS, COMBAT_CARD), "exertCombatNames": set(),
        "maxCombatPhases": modifiers.most_phases, "powerGateThreshold": modifiers.gate_power,
        "paidCombatCost": paid_for_ability(modifiers.paid_combat_cost)}


def triggers_as_set_up(names: list[str], triggers: EntryTriggers | None) -> dict:
    """The two tables of the exporter's module, of which a deck without such a card has nothing."""
    return {
        "CREATURE_ENTRY_TRIGGERS": {names[each.card]: {"counters": each.counters, "draws": each.draws}
                                    for each in (triggers.cards if triggers else ())},
        "ENTRY_TRIGGER_DOUBLER": names[-1] + "'" if triggers is None or triggers.doubler is None
        else names[triggers.doubler]}


def set_up_of(tables: Tables) -> dict:
    """A set-up whose tables these are, once they hold ``together``. A reducer's
    filter is not theirs to say: any stands there."""
    names = [card.name for card in tables.cards]

    def flagged(field: str) -> frozenset[str]:
        return frozenset(card.name for card in tables.cards if getattr(card, field))
    profiles = {card.name: profile_of(card) for card in tables.cards}
    add_to_profiles(profiles, names, tables)
    context = said_alone(CONTEXT) | {
        "profiles": profiles, "mulliganProfiles": profiles, "manaDeclaration": None, "handOnlyPieces": frozenset(),
        "mulliganLands": frozenset(names[card] for card in tables.mulligan_lands),
        "mulliganSourceLands": frozenset(names[card] for card in tables.mulligan_source_lands),
        "mulliganSources": flagged("mulligan_source"),
        "topTutors": {names[each.card]: frozenset(names[card] for card in each.finds) for each in tables.top_tutors},
        "comboLines": [combo_line_of(names, line) for line in tables.combo_lines],
        "copyEngine": {"mode": "per_other_creature"} if tables.copy_engine else None,
        "hatchEngine": hatch_engine_as_set_up(names, tables.hatch_engine),
        "hasteSources": haste_as_set_up(names, tables.haste_sources),
        "combatModifiers": modifiers_as_set_up(names, tables.combat_modifiers),
        "commanderName": names[tables.commander], "commanderColors": list(tables.commander_colours),
        "mulliganKeep": set(flagged("mulligan_keep")), "reservedPieces": flagged("reserved"),
        "lineMembers": flagged("line_member"), "earlyCasts": flagged("early"),
        "assemblyLines": [said_alone(LINE) | {
            "slots": [said_alone(SLOT) | {"members": [names[card] for card in slot]} for slot in line.slots],
            "fetches": [[said_alone(FETCH) | {
                "card": names[fetch.tutor], "member": names[fetch.member], "cost": paid(fetch.cost),
                "use": use_of(fetch.cost)} for fetch in tutors] for tutors in line.fetches or [[]] * len(line.slots)]}
            for line in tables.assembly_lines],
        "spellCostReducers": {
            "reducers": {**{names[each.card]: {"amount": each.generic, "spells": "x"} for each in tables.reducers},
                         **{names[card]: {"amount": amount, "self": True} for amount, field in (
                             ("convoke", "convoke"), ("greatestPower", "greatest_power"))
                            for card in getattr(tables, field)}},
            "allCreatureTypes": tuple(names[card] for card in tables.every_type_cards)}}
    return {"decklist": [names[card] for card in tables.decklist], "context": context,
            "meaningful_threshold": tables.meaningful_pressure, "the mana engine": engine_values(),
            "the exporter": module_values() | triggers_as_set_up(names, tables.entry_triggers) | {
                "NUM_TURNS": tables.turns, "GOLDFISH_LETHAL_DAMAGE_PROXY": tables.lethal_damage}}


def places(tables: Tables) -> Iterator[tuple[tuple, int]]:
    """Every number of a card, with the path to it."""
    yield ("commander",), tables.commander
    for field in ("decklist", "convoke", "every_type_cards", "mulligan_lands", "mulligan_source_lands", "reserves",
                  "greatest_power"):
        yield from (((field, index), card) for index, card in enumerate(getattr(tables, field)))
    for number, line in enumerate(tables.assembly_lines):
        yield from ((("assembly_lines", number, "slots", place, index), card) for place, slot in enumerate(line.slots)
                    for index, card in enumerate(slot))
        yield from ((("assembly_lines", number, "fetches", place, index, field), getattr(fetch, field))
                    for place, tutors in enumerate(line.fetches) for index, fetch in enumerate(tutors)
                    for field in ("tutor", "member"))
    for number, line in enumerate(tables.combo_lines):
        path = ("combo_lines", number)
        for field in ("ready", "haste_static"):
            yield from (((*path, field, index), card) for index, card in enumerate(getattr(line, field)))
        yield from (((*path, field, index, "card"), each.card) for field in ("haste_equip", "haste_instants")
                    for index, each in enumerate(getattr(line, field)))
        for place, piece in enumerate(line.pieces):
            yield (*path, "pieces", place, "card"), piece.card
            yield from (((*path, "pieces", place, "supplies", index, "card"), supply.card)
                        for index, supply in enumerate(piece.supplies))
    yield from (((field, index, "card"), each.card) for field in (
        "mana_on_cast", "limited_mana", "top_tutors", "cracks", "gods", "symbols")
                for index, each in enumerate(getattr(tables, field)))
    yield from (((field, number, cards, index), card) for field, cards in (
        ("limited_mana", "spells"), ("top_tutors", "finds")) for number, each in enumerate(getattr(tables, field))
                for index, card in enumerate(getattr(each, cards)))
    if tables.entry_triggers:
        yield from ((("entry_triggers", "cards", index, "card"), each.card)
                    for index, each in enumerate(tables.entry_triggers.cards))
        yield from one_place(("entry_triggers", "doubler"), tables.entry_triggers.doubler)
    if sources := tables.haste_sources:
        for field in ("printed", "entering"):
            yield from ((("haste_sources", field, index), card) for index, card in enumerate(getattr(sources, field)))
        yield from ((("haste_sources", "pairs", index, place), card) for index, pair in enumerate(sources.pairs)
                    for place, card in enumerate(pair))
    for name, cards, card in (("hatch_engine", ("creatures", *HATCH_CARDS), HATCH_CARD),
                              ("combat_modifiers", COMBAT_CARDS, COMBAT_CARD)):
        if engine := getattr(tables, name):
            yield from (((name, field, index), each) for field in cards
                        for index, each in enumerate(getattr(engine, field)))
            for field in card:
                yield from one_place((name, field), getattr(engine, field))
    if tables.hatch_engine:
        yield from ((("hatch_engine", "entry_eggs", index, "card"), maker.card)
                    for index, maker in enumerate(tables.hatch_engine.entry_eggs))
    if engine := tables.copy_engine:
        for field in ("spells", "copied", "creatures"):
            yield from ((("copy_engine", field, index), card) for index, card in enumerate(getattr(engine, field)))
        yield from ((("copy_engine", "makers", index, "card"), maker.card)
                    for index, maker in enumerate(engine.makers))
    for number, reducer in enumerate(tables.reducers):
        yield ("reducers", number, "card"), reducer.card
        for field in ("matches", "matches_every_type"):
            yield from ((("reducers", number, field, index), card)
                        for index, card in enumerate(getattr(reducer, field)))


def one_place(path: tuple, card: int | None) -> Iterator[tuple[tuple, int]]:
    if card is not None:
        yield path, card


def together(tables: Tables) -> None:
    """The rules between the parts of tables that a reader relies on, each refused
    by its own words. No sum that a game makes of the tables' numbers can pass
    ``MOST``, nor what it counts of their cards and mana: a cost's total, and what
    ``most`` holds below, each at the most that any order of the deck can give.
    Each card of the deck attacks at most once in each combat of a turn (``strongest``);
    the pressure counts each at most once; and each copy of a reducer takes its mana off
    a spell."""
    names = [card.name for card in tables.cards]
    if len(names) > MOST_CARDS:
        raise refused(len(names), f"{MOST_CARDS} different cards or fewer", "cards")
    if names != sorted(set(names)):
        raise refused(names, "in name order, each once", "cards")
    for path, card in places(tables):
        if card >= len(names):
            raise refused(card, f"a place in {len(names)} cards", *path)
    for number, card in enumerate(tables.cards):
        if (card.is_land or card.library_land) and card.entry is None:
            raise refused(None, f"how a land enters: {card.name}", "cards", number, "entry")
        if (total := sum(astuple(card.cost))) > MOST:
            raise refused(total, f"a cost of {MOST} mana or less: {card.name}", "cards", number, "cost")
        if card.mulligan_source and (card.is_land or not card.is_permanent):
            raise refused(True, f"False, of a land or of a card that is no permanent: {card.name}", "cards", number,
                          "mulligan_source")
    for index, card in enumerate(tables.mulligan_lands):
        if not tables.cards[card].is_land:
            raise refused(card, "a card that is played as a land", "mulligan_lands", index)
    for index, card in enumerate(tables.mulligan_source_lands):
        if card not in tables.mulligan_lands:
            raise refused(card, "one of mulligan_lands", "mulligan_source_lands", index)
    for index, tutor in enumerate(tables.top_tutors):
        if tables.cards[tutor.card].is_permanent or tables.cards[tutor.card].is_land:
            raise refused(tutor.card, "a card that is used up as it is cast", "top_tutors", index, "card")
    reducing = set()
    for number, reducer in enumerate(tables.reducers):
        if reducer.card in reducing:
            raise refused(reducer.card, "a card with one reducer", "reducers", number, "card")
        reducing.add(reducer.card)
        if lost := sorted({*reducer.matches} - {*reducer.matches_every_type}):
            raise refused(reducer.matches_every_type, f"all that it matches anyway, {lost} among them",
                          "reducers", number, "matches_every_type")
    for field in ("convoke", "greatest_power"):
        for index, card in enumerate(getattr(tables, field)):
            if card in reducing:
                raise refused(card, "a card with no reducer", field, index)
        reducing |= {*getattr(tables, field)}
    # Each engine says what a card's type line has.
    if tables.copy_engine and tables.hatch_engine and (
            tables.hatch_engine.creatures != tables.copy_engine.creatures):
        raise refused(tables.hatch_engine.creatures, "the creatures of the copy engine", "hatch_engine", "creatures")
    copies = Counter([*tables.decklist, tables.commander])
    deck = [tables.cards[number] for number in copies.elements()]
    most = (
        ("cards", f"the deck's damage over {tables.turns} turns", tables.turns * strongest(tables, deck, copies)),
        ("cards", "its pressure", sum(card.impact for card in deck)),
        # Every card is cast at most once a turn, and each casting adds the mana of all that were cast before.
        ("cards", "the mana that the deck makes at once", sum(len(card.makes) for card in deck) + len(deck) * sum(
            len(each.makes) * copies[each.card] for each in tables.mana_on_cast)),
        ("cards", "a card's mana with the lands that it finds",    # what the order of two mana sources reads
         max(len(card.makes) + (card.search.to_battlefield if card.search else 0) for card in deck)),
        ("reducers", "the mana that the deck's reducers take off a spell",
         sum(reducer.generic * copies[reducer.card] for reducer in tables.reducers)),
        ("turns", "the last turn, with what is added to it for a card's first attack or mana",
         tables.turns + max(NO_ATTACK, *(card.mana_delay for card in deck))),
        ("combo_lines", "a card with all that a line can cost", dearest(tables)),
        ("copy_engine", "the creatures that a spell is copied for", most_copies(tables.copy_engine, copies)),
        ("hatch_engine", "the cards that its Eggs could hatch", most_eggs(tables, copies)),
        # By itself: a game works it out where no Egg can be made too.
        ("hatch_engine", "the tokens that its token doublers make of one",
         2 ** len(tables.hatch_engine.token_doublers) if tables.hatch_engine else 1))
    for field, said, total in most:
        if total > MOST:
            raise refused(total, f"{MOST} or less: {said}", field)


def strongest(tables: Tables, deck: list[Card], copies: Counter[int]) -> int:
    """No less than the damage of any turn: every card in every combat, with a counter of each
    trigger, twice, for its own entry."""
    triggers = tables.entry_triggers.cards if tables.entry_triggers else ()
    raised = 2 * sum(each.counters * copies[each.card] for each in triggers)
    damage = sum(card.combat + raised for card in deck)
    if modifiers := tables.combat_modifiers:
        phases = max(1, modifiers.most_phases)
        damage *= phases * 2 ** (bool(modifiers.largest_doublers) + bool(modifiers.double_strikes)
                                 + bool(modifiers.team_doublers) * min(phases, 64))
    return damage


def most_eggs(tables: Tables, copies: Counter[int]) -> int:
    """No less than what the Eggs of a whole game hatch: those of the activations, of each land drop and of each
    maker as it enters, twice, each with every doubler out."""
    engine = tables.hatch_engine
    if engine is None:
        return 0
    a_turn = engine.most_activations + engine.untap_step_activations + len(engine.landfall_eggs)
    entering = 2 * sum(maker.eggs * copies[maker.card] for maker in engine.entry_eggs)
    eggs = (tables.turns * a_turn + entering) * 2 ** len(engine.token_doublers)
    return max(eggs, engine.most_hatches) * (1 + len(engine.extra_hatches))


def dearest(tables: Tables) -> int:
    """The most mana that is asked for at once: a spell or an ability, with a line and the abilities that it is to keep
    payable."""
    def total(costs: Iterable[Cost]) -> int:
        return max((sum(astuple(cost)) for cost in costs), default=0)
    lines = [sum(total([piece.cost]) + total(supply.cost for supply in piece.supplies) for piece in line.pieces)
             + len(line.ready) * total(each.cost for each in (*line.haste_equip, *line.haste_instants))
             for line in tables.combo_lines]
    lines += [sum(total(fetch.cost for fetch in tutors) for tutors in line.fetches) for line in tables.assembly_lines]
    abilities = [tables.combat_modifiers.paid_combat_cost] if tables.combat_modifiers else []
    if engine := tables.hatch_engine:
        abilities += [engine.activation_cost, engine.sorcery_outlet_cost]
    return total([*(card.cost for card in tables.cards), *abilities]) + max(lines, default=0) + sum(
        total([cost]) for cost in abilities)


def most_copies(engine: CopyEngine | None, copies: Counter[int]) -> int:
    """No fewer creatures, tokens among them, than any order of the deck can give: each
    spell makes its tokens once more for each creature that is there."""
    tokens = {maker.card: maker.tokens for maker in engine.makers} if engine else {}
    once = sum(copies[card] * count for card, count in tokens.items() if card not in engine.copied)
    most = 1 + copies.total() + once
    for card in engine.copied if engine else ():
        for _ in range(copies[card]):
            most += most * tokens.get(card, 0)
            if most > MOST:
                return most
    return most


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


# --- What is sent ---


def on_the_wire(tables: Tables) -> dict:
    """``tables`` as they are written, without the fields that say nothing."""
    def said(value):
        if isinstance(value, list):
            return list(map(said, value))
        if not is_dataclass(value):
            return value
        silent = left_out(type(value))
        return {field: said(each) for field, each in vars(value).items() if each or field not in silent}
    return said(tables)
