#!/usr/bin/env python3
"""Monte Carlo mana base simulation for Scorched Orbit (Hearthhull, the Worldseed).

Simulates 100,000 games measuring Jund (B/R/G) mana production and Hearthhull,
the Worldseed castability across turns 1-10.

Commander: Hearthhull, the Worldseed — {1}{B}{R}{G} (MV 4), the cast target. The
commander metric of interest is the first turn the {1}{B}{R}{G} cost is payable
from the mana spendable at one point of that turn (below).

This is a thin colored-mana sim (no bespoke engine-readiness block), built from
the perpetual-bloom module: the exporter calls `_export_colored`, which consumes
the standard stats keys (mana / color / commander castability / curve /
tapped-land). The deck's land engine (sacrificing lands, landfall, playing
lands from the graveyard) and its combo lines are out of scope here; the combo
lines are read by the shared goldfish in `export_simulation_results.py`.

The fleet's conventions hold: one land drop a turn, no landfall mana, no land
sacrifice, no graveyard, warp not read. The turn's mana cards are cast from one
pool in a fixed order (Sol Ring, land searches, Birds of Paradise), each paid
once, with a rock's or a searched untapped land's mana added to that pool as it
resolves.

Generic takes {C}; then mana of one colour, in the order W, U, B, R, G; then
wider mana, the fewest colours first, among equals as they stand. Known
limit: what a payment leaves stands in that order, so a hybrid symbol paid
later takes the first mana that fits in it; no payment looks ahead to the next
cost.

A two-colour hybrid symbol ({B/G}) is one mana that either of its
colours pays (the fleet's other mana simulations with a cost parser read it
the same way or stop on it; titan-convergence's has none). Any symbol this
parser does not price stops it.

The turn's record is read at its points (spendable mana, 2026-12-21): after the
land drop, and after each mana card paid for, the pool left plus what the new
card makes this turn. Total and each colour: their highest point; Hearthhull
and "a spell castable": payable at one point, from that point's pool and hand.

Manabase model (39 lands; oracle text from data/card-metadata.json):
- 10 basics: Forest x5, Swamp x2, Mountain x3.
- Untapped: Stomping Ground, Overgrown Tomb and Blood Crypt (pay 2 life: free
  in a goldfish, the fleet precedent); Undergrowth Stadium, Spire Garden and
  Luxury Suite (untapped with two or more opponents: always in the four-player
  pod); Nurturing Peatland ({B} or {G}, 1 life); Command Tower and City of
  Brass (B/R/G); Boseiju, Who Endures {G}; Strip Mine and Command Beacon {C}.
- Every land has an entry in LAND_COLORS, or is one of the two never played
  (below); a land with none stops the run (an error naming the card).
- Enters tapped: Ziatora's Proving Ground (B/R/G), Field of the Dead {C},
  Bojuka Bog and Dakmor Salvage {B}; Shifting Woodland ({G}) unless a Forest is
  out.
- Yavimaya, Cradle of Growth ("Each land is a Forest in addition to its other
  land types."): a Forest itself, it makes {G}, and while it is out every land
  can make {G} instead of its own mana. A land that makes only {C} makes {G}
  alone, one colour: no cost of the deck asks for {C}, so its {C} is dropped.
- Fetches (Verdant Catacombs, Wooded Foothills, Bloodstained Mire, Marsh Flats,
  Windswept Heath, Prismatic Vista, Fabled Passage) are modeled as untapped
  B/R/G sources, the union of what each finds in this deck (the five that
  search for land types reach a black, a red and a green land among the basics,
  Stomping Ground, Overgrown Tomb, Blood Crypt and Ziatora's Proving Ground;
  Prismatic Vista and Fabled Passage a basic of each colour); as in the fleet's
  other sims they do not take the land from the library. Fabled Passage's
  basic enters tapped unless four
  lands are out with it ("Then if you control four or more lands, untap that
  land"): three other lands. For Shifting Woodland a fetch counts as the basic
  land it can find (Catacombs: Swamp or Forest; Foothills: Mountain or Forest;
  Mire: Swamp or Mountain; Flats: Swamp; Heath: Forest; Vista and Passage: any
  of the three).
- Riveteers Overlook sacrifices itself as it enters and puts a basic Swamp,
  Mountain or Forest onto the battlefield tapped: read as a fetch that enters
  tapped (one mana of B/R/G from the next turn, counting as any of the three
  basics), taking nothing from the library, as the fetches above.
- Urza's Saga makes {C} (chapter I) on the turn it enters and the next, and is
  gone from its third turn (sacrificed after chapter III, which resolves after
  that turn's draw step). Its chapter III search (Sol Ring, {1}) is not read.
- Glacial Chasm (no mana ability; "When this land enters, sacrifice a land.")
  and Lotus Field ("When this land enters, sacrifice two lands."; three mana
  of any one color) are never played: the Chasm makes no mana, and the
  Field's mana comes only with the two lands it takes, which this module does
  not sacrifice (a floor: from the turn after it enters it nets one mana over
  those two). Neither counts as a land for the mulligan or the opening hand's
  land count; both stay among the deck composition's 39 lands.

Ramp model:
- Sol Ring ({C}{C}), mana from the turn it enters.
- Land searches, each taking the land from the library: Nature's Lore and
  Three Visits ({1}{G}) put a Forest card onto the battlefield (untapped, but
  Ziatora's Proving Ground enters tapped); Farseek ({1}{G}) a Swamp or Mountain
  card, tapped; Genesis Device ({2}{G}, its entering trigger) a basic land,
  tapped. The land chosen: one that enters untapped first, then the one that
  adds a colour the lands lack, then the one with more colours.
- Harrow ({2}{G}; "As an additional cost to cast this spell, sacrifice a land.
  Search your library for up to two basic land cards, put them onto the
  battlefield"): read net of the sacrifice, as one basic land put onto the
  battlefield untapped, cast only with a land on the battlefield to sacrifice.
  The land count is the card's; the turn it is cast this reads up to one mana
  low for the mana cards cast after it (the real sacrifice can take a land
  already tapped for Harrow and gives two untapped basics), and the second
  basic stays in the library.
- Birds of Paradise (one mana of B/R/G), mana from the turn after it enters.

Not modeled (the numbers read low for these):
- Landfall mana: Lotus Cobra, Nissa, Resurgent Animist and Koth, the
  Geomancer ({R} for each Mountain) make no mana here and are not cast by
  this module.
- Mana from sacrificing a land: Squandered Resources and Evendo Brushrazer
  make no mana here and are not cast by this module.
- Extra land drops (Exploration, Azusa, Lost but Seeking, Dryad of the Ilysian
  Grove, Icetill Explorer, The Gitrog Monster, Hearthhull's
  station ability, Spelunking's entering trigger): one land a turn.
- Dryad of the Ilysian Grove's "Lands you control are every basic land type":
  it is not cast here, so lands keep their own colours.
- "Lands you control enter untapped" (Spelunking, Horizon Explorer): neither is
  cast here, so the tapped lands above stay tapped; Horizon Explorer's Lander
  tokens are not read.
- Lands from the graveyard (Crucible of Worlds, Mole Man, Moloid Master,
  Icetill Explorer, Life from the Loam, Splendid Reclamation, Aftermath
  Analyst, Lumra, Bellow of the Woods, Will of the Sultai, Titania, Protector
  of Argoth) and Will Riker, First in the Field's lands.
- Land swaps that sacrifice a land (Scapeshift, Crop Rotation, Elvish
  Reclaimer, Genesis Device's activated ability), tutors and draw.
- Warp (Bygone Colossus, Anticausal Vestige) and the alternative costs (Force
  of Vigor, Deadly Rollick, Deflecting Swat): the castable-spell check prices
  each card at its mana cost.
- A spell with a printed cost of {0} (Zuran Orb, Summoner's Pact) is not
  counted as a castable spell (the fleet's convention: the sibling modules'
  castable-spell checks skip a cost of 0 the same way).

Reads high:
- Fetchlands (and Riveteers Overlook) stay on the battlefield as a land that
  can stand, on every later turn, for any basic they could find (whichever the
  next condition needs), and take nothing from the library.
- Land searches take their target from the library but do not shuffle it: the
  remaining cards keep their order, so the cards a paid mulligan put on the
  bottom stay there (one of them can itself be the search's target).
- Life payments are free.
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
JSON_OUTPUT = PROJECT_ROOT / "data" / "commanders" / "scorched-orbit" / "simulation.json"

NUM_GAMES = 100_000
NUM_TURNS = 10


# --- Mana cost parser ---

def parse_mana_cost(mana_cost: str) -> dict:
    """Pips of a front face's cost: the deck's colours (B, R, G) only, as in
    the fleet's other mana simulations; a symbol of another colour stops it.
    A two-colour hybrid symbol ({B/G}) is one mana that
    either of its colours pays, listed in "hybrid" as the set of its
    colours."""
    result = {"generic": 0, "B": 0, "R": 0, "G": 0, "hybrid": [], "total": 0, "X": False}
    if not mana_cost:
        return result
    if "//" in mana_cost:
        mana_cost = mana_cost.split("//")[0].strip()

    for sym in re.findall(r"\{([^}]+)\}", mana_cost):
        if sym == "X":
            result["X"] = True
        elif sym.isdigit():
            result["generic"] += int(sym)
        elif sym in ("B", "R", "G"):
            result[sym] += 1
        elif re.fullmatch(r"[WUBRG]/[WUBRG]", sym):
            # A two-colour hybrid symbol: one mana that either of its colours
            # pays (owner decision 2026-11-30).
            result["hybrid"].append(frozenset(sym.split("/")))
        elif re.fullmatch(r"[WUBRG]/P", sym):
            # A Phyrexian symbol is paid with 2 life:
            # no mana (owner decision 2026-11-30).
            pass
        else:
            raise ValueError(
                f"mana_simulation_scorched_orbit: {{{sym}}} in {mana_cost} is not priced here: this module reads "
                "numbers, {X}, B, R and G, two-colour hybrid symbols and Phyrexian symbols (2 life)")
    result["total"] = result["generic"] + result["B"] + result["R"] + result["G"] + len(result["hybrid"])
    return result


BRG = frozenset({"B", "R", "G"})
COLORLESS = frozenset({"C"})
GREEN = frozenset({"G"})

# --- Rock definitions ---

ROCK_DEFS = {
    "Sol Ring": {"cmc": 1, "colors": COLORLESS, "count": 2},
}


# --- Land tables ---

BASIC_LANDS = {"Swamp", "Mountain", "Forest"}

# The basic land types printed on the deck's land cards: what a search for a
# land type finds in the library.
PRINTED_TYPES = {
    "Swamp": {"Swamp"},
    "Mountain": {"Mountain"},
    "Forest": {"Forest"},
    "Stomping Ground": {"Mountain", "Forest"},
    "Overgrown Tomb": {"Swamp", "Forest"},
    "Blood Crypt": {"Swamp", "Mountain"},
    "Ziatora's Proving Ground": {"Swamp", "Mountain", "Forest"},
}
FOREST_CARDS = {name for name, types in PRINTED_TYPES.items() if "Forest" in types}
SWAMP_OR_MOUNTAIN_CARDS = {name for name, types in PRINTED_TYPES.items() if types & {"Swamp", "Mountain"}}

# "Each land is a Forest in addition to its other land types." (itself too)
YAVIMAYA = "Yavimaya, Cradle of Growth"

# Fetchlands, and Riveteers Overlook read as one: the basic land types each can
# find in this deck (it counts as that basic land for the conditions of the
# other lands).
FETCH_BASICS = {
    "Verdant Catacombs":  {"Swamp", "Forest"},
    "Wooded Foothills":   {"Mountain", "Forest"},
    "Bloodstained Mire":  {"Swamp", "Mountain"},
    "Marsh Flats":        {"Swamp"},
    "Windswept Heath":    {"Forest"},
    "Prismatic Vista":    {"Swamp", "Mountain", "Forest"},
    "Fabled Passage":     {"Swamp", "Mountain", "Forest"},
    "Riveteers Overlook": {"Swamp", "Mountain", "Forest"},
}

# Enters tapped (Riveteers Overlook: the basic it puts onto the battlefield).
ALWAYS_TAPPED = {"Ziatora's Proving Ground", "Field of the Dead", "Bojuka Bog", "Dakmor Salvage",
                 "Riveteers Overlook"}
# Check land: enters tapped unless you control a land of one of these types.
CHECK_LANDS = {"Shifting Woodland": {"Forest"}}
# Fabled Passage's basic enters tapped; "Then if you control four or more
# lands, untap that land."
PASSAGE = "Fabled Passage"
PASSAGE_UNTAP_LANDS = 4
# Urza's Saga: {C} from chapter I, on the turn it enters and the next; it is
# sacrificed after chapter III, which resolves after the draw step of its
# third turn.
SAGA = "Urza's Saga"
SAGA_TURNS = 2
# Never played, and not counted as lands by the mulligan or the opening hand
# (see the module docstring).
UNPLAYED_LANDS = {"Glacial Chasm", "Lotus Field"}

LAND_COLORS: dict[str, frozenset] = {
    # Basics
    "Swamp":    frozenset({"B"}),
    "Mountain": frozenset({"R"}),
    "Forest":   frozenset({"G"}),

    # Duals, untapped (see land_enters_tapped for the rest)
    "Stomping Ground":     frozenset({"R", "G"}),   # shock: pay 2 life (free in a goldfish)
    "Overgrown Tomb":      frozenset({"B", "G"}),
    "Blood Crypt":         frozenset({"B", "R"}),
    "Undergrowth Stadium": frozenset({"B", "G"}),   # untapped with two or more opponents
    "Spire Garden":        frozenset({"R", "G"}),
    "Luxury Suite":        frozenset({"B", "R"}),
    "Nurturing Peatland":  frozenset({"B", "G"}),   # pay 1 life

    # Tri-land (always tapped)
    "Ziatora's Proving Ground": BRG,

    # Any color, or the commander's colors
    "Command Tower": BRG,
    "City of Brass": BRG,

    # Fetches: the union of what each finds in B/R/G (see FETCH_BASICS)
    "Verdant Catacombs":  BRG,
    "Wooded Foothills":   BRG,
    "Bloodstained Mire":  BRG,
    "Marsh Flats":        BRG,
    "Windswept Heath":    BRG,
    "Prismatic Vista":    BRG,
    "Fabled Passage":     BRG,
    "Riveteers Overlook": BRG,

    # Mono lands
    "Yavimaya, Cradle of Growth": frozenset({"G"}),
    "Shifting Woodland":          frozenset({"G"}),
    "Boseiju, Who Endures":       frozenset({"G"}),
    "Bojuka Bog":                 frozenset({"B"}),
    "Dakmor Salvage":             frozenset({"B"}),

    # Colourless: "{T}: Add {C}." (Urza's Saga: the ability chapter I grants;
    # see SAGA for its turns)
    "Field of the Dead": COLORLESS,
    "Strip Mine":        COLORLESS,
    "Command Beacon":    COLORLESS,
    "Urza's Saga":       COLORLESS,
}


def land_colors(name: str) -> frozenset:
    """A land's entry in LAND_COLORS; a land with none stops the run."""
    if name not in LAND_COLORS:
        raise ValueError(f"mana_simulation_scorched_orbit: {name} has no entry in the land tables; "
                         "add one read off the card's text")
    return LAND_COLORS[name]


