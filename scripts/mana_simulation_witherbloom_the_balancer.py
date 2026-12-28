#!/usr/bin/env python3
"""Monte Carlo mana base simulation for Witherbloom Balance (Witherbloom, the Balancer).

Simulates 100,000 games measuring mana production, color balance, and curve
efficiency turns 1-10 for the Golgari decklist.

Commander: Witherbloom, the Balancer ({6}{B}{G}, CMC 8); affinity for creatures self-discount

Lands (approved mana-table fix, 2026-11-30): every land of the deck has its
own entry in `land_enters_tapped` (how it enters) and `compute_land_mana`
(what it makes untapped); a land with no entry in either stops the run with
an error naming the card, checked for every land of the decklist before the
first shuffle, whether or not a game draws it. The readings, from the card texts:
- Crypt of Agadeem, Memorial to Folly and Hagra Broodpit enter tapped and
  make {B}; Hissing Quagmire enters tapped and makes {B} or {G}; Krosan Verge
  and Myriad Landscape enter tapped and make {C}. Crypt of Agadeem's
  graveyard ability, Memorial to Folly's return and the two search abilities
  of Krosan Verge and Myriad Landscape are not modelled (floors).
- Exotic Orchard makes one mana of the commander's colours, {B} or {G} (a
  goldfish has no opponents).
- Tainted Wood makes {C}, or {B} or {G} while a Swamp-typed land is on the
  battlefield, read at the turn's first point: a Swamp-typed land Three Visits
  finds later that turn (Overgrown Tomb, Underground Mortuary) does not turn an
  unspent Wood's {C} into a colour until the next turn (a floor: Forest, Sol
  Ring, High Market and the Wood, Three Visits paid from the first two on turn
  3 and finding Overgrown Tomb, do not then pay Enduring Vitality; the cards
  allow it).
- Twilight Mire is read as a free {B} or {G} (a documented stand-in: the card
  makes {C} alone, and two mana of its colours for {B/G}).
- Verdant Catacombs is cracked as it is played; the land it finds enters as
  its own text says (Underground Mortuary tapped), and that land is the
  turn's land drop.

Mana is read at the points of each turn (spendable-mana reading, owner-
approved 2026-11-30): after the land drop, and after each rock, mana creature
and Three Visits is paid for (what is left, plus a new rock's mana or the
untapped land Three Visits found; a mana creature adds nothing that turn).
The turn's total and each colour are the highest over those points; the
commander (its affinity counting the mana creatures of cost {G} out at that
point, beside an estimate of the other creatures that takes in Badgermole
Cub, Bloom Tender and Enduring Vitality) and "a spell castable" count when
payable at one of them.

Three Visits takes Overgrown Tomb first (untapped: the 2 life is always paid),
then a Forest, then Underground Mortuary (tapped); with none left it is not
cast. The land it finds is never the turn's land drop.

Mana creatures read below what the cards say (floors):
- Bloom Tender makes {G} only (a black permanent would add {B}).
- Enduring Vitality makes one {B} or {G} itself; the ability it gives the
  other creatures is not read.
- Badgermole Cub adds nothing the turn it is cast; from the next turn, one {G}
  for its land creature and one for each other mana creature.

Generic takes {C}; then mana of one colour, in the order W, U, B, R, G; then
wider mana, the fewest colours first, among equals as they stand.
"""

import argparse
import copy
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
DECK_FILE = PROJECT_ROOT / "data" / "commanders" / "witherbloom-the-balancer" / "deck.json"
METADATA_FILE = PROJECT_ROOT / "data" / "card-metadata.json"
JSON_OUTPUT = PROJECT_ROOT / "data" / "commanders" / "witherbloom-the-balancer" / "simulation.json"

NUM_GAMES = 100_000
NUM_TURNS = 10

# --- Mana cost parser ---

def parse_mana_cost(mana_cost: str) -> dict:
    """Parse mana_cost string into pip breakdown.

    "{2}{B}{G}" -> {generic: 2, B: 1, G: 1, total: 4}
    "{B}{B}{B}" -> {generic: 0, B: 3, G: 0, total: 3}
    "{X}{B}{B}" -> {generic: 0, B: 2, G: 0, total: 2, X: True}

    Split cards (//): parse first half only.
    """
    if "//" in mana_cost:
        mana_cost = mana_cost.split("//")[0].strip()

    result = {"generic": 0, "B": 0, "G": 0, "total": 0, "X": False}
    symbols = re.findall(r"\{([^}]+)\}", mana_cost)
    for sym in symbols:
        if sym == "X":
            result["X"] = True
        elif sym.isdigit():
            result["generic"] += int(sym)
        elif sym == "B":
            result["B"] += 1
        elif sym == "G":
            result["G"] += 1
        elif re.fullmatch(r"[WUBRG]/P", sym):
            pass  # A Phyrexian symbol is paid with 2 life: no mana (owner decision 2026-11-30).
        else:
            raise ValueError(
                f"mana_simulation_witherbloom_the_balancer: {{{sym}}} in {mana_cost} is not priced here: this module reads "
                "numbers, {X}, B and G and Phyrexian symbols (2 life); "
                "a two-colour hybrid symbol is read in mana_simulation_perpetual_bloom.py")
    result["total"] = result["generic"] + result["B"] + result["G"]
    return result


