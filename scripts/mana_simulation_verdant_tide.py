#!/usr/bin/env python3
"""Monte Carlo mana base simulation for Verdant Tide (Eladamri, Korvecdal).

Simulates 100,000 games measuring mana production and curve efficiency
turns 1-10 for the mono-green elfball decklist.

Commander: Eladamri, Korvecdal ({1}{G}{G}, CMC 3)

Key mechanic modeled: Eladamri lets you see and cast creatures from the
top of your library. Creature-on-top probability is tracked as a special
metric (topcast rate).

Lands: every land of the deck has its own entry in compute_land_mana, read
from its card; a land with no entry stops the run (ValueError naming the card
and this module) instead of being read as colourless, checked for every land
of the decklist before the first shuffle, whether or not a game draws it. A card is a land here
when its type line says Land, except a transform card, which is read by its
front face (Growing Rites of Itlimoc is an enchantment; a modal card's land
face, Garden of Freyalise, is played as a land). Stand-ins, each a stated
simplification:
- The Shire always enters tapped: a legendary creature (Eladamri, Marwyn) is
  not read for it (a floor).
- Three Tree City makes {C}; its {2} ability is not read (a floor).
- Nykthos, Shrine to Nyx makes one {G} (its devotion ability is not read).
- Elven Passage and Fabled Passage stand as lands that make {G}, untapped,
  and are never cracked.
- Garden of Freyalise always enters untapped (the 3 life is always paid).
The tapped-land-drop figure reads the turn's land drop, never a land a search
spell put onto the battlefield.

The turn's mana cards are cast from one pool in a fixed order (_try_cast_ramp),
each paid once, with a rock's or a found untapped Forest's mana added to that
pool as it resolves (legal casts, 2026-12-21). A ramp sorcery is not cast with
no Forest left in the library (owner-approved 2026-12-27).

Mana cards read below what the cards say (floors):
- Marwyn, the Nurturer makes one {G}, her printed power (her counters and the
  deck's power bonuses are not tracked).
- Circle of Dreams Druid counts the mana creatures out, herself included: not
  the deck's other creatures, its tokens or Badgermole Cub's land creature. The
  count is read at the turn's first point: a mana creature cast later that turn
  adds nothing to a Druid still unspent (three Forests and the Druid, Llanowar
  Elves cast on turn 4: three mana left; the cards allow four, which pay
  Skyshroud Claim).
- Badgermole Cub adds nothing the turn it is cast; from the next turn, one {G}
  for its land creature and one for each other mana creature.

Delighted Halfling's {G} is for legendary spells ("{T}: Add {C}." or "one mana
of any color. Spend this mana only to cast a legendary spell"): it pays the
{G} of Eladamri and of a card whose front face is legendary, and only the
generic part of any other card's cost, cast or counted as castable (can_pay).
The {G} figures count it as {G}: it pays Eladamri's. Convoke is not read (a
floor: a creature tapped for it pays nothing): the Halfling, a green creature,
could pay one {G} of Selfless Safewright that way.

The reading (spendable mana, owner-approved 2026-11-30): a turn's mana is read
at its points, after the land drop and after each mana card paid for, each the
pool left plus what entered this turn makes (a mana creature makes nothing
that turn); total and {G} take their own highest point, and Eladamri or a
spell counts as castable when one point pays.

Land-drop ranking (the module's choice): an untapped land before a tapped
one; among them a Forest, then The Shire, then Nykthos, then any other land
that makes {G} (Garden of Freyalise, and Elven Passage and Fabled Passage
under their kept readings), then Three Tree City and Rogue's Passage ({C}),
then the rest; equal ranks go by name, last name first. The mulligan bottoms
lands by the same ranking.

Generic takes {C}; then mana of one colour, in the order W, U, B, R, G; then
wider mana, the fewest colours first, among equals as they stand. Delighted
Halfling's {G} pays generic before any other {G}.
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
DECK_FILE = PROJECT_ROOT / "data" / "commanders" / "verdant-tide" / "deck.json"
METADATA_FILE = PROJECT_ROOT / "data" / "card-metadata.json"
JSON_OUTPUT = PROJECT_ROOT / "data" / "commanders" / "verdant-tide" / "simulation.json"

NUM_GAMES = 100_000
NUM_TURNS = 10

# --- Mana cost parser ---


def parse_mana_cost(mana_cost: str) -> dict:
    """Parse mana_cost string into pip breakdown.

    "{1}{G}{G}" -> {generic: 1, G: 2, total: 3}

    Split cards (//): parse first half only.
    """
    if "//" in mana_cost:
        mana_cost = mana_cost.split("//")[0].strip()

    result = {"generic": 0, "G": 0, "total": 0, "X": False}
    symbols = re.findall(r"\{([^}]+)\}", mana_cost)
    for sym in symbols:
        if sym == "X":
            result["X"] = True
        elif sym.isdigit():
            result["generic"] += int(sym)
        elif sym == "G":
            result["G"] += 1
        elif re.fullmatch(r"[WUBRG]/P", sym):
            pass  # A Phyrexian symbol is paid with 2 life: no mana (owner decision 2026-11-30).
        else:
            raise ValueError(
                f"mana_simulation_verdant_tide: {{{sym}}} in {mana_cost} is not priced here: this module reads "
                "numbers, {X}, G and Phyrexian symbols (2 life); "
                "a two-colour hybrid symbol is read in mana_simulation_perpetual_bloom.py")
    result["total"] = result["generic"] + result["G"]
    return result


# --- Rock definitions ---

ROCK_DEFS = {
    "Sol Ring":       {"cmc": 1, "C": 2, "burst": False},
    # DEC-1226: taps for {G}; its +1/+1 counter trigger (green spell cast,
    # Forest enters) is not modeled, so Marwyn's mana stays a floor.
    "Necklace of Girion": {"cmc": 3, "G": 1, "burst": False, "G_pips": 1},
}

# --- Mana dork definitions ---
# Dorks produce mana from the turn AFTER they're cast (summoning sickness).
# Priest of Titania and Elvish Archdruid scale with elf count; modeled as
# producing 2G (conservative average with 2-3 other elves in play).
# Circle of Dreams Druid and Badgermole Cub are read off the board (_dork_mana).

DORK_DEFS = {
    "Llanowar Elves":    {"cmc": 1, "pips": {"generic": 0, "G": 1}, "produces": 1},
    "Elvish Mystic":     {"cmc": 1, "pips": {"generic": 0, "G": 1}, "produces": 1},
    "Delighted Halfling": {"cmc": 1, "pips": {"generic": 0, "G": 1}, "produces": 1},
    "Priest of Titania":  {"cmc": 2, "pips": {"generic": 1, "G": 1}, "produces": 2},
    "Elvish Archdruid":  {"cmc": 3, "pips": {"generic": 1, "G": 2}, "produces": 2},
    "Badgermole Cub":    {"cmc": 2, "pips": {"generic": 1, "G": 1}},
    "Llanowar Tribe":    {"cmc": 3, "pips": {"generic": 0, "G": 3}, "produces": 3},
    "Circle of Dreams Druid": {"cmc": 3, "pips": {"generic": 0, "G": 3}},
    "Marwyn, the Nurturer": {"cmc": 3, "pips": {"generic": 2, "G": 1}, "produces": 1},
}

# The mana sources, beside the lands, a mulligan counts, in the keep and in the
# bottom decision: the rocks and the mana creatures, without the four a hand is
# not kept for (owner decision 2026-12-22).
KEEPABLE_SOURCES = (set(ROCK_DEFS) | set(DORK_DEFS)) - {
    "Badgermole Cub", "Llanowar Tribe", "Circle of Dreams Druid", "Marwyn, the Nurturer"}

# --- Sorcery ramp definitions ---
# "count": the Forests put onto the battlefield (one when absent). "to_hand":
# one more basic goes to the hand, or, with no land played this turn, is the
# land drop.

SORCERY_RAMP = {
    "Nature's Lore":  {"cmc": 2, "pips": {"generic": 1, "G": 1}, "fetch": "forest", "tapped": False},
    "Three Visits":   {"cmc": 2, "pips": {"generic": 1, "G": 1}, "fetch": "forest", "tapped": False},
    "Cultivate":      {"cmc": 3, "pips": {"generic": 2, "G": 1}, "fetch": "forest", "tapped": True,
                       "to_hand": True},
    "Skyshroud Claim": {"cmc": 4, "pips": {"generic": 3, "G": 1}, "fetch": "forest", "tapped": False, "count": 2},
}

# --- Land definitions ---

# "This land enters tapped." (Oran-Rief, Path of Ancestry); The Shire "enters
# tapped unless you control a legendary creature" (not read: a floor).
ALWAYS_TAPPED = {"Oran-Rief, the Vastwood", "Path of Ancestry", "The Shire"}


def land_enters_tapped(name: str) -> bool:
    """Whether a land enters tapped: those in ALWAYS_TAPPED do."""
    if name in ALWAYS_TAPPED:
        return True
    return False


def is_land_card(meta: dict) -> bool:
    """A land: its type line says Land, read by the front face for a transform
    card (a modal card's land face counts)."""
    type_line = meta.get("type_line", "")
    if meta.get("layout") == "transform":
        type_line = type_line.split("//")[0]
    return "Land" in type_line


# --- Mana pool ---


class ManaPool:
    """Tracks available G and C mana for mono-green.

    Simplified 2-bucket pool:
    - G: green mana sources
    - C: colorless-only mana sources
    ``halfling`` is the part of G that is Delighted Halfling's unspent mana.
    """

    def __init__(self):
        self.G = 0
        self.C = 0
        self.halfling = 0

    @property
    def total(self):
        return self.G + self.C

    def can_cast(self, pips: dict) -> bool:
        """Check if we can cast a spell with the given pip requirements."""
        need_G = pips.get("G", 0)
        need_generic = pips.get("generic", 0)
        if self.G < need_G:
            return False
        remaining_G = self.G - need_G
        return (remaining_G + self.C) >= need_generic

    def can_cast_without_halfling_green(self, pips: dict) -> bool:
        """can_cast, Delighted Halfling's mana paying generic costs only."""
        return self.G - self.halfling >= pips.get("G", 0) and self.can_cast(pips)

    def after_spending(self, pips: dict) -> "ManaPool":
        """Return a new ManaPool after spending pips. Assumes can_cast is True.
        Delighted Halfling's mana pays {G} last and a generic cost before any
        other {G}."""
        need_G = pips.get("G", 0)
        need_generic = pips.get("generic", 0)

        pool = ManaPool()
        pool.G = self.G - need_G
        pool.C = self.C

        # Spend generic from C first, then G
        from_C = min(pool.C, need_generic)
        pool.C -= from_C
        need_generic -= from_C
        pool.G -= need_generic

        halfling_for_G = max(0, need_G - (self.G - self.halfling))
        pool.halfling = max(0, self.halfling - halfling_for_G - need_generic)

        return pool


def can_pay(pool: ManaPool, pips: dict, meta: dict) -> bool:
    """Whether ``pool`` pays for the card: Delighted Halfling's mana pays the
    {G} of a legendary spell only, read off the type line's front face."""
    if "Legendary" in meta.get("type_line", "").split("//")[0]:
        return pool.can_cast(pips)
    return pool.can_cast_without_halfling_green(pips)


def compute_land_mana(name: str) -> tuple[int, int]:
    """Return (G, C) mana production for an untapped land. A land with no
    entry here stops the run."""

    if name in ("Forest", "Snow-Covered Forest"):
        return (1, 0)

    if name == "The Shire":
        return (1, 0)  # Legendary land, taps for G

    if name == "Oran-Rief, the Vastwood":
        return (1, 0)  # "{T}: Add {G}."

    if name == "Path of Ancestry":
        return (1, 0)  # Any color in the commander's color identity: {G}

    if name == "Three Tree City":
        return (0, 1)  # "{T}: Add {C}."; its {2} ability is not read (a floor)

    if name == "Nykthos, Shrine to Nyx":
        return (1, 0)  # Conservative: devotion activation yields G in mono-green

    if name in ("Rogue's Passage", "Wirewood Lodge"):
        return (0, 1)  # "{T}: Add {C}."

    if name == "Elven Passage":
        # Produces no mana itself; behold an Elf (21 in the 99) fetches an
        # untapped Snow-Covered Forest, so it plays as a G source.
        return (1, 0)

    if name == "Fabled Passage":
        # Sacrifices to fetch a Snow-Covered Forest, untapped once you
        # control 4+ lands — plays as a G source (DEC-569 alignment with
        # Elven Passage; slightly optimistic below 4 lands).
        return (1, 0)

    if name == "Disciple of Freyalise // Garden of Freyalise":
        # MDFC: Garden of Freyalise land face taps for G, untapped for
        # 3 life — the goldfish always pays. The creature face's draw
        # burst is outside the mana model.
        return (1, 0)

    raise ValueError(f"mana_simulation_verdant_tide: no land entry for {name}; "
                     "add one to compute_land_mana")


# --- Decklist builder ---


def build_decklist(deck_data: dict) -> list[str]:
    """Build 99-card decklist from deck JSON."""
    cards = []
    for card in deck_data["decklist"]:
        qty = card.get("quantity", 1)
        cards.extend([card["name"]] * qty)
    return cards


def classify_cards(decklist: list[str], metadata: dict) -> dict:
    """Classify each card as land, rock, or spell.

    Rocks include mana rocks and mana dorks (both are ramp). Lands as
    is_land_card reads them.
    """
    ramp_names = set(ROCK_DEFS) | set(DORK_DEFS)
    classified = {"lands": [], "rocks": [], "spells": []}
    for name in decklist:
        if name in ramp_names:
            classified["rocks"].append(name)
        elif is_land_card(metadata.get(name, {})):
            classified["lands"].append(name)
        else:
            classified["spells"].append(name)
    return classified


# --- Mulligan ---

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


# --- Game state ---


class GameState:
    def __init__(self, decklist: list[str], metadata: dict, land_set: set[str]):
        self.library = list(decklist)
        random.shuffle(self.library)
        self.hand: list[str] = []
        self.battlefield_lands: list[str] = []
        self.tapped_lands: set[int] = set()  # indices into battlefield_lands
        self.battlefield_rocks: list[str] = []
        self.battlefield_dorks: list[str] = []  # dorks on battlefield (summoning sick)
        self.dorks_active: list[str] = []  # dorks that can tap for mana this turn
        self.metadata = metadata
        self.land_set = land_set
        # Each turn's points: (the pool spendable then, the hand then).
        self.mana_per_turn: list[list[tuple[ManaPool, tuple[str, ...]]]] = []
        self.points: list[tuple[ManaPool, tuple[str, ...]]] = []
        self.mulligan_attempt = 0
        self.burst_rocks_active: dict[str, bool] = {}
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
        """Higher = play first. Untapped G-producing > utility lands."""
        tapped = land_enters_tapped(name)
        base = 0 if tapped else 10

        if name in ("Forest", "Snow-Covered Forest"):
            base += 5
        elif name == "The Shire":
            base += 4
        elif name == "Three Tree City":
            base += 1  # {C}: ranked as Rogue's Passage
        elif name == "Nykthos, Shrine to Nyx":
            base += 3  # High-value mana land in devotion-heavy deck
        elif name == "Rogue's Passage":
            base += 1
        elif compute_land_mana(name)[0]:
            # Any other land that makes {G} (Garden of Freyalise, and Elven
            # Passage and Fabled Passage under their kept readings) ranks
            # above a {C} land: an untapped one before Three Tree City and
            # Rogue's Passage.
            base += 2

        return base

    def _fetch_forest(self, enters_tapped: bool):
        """Fetch a Forest from library and put on battlefield."""
        targets = [i for i, c in enumerate(self.library) if c in ("Forest", "Snow-Covered Forest")]
        if targets:
            idx = targets[0]
            card = self.library.pop(idx)
            self.battlefield_lands.append(card)
            if enters_tapped:
                self.tapped_lands.add(len(self.battlefield_lands) - 1)

    def _dork_mana(self, name: str) -> int:
        """The {G} a mana creature adds this turn (module docstring)."""
        if name == "Circle of Dreams Druid":
            return len(self.battlefield_dorks)
        if name == "Badgermole Cub":
            return 1 + sum(1 for dork in self.dorks_active if dork != name)
        return DORK_DEFS[name]["produces"]

    def compute_mana_pool(self) -> ManaPool:
        """Calculate total available mana from untapped lands + rocks + dorks."""
        pool = ManaPool()

        # Lands
        for i, land in enumerate(self.battlefield_lands):
            if i in self.tapped_lands:
                continue
            g, c = compute_land_mana(land)
            pool.G += g
            pool.C += c

        # Standard rocks
        for rock in self.battlefield_rocks:
            rdef = ROCK_DEFS.get(rock)
            if rdef:
                if rdef["burst"]:
                    if self.burst_rocks_active.get(rock, False):
                        pool.C += rdef.get("C", 0)
                        pool.G += rdef.get("G", 0)
                else:
                    pool.G += rdef.get("G", 0)
                    pool.C += rdef.get("C", 0)

        # Active dorks (summoning sickness resolved)
        for dork in self.dorks_active:
            pool.G += self._dork_mana(dork)
        pool.halfling = self.dorks_active.count("Delighted Halfling")

        return pool

    def _point(self, pool: ManaPool):
        """Record a point of the turn: the pool spendable now and the hand."""
        snapshot = ManaPool()
        snapshot.G, snapshot.C, snapshot.halfling = pool.G, pool.C, pool.halfling
        self.points.append((snapshot, tuple(self.hand)))

    def play_turn(self):
        """Simulate one turn."""
        # Draw step, turn 1 included: the simulation models a four-player
        # free-for-all Commander game, in which no player skips the draw step
        # of their first turn (CR 103.8c).
        self.draw(1)

        # Untap all
        self.tapped_lands.clear()
        self.points = []
        for name in list(self.burst_rocks_active.keys()):
            self.burst_rocks_active[name] = False

        # Activate dorks from previous turn (summoning sickness resolved)
        self.dorks_active = list(self.battlefield_dorks)
        self.land_drop_idx = None

        # Play best land from hand
        hand_lands = [(self._land_play_priority(c), c) for c in self.hand if self._is_land(c)]
        hand_lands.sort(reverse=True)

        if hand_lands:
            _, land_name = hand_lands[0]
            self.hand.remove(land_name)
            tapped = land_enters_tapped(land_name)
            self.battlefield_lands.append(land_name)
            if tapped:
                self.tapped_lands.add(len(self.battlefield_lands) - 1)
            self.land_drop_idx = len(self.battlefield_lands) - 1

        # Point 0, then cast ramp from hand (a point after each card paid for)
        pool = self.compute_mana_pool()
        self._point(pool)
        self._try_cast_ramp(pool)

        # The turn's record: its points
        self.mana_per_turn.append(self.points)

    def _try_cast_ramp(self, pool: ManaPool):
        """Try to cast ramp from hand in priority order.

        Priority: Sol Ring > 1-CMC dorks > 2-CMC sorcery ramp > Badgermole
        Cub > Priest of Titania > the 3-CMC dorks > Cultivate > Skyshroud
        Claim > Necklace of Girion
        """
        priority_order = [
            ("rock", "Sol Ring"),
            ("dork", "Llanowar Elves"),
            ("dork", "Elvish Mystic"),
            ("dork", "Delighted Halfling"),
            ("sorcery_ramp", "Nature's Lore"),
            ("sorcery_ramp", "Three Visits"),
            ("dork", "Badgermole Cub"),
            ("dork", "Priest of Titania"),
            ("dork", "Elvish Archdruid"),
            ("dork", "Llanowar Tribe"),
            ("dork", "Circle of Dreams Druid"),
            ("dork", "Marwyn, the Nurturer"),
            ("sorcery_ramp", "Cultivate"),
            ("sorcery_ramp", "Skyshroud Claim"),
            ("rock", "Necklace of Girion"),
        ]

        for ramp_type, name in priority_order:
            if name not in self.hand:
                continue
            meta = self.metadata.get(name, {})

            if ramp_type == "rock":
                rdef = ROCK_DEFS[name]
                g_pips = rdef.get("G_pips", 0)
                rock_pips = {"generic": rdef["cmc"] - g_pips, "G": g_pips}
                if can_pay(pool, rock_pips, meta):
                    self.hand.remove(name)
                    self.battlefield_rocks.append(name)
                    pool = pool.after_spending(rock_pips)
                    if rdef["burst"]:
                        self.burst_rocks_active[name] = True
                    # The rock's own mana joins what is left; what was spent
                    # stays spent (one pool for the turn's mana cards).
                    pool.G += rdef.get("G", 0)
                    pool.C += rdef.get("C", 0)
                    self._point(pool)

            elif ramp_type == "dork":
                ddef = DORK_DEFS[name]
                pips = ddef["pips"]
                if can_pay(pool, pips, meta):
                    pool = pool.after_spending(pips)
                    self.hand.remove(name)
                    self.battlefield_dorks.append(name)
                    # Dorks have summoning sickness — mana available next turn
                    self._point(pool)

            elif ramp_type == "sorcery_ramp":
                sramp = SORCERY_RAMP[name]
                pips = sramp["pips"]
                if any(c in ("Forest", "Snow-Covered Forest") for c in self.library) and can_pay(pool, pips, meta):
                    pool = pool.after_spending(pips)
                    self.hand.remove(name)
                    found = len(self.battlefield_lands)
                    for _ in range(sramp.get("count", 1)):
                        self._fetch_forest(sramp["tapped"])
                    if sramp.get("to_hand") and self.land_drop_idx is None:
                        # Cultivate, no land played this turn: the basic it puts
                        # into the hand is the land drop (untapped).
                        before = len(self.battlefield_lands)
                        self._fetch_forest(False)
                        if len(self.battlefield_lands) > before:
                            self.land_drop_idx = before
                    elif sramp.get("to_hand"):
                        # Cultivate after the land drop: the second basic goes
                        # to the hand.
                        extra = next((c for c in self.library if c in ("Forest", "Snow-Covered Forest")), None)
                        if extra is not None:
                            self.library.remove(extra)
                            self.hand.append(extra)
                    for idx in range(found, len(self.battlefield_lands)):
                        # Each untapped Forest that entered adds its mana for
                        # the next card this turn.
                        if idx not in self.tapped_lands:
                            g, c = compute_land_mana(self.battlefield_lands[idx])
                            pool.G += g
                            pool.C += c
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
    ramp_cards = set(ROCK_DEFS) | set(DORK_DEFS) | set(SORCERY_RAMP)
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
        if can_pay(pool, pips, meta):
            castable.append(card)
    return castable


# --- Simulation ---


def run_simulation(decklist: list[str], metadata: dict, num_games: int = NUM_GAMES) -> dict:
    """Run num_games simulations and collect stats."""
    land_set = {name for name in set(decklist) if is_land_card(metadata.get(name, {}))}
    # Every land has an entry in the land tables: one with none stops the run,
    # before the first shuffle, whether or not a game draws it.
    for name in sorted(land_set):
        compute_land_mana(name)

    mana_by_turn = {t: [] for t in range(1, NUM_TURNS + 1)}
    g_by_turn = {t: [] for t in range(1, NUM_TURNS + 1)}
    hand_land_counts = Counter()
    mulligan_attempts = Counter()

    zero_g_by_turn = {t: 0 for t in range(1, NUM_TURNS + 1)}

    commander_castable_turn = []
    commander_by_turn = {t: 0 for t in range(1, NUM_TURNS + 1)}

    castable_spell_by_turn = {t: 0 for t in range(1, NUM_TURNS + 1)}
    curve_out_games = 0

    tapped_land_turns = {1: 0, 2: 0}

    # Eladamri-specific: creature on top of library after each turn
    creature_on_top_by_turn = {t: 0 for t in range(1, NUM_TURNS + 1)}

    for _ in range(num_games):
        state = commander_mulligan(decklist, metadata, land_set)
        mulligan_attempts[state.mulligan_attempt] += 1
        hand_land_counts[state.count_lands_in_hand()] += 1

        cmd_cast_turn = None
        cast_every_turn = True

        for t in range(1, NUM_TURNS + 1):
            state.play_turn()

            # The turn's points: total and {G} each at their highest point;
            # a cost is checked at one point.
            points = state.mana_per_turn[-1]
            total_mana = max(pool.total for pool, _ in points)
            g_avail = max(pool.G for pool, _ in points)

            mana_by_turn[t].append(total_mana)
            g_by_turn[t].append(g_avail)

            if g_avail == 0:
                zero_g_by_turn[t] += 1

            # Commander: Eladamri, Korvecdal {1}{G}{G}
            cmd_pips = {"generic": 1, "G": 2}
            if cmd_cast_turn is None and any(pool.can_cast(cmd_pips) for pool, _ in points):
                cmd_cast_turn = t
                commander_by_turn[t] += 1

            castable = any(can_cast_from_hand(state, pool, hand) for pool, hand in points)
            if castable:
                castable_spell_by_turn[t] += 1
            elif t <= 4:
                cast_every_turn = False

            # The turn's land drop entered tapped (a land a search spell put
            # onto the battlefield is not the land drop).
            if t <= 2 and state.land_drop_idx is not None and state.land_drop_idx in state.tapped_lands:
                tapped_land_turns[t] += 1

            # Check creature on top of library (Eladamri topcast ability)
            if state.library:
                top_card = state.library[-1]
                top_meta = metadata.get(top_card, {})
                top_type = top_meta.get("type_line", "")
                if "Creature" in top_type:
                    creature_on_top_by_turn[t] += 1

        if cmd_cast_turn is not None:
            commander_castable_turn.append(cmd_cast_turn)
            for future_t in range(cmd_cast_turn + 1, NUM_TURNS + 1):
                commander_by_turn[future_t] += 1

        if cast_every_turn:
            curve_out_games += 1

    return {
        "mana_by_turn": mana_by_turn,
        "g_by_turn": g_by_turn,
        "hand_land_counts": hand_land_counts,
        "mulligan_attempts": mulligan_attempts,
        "zero_g_by_turn": zero_g_by_turn,
        "commander_castable_turn": commander_castable_turn,
        "commander_by_turn": commander_by_turn,
        "castable_spell_by_turn": castable_spell_by_turn,
        "curve_out_games": curve_out_games,
        "tapped_land_turns": tapped_land_turns,
        "creature_on_top_by_turn": creature_on_top_by_turn,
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


# --- Main ---


def main():
    parser = argparse.ArgumentParser(
        description="Monte Carlo mana base simulation for Verdant Tide (Eladamri)")
    parser.add_argument("--json", action="store_true",
                        help="Write simulation.json instead of console output")
    args = parser.parse_args()

    with open(DECK_FILE) as f:
        deck_data = json.load(f)
    with open(METADATA_FILE) as f:
        metadata = json.load(f)

    print("Building Verdant Tide decklist...")
    decklist = build_decklist(deck_data)
    print(f"Decklist: {len(decklist)} cards")

    classify_cards(decklist, metadata)

    if args.json:
        import export_simulation_results as exporter
        result = exporter.export_verdant_tide(metadata)
        if not exporter.validate_output(result, "verdant-tide"):
            raise ValueError("export_verdant_tide produced invalid simulation output")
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
    for t in [2, 3, 4]:
        med = statistics.median(stats["mana_by_turn"][t])
        print(f"  T{t} median mana: {med:.0f}")

    mull = stats["mulligan_attempts"]
    print(f"  Kept first hand: {mull.get(0, 0)/total*100:.1f}%")

    cmd_by_t2 = stats["commander_by_turn"][2] / total * 100
    cmd_by_t3 = stats["commander_by_turn"][3] / total * 100
    print(f"  Commander by T2: {cmd_by_t2:.1f}%")
    print(f"  Commander by T3: {cmd_by_t3:.1f}%")

    if stats["commander_castable_turn"]:
        med = statistics.median(stats["commander_castable_turn"])
        print(f"  Commander median turn: {med:.1f}")

    print(f"\n  Creature on top of library (Eladamri topcast rate):")
    for t in [1, 2, 3, 4, 5]:
        pct = stats["creature_on_top_by_turn"][t] / total * 100
        print(f"    T{t}: {pct:.1f}%")


if __name__ == "__main__":
    main()