def land_types(name: str) -> set[str]:
    """The basic land types a land on the battlefield has: its printed ones; a
    fetch those of the basics it finds; Yavimaya a Forest, by its own text."""
    if name in FETCH_BASICS:
        return set(FETCH_BASICS[name])
    if name == YAVIMAYA:
        return {"Forest"}
    return set(PRINTED_TYPES.get(name, ()))


def land_enters_tapped(name: str, battlefield_lands: list[str]) -> bool:
    """The new land is not on the battlefield yet."""
    if name in ALWAYS_TAPPED:
        return True
    if name in CHECK_LANDS:
        return not any(land_types(land) & CHECK_LANDS[name] for land in battlefield_lands)
    if name == PASSAGE:
        # The basic counts among the lands; Fabled Passage has left.
        return len(battlefield_lands) + 1 < PASSAGE_UNTAP_LANDS
    return False


def compute_land_sources(name: str, battlefield_lands: list[str]) -> list[frozenset]:
    """The mana a land on the battlefield makes: its own, or {G} while
    Yavimaya is out (every land is a Forest). {C} is dropped then: no cost
    here asks for it, and the land makes one colour."""
    sources = [land_colors(name)]
    if YAVIMAYA in battlefield_lands:
        return [(source - COLORLESS) | GREEN for source in sources]
    return sources


