#!/usr/bin/env python3
"""Mana simulation for Perpetual Bloom (Kwia Vigorbloom, {3}{G}{W}{W}), a
green and white life-gain deck: the deck's facts, played by mana_engine_lib.
Its record reports all five colours: {U}, {B} and {R} are never there, since
what makes any colour is read as {G} or {W}, the colours the deck pays with.
Life gain and the combo lines are the goldfish's, in
export_simulation_results.py.

A turn casts Sol Ring, Arcane Signet, Three Visits, Utopia Sprawl and then the
mana creatures by mana value (Birds of Paradise, Avacyn's Pilgrim, Delighted
Halfling, Llanowar Elves, Elvish Mystic, Fyndhorn Elves; Jadzia Dax, Living
Legacy, Bloom Tender; Somberwald Sage, Faeburrow Elder, Transdimensional
Bovine), in this order, each from the mana the ones before it leave. Kwia is
never cast: each of a turn's points is read as paying for her or not, and so
are the other spells in the hand.

Stand-ins and floors (each fact below is read off its card's text but for
these):
- A fetch land is cracked as it is played, never kept: for a land that enters
  untapped, of those the one of more colours that no land out makes, then one
  that costs no life. It finds what the deck has of its types: no Swamp (Verdant
  Catacombs) and no Island (Flooded Strand).
- Wooded Bastion ("{G/W}, {T}: Add {G}{G}, {G}{W}, or {W}{W}.") is one free
  mana of either colour. Reads high where the other lands do not pay for the
  ability (alone it makes {C}); low where one mana, turned into two, would be
  of the colours a cost needs.
- Plaza of Heroes and Delighted Halfling make {C}, and {G} or {W} for a
  legendary spell alone, Kwia among them. The colour figures count that
  colour: reads high. The land drop, a paid mulligan, the fetch lands and Three
  Visits read the Plaza as a land of no colour (``placed_as_colourless``): it
  goes after every untapped land of a colour, but for Witch Enchanter //
  Witch-Blessed Meadow (below) once a land out makes {W}. Reads low where its
  colour is the one a legendary spell needs: from Plaza, Forest and Liliana the
  Faultless ({W}, the deck's one legendary one-drop) turn 1 plays the Forest
  and has no castable spell. The Plaza's "{T}: Add one mana of any color among
  legendary permanents you control" is not read: beside Jadzia, the one
  legendary permanent of a colour played (Boseiju and Eiganjo, legendary lands,
  have none), it would make {G} for any spell. Reads low.
- Somberwald Sage's mana pays for creature spells alone, Kwia too; the turn's
  total and its colours count it in full: reads high.
- The Bovine's mana, and the Sage's, is each all of one colour, chosen when a
  symbol first needs it, not looking ahead: from a Forest, a Plains and the
  Bovine, {1}{G} takes the two lands' and {G}{W} is then not payable (the
  Forest and one green mana of the Bovine's would pay the first, the Plains and
  the other the second). Reads low.
- Utopia Sprawl's colour, a choice as it enters, is always {W}: reads low where
  a cost lacks {G}. It goes on a land that is a Forest, and adds
  nothing on the turn it is cast: reads low, by one mana where that land did
  not pay for it. With no such land out it stays in the hand and is no castable
  spell. A mulligan counts it as a mana source where the hand can cast it:
  Forest and Sprawl are kept (owner decision 2026-12-29).
- Hushwood Verge and Gathering Place are read once a turn, before its first
  card is cast: a Forest or a Plains that Three Visits puts out later that turn
  gives neither its other mana. Reads low.
- Three Visits takes the land that the land drop, below, would play first:
  Temple Garden whenever the library holds it. Neither it nor a fetch land
  shuffles the library: the other cards keep their order, and one that a paid
  mulligan put on the bottom stays there, or is the land found. Which way that
  reads is unknown.
- Witch Enchanter // Witch-Blessed Meadow and Bala Ged Recovery // Bala Ged
  Sanctuary are mana sources for a mulligan, not among its five lands, and lands
  for the land drop, each after a real land that does as much that turn; in the
  hand they are castable spells.
- The land drop has one order (``mana_engine_lib.LandPlace``), whatever colour
  or untapped mana the turn needs: a land that would enter untapped before one
  that would not; then the one of more colours that no land out makes, of more
  colours, of more kinds of mana with {C}, and the later name. So Razorverge
  Thicket can wait and then enter tapped: reads low.
- Bountiful Promenade is always untapped: four players, so three opponents.
- Life is not tracked: Temple Garden's 2 life and the Meadow's 3 are always
  paid, so they enter untapped, and what Horizon Canopy, Mana Confluence,
  Brushland and the fetch lands take is not counted. Reads high, slightly.
  Brushland's {C} pays for nothing: no cost here asks for {C}.
- Bloom Tender and Faeburrow Elder count the colours of the mana creatures out
  as the turn starts, and of no other permanent: the Tender makes {G}, and {W}
  too only beside the Elder. Soul Warden and the other white permanents are not
  played, and an Elder cast this turn is not counted: reads low.
- Jadzia Dax's counters are her own ability's alone: one more {G} each turn.
  Reads low beside what gives her others.
- Kwia is not cast, so her Lotus tokens ("Add three mana of any one color") are
  not made. Reads low.
- No other card is cast, so what the rest would add is not read (floors):
  Prosperous Innkeeper's Treasure, and one more each time Emiel the Blessed
  returns the Innkeeper; the {G}{G} of The Great Henge; the {2} that Radagast
  of Rhosgobel takes off the first creature spell each turn, Kwia among them; a
  mana creature that Green Sun's Zenith, Finale of Devastation (in the library
  or the graveyard), Eladamri's Call or Ranger-Captain of Eos finds, or the
  rock or the Utopia Sprawl that Enlightened Tutor puts on top; and the cards
  drawn by Bloombrute, Dawn of Hope, Exemplar of Light, The Gaffer, The Great
  Henge, Haliya, Guided by Light, Horizon Canopy (sacrificed), Kutzil, Malamet
  Exemplar, Mikey & Leo, Chaos & Order, Sylvan Library, Vigorbloom Charm and
  Well of Lost Dreams.
- Nor are the cards that touch the library, the graveyard or the battlefield
  otherwise. Enlightened Confidant's surveil 1, the cards Sylvan Library puts
  back and the shuffles of those searches: which way is unknown. The
  Confidant's card put into the hand, a land among them: reads low. Green Sun's
  Zenith shuffled into the library, one card more there that is no mana card:
  reads high, slightly. Bala Ged Recovery (returns a card from the graveyard,
  Three Visits among them), Case of the Uneaten Feast (creature cards cast from
  it) and Path to Exile aimed at a creature of ours (a basic land, tapped):
  reads low. Teferi's Protection and Clever Concealment phase permanents out
  until our next turn: nothing.
- What would take mana cards of ours is not read: reads high. Swords to
  Plowshares, the damage of Walking Ballista and Aetherflux Reservoir and the
  fight of Vigorbloom Charm, at a mana creature; Generous Gift, at any mana
  card; Aura Shards, at Sol Ring, Arcane Signet or Utopia Sprawl. Nor is a mana
  creature that Emiel the Blessed exiles and returns on our turn: one with {T}
  makes no mana that turn if it had not yet (reads high); Jadzia has none and,
  returned before our first main phase, still adds mana in it, but she loses
  the counters she had: reads high where she returns with fewer than she had
  (Emiel's other ability may put one on her as she enters, for {G/W}).
- What the lands do beside making mana is not read: Boseiju's and Eiganjo's
  channel, and the abilities of Castle Ardenvale, Gavony Township, Plaza of
  Heroes and Winding Canyons, whose costs are mana the rest of the turn would
  not have.
- A castable spell is read by its printed mana cost, {X} as 0, whether or not
  it has a target: reads high, Walking Ballista ({X}{X}) with no mana at all. A
  cost that something lowers is read as printed (The Great Henge; Clever
  Concealment's convoke; Haliya's warp, {W}; what Radagast takes off): reads
  low.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mana_engine_lib
from mana_engine_lib import (
    AtMostOtherLands, Creature, CreatureColours, EnteredOrLand, Fetch, Goes, Land, LandAura, LandSearch, ManaDeck,
    ManaEngine, NeedsLand, NeedsOtherLands, OnlyFor, Rock, Tapped)

ANY_COLOUR_FOR_A_LEGEND = OnlyFor("GW", "Legendary")

DECK = ManaDeck(
    deck_id="perpetual-bloom",
    commander="Kwia Vigorbloom",
    colours="WUBRG",
    commander_cost="{3}{G}{W}{W}",
    lands={
        "Forest": Land("G", types="Basic Forest"),
        "Plains": Land("W", types="Basic Plains"),
        "Temple Garden": Land("GW", types="Forest Plains", pays_life=True),
        "Canopy Vista": Land("GW", NeedsLand("Basic", 2), "Forest Plains"),
        "Razorverge Thicket": Land("GW", AtMostOtherLands(2)),
        "Overgrown Farmland": Land("GW", NeedsOtherLands(2)),
        "Sunpetal Grove": Land("GW", NeedsLand("Forest Plains")),
        "Brushland": Land("GWC"),
        "Horizon Canopy": Land("GW"),
        "Bountiful Promenade": Land("GW"),
        "Wooded Bastion": Land("GWC"),
        "Command Tower": Land("GW"),
        "Mana Confluence": Land("GW"),
        "Forbidden Orchard": Land("GW"),
        "Plaza of Heroes": Land("C", only_for=ANY_COLOUR_FOR_A_LEGEND, placed_as_colourless=True),
        # An Island or a Swamp that two of them could find: the deck has none.
        "Windswept Heath": Fetch("Forest Plains"),
        "Prismatic Vista": Fetch("Basic"),
        "Verdant Catacombs": Fetch("Forest"),
        "Flooded Strand": Fetch("Plains"),
        "Hushwood Verge": Land("G", richer=("GW", NeedsLand("Forest Plains"))),
        "Gathering Place": Land("C", richer=("GW", EnteredOrLand("Basic"))),
        "Boseiju, Who Endures": Land("G"),
        "Eiganjo, Seat of the Empire": Land("W"),
        "Castle Ardenvale": Land("W", NeedsLand("Plains")),
        "Winding Canyons": Land("C"),
        "Gavony Township": Land("C"),
        "Witch Enchanter // Witch-Blessed Meadow": Land("W", pays_life=True),
        "Bala Ged Recovery // Bala Ged Sanctuary": Land("G", Tapped()),
    },
    rocks={
        "Sol Ring": Rock("{1}", "C C"),
        "Arcane Signet": Rock("{2}", "GW"),
    },
    searches={
        "Three Visits": LandSearch("Forest", (Goes.BATTLEFIELD,)),
    },
    creatures={
        "Utopia Sprawl": LandAura("W", enchants="Forest"),
        "Birds of Paradise": Creature("GW"),
        "Avacyn's Pilgrim": Creature("W"),
        "Delighted Halfling": Creature("C", only_for=ANY_COLOUR_FOR_A_LEGEND),
        "Llanowar Elves": Creature("G"),
        "Elvish Mystic": Creature("G"),
        "Fyndhorn Elves": Creature("G"),
        "Jadzia Dax, Living Legacy": Creature("G", grows=True),
        "Bloom Tender": CreatureColours(),
        "Somberwald Sage": Creature("GW GW GW", one_colour=True, spent_on="Creature"),
        "Faeburrow Elder": CreatureColours(),
        "Transdimensional Bovine": Creature("GW GW", one_colour=True),
    },
    cast_order=("Sol Ring", "Arcane Signet", "Three Visits", "Utopia Sprawl", "Birds of Paradise", "Avacyn's Pilgrim",
                "Delighted Halfling", "Llanowar Elves", "Elvish Mystic", "Fyndhorn Elves", "Jadzia Dax, Living Legacy",
                "Bloom Tender", "Somberwald Sage", "Faeburrow Elder", "Transdimensional Bovine"),
)

# What the exporter and the tests call on every deck's mana module (the tests
# pin the shuffle through ``random``).
ENGINE = ManaEngine(DECK)
NUM_TURNS = mana_engine_lib.NUM_TURNS
random = mana_engine_lib.random
ROCK_DEFS = ENGINE.rock_defs
parse_mana_cost = ENGINE.parse_mana_cost
build_decklist = ENGINE.build_decklist
classify_cards = ENGINE.classify_cards
commander_mulligan = ENGINE.commander_mulligan
run_simulation = ENGINE.run_simulation
_run_chunk = ENGINE.run_chunk
merge_stats = ENGINE.merge_stats

if __name__ == "__main__":
    ENGINE.main("Perpetual Bloom", "Kwia Vigorbloom")