# --- Rock definitions ---

ROCK_DEFS = {
    "Sol Ring":        {"cmc": 1, "B": 0, "G": 0, "C": 2, "burst": False},
    "Arcane Signet":   {"cmc": 2, "B": 1, "G": 1, "C": 0, "burst": False, "flexible": True},
}

# --- Mana dork definitions ---
# Dorks are cast for their printed cost and produce mana from the turn AFTER
# they're cast. Badgermole Cub's {G} is read off the board (compute_mana_pool).

DORK_DEFS = {
    "Birds of Paradise":    {"cmc": 1, "B": 1, "G": 1, "C": 0, "flexible": True},
    "Elves of Deep Shadow": {"cmc": 1, "B": 1, "G": 0, "C": 0, "flexible": False},
    "Llanowar Elves":       {"cmc": 1, "B": 0, "G": 1, "C": 0, "flexible": False},
    "Badgermole Cub":       {"cmc": 2, "B": 0, "G": 0, "C": 0, "flexible": False},
    "Bloom Tender":         {"cmc": 2, "B": 0, "G": 1, "C": 0, "flexible": False},
    "Enduring Vitality":    {"cmc": 3, "B": 1, "G": 1, "C": 0, "flexible": True},
}

# Mana creatures a mulligan keeps no hand for, and which the commander's
# affinity does not count one by one: its estimate of the other creatures
# includes them (owner decisions 2026-12-22).
ESTIMATED_DORKS = {"Badgermole Cub", "Bloom Tender", "Enduring Vitality"}

# The mana sources, beside the lands, a mulligan counts, in the keep and in the
# bottom decision.
KEEPABLE_SOURCES = (set(ROCK_DEFS) | set(DORK_DEFS)) - ESTIMATED_DORKS

# --- Sorcery ramp ---

THREE_VISITS = "Three Visits"
# The Forest cards it finds, first choice first.
THREE_VISITS_FINDS = ("Overgrown Tomb", "Forest", "Underground Mortuary")

# --- Land definitions ---

HAGRA = "Hagra Mauling // Hagra Broodpit"   # played as its land face, Hagra Broodpit

# Tainted Wood is in neither colour set: it makes {B} or {G} only beside a
# Swamp (compute_land_mana).
B_PRODUCING_LANDS = {
    "Swamp", "Overgrown Tomb", "Command Tower", "Blooming Marsh",
    "Woodland Cemetery", "Llanowar Wastes",
    "Deathcap Glade", "Underground Mortuary",
    "Castle Locthwain",
    "Twilight Mire", "Exotic Orchard", "Hissing Quagmire",
    "Bojuka Bog", "Crypt of Agadeem", "Memorial to Folly", HAGRA,
}

G_PRODUCING_LANDS = {
    "Forest", "Overgrown Tomb", "Command Tower", "Blooming Marsh",
    "Woodland Cemetery", "Llanowar Wastes",
    "Deathcap Glade", "Underground Mortuary",
    "Twilight Mire", "Exotic Orchard", "Hissing Quagmire",
}

C_ONLY_LANDS = {
    "Phyrexian Tower", "High Market", "Krosan Verge", "Myriad Landscape",
}

# Lands that enter tapped, with no condition ("This land enters tapped.").
ALWAYS_TAPPED_LANDS = {
    "Bojuka Bog", "Underground Mortuary", "Hissing Quagmire", "Crypt of Agadeem",
    "Memorial to Folly", HAGRA, "Krosan Verge", "Myriad Landscape",
}

# Lands that enter untapped, with no condition. Overgrown Tomb: its 2 life is
# paid. Verdant Catacombs is cracked as it is played (play_turn).
UNTAPPED_LANDS = {
    "Swamp", "Forest", "Command Tower", "Overgrown Tomb", "Verdant Catacombs",
    "Twilight Mire", "Llanowar Wastes", "Tainted Wood", "Exotic Orchard",
    "Phyrexian Tower", "High Market",
}

# Lands with Swamp subtype (for Woodland Cemetery checks, fetch targets)
SWAMP_TYPED_LANDS = {"Swamp", "Overgrown Tomb", "Underground Mortuary"}
# Lands with Forest subtype
FOREST_TYPED_LANDS = {"Forest", "Overgrown Tomb", "Underground Mortuary"}

BASIC_SWAMPS = {"Swamp"}
BASIC_FORESTS = {"Forest"}


def build_decklist(deck_data: dict) -> list[str]:
    """Build the 99-card decklist for Witherbloom Balance."""
    cards = []
    for card in deck_data["decklist"]:
        qty = card.get("quantity", 1)
        cards.extend([card["name"]] * qty)
    return cards


def classify_cards(decklist: list[str], metadata: dict) -> dict:
    """Classify each card as land, rock, or spell.

    Rocks include mana rocks and mana dorks (both are ramp).
    """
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


# --- Board state helpers ---

