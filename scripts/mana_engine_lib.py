"""The mana simulation's shared engine (anvil-chorus, broodfire-hatchery,
chain-ignition, creeping-corruption, eternal-agony, eternal-harvest,
exponential-growth, gathering-shadow, hidden-legion, hoard-and-bleed,
perpetual-bloom, scorched-orbit, stampede-acres, the-white-forge,
tidal-legion, verdant-tide, witherbloom-the-balancer and
zada-hedron-grinder).

A deck module declares its facts as a ``ManaDeck`` and binds a ``ManaEngine``
to it. The engine owns the turn, the payment, the mulligan and the
statistics, and names no card. ``Simulation``, which it is built on, is what
does not turn on how a turn is played: titan-convergence, which plays turns of
its own, builds its module's class on it and declares its facts as an
``OwnTurns``; another deck takes that way with the owner's yes alone. The
hand-read mana table (tests/fixtures/goldfish_mana.json) checks a deck's
declaration from outside: nothing here or in a deck module may read it.
"""

import argparse
import json
import multiprocessing
import os
import random
import re
import statistics
from abc import ABC, abstractmethod
from collections import Counter
from collections.abc import Iterable, Mapping
from copy import copy
from dataclasses import dataclass, field, fields
from enum import Enum
from functools import lru_cache, reduce
from itertools import product
from operator import or_
from pathlib import Path
from types import MappingProxyType
from typing import NamedTuple, Protocol, runtime_checkable

PROJECT_ROOT = Path(__file__).resolve().parent.parent
NUM_GAMES = 100_000
NUM_TURNS = 10
MAX_MULLIGANS = 2          # the first is free, the second bottoms one card
LEAST_SOURCES = 2          # a kept hand's mana sources that it can cast, its lands among them (should_mulligan)
LEAST_LANDS = 1            # those of them that are lands
MOST_LANDS = 5             # a kept hand's cards that are lands on their front face
EARLY_LANDS = 2            # the early lands of a choice (ScarcestColour) are looked for with at most these out


def goes_back(lands: int, front_lands: int, castable) -> bool:
    """Whether a first or second hand of seven is mulliganed, in every deck's
    mana simulation and goldfish; ``Simulation.should_mulligan`` states the rule and its decisions.
    ``lands``: the hand's lands that are mana sources; ``front_lands``: its
    cards that are lands on their front face; ``castable()``: how many other
    mana sources the hand can cast, asked for only where it decides."""
    if lands < LEAST_LANDS or front_lands > MOST_LANDS:
        return True
    return lands < LEAST_SOURCES and lands + castable() < LEAST_SOURCES


def is_source(land: "Land | Fetch | NeverPlayed") -> bool:
    """Whether a mulligan counts a declared land as a mana source, in either
    simulator (``Simulation.should_mulligan``). Not one that never makes mana;
    a fetch land, which makes none itself, stands for the land it finds. Nor
    one that makes none of its own beside one other land, whichever that is: it
    has us sacrifice two lands or more as it enters (``gives_up``), or its mana
    for each land of a type is less two or more (``PerType``)."""
    needs_two_others = (land.gives_up >= LEAST_SOURCES
                        or isinstance(land.makes, PerType) and land.makes.less >= LEAST_SOURCES)
    return not needs_two_others and bool(land.makes or land.richer or isinstance(land, Fetch))


# --- The deck declaration ---

# Two notations, each a text of words. Mana: one word a mana, holding the
# colours it may be, or "C": "C C" is two colourless mana, "RG" one mana, red
# or green. Land types: "Mountain Plains"; a basic land has the type "Basic"
# too. Where a rule or a search names several types, any one of them will do.
# A kind of card is one word of its type line's front half ("Dragon"); a card
# with changeling is of every kind, "Changeling" itself among them, but for the
# words before the dash (CARD_TYPES): it is a "Creature" when its line says so.
CARD_TYPES = frozenset({"Basic", "Legendary", "Snow", "World", "Artifact", "Battle", "Creature", "Enchantment",
                        "Instant", "Kindred", "Land", "Planeswalker", "Sorcery"})


@dataclass(frozen=True)
class Untapped:
    """Enters untapped."""


@dataclass(frozen=True)
class Tapped:
    """Enters tapped."""


@dataclass(frozen=True)
class NeedsLand:
    """Enters tapped unless ``count`` lands of ``types`` are on the
    battlefield. The same condition says when a land's ``richer`` mana is
    there."""
    types: str
    count: int = 1


@dataclass(frozen=True)
class NeedsOtherLands:
    """Enters tapped while fewer than ``count`` other lands are out."""
    count: int


@dataclass(frozen=True)
class AtMostOtherLands:
    """Enters tapped while more than ``count`` other lands are out."""
    count: int


@dataclass(frozen=True)
class FromTurn:
    """Enters tapped before turn ``turn``."""
    turn: int


@dataclass(frozen=True)
class NeedsCommander:
    """Enters tapped unless the commander is out, in a deck that casts it. The
    same condition says when a rock makes its mana (``Rock.needs``)."""


@dataclass(frozen=True)
class NeedsInHand:
    """Enters tapped unless a land of ``types`` is in the hand."""
    types: str


Entry = Untapped | Tapped | NeedsLand | NeedsOtherLands | AtMostOtherLands | FromTurn | NeedsCommander | NeedsInHand


@dataclass(frozen=True)
class NeedsOtherMana:
    """A condition of a land's ``richer`` mana: another permanent, out and
    untapped as the turn's cards begin to be cast, makes a mana that ``makes``
    writes: "UR", one that may be blue or red; "UR C", one of those or a
    colourless one. A land that itself waits for other mana does not count."""
    makes: str


@dataclass(frozen=True)
class NeedsArtifact:
    """A condition of a land's ``richer`` mana: an artifact is out, tapped or
    not, a land that is one included. Any card on the battlefield counts by its
    type line; the commander and the payoffs cast are counted for no type."""


@dataclass(frozen=True)
class EnteredOrLand:
    """A condition of a land's ``richer`` mana: the land entered this turn, or
    a land of ``types`` is out ("Activate only if this land entered this turn
    or if you control a basic land"). A land in the hand or the library is read
    as entering, so there the condition holds; but a fetch land's or a search's
    ``ScarcestColour`` reads a land in the library as what it is declared to
    make."""
    types: str


@dataclass(frozen=True)
class Copies:
    """In place of the mana a land makes: one mana of any type the other lands
    out could produce, tapped or not, a colour where there is one; nothing
    when there is none. What a land could produce holds its ``richer`` mana,
    whether or not its condition is met (CR 106.7), and what it declares it
    ``could``. Lands that copy have no type to copy."""


@dataclass(frozen=True)
class PerType:
    """In place of the mana a land makes: the one mana ``makes`` for each land
    out of one of ``types``, tapped or not, itself among them where it is one,
    less ``less`` of them and never below nothing ("{2}, {T}: Add {B} for each
    Swamp you control": two less, its {2} taken out of its own mana). Beside a
    land that ``grants`` a colour and with nothing to make so, it makes the one
    mana that its type brings. A land that comes out later in a turn is counted
    from the next. No land of the deck copies it (``Copies``)."""
    makes: str
    types: str
    less: int = 0


@dataclass(frozen=True)
class OnlyFor:
    """Other mana the one mana of a card may be, spent on one spell alone
    ("Spend this mana only to cast ..."). ``makes``: its colours, one word, one
    or more of them not in the card's own. ``kind``: the words the front half
    of a spell's type line holds, all of them ("Phyrexian Creature"); a card
    with changeling is of every creature type and of no card type its line does
    not name. The commander is read the same way (``ManaDeck.commander``). For
    such a spell the mana is of any of these colours or the card's own (no cost
    read here asks for {C}); for any other spell, and for an ability, it is
    what the card ``makes``.
    ``counted``: whether the colour figures, the land drop, a fetch land and a
    search count it as the first or as the second. Its place in a payment is
    one for every deck (``pay``)."""
    makes: str
    kind: str
    counted: bool = False


class Category(Enum):
    """Where the published composition counts a card: a key of what
    ``Simulation.classify_cards`` returns."""
    LANDS = "lands"
    ROCKS = "rocks"
    SPELLS = "spells"


@dataclass(frozen=True)
class Land:
    """A land as a ``ManaDeck`` declares it and the engine plays it, its limits
    included. An ``OwnTurns`` states ``makes`` (any number of {C}, or none),
    ``entry`` and ``gives_up`` alone, and its deck's turns say what they do.

    ``makes``: the one mana it taps for, or two or three, each a word:
    "{T}: Add {G}{U}" is "G U", and "Add three mana of any one color" is
    "W W W" in a deck of that colour alone; for a deck of more colours there is
    no form that keeps them of one. A land of two mana or three has no
    ``richer``, ``back`` or ``only_for`` and is no ``creature``, and no land of
    its deck ``grants`` a type, which would have it make one mana of the colour
    granted.
    ``rank``: what the deck adds to its place in the land drop, which is 2 for
    each colour it makes and 10 when it would enter untapped; the highest is
    played. ``types``: the land types a rule or a search can name.
    ``castable``: a spell // land card that counts as a castable spell too
    while it is in the hand, at its front half's cost; it is played as the
    land alone. ``published``: where the
    composition counts it, among the lands or, a spell // land card, among the
    spells; a game does not read it.

    ``richer``: the one mana it taps for in place of ``makes`` while a
    condition holds: every colour of ``makes`` and more, {C} being below any
    colour, and no mana (``makes`` "", allowed here alone) below {C}.
    ``placed_as``: the one mana it counts as, whatever it makes, where
    its place in the land drop is read and where a search or a fetch land
    counts colours or picks a land; by default what it makes then. ``could``:
    the colours it could produce, for a land that copies, beside those of the
    mana declared.
    ``grants``: a land type, and the colour of the mana that type brings. While
    the land is out, every land on the battlefield, itself among them, has the
    type too and its one mana may be of that colour too; a land that makes only
    colourless mana makes that colour alone, since no cost read here asks for
    {C}. A card in the hand or the library has its declared types, and the
    place of the granting land in the land drop does not count what it would
    bring the others.
    ``only_for``: what its mana may be besides, for spells of a kind; a land
    that copies takes those colours free of the restriction.
    ``back``: the one mana of the other face of a land // land card, played as
    one of them for the game: the one that makes the more colours that no land
    out makes then, the front (``makes``) among equals. What the rocks and the
    creatures out make is not counted. In the hand it counts as a land of the
    colours of both. It has no type a search could name, and no other mana of
    its own. A deck declares no land that copies beside it, and a second copy in
    the decklist stops the run, since the engine keeps one face for the card.
    ``creature``: a land that is a creature too. It makes no mana the turn it
    enters, which is no entering tapped: like any land it enters by its own
    rule, or tapped where the fetch land (``untapped_from``) or the search
    (``Goes.TAPPED``) that finds it says so. Wherever lands are counted it
    counts at once. Refused, since no deck has such a land: beside ``richer``,
    copied, counted or more than one mana, ``placed_as`` or ``back``, and in a
    deck with a count of creatures or of cards of a kind, since these counts
    read no land (``counts_without_lands``).
    ``placed_ungranted``: its place in the land drop does not count the colour
    a land out ``grants`` it. ``placed_as`` could not say so: a search and a
    fetch land would not count that colour either, and here they do for this
    land out, and in the library where they have no ``choice``.
    ``turns``: on which of its turns it leaves by itself, the one it comes out
    on the first: 3 for a Saga of three chapters ("Sacrifice after III."). By
    default it stays. As that turn begins it is tapped beside the lands out (a
    Saga, while its last chapter waits to resolve), and gone before the land
    drop: its mana is there for that turn's casts, and nothing counts the land
    from then on. It makes mana on each turn until then too, but for the first
    where it enters tapped or is a creature. Lands that leave on
    one turn are all tapped before one goes. What the lands that stay make on
    that turn is read once it is gone, less where that turns on it: a floor for
    those already out, which could be tapped while it is there.
    ``stands_as``: the land types it has besides ``types`` while it is out (a
    fetch land that is kept, for the lands it could find), where a condition
    (``NeedsLand``, ``EnteredOrLand``), a ``PerType``, an ``AddsToLands`` or a
    ``LandAura`` asks for them of the lands out. A search, a fetch land and
    ``NeedsInHand``, which read cards of the library or the hand, see ``types``
    alone.
    ``gives_up``: how many other lands it has us sacrifice as it enters. It
    stays in the hand while fewer are out. Each is tapped for its mana first,
    which is there for that turn alone. The lands of the least mana go first,
    what other cards add to a tap not counted, then by name. Refused in a deck
    where what a land makes turns on the other cards out: one that copies,
    ``grants`` a type, makes a mana for each land of a type or has ``richer``
    mana. The turn's lands are read once those given up are gone, which would
    count too few. It has no ``types``, by which a search could put it out, and
    no ``back``.
    ``given_up_as``: the number of mana it counts as in that order, by default
    what it makes; for a land that is still out at a later land drop."""
    makes: str | Copies | PerType
    rank: int
    entry: Entry = Untapped()
    types: str = ""
    castable: bool = False
    published: Category = Category.LANDS
    richer: tuple[str, NeedsLand | NeedsOtherMana | NeedsArtifact | EnteredOrLand] | None = None
    placed_as: str | None = None
    could: str = ""
    grants: tuple[str, str] | None = None
    only_for: OnlyFor | None = None
    back: str = ""
    creature: bool = False
    placed_ungranted: bool = False
    turns: int | None = None
    stands_as: str = ""
    gives_up: int = 0
    given_up_as: int | None = None


@dataclass(frozen=True)
class NeverPlayed:
    """A card with a land face that the deck never plays, as a land or as a
    spell: it stays in the hand, where it counts as no land (for a mulligan,
    for the card a paid one bottoms, in the kept hand's count of lands) and as
    no castable spell, and no search or fetch land finds it. The composition
    counts it among the lands."""
    # What a Land says, none of it read in a game.
    makes, rank, entry, types, castable, published, creature = "", 0, Untapped(), "", False, Category.LANDS, False
    richer, placed_as, could, grants, only_for, back, placed_ungranted = None, None, "", None, None, "", False
    turns, stands_as, gives_up, given_up_as = None, "", 0, None


@dataclass(frozen=True)
class ScarcestColour:
    """Which land a fetch land or a land search finds: one for the deck's
    colour that the lands and rocks out make the least mana of, the first in
    the order WUBRG among equals. While at most EARLY_LANDS lands are out, the
    first of the lands ``early`` that is in the library and makes it; else the
    basic land that makes it; else the land it can find nearest to the
    library's bottom. A land in the library makes what it is declared to
    (``makes``, or what it is ``placed_as``), whatever a land out ``grants``
    and whatever condition of its ``richer`` mana holds, ``EnteredOrLand``'s
    too.
    ``rocks``: whether the rocks are counted, or the lands alone."""
    early: tuple[str, ...]
    rocks: bool = True


@dataclass(frozen=True)
class MissingColours:
    """Which land a fetch land or a land search finds: the one of the most
    colours that no land out makes, then of the most colours, then the nearest
    to the library's bottom. What the rocks and creatures out make is not
    counted, nor the colour that a land out ``grants`` for the land in the
    library, and how the land would enter decides nothing.
    ``untapped``: but for that: before all this, one that would enter untapped
    before one that would not; for a search that puts each land out by its own
    entry rule (``Goes.BATTLEFIELD``). ``by_name``: among equals the last by
    name, wherever it lies."""
    untapped: bool = False
    by_name: bool = False


