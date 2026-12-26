#!/usr/bin/env python3
"""Monte Carlo mana base simulation for Hidden Legion (The Ur-Dragon).

Simulates 100,000 games measuring 5-color mana production, changeling
deployment, and Ur-Dragon castability turns 1-10 for the WUBRG
changeling-omnitype-tribal deck.

Commander: The Ur-Dragon ({4}{W}{U}{B}{R}{G}, MV 9). His eminence makes
OTHER Dragon spells (= every changeling, since changelings are Dragons)
cost {1} less to cast from anywhere — does not discount Ur-Dragon itself.

Key engine state (Hidden Legion-specific):
- engineReadiness: probability that, at one point of the turn (see below),
  the Ur-Dragon's cost is payable and at least one changeling is on the
  battlefield. The module does not cast the Ur-Dragon: readiness is that
  cost and that changeling, not the Ur-Dragon on the battlefield.
- changelingsByTurn: the number of changeling cards on the battlefield at
  the end of each turn, turns 1-10 (median and mean across games).
- urDragonCastableByTurn: % of games where Ur-Dragon is castable on turn
  t. Does not require commander to actually be cast.

Cost reduction interactions modeled:
- Ur-Dragon Eminence (always active): changeling/Dragon spells -1 generic.
- Dragonlord's Servant on battlefield: another -1 generic.
- Morophon, the Boundless on battlefield with Dragon chosen: -1 of each
  color (W,U,B,R,G) on Dragon spells; reduces only colored cost.
- The Ur-Dragon is a Dragon spell: the Servant and Morophon reduce it when
  they are on the battlefield at the point it is checked; its own eminence
  does not (one cost rule for every spell, _effective_cost).

How the lands and mana cards are read (mana-table fix, owner-approved
2026-11-30):
- Every land of the deck has its own entry (LAND_COLORS, Reflecting Pool,
  the fetch lands); a land with none stops the run (ValueError naming the
  card and this module), checked for every land of the decklist before the
  first shuffle, whether or not a game draws it. Fetch lands make no mana of their own: each is
  cracked as it is played.
- Reflecting Pool makes one mana of any type another land you control could
  produce (tapped lands count, costs are ignored); alone, or beside only
  other Pools, it makes nothing. That reading is used in the pool, in the
  land drop's ranking and in the fetch and search rankings' count of the
  colours the board makes. It is read at the turn's first point: a land a
  search puts onto the battlefield later that turn does not add its types to
  an unspent Pool that turn (a floor: Swamp, Reflecting Pool and Forest,
  Three Visits finding Stomping Ground on turn 3 reads {R} 1; the cards
  allow 2).
- A land a fetch or Three Visits / Nature's Lore finds enters by its own
  rule: Triomes tapped; Fabled Passage's basic tapped below four lands.
- The tapped-land-drop figure (turns 1 and 2) reads the land that resulted
  from the turn's land drop (a fetch land's find included), never a land a
  search spell put onto the battlefield.
- Manaweft Sliver makes one mana of any colour itself, from the turn after it
  is cast; the ability it gives the other Slivers (every changeling) is not
  read (a floor). Cavern of Souls can pay its {G} (reads high, as below).
- Firdoch Core, cast with the changelings, makes one mana of any colour from
  the moment it is cast (an artifact); its {4} ability is not read.
- Bloom Tender: one mana of each colour among the creature cards on the
  battlefield (its own green included). Other coloured permanents are not
  tracked: a floor.
- The turn's plays (rocks, one land search, mana creatures, cost reducers,
  changelings) are paid from one pool, each once, with a rock's or a found
  untapped land's mana added to it as it resolves (legal casts, 2026-12-21).
  A mana creature's output in that pool is read at the start of the turn:
  an Elf or a creature colour that enters later that turn does not add to it
  (a floor).
- The turn's record is read at its points (spendable mana, 2026-12-21):
  after the land drop, and after each card paid for, the pool left plus what
  the new card makes this turn. Total and each colour: their highest point;
  the Ur-Dragon, engine readiness and "a spell castable": at one point, with
  that point's pool, changelings, hand and cost reducers.
- A changeling that is an instant or sorcery (Nameless Inversion) is never
  cast (owner-approved 2026-12-26): the module casts no instant or sorcery
  except its two land searches. It stays in the hand, a spell that can be
  castable at a point, and is no changeling, Elf or colour on the
  battlefield.
- Kept (plan decision 3): Three Tree Mascot as a mana creature making one
  mana of any colour (the card only turns {1} into one mana of any colour:
  reads high); Cavern of Souls as one mana of any colour (its colours are
  only for creature spells of the chosen type).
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
JSON_OUTPUT = PROJECT_ROOT / "data" / "commanders" / "hidden-legion" / "simulation.json"

NUM_GAMES = 100_000
NUM_TURNS = 10


# --- Mana cost parser ---

def parse_mana_cost(mana_cost: str) -> dict:
    """Parse mana_cost string into pip breakdown."""
    if not mana_cost:
        return {"generic": 0, "W": 0, "U": 0, "B": 0, "R": 0, "G": 0, "total": 0, "X": False}
    if "//" in mana_cost:
        mana_cost = mana_cost.split("//")[0].strip()

    result = {"generic": 0, "W": 0, "U": 0, "B": 0, "R": 0, "G": 0, "total": 0, "X": False}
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
                f"mana_simulation_hidden_legion: {{{sym}}} in {mana_cost} is not priced here: this module reads "
                "numbers, {X}, W, U, B, R and G and Phyrexian symbols (2 life); "
                "a two-colour hybrid symbol is read in mana_simulation_perpetual_bloom.py")
    result["total"] = (result["generic"] + result["W"] + result["U"]
                       + result["B"] + result["R"] + result["G"])
    return result


# --- Rock definitions ---

ROCK_DEFS = {
    "Sol Ring":      {"cmc": 1, "colors": frozenset({"C"}), "count": 2},
    "Arcane Signet": {"cmc": 2, "colors": frozenset({"W", "U", "B", "R", "G"}), "count": 1},
    "Fellwar Stone": {"cmc": 2, "colors": frozenset({"W", "U", "B", "R", "G"}), "count": 1},
}


# --- Ramp spell definitions ---

RAMP_DEFS = {
    "Three Visits":   {"mana_cost": "{1}{G}", "fetch_type": "forest_typed", "tapped": False},
    "Nature's Lore":  {"mana_cost": "{1}{G}", "fetch_type": "forest_typed", "tapped": False},
}


# --- Mana dork definitions (creatures that tap for mana) ---
# Modeled as static permanents that produce mana the turn AFTER they enter
# (summoning sickness). Priest of Titania, Elvish Archdruid and Wirewood
# Channeler make one mana for each Elf or changeling on the battlefield, at
# least one (each is an Elf itself); Bloom Tender one of each colour among the
# creature cards; Three Tree Mascot and Manaweft Sliver one of any colour,
# whatever else is out.

# Three Tree Mascot is BOTH a changeling AND a 1-mana-for-1-of-any activated
# ability. Modeled here as a dork (mana source), AND ALSO tracked as a
# changeling in the simulation's changeling-count metric.

DORK_NAMES = {
    "Priest of Titania",
    "Elvish Archdruid",
    "Wirewood Channeler",
    "Bloom Tender",
    "Three Tree Mascot",
    "Manaweft Sliver",
}


def dork_sources(name: str, board: dict) -> list[frozenset]:
    """Return mana sources a dork produces given current board state.

    board is a dict with keys: elves, changelings, colors_present (set: the
    colours among the creature cards on the battlefield, which Bloom Tender
    reads).
    All dorks except Three Tree Mascot, Manaweft Sliver included, are tap-for-mana (summoning sickness applies);
    Three Tree Mascot's activated ability ({1}: add 1 of any) is modeled as a
    flexible color-fixer that contributes net 0 mana to the pool (costs 1 to
    produce 1) — but in practice it converts colorless to colored, which the
    allocator already handles via greedy color assignment. We model Three Tree
    Mascot as a Mana-Confluence-equivalent flexible source (1 mana of any color).
    """
    elves = max(1, board.get("elves", 1))
    colors_present = board.get("colors_present", set())

    if name == "Priest of Titania" or name == "Elvish Archdruid":
        return [frozenset({"G"})] * elves
    if name == "Wirewood Channeler":
        return [frozenset({"W", "U", "B", "R", "G"})] * elves
    if name == "Bloom Tender":
        # Vivid: colors_present is the colours among the creature cards on
        # the battlefield (GameState.creature_colors), its own green among
        # them. WUBRG order, not set order: ManaPool spends generic mana from the
        # front of its source list, and set order follows the string hash seed,
        # which differs per process. Set order changed rare games. (DEC-1115)
        colors = [c for c in "WUBRG" if c in colors_present]
        if not colors:
            colors = ["G"]
        return [frozenset({c}) for c in colors]
    if name in {"Three Tree Mascot", "Manaweft Sliver"}:
        return [frozenset({"W", "U", "B", "R", "G"})]
    return []


# Firdoch Core, an artifact changeling: "{T}: Add one mana of any color.", also
# the turn it is cast.
FIRDOCH_CORE = "Firdoch Core"
FIRDOCH_CORE_SOURCE = frozenset({"W", "U", "B", "R", "G"})


# --- Land tables for Hidden Legion ---

BASIC_LANDS = {"Plains", "Island", "Swamp", "Mountain", "Forest"}

# Triomes always ETB tapped
ALWAYS_TAPPED = {
    "Indatha Triome",  # WBG
    "Ketria Triome",   # GUR
    "Raugrin Triome",  # URW
    "Savai Triome",    # RWB
    "Zagoth Triome",   # BGU
    "Path of Ancestry",
}

# Land subtypes for fetch resolution (DEC-373)
PLAINS_TYPED = {
    "Plains", "Temple Garden", "Hallowed Fountain", "Godless Shrine",
    "Sacred Foundry", "Indatha Triome", "Raugrin Triome", "Savai Triome",
}
ISLAND_TYPED = {
    "Island", "Hallowed Fountain", "Watery Grave", "Steam Vents",
    "Breeding Pool", "Ketria Triome", "Raugrin Triome", "Zagoth Triome",
}

TYPED_FETCH_LANDS = {
    "Flooded Strand": {"targets": PLAINS_TYPED | ISLAND_TYPED},
    "Fabled Passage": {"targets": BASIC_LANDS, "fetched_tapped_below_lands": 4},
}
FETCH_LANDS = set(TYPED_FETCH_LANDS.keys())

# Land color identity
LAND_COLORS: dict[str, frozenset] = {
    # Basics
    "Plains":   frozenset({"W"}),
    "Island":   frozenset({"U"}),
    "Swamp":    frozenset({"B"}),
    "Mountain": frozenset({"R"}),
    "Forest":   frozenset({"G"}),

    # Triomes
    "Indatha Triome":  frozenset({"W", "B", "G"}),
    "Ketria Triome":   frozenset({"G", "U", "R"}),
    "Raugrin Triome":  frozenset({"U", "R", "W"}),
    "Savai Triome":    frozenset({"R", "W", "B"}),
    "Zagoth Triome":   frozenset({"B", "G", "U"}),

    # Shock lands
    "Hallowed Fountain": frozenset({"W", "U"}),
    "Watery Grave":      frozenset({"U", "B"}),
    "Blood Crypt":       frozenset({"B", "R"}),
    "Stomping Ground":   frozenset({"R", "G"}),
    "Temple Garden":     frozenset({"G", "W"}),
    "Godless Shrine":    frozenset({"W", "B"}),
    "Sacred Foundry":    frozenset({"R", "W"}),
    "Steam Vents":       frozenset({"U", "R"}),
    "Overgrown Tomb":    frozenset({"B", "G"}),
    "Breeding Pool":     frozenset({"U", "G"}),

    # Pain lands
    "Adarkar Wastes":    frozenset({"W", "U"}),
    "Battlefield Forge": frozenset({"W", "R"}),
    "Karplusan Forest":  frozenset({"R", "G"}),
    "Llanowar Wastes":   frozenset({"B", "G"}),
    "Underground River": frozenset({"U", "B"}),

    # Utility lands (Reflecting Pool reads the board: reflecting_pool_sources)
    "Mana Confluence":   frozenset({"W", "U", "B", "R", "G"}),
    "City of Brass":     frozenset({"W", "U", "B", "R", "G"}),
    "Cavern of Souls":   frozenset({"W", "U", "B", "R", "G"}),  # for chosen type
    "Path of Ancestry":  frozenset({"W", "U", "B", "R", "G"}),  # 5-color tribal
    "Bonders' Enclave":  frozenset({"C"}),
    "Boseiju, Who Endures": frozenset({"G"}),
    "Command Tower":     frozenset({"W", "U", "B", "R", "G"}),
}


def land_enters_tapped(name: str) -> bool:
    """Whether a land enters tapped: those in ALWAYS_TAPPED do."""
    return name in ALWAYS_TAPPED


def reflecting_pool_sources(other_lands: list[str]) -> list[frozenset]:
    """Reflecting Pool: "{T}: Add one mana of any type that a land you control
    could produce." One mana of the colours the other lands could produce
    (tapped or not, costs ignored); {C} when they could produce colourless
    mana only; nothing alone. Another Pool has no type of its own to copy."""
    types: set[str] = set()
    for land in other_lands:
        if land == "Reflecting Pool":
            continue
        for atom in compute_land_sources(land, []):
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
    if name == "Reflecting Pool":
        return reflecting_pool_sources(other_lands)
    if name in LAND_COLORS:
        return [LAND_COLORS[name]]
    # Fetch lands make no mana: each is cracked as it is played.
    if name in FETCH_LANDS:
        return []
    raise ValueError(f"mana_simulation_hidden_legion: no land entry for {name!r}; "
                     "add one to LAND_COLORS from the card's text")


# --- ManaPool with multi-color allocator ---

class ManaPool:
    """Tracks available mana as a list of source atoms."""

    def __init__(self, sources=None):
        self.sources: list[frozenset] = list(sources) if sources else []

    @property
    def total(self) -> int:
        return len(self.sources)

    def count_color(self, color: str) -> int:
        return sum(1 for s in self.sources if color in s)

    def _allocate(self, pips: dict) -> tuple[bool, list[frozenset] | None]:
        """Greedy allocation: colored pips first (most constrained), then generic."""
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
            if "Land" in type_line:
                classified["lands"].append(name)
            else:
                classified["spells"].append(name)
    return classified


def identify_changelings(metadata: dict) -> set[str]:
    """Cards with Changeling keyword (in oracle text)."""
    return {
        name for name, m in metadata.items()
        if "Changeling" in (m.get("oracle_text") or "")
    }


def identify_dragons(metadata: dict) -> set[str]:
    """Cards with Dragon in type_line (for Eminence-discount eligibility)."""
    return {
        name for name, m in metadata.items()
        if "Dragon" in (m.get("type_line") or "")
    }


def identify_elves(metadata: dict) -> set[str]:
    """Cards with Elf in type_line (for Priest/Archdruid scaling)."""
    return {
        name for name, m in metadata.items()
        if "Elf" in (m.get("type_line") or "") or "Changeling" in (m.get("oracle_text") or "")
    }


# --- Mulligan ---

MAX_MULLIGANS = 2


def should_mulligan(hand: list[str], land_set: set[str]) -> bool:
    """Mulligan if 0-1 lands OR 6+ lands (too few/too many)."""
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
    def __init__(self, decklist: list[str], metadata: dict, land_set: set[str],
                 changeling_set: set[str], dragon_set: set[str], elf_set: set[str]):
        self.library = list(decklist)
        random.shuffle(self.library)
        self.hand: list[str] = []
        self.battlefield_lands: list[str] = []
        self.tapped_lands: set[int] = set()
        # Index in battlefield_lands of the land this turn's land drop put
        # there (a fetch land's find included); None when it put none.
        self.land_drop_index: int | None = None
        self.battlefield_rocks: list[str] = []
        self.battlefield_dorks: list[dict] = []  # {name, ready_turn}
        self.battlefield_creatures: list[str] = []  # all creatures cast
        self.morophon_in_play = False
        self.dragonlords_servant_in_play = False
        self.metadata = metadata
        self.land_set = land_set
        self.changeling_set = changeling_set
        self.dragon_set = dragon_set
        self.elf_set = elf_set
        # Per turn, its points: (the pool spendable then, a spell in the hand
        # castable from it then, changelings on the battlefield then, the
        # Ur-Dragon castable from it then with the cost reducers out then).
        self.mana_per_turn: list[list[tuple[ManaPool, bool, int, bool]]] = []
        self.points: list[tuple[ManaPool, bool, int, bool]] = []
        self.mulligan_attempt = 0

    def draw(self, n: int = 1):
        for _ in range(n):
            if self.library:
                self.hand.append(self.library.pop())

    def count_lands_in_hand(self) -> int:
        return sum(1 for c in self.hand if c in self.land_set)

    def _is_land(self, name: str) -> bool:
        return name in self.land_set

    def changelings_in_play(self) -> int:
        return sum(1 for c in self.battlefield_creatures if c in self.changeling_set)

    def elves_in_play(self) -> int:
        # Elves + changelings (which are all types including Elf) + the dork itself if Elf.
        n = 0
        for c in self.battlefield_creatures:
            if c in self.elf_set or c in self.changeling_set:
                n += 1
        for d in self.battlefield_dorks:
            if d["name"] in {"Priest of Titania", "Elvish Archdruid", "Wirewood Channeler"}:
                # These ARE Elves. Already counted if also in creatures, otherwise add.
                if d["name"] not in self.battlefield_creatures:
                    n += 1
        return max(n, 1)

    def _other_lands(self, index: int) -> list[str]:
        """The lands on the battlefield other than the one at ``index``."""
        return self.battlefield_lands[:index] + self.battlefield_lands[index + 1:]

    def colors_present(self) -> set[str]:
        """The colours the lands and rocks on the battlefield make (the fetch
        and search rankings read it)."""
        colors = set()
        for i, land in enumerate(self.battlefield_lands):
            for s in compute_land_sources(land, self._other_lands(i)):
                colors.update(c for c in s if c in "WUBRG")
        for rock in self.battlefield_rocks:
            rdef = ROCK_DEFS[rock]
            colors.update(c for c in rdef["colors"] if c in "WUBRG")
        return colors

    def creature_colors(self) -> set[str]:
        """The colours among the creature cards on the battlefield (Bloom
        Tender's vivid). A card the module casts that is not a creature
        (Firdoch Core) is not one."""
        colors = set()
        for name in self.battlefield_creatures:
            meta = self.metadata.get(name, {})
            if "Creature" in meta.get("type_line", ""):
                colors.update(meta.get("colors", []))
        return colors

    def _land_play_priority(self, name: str) -> float:
        tapped = land_enters_tapped(name)
        base = 0 if tapped else 10
        if name in FETCH_LANDS:
            base += 5
        sources = compute_land_sources(name, self.battlefield_lands)
        if sources:
            n_colors = sum(1 for c in "WUBRG" if c in sources[0])
            base += n_colors * 2
        # Prefer rainbows. Reflecting Pool is ranked by what it would make
        # beside the lands out (its sources above), as hoard-and-bleed,
        # chain-ignition and creeping-corruption rank it.
        if name in {"Command Tower", "Mana Confluence", "City of Brass"}:
            base += 3
        return base

    def compute_mana_pool(self, turn: int) -> ManaPool:
        pool_sources: list[frozenset] = []

        for i, land in enumerate(self.battlefield_lands):
            if i in self.tapped_lands:
                continue
            pool_sources.extend(compute_land_sources(land, self._other_lands(i)))

        for rock in self.battlefield_rocks:
            rdef = ROCK_DEFS[rock]
            for _ in range(rdef["count"]):
                pool_sources.append(rdef["colors"])

        board = {
            "elves": self.elves_in_play(),
            "colors_present": self.creature_colors(),
        }
        for dork in self.battlefield_dorks:
            if dork["ready_turn"] > turn:
                continue
            pool_sources.extend(dork_sources(dork["name"], board))

        pool_sources += [FIRDOCH_CORE_SOURCE] * self.battlefield_creatures.count(FIRDOCH_CORE)

        return ManaPool(pool_sources)

    def _effective_cost(self, name: str, base_pips: dict) -> dict:
        """A spell's cost with the cost reducers out now. Dragon spells (the
        changelings, the Dragons and the Ur-Dragon itself): Dragonlord's
        Servant takes {1} off, Morophon (its type Dragon) {W}{U}{B}{R}{G}
        (coloured mana only). The Ur-Dragon's eminence takes {1} off other
        Dragon spells only, never the Ur-Dragon."""
        pips = dict(base_pips)
        is_dragon_spell = name in self.changeling_set or name in self.dragon_set or name == "The Ur-Dragon"
        if is_dragon_spell and name != "The Ur-Dragon":
            pips["generic"] = max(0, pips["generic"] - 1)
        if is_dragon_spell and self.dragonlords_servant_in_play:
            pips["generic"] = max(0, pips["generic"] - 1)
        if is_dragon_spell and self.morophon_in_play:
            for c in "WUBRG":
                if pips[c] > 0:
                    pips[c] -= 1

        pips["total"] = (pips["generic"] + pips["W"] + pips["U"]
                         + pips["B"] + pips["R"] + pips["G"])
        return pips

    def _point(self, pool: ManaPool) -> ManaPool:
        """Record a point of the turn: the pool spendable now, whether a
        spell in the hand now is castable from it (with the cost reducers out
        now), the changelings on the battlefield now, and whether the
        Ur-Dragon is castable from it with the cost reducers out now."""
        self.points.append((pool, bool(can_cast_from_hand(self, pool)), self.changelings_in_play(),
                            pool.can_cast(self._effective_cost("The Ur-Dragon", UR_DRAGON_PIPS))))
        return pool

    def play_turn(self, turn_number: int):
        # Draw step, turn 1 included: the simulation models a four-player
        # free-for-all Commander game, in which no player skips the draw step
        # of their first turn (CR 103.8c).
        self.draw(1)

        self.tapped_lands.clear()
        self.land_drop_index = None

        # Land drop: best priority land in hand
        hand_lands = [(self._land_play_priority(c), c) for c in self.hand if self._is_land(c)]
        hand_lands.sort(reverse=True)
        if hand_lands:
            _, land_name = hand_lands[0]
            self.hand.remove(land_name)
            if land_name in TYPED_FETCH_LANDS:
                # Fetch resolves immediately: sac, search, put target into play (DEC-373).
                fetch_def = TYPED_FETCH_LANDS[land_name]
                target = self._find_best_fetchable(fetch_def["targets"])
                if target:
                    self.library.remove(target)
                    self.battlefield_lands.append(target)
                    self.land_drop_index = len(self.battlefield_lands) - 1
                    threshold = fetch_def.get("fetched_tapped_below_lands")
                    fetched_tapped = (
                        land_enters_tapped(target)
                        or (threshold is not None and len(self.battlefield_lands) < threshold)
                    )
                    if fetched_tapped:
                        self.tapped_lands.add(len(self.battlefield_lands) - 1)
                # No target left in library: fetch is sacrificed for nothing.
            else:
                tapped = land_enters_tapped(land_name)
                self.battlefield_lands.append(land_name)
                self.land_drop_index = len(self.battlefield_lands) - 1
                if tapped:
                    self.tapped_lands.add(len(self.battlefield_lands) - 1)

        # One pool for the turn's plays, each paid once: rocks (cheapest
        # priority), ramp spells (Three Visits / Nature's Lore), mana dorks,
        # cost reducers + Morophon (these matter for engine readiness), then
        # changelings (Dragon spells), cheap ones first to build the tribe.
        # A mana creature's output is read once, at the start of the turn:
        # an Elf or a colour that enters later in the turn does not add to
        # it (a floor). A point after the land drop and after each card paid
        # for.
        self.points = []
        pool = self._point(self.compute_mana_pool(turn_number))
        pool = self._try_cast_rocks(pool)
        pool = self._try_cast_ramp(pool)
        pool = self._try_cast_dorks(pool, turn_number)
        pool = self._try_cast_cost_reducers(pool)
        self._try_cast_changelings(pool)

        self.mana_per_turn.append(self.points)

    def _try_cast_rocks(self, pool: ManaPool) -> ManaPool:
        priority = ["Sol Ring", "Arcane Signet", "Fellwar Stone"]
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
            # Fetch a Forest-typed land from library (basic Forest, or Stomping Ground / Breeding Pool / Temple Garden / Overgrown Tomb / Karplusan Forest / Llanowar Wastes / triomes-with-G).
            target = self._find_best_forest_typed()
            if target is None:
                continue
            pool = pool.after_spending(pips)
            self.hand.remove(name)
            self.library.remove(target)
            self.battlefield_lands.append(target)
            # Nature's Lore / Three Visits put the land onto the battlefield
            # with no word on tapped: it enters by its own rule (Triomes
            # tapped). An untapped land's mana joins the pool.
            index = len(self.battlefield_lands) - 1
            if rdef["tapped"] or land_enters_tapped(target):
                self.tapped_lands.add(index)
            else:
                pool = ManaPool(pool.sources + compute_land_sources(target, self._other_lands(index)))
            return self._point(pool)
        return pool

    def _try_cast_dorks(self, pool: ManaPool, turn: int) -> ManaPool:
        # Sort by mana cost ascending
        candidates = []
        for name in self.hand:
            if name not in DORK_NAMES:
                continue
            # A card whose card data gives no cost stops the run rather than
            # being read as free.
            mana_cost = (self.metadata.get(name, {}).get("mana_cost") or "").strip()
            if not mana_cost:
                raise ValueError(f"{name}: no mana cost in the card data")
            pips = parse_mana_cost(mana_cost)
            candidates.append((pips["total"], name, pips))
        candidates.sort()
        for total, name, pips in candidates:
            effective = self._effective_cost(name, pips)
            if pool.can_cast(effective):
                pool = pool.after_spending(effective)
                self.hand.remove(name)
                self.battlefield_dorks.append({"name": name, "ready_turn": turn + 1})
                self.battlefield_creatures.append(name)
                self._point(pool)
        return pool

    def _try_cast_cost_reducers(self, pool: ManaPool) -> ManaPool:
        """Cast Dragonlord's Servant (2 CMC), Morophon (7 CMC) if affordable."""
        if "Dragonlord's Servant" in self.hand and not self.dragonlords_servant_in_play:
            mc = self.metadata.get("Dragonlord's Servant", {}).get("mana_cost", "")
            pips = parse_mana_cost(mc)
            effective = self._effective_cost("Dragonlord's Servant", pips)
            if pool.can_cast(effective):
                pool = pool.after_spending(effective)
                self.hand.remove("Dragonlord's Servant")
                self.battlefield_creatures.append("Dragonlord's Servant")
                self.dragonlords_servant_in_play = True
                self._point(pool)

        if "Morophon, the Boundless" in self.hand and not self.morophon_in_play:
            mc = self.metadata.get("Morophon, the Boundless", {}).get("mana_cost", "")
            pips = parse_mana_cost(mc)
            # Morophon ({7}) is a changeling, so a Dragon spell: eminence takes
            # {1} off, and Dragonlord's Servant another {1} when it is out.
            effective = self._effective_cost("Morophon, the Boundless", pips)
            if pool.can_cast(effective):
                pool = pool.after_spending(effective)
                self.hand.remove("Morophon, the Boundless")
                self.battlefield_creatures.append("Morophon, the Boundless")
                self.morophon_in_play = True
                self._point(pool)
        return pool

    def _try_cast_changelings(self, pool: ManaPool):
        """Cast changelings from hand cheapest-first to build the tribe. Only
        permanents: an instant or sorcery (by its front face) stays in the
        hand."""
        # Build candidate list with effective cost
        candidates = []
        for name in self.hand:
            if name not in self.changeling_set:
                continue
            if name in DORK_NAMES:
                continue  # already handled (Three Tree Mascot)
            if name == "Morophon, the Boundless":
                continue
            front_type = self.metadata.get(name, {}).get("type_line", "").split("//")[0]
            if "Instant" in front_type or "Sorcery" in front_type:
                continue
            mc = self.metadata.get(name, {}).get("mana_cost", "")
            if not mc:
                continue
            pips = parse_mana_cost(mc)
            if pips["total"] == 0:
                continue
            effective = self._effective_cost(name, pips)
            candidates.append((effective["total"], name, effective))
        candidates.sort()
        for total, name, effective in candidates:
            if pool.can_cast(effective):
                pool = pool.after_spending(effective)
                self.hand.remove(name)
                self.battlefield_creatures.append(name)
                if name == FIRDOCH_CORE:
                    pool = ManaPool(pool.sources + [FIRDOCH_CORE_SOURCE])
                self._point(pool)

    def _find_best_fetchable(self, typed_set: set[str]) -> str | None:
        """Best library land for a fetch: new colors first, untapped tiebreak (DEC-373)."""
        have_colors = self.colors_present()
        candidates = [c for c in self.library if c in typed_set]
        if not candidates:
            return None

        def score(name: str) -> tuple:
            colors = LAND_COLORS.get(name, frozenset()) & frozenset("WUBRG")
            new_colors = len(colors - have_colors)
            tapped = name in ALWAYS_TAPPED
            return (new_colors, -int(tapped), len(colors))

        candidates.sort(key=score, reverse=True)
        return candidates[0]

    def _find_best_forest_typed(self) -> str | None:
        forest_typed = {
            "Forest", "Stomping Ground", "Breeding Pool", "Temple Garden",
            "Overgrown Tomb",
            "Indatha Triome", "Ketria Triome", "Zagoth Triome",
        }
        have_colors = self.colors_present()

        candidates = [c for c in self.library if c in forest_typed]
        if not candidates:
            return None

        def score(name: str) -> tuple:
            colors = LAND_COLORS.get(name, frozenset()) & frozenset("WUBRG")
            new_colors = len(colors - have_colors)
            tapped = name in ALWAYS_TAPPED
            # Prefer untapped + new colors; tiebreak by total colors.
            return (-int(tapped), new_colors, len(colors))

        candidates.sort(key=score, reverse=True)
        return candidates[0]