def land_enters_tapped(name: str, battlefield_lands: list[str]) -> bool:
    """Determine if a land enters tapped, given the lands already on the
    battlefield. A land with no entry here stops the run."""
    other_count = len(battlefield_lands)

    if name in ALWAYS_TAPPED_LANDS:
        return True

    if name in UNTAPPED_LANDS:
        return False

    if name == "Deathcap Glade":
        return other_count < 2

    if name == "Woodland Cemetery":
        has_swamp_or_forest = any(
            l in SWAMP_TYPED_LANDS or l in FOREST_TYPED_LANDS
            for l in battlefield_lands
        )
        return not has_swamp_or_forest

    if name == "Blooming Marsh":
        return other_count >= 3

    if name == "Castle Locthwain":
        swamp_in_play = any(l in SWAMP_TYPED_LANDS for l in battlefield_lands)
        return not swamp_in_play

    raise ValueError(f"mana_simulation_witherbloom_the_balancer: no land entry for {name}")


class ManaPool:
    """Tracks available B, G, C mana and flexible sources."""
    def __init__(self):
        self.B = 0
        self.G = 0
        self.C = 0
        self.flexible = 0  # can be B or G

    @property
    def total(self):
        return self.B + self.G + self.C + self.flexible

    def can_cast(self, pips: dict) -> bool:
        """Check if we can cast a spell with the given pip requirements."""
        need_B = pips["B"]
        need_G = pips["G"]
        need_generic = pips["generic"]

        avail_B = self.B
        avail_G = self.G
        avail_C = self.C
        avail_flex = self.flexible

        # Assign fixed B sources to B pips
        used_B = min(avail_B, need_B)
        remaining_B = need_B - used_B
        avail_B -= used_B

        # Assign fixed G sources to G pips
        used_G = min(avail_G, need_G)
        remaining_G = need_G - used_G
        avail_G -= used_G

        # Use flexible for remaining colored needs
        remaining_colored = remaining_B + remaining_G
        if avail_flex < remaining_colored:
            return False
        avail_flex -= remaining_colored

        # Remaining generic from leftover B, G, C, flexible
        leftover = avail_B + avail_G + avail_C + avail_flex
        return leftover >= need_generic

    def after_spending(self, pips: dict) -> "ManaPool":
        """Return a new ManaPool after spending pips. Assumes can_cast is True."""
        pool = ManaPool()
        pool.B = self.B
        pool.G = self.G
        pool.C = self.C
        pool.flexible = self.flexible

        need_B = pips["B"]
        need_G = pips["G"]
        need_generic = pips["generic"]

        # Spend fixed B
        from_B = min(pool.B, need_B)
        pool.B -= from_B
        need_B -= from_B

        # Spend fixed G
        from_G = min(pool.G, need_G)
        pool.G -= from_G
        need_G -= from_G

        # Spend flexible on remaining colored
        flex_colored = need_B + need_G
        pool.flexible -= flex_colored

        # Spend generic: C first, then leftover B/G, then flexible
        remaining = need_generic
        from_C = min(pool.C, remaining)
        pool.C -= from_C
        remaining -= from_C

        from_B2 = min(pool.B, remaining)
        pool.B -= from_B2
        remaining -= from_B2

        from_G2 = min(pool.G, remaining)
        pool.G -= from_G2
        remaining -= from_G2

        from_flex = min(pool.flexible, remaining)
        pool.flexible -= from_flex

        return pool


def compute_land_mana(name: str, battlefield_lands: list[str]) -> tuple[int, int, int, int]:
    """Return (B, G, C, flexible) mana a single untapped land produces, given
    the lands on the battlefield. A land with no entry here stops the run."""

    # {C} only (Phyrexian Tower's and High Market's sacrifice abilities, and
    # the search abilities of Krosan Verge and Myriad Landscape, are not
    # modelled).
    if name in C_ONLY_LANDS:
        return (0, 0, 1, 0)

    if name == "Verdant Catacombs":
        # Should already be cracked; if somehow on board, treat as 0
        return (0, 0, 0, 0)

    # {B} only.
    if name in {"Castle Locthwain", "Bojuka Bog", "Crypt of Agadeem", "Memorial to Folly", HAGRA}:
        return (1, 0, 0, 0)

    if name == "Tainted Wood":
        # "{T}: Add {B} or {G}. Activate only if you control a Swamp."
        if any(l in SWAMP_TYPED_LANDS for l in battlefield_lands):
            return (0, 0, 0, 1)
        return (0, 0, 1, 0)

    # Dual lands (produce B or G -> flexible). Exotic Orchard: the commander's
    # colours. Twilight Mire: a free {B} or {G} (stand-in, module docstring).
    if name in {
        "Overgrown Tomb", "Command Tower", "Blooming Marsh",
        "Woodland Cemetery", "Llanowar Wastes",
        "Deathcap Glade", "Underground Mortuary",
        "Twilight Mire", "Exotic Orchard", "Hissing Quagmire",
    }:
        f = 1
        return (0, 0, 0, f)

    # Basic Swamp
    if name == "Swamp":
        return (1, 0, 0, 0)

    # Basic Forest
    if name == "Forest":
        return (0, 1, 0, 0)

    raise ValueError(f"mana_simulation_witherbloom_the_balancer: no land entry for {name}")


MAX_MULLIGANS = 2


