#!/usr/bin/env python3
"""Monte Carlo mana base simulation for The White Forge (Gandalf the White).

Simulates 100,000 games measuring mana production, color balance, and curve
efficiency turns 1-10 for the mono-white artifact ETB/LTB decklist.

Commander: Gandalf the White ({3}{W}{W}, CMC 5)

Gandalf is never cast here: only the turn his cost is payable is read. His flash
for legendary and artifact spells changes no mana (the same cost at another
time). His doubling of the abilities a legendary permanent or an artifact
triggers as it enters or leaves is not modelled: Archaeomancer's Map and Solemn
Simulacrum search once, also on a turn he could be out (a floor).

Lands (mana-table fix, owner-approved 2026-11-30): every land of the deck
has an entry read off its text, and a land with none stops the run, checked
for every land of the decklist before the first shuffle, whether or not a
game draws it.
Monumental Henge enters tapped unless a Plains is out. Lotus Field is played
as the goldfish plays it: held until two other lands are out; it enters
tapped and its trigger sacrifices two of them (give_up_order), each tapped
for its mana first, which counts this turn; it makes {W}{W}{W} from the next
turn. Kept stand-ins: Minas Tirith always enters untapped (no legendary
creature is tracked; reads high early); Nykthos's devotion ability is read
as {C} (a floor).

After the turn's rocks come Archaeomancer's Map and Solemn Simulacrum
(LAND_SEARCHES), whose Plains leave the library and which are not cast with no
Plains left there (owner-approved 2026-12-27), and Forsaken Monument, with
which each {C} land and rock makes one more {C} for each tap. Floors: the
Monument adds nothing to the {C} sources unspent on the turn it is cast, the
Map's second ability and Solemn's draw are not read, and the order Lotus Field
sacrifices lands in is read without the Monument.

The reading (spendable mana, owner-approved 2026-11-30): a turn's mana is
read at its points, after the land drop and after each mana card paid for, each
the pool left plus what entered this turn makes; total and {W} take their own
highest point, and Gandalf or a spell counts as castable when one point pays.

Generic takes {C}; then mana of one colour, in the order W, U, B, R, G; then
wider mana, the fewest colours first, among equals as they stand.
"""

import argparse
import itertools
import json
import multiprocessing
import os
import random
import re
import statistics
from collections import Counter
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DECK_FILE = PROJECT_ROOT / "data" / "commanders" / "the-white-forge" / "deck.json"
METADATA_FILE = PROJECT_ROOT / "data" / "card-metadata.json"
JSON_OUTPUT = PROJECT_ROOT / "data" / "commanders" / "the-white-forge" / "simulation.json"

NUM_GAMES = 100_000
NUM_TURNS = 10

# --- Mana cost parser ---


def parse_mana_cost(mana_cost: str) -> dict:
    """Parse mana_cost string into pip breakdown.

    "{3}{W}{W}" -> {generic: 3, W: 2, total: 5}
    "{W}{W}" -> {generic: 0, W: 2, total: 2}

    Split cards (//): parse first half only.
    """
    if "//" in mana_cost:
        mana_cost = mana_cost.split("//")[0].strip()

    result = {"generic": 0, "W": 0, "total": 0, "X": False}
    symbols = re.findall(r"\{([^}]+)\}", mana_cost)
    for sym in symbols:
        if sym == "X":
            result["X"] = True
        elif sym.isdigit():
            result["generic"] += int(sym)
        elif sym == "W":
            result["W"] += 1
        elif re.fullmatch(r"[WUBRG]/P", sym):
            pass  # A Phyrexian symbol is paid with 2 life: no mana (owner decision 2026-11-30).
        else:
            raise ValueError(
                f"mana_simulation_the_white_forge: {{{sym}}} in {mana_cost} is not priced here: this module reads "
                "numbers, {X}, W and Phyrexian symbols (2 life); "
                "a two-colour hybrid symbol is read in mana_simulation_perpetual_bloom.py")
    result["total"] = result["generic"] + result["W"]
    return result


# --- Rock definitions ---

ROCK_DEFS = {
    "Sol Ring":           {"cmc": 1, "C": 2, "burst": False},
    "Arcane Signet":      {"cmc": 2, "W": 1, "burst": False},
    "The Mind Stone":     {"cmc": 2, "W": 1, "burst": False, "W_pips": 1},  # {1}{W}
    "White Auracite":     {"cmc": 4, "W": 1, "burst": False, "W_pips": 2},  # DEC-367 add: {2}{W}{W}; {T}: add {W}
}