# --- Ramp spell definitions ---

# "finds": the land cards the search can put onto the battlefield; "tapped":
# whether the search puts it there tapped (otherwise the land's own rule
# applies); "sacrifices_land": Harrow's additional cost, read net (see the
# module docstring).
RAMP_DEFS = {
    "Nature's Lore":  {"mana_cost": "{1}{G}", "finds": FOREST_CARDS, "tapped": False},
    "Three Visits":   {"mana_cost": "{1}{G}", "finds": FOREST_CARDS, "tapped": False},
    "Farseek":        {"mana_cost": "{1}{G}", "finds": SWAMP_OR_MOUNTAIN_CARDS, "tapped": True},
    "Genesis Device": {"mana_cost": "{2}{G}", "finds": BASIC_LANDS, "tapped": True},
    "Harrow":         {"mana_cost": "{2}{G}", "finds": BASIC_LANDS, "tapped": False, "sacrifices_land": True},
}


# --- Mana dork definitions (creatures that make mana) ---

DORK_DEFS = {
    "Birds of Paradise": [BRG],   # one mana of any color
}
DORK_NAMES = set(DORK_DEFS)
# Casting order among mana creatures of one mana value.
DORK_ORDER = ["Birds of Paradise"]


def dork_sources(name: str) -> list[frozenset]:
    """Mana sources a dork produces each turn it can make mana."""
    return list(DORK_DEFS.get(name, ()))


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
        hybrid = pips.get("hybrid", [])
        total_needed = sum(needed.values()) + generic + len(hybrid)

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

        # Hybrid symbols after the coloured pips: each takes the narrowest
        # source that makes one of its colours.
        # Greedy, which is exact for a cost whose only symbol is one hybrid symbol (Deathrite Shaman's
        # {B/G}, the tests' case); no card of the deck has a hybrid symbol since swap round 1
        # (2026-12-10).
        for colours in hybrid:
            fits = [i for i, s in enumerate(available) if s & colours]
            if not fits:
                return False, None
            available.pop(min(fits, key=lambda i: len(available[i])))

        # Generic mana, in the module docstring's order.
        available.sort(key=lambda s: (len(s), "CWUBRG".index(*s) if len(s) == 1 else 0))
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


