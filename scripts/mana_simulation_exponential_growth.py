#!/usr/bin/env python3
"""Mana simulation for Exponential Growth (Zimone, Infinite Analyst,
{1}{G}{U}), a green and blue deck of +1/+1 counters and {X} creatures: the
deck's facts, played by mana_engine_lib.

A turn casts Sol Ring, Birds of Paradise, Llanowar Elves, Arcane Signet, Simic
Signet, Three Visits, Nature's Lore, Kodama's Reach and Kami of Whispered
Hopes, in this order, each at most once and from the mana the ones before it
leave. Zimone is never cast: each of a turn's points is read as paying for her
{1}{G}{U} or not, and so are the other spells in the hand.

Stand-ins and floors (each fact below is read off its card's text but for
these):
- Simic Growth Chamber ("When this land enters, return a land you control to
  its owner's hand.") returns none. Reads high by one land until the land
  returned would be played again, on a turn with no other land to play. Reads
  low where a land fewer out, or one more in the hand, would let Botanical
  Sanctum or Vineglimmer Snarl enter untapped. The order of the land drops can
  change with it, so a colour reads high or low. Whether a difference lasts
  depends on the draws. With the Chamber on turn 1, an Island drawn on turn 2
  and no other land, none does: the Chamber would return itself, then on turn 3
  the Island, played again on turn 4, and both boards hold the two.
- Turbulent Wilderness enters untapped with three other lands out, a stand-in
  for "unless your opponents control eight or more lands". Reads high or low.
- Exotic Orchard makes {G} or {U} whatever the opponents' lands: reads high.
- Vineglimmer Snarl enters untapped when the hand it leaves holds a Forest or
  Island card (a dual with the type too), which is always revealed. The
  land-drop ranking, and the mulligan's, which reads it, ranks it by how it
  would enter then. A floor: the mulligan ranks the lands before the card it
  bottoms leaves the hand, so when that card is the only one the Snarl could
  reveal, the Snarl, ranked as untapped, enters tapped unless another such card
  is in the hand when it enters. Examples, each beside the Snarl and five
  lands of neither type that rank above the card: Turbulent Wilderness or
  Sodden Verdure; a Forest or an Island.
- Fabled Passage is cracked as it is played, before the fourth land too, for a
  basic land, which enters tapped unless four or more lands are out once it is
  there. It is never kept to be cracked later: reads low. With no basic land
  left it is the last land played, puts no land out and uses the turn's land
  drop.
- Three Visits, Nature's Lore, Kodama's Reach and the Passage find by the order
  of the land drop, below. Kodama's Reach puts one basic land out tapped and the
  other into the hand, the first counted for the second: with neither colour
  out an Island, then a Forest; with both, two Islands. With no land played this
  turn the second is played at once.
- No search shuffles the library: the land found is taken out where it lies,
  the next draw too (Three Visits takes a Breeding Pool off the top before a
  Forest below it), and the other cards keep their order. Of equal lands the
  one nearest the bottom is taken. Which way that reads is unknown.
- Kami of Whispered Hopes ("Add X mana of any one color, where X is this
  creature's power.") makes one mana, its printed power: counters are not
  tracked. Reads low.
- No mulligan counts Kami as a mana source (``never_counted``): reads low.
- The land drop has one order (``mana_engine_lib.LandPlace``), whatever colour
  or untapped mana the turn needs: a land that would enter untapped before one
  that would not, or that would make no mana then (Overflowing Basin with none
  to pay for it); then the one of more colours that no land out makes, of more
  colours, of more kinds of mana with {C}, and the later name. So Botanical
  Sanctum waits for Yavimaya Coast and can then enter tapped: reads low.
- Opal Palace and Hall of Oracles, whose colour takes a mana of another card,
  go after the untapped lands that make a colour for nothing (owner decision
  2026-12-30, ``placed_as_colourless``): Island, then Command Tower before the
  Palace, {G}{U} on turn 2. Beside a mana that pays they go before the lands of
  {C} alone. Reads low where only they would bring a colour: from two Islands
  and the Palace, Hardened Scales ({G}) waits for turn 3. A land drop, a search
  and Fabled Passage still look for the colour that one of the two out could
  make. No search and no Passage finds either, and a paid mulligan ranks both as
  lands of {C}, since it ranks beside no other land.
- Life is not tracked: Breeding Pool's 2 life is always paid, so it enters
  untapped, and Yavimaya Coast's damage is not counted: reads high, slightly.
  The {C} that the Coast can make instead pays for nothing:
  no cost here asks for {C}. Neutral, but for the damage it would save.
- No other card is cast, so what the rest would add is not read (floors): the
  {G}{G} of The Great Henge; the Treasures of Goldvein Hydra; the permanent card
  Mind into Matter puts out of the hand, a land too; and the cards drawn by The
  Goose Mother, The Great Henge, Hydroid Krasis, Inspiring Call, Kinetic Ooze,
  Lifeblood Hydra, Mathemagics, Mind into Matter, Mystic Remora, Ozolith, the
  Shattered Spire (cycled), Pull from Tomorrow, Repeal, Terrasymbiosis, Wan Shi
  Tong, Librarian and Zegana, Utopian Speaker.
- Nor are the four other cards that touch the library otherwise than by a draw.
  Finale of Devastation (searches it for a creature card, then shuffles) and
  Genesis Hydra (puts out a nonland permanent card of its top X, then shuffles)
  could put out a mana card: reads low. Valgavoth's Onslaught (manifest dread, X
  times: of its top two cards one goes out face down, the other to the
  graveyard) and Reality Shift, aimed at a creature of ours (its top card, face
  down): which way is unknown.
- What the lands do beside making mana is not read (floors): Fountainport's
  Treasure and cards, the +1/+1 counters of Hall of Oracles and Opal Palace, and
  the abilities of Alchemist's Refuge, Otawara, Soaring City and Rogue's Passage.
- A castable spell is read by its printed mana cost, {X} as 0, whether or not
  it has a target: reads high, Stonecoil Serpent ({X}) with no mana at all. A
  cost that something lowers is read as printed (The Great Henge; Fierce
  Guardianship, free beside a commander): reads low. What Zimone takes off the
  first spell with {X} each turn is not read, and with {X} as 0 it would change
  nothing: none of those costs has any other generic mana.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mana_engine_lib
from mana_engine_lib import (
    OPPONENTS_CONTROL_EIGHT_LANDS, AtMostOtherLands, Conversion, Creature, Fetch, Goes, Land, LandSearch, ManaDeck,
    ManaEngine, NeedsInHand, NeedsLand, NeedsOtherLands, Rock, Tapped)

ANY_FOREST = LandSearch("Forest", (Goes.BATTLEFIELD,))

DECK = ManaDeck(
    deck_id="exponential-growth",
    colours="UG",
    commander_cost="{1}{G}{U}",
    lands={
        "Forest": Land("G", types="Basic Forest"),
        "Island": Land("U", types="Basic Island"),
        "Breeding Pool": Land("UG", types="Forest Island", pays_life=True),
        "Sodden Verdure": Land("UG", NeedsLand("Basic", 2), "Forest Island"),
        "Turbulent Wilderness": Land("UG", OPPONENTS_CONTROL_EIGHT_LANDS, "Forest Island"),
        "Botanical Sanctum": Land("UG", AtMostOtherLands(2)),
        "Dreamroot Cascade": Land("UG", NeedsOtherLands(2)),
        "Hinterland Harbor": Land("UG", NeedsLand("Forest Island")),
        "Vineglimmer Snarl": Land("UG", NeedsInHand("Forest Island")),
        "Command Tower": Land("UG"),
        "Exotic Orchard": Land("UG"),
        "Flooded Grove": Land("C", converts=Conversion("{G/U}", "UG UG")),
        "Overflowing Basin": Land("", converts=Conversion("{1}", "G U")),
        "Yavimaya Coast": Land("UGC"),
        "Simic Growth Chamber": Land("G U", Tapped()),
        "Otawara, Soaring City": Land("U"),
        "Alchemist's Refuge": Land("C"),
        "Fountainport": Land("C"),
        "Hall of Oracles": Land("C", converts=Conversion("{1}", "UG"), placed_as_colourless=True),
        "Opal Palace": Land("C", converts=Conversion("{1}", "UG"), placed_as_colourless=True),
        "Reliquary Tower": Land("C"),
        "Rogue's Passage": Land("C"),
        "Fabled Passage": Fetch("Basic", untapped_from=4),
    },
    rocks={
        "Sol Ring": Rock("{1}", "C C"),
        "Arcane Signet": Rock("{2}", "UG"),
        "Simic Signet": Rock("{2}", "", converts=Conversion("{1}", "G U")),
    },
    searches={
        "Three Visits": ANY_FOREST,
        "Nature's Lore": ANY_FOREST,
        "Kodama's Reach": LandSearch("Basic", (Goes.TAPPED, Goes.HAND)),
    },
    creatures={
        "Birds of Paradise": Creature("UG"),
        "Llanowar Elves": Creature("G"),
        "Kami of Whispered Hopes": Creature("UG"),
    },
    cast_order=("Sol Ring", "Birds of Paradise", "Llanowar Elves", "Arcane Signet", "Simic Signet", "Three Visits",
                "Nature's Lore", "Kodama's Reach", "Kami of Whispered Hopes"),
    never_counted={"Kami of Whispered Hopes": "no hand is kept for it (owner decision 2026-12-22)"},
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
    ENGINE.main("Exponential Growth", "Zimone, Infinite Analyst")