# --- Land-search cards ---

# Where each basic Plains a card finds goes, in order: "tapped", onto the
# battlefield tapped; "hand", to the hand, or, with no land played this turn,
# it is the turn's land drop.
LAND_SEARCHES = {
    "Archaeomancer's Map": ("hand", "hand"),
    "Solemn Simulacrum": ("tapped",),
}

# "Whenever you tap a permanent for {C}, add an additional {C}."
FORSAKEN_MONUMENT = "Forsaken Monument"


# --- Land definitions ---

# Every land of the deck has an entry in LAND_MANA and in one of the entry
# sets below, read off its text (mana-table fix, owner-approved 2026-11-30);
# a land with no entry stops the run (compute_land_mana and
# land_enters_tapped raise).

# (W, C) each land makes once untapped. Nykthos's devotion ability is read as
# {C} (a floor). Lotus Field's "three mana of any one color" is {W}{W}{W}.
LAND_MANA = {
    "Plains": (1, 0),
    "Ancient Den": (1, 0),
    "Eiganjo, Seat of the Empire": (1, 0),
    "Emeria, the Sky Ruin": (1, 0),
    "Minas Tirith": (1, 0),
    "Monumental Henge": (1, 0),
    "Lotus Field": (3, 0),
    "Darksteel Citadel": (0, 1),
    "Nykthos, Shrine to Nyx": (0, 1),
    "Urza's Saga": (0, 1),   # chapter I's {C}, until it is sacrificed after chapter III
    "Buried Ruin": (0, 1),
    "Inventors' Fair": (0, 1),
    "Reliquary Tower": (0, 1),
    "Scavenger Grounds": (0, 1),
    "Tyrite Sanctum": (0, 1),
    "War Room": (0, 1),
}

ALWAYS_TAPPED = {"Emeria, the Sky Ruin", "Lotus Field"}   # "This land enters tapped."
UNLESS_PLAINS = {"Monumental Henge"}                       # "enters tapped unless you control a Plains"
# Minas Tirith enters tapped unless you control a legendary creature; the
# module tracks no creatures and reads it untapped (a stand-in that reads high
# before Gandalf or another legend is out; kept by the mana-table fix).
UNTAPPED = {"Plains", "Ancient Den", "Eiganjo, Seat of the Empire", "Minas Tirith",
            "Darksteel Citadel", "Nykthos, Shrine to Nyx", "Urza's Saga", "Buried Ruin",
            "Inventors' Fair", "Reliquary Tower", "Scavenger Grounds", "Tyrite Sanctum",
            "War Room"}

# Lands whose entering trigger sacrifices lands, and how many: played only
# with that many other lands out, as the goldfish plays it.
SACRIFICES_ON_ENTRY = {"Lotus Field": 2}


def _no_entry(name: str) -> ValueError:
    return ValueError(
        f"mana_simulation_the_white_forge: {name} has no land entry; "
        "read its mana and how it enters off its text and add them")


def land_enters_tapped(name: str, battlefield_lands: list[str]) -> bool:
    """Whether a land enters tapped, given the lands already on the
    battlefield. A land with no entry stops the run."""
    if name in ALWAYS_TAPPED:
        return True
    if name in UNLESS_PLAINS:
        return "Plains" not in battlefield_lands
    if name in UNTAPPED:
        return False
    raise _no_entry(name)


def give_up_order(name: str) -> tuple:
    """The order Lotus Field's trigger sacrifices lands in, lowest first: the
    goldfish's (least_mana_first in export_simulation_results.py): the least
    mana a turn (Nykthos's devotion ability counts one more, as the goldfish
    reads it as a second ability; Forsaken Monument's extra {C} is not
    counted), then the fewest colours, then by name."""
    w, c = compute_land_mana(name)
    abilities = 1 if name == "Nykthos, Shrine to Nyx" else 0
    return (w + c + abilities, (w > 0) + (c > 0), name)


# --- Mana pool ---


