"""The mana simulation's shared engine (anvil-chorus, broodfire-hatchery and
stampede-acres).

A deck module declares its facts as a ``ManaDeck`` and binds a ``ManaEngine``
to it. The engine owns the turn, the payment, the mulligan and the
statistics, and names no card. The hand-read mana table
(tests/fixtures/goldfish_mana.json) checks a deck's declaration from outside:
nothing here or in a deck module may read it.
"""

import argparse
import json
import multiprocessing
import os
import random
import re
import statistics
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass, field, fields
from enum import Enum
from pathlib import Path
from types import MappingProxyType
from typing import NamedTuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent
NUM_GAMES = 100_000
NUM_TURNS = 10
MAX_MULLIGANS = 2          # the first is free, the second bottoms one card


# --- The deck declaration ---

# Two notations, each a text of words. Mana: one word a mana, holding the
# colours it may be, or "C": "C C" is two colourless mana, "RG" one mana, red
# or green. Land types: "Mountain Plains"; a basic land has the type "Basic"
# too. Where a rule or a search names several types, any one of them will do.


@dataclass(frozen=True)
class Untapped:
    """Enters untapped."""


@dataclass(frozen=True)
class Tapped:
    """Enters tapped."""


@dataclass(frozen=True)
class NeedsLand:
    """Enters tapped unless ``count`` lands of ``types`` are on the
    battlefield."""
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


Entry = Untapped | Tapped | NeedsLand | NeedsOtherLands | AtMostOtherLands | FromTurn


@dataclass(frozen=True)
class Land:
    """``makes``: the one mana it taps for. ``rank``: what the deck adds to
    its place in the land drop, which is 2 for each colour it makes and 10
    when it would enter untapped; the highest is played. ``types``: the land
    types a rule or a search can name."""
    makes: str
    rank: int
    entry: Entry = Untapped()
    types: str = ""


@dataclass(frozen=True)
class Rock:
    """An artifact that makes ``makes`` from the moment it is paid for."""
    cost: str
    makes: str


@dataclass(frozen=True)
class Creature:
    """A creature, cast at its printed cost, that makes ``makes`` from the
    turn after."""
    makes: str


class Goes(Enum):
    """Where a land a search finds goes."""
    TAPPED = "onto the battlefield tapped"
    BATTLEFIELD = "onto the battlefield, by its own entry rule"
    HAND = "to the hand; the turn's land drop when none was made"
    WAIT = "to the hand, not played this turn"


@dataclass(frozen=True)
class LandSearch:
    """A card, cast at its printed cost while the library holds a land of the
    types ``finds``, that takes one out for each entry of ``goes``, in
    order."""
    finds: str
    goes: tuple[Goes, ...]


@dataclass(frozen=True)
class Rules:
    """How the simulation plays where the decks' modules differ: a choice,
    not a fact of a card. No default: each deck states each."""
    colourless_first: bool      # generic takes colourless mana before that of one colour, else as they stand
    most_lands: int             # a hand with more lands is mulliganed
    searches_a_turn: int        # land searches cast a turn, at most
    searches_are_spells: bool   # a land search in the hand counts as a castable spell


def is_count(number) -> bool:
    """Whether ``number`` is a whole number of 1 or more."""
    return type(number) is int and number > 0