def should_mulligan(hand: list[str], land_set: set[str]) -> bool:
    """Mulligan if 0-1 mana sources (lands + KEEPABLE_SOURCES)."""
    sources = sum(1 for c in hand if c in land_set or c in KEEPABLE_SOURCES)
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
    candidates = [c for c in hand if c not in land_set and c not in KEEPABLE_SOURCES]
    candidates.sort(key=lambda c: metadata.get(c, {}).get("cmc", 0), reverse=True)
    if len(candidates) < count:
        lands = sorted((c for c in hand if c in land_set), key=land_rank)
        sources = [c for c in hand if c not in land_set and c not in candidates]
        sources.sort(key=lambda c: metadata.get(c, {}).get("cmc", 0), reverse=True)
        candidates += (lands + sources) if len(lands) >= 5 else (sources + lands)
    return candidates[:count]


class GameState:
    def __init__(self, decklist: list[str], metadata: dict, land_set: set[str]):
        self.library = list(decklist)
        random.shuffle(self.library)
        self.hand: list[str] = []
        self.battlefield_lands: list[str] = []
        self.tapped_lands: set[int] = set()  # indices into battlefield_lands
        self.battlefield_rocks: list[str] = []
        self.battlefield_dorks: list[str] = []  # dorks on battlefield (produce mana next turn)
        self.dorks_active: list[str] = []  # dorks that can tap for mana this turn
        self.burst_rocks_active: dict[str, bool] = {}
        self.metadata = metadata
        self.land_set = land_set
        # Each turn's points (module docstring): the pool spendable at each,
        # with the number of mana creatures out then (the commander's affinity;
        # ESTIMATED_DORKS left out).
        self.points_per_turn: list[list[tuple[ManaPool, int]]] = []
        self.mulligan_attempt = 0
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

    def _land_play_priority(self, name: str) -> float:
        """Higher = play first. Untapped > tapped. Color-fixing > mono."""
        tapped = land_enters_tapped(name, self.battlefield_lands)

        if name == "Verdant Catacombs":
            return 20  # Fetch: always play and crack immediately

        if tapped:
            base = 0
        else:
            base = 10

        # Duals (flexible color) get bonus
        if name in B_PRODUCING_LANDS and name in G_PRODUCING_LANDS:
            base += 5
        elif name in B_PRODUCING_LANDS or name in G_PRODUCING_LANDS:
            base += 2

        return base

    def _resolve_fetch(self):
        """Resolve a fetch land: search library for a land card. The land
        found enters as its own text says (land_enters_tapped)."""
        b_sources = sum(1 for l in self.battlefield_lands if l in B_PRODUCING_LANDS)
        g_sources = sum(1 for l in self.battlefield_lands if l in G_PRODUCING_LANDS)

        fetchable = []
        for i, card in enumerate(self.library):
            if card in SWAMP_TYPED_LANDS or card in FOREST_TYPED_LANDS or card in BASIC_SWAMPS or card in BASIC_FORESTS:
                fetchable.append((i, card))

        if not fetchable:
            return

        # Prefer Overgrown Tomb early (both colors), then basic matching color need
        tomb = [(i, c) for i, c in fetchable if c == "Overgrown Tomb"]
        if tomb and len(self.battlefield_lands) <= 2:
            self._put_found_land(*tomb[0])
            return

        if b_sources <= g_sources:
            swamps = [(i, c) for i, c in fetchable if c == "Swamp"]
            if swamps:
                self._put_found_land(*swamps[0])
                return
        else:
            forests = [(i, c) for i, c in fetchable if c == "Forest"]
            if forests:
                self._put_found_land(*forests[0])
                return

        # Fallback: fetch first available
        self._put_found_land(*fetchable[0])

    def _put_found_land(self, idx: int, card: str):
        """Put the library's card at ``idx`` onto the battlefield, tapped if
        its own entry rule says so."""
        self.library.pop(idx)
        tapped = land_enters_tapped(card, self.battlefield_lands)
        self.battlefield_lands.append(card)
        if tapped:
            self.tapped_lands.add(len(self.battlefield_lands) - 1)

    def compute_mana_pool(self) -> ManaPool:
        """Calculate total available mana from all untapped lands + rocks + dorks."""
        pool = ManaPool()

        for i, land in enumerate(self.battlefield_lands):
            if i in self.tapped_lands:
                continue
            b, g, c, f = compute_land_mana(land, self.battlefield_lands)
            pool.B += b
            pool.G += g
            pool.C += c
            pool.flexible += f

        for rock in self.battlefield_rocks:
            rdef = ROCK_DEFS[rock]
            if rdef["burst"]:
                if self.burst_rocks_active.get(rock, False):
                    pool.C += rdef["C"]
            else:
                pool.C += rdef.get("C", 0)
                if rdef.get("flexible"):
                    pool.flexible += 1
                else:
                    pool.B += rdef.get("B", 0)
                    pool.G += rdef.get("G", 0)

        # Active dorks (summoning sickness resolved)
        for dork in self.dorks_active:
            if dork in DORK_DEFS:
                ddef = DORK_DEFS[dork]
                if ddef.get("flexible"):
                    pool.flexible += 1
                else:
                    pool.B += ddef.get("B", 0)
                    pool.G += ddef.get("G", 0)
            if dork == "Badgermole Cub":
                # One for its land creature, one for each other dork tapped.
                pool.G += 1 + sum(1 for other in self.dorks_active if other != dork)

        return pool

    def _record_point(self, pool: ManaPool):
        """A point of the turn (module docstring): the pool spendable now and
        the mana creatures out that the commander's affinity counts."""
        dorks = sum(1 for dork in self.battlefield_dorks if dork not in ESTIMATED_DORKS)
        self.points_per_turn[-1].append((copy.copy(pool), dorks))

    def play_turn(self):
        """Simulate one turn."""
        # Draw step, turn 1 included: the simulation models a four-player
        # free-for-all Commander game, in which no player skips the draw step
        # of their first turn (CR 103.8c).
        self.draw(1)

        # Untap all
        self.tapped_lands.clear()
        for name in list(self.burst_rocks_active.keys()):
            self.burst_rocks_active[name] = False

        # Activate dorks that were on battlefield last turn (summoning sickness resolved)
        self.dorks_active = list(self.battlefield_dorks)
        self.land_drop_idx = None

        # Play best land from hand
        hand_lands = [(self._land_play_priority(c), c) for c in self.hand if self._is_land(c)]
        hand_lands.sort(reverse=True)

        if hand_lands:
            _, land_name = hand_lands[0]
            self.hand.remove(land_name)

            before = len(self.battlefield_lands)
            if land_name == "Verdant Catacombs":
                self._resolve_fetch()
            else:
                tapped = land_enters_tapped(land_name, self.battlefield_lands)
                self.battlefield_lands.append(land_name)
                if tapped:
                    self.tapped_lands.add(len(self.battlefield_lands) - 1)
            # The land just played, or the one Verdant Catacombs found (none
            # when the library holds no target).
            if len(self.battlefield_lands) > before:
                self.land_drop_idx = before

        # Point 0, then try to cast rocks, dorks and Three Visits
        self.points_per_turn.append([])
        pool = self.compute_mana_pool()
        self._record_point(pool)
        self._try_cast_ramp(pool)

    def _try_cast_ramp(self, pool: ManaPool):
        """Try to cast mana rocks, dorks and Three Visits from hand, priority order."""
        # Priority: Sol Ring > 2-CMC rock > 1-CMC dorks > Three Visits > the other dorks
        priority_order = [
            ("rock", "Sol Ring"),
            ("rock", "Arcane Signet"),
            ("dork", "Llanowar Elves"),
            ("dork", "Elves of Deep Shadow"),
            ("dork", "Birds of Paradise"),
            ("sorcery_ramp", THREE_VISITS),
            ("dork", "Badgermole Cub"),
            ("dork", "Bloom Tender"),
            ("dork", "Enduring Vitality"),
        ]

        for ramp_type, name in priority_order:
            if name not in self.hand:
                continue

            if ramp_type == "rock":
                rdef = ROCK_DEFS[name]
                pips = parse_mana_cost(self.metadata.get(name, {}).get("mana_cost", ""))
                if pool.can_cast(pips):
                    pool = pool.after_spending(pips)
                    self.hand.remove(name)
                    self.battlefield_rocks.append(name)
                    if rdef["burst"]:
                        self.burst_rocks_active[name] = True
                        pool.C += rdef["C"]
                    else:
                        pool.C += rdef.get("C", 0)
                        if rdef.get("flexible"):
                            pool.flexible += 1
                        else:
                            pool.B += rdef.get("B", 0)
                            pool.G += rdef.get("G", 0)
                    self._record_point(pool)

            elif ramp_type == "dork":
                # A card whose card data gives no cost stops the run rather than
                # being read as free.
                mana_cost = (self.metadata.get(name, {}).get("mana_cost") or "").strip()
                if not mana_cost:
                    raise ValueError(f"{name}: no mana cost in the card data")
                pips = parse_mana_cost(mana_cost)
                if pool.can_cast(pips):
                    pool = pool.after_spending(pips)
                    self.hand.remove(name)
                    self.battlefield_dorks.append(name)
                    # Dorks have summoning sickness — mana available next turn
                    self._record_point(pool)

            elif ramp_type == "sorcery_ramp":
                # A card whose card data gives no cost stops the run rather than
                # being read as free.
                mana_cost = (self.metadata.get(name, {}).get("mana_cost") or "").strip()
                if not mana_cost:
                    raise ValueError(f"{name}: no mana cost in the card data")
                pips = parse_mana_cost(mana_cost)
                target = next((land for land in THREE_VISITS_FINDS if land in self.library), None)
                if target is not None and pool.can_cast(pips):
                    pool = pool.after_spending(pips)
                    self.hand.remove(name)
                    found = len(self.battlefield_lands)
                    self._put_found_land(self.library.index(target), target)
                    if found not in self.tapped_lands:
                        # The untapped land found adds its mana for the next
                        # card this turn.
                        b, g, c, f = compute_land_mana(target, self.battlefield_lands)
                        pool.B += b
                        pool.G += g
                        pool.C += c
                        pool.flexible += f
                    self._record_point(pool)


