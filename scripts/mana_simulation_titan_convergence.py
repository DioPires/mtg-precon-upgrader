#!/usr/bin/env python3
"""Monte Carlo mana base simulation for Titan Convergence (Zhulodok, Void Gorger).

Simulates 100,000 games measuring mana production turns 1-10 with the
decklist (commander in command zone).

The deck plays its own turns (owner decision 2026-12-29); the deal, the
mulligan and the card a paid one bottoms, the record's form and the command line
are the shared ones (Simulation in mana_engine_lib.py).

The mulligan is the rule of every deck (Simulation.should_mulligan). What this
module answers is which sources the hand can cast with no card drawn
(OpeningHand): its lands played one a turn in the order below, and its rocks,
Wayfarer's Bauble (owner decision 2026-12-27) and Ugin, Eye of the Storms cast
in every order, each judged on the line best for it; Mana Vault and Basalt
Monolith pay once. Eldrazi Temple's second {C}, for colourless Eldrazi, pays for
none of them: low beside the games below, which let it pay for all but Ugin.
Ugin's Labyrinth makes {C}{C} with no card in the hand to exile, and Urza's
Workshop {C} for each Urza's land with no artifact out, as in the games (high).
Forsaken Monument and Extraplanar Lens are never sources (never_counted), nor
are two lands: Eye of Ugin, which makes no mana, and Scorched Ruins, which takes
two others (owner decision 2026-12-29). Where the hand plays the Ruins their
mana pays for a source: a hand of the Ruins, the Eye, a Wastes and Thran Dynamo
is kept on the last two. The Ruins, the Eye and one more land with no source to
cast go back, though the Ruins would make four mana on turn 3 (low). Gemstone
Caverns is read as played from the hand, {C}, though it may begin the game on
the battlefield. The deck's goldfish plays the same rule on the same lands and
sources, and reads some hands otherwise: there the Temple's second {C} pays for
any source; the Labyrinth and the Workshop ask for what the cards ask for; the
card the Labyrinth exiles can be Ugin, then no source (low where the mana is
enough without the exile); the lands go in an order of its own, so either can
cast Ugin where the other cannot; choosing the two lands the Ruins take, it
counts the further mana of an Urza's land or Shrine of the Forsaken Gods also
while the land makes one, so it can give up the Labyrinth or the Temple and keep
that land (a known limit, low: 21 of the 1,683 times it played the Ruins in
10,000 games gave up more mana than needed); and a paid mulligan bottoms by an
order of its own, where this one bottoms the dearest card that is neither a land
nor a source the hand can cast; with none, from five lands on the land its
turn-1 land drop ranks lowest, else the dearest source. These are the
differences that a sweep of 1,200,000 hands on 2026-12-29 found, not a proof
that there is no other. A hand with Ugin, the Ruins, Planar Nexus, Urza's Tower,
Urza's Mine and Mind Stone casts him here, on seven mana on turn 3; the goldfish
plays the Tower and the Mine first and gives both up.

Land and rock readings (mana-table fix, owner-approved 2026-11-30): every
land of the deck has an entry in DECK read off its text, and a land with
none stops the run, checked for every land of the decklist before the first
shuffle, whether or not a game draws it. Mirrorpool and Worn Powerstone enter
tapped: on the battlefield the turn they enter (Mirrorpool counts as a land),
no mana until the next turn. Extraplanar Lens adds mana only once it has exiled a Wastes.
Ugin, Eye of the Storms ({7}, "0: Add {C}{C}{C}.") is cast after every rock and
amplifier and makes {C}{C}{C} that turn and every later one, with no Forsaken
Monument bonus (a loyalty ability taps nothing); he stays once cast (reads
high), and his other abilities are not read (a floor). Eldrazi Temple's second
{C} pays only for colourless Eldrazi spells and the abilities of colourless
Eldrazi. Kept in the games (reads high): of the cards a turn casts only Ugin is
refused it (can_pay_ugin); it pays in full for the rocks, the amplifiers,
Wayfarer's Bauble (its cast and its crack) and Basalt Monolith's untap, which
are no Eldrazi. The castable-spell figure counts it for an Eldrazi alone
(can_cast_from_hand).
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

import itertools
import math
import sys
from copy import copy
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mana_engine_lib
from mana_engine_lib import NUM_TURNS, CardFacts, Category, Land, OwnTurns, Simulation, Tapped

# --- The lands ---

# Every land of the deck has an entry: the {C} it makes alone, whether it
# enters tapped and the lands it takes, read off its text. A land with no entry
# stops the run (owner decision 2026-11-30), so a land added to the deck is
# read here first. One rule: the turns play each of these values as declared,
# and what a board makes of a land adds to its declared {C} (land_base_mana),
# or TitanSimulation refuses the declaration. It refuses two: lands given up for
# a land that can enter without being played (Gemstone Caverns, and the Wastes
# that Wayfarer's Bauble finds), and an Urza's Workshop declared to make other
# than {C}, since what it makes is counted off the board, that {C} for each
# Urza's land.
# - Eldrazi Temple: 2 (all but its first {C} is only for colourless Eldrazi;
#   read in full for every card a turn casts but Ugin, which reads high:
#   can_pay_ugin; a castable spell reads it as the card says)
# - Gemstone Caverns: 1, {C}, or one mana of a colour with its luck counter
# - Ugin's Labyrinth: 2, as if it always exiled a card (a stand-in that reads
#   high when the hand holds no colourless card of mana value 7 or more)
# - Ancient Tomb: 2 ({C}{C}); ranked with the two-mana lands
# - Scorched Ruins: 4 (it enters only by sacrificing two lands)
# - Shrine of the Forsaken Gods: 1, and one more from 7 lands on
# - Urza's Mine/Power Plant/Tower: 1; with all three, one more, the Tower two
# - Planar Nexus: 1, enables Tron
# - Urza's Workshop: scales with Urza land count; its metalcraft (three or
#   more artifacts) is not counted, a stand-in that reads high below three
# - Wastes: 1, and one more once Extraplanar Lens has exiled a Wastes
LANDS = {
    "Ancient Tomb": Land("C C", 0),
    "Blast Zone": Land("C", 0),
    "Bonders' Enclave": Land("C", 0),
    "Buried Ruin": Land("C", 0),
    "Cavern of Souls": Land("C", 0),
    "Eldrazi Temple": Land("C C", 0),
    "Emergence Zone": Land("C", 0),
    "Eye of Ugin": Land("", 0),
    "Gemstone Caverns": Land("C", 0),
    "Hall of Echoes": Land("C", 0),
    "Inventors' Fair": Land("C", 0),
    "Mirrorpool": Land("C", 0, Tapped()),
    "Planar Nexus": Land("C", 0),
    "Reliquary Tower": Land("C", 0),
    "Sanctum of Ugin": Land("C", 0),
    "Scavenger Grounds": Land("C", 0),
    "Scorched Ruins": Land("C C C C", 0, gives_up=2),
    "Shrine of the Forsaken Gods": Land("C", 0),
    "Strip Mine": Land("C", 0),
    "Thespian's Stage": Land("C", 0),
    "Ugin's Labyrinth": Land("C C", 0),
    "Urza's Cave": Land("C", 0),
    "Urza's Mine": Land("C", 0),
    "Urza's Power Plant": Land("C", 0),
    "Urza's Tower": Land("C", 0),
    "Urza's Workshop": Land("C", 0),
    "War Room": Land("C", 0),
    "Wastes": Land("C", 0),
}

CAVERNS = "Gemstone Caverns"
WORKSHOP = "Urza's Workshop"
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

DECK = OwnTurns(
    deck_id="titan-convergence",
    commander="Zhulodok, Void Gorger",
    lands=LANDS,
    sources={Category.ROCKS: (*ROCK_DEFS, *LAND_FETCH_DEFS), Category.SPELLS: (*AMPLIFIER_DEFS, UGIN)},
    never_counted={
        "Forsaken Monument": "it makes no mana, and adds to what other permanents make",
        "Extraplanar Lens": "it makes no mana, and adds to what a land makes",
    },
    first_turns=("cascade_ready_turns",),       # the first turn with seven mana: Zhulodok's spells cascade
)


class TitanCards(CardFacts):
    """A run's cards, with what the deck's turns read of its declaration."""

    def __init__(self, deck: OwnTurns, metadata: dict, land_set: set[str]):
        super().__init__(metadata, land_set)
        self.sources = {*deck.published}
        self.rocks, self.fetchers, self.amplifiers = (
            {name: card for name, card in table.items() if name in self.sources}
            for table in (ROCK_DEFS, LAND_FETCH_DEFS, AMPLIFIER_DEFS))
        # What the mulligan's play-out casts (OpeningHand), at its cost
        self.source_costs = {name: cost for name, cost in (
            *((name, card["cmc"]) for table in (self.rocks, self.fetchers, self.amplifiers)
              for name, card in table.items()), (UGIN, UGIN_COST))
            if name in deck.counted_sources}
        self.land_mana = {name: len(land.makes.split()) for name, land in deck.lands.items()}   # each alone
        self.gives_up = {name: land.gives_up for name, land in deck.lands.items()}
        # "This land enters tapped.": on the battlefield, so counted as a land,
        # the turn it enters, with no mana that turn.
        self.enter_tapped = {name for name, land in deck.lands.items() if land.entry == Tapped()}


def can_pay_ugin(state: "GameState", available: int) -> bool:
    """Whether ``available`` mana pays for Ugin, no Eldrazi: all but the first
    {C} of each untapped Eldrazi Temple is held back from him. Only he is
    refused it: the rocks and amplifiers cast before him are paid out of the
    whole of ``available`` (kept, reads high)."""
    return available - state.for_eldrazi_alone() >= UGIN_COST


def land_base_mana(name: str, base: int, battlefield_lands: list[str], has_forsaken: bool, has_lens: bool,
                   caverns_lucky: bool) -> int:
    """Calculate mana a land produces given current board state.

    `base` is the {C} it is declared to make alone, to which the board adds.
    `has_lens` is true only once Extraplanar Lens has exiled a Wastes.
    `caverns_lucky` is true when Gemstone Caverns has its luck counter.
    """
    if base == 0:
        return 0

    if name == "Shrine of the Forsaken Gods":
        base += len(battlefield_lands) >= 7
    elif name in TRON_PIECES:
        # Check if Tron is assembled (all 3 types present, Planar Nexus counts as all)
        has_nexus = "Planar Nexus" in battlefield_lands
        types_present = set()
        for land in battlefield_lands:
            if land in TRON_PIECES:
                types_present.add(land)
        tron_complete = (len(types_present) >= 3) or (has_nexus and len(types_present) >= 1)

        if tron_complete:
            base += 2 if name == "Urza's Tower" else 1
    elif name == WORKSHOP:
        # Its {C} for each Urza's land out, itself among them, its metalcraft not checked
        base = sum(1 for l in battlefield_lands if l in URZA_LANDS)
    elif name == "Wastes" and has_lens:
        base += 1

    # Forsaken Monument: one more {C} from a land tapped for {C}, which Gemstone
    # Caverns with its luck counter (one mana of a colour instead) is not
    if has_forsaken and not (name == CAVERNS and caverns_lucky):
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
    """A game about to draw its hand from ``library``, a shuffled one."""

    def __init__(self, library: list[str], cards: TitanCards):
        self.library, self.cards = library, cards
        self.hand: list[str] = []
        self.mulligan_attempt = 0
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
        # Lands that entered tapped this turn (TitanCards.enter_tapped): on the
        # battlefield, no mana until next turn.
        self.lands_entered_tapped: list[str] = []
        # This turn's points: (the mana spendable then, the hand then).
        self.points: list[tuple[int, tuple[str, ...]]] = []

    def draw(self, n: int = 1):
        for _ in range(n):
            if self.library:
                self.hand.append(self.library.pop())

    def _is_land(self, name: str) -> bool:
        return name in self.cards.land_set

    def _lands_with(self, name: str) -> list[str]:
        """The lands out once ``name`` is played: Scorched Ruins takes the
        place of the two that make least, as many as it is declared to."""
        lands = list(self.battlefield_lands)
        for _ in range(self.cards.gives_up[name]):
            lands.remove(min(lands, key=lambda land: self._land_mana(land, lands)))
        return [*lands, name]

    def _land_priority(self, name: str) -> tuple[int, int]:
        """Higher = play first: the mana all the lands then make this turn,
        then a place among the lands that make the same."""
        # Not playable: Scorched Ruins needs 2+ lands to sac
        if len(self.battlefield_lands) < self.cards.gives_up[name]:
            return -1, -1

        lands = self._lands_with(name)
        mana = sum(self._land_mana(land, lands) for land in lands)
        if name in self.cards.enter_tapped:
            mana -= self._land_mana(name, lands)

        # Scorched Ruins waits: next turn the other land is there to sacrifice
        if self.cards.gives_up[name]:
            place = -1
        # 2-mana lands
        elif self.cards.land_mana[name] >= 2:
            place = 8
        # Planar Nexus (enables Tron with 1 piece)
        elif name == "Planar Nexus":
            place = 7 if any(land in TRON_PIECES for land in self.battlefield_lands) else 4
        # Urza's Workshop scales with Urza lands
        elif name == WORKSHOP:
            place = 6
        # 0-mana utility lands are the lowest but for Scorched Ruins
        elif self.cards.land_mana[name] == 0:
            place = 0
        else:
            place = 3  # default 1-mana land
        return mana, place

    def untapped_lands(self) -> list[str]:
        """The lands out but those that entered tapped this turn."""
        lands = list(self.battlefield_lands)
        for name in self.lands_entered_tapped:
            lands.remove(name)
        return lands

    def for_eldrazi_alone(self) -> int:
        """The turn's mana from Eldrazi Temple that pays for colourless
        Eldrazi and nothing else: all but the first {C} of each."""
        return sum(max(0, self.cards.land_mana[name] - 1) for name in self.untapped_lands()
                   if name == "Eldrazi Temple")

    def drop_land(self) -> bool:
        """Play the best land of the hand, if one can be played."""
        priority, name = max(((self._land_priority(c), c) for c in self.hand if self._is_land(c)),
                             default=((-1, -1), ""))
        if priority[0] < 0:
            return False  # no land, or none playable (e.g. Scorched Ruins with <2 lands)
        self.hand.remove(name)
        self.battlefield_lands = self._lands_with(name)
        if name in self.cards.enter_tapped:
            self.lands_entered_tapped.append(name)
        return True

    def _land_mana(self, name: str, lands: list[str]) -> int:
        """The mana a land makes beside ``lands``, itself among them."""
        return land_base_mana(name, self.cards.land_mana[name], lands, self.has_forsaken, self.lens_doubles,
                              self.caverns_lucky)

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
        makes += [self._land_mana(name, self.battlefield_lands) for name in self.untapped_lands()
                  if self.cards.land_mana[name]
                  and not (name == CAVERNS and self.caverns_lucky)]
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
        elif name in self.cards.fetchers:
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

        self.drop_land()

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
        if (UGIN in self.hand and UGIN in self.cards.sources and not self.loop
                and can_pay_ugin(self, self.available())):
            self._pay(UGIN_COST)
            self.hand.remove(UGIN)
            self.enter(UGIN)
            self._point()

        # Deploy baubles from hand (costs 1), never by tapping a held rock
        for card in list(self.hand):
            if card in self.cards.fetchers:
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
        for land in self.untapped_lands():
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
        cards = self.cards
        amplifiers = {card: cards.amplifiers[card]["cmc"] for card in self.hand if card in cards.amplifiers}
        if self.battlefield_lands.count("Wastes") < LENS_WASTES:
            amplifiers.pop("Extraplanar Lens", None)
        castable = [(card, cmc, 10.0) for card, cmc in amplifiers.items() if cmc <= available_mana]
        dearest = max((cmc for _, cmc, _ in castable), default=math.inf)
        for card in self.hand:
            rock = cards.rocks.get(card)
            if rock and rock["cmc"] <= available_mana:
                rank = rock["mana"] / rock["cmc"]
                at_once = 0 if rock["burst"] or rock.get("tapped") else rock_mana(card, self.has_forsaken)
                left = available_mana - rock["cmc"]
                if rock["mana"] > rock["cmc"] if left >= dearest else left + at_once >= dearest:
                    rank += 10.0
                castable.append((card, rock["cmc"], rank))

        castable.sort(key=lambda x: x[2], reverse=True)
        return [(name, cmc) for name, cmc, _ in castable]


class OpeningHand(GameState):
    """An opening hand played out for its mulligan with no card drawn, off
    copies: the game it is of does not move. One object is one line of play;
    ``castable`` plays them all. The module's notes say what it reads."""

    def __init__(self, game: GameState):
        super().__init__([], game.cards)
        self.hand = list(game.hand)

    def castable(self) -> set[str]:
        """The hand's sources beside its lands, each of which some line of play
        casts. A turn drops its land, then casts any of them that its mana pays
        for, or none. A turn with no land to drop that casts nothing new on any
        line is the last."""
        costs = {name: self.cards.source_costs[name] for name in self.hand if name in self.cards.source_costs}
        found: set[str] = set()
        lines = [self]
        while len(found) < len(costs):
            begun, dropped = {line.board() for line in lines}, False
            for line in lines:
                line.lands_entered_tapped = []
                dropped |= line.drop_land()
                line.pool = line._total_mana() - line.for_eldrazi_alone()
            turn, after, seen = list(lines), {}, set()
            for line in turn:                # it grows as cards are cast
                after.setdefault(line.board(), line)
                for name, cost in costs.items():
                    if name not in line.hand or line.available() < cost:
                        continue
                    found.add(name)
                    then = line.copy()
                    then._pay(cost)
                    then.hand.remove(name)
                    then.enter(name)
                    if (one := (then.board(), then.pool)) not in seen:
                        seen.add(one)
                        turn.append(then)
            if not dropped and after.keys() == begun:
                break
            lines = list(after.values())
        return found

    def board(self) -> tuple:
        """The lands out, the cards left in the hand and the rocks still held:
        what else is out follows from them."""
        return tuple(sorted(self.battlefield_lands)), tuple(self.hand), tuple(sorted(self.held))

    def copy(self) -> "OpeningHand":
        """This line of play, to go on another way."""
        other = copy(self)
        vars(other).update({name: value.copy() for name, value in vars(self).items() if isinstance(value, list)})
        return other


