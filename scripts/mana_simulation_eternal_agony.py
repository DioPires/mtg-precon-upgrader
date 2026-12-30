#!/usr/bin/env python3
"""Mana simulation for Eternal Agony (Valgavoth, Harrower of Souls,
{2}{B}{R}), a black and red group-slug deck: the deck's facts, played by
mana_engine_lib.

A turn casts Sol Ring, Arcane Signet, Rakdos Signet, Talisman of Indulgence
and Crypt Ghast, in this order, each at most once and from the mana the ones
before it leave. Valgavoth is never cast: each of a turn's points is read as
paying for its {2}{B}{R} or not, and so are the other spells in the hand.

Stand-ins and floors (each fact below is read off its card's text but for
these):
- Blightstep Pathway // Searstep Pathway is played as one face for the game:
  the one whose colour the lands out do not make then (Tainted Peak beside a
  Swamp makes both; the rocks and Crypt Ghast's extra {B} are not counted)
  or, when they lack both or neither, the one whose colour fewer of the hand's
  other lands make, else the front, {B} (owner decision 2026-12-30). The hand's
  spells are not read; nor, beside Urborg and a land of red, that the back
  would make {B} or {R}. Both read low.
- Graven Cairns makes {C}, or {B} beside Urborg: its filter ability, which
  turns a {B} or a {R} into two mana of either, is not played. Reads low.
- Rakdos Signet ("{1}, {T}: Add {B}{R}."): on the turn it is cast one mana
  left pays its {1} and becomes {B}{R}, and with none left it adds nothing; of
  a {B} and a {R} left with no {C}, either pays, and what stays is {B}, {R} and
  one of either. On every later turn it is one mana of either colour, a
  stand-in: reads low (it would turn one mana into both colours) or high (with
  no other mana it would make none).
- Cabal Coffers ("{2}, {T}: Add {B} for each Swamp you control.") makes that
  many {B} less two, and none below three Swamps. Which mana pays its {2} is
  not taken out of the colours of the other lands: red can read high, and
  black low where a mana that is not black could pay it.
- No mulligan counts Cabal Coffers as a mana source (owner decision
  2026-12-29): beside one other land it nets nothing, and a hand with two others
  has its two sources without it. Beside Urborg alone, where it makes one {B} as
  a Swamp, it is still no source (reads low), though its {B} pays for a rock. It
  is one of the five lands a kept hand may hold.
- Urborg, Tomb of Yawgmoth ("Each land is a Swamp in addition to its other
  land types."): every land out makes {B} beside its own mana from the turn
  Urborg enters, one that makes only {C} makes {B} alone (no cost here asks for
  {C}), and Cabal Coffers makes one {B}, as a Swamp, when its own ability nets
  nothing. Dragonskull Summit, Castle Locthwain, Tainted Peak, Cabal Coffers'
  count and Crypt Ghast see those Swamps. A search reads printed types, and no
  land becomes basic.
- Crypt Ghast ("Whenever you tap a Swamp for mana, add an additional {B}.")
  adds one {B} for each tap, whatever the land makes, from the turn after it
  is cast: a Swamp left untapped the turn it is cast adds nothing (reads low).
  Its extort is not read.
- Mana Vault is not played: it counts as a castable spell of {1}, a mulligan
  counts it as no mana source and its {C}{C}{C} is never read: reads low. Nor
  are the {4} that untaps it in the upkeep and the 1 damage of each draw step
  while it is tapped: reads high, slightly.
- The land drop goes by what a land would make on the board as it stands
  (``mana_engine_lib.LandPlace``), whatever the turn needs. So Tainted Peak goes
  as a land of {C} while no Swamp is out; Cabal Coffers, below three Swamps and
  with no Urborg out, makes nothing and ranks with the lands that enter tapped
  (owner decision 2026-12-30), among them by the usual terms: after each, since
  each makes a colour, and before a fetch land with nothing to find; the place
  of Urborg does not count the {B} it brings the others; and Blackcleave Cliffs
  waits for the untapped lands of both colours of a later name and can then
  enter tapped: reads low.
- Bloodstained Mire is cracked as it is played, never kept as a Swamp beside
  Urborg: for a land that enters untapped, of those the one of the most colours
  that no land out makes, then one that costs no life. So with neither colour
  out it takes Blood Crypt before a basic land, and with one of them out a basic
  land of the other before the Crypt. The land enters as its own text says. The
  library is not shuffled afterwards.
- Turbulent Crater enters untapped with three other lands out, a stand-in for
  "unless your opponents control eight or more lands". Reads high or low.
- Luxury Suite always enters untapped ("unless you have two or more
  opponents"): a four-player game. Exotic Orchard makes {B} or {R} whatever the
  opponents' lands: reads high.
- Life is not tracked: Blood Crypt's 2 life is always paid, so it enters
  untapped, and what Bloodstained Mire, Sulfurous Springs, Mount Doom and
  Talisman of Indulgence take is not counted: reads high, slightly. The {C}
  that Sulfurous Springs, the Talisman and Tainted Peak beside a Swamp can make
  instead pays for nothing: no cost here asks for {C}, and a mana of either
  colour pays what {C} would. Neutral, but for the damage it would save.
- No other card is cast, so what the rest would add is not read (floors): the
  mana of Dark Ritual, Jeska's Will and Rubble Rouser, the Treasure of Fake
  Your Own Death, the lands and spells that Theater of Horrors, Advanced
  Reconstruction, Jeska's Will and Bolas's Citadel let a player play from
  exile or off the library, the creature that Animate Dead or Reanimate returns
  (Crypt Ghast among them), what the tutors find, and the cards others draw.
  Advanced Reconstruction's levels are not bought, so neither is the {2} read
  that its third takes off a spell cast from anywhere but the hand.
- What the lands do beside making mana is not read (floors): Phyrexian Tower's
  {B}{B} for a creature sacrificed, the landcycling of Ash Barrens, the damage
  of Shivan Gorge and Mount Doom, the life each opponent loses to Leechridden
  Swamp, the card of Castle Locthwain.
- A castable spell is read by the printed mana cost of its front half alone
  (a Room's front door), {X} as 0, whether or not it has a target or its other
  costs can be paid (Diabolic Intent's sacrifice, Grab the Prize's discard):
  reads high. A cost that something lowers is read as printed (Blasphemous
  Act, Bolt Bend, Scales of Shale; Deadly Rollick, free beside a commander):
  reads low.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mana_engine_lib
from mana_engine_lib import (
    OPPONENTS_CONTROL_EIGHT_LANDS, AddsToLands, AtMostOtherLands, Fetch, Land, ManaDeck, ManaEngine, NeedsLand,
    NeedsOtherLands, PerType, Rock, Signet, Tapped)

DECK = ManaDeck(
    deck_id="eternal-agony",
    colours="BR",
    commander_cost="{2}{B}{R}",
    lands={
        "Swamp": Land("B", types="Basic Swamp"),
        "Mountain": Land("R", types="Basic Mountain"),
        "Leechridden Swamp": Land("B", Tapped(), "Swamp"),
        "Castle Locthwain": Land("B", NeedsLand("Swamp")),
        "Blood Crypt": Land("BR", types="Swamp Mountain", pays_life=True),
        "Command Tower": Land("BR"),
        "Exotic Orchard": Land("BR"),
        "Luxury Suite": Land("BR"),
        "Mount Doom": Land("BR"),
        "Sulfurous Springs": Land("BRC"),
        "Blightstep Pathway // Searstep Pathway": Land("B", back="R"),
        "Blackcleave Cliffs": Land("BR", AtMostOtherLands(2)),
        "Dragonskull Summit": Land("BR", NeedsLand("Swamp Mountain")),
        "Haunted Ridge": Land("BR", NeedsOtherLands(2)),
        "Smoldering Marsh": Land("BR", NeedsLand("Basic", 2), "Swamp Mountain"),
        "Turbulent Crater": Land("BR", OPPONENTS_CONTROL_EIGHT_LANDS, "Swamp Mountain"),
        "Tainted Peak": Land("C", richer=("BR", NeedsLand("Swamp"))),
        "Ash Barrens": Land("C"),
        "Graven Cairns": Land("C", could="BR"),
        "Phyrexian Tower": Land("C"),
        "Shivan Gorge": Land("C"),
        "Cabal Coffers": Land(PerType("B", "Swamp", less=2)),
        "Urborg, Tomb of Yawgmoth": Land("B", grants=("Swamp", "B")),
        "Bloodstained Mire": Fetch("Swamp Mountain"),
    },
    rocks={
        "Sol Ring": Rock("{1}", "C C"),
        "Arcane Signet": Rock("{2}", "BR"),
        "Rakdos Signet": Signet("{2}", "BR"),
        "Talisman of Indulgence": Rock("{2}", "BR"),
    },
    searches={},
    creatures={"Crypt Ghast": AddsToLands("B", "Swamp")},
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
    ENGINE.main("Eternal Agony", "Valgavoth, Harrower of Souls")
