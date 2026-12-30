#!/usr/bin/env python3
"""Mana simulation for Hidden Legion (The Ur-Dragon, {4}{W}{U}{B}{R}{G}), a
five-colour changeling deck: the deck's facts, played by mana_engine_lib.

The Ur-Dragon is never cast: "engine ready" is a point of the turn that pays
for him with a changeling on the battlefield. Dragon spells are the Dragons
and every changeling. His eminence takes {1} off the others, not off himself;
Dragonlord's Servant and Morophon take theirs off him too.

Cavern of Souls makes {C}, or one mana of any colour for a creature spell of
its chosen type, Dragon here (the owner's reading): The Ur-Dragon, and each
creature with Dragon or changeling, read off the front half of the type line
and the card's text. For every other cost it is colourless, so it pays generic
right after {C}: for Nameless Inversion and Firdoch Core, changelings that are
no creature spells, for the rocks and land searches, and for each mana creature
but Three Tree Mascot. The colour figures count it as every colour: reads high
on a turn with no such spell to cast. Reads low once it has paid another card's
generic: until Three Tree Mascot has been cast, no payment looks ahead to the
next cost (from the Cavern, Plains and Mountain, Dragonlord's Servant takes the
Mountain and the Cavern, and Changeling Outcast's {B} waits a turn, where the
Plains could have paid). From then on every choice of the mana that pays stays
open (mana_engine_lib.Cards.pay).
Reflecting Pool copies any colour from it, for any spell, as the cards say.
A fetch land and a land search count the Cavern's five colours as made, though
no other spell gets them, so beside it no land they find brings a new colour:
reads low (Cavern, then Fabled Passage, Priest of Titania in the hand: every
basic land is as good, so it takes the last by name, a Swamp, which leaves the
Priest's {G} unpaid, where the Forest would have paid it).
The land drop counts the five colours too, so the Cavern is played before a
basic land, and, with its {C}, before Command Tower. On turn 1 a one-mana spell
that is no Dragon creature (Esper Sentinel, Swords to Plowshares, Path to
Exile, Worldly Tutor; Nameless Inversion, {B} after the eminence) then waits a
turn where the basic of its colour would have paid for it, and Changeling
Outcast is cast a turn earlier than off a basic of another colour. The net
reads low, slightly: a spell is castable on turn 1 in 32.8% of games, and in
33.7% with the Cavern placed as a land of no colour (100,000 games each,
measured on 2026-12-30).

Stand-ins and floors (each fact below is read off its card's text but for
these):
- No life is tracked: the shock lands' 2 is always paid, and the pain lands',
  the fetch lands', Mana Confluence's and City of Brass's is not counted. The
  {C} of the pain lands pays for nothing: no cost here asks for it.
- Reflecting Pool as the only land would make nothing, so the land drop ranks
  it with the lands that enter tapped (owner decision 2026-12-30), and among
  them by the usual terms: it makes no colour, so after each that brings one,
  and before a fetch land with nothing to find.
- Reflecting Pool is read once a turn, after the land drop: a land that a
  search puts out later that turn adds no type to an unspent Pool until the
  next (a floor: Swamp, Reflecting Pool and Forest, Three Visits finding
  Stomping Ground on turn 3 reads one {R}; the cards allow two).
- Path of Ancestry's scry, Boseiju's channel and Bonders' Enclave's draw are
  not read, nor is the Triomes' cycling.
- The library is not shuffled after a fetch land or a land search takes its
  land (the cards say shuffle): the other cards are drawn in the order they
  were dealt in.
- Fellwar Stone makes the five colours, whatever the opponents' lands.
- Three Tree Mascot and Manaweft Sliver read as printed (owner decision
  2026-12-27, question 8). The Mascot turns a mana into one of any colour, once
  a turn, with no tap, from the turn it is cast (``Conversion``), and no
  mulligan counts it as a mana source (``never_counted``; owner decision
  2026-12-29). The Sliver gives each Sliver creature on the battlefield, itself
  and every changeling creature among them, a tap for one mana of any colour
  (``GivesTap``): the Mascot, Morophon and the changelings this module casts,
  but for Firdoch Core, no creature. It reads low by each creature that is
  never cast here: Hatchery Sliver, Cloudshredder Sliver, Sinew Sliver,
  Predatory Sliver, Sliver Hivelord, Sliver Legion and Sliver Overlord, and the
  tokens of Springleaf Parade, Thrumming Hivepool and Maskwood Nexus; by the
  haste that cards never cast here give (Cloudshredder Sliver, the Hivepool);
  and by the creatures that the Nexus or Mirror Entity's ability makes Slivers.
- Wirewood Channeler's mana is all of one colour, chosen as it is spent. The
  engine's payment looks ahead neither for that colour nor for which mana
  pays, so it misses some legal sequences of a turn (mana_engine_lib.pay),
  but not once Three Tree Mascot has been cast, as above.
  With Plains, Island, Command Tower, two Forests, Priest of Titania, Elvish
  Archdruid and the Channeler out, Changeling Outcast's {B} is paid by the
  Tower, and the mana left makes {B} or {R}, not both: The Ur-Dragon is not
  payable beside the Outcast. (The cards: the Channeler's mana pays the {B} of
  both and the Tower the {R}.) The Channeler and Priest of Titania count the
  Elves of this deck only (the cards: every Elf on the battlefield; a floor).
- Bloom Tender counts the colours of the creature cards on the battlefield,
  itself among them, and of no other permanent (a floor). What a creature
  makes is read as the turn starts: an Elf or a colour that enters later that
  turn adds nothing to it (a floor).
- Firdoch Core makes its mana from the moment it is cast, and a mulligan counts
  it as a mana source where the hand can cast it, at {2} (the commander's
  eminence): assumed, the owner's to reverse (``never_counted``). Its {4}
  ability is not read.
- Mutable Explorer's Mutavault token, a land that makes {C}, is not counted (a
  floor). Realmwalker casts nothing from the top of the library.
- Morophon's chosen type is Dragon.
- No instant or sorcery is cast but the two land searches: the changeling
  Nameless Inversion stays in the hand, where it can be a castable spell, and
  is no changeling on the battlefield (owner-approved 2026-12-26).
- No other permanent is cast than the rocks, the mana creatures, the two cost
  reducers and the changelings, so what the rest would add is not read
  (floors), among it the mana of Smothering Tithe's Treasures and of Springleaf
  Parade's tokens, Risen Reef's lands, the haste of Cloudshredder Sliver and
  Thrumming Hivepool, Maskwood Nexus's types, and the cards that Phyrexian
  Arena and others draw.
- A castable spell is read by its mana cost and the discounts above alone.
  {X} is 0 (Springleaf Parade at {G}{G}: a legal cast that makes no token). No
  other cost is read (Champion of the Path's behold, Bitter Triumph's discard
  or life): reads high. Clever Concealment's convoke and Thrumming Hivepool's
  affinity are not read: reads low.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import mana_engine_lib
from mana_engine_lib import (
    Conversion, Copies, Creature, CreatureColours, Fetch, Figure, GivesTap, Goes, Land, LandSearch, ManaDeck,
    ManaEngine, OnlyFor, Rock, Tapped)

DECK = ManaDeck(
    deck_id="hidden-legion",
    commander="The Ur-Dragon",
    colours="WUBRG",
    commander_cost="{4}{W}{U}{B}{R}{G}",
    lands={
        "Plains": Land("W", types="Basic Plains"),
        "Island": Land("U", types="Basic Island"),
        "Swamp": Land("B", types="Basic Swamp"),
        "Mountain": Land("R", types="Basic Mountain"),
        "Forest": Land("G", types="Basic Forest"),
        "Indatha Triome": Land("WBG", Tapped(), "Plains Swamp Forest"),
        "Ketria Triome": Land("URG", Tapped(), "Forest Island Mountain"),
        "Raugrin Triome": Land("WUR", Tapped(), "Island Mountain Plains"),
        "Savai Triome": Land("WBR", Tapped(), "Mountain Plains Swamp"),
        "Zagoth Triome": Land("UBG", Tapped(), "Swamp Forest Island"),
        "Hallowed Fountain": Land("WU", types="Plains Island", pays_life=True),
        "Watery Grave": Land("UB", types="Island Swamp", pays_life=True),
        "Blood Crypt": Land("BR", types="Swamp Mountain", pays_life=True),
        "Stomping Ground": Land("RG", types="Mountain Forest", pays_life=True),
        "Temple Garden": Land("WG", types="Forest Plains", pays_life=True),
        "Godless Shrine": Land("WB", types="Plains Swamp", pays_life=True),
        "Sacred Foundry": Land("WR", types="Mountain Plains", pays_life=True),
        "Steam Vents": Land("UR", types="Island Mountain", pays_life=True),
        "Overgrown Tomb": Land("BG", types="Swamp Forest", pays_life=True),
        "Breeding Pool": Land("UG", types="Forest Island", pays_life=True),
        "Adarkar Wastes": Land("WUC"),
        "Battlefield Forge": Land("WRC"),
        "Karplusan Forest": Land("RGC"),
        "Llanowar Wastes": Land("BGC"),
        "Underground River": Land("UBC"),
        "Bonders' Enclave": Land("C"),
        "Boseiju, Who Endures": Land("G"),
        "Cavern of Souls": Land("C", only_for=OnlyFor("WUBRG", "Dragon Creature")),
        "Path of Ancestry": Land("WUBRG", Tapped()),
        "Command Tower": Land("WUBRG"),
        "Mana Confluence": Land("WUBRG"),
        "City of Brass": Land("WUBRG"),
        "Reflecting Pool": Land(Copies()),
        "Flooded Strand": Fetch("Plains Island"),
        "Fabled Passage": Fetch("Basic", untapped_from=4),
    },
    rocks={
        "Sol Ring": Rock("{1}", "C C"),
        "Arcane Signet": Rock("{2}", "WUBRG"),
        "Fellwar Stone": Rock("{2}", "WUBRG"),
    },
    searches={
        "Three Visits": LandSearch("Forest", (Goes.BATTLEFIELD,)),
        "Nature's Lore": LandSearch("Forest", (Goes.BATTLEFIELD,)),
    },
    creatures={
        "Priest of Titania": Creature("G", per="Elf"),
        "Elvish Archdruid": Creature("G", per="Elf"),
        "Wirewood Channeler": Creature("WUBRG", per="Elf", one_colour=True),
        "Bloom Tender": CreatureColours(),
        "Three Tree Mascot": Creature("", converts=Conversion("{1}", "WUBRG", taps=False)),
        "Manaweft Sliver": GivesTap("WUBRG", "Sliver"),
    },
    discounted="Dragon",
    eminence="{1}",
    reducers={
        "Dragonlord's Servant": "{1}",
        "Morophon, the Boundless": "{W}{U}{B}{R}{G}",   # its chosen type is Dragon
    },
    deploys="Changeling",
    deployed_mana={"Firdoch Core": "WUBRG"},
    never_counted={"Three Tree Mascot": "it changes the colour of a mana and makes none"},
    figures={
        "changelings_by_turn": Figure.KIND_OUT,
        "ur_castable_by_turn": Figure.COMMANDER_NOW,
        "engine_ready_by_turn": Figure.COMMANDER_AND_KIND,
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
    ENGINE.main("Hidden Legion", DECK.commander)
