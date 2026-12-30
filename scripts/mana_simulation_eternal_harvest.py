#!/usr/bin/env python3
"""Mana simulation for Eternal Harvest (Meren of Clan Nel Toth, {2}{B}{G}), a
black and green graveyard deck: the deck's facts, played by mana_engine_lib.

A turn casts Sol Ring, The Soul Stone, Llanowar Elves, Birds of Paradise,
Sakura-Tribe Elder and Simulacrum Shaper, in this order, each at most once and
from the mana the ones before it leave. Meren is never cast: each of a turn's
points is read as paying for her {2}{B}{G} or not, and so are the other spells
in the hand.

Stand-ins and floors (each fact below is read off its card's text but for
these):
- Twilight Mire ("{T}: Add {C}. {B/G}, {T}: Add {B}{B}, {B}{G}, or {G}{G}.")
  is one free {B} or {G}, a kept reading: reads high (with no other mana of
  either colour it makes {C} alone) or low (with a {B} it would make {G}{G}).
- Turbulent Fen enters untapped with three other lands out, a stand-in for
  "unless your opponents control eight or more lands". Reads high or low.
- Agadeem's Awakening and Hagra Mauling are played as the lands on their backs
  alone; in the hand each is a castable spell too.
- Darkbore Pathway is played as one face for the game: the one whose colour the
  lands out do not make then (Twilight Mire makes both; the rocks and the
  creatures are not counted) or, when they lack both or neither, the one whose
  colour fewer of the hand's other lands make, else the front, {B} (owner
  decision 2026-12-30). The hand's spells are not read; nor, beside Urborg and a
  land of green, that the back would make {B} or {G}. Both read low.
- Urborg, Tomb of Yawgmoth ("Each land is a Swamp in addition to its other
  land types."): every land out makes {B} beside its own mana from the turn
  Urborg enters, and one that makes only {C} makes {B} alone (no cost here asks
  for {C}). Woodland Cemetery and Castle Locthwain see those Swamps. A search
  reads printed types, and no land becomes basic.
- Dryad Arbor makes no mana the turn it enters and is no tapped land drop. The
  land drop and Verdant Catacombs place it with the lands that enter tapped.
  Once out it counts at once as a land of green, beside Urborg of black too.
- The land drop goes by what a land would make on the board as it stands
  (``mana_engine_lib.LandPlace``), whatever the turn needs. The place of Urborg
  does not count the {B} it brings the others. Blooming Marsh can wait for other
  untapped lands of both colours and then enter tapped: reads low.
- Verdant Catacombs is cracked as it is played, never kept as a Swamp beside
  Urborg (reads low): for a land that makes mana that turn, of those the one of
  the most colours that no land out makes, then one that costs no life. So with
  neither colour out it takes Overgrown Tomb before a basic land, and with one
  of them out a basic land of the other before the Tomb. The land enters as its
  own text says.
- Sakura-Tribe Elder and Simulacrum Shaper find the basic land of a colour that
  no land out makes, else the Swamp, or beside Urborg the Forest, which makes
  both colours there; and stay in the hand while the library holds no basic
  land. The Elder is sacrificed as it is cast. Neither they nor the Catacombs
  count The Soul Stone's {B} or what the creatures make: beside the Stone black
  can read higher and green lower. The library is not shuffled after any of the
  three: direction unknown.
- The altars are not played, so a mulligan counts neither as a mana source:
  reads low.
- Undergrowth Stadium always enters untapped ("unless you have two or more
  opponents"): a four-player game.
- Life is not tracked: the 2 life of Overgrown Tomb and the 3 of Agadeem, the
  Undercrypt are always paid, so they enter untapped, Birthing Pod's {G/P} is 2
  life and no mana, and what Verdant Catacombs, Llanowar Wastes and Nurturing
  Peatland take is not counted: reads high, slightly. The {C} that Llanowar
  Wastes can make instead pays for nothing: no cost here asks for {C}, and a
  mana of either colour pays what {C} would. Neutral, but for the damage it would save.
- No other card is cast, so the mana and the cards that the rest would add are
  not read (floors): the mana of Ashnod's Altar, Phyrexian Altar and Priest of
  Forgotten Gods for the creatures they sacrifice, that of the creature tokens
  beside Insidious Roots, the Treasures of Black Market Connections, Teval's
  Judgment and Warren Soultrader, the haste that Tyvar, Jubilant Brawler and
  Lightning Greaves would lend the Elves, the Birds and Dryad Arbor and the
  untap of the first, and the cards that others draw.
- Nor is what they, and lands used for more than mana, would do to the library
  and to the creatures that make mana or search. Direction unknown but where
  said:
  - A search takes a card out and shuffles: into the hand Diabolic Intent and
    Emeritus of Woe (its other half is Demonic Tutor), into the graveyard Entomb
    and Buried Alive, onto the battlefield Birthing Pod and Fiend Artisan. Each
    can take the Elves, the Birds, the Elder or the Shaper, and each but the Pod
    Dryad Arbor.
  - Cards of the library are milled: Overlord of the Balemurk, Tyvar, Altar of
    Dementia, Takenuma discarded. Surveil, Underground Mortuary and Grave
    Researcher, can put the next draw into the graveyard.
  - Volrath's Stronghold puts a creature card on top: the next draw.
  - Those creature cards come back, the Elder and the Shaper for another land:
    onto the battlefield by Meren, The Soul Stone, Reanimate (Grave Researcher's
    other half too), Animate Dead, Victimize, Living Death, Agadeem's Awakening,
    Mikaeus's undying, Avacyn and, but for the Shaper, Tyvar; into the hand by
    Meren, Overlord of the Balemurk, Takenuma discarded and Eternal Witness,
    which returns a land too.
  - They leave the battlefield, to the cards that sacrifice a creature, The Soul
    Stone, which is harnessed by exiling one, Living Death, Toxic Deluge and
    Skullclamp; Braids, Arisen Nightmare may take a land,
    and Greater Good, Yawgmoth and Plaguecrafter lands of the hand. The mana
    they would have made later is counted: reads high.
- What the lands do beside making one mana is not read (floors): Crypt of
  Agadeem's {B} for each black creature card in the graveyard, Phyrexian
  Tower's {B}{B} for a creature sacrificed, the card of Castle Locthwain and of
  Nurturing Peatland, the copy Hall of Echoes becomes, what Boseiju does when
  discarded.
- A castable spell is read by the printed mana cost of its front half alone,
  {X} as 0 (Walking Ballista's {X}{X} is castable with no mana at all), whether
  or not it has a target or its other costs can be paid (Reanimate, Diabolic
  Intent's sacrifice): reads high. A cost with another way to be paid is read
  as printed (Deadly Rollick, free beside a commander; Overlord of the
  Balemurk's impending {1}{B}): reads low.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mana_engine_lib
from mana_engine_lib import (
    OPPONENTS_CONTROL_EIGHT_LANDS, AtMostOtherLands, Creature, Fetch, Goes, Land, LandSearch, ManaDeck, ManaEngine,
    NeedsLand, NeedsOtherLands, Rock, Tapped)

DECK = ManaDeck(
    deck_id="eternal-harvest",
    colours="BG",
    commander_cost="{2}{B}{G}",
    lands={
        "Swamp": Land("B", types="Basic Swamp"),
        "Forest": Land("G", types="Basic Forest"),
        "Takenuma, Abandoned Mire": Land("B"),
        "Boseiju, Who Endures": Land("G"),
        "Dryad Arbor": Land("G", types="Forest Dryad", creature=True),
        "Castle Locthwain": Land("B", NeedsLand("Swamp")),
        "Bojuka Bog": Land("B", Tapped()),
        "Crypt of Agadeem": Land("B", Tapped()),
        "Agadeem's Awakening // Agadeem, the Undercrypt": Land("B", pays_life=True),
        "Hagra Mauling // Hagra Broodpit": Land("B", Tapped()),
        "Command Tower": Land("BG"),
        "Llanowar Wastes": Land("BGC"),
        "Nurturing Peatland": Land("BG"),
        "Overgrown Tomb": Land("BG", types="Swamp Forest", pays_life=True),
        "Twilight Mire": Land("BGC"),
        "Undergrowth Stadium": Land("BG"),
        "Darkbore Pathway": Land("B", back="G"),
        "Blooming Marsh": Land("BG", AtMostOtherLands(2)),
        "Deathcap Glade": Land("BG", NeedsOtherLands(2)),
        "Turbulent Fen": Land("BG", OPPONENTS_CONTROL_EIGHT_LANDS, "Swamp Forest"),
        "Underground Mortuary": Land("BG", Tapped(), "Swamp Forest"),
        "Vernal Fen": Land("BG", NeedsLand("Basic", 2), "Swamp Forest"),
        "Woodland Cemetery": Land("BG", NeedsLand("Swamp Forest")),
        "Hall of Echoes": Land("C"),
        "High Market": Land("C"),
        "Phyrexian Tower": Land("C"),
        "Volrath's Stronghold": Land("C"),
        "Urborg, Tomb of Yawgmoth": Land("B", grants=("Swamp", "B")),
        "Verdant Catacombs": Fetch("Swamp Forest"),
    },
    rocks={
        "Sol Ring": Rock("{1}", "C C"),
        "The Soul Stone": Rock("{1}{B}", "B"),
    },
    searches={
        "Sakura-Tribe Elder": LandSearch("Basic", (Goes.TAPPED,)),
        "Simulacrum Shaper": LandSearch("Basic", (Goes.TAPPED,)),
    },
    creatures={
        "Llanowar Elves": Creature("G"),
        "Birds of Paradise": Creature("BG"),
    },
    cast_order=("Sol Ring", "The Soul Stone", "Llanowar Elves", "Birds of Paradise", "Sakura-Tribe Elder",
                "Simulacrum Shaper"),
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
    ENGINE.main("Eternal Harvest", "Meren of Clan Nel Toth")
