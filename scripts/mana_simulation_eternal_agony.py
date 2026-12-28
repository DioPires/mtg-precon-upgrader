#!/usr/bin/env python3
"""Monte Carlo mana base simulation for Eternal Agony (Valgavoth, Harrower of Souls).

Simulates 100,000 games measuring mana production, color balance, and curve
efficiency turns 1-10 for the Rakdos decklist.

Commander: Valgavoth, Harrower of Souls ({2}{B}{R}, CMC 4) — DEC-362 swap;
The Lord of Pain moved into the 99.

Lands (approved mana-table fix, 2026-11-30): every land of the deck has its
own entry in `land_enters_tapped` (how it enters) and `compute_land_mana`
(what it makes untapped); a land with no entry in either stops the run with
an error naming the card, checked for every land of the decklist before the
first shuffle, whether or not a game draws it. The readings, from the card
texts:
- Blightstep Pathway // Searstep Pathway is played as one face, kept for the
  game: the face that adds a commander colour the lands on the battlefield
  lack, the front face ({B}) on a tie (the goldfish's rule). A land's colours
  there are what it makes on that battlefield, tapped or not, as the pool
  reads it (compute_land_mana: Tainted Peak beside a Swamp makes {B} or {R};
  Crypt Ghast's extra {B} is not a land's colour). Its land-drop
  ranking reads it as an untapped land of both colours: the face is chosen as
  it is played.
- Mount Doom and Exotic Orchard make {B} or {R} (Exotic Orchard: the
  commander's colours; a goldfish has no opponents). Turbulent Crater makes
  {B} or {R} and enters untapped from the fourth land drop (DEC-946).
- Urborg, Tomb of Yawgmoth ("Each land is a Swamp in addition to its other
  land types.", 2026-12-28): while it is out, each land on the battlefield
  makes {B} beside its own mana, from the turn Urborg enters, and Dragonskull
  Summit, Castle Locthwain, Tainted Peak and Cabal Coffers' count see it as a
  Swamp. A land that makes only {C} makes {B} alone: no cost of the deck asks
  for {C}, so its {C} is dropped, as a pain land's is. Cabal Coffers makes one
  {B}, as a Swamp, when its own ability nets less. A search reads printed
  types, and no land becomes basic. In the land drop a Mountain, {B} or {R}
  beside Urborg, ranks above the lands that make one colour and below the
  untapped lands of both colours; a land that gains only {B} keeps its place;
  the fetch land's choice counts every land out as black. Floors: the Pathway
  keeps its front face on a tie, though its back would make {B} or {R}; the
  fetch land is cracked as it is played, never kept as a Swamp.
- Crypt Ghast adds one {B} for each Swamp tapped for mana: the Swamp-typed
  lands (Swamp, Leechridden Swamp, Blood Crypt, Smoldering Marsh, Turbulent
  Crater) and, while Urborg, Tomb of Yawgmoth is out, every land. Kept as
  they read: Cabal Coffers (its own count of Swamps, never doubled) and
  Graven Cairns (its filter ability is not played, "conservative": {C}, or
  {B} beside Urborg).
- Cabal Coffers ("{2}, {T}: Add {B} for each Swamp you control.") is read as
  that many {B} less two. Its {2} is not taken out of the colours the other
  lands report: a turn can report red that the activation spent (reads high),
  and black reads low when mana that is not black could pay it.
- Limits of the land drop: untapped lands of one colour or none (Urborg, played
  first of them, aside) share one place, whatever they make, and the later
  name goes first: Swamp, Shivan Gorge, Phyrexian Tower, Mountain (without
  Urborg), Graven Cairns, Castle Locthwain, Cabal Coffers (also when it would
  net several mana), Ash Barrens. Tainted Peak goes before them, also with no
  Swamp out, when it makes only {C}. Blackcleave Cliffs waits for the lands of
  both colours that always enter untapped, and can then enter tapped.
- Bloodstained Mire is cracked as it is played; the land it finds enters as
  its own text says (Smoldering Marsh tapped below two basic lands,
  Leechridden Swamp tapped, Turbulent Crater tapped before the fourth land).
- Rakdos Signet ("{1}, {T}: Add {B}{R}."): on the turn it is cast it adds
  mana only when one mana is left after its cost to pay its {1}, which it
  turns into {B}{R} (signet_on_its_cast_turn); with none left it adds
  nothing that turn. Later turns keep the stand-in: one mana of either
  colour.

Mana is read at the points of each turn (spendable-mana reading, owner-
approved 2026-11-30): after the land drop, and after each rock and Crypt
Ghast are paid for (what is left, plus a new rock's mana). The turn's total
and each colour are the highest over those points; Valgavoth and "a spell
castable" count when payable at one of them. Crypt Ghast's extra {B} counts
from the turn after it is cast: the pool does not track which lands paid for
it, so a Swamp left untapped that turn gets none (a floor).

Generic takes {C}; then mana of one colour, in the order W, U, B, R, G; then
wider mana, the fewest colours first, among equals as they stand. An
exception: the {1} of a Rakdos Signet on its cast turn, with no {C} and both a
{B} and a {R} left, is paid by either, and the one kept is mana of either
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
DECK_FILE = PROJECT_ROOT / "data" / "commanders" / "eternal-agony" / "deck.json"
METADATA_FILE = PROJECT_ROOT / "data" / "card-metadata.json"
JSON_OUTPUT = PROJECT_ROOT / "data" / "commanders" / "eternal-agony" / "simulation.json"

NUM_GAMES = 100_000
NUM_TURNS = 10

# --- Mana cost parser ---

def parse_mana_cost(mana_cost: str) -> dict:
    """Parse mana_cost string into pip breakdown.

    "{3}{B}{R}" -> {generic: 3, B: 1, R: 1, total: 5}
    "{B}{B}{B}" -> {generic: 0, B: 3, R: 0, total: 3}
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
                f"mana_simulation_eternal_agony: {{{sym}}} in {mana_cost} is not priced here: this module reads "
                "numbers, {X}, B and R and Phyrexian symbols (2 life); "
                "a two-colour hybrid symbol is read in mana_simulation_perpetual_bloom.py")
    result["total"] = result["generic"] + result["B"] + result["R"]
    return result


