#!/usr/bin/env python3
"""Mana simulation for Tidal Legion (Namor the Sub-Mariner, {1}{U}{U}), a
mono-blue Merfolk-token deck: the deck's facts, played by mana_engine_lib.

A turn casts, each when the mana is there, the rocks, then Namor, then the
payoffs, five permanents that make more of the deck's spells and Merfolk.
"Engine ready" is a turn that ends with two or more payoffs cast.

Stand-ins and floors (each fact below is read off its card's text but for
these):
- Namor is cast on the first turn that pays for him out of what the rocks,
  cast first, leave and make, and stays. His tokens are not read here (the
  goldfish counts them).
- The five payoffs are cast as soon as the mana is there, in the order they
  came to the hand. What they do is not read.
- Rivendell enters untapped beside Namor alone (the card: beside any legendary
  creature; Svyelun and Kopala are never cast): reads low. The turn's land is
  played before he is cast.
- Sink into Stupor // Soporific Springs is played as its land only, the last
  land drop made and the first land a paid mulligan bottoms. Its 3 life is
  paid while at most five other lands are out, else it enters tapped (the
  card: "you may pay 3 life"): reads low. In the hand it is a castable spell,
  at {1}{U}{U}, and the published composition counts it as a spell.
- Life is not tracked: neither those 3 nor Cephalid Coliseum's damage (reads
  high, slightly).
- What the lands do beside making one mana is not read (floors): Three Tree
  City's {2} ability, Ash Barrens' landcycling, Lonely Sandbar's cycling,
  Command Beacon's, Fountainport's and Cephalid Coliseum's sacrifices,
  Fountainport's Treasure, Rivendell's scry, and the card Mystic Sanctuary
  puts back on the library.
- No other card is cast, so what the rest would add is not read (floors): the
  {1} that Sapphire Medallion takes off, Hydro-Channeler's mana for instants
  and sorceries, the Islands that Harbinger of the Seas makes of the nonbasic
  lands and Aquitect's Will of one land, the untaps of Merrow Commerce, the
  free start of Leyline of Anticipation, the free cast of Press the Enemy, the
  Treasures of An Offer You Can't Refuse, Lórien Revealed's islandcycling, and
  the cards that Brainstorm, Ponder, Commander's Sphere and others draw or
  find.
- A castable spell is read by its printed mana cost alone, {X} as 0, whether
  or not it has a target. Karn's Temporal Sundering counts with no legendary
  creature or planeswalker out, which the card asks for: reads high. Fierce
  Guardianship's free cast beside a commander, Brush Off's {1}{U} less and the
  convoke of Harmonized Crescendo and Transcendent Message are not read: reads
  low.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import mana_engine_lib
from mana_engine_lib import (
    AtMostOtherLands, Category, Land, ManaDeck, ManaEngine, NeedsCommander, NeedsLand, PayoffsCast, Rock, Rules, Tapped)

DECK = ManaDeck(
    deck_id="tidal-legion",
    colours="U",
    commander_cost="{1}{U}{U}",
    rules=Rules(most_lands=7, searches_a_turn=1, searches_are_spells=False),   # no search: the last two say nothing
    lands={
        # First of the untapped lands that make {U}, by its rank.
        "Island": Land("U", 1, types="Basic Island"),
        "Cephalid Coliseum": Land("U", 0),
        "Seat of the Synod": Land("U", 0),
        "Mystic Sanctuary": Land("U", 0, NeedsLand("Island", 3), "Island"),
        "Rivendell": Land("U", 0, NeedsCommander()),
        "Lonely Sandbar": Land("U", 0, Tapped()),
        "Fountainport": Land("C", 0),
        "Reliquary Tower": Land("C", 0),
        "Command Beacon": Land("C", 0),
        "Ash Barrens": Land("C", 0),
        "Three Tree City": Land("C", 0),
        # Real lands first: this is a spell too. The rank puts it, untapped,
        # after a land of {U} that enters tapped.
        "Sink into Stupor // Soporific Springs": Land(
            "U", -11, AtMostOtherLands(5), castable=True, published=Category.SPELLS),
    },
    rocks={
        "Sol Ring": Rock("{1}", "C C"),
        "Arcane Signet": Rock("{2}", "U"),
        "Thought Vessel": Rock("{2}", "C"),
        "Commander's Sphere": Rock("{3}", "U"),
        "Patchwork Banner": Rock("{3}", "U"),
    },
    searches={},
    casts_commander=True,
    payoffs=("Deeproot Pilgrimage", "Kindred Discovery", "Lullmage Mentor", "Hullbreaker Horror", "Roaming Throne"),
    figures={"engine_ready_by_turn": PayoffsCast(2)},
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
    ENGINE.main("Tidal Legion", "Namor the Sub-Mariner")
