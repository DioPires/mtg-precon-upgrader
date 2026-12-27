#!/usr/bin/env python3
"""Mana simulation for Anvil Chorus (Fíli the Pathfinder, {3}{W}), a
mono-white Dwarf ETB/token deck: the deck's facts, played by mana_engine_lib.

Stand-ins and floors (each fact below is read off its card's text but for
these):
- The three pay-life modal cards (Emeria's Call, Witch Enchanter, Razorgrass
  Ambush) are lands and always enter untapped; the 3 life is not tracked.
- Minas Tirith enters tapped unless you control a legendary creature: read as
  tapped while fewer than two other lands are out (the deck has 8 legendary
  creatures beside its commander, 4 of them of mana value 1 or 2).
- Three Tree City's {2} ability is not read.
- Archaeomancer's Map and Stoic Farmer find a "basic Plains card", declared as
  the land type Plains: the same while every Plains of the deck is basic
  (tests/test_mana_engine_lib.py fails on one that is not).
- Stoic Farmer's Plains always goes to the hand and waits a turn (it enters
  tapped when an opponent controls more lands). His foretell, the second
  ability of Archaeomancer's Map and Solemn Simulacrum's draw are not read.
- The library is not shuffled after one of the three searches takes its land
  (the cards say shuffle): the other cards are drawn in the order they were
  dealt in.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import mana_engine_lib
from mana_engine_lib import (
    Goes, Land, LandSearch, ManaDeck, ManaEngine, NeedsLand, NeedsOtherLands, Rock, Rules, Tapped)

DECK = ManaDeck(
    deck_id="anvil-chorus",
    colours="W",
    commander_cost="{3}{W}",
    rules=Rules(colourless_first=True, most_lands=7, searches_a_turn=3, searches_are_spells=False),
    lands={
        "Plains": Land("W", 3, types="Basic Plains"),
        "Castle Ardenvale": Land("W", 2, NeedsLand("Plains")),
        "Eiganjo, Seat of the Empire": Land("W", 2),
        "Minas Tirith": Land("W", 2, NeedsOtherLands(2)),
        "Emeria, the Sky Ruin": Land("W", 1, Tapped()),
        "Windbrisk Heights": Land("W", 1, Tapped()),
        "Three Tree City": Land("C", 2),
        "War Room": Land("C", 2),
        # Real lands first: these are spells too.
        "Emeria's Call // Emeria, Shattered Skyclave": Land("W", 0),
        "Witch Enchanter // Witch-Blessed Meadow": Land("W", 0),
        "Razorgrass Ambush // Razorgrass Field": Land("W", 0),
    },
    rocks={
        "Sol Ring": Rock("{1}", "C C"),
        "Arcane Signet": Rock("{2}", "W"),
    },
    searches={
        "Archaeomancer's Map": LandSearch("Plains", (Goes.HAND, Goes.HAND)),
        "Solemn Simulacrum": LandSearch("Basic", (Goes.TAPPED,)),
        "Stoic Farmer": LandSearch("Plains", (Goes.WAIT,)),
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
    ENGINE.main("Anvil Chorus", "Fíli the Pathfinder")