# --- Rock definitions ---

ROCK_DEFS = {
    "Sol Ring":              {"cmc": 1, "B": 0, "R": 0, "C": 2, "burst": False},
    "Arcane Signet":         {"cmc": 2, "B": 1, "R": 1, "C": 0, "burst": False, "flexible": True},
    "Rakdos Signet":         {"cmc": 2, "B": 1, "R": 1, "C": 0, "burst": False, "flexible": True, "signet": True},
    "Talisman of Indulgence": {"cmc": 2, "B": 1, "R": 1, "C": 0, "burst": False, "flexible": True},
}

# --- Land definitions ---

PATHWAY = "Blightstep Pathway // Searstep Pathway"
PATHWAY_FACES = ("B", "R")   # front, back
COMMANDER_COLOURS = {"B", "R"}

# Blood Crypt: its 2 life is paid. Luxury Suite: a four-player game has two
# or more opponents. Exotic Orchard: the commander's colours. The Pathway is
# here for its land-drop ranking; its mana is the face it was played as.
ALWAYS_UNTAPPED_DUALS = {"Blood Crypt", "Command Tower", "Luxury Suite", "Sulfurous Springs", PATHWAY,
                         "Mount Doom", "Exotic Orchard"}

# Single-colour, colourless and other lands that enter untapped with no
# condition. Bloodstained Mire is cracked as it is played (play_turn).
UNTAPPED_LANDS = {
    "Swamp", "Mountain", "Ash Barrens", "Graven Cairns", "Tainted Peak", "Shivan Gorge",
    "Phyrexian Tower", "Bloodstained Mire", "Urborg, Tomb of Yawgmoth", "Cabal Coffers",
}

BASIC_SWAMPS = {"Swamp"}
BASIC_MOUNTAINS = {"Mountain"}

# Lands with Swamp subtype (for Urborg/Coffers counting)
SWAMP_TYPED_LANDS = {"Swamp", "Blood Crypt", "Smoldering Marsh", "Leechridden Swamp", "Turbulent Crater"}
MOUNTAIN_TYPED_LANDS = {"Mountain", "Blood Crypt", "Smoldering Marsh", "Turbulent Crater"}

# Lands that produce B
B_PRODUCING_LANDS = {
    "Swamp", "Blood Crypt", "Command Tower", "Luxury Suite", "Sulfurous Springs",
    "Blackcleave Cliffs", "Dragonskull Summit", "Turbulent Crater", "Smoldering Marsh",
    "Haunted Ridge", PATHWAY, "Castle Locthwain",
    "Urborg, Tomb of Yawgmoth", "Leechridden Swamp", "Mount Doom", "Exotic Orchard",
}

# Lands that produce R
R_PRODUCING_LANDS = {
    "Mountain", "Blood Crypt", "Command Tower", "Luxury Suite", "Sulfurous Springs",
    "Blackcleave Cliffs", "Dragonskull Summit", "Turbulent Crater", "Smoldering Marsh",
    "Haunted Ridge", PATHWAY, "Mount Doom", "Exotic Orchard",
}

# Colorless-only lands
C_ONLY_LANDS = {
    "Ash Barrens", "Graven Cairns", "Phyrexian Tower",
    "Cabal Coffers", "Shivan Gorge",
}

# Tainted Peak: C always, B/R only with Swamp in play
# Bloodstained Mire: fetches, handled specially


def build_decklist(deck_data: dict) -> list[str]:
    """Build the 99-card decklist for Eternal Agony.

    Reads the flat decklist array directly. Each entry has {name, type} with
    optional quantity field. Commander is in the command zone (not in decklist).
    """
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


def count_swamps(battlefield_lands: list[str]) -> int:
    """Count lands with Swamp subtype on battlefield."""
    if has_urborg(battlefield_lands):
        return len(battlefield_lands)
    count = 0
    for land in battlefield_lands:
        if land in SWAMP_TYPED_LANDS:
            count += 1
    return count


def count_basics(battlefield_lands: list[str]) -> int:
    return sum(1 for l in battlefield_lands if l in BASIC_SWAMPS or l in BASIC_MOUNTAINS)