class ManaPool:
    """Tracks available W and C mana.

    Simplified 2-bucket pool for mono-white:
    - W: white mana sources
    - C: colorless-only mana sources
    """

    def __init__(self):
        self.W = 0
        self.C = 0

    @property
    def total(self):
        return self.W + self.C

    def can_cast(self, pips: dict) -> bool:
        """Check if we can cast a spell with the given pip requirements."""
        need_W = pips.get("W", 0)
        need_generic = pips.get("generic", 0)
        if self.W < need_W:
            return False
        remaining_W = self.W - need_W
        return (remaining_W + self.C) >= need_generic

    def after_spending(self, pips: dict) -> "ManaPool":
        """Return a new ManaPool after spending pips. Assumes can_cast is True."""
        need_W = pips.get("W", 0)
        need_generic = pips.get("generic", 0)

        pool = ManaPool()
        pool.W = self.W - need_W
        pool.C = self.C

        # Spend generic from C first, then W
        from_C = min(pool.C, need_generic)
        pool.C -= from_C
        need_generic -= from_C
        pool.W -= need_generic

        return pool


def compute_land_mana(name: str) -> tuple[int, int]:
    """Return (W, C) mana production for an untapped land. A land with no
    entry stops the run."""
    if name not in LAND_MANA:
        raise _no_entry(name)
    return LAND_MANA[name]


# --- Decklist builder ---


def build_decklist(deck_data: dict) -> list[str]:
    """Build 99-card decklist from deck JSON."""
    cards = []
    for card in deck_data["decklist"]:
        qty = card.get("quantity", 1)
        cards.extend([card["name"]] * qty)
    return cards


def classify_cards(decklist: list[str], metadata: dict) -> dict:
    """Classify each card as land, rock, or spell."""
    ramp_names = set(ROCK_DEFS)
    classified = {"lands": [], "rocks": [], "spells": []}
    for name in decklist:
        if name in ramp_names:
            classified["rocks"].append(name)
        else:
            meta = metadata.get(name, {})
            type_line = meta.get("type_line", "")
            if "Land" in type_line:
                classified["lands"].append(name)
            else:
                classified["spells"].append(name)
    return classified


# --- Mulligan ---

MAX_MULLIGANS = 2


def should_mulligan(hand: list[str], land_set: set[str]) -> bool:
    """Mulligan if 0-1 mana sources (lands + rocks)."""
    ramp_names = set(ROCK_DEFS)
    sources = sum(1 for c in hand if c in land_set or c in ramp_names)
    return sources <= 1


def choose_bottom_cards(hand: list[str], count: int, metadata: dict,
                        land_set: set[str], land_rank) -> list[str]:
    """Choose the `count` cards a paid mulligan puts on the bottom (London
    mulligan). First the cards that are neither lands nor the mana sources
    the mulligan counts, highest mana value first. When those run out, a
    hand of five or more lands bottoms its lands next, lowest `land_rank`
    first, then its mana sources, highest mana value first; any other hand
    bottoms its mana sources before its lands. `land_rank` is the land
    drop's turn-1 ranking on an empty battlefield, as in the goldfish's
    rule.
    """
    ramp_names = set(ROCK_DEFS)
    candidates = [c for c in hand if c not in land_set and c not in ramp_names]
    candidates.sort(key=lambda c: metadata.get(c, {}).get("cmc", 0), reverse=True)
    if len(candidates) < count:
        lands = sorted((c for c in hand if c in land_set), key=land_rank)
        sources = [c for c in hand if c not in land_set and c not in candidates]
        sources.sort(key=lambda c: metadata.get(c, {}).get("cmc", 0), reverse=True)
        candidates += (lands + sources) if len(lands) >= 5 else (sources + lands)
    return candidates[:count]


# --- Game state ---


