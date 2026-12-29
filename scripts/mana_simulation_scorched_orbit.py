#!/usr/bin/env python3
"""Mana simulation for Scorched Orbit (Hearthhull, the Worldseed, {1}{B}{R}{G}),
a black, red and green lands deck: the deck's facts, played by mana_engine_lib.

A turn casts Sol Ring, then every land search in the order the hand holds them,
then Birds of Paradise, each from the mana the ones before it leave. Hearthhull
is never cast: each of a turn's points is read as paying for its {1}{B}{R}{G}
or not, and so are the other spells in the hand.

Stand-ins and floors (each fact below is read off its card's text but for
these):
- Urza's Saga makes {C} on three turns: the one it is played on, the next, and
  its third, when it is tapped while chapter III waits to resolve ("Sacrifice
  after III."). No land can be played before that, nor any land search played
  here be cast but Harrow, the one instant among them, so the Saga is no land
  for that turn's drop, nor for its searches (Harrow: below) and Fabled Passage;
  its {C} is there for the turn's casts, all of them in that main phase. The
  search of chapter III (Sol Ring among its finds) is not read: low. Nor is a
  Construct of chapter II, which is no mana and would cost {2} and the Saga's
  tap: high on a turn that made one.
- Glacial Chasm ("When this land enters, sacrifice a land.", no mana) and Lotus
  Field ("sacrifice two lands", three mana of one color) are never played: the
  module gives up no land. So neither counts as a land for the mulligan (the
  Field: owner decision 2026-12-29) or in the kept hand; both are among the
  composition's 39. Reads low: the Field nets one mana over the two lands from
  the turn after it enters.
- Yavimaya, Cradle of Growth ("Each land is a Forest in addition to its other
  land types."): every land out makes {G} beside its own mana from the turn
  Yavimaya enters, and one that makes only {C} makes {G} alone (no cost here
  asks for {C}). Shifting Woodland sees those Forests. A search reads printed
  types.
- The fetch lands stay out: Verdant Catacombs, Wooded Foothills, Bloodstained
  Mire, Marsh Flats, Windswept Heath, Prismatic Vista, Fabled Passage and
  Riveteers Overlook, which the card sacrifices as it enters. Each makes one
  mana of {B}, {R} or {G} on every turn, any it could have found in this deck,
  and takes no land out of the library: reads high. The Passage and the
  Overlook enter tapped as the basic land they find does, the Passage untapped
  with three other lands out ("if you control four or more lands, untap that
  land"). A mulligan reads each as it is declared here; that changes no source
  it counts, since Sol Ring takes {1} and Birds of Paradise {G}, neither needs a
  land type, and each of the eight can find a land of {G}.
- For Shifting Woodland a fetch land out is the basic Forest it could have
  found (reads high: it would have found one land, not each in turn).
  Bloodstained Mire and Marsh Flats find no basic Forest and are none, though
  they could find Overgrown Tomb or, the Mire, Stomping Ground, which are
  Forests: reads low.
- Harrow ("sacrifice a land. Search your library for up to two basic land
  cards, put them onto the battlefield") is read net of the land it gives up,
  as one basic land put out untapped; the other stays in the library. Low by up
  to one mana the turn it is cast (the card can give up a land already tapped
  for it, and both basics enter untapped). High with one basic left in the
  library, when the card trades a land for a land, and when the land given up
  would be one of more colours than the basic. Low by a land once Urza's Saga
  is gone, when the card could have taken the Saga, which leaves anyway, and
  found two basics.
- A search takes the land that enters untapped, but for Farseek and Genesis
  Device, which tap it anyway; then the one of most colours that no land out
  makes, its own colours, not the {G} it would have beside Yavimaya; then of
  most colours; then the later name. What Birds of Paradise make is not
  counted. One with nothing to find stays in the hand. The library is not
  shuffled afterwards, so the card a paid mulligan put on the bottom stays
  there, unless a search finds it: direction unknown.
- The land drop has one order, whatever a land's mana would be worth that turn:
  Command Tower, then the untapped lands of three colours, of two, of one and
  of {C}; then those that enter tapped, in the same order; among equals the
  later name. Beside Yavimaya a land counts her {G}, so a Swamp goes as a land
  of two colours. Shifting Woodland and Fabled Passage go by how they would
  enter that turn. A tapped land waits for the untapped ones even on a turn
  with no use for mana: reads low.
- Birds of Paradise and the land searches count as castable spells while they
  are in the hand; Sol Ring does not: reads low.
- Undergrowth Stadium, Spire Garden and Luxury Suite always enter untapped
  ("unless you have two or more opponents"): a four-player game.
- Life is not tracked: the 2 life of Stomping Ground, Overgrown Tomb and Blood
  Crypt is always paid, so they enter untapped, and what City of Brass,
  Nurturing Peatland and the fetch lands take is not counted: reads high,
  slightly.
- One land a turn. The land drops of Exploration, Azusa, Lost but Seeking,
  Dryad of the Ilysian Grove, Icetill Explorer, The Gitrog Monster, Hearthhull
  and Spelunking are not read (floors), nor what these and others change of the
  lands: the Dryad's "every basic land type", the "Lands you control enter
  untapped" of Spelunking and Horizon Explorer.
- No other card is cast, so the mana that the rest would add is not read
  (floors): for a land that enters, Lotus Cobra's, Nissa, Resurgent Animist's
  and, for a Mountain, Koth, the Geomancer's; for a land given up, Squandered
  Resources' and Evendo Brushrazer's.
- Lands come from no other place (floors): from the graveyard with Crucible of
  Worlds, Mole Man, Moloid Master, Icetill Explorer, Life from the Loam,
  Splendid Reclamation, Aftermath Analyst, Lumra, Bellow of the Woods, Will of
  the Sultai and Titania, Protector of Argoth; off the library with Will Riker,
  First in the Field, whose two lands are sacrificed at the end of the turn,
  and Horizon Explorer's Landers; from the hand with Anticausal Vestige, whose
  permanent card may be a land; for lands given up with Scapeshift, Crop
  Rotation, Elvish Reclaimer and Genesis Device's second ability. Nor do Birds
  of Paradise come from the library with Green Sun's Zenith, or from there or
  the graveyard with Finale of Devastation.
- Nor is what cards and lands would do to the hand, to the library and to the
  mana out. Direction unknown but where said:
  - They draw, or exile cards that may be played (floors): Hearthhull, The
    Gitrog Monster, Korvold, Fae-Cursed King, Tannuk, Memorial Ensign, The One
    Ring, Spelunking, Veil of Summer, Anticausal Vestige, Evendo Brushrazer,
    Valakut Exploration, Kurkesh, Onakke Ancient, who copies the abilities of
    Hearthhull and The One Ring, and two lands: Nurturing Peatland, and
    Ziatora's Proving Ground, whose cycling is not read.
  - They search the library and shuffle it: Diabolic Intent, Gamble (which
    discards at random), Green Sun's Zenith, Finale of Devastation, Summoner's
    Pact, and the land searches above.
  - They mill: Aftermath Analyst, Lumra, Will of the Sultai, Icetill Explorer,
    Mole Man's Moloids and the dredge of Life from the Loam and Dakmor Salvage.
    Nissa and Will Riker put cards of the library on its bottom, Nissa after
    the Elf or Elemental card she puts into the hand.
  - They take lands that make mana (Zuran Orb, Sylvan Safekeeper, Squandered
    Resources, Need for Speed, Evendo Brushrazer, The Gitrog Monster, Korvold,
    Hearthhull and the searches that give up lands), Birds of Paradise
    (Diabolic Intent, Korvold, Toxic Deluge, Fraying Omnipotence, which takes
    half the hand too) or Sol Ring (Korvold). The mana these would have made
    later is counted: reads high.
  - They could be aimed at our own mana sources, a choice this module never
    makes: Beast Within at any, Force of Vigor and Tear Asunder at Sol Ring
    or Urza's Saga, Tear Asunder with its kicker, Deadly Rollick and Mayhem
    Devil at Birds of Paradise.
- What the lands do beside making one mana is not read: Strip Mine and Command
  Beacon are never sacrificed, Boseiju, Who Endures never discarded, and Field
  of the Dead's Zombies and what Shifting Woodland becomes a copy of are not
  made.
- A castable spell is read by its printed mana cost alone, {X} as 0 (Green
  Sun's Zenith, Finale of Devastation), whether or not it has a target or its
  other costs can be paid (Diabolic Intent's creature, Crop Rotation's land):
  reads high. A cost with another way to be paid is read as printed (the warp
  of Bygone Colossus and Anticausal Vestige; Deadly Rollick and Deflecting
  Swat, free beside a commander), and a spell of {0} (Zuran Orb, Summoner's
  Pact) is not counted as one: reads low. Force of Vigor is free only on
  another player's turn, and no such turn is read.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mana_engine_lib
from mana_engine_lib import (
    Creature, Goes, Land, LandSearch, ManaDeck, ManaEngine, MissingColours, NeedsLand, NeedsOtherLands, NeverPlayed,
    Rock, Rules, Tapped)

# Nature's Lore and Three Visits.
ANY_FOREST = LandSearch("Forest", (Goes.BATTLEFIELD,), choice=MissingColours(untapped=True, by_name=True))

DECK = ManaDeck(
    deck_id="scorched-orbit",
    colours="WUBRG",
    commander_cost="{1}{B}{R}{G}",
    rules=Rules(searches_a_turn=None, searches_are_spells=True),
    # Each land has the engine's own place in the land drop, but for Command
    # Tower, which goes before any other.
    lands={
        "Swamp": Land("B", 0, types="Basic Swamp"),
        "Mountain": Land("R", 0, types="Basic Mountain"),
        "Forest": Land("G", 0, types="Basic Forest"),
        "Stomping Ground": Land("RG", 0, types="Mountain Forest"),
        "Overgrown Tomb": Land("BG", 0, types="Swamp Forest"),
        "Blood Crypt": Land("BR", 0, types="Swamp Mountain"),
        "Ziatora's Proving Ground": Land("BRG", 0, Tapped(), "Swamp Mountain Forest"),
        "Undergrowth Stadium": Land("BG", 0),
        "Spire Garden": Land("RG", 0),
        "Luxury Suite": Land("BR", 0),
        "Nurturing Peatland": Land("BG", 0),
        "Command Tower": Land("BRG", 3),
        "City of Brass": Land("BRG", 0),
        # The fetch lands, kept: a Forest for Shifting Woodland where they find
        # a basic one. No rule here asks for the other types they could find.
        "Verdant Catacombs": Land("BRG", 0, stands_as="Forest"),
        "Wooded Foothills": Land("BRG", 0, stands_as="Forest"),
        "Windswept Heath": Land("BRG", 0, stands_as="Forest"),
        "Prismatic Vista": Land("BRG", 0, stands_as="Forest"),
        "Fabled Passage": Land("BRG", 0, NeedsOtherLands(3), stands_as="Forest"),
        "Riveteers Overlook": Land("BRG", 0, Tapped(), stands_as="Forest"),
        "Bloodstained Mire": Land("BRG", 0),
        "Marsh Flats": Land("BRG", 0),
        "Yavimaya, Cradle of Growth": Land("G", 0, grants=("Forest", "G")),
        "Shifting Woodland": Land("G", 0, NeedsLand("Forest")),
        "Boseiju, Who Endures": Land("G", 0),
        "Bojuka Bog": Land("B", 0, Tapped()),
        "Dakmor Salvage": Land("B", 0, Tapped()),
        "Field of the Dead": Land("C", 0, Tapped()),
        "Strip Mine": Land("C", 0),
        "Command Beacon": Land("C", 0),
        "Urza's Saga": Land("C", 0, types="Urza's Saga", turns=3),
        "Glacial Chasm": NeverPlayed(),
        "Lotus Field": NeverPlayed(),
    },
    rocks={"Sol Ring": Rock("{1}", "C C")},
    searches={
        "Nature's Lore": ANY_FOREST,
        "Three Visits": ANY_FOREST,
        "Farseek": LandSearch("Swamp Mountain", (Goes.TAPPED,), choice=MissingColours(by_name=True)),
        "Genesis Device": LandSearch("Basic", (Goes.TAPPED,), choice=MissingColours(by_name=True)),
        "Harrow": LandSearch("Basic", (Goes.BATTLEFIELD,), choice=MissingColours(by_name=True)),
    },
    creatures={"Birds of Paradise": Creature("BRG")},
    searches_as_held=True,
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
    ENGINE.main("Scorched Orbit", "Hearthhull, the Worldseed")