def land_enters_tapped(name: str, battlefield_lands: list[str]) -> bool:
    """Determine if a land enters tapped, given the lands already on the
    battlefield. A land with no entry here stops the run."""
    urborg = has_urborg(battlefield_lands)
    other_count = len(battlefield_lands)  # the new land isn't on board yet
    basics = count_basics(battlefield_lands)

    # Urborg makes all lands Swamps, satisfying "Swamp or Mountain" checks
    has_swamp_or_mountain = urborg or any(
        l in SWAMP_TYPED_LANDS or l in MOUNTAIN_TYPED_LANDS
        for l in battlefield_lands
    )

    if name == "Leechridden Swamp":
        return True  # always enters tapped

    if name in ALWAYS_UNTAPPED_DUALS or name in UNTAPPED_LANDS:
        return False

    if name == "Blackcleave Cliffs":
        return other_count >= 3

    if name == "Dragonskull Summit":
        if urborg:
            return False
        return not has_swamp_or_mountain

    if name == "Turbulent Crater":
        # DEC-946 (replaced Foreboding Ruins). Untapped once opponents control
        # 8+ lands. Opponent boards are not tracked; under the vanilla 4-player
        # model that holds from your turn 4 in every seat (turn 3 only in seats
        # 3-4), so gate on this being at least the 4th land drop (conservative;
        # same model as Turbulent Crater in hoard-and-bleed, DEC-929).
        return other_count < 3

    if name == "Smoldering Marsh":
        return basics < 2

    if name == "Haunted Ridge":
        return other_count < 2

    if name == "Castle Locthwain":
        if urborg:
            return False
        swamp_in_play = any(l in SWAMP_TYPED_LANDS for l in battlefield_lands)
        return not swamp_in_play

    raise ValueError(f"mana_simulation_eternal_agony: no land entry for {name}")


class ManaPool:
    """Tracks available B, R, C mana and flexible sources."""
    def __init__(self):
        self.B = 0
        self.R = 0
        self.C = 0
        self.flexible = 0  # can be B or R

    @property
    def total(self):
        return self.B + self.R + self.C + self.flexible

    def can_cast(self, pips: dict) -> bool:
        """Check if we can cast a spell with the given pip requirements."""
        need_B = pips["B"]
        need_R = pips["R"]
        need_generic = pips["generic"]

        avail_B = self.B
        avail_R = self.R
        avail_C = self.C
        avail_flex = self.flexible

        # Assign fixed B sources to B pips
        used_B = min(avail_B, need_B)
        remaining_B = need_B - used_B
        avail_B -= used_B

        # Assign fixed R sources to R pips
        used_R = min(avail_R, need_R)
        remaining_R = need_R - used_R
        avail_R -= used_R

        # Use flexible for remaining colored needs
        remaining_colored = remaining_B + remaining_R
        if avail_flex < remaining_colored:
            return False
        avail_flex -= remaining_colored

        # Remaining generic from leftover B, R, C, flexible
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

        # Spend fixed B
        from_B = min(pool.B, need_B)
        pool.B -= from_B
        need_B -= from_B

        # Spend fixed R
        from_R = min(pool.R, need_R)
        pool.R -= from_R
        need_R -= from_R

        # Spend flexible on remaining colored
        flex_colored = need_B + need_R
        pool.flexible -= flex_colored

        # Spend generic: C first, then leftover B/R, then flexible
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


def is_swamp(name: str, battlefield_lands: list[str]) -> bool:
    """A land with the Swamp type: printed (SWAMP_TYPED_LANDS), or any land
    while Urborg, Tomb of Yawgmoth is on the battlefield."""
    return name in SWAMP_TYPED_LANDS or has_urborg(battlefield_lands)


def signet_on_its_cast_turn(pool: ManaPool) -> ManaPool:
    """Rakdos Signet ("{1}, {T}: Add {B}{R}.") at the point after it is cast:
    one mana left in the pool pays its {1} and becomes {B}{R}; with none
    left it adds nothing that turn. The mana paid is {C} first; with no {C}
    and both a {B} and a {R} left, either may pay, so the one kept is
    mana of either colour (whichever pays, the pool keeps {B}, {R} and the
    other half of {B}{R}); otherwise after_spending's generic order.
    Later turns keep the stand-in of compute_mana_pool (one mana of either
    colour)."""
    if pool.total == 0:
        return pool
    if pool.C == 0 and pool.B and pool.R:
        pool.flexible += 1
        return pool
    pool = pool.after_spending({"generic": 1, "B": 0, "R": 0})
    pool.B += 1
    pool.R += 1
    return pool