class GameState:
    def __init__(self, decklist: list[str], metadata: dict, land_set: set[str]):
        self.library = list(decklist)
        random.shuffle(self.library)
        self.hand: list[str] = []
        self.battlefield_lands: list[str] = []
        self.tapped_lands: set[int] = set()  # indices into battlefield_lands
        self.battlefield_rocks: list[str] = []
        self.monument = False  # Forsaken Monument on the battlefield
        self.metadata = metadata
        self.land_set = land_set
        # Each turn's points: (the pool spendable then, the hand then).
        self.mana_per_turn: list[list[tuple[ManaPool, tuple[str, ...]]]] = []
        self.points: list[tuple[ManaPool, tuple[str, ...]]] = []
        self.mulligan_attempt = 0
        # Index of this turn's land drop in battlefield_lands (None: no land played).
        self.land_drop_idx: int | None = None

        self.burst_rocks_active: dict[str, bool] = {}
        self.saga_play_turns: dict[int, int] = {}  # land index -> turn played
        # Mana of lands sacrificed this turn, tapped for mana first (Lotus
        # Field's trigger): this turn's only.
        self.floating = ManaPool()

    def draw(self, n: int = 1):
        for _ in range(n):
            if self.library:
                self.hand.append(self.library.pop())

    def count_lands_in_hand(self) -> int:
        return sum(1 for c in self.hand if c in self.land_set)

    def _is_land(self, name: str) -> bool:
        return name in self.land_set

    def _land_play_priority(self, name: str) -> float:
        """Higher = play first. W-producing > utility lands."""
        tapped = land_enters_tapped(name, self.battlefield_lands)
        base = 0 if tapped else 10

        if name == "Plains":
            base += 5
        elif name == "Ancient Den":
            base += 5  # W-producing artifact land
        elif name in {"Emeria, the Sky Ruin", "Lotus Field"}:
            base += 3  # W-producing but always tapped
        elif name == "Eiganjo, Seat of the Empire":
            base += 4
        elif name == "Minas Tirith":
            base += 4
        elif name == "Monumental Henge":
            base += 4
        elif name == "Nykthos, Shrine to Nyx":
            base += 3
        elif name == "Urza's Saga":
            base += 4
        elif name in {"Buried Ruin", "Inventors' Fair"}:
            base += 2

        return base

    def _can_play(self, name: str) -> bool:
        """A land whose entering trigger sacrifices N lands is played only
        with N other lands out (the goldfish's rule)."""
        return len(self.battlefield_lands) >= SACRIFICES_ON_ENTRY.get(name, 0)

    def _remove_land(self, idx: int):
        """Take the land at ``idx`` off the battlefield, keeping the tapped
        and Saga indices pointing at the same lands."""
        self.battlefield_lands.pop(idx)
        self.tapped_lands = {i - 1 if i > idx else i for i in self.tapped_lands if i != idx}
        self.saga_play_turns = {i - 1 if i > idx else i: t
                                for i, t in self.saga_play_turns.items() if i != idx}

    def _sacrifice_lands(self, count: int):
        """Sacrifice ``count`` lands in give_up_order; each untapped one is
        tapped for mana first, which stays this turn's (self.floating)."""
        order = sorted(range(len(self.battlefield_lands)),
                       key=lambda i: give_up_order(self.battlefield_lands[i]))
        for idx in sorted(order[:count], reverse=True):
            if idx not in self.tapped_lands:
                w, c = compute_land_mana(self.battlefield_lands[idx])
                self.floating.W += w
                self.floating.C += self._tapped_for_c(c)
            self._remove_land(idx)

    def _tapped_for_c(self, c: int) -> int:
        """The {C} one tap for ``c`` {C} makes: one more with Forsaken
        Monument out."""
        return c + 1 if self.monument and c else c

    def compute_mana_pool(self) -> ManaPool:
        """Calculate total available mana from untapped lands + rocks, and
        this turn's mana from lands sacrificed after they were tapped."""
        pool = ManaPool()
        pool.W += self.floating.W
        pool.C += self.floating.C

        # Lands
        for i, land in enumerate(self.battlefield_lands):
            if i in self.tapped_lands:
                continue
            w, c = compute_land_mana(land)
            pool.W += w
            pool.C += self._tapped_for_c(c)

        # Standard rocks
        for rock in self.battlefield_rocks:
            rdef = ROCK_DEFS.get(rock)
            if rdef:
                if rdef["burst"]:
                    if self.burst_rocks_active.get(rock, False):
                        pool.C += self._tapped_for_c(rdef.get("C", 0))
                        pool.W += rdef.get("W", 0)
                else:
                    pool.W += rdef.get("W", 0)
                    pool.C += self._tapped_for_c(rdef.get("C", 0))

        return pool

    def _search_plains(self, name: str, pool: ManaPool):
        """Resolve a land-search card (LAND_SEARCHES): each Plains it finds
        leaves the library; one played as the land drop adds its {W} to
        ``pool``."""
        for goes in LAND_SEARCHES[name]:
            if "Plains" not in self.library:
                break
            self.library.remove("Plains")
            if goes == "tapped":
                self.battlefield_lands.append("Plains")
                self.tapped_lands.add(len(self.battlefield_lands) - 1)
            elif goes == "hand" and self.land_drop_idx is None:
                self.battlefield_lands.append("Plains")
                self.land_drop_idx = len(self.battlefield_lands) - 1
                pool.W += 1
            else:
                self.hand.append("Plains")

    def _point(self, pool: ManaPool):
        """Record a point of the turn: the pool spendable now and the hand."""
        snapshot = ManaPool()
        snapshot.W, snapshot.C = pool.W, pool.C
        self.points.append((snapshot, tuple(self.hand)))

    def play_turn(self, turn_number: int):
        """Simulate one turn."""
        # Draw step, turn 1 included: the simulation models a four-player
        # free-for-all Commander game, in which no player skips the draw step
        # of their first turn (CR 103.8c).
        self.draw(1)

        # Untap all
        self.tapped_lands.clear()
        self.floating = ManaPool()
        self.points = []

        # Mark burst rocks as no longer active
        for name in list(self.burst_rocks_active.keys()):
            self.burst_rocks_active[name] = False

        # Saga self-destruct check (remove if 2 turns have passed)
        expired_indices = []
        for idx, play_turn in list(self.saga_play_turns.items()):
            if turn_number - play_turn >= 2:
                expired_indices.append(idx)
        for idx in sorted(expired_indices, reverse=True):
            if idx < len(self.battlefield_lands) and self.battlefield_lands[idx] == "Urza's Saga":
                self._remove_land(idx)

        self.land_drop_idx = None

        # Play best land from hand
        hand_lands = [(self._land_play_priority(c), c) for c in self.hand
                      if self._is_land(c) and self._can_play(c)]
        hand_lands.sort(reverse=True)

        if hand_lands:
            _, land_name = hand_lands[0]
            self.hand.remove(land_name)

            tapped = land_enters_tapped(land_name, self.battlefield_lands)
            # Lotus Field enters, then its trigger sacrifices two other lands.
            self._sacrifice_lands(SACRIFICES_ON_ENTRY.get(land_name, 0))
            self.battlefield_lands.append(land_name)
            self.land_drop_idx = len(self.battlefield_lands) - 1
            if tapped:
                self.tapped_lands.add(len(self.battlefield_lands) - 1)
            if land_name == "Urza's Saga":
                self.saga_play_turns[len(self.battlefield_lands) - 1] = turn_number

        # Point 0, then cast ramp from hand (a point after each card)
        pool = self.compute_mana_pool()
        self._point(pool)
        self._try_cast_ramp(pool)

        # The turn's record: its points
        self.mana_per_turn.append(self.points)

    def _try_cast_ramp(self, pool: ManaPool):
        """Try to cast mana rocks, then the land-search cards, then Forsaken
        Monument from hand."""

        # Priority order for rocks
        rock_priority = [
            "Sol Ring",         # CMC 1, +2C
            "Arcane Signet",    # CMC 2, +1W
            "The Mind Stone",   # CMC 2, +1W
            "White Auracite",   # CMC 4, +1W
        ]

        for rock_name in rock_priority:
            if rock_name not in self.hand:
                continue
            rdef = ROCK_DEFS[rock_name]
            w_pips = rdef.get("W_pips", 0)
            rock_pips = {"generic": rdef["cmc"] - w_pips, "W": w_pips}
            if pool.can_cast(rock_pips):
                self.hand.remove(rock_name)
                self.battlefield_rocks.append(rock_name)
                pool = pool.after_spending(rock_pips)
                if rdef["burst"]:
                    self.burst_rocks_active[rock_name] = True
                # The rock's own mana joins what is left; what was spent stays spent.
                pool.W += rdef.get("W", 0)
                pool.C += self._tapped_for_c(rdef.get("C", 0))
                self._point(pool)

        for name in (*LAND_SEARCHES, FORSAKEN_MONUMENT):
            if name not in self.hand:
                continue
            # A card whose card data gives no cost stops the run rather than
            # being read as free.
            mana_cost = (self.metadata.get(name, {}).get("mana_cost") or "").strip()
            if not mana_cost:
                raise ValueError(f"{name}: no mana cost in the card data")
            pips = parse_mana_cost(mana_cost)
            if name in LAND_SEARCHES and "Plains" not in self.library:
                continue
            if pool.can_cast(pips):
                self.hand.remove(name)
                pool = pool.after_spending(pips)
                if name == FORSAKEN_MONUMENT:
                    self.monument = True
                else:
                    self._search_plains(name, pool)
                self._point(pool)


