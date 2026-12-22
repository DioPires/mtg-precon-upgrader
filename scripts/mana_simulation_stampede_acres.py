#!/usr/bin/env python3
"""Monte Carlo mana base simulation for Field of Blades (Naya tokens).

Simulates 100,000 games measuring Naya (R/G/W) mana production and Baylen, the
Haymaker castability across turns 1-10.

Commander: Baylen, the Haymaker — {R}{G}{W} (MV 3), the cast target. The
commander metric of interest is the first turn the {R}{G}{W} cost is payable
from available mana.

This is a thin colored-mana sim (no bespoke engine-readiness block): the
exporter calls `_export_colored`, which consumes the standard stats keys
(mana / color / commander castability / curve / tapped-land). Token-payoff and
combo lines are out of scope here.

Manabase model (37 lands):
- 2 slow lands (Rockfall Vale R/G, Overgrown Farmland G/W — enter tapped
  unless two other lands are already on the battlefield; DEC-931) + 3 fetches: Fabled Passage (tapped basic), Prismatic Vista (untapped basic),
  Windswept Heath (untapped Forest/Plains).
- 17 other Naya duals. Shocks (2 life paid), bondlands, painlands and filters
  enter untapped. The rest are read by their printed condition: fast lands
  (Inspiring Vantage, Razorverge Thicket) untapped with two or fewer other
  lands; check lands (Clifftop Retreat, Rootbound Crag, Sunpetal Grove)
  untapped beside a land with one of their basic land types; Canopy Vista
  untapped with two or more basic lands; Turbulent Steppe untapped from turn 4
  (three opponents, a land a turn each: eight or more lands).
- 2 commander-CI rainbow producers (Command Tower, Exotic Orchard) modeled as
  R/G/W.
- Utility / white lands: Castle Ardenvale (W token-land; enters tapped unless
  you control a Plains: a basic Plains, Sacred Foundry, Temple Garden, Canopy
  Vista or Turbulent Steppe), Eiganjo
  Seat of the Empire (W; removal channel), Wooded Bastion (G/W filter).
- 10 basics (Forest x4, Plains x5, Mountain x1).
- A fetchland is never cracked here: it stands for the mana of its find and,
  for every entry condition, has no basic land type and is no basic land (a
  floor), only another land.
- Every land of the deck has its own entry in LAND_COLORS; a land with no
  entry stops the run (ValueError naming the card and this module) instead of
  being read as colourless, checked for every land of the decklist before the
  first shuffle, whether or not a game draws it.
- The tapped-land-drop figure reads the turn's land drop, never a land
  Nature's Lore put onto the battlefield.
- Ramp: Nature's Lore fetches a Forest-typed land, which enters by its own
  rule (one that enters untapped is found first); Sol Ring (x2 C) +
  Arcane Signet (R/G/W) rocks; dorks Birds / Fyndhorn Elves / Elvish Mystic /
  Delighted Halfling.

The turn's mana cards are cast from one pool in a fixed order (rocks, Nature's
Lore, dorks), each paid once, with a rock's or a found untapped land's mana
added to that pool as it resolves (legal casts, 2026-12-21). The turn's record
is read at its points (spendable mana, 2026-12-21): after the land drop, and
after each mana card paid for, the pool left plus what the new card makes this
turn. Total and each colour: their highest point; Baylen and "a spell
castable": payable at one point, from that point's pool and hand.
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
METADATA_FILE = PROJECT_ROOT / "data" / "card-metadata.json"
JSON_OUTPUT = PROJECT_ROOT / "data" / "commanders" / "stampede-acres" / "simulation.json"

NUM_GAMES = 100_000
NUM_TURNS = 10


# --- Mana cost parser ---

def parse_mana_cost(mana_cost: str) -> dict:
    result = {"generic": 0, "W": 0, "U": 0, "B": 0, "R": 0, "G": 0, "total": 0, "X": False}
    if not mana_cost:
        return result
    if "//" in mana_cost:
        mana_cost = mana_cost.split("//")[0].strip()

    for sym in re.findall(r"\{([^}]+)\}", mana_cost):
        if sym == "X":
            result["X"] = True
        elif sym.isdigit():
            result["generic"] += int(sym)
        elif sym in ("W", "U", "B", "R", "G"):
            result[sym] += 1
        elif re.fullmatch(r"[WUBRG]/P", sym):
            pass  # A Phyrexian symbol is paid with 2 life: no mana (owner decision 2026-11-30).
        else:
            raise ValueError(
                f"mana_simulation_stampede_acres: {{{sym}}} in {mana_cost} is not priced here: this module reads "
                "numbers, {X}, W, U, B, R and G and Phyrexian symbols (2 life); "
                "a two-colour hybrid symbol is read in mana_simulation_perpetual_bloom.py")
    result["total"] = (result["generic"] + result["W"] + result["U"]
                       + result["B"] + result["R"] + result["G"])
    return result


# --- Rock definitions ---

ROCK_DEFS = {
    "Sol Ring":       {"cmc": 1, "colors": frozenset({"C"}), "count": 2},
    "Arcane Signet":  {"cmc": 2, "colors": frozenset({"R", "G", "W"}), "count": 1},
}


# --- Ramp spell definitions ---

RAMP_DEFS = {
    "Nature's Lore": {"mana_cost": "{1}{G}", "fetch_type": "forest_typed", "tapped": False},
}


# --- Mana dork definitions (creatures that tap for mana) ---

DORK_DEFS = {
    "Birds of Paradise":  frozenset({"W", "U", "B", "R", "G"}),
    "Fyndhorn Elves":     frozenset({"G"}),
    "Elvish Mystic":      frozenset({"G"}),
    # Delighted Halfling taps {C} for any spell and any color for legendary
    # spells; the deck runs many legends, so model it as Naya-color fixing.
    "Delighted Halfling": frozenset({"R", "G", "W"}),
}
DORK_NAMES = set(DORK_DEFS)


def dork_sources(name: str) -> list[frozenset]:
    """Mana sources a dork produces (one tap each)."""
    if name in DORK_DEFS:
        return [DORK_DEFS[name]]
    return []


# --- Land tables ---


ALWAYS_TAPPED = {
    # The fetch land (enters/fetches tapped)
    "Fabled Passage",
}

# Slow lands: enter tapped unless two or more other lands are on the battlefield.
SLOW_LANDS = {"Rockfall Vale", "Overgrown Farmland"}

LAND_COLORS: dict[str, frozenset] = {
    # Basics
    "Plains":   frozenset({"W"}),
    "Mountain": frozenset({"R"}),
    "Forest":   frozenset({"G"}),

    # Fetch (always tapped)
    "Fabled Passage": frozenset({"R", "G", "W"}),  # fetches one of our basics

    # Untapped fetches (sacrifice for an untapped basic)
    "Prismatic Vista": frozenset({"R", "G", "W"}),  # any basic we run
    "Windswept Heath": frozenset({"G", "W"}),       # Forest or Plains only

    # Shocks / fastlands / checklands / bondlands / painlands / filters /
    # battlelands (how each enters: land_enters_tapped).
    "Stomping Ground":   frozenset({"R", "G"}),
    "Sacred Foundry":    frozenset({"R", "W"}),
    "Temple Garden":     frozenset({"G", "W"}),
    "Inspiring Vantage": frozenset({"R", "W"}),
    "Fire-Lit Thicket":  frozenset({"R", "G"}),
    "Razorverge Thicket": frozenset({"G", "W"}),
    "Clifftop Retreat":  frozenset({"R", "W"}),
    "Rootbound Crag":    frozenset({"R", "G"}),
    "Sunpetal Grove":    frozenset({"G", "W"}),
    "Spire Garden":      frozenset({"R", "G"}),
    "Canopy Vista":      frozenset({"G", "W"}),
    "Spectator Seating": frozenset({"R", "W"}),
    "Karplusan Forest":  frozenset({"R", "G"}),
    "Battlefield Forge": frozenset({"R", "W"}),
    "Turbulent Steppe":  frozenset({"R", "W"}),
    "Brushland":         frozenset({"G", "W"}),
    "Horizon Canopy":    frozenset({"G", "W"}),

    # Slow lands (untapped from the third land drop; see land_enters_tapped)
    "Rockfall Vale":     frozenset({"R", "G"}),
    "Overgrown Farmland": frozenset({"G", "W"}),

    # Rainbow / commander-CI producers — modeled as Naya (R/G/W)
    "Command Tower":   frozenset({"R", "G", "W"}),
    "Exotic Orchard":  frozenset({"R", "G", "W"}),

    # Mono / colorless utility lands
    "Eiganjo, Seat of the Empire": frozenset({"W"}),
    "Wooded Bastion": frozenset({"G", "W"}),
    "Castle Ardenvale": frozenset({"W"}),
}

# Lands with a Forest basic type — fetchable by Nature's Lore.
FOREST_TYPED = {
    "Forest", "Stomping Ground", "Temple Garden", "Canopy Vista",
}
# Lands with a Plains or a Mountain basic type (the check lands' conditions).
PLAINS_TYPED = {
    "Plains", "Sacred Foundry", "Temple Garden", "Canopy Vista", "Turbulent Steppe",
}
MOUNTAIN_TYPED = {
    "Mountain", "Stomping Ground", "Sacred Foundry", "Turbulent Steppe",
}
BASIC_LANDS = {"Plains", "Mountain", "Forest"}

# Check lands: enter tapped unless you control one of these lands. A standing
# fetchland is none of them.
CHECK_LANDS = {
    "Clifftop Retreat": MOUNTAIN_TYPED | PLAINS_TYPED,
    "Rootbound Crag":   MOUNTAIN_TYPED | FOREST_TYPED,
    "Sunpetal Grove":   FOREST_TYPED | PLAINS_TYPED,
    "Castle Ardenvale": PLAINS_TYPED,
}
# Fast lands: enter tapped unless you control two or fewer other lands.
FAST_LANDS = {"Inspiring Vantage", "Razorverge Thicket"}
# Turbulent Steppe: "This land enters tapped unless your opponents control
# eight or more lands." Three opponents with a land a turn each control nine
# by our turn 4 in every seat.
STEPPE_UNTAPPED_TURN = 4


def land_enters_tapped(name: str, battlefield_lands: list[str], turn: int) -> bool:
    """Whether a land enters tapped on ``turn``, given the lands already on
    the battlefield."""
    if name in SLOW_LANDS:
        # The new land is not on the battlefield yet; needs two others already there.
        return len(battlefield_lands) < 2
    if name in FAST_LANDS:
        return len(battlefield_lands) > 2
    if name in CHECK_LANDS:
        return not any(land in CHECK_LANDS[name] for land in battlefield_lands)
    if name == "Canopy Vista":
        # "This land enters tapped unless you control two or more basic lands."
        return sum(land in BASIC_LANDS for land in battlefield_lands) < 2
    if name == "Turbulent Steppe":
        return turn < STEPPE_UNTAPPED_TURN
    return name in ALWAYS_TAPPED


def compute_land_sources(name: str) -> list[frozenset]:
    """The mana an untapped land makes. A land with no entry stops the run."""
    if name in LAND_COLORS:
        return [LAND_COLORS[name]]
    raise ValueError(f"mana_simulation_stampede_acres: no land entry for {name}; "
                     "add one to LAND_COLORS")


# --- ManaPool with multi-color allocator ---

class ManaPool:
    def __init__(self, sources=None):
        self.sources: list[frozenset] = list(sources) if sources else []

    @property
    def total(self) -> int:
        return len(self.sources)

    def count_color(self, color: str) -> int:
        return sum(1 for s in self.sources if color in s)

    def _allocate(self, pips: dict) -> tuple[bool, list[frozenset] | None]:
        needed = {c: pips.get(c, 0) for c in "WUBRG"}
        generic = pips.get("generic", 0)
        total_needed = sum(needed.values()) + generic

        if self.total < total_needed:
            return False, None

        available = list(self.sources)

        for _ in range(sum(needed.values())):
            best_color = None
            best_ratio = float("inf")
            for color in "WUBRG":
                if needed[color] <= 0:
                    continue
                supply = sum(1 for s in available if color in s)
                if supply == 0:
                    return False, None
                ratio = supply / needed[color]
                if ratio < best_ratio:
                    best_ratio = ratio
                    best_color = color

            if best_color is None:
                break

            best_idx = None
            best_flex = float("inf")
            for i, s in enumerate(available):
                if best_color in s and len(s) < best_flex:
                    best_idx = i
                    best_flex = len(s)

            if best_idx is None:
                return False, None
            available.pop(best_idx)
            needed[best_color] -= 1

        if any(v > 0 for v in needed.values()):
            return False, None

        available.sort(key=lambda s: len(s))
        if len(available) < generic:
            return False, None

        return True, available[generic:]

    def can_cast(self, pips: dict) -> bool:
        ok, _ = self._allocate(pips)
        return ok

    def after_spending(self, pips: dict) -> "ManaPool":
        ok, remaining = self._allocate(pips)
        return ManaPool(remaining if ok else [])


# --- Decklist builder ---

def build_decklist(deck_data: dict) -> list[str]:
    cards = []
    for card in deck_data["decklist"]:
        qty = card.get("quantity", 1)
        cards.extend([card["name"]] * qty)
    return cards


def classify_cards(decklist: list[str], metadata: dict) -> dict:
    classified = {"lands": [], "rocks": [], "spells": []}
    for name in decklist:
        if name in ROCK_DEFS:
            classified["rocks"].append(name)
        else:
            meta = metadata.get(name, {})
            type_line = meta.get("type_line", "")
            # Use the FRONT face for MDFCs (e.g. Ojer Taq "Creature — God // Land"
            # is a creature we cast, not a land we play).
            front = type_line.split("//")[0]
            if "Land" in front:
                classified["lands"].append(name)
            else:
                classified["spells"].append(name)
    return classified


# --- Mulligan ---

MAX_MULLIGANS = 2


def should_mulligan(hand: list[str], land_set: set[str]) -> bool:
    lands = sum(1 for c in hand if c in land_set)
    rocks = sum(1 for c in hand if c in ROCK_DEFS)
    sources = lands + rocks
    return sources <= 1 or lands >= 6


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
    candidates = [c for c in hand if c not in land_set and c not in ROCK_DEFS]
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
        self.tapped_lands: set[int] = set()
        self.battlefield_rocks: list[str] = []
        self.battlefield_dorks: list[dict] = []
        self.metadata = metadata
        self.land_set = land_set
        # Per turn, its points: (the pool spendable then, a spell in the hand
        # castable from it then).
        self.mana_per_turn: list[list[tuple[ManaPool, bool]]] = []
        self.points: list[tuple[ManaPool, bool]] = []
        self.mulligan_attempt = 0
        self.turn = 1
        # Index of this turn's land drop in battlefield_lands (None: no land played).
        self.land_drop_idx: int | None = None

    def draw(self, n: int = 1):
        for _ in range(n):
            if self.library:
                self.hand.append(self.library.pop())

    def count_lands_in_hand(self) -> int:
        return sum(1 for c in self.hand if c in self.land_set)

    def _is_land(self, name: str) -> bool:
        return name in self.land_set

    def colors_present(self) -> set[str]:
        colors = set()
        for land in self.battlefield_lands:
            for s in compute_land_sources(land):
                colors.update(c for c in s if c in "WUBRG")
        for rock in self.battlefield_rocks:
            rdef = ROCK_DEFS[rock]
            colors.update(c for c in rdef["colors"] if c in "WUBRG")
        return colors

    def _land_play_priority(self, name: str) -> float:
        tapped = land_enters_tapped(name, self.battlefield_lands, self.turn)
        base = 0 if tapped else 10
        sources = compute_land_sources(name)
        if sources:
            n_colors = sum(1 for c in "WUBRG" if c in sources[0])
            base += n_colors * 2
        if name in {"Command Tower", "Exotic Orchard"}:
            base += 3
        return base

    def compute_mana_pool(self, turn: int) -> ManaPool:
        pool_sources: list[frozenset] = []

        for i, land in enumerate(self.battlefield_lands):
            if i in self.tapped_lands:
                continue
            pool_sources.extend(compute_land_sources(land))

        for rock in self.battlefield_rocks:
            rdef = ROCK_DEFS[rock]
            for _ in range(rdef["count"]):
                pool_sources.append(rdef["colors"])

        for dork in self.battlefield_dorks:
            if dork["ready_turn"] > turn:
                continue
            pool_sources.extend(dork_sources(dork["name"]))

        return ManaPool(pool_sources)

    def _point(self, pool: ManaPool) -> ManaPool:
        """Record a point of the turn: the pool spendable now, and whether a
        spell in the hand now is castable from it."""
        self.points.append((pool, bool(can_cast_from_hand(self, pool))))
        return pool

    def play_turn(self, turn_number: int):
        # Draw step, turn 1 included: the simulation models a four-player
        # free-for-all Commander game, in which no player skips the draw step
        # of their first turn (CR 103.8c).
        self.draw(1)

        self.turn = turn_number
        self.tapped_lands.clear()
        self.land_drop_idx = None

        self._play_best_land()

        # One pool for the turn's mana cards (rocks, then ramp, then dorks):
        # each is paid once. A point after the land drop and after each card
        # paid for.
        self.points = []
        pool = self._point(self.compute_mana_pool(turn_number))
        pool = self._try_cast_rocks(pool)
        pool = self._try_cast_ramp(pool)
        self._try_cast_dorks(pool, turn_number)

        self.mana_per_turn.append(self.points)

    def _play_best_land(self):
        hand_lands = [(self._land_play_priority(c), c) for c in self.hand if self._is_land(c)]
        if not hand_lands:
            return
        hand_lands.sort(reverse=True)
        _, land_name = hand_lands[0]
        self.hand.remove(land_name)
        tapped = land_enters_tapped(land_name, self.battlefield_lands, self.turn)
        self.battlefield_lands.append(land_name)
        if tapped:
            self.tapped_lands.add(len(self.battlefield_lands) - 1)
        self.land_drop_idx = len(self.battlefield_lands) - 1

    def _try_cast_rocks(self, pool: ManaPool) -> ManaPool:
        priority = ["Sol Ring", "Arcane Signet"]
        for name in priority:
            if name not in self.hand:
                continue
            mc = self.metadata.get(name, {}).get("mana_cost", "")
            pips = parse_mana_cost(mc)
            if pool.can_cast(pips):
                pool = pool.after_spending(pips)
                self.hand.remove(name)
                self.battlefield_rocks.append(name)
                # The rock's own mana joins what is left; what was spent stays spent.
                rdef = ROCK_DEFS[name]
                pool = self._point(ManaPool(pool.sources + [rdef["colors"]] * rdef["count"]))
        return pool

    def _try_cast_ramp(self, pool: ManaPool) -> ManaPool:
        for name in list(self.hand):
            if name not in RAMP_DEFS:
                continue
            rdef = RAMP_DEFS[name]
            pips = parse_mana_cost(rdef["mana_cost"])
            if not pool.can_cast(pips):
                continue

            fetch_type = rdef["fetch_type"]
            if fetch_type == "forest_typed":
                target = self._find_best_typed(FOREST_TYPED)
                if target is None:
                    continue
                pool = pool.after_spending(pips)
                self.hand.remove(name)
                self.library.remove(target)
                tapped = land_enters_tapped(target, self.battlefield_lands, self.turn)
                self.battlefield_lands.append(target)
                # Nature's Lore — the land enters by its own rule; an untapped
                # land's mana joins the pool.
                if tapped:
                    self.tapped_lands.add(len(self.battlefield_lands) - 1)
                else:
                    pool = ManaPool(pool.sources + compute_land_sources(target))
                pool = self._point(pool)
            return pool  # only one ramp spell per turn
        return pool

    def _try_cast_dorks(self, pool: ManaPool, turn: int):
        candidates = []
        for name in self.hand:
            if name not in DORK_NAMES:
                continue
            mc = self.metadata.get(name, {}).get("mana_cost", "")
            pips = parse_mana_cost(mc)
            candidates.append((pips["total"], name, pips))
        candidates.sort()
        for _, name, pips in candidates:
            if pool.can_cast(pips):
                pool = pool.after_spending(pips)
                self.hand.remove(name)
                self.battlefield_dorks.append({"name": name, "ready_turn": turn + 1})
                self._point(pool)

    def _find_best_typed(self, typed_set: set[str]) -> str | None:
        have_colors = self.colors_present()
        candidates = [c for c in self.library if c in typed_set]
        if not candidates:
            return None

        def score(name: str) -> tuple:
            colors = LAND_COLORS.get(name, frozenset()) & frozenset("WUBRG")
            new_colors = len(colors - have_colors)
            tapped = land_enters_tapped(name, self.battlefield_lands, self.turn)
            return (-int(tapped), new_colors, len(colors))

        candidates.sort(key=score, reverse=True)
        return candidates[0]


def commander_mulligan(decklist: list[str], metadata: dict, land_set: set[str]) -> GameState:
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


def can_cast_from_hand(state: GameState, pool: ManaPool) -> list[str]:
    castable = []
    for card in state.hand:
        if card in ROCK_DEFS or card in state.land_set:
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

# Baylen, the Haymaker: {R}{G}{W} = 3 mana, one each of red/green/white.
BAYLEN_PIPS = {"generic": 0, "W": 1, "U": 0, "B": 0, "R": 1, "G": 1, "total": 3, "X": False}


def run_simulation(decklist: list[str], metadata: dict,
                   num_games: int = NUM_GAMES) -> dict:
    land_set = set()
    for name in set(decklist):
        meta = metadata.get(name, {})
        if "Land" in meta.get("type_line", ""):
            land_set.add(name)
    # Every land has an entry in the land tables: one with none stops the run,
    # before the first shuffle, whether or not a game draws it.
    for name in sorted(land_set):
        compute_land_sources(name)

    mana_by_turn = {t: [] for t in range(1, NUM_TURNS + 1)}
    w_by_turn = {t: [] for t in range(1, NUM_TURNS + 1)}
    u_by_turn = {t: [] for t in range(1, NUM_TURNS + 1)}
    b_by_turn = {t: [] for t in range(1, NUM_TURNS + 1)}
    r_by_turn = {t: [] for t in range(1, NUM_TURNS + 1)}
    g_by_turn = {t: [] for t in range(1, NUM_TURNS + 1)}
    hand_land_counts = Counter()
    mulligan_attempts = Counter()

    zero_w_by_turn = {t: 0 for t in range(1, NUM_TURNS + 1)}
    zero_u_by_turn = {t: 0 for t in range(1, NUM_TURNS + 1)}
    zero_b_by_turn = {t: 0 for t in range(1, NUM_TURNS + 1)}
    zero_r_by_turn = {t: 0 for t in range(1, NUM_TURNS + 1)}
    zero_g_by_turn = {t: 0 for t in range(1, NUM_TURNS + 1)}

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

            # The turn's points: the total and each colour at their own
            # highest point; the commander and a castable spell at one point.
            points = state.mana_per_turn[-1]
            pools = [pool for pool, _ in points]
            colour = {c: max(pool.count_color(c) for pool in pools) for c in "WUBRG"}

            mana_by_turn[t].append(max(pool.total for pool in pools))
            w_by_turn[t].append(colour["W"])
            u_by_turn[t].append(colour["U"])
            b_by_turn[t].append(colour["B"])
            r_by_turn[t].append(colour["R"])
            g_by_turn[t].append(colour["G"])

            if colour["W"] == 0:
                zero_w_by_turn[t] += 1
            if colour["U"] == 0:
                zero_u_by_turn[t] += 1
            if colour["B"] == 0:
                zero_b_by_turn[t] += 1
            if colour["R"] == 0:
                zero_r_by_turn[t] += 1
            if colour["G"] == 0:
                zero_g_by_turn[t] += 1

            # Commander cast tracking: first turn Baylen, the Haymaker is castable.
            if cmd_cast_turn is None and any(pool.can_cast(BAYLEN_PIPS) for pool in pools):
                cmd_cast_turn = t
                commander_by_turn[t] += 1

            if any(castable for _, castable in points):
                castable_spell_by_turn[t] += 1
            elif t <= 4:
                cast_every_turn = False

            # The turn's land drop entered tapped (a land Nature's Lore put
            # onto the battlefield is not the land drop).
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
        "u_by_turn": u_by_turn,
        "b_by_turn": b_by_turn,
        "r_by_turn": r_by_turn,
        "g_by_turn": g_by_turn,
        "hand_land_counts": hand_land_counts,
        "mulligan_attempts": mulligan_attempts,
        "zero_w_by_turn": zero_w_by_turn,
        "zero_u_by_turn": zero_u_by_turn,
        "zero_b_by_turn": zero_b_by_turn,
        "zero_r_by_turn": zero_r_by_turn,
        "zero_g_by_turn": zero_g_by_turn,
        "commander_castable_turn": commander_castable_turn,
        "commander_by_turn": commander_by_turn,
        "castable_spell_by_turn": castable_spell_by_turn,
        "curve_out_games": curve_out_games,
        "tapped_land_turns": tapped_land_turns,
    }


def _run_chunk(args):
    decklist, metadata, num_games = args
    return run_simulation(decklist, metadata, num_games)


def merge_stats(chunks: list[dict]) -> dict:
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


def export_enhanced_json(metadata: dict) -> dict:
    """Reuse bulk exporter path so standalone JSON stays schema-compatible."""
    import export_simulation_results as exporter

    result = exporter.export_stampede_acres(metadata)
    if not exporter.validate_output(result, "stampede-acres"):
        raise ValueError("export_stampede_acres produced invalid simulation output")
    return result


def main():
    parser = argparse.ArgumentParser(
        description="Monte Carlo mana base simulation for Field of Blades (Naya tokens)")
    parser.add_argument("--json", action="store_true",
                        help="Write simulation.json instead of console output")
    args = parser.parse_args()

    with open(METADATA_FILE) as f:
        metadata = json.load(f)

    deck_file = PROJECT_ROOT / "data" / "commanders" / "stampede-acres" / "deck.json"
    with open(deck_file) as f:
        deck_data = json.load(f)

    print("Building Field of Blades decklist...")
    decklist = build_decklist(deck_data)
    print(f"Decklist: {len(decklist)} cards")

    classified = classify_cards(decklist, metadata)

    if args.json:
        result = export_enhanced_json(metadata)
        JSON_OUTPUT.parent.mkdir(parents=True, exist_ok=True)
        with open(JSON_OUTPUT, "w") as f:
            json.dump(result, f, indent=2)
        print(f"Written: {JSON_OUTPUT}")
        print(f"Size: {JSON_OUTPUT.stat().st_size / 1024:.1f} KB")
        return

    print(f"Lands: {len(classified['lands'])}, Rocks: {len(classified['rocks'])}, "
          f"Spells: {len(classified['spells'])}")

    n_workers = os.cpu_count() or 4
    chunk_size = NUM_GAMES // n_workers
    remainder = NUM_GAMES % n_workers
    chunks = [chunk_size + (1 if i < remainder else 0) for i in range(n_workers)]

    print(f"\nRunning {NUM_GAMES:,} game simulations ({n_workers} workers)...")
    with multiprocessing.Pool(n_workers) as pool:
        results = pool.map(_run_chunk, [(decklist, metadata, n) for n in chunks])
    stats = merge_stats(results)

    total = NUM_GAMES
    print(f"\nMana medians: " + ", ".join(
        f"T{t}={statistics.median(stats['mana_by_turn'][t]):.0f}" for t in range(1, NUM_TURNS + 1)
    ))
    print(f"Baylen ({{R}}{{G}}{{W}}, 3 CMC) castable by T3: "
          f"{stats['commander_by_turn'][3]/total*100:.1f}%")
    print(f"Baylen castable by T4: {stats['commander_by_turn'][4]/total*100:.1f}%")
    print(f"Baylen castable by T5: {stats['commander_by_turn'][5]/total*100:.1f}%")


if __name__ == "__main__":
    main()
