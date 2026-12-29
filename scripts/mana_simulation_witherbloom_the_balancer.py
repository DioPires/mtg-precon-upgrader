#!/usr/bin/env python3
"""Mana simulation for Witherbloom Balance (Witherbloom, the Balancer,
{6}{B}{G}, affinity for creatures), a black-green creature deck: the deck's
facts, played by mana_engine_lib.

A turn casts the cards of ``cast_order``, each at most once and from the mana
the ones before it leave. A mana creature makes mana from the turn after. She
is never cast: each of a turn's points is read as paying for her or not, and
so are the other spells in the hand.

Her cost is an estimate (``commander_less``, a kept reading): {1} less for each
of Llanowar Elves, Elves of Deep Shadow and Birds of Paradise from the moment
it is paid for, and for the creatures the deck is assumed to have besides: none
on turns 1 and 2, one on turns 3 and 4, two from turn 5 on (owner decision
2026-12-29). Those numbers are what the deck's own goldfish has out on average
as each of turns 1 to 7 begins, before a cast, the three above left out, in the
games in which she is not cast yet: 0, 0.13, 0.56, 1.15, 1.62, 1.92 and 2.05,
rounded; measured on 2026-12-29 over 10,000 games by
    uv run python scripts/measure_witherbloom_creatures.py
and to be measured again with it after a change to the deck's list. The last
number stands for every later turn; the means go on to 2.25, 2.36 and 2.62 on
turns 8 to 10, the last over 507 games. The deck's other 26 creature cards are
read through those two alone, Badgermole Cub, Bloom Tender and Enduring
Vitality among them; the two take no mana and no card. Reads high or low: one
number for every game misses the spread (as turn 4 begins 22% of the goldfish's
games have none and 32% two or more), and no token is counted.

Stand-ins and floors (each fact below is read off its card's text but for
these):
- Twilight Mire makes one mana of {B} or {G} for nothing (the card: {C}, or
  two mana for one of {B} or {G} paid in). Reads high alone, low beside
  another source.
- Tainted Wood makes {C}, or one of {B} or {G} with a land that is a Swamp out
  (Swamp, Overgrown Tomb, Underground Mortuary), read as the turn's cards
  begin to be cast: one that Three Visits finds later that turn does not
  change an unspent Wood. Reads low. In the land drop and for Verdant
  Catacombs it is a land of no colour, whatever is out: after a basic, also
  beside a Swamp.
- Exotic Orchard makes {B} or {G} whatever the opponents' lands: reads high.
- Life is not tracked: the 2 life of Overgrown Tomb is always paid, so it
  enters untapped, and what the Catacombs, Llanowar Wastes and Elves of Deep
  Shadow take is not counted: reads high, slightly.
- The {C} that Llanowar Wastes can make instead is not read: no cost here asks
  for {C}.
- Verdant Catacombs is cracked as it is played, for Overgrown Tomb with two
  lands or fewer out, else for a basic Swamp while the lands that make {B} are
  no more than those that make {G}, a basic Forest otherwise, else, a kept
  reading, for the land it can find nearest to the library's bottom. The
  library is not shuffled afterwards.
- Three Visits takes Overgrown Tomb first, then a Forest, then Underground
  Mortuary, tapped; with none left it is not cast. The land is never the
  turn's land drop.
- Bloom Tender makes one mana of each colour among the mana creatures out, all
  green: {G}. A black permanent the deck would have out adds none. Reads low.
- Enduring Vitality makes one mana of {B} or {G} itself; the same ability it
  gives the other creatures is not read. Reads low.
- Badgermole Cub makes, from the turn after it is cast, one {G} for the land
  it turns into a creature and one for each other mana creature. A land still
  unspent when the Cub enters, and each mana creature still unspent then,
  would make one {G} more that same turn, and the land, a creature, would come
  off Witherbloom's cost: none of that is read. Reads low.
- No mulligan counts three of the six mana creatures as a mana source
  (``never_counted``; owner decision 2026-12-22): reads low. All six are
  published among the rocks, and none counts as a castable spell.
- No other card is cast, so what the rest would add is not read (floors): the
  mana of Cryptolith Rite, Springleaf Parade, Ashnod's Altar, Pitiless
  Plunderer, Pawn of Ulamog and Black Market Connections; the affinity for
  creatures that Witherbloom gives instants and sorceries; the convoke of
  Sprout Swarm and the delve of Afterlife from the Loam; what Bolas's Citadel
  casts for life; and the cards that others draw or find.
- What the lands do beside making mana is not read (floors): the {B}{B} of
  Phyrexian Tower and the life of High Market for a creature; the searches of
  Krosan Verge and Myriad Landscape; the graveyard abilities of Crypt of
  Agadeem and Memorial to Folly; the card of Castle Locthwain; the creature
  that Hissing Quagmire becomes; the surveil of Underground Mortuary.
- A castable spell is read by the printed mana cost of its front half alone,
  {X} as 0, whether or not it has a target or its other costs can be paid
  (Exsanguinate and Torment of Hailfire are {B}{B}, Diabolic Intent needs no
  creature): reads high. Hagra Mauling, played as its land, never counts: reads
  low.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import mana_engine_lib
from mana_engine_lib import (
    AtMostOtherLands, Category, Creature, CreatureColours, Fetch, Goes, Land, LandSearch, LessPerCreature, ManaDeck,
    ManaEngine, NeedsLand, NeedsOtherLands, Rock, Rules, ScarcestColour, Tapped)

DECK = ManaDeck(
    deck_id="witherbloom-the-balancer",
    colours="BG",
    commander_cost="{6}{B}{G}",
    # The assumed creatures by turn, from turn 1; the last number from then on.
    commander_less=LessPerCreature("{1}", counted=("Llanowar Elves", "Elves of Deep Shadow", "Birds of Paradise"),
                                   assumed=(0, 0, 1, 1, 2, 2, 2)),
    rules=Rules(searches_a_turn=1, searches_are_spells=False),
    lands={
        "Swamp": Land("B", 0, types="Basic Swamp"),
        "Forest": Land("G", 0, types="Basic Forest"),
        "Overgrown Tomb": Land("BG", 0, types="Swamp Forest"),
        "Underground Mortuary": Land("BG", 0, Tapped(), "Swamp Forest"),
        "Command Tower": Land("BG", 0),
        "Exotic Orchard": Land("BG", 0),
        "Llanowar Wastes": Land("BG", 0),
        "Twilight Mire": Land("BG", 0),
        "Blooming Marsh": Land("BG", 0, AtMostOtherLands(2)),
        "Deathcap Glade": Land("BG", 0, NeedsOtherLands(2)),
        "Woodland Cemetery": Land("BG", 0, NeedsLand("Swamp Forest")),
        "Hissing Quagmire": Land("BG", 0, Tapped()),
        "Tainted Wood": Land("C", 0, richer=("BG", NeedsLand("Swamp")), placed_as="C"),
        "Castle Locthwain": Land("B", 0, NeedsLand("Swamp")),
        "Bojuka Bog": Land("B", 0, Tapped()),
        "Crypt of Agadeem": Land("B", 0, Tapped()),
        "Memorial to Folly": Land("B", 0, Tapped()),
        "Hagra Mauling // Hagra Broodpit": Land("B", 0, Tapped()),
        "High Market": Land("C", 0),
        "Phyrexian Tower": Land("C", 0),
        "Krosan Verge": Land("C", 0, Tapped()),
        "Myriad Landscape": Land("C", 0, Tapped()),
        # Before every other land.
        "Verdant Catacombs": Fetch("Swamp Forest", 10, choice=ScarcestColour(early=("Overgrown Tomb",))),
    },
    rocks={"Sol Ring": Rock("{1}", "C C"), "Arcane Signet": Rock("{2}", "BG")},
    searches={"Three Visits": LandSearch("Forest", (Goes.BATTLEFIELD,))},
    creatures={
        "Llanowar Elves": Creature("G", castable=False, published=Category.ROCKS),
        "Elves of Deep Shadow": Creature("B", castable=False, published=Category.ROCKS),
        "Birds of Paradise": Creature("BG", castable=False, published=Category.ROCKS),
        # One for its land and one for each creature out but itself.
        "Badgermole Cub": Creature("G", per="Creature", castable=False, published=Category.ROCKS),
        "Bloom Tender": CreatureColours(castable=False, published=Category.ROCKS),
        "Enduring Vitality": Creature("BG", castable=False, published=Category.ROCKS),
    },
    cast_order=("Sol Ring", "Arcane Signet", "Llanowar Elves", "Elves of Deep Shadow", "Birds of Paradise",
                "Three Visits", "Badgermole Cub", "Bloom Tender", "Enduring Vitality"),
    never_counted=dict.fromkeys(("Badgermole Cub", "Bloom Tender", "Enduring Vitality"),
                                "its mana is an estimate (owner decision 2026-12-22)"),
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
    ENGINE.main("Witherbloom Balance", "Witherbloom, the Balancer")
