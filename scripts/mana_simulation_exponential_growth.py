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
- Flooded Grove ("{T}: Add {C}. {G/U}, {T}: Add {G}{G}, {G}{U}, or {U}{U}.")
  and Overflowing Basin ("{1}, {T}: Add {G}{U}.") are each one free mana of
  either colour. Reads high where the other lands do not pay for the ability
  (alone the Grove makes {C} and the Basin nothing), and the Basin's beside an
  Island counts as a second blue; low where they do: the Basin turns a {C}
  into both colours, the Grove a {U} into {G}{G}.
- Simic Signet ("{1}, {T}: Add {G}{U}."): on the turn it is cast one mana left
  pays its {1} and becomes {G}{U}, and with none left it adds nothing; of a {G}
  and a {U} left with no {C}, either pays, and what stays is {G}, {U} and one of
  either. On every later turn it is one mana of either colour, a stand-in:
  reads low (it would turn a {C} into both colours) or high (beside two Islands
  it counts as a third blue).
- Simic Growth Chamber ("When this land enters, return a land you control to
  its owner's hand.") returns none. Reads high by one land until the land
  returned would be played again, on a turn with no other land to play. Reads
  low where a land fewer out, or one more in the hand, would let Botanical
  Sanctum or Vineglimmer Snarl enter untapped. The order of the land drops, and
  the land a search or Fabled Passage finds, can change with it, so a colour
  reads high or low. Whether a difference lasts depends on the draws. With the
  Chamber on turn 1, an Island drawn on turn 2 and no other land, none does:
  the Chamber would return itself, then on turn 3 the Island, played again on
  turn 4, and both boards hold the two. After an Island and the Chamber, one
  does: a Passage drawn on turn 3 finds a Forest here; with the Island back in
  the hand it would find an Island, and with the other played on turn 4 make
  {U}{U}{U}{G}, not {U}{U}{G}{G}.
- Turbulent Wilderness ("enters tapped unless your opponents control eight or
  more lands") always enters tapped: reads low.
- Exotic Orchard makes {G} or {U} whatever the opponents' lands: reads high.
- Vineglimmer Snarl enters untapped when the hand it leaves holds a Forest or
  Island card (a dual with the type too), which is always revealed. The
  land-drop ranking, and the mulligan's, which reads it, ranks it by how it
  would enter then. A floor: the mulligan ranks the lands before the card it
  bottoms leaves the hand, so when that card is the only one the Snarl could
  reveal, the Snarl, ranked as untapped, enters tapped unless another such card
  is in the hand when it enters. Examples, each beside the Snarl and five
  untapped lands of neither type: Turbulent Wilderness or Sodden Verdure; a
  Forest or an Island, where the five make both colours.
- Fabled Passage is cracked as it is played, before the fourth land too, for
  the basic land of the colour fewer lands make ({U} on a tie), which enters
  tapped unless four or more lands are out once it is there. It is never kept
  to be cracked later: reads low. Its place in the land drop is that of an
  untapped land of both colours, whether or not a basic land is left; with none
  it finds nothing, puts no land out and uses the turn's land drop.
- Three Visits and Nature's Lore take the Forest card that the land drop would
  play first: a land that enters untapped before one that does not, then one of
  both colours before a Forest. Kodama's Reach puts one basic land out tapped
  and the other into the hand, each of the colour fewer lands make ({U} on a
  tie), the first counted for the second; with no land played this turn the
  second is played at once.
- No search shuffles the library: the land found is taken out where it lies,
  the next draw too (Three Visits takes a Breeding Pool off the top before a
  Forest below it), and the other cards keep their order. Of equal lands the
  one nearest the bottom is taken. Which way that reads is unknown.
- Kami of Whispered Hopes ("Add X mana of any one color, where X is this
  creature's power.") makes one mana, its printed power: counters are not
  tracked. Reads low.
- None of the nine cards a turn casts (Sol Ring, Birds of Paradise, Llanowar
  Elves, Arcane Signet, Simic Signet, Three Visits, Nature's Lore, Kodama's
  Reach, Kami of Whispered Hopes) ever counts as a castable spell, cast that
  turn or not: reads low. With a Forest, an Island and Three Visits, turn 2
  casts the Visits and counts no castable spell.
- A mulligan counts as mana sources the lands, the three rocks, Birds of
  Paradise and Llanowar Elves, whether or not the hand can cast them, so it
  keeps hands a player would not. Kami is none.
- The land drop has one order, whatever colour or untapped mana the turn
  needs: a land that would enter untapped before one that would not; then one
  of both colours, one of one colour, one of {C}; among equals the later name.
  So Fabled Passage goes before a basic land on turn 1, and Botanical Sanctum
  waits for Yavimaya Coast and can then enter tapped: reads low.
- Opal Palace and Hall of Oracles make {C} alone ("{1}, {T}: Add one mana of
  any color" is not read). Reads low.
- Life is not tracked: Breeding Pool's 2 life is always paid, so it enters
  untapped, and Yavimaya Coast's damage is not counted: reads high, slightly.
  The {C} that the Coast and Flooded Grove can make instead is not read: no
  cost here asks for {C}. Neutral, but for the damage it would save.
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
  Treasure and cards, and the abilities of Alchemist's Refuge, Hall of Oracles,
  Opal Palace, Otawara, Soaring City and Rogue's Passage.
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
    AtMostOtherLands, Category, Creature, Fetch, Goes, Land, LandSearch, ManaDeck, ManaEngine, NeedsInHand, NeedsLand,
    NeedsOtherLands, Rock, Rules, ScarcestColour, Signet, Tapped)

SCARCER = ScarcestColour(early=())
ANY_FOREST = LandSearch("Forest", (Goes.BATTLEFIELD,))

DECK = ManaDeck(
    deck_id="exponential-growth",
    colours="UG",
    commander_cost="{1}{G}{U}",
    rules=Rules(most_lands=7, searches_a_turn=3, searches_are_spells=False),
    # Each land has the engine's own place in the land drop, but for Fabled
    # Passage: that of an untapped land of both colours.
    lands={
        "Forest": Land("G", 0, types="Basic Forest"),
        "Island": Land("U", 0, types="Basic Island"),
        "Breeding Pool": Land("UG", 0, types="Forest Island"),
        "Sodden Verdure": Land("UG", 0, NeedsLand("Basic", 2), "Forest Island"),
        "Turbulent Wilderness": Land("UG", 0, Tapped(), "Forest Island"),
        "Botanical Sanctum": Land("UG", 0, AtMostOtherLands(2)),
        "Dreamroot Cascade": Land("UG", 0, NeedsOtherLands(2)),
        "Hinterland Harbor": Land("UG", 0, NeedsLand("Forest Island")),
        "Vineglimmer Snarl": Land("UG", 0, NeedsInHand("Forest Island")),
        "Command Tower": Land("UG", 0),
        "Exotic Orchard": Land("UG", 0),
        "Flooded Grove": Land("UG", 0),
        "Overflowing Basin": Land("UG", 0),
        "Yavimaya Coast": Land("UG", 0),
        "Simic Growth Chamber": Land("G U", 0, Tapped()),
        "Otawara, Soaring City": Land("U", 0),
        "Alchemist's Refuge": Land("C", 0),
        "Fountainport": Land("C", 0),
        "Hall of Oracles": Land("C", 0),
        "Opal Palace": Land("C", 0),
        "Reliquary Tower": Land("C", 0),
        "Rogue's Passage": Land("C", 0),
        "Fabled Passage": Fetch("Basic", 4, untapped_from=4, choice=SCARCER),
    },
    rocks={
        "Sol Ring": Rock("{1}", "C C"),
        "Arcane Signet": Rock("{2}", "UG"),
        "Simic Signet": Signet("{2}", "UG"),
    },
    searches={
        "Three Visits": ANY_FOREST,
        "Nature's Lore": ANY_FOREST,
        "Kodama's Reach": LandSearch("Basic", (Goes.TAPPED, Goes.HAND), choice=SCARCER),
    },
    creatures={
        "Birds of Paradise": Creature("UG", keeps=True, castable=False, published=Category.ROCKS),
        "Llanowar Elves": Creature("G", keeps=True, castable=False, published=Category.ROCKS),
        "Kami of Whispered Hopes": Creature("UG", castable=False, published=Category.ROCKS),
    },
    cast_order=("Sol Ring", "Birds of Paradise", "Llanowar Elves", "Arcane Signet", "Simic Signet", "Three Visits",
                "Nature's Lore", "Kodama's Reach", "Kami of Whispered Hopes"),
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