@dataclass(frozen=True)
class Fetch:
    """A land sacrificed as it is played for a land of the types ``finds``
    out of the library, which is the turn's land drop: tapped by its own entry
    rule, or while fewer than ``untapped_from`` lands are out, itself among
    them. ``rank``: as a Land's; its place is an untapped land's of no
    colour. ``choice``: which of those lands; by default the one ``Game.find``
    takes, colours first."""
    finds: str
    rank: int
    untapped_from: int = 1
    choice: ScarcestColour | MissingColours | None = None
    # Itself it makes nothing, enters untapped, has no type and is no spell and no creature.
    makes, entry, types, castable, published, creature = "", Untapped(), "", False, Category.LANDS, False
    richer, placed_as, could, grants, only_for, back, placed_ungranted = None, None, "", None, None, "", False
    turns, stands_as, gives_up, given_up_as = None, "", 0, None


@dataclass(frozen=True)
class Rock:
    """An artifact that makes ``makes`` from the moment it is paid for.
    ``needs``: while that condition holds only. ``once``: at that moment only,
    used up. ``tapped``: enters tapped, so from the turn after it is paid for.
    ``published``: where the composition counts it, among the rocks or the
    spells; a game does not read it."""
    cost: str
    makes: str
    needs: NeedsCommander | None = None
    once: bool = False
    published: Category = Category.ROCKS
    tapped: bool = False


@dataclass(frozen=True)
class Signet(Rock):
    """A rock whose ability takes a mana: "{1}, {T}: Add {B}{R}" is
    ``makes`` "BR", its two colours. On the turn it is cast, one mana that its
    cost left pays the {1} and becomes one of each; with none left it adds
    nothing. The mana that pays is the one generic takes (``pay``), but where
    that is of one of the two colours and mana of the other alone is left too,
    either may pay, so both stay and a mana of either colour comes beside them.
    On every later turn it is read as one mana of either colour, whatever is
    left to pay for it (a stand-in). It is never ``once``, ``tapped`` or with
    ``needs``."""


@dataclass(frozen=True)
class AddsToTaps(Rock):
    """An artifact that makes no mana itself: "Whenever you tap a permanent for
    {C}, add an additional {C}" is ``makes`` "C", one more for each permanent
    tapped for {C}, however many of it the tap makes. It adds to what is tapped
    on the turns after the one it is cast on and to a card out after it that
    turn, not to what was out before it and is still untapped (a floor).
    ``makes`` is "C" and it is never ``once``, ``tapped`` or with ``needs``.
    It adds nothing to what an Aura adds to a tap (``LandAura``) or a creature
    makes without one (``grows``). Refused where what a card is tapped for, {C}
    or a colour, would be a choice: in a deck with a land that copies or
    ``grants`` a type, or with ``richer`` or ``only_for`` mana; and with
    ``spent_on`` mana, to which a {C} for any spell would be added. Refused too
    beside a rock that makes {C} once the commander is out (``needs``): cast
    before this card and tapped after it on the same turn, it would make one
    more."""


@dataclass(frozen=True, kw_only=True)
class ManaCreature:
    """What a creature that makes mana, or an Aura that does (``LandAura``), is
    counted as, whatever it makes, each fact as a Rock's or a Land's of that
    name. ``castable``: whether it counts as a castable spell while it is in
    the hand. ``published``: where the composition counts it, among the rocks
    or the spells; a game does not read it."""
    castable: bool = True
    published: Category = Category.SPELLS


@dataclass(frozen=True)
class Creature(ManaCreature):
    """A creature that makes ``makes`` from the turn after it is cast; with
    ``per``, a kind, once for each card of that kind out as the turn starts,
    itself and its other copies among them if they are of it (no land is
    counted).
    ``one_colour``: all its mana of a turn is of one of the colours ``makes``
    names, chosen as it is spent ("X mana of any one color"); a card in one
    copy, and in a deck one card at most whose mana is for any spell.
    ``only_for``: as a Land's, for a creature of one mana.
    ``grows``: it makes ``makes`` once on the turn after it is cast, twice on
    the next, and so on ("At the beginning of your first main phase, put a
    +1/+1 counter on it, then add {G} for each counter on it"), and is not
    tapped for it (``AddsToTaps``); not beside ``per``.
    ``spent_on``: all its mana pays for the spells of a kind alone ("Spend this
    mana only to cast creature spells"), the kind written and read as an
    OnlyFor's, the commander's too. It pays for no other spell; the turn's
    total and its colours count it in full. Its place in a payment is an
    OnlyFor's. No land of the deck waits for other mana (``NeedsOtherMana``)
    and no rock is a Signet: that mana pays for no ability."""
    makes: str
    per: str = ""
    one_colour: bool = False
    only_for: OnlyFor | None = None
    grows: bool = False
    spent_on: str = ""


@dataclass(frozen=True)
class CreatureColours(ManaCreature):
    """A creature that makes, from the turn after it is cast, one mana of each
    colour among the creature cards out as the turn starts, in the order
    WUBRG."""


@dataclass(frozen=True)
class AddsToLands(ManaCreature):
    """A creature that adds ``makes``, whatever the land makes, each time a
    land of one of ``types``, a type it is granted among them, is tapped for
    mana ("Whenever you tap a Swamp for mana, add an additional {B}"): once for
    each such land that is untapped and makes mana as the turn's cards begin to
    be cast, from the turn after the creature is cast. Each such creature out,
    a second copy too, adds its own. A land that a search puts out later that
    turn gets nothing (a floor)."""
    makes: str
    types: str


@dataclass(frozen=True)
class LandAura(ManaCreature):
    """An Aura cast on a land out of one of ``enchants``, that adds ``makes``,
    whatever the land makes, each time that land is tapped for mana ("Enchant
    Forest ... its controller adds an additional one mana of the chosen
    color"). Declared among the creatures and cast as one, it is none: it
    counts for no kind but those of its type line and no colour. Its mana comes
    from the turn after it is cast (on that turn the land may be the one that
    paid for it: a floor); which land it enchants decides nothing, each being
    untapped by then and none leaving. The tap is the land's and for the land's
    own mana: a {C} that the Aura adds is no tap for {C} (``AddsToTaps``).
    While no such land is out, tapped or not, it stays in the hand, where it is
    a castable spell by its cost alone (reads high) unless it is not
    ``castable``. Refused where a land it may enchant makes no mana of its own,
    leaves (``turns``) or waits for other mana (``NeedsOtherMana``), which the
    mana of the Aura on that land is not, and in a deck where a land gives up
    others: the Aura would go with the land."""
    makes: str
    enchants: str


@dataclass(frozen=True)
class LessPerCreature:
    """What comes off the commander's cost for the creatures out, read at each
    payment: ``off`` for each card of ``counted``, mana creatures of the deck,
    from the moment it is paid for, and for each creature the deck is assumed
    to have besides. ``assumed``: how many those are on turns 1, 2, ..., the
    last number standing for every later turn; they cost no mana, make none and
    are counted nowhere else. A number may be lower than the one before it:
    each is how many are out that turn, and creatures die. Empty, where
    ``counted`` names a card, is none on any turn. A creature that is not in
    ``counted`` comes off only as one of the assumed."""
    off: str
    counted: tuple[str, ...]
    assumed: tuple[int, ...] = ()


class Goes(Enum):
    """Where a land a search finds goes."""
    TAPPED = "onto the battlefield tapped"
    BATTLEFIELD = "onto the battlefield, by its own entry rule"
    HAND = "to the hand; the turn's land drop when none was made"
    WAIT = "to the hand, not played this turn"


@dataclass(frozen=True)
class LandSearch:
    """A card, cast while the library holds a land of the types ``finds``,
    that takes one out for each entry of ``goes``, in order. ``choice``: which
    of those lands, each with the lands out by then; by default the one
    ``Game.find`` takes."""
    finds: str
    goes: tuple[Goes, ...]
    choice: ScarcestColour | MissingColours | None = None


@dataclass(frozen=True)
class Rules:
    """How the simulation plays where the decks' modules differ: a choice,
    not a fact of a card. No default: each deck states each."""
    searches_a_turn: int | None     # land searches cast a turn, at most; None: no limit
    searches_are_spells: bool   # a land search in the hand counts as a castable spell


class Figure(Enum):
    """A figure of a deck's record beyond those every deck reports."""
    KIND_OUT = "the cards of the deployed kind out at the end of the turn"
    COMMANDER_NOW = "the games in which that turn pays for the commander"
    COMMANDER_AND_KIND = "the games in which a point of the turn pays for it with a card of the deployed kind out"
    CREATURE_ON_TOP = "the games in which the library's top card at the end of the turn is a creature by its front half"


@dataclass(frozen=True)
class PayoffsCast:
    """A figure with a number: the games in which ``least`` or more of the
    deck's payoffs have been cast by the end of the turn."""
    least: int


def is_count(number) -> bool:
    """Whether ``number`` is a whole number of 1 or more."""
    return type(number) is int and number > 0


def games_argument(text: str) -> int:
    """The command line's number of games."""
    if not re.fullmatch("0*[1-9][0-9]*", text):
        raise argparse.ArgumentTypeError(f"{text!r} is no whole number of 1 or more")
    return int(text)


def is_kind(kind) -> bool:
    """Whether ``kind`` is a kind of card, or "" for none."""
    return isinstance(kind, str) and kind.split() == ([kind] if kind else [])


def is_spaced(words: str) -> bool:
    """Whether one blank stands between two words, and no other."""
    return " ".join(words.split()) == words


