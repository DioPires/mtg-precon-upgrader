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
- Windswept Heath, Verdant Catacombs, Flooded Strand and Prismatic Vista are
  never cracked: each is an untapped land of {G} or {W}, what the lands it can
  find make between them (a Forest or a Plains, and for all but Prismatic Vista
  Temple Garden or Canopy Vista too). It stands, for every land that asks and
  for Utopia Sprawl, as each basic land it could find, one or the other as the
  turn needs. Reads high. It reads low where Temple Garden or Canopy Vista
  would give the other type: Verdant Catacombs, a Forest here, would be a Plains
  too for Castle Ardenvale, and Flooded Strand, a Plains here, a Forest too for
  Utopia Sprawl. It takes no land from the library, so a draw finds one a little
  more often: reads high; and Three Visits can still find it. A mulligan reads
  each as it is declared here, not as the card. High: Prismatic Vista, which
  finds one basic land, pays for Llanowar Elves and Elvish Mystic with {G} and
  then for Faeburrow Elder's {W}; 6 of 100,000 opening hands count a source
  that the card would not cast, and none is kept for it. Low: Flooded Strand, a
  Plains alone, is no land for Utopia Sprawl, where the card finds Temple
  Garden; 287 of 100,000 leave out a source that the card would cast, and 23
  go back that the card would keep.
- Wooded Bastion ("{G/W}, {T}: Add {G}{G}, {G}{W}, or {W}{W}.") is one free
  mana of either colour. Reads high where the other lands do not pay for the
  ability (alone it makes {C}); low where one mana, turned into two, would be
  of the colours a cost needs.
- Plaza of Heroes and Delighted Halfling make {C}, and {G} or {W} for a
  legendary spell alone, Kwia among them. The colour figures count that
  colour: reads high; so do the colours Three Visits asks of the lands, which
  changes no choice between this deck's Forest cards. The Plaza's place in the
  land drop, and among the lands a paid mulligan puts on the bottom, is that of
  a land of {C}: after every untapped land of a colour but the Meadow of
  Witch Enchanter // Witch-Blessed Meadow (below). Reads low where its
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
  a cost lacks {G}. It goes on a land that is, or stands as, a Forest, and adds
  nothing on the turn it is cast: reads low, by one mana where that land did
  not pay for it. With no such land out it stays in the hand and counts there
  as a castable spell, which it is not: reads high. A mulligan counts it as a
  mana source where the hand can cast it: Forest and Sprawl are kept (owner
  decision 2026-12-29).
- Hushwood Verge and Gathering Place are read once a turn, before its first
  card is cast: a Forest or a Plains that Three Visits puts out later that turn
  gives neither its other mana. Reads low.
- Three Visits takes a land that would enter untapped before one that would
  not, then the one of more colours that no land out makes, then the one of
  more colours, then the later by name: Temple Garden whenever the library
  holds it. It does not shuffle the library: the other cards keep their order,
  and one that a paid mulligan put on the bottom stays there, or is the land
  found. Which way that reads is unknown.
- Witch Enchanter // Witch-Blessed Meadow and Bala Ged Recovery // Bala Ged
  Sanctuary are mana sources for a mulligan, not among its five lands, and,
  with no other land in the hand, lands for the land drop, the Meadow first; in
  the hand they are castable spells, and the composition counts them among the
  spells. The Meadow pays its 3 life, and
  enters untapped, while five or fewer other lands are out, and enters tapped
  as a later land: reads low.
- The land drop has one order for the other lands, whatever colour or untapped
  mana the turn needs: a land that would enter untapped before one that would
  not; then one of both colours, Command Tower first among those, one of one
  colour, one of {C}; among equals the later name. So Razorverge Thicket can
  wait and then enter tapped: reads low.
- Bountiful Promenade is always untapped: four players, so three opponents.
- Life is not tracked: Temple Garden's 2 life is always paid, and what the
  Meadow, Horizon Canopy, Mana Confluence, Brushland and the fetch lands take
  is not counted. Reads high, slightly. Brushland's {C} is not read: no cost
  here asks for {C}.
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
  low. Sol Ring and Arcane Signet count for no castable spell: reads low.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mana_engine_lib
from mana_engine_lib import (
    AtMostOtherLands, Category, Creature, CreatureColours, EnteredOrLand, Goes, Land, LandAura, LandSearch, ManaDeck,
    ManaEngine, MissingColours, NeedsLand, NeedsOtherLands, OnlyFor, Rock, Rules, Tapped)

ANY_COLOUR_FOR_A_LEGEND = OnlyFor("GW", "Legendary", counted=True)

DECK = ManaDeck(
    deck_id="perpetual-bloom",
    commander="Kwia Vigorbloom",
    colours="WUBRG",
    commander_cost="{3}{G}{W}{W}",
    rules=Rules(searches_a_turn=None, searches_are_spells=True),
    # Each land has the engine's own place in the land drop, but for Command
    # Tower, before the others of both colours, Plaza of Heroes, whose counted
    # colours its rank takes off (a place of {C}), and the two spell // land
    # cards, after every other land.
    lands={
        "Forest": Land("G", 0, types="Basic Forest"),
        "Plains": Land("W", 0, types="Basic Plains"),
        "Temple Garden": Land("GW", 0, types="Forest Plains"),
        "Canopy Vista": Land("GW", 0, NeedsLand("Basic", 2), "Forest Plains"),
        "Razorverge Thicket": Land("GW", 0, AtMostOtherLands(2)),
        "Overgrown Farmland": Land("GW", 0, NeedsOtherLands(2)),
        "Sunpetal Grove": Land("GW", 0, NeedsLand("Forest Plains")),
        "Brushland": Land("GW", 0),
        "Horizon Canopy": Land("GW", 0),
        "Bountiful Promenade": Land("GW", 0),
        "Wooded Bastion": Land("GW", 0),
        "Command Tower": Land("GW", 3),
        "Mana Confluence": Land("GW", 0),
        "Forbidden Orchard": Land("GW", 0),
        "Plaza of Heroes": Land("C", -4, only_for=ANY_COLOUR_FOR_A_LEGEND),
        "Windswept Heath": Land("GW", 0, stands_as="Basic Forest Plains"),
        "Prismatic Vista": Land("GW", 0, stands_as="Basic Forest Plains"),
        "Verdant Catacombs": Land("GW", 0, stands_as="Basic Forest"),
        "Flooded Strand": Land("GW", 0, stands_as="Basic Plains"),
        "Hushwood Verge": Land("G", 0, richer=("GW", NeedsLand("Forest Plains"))),
        "Gathering Place": Land("C", 0, richer=("GW", EnteredOrLand("Basic"))),
        "Boseiju, Who Endures": Land("G", 0),
        "Eiganjo, Seat of the Empire": Land("W", 0),
        "Castle Ardenvale": Land("W", 0, NeedsLand("Plains")),
        "Winding Canyons": Land("C", 0),
        "Gavony Township": Land("C", 0),
        "Witch Enchanter // Witch-Blessed Meadow": Land(
            "W", -13, AtMostOtherLands(5), castable=True, published=Category.SPELLS),
        "Bala Ged Recovery // Bala Ged Sanctuary": Land("G", -14, Tapped(), castable=True, published=Category.SPELLS),
    },
    rocks={
        "Sol Ring": Rock("{1}", "C C"),
        "Arcane Signet": Rock("{2}", "GW"),
    },
    searches={
        "Three Visits": LandSearch("Forest", (Goes.BATTLEFIELD,), MissingColours(untapped=True, by_name=True)),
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