def compute_land_mana(name: str, battlefield_lands: list[str], has_crypt_ghast: bool,
                      pathway_face: str | None = None) -> tuple[int, int, int, int]:
    """Return (B, R, C, flexible) mana a single untapped land produces, given
    the lands on the battlefield, whether Crypt Ghast is out, and the face
    Blightstep Pathway // Searstep Pathway was played as ("B" or "R"). A land
    with no entry here stops the run.

    flexible = can produce B or R (dual lands, Command Tower, etc.)
    Beside Urborg every land is a Swamp too: {B} beside its own mana, {C}
    dropped (module docstring).
    Crypt Ghast: one extra {B} for each Swamp tapped for mana (is_swamp).
    """
    urborg = has_urborg(battlefield_lands)

    # Special cases first (kept readings: no Crypt Ghast bonus)
    if name == "Cabal Coffers":
        swamps = count_swamps(battlefield_lands)
        net = max(0, swamps - 2)
        if has_crypt_ghast:
            net *= 2  # Crypt Ghast doubles each Swamp's B production, but Coffers isn't a Swamp...
            # Actually: Crypt Ghast triggers per Swamp, Coffers adds B per Swamp.
            # Coffers itself is not a Swamp (unless Urborg). Model: Coffers produces net B.
            # If Urborg active, Coffers IS a Swamp, so Crypt Ghast would add extra B.
            # Simplification: Coffers produces net B = swamps - 2.
            # Crypt Ghast adds 1 extra B per Swamp tapped for mana, not per Coffers activation.
            # Don't double Coffers output. Reset.
            net = max(0, swamps - 2)
        if urborg:
            net = max(net, 1)  # or tapped as the Swamp it is
        return (net, 0, 0, 0)

    if name == "Graven Cairns":
        # Default: {C}. Filter mode requires B/R input from elsewhere.
        # Model as C-only for simplicity (conservative).
        return (1, 0, 0, 0) if urborg else (0, 0, 1, 0)

    if name == "Bloodstained Mire":
        # Should already be cracked; if somehow on board, treat as 0
        return (0, 0, 0, 0)

    ghast = 1 if has_crypt_ghast and is_swamp(name, battlefield_lands) else 0

    if name == PATHWAY:
        if pathway_face == "B":
            return (1 + ghast, 0, 0, 0)
        if pathway_face == "R":
            return (ghast, 0, 0, 1) if urborg else (ghast, 1, 0, 0)
        raise ValueError(f"mana_simulation_eternal_agony: {PATHWAY} has no face ({pathway_face!r})")

    if name in {"Phyrexian Tower", "Ash Barrens", "Shivan Gorge"}:
        # {C} only (Phyrexian Tower's sacrifice mode, Ash Barrens'
        # landcycling and Shivan Gorge's damage are outside the mana model)
        return (1 + ghast, 0, 0, 0) if urborg else (ghast, 0, 1, 0)

    if name in {"Urborg, Tomb of Yawgmoth", "Swamp", "Leechridden Swamp", "Castle Locthwain"}:
        # {B}
        return (1 + ghast, 0, 0, 0)

    if name == "Tainted Peak":
        # Always untapped. {C} always; {B} or {R} only if Swamp in play.
        swamp_in_play = any(l in SWAMP_TYPED_LANDS for l in battlefield_lands) or urborg
        if swamp_in_play:
            return (ghast, 0, 0, 1)  # flexible B/R
        return (ghast, 0, 1, 0)

    # Dual lands (produce B or R -> flexible)
    if name in ALWAYS_UNTAPPED_DUALS or name in {
        "Blackcleave Cliffs", "Dragonskull Summit",
        "Smoldering Marsh", "Haunted Ridge", "Turbulent Crater",
    }:
        return (ghast, 0, 0, 1)

    # Basic Mountain ({R}; a Swamp too while Urborg is out)
    if name == "Mountain":
        return (ghast, 0, 0, 1) if urborg else (ghast, 1, 0, 0)

    raise ValueError(f"mana_simulation_eternal_agony: no land entry for {name}")