@dataclass(frozen=True)
class ManaDeck:
    """One deck's facts. ``colours``: those of its coloured symbols and of its
    record, in the order WUBRG. A turn casts ``rocks`` then ``searches`` in
    the order written, each at most once, then ``creatures``, the cheapest as
    printed first, or, with a ``cast_order``, all three in the one order it
    names them in, each at most once, then ``reducers`` in the order written,
    each once a game, then the commander, once a game, where
    ``casts_commander`` says so, then every other permanent card of the kind
    ``deploys`` whose cost takes mana, the cheapest first, then ``payoffs``,
    the cards named, in the order the hand holds them, each once a game.
    ``searches_as_held``: every copy of a search is tried, in the order the hand
    holds them and not the order written, until as many are cast as
    ``Rules.searches_a_turn`` allows; for a deck with no ``cast_order``.
    ``never_counted``: the rocks, mana creatures and cards of ``deployed_mana``
    that no mulligan counts as a mana source (``Simulation.should_mulligan``),
    each with the reason.

    ``eminence`` comes off each spell of the kind ``discounted``, whatever is
    out, and what ``reducers`` gives a card comes off each once that card is
    out: symbol by symbol, never below nothing, a hybrid symbol never. The
    commander, taken to be of that kind, gets the reducers' and not the
    eminence, and ``commander_less`` for the creatures out.

    ``commander``: the commander's name, which a deck with an OnlyFor or with
    mana for a kind alone (``Creature.spent_on``) states: whether that mana is
    for the commander is read off the type line of that name in the card data.

    ``deployed_mana``: what a deployed card makes from the moment it is paid
    for. The commander on the battlefield and the payoffs cast make no mana and
    are counted for no kind and no colour. ``figures``: the record's keys beyond
    every deck's.

    A declaration the engine cannot play is refused here, before any game,
    and the checked tables are read-only copies."""
    deck_id: str
    colours: str
    commander_cost: str
    rules: Rules
    lands: Mapping[str, Land | Fetch | NeverPlayed]
    rocks: Mapping[str, Rock]
    searches: Mapping[str, LandSearch]
    creatures: Mapping[str, Creature | CreatureColours | AddsToLands | LandAura] = field(default_factory=dict)
    discounted: str = ""
    eminence: str = ""
    reducers: Mapping[str, str] = field(default_factory=dict)
    deploys: str = ""
    deployed_mana: Mapping[str, str] = field(default_factory=dict)
    casts_commander: bool = False
    payoffs: tuple[str, ...] = ()
    figures: Mapping[str, Figure | PayoffsCast] = field(default_factory=dict)
    cast_order: tuple[str, ...] = ()
    commander_less: LessPerCreature | None = None
    commander: str = ""
    searches_as_held: bool = False
    never_counted: Mapping[str, str] = field(default_factory=dict)

    def __post_init__(self):
        cards = ("lands", "rocks", "searches", "creatures", "reducers", "deployed_mana")
        for table in (*cards, "figures", "never_counted"):
            object.__setattr__(self, table, MappingProxyType(dict(getattr(self, table))))
        if not self.colours or self.colours != "".join(c for c in "WUBRG" if c in self.colours):
            raise self.refusal(f"{self.colours!r} is no list of colours in the order WUBRG")
        rules = self.rules
        if not (isinstance(rules, Rules) and (rules.searches_a_turn is None or is_count(rules.searches_a_turn))
                and type(rules.searches_are_spells) is bool):
            raise self.refusal(f"{rules} is not read")
        self.check_typed_cost("the commander", self.commander_cost)
        if type(self.casts_commander) is not bool:
            raise self.refusal(f"casts_commander={self.casts_commander!r} is not read")
        if not isinstance(self.payoffs, tuple):
            raise self.refusal(f"payoffs={self.payoffs!r} is not read: it is a tuple of card names")
        named = [name for table in (*(getattr(self, table) for table in cards), self.payoffs) for name in table]
        named += [self.commander] if self.commander != "" else []
        for name in named:
            if not (isinstance(name, str) and name and name == name.strip()):
                raise self.refusal(f"{name!r} is no card name")
        for name, times in Counter(named).items():
            if times > 1:
                raise self.refusal(f"{name} is declared more than once")
        for name, land in self.lands.items():
            makes_one = isinstance(land, Fetch | NeverPlayed) or isinstance(land, Land) and (
                isinstance(land.makes, Copies) or land.makes == "" and land.richer is not None
                or self.reads_mana(land.makes) and len(land.makes.split()) == 1
                or isinstance(land.makes, str) and len(land.makes.split()) > 1    # read below
                or isinstance(land.makes, PerType))
            if not (makes_one and type(land.rank) is int and isinstance(land.types, str)
                    and type(land.castable) is bool and type(land.creature) is bool
                    and type(land.placed_ungranted) is bool and isinstance(land.stands_as, str)
                    and land.published in (Category.LANDS, Category.SPELLS)):
                raise self.refusal(f"{name}: {land} is not read")
        for name, land in self.lands.items():
            if isinstance(land, Fetch) and not (self.reads_types(land.finds) and is_count(land.untapped_from)):
                raise self.refusal(f"{name}: {land} is not read")
            if not self.reads_entry(land.entry):
                raise self.refusal(f"{name}: {land.entry} is not read")
            if isinstance(land.makes, PerType) and not self.reads_per_type(land.makes):
                raise self.refusal(f"{name}: {land.makes} is not read: it is one mana of the deck, with no blanks, "
                                   "land types of the deck, one blank between them, and how many less, 0 or more")
            if isinstance(land.makes, str) and len(land.makes.split()) > 1 and not self.reads_several_mana(land):
                raise self.refusal(f"{name}: makes={land.makes!r} is not read: a land makes one mana, two or three, "
                                   "each a word of the deck's colours or C, one blank between them and no other; and "
                                   "one that makes more than one has no richer, in a deck where no land grants a type")
            if isinstance(land, Fetch) and not self.reads_choice(land):
                raise self.refusal(f"{name}: {land.choice} is not read: it is MissingColours, its untapped for a "
                                   "search alone, or names lands of a colour that the fetch land finds, each once, "
                                   "and says whether the rocks count")
            if land.richer is not None and not self.reads_richer(land):
                raise self.refusal(f"{name}: richer={land.richer!r} is not read: it is one mana of every colour the "
                                   "land makes and more, and the NeedsLand, NeedsOtherMana, "
                                   "NeedsArtifact or EnteredOrLand it asks for")
            if land.placed_as is not None and not self.reads_placed_as(land):
                raise self.refusal(f"{name}: placed_as={land.placed_as!r} is not read: it is one mana, and not the "
                                   "one that is all the land ever makes")
            if land.could != "" and not self.reads_could(land):
                raise self.refusal(f"{name}: could={land.could!r} is not read: it is one word of the deck's colours, "
                                   "one or more of them not in the mana declared")
            if land.grants is not None and not self.reads_grants(land.grants):
                raise self.refusal(f"{name}: grants={land.grants!r} is not read: it is a type of a land of the deck, "
                                   "not Basic, and one of the deck's colours")
            self.check_only_for(name, land)
            if land.back != "" and not self.reads_back(land):
                raise self.refusal(f"{name}: back={land.back!r} is not read: it is one mana of a colour that the front "
                                   "does not make, on a land of no type whose front makes one mana, both with no "
                                   "blanks, and that declares no other mana, place or spell")
            if land.creature and (land.richer or land.placed_as or land.back or not isinstance(land.makes, str)
                                  or len(land.makes.split()) > 1):
                raise self.refusal(f"{name}: creature=True is not read beside richer, copied, counted or more than one "
                                   "mana, a placed_as or another face")
            if land.placed_ungranted and not self.reads_placed_ungranted(name, land):
                raise self.refusal(f"{name}: placed_ungranted=True is not read: another land of the deck grants a "
                                   "colour that this one does not make, and it has no richer, copied or counted "
                                   "mana, no placed_as and no other face")
            if land.turns is not None and not (is_count(land.turns) and 1 < land.turns <= NUM_TURNS):
                raise self.refusal(f"{name}: turns={land.turns!r} is not read: it is a whole number of turns, 2 or "
                                   f"more and at most the {NUM_TURNS} of a game")
            if isinstance(land.makes, Copies) and any(isinstance(other.makes, PerType) or other.back
                                                      for other in self.lands.values()):
                raise self.refusal(f"{name}: {land.makes} is not read beside a land of two faces or one that makes a "
                                   "mana for each land of a type")
        for name, rock in self.rocks.items():
            if not (isinstance(rock, Rock) and self.reads_mana(rock.makes) and type(rock.once) is bool
                    and rock.published in (Category.ROCKS, Category.SPELLS)
                    and type(rock.tapped) is bool and not (rock.tapped and (rock.once or rock.needs))
                    and (rock.needs is None or rock.needs == NeedsCommander() and self.casts_commander
                         and not rock.once)):
                raise self.refusal(f"{name}: {rock} is not read")
            if isinstance(rock, Signet) and (rock.once or rock.tapped or rock.needs
                                             or rock.makes.split() != [rock.makes]
                                             or (pool_of(rock.makes)[0] & COLOURED).bit_count() != 2):
                raise self.refusal(f"{name}: {rock} is not read: a Signet makes two colours, one mana of each, written "
                                   "as one word with no blanks, and is neither used up, tapped nor with a condition")
            if isinstance(rock, AddsToTaps) and not self.reads_adds_to_taps(rock):
                raise self.refusal(f"{name}: {rock} is not read: it adds C, is neither used up, tapped nor with a "
                                   "condition, and no land of the deck copies or grants a type and no mana is richer "
                                   "or for spells of a kind")
            if rock.needs and "C" in rock.makes and any(isinstance(other, AddsToTaps)
                                                        for other in self.rocks.values()):
                raise self.refusal(f"{name}: {rock} is not read beside a card that adds to each tap for C: the "
                                   "commander may come out after that card, and this rock's mana with it")
            self.check_typed_cost(name, rock.cost)
        for name, search in self.searches.items():
            if not (isinstance(search, LandSearch) and self.reads_types(search.finds)
                    and isinstance(search.goes, tuple) and search.goes
                    and all(isinstance(goes, Goes) for goes in search.goes)):
                raise self.refusal(f"{name}: {search} is not read: it finds land types of the deck, "
                                   "and each land goes where Goes says")
            if not self.reads_choice(search):
                raise self.refusal(f"{name}: {search.choice} is not read: it names lands of a colour that the search "
                                   "finds, each once, and says whether the rocks count, or it is MissingColours, its "
                                   "untapped for a search that puts each land out by its own entry rule")
        for name, creature in self.creatures.items():
            if not ((isinstance(creature, CreatureColours | AddsToLands | LandAura) or isinstance(creature, Creature)
                     and self.reads_mana(creature.makes) and is_kind(creature.per)
                     and type(creature.one_colour) is bool and type(creature.grows) is bool
                     and not (creature.grows and creature.per)
                     and (is_spaced(creature.makes) or not (creature.grows or creature.spent_on))
                     and isinstance(creature.spent_on, str) and is_spaced(creature.spent_on))
                    and type(creature.castable) is bool
                    and creature.published in (Category.ROCKS, Category.SPELLS)):
                raise self.refusal(f"{name}: {creature} is not read")
            if isinstance(creature, AddsToLands) and not (self.reads_mana(creature.makes) and is_spaced(creature.makes)
                                                          and self.reads_types(creature.types)
                                                          and is_spaced(creature.types)):
                raise self.refusal(f"{name}: {creature} is not read: it adds mana of the deck to land types of the "
                                   "deck, one blank between two mana or two types and no other")
            if isinstance(creature, LandAura) and not self.reads_aura(creature):
                raise self.refusal(f"{name}: {creature} is not read: it adds mana of the deck to one land out of the "
                                   "types of the deck's it enchants, one blank between two mana or two types and no "
                                   "other; each land that has or stands as one of them makes mana by itself; it, and "
                                   "each land in a deck that grants one, stays out and waits for no other mana; and "
                                   "no land of the deck gives up others")
            if name in self.of_one_colour and ("C" in creature.makes or len(set(pool_of(creature.makes))) > 1):
                raise self.refusal(f"{name}: {creature} is not read: mana that is all of one colour is each of the "
                                   "same colours, and colourless is none")
            if isinstance(creature, Creature):
                self.check_only_for(name, creature)
                if creature.spent_on and (any(isinstance(rock, Signet) for rock in self.rocks.values()) or any(
                        land.richer and isinstance(land.richer[1], NeedsOtherMana) for land in self.lands.values())):
                    raise self.refusal(f"{name}: spent_on={creature.spent_on!r} is not read beside a Signet or a land "
                                       "that waits for other mana: it pays for no ability")
        if self.commander == "" and any(getattr(card, "only_for", None) or getattr(card, "spent_on", "")
                                        for card in (*self.lands.values(), *self.creatures.values())):
            raise self.refusal("commander='' is not read: a deck with mana for spells of a kind names its commander, "
                               "whose type line says whether that mana is for the commander too")
        alike = [name for name in self.of_one_colour if not self.creatures[name].spent_on]
        if len(alike) > 1:
            raise self.refusal(f"{' and '.join(alike)}: of the cards whose mana is all of one colour, one alone can "
                               "have mana for any spell")
        order, mana_cards = self.cast_order, sorted([*self.rocks, *self.searches, *self.creatures])
        if not (isinstance(order, tuple) and all(isinstance(name, str) for name in order)
                and (order == () or sorted(order) == mana_cards)):
            raise self.refusal(f"cast_order={order!r} is not read: it is a tuple that names each rock, search and "
                               "mana creature once")
        if not (self.searches_as_held is False
                or self.searches_as_held is True and order == () and len(self.searches) > 1):
            raise self.refusal(f"searches_as_held={self.searches_as_held!r} is not read: it is True or False, and True "
                               "for a deck of two searches or more that has no cast_order")
        for name, reason in self.never_counted.items():
            if not (name in self.rocks or name in self.creatures or name in self.deployed_mana):
                raise self.refusal(f"never_counted: {name!r} is no rock, no mana creature and no deployed card that "
                                   "makes mana")
            if not (isinstance(reason, str) and reason and reason == reason.strip()):
                raise self.refusal(f"never_counted: {name}: {reason!r} is no reason")
        if self.commander_less is not None and not self.reads_less(self.commander_less):
            raise self.refusal(f"commander_less={self.commander_less!r} is not read: a cost comes off for mana "
                               f"creatures of the deck, each once, and for those assumed on turns 1 to {NUM_TURNS}")
        if not (is_kind(self.discounted) and is_kind(self.deploys)):
            raise self.refusal(f"{self.discounted!r} or {self.deploys!r} is no kind of card")
        discounts = {**({} if self.eminence == "" else {"the eminence": self.eminence}), **self.reducers}
        for name, off in discounts.items():
            if not (self.discounted and self.reads_off(off)):
                raise self.refusal(f"{name}: {off!r} is not read: numbers and the deck's colours come off "
                                   "the spells of a kind the deck names")
        for name, makes in self.deployed_mana.items():
            if not (self.deploys and self.reads_mana(makes)):
                raise self.refusal(f"{name}: {makes!r} is not read as the mana of a deployed card")
        for key, figure in self.figures.items():
            if not (isinstance(key, str) and key and is_spaced(key)):
                raise self.refusal(f"{key!r} is no name of a figure: it is one word or more, one blank between two and "
                                   "no other")
            if isinstance(figure, PayoffsCast):
                reported = is_count(figure.least) and figure.least <= len(self.payoffs)
            else:
                reported = isinstance(figure, Figure) and (
                    self.deploys or figure in (Figure.COMMANDER_NOW, Figure.CREATURE_ON_TOP))
            if key in standard_record(self.colours) or not reported:
                raise self.refusal(f"{key}: {figure} is no figure of its own that this deck can report")
        counts = counts_without_lands(self)
        for name, land in self.lands.items():
            if land.creature and counts:
                raise self.refusal(f"{name}: creature=True is not read beside {' and '.join(counts)}: these counts "
                                   "read no land")
            if land.stands_as != "" and not self.reads_stands_as(land):
                raise self.refusal(f"{name}: stands_as={land.stands_as!r} is not read: it is land types that the deck "
                                   "asks for of the lands out, none of them the land's own, each once and one blank "
                                   "between them")
            if not (type(land.gives_up) is int and land.gives_up == 0 or self.reads_gives_up(land)):
                raise self.refusal(f"{name}: gives_up={land.gives_up!r} is not read: it is a whole number of lands, on "
                                   "a land with no types and no other face, in a deck where no land copies, grants a "
                                   "type, makes a mana for each land of a type or has richer mana")
            if land.given_up_as is not None and not self.reads_given_up_as(land):
                raise self.refusal(f"{name}: given_up_as={land.given_up_as!r} is not read: it is a whole number of "
                                   "mana, 1 or more and not what the land always makes, on a land that is still "
                                   "out at a later land drop, in a deck where a land gives up others")

    def __reduce__(self):
        """How a worker process gets it: a read-only table cannot be sent, so
        its cards are, and the declaration is checked again there."""
        return type(self), tuple(dict(value) if isinstance(value, MappingProxyType) else value
                               for value in (getattr(self, each.name) for each in fields(self)))

    def own_record(self) -> dict:
        """The record's keys beyond every deck's."""
        return {key: lists() if figure is Figure.KIND_OUT else counts() for key, figure in self.figures.items()}

    @property
    def published(self) -> dict[str, Category]:
        """Where the composition counts each card declared with a place."""
        return {name: card.published for table in (self.lands, self.rocks, self.creatures)
                for name, card in table.items()}

    @property
    def counted_sources(self) -> set[str]:
        """The cards beside its lands that a mulligan counts where the hand can cast them."""
        return {*self.rocks, *self.creatures, *self.deployed_mana} - {*self.never_counted}

    @property
    def of_one_colour(self) -> list[str]:
        """The creatures whose mana is all of one colour."""
        return [name for name, creature in self.creatures.items()
                if isinstance(creature, Creature) and creature.one_colour]

    def reads_mana(self, makes: str) -> bool:
        """Whether ``makes`` is mana, each of it colourless or of the deck's
        colours."""
        return isinstance(makes, str) and bool(makes.split()) and all(
            word == "C" or len(set(word)) == len(word) and set(word) <= set(self.colours) for word in makes.split())

    def reads_off(self, off: str) -> bool:
        """Whether ``off`` is what can come off a cost: numbers and the deck's
        colours."""
        return isinstance(off, str) and bool(re.fullmatch(rf"(\{{([0-9]+|[{self.colours}])\}})+", off))

    def reads_less(self, less: LessPerCreature) -> bool:
        match less:
            case LessPerCreature(off, tuple(counted), tuple(assumed)):
                return (self.reads_off(off) and self.parse_mana_cost(off)["total"] > 0
                        and all(isinstance(name, str) and name in self.creatures
                                and not isinstance(self.creatures[name], LandAura) for name in counted)
                        and len(set(counted)) == len(counted)
                        and all(type(number) is int and number >= 0 for number in assumed)
                        and len(assumed) <= NUM_TURNS and (any(assumed) or bool(counted) and not assumed))
        return False

    def reads_types(self, types: str) -> bool:
        """Whether each of ``types`` is a type of a land of the deck."""
        return isinstance(types, str) and bool(types.split()) and all(map(self.lands_of, types.split()))

    def lands_of(self, types: str) -> frozenset[str]:
        """The deck's lands of one of ``types``."""
        return frozenset(name for name, land in self.lands.items()
                         if not set(types.split()).isdisjoint(land.types.split()))

    def reads_entry(self, entry: Entry) -> bool:
        match entry:
            case Untapped() | Tapped():
                return True
            case NeedsLand(types, count):
                return self.reads_types(types) and is_count(count)
            case NeedsInHand(types):
                return self.reads_types(types)
            case NeedsOtherLands(number) | AtMostOtherLands(number) | FromTurn(number):
                return is_count(number)
            case NeedsCommander():
                return self.casts_commander
        return False

    def reads_per_type(self, makes: PerType) -> bool:
        return (self.reads_mana(makes.makes) and makes.makes.split() == [makes.makes]
                and self.reads_types(makes.types) and is_spaced(makes.types)
                and type(makes.less) is int and makes.less >= 0)

    def reads_several_mana(self, land: Land) -> bool:
        return (self.reads_mana(land.makes) and len(land.makes.split()) <= 3 and is_spaced(land.makes)
                and land.richer is None and all(other.grants is None for other in self.lands.values()))

    def reads_gives_up(self, land: Land) -> bool:
        return (is_count(land.gives_up) and not land.types and not land.back
                and not any(isinstance(other.makes, Copies | PerType) or other.grants or other.richer
                            for other in self.lands.values()))

    def reads_given_up_as(self, land: Land) -> bool:
        """A number that says something: of a land that can be given up, and
        not the one its mana always is."""
        always = len(land.makes.split()) if isinstance(land.makes, str) else None
        return (is_count(land.given_up_as) and land.given_up_as != always and land.turns != 2
                and any(other.gives_up for other in self.lands.values()))

    def reads_adds_to_taps(self, rock: AddsToTaps) -> bool:
        return (rock.makes == "C" and not (rock.once or rock.tapped or rock.needs)
                and not any(isinstance(land.makes, Copies) or land.grants or land.richer
                            for land in self.lands.values())
                and not any(getattr(card, "only_for", None) or getattr(card, "spent_on", "")
                            for card in (*self.lands.values(), *self.creatures.values())))

    def reads_back(self, land: Land) -> bool:
        if (land.types or land.castable or land.published is not Category.LANDS or land.richer or land.placed_as
                or land.could or land.grants or land.only_for):
            return False
        return (isinstance(land.makes, str) and land.makes.split() == [land.makes]
                and self.reads_mana(land.back) and land.back.split() == [land.back]
                and bool(pool_of(land.back)[0] & COLOURED & ~pool_of(land.makes)[0]))

    def reads_stands_as(self, land: Land) -> bool:
        """Whether each type it stands as is one the deck asks for of the
        lands out, whose own it is not. A rule added to the engine that asks
        for types of the lands out is named here too."""
        asked = [rule.types for each in self.lands.values() for rule in (each.entry, each.makes, *(each.richer or ()))
                 if isinstance(rule, NeedsLand | PerType | EnteredOrLand)]
        asked += [creature.types for creature in self.creatures.values() if isinstance(creature, AddsToLands)]
        asked += [aura.enchants for aura in self.creatures.values() if isinstance(aura, LandAura)]
        types = land.stands_as.split()
        return (is_spaced(land.stands_as) and len(set(types)) == len(types)
                and set(types) <= set(" ".join(asked).split()) - set(land.types.split()))

    def reads_aura(self, aura: LandAura) -> bool:
        if not (self.reads_mana(aura.makes) and is_spaced(aura.makes)
                and self.reads_types(aura.enchants) and is_spaced(aura.enchants)):
            return False
        types = set(aura.enchants.split())
        granted = any(land.grants and land.grants[0] in types for land in self.lands.values())
        enchanted = [land for land in self.lands.values() if types & {*land.types.split(), *land.stands_as.split()}]
        # One condition of richer mana can turn on the Aura's mana: NeedsOtherMana.
        return (all(isinstance(land.makes, str) and land.makes for land in enchanted)
                and not any(land.turns is not None or land.richer and isinstance(land.richer[1], NeedsOtherMana)
                            for land in (self.lands.values() if granted else enchanted))
                and not any(land.gives_up for land in self.lands.values()))

    def reads_choice(self, land: Fetch | LandSearch) -> bool:
        match land.choice:
            case None:
                return True
            case MissingColours(bool(untapped), bool()):
                return not untapped or isinstance(land, LandSearch) and set(land.goes) == {Goes.BATTLEFIELD}
            case ScarcestColour(tuple(early), bool()):
                return (all(isinstance(name, str) and name in self.lands_of(land.finds)
                            and self.makes_a_colour(self.lands[name]) for name in early)
                        and len(set(early)) == len(early))
        return False

    def makes_a_colour(self, land: Land) -> bool:
        """Whether the mana a fetch land's or a search's choice counts it as may
        be of a colour."""
        counted = land.makes if land.placed_as is None else land.placed_as
        return self.reads_mana(counted) and bool(bits_of(pool_of(counted)) & COLOURED)

    def reads_richer(self, land: Land) -> bool:
        match land.richer:
            case tuple((str(makes), NeedsLand() | NeedsOtherMana() | NeedsArtifact() | EnteredOrLand() as condition)):
                read = (self.reads_entry(condition) if isinstance(condition, NeedsLand)
                        else self.reads_types(condition.types) and is_spaced(condition.types)
                        if isinstance(condition, EnteredOrLand)
                        else isinstance(condition, NeedsArtifact) or self.reads_mana(condition.makes))
                if not (read and isinstance(land.makes, str) and self.reads_mana(makes)):
                    return False
                made, richer = pool_of(land.makes), pool_of(makes)
                return len(richer) == 1 and made != richer and not bits_of(made) & COLOURED & ~richer[0]
        return False

    def reads_placed_as(self, land: Land) -> bool:
        """One mana, and not all the land ever makes: it makes another, or
        would beside a land of the deck that ``grants`` one."""
        granted = {other.grants[1] for other in self.lands.values() if other.grants and self.reads_grants(other.grants)}
        return (self.reads_mana(land.placed_as) and len(land.placed_as.split()) == 1
                and (land.richer is not None or isinstance(land.makes, Copies | PerType)
                     or pool_of(land.placed_as) != pool_of(land.makes) or not granted <= set(land.placed_as)))

    def reads_placed_ungranted(self, name: str, land: Land) -> bool:
        """Whether its place would count a colour another land grants it."""
        granted = {other.grants[1] for other_name, other in self.lands.items()
                   if other_name != name and other.grants and self.reads_grants(other.grants)}
        return (isinstance(land.makes, str) and not (land.richer or land.placed_as or land.back)
                and not granted <= set(land.makes))

    def reads_could(self, land: Land) -> bool:
        if not (isinstance(land.makes, str) and self.reads_mana(land.could) and len(land.could.split()) == 1):
            return False
        declared = pool_of(land.makes) + pool_of(land.richer[0] if land.richer else "")
        return bool(pool_of(land.could)[0] & COLOURED & ~bits_of(declared))

    def reads_grants(self, grants: tuple[str, str]) -> bool:
        match grants:
            case tuple((str(kind), str(colour))):
                return (self.reads_types(kind) and is_kind(kind) and kind != "Basic"
                        and len(colour) == 1 and colour in self.colours)
        return False

    def check_only_for(self, name: str, card: Land | Fetch | NeverPlayed | Creature):
        """``only_for`` is one mana beside the card's one: of a card whose mana
        is neither counted by a kind, of one colour, growing, spent on a kind
        alone, richer nor copied. Nor is it a land's in a deck where a land
        ``grants`` a colour, which that same mana could be for any spell; a
        granted type is a land's, so it changes nothing of a creature's
        mana."""
        match card.only_for:
            case None:
                return
            case OnlyFor(str(makes), str(kind), bool()):
                if (self.reads_mana(makes) and makes.split() == [makes] and kind and " ".join(kind.split()) == kind
                        and isinstance(card.makes, str) and len(card.makes.split()) == 1
                        and pool_of(makes)[0] & COLOURED & ~pool_of(card.makes)[0]
                        and (not (card.richer or any(land.grants for land in self.lands.values()))
                             if isinstance(card, Land)
                             else not (card.per or card.one_colour or card.grows or card.spent_on))):
                    return
        raise self.refusal(f"{name}: only_for={card.only_for!r} is not read: beside the card's one mana it is one of "
                           "a further colour of the deck, with no blanks, and the words of the type line it is for, "
                           "one blank between them; and that card's mana is not richer, copied, counted by a kind, "
                           "of one colour, growing or spent on a kind alone, nor a land's in a deck where a land "
                           "grants a type")

    def check_typed_cost(self, name: str, cost: str):
        """A cost written in the declaration is symbols and nothing else: one
        half, no {X}, which would count 0, and no hybrid symbol of which
        neither colour is the deck's: the deck makes no mana of another
        colour (``reads_mana``), so nothing would pay it."""
        if not isinstance(cost, str) or not re.fullmatch(r"(\{[^{}]+\})+", cost) or "//" in cost or "{X}" in cost:
            raise self.refusal(f"{name}: {cost!r} is no mana cost")
        if any(pair.isdisjoint(self.colours) for pair in self.parse_mana_cost(cost)["hybrid"]):
            raise self.refusal(f"{name}: {cost!r} holds a hybrid symbol of which neither colour is the deck's")

    @property
    def module(self) -> str:
        return "mana_simulation_" + self.deck_id.replace("-", "_")

    def refusal(self, why: str) -> ValueError:
        return ValueError(f"{self.module}: {why}")

    def parse_mana_cost(self, mana_cost: str) -> dict:
        """The front half's symbols: {3}{W} -> generic 3, W 1, total 4. {X}
        counts 0; a two-colour hybrid symbol is one mana that either of its
        colours pays, whether or not they are the deck's, and a Phyrexian
        symbol is paid with 2 life (owner decisions 2026-11-30 and
        2026-12-27); any other symbol stops the run."""
        result = {"generic": 0, **dict.fromkeys(self.colours, 0), "hybrid": [], "total": 0, "X": False}
        if "//" in mana_cost:
            mana_cost = mana_cost.split("//")[0].strip()
        for symbol in re.findall(r"\{([^}]+)\}", mana_cost):
            if symbol == "X":
                result["X"] = True
            elif symbol.isdigit():
                result["generic"] += int(symbol)
            elif symbol in tuple(self.colours):
                result[symbol] += 1
            elif re.fullmatch(r"[WUBRG]/[WUBRG]", symbol):
                result["hybrid"].append(frozenset(symbol.split("/")))
            elif not re.fullmatch(r"[WUBRG]/P", symbol):
                read = " and ".join(filter(None, (", ".join(self.colours[:-1]), self.colours[-1])))
                raise self.refusal(
                    f"{{{symbol}}} in {mana_cost} is not priced here: this module reads "
                    f"numbers, {{X}}, {read}, two-colour hybrid symbols and Phyrexian symbols (2 life)")
        result["total"] = (result["generic"] + sum(result[colour] for colour in self.colours)
                           + len(result["hybrid"]))
        return result