def can_cast_from_hand(state: "GameState", available_mana: int, hand) -> list[str]:
    """The nonland cards of ``hand`` with a mana value above 0 that the mana
    pays for: all but the first {C} of each untapped Eldrazi Temple for an
    Eldrazi alone (each of this deck's is colourless, as its commander's
    identity is). The turn may have paid for a card of another kind with it."""
    castable, for_others = [], available_mana - state.for_eldrazi_alone()
    for card in hand:
        if state._is_land(card):
            continue
        cmc = state.cards.mana_value(card)
        if cmc == 0:
            continue
        if (available_mana if state.cards.is_a(card, "Eldrazi") else for_others) >= cmc:
            castable.append(card)
    return castable


def pay_with_the_loop(state: "GameState", commander_cost: int) -> int:
    """On a turn with the loop (Basalt Monolith and Forsaken Monument), after
    play_turn has spent the board's own mana: a point with any amount of mana,
    at which the spells the loop has paid for still count as in the hand; then
    pay for every nonland card in the hand, for cracking the Bauble and
    ``commander_cost``, 0 once the commander has been payable on an earlier
    turn. Returns the sum of the costs paid this turn, play_turn's included."""
    state.points.append((math.inf, (*state.hand, *state.paid_by_loop)))
    for card in [c for c in state.hand if not state._is_land(c)]:
        state.spent += int(state.cards.mana_value(card))
        state.hand.remove(card)
        if card in state.cards.sources:
            state.enter(card)
        if card not in state.cards.sources or card == UGIN:
            state.paid_by_loop.append(card)
    for name in list(state.battlefield_baubles):
        if LAND_FETCH_DEFS[name]["fetches"] in state.library:
            state.spent += LAND_FETCH_DEFS[name]["crack_cost"]
            state.crack(name)
    state.spent += commander_cost
    state.held = [MONOLITH]  # the loop leaves it untapped
    return state.spent


