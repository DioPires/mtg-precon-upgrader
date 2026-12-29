#!/usr/bin/env python3
"""Monte Carlo mana base simulation for Titan Convergence (Zhulodok, Void Gorger).

Simulates 100,000 games measuring mana production turns 1-10 with the
decklist (commander in command zone).

Land and rock readings (mana-table fix, owner-approved 2026-11-30): every
land of the deck has a LAND_MANA entry read off its text, and a land with
none stops the run, checked for every land of the decklist before the first
shuffle, whether or not a game draws it. Mirrorpool and Worn Powerstone enter
tapped: on the battlefield the turn they enter (Mirrorpool counts as a land),
no mana until the next turn. Extraplanar Lens adds mana only once it has exiled a Wastes.
Ugin, Eye of the Storms ({7}, "0: Add {C}{C}{C}.") is cast after every rock and
amplifier and makes {C}{C}{C} that turn and every later one, with no Forsaken
Monument bonus (a loyalty ability taps nothing); he stays once cast (reads
high), his other abilities are not read (a floor), and a mulligan does not
count him as a mana source. Eldrazi Temple's second {C} pays only for
colourless Eldrazi spells and the abilities of colourless Eldrazi. Kept (reads
high): only Ugin is refused it, his cast and the castable-spell figure's check
of him (can_pay_ugin); it pays in full for every other card, the rocks, the
amplifiers and Wayfarer's Bauble (its cast and its crack) included, which are
no Eldrazi.
Gemstone Caverns that began the game on the battlefield has a luck counter and
is tapped for a colour, not for {C}: Forsaken Monument adds nothing to it. One
played from the hand has none and makes {C}, to which the Monument adds. The
one mana of a colour is pooled with the {C} and pays any cost: every printed
mana cost of the deck and its commander with {C} in it has a generic part too,
which that mana can pay.
Wayfarer's Bauble moves a Wastes from the library onto the battlefield, the
one nearest the library's bottom, so that the cards drawn before it stay the
same; with none in the library it is not cracked. The library is not shuffled
afterwards. By the card it is, with one land fewer in it: a later draw here is
a land slightly too often and any other card slightly too seldom (lands read
high, rocks low; the net effect on the mana is not measured).
Kept stand-ins (read high): Ugin's Labyrinth always makes {C}{C}; Urza's
Workshop scales with Urza's lands without counting artifacts. Darksteel
Monolith makes no mana and is not a rock here (its {0} cast is not modelled,
a floor).

The reading (spendable mana, owner-approved 2026-11-30): a turn's mana is read
at its points, after the land drop and after each card or crack paid for, each
the mana left plus what entered this turn makes (Mana Vault and Basalt
Monolith that turn; Worn Powerstone from the next). The turn Forsaken
Monument or Extraplanar Lens is cast, the extra mana it would give the lands
and rocks already on the battlefield and not yet spent is not added, a floor;
a rock cast after Forsaken Monument that turn makes its mana with the
Monument's extra {C}. The total, the Zhulodok (6) and cascade (7) milestones
and a castable spell read the turn's highest point.
"""

import argparse
import itertools
import json
import multiprocessing
import os
import random
import statistics
from collections import Counter
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DECK_FILE = PROJECT_ROOT / "data" / "commanders" / "titan-convergence" / "deck.json"
METADATA_FILE = PROJECT_ROOT / "data" / "card-metadata.json"
JSON_OUTPUT = PROJECT_ROOT / "data" / "commanders" / "titan-convergence" / "simulation.json"

NUM_GAMES = 100_000
NUM_TURNS = 10

# --- Land mana production rules ---

# Every land of the deck has an entry: the {C} it makes alone, read off its
# text. A land with no entry stops the run (land_base_mana raises; owner
# decision 2026-11-30), so a land added to the deck is read here first.
# Board-dependent amounts are read in land_base_mana:
# - Eldrazi Temple: 2 (its second {C} is only for colourless Eldrazi; read in
#   full for every card but Ugin, rocks included, which reads high:
#   can_pay_ugin)
# - Gemstone Caverns: 1, {C}, or one mana of a colour with its luck counter
# - Ugin's Labyrinth: 2 (imprint trivial; a stand-in that reads high when the
#   hand holds no colourless card of mana value 7 or more)
# - Ancient Tomb: 2 ({C}{C}); ranked with the two-mana lands
# - Scorched Ruins: 4 (it enters only by sacrificing two lands)
# - Shrine of the Forsaken Gods: 1 until 7 lands, then 2
# - Urza's Mine/Power Plant/Tower: Tron-dependent
# - Planar Nexus: 1, enables Tron
# - Urza's Workshop: scales with Urza land count; its metalcraft (three or
#   more artifacts) is not counted, a stand-in that reads high below three
# - Wastes: 2 once Extraplanar Lens has exiled a Wastes
LAND_MANA = {
    "Ancient Tomb": 2,
    "Blast Zone": 1,
    "Bonders' Enclave": 1,
    "Buried Ruin": 1,
    "Cavern of Souls": 1,
    "Eldrazi Temple": 2,
    "Emergence Zone": 1,
    "Eye of Ugin": 0,
    "Gemstone Caverns": 1,
    "Hall of Echoes": 1,
    "Inventors' Fair": 1,
    "Mirrorpool": 1,
    "Planar Nexus": 1,
    "Reliquary Tower": 1,
    "Sanctum of Ugin": 1,
    "Scavenger Grounds": 1,
    "Scorched Ruins": 4,
    "Shrine of the Forsaken Gods": 1,
    "Strip Mine": 1,
    "Thespian's Stage": 1,
    "Ugin's Labyrinth": 2,
    "Urza's Cave": 1,
    "Urza's Mine": 1,
    "Urza's Power Plant": 1,
    "Urza's Tower": 1,
    "Urza's Workshop": 1,
    "War Room": 1,
    "Wastes": 1,
}