@dataclass(frozen=True)
class ManaDeck:
    """One deck's facts. ``colours``: those of its coloured symbols and of its
    record, in the order WUBRG. A turn casts ``rocks`` then ``searches`` in
    the order written, each at most once, then ``creatures``, the cheapest
    first. A declaration the engine cannot play is refused here, before any
    game, and the checked tables are read-only copies."""
    deck_id: str
    colours: str
    commander_cost: str
    rules: Rules
    lands: Mapping[str, Land]
    rocks: Mapping[str, Rock]
    searches: Mapping[str, LandSearch]
    creatures: Mapping[str, Creature] = field(default_factory=dict)

    def __post_init__(self):
        for table in ("lands", "rocks", "searches", "creatures"):
            object.__setattr__(self, table, MappingProxyType(dict(getattr(self, table))))
        if not self.colours or self.colours != "".join(c for c in "WUBRG" if c in self.colours):
            raise self.refusal(f"{self.colours!r} is no list of colours in the order WUBRG")
        rules = self.rules
        if not (isinstance(rules, Rules) and is_count(rules.most_lands) and is_count(rules.searches_a_turn)
                and type(rules.colourless_first) is type(rules.searches_are_spells) is bool):
            raise self.refusal(f"{rules} is not read")
        self.check_typed_cost("the commander", self.commander_cost)
        for name, tables in Counter([*self.lands, *self.rocks, *self.searches, *self.creatures]).items():
            if tables > 1:
                raise self.refusal(f"{name} is in more than one table")
        for name, land in self.lands.items():
            if not (isinstance(land, Land) and self.reads_mana(land.makes) and len(land.makes.split()) == 1
                    and type(land.rank) is int and isinstance(land.types, str)):
                raise self.refusal(f"{name}: {land} is not read")
        for name, land in self.lands.items():
            if not self.reads_entry(land.entry):
                raise self.refusal(f"{name}: {land.entry} is not read")
        for name, rock in self.rocks.items():
            if not (isinstance(rock, Rock) and self.reads_mana(rock.makes)):
                raise self.refusal(f"{name}: {rock} is not read")
            self.check_typed_cost(name, rock.cost)
        for name, search in self.searches.items():
            if not (isinstance(search, LandSearch) and self.reads_types(search.finds)
                    and isinstance(search.goes, tuple) and search.goes
                    and all(isinstance(goes, Goes) for goes in search.goes)):
                raise self.refusal(f"{name}: {search} is not read: it finds land types of the deck, "
                                   "and each land goes where Goes says")
        for name, creature in self.creatures.items():
            if not (isinstance(creature, Creature) and self.reads_mana(creature.makes)):
                raise self.refusal(f"{name}: {creature} is not read")

    def __reduce__(self):
        """How a worker process gets it: a read-only table cannot be sent, so
        its cards are, and the declaration is checked again there."""
        return ManaDeck, tuple(dict(value) if isinstance(value, MappingProxyType) else value
                               for value in (getattr(self, each.name) for each in fields(self)))

    def reads_mana(self, makes: str) -> bool:
        """Whether ``makes`` is mana, each of it colourless or of the deck's
        colours."""
        return isinstance(makes, str) and bool(makes.split()) and all(
            word == "C" or len(set(word)) == len(word) and set(word) <= set(self.colours) for word in makes.split())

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
            case NeedsOtherLands(number) | AtMostOtherLands(number) | FromTurn(number):
                return is_count(number)
        return False

    def check_typed_cost(self, name: str, cost: str):
        """A cost written in the declaration is symbols and nothing else: one
        half, no {X}, which would count 0, and no hybrid symbol of which
        neither colour is the deck's: the deck makes no mana of another
        colour (``reads_mana``), so nothing would pay it."""
        if not re.fullmatch(r"(\{[^{}]+\})+", cost) or "//" in cost or "{X}" in cost:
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


# --- The record ---