def commander_mulligan(decklist: list[str], metadata: dict, land_set: set[str]) -> GameState:
    """Commander mulligan: free first mulligan, then London mulligan."""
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
    """Return list of castable non-ramp spells from hand."""
    ramp_cards = set(ROCK_DEFS) | set(DORK_DEFS) | {THREE_VISITS}
    castable = []
    for card in state.hand:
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


# --- Static analysis ---

def print_static_analysis(decklist: list[str], metadata: dict, classified: dict):
    """Print pre-simulation static analysis."""
    print("=" * 65)
    print("STATIC ANALYSIS — WITHERBLOOM BALANCE")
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

    cmc_hist = Counter(cmcs)
    print(f"\n  CMC histogram:")
    max_cmc = max(cmc_hist.keys()) if cmc_hist else 0
    for cmc_val in range(0, max_cmc + 1):
        count = cmc_hist.get(cmc_val, 0)
        bar = "#" * count
        if count > 0:
            print(f"    {cmc_val:>2} CMC: {count:>2} {bar}")

    total_B = 0
    total_G = 0
    for name in decklist:
        meta = metadata.get(name, {})
        mc = meta.get("mana_cost", "")
        if "Land" in meta.get("type_line", ""):
            continue
        pips = parse_mana_cost(mc)
        total_B += pips["B"]
        total_G += pips["G"]

    total_pips = total_B + total_G
    b_ratio = total_B / total_pips * 100 if total_pips > 0 else 0
    g_ratio = total_G / total_pips * 100 if total_pips > 0 else 0

    print(f"\n--- Pip Demand ---")
    print(f"  Total {{B}} pips: {total_B}")
    print(f"  Total {{G}} pips: {total_G}")
    print(f"  Ratio: {b_ratio:.0f}% B / {g_ratio:.0f}% G")

    lands = classified["lands"]
    b_sources = sum(1 for l in lands if l in B_PRODUCING_LANDS)
    g_sources = sum(1 for l in lands if l in G_PRODUCING_LANDS)
    both_sources = sum(1 for l in lands if l in B_PRODUCING_LANDS and l in G_PRODUCING_LANDS)
    c_only = sum(1 for l in lands if l in C_ONLY_LANDS)
    special = sum(1 for l in lands if l == "Verdant Catacombs")

    print(f"\n--- Mana Source Inventory ---")
    print(f"  B-producing lands: {b_sources}")
    print(f"  G-producing lands: {g_sources}")
    print(f"  Dual (B+G) lands: {both_sources}")
    print(f"  C-only lands: {c_only}")
    print(f"  Fetch: {special} (Verdant Catacombs)")

    rock_flex = sum(1 for r in classified["rocks"] if r in ROCK_DEFS and ROCK_DEFS[r].get("flexible"))
    rock_c = sum(1 for r in classified["rocks"] if r in ROCK_DEFS and not ROCK_DEFS[r].get("flexible"))
    dork_count = sum(1 for r in classified["rocks"] if r in DORK_DEFS)
    print(f"  Flexible rocks (B/G): {rock_flex}")
    print(f"  Colorless rocks: {rock_c}")
    print(f"  Mana dorks: {dork_count}")

    recommended = round(36 + (avg_cmc - 3.0) * 2)
    print(f"\n--- Land Count Heuristic ---")
    print(f"  Avg CMC: {avg_cmc:.2f}")
    print(f"  Current lands: {len(lands)}")
    print(f"  Heuristic recommendation: ~{recommended} lands")
    if len(lands) >= recommended:
        print(f"  Status: adequate ({len(lands)} >= {recommended})")
    else:
        print(f"  Status: light ({len(lands)} < {recommended}, delta = {recommended - len(lands)})")

    return avg_cmc, total_B, total_G


