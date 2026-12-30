#!/usr/bin/env python3
"""Mana simulation for Broodfire Hatchery (Atla Palani, Nest Tender,
{1}{R}{G}{W}), a Naya Egg deck: the deck's facts, played by mana_engine_lib.
The Egg hatches are the goldfish's (COMMANDER_HATCH_ENGINE in
export_simulation_results.py).

Stand-ins and floors (each fact below is read off its card's text but for
these):
- A fetch land is cracked as it is played, never kept. It finds what the deck
  has of its types: no Island (Flooded Strand) and no Swamp (Bloodstained
  Mire).
- The three shock lands' 2 life is always paid and no life is tracked, the
  fetch lands' 1 and the pain lands' 1 damage (Battlefield Forge, Brushland,
  Karplusan Forest) included. The pain lands' {C} pays for nothing: no cost
  here asks for it.
- Bountiful Promenade enters untapped (three opponents).
- Exotic Orchard makes the deck's three colours, whatever the opponents' lands.
- Command Beacon, High Market and Rogue's Passage make {C}; their other
  abilities, and the channel abilities of Boseiju, Who Endures and Eiganjo,
  Seat of the Empire, are not read.
- Ashnod's Altar, Phyrexian Altar, Jeska's Will and The Great Henge are not
  read as mana: what the first three make depends on a board this simulation
  does not play, and the Henge is never cast here (floors).
- The library is not shuffled after a fetch land, Nature's Lore or Three Visits
  takes its land (the cards say shuffle): the other cards are drawn in the order
  they were dealt in."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import mana_engine_lib
from mana_engine_lib import Creature, Fetch, Goes, Land, LandSearch, ManaDeck, ManaEngine, NeedsLand, Rock, Tapped

DECK = ManaDeck(
    deck_id="broodfire-hatchery",
    colours="WUBRG",      # Birds of Paradise makes all five
    commander_cost="{1}{R}{G}{W}",
    lands={
        "Plains": Land("W", types="Basic Plains"),
        "Mountain": Land("R", types="Basic Mountain"),
        "Forest": Land("G", types="Basic Forest"),
        "Boseiju, Who Endures": Land("G"),
        "Eiganjo, Seat of the Empire": Land("W"),
        "Command Beacon": Land("C"),
        "High Market": Land("C"),
        "Rogue's Passage": Land("C"),
        "Sacred Foundry": Land("RW", types="Mountain Plains", pays_life=True),
        "Stomping Ground": Land("RG", types="Mountain Forest", pays_life=True),
        "Temple Garden": Land("GW", types="Forest Plains", pays_life=True),
        "Clifftop Retreat": Land("RW", NeedsLand("Mountain Plains")),
        "Rootbound Crag": Land("RG", NeedsLand("Mountain Forest")),
        "Bountiful Promenade": Land("GW"),
        "Battlefield Forge": Land("RWC"),
        "Brushland": Land("GWC"),
        "Karplusan Forest": Land("RGC"),
        # Flooded Strand's Island and the Mire's Swamp: the deck has none.
        "Windswept Heath": Fetch("Forest Plains"),
        "Flooded Strand": Fetch("Plains"),
        "Bloodstained Mire": Fetch("Mountain"),
        "Wooded Foothills": Fetch("Mountain Forest"),
        "Command Tower": Land("RGW"),
        "Exotic Orchard": Land("RGW"),
        "Jetmir's Garden": Land("RGW", Tapped(), types="Mountain Forest Plains"),
    },
    rocks={
        "Sol Ring": Rock("{1}", "C C"),
        "Arcane Signet": Rock("{2}", "RGW"),
    },
    searches={
        "Nature's Lore": LandSearch("Forest", (Goes.BATTLEFIELD,)),
        "Three Visits": LandSearch("Forest", (Goes.BATTLEFIELD,)),
    },
    creatures={
        "Birds of Paradise": Creature("WUBRG"),
        "Llanowar Elves": Creature("G"),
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
    ENGINE.main("Broodfire Hatchery", "Atla Palani, Nest Tender")