def commander_mulligan(decklist: list[str], metadata: dict,
                       land_set: set[str]) -> GameState:
    """Commander mulligan: free first, then London."""
    attempt = 0
    while True:
        state = GameState(decklist, metadata, land_set)
        state.draw(7)
        if should_mulligan(state.hand, land_set) and attempt < MAX_MULLIGANS:
            attempt += 1
            continue
        break

    if attempt >= 2:
        # land_rank: the land drop's turn-1 ranking on this empty battlefield (ties
        # broken by name, as there).
        bottom = choose_bottom_cards(state.hand, attempt - 1, metadata, land_set,
                                     lambda name: (state._land_play_priority(name), name))
        for card in bottom:
            state.hand.remove(card)
            # Draws pop the library's end, so its bottom is index 0. The simulation
            # does not shuffle after a search.
            state.library.insert(0, card)

    state.mulligan_attempt = attempt
    return state


def can_cast_from_hand(state: GameState, pool: ManaPool, hand) -> list[str]:
    """Return list of castable non-ramp spells from ``hand``."""
    ramp_cards = set(ROCK_DEFS) | set(LAND_SEARCHES) | {FORSAKEN_MONUMENT}
    castable = []
    for card in hand:
        if card in ramp_cards or card in state.land_set:
            continue
        meta = state.metadata.get(card, {})
        mc = meta.get("mana_cost", "")
        if not mc:
            continue
        pips = parse_mana_cost(mc)
        if pips["total"] == 0 and not pips["X"]:
            continue
        if pool.can_cast(pips):
            castable.append(card)
    return castable


