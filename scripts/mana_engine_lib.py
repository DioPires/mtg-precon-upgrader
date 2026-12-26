"""The mana simulation's shared engine (pilot: anvil-chorus only).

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
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from types import MappingProxyType
from typing import NamedTuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent
NUM_GAMES = 100_000
NUM_TURNS = 10
MAX_MULLIGANS = 2          # the first is free, the second bottoms one card


# --- The deck declaration ---


@dataclass(frozen=True)
class Untapped:
    """Enters untapped."""


@dataclass(frozen=True)
class Tapped:
    """Enters tapped."""


@dataclass(frozen=True)
class NeedsLand:
    """Enters tapped unless one of ``names``, lands of the deck, is on the
    battlefield."""
    names: frozenset[str]


@dataclass(frozen=True)
class NeedsOtherLands:
    """Enters tapped while fewer than ``count`` other lands are out."""
    count: int


Entry = Untapped | Tapped | NeedsLand | NeedsOtherLands


@dataclass(frozen=True)
class Land:
    """``makes``: the one mana it taps for, the deck's colour or "C".
    ``rank``: its place in the land drop; the highest is played, and a land
    that would enter untapped ranks 10 higher."""
    makes: str
    rank: int
    entry: Entry = Untapped()


@dataclass(frozen=True)
class Rock:
    """An artifact that makes ``makes`` (one symbol a mana, "CC") from the
    moment it is paid for."""
    cost: str
    makes: str


class Goes(Enum):
    """Where a land a search finds goes."""
    TAPPED = "onto the battlefield tapped"
    HAND = "to the hand; the turn's land drop when none was made"
    WAIT = "to the hand, not played this turn"


@dataclass(frozen=True)
class LandSearch:
    """A card, cast at its printed cost, that takes one ``finds`` out of the
    library for each entry of ``goes``, in order."""
    finds: str
    goes: tuple[Goes, ...]


@dataclass(frozen=True)
class ManaDeck:
    """One deck's facts. ``colour``: the one its costs hold and its record
    reports. ``rocks`` then ``searches`` are cast in the order written, each
    at most once a turn. A declaration the engine cannot play is refused here,
    before any game, and the checked tables are read-only copies."""
    deck_id: str
    colour: str
    commander_cost: str
    lands: Mapping[str, Land]
    rocks: Mapping[str, Rock]
    searches: Mapping[str, LandSearch]

    def __post_init__(self):
        for table in ("lands", "rocks", "searches"):
            object.__setattr__(self, table, MappingProxyType(dict(getattr(self, table))))
        if self.colour not in tuple("WUBRG"):
            raise self.refusal(f"the engine plays one-colour decks, not {self.colour!r}")
        self.check_typed_cost("the commander", self.commander_cost)
        for name, tables in Counter([*self.lands, *self.rocks, *self.searches]).items():
            if tables > 1:
                raise self.refusal(f"{name} is in more than one table")
        for name, land in self.lands.items():
            if not (isinstance(land, Land) and land.makes in (self.colour, "C") and type(land.rank) is int
                    and self.reads_entry(land.entry)):
                raise self.refusal(f"{name}: {land} is not read")
        for name, rock in self.rocks.items():
            if not (isinstance(rock, Rock) and isinstance(rock.makes, str) and rock.makes
                    and set(rock.makes) <= {self.colour, "C"}):
                raise self.refusal(f"{name}: {rock} is not read")
            self.check_typed_cost(name, rock.cost)
        untapped = {name for name, land in self.lands.items() if land.entry == Untapped()}
        for name, search in self.searches.items():
            if not (isinstance(search, LandSearch) and search.finds in untapped
                    and isinstance(search.goes, tuple) and search.goes
                    and all(isinstance(goes, Goes) for goes in search.goes)):
                raise self.refusal(f"{name}: {search} is not read: it finds a land that enters untapped, "
                                   "and each one goes where Goes says")

    def __reduce__(self):
        """How a worker process gets it: a read-only table cannot be sent, so
        its cards are, and the declaration is checked again there."""
        return ManaDeck, (self.deck_id, self.colour, self.commander_cost,
                          dict(self.lands), dict(self.rocks), dict(self.searches))

    def reads_entry(self, entry: Entry) -> bool:
        match entry:
            case Untapped() | Tapped():
                return True
            case NeedsLand(names):
                return isinstance(names, frozenset) and bool(names) and names <= self.lands.keys()
            case NeedsOtherLands(count):
                return type(count) is int and count > 0
        return False

    def check_typed_cost(self, name: str, cost: str):
        """A cost written in the declaration is symbols and nothing else: one
        half, and no {X}, which would count 0."""
        if not re.fullmatch(r"(\{[^{}]+\})+", cost) or "//" in cost or "{X}" in cost:
            raise self.refusal(f"{name}: {cost!r} is no mana cost")
        self.parse_mana_cost(cost)

    @property
    def module(self) -> str:
        return "mana_simulation_" + self.deck_id.replace("-", "_")

    def refusal(self, why: str) -> ValueError:
        return ValueError(f"{self.module}: {why}")

    def parse_mana_cost(self, mana_cost: str) -> dict:
        """The front half's symbols: {3}{W} -> generic 3, W 1, total 4. {X}
        counts 0; a Phyrexian symbol is paid with 2 life (owner decision
        2026-11-30); any other symbol stops the run."""
        result = {"generic": 0, self.colour: 0, "total": 0, "X": False}
        if "//" in mana_cost:
            mana_cost = mana_cost.split("//")[0].strip()
        for symbol in re.findall(r"\{([^}]+)\}", mana_cost):
            if symbol == "X":
                result["X"] = True
            elif symbol.isdigit():
                result["generic"] += int(symbol)
            elif symbol == self.colour:
                result[symbol] += 1
            elif not re.fullmatch(r"[WUBRG]/P", symbol):
                raise self.refusal(
                    f"{{{symbol}}} in {mana_cost} is not priced here: this module reads "
                    f"numbers, {{X}}, {self.colour} and Phyrexian symbols (2 life); "
                    "a two-colour hybrid symbol is read in mana_simulation_perpetual_bloom.py")
        result["total"] = result["generic"] + result[self.colour]
        return result


# --- The record ---


def new_record(colour: str) -> dict:
    """What a run returns: the one contract the exporter and the tests read.
    By turn (1 to NUM_TURNS): lists hold one figure a game, integers count
    games."""
    def lists():
        return {t: [] for t in range(1, NUM_TURNS + 1)}

    def counts():
        return {t: 0 for t in range(1, NUM_TURNS + 1)}
    return {
        "mana_by_turn": lists(),                     # the turn's highest total
        f"{colour.lower()}_by_turn": lists(),        # the turn's highest count of the colour
        f"zero_{colour.lower()}_by_turn": counts(),  # none of it that turn
        "hand_land_counts": Counter(),               # lands in the kept hand -> games
        "mulligan_attempts": Counter(),              # mulligans taken -> games
        "commander_castable_turn": [],               # its first payable turn, games with one only
        "commander_by_turn": counts(),               # payable by that turn
        "castable_spell_by_turn": counts(),          # a spell in the hand payable that turn
        "curve_out_games": 0,                        # a castable spell on each of turns 1-4
        "tapped_land_turns": {1: 0, 2: 0},           # the land drop entered tapped
    }


# --- Payment ---


class Pool(NamedTuple):
    """The mana to spend: of the deck's colour, and colourless."""
    coloured: int = 0
    colourless: int = 0

    @property
    def total(self) -> int:
        return self.coloured + self.colourless

    def plus(self, makes: str) -> "Pool":
        """With the mana ``makes`` names added, one symbol a mana."""
        colourless = makes.count("C")
        return Pool(self.coloured + len(makes) - colourless, self.colourless + colourless)

    def pay(self, cost: dict, colour: str) -> "Pool | None":
        """What is left after ``cost``, or None when this cannot pay it.
        Generic takes colourless mana first."""
        coloured = self.coloured - cost[colour]
        from_colourless = min(self.colourless, cost["generic"])
        coloured -= cost["generic"] - from_colourless
        return None if coloured < 0 else Pool(coloured, self.colourless - from_colourless)


