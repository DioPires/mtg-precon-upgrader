#!/usr/bin/env python3
"""Monte Carlo mana base simulation for Exponential Growth (Zimone, Infinite Analyst).

Simulates 100,000 games measuring mana production, color balance, and curve
efficiency turns 1-10 for the Simic +1/+1 counters / Hydra go-big decklist.

Commander: Zimone, Infinite Analyst ({1}{G}{U}, CMC 3); X-creature counters engine.

Lands: every land of the deck has its own entry in compute_land_mana, read
from its card; a land with no entry stops the run (ValueError naming the card
and this module) instead of being read as colourless, checked for every land
of the decklist before the first shuffle, whether or not a game draws it.
Stand-ins, each a stated simplification:
- Filter lands (Flooded Grove, Overflowing Basin) are netted: one free {G} or
  {U}, as the hand-read mana table reads them (high alone: the Basin alone
  makes nothing, the Grove alone only {C}).
- Exotic Orchard makes the commander's colours ({G} or {U}): a goldfish has
  no opponents.
- Simic Growth Chamber makes {G}{U}; its return of a land to the hand is not
  played.
- Turbulent Wilderness always enters tapped (no opponents).
- Fabled Passage is cracked as it is played: the basic search below finds an
  Island or a Forest, which enters tapped unless four or more lands are out
  once it is there; that basic is the turn's land drop. With no basic left in
  the library it is played and sacrificed all the same and finds nothing: no
  land is out for it, and the turn's land drop is used. The land-drop ranking
  (and the mulligan's, which reads it) keeps the Passage's rank: an untapped
  land of both colours, whether or not a basic is left.
- No search shuffles the library.

Three Visits and Nature's Lore find any Forest card ("Search your library for a
Forest card"): a Forest, Breeding Pool, Sodden Verdure or Turbulent Wilderness.
They take the one the land drop would play first: a land that enters untapped
before one that enters tapped, then one that makes both colours before a Forest
(among equals, the one nearest the library's bottom). It enters as its own text
says, as those lands do from the hand.

Kodama's Reach puts one basic onto the battlefield tapped and the other into
the hand, each chosen by the scarcer colour, the first counted for the second
(owner decision 2026-12-28 for the one that goes to the hand): an Island while
the lands out that make {U} are no more than those that make {G}, else a
Forest, else the other. With no land played this turn, the one for the hand is
played at once as the land drop.

Vineglimmer Snarl enters untapped when the hand it leaves holds a Forest or
Island card to reveal ("you may reveal a Forest or Island card from your
hand"): a Forest, an Island, Breeding Pool, Sodden Verdure or Turbulent
Wilderness. The reveal costs nothing and is always made. The land-drop ranking
(and the mulligan's, which reads it) ranks the Snarl by how it would enter then,
as every land with a condition: with no such card, among the lands that enter
tapped. A floor: the mulligan ranks the lands before the card it bottoms leaves
the hand, so when that card is the only one the Snarl could reveal (Turbulent
Wilderness, beside the Snarl and five untapped lands of neither type), the
Snarl, ranked as untapped, enters tapped unless such a card is in the hand
when it enters.

A search spell is cast only while the module's search has a card to find in
the library (owner-approved 2026-12-27): a Forest card for Three Visits and
Nature's Lore, an Island or a Forest for Kodama's Reach.

Mana is read at the points of each turn (spendable-mana reading, owner-
approved 2026-11-30): after the land drop, and after each rock, mana creature
and search spell is paid for (what is left, plus a new rock's mana, an
untapped land the search found, or the untapped basic Kodama's Reach played
as the land drop; a mana creature adds nothing that turn). The turn's total
and each colour are the highest over those points; Zimone and "a spell
castable" count when payable at one of them. Simic Signet ("{1}, {T}: Add
{G}{U}.") adds mana on the turn it is cast only when one mana is left after
its cost to pay its {1}, which it turns into {G}{U} (signet_on_its_cast_turn);
with none left it adds nothing that turn. Later turns keep the stand-in: one
mana of either colour.

Kami of Whispered Hopes makes one mana of either colour, her printed power,
from the turn after she is cast: her counters and the deck's power bonuses are
not tracked (a floor).

Generic takes {C}; then mana of one colour, in the order W, U, B, R, G; then
wider mana, the fewest colours first, among equals as they stand. An
exception: the {1} of a Simic Signet on its cast turn, with no {C} and both a
{U} and a {G} left, is paid by either, and the one kept is mana of either
colour (signet_on_its_cast_turn).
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
DECK_FILE = PROJECT_ROOT / "data" / "commanders" / "exponential-growth" / "deck.json"
METADATA_FILE = PROJECT_ROOT / "data" / "card-metadata.json"
JSON_OUTPUT = PROJECT_ROOT / "data" / "commanders" / "exponential-growth" / "simulation.json"

NUM_GAMES = 100_000
NUM_TURNS = 10


# --- Mana cost parser ---

def parse_mana_cost(mana_cost: str) -> dict:
    """Parse mana_cost string into pip breakdown."""
    if "//" in mana_cost:
        mana_cost = mana_cost.split("//")[0].strip()

    result = {"generic": 0, "U": 0, "G": 0, "total": 0, "X": False}
    symbols = re.findall(r"\{([^}]+)\}", mana_cost)
    for sym in symbols:
        if sym == "X":
            result["X"] = True
        elif sym.isdigit():
            result["generic"] += int(sym)
        elif sym == "U":
            result["U"] += 1
        elif sym == "G":
            result["G"] += 1
        elif re.fullmatch(r"[WUBRG]/P", sym):
            pass  # A Phyrexian symbol is paid with 2 life: no mana (owner decision 2026-11-30).
        else:
            raise ValueError(
                f"mana_simulation_exponential_growth: {{{sym}}} in {mana_cost} is not priced here: this module reads "
                "numbers, {X}, U and G and Phyrexian symbols (2 life); "
                "a two-colour hybrid symbol is read in mana_simulation_perpetual_bloom.py")
    result["total"] = result["generic"] + result["U"] + result["G"]
    return result


# --- Rock definitions ---
# Sol Ring (colorless), Arcane Signet and Simic Signet (UG flexible).

ROCK_DEFS = {
    "Sol Ring":       {"cmc": 1, "U": 0, "G": 0, "C": 2, "burst": False},
    "Arcane Signet":  {"cmc": 2, "U": 1, "G": 1, "C": 0, "burst": False, "flexible": True},
    "Simic Signet":   {"cmc": 2, "U": 1, "G": 1, "C": 0, "burst": False, "flexible": True, "signet": True},
}

# --- Mana dork definitions ---
# 1-mana dorks: Birds (any color → flexible UG), Llanowar Elves ({G}).
# Kami of Whispered Hopes ({2}{G}): one flexible UG (her power, 1).

DORK_DEFS = {
    "Birds of Paradise": {"cmc": 1, "U": 1, "G": 1, "C": 0, "flexible": True},
    "Llanowar Elves":    {"cmc": 1, "U": 0, "G": 1, "C": 0, "flexible": False},
    "Kami of Whispered Hopes": {"cmc": 3, "U": 1, "G": 1, "C": 0, "flexible": True},
}

# The mana sources, beside the lands, a mulligan counts, in the keep and in the
# bottom decision: a hand is not kept for Kami (owner decision 2026-12-22).
KEEPABLE_SOURCES = (set(ROCK_DEFS) | set(DORK_DEFS)) - {"Kami of Whispered Hopes"}

# --- Creature ramp definitions ---
# Three Visits / Nature's Lore: {1}{G} sorceries that search for a Forest card
# and put it onto the battlefield; it enters as its own text says ("tapped":
# None), behind a {1}{G} cost gate.
# Kodama's Reach: one basic onto the battlefield tapped, the other to the hand.

CREATURE_RAMP = {
    "Three Visits":  {"cmc": 2, "pips": {"generic": 1, "U": 0, "G": 1}, "fetch": "forest", "tapped": None},
    "Nature's Lore": {"cmc": 2, "pips": {"generic": 1, "U": 0, "G": 1}, "fetch": "forest", "tapped": None},
    "Kodama's Reach":{"cmc": 3, "pips": {"generic": 2, "U": 0, "G": 1}, "fetch": "basic", "tapped": True,
                      "to_hand": True},
}


# --- Land definitions ---
# U-producing lands in deck (excludes pure C lands); the land drop's ranking
# reads these two sets. Fabled Passage is in both: it finds an Island or a
# Forest.
U_PRODUCING_LANDS = {
    "Island", "Breeding Pool", "Command Tower", "Botanical Sanctum",
    "Yavimaya Coast", "Hinterland Harbor", "Dreamroot Cascade",
    "Otawara, Soaring City", "Exotic Orchard", "Simic Growth Chamber",
    "Sodden Verdure", "Overflowing Basin", "Turbulent Wilderness",
    "Vineglimmer Snarl", "Flooded Grove", "Fabled Passage",
}

# G-producing lands in deck:
G_PRODUCING_LANDS = {
    "Forest", "Breeding Pool", "Command Tower", "Botanical Sanctum",
    "Yavimaya Coast", "Hinterland Harbor", "Dreamroot Cascade",
    "Exotic Orchard", "Simic Growth Chamber",
    "Sodden Verdure", "Overflowing Basin", "Turbulent Wilderness",
    "Vineglimmer Snarl", "Flooded Grove", "Fabled Passage",
}

# Lands that produce only {C} when tapped:
C_ONLY_LANDS = {
    "Reliquary Tower", "Rogue's Passage",
    "Opal Palace", "Hall of Oracles", "Fountainport",
    "Alchemist's Refuge",
}

# Lands with Forest subtype (for ramp-fetch targeting and the Snarl's reveal):
FOREST_TYPED_LANDS = {"Forest", "Breeding Pool", "Sodden Verdure", "Turbulent Wilderness"}
# Lands with Island subtype:
ISLAND_TYPED_LANDS = {"Island", "Breeding Pool", "Sodden Verdure", "Turbulent Wilderness"}

BASIC_FORESTS = {"Forest"}
BASIC_ISLANDS = {"Island"}

# Lands that add one mana of {U} or {G}: the duals, Command Tower, and (read as
# the module docstring says) Exotic Orchard and the netted filter lands.
FLEX_UG_LANDS = {
    "Breeding Pool", "Command Tower", "Botanical Sanctum", "Yavimaya Coast",
    "Hinterland Harbor", "Turbulent Wilderness", "Dreamroot Cascade",
    "Sodden Verdure", "Vineglimmer Snarl", "Exotic Orchard", "Flooded Grove",
    "Overflowing Basin",
}

FABLED_PASSAGE = "Fabled Passage"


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


# --- Board state helpers ---

def land_enters_tapped(name: str, battlefield_lands: list[str], hand: list[str]) -> bool:
    """ETB-tapped rules for the deck's lands, beside the lands out and the
    cards in the hand."""
    other_count = len(battlefield_lands)

    if name == "Botanical Sanctum":
        # Fast land: tapped if ≥3 other lands.
        return other_count >= 3

    if name == "Hinterland Harbor":
        # Check land: untapped if you control a Forest- or Island-typed land.
        return not any(
            l in FOREST_TYPED_LANDS or l in ISLAND_TYPED_LANDS
            for l in battlefield_lands
        )

    if name == "Dreamroot Cascade":
        # Slow land: untapped only if you control 2+ other lands.
        return other_count < 2

    if name == "Vineglimmer Snarl":
        # Snarl: untapped if you reveal a Forest or Island card from your hand
        # (it is neither itself).
        return not any(c in FOREST_TYPED_LANDS or c in ISLAND_TYPED_LANDS for c in hand)

    if name == "Sodden Verdure":
        # Enters tapped unless you control two or more basic lands.
        return sum(1 for l in battlefield_lands if l in BASIC_FORESTS | BASIC_ISLANDS) < 2

    if name == "Simic Growth Chamber":
        # "This land enters tapped." Its return of a land is not played.
        return True

    if name == "Overflowing Basin":
        # Filter land: enters untapped; netted (see the module docstring).
        return False

    if name == "Turbulent Wilderness":
        # Enters tapped unless opponents control 8+ lands. Single-player goldfish
        # has no opponents, so it always enters tapped here (conservative model;
        # in a real 4-player pod the threshold is met by ~turn 3).
        return True

    # Breeding Pool, Flooded Grove, Yavimaya Coast, Command Tower, Exotic Orchard,
    # Otawara, Fabled Passage, basics, and C-only utility lands enter untapped.
    return False


class ManaPool:
    """Tracks available U, G, C mana and flexible sources."""
    def __init__(self):
        self.U = 0
        self.G = 0
        self.C = 0
        self.flexible = 0  # can be U or G

    @property
    def total(self):
        return self.U + self.G + self.C + self.flexible

    def can_cast(self, pips: dict) -> bool:
        need_U = pips["U"]
        need_G = pips["G"]
        need_generic = pips["generic"]

        avail_U = self.U
        avail_G = self.G
        avail_C = self.C
        avail_flex = self.flexible

        used_U = min(avail_U, need_U)
        remaining_U = need_U - used_U
        avail_U -= used_U

        used_G = min(avail_G, need_G)
        remaining_G = need_G - used_G
        avail_G -= used_G

        remaining_colored = remaining_U + remaining_G
        if avail_flex < remaining_colored:
            return False
        avail_flex -= remaining_colored

        leftover = avail_U + avail_G + avail_C + avail_flex
        return leftover >= need_generic

    def after_spending(self, pips: dict) -> "ManaPool":
        pool = ManaPool()
        pool.U = self.U
        pool.G = self.G
        pool.C = self.C
        pool.flexible = self.flexible

        need_U = pips["U"]
        need_G = pips["G"]
        need_generic = pips["generic"]

        from_U = min(pool.U, need_U)
        pool.U -= from_U
        need_U -= from_U

        from_G = min(pool.G, need_G)
        pool.G -= from_G
        need_G -= from_G

        flex_colored = need_U + need_G
        pool.flexible -= flex_colored

        remaining = need_generic
        from_C = min(pool.C, remaining)
        pool.C -= from_C
        remaining -= from_C

        from_U2 = min(pool.U, remaining)
        pool.U -= from_U2
        remaining -= from_U2

        from_G2 = min(pool.G, remaining)
        pool.G -= from_G2
        remaining -= from_G2

        from_flex = min(pool.flexible, remaining)
        pool.flexible -= from_flex

        return pool


def signet_on_its_cast_turn(pool: ManaPool) -> ManaPool:
    """Simic Signet ("{1}, {T}: Add {G}{U}.") at the point after it is cast:
    one mana left in the pool pays its {1} and becomes {G}{U}; with none
    left it adds nothing that turn. The mana paid is {C} first; with no {C}
    and both a {U} and a {G} left, either may pay, so the one kept is
    mana of either colour (whichever pays, the pool keeps {U}, {G} and the
    other half of {G}{U}); otherwise after_spending's generic order.
    Later turns keep the stand-in of compute_mana_pool (one mana of either
    colour)."""
    if pool.total == 0:
        return pool
    if pool.C == 0 and pool.U and pool.G:
        pool.flexible += 1
        return pool
    pool = pool.after_spending({"generic": 1, "U": 0, "G": 0})
    pool.U += 1
    pool.G += 1
    return pool


def compute_land_mana(name: str) -> tuple[int, int, int, int]:
    """Return (U, G, C, flexible) mana a single untapped land produces. A land
    with no entry here stops the run."""
    if name == "Island":
        return (1, 0, 0, 0)
    if name == "Forest":
        return (0, 1, 0, 0)

    if name == "Otawara, Soaring City":
        return (1, 0, 0, 0)

    if name in C_ONLY_LANDS:
        return (0, 0, 1, 0)

    # One mana of {U} or {G} (see FLEX_UG_LANDS).
    if name in FLEX_UG_LANDS:
        return (0, 0, 0, 1)

    # "{T}: Add {G}{U}."
    if name == "Simic Growth Chamber":
        return (1, 1, 0, 0)

    # No mana ability, and never out: sacrificed as it is played.
    if name == FABLED_PASSAGE:
        return (0, 0, 0, 0)

    raise ValueError(f"mana_simulation_exponential_growth: no land entry for {name}; "
                     "add one to compute_land_mana")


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
        self.tapped_lands: set[int] = set()
        self.battlefield_rocks: list[str] = []
        self.battlefield_dorks: list[str] = []
        self.dorks_active: list[str] = []
        # Index of this turn's land drop in battlefield_lands (None: no land
        # played, or a Passage that found nothing).
        self.land_drop_idx: int | None = None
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
        """Higher = play first. Untapped > tapped; UG duals preferred."""
        tapped = land_enters_tapped(name, self.battlefield_lands, self.hand)

        base = 0 if tapped else 10

        # Duals (both colors) get the highest bonus.
        if name in U_PRODUCING_LANDS and name in G_PRODUCING_LANDS:
            base += 5
        elif name in U_PRODUCING_LANDS or name in G_PRODUCING_LANDS:
            base += 2
        # Pure C utility lands fall to the bottom.

        return base

    def _fetch_land(self, fetch_type: str, enters_tapped: bool | None, to_hand: bool = False):
        """Land search. "forest" (Three Visits, Nature's Lore) takes the
        Forest card the land drop would play first; "basic" (Kodama's Reach,
        Fabled Passage) an Island while the lands out that make {U} are no
        more than those that make {G}, else a Forest, falling back to the
        other. ``enters_tapped`` None: as the land's own text says.
        ``to_hand``: the land found goes to the hand instead."""
        u_sources = sum(1 for l in self.battlefield_lands if l in U_PRODUCING_LANDS)
        g_sources = sum(1 for l in self.battlefield_lands if l in G_PRODUCING_LANDS)

        if fetch_type == "forest":
            targets = [i for i, c in enumerate(self.library) if c in FOREST_TYPED_LANDS]
            targets.sort(key=lambda i: self._land_play_priority(self.library[i]), reverse=True)
        else:
            if u_sources <= g_sources:
                targets = [i for i, c in enumerate(self.library) if c == "Island"]
                if not targets:
                    targets = [i for i, c in enumerate(self.library) if c == "Forest"]
            else:
                targets = [i for i, c in enumerate(self.library) if c == "Forest"]
                if not targets:
                    targets = [i for i, c in enumerate(self.library) if c == "Island"]

        if targets:
            idx = targets[0]
            card = self.library.pop(idx)
            if to_hand:
                self.hand.append(card)
                return
            if enters_tapped is None:
                enters_tapped = land_enters_tapped(card, self.battlefield_lands, self.hand)
            self.battlefield_lands.append(card)
            if enters_tapped:
                self.tapped_lands.add(len(self.battlefield_lands) - 1)

    def compute_mana_pool(self) -> ManaPool:
        pool = ManaPool()

        for i, land in enumerate(self.battlefield_lands):
            if i in self.tapped_lands:
                continue
            u, g, c, f = compute_land_mana(land)
            pool.U += u
            pool.G += g
            pool.C += c
            pool.flexible += f

        for rock in self.battlefield_rocks:
            rdef = ROCK_DEFS[rock]
            pool.C += rdef.get("C", 0)
            if rdef.get("flexible"):
                pool.flexible += 1
            else:
                pool.U += rdef.get("U", 0)
                pool.G += rdef.get("G", 0)

        for dork in self.dorks_active:
            if dork in DORK_DEFS:
                ddef = DORK_DEFS[dork]
                if ddef.get("flexible"):
                    pool.flexible += 1
                else:
                    pool.U += ddef.get("U", 0)
                    pool.G += ddef.get("G", 0)

        return pool

    def _record_point(self, pool: ManaPool):
        """A point of the turn (module docstring): the pool spendable now."""
        self.points_per_turn[-1].append(copy.copy(pool))

    def play_turn(self):
        # Draw step, turn 1 included: the simulation models a four-player
        # free-for-all Commander game, in which no player skips the draw step
        # of their first turn (CR 103.8c).
        self.draw(1)

        self.tapped_lands.clear()
        self.dorks_active = list(self.battlefield_dorks)
        self.land_drop_idx = None

        hand_lands = [(self._land_play_priority(c), c) for c in self.hand if self._is_land(c)]
        hand_lands.sort(reverse=True)

        if hand_lands:
            _, land_name = hand_lands[0]
            self.hand.remove(land_name)

            before = len(self.battlefield_lands)
            if land_name == FABLED_PASSAGE:
                # Cracked as it is played: the basic enters tapped unless four
                # or more lands are out once it is there (the Passage is gone).
                self._fetch_land("basic", before + 1 < 4)
            else:
                tapped = land_enters_tapped(land_name, self.battlefield_lands, self.hand)
                self.battlefield_lands.append(land_name)
                if tapped:
                    self.tapped_lands.add(len(self.battlefield_lands) - 1)
            # The land just played (or the basic its Passage found) is this
            # turn's land drop; a Passage with no basic left puts no land out.
            if len(self.battlefield_lands) > before:
                self.land_drop_idx = before

        self.points_per_turn.append([])
        pool = self.compute_mana_pool()
        self._record_point(pool)
        self._try_cast_ramp(pool)

    def _try_cast_ramp(self, pool: ManaPool):
        priority_order = [
            ("rock", "Sol Ring"),
            ("dork", "Birds of Paradise"),
            ("dork", "Llanowar Elves"),
            ("rock", "Arcane Signet"),
            ("rock", "Simic Signet"),
            ("creature_ramp", "Three Visits"),
            ("creature_ramp", "Nature's Lore"),
            ("creature_ramp", "Kodama's Reach"),
            ("dork", "Kami of Whispered Hopes"),
        ]

        for ramp_type, name in priority_order:
            if name not in self.hand:
                continue

            if ramp_type == "rock":
                rdef = ROCK_DEFS[name]
                # A rock whose card data gives no cost stops the run rather
                # than being read as free.
                mana_cost = (self.metadata.get(name, {}).get("mana_cost") or "").strip()
                if not mana_cost:
                    raise ValueError(f"{name}: no mana cost in the card data")
                pips = parse_mana_cost(mana_cost)
                if pool.can_cast(pips):
                    pool = pool.after_spending(pips)
                    self.hand.remove(name)
                    self.battlefield_rocks.append(name)
                    pool.C += rdef.get("C", 0)
                    if rdef.get("signet"):
                        pool = signet_on_its_cast_turn(pool)
                    elif rdef.get("flexible"):
                        pool.flexible += 1
                    else:
                        pool.U += rdef.get("U", 0)
                        pool.G += rdef.get("G", 0)
                    self._record_point(pool)

            elif ramp_type == "dork":
                pips = {"generic": DORK_DEFS[name]["cmc"] - 1, "U": 0, "G": 1}
                if pool.can_cast(pips):
                    pool = pool.after_spending(pips)
                    self.hand.remove(name)
                    self.battlefield_dorks.append(name)
                    # Summoning sickness — produces mana from next turn.
                    self._record_point(pool)

            elif ramp_type == "creature_ramp":
                cramp = CREATURE_RAMP[name]
                pips = cramp["pips"]
                finds = FOREST_TYPED_LANDS if cramp["fetch"] == "forest" else BASIC_FORESTS | BASIC_ISLANDS
                if not finds.isdisjoint(self.library) and pool.can_cast(pips):
                    pool = pool.after_spending(pips)
                    self.hand.remove(name)
                    found = len(self.battlefield_lands)
                    self._fetch_land(cramp["fetch"], cramp["tapped"])
                    if len(self.battlefield_lands) > found and found not in self.tapped_lands:
                        # Nature's Lore / Three Visits: a land found that enters
                        # untapped adds its mana for the next card this turn.
                        u, g, c, f = compute_land_mana(self.battlefield_lands[found])
                        pool.U += u
                        pool.G += g
                        pool.C += c
                        pool.flexible += f
                    if cramp.get("to_hand") and self.land_drop_idx is None:
                        # Kodama's Reach, no land played this turn: the basic it puts
                        # into the hand is the land drop (untapped, colour rule above).
                        # (After a Passage that found nothing no basic is left, so the
                        # Reach is not cast.)
                        before = len(self.battlefield_lands)
                        self._fetch_land("basic", False)
                        if len(self.battlefield_lands) > before:
                            self.land_drop_idx = before
                            # The untapped basic adds its mana at this point.
                            u, g, c, f = compute_land_mana(self.battlefield_lands[before])
                            pool.U += u
                            pool.G += g
                            pool.C += c
                            pool.flexible += f
                    elif cramp.get("to_hand"):
                        # Kodama's Reach after the land drop: the second basic goes
                        # to the hand (colour rule above).
                        self._fetch_land("basic", None, to_hand=True)
                    self._record_point(pool)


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
    """Castable non-ramp spells in hand under current pool."""
    ramp_cards = set(ROCK_DEFS) | set(DORK_DEFS) | set(CREATURE_RAMP)
    castable = []
    for card in state.hand:
        if card in ramp_cards or card in state.land_set:
            continue
        meta = state.metadata.get(card, {})
        mc = meta.get("mana_cost", "")
        if not mc:
            continue
        pips = parse_mana_cost(mc)
        # X-spells: cost only the colored pips + 0 generic at minimum.
        if pips["total"] == 0 and not pips["X"]:
            continue
        if pool.can_cast(pips):
            castable.append(card)
    return castable


# --- Static analysis ---

def print_static_analysis(decklist: list[str], metadata: dict, classified: dict):
    print("=" * 65)
    print("STATIC ANALYSIS — EXPONENTIAL GROWTH")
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

    total_U = 0
    total_G = 0
    for name in decklist:
        meta = metadata.get(name, {})
        mc = meta.get("mana_cost", "")
        if "Land" in meta.get("type_line", ""):
            continue
        pips = parse_mana_cost(mc)
        total_U += pips["U"]
        total_G += pips["G"]

    total_pips = total_U + total_G
    u_ratio = total_U / total_pips * 100 if total_pips > 0 else 0
    g_ratio = total_G / total_pips * 100 if total_pips > 0 else 0

    print(f"\n--- Pip Demand ---")
    print(f"  Total {{U}} pips: {total_U}")
    print(f"  Total {{G}} pips: {total_G}")
    print(f"  Ratio: {u_ratio:.0f}% U / {g_ratio:.0f}% G")

    lands = classified["lands"]
    u_sources = sum(1 for l in lands if l in U_PRODUCING_LANDS)
    g_sources = sum(1 for l in lands if l in G_PRODUCING_LANDS)
    both_sources = sum(1 for l in lands if l in U_PRODUCING_LANDS and l in G_PRODUCING_LANDS)
    c_only = sum(1 for l in lands if l in C_ONLY_LANDS)

    print(f"\n--- Mana Source Inventory ---")
    print(f"  U-producing lands: {u_sources}")
    print(f"  G-producing lands: {g_sources}")
    print(f"  Dual (U+G) lands: {both_sources}")
    print(f"  C-only lands: {c_only}")

    rock_flex = sum(1 for r in classified["rocks"] if r in ROCK_DEFS and ROCK_DEFS[r].get("flexible"))
    rock_c = sum(1 for r in classified["rocks"] if r in ROCK_DEFS and not ROCK_DEFS[r].get("flexible"))
    dork_count = sum(1 for r in classified["rocks"] if r in DORK_DEFS)
    print(f"  Flexible rocks (U/G): {rock_flex}")
    print(f"  Colorless rocks: {rock_c}")
    print(f"  Mana dorks: {dork_count}")

    recommended = round(36 + (avg_cmc - 3.0) * 2)
    print(f"\n--- Land Count Heuristic ---")
    print(f"  Avg CMC: {avg_cmc:.2f}")
    print(f"  Current lands: {len(lands)}")
    print(f"  Heuristic recommendation: ~{recommended} lands")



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
        compute_land_mana(name)

    mana_by_turn = {t: [] for t in range(1, NUM_TURNS + 1)}
    u_by_turn = {t: [] for t in range(1, NUM_TURNS + 1)}
    g_by_turn = {t: [] for t in range(1, NUM_TURNS + 1)}
    hand_land_counts = Counter()
    mulligan_attempts = Counter()

    zero_u_by_turn = {t: 0 for t in range(1, NUM_TURNS + 1)}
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
            total = max(p.total for p in points)
            u_avail = max(p.U + p.flexible for p in points)
            g_avail = max(p.G + p.flexible for p in points)

            mana_by_turn[t].append(total)
            u_by_turn[t].append(u_avail)
            g_by_turn[t].append(g_avail)

            if u_avail == 0:
                zero_u_by_turn[t] += 1
            if g_avail == 0:
                zero_g_by_turn[t] += 1

            # Commander: Zimone, Infinite Analyst {1}{G}{U} = 3 total, 1 U, 1 G.
            cmd_pips = {"generic": 1, "U": 1, "G": 1}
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

            # The turn's land drop entered tapped (a land a search spell put
            # onto the battlefield is not the land drop; the basic a Fabled
            # Passage played as the drop found is).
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
        "u_by_turn": u_by_turn,
        "g_by_turn": g_by_turn,
        "hand_land_counts": hand_land_counts,
        "mulligan_attempts": mulligan_attempts,
        "zero_u_by_turn": zero_u_by_turn,
        "zero_g_by_turn": zero_g_by_turn,
        "commander_castable_turn": commander_castable_turn,
        "commander_by_turn": commander_by_turn,
        "castable_spell_by_turn": castable_spell_by_turn,
        "curve_out_games": curve_out_games,
        "tapped_land_turns": tapped_land_turns,
    }


def print_results(stats: dict):
    total = NUM_GAMES

    print("\n" + "=" * 65)
    print(f"MONTE CARLO SIMULATION — EXPONENTIAL GROWTH ({NUM_GAMES:,} games, {NUM_TURNS} turns)")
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
    print(f"    Free mulligan used:  {mull.get(1, 0)/total*100:>5.1f}%")
    print(f"    Paid mulligan (->6): {mull.get(2, 0)/total*100:>5.1f}%")

    print(f"\n--- Dimension 2: Color Balance ---")
    print(f"\n  U and G available per turn (includes flexible):")
    print(f"  {'Turn':<6} {'U med':>7} {'U mean':>7} {'G med':>7} {'G mean':>7}")
    print(f"  {'-'*38}")
    for t in range(1, NUM_TURNS + 1):
        u_med = statistics.median(stats["u_by_turn"][t])
        u_mean = statistics.mean(stats["u_by_turn"][t])
        g_med = statistics.median(stats["g_by_turn"][t])
        g_mean = statistics.mean(stats["g_by_turn"][t])
        print(f"    T{t:<4} {u_med:>7.0f} {u_mean:>7.1f} {g_med:>7.0f} {g_mean:>7.1f}")

    print(f"\n  Color screw (0 sources of a color):")
    for t in range(2, NUM_TURNS + 1):
        u_pct = stats["zero_u_by_turn"][t] / total * 100
        g_pct = stats["zero_g_by_turn"][t] / total * 100
        print(f"    T{t}: 0 U = {u_pct:.1f}%, 0 G = {g_pct:.1f}%")

    print(f"\n--- Dimension 3: Curve Efficiency ---")
    print(f"\n  Commander castable (Zimone, {{1}}{{G}}{{U}}):")
    for t in range(2, NUM_TURNS + 1):
        count = stats["commander_by_turn"][t]
        print(f"    By T{t}: {count/total*100:.1f}%")

    print(f"\n  Curve-out rate (T1-T4): {stats['curve_out_games']/total*100:.1f}%")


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
    import export_simulation_results as exporter

    result = exporter.export_exponential_growth(metadata)
    if not exporter.validate_output(result, "exponential-growth"):
        raise ValueError("export_exponential_growth produced invalid simulation output")
    return result


def main():
    parser = argparse.ArgumentParser(
        description="Monte Carlo mana base simulation for Exponential Growth (Zimone)")
    parser.add_argument("--json", action="store_true",
                        help="Write simulation.json instead of console output")
    args = parser.parse_args()

    with open(DECK_FILE) as f:
        deck_data = json.load(f)
    with open(METADATA_FILE) as f:
        metadata = json.load(f)

    print("Building Exponential Growth decklist...")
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

    print_static_analysis(decklist, metadata, classified)

    n_workers = os.cpu_count() or 4
    chunk_size = NUM_GAMES // n_workers
    remainder = NUM_GAMES % n_workers
    chunks = [chunk_size + (1 if i < remainder else 0) for i in range(n_workers)]

    print(f"\nRunning {NUM_GAMES:,} games ({n_workers} workers)...")
    with multiprocessing.Pool(n_workers) as pool:
        results = pool.map(_run_chunk, [(decklist, metadata, n) for n in chunks])
    stats = merge_stats(results)

    print_results(stats)
    print("\n" + "=" * 65)


if __name__ == "__main__":
    main()