# --- Simulation ---


def run_simulation(decklist: list[str], metadata: dict, num_games: int = NUM_GAMES) -> dict:
    """Run num_games simulations and collect stats."""
    land_set = set()
    for name in set(decklist):
        meta = metadata.get(name, {})
        if "Land" in meta.get("type_line", ""):
            land_set.add(name)
    # Every land has an entry in the land tables: one with none stops the run,
    # before the first shuffle, whether or not a game draws it.
    for name in sorted(land_set):
        land_enters_tapped(name, [])
        compute_land_mana(name)

    mana_by_turn = {t: [] for t in range(1, NUM_TURNS + 1)}
    w_by_turn = {t: [] for t in range(1, NUM_TURNS + 1)}
    hand_land_counts = Counter()
    mulligan_attempts = Counter()

    zero_w_by_turn = {t: 0 for t in range(1, NUM_TURNS + 1)}

    commander_castable_turn = []
    commander_by_turn = {t: 0 for t in range(1, NUM_TURNS + 1)}

    castable_spell_by_turn = {t: 0 for t in range(1, NUM_TURNS + 1)}
    curve_out_games = 0

    tapped_land_turns = {1: 0, 2: 0}

    for _ in range(num_games):
        state = commander_mulligan(decklist, metadata, land_set)
        mulligan_attempts[state.mulligan_attempt] += 1
        hand_land_counts[state.count_lands_in_hand()] += 1

        cmd_cast_turn = None
        cast_every_turn = True

        for t in range(1, NUM_TURNS + 1):
            state.play_turn(t)

            # The turn's points: total and {W} each at their highest point;
            # a cost is checked at one point.
            points = state.mana_per_turn[-1]
            total_mana = max(pool.total for pool, _ in points)
            w_avail = max(pool.W for pool, _ in points)

            mana_by_turn[t].append(total_mana)
            w_by_turn[t].append(w_avail)

            if w_avail == 0:
                zero_w_by_turn[t] += 1

            # Commander: Gandalf the White {3}{W}{W}
            cmd_pips = {"generic": 3, "W": 2}
            if cmd_cast_turn is None and any(pool.can_cast(cmd_pips) for pool, _ in points):
                cmd_cast_turn = t
                commander_by_turn[t] += 1

            castable = any(can_cast_from_hand(state, pool, hand) for pool, hand in points)
            if castable:
                castable_spell_by_turn[t] += 1
            elif t <= 4:
                cast_every_turn = False

            # The turn's land drop entered tapped (a Plains a search put onto
            # the battlefield is not the land drop).
            if t <= 2 and state.land_drop_idx is not None and state.land_drop_idx in state.tapped_lands:
                tapped_land_turns[t] += 1

        if cmd_cast_turn is not None:
            commander_castable_turn.append(cmd_cast_turn)
            for future_t in range(cmd_cast_turn + 1, NUM_TURNS + 1):
                commander_by_turn[future_t] += 1

        if cast_every_turn:
            curve_out_games += 1

    return {
        "mana_by_turn": mana_by_turn,
        "w_by_turn": w_by_turn,
        "hand_land_counts": hand_land_counts,
        "mulligan_attempts": mulligan_attempts,
        "zero_w_by_turn": zero_w_by_turn,
        "commander_castable_turn": commander_castable_turn,
        "commander_by_turn": commander_by_turn,
        "castable_spell_by_turn": castable_spell_by_turn,
        "curve_out_games": curve_out_games,
        "tapped_land_turns": tapped_land_turns,
    }