@dataclass(frozen=True)
class OwnTurns:
    """The facts of a deck that plays its own turns, as ``Simulation`` reads
    them. A land says what it makes, colourless mana or none, whether it enters
    tapped and how many others it takes (``gives_up``); what more it does, the
    deck's turns say. ``sources``: its other mana cards, by where the
    composition counts them, among the rocks or the spells. ``never_counted``:
    those of them that no mulligan counts as a mana source, each with the
    reason. ``first_turns``: the record's keys beyond every deck's, each a list
    of turns, one for a game that has one. It has no colours. What the deck's
    turns would ignore is refused here, and the tables are read-only copies."""
    deck_id: str
    commander: str
    lands: Mapping[str, Land]
    sources: Mapping[Category, tuple[str, ...]]
    never_counted: Mapping[str, str]
    first_turns: tuple[str, ...]
    colours, figures, creatures = "", MappingProxyType({}), MappingProxyType({})
    module, refusal, __reduce__ = ManaDeck.module, ManaDeck.refusal, ManaDeck.__reduce__

    def __post_init__(self):
        for table in ("lands", "sources", "never_counted"):
            object.__setattr__(self, table, MappingProxyType(dict(getattr(self, table))))
        for category, names in self.sources.items():
            if category not in (Category.ROCKS, Category.SPELLS) or not isinstance(names, tuple):
                raise self.refusal(f"sources: {category!r}: {names!r} is no tuple of ROCKS or SPELLS")
        named = [name for names in self.sources.values() for name in names]
        for name, times in Counter([*self.lands, *named, self.commander]).items():
            if times > 1:
                raise self.refusal(f"{name} is declared more than once")
        for name, land in self.lands.items():
            if not (isinstance(land, Land) and isinstance(land.makes, str) and set(land.makes.split()) <= {"C"}
                    and is_spaced(land.makes) and land.entry in (Untapped(), Tapped())
                    and (land.gives_up == 0 or is_count(land.gives_up))
                    and land == Land(land.makes, 0, land.entry, gives_up=land.gives_up)):
                raise self.refusal(f"{name}: {land} is not read: Land says what an OwnTurns states")
        for name, reason in self.never_counted.items():
            if name not in named or not (isinstance(reason, str) and reason and reason == reason.strip()):
                raise self.refusal(f"never_counted: {name}: {reason!r} is no source of the deck with its reason")
        for key in self.first_turns:
            if key in standard_record(self.colours):
                raise self.refusal(f"first_turns: {key!r} is a key of every deck's record")

    def own_record(self) -> dict:
        return {key: [] for key in self.first_turns}

    @property
    def published(self) -> dict[str, Category]:
        return {name: category for category, names in self.sources.items() for name in names}

    @property
    def counted_sources(self) -> set[str]:
        """The cards beside its lands that a mulligan counts where the hand can cast them."""
        return {*self.published} - {*self.never_counted}


# --- The record ---


def lists() -> dict[int, list]:
    return {t: [] for t in range(1, NUM_TURNS + 1)}


def counts() -> dict[int, int]:
    return {t: 0 for t in range(1, NUM_TURNS + 1)}


def new_record(deck: "Declaration") -> dict:
    """What a run returns: the one contract the exporter and the tests read.
    By turn (1 to NUM_TURNS): lists hold one figure a game, integers count
    games. The deck's own figures come last."""
    return {**standard_record(deck.colours), **deck.own_record()}


def standard_record(colours: str) -> dict:
    """The part of the record every deck of ``colours`` has."""
    return {
        "mana_by_turn": lists(),                     # the turn's highest total
        # For each of the deck's colours: the turn's highest count of it; none of it that turn.
        **{f"{colour.lower()}_by_turn": lists() for colour in colours},
        **{f"zero_{colour.lower()}_by_turn": counts() for colour in colours},
        "hand_land_counts": Counter(),               # lands in the kept hand -> games
        "mulligan_attempts": Counter(),              # mulligans taken -> games
        "commander_castable_turn": [],               # its first payable turn, games with one only
        "commander_by_turn": counts(),               # payable by that turn
        "castable_spell_by_turn": counts(),          # a spell in the hand payable that turn
        "curve_out_games": 0,                        # a castable spell on each of turns 1-4
        "tapped_land_turns": {1: 0, 2: 0},           # the land drop entered tapped
    }


# --- Payment ---

# One mana is a number: a bit for each colour it may be, or the one for
# colourless; and ONE_COLOUR on each of several mana that will all be of the
# same one of their colours: a group, one number for all its mana, which no
# other group of the pool has (ManaDeck). RESTRICTED and the bits above it, one
# for each card of a deck with an OnlyFor or a spent_on, mark the mana it
# restricts; the mana's other bits are what it counts as, and, in the pool a
# spell is paid from, what it may be for that spell (Cards.pay). A pool is the
# mana to spend, in the order its sources stand.
BIT = {symbol: 1 << place for place, symbol in enumerate("WUBRGC")}
COLOURED, COLOURLESS = sum(BIT[colour] for colour in "WUBRG"), BIT["C"]
ONE_COLOUR = 1 << len(BIT)
RESTRICTED = ONE_COLOUR << 1
Pool = tuple[int, ...]


def pool_of(makes: str) -> Pool:
    """The mana a declaration's text writes."""
    return tuple(sum(BIT[symbol] for symbol in word) for word in makes.split())


def bits_of(pool: Iterable[int]) -> int:
    """All that a mana of ``pool`` may be."""
    return reduce(or_, pool, 0)


