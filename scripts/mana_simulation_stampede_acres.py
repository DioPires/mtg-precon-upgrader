#!/usr/bin/env python3
"""Mana simulation for Field of Blades (Baylen, the Haymaker, {R}{G}{W}), a
Naya token deck: the deck's facts, played by mana_engine_lib.

Delighted Halfling makes {C}, or one mana of any colour for a legendary spell:
Baylen, and those in the hand (The Great Henge and Elspeth, Storm Slayer among
them), read off the front half of the type line. That is {R}, {G} or {W} here:
no legendary spell of the deck costs {U} or {B}, and the figures of those two
colours do not count it. For every other cost, each mana card's among them, it
is colourless, so it pays generic right after {C} (with neither filter land
out). The {R}, {G} and {W} figures count it as each: reads high on a turn with
no legendary spell to cast. Reads low once it has paid another card's generic:
with neither filter land out, no payment looks ahead to the next cost (Plains,
two Forests, the Halfling, Sol Ring just drawn: its mana pays the Ring, and
Elspeth's second {W} is gone, where a Forest could have paid).

Stand-ins and floors (each fact below is read off its card's text but for
these):
- A fetch land is cracked as it is played, never kept: for a land that enters
  untapped, of those the one of the most colours that no land out makes, then
  one that costs no life. The basic land that Fabled Passage finds enters tapped
  with fewer than four lands out, itself among them. The Passage is not kept to
  be cracked later: reads low.
- The three shock lands' 2 life and Horizon Canopy's 1 are always paid and no
  life is tracked. The {C} of the pain lands (Battlefield Forge, Brushland,
  Karplusan Forest) pays for nothing: no cost here asks for it.
- Spire Garden and Spectator Seating enter untapped (three opponents).
  Turbulent Steppe enters untapped with three other lands out, a stand-in for
  "unless your opponents control eight or more lands". Reads high or low.
- Exotic Orchard makes the deck's three colours, whatever the opponents' lands.
- The library is not shuffled after a fetch land or Nature's Lore takes its
  land (the cards say shuffle): the other cards are drawn in the order they were
  dealt in."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import mana_engine_lib
from mana_engine_lib import (
    OPPONENTS_CONTROL_EIGHT_LANDS, AtMostOtherLands, Conversion, Creature, Fetch, Goes, Land, LandSearch, ManaDeck,
    ManaEngine, NeedsLand, NeedsOtherLands, OnlyFor, Rock, Tapped)

DECK = ManaDeck(
    deck_id="stampede-acres",
    commander="Baylen, the Haymaker",
    colours="WUBRG",      # Birds of Paradise makes all five
    commander_cost="{R}{G}{W}",
    lands={
        "Plains": Land("W", types="Basic Plains"),
        "Mountain": Land("R", types="Basic Mountain"),
        "Forest": Land("G", types="Basic Forest"),
        "Eiganjo, Seat of the Empire": Land("W"),
        "Castle Ardenvale": Land("W", NeedsLand("Plains")),
        "Stomping Ground": Land("RG", types="Mountain Forest", pays_life=True),
        "Sacred Foundry": Land("RW", types="Mountain Plains", pays_life=True),
        "Temple Garden": Land("GW", types="Forest Plains", pays_life=True),
        "Canopy Vista": Land("GW", NeedsLand("Basic", 2), types="Forest Plains"),
        "Turbulent Steppe": Land("RW", OPPONENTS_CONTROL_EIGHT_LANDS, types="Mountain Plains"),
        "Inspiring Vantage": Land("RW", AtMostOtherLands(2)),
        "Razorverge Thicket": Land("GW", AtMostOtherLands(2)),
        "Rockfall Vale": Land("RG", NeedsOtherLands(2)),
        "Overgrown Farmland": Land("GW", NeedsOtherLands(2)),
        "Clifftop Retreat": Land("RW", NeedsLand("Mountain Plains")),
        "Rootbound Crag": Land("RG", NeedsLand("Mountain Forest")),
        "Sunpetal Grove": Land("GW", NeedsLand("Forest Plains")),
        "Fire-Lit Thicket": Land("C", converts=Conversion("{R/G}", "RG RG")),
        "Wooded Bastion": Land("C", converts=Conversion("{G/W}", "GW GW")),
        "Spire Garden": Land("RG"),
        "Spectator Seating": Land("RW"),
        "Karplusan Forest": Land("RGC"),
        "Battlefield Forge": Land("RWC"),
        "Brushland": Land("GWC"),
        "Horizon Canopy": Land("GW"),
        "Fabled Passage": Fetch("Basic", untapped_from=4),
        "Prismatic Vista": Fetch("Basic"),
        "Windswept Heath": Fetch("Forest Plains"),
        "Command Tower": Land("RGW"),
        "Exotic Orchard": Land("RGW"),
    },
    rocks={
        "Sol Ring": Rock("{1}", "C C"),
        "Arcane Signet": Rock("{2}", "RGW"),
    },
    searches={
        "Nature's Lore": LandSearch("Forest", (Goes.BATTLEFIELD,)),
    },
    creatures={
        "Birds of Paradise": Creature("WUBRG"),
        "Fyndhorn Elves": Creature("G"),
        "Elvish Mystic": Creature("G"),
        "Delighted Halfling": Creature("C", only_for=OnlyFor("RGW", "Legendary")),
    },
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
    ENGINE.main("Field of Blades", DECK.commander)