# Lands that always produce 0 mana
ZERO_MANA_LANDS = {name for name, amount in LAND_MANA.items() if amount == 0}

# Lands that enter tapped ("This land enters tapped."): on the battlefield, so
# counted as a land, the turn they enter, with no mana that turn. Every other
# land of LAND_MANA enters untapped.
ENTERS_TAPPED = {"Mirrorpool"}

TRON_PIECES = {"Urza's Mine", "Urza's Power Plant", "Urza's Tower"}
URZA_LANDS = {"Urza's Mine", "Urza's Power Plant", "Urza's Tower", "Urza's Cave", "Urza's Workshop", "Planar Nexus"}

# --- Rock definitions ---
# (name, cmc, mana_per_turn, is_burst)
# is_burst: produces mana on cast turn only (Mana Vault, Basalt Monolith)
# tapped: enters tapped, so no mana the turn it is cast (Worn Powerstone)

ROCK_DEFS = {
    "Sol Ring": {"cmc": 1, "mana": 2, "burst": False},
    "Mind Stone": {"cmc": 2, "mana": 1, "burst": False},
    "Thought Vessel": {"cmc": 2, "mana": 1, "burst": False},
    "Worn Powerstone": {"cmc": 3, "mana": 2, "burst": False, "tapped": True},
    "Thran Dynamo": {"cmc": 4, "mana": 3, "burst": False},
    "Hedron Archive": {"cmc": 4, "mana": 2, "burst": False},
    "Mana Vault": {"cmc": 1, "mana": 3, "burst": True},
    "Basalt Monolith": {"cmc": 3, "mana": 3, "burst": True},
    "Liquimetal Torque": {"cmc": 2, "mana": 1, "burst": False},
}

# --- Land-fetch artifacts (deploy cheap, crack later for a land) ---
LAND_FETCH_DEFS = {
    "Wayfarer's Bauble": {"cmc": 1, "crack_cost": 2, "fetches": "Wastes"},
}

AMPLIFIER_DEFS = {
    "Forsaken Monument": {"cmc": 5},
    "Extraplanar Lens": {"cmc": 3},
}

# --- Ugin, Eye of the Storms: a planeswalker with a mana ability ---
UGIN = "Ugin, Eye of the Storms"
UGIN_COST = 7
UGIN_MANA = 3


def can_pay_ugin(available: int, battlefield_lands: list[str]) -> bool:
    """Whether ``available`` mana pays for Ugin, no Eldrazi: one mana for each
    Eldrazi Temple, its second {C}, is held back from him. Only he is refused
    it: the rocks and amplifiers cast before him are paid out of the whole of
    ``available`` (kept, reads high)."""
    return available - battlefield_lands.count("Eldrazi Temple") >= UGIN_COST


# --- Mulligan rules (Commander London mulligan) ---
MAX_MULLIGANS = 2  # attempt 0 = initial, 1 = free, 2 = paid (bottom 1)


def should_mulligan(hand: list[str]) -> bool:
    """Mulligan if 0-1 mana sources (lands + rocks + land-fetchers)."""
    sources = sum(1 for c in hand if c in _land_set or c in ROCK_DEFS or c in LAND_FETCH_DEFS)
    return sources <= 1