MAX_MULLIGANS = 2  # attempt 0 = initial, 1 = free, 2 = paid (bottom 1)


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
    candidates = [c for c in hand if c not in land_set and c not in ROCK_DEFS]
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
        self.burst_rocks_active: dict[str, bool] = {}
        self.has_crypt_ghast = False
        self.metadata = metadata
        self.land_set = land_set
        # Each turn's points (module docstring): the pool spendable at each.
        self.points_per_turn: list[list[ManaPool]] = []
        self.mulligan_attempt = 0  # 0=kept, 1=free, 2=paid
        self.pathway_face: str | None = None   # "B" or "R" once the Pathway is played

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

        if name == "Bloodstained Mire":
            return 20  # Fetch: always play and crack immediately

        if tapped:
            base = 0
        else:
            base = 10

        # Duals (flexible color) get bonus
        if name in ALWAYS_UNTAPPED_DUALS:
            base += 5
        elif name in B_PRODUCING_LANDS and name in R_PRODUCING_LANDS:
            base += 4
        elif name == "Urborg, Tomb of Yawgmoth":
            base += 6  # Fixes all lands to Swamps
        elif name == "Tainted Peak":
            # Flexible if Swamp in play
            if any(l in SWAMP_TYPED_LANDS for l in self.battlefield_lands) or has_urborg(self.battlefield_lands):
                base += 4
            else:
                base += 1
        elif has_urborg(self.battlefield_lands) and name in R_PRODUCING_LANDS:
            base += 2  # A Mountain beside Urborg: {B} or {R}

        return base

    def _land_colours(self, land: str) -> set[str]:
        """The colours a land on the battlefield adds: the Pathway its played
        face's; any other land by the colour sets."""
        if land == PATHWAY:
            return {self.pathway_face}
        return ({"B"} if land in B_PRODUCING_LANDS else set()) | ({"R"} if land in R_PRODUCING_LANDS else set())

    def _choose_pathway_face(self) -> str:
        """The goldfish's rule: the face that adds a commander colour the lands
        on the battlefield lack, the front face on a tie. A land's colours are
        what it makes on this battlefield (compute_land_mana, the pool's
        reading: Tainted Peak beside a Swamp makes {B} or {R}); Crypt Ghast's
        extra {B} is not a land's colour."""
        present = set()
        for land in self.battlefield_lands:
            b, r, _, flexible = compute_land_mana(land, self.battlefield_lands, False, self.pathway_face)
            present |= ({"B"} if b or flexible else set()) | ({"R"} if r or flexible else set())
        front = PATHWAY_FACES[0]
        return max(PATHWAY_FACES, key=lambda face: (face in COMMANDER_COLOURS - present, face == front))

    def _put_land(self, card: str):
        """Put a land onto the battlefield (played, or found by the fetch land
        played), as its own text says."""
        if card == PATHWAY:
            self.pathway_face = self._choose_pathway_face()
        tapped = land_enters_tapped(card, self.battlefield_lands)
        self.battlefield_lands.append(card)
        if tapped:
            self.tapped_lands.add(len(self.battlefield_lands) - 1)

    def _resolve_fetch(self):
        """Resolve Bloodstained Mire: search library for Swamp or Mountain
        card, which enters as its own text says (_put_land)."""
        # Determine color need
        b_sources = sum(1 for l in self.battlefield_lands
                       if "B" in self._land_colours(l) or is_swamp(l, self.battlefield_lands))
        r_sources = sum(1 for l in self.battlefield_lands
                       if "R" in self._land_colours(l) or l in MOUNTAIN_TYPED_LANDS)

        # Fetchable targets in library
        fetchable = []
        for i, card in enumerate(self.library):
            if card in SWAMP_TYPED_LANDS or card in MOUNTAIN_TYPED_LANDS or card in BASIC_SWAMPS or card in BASIC_MOUNTAINS:
                fetchable.append((i, card))

        if not fetchable:
            return  # Nothing to fetch

        # Prefer Blood Crypt early (both colors), then basic matching color need
        blood_crypt = [(i, c) for i, c in fetchable if c == "Blood Crypt"]
        if blood_crypt and len(self.battlefield_lands) <= 2:
            idx, card = blood_crypt[0]
            self.library.pop(idx)
            self._put_land(card)
            return

        # Fetch basic matching color deficit
        if b_sources <= r_sources:
            # Need B: fetch Swamp
            swamps = [(i, c) for i, c in fetchable if c == "Swamp"]
            if swamps:
                idx, card = swamps[0]
                self.library.pop(idx)
                self._put_land(card)
                return
        else:
            # Need R: fetch Mountain
            mountains = [(i, c) for i, c in fetchable if c == "Mountain"]
            if mountains:
                idx, card = mountains[0]
                self.library.pop(idx)
                self._put_land(card)
                return

        # Fallback: fetch first available
        idx, card = fetchable[0]
        self.library.pop(idx)
        self._put_land(card)

    def compute_mana_pool(self) -> ManaPool:
        """Calculate total available mana from all untapped lands + rocks."""
        pool = ManaPool()

        for i, land in enumerate(self.battlefield_lands):
            if i in self.tapped_lands:
                continue
            b, r, c, f = compute_land_mana(land, self.battlefield_lands, self.has_crypt_ghast,
                                           self.pathway_face)
            pool.B += b
            pool.R += r
            pool.C += c
            pool.flexible += f

        for rock in self.battlefield_rocks:
            rdef = ROCK_DEFS[rock]
            if rdef["burst"]:
                if self.burst_rocks_active.get(rock, False):
                    pool.C += rdef["C"]
                # Burst rocks don't produce on subsequent turns
            else:
                pool.B += rdef.get("B", 0) if not rdef.get("flexible") else 0
                pool.R += rdef.get("R", 0) if not rdef.get("flexible") else 0
                pool.C += rdef.get("C", 0)
                if rdef.get("flexible"):
                    pool.flexible += 1  # Arcane Signet / Talisman produce 1 colored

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

        # Untap all (mark burst rocks inactive)
        self.tapped_lands.clear()
        for name in list(self.burst_rocks_active.keys()):
            self.burst_rocks_active[name] = False

        # Play best land from hand
        hand_lands = [(self._land_play_priority(c), c) for c in self.hand if self._is_land(c)]
        hand_lands.sort(reverse=True)

        if hand_lands:
            _, land_name = hand_lands[0]
            self.hand.remove(land_name)

            if land_name == "Bloodstained Mire":
                # Crack immediately
                self._resolve_fetch()
            else:
                self._put_land(land_name)

        # Point 0, then try to cast rocks/Crypt Ghast
        self.points_per_turn.append([])
        pool = self.compute_mana_pool()
        self._record_point(pool)
        self._try_cast_rocks(pool)

    def _try_cast_rocks(self, pool: ManaPool):
        """Try to cast mana rocks and Crypt Ghast from hand, priority order."""
        # Priority: Sol Ring > 2-CMC rocks > Crypt Ghast
        priority_order = ["Sol Ring", "Arcane Signet", "Rakdos Signet", "Talisman of Indulgence"]

        for rock_name in priority_order:
            if rock_name not in self.hand:
                continue
            rdef = ROCK_DEFS[rock_name]
            pips = parse_mana_cost(self.metadata.get(rock_name, {}).get("mana_cost", ""))
            if pool.can_cast(pips):
                pool = pool.after_spending(pips)
                self.hand.remove(rock_name)
                self.battlefield_rocks.append(rock_name)
                if rdef["burst"]:
                    self.burst_rocks_active[rock_name] = True
                    pool.C += rdef["C"]
                else:
                    pool.C += rdef.get("C", 0)
                    if rdef.get("signet"):
                        pool = signet_on_its_cast_turn(pool)
                    elif rdef.get("flexible"):
                        pool.flexible += 1
                    else:
                        pool.B += rdef.get("B", 0)
                        pool.R += rdef.get("R", 0)
                self._record_point(pool)

        # Try Crypt Ghast (4 CMC, {3}{B})
        if "Crypt Ghast" in self.hand:
            pips = {"generic": 3, "B": 1, "R": 0}
            if pool.can_cast(pips):
                pool = pool.after_spending(pips)
                self.hand.remove("Crypt Ghast")
                self.has_crypt_ghast = True
                self._record_point(pool)


