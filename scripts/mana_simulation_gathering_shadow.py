#!/usr/bin/env python3
"""Mana simulation for Gathering Shadow (Sauron, the Dark Lord, {3}{U}{B}{R}),
a blue, black and red amass and Ring-temptation deck: the deck's facts, played
by mana_engine_lib.

A turn casts the rocks, each when the mana is there, and nothing else: Sauron
and the spells in the hand are read as payable or not.

Stand-ins and floors (each fact below is read off its card's text but for
these):
- Cascade Bluffs makes one free mana of {U} or {R} (the card: {C}, or two mana
  for one of {U} or {R} paid in). Reads high as the only land and low beside
  a source of the other colour.
- Chrome Mox makes one mana of {U}, {B} or {R} with no card exiled: reads
  high.
- Barad-dûr always enters tapped (the card: untapped beside a legendary
  creature; none is ever cast here): reads low.
- The Black Gate's 3 life is always paid, so it enters untapped. Life is not
  tracked: neither those 3 nor what the shock, pain and fetch lands, Mount
  Doom and the Talismans take: reads high, slightly.
- Turbulent Springs and Turbulent Wetlands enter untapped with three other
  lands out (the card: with eight or more lands among the opponents).
- Morphic Pool, Luxury Suite and Training Center enter untapped (three
  opponents). Exotic Orchard makes {U}, {B} or {R} whatever the opponents'
  lands: reads high.
- The {C} that the pain lands and the Talismans can make instead pays for
  nothing: no cost here asks for {C}.
- Urborg, Tomb of Yawgmoth: while it is out every land on the battlefield is a
  Swamp too and may make {B}. Floors: its own land drop is ranked as that of a
  land that makes {B}, not by what it would bring the others, and a fetch land
  is cracked as it is played, never kept as a Swamp.
- Bloodstained Mire and Polluted Delta find a land that enters untapped, of
  those the one of the most colours of {U}, {B} and {R} that no land out makes
  (the rocks are not counted), then one that costs no life. The library is not
  shuffled afterwards.
- What the lands do beside making one mana is not read (floors): The Grey
  Havens' mana off a graveyard, the channel of Otawara and Takenuma, and the
  other abilities of Barad-dûr, The Black Gate, Minas Morgul, Mount Doom,
  Bojuka Bog and Rogue's Passage.
- No other card is cast, so what the rest would add is not read (floors): the
  mana of Dark Ritual and Mana Drain, the Treasures of Black Market
  Connections and Swarming of Moria, and the cards that others draw or find.
- A castable spell is read by its printed mana cost alone, {X} as 0, whether
  or not it has a target. Diabolic Intent's sacrifice and Toxic Deluge's life
  are not asked for: reads high. The {1}{B} of Allure of Power, and the free
  casts of Fierce Guardianship and Deadly Rollick beside a commander, are not
  read: reads low.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import mana_engine_lib
from mana_engine_lib import (
    OPPONENTS_CONTROL_EIGHT_LANDS, AtMostOtherLands, Fetch, Land, ManaDeck, ManaEngine, NeedsLand, NeedsOtherLands,
    Rock, Tapped)

DECK = ManaDeck(
    deck_id="gathering-shadow",
    colours="UBR",
    commander_cost="{3}{U}{B}{R}",
    lands={
        "Island": Land("U", types="Basic Island"),
        "Swamp": Land("B", types="Basic Swamp"),
        "Mountain": Land("R", types="Basic Mountain"),
        "Watery Grave": Land("UB", types="Island Swamp", pays_life=True),
        "Blood Crypt": Land("BR", types="Swamp Mountain", pays_life=True),
        "Steam Vents": Land("UR", types="Island Mountain", pays_life=True),
        "Turbulent Wetlands": Land("UB", OPPONENTS_CONTROL_EIGHT_LANDS, "Island Swamp"),
        "Turbulent Springs": Land("UR", OPPONENTS_CONTROL_EIGHT_LANDS, "Island Mountain"),
        "Smoldering Marsh": Land("BR", NeedsLand("Basic", 2), "Swamp Mountain"),
        "Drowned Catacomb": Land("UB", NeedsLand("Island Swamp")),
        "Dragonskull Summit": Land("BR", NeedsLand("Swamp Mountain")),
        "Sulfur Falls": Land("UR", NeedsLand("Island Mountain")),
        "Darkslick Shores": Land("UB", AtMostOtherLands(2)),
        "Blackcleave Cliffs": Land("BR", AtMostOtherLands(2)),
        "Stormcarved Coast": Land("UR", NeedsOtherLands(2)),
        "Morphic Pool": Land("UB"),
        "Luxury Suite": Land("BR"),
        "Training Center": Land("UR"),
        "Underground River": Land("UBC"),
        "Sulfurous Springs": Land("BRC"),
        "Shivan Reef": Land("URC"),
        "Cascade Bluffs": Land("URC"),
        "Gloomlake Verge": Land("U", richer=("UB", NeedsLand("Island Swamp"))),
        "Command Tower": Land("UBR"),
        "Exotic Orchard": Land("UBR"),
        "Mount Doom": Land("BR"),
        "Barad-dûr": Land("B", Tapped()),
        "Bojuka Bog": Land("B", Tapped()),
        "Minas Morgul, Dark Fortress": Land("B", Tapped()),
        "The Black Gate": Land("B", types="Gate", pays_life=True),
        "Urborg, Tomb of Yawgmoth": Land("B", grants=("Swamp", "B")),
        "Otawara, Soaring City": Land("U"),
        "Takenuma, Abandoned Mire": Land("B"),
        "The Grey Havens": Land("C"),
        "Rogue's Passage": Land("C"),
        "Bloodstained Mire": Fetch("Swamp Mountain"),
        "Polluted Delta": Fetch("Island Swamp"),
    },
    rocks={
        "Chrome Mox": Rock("{0}", "UBR"),
        "Sol Ring": Rock("{1}", "C C"),
        "Arcane Signet": Rock("{2}", "UBR"),
        "Talisman of Dominance": Rock("{2}", "UB"),
        "Talisman of Indulgence": Rock("{2}", "BR"),
        "Talisman of Creativity": Rock("{2}", "UR"),
        "Relic of Sauron": Rock("{4}", "UBR UBR"),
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
    ENGINE.main("Gathering Shadow", "Sauron, the Dark Lord")