def choose_bottom_cards(hand: list[str], count: int, metadata: dict,
                        land_rank) -> list[str]:
    """Choose the `count` cards a paid mulligan puts on the bottom (London
    mulligan). First the cards that are neither lands nor the mana sources
    the mulligan counts, highest mana value first. When those run out, a
    hand of five or more lands bottoms its lands next, lowest `land_rank`
    first, then its mana sources, highest mana value first; any other hand
    bottoms its mana sources before its lands. `land_rank` is the land
    drop's turn-1 ranking on an empty battlefield, as in the goldfish's
    rule, so a land that ranks higher once other lands are down (such as
    Scorched Ruins) is still ranked by its turn-1 score.
    """
    candidates = [c for c in hand if c not in _land_set and c not in ROCK_DEFS and c not in LAND_FETCH_DEFS]
    candidates.sort(key=lambda c: metadata.get(c, {}).get("cmc", 0), reverse=True)
    if len(candidates) < count:
        lands = sorted((c for c in hand if c in _land_set), key=land_rank)
        sources = [c for c in hand if c not in _land_set and c not in candidates]
        sources.sort(key=lambda c: metadata.get(c, {}).get("cmc", 0), reverse=True)
        candidates += (lands + sources) if len(lands) >= 5 else (sources + lands)
    return candidates[:count]


def build_decklist(deck_data: dict) -> list[str]:
    """Build the 99-card decklist for Titan Convergence.

    Reads the flat decklist array directly. Each entry has {name, type} with
    optional quantity field. Commander is in the command zone (not in decklist).
    """
    cards = []
    for card in deck_data["decklist"]:
        qty = card.get("quantity", 1)
        cards.extend([card["name"]] * qty)
    return cards


def classify_cards(decklist: list[str], metadata: dict) -> dict:
    """Classify each card as land, rock, amplifier, or spell."""
    classified = {"lands": [], "rocks": [], "amplifiers": [], "spells": []}

    for name in decklist:
        if name in ROCK_DEFS or name in LAND_FETCH_DEFS:
            classified["rocks"].append(name)
        elif name in AMPLIFIER_DEFS:
            classified["amplifiers"].append(name)
        else:
            meta = metadata.get(name, {})
            type_line = meta.get("type_line", "")
            if "Land" in type_line:
                classified["lands"].append(name)
            else:
                classified["spells"].append(name)

    return classified


def land_base_mana(name: str, battlefield_lands: list[str], has_forsaken: bool, has_lens: bool,
                   caverns_lucky: bool) -> int:
    """Calculate mana a land produces given current board state.

    `has_lens` is true only once Extraplanar Lens has exiled a Wastes.
    `caverns_lucky` is true when Gemstone Caverns has its luck counter. A land
    with no LAND_MANA entry stops the run.
    """
    if name not in LAND_MANA:
        raise ValueError(
            f"mana_simulation_titan_convergence: {name} has no entry in LAND_MANA; "
            "read its mana off its text and add it")
    base = LAND_MANA[name]
    if base == 0:
        return 0

    if name == "Shrine of the Forsaken Gods":
        total_lands = len(battlefield_lands)
        base = 2 if total_lands >= 7 else 1
    elif name in TRON_PIECES:
        # Check if Tron is assembled (all 3 types present, Planar Nexus counts as all)
        has_nexus = "Planar Nexus" in battlefield_lands
        types_present = set()
        for land in battlefield_lands:
            if land in TRON_PIECES:
                types_present.add(land)
        tron_complete = (len(types_present) >= 3) or (has_nexus and len(types_present) >= 1)

        if tron_complete:
            if name == "Urza's Tower":
                base = 3
            else:
                base = 2
        else:
            base = 1
    elif name == "Urza's Workshop":
        # Metalcraft trivial (3+ artifacts). Produces mana = number of Urza lands in play.
        urza_count = sum(1 for l in battlefield_lands if l in URZA_LANDS)
        base = max(1, urza_count)  # at least 1
    elif name == "Wastes" and has_lens:
        base = 2

    # Forsaken Monument: one more {C} from a land tapped for {C}, which Gemstone
    # Caverns with its luck counter (one mana of a colour instead) is not
    if has_forsaken and not (name == "Gemstone Caverns" and caverns_lucky):
        base += 1

    # Extraplanar Lens only affects Wastes (handled above with has_lens)
    # Forsaken Monument already applied above

    return base


def rock_mana(name: str, has_forsaken: bool) -> int:
    """Calculate mana a rock produces per turn."""
    rock = ROCK_DEFS[name]
    base = rock["mana"]
    if has_forsaken:
        base += 1
    return base


