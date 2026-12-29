#!/usr/bin/env python3
"""Mana simulation for Hoard and Bleed (Smaug, Wicked Worm, {3}{B}{R}), a
black-red Treasure deck: the deck's facts, played by mana_engine_lib.

A turn casts the rocks in the order written, each when the mana is there.
Smaug and the other spells in the hand are read as payable or not, and never
cast. No Treasure makes mana here, Smaug's own included (he makes one, tapped,
for each artifact the opponents control): every figure is what the lands and
the rocks pay for.

Stand-ins and floors (each fact below is read off its card's text but for
these):
- Shadowblood Ridge makes one mana of {B} or {R} for nothing while another
  land or a rock, out and untapped as the turn's cards begin to be cast, makes
  a mana, {C} too, and nothing otherwise (the card: {1} paid in, {B}{R} out).
  Reads high: beside a Swamp it pays {B}{B}. Reads low: beside a {C} it does
  not pay {B}{R}, and a mana that comes later in the turn, a Lotus Petal's or
  a rock's, does not open it.
- The Mycosynth Gardens makes {C} alone. Reads low: its mana of any colour for
  {1}, and its turning into a copy of an artifact of ours. Reflecting Pool
  copies those colours all the same, as the card says.
- Spire of Industry's colours are read as the turn's cards begin to be cast.
  Reads low: a rock cast that turn opens them from the next turn; Lotus
  Petal, used up, never does; nor do the artifacts that are never cast here
  (Skullclamp, Lightning Greaves, Oni-Cult Anvil, Wishclaw Talisman, Academy
  Manufactor, Ashnod's Altar, Krark-Clan Ironworks, Bolas's Citadel, Mycosynth
  Lattice) or a token that is one, a Treasure too.
- Shadowblood Ridge and Spire of Industry are placed in the land drop as lands
  of both colours, also while they make nothing or {C} alone: before a Swamp
  that would make its mana, or open the Ridge, that turn. The fetch lands
  count them as such, and The Mycosynth Gardens as a land of no colour.
- Mines of Moria always enters tapped: no legendary creature is read (Smaug;
  Braids, Arisen Nightmare; Sheoldred, the Apocalypse; The
  Sackville-Bagginses). Reads low.
- Turbulent Crater enters untapped with three other lands out (the card: with
  eight or more lands among the opponents, whom three land drops each give
  nine). Reads low when they have eight by our third turn, or when we miss a
  land drop; high when they miss theirs. Luxury Suite enters untapped
  (three opponents). Exotic Orchard and Fellwar Stone make {B} or {R} whatever
  the opponents' lands: reads high.
- Life is not tracked: the 2 life of Blood Crypt and the 3 of Fell Mire are
  always paid, so they enter untapped, and what City of Brass, Mana
  Confluence, Sulfurous Springs, Mount Doom, Spire of Industry, Bloodstained
  Mire, Prismatic Vista and the Talisman take is not counted: reads high.
- The {C} that Sulfurous Springs and the Talisman can make instead is not
  read: no cost here asks for {C}.
- A fetch land is cracked as it is played: Bloodstained Mire for Blood Crypt
  with two lands or fewer out; else each for a basic Swamp while the lands
  that make {B} are no more than those that make {R}, a basic Mountain
  otherwise; else, a kept reading, for the land it can find nearest to the
  library's bottom. The library is not shuffled afterwards, so what is drawn
  next is what would have been: which way that and the kept find read is not
  known.
- Fell the Profane (Fell Mire) and Malakir Rebirth (Malakir Mire) are played
  as lands, after every other land, and count as castable spells too while
  they are in the hand. Neither is held back as a spell. A mulligan counts
  them as mana sources and not among its five lands, and a paid one bottoms
  them before any other land.
- Lotus Petal is used up on the turn it is drawn; held for a later turn it
  would be worth more. Reads low on later turns. A mulligan counts it as a mana
  source, though it pays once (owner decision 2026-12-29): reads high.
- No other card is cast, so what the rest would add is not read (floors),
  among it: every Treasure, and the second mana Goldspan Dragon gives each;
  the mana of Ashnod's Altar, Krark-Clan Ironworks and Crime Novelist;
  Mycosynth Lattice, with which any mana pays for any colour; the card (for 1
  life) that Smaug draws for each spell a Treasure's mana helps pay for; and
  the cards that others draw, find or let us play.
- What the lands do beside making mana is not read (floors): the Treasures of
  Mines of Moria, Treasure Vault, Volatile Fault and Dragon-Cursed Halls, and
  the abilities of Mount Doom, High Market and Bojuka Bog.
- A castable spell is read by its printed mana cost alone, {X} as 0, whether
  or not it has a target or its other cost can be paid (a card discarded: Big
  Score, Unexpected Windfall; a permanent sacrificed: Deadly Dispute,
  Diabolic Intent): reads high. The X life Toxic Deluge asks for is 0 too, so
  it is always castable for its mana. The free casts of Deadly Rollick and
  Deflecting Swat, Weftstalker Ardent's warp for {R} and what Blasphemous Act
  costs less for the creatures out are not read: reads low. (Vandalblast's
  overload costs more than the spell.)
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import mana_engine_lib
from mana_engine_lib import (
    AtMostOtherLands, Copies, Fetch, Land, ManaDeck, ManaEngine, NeedsArtifact, NeedsLand, NeedsOtherLands,
    NeedsOtherMana, Rock, Rules, ScarcestColour, Tapped)

DECK = ManaDeck(
    deck_id="hoard-and-bleed",
    colours="BR",
    commander_cost="{3}{B}{R}",
    rules=Rules(searches_a_turn=1, searches_are_spells=False),   # no search: neither says anything
    lands={
        "Swamp": Land("B", 0, types="Basic Swamp"),
        "Mountain": Land("R", 0, types="Basic Mountain"),
        "Blood Crypt": Land("BR", 0, types="Swamp Mountain"),
        "Smoldering Marsh": Land("BR", 0, NeedsLand("Basic", 2), "Swamp Mountain"),
        "Turbulent Crater": Land("BR", 0, NeedsOtherLands(3), "Swamp Mountain"),
        "Dragonskull Summit": Land("BR", 0, NeedsLand("Swamp Mountain")),
        "Haunted Ridge": Land("BR", 0, NeedsOtherLands(2)),
        "Blackcleave Cliffs": Land("BR", 0, AtMostOtherLands(2)),
        "Luxury Suite": Land("BR", 0),
        "Command Tower": Land("BR", 0),
        "Exotic Orchard": Land("BR", 0),
        "City of Brass": Land("BR", 0),
        "Mana Confluence": Land("BR", 0),
        "Sulfurous Springs": Land("BR", 0),
        "Mount Doom": Land("BR", 0),
        "Vault of Whispers": Land("B", 0),
        "Great Furnace": Land("R", 0),
        "Bojuka Bog": Land("B", 0, Tapped()),
        "Mines of Moria": Land("R", 0, Tapped()),
        "Spire of Industry": Land("C", 0, richer=("BR", NeedsArtifact()), placed_as="BR"),
        "Shadowblood Ridge": Land("", 0, richer=("BR", NeedsOtherMana("BR C")), placed_as="BR"),
        "Reflecting Pool": Land(Copies(), 0),
        "The Mycosynth Gardens": Land("C", 0, types="Sphere", could="BR"),
        "Treasure Vault": Land("C", 0),
        "High Market": Land("C", 0),
        "Dragon-Cursed Halls": Land("C", 0),
        "Volatile Fault": Land("C", 0, types="Cave"),
        # Played after every other land, Fell Mire before Malakir Mire.
        "Fell the Profane": Land("B", -11, castable=True),
        "Malakir Rebirth": Land("B", -2, Tapped(), castable=True),
        # Played before every other land.
        "Bloodstained Mire": Fetch("Swamp Mountain", 10, choice=ScarcestColour(early=("Blood Crypt",))),
        "Prismatic Vista": Fetch("Basic", 10, choice=ScarcestColour(early=())),
        "Fabled Passage": Fetch("Basic", 10, untapped_from=4, choice=ScarcestColour(early=())),
    },
    rocks={
        "Lotus Petal": Rock("{0}", "BR", once=True),
        "Sol Ring": Rock("{1}", "C C"),
        "Arcane Signet": Rock("{2}", "BR"),
        "Talisman of Indulgence": Rock("{2}", "BR"),
        "Fellwar Stone": Rock("{2}", "BR"),
    },
    searches={},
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
    ENGINE.main("Hoard and Bleed", "Smaug, Wicked Worm")
