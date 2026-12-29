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
  Swamp makes both; the rocks and Crypt Ghast's extra {B} are not counted),
  the front, {B}, when they lack both or neither. Beside Urborg and a land of
  red too, though its back would make {B} or {R}: reads low.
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
  Its extort is not read, and it never counts as a castable spell while it is
  in the hand (reads low).
- Mana Vault is not played: it counts as a castable spell of {1}, a mulligan
  counts it as no mana source and its {C}{C}{C} is never read: reads low. Nor
  are the {4} that untaps it in the upkeep and the 1 damage of each draw step
  while it is tapped: reads high, slightly.
- The land drop has one order, whatever a land's mana would be worth that
  turn: Bloodstained Mire; Urborg; a land that always enters untapped and
  makes both colours, the Pathway among them, its face chosen as it is played;
  one that does on a condition; a Mountain beside Urborg; any other
  untapped land; then the tapped ones, those of both colours first; among
  equals the later name. So Tainted Peak goes before a basic land also with no
  Swamp out, when it makes only {C}; Cabal Coffers has the place of a land of
  no colour also when it would net several mana; a land that gains only {B}
  from Urborg keeps its place; and Blackcleave Cliffs waits for the lands that
  always enter untapped and can then enter tapped.
- Bloodstained Mire is cracked as it is played, never kept as a Swamp beside
  Urborg, for Blood Crypt while at most two lands are out, else for the basic
  land of the colour fewer lands make ({B} on a tie, {R} always beside
  Urborg), else for the Swamp or Mountain card nearest to the library's bottom.
  Cabal Coffers counts there for no colour. The land enters as its own text
  says. The library is not shuffled afterwards.
- Turbulent Crater enters untapped with three other lands out, a stand-in for
  "unless your opponents control eight or more lands". Reads high or low.
- Luxury Suite always enters untapped ("unless you have two or more
  opponents"): a four-player game. Exotic Orchard makes {B} or {R} whatever the
  opponents' lands: reads high.
- Life is not tracked: Blood Crypt's 2 life is always paid, so it enters
  untapped, and what Bloodstained Mire, Sulfurous Springs, Mount Doom and
  Talisman of Indulgence take is not counted: reads high, slightly. The {C}
  that Sulfurous Springs, the Talisman and Tainted Peak beside a Swamp can make
  instead is not read: no cost here asks for {C}, and a mana of either colour
  pays what {C} would. Neutral, but for the damage it would save.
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
    AddsToLands, AtMostOtherLands, Fetch, Land, ManaDeck, ManaEngine, NeedsLand, NeedsOtherLands, PerType, Rock,
    Rules, ScarcestColour, Signet, Tapped)

DECK = ManaDeck(
    deck_id="eternal-agony",
    colours="BR",
    commander_cost="{2}{B}{R}",
    rules=Rules(searches_a_turn=1, searches_are_spells=False),
    # In the land drop a land of one colour has the place of one of none (-2
    # takes back what the engine gives the colour), so a Mountain that is a
    # Swamp too goes before it, and placed_as="C" keeps the lands of {C} and
    # Cabal Coffers there beside Urborg; a land that always makes both colours
    # goes before one that does on a condition.
    lands={
        "Swamp": Land("B", -2, types="Basic Swamp"),
        "Mountain": Land("R", -2, types="Basic Mountain"),
        "Leechridden Swamp": Land("B", -2, Tapped(), "Swamp"),
        "Castle Locthwain": Land("B", -2, NeedsLand("Swamp")),
        "Blood Crypt": Land("BR", 1, types="Swamp Mountain"),
        "Command Tower": Land("BR", 1),
        "Exotic Orchard": Land("BR", 1),
        "Luxury Suite": Land("BR", 1),
        "Mount Doom": Land("BR", 1),
        "Sulfurous Springs": Land("BR", 1),
        "Blightstep Pathway // Searstep Pathway": Land("B", 1, back="R"),
        "Blackcleave Cliffs": Land("BR", 0, AtMostOtherLands(2)),
        "Dragonskull Summit": Land("BR", 0, NeedsLand("Swamp Mountain")),
        "Haunted Ridge": Land("BR", 0, NeedsOtherLands(2)),
        "Smoldering Marsh": Land("BR", 0, NeedsLand("Basic", 2), "Swamp Mountain"),
        "Turbulent Crater": Land("BR", 0, NeedsOtherLands(3), "Swamp Mountain"),
        "Tainted Peak": Land("C", 0, richer=("BR", NeedsLand("Swamp"))),
        "Ash Barrens": Land("C", 0, placed_as="C"),
        "Graven Cairns": Land("C", 0, placed_as="C"),
        "Phyrexian Tower": Land("C", 0, placed_as="C"),
        "Shivan Gorge": Land("C", 0, placed_as="C"),
        "Cabal Coffers": Land(PerType("B", "Swamp", less=2), 0, placed_as="C"),
        "Urborg, Tomb of Yawgmoth": Land("B", 4, grants=("Swamp", "B")),
        "Bloodstained Mire": Fetch("Swamp Mountain", 10, choice=ScarcestColour(early=("Blood Crypt",))),
    },
    rocks={
        "Sol Ring": Rock("{1}", "C C"),
        "Arcane Signet": Rock("{2}", "BR"),
        "Rakdos Signet": Signet("{2}", "BR"),
        "Talisman of Indulgence": Rock("{2}", "BR"),
    },
    searches={},
    creatures={"Crypt Ghast": AddsToLands("B", "Swamp", castable=False)},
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