class GameState:
    def __init__(self, decklist: list[str]):
        self.library = list(decklist)
        random.shuffle(self.library)
        self.hand: list[str] = []
        self.battlefield_lands: list[str] = []
        self.battlefield_rocks: list[str] = []
        self.has_forsaken = False
        self.has_lens = False
        self.ugin_out = False
        self.caverns_lucky = False  # Gemstone Caverns began on the battlefield, with a luck counter
        self.burst_rocks_active: dict[str, bool] = {}  # name -> was cast this turn
        self.battlefield_baubles: list[str] = []  # land-fetch artifacts waiting to crack
        self.pending_lands: list[str] = []  # lands a Bauble put onto the battlefield tapped (counted from next turn)
        # Lands and rocks that entered tapped this turn (ENTERS_TAPPED, a
        # rock with "tapped"): on the battlefield, no mana until next turn.
        self.lands_entered_tapped: list[str] = []
        self.rocks_entered_tapped: list[str] = []
        # Each turn's points: (the mana spendable then, the hand then).
        self.mana_per_turn: list[list[tuple[int, tuple[str, ...]]]] = []
        self.points: list[tuple[int, tuple[str, ...]]] = []

    def draw(self, n: int = 1):
        for _ in range(n):
            if self.library:
                self.hand.append(self.library.pop())

    def opening_hand_stats(self) -> dict:
        lands = sum(1 for c in self.hand if self._is_land(c))
        rocks = sum(1 for c in self.hand if c in ROCK_DEFS)
        fetchers = sum(1 for c in self.hand if c in LAND_FETCH_DEFS)
        return {"lands": lands, "rocks": rocks, "sources": lands + rocks + fetchers}

    def _is_land(self, name: str) -> bool:
        return name in _land_set

    def _land_priority(self, name: str) -> int:
        """Higher = play first."""
        # Scorched Ruins needs 2+ lands to sac
        if name == "Scorched Ruins":
            return 5 if len(self.battlefield_lands) >= 2 else -1

        # Tron-completing piece
        if name in TRON_PIECES:
            types_on_board = set()
            for l in self.battlefield_lands:
                if l in TRON_PIECES:
                    types_on_board.add(l)
                if l == "Planar Nexus":
                    types_on_board.update(TRON_PIECES)
            if name not in types_on_board and len(types_on_board) >= 2:
                return 10  # completing Tron

        # 2-mana lands
        if name in ("Ancient Tomb", "Eldrazi Temple", "Ugin's Labyrinth"):
            return 8

        # Planar Nexus (enables Tron with 1 piece)
        if name == "Planar Nexus":
            has_any_tron = any(l in TRON_PIECES for l in self.battlefield_lands)
            return 7 if has_any_tron else 4

        # Urza's Workshop scales with Urza lands
        if name == "Urza's Workshop":
            return 6

        # 0-mana utility lands are lowest
        if name in ZERO_MANA_LANDS:
            return 0

        return 3  # default 1-mana land

    def _land_mana(self, name: str) -> int:
        """The mana a land on the battlefield makes on this board."""
        return land_base_mana(name, self.battlefield_lands, self.has_forsaken, self.has_lens, self.caverns_lucky)

    def _point(self, available: int):
        """Record a point of the turn: the mana spendable now and the hand."""
        self.points.append((available, tuple(self.hand)))

    def play_turn(self):
        """Simulate one turn: untap, draw, play land, cast rocks/amplifiers,
        record the turn's points."""
        self.points = []
        # Move pending lands (entered tapped last turn) to battlefield
        self.battlefield_lands.extend(self.pending_lands)
        self.pending_lands = []
        # Untap step: what entered tapped last turn makes mana from now on.
        self.lands_entered_tapped = []
        self.rocks_entered_tapped = []

        # Draw step, turn 1 included: the simulation models a four-player
        # free-for-all Commander game, in which no player skips the draw step
        # of their first turn (CR 103.8c).
        self.draw(1)

        # Mark burst rocks as no longer active
        for name in list(self.burst_rocks_active.keys()):
            self.burst_rocks_active[name] = False

        # Play best land from hand
        hand_lands = [(self._land_priority(c), c) for c in self.hand if self._is_land(c)]
        hand_lands.sort(reverse=True)

        for priority, land_name in hand_lands:
            if priority < 0:
                continue  # can't play (e.g. Scorched Ruins with <2 lands)
            self.hand.remove(land_name)
            if land_name == "Scorched Ruins":
                # Sacrifice 2 untapped lands
                sac_count = min(2, len(self.battlefield_lands))
                for _ in range(sac_count):
                    if self.battlefield_lands:
                        # Sac lowest-value land
                        worst = min(self.battlefield_lands, key=self._land_mana)
                        self.battlefield_lands.remove(worst)
            self.battlefield_lands.append(land_name)
            if land_name in ENTERS_TAPPED:
                self.lands_entered_tapped.append(land_name)
            break

        # Point 0: the mana available before casting
        available = self._total_mana()
        self._point(available)

        # Try to cast rocks/amplifiers, highest value first
        castable = self._get_castable_from_hand(available)
        while castable:
            name, cmc = castable[0]
            available -= cmc
            self.hand.remove(name)
            if name in AMPLIFIER_DEFS:
                if name == "Forsaken Monument":
                    self.has_forsaken = True
                elif name == "Extraplanar Lens":
                    # Imprint: exile a Wastes, if one is on the battlefield.
                    # Only then does each other Wastes make one more mana; with
                    # none, the Lens adds nothing.
                    if "Wastes" in self.battlefield_lands:
                        self.battlefield_lands.remove("Wastes")
                        self.has_lens = True
            elif name in ROCK_DEFS:
                self.battlefield_rocks.append(name)
                rock = ROCK_DEFS[name]
                if rock["burst"]:
                    self.burst_rocks_active[name] = True
                    # Burst rock produces mana immediately
                    available += rock_mana(name, self.has_forsaken)
                elif rock.get("tapped"):
                    # Enters tapped: no mana until next turn
                    self.rocks_entered_tapped.append(name)
                else:
                    # Non-burst rock can be tapped immediately
                    available += rock_mana(name, self.has_forsaken)
            self._point(available)
            castable = self._get_castable_from_hand(available)

        # Then Ugin, whose {C}{C}{C} counts at once
        if UGIN in self.hand and can_pay_ugin(available, self.battlefield_lands):
            available += UGIN_MANA - UGIN_COST
            self.hand.remove(UGIN)
            self.ugin_out = True
            self._point(available)

        # Crack baubles on battlefield (costs 2, moves a Wastes from the library
        # onto the battlefield tapped, no mana this turn; with none there to
        # find, it is not cracked). list.remove takes the one nearest the
        # library's bottom, index 0.
        for bname in list(self.battlefield_baubles):
            fetch = LAND_FETCH_DEFS[bname]
            if available >= fetch["crack_cost"] and fetch["fetches"] in self.library:
                available -= fetch["crack_cost"]
                self.library.remove(fetch["fetches"])
                self.battlefield_baubles.remove(bname)
                self.pending_lands.append(fetch["fetches"])
                self._point(available)

        # Deploy baubles from hand (costs 1, no immediate mana — investment)
        for card in list(self.hand):
            if card in LAND_FETCH_DEFS:
                fetch = LAND_FETCH_DEFS[card]
                if available >= fetch["cmc"]:
                    available -= fetch["cmc"]
                    self.hand.remove(card)
                    self.battlefield_baubles.append(card)
                    self._point(available)

        # The turn's record: its points
        self.mana_per_turn.append(self.points)

    def _total_mana(self) -> int:
        """Calculate total mana from all sources. A land or rock that entered
        tapped this turn is on the battlefield (a land counts toward the
        land-count conditions) but makes no mana."""
        total = UGIN_MANA if self.ugin_out else 0
        tapped_lands = Counter(self.lands_entered_tapped)
        for land in self.battlefield_lands:
            if tapped_lands[land]:
                tapped_lands[land] -= 1
                continue
            total += self._land_mana(land)

        tapped_rocks = Counter(self.rocks_entered_tapped)
        for rock_name in self.battlefield_rocks:
            rock = ROCK_DEFS[rock_name]
            if tapped_rocks[rock_name]:
                tapped_rocks[rock_name] -= 1
                continue
            if rock["burst"]:
                # Only produces mana on cast turn
                if self.burst_rocks_active.get(rock_name, False):
                    total += rock_mana(rock_name, self.has_forsaken)
                # Basalt Monolith with Forsaken Monument: net +1/turn
                elif rock_name == "Basalt Monolith" and self.has_forsaken:
                    total += 1
            else:
                total += rock_mana(rock_name, self.has_forsaken)

        return total

    def _get_castable_from_hand(self, available_mana: int) -> list[tuple[str, int]]:
        """Return sorted list of castable rocks/amplifiers from hand."""
        castable = []
        for card in self.hand:
            if card in ROCK_DEFS:
                cmc = ROCK_DEFS[card]["cmc"]
                if cmc <= available_mana:
                    rock = ROCK_DEFS[card]
                    # Priority: output-per-cost ratio
                    ratio = rock["mana"] / max(cmc, 1)
                    castable.append((card, cmc, ratio))
            elif card in AMPLIFIER_DEFS:
                cmc = AMPLIFIER_DEFS[card]["cmc"]
                if cmc <= available_mana:
                    # Amplifiers get high priority (they boost future turns)
                    castable.append((card, cmc, 10.0))

        # Sort by ratio descending
        castable.sort(key=lambda x: x[2], reverse=True)
        return [(name, cmc) for name, cmc, _ in castable]


