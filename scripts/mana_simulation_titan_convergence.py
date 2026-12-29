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
amplifiers, Wayfarer's Bauble (its cast and its crack) and Basalt Monolith's
untap included, which are no Eldrazi.
Gemstone Caverns that began the game on the battlefield has a luck counter and
is tapped for a colour, not for {C}: Forsaken Monument adds nothing to it. One
played from the hand has none and makes {C}, to which the Monument adds. The
one mana of a colour is pooled with the {C} and pays any cost: every printed
mana cost of the deck and its commander with {C} in it has a generic part too,
which that mana can pay.
Order of play (owner decision 2026-12-29). The land played is the one with which
the lands make the most mana that turn, so an Urza's Mine, Power Plant or Tower
goes first beside Planar Nexus, which is all three, or as the third of them, and
an Urza's land before a Wastes beside Urza's Workshop; at the same mana the
two-mana lands, the Nexus and the Workshop go before the rest, and Scorched
Ruins last: a turn later the other land is there to be sacrificed. The rule
looks at this turn's mana only, which has two limits, both reading low. Where
Extraplanar Lens is cast on the turn the Ruins wait, it can cost more than the
wait gains: with Ancient Tomb, a Wastes and Mind Stone out, a second Wastes on
turn 3 lets the Lens exile one, and turn 4 makes five, where the Ruins on turn 3
would have made six. And the Ruins do not wait for a land that adds nothing at
once: with Ancient Tomb and a Wastes out they go before Eye of Ugin or
Mirrorpool for four mana on turns 3 and 4, where the other land first and the
Ruins for it and the Wastes would have made three and then six.
Mirrorpool, tapped, adds none that turn and goes after every land that adds
some: it costs its turn whenever it is played, so the mana is taken first. It
cuts both ways: with nothing to spend the first turns' mana on, Mirrorpool first
would have cost nothing. A paid mulligan of a hand of lands bottoms the one this
order puts last, so Mirrorpool before a land that makes mana at once. Extraplanar
Lens is held until two Wastes are out, one to exile and one to double, and is
never cast if two never come; paid for by the loop below before that, it exiles
nothing. A rock is cast before the Monument or the Lens if only its own mana pays
for both, or if both can be paid for anyway and it makes more than it costs; Mana
Vault and Basalt Monolith never go first to pay for the amplifier, which would
use up their one tap. Wayfarer's Bauble is cracked on the turn it is cast if the
mana is there. Gemstone Caverns exiles the dearest card that makes no mana, a
mana card only if the hand has no other nonland card. Stated limits, both read
low: Thespian's Stage makes {C} and never becomes a copy of a better land ({2},
{T}); Scorched Ruins sacrifices the lands that make least by themselves, so
Planar Nexus, one mana, can go although it completes the Urza's lands.
Wayfarer's Bauble moves a Wastes from the library onto the battlefield, the
one nearest the library's bottom, so that the cards drawn before it stay the
same; with none in the library it is not cracked. The library is not shuffled
afterwards. By the card it is, with one land fewer in it: a later draw here is
a land slightly too often and any other card slightly too seldom (lands read
high, rocks low; the net effect on the mana is not measured).
Mana Vault and Basalt Monolith ("doesn't untap during your untap step") need
not be tapped on the turn they are cast (owner decisions 2026-12-29): each is
kept untapped, its {C}{C}{C} counted at every point, until a cost needs it. The
other sources pay first, and what a tapped one has left over is gone at the
turn's end; none is tapped to cast or crack Wayfarer's Bauble. Zhulodok counts
as cast on the first turn a point reaches his six mana, theirs included, and
that turn spends the kept ones. Later turns with six mana spend them too, on
whatever is cast then. Two kept together always make six, so both are spent.
Until then the same three mana count in every turn's total and for every
castable spell, though a spell would have used them up (both read high). The
Vault's upkeep ({4}: untap it) and the Monolith's {3} without Forsaken Monument
are not paid (a floor), and the Vault's damage is not read.
Basalt Monolith beside Forsaken Monument makes four for three, any amount of
{C} (owner decision 2026-12-29). The loop starts at the first point of a turn
at which both are out and three mana are there, an untapped Monolith's own
four included: with no other mana when the Monolith is untapped (just cast, or
kept), else with three to untap it. It leaves the Monolith untapped, so it runs
on every later turn. Such a turn pays for every nonland card in the hand at its
printed mana value, held interaction included, and for cracking the Bauble,
each once in the game, and for Zhulodok unless an earlier turn could; no cost
of the deck needs a colour. The pair makes any amount; the record counts what
was spent, a floor for what it could make: the turn's mana is the sum of the
costs paid that turn, or the board's own highest point, the Monolith tapped
once, where that is more, as on a turn with nothing new to pay for. The
commander and cascade milestones and a castable spell read any amount. A spell
paid for, Ugin too, goes on counting as castable on later turns, as every spell
the module does not play does. What it would draw or cascade into is not
modelled (a floor). A cost reduction is not either, so the record counts a card
that costs less at its printed cost (Metalwork Colossus at 11; reads high).
Kept stand-ins (read high): Ugin's Labyrinth always makes {C}{C}; Urza's
Workshop scales with Urza's lands without counting artifacts; Shrine of the
Forsaken Gods' second {C}, for colourless spells alone, also pays to crack the
Bauble and to untap the Monolith. Darksteel Monolith makes no mana and is not a
rock here (its {0} cast is not modelled, a floor). Not read either, floors too:
what untaps a mana source (Voltaic Key), copies one or its ability (Echoes of
Eternity, Rings of Brighthearth) or makes a mana trigger happen once more
(Echoes of Eternity, the Monument's and the Lens's); what gives a land a mana
ability (Emrakul, the Exigent Doom); what is sacrificed for mana (Krark-Clan
Ironworks, Glaring Fleshraker's tokens); and the cards a card draws, plays off
the library, searches for or returns (Mystic Forge, Urza's Cave, Buried Ruin).

The reading (spendable mana, owner-approved 2026-11-30): a turn's mana is read
at its points, after the land drop and after each card or crack paid for, each
the mana left plus what entered this turn makes (Worn Powerstone from the
next). When Forsaken Monument is cast, each land and rock tapped for {C} that
its cost and the turn's earlier ones can leave untapped, the smallest first,
makes its extra {C} that turn; one that entered tapped, a spent Mana Vault or
Basalt Monolith and Gemstone Caverns with its luck counter do not, and one still
kept makes four. When Extraplanar Lens is cast, the extra mana it would give
Wastes not yet tapped is not added (a floor; it can start the loop above a turn
late). The total, the Zhulodok (6) and cascade (7) milestones and a castable
spell read the turn's highest point; on a turn with the loop the total is the
costs paid where that is more, and the milestones and a castable spell read any
amount.
"""

import argparse
import itertools
import json
import math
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
# - Ugin's Labyrinth: 2, as if it always exiled a card (a stand-in that reads
#   high when the hand holds no colourless card of mana value 7 or more)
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
# cmc: its mana value; mana: what it makes for a tap
# burst: does not untap, so its mana is there once (Mana Vault, Basalt Monolith)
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

# --- Basalt Monolith beside Forsaken Monument: {T}: four {C}; {3}: untap it ---
MONOLITH = "Basalt Monolith"
MONOLITH_UNTAP_COST = 3

LENS_WASTES = 2  # Extraplanar Lens: one Wastes to exile, one that then makes two

COMMANDER_COST = 6  # Zhulodok, Void Gorger {5}{C}

# The nonland cards the module plays
MANA_CARDS = {*ROCK_DEFS, *LAND_FETCH_DEFS, *AMPLIFIER_DEFS, UGIN}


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
        # One for each Urza's land out, itself among them, its metalcraft not checked
        base = sum(1 for l in battlefield_lands if l in URZA_LANDS)
    elif name == "Wastes" and has_lens:
        base = 2

    # Forsaken Monument: one more {C} from a land tapped for {C}, which Gemstone
    # Caverns with its luck counter (one mana of a colour instead) is not
    if has_forsaken and not (name == "Gemstone Caverns" and caverns_lucky):
        base += 1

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
        self.lens_doubles = False  # it was out when the turn began: on its cast turn it adds nothing
        self.ugin_out = False
        self.loop = False  # Basalt Monolith and Forsaken Monument make any amount of mana this turn
        self.paid_by_loop: list[str] = []  # the spells it has paid for: castable, their cost counted
        self.spent = 0  # the costs paid this turn
        self.pool = 0  # the turn's mana from every source but the held rocks
        self.held: list[str] = []  # Mana Vault and Basalt Monolith while untapped
        self.caverns_lucky = False  # Gemstone Caverns began on the battlefield, with a luck counter
        self.battlefield_baubles: list[str] = []  # land-fetch artifacts waiting to crack
        self.pending_lands: list[str] = []  # lands a Bauble put onto the battlefield tapped (counted from next turn)
        # Lands that entered tapped this turn (ENTERS_TAPPED): on the
        # battlefield, no mana until next turn.
        self.lands_entered_tapped: list[str] = []
        # This turn's points: (the mana spendable then, the hand then).
        self.points: list[tuple[int, tuple[str, ...]]] = []

    def draw(self, n: int = 1):
        for _ in range(n):
            if self.library:
                self.hand.append(self.library.pop())

    def opening_hand_stats(self) -> dict:
        lands = sum(1 for c in self.hand if self._is_land(c))
        rocks = sum(1 for c in self.hand if c in ROCK_DEFS or c in LAND_FETCH_DEFS)
        return {"lands": lands, "sources": lands + rocks}

    def _is_land(self, name: str) -> bool:
        return name in _land_set

    def _lands_with(self, name: str) -> list[str]:
        """The lands out once ``name`` is played: Scorched Ruins takes the
        place of the two that make least."""
        lands = list(self.battlefield_lands)
        if name == "Scorched Ruins":
            for _ in range(2):
                lands.remove(min(lands, key=lambda land: self._land_mana(land, lands)))
        return [*lands, name]

    def _land_priority(self, name: str) -> tuple[int, int]:
        """Higher = play first: the mana all the lands then make this turn,
        then a place among the lands that make the same."""
        # Scorched Ruins needs 2+ lands to sac
        if name == "Scorched Ruins" and len(self.battlefield_lands) < 2:
            return -1, -1

        lands = self._lands_with(name)
        mana = sum(self._land_mana(land, lands) for land in lands)
        if name in ENTERS_TAPPED:
            mana -= self._land_mana(name, lands)

        # 2-mana lands
        if name in ("Ancient Tomb", "Eldrazi Temple", "Ugin's Labyrinth"):
            place = 8
        # Planar Nexus (enables Tron with 1 piece)
        elif name == "Planar Nexus":
            place = 7 if any(land in TRON_PIECES for land in self.battlefield_lands) else 4
        # Urza's Workshop scales with Urza lands
        elif name == "Urza's Workshop":
            place = 6
        # Scorched Ruins wait: next turn the other land is there to sacrifice
        elif name == "Scorched Ruins":
            place = -1
        # 0-mana utility lands are the lowest but for them
        elif name in ZERO_MANA_LANDS:
            place = 0
        else:
            place = 3  # default 1-mana land
        return mana, place

    def _land_mana(self, name: str, lands: list[str]) -> int:
        """The mana a land makes beside ``lands``, itself among them."""
        return land_base_mana(name, lands, self.has_forsaken, self.lens_doubles, self.caverns_lucky)

    def available(self) -> int:
        """The mana spendable now, the held rocks' included."""
        return self.pool + sum(rock_mana(name, self.has_forsaken) for name in self.held)

    def _point(self):
        """Record a point of the turn: the mana spendable now and the hand.
        With Basalt Monolith and Forsaken Monument out, a point that can pay to
        untap the Monolith starts their loop; an untapped Monolith counts its
        own mana toward that."""
        available = self.available()
        self.points.append((available, tuple(self.hand)))
        if self.has_forsaken and MONOLITH in self.battlefield_rocks and available >= MONOLITH_UNTAP_COST:
            self.loop = True

    def _pay(self, cost: int):
        """Pay ``cost`` out of the pool, tapping a held rock into it only
        when the pool is short."""
        self.spent += cost
        while self.pool < cost:
            self.pool += rock_mana(self.held.pop(), self.has_forsaken)
        self.pool -= cost

    def _untapped_for_c(self) -> int:
        """How many lands and rocks can still be untapped with the pool's mana
        unspent, among those tapped for {C}: the ones that make least, as many
        as the pool covers. The costs paid this turn tapped the others."""
        makes = [rock_mana(name, self.has_forsaken) for name in self.battlefield_rocks
                 if not ROCK_DEFS[name]["burst"]]  # a Worn Powerstone cast this turn comes after the Monument
        makes += [self._land_mana(name, self.battlefield_lands) for name in self.battlefield_lands
                  if name not in ZERO_MANA_LANDS and name not in self.lands_entered_tapped
                  and not (name == "Gemstone Caverns" and self.caverns_lucky)]
        return sum(total <= self.pool for total in itertools.accumulate(sorted(makes)))

    def enter(self, name: str):
        """Put a mana card just cast onto the battlefield, with the mana it
        makes at once."""
        if name == "Forsaken Monument":
            self.pool += self._untapped_for_c()
            self.has_forsaken = True
        elif name == "Extraplanar Lens":
            # Imprint: exile a Wastes, which the card allows and does not ask
            # for, only where another is left to make one more mana.
            if self.battlefield_lands.count("Wastes") >= LENS_WASTES:
                self.battlefield_lands.remove("Wastes")
                self.has_lens = True
        elif name == UGIN:
            self.ugin_out = True
            self.pool += UGIN_MANA
        elif name in LAND_FETCH_DEFS:
            self.battlefield_baubles.append(name)
        else:
            self.battlefield_rocks.append(name)
            if ROCK_DEFS[name]["burst"]:
                self.held.append(name)
            elif not ROCK_DEFS[name].get("tapped"):  # tapped: no mana until next turn
                self.pool += rock_mana(name, self.has_forsaken)

    def crack(self, name: str):
        """Sacrifice a Bauble: the Wastes nearest the library's bottom, index
        0, goes onto the battlefield tapped (no mana this turn)."""
        self.library.remove(LAND_FETCH_DEFS[name]["fetches"])
        self.battlefield_baubles.remove(name)
        self.pending_lands.append(LAND_FETCH_DEFS[name]["fetches"])

    def play_turn(self):
        """Simulate one turn: untap, draw, play a land, cast the rocks and
        amplifiers, then Ugin, then Wayfarer's Bauble and crack it, with a
        point after each. What the loop pays for beyond the board's own mana
        is left to pay_with_the_loop."""
        self.points = []
        self.loop = False
        self.lens_doubles = self.has_lens
        self.spent = 0
        # Move pending lands (entered tapped last turn) to battlefield
        self.battlefield_lands.extend(self.pending_lands)
        self.pending_lands = []
        # Untap step: a land that entered tapped last turn makes mana from now on.
        self.lands_entered_tapped = []

        # Draw step, turn 1 included: the simulation models a four-player
        # free-for-all Commander game, in which no player skips the draw step
        # of their first turn (CR 103.8c).
        self.draw(1)

        # Play best land from hand
        hand_lands = [(self._land_priority(c), c) for c in self.hand if self._is_land(c)]
        hand_lands.sort(reverse=True)

        for priority, land_name in hand_lands:
            if priority < (0, 0):
                continue  # can't play (e.g. Scorched Ruins with <2 lands)
            self.hand.remove(land_name)
            self.battlefield_lands = self._lands_with(land_name)
            if land_name in ENTERS_TAPPED:
                self.lands_entered_tapped.append(land_name)
            break

        # Point 0: the mana available before casting
        self.pool = self._total_mana()
        self._point()

        # Try to cast rocks/amplifiers, highest value first
        castable = self._get_castable_from_hand(self.available())
        while castable:
            name, cmc = castable[0]
            self._pay(cmc)
            self.hand.remove(name)
            self.enter(name)
            self._point()
            castable = self._get_castable_from_hand(self.available())

        # Then Ugin, whose {C}{C}{C} counts at once (on a turn with the loop,
        # which pays for him, from the next)
        if UGIN in self.hand and not self.loop and can_pay_ugin(self.available(), self.battlefield_lands):
            self._pay(UGIN_COST)
            self.hand.remove(UGIN)
            self.enter(UGIN)
            self._point()

        # Deploy baubles from hand (costs 1), never by tapping a held rock
        for card in list(self.hand):
            if card in LAND_FETCH_DEFS:
                fetch = LAND_FETCH_DEFS[card]
                if self.pool >= fetch["cmc"]:
                    self._pay(fetch["cmc"])
                    self.hand.remove(card)
                    self.enter(card)
                    self._point()

        # Crack baubles (costs 2, nor by a held rock), one just cast too: no
        # creature, so its {T} does not wait; with no Wastes in the library to find, one is not cracked
        for bname in list(self.battlefield_baubles):
            fetch = LAND_FETCH_DEFS[bname]
            if self.pool >= fetch["crack_cost"] and fetch["fetches"] in self.library:
                self._pay(fetch["crack_cost"])
                self.crack(bname)
                self._point()

        # A turn with the commander's six mana spends the held rocks
        if max(available for available, _ in self.points) >= COMMANDER_COST:
            self.held = []

    def _total_mana(self) -> int:
        """Calculate the turn's mana from all sources but the held rocks, read
        after the land drop. A land that entered tapped this turn is on the
        battlefield (it counts toward the land-count conditions) but makes no
        mana."""
        total = UGIN_MANA if self.ugin_out else 0
        tapped_lands = Counter(self.lands_entered_tapped)
        for land in self.battlefield_lands:
            if tapped_lands[land]:
                tapped_lands[land] -= 1
                continue
            total += self._land_mana(land, self.battlefield_lands)

        for rock_name in self.battlefield_rocks:
            if not ROCK_DEFS[rock_name]["burst"]:
                total += rock_mana(rock_name, self.has_forsaken)

        return total

    def _get_castable_from_hand(self, available_mana: int) -> list[tuple[str, int]]:
        """Return the castable rocks and amplifiers of the hand, in the order
        they are cast, each group by its mana for its cost: the rocks that go
        before the amplifiers, the amplifiers, the other rocks. Beside the
        dearest castable amplifier a rock goes first if both can be paid for
        and it makes more than it costs (Sol Ring, Mana Vault), or if only its
        own mana pays for both. For that second case a held rock (its one tap
        would go to the amplifier) and one that enters tapped count for none."""
        amplifiers = {card: AMPLIFIER_DEFS[card]["cmc"] for card in self.hand if card in AMPLIFIER_DEFS}
        if self.battlefield_lands.count("Wastes") < LENS_WASTES:
            amplifiers.pop("Extraplanar Lens", None)
        castable = [(card, cmc, 10.0) for card, cmc in amplifiers.items() if cmc <= available_mana]
        dearest = max((cmc for _, cmc, _ in castable), default=math.inf)
        for card in self.hand:
            if card in ROCK_DEFS and ROCK_DEFS[card]["cmc"] <= available_mana:
                rock = ROCK_DEFS[card]
                rank = rock["mana"] / rock["cmc"]
                at_once = 0 if rock["burst"] or rock.get("tapped") else rock_mana(card, self.has_forsaken)
                left = available_mana - rock["cmc"]
                if rock["mana"] > rock["cmc"] if left >= dearest else left + at_once >= dearest:
                    rank += 10.0
                castable.append((card, rock["cmc"], rank))

        castable.sort(key=lambda x: x[2], reverse=True)
        return [(name, cmc) for name, cmc, _ in castable]


# The decklist's lands, for fast lookups (filled by run_simulation)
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


def pay_with_the_loop(state: "GameState", metadata: dict, commander_cost: int) -> int:
    """On a turn with the loop (Basalt Monolith and Forsaken Monument), after
    play_turn has spent the board's own mana: a point with any amount of mana,
    at which the spells the loop has paid for still count as in the hand; then
    pay for every nonland card in the hand, for cracking the Bauble and
    ``commander_cost``, 0 once the commander has been payable on an earlier
    turn. Returns the sum of the costs paid this turn, play_turn's included."""
    state.points.append((math.inf, (*state.hand, *state.paid_by_loop)))
    for card in [c for c in state.hand if c not in _land_set]:
        state.spent += int(metadata[card]["cmc"])
        state.hand.remove(card)
        if card in MANA_CARDS:
            state.enter(card)
        if card not in MANA_CARDS or card == UGIN:
            state.paid_by_loop.append(card)
    for name in list(state.battlefield_baubles):
        if LAND_FETCH_DEFS[name]["fetches"] in state.library:
            state.spent += LAND_FETCH_DEFS[name]["crack_cost"]
            state.crack(name)
    state.spent += commander_cost
    state.held = [MONOLITH]  # the loop leaves it untapped
    return state.spent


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
                # Exile the dearest nonland card, a mana card only if no other is there; of a hand of lands, the last
                non_lands = [c for c in state.hand if not state._is_land(c)]
                if non_lands:
                    dearest = max(non_lands, key=lambda c: (c not in MANA_CARDS, metadata.get(c, {}).get("cmc", 0)))
                    state.hand.remove(dearest)
                else:
                    state.hand.pop()

        # Simulate turns
        zhulodok_turn = None
        cascade_turn = None
        cast_every_turn = True
        for t in range(1, NUM_TURNS + 1):
            state.play_turn()
            # The turn's points: the total is the highest; each milestone and
            # a castable spell is met when one point reaches it. On a turn with
            # the loop one point has any amount, and the total is what was
            # spent where that is more than the board's own highest point.
            points = state.points
            total = max(available for available, _ in points)
            if state.loop:
                commander_cost = COMMANDER_COST if zhulodok_turn is None else 0
                total = max(total, pay_with_the_loop(state, metadata, commander_cost))
            mana_by_turn[t].append(total)
            best = max(available for available, _ in points)

            if zhulodok_turn is None and best >= COMMANDER_COST:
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
