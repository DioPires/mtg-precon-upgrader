#!/usr/bin/env python3
"""Monte Carlo mana base simulation for Hoard and Bleed (Smaug, Wicked Worm).

Simulates 100,000 games measuring mana production, color balance, and curve
efficiency turns 1-10 for the Rakdos Treasure-aristocrats decklist.

Commander: Smaug, Wicked Worm ({3}{B}{R}, CMC 5). Its ETB makes X Treasures where
X counts artifacts OPPONENTS control, so a solitaire model cannot credit it any
mana; the commander is measured for cast timing only. Its cast trigger (draw a
card and lose 1 life when Treasure mana pays for a spell) is likewise outside a
mana model.

Modeling choices that are deliberately conservative, so the deck is never
credited with mana it may not have:

- Treasure tokens are NOT modeled as mana. The deck makes many of them, but they
  come from spells this simulation only checks for castability, not resolution.
  Read every mana number here as the floor the land base alone supports.
- Mana is read at the points of each turn (spendable-mana reading, owner-
  approved 2026-11-30): after the land drop, and after each rock is paid for
  (what is left, plus the new rock's mana). The turn's total and each colour
  are the highest over those points; Smaug and "a spell castable" count when
  payable at one of them. Lands that pay for a rock do not count again beside it.
- Lotus Petal is a one-shot. It is credited at the point it is played and never
  again, and it is sacrificed there: it is no artifact for any later check
  (Spire of Industry's colour). Holding it for a later turn is the stronger
  real line, so this understates it rather than crediting a permanent +1.
- Spire of Industry's colour is read before the turn's casts: a rock cast that
  turn does not turn its {C} into any colour until the next turn.
- Turbulent Crater (DEC-929) enters tapped unless opponents control eight or
  more lands; modeled as untapped from the 4th land drop, conservative.
- A land a fetch land finds enters by its own entry rule (Smoldering Marsh
  tapped unless two basic lands are out, Turbulent Crater tapped before the
  fourth land drop); Fabled Passage's basic enters tapped and untaps with four
  or more lands out, by the Passage's text.
- Haunted Ridge (DEC-931, replaces Foreboding Ruins) enters tapped unless two
  or more other lands are already on the battlefield; modeled exactly.
- Mines of Moria enters tapped unless you control a legendary creature. This
  model does not track the commander on the battlefield, so it always enters
  tapped.
- Exotic Orchard and Fellwar Stone read an opponent's board. In a four-player
  pod at least one opponent almost always controls a land that makes {B} or {R},
  so both are modeled as flexible B/R sources.
- Shadowblood Ridge costs {1} to make {B}{R}, a net gain of one colored mana. It
  produces nothing unless another untapped source can pay the {1}, read before
  the turn's casts: with no other source out, a rock cast that turn does not
  turn it on that turn (a floor: the Ridge and Lotus Petal make one
  mana on turn 1; the cards allow {B}{R}).
- Reflecting Pool makes one mana of a type another land on the battlefield
  could produce (LAND_MANA_TYPES, read off each card: costs and activation
  conditions ignored, tapped lands counted, rocks not lands): {B} or {R} when
  those lands could produce both, else the one they could, else {C} when they
  could produce only other types, and nothing with no other land. The land
  drop's ranking and the fetch land's colour count read it the same way.
- Fell the Profane // Fell Mire (untapped, 3 life paid) and Malakir Rebirth //
  Malakir Mire (tapped) are lands that make {B}, and count as lands for the
  mulligan. They are the last land drops made, Fell Mire first,
  and the first lands a paid mulligan bottoms; while in the hand each still
  counts as a spell castable at its printed cost.
- Every land has an entry in the land tables; a land with none stops the run
  (an error naming the card).
- Spire of Industry needs an artifact for its any-color mode. It is flexible
  while a rock or an artifact land (Great Furnace, Vault of Whispers, Treasure
  Vault) is on the battlefield and colorless otherwise.
- The Mycosynth Gardens and Treasure Vault are counted as one colorless each.
  Their any-color and Treasure modes cost mana, so they add no net mana.
- Life payments (City of Brass, Mana Confluence, Sulfurous Springs, Mount Doom,
  Blood Crypt, Bloodstained Mire, Prismatic Vista, Spire of Industry, Fell
  Mire) are not
  tracked. This deck runs a real life clock; see the guide's life-budget note.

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
DECK_FILE = PROJECT_ROOT / "data" / "commanders" / "hoard-and-bleed" / "deck.json"
METADATA_FILE = PROJECT_ROOT / "data" / "card-metadata.json"
JSON_OUTPUT = PROJECT_ROOT / "data" / "commanders" / "hoard-and-bleed" / "simulation.json"

NUM_GAMES = 100_000
NUM_TURNS = 10

# --- Mana cost parser ---

def parse_mana_cost(mana_cost: str) -> dict:
    """Parse mana_cost string into pip breakdown.

    "{3}{B}{R}" -> {generic: 3, B: 1, R: 1, total: 5}
    "{B}{B}{R}" -> {generic: 0, B: 2, R: 1, total: 3}
    "{X}{B}{B}" -> {generic: 0, B: 2, R: 0, total: 2, X: True}

    Split cards (//): parse first half only.
    """
    if "//" in mana_cost:
        mana_cost = mana_cost.split("//")[0].strip()

    result = {"generic": 0, "B": 0, "R": 0, "total": 0, "X": False}
    symbols = re.findall(r"\{([^}]+)\}", mana_cost)
    for sym in symbols:
        if sym == "X":
            result["X"] = True
        elif sym.isdigit():
            result["generic"] += int(sym)
        elif sym == "B":
            result["B"] += 1
        elif sym == "R":
            result["R"] += 1
        elif re.fullmatch(r"[WUBRG]/P", sym):
            pass  # A Phyrexian symbol is paid with 2 life: no mana (owner decision 2026-11-30).
        else:
            raise ValueError(
                f"mana_simulation_hoard_and_bleed: {{{sym}}} in {mana_cost} is not priced here: this module reads "
                "numbers, {X}, B and R and Phyrexian symbols (2 life); "
                "a two-colour hybrid symbol is read in mana_simulation_perpetual_bloom.py")
    result["total"] = result["generic"] + result["B"] + result["R"]
    return result


# --- Rock definitions ---
# Fellwar Stone reads an opponent's lands; modeled flexible (see module docstring).
# Lotus Petal is a one-shot, handled by PETAL_NAME below rather than as a
# standing source.

PETAL_NAME = "Lotus Petal"

ROCK_DEFS = {
    "Sol Ring":               {"cmc": 1, "B": 0, "R": 0, "C": 2, "burst": False},
    "Arcane Signet":          {"cmc": 2, "B": 1, "R": 1, "C": 0, "burst": False, "flexible": True},
    "Talisman of Indulgence": {"cmc": 2, "B": 1, "R": 1, "C": 0, "burst": False, "flexible": True},
    "Fellwar Stone":          {"cmc": 2, "B": 1, "R": 1, "C": 0, "burst": False, "flexible": True},
    PETAL_NAME:               {"cmc": 0, "B": 0, "R": 0, "C": 0, "burst": False, "oneshot": True},
}

# Hoard and Bleed runs no mana dork and no creature ramp.


# --- Land definitions ---

FETCH_LANDS = {"Bloodstained Mire", "Prismatic Vista", "Fabled Passage"}

# Spell // land cards played as their land face, {B}: Fell Mire ("As this land
# enters, you may pay 3 life. If you don't, it enters tapped.") and Malakir
# Mire ("This land enters tapped.").
MDFC_LAND_NAMES = {"Fell the Profane", "Malakir Rebirth"}

BASIC_SWAMPS = {"Swamp"}
BASIC_MOUNTAINS = {"Mountain"}

# Subtype membership, used for fetch targeting and check-land conditions.
SWAMP_TYPED_LANDS = {"Swamp", "Blood Crypt", "Smoldering Marsh", "Turbulent Crater"}
MOUNTAIN_TYPED_LANDS = {"Mountain", "Blood Crypt", "Smoldering Marsh", "Turbulent Crater"}

# Untapped B/R duals and any-color lands.
FLEXIBLE_LANDS = {
    "Blood Crypt", "Command Tower", "Luxury Suite", "Sulfurous Springs",
    "Blackcleave Cliffs", "Dragonskull Summit", "Smoldering Marsh",
    "Haunted Ridge", "Mount Doom", "City of Brass", "Mana Confluence",
    "Exotic Orchard", "Turbulent Crater",
}

# Lands that produce B (used for land-play priority and fetch colour need;
# Reflecting Pool is read off the board, produces_colours).
B_PRODUCING_LANDS = FLEXIBLE_LANDS | {
    "Swamp", "Vault of Whispers", "Bojuka Bog", "Shadowblood Ridge",
    "Spire of Industry", "Fell the Profane", "Malakir Rebirth",
}

# Lands that produce R.
R_PRODUCING_LANDS = FLEXIBLE_LANDS | {
    "Mountain", "Great Furnace", "Mines of Moria", "Shadowblood Ridge",
    "Spire of Industry",
}

# Colorless-only utility lands.
C_ONLY_LANDS = {
    "High Market", "Dragon-Cursed Halls", "Treasure Vault", "The Mycosynth Gardens",
    "Volatile Fault",
}

# Mono-coloured lands.
B_ONLY_LANDS = {"Swamp", "Vault of Whispers", "Bojuka Bog", "Fell the Profane", "Malakir Rebirth"}
# The deck's lands that are artifacts (type line "Artifact Land"): each turns
# on Spire of Industry's any-colour ability while it is on the battlefield,
# tapped or not.
ARTIFACT_LANDS = {"Great Furnace", "Vault of Whispers", "Treasure Vault"}
R_ONLY_LANDS = {"Mountain", "Great Furnace", "Mines of Moria"}

# The types of mana (WUBRG and C) each land's mana abilities could produce,
# read off the card: costs and activation conditions ignored (Spire of
# Industry's any colour with no artifact out, The Mycosynth Gardens' {1}
# filter, Shadowblood Ridge's {1}). Reflecting Pool reads it for the other
# lands on the battlefield (reflecting_pool_types). Exotic Orchard: the
# commander's colours, the fleet's reading. A fetch land has no mana ability,
# and another Reflecting Pool copies nothing of its own.
LAND_MANA_TYPES: dict[str, frozenset] = {
    "Swamp": frozenset("B"), "Vault of Whispers": frozenset("B"), "Bojuka Bog": frozenset("B"),
    "Fell the Profane": frozenset("B"), "Malakir Rebirth": frozenset("B"),
    "Mountain": frozenset("R"), "Great Furnace": frozenset("R"), "Mines of Moria": frozenset("R"),
    "Blood Crypt": frozenset("BR"), "Command Tower": frozenset("BR"), "Luxury Suite": frozenset("BR"),
    "Blackcleave Cliffs": frozenset("BR"), "Dragonskull Summit": frozenset("BR"),
    "Smoldering Marsh": frozenset("BR"), "Haunted Ridge": frozenset("BR"), "Mount Doom": frozenset("BR"),
    "Exotic Orchard": frozenset("BR"), "Turbulent Crater": frozenset("BR"),
    "Shadowblood Ridge": frozenset("BR"),
    "Sulfurous Springs": frozenset("BRC"),
    "City of Brass": frozenset("WUBRG"), "Mana Confluence": frozenset("WUBRG"),
    "Spire of Industry": frozenset("WUBRGC"), "The Mycosynth Gardens": frozenset("WUBRGC"),
    "High Market": frozenset("C"), "Dragon-Cursed Halls": frozenset("C"), "Treasure Vault": frozenset("C"),
    "Volatile Fault": frozenset("C"),
    "Bloodstained Mire": frozenset(), "Prismatic Vista": frozenset(), "Fabled Passage": frozenset(),
    "Reflecting Pool": frozenset(),
}

REFLECTING_POOL = "Reflecting Pool"


def land_mana_types(name: str) -> frozenset:
    """The types of mana a land could produce (LAND_MANA_TYPES); a land with
    no entry stops the run."""
    if name not in LAND_MANA_TYPES:
        raise ValueError(f"mana_simulation_hoard_and_bleed: {name} has no entry in the land tables; "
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
    """Whether a land produces {B} and {R}, for the land drop's ranking and
    the fetch land's colour count: the land tables' reading; Reflecting Pool
    the types of the lands in ``battlefield_lands`` (the board it is on, or
    would enter)."""
    if name == REFLECTING_POOL:
        types = reflecting_pool_types(battlefield_lands, battlefield_lands.index(name)
                                      if name in battlefield_lands else -1)
        return "B" in types, "R" in types
    return name in B_PRODUCING_LANDS, name in R_PRODUCING_LANDS

# Lands that always enter tapped in this model.
ALWAYS_TAPPED_LANDS = {"Bojuka Bog", "Mines of Moria", "Malakir Rebirth"}


def build_decklist(deck_data: dict) -> list[str]:
    """Build the 99-card decklist for Hoard and Bleed."""
    cards = []
    for card in deck_data["decklist"]:
        qty = card.get("quantity", 1)
        cards.extend([card["name"]] * qty)
    return cards


def classify_cards(decklist: list[str], metadata: dict) -> dict:
    """Classify each card as land (a spell // land card included), rock, or spell."""
    classified = {"lands": [], "rocks": [], "spells": []}
    for name in decklist:
        if name in ROCK_DEFS:
            classified["rocks"].append(name)
        else:
            meta = metadata.get(name, {})
            type_line = meta.get("type_line", "")
            front = type_line.split("//")[0]
            if "Land" in front or name in MDFC_LAND_NAMES:
                classified["lands"].append(name)
            else:
                classified["spells"].append(name)
    return classified


# --- Board state helpers ---

def count_basics(battlefield_lands: list[str]) -> int:
    return sum(1 for l in battlefield_lands
               if l in BASIC_SWAMPS or l in BASIC_MOUNTAINS)


def land_enters_tapped(name: str, battlefield_lands: list[str]) -> bool:
    """Determine if a land enters tapped, given the lands already on the
    battlefield."""
    other_count = len(battlefield_lands)

    if name in ALWAYS_TAPPED_LANDS:
        # Bojuka Bog and Malakir Mire are unconditional. Mines of Moria is
        # untapped only with a legendary creature out, which this model does
        # not track.
        return True

    if name == "Dragonskull Summit":
        # Check land — untapped if you control a Swamp or a Mountain.
        return not any(l in SWAMP_TYPED_LANDS or l in MOUNTAIN_TYPED_LANDS
                       for l in battlefield_lands)

    if name == "Smoldering Marsh":
        # Battle land — untapped with two or more basic lands.
        return count_basics(battlefield_lands) < 2

    if name == "Blackcleave Cliffs":
        # Fast land — untapped with two or fewer other lands.
        return other_count > 2

    if name == "Haunted Ridge":
        # Slow land (DEC-931) — untapped once two or more other lands are on
        # the battlefield; the new land is not on board yet.
        return other_count < 2

    if name == "Luxury Suite":
        # Untapped with two or more opponents; a four-player pod always qualifies.
        return False

    if name == "Turbulent Crater":
        # Untapped once opponents control 8+ lands. Opponent boards are not
        # tracked; under the vanilla 4-player model that holds from your turn 4
        # in every seat (turn 3 only in seats 3-4), so gate on this being at
        # least the 4th land drop (conservative; same model as Turbulent
        # Springs in gathering-shadow, DEC-688).
        return other_count < 3

    # Blood Crypt (pay 2 life), Fell Mire (pay 3 life), Command Tower, Sulfurous Springs, Mount Doom,
    # City of Brass, Mana Confluence, Exotic Orchard, Reflecting Pool,
    # Spire of Industry, Shadowblood Ridge, The Mycosynth Gardens, Great Furnace,
    # Vault of Whispers, High Market, Dragon-Cursed Halls, Treasure Vault, basics:
    # all enter untapped.
    return False


class ManaPool:
    """Tracks available B, R, C mana and flexible (B-or-R) sources."""

    def __init__(self):
        self.B = 0
        self.R = 0
        self.C = 0
        self.flexible = 0

    @property
    def total(self):
        return self.B + self.R + self.C + self.flexible

    def can_cast(self, pips: dict) -> bool:
        need_B = pips["B"]
        need_R = pips["R"]
        need_generic = pips["generic"]

        avail_B = self.B
        avail_R = self.R
        avail_C = self.C
        avail_flex = self.flexible

        used_B = min(avail_B, need_B)
        remaining_B = need_B - used_B
        avail_B -= used_B

        used_R = min(avail_R, need_R)
        remaining_R = need_R - used_R
        avail_R -= used_R

        remaining_colored = remaining_B + remaining_R
        if avail_flex < remaining_colored:
            return False
        avail_flex -= remaining_colored

        leftover = avail_B + avail_R + avail_C + avail_flex
        return leftover >= need_generic

    def after_spending(self, pips: dict) -> "ManaPool":
        """Return a new ManaPool after spending pips. Assumes can_cast is True."""
        pool = ManaPool()
        pool.B = self.B
        pool.R = self.R
        pool.C = self.C
        pool.flexible = self.flexible

        need_B = pips["B"]
        need_R = pips["R"]
        need_generic = pips["generic"]

        from_B = min(pool.B, need_B)
        pool.B -= from_B
        need_B -= from_B

        from_R = min(pool.R, need_R)
        pool.R -= from_R
        need_R -= from_R

        pool.flexible -= (need_B + need_R)

        remaining = need_generic
        from_C = min(pool.C, remaining)
        pool.C -= from_C
        remaining -= from_C

        from_B2 = min(pool.B, remaining)
        pool.B -= from_B2
        remaining -= from_B2

        from_R2 = min(pool.R, remaining)
        pool.R -= from_R2
        remaining -= from_R2

        from_flex = min(pool.flexible, remaining)
        pool.flexible -= from_flex

        return pool


def compute_land_mana(name: str, has_rock: bool) -> tuple[int, int, int, int]:
    """Return (B, R, C, flexible) mana a single untapped land produces.

    ``has_rock`` gates Spire of Industry's any-color mode, which needs an
    artifact: a rock or an artifact land on the battlefield. Shadowblood Ridge and Reflecting Pool are handled by the caller,
    which knows the rest of the board. A land with no entry in the land
    tables stops the run.
    """
    if name in C_ONLY_LANDS:
        return (0, 0, 1, 0)

    if name in FETCH_LANDS:
        # Cracked on the turn it is played; if somehow still around, no mana.
        return (0, 0, 0, 0)

    if name == "Spire of Industry":
        return (0, 0, 0, 1) if has_rock else (0, 0, 1, 0)

    if name in FLEXIBLE_LANDS:
        return (0, 0, 0, 1)

    if name in B_ONLY_LANDS:
        return (1, 0, 0, 0)

    if name in R_ONLY_LANDS:
        return (0, 1, 0, 0)

    # Shadowblood Ridge and Reflecting Pool are resolved in compute_mana_pool.
    if name in {"Shadowblood Ridge", REFLECTING_POOL}:
        return (0, 0, 0, 0)

    raise ValueError(f"mana_simulation_hoard_and_bleed: {name} has no entry in the land tables; "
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
        the spell // land cards last, the one that enters untapped first."""
        if name in FETCH_LANDS:
            return 20
        if name in MDFC_LAND_NAMES:
            return -2 if name in ALWAYS_TAPPED_LANDS else -1

        tapped = land_enters_tapped(name, self.battlefield_lands)
        base = 0 if tapped else 10

        makes_b, makes_r = produces_colours(name, self.battlefield_lands)
        if makes_b and makes_r:
            base += 5
        elif makes_b or makes_r:
            base += 2

        return base

    def _resolve_fetch(self, fetch_name: str):
        """Resolve a fetch land: search for a land matching the colour we need."""
        colours = [produces_colours(l, self.battlefield_lands) for l in self.battlefield_lands]
        b_sources = sum(1 for makes_b, _ in colours if makes_b)
        r_sources = sum(1 for _, makes_r in colours if makes_r)

        if fetch_name == "Bloodstained Mire":
            # Any Swamp or Mountain card, so the duals are legal targets.
            valid = SWAMP_TYPED_LANDS | MOUNTAIN_TYPED_LANDS
        else:
            # Prismatic Vista and Fabled Passage fetch a basic only.
            valid = BASIC_SWAMPS | BASIC_MOUNTAINS

        fetchable = [(i, card) for i, card in enumerate(self.library) if card in valid]
        if not fetchable:
            return

        # Blood Crypt fetches both colours; take it early when Mire allows.
        crypt = [(i, c) for i, c in fetchable if c == "Blood Crypt"]
        if crypt and len(self.battlefield_lands) <= 2:
            idx, card = crypt[0]
            self.library.pop(idx)
            self._put_fetched(card, fetch_name)
            return

        want_basics = BASIC_SWAMPS if b_sources <= r_sources else BASIC_MOUNTAINS
        preferred = [(i, c) for i, c in fetchable if c in want_basics]
        idx, card = preferred[0] if preferred else fetchable[0]
        self.library.pop(idx)
        self._put_fetched(card, fetch_name)

    def _put_fetched(self, card: str, fetch_name: str):
        """The land a fetch land found enters by its own entry rule (a
        Smoldering Marsh with fewer than two basic lands out, or a Turbulent
        Crater before the fourth land drop, is tapped); Fabled Passage puts
        it onto the battlefield tapped and untaps it with four or more lands
        out."""
        tapped = land_enters_tapped(card, self.battlefield_lands)
        self.battlefield_lands.append(card)
        if fetch_name == "Fabled Passage":
            tapped = len(self.battlefield_lands) < 4
        if tapped:
            self.tapped_lands.add(len(self.battlefield_lands) - 1)

    def compute_mana_pool(self) -> ManaPool:
        """Total available mana from untapped lands + rocks."""
        pool = ManaPool()
        has_rock = bool(self.battlefield_rocks) or any(land in ARTIFACT_LANDS for land in self.battlefield_lands)

        ridge_count = 0
        pool_types: list[frozenset] = []
        for i, land in enumerate(self.battlefield_lands):
            if i in self.tapped_lands:
                continue
            if land == "Shadowblood Ridge":
                ridge_count += 1
                continue
            if land == REFLECTING_POOL:
                pool_types.append(reflecting_pool_types(self.battlefield_lands, i))
                continue
            b, r, c, f = compute_land_mana(land, has_rock)
            pool.B += b
            pool.R += r
            pool.C += c
            pool.flexible += f

        for rock in self.battlefield_rocks:
            rdef = ROCK_DEFS[rock]
            pool.C += rdef.get("C", 0)
            if rdef.get("flexible"):
                pool.flexible += 1
            else:
                pool.B += rdef.get("B", 0)
                pool.R += rdef.get("R", 0)

        # Reflecting Pool: one mana of a type another land could produce
        # (reflecting_pool_types): B or R when both are among them, else the
        # one that is, else {C} (any other type pays only generic costs), and
        # nothing when no other land could produce any.
        for types in pool_types:
            if "B" in types and "R" in types:
                pool.flexible += 1
            elif "B" in types:
                pool.B += 1
            elif "R" in types:
                pool.R += 1
            elif types:
                pool.C += 1

        # Shadowblood Ridge converts {1} into {B}{R}: net one extra colored
        # mana, and only when something else can pay the {1}.
        if ridge_count and pool.total > 0:
            for _ in range(ridge_count):
                if pool.total <= 0:
                    break
                pool.flexible += 1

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
                self._resolve_fetch(land_name)
            else:
                tapped = land_enters_tapped(land_name, self.battlefield_lands)
                self.battlefield_lands.append(land_name)
                if tapped:
                    self.tapped_lands.add(len(self.battlefield_lands) - 1)

        self.points_per_turn.append([])
        pool = self.compute_mana_pool()
        self._record_point(pool)
        self._try_cast_ramp(pool)

    def _try_cast_ramp(self, pool: ManaPool):
        """Cast mana rocks from hand in priority order."""
        priority_order = [
            PETAL_NAME,           # free, so always first
            "Sol Ring",
            "Arcane Signet",
            "Talisman of Indulgence",
            "Fellwar Stone",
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

            if rdef.get("oneshot"):
                # Lotus Petal: sacrificed for its one mana at this point, so
                # it never joins the battlefield's rocks.
                pool.flexible += 1
            else:
                self.battlefield_rocks.append(name)
                pool.C += rdef.get("C", 0)
                if rdef.get("flexible"):
                    pool.flexible += 1
                else:
                    pool.B += rdef.get("B", 0)
                    pool.R += rdef.get("R", 0)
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
    """Return castable non-ramp spells from hand (a spell // land card is one)."""
    ramp_cards = set(ROCK_DEFS)
    castable = []
    for card in state.hand:
        if card in ramp_cards or (card in state.land_set and card not in MDFC_LAND_NAMES):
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
    land_set = set()
    for name in set(decklist):
        meta = metadata.get(name, {})
        front = meta.get("type_line", "").split("//")[0]
        if "Land" in front or name in MDFC_LAND_NAMES:
            land_set.add(name)

    # Every land has an entry in the land tables: one with none stops the run.
    for name in sorted(land_set):
        compute_land_mana(name, False)
        land_mana_types(name)

    mana_by_turn = {t: [] for t in range(1, NUM_TURNS + 1)}
    b_by_turn = {t: [] for t in range(1, NUM_TURNS + 1)}
    r_by_turn = {t: [] for t in range(1, NUM_TURNS + 1)}
    hand_land_counts = Counter()
    mulligan_attempts = Counter()

    zero_b_by_turn = {t: 0 for t in range(1, NUM_TURNS + 1)}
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
            b_avail = max(p.B + p.flexible for p in points)
            r_avail = max(p.R + p.flexible for p in points)

            mana_by_turn[t].append(total)
            b_by_turn[t].append(b_avail)
            r_by_turn[t].append(r_avail)

            if b_avail == 0:
                zero_b_by_turn[t] += 1
            if r_avail == 0:
                zero_r_by_turn[t] += 1

            # Smaug, Wicked Worm — {3}{B}{R}, CMC 5.
            cmd_pips = {"generic": 3, "B": 1, "R": 1}
            if cmd_cast_turn is None and any(p.can_cast(cmd_pips) for p in points):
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
        "b_by_turn": b_by_turn,
        "r_by_turn": r_by_turn,
        "hand_land_counts": hand_land_counts,
        "mulligan_attempts": mulligan_attempts,
        "zero_b_by_turn": zero_b_by_turn,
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

    result = exporter.export_hoard_and_bleed(metadata)
    if not exporter.validate_output(result, "hoard-and-bleed"):
        raise ValueError("export_hoard_and_bleed produced invalid simulation output")
    return result


def main():
    parser = argparse.ArgumentParser(
        description="Monte Carlo mana base simulation for Smaug, Wicked Worm")
    parser.add_argument("--json", action="store_true",
                        help="Write simulation.json instead of console output")
    args = parser.parse_args()

    with open(DECK_FILE) as f:
        deck_data = json.load(f)
    with open(METADATA_FILE) as f:
        metadata = json.load(f)

    print("Building Hoard and Bleed decklist...")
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
