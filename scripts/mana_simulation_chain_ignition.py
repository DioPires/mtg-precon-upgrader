#!/usr/bin/env python3
"""Mana simulation for Chain Ignition (Vivi Ornitier, {1}{U}{R}), a blue-red
deck of noncreature spells: the deck's facts, played by mana_engine_lib.

A turn casts Mox Amber, the other rocks in the order written, each when the
mana is there, then Vivi, once a game, from the mana the rocks leave: in some
games a turn after the published one, the first that could pay for her. The
other spells in the hand are read as payable or not.

Stand-ins and floors (each fact below is read off its card's text but for
these):
- Cascade Bluffs makes {C}, or one mana of {U} or {R} while another source of
  one (a land, a rock, Mox Amber beside Vivi) is out and untapped as the
  turn's cards begin to be cast (the card: {C}, or two mana for one of {U} or
  {R} paid in). Reads low: the second mana's colour, and a source that comes
  later in the turn.
- Cavern of Souls makes {C} alone: its mana of any colour is for creature
  spells of one chosen type. Reads low: Vivi is a Wizard, as are others here.
  Reflecting Pool copies those colours all the same, as the card says.
- Riverpyre Verge and Cascade Bluffs are placed in the land drop as lands of
  both colours, and Polluted Delta counts them as such, also while they make
  {R} or {C} alone: before an Island that would open their colours.
- Riverglide Pathway // Lavaglide Pathway makes {U} or {R} each turn (the card:
  the colour of the face it was played as): reads high.
- Turbulent Springs enters untapped with three other lands out (the card: with
  eight or more lands among the opponents). Training Center enters untapped
  (three opponents). Exotic Orchard makes {U} or {R} whatever the opponents'
  lands: reads high.
- Life is not tracked: the 3 life of Soporific Springs, Mystic Peak and
  Hydroelectric Laboratory is always paid, so they enter untapped, as Steam
  Vents does for 2, and what City of Brass, Mana Confluence, Shivan Reef,
  Fiery Islet, the Delta and the Talisman take is not counted: reads high,
  slightly.
- The {C} that Shivan Reef and the Talisman can make instead is not read: no
  cost here asks for {C}.
- Polluted Delta is cracked as it is played, for Steam Vents with two lands or
  fewer out, else for a basic Island while the lands that make {U} are no more
  than those that make {R}, else, a kept reading, for the land it can find
  nearest to the library's bottom, basic or not. The library is not shuffled
  afterwards.
- The four spell // land cards are played as lands, after every other land,
  and are never read as castable spells: reads low.
- Lotus Petal is used up on the turn it is drawn: reads low on later turns.
- Mox Amber makes mana beside Vivi alone, not beside the deck's other
  legendary creatures and Jace (reads low), and Vivi, once cast, never leaves
  (reads high). A mulligan does not count the Mox as a mana source, and the
  published composition counts it among the spells.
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
    AtMostOtherLands, Category, Copies, Fetch, Land, ManaDeck, ManaEngine, NeedsCommander, NeedsInHand, NeedsLand,
    NeedsOtherLands, NeedsOtherMana, Rock, Rules, ScarcestColour, Tapped)

DECK = ManaDeck(
    deck_id="chain-ignition",
    colours="UR",
    commander_cost="{1}{U}{R}",
    casts_commander=True,
    rules=Rules(most_lands=7, searches_a_turn=1, searches_are_spells=False),   # no search: the last two say nothing
    lands={
        "Island": Land("U", 0, types="Basic Island"),
        "Mountain": Land("R", 0, types="Basic Mountain"),
        "Steam Vents": Land("UR", 0, types="Island Mountain"),
        "Turbulent Springs": Land("UR", 0, NeedsOtherLands(3), "Island Mountain"),
        "Sulfur Falls": Land("UR", 0, NeedsLand("Island Mountain")),
        "Stormcarved Coast": Land("UR", 0, NeedsOtherLands(2)),
        "Spirebluff Canal": Land("UR", 0, AtMostOtherLands(2)),
        "Frostboil Snarl": Land("UR", 0, NeedsInHand("Island Mountain")),
        "Training Center": Land("UR", 0),
        "Command Tower": Land("UR", 0),
        "Exotic Orchard": Land("UR", 0),
        "City of Brass": Land("UR", 0),
        "Mana Confluence": Land("UR", 0),
        "Shivan Reef": Land("UR", 0),
        "Fiery Islet": Land("UR", 0),
        "Riverglide Pathway // Lavaglide Pathway": Land("UR", 0),
        "Riverpyre Verge": Land("R", 0, richer=("UR", NeedsLand("Island Mountain")), placed_as="UR"),
        "Cascade Bluffs": Land("C", 0, richer=("UR", NeedsOtherMana("UR")), placed_as="UR"),
        "Reflecting Pool": Land(Copies(), 0),
        "Otawara, Soaring City": Land("U", 0),
        "Cavern of Souls": Land("C", 0, could="UR"),
        "Riptide Laboratory": Land("C", 0),
        # Played after every other land; tapped, the Stoneforge stands below its fellows at the same rank.
        "Sink into Stupor // Soporific Springs": Land("U", -10),
        "Pinnacle Monk // Mystic Peak": Land("R", -10),
        "Hydroelectric Specimen // Hydroelectric Laboratory": Land("U", -10),
        "Valakut Awakening // Valakut Stoneforge": Land("R", 0, Tapped()),
        # Played before every other land. The card finds a Swamp too: the deck has none.
        "Polluted Delta": Fetch("Island", 10, choice=ScarcestColour(early=("Steam Vents",))),
    },
    rocks={
        "Mox Amber": Rock("{0}", "UR", needs=NeedsCommander(), keeps=False, published=Category.SPELLS),
        "Lotus Petal": Rock("{0}", "UR", once=True),
        "Sol Ring": Rock("{1}", "C C"),
        "Arcane Signet": Rock("{2}", "UR"),
        "Talisman of Creativity": Rock("{2}", "UR"),
        "Thought Vessel": Rock("{2}", "C"),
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
    ENGINE.main("Chain Ignition", "Vivi Ornitier")