def commander_mulligan(decklist: list[str], metadata: dict, land_set: set[str],
                       changeling_set: set[str], dragon_set: set[str],
                       elf_set: set[str]) -> GameState:
    attempt = 0
    while True:
        state = GameState(decklist, metadata, land_set, changeling_set, dragon_set, elf_set)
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
        effective = state._effective_cost(card, pips)
        if pool.can_cast(effective):
            castable.append(card)
    return castable


# --- Simulation ---

UR_DRAGON_PIPS = {"generic": 4, "W": 1, "U": 1, "B": 1, "R": 1, "G": 1, "total": 9, "X": False}


def run_simulation(decklist: list[str], metadata: dict,
                   changeling_set: set[str], dragon_set: set[str],
                   elf_set: set[str], num_games: int = NUM_GAMES) -> dict:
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

    # Hidden Legion-specific:
    changelings_by_turn = {t: [] for t in range(1, NUM_TURNS + 1)}
    ur_castable_by_turn = {t: 0 for t in range(1, NUM_TURNS + 1)}
    engine_ready_by_turn = {t: 0 for t in range(1, NUM_TURNS + 1)}

    for _ in range(num_games):
        state = commander_mulligan(decklist, metadata, land_set, changeling_set, dragon_set, elf_set)
        mulligan_attempts[state.mulligan_attempt] += 1
        hand_land_counts[state.count_lands_in_hand()] += 1

        cmd_cast_turn = None
        cast_every_turn = True

        for t in range(1, NUM_TURNS + 1):
            state.play_turn(t)

            # The turn's points: the total and each colour at their own
            # highest point; the Ur-Dragon, the engine and a castable spell
            # at one point.
            points = state.mana_per_turn[-1]
            pools = [pool for pool, _, _, _ in points]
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

            # Commander: Ur-Dragon ({4}{WUBRG}, 9 mana), with the cost reducers
            # out at each point (Eminence doesn't reduce Ur-Dragon itself).
            ur_at = [ur for _, _, _, ur in points]
            if cmd_cast_turn is None and any(ur_at):
                cmd_cast_turn = t
                commander_by_turn[t] += 1

            if any(ur_at):
                ur_castable_by_turn[t] += 1

            if any(castable for _, castable, _, _ in points):
                castable_spell_by_turn[t] += 1
            elif t <= 4:
                cast_every_turn = False

            # The land the turn's land drop put onto the battlefield, never
            # one a search spell found.
            if t <= 2 and state.land_drop_index in state.tapped_lands:
                tapped_land_turns[t] += 1

            chg_count = state.changelings_in_play()
            changelings_by_turn[t].append(chg_count)

            # Engine ready: Ur-Dragon castable AND >=1 changeling in play, at
            # one point.
            if any(ur and changelings >= 1 for _, _, changelings, ur in points):
                engine_ready_by_turn[t] += 1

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
        "changelings_by_turn": changelings_by_turn,
        "ur_castable_by_turn": ur_castable_by_turn,
        "engine_ready_by_turn": engine_ready_by_turn,
    }