class Cost(NamedTuple):
    generic: int
    pips: tuple[int, ...]       # the coloured symbols, by colour in the order WUBRG
    hybrid: tuple[int, ...]     # the hybrid symbols in the order printed, each the bits of its two colours

    @property
    def total(self) -> int:
        return self.generic + sum(self.pips) + len(self.hybrid)

    def less(self, offs: "tuple[Cost, ...]") -> "Cost":
        """With each of ``offs`` taken off, never below nothing; its hybrid
        symbols stay."""
        if not offs:
            return self
        generic, pips = self.generic, self.pips
        for off in offs:
            generic = max(0, generic - off.generic)
            pips = tuple(max(0, pip - less) for pip, less in zip(pips, off.pips))
        return Cost(generic, pips, self.hybrid)


def generic_order(mana: int) -> tuple[int, bool, int]:
    """The place of a mana among those that pay generic (``pay``)."""
    if mana >= RESTRICTED:
        return 1, True, 0
    colours = mana & ~ONE_COLOUR
    width = colours.bit_count()
    return width, colours != COLOURLESS, colours if width == 1 else 0


def symbol_order(mana: int) -> tuple[int, bool]:
    """The place of a mana among those that make a symbol (``pay_symbols``)."""
    return (mana & (COLOURED | COLOURLESS)).bit_count(), mana >= RESTRICTED


@lru_cache(maxsize=1 << 14)          # few pools and costs, and the same ones game after game
def pay(pool: Pool, cost: Cost) -> Pool | None:
    """What is left after ``cost``, or None when this rule cannot pay it. The
    coloured and hybrid symbols first (``pay_symbols``), then generic. Generic
    takes {C}; then restricted mana (OnlyFor, and mana for spells of a kind
    alone, ``Creature.spent_on``), whatever it may be for this spell; then
    mana of one colour, in the order W, U, B, R, G; then wider mana, the fewest
    colours first, among equals as they stand.

    Mana that is all of one colour (ONE_COLOUR) pays no symbol where the rest
    pays them all, and its colour stays open (it pays generic as mana of all
    the colours it may be, and generic that leaves one of it leaves plain
    mana); else it is taken as white, blue, black, red and green
    in turn, the first that pays is its colour, and what is left of it is of
    that colour. Beside each other, the mana for a kind of spell is taken as
    each colour before the mana for any spell is taken as the next. What is
    left of either is for the same spells as before.

    Known limits. Nothing paid is taken back, so a payable cost can be
    refused: one of coloured symbols alone ({W}{W}{U}{B}{R} from lands of W or
    B, U or R, W or G and W or G and a mana of any colour), and one that mixes
    coloured and hybrid symbols, or two hybrid pairs ({R/G}{G}{G/W} from
    Forest, Forest, Mountain; no card of these decks has one). What is left
    stands in the order generic takes it, so a hybrid symbol paid later takes
    the first mana that fits in that order ({G}{G}{B} less {G} leaves {B}{G},
    and {B/G} then takes the {B}). And neither the colour of mana that is all
    of one colour nor which mana pays looks ahead to the next cost, so some
    legal sequences are missed. From a Forest, a land of any colour and three
    mana of any one colour: {1}{G} and then {W}{U} (the land pays the {1}), or
    {B} and then {B}{R} (the land pays the {B})."""
    if len(pool) < cost.total:
        return None
    groups = sorted({mana for mana in pool if mana & ONE_COLOUR})      # restricted mana last, tried first
    for colours in product(*((0, *(BIT[symbol] for symbol in "WUBRG" if group & BIT[symbol])) for group in groups)):
        taken = {group: group & ~(COLOURED | ONE_COLOUR) | colour for group, colour in zip(groups, colours)}
        left = pay_symbols([taken.get(mana, mana) for mana in pool], cost)
        if left is not None:
            still_open = {taken[group]: group for group, colour in zip(groups, colours) if not colour}
            left = [still_open.get(mana, mana) for mana in left]
            left.sort(key=generic_order)
            left = left[cost.generic:]
            for group in groups:
                if left.count(group) == 1:
                    left[left.index(group)] = group & ~ONE_COLOUR
            return tuple(left)
    return None


def pay_symbols(pool: list[int], cost: Cost) -> list[int] | None:
    """What is left after the coloured and hybrid symbols of ``cost``, or None.
    Each coloured symbol in turn: the colour with the fewest sources for what
    it still needs, from the source of the fewest colours. Then each hybrid
    symbol, from the source of the fewest colours that makes one of its two.
    Among equals the first: of colours in the order WUBRG, of sources as they
    stand, restricted mana after the rest."""
    left, needed = list(pool), list(cost.pips)

    def sources(colour):
        return [mana for mana in left if mana & 1 << colour]
    for _ in range(sum(needed)):
        scarcest = min((colour for colour, need in enumerate(needed) if need),
                       key=lambda colour: len(sources(colour)) / needed[colour])
        if not sources(scarcest):
            return None
        left.remove(min(sources(scarcest), key=symbol_order))
        needed[scarcest] -= 1
    for either in cost.hybrid:
        fits = [mana for mana in left if mana & either]
        if not fits:
            return None
        left.remove(min(fits, key=symbol_order))
    return left


# --- The game ---


class Restricted(NamedTuple):
    """A mana that an OnlyFor restricts, with its mark: as what it counts, what
    it may be for a spell that is of all ``kinds``, and for any other."""
    counted: int
    of_kind: int
    of_none: int
    kinds: tuple[str, ...]


class CardFacts:
    """What the card data says of a run's cards, whatever plays them, and which
    of them its games play as lands."""

    def __init__(self, metadata: dict, land_set: set[str]):
        self.metadata, self.land_set = metadata, land_set
        self.kinds: dict[tuple[str, str], bool] = {}

    def types(self, name: str) -> list[str]:
        """The words of its type line's front half."""
        return self.metadata.get(name, {}).get("type_line", "").split("//")[0].split()

    def is_a(self, name: str, kind: str) -> bool:
        if (name, kind) not in self.kinds:
            self.kinds[name, kind] = (kind in self.types(name) or kind not in CARD_TYPES
                                      and "Changeling" in (self.metadata.get(name, {}).get("oracle_text") or ""))
        return self.kinds[name, kind]

    def mana_value(self, name: str) -> float:
        return self.metadata.get(name, {}).get("cmc", 0)


class Cards(CardFacts):
    """The costs and kinds of a run's cards, read off the card data when a game
    first asks and kept. Of costs, as printed: what a mana card costs and, apart
    from it, what a castable spell costs (a mana creature's and a land search's
    that count as spells are kept as both)."""

    def __init__(self, deck: ManaDeck, metadata: dict, land_set: set[str], restricted: "tuple[Restricted, ...]" = (),
                 spent_on: Mapping[int, tuple[str, ...]] = MappingProxyType({})):
        super().__init__(metadata, land_set)
        self.deck, self.restricted = deck, restricted
        self.spent_on = spent_on                # the mark of mana for spells of a kind alone -> that kind
        self.may_be: dict[str, dict[int, int]] = {}
        self.shut: dict[str, int] = {}          # the marks of the mana that does not pay for a card
        self.counted = {mana: each.counted for each in restricted for mana in (each.of_kind, each.of_none)}
        self.printed: dict[str, Cost] = {}
        self.spells: dict[str, Cost | None] = {}
        self.eminence = (cost_of(deck.parse_mana_cost(deck.eminence)),) if deck.eminence else ()
        self.declared = {*deck.rocks, *deck.searches, *deck.creatures, *deck.reducers, *deck.payoffs}

    def colours(self, name: str) -> int:
        """The bits of a creature card's colours; none for another card."""
        colours = self.metadata.get(name, {}).get("colors", []) if "Creature" in self.types(name) else []
        return sum(BIT[colour] for colour in colours)

    def price(self, name: str, cost: Cost, offs: tuple[Cost, ...]) -> Cost:
        """What a card of this cost takes with the reducers' ``offs`` out."""
        if not self.deck.discounted or not self.is_a(name, self.deck.discounted):
            return cost
        return cost.less(self.eminence + offs)

    def pay(self, name: str | None, pool: Pool, cost: Cost) -> Pool | None:
        """``pay`` for a card, or for the commander (None), restricted mana
        read as what it may be for that spell, mana for spells of another kind
        alone left aside; what is left counts as before, the mana left aside
        last."""
        name = self.deck.commander if name is None else name
        if name not in self.may_be:
            self.may_be[name] = {each.counted: each.of_kind if all(self.is_a(name, kind) for kind in each.kinds)
                                 else each.of_none for each in self.restricted}
            self.shut[name] = bits_of(mark for mark, kinds in self.spent_on.items()
                                      if not all(self.is_a(name, kind) for kind in kinds))
        may_be, shut = self.may_be[name], self.shut[name]
        if not (may_be or shut):
            return pay(pool, cost)
        if len(pool) < cost.total:      # pay's own first test, before the pool is rebuilt
            return None
        left = pay(tuple([may_be.get(mana, mana) for mana in pool if not mana & shut]), cost)
        if left is None:
            return None
        return tuple([self.counted.get(mana, mana) for mana in left]) + tuple([mana for mana in pool if mana & shut])

    def is_deployed(self, name: str) -> bool:
        """Whether it is cast for being of the deployed kind alone: a permanent
        card in no other table, with a cost that takes mana."""
        if name in self.declared or name in self.land_set or not self.is_a(name, self.deck.deploys):
            return False
        cost = self.spell(name)
        return cost is not None and cost.total > 0 and {"Instant", "Sorcery"}.isdisjoint(self.types(name))

    def printed_cost(self, name: str) -> Cost:
        """What a mana card costs. A blank cost stops the run rather than
        being read as free."""
        if name not in self.printed:
            cost = (self.metadata.get(name, {}).get("mana_cost") or "").strip()
            if not cost:
                raise ValueError(f"{name}: no mana cost in the card data")
            self.printed[name] = cost_of(self.deck.parse_mana_cost(cost))
        return self.printed[name]

    def spell(self, name: str) -> Cost | None:
        """What a card that counts as a castable spell costs: no land (but one
        declared ``castable``), mana creature declared not to be, rock or
        (Rules.searches_are_spells) land search, with a cost that takes mana or
        holds {X}. None for any other card, one paid with life alone included
        (a known limit)."""
        if name not in self.spells:
            cost = self.metadata.get(name, {}).get("mana_cost")
            if (not cost or name in self.deck.lands and not self.deck.lands[name].castable or name in self.deck.rocks
                    or name in self.deck.searches and not self.deck.rules.searches_are_spells
                    or name in self.deck.creatures and not self.deck.creatures[name].castable):
                self.spells[name] = None
            else:
                symbols = self.deck.parse_mana_cost(cost)
                self.spells[name] = cost_of(symbols) if symbols["total"] or symbols["X"] else None
        return self.spells[name]


def type_line_fault(entry) -> str | None:
    """What a card's entry in the card data lacks, for this engine and the
    exporter, or None: it and, where it has the key, its ``back_face`` are each
    a mapping whose type line is a text with a front half."""
    def has_type_line(face) -> bool:
        line = face.get("type_line") if isinstance(face, Mapping) else None
        return isinstance(line, str) and bool(line.split("//")[0].strip())
    if not has_type_line(entry):
        return "no type line in the card data"
    if "back_face" in entry and not has_type_line(entry["back_face"]):
        return "no type line in the card data for its back face"
    return None


def mana_cost_fault(entry: Mapping) -> str | None:
    """What is wrong with the mana cost in a card's entry in the card data, for
    this engine, or None: one that is there is a text. A blank or missing one
    is left to its readers (``Cards.printed_cost``, ``Cards.spell``)."""
    if "mana_cost" in entry and not isinstance(entry["mana_cost"], str):
        return "the mana cost in the card data is not text"
    return None


def cost_of(symbols: dict) -> Cost:
    """A parsed cost, as ``pay`` takes it."""
    return Cost(symbols["generic"], tuple(symbols.get(colour, 0) for colour in "WUBRG"),
                tuple(sum(BIT[colour] for colour in either) for either in symbols["hybrid"]))


class Point(NamedTuple):
    """A moment of a turn at which its mana is counted: after the land drop,
    and after each card paid for."""
    pool: Pool
    hand: tuple[str, ...]
    offs: tuple[Cost, ...]      # what each cost reducer out takes off
    kind_out: int               # the cards of the deployed kind out
    commander: Cost             # what the commander costs


def counts_without_lands(deck: ManaDeck) -> list[str]:
    """What a deck declares that makes a game count creatures or cards of a
    kind, each by its name; these counts read no land. The counts:
    ``Game.creature_makes`` (``per``, ``CreatureColours``),
    ``Game.commander_cost`` (``commander_less``) and ``Game.point``
    (``deploys``, whatever figures are asked for). A count added to ``Game`` is
    named here too."""
    return [*(name for name, creature in deck.creatures.items()
              if isinstance(creature, CreatureColours) or isinstance(creature, Creature) and creature.per),
            *["commander_less"] * (deck.commander_less is not None),
            *[f"deploys={deck.deploys!r}"] * bool(deck.deploys)]


