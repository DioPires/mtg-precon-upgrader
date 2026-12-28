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
- Agadeem, the Undercrypt never pays its 3 life, so it always enters tapped, a
  kept reading: reads low.
- Turbulent Fen enters untapped with two other lands out, a kept stand-in for
  "unless your opponents control eight or more lands" (the goldfish's table
  reads the fourth land). Reads high or low.
- Agadeem's Awakening and Hagra Mauling are played as the lands on their backs
  alone and are never castable spells: reads low.
- Darkbore Pathway is played as one face for the game: the one whose colour the
  lands out do not make then (Twilight Mire makes both; the rocks and the
  creatures are not counted), the front, {B}, when they lack both or neither.
  Beside Urborg and a land of green too, though its back would make {B} or
  {G}: reads low.
- Urborg, Tomb of Yawgmoth ("Each land is a Swamp in addition to its other
  land types."): every land out makes {B} beside its own mana from the turn
  Urborg enters, and one that makes only {C} makes {B} alone (no cost here asks
  for {C}). Woodland Cemetery and Castle Locthwain see those Swamps. A search
  reads printed types, and no land becomes basic.
- Dryad Arbor makes no mana the turn it enters and is no tapped land drop. A
  search counts it at once, as a land of green, beside Urborg of black too. In
  the land drop it has the place of any land of one colour, by its name before
  Boseiju and before a Castle Locthwain that would enter untapped, each of which
  would make a mana that turn. Reads low that turn and high the next: before
  Boseiju no mana, then two; after it one, then one.
- Beside Urborg, Dryad Arbor's place in the land drop does not count the {B} it
  would make there (``placed_ungranted``), a kept reading: Takenuma and a Swamp
  go before it. Counted, it would go before them, with the Forest and Boseiju.
  Reads high the turn it waits (the Swamp makes a mana at once) and low the
  next.
- The land drop has one order, whatever a land's mana would be worth that
  turn: Verdant Catacombs; Urborg; an untapped land of both colours, the
  Pathway among them, its face chosen as it is played; a Forest or Boseiju
  beside Urborg; any other untapped land of one colour; an untapped land of no
  colour; then the tapped ones, those of both colours first; among equals the
  later name. So Takenuma goes before a Swamp and a Swamp before a Forest, a
  land that gains only {B} from Urborg keeps its place, and so does Dryad
  Arbor. Blooming Marsh can wait for other lands of both colours and then enter
  tapped: reads low.
- Verdant Catacombs is cracked as it is played, never kept as a Swamp beside
  Urborg (reads low), for Overgrown Tomb while at most two lands are out, else
  for the basic land of the colour fewer lands make (the Swamp on a tie, the
  Forest always beside Urborg), else for the Swamp or Forest card nearest to
  the library's bottom. The land enters as its own text says.
- Sakura-Tribe Elder and Simulacrum Shaper find the basic land of the colour
  fewer lands make, in the same way, or the other when none is left, and stay
  in the hand while the library holds no basic land. The Elder is sacrificed as
  it is cast. Neither they nor the Catacombs count The Soul Stone's {B} or what
  the creatures make: beside the Stone black can read higher and green lower.
  The library is not shuffled after any of the three: direction unknown.
- A mulligan counts as mana sources the lands, the two rocks, Llanowar Elves
  and Birds of Paradise, whether or not the hand can cast them (a Swamp and the
  Birds are kept); the Elder, the Shaper and the altars are none. A hand of
  seven lands is kept.
- The Elves, the Birds, the Elder and the Shaper never count as castable spells
  while they are in the hand: reads low.
- Undergrowth Stadium always enters untapped ("unless you have two or more
  opponents"): a four-player game.
- Life is not tracked: Overgrown Tomb's 2 life is always paid, so it enters
  untapped, Birthing Pod's {G/P} is 2 life and no mana, and what Verdant
  Catacombs, Llanowar Wastes and Nurturing Peatland take is not counted: reads
  high, slightly. The {C} that Llanowar Wastes can make instead is not read:
  no cost here asks for {C}, and a mana of either colour pays what {C} would.
  Neutral, but for the damage it would save.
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
    AtMostOtherLands, Category, Creature, Fetch, Goes, Land, LandSearch, ManaDeck, ManaEngine, NeedsLand,
    NeedsOtherLands, Rock, Rules, ScarcestColour, Tapped)

DECK = ManaDeck(
    deck_id="eternal-harvest",
    colours="BG",
    commander_cost="{2}{B}{G}",
    rules=Rules(most_lands=7, searches_a_turn=2, searches_are_spells=False),
    # In the land drop a land of both colours goes before a Forest that is a
    # Swamp too (1), Urborg before both (4), and a land of {C}, which makes {B}
    # beside Urborg, after every other land of black there (-1).
    lands={
        "Swamp": Land("B", 0, types="Basic Swamp"),
        "Forest": Land("G", 0, types="Basic Forest"),
        "Takenuma, Abandoned Mire": Land("B", 0),
        "Boseiju, Who Endures": Land("G", 0),
        "Dryad Arbor": Land("G", 0, types="Forest Dryad", creature=True, placed_ungranted=True),
        "Castle Locthwain": Land("B", 0, NeedsLand("Swamp")),
        "Bojuka Bog": Land("B", 0, Tapped()),
        "Crypt of Agadeem": Land("B", 0, Tapped()),
        "Agadeem's Awakening // Agadeem, the Undercrypt": Land("B", 0, Tapped()),
        "Hagra Mauling // Hagra Broodpit": Land("B", 0, Tapped()),
        "Command Tower": Land("BG", 1),
        "Llanowar Wastes": Land("BG", 1),
        "Nurturing Peatland": Land("BG", 1),
        "Overgrown Tomb": Land("BG", 1, types="Swamp Forest"),
        "Twilight Mire": Land("BG", 1),
        "Undergrowth Stadium": Land("BG", 1),
        "Darkbore Pathway": Land("B", 1, back="G"),
        "Blooming Marsh": Land("BG", 1, AtMostOtherLands(2)),
        "Deathcap Glade": Land("BG", 1, NeedsOtherLands(2)),
        "Turbulent Fen": Land("BG", 1, NeedsOtherLands(2), "Swamp Forest"),
        "Underground Mortuary": Land("BG", 1, Tapped(), "Swamp Forest"),
        "Vernal Fen": Land("BG", 1, NeedsLand("Basic", 2), "Swamp Forest"),
        "Woodland Cemetery": Land("BG", 1, NeedsLand("Swamp Forest")),
        "Hall of Echoes": Land("C", -1),
        "High Market": Land("C", -1),
        "Phyrexian Tower": Land("C", -1),
        "Volrath's Stronghold": Land("C", -1),
        "Urborg, Tomb of Yawgmoth": Land("B", 4, grants=("Swamp", "B")),
        "Verdant Catacombs": Fetch("Swamp Forest", 10, choice=ScarcestColour(early=("Overgrown Tomb",), rocks=False)),
    },
    rocks={
        "Sol Ring": Rock("{1}", "C C"),
        "The Soul Stone": Rock("{1}{B}", "B"),
    },
    searches={
        "Sakura-Tribe Elder": LandSearch("Basic", (Goes.TAPPED,), choice=ScarcestColour(early=(), rocks=False)),
        "Simulacrum Shaper": LandSearch("Basic", (Goes.TAPPED,), choice=ScarcestColour(early=(), rocks=False)),
    },
    creatures={
        "Llanowar Elves": Creature("G", keeps=True, castable=False, published=Category.ROCKS),
        "Birds of Paradise": Creature("BG", keeps=True, castable=False, published=Category.ROCKS),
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