# --- Simulation ---

def run_simulation(decklist: list[str], metadata: dict, num_games: int = NUM_GAMES) -> dict:
    """Run num_games simulations and collect stats."""
    land_set = set()
    for name in set(decklist):
        meta = metadata.get(name, {})
        if "Land" in meta.get("type_line", ""):
            land_set.add(name)
    # Every land has an entry in both land tables: one with none stops the
    # run, before the first shuffle, whether or not a game draws it.
    for name in sorted(land_set):
        land_enters_tapped(name, [])
        compute_land_mana(name, [])

    mana_by_turn = {t: [] for t in range(1, NUM_TURNS + 1)}
    b_by_turn = {t: [] for t in range(1, NUM_TURNS + 1)}
    g_by_turn = {t: [] for t in range(1, NUM_TURNS + 1)}
    hand_land_counts = Counter()
    mulligan_attempts = Counter()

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
            state.play_turn()

            # The turn's points (module docstring): the total and each colour
            # at their highest point.
            points = state.points_per_turn[-1]
            total = max(p.total for p, _ in points)
            b_avail = max(p.B + p.flexible for p, _ in points)
            g_avail = max(p.G + p.flexible for p, _ in points)

            mana_by_turn[t].append(total)
            b_by_turn[t].append(b_avail)
            g_by_turn[t].append(g_avail)

            if b_avail == 0:
                zero_b_by_turn[t] += 1
            if g_avail == 0:
                zero_g_by_turn[t] += 1

            # Commander castable: Witherbloom {6}{B}{G} with affinity for creatures.
            # Sim only tracks mana dorks on battlefield; approximate the other creatures
            # (ESTIMATED_DORKS among them) with a turn-based heuristic (deck has 30 creatures /
            # 99 cards = ~30% density, draw 1 + 1/turn => est ~min(t-2, 5) of them by turn t in
            # addition to the dorks counted).
            # Payable at one point, with the dorks out at that point.
            non_dork_est = max(0, min(t - 2, 5))
            if cmd_cast_turn is None and any(
                    p.can_cast({"generic": max(0, 6 - dorks - non_dork_est), "B": 1, "G": 1})
                    for p, dorks in points):
                cmd_cast_turn = t
                commander_by_turn[t] += 1

            # Payable at one point. The hand is the turn's last: only mana
            # cards leave it during the turn, and can_cast_from_hand skips them.
            castable = any(can_cast_from_hand(state, p) for p, _ in points)
            if castable:
                castable_spell_by_turn[t] += 1
            elif t <= 4:
                cast_every_turn = False

            # The turn's land drop entered tapped (the land Three Visits put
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
        "b_by_turn": b_by_turn,
        "g_by_turn": g_by_turn,
        "hand_land_counts": hand_land_counts,
        "mulligan_attempts": mulligan_attempts,
        "zero_b_by_turn": zero_b_by_turn,
        "zero_g_by_turn": zero_g_by_turn,
        "commander_castable_turn": commander_castable_turn,
        "commander_by_turn": commander_by_turn,
        "castable_spell_by_turn": castable_spell_by_turn,
        "curve_out_games": curve_out_games,
        "tapped_land_turns": tapped_land_turns,
    }