# --- Parallel execution ---


def _run_chunk(args):
    """Worker function for multiprocessing."""
    decklist, metadata, num_games = args
    return run_simulation(decklist, metadata, num_games)


def merge_stats(chunks: list[dict]) -> dict:
    """Merge stats dicts from parallel simulation chunks."""
    merged = {}
    first = chunks[0]
    for key in first:
        vals = [c[key] for c in chunks]
        sample = vals[0]
        if isinstance(sample, int):
            merged[key] = sum(vals)
        elif isinstance(sample, list):
            merged[key] = list(itertools.chain.from_iterable(vals))
        elif isinstance(sample, Counter):
            merged[key] = sum(vals, Counter())
        elif isinstance(sample, dict):
            sub_sample = next(iter(sample.values()), None)
            if isinstance(sub_sample, list):
                merged[key] = {k: list(itertools.chain.from_iterable(v[k] for v in vals))
                               for k in sample}
            else:
                merged[key] = {k: sum(v[k] for v in vals) for k in sample}
    return merged


# --- JSON export helpers ---


def main():
    parser = argparse.ArgumentParser(
        description="Monte Carlo mana base simulation for The White Forge (Gandalf)")
    parser.add_argument("--json", action="store_true",
                        help="Write simulation.json instead of console output")
    args = parser.parse_args()

    with open(DECK_FILE) as f:
        deck_data = json.load(f)
    with open(METADATA_FILE) as f:
        metadata = json.load(f)

    print("Building Gandalf the White decklist...")
    decklist = build_decklist(deck_data)
    print(f"Decklist: {len(decklist)} cards")

    if args.json:
        import export_simulation_results as exporter
        result = exporter.export_mono_white(metadata)
        if not exporter.validate_output(result, "the-white-forge"):
            raise ValueError("export_mono_white produced invalid simulation output")
        JSON_OUTPUT.parent.mkdir(parents=True, exist_ok=True)
        with open(JSON_OUTPUT, "w") as f:
            json.dump(result, f, indent=2)
        print(f"Written: {JSON_OUTPUT}")
        print(f"Size: {JSON_OUTPUT.stat().st_size / 1024:.1f} KB")
        return

    n_workers = os.cpu_count() or 4
    chunk_size = NUM_GAMES // n_workers
    remainder = NUM_GAMES % n_workers
    chunks = [chunk_size + (1 if i < remainder else 0) for i in range(n_workers)]

    print(f"Running {NUM_GAMES:,} game simulations ({n_workers} workers)...")
    with multiprocessing.Pool(n_workers) as pool:
        results = pool.map(_run_chunk, [(decklist, metadata, n) for n in chunks])
    stats = merge_stats(results)

    total = NUM_GAMES
    print(f"\n--- Results ({total:,} games) ---")

    # Quick summary
    for t in [3, 4, 5]:
        med = statistics.median(stats["mana_by_turn"][t])
        print(f"  T{t} median mana: {med:.0f}")

    mull = stats["mulligan_attempts"]
    print(f"  Kept first hand: {mull.get(0, 0)/total*100:.1f}%")

    cmd_by_t4 = stats["commander_by_turn"][4] / total * 100
    cmd_by_t5 = stats["commander_by_turn"][5] / total * 100
    print(f"  Commander by T4: {cmd_by_t4:.1f}%")
    print(f"  Commander by T5: {cmd_by_t5:.1f}%")

    if stats["commander_castable_turn"]:
        med = statistics.median(stats["commander_castable_turn"])
        print(f"  Commander median turn: {med:.1f}")


if __name__ == "__main__":
    main()
