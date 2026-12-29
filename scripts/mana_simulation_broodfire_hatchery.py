#!/usr/bin/env python3
"""Mana simulation for Broodfire Hatchery (Atla Palani, Nest Tender,
{1}{R}{G}{W}), a Naya Egg deck: the deck's facts, played by mana_engine_lib.
The Egg hatches are the goldfish's (COMMANDER_HATCH_ENGINE in
export_simulation_results.py).

Stand-ins and floors (each fact below is read off its card's text but for
these):
- A fetch land is never cracked: it stands as a land that makes one mana, and
  for the check lands it has no land type (a floor). Each makes {R}, {G} or
  {W}: it reaches two typed duals that together make all three (Windswept
  Heath: Temple Garden, Stomping Ground; Flooded Strand: Temple Garden, Sacred
  Foundry; Bloodstained Mire and Wooded Foothills: Sacred Foundry, Stomping
  Ground). That an earlier fetch land may have taken the dual is not tracked
  (reads high). A mulligan reads each as it is declared here; that changes no
  source it counts, since each costs generic mana or {G}, none needs a land
  type, and each of the four can find a land of {G}.
- The three shock lands' 2 life is always paid and no life is tracked, the
  fetch lands' 1 and the pain lands' 1 damage (Battlefield Forge, Brushland,
  Karplusan Forest) included. The pain lands' {C} is not read.
- Bountiful Promenade enters untapped (three opponents).
- Exotic Orchard makes the deck's three colours, whatever the opponents' lands.
- Command Beacon, High Market and Rogue's Passage make {C}; their other
  abilities, and the channel abilities of Boseiju, Who Endures and Eiganjo,
  Seat of the Empire, are not read.
- Ashnod's Altar, Phyrexian Altar, Jeska's Will and The Great Henge are not
  read as mana: what the first three make depends on a board this simulation
  does not play, and the Henge is never cast here (floors).
- The library is not shuffled after Nature's Lore or Three Visits takes its land
  (the cards say shuffle): the other cards are drawn in the order they were
  dealt in.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import mana_engine_lib
from mana_engine_lib import Creature, Goes, Land, LandSearch, ManaDeck, ManaEngine, NeedsLand, Rock, Rules, Tapped

DECK = ManaDeck(
    deck_id="broodfire-hatchery",
    colours="WUBRG",      # Birds of Paradise makes all five
    commander_cost="{1}{R}{G}{W}",
    rules=Rules(searches_a_turn=1, searches_are_spells=True),
    lands={
        "Plains": Land("W", 0, types="Basic Plains"),
        "Mountain": Land("R", 0, types="Basic Mountain"),
        "Forest": Land("G", 0, types="Basic Forest"),
        "Boseiju, Who Endures": Land("G", 0),
        "Eiganjo, Seat of the Empire": Land("W", 0),
        "Command Beacon": Land("C", 0),
        "High Market": Land("C", 0),
        "Rogue's Passage": Land("C", 0),
        "Sacred Foundry": Land("RW", 0, types="Mountain Plains"),
        "Stomping Ground": Land("RG", 0, types="Mountain Forest"),
        "Temple Garden": Land("GW", 0, types="Forest Plains"),
        "Clifftop Retreat": Land("RW", 0, NeedsLand("Mountain Plains")),
        "Rootbound Crag": Land("RG", 0, NeedsLand("Mountain Forest")),
        "Bountiful Promenade": Land("GW", 0),
        "Battlefield Forge": Land("RW", 0),
        "Brushland": Land("GW", 0),
        "Karplusan Forest": Land("RG", 0),
        "Windswept Heath": Land("RGW", 0),
        "Flooded Strand": Land("RGW", 0),
        "Bloodstained Mire": Land("RGW", 0),
        "Wooded Foothills": Land("RGW", 0),
        # Before a fetch land that stands for the same colours.
        "Command Tower": Land("RGW", 3),
        "Exotic Orchard": Land("RGW", 3),
        "Jetmir's Garden": Land("RGW", 3, Tapped(), types="Mountain Forest Plains"),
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