# --- The game ---


class Game:
    """One game's zones, from a shuffled library."""

    def __init__(self, engine: "ManaEngine", decklist: list[str], metadata: dict, land_set: set[str]):
        self.engine, self.deck = engine, engine.deck
        self.metadata, self.land_set = metadata, land_set
        self.library = list(decklist)
        random.shuffle(self.library)
        self.hand: list[str] = []
        self.lands: list[str] = []
        self.tapped: set[int] = set()        # indices into lands
        self.rocks: list[str] = []
        self.land_drop: int | None = None    # this turn's, an index into lands
        # The pool spendable at each of the turn's points: after the land drop
        # and after each mana card paid for.
        self.points: list[Pool] = []
        self.mulligan_attempt = 0

    def draw(self, n: int = 1):
        for _ in range(n):
            if self.library:
                self.hand.append(self.library.pop())

    def land_rank(self, name: str) -> tuple[int, str]:
        """The land drop's order, ties broken by name."""
        untapped = not self.engine.enters_tapped(name, self.lands)
        return 10 * untapped + self.engine.land(name).rank, name

    def put_land(self, name: str, tapped: bool):
        self.lands.append(name)
        if tapped:
            self.tapped.add(len(self.lands) - 1)

    def play_land(self, name: str):
        self.put_land(name, self.engine.enters_tapped(name, self.lands))
        self.land_drop = len(self.lands) - 1

    def pool(self) -> Pool:
        """The mana the battlefield makes."""
        lands = "".join(self.engine.land(name).makes for i, name in enumerate(self.lands) if i not in self.tapped)
        return Pool().plus(lands + "".join(self.deck.rocks[name].makes for name in self.rocks))

    def play_turn(self):
        # Turn 1 draws too: in a four-player free-for-all no player skips the
        # draw step of their first turn (CR 103.8c).
        self.draw()
        self.tapped.clear()
        self.points, self.land_drop = [], None
        in_hand = [card for card in self.hand if card in self.land_set]
        if in_hand:
            land = max(in_hand, key=self.land_rank)
            self.hand.remove(land)
            self.play_land(land)
        self.points.append(self.pool())
        for name, rock in self.deck.rocks.items():
            if name in self.hand and (left := self.cast(name, rock.cost)) is not None:
                self.rocks.append(name)
                self.points.append(left.plus(rock.makes))
        for name, search in self.deck.searches.items():
            if name in self.hand and (
                    left := self.cast(name, self.engine.printed_cost(name, self.metadata))) is not None:
                self.points.append(left.plus(self.search(search)))

    def cast(self, name: str, cost: str) -> Pool | None:
        """Pay for a mana card in the hand from the turn's last point; what is
        left, or None when it stays in the hand."""
        left = self.points[-1].pay(self.deck.parse_mana_cost(cost), self.deck.colour)
        if left is not None:
            self.hand.remove(name)
        return left

    def search(self, search: LandSearch) -> str:
        """Resolve a land search; returns the mana of a land it lets us play
        now. The library is not shuffled afterwards."""
        made = ""
        for goes in search.goes:
            if search.finds not in self.library:
                break
            self.library.remove(search.finds)
            if goes is Goes.TAPPED:
                self.put_land(search.finds, True)
            elif goes is Goes.HAND and self.land_drop is None:
                self.play_land(search.finds)
                made += self.engine.land(search.finds).makes
            else:
                self.hand.append(search.finds)
        return made