def print_results(stats: dict, classified: dict, avg_cmc: float, pip_B: int, pip_G: int):
    """Print simulation results."""
    total = NUM_GAMES

    print("\n" + "=" * 65)
    print(f"MONTE CARLO SIMULATION — WITHERBLOOM BALANCE ({NUM_GAMES:,} games, {NUM_TURNS} turns)")
    print("=" * 65)

    print(f"\n--- Dimension 1: Mana Base Adequacy ---")
    print(f"\n  Total mana available per turn:")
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
    print(f"\n  Mulligan stats (Commander London):")
    print(f"    Kept first hand:     {mull.get(0, 0)/total*100:>5.1f}%")
    print(f"    Free mulligan used:  {mull.get(1, 0)/total*100:>5.1f}% (redraw 7, no penalty)")
    print(f"    Paid mulligan (->6): {mull.get(2, 0)/total*100:>5.1f}% (redraw 7, bottom 1)")

    print(f"\n  Opening hand (post-mulligan):")
    print(f"    Land count distribution (kept hand):")
    for lands in range(8):
        count = stats["hand_land_counts"].get(lands, 0)
        if count > 0:
            bar = "#" * int(count / total * 50)
            print(f"      {lands} lands: {count/total*100:>5.1f}% {bar}")

    print(f"\n--- Dimension 2: Color Balance ---")
    print(f"\n  B and G available per turn (includes flexible sources):")
    print(f"  {'Turn':<6} {'B med':>7} {'B mean':>7} {'G med':>7} {'G mean':>7}")
    print(f"  {'-'*38}")
    for t in range(1, NUM_TURNS + 1):
        b_med = statistics.median(stats["b_by_turn"][t])
        b_mean = statistics.mean(stats["b_by_turn"][t])
        g_med = statistics.median(stats["g_by_turn"][t])
        g_mean = statistics.mean(stats["g_by_turn"][t])
        print(f"    T{t:<4} {b_med:>7.0f} {b_mean:>7.1f} {g_med:>7.0f} {g_mean:>7.1f}")

    print(f"\n  Color screw (0 sources of a color):")
    for t in range(2, NUM_TURNS + 1):
        b_pct = stats["zero_b_by_turn"][t] / total * 100
        g_pct = stats["zero_g_by_turn"][t] / total * 100
        print(f"    T{t}: 0 B sources = {b_pct:.1f}%, 0 G sources = {g_pct:.1f}%")

    pip_total = pip_B + pip_G
    b_demand = pip_B / pip_total * 100 if pip_total > 0 else 0
    g_demand = pip_G / pip_total * 100 if pip_total > 0 else 0

    t3_b = statistics.mean(stats["b_by_turn"][3])
    t3_g = statistics.mean(stats["g_by_turn"][3])
    t3_total = t3_b + t3_g
    b_supply = t3_b / t3_total * 100 if t3_total > 0 else 0
    g_supply = t3_g / t3_total * 100 if t3_total > 0 else 0

    print(f"\n  Pip demand vs supply ratio (T3 avg):")
    print(f"    Demand: {b_demand:.0f}% B / {g_demand:.0f}% G")
    print(f"    Supply: {b_supply:.0f}% B / {g_supply:.0f}% G")

    print(f"\n--- Dimension 3: Curve Efficiency ---")

    print(f"\n  Commander castable (Witherbloom, the Balancer, {{6}}{{B}}{{G}} (affinity)):")
    for t in range(2, NUM_TURNS + 1):
        count = stats["commander_by_turn"][t]
        print(f"    By T{t}: {count/total*100:.1f}%")
    if stats["commander_castable_turn"]:
        med = statistics.median(stats["commander_castable_turn"])
        print(f"    Median turn: {med:.1f}")

    print(f"\n  Castable spell from hand (non-ramp, color-aware):")
    for t in range(1, NUM_TURNS + 1):
        pct = stats["castable_spell_by_turn"][t] / total * 100
        print(f"    T{t}: {pct:.1f}%")

    print(f"\n  Curve-out rate (cast something T1-T4): {stats['curve_out_games']/total*100:.1f}%")

    print(f"\n  ETB tapped frequency:")
    for t in [1, 2]:
        pct = stats["tapped_land_turns"][t] / total * 100
        print(f"    T{t} land entered tapped: {pct:.1f}%")

    print(f"\n--- Mana Base Assessment ---")

    med_t1 = statistics.median(stats["mana_by_turn"][1])
    med_t3 = statistics.median(stats["mana_by_turn"][3])
    med_t5 = statistics.median(stats["mana_by_turn"][5])
    med_last = statistics.median(stats["mana_by_turn"][NUM_TURNS])
    mull = stats["mulligan_attempts"]
    paid_mull_rate = mull.get(2, 0) / total * 100

    print(f"\n  Median mana: T1={med_t1:.0f}, T3={med_t3:.0f}, T5={med_t5:.0f}, T{NUM_TURNS}={med_last:.0f}")

    land_count = len(classified["lands"])
    recommended = round(36 + (avg_cmc - 3.0) * 2)
    if land_count >= recommended:
        print(f"  Land count: {land_count} (adequate for avg CMC {avg_cmc:.2f})")
    else:
        print(f"  Land count: {land_count} (light for avg CMC {avg_cmc:.2f}, heuristic suggests ~{recommended})")

    if paid_mull_rate < 5:
        print(f"  Paid mulligan rate: {paid_mull_rate:.1f}% — acceptable")
    else:
        print(f"  Paid mulligan rate: {paid_mull_rate:.1f}% — consider adding lands/rocks")

    b_deficit = abs(b_demand - b_supply)
    if b_deficit < 10:
        print(f"  Color balance: well-matched (demand/supply within {b_deficit:.0f}%)")
    else:
        if b_supply > b_demand:
            print(f"  Color balance: B-heavy supply ({b_supply:.0f}% vs {b_demand:.0f}% demand) — consider more G sources")
        else:
            print(f"  Color balance: G-heavy supply ({g_supply:.0f}% vs {g_demand:.0f}% demand) — consider more B sources")

    cmd_by_t3 = stats["commander_by_turn"][3] / total * 100
    cmd_by_t4 = stats["commander_by_turn"][4] / total * 100
    if cmd_by_t3 > 50:
        print(f"  Commander by T3: {cmd_by_t3:.0f}% — T3 Witherbloom (likely high w/ affinity board)")
    elif cmd_by_t4 > 50:
        print(f"  Commander by T4: {cmd_by_t4:.0f}% — T4 Witherbloom (likely high w/ affinity board) (T3: {cmd_by_t3:.0f}%)")
    else:
        print(f"  Commander by T4: {cmd_by_t4:.0f}% — below 50%, ramp may be insufficient")

    t1_tapped = stats["tapped_land_turns"][1] / total * 100
    t2_tapped = stats["tapped_land_turns"][2] / total * 100
    if t1_tapped < 10 and t2_tapped < 15:
        print(f"  ETB tapped T1/T2: {t1_tapped:.0f}%/{t2_tapped:.0f}% — minimal tempo loss")
    else:
        print(f"  ETB tapped T1/T2: {t1_tapped:.0f}%/{t2_tapped:.0f}% — significant tempo drag")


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


