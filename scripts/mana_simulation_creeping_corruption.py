#!/usr/bin/env python3
"""Mana simulation for Creeping Corruption (Atraxa, Praetors' Voice,
{G}{W}{U}{B}), a four-colour infect deck: the deck's facts, played by
mana_engine_lib.

A turn casts the cards of ``cast_order``, each at most once and from the mana
the ones before it leave. A mana creature makes mana from the turn after it is
cast, and so does Glistening Sphere, which enters tapped. She is never cast:
each of a turn's points is read as paying for her or not, and so are the other
spells in the hand.

The Seedcore makes {C}, or one mana of any colour for a Phyrexian creature
spell: Atraxa, and those in the hand. For every other cost, each rock's and
mana creature's among them, it is colourless, so it pays generic right after
{C} (owner decision 9, 2026-12-28). No payment looks ahead to the next cost:
spent on a rock it pays no colour of a Phyrexian creature spell that turn,
where a basic land could have paid the rock. Reads low.

Stand-ins and floors (each fact below is read off its card's text but for
these):
- The colour figures, the land drop and the fetch lands count The Seedcore as
  {C}: a turn's white, blue, black and green leave out what it could be for a
  Phyrexian creature spell. Its corrupted ability (+2/+1) is not read. Reads
  low.
- Reflecting Pool copies what the other lands out could produce, The
  Seedcore's any colour among it and free of the restriction, whatever each
  land costs to use; the {C} it could copy beside a colour is not read: no
  cost here asks for {C}. Alone it makes nothing.
- Turbulent Moor enters untapped with two other lands out, a stand-in for
  "unless your opponents control eight or more lands". Reads high or low.
- Agadeem, the Undercrypt always enters tapped: the 3 life is never paid.
  Agadeem's Awakening, played as its land, never counts as a castable spell.
  Reads low.
- Exotic Orchard makes {W}, {U}, {B} or {G} whatever the opponents' lands:
  reads high.
- Life is not tracked: the 2 life of a shock land is always paid, so it enters
  untapped, and what the fetch lands, the pain lands, City of Brass and Elves
  of Deep Shadow take is not counted: reads high, slightly.
- The {C} that a pain land (Llanowar Wastes, Yavimaya Coast, Underground
  River, Caves of Koilos, Brushland) can make instead is not read: no cost
  here asks for {C}.
- A fetch land is cracked as it is played, for the land it can find of the
  most colours that no land out makes, then of the most colours, so with
  equal missing colours a tapped Triome goes before an untapped dual land;
  then the nearest to the library's bottom. What the rocks and the creatures
  out make is not counted. The library is not shuffled afterwards.
- Bloom Tender makes one mana of each colour among the mana creatures out, all
  green: {G}. A white, blue or black permanent the deck would have out,
  Atraxa among them, adds none. Reads low.
- A mulligan counts as mana sources, beside the lands, the three rocks and the
  five mana creatures, whether or not the hand can cast them: two creatures
  and no land are kept. All eight are published among the rocks, and none
  counts as a castable spell.
- Glistening Sphere makes one mana for good: its corrupted ability (three mana
  of one colour) needs an opponent with three poison counters, which are not
  tracked. Reads low. Its proliferate as it enters, which adds to the counters
  already there, and Noble Hierarch's exalted are not read.
- No other card is cast, so what the rest would add is not read (floors): the
  Treasure of Vraska, Betrayal's Sting, the mana creature that Fauna Shaman or
  Eladamri's Call finds, the land that Contaminant Grafter puts onto the
  battlefield, the fetch land, a land drop more, that Regrowth or Eternal
  Witness returns, the haste of Lightning Greaves, with which a mana creature
  makes mana the turn it is cast, and the cards that others draw.
- What the lands do beside making mana is not read (floors): the proliferation
  of Karn's Bastion, the Phyrexian creature Inkmoth Nexus becomes, the cycling
  of the two Triomes and the scry of Path of Ancestry.
- A castable spell is read by the printed mana cost of its front half alone,
  {X} as 0 and a Phyrexian symbol paid with life, whether or not it has a
  target or its other costs can be paid (Expansion Algorithm is {U}{U}): reads
  high. The overload of Cyclonic Rift is not read.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mana_engine_lib
from mana_engine_lib import (
    AtMostOtherLands, Category, Copies, Creature, CreatureColours, Fetch, Land, ManaDeck, ManaEngine, MissingColours,
    NeedsOtherLands, OnlyFor, Rock, Rules, Tapped)

DECK = ManaDeck(
    deck_id="creeping-corruption",
    commander="Atraxa, Praetors' Voice",
    colours="WUBG",
    commander_cost="{G}{W}{U}{B}",
    rules=Rules(most_lands=7, searches_a_turn=1, searches_are_spells=False),
    lands={
        "Island": Land("U", 0, types="Basic Island"),
        "Swamp": Land("B", 0, types="Basic Swamp"),
        "Forest": Land("G", 0, types="Basic Forest"),
        "Breeding Pool": Land("UG", 0, types="Forest Island"),
        "Temple Garden": Land("WG", 0, types="Forest Plains"),
        "Overgrown Tomb": Land("BG", 0, types="Swamp Forest"),
        "Watery Grave": Land("UB", 0, types="Island Swamp"),
        "Hallowed Fountain": Land("WU", 0, types="Plains Island"),
        "Godless Shrine": Land("WB", 0, types="Plains Swamp"),
        "Turbulent Moor": Land("WB", 0, NeedsOtherLands(2), "Plains Swamp"),
        "Zagoth Triome": Land("UBG", 0, Tapped(), "Swamp Forest Island"),
        "Indatha Triome": Land("WBG", 0, Tapped(), "Plains Swamp Forest"),
        "Darkslick Shores": Land("UB", 0, AtMostOtherLands(2)),
        "Blooming Marsh": Land("BG", 0, AtMostOtherLands(2)),
        "Razorverge Thicket": Land("WG", 0, AtMostOtherLands(2)),
        "Botanical Sanctum": Land("UG", 0, AtMostOtherLands(2)),
        "Llanowar Wastes": Land("BG", 0),
        "Yavimaya Coast": Land("UG", 0),
        "Underground River": Land("UB", 0),
        "Caves of Koilos": Land("WB", 0),
        "Brushland": Land("WG", 0),
        "City of Brass": Land("WUBG", 0),
        "Command Tower": Land("WUBG", 0),
        "Exotic Orchard": Land("WUBG", 0),
        "Path of Ancestry": Land("WUBG", 0, Tapped()),
        "Seaside Citadel": Land("WUG", 0, Tapped()),
        "Karn's Bastion": Land("C", 0),
        "Inkmoth Nexus": Land("C", 0),
        "The Seedcore": Land("C", 0, types="Sphere", only_for=OnlyFor("WUBG", "Phyrexian Creature")),
        "Reflecting Pool": Land(Copies(), 0),
        "Agadeem's Awakening // Agadeem, the Undercrypt": Land("B", 0, Tapped()),
        # Before an untapped land of two colours, after one of three or four.
        "Polluted Delta": Fetch("Island Swamp", 5, choice=MissingColours()),
        "Flooded Strand": Fetch("Plains Island", 5, choice=MissingColours()),
        "Verdant Catacombs": Fetch("Swamp Forest", 5, choice=MissingColours()),
        "Windswept Heath": Fetch("Forest Plains", 5, choice=MissingColours()),
        "Marsh Flats": Fetch("Plains Swamp", 5, choice=MissingColours()),
        "Fabled Passage": Fetch("Basic", 5, untapped_from=4, choice=MissingColours()),
    },
    rocks={
        "Sol Ring": Rock("{1}", "C C"),
        "Arcane Signet": Rock("{2}", "WUBG"),
        "Glistening Sphere": Rock("{3}", "WUBG", tapped=True),
    },
    searches={},
    creatures={
        "Llanowar Elves": Creature("G", keeps=True, castable=False, published=Category.ROCKS),
        "Elves of Deep Shadow": Creature("B", keeps=True, castable=False, published=Category.ROCKS),
        "Noble Hierarch": Creature("WUG", keeps=True, castable=False, published=Category.ROCKS),
        "Birds of Paradise": Creature("WUBG", keeps=True, castable=False, published=Category.ROCKS),
        "Bloom Tender": CreatureColours(keeps=True, castable=False, published=Category.ROCKS),
    },
    cast_order=("Sol Ring", "Arcane Signet", "Llanowar Elves", "Elves of Deep Shadow", "Noble Hierarch",
                "Birds of Paradise", "Bloom Tender", "Glistening Sphere"),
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
    ENGINE.main("Creeping Corruption", DECK.commander)
