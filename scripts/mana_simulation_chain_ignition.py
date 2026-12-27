#!/usr/bin/env python3
"""Monte Carlo mana base simulation for Chain Ignition (Vivi Ornitier).

Copied from mana_simulation_hoard_and_bleed.py (the cleanest two-colour module)
with the colour pair changed to blue-red and the land and rock tables
rewritten for this deck's cards (the 99 approved on 2026-11-30); the
mulligan and statistics are unchanged, and the game loop adds Mox Amber and
Vivi's cast.

Simulates 100,000 games measuring mana production, colour balance and curve
efficiency on turns 1-10.

Commander: Vivi Ornitier ({1}{U}{R}, CMC 3). Its "{0}: Add X mana in any
combination of {U} and/or {R}, where X is Vivi Ornitier's power" grows with
+1/+1 counters this model does not track, so it makes no mana here (the
goldfish's COMMANDER_PING_ENGINE credits it). The published cast timing is the
first turn it is payable at a point; the model casts it for Mox Amber, after
the turn's rocks from the mana they leave, so in some games a turn later.

Modeling choices, conservative unless stated:

- Treasure (Storm-Kiln Artist), rituals (Jeska's Will) and cast triggers
  (Birgi, God of Storytelling) are NOT modeled as mana.
- Mana is read at the points of each turn (spendable-mana reading, owner-
  approved 2026-11-30): after the land drop, and after Mox Amber, each rock and
  Vivi are paid for (what is left, plus the new mana). The turn's total and each colour
  are the highest over those points; Vivi and "a spell castable" count when
  payable at one of them. Lands that pay for a rock do not count again beside it.
- Lotus Petal is a one-shot, credited at the point it is played only.
- Mox Amber ({0}) is cast before the rocks and makes one {U} or {R} once Vivi
  is on the battlefield, the turn it is cast included; the deck's other legendary
  creatures and planeswalkers are not tracked (a floor). Vivi, once cast, stays
  (reads high). A mulligan does not count the Mox as a mana source.
- Exotic Orchard reads an opponent's board: a flexible U/R source by the
  fleet's convention.
- Turbulent Springs enters tapped unless opponents control eight or more
  lands: untapped from the fourth land drop, as gathering-shadow's module and
  the goldfish read it (DEC-688), also when a fetch land finds it (each
  fetched land enters by its own entry rule).
- Polluted Delta, the deck's one fetch land since swap round 1 (2026-12-01:
  Scalding Tarn out, a third basic Mountain in), is cracked as it is played:
  Steam Vents while two or fewer lands are out, else a basic Island while no
  more blue than red sources are out, else the first Island-typed land in
  the library, which leaves it; life and the shuffle are ignored.
- Riverglide Pathway // Lavaglide Pathway is one colour once played; it is
  counted as a flexible U/R source (the face the pilot lacks): optimistic.
- Riverpyre Verge always makes {R}; its {U} needs an Island or a Mountain, so it
  is flexible only with an Island- or Mountain-typed land out.
- Reflecting Pool makes one mana of a type another land on the battlefield
  could produce (LAND_MANA_TYPES, read off each card: costs, activation
  conditions and spending restrictions ignored, tapped lands counted, rocks
  not lands; the Pathway either face, as above): {U} or {R} when those lands
  could produce both, else the one they could, else {C} when they could
  produce only other types, and nothing with no other land. The land drop's
  ranking and the fetch land's colour count read it the same way.
- Cascade Bluffs makes {C}; its filter turns one U/R mana into two, so it is
  flexible while another coloured source (a land, Reflecting Pool included,
  a rock other than Lotus Petal, or Mox Amber beside Vivi) is untapped,
  colourless otherwise. It is read at the turn's first point: a coloured
  source that comes later that turn (a rock, Lotus Petal, Mox Amber) does not
  make an unspent Bluffs flexible that turn (a floor: Bluffs and Sol
  Ring's {C}{C} paying Arcane Signet leave {C} and one {U} or {R}; the cards
  allow {U}{U}, {U}{R} or {R}{R}).
- Cavern of Souls' coloured mana only casts creatures of the chosen type: {C}.
- Spell // land modal cards (Valakut Awakening // Valakut Stoneforge, Sink into
  Stupor // Soporific Springs, Pinnacle Monk // Mystic Peak, Hydroelectric
  Specimen // Hydroelectric Laboratory) are played as lands, after every other
  land: Valakut Stoneforge enters tapped; Soporific Springs, Mystic Peak and
  Hydroelectric Laboratory enter untapped for 3 life (life is not tracked).
- Frostboil Snarl enters untapped when the hand holds an Island or a Mountain
  card (Island, Mountain, Steam Vents, Turbulent Springs) to reveal.
- Sulfur Falls enters untapped with an Island or a Mountain out; Stormcarved
  Coast with two or more other lands; Spirebluff Canal with two or fewer;
  Training Center always (two or more opponents).
- Life payments (City of Brass, Mana Confluence, Steam Vents, Shivan Reef,
  Fiery Islet, the fetch land, the pay-life modal lands, Talisman of
  Creativity) are not tracked.
- Every land has an entry in the land tables; a land with none stops the run
  (an error naming the card).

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
DECK_FILE = PROJECT_ROOT / "data" / "commanders" / "chain-ignition" / "deck.json"
METADATA_FILE = PROJECT_ROOT / "data" / "card-metadata.json"
JSON_OUTPUT = PROJECT_ROOT / "data" / "commanders" / "chain-ignition" / "simulation.json"

NUM_GAMES = 100_000
NUM_TURNS = 10

# --- Mana cost parser ---

def parse_mana_cost(mana_cost: str) -> dict:
    """Parse mana_cost string into pip breakdown.

    "{1}{U}{R}" -> {generic: 1, U: 1, R: 1, total: 3}
    "{X}{X}{X}{R}{R}" -> {generic: 0, U: 0, R: 2, total: 2, X: True}

    Split cards (//): parse first half only.
    """
    if "//" in mana_cost:
        mana_cost = mana_cost.split("//")[0].strip()

    result = {"generic": 0, "U": 0, "R": 0, "total": 0, "X": False}
    symbols = re.findall(r"\{([^}]+)\}", mana_cost)
    for sym in symbols:
        if sym == "X":
            result["X"] = True
        elif sym.isdigit():
            result["generic"] += int(sym)
        elif sym == "U":
            result["U"] += 1
        elif sym == "R":
            result["R"] += 1
        elif re.fullmatch(r"[WUBRG]/P", sym):
            pass  # A Phyrexian symbol is paid with 2 life: no mana (owner decision 2026-11-30).
        else:
            raise ValueError(
                f"mana_simulation_chain_ignition: {{{sym}}} in {mana_cost} is not priced here: this module reads "
                "numbers, {X}, U and R and Phyrexian symbols (2 life); "
                "a two-colour hybrid symbol is read in mana_simulation_perpetual_bloom.py")
    result["total"] = result["generic"] + result["U"] + result["R"]
    return result


# --- Rock definitions ---
# Mox Amber is not in the table: it makes mana only beside Vivi and is no mana
# source for a mulligan (see the module docstring). Lotus Petal is a one-shot,
# handled by PETAL_NAME below rather than as a standing source.

PETAL_NAME = "Lotus Petal"
MOX_AMBER = "Mox Amber"

VIVI_COST = {"generic": 1, "U": 1, "R": 1}   # Vivi Ornitier {1}{U}{R}

ROCK_DEFS = {
    "Sol Ring":               {"cmc": 1, "U": 0, "R": 0, "C": 2, "burst": False},
    "Arcane Signet":          {"cmc": 2, "U": 1, "R": 1, "C": 0, "burst": False, "flexible": True},
    "Talisman of Creativity": {"cmc": 2, "U": 1, "R": 1, "C": 0, "burst": False, "flexible": True},
    "Thought Vessel":         {"cmc": 2, "U": 0, "R": 0, "C": 1, "burst": False},
    PETAL_NAME:               {"cmc": 0, "U": 0, "R": 0, "C": 0, "burst": False, "oneshot": True},
}

# The deck runs no mana dork and no creature ramp.


# --- Land definitions ---

# Spell // land modal cards, played as lands after every other land.
MDFC_LAND_NAMES = {
    "Valakut Awakening // Valakut Stoneforge",
    "Sink into Stupor // Soporific Springs",
    "Pinnacle Monk // Mystic Peak",
    "Hydroelectric Specimen // Hydroelectric Laboratory",
}

FETCH_LANDS = {"Polluted Delta"}

BASIC_ISLANDS = {"Island"}

# Subtype membership, used for fetch targeting and check-land conditions.
ISLAND_TYPED_LANDS = {"Island", "Steam Vents", "Turbulent Springs"}
MOUNTAIN_TYPED_LANDS = {"Mountain", "Steam Vents", "Turbulent Springs"}

# Untapped U/R duals and any-colour lands.
FLEXIBLE_LANDS = {
    "Command Tower", "Steam Vents", "Shivan Reef", "Sulfur Falls", "Training Center",
    "Stormcarved Coast", "Riverglide Pathway // Lavaglide Pathway", "City of Brass",
    "Mana Confluence", "Exotic Orchard", "Spirebluff Canal", "Fiery Islet", "Frostboil Snarl",
    "Turbulent Springs",
}

U_ONLY_LANDS = {"Island", "Otawara, Soaring City", "Sink into Stupor // Soporific Springs",
                "Hydroelectric Specimen // Hydroelectric Laboratory"}
R_ONLY_LANDS = {"Mountain", "Valakut Awakening // Valakut Stoneforge", "Pinnacle Monk // Mystic Peak"}

# Lands that produce U (used for land-play priority and fetch colour need;
# Reflecting Pool is read off the board, produces_colours).
U_PRODUCING_LANDS = FLEXIBLE_LANDS | U_ONLY_LANDS | {"Cascade Bluffs", "Riverpyre Verge"}

# Lands that produce R.
R_PRODUCING_LANDS = FLEXIBLE_LANDS | R_ONLY_LANDS | {"Cascade Bluffs", "Riverpyre Verge"}

# Colorless-only lands.
C_ONLY_LANDS = {"Riptide Laboratory", "Cavern of Souls"}

REFLECTING_POOL = "Reflecting Pool"
CASCADE_BLUFFS = "Cascade Bluffs"

# The types of mana (WUBRG and C) each land's mana abilities could produce,
# read off the card: costs, activation conditions and spending restrictions
# ignored (Cascade Bluffs' {U/R}, Riverpyre Verge's Island-or-Mountain
# condition, Cavern of Souls' creature-only mana). Reflecting Pool reads it
# for the other lands on the battlefield (reflecting_pool_types). Exotic
# Orchard: the commander's colours, the fleet's reading; the Pathway: either
# face, the module's reading (docstring). A modal card: its land face. A
# fetch land has no mana ability, and another Reflecting Pool copies nothing
# of its own.
LAND_MANA_TYPES: dict[str, frozenset] = {
    "Island": frozenset("U"), "Otawara, Soaring City": frozenset("U"),
    "Sink into Stupor // Soporific Springs": frozenset("U"),
    "Hydroelectric Specimen // Hydroelectric Laboratory": frozenset("U"),
    "Mountain": frozenset("R"), "Valakut Awakening // Valakut Stoneforge": frozenset("R"),
    "Pinnacle Monk // Mystic Peak": frozenset("R"),
    "Command Tower": frozenset("UR"), "Steam Vents": frozenset("UR"), "Sulfur Falls": frozenset("UR"),
    "Training Center": frozenset("UR"), "Stormcarved Coast": frozenset("UR"),
    "Riverglide Pathway // Lavaglide Pathway": frozenset("UR"), "Exotic Orchard": frozenset("UR"),
    "Spirebluff Canal": frozenset("UR"), "Fiery Islet": frozenset("UR"), "Frostboil Snarl": frozenset("UR"),
    "Turbulent Springs": frozenset("UR"), "Riverpyre Verge": frozenset("UR"),
    "Shivan Reef": frozenset("URC"), "Cascade Bluffs": frozenset("URC"),
    "City of Brass": frozenset("WUBRG"), "Mana Confluence": frozenset("WUBRG"),
    "Cavern of Souls": frozenset("WUBRGC"),
    "Riptide Laboratory": frozenset("C"),
    "Polluted Delta": frozenset(), "Reflecting Pool": frozenset(),
}


def land_mana_types(name: str) -> frozenset:
    """The types of mana a land could produce (LAND_MANA_TYPES); a land with
    no entry stops the run."""
    if name not in LAND_MANA_TYPES:
        raise ValueError(f"mana_simulation_chain_ignition: {name} has no entry in the land tables; "
                         "add one read off the card's text")
    return LAND_MANA_TYPES[name]


def reflecting_pool_types(battlefield_lands: list[str], pool_idx: int) -> frozenset:
    """The types the Reflecting Pool at ``pool_idx`` could make: those the
    other lands on the battlefield could produce, tapped ones included."""
    types = set()
    for i, land in enumerate(battlefield_lands):
        if i != pool_idx:
            types |= land_mana_types(land)
    return frozenset(types)


def produces_colours(name: str, battlefield_lands: list[str]) -> tuple[bool, bool]:
    """Whether a land produces {U} and {R}, for the land drop's ranking and
    the fetch land's colour count: the land tables' reading; Reflecting Pool
    the types of the lands in ``battlefield_lands`` (the board it is on, or
    would enter)."""
    if name == REFLECTING_POOL:
        types = reflecting_pool_types(battlefield_lands, battlefield_lands.index(name)
                                      if name in battlefield_lands else -1)
        return "U" in types, "R" in types
    return name in U_PRODUCING_LANDS, name in R_PRODUCING_LANDS

# Lands that always enter tapped in this model.
ALWAYS_TAPPED_LANDS = {"Valakut Awakening // Valakut Stoneforge"}


def is_land_card(name: str, metadata: dict) -> bool:
    """A land by its front face, or a spell // land modal card played as one."""
    front = metadata.get(name, {}).get("type_line", "").split("//")[0]
    return "Land" in front or name in MDFC_LAND_NAMES


def build_decklist(deck_data: dict) -> list[str]:
    """Build the 99-card decklist for Chain Ignition."""
    cards = []
    for card in deck_data["decklist"]:
        qty = card.get("quantity", 1)
        cards.extend([card["name"]] * qty)
    return cards


def classify_cards(decklist: list[str], metadata: dict) -> dict:
    """Classify each card as land, rock, or spell."""
    classified = {"lands": [], "rocks": [], "spells": []}
    for name in decklist:
        if name in ROCK_DEFS:
            classified["rocks"].append(name)
        elif is_land_card(name, metadata):
            classified["lands"].append(name)
        else:
            classified["spells"].append(name)
    return classified


# --- Board state helpers ---

def land_enters_tapped(name: str, battlefield_lands: list[str], hand: list[str]) -> bool:
    """Determine if a land enters tapped given board + hand state."""
    other_count = len(battlefield_lands)

    if name in ALWAYS_TAPPED_LANDS:
        return True

    if name == "Sulfur Falls":
        # Check land — untapped if you control an Island or a Mountain.
        return not any(l in ISLAND_TYPED_LANDS or l in MOUNTAIN_TYPED_LANDS
                       for l in battlefield_lands)

    if name == "Turbulent Springs":
        # Untapped once opponents control 8+ lands: under the vanilla 4-player
        # model from the 4th land drop (mana_simulation_gathering_shadow.py,
        # DEC-688).
        return other_count < 3

    if name == "Frostboil Snarl":
        # Untapped when an Island or a Mountain card in the hand is revealed.
        return not any(c in ISLAND_TYPED_LANDS or c in MOUNTAIN_TYPED_LANDS for c in hand)

    if name == "Spirebluff Canal":
        # Fast land — untapped with two or fewer other lands.
        return other_count > 2

    if name == "Stormcarved Coast":
        # Slow land — untapped once two or more other lands are on the
        # battlefield; the new land is not on board yet.
        return other_count < 2

    # Training Center (two or more opponents), the pay-life modal lands (3
    # life paid), Steam Vents (2 life paid) and every other land: untapped.
    return False


class ManaPool:
    """Tracks available U, R, C mana and flexible (U-or-R) sources."""

    def __init__(self):
        self.U = 0
        self.R = 0
        self.C = 0
        self.flexible = 0

    @property
    def total(self):
        return self.U + self.R + self.C + self.flexible

    def can_cast(self, pips: dict) -> bool:
        need_U = pips["U"]
        need_R = pips["R"]
        need_generic = pips["generic"]

        avail_U = self.U
        avail_R = self.R
        avail_C = self.C
        avail_flex = self.flexible

        used_U = min(avail_U, need_U)
        remaining_U = need_U - used_U
        avail_U -= used_U

        used_R = min(avail_R, need_R)
        remaining_R = need_R - used_R
        avail_R -= used_R

        remaining_colored = remaining_U + remaining_R
        if avail_flex < remaining_colored:
            return False
        avail_flex -= remaining_colored

        leftover = avail_U + avail_R + avail_C + avail_flex
        return leftover >= need_generic

    def after_spending(self, pips: dict) -> "ManaPool":
        """Return a new ManaPool after spending pips. Assumes can_cast is True."""
        pool = ManaPool()
        pool.U = self.U
        pool.R = self.R
        pool.C = self.C
        pool.flexible = self.flexible

        need_U = pips["U"]
        need_R = pips["R"]
        need_generic = pips["generic"]

        from_U = min(pool.U, need_U)
        pool.U -= from_U
        need_U -= from_U

        from_R = min(pool.R, need_R)
        pool.R -= from_R
        need_R -= from_R

        pool.flexible -= (need_U + need_R)

        remaining = need_generic
        from_C = min(pool.C, remaining)
        pool.C -= from_C
        remaining -= from_C

        from_U2 = min(pool.U, remaining)
        pool.U -= from_U2
        remaining -= from_U2

        from_R2 = min(pool.R, remaining)
        pool.R -= from_R2
        remaining -= from_R2

        from_flex = min(pool.flexible, remaining)
        pool.flexible -= from_flex

        return pool


def compute_land_mana(name: str, battlefield_lands: list[str]) -> tuple[int, int, int, int]:
    """Return (U, R, C, flexible) mana a single untapped land produces.

    Reflecting Pool and Cascade Bluffs are handled by the caller, which knows
    the rest of the board. A land with no entry in the land tables stops the
    run.
    """
    if name in C_ONLY_LANDS:
        return (0, 0, 1, 0)

    if name in FETCH_LANDS:
        # Cracked on the turn it is played; if somehow still around, no mana.
        return (0, 0, 0, 0)

    if name == "Riverpyre Verge":
        typed = any(l in ISLAND_TYPED_LANDS or l in MOUNTAIN_TYPED_LANDS for l in battlefield_lands)
        return (0, 0, 0, 1) if typed else (0, 1, 0, 0)

    if name in FLEXIBLE_LANDS:
        return (0, 0, 0, 1)

    if name in U_ONLY_LANDS:
        return (1, 0, 0, 0)

    if name in R_ONLY_LANDS:
        return (0, 1, 0, 0)

    if name in {REFLECTING_POOL, CASCADE_BLUFFS}:
        return (0, 0, 0, 0)

    raise ValueError(f"mana_simulation_chain_ignition: {name} has no entry in the land tables; "
                     "add one read off the card's text")


MAX_MULLIGANS = 2


def should_mulligan(hand: list[str], land_set: set[str]) -> bool:
    """Mulligan if 0-1 mana sources (lands + rocks)."""
    sources = sum(1 for c in hand if c in land_set or c in ROCK_DEFS)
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
    ramp_cards = set(ROCK_DEFS)
    candidates = [c for c in hand if c not in land_set and c not in ramp_cards]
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
        self.tapped_lands: set[int] = set()
        self.battlefield_rocks: list[str] = []
        self.mox_amber_out = False
        self.vivi_out = False
        self.burst_rocks_active: dict[str, bool] = {}
        self.metadata = metadata
        self.land_set = land_set
        # Each turn's points (module docstring): the pool spendable at each.
        self.points_per_turn: list[list[ManaPool]] = []
        self.mulligan_attempt = 0

    def draw(self, n: int = 1):
        for _ in range(n):
            if self.library:
                self.hand.append(self.library.pop())

    def count_lands_in_hand(self) -> int:
        return sum(1 for c in self.hand if c in self.land_set)

    def _is_land(self, name: str) -> bool:
        return name in self.land_set

    def _land_play_priority(self, name: str) -> float:
        """Higher = play first. Fetches first, then untapped, then fixing;
        spell // land modal cards last."""
        if name in FETCH_LANDS:
            return 20
        if name in MDFC_LAND_NAMES:
            return -10

        tapped = land_enters_tapped(name, self.battlefield_lands, self.hand)
        base = 0 if tapped else 10

        makes_u, makes_r = produces_colours(name, self.battlefield_lands)
        if makes_u and makes_r:
            base += 5
        elif makes_u or makes_r:
            base += 2

        return base

    def _resolve_fetch(self):
        """Resolve a fetch land: search for a land matching the colour we need.
        Polluted Delta finds an Island or Swamp card: the Island-typed lands."""
        colours = [produces_colours(l, self.battlefield_lands) for l in self.battlefield_lands]
        u_sources = sum(1 for makes_u, _ in colours if makes_u)
        r_sources = sum(1 for _, makes_r in colours if makes_r)
        valid = ISLAND_TYPED_LANDS

        fetchable = [(i, card) for i, card in enumerate(self.library) if card in valid]
        if not fetchable:
            return

        # Steam Vents fetches both colours; take it early.
        vents = [(i, c) for i, c in fetchable if c == "Steam Vents"]
        if vents and len(self.battlefield_lands) <= 2:
            idx, card = vents[0]
            self.library.pop(idx)
            self._put_fetched(card)
            return

        # A basic Island while blue is not ahead; otherwise the first legal land.
        preferred = [(i, c) for i, c in fetchable if c in BASIC_ISLANDS] if u_sources <= r_sources else []
        idx, card = preferred[0] if preferred else fetchable[0]
        self.library.pop(idx)
        self._put_fetched(card)

    def _put_fetched(self, card: str):
        """The land a fetch land found enters by its own entry rule (a
        Turbulent Springs fetched before the fourth land drop is tapped)."""
        tapped = land_enters_tapped(card, self.battlefield_lands, self.hand)
        self.battlefield_lands.append(card)
        if tapped:
            self.tapped_lands.add(len(self.battlefield_lands) - 1)

    def compute_mana_pool(self) -> ManaPool:
        """Total available mana from untapped lands + rocks + Mox Amber."""
        pool = ManaPool()

        bluffs_count = 0
        pool_types: list[frozenset] = []
        for i, land in enumerate(self.battlefield_lands):
            if i in self.tapped_lands:
                continue
            if land == CASCADE_BLUFFS:
                bluffs_count += 1
                continue
            if land == REFLECTING_POOL:
                pool_types.append(reflecting_pool_types(self.battlefield_lands, i))
                continue
            u, r, c, f = compute_land_mana(land, self.battlefield_lands)
            pool.U += u
            pool.R += r
            pool.C += c
            pool.flexible += f

        for rock in self.battlefield_rocks:
            rdef = ROCK_DEFS[rock]
            if rdef.get("oneshot"):
                continue  # Lotus Petal is credited at the point it is played only.
            pool.C += rdef.get("C", 0)
            if rdef.get("flexible"):
                pool.flexible += 1
            else:
                pool.U += rdef.get("U", 0)
                pool.R += rdef.get("R", 0)

        if self.mox_amber_out and self.vivi_out:
            pool.flexible += 1

        # Reflecting Pool: one mana of a type another land could produce
        # (reflecting_pool_types): U or R when both are among them, else the
        # one that is, else {C} (any other type pays only generic costs), and
        # nothing when no other land could produce any.
        for types in pool_types:
            if "U" in types and "R" in types:
                pool.flexible += 1
            elif "U" in types:
                pool.U += 1
            elif "R" in types:
                pool.R += 1
            elif types:
                pool.C += 1

        # Cascade Bluffs filters one U/R mana into two: a flexible U/R source
        # as long as one other coloured source is untapped, {C} otherwise.
        if bluffs_count:
            if pool.U or pool.R or pool.flexible:
                pool.flexible += bluffs_count
            else:
                pool.C += bluffs_count

        return pool

    def _record_point(self, pool: ManaPool):
        """A point of the turn (module docstring): the pool spendable now."""
        self.points_per_turn[-1].append(copy.copy(pool))

    def play_turn(self):
        """Simulate one turn."""
        # Draw step, turn 1 included: the simulation models a four-player
        # free-for-all Commander game, in which no player skips the draw step
        # of their first turn (CR 103.8c).
        self.draw(1)

        self.tapped_lands.clear()
        for name in list(self.burst_rocks_active.keys()):
            self.burst_rocks_active[name] = False

        hand_lands = [(self._land_play_priority(c), c)
                      for c in self.hand if self._is_land(c)]
        hand_lands.sort(reverse=True)

        if hand_lands:
            _, land_name = hand_lands[0]
            self.hand.remove(land_name)

            if land_name in FETCH_LANDS:
                self._resolve_fetch()
            else:
                tapped = land_enters_tapped(land_name, self.battlefield_lands, self.hand)
                self.battlefield_lands.append(land_name)
                if tapped:
                    self.tapped_lands.add(len(self.battlefield_lands) - 1)

        self.points_per_turn.append([])
        pool = self.compute_mana_pool()
        self._record_point(pool)
        self._try_cast_ramp(pool)

    def _try_cast_ramp(self, pool: ManaPool):
        """Cast Mox Amber, then mana rocks from hand in priority order, then
        Vivi from the mana left."""
        if MOX_AMBER in self.hand:
            self.hand.remove(MOX_AMBER)
            self.mox_amber_out = True
            if self.vivi_out:
                pool.flexible += 1
            self._record_point(pool)

        priority_order = [
            PETAL_NAME,           # free, so always first
            "Sol Ring",
            "Arcane Signet",
            "Talisman of Creativity",
            "Thought Vessel",
        ]

        for name in priority_order:
            if name not in self.hand:
                continue

            rdef = ROCK_DEFS[name]
            pips = parse_mana_cost(self.metadata.get(name, {}).get("mana_cost", ""))
            if not pool.can_cast(pips):
                continue

            pool = pool.after_spending(pips)
            self.hand.remove(name)
            self.battlefield_rocks.append(name)

            if rdef.get("oneshot"):
                pool.flexible += 1
            else:
                pool.C += rdef.get("C", 0)
                if rdef.get("flexible"):
                    pool.flexible += 1
                else:
                    pool.U += rdef.get("U", 0)
                    pool.R += rdef.get("R", 0)
            self._record_point(pool)

        if not self.vivi_out and pool.can_cast(VIVI_COST):
            pool = pool.after_spending(VIVI_COST)
            self.vivi_out = True
            if self.mox_amber_out:
                pool.flexible += 1
            self._record_point(pool)


def commander_mulligan(decklist: list[str], metadata: dict,
                       land_set: set[str]) -> GameState:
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
    """Return castable non-ramp spells from hand."""
    ramp_cards = set(ROCK_DEFS)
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


# --- Simulation ---

def run_simulation(decklist: list[str], metadata: dict,
                   num_games: int = NUM_GAMES) -> dict:
    """Run num_games simulations and collect stats."""
    land_set = {name for name in set(decklist) if is_land_card(name, metadata)}
    # Every land has an entry in the land tables: one with none stops the run.
    for name in sorted(land_set):
        compute_land_mana(name, [])
        land_mana_types(name)

    mana_by_turn = {t: [] for t in range(1, NUM_TURNS + 1)}
    u_by_turn = {t: [] for t in range(1, NUM_TURNS + 1)}
    r_by_turn = {t: [] for t in range(1, NUM_TURNS + 1)}
    hand_land_counts = Counter()
    mulligan_attempts = Counter()

    zero_u_by_turn = {t: 0 for t in range(1, NUM_TURNS + 1)}
    zero_r_by_turn = {t: 0 for t in range(1, NUM_TURNS + 1)}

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

            # The turn's points (module docstring): the total and each colour
            # at their highest point.
            points = state.points_per_turn[-1]
            total = max(p.total for p in points)
            u_avail = max(p.U + p.flexible for p in points)
            r_avail = max(p.R + p.flexible for p in points)

            mana_by_turn[t].append(total)
            u_by_turn[t].append(u_avail)
            r_by_turn[t].append(r_avail)

            if u_avail == 0:
                zero_u_by_turn[t] += 1
            if r_avail == 0:
                zero_r_by_turn[t] += 1

            # Vivi Ornitier — {1}{U}{R}, CMC 3.
            if cmd_cast_turn is None and any(p.can_cast(VIVI_COST) for p in points):
                cmd_cast_turn = t
                commander_by_turn[t] += 1

            # Payable at one point. The hand is the turn's last: only mana
            # cards leave it during the turn, and can_cast_from_hand skips them.
            castable = any(can_cast_from_hand(state, p) for p in points)
            if castable:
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
        "u_by_turn": u_by_turn,
        "r_by_turn": r_by_turn,
        "hand_land_counts": hand_land_counts,
        "mulligan_attempts": mulligan_attempts,
        "zero_u_by_turn": zero_u_by_turn,
        "zero_r_by_turn": zero_r_by_turn,
        "commander_castable_turn": commander_castable_turn,
        "commander_by_turn": commander_by_turn,
        "castable_spell_by_turn": castable_spell_by_turn,
        "curve_out_games": curve_out_games,
        "tapped_land_turns": tapped_land_turns,
    }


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

    result = exporter.export_chain_ignition(metadata)
    if not exporter.validate_output(result, "chain-ignition"):
        raise ValueError("export_chain_ignition produced invalid simulation output")
    return result


def main():
    parser = argparse.ArgumentParser(
        description="Monte Carlo mana base simulation for Vivi Ornitier")
    parser.add_argument("--json", action="store_true",
                        help="Write simulation.json instead of console output")
    args = parser.parse_args()

    with open(DECK_FILE) as f:
        deck_data = json.load(f)
    with open(METADATA_FILE) as f:
        metadata = json.load(f)

    print("Building Chain Ignition decklist...")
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
    print("\nMana medians: " + ", ".join(
        f"T{t}={statistics.median(stats['mana_by_turn'][t]):.0f}"
        for t in range(1, NUM_TURNS + 1)
    ))
    print(f"Commander by T5: {stats['commander_by_turn'][5]/total*100:.1f}%")
    print(f"Curve-out rate: {stats['curve_out_games']/total*100:.1f}%")


if __name__ == "__main__":
    main()
