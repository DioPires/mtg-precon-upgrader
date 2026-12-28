#!/usr/bin/env python3
"""Monte Carlo mana base simulation for Eternal Harvest (Meren of Clan Nel Toth).

Simulates 100,000 games measuring mana production, color balance, and curve
efficiency turns 1-10 for the Golgari decklist.

Commander: Meren of Clan Nel Toth ({2}{B}{G}, CMC 4)

Lands (approved mana-table fix, 2026-11-30): every land of the deck has its
own entry in `land_enters_tapped` (how it enters) and `compute_land_mana`
(what it makes untapped); a land with no entry in either stops the run with
an error naming the card, checked for every land of the decklist before the
first shuffle, whether or not a game draws it. The readings, from the card
texts:
- Crypt of Agadeem and Hagra Broodpit enter tapped and make {B} (Crypt of
  Agadeem's graveyard ability is not modelled: a floor).
- Darkbore Pathway is played as one face, kept for the game: the face that
  adds a commander colour the lands on the battlefield lack, the front face
  ({B}) on a tie (the goldfish's rule). A land's colours there are what it
  makes on that battlefield, tapped or not, as the pool reads it
  (compute_land_mana: Twilight Mire, a free {B} or {G}, counts for both).
  Its land-drop ranking still reads it as a land of both colours: the face is
  chosen as it is played.
- Takenuma, Bojuka Bog and Agadeem, the Undercrypt make {B}, Boseiju {G}:
  lands of one colour in the land drop, a paid mulligan's bottom and the
  searches' count, as in the pool (2026-12-28). Lands of equal rank go by
  name, the later first: Takenuma before a Swamp or a Forest, as a Swamp
  before a Forest.
- Urborg, Tomb of Yawgmoth ("Each land is a Swamp in addition to its other
  land types.", 2026-12-28): while it is out, each land on the battlefield
  makes {B} beside its own mana, from the turn Urborg enters, and Woodland
  Cemetery and Castle Locthwain see a Swamp. A land that makes only {C} makes
  {B} alone: no cost of the deck asks for {C}, so its {C} is dropped, as a
  pain land's is. A search reads printed types, and no land becomes basic. In
  the land drop a Forest and Boseiju, {B} or {G} beside Urborg, rank above the
  lands that make one colour and below the untapped lands of both colours;
  Dryad Arbor, {B} or {G} too but not on the turn it enters, and a land that
  gains only {B} keep their place. The searches of Verdant Catacombs,
  Sakura-Tribe Elder and Simulacrum Shaper count every land out as black, so
  they look for a Forest first (the Catacombs, with two lands out or fewer,
  for Overgrown Tomb before it). Floors: the Pathway keeps its front face on a
  tie, though its back would make {B} or {G}; Verdant Catacombs is cracked as
  it is played, never kept as a Swamp.
- Dryad Arbor is summoning sick: it enters untapped and makes no mana the
  turn it enters.
- Verdant Catacombs is cracked as it is played; the land it finds enters as
  its own text says (Underground Mortuary tapped, Vernal Fen tapped below two
  basic lands, Turbulent Fen by the rule below, Dryad Arbor summoning sick)
  and is the turn's land drop.
- Sakura-Tribe Elder and Simulacrum Shaper put the basic they find onto the
  battlefield tapped; with no basic land left in the library neither is cast
  (owner-approved 2026-12-27).
- Kept as they read (decision 3 of the approved plan): Agadeem, the
  Undercrypt never pays its 3 life (always tapped); Twilight Mire is a free
  {B} or {G} (the card makes {C} alone, and two mana of its colours for
  {B/G}); Turbulent Fen enters untapped once two other lands are out.

The "tapped land drop" figure (etbTapped, turns 1 and 2) counts the land the
turn's land drop put onto the battlefield, a fetched land included, when it
entered tapped; a land a creature's search finds and a summoning-sick Dryad
Arbor do not count.

Mana is read at the points of each turn (spendable-mana reading, owner-
approved 2026-11-30): after the land drop, and after each rock, mana creature
and land-search creature is paid for (what is left, plus a new rock's mana; a
mana creature and a basic found tapped add nothing that turn). The turn's
total and each colour are the highest over those points; Meren and "a spell
castable" count when payable at one of them.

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
DECK_FILE = PROJECT_ROOT / "data" / "commanders" / "eternal-harvest" / "deck.json"
METADATA_FILE = PROJECT_ROOT / "data" / "card-metadata.json"
JSON_OUTPUT = PROJECT_ROOT / "data" / "commanders" / "eternal-harvest" / "simulation.json"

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

    result = {"generic": 0, "B": 0, "G": 0, "hybrid": [], "total": 0, "X": False}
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
        elif re.fullmatch(r"[WUBRG]/[WUBRG]", sym):
            # A two-colour hybrid symbol ({B/G}, Fiend Artisan): one mana that
            # either of its colours pays (owner decision 2026-11-30).
            result["hybrid"].append(frozenset(sym.split("/")))
        elif re.fullmatch(r"[WUBRG]/P", sym):
            # A Phyrexian symbol ({G/P}, Birthing Pod) is paid with 2 life:
            # no mana (owner decision 2026-11-30).
            pass
        else:
            raise ValueError(
                f"mana_simulation_eternal_harvest: {{{sym}}} in {mana_cost} is not priced here: this module reads "
                "numbers, {X}, B and G, two-colour hybrid symbols and Phyrexian symbols (2 life)")
    result["total"] = result["generic"] + result["B"] + result["G"] + len(result["hybrid"])
    return result


# --- Rock definitions ---

ROCK_DEFS = {
    "Sol Ring":        {"cmc": 1, "B": 0, "G": 0, "C": 2, "burst": False},
    # The Soul Stone ({1}{B}) replaced Arcane Signet (DEC-348). Indestructible, taps {B} only.
    "The Soul Stone":  {"cmc": 2, "B": 1, "G": 0, "C": 0, "burst": False},
}

# --- Mana dork definitions ---
# Dorks are cast with {G} (CMC 1), produce mana from the turn AFTER they're cast.

DORK_DEFS = {
    "Birds of Paradise":    {"cmc": 1, "B": 1, "G": 1, "C": 0, "flexible": True},
    "Llanowar Elves":       {"cmc": 1, "B": 0, "G": 1, "C": 0, "flexible": False},
}

# --- Creature ramp definitions ---
# These fetch lands when cast. Modeled as delayed land additions.

CREATURE_RAMP = {
    # "put that card onto the battlefield tapped"; the sacrifice is read as part of the cast.
    "Sakura-Tribe Elder":  {"cmc": 2, "pips": {"generic": 1, "B": 0, "G": 1}, "tapped": True},
    # DEC-929: ETB basic fetch (tapped); the dies-draw is outside a mana model.
    "Simulacrum Shaper":   {"cmc": 3, "pips": {"generic": 1, "B": 0, "G": 2}, "tapped": True},
}

# --- Land definitions ---

B_PRODUCING_LANDS = {
    "Swamp", "Overgrown Tomb", "Command Tower", "Blooming Marsh",
    "Woodland Cemetery", "Llanowar Wastes", "Nurturing Peatland",
    "Darkbore Pathway", "Deathcap Glade", "Underground Mortuary",
    "Castle Locthwain", "Urborg, Tomb of Yawgmoth",
    "Twilight Mire", "Vernal Fen", "Turbulent Fen",
    "Undergrowth Stadium", "Crypt of Agadeem", "Hagra Mauling // Hagra Broodpit",
    "Takenuma, Abandoned Mire", "Bojuka Bog", "Agadeem's Awakening // Agadeem, the Undercrypt",
}

G_PRODUCING_LANDS = {
    "Forest", "Overgrown Tomb", "Command Tower", "Blooming Marsh",
    "Woodland Cemetery", "Llanowar Wastes", "Nurturing Peatland",
    "Darkbore Pathway", "Deathcap Glade", "Underground Mortuary",
    "Dryad Arbor", "Boseiju, Who Endures",
    "Twilight Mire", "Vernal Fen", "Turbulent Fen",
    "Undergrowth Stadium",
}

C_ONLY_LANDS = {
    "Phyrexian Tower", "High Market", "Volrath's Stronghold", "Hall of Echoes",
}

HAGRA = "Hagra Mauling // Hagra Broodpit"   # played as its land face, Hagra Broodpit
AGADEEM = "Agadeem's Awakening // Agadeem, the Undercrypt"   # played as its land face

# Darkbore Pathway: front face {B}, back face {G}; the colour sets above hold
# it as both (its land-drop ranking); its face is chosen as it is played.
PATHWAY = "Darkbore Pathway"
PATHWAY_FACES = ("B", "G")   # front, back
COMMANDER_COLOURS = {"B", "G"}

# Lands that enter tapped, with no condition. Agadeem, the Undercrypt: its 3
# life is never paid (kept reading).
ALWAYS_TAPPED_LANDS = {"Bojuka Bog", "Underground Mortuary", "Crypt of Agadeem", HAGRA, AGADEEM}

# Lands that enter untapped, with no condition. Overgrown Tomb: its 2 life is
# paid. Undergrowth Stadium: a four-player game has two or more opponents.
# Verdant Catacombs is cracked as it is played (play_turn). Dryad Arbor
# enters untapped, summoning sick (GameState.sick_lands).
UNTAPPED_LANDS = {
    "Swamp", "Forest", "Command Tower", "Overgrown Tomb", "Llanowar Wastes",
    "Nurturing Peatland", "Verdant Catacombs", PATHWAY, "Undergrowth Stadium",
    "Phyrexian Tower", "High Market", "Boseiju, Who Endures",
    "Urborg, Tomb of Yawgmoth", "Dryad Arbor", "Takenuma, Abandoned Mire",
    "Twilight Mire", "Volrath's Stronghold", "Hall of Echoes",
}

# Lands that are creatures: summoning sick the turn they enter.
LAND_CREATURES = {"Dryad Arbor"}

# Lands with Swamp subtype (for Urborg, Woodland Cemetery checks, fetch targets)
SWAMP_TYPED_LANDS = {"Swamp", "Overgrown Tomb", "Underground Mortuary", "Vernal Fen", "Turbulent Fen"}
# Lands with Forest subtype
FOREST_TYPED_LANDS = {"Forest", "Overgrown Tomb", "Dryad Arbor", "Underground Mortuary", "Vernal Fen", "Turbulent Fen"}

BASIC_SWAMPS = {"Swamp"}
BASIC_FORESTS = {"Forest"}


def build_decklist(deck_data: dict) -> list[str]:
    """Build the 99-card decklist for Eternal Harvest."""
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

def has_urborg(battlefield_lands: list[str]) -> bool:
    return "Urborg, Tomb of Yawgmoth" in battlefield_lands


def count_basics(battlefield_lands: list[str]) -> int:
    return sum(1 for l in battlefield_lands if l in BASIC_SWAMPS or l in BASIC_FORESTS)


def land_enters_tapped(name: str, battlefield_lands: list[str]) -> bool:
    """Determine if a land enters tapped, given the lands already on the
    battlefield. A land with no entry here stops the run."""
    urborg = has_urborg(battlefield_lands)
    other_count = len(battlefield_lands)

    if name in ALWAYS_TAPPED_LANDS:
        return True

    if name in UNTAPPED_LANDS:
        return False

    if name == "Deathcap Glade":
        return other_count < 2

    if name == "Woodland Cemetery":
        if urborg:
            return False
        has_swamp_or_forest = any(
            l in SWAMP_TYPED_LANDS or l in FOREST_TYPED_LANDS
            for l in battlefield_lands
        )
        return not has_swamp_or_forest

    if name == "Blooming Marsh":
        return other_count >= 3

    if name == "Vernal Fen":
        return count_basics(battlefield_lands) < 2

    if name == "Turbulent Fen":
        # "Enters tapped unless your opponents control eight or more lands."
        # Opponent boards are not tracked; the module reads it as untapped once
        # two other lands of ours are out (the third land, kept reading: the
        # goldfish's table reads the fourth land, DEC-688 / DEC-929). The same
        # rule applies when Verdant Catacombs finds it.
        return other_count < 2

    if name == "Castle Locthwain":
        if urborg:
            return False
        swamp_in_play = any(l in SWAMP_TYPED_LANDS for l in battlefield_lands)
        return not swamp_in_play

    raise ValueError(f"mana_simulation_eternal_harvest: no land entry for {name}")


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

        # Hybrid symbols: each from black, green or flexible mana it allows.
        for colours in pips.get("hybrid", []):
            if "B" in colours and avail_B:
                avail_B -= 1
            elif "G" in colours and avail_G:
                avail_G -= 1
            elif colours & {"B", "G"} and avail_flex:
                avail_flex -= 1
            else:
                return False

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

        # Spend each hybrid symbol as can_cast pays it.
        for colours in pips.get("hybrid", []):
            if "B" in colours and pool.B:
                pool.B -= 1
            elif "G" in colours and pool.G:
                pool.G -= 1
            elif colours & {"B", "G"} and pool.flexible:
                pool.flexible -= 1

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


def compute_land_mana(name: str, battlefield_lands: list[str],
                      pathway_face: str | None = None) -> tuple[int, int, int, int]:
    """Return (B, G, C, flexible) mana a single untapped land produces, given
    the lands on the battlefield and the face Darkbore Pathway was played as
    ("B" or "G"). Beside Urborg every land is a Swamp too: {B} beside its own
    mana, {C} dropped (module docstring). A land with no entry here stops the
    run."""
    urborg = has_urborg(battlefield_lands)

    # {C} only: Phyrexian Tower, High Market, Volrath's Stronghold, Hall of
    # Echoes (their other abilities make no mana or are not modelled).
    if name in C_ONLY_LANDS:
        return (1, 0, 0, 0) if urborg else (0, 0, 1, 0)

    if name == PATHWAY:
        if pathway_face == "B":
            return (1, 0, 0, 0)
        if pathway_face == "G":
            # With Urborg the face is also a Swamp: {B} or {G}, as a Forest.
            return (0, 0, 0, 1) if urborg else (0, 1, 0, 0)
        raise ValueError(f"mana_simulation_eternal_harvest: {PATHWAY} has no face ({pathway_face!r})")

    if name == "Urborg, Tomb of Yawgmoth":
        return (1, 0, 0, 0)

    if name == "Verdant Catacombs":
        # Should already be cracked; if somehow on board, treat as 0
        return (0, 0, 0, 0)

    if name == "Castle Locthwain":
        b = 1
        return (b, 0, 0, 0)

    if name == "Boseiju, Who Endures":
        return (0, 0, 0, 1) if urborg else (0, 1, 0, 0)

    if name == "Takenuma, Abandoned Mire":
        return (1, 0, 0, 0)

    if name == "Bojuka Bog":
        return (1, 0, 0, 0)

    if name == "Dryad Arbor":
        return (0, 0, 0, 1) if urborg else (0, 1, 0, 0)

    if name in {AGADEEM, HAGRA, "Crypt of Agadeem"}:
        # {B} (Crypt of Agadeem's graveyard ability is not modelled).
        return (1, 0, 0, 0)

    # Dual lands (produce B or G -> flexible)
    if name in {
        "Overgrown Tomb", "Command Tower", "Blooming Marsh",
        "Woodland Cemetery", "Llanowar Wastes", "Nurturing Peatland",
        "Deathcap Glade", "Underground Mortuary",
        "Twilight Mire", "Vernal Fen", "Turbulent Fen",
        "Undergrowth Stadium",
    }:
        f = 1
        return (0, 0, 0, f)

    # Basic Swamp
    if name == "Swamp":
        b = 1
        if urborg:
            pass  # No Crypt Ghast in this deck
        return (b, 0, 0, 0)

    # Basic Forest
    if name == "Forest":
        g = 1
        if urborg:
            # Urborg makes Forest also a Swamp, but it still taps for G
            # Model as flexible (can produce B via Urborg or G natively)
            return (0, 0, 0, 1)
        return (0, g, 0, 0)

    raise ValueError(f"mana_simulation_eternal_harvest: no land entry for {name}")


MAX_MULLIGANS = 2


def should_mulligan(hand: list[str], land_set: set[str]) -> bool:
    """Mulligan if 0-1 mana sources (lands + rocks + dorks)."""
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
        # Each turn's points (module docstring): the pool spendable at each.
        self.points_per_turn: list[list[ManaPool]] = []
        self.mulligan_attempt = 0
        self.pathway_face: str | None = None   # "B" or "G" once Darkbore Pathway is played
        self.sick_lands: set[int] = set()   # land creatures that entered this turn
        self.land_drop_idx: int | None = None   # the land this turn's land drop put out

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
        elif name == "Urborg, Tomb of Yawgmoth":
            base += 6  # Fixes all lands to Swamps
        elif has_urborg(self.battlefield_lands) and name in {"Forest", "Boseiju, Who Endures"}:
            base += 4  # {B} or {G} beside Urborg
        elif name in B_PRODUCING_LANDS or name in G_PRODUCING_LANDS:
            base += 2

        return base

    def _land_colours(self, land: str) -> set[str]:
        """The colours a land on the battlefield adds: Darkbore Pathway its
        played face's; any other land by the colour sets."""
        if land == PATHWAY:
            return {self.pathway_face}
        return ({"B"} if land in B_PRODUCING_LANDS else set()) | ({"G"} if land in G_PRODUCING_LANDS else set())

    def _colour_sources(self) -> tuple[int, int]:
        """(black, green) lands on the battlefield: beside Urborg every land
        is black."""
        colours = [self._land_colours(l) for l in self.battlefield_lands]
        urborg = has_urborg(self.battlefield_lands)
        return sum(urborg or "B" in c for c in colours), sum("G" in c for c in colours)

    def _choose_pathway_face(self) -> str:
        """The goldfish's rule: the face that adds a commander colour the lands
        on the battlefield lack, the front face on a tie. A land's colours are
        what it makes on this battlefield (compute_land_mana, the pool's
        reading), beside Urborg {B} too."""
        present = set()
        for land in self.battlefield_lands:
            b, g, _, flexible = compute_land_mana(land, self.battlefield_lands, self.pathway_face)
            present |= ({"B"} if b or flexible else set()) | ({"G"} if g or flexible else set())
        front = PATHWAY_FACES[0]
        return max(PATHWAY_FACES, key=lambda face: (face in COMMANDER_COLOURS - present, face == front))

    def _put_land(self, card: str):
        """Put a land onto the battlefield as the turn's land drop (played, or
        found by the fetch land played), as its own text says."""
        if card == PATHWAY:
            self.pathway_face = self._choose_pathway_face()
        tapped = land_enters_tapped(card, self.battlefield_lands)
        self.battlefield_lands.append(card)
        self.land_drop_idx = len(self.battlefield_lands) - 1
        if tapped:
            self.tapped_lands.add(self.land_drop_idx)
        if card in LAND_CREATURES:
            self.sick_lands.add(self.land_drop_idx)

    def _resolve_fetch(self):
        """Resolve a fetch land: search library for a land card, which enters
        as the turn's land drop (_put_land)."""
        b_sources, g_sources = self._colour_sources()

        fetchable = []
        for i, card in enumerate(self.library):
            if card in SWAMP_TYPED_LANDS or card in FOREST_TYPED_LANDS or card in BASIC_SWAMPS or card in BASIC_FORESTS:
                fetchable.append((i, card))

        if not fetchable:
            return

        # Prefer Overgrown Tomb early (both colors), then basic matching color need
        tomb = [(i, c) for i, c in fetchable if c == "Overgrown Tomb"]
        if tomb and len(self.battlefield_lands) <= 2:
            idx, card = tomb[0]
            self.library.pop(idx)
            self._put_land(card)
            return

        if b_sources <= g_sources:
            swamps = [(i, c) for i, c in fetchable if c == "Swamp"]
            if swamps:
                idx, card = swamps[0]
                self.library.pop(idx)
                self._put_land(card)
                return
        else:
            forests = [(i, c) for i, c in fetchable if c == "Forest"]
            if forests:
                idx, card = forests[0]
                self.library.pop(idx)
                self._put_land(card)
                return

        # Fallback: fetch first available
        idx, card = fetchable[0]
        self.library.pop(idx)
        self._put_land(card)

    def _fetch_basic_land(self, enters_tapped: bool):
        """Fetch a basic land from library and put it on battlefield: a
        Swamp or a Forest, whichever colour has fewer sources. It is not the
        turn's land drop."""
        b_sources, g_sources = self._colour_sources()

        if b_sources <= g_sources:
            targets = [i for i, c in enumerate(self.library) if c == "Swamp"]
            if not targets:
                targets = [i for i, c in enumerate(self.library) if c == "Forest"]
        else:
            targets = [i for i, c in enumerate(self.library) if c == "Forest"]
            if not targets:
                targets = [i for i, c in enumerate(self.library) if c == "Swamp"]

        if targets:
            idx = targets[0]
            card = self.library.pop(idx)
            self.battlefield_lands.append(card)
            if enters_tapped:
                self.tapped_lands.add(len(self.battlefield_lands) - 1)

    def compute_mana_pool(self) -> ManaPool:
        """Calculate total available mana from all untapped lands + rocks + dorks."""
        pool = ManaPool()

        for i, land in enumerate(self.battlefield_lands):
            if i in self.tapped_lands or i in self.sick_lands:
                continue
            b, g, c, f = compute_land_mana(land, self.battlefield_lands, self.pathway_face)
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

        # Untap all; land creatures that entered last turn are no longer sick
        self.tapped_lands.clear()
        self.sick_lands.clear()
        self.land_drop_idx = None
        for name in list(self.burst_rocks_active.keys()):
            self.burst_rocks_active[name] = False

        # Activate dorks that were on battlefield last turn (summoning sickness resolved)
        self.dorks_active = list(self.battlefield_dorks)

        # Play best land from hand
        hand_lands = [(self._land_play_priority(c), c) for c in self.hand if self._is_land(c)]
        hand_lands.sort(reverse=True)

        if hand_lands:
            _, land_name = hand_lands[0]
            self.hand.remove(land_name)

            if land_name == "Verdant Catacombs":
                self._resolve_fetch()
            else:
                self._put_land(land_name)

        # Point 0, then try to cast rocks/dorks/creature ramp
        self.points_per_turn.append([])
        pool = self.compute_mana_pool()
        self._record_point(pool)
        self._try_cast_ramp(pool)

    def _try_cast_ramp(self, pool: ManaPool):
        """Try to cast mana rocks, dorks, and creature ramp from hand, priority order."""
        # Priority: Sol Ring > 2-CMC rock > 1-CMC dorks > creature ramp
        priority_order = [
            ("rock", "Sol Ring"),
            ("rock", "The Soul Stone"),
            ("dork", "Llanowar Elves"),
            ("dork", "Birds of Paradise"),
            ("creature_ramp", "Sakura-Tribe Elder"),
            ("creature_ramp", "Simulacrum Shaper"),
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
                # Dorks cost {G} (CMC 1).
                pips = {"generic": 0, "B": 0, "G": 1}
                if pool.can_cast(pips):
                    pool = pool.after_spending(pips)
                    self.hand.remove(name)
                    self.battlefield_dorks.append(name)
                    # Dorks have summoning sickness — mana available next turn
                    self._record_point(pool)

            elif ramp_type == "creature_ramp":
                cramp = CREATURE_RAMP[name]
                pips = cramp["pips"]
                if not (BASIC_SWAMPS | BASIC_FORESTS).isdisjoint(self.library) and pool.can_cast(pips):
                    pool = pool.after_spending(pips)
                    self.hand.remove(name)
                    for _ in range(cramp.get("count", 1)):
                        self._fetch_basic_land(cramp["tapped"])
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
        # Known limit: a cost of Phyrexian symbols only (paid with life) reads as 0 and is skipped here.
        if pips["total"] == 0 and not pips["X"]:
            continue
        if pool.can_cast(pips):
            castable.append(card)
    return castable


# --- Static analysis ---

def print_static_analysis(decklist: list[str], metadata: dict, classified: dict):
    """Print pre-simulation static analysis."""
    print("=" * 65)
    print("STATIC ANALYSIS — ETERNAL HARVEST")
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
    # Every land has an entry in the land tables: one with none stops the run,
    # before the first shuffle, whether or not a game draws it.
    for name in sorted(land_set):
        land_enters_tapped(name, [])
        compute_land_mana(name, [], "B")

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
            total = max(p.total for p in points)
            b_avail = max(p.B + p.flexible for p in points)
            g_avail = max(p.G + p.flexible for p in points)

            mana_by_turn[t].append(total)
            b_by_turn[t].append(b_avail)
            g_by_turn[t].append(g_avail)

            if b_avail == 0:
                zero_b_by_turn[t] += 1
            if g_avail == 0:
                zero_g_by_turn[t] += 1

            # Commander castable: Meren {2}{B}{G} = 4 total, 1B, 1G
            cmd_pips = {"generic": 2, "B": 1, "G": 1}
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

            # The land drop's land, when it entered tapped (not a land a
            # creature's search found, nor a summoning-sick Dryad Arbor).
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
    print(f"MONTE CARLO SIMULATION — ETERNAL HARVEST ({NUM_GAMES:,} games, {NUM_TURNS} turns)")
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

    print(f"\n  Commander castable (Meren of Clan Nel Toth, {{2}}{{B}}{{G}}):")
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
        print(f"  Commander by T3: {cmd_by_t3:.0f}% — realistic T3 Meren")
    elif cmd_by_t4 > 50:
        print(f"  Commander by T4: {cmd_by_t4:.0f}% — realistic T4 Meren (T3: {cmd_by_t3:.0f}%)")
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

    result = exporter.export_golgari(metadata)
    if not exporter.validate_output(result, "eternal-harvest"):
        raise ValueError("export_golgari produced invalid simulation output")
    return result


def main():
    parser = argparse.ArgumentParser(
        description="Monte Carlo mana base simulation for Eternal Harvest (Meren)")
    parser.add_argument("--json", action="store_true",
                        help="Write simulation.json instead of console output")
    args = parser.parse_args()

    with open(DECK_FILE) as f:
        deck_data = json.load(f)
    with open(METADATA_FILE) as f:
        metadata = json.load(f)

    print("Building Eternal Harvest decklist...")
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