def export_enhanced_json(metadata: dict) -> dict:
    """Reuse bulk exporter path so standalone JSON stays schema-compatible."""
    import export_simulation_results as exporter

    result = exporter.export_witherbloom(metadata)
    if not exporter.validate_output(result, "witherbloom-the-balancer"):
        raise ValueError("export_witherbloom produced invalid simulation output")
    return result


def main():
    parser = argparse.ArgumentParser(
        description="Monte Carlo mana base simulation for Witherbloom Balance")
    parser.add_argument("--json", action="store_true",
                        help="Write simulation.json instead of console output")
    args = parser.parse_args()

    with open(DECK_FILE) as f:
        deck_data = json.load(f)
    with open(METADATA_FILE) as f:
        metadata = json.load(f)

    print("Building Witherbloom Balance decklist...")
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

    avg_cmc, pip_B, pip_G = print_static_analysis(decklist, metadata, classified)

    n_workers = os.cpu_count() or 4
    chunk_size = NUM_GAMES // n_workers
    remainder = NUM_GAMES % n_workers
    chunks = [chunk_size + (1 if i < remainder else 0) for i in range(n_workers)]

    print(f"\nRunning {NUM_GAMES:,} game simulations ({n_workers} workers)...")
    with multiprocessing.Pool(n_workers) as pool:
        results = pool.map(_run_chunk, [(decklist, metadata, n) for n in chunks])
    stats = merge_stats(results)

    print_results(stats, classified, avg_cmc, pip_B, pip_G)
    print("\n" + "=" * 65)


if __name__ == "__main__":
    main()
