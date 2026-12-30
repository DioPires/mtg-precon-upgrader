#!/usr/bin/env python3
"""Mana simulation for Chain Ignition (Vivi Ornitier, {1}{U}{R}), a blue-red
deck of noncreature spells: the deck's facts, played by mana_engine_lib.

A turn casts Mox Amber, the other rocks in the order written, each when the
mana is there, then Vivi, once a game, from the mana the rocks leave: in some
games a turn after the published one, the first that could pay for her. The
other spells in the hand are read as payable or not.

Cavern of Souls makes {C}, or one mana of any colour, {U} or {R} here, for a
creature spell of its chosen type, Wizard here (the owner's reading): Vivi, and
each Wizard creature, read off the front half of the type line. For every other
cost, a rock's among them, it is colourless, so it pays generic right after {C}.
Reflecting Pool copies its colours for any spell, as the card says; Cascade
Bluffs, whose {U/R} pays for no spell, gets none of them. What this misreads:
- The {U} and {R} figures count it as each: reads high on a turn with no such
  spell to cast.
- No payment looks ahead to the next cost. Once it has paid a rock's generic,
  its colour is gone: reads low. (A Mountain, then the Cavern, Trinket Mage in
  the hand, Sol Ring drawn on turn 2: the Cavern pays the Ring and the Mage waits
  for turn 3, where the Mountain could have paid the Ring and the Cavern the
  Mage's {U}.) And Vivi's {U} or {R} takes a land that makes it for any spell
  before the Cavern, which then pays only a generic cost or another Wizard:
  reads low beside Mox Amber.
  (Cavern, Sol Ring, Mox Amber and Mana Drain in the hand; Frostboil Snarl drawn
  on turn 2, a Mountain on turn 3: she takes the Snarl, the Mountain and {C},
  and the Drain waits for turn 4, where the Cavern could have paid her {U}, and
  the Snarl and the Mox the Drain.)
- The land drop, Polluted Delta and a paid mulligan read it as a land of no
  colour (``placed_as_colourless``), since a player plays the basic first. It
  goes after every untapped land that makes a colour, but for a spell // land
  card whose colour a land out makes; before a Cascade Bluffs that would make
  {C} alone, Riptide Laboratory, any land that would enter tapped and a
  Reflecting Pool with nothing to copy. Each land that goes down first delays
  its colour: reads low. (Cavern, two Islands and Harmonic Prodigy in the hand:
  the second Island goes down on turn 2 and the Prodigy waits for turn 3, where
  the Cavern could have paid its {R}.)
- Reflecting Pool with nothing to copy ranks in the land drop with the lands
  that enter tapped (owner decision 2026-12-30), and among them by the usual
  terms: it makes no colour, so after each that brings one.

Stand-ins and floors (each fact below is read off its card's text but for
these):
- Cascade Bluffs makes {C}, or one mana of {U} or {R} while another source of
  one (a land, a rock, Mox Amber beside Vivi) is out and untapped as the
  turn's cards begin to be cast (the card: {C}, or two mana for one of {U} or
  {R} paid in). Reads low: the second mana's colour, and a source that comes
  later in the turn.
- Riverglide Pathway // Lavaglide Pathway is played as one face for the game:
  the one whose colour the lands out do not make then (the rocks are not
  counted); when they lack both or neither, the one whose colour fewer of the
  hand's other lands make, else the front, {U} (owner decision 2026-12-30). The
  hand's spells are not read, so with an Island and Brainstorm, {U}, it is {R}
  on turn 1: reads low. Reflecting Pool copies that face alone.
- Turbulent Springs enters untapped with three other lands out (the card: with
  eight or more lands among the opponents). Training Center enters untapped
  (three opponents). Exotic Orchard makes {U} or {R} whatever the opponents'
  lands: reads high.
- Life is not tracked: the 3 life of Soporific Springs, Mystic Peak and
  Hydroelectric Laboratory is always paid, so they enter untapped, as Steam
  Vents does for 2, and what City of Brass, Mana Confluence, Shivan Reef,
  Fiery Islet, the Delta and the Talisman take is not counted: reads high,
  slightly.
- The {C} that Shivan Reef and the Talisman can make instead pays for nothing:
  no cost here asks for {C}.
- Polluted Delta is cracked as it is played, never kept: for a land that enters
  untapped, then the one that brings the most colours no land out makes, then
  one that costs no life: Steam Vents while no land out makes {R}, else a basic
  Island; from the fourth land on Turbulent Springs before both. The library is
  not shuffled afterwards.
- The four spell // land cards are lands for the land drop, each after a real
  land that does as much that turn (``mana_engine_lib.LandPlace``); in the hand
  each is a castable spell too.
- Lotus Petal is used up on the turn it is drawn: reads low on later turns. A
  mulligan counts it as a mana source, though it pays once (owner decision
  2026-12-29): reads high.
- Mox Amber makes mana beside Vivi alone, not beside the deck's other
  legendary creatures and Jace (reads low), and Vivi, once cast, never leaves
  (reads high). No mulligan counts the Mox as a mana source
  (``never_counted``), and the published composition counts it among the
  spells.
- Vivi's own mana is not read ({0}: as much as her power, once a turn): reads
  low.
- No other card is cast, so what the rest would add is not read (floors),
  among it: the mana of Jeska's Will, Mana Drain, Storm-Kiln Artist and Birgi, God
  of Storytelling, and the Treasures of An Offer You Can't Refuse on our own
  spell; what doubles or copies those (Harmonic Prodigy, Wizard's Staff,
  Veyran, Voice of Duality, Spark Double, Isochron Scepter); Vivi's mana
  ability on another creature (Quicksilver Elemental; Spark Double as a copy
  of her); the lands that Snap and Frantic Search untap and the rocks that
  Dramatic Reversal does; a rock cast again (Lotus Petal with Underworld
  Breach; one that Hullbreaker Horror or Prismari Charm returns); the
  discounts of Geist of Saint Thalia, Longshot, Rebel Bowman and Artist's
  Talent; the land that Ojer Axonil, Deepest Might becomes; and the cards that
  others draw, find or let us play.
- What the lands do beside making mana is not read (floors): the channel of
  Otawara, Soaring City and the abilities of Riptide Laboratory and Fiery
  Islet.
- A castable spell is read by its printed mana cost alone, {X} as 0, whether
  or not it has a target (Crackle with Power is {R}{R}): reads high. The free
  casts of Fierce Guardianship, Deflecting Swat, Force of Will and Force of
  Negation are not read, and a card that takes no mana (Pact of Negation;
  Gitaxian Probe, for 2 life) never counts: reads low.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import mana_engine_lib
from mana_engine_lib import (
    OPPONENTS_CONTROL_EIGHT_LANDS, AtMostOtherLands, Category, Copies, Fetch, Land, ManaDeck, ManaEngine,
    NeedsCommander, NeedsInHand, NeedsLand, NeedsOtherLands, NeedsOtherMana, OnlyFor, Rock, Tapped)

DECK = ManaDeck(
    deck_id="chain-ignition",
    commander="Vivi Ornitier",
    colours="UR",
    commander_cost="{1}{U}{R}",
    casts_commander=True,
    lands={
        "Island": Land("U", types="Basic Island"),
        "Mountain": Land("R", types="Basic Mountain"),
        "Steam Vents": Land("UR", types="Island Mountain", pays_life=True),
        "Turbulent Springs": Land("UR", OPPONENTS_CONTROL_EIGHT_LANDS, "Island Mountain"),
        "Sulfur Falls": Land("UR", NeedsLand("Island Mountain")),
        "Stormcarved Coast": Land("UR", NeedsOtherLands(2)),
        "Spirebluff Canal": Land("UR", AtMostOtherLands(2)),
        "Frostboil Snarl": Land("UR", NeedsInHand("Island Mountain")),
        "Training Center": Land("UR"),
        "Command Tower": Land("UR"),
        "Exotic Orchard": Land("UR"),
        "City of Brass": Land("UR"),
        "Mana Confluence": Land("UR"),
        "Shivan Reef": Land("URC"),
        "Fiery Islet": Land("UR"),
        "Riverglide Pathway // Lavaglide Pathway": Land("U", back="R"),
        "Riverpyre Verge": Land("R", richer=("UR", NeedsLand("Island Mountain"))),
        "Cascade Bluffs": Land("C", richer=("UR", NeedsOtherMana("UR"))),
        "Reflecting Pool": Land(Copies()),
        "Otawara, Soaring City": Land("U"),
        "Cavern of Souls": Land("C", only_for=OnlyFor("UR", "Wizard Creature"), placed_as_colourless=True),
        "Riptide Laboratory": Land("C"),
        "Sink into Stupor // Soporific Springs": Land("U", pays_life=True),
        "Pinnacle Monk // Mystic Peak": Land("R", pays_life=True),
        "Hydroelectric Specimen // Hydroelectric Laboratory": Land("U", pays_life=True),
        "Valakut Awakening // Valakut Stoneforge": Land("R", Tapped()),
        # The card finds a Swamp too: the deck has none.
        "Polluted Delta": Fetch("Island"),
    },
    rocks={
        "Mox Amber": Rock("{0}", "UR", needs=NeedsCommander(), published=Category.SPELLS),
        "Lotus Petal": Rock("{0}", "UR", once=True),
        "Sol Ring": Rock("{1}", "C C"),
        "Arcane Signet": Rock("{2}", "UR"),
        "Talisman of Creativity": Rock("{2}", "UR"),
        "Thought Vessel": Rock("{2}", "C"),
    },
    searches={},
    never_counted={"Mox Amber": "it makes no mana before a legendary creature is out"},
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
    ENGINE.main("Chain Ignition", DECK.commander)