class Game:
    """One game's zones, from a shuffled library, which it takes."""

    def __init__(self, engine: "ManaEngine", library: list[str], cards: Cards):
        self.engine, self.deck, self.cards = engine, engine.deck, cards
        self.library = library
        self.hand: list[str] = []
        self.lands: list[str] = []
        self.tapped: set[int] = set()        # indices into lands
        self.sick: set[int] = set()          # those of the lands that are creatures and entered this turn
        self.came_out: list[int] = []        # the turn each of the lands did
        self.floating: Pool = ()             # the mana of the lands that left this turn
        self.rocks: list[str] = []
        self.tapped_rocks: set[int] = set()  # indices into rocks
        self.extra: Pool = ()                # what a tap for {C} makes besides (AddsToTaps)
        self.faces: dict[str, Pool] = {}     # the mana of the face each land of two faces was played as
        self.creatures: list[str] = []       # the ones that make mana, and the Auras
        self.cast_on: list[int] = []         # the turn each of them was cast
        self.others: list[str] = []          # the cost reducers and the deployed cards
        self.offs: tuple[Cost, ...] = ()     # what each cost reducer out takes off
        self.commander_out = False           # cast, never to leave
        self.payoffs: list[str] = []         # cast this game
        self.turn = 1
        self.land_played = False             # this turn
        self.land_drop: int | None = None    # the land it put out, an index into lands
        self.points: list[Point] = []        # this turn's
        self.mulligan_attempt = 0

    def draw(self, n: int = 1):
        for _ in range(n):
            if self.library:
                self.hand.append(self.library.pop())

    def enters_tapped(self, name: str) -> bool:
        return self.engine.enters_tapped(name, self.lands, self.turn, self.commander_out, self.hand)

    def lands_out(self) -> Iterable[tuple[str, bool]]:
        """The lands out, each with whether it entered this turn."""
        return zip(self.lands, [turn == self.turn for turn in self.came_out])

    def land_makes(self, name: str, entered: bool = True, granted: bool = True) -> Pool:
        """The mana of a land beside the permanents out: of one that
        ``entered`` this turn, as one not out would; without ``granted``, less
        the colour a land out ``grants``."""
        if name in self.engine.copies:
            types = 0
            for other in self.lands:
                types |= self.engine.could_make[other]
            types = types & COLOURED or types
            made = (types,) if types else ()
        elif name in self.faces:
            made = self.faces[name]
        elif name in self.engine.per_type:
            types, less = self.engine.per_type[name]
            made = self.engine.makes[name] * (len(self.engine.of_type(types, self.lands)) - less)
            if made:
                return made
        elif name in self.engine.richer and self.holds(self.engine.richer[name][1], entered):
            made = self.engine.richer[name][0]
        else:
            made = self.engine.makes[name]
        if granted and self.engine.grants and not isinstance(self.deck.lands[name], Fetch):
            brought = 0
            for other in self.lands:
                if other in self.engine.grants:
                    brought |= self.engine.grants[other][1]
            if brought:
                return (bits_of(made) & COLOURED | brought,)
        return made

    def holds(self, condition: NeedsLand | NeedsOtherMana | NeedsArtifact | EnteredOrLand, entered: bool) -> bool:
        """Whether the condition of a land's ``richer`` mana holds; ``entered``
        as in ``land_makes``."""
        if isinstance(condition, EnteredOrLand):
            return entered or bool(self.engine.of_type(condition.types, self.lands))
        if isinstance(condition, NeedsArtifact):
            return any(self.cards.is_a(card, "Artifact")
                       for card in self.lands + self.rocks + self.creatures + self.others)
        if isinstance(condition, NeedsOtherMana):
            made = (self.engine.of_none.get(mana, mana) for mana in self.pool(waiting=False))
            return bool(bits_of(made) & bits_of(pool_of(condition.makes)))
        return self.engine.meets(condition, self.lands)

    def land_counts(self, name: str, entered: bool = True) -> Pool:
        """The mana a land counts as where lands are placed or counted: what it
        is ``placed_as``, else what it makes (``land_makes``)."""
        return self.engine.placed_as.get(name) or self.land_makes(name, entered)

    def land_colours(self, name: str, entered: bool = True) -> int:
        """The bits of the colours it counts as making."""
        return bits_of(self.land_counts(name, entered)) & COLOURED

    def land_rank(self, name: str) -> tuple[int, str]:
        """The land drop's order, ties broken by name."""
        land = self.engine.land(name)
        colours = bits_of(self.engine.makes[name]) & COLOURED if land.placed_ungranted else self.land_colours(name)
        rank = land.rank + 2 * colours.bit_count()
        return 10 * (not self.enters_tapped(name)) + rank, name

    def put_land(self, name: str, tapped: bool) -> Pool:
        """Returns the mana the land adds to the turn's."""
        self.lands.append(name)
        self.came_out.append(self.turn)
        if tapped:
            self.tapped.add(len(self.lands) - 1)
        if self.deck.lands[name].creature:
            self.sick.add(len(self.lands) - 1)
            return ()
        return () if tapped else self.tapped_for(self.land_makes(name))

    def play_land(self, name: str) -> Pool:
        """The turn's land drop. A fetch land with nothing to find puts no land
        out."""
        self.land_played = True
        land, tapped = self.deck.lands[name], self.enters_tapped(name)
        if isinstance(land, Fetch):
            name = self.find_for(land)
            if name is None:
                return ()
            tapped = self.enters_tapped(name) or len(self.lands) + 1 < land.untapped_from
        elif land.back:
            self.faces[name] = self.choose_face(name)
        if land.gives_up:
            self.floating += self.give_up(land.gives_up)
        self.land_drop = len(self.lands)
        return self.put_land(name, tapped)

    def give_up(self, count: int) -> Pool:
        """Sacrifice ``count`` lands (``gives_up``) for a turn's land drop;
        returns the mana they were tapped for."""
        def worth(i):
            name = self.lands[i]
            counted = self.deck.lands[name].given_up_as
            return len(self.land_makes(name, entered=False)) if counted is None else counted, name
        return self.sacrifice(sorted(range(len(self.lands)), key=worth)[:count])

    def sacrifice(self, gone: list[int]) -> Pool:
        """Take the lands ``gone``, indices into ``lands``, off the
        battlefield; returns the mana they were tapped for, each before one of
        them goes. Run while no other index into ``lands`` is kept: none is
        tapped, sick or this turn's land drop."""
        made = tuple(mana for i in gone for mana in self.land_taps(i, entered=False))
        stay = [i for i in range(len(self.lands)) if i not in gone]
        self.lands, self.came_out = [self.lands[i] for i in stay], [self.came_out[i] for i in stay]
        return made

    def choose_face(self, name: str) -> Pool:
        """The mana of the face a land of two faces is played as (``back``)."""
        out = bits_of(mana for land, entered in self.lands_out() for mana in self.land_makes(land, entered))
        return max(self.engine.faces[name], key=lambda face: (face[0] & COLOURED & ~out).bit_count())

    def tapped_for(self, made: Pool) -> Pool:
        """What one tap for ``made`` makes in all (``AddsToTaps``)."""
        return made + self.extra if COLOURLESS in made else made

    def land_taps(self, i: int, entered: bool) -> Pool:
        """What a land out, its index into ``lands``, which ``entered`` this
        turn or not, makes when it is tapped for mana."""
        name = self.lands[i]
        makes = self.land_makes(name, entered)
        return self.tapped_for(makes) + self.added(name) if makes and self.engine.adds else self.tapped_for(makes)

    def added(self, land: str) -> Pool:
        """What the creatures out add to the mana of a land out, tapped for it
        (``AddsToLands``)."""
        return tuple(mana for name in self.creatures if name in self.engine.adds
                     and land in self.engine.of_type(self.engine.adds[name], self.lands)
                     for mana in self.engine.makes[name])

    def creature_makes(self, name: str, turns: int) -> Pool:
        """The mana of a creature, or an Aura, beside the cards out, ``turns``
        turns after the one it was cast on."""
        creature, out = self.deck.creatures[name], self.rocks + self.creatures + self.others
        if isinstance(creature, CreatureColours):
            colours = 0
            for card in out:
                colours |= self.cards.colours(card)
            return tuple(BIT[colour] for colour in "WUBRG" if colours & BIT[colour])
        made = self.engine.makes[name]
        if isinstance(creature, LandAura):
            return made
        if creature.grows:
            made *= turns
        if creature.per:
            made *= sum(self.cards.is_a(card, creature.per) for card in out)
        return tuple(mana | ONE_COLOUR for mana in made) if creature.one_colour and len(made) > 1 else made

    def rock_makes(self, name: str) -> Pool:
        """The mana of a rock on the battlefield."""
        rock = self.deck.rocks[name]
        if isinstance(rock, AddsToTaps) or rock.needs and not self.commander_out:
            return ()
        return self.tapped_for(self.engine.makes[name])

    def pool(self, waiting: bool = True) -> Pool:
        """The mana the battlefield makes before the turn's cards are cast;
        without ``waiting``, less that of the lands that wait for other mana."""
        made: list[int] = []
        for i, (name, entered) in enumerate(self.lands_out()):
            if i not in self.tapped and i not in self.sick and (waiting or name not in self.engine.waiting):
                made += self.land_taps(i, entered)
        for i, name in enumerate(self.rocks):
            if i not in self.tapped_rocks:
                made += self.rock_makes(name)
        for name, turn in zip(self.creatures, self.cast_on):
            if name not in self.engine.adds:
                makes = self.creature_makes(name, self.turn - turn)
                made += makes if name in self.engine.taps_nothing else self.tapped_for(makes)
        for name in self.others:
            made += self.tapped_for(self.engine.makes.get(name, ()))
        return tuple(made)

    def play_turn(self, turn: int):
        # Turn 1 draws too: in a four-player free-for-all no player skips the
        # draw step of their first turn (CR 103.8c).
        self.draw()
        self.start_turn(turn)
        if (land := self.land_to_play()) is not None:
            self.hand.remove(land)
            self.play_land(land)
        self.point(self.floating + self.pool())
        searched, limit = 0, self.deck.rules.searches_a_turn
        for name in self.mana_cards():
            if name not in self.hand:
                continue
            if name in self.deck.rocks:
                self.cast_rock(name)
            elif name in self.deck.searches:
                if limit is None or searched < limit:
                    searched += self.cast_search(name)
            else:
                self.cast_creature(name)
        for name, off in self.engine.reducers.items():
            if (name in self.hand and name not in self.others
                    and (left := self.cast(name, self.cards.printed_cost(name))) is not None):
                self.others.append(name)
                self.offs += off,
                self.point(left)
        if (self.deck.casts_commander and not self.commander_out
                and (left := self.cards.pay(None, self.points[-1].pool, self.points[-1].commander)) is not None):
            self.commander_out = True
            self.point(left + tuple(mana for name in self.rocks if self.deck.rocks[name].needs
                                    for mana in self.rock_makes(name)))
        if self.deck.deploys:
            self.deploy()
        for name in tuple(self.hand):
            if (name in self.deck.payoffs and name not in self.payoffs
                    and (left := self.cast(name, self.cards.printed_cost(name))) is not None):
                self.payoffs.append(name)
                self.point(left)

    def start_turn(self, turn: int):
        self.turn = turn
        self.tapped.clear()
        self.sick.clear()
        self.tapped_rocks.clear()
        self.points, self.land_played, self.land_drop, self.floating = [], False, None, ()
        if self.engine.leaves and not self.engine.leaves.keys().isdisjoint(self.lands):
            self.lands_leave()

    def land_to_play(self) -> str | None:
        """The hand's highest land that can be played, if there is one."""
        in_hand = [card for card in self.hand if card in self.cards.land_set
                   and len(self.lands) >= self.engine.land(card).gives_up]
        return max(in_hand, key=self.land_rank, default=None)

    def lands_leave(self):
        """The lands on the last of their ``turns`` are tapped and leave."""
        self.floating = self.sacrifice([
            i for i, name in enumerate(self.lands)
            if name in self.engine.leaves and self.turn - self.came_out[i] == self.engine.leaves[name] - 1])

    def has_a_land_for(self, name: str) -> bool:
        """Whether an Aura (``LandAura``) has a land out to enchant; True of
        any other card."""
        return (name not in self.engine.enchants
                or bool(self.engine.of_type(self.engine.enchants[name], self.lands)))

    def mana_cards(self) -> Iterable[str]:
        """The deck's rocks, searches and mana creatures, in the order a turn
        casts them. With no ``cast_order``, every copy of a creature in the
        hand, read once the rocks and searches are cast."""
        if self.deck.cast_order:
            yield from self.deck.cast_order
            return
        yield from self.deck.rocks
        yield from ([name for name in self.hand if name in self.deck.searches] if self.deck.searches_as_held
                    else self.deck.searches)
        yield from sorted((name for name in self.hand if name in self.deck.creatures),
                          key=lambda name: (self.cards.printed_cost(name).total, name))

    def cast_rock(self, name: str):
        if (left := self.cast(name, self.engine.rock_costs[name])) is None:
            return
        rock = self.deck.rocks[name]
        if rock.once:
            self.point(left + self.tapped_for(self.engine.makes[name]))
            return
        self.rocks.append(name)
        if isinstance(rock, AddsToTaps):
            self.extra += self.engine.makes[name]
        if rock.tapped:
            self.tapped_rocks.add(len(self.rocks) - 1)
        if isinstance(rock, Signet):
            self.point(self.signet_turns(left, self.engine.makes[name][0]))
            return
        self.point(left if rock.tapped else left + self.rock_makes(name))

    def cast_creature(self, name: str):
        """A mana creature, or an Aura that has a land to enchant."""
        if self.has_a_land_for(name) and (left := self.cast(name, self.cards.printed_cost(name))) is not None:
            self.creatures.append(name)
            self.cast_on.append(self.turn)
            self.point(left)

    def signet_turns(self, left: Pool, either: int) -> Pool:
        """The mana left once a Signet of the colours ``either`` is paid for,
        one of it turned into both (``Signet``)."""
        if not left:
            return left
        both = tuple(BIT[colour] for colour in "WUBRG" if either & BIT[colour])
        if min(left, key=generic_order) in both and set(both) <= set(left):
            return left + (either,)
        return pay(left, Cost(1, (0,) * 5, ())) + both

    def commander_cost(self) -> Cost:
        """What the commander costs beside the cards out now."""
        offs, less = self.offs, self.deck.commander_less
        if less:
            assumed = less.assumed[min(self.turn, len(less.assumed)) - 1] if less.assumed else 0
            offs += self.engine.commander_off * (assumed + sum(name in less.counted for name in self.creatures))
        return self.engine.commander.less(offs)

    def deploy(self):
        """The cards cast for their kind alone, the cheapest first, ties broken
        by name."""
        printed = {name: self.cards.spell(name) for name in self.hand if self.cards.is_deployed(name)}
        for name in sorted((name for name in self.hand if name in printed),
                           key=lambda name: (self.cards.price(name, printed[name], self.offs).total, name)):
            self.cast_deployed(name)

    def cast_deployed(self, name: str):
        if (left := self.cast(name, self.cards.printed_cost(name))) is not None:
            self.others.append(name)
            self.point(left + self.tapped_for(self.engine.makes.get(name, ())))

    def point(self, pool: Pool):
        kind = self.deck.deploys
        out = sum(self.cards.is_a(card, kind) for card in self.rocks + self.creatures + self.others) if kind else 0
        self.points.append(Point(pool, tuple(self.hand), self.offs, out, self.commander_cost()))

    def cast(self, name: str, cost: Cost) -> Pool | None:
        """Pay for a card in the hand from the turn's last point; what is left,
        or None when it stays in the hand."""
        left = self.cards.pay(name, self.points[-1].pool, self.cards.price(name, cost, self.offs))
        if left is not None:
            self.hand.remove(name)
        return left

    def cast_search(self, name: str) -> bool:
        """Whether it was cast: one with nothing to find stays in the hand."""
        search, cost = self.deck.searches[name], self.cards.printed_cost(name)
        if self.engine.of_types[search.finds].isdisjoint(self.library) or (left := self.cast(name, cost)) is None:
            return False
        self.point(left + self.search(search))
        return True

    def search(self, search: LandSearch) -> Pool:
        """Resolve a land search; returns the mana of the lands it lets us
        play now."""
        made: Pool = ()
        for goes in search.goes:
            match search.choice:
                case ScarcestColour():
                    found = self.find_scarcest(search)
                case MissingColours():
                    found = self.find_missing(search)
                case None:
                    found = self.find(search.finds)
            if found is None:
                break
            if goes is Goes.TAPPED:
                made += self.put_land(found, True)
            elif goes is Goes.BATTLEFIELD:
                made += self.put_land(found, self.enters_tapped(found))
            elif goes is Goes.HAND and not self.land_played:
                made += self.play_land(found)
            else:
                self.hand.append(found)
        return made

    def find(self, types: str, colours_first: bool = False) -> str | None:
        """Take a land of ``types`` out of the library: one that would enter
        untapped before one that would not, then the most colours the lands
        and rocks out do not make (these two the other way round with
        ``colours_first``), then the most colours, then the nearest to the
        bottom. The library is not shuffled afterwards."""
        found = dict.fromkeys(card for card in self.library if card in self.engine.of_types[types])
        if not found:
            return None
        out = 0
        for mana in self.mana_out():
            out |= mana

        def worth(name):
            colours = self.land_colours(name)
            untapped, new = not self.enters_tapped(name), (colours & ~out).bit_count()
            return *((new, untapped) if colours_first else (untapped, new)), colours.bit_count()
        best = max(found, key=worth)
        self.library.remove(best)
        return best

    def find_for(self, land: Fetch) -> str | None:
        """Take the land that a fetch land finds out of the library."""
        match land.choice:
            case ScarcestColour():
                return self.find_scarcest(land)
            case MissingColours():
                return self.find_missing(land)
        return self.find(land.finds, colours_first=True)

    def find_missing(self, land: Fetch | LandSearch) -> str | None:
        """Take the land ``land``, a fetch land or a land search, finds by its
        ``choice`` (MissingColours) out of the library, not shuffled
        afterwards."""
        found = dict.fromkeys(card for card in self.library if card in self.engine.of_types[land.finds])
        if not found:
            return None
        out = bits_of(self.land_colours(name, entered) for name, entered in self.lands_out())

        def worth(name):
            colours = bits_of(self.engine.placed_as.get(name) or self.land_makes(name, granted=False)) & COLOURED
            return (land.choice.untapped and not self.enters_tapped(name), (colours & ~out).bit_count(),
                    colours.bit_count(), name if land.choice.by_name else "")
        best = max(found, key=worth)
        self.library.remove(best)
        return best

    def find_scarcest(self, land: Fetch | LandSearch) -> str | None:
        """Take the land ``land``, a fetch land or a land search, finds by its
        ``choice`` (ScarcestColour) out of the library, not shuffled
        afterwards."""
        found = [card for card in self.library if card in self.engine.of_types[land.finds]]
        if not found:
            return None
        out = self.mana_out(land.choice.rocks)
        scarcest = min((BIT[colour] for colour in self.deck.colours),
                       key=lambda bit: sum(1 for mana in out if mana & bit))
        early = [name for name in land.choice.early if name in found] if len(self.lands) <= EARLY_LANDS else []
        basics = [name for name in found if name in self.engine.of_types["Basic"]]
        best = next((name for name in early + basics
                     if bits_of(self.engine.placed_as.get(name, self.engine.makes[name])) & scarcest), found[0])
        self.library.remove(best)
        return best

    def mana_out(self, rocks: bool = True) -> list[int]:
        """The mana of the lands and rocks out, tapped or not, a land's as it
        counts (``land_counts``); without ``rocks``, the lands' alone."""
        return ([mana for name, entered in self.lands_out() for mana in self.land_counts(name, entered)]
                + [mana for name in self.rocks if rocks for mana in self.rock_makes(name)])