# Global set for fast land lookups (populated in main)
_land_set: set[str] = set()


def can_cast_from_hand(state: "GameState", available_mana: int, metadata: dict, hand) -> list[str]:
    """Return list of castable non-rock, non-amplifier spells from ``hand``."""
    castable = []
    for card in hand:
        if card in ROCK_DEFS or card in LAND_FETCH_DEFS or card in AMPLIFIER_DEFS or card in _land_set:
            continue
        meta = metadata.get(card, {})
        cmc = meta.get("cmc", 0)
        if not isinstance(cmc, (int, float)) or cmc == 0:
            continue
        if card == UGIN:
            payable = can_pay_ugin(available_mana, state.battlefield_lands)
        else:
            payable = available_mana >= cmc
        if payable:
            castable.append(card)
    return castable


def run_simulation(decklist: list[str], metadata: dict, num_games: int = NUM_GAMES) -> dict:
    """Run num_games simulations and collect stats."""
    global _land_set

    # Build land set from metadata
    _land_set = set()
    for name in set(decklist):
        meta = metadata.get(name, {})
        if "Land" in meta.get("type_line", ""):
            _land_set.add(name)
    # Every land has an entry in LAND_MANA: one with none stops the run,
    # before the first shuffle, whether or not a game draws it.
    for name in sorted(_land_set):
        land_base_mana(name, [name], False, False, False)

    # Stats collectors
    mana_by_turn = {t: [] for t in range(1, NUM_TURNS + 1)}
    hand_land_counts = Counter()
    hand_source_counts = Counter()
    mulligan_attempts = Counter()
    zhulodok_turns = []
    cascade_ready_turns = []
    t3_zhulodok = 0

    # Castable spell tracking
    castable_spell_by_turn = {t: 0 for t in range(1, NUM_TURNS + 1)}
    curve_out_games = 0

    for _ in range(num_games):
        # Mulligan phase (Commander London mulligan)
        attempt = 0
        while True:
            state = GameState(decklist)
            state.draw(7)
            if should_mulligan(state.hand) and attempt < MAX_MULLIGANS:
                attempt += 1
                continue
            break

        # London mulligan: bottom cards if paid mulligan (attempt >= 2)
        # attempt 0 = kept first hand (7 cards)
        # attempt 1 = free mulligan (7 cards, no penalty)
        # attempt 2 = paid mulligan (bottom 1 → 6 cards)
        if attempt >= 2:
            # land_rank: the land drop's turn-1 ranking on this empty battlefield (ties
            # broken by name, as there), which keeps a land that ranks higher once lands
            # are down at its turn-1 score.
            bottom = choose_bottom_cards(state.hand, attempt - 1, metadata,
                                         lambda name: (state._land_priority(name), name))
            for card in bottom:
                state.hand.remove(card)
                # Draws pop the library's end, so its bottom is index 0. The simulation
                # does not shuffle after a search.
                state.library.insert(0, card)

        mulligan_attempts[attempt] += 1

        # Opening hand stats (on kept hand)
        hand_stats = state.opening_hand_stats()
        hand_land_counts[hand_stats["lands"]] += 1
        hand_source_counts[hand_stats["sources"]] += 1

        # Gemstone Caverns in the opening hand: a player who is not the starting
        # player "may" begin the game with it on the battlefield with a luck
        # counter, exiling a card from the hand. The simulation always takes
        # that option. It models a four-player free-for-all Commander game, in
        # which a player is not the starting player in three seats of four:
        # probability 0.75.
        if "Gemstone Caverns" in state.hand:
            if random.random() < 0.75:  # not the starting player
                state.hand.remove("Gemstone Caverns")
                state.battlefield_lands.append("Gemstone Caverns")
                state.caverns_lucky = True
                # Exile worst card (highest CMC non-land)
                if state.hand:
                    non_lands = [c for c in state.hand if not state._is_land(c)]
                    if non_lands:
                        worst = max(non_lands, key=lambda c: metadata.get(c, {}).get("cmc", 0))
                        state.hand.remove(worst)
                    elif state.hand:
                        state.hand.remove(state.hand[-1])

        # Simulate turns
        zhulodok_turn = None
        cascade_turn = None
        cast_every_turn = True
        for t in range(1, NUM_TURNS + 1):
            state.play_turn()
            # The turn's points: the total is the highest; each milestone and
            # a castable spell is met when one point reaches it.
            points = state.mana_per_turn[-1]
            best = max(available for available, _ in points)
            mana_by_turn[t].append(best)

            if zhulodok_turn is None and best >= 6:
                zhulodok_turn = t
            if cascade_turn is None and best >= 7:
                cascade_turn = t

            castable = any(can_cast_from_hand(state, available, metadata, hand) for available, hand in points)
            if castable:
                castable_spell_by_turn[t] += 1
            elif t <= 4:
                cast_every_turn = False

        if zhulodok_turn is not None:
            zhulodok_turns.append(zhulodok_turn)
            if zhulodok_turn <= 3:
                t3_zhulodok += 1
        if cascade_turn is not None:
            cascade_ready_turns.append(cascade_turn)
        if cast_every_turn:
            curve_out_games += 1

    return {
        "mana_by_turn": mana_by_turn,
        "hand_land_counts": hand_land_counts,
        "hand_source_counts": hand_source_counts,
        "mulligan_attempts": mulligan_attempts,
        "zhulodok_turns": zhulodok_turns,
        "cascade_ready_turns": cascade_ready_turns,
        "t3_zhulodok": t3_zhulodok,
        "castable_spell_by_turn": castable_spell_by_turn,
        "curve_out_games": curve_out_games,
    }