def is_land_card(meta: dict) -> bool:
    """A land by its FRONT face: a spell // land card is a spell here."""
    return "Land" in meta.get("type_line", "").split("//")[0]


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
        self.metadata = metadata
        self.land_set = land_set
        # Per turn, its points: (the pool spendable then, a spell in the hand
        # castable from it then).
        self.mana_per_turn: list[list[tuple[ManaPool, bool]]] = []
        self.points: list[tuple[ManaPool, bool]] = []
        self.mulligan_attempt = 0
        self.turn = 0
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

    def _land_play_priority(self, name: str) -> float:
        tapped = land_enters_tapped(name, self.battlefield_lands)
        base = 0 if tapped else 10
        sources = compute_land_sources(name, self.battlefield_lands)
        n_colors = sum(1 for c in "WUBRG" if c in sources[0])
        base += n_colors * 2
        if name == "Command Tower":
            base += 3
        return base

    def _put_land(self, name: str, tapped: bool) -> list[frozenset]:
        """Put a land onto the battlefield; return the mana it adds this turn."""
        self.battlefield_lands.append(name)
        self.land_turns.append(self.turn)
        if tapped:
            self.tapped_lands.add(len(self.battlefield_lands) - 1)
            return []
        return compute_land_sources(name, self.battlefield_lands)

    def _remove_finished_sagas(self):
        """Urza's Saga leaves on its third turn, before the land drop (its
        chapter III resolves after the draw step). Run while no land is
        marked tapped, so no index in tapped_lands moves."""
        keep = [i for i, land in enumerate(self.battlefield_lands)
                if not (land == SAGA and self.turn - self.land_turns[i] >= SAGA_TURNS)]
        self.battlefield_lands = [self.battlefield_lands[i] for i in keep]
        self.land_turns = [self.land_turns[i] for i in keep]

    def compute_mana_pool(self, turn: int) -> ManaPool:
        pool_sources: list[frozenset] = []

        for i, land in enumerate(self.battlefield_lands):
            if i in self.tapped_lands:
                continue
            pool_sources.extend(compute_land_sources(land, self.battlefield_lands))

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
        self._remove_finished_sagas()

        self._play_best_land()

        # One pool for the turn's mana cards: each is paid once. A point after
        # the land drop and after each card paid for.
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
        self._put_land(land_name, land_enters_tapped(land_name, self.battlefield_lands))
        self.land_drop_idx = len(self.battlefield_lands) - 1

    def _try_cast_rocks(self, pool: ManaPool) -> ManaPool:
        priority = ["Sol Ring"]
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

    def _try_cast_ramp(self, pool: ManaPool) -> ManaPool:
        for name in list(self.hand):
            if name not in RAMP_DEFS:
                continue
            rdef = RAMP_DEFS[name]
            pips = parse_mana_cost(rdef["mana_cost"])
            if not pool.can_cast(pips):
                continue
            if rdef.get("sacrifices_land") and not self.battlefield_lands:
                continue
            target = self._find_best_land(rdef["finds"], rdef["tapped"])
            if target is None:
                continue
            pool = pool.after_spending(pips)
            self.hand.remove(name)
            self.library.remove(target)
            tapped = rdef["tapped"] or land_enters_tapped(target, self.battlefield_lands)
            added = self._put_land(target, tapped)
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
            if pool.can_cast(pips):
                pool = pool.after_spending(pips)
                self.hand.remove(name)
                self.battlefield_dorks.append({"name": name, "ready_turn": turn + 1})
                self._point(pool)

    def _find_best_land(self, finds: set[str], search_taps: bool) -> str | None:
        have_colors = set()
        for land in self.battlefield_lands:
            for s in compute_land_sources(land, self.battlefield_lands):
                have_colors.update(c for c in s if c in "WUBRG")
        candidates = [c for c in self.library if c in finds]
        if not candidates:
            return None

        def score(name: str) -> tuple:
            colors = land_colors(name) & frozenset("WUBRG")
            new_colors = len(colors - have_colors)
            tapped = search_taps or land_enters_tapped(name, self.battlefield_lands)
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
        if card in ROCK_DEFS or card in state.land_set:
            continue
        meta = state.metadata.get(card, {})
        mc = meta.get("mana_cost", "")
        if not mc:
            continue
        pips = parse_mana_cost(mc)
        # Known limit: a cost of Phyrexian symbols only (paid with life) reads as 0 and is skipped here.
        if pips["total"] == 0 and not pips["X"]:
            continue
        if pool.can_cast(pips):
            castable.append(card)
    return castable