def commander_mulligan(decklist: list[str], metadata: dict, land_set: set[str]) -> GameState:
    """Commander mulligan: free first mulligan, then London mulligan.

    attempt 0 = kept first hand (7 cards)
    attempt 1 = free mulligan (7 cards, no penalty)
    attempt 2 = paid mulligan (bottom 1 → 6 cards)
    """
    attempt = 0
    while True:
        state = GameState(decklist, metadata, land_set)
        state.draw(7)
        if should_mulligan(state.hand, land_set) and attempt < MAX_MULLIGANS:
            attempt += 1
            continue
        break

    # London mulligan: bottom cards if paid mulligan (attempt >= 2)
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
    """Return list of castable non-rock spells from hand."""
    castable = []
    for card in state.hand:
        if card in ROCK_DEFS or card in state.land_set or card == "Crypt Ghast":
            continue
        meta = state.metadata.get(card, {})
        mc = meta.get("mana_cost", "")
        if not mc:
            continue
        pips = parse_mana_cost(mc)
        if pips["total"] == 0 and not pips["X"]:
            continue  # Skip 0-cost cards that aren't X spells
        if pool.can_cast(pips):
            castable.append(card)
    return castable


# --- Static analysis ---

def print_static_analysis(decklist: list[str], metadata: dict, classified: dict):
    """Print pre-simulation static analysis."""
    print("=" * 65)
    print("STATIC ANALYSIS — ETERNAL AGONY")
    print("=" * 65)

    # Deck composition
    print(f"\n--- Deck Composition ---")
    print(f"Total cards (excl. commander): {len(decklist)}")
    print(f"Lands: {len(classified['lands'])}")
    print(f"Mana rocks: {len(classified['rocks'])}")
    print(f"Spells/creatures: {len(classified['spells'])}")

    # CMC histogram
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

    # Pip counts
    total_B = 0
    total_R = 0
    for name in decklist:
        meta = metadata.get(name, {})
        mc = meta.get("mana_cost", "")
        if "Land" in meta.get("type_line", ""):
            continue
        pips = parse_mana_cost(mc)
        total_B += pips["B"]
        total_R += pips["R"]

    total_pips = total_B + total_R
    b_ratio = total_B / total_pips * 100 if total_pips > 0 else 0
    r_ratio = total_R / total_pips * 100 if total_pips > 0 else 0

    print(f"\n--- Pip Demand ---")
    print(f"  Total {{B}} pips: {total_B}")
    print(f"  Total {{R}} pips: {total_R}")
    print(f"  Ratio: {b_ratio:.0f}% B / {r_ratio:.0f}% R")

    # Mana source inventory
    lands = classified["lands"]
    b_sources = sum(1 for l in lands if l in B_PRODUCING_LANDS)
    r_sources = sum(1 for l in lands if l in R_PRODUCING_LANDS)
    both_sources = sum(1 for l in lands if l in B_PRODUCING_LANDS and l in R_PRODUCING_LANDS)
    c_only = sum(1 for l in lands if l in C_ONLY_LANDS)
    # Tainted Peak, Bloodstained Mire are special
    special = sum(1 for l in lands if l in {"Tainted Peak", "Bloodstained Mire"})

    print(f"\n--- Mana Source Inventory ---")
    print(f"  B-producing lands: {b_sources}")
    print(f"  R-producing lands: {r_sources}")
    print(f"  Dual (B+R) lands: {both_sources}")
    print(f"  C-only lands: {c_only}")
    print(f"  Conditional/fetch: {special} (Tainted Peak, Bloodstained Mire)")

    rock_b = sum(1 for r in classified["rocks"] if ROCK_DEFS[r].get("flexible"))
    rock_c = sum(1 for r in classified["rocks"] if not ROCK_DEFS[r].get("flexible"))
    print(f"  Flexible rocks (B/R): {rock_b}")
    print(f"  Colorless rocks: {rock_c}")

    # Recommended land count heuristic
    # Frank Karsten heuristic for Commander: ~38 lands for avg CMC 3.0, -1 per 0.2 below
    # Adjusted: 36 + (avg_cmc - 3.0) * 2
    recommended = round(36 + (avg_cmc - 3.0) * 2)
    print(f"\n--- Land Count Heuristic ---")
    print(f"  Avg CMC: {avg_cmc:.2f}")
    print(f"  Current lands: {len(lands)}")
    print(f"  Heuristic recommendation: ~{recommended} lands")
    if len(lands) >= recommended:
        print(f"  Status: adequate ({len(lands)} >= {recommended})")
    else:
        print(f"  Status: light ({len(lands)} < {recommended}, delta = {recommended - len(lands)})")

    return avg_cmc, total_B, total_R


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
        compute_land_mana(name, [], False, "B")

    # Stats collectors
    mana_by_turn = {t: [] for t in range(1, NUM_TURNS + 1)}
    b_by_turn = {t: [] for t in range(1, NUM_TURNS + 1)}
    r_by_turn = {t: [] for t in range(1, NUM_TURNS + 1)}
    hand_land_counts = Counter()
    mulligan_attempts = Counter()

    # Color screw tracking
    zero_b_by_turn = {t: 0 for t in range(1, NUM_TURNS + 1)}
    zero_r_by_turn = {t: 0 for t in range(1, NUM_TURNS + 1)}

    # Commander timing
    commander_castable_turn = []
    commander_by_turn = {t: 0 for t in range(1, NUM_TURNS + 1)}

    # Curve efficiency
    castable_spell_by_turn = {t: 0 for t in range(1, NUM_TURNS + 1)}
    curve_out_games = 0

    # ETB tapped tracking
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
            # at their highest point; flexible mana can be B or R.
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

            # Commander castable: 4+ total AND 1+ B AND 1+ R (Valgavoth {2}{B}{R})
            cmd_pips = {"generic": 2, "B": 1, "R": 1}
            if cmd_cast_turn is None and any(p.can_cast(cmd_pips) for p in points):
                cmd_cast_turn = t
                commander_by_turn[t] += 1

            # Castable spell check: payable at one point. The hand is the
            # turn's last: only mana cards and Crypt Ghast leave it during the
            # turn, and can_cast_from_hand skips them.
            castable = any(can_cast_from_hand(state, p) for p in points)
            if castable:
                castable_spell_by_turn[t] += 1
            elif t <= 4:
                cast_every_turn = False

            # ETB tapped tracking (approximate: if a new land was added and it was tapped)
            if t <= 2 and lands_after > lands_before:
                new_idx = lands_after - 1
                if new_idx in state.tapped_lands:
                    tapped_land_turns[t] += 1

        if cmd_cast_turn is not None:
            commander_castable_turn.append(cmd_cast_turn)
            # Also count for turns after first castable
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