class TitanSimulation(Simulation):
    """The deck's own turns, on what every deck shares."""

    def __init__(self, deck: OwnTurns):
        super().__init__(deck)
        if unplayed := {*deck.published} - {*ROCK_DEFS, *LAND_FETCH_DEFS, *AMPLIFIER_DEFS, UGIN}:
            raise deck.refusal(f"{', '.join(sorted(unplayed))}: a source that these turns do not play")
        enter_unplayed = {CAVERNS, *(fetch["fetches"] for fetch in LAND_FETCH_DEFS.values())}
        for name, land in deck.lands.items():
            if name == WORKSHOP and land.makes != "C" or name in enter_unplayed and land.gives_up:
                raise deck.refusal(f"{name}: {land} is not read: the rule at LANDS says what these turns refuse")

    def check_card_data(self, decklist: list[str], metadata: dict) -> None:
        """Each card has a mana value too: what a turn pays for it."""
        super().check_card_data(decklist, metadata)
        for name in dict.fromkeys(decklist):
            if type(metadata[name].get("cmc")) not in (int, float):
                raise ValueError(f"{name}: no mana value in the card data")

    def cards_of(self, decklist: list[str], metadata: dict, land_set: set[str]) -> TitanCards:
        return TitanCards(self.deck, metadata, land_set)

    def new_game(self, library: list[str], cards: TitanCards) -> GameState:
        return GameState(library, cards)

    def castable_sources(self, game: GameState) -> set[str]:
        return OpeningHand(game).castable()

    def land_rank(self, game: GameState, name: str) -> tuple:
        """The land drop's, ties broken by name as there. On an opening hand's
        empty battlefield a land that ranks higher once others are down
        (Scorched Ruins) is still ranked by its turn-1 score."""
        return game._land_priority(name), name

    def play(self, game: GameState, record: dict) -> None:
        # Gemstone Caverns in the opening hand: a player who is not the starting
        # player "may" begin the game with it on the battlefield with a luck
        # counter, exiling a card from the hand. The simulation always takes
        # that option. It models a four-player free-for-all Commander game, in
        # which a player is not the starting player in three seats of four:
        # probability 0.75.
        if CAVERNS in game.hand and random.random() < 0.75:  # not the starting player
            game.hand.remove(CAVERNS)
            game.battlefield_lands.append(CAVERNS)
            game.caverns_lucky = True
            # Exile the dearest nonland card, a mana card only if no other is there; of a hand of lands, the last
            non_lands = [c for c in game.hand if not game._is_land(c)]
            if non_lands:
                game.hand.remove(max(non_lands, key=lambda c: (c not in game.cards.sources, game.cards.mana_value(c))))
            else:
                game.hand.pop()

        zhulodok_turn = None
        cascade_turn = None
        cast_every_turn = True
        for t in range(1, NUM_TURNS + 1):
            game.play_turn()
            # The turn's points: the total is the highest; each milestone and
            # a castable spell is met when one point reaches it. On a turn with
            # the loop one point has any amount, and the total is what was
            # spent where that is more than the board's own highest point.
            points = game.points
            total = max(available for available, _ in points)
            if game.loop:
                total = max(total, pay_with_the_loop(game, COMMANDER_COST if zhulodok_turn is None else 0))
            record["mana_by_turn"][t].append(total)
            best = max(available for available, _ in points)

            if zhulodok_turn is None and best >= COMMANDER_COST:
                zhulodok_turn = t
            record["commander_by_turn"][t] += zhulodok_turn is not None
            if t in record["tapped_land_turns"]:
                record["tapped_land_turns"][t] += len(game.lands_entered_tapped)
            if cascade_turn is None and best >= 7:
                cascade_turn = t

            castable = any(can_cast_from_hand(game, available, hand) for available, hand in points)
            record["castable_spell_by_turn"][t] += castable
            cast_every_turn = cast_every_turn and (castable or t > 4)

        if zhulodok_turn is not None:
            record["commander_castable_turn"].append(zhulodok_turn)
        if cascade_turn is not None:
            record["cascade_ready_turns"].append(cascade_turn)
        record["curve_out_games"] += cast_every_turn


# What the exporter and the tests call on every deck's mana module (the tests
# pin the shuffle through ``random``).
ENGINE = TitanSimulation(DECK)
random = mana_engine_lib.random
build_decklist = ENGINE.build_decklist
classify_cards = ENGINE.classify_cards
commander_mulligan = ENGINE.commander_mulligan
run_simulation = ENGINE.run_simulation
_run_chunk = ENGINE.run_chunk
merge_stats = ENGINE.merge_stats

if __name__ == "__main__":
    ENGINE.main("Titan Convergence", "Zhulodok, Void Gorger")