class OpeningHand(Game):
    """An opening hand played out for its mulligan with no card drawn, off
    copies: the game it is of does not move. One object is one line of play;
    ``castable`` plays them all, and is the one thing this is for: what it
    reads is stated at ``Simulation.should_mulligan``."""

    def __init__(self, game: Game):
        super().__init__(game.engine, list(game.library), game.cards)
        self.turn = 0                        # none has begun
        self.hand = list(game.hand)
        self.way: str | Pool | None = None   # the land its fetch land finds, or its land's face, as last played

    def castable(self) -> set[str]:
        """The hand's sources beside its lands, each of which some line of play
        casts. A turn drops its land, then casts any of them that its mana
        pays for, or none. A turn with no land to drop that casts nothing new
        on any line is the last."""
        sources = [name for name in dict.fromkeys(self.hand) if name in self.engine.sources]
        found: set[str] = set()
        lines = [self]
        while True:
            for line in lines:
                line.start_turn(line.turn + 1)
            turn = [way for line in lines for way in line.land_drops()]
            after = {line.board(): line for line in turn}
            begun, seen = len(after), set()
            for line in turn:
                line.point(line.floating + line.pool())
            for line in turn:                # it grows as cards are cast
                then = line.copy()
                for name in sources:
                    if name not in line.hand or not then.cast_source(name):
                        continue
                    found.add(name)
                    after.setdefault(then.board(), then)
                    if (one := (then.board(), then.points[-1].pool)) not in seen:
                        seen.add(one)
                        turn.append(then)
                    then = line.copy()
            if len(found) == len(sources) or len(after) == begun and not any(line.land_played for line in turn):
                return found
            lines = list(after.values())

    def land_drops(self) -> list["OpeningHand"]:
        """The line after its turn's land drop: a line for each land that a
        fetch land can find, or for each face of a land of two."""
        name = self.land_to_play()
        if name is None:
            return [self]
        land, ways = self.deck.lands[name], [None]
        if isinstance(land, Fetch):
            ways = sorted(self.engine.of_types[land.finds].intersection(self.library)) or ways
        elif land.back:
            ways = self.engine.faces[name]
        lines = [self, *(self.copy() for _ in ways[1:])]
        for line, line.way in zip(lines, ways):
            line.hand.remove(name)
            line.play_land(name)
        return lines

    def find_for(self, land: Fetch) -> str | None:
        if self.way is not None:
            self.library.remove(self.way)
        return self.way

    def choose_face(self, name: str) -> Pool:
        return self.way

    def board(self) -> tuple:
        """The lands out, the faces played and the cards left in the hand: what
        else is out follows from them."""
        return tuple(self.lands), tuple(self.faces.items()), tuple(self.hand)

    def copy(self) -> "OpeningHand":
        """This line of play, to go on another way."""
        other = copy(self)
        vars(other).update({name: value.copy() for name, value in vars(self).items()
                            if isinstance(value, (list, set, dict))})
        return other

    def cast_source(self, name: str) -> bool:
        """Cast a source as a turn does; whether the mana left paid for it."""
        points = len(self.points)
        if name in self.deck.rocks:
            self.cast_rock(name)
        elif name in self.deck.creatures:
            self.cast_creature(name)
        else:
            self.cast_deployed(name)
        return len(self.points) > points


# --- The engine ---


@runtime_checkable
class Declaration(Protocol):
    """What ``Simulation`` reads of a deck's declaration, and all it reads."""
    deck_id: str
    commander: str                          # its name, "" where the deck states none
    lands: Mapping[str, Land | Fetch | NeverPlayed]
    published: Mapping[str, Category]       # the cards declared with a place in the composition
    colours: str                            # those of the record, in the order WUBRG
    figures: Mapping[str, Figure | PayoffsCast]     # the console's own lines

    def own_record(self) -> dict: ...       # the record's keys beyond every deck's, empty

    def refusal(self, why: str) -> ValueError: ...


