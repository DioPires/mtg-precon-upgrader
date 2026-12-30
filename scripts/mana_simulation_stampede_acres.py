#!/usr/bin/env python3
"""Mana simulation for Field of Blades (Baylen, the Haymaker, {R}{G}{W}), a
Naya token deck: the deck's facts, played by mana_engine_lib.

Delighted Halfling makes {C}, or one mana of any colour for a legendary spell:
Baylen, and those in the hand (The Great Henge and Elspeth, Storm Slayer among
them), read off the front half of the type line. That is {R}, {G} or {W} here:
no legendary spell of the deck costs {U} or {B}, and the figures of those two
colours do not count it. For every other cost, each mana card's among them, it
is colourless, so it pays generic right after {C}. The {R}, {G} and {W} figures
count it as each: reads high on a turn with no legendary spell to cast. Reads
low once it has paid another card's generic: no payment looks ahead to the next
cost (Plains, two Forests, the Halfling, Sol Ring just drawn: its mana pays the
Ring, and Elspeth's second {W} is gone, where a Forest could have paid).

Stand-ins and floors (each fact below is read off its card's text but for
these):
- A fetch land is never cracked: it stands as a land that makes one mana, and
  for every entry rule it has no land type (a floor). Fabled Passage and
  Prismatic Vista make {R}, {G} or {W}, the colours of the deck's basic lands;
  Windswept Heath {G} or {W} only, though it can find a land that makes {R}
  (a floor). Fabled Passage always enters tapped: that its find untaps once
  you control four lands is not read (a floor). Each makes any of its colours on
  every turn, where Fabled Passage and Prismatic Vista find one basic land, of
  one colour: reads high. A mulligan reads each as it is declared here;
  that changes no source it counts, since each costs generic mana or {G}, none
  needs a land type, and each of the three can find a land of {G}.
- The three shock lands' 2 life and Horizon Canopy's 1 are always paid and no
  life is tracked. The {C} of the pain lands (Battlefield Forge, Brushland,
  Karplusan Forest) and of the filter lands (Fire-Lit Thicket, Wooded
  Bastion) is not read; a filter land makes one mana of either colour, its
  hybrid cost netted.
- Spire Garden and Spectator Seating enter untapped (three opponents).
  Turbulent Steppe enters untapped with three other lands out, a stand-in for
  "unless your opponents control eight or more lands". Reads high or low.
- Exotic Orchard makes the deck's three colours, whatever the opponents' lands.
- The library is not shuffled after Nature's Lore takes its land (the card says
  shuffle): the other cards are drawn in the order they were dealt in.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import mana_engine_lib
from mana_engine_lib import (
    OPPONENTS_CONTROL_EIGHT_LANDS, AtMostOtherLands, Creature, Goes, Land, LandSearch, ManaDeck, ManaEngine, NeedsLand,
    NeedsOtherLands, OnlyFor, Rock, Tapped)

DECK = ManaDeck(
    deck_id="stampede-acres",
    commander="Baylen, the Haymaker",
    colours="WUBRG",      # Birds of Paradise makes all five
    commander_cost="{R}{G}{W}",
    lands={
        "Plains": Land("W", 0, types="Basic Plains"),
        "Mountain": Land("R", 0, types="Basic Mountain"),
        "Forest": Land("G", 0, types="Basic Forest"),
        "Eiganjo, Seat of the Empire": Land("W", 0),
        "Castle Ardenvale": Land("W", 0, NeedsLand("Plains")),
        "Stomping Ground": Land("RG", 0, types="Mountain Forest"),
        "Sacred Foundry": Land("RW", 0, types="Mountain Plains"),
        "Temple Garden": Land("GW", 0, types="Forest Plains"),
        "Canopy Vista": Land("GW", 0, NeedsLand("Basic", 2), types="Forest Plains"),
        "Turbulent Steppe": Land("RW", 0, OPPONENTS_CONTROL_EIGHT_LANDS, types="Mountain Plains"),
        "Inspiring Vantage": Land("RW", 0, AtMostOtherLands(2)),
        "Razorverge Thicket": Land("GW", 0, AtMostOtherLands(2)),
        "Rockfall Vale": Land("RG", 0, NeedsOtherLands(2)),
        "Overgrown Farmland": Land("GW", 0, NeedsOtherLands(2)),
        "Clifftop Retreat": Land("RW", 0, NeedsLand("Mountain Plains")),
        "Rootbound Crag": Land("RG", 0, NeedsLand("Mountain Forest")),
        "Sunpetal Grove": Land("GW", 0, NeedsLand("Forest Plains")),
        "Fire-Lit Thicket": Land("RG", 0),
        "Wooded Bastion": Land("GW", 0),
        "Spire Garden": Land("RG", 0),
        "Spectator Seating": Land("RW", 0),
        "Karplusan Forest": Land("RG", 0),
        "Battlefield Forge": Land("RW", 0),
        "Brushland": Land("GW", 0),
        "Horizon Canopy": Land("GW", 0),
        "Fabled Passage": Land("RGW", 0, Tapped()),
        "Prismatic Vista": Land("RGW", 0),
        "Windswept Heath": Land("GW", 0),
        # Before a fetch land that stands for the same colours.
        "Command Tower": Land("RGW", 3),
        "Exotic Orchard": Land("RGW", 3),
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
        "Delighted Halfling": Creature("C", only_for=OnlyFor("RGW", "Legendary", counted=True)),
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