def print_results(stats: dict, classified: dict, avg_cmc: float, pip_B: int, pip_R: int):
    """Print simulation results."""
    total = NUM_GAMES

    print("\n" + "=" * 65)
    print(f"MONTE CARLO SIMULATION — ETERNAL AGONY ({NUM_GAMES:,} games, {NUM_TURNS} turns)")
    print("=" * 65)

    # Dimension 1: Mana Base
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
    print(f"    Paid mulligan (→6):  {mull.get(2, 0)/total*100:>5.1f}% (redraw 7, bottom 1)")

    print(f"\n  Opening hand (post-mulligan):")
    print(f"    Land count distribution (kept hand):")
    for lands in range(8):
        count = stats["hand_land_counts"].get(lands, 0)
        if count > 0:
            bar = "#" * int(count / total * 50)
            print(f"      {lands} lands: {count/total*100:>5.1f}% {bar}")

    # Dimension 2: Color Balance
    print(f"\n--- Dimension 2: Color Balance ---")
    print(f"\n  B and R available per turn (includes flexible sources):")
    print(f"  {'Turn':<6} {'B med':>7} {'B mean':>7} {'R med':>7} {'R mean':>7}")
    print(f"  {'-'*38}")
    for t in range(1, NUM_TURNS + 1):
        b_med = statistics.median(stats["b_by_turn"][t])
        b_mean = statistics.mean(stats["b_by_turn"][t])
        r_med = statistics.median(stats["r_by_turn"][t])
        r_mean = statistics.mean(stats["r_by_turn"][t])
        print(f"    T{t:<4} {b_med:>7.0f} {b_mean:>7.1f} {r_med:>7.0f} {r_mean:>7.1f}")

    print(f"\n  Color screw (0 sources of a color):")
    for t in range(2, NUM_TURNS + 1):
        b_pct = stats["zero_b_by_turn"][t] / total * 100
        r_pct = stats["zero_r_by_turn"][t] / total * 100
        print(f"    T{t}: 0 B sources = {b_pct:.1f}%, 0 R sources = {r_pct:.1f}%")

    pip_total = pip_B + pip_R
    b_demand = pip_B / pip_total * 100 if pip_total > 0 else 0
    r_demand = pip_R / pip_total * 100 if pip_total > 0 else 0

    t3_b = statistics.mean(stats["b_by_turn"][3])
    t3_r = statistics.mean(stats["r_by_turn"][3])
    t3_total = t3_b + t3_r
    b_supply = t3_b / t3_total * 100 if t3_total > 0 else 0
    r_supply = t3_r / t3_total * 100 if t3_total > 0 else 0

    print(f"\n  Pip demand vs supply ratio (T3 avg):")
    print(f"    Demand: {b_demand:.0f}% B / {r_demand:.0f}% R")
    print(f"    Supply: {b_supply:.0f}% B / {r_supply:.0f}% R")

    # Dimension 3: Curve Efficiency
    print(f"\n--- Dimension 3: Curve Efficiency ---")

    print(f"\n  Commander castable (Valgavoth, Harrower of Souls, {{2}}{{B}}{{R}}):")
    for t in range(3, NUM_TURNS + 1):
        count = stats["commander_by_turn"][t]
        print(f"    By T{t}: {count/total*100:.1f}%")
    if stats["commander_castable_turn"]:
        med = statistics.median(stats["commander_castable_turn"])
        print(f"    Median turn: {med:.1f}")

    print(f"\n  Castable spell from hand (non-rock, color-aware):")
    for t in range(1, NUM_TURNS + 1):
        pct = stats["castable_spell_by_turn"][t] / total * 100
        print(f"    T{t}: {pct:.1f}%")

    print(f"\n  Curve-out rate (cast something T1-T4): {stats['curve_out_games']/total*100:.1f}%")

    print(f"\n  ETB tapped frequency:")
    for t in [1, 2]:
        pct = stats["tapped_land_turns"][t] / total * 100
        print(f"    T{t} land entered tapped: {pct:.1f}%")

    # Assessment
    print(f"\n--- Mana Base Assessment ---")

    med_t1 = statistics.median(stats["mana_by_turn"][1])
    med_t3 = statistics.median(stats["mana_by_turn"][3])
    med_t5 = statistics.median(stats["mana_by_turn"][5])
    med_last = statistics.median(stats["mana_by_turn"][NUM_TURNS])
    mull = stats["mulligan_attempts"]
    paid_mull_rate = mull.get(2, 0) / total * 100

    print(f"\n  Median mana: T1={med_t1:.0f}, T3={med_t3:.0f}, T5={med_t5:.0f}, T{NUM_TURNS}={med_last:.0f}")

    # Land count vs heuristic
    land_count = len(classified["lands"])
    recommended = round(36 + (avg_cmc - 3.0) * 2)
    if land_count >= recommended:
        print(f"  Land count: {land_count} (adequate for avg CMC {avg_cmc:.2f})")
    else:
        print(f"  Land count: {land_count} (light for avg CMC {avg_cmc:.2f}, heuristic suggests ~{recommended})")

    # Paid mulligan rate (games actually starting with <7 cards)
    if paid_mull_rate < 5:
        print(f"  Paid mulligan rate: {paid_mull_rate:.1f}% — acceptable")
    else:
        print(f"  Paid mulligan rate: {paid_mull_rate:.1f}% — consider adding lands/rocks")

    # Color ratio
    b_deficit = abs(b_demand - b_supply)
    if b_deficit < 10:
        print(f"  Color balance: well-matched (demand/supply within {b_deficit:.0f}%)")
    else:
        if b_supply > b_demand:
            print(f"  Color balance: B-heavy supply ({b_supply:.0f}% vs {b_demand:.0f}% demand) — consider more R sources")
        else:
            print(f"  Color balance: R-heavy supply ({r_supply:.0f}% vs {r_demand:.0f}% demand) — consider more B sources")

    # Commander timing
    cmd_by_t4 = stats["commander_by_turn"][4] / total * 100
    if cmd_by_t4 > 50:
        print(f"  Commander by T4: {cmd_by_t4:.0f}% — realistic T4 Valgavoth")
    else:
        print(f"  Commander by T4: {cmd_by_t4:.0f}% — below 50%, ramp may be insufficient")

    # ETB tapped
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

    result = exporter.export_rakdos(metadata)
    if not exporter.validate_output(result, "eternal-agony"):
        raise ValueError("export_rakdos produced invalid simulation output")
    return result


def main():
    parser = argparse.ArgumentParser(
        description="Monte Carlo mana base simulation for Eternal Agony (Valgavoth, Harrower of Souls)")
    parser.add_argument("--json", action="store_true",
                        help="Write simulation.json instead of console output")
    args = parser.parse_args()

    with open(DECK_FILE) as f:
        deck_data = json.load(f)
    with open(METADATA_FILE) as f:
        metadata = json.load(f)

    print("Building Eternal Agony decklist...")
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

    avg_cmc, pip_B, pip_R = print_static_analysis(decklist, metadata, classified)

    n_workers = os.cpu_count() or 4
    chunk_size = NUM_GAMES // n_workers
    remainder = NUM_GAMES % n_workers
    chunks = [chunk_size + (1 if i < remainder else 0) for i in range(n_workers)]

    print(f"\nRunning {NUM_GAMES:,} game simulations ({n_workers} workers)...")
    with multiprocessing.Pool(n_workers) as pool:
        results = pool.map(_run_chunk, [(decklist, metadata, n) for n in chunks])
    stats = merge_stats(results)

    print_results(stats, classified, avg_cmc, pip_B, pip_R)
    print("\n" + "=" * 65)


if __name__ == "__main__":
    main()