# --- The engine ---


class ManaEngine:
    """A deck's mana simulation: its bound methods are the functions the
    exporter and the tests call on a deck module."""

    def __init__(self, deck: ManaDeck):
        self.deck = deck

    # Facts

    def land(self, name: str) -> Land:
        """A land with no entry stops the run."""
        if name not in self.deck.lands:
            raise self.deck.refusal(f"{name} has no land entry; "
                                    "read its mana and how it enters off its text and add them")
        return self.deck.lands[name]

    def enters_tapped(self, name: str, others: list[str]) -> bool:
        match self.land(name).entry:
            case Untapped():
                return False
            case Tapped():
                return True
            case NeedsLand(names):
                return names.isdisjoint(others)
            case NeedsOtherLands(count):
                return len(others) < count

    def parse_mana_cost(self, mana_cost: str) -> dict:
        return self.deck.parse_mana_cost(mana_cost)

    def printed_cost(self, name: str, metadata: dict) -> str:
        """A blank cost stops the run rather than being read as free."""
        cost = (metadata.get(name, {}).get("mana_cost") or "").strip()
        if not cost:
            raise ValueError(f"{name}: no mana cost in the card data")
        return cost

    @property
    def rock_defs(self) -> dict:
        """The rocks' mana values, under the name every deck module has."""
        return {name: {"cmc": self.parse_mana_cost(rock.cost)["total"]} for name, rock in self.deck.rocks.items()}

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
        """At most one mana source (lands and rocks)."""
        return sum(card in land_set or card in self.deck.rocks for card in hand) <= 1

    def bottom_cards(self, game: Game, count: int) -> list[str]:
        """The cards a paid mulligan bottoms: the ones that are no mana source,
        highest mana value first. Only when those run out are the rest ranked:
        a hand of five or more lands gives up its lands next, the land drop's
        lowest first, then its rocks; any other hand its rocks before its
        lands."""
        def by_value(cards):
            return sorted(cards, key=lambda c: game.metadata.get(c, {}).get("cmc", 0), reverse=True)
        bottom = by_value(c for c in game.hand if c not in game.land_set and c not in self.deck.rocks)
        if len(bottom) < count:
            lands = sorted((c for c in game.hand if c in game.land_set), key=game.land_rank)
            rocks = by_value(c for c in game.hand if c not in game.land_set and c in self.deck.rocks)
            bottom += lands + rocks if len(lands) >= 5 else rocks + lands
        return bottom[:count]

    def commander_mulligan(self, decklist: list[str], metadata: dict, land_set: set[str]) -> Game:
        """Commander mulligan: the first is free, then London."""
        for attempt in range(MAX_MULLIGANS + 1):
            game = Game(self, decklist, metadata, land_set)
            game.draw(7)
            if not self.should_mulligan(game.hand, land_set):
                break
        game.mulligan_attempt = attempt
        if attempt > 1:
            for card in self.bottom_cards(game, attempt - 1):
                game.hand.remove(card)
                game.library.insert(0, card)     # draws pop the other end
        return game

    # Statistics

    def payable(self, game: Game, cost: dict) -> bool:
        """Whether one point of the turn pays ``cost``."""
        return any(pool.pay(cost, self.deck.colour) is not None for pool in game.points)

    def castable(self, game: Game) -> bool:
        """Whether the turn pays for a spell in the hand: no mana card, with a
        cost that takes mana or holds {X}. Every such cost in the hand is read,
        so one that is not priced stops the run beside a payable one; a card
        with no cost is passed over."""
        # Assumes no spell joins the hand mid-turn: a deck whose searches or draws add one must save it at each point.
        costs = [self.parse_mana_cost(game.metadata[card]["mana_cost"]) for card in game.hand
                 if card not in self.deck.rocks and card not in self.deck.searches and card not in game.land_set
                 and game.metadata.get(card, {}).get("mana_cost")]
        return any((cost["total"] or cost["X"]) and self.payable(game, cost) for cost in costs)

    def run_simulation(self, decklist: list[str], metadata: dict, num_games: int = NUM_GAMES) -> dict:
        """``num_games`` games as one record. A turn is read at its points: the
        total and the colour at their own highest, a cost payable at one."""
        land_set = {name for name in decklist if "Land" in metadata.get(name, {}).get("type_line", "")}
        for name in sorted(land_set):
            self.land(name)                  # before the first shuffle, drawn or not
        record = new_record(self.deck.colour)
        by_colour, without = f"{self.deck.colour.lower()}_by_turn", f"zero_{self.deck.colour.lower()}_by_turn"
        commander = self.parse_mana_cost(self.deck.commander_cost)
        for _ in range(num_games):
            game = self.commander_mulligan(decklist, metadata, land_set)
            record["mulligan_attempts"][game.mulligan_attempt] += 1
            record["hand_land_counts"][sum(card in land_set for card in game.hand)] += 1
            commander_turn, curve_out = None, True
            for t in range(1, NUM_TURNS + 1):
                game.play_turn()
                record["mana_by_turn"][t].append(max(pool.total for pool in game.points))
                most = max(pool.coloured for pool in game.points)
                record[by_colour][t].append(most)
                record[without][t] += most == 0
                if commander_turn is None and self.payable(game, commander):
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
        merged = new_record(self.deck.colour)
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
        print(f"\n--- Results ({NUM_GAMES:,} games) ---")
        for t in (3, 4, 5):
            print(f"  T{t} median mana: {statistics.median(stats['mana_by_turn'][t]):.0f}")
        print(f"  Kept first hand: {stats['mulligan_attempts'][0] / NUM_GAMES * 100:.1f}%")
        for t in (4, 5):
            print(f"  Commander by T{t}: {stats['commander_by_turn'][t] / NUM_GAMES * 100:.1f}%")
        if stats["commander_castable_turn"]:
            print(f"  Commander median turn: {statistics.median(stats['commander_castable_turn']):.1f}")