class Simulation(ABC):
    """A deck's mana simulation, but for how a turn is played. Its bound
    methods are the functions the exporter and the tests call on a deck module.
    ``deck`` answers what ``Declaration`` lists, and one that lacks an answer
    is refused; the class of a kind of deck answers the rest, the abstract
    methods below, and Python refuses to make one that lacks an answer."""

    def __init__(self, deck: Declaration):
        if not isinstance(deck, Declaration):
            raise TypeError(f"{type(deck).__name__} lacks an answer that Declaration lists")
        self.deck = deck
        self.source_lands = {name for name, land in deck.lands.items() if is_source(land)}

    # The answers

    @abstractmethod
    def cards_of(self, decklist: list[str], metadata: dict, land_set: set[str]) -> CardFacts:
        """A run's cards, off card data that ``check_card_data`` passed, with
        those of the decklist's lands that its games play."""

    @abstractmethod
    def new_game(self, library: list[str], cards: CardFacts):
        """A game about to draw its hand from a shuffled library, which it
        takes: its ``library``, ``hand``, ``cards``, ``draw`` and
        ``mulligan_attempt`` are read here."""

    @abstractmethod
    def castable_sources(self, game) -> set[str]:
        """The hand's sources beside its lands (``should_mulligan``)."""

    @abstractmethod
    def land_rank(self, game, name: str) -> tuple:
        """The place of a land of an opening hand in the land drop; the lowest
        is played last."""

    @abstractmethod
    def play(self, game, record: dict) -> None:
        """The ten turns of a game with its hand kept, into the record's
        ``mana_by_turn``, ``commander_castable_turn``, ``commander_by_turn``,
        ``castable_spell_by_turn``, ``curve_out_games``, ``tapped_land_turns``,
        two keys for each colour (``standard_record``) and the deck's own."""

    # Facts

    @staticmethod
    def has_land_back(card: dict) -> bool:
        """Whether a card can be played as the land on its back; one that
        transforms into it ("layout": "transform") cannot."""
        back = (card.get("type_line") or "").partition("//")[2]
        return "Land" in back and card.get("layout") != "transform"

    def is_land(self, name: str, metadata: dict) -> bool:
        """Whether a card is a land: its front face is one, or the deck
        declares it in ``lands``. A card with a land back that is not declared
        is a spell when it transforms ("layout": "transform"); any other, a
        spell // land card, is a land with no entry, which stops the run."""
        if name in self.deck.lands:
            return True
        card = metadata.get(name, {})
        return "Land" in (card.get("type_line") or "").partition("//")[0] or self.has_land_back(card)

    def land(self, name: str) -> Land | Fetch | NeverPlayed:
        """A land with no entry stops the run."""
        if name not in self.deck.lands:
            raise self.deck.refusal(f"{name} has no land entry; "
                                    "read its mana and how it enters off its text and add them")
        return self.deck.lands[name]

    @staticmethod
    def build_decklist(deck_data: dict) -> list[str]:
        cards = []
        for card in deck_data["decklist"]:
            quantity = card.get("quantity", 1)
            cards.extend([card["name"]] * quantity)
        return cards

    def classify_cards(self, decklist: list[str], metadata: dict) -> dict:
        """The composition the exporter publishes: a card counts where it is
        declared ``published``; any other is a land (``is_land``) or a spell."""
        classified = {category.value: [] for category in Category}
        published = self.deck.published
        for name in decklist:
            category = published.get(name) or (Category.LANDS if self.is_land(name, metadata) else Category.SPELLS)
            classified[category.value].append(name)
        return classified

    # Mulligan

    def should_mulligan(self, game) -> bool:
        """Whether a hand of seven goes back; one rule for every deck's mana
        simulation, and for every deck's goldfish too (``goes_back``;
        ``goldfish_castable_sources`` in the exporter says what the goldfish
        reads otherwise).

        Decided by the owner on 2026-12-27: a hand is kept with LEAST_SOURCES
        mana sources or more that it can cast, and with MOST_LANDS lands at
        most; the third hand is kept whatever it holds (``_deal``). The sources
        are the lands (a spell // land card that the deck plays as a land is
        one) and, where the hand can cast them, its declared mana cards: rocks,
        mana creatures, and in titan-convergence Ugin, Eye of the Storms and
        Wayfarer's Bauble, which only fetches a land. The limit counts the
        cards that are lands on their front face alone. The hand can cast a
        card when it can pay the cost, by number and by colour, with no card
        drawn: from its lands, played one a turn as the deck plays them, and
        from the mana of its other sources cast this way. A land that enters
        tapped pays from the turn after, and a fetch land declared ``Fetch`` is
        one land it can find. Mana for spells of a kind pays for no other. A
        rock that is used up pays once.

        Known limit: a fetch land that a deck declares as a standing ``Land``
        is read as that declaration, as in the deck's games, not as the card.
        High: it makes any of its colours anew on each turn, where the land it
        finds may make one alone, so a source can count that the card would not
        cast. Low: it has the land types it ``stands_as`` alone, so an Aura
        that needs another type it could find does not count. The deck's notes
        say how often. It goes when one rule for fetch lands is decided.

        Decided by the owner on 2026-12-29, each with the place that turns it:
        - A hand with no land goes back (LEAST_LANDS).
        - A rock that is used up is a source too, not only what pays for one
          (``castable_sources``).
        - An Aura that adds mana to a land is a source where the hand can cast
          it on a land it enchants (``never_counted``).
        - A card that turns a mana into another and makes none is no source
          (``never_counted``, which holds each card's reason).
        - A land that is never played is no land (NeverPlayed; the deck's games
          turn with it).
        - A land that makes no mana is no source, nor is one that needs two
          others to (``is_source``): beside one other land it makes none. Its
          mana still pays for a source once the others are out. Both are among
          the MOST_LANDS, and lands where a paid mulligan bottoms one.

        Assumed, stated to the owner and theirs to reverse:
        - A deployed card that makes mana (``ManaDeck.deployed_mana``) is a
          source (``never_counted``).
        - Each source is judged alone, on the line of play that is best for it:
          two that no one line casts both count (``OpeningHand.castable``).

        Any turn will do, and a land of two faces is either.

        Not seen, each a floor: a card drawn, the mana of a card
        ``never_counted``, the land a cast card would find, what a reducer or
        the commander out would take off or add, and a creature whose mana grows
        waited for with nothing else to cast. Not seen either: opponents."""
        lands = [card for card in game.hand if card in game.cards.land_set]

        def castable():
            sources = self.castable_sources(game)
            return sum(card in sources for card in game.hand)
        return goes_back(sum(card in self.source_lands for card in lands),
                         sum(game.cards.is_a(card, "Land") for card in lands), castable)

    def bottom_cards(self, game, count: int) -> list[str]:
        """The cards a paid mulligan bottoms: the ones that are neither a land
        nor a mana source as ``should_mulligan`` counts them, a rock that the
        hand cannot cast among them, highest mana value first. Only when those
        run out are the rest ranked, every land among the lands: a hand of
        five or more gives up its lands next, the
        land drop's lowest first, then its other sources, highest mana value
        first; any other hand those before its lands."""
        land_set, castable = game.cards.land_set, self.castable_sources(game)

        def by_value(cards):
            return sorted(cards, key=game.cards.mana_value, reverse=True)
        bottom = by_value(c for c in game.hand if c not in land_set and c not in castable)
        if len(bottom) < count:
            lands = sorted((c for c in game.hand if c in land_set), key=lambda c: self.land_rank(game, c))
            others = by_value(c for c in game.hand if c in castable)
            bottom += lands + others if len(lands) >= 5 else others + lands
        return bottom[:count]

    def commander_mulligan(self, decklist: list[str], metadata: dict, land_set: set[str]):
        """A game with its opening hand kept."""
        self.check_card_data(decklist, metadata)
        return self._deal(decklist, self.cards_of(decklist, metadata, land_set))

    def check_card_data(self, decklist: list[str], metadata: dict) -> None:
        """Every card, the commander the deck names included, has an entry in
        the card data with its type lines (``type_line_fault``) and no mana
        cost that is not text (``mana_cost_fault``), read here or not. Each
        entry point (a run, an opening hand, the command line) calls it before
        it reads the card data: a card with no type line stops there rather
        than being read as no land and of no kind."""
        for name in dict.fromkeys([*decklist, *([self.deck.commander] if self.deck.commander else [])]):
            entry = metadata.get(name)
            if fault := type_line_fault(entry) or mana_cost_fault(entry):
                raise ValueError(f"{name}: {fault}")

    def _deal(self, decklist: list[str], cards: CardFacts):
        """Commander mulligan: the first is free, then London. ``cards`` come
        from ``cards_of`` with this decklist, which is not checked here."""
        for attempt in range(MAX_MULLIGANS + 1):
            library = list(decklist)
            random.shuffle(library)
            game = self.new_game(library, cards)
            game.draw(7)
            if not self.should_mulligan(game):
                break
        game.mulligan_attempt = attempt
        if attempt > 1:
            for card in self.bottom_cards(game, attempt - 1):
                game.hand.remove(card)
                game.library.insert(0, card)     # draws pop the other end
        return game

    # Runs

    def run_simulation(self, decklist: list[str], metadata: dict, num_games: int = NUM_GAMES) -> dict:
        """``num_games`` games as one record."""
        self.check_card_data(decklist, metadata)
        land_set = {name for name in decklist if self.is_land(name, metadata)}
        for name in sorted(land_set):
            self.land(name)                  # before the first shuffle, drawn or not
        cards = self.cards_of(decklist, metadata, land_set)
        record = new_record(self.deck)
        for _ in range(num_games):
            game = self._deal(decklist, cards)
            record["mulligan_attempts"][game.mulligan_attempt] += 1
            record["hand_land_counts"][sum(card in cards.land_set for card in game.hand)] += 1
            self.play(game, record)
        return record

    def merge_stats(self, chunks: list[dict]) -> dict:
        """One record from the records of parallel chunks, in chunk order."""
        merged = new_record(self.deck)
        for chunk in chunks:
            for key, whole in merged.items():
                if isinstance(whole, Counter):
                    whole.update(chunk[key])
                elif isinstance(whole, dict):
                    for t in whole:
                        whole[t] += chunk[key][t]
                else:
                    merged[key] = whole + chunk[key]
        return merged

    def run_chunk(self, args: tuple) -> dict:
        """The exporter's worker: (decklist, metadata, games)."""
        return self.run_simulation(*args)

    def main(self, deck_name: str, commander: str):
        """The deck module's command line: figures on the console, off as many
        games as --games says, or, with --json, the exporter's
        simulation.json, off the exporter's own number of games. The names are
        for its texts; the arguments are read before any file."""
        parser = argparse.ArgumentParser(
            description=f"Monte Carlo mana base simulation for {deck_name} ({commander})")
        parser.add_argument("--json", action="store_true",
                            help="Write simulation.json instead of console output")
        parser.add_argument("--games", type=games_argument, default=NUM_GAMES,
                            help=f"Games the console output is read off (default: {NUM_GAMES}); not read with --json")
        args = parser.parse_args()
        folder = PROJECT_ROOT / "data" / "commanders" / self.deck.deck_id
        deck_data = json.loads((folder / "deck.json").read_text())
        metadata = json.loads((PROJECT_ROOT / "data" / "card-metadata.json").read_text())

        print(f"Building {commander} decklist...")
        decklist = self.build_decklist(deck_data)
        print(f"Decklist: {len(decklist)} cards")
        self.check_card_data(decklist, metadata)
        classified = self.classify_cards(decklist, metadata)
        modal = sum(self.has_land_back(metadata.get(name, {})) for name in classified["lands"])
        print(f"Lands: {len(classified['lands'])} (incl. {modal} MDFCs), "
              f"rocks: {len(classified['rocks'])}, spells: {len(classified['spells'])}")

        if args.json:
            import export_simulation_results as exporter
            export = exporter.DECK_MAP[self.deck.deck_id][1]
            result = export(metadata)
            if not exporter.validate_output(result, self.deck.deck_id):
                raise ValueError(f"{export.__name__} produced invalid simulation output")
            text = json.dumps(result, indent=2)
            (folder / "simulation.json").write_text(text)
            print(f"Written: {folder / 'simulation.json'}")
            print(f"Size: {len(text) / 1024:.1f} KB")
            return

        workers = os.cpu_count() or 4
        print(f"Running {args.games:,} game simulations ({workers} workers)...")
        sizes = [args.games // workers + (i < args.games % workers) for i in range(workers)]
        with multiprocessing.Pool(workers) as pool:
            stats = self.merge_stats(pool.map(self.run_chunk, [(decklist, metadata, n) for n in sizes]))
        turns = range(1, NUM_TURNS + 1)
        print(f"\n--- Results ({args.games:,} games) ---")
        print("  Median mana: " + ", ".join(f"T{t} {statistics.median(stats['mana_by_turn'][t]):g}" for t in turns))
        print(f"  Kept first hand: {stats['mulligan_attempts'][0] / args.games * 100:.1f}%")
        print("  Commander payable by turn: "
              + ", ".join(f"T{t} {stats['commander_by_turn'][t] / args.games * 100:.1f}%" for t in turns))
        if stats["commander_castable_turn"]:
            print(f"  Commander median turn: {statistics.median(stats['commander_castable_turn']):g}")
        for key, figure in self.deck.figures.items():
            print(f"  {key}: " + ", ".join(
                f"T{t} {statistics.median(stats[key][t]):g}" if figure is Figure.KIND_OUT
                else f"T{t} {stats[key][t] / args.games * 100:.1f}%" for t in turns))


class ManaEngine(Simulation):
    """The simulation of a deck whose turns the engine plays."""

    def __init__(self, deck: ManaDeck):
        super().__init__(deck)
        self.commander = cost_of(deck.parse_mana_cost(deck.commander_cost))
        self.commander_off = ((cost_of(deck.parse_mana_cost(deck.commander_less.off)),)
                              if deck.commander_less else ())       # for each creature
        # What each mana card makes, whatever else is out.
        makes = {name: card.makes for table in (deck.lands, deck.rocks, deck.creatures) for name, card in table.items()
                 if not isinstance(card, CreatureColours)}
        self.copies = {name for name, made in makes.items() if isinstance(made, Copies)}
        # The types a land makes a mana for each land of, and how many less; the types a creature adds mana to.
        self.per_type = {name: (made.types, made.less) for name, made in makes.items() if isinstance(made, PerType)}
        self.adds = {name: card.types for name, card in deck.creatures.items() if isinstance(card, AddsToLands)}
        self.enchants = {name: card.enchants for name, card in deck.creatures.items() if isinstance(card, LandAura)}
        # Of the creatures table, the cards that are not tapped for the mana they make (AddsToTaps adds none to it).
        self.taps_nothing = {*self.enchants, *(name for name, card in deck.creatures.items()
                                               if isinstance(card, Creature) and card.grows)}
        makes.update({name: makes[name].makes for name in self.per_type})
        self.makes = {name: () if name in self.copies else pool_of(made)
                      for name, made in {**makes, **deck.deployed_mana}.items()}
        # A land of two faces: the mana of each, and in the hand one mana of either.
        self.faces = {name: (pool_of(land.makes), pool_of(land.back)) for name, land in deck.lands.items() if land.back}
        self.makes.update({name: (front | back,) for name, ((front,), (back,)) in self.faces.items()})
        # The mana restricted to spells of a kind, a mark for each card that makes some.
        self.restricted: tuple[Restricted, ...] = ()
        for name, card in {**deck.lands, **deck.creatures}.items():
            if only := getattr(card, "only_for", None):
                (of_none,), mark = self.makes[name], RESTRICTED << len(self.restricted)
                of_kind = (of_none | pool_of(only.makes)[0]) & COLOURED
                each = Restricted((of_kind if only.counted else of_none) | mark, of_kind | mark, of_none | mark,
                                  tuple(only.kind.split()))
                self.makes[name], self.restricted = (each.counted,), (*self.restricted, each)
        self.of_none = {each.counted: each.of_none for each in self.restricted}
        # The mana for spells of a kind alone, marked as that is; its mark -> the words of the kind.
        self.spent_on: dict[int, tuple[str, ...]] = {}
        for name, card in deck.creatures.items():
            if kind := getattr(card, "spent_on", ""):
                mark = RESTRICTED << len(self.restricted) + len(self.spent_on)
                self.makes[name] = tuple(mana | mark for mana in self.makes[name])
                self.spent_on[mark] = tuple(kind.split())
        self.reducers = {name: cost_of(deck.parse_mana_cost(off)) for name, off in deck.reducers.items()}
        self.rock_costs = {name: cost_of(deck.parse_mana_cost(rock.cost)) for name, rock in deck.rocks.items()}
        self.sources = deck.counted_sources
        # A land's richer mana and its condition; the mana it is placed as; a type granted and the bit of its colour.
        self.richer = {name: (pool_of(land.richer[0]), land.richer[1])
                       for name, land in deck.lands.items() if land.richer}
        self.placed_as = {name: pool_of(land.placed_as) for name, land in deck.lands.items() if land.placed_as}
        self.grants = {name: (land.grants[0], BIT[land.grants[1]]) for name, land in deck.lands.items() if land.grants}
        self.leaves = {name: land.turns for name, land in deck.lands.items() if land.turns}
        self.waiting = {name for name, (_, condition) in self.richer.items() if isinstance(condition, NeedsOtherMana)}
        # What each land could produce, whatever its condition: nothing for a land that copies or a fetch land.
        self.could_make = {name: bits_of((self.richer[name][0] if name in self.richer else self.makes[name])
                                         + pool_of(land.could)
                                         + pool_of(land.only_for.makes if land.only_for else ""))
                           for name, land in deck.lands.items()}
        # The deck's lands of the types each search, condition and fetch land names, and its basic lands.
        named = ["Basic", *(search.finds for search in deck.searches.values())]
        named += [land.entry.types for land in deck.lands.values() if isinstance(land.entry, NeedsLand | NeedsInHand)]
        named += [condition.types for _, condition in self.richer.values()
                  if isinstance(condition, NeedsLand | EnteredOrLand)]
        named += [land.finds for land in deck.lands.values() if isinstance(land, Fetch)]
        named += [types for types, _ in self.per_type.values()] + [*self.adds.values(), *self.enchants.values()]
        self.of_types = {types: deck.lands_of(types) for types in named}
        # The same of the lands out, those that stand as one of the types among them.
        self.out_of_types = {types: lands | {name for name, land in deck.lands.items()
                                             if not set(types.split()).isdisjoint(land.stands_as.split())}
                             for types, lands in self.of_types.items()}
        # Of the record: each colour's bit and two keys; whether a figure turns on the points paying for the commander.
        self.by_colour = [(BIT[colour], f"{colour.lower()}_by_turn", f"zero_{colour.lower()}_by_turn")
                          for colour in deck.colours]
        self.by_point = any(isinstance(figure, Figure) and figure is not Figure.CREATURE_ON_TOP
                            for figure in deck.figures.values())

    # Facts

    def enters_tapped(self, name: str, others: list[str], turn: int, commander_out: bool, hand: list[str]) -> bool:
        match self.land(name).entry:
            case Untapped():
                return False
            case Tapped():
                return True
            case NeedsLand() as condition:
                return not self.meets(condition, others)
            case NeedsOtherLands(count):
                return len(others) < count
            case AtMostOtherLands(count):
                return len(others) > count
            case FromTurn(first):
                return turn < first
            case NeedsCommander():
                return not commander_out
            case NeedsInHand(types):
                return self.of_types[types].isdisjoint(hand)

    def meets(self, condition: NeedsLand, lands: list[str]) -> bool:
        """Whether the lands out are enough of its types."""
        return len(self.of_type(condition.types, lands)) >= condition.count

    def of_type(self, types: str, lands: list[str]) -> list[str]:
        """The lands out of one of ``types``, those they are granted and those
        they stand as among them."""
        if self.grants and any(land in self.grants and self.grants[land][0] in types.split() for land in lands):
            return lands
        return [land for land in lands if land in self.out_of_types[types]]

    def parse_mana_cost(self, mana_cost: str) -> dict:
        return self.deck.parse_mana_cost(mana_cost)

    @property
    def rock_defs(self) -> dict:
        """The mana values of the rocks that make mana, under the name every
        deck module has."""
        return {name: {"cmc": cost.total} for name, cost in self.rock_costs.items()
                if not isinstance(self.deck.rocks[name], AddsToTaps)}

    # Mulligan

    def cards_of(self, decklist: list[str], metadata: dict, land_set: set[str]) -> Cards:
        """What ``_deal`` takes beside a decklist, off card data that
        ``check_card_data`` passed. Two copies of a card whose mana is all of
        one colour, or of a land of two faces, stop here, before the first
        shuffle. A card declared ``NeverPlayed`` is no land in a game."""
        for name in self.deck.of_one_colour:
            if decklist.count(name) > 1:
                raise self.deck.refusal(f"{name} is in the decklist {decklist.count(name)} times: the mana of one "
                                        "copy alone can be of one colour")
        for name in self.faces:
            if decklist.count(name) > 1:
                raise self.deck.refusal(f"{name} is in the decklist {decklist.count(name)} times: one copy alone can "
                                        "be played as one of two faces")
        played = {name for name in land_set if not isinstance(self.deck.lands.get(name), NeverPlayed)}
        return Cards(self.deck, metadata, played, self.restricted, self.spent_on)

    def new_game(self, library: list[str], cards: Cards) -> Game:
        return Game(self, library, cards)

    def castable_sources(self, game: Game) -> set[str]:
        """The hand's sources beside its lands (``should_mulligan``)."""
        return set() if self.sources.isdisjoint(game.hand) else OpeningHand(game).castable()

    def land_rank(self, game: Game, name: str) -> tuple[int, str]:
        return game.land_rank(name)

    # Statistics

    def castable(self, game: Game) -> bool:
        """Whether a point of the turn pays for a spell in the hand then. Every
        cost in that hand is read, so one that is not priced stops the run
        beside a payable one; a card with no cost is passed over."""
        for point in game.points:
            costs = [(card, game.cards.price(card, cost, point.offs)) for card in point.hand
                     if (cost := game.cards.spell(card)) is not None]
            if any(game.cards.pay(card, point.pool, cost) is not None for card, cost in costs):
                return True
        return False

    def play(self, game: Game, record: dict) -> None:
        """A turn is read at its points: the total and each colour at their own
        highest, a cost payable at one."""
        cards, commander_turn, curve_out = game.cards, None, True
        for t in range(1, NUM_TURNS + 1):
            game.play_turn(t)
            pools = {point.pool for point in game.points}
            record["mana_by_turn"][t].append(max(map(len, pools)))
            for bit, by_turn, without in self.by_colour:
                most = max([len([mana for mana in pool if mana & bit]) for pool in pools])
                record[by_turn][t].append(most)
                record[without][t] += most == 0
            # The points that pay for the commander, read while a figure turns on them.
            paying = [point for point in game.points if cards.pay(None, point.pool, point.commander) is not None
                      ] if self.by_point or commander_turn is None else []
            if commander_turn is None and paying:
                commander_turn = t
            record["commander_by_turn"][t] += commander_turn is not None
            castable = self.castable(game)
            record["castable_spell_by_turn"][t] += castable
            curve_out = curve_out and (castable or t > 4)
            if t in record["tapped_land_turns"]:
                record["tapped_land_turns"][t] += game.land_drop in game.tapped
            for key, figure in self.deck.figures.items():
                match figure:
                    case Figure.KIND_OUT:
                        record[key][t].append(game.points[-1].kind_out)
                    case Figure.COMMANDER_NOW:
                        record[key][t] += bool(paying)
                    case Figure.COMMANDER_AND_KIND:
                        record[key][t] += any(point.kind_out for point in paying)
                    case PayoffsCast(least):
                        record[key][t] += len(game.payoffs) >= least
                    case Figure.CREATURE_ON_TOP:
                        record[key][t] += bool(game.library) and cards.is_a(game.library[-1], "Creature")
        if commander_turn is not None:
            record["commander_castable_turn"].append(commander_turn)
        record["curve_out_games"] += curve_out
