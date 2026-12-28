#!/usr/bin/env python3
"""Mana simulation for Verdant Tide (Eladamri, Korvecdal, {1}{G}{G}), a
mono-green Elf deck: the deck's facts, played by mana_engine_lib.

A turn casts the cards of ``cast_order``, each at most once and from the mana
the ones before it leave. A mana creature makes mana from the turn after it is
cast. He is never cast: each of a turn's points is read as paying for him or
not, and so are the other spells in the hand.

Delighted Halfling makes {C}, or one mana of any colour, {G} here, for a
legendary spell: Eladamri, Marwyn, Necklace of Girion, and those in the hand,
read off the front half of the type line. For every other cost, each other mana
card's among them, it is colourless, so it pays generic right after {C} (owner
decision 9, 2026-12-28). The {G} figures count it as {G}: reads high on a turn
with no legendary spell to cast. Spent on another card's generic it costs a
later payment nothing: the {G} it leaves pays all that it pays. But Marwyn's
{G} takes any other {G} first, and no payment looks ahead to the next cost: the
Halfling's mana can be what is left, which pays no {G} of Cultivate or
Skyshroud Claim after her (from Sol Ring, two lands that make {C}, a Forest and
the Halfling, Marwyn leaves {C}{C} and the Halfling's mana: no Cultivate).
Reads low.

``creature_on_top_by_turn``: the games in which the library's top card at the
end of the turn, the card the next turn draws, is a creature card by its front
half (Disciple of Freyalise counts, though it is played as its land; Growing
Rites of Itlimoc does not). Eladamri: "You may cast creature spells from the
top of your library." The figure does not ask whether he is out or the card is
payable (reads high as a chance to cast one), nor is a card ever cast off the
top (reads low for the mana creatures among them).

The land drop: an untapped land before a tapped one; of the untapped, a
Snow-Covered Forest, Nykthos, another land that makes {G}, Three Tree City and
Rogue's Passage, Wirewood Lodge; of the tapped, The Shire first. Equals go by
name, the later first. A paid mulligan bottoms lands by the same order. The
tapped-land-drop figure reads the turn's land drop, never a land a search put
onto the battlefield beside it.

Stand-ins and floors (each fact below is read off its card's text but for
these):
- The Shire always enters tapped: a legendary creature (Eladamri, Marwyn) is
  not read for it. Reads low.
- Nykthos, Shrine to Nyx makes one {G}, for its {C} and its devotion ability
  together: reads high with few green symbols out, low with many.
- Elven Passage and Fabled Passage stand as untapped lands that make {G} and
  are never cracked. The cards find a basic land, and it enters tapped unless
  an Elf is out or in the hand (Elven Passage) or four lands are out (Fabled
  Passage): reads high, slightly for the first, on the first three lands for
  the second, and with no Forest left. The Forest stays in the library, where
  a search can find it and a draw or the top card can be it.
- Garden of Freyalise always enters untapped: the 3 life is always paid. Life
  is not tracked, Elven Passage's 1 included: reads high, slightly. The card is
  played as its land alone: Disciple of Freyalise is never a castable spell
  (reads low).
- Three Tree City makes {C}: its {2} ability, a mana for each creature of the
  chosen type, is not read. Wirewood Lodge makes {C}: "{G}, {T}: Untap target
  Elf", a mana creature tapped twice, is not read. Both read low. Rogue's
  Passage and Path of Ancestry do nothing else for mana; Oran-Rief's counters
  are not read (Marwyn's power).
- The scry 1 of Path of Ancestry, when its mana is spent on a creature spell
  that shares a creature type with Eladamri (each Elf here), is not read: it
  could put the top card on the bottom, which changes the later draws and the
  top card. Which way that reads is not established.
- Priest of Titania and Elvish Archdruid make {G}{G} whatever Elves are out,
  for "{G} for each Elf", which counts itself: reads high alone, low beside two
  other Elves or more (the opponents' too, for the Priest).
- Marwyn, the Nurturer makes one {G}, her printed power: her counters for each
  Elf that enters, the counters of Necklace of Girion and Oran-Rief, and what
  the deck's other cards add to her power (Elvish Archdruid, Imperious Perfect,
  Skullclamp and others) are not read. Reads low.
- Circle of Dreams Druid counts the mana creatures out, herself among them: not
  the deck's other creatures, its tokens or Badgermole Cub's land creature. The
  count is read at the turn's first point: a mana creature cast later that turn
  adds nothing to a Druid still unspent (three Forests and the Druid, Llanowar
  Elves cast on turn 4: three mana left; the cards allow four, which pay
  Skyshroud Claim). Reads low.
- Badgermole Cub adds nothing the turn it is cast (its land creature has haste
  and could be tapped for a mana more); from the next turn, one {G} for its
  land creature and one for each other mana creature, always tapped for mana.
  Reads low.
- A mulligan counts as mana sources, beside the lands and the two rocks, five
  of the nine mana creatures (``keeps``; owner decision 2026-12-22), whether or
  not the hand can cast them: a Forest and Elvish Archdruid are kept, and so
  are two creatures and no land. All nine are published among the rocks, and
  none counts as a castable spell; nor does a land search.
- A castable spell is read by the printed mana cost of its front half alone,
  {X} as 0, whether or not it has a target or its other costs can be paid. High:
  Champions of the Perfect, with no Elf to behold and exile; Finale of
  Devastation and Nature's Rhythm, at {G}{G}. Low: what costs less by its own
  text or another's (affinity for Forests on Sapling Nursery, convoke on
  Selfless Safewright, of which the Halfling, a green creature, could pay one
  {G}, The Great Henge's reduction, Radagast of Rhosgobel's for the first
  creature spell of a turn), and what the graveyard allows (Nature's Rhythm's
  harmonize, Timeless Witness's eternalize).
- No other card is cast, so what the rest would add is not read (floors): the
  mana of The Great Henge, Heritage Druid, Elven Chorus ("Creatures you control
  have '{T}: Add one mana of any color.'"), Verdant Kraken's Tentacles and the
  land Growing Rites of Itlimoc transforms into; the untapping of Quirion
  Ranger, Wirewood Symbiote, Formidable Speaker and Dionus; the haste that
  Lightning Greaves would give a mana creature; the land that Shigeki puts out;
  the permanents Cloudstone Curio returns to be cast again; the creature that
  Eladamri's own ability puts onto the battlefield; the cards that others find,
  return or draw.
- The library is not shuffled after a search, and only the turn's draw and the
  four land searches take cards from it. Which way that reads, for the draws
  and the top card, is not established. Beside the scry and the two Passages
  above, the deck's cards that would change the library or its order:
  - Sensei's Divining Top puts the top three back in any order; it draws a card
    and goes on top itself.
  - Worldly Tutor finds a creature card, shuffles and puts it on top.
  - Formidable Speaker, Nature's Rhythm and Finale of Devastation find a
    creature card and shuffle.
  - Vivien Reid and Growing Rites of Itlimoc look at the top four, may take one
    (a creature card; for Vivien, or a land) and put the rest on the bottom.
  - Shigeki reveals the top four, may put a land of them onto the battlefield
    and puts the rest into the graveyard.
  - Worldspine Wurm, put into a graveyard, is shuffled into the library.
  - Eladamri and Elven Chorus let creature spells be cast off the top;
    Eladamri's own ability can put a creature card from there onto the
    battlefield.
  - Skullclamp, Guardian Project, Glimpse of Nature, Disciple of Freyalise,
    Garruk's Uprising, The Great Henge, Leaf-Crowned Visionary and Champions of
    the Perfect draw cards.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mana_engine_lib
from mana_engine_lib import (
    Category, Creature, Figure, Goes, Land, LandSearch, ManaDeck, ManaEngine, OnlyFor, Rock, Rules, Tapped)

DECK = ManaDeck(
    deck_id="verdant-tide",
    commander="Eladamri, Korvecdal",
    colours="G",
    commander_cost="{1}{G}{G}",
    rules=Rules(most_lands=7, searches_a_turn=4, searches_are_spells=False),
    lands={
        "Snow-Covered Forest": Land("G", 3, types="Basic Forest"),
        "Nykthos, Shrine to Nyx": Land("G", 1),
        "Disciple of Freyalise // Garden of Freyalise": Land("G", 0),
        "Elven Passage": Land("G", 0),
        "Fabled Passage": Land("G", 0),
        "Three Tree City": Land("C", 1),
        "Rogue's Passage": Land("C", 1),
        "Wirewood Lodge": Land("C", 0),
        "The Shire": Land("G", 2, Tapped()),
        "Path of Ancestry": Land("G", 0, Tapped()),
        "Oran-Rief, the Vastwood": Land("G", 0, Tapped()),
    },
    rocks={
        "Sol Ring": Rock("{1}", "C C"),
        "Necklace of Girion": Rock("{2}{G}", "G"),
    },
    searches={
        "Nature's Lore": LandSearch("Forest", (Goes.BATTLEFIELD,)),
        "Three Visits": LandSearch("Forest", (Goes.BATTLEFIELD,)),
        "Cultivate": LandSearch("Basic", (Goes.TAPPED, Goes.HAND)),
        "Skyshroud Claim": LandSearch("Forest", (Goes.BATTLEFIELD, Goes.BATTLEFIELD)),
    },
    creatures={
        "Llanowar Elves": Creature("G", keeps=True, castable=False, published=Category.ROCKS),
        "Elvish Mystic": Creature("G", keeps=True, castable=False, published=Category.ROCKS),
        "Delighted Halfling": Creature("C", only_for=OnlyFor("G", "Legendary", counted=True),
                                       keeps=True, castable=False, published=Category.ROCKS),
        "Priest of Titania": Creature("G G", keeps=True, castable=False, published=Category.ROCKS),
        "Elvish Archdruid": Creature("G G", keeps=True, castable=False, published=Category.ROCKS),
        # The count holds the Cub itself, which stands for its land creature.
        "Badgermole Cub": Creature("G", per="Creature", castable=False, published=Category.ROCKS),
        "Llanowar Tribe": Creature("G G G", castable=False, published=Category.ROCKS),
        "Circle of Dreams Druid": Creature("G", per="Creature", castable=False, published=Category.ROCKS),
        "Marwyn, the Nurturer": Creature("G", castable=False, published=Category.ROCKS),
    },
    cast_order=("Sol Ring", "Llanowar Elves", "Elvish Mystic", "Delighted Halfling", "Nature's Lore", "Three Visits",
                "Badgermole Cub", "Priest of Titania", "Elvish Archdruid", "Llanowar Tribe", "Circle of Dreams Druid",
                "Marwyn, the Nurturer", "Cultivate", "Skyshroud Claim", "Necklace of Girion"),
    figures={"creature_on_top_by_turn": Figure.CREATURE_ON_TOP},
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
    ENGINE.main("Verdant Tide", DECK.commander)