def print_static_analysis(decklist: list[str], metadata: dict, classified: dict) -> float:
    """Print pre-simulation static analysis. Returns avg CMC."""
    print("=" * 60)
    print("STATIC ANALYSIS — TITAN CONVERGENCE")
    print("=" * 60)

    # Deck composition
    print(f"\n--- Deck Composition ---")
    print(f"Total cards (excl. commander): {len(decklist)}")
    print(f"Lands: {len(classified['lands'])}")
    print(f"Mana rocks: {len(classified['rocks'])}")
    print(f"Amplifiers: {len(classified['amplifiers'])}")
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
        if count > 0:
            bar = "#" * count
            print(f"    {cmc_val:>2} CMC: {count:>2} {bar}")

    # Mana source inventory
    lands = classified["lands"]
    land_counts = Counter(lands)

    two_plus_lands = []
    one_mana_lands = []
    zero_mana_lands = []
    special_lands = []

    for name in sorted(set(lands)):
        count = land_counts[name]
        suffix = f" x{count}" if count > 1 else ""
        if name in ZERO_MANA_LANDS:
            zero_mana_lands.append(f"    {name}{suffix}")
        elif name in ("Ancient Tomb", "Eldrazi Temple", "Ugin's Labyrinth", "Scorched Ruins") or name in TRON_PIECES:
            two_plus_lands.append(f"    {name}{suffix}")
        elif name in ("Planar Nexus", "Urza's Workshop", "Shrine of the Forsaken Gods", "Urza's Cave"):
            special_lands.append(f"    {name}{suffix}")
        else:
            one_mana_lands.append(f"    {name}{suffix}")

    print(f"\n--- Mana Source Inventory ---")
    print(f"  2+ mana lands ({len(two_plus_lands)}):")
    for line in two_plus_lands:
        print(line)
    print(f"  Conditional/scaling lands ({len(special_lands)}):")
    for line in special_lands:
        print(line)
    print(f"  1-mana lands ({len(one_mana_lands)}):")
    for line in one_mana_lands:
        print(line)
    if zero_mana_lands:
        print(f"  0-mana lands ({len(zero_mana_lands)}):")
        for line in zero_mana_lands:
            print(line)

    # Rock inventory
    rocks = classified["rocks"]
    rock_counts = Counter(rocks)
    print(f"\n  Mana rocks/fetchers ({len(rocks)}):")
    for name in sorted(set(rocks)):
        count = rock_counts[name]
        suffix = f" x{count}" if count > 1 else ""
        if name in ROCK_DEFS:
            r = ROCK_DEFS[name]
            tag = f"(CMC {r['cmc']}, +{r['mana']}{'⚡' if r['burst'] else ''})"
        elif name in LAND_FETCH_DEFS:
            f = LAND_FETCH_DEFS[name]
            tag = f"(CMC {f['cmc']}, crack {f['crack_cost']} → {f['fetches']})"
        else:
            tag = ""
        print(f"    {name}{suffix} {tag}")

    # Amplifiers
    if classified["amplifiers"]:
        print(f"\n  Amplifiers ({len(classified['amplifiers'])}):")
        for name in classified["amplifiers"]:
            print(f"    {name} (CMC {AMPLIFIER_DEFS[name]['cmc']})")

    # Land count heuristic (Frank Karsten adapted for Commander)
    # Count total mana sources: lands + rocks + fetchers
    rocks = classified["rocks"]
    total_sources = len(lands) + len(rocks)
    recommended = round(36 + (avg_cmc - 3.0) * 2)
    print(f"\n--- Mana Source Heuristic ---")
    print(f"  Avg CMC: {avg_cmc:.2f}")
    print(f"  Lands: {len(lands)}, Rocks/fetchers: {len(rocks)}, Total sources: {total_sources}")
    print(f"  Heuristic recommendation: ~{recommended} mana sources")
    if total_sources >= recommended:
        print(f"  Status: adequate ({total_sources} >= {recommended})")
    else:
        print(f"  Status: light ({total_sources} < {recommended}, delta = {recommended - total_sources})")

    return avg_cmc


