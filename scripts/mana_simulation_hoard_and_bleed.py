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
- While Shadowblood Ridge, with no other mana to pay for its ability, and
  Reflecting Pool, with no other land out, would make nothing, the land drop
  ranks each with the lands that enter tapped (owner decision 2026-12-30), and
  among them by the usual terms: each makes no colour, so after a land that
  brings one, the Ridge before the Pool by name, and both before a fetch land
  with nothing to find.
- The Mycosynth Gardens never becomes a copy of an artifact of ours. Reads low.
- The Gardens, whose colour takes a mana of another card, go after the untapped
  lands that make a colour for nothing (owner decision 2026-12-30,
  ``placed_as_colourless``): Swamp, then a Mountain before the Gardens, {B}{R}
  on turn 2. Beside a mana that pays they go before the lands of {C} alone, and
  before Fell Mire once a land out makes {B}. Reads low where only they would
  bring a colour: a second Swamp goes down before them. A land drop and a fetch
  land still look for the colour that the Gardens out could make. No fetch land
  finds them, and a paid mulligan ranks them as a land of {C}, since it ranks
  beside no other land.
- Spire of Industry's colours are read as the turn's cards begin to be cast.
  Reads low: a rock cast that turn opens them from the next turn; Lotus
  Petal, used up, never does; nor do the artifacts that are never cast here
  (Skullclamp, Lightning Greaves, Oni-Cult Anvil, Wishclaw Talisman, Academy
  Manufactor, Ashnod's Altar, Krark-Clan Ironworks, Bolas's Citadel, Mycosynth
  Lattice) or a token that is one, a Treasure too.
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
- The {C} that Sulfurous Springs and the Talisman can make instead pays for
  nothing: no cost here asks for {C}.
- A fetch land is cracked as it is played, never kept: for a land that enters
  untapped, of those the one of the most colours that no land out makes, then
  one that costs no life. So with neither colour out Bloodstained Mire takes
  Blood Crypt before a basic land, and with one of them out a basic land of the
  other before the Crypt. The library is not shuffled afterwards, so what is
  drawn next is what would have been: which way that reads is not known.
- Fell the Profane (Fell Mire) and Malakir Rebirth (Malakir Mire) are lands for
  the land drop, each after a real land that does as much that turn
  (``mana_engine_lib.LandPlace``), and count as castable spells too while they
  are in the hand. Neither is held back as a spell. A mulligan counts them as
  mana sources and not among its five lands, and a paid one bottoms every real
  land before them.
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
    OPPONENTS_CONTROL_EIGHT_LANDS, AtMostOtherLands, Conversion, Copies, Fetch, Land, ManaDeck, ManaEngine,
    NeedsArtifact, NeedsLand, NeedsOtherLands, Rock, Tapped)

DECK = ManaDeck(
    deck_id="hoard-and-bleed",
    colours="BR",
    commander_cost="{3}{B}{R}",
    lands={
        "Swamp": Land("B", types="Basic Swamp"),
        "Mountain": Land("R", types="Basic Mountain"),
        "Blood Crypt": Land("BR", types="Swamp Mountain", pays_life=True),
        "Smoldering Marsh": Land("BR", NeedsLand("Basic", 2), "Swamp Mountain"),
        "Turbulent Crater": Land("BR", OPPONENTS_CONTROL_EIGHT_LANDS, "Swamp Mountain"),
        "Dragonskull Summit": Land("BR", NeedsLand("Swamp Mountain")),
        "Haunted Ridge": Land("BR", NeedsOtherLands(2)),
        "Blackcleave Cliffs": Land("BR", AtMostOtherLands(2)),
        "Luxury Suite": Land("BR"),
        "Command Tower": Land("BR"),
        "Exotic Orchard": Land("BR"),
        "City of Brass": Land("BR"),
        "Mana Confluence": Land("BR"),
        "Sulfurous Springs": Land("BRC"),
        "Mount Doom": Land("BR"),
        "Vault of Whispers": Land("B"),
        "Great Furnace": Land("R"),
        "Bojuka Bog": Land("B", Tapped()),
        "Mines of Moria": Land("R", Tapped()),
        "Spire of Industry": Land("C", richer=("BR", NeedsArtifact())),
        "Shadowblood Ridge": Land("", converts=Conversion("{1}", "B R")),
        "Reflecting Pool": Land(Copies()),
        "The Mycosynth Gardens": Land(
            "C", types="Sphere", converts=Conversion("{1}", "BR"), placed_as_colourless=True),
        "Treasure Vault": Land("C"),
        "High Market": Land("C"),
        "Dragon-Cursed Halls": Land("C"),
        "Volatile Fault": Land("C", types="Cave"),
        "Fell the Profane": Land("B", pays_life=True),
        "Malakir Rebirth": Land("B", Tapped()),
        "Bloodstained Mire": Fetch("Swamp Mountain"),
        "Prismatic Vista": Fetch("Basic"),
        "Fabled Passage": Fetch("Basic", untapped_from=4),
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
