#!/usr/bin/env python3
"""Mana simulation for The White Forge (Gandalf the White, {3}{W}{W}), a
mono-white deck of artifacts that enter and leave the battlefield: the deck's
facts, played by mana_engine_lib.

A turn casts Sol Ring, Arcane Signet, The Mind Stone, White Auracite,
Archaeomancer's Map, Solemn Simulacrum and Forsaken Monument, in this order,
each at most once and from the mana the ones before it leave. Gandalf is never
cast: each of a turn's points is read as paying for his {3}{W}{W} or not, and so
are the other spells in the hand.

Stand-ins and floors (each fact below is read off its card's text but for
these):
- Minas Tirith ("enters tapped unless you control a legendary creature") always
  enters untapped: no creature is tracked. Reads high until one would be out.
- Urza's Saga makes {C} on three turns: the one it is played on, the next, and
  its third, when it is tapped in response to its last chapter ("Sacrifice after
  III.") and gone before a land can be played, so no land for that turn's drop
  or for Lotus Field. Its {C} is there for the turn's casts, all of them in that
  main phase. Its search (an artifact card of mana cost {0} or {1}: Sol Ring) is
  not read: low. Nor is a Construct token, which is no mana and would cost {2}
  and the Saga's tap: high on a turn that made one.
- Nykthos, Shrine to Nyx makes {C} alone; its devotion ability is not read:
  low.
- Lotus Field is played as the goldfish plays it: held until two other lands
  are out. It enters tapped and its trigger takes two of them, each tapped for
  its mana first, which counts that turn; it makes {W}{W}{W} from the next. The
  lands of the least mana go first, then by name. There Nykthos counts as two
  mana, for its other ability, and a {C} land as one, also beside Forsaken
  Monument, where it makes two. So beside the Monument a {C} land goes before a
  {W} land of a later name (Buried Ruin, Darksteel Citadel and Inventors' Fair
  before a Plains): the total reads low, the {W} does not. It goes after one of
  an earlier name (Reliquary Tower, Scavenger Grounds, Tyrite Sanctum, Urza's
  Saga and War Room after a Plains), as its two mana would have it. Nor does the
  Saga go first on its second turn, the last on which the Field can take it,
  though it would make {C} once more and a land that stays every turn: low.
- Elesh Norn, Mother of Machines would have Lotus Field's trigger happen twice
  as it enters: with four other lands out or more, four given up, not two; with
  two or three, all of them and the Field itself. She is never cast, so two are
  read: reads high on a turn she could be out.
- Forsaken Monument ("Whenever you tap a permanent for {C}, add an additional
  {C}") adds nothing to the {C} sources left unspent on the turn it is cast:
  reads low. Its {C} for each tap counts from the next turn, and at once for a
  card cast after it.
- Gandalf doubles the abilities that a legendary permanent or an artifact
  triggers as it enters or leaves. Here the Map and Solemn search once, also on
  a turn he could be out: reads low. His flash changes no mana, the same cost at
  another time.
- Archaeomancer's Map finds a "basic Plains card", declared as the land type
  Plains: the same while every Plains of the deck is basic
  (tests/test_mana_engine_lib.py fails on one that is not). Its first Plains is
  the turn's land drop when none was made. Its second ability (a land from the
  hand when an opponent has more lands) and Solemn's draw are not read: low.
- A search with no Plains left to find is not cast (owner-approved 2026-12-27).
  None shuffles the library (the cards say shuffle): the Plains nearest the
  bottom is taken and the other cards keep their order. Which way that reads is
  unknown.
- None of the seven cards a turn casts ever counts as a castable spell: reads
  low.
- No mulligan counts Forsaken Monument as a mana source (``never_counted``): it
  makes no mana itself, and adds to the taps of others.
- Nor does one count Lotus Field as a source (owner decision 2026-12-29): beside
  one other land it is held and makes nothing, and a hand with two others has
  its two sources without it. It is one of the five lands a kept hand may hold.
- The land drop and the cast have one order each, whatever colour or untapped
  mana the turn needs: read low. A land that would enter untapped goes before
  one that would not. Among the untapped, Plains, Ancient Den, Urza's Saga,
  Monumental Henge, Minas Tirith, Eiganjo, Nykthos, Inventors' Fair and Buried
  Ruin go in this order, then the other lands of {C}; among the tapped, the
  Henge, Lotus Field and Emeria.
- No other card is cast, so what the rest would add is not read (floors): the
  {C}{C} of Krark-Clan Ironworks for an artifact, Smothering Tithe's Treasures,
  and Tezzeret, Cruel Captain untapping an artifact; the lands and mana cards
  that Land Tax, Angel of the Ruins (plainscycling), Oswald Fiddlebender,
  Enlightened Tutor, Inventors' Fair, Tezzeret, Karn, the Great Creator (from
  outside the game or exile) and Path to Exile, aimed at a creature of ours,
  would find; and the cards drawn or looked at with Esper Sentinel, Ichor
  Wellspring, Skullclamp, The One Ring, Circuit Mender, Haliya, Guided by Light,
  Lembas, Mystic Forge, War Room, Minas Tirith and Monumental Henge.
- Three of these change the library's order or its cards besides: Mystic Forge
  exiles its top card or casts it, Lembas scries and shuffles itself in, and the
  Henge puts what it does not take of the top five on the bottom. Which way that
  reads is unknown.
- What would come back from the graveyard is not read (floors): an artifact
  with Myr Retriever, Junk Diver, Scrap Trawler, Buried Ruin, Loran, Disciple of
  History or Elena, Turk Recruit (a legendary land or a Saga too); Solemn with
  Emeria, the Sky Ruin, Portal to Phyrexia or Nim Deathmantle; a rock, the Map or
  a land with Sun Titan; Foundry Inspector with Teshar, Ancestor's Apostle.
- Nor are the second searches of the Map and Solemn (floors): entering again
  with Teleportation Circle, The Mind Stone (harnessed) and Appa, Steadfast
  Guardian, and Solemn alone with Ephemerate, Semester's End, Aang, Airbending
  Master and Avatar's Wrath; doubled by Panharmonicon and Elesh Norn, Mother of
  Machines; copied, as a rock would be, by Ultron, Artificial Malevolence.
- What would take mana cards of ours is not read: reads high. Farewell and
  Austere Command (all artifacts); Teferi's Protection and Clever Concealment
  (phased out until our next turn); the artifacts given to Arcbound Ravager,
  Oswald, the Ironworks and Threefold Thunderhulk; a land or a rock that
  Generous Gift is aimed at, and artifacts that Angel of the Ruins is; and the
  lands that Buried Ruin, Inventors' Fair, Tyrite Sanctum, Scavenger Grounds and,
  out of the hand, Eiganjo (channel) give up themselves.
- A rock that Teleportation Circle or The Mind Stone (harnessed) returns at the
  end step comes back untapped and could be tapped again that turn: not read:
  reads low.
- A castable spell is read by its printed mana cost, {X} as 0, whether or not it
  has a target: reads high, Walking Ballista and Hangarback Walker ({X}{X}) with
  no mana at all. What another card or way takes off a cost is not read: Foundry
  Inspector, Cloud Key, the improvise of Inspiring Statuary, the convoke of
  Clever Concealment, Haliya's warp ({W}), and the {2} to cast a card that Appa,
  Aang or Avatar's Wrath exiled: reads low.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mana_engine_lib
from mana_engine_lib import (
    AddsToTaps, Category, Goes, Land, LandSearch, ManaDeck, ManaEngine, NeedsLand, Rock, Rules, Tapped)

DECK = ManaDeck(
    deck_id="the-white-forge",
    colours="W",
    commander_cost="{3}{W}{W}",
    rules=Rules(searches_a_turn=None, searches_are_spells=False),
    lands={
        "Plains": Land("W", 3, types="Basic Plains"),
        "Ancient Den": Land("W", 3),
        "Eiganjo, Seat of the Empire": Land("W", 2),
        "Minas Tirith": Land("W", 2),
        "Monumental Henge": Land("W", 2, NeedsLand("Plains")),
        "Emeria, the Sky Ruin": Land("W", 1, Tapped()),
        "Lotus Field": Land("W W W", 1, Tapped(), gives_up=2),
        "Urza's Saga": Land("C", 4, types="Urza's Saga", turns=3),
        "Nykthos, Shrine to Nyx": Land("C", 3, given_up_as=2),
        "Buried Ruin": Land("C", 2),
        "Inventors' Fair": Land("C", 2),
        "Darksteel Citadel": Land("C", 0),
        "Reliquary Tower": Land("C", 0),
        "Scavenger Grounds": Land("C", 0, types="Desert"),
        "Tyrite Sanctum": Land("C", 0),
        "War Room": Land("C", 0),
    },
    rocks={
        "Sol Ring": Rock("{1}", "C C"),
        "Arcane Signet": Rock("{2}", "W"),
        "The Mind Stone": Rock("{1}{W}", "W"),
        "White Auracite": Rock("{2}{W}{W}", "W"),
        "Forsaken Monument": AddsToTaps("{5}", "C", published=Category.SPELLS),
    },
    searches={
        "Archaeomancer's Map": LandSearch("Plains", (Goes.HAND, Goes.HAND)),
        "Solemn Simulacrum": LandSearch("Basic", (Goes.TAPPED,)),
    },
    # The Monument last: a rock would else be cast before the searches.
    cast_order=("Sol Ring", "Arcane Signet", "The Mind Stone", "White Auracite", "Archaeomancer's Map",
                "Solemn Simulacrum", "Forsaken Monument"),
    never_counted={"Forsaken Monument": "it makes no mana itself"},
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
    ENGINE.main("The White Forge", "Gandalf the White")
