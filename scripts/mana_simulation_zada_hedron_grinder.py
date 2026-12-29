#!/usr/bin/env python3
"""Mana simulation for Hedron Storm (Zada, Hedron Grinder, {3}{R}), a mono-red
Goblin and storm deck: the deck's facts, played by mana_engine_lib.

A turn casts, each when the mana is there, Sol Ring if it is in the hand, then
Zada, then the payoffs, five of the spells she copies. "Engine ready" is a
turn that ends with three or more payoffs cast.

Cavern of Souls makes {C}, or one mana of any colour, {R} here, for a creature
spell of its chosen type, Goblin here (the owner's reading): Zada, and each
Goblin creature, read off the front half of the type line (Boggart Shenanigans
is no creature; Fable of the Mirror-Breaker is one by its back alone). For every
other cost, Sol Ring's and the payoffs' among them, it is colourless, so it pays
generic right after {C}. The {R} figure counts it as {R}: reads high on a turn
with no Goblin to cast. Zada's {R} takes a land that makes {R} for any spell
before the Cavern, which then pays no payoff: "engine ready" reads low, and the
payoff, still in the hand, can make the next turn's castable figure read high.
(The Cavern, Kher Keep, Buried Ruin, Expedite, Crimson Wisps and Ancestral Anger
in the opening hand. Turn 1 the Cavern, whose {C} pays none of the three. Turn 2
the Mountain, just drawn, pays Expedite; turn 3, with Kher Keep, Crimson Wisps.
Turn 4, with Buried Ruin, a {C} pays Sol Ring, just drawn, and Zada takes the
Mountain and three {C}. The Anger, the third payoff, waits for turn 5, where the
Cavern could have paid Zada's {R} and the Mountain the Anger on turn 4.) The
land drop takes it after every untapped land that makes {R} for any spell, which
pays all that the Cavern does and the payoffs too, and before Kher Keep, Buried
Ruin and any land that would enter tapped.

Stand-ins and floors (each fact below is read off its card's text but for
these):
- Zada is cast on the first turn that pays for her out of what Sol Ring, cast
  first when it is in the hand, leaves and makes, and stays. Her copies are
  not read.
- The five payoffs are cast as soon as the mana is there, in the order they
  came to the hand, with a creature to target or without one (the cards:
  "target creature"): "engine ready" reads high.
- The card that Expedite, Crimson Wisps, Fists of Flame and Ancestral Anger
  draw and the Treasure of Ancestors' Aid are not read (floors).
- Valakut Awakening // Valakut Stoneforge is played as its land only, the last
  land drop made and the first land a paid mulligan bottoms. In the hand it is
  a castable spell, at {2}{R}.
- What the lands do beside making one mana is not read: Arena of Glory's
  exert, Castle Embereth's, Den of the Bugbear's, Kher Keep's and Buried
  Ruin's abilities, Sokenzan's channel, and Spinerock Knoll's hideaway, with
  the cards it takes off the top of the library.
- No ritual is cast, so the mana of Brightstone Ritual, Battle Hymn, Pyretic
  Ritual, Rite of Flame, Seething Song, Mana Geyser and Jeska's Will is not
  read (floors).
- No other card is cast, so what the rest would add is not read (floors): the
  {1} that Ruby Medallion takes off; the mana of Birgi, Skirk Prospector,
  Howlsquad Heavy, Blazing Firesinger's Seething Song and the Treasures of
  Storm-Kiln Artist, Great Train Heist and Fable of the Mirror-Breaker; the
  cards that Skullclamp, Faithless Looting and others draw or find; and what
  some cards let be played from the library, exile or the graveyard, among
  them Conspicuous Snoop, Jeska's Will and Past in Flames.
- A castable spell is read by its printed mana cost alone, whether or not it
  has a target. The cost Spree adds is not read (Great Train Heist at {R} and
  Return the Favor at {R}{R}, where the cards take {R} and {1} more at least):
  reads high. Bolt Bend's {3} less and Deflecting Swat's free cast beside a
  commander are not read: reads low.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import mana_engine_lib
from mana_engine_lib import (
    AtMostOtherLands, Land, ManaDeck, ManaEngine, NeedsLand, OnlyFor, PayoffsCast, Rock, Rules, Tapped)

DECK = ManaDeck(
    deck_id="zada-hedron-grinder",
    commander="Zada, Hedron Grinder",
    colours="R",
    commander_cost="{3}{R}",
    rules=Rules(most_lands=7, searches_a_turn=1, searches_are_spells=False),   # no search: the last two say nothing
    lands={
        # First of the untapped lands that make {R}, by its rank.
        "Mountain": Land("R", 1, types="Basic Mountain"),
        "Sokenzan, Crucible of Defiance": Land("R", 0),
        # After the untapped lands that make {R} for any spell, before those that make {C} alone.
        "Cavern of Souls": Land("C", -1, only_for=OnlyFor("R", "Goblin Creature", counted=True)),
        "Castle Embereth": Land("R", 0, NeedsLand("Mountain")),
        "Arena of Glory": Land("R", 0, NeedsLand("Mountain")),
        "Den of the Bugbear": Land("R", 0, AtMostOtherLands(1)),
        "Spinerock Knoll": Land("R", 0, Tapped()),
        "Kher Keep": Land("C", 0),
        "Buried Ruin": Land("C", 0),
        # Real lands first: this is a spell too.
        "Valakut Awakening // Valakut Stoneforge": Land("R", -1, Tapped(), castable=True),
    },
    rocks={"Sol Ring": Rock("{1}", "C C")},
    searches={},
    casts_commander=True,
    payoffs=("Expedite", "Crimson Wisps", "Fists of Flame", "Ancestral Anger", "Ancestors' Aid"),
    figures={"engine_ready_by_turn": PayoffsCast(3)},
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
    ENGINE.main("Hedron Storm", DECK.commander)