def print_results(stats: dict, classified: dict, avg_cmc: float):
    """Print simulation results."""
    total = NUM_GAMES

    print("\n" + "=" * 60)
    print(f"MONTE CARLO SIMULATION — TITAN CONVERGENCE ({NUM_GAMES:,} games, {NUM_TURNS} turns)")
    print("=" * 60)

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
    print(f"    Land count distribution:")
    for lands in range(8):
        count = stats["hand_land_counts"].get(lands, 0)
        if count > 0:
            bar = "#" * int(count / total * 50)
            print(f"      {lands} lands: {count/total*100:>5.1f}% {bar}")

    print(f"\n    Mana source count (lands + rocks + fetchers):")
    for sources in range(8):
        count = stats["hand_source_counts"].get(sources, 0)
        if count > 0:
            print(f"      {sources} sources: {count/total*100:>5.1f}%")

    # Dimension 2: Commander & Cascade Timing
    print(f"\n--- Dimension 2: Commander & Cascade Timing ---")

    print(f"\n  Commander castable (Zhulodok = 6 MV):")
    reached_z = len(stats["zhulodok_turns"])
    never_z = total - reached_z
    for t in range(2, NUM_TURNS + 1):
        count = sum(1 for zt in stats["zhulodok_turns"] if zt <= t)
        print(f"    By T{t}: {count/total*100:.1f}%")
    if reached_z:
        print(f"    Median (among {reached_z/total*100:.0f}% that reached): T{statistics.median(stats['zhulodok_turns']):.0f}")
    print(f"    Never by T{NUM_TURNS}: {never_z/total*100:.1f}%")

    print(f"\n  Cascade readiness (7+ mana):")
    for t in range(3, NUM_TURNS + 1):
        count = sum(1 for ct in stats["cascade_ready_turns"] if ct <= t)
        print(f"    By T{t}: {count/total*100:.1f}%")
    reached = len(stats["cascade_ready_turns"])
    never = total - reached
    if reached:
        print(f"    Median (among {reached/total*100:.0f}% that reached): T{statistics.median(stats['cascade_ready_turns']):.0f}")
    print(f"    Never by T{NUM_TURNS}: {never/total*100:.1f}%")

    # Dimension 3: Curve Efficiency
    print(f"\n--- Dimension 3: Curve Efficiency ---")

    print(f"\n  Castable spell from hand (non-rock/amplifier):")
    for t in range(1, NUM_TURNS + 1):
        pct = stats["castable_spell_by_turn"][t] / total * 100
        print(f"    T{t}: {pct:.1f}%")

    print(f"\n  Curve-out rate (cast something T1-T4): {stats['curve_out_games']/total*100:.1f}%")

    # Assessment
    print(f"\n--- Mana Base Assessment ---")
    med_t1 = statistics.median(stats["mana_by_turn"][1])
    med_t3 = statistics.median(stats["mana_by_turn"][3])
    med_t5 = statistics.median(stats["mana_by_turn"][5])
    med_last = statistics.median(stats["mana_by_turn"][NUM_TURNS])
    paid_mull_rate = mull.get(2, 0) / total * 100

    print(f"\n  Median mana: T1={med_t1:.0f}, T3={med_t3:.0f}, T5={med_t5:.0f}, T{NUM_TURNS}={med_last:.0f}")

    # Mana sources vs heuristic
    total_sources = len(classified["lands"]) + len(classified["rocks"])
    recommended = round(36 + (avg_cmc - 3.0) * 2)
    if total_sources >= recommended:
        print(f"  Mana sources: {total_sources} (adequate for avg CMC {avg_cmc:.2f})")
    else:
        print(f"  Mana sources: {total_sources} (light for avg CMC {avg_cmc:.2f}, heuristic suggests ~{recommended})")

    if paid_mull_rate < 5:
        print(f"  Paid mulligan rate: {paid_mull_rate:.1f}% — acceptable")
    else:
        print(f"  Paid mulligan rate: {paid_mull_rate:.1f}% — consider adding lands/rocks")

    t3_zhulodok_pct = stats["t3_zhulodok"] / total * 100
    if t3_zhulodok_pct > 50:
        print(f"  T3 Zhulodok: {t3_zhulodok_pct:.0f}% — strong acceleration")
    else:
        print(f"  T3 Zhulodok: {t3_zhulodok_pct:.0f}% — may want more fast mana")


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

    result = exporter.export_titan(metadata)
    if not exporter.validate_output(result, "titan-convergence"):
        raise ValueError("export_titan produced invalid simulation output")
    return result


def main():
    parser = argparse.ArgumentParser(
        description="Monte Carlo mana base simulation for Titan Convergence (Zhulodok)")
    parser.add_argument("--json", action="store_true",
                        help="Write simulation.json instead of console output")
    args = parser.parse_args()

    with open(DECK_FILE) as f:
        deck_data = json.load(f)

    with open(METADATA_FILE) as f:
        metadata = json.load(f)

    print("Building Titan Convergence decklist...")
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

    avg_cmc = print_static_analysis(decklist, metadata, classified)

    n_workers = os.cpu_count() or 4
    chunk_size = NUM_GAMES // n_workers
    remainder = NUM_GAMES % n_workers
    chunks = [chunk_size + (1 if i < remainder else 0) for i in range(n_workers)]

    print(f"\nRunning {NUM_GAMES:,} game simulations ({n_workers} workers)...")
    with multiprocessing.Pool(n_workers) as pool:
        results = pool.map(_run_chunk, [(decklist, metadata, n) for n in chunks])
    stats = merge_stats(results)

    print_results(stats, classified, avg_cmc)
    print("\n" + "=" * 60)


if __name__ == "__main__":
    main()
