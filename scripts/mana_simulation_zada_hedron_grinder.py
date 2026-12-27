#!/usr/bin/env python3
"""Monte Carlo mana base simulation for Hedron Storm (Zada, Hedron Grinder).

Simulates games measuring mana production and curve efficiency turns 1-10
for the mono-red cantrip-cascade / goblin / storm decklist.

Commander: Zada, Hedron Grinder ({3}{R}, CMC 4). Single-target instant/sorcery
copying triggered by casts. Mana sim treats Zada as a CMC-4 commander; her
ability matters strategically but not for mana modeling.

The deck's burst mana comes from spell rituals (Brightstone, Pyretic, Rite of
Flame, Seething Song, Mana Geyser, Jeska's Will, Battle Hymn) and its one rock
is Sol Ring; Ruby Medallion reduces costs. The module casts no ritual and
credits none of their mana, and it does not read the Medallion's reduction
(floors): its only mana card is Sol Ring.

Lands (mana-table fix, owner-approved 2026-11-30): every land the module
plays has an entry read off its text, and a land with none stops the run,
checked for every land of the decklist before the first shuffle, whether or
not a game draws it.
Den of the Bugbear enters tapped with two or more other lands out, Arena of
Glory and Castle Embereth untapped beside a Mountain, Kher Keep makes {C}.
Valakut Awakening // Valakut Stoneforge is a land (tapped, {R}) and counts as
one for the mulligan. It is the last land drop made and the first land a paid
mulligan bottoms; while in the hand it still counts as a spell castable at its
printed cost.

Sol Ring, Zada and the engine payoffs are paid from one pool, each once, Sol
Ring's mana added to it as it resolves, and a payoff that was cast leaves the
hand (legal casts, 2026-12-21).

The reading (spendable mana, owner-approved 2026-11-30): a turn's mana is read
at its points, after the land drop and after Sol Ring, Zada and each payoff
paid for, each the pool left plus what entered this turn makes; total and {R}
take their own highest point, and Zada or a spell in the hand of that moment
counts as castable when one point pays.

Generic takes {C}; then mana of one colour, in the order W, U, B, R, G; then
wider mana, the fewest colours first, among equals as they stand.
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
DECK_FILE = PROJECT_ROOT / "data" / "commanders" / "zada-hedron-grinder" / "deck.json"
METADATA_FILE = PROJECT_ROOT / "data" / "card-metadata.json"
JSON_OUTPUT = PROJECT_ROOT / "data" / "commanders" / "zada-hedron-grinder" / "simulation.json"

NUM_GAMES = 100_000
NUM_TURNS = 10


# --- Mana cost parser ---

def parse_mana_cost(mana_cost: str) -> dict:
    """Parse mana_cost string into pip breakdown.

    "{1}{R}{R}" -> {generic: 1, R: 2, total: 3}
    Split cards (//): parse first half only.
    """
    if "//" in mana_cost:
        mana_cost = mana_cost.split("//")[0].strip()

    result = {"generic": 0, "R": 0, "total": 0, "X": False}
    symbols = re.findall(r"\{([^}]+)\}", mana_cost)
    for sym in symbols:
        if sym == "X":
            result["X"] = True
        elif sym.isdigit():
            result["generic"] += int(sym)
        elif sym == "R":
            result["R"] += 1
        elif re.fullmatch(r"[WUBRG]/P", sym):
            pass  # A Phyrexian symbol is paid with 2 life: no mana (owner decision 2026-11-30).
        else:
            raise ValueError(
                f"mana_simulation_zada_hedron_grinder: {{{sym}}} in {mana_cost} is not priced here: this module reads "
                "numbers, {X}, R and Phyrexian symbols (2 life); "
                "a two-colour hybrid symbol is read in mana_simulation_perpetual_bloom.py")
    result["total"] = result["generic"] + result["R"]
    return result


# --- Rock definitions ---
# Mana-producing rocks in Pyre & Panic. Hazoret's Monument is a cost-reducer
# for red creatures, not a mana source, and is not modeled here.
# Ruby Medallion likewise reduces red spell cost by 1, not a mana source.

ROCK_DEFS = {
    "Sol Ring":         {"cmc": 1, "R": 0, "C": 2, "burst": False},
}



# --- Land definitions ---

# Every land the module plays has an entry in both tables below, read off its
# text (mana-table fix, owner-approved 2026-11-30); a land with no entry stops
# the run (compute_land_mana and land_enters_tapped raise).

# Spell // land cards played as their land face: Valakut Stoneforge, "This land
# enters tapped." and "{T}: Add {R}.".
MDFC_LAND_NAMES = {"Valakut Awakening // Valakut Stoneforge"}

# Mana each land makes, by colour: {R} or {C}. Cavern of Souls is read as {R}:
# its coloured mana only casts creatures of the chosen type (Goblin), a
# stand-in for restricted mana, which the mana-table fix leaves out.
R_LANDS = {
    "Mountain", "Castle Embereth", "Den of the Bugbear",
    "Sokenzan, Crucible of Defiance",
    "Arena of Glory", "Spinerock Knoll", "Cavern of Souls",
    "Valakut Awakening // Valakut Stoneforge",
}
C_LANDS = {"Kher Keep", "Buried Ruin"}

# How each land enters.
UNTAPPED_LANDS = {"Mountain", "Sokenzan, Crucible of Defiance", "Kher Keep",
                  "Buried Ruin", "Cavern of Souls"}
TAPPED_LANDS = {"Spinerock Knoll", "Valakut Awakening // Valakut Stoneforge"}  # "This land enters tapped."
UNLESS_MOUNTAIN_LANDS = {"Castle Embereth", "Arena of Glory"}  # "enters tapped unless you control a Mountain"


def _no_entry(name: str) -> ValueError:
    return ValueError(
        f"mana_simulation_zada_hedron_grinder: {name} has no land entry; "
        "read its mana and how it enters off its text and add them")


def land_enters_tapped(name: str, battlefield_lands: list[str]) -> bool:
    """Determine if a land enters tapped, given the lands already on the
    battlefield. A land with no entry stops the run."""
    # Den of the Bugbear: "If you control two or more other lands, this land
    # enters tapped."
    if name == "Den of the Bugbear":
        return len(battlefield_lands) >= 2
    if name in UNLESS_MOUNTAIN_LANDS:
        return "Mountain" not in battlefield_lands
    if name in TAPPED_LANDS:
        return True
    if name in UNTAPPED_LANDS:
        return False
    raise _no_entry(name)


# --- Mana pool ---

class ManaPool:
    """Tracks available R and C mana.

    Simplified 2-bucket pool for mono-red:
    - R: red mana sources
    - C: colorless-only mana sources
    """

    def __init__(self):
        self.R = 0
        self.C = 0

    @property
    def total(self):
        return self.R + self.C

    def can_cast(self, pips: dict) -> bool:
        need_R = pips.get("R", 0)
        need_generic = pips.get("generic", 0)
        if self.R < need_R:
            return False
        remaining_R = self.R - need_R
        return (remaining_R + self.C) >= need_generic

    def after_spending(self, pips: dict) -> "ManaPool":
        need_R = pips.get("R", 0)
        need_generic = pips.get("generic", 0)

        pool = ManaPool()
        pool.R = self.R - need_R
        pool.C = self.C

        from_C = min(pool.C, need_generic)
        pool.C -= from_C
        need_generic -= from_C
        pool.R -= need_generic
        return pool


def compute_land_mana(name: str) -> tuple[int, int]:
    """Return (R, C) mana production for an untapped land. A land with no
    entry stops the run."""
    if name in R_LANDS:
        return (1, 0)
    if name in C_LANDS:
        return (0, 1)
    raise _no_entry(name)


# --- Decklist builder ---

def build_decklist(deck_data: dict) -> list[str]:
    """Build the 99-card decklist."""
    cards = []
    for card in deck_data["decklist"]:
        qty = card.get("quantity", 1)
        cards.extend([card["name"]] * qty)
    return cards


def is_land_card(name: str, type_line: str) -> bool:
    """A land by its front face (split on //), or a spell // land card this
    module plays as its land face (MDFC_LAND_NAMES). 'Ojer Taq, Deepest
    Foundation // Temple of Civilization' (front = Creature) is no land.
    """
    front = type_line.split("//")[0].strip() if "//" in type_line else type_line
    return "Land" in front or name in MDFC_LAND_NAMES


def classify_cards(decklist: list[str], metadata: dict) -> dict:
    """Classify each card as land, rock, or spell."""
    ramp_names = set(ROCK_DEFS)
    classified = {"lands": [], "rocks": [], "spells": []}
    for name in decklist:
        if name in ramp_names:
            classified["rocks"].append(name)
        else:
            meta = metadata.get(name, {})
            type_line = meta.get("type_line", "")
            if is_land_card(name, type_line):
                classified["lands"].append(name)
            else:
                classified["spells"].append(name)
    return classified


# --- Mulligan ---

MAX_MULLIGANS = 2


def should_mulligan(hand: list[str], land_set: set[str]) -> bool:
    """Mulligan if 0-1 mana sources (lands + rocks)."""
    ramp_names = set(ROCK_DEFS)
    sources = sum(1 for c in hand if c in land_set or c in ramp_names)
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
    ramp_names = set(ROCK_DEFS)
    candidates = [c for c in hand if c not in land_set and c not in ramp_names]
    candidates.sort(key=lambda c: metadata.get(c, {}).get("cmc", 0), reverse=True)
    if len(candidates) < count:
        lands = sorted((c for c in hand if c in land_set), key=land_rank)
        sources = [c for c in hand if c not in land_set and c not in candidates]
        sources.sort(key=lambda c: metadata.get(c, {}).get("cmc", 0), reverse=True)
        candidates += (lands + sources) if len(lands) >= 5 else (sources + lands)
    return candidates[:count]


# --- Engine pieces (Zada cantrip targets) ---
# Single-target instants/sorceries Zada copies for each other creature you
# control. Tracking these is informational, not used in mana modeling.

ENGINE_PAYOFFS = {
    "Expedite", "Crimson Wisps", "Fists of Flame", "Ancestral Anger",
    "Ancestors' Aid",
}


# --- Game state ---

class GameState:
    def __init__(self, decklist: list[str], metadata: dict, land_set: set[str]):
        self.library = list(decklist)
        random.shuffle(self.library)
        self.hand: list[str] = []
        self.battlefield_lands: list[str] = []
        self.tapped_lands: set[int] = set()
        self.battlefield_rocks: list[str] = []
        self.battlefield_payoffs: set[str] = set()
        self.commander_in_play = False
        self.metadata = metadata
        self.land_set = land_set
        # Each turn's points: (the pool spendable then, the hand then).
        self.mana_per_turn: list[list[tuple[ManaPool, tuple[str, ...]]]] = []
        self.points: list[tuple[ManaPool, tuple[str, ...]]] = []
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
        """Higher = play first. Untapped R > untapped C > tapped lands > the
        spell // land card."""
        if name in MDFC_LAND_NAMES:
            return -1
        tapped = land_enters_tapped(name, self.battlefield_lands)
        base = 0 if tapped else 10
        if name == "Mountain":
            base += 5
        elif name in R_LANDS:
            base += 4
        elif name in C_LANDS:
            base += 2
        return base

    def compute_mana_pool(self) -> ManaPool:
        pool = ManaPool()
        for i, land in enumerate(self.battlefield_lands):
            if i in self.tapped_lands:
                continue
            r, c = compute_land_mana(land)
            pool.R += r
            pool.C += c

        for rock in self.battlefield_rocks:
            rdef = ROCK_DEFS.get(rock)
            if rdef:
                pool.R += rdef.get("R", 0)
                pool.C += rdef.get("C", 0)
        return pool

    def _point(self, pool: ManaPool):
        """Record a point of the turn: the pool spendable now and the hand."""
        snapshot = ManaPool()
        snapshot.R, snapshot.C = pool.R, pool.C
        self.points.append((snapshot, tuple(self.hand)))

    def play_turn(self):
        # Draw step, turn 1 included: the simulation models a four-player
        # free-for-all Commander game, in which no player skips the draw step
        # of their first turn (CR 103.8c).
        self.draw(1)

        # Untap all
        self.tapped_lands.clear()
        self.points = []

        # Play best land from hand
        hand_lands = [(self._land_play_priority(c), c) for c in self.hand if self._is_land(c)]
        hand_lands.sort(reverse=True)

        if hand_lands:
            _, land_name = hand_lands[0]
            self.hand.remove(land_name)

            tapped = land_enters_tapped(land_name, self.battlefield_lands)
            self.battlefield_lands.append(land_name)
            if tapped:
                self.tapped_lands.add(len(self.battlefield_lands) - 1)

        # One pool for the turn's plays (ramp, the commander, the payoffs):
        # each is paid once. Point 0, then a point after each card paid for.
        pool = self.compute_mana_pool()
        self._point(pool)
        pool = self._try_cast_ramp(pool)

        # Cast commander if available (Zada {3}{R} = 4 mana, 1 R pip)
        zada = {"generic": 3, "R": 1}
        if not self.commander_in_play and pool.can_cast(zada):
            self.commander_in_play = True
            pool = pool.after_spending(zada)
            self._point(pool)

        # Track payoffs cast (assume cast when castable from hand); a payoff
        # that was cast leaves the hand.
        for card in list(self.hand):
            if card in ENGINE_PAYOFFS and card not in self.battlefield_payoffs:
                mc = self.metadata.get(card, {}).get("mana_cost", "")
                if mc:
                    pips = parse_mana_cost(mc)
                    if pool.can_cast(pips):
                        self.hand.remove(card)
                        self.battlefield_payoffs.add(card)
                        pool = pool.after_spending(pips)
                        self._point(pool)

        # The turn's record: its points
        self.mana_per_turn.append(self.points)

    def _try_cast_ramp(self, pool: ManaPool) -> ManaPool:
        """Cast mana rocks from hand in priority order and return the mana
        left. Zada only has Sol Ring."""
        rock_priority = ["Sol Ring"]
        for rock_name in rock_priority:
            if rock_name not in self.hand:
                continue
            rdef = ROCK_DEFS[rock_name]
            rock_pips = {"generic": rdef["cmc"], "R": 0}
            if pool.can_cast(rock_pips):
                self.hand.remove(rock_name)
                self.battlefield_rocks.append(rock_name)
                pool = pool.after_spending(rock_pips)
                # The rock's own mana joins what is left; what was spent stays spent.
                pool.R += rdef.get("R", 0)
                pool.C += rdef.get("C", 0)
                self._point(pool)
        return pool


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
    """Return castable non-ramp spells from ``hand`` (a spell // land card is one)."""
    ramp_cards = set(ROCK_DEFS)
    castable = []
    for card in hand:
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
        if is_land_card(name, meta.get("type_line", "")):
            land_set.add(name)
    # Every land has an entry in the land tables: one with none stops the run,
    # before the first shuffle, whether or not a game draws it.
    for name in sorted(land_set):
        land_enters_tapped(name, [])
        compute_land_mana(name)

    mana_by_turn = {t: [] for t in range(1, NUM_TURNS + 1)}
    r_by_turn = {t: [] for t in range(1, NUM_TURNS + 1)}
    hand_land_counts = Counter()
    mulligan_attempts = Counter()

    zero_r_by_turn = {t: 0 for t in range(1, NUM_TURNS + 1)}

    commander_castable_turn = []
    commander_by_turn = {t: 0 for t in range(1, NUM_TURNS + 1)}

    castable_spell_by_turn = {t: 0 for t in range(1, NUM_TURNS + 1)}
    curve_out_games = 0

    tapped_land_turns = {1: 0, 2: 0}

    # flicker_triggers_per_game: for each game, the number of turns after the
    # one Zada became castable (a figure kept from the module this one was
    # copied from; no export reads it).
    # Engine readiness: % games where T6 has 3+ engine pieces on battlefield.
    flicker_triggers_per_game = []
    engine_ready_by_turn = {t: 0 for t in range(1, NUM_TURNS + 1)}

    for _ in range(num_games):
        state = commander_mulligan(decklist, metadata, land_set)
        mulligan_attempts[state.mulligan_attempt] += 1
        hand_land_counts[state.count_lands_in_hand()] += 1

        cmd_cast_turn = None
        cast_every_turn = True
        flicker_count = 0

        for t in range(1, NUM_TURNS + 1):
            lands_before = len(state.battlefield_lands)
            state.play_turn()
            lands_after = len(state.battlefield_lands)

            # The turn's points: total and {R} each at their highest point;
            # a cost is checked at one point.
            points = state.mana_per_turn[-1]
            total_mana = max(pool.total for pool, _ in points)
            r_avail = max(pool.R for pool, _ in points)

            mana_by_turn[t].append(total_mana)
            r_by_turn[t].append(r_avail)

            if r_avail == 0:
                zero_r_by_turn[t] += 1

            # Commander: Zada, Hedron Grinder {3}{R} = CMC 4
            cmd_pips = {"generic": 3, "R": 1}
            if cmd_cast_turn is None and any(pool.can_cast(cmd_pips) for pool, _ in points):
                cmd_cast_turn = t
                commander_by_turn[t] += 1

            castable = any(can_cast_from_hand(state, pool, hand) for pool, hand in points)
            if castable:
                castable_spell_by_turn[t] += 1
            elif t <= 4:
                cast_every_turn = False

            if t <= 2 and lands_after > lands_before:
                new_idx = lands_after - 1
                if new_idx in state.tapped_lands:
                    tapped_land_turns[t] += 1

            # One for each turn after the one Zada became castable.
            if cmd_cast_turn is not None and t > cmd_cast_turn:
                flicker_count += 1

            # Track engine-readiness on this turn
            if len(state.battlefield_payoffs) >= 3:
                engine_ready_by_turn[t] += 1

        flicker_triggers_per_game.append(flicker_count)

        if cmd_cast_turn is not None:
            commander_castable_turn.append(cmd_cast_turn)
            for future_t in range(cmd_cast_turn + 1, NUM_TURNS + 1):
                commander_by_turn[future_t] += 1

        if cast_every_turn:
            curve_out_games += 1

    return {
        "mana_by_turn": mana_by_turn,
        "r_by_turn": r_by_turn,
        "hand_land_counts": hand_land_counts,
        "mulligan_attempts": mulligan_attempts,
        "zero_r_by_turn": zero_r_by_turn,
        "commander_castable_turn": commander_castable_turn,
        "commander_by_turn": commander_by_turn,
        "castable_spell_by_turn": castable_spell_by_turn,
        "curve_out_games": curve_out_games,
        "tapped_land_turns": tapped_land_turns,
        "flicker_triggers_per_game": flicker_triggers_per_game,
        "engine_ready_by_turn": engine_ready_by_turn,
    }


# --- Parallel ---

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
    """Reuse the bulk exporter path so the JSON stays schema-compatible."""
    import sys
    sys.path.insert(0, str(PROJECT_ROOT / "scripts"))
    import export_simulation_results as exporter

    result = exporter.export_zada(metadata)
    if not exporter.validate_output(result, "zada-hedron-grinder"):
        raise ValueError("export_zada produced invalid simulation output")
    return result


def main():
    parser = argparse.ArgumentParser(
        description="Monte Carlo mana base simulation for Hedron Storm (Zada)")
    parser.add_argument("--json", action="store_true",
                        help="Write simulation.json instead of console output")
    args = parser.parse_args()

    with open(DECK_FILE) as f:
        deck_data = json.load(f)
    with open(METADATA_FILE) as f:
        metadata = json.load(f)

    print("Building Hedron Storm decklist...")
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
    print(f"Commander by T1: {stats['commander_by_turn'][1]/total*100:.1f}%")
    print(f"Commander by T2: {stats['commander_by_turn'][2]/total*100:.1f}%")
    print(f"Curve-out rate: {stats['curve_out_games']/total*100:.1f}%")
    print(f"Engine ready (3+ payoffs) by T6: {stats['engine_ready_by_turn'][6]/total*100:.1f}%")


if __name__ == "__main__":
    main()
