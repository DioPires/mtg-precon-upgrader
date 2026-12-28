#!/usr/bin/env python3
"""Monte Carlo mana base simulation for Creeping Corruption (WUBG).

Simulates 100,000 games measuring mana production, color balance, and curve
efficiency turns 1-10 for a 4-color mana base with mana dorks.

Commander: Atraxa, Praetors' Voice ({G}{W}{U}{B}, CMC 4)

How the cards are read (mana-table fix, owner-approved 2026-11-30):
- Every land of the deck has its own entry in compute_land_sources; a land
  with none stops the run (ValueError naming the card and this module),
  checked for every land of the decklist before the first shuffle, whether
  or not a game draws it.
  Fetch lands make no mana of their own: each is cracked as it is played.
- Reflecting Pool makes one mana of any type another land you control could
  produce (tapped lands count, costs are ignored), read from the cards
  (COULD_ALSO_PRODUCE: The Seedcore's restricted any colour, which the Pool
  copies without the restriction); alone, or beside only other Pools, it
  makes nothing. That reading is used in the pool, in the land drop's
  ranking and in a fetch's ranking of its finds.
- The Seedcore makes one mana of any colour for a Phyrexian creature spell
  (Atraxa and the castable-spell check of the hand's Phyrexian creatures); for
  every other cost, and in the colour figures, it makes {C}. Its corrupted
  ability is not read.
- Exotic Orchard: one mana of the commander's colours (a goldfish has no
  opponents). Pain lands: one mana of their two colours.
- The land a fetch finds enters by its own rule (land_enters_tapped, on the
  lands out before it): Triomes tapped, Turbulent Moor tapped while fewer
  than two other lands are out (this module's third-land rule, kept), and
  Fabled Passage's basic tapped below four lands.
- Glistening Sphere enters tapped: no mana the turn it is cast.
- Bloom Tender: one mana of each colour among the creature cards on the
  battlefield (its own green included; every mana creature of this deck is
  green, so it adds {G}). Other coloured permanents are not tracked: a floor.
- Kept (plan decision 3): Agadeem's Awakening // Agadeem, the Undercrypt
  always enters tapped (3 life never paid); a fetch ranks its finds by the
  colours the board lacks before entering untapped.

The turn's record is read at its points (spendable mana, 2026-12-21): after the
land drop, and after each rock or mana creature paid for, the pool left plus
what the new card makes this turn. Total and each colour: their highest point;
Atraxa and "a spell castable": payable at one point, from that point's pool
and hand.

Generic takes {C}; then The Seedcore's mana; then mana of one colour, in the
order W, U, B, R, G; then wider mana, the fewest colours first, among equals as
they stand. The Seedcore's mana is any colour for a Phyrexian creature spell and
colourless for every other cost (every rock and mana creature this module
casts), so it goes right after {C} (owner decision 9, 2026-12-28). The check
whether a Phyrexian creature spell is castable counts it as mana of the deck's
four colours, coloured symbols paid before generic, and only says whether the
spell is castable: the pool is left as it was. Known limit: what a payment
leaves stands in that order, so a hybrid symbol paid later takes the first mana
that fits in it; no payment looks ahead to the next cost, so the Seedcore's mana
spent on a rock pays no colour of a Phyrexian creature spell that turn (reads
low).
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
JSON_OUTPUT = PROJECT_ROOT / "data" / "commanders" / "creeping-corruption" / "simulation.json"

NUM_GAMES = 100_000
NUM_TURNS = 10


# --- Mana cost parser ---


def parse_mana_cost(mana_cost: str) -> dict:
    if "//" in mana_cost:
        mana_cost = mana_cost.split("//")[0].strip()

    result = {"generic": 0, "W": 0, "U": 0, "B": 0, "G": 0, "hybrid": [], "total": 0, "X": False}
    symbols = re.findall(r"\{([^}]+)\}", mana_cost)
    for sym in symbols:
        if sym == "X":
            result["X"] = True
        elif sym.isdigit():
            result["generic"] += int(sym)
        elif sym in ("W", "U", "B", "G"):
            result[sym] += 1
        elif re.fullmatch(r"[WUBRG]/[WUBRG]", sym):
            # A two-colour hybrid symbol: one mana that either of its colours
            # pays (owner decision 2026-11-30).
            result["hybrid"].append(frozenset(sym.split("/")))
        elif re.fullmatch(r"[WUBRG]/P", sym):
            # A Phyrexian symbol ({B/P}, Vraska, Betrayal's Sting; {U/P},
            # Tezzeret's Gambit) is paid with 2 life: no mana (owner
            # decision 2026-11-30).
            pass
        else:
            raise ValueError(
                f"mana_simulation_creeping_corruption: {{{sym}}} in {mana_cost} is not priced here: this module reads "
                "numbers, {X}, W, U, B and G, two-colour hybrid symbols and Phyrexian symbols (2 life)")
    result["total"] = (result["generic"] + result["W"] + result["U"] + result["B"] + result["G"]
                       + len(result["hybrid"]))
    return result


# --- Rock definitions ---

ROCK_DEFS = {
    "Sol Ring":          {"cmc": 1, "colors": frozenset({"C"}), "count": 2, "burst": False},
    "Arcane Signet":     {"cmc": 2, "colors": frozenset({"W", "U", "B", "G"}), "count": 1, "burst": False},
    # "This artifact enters tapped.": no mana the turn it is cast.
    "Glistening Sphere": {"cmc": 3, "colors": frozenset({"W", "U", "B", "G"}), "count": 1, "burst": False,
                          "enters_tapped": True},
}

# --- Dork definitions (summoning sickness: produce mana turn after cast) ---

DORK_DEFS = {
    "Birds of Paradise":    {"cast_pips": {"generic": 0, "G": 1}, "colors": frozenset({"W", "U", "B", "G"})},
    "Noble Hierarch":       {"cast_pips": {"generic": 0, "G": 1}, "colors": frozenset({"W", "U", "G"})},
    "Llanowar Elves":       {"cast_pips": {"generic": 0, "G": 1}, "colors": frozenset({"G"})},
    "Elves of Deep Shadow": {"cast_pips": {"generic": 0, "G": 1}, "colors": frozenset({"B"})},
    # Vivid: one mana of each colour among permanents you control
    # (GameState._vivid_sources); "colors" is its own green, the floor.
    "Bloom Tender":         {"cast_pips": {"generic": 1, "G": 1}, "colors": frozenset({"G"}), "vivid": True},
}

# --- Land subtype definitions ---

PLAINS_TYPED = {"Plains", "Temple Garden", "Hallowed Fountain", "Godless Shrine", "Indatha Triome", "Turbulent Moor"}
ISLAND_TYPED = {"Island", "Breeding Pool", "Hallowed Fountain", "Watery Grave", "Zagoth Triome"}
SWAMP_TYPED = {"Swamp", "Overgrown Tomb", "Watery Grave", "Godless Shrine", "Zagoth Triome", "Indatha Triome", "Turbulent Moor"}
FOREST_TYPED = {"Forest", "Breeding Pool", "Temple Garden", "Overgrown Tomb", "Zagoth Triome", "Indatha Triome"}

BASIC_LANDS = {"Plains", "Island", "Swamp", "Forest"}

ALWAYS_TAPPED = {"Zagoth Triome", "Indatha Triome", "Path of Ancestry", "Seaside Citadel"}

TYPED_FETCH_LANDS = {
    "Polluted Delta":    {"targets": ISLAND_TYPED | SWAMP_TYPED},
    "Flooded Strand":    {"targets": ISLAND_TYPED | PLAINS_TYPED},
    "Verdant Catacombs": {"targets": SWAMP_TYPED | FOREST_TYPED},
    "Windswept Heath":   {"targets": FOREST_TYPED | PLAINS_TYPED},
    "Marsh Flats":       {"targets": SWAMP_TYPED | PLAINS_TYPED},
    "Fabled Passage":    {"targets": BASIC_LANDS, "fetched_tapped_below_lands": 4},
}
FETCH_LANDS = set(TYPED_FETCH_LANDS.keys())

FAST_LANDS = {
    "Darkslick Shores":  frozenset({"U", "B"}),
    "Blooming Marsh":    frozenset({"B", "G"}),
    "Razorverge Thicket": frozenset({"W", "G"}),
    "Botanical Sanctum": frozenset({"U", "G"}),
}

PAIN_LANDS = {
    "Llanowar Wastes":  frozenset({"B", "G"}),
    "Yavimaya Coast":   frozenset({"U", "G"}),
    "Underground River": frozenset({"U", "B"}),
    "Caves of Koilos":  frozenset({"W", "B"}),
    "Brushland":        frozenset({"W", "G"}),
    "City of Brass":    frozenset({"W", "U", "B", "G"}),
}


def land_enters_tapped(name: str, battlefield_lands: list[str]) -> bool:
    """Whether a land enters tapped, given the other lands on the battlefield
    as it enters. A land with no rule here enters untapped: basics, Command
    Tower, Exotic Orchard, Reflecting Pool, City of Brass, the colourless
    lands, pain lands and shock lands (2 life paid)."""
    if name in ALWAYS_TAPPED:
        return True
    if name in FAST_LANDS:
        return len(battlefield_lands) > 2
    if name == "Turbulent Moor":
        # Card: untapped once opponents control eight or more lands. This
        # module's reading (kept, plan decision 3): from the third land drop.
        return len(battlefield_lands) < 2
    if name == "Agadeem's Awakening // Agadeem, the Undercrypt":
        return True
    return False


# Types a land could produce beyond the mana this module counts for it, which
# Reflecting Pool copies: The Seedcore's "{T}: Add one mana of any color.
# Spend this mana only to cast Phyrexian creature spells." is restricted mana
# (PHYREXIAN_ONLY), but the Pool copies the type, not the restriction.
COULD_ALSO_PRODUCE = {"The Seedcore": frozenset({"W", "U", "B", "G"})}


# The Seedcore's one mana: {C}, or any colour for a Phyrexian creature spell
# (ManaPool.for_phyrexian_creature). It matches no colour, so every other cost
# and the colour figures read it as colourless.
PHYREXIAN_ONLY = frozenset({"any colour for a Phyrexian creature spell"})

# The order in which mana of one kind pays generic (the module docstring).
ONE_KIND_ORDER = [frozenset({"C"}), PHYREXIAN_ONLY, *(frozenset({colour}) for colour in "WUBRG")]


def reflecting_pool_sources(other_lands: list[str]) -> list[frozenset]:
    """Reflecting Pool: "{T}: Add one mana of any type that a land you control
    could produce." One mana of the colours the other lands could produce
    (tapped or not, costs ignored); {C} when they could produce colourless
    mana only; nothing alone. Another Pool has no type of its own to copy."""
    types: set[str] = set()
    for land in other_lands:
        if land == "Reflecting Pool":
            continue
        types |= COULD_ALSO_PRODUCE.get(land, frozenset())
        for atom in compute_land_sources(land, []):
            if atom != PHYREXIAN_ONLY:
                types |= atom
    colours = types - {"C"}
    if colours:
        return [frozenset(colours)]
    if "C" in types:
        return [frozenset({"C"})]
    return []


def compute_land_sources(name: str, other_lands: list[str]) -> list[frozenset]:
    """The mana one untapped land makes: one atom (the colours it may be)
    per mana. ``other_lands`` are the other lands you control, which only
    Reflecting Pool reads. Every land of the deck has an entry; any other
    land stops the run."""
    if name == "Plains":
        return [frozenset({"W"})]
    if name == "Island":
        return [frozenset({"U"})]
    if name == "Swamp":
        return [frozenset({"B"})]
    if name == "Forest":
        return [frozenset({"G"})]

    if name == "Reflecting Pool":
        return reflecting_pool_sources(other_lands)

    # Command Tower and Path of Ancestry: the commander's colours. City of
    # Brass: any colour. Exotic Orchard: the commander's colours (a goldfish
    # has no opponents).
    if name in {"Command Tower", "Exotic Orchard", "City of Brass", "Path of Ancestry"}:
        return [frozenset({"W", "U", "B", "G"})]

    if name == "Seaside Citadel":
        return [frozenset({"G", "W", "U"})]

    if name == "Breeding Pool":
        return [frozenset({"U", "G"})]
    if name == "Temple Garden":
        return [frozenset({"W", "G"})]
    if name == "Overgrown Tomb":
        return [frozenset({"B", "G"})]
    if name == "Watery Grave":
        return [frozenset({"U", "B"})]
    if name == "Hallowed Fountain":
        return [frozenset({"W", "U"})]
    if name == "Godless Shrine":
        return [frozenset({"W", "B"})]
    if name == "Turbulent Moor":
        return [frozenset({"W", "B"})]

    if name == "Zagoth Triome":
        return [frozenset({"U", "B", "G"})]
    if name == "Indatha Triome":
        return [frozenset({"W", "B", "G"})]

    if name in FAST_LANDS:
        return [FAST_LANDS[name]]

    if name in PAIN_LANDS:
        return [PAIN_LANDS[name]]

    if name == "Agadeem's Awakening // Agadeem, the Undercrypt":
        return [frozenset({"B"})]

    # "{T}: Add {C}."
    if name in {"Karn's Bastion", "Inkmoth Nexus"}:
        return [frozenset({"C"})]
    if name == "The Seedcore":
        return [PHYREXIAN_ONLY]

    # Fetch lands make no mana: each is cracked as it is played.
    if name in FETCH_LANDS:
        return []

    raise ValueError(f"mana_simulation_creeping_corruption: no land entry for {name!r}; "
                     "add one to compute_land_sources from the card's text")


# --- ManaPool ---


class ManaPool:
    def __init__(self, sources=None):
        self.sources: list[frozenset] = list(sources) if sources else []

    @property
    def total(self) -> int:
        return len(self.sources)

    def count_color(self, color: str) -> int:
        return sum(1 for s in self.sources if color in s)

    def _allocate(self, pips: dict) -> tuple[bool, list[frozenset] | None]:
        needed = {c: pips.get(c, 0) for c in "WUBG"}
        generic = pips.get("generic", 0)
        hybrid = pips.get("hybrid", [])
        total_needed = sum(needed.values()) + generic + len(hybrid)

        if self.total < total_needed:
            return False, None

        available = list(self.sources)

        for _ in range(sum(needed.values())):
            best_color = None
            best_ratio = float("inf")
            for color in "WUBG":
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

        # Hybrid symbols after the coloured pips: each takes the narrowest
        # source that makes one of its colours.
        # Known limit: greedy, so a payable cost that mixes fixed colours and hybrid symbols, or two
        # hybrid pairs, can be refused ({G/U}{W} from Temple Garden, then Godless Shrine); no deck card
        # has one.
        for colours in hybrid:
            fits = [i for i, s in enumerate(available) if s & colours]
            if not fits:
                return False, None
            available.pop(min(fits, key=lambda i: len(available[i])))

        # Generic mana, in the module docstring's order.
        available.sort(key=lambda s: (len(s), ONE_KIND_ORDER.index(s) if len(s) == 1 else 0))
        if len(available) < generic:
            return False, None

        remaining = available[generic:]
        return True, remaining

    def can_cast(self, pips: dict) -> bool:
        success, _ = self._allocate(pips)
        return success

    def for_phyrexian_creature(self) -> "ManaPool":
        """The pool as it pays for a Phyrexian creature spell."""
        return ManaPool([frozenset({"W", "U", "B", "G"}) if s == PHYREXIAN_ONLY else s for s in self.sources])

    def after_spending(self, pips: dict) -> "ManaPool":
        success, remaining = self._allocate(pips)
        if not success:
            return ManaPool()
        return ManaPool(remaining)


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
        if name in ROCK_DEFS or name in DORK_DEFS:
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
    sources = sum(1 for c in hand if c in land_set or c in ROCK_DEFS or c in DORK_DEFS)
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
    ramp_cards = set(ROCK_DEFS) | set(DORK_DEFS)
    candidates = [c for c in hand if c not in land_set and c not in ramp_cards]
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
        self.tapped_rocks: set[int] = set()  # indices into battlefield_rocks
        self.battlefield_dorks: list[str] = []
        self.dorks_active: list[str] = []
        self.metadata = metadata
        self.land_set = land_set
        # Per turn, its points: (the pool spendable then, a spell in the hand
        # castable from it then).
        self.mana_per_turn: list[list[tuple[ManaPool, bool]]] = []
        self.points: list[tuple[ManaPool, bool]] = []
        self.mulligan_attempt = 0

    def draw(self, n: int = 1):
        for _ in range(n):
            if self.library:
                self.hand.append(self.library.pop())

    def count_lands_in_hand(self) -> int:
        return sum(1 for c in self.hand if c in self.land_set)

    def _is_land(self, name: str) -> bool:
        return name in self.land_set

    def _other_lands(self, index: int) -> list[str]:
        """The lands on the battlefield other than the one at ``index``."""
        return self.battlefield_lands[:index] + self.battlefield_lands[index + 1:]

    def _vivid_sources(self) -> list[frozenset]:
        """Bloom Tender: one mana of each colour among the creature cards on
        the battlefield, its own green always among them."""
        colours = {"G"}
        for dork in self.battlefield_dorks:
            meta = self.metadata.get(dork, {})
            if "Creature" in meta.get("type_line", ""):
                colours.update(meta.get("colors", []))
        return [frozenset({c}) for c in "WUBRG" if c in colours]

    def _land_play_priority(self, name: str) -> float:
        tapped = land_enters_tapped(name, self.battlefield_lands)
        base = 0 if tapped else 10

        if name in FETCH_LANDS:
            base += 5

        sources = compute_land_sources(name, self.battlefield_lands)
        if sources:
            n_colors = sum(1 for c in "WUBG" if c in sources[0])
            base += n_colors * 2
        return base

    def _find_best_fetchable(self, typed_set: set[str]) -> str | None:
        have_colors = set()
        for i, land in enumerate(self.battlefield_lands):
            for s in compute_land_sources(land, self._other_lands(i)):
                have_colors.update(c for c in s if c != "C")

        candidates = [c for c in self.library if c in typed_set]
        if not candidates:
            return None

        def score(name: str) -> tuple[int, int, int]:
            sources = compute_land_sources(name, self.battlefield_lands)
            if not sources:
                return (0, 0, 0)
            colors = {c for c in sources[0] if c != "C"}
            missing_covered = len(colors - have_colors)
            tapped = 1 if name in ALWAYS_TAPPED else 0
            return (missing_covered, len(colors), -tapped)

        candidates.sort(key=score, reverse=True)
        return candidates[0]

    def compute_mana_pool(self) -> ManaPool:
        pool_sources: list[frozenset] = []

        for i, land in enumerate(self.battlefield_lands):
            if i in self.tapped_lands:
                continue
            pool_sources.extend(compute_land_sources(land, self._other_lands(i)))

        for i, rock in enumerate(self.battlefield_rocks):
            if i in self.tapped_rocks:
                continue
            rdef = ROCK_DEFS[rock]
            for _ in range(rdef["count"]):
                pool_sources.append(rdef["colors"])

        for dork in self.dorks_active:
            ddef = DORK_DEFS[dork]
            if ddef.get("vivid"):
                pool_sources.extend(self._vivid_sources())
            else:
                pool_sources.append(ddef["colors"])

        return ManaPool(pool_sources)

    def _point(self, pool: ManaPool) -> ManaPool:
        """Record a point of the turn: the pool spendable now, and whether a
        spell in the hand now is castable from it."""
        self.points.append((pool, bool(can_cast_from_hand(self, pool))))
        return pool

    def play_turn(self):
        # Draw step, turn 1 included: the simulation models a four-player
        # free-for-all Commander game, in which no player skips the draw step
        # of their first turn (CR 103.8c).
        self.draw(1)

        self.tapped_lands.clear()
        self.tapped_rocks.clear()
        self.dorks_active = list(self.battlefield_dorks)

        hand_lands = [(self._land_play_priority(c), c) for c in self.hand if self._is_land(c)]
        hand_lands.sort(reverse=True)

        if hand_lands:
            _, land_name = hand_lands[0]
            self.hand.remove(land_name)

            if land_name in TYPED_FETCH_LANDS:
                fetch_def = TYPED_FETCH_LANDS[land_name]
                targets = fetch_def["targets"]
                target = self._find_best_fetchable(targets)
                if target:
                    self.library.remove(target)
                    # The found land enters by its own rule (on the lands
                    # out before it), and Fabled Passage's basic tapped
                    # below four lands.
                    tapped = land_enters_tapped(target, self.battlefield_lands)
                    self.battlefield_lands.append(target)
                    threshold = fetch_def.get("fetched_tapped_below_lands")
                    if tapped or (threshold is not None and len(self.battlefield_lands) < threshold):
                        self.tapped_lands.add(len(self.battlefield_lands) - 1)
            else:
                tapped = land_enters_tapped(land_name, self.battlefield_lands)
                self.battlefield_lands.append(land_name)
                if tapped:
                    self.tapped_lands.add(len(self.battlefield_lands) - 1)

        # A point after the land drop and after each card paid for.
        self.points = []
        pool = self._point(self.compute_mana_pool())
        self._try_cast_ramp(pool)

        self.mana_per_turn.append(self.points)

    def _try_cast_ramp(self, pool: ManaPool):
        priority_order = [
            ("rock", "Sol Ring"),
            ("rock", "Arcane Signet"),
            ("dork", "Llanowar Elves"),
            ("dork", "Elves of Deep Shadow"),
            ("dork", "Noble Hierarch"),
            ("dork", "Birds of Paradise"),
            ("dork", "Bloom Tender"),
            ("rock", "Glistening Sphere"),
        ]

        for ramp_type, name in priority_order:
            if name not in self.hand:
                continue

            if ramp_type == "rock":
                pips = parse_mana_cost(
                    self.metadata.get(name, {}).get("mana_cost", ""))
                if pool.can_cast(pips):
                    pool = pool.after_spending(pips)
                    self.hand.remove(name)
                    self.battlefield_rocks.append(name)
                    rdef = ROCK_DEFS[name]
                    if rdef.get("enters_tapped"):
                        self.tapped_rocks.add(len(self.battlefield_rocks) - 1)
                    else:
                        pool = ManaPool(pool.sources + [rdef["colors"]] * rdef["count"])
                    pool = self._point(pool)

            elif ramp_type == "dork":
                ddef = DORK_DEFS[name]
                pips = ddef["cast_pips"]
                if pool.can_cast(pips):
                    pool = pool.after_spending(pips)
                    self.hand.remove(name)
                    self.battlefield_dorks.append(name)
                    pool = self._point(pool)


def commander_mulligan(decklist: list[str], metadata: dict,
                       land_set: set[str]) -> GameState:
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
    ramp_cards = set(ROCK_DEFS) | set(DORK_DEFS)
    castable = []
    for card in state.hand:
        if card in ramp_cards or card in state.land_set:
            continue
        meta = state.metadata.get(card, {})
        mc = meta.get("mana_cost", "")
        if not mc:
            continue
        pips = parse_mana_cost(mc)
        # Known limit: a cost of Phyrexian symbols only (paid with life) reads as 0 and is skipped here.
        if pips["total"] == 0 and not pips["X"]:
            continue
        front = meta["type_line"].split("//")[0]
        paying = pool.for_phyrexian_creature() if "Creature" in front and "Phyrexian" in front else pool
        if paying.can_cast(pips):
            castable.append(card)
    return castable


# --- Simulation ---


def run_simulation(decklist: list[str], metadata: dict, num_games: int = NUM_GAMES) -> dict:
    land_set = set()
    for name in set(decklist):
        meta = metadata.get(name, {})
        if "Land" in meta.get("type_line", ""):
            land_set.add(name)
    # Every land has an entry in the land tables: one with none stops the run,
    # before the first shuffle, whether or not a game draws it.
    for name in sorted(land_set):
        compute_land_sources(name, [])

    mana_by_turn = {t: [] for t in range(1, NUM_TURNS + 1)}
    w_by_turn = {t: [] for t in range(1, NUM_TURNS + 1)}
    u_by_turn = {t: [] for t in range(1, NUM_TURNS + 1)}
    b_by_turn = {t: [] for t in range(1, NUM_TURNS + 1)}
    g_by_turn = {t: [] for t in range(1, NUM_TURNS + 1)}
    hand_land_counts = Counter()
    mulligan_attempts = Counter()

    zero_w_by_turn = {t: 0 for t in range(1, NUM_TURNS + 1)}
    zero_u_by_turn = {t: 0 for t in range(1, NUM_TURNS + 1)}
    zero_b_by_turn = {t: 0 for t in range(1, NUM_TURNS + 1)}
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
            lands_before = len(state.battlefield_lands)
            state.play_turn()
            lands_after = len(state.battlefield_lands)

            # The turn's points: the total and each colour at their own
            # highest point; Atraxa and a castable spell at one point.
            points = state.mana_per_turn[-1]
            pools = [pool for pool, _ in points]
            colour = {c: max(pool.count_color(c) for pool in pools) for c in "WUBG"}

            mana_by_turn[t].append(max(pool.total for pool in pools))
            w_by_turn[t].append(colour["W"])
            u_by_turn[t].append(colour["U"])
            b_by_turn[t].append(colour["B"])
            g_by_turn[t].append(colour["G"])

            if colour["W"] == 0:
                zero_w_by_turn[t] += 1
            if colour["U"] == 0:
                zero_u_by_turn[t] += 1
            if colour["B"] == 0:
                zero_b_by_turn[t] += 1
            if colour["G"] == 0:
                zero_g_by_turn[t] += 1

            # Atraxa: {G}{W}{U}{B} = 1W 1U 1B 1G, a Phyrexian creature spell
            cmd_pips = {"W": 1, "U": 1, "B": 1, "G": 1}
            if cmd_cast_turn is None and any(pool.for_phyrexian_creature().can_cast(cmd_pips) for pool in pools):
                cmd_cast_turn = t
                commander_by_turn[t] += 1

            if any(castable for _, castable in points):
                castable_spell_by_turn[t] += 1
            elif t <= 4:
                cast_every_turn = False

            if t <= 2 and lands_after > lands_before:
                new_idx = lands_after - 1
                if new_idx in state.tapped_lands:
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
        "g_by_turn": g_by_turn,
        "hand_land_counts": hand_land_counts,
        "mulligan_attempts": mulligan_attempts,
        "zero_w_by_turn": zero_w_by_turn,
        "zero_u_by_turn": zero_u_by_turn,
        "zero_b_by_turn": zero_b_by_turn,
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


# --- Static analysis ---


def print_static_analysis(decklist: list[str], metadata: dict,
                          classified: dict):
    print("=" * 65)
    print("STATIC ANALYSIS — CREEPING CORRUPTION")
    print("=" * 65)

    print(f"\n--- Deck Composition ---")
    print(f"Total cards (excl. commander): {len(decklist)}")
    print(f"Lands: {len(classified['lands'])}")
    print(f"Mana rocks/dorks: {len(classified['rocks'])}")
    print(f"Spells/creatures: {len(classified['spells'])}")

    cmcs = []
    for name in decklist:
        meta = metadata.get(name, {})
        if "Land" not in meta.get("type_line", ""):
            cmc = meta.get("cmc", 0)
            if isinstance(cmc, (int, float)):
                cmcs.append(int(cmc))

    avg_cmc = statistics.mean(cmcs) if cmcs else 0
    print(f"\nAverage CMC (non-land): {avg_cmc:.2f}")

    total_W, total_U, total_B, total_G = 0, 0, 0, 0
    for name in decklist:
        meta = metadata.get(name, {})
        mc = meta.get("mana_cost", "")
        if "Land" in meta.get("type_line", ""):
            continue
        pips = parse_mana_cost(mc)
        total_W += pips["W"]
        total_U += pips["U"]
        total_B += pips["B"]
        total_G += pips["G"]

    total_pips = total_W + total_U + total_B + total_G
    if total_pips > 0:
        print(f"\n--- Pip Demand ---")
        print(f"  {{W}}: {total_W}  {{U}}: {total_U}  {{B}}: {total_B}  {{G}}: {total_G}")
        print(f"  Ratio: {total_W/total_pips*100:.0f}% W / {total_U/total_pips*100:.0f}% U / "
              f"{total_B/total_pips*100:.0f}% B / {total_G/total_pips*100:.0f}% G")



# --- Results ---


def print_results(stats: dict):
    total = NUM_GAMES

    print("\n" + "=" * 65)
    print(f"MONTE CARLO SIMULATION — CREEPING CORRUPTION ({NUM_GAMES:,} games, {NUM_TURNS} turns)")
    print("=" * 65)

    print(f"\n--- Mana Available per Turn ---")
    print(f"  {'Turn':<6} {'Median':>7} {'P25':>7} {'P75':>7} {'Mean':>7}")
    print(f"  {'-'*34}")
    for t in range(1, NUM_TURNS + 1):
        data = stats["mana_by_turn"][t]
        med = statistics.median(data)
        p25 = statistics.quantiles(data, n=4)[0]
        p75 = statistics.quantiles(data, n=4)[2]
        mean = statistics.mean(data)
        print(f"    T{t:<4} {med:>7.0f} {p25:>7.0f} {p75:>7.0f} {mean:>7.1f}")

    mull = stats["mulligan_attempts"]
    print(f"\n  Mulligan stats:")
    print(f"    Kept first hand:     {mull.get(0, 0)/total*100:>5.1f}%")
    print(f"    Free mulligan:       {mull.get(1, 0)/total*100:>5.1f}%")
    print(f"    Paid mulligan (→6):  {mull.get(2, 0)/total*100:>5.1f}%")

    print(f"\n--- Color Balance ---")
    for t in range(1, NUM_TURNS + 1):
        w = statistics.mean(stats["w_by_turn"][t])
        u = statistics.mean(stats["u_by_turn"][t])
        b = statistics.mean(stats["b_by_turn"][t])
        g = statistics.mean(stats["g_by_turn"][t])
        print(f"    T{t}: W={w:.1f} U={u:.1f} B={b:.1f} G={g:.1f}")

    print(f"\n  Color screw (0 sources):")
    for t in range(2, NUM_TURNS + 1):
        w_pct = stats["zero_w_by_turn"][t] / total * 100
        u_pct = stats["zero_u_by_turn"][t] / total * 100
        b_pct = stats["zero_b_by_turn"][t] / total * 100
        g_pct = stats["zero_g_by_turn"][t] / total * 100
        print(f"    T{t}: 0W={w_pct:.1f}% 0U={u_pct:.1f}% 0B={b_pct:.1f}% 0G={g_pct:.1f}%")

    print(f"\n--- Commander Timing (Atraxa {{W}}{{U}}{{B}}{{G}}) ---")
    for t in range(2, NUM_TURNS + 1):
        count = stats["commander_by_turn"][t]
        print(f"    By T{t}: {count/total*100:.1f}%")


def main():
    parser = argparse.ArgumentParser(
        description="Monte Carlo mana simulation for Creeping Corruption (Atraxa)")
    parser.add_argument("--json", action="store_true",
                        help="Write simulation.json via export pipeline")
    args = parser.parse_args()

    deck_file = PROJECT_ROOT / "data" / "commanders" / "creeping-corruption" / "deck.json"
    with open(deck_file) as f:
        deck_data = json.load(f)
    with open(METADATA_FILE) as f:
        metadata = json.load(f)

    print("Building Creeping Corruption decklist...")
    decklist = build_decklist(deck_data)
    print(f"Decklist: {len(decklist)} cards")

    classified = classify_cards(decklist, metadata)

    if args.json:
        import export_simulation_results as exporter
        result = exporter.export_wubg_poison(metadata)
        if not exporter.validate_output(result, "creeping-corruption"):
            raise ValueError("export_wubg_poison produced invalid simulation output")
        JSON_OUTPUT.parent.mkdir(parents=True, exist_ok=True)
        with open(JSON_OUTPUT, "w") as f:
            json.dump(result, f, indent=2)
        print(f"Written: {JSON_OUTPUT}")
        print(f"Size: {JSON_OUTPUT.stat().st_size / 1024:.1f} KB")
        return

    print_static_analysis(decklist, metadata, classified)

    n_workers = os.cpu_count() or 4
    chunk_size = NUM_GAMES // n_workers
    remainder = NUM_GAMES % n_workers
    chunks = [chunk_size + (1 if i < remainder else 0) for i in range(n_workers)]

    print(f"\nRunning {NUM_GAMES:,} game simulations ({n_workers} workers)...")
    with multiprocessing.Pool(n_workers) as pool:
        results = pool.map(_run_chunk, [(decklist, metadata, n) for n in chunks])
    stats = merge_stats(results)

    print_results(stats)
    print("\n" + "=" * 65)


if __name__ == "__main__":
    main()