def new_record(deck: ManaDeck) -> dict:
    """What a run returns: the one contract the exporter and the tests read.
    By turn (1 to NUM_TURNS): lists hold one figure a game, integers count
    games."""
    def lists():
        return {t: [] for t in range(1, NUM_TURNS + 1)}

    def counts():
        return {t: 0 for t in range(1, NUM_TURNS + 1)}
    return {
        "mana_by_turn": lists(),                     # the turn's highest total
        # For each of the deck's colours: the turn's highest count of it; none of it that turn.
        **{f"{colour.lower()}_by_turn": lists() for colour in deck.colours},
        **{f"zero_{colour.lower()}_by_turn": counts() for colour in deck.colours},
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
# colourless. A pool is the mana to spend, in the order its sources stand.
BIT = {symbol: 1 << place for place, symbol in enumerate("WUBRGC")}
COLOURED, COLOURLESS = sum(BIT[colour] for colour in "WUBRG"), BIT["C"]
Pool = tuple[int, ...]


def pool_of(makes: str) -> Pool:
    """The mana a declaration's text writes."""
    return tuple(sum(BIT[symbol] for symbol in word) for word in makes.split())


class Cost(NamedTuple):
    generic: int
    pips: tuple[int, ...]       # the coloured symbols, by colour in the order WUBRG
    hybrid: tuple[int, ...]     # the hybrid symbols in the order printed, each the bits of its two colours

    @property
    def total(self) -> int:
        return self.generic + sum(self.pips) + len(self.hybrid)


def pay(pool: Pool, cost: Cost, colourless_first: bool) -> Pool | None:
    """What is left after ``cost``, or None when this rule cannot pay it. Each
    coloured symbol in turn: the colour with the fewest sources for what it
    still needs, from the source of the fewest colours. Then each hybrid
    symbol, from the source of the fewest colours that makes one of its two.
    Then generic, from the sources of the fewest colours. Among equals the
    first: of colours in the order WUBRG, of sources as they stand.

    Known limit: nothing paid is taken back, so a payable cost that mixes
    coloured and hybrid symbols, or two hybrid pairs, can be refused
    ({R/G}{G}{G/W} from Forest, Forest, Mountain); no card of these decks has
    one."""
    if len(pool) < cost.total:
        return None
    left, needed = list(pool), list(cost.pips)

    def sources(colour):
        return [mana for mana in left if mana & 1 << colour]
    for _ in range(sum(needed)):
        scarcest = min((colour for colour, need in enumerate(needed) if need),
                       key=lambda colour: len(sources(colour)) / needed[colour])
        if not sources(scarcest):
            return None
        left.remove(min(sources(scarcest), key=int.bit_count))
        needed[scarcest] -= 1
    for either in cost.hybrid:
        fits = [mana for mana in left if mana & either]
        if not fits:
            return None
        left.remove(min(fits, key=int.bit_count))
    left.sort(key=lambda mana: (colourless_first and mana != COLOURLESS, mana.bit_count()))
    return tuple(left[cost.generic:])


# --- The game ---


class Cards:
    """The costs of a run's cards, read off the card data when a game first asks
    and kept: what a mana card costs and, apart from it, what a castable spell
    costs (a mana creature's, and a land search's that counts as a spell, are
    kept as both)."""

    def __init__(self, deck: ManaDeck, metadata: dict, land_set: set[str]):
        self.deck, self.metadata, self.land_set = deck, metadata, land_set
        self.printed: dict[str, Cost] = {}
        self.spells: dict[str, Cost | None] = {}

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
        """What a card that counts as a castable spell costs: no land, rock or
        (Rules.searches_are_spells) land search, with a cost that takes mana
        or holds {X}. None for any other card, one paid with life alone
        included (a known limit)."""
        if name not in self.spells:
            cost = self.metadata.get(name, {}).get("mana_cost")
            if (not cost or name in self.land_set or name in self.deck.rocks
                    or name in self.deck.searches and not self.deck.rules.searches_are_spells):
                self.spells[name] = None
            else:
                symbols = self.deck.parse_mana_cost(cost)
                self.spells[name] = cost_of(symbols) if symbols["total"] or symbols["X"] else None
        return self.spells[name]


def cost_of(symbols: dict) -> Cost:
    """A parsed cost, as ``pay`` takes it."""
    return Cost(symbols["generic"], tuple(symbols.get(colour, 0) for colour in "WUBRG"),
                tuple(sum(BIT[colour] for colour in either) for either in symbols["hybrid"]))


class Point(NamedTuple):
    """A moment of a turn at which its mana is counted: after the land drop,
    and after each mana card paid for."""
    pool: Pool
    hand: tuple[str, ...]


class Game:
    """One game's zones, from a shuffled library."""

    def __init__(self, engine: "ManaEngine", decklist: list[str], cards: Cards):
        self.engine, self.deck, self.cards = engine, engine.deck, cards
        self.library = list(decklist)
        random.shuffle(self.library)
        self.hand: list[str] = []
        self.lands: list[str] = []
        self.tapped: set[int] = set()        # indices into lands
        self.rocks: list[str] = []
        self.creatures: list[str] = []
        self.turn = 1
        self.land_drop: int | None = None    # this turn's, an index into lands
        self.points: list[Point] = []        # this turn's
        self.mulligan_attempt = 0

    def draw(self, n: int = 1):
        for _ in range(n):
            if self.library:
                self.hand.append(self.library.pop())

    def enters_tapped(self, name: str) -> bool:
        return self.engine.enters_tapped(name, self.lands, self.turn)

    def land_rank(self, name: str) -> tuple[int, str]:
        """The land drop's order, ties broken by name."""
        rank = self.engine.land(name).rank + 2 * (self.engine.makes[name][0] & COLOURED).bit_count()
        return 10 * (not self.enters_tapped(name)) + rank, name

    def put_land(self, name: str, tapped: bool) -> Pool:
        """Returns the mana the land adds to the turn's."""
        self.lands.append(name)
        if tapped:
            self.tapped.add(len(self.lands) - 1)
        return () if tapped else self.engine.makes[name]

    def play_land(self, name: str) -> Pool:
        self.land_drop = len(self.lands)
        return self.put_land(name, self.enters_tapped(name))

    def pool(self) -> Pool:
        """The mana the battlefield makes before the turn's cards are cast."""
        untapped = [name for i, name in enumerate(self.lands) if i not in self.tapped]
        return tuple(mana for name in untapped + self.rocks + self.creatures for mana in self.engine.makes[name])

    def play_turn(self, turn: int):
        # Turn 1 draws too: in a four-player free-for-all no player skips the
        # draw step of their first turn (CR 103.8c).
        self.draw()
        self.turn = turn
        self.tapped.clear()
        self.points, self.land_drop = [], None
        in_hand = [card for card in self.hand if card in self.cards.land_set]
        if in_hand:
            land = max(in_hand, key=self.land_rank)
            self.hand.remove(land)
            self.play_land(land)
        self.point(self.pool())
        for name in self.deck.rocks:
            if name in self.hand and (left := self.cast(name, self.engine.rock_costs[name])) is not None:
                self.rocks.append(name)
                self.point(left + self.engine.makes[name])
        self.cast_searches()
        for name in sorted((name for name in self.hand if name in self.deck.creatures),
                           key=lambda name: (self.cards.printed_cost(name).total, name)):
            if (left := self.cast(name, self.cards.printed_cost(name))) is not None:
                self.creatures.append(name)
                self.point(left)

    def point(self, pool: Pool):
        self.points.append(Point(pool, tuple(self.hand)))

    def cast(self, name: str, cost: Cost) -> Pool | None:
        """Pay for a mana card in the hand from the turn's last point; what is
        left, or None when it stays in the hand."""
        left = pay(self.points[-1].pool, cost, self.deck.rules.colourless_first)
        if left is not None:
            self.hand.remove(name)
        return left

    def cast_searches(self):
        """One with nothing to find stays in the hand."""
        cast = 0
        for name, search in self.deck.searches.items():
            if name not in self.hand or cast == self.deck.rules.searches_a_turn:
                continue
            cost = self.cards.printed_cost(name)
            if (not self.engine.of_types[search.finds].isdisjoint(self.library)
                    and (left := self.cast(name, cost)) is not None):
                cast += 1
                self.point(left + self.search(search))

    def search(self, search: LandSearch) -> Pool:
        """Resolve a land search; returns the mana of the lands it lets us
        play now."""
        made: Pool = ()
        for goes in search.goes:
            found = self.find(search.finds)
            if found is None:
                break
            if goes is Goes.TAPPED:
                made += self.put_land(found, True)
            elif goes is Goes.BATTLEFIELD:
                made += self.put_land(found, self.enters_tapped(found))
            elif goes is Goes.HAND and self.land_drop is None:
                made += self.play_land(found)
            else:
                self.hand.append(found)
        return made

    def find(self, types: str) -> str | None:
        """Take a land of ``types`` out of the library: one that would enter
        untapped before one that would not, then the most colours the lands
        and rocks out do not make, then the most colours, then the nearest to
        the bottom. The library is not shuffled afterwards."""
        found = dict.fromkeys(card for card in self.library if card in self.engine.of_types[types])
        if not found:
            return None
        out = 0
        for name in self.lands + self.rocks:
            for mana in self.engine.makes[name]:
                out |= mana

        def worth(name):
            colours = self.engine.makes[name][0] & COLOURED
            return not self.enters_tapped(name), (colours & ~out).bit_count(), colours.bit_count()
        best = max(found, key=worth)
        self.library.remove(best)
        return best


# --- The engine ---


class ManaEngine:
    """A deck's mana simulation: its bound methods are the functions the
    exporter and the tests call on a deck module."""

    def __init__(self, deck: ManaDeck):
        self.deck = deck
        self.makes = {name: pool_of(card.makes)
                      for table in (deck.lands, deck.rocks, deck.creatures) for name, card in table.items()}
        self.rock_costs = {name: cost_of(deck.parse_mana_cost(rock.cost)) for name, rock in deck.rocks.items()}
        # The deck's lands of the types each search and each entry rule names.
        named = [search.finds for search in deck.searches.values()]
        named += [land.entry.types for land in deck.lands.values() if isinstance(land.entry, NeedsLand)]
        self.of_types = {types: deck.lands_of(types) for types in named}

    # Facts

    def land(self, name: str) -> Land:
        """A land with no entry stops the run."""
        if name not in self.deck.lands:
            raise self.deck.refusal(f"{name} has no land entry; "
                                    "read its mana and how it enters off its text and add them")
        return self.deck.lands[name]

    def enters_tapped(self, name: str, others: list[str], turn: int) -> bool:
        match self.land(name).entry:
            case Untapped():
                return False
            case Tapped():
                return True
            case NeedsLand(types, count):
                return sum(other in self.of_types[types] for other in others) < count
            case NeedsOtherLands(count):
                return len(others) < count
            case AtMostOtherLands(count):
                return len(others) > count
            case FromTurn(first):
                return turn < first

    def parse_mana_cost(self, mana_cost: str) -> dict:
        return self.deck.parse_mana_cost(mana_cost)

    @property
    def rock_defs(self) -> dict:
        """The rocks' mana values, under the name every deck module has."""
        return {name: {"cmc": cost.total} for name, cost in self.rock_costs.items()}

    @staticmethod
    def build_decklist(deck_data: dict) -> list[str]:
        cards = []
        for card in deck_data["decklist"]:
            quantity = card.get("quantity", 1)
            cards.extend([card["name"]] * quantity)
        return cards

    def classify_cards(self, decklist: list[str], metadata: dict) -> dict:
        """The composition the exporter publishes; a card with a land face is a land."""
        classified = {"lands": [], "rocks": [], "spells": []}
        for name in decklist:
            kind = ("rocks" if name in self.deck.rocks
                    else "lands" if "Land" in metadata.get(name, {}).get("type_line", "") else "spells")
            classified[kind].append(name)
        return classified

    # Mulligan

    def should_mulligan(self, hand: list[str], land_set: set[str]) -> bool:
        """At most one mana source (lands and rocks), or too many lands."""
        return (sum(card in land_set or card in self.deck.rocks for card in hand) <= 1
                or sum(card in land_set for card in hand) > self.deck.rules.most_lands)

    def bottom_cards(self, game: Game, count: int) -> list[str]:
        """The cards a paid mulligan bottoms: the ones that are no mana source,
        highest mana value first. Only when those run out are the rest ranked:
        a hand of five or more lands gives up its lands next, the land drop's
        lowest first, then its rocks; any other hand its rocks before its
        lands."""
        land_set = game.cards.land_set

        def by_value(cards):
            return sorted(cards, key=lambda c: game.cards.metadata.get(c, {}).get("cmc", 0), reverse=True)
        bottom = by_value(c for c in game.hand if c not in land_set and c not in self.deck.rocks)
        if len(bottom) < count:
            lands = sorted((c for c in game.hand if c in land_set), key=game.land_rank)
            rocks = by_value(c for c in game.hand if c not in land_set and c in self.deck.rocks)
            bottom += lands + rocks if len(lands) >= 5 else rocks + lands
        return bottom[:count]

    def commander_mulligan(self, decklist: list[str], metadata: dict, land_set: set[str]) -> Game:
        """A game with its opening hand kept."""
        return self.deal(decklist, Cards(self.deck, metadata, land_set))

    def deal(self, decklist: list[str], cards: Cards) -> Game:
        """Commander mulligan: the first is free, then London."""
        for attempt in range(MAX_MULLIGANS + 1):
            game = Game(self, decklist, cards)
            game.draw(7)
            if not self.should_mulligan(game.hand, cards.land_set):
                break
        game.mulligan_attempt = attempt
        if attempt > 1:
            for card in self.bottom_cards(game, attempt - 1):
                game.hand.remove(card)
                game.library.insert(0, card)     # draws pop the other end
        return game

    # Statistics

    def pays(self, point: Point, cost: Cost) -> bool:
        return pay(point.pool, cost, self.deck.rules.colourless_first) is not None

    def castable(self, game: Game) -> bool:
        """Whether a point of the turn pays for a spell in the hand then. Every
        cost in that hand is read, so one that is not priced stops the run
        beside a payable one; a card with no cost is passed over."""
        for point in game.points:
            costs = [cost for card in point.hand if (cost := game.cards.spell(card)) is not None]
            if any(self.pays(point, cost) for cost in costs):
                return True
        return False

    def run_simulation(self, decklist: list[str], metadata: dict, num_games: int = NUM_GAMES) -> dict:
        """``num_games`` games as one record. A turn is read at its points: the
        total and each colour at their own highest, a cost payable at one."""
        land_set = {name for name in decklist if "Land" in metadata.get(name, {}).get("type_line", "")}
        for name in sorted(land_set):
            self.land(name)                  # before the first shuffle, drawn or not
        cards = Cards(self.deck, metadata, land_set)
        record = new_record(self.deck)
        colours = [(BIT[colour], record[f"{colour.lower()}_by_turn"], record[f"zero_{colour.lower()}_by_turn"])
                   for colour in self.deck.colours]
        commander = cost_of(self.parse_mana_cost(self.deck.commander_cost))
        for _ in range(num_games):
            game = self.deal(decklist, cards)
            record["mulligan_attempts"][game.mulligan_attempt] += 1
            record["hand_land_counts"][sum(card in land_set for card in game.hand)] += 1
            commander_turn, curve_out = None, True
            for t in range(1, NUM_TURNS + 1):
                game.play_turn(t)
                record["mana_by_turn"][t].append(max(len(point.pool) for point in game.points))
                for bit, by_turn, without in colours:
                    most = max(sum(1 for mana in point.pool if mana & bit) for point in game.points)
                    by_turn[t].append(most)
                    without[t] += most == 0
                if commander_turn is None and any(self.pays(point, commander) for point in game.points):
                    commander_turn = t
                record["commander_by_turn"][t] += commander_turn is not None
                castable = self.castable(game)
                record["castable_spell_by_turn"][t] += castable
                curve_out = curve_out and (castable or t > 4)
                if t in record["tapped_land_turns"]:
                    record["tapped_land_turns"][t] += game.land_drop in game.tapped
            if commander_turn is not None:
                record["commander_castable_turn"].append(commander_turn)
            record["curve_out_games"] += curve_out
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

    # Runs

    def run_chunk(self, args: tuple) -> dict:
        """The exporter's worker: (decklist, metadata, games)."""
        return self.run_simulation(*args)

    def main(self, deck_name: str, commander: str):
        """The deck module's command line: figures on the console, or, with
        --json, the exporter's simulation.json. The names are for its texts;
        the arguments are read before any file."""
        parser = argparse.ArgumentParser(
            description=f"Monte Carlo mana base simulation for {deck_name} ({commander})")
        parser.add_argument("--json", action="store_true",
                            help="Write simulation.json instead of console output")
        args = parser.parse_args()
        folder = PROJECT_ROOT / "data" / "commanders" / self.deck.deck_id
        deck_data = json.loads((folder / "deck.json").read_text())
        metadata = json.loads((PROJECT_ROOT / "data" / "card-metadata.json").read_text())

        print(f"Building {commander} decklist...")
        decklist = self.build_decklist(deck_data)
        print(f"Decklist: {len(decklist)} cards")
        classified = self.classify_cards(decklist, metadata)
        print(f"Lands: {len(classified['lands'])} (incl. {sum('//' in name for name in classified['lands'])} MDFCs), "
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
        print(f"Running {NUM_GAMES:,} game simulations ({workers} workers)...")
        sizes = [NUM_GAMES // workers + (i < NUM_GAMES % workers) for i in range(workers)]
        with multiprocessing.Pool(workers) as pool:
            stats = self.merge_stats(pool.map(self.run_chunk, [(decklist, metadata, n) for n in sizes]))
        turns = range(1, NUM_TURNS + 1)
        print(f"\n--- Results ({NUM_GAMES:,} games) ---")
        print("  Median mana: " + ", ".join(f"T{t} {statistics.median(stats['mana_by_turn'][t]):g}" for t in turns))
        print(f"  Kept first hand: {stats['mulligan_attempts'][0] / NUM_GAMES * 100:.1f}%")
        print("  Commander payable by turn: "
              + ", ".join(f"T{t} {stats['commander_by_turn'][t] / NUM_GAMES * 100:.1f}%" for t in turns))
        if stats["commander_castable_turn"]:
            print(f"  Commander median turn: {statistics.median(stats['commander_castable_turn']):g}")
