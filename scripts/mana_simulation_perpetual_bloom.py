#!/usr/bin/env python3
"""Monte Carlo mana base simulation for Perpetual Bloom (Kwia Vigorbloom).

Simulates 100,000 games measuring Selesnya (G/W) mana production and Kwia
Vigorbloom castability across turns 1-10.

Commander: Kwia Vigorbloom — {3}{G}{W}{W} (MV 6), the cast target. The
commander metric of interest is the first turn the {3}{G}{W}{W} cost is payable
from the mana spendable at one point of that turn (below).

This is a thin colored-mana sim (no bespoke engine-readiness block), built from
the stampede-acres module: the exporter calls `_export_colored`, which consumes
the standard stats keys (mana / color / commander castability / curve /
tapped-land). Life gain, Kwia's Lotus tokens, +1/+1 counters and the combo
lines are out of scope here; the combo lines are read by the shared goldfish in
`export_simulation_results.py`.

One change from the template's turn loop, needed for a six-mana commander fed
by sixteen mana cards: the turn's mana cards are cast from one pool in a fixed
order (rocks, land-search sorceries, Utopia Sprawl, mana creatures), each paid
once, with a rock's or a fetched untapped land's mana added to that pool as it
resolves (the template refilled the pool before each group, so one mana could
pay for several cards, until it took this one pool on 2026-12-21).

Generic takes {C}; then the mana that is for some spells only (Plaza of
Heroes', Delighted Halfling's, and the Sage's for a creature spell); then mana
of one colour, in the order W, U, B, R, G; then wider mana, the fewest colours
first, among equals as they stand. Known limit: what a payment leaves stands
in that order, so a hybrid symbol paid later takes the first mana that fits in
it; no payment looks ahead to the next cost.

The mana of Transdimensional Bovine and of Somberwald Sage is each all of one
colour, chosen when a coloured or hybrid symbol first needs it (no symbol
takes it where the rest pays them all), and stays that colour. The choice does
not look ahead either, so some legal sequences are missed (reads low): from a
Forest, a Plains and the Bovine, {1}{G} takes the Forest and the Plains, and
{G}{W} is then not payable (the cards: the Forest and one green mana of the
Bovine's pay the first, the Plains and the other green one the second).

A hybrid symbol ({G/W}, Mikey & Leo, Chaos & Order) is one mana that either of its colours pays (the
fleet's other mana simulations with a cost parser read it the same way or stop on it;
titan-convergence's has none). Any symbol this parser does not price stops it.

The turn's record is read at its points (spendable mana, 2026-12-21): after the
land drop, and after each mana card paid for, the pool left plus what the new
card makes this turn. Total and each colour: their highest point; Kwia and "a
spell castable": payable at one point, from that point's pool and hand.

Manabase model (34 lands; oracle text from the local Scryfall mirror):
- 10 basics: Forest x4, Plains x6.
- Untapped G/W: Command Tower, Temple Garden (pay 2 life: free in a goldfish,
  the fleet precedent), Brushland (pain), Horizon Canopy (pay 1 life),
  Bountiful Promenade (untapped with two or more opponents: always in the
  four-player pod), Mana Confluence and Forbidden Orchard (any color), Wooded
  Bastion (a filter: counted as one G/W mana, as in stampede-acres; it needs
  another G/W mana for its {G/W}).
- Plaza of Heroes: {C}, or any color for a legendary spell (Kwia is one): {G}
  or {W} for such a spell, {C} for any other.
- Enters-tapped rules from the oracle text: Overgrown Farmland (unless two or
  more other lands), Razorverge Thicket (unless two or fewer other lands),
  Sunpetal Grove (unless a Forest or a Plains), Castle Ardenvale (unless a
  Plains), Canopy Vista (unless two or more basic lands). Temple Garden and
  Canopy Vista are Forest Plains.
- Conditional colors: Hushwood Verge makes {G}, and {W} only with a Forest or a
  Plains; Gathering Place makes {C}, and {G} or {W} only on the turn it entered
  or with a basic land. Both are read at the turn's first point: a Forest or
  Plains a search puts onto the battlefield later that turn does not give an
  unspent Verge its {W} that turn (a floor: Boseiju, Hushwood Verge and
  Winding Canyons, Three Visits finding Temple Garden on turn 3 reads {W} 1;
  the cards allow 2).
- Fetches (Windswept Heath, Verdant Catacombs, Flooded Strand, Prismatic
  Vista) are modeled as untapped G/W sources, the union of what each finds in
  this deck (each reaches a basic Forest or Plains, and each but Prismatic
  Vista, which finds only a basic, also Temple Garden or Canopy Vista, a G/W
  land); as in the fleet's other sims they do not take the land from the
  library. For the conditions above a fetch counts as the basic land it can
  find (Heath and Vista: Forest or Plains; Catacombs: Forest; Strand:
  Plains).
- Mono / colorless utility: Boseiju, Who Endures {G}; Eiganjo, Seat of the
  Empire {W}; Winding Canyons and Gavony Township {C}.
- Every land of the deck has its own entry (LAND_COLORS, or a branch of
  compute_land_sources for the conditional ones); a land with no entry stops
  the run (ValueError naming the card and this module) instead of being read
  as colourless, checked for every land of the decklist before the first
  shuffle, whether or not a game draws it.
- Two spell // land cards as backup lands (DEC-471, the tidal-legion pattern):
  Witch Enchanter // Witch-Blessed Meadow ({W}; untapped when the pilot pays 3
  life, which it does with fewer than six lands down and 13 or more life,
  otherwise tapped) and Bala Ged Recovery // Bala Ged Sanctuary ({G}, always
  tapped). They count as lands for mulligans and land drops but are played
  only when the hand has no other land; in the hand they are castable
  spells, and classify_cards keeps them as spells.

Ramp model:
- Rocks, mana from the turn they enter: Sol Ring ({C}{C}), Arcane Signet (G/W).
- Utopia Sprawl ({G}) enchants a Forest-typed land on the battlefield (a fetch
  that can find a Forest counts); the chosen color is {W}, Kwia's double pip.
  It adds {W} on each turn the enchanted land is untapped, from the next
  turn on; the turn it is cast, its {W} is not counted (a floor).
- Three Visits ({1}{G}) puts a Forest card onto the battlefield: Temple
  Garden, Canopy Vista (tapped unless two basics) or a Forest; one that
  enters untapped first, then the one that adds a colour the lands lack, then
  the one with more colours (Temple Garden, while it is in the library, wins
  every time; putting first a tapped Canopy Vista that adds {W} changed no
  game by turn 4 in 20,000).
- Mana creatures, mana from the turn after they enter: Birds of Paradise (G/W),
  Avacyn's Pilgrim ({W}), Llanowar Elves, Elvish Mystic and Fyndhorn Elves
  ({G}), Delighted Halfling ({G} or {W} for a legendary spell, else {C}),
  Transdimensional Bovine (two mana of any one color), Somberwald Sage (three
  mana of any one color, for creature spells only: Kwia is a creature). Bloom
  Tender and Faeburrow Elder make one mana of each color among the permanents
  this sim tracks: Tender {G} (itself), {W} too only with Faeburrow Elder out;
  Elder {G}{W} (itself).
- Jadzia Dax, Living Legacy ({1}{G}): at the beginning of each first main phase
  after the turn she is cast, a +1/+1 counter, then {G} for each counter: 1 the
  next turn, 2 the turn after, and so on.

The land drop ranks Plaza of Heroes as a land of {C}: after every untapped land
of a colour, before every land that enters tapped; the two spell // land cards
alone rank below them all, tapped or not (an untapped Witch-Blessed Meadow is
played after Plaza). Reads low where its colour is the one a legendary spell
needs: from Plaza, Forest and Liliana the Faultless ({W}, the deck's one
legendary one-drop) turn 1 plays the Forest and has no castable spell. A paid
mulligan that puts a land on the bottom goes by the same order: those two cards
first, and Plaza before any other untapped land of a colour.

A mulligan counts lands and rocks as mana sources: Plaza of Heroes is one;
Delighted Halfling, as every mana creature, is not.

Not modeled (the numbers read low for these):
- Kwia's Lotus tokens, life gain and every +1/+1 counter but Jadzia's own.
- Prosperous Innkeeper's Treasure: this sim has no one-shot mana; the
  Innkeeper is not cast.
- Green Sun's Zenith (a tutor: it puts a mana creature onto the battlefield)
  and every other tutor and draw.
- White permanents that are not mana cards (Soul Warden and the like): Bloom
  Tender's {W} counts only Faeburrow Elder.
- The Great Henge's "{T}: Add {G}{G}": it is never cast here.
- Plaza of Heroes' "{T}: Add one mana of any color among legendary permanents
  you control": Jadzia, the one the sim casts, would give {G} for any spell.
- Radagast of Rhosgobel's {2} off the first creature spell each turn (Kwia
  included, at {1}{G}{W}{W}): he is not a mana card and is never cast here.

Reads high:
- Delighted Halfling's and Plaza of Heroes' mana, a colour only for a
  legendary spell, counts toward the colour figures as {G} or {W}, and
  Plaza's toward the colours the lands make when Three Visits ranks what it
  finds (which changes no choice between this deck's Forest cards).
- Utopia Sprawl in the hand counts as a castable spell wherever {G} is
  payable, with no Forest out for it too.
- Somberwald Sage's mana, for creature spells only, pays for nothing else but
  counts toward the mana totals and the colour figures.
- Fetchlands stay on the battlefield as a land that can stand, on every
  later turn, for any basic they could find (whichever the next condition
  needs), and take nothing from the library.
- Land searches (Three Visits) take their target from the library but do
  not shuffle it: the remaining cards keep their order, so the cards a paid
  mulligan put on the bottom stay there (one of them can itself be the
  search's target).
- Life payments are free (only Witch-Blessed Meadow's 3 is tracked, for its
  pay-life rule).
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
from collections.abc import Collection
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
METADATA_FILE = PROJECT_ROOT / "data" / "card-metadata.json"
JSON_OUTPUT = PROJECT_ROOT / "data" / "commanders" / "perpetual-bloom" / "simulation.json"

NUM_GAMES = 100_000
NUM_TURNS = 10


# --- Mana cost parser ---

def parse_mana_cost(mana_cost: str) -> dict:
    """Pips of a front face's cost. A two-colour hybrid symbol ({G/W}, Mikey &
    Leo, Chaos & Order) is one mana that either of its colours pays, listed in
    "hybrid" as the set of its colours."""
    result = {"generic": 0, "W": 0, "U": 0, "B": 0, "R": 0, "G": 0, "hybrid": [], "total": 0, "X": False}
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
        elif re.fullmatch(r"[WUBRG]/[WUBRG]", sym):
            result["hybrid"].append(frozenset(sym.split("/")))
        elif re.fullmatch(r"[WUBRG]/P", sym):
            # A Phyrexian symbol is paid with 2 life:
            # no mana (owner decision 2026-11-30).
            pass
        else:
            raise ValueError(
                f"mana_simulation_perpetual_bloom: {{{sym}}} in {mana_cost} is not priced here: this module reads "
                "numbers, {X}, W, U, B, R and G, two-colour hybrid symbols and Phyrexian symbols (2 life)")
    result["total"] = (result["generic"] + result["W"] + result["U"]
                       + result["B"] + result["R"] + result["G"] + len(result["hybrid"]))
    return result


GW = frozenset({"G", "W"})
COLORLESS = frozenset({"C"})
SYMBOLS = frozenset("WUBRGC")

# A mana is the set of the colours it may be. Beside them the set can hold the
# name of a card whose mana of a turn is all of one colour, while that colour
# is open (ONE_COLOUR); CREATURES_ONLY, on mana for creature spells only; and
# LEGENDS_ONLY, on mana that is {C} for any spell but a legendary one.
CREATURES_ONLY = "creature spells only"
LEGENDS_ONLY = "a colour for legendary spells only"
RESTRICTED = frozenset({CREATURES_ONLY, LEGENDS_ONLY})
ONE_COLOUR = ["Transdimensional Bovine", "Somberwald Sage"]

# --- Rock definitions ---

ROCK_DEFS = {
    "Sol Ring":       {"cmc": 1, "colors": frozenset({"C"}), "count": 2},
    "Arcane Signet":  {"cmc": 2, "colors": GW, "count": 1},
}


# --- Ramp spell definitions ---

RAMP_DEFS = {
    "Three Visits":  {"mana_cost": "{1}{G}", "fetch_type": "forest_typed"},
}

# Utopia Sprawl: enchant Forest; adds one mana of the chosen color whenever the
# enchanted Forest is tapped for mana. The chosen color is {W}.
SPRAWL = "Utopia Sprawl"
SPRAWL_COLOR = frozenset({"W"})


# --- Mana dork definitions (creatures that make mana) ---

DORK_DEFS = {
    "Birds of Paradise":       [GW],                    # one mana of any color
    "Avacyn's Pilgrim":        [frozenset({"W"})],
    "Llanowar Elves":          [frozenset({"G"})],
    "Elvish Mystic":           [frozenset({"G"})],
    "Fyndhorn Elves":          [frozenset({"G"})],
    # {C}, or one mana of any color for a legendary spell.
    "Delighted Halfling":      [GW | {LEGENDS_ONLY}],
    # Two mana of any one color.
    "Transdimensional Bovine": [GW | {"Transdimensional Bovine"}] * 2,
    # Three mana of any one color, for creature spells only (Kwia is a creature).
    "Somberwald Sage":         [GW | {"Somberwald Sage", CREATURES_ONLY}] * 3,
}
# One mana of each color among permanents you control.
VIVID_DORKS = {"Bloom Tender", "Faeburrow Elder"}
# At the beginning of your first main phase: a +1/+1 counter, then {G} per counter.
JADZIA = "Jadzia Dax, Living Legacy"
DORK_NAMES = set(DORK_DEFS) | VIVID_DORKS | {JADZIA}
# Casting order among mana creatures of one mana value.
DORK_ORDER = [
    "Birds of Paradise", "Avacyn's Pilgrim", "Delighted Halfling", "Llanowar Elves",
    "Elvish Mystic", "Fyndhorn Elves", JADZIA, "Bloom Tender", "Somberwald Sage",
    "Faeburrow Elder", "Transdimensional Bovine",
]


def dork_sources(name: str, board: dict, turns_ready: int = 1) -> list[frozenset]:
    """Mana sources a dork produces this turn. `turns_ready`: the turns it has
    been able to make mana, this one included (Jadzia's counters)."""
    if name in DORK_DEFS:
        return list(DORK_DEFS[name])
    if name in VIVID_DORKS:
        # WUBRG order, not set order (DEC-1115).
        return [frozenset({c}) for c in "WUBRG" if c in board["permanent_colors"]]
    if name == JADZIA:
        return [frozenset({"G"})] * turns_ready
    return []


# --- Land tables ---

BASIC_LANDS = {"Plains", "Island", "Swamp", "Mountain", "Forest"}

# Lands with a Forest or Plains basic land type.
FOREST_TYPED = {"Forest", "Temple Garden", "Canopy Vista"}
PLAINS_TYPED = {"Plains", "Temple Garden", "Canopy Vista"}

# Fetchlands: the basic land types each can find (it counts as that basic land
# for the conditions of the other lands).
FETCH_BASICS = {
    "Windswept Heath":   {"Forest", "Plains"},
    "Verdant Catacombs": {"Forest"},
    "Flooded Strand":    {"Plains"},
    "Prismatic Vista":   {"Forest", "Plains"},
}

# Slow land: enters tapped unless you control two or more other lands.
SLOW_LANDS = {"Overgrown Farmland"}
# Fast land: enters tapped unless you control two or fewer other lands.
FAST_LANDS = {"Razorverge Thicket"}
# Check lands: enter tapped unless you control a land of one of these types.
CHECK_LANDS = {
    "Sunpetal Grove":   {"Forest", "Plains"},
    "Castle Ardenvale": {"Plains"},
}
# Battle land: enters tapped unless you control two or more basic lands.
BATTLE_LANDS = {"Canopy Vista"}

# MDFC spell//land backup lands (DEC-471, the tidal-legion pattern). Their front
# faces are a creature and a sorcery, so is_land_card() excludes them from the
# land pool — run_simulation() adds them back explicitly. They are only played
# as a land when the hand has no other land drop (lowest play priority), and
# they stay spells in classify_cards. Witch-Blessed Meadow reads "As this land
# enters, you may pay 3 life. If you don't, it enters tapped."; Bala Ged
# Sanctuary reads "This land enters tapped."
MDFC_PAY_LIFE_LANDS: set[str] = {"Witch Enchanter // Witch-Blessed Meadow"}
MDFC_TAPPED_LANDS: set[str] = {"Bala Ged Recovery // Bala Ged Sanctuary"}
MDFC_LANDS = MDFC_PAY_LIFE_LANDS | MDFC_TAPPED_LANDS

# Pay-life untapped policy: pay 3 while the mana base is still developing
# (fewer than PAY_LIFE_DEV_LANDS lands already down) and life stays above
# PAY_LIFE_FLOOR; otherwise enter tapped for free. The sim models no incoming
# damage, so the floor never binds from 40 starting life — it documents the
# real-game rule for future damage-aware extensions.
PAY_LIFE_COST = 3
PAY_LIFE_FLOOR = 10
PAY_LIFE_DEV_LANDS = 6

LAND_COLORS: dict[str, frozenset] = {
    # Basics
    "Plains": frozenset({"W"}),
    "Forest": frozenset({"G"}),

    # G/W duals, all untapped once their condition is met (see land_enters_tapped)
    "Temple Garden":       GW,   # shock: pay 2 life (free in a goldfish)
    "Canopy Vista":        GW,
    "Razorverge Thicket":  GW,
    "Brushland":           GW,   # also {C}; the colored mode deals 1 damage
    "Horizon Canopy":      GW,   # pay 1 life
    "Sunpetal Grove":      GW,
    "Overgrown Farmland":  GW,
    "Bountiful Promenade": GW,   # untapped with two or more opponents
    "Wooded Bastion":      GW,   # filter; see the module docstring

    # Any color, or the commander's colors
    "Command Tower":     GW,
    "Mana Confluence":   GW,
    "Forbidden Orchard": GW,
    "Plaza of Heroes":   GW | {LEGENDS_ONLY},   # {C}, or any color for a legendary spell

    # Fetches: the union of what each finds in G/W (see FETCH_BASICS)
    "Windswept Heath":   GW,
    "Verdant Catacombs": GW,
    "Flooded Strand":    GW,
    "Prismatic Vista":   GW,

    # Mono utility lands
    "Boseiju, Who Endures":        frozenset({"G"}),
    "Eiganjo, Seat of the Empire": frozenset({"W"}),
    "Castle Ardenvale":            frozenset({"W"}),
    "Winding Canyons":             COLORLESS,
    "Gavony Township":             COLORLESS,

    # MDFC land faces (backup lands, see MDFC_LANDS)
    "Witch Enchanter // Witch-Blessed Meadow": frozenset({"W"}),
    "Bala Ged Recovery // Bala Ged Sanctuary": frozenset({"G"}),
}


def land_types(name: str) -> set[str]:
    """The Forest and Plains types a land has; a fetch has those of the basic it finds."""
    if name in FETCH_BASICS:
        return set(FETCH_BASICS[name])
    return ({"Forest"} if name in FOREST_TYPED else set()) | ({"Plains"} if name in PLAINS_TYPED else set())


def is_basic_land(name: str) -> bool:
    return name in BASIC_LANDS or name in FETCH_BASICS


def land_enters_tapped(name: str, battlefield_lands: list[str], life: int = 40) -> bool:
    """The new land is not on the battlefield yet."""
    if name in MDFC_TAPPED_LANDS:
        return True
    # MDFC pay-life land: enters untapped iff the pilot pays 3 life, which
    # they do while still developing and comfortably above the life floor.
    if name in MDFC_PAY_LIFE_LANDS:
        pays = (life - PAY_LIFE_COST >= PAY_LIFE_FLOOR
                and len(battlefield_lands) < PAY_LIFE_DEV_LANDS)
        return not pays
    if name in SLOW_LANDS:
        return len(battlefield_lands) < 2
    if name in FAST_LANDS:
        return len(battlefield_lands) > 2
    if name in CHECK_LANDS:
        return not any(land_types(land) & CHECK_LANDS[name] for land in battlefield_lands)
    if name in BATTLE_LANDS:
        return sum(1 for land in battlefield_lands if is_basic_land(land)) < 2
    return False


def compute_land_sources(name: str, battlefield_lands: list[str],
                         entered_this_turn: bool = False) -> list[frozenset]:
    if name == "Hushwood Verge":
        # {G}; {W} only if you control a Forest or a Plains.
        if any(land_types(land) for land in battlefield_lands):
            return [GW]
        return [frozenset({"G"})]
    if name == "Gathering Place":
        # {C}; {G} or {W} only if it entered this turn or you control a basic land.
        if entered_this_turn or any(is_basic_land(land) for land in battlefield_lands):
            return [GW]
        return [frozenset({"C"})]
    if name in LAND_COLORS:
        return [LAND_COLORS[name]]
    raise ValueError(f"mana_simulation_perpetual_bloom: no land entry for {name}; "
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

    def _allocate(self, pips: dict, types: Collection[str] = ()) -> tuple[bool, list[frozenset] | None]:
        """``types``: the words of the spell's type line, "Creature" and
        "Legendary" read here.

        Mana all of one colour pays no symbol where the rest pays them all,
        and its colour stays open (generic that leaves one of it leaves plain
        mana); else it is taken as white, then green, the Sage's before the
        Bovine's, and what is left of it is of that colour."""
        generic = pips.get("generic", 0)
        total_needed = sum(pips.get(c, 0) for c in "WUBRG") + generic + len(pips.get("hybrid", []))
        spendable = [COLORLESS | {LEGENDS_ONLY} if LEGENDS_ONLY in s and "Legendary" not in types else s
                     for s in self.sources if CREATURES_ONLY not in s or "Creature" in types]
        if len(spendable) < total_needed:
            return False, None
        cards = [name for name in ONE_COLOUR if any(name in s for s in spendable)]
        for colours in itertools.product(("", "W", "G"), repeat=len(cards)):
            taken = dict(zip(cards, colours))
            pool = []
            for s in spendable:
                name = next((name for name in cards if name in s), None)
                if name:
                    s = s - SYMBOLS if not taken[name] else s - GW - {name} | {taken[name]}
                pool.append(s)
            available = self._pay_symbols(pool, pips)
            if available is None:
                continue
            available = [s if s & SYMBOLS else s | GW for s in available]
            # Generic mana, in the module docstring's order.
            available.sort(key=self._generic_order)
            available = [(s | GW) - COLORLESS if LEGENDS_ONLY in s else s for s in available[generic:]]
            for name in cards:
                if sum(1 for s in available if name in s) == 1:
                    available = [s - {name} for s in available]
            return True, available + [s for s in self.sources if CREATURES_ONLY in s and "Creature" not in types]
        return False, None

    @staticmethod
    def _generic_order(source: frozenset) -> tuple:
        colours = source & SYMBOLS
        if source & RESTRICTED:
            return 1, 0, 0
        if colours == COLORLESS:
            return 0, 0, 0
        return 2, len(colours), "WUBRG".index(*colours) if len(colours) == 1 else 0

    @staticmethod
    def _pay_symbols(sources: list[frozenset], pips: dict) -> list[frozenset] | None:
        needed = {c: pips.get(c, 0) for c in "WUBRG"}
        hybrid = pips.get("hybrid", [])
        available = list(sources)

        def width(source):
            return len(source & SYMBOLS), bool(source & RESTRICTED)

        for _ in range(sum(needed.values())):
            best_color = None
            best_ratio = float("inf")
            for color in "WUBRG":
                if needed[color] <= 0:
                    continue
                supply = sum(1 for s in available if color in s)
                if supply == 0:
                    return None
                ratio = supply / needed[color]
                if ratio < best_ratio:
                    best_ratio = ratio
                    best_color = color

            if best_color is None:
                break

            best_idx = None
            best_flex = (float("inf"),)
            for i, s in enumerate(available):
                if best_color in s and width(s) < best_flex:
                    best_idx = i
                    best_flex = width(s)

            if best_idx is None:
                return None
            available.pop(best_idx)
            needed[best_color] -= 1

        if any(v > 0 for v in needed.values()):
            return None

        # Hybrid symbols after the coloured pips: each takes the narrowest
        # source that makes one of its colours.
        # Greedy, but it cannot refuse a payable cost of this deck's cards: the only hybrid pair a
        # green-white deck holds is {G/W}, where greedy is exact. On raw sources {G}, {G}, {R} it would
        # refuse {R/G}{G}{G/W}, which is payable (this module reads a Mountain as {C}).
        for colours in hybrid:
            fits = [i for i, s in enumerate(available) if s & colours]
            if not fits:
                return None
            available.pop(min(fits, key=lambda i: width(available[i])))
        return available

    def can_cast(self, pips: dict, types: Collection[str] = ()) -> bool:
        ok, _ = self._allocate(pips, types)
        return ok

    def after_spending(self, pips: dict, types: Collection[str] = ()) -> "ManaPool":
        ok, remaining = self._allocate(pips, types)
        return ManaPool(remaining if ok else [])


# --- Decklist builder ---

def build_decklist(deck_data: dict) -> list[str]:
    cards = []
    for card in deck_data["decklist"]:
        qty = card.get("quantity", 1)
        cards.extend([card["name"]] * qty)
    return cards


def front_types(meta: dict) -> list[str]:
    """The words of the type line of a card's FRONT face."""
    return meta.get("type_line", "").split("//")[0].split()


def is_land_card(meta: dict) -> bool:
    """A land by its FRONT face: a spell // land card is a spell here."""
    return "Land" in front_types(meta)


def classify_cards(decklist: list[str], metadata: dict) -> dict:
    classified = {"lands": [], "rocks": [], "spells": []}
    for name in decklist:
        if name in ROCK_DEFS:
            classified["rocks"].append(name)
        elif is_land_card(metadata.get(name, {})):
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
        self.land_turns: list[int] = []
        self.tapped_lands: set[int] = set()
        self.battlefield_rocks: list[str] = []
        self.battlefield_dorks: list[dict] = []
        self.sprawl_land: int | None = None
        self.metadata = metadata
        self.land_set = land_set
        # Per turn, its points: (the pool spendable then, a spell in the hand
        # castable from it then).
        self.mana_per_turn: list[list[tuple[ManaPool, bool]]] = []
        self.points: list[tuple[ManaPool, bool]] = []
        self.mulligan_attempt = 0
        self.turn = 0
        self.life = 40
        # The battlefield index of this turn's land drop (None: no land played).
        self.land_drop_idx: int | None = None

    def draw(self, n: int = 1):
        for _ in range(n):
            if self.library:
                self.hand.append(self.library.pop())

    def count_lands_in_hand(self) -> int:
        return sum(1 for c in self.hand if c in self.land_set)

    def _is_land(self, name: str) -> bool:
        return name in self.land_set

    def permanent_colors(self) -> set[str]:
        """Colors among the permanents this sim tracks: lands and rocks are
        colorless; mana creatures and Utopia Sprawl have their card's colors."""
        colors = set()
        for dork in self.battlefield_dorks:
            colors.update(self.metadata.get(dork["name"], {}).get("colors", []))
        if self.sprawl_land is not None:
            colors.update(self.metadata.get(SPRAWL, {}).get("colors", []))
        return colors

    def _land_play_priority(self, name: str) -> float:
        # The MDFC backup lands sort below every real land — they are only
        # played when the hand has no other land drop, keeping the spell live.
        if name in MDFC_LANDS:
            return -1
        tapped = land_enters_tapped(name, self.battlefield_lands)
        base = 0 if tapped else 10
        sources = compute_land_sources(name, self.battlefield_lands, entered_this_turn=True)
        if sources:
            # Plaza of Heroes counts as {C} here (its colour is for legendary spells only).
            n_colors = 0 if LEGENDS_ONLY in sources[0] else sum(1 for c in "WUBRG" if c in sources[0])
            base += n_colors * 2
        if name in {"Command Tower"}:
            base += 3
        return base

    def _put_land(self, name: str, tapped: bool) -> list[frozenset]:
        """Put a land onto the battlefield; return the mana it adds this turn."""
        self.battlefield_lands.append(name)
        self.land_turns.append(self.turn)
        if tapped:
            self.tapped_lands.add(len(self.battlefield_lands) - 1)
            return []
        return compute_land_sources(name, self.battlefield_lands, entered_this_turn=True)

    def compute_mana_pool(self, turn: int) -> ManaPool:
        pool_sources: list[frozenset] = []

        for i, land in enumerate(self.battlefield_lands):
            if i in self.tapped_lands:
                continue
            pool_sources.extend(compute_land_sources(
                land, self.battlefield_lands, entered_this_turn=self.land_turns[i] == turn))
            if i == self.sprawl_land:
                pool_sources.append(SPRAWL_COLOR)

        for rock in self.battlefield_rocks:
            rdef = ROCK_DEFS[rock]
            for _ in range(rdef["count"]):
                pool_sources.append(rdef["colors"])

        board = {"permanent_colors": self.permanent_colors()}
        for dork in self.battlefield_dorks:
            if dork["ready_turn"] > turn:
                continue
            pool_sources.extend(dork_sources(dork["name"], board, turn - dork["ready_turn"] + 1))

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

        # One pool for the turn's mana cards: each is paid once. A point after
        # the land drop and after each card paid for.
        self.points = []
        pool = self._point(self.compute_mana_pool(turn_number))
        pool = self._try_cast_rocks(pool)
        pool = self._try_cast_ramp(pool)
        pool = self._try_cast_sprawl(pool)
        self._try_cast_dorks(pool, turn_number)

        self.mana_per_turn.append(self.points)

    def _play_best_land(self):
        hand_lands = [(self._land_play_priority(c), c) for c in self.hand if self._is_land(c)]
        if not hand_lands:
            return
        hand_lands.sort(reverse=True)
        _, land_name = hand_lands[0]
        self.hand.remove(land_name)
        tapped = land_enters_tapped(land_name, self.battlefield_lands, self.life)
        if land_name in MDFC_PAY_LIFE_LANDS and not tapped:
            self.life -= PAY_LIFE_COST
        self._put_land(land_name, tapped)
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
                rdef = ROCK_DEFS[name]
                pool = self._point(ManaPool(pool.sources + [rdef["colors"]] * rdef["count"]))
        return pool

    def _try_cast_sprawl(self, pool: ManaPool) -> ManaPool:
        if SPRAWL not in self.hand:
            return pool
        forests = [i for i, land in enumerate(self.battlefield_lands) if "Forest" in land_types(land)]
        if not forests:
            return pool
        pips = parse_mana_cost(self.metadata.get(SPRAWL, {}).get("mana_cost", ""))
        if not pool.can_cast(pips):
            return pool
        untapped = [i for i in forests if i not in self.tapped_lands]
        target = (untapped or forests)[0]
        # Its {W} is not added to this pool: the enchanted land may be the one
        # that paid for it (then it adds nothing this turn).
        self.hand.remove(SPRAWL)
        self.sprawl_land = target
        return self._point(pool.after_spending(pips))

    def _try_cast_ramp(self, pool: ManaPool) -> ManaPool:
        for name in list(self.hand):
            if name not in RAMP_DEFS:
                continue
            rdef = RAMP_DEFS[name]
            pips = parse_mana_cost(rdef["mana_cost"])
            if not pool.can_cast(pips):
                continue
            if rdef["fetch_type"] == "forest_typed":
                target = self._find_best_typed(FOREST_TYPED)
                if target is None:
                    continue
                pool = pool.after_spending(pips)
                self.hand.remove(name)
                self.library.remove(target)
                # Three Visits — the land follows its own rule
                # (Canopy Vista enters tapped unless two basics).
                added = self._put_land(target, land_enters_tapped(target, self.battlefield_lands))
                pool = self._point(ManaPool(pool.sources + added))
        return pool

    def _try_cast_dorks(self, pool: ManaPool, turn: int):
        candidates = []
        for name in self.hand:
            if name not in DORK_NAMES:
                continue
            mc = self.metadata.get(name, {}).get("mana_cost", "")
            pips = parse_mana_cost(mc)
            candidates.append((pips["total"], DORK_ORDER.index(name), name, pips))
        candidates.sort()
        for _, _, name, pips in candidates:
            types = front_types(self.metadata.get(name, {}))
            if pool.can_cast(pips, types):
                pool = pool.after_spending(pips, types)
                self.hand.remove(name)
                self.battlefield_dorks.append({"name": name, "ready_turn": turn + 1})
                self._point(pool)

    def _find_best_typed(self, typed_set: set[str]) -> str | None:
        have_colors = set()
        for i, land in enumerate(self.battlefield_lands):
            for s in compute_land_sources(land, self.battlefield_lands, self.land_turns[i] == self.turn):
                have_colors.update(c for c in s if c in "WUBRG")
        candidates = [c for c in self.library if c in typed_set]
        if not candidates:
            return None

        def score(name: str) -> tuple:
            colors = LAND_COLORS.get(name, frozenset()) & frozenset("WUBRG")
            new_colors = len(colors - have_colors)
            tapped = land_enters_tapped(name, self.battlefield_lands)
            return (-int(tapped), new_colors, len(colors), name)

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
        # An MDFC counts as a castable spell while in hand (its front face is a
        # live spell) even though it also sits in land_set.
        if card in ROCK_DEFS or (card in state.land_set and card not in MDFC_LANDS):
            continue
        meta = state.metadata.get(card, {})
        mc = meta.get("mana_cost", "")
        if not mc:
            continue
        pips = parse_mana_cost(mc)
        # Known limit: a cost of Phyrexian symbols only (paid with life) reads as 0 and is skipped here.
        if pips["total"] == 0 and not pips["X"]:
            continue
        if pool.can_cast(pips, front_types(meta)):
            castable.append(card)
    return castable


# --- Simulation ---

# Kwia Vigorbloom: {3}{G}{W}{W} = 6 mana, one green and two white.
KWIA_PIPS = {"generic": 3, "W": 2, "U": 0, "B": 0, "R": 0, "G": 1, "total": 6, "X": False}
KWIA_TYPES = ("Legendary", "Creature")


def run_simulation(decklist: list[str], metadata: dict,
                   num_games: int = NUM_GAMES) -> dict:
    # Lands by their front face, as in classify_cards.
    land_set = {name for name in set(decklist) if is_land_card(metadata.get(name, {}))}
    # MDFC spell//land: front-face classification misses the land face
    # (DEC-471) — count it as a mana source for mulligans and land drops.
    land_set |= MDFC_LANDS.intersection(decklist)
    # Every land has an entry in the land tables: one with none stops the run,
    # before the first shuffle, whether or not a game draws it.
    for name in sorted(land_set):
        compute_land_sources(name, [])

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
            # highest point; Kwia and a castable spell at one point.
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

            # Commander cast tracking: first turn Kwia Vigorbloom is castable.
            if cmd_cast_turn is None and any(pool.can_cast(KWIA_PIPS, KWIA_TYPES) for pool in pools):
                cmd_cast_turn = t
                commander_by_turn[t] += 1

            if any(castable for _, castable in points):
                castable_spell_by_turn[t] += 1
            elif t <= 4:
                cast_every_turn = False

            # The turn's land drop entered tapped (a land a search put onto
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

    result = exporter.export_perpetual_bloom(metadata)
    if not exporter.validate_output(result, "perpetual-bloom"):
        raise ValueError("export_perpetual_bloom produced invalid simulation output")
    return result


def main():
    parser = argparse.ArgumentParser(
        description="Monte Carlo mana base simulation for Perpetual Bloom (Kwia Vigorbloom)")
    parser.add_argument("--json", action="store_true",
                        help="Write simulation.json instead of console output")
    args = parser.parse_args()

    with open(METADATA_FILE) as f:
        metadata = json.load(f)

    deck_file = PROJECT_ROOT / "data" / "commanders" / "perpetual-bloom" / "deck.json"
    with open(deck_file) as f:
        deck_data = json.load(f)

    print("Building Perpetual Bloom decklist...")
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
    for t in range(3, 8):
        print(f"Kwia ({{3}}{{G}}{{W}}{{W}}, 6 CMC) castable by T{t}: "
              f"{stats['commander_by_turn'][t]/total*100:.1f}%")


if __name__ == "__main__":
    main()