def _run_chunk(args):
    decklist, metadata, num_games = args
    changeling_set = identify_changelings(metadata)
    dragon_set = identify_dragons(metadata)
    elf_set = identify_elves(metadata)
    return run_simulation(decklist, metadata, changeling_set, dragon_set, elf_set, num_games)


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

    result = exporter.export_hidden_legion(metadata)
    if not exporter.validate_output(result, "hidden-legion"):
        raise ValueError("export_hidden_legion produced invalid simulation output")
    return result


def main():
    parser = argparse.ArgumentParser(
        description="Monte Carlo mana base simulation for Hidden Legion (Ur-Dragon)")
    parser.add_argument("--json", action="store_true",
                        help="Write simulation.json instead of console output")
    args = parser.parse_args()

    with open(METADATA_FILE) as f:
        metadata = json.load(f)

    deck_file = PROJECT_ROOT / "data" / "commanders" / "hidden-legion" / "deck.json"
    with open(deck_file) as f:
        deck_data = json.load(f)

    print("Building Hidden Legion decklist...")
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
    print(f"Commander (Ur-Dragon, 9 CMC) castable by T7: "
          f"{stats['commander_by_turn'][7]/total*100:.1f}%")
    print(f"Commander castable by T8: {stats['commander_by_turn'][8]/total*100:.1f}%")
    print(f"Commander castable by T9: {stats['commander_by_turn'][9]/total*100:.1f}%")
    print(f"Engine ready (Ur-Dragon castable + 1+ changeling) by T8: "
          f"{stats['engine_ready_by_turn'][8]/total*100:.1f}%")
    print(f"Engine ready by T10: {stats['engine_ready_by_turn'][10]/total*100:.1f}%")
    print(f"Median changelings in play T6: "
          f"{statistics.median(stats['changelings_by_turn'][6]):.0f}")
    print(f"Median changelings in play T10: "
          f"{statistics.median(stats['changelings_by_turn'][10]):.0f}")


if __name__ == "__main__":
    main()