# --- Simulation ---

# Hearthhull, the Worldseed: {1}{B}{R}{G} = 4 mana, one each of black, red and green.
HEARTHHULL_PIPS = {"generic": 1, "B": 1, "R": 1, "G": 1, "total": 4, "X": False}


def run_simulation(decklist: list[str], metadata: dict,
                   num_games: int = NUM_GAMES) -> dict:
    # Lands by their front face, as in classify_cards, but those never played.
    land_set = {name for name in set(decklist) if is_land_card(metadata.get(name, {}))} - UNPLAYED_LANDS
    # Every land has an entry in the land tables: one with none stops the run.
    for name in sorted(land_set):
        land_colors(name)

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

            # Commander cast tracking: first turn Hearthhull is castable.
            if cmd_cast_turn is None and any(pool.can_cast(HEARTHHULL_PIPS) for pool in pools):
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

    result = exporter.export_scorched_orbit(metadata)
    if not exporter.validate_output(result, "scorched-orbit"):
        raise ValueError("export_scorched_orbit produced invalid simulation output")
    return result


def main():
    parser = argparse.ArgumentParser(
        description="Monte Carlo mana base simulation for Scorched Orbit (Hearthhull, the Worldseed)")
    parser.add_argument("--json", action="store_true",
                        help="Write simulation.json instead of console output")
    args = parser.parse_args()

    with open(METADATA_FILE) as f:
        metadata = json.load(f)

    deck_file = PROJECT_ROOT / "data" / "commanders" / "scorched-orbit" / "deck.json"
    with open(deck_file) as f:
        deck_data = json.load(f)

    print("Building Scorched Orbit decklist...")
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
    for t in range(2, 8):
        print(f"Hearthhull ({{1}}{{B}}{{R}}{{G}}, 4 CMC) castable by T{t}: "
              f"{stats['commander_by_turn'][t]/total*100:.1f}%")


if __name__ == "__main__":
    main()
