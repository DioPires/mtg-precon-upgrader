#!/usr/bin/env python3
"""Export mana simulation results as JSON for commander decks.

Runs each deck's mana simulation, the ``ENGINE`` of its module (``DECKS``), and
its goldfish, and writes structured JSON to
data/commanders/{id}/simulation.json.
"""

import argparse
import enum
import importlib
import itertools
import json
import math
import os
import random
import re
import statistics
import sys
import traceback
from collections import Counter
from collections.abc import Callable, Collection, Iterable, Mapping, Set
from datetime import date
from functools import partial
from pathlib import Path
from types import ModuleType
from typing import NamedTuple, Protocol, runtime_checkable

# Add scripts dir to path for imports
SCRIPTS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS_DIR))

import gate_tags_lib
import mana_engine_lib
import validate_deck_json
from mana_engine_lib import (
    BIT,
    COLOURED,
    COLOURLESS,
    Conversion,
    Creature,
    Fetch,
    Land,
    LandPlace,
    ManaCreature,
    NeverPlayed,
    OnlyFor,
    bits_of,
    face_to_play,
)


@runtime_checkable
class GoldfishDeclaration(Protocol):
    """What the goldfish reads of a deck's mana declaration, in its games and
    its mulligan, and all it reads, as mana_engine_lib.Declaration lists what a
    mana simulation reads: the lands placed as colourless and those that cost
    life (build_goldfish_context marks both in the profiles, the first for
    land_place, colours_out and colours_held, the second for crack_target), the
    mana that a card makes for one kind of spell (one_kind_mana), the cards
    that no mulligan counts, an order of land drops of the deck's own
    (land_ranks) and its method text (goldfish_mulligan_methodology).
    ``mana_declaration`` refuses a declaration that lacks an answer."""
    lands: Mapping[str, Land | Fetch | NeverPlayed]     # its lands, and the ones its games never play
    creatures: Mapping[str, ManaCreature]   # some make mana for spells of a kind alone
    never_counted: Mapping[str, str]        # the mana cards that no mulligan counts, each with the reason
    counted_sources: Set[str]               # the cards beside its lands that its own mulligan counts
    land_place: Callable[[str, Land, Collection[str]], int] | None      # an order of lands of its own (OwnTurns)


class Deck(NamedTuple):
    """A deck of the fleet, as the export reads it beside its deck.json."""
    name: str                               # its name in data/index.json
    colours: list[str]                      # its colours there, in that order; none for a colourless deck
    simulation: mana_engine_lib.Simulation  # its mana simulation, with its declaration (``deck``)


def are_distinct_colours(colours: object) -> bool:
    """Whether ``colours`` is a list of different colour letters; an empty one
    is."""
    return (isinstance(colours, list) and all(colour in tuple("WUBRG") for colour in colours)
            and len(set(colours)) == len(colours))


def index_colours(deck_id: str, row: Mapping[str, object]) -> list[str]:
    """The colours of a deck's data/index.json row, in its order; none for
    ``["C"]``, as a colourless deck's row has it."""
    colours = row.get("colors")
    if colours == ["C"]:
        return []
    if not colours or not are_distinct_colours(colours):
        raise ValueError(f"{deck_id}: its colors in data/index.json, {colours!r}, are neither ['C'] nor different "
                         "colours out of W, U, B, R and G")
    return colours


def fleet(index: Mapping[str, Mapping[str, object]], modules: Iterable[ModuleType]) -> dict[str, Deck]:
    """Each deck by its id, in the order of the ``index`` rows of
    data/index.json, with the ``ENGINE`` of its mana simulation module. Stops,
    naming the deck or the module, on a deck that only one of the two has, on a
    module without an ``ENGINE`` or not named for its deck, on a row without a
    name or with no readable colours, and on a colour that the deck's mana
    simulation keeps no figures of. ``check_colours`` holds the row's colours
    against the commander's."""
    simulations = {}
    for module in modules:
        name, simulation = module.__name__, getattr(module, "ENGINE", None)
        if not isinstance(simulation, mana_engine_lib.Simulation):
            raise TypeError(f"{name} has no ENGINE that is a mana_engine_lib.Simulation")
        deck_id = simulation.deck.deck_id
        if name != mana_engine_lib.module_name(deck_id):
            raise ValueError(f"{name} declares {deck_id}, whose module is {mana_engine_lib.module_name(deck_id)}")
        simulations[deck_id] = simulation
    if unsimulated := [deck_id for deck_id in index if deck_id not in simulations]:
        raise ValueError(f"{', '.join(unsimulated)}: in data/index.json, with no mana simulation module in scripts/")
    if unlisted := sorted(simulations.keys() - index.keys()):
        raise ValueError(f"{', '.join(unlisted)}: a mana simulation module in scripts/, and no entry in "
                         "data/index.json")
    decks = {}
    for deck_id, row in index.items():
        name, colours, simulation = row.get("name"), index_colours(deck_id, row), simulations[deck_id]
        if not isinstance(name, str) or not name:
            raise ValueError(f"{deck_id}: its name in data/index.json, {name!r}, is not a non-empty string")
        if unread := [colour for colour in colours if colour not in simulation.deck.colours]:
            raise ValueError(f"{deck_id}: data/index.json lists {', '.join(unread)}, which its mana simulation keeps "
                             "no figures of")
        decks[deck_id] = Deck(name, colours, simulation)
    return decks


PROJECT_ROOT = SCRIPTS_DIR.parent
# The one list of the decks: a new deck is on it by its entry in
# data/index.json and its scripts/mana_simulation_<deck id>.py.
DECKS = fleet(validate_deck_json.load_index_entries(),
              [importlib.import_module(path.stem) for path in sorted(SCRIPTS_DIR.glob("mana_simulation_*.py"))])


def mana_declaration(deck_id: str) -> GoldfishDeclaration:
    """The deck's mana declaration. A deck without one, or whose declaration
    lacks an answer, is refused: its mulligan would count every land."""
    if deck_id not in DECKS:
        raise ValueError(f"{deck_id!r} has no mana declaration: it is not on DECKS")
    declaration = DECKS[deck_id].simulation.deck
    if not isinstance(declaration, GoldfishDeclaration):
        raise TypeError(f"{deck_id}: its mana declaration lacks an answer that GoldfishDeclaration lists")
    return declaration


METADATA_FILE = PROJECT_ROOT / "data" / "card-metadata.json"

NUM_GAMES = 100_000
NUM_TURNS = 10
# The mana sims take the goldfish's scheme (DEC-363): run_parallel splits the
# games into MANA_SIM_CHUNKS fixed chunks whatever the CPU count, and each chunk
# seeds `random` with MANA_SIM_SEED + its index inside the worker. Two runs on
# one tree and one input then write equal files on any machine. (DEC-1115)
MANA_SIM_CHUNKS = 16
MANA_SIM_SEED = 0xDEC1115
GOLDFISH_GAMES = 10_000
GOLDFISH_MEANINGFUL_PRESSURE_FLOOR = 6
GOLDFISH_LETHAL_DAMAGE_PROXY = 40
# The last of the three opponents (opponentCastsPerTurn), counted from 0: the
# turn just before ours.
LAST_OPPONENT = 2
# Fixed chunking + base seed make the Monte Carlo reproducible regardless of CPU
# count: the goldfish numbers (and the tutor-aware combo-assembly curves derived
# from them) stop wiggling on every regen. (DEC-363)
GOLDFISH_CHUNKS = 16
GOLDFISH_SEED = 0xDEC363

# DEC-365 — comboConsistency confidence multiplier keyed by deck-level
# `wincon_style`. Scales the assembly *bonus above the 50 floor* (never the 50
# floor itself, so declaring a combo still can't hurt — DEC-362 #1): a combo is
# the gameplan for combo decks (full weight) but only a backup line for
# value/aggro decks (reduced). Combo-less decks sit at 50 regardless, so this
# only moves decks that actually declared and can assemble a combo. The enum
# mirrors the `wincon_style` set keyed in compute_deck_metrics.py.
WINCON_COMBO_WEIGHT: dict[str | None, float] = {
    "combo":             1.00,  # combo IS the gameplan
    "value-incremental": 0.50,  # engine is the plan; combo a secondary line
    "drain":             0.50,
    "drain-x":           0.50,
    "mixed":             0.50,
    "combat":            0.25,  # creature-centric; combo incidental
    "discrete-threats":  0.25,
}
WINCON_COMBO_WEIGHT_DEFAULT = 0.50  # unset / unknown style

DRAW_PATTERNS = (
    r"\bdraws?\b",
    r"\binvestigate\b",
    r"\bsurveil\b",
    r"\block\b",
    r"\bconnive\b",
)

THREAT_TYPE_MARKERS = ("Creature", "Planeswalker", "Battle")
THREAT_ORACLE_PATTERNS = (
    r"\byou win the game\b",
    r"\bextra turn\b",
    r"\bdouble\b.*\btoken\b",
    r"\bwhenever .* loses life\b",
    r"\bwhenever .* create\b",
    r"\bproliferate\b",
)

COMMANDER_ENGINE_PATTERNS = (
    r"\bdraws?\b",
    r"\bcreate\b",
    r"\bproliferate\b",
    r"\badd\b",
    r"\bsacrifice\b",
    r"\breturn\b.*\bfrom your graveyard\b",
)

COLOR_SYMBOLS = "WUBRGC"
LAND_SUBTYPE_COLORS = {
    "Plains": "W",
    "Island": "U",
    "Swamp": "B",
    "Mountain": "R",
    "Forest": "G",
}
# The one word-to-number table: card counts ("two lands", "create two
# tokens", "seven or more lands").
COUNT_WORDS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
               "seven": 7}
COLOUR_WORDS = {"white": "W", "blue": "U", "black": "B", "red": "R", "green": "G"}
# A creature that is not one while a condition holds: "As long as <condition>,
# <name> isn't a creature." A Theros god's condition is its devotion.
NOT_CREATURE_WHILE = re.compile(r"As long as ([^.\n]*), [^.\n]* isn't a creature")
DEVOTION_BELOW = re.compile(r"your devotion to (\w+)(?: and (\w+))? is less than (\w+)")

# KEY_COMBOS slot schema (DEC-363): a combo is a list of *slots*; the combo is
# assembled when every slot is filled. A slot is a list of interchangeable cards
# — any one of them fills the slot — and a card may join a slot only if it
# *independently* completes that slot's function (e.g. any noncombat-damage
# doubler for Heartless Hidetsugu). No padding. Back-compat: a combo declared
# with a bare "pieces" list is read as one 1-card slot per piece. The commander,
# when named in a slot, fills it from the command zone automatically. A slot
# written {"members": [...], "noPriority": True} (owner decision 27,
# 2026-11-25, 6b) fills like any other, but its cards are not line members by
# it: no cast priority, paid-mulligan keep or imprint protection
# (build_goldfish_context).
KEY_COMBOS = {
    # gathering-shadow: Oracle Consultation removed in the DEC-533 remake — the
    # Thoracle/Consultation shell was cut with the strategy change. Commander
    # Spellbook finds zero included combos on the amass/Ring-temptation 99
    # (2026-08-16); the deck deliberately has NO entry (combat/attrition deck,
    # mirrors the exponential-growth precedent).
    "eternal-agony": [
        {
            "name": "Hidetsugu Lethal",
            "slots": [
                ["Heartless Hidetsugu"],
                [
                    "Solphim, Mayhem Dominus",
                    "Twinflame Tyrant",
                    "Bloodletter of Aclazotz",
                    "Wound Reflection",
                ],
            ],
            "requiresCommander": False,
            "description": "A doubler of damage or life loss to opponents makes a Heartless "
                           "Hidetsugu activation (half each player's life) lethal at even life "
                           "totals (Spellbook 3011-4847, 3011-6093, 3011-4475; Wound Reflection "
                           "makes each opponent lose the same life again at the end step); Fiery "
                           "Emancipation is not one: it triples the damage to you too.",
        }
    ],
    "eternal-harvest": [
        {
            "name": "Ballista Undying",
            "slots": [
                ["Walking Ballista"],
                ["Mikaeus, the Unhallowed"],
                # A drain payoff or a free outlet; added without cast priority
                # (owner decision 27, 6b).
                {
                    "members": [
                        "Blood Artist", "Zulaport Cutthroat", "Bastion of Remembrance",
                        "Sephiroth, Fabled SOLDIER", "Ashnod's Altar", "Phyrexian Altar",
                        "Altar of Dementia",
                    ],
                    "noPriority": True,
                },
            ],
            "requiresCommander": False,
            "description": "Walking Ballista and Mikaeus loop deaths without end (Spellbook "
                           "628-3693); a drain payoff, or a free outlet that lets each counter "
                           "ping an opponent, makes it a kill.",
        }
    ],
    "the-white-forge": [
        {
            "name": "Heliod Ballista",
            "pieces": ["Heliod, Sun-Crowned", "Walking Ballista"],
            "requiresCommander": False,
            "description": "Infinite damage via lifelink counter loop.",
        }
    ],
    "titan-convergence": [
        {
            # Owner decision 27 (2026-11-25, tick K4): rewritten from the
            # mana loop alone (Basalt Monolith with Rings of Brighthearth or
            # Forsaken Monument) to a line that names its finish.
            "name": "Basalt Rings Top Fleshraker",
            "slots": [
                ["Basalt Monolith"],
                ["Rings of Brighthearth"],
                ["Sensei's Divining Top"],
                ["Glaring Fleshraker"],
            ],
            "requiresCommander": False,
            "description": "Rings of Brighthearth copies Basalt Monolith's untap for unbounded "
                           "colorless mana (Spellbook 4131-4235) and Sensei's Divining Top's draw, "
                           "returning Top to hand; each recast makes a Spawn that Glaring Fleshraker "
                           "turns into 1 damage to each opponent. Needs {2} to start; one library "
                           "card per cycle.",
        }
    ],
    # creeping-corruption: Vorinclex + Vraska removed (owner decision 27,
    # 2026-11-25, tick K5): it kills only the targeted opponent, who must have
    # eight or fewer poison counters (Spellbook 1529-1887), not the table. The
    # deck has NO entry.
    "anvil-chorus": [
        {
            "name": "Blink Loop Lethal",
            # Felidar Guardian + Restoration Angel is infinite ETBs but not a
            # win by itself (the loop pieces are not Dwarves — Fíli adds no
            # tokens); Cathars' Crusade is the in-deck converter that makes the
            # board arbitrarily large. Lethal on the next combat.
            "pieces": ["Felidar Guardian", "Restoration Angel", "Cathars' Crusade"],
            "requiresCommander": False,
            "description": "Felidar Guardian and Restoration Angel blink each other for "
                           "infinite ETB triggers; Cathars' Crusade converts the loop into "
                           "an arbitrarily large board.",
        }
    ],
    # hidden-legion: Snoop+Kiki+Tremors combo cut in DEC-373 (1.4% assembly by T7 — phantom line).
    # hoard-and-bleed (DEC-543): both lines are Commander Spellbook `included[]`
    # entries on the committed 99, with manaNeeded "". The payoff slots differ
    # between the two lines because the loops move different objects, so they are
    # NOT interchangeable — see each slot's note.
    "hoard-and-bleed": [
        {
            "name": "Plunderer + Ashnod's Altar + Reassembling Skeleton",
            "slots": [
                ["Pitiless Plunderer"],
                ["Ashnod's Altar"],
                ["Reassembling Skeleton"],
                # Each iteration sacrifices the Skeleton, creates a Treasure,
                # sacrifices that Treasure and returns the Skeleton. So every
                # payoff below fires: creature death, artifact-to-graveyard,
                # artifact entering, and token created/sacrificed all happen.
                # Exsanguinate qualifies because the loop nets {C} per iteration
                # (in {C}{C}{B}, out {1}{B}); it needs one black mana beyond the
                # last Treasure. Goblin Bombardment (owner decision 27, tick
                # K10) is a sacrifice outlet that alternates with the Altar.
                [
                    "Marionette Apprentice", "Marionette Master", "Mayhem Devil",
                    "Mirkwood Bats", "Reckless Fireweaver", "Weftstalker Ardent",
                    "The Sackville-Bagginses", "Exsanguinate", "Goblin Bombardment",
                ],
            ],
            "requiresCommander": False,
            "description": "Sacrifice Reassembling Skeleton to Ashnod's Altar for {C}{C}; "
                           "Pitiless Plunderer makes a Treasure, which pays part of the "
                           "{1}{B} rebuy. Nets {C} per loop, so infinite colorless mana plus "
                           "infinite death, sacrifice and artifact triggers. Goblin Bombardment "
                           "alternates with the Altar; Exsanguinate needs one black mana beyond "
                           "the last Treasure (Spellbook 1580-2034-4871).",
        },
        {
            "name": "Mycosynth Lattice free-loop",
            "slots": [
                ["Mycosynth Lattice"],
                # Under Lattice the Skeleton is an artifact, so Krark-Clan
                # Ironworks can eat it too; either outlet alone closes the loop.
                ["Ashnod's Altar", "Krark-Clan Ironworks"],
                ["Reassembling Skeleton"],
                # No Treasure and no token in this loop, and it nets zero mana:
                # {C}{C} in, {2} out (Lattice lets the {B} be paid with anything).
                # So Mirkwood Bats, The Sackville-Bagginses and Exsanguinate are
                # deliberately absent from this slot.
                [
                    "Marionette Apprentice", "Marionette Master", "Mayhem Devil",
                    "Reckless Fireweaver", "Weftstalker Ardent",
                ],
            ],
            "requiresCommander": False,
            "description": "Mycosynth Lattice makes the Skeleton an artifact and lets any mana "
                           "pay its {1}{B}. Sacrifice it to either free outlet for {C}{C} and "
                           "rebuy for {2} — a net-zero, infinitely repeatable death loop.",
        },
    ],
    # hoard-and-bleed deliberately omits two other Spellbook `included[]` lines.
    # Mycosynth Lattice + Hellkite Tyrant wins at upkeep but is combat-gated —
    # Spellbook itself lists "An opponent cannot block Hellkite Tyrant" as a
    # prerequisite, which a solitaire model cannot check. Mycosynth Lattice +
    # Vandalblast is mass land denial, not a win, so it does not belong in a
    # combo-assembly tracker.
    # zada-hedron-grinder: Reiterate with Mana Geyser or Jeska's Will removed
    # (owner decision 27, 2026-11-25, tick K12): its included records need an
    # opponent's state the goldfish does not have (six or more tapped lands,
    # six or more cards in hand).
    "zada-hedron-grinder": [
        {
            "name": "Reiterate Seething Song",
            "slots": [
                ["Reiterate"],
                ["Seething Song", "Blazing Firesinger // Seething Song"],
                ["Birgi, God of Storytelling // Harnfel, Horn of Bounty",
                 "Storm-Kiln Artist", "Ruby Medallion", "Bonus Round", "Spinerock Tyrant"],
                ["Grapeshot"],
            ],
            "requiresCommander": False,
            "description": "Reiterate with buyback copying Seething Song is mana-neutral with "
                           "Birgi or Ruby Medallion and gains with Storm-Kiln Artist or Bonus "
                           "Round or Spinerock Tyrant; storm grows and Grapeshot closes, given "
                           "the start mana for Song and Reiterate with buyback (Spellbook "
                           "3368-4036-5195 and siblings).",
        },
        {
            # Kiki-Jiki has no slot (tick K14): Recruiter stacks it from the
            # library, which is not tracked, so a game where it was drawn is
            # also counted (the line fails there).
            "name": "Snoop Kiki Tokens",
            "slots": [
                ["Conspicuous Snoop"],
                ["Goblin Recruiter"],
                ["Impact Tremors", "Goblin Bombardment", "General Kreat, the Boltbringer",
                 "Boggart Shenanigans", "Pashalik Mons"],
            ],
            "requiresCommander": False,
            "description": "Recruiter stacks Kiki-Jiki on top (it must still be in the library); "
                           "Snoop gains Kiki's ability and copies itself without end; any of five "
                           "payoffs turns the tokens into damage (mechanism of Spellbook "
                           "618-1827-2240).",
        },
    ],
    # broodfire-hatchery (DEC-544/DEC-550): slot spec authored by the CEO. Atla
    # Palani is the commander (command zone) — she is never a slot, but all three
    # loops need her on the battlefield, so each line is requiresCommander.
    "broodfire-hatchery": [
        {
            "name": "Maskwood Nexus Hatch Loop",
            # Maskwood Nexus makes every creature an Egg; any free repeatable
            # sac outlet then hatches the library. All three outlets
            # independently complete the outlet slot.
            "slots": [
                ["Maskwood Nexus"],
                ["Ashnod's Altar", "Phyrexian Altar", "Goblin Bombardment"],
            ],
            "requiresCommander": True,
            "description": "Maskwood Nexus makes every creature you control an Egg, so "
                           "Atla Palani's dies trigger fires off any creature. A free "
                           "repeatable sacrifice outlet — Ashnod's Altar, Phyrexian Altar "
                           "or Goblin Bombardment — converts the board into creature cards "
                           "revealed off the top of the library, over and over.",
        },
        {
            "name": "Thornbite Hatch Engine",
            # Thornbite Staff equipped to Atla + Ashnod's Altar — mana-neutral
            # hatch loop.
            "slots": [
                ["Thornbite Staff"],
                ["Ashnod's Altar"],
            ],
            "requiresCommander": True,
            "description": "Equip Thornbite Staff to Atla. Pay {2},{T} for a 0/1 Egg, "
                           "sacrifice it to Ashnod's Altar for {C}{C}, and the Staff's "
                           "\"whenever a creature dies, untap this creature\" resets Atla "
                           "— each mana-neutral loop hatches a creature off the top of the "
                           "library.",
        },
        # DEC-935 (2026-09-30): the Mirror Entity X=0 mass-hatch line was removed
        # with the combat remake (Mirror Entity cut, board verdict card 5e9a7eeb).
    ],
    "stampede-acres": [
        {
            "name": "Scurry Rosie Squirrels",
            "slots": [
                ["Scurry Oak"],
                ["Rosie Cotton of South Lane"],
                # Added without cast priority (owner decision 27, 6b). A payoff
                # fills the slot without the commander, so the line is not
                # requiresCommander.
                {
                    "members": [
                        "Baylen, the Haymaker", "Impact Tremors", "Purphoros, God of the Forge",
                        "Warleader's Call",
                    ],
                    "noPriority": True,
                },
            ],
            "requiresCommander": False,
            "description": "Rosie Cotton and Scurry Oak make Squirrels without end once started "
                           "(the Oak out before Rosie, or a later token or counter; Spellbook "
                           "2433-4186); Impact Tremors, Purphoros or Warleader's Call already out "
                           "kills, and Baylen draws to Halo Fountain or to a payoff, which needs "
                           "token creation restarted after it is cast.",
        }
    ],
    "witherbloom-the-balancer": [
        {
            "name": "Sprout Swarm Buyback",
            "slots": [
                ["Witherbloom, the Balancer"],
                ["Sprout Swarm"],
                # Added without cast priority (owner decision 27, 6b).
                {
                    "members": ["Witherbloom Apprentice", "Exsanguinate", "Torment of Hailfire"],
                    "noPriority": True,
                },
            ],
            "requiresCommander": True,
            "description": "Witherbloom's affinity lets Sprout Swarm with buyback recast itself "
                           "once about four creatures and green mana are out: unbounded Saprolings "
                           "and storm (Spellbook 3209-7496). Witherbloom Apprentice drains each "
                           "opponent per cast; Exsanguinate or Torment of Hailfire, X paid by "
                           "affinity and {B}{B} from outside the loop, kills.",
        },
        {
            "name": "Altar Skeleton Loop",
            "slots": [
                ["Ashnod's Altar"],
                ["Pitiless Plunderer"],
                ["Reassembling Skeleton"],
                ["Blood Artist", "Zulaport Cutthroat", "Bastion of Remembrance",
                 "Cauldron of Essence", "Arnyn, Deathbloom Botanist"],
            ],
            "requiresCommander": False,
            "description": "Ashnod's Altar, Pitiless Plunderer and Reassembling Skeleton loop "
                           "deaths and mana without end (Spellbook 1580-2034-4871); a drain "
                           "payoff kills.",
        },
        {
            "name": "Altar Sprout Doubling",
            "slots": [
                ["Sprout Swarm"],
                ["Ashnod's Altar"],
                ["Parallel Lives"],
                # Added without cast priority (owner decision 27, 6b).
                {
                    "members": [
                        "Witherbloom Apprentice", "Blood Artist", "Zulaport Cutthroat",
                        "Bastion of Remembrance", "Cauldron of Essence",
                        "Arnyn, Deathbloom Botanist", "Exsanguinate", "Torment of Hailfire",
                    ],
                    "noPriority": True,
                },
            ],
            "requiresCommander": False,
            "description": "Sprout Swarm, Ashnod's Altar and Parallel Lives make unbounded "
                           "Saprolings and colorless mana once started (up to {7}{G}, Spellbook "
                           "2034-2557-3209); a drain payoff, or Exsanguinate or Torment of "
                           "Hailfire with {B}{B} from outside the loop, kills.",
        }
    ],
    # perpetual-bloom: the three included-combo families of the 2026-11-27 build
    # (deck sources, Commander Spellbook find-my-combos). Kwia Vigorbloom is the
    # commander: she fills her slot from the command zone, and the Emiel loop
    # needs her on the battlefield, so that line is requiresCommander.
    "perpetual-bloom": [
        {
            "name": "Heliod Ballista",
            "pieces": ["Heliod, Sun-Crowned", "Walking Ballista"],
            "requiresCommander": False,
            "description": "Heliod's {1}{W} gives Walking Ballista lifelink; each counter it "
                           "removes deals 1 damage and gains 1 life, and Heliod's trigger puts a "
                           "counter back: unbounded damage (Spellbook 1274-3693). Ballista needs "
                           "two counters to start.",
        },
        {
            "name": "Emiel Kwia Blink",
            "slots": [
                ["Kwia Vigorbloom"],
                ["Emiel the Blessed"],
                # Each gains life as Kwia enters under our control, so it
                # completes the loop alone (Spellbook 360-4499-8160 and the
                # seven sibling records). Added without cast priority (owner
                # decision 27, 6b), as the deck's own Emiel line names them
                # only in a choice list.
                {
                    "members": [
                        "Soul Warden", "Soul's Attendant", "Essence Warden", "Auriok Champion",
                        "Prosperous Innkeeper", "Haliya, Guided by Light", "Liliana the Faultless",
                        "Case of the Uneaten Feast",
                    ],
                    "noPriority": True,
                },
                # The one outlet that ends the game alone; Walking Ballista
                # needs Heliod or Archangel of Thune beside it, so it is no
                # member here.
                ["Aetherflux Reservoir"],
            ],
            "requiresCommander": True,
            "description": "Emiel's {3} blinks Kwia; she returns as a new object, a card that "
                           "gains life as she enters makes a Lotus, and the Lotus pays the next "
                           "blink: unbounded life and enter triggers (Spellbook 360-4499-8160 and "
                           "siblings). Aetherflux Reservoir turns the life into 50 damage at a "
                           "time. Needs {3} to start.",
        },
        {
            "name": "Archangel Ballista Lifelink",
            "slots": [
                ["Archangel of Thune"],
                ["Walking Ballista"],
                # Each gives Ballista lifelink alone: Heliod's {1}{W},
                # Bloombrute's {4}{G}{W}, Akroma's Will's second mode.
                ["Heliod, Sun-Crowned", "Bloombrute", "Akroma's Will"],
            ],
            "requiresCommander": False,
            "description": "With lifelink on Walking Ballista, each counter it removes deals 1 "
                           "damage and gains 1 life, and Archangel of Thune puts a counter on each "
                           "creature we control: unbounded damage (Spellbook 2919-3693). Heliod, "
                           "Bloombrute or Akroma's Will gives the lifelink.",
        },
    ],
    # chain-ignition (2026-11-30): the deck's six kind:"combo" win conditions
    # as table lines, each with what its cards need. Vivi Ornitier is a piece
    # of five of them (all but Niv-Mizzet's); the commander is never a slot
    # (the broodfire-hatchery convention), so those lines are
    # requiresCommander. A choice-of-one list in the deck's pieces is a
    # noPriority slot here. The deck file's line fields (castFromHand,
    # extraCost) have no table form: assembly counts the cards only.
    "chain-ignition": [
        {
            "name": "Quicksilver Crackle",
            "slots": [["Quicksilver Elemental"], ["Crackle with Power"]],
            "requiresCommander": True,
            "description": "Quicksilver Elemental gains Vivi Ornitier's mana ability for {U}; each "
                           "new copy of the ability is a fresh once-each-turn activation for its own "
                           "power (3): unbounded mana on your turn, which Crackle with Power turns "
                           "into a kill.",
        },
        {
            "name": "Scepter Reversal Sol Ring",
            "slots": [["Isochron Scepter"], ["Dramatic Reversal"], ["Sol Ring"]],
            "requiresCommander": True,
            "description": "Isochron Scepter cast with Dramatic Reversal imprinted from the hand; "
                           "each copy untaps the Scepter and Sol Ring, which pays the next "
                           "activation, and is a noncreature spell Vivi Ornitier pings for.",
        },
        {
            "name": "Scepter Reversal two rocks",
            "slots": [["Isochron Scepter"], ["Dramatic Reversal"],
                      {"members": ["Arcane Signet", "Talisman of Creativity"], "noPriority": True},
                      {"members": ["Thought Vessel", "Mox Amber"], "noPriority": True}],
            "requiresCommander": True,
            "description": "The same loop paid by two one-mana rocks: Arcane Signet or Talisman of "
                           "Creativity with Thought Vessel or Mox Amber.",
        },
        {
            "name": "Hullbreaker Sol Ring",
            "slots": [["Hullbreaker Horror"], ["Sol Ring"],
                      {"members": ["Lotus Petal", "Mox Amber"], "noPriority": True}],
            "requiresCommander": True,
            "description": "Hullbreaker Horror returns Sol Ring and a zero-cost artifact as they "
                           "are cast: unbounded casts, each a noncreature spell Vivi Ornitier pings "
                           "for.",
        },
        {
            "name": "Niv-Mizzet draw ping",
            "slots": [["Niv-Mizzet, Parun"],
                      {"members": ["Curiosity", "Ophidian Eye", "Tandem Lookout"], "noPriority": True},
                      ["Ojer Axonil, Deepest Might // Temple of Power"]],
            "requiresCommander": False,
            "description": "Niv-Mizzet, Parun with Curiosity, Ophidian Eye or a Tandem Lookout pair "
                           "draws a card for each ping and pings for each card; Ojer Axonil makes "
                           "each ping 4, enough to finish the table before the library runs out.",
        },
        {
            "name": "Breach Brain Freeze",
            "slots": [["Underworld Breach"], ["Brain Freeze"], ["Lotus Petal"]],
            "requiresCommander": True,
            "description": "Underworld Breach recasts Brain Freeze and Lotus Petal from the "
                           "graveyard; each cast is a noncreature spell Vivi Ornitier pings for.",
        },
    ],
    # DEC-370 note: exponential-growth was audited and deliberately has NO entry —
    # Commander Spellbook finds zero included combos (Simic Ascendancy is a
    # non-deterministic engine payoff, not an assembly combo). Its 50-floor
    # comboConsistency is accurate, not measurement debt.
}

# DEC-385 — commander-granted cascade. The goldfish scores one spell per cast,
# so commanders like Zhulodok, Void Gorger (colorless 7+ MV spells cast from
# hand gain "Cascade, cascade") turn every qualifying cast into ~3 spells the
# sim never saw — lethalProxy/typical-win-turn systematically under-scored the
# deck (DEC-369/DEC-371 misread T9 as the ceiling; it was a floor). Model: when
# the commander is on the battlefield and a qualifying spell is cast from hand,
# resolve `triggers` cascade digs — each exiles from the top of the library
# until a nonland card with lesser mana value is hit, free-casts it (crediting
# its pressure/ramp/draw exactly like a paid cast), and bottoms the rest.
# Config keys:
#   minValue      — qualifying mana-value threshold (Zhulodok: 7)
#   triggers      — cascade instances per qualifying cast (Zhulodok: 2)
#   colorlessOnly — restrict qualifying spells to colorless (Zhulodok: True)
#   fromHandOnly  — True: cascade free-casts (from library) never re-trigger,
#                   matching "cast from your hand" grants. False: qualifying
#                   free-casts recurse (bounded — each hit costs strictly less).
# Trigger doubling (e.g. Echoes of Eternity) can be layered later by scaling
# `triggers` per deck.
COMMANDER_CASCADE = {
    "titan-convergence": {
        "minValue": 7,
        "triggers": 2,
        "colorlessOnly": True,
        "fromHandOnly": True,
    },
}

# DEC-393 — commander copy-trigger engines (sequel to DEC-385's cascade).
# The goldfish credits one resolution per cast, so copy-trigger commanders read
# artificially slow: Zada, Hedron Grinder copies each instant/sorcery that
# targets only her once for every other creature she controls (the deck's whole
# velocity engine), and Aziza, Mage Tower Captain copies any instant/sorcery
# when three untapped creatures are tapped. Model: on a qualifying paid cast
# with the commander on the battlefield, resolve N extra copies through
# resolve_cast_effects — each copy re-credits draw and land-ramp exactly like
# the original. Copies are NOT cast (CR 707.10): they never re-trigger the
# engine, cascade, or any other cast-gated model. Board-state dependence is
# real: creature counts come from creature permanents on the battlefield plus a
# stat-less ledger of creature tokens made by resolved spells (fixed
# "create N ... creature token" clauses only — X-spells and storm copies credit
# 0, so counts are floors; the ledger adds no combat/pressure/threat, it only
# feeds these gates).
# Config keys:
#   mode    — "per_other_creature": copies = creatures you control minus the
#             commander, gated on the spell targeting only a single creature
#             (Zada's "targets only Zada" read).
#             "tap_gate": one copy per cast while `tapCost` untapped creatures
#             remain; each use taps `tapCost` creatures for the turn.
#   tapCost — creatures tapped per tap_gate use (Aziza: 3).
COMMANDER_COPY_ENGINE = {
    "zada-hedron-grinder": {"mode": "per_other_creature"},
}

# DEC-404 — commander token-swarm engines (sequel to DEC-385/DEC-393). The
# goldfish's combat pressure counts only creature *cards* on the battlefield,
# so a commander whose primary clock is a growing token army reads near-zero:
# Namor the Sub-Mariner creates one 1/1 Merfolk per blue pip on each
# noncreature spell cast, and his own power equals the Merfolk count. Model:
# on each qualifying paid cast with the commander on the battlefield, mint
# `manaCost[pipColor]` tokens into a per-game ledger. Tokens attack from the
# turn after they were minted (summoning sickness): each contributes
# tokenPower + (count of battlefield anthem permanents) to per-turn combat
# damage, and the commander adds commanderPowerPerToken per ready token once
# he can attack (his */4 power scales with the swarm). A copy of a spell
# made on the stack is not cast (CR 707.10) and never mints. A card that lets
# its controller cast a copy (Harmonized Trio, prepared) does cast it, and a
# free cast is a cast too: either would trigger him (his trigger is on
# casting, paid or not), but the engine is credited only on the cast loop's
# casts from the hand, so neither mints: a limit of the model, which reads
# too little. Floors, not ceilings: X pips
# credit only printed symbols, anthems don't pump nontoken creature cards
# (their cmc-based combat already counts), and token draw engines (Curiosity
# Crafter/Bident) are not modeled.
# Config keys:
#   pipColor              — mana symbol counted per qualifying cast ("U")
#   nonCreatureOnly       — True: creature spells don't trigger
#   tokenPower            — base power per token (1)
#   anthemNames           — battlefield permanents granting the tokens +1/+1
#   commanderPowerPerToken — commander damage added per ready token (Namor: 1)
COMMANDER_TOKEN_ENGINE = {
    "tidal-legion": {
        "pipColor": "U",
        "nonCreatureOnly": True,
        "tokenPower": 1,
        # Verified +1/+1 Merfolk lords only (Scryfall, DEC-404): Svyelun is
        # ward-only, Kopala is a targeting tax, Master of Waves anthems
        # Elementals — none of those pump the Merfolk tokens.
        "anthemNames": {
            "Lord of Atlantis", "Master of the Pearl Trident",
            "Merrow Reejerey", "Vodalian Hexcatcher", "Merfolk Sovereign",
            # v1.2 (DEC-401): Attuma is a 7th +1/+1 lord; Patchwork Banner
            # (naming Merfolk) is an anthem artifact that pumps Namor too —
            # the commander pump is unmodeled (floors, not ceilings).
            "Attuma, Atlantean Warlord", "Patchwork Banner",
            # Roaming Throne (v1.3) doubles Namor's token trigger itself —
            # left unmodeled in the goldfish (floors, not ceilings).
        },
        "commanderPowerPerToken": 1,
    },
}

# DEC-405 — commander transform/free-deploy engine (sequel to DEC-385/393/404).
# Tony Stark casts at {1}{U} but the deck's engine is the BACK face: pay
# {4}{U}{R} ({2}{U}{R} with Training Grounds — activated abilities of creatures
# cost {2} less) to transform into a 5/5 flying haste body that, at the
# beginning of each of your combats, puts one artifact card from your hand onto
# the battlefield free — Equipment attach directly to him. The stock goldfish
# is blind to all of it. Model: (1) the transform is attempted each turn once
# the commander is in play, affordability-checked against the turn pool like
# any other cast; (2) once transformed, one artifact from hand, never a card
# reserved for the combo checks (reservedPieces, left in the hand), is
# deployed free at each combat via resolve_cast_effects (deployed creatures are
# summoning-sick; the record's combatReadyTurn handles that); (3) every
# deployed Equipment counts as attached, adding its configured power bonus (0
# when the table does not list it), and the commander swings each turn from
# the transform turn (haste) for
# (transformedPower + attached bonuses), doubled while an Equipment listed
# in doubleStrikeNames is attached. Configured kill-piece Equipment are held in hand as
# deploy fuel (mirrors the DEC-393 fuel-hold): the sim has no equip-cost path,
# so hard-casting them would strand them. Floors, not ceilings: the front-face
# {1},{T} artifact dig, Nexus of Becoming's second deploy stream, backup
# attachers (Armory Automaton / Kazuul's Toll Collector / Shuri), and paying
# equip costs for extra attachments are all unmodeled.
# Config keys:
#   transformCost / reducedTransformCost — activation pips; reduced applies
#       while `reducerName` is on the battlefield
#   transformedPower — back-face power (5/5 flying haste)
#   equipmentPower — Equipment name -> commander damage added while attached.
#       Values re-derived clause-by-clause from Scryfall oracle text
#       (2026-07-06): Excalibur +10/+0; Colossus Hammer +10/+10 (loses flying
#       — irrelevant in a blocker-less goldfish); Kaldra Compleat +5/+5;
#       Aettir and Priwen sets base P/T to your life total — modeled as a
#       conservative flat +15 (assumes ~20 life mid-game replacing the 5/5
#       base) because the goldfish tracks no life; Embercleave / The Reaver
#       Cleaver / Sword of the Animist +1/+1; Iron Man Armor +2/+1.
#       Mjölnir, Hammer of Thor at 0 (2026-11-25): "Double all damage equipped
#       creature would deal." is not credited (a question for the owner); it
#       is listed so the goldfish holds it for the free deploy, as the old
#       interaction classifier did by its "deals 2 damage to each creature"
#       text, instead of hard-casting it where it never attaches.
#   doubleStrikeNames — Equipment granting double strike (Fireshrieker,
#       Embercleave): doubles the commander's combat damage while attached.
# No fleet deck is configured: armory-protocol, the only one, left the fleet
# on 2026-11-27. The engine stays for a later deck; its tests carry that
# deck's config inline (DEPLOY_ENGINE in
# tests/test_export_simulation_results_helpers.py).
COMMANDER_DEPLOY_ENGINE: dict[str, dict] = {}

# DEC-472 — opponent-independent activated draw engines. The goldfish credits
# draw only on cast resolution (immediateDraw), so a repeatable tap engine like
# The One Ring reads as a one-shot cantrip: CAST_TURN_ACTIVATION_DRAW credits
# the cast-turn activation (draw 1) and nothing after. Model: each turn a
# configured permanent is on the battlefield, activate it once — the counter
# total grows by one and that many cards are drawn (activation n draws n).
# The cast-turn activation stays on the immediateDraw path, so per-turn
# escalation starts at 2 the following turn. `maxActivations` is the honest
# stopping rule for The One Ring's upkeep life loss (the goldfish tracks no
# life total): after n activations the pilot loses n life per upkeep, so a
# real pilot stops tapping around 4 — activations 1+2+3+4 = 10 cards, then 0.
# Floors, not ceilings: the on-cast protection turn and opponent-dependent
# engines (Rhystic Study / Mystic Remora taxes) are not modeled.
# Recurring draw triggers on opponents' turns (owner-approved 2026-11-17).
# The Theorist, Jace Beleren draws a card at the beginning of each opponent's
# draw step: 3 cards per turn cycle in the vanilla 4-player model (DEC-477).
# The goldfish has no opponent turns, so those cards are drawn at the start of
# each of your turns, from the turn after the permanent is cast (the first
# opponent draw steps come after your cast turn). No stopping rule: all three
# opponents stay in the game and the permanent survives (nothing attacks it
# in a goldfish).
# Config keys (per card name):
#   maxActivations — total activations including the cast turn (One Ring: 4)
#   drawsPerTurn — cards drawn at the start of each later turn (Jace: 3)
PERMANENT_DRAW_ENGINE = {
    # DEC-533: the One Ring stopping rule of DEC-472.
    "gathering-shadow": {
        "The One Ring": {"maxActivations": 4},
        "The Theorist, Jace Beleren": {"drawsPerTurn": 3},
    },
    "tidal-legion": {
        "The Theorist, Jace Beleren": {"drawsPerTurn": 3},
    },
    # chain-ignition: Jace's draws, as gathering-shadow and tidal-legion have them.
    "chain-ignition": {
        "The Theorist, Jace Beleren": {"drawsPerTurn": 3},
    },
    # scorched-orbit: the One Ring stopping rule, as gathering-shadow has it; the
    # owner-approved plan's part 6 (2026-12-09).
    "scorched-orbit": {
        "The One Ring": {"maxActivations": 4},
    },
}

# Cards whose draw ability is activated the turn they are cast, credited as
# their immediateDraw (immediate_draw_count skips activated abilities). The One
# Ring: its first activation, per DEC-472 (the PERMANENT_DRAW_ENGINE loop still
# seeds at 1). Azami, Lady of Scrolls: her cost is "Tap an untapped Wizard you
# control", with no {T} symbol, so she pays with herself the turn she enters.
# Floor: every other activated draw counts 0 on the cast turn.
CAST_TURN_ACTIVATION_DRAW = {
    "The One Ring": 1,
    "Azami, Lady of Scrolls": 1,
}

# X spells (owner-approved 2026-11-18): a card with {X} in its front-face mana
# cost keeps its place in the cast order, and when the cast loop reaches it, X
# is the largest value the mana left at that point pays after the coloured
# pips and the DEC-944 holds ({X}{X} costs two per X). Below X_SPELL_MIN_X the
# card stays in hand and the next candidate is tried. An X spell is never a
# mana source (build_goldfish_profile). Combo-line pieces and KEY_COMBOS
# assembly members with {X} are not under this rule: they are reserved, never
# cast from the hand (owner-approved 2026-11-23, decision C,
# build_goldfish_context), and the combo gate reads them from the hand at
# X = 0, except a piece its line's minX names, priced at that X
# (owner-approved 2026-11-19, extract_combo_lines). A commander with {X} named
# in a combo line's pieces (winConditions[]) is cast from the command zone at
# X = 0 with the line pieces; any other commander with {X}, one named only in
# a KEY_COMBOS slot included (the slot fills itself from the command zone and
# lists no member), falls under this rule and its holds (no commander in the
# fleet has {X}); to be decided when a deck has one. Effects at the paid X, and nothing
# else: a creature's combat and impact read mana value + X (x_cast_profile), the
# draws below, AMASS_ARMY_ENGINE's amassXNames, TOKEN_MAKER_ENGINE's perX
# token spells and COMMANDER_PING_ENGINE's X finishers (cast only when they
# win). Other token, life-loss, damage, tutor, pump and proliferate X
# spells are only re-timed. Floors: cost reducers, convoke and improvise
# only as SPELL_COST_REDUCERS credits them (the X is the one the reduced
# cost and the permanents convoke or improvise tap allow), Zimone's discount
# among them (fleet step 2, her own two counters a turn only).
# Over-credit: a free put (cascade, hatch, deploy) resolves the printed
# profile, so an X creature scores its printed mana value and an X draw spell
# its printed-text draw (Kinetic Ooze 1), where by the rules X is 0 there.
X_SPELL_MIN_X = 1

# Cards an X spell draws as it is cast or enters: (the count in words, the
# count from the paid X and the number of times the commander was cast from
# the command zone; the goldfish casts it at most once). Oracle text from
# data/card-metadata.json, 2026-11-18. A cast with X paid uses these in place
# of immediateDraw; the methodology names each deck's own entries in words.
X_SPELL_DRAW = {
    # "you gain half X life and draw half X cards. Round down each time."
    # (cast trigger)
    "Hydroid Krasis": ("half X rounded down", lambda x, commander_casts: x // 2),
    # "When Wan Shi Tong enters, put X +1/+1 counters on him. Then draw half
    # X cards, rounded down."
    "Wan Shi Tong, Librarian": ("half X rounded down",
                                lambda x, commander_casts: x // 2),
    # "Draw X cards. Then you may put a permanent card with mana value X or
    # less from your hand onto the battlefield tapped." (the put is not
    # modelled)
    "Mind into Matter": ("X", lambda x, commander_casts: x),
    # "Draw X cards, then discard a card." (the discard is not modelled)
    "Pull from Tomorrow": ("X", lambda x, commander_casts: x),
    # "Draw X cards." (its convoke: SPELL_COST_REDUCERS, fleet step 3)
    "Transcendent Message": ("X", lambda x, commander_casts: x),
    # "Target player draws X cards plus an additional card for each time
    # they've cast a commander from the command zone this game."
    "Commander's Insight": ("X plus one per commander cast",
                            lambda x, commander_casts: x + commander_casts),
    # "Target player draws 2ˣ cards."
    "Mathemagics": ("2^X", lambda x, commander_casts: 2 ** x),
    # "If X is 5 or more, you draw a card." (enters trigger)
    "Kinetic Ooze": ("one card only at X 5 or more",
                     lambda x, commander_casts: 1 if x >= 5 else 0),
}

# DEC-533 — commander amass-Army engine (sequel to DEC-385/393/404/405).
# Sauron, the Dark Lord: "Whenever an opponent casts a spell, amass Orcs 1."
# The goldfish is a solitaire — it can see neither opponent casts nor the
# single growing Army token, so the deck's primary clock reads zero. Model:
# one Army creature tracked as a counter total.
#  * Opponent casts: credit a floor of one spell per opponent per turn cycle
#    (3 batches/turn, vanilla 4-player model per DEC-477) while the commander
#    is on the battlefield.
#  * amassOnResolve: one-shot amass credited when the named card is cast
#    (Book of Mazarbul's chapter I+II credited once on cast). Foray of Orcs is
#    a removal-spot sorcery in gathering-shadow, held back as interaction
#    (goldfish_holds_back), so its amass is never credited.
#  * amassXNames: amass X spells, credited with the X paid for them (see
#    X_SPELL_MIN_X above).
#  * amassPerTurn: repeatable attack/begin-of-combat/connect triggers, credited
#    each turn starting the turn AFTER the permanent lands (no haste). March
#    from the Black Gate additionally requires a combat-ready Army (its
#    trigger is "whenever an Army you control attacks").
#  * batchBonusName (Mauhur): replacement effect, +1 counter per batch.
#  * batchDamageName (The Great Goblin): 2 noncombat damage per batch while
#    on the battlefield.
#  * The Army swings every turn from the turn after it was created (amass
#    onto an existing Army never resets readiness); combat damage = counter
#    total. An Army created by the opponent-cast amass credited at the start
#    of your turn already existed before that turn began (the opponents cast
#    those spells on their turns), so it swings that same turn.
#  * Ring-temptation draw: each tempt with Sauron out may discard the hand
#    and draw four. Floor: only Call of the Ring's guaranteed upkeep tempt
#    plus one Army-connect tempt per attacking turn are converted, and only
#    when hand size <= temptDrawHandMax (net +2 or better); discarded cards
#    are simply lost (no graveyard re-buy credit).
# Floors, not ceilings: Saruman's ward, Nazgul/In the Darkness Bind Them/
# Soothing of Smeagol tempts, Witch-king sacrifice punisher, Gorbag/Moria
# Marauder connect draws, Barad-dur activations, Orcish Bowmasters' ping and
# amass ("When this creature enters and whenever an opponent draws a card
# except the first one they draw in each of their draw steps, this creature
# deals 1 damage to any target. Then amass Orcs 1."), and all graveyard
# re-buys (Reanimate/Gathering of Darkness/Along the Crooked Way) are
# unmodeled.
AMASS_ARMY_ENGINE = {
    "gathering-shadow": {
        "opponentCastsPerTurn": 3,
        "amassOnResolve": {
            "Gothmog, Morgul Lieutenant": 1,
            "Grishn\u00e1kh, Brash Instigator": 2,
            "The Mouth of Sauron": 2,
            "Great Goblin, Foul-Hearted": 3,
            "Sauron, Lord of the Rings": 5,
            "March from the Black Gate": 1,
            "Book of Mazarbul": 3,
            "Treason of Isengard": 2,
            "Swarming of Moria": 2,
            "Gathering of Darkness": 3,
            "Foray of Orcs": 2,
            "Orcish Medicine": 1,
        },
        # "Amass Orcs X" (Summons of Saruman; Assault on Osgiliath).
        "amassXNames": {"Summons of Saruman", "Assault on Osgiliath"},
        "amassPerTurn": {
            "March from the Black Gate": 1,
            "Warg Rider": 2,
            "Great Goblin, Foul-Hearted": 3,
            "Corsairs of Umbar": 3,
        },
        # Saruman, the White Hand: amass Orcs X per own noncreature cast (X =
        # that spell's mana value, which on the stack counts the X paid)
        "perNoncreatureCastMV": "Saruman, the White Hand",
        "batchBonusName": "Mauh\u00far, Uruk-hai Captain",
        "batchDamageName": "The Great Goblin",
        "batchDamage": 2,
        "temptPermanents": ["Call of the Ring"],
        "temptDrawHandMax": 2,
    },
}

# DEC-938 — commander hatch engines (sequel to DEC-385/393/404/405/533).
# Creatures only ever reach the goldfish battlefield by being cast from hand, so
# a commander whose whole plan is "sacrifice a token, put the top creature card
# onto the battlefield" reads as zero. Atla Palani, Nest Tender: "{2}, {T}:
# Create a 0/1 green Egg creature token with defender. Whenever an Egg you
# control dies, reveal cards from the top of your library until you reveal a
# creature card. Put that card onto the battlefield and the rest on the bottom."
# Model: Eggs are a counter, Egg deaths are gated on a real sacrifice outlet,
# and each death runs `hatch_from_library` — the DEC-385 cascade dig without the
# mana-value filter, resolving through the DEC-405 free put-onto-battlefield
# path so a hatch credits impact/combat/draw exactly like a cast but never
# re-triggers a cast-gated model (CR 707.10 reasoning; a put is not a cast).
#
# Config keys:
#   activationCost        — pips per commander activation ({2})
#   maxEggsPerTurn        — own-turn activation cap before token doublers (4)
#   maxHatchesPerTurn     — hard cap on hatches per turn; the Thornbite infinite
#                           is scored by the combo systems, not here (8)
#   instantOutletNames    — free, unlimited instant-speed sacrifice outlets
#   limitedOutletNames    — instant-speed outlets usable once per untap
#   sorceryOutletName/Cost/Draw — Skullclamp: own-turn Eggs only, {1} per Egg,
#                           credits its two-card draw (equip is sorcery-speed,
#                           so it never serves opponent-turn Eggs)
#   combatOutletNames     — free sacrifice of one Egg at your combat
#                           (Palani's Hatcher)
#   tokenDoublerNames     — each doubles every Egg created (Mondrak/Elspeth: x4)
#   extraHatchNames       — each adds one hatch per Egg death (Annie Joins Up
#                           doubles Atla's legendary trigger; Roaming Throne
#                           naming Shaman doubles it again — three with both)
#   untapperName/untapperRequiresName — Thornbite Staff untaps the commander as
#                           an Egg dies to any outlet; a further activation that
#                           turn only while Ashnod's Altar is out (its {C}{C}
#                           pays it); and only if the Staff was already on the
#                           battlefield when the
#                           commander entered (the sim has no equip path, so the
#                           free "whenever a Shaman enters, attach" is the only
#                           way it lands; its Equip {4} is a floor: a Staff cast
#                           after her never attaches)
#   untapStepName/untapStepActivations — Seedborn Muse: three extra activations
#                           on opponents' untap steps, free (lands untap too);
#                           those hatches are ready next turn regardless of haste
#   entryEggNames/entryEggDoublerName — Eggs made on entry (Palani's Hatcher's
#                           two, doubled again by Elesh Norn's ETB doubling)
#   landfallEggNames      — one Egg per land drop from the turn after entry
#                           (Nesting Dragon)
#   combatHatchNames/legendaryTriggerDoublerName — Raph & Mikey, Troublemakers
#                           hatch once per combat while combat-ready, and that
#                           creature attacks the same combat; Annie doubles it
# Floors, not ceilings: no blockers and no opponents; Eggs left unsacrificed
# carry over but never block or trade; Palani's Hatcher's 3/3 Dinosaur token and
# Nesting Dragon's 2/2 Dragon token are not credited; Maskwood Nexus making
# every creature an Egg, Zopandrel's and Mondrak's paid sacrifice outlets,
# Elesh Norn doubling Nesting Dragon's landfall trigger, extra land drops from
# ramp spells, and hatching on opponents' end steps beyond Seedborn are all
# unmodelled.
# The Great Henge's entering trigger (owner decisions of 2026-12-02, the
# Henge plan): "Whenever a nontoken creature you control enters, put a +1/+1
# counter on it and draw a card." Keyed by card name, read in any deck that
# runs the card; creature_entry_triggers, called by resolve_cast_effects where
# every creature card enters (a cast from the hand or the command zone, a
# hatch), credits it while the card is on the battlefield: per creature
# entering, "counters" added to its combat value (decision 2: a +1/+1 counter
# is +1 combat, as LIFE_GAIN_ENGINE credits its counters) and "draws" cards
# while the library has one (mandatory). A card drawn off a cast creature can
# be cast later that turn; one drawn off a hatch is not cast until the next
# turn (decision 3: hatches come after the turn's casts), though the combo
# check, which reads the hand after combat, sees it. Elesh Norn doubles it,
# her own entry included (decision 4, entry_trigger_times). The Henge's own
# cost reduction keeps reading printed power plus X (SPELL_COST_REDUCERS), not
# the counter; the combat multipliers scale the whole combat value, the
# counter included. Each hatch's trigger resolves before the next hatch,
# though an instant-speed sacrifice outlet would let a pilot hatch first: a
# stated limit that reads low (creatures the Henge draws are no longer found
# by later hatches). The simulator does not discard down to seven, so no
# draw is lost to hand size: that reads high. Floors (stated in each deck's
# method text, with a few of its cards as examples,
# creature_entry_methodology): cards that double, add, remove or react to
# +1/+1 counters and cards and checks that read power do not see the counter;
# the draw other cards make when another creature enters or is cast is not
# credited (decision 1: the Henge alone), though a card's own draw as it
# enters is. A land creature entering as a land drop
# (put_land_onto_battlefield) does not pass here: no Henge deck runs one.
# A card added here needs its method text first: build_goldfish_context
# refuses one for which creature_entry_methodology writes nothing. No guard
# test reads the class yet (decision 5).
CREATURE_ENTRY_TRIGGERS = {
    "The Great Henge": {"counters": 1, "draws": 1},
}

# Elesh Norn, Mother of Machines: "If a permanent entering causes a triggered
# ability of a permanent you control to trigger, that ability triggers an
# additional time." Read by entry_trigger_times: the hatch engine's entry Eggs
# (entryEggDoublerName) and CREATURE_ENTRY_TRIGGERS.
ENTRY_TRIGGER_DOUBLER = "Elesh Norn, Mother of Machines"

COMMANDER_HATCH_ENGINE = {
    "broodfire-hatchery": {
        "activationCost": {"generic": 2},
        "maxEggsPerTurn": 4,
        "maxHatchesPerTurn": 8,
        "instantOutletNames": {"Ashnod's Altar", "Phyrexian Altar",
                               "Goblin Bombardment"},
        "limitedOutletNames": {"High Market"},
        "sorceryOutletName": "Skullclamp",
        "sorceryOutletCost": {"generic": 1},
        "sorceryOutletDraw": 2,
        "combatOutletNames": {"Palani's Hatcher"},
        "tokenDoublerNames": {"Mondrak, Glory Dominus", "Elspeth, Storm Slayer"},
        "extraHatchNames": {"Annie Joins Up", "Roaming Throne"},
        "untapperName": "Thornbite Staff",
        "untapperRequiresName": "Ashnod's Altar",
        "untapStepName": "Seedborn Muse",
        "untapStepActivations": 3,
        "entryEggNames": {"Palani's Hatcher": 2},
        "entryEggDoublerName": ENTRY_TRIGGER_DOUBLER,
        "landfallEggNames": {"Nesting Dragon"},
        "combatHatchNames": {"Raph & Mikey, Troublemakers"},
        "legendaryTriggerDoublerName": "Annie Joins Up",
    },
}

# Token makers (owner-approved 2026-11-18; sequel to DEC-404). The goldfish's
# combat counts creature cards only, so a deck whose army is mostly tokens
# reads as if its token makers did nothing. Model: the makers below mint into
# the DEC-404 token ledger (swarm_tokens_new / swarm_tokens_ready in
# simulate_goldfish_game) and its combat convention applies unchanged: each
# creature token attacks every turn from the turn after it is made for
# tokenPower plus one per anthem on the battlefield, and tokens made tapped
# and attacking deal damage the turn they are made. Every creature token able
# to attack attacks; no token is ever removed, sacrificed or spent. Food
# counts only for the commander draw below.
# Each resolution, trigger or activation is one creation event: Peregrin Took
# adds one Food to it, then each doubler on the battlefield doubles every
# token of it. The controller orders replacement effects (CR 616.1), and this
# order makes the most. Peregrin Took's ruling: the Food gets whatever the
# effect specifies for its tokens, so a Food made with tokens that enter
# tapped and attacking enters tapped.
# Commander draw. Baylen, the Haymaker: "Tap three untapped tokens you
# control: Draw a card." The cost has no {T} symbol, so it works the turn he
# is cast and summoning-sick tokens can pay; a token that attacked stays
# tapped until your next untap step and cannot. So at the last opponent's end
# step before each of your turns, while the commander is on the battlefield,
# he draws one card per commanderDrawTokens untapped tokens: every Food
# except any that entered tapped on your last turn, and the creature tokens
# made on your last turn, which could not attack yet. Those tokens untap in
# your untap step, and the cards arrive with the opponents'-turn draws,
# before your upkeep.
# Config keys (oracle text from data/card-metadata.json, 2026-11-18):
#   onResolve — (creature tokens, Food) a card makes as it resolves or enters
#   perX — creature tokens per X paid (the X spell rule, X_SPELL_MIN_X)
#   attackMakers — "whenever you attack": creature tokens made tapped and
#       attacking each attack, from the turn after the maker was cast
#   growingAttackMakers — the same, with a +1/+1 counter first and then one
#       token per counter (1, 2, 3 ...)
#   landfallMakers — one creature token per natural land drop while on the
#       battlefield; the drop comes before the turn's casts, so from the turn
#       after the maker was cast
#   activatedMakers — one creature token for this cost (without the
#       maker's own {T}), at most once per turn, paid after combat out of the
#       mana the turn's casts left, in name order. The maker must be untapped
#       and is tapped for it; a land maker's own mana leaves the pool.
#   needsTappedCreature — activated makers whose cost untaps a tapped
#       creature you control: only while a creature is tapped (it attacked,
#       was tapped for mana or was tapped for convoke), which the cost then
#       untaps
#   doublerNames / extraFoodName — the replacements above
#   artifactTokensReplacedBy — a permanent that turns artifact tokens into
#       creatures the engine does not credit: while it is on the battlefield
#       no new Food is credited
#   tokenPower / anthemNames — the DEC-404 combat convention
#   commanderDrawTokens — untapped tokens the commander taps per card
#   excluded — (reason, cards) for every other card in the deck that makes
#       or replaces tokens; a test fails when a deck card that does is in
#       neither this config nor this list
#   notCredited / notModeled — the deck's other floors, for the methodology
# The commander's own mana ability is not modelled under this engine
# (build_goldfish_context).
TOKEN_MAKER_ENGINE = {
    "stampede-acres": {
        "onResolve": {
            # "Choose one — • Create two 1/1 red Goblin creature tokens. •
            # Target creature gets +X/+X ..." (the token mode)
            "Frontline Rush": (2, 0),
            # "When this enchantment enters, create two 1/1 green and white
            # Citizen creature tokens." Its "Tap three untapped creatures you
            # control: Create a Treasure token." is not modelled.
            "Prosperous Partnership": (2, 0),
            # "When this artifact enters, create a 1/1 white Spirit creature
            # token with flying."
            "Staff of the Storyteller": (1, 0),
            # "When Rosie Cotton enters, create a Food token."
            "Rosie Cotton of South Lane": (0, 1),
        },
        "perX": {
            # "Create X 1/1 white Warrior creature tokens."
            "Secure the Wastes": 1,
            # "Create X 1/1 green and white Citizen creature tokens. ..."
            "Grand Crescendo": 1,
            # "Create X 1/1 white Soldier creature tokens with lifelink."
            "March of the Multitudes": 1,
            # "... Create twice X 1/1 black and green Pest creature tokens ..."
            "Pest Infestation": 2,
        },
        # "Whenever you attack, for each opponent, create a 1/1 white Human
        # creature token that's tapped and attacking that player ..."
        # (three opponents)
        "attackMakers": {"Adeline, Resplendent Cathar": 3},
        # "Whenever you attack with one or more non-Gnome creatures, put a
        # +1/+1 counter on Anim Pakal, then create X 1/1 colorless Gnome
        # artifact creature tokens that are tapped and attacking, where X is
        # the number of +1/+1 counters on Anim Pakal." (he attacks himself)
        "growingAttackMakers": {"Anim Pakal, Thousandth Moon"},
        "landfallMakers": {
            # "Landfall — Whenever a land you control enters, create a 1/1
            # green Insect creature token. If you control six or more lands,
            # create a token that's a copy of this creature instead." One
            # token either way; the copies' own landfall is not modelled.
            "Scute Swarm",
            # "Landfall — ... If you didn't create a token this way, create a
            # 1/1 green Insect creature token." (cast as a creature, not
            # bestowed)
            "Springheart Nantuko",
        },
        "activatedMakers": {
            # "{W}, {T}, Untap a tapped creature you control: Create a 1/1
            # green and white Citizen creature token."
            "Halo Fountain": {"W": 1},
            # "{2}{W}{W}, {T}: Create a 1/1 white Human creature token." Its
            # own {T}: the Castle must be untapped and is tapped for it.
            "Castle Ardenvale": {"generic": 2, "W": 2},
        },
        "needsTappedCreature": {"Halo Fountain"},
        # "If an effect would create one or more tokens under your control,
        # it creates twice that many of those tokens instead." and, Mondrak
        # and Elspeth, "If one or more tokens would be created under your
        # control, twice that many of those tokens are created instead."
        # Elspeth's +1 Soldier is not credited (notCredited).
        "doublerNames": {"Anointed Procession", "Mondrak, Glory Dominus", "Elspeth, Storm Slayer"},
        # "If one or more tokens would be created under your control, those
        # tokens plus an additional Food token are created instead."
        "extraFoodName": "Peregrin Took",
        # "If one or more artifact tokens would be created under your control,
        # that many 5/5 red Dragon creature tokens with flying are created
        # instead." Its ruling: anything else the effect specifies (tapped,
        # attacking) still applies. The Dragons are not credited (it is in
        # `excluded`), so while it is on the battlefield no new Food is
        # credited either; Anim Pakal's Gnomes (artifact creature tokens) stay
        # 1/1 attackers where they would be 5/5 flying ones.
        "artifactTokensReplacedBy": "Draconic Visitor",
        "tokenPower": 1,
        # "Creatures you control get +1/+1." The only static anthem credited
        # (Caretaker's Talent's level 3 is in notModeled).
        "anthemNames": {"Warleader's Call"},
        "commanderDrawTokens": 3,
        "excluded": (
            # Tithe's opponent may pay {2}; the Queen recruits on an
            # opponent's first noncreature spell.
            ("their tokens depend on opponents' choices",
             ("Smothering Tithe", "The Queen of Dale")),
            # "Whenever an opponent draws their second card each turn, you
            # create a Treasure token. / {2}{W}: Two target players each draw
            # a card." The second draw can come on any turn, its own
            # activations included.
            ("its Treasure needs an opponent's second draw in a turn: the "
             "goldfish models no opponent draws and never activates its {2}{W}",
             ("Gleaming Splendor",)),
            # A removal-spot instant and a removal-board sorcery:
            # goldfish_holds_back.
            ("never cast: held back as interaction",
             ("Artifact Mutation", "The Battle of Bywater")),
            # "Mobilize 2 (Whenever this creature attacks, create two tapped
            # and attacking 1/1 red Warrior creature tokens. Sacrifice them at
            # the beginning of the next end step.)"
            ("its Warriors are sacrificed at the end of the turn they attack, "
             "and the token ledger never removes a token", ("Voice of Victory",)),
            # Flurry: "Whenever you cast your second spell each turn, ..."
            ("tokens only on the second spell in a turn",
             ("Aligned Heart", "Cori-Steel Cutter")),
            # Level 2's copy of a token; the {8} sacrifice for an Eldrazi.
            ("one-shot activations", ("Caretaker's Talent", "Idol of Oblivion")),
            # "Whenever one or more +1/+1 counters are put on this creature,
            # you may create a 1/1 green Squirrel creature token."
            ("Squirrels from +1/+1 counters: with Rosie Cotton of South Lane "
             "they are the infinite the combo gate scores", ("Scurry Oak",)),
            # See artifactTokensReplacedBy above.
            ("its 5/5 flying Dragons are not credited: while it is on the "
             "battlefield no new Food is credited, and Anim Pakal's Gnomes "
             "count as 1/1s", ("Draconic Visitor",)),
        ),
        # The rest of this deck's floors, as the methodology states them.
        "notCredited": (
            "token copies' own landfall",
            "landfall from lands a fetch land or ramp spell puts onto the "
            "battlefield",
            "the makers' other abilities (Prosperous Partnership's Treasure)",
            "Elspeth, Storm Slayer's +1 Soldier token",
            "an attack maker's trigger on the turn it is cast (another creature "
            "attacking would trigger it)",
        ),
        "notModeled": (
            "the commander's mana and +1/+1 counter abilities",
            "Halo Fountain's draw and win abilities",
            "Treasure and Food being spent",
            "untaps on opponents' turns (Seedborn Muse, Drumbellower)",
            "Caretaker's Talent's level 3 anthem (\"Creature tokens you control "
            "get +2/+2.\")",
            "noncombat token payoffs (Impact Tremors, Purphoros, Warleader's "
            "Call's ping)",
            "token-draw payoffs (Caretaker's Talent, Bennie Bracks, Belladonna "
            "Took, Staff of the Storyteller's story counters, Idol of Oblivion, "
            "Peregrin Took's Foods)",
        ),
    },
}

# Life-gain engine (owner-approved 2026-11-30, the simulator plan's Part 2,
# first release). The goldfish tracks no life total, so a deck whose plan is
# gaining life read as if its gains did nothing. Model: a gain event is one
# instance of "you gain life"; the engine counts them and credits what they
# trigger. Gain events:
#   * a permanent of ours entering: each card on the battlefield that sees it
#     (life_gain_entry_events);
#   * a spell the goldfish casts (the commander from the command zone
#     included), as it is cast and paid for: a castGain permanent on the
#     battlefield, a manaGain source or a source that gives an opponent a
#     creature whose mana the payment spends first (life_gain_cast_events).
#     Their mana counts only when the goldfish spends it on a cast: it never
#     taps them just to gain life (reads low: a pilot would tap The Great
#     Henge every turn), and the combo check's trial payment fires neither;
#   * each attacking lifelink creature, one event per creature (Archangel of
#     Thune ruling, 2020-08-07), after its combat damage.
# Timing: a gain made by casting a spell or while paying for it happens before
# that spell resolves, so the permanent being cast is not on the battlefield
# for it; a gain from entering happens after. The Lotus maker makes a Lotus on
# the first gain event each turn while it is on the battlefield: made before
# combat, the turn's remaining casts can use it; made in combat, it can pay
# the combo check and the combo-assembly check after combat (both read the
# turn's pool, and neither spends it) and otherwise stays for later turns
# (there is no second round of casts after combat). Mana left over from a
# Lotus sacrificed before combat follows the exporter's existing rule and can
# still pay those checks after combat (this can read high; how often is not
# measured). The Lotus is an artifact of ours entering.
# Config keys (oracle text from data/card-metadata.json, 2026-11-30):
#   lotusMaker — "Whenever you gain life, create a colorless artifact token
#       named Lotus with "{T}, Sacrifice this token: Add three mana of any one
#       color." This ability triggers only once each turn." (LOTUS_TOKEN_META)
#   anyCreatureEnters — "Whenever another creature enters, you (may) gain 1
#       life.": ours and, with the Spirit a manaOpponentCreature source gives,
#       an opponent's
#   ownCreatureEnters — "Whenever another creature you control enters, you
#       gain 1 life." ("a creature you control" on Case of the Uneaten Feast,
#       which is no creature)
#   ownCreatureOrPlaneswalkerEnters — "Whenever another creature or
#       planeswalker you control enters, you gain 1 life.": a creature of ours
#       as ownCreatureEnters, and a planeswalker of ours (the goldfish casts
#       them); owner-approved 2026-12-08
#   creatureOrArtifactEnters — "Whenever <it> or another creature or artifact
#       you control enters, you gain 1 life.": itself included
#   opponentCreatureEnters — "Whenever a creature an opponent controls enters,
#       you gain 1 life."
#   castGain — "Whenever you cast a spell, you gain 1 life for each spell
#       you've cast this turn.": also the tutor cast on an opponent's turn
#       (top_tutor_choice), a gain of that turn
#   manaGain — a mana ability that gains life: "{T}: Add {G}{G}. You gain 2
#       life."
#   manaOpponentCreature — "Whenever you tap this land for mana, target
#       opponent creates a 1/1 colorless Spirit creature token."
#   lifelinkNames — creatures with lifelink
# +1/+1 counters (life_gain_counters): each gain event puts them, and each
# adds one to the creature's combat value, with no cap (as in the Army
# engine); a counter placed before combat adds to that combat, and the
# counters a lifelink hit makes do not add to that same hit. A known limit: a
# creature with vigilance that taps for mana (Faeburrow Elder) still attacks on
# a turn its mana paid for a spell (M9), so counters from that spell, and
# casts paid by a Lotus its gains make, can reach an attack it could not have
# joined. This reads high: two scratch measurements made on 2026-11-30, with
# Faeburrow Elder in the list, put the excess at about 0.2 and 1.6 points of
# lethal by turn 6, with the same win turn in both (owner decision 2026-11-30:
# a stated limit, not modelled).
#   selfCounters — "Whenever you gain life, put a +1/+1 counter on this
#       creature." (or on <it>)
#   teamCounters — "Whenever you gain life, put a +1/+1 counter on each
#       creature you control."
#   targetCounters — "Whenever you gain life, put a +1/+1 counter on target
#       creature or enchantment you control.": on the creature with the
#       highest combat value among the untapped creatures on the battlefield
#       since before this turn (attack_candidates), the first on the
#       battlefield among equals, or on itself when there is none. Before
#       combat those are the creatures the goldfish could still declare as
#       attackers (the test the attacker selection uses); one it picks that
#       is tapped for mana later that turn, or kept home for a combo line's
#       mana, does not attack (reads low). After combat damage the same test
#       is kept by convention: an untapped creature (a vigilant attacker, one
#       that stayed home), else itself. Heliod, Sun-Crowned is a creature
#       only at devotion to white five (creature_now): below it he sets off
#       no creature-entering trigger and gets no teamCounters counter. The
#       goldfish's attack rule ignores devotion, so he still attacks (a known
#       limit).
#   triggerDoubler — "If you gaining life causes a triggered ability of a
#       permanent you control to trigger, that ability triggers an
#       additional time.": each counter trigger above twice. It makes no
#       second Lotus (the Lotus maker's ability triggers only once each turn),
#       as the deck's notes assume; no ruling settles it.
# Opponents' turns, by the fleet's convention (AMASS_ARMY_ENGINE's
# opponentCastsPerTurn, DEC-477's four-player model): each opponent casts one
# spell per turn cycle. Those spells are credited at the start of each of your turns,
# before your upkeep, one spell on each opponent's turn since your last turn.
#   opponentCastsPerTurn — opponent spells per turn cycle (3)
#   opponentCastCounters — "Whenever an opponent casts a spell, put a +1/+1
#       counter on this creature and you gain 1 life.": for each spell, when
#       on the battlefield since before your turn, one counter on itself and
#       one gain event on that opponent's turn, so with the Lotus maker out
#       each of those turns can make one Lotus
#   notCredited — (reason, ((card, ability, fragments), ...)): every other
#       ability of the deck that gains life or reacts to it, and the
#       engine-adjacent ones the plan names, each quoting a fragment of each
#       line of the card's text it covers; the methodology states the
#       abilities with their reasons. LifeGainEngineTableGuardTests fails when
#       an ability of a deck card that gains life or reacts to it is neither
#       credited by a key above nor quoted here.
LIFE_GAIN_ENGINE = {
    "perpetual-bloom": {
        "lotusMaker": "Kwia Vigorbloom",
        # Soul's Attendant and Auriok Champion: "you may gain 1 life".
        "anyCreatureEnters": {"Soul Warden", "Soul's Attendant", "Essence Warden", "Auriok Champion"},
        "ownCreatureEnters": {"Prosperous Innkeeper", "Case of the Uneaten Feast"},
        "ownCreatureOrPlaneswalkerEnters": {"Liliana the Faultless"},
        "creatureOrArtifactEnters": {"Haliya, Guided by Light"},
        "opponentCreatureEnters": {"Authority of the Consuls"},
        "castGain": {"Aetherflux Reservoir"},
        "manaGain": {"The Great Henge"},
        "manaOpponentCreature": {"Forbidden Orchard"},
        # "Flying, vigilance, lifelink, ward {2}"; "Flying / Lifelink";
        # "Lifelink" (Serra Ascendant, Enlightened Confidant).
        "lifelinkNames": {"Kwia Vigorbloom", "Archangel of Thune", "Serra Ascendant", "Enlightened Confidant"},
        "selfCounters": {"Ajani's Pridemate", "Essence Channeler", "Tigra, Feline Fury", "Exemplar of Light",
                         "Dr. Beverly Crusher"},
        "teamCounters": {"Archangel of Thune"},
        "targetCounters": {"Heliod, Sun-Crowned"},
        "triggerDoubler": "Dr. Beverly Crusher",
        "opponentCastsPerTurn": 3,
        "opponentCastCounters": {"Sunscorch Regent"},
        "notCredited": (
            ("the goldfish activates none", (
                ("Ajani Resolute", "Ajani Resolute's loyalty abilities",
                 ("0: You gain 1 life.", "named Ajani's Pridemate with")),
                ("Ajani, Strength of the Pride", "Ajani, Strength of the Pride's loyalty abilities",
                 ("You gain life equal to the number of creatures", "named Ajani's Pridemate with",
                  "If you have at least 15 life more")),
                ("Castle Ardenvale", "Castle Ardenvale's token", ("Create a 1/1 white Human creature token",)),
                ("Heliod, Sun-Crowned", "Heliod, Sun-Crowned's lifelink ability",
                 ("Another target creature gains lifelink",)),
                ("Bloombrute", "Bloombrute's lifelink ability", ("Target creature gains trample and lifelink",)),
                ("Dawn of Hope", "Dawn of Hope's lifelink Soldier",
                 ("Create a 1/1 white Soldier creature token with lifelink",)),
                ("Aetherflux Reservoir", "Aetherflux Reservoir's 50 damage for 50 life", ("Pay 50 life:",)),
            )),
            ("the goldfish does not solve a Case", (
                ("Case of the Uneaten Feast", "Case of the Uneaten Feast's solved ability",
                 ("You've gained 5 or more life",)),
            )),
            ("the goldfish does not model loyalty", (
                ("Ajani Resolute", "Ajani Resolute's loyalty counter on a gain",
                 ("put a loyalty counter on Ajani",)),
            )),
            ("the goldfish does not make the Treasure", (
                ("Prosperous Innkeeper", "Prosperous Innkeeper's Treasure and Haliya's gain from it",
                 ("create a Treasure token",)),
            )),
            ("the goldfish tracks no life total", (
                ("Serra Ascendant", "Serra Ascendant's +5/+5 and flying, so she keeps her combat value",
                 ("30 or more life",)),
                ("Storm Herd", "Storm Herd's Pegasus tokens, so it is cast for no effect",
                 ("where X is your life total",)),
            )),
            ("cards drawn or put into the hand from life gain or from its counters are a later layer", (
                ("Bloombrute", "Bloombrute's draw", ("Whenever you gain life, draw a card.",)),
                ("Dawn of Hope", "Dawn of Hope's draw", ("Whenever you gain life, you may pay {2}",)),
                ("Enlightened Confidant", "Enlightened Confidant's surveil and the card it puts into the hand",
                 ("if you gained life this turn, surveil 1",)),
                ("Exemplar of Light", "Exemplar of Light's draw", ("counters on this creature, draw a card",)),
                ("Haliya, Guided by Light", "Haliya's draw", ("draw a card if you've gained 3 or more life",)),
                ("Kutzil, Malamet Exemplar", "Kutzil, Malamet Exemplar's draw",
                 ("deals combat damage to a player, draw a card",)),
                ("Mikey & Leo, Chaos & Order", "Mikey & Leo, Chaos & Order's draw",
                 ("Whenever you put a counter on a creature you control, draw a card",)),
                ("The Gaffer", "The Gaffer's draw", ("if you gained 3 or more life this turn, draw a card",)),
                ("Well of Lost Dreams", "Well of Lost Dreams' draw", ("Whenever you gain life, you may pay {X}",)),
            )),
            # Held back as interaction (goldfish_holds_back) or reserved as a
            # line's cast piece (reservedPieces).
            ("never cast: the goldfish holds them in the hand", (
                ("Akroma's Will", "Akroma's Will", ("gain lifelink, indestructible",)),
                ("Restoration Magic", "Restoration Magic", ("You gain 3 life.", "You gain 6 life.")),
                ("Swords to Plowshares", "Swords to Plowshares", ("gains life equal to its power",)),
                ("Teferi's Protection", "Teferi's Protection", ("your life total can't change",)),
                ("Vigorbloom Charm", "Vigorbloom Charm", ("You draw a card and gain 3 life.",)),
            )),
        ),
    },
}

# The Lotus token LIFE_GAIN_ENGINE's lotusMaker creates, as Kwia Vigorbloom's
# text defines it: "a colorless artifact token named Lotus with "{T},
# Sacrifice this token: Add three mana of any one color."" (its type line as
# the deck's tokens[] record has it). A token has no mana cost: "{0}" gives it
# its mana value of 0 and lets build_goldfish_profile read it (the goldfish
# never casts it).
LOTUS_TOKEN = "Lotus"
LOTUS_TOKEN_META = {
    "type_line": "Token Artifact",
    "mana_cost": "{0}",
    "cmc": 0.0,
    "colors": [],
    "oracle_text": "{T}, Sacrifice this token: Add three mana of any one color.",
}

# DEC-938 — team-haste rule. The goldfish profile scores combat from mana value
# plus a keyword list and ignores printed Haste fleet-wide, so a deck whose
# whole point is "the fatty that just entered attacks now" is measured a full
# turn slow on every body. Generic opt-in mechanism, one deck configured today:
# a creature that enters — cast or hatched — while any source is on the
# battlefield is combat-ready the turn it entered, and `printedHasteNames`
# creatures are ready on entry regardless.
#
# Sources split by how they behave for a creature that is ALREADY on the
# battlefield when the source lands (DEC-938 review):
#   staticNames / staticPairs — continuous grants ("Creatures you control have
#       haste"). They cover creatures already out, so a permanent that needs to
#       be untapped-and-unsick this turn can check them live.
#   entryGatedNames — replacement effects that only apply as a creature enters
#       (Rhythm of the Wild's riot). They never haste a creature that was
#       already on the battlefield, so they only count through the entry-time
#       record written when that creature entered.
# Lightning Greaves is deliberately absent: single target, and the sim has no
# equip path.
COMMANDER_HASTE_SOURCES = {
    "broodfire-hatchery": {
        # Rising of the Day left at DEC-935 round 6 (Fecund Greenshell took the
        # slot; its Egg-side card advantage is not modelled — a floor).
        "staticNames": set(),
        # Palani's Hatcher grants haste to other Dinosaurs; Maskwood Nexus makes
        # every creature you control every creature type.
        "staticPairs": [("Palani's Hatcher", "Maskwood Nexus")],
        # Surrak and Goreclaw: haste on each other nontoken creature as it
        # enters (DEC-935 round 5) — entry-time only, like riot.
        "entryGatedNames": {"Rhythm of the Wild", "Surrak and Goreclaw"},
        "printedHasteNames": {"Raph & Mikey, Troublemakers"},
    },
}

# DEC-940 (DEC-935 Phase 2) — combat modifiers: extra combat phases and power
# multipliers. The goldfish credits each ready creature `min(8, MV)` (+1 per
# listed keyword; MV + X for an X creature cast with X paid, X_SPELL_MIN_X)
# exactly once per turn, so a deck whose plan is "swing three times with
# doubled power" is measured as a single unmodified combat. Generic opt-in
# mechanism, one deck configured today (broodfire-hatchery).
#
# THE BASE COMBAT PROXY IS UNCHANGED. Every deck's per-creature combat value is
# still `min(8, MV)` + keyword bonus (MV + X for an X creature cast with X
# paid), so lethalProxy stays comparable across the
# fleet; a deck with no COMBAT_MODIFIERS entry runs exactly one unmodified combat
# phase, as before. Printed power (`profile["printedPower"]`, DEC-940 metadata)
# is read only by the power gates below, never by the damage sum.
#
# Per combat phase, in this order (the controller's own trigger order, chosen to
# stack the multipliers the way a real pilot would):
#   1. teamDoublerNames (Zopandrel, Hunger Dominus) — "at the beginning of each
#      combat, double the power and toughness of each creature you control until
#      end of turn". Until-end-of-turn doubling compounds across the turn's
#      combat phases, so a creature present for n beginning-of-combat triggers
#      is scaled 2**n (30 -> 60 -> 120).
#   2. largestDoublerNames (Xenagos, God of Revels) — "another target creature
#      you control ... gets +X/+X where X is that creature's power": the single
#      largest other ready attacker is doubled. A creature that entered during
#      this combat phase was not on the battlefield when the trigger went on the
#      stack, so it cannot be targeted this phase (it can from the next one).
#   3. doubleStrikeGrantNames (Raphael, the Nightwatcher) — "attacking creatures
#      you control have double strike": the whole phase's damage doubles.
#
# Extra combat phases, each re-running the sum above:
#   extraCombatAttackerNames (Aurelia, the Warleader) — "whenever Aurelia attacks
#       for the first time each turn": one extra combat, from the first combat
#       only, while she is combat-ready.
#   exertCombatNames (Combat Celebrant) — exert as it attacks for one extra
#       combat; it untaps all *other* creatures, so the Celebrant itself is out
#       of the rest of the turn's combats, and an exerted creature does not untap
#       during the next untap step, so it is available every other turn.
#   powerGatedCombatNames (Tifa, Martial Artist) — one extra combat from the
#       first combat only, gated on at least one ready attacker with printed
#       power >= powerGateThreshold (7).
#   paidCombatName (Aggravated Assault) — after any combat, pay paidCombatCost
#       ({3}{R}{R}) out of the mana the turn's casts and activations left and
#       take another combat; repeats while the pool allows.
#   legendaryTriggerDoublerName (Annie Joins Up) — "if a triggered ability of a
#       legendary creature you control triggers, that ability triggers an
#       additional time": the Aurelia and Tifa triggers each add two combats.
#       Combat Celebrant is not legendary, and Aggravated Assault is an activated
#       ability on an enchantment, so neither is doubled.
#   maxCombatPhases — hard cap on combat phases per turn, base combat included.
#
# Per-combat hooks into the DEC-938 hatch engine fire again at each extra
# combat's beginning of combat: combatOutletNames (Palani's Hatcher sacrifices
# one Egg) and combatHatchNames (Raph & Mikey hatch, entering tapped and
# attacking so they count in that combat).
#
# Floors, not ceilings: no blockers, no opponents, no fogs, so every phase
# connects. Annie Joins Up also doubles Zopandrel's beginning-of-combat trigger
# (x4 per phase, not x2) and Roaming Throne naming the relevant creature type
# under Maskwood Nexus doubles the combat triggers again — both left unmodelled.
# Ghalta and Mavren's attack token, Combat Celebrant untapping again off a later
# untap-all effect, and the DEC-404/405/533 ledgers (token swarm, free-deploy
# commander, amass Army — none of which this deck runs) are unmodified by the
# multipliers.
#
# Decks that carry these effects and could opt in later, each with its own
# review and a calibration re-run: hidden-legion, gathering-shadow,
# anvil-chorus and eternal-agony (double strike or damage doublers).
COMBAT_MODIFIERS = {
    "broodfire-hatchery": {
        "maxCombatPhases": 4,
        "teamDoublerNames": {"Zopandrel, Hunger Dominus"},
        "largestDoublerNames": {"Xenagos, God of Revels"},
        "doubleStrikeGrantNames": {"Raphael, the Nightwatcher"},
        "extraCombatAttackerNames": {"Aurelia, the Warleader"},
        # Combat Celebrant left at DEC-935 round 5; Moraug, Fury of Akoum
        # (landfall extra combat) replaced it and is not modelled — a floor.
        "exertCombatNames": set(),
        "powerGatedCombatNames": {"Tifa, Martial Artist"},
        "powerGateThreshold": 7,
        "paidCombatName": "Aggravated Assault",
        "paidCombatCost": {"generic": 3, "R": 2},
        "legendaryTriggerDoublerName": "Annie Joins Up",
    },
}

# Commander ping engine (decisions A-J of 2026-11-27; built for
# Vivi Ornitier: "{0}: Add X mana in any combination of {U} and/or {R},
# where X is Vivi Ornitier's power. Activate only during your turn and only
# once each turn. Whenever you cast a noncreature spell, put a +1/+1 counter
# on Vivi Ornitier and it deals 1 damage to each opponent."). The mana parser
# reads the ability at printed power (0), and the goldfish credits no
# noncombat damage and no damage-triggered draw, so the commander reads as a
# vanilla 0/3. Every rule is a floor. Model, per deck:
#  A. Mana: once per own turn the commander (and each copy, G) adds mana
#     equal to its power, its +1/+1 counters (no until-end-of-turn pumps), in
#     its colours, from the turn it is cast; added to the pool (floating) when
#     the cast loop finds nothing more it can pay for, so the spells cast
#     before have grown it: the largest first, one per stop.
#  B. Each noncreature spell the cast loop casts while the commander is on the
#     battlefield (those cast after it on its cast turn included) triggers it
#     once, plus one for each typeDoublers permanent whose types it has, one
#     for each equipDoublers Equipment attached to it (the equip paid once,
#     the first time both are out and the pool pays it keeping the holds),
#     and, for an instant or sorcery, one for each instantSorceryDoublers
#     permanent. Each trigger puts a counter on it and deals commanderPing to
#     each opponent. A red source's damage to an opponent gets each
#     damageAdders value while that permanent is out (Torbran: plus 2) and
#     is at least each damageFloors value (Ojer Axonil's printed power: 4);
#     with both, max(damage + 2, 4), the order the damaged opponent picks.
#  C. pingers deal their damage to each opponent per qualifying cast while on
#     the battlefield, with the same doublers (types from the table; no
#     Equipment).
#  D. Damage accounting: damage to each opponent counts once toward
#     cumulative damage (what one opponent takes, the same scale as combat
#     damage and The Great Goblin's damage to one opponent, 1:1), and once
#     toward a per-game total E, the average damage per opponent from pings
#     and burn; damage to one target counts in full toward cumulative damage
#     and one third toward E; combat damage does not count toward E. E is
#     kept exactly in thirds of a point (new_ping_state). tableKill: E >= 40
#     (120 thirds).
#  E. attachedDrawNames (cast only while the commander is out, counted
#     attached to it) and pairedDrawNames (paired with it while both are out)
#     draw drawsPerTrigger cards per commander trigger, not while the library
#     holds drawStopLibrary cards or fewer; spellDrawers draw one card per
#     trigger, for each instant or sorcery cast ("instantSorcery") or each
#     noncreature spell cast ("noncreature"), with the doublers of B, while a
#     card is left; a drawer's first noCardTriggers triggers in the game draw
#     and keep no card (Anthropological Mission's quest counters: the card is
#     drawn, then one is discarded; which card a pilot would discard is not
#     modeled, so the hand is unchanged and the card drawn leaves the
#     library; the count is kept per card name for the whole game, so two
#     copies, or a card that left the battlefield and came back, share it:
#     not modeled); drawPingName deals 1 damage to one target per card those rules
#     draw while it is out, the discarded ones included. Cards drawn can be
#     cast that turn.
#  F. finishers are tried before every other castable spell and cast only
#     when their damage, with their own cast's triggers (their draws and
#     drawPingName's pings included), brings E to 40, read by the same
#     calculation the cast and the resolution make (ping_cast_effect,
#     ping_finisher_damage); otherwise they stay in the hand and the next
#     candidate is tried. "commanderPower" (the commander's power after its
#     triggers, to each opponent), "fiveXUpToX" (5X to each opponent at X >=
#     3, else 5X to X targets: 5X·X/3 toward E, 5X toward cumulative damage),
#     X by the X rule (X_SPELL_MIN_X). A finisher that brings E to 40 is paid
#     without the DEC-944 holds (the kill needs no combo gate kept); none is
#     cast once E has reached 40. A finisher kept in the hand as a
#     combo-line piece is still tried (ping_finisher_tried).
#  G. copyNames, cast only while the commander is out, enter as a copy of it:
#     another commander for A and B with its own counters (copyStartCounters
#     to start), no Equipment, and no draws from the Auras on the commander.
#  H. Combo lines stay on the winConditions kind "combo" machinery and
#     KEY_COMBOS; nothing in this engine adds or changes one.
#  I. Guard: PingEngineTableGuardTests (every deck card whose text pings on a
#     cast, draws on damage, draws a card when a spell is cast, doubles a
#     trigger or raises damage is credited by the config or excluded; every
#     configured deck id has its deck file).
#  J. Methodology: ping_engine_methodology, a paragraph emitted only for a
#     deck with this engine, states the rules above in plain words and what
#     is left out.
# Config keys: commanderPing, manaColours, copyNames, copyStartCounters,
# typeDoublers ({name: types}), equipDoublers ({name: equip cost}),
# instantSorceryDoublers, damageAdders ({name: amount}), damageFloors ({name:
# power}), pingers ({name: {"damage", "spells": "noncreature" |
# "instantSorcery", "types"}}), attachedDrawNames, pairedDrawNames,
# drawsPerTrigger, drawStopLibrary, spellDrawers ({name: {"types", "spells":
# "instantSorcery" | "noncreature", "noCardTriggers"}}; check_ping_spell_drawers),
# drawPingName, finishers ({name: kind}), finishersNeedCommander, excluded ((reason,
# cards), ...: every other card in the deck that pings on a cast, draws on
# damage, draws on a cast, doubles a trigger or raises damage; PingEngineTableGuardTests
# fails on a deck card in neither) and notModeled. Configured: chain-ignition
# (2026-11-30). The tests also carry a config inline (PING_ENGINE in
# tests/test_export_simulation_results_helpers.py) for cards no live deck holds.
COMMANDER_PING_ENGINE: dict[str, dict] = {
    # chain-ignition, the list as of swap round 5 (2026-12-23). Oracle text
    # from data/card-metadata.json (Scryfall, 2026-12-01; Anthropological
    # Mission's and Samut, Tyrant of Naktamun's, 2026-12-23).
    "chain-ignition": {
        # "Whenever you cast a noncreature spell, put a +1/+1 counter on Vivi
        # Ornitier and it deals 1 damage to each opponent."
        "commanderPing": 1,
        # "Add X mana in any combination of {U} and/or {R}"
        "manaColours": "UR",
        # "You may have this creature enter as a copy of a creature or
        # planeswalker you control, except it enters with an additional +1/+1
        # counter on it if it's a creature, ... and it isn't legendary."
        "copyNames": {"Spark Double"},
        "copyStartCounters": 1,
        # "If a triggered ability of a Shaman or another Wizard you control
        # triggers, that ability triggers an additional time."
        "typeDoublers": {"Harmonic Prodigy": frozenset({"Shaman", "Wizard"})},
        # "If a triggered ability of equipped creature triggers, that ability
        # triggers an additional time. Equip Wizard {1}"
        "equipDoublers": {"Wizard's Staff": {"generic": 1}},
        # "If you casting or copying an instant or sorcery spell causes a
        # triggered ability of a permanent you control to trigger, that
        # ability triggers an additional time."
        "instantSorceryDoublers": {"Veyran, Voice of Duality"},
        # "If a red source you control would deal damage to an opponent or a
        # permanent an opponent controls, it deals that much damage plus 2
        # instead."
        "damageAdders": {"Torbran, Thane of Red Fell": 2},
        # "If a red source you control would deal an amount of noncombat
        # damage less than Ojer Axonil's power to an opponent, that source
        # deals damage equal to Ojer Axonil's power instead." (power 4)
        "damageFloors": {"Ojer Axonil, Deepest Might // Temple of Power": 4},
        "pingers": {
            # "Whenever you cast a noncreature spell, Longshot deals 2 damage
            # to each opponent." (Human Rebel Ally: no type a doubler names;
            # its cost reduction is in SPELL_COST_REDUCERS)
            "Longshot, Rebel Bowman": {"damage": 2, "spells": "noncreature", "types": frozenset()},
            # "Whenever you cast a noncreature spell, this creature deals 1
            # damage to each opponent." (Otter Wizard; offspring not paid)
            "Coruscation Mage": {"damage": 1, "spells": "noncreature", "types": frozenset({"Wizard"})},
            # "Whenever you cast an instant or sorcery spell, this enchantment
            # deals 2 damage to each opponent."
            "Fiery Inscription": {"damage": 2, "spells": "instantSorcery", "types": frozenset()},
        },
        # "Whenever enchanted creature deals damage to an opponent, you may
        # draw a card."
        "attachedDrawNames": {"Curiosity", "Ophidian Eye"},
        # Soulbond: "each of those creatures has "Whenever this creature deals
        # damage to an opponent, draw a card.""
        "pairedDrawNames": {"Tandem Lookout"},
        "drawsPerTrigger": 3,
        "drawStopLibrary": 10,
        # Anthropological Mission: "Whenever you cast a noncreature spell, put a
        # quest counter on this enchantment. Draw a card. Then discard a card
        # unless this enchantment has three or more quest counters on it." (an
        # enchantment: no type a doubler names). Niv-Mizzet, Parun: "Whenever a
        # player casts an instant or sorcery spell, you draw a card."
        "spellDrawers": {
            "Anthropological Mission": {"types": frozenset(), "spells": "noncreature", "noCardTriggers": 2},
            "Niv-Mizzet, Parun": {"types": frozenset({"Wizard"}), "spells": "instantSorcery", "noCardTriggers": 0},
        },
        # "Whenever you draw a card, Niv-Mizzet deals 1 damage to any target."
        "drawPingName": "Niv-Mizzet, Parun",
        "finishers": {
            # "Target creature you control deals damage equal to its power to
            # each other creature and each opponent."
            "Chandra's Ignition": "commanderPower",
            # "Crackle with Power deals five times X damage to each of up to X
            # targets."
            "Crackle with Power": "fiveXUpToX",
        },
        "finishersNeedCommander": {"Chandra's Ignition"},
        "excluded": (
            ("its level-1 rummage (\"Whenever you cast a noncreature spell, you may discard a card. If you do, "
             "draw a card.\") and its levels are not modelled: level 2's cost reduction and level 3's 2 extra "
             "damage",
             ("Artist's Talent",)),
        ),
        "notModeled": (
            "prowess and other until-end-of-turn pumps (Wizard's Staff's prowess on the commander)",
            "draws from the commander's combat damage",
            "Torbran's 2 on combat damage (the combat proxy reads mana value)",
            "Niv-Mizzet's ping on the cards drawn otherwise (the draw step, cantrips) and Harmonic Prodigy "
            "doubling that ping",
            "Tandem Lookout's granted draw, which is the commander's own trigger, so Harmonic Prodigy and "
            "Wizard's Staff would double it, and is not optional (the engine draws 3 a commander trigger, "
            "undoubled, and stops at the library floor)",
            "spells cast from exile, the graveyard or a copy (Underworld Breach, Isochron Scepter, Brain "
            "Freeze's storm copies): only casts from the hand trigger",
            "the deck's own noncreature spells cast on an opponent's turn (the goldfish casts none but Mystical "
            "Tutor, whose triggers it plays), which would "
            "trigger Vivi Ornitier and Anthropological Mission, and the deck's other cast triggers each by its own "
            "text",
            "a draw from an empty library, which would lose the game: a trigger that finds no card draws none "
            "(Anthropological Mission's and Niv-Mizzet, Parun's draws are not optional)",
            "the order of one cast's draws: the cards it keeps are taken from the top of the library before the "
            "cards a draw-and-discard trigger discards",
            "Storm-Kiln Artist's Treasure and Birgi's boast",
            # "Instant and sorcery spells you control have split second."
            "the split second Samut, Tyrant of Naktamun gives the deck's instants and sorceries (the goldfish has "
            "no opponents): she is cast as a creature and attacks for 2",
        ),
    },
}

# Land-sacrifice engine (owner-approved plan of 2026-12-09, rules 1 to 6;
# built for Hearthhull, the Worldseed: "Station (Tap another creature you
# control: Put charge counters equal to its power on this Spacecraft. Station
# only as a sorcery. It's an artifact creature at 8+.)" and, in its 8+ band,
# "Whenever you sacrifice a land, each opponent loses 2 life."). The deck's
# comboLethal is this engine's readiness, not the winConditions[] check: the
# deck has no kind "combo" entry, and none is written (the generic rules
# would keep the tutor and recursion cards its checks can use in the hand all
# game, held_for_combo_checks). Model:
#  1. Our main phase, in order (simulate_goldfish_game): the land drop and
#     what follows from it; then the engine's own actions, repeated until
#     none applies: station (2), then a station body (3), then an extra land
#     drop (part 3), then the commander's ability (part 4); then the
#     ordinary casts, one at a time, the engine's actions again after each.
#     Readiness (5) is checked after every step and before each ordinary
#     cast, on the mana not yet spent. It casts, sacrifices, mills and draws
#     nothing, holds no mana (no DEC-944 hold, no reservedPieces), and once
#     true it stays true for the rest of the game.
#  2. Station (land_engine_station): with the commander on the battlefield
#     under stationTarget charge counters, our untapped creature cards with
#     printed power 1 or more (a "*" power reads as 0) are tapped, the
#     highest power first (then by name), each adding its printed power,
#     until the counters reach stationTarget or none is left. One that
#     entered this turn can be tapped, and a tapped creature does not attack
#     that turn; the commander never attacks (its combat value is 0).
#     Counters stay.
#  3. Station bodies (stationBodies; land_engine_body): never cast as
#     ordinary spells (goldfish_never_casts). With the commander still under
#     stationTarget after station, one the pool pays (its "warp" cost, else
#     its mana cost) is cast and tapped for station at once: the cheapest
#     that reaches stationTarget, of two at one cost the one with more power;
#     if none reaches it, the one with the most power. It then leaves the
#     model ("leaves"): at the end step ("end": a warp card is exiled) or at
#     our next upkeep ("upkeep": a body with cumulative upkeep, left unpaid;
#     none in the deck since swap round 3 of 2026-12-14, which cut Phyrexian
#     Soulgorger).
#  4. The land graveyard (LandLedger): each land of ours sacrificed (a fetch
#     land cracked, Riveteers Overlook as it enters, Lotus Field's trigger,
#     Harrow's cost, a Saga after its last chapter, the commander's ability:
#     every land that leaves the battlefield except one returned to the
#     hand) joins our land cards
#     in the graveyard, g; entryMills (as the card enters from a cast) and
#     landfallMills (for each land of ours that enters while the card is
#     out) mill that many cards: they leave the library, and the land cards
#     among them join g. Each land sacrificed while the commander has
#     stationTarget or more counters adds drainPerLand to the drain d.
#     Nothing takes a card off g. A land card is one whose front face is a
#     land (libraryLand).
#  5. Readiness (land_engine_ready): the commander on the battlefield with
#     stationTarget or more counters, and one line whose pieces are in reach,
#     whose costs the unspent pool pays together (each once, colours
#     respected), and whose arithmetic reaches 40 - d. L: our lands on the
#     battlefield, tapped or not; F: the land cards in the library, at most
#     L. Each land a line sacrifices drains drainPerLand (2 here). Line A,
#     an outlet and a mass return, sacrifices 2L + g lands: 4L + 2g. Line B,
#     a mass sacrifice and an outlet or the other mass sacrifice, L + F:
#     2L + 2F. Line A+B, an outlet, a mass sacrifice and a mass return, in
#     that order, 2L + 2F + g: 4L + 4F + 2g. A piece (land_engine_pieces) costs, on the battlefield,
#     its activation (an outlet's is free; a return or a mass sacrifice with
#     none, None, does not count there), and from the hand its mana cost and
#     its activation. manaOutlet as the outlet: rule 5 of the approved plan,
#     "each land sacrificed to it before the line's last spell gives one
#     mana toward that spell, of a colour that land makes" (a land that
#     makes no mana gives none; land_line_payable). The line's last spell
#     is the last spell cast in the line's order, an activation not being a
#     spell (return_costs): a return cast from the hand, also after a tutor
#     put it there (Splendid Reclamation, Will of the Sultai, Lumra,
#     Aftermath Analyst's {1}{G} cast); the tutor that puts the return onto
#     the battlefield (Green Sun's Zenith, Finale of Devastation, {X} at the
#     return's mana value); none when the return is already on the
#     battlefield. The lands: in line A those on the battlefield, in line
#     A+B the F lands fetched (land cards that make mana first, a {G} maker
#     first, which suffices because every cost that mana may pay has only
#     green coloured pips: {3}{G}, {4}{G}, {4}{G}{G}, {1}{G}, {X}{G},
#     {X}{G}{G}); nothing in line B. The pool pays the rest: the outlet, the
#     mass sacrifice and the tutors that find them, a tutor that puts a card
#     into the hand, and every activation (Aftermath Analyst's {3}{G}). The
#     check plays nothing:
#     the cards a return in the line would mill and the basic a Genesis
#     Device cast in the line would fetch are not counted.
#  6. held: never cast (goldfish_never_casts); a paid mulligan bottoms them
#     first, as held interaction, except mulliganKeep, bottomed last of the
#     spells as a combo line's pieces are (goldfish_bottom_cards).
# Optional parts (the same plan, section 2; all six built):
#  1. Tutors (tutors; land_engine_pieces): a tutor in the hand supplies a
#     piece of a line still in the library (a milled piece is not there)
#     that its "finds" hold ("any": every piece), at the tutor's mana cost
#     with {X} paid at the piece's mana value; to "battlefield" (Green Sun's
#     Zenith, Finale of Devastation) the piece is on the battlefield and
#     costs its activation (Lumra's return is its entering); to "hand"
#     (Summoner's Pact, Diabolic Intent, Gamble) it then costs as from the
#     hand. A line's tutors are different cards; "sacrificesCreature"
#     (Diabolic Intent) needs a creature of ours on the battlefield that is
#     neither the commander nor a piece of the line. The tutors are held and
#     kept by the mulligan.
#  2. A Saga's last chapter (sagaFinds; land_engine_saga): the first of its
#     cards the library holds is put onto the battlefield as the chapter
#     resolves, before the Saga is sacrificed.
#  3. Land drops (landDrops; land_engine_drops): one a turn, and the count
#     of each such card on the battlefield, from the moment it is there; an
#     extra drop plays the land the ordinary choice picks from the hand,
#     through the land drop's own path (play_land: landfall mana, mills).
#  4. The commander's ability (commanderAbility; land_engine_ability): once
#     a turn with its counters or more, when the pool pays its cost, no land
#     drop is left and the hand holds a land the land choice would play
#     after the sacrifice: the land of ours that makes the least mana
#     (least_mana_first; tapped or not) is sacrificed (its unused mana
#     floats), the cards are drawn, and that land is played.
#  5. Landfall mana (the mana parser's manaLandfall): one mana of any colour
#     for each land of ours that enters on our turn, every entry included;
#     Koth, the Geomancer's {R} only for a Mountain (since swap round 4 of
#     2026-12-15; landfall_mana).
#  6. The One Ring's draw: PERMANENT_DRAW_ENGINE's entry for this deck.
# Config keys: stationTarget, drainPerLand, stationBodies ({name: {"warp":
# cost, "leaves": "end" | "upkeep"}}), outlets, manaOutlet, massReturns and
# massSacrifices ({name: activation cost or None}), entryMills and
# landfallMills ({name: cards}), landDrops ({name: extra drops}),
# commanderAbility ({"counters", "cost", "draws"}), sagaFinds ({Saga: (card,
# ...)}), tutors ({name: {"to": "battlefield" | "hand", "finds": "any" |
# (piece, ...), optional "sacrificesCreature": True}}), held, mulliganKeep;
# and, for the guard, credited and notCredited (fragments of the cards'
# text, as LIFE_GAIN_ENGINE's notCredited) and notModelled ((reason, items),
# ...: what stays out that is no one card's ability).
# check_land_sacrifice_engine refuses a value the engine cannot read. Guard:
# LandSacrificeEngineTableGuardTests (every sentence of a deck card's text
# with land-sacrifice, land-entry or landfall, land-drop, mill, land-return,
# station or library-search wording holds a credited or a listed fragment);
# method text: land_engine_methodology. Configured: scorched-orbit
# (2026-12-09).
LAND_ENGINE_LEAVES = frozenset({"end", "upkeep"})
LAND_SACRIFICE_ENGINE: dict[str, dict] = {
    # scorched-orbit as of gate 3 (2026-12-09). Oracle text from
    # data/card-metadata.json.
    "scorched-orbit": {
        # "Put charge counters equal to its power on this Spacecraft."; the
        # drain is in the 8+ band.
        "stationTarget": 8,
        # "Whenever you sacrifice a land, each opponent loses 2 life."
        "drainPerLand": 2,
        "stationBodies": {
            # 9/9, "Warp {3}"; 7/5, "Warp {4}": "Exile this creature at the
            # beginning of the next end step".
            "Bygone Colossus": {"warp": "{3}", "leaves": "end"},
            "Anticausal Vestige": {"warp": "{4}", "leaves": "end"},
        },
        # "Sacrifice a land: ..." with no other cost.
        "outlets": ("Need for Speed", "Squandered Resources", "Sylvan Safekeeper", "Zuran Orb"),
        # "Sacrifice a land: Add one mana of any type the sacrificed land
        # could produce."
        "manaOutlet": "Squandered Resources",
        # "Return all land cards from your graveyard to the battlefield
        # tapped." Lumra's is its entering trigger: from the hand only.
        # Aftermath Analyst's is "{3}{G}, Sacrifice this creature: ...".
        "massReturns": {"Splendid Reclamation": None, "Will of the Sultai": None,
                        "Lumra, Bellow of the Woods": None, "Aftermath Analyst": "{3}{G}"},
        # Scapeshift: "Sacrifice any number of lands. Search your library for
        # up to that many land cards"; Genesis Device: "{3}{G}{G}, {T},
        # Sacrifice Genesis Device: Sacrifice any number of lands you
        # control, then search your library for up to that many land cards".
        "massSacrifices": {"Scapeshift": None, "Genesis Device": "{3}{G}{G}"},
        # "When this creature enters, mill three cards."
        "entryMills": {"Aftermath Analyst": 3},
        # "Landfall — Whenever a land you control enters, mill a card."
        "landfallMills": {"Icetill Explorer": 1},
        # "You may play an additional land on each of your turns." (Azusa:
        # "two additional lands"), while the card is on the battlefield
        # (part 3).
        "landDrops": {"Exploration": 1, "Azusa, Lost but Seeking": 2, "Dryad of the Ilysian Grove": 1,
                      "Icetill Explorer": 1},
        # Hearthhull: "2+ | {1}, {T}, Sacrifice a land: Draw two cards. You
        # may play an additional land this turn." (part 4).
        "commanderAbility": {"counters": 2, "cost": "{1}", "draws": 2},
        # Urza's Saga: "III — Search your library for an artifact card with
        # mana cost {0} or {1}, put it onto the battlefield": the first of
        # these the library holds (part 2).
        "sagaFinds": {"Urza's Saga": ("Zuran Orb", "Sol Ring")},
        # The tutors that supply a piece of a line (part 1), each with the
        # pieces its search can find ("any": every piece).
        "tutors": {
            # "Search your library for a green creature card with mana value
            # X or less, put it onto the battlefield"; Finale: "for a
            # creature card with mana value X or less and put it onto the
            # battlefield" (its graveyard search is not read).
            "Green Sun's Zenith": {"to": "battlefield", "finds": (
                "Sylvan Safekeeper", "Aftermath Analyst", "Lumra, Bellow of the Woods")},
            "Finale of Devastation": {"to": "battlefield", "finds": (
                "Sylvan Safekeeper", "Aftermath Analyst", "Lumra, Bellow of the Woods")},
            # "Search your library for a green creature card, reveal it, put
            # it into your hand".
            "Summoner's Pact": {"to": "hand", "finds": (
                "Sylvan Safekeeper", "Aftermath Analyst", "Lumra, Bellow of the Woods")},
            # "As an additional cost to cast this spell, sacrifice a
            # creature. Search your library for a card, put that card into
            # your hand".
            "Diabolic Intent": {"to": "hand", "finds": "any", "sacrificesCreature": True},
            # "Search your library for a card, put that card into your hand,
            # discard a card at random" (the discard is not read).
            "Gamble": {"to": "hand", "finds": "any"},
        },
        # The drain multipliers (owner-approved 2026-12-10; in the deck since
        # swap round 1 of 2026-12-10). Bloodletter of Aclazotz: "If an
        # opponent would lose life during your turn, they lose twice that
        # much life instead." Lwaxana Troi: "{2}, {T}: Choose another target
        # creature you control. For as long as Lwaxana Troi remains tapped, if
        # a triggered ability of that creature triggers, that ability
        # triggers an additional time."
        "drainMultipliers": {"Bloodletter of Aclazotz": {"kind": "lifeLoss"},
                             "Lwaxana Troi, Charming Guest": {"kind": "extraTrigger", "cost": "{2}"}},
        "held": ("Crop Rotation", "Diabolic Intent", "Finale of Devastation", "Gamble", "Green Sun's Zenith",
                 "Lumra, Bellow of the Woods", "Scapeshift", "Splendid Reclamation", "Summoner's Pact",
                 "Will of the Sultai"),
        "mulliganKeep": ("Diabolic Intent", "Finale of Devastation", "Gamble", "Green Sun's Zenith",
                         "Lumra, Bellow of the Woods", "Scapeshift", "Splendid Reclamation", "Summoner's Pact",
                         "Will of the Sultai"),
        "credited": (
            ("Hearthhull, the Worldseed", "station", ("Put charge counters equal to its power on this Spacecraft.",
                                                       "Station only as a sorcery.")),
            ("Hearthhull, the Worldseed", "the drain", ("Whenever you sacrifice a land, each opponent loses 2 life.",)),
            ("Hearthhull, the Worldseed", "its 2+ ability and the land it plays",
             ("Sacrifice a land: Draw two cards.", "You may play an additional land this turn.")),
            ("Exploration", "an extra land drop", ("You may play an additional land",)),
            ("Azusa, Lost but Seeking", "two extra land drops", ("You may play two additional lands",)),
            ("Dryad of the Ilysian Grove", "an extra land drop", ("You may play an additional land",)),
            ("Icetill Explorer", "an extra land drop", ("You may play an additional land",)),
            ("Bloodletter of Aclazotz", "the drain doubled on our turn",
             ("If an opponent would lose life during your turn, they lose twice that much life instead.",)),
            ("Lwaxana Troi, Charming Guest", "the drain triggered an additional time while she stays tapped",
             ("For as long as Lwaxana Troi remains tapped, if a triggered ability of that creature triggers, that "
              "ability triggers an additional time.",)),
            ("Urza's Saga", "its third chapter, which finds Zuran Orb, else Sol Ring",
             ("Search your library for an artifact card with mana cost {0} or {1}",)),
            ("Green Sun's Zenith", "a tutor for a creature piece of a line",
             ("Search your library for a green creature card with mana value X or less",)),
            ("Finale of Devastation", "a tutor for a creature piece of a line",
             ("for a creature card with mana value X or less and put it onto the battlefield.",
              "If you search your library this way, shuffle.")),
            ("Summoner's Pact", "a tutor for a creature piece of a line",
             ("Search your library for a green creature card, reveal it, put it into your hand",)),
            ("Diabolic Intent", "a tutor for any piece of a line, with a creature the line does not use",
             ("sacrifice a creature.", "Search your library for a card, put that card into your hand")),
            ("Gamble", "a tutor for any piece of a line",
             ("Search your library for a card, put that card into your hand",)),
            ("Verdant Catacombs", "its crack", ("Sacrifice this land: Search your library",)),
            ("Wooded Foothills", "its crack", ("Sacrifice this land: Search your library",)),
            ("Bloodstained Mire", "its crack", ("Sacrifice this land: Search your library",)),
            ("Prismatic Vista", "its crack", ("Sacrifice this land: Search your library",)),
            ("Fabled Passage", "its crack", ("Sacrifice this land: Search your library",)),
            ("Marsh Flats", "its crack", ("Sacrifice this land: Search your library",)),
            ("Windswept Heath", "its crack", ("Sacrifice this land: Search your library",)),
            ("Riveteers Overlook", "its sacrifice as it enters and the land it finds",
             ("When this land enters, sacrifice it.", "When you do, search your library for a basic")),
            ("Lotus Field", "the two lands it takes", ("When this land enters, sacrifice two lands.",)),
            ("Urza's Saga", "its sacrifice after its last chapter", ("Sacrifice after III.",)),
            ("Harrow", "the land it gives up and the two it finds",
             ("As an additional cost to cast this spell, sacrifice a land.",
              "Search your library for up to two basic land cards")),
            ("Nature's Lore", "the Forest it finds", ("Search your library for a Forest card",)),
            ("Three Visits", "the Forest it finds", ("Search your library for a Forest card",)),
            ("Farseek", "the land it finds", ("Search your library for a Plains, Island, Swamp, or Mountain card",)),
            ("Lotus Cobra", "its landfall mana", ("Whenever a land you control enters, add one mana of any color.",)),
            ("Nissa, Resurgent Animist", "its landfall mana",
             ("Whenever a land you control enters, add one mana of any color.",)),
            # Swap round 4 of 2026-12-15 (owner-approved: "the small exporter
            # change that reads Koth's Mountain mana"; LANDFALL_TYPE_MANA).
            ("Koth, the Geomancer", "its {R} for each Mountain of ours that enters",
             ("If that land is a Mountain, add {R}.",)),
            ("Zuran Orb", "a free outlet", ("Sacrifice a land: You gain 2 life.",)),
            ("Sylvan Safekeeper", "a free outlet", ("Sacrifice a land: Target creature you control gains shroud",)),
            ("Squandered Resources", "a free outlet and its mana inside a line",
             ("Sacrifice a land: Add one mana of any type the sacrificed land could produce.",)),
            ("Need for Speed", "a free outlet", ("Sacrifice a land: Target creature gains haste",)),
            ("Scapeshift", "a mass sacrifice", ("Sacrifice any number of lands.",
                                                "Search your library for up to that many land cards")),
            ("Genesis Device", "its entering search and its mass sacrifice",
             ("When Genesis Device enters, search your library for a basic land card",
              "Sacrifice any number of lands you control")),
            ("Splendid Reclamation", "a mass return",
             ("Return all land cards from your graveyard to the battlefield tapped.",)),
            ("Will of the Sultai", "a mass return",
             ("Return all land cards from your graveyard to the battlefield tapped.",)),
            ("Lumra, Bellow of the Woods", "a mass return from the hand",
             ("Then return all land cards from your graveyard",)),
            ("Aftermath Analyst", "its entering mill and its mass return",
             ("When this creature enters, mill three cards.", "Sacrifice this creature: Return all land cards")),
            ("Icetill Explorer", "its landfall mill", ("Whenever a land you control enters, mill a card.",)),
            ("Bygone Colossus", "a station body cast for its warp cost", ("Warp {3}",)),
            ("Anticausal Vestige", "a station body cast for its warp cost", ("Warp {4}",)),
        ),
        "notCredited": (
            ("never cast: held in the hand, and it supplies no piece of a line (Crop Rotation gives up a land for "
             "one land)", (
                ("Crop Rotation", "Crop Rotation", ("As an additional cost to cast this spell, sacrifice a land.",
                                                    "Search your library for a land card")),
            )),
            ("never cast: held back as interaction", (
                ("Assassin's Trophy", "Assassin's Trophy's land for the opponent",
                 ("Its controller may search their library for a basic land card",)),
            )),
            # Fraying Omnipotence (swap round 2 of 2026-12-10): "Each player
            # loses half their life, then discards half the cards in their
            # hand, then sacrifices half the creatures they control of their
            # choice. Round up each time." Tagged removal-board, so
            # goldfish_holds_back holds it as interaction; it is not one of
            # the engine's held kill cards.
            ("never cast: held back as interaction (its role); its kill beside Bloodletter of Aclazotz (every "
             "opponent loses the game) and its halving of every opponent's life are not credited, so the curve reads "
             "low (owner decision 2026-12-10: no rule is built for it)", (
                ("Fraying Omnipotence", "Fraying Omnipotence",
                 ("then sacrifices half the creatures they control of their choice.",)),
            )),
            ("never played: the lock it makes, line D, is not modelled", (
                ("Glacial Chasm", "Glacial Chasm", ("When this land enters, sacrifice a land.",
                                                    "then sacrifice it unless you pay its upkeep cost")),
            )),
            ("Hearthhull never attacks", (
                ("Hearthhull, the Worldseed", "Hearthhull's 8+ keywords", ("8+ | Flying, vigilance, haste",)),
            )),
            ("no land is played from the graveyard or returned to the hand", (
                ("Icetill Explorer", "Icetill Explorer's lands from the graveyard",
                 ("You may play lands from your graveyard.",)),
                ("Crucible of Worlds", "Crucible of Worlds", ("You may play lands from your graveyard.",)),
                # Swap round 5 of 2026-12-17 (the card is back; no rule is
                # built for lands played from the graveyard).
                ("Mole Man, Moloid Master", "Mole Man's lands from the graveyard",
                 ("You may play lands from your graveyard.",)),
                ("Life from the Loam", "Life from the Loam's return", ("Return up to three target land cards",)),
                ("Titania, Protector of Argoth", "Titania's return", ("return target land card from your graveyard",)),
            )),
            ("dredge is not modelled, line E included: The Gitrog Monster with Dakmor Salvage", (
                ("Dakmor Salvage", "Dakmor Salvage's dredge", ("Dredge 2",)),
                ("Life from the Loam", "Life from the Loam's dredge", ("Dredge 3",)),
            )),
            ("the Shifting Woodland loop, line C, is not modelled", (
                ("Shifting Woodland", "Shifting Woodland's copy", ("This land becomes a copy of target permanent card",)),
            )),
            ("lands are not sacrificed for mana or value outside a line", (
                ("Evendo Brushrazer", "Evendo Brushrazer's mana", ("Sacrifice a land: Add {R}{R}.",)),
                ("Strip Mine", "Strip Mine's sacrifice", ("Sacrifice this land: Destroy target land.",)),
                ("Command Beacon", "Command Beacon's sacrifice", ("Sacrifice this land: Put your commander",)),
                ("Nurturing Peatland", "Nurturing Peatland's sacrifice", ("Sacrifice this land: Draw a card.",)),
                ("Elvish Reclaimer", "Elvish Reclaimer's search", ("Sacrifice a land: Search your library",)),
            )),
            ("what reacts to a sacrifice or a land going to the graveyard is not modelled, and a sacrifice it "
             "asks for is not charged, which reads high", (
                ("Evendo Brushrazer", "Evendo Brushrazer's exiled cards",
                 ("Whenever you sacrifice a nontoken permanent, exile the top card",
                  "as long as you've sacrificed a nontoken permanent this turn")),
                ("The Gitrog Monster", "The Gitrog Monster's upkeep sacrifice and its draws",
                 ("sacrifice The Gitrog Monster unless you sacrifice a land.",
                  "Whenever one or more land cards are put into your graveyard")),
                ("The Gitrog Monster", "The Gitrog Monster's land drop", ("You may play an additional land",)),
                ("Korvold, Fae-Cursed King", "Korvold's sacrifices, counters and draws",
                 ("Whenever Korvold enters or attacks, sacrifice another permanent.",
                  "Whenever you sacrifice a permanent, put a +1/+1 counter on Korvold")),
                ("Mayhem Devil", "Mayhem Devil's damage", ("Whenever a player sacrifices a permanent",)),
                ("Titania, Protector of Argoth", "Titania's Elementals",
                 ("Whenever a land you control is put into a graveyard from the battlefield",)),
            )),
            ("landfall and land-entry effects other than the mana and the mill credited are not modelled", (
                ("Tannuk, Memorial Ensign", "Tannuk's damage", ("Tannuk deals 1 damage to each opponent.",)),
                # Swap round 3 of 2026-12-14 (owner decision: listed like
                # Tannuk's, no rule built): "Landfall — Whenever a land you
                # control enters, this creature deals 1 damage to each
                # opponent."
                ("Sabotender", "Sabotender's damage", ("this creature deals 1 damage to each opponent.",)),
                # Swap round 4 of 2026-12-15 (owner decision: no landfall-damage
                # rule): "Landfall — Whenever a land you control enters, Koth
                # deals 1 damage to each opponent."
                ("Koth, the Geomancer", "Koth's damage", ("Koth deals 1 damage to each opponent.",)),
                ("Field of the Dead", "Field of the Dead's Zombies", ("create a 2/2 black Zombie creature token",)),
                # Swap round 5 of 2026-12-17: "Landfall — Whenever a land you
                # control enters, create a 1/1 green Minion creature token
                # named Moloid with "Whenever this token attacks, you may
                # mill a card."" Tokens are not seen, so their station
                # counters are not counted either.
                ("Mole Man, Moloid Master", "Mole Man's Moloids", ("create a 1/1 green Minion creature token",)),
                ("Valakut Exploration", "Valakut Exploration's exiled cards (they stay in the library: reads "
                 "high)", ("exile the top card of your library.",)),
                ("Will Riker, First in the Field", "Will Riker's lands",
                 ("Put those land cards onto the battlefield", "Sacrifice those lands at the beginning")),
                ("Spelunking", "Spelunking's land from the hand and its untapped lands",
                 ("put a land card from your hand onto the battlefield", "Lands you control enter untapped.")),
                ("Horizon Explorer", "Horizon Explorer's untapped lands and its Lander",
                 ("Lands you control enter untapped.", "Sacrifice this token: Search your library")),
                ("Nissa, Resurgent Animist", "Nissa's second sentence",
                 ("reveal cards from the top of your library until you reveal an Elf or Elemental card",)),
            )),
            ("no opponent: the goldfish has no opponent's graveyard or land", (
                ("Bojuka Bog", "Bojuka Bog's exile", ("exile target player's graveyard.",)),
                ("Boseiju, Who Endures", "Boseiju's land for the opponent", ("That player may search their library",)),
            )),
            ("station reads printed power only", (
                ("Elvish Reclaimer", "Elvish Reclaimer's +2/+2", ("This creature gets +2/+2",)),
            )),
            ("the check plays nothing: the cards a return in the line would mill are not counted", (
                ("Will of the Sultai", "Will of the Sultai's mill", ("Target player mills three cards.",)),
                ("Lumra, Bellow of the Woods", "Lumra's mill", ("When Lumra enters, mill four cards.",)),
            )),
            ("a station body's own abilities are not modelled", (
                ("Anticausal Vestige", "Anticausal Vestige's trigger as it leaves",
                 ("When this creature leaves the battlefield, draw a card",)),
            )),
            ("the check assumes the card Gamble finds is not the one discarded, which reads high", (
                ("Gamble", "Gamble's random discard", ("discard a card at random",)),
            )),
            ("the graveyard is not searched: no piece in the graveyard is tracked, which reads low", (
                ("Finale of Devastation", "Finale of Devastation's graveyard search", ("and/or graveyard",)),
            )),
            # Swap round 4 of 2026-12-15 (owner decision: no copy rule):
            # "Whenever you activate an ability of an artifact, if it isn't a
            # mana ability, you may pay {R}. If you do, copy that ability."
            ("copies of abilities are not modelled (owner decision 2026-12-15: no rule is built for them), which "
             "reads low", (
                ("Kurkesh, Onakke Ancient", "Kurkesh's copy of an artifact's ability for {R} (Hearthhull's station "
                 "and its 2+ ability, Genesis Device's mass sacrifice)", ("If you do, copy that ability.",)),
            )),
        ),
        "notModelled": (
            ("reads low", (
                "a third wave from a second mass return",
                "a line whose pieces are Scapeshift, Genesis Device and a mass return with no outlet",
                "Squandered Resources' mana toward an activation, toward a tutor that puts a card into the "
                "hand, toward the outlet or the mass sacrifice, and outside a line",
                "Tannuk's draw on a later turn's second landfall",
                "Urza's Saga given up before its third chapter (the land given up is the one that makes the least "
                "mana, then the fewest colours: the Saga's one {C} goes before any land of two colours)",
                "landfall mana inside a line",
                "a fetch land cracked again after a return",
                "a station body found by a tutor, and a warp card cast again from exile",
                "Lumra's power for station (a * power reads as 0)",
                "the drain as damage in the lethal proxy",
                "a land played at the turn's land drop before station that sacrifices lands as it enters (a "
                "fetch land cracked, Riveteers Overlook, Lotus Field's trigger) does so before station, so on the "
                "turn Hearthhull reaches 8 counters those sacrifices drain nothing",
            )),
            ("reads high", (
                "no opponent: no removal on Hearthhull, no graveyard hate, no counterspell",
                "Tannuk's card as it enters (the general parser credits its draw)",
            )),
        ),
    },
}

# Spell cost reducers (owner decisions of 2026-12-01; fleet step 1, always-on
# reducers): a card whose static ability makes the spells you cast cost less.
# Every place the goldfish pays for a spell it casts from the hand or the
# command zone (the cast loop's castable check and payment, the X rule's
# payment, the ping engine's finishers, the commander's cast) prices it through
# spell_cost_reduction and reduced_cost: each reducer out whose filter matches
# the spell takes its amount off, never below zero: a generic amount off the
# generic part, a coloured amount (Morophon) off that colour's pips; {C} and
# hybrid pips stay; reducers stack; an X spell gets the X the reduced cost
# allows. A reducer is out while it is on the battlefield, counted once per
# copy among the permanents (a land too: Eye of Ugin; the lands' list holds
# the same lands again and is not read); an entry marked "commandZone" (only
# the deck's commander) also counts while it is in the command zone (The
# Ur-Dragon's eminence), and one marked "other" never reduces itself. A
# filter reads the spell's printed mana value: "colourless7" does not reduce
# a colourless X spell whose mana value reaches 7 only with the X paid (a
# floor; no configured deck has one). Not reduced: abilities (equip,
# cycling, an activation), free casts, and the combo gate and the mana kept
# back for combo lines and held activations (DEC-944 holds), which keep printed
# costs and so read high where a reducer is out. Every deck has an entry
# (step 3); one that credits no card pays printed costs everywhere. Owner decision 7 (as written; the owner kept it
# on 2026-12-02: reducers are setup and are cast before the commander): a
# credited card that the cast order would put after threats and draw spells
# is cast with the mana sources (proactive_cast_priority's ``early``), by
# mana value, after a mana source of the same mana value, so before the
# commander, even on a turn whose mana pays for only one of the two. Not
# being a mana source, it pays keeping the mana held back for combo lines
# and paid activations (DEC-944 holds); when they block it, it waits and
# the commander, never held back, is cast. It does not wait for a cheaper
# commander, as a dearer mana source does (owner decision 2026-12-22); a
# credited line piece, threat or draw spell keeps its place after it.
#
# Step 2 (owner decisions of 2026-12-01 and 2026-12-02): a cost read off the
# board or the turn. "firstEachTurn": the entry reduces only the first
# spell its "spells" filter matches each turn (Radagast of Rhosgobel: the
# first creature spell; Zimone, Infinite Analyst: the first spell with {X});
# any such spell cast that turn uses the turn's first (the reducer's own cast
# and the commander's included), and the mark is set only once the spell is
# paid (record_spell_cost_cast), so reading a cost changes nothing.
# "perCounter" with "countersOnFirst": 1 less per +1/+1 counter on the
# card, counting only the counters its own trigger puts on it when the first
# such spell of a turn is cast with it on the battlefield (a floor: Zimone's
# other counters are not read); her discount is read before the counters of
# that cast are added. "self": the card reduces only itself, from the hand
# (Metalwork Colossus: the total mana value of the noncreature artifacts on
# the battlefield, lands among them; The Great Henge: the greatest power
# among the creatures on the battlefield, the commander's included, each
# read by the face it is on the battlefield as (a modal card played as its
# land face is a land, typeWords) and a creature only as creature_now says
# (a Theros god only at its devotion),
# its printed power plus the X it was cast with (the record's xPaid), and
# the token power the deck's token engine records, where it has one;
# counters, Equipment and anthems are not read, a floor). "free" with
# "onceEachTurn" (Darksteel Monolith, decision 5): once each turn, a
# colourless spell cast from the hand for {0}, never the commander (cast
# from the command zone), never an X spell (its X would be 0) and never one
# the reductions already make free. As decision 5 reads, the cast loop
# gives it only once nothing else in the hand can be paid that turn, to the
# dearest such spell left, unpayable or blocked by the mana held back for a
# combo line or a paid activation (free_cast_pick). A spell cast that way is
# still cast from the hand (Zhulodok's cascade reads it). The other reducers
# take nothing off it. The marks and counters see only the cast loop's casts, so
# a first-each-turn entry is refused in a deck with a cascade engine
# (COMMANDER_CASCADE), whose free casts would not set them. A credited card
# the goldfish puts on the battlefield as its land face is refused too
# (build_goldfish_context): there it reduces nothing.
#
# Step 3 (owner decisions 3, 6 and 7 of 2026-12-01): "affinity" with "count"
# (AFFINITY_COUNTS) takes 1 generic per creature, Forest or Sliver on the
# battlefield (affinity_count: creature_now, board_has_type, a changeling a
# Sliver, every creature one while an allCreatureTypes card is out; creature
# tokens are not records and are not counted) off its own card ("self",
# from the hand or the command zone: Witherbloom, the Balancer) and, with a
# "spells" filter, off each such spell while its card is on the battlefield
# (Witherbloom's instants and sorceries). "convoke" ("self") and
# "improvise" (a "spells" filter, on the card that grants it) take nothing
# off: tap_payments pays part of the cost with the permanents they tap, for
# that spell only. It is a cost allocation, not pool mana (accepted
# 2026-12-02): it first takes off the cost what the tapped permanents pay,
# then the pool pays the rest through find_payment with the holds, so the
# mana held back for combo lines and paid activations is checked against
# real mana only, and availableMana never counts what they paid. Convoke
# taps an untapped creature for {1} or one mana of its colour, improvise an
# untapped artifact with no mana of its own (the exclusions of Urza's
# artifact mana) for {1}; both pay toward X too. Decision 3: never a
# permanent the combat test counts when the spell is paid (ready_attackers,
# the test combat uses: a creature is ready from the turn after it entered,
# or that turn when a haste source the simulator models gives it haste;
# printed haste is read only where COMMANDER_HASTE_SOURCES lists it
# (printedHasteNames), so elsewhere a creature with printed haste is tapped
# the turn it enters, and the commander once it can attack is not tapped; one
# kept home later in combat for a hold was a ready attacker when the spell
# was paid, so it is not tapped either), never one whose mana is in the
# pool, never one whose {T} the goldfish uses later (tapUsed,
# build_goldfish_context; the hatch commander and a combo line's ready piece
# are kept out also on the turn they enter, when nothing uses their {T}
# yet: a floor). Decision 6: "convokeTokens" ({"colour": C}) lets
# convoke tap the creature tokens the deck's token engine made this turn
# (swarm_tokens_new), each of colour C and each once a turn; a deck without
# it taps creature cards only (stampede-acres, whose commander's engine
# taps its tokens; anvil-chorus and verdant-tide, whose tokens the goldfish
# does not record). check_spell_cost_reducers accepts "convokeTokens" only
# with a COMMANDER_TOKEN_ENGINE and refuses it beside a TOKEN_MAKER_ENGINE,
# whose commander draw counts the tokens made last turn as untapped after
# the per-turn convoke count is reset, so a token tapped for convoke would
# be counted again: the code form of decision 6's exception for
# stampede-acres. The tapped permanents are tapped once the spell is paid
# (record_spell_cost_cast), so combat and later payments see them tapped.
# Decision 7: Inspiring Statuary, a credited card that is not "self", is
# cast with the mana sources by the rule above. Floor: a spell with convoke
# cast while an improvise card is out taps creatures only, never also
# artifacts (tap_payments reads one of the two); no deck credits both.
#
# Entry per deck: "reducers" ({card: {"amount": N, {colour: N} or one of
# SPELL_COST_REDUCER_AMOUNTS, "spells": filter, "creatureType": type,
# "commandZone": True, "other": bool, "firstEachTurn": True,
# "countersOnFirst": N, "self": True, "onceEachTurn": True, "count":
# AFFINITY_COUNTS}}; "amount" and a filter or a type are required, except on
# a "self" entry, which has none, and an "affinity" entry, which has
# "self", a filter or both), optional "allCreatureTypes"
# (cards that make creature spells every creature type while out: Maskwood
# Nexus), optional "convokeTokens" (above), and
# "notModeled" ((reason, cards), ...: the deck's other cards that change what a
# spell costs or how it is paid and that the goldfish does not credit, each
# with a reason: every card SpellCostReducerTableGuardTests reads as a reducer,
# and any other found by hand, such as an optional additional cost paid by
# tapping). Every deck has an entry (step 3), "reducers" and "notModeled"
# empty where no card of the table's classes is in it.
# Kept out of the table, not listed per deck: free and alternative casts
# (cascade, "without paying", "rather than pay"), the costs of abilities, and
# costs that opponents pay (Kopala, Warden of Waves). The guard reads a deck
# card's front-face text: "spell" or "spells", then, in the same sentence,
# "cost" or "costs", one or more mana symbols in braces (a number, X or a
# colour) and "less", or Maskwood Nexus's "are every creature type" with
# "creature spells" on the same line, Darksteel Monolith's {0}, or step 3's
# "affinity for", "convoke", "improvise" or "delve" (a card that grants one
# too); it fails on such a card in neither list, and on a card listed under
# a "never cast" reason that the goldfish casts.
#
# Filters, closed sets (check_spell_cost_reducers stops the export on any other
# value or key): "spells" by the spell's properties (SPELL_COST_REDUCER_FILTERS:
# noncreature, creature, artifact, a colour, colourless, colourless with mana
# value 7 or more, x: {X} in the mana cost); "creatureType" (SPELL_COST_REDUCER_CREATURE_TYPES), in the
# two wordings the cards use: alone ("Dragon spells") any spell with the type,
# a kindred one too; with "spells": "creature" ("creature spells of the chosen
# type") creature spells only. A changeling is every creature type. Chosen
# types are constants here: Herald's Horn Dwarf (anvil-chorus's tribe: its
# commander and 16 Dwarf creature cards in the 99), Urza's Incubator Eldrazi
# (titan-convergence's tribe: its commander and 14 Eldrazi creature cards in
# the 99), Cloud Key artifact (the-white-forge's guide names it a reducer for
# its artifacts), Morophon Dragon (hidden-legion's guide). Configured: the
# seven decks of step 1 (2026-12-01), five more in step 2 (2026-12-02) and
# the other six in step 3 (2026-12-02): every deck; scorched-orbit, added on
# 2026-12-09, has an entry that credits nothing. "instantSorcery" and
# "nonartifact" (step 3) read the front face's card types.
SPELL_COST_REDUCER_COLOURS = {"white": "W", "blue": "U", "black": "B", "red": "R", "green": "G"}
SPELL_COST_REDUCER_FILTERS = frozenset({"noncreature", "creature", "artifact", "colourless", "colourless7", "x",
                                        "instantSorcery", "nonartifact"} | set(SPELL_COST_REDUCER_COLOURS))
SPELL_COST_REDUCER_CREATURE_TYPES = frozenset({"Dragon", "Dwarf", "Eldrazi"})
# Amounts read off the board or the turn (fleet step 2): "perCounter" (1
# less per +1/+1 counter the entry's own countersOnFirst put on the card),
# "noncreatureArtifactMV" and "greatestPower" (on the card itself, "self"),
# "free" (Darksteel Monolith's {0}, chosen by the cast loop, not a
# reduction); fleet step 3: "affinity" (1 less per permanent its "count"
# names), "convoke" and "improvise" (tap_payments, not a reduction).
SPELL_COST_REDUCER_AMOUNTS = frozenset({"perCounter", "noncreatureArtifactMV", "greatestPower", "free", "affinity",
                                        "convoke", "improvise"})
SPELL_COST_REDUCER_KEYS = frozenset({"amount", "spells", "creatureType", "commandZone", "other", "firstEachTurn",
                                     "countersOnFirst", "self", "onceEachTurn", "count"})
# What an affinity counts (fleet step 3): creatures, Forests (among the
# lands), Slivers (creatures; a changeling is one, and every creature while
# an allCreatureTypes card is out).
AFFINITY_COUNTS = frozenset({"creatures", "Forest", "Sliver"})
HELD_AS_INTERACTION = "never cast: held back as interaction"
KEPT_FOR_COMBO = "never cast: kept in the hand for the combo check"
PLAYED_AS_LAND = "never cast: played as its land face"
WATERBEND_NOT_READ = ("its waterbend {6}, an optional additional cost that tapped artifacts and creatures can help pay, "
                      "changes how the spell is paid and is not read: the spell is read with it unpaid (draw two)")
SPELL_COST_REDUCERS: dict[str, dict] = {
    "anvil-chorus": {
        "reducers": {
            # "White spells you cast cost {1} less to cast."
            "Pearl Medallion": {"amount": 1, "spells": "white"},
            # "Creature spells you cast of the chosen type cost {1} less to
            # cast." Chosen: Dwarf.
            "Herald's Horn": {"amount": 1, "spells": "creature", "creatureType": "Dwarf"},
            # "Convoke"
            "Bennie Bracks, Zoologist": {"amount": "convoke", "self": True},
        },
        # "Creatures you control are every creature type. The same is true for
        # creature spells you control ..."
        "allCreatureTypes": ("Maskwood Nexus",),
        "notModeled": (
            (HELD_AS_INTERACTION, ("Clever Concealment",)),
        ),
    },
    "broodfire-hatchery": {
        "reducers": {
            # "This spell costs {X} less to cast, where X is the greatest power
            # among creatures you control."
            "The Great Henge": {"amount": "greatestPower", "self": True},
        },
        "notModeled": (
            ("its creatures and creature spells are every creature type, and no reducer in this deck reads a "
             "creature type", ("Maskwood Nexus",)),
        ),
    },
    "chain-ignition": {
        # Geist of Saint Thalia and Longshot, Rebel Bowman: "Noncreature
        # spells you cast cost {1} less to cast."
        "reducers": {
            "Geist of Saint Thalia": {"amount": 1, "spells": "noncreature"},
            "Longshot, Rebel Bowman": {"amount": 1, "spells": "noncreature"},
        },
        # Artist's Talent, level 2: "Noncreature spells you cast cost {1} less
        # to cast." Spirit Water Revival: "As an additional cost to cast this
        # spell, you may waterbend {6}. (While paying a waterbend cost, you can
        # tap your artifacts and creatures to help. Each one pays for {1}.)"
        "notModeled": (
            ("a Class's level 2 needs the Class levelled, which the goldfish does not do", ("Artist's Talent",)),
            (WATERBEND_NOT_READ, ("Spirit Water Revival",)),
        ),
    },
    # No card in this deck changes what a spell costs.
    "creeping-corruption": {"reducers": {}, "notModeled": ()},
    "eternal-agony": {
        "reducers": {},
        "notModeled": (
            # Blasphemous Act ("costs {1} less to cast for each creature on the
            # battlefield"), Bolt Bend ("costs {3} less ... if you control a
            # creature with power 4 or greater"), Scales of Shale ("Affinity
            # for Lizards").
            (HELD_AS_INTERACTION, ("Blasphemous Act", "Bolt Bend", "Scales of Shale")),
            # Advanced Reconstruction, level 3: "Spells you cast from anywhere
            # other than your hand cost {2} less to cast."
            ("a Class's level 3 needs the Class levelled, which the goldfish does not do",
             ("Advanced Reconstruction",)),
        ),
    },
    "eternal-harvest": {
        "reducers": {},
        "notModeled": (
            # "This spell costs {1} less to cast if an opponent controls no
            # basic lands."
            (PLAYED_AS_LAND, ("Hagra Mauling // Hagra Broodpit",)),
        ),
    },
    "exponential-growth": {
        "reducers": {
            # "The first spell you cast with {X} in its mana cost each turn costs
            # {1} less to cast for each +1/+1 counter on Zimone. / Whenever you
            # cast your first spell with {X} in its mana cost each turn, put two
            # +1/+1 counters on Zimone."
            "Zimone, Infinite Analyst": {"amount": "perCounter", "spells": "x", "firstEachTurn": True,
                                         "countersOnFirst": 2},
            # "This spell costs {X} less to cast, where X is the greatest power
            # among creatures you control."
            "The Great Henge": {"amount": "greatestPower", "self": True},
        },
        "notModeled": (),
    },
    # No card in this deck changes what a spell costs (its free casts are out
    # of the table).
    "gathering-shadow": {"reducers": {}, "notModeled": ()},
    "hidden-legion": {
        "reducers": {
            # "Dragon spells you cast cost {1} less to cast."
            "Dragonlord's Servant": {"amount": 1, "creatureType": "Dragon"},
            # "Eminence — As long as The Ur-Dragon is in the command zone or on
            # the battlefield, other Dragon spells you cast cost {1} less to cast."
            "The Ur-Dragon": {"amount": 1, "creatureType": "Dragon", "commandZone": True, "other": True},
            # "Spells of the chosen type you cast cost {W}{U}{B}{R}{G} less to
            # cast. This effect reduces only the amount of colored mana you
            # pay." Chosen: Dragon.
            "Morophon, the Boundless": {"amount": {"W": 1, "U": 1, "B": 1, "R": 1, "G": 1},
                                        "creatureType": "Dragon"},
            # "Affinity for Slivers"
            "Thrumming Hivepool": {"amount": "affinity", "count": "Sliver", "self": True},
        },
        # "Creatures you control are every creature type. The same is true for
        # creature spells you control ..."
        "allCreatureTypes": ("Maskwood Nexus",),
        "notModeled": (
            (HELD_AS_INTERACTION, ("Clever Concealment",)),
        ),
    },
    "hoard-and-bleed": {
        "reducers": {},
        "notModeled": (
            # "This spell costs {1} less to cast for each creature on the
            # battlefield."
            (HELD_AS_INTERACTION, ("Blasphemous Act",)),
        ),
    },
    "perpetual-bloom": {
        "reducers": {
            # "The first creature spell you cast each turn costs {2} less to cast
            # and can be cast as though it had flash." (swap round 5,
            # 2026-12-14)
            "Radagast of Rhosgobel": {"amount": 2, "spells": "creature", "firstEachTurn": True},
            # "This spell costs {X} less to cast, where X is the greatest power
            # among creatures you control."
            "The Great Henge": {"amount": "greatestPower", "self": True},
        },
        "notModeled": (
            (HELD_AS_INTERACTION, ("Clever Concealment",)),
        ),
    },
    # No card in this deck changes what a spell costs (its warp, "without
    # paying" and "rather than pay" casts are alternative casts, out of the
    # table).
    "scorched-orbit": {"reducers": {}, "notModeled": ()},
    "stampede-acres": {
        "reducers": {
            # "This spell costs {X} less to cast, where X is the greatest power
            # among creatures you control."
            "The Great Henge": {"amount": "greatestPower", "self": True},
            # "Convoke" (decision 6: the commander's token engine taps this
            # deck's tokens, so convoke taps creature cards only, a floor).
            "Bennie Bracks, Zoologist": {"amount": "convoke", "self": True},
            "March of the Multitudes": {"amount": "convoke", "self": True},
        },
        "notModeled": (
            (HELD_AS_INTERACTION, ("Clever Concealment", "Hour of Reckoning")),
        ),
    },
    "the-white-forge": {
        "reducers": {
            # "Artifact spells you cast cost {1} less to cast."
            "Foundry Inspector": {"amount": 1, "spells": "artifact"},
            # "Spells you cast of the chosen type cost {1} less to cast."
            # Chosen: artifact.
            "Cloud Key": {"amount": 1, "spells": "artifact"},
            # "Nonartifact spells you cast have improvise."
            "Inspiring Statuary": {"amount": "improvise", "spells": "nonartifact"},
        },
        "notModeled": (
            (HELD_AS_INTERACTION, ("Clever Concealment",)),
        ),
    },
    "tidal-legion": {
        "reducers": {
            # "Blue spells you cast cost {1} less to cast."
            "Sapphire Medallion": {"amount": 1, "spells": "blue"},
            # "Convoke"
            "Harmonized Crescendo": {"amount": "convoke", "self": True},
            "Transcendent Message": {"amount": "convoke", "self": True},
        },
        # Decision 6: the 1/1 blue Merfolk Namor the Sub-Mariner makes
        # (COMMANDER_TOKEN_ENGINE) that turn count for convoke.
        "convokeTokens": {"colour": "U"},
        # Spirit Water Revival: "As an additional cost to cast this spell, you
        # may waterbend {6}. (While paying a waterbend cost, you can tap your
        # artifacts and creatures to help. Each one pays for {1}.)"
        "notModeled": (
            (HELD_AS_INTERACTION, ("Brush Off",)),
            (WATERBEND_NOT_READ, ("Spirit Water Revival",)),
        ),
    },
    "titan-convergence": {
        "reducers": {
            # "Artifact spells you cast cost {1} less to cast."
            "Foundry Inspector": {"amount": 1, "spells": "artifact"},
            # "Colorless spells you cast cost {2} less to cast."
            "Ugin, the Ineffable": {"amount": 2, "spells": "colourless"},
            # "Colorless Eldrazi spells you cast cost {2} less to cast." (a land)
            "Eye of Ugin": {"amount": 2, "spells": "colourless", "creatureType": "Eldrazi"},
            # "Colorless spells you cast with mana value 7 or greater cost {1}
            # less to cast."
            "It That Heralds the End": {"amount": 1, "spells": "colourless7"},
            # "Creature spells of the chosen type cost {2} less to cast."
            # Chosen: Eldrazi.
            "Urza's Incubator": {"amount": 2, "spells": "creature", "creatureType": "Eldrazi"},
            # "This spell costs {X} less to cast, where X is the total mana value
            # of noncreature artifacts you control."
            "Metalwork Colossus": {"amount": "noncreatureArtifactMV", "self": True},
            # "Once each turn, you may pay {0} rather than pay the mana cost for a
            # colorless spell you cast from your hand."
            "Darksteel Monolith": {"amount": "free", "spells": "colourless", "onceEachTurn": True},
        },
        "notModeled": (
            (HELD_AS_INTERACTION, ("Not of This World",)),
            # "The first creature spell you cast each turn costs {2} less to
            # cast." (check_spell_cost_reducers refuses such a reducer there).
            ("its first-creature-each-turn reduction is not read in a deck whose commander cascades",
             ("Conduit of Ruin",)),
            ("its reduction counts the card types in the graveyard, which the goldfish does not track",
             ("Emrakul, the Promised End",)),
        ),
    },
    "verdant-tide": {
        "reducers": {
            # "The first creature spell you cast each turn costs {2} less to cast
            # and can be cast as though it had flash."
            "Radagast of Rhosgobel": {"amount": 2, "spells": "creature", "firstEachTurn": True},
            # "This spell costs {X} less to cast, where X is the greatest power
            # among creatures you control."
            "The Great Henge": {"amount": "greatestPower", "self": True},
            # "Affinity for Forests"
            "Sapling Nursery": {"amount": "affinity", "count": "Forest", "self": True},
            # "Convoke"
            "Selfless Safewright": {"amount": "convoke", "self": True},
        },
        "notModeled": (),
    },
    "witherbloom-the-balancer": {
        "reducers": {
            # "Affinity for creatures ... Instant and sorcery spells you cast
            # have affinity for creatures."
            "Witherbloom, the Balancer": {"amount": "affinity", "count": "creatures", "self": True,
                                          "spells": "instantSorcery"},
        },
        "notModeled": (
            # "This spell costs {1} less to cast if an opponent controls no
            # basic lands."
            (PLAYED_AS_LAND, ("Hagra Mauling // Hagra Broodpit",)),
            # Sprout Swarm: "Convoke"; Afterlife from the Loam: "Delve".
            # Both are combo pieces the goldfish keeps in the hand.
            (KEPT_FOR_COMBO, ("Afterlife from the Loam", "Sprout Swarm")),
        ),
    },
    "zada-hedron-grinder": {
        "reducers": {
            # "Red spells you cast cost {1} less to cast."
            "Ruby Medallion": {"amount": 1, "spells": "red"},
        },
        "notModeled": (
            (HELD_AS_INTERACTION, ("Bolt Bend",)),
        ),
    },
}


def check_spell_cost_reducers(deck_id: str, config: dict, commander_name: str) -> None:
    """Stop on a SPELL_COST_REDUCERS entry the goldfish cannot read: an
    entry that is not a mapping, or a key other than reducers, notModeled,
    allCreatureTypes and convokeTokens; reducers that is not a mapping of card
    names; a
    reducer that is not a mapping, has a key outside
    SPELL_COST_REDUCER_KEYS, an amount that is not a positive integer, a
    mapping of colours to positive integers or one of
    SPELL_COST_REDUCER_AMOUNTS, no filter (a "self" entry has none), a filter outside
    SPELL_COST_REDUCER_FILTERS, a creature type outside
    SPELL_COST_REDUCER_CREATURE_TYPES, a "commandZone" other than True or on
    a card that is not the deck's commander (``commander_name``), or an
    "other" that is not a bool; step 2's shapes: "firstEachTurn",
    "self" and "onceEachTurn" only True; "firstEachTurn" with a "spells"
    filter and no creature type; "perCounter" with "firstEachTurn" and
    "countersOnFirst" (a positive integer), and "countersOnFirst" only with
    it; "noncreatureArtifactMV" and "greatestPower" only on a "self" entry
    with no filter, and "self" only with them; "free" with "onceEachTurn" on
    colourless spells, and "onceEachTurn" only with it; step 3's shapes:
    "affinity" with a "count" in AFFINITY_COUNTS on itself ("self"), on a
    "spells" filter or both, and "count" only with it; "convoke" on itself
    with no filter; "improvise" with a "spells" filter and no "self" or
    creature type; "convokeTokens" a mapping {"colour": one of WUBRG} in a
    deck with a COMMANDER_TOKEN_ENGINE, no TOKEN_MAKER_ENGINE and a convoke
    entry; allCreatureTypes that is not a tuple or list of card names;
    notModeled that is not a tuple or list of (reason, cards) pairs, a reason
    a non-blank string and the cards a non-empty tuple or list of card names
    (a bare string in place of the cards is refused). Every refusal is a
    ValueError (an unhashable value too) naming the deck and the card (the
    pair, for notModeled)."""
    if (not isinstance(config, dict) or not {"reducers", "notModeled"} <= set(config)
            or set(config) - {"reducers", "notModeled", "allCreatureTypes", "convokeTokens"}):
        raise ValueError(f"{deck_id}: SPELL_COST_REDUCERS entry {config!r}: expected a mapping with keys "
                         "reducers, notModeled and optionally allCreatureTypes and convokeTokens")
    if not isinstance(config["reducers"], dict) or not all(isinstance(name, str) for name in config["reducers"]):
        raise ValueError(f"{deck_id}: SPELL_COST_REDUCERS reducers {config['reducers']!r} is not a mapping of "
                         "card names to entries")
    for name, entry in sorted(config["reducers"].items()):
        if not isinstance(entry, dict):
            raise ValueError(f"{deck_id}: SPELL_COST_REDUCERS {name}: {entry!r} is not a mapping of "
                             f"{sorted(SPELL_COST_REDUCER_KEYS)}")
        problems = sorted(f"key {key!r}" for key in set(entry) - SPELL_COST_REDUCER_KEYS)
        amount = entry.get("amount")
        whole = isinstance(amount, int) and not isinstance(amount, bool) and amount >= 1
        coloured = (isinstance(amount, dict) and amount and set(amount) <= set("WUBRG")
                    and all(isinstance(n, int) and not isinstance(n, bool) and n >= 1 for n in amount.values()))
        word = amount if isinstance(amount, str) and amount in SPELL_COST_REDUCER_AMOUNTS else None
        if not (whole or coloured or word):
            problems.append(f"amount {amount!r}")
        for flag in ("firstEachTurn", "self", "onceEachTurn"):
            if flag in entry and entry[flag] is not True:
                problems.append(f"{flag} {entry[flag]!r} (only True)")
        own = word in ("noncreatureArtifactMV", "greatestPower", "convoke")
        if (own and not entry.get("self")) or (entry.get("self") and not own and word != "affinity"):
            problems.append("self: always with noncreatureArtifactMV, greatestPower or convoke, and with "
                            "affinity where the card has it itself; with no other amount")
        elif own and ("spells" in entry or "creatureType" in entry):
            problems.append("self: a self entry reduces only itself and takes no filter")
        if not own and not (word == "affinity" and entry.get("self")) and "spells" not in entry \
                and "creatureType" not in entry:
            problems.append("missing a filter (spells or creatureType)"
                            + ("; affinity: on itself (self), on the spells of a filter, or both"
                               if word == "affinity" else ""))
        count = entry.get("count")
        if (word == "affinity") != ("count" in entry) or (word == "affinity" and (
                not isinstance(count, str) or count not in AFFINITY_COUNTS)):
            problems.append(f"count {count!r}: only and always with affinity, one of {sorted(AFFINITY_COUNTS)}")
        if entry.get("firstEachTurn") and ("spells" not in entry or "creatureType" in entry):
            problems.append("firstEachTurn: needs a spells filter and no creatureType")
        counters = entry.get("countersOnFirst")
        if (word == "perCounter") != ("countersOnFirst" in entry) or (word == "perCounter" and (
                not entry.get("firstEachTurn") or not isinstance(counters, int) or isinstance(counters, bool)
                or counters < 1)):
            problems.append(f"countersOnFirst {counters!r}: a positive integer, only and always with "
                            "perCounter and firstEachTurn")
        if (word == "free") != bool(entry.get("onceEachTurn")):
            problems.append("onceEachTurn: only and always with the amount free")
        elif word == "free" and (entry.get("spells") != "colourless" or "creatureType" in entry):
            problems.append("free: on colourless spells only")
        # Each shape takes only its own keys.
        own_keys = ({"amount", "self"} if own else {"amount", "spells", "onceEachTurn"} if word == "free"
                    else {"amount", "count", "self", "spells"} if word == "affinity"
                    else {"amount", "spells"} if word == "improvise"
                    else {"amount", "spells", "firstEachTurn", "countersOnFirst"} if entry.get("firstEachTurn")
                    else None)
        if own_keys is not None:
            problems += sorted(f"key {key!r}: not used by this entry's shape" for key in set(entry) - own_keys
                               if key in SPELL_COST_REDUCER_KEYS)
        if entry.get("spells") == "x" and "creatureType" in entry:
            problems.append("creatureType: not with spells x")
        if entry.get("firstEachTurn") and deck_id in COMMANDER_CASCADE:
            problems.append("firstEachTurn: this deck has a cascade engine (COMMANDER_CASCADE), whose casts the "
                            "marks would not see")
        if "spells" in entry and (not isinstance(entry["spells"], str)
                                  or entry["spells"] not in SPELL_COST_REDUCER_FILTERS):
            problems.append(f"filter {entry['spells']!r}")
        if "creatureType" in entry and (not isinstance(entry["creatureType"], str)
                                        or entry["creatureType"] not in SPELL_COST_REDUCER_CREATURE_TYPES):
            problems.append(f"creatureType {entry['creatureType']!r}")
        if "commandZone" in entry and entry["commandZone"] is not True:
            problems.append(f"commandZone {entry['commandZone']!r} (only True)")
        elif entry.get("commandZone") and name != commander_name:
            problems.append(f"commandZone on a card that is not the deck's commander ({commander_name})")
        if "other" in entry and not isinstance(entry["other"], bool):
            problems.append(f"other {entry['other']!r}")
        if problems:
            raise ValueError(f"{deck_id}: SPELL_COST_REDUCERS {name}: " + "; ".join(problems)
                             + f" (filters: {sorted(SPELL_COST_REDUCER_FILTERS)}; creature types: "
                             f"{sorted(SPELL_COST_REDUCER_CREATURE_TYPES)})")
    tokens = config.get("convokeTokens")
    if tokens is not None:
        if (not isinstance(tokens, dict) or set(tokens) != {"colour"} or not isinstance(tokens["colour"], str)
                or tokens["colour"] not in ("W", "U", "B", "R", "G")):
            raise ValueError(f"{deck_id}: SPELL_COST_REDUCERS convokeTokens {tokens!r}: expected "
                             "{'colour': one of W, U, B, R, G}")
        if deck_id in TOKEN_MAKER_ENGINE:
            raise ValueError(f"{deck_id}: SPELL_COST_REDUCERS convokeTokens: the deck's TOKEN_MAKER_ENGINE counts "
                             "the tokens made last turn as untapped for its commander's draw, which would count a "
                             "token tapped for convoke again (owner decision 6: there convoke taps creature cards "
                             "only)")
        if deck_id not in COMMANDER_TOKEN_ENGINE:
            raise ValueError(f"{deck_id}: SPELL_COST_REDUCERS convokeTokens: the deck has no token engine "
                             "(COMMANDER_TOKEN_ENGINE) that records the tokens it makes")
        if not any(entry.get("amount") == "convoke" for entry in config["reducers"].values()):
            raise ValueError(f"{deck_id}: SPELL_COST_REDUCERS convokeTokens: no convoke entry taps them")
    every = config.get("allCreatureTypes", ())
    if not isinstance(every, (tuple, list)) or not all(isinstance(card, str) and card.strip() for card in every):
        raise ValueError(f"{deck_id}: SPELL_COST_REDUCERS allCreatureTypes {every!r}: expected a tuple or list "
                         "of card names")
    pairs = config["notModeled"]
    if not isinstance(pairs, (tuple, list)):
        raise ValueError(f"{deck_id}: SPELL_COST_REDUCERS notModeled {pairs!r}: expected (reason, cards) pairs")
    for pair in pairs:
        if (not isinstance(pair, (tuple, list)) or len(pair) != 2
                or not isinstance(pair[0], str) or not pair[0].strip()
                or not isinstance(pair[1], (tuple, list)) or not pair[1]
                or not all(isinstance(card, str) and card.strip() for card in pair[1])):
            raise ValueError(f"{deck_id}: SPELL_COST_REDUCERS notModeled {pair!r}: expected a non-blank reason "
                             "and a non-empty tuple or list of card names")


def check_ping_spell_drawers(deck_id: str, config: dict) -> None:
    """Stop on a COMMANDER_PING_ENGINE spellDrawers entry the goldfish cannot
    read: its keys are types (a set or frozenset of type words), spells
    ("instantSorcery" or "noncreature") and noCardTriggers (a non-negative
    integer, not a bool). The message names the deck and the card (the deck
    alone when spellDrawers is not a mapping)."""
    if not isinstance(config["spellDrawers"], dict):
        raise ValueError(f"{deck_id}: COMMANDER_PING_ENGINE spellDrawers {config['spellDrawers']!r} is not a "
                         "mapping of card names to entries")
    for name, entry in sorted(config["spellDrawers"].items()):
        if (not isinstance(entry, dict) or set(entry) != {"types", "spells", "noCardTriggers"}
                or not isinstance(entry["types"], (set, frozenset))
                or not all(isinstance(word, str) for word in entry["types"])
                or entry["spells"] not in ("instantSorcery", "noncreature")
                or not isinstance(entry["noCardTriggers"], int) or isinstance(entry["noCardTriggers"], bool)
                or entry["noCardTriggers"] < 0):
            raise ValueError(f"{deck_id}: COMMANDER_PING_ENGINE spellDrawers {name}: {entry!r} (expected types "
                             "a set of type words, spells 'instantSorcery' or 'noncreature', noCardTriggers an "
                             "integer >= 0)")


LAND_ENGINE_KEYS = frozenset({
    "stationTarget", "drainPerLand", "stationBodies", "outlets", "manaOutlet", "massReturns", "massSacrifices",
    "entryMills", "landfallMills", "landDrops", "commanderAbility", "sagaFinds", "tutors", "held",
    "mulliganKeep", "credited", "notCredited", "notModelled"})
# The drain-multiplier rule (owner-approved 2026-12-10): card name ->
# {"kind": "lifeLoss"} (Bloodletter of Aclazotz) or {"kind": "extraTrigger",
# "cost": its activation} (Lwaxana Troi, Charming Guest).
LAND_ENGINE_OPTIONAL_KEYS = frozenset({"drainMultipliers"})
LAND_ENGINE_TUTOR_ZONES = frozenset({"battlefield", "hand"})


def check_land_sacrifice_engine(deck_id: str, config: dict) -> None:
    """Stop on a LAND_SACRIFICE_ENGINE entry the goldfish cannot read: a key
    outside LAND_ENGINE_KEYS and LAND_ENGINE_OPTIONAL_KEYS or a missing one
    of the first, a drainMultipliers entry that is not a card outside held
    and the engine's other cards (station bodies, outlets, mass returns and
    sacrifices, saga finds; a tutor is held) mapped to exactly {"kind":
    "lifeLoss"} or {"kind": "extraTrigger", "cost": a cost with no {X}}, or
    two cards of one kind, a count that is not a
    positive integer, a body whose ``leaves`` is not in LAND_ENGINE_LEAVES or
    whose warp cost is not a mana cost (gate_tags_lib's check of a combo
    line's extraCost: "" and "{3}{GG}" fail), has {X} or a symbol the cost
    reader refuses, an activation cost likewise, a manaOutlet that is not
    an outlet, a commanderAbility that is not counters, a cost (likewise)
    and draws, sagaFinds
    that are not Saga: (card names), a mulliganKeep card that is not held,
    a tutor that is not held or whose entry is not a zone of
    LAND_ENGINE_TUTOR_ZONES and "any" or pieces of a line (with
    ``sacrificesCreature`` True or absent),
    and credited, notCredited or
    notModelled lines that are not (card, ability, fragments) and (reason,
    entries) with non-blank strings. The message names the deck."""
    def fail(what: str) -> None:
        raise ValueError(f"{deck_id}: LAND_SACRIFICE_ENGINE {what}")

    def names(value) -> bool:
        return isinstance(value, tuple) and all(isinstance(name, str) and name.strip() for name in value)

    def cost_ok(cost) -> bool:
        """A mana cost with no {X}, by the check a combo line's extraCost
        passes (symbols as cards print them; "" and "{3}{GG}" are not
        costs; it refuses every symbol the cost reader refuses)."""
        return gate_tags_lib._fixed_cost(cost) is None

    def counts(value) -> bool:
        return isinstance(value, dict) and all(
            isinstance(count, int) and not isinstance(count, bool) and count > 0 for count in value.values())

    def lines(value) -> bool:
        return isinstance(value, tuple) and all(
            isinstance(line, tuple) and len(line) == 3 and isinstance(line[0], str) and line[0].strip()
            and isinstance(line[1], str) and line[1].strip() and names(line[2]) and line[2] for line in value)

    if not LAND_ENGINE_KEYS <= set(config) <= LAND_ENGINE_KEYS | LAND_ENGINE_OPTIONAL_KEYS:
        fail(f"keys {sorted((set(config) ^ LAND_ENGINE_KEYS) - LAND_ENGINE_OPTIONAL_KEYS)}: expected exactly "
             f"{sorted(LAND_ENGINE_KEYS)} and optionally {sorted(LAND_ENGINE_OPTIONAL_KEYS)}")
    for key in ("stationTarget", "drainPerLand"):
        if not counts({key: config[key]}):
            fail(f"{key} {config[key]!r} is not a positive integer")
    bodies = config["stationBodies"]
    if not isinstance(bodies, dict) or not all(
            isinstance(entry, dict) and set(entry) <= {"warp", "leaves"} and entry.get("leaves") in LAND_ENGINE_LEAVES
            and ("warp" not in entry or cost_ok(entry["warp"])) for name, entry in bodies.items()):
        fail(f"stationBodies {bodies!r} (expected name: {{'leaves': 'end' or 'upkeep', optional 'warp' cost}})")
    if not names(config["outlets"]) or config["manaOutlet"] not in config["outlets"] + (None,):
        fail(f"outlets {config['outlets']!r} or manaOutlet {config['manaOutlet']!r}")
    for key in ("massReturns", "massSacrifices"):
        if not isinstance(config[key], dict) or not all(
                cost is None or cost_ok(cost) for name, cost in config[key].items()):
            fail(f"{key} {config[key]!r} (expected name: an activation cost with no {{X}}, or None)")
    for key in ("entryMills", "landfallMills", "landDrops"):
        if not counts(config[key]):
            fail(f"{key} {config[key]!r} (expected name: a positive count)")
    ability = config["commanderAbility"]
    if not isinstance(ability, dict) or set(ability) != {"counters", "cost", "draws"} \
            or not counts({"counters": ability["counters"], "draws": ability["draws"]}) \
            or not cost_ok(ability["cost"]):
        fail(f"commanderAbility {ability!r} (expected counters and draws, positive, and a cost with no {{X}})")
    if not isinstance(config["sagaFinds"], dict) or not all(
            names(finds) and finds for finds in config["sagaFinds"].values()):
        fail(f"sagaFinds {config['sagaFinds']!r} (expected Saga: a tuple of card names)")
    if not names(config["held"]) or not names(config["mulliganKeep"]) \
            or not set(config["mulliganKeep"]) <= set(config["held"]):
        fail("held and mulliganKeep must be tuples of names, mulliganKeep among held")
    pieces = set(config["outlets"]) | set(config["massReturns"]) | set(config["massSacrifices"])
    tutors = config["tutors"]
    if not isinstance(tutors, dict) or not set(tutors) <= set(config["held"]) or not all(
            isinstance(entry, dict) and set(entry) <= {"to", "finds", "sacrificesCreature"}
            and entry.get("to") in LAND_ENGINE_TUTOR_ZONES
            and (entry.get("finds") == "any" or names(entry.get("finds")) and entry["finds"]
                 and set(entry["finds"]) <= pieces)
            and entry.get("sacrificesCreature", True) is True for entry in tutors.values()):
        fail(f"tutors {tutors!r} (expected held tutor: {{'to': 'battlefield' or 'hand', 'finds': 'any' or "
             f"pieces of a line, optional 'sacrificesCreature': True}})")
    if not lines(config["credited"]):
        fail("credited: expected (card, ability, fragments) lines")
    for key, entry_ok in (("notCredited", lines), ("notModelled", names)):
        if not isinstance(config[key], tuple) or not all(
                isinstance(group, tuple) and len(group) == 2 and isinstance(group[0], str) and group[0].strip()
                and entry_ok(group[1]) and group[1] for group in config[key]):
            fail(f"{key}: expected (reason, entries) groups with a non-blank reason")

    def multiplier_ok(entry) -> bool:
        if entry == {"kind": "lifeLoss"}:
            return True
        return (isinstance(entry, dict) and set(entry) == {"kind", "cost"} and entry["kind"] == "extraTrigger"
                and isinstance(entry["cost"], str) and cost_ok(entry["cost"]))

    # The engine's other cards (a tutor is held): a multiplier card is an
    # ordinary creature to the goldfish, never one of them.
    engine_cards = (set(config["held"]) | set(bodies) | pieces
                    | {card for cards in config["sagaFinds"].values() for card in cards})
    multipliers = config.get("drainMultipliers", {})
    if not isinstance(multipliers, dict) or not all(
            isinstance(name, str) and name.strip() and name not in engine_cards and multiplier_ok(entry)
            for name, entry in multipliers.items()) or any(
            sum(1 for entry in multipliers.values() if entry["kind"] == kind) > 1
            for kind in ("lifeLoss", "extraTrigger")):
        fail(f"drainMultipliers {multipliers!r} (expected at most one card of each kind, none of them held or "
             "another card of the engine: {'kind': 'lifeLoss'} or {'kind': 'extraTrigger', 'cost': a cost with "
             "no {X}})")


def ready_attackers(permanents: list[dict], turn: int) -> list[dict]:
    """Permanent records that attack this turn (DEC-940).

    The same predicate ``metrics_from_board`` sums for the reported ``combat``
    field: a positive combat proxy and combat readiness reached.
    """
    return [
        permanent for permanent in permanents
        if permanent["combat"] > 0 and permanent["combatReadyTurn"] <= turn
    ]


def attack_candidates(permanents: list[dict], turn: int) -> list[dict]:
    """Permanent records the goldfish can declare as attackers now: the ready
    attackers that are untapped (one tapped for mana or by an ability of its
    own, or one that attacked without vigilance, cannot attack). The
    attacker selection starts from these and keeps home the ones its turn
    needs elsewhere; LIFE_GAIN_ENGINE's targetCounters choose among them."""
    return [permanent for permanent in ready_attackers(permanents, turn) if not permanent.get("tapped")]


def combat_phase_damage(attackers: list[dict], modifiers: dict | None,
                        board: set[str], phase_index: int) -> float:
    """Damage one combat phase deals, with the DEC-940 multipliers applied.

    ``phase_index`` is 0 for the turn's first combat. With no modifiers config
    (or none of the configured permanents on the battlefield) this is exactly
    the unmodified sum the goldfish has always credited.
    """
    values = [float(permanent["combat"]) for permanent in attackers]
    if modifiers is None or not values:
        return sum(values)

    # Zopandrel: one doubling per beginning-of-combat trigger the creature was
    # present for. `combatEntryPhase` is the phase a creature entered during
    # (absent = already on the battlefield before combat, i.e. -1).
    if modifiers["teamDoublerNames"] & board:
        for idx, permanent in enumerate(attackers):
            entry_phase = permanent.get("combatEntryPhase", -1)
            values[idx] *= 2 ** max(0, phase_index - entry_phase)

    # Xenagos: +X/+X where X is that creature's power, on another target
    # creature — the biggest attacker that was already on the battlefield when
    # the beginning-of-combat trigger went on the stack.
    if modifiers["largestDoublerNames"] & board:
        targetable = [
            idx for idx, permanent in enumerate(attackers)
            if permanent["name"] not in modifiers["largestDoublerNames"]
            and permanent.get("combatEntryPhase", -1) < phase_index
        ]
        if targetable:
            best = max(targetable, key=lambda idx: values[idx])
            values[best] *= 2

    total = sum(values)
    # Raphael: attacking creatures you control have double strike.
    if modifiers["doubleStrikeGrantNames"] & board:
        total *= 2
    return total


def life_gain_entry_events(record: dict, permanents: list[dict], profiles: dict, engine: dict) -> int:
    """Gain events (LIFE_GAIN_ENGINE) as ``record``, a permanent of ours on
    ``permanents``, enters: when it is a creature (creature_now: Heliod below
    his devotion is not one), one for each other anyCreatureEnters and
    ownCreatureEnters card on the battlefield; when it is a creature or a
    planeswalker, one for each other ownCreatureOrPlaneswalkerEnters card;
    when it is a creature or an artifact (a Lotus included), one for each
    creatureOrArtifactEnters card, itself included."""
    profile = profiles[record["name"]]
    creature = creature_now(profile, permanents, profiles)
    planeswalker = "Planeswalker" in profile["typeWords"]
    artifact = "Artifact" in profile["typeWords"]
    sees_creature = engine["anyCreatureEnters"] | engine["ownCreatureEnters"]
    events = 0
    for other in permanents:
        if creature and other is not record and other["name"] in sees_creature:
            events += 1
        if ((creature or planeswalker) and other is not record
                and other["name"] in engine["ownCreatureOrPlaneswalkerEnters"]):
            events += 1
        if (creature or artifact) and other["name"] in engine["creatureOrArtifactEnters"]:
            events += 1
    return events


def life_gain_cast_events(used: list[str], permanents: list[dict], engine: dict) -> int:
    """Gain events (LIFE_GAIN_ENGINE) as a spell is cast and paid for, before
    it resolves: one for each castGain permanent on the battlefield
    (Aetherflux Reservoir; the one being cast is not there yet), one for each
    manaGain source the payment tapped (``used``: the names of the permanents
    whose mana it spent first this turn), and for each manaOpponentCreature
    source it tapped, the creature an opponent gets: one event for each
    anyCreatureEnters and opponentCreatureEnters card on the battlefield."""
    events = sum(1 for permanent in permanents if permanent["name"] in engine["castGain"])
    sees_opponents = engine["anyCreatureEnters"] | engine["opponentCreatureEnters"]
    for name in used:
        if name in engine["manaGain"]:
            events += 1
        if name in engine["manaOpponentCreature"]:
            events += sum(1 for permanent in permanents if permanent["name"] in sees_opponents)
    return events


def life_gain_counters(permanents: list[dict], profiles: dict, engine: dict, turn: int) -> None:
    """The +1/+1 counters one gain event puts (LIFE_GAIN_ENGINE), each one
    added to a creature's combat value: one on each selfCounters creature,
    one on each creature (creature_now) for each teamCounters card, and for
    each targetCounters card one on the creature with the highest combat
    value among those the goldfish could declare as attackers now
    (attack_candidates, the test the attacker selection uses; the first on
    the battlefield among equals), or on that card itself when none can; all
    of them twice while the triggerDoubler is on the battlefield."""
    times = 2 if any(permanent["name"] == engine["triggerDoubler"] for permanent in permanents) else 1
    creatures = [permanent for permanent in permanents
                 if creature_now(profiles[permanent["name"]], permanents, profiles)]
    for _ in range(times):
        for record in creatures:
            if record["name"] in engine["selfCounters"]:
                record["combat"] += 1
        for _grower in (permanent for permanent in permanents if permanent["name"] in engine["teamCounters"]):
            for record in creatures:
                record["combat"] += 1
        for grower in (permanent for permanent in permanents if permanent["name"] in engine["targetCounters"]):
            can_attack = [record for record in attack_candidates(permanents, turn)
                          if creature_now(profiles[record["name"]], permanents, profiles)]
            target = max(can_attack, key=lambda record: record["combat"]) if can_attack else grower
            target["combat"] += 1


def combo_slot_lists(combo: dict) -> list[list[str]]:
    """Return a combo's slots as lists of interchangeable member card names.

    Slot schema: ``combo["slots"]`` is a list of slots, each a list of names
    or ``{"members": [names], "noPriority": True}`` (build_combo_assembly_lines
    refuses any other slot). Back-compat: a combo declared with a bare
    ``combo["pieces"]`` list is read as one 1-card slot per piece.
    """
    if combo.get("slots"):
        return [list(slot["members"]) if isinstance(slot, dict) else list(slot) for slot in combo["slots"]]
    return [[piece] for piece in combo.get("pieces", [])]


def build_combo_assembly_lines(deck_id: str, decklist: list[str],
                               commander_name: str) -> list[dict]:
    """Per-combo slot spec for the goldfish assembly tracker.

    Each line: ``{name, pieces, slots, requiresCommander, description}`` where
    every slot is ``{members: [names present in deck], isCommander: bool,
    noPriority: bool}``. A slot is valid if it names the commander (auto-filled
    from the command zone) or holds >=1 member present in the decklist; a
    combo whose every slot is valid is included. Combos with a
    missing-from-deck slot are dropped (the deck cannot assemble them) —
    mirrors the old closed-form behaviour.

    A slot is a non-empty list of card names, or ``{"members": [card names],
    "noPriority": True}`` with a non-empty list, a slot added without cast
    priority (owner decision 27, 6b: its cards are not line members by it,
    build_goldfish_context); any other slot, a combo with no slot (no
    slots and no pieces) or one with both slots and pieces raises ValueError. A card listed in two slots of one combo
    raises ValueError: assembly (assembly_tutor_cost) reads each slot as filled
    by any of its drawn members, so one card would fill both, and two slots
    could keep the same card from paying an extra cost. With every member in
    one slot only, one card fills at most one slot.
    """
    deck_cards = set(decklist)
    lines = []
    for combo in KEY_COMBOS.get(deck_id, []):
        if "slots" in combo and "pieces" in combo:
            raise ValueError(f"KEY_COMBOS {deck_id} {combo.get('name')!r}: both slots and pieces (give one)")
        raw_slots = combo.get("slots") or (
            [[piece] for piece in combo["pieces"]] if isinstance(combo.get("pieces"), list) else [])
        if not raw_slots:
            raise ValueError(f"KEY_COMBOS {deck_id} {combo.get('name')!r}: no slot")
        for slot in raw_slots:
            members = (slot["members"] if isinstance(slot, dict) and set(slot) == {"members", "noPriority"}
                       and slot["noPriority"] is True else slot)
            if not (isinstance(members, list) and members and all(isinstance(member, str) for member in members)):
                raise ValueError(f"KEY_COMBOS {deck_id} {combo.get('name')!r}: slot {slot!r} is not a non-empty "
                                 "list of card names or {\"members\": [card names], \"noPriority\": true}")
        listed = [member for members in combo_slot_lists(combo) for member in members]
        repeated = sorted({member for member in listed if listed.count(member) > 1})
        if repeated:
            raise ValueError(f"KEY_COMBOS {deck_id} {combo.get('name')!r}: {repeated} listed in two slots")
        slots = []
        complete = True
        for raw, members in zip(raw_slots, combo_slot_lists(combo)):
            is_commander = commander_name in members
            present = [m for m in members if m != commander_name and m in deck_cards]
            no_priority = isinstance(raw, dict)
            if is_commander:
                slots.append({"members": present, "isCommander": True, "noPriority": no_priority})
            elif present:
                slots.append({"members": present, "isCommander": False, "noPriority": no_priority})
            else:
                complete = False
                break
        if not complete:
            continue
        pieces = combo.get("pieces") or [m for slot in combo_slot_lists(combo) for m in slot]
        lines.append({
            "name": combo["name"],
            "pieces": list(pieces),
            "slots": slots,
            "requiresCommander": combo.get("requiresCommander", False),
            "description": combo.get("description", ""),
        })
    return lines


# --- Helpers ---


def pct(count: int, total: int) -> float:
    """Percentage rounded to 1 decimal."""
    return round(count / total * 100, 1) if total > 0 else 0.0


def r1(val: float) -> float:
    """Round to 1 decimal."""
    return round(val, 1)


def check_type_lines(decklist: list[str], commander_name: str, metadata: dict) -> None:
    """Stop the export, naming the card, when the card data has an entry for a
    card of the deck or its commander that lacks a type line
    (mana_engine_lib.type_line_fault): the readers after this one would fail
    without a name, or read a card of no type. A card with no entry is left to
    them: the mana engine and the goldfish name it."""
    for name in gate_tags_lib.combo_line_cards(commander_name, decklist):
        if name in metadata and (fault := mana_engine_lib.type_line_fault(metadata[name])):
            raise ValueError(f"{name}: {fault}")


def compute_avg_cmc(decklist: list[str], metadata: dict) -> float:
    """Average CMC of non-land cards (a card is a land by the face it is on
    the battlefield as: battlefield_face)."""
    cmcs = []
    for name in decklist:
        meta = metadata.get(name, {})
        if "Land" not in battlefield_face(meta)[0]:
            cmc = meta.get("cmc", 0)
            if isinstance(cmc, (int, float)):
                cmcs.append(cmc)
    return statistics.mean(cmcs) if cmcs else 0.0


def mana_stats(data: list) -> dict:
    """Compute median/p25/p75/mean from a list of values."""
    if not data:
        return {"median": 0.0, "p25": 0.0, "p75": 0.0, "mean": 0.0}
    q = statistics.quantiles(data, n=4)
    return {
        "median": r1(statistics.median(data)),
        "p25": r1(q[0]),
        "p75": r1(q[2]),
        "mean": r1(statistics.mean(data)),
    }


def cumulative_pct(values: list, threshold: int, total: int) -> float:
    """Percentage of values <= threshold."""
    count = sum(1 for v in values if v <= threshold)
    return pct(count, total)


def median_or_null(values: list):
    """Median of a list, or None if empty."""
    if not values:
        return None
    return r1(statistics.median(values))


def median_turn_from_cumulative(by_turn: dict) -> int | None:
    """First turn where cumulative castable % >= 50."""
    for t in range(1, NUM_TURNS + 1):
        if by_turn.get(str(t), 0) >= 50.0:
            return t
    return None


def clamp(value: float, low: float = 0.0, high: float = 100.0) -> float:
    """Clamp numeric score into [low, high]."""
    return max(low, min(high, value))


def weighted_average(weighted_values: list[tuple[float, float]]) -> float:
    """Weighted average helper."""
    total_weight = sum(weight for _, weight in weighted_values)
    if total_weight <= 0:
        return 0.0
    return sum(value * weight for value, weight in weighted_values) / total_weight


def pct_to_score(value: float) -> float:
    """Normalize percentage-like values into score space."""
    return clamp(value)


def paid_mulligan_pct(mulligan_attempts: Counter, total: int) -> float:
    """Percentage of games that took any non-free mulligan."""
    return pct(sum(count for attempt, count in mulligan_attempts.items() if attempt >= 2), total)


def cards_seen_by_turn(turn: int) -> int:
    """Cards seen by the end of `turn`: the opening seven and one draw a turn
    from turn 1. The simulators model a four-player free-for-all Commander
    game, in which no player skips the draw step of their first turn (CR
    103.8c)."""
    return min(99, 7 + turn)


def hypergeom_at_least(deck_size: int, hits_in_deck: int, cards_seen: int,
                       hits_needed: int) -> float:
    """Probability of seeing at least hits_needed successes in cards_seen draws."""
    if hits_needed <= 0:
        return 1.0
    if hits_in_deck < hits_needed or cards_seen <= 0:
        return 0.0

    max_hits = min(hits_in_deck, cards_seen)
    total = math.comb(deck_size, cards_seen)
    success = 0
    for hits in range(hits_needed, max_hits + 1):
        miss_count = cards_seen - hits
        if deck_size - hits_in_deck < miss_count:
            continue
        success += math.comb(hits_in_deck, hits) * math.comb(deck_size - hits_in_deck, miss_count)
    return success / total if total else 0.0


def parse_generic_mana_cost(mana_cost: str, card: str = "") -> dict:
    """Parse WUBRG mana costs from Scryfall-style mana_cost strings.

    ``X`` counts the {X} symbols of the front face; ``total`` is the cost at
    X = 0 (x_spell_cost adds the X paid). The symbols are priced as the owner
    decided on 2026-11-30 (gate_tags_lib.MANA_SYMBOLS): a two-colour hybrid
    symbol ({G/W}) is one mana that either of its colours pays, listed under
    ``hybrid`` (present only when the cost holds one) as the set of its
    colours; a Phyrexian symbol ({B/P}) is paid with 2 life, so it costs no
    mana (the goldfish tracks no life). A generic hybrid, colourless hybrid,
    hybrid Phyrexian or snow symbol raises ValueError, naming ``card`` (the
    card or field whose cost this is) and the symbol.
    """
    result = {
        "generic": 0,
        "W": 0,
        "U": 0,
        "B": 0,
        "R": 0,
        "G": 0,
        "C": 0,
        "total": 0,
        "X": 0,
    }
    if not mana_cost:
        return result
    if "//" in mana_cost:
        mana_cost = mana_cost.split("//")[0].strip()

    refused = gate_tags_lib.refused_cost_error(mana_cost)
    if refused is not None:
        raise ValueError(f"{card or 'a cost'}: {refused}")
    for symbol in re.findall(r"\{([^}]+)\}", mana_cost):
        if symbol == "X":
            result["X"] += 1
        elif symbol.isdigit():
            result["generic"] += int(symbol)
        elif symbol in COLOR_SYMBOLS:
            result[symbol] += 1
        elif re.fullmatch(r"[WUBRG]/[WUBRG]", symbol):
            result.setdefault("hybrid", []).append(frozenset(symbol.split("/")))
        # A Phyrexian symbol ({B/P}) is paid with 2 life: no mana.
    result["total"] = (result["generic"] + sum(result[color] for color in COLOR_SYMBOLS)
                       + len(result.get("hybrid", ())))
    return result


def ordered_unique(cards: list[str]) -> list[str]:
    """Keep first-seen order while removing duplicates."""
    seen = set()
    ordered = []
    for card in cards:
        if card in seen:
            continue
        seen.add(card)
        ordered.append(card)
    return ordered


def text_matches(text: str, patterns: tuple[str, ...]) -> bool:
    """Regex convenience helper."""
    return any(re.search(pattern, text, re.IGNORECASE) for pattern in patterns)


def is_draw_card(meta: dict) -> bool:
    """Heuristic card-draw classifier based on Scryfall oracle text."""
    oracle = meta.get("oracle_text", "")
    return text_matches(oracle, DRAW_PATTERNS)


def is_threat_card(name: str, meta: dict) -> bool:
    """The goldfish's threat flag, read off the card's type, mana value and
    text (build_goldfish_profile adds the commander). The health score's
    threat count does not read it: it goes by role
    (gate_tags_lib.health_threat)."""
    type_line = meta.get("type_line", "")
    cmc = meta.get("cmc", 0) or 0
    oracle = meta.get("oracle_text", "")

    if any(marker in type_line for marker in THREAT_TYPE_MARKERS) and cmc >= 3:
        return True

    if any(marker in type_line for marker in ("Artifact", "Enchantment")) and cmc >= 4:
        return text_matches(oracle, THREAT_ORACLE_PATTERNS)

    return False


def classify_functional_cards(decklist: list[str], deck_data: dict, metadata: dict) -> dict:
    """The health score's threat, draw and interaction cards, each copy once
    per list. Threats and interaction go by the roles of the card's decklist
    entry (gate_tags_lib.health_threat, health_interaction; a name's first
    entry, as the goldfish reads it), so a name with no entry is neither; draw
    goes by the card's text. A card on the battlefield as a land
    (battlefield_face) is none of the three."""
    entries = {}
    for entry in deck_data.get("decklist", []) or []:
        entries.setdefault(entry.get("name"), entry)
    threats = []
    draw = []
    interaction = []

    for name in decklist:
        meta = metadata.get(name, {})
        face_type = battlefield_face(meta)[0]
        if not meta or "Land" in face_type:
            continue

        entry = entries.get(name, {})
        if gate_tags_lib.health_threat(entry, face_type):
            threats.append(name)
        if is_draw_card(meta):
            draw.append(name)
        if gate_tags_lib.health_interaction(entry):
            interaction.append(name)

    return {
        "threats": threats,
        "draw": draw,
        "interaction": interaction,
    }


def is_permanent_card(meta: dict) -> bool:
    """Return True for cards that remain on battlefield after resolution."""
    type_line = meta.get("type_line", "")
    return any(marker in type_line for marker in ("Land", "Artifact", "Creature", "Enchantment", "Planeswalker", "Battle"))


# The decklist roles (docs/role-taxonomy.md) whose instants and sorceries the
# goldfish holds back (owner-approved 2026-11-23): an answer to an opponent's
# card or spell, or a save for the pilot or their permanents against one, and the
# goldfish has no opponents' cards or spells.
GOLDFISH_HELD_ROLES = frozenset({"removal-spot", "removal-board", "counterspell", "protection"})


def goldfish_holds_back(primary_role: str | None, meta: dict) -> bool:
    """Whether the goldfish holds a card back as interaction (owner-approved
    2026-11-23): its primary role in the deck is one of GOLDFISH_HELD_ROLES
    and it is an instant or sorcery, with no permanent type on its type line
    (both faces', is_permanent_card). A permanent with one of those roles (a
    creature, an Aura, an Adventure creature, a card with a land face) is not
    held. Its secondary role and its text are not read; the commander is
    never held (build_goldfish_profile). A held card is never
    cast from the hand (goldfish_never_casts). Outside the cards a paid
    mulligan keeps, it is bottomed before the other spells; one the mulligan
    keeps (Muddle the Mixture, also a tutor) goes with the kept spells, the
    dearest first; from a seven with five or more playable lands a land goes
    first (goldfish_bottom_cards). An imprint that can exile it exiles it
    first, ranked with an alternative a combo line or a table slot keeps in
    the hand and no line names plainly (imprint_choice: the most colours,
    then the highest mana value, then the name latest in the alphabet; never a kept card or another
    reserved card); a cascade declines it."""
    return primary_role in GOLDFISH_HELD_ROLES and not is_permanent_card(meta)


def type_words(type_line: str) -> frozenset:
    """The words of one face's type line: supertypes, card types and subtypes."""
    return frozenset(re.findall(r"[\w'-]+", type_line))


def extract_land_subtypes(type_line: str) -> set[str]:
    """Basic land types on one face's type line."""
    return {word for word in type_words(type_line) if word in LAND_SUBTYPE_COLORS}


def battlefield_face(meta: dict) -> tuple[str, str]:
    """The type line and oracle text of the face a card is on the battlefield as.

    The metadata holds the front face's text and the joined type line
    ("A // B"). A modal DFC whose front is not a land but whose back is
    (``back_face``) is on the battlefield as its land face (played as a land,
    unless the goldfish keeps it in the hand as a combo-line or assembly
    piece: handOnlyPieces); any other card is its front face, so a transform
    card with a land back (Growing Rites of Itlimoc) is cast as its front.
    """
    front_type = meta.get("type_line", "").split(" // ")[0]
    back = meta.get("back_face")
    if back and "Land" not in front_type:
        return back["type_line"], back["oracle_text"]
    return front_type, meta.get("oracle_text", "")


def strip_reminder_text(text: str) -> str:
    return re.sub(r"\([^)]*\)", "", text)


# The subject of a quoted ability a card grants, matched in full (M1): the
# card itself receives it when it has the type named beside the subject
# ("Creatures you control have" on a creature, "All Slivers have" on a
# Sliver, "This Saga gains" on itself).
SELF_GRANT_SUBJECTS = {
    "creatures you control have": "Creature",
    "all slivers have": "Sliver",
    "sliver creatures you control have": "Sliver",
    "this saga gains": "",
}
# Subjects whose grant reaches only other permanents (a named floor): tokens,
# Treasures, a target, and lands (read as colours every land makes,
# ``landGrant``, read on the battlefield by land_grant).
OTHER_GRANT_SUBJECTS = (
    r"other [\w ]+ you control have",
    r"creature tokens you control have", r"treasures you control have",
    r"lands you control have", r".*\btarget land gains", r".*\btokens? with",
    r".*\btoken named [\w' ]+ with",  # Kwia Vigorbloom's Lotus
    r".*\. it has", r".*\bbecomes a treasure artifact with",
    r"enchanted permanent is a colorless land with",
)
# A line a card's mana is read from (M2): "add", "adds" or "produces".
MANA_WORDS = r"\b(?:adds?|produces?)\b"


def quoted_grants(text: str) -> list[tuple[str, str, str]]:
    """Each quoted ability with mana in a card's text, as (subject, ability,
    reading): "self" for a subject in SELF_GRANT_SUBJECTS, "other" for one in
    OTHER_GRANT_SUBJECTS, "unread" for any other subject."""
    out = []
    for line in strip_reminder_text(text).split("\n"):
        for subject, quoted in re.findall(r'([^"]*)"([^"]*)"', line):
            if not re.search(MANA_WORDS, quoted, re.I):
                continue
            subject = re.sub(r"^(?:[IVX]+, )*[IVX]+ — ", "", subject.strip()).strip().lower()
            reading = ("self" if subject in SELF_GRANT_SUBJECTS
                       else "other" if any(re.fullmatch(p, subject) for p in OTHER_GRANT_SUBJECTS)
                       else "unread")
            out.append((subject, quoted, reading))
    return out


def own_ability_lines(text: str, words: frozenset) -> list[str]:
    """A permanent's own ability lines: reminder and quoted text removed, and a
    quoted ability granted to a group the card belongs to added as a line of
    its own (M1). The subject must match a SELF_GRANT_SUBJECTS entry in full:
    "Other creatures you control have" grants nothing to the card itself."""
    lines = []
    for line in strip_reminder_text(text).split("\n"):
        for subject, quoted in re.findall(r'([^"]*)"([^"]*)"', line):
            subject = re.sub(r"^(?:[IVX]+, )*[IVX]+ — ", "", subject.strip()).strip().lower()
            word = SELF_GRANT_SUBJECTS.get(subject)
            if word is not None and (not word or word in words):
                lines.append(quoted)
        line = re.sub(r'"[^"]*"', '""', line).strip()
        if line:
            lines.append(line)
    return lines


MANA_SYMBOL = r"\{([WUBRGC])\}"
# Card types and supertypes: a changeling is every creature type, never these.
CARD_TYPE_WORDS = frozenset({"Artifact", "Basic", "Battle", "Creature", "Enchantment",
                             "Kindred", "Land", "Legendary", "Planeswalker", "Snow"})
# CR 205.3i, for "This land is every nonbasic land type" (Planar Nexus).
NONBASIC_LAND_TYPES = frozenset({"Cave", "Cloud", "Desert", "Gate", "Lair", "Locus", "Mine",
                                 "Planet", "Power-Plant", "Sphere", "Tower", "Town", "Urza's"})
# Sentences beside a mana ability that change nothing the goldfish counts.
MANA_RIDERS = (
    r"deals \d+ damage to you", r"^you gain \d+ life", r"^until end of turn, you don't lose",
    r"^if you spend this mana to cast", r"^when that mana is spent", r"^if any of that mana is spent",
    r"^when you do,", r"^choose a color\.$", r"^activate only during your turn",
    r"^activate only once each turn",
)
# Mana verdicts that credit nothing because the mana needs something the
# goldfish does not see (M2, M5, M9): named floors.
MANA_FLOORS = ("condition floor", "graveyard floor", "chosen type floor")


def mana_condition(text: str):
    """A condition the goldfish evaluates on its own battlefield (M5); None
    when it needs anything else (graveyard, hand, opponents, a counter put by
    another card): that ability then counts at its unconditional floor;
    "unread" for wording no rule covers, which the fleet guard rejects."""
    lower = text.lower().strip().rstrip(".")
    types = re.fullmatch(r"you control an? (\w+)(?: or an? (\w+))?", lower)
    if types and all(t is None or t.capitalize() in LAND_SUBTYPE_COLORS for t in types.groups()):
        return ("anyType", frozenset(t.capitalize() for t in types.groups() if t))
    if lower == "you control an artifact":
        return ("atLeast", "Artifact", 1)
    if lower == "you control a basic land":
        return ("atLeast", "Basic", 1)
    if lower.startswith("this land entered this turn or if "):      # Gathering Place
        other = mana_condition(lower.removeprefix("this land entered this turn or if "))
        return ("enteredOr", other) if isinstance(other, tuple) else other
    count = re.fullmatch(r"you control (\w+) or more (artifacts|lands)", lower)
    if count and count.group(1) in COUNT_WORDS:
        return ("atLeast", count.group(2)[:-1].capitalize(), COUNT_WORDS[count.group(1)])
    tron = re.fullmatch(r"you control an urza's ([\w-]+) and an urza's ([\w-]+)", lower)
    if tron:
        return ("landTypes", frozenset(t.title() for t in tron.groups()))
    if lower == "a card is exiled with this land":
        return ("imprinted",)  # read as the land enters (imprint_from_hand)
    if any(phrase in lower for phrase in ("opponent", "graveyard", "luck counter")):
        return None
    return "unread"


def parse_mana_cost(cost: str, name: str) -> tuple[str, int]:
    """(kind, mana paid) of an activated or loyalty cost (M3).

    kind: "free" ({T}, mana, life, a plus or zero loyalty cost), "once" (the
    cost names the permanent itself: "Sacrifice this artifact", "Sacrifice
    Lotus Petal"), "minus" (a minus loyalty cost), "tapArtifact" ("Tap an
    untapped artifact you control": board_term_atoms counts the artifacts
    that lose nothing by it), "resource" (anything else: another permanent,
    "a" or "an" permanent of a type even when the card is of that type, since
    a pilot feeds Krark-Clan Ironworks, Skirk Prospector or Ashnod's Altar
    with other permanents; a card from hand or graveyard; exert), "unread"
    (wording no rule covers, and removing counters from the permanent: what
    the counters allow is not read).
    """
    cost = cost.strip()
    if re.fullmatch(r"\+?\d+", cost):
        return "free", 0
    if re.fullmatch(r"[−-]\d+", cost):
        return "minus", 0
    kind, mana = "free", 0
    short_name = name.split(" // ")[0].split(",")[0].lower()
    for part in (part.strip() for part in cost.split(",")):
        low = part.lower()
        if re.fullmatch(r"(\{[^}]+\})+", part):
            mana += sum(int(sym) if sym.isdigit() else 1
                        for sym in re.findall(r"\{([^}]+)\}", part) if sym not in ("T", "X"))
        elif re.fullmatch(r"pay \d+ life", low):
            continue
        elif low.startswith("sacrifice this ") or low == f"sacrifice {short_name}":
            kind = "once"
        elif low == "tap an untapped artifact you control":
            kind = "tapArtifact"
        elif low.startswith("remove ") and "counter" in low:
            return "unread", mana
        elif low.startswith(("sacrifice ", "tap ", "exert ", "exile ", "discard ", "remove ")):
            return "resource", mana
        else:
            return "unread", mana
    return kind, mana


def parse_mana_effect(effect: str, own_colors: frozenset, power: int,
                      commander_colors: list[str]) -> dict:
    """The mana one ability's effect makes (M1-M5).

    ``atoms``: one per mana, at the floor with the card alone on the
    battlefield; ``board``: a term the goldfish evaluates each turn on its own
    battlefield; ``gate``: an "Activate only if" condition it evaluates;
    ``restricted``: "Spend this mana only ..." (read in full here; what it
    pays for: one_kind_mana); ``imprint``: the mana an imprinted card gives
    (atoms "instead", or "colors" of the exiled card); ``oneColour``: all of the
    ability's mana is one colour chosen as it is made ("three mana of any one
    color", "Choose a color. Add ... of that color"); ``verdict``: how the
    ability was read ("unread" when no rule covers a sentence). A condition
    inside the ability ("If you control a Dragon, add ...") is read as a gate
    when the goldfish sees it, a floor when it needs anything else, and
    "unread" otherwise.
    """
    cmd = frozenset(commander_colors)
    out = {"atoms": [], "board": None, "gate": None, "restricted": False,
           "imprint": None, "oneColour": False, "verdict": "credited"}
    sentences = [s for s in re.split(r"(?<=\.)\s+", effect.strip()) if s]
    main = next(s for s in sentences if re.search(r"\badds?\b", s, re.I))
    out["oneColour"] = bool(re.search(r"mana of any one color|^choose a color\.$", effect.strip(), re.I)
                            or any(s.lower() == "choose a color." for s in sentences))
    for sentence in sentences:
        lower = sentence.lower()
        if sentence is main or any(re.search(rider, lower) for rider in MANA_RIDERS):
            continue
        conditional = re.fullmatch(r"if (.*?), (?:instead )?add (.*?)(?: instead)?\.", sentence, re.I)
        if lower.startswith("spend this mana only"):
            out["restricted"] = True
        elif lower.startswith("activate only if"):
            out["gate"] = mana_condition(lower[len("activate only if "):])
            if out["gate"] is None:
                out["verdict"] = "condition floor"
        elif conditional:
            # "If <condition>, add <more> instead": evaluated when the goldfish
            # sees the condition (Tron, an imprinted card), else the
            # unconditional floor.
            gate = mana_condition(conditional.group(1))
            if gate == "unread":
                out["verdict"] = "unread"
            elif gate is not None:
                alt = parse_mana_effect("Add " + conditional.group(2) + ".", own_colors, power,
                                        commander_colors)
                if gate == ("imprinted",):
                    out["imprint"] = tuple(alt["atoms"])
                else:
                    out["board"] = ("gate", gate, tuple(alt["atoms"]))
        else:
            out["verdict"] = "unread"
    before, _, after = re.split(r"\b(adds?)\b", main, maxsplit=1, flags=re.I)
    after = after.strip().rstrip(".")
    low = after.lower()
    symbols = re.findall(MANA_SYMBOL, after)
    each = re.fullmatch(r"(\{[wubrgc]\}) for each ([\w' ]+?)(?: you control| on the battlefield)?", low)
    lead = before.strip().rstrip(",").strip().lower()
    if lead and lead != "for each color among permanents you control":
        # A condition inside the ability: "If you control a Dragon, add ...".
        condition = re.fullmatch(r"if (.*)", lead)
        gate = mana_condition(condition.group(1)) if condition else "unread"
        if gate == "unread":
            out["verdict"] = "unread"
            return out
        if gate is None:
            out["verdict"] = "condition floor"
            return out
        out["gate"] = gate
    if lead == "for each color among permanents you control":
        out["atoms"] = [frozenset({color}) for color in "WUBRG" if color in own_colors]
        out["board"] = ("vivid",)
    elif re.fullmatch(r"(an additional )?(\{[WUBRGC]\})+", after):
        out["atoms"] = [frozenset({symbol}) for symbol in symbols]
    elif re.fullmatch(r"(\{[WUBRGC]\})+(, (\{[WUBRGC]\})+)*,? or (\{[WUBRGC]\})+", after):
        size = max(len(re.findall(MANA_SYMBOL, group))
                   for group in re.split(r",? or |, ", after))
        out["atoms"] = [frozenset(symbols)] * size
    elif re.fullmatch(r"(\w+) mana in any combination of (colors|(\{[wubrgc]\})+(, (\{[wubrgc]\})+)*,? "
                      r"and/or (\{[wubrgc]\})+)", low) and low.split()[0] in COUNT_WORDS:
        # "of colors": each mana any colour (the commander's colours, as for
        # "one mana of any color"); else the colours named. The amount from
        # the count-word table (Cascading Cataracts' five).
        out["atoms"] = [frozenset(symbols) or cmd] * COUNT_WORDS[low.split()[0]]
    elif re.fullmatch(r"(two|three) mana of any one color", low):
        out["atoms"] = [cmd] * COUNT_WORDS[low.split()[0]]
    elif low.startswith("one mana of any color among legendary"):
        if "graveyard" in low:
            out["verdict"] = "graveyard floor"
        else:
            kinds = ("Creature", "Planeswalker") if "creatures and planeswalkers" in low else ()
            out["board"] = ("legendColors", kinds)
    elif low == "one mana of any of the exiled card's colors":
        out["imprint"] = "colors"
    elif low == "one mana of any type that a land you control could produce":
        # Reflecting Pool: the colours the other lands on the battlefield
        # could make, read each turn; nothing with no other land.
        out["board"] = ("landColors",)
    elif low in ("one mana of any color", "one mana of any color in your commander's color identity",
                 "one mana of any color that a land an opponent controls could produce"):
        # Colours of opponents' lands (Exotic Orchard, Fellwar Stone) count as
        # the commander's colours: opponents are not modelled (judgement).
        out["atoms"] = [cmd]
    elif re.fullmatch(r"x mana (of any one color|in any combination of .*), where x is .*'s power"
                      r"|an amount of \{[wubrgc]\} equal to .*'s power", low):
        # Variable amount: what the card alone guarantees, its printed power.
        out["atoms"] = [frozenset(symbols) or cmd] * power
        out["verdict"] = "printed power"
    elif re.fullmatch(r"x mana of any one color, where x is the number of elves on the battlefield", low):
        out["board"] = ("count", ("type", "Elf"), cmd)
    elif low == "an amount of mana of that color equal to your devotion to that color":
        out["board"] = ("count", ("devotion",), cmd)
    elif low == ("an amount of mana of that color equal to the number of creatures you control "
                 "of the chosen type"):
        out["verdict"] = "chosen type floor"
    elif each:
        noun = each.group(2)
        word = {"elf": "Elf", "creature": "Creature", "swamp": "Swamp", "urza's land": "Urza's"}.get(
            noun if noun == "urza's land" else noun.rstrip("s").replace("elve", "elf"))
        if "graveyard" in noun:
            out["verdict"] = "graveyard floor"
        elif word is None:
            out["verdict"] = "unread"
        else:
            out["board"] = ("count", ("type", word), frozenset(symbols))
    else:
        out["verdict"] = "unread"
    return out


# Triggered mana whose event the goldfish does not model (named floors),
# matched in full: a sacrifice it feeds with other permanents (Crime
# Novelist), a land the goldfish never exiles to it (Extraplanar Lens). Any
# other wording (Rose, Cutthroat Raider's Junk) is not read.
TRIGGER_FLOORS = (
    r"whenever you sacrifice an artifact, put a \+1/\+1 counter on this creature and add \{[wubrg]\}\.",
    r"whenever a land with the same name as the exiled card is tapped for mana, its controller adds "
    r"one mana of any type that land produced\.",
)
# Landfall mana (owner-approved 2026-12-09), matched in full: one mana of any
# colour per land of ours that enters (Lotus Cobra); Nissa, Resurgent
# Animist's second sentence follows it, not credited. Any other landfall
# trigger is not read.
LANDFALL_MANA = (r"whenever a land you control enters, add one mana of any color\."
                 r"(?: then if this is the second time this ability has resolved this turn, reveal cards from the "
                 r"top of your library until you reveal an elf or elemental card\. put that card into your hand "
                 r"and the rest on the bottom of your library in a random order\.)?")
# Landfall mana for a land of one basic type (owner-approved 2026-12-15,
# scorched-orbit swap round 4), matched in full: one mana of one colour when
# the land of ours that enters has that type (Koth, the Geomancer: "If that
# land is a Mountain, add {R}."), with Koth's damage before it, not credited.
LANDFALL_TYPE_MANA = (r"whenever a land you control enters, (?:[\w,' ]+ deals 1 damage to each opponent\. )?"
                      r"if that land is an? (plains|island|swamp|mountain|forest), add \{([wubrg])\}\.")
# A card that gives up one of its controller's lands as part of what it does
# (Roiling Regrowth, Mox Diamond's discard): no rule reads what that costs
# the goldfish, except the readings below (owner-approved 2026-12-09).
GIVES_UP_LAND = (r"\b(?:sacrifice|sacrifices|discard|discards|return|returns) "
                 r"(?:an?|one|two|three|four|five|six|seven|x|another|any number of|up to \w+)? ?"
                 r"(?:untapped |tapped |basic |nonbasic |snow )*"
                 r"(?:lands?|land cards?|plains|islands?|swamps?|mountains?|forests?)\b")


def gives_up_land(text: str) -> bool:
    """Whether a card gives up one of its lands as part of what it does
    (GIVES_UP_LAND): in its spell text, a cost, a replacement as it enters or
    its own abilities, not in a separate "Whenever" or "At the beginning"
    trigger (Sutina, Speaker of the Tajuru's return on attack)."""
    return any(re.search(GIVES_UP_LAND, line, re.I)
               for line in strip_reminder_text(text).split("\n")
               if not re.match(r"(Whenever|At the beginning) ", line.strip()))


# Owner-approved 2026-12-09. A land-ramp spell whose additional cost is this
# line, and which gives up no other land (Harrow), gives up one land of ours
# as it is cast (``givesUp``). A spell that puts no more lands onto the
# battlefield than it gives up (``landSwap``) is never cast: that cost before
# a one-land search (Crop Rotation), or Scapeshift's text, matched in full.
ADDITIONAL_LAND_COST = "As an additional cost to cast this spell, sacrifice a land."
LAND_SWAP_TEXTS = (
    r"Sacrifice any number of lands\. Search your library for up to that many land cards, put them onto the "
    r"battlefield tapped, then shuffle\.",
)


def land_cost_ramp(text: str, found: dict) -> dict | str:
    """A land search behind a land given up (parse_land_ramp_profile): the
    search with ``givesUp`` (Harrow), "land swap" (Crop Rotation), or "gives
    up a land" for any other wording: another cost or sacrifice, or a land
    put into the hand."""
    lines = strip_reminder_text(text).split("\n")
    rest = [line for line in lines if line != ADDITIONAL_LAND_COST]
    if len(rest) != len(lines) - 1 or gives_up_land("\n".join(rest)) or found["toHand"]:
        return "gives up a land"
    return dict(found, givesUp=1) if found["count"] > 1 else "land swap"


# A permanent that changes the land types of lands: granting types (Prismatic
# Omen, Dryad of the Ilysian Grove; Urborg's "Each land is a Swamp" on a land
# is read, eachLandIs) or setting them ("Nonbasic lands are Islands").
LAND_TYPE_CHANGE = (r"\b(?:each land|lands you control|all lands|nonbasic lands|lands)\b[^.\"]*\b(?:is|are)\b"
                    r"[^.\"]*\b(?:land types?|the chosen type|plains|islands?|swamps?|mountains?|forests?)\b")


def mana_trigger(line: str):
    """A triggered "add" ability the goldfish evaluates (M2): an on-cast term,
    landfall mana ("landfall": LANDFALL_MANA, any land; LANDFALL_TYPE_MANA,
    with the land type and colour), a board term, lasting mana
    ("lasting": a first-main-phase trigger, at its floor) or an Aura's extra
    mana ("enchantedLand": the land type it enchants); None for a named floor
    (TRIGGER_FLOORS); "unread" for any other trigger (any other landfall "add"
    included)."""
    lower = line.lower()
    cast = re.match(r"whenever you cast a spell, add \{([wubrgc])\}\.", lower)
    if cast:
        return ("onCast", frozenset({cast.group(1).upper()}))
    if re.fullmatch(LANDFALL_MANA, lower):
        return ("landfall", None, None)
    typed = re.fullmatch(LANDFALL_TYPE_MANA, lower)
    if typed:
        return ("landfall", typed.group(1).capitalize(), frozenset({typed.group(2).upper()}))
    tapped = re.fullmatch(r"whenever you tap an? (swamp|creature|permanent) for (mana|\{c\}), "
                          r"add an additional \{([wubrgc])\}\.", lower)
    if tapped:
        source = {"swamp": "swampsTapped", "creature": "creatureSources",
                  "permanent": "colorlessSources"}[tapped.group(1)]
        return ("extra", source, frozenset({tapped.group(3).upper()}), 0)
    counters = re.fullmatch(r"at the beginning of your first main phase, put a \+1/\+1 counter on [^,]+, "
                            r"then add an amount of \{([wubrgc])\} equal to the number of counters on "
                            r"(?:her|him|it)\.", lower)
    if counters:
        # Jadzia Dax, Living Legacy: what the card alone guarantees (M5), one
        # mana a turn; the counters that make it more are not tracked.
        return ("lasting", frozenset({counters.group(1).upper()}))
    enchanted = re.fullmatch(r"whenever enchanted (plains|island|swamp|mountain|forest) is tapped for mana, "
                             r"its controller adds an additional one mana of the chosen color\.", lower)
    if enchanted:
        # Utopia Sprawl: card_mana_model gates it on that land type.
        return ("enchantedLand", enchanted.group(1).capitalize())
    if any(re.fullmatch(pattern, lower) for pattern in TRIGGER_FLOORS):
        return None
    return "unread"


def parse_land_search(text: str) -> dict | None:
    """Lands a "search your library for ... land" effect moves (M8), or None.

    count: lands put onto the battlefield; toHand: lands put into the hand;
    perType: one land of each named type ("a Forest card and a Plains card");
    sharedType: the lands share a basic land type. A put that depends on
    opponents ("If an opponent controls more lands than you") counts as its
    other branch. The whole clause up to its first comma is read: "unread"
    for a land search whose count or filter no rule places ("up to X",
    "four", "that many", "a snow land card", a qualification after "card":
    "with different names", "that each have a basic land type", "of each
    basic land type"). "a basic land card or Planet card" (Genesis Device)
    is read as a basic land search (owner-approved 2026-12-09: no deck has a
    Planet).
    """
    lower = text.lower()
    found = re.search(r"search your library for (up to )?(a|an|one|two|three) "
                      r"((?:basic )?[\w,' ]*?)cards?\b", lower)
    if not found:
        clause = re.search(r"search your library for ([^.]*?)\bcards?\b", lower)
        if clause and re.search(r"\b(?:lands?|plains|islands?|swamps?|mountains?|forests?)\b", clause.group(1)):
            return "unread"
        return None
    count = COUNT_WORDS[found.group(2)]
    kinds = found.group(3).strip()
    if not set(re.findall(r"[a-z']+", kinds)) <= {"basic", "land", "plains", "island", "swamp", "mountain",
                                                   "forest", "or", "and"}:
        if re.search(r"\b(?:lands?|plains|islands?|swamps?|mountains?|forests?)\b", kinds):
            return "unread"
        return None
    # The rest of the clause after "card": nothing, a shared land type, a
    # second named type ("a Forest card and a Plains card"; Yasharn's "a
    # basic Forest card and a basic Plains card"), or the verb that follows.
    tail = re.match(r"[^,.;\n]*", lower[found.end():]).group(0).strip()
    second = re.fullmatch(r"and an? (?:basic )?(\w+) card", tail)
    per_type = []
    if second:
        first = kinds.replace("basic", "").strip().capitalize()
        if first not in LAND_SUBTYPE_COLORS or second.group(1).capitalize() not in LAND_SUBTYPE_COLORS:
            return "unread"
        per_type = [first, second.group(1).capitalize()]
        count = len(per_type)
    allowed = {t for t in LAND_SUBTYPE_COLORS if t.lower() in kinds} | set(per_type)
    if not allowed and "land" not in kinds:
        return None  # not a land search (Ringsight's "a card that shares a color")
    planet = tail == "or planet card" and kinds == "basic land"
    if (not second and tail and tail != "that share a land type" and not planet
            and not re.match(r"and (?:put|reveal)\b", tail)):
        return "unread"
    if not second and re.match(r",? (?:and )?an? \w+ card", lower[found.end():]):
        return "unread"  # a list of cards, one clause each (Shard Convergence)
    # A condition before the land search in its sentence: one that reads
    # opponents is a floor (None), any other is not read.
    lead = re.split(r"[.:\n]", lower[:found.start()])[-1]
    if re.search(r"\bif\b", lead):
        return None if "opponent" in lead else "unread"
    after = lower[found.end():]
    # Each destination the text names is read, or the search is refused:
    # a split between the battlefield and the hand only in these words, and
    # no later "instead" (Embermouth Sentinel) unless it depends on opponents
    # (the floor above).
    split = re.search(r"put (one|two) (?:of them )?onto the battlefield tapped and the (other|rest) into your hand",
                      after)
    opponents = "if an opponent controls more lands than you" in after
    if split:
        # Cultivate, Nissa's Pilgrimage, Viewpoint Synchronization.
        on_battlefield = COUNT_WORDS[split.group(1)]
        to_hand = 1 if split.group(2) == "other" else count - on_battlefield
    elif re.search(r"\binstead\b", after) and not opponents:
        return "unread"
    elif "onto the battlefield" in after and "into your hand" in after and not opponents:
        return "unread"
    elif opponents or re.search(r"put (them|it|that card) into your hand", after):
        on_battlefield, to_hand = 0, count
    elif "onto the battlefield" in after:
        on_battlefield, to_hand = count, 0
    else:
        return None
    return {
        "count": on_battlefield,
        "toHand": to_hand,
        "basicOnly": "basic" in kinds,
        "allowedSubtypes": allowed,
        "perType": per_type,
        "sharedType": "share a land type" in after,
        "entersTapped": "onto the battlefield tapped" in after,
    }


def parse_land_entry(text: str) -> tuple | str:
    """How a land enters (M6, M7), as a rule land_enters_tapped evaluates on
    the battlefield (and the hand) as the land is played; "unread" for wording
    no rule covers.

    Opponents follow the vanilla four-player model of the per-deck mana
    simulations: "unless you have two or more opponents" is always met, and
    "unless your opponents control eight or more lands" is read as they read
    it (mana_engine_lib.OPPONENTS_CONTROL_EIGHT_LANDS): met from your fourth
    land drop (DEC-688 / DEC-929).
    """
    lower = strip_reminder_text(text).lower()
    if "you may pay 2 life" in lower or "you may pay 3 life" in lower:
        return ("untapped",)
    # A fetch land's own text about the land it puts onto the battlefield
    # (landCrack) is not about how the fetch land enters.
    lower = re.sub(r"search your library.*", "", lower, flags=re.S)
    reveal =re.search(r"you may reveal an? (\w+) or (\w+) card from your hand\. if you don't, "
                       r"this land enters tapped", lower)
    if reveal:
        return ("reveal", frozenset(t.capitalize() for t in reveal.groups()))
    unless = re.search(r"enters tapped unless (.*?)\.", lower)
    if unless:
        condition = unless.group(1)
        types = re.fullmatch(r"you control an? (\w+)(?: or an? (\w+))?", condition)
        other = re.fullmatch(r"you control (two|three) or (fewer|more) other lands", condition)
        basics = re.fullmatch(r"you control (a|two) (?:or more )?basic lands?", condition)
        typed = re.fullmatch(r"you control three or more other (islands|swamps)", condition)
        if condition == "you have two or more opponents":
            return ("untapped",)
        if condition == "your opponents control eight or more lands":
            return ("otherLandsAtLeast", mana_engine_lib.OPPONENTS_CONTROL_EIGHT_LANDS.count)
        if types and all(t is None or t.capitalize() in LAND_SUBTYPE_COLORS for t in types.groups()):
            return ("anyType", frozenset(t.capitalize() for t in types.groups() if t))
        if condition == "you control a legendary creature":
            return ("legendaryCreature",)
        if other:
            return ("otherLandsAtMost" if other.group(2) == "fewer" else "otherLandsAtLeast",
                    COUNT_WORDS[other.group(1)])
        if basics:
            return ("basicsAtLeast", COUNT_WORDS[basics.group(1)])
        if typed:
            return ("otherTypeAtLeast", typed.group(1)[:-1].capitalize(), 3)
        return "unread"
    if "if you control two or more other lands, this land enters tapped" in lower:
        return ("otherLandsAtMost", 1)
    if "enters tapped" in lower:
        return ("tapped",)
    return ("untapped",)


def card_mana_model(name: str, meta: dict, commander_colors: list[str]) -> dict:
    """The mana a permanent gives the goldfish (owner-approved 2026-11-19).

    A permanent gives the mana its own text gives a pilot on a normal turn,
    using only itself and what the goldfish has on its own battlefield; mana
    that needs anything else is not credited (a named floor):
    M1 the face on the battlefield, without reminder or quoted text; basic
       land types make their colour (Urborg is itself a Swamp); an ability a
       card grants counts for itself when it is one of the permanents granted
       (the grant's subject matched in full, SELF_GRANT_SUBJECTS); a grant to
       lands is read as colours every land can make (``landGrant``).
    M2 activated and plus or zero loyalty abilities make mana ("add", "adds",
       "produces"); a triggered "add" counts only where the goldfish evaluates
       it (mana_trigger).
    M3 free costs: {T}, life, a plus or zero loyalty cost; mana in the cost
       nets produced minus paid; a cost that names the permanent itself
       ("Sacrifice this artifact") or a permanent that does not untap gives
       the mana once, held until a turn spends it ("{N}: Untap this" re-arms
       it, ``onceRearm``); tapping an untapped artifact counts the artifacts
       that lose nothing by it (Urza); any other resource gives nothing;
       removing the permanent's own counters is not read.
    M4 a permanent taps once: its best single ability; at one mana, the union
       of the colours of the abilities it could use instead.
    M5 conditions on its own battlefield are evaluated each turn
       (``manaBoard``); other conditions count at the floor; restricted mana
       is read in full (what it pays for: one_kind_mana); variable amounts
       count what the card alone guarantees.
       An imprint from the hand is made as the card enters (``imprint``).
    M6 land faces, fetch lands (cracked for a land of the library as they
       are played, ``landCrack``; a land its own entering trigger sacrifices
       for one, ``onEntry``), entry rules, lands given up as it enters
       (``landEntryCost``).
    M7 a creature whose mana ability uses {T}, or a permanent that enters
       tapped, makes mana from the next turn.
    M10 an ability that takes a mana and makes other mana (a filter land, a
       Signet, Three Tree Mascot; owner-approved 2026-12-31) is read as the
       mana engine's Conversion (``manaConverts``) where the turn nets a
       mana by it, or it has no {T}: board_mana credits it while another
       permanent's mana pays. One that taps the permanent to turn one mana
       into one (Opal Palace) nets nothing and is not credited (a floor).

    Returns ``manaAtoms`` (one mana a turn per atom, the floor with the card
    alone), ``manaConverts``, ``manaOnce`` (one-shot atoms) and ``onceLeaves``
    (spending them sacrifices it), ``manaBoard`` (terms evaluated each turn),
    ``manaOnCast``
    (atoms per spell cast while it is out), ``manaLandfall`` ((land type or
    None, atom) per land of ours that enters while it is out: None for any
    land), ``neverPlayed`` (a land the
    goldfish never plays), ``manaSourceDelay`` (0 this turn,
    1 from the next, None when it gives nothing), ``manaTapsSelf`` (an
    ability it is tapped for mana by has {T}: a creature then does not
    attack), ``manaOneColour`` (all of one activation's mana is one colour),
    ``manaTurns`` (a Saga's turns of mana), ``imprint``, the land fields and
    ``verdicts``: each mana line with how it was read; build_goldfish_profile
    refuses a card with an "unread" verdict.
    """
    type_line, text = battlefield_face(meta)
    words = type_words(type_line)
    is_land = "Land" in words
    model = {"isLand": is_land, "manaAtoms": [], "manaConverts": None, "manaOnce": [], "onceLeaves": False,
             "onceRearm": None, "manaOneColour": False,
             "manaBoard": [], "manaOnCast": [], "manaLandfall": [], "manaSourceDelay": None,
             "manaTapsSelf": False,
             "manaTurns": None, "imprint": None, "landEntry": None, "landEntryCost": None,
             "landFaces": None, "landFetch": None, "landCrack": None, "landTypes": frozenset(),
             "eachLandIs": None, "landGrant": None, "landOutputs": [], "entersTapped": False,
             "enchantsLandType": None, "neverPlayed": False, "verdicts": []}
    if not is_land and not ({"Artifact", "Creature", "Enchantment", "Planeswalker"} & words):
        return model  # an instant or sorcery: not a permanent's mana (floor)
    try:
        power = max(0, int(meta.get("power") or 0))
    except ValueError:
        power = 0
    # A land face is colourless; Dryad Arbor, a land creature, has its colour.
    own_colors = (frozenset(meta.get("colors") or []) if not is_land or "Creature" in words
                  else frozenset())
    stripped = strip_reminder_text(text)
    for subject, quoted, reading in quoted_grants(text):
        if reading == "unread":
            model["verdicts"].append((f'{subject} "{quoted}"', "unread"))
        elif reading == "other" or SELF_GRANT_SUBJECTS[subject] not in words | {""}:
            if subject == "lands you control have":
                # A grant to every land (Chromatic Lantern): its colours, read
                # only for exactly "{T}: Add" one mana with nothing else in
                # the grant or after it (Resonating Lute's two restricted mana
                # is not read).
                cost, _, effect = quoted.partition(":")
                read = parse_mana_effect(effect, own_colors, power, commander_colors)
                whole = re.search(rf'^Lands you control have "{re.escape(quoted)}"\.?$', stripped, re.M)
                plain = (cost.strip() == "{T}" and len(read["atoms"]) == 1 and whole is not None
                         and read["verdict"] == "credited" and not read["restricted"]
                         and read["gate"] is None and read["board"] is None)
                model["landGrant"] = frozenset(read["atoms"][0]) if plain else None
                model["verdicts"].append((quoted, "land grant" if plain else "unread"))
            else:
                model["verdicts"].append((quoted, "grant floor"))
    lines = own_ability_lines(text, words)
    lasting, once = [], []
    # Mana from a first-main-phase trigger (mana_trigger "lasting"): beside
    # the one ability M4 picks, not one of its alternatives.
    trigger_lasting = []
    level = False
    for line in lines:
        if re.fullmatch(r"(\{[^}]+\})+: Level \d+|LEVEL \d+(-\d+|\+)?", line):
            level = True  # the abilities below belong to a level not gained
            continue
        if not re.search(MANA_WORDS, line, re.I):
            continue
        if level:
            model["verdicts"].append((line, "unread"))
            continue
        if line.startswith("Max speed — "):
            model["verdicts"].append((line, "condition floor"))  # speed counts opponents' life
            continue
        if line.startswith("Exhaust — "):
            model["verdicts"].append((line, "unread"))  # once a game: no rule reads it
            continue
        body = re.sub(r"^(?!(?:[IVX]+, )*[IVX]+ —)[A-Z][\w' ]* — ", "", line)
        if re.match(r"(When|Whenever|At) ", body):
            term = mana_trigger(body)
            if term is None or term == "unread":
                model["verdicts"].append((line, "trigger floor" if term is None else "unread"))
            elif term[0] == "onCast":
                model["manaOnCast"].append(term[1])
                model["verdicts"].append((line, "on cast"))
            elif term[0] == "landfall":
                # One mana of a commander colour for each land of ours that
                # enters while it is out, or (Koth) of its one colour for each
                # that has its land type (landfall_mana): (type or None,
                # atom).
                model["manaLandfall"].append(
                    (term[1], frozenset(commander_colors) if term[2] is None else term[2]))
                model["verdicts"].append((line, "landfall"))
            elif term[0] == "lasting":
                trigger_lasting.append(term[1])
                model["verdicts"].append((line, "counter floor"))
            elif term[0] == "enchantedLand":
                # One mana of a commander colour (chosen as it enters) while a
                # land of the enchanted type is out: the goldfish does not
                # track what an Aura enchants, nor whether that land is tapped.
                # A mana source (is_mana_source), not cast with no such land
                # out (simulate_goldfish_game).
                model["manaBoard"].append(("gate", ("anyType", frozenset({term[1]})),
                                           (frozenset(commander_colors),)))
                model["enchantsLandType"] = term[1]
                model["verdicts"].append((line, "gated"))
            else:
                if "earthbend" in stripped.lower():
                    term = term[:3] + (1,)  # its earthbent land is a creature tapped for mana
                model["manaBoard"].append(term)
                model["verdicts"].append((line, "board extra"))
            continue
        cost, sep, effect = body.partition(":")
        if not sep or not re.search(r"\badds?\b", effect, re.I):
            model["verdicts"].append((line, "unread"))
            continue
        if is_land:
            # What the ability's effect makes, before its cost is netted and
            # whatever the cost or condition (Reflecting Pool reads it,
            # land_could_produce): a fixed output, or a board term evaluated
            # on the battlefield (Cabal Coffers' Swamps).
            printed = parse_mana_effect(effect, own_colors, power, commander_colors)
            if printed["verdict"] != "unread" and printed["board"] is not None:
                model["landOutputs"].append(("board", printed["board"]))
            elif printed["verdict"] != "unread" and printed["atoms"]:
                model["landOutputs"].append(("fixed", frozenset().union(*printed["atoms"])))
        kind, paid = parse_mana_cost(cost, name)
        if kind not in ("free", "once", "tapArtifact"):
            model["verdicts"].append((line, {"resource": "needs another resource",
                                             "minus": "minus loyalty"}.get(kind, kind)))
            continue
        read = parse_mana_effect(effect, own_colors, power, commander_colors)
        if "unread" in (read["verdict"], read["gate"]):
            model["verdicts"].append((line, "unread"))
            continue
        if read["verdict"] in MANA_FLOORS:
            model["verdicts"].append((line, read["verdict"]))
            continue
        # Whatever this ability credits below, using it taps the permanent
        # when its cost has {T} (a count or gated creature included).
        taps = "{T}" in cost
        net = len(read["atoms"]) - paid
        colours = frozenset().union(*read["atoms"]) if read["atoms"] else frozenset()
        if kind == "tapArtifact":
            # Each untapped artifact that loses nothing by it (no mana of its
            # own, not a creature) pays it; a token artifact it makes as it
            # enters is one (Urza's Construct).
            own = 1 if re.search(r"When \w+ enters, create [^.]*artifact[^.]*token", stripped) else 0
            model["manaBoard"].append(("count", ("idleArtifacts", own), colours, 0, None))
            model["verdicts"].append((line, "board"))
            continue
        if read["imprint"] is not None:
            model["imprint"] = {"atoms": None if read["imprint"] == "colors" else read["imprint"]}
            model["verdicts"].append((line, "imprint"))
            model["manaTapsSelf"] |= taps
            if read["imprint"] == "colors":
                continue
        board = read["board"]
        if board is not None and board[0] == "count":
            model["manaBoard"].append(("count", board[1], board[2], paid, read["gate"]))
            model["verdicts"].append((line, "board"))
            model["manaTapsSelf"] |= taps
            model["manaOneColour"] |= read["oneColour"]
            continue
        if board is not None:
            model["manaBoard"].append(board)
            model["manaTapsSelf"] |= taps
        if read["gate"] is not None:
            if net > 0:
                model["manaBoard"].append(("gate", read["gate"], tuple([colours] * net)))
                model["manaTapsSelf"] |= taps
            model["verdicts"].append((line, "gated" if net > 0 else "filter"))
            continue
        if paid and board is None and (net > 0 or not taps):
            converts = mana_conversion(cost, read["atoms"], taps)
            if (converts is None or kind != "free" or model["manaConverts"] is not None
                    or not taps and "Activate only once each turn." not in effect):
                model["verdicts"].append((line, "unread"))
            else:
                model["manaConverts"], model["manaTapsSelf"] = converts, model["manaTapsSelf"] or taps
                model["verdicts"].append((line, "converts"))
            continue
        if net <= 0:
            model["verdicts"].append((line, "board" if board else read["verdict"]
                                      if read["verdict"] == "printed power" else "filter"))
            continue
        atoms = list(read["atoms"])
        model["manaTapsSelf"] |= taps
        model["manaOneColour"] |= read["oneColour"] and len(atoms) > 1
        if kind == "once":
            once.append(atoms)
            model["onceLeaves"] = True
            model["verdicts"].append((line, "once"))
            continue
        lasting.append(atoms)
        model["verdicts"].append((line, "restricted, in full" if read["restricted"]
                                  else read["verdict"]))
    imprint = re.search(r"Imprint — When this \w+ enters, you may exile an? ([\w, ]+?) card"
                        r"(?: with mana value (\d+) or greater)? from your hand", stripped)
    if model["imprint"] is not None and imprint:
        kinds = imprint.group(1)
        model["imprint"].update(colorless="colorless" in kinds, nonartifact="nonartifact" in kinds,
                                nonland="nonland" in kinds,
                                minValue=int(imprint.group(2) or 0))
    elif model["imprint"] is not None:
        model["verdicts"].append(("imprint", "unread"))
    if is_land:
        intrinsic = frozenset(LAND_SUBTYPE_COLORS[t] for t in words if t in LAND_SUBTYPE_COLORS)
        each_land = re.search(r"Each land is an? (\w+) in addition", stripped)
        if each_land:
            model["eachLandIs"] = each_land.group(1)
            intrinsic |= {LAND_SUBTYPE_COLORS[each_land.group(1)]}
            model["landGrant"] = frozenset({LAND_SUBTYPE_COLORS[each_land.group(1)]})
        if intrinsic:
            lasting.append([intrinsic])
            model["manaTapsSelf"] = True
            model["landOutputs"].append(("fixed", intrinsic))
        model["landTypes"] = (NONBASIC_LAND_TYPES if "This land is every nonbasic land type" in stripped
                              else frozenset(w for w in words if w not in CARD_TYPE_WORDS))
        fetch_cost = re.search(r"^(.*?): Search your library", stripped, re.M)
        search = parse_land_search(stripped)
        # A land sacrificed by its own entering trigger for one land of the
        # library (Riveteers Overlook, Brokers Hideout; owner-approved
        # 2026-12-09), matched in full: cracked as it is played, as a fetch
        # land is, but sacrificed even with nothing to find (``onEntry``).
        on_entry = re.fullmatch(r"When this land enters, sacrifice it\. When you do, search your library for "
                                r"[^.\n]*, then shuffle and you gain 1 life\.", stripped)
        if search == "unread":
            model["verdicts"].append(("search", "unread"))
        elif search and on_entry and search["count"] == 1 and not search["toHand"]:
            model["landCrack"] = dict(search, untapIf=None, onEntry=True)
            model["verdicts"].append((on_entry.group(0), "crack"))
        elif search and fetch_cost and "Sacrifice this land" not in fetch_cost.group(1):
            # A search behind a cost that keeps the land (Thawing Glaciers,
            # back to the hand at the cleanup step): not read.
            model["verdicts"].append((fetch_cost.group(0), "unread"))
        elif search and fetch_cost and "Sacrifice this land" in fetch_cost.group(1):
            _, fetch_paid = parse_mana_cost(fetch_cost.group(1), name)
            tail = stripped.lower()[stripped.lower().index("search your library"):]
            if fetch_paid == 0:
                # A fetch land (M6): cracked as it is played for a land of the
                # library that it can find; it makes no mana of its own.
                untap = (("landsAtLeast", 4) if "four or more lands, untap" in tail
                         else ("elf",) if "behold an elf" in tail else None)
                model["landCrack"] = dict(search, untapIf=untap)
                model["verdicts"].append((fetch_cost.group(0), "crack"))
            else:
                model["landFetch"] = dict(search, tapsSelf="{T}" in fetch_cost.group(1),
                                          cost=parse_generic_mana_cost(
                                              "".join(re.findall(r"\{[^}T]+\}", fetch_cost.group(1))), name))
                model["verdicts"].append((fetch_cost.group(0), "land fetch"))
        # A land creature (Dryad Arbor) enters by its own rule and is summoning
        # sick: untapped, its mana from the next turn (put_land_onto_battlefield).
        model["landEntry"] = parse_land_entry(text)
        if model["landCrack"] and model["landEntry"] != ("untapped",):
            # A fetch land with an entry rule of its own (Grasslands enters
            # tapped): cracking it as it is played is not read.
            model["verdicts"].append(("a fetch land's own entry rule", "unread"))
        short_name = re.escape(name.split(" // ")[0].split(",")[0])
        for line in stripped.split("\n"):
            if (re.match(r"(When|Whenever|At) ", line) and "you may" not in line
                    and re.search(rf"(?:sacrifice|return|exile) (?:this land|{short_name})\b", line)):
                # It sacrifices, returns or exiles itself (City of Traitors):
                # not read.
                model["verdicts"].append((line, "unread"))
        if re.search(r"choose a basic land type|as a copy of", stripped, re.I):
            # Its land type, or the land it copies, is chosen as it enters
            # (Multiversal Passage, Thran Portal, Vesuva): not read.
            model["verdicts"].append(("a type or copy chosen as it enters", "unread"))
        given_up = re.search(r"(if this land would enter, )?sacrifice (two)(?: untapped)? lands"
                             r"|return (a) land you control to its owner's hand", stripped.lower())
        # A land with no mana whose entering trigger sacrifices a land and
        # which stops our creatures attacking (Glacial Chasm; owner-approved
        # 2026-12-09): never played (choose_land_to_play), and not a land for
        # the mulligan (should_goldfish_mulligan).
        never_played = (not (lasting or once or model["manaBoard"])
                        and re.search(r"^When this land enters, sacrifice a land\.$", stripped, re.M)
                        and re.search(r"^Creatures you control can't attack\.$", stripped, re.M))
        if given_up:
            # Lands it takes as it enters (M6): sacrificed "instead" of entering
            # (gone before they are tapped), or by an entering trigger (tapped
            # in response first) and returned to the hand or sacrificed.
            model["landEntryCost"] = {
                "count": COUNT_WORDS[given_up.group(2) or given_up.group(3)],
                "now": bool(given_up.group(1)), "toHand": bool(given_up.group(3))}
        elif model["landCrack"] and model["landCrack"].get("onEntry"):
            pass  # its own sacrifice is its crack (above)
        elif never_played:
            model["neverPlayed"] = True
            # Its entering sacrifice, by its trigger, as the card reads; never
            # used, since the land is never played.
            model["landEntryCost"] = {"count": 1, "now": False, "toHand": False}
            model["verdicts"].append(("When this land enters, sacrifice a land.", "never played"))
        elif re.search(r"(?:enters|would enter)[^.]*\b(?:sacrifice|return)\b", stripped.lower()):
            # Any other sacrifice or return as it enters: of lands in other
            # words (Coral Atoll's "an untapped Island"), or of itself (Brokers
            # Hideout).
            model["verdicts"].append(("lands taken as it enters", "unread"))
        back = meta.get("back_face")
        if back and "Land" in meta.get("type_line", "").split(" // ")[0]:
            # Two land faces (Pathways): the face is chosen as it is played.
            model["landFaces"] = [
                card_mana_model(name, {"type_line": face["type_line"], "oracle_text": face["oracle_text"]},
                                commander_colors)["manaAtoms"]
                for face in ({"type_line": type_line, "oracle_text": text}, back)]
    else:
        for line in lines:
            cost, sep, effect = line.partition(":")
            found = parse_land_search(effect) if sep and "Search your library" in effect else None
            if found == "unread":
                model["verdicts"].append((line, "unread"))
                continue
            kind, paid = parse_mana_cost(cost, name) if found else ("", 0)
            if found and kind == "once" and found["count"]:
                model["landFetch"] = dict(found, tapsSelf="{T}" in cost, cost=parse_generic_mana_cost(
                    "".join(re.findall(r"\{[^}T]+\}", cost)), name))
                model["verdicts"].append((line, "land fetch"))
            elif found and found["count"] and kind in ("free", "unread", "tapArtifact"):
                # A land search the permanent keeps after (no self-sacrifice):
                # repeatable, not read. Another permanent sacrificed for it
                # (Elvish Reclaimer's land) nets nothing: not credited.
                model["verdicts"].append((line, "unread"))
    if once and lasting and model["onceLeaves"]:
        # A sacrifice-for-mana ability beside its lasting mana (Crystal Vein:
        # {C}, or sacrifice it for {C}{C}): alternatives, not both; not read.
        model["verdicts"].append(("lasting mana or sacrificing it for more", "unread"))
    each_land = re.search(r"Each land is an? \w+ in addition to its other land types", stripped)
    for line in stripped.split("\n"):
        if not re.search(LAND_TYPE_CHANGE, line, re.I) or (is_land and each_land
                                                            and each_land.group(0) in line):
            continue
        set_to = re.fullmatch(r"Nonbasic lands are (Plains|Island|Swamp|Mountain|Forest)s?\.", line)
        if set_to and sorted(commander_colors) == [LAND_SUBTYPE_COLORS[set_to.group(1)]]:
            # Setting the type of every nonbasic land to the type of the
            # commander's only colour (Harbinger of the Seas in a mono-blue
            # deck): not applied to the goldfish's own lands, a named floor
            # (owner-accepted, review round 3). In any other deck (Blood Moon,
            # Magus of the Moon beside other colours) it is not read.
            model["verdicts"].append((line, "land types set, not applied"))
        elif line == "Lands you control are every basic land type in addition to their other types.":
            # Granting every basic land type (Dryad of the Ilysian Grove,
            # Prismatic Omen): not applied to the goldfish's own lands, a
            # named floor matched on this wording (owner-approved 2026-12-09).
            model["verdicts"].append((line, "land types granted, not applied"))
        else:
            # Granting other land types (Realmwright's chosen type): every
            # land's mana changes; no rule reads it.
            model["verdicts"].append((line, "unread"))
    # M4: one activation a turn, its best free ability; at one mana the union
    # of the colours of the abilities it could use instead.
    if lasting:
        best = max(len(atoms) for atoms in lasting)
        model["manaAtoms"] = ([frozenset().union(*(atoms[0] for atoms in lasting))] if best == 1
                              else list(next(atoms for atoms in lasting if len(atoms) == best)))
    # A count term's value with the card alone on the battlefield is its floor.
    for term in model["manaBoard"]:
        if term[0] == "count" and term[1][0] in ("type", "idleArtifacts") and term[4] is None:
            if term[1][0] == "idleArtifacts":
                alone = term[1][1]
            else:
                alone = 1 if term[1][1] in words or (term[1][1] not in CARD_TYPE_WORDS
                                                     and "Changeling" in stripped) else 0
            if alone - term[3] > len(model["manaAtoms"]):
                model["manaAtoms"] = [term[2]] * (alone - term[3])
    if "doesn't untap during your untap step" in stripped and model["manaAtoms"]:
        once.append(model["manaAtoms"])
        model["manaAtoms"] = []
        rearm = re.search(r"^(\{\d+\}): Untap this \w+\.$", stripped, re.M)
        if rearm:
            model["onceRearm"] = parse_generic_mana_cost(rearm.group(1), name)
    # A first-main-phase trigger's mana comes beside the ability M4 picked
    # (it is no tap ability, and it untaps nothing).
    model["manaAtoms"] = list(model["manaAtoms"]) + trigger_lasting
    if once:
        model["manaOnce"] = max(once, key=len)
    if (not is_land and gives_up_land(stripped)
            and (model["manaAtoms"] or model["manaOnce"] or model["manaBoard"] or model["manaOnCast"]
                 or model["manaLandfall"] or model["landFetch"] or model["imprint"])):
        # Mana from a card that gives up a land to enter or as it acts (Mox
        # Diamond's discard): what that costs the goldfish is not read.
        model["verdicts"].append(("gives up a land", "unread"))
    chapters = re.findall(r"^([IVX]+)(?:, [IVX]+)* —", stripped, re.M)
    if chapters and (model["manaAtoms"] or model["manaOnce"] or model["manaBoard"]):
        # A Saga is sacrificed after its last chapter resolves, on the turn
        # (chapters - 1) after it enters; it is tapped for mana first, so its
        # mana lasts as many turns as it has chapters.
        model["manaTurns"] = max(("I", "II", "III", "IV", "V").index(c) + 1 for c in chapters)
    if not is_land:
        # A non-land permanent that enters tapped, a rider after it included
        # (Nevinyrral's Disk; Noble's Purse "enters tapped and with three coin
        # counters"), is tapped until the next untap step, for every reader
        # (Urza's grant), and its mana comes from the next turn.
        short = re.escape(name.split(" // ")[0].split(",")[0])
        model["entersTapped"] = bool(re.search(rf"^(?:This \w+|{short}) enters tapped(?:\.| and\b)",
                                               stripped, re.M))
    if is_land:
        model["manaSourceDelay"] = 0
    elif (model["manaAtoms"] or model["manaOnce"] or model["manaBoard"] or model["manaOnCast"]
          or model["manaConverts"] or model["imprint"]):
        # A creature's mana comes the turn it enters only from an activated
        # ability without {T} (Urza taps another artifact, Three Tree Mascot
        # turns another permanent's mana); a {T} ability is
        # summoning sick, and a triggered extra (Crypt Ghast) is read from the
        # next turn's pool, as every board term is.
        costs = [line.partition(":")[0] for line in lines
                 if ":" in line and re.search(MANA_WORDS, line, re.I)]
        sick = "Creature" in words and (any("{T}" in cost for cost in costs) or not costs)
        # Mana only from a first-main-phase trigger: the turn it is cast that
        # phase has begun, so its mana comes from the next turn, whatever it is.
        trigger_only = bool(trigger_lasting) and not lasting and not once
        model["manaSourceDelay"] = 1 if (sick or model["entersTapped"] or trigger_only) else 0
    return model


def is_mana_source(profile: dict) -> bool:
    """A permanent with lasting mana (at least one every turn), a spell that
    puts a land onto the battlefield, or a permanent with a land-fetching
    ability the goldfish activates (M7, M8): the cast order's ramp tier, the
    ramp count and the DEC-944 hold exemption. The mulligan has its own list
    (``mulliganSources``, build_goldfish_context).
    A permanent whose mana an imprint sets (Chrome Mox) is one too, and so is
    a mana Aura on a land type (Utopia Sprawl, ``enchantsLandType``: mana
    every turn once it is cast, which needs that land out). One-shot sources
    and cards with no credited mana are not."""
    return (bool(paid_atoms(profile)) or bool(profile["landRamp"] and profile["landRamp"]["count"])
            or bool(profile["landFetch"]) or bool(profile["imprint"])
            or bool(profile.get("enchantsLandType")))


def parse_land_ramp_profile(meta: dict, name: str = "") -> dict | str | None:
    """Lands a spell, or a permanent's entering trigger ("When this creature
    enters" or "When <its short name> enters"), moves as it resolves (M8).
    A spell whose additional cost gives up one land (Harrow) carries
    ``givesUp``; "land swap" for a spell that puts no more lands onto the
    battlefield than it gives up (LAND_SWAP_TEXTS, land_cost_ramp). Refused,
    as the reason no rule reads it: "unread" for a search no rule places (a
    condition before it, its count or filter: parse_land_search), "gives up
    a land" for any other card that sacrifices, discards or returns a land as
    it resolves or as a cost (Roiling Regrowth)."""
    type_line, text = battlefield_face(meta)
    words = type_words(type_line)
    if "Land" in words:
        return None
    spell = bool({"Instant", "Sorcery"} & words)
    if spell and any(re.fullmatch(swap, strip_reminder_text(text)) for swap in LAND_SWAP_TEXTS):
        return "land swap"
    short = re.escape(name.split(" // ")[0].split(",")[0]) if name else r"this \w+"
    for line in own_ability_lines(text, words):
        if spell or re.match(rf"When (?:this \w+|{short}) enters, ", line):
            found = parse_land_search(line)
            if found == "unread":
                return found
            if found and (found["count"] or found["toHand"]):
                # A permanent's {T} abilities are not what its entering trigger
                # does: one that gives up lands is never activated (Genesis
                # Device's, owner-approved 2026-12-09: not read).
                kept = text if spell else "\n".join(
                    part for part in strip_reminder_text(text).split("\n")
                    if not re.match(r"[^:.]*\{T\}[^:.]*: ", part))
                if gives_up_land(kept):
                    return land_cost_ramp(text, found) if spell else "gives up a land"
                return found
    return None


def immediate_draw_count(name: str, meta: dict) -> int:
    """Cards drawn as the card is cast or enters, from its oracle text.

    Reminder text in parentheses is removed, then each oracle line is kept or
    skipped. Skipped: an activated ability, minus loyalty included (a colon
    before the line's first "draw", unless it is a plus or zero loyalty
    ability); a saga chapter line without chapter I; a trigger ("Whenever",
    "At the beginning", "When ") other than the card's own entering (first
    sentence: "this <word>" or the card's name, optionally " or ..." up to
    the next comma, then "enter" or "enters") or own casting ("When you cast
    this spell"). A "•" mode line follows the line that introduces it. In a
    kept line the first sentence with "draw N cards", "draw a card" or
    "target player draws N cards" counts. A sentence naming a trigger
    (whenever, at the beginning, attacks, dies, combat damage, or "when"
    without "enters") is passed over; in the first sentence of the card's
    own entering or casting trigger only "at the beginning" (a delayed draw)
    is. "Draws" with any other subject ("target opponent draws") counts 0.

    Floors (counts less): an affordable minus ability (the metadata carries
    no loyalty); activated draws on the cast turn (CAST_TURN_ACTIVATION_DRAW
    names the exceptions); a draw only in reminder text (connive, recruit);
    an own name containing a period; "each player draws" (the pilot is one
    of them); an own entering trigger behind an ability word ("Constellation
    — Whenever this creature ... enters, draw a card"); in a later sentence
    of an own trigger, a same-resolution draw worded with "dies" or
    "attacks", or after a reflexive "When you do"; spelled-out counts above
    five ("draw 6 cards" counts 6), and variable counts, which count 0 or 1
    (X_SPELL_DRAW sets an X draw spell's count when it is cast with X paid).
    Over-credits (counts more): a conditional draw counts as if the
    condition held, a modal spell its draw mode, "target player draws" as if
    the pilot targets themself, "draw" after another subject ("target
    opponent may draw a card") as the pilot's, a static "If you would draw a
    card ..." as a draw, a later sentence of a trigger behind an ability word
    ("Landfall — Whenever ...") as spell text, a draw inside a quoted granted
    ability in an own trigger's first sentence, and a cast trigger's draw
    also when a path puts the card onto the battlefield without casting it;
    discards, put-backs and sacrifice costs are not modelled.
    """
    oracle = re.sub(r"\([^)]*\)", "", meta.get("oracle_text", ""))
    own_subjects = [r"this \w+"]
    for face in name.lower().split(" // "):
        own_subjects += [re.escape(face), re.escape(face.split(",", 1)[0])]
    # The subject, then optionally " or <another subject>", then enter(s):
    # "this creature or another creature you control ... enters" is its own
    # entering; "this creature attacks or another creature ... enters" is not.
    own_entering = re.compile(
        rf"(when|whenever) ({'|'.join(own_subjects)})(?: or [^,]*)? enters?\b")
    skip_line = False
    for line in oracle.split("\n"):
        line = line.strip()
        lower = line.lower()
        own_trigger = False
        if not line.startswith("\u2022"):
            first = lower.split(".", 1)[0]
            chapter = re.match(r"([IVX]+(?:, [IVX]+)*) \u2014 ", line)
            trigger = first.startswith(("whenever", "at the beginning", "when "))
            own_trigger = trigger and bool(
                own_entering.match(first)
                or first.startswith("when you cast this spell"))
            skip_line = bool(
                (":" in lower.split("draw", 1)[0]
                 and not re.match(r"(\+(\d+|X)|0):", line))
                or (chapter and "I" not in chapter.group(1).split(", "))
                or (trigger and not own_trigger)
            )
        if skip_line:
            continue
        for index, sentence in enumerate(line.split(".")):
            lower = sentence.strip().lower()
            if "draw" not in lower:
                continue
            # "At the beginning" marks a delayed or recurring draw anywhere. In
            # the first sentence of the card's own entering or casting trigger
            # the other trigger words are that trigger itself; any other
            # sentence naming a trigger is treated as a later, recurring draw.
            if "at the beginning" in lower:
                continue
            if not (own_trigger and index == 0):
                if "whenever" in lower or "attacks" in lower:
                    continue
                if "dies" in lower or "deals combat damage" in lower:
                    continue
                if "enters" not in lower and lower.startswith("when "):
                    continue

            # "Target player draws": the pilot targets themself.
            match = re.search(
                r"(?:draw|target player draws) (a|an|one|two|three|four|five|\d+) cards?",
                lower)
            if match:
                token = match.group(1)
                if token.isdigit():
                    return int(token)
                return {
                    "a": 1,
                    "an": 1,
                    "one": 1,
                    "two": 2,
                    "three": 3,
                    "four": 4,
                    "five": 5,
                }.get(token, 1)
            if "draw a card" in lower:
                return 1
    return 0


def targets_only_creatures(meta: dict) -> bool:
    """True when every target the spell takes is a single creature (DEC-393).

    Zada's trigger needs a spell that "targets only Zada": accept oracle text
    where the word target/targets is always immediately followed by "creature"
    (e.g. "target creature gains haste") and appears at least once. Plural
    "target creatures" and reminder text stay disqualifying on purpose —
    storm/copy reminders mention "new targets" and those spells can't target
    only the commander.
    """
    lowered = (meta.get("oracle_text") or "").lower()
    if not re.search(r"\btarget creature\b", lowered):
        return False
    return not re.search(r"\btargets?\b(?!\s+creature\b)", lowered)


def creature_token_count(meta: dict) -> int:
    """Fixed creature-token count a card makes on resolution (DEC-393).

    Feeds the copy-engine creature ledger only. A sentence is skipped when it
    names a trigger (whenever, at the beginning, attacks, dies, combat damage,
    or "when" without "enters"), has a colon before "create" (an activated or
    loyalty ability) or counts "for each", so recurring triggers don't count;
    granted-ability quotes are stripped so a token's own "Whenever ..." text
    doesn't hide the create clause. X-counts and storm copies parse as 0 —
    the ledger is a floor.
    """
    oracle = re.sub(r'"[^"]*"', "", meta.get("oracle_text", ""))
    total = 0
    for sentence in re.split(r"[\n.]", oracle):
        lower = sentence.strip().lower()
        if "create" not in lower:
            continue
        if "whenever" in lower or "at the beginning" in lower or "attacks" in lower:
            continue
        if "dies" in lower or "deals combat damage" in lower:
            continue
        if "enters" not in lower and lower.startswith("when "):
            continue
        # A colon before "create" marks an activated/loyalty ability — not an
        # on-resolution effect; "for each" counts are variable (floor: 0).
        if ":" in lower.split("create", 1)[0]:
            continue
        if "for each" in lower:
            continue
        for count_token in re.findall(r"\bcreate (a|an|one|two|three|four|five|\d+)\b[^.]*?\bcreature tokens?\b", lower):
            total += int(count_token) if count_token.isdigit() else COUNT_WORDS.get(count_token, 1)
    return total


def land_types_on_battlefield(battlefield_lands: list[dict], profiles: dict) -> list[frozenset]:
    """Each land's land types, with a type another land gives every land
    ("Each land is a Swamp": Urborg)."""
    granted = {profiles[land["name"]]["eachLandIs"] for land in battlefield_lands} - {None}
    return [profiles[land["name"]]["landTypes"] | granted for land in battlefield_lands]


def has_creature_type(profile: dict, word: str) -> bool:
    """A permanent's creature type, a changeling having every one."""
    return word in profile["typeWords"] or (profile["changeling"] and word not in CARD_TYPE_WORDS)


def land_enters_tapped(rule: tuple, battlefield_lands: list[dict], permanents: list[dict],
                       profiles: dict, hand: list[str]) -> bool:
    """Whether a land enters tapped under its entry rule (parse_land_entry),
    read against the lands and permanents already on the battlefield and the
    rest of the hand (a Snarl's reveal, Elven Passage's behold)."""
    kind = rule[0]
    if kind == "reveal":
        return not any(profiles[card]["subtypes"] & rule[1] for card in hand)
    if kind in ("untapped", "tapped"):
        return kind == "tapped"
    if kind == "otherLandsAtMost":
        return len(battlefield_lands) > rule[1]
    if kind == "otherLandsAtLeast":
        return len(battlefield_lands) < rule[1]
    if kind == "basicsAtLeast":
        return sum(1 for land in battlefield_lands if land["isBasic"]) < rule[1]
    land_types = land_types_on_battlefield(battlefield_lands, profiles)
    if kind == "anyType":
        return not any(rule[1] & types for types in land_types)
    if kind == "otherTypeAtLeast":
        return sum(1 for types in land_types if rule[1] in types) < rule[2]
    others = [profiles[permanent["name"]] for permanent in permanents]
    if kind == "legendaryCreature":
        return not any({"Legendary", "Creature"} <= profile["typeWords"] for profile in others)
    if kind == "elf":
        # Behold an Elf you control or an Elf card in the hand, whose front
        # face a card has there, also one the goldfish plays as a land.
        return not any("Creature" in profile["typeWords"] and has_creature_type(profile, "Elf") for profile in (
            *others, *(dict(profiles[card], typeWords=profiles[card]["libraryTypeWords"]) for card in hand)))
    raise ValueError(f"unknown land entry rule {rule!r}")


def land_colors(profile: dict, played: bool = True) -> set[str]:
    """Every colour a land can make: its atoms, its board terms and, for a
    land played from the hand, both faces (a Pathway's face is chosen as it
    is played); a land put onto the battlefield (a search) enters front face
    up, so only that face counts."""
    faces = (profile["landFaces"] or []) if played else (profile["landFaces"] or [])[:1]
    atoms = [*paid_atoms(profile), *(atom for face in faces for atom in face)]
    for term in profile["manaBoard"]:
        if term[0] == "gate":
            atoms += list(term[2])
        elif term[0] == "count":
            atoms.append(term[2])
    return set().union(*atoms) if atoms else set()


def usable_this_turn(profile: dict, tapped: bool) -> bool:
    """Whether a land's mana can be spent the turn it enters, for choosing a
    land to play and a land a search finds alike: it does not enter tapped
    and is not a land creature (summoning sick: Dryad Arbor)."""
    return not tapped and "Creature" not in profile["typeWords"]


def choose_best_land_index(library: list[str], profiles: dict, commander_colors: list[str],
                           battlefield_lands: list[dict], permanents: list[dict],
                           candidate_indices: list[int], tapped_test=None, *,
                           to_hand: bool) -> int | None:
    """The land that a search of a spell or an ability takes from the library:
    usable this turn, then the most commander's colours that the lands out lack,
    the most commander's colours, the most colours, the last name. A fetch land
    finds by the order of land drops instead (crack_target).

    ``tapped_test(name)`` says whether the land would enter tapped; by
    default its own entry rule, with a hand that reveals and beholds nothing.
    ``to_hand``: the search puts the land into the hand, to be played later
    (either face of a Pathway counts); otherwise it puts it onto the
    battlefield, front face up, and only that face counts (land_colors).
    """
    if not candidate_indices:
        return None

    present_colors = set()
    for land in battlefield_lands:
        present_colors.update(land.get("colors", set()))

    best_index = None
    best_score = None
    for idx in candidate_indices:
        profile = profiles[library[idx]]
        colors = land_colors(profile, played=to_hand)
        tapped = (tapped_test(library[idx]) if tapped_test is not None
                  else land_enters_tapped(profile["landEntry"], battlefield_lands, permanents,
                                          profiles, []))
        untapped_bonus = 10 if usable_this_turn(profile, tapped) else 0
        new_colors = len((set(colors) & set(commander_colors)) - present_colors)
        score = (
            untapped_bonus,
            new_colors,
            len(set(colors) & set(commander_colors)),
            len(colors),
            library[idx],
        )
        if best_score is None or score > best_score:
            best_score = score
            best_index = idx
    return best_index


def search_may_take(profile: dict, search: dict, types: set) -> bool:
    """Whether a land search may take a card of the library: a land card, a
    basic one where the search asks for one, with one of ``types`` where it
    names some."""
    if not profile["libraryLand"] or (search["basicOnly"] and not profile["libraryBasic"]):
        return False
    return not types or bool(profile["librarySubtypes"] & types)


def select_ramp_targets(library: list[str], profiles: dict, commander_colors: list[str],
                        battlefield_lands: list[dict], permanents: list[dict],
                        ramp_profile: dict, count: int, tapped_test=None, *,
                        to_hand: bool) -> list[str]:
    """Take from the library the land cards a land search finds (M8), at
    most `count`: one per named type for "a Forest card and a Plains card";
    for "share a land type" the most lands of one basic land type (a legal
    set), the type whose best land scores best on a tie. Land types are the
    printed ones of the card's front face, what it is in the library (a card
    there has no granted type, and a modal DFC whose front is a spell is not
    a land card). ``to_hand``: where the search puts the lands, which decides
    the face they are scored by (choose_best_land_index); ``tapped_test``
    whether each would enter tapped."""
    if count <= 0:
        return []

    def fits(name: str, types: set) -> bool:
        return search_may_take(profiles[name], ramp_profile, types)

    def take(types: set) -> str | None:
        candidates = [idx for idx, name in enumerate(library) if fits(name, types)]
        best_idx = choose_best_land_index(library, profiles, commander_colors, battlefield_lands,
                                          permanents, candidates, tapped_test, to_hand=to_hand)
        return None if best_idx is None else library.pop(best_idx)

    if ramp_profile["sharedType"]:
        sizes = {land_type: min(count, sum(1 for name in library if fits(name, {land_type})))
                 for land_type in LAND_SUBTYPE_COLORS}
        size = max(sizes.values())
        if size == 0:
            return []
        tied = [land_type for land_type, n in sizes.items() if n == size]
        leaders = {choose_best_land_index(
            library, profiles, commander_colors, battlefield_lands, permanents,
            [idx for idx, name in enumerate(library) if fits(name, {land_type})], tapped_test,
            to_hand=to_hand): land_type
            for land_type in tied}
        land_type = leaders[choose_best_land_index(library, profiles, commander_colors,
                                                   battlefield_lands, permanents, sorted(leaders),
                                                   tapped_test, to_hand=to_hand)]
        return [take({land_type}) for _ in range(size)]
    wanted = ([{land_type} for land_type in ramp_profile["perType"]][:count]
              if ramp_profile["perType"] else [ramp_profile["allowedSubtypes"]] * count)
    return [name for name in (take(types) for types in wanted) if name is not None]


def mana_value_combat(mana_value: int) -> int:
    """A creature's combat proxy before its keyword bonus: min(8, MV), at least 1."""
    return max(1, min(8, mana_value))


def mana_value_impact(mana_value: int) -> int:
    """A threat's impact term: min(8, MV), at least 2."""
    return max(2, min(8, mana_value))


def creature_condition(face_text: str) -> tuple[bool, tuple | None]:
    """(whether the face is a creature only while a condition holds, the
    devotion that makes it one). A Theros god: "As long as your devotion to
    black and red is less than seven, Mogis isn't a creature" is
    (True, ({B, R}, 7)). A condition that is not a devotion the goldfish reads
    is (True, None): never read as a creature (extra_cost_objects)."""
    found = NOT_CREATURE_WHILE.search(strip_reminder_text(face_text))
    if found is None:
        return False, None
    devotion = DEVOTION_BELOW.fullmatch(found.group(1))
    if devotion is None:
        return True, None
    first, second, count = devotion.groups()
    words = [word for word in (first, second) if word]
    if count not in COUNT_WORDS or not all(word in COLOUR_WORDS for word in words):
        return True, None
    return True, (frozenset(COLOUR_WORDS[word] for word in words), COUNT_WORDS[count])


GRAVEYARD_AURA = re.compile(r"^Enchant [^\n]*\bcard in a graveyard\b", re.MULTILINE)
SACRIFICED_AT_END_STEP = re.compile(r"^At the beginning of (?:the|your|each) end step, sacrifice this \w+\b",
                                    re.MULTILINE)


def wasted_if_cast_ahead(oracle: str) -> bool:
    """Whether a permanent is of no use cast ahead of the turn it is used on
    (owner decision 2026-12-22): an Aura that enchants a card in a graveyard
    (Animate Dead: with none there it has no legal target) or a card that
    sacrifices itself at the end step (Underworld Breach: gone by the next
    turn). ``oracle`` is the front face's text."""
    return bool(GRAVEYARD_AURA.search(oracle) or SACRIFICED_AT_END_STEP.search(oracle))


def devotion_symbols(mana_cost: str) -> tuple:
    """The coloured mana symbols of a front face's mana cost, each as the set
    of its colours, for devotion (CR 700.5): {R/G} is red and green, {W/P}
    white; {C}, {X} and generic symbols count for none ({2/W}, {C/W} and the
    other refused symbols stop the export before devotion is read,
    parse_generic_mana_cost). A
    Room counts its first door's cost: only unlocked doors contribute mana
    symbols to devotion, and the goldfish casts that door and never unlocks
    the other (reads devotion too low)."""
    return tuple(colours for colours in (frozenset(symbol.split("/")) & frozenset("WUBRG")
                                         for symbol in re.findall(r"\{([^}]+)\}", mana_cost.split("//")[0]))
                 if colours)


def devotion_to(colours, permanents: list[dict], profiles: dict) -> int:
    """Devotion to ``colours`` (CR 700.5): the mana symbols in the mana costs
    of the non-land permanents (a land, an MDFC's land face too, has none)
    that are one of those colours, each symbol once (a hybrid {R/G} once
    toward red and green). Nykthos reads each colour alone (board_term_atoms);
    a Theros god its own colours (extra_cost_objects)."""
    return sum(1 for record in permanents if record["kind"] != "land"
               for symbol in profiles[record["name"]]["devotionSymbols"] if symbol & colours)


def build_goldfish_profile(name: str, meta: dict, primary_role: str | None,
                           commander_colors: list[str], commander_name: str) -> dict:
    """Compile per-card goldfish heuristics from metadata.

    ``primary_role`` (its decklist entry's, None for a card with none) feeds
    the interaction flag (goldfish_holds_back; the commander is never held);
    the threat flag reads the card alone (is_threat_card), and the commander
    is one.

    Raises ValueError for a card whose mana text no rule reads (an "unread"
    verdict, entry rule or land search): nothing is read by accident.
    """
    mana_cost = parse_generic_mana_cost(meta.get("mana_cost", ""), name)
    type_line = meta.get("type_line", "")
    oracle = meta.get("oracle_text", "")
    mana = card_mana_model(name, meta, commander_colors)
    is_land = mana["isLand"]
    face_type, face_text = battlefield_face(meta)
    conditional_creature, creature_devotion = creature_condition(face_text)
    is_threat = is_threat_card(name, meta) or name == commander_name
    is_draw = is_draw_card(meta)
    is_interaction = name != commander_name and goldfish_holds_back(primary_role, meta)
    land_ramp = None if is_land else parse_land_ramp_profile(meta, name)
    # A spell that puts no more lands onto the battlefield than it gives up
    # (Scapeshift, Crop Rotation): never cast (goldfish_never_casts).
    land_swap = land_ramp == "land swap"
    if land_swap:
        land_ramp = None
    unread = [line for line, verdict in mana["verdicts"] if verdict == "unread"]
    if mana["landEntry"] == "unread":
        unread.append("how it enters")
    if land_ramp == "unread":
        unread.append("its land search (a condition before it, its count or its filter)")
    if land_ramp == "gives up a land":
        unread.append("the land it gives up as it resolves or as its cost")
    if not is_land and not (meta.get("mana_cost") or "").strip():
        # No mana cost: it cannot be cast for mana (suspend, an alternative
        # cost); read as free it would be cast at once.
        unread.append("how it is cast (no mana cost)")
    if unread:
        raise ValueError(f"{name}: no rule reads {unread}; extend card_mana_model")
    # An X spell is not a mana source in the goldfish: it is cast under the X
    # rule (X_SPELL_MIN_X) with the mana left at its place in the cast order,
    # so it neither sorts first as ramp, skips the DEC-944 holds, counts as
    # a mana source for the mulligan nor as a ramp permanent. No castable X card in
    # the fleet has a mana ability of its own (Springleaf Parade grants one to
    # its creature tokens, which the goldfish does not model). Lands are
    # outside the X rule: an MDFC whose front has {X} (Agadeem's Awakening) is
    # played as its land, unless it is a combo-line or assembly piece the
    # goldfish keeps in the hand (handOnlyPieces).
    if mana_cost["X"] and not is_land:
        land_ramp = None
        mana = dict(mana, manaAtoms=[], manaConverts=None, manaOnce=[], manaBoard=[], manaOnCast=[],
                    manaLandfall=[], manaSourceDelay=None, landFetch=None)

    impact = 0
    if is_threat:
        impact += mana_value_impact(int(meta.get("cmc", 0) or mana_cost["total"] or 2))
        if "Planeswalker" in type_line or "Battle" in type_line:
            impact += 1
    if is_draw:
        impact += 1
    if "create" in oracle.lower() and "token" in oracle.lower():
        impact += 1
    if text_matches(oracle, THREAT_ORACLE_PATTERNS):
        impact += 1

    combat = 0
    if "Creature" in type_line:
        combat = mana_value_combat(int(meta.get("cmc", 0) or mana_cost["total"] or 1))
        if any(keyword in oracle for keyword in ("Flying", "Trample", "Menace", "Double strike", "First strike")):
            combat += 1

    # DEC-940 — printed front-face power, for the combat modifiers' power gates
    # only (Tifa's "power 7 or greater"). It never feeds the combat proxy above,
    # which stays min(8, MV) + keyword bonus fleet-wide (MV + X for an X
    # creature cast with X paid, x_cast_profile). `*`-style printed power has
    # no fixed value, so it reads as 0 rather than guessing.
    printed_power = meta.get("power")
    try:
        printed_power = int(printed_power)
    except (TypeError, ValueError):
        printed_power = 0

    return {
        "name": name,
        "cmc": int(meta.get("cmc", 0) or mana_cost["total"] or 0),
        "manaCost": mana_cost,
        "typeLine": type_line,
        "printedPower": printed_power,
        "isColorless": not meta.get("colors"),
        "isLand": is_land,
        "isPermanent": is_permanent_card(meta),
        "isThreat": is_threat,
        "isDraw": is_draw,
        "isInteraction": is_interaction,
        **{key: mana[key] for key in (
            "manaAtoms", "manaConverts", "manaOnce", "onceLeaves", "onceRearm", "manaBoard", "manaOnCast",
            "manaLandfall", "manaSourceDelay", "manaTapsSelf", "manaOneColour", "manaTurns", "imprint",
            "landEntry", "landEntryCost", "landFaces", "landFetch", "landCrack", "landTypes",
            "eachLandIs", "landGrant", "landOutputs", "entersTapped", "enchantsLandType", "neverPlayed")},
        "landSwap": land_swap,
        "wastedAhead": wasted_if_cast_ahead(oracle),
        # An activated ability of its own with {T} in its cost (Isochron
        # Scepter): a line that names it needs it untapped (urzaKeep).
        "tapAbility": any("{T}" in line.partition(":")[0]
                          for line in own_ability_lines(face_text, type_words(face_type)) if ":" in line),
        # A draw ability whose cost has {T} (The One Ring): activating it taps
        # the permanent (CAST_TURN_ACTIVATION_DRAW, PERMANENT_DRAW_ENGINE).
        "drawTapsSelf": bool(re.search(r"^[^:\n]*\{T\}[^:\n]*:[^\n]*\bdraw", strip_reminder_text(face_text),
                                       re.M | re.I)),
        # How each mana line was read (card_mana_model), for the methodology.
        "manaVerdicts": tuple(mana["verdicts"]),
        # A creature with vigilance attacks untapped, so it can still be
        # tapped for mana after combat (spend_order).
        "vigilance": bool(re.search(r"(^|\n|, )vigilance\b", strip_reminder_text(face_text).lower())),
        "landRamp": land_ramp,
        "immediateDraw": CAST_TURN_ACTIVATION_DRAW.get(name, immediate_draw_count(name, meta)),
        "targetsOnlyCreature": targets_only_creatures(meta),
        "tokenCreatures": creature_token_count(meta),
        "impact": impact,
        "combat": combat,
        # The face on the battlefield, for the board terms and entry rules.
        "typeWords": type_words(face_type),
        # A land face is colourless; Dryad Arbor, a land creature, has its colour.
        "colors": (frozenset(meta.get("colors") or [])
                   if not is_land or "Creature" in type_words(face_type) else frozenset()),
        "changeling": "Changeling" in face_text,
        # A creature only while a condition holds, and the devotion that
        # makes it one (creature_condition): a Theros god is a creature to
        # sacrifice once its devotion is met (extra_cost_objects).
        "conditionalCreature": conditional_creature,
        "creatureDevotion": creature_devotion,
        # The coloured symbols of its mana cost, for devotion (devotion_to).
        "devotionSymbols": devotion_symbols(meta.get("mana_cost") or ""),
        # Printed basic land types, read in the hand (a Snarl's reveal) and
        # the library (searches); a type granted on the battlefield (Urborg)
        # is read there only (land_types_on_battlefield).
        "subtypes": extract_land_subtypes(face_type),
        "isBasic": "Basic" in type_words(face_type),
        # What the card is in the library, for land searches: its front face
        # (a modal DFC whose front is a spell is not a land card there:
        # Hagra Mauling).
        "libraryLand": "Land" in type_words(type_line.split(" // ")[0]),
        "librarySubtypes": extract_land_subtypes(type_line.split(" // ")[0]),
        "libraryBasic": "Basic" in type_words(type_line.split(" // ")[0]),
        # The front face's type words, colours and Changeling, which the combo
        # checks' tutor and recursion tags are read against (substitute_allows),
        # with the printed mana value (``cmc``).
        "libraryTypeWords": type_words(type_line.split(" // ")[0]),
        "libraryColors": frozenset(meta.get("colors") or []),
        "libraryChangeling": "Changeling" in oracle,
    }


class GoldfishManaPool:
    """The turn's mana (ManaAtom, one per mana) and the sources it has used.

    ``tapped``: the ids of the sources the turn's spending has used: their
    other mana is already made (floating) and costs nothing more.
    ``tapping``: the ids of the sources whose own {T} a payment used (settle
    taps them). ``added``: every mana that entered the turn's pool, kept
    through spending (the turn's availableMana). ``post_combat``: after combat
    no creature attacks again, so a creature's mana costs what a land's does.
    ``turn``: the turn the pool belongs to; ``board_key``: the board its
    unspent mana was last read from (refresh_pool); ``lasting_only``: the end
    of the turn's pool, which holds no one-shot mana. The pool answers questions
    (can_cast) and builds the pool a payment leaves (pay); mana leaves the
    turn's pool only through spend_mana.

    ``answers``: what _any_payment has found for the pool's mana as it stands,
    by cost, for can_cast and pay to share. It is a function of the cost,
    ``sources``, ``tapped`` and ``post_combat`` alone (a ManaAtom's tags are
    set before it joins a pool), so an answer holds while those three are the
    same objects. ``sources`` is a tuple and ``tapped`` a frozenset for that
    reason: neither can change in place, only be replaced.

    A payment is for one spell or for an ability, and mana for one kind of
    spell pays for that kind alone (``paying_for``, which find_payment asks);
    ``can_cast`` of the pool itself, and ``keep``, take such mana for anything:
    the summed cost of a combo line (high) and the mana held back for an
    activation (either way), both stated limits.

    The spend preference, in one place (GoldfishManaPool.rank, lower first):
      0    floating mana: more mana of a source the turn has already used
           (Sol Ring's second {C}), and mana with no source (a cast trigger,
           a Saga tapped as it leaves, lands tapped before they were given up);
      1    lands, noncreature permanents, creatures whose mana does not tap
           them, that could not attack anyway (summoning sick, no combat) or
           that attack anyway (vigilance: the pilot attacks first and casts
           after combat), and after combat every creature;
      1.5  a permanent whose own {T} ability the turn uses later
           (``manaReserve``: Castle Ardenvale, Myriad Landscape, High Market);
      2    one-shot mana (Lotus Petal, Mana Vault, Basalt Monolith);
      3+   a creature that could still attack: 3 plus its combat.
    The preferred payment takes the fewest of those creatures, then the
    least combat, then the fewest one-shot sources; then the lowest ranks,
    the narrowest colours first (``breadth``; mana for one kind of spell:
    PayingPool). A one-colour activation (Lotus Field, Nykthos) that pays is
    activated for one colour: its other mana is that colour, and mana it makes
    only for another colour is not made.

    With requirements to keep (pay) a payment is exact: one is found
    whenever the cost and every requirement can be paid together, never
    otherwise, and it is the most preferred payment that keeps them.
    """
    whole: "GoldfishManaPool | None" = None     # the pool that a PayingPool reads

    def __init__(self, sources=None, tapped=None, added=None, post_combat=False, turn=None,
                 tapping=None, board_key=None, lasting_only=False, records=None, conversions=None, credited=None):
        self.sources = tuple(sources or ())
        self.tapped = frozenset(tapped or ())
        self.tapping = set(tapping or ())
        self.added = len(self.sources) if added is None else added
        # {source: the most mana of it that ``added`` counts}: mana that goes
        # and comes back in the turn (a card that turns a mana, whose payer
        # attacks before another enters) counts once. Replaced, never changed.
        self.credited = credited if credited is not None else Counter(map(atom_source_id, self.sources))
        self.post_combat = post_combat
        self.turn = turn
        self.board_key = board_key
        self.lasting_only = lasting_only
        # The records whose ids ``tapped``, ``tapping`` and ``board_key``
        # hold, kept alive for the turn: a record that leaves mid-turn (a
        # sacrificed Lotus Petal) is not freed, so its id is never reused by
        # a permanent that enters later.
        self.records = {} if records is None else records
        # Where a card that turns a mana into others is out (Conversions).
        self.conversions: "Conversions | None" = conversions
        # (sources, tapped, post_combat, the indices of each source's mana,
        # {cost: payment}): _any_payment.
        self.answers = (None, None, None, {}, {})
        # (sources, tapped, post_combat, the limit of each mana for one kind
        # of spell, {which of them are for the spell: PayingPool}): paying_for.
        self.views = (None, None, None, (), {})

    @property
    def total(self) -> int:
        return len(self.sources)

    def add(self, atoms) -> None:
        """Mana that comes online during the turn with no source to read it
        from again: a cast trigger's, a landfall trigger's."""
        atoms = tuple(atoms)
        self.sources += atoms
        self.added += len(atoms)
        if atoms:
            self._convert_again()

    def _derived(self, sources, tapped=None, tapping=None, post_combat=None) -> "GoldfishManaPool":
        return GoldfishManaPool(sources, self.tapped if tapped is None else tapped,
                                self.added, self.post_combat if post_combat is None else post_combat,
                                self.turn, self.tapping if tapping is None else tapping, self.board_key,
                                self.lasting_only, self.records, self.conversions, self.credited)

    def without(self, keep) -> "GoldfishManaPool":
        """The pool with only the mana ``keep(atom)`` accepts (an attacker's
        mana leaves with it, and with that what it alone paid for); the rest of
        its state carries over."""
        kept = [atom for atom in self.sources if keep(atom)]
        pool = self._derived(kept)
        if len(kept) < len(self.sources):
            pool._convert_again(keep)
        return pool

    def _convert_again(self, keep=lambda atom: True) -> None:
        """What the cards that turn a mana into others make (convert), of the
        board as it was last read less the sources used since and the mana that
        ``keep`` does not accept."""
        if self.conversions is None:
            return
        made, converters, *_ = self.conversions
        self.convert({source: left for source, atoms in made.items() if source not in self.tapped
                      and ((left := [atom for atom in atoms if keep(atom)]) or not atoms)},
                     {card: Converter(converts, [atom for atom in mana if keep(atom)])
                      for card, (converts, mana) in converters.items() if card not in self.tapped})

    def given_up(self, sources: set) -> list:
        """The mana of ``sources``, lands tapped for mana as they leave, but
        for one-shot mana and what is floating already: floating. Mana that a
        card with no {T} turned (convert) is as its land made it."""
        made = {}
        for atom in self.sources:
            made.setdefault(atom_source_id(atom), []).append(atom)
        if self.conversions:
            made = converted_mana(self.conversions.made, self.conversions.converters, self.conversions.payers)
        return [floated(atom) for source in made if source in sources and source not in self.tapped
                for atom in made[source] if not atom.once]

    def convert(self, made: dict, converters: dict) -> None:
        """Take the mana of the unused sources from the board as it is read
        now: ``made``, with what the ``converters`` make of it beside the mana
        floating (converted_mana), which can only be spent as mana.

        A converter with no {T} (Three Tree Mascot: "{1}: Add one mana of any
        color. Activate only once each turn.") gives any colour that it makes
        to one mana that pays for it, of those the one of the fewest colours
        (``mana_to_turn``; for the spell paid for, _turned_for), floating mana
        first. The ability is used once that mana is spent, and
        turns none after it that turn; a mana not spent was never turned, so
        each reading chooses again, and it pays for the others in its own
        colours alone (low). One such card is read: two out at once are not
        read right (no deck's goldfish has two: Hatchery Sliver's copy of one
        is not modelled)."""
        before = self.conversions.turned if self.conversions else {}
        own = {id(turn.mana): turn.own for turn in before.values() if turn}
        floating = [own.get(id(atom), atom) for atom in self.sources
                    if (source := atom_source_id(atom)) is None or source in self.tapped]
        payers, turned, left = {}, {}, set()
        if converters:
            payers = conversion_payers(made, converters, floating,
                                       self.conversions.payers if self.conversions else {}, self.tapped)
            left.update(map(id, self.sources))
        mana = floating + [atom for atoms in converted_mana(made, converters, payers).values() for atom in atoms]
        for card, (converts, _) in converters.items():
            if converts.taps:
                continue
            if card in before:
                last = before[card]
                if last is None or id(last.mana) not in left and (
                        (source := atom_source_id(last.own)) is None or source in self.tapped):
                    turned[card] = None
                    continue
            i = mana_to_turn(mana, converts)
            if i is not None:
                turned[card] = turned_mana(mana[i], converts)
                mana[i] = turned[card].mana
        self.sources = tuple(mana)
        self.conversions = Conversions(made, converters, payers, turned) if converters else None
        counts = Counter(map(atom_source_id, mana))
        if gains := {source: n for source, n in counts.items()
                     if source is not None and n > self.credited.get(source, 0)}:
            self.added += sum(n - self.credited.get(source, 0) for source, n in gains.items())
            self.credited = {**self.credited, **gains}

    def after_combat(self) -> "GoldfishManaPool":
        """The same pool once combat is over (``post_combat``)."""
        return self._derived(self.sources, post_combat=True)

    def lasting(self) -> "GoldfishManaPool":
        """The end of the turn's pool: its lasting mana (one-shot mana not
        spent is kept for a later turn, and pays for nothing now)."""
        pool = self.without(lambda atom: not getattr(atom, "once", False))
        pool.lasting_only = True
        return pool

    def rank(self, atom) -> float:
        """The spend preference of one mana (the class docstring)."""
        sid = atom_source_id(atom)
        if sid is None or sid in self.tapped:
            return 0
        order = getattr(atom, "order", 0)
        if order >= 2:
            return 1 if self.post_combat else order + 1
        if order == 1:
            return 2
        return 1.5 if getattr(atom, "reserve", False) else 1

    def breadth(self, i: int, one_colour: bool) -> float:
        """What spending the mana at ``i`` gives up, of two of a rank: the
        colours it could be; one in a ``one_colour`` activation."""
        return 1 if one_colour else len(self.sources[i])

    def paying_for(self, spell: str | None) -> "GoldfishManaPool":
        """The pool as it pays for ``spell``, or for an ability (None): itself
        with no mana for one kind of spell in it, else a PayingPool, whose
        payments leave this pool's mana. Kept while the mana stands, as
        ``answers`` is."""
        sources, tapped, post_combat, limits, views = self.views
        if sources is not self.sources or tapped is not self.tapped or post_combat is not self.post_combat:
            limits = [limit for atom in self.sources if (limit := getattr(atom, "limit", None))]
            views = {}
            self.views = (self.sources, self.tapped, self.post_combat, limits, views)
        if not limits:
            return self
        kind = tuple([spell in limit.spells for limit in limits])
        if kind not in views:
            views[kind] = PayingPool(self._turned_for(spell), spell)
        return views[kind]

    def _turned_for(self, spell: str | None) -> "GoldfishManaPool":
        """The pool with the mana that a card with no {T} turns (convert)
        chosen by the colours that each has for ``spell``, or an ability."""
        pool = self
        for card, turn in self.conversions.turned.items() if self.conversions else ():
            held = next((i for i, atom in enumerate(self.sources) if turn and atom is turn.mana), None)
            if held is None:
                continue
            mana, converts = [*pool.sources], self.conversions.converters[card].converts
            mana[held] = turn.own
            i = mana_to_turn(mana, converts, lambda atom: atom.limit.others if atom.limit
                             and spell not in atom.limit.spells else atom)
            if i != held:
                other = turned_mana(mana[i], converts)
                mana[i] = other.mana
                pool = pool._derived(mana)
                pool.conversions = pool.conversions._replace(turned={**pool.conversions.turned, card: other})
        return pool

    def can_cast(self, pips: dict) -> bool:
        """Whether some payment of ``pips`` exists, whichever ``pay`` prefers."""
        colours = coloured_pips(pips)
        need = len(colours) + pips.get("generic", 0)
        return need == 0 or (self.total >= need and self._any_payment(colours, need)[1] is not None)

    def pay(self, pips: dict, keep=()) -> "GoldfishManaPool | None":
        """The pool a payment of ``pips`` leaves, or None when none can pay.

        ``keep``: requirements the pool left must still pay, each a list of
        costs any one of which keeps it (a held activation, a gate with each
        of its lines). The payment and the requirements are checked jointly:
        the preferred payment when it keeps them, else the most preferred of
        every payment (_payments) that keeps them all; None when none does.
        """
        payment = self._allocate(pips)
        if payment is None:
            return None
        first = self._after(*payment)
        if self._keeps(first, keep):
            return first
        # A requirement paid together with the payment from this pool: a
        # payment that keeps it exists only if both can be paid at once.
        if not all(any((self.whole or self).can_cast(combine_mana_costs([pips, cost])) for cost in costs)
                   for costs in keep):
            return None
        for used, pinned in self._payments(pips):
            option = self._after(used, pinned)
            if self._keeps(option, keep):
                return option
        return None

    @staticmethod
    def _keeps(pool: "GoldfishManaPool", keep) -> bool:
        return all(any(pool.can_cast(cost) for cost in costs) for costs in keep)

    def _after(self, used: set, pinned: dict) -> "GoldfishManaPool":
        """The pool a payment (the mana at ``used``, the one-colour
        activations it made in ``pinned``) leaves."""
        atoms = self.sources
        sids = {atom_source_id(atoms[i]) for i in used} - {None}
        tapping = {atom_source_id(atoms[i]) for i in used if getattr(atoms[i], "taps", False)} - {None}
        pool = self._derived(self._left(used, pinned), self.tapped | sids, self.tapping | tapping)
        if pinned and self.conversions and self.conversions.turned:
            # The mana a card with no {T} turned was one of that activation's (convert).
            pool.conversions = self.conversions._replace(turned={
                card: turn and turn.own.group in pinned and turn._replace(
                    own=retag(turn.own, turn.own & {pinned[turn.own.group]})) or turn
                for card, turn in self.conversions.turned.items()})
        return pool

    def _groups(self, indices) -> dict:
        """The one-colour activations among ``indices`` that could make more
        than one colour: {group: the colours its mana could be}."""
        groups: dict = {}
        for i in indices:
            group = getattr(self.sources[i], "group", None)
            if group is not None:
                groups.setdefault(group, set()).update(self.sources[i])
        return {group: union for group, union in groups.items() if len(union) > 1}

    def _allocate(self, pips: dict):
        """The preferred exact payment of ``pips``: (mana indices used,
        {one-colour activation: its colour}) or None. A payment is found
        whenever one exists (pips matched to mana by augmenting paths, each
        one-colour activation tried unused and at each colour). Creatures
        that could attack are allowed only when needed: the fewest, then the
        least combat, then the fewest one-shot sources; one-shot sources
        likewise."""
        colours = coloured_pips(pips)
        need = len(colours) + pips.get("generic", 0)
        if self.total < need:
            return None
        if need == 0:
            return set(), {}
        by_source, first = self._any_payment(colours, need)
        if first is None:
            return None
        free, once, creatures = [], [], []
        for sid, indices in by_source.items():
            rank = self.rank(self.sources[indices[0]])
            (free if rank < 2 else once if rank == 2 else creatures).append(sid)
        if not (once or creatures):
            # With no one-shot source and no creature that could attack,
            # ``free`` is every source in the same order: the searches below
            # would each be this one again.
            return first
        combat = {sid: self.rank(self.sources[by_source[sid][0]]) for sid in creatures}

        def fewest_once(chosen):
            for count in range(len(once) + 1):
                for picked in itertools.combinations(once, count):
                    payment = self._payment(colours, need, by_source, free + list(picked) + list(chosen))
                    if payment is not None:
                        return count, payment
            return None

        for size in range(len(creatures) + 1):
            best = None
            ordered = sorted(itertools.combinations(sorted(creatures, key=lambda s: combat[s]), size),
                             key=lambda c: sum(combat[s] for s in c))
            for chosen in ordered:
                key = sum(combat[s] for s in chosen)
                if best is not None and key > best[0]:
                    break
                if self._payment(colours, need, by_source, free + once + list(chosen)) is None:
                    continue
                count, payment = fewest_once(chosen)
                # Equal combat given up: the fewest one-shot sources.
                if best is None or count < best[1]:
                    best = (key, count, payment)
            if best is not None:
                return best[2]
        return None

    def _any_payment(self, colours: list, need: int) -> tuple:
        """(the indices of each source's mana, the payment _payment finds with
        every source allowed or None). The same question of the same mana gets
        the same answer (``answers``), which no caller changes."""
        sources, tapped, post_combat, by_source, found = self.answers
        if sources is not self.sources or tapped is not self.tapped or post_combat is not self.post_combat:
            by_source, found = {}, {}
            for index, atom in enumerate(self.sources):
                by_source.setdefault(atom_source_id(atom), []).append(index)
            self.answers = (self.sources, self.tapped, self.post_combat, by_source, found)
        cost = (need, *colours)
        if cost not in found:
            found[cost] = self._payment(colours, need, by_source, list(by_source))
        return by_source, found[cost]

    def _left(self, used: set, pinned: dict) -> list:
        """The mana a payment leaves. A one-colour activation that paid is
        that colour; its mana that colour does not make is not made
        (Nykthos: each colour its own devotion)."""
        left = []
        for i, atom in enumerate(self.sources):
            if i in used:
                continue
            group = getattr(atom, "group", None)
            if group in pinned:
                if pinned[group] not in atom:
                    continue
                if len(atom) > 1:
                    atom = retag(atom, frozenset({pinned[group]}))
            left.append(atom)
        return left

    def _payment(self, colours: list, need: int, by_source: dict, allowed: list):
        """(mana indices, {one-colour activation: colour}) paying ``colours``
        and the generic rest from the sources in ``allowed``, or None."""
        return self._match(colours, need, [i for sid in allowed for i in by_source[sid]])

    def _match(self, colours: list, need: int, indices: list):
        """The cheapest payment of ``colours`` (coloured_pips: a colour, or a
        hybrid symbol either of whose colours pays it) and ``need`` mana in
        all from the mana at ``indices``: (mana indices, {one-colour
        activation: the colour it is made as}), or None. Each one-colour activation is tried
        unused first, then at each colour, the one that makes the most first
        (then the colour the rest of the mana makes least)."""
        atoms = self.sources
        if len(indices) < need:
            return None
        groups = self._groups(indices)

        def colour_order(group):
            members = [i for i in indices if getattr(atoms[i], "group", None) == group]
            others = [i for i in indices if getattr(atoms[i], "group", None) != group]
            return [None] + sorted(groups[group], key=lambda c: (
                -sum(1 for i in members if c in atoms[i]), sum(1 for i in others if c in atoms[i]), c))

        group_ids = list(groups)
        for choice in itertools.product(*[colour_order(g) for g in group_ids]):
            chosen = dict(zip(group_ids, choice))

            def colours_of(i, chosen=chosen):
                group = getattr(atoms[i], "group", None)
                if group in chosen:
                    return frozenset({chosen[group]})
                return atoms[i]

            def cost(i):
                one_colour = bool(chosen) and getattr(atoms[i], "group", None) in chosen
                return (self.rank(atoms[i]), self.breadth(i, one_colour), i)

            # An unused activation makes nothing here; one made as a colour
            # makes the mana that colour makes.
            usable = [i for i in indices
                      if not chosen or getattr(atoms[i], "group", None) not in chosen
                      or (chosen[getattr(atoms[i], "group", None)] is not None
                          and chosen[getattr(atoms[i], "group", None)] in atoms[i])]
            if len(usable) < need:
                continue
            order = sorted(usable, key=cost)
            pips = colours if len(colours) < 2 else sorted(
                colours, key=lambda c: sum(1 for i in usable if pip_pays(c, colours_of(i))))
            match: dict = {}

            def augment(p, seen):
                for i in order:
                    if pip_pays(pips[p], colours_of(i)) and i not in seen:
                        seen.add(i)
                        if i not in match or augment(match[i], seen):
                            match[i] = p
                            return True
                return False

            if not all(augment(p, set()) for p in range(len(pips))):
                continue
            used = set(match)
            # Generic: mana of sources this payment already uses first, then
            # the cheapest.
            using = {atom_source_id(atoms[i]) for i in used}
            rest = sorted((i for i in usable if i not in used),
                          key=lambda i: (atom_source_id(atoms[i]) not in using, cost(i)))
            generic = need - len(pips)
            if len(rest) < generic:
                continue
            used |= set(rest[:generic])
            touched = {getattr(atoms[i], "group", None) for i in used}
            pinned = {group: colour for group, colour in chosen.items()
                      if colour is not None and group in touched}
            if any(colour is not None and group not in touched for group, colour in chosen.items()):
                continue  # made as a colour but not used: the unused trial covers it
            return used, pinned
        return None

    def _payments(self, pips: dict):
        """Every payment of ``pips`` that leaves a different pool, most
        preferred first (fewest creatures that could attack, least combat,
        fewest one-shot sources, lowest ranks, narrowest colours): mana of one
        rank and colours is interchangeable (a source's mana together), and
        each one-colour activation is unused or made as each colour it can
        make, paying any number of the mana it makes."""
        colours = coloured_pips(pips)
        need = len(colours) + pips.get("generic", 0)
        atoms = self.sources
        groups = self._groups(range(len(atoms)))
        kinds: dict = {}
        members: dict = {}
        for i, atom in enumerate(atoms):
            group = getattr(atom, "group", None)
            if group in groups:
                members.setdefault(group, []).append(i)
                continue
            rank = self.rank(atom)
            own = atom_source_id(atom) if rank >= 2 else None  # counted per source
            limit = getattr(atom, "limit", None)
            kinds.setdefault((rank, self.breadth(i, False), tuple(sorted(atom)), own, limit), []).append(i)
        for key in kinds:
            sizes = Counter(atom_source_id(atoms[i]) for i in kinds[key])
            kinds[key].sort(key=lambda i: (atom_source_id(atoms[i]) not in self.tapped,
                                           getattr(atoms[i], "taps", False),
                                           -sizes[atom_source_id(atoms[i])], i))
        items = [("kind", key, len(kinds[key])) for key in sorted(kinds, key=lambda k: k[:3])]
        for group in groups:
            made = {c: [i for i in members[group] if c in atoms[i]] for c in sorted(groups[group])}
            items.append(("group", group, made))
        room = []
        for item in items:
            room.append(item[2] if item[0] == "kind" else max(len(v) for v in item[2].values()))
        room = [sum(room[pos:]) for pos in range(len(items))] + [0]
        found = []

        def walk(pos: int, left: int, picks: list) -> None:
            if left == 0:
                found.append(list(picks))
                return
            if pos == len(items) or room[pos] < left:
                return
            item = items[pos]
            if item[0] == "kind":
                for n in range(min(item[2], left), -1, -1):
                    walk(pos + 1, left - n, picks + ([(item, n)] if n else []))
            else:
                walk(pos + 1, left, picks)
                for colour, made in item[2].items():
                    for n in range(1, min(len(made), left) + 1):
                        walk(pos + 1, left - n, picks + [(item, (colour, n))])

        walk(0, need, [])
        candidates = []
        for picks in found:
            used, pinned, mana = set(), {}, []
            for item, pick in picks:
                if item[0] == "kind":
                    chosen = kinds[item[1]][:pick]
                    used.update(chosen)
                    mana += [atoms[i] for i in chosen]
                else:
                    colour, n = pick
                    chosen = item[2][colour][:n]
                    used.update(chosen)
                    pinned[item[1]] = colour
                    mana += [frozenset({colour})] * n
            candidates.append((self._preference(used), len(candidates), used, pinned, mana))
        candidates.sort(key=lambda c: c[:2])
        for _, _, used, pinned, mana in candidates:
            if _plain_payable(mana, colours):
                yield used, pinned

    def _preference(self, used) -> tuple:
        """The order of preference of a payment (the class docstring)."""
        ranks: dict = {}
        for i in used:
            sid = atom_source_id(self.sources[i])
            if sid is not None and sid not in self.tapped:
                ranks[sid] = max(ranks.get(sid, 0), self.rank(self.sources[i]))
        creatures = [rank for rank in ranks.values() if rank > 2]
        return (len(creatures), sum(creatures), sum(1 for rank in ranks.values() if rank == 2),
                sum(self.rank(self.sources[i]) for i in used),
                sum(self.breadth(i, getattr(self.sources[i], "group", None) is not None) for i in used))


class PayingPool(GoldfishManaPool):
    """The mana of a pool (``whole``) as it may pay for one spell, or for an
    ability (GoldfishManaPool.paying_for): a mana for one kind of spell is all
    it can be for a spell of that kind, and for any other what its card makes
    for any, or not there (Limit). A payment leaves the whole pool's mana, and
    settles what the card was tapped for: for that kind, the rest of its mana
    is for that kind alone; for anything else, the rest is what it makes for
    any (Eldrazi Temple's other {C} is not made).

    Which mana of a rank a payment prefers, in one place (``breadth``): what it
    gives up is all that the mana could still pay for, whatever it pays for
    now, so the Cavern of Souls counts every colour it makes for its kind also
    where it pays {C}. ``limits`` adds to that, by place in the whole pool:
      - of as many colours a limited mana goes first, for any spell: the one
        kept in its place pays for all that it would, and more;
      - a card with mana for its kind alone (Eldrazi Temple's second {C},
        Hydro-Channeler) gives that mana up to pay for anything else, so it
        pays for that after all the other mana of its rank.
    Which creature that could attack gives its mana up is settled before that,
    by its combat, and of equal combat by its place on the battlefield
    (_allocate); only where the payment that this takes leaves too little for
    a cost to be kept does ``breadth`` settle that tie too (_preference). The
    order is a preference and no search over the spells still to be paid: a
    mana kept for its kind can be one that the next spell, of another, cannot
    use, and one spent on another spell can be one that the next needs."""

    def __init__(self, whole: GoldfishManaPool, spell: str | None):
        limited = [(i, limit) for i, atom in enumerate(whole.sources) if (limit := getattr(atom, "limit", None))]
        alone = {limit.activation for _, limit in limited if not limit.others}
        sources, self.limits = list(whole.sources), {}
        for i, limit in limited:
            self.limits[i] = -0.25
            if spell in limit.spells:
                continue
            if limit.others:
                sources[i] = retag(sources[i], limit.others)
                if limit.activation in alone:
                    self.limits[i] = 10
            else:
                sources[i] = None
        self.places = [i for i, atom in enumerate(sources) if atom is not None]
        sources = [sources[i] for i in self.places]
        super().__init__(sources, whole.tapped, whole.added, whole.post_combat, whole.turn)
        self.whole, self.spell = whole, spell

    def breadth(self, i: int, one_colour: bool) -> float:
        place = self.places[i]
        return (1 if one_colour else len(self.whole.sources[place])) + self.limits.get(place, 0)

    def _after(self, used: set, pinned: dict) -> GoldfishManaPool:
        pool = self.whole._after({self.places[i] for i in used}, pinned)
        limits = [limit for i in used if (limit := getattr(self.sources[i], "limit", None))]
        if limits:
            tapped_for = {limit.activation: self.spell in limit.spells for limit in limits}
            pool.sources = tuple([left for atom in pool.sources for left in self._settled(atom, tapped_for)])
        return pool

    @staticmethod
    def _settled(atom, tapped_for: dict) -> tuple:
        """A mana left by a payment, by what its card was ``tapped_for``: its
        kind of spell or not."""
        limit = getattr(atom, "limit", None)
        if limit is None or limit.activation not in tapped_for:
            return (atom,)
        if tapped_for[limit.activation]:
            return (retag(atom, atom, limit=limit._replace(others=frozenset())),)
        return (retag(atom, limit.others, limit=None),) if limit.others else ()


def pip_pays(pip, colours) -> bool:
    """Whether one mana that can be any of ``colours`` pays a coloured pip of
    a cost (coloured_pips): a colour ("G"), or a two-colour hybrid symbol as
    the set of its colours (frozenset({"G", "W"})), which either colour pays."""
    return bool(pip & colours) if isinstance(pip, frozenset) else pip in colours


def coloured_pips(pips: dict) -> list:
    """The coloured pips of a cost (parse_generic_mana_cost), one per symbol:
    each colour and {C}, then each two-colour hybrid symbol as the set of its
    colours (pip_pays)."""
    return [colour for colour in COLOR_SYMBOLS for _ in range(pips.get(colour, 0))] + list(pips.get("hybrid", ()))


def _plain_payable(mana: list, colours: list) -> bool:
    """Whether these mana (each paying one of its colours) pay ``colours``
    (coloured_pips), the rest generic: augmenting-path matching."""
    match: dict = {}

    def augment(p, seen):
        for j, colour_set in enumerate(mana):
            if pip_pays(colours[p], colour_set) and j not in seen:
                seen.add(j)
                if j not in match or augment(match[j], seen):
                    match[j] = p
                    return True
        return False

    return len(mana) >= len(colours) and all(augment(p, set()) for p in range(len(colours)))


def atom_source_id(atom):
    """The id of the permanent record a mana comes from (None for mana with no
    source: floating mana, and mana in tests)."""
    source = getattr(atom, "source", None)
    return None if source is None else id(source)


def retag(atom, colours: frozenset, **tags):
    """The same mana (source, order, one-shot, group, reserve, taps, limit) with
    other colours, and with other ``tags``."""
    mana = ManaAtom(colours)
    for key in ("source", "order", "once", "group", "reserve", "taps", "limit"):
        setattr(mana, key, tags.get(key, getattr(atom, key, getattr(ManaAtom, key))))
    return mana


def floated(atom):
    """Mana already made before the turn's pool is built (a Saga tapped as
    it leaves, lands tapped before an entering land takes them): it has no
    source left to tap, so it is floating mana (GoldfishManaPool.rank 0)."""
    mana = retag(atom, frozenset(atom))
    mana.source = None
    return mana


SUMMED_COST_KEYS = frozenset(("generic", "W", "U", "B", "R", "G", "C", "total"))


def combine_mana_costs(costs: list[dict]) -> dict:
    """Sum a list of pip-cost dicts into one combined cost.

    Used to build a synthetic mana cost for casting multiple combo pieces in one turn.
    Drops the X count: an X piece comes in already priced (extract_combo_lines:
    at its line's minX, else at X = 0). Keeps every two-colour hybrid pip
    (``hybrid``, present only when one of the costs holds one).
    """
    combined = {
        "generic": 0, "W": 0, "U": 0, "B": 0, "R": 0, "G": 0, "C": 0, "total": 0, "X": 0,
    }
    for cost in costs:
        # Only the counts above 0 are added: most are 0, or absent.
        for key, count in cost.items():
            if count and key in SUMMED_COST_KEYS:
                combined[key] += count
        if cost.get("hybrid"):
            combined.setdefault("hybrid", []).extend(cost["hybrid"])
    return combined


def x_spell_cost(cost: dict, x: int) -> dict:
    """An X spell's cost with X paid: each {X} adds x generic mana."""
    paid = dict(cost)
    paid["generic"] += x * cost["X"]
    paid["total"] += x * cost["X"]
    return paid


def spell_has_creature_type(word: str, profile: dict, every_type: bool) -> bool:
    """Whether a spell has a creature type, read by its front face: the type
    in its type line (a kindred spell's too), a changeling (every creature
    type), or, while Maskwood Nexus is out (``every_type``), any creature
    spell."""
    front = type_words(profile["typeLine"].split(" // ")[0])
    return word in front or profile["changeling"] or (every_type and "Creature" in front)


def spell_matches_reducer(entry: dict, profile: dict, every_type: bool = False) -> bool:
    """Whether a SPELL_COST_REDUCERS entry's filter matches a spell, read by
    its front face: ``spells`` (SPELL_COST_REDUCER_FILTERS) and, when given,
    ``creatureType`` (spell_has_creature_type); both must hold."""
    front = type_words(profile["typeLine"].split(" // ")[0])
    spells = entry.get("spells")
    if spells is not None:
        if spells == "noncreature":
            matched = "Creature" not in front
        elif spells in ("creature", "artifact"):
            matched = spells.capitalize() in front
        elif spells in SPELL_COST_REDUCER_COLOURS:
            matched = SPELL_COST_REDUCER_COLOURS[spells] in profile["colors"]
        elif spells == "colourless":
            matched = profile["isColorless"]
        elif spells == "colourless7":
            matched = profile["isColorless"] and profile["cmc"] >= 7
        elif spells == "x":
            matched = profile["manaCost"]["X"] > 0
        elif spells == "instantSorcery":
            matched = "Instant" in front or "Sorcery" in front
        elif spells == "nonartifact":
            matched = "Artifact" not in front
        else:
            raise ValueError(f"SPELL_COST_REDUCERS: unknown filter {spells!r}")
        if not matched:
            return False
    word = entry.get("creatureType")
    return word is None or spell_has_creature_type(word, profile, every_type)


def spell_cost_reduction(config: dict | None, profile: dict, permanents: list[dict],
                         commander_name: str | None = None, profiles: dict | None = None,
                         state: dict | None = None) -> dict:
    """The mana SPELL_COST_REDUCERS takes off a spell cast now, per kind:
    ``generic`` and each colour (``{}`` for a deck with no entry or nothing
    taken). Each reducer counts once per copy on the battlefield
    (``permanents``, which hold the lands too: put_land_onto_battlefield
    records a land there and in the lands' list, which is not read, so Eye
    of Ugin counts once); an entry marked "commandZone" counts once while it
    is the commander and not on the battlefield; an entry marked "other"
    never reduces itself. Step 2: a "firstEachTurn" entry takes nothing once
    a spell of its filter was cast this turn (``state["castThisTurn"]``); a
    "perCounter" amount is the counters its card holds
    (``state["counters"]``); a "self" entry reduces only its own card, cast
    from the hand, by an amount read off ``permanents`` (``profiles`` for
    their type lines, power and mana value; ``state["tokenPower"]``, the
    token power the deck's token engine records, for The Great Henge); a
    "free" entry takes nothing (the cast loop chooses its {0} cast). Step
    3: an "affinity" entry takes 1 generic per permanent it counts
    (affinity_count) off its own card ("self", cast from the hand or the
    command zone) and, with a "spells" filter, off each spell the filter
    matches while its card is on the battlefield; a "convoke" or "improvise"
    entry takes nothing (tap_payments pays with the permanents it taps). An
    entry that reads ``profiles`` or ``state`` stops the call without them."""
    if config is None or not config["reducers"]:
        return {}
    # Nothing is taken off with no reducer on the battlefield, unless an entry
    # counts from elsewhere: a "self" entry on its own card, a "commandZone"
    # one on the commander. Every other entry below takes ``out[name]`` copies
    # of its amount. (Without ``profiles`` or ``state`` the loop decides: it
    # may have to stop the call.)
    reducers = config["reducers"]
    if (profiles is not None and state is not None
            and not any(record["name"] in reducers for record in permanents)
            and not reducers.get(profile["name"], {}).get("self")
            and not reducers.get(commander_name, {}).get("commandZone")):
        return {}
    out = Counter(record["name"] for record in permanents)
    every_type = any(out[name] for name in config.get("allCreatureTypes", ()))
    total: dict = {}
    for name, entry in sorted(config["reducers"].items()):
        amount = entry["amount"]
        if amount in ("free", "convoke", "improvise"):
            continue
        if amount == "affinity":
            if profiles is None:
                raise ValueError(f"SPELL_COST_REDUCERS {name}: its amount is read off the board; pass profiles")
            if (entry.get("self") and profile["name"] == name) or (
                    "spells" in entry and out[name] and spell_matches_reducer(entry, profile, every_type)):
                total["generic"] = total.get("generic", 0) + affinity_count(entry["count"], permanents, profiles,
                                                                             every_type)
            continue
        needs = entry.get("self") or entry.get("firstEachTurn") or amount == "perCounter"
        if needs and (profiles is None or state is None):
            raise ValueError(f"SPELL_COST_REDUCERS {name}: its amount is read off the board or the turn; "
                             "pass profiles and state")
        if entry.get("self"):
            if profile["name"] != name:
                continue
            total["generic"] = total.get("generic", 0) + self_reduction(amount, permanents, profiles, state)
            continue
        copies = out[name]
        if not copies and name == commander_name and entry.get("commandZone"):
            copies = 1
        if not copies or (entry.get("other") and profile["name"] == name):
            continue
        if not spell_matches_reducer(entry, profile, every_type):
            continue
        if entry.get("firstEachTurn") and entry["spells"] in state["castThisTurn"]:
            continue
        if amount == "perCounter":
            amount = state["counters"].get(name, 0)
        amount = amount if isinstance(amount, dict) else {"generic": amount}
        for kind, value in amount.items():
            total[kind] = total.get(kind, 0) + value * copies
    return total


def affinity_count(count: str, permanents: list[dict], profiles: dict, every_type: bool) -> int:
    """What an "affinity" entry counts on the goldfish battlefield
    (AFFINITY_COUNTS): "creatures" the creatures (creature_now: the
    battlefield face, a god only at its devotion); "Forest" the permanents
    with the land type (board_has_type, a type another land gives every land
    included); "Sliver" the creatures with the type, a changeling included,
    every creature while an allCreatureTypes card is out (``every_type``).
    Creature tokens are not records, so they are not counted."""
    if count == "Forest":
        granted = {profiles[p["name"]]["eachLandIs"] for p in permanents if p["kind"] == "land"} - {None}
        return sum(1 for record in permanents if board_has_type(record, "Forest", profiles, granted))
    creatures = [record for record in permanents if creature_now(profiles[record["name"]], permanents, profiles)]
    if count == "creatures" or every_type:
        return len(creatures)
    return sum(1 for record in creatures if board_has_type(record, "Sliver", profiles, set()))


def tap_eligible(record: dict, how: str, permanents: list[dict], profiles: dict, ready: set, in_pool: set) -> bool:
    """Whether convoke (``how`` "convoke") or improvise ("improvise") may
    tap a permanent on the goldfish battlefield for a spell cast now (owner
    decision 3): untapped; not one the attack test counts this turn
    (``ready``: the ids of ready_attackers); not one whose own mana is in
    the turn's pool (``in_pool``: the ids of the pool's sources); not one
    whose {T} the goldfish uses for something else later in the turn
    (``tapUsed``, build_goldfish_context: a token maker, an outlet, a land
    fetch, a combo-line member with a {T} ability or a ready piece, the hatch
    commander; the last two also on the turn they enter, a floor). Convoke: a
    creature (creature_now). Improvise: an artifact
    with no mana of its own, read by its battlefield face, the exclusions
    the rule for Urza's artifact mana uses (urza_eligible), an artifact
    creature only when the attack test leaves it out."""
    profile = profiles[record["name"]]
    if (record.get("tapped") or id(record) in ready or id(record) in in_pool
            or profile.get("tapUsed")):
        return False
    if how == "convoke":
        return creature_now(profile, permanents, profiles)
    return (record["kind"] != "land" and "Artifact" in profile["typeWords"] and not own_mana(record))


def tap_payments(config: dict | None, profile: dict, cost: dict, permanents: list[dict], profiles: dict,
                 turn: int, in_pool: set, tokens: tuple | None = None) -> list[tuple]:
    """Convoke and improvise (fleet step 3): the ways the permanents they
    may tap (tap_eligible) pay part of ``cost`` (the cost left after the
    reductions) for this spell, best first, each as (the cost left, the
    records tapped, the tokens tapped). A convoke spell (a "convoke" entry
    on its own card) taps creatures, each paying {1} or one mana of its
    colour, and ``tokens`` ((count, colour): the creature tokens made this
    turn the deck's convokeTokens lets it tap) the same way; an improvise
    spell (one an "improvise" entry's filter matches while its card is on
    the battlefield) taps artifacts, each paying {1}. Both pay toward X
    (``cost`` has the X paid). Each way taps as many permanents as the cost
    can use; the ways differ only in which coloured pips they cover, and
    the cast loop takes the first the pool can pay. [(cost, [], 0)] when
    nothing applies. Board order picks among permanents of one kind; tokens
    after the cards. Reading this changes nothing (record_spell_cost_cast
    taps them once the spell is paid)."""
    if config is None or not config["reducers"]:
        return [(cost, [], 0)]
    name = profile["name"]
    out = {record["name"] for record in permanents}
    every_type = bool(out & set(config.get("allCreatureTypes", ())))
    how = None
    entry = config["reducers"].get(name)
    if entry is not None and entry["amount"] == "convoke":
        how = "convoke"
    elif any(entry["amount"] == "improvise" and source in out and spell_matches_reducer(entry, profile, every_type)
             for source, entry in config["reducers"].items()):
        how = "improvise"
    if how is None:
        return [(cost, [], 0)]
    ready = {id(record) for record in ready_attackers(permanents, turn)}
    units = [(record, frozenset(profiles[record["name"]]["colors"]) if how == "convoke" else frozenset())
             for record in permanents if tap_eligible(record, how, permanents, profiles, ready, in_pool)]
    if how == "convoke" and tokens is not None:
        units += [(None, frozenset(tokens[1]))] * tokens[0]
    if not units or cost["total"] == 0:
        return [(cost, [], 0)]
    # Every reachable way to cover coloured pips (colour -> count), each with
    # the units it uses, by unit in order; the rest pay generic.
    ways = {(): ()}
    for index, (_, colours) in enumerate(units):
        for covered, used in list(ways.items()):
            have = dict(covered)
            for colour in sorted(colours & set("WUBRG")):
                if have.get(colour, 0) < cost[colour]:
                    key = tuple(sorted({**have, colour: have.get(colour, 0) + 1}.items()))
                    ways.setdefault(key, used + ((index, colour),))
    best = [key for key in ways
            if not any(other != key and all(dict(other).get(c, 0) >= n for c, n in key) for other in ways)]
    options = []
    for key in sorted(best, key=lambda key: (-sum(n for _, n in key), key)):
        coloured = ways[key]
        taken = {index for index, _ in coloured}
        generic_units = [index for index in range(len(units)) if index not in taken][:cost["generic"]]
        left = dict(cost)
        for _, colour in coloured:
            left[colour] -= 1
        left["generic"] -= len(generic_units)
        left["total"] -= len(coloured) + len(generic_units)
        chosen = sorted(taken | set(generic_units))
        records = [units[index][0] for index in chosen if units[index][0] is not None]
        options.append((left, records, sum(1 for index in chosen if units[index][0] is None)))
    return options


def self_reduction(amount: str, permanents: list[dict], profiles: dict, state: dict) -> int:
    """A "self" entry's generic amount, read off the battlefield:
    "noncreatureArtifactMV" the total mana value of the noncreature
    artifacts (each read by the face it is on the battlefield as, its
    typeWords: a modal card played as its land face is a land; a creature
    only as creature_now says, so a god below its devotion is none; an X
    card at X = 0, as its printed mana value); "greatestPower" the greatest
    power among the creatures (creature_now: the battlefield face, a god
    only at its devotion) among the
    creatures (printed power, `*` as 0, plus the X the creature was cast with,
    the record's xPaid) and the token power ``state`` holds (0 with no token
    engine or no token); counters, Equipment and anthems are not read."""
    if amount == "noncreatureArtifactMV":
        return sum(profiles[record["name"]]["cmc"] for record in permanents
                   if "Artifact" in profiles[record["name"]]["typeWords"]
                   and not creature_now(profiles[record["name"]], permanents, profiles))
    return max([state["tokenPower"]] + [
        profiles[record["name"]]["printedPower"] + record.get("xPaid", 0) for record in permanents
        if creature_now(profiles[record["name"]], permanents, profiles)])


def record_spell_cost_cast(config: dict | None, profile: dict, permanents: list[dict], state: dict,
                           tapped: tuple = ((), 0)) -> None:
    """After a spell is paid for (or cast for {0}): the "firstEachTurn"
    marks its filter sets in ``state["castThisTurn"]`` (any spell of that
    kind, the reducer's own cast and the commander's included), and, when
    it is the first of its kind this turn, the counters a "countersOnFirst"
    entry puts on its card if that card is on the battlefield (Zimone's
    trigger); step 3: the permanents convoke or improvise tapped for it
    (``tapped``: tap_payments' records and token count) are tapped, and
    the tokens counted as used this turn (``state["convokeTokens"]``).
    Reading a cost never changes these."""
    if config is None:
        return
    for record in tapped[0]:
        record["tapped"] = True
    state["convokeTokens"] = state.get("convokeTokens", 0) + tapped[1]
    on_board = {record["name"] for record in permanents}
    for name, entry in sorted(config["reducers"].items()):
        if not entry.get("firstEachTurn"):
            continue
        kind = entry["spells"]
        if kind in state["castThisTurn"] or not spell_matches_reducer({"spells": kind}, profile):
            continue
        if entry.get("countersOnFirst") and name in on_board:
            state["counters"][name] = state["counters"].get(name, 0) + entry["countersOnFirst"]
    for name, entry in sorted(config["reducers"].items()):
        if entry.get("firstEachTurn") and spell_matches_reducer({"spells": entry["spells"]}, profile):
            state["castThisTurn"].add(entry["spells"])


def free_cast_eligible(entry: dict, profile: dict, cost: dict) -> bool:
    """Whether Darksteel Monolith's {0} may go to this spell: the entry's
    filter matches it (colourless), it has no {X} (its X would be 0) and
    the cost the goldfish would pay is above {0} (one the reductions make
    free keeps the use)."""
    return spell_matches_reducer(entry, profile) and not profile["manaCost"]["X"] and cost["total"] > 0


def free_cast_pick(entry: dict, options: list[tuple]) -> str | None:
    """Darksteel Monolith's pick (decision 5): among ``options``, (name,
    profile, the cost the goldfish would pay now) for spells in the hand
    the cast loop may cast, the dearest eligible one (free_cast_eligible):
    by that cost, then mana value, then name. None when there is none."""
    eligible = [(cost["total"], profile["cmc"], name) for name, profile, cost in options
                if free_cast_eligible(entry, profile, cost)]
    return max(eligible)[2] if eligible else None


def reduced_cost(cost: dict, reduction: dict) -> dict:
    """A spell's cost less ``reduction`` (spell_cost_reduction's mapping):
    generic mana off the generic part and a colour's mana off that colour's
    pips, each never below zero; {C} and hybrid pips stay (CR 601.2f;
    Morophon reduces only coloured mana). The cost itself when nothing is
    taken."""
    paid = dict(cost)
    taken = 0
    for kind in ("generic", "W", "U", "B", "R", "G"):
        part = min(reduction.get(kind, 0), cost[kind])
        if part > 0:
            paid[kind] -= part
            taken += part
    if not taken:
        return cost
    paid["total"] -= taken
    return paid


def x_cast_profile(profile: dict, x: int, commander_casts: int) -> dict:
    """The goldfish profile of an X spell cast with X paid.

    The mana cost is the printed cost with X paid, before any
    SPELL_COST_REDUCERS reduction (the payment takes that off: reduced_cost),
    so a spell's mana value on the stack (Saruman, the White Hand's amass)
    counts the X. A creature's combat and
    impact read mana value + X where build_goldfish_profile reads mana value
    (same cap of 8, same keyword bonus). X_SPELL_DRAW sets the cards drawn.
    Nothing else changes: the sort keys, cascade and the DEC-404 pip count
    still read the printed card.
    """
    cast = dict(profile)
    cast["manaCost"] = x_spell_cost(profile["manaCost"], x)
    cast["xPaid"] = x
    if "Creature" in profile["typeLine"]:
        mana_value = profile["cmc"] + x
        cast["combat"] += (mana_value_combat(mana_value)
                           - mana_value_combat(profile["cmc"]))
        if profile["isThreat"]:
            cast["impact"] += (mana_value_impact(mana_value)
                               - mana_value_impact(profile["cmc"]))
    if profile["name"] in X_SPELL_DRAW:
        _, draw = X_SPELL_DRAW[profile["name"]]
        cast["immediateDraw"] = draw(x, commander_casts)
    return cast


def extract_combo_lines(deck_data: dict, profiles: dict) -> list[dict]:
    """Parse winConditions[] entries with kind=='combo' into combo-line specs.

    Each combo line: {pieces: [name], costs: [pip_dict], startPiece: name | None,
    minX: {name: int}, alternatives: [name], readyPieces: [name], readyHaste:
    {static: [name], equip: {name: pip_dict}, instant: {name: pip_dict}},
    castFromHand: [name], needsCreature: int, extraCost: pip_dict | None};
    build_goldfish_context adds ``deliveries`` (combo_deliveries) and
    ``deckCards`` (the deck's size, for graveyard_size). The deck's
    winConditions are checked by gate_tags_lib.win_conditions_errors
    (validate_deck_json.py reports the same errors): the value and each
    entry's type, its keys (a closed list) and its combo-line fields, against
    the cards in ``profiles`` (gate_tags_lib.combo_line_cards: the decklist and
    the commander) with their front faces' type lines; a partner is refused by
    name. Any error raises ``ValueError`` naming the entry.

    A list in ``pieces`` (owner decision 27, 2026-11-25, decision 6) is a choice
    of one of its cards: the entry gives one line per choice
    (itertools.product over its list entries), each with the cards it chose
    from lists as ``alternatives``. An alternative is not a line member by that
    line (decision 6b, build_goldfish_context).

    The combo-line corrections' fields (decisions 1, 1b, 2 and 7), read by
    combo_line_costs and combo_deliveries: ``readyPieces``, pieces that count
    only once they have been on the battlefield since the turn began, else with
    one of the line's ``readyHaste`` sources; ``castFromHand``, pieces that
    count only when cast during the combo (never from the battlefield) and that
    the goldfish keeps in the hand (handOnlyPieces); ``needsCreature``, the
    number of other creatures the line needs on the battlefield to target
    (0: none); ``extraCost``, a mana cost added to the line's cost each time it
    is counted. A commander named as a piece is never supplied by a tutor or
    recursion card (combo_deliveries).

    ``startPiece`` is the optional piece the loop starts by casting (e.g. Sensei's
    Divining Top recast through Mystic Forge). In ``combo_line_costs`` it is free
    only if it was the last of the line's pieces to enter this turn; if it has been on
    the battlefield since an earlier turn its cost is paid again; if it entered this
    turn before a partner, or could only be put onto the battlefield (a tutor or
    recursion card that puts it there), the line is not ready that turn. A
    ``startPiece`` that is not one of the line's ``pieces`` named outside a list
    raises ``ValueError``.

    ``minX`` (owner-approved 2026-11-19, built 2026-11-21) maps a piece with {X} in its
    cost to the X it is priced at: the cheapest direct cast with which the line's listed
    pieces work (Walking Ballista beside Heliod, Sun-Crowned: 2; beside Mikaeus, the
    Unhallowed: 1). Its cost in ``costs`` is priced at that X (x_spell_cost: {X}{X} at
    X = 2 is 4 mana), and ``combo_line_costs`` takes the piece only from the hand, or
    through a card that puts it into the hand or lets it be cast from the graveyard
    (decision 5, 2026-11-24), cast at that X; never through one that puts it onto the
    battlefield or a bargained free cast (combo_deliveries). ``minX`` must be a mapping
    whose keys are cards the line's pieces name (in a list or not) exactly as the deck
    lists them (a face name is not the card's name) with {X} in their mana cost, and
    whose values are positive integers; a line priced from a list entry carries the
    minX of the card it chose only.
    """
    lines = []
    cards = {name: profile["typeLine"].split(" // ")[0] for name, profile in profiles.items()}
    x_cards = {name for name, profile in profiles.items() if profile["manaCost"]["X"]}
    win_conditions = deck_data.get("winConditions", [])
    errors = gate_tags_lib.win_conditions_errors(win_conditions, cards, x_cards, deck_data.get("partner"))
    if errors:
        messages = []
        for index, error in errors:
            wincon = None if index is None else win_conditions[index]
            title = f" {wincon.get('title')!r}" if isinstance(wincon, dict) else ""
            messages.append(f"winConditions{'' if index is None else f'[{index}]'}{title}: {error}")
        raise ValueError("; ".join(messages))
    for wincon in win_conditions:
        if wincon.get("kind") != "combo":
            continue
        haste = wincon.get("readyHaste", {})
        ready_haste = {"static": list(haste.get("static", [])),
                       **{kind: {name: parse_generic_mana_cost(cost, f"readyHaste {name}") for name, cost in haste.get(kind, {}).items()}
                          for kind in ("equip", "instant")}}
        entries = wincon["pieces"]
        for chosen in itertools.product(*(entry if isinstance(entry, list) else [entry] for entry in entries)):
            min_x = {piece: x for piece, x in wincon.get("minX", {}).items() if piece in chosen}
            lines.append({
                "pieces": list(chosen),
                "costs": [x_spell_cost(profiles[p]["manaCost"], min_x.get(p, 0)) for p in chosen],
                "startPiece": wincon.get("startPiece"),
                "minX": min_x,
                "alternatives": [piece for entry, piece in zip(entries, chosen) if isinstance(entry, list)],
                "readyPieces": list(wincon.get("readyPieces", [])),
                "readyHaste": ready_haste,
                "castFromHand": list(wincon.get("castFromHand", [])),
                "needsCreature": wincon.get("needsCreature", {}).get("count", 0),
                "extraCost": (parse_generic_mana_cost(wincon["extraCost"], f"extraCost of {wincon.get('title')!r}")
                              if "extraCost" in wincon else None),
            })
    return lines


# --- The combo checks' substitutes (owner-approved plan "combo checks, step 1",
# 2026-11-24) ---
#
# A substitute is a tutor or recursion card in hand that a combo check lets
# stand in for a missing piece. What it may supply, and what that costs, is
# read from the tags of its decklist entry (gate_tags_lib holds the
# vocabulary): rules B1-B10 of the plan. Where the missing piece is decides
# what can supply it (slice B of the combo-check plan, owner-approved
# 2026-12-22: Zone, card_zone, PIECE_SUPPLY below): a tutor finds it in the
# library, a recursion card returns it from the graveyard. In a deck with a combo or
# KEY_COMBOS line the goldfish casts no tutor or recursion card held for the
# checks from the hand on our turn (held_for_combo_checks, reservedPieces; a
# cascade can free-cast a permanent one), and on an opponent's only an instant
# that puts what it finds on top of the library (top_tutor_finds); one that
# none of its rules holds, a permanent with no reachable route to a piece, is
# cast like any other card (slice A of the plan). The combo checks read substitutes only from the hand, so a use
# that needs the card on the battlefield before this turn supplies nothing,
# even when the card was cast or a cascade put it there on an earlier turn.

# The modes that supply a piece this turn; every other mode supplies nothing
# (to_top: decision 1a, an instant is cast for the next draw instead,
# top_tutor_finds; to_graveyard: by itself nothing, it feeds a recursion card
# in the same hand, feeders_for; self, on_death, none: no credit).
TUTOR_CREDIT_MODES = frozenset({"to_hand", "split_hand_graveyard", "to_battlefield"})
RECURSION_CREDIT_MODES = frozenset({"to_battlefield", "to_hand", "cast_from_graveyard"})


class Zone(enum.Enum):
    """Where a card of the deck is, read from the goldfish's state at each
    check (card_zone): a card is in exactly one."""
    LIBRARY = "library"
    HAND = "hand"
    BATTLEFIELD = "battlefield"
    COMMAND_ZONE = "command zone"
    EXILE = "exile"
    GRAVEYARD = "graveyard"


class Supply(enum.Enum):
    """What a source can do for a missing piece, its mana apart: supply it,
    supply it only with a feeder paid too (feeders_for), supply it only while
    the graveyard holds the other cards its cost exiles
    (GRAVEYARD_CAST_PIECES), or not at all."""
    READY = "ready"
    WITH_FEEDER = "ready with a feeder"
    WITH_OTHER_CARDS = "ready with other cards to exile"
    NO = "no"


# The supply table (owner-approved 2026-12-22): (the zone a combo-line piece
# is in, the role that would supply it) -> Supply. The roles: a tutor or a
# recursion card in the hand, and "permission", another piece of the same line
# that lets cards be cast from the graveyard (GRAVEYARD_CAST_PIECES;
# owner-approved 2026-12-22). A piece in the hand or on
# the battlefield is not missing, so nothing supplies it; one on the
# battlefield as a land (a land, or the land face of a card) is missing,
# since a land never counts as a piece there, and nothing supplies it either.
# Nothing supplies the commander from the command zone.
PIECE_SUPPLY = {
    (Zone.LIBRARY, "tutor"): Supply.READY,
    (Zone.LIBRARY, "recursion"): Supply.WITH_FEEDER,
    (Zone.LIBRARY, "permission"): Supply.NO,
    (Zone.HAND, "tutor"): Supply.NO,
    (Zone.HAND, "recursion"): Supply.NO,
    (Zone.HAND, "permission"): Supply.NO,
    (Zone.BATTLEFIELD, "tutor"): Supply.NO,
    (Zone.BATTLEFIELD, "recursion"): Supply.NO,
    (Zone.BATTLEFIELD, "permission"): Supply.NO,
    (Zone.COMMAND_ZONE, "tutor"): Supply.NO,
    (Zone.COMMAND_ZONE, "recursion"): Supply.NO,
    (Zone.COMMAND_ZONE, "permission"): Supply.NO,
    (Zone.EXILE, "tutor"): Supply.NO,
    (Zone.EXILE, "recursion"): Supply.NO,
    (Zone.EXILE, "permission"): Supply.NO,
    (Zone.GRAVEYARD, "tutor"): Supply.NO,
    (Zone.GRAVEYARD, "recursion"): Supply.READY,
    (Zone.GRAVEYARD, "permission"): Supply.WITH_OTHER_CARDS,
}


# The roles that supply a piece without a card in the hand: their card is a
# piece of the line, counted as one (combo_line_costs).
ROLES_FROM_NO_CARD = frozenset(role for (_, role), supply in PIECE_SUPPLY.items()
                               if supply is Supply.WITH_OTHER_CARDS)


def piece_supply(zone: Zone, role: str) -> Supply:
    """What a source of ``role`` ("tutor", "recursion" or "permission") can do
    for a combo-line piece in ``zone`` (PIECE_SUPPLY)."""
    return PIECE_SUPPLY[zone, role]


# The combo-line pieces that let their own line cast cards from the graveyard
# (owner-approved 2026-12-22), each with the other cards the graveyard gives
# up for one such cast. A line that names one declares the permission by
# naming it. Underworld Breach: "Each nonland card in your graveyard has
# escape. The escape cost is equal to the card's mana cost plus exile three
# other cards from your graveyard." The rule covers every nonland card, so a
# card that covers fewer needs more than an entry here.
GRAVEYARD_CAST_PIECES = {"Underworld Breach": 3}


def graveyard_size(deck_cards: int, library: list[str], hand: list[str], permanents: list[dict],
                   exiled: set[str], commander_name: str = "") -> int:
    """How many cards the graveyard holds, by exclusion as card_zone reads
    it: the deck's ``deck_cards`` (the commander apart) less those in the
    library, the hand, on the battlefield (tokens and the commander are none
    of them) and in the exile an imprint fills. A card that went to exile any
    other way is counted: a spell that exiled itself as it resolved (Spirit
    Water Revival), so the count can read high."""
    out = sum(1 for permanent in permanents if permanent["name"] not in (commander_name, LOTUS_TOKEN))
    return deck_cards - len(library) - len(hand) - out - len(exiled)


def card_zone(name: str, library: list[str], hand: list[str], permanents: list[dict], exiled: set[str],
              commander_name: str = "") -> Zone:
    """The zone a card of the deck is in, read from the game as it stands:
    the library (the cards a mulligan, a cascade or a hatch put on the bottom
    are in the list), the hand, the battlefield (by any of its faces), exile
    (``exiled``: the cards an imprint took from the hand this game, whether or
    not the permanent that took them is still there), the command zone (the
    commander, when on no battlefield), else the graveyard. That last answer
    is by exclusion: right for a spell that resolved, a one-shot permanent
    used up, a permanent sacrificed to fetch a land (Sakura-Tribe Elder), a
    sacrificed land, a tempt's discarded hand and a land-sacrifice
    engine's mill. Two kinds of card that go to exile are read there too,
    which would read high were one a piece (no combo line names one): a spell
    that exiles itself as it resolves (such as Spirit Water Revival), and a
    warp card of scorched-orbit's, exiled at the end step (land_engine_leave,
    which does not add it to ``exiled``). A ping engine's draw-and-discard
    trigger (noCardTriggers; chain-ignition's Anthropological Mission) leaves
    there the card drawn, not the one a pilot would discard, which can read
    either way. compute_goldfish_section's method text states the same."""
    if name in library:
        return Zone.LIBRARY
    if name in hand:
        return Zone.HAND
    if any(permanent["name"] == name for permanent in permanents):
        return Zone.BATTLEFIELD
    if name in exiled:
        return Zone.EXILE
    return Zone.COMMAND_ZONE if name == commander_name else Zone.GRAVEYARD


# The pairing rule (owner-approved 2026-12-22, decisions 4 and 9): a tutor
# that puts what it finds into the graveyard (its "feeder") and a recursion
# card, both in the hand, supply one piece from the library together. How many
# cards one resolution puts there, and how many target cards a recursion card
# needs there, both 1 unless listed: Buried Alive finds "up to three creature
# cards"; Victimize chooses "two target creature cards", so Buried Alive can
# feed it and Entomb cannot.
FEEDER_FINDS = {"Buried Alive": 3}
RECURSION_TARGET_COUNT = {"Victimize": 2}


def feeders_for(piece: str, card: str, use: dict, tutor_meta: dict, profiles: dict,
                commander_name: str = "") -> list[dict]:
    """The deck's feeders that pair with the recursion card ``card`` to
    supply ``piece``: each an instant or sorcery whose tags put a card it
    finds into the graveyard (``feeds``, substitute_use), may find the piece,
    and finds as many cards as ``card`` needs there. As dicts: ``card``,
    ``cost`` (its use and the X paid), ``kinds`` (extra-cost objects), and,
    for a recursion card that needs more than the piece, ``others`` (the
    deck's other cards both cards' tags allow) of which the library must hold
    ``othersNeeded``."""
    needed = RECURSION_TARGET_COUNT.get(card, 1) - 1
    feeders = []
    for feeder, find in tutor_meta.items():
        if (feeder == card or not find["feeds"] or not substitute_allows(find, profiles[piece])
                or FEEDER_FINDS.get(feeder, 1) <= needed):
            continue
        others = frozenset(name for name, profile in profiles.items()
                           if name not in (piece, commander_name) and substitute_allows(find, profile)
                           and substitute_allows(use, profile)) if needed else frozenset()
        if len(others) >= needed:
            feeders.append({"card": feeder, "cost": combine_mana_costs([find["useCost"], x_paid(find, profiles[piece])]),
                            "kinds": (find["extra"],) if find["extra"] else (),
                            "others": others, "othersNeeded": needed})
    return feeders


# Beseech the Mirror, bargained, casts the card it finds free at mana value 4 or less.
BARGAIN_FREE_MV = 4
COST_KEYS = ("generic", "W", "U", "B", "R", "G", "C")
# The two-colour hybrid pips (parse_generic_mana_cost), one per pair.
HYBRID_PIPS = tuple(frozenset(pair.split("/")) for pair in gate_tags_lib.HYBRID_PAIRS)


def is_front_permanent(profile: dict) -> bool:
    """Whether a card's front face is a permanent (what it is in the hand,
    library and graveyard)."""
    return bool(profile["libraryTypeWords"] & gate_tags_lib.PERMANENT_TYPE_WORDS)


def is_front_instant_or_sorcery(profile: dict) -> bool:
    """Whether a card's front face is an instant or a sorcery."""
    return bool(profile["libraryTypeWords"] & {"Instant", "Sorcery"})


def substitute_use(entry: dict, role: str, profile: dict) -> dict:
    """One role ("tutor" or "recursion") of a decklist entry, as the combo
    checks read it (gate_tags_lib.entry_errors has checked its tags).

    ``useCost`` is what using the card costs (rule B4): its printed cost; with
    a ``*_cost`` tag, a card whose front face is a permanent pays its printed
    cost and that cost (it is cast, then used: Wishclaw Talisman {1}{B} + {1}),
    and any other card that cost instead (Step Through's wizardcycling {2}).
    ``abilityCost`` is the ``*_cost`` tag alone (a piece cast from the hand
    pays only it for its second use, rule B6). ``xCount`` is the {X} in the
    cost paid: each is paid as the piece's mana value. ``credits`` is false
    for a card that supplies nothing this turn: a land in hand (B2), a use
    that is ``later`` (decision 2a), and the modes outside
    TUTOR_CREDIT_MODES / RECURSION_CREDIT_MODES. ``feeds`` is true for an
    instant or sorcery tutor that puts what it finds into the graveyard this
    turn (Entomb, Buried Alive: feeders_for); a permanent one is cast as an
    ordinary card and feeds nothing (Goblin Engineer, decision 3).
    """
    printed = profile["manaCost"]
    ability = entry.get(f"{role}_cost")
    ability_cost = parse_generic_mana_cost(ability or "", f"{entry.get('name')} {role}_cost")
    front_permanent = is_front_permanent(profile)
    if ability is None:
        use_cost, x_count = printed, printed["X"]
    elif front_permanent:
        use_cost, x_count = combine_mana_costs([printed, ability_cost]), printed["X"] + ability_cost["X"]
    else:
        use_cost, x_count = ability_cost, ability_cost["X"]
    mv_cap = entry.get(f"{role}_mv_cap")
    targets = entry.get(f"{role}_targets")
    mode = entry.get(f"{role}_mode", "to_hand" if role == "tutor" else None)
    credit_modes = TUTOR_CREDIT_MODES if role == "tutor" else RECURSION_CREDIT_MODES
    return {
        "mode": mode,
        "targets": None if not targets or "any" in targets else frozenset(targets),
        "subtypes": frozenset(entry[f"{role}_subtypes"]) if f"{role}_subtypes" in entry else None,
        "colors": frozenset(entry[f"{role}_colors"]) if f"{role}_colors" in entry else None,
        "mvCap": mv_cap if type(mv_cap) is int else None,
        "mvExact": entry.get(f"{role}_mv_exact"),
        "mvOdd": bool(entry.get(f"{role}_mv_odd")),
        "extra": entry.get(f"{role}_extra_cost"),
        "bargain": role == "tutor" and bool(entry.get("tutor_free_cast_via_bargain")),
        "useCost": combine_mana_costs([use_cost]),
        "abilityCost": combine_mana_costs([ability_cost]),
        "xCount": x_count,
        "frontPermanent": front_permanent,
        "credits": (not profile["libraryLand"] and entry.get(f"{role}_timing") != "later"
                    and mode in credit_modes),
        "feeds": (role == "tutor" and mode == "to_graveyard" and is_front_instant_or_sorcery(profile)
                  and entry.get("tutor_timing") != "later"),
    }


def substitute_tables(deck_data: dict, profiles: dict, metadata: dict, deck_id: str = "") -> tuple[dict, dict]:
    """(tutors, recursion cards): name -> substitute_use, for every decklist
    entry with the ``tutor`` or ``recursion`` role whose card has a profile.

    Every entry's tags and roles are checked in every deck by
    gate_tags_lib.entry_errors, the check validate_deck_json.py also runs: an
    unknown field or a value outside its set, a role that is not a string or
    not one of gate_tags_lib.ROLES, a missing ``primary_role`` on a card whose
    front face is not a land (or not known), a tag without its role, a
    missing ``recursion_mode`` on a recursion entry whose front face is known
    and is not a land, in a deck with a
    ``kind: "combo"`` win condition (rule B9), or an "X" cap on a card that
    pays no {X}, raises ValueError naming the deck and the card. So does a
    to-graveyard tutor whose front face is neither a permanent nor an instant
    or sorcery (a type line missing or not recognised): it would otherwise be
    read as a feeder (feeders_for).
    """
    has_combo_line = any(wincon.get("kind") == "combo" for wincon in deck_data.get("winConditions") or [])
    tutors, recursion = {}, {}
    for entry in deck_data.get("decklist", []) or []:
        name = entry.get("name")
        meta = metadata.get(name)
        front = None if meta is None else ((meta.get("type_line") or "").split(" // ")[0],
                                           (meta.get("mana_cost") or "").split("//")[0].strip())
        errors = gate_tags_lib.entry_errors(entry, has_combo_line, front)
        if errors:
            raise ValueError(f"{deck_id}: {name}: " + "; ".join(errors))
        if name not in profiles:
            continue
        roles = {entry.get("primary_role"), entry.get("secondary_role")}
        if "tutor" in roles:
            if (entry.get("tutor_mode") == "to_graveyard" and not is_front_permanent(profiles[name])
                    and not is_front_instant_or_sorcery(profiles[name])):
                raise ValueError(f"{deck_id}: {name}: tutor_mode to_graveyard, but the type line "
                                 f"{profiles[name]['typeLine']!r} is no permanent, instant or sorcery")
            tutors[name] = substitute_use(entry, "tutor", profiles[name])
        if "recursion" in roles:
            recursion[name] = substitute_use(entry, "recursion", profiles[name])
    return tutors, recursion


def role_names(deck_data: dict, role: str) -> set[str]:
    """The decklist cards with ``role`` as their primary or secondary role."""
    return {entry["name"] for entry in deck_data.get("decklist", []) or []
            if entry.get("name") and role in (entry.get("primary_role"), entry.get("secondary_role"))}


def substitute_allows(use: dict, piece: dict) -> bool:
    """Whether a substitute's tags allow it to find or return ``piece`` (rule
    B1): its card types, subtypes (a Changeling card has every creature
    subtype) and colours (C: colourless) on the piece's front face, and its
    mana value caps on the printed mana value (``cmc``; X caps nothing)."""
    words = piece["libraryTypeWords"]
    if use["targets"] is not None and not any(target.capitalize() in words for target in use["targets"]):
        return False
    mana_value = piece["cmc"]
    if use["mvCap"] is not None and mana_value > use["mvCap"]:
        return False
    if use["mvExact"] is not None and mana_value != use["mvExact"]:
        return False
    if use["mvOdd"] and mana_value % 2 == 0:
        return False
    colors = piece["libraryColors"]
    if use["colors"] is not None and not any(
            (not colors) if color == "C" else color in colors for color in use["colors"]):
        return False
    if use["subtypes"] is not None and not any(
            subtype in words or (piece["libraryChangeling"] and subtype in gate_tags_lib.CREATURE_SUBTYPES)
            for subtype in use["subtypes"]):
        return False
    return True


def x_paid(use: dict, piece: dict) -> dict:
    """The X a substitute with {X} in the cost it pays spends: the piece's
    printed mana value per {X} (Whir of Invention, Agadeem's Awakening). It is
    not the piece's minX."""
    paid = piece["cmc"] * use["xCount"]
    return dict(combine_mana_costs([]), generic=paid, total=paid)


def combo_deliveries(line: dict, profiles: dict, tutor_meta: dict, recursion_meta: dict,
                     commander_name: str = "") -> dict:
    """For each piece of a combo line, every way a substitute can supply it
    when it is missing (rule B3), as dicts: ``card``, ``use``
    (substitute_use), ``role`` ("tutor", "recursion" or "permission": with the
    zone the piece is in, piece_supply says whether the option counts), ``route``,
    ``parts`` (the costs paid on top of the use:
    the X paid, and the piece when it is cast), ``kinds`` (extra-cost
    objects), ``feeders`` (feeders_for: a recursion card's, none for a tutor).

    - into the hand (a tutor, or Final Parting's hand half), or back to the
      hand or castable from the graveyard (a recursion card, decision 5): the
      piece is cast and paid, at its line's minX;
    - onto the battlefield (a tutor or a recursion card): only a permanent
      piece that is neither a minX piece, the line's startPiece nor one of its
      castFromHand pieces, not paid;
    - Beseech the Mirror bargained (``tutor_free_cast_via_bargain``): a piece
      of mana value 4 or less that is neither a minX piece nor a castFromHand
      piece, cast free, with one bargain object; its other route is the paid
      route to the hand;
    - cast from the graveyard under another piece of the same line
      (GRAVEYARD_CAST_PIECES, role "permission", route "graveyard"): a nonland
      piece, cast and paid at its line's minX. ``card`` is that other piece,
      which the line needs and pays for anyway; ``others`` is the number of
      other cards the cast exiles. Its own decklist tags are not read: they
      say what it supplies as a recursion card, to any line.

    The commander, named as a piece, is never supplied (owner decision 27,
    decision 1): it counts only on the battlefield.
    """
    deliveries = {}
    for piece, piece_cost in zip(line["pieces"], line["costs"]):
        profile = profiles[piece]
        start = piece == line["startPiece"]
        min_x = piece in line["minX"]
        cast_only = piece in line["castFromHand"]
        options = []
        for role, card, use in ([("tutor", *entry) for entry in tutor_meta.items()]
                                + [("recursion", *entry) for entry in recursion_meta.items()]):
            if piece == commander_name or not use["credits"] or not substitute_allows(use, profile):
                continue
            kinds = (use["extra"],) if use["extra"] else ()
            x_cost = x_paid(use, profile)
            option = {"card": card, "use": use, "role": role,
                      "feeders": (feeders_for(piece, card, use, tutor_meta, profiles, commander_name)
                                  if role == "recursion" else [])}
            if use["mode"] == "to_battlefield":
                if is_front_permanent(profile) and not start and not min_x and not cast_only:
                    options.append(dict(option, route="battlefield", parts=[x_cost], kinds=kinds))
                continue
            options.append(dict(option, route="hand", parts=[x_cost, piece_cost], kinds=kinds))
            if use["bargain"] and profile["cmc"] <= BARGAIN_FREE_MV and not min_x and not cast_only:
                options.append(dict(option, route="bargain", parts=[], kinds=kinds + ("bargain",)))
        if piece != commander_name and "Land" not in profile["libraryTypeWords"]:
            options += [{"card": card, "use": None, "role": "permission", "feeders": [], "route": "graveyard",
                         "parts": [piece_cost], "kinds": (), "others": GRAVEYARD_CAST_PIECES[card]}
                        for card in line["pieces"] if card in GRAVEYARD_CAST_PIECES and card != piece]
        deliveries[piece] = options
    return deliveries


def assembly_fetches(line: dict, profiles: dict, tutor_meta: dict,
                     min_x_pieces: frozenset = frozenset()) -> list[list[dict]]:
    """For each slot of an assembly line, every (tutor, member) fetch: a
    tutor that supplies a piece this turn and whose tags allow the member
    (onto the battlefield: a permanent member that is not in ``min_x_pieces``,
    the pieces every combo line of the deck naming them prices at a minimum
    X: it would enter with X = 0, where combo_deliveries refuses a minX
    piece line by line), as dicts: ``card``, ``use``,
    ``member``, ``cost`` (the tutor's use and the X paid; assembly never pays
    for the piece; Beseech the Mirror by its route to the hand), ``kinds``.
    A commander slot fills itself and fetches nothing."""
    fetches = []
    for slot in line["slots"]:
        options = []
        for member in [] if slot["isCommander"] else slot["members"]:
            profile = profiles[member]
            for card, use in tutor_meta.items():
                if not use["credits"] or not substitute_allows(use, profile):
                    continue
                if use["mode"] == "to_battlefield" and (not is_front_permanent(profile)
                                                        or member in min_x_pieces):
                    continue
                options.append({"card": card, "use": use, "member": member,
                                "cost": combine_mana_costs([use["useCost"], x_paid(use, profile)]),
                                "kinds": (use["extra"],) if use["extra"] else ()})
        fetches.append(options)
    return fetches


def x_members_refused(line: dict, profiles: dict, tutor_meta: dict,
                      min_x_pieces: frozenset = frozenset()) -> list[str]:
    """The members every combo line of the deck naming them prices at a
    minimum X (``min_x_pieces``) that a tutor putting cards onto the battlefield would
    fill a slot of ``line`` with if assembly_fetches did not refuse them
    (they would enter with X = 0): named in the deck's assembly methodology
    (combo_assembly_from_goldfish)."""
    return sorted({member for slot in line["slots"] if not slot["isCommander"] for member in slot["members"]
                   if member in min_x_pieces and is_front_permanent(profiles[member])
                   and any(use["credits"] and use["mode"] == "to_battlefield"
                           and substitute_allows(use, profiles[member]) for use in tutor_meta.values())})


# Which cards the goldfish holds in the hand for the combo checks (slices A
# and B of the combo-check plan, owner-approved 2026-12-22): route_cards says
# which tutor and recursion cards have a route a check can reach,
# held_for_combo_checks is the one
# rule for what is held. The paid mulligan's keep (mulliganKeep) reads the
# same routes; the cards an imprint never exiles stay defined by role
# (imprintKeep), and the land drop, the mulligan's land count and a cascade
# read handOnlyPieces.

def route_cards(combo_lines: list[dict], assembly_lines: list[dict], profiles: dict) -> frozenset:
    """The tutor and recursion cards with a reachable route to a piece (slice
    B, owner-approved 2026-12-22): a route the goldfish can make true.

    - A tutor whose tags let it take some piece of a combo line
      (``deliveries``, combo_deliveries) or some member of a table line
      (``fetches``, assembly_fetches) from the library.
    - A recursion card whose tags let it return some piece of a combo line
      that either is a one-shot permanent the goldfish uses up (``onceLeaves``:
      Lotus Petal), or that a feeder of the deck can pair with it for
      (feeders_for); that feeder too.

    A piece that is a spell the goldfish casts reaches the graveyard as well,
    and the supply table reads it there, but it makes no recursion card
    reachable (owner-approved: today only Pinnacle Monk returning Crackle with
    Power, and the Monk is played as its land). Nor does a piece the goldfish
    sacrifices to fetch a land (activate_land_fetches: Sakura-Tribe Elder; no
    line of a deck names such a card today). No route: a land, a tutor that
    puts what it finds on top of the library (the goldfish casts it at the
    end of an opponent's turn, top_tutor_finds), a ``later`` use, a no-credit
    mode, a piece's permission to cast its own line's cards from the graveyard
    (GRAVEYARD_CAST_PIECES: that card is a piece already), a card that matches
    no piece, a feeder no recursion card pairs with, and a recursion card in a deck with table lines only."""
    routes = {fetch["card"] for line in assembly_lines for fetches in line["fetches"] for fetch in fetches}
    for line in combo_lines:
        for piece, options in line["deliveries"].items():
            for option in options:
                if option["role"] == "permission":
                    continue
                if option["role"] == "tutor" or option["feeders"] or profiles[piece]["onceLeaves"]:
                    routes.add(option["card"])
                routes.update(feeder["card"] for feeder in option["feeders"])
    return frozenset(routes)


# The tutors that put the card they find on top of the library (owner-approved
# 2027-01-01). They supply nothing on the turn they are cast (PIECE_SUPPLY is
# not asked about them); the goldfish casts one at the end of the last
# opponent's turn, when the card it finds completes a line, and the next draw
# takes that card (top_tutor_choice says which).

# The permanents that would take that draw away: while one is on the
# battlefield no such tutor is cast. Necropotence: "Skip your draw step."
# Theater of Horrors: "At the beginning of your upkeep, exile the top card of
# your library." The goldfish models neither ability.
DRAW_STOPPERS = frozenset({"Necropotence", "Theater of Horrors"})


def top_tutor_finds(combo_lines: list[dict], assembly_lines: list[dict], tutor_meta: dict, profiles: dict,
                    commander_name: str) -> dict[str, frozenset]:
    """The deck's tutors cast at the end of the last opponent's turn
    (``topTutors``), each with the cards of the deck's lines it can find: an
    instant whose tags put the card on top of the library (``to_top``). Every
    piece a combo line names counts, and every member of an assembly slot the
    commander does not fill; never the commander. One that can find none is
    left out."""
    wanted = ({piece for line in combo_lines for piece in line["pieces"]}
              | {member for line in assembly_lines for slot in line["slots"] if not slot["isCommander"]
                 for member in slot["members"]}) - {commander_name}
    finds = {tutor: frozenset(card for card in wanted if substitute_allows(use, profiles[card]))
             for tutor, use in tutor_meta.items()
             if use["mode"] == "to_top" and "Instant" in profiles[tutor]["libraryTypeWords"]}
    return {tutor: cards for tutor, cards in finds.items() if cards}


def check_top_tutor_engines(deck_id: str, top_tutors: dict[str, frozenset]) -> None:
    """Refuse a deck that pairs such a tutor with an engine that a cast on an
    opponent's turn would trigger and that only the main phase plays
    (cast_triggers, in simulate_goldfish_game, plays the others)."""
    for table, decks in (("COMMANDER_CASCADE", COMMANDER_CASCADE), ("COMMANDER_COPY_ENGINE", COMMANDER_COPY_ENGINE),
                         ("COMMANDER_TOKEN_ENGINE", COMMANDER_TOKEN_ENGINE), ("AMASS_ARMY_ENGINE", AMASS_ARMY_ENGINE)):
        if top_tutors and deck_id in decks:
            raise ValueError(f"{deck_id}: {', '.join(sorted(top_tutors))} is cast at the end of an opponent's turn, "
                             f"where the goldfish does not play what a cast triggers under {table}")


def held_for_combo_checks(name: str, profile: dict, hand_only: frozenset, substitutes: frozenset,
                          routes: frozenset) -> bool:
    """Whether the goldfish holds a card in the hand for the combo checks,
    never casting it as an ordinary card: a line piece kept in the hand
    (``hand_only``, handOnlyPieces), itself a tutor or recursion card or not
    (Goblin Recruiter, a castFromHand piece that supplies none); or a tutor or recursion card
    (``substitutes``) that has a reachable route to a piece (``routes``, route_cards),
    whose front face is not a permanent, or that is wasted cast ahead
    (wasted_if_cast_ahead). A tutor or recursion card that none of these
    holds is a permanent with no reachable route, cast like any other
    card."""
    return name in hand_only or (name in substitutes and (
        name in routes or not is_front_permanent(profile) or profile["wastedAhead"]))


def build_goldfish_context(decklist: list[str], deck_data: dict, metadata: dict,
                           commander_name: str, commander_colors: list[str],
                           deck_id: str = "", made_up: bool = False) -> dict:
    """Precompute per-card profiles for goldfish simulation. ``made_up``: a
    test's deck, with no mana declaration, whatever tables its id reads: every
    land the goldfish plays is a source, and every mana card counts. Any other
    deck is refused without one (mana_declaration), and without an entry in
    SPELL_COST_REDUCERS."""
    # Every card CREATURE_ENTRY_TRIGGERS credits must have its method text:
    # creature_entry_methodology, asked for a deck holding that card alone,
    # writes a paragraph for it.
    unexplained = sorted(card for card in CREATURE_ENTRY_TRIGGERS
                         if not creature_entry_methodology({card}, False))
    if unexplained:
        raise ValueError(f"CREATURE_ENTRY_TRIGGERS {', '.join(unexplained)}: no method text "
                         "(creature_entry_methodology writes nothing for it)")
    # Each card's primary role, from its first decklist entry: the
    # interaction flag reads it (goldfish_holds_back). A role that is not a
    # string is read as none here; substitute_tables below refuses the deck
    # and names it.
    primary_roles = {}
    for entry in deck_data.get("decklist", []) or []:
        role = entry.get("primary_role")
        primary_roles.setdefault(entry.get("name"), role if isinstance(role, str) else None)
    profiles = {}
    # The deck's cards: the decklist and the commander, the definition the
    # combo-line check reads as the cards a line may name (no partner: the
    # goldfish models none).
    for name in gate_tags_lib.combo_line_cards(commander_name, decklist):
        profiles[name] = build_goldfish_profile(
            name=name,
            meta=metadata.get(name, {}),
            primary_role=primary_roles.get(name),
            commander_colors=commander_colors,
            commander_name=commander_name,
        )
    combo_lines = extract_combo_lines(deck_data, profiles)
    assembly_lines = build_combo_assembly_lines(deck_id, decklist, commander_name)
    # The substitute tables (every deck's tags are checked against the
    # vocabulary here) drive both the winConditions combo check and the
    # KEY_COMBOS assembly check; each line carries what may supply each of
    # its pieces (combo_deliveries) or slots (assembly_fetches).
    needs_substitution = bool(combo_lines or assembly_lines)
    tutor_meta, recursion_meta = substitute_tables(deck_data, profiles, metadata, deck_id)
    if not needs_substitution:
        tutor_meta, recursion_meta = {}, {}
    for line in combo_lines:
        line["deliveries"] = combo_deliveries(line, profiles, tutor_meta, recursion_meta, commander_name)
        line["deckCards"] = len(decklist)  # graveyard_size
    # Assembly's minX pieces: those that every combo line of the deck naming
    # them prices at a minimum X. A tutor that puts cards onto the battlefield
    # fills no slot with one (assembly_fetches); a piece some line naming it
    # works with at X = 0 (no minX there) is filled as any other. The combo
    # gate applies its minX rule per line instead (combo_deliveries).
    min_x_by_piece = {}
    for line in combo_lines:
        for piece in line["pieces"]:
            min_x_by_piece.setdefault(piece, []).append(piece in line["minX"])
    min_x_pieces = frozenset(piece for piece, priced in min_x_by_piece.items() if all(priced))
    for line in assembly_lines:
        line["fetches"] = assembly_fetches(line, profiles, tutor_meta, min_x_pieces)
        line["xRefused"] = x_members_refused(line, profiles, tutor_meta, min_x_pieces)
    # DEC-944 — every card the deck's two gates name: combo-gate pieces
    # (winConditions[] kind:'combo') plus KEY_COMBOS assembly slot members.
    # These are cast ahead of filler and are never held back by either hold
    # in the cast loop, because casting a piece advances the line instead of
    # spending it; an X piece or a non-permanent one among them is kept in the
    # hand instead (handOnlyPieces, below). Not a member by a line (owner
    # decision 27, 6b): a card it names only in a list entry of its pieces (an
    # alternative) or in a KEY_COMBOS slot flagged noPriority; such a card is
    # a member when another line names it plainly.
    line_members = frozenset(
        {piece for line in combo_lines for piece in line["pieces"] if piece not in line["alternatives"]}
        | {member
           for line in assembly_lines
           for slot in line["slots"] if not slot["noPriority"]
           for member in slot["members"]}
    )
    alternatives = frozenset(
        {piece for line in combo_lines for piece in line["alternatives"]}
        | {member for line in assembly_lines for slot in line["slots"] if slot["noPriority"]
           for member in slot["members"]})
    # The combo-line and assembly cards the goldfish keeps in the hand
    # (handOnlyPieces), where the combo checks read them: a member or an
    # alternative whose front face is not a permanent (Demonic Consultation;
    # an instant or sorcery slot member is not spent before its slot counts as
    # filled; a modal DFC whose front is a spell is not played as its land),
    # or with {X} in its cost whatever its type (owner-approved 2026-11-23,
    # decision C: the combo gate prices it at its line's minX, else at X = 0;
    # cast at X = 0, a 0/0 Walking Ballista would die), and every
    # castFromHand piece (owner decision 27, decision 2: it counts only cast
    # during the combo). The goldfish never casts one from the hand, plays one
    # as its land (choose_land_to_play), deploys one free (the DEC-405 deploy
    # engine) or casts one from a cascade (resolve_cascade_triggers). Other
    # permanent pieces (Thassa's Oracle) are cast proactively and stay
    # available to the checks on the battlefield.
    hand_only_pieces = frozenset(
        {member for member in line_members | alternatives
         if not is_front_permanent(profiles[member]) or profiles[member]["manaCost"]["X"]}
        | {piece for line in combo_lines for piece in line["castFromHand"]})
    # Reserved from filler casting and from the DEC-405 deploy engine's free
    # deploy, which leaves them in the hand (held_for_combo_checks): those
    # pieces, and the tutor and recursion cards held for the checks (none in a
    # deck with no combo or KEY_COMBOS line: the tables are emptied above).
    routes = route_cards(combo_lines, assembly_lines, profiles)
    substitutes = frozenset(tutor_meta) | frozenset(recursion_meta)
    reserved_pieces = frozenset(name for name, profile in profiles.items() if held_for_combo_checks(
        name, profile, hand_only_pieces, substitutes, routes))
    # Cards an imprint never exiles, in every deck whether or not it has a
    # gate: tutor and recursion cards by their roles, and every combo-line
    # and assembly-line member (imprint_from_hand).
    imprint_keep = (frozenset(role_names(deck_data, "tutor")) | role_names(deck_data, "recursion")
                    | line_members)
    # The alternatives kept in the hand that are no member of any line
    # (decision 6b): reserved like a line piece, but an imprint may exile
    # them, as it may a card held back as interaction (imprint_choice).
    held_alternatives = (alternatives - line_members) & hand_only_pieces
    # The spells a paid mulligan bottoms last of the spells, after the other
    # mana sources the hand can cast (goldfish_bottom_cards): those
    # the goldfish takes from the hand without casting them as filler. Every
    # combo-line and assembly-line member; the tutor and recursion cards with
    # a reachable route to a piece of one of the deck's lines (decision 6; the routes
    # the hold above reads); and the deploy engine's Equipment, never cast and
    # deployed free from the hand (deploy_engine_choice); and the tutors cast at the end of an
    # opponent's turn (topTutors; owner-approved 2027-01-01). A deck with no gate and no deploy engine keeps
    # none here. Unlike imprintKeep, which an imprint never exiles in any deck,
    # it holds no tutor or recursion card the checks cannot use.
    deploy_engine = COMMANDER_DEPLOY_ENGINE.get(deck_id)
    top_tutors = top_tutor_finds(combo_lines, assembly_lines, tutor_meta, profiles, commander_name)
    check_top_tutor_engines(deck_id, top_tutors)
    mulligan_keep = line_members | routes | top_tutors.keys()
    if deploy_engine is not None:
        mulligan_keep |= frozenset(deploy_engine["equipmentPower"]) | deploy_engine["doubleStrikeNames"]
    # LAND_SACRIFICE_ENGINE rules 3 and 6: its held cards and station bodies
    # are never cast as ordinary spells (goldfish_never_casts); a paid
    # mulligan bottoms the held ones first, as held interaction, except its
    # kill cards (mulliganKeep), kept as a combo line's pieces are
    # (goldfish_bottom_cards). A value it cannot read stops the export.
    land_engine = LAND_SACRIFICE_ENGINE.get(deck_id)
    if land_engine is not None:
        check_land_sacrifice_engine(deck_id, land_engine)
        for name in set(land_engine["held"]) & set(profiles):
            profiles[name] = dict(profiles[name], landEngineHeld=True)
        for name in set(land_engine["stationBodies"]) & set(profiles):
            profiles[name] = dict(profiles[name], stationBody=True)
        mulligan_keep |= frozenset(land_engine["mulliganKeep"])
        land_engine = land_engine_context(land_engine, profiles)
    # Permanents with a {T} ability the turn uses after its casts: an
    # activated token maker (Castle Ardenvale), a once-per-untap hatch outlet
    # (High Market), a land fetch with {T} (Myriad Landscape) whose search can
    # net a land in this deck (activate_land_fetches; Urza's Cave in a deck
    # whose lands it would only swap one for one is not). Their mana is spent
    # last among the lands (GoldfishManaPool.rank), so the ability is left to
    # them when other mana pays.
    token_makers = TOKEN_MAKER_ENGINE.get(deck_id)
    hatch_engine = COMMANDER_HATCH_ENGINE.get(deck_id)

    def fetch_nets_a_land(name: str) -> bool:
        search = profiles[name]["landFetch"]
        found = len(select_ramp_targets([card for card in decklist if card != name], profiles,
                                        commander_colors, [], [], search, search["count"], to_hand=False))
        return found - (1 if profiles[name]["isLand"] else 0) >= 1

    reserve = ((set(token_makers["activatedMakers"]) if token_makers else set())
               | (set(hatch_engine["limitedOutletNames"]) if hatch_engine else set())
               | {name for name, profile in profiles.items()
                  if profile["landFetch"] and profile["landFetch"]["tapsSelf"] and fetch_nets_a_land(name)})
    for name in reserve & set(profiles):
        profiles[name] = dict(profiles[name], manaReserve=True)
    # Combo-line and assembly-line members Urza never taps for {U}
    # (urza_eligible): those whose line needs them untapped, a member with an
    # activated ability of its own with {T} in its cost (Isochron Scepter).
    # Another member (an Equipment such as Sword of Feast and Famine) can be
    # tapped for {U}.
    for name in line_members & set(profiles):
        if profiles[name]["tapAbility"]:
            profiles[name] = dict(profiles[name], urzaKeep=True)
    # The permanents whose own {T} the goldfish uses later in a turn, which
    # convoke and improvise never tap (tap_eligible, fleet step 3): the
    # reserved ones above (a token maker's activation, a hatch outlet, a land
    # fetch), a combo-line or assembly-line member with a {T} ability
    # (urzaKeep), each combo line's readyPieces (the combo check counts them
    # whether or not they are tapped), and the hatch commander ({2}, {T}:
    # create an Egg). The last two are kept out on every turn, also on the
    # turn they enter, when the combo check does not count the piece yet and
    # the engine cannot use her {T} without haste: there it is a floor (no
    # deck with either has convoke or improvise today). The other uses tap the
    # permanent before any spell this
    # turn could: its own mana (in the pool until spent), a draw engine's {T}
    # (at the start of the turn, or as it enters), attacking (after the cast
    # loop, and only by ready attackers, which are never tapped for a spell).
    tap_used = (reserve | {name for name in line_members if name in profiles and profiles[name]["tapAbility"]}
                | {piece for line in combo_lines for piece in line["readyPieces"]}
                | ({commander_name} if hatch_engine else set()))
    for name in tap_used & set(profiles):
        profiles[name] = dict(profiles[name], tapUsed=True)
    # The life-gain engine's Lotus token (LIFE_GAIN_ENGINE), for a deck that
    # has an entry: its record on the battlefield is read like a card's.
    life_gain = LIFE_GAIN_ENGINE.get(deck_id)
    if life_gain is not None:
        profiles[LOTUS_TOKEN] = build_goldfish_profile(
            name=LOTUS_TOKEN, meta=LOTUS_TOKEN_META, primary_role=None,
            commander_colors=commander_colors, commander_name=commander_name)
    # SPELL_COST_REDUCERS and the ping engine's spellDrawers, read before any
    # game: a value the goldfish cannot read stops the export, named.
    cost_reducers = SPELL_COST_REDUCERS.get(deck_id)
    if cost_reducers is not None:
        check_spell_cost_reducers(deck_id, cost_reducers, commander_name)
    elif not made_up:
        raise ValueError(f"{deck_id}: no entry in SPELL_COST_REDUCERS: add one, {{'reducers': {{}}, 'notModeled': ()}} "
                         "for a deck whose cards change no cost")
    if COMMANDER_PING_ENGINE.get(deck_id) is not None:
        check_ping_spell_drawers(deck_id, COMMANDER_PING_ENGINE[deck_id])
    # Owner decision 7 (kept 2026-12-02): the cards the entry credits, cast
    # with the mana sources, before the commander, where the cast order would
    # put them after threats and draw spells (proactive_cast_priority's
    # ``early``);
    # ``earlyMoved`` names the deck's cards that rule moves, for the
    # methodology.
    if cost_reducers is not None:
        for name in sorted(set(cost_reducers["reducers"]) | set(cost_reducers.get("allCreatureTypes", ()))):
            if name in profiles and "Land" in profiles[name]["typeWords"] and \
                    "Land" not in type_words(profiles[name]["typeLine"].split(" // ")[0]):
                raise ValueError(f"{deck_id}: SPELL_COST_REDUCERS {name}: the goldfish plays it as its land "
                                 "face, where it reduces nothing")
        for name in set(cost_reducers.get("allCreatureTypes", ())) & set(profiles):
            profiles[name] = dict(profiles[name], everyCreatureType=True)
    early = (frozenset(name for name, entry in cost_reducers["reducers"].items() if not entry.get("self"))
             | frozenset(cost_reducers.get("allCreatureTypes", ()))
             if cost_reducers is not None else frozenset())
    # What the mulligan counts (should_goldfish_mulligan): the lands the
    # goldfish plays, and the permanents it casts that make mana of their own
    # (an "extra" term adds to another card's) or fetch a land; less the
    # names the deck's mana declaration never plays and never counts.
    declared = None if made_up else mana_declaration(deck_id)
    for name, land in () if declared is None else declared.lands.items():
        if name in profiles:
            profiles[name].update(placedAsColourless=land.placed_as_colourless, paysLife=land.pays_life)
    never_a_land = () if declared is None else {name for name, land in declared.lands.items()
                                                if isinstance(land, NeverPlayed)}
    no_sources = () if declared is None else {name for name, land in declared.lands.items()
                                              if not mana_engine_lib.is_source(land)}
    never_counted = () if declared is None else declared.never_counted
    mulligan_lands = frozenset(name for name in decklist if profiles[name]["isLand"]
                               and not profiles[name].get("neverPlayed") and name not in hand_only_pieces
                               and name not in never_a_land)
    mulligan_sources = frozenset(
        name for name, profile in profiles.items()
        if name in decklist and profile["isPermanent"] and name not in never_counted and name != commander_name
        and not goldfish_never_casts(name, profile, {"reservedPieces": reserved_pieces, "deployEngine": deploy_engine})
        and (paid_atoms(profile) or profile["manaOnce"] or profile["imprint"] or profile["enchantsLandType"]
             or profile["landFetch"] or any(term[0] != "extra" for term in profile["manaBoard"])))
    # Mana for one kind of spell (one_kind_mana): the games read all of it; the
    # mulligan what the deck's mana declaration states, and the rest (the cards
    # of ONE_KIND_MANA) as mana for anything.
    mulligan_profiles = profiles
    if declared is not None:
        stated, by_hand = one_kind_mana(deck_id, declared, profiles, metadata)
        for card, mana in {**stated, **by_hand}.items():
            profiles[card]["oneKind"] = mana
        if by_hand:
            mulligan_profiles = {**profiles, **{card: {**profiles[card], "oneKind": None} for card in by_hand}}
    early_moved = tuple(sorted(
        name for name in early & set(profiles) if not profiles[name]["isLand"]
        and _proactive_cast_key(name, profiles[name], commander_name, True, line_members)[0] >= 5))
    return {
        "profiles": profiles,
        "imprintKeep": imprint_keep,
        "mulliganKeep": mulligan_keep,
        "mulliganLands": mulligan_lands,
        "mulliganSources": mulligan_sources,
        "mulliganProfiles": mulligan_profiles,
        # Those of the lands that count as mana sources
        "mulliganSourceLands": mulligan_lands.difference(no_sources),
        "manaDeclaration": declared,
        "commanderName": commander_name,
        "commanderColors": commander_colors,
        "comboLines": combo_lines,
        "assemblyLines": assembly_lines,
        "reservedPieces": reserved_pieces,
        "castSubstitutes": tuple(sorted(name for name in substitutes - reserved_pieces
                                        if not profiles[name]["isLand"])),
        "handOnlyPieces": hand_only_pieces,
        "topTutors": top_tutors,
        "heldAlternatives": held_alternatives,
        "lineMembers": line_members,
        "cascade": COMMANDER_CASCADE.get(deck_id),
        "copyEngine": COMMANDER_COPY_ENGINE.get(deck_id),
        "tokenEngine": COMMANDER_TOKEN_ENGINE.get(deck_id),
        "deployEngine": COMMANDER_DEPLOY_ENGINE.get(deck_id),
        "drawEngines": PERMANENT_DRAW_ENGINE.get(deck_id),
        "amassEngine": AMASS_ARMY_ENGINE.get(deck_id),
        "hatchEngine": COMMANDER_HATCH_ENGINE.get(deck_id),
        "tokenMakers": TOKEN_MAKER_ENGINE.get(deck_id),
        "lifeGainEngine": life_gain,
        "hasteSources": COMMANDER_HASTE_SOURCES.get(deck_id),
        "combatModifiers": COMBAT_MODIFIERS.get(deck_id),
        "pingEngine": COMMANDER_PING_ENGINE.get(deck_id),
        "spellCostReducers": cost_reducers,
        "earlyCasts": early,
        "earlyMoved": early_moved,
        "landEngine": land_engine,
    }


def goldfish_never_casts(name: str, profile: dict, context: dict) -> bool:
    """Cards the goldfish cast loop never casts from hand.

    Lands and modal cards with a land back (isLand: played as lands, except
    a line piece kept in the hand, which is neither cast nor played),
    interaction (goldfish_holds_back: a removal,
    counterspell or protection instant or sorcery, which has nothing to answer
    or save), a spell that puts no more lands onto the battlefield than it
    gives up (``landSwap``: Scapeshift, Crop Rotation, owner-approved
    2026-12-09), the reserved cards (reservedPieces, only in a deck with a combo
    or KEY_COMBOS line: the line pieces kept in the hand, an X piece among
    them, decision C, and the tutor and recursion cards held for the combo
    checks, held_for_combo_checks), the DEC-405
    deploy engine's configured Equipment: the sim has no equip-cost path, so a
    hard-cast copy would sit on the battlefield unattached forever, and a real
    pilot holds them for the back face's free attach; and a land-sacrifice
    engine's held cards and station bodies (LAND_SACRIFICE_ENGINE rules 3
    and 6: a body is cast only by rule 3). The cast loop and the X-spell
    methodology read this one rule.
    """
    if profile["isLand"] or profile["isInteraction"] or profile.get("landSwap"):
        return True
    if profile.get("landEngineHeld") or profile.get("stationBody"):
        return True
    if name in context["reservedPieces"]:
        return True
    deploy_engine = context.get("deployEngine")
    return (deploy_engine is not None
            and (name in deploy_engine["equipmentPower"]
                 or name in deploy_engine["doubleStrikeNames"]))


def ping_finisher_tried(name: str, profile: dict, context: dict) -> bool:
    """COMMANDER_PING_ENGINE rule F: a finisher the cast loop still tries
    although goldfish_never_casts keeps it in the hand as a reserved
    combo-line piece (chain-ignition's Crackle with Power, a piece of its
    Quicksilver Elemental line). It is cast only on a turn it brings E to 40,
    so otherwise it stays in the hand for the line. A land or a card held
    back as interaction is never tried."""
    engine = context.get("pingEngine")
    return (engine is not None and name in engine["finishers"] and name in context["reservedPieces"]
            and not profile["isLand"] and not profile["isInteraction"])


class OpeningLine:
    """One line of play of an opening hand with no card drawn, for its
    mulligan (goldfish_castable_sources): the turns the goldfish would play,
    on a board of its own, by the game's own steps (untap_step, end_sagas,
    choose_land_to_play, drop_land, spend_mana, resolve_cast_effects). A step
    returns new lines; the one it is asked of does not change."""

    def __init__(self, hand: list[str], library: list[str], context: dict):
        self.context, self.hand, self.library = context, list(hand), list(library)
        self.turn = 0
        self.permanents: list[dict] = []
        self.lands: list[dict] = []
        self.floating: list = []                      # the turn's mana made before its pool is
        self.dropped = False                          # a land, this turn
        self.pool: "GoldfishManaPool | None" = None   # what a turn's casts left

    def copy(self) -> "OpeningLine":
        line = OpeningLine(self.hand, self.library, self.context)
        line.turn, line.lands, line.floating = self.turn, list(self.lands), list(self.floating)
        line.permanents, line.dropped = [dict(record) for record in self.permanents], self.dropped
        return line

    def next_turn(self) -> list["OpeningLine"]:
        """The next turn, its land drop made: a line for each land a fetch
        land can find, or for each face of a card with two land faces."""
        context, profiles = self.context, self.context["profiles"]
        start = self.copy()
        start.turn += 1
        untap_step(start.permanents)
        start.floating = end_sagas(start.turn, start.permanents, start.lands, profiles)
        name = choose_land_to_play(start.hand, start.lands, start.permanents, start.turn, start.library, context,
                                   frozenset(start.hand) - context["mulliganLands"])
        start.dropped = name is not None
        if name is None:
            return [start]
        crack, faces, finds = profiles[name]["landCrack"], profiles[name]["landFaces"] or [None], [None]
        if crack:
            finds = ordered_unique(card for card in start.library if search_may_take(
                profiles[card], crack, crack["allowedSubtypes"])) or finds
        lines = []
        for face, find in itertools.product(faces, finds):
            line = start.copy()
            played = dict(profiles, **{name: dict(profiles[name], landFaces=[face])}) if face else profiles
            drop_land(name, line.turn, [find] if find else [], line.hand, line.permanents, line.lands, played,
                      context, False, set(), line.floating)
            if find:
                line.library.remove(find)
            lines.append(line)
        return lines

    def casting(self, names: tuple[str, ...]) -> "OpeningLine | None":
        """The turn with ``names`` cast in this order, or None where its mana
        does not pay for them. The casts draw and find nothing."""
        context, profiles = self.context, self.context["mulliganProfiles"]
        line, state = self.copy(), {"castThisTurn": set(), "counters": {}, "tokenPower": 0}
        pool = refresh_pool(GoldfishManaPool(self.floating, turn=self.turn), line.permanents, profiles, self.turn)
        for name in names:
            profile = profiles[name]
            if not (aura_land_out(profile, line.permanents, profiles)
                    and can_imprint_from_hand(name, profile, line.hand, profiles, context, False)):
                return None
            cost = reduced_cost(profile["manaCost"], spell_cost_reduction(
                context["spellCostReducers"], profile, line.permanents, context["commanderName"], profiles, state))
            pool = refresh_pool(pool, line.permanents, profiles, self.turn)
            paid = find_payment(pool, cost, spell=name)
            if paid is None:
                return None
            pool = spend_mana(pool, cost, line.permanents, line.lands, profiles, paid=paid)
            line.hand.remove(name)
            resolve_cast_effects(name, profile, self.turn, pool, [], line.hand, line.permanents, line.lands, profiles,
                                 context["commanderColors"])
            imprint_on_entry(name, profile, self.turn, pool, line.hand, line.permanents, profiles, context, False,
                             set())
        line.pool = pool
        return line

    def board(self) -> tuple:
        """What the turns to come read: the permanents, with the mana an
        imprint or a face gave them and whether one-shot mana is spent, and
        the hand."""
        return (tuple(sorted((record["name"], tuple(tuple(sorted(atom)) for atom in record["manaAtoms"]),
                              bool(record.get("onceSpent"))) for record in self.permanents)),
                tuple(sorted(self.hand)))


def goldfish_castable_sources(hand: list[str], library: list[str], context: dict) -> set[str]:
    """The mana sources beside its lands that an opening ``hand`` can cast with
    no card drawn, as the goldfish plays it: the count the mulligan rule asks
    for (mana_engine_lib.goes_back) and the sources a paid mulligan protects
    (goldfish_bottom_cards). The rule, the owner's decisions and what is
    assumed are stated once, at mana_engine_lib.Simulation.should_mulligan.

    A source counts when some line of play casts it (OpeningLine): a land a
    turn, the one the land drop picks (choose_land_to_play), any land its fetch
    land can find and either face of a Pathway; then any of the sources, in any
    order, each paid from the mana the turn has left, a one-shot source's once.
    The sources (``mulliganSources``, build_goldfish_context) are the
    permanents the goldfish casts that make mana of their own or fetch a land,
    less the names the deck's mana declaration never counts (``never_counted``);
    its lands (``mulliganLands``) are those it plays, less the ones that
    declaration never plays (Lotus Field in scorched-orbit).

    Mana for one kind of spell pays as the deck's mana declaration says
    (one_kind_mana): Plaza of Heroes gives a creature that is not legendary
    {C} alone.

    Where it still reads a hand otherwise than the mana simulations do, or
    than the cards, each deck's method text says with its own cards
    (goldfish_mulligan_methodology, MULLIGAN_READINGS): mana for one kind of
    spell that no declaration states (ONE_KIND_MANA) pays for every source; a
    land that makes a colour for one mana (Opal Palace) makes {C} alone; a land
    that returns a land waits for one; a card that only adds to the mana of others is no source; a source
    that the mana simulation does not play counts here alone; Chrome Mox needs
    a card in the hand to exile. The lands go in one order in both
    (land_ranks), each by what its own simulator reads it to make.
    A cost is reduced as the goldfish's games reduce it (spell_cost_reduction)
    by what the line has: the spell's own reduction (The Great Henge's, read
    off the sources already cast), a card in the command zone (The Ur-Dragon)
    and a source already cast.
    Low, as there: no card drawn, no mana of a card never counted, no land a
    card in the hand would find, no commander out, and no reducer or creature
    out that is not itself a source."""
    sources = [name for name in ordered_unique(hand) if name in context["mulliganSources"]]
    found: set[str] = set()
    lines = [OpeningLine(hand, library, context)]
    while len(found) < len(sources):
        known, after = {line.board() for line in lines}, {}
        begun = [way for line in lines for way in line.next_turn()]
        for start in begun:
            orders, seen = [()], set()
            for order in orders:            # it grows as sources are cast
                line = start.casting(order)
                if line is None:
                    continue
                found.update(order)
                if len(found) == len(sources):
                    return found
                board = line.board()
                after.setdefault(board, line)
                left = (board, tuple(sorted(tuple(sorted(atom)) for atom in line.pool.sources)))
                if left not in seen:
                    seen.add(left)
                    orders += [(*order, name) for name in sources if name in line.hand]
        if after.keys() <= known and not any(start.dropped for start in begun):
            break
        lines = list(after.values())
    return found


def should_goldfish_mulligan(hand: list[str], library: list[str], context: dict) -> bool:
    """Whether the goldfish sends a hand of seven back: the rule of the mana
    simulations (mana_engine_lib.goes_back) on the goldfish's own reading of
    the hand (goldfish_castable_sources). The lands that are mana sources
    (``mulliganSourceLands``, build_goldfish_context) are those its mana
    simulation counts: every one in ``mulliganLands`` but one that makes no
    mana or needs two others to (mana_engine_lib.is_source: Eye of Ugin and
    Scorched Ruins in titan-convergence, Lotus Field in the-white-forge, Cabal
    Coffers in eternal-agony). Every card in ``mulliganLands`` that is a land
    on its front face counts toward the most lands a kept hand holds, a source
    or not."""
    lands = [name for name in hand if name in context["mulliganLands"]]
    return mana_engine_lib.goes_back(
        sum(name in context["mulliganSourceLands"] for name in lands),
        sum(context["profiles"][name]["libraryLand"] for name in lands),
        lambda: len(goldfish_castable_sources(hand, library, context)))


def goldfish_bottom_cards(hand: list[str], count: int, library: list[str], context: dict) -> list[str]:
    """The ``count`` cards of the seven-card ``hand`` a paid mulligan puts on
    the bottom, in order.

    Spells go first, in three groups. First those not protected:
    interaction first (held back, goldfish_holds_back: the goldfish never
    casts it, so never uses it), the most expensive first, then the other
    spells, the most expensive first, keeping the cheap ones a six-card hand
    casts early. Then the mana sources the hand can cast that are not in the
    third group (goldfish_castable_sources; owner decision 2026-12-27: one it cannot cast
    is a spell like any other), the most expensive first. Then the deck's
    mulliganKeep, the most expensive first, interaction or not (a
    kept card is one the combo checks read from the hand: Muddle the Mixture,
    a counterspell and a transmute tutor), a source among them too, castable or not;
    lands last. mulliganKeep
    (build_goldfish_context) holds the cards the goldfish takes from the hand
    without casting them as filler: every combo-line and assembly-line
    member; the tutor and recursion cards with a reachable route to some
    piece of one of the deck's lines (decision 6, 2026-11-24, narrowed
    2026-12-22; route_cards, the routes the hold reads); the tutors cast at
    the end of an opponent's turn (topTutors; owner-approved 2027-01-01); a
    land-sacrifice engine's kill cards and tutors; and
    the deploy engine's configured Equipment, deployed free from the hand. A card the
    goldfish never casts, such as a spell held back as interaction whose
    secondary role is recursion, is not a card it never uses. A deck with no gate and no
    engine of these keeps none.

    Exception: a hand of five or more lands (``mulliganLands``) bottoms lands
    first, as the mana simulations do (Simulation.bottom_cards; owner decision
    2027-01-01): a pilot does not keep a flood by bottoming a spell; five lands
    of seven leave four in six. The land bottomed is the lowest in the order of
    lands on the empty opening battlefield, a fetch land by what it would find
    in ``library`` (land_ranks).

    A card that is no land for the mulligan is ranked as a spell here: a
    handOnlyPieces card with a land face, kept; a land the deck's mana
    declaration never plays (scorched-orbit's Lotus Field), by its mana value,
    0; and a land the goldfish never plays (``neverPlayed``: Glacial Chasm),
    which goes first with the held interaction, as do a land-sacrifice engine's
    held cards (``landEngineHeld``) that are not kept.
    """
    profiles, keep = context["profiles"], context["mulliganKeep"]
    protected = keep | goldfish_castable_sources(hand, library, context)
    land_names = [name for name in hand if name in context["mulliganLands"]]
    spells = sorted((name for name in hand if name not in land_names),
                    key=lambda name: (name in keep, name in protected,
                                      name in protected or not (profiles[name]["isInteraction"]
                                                                or profiles[name].get("neverPlayed")
                                                                or profiles[name].get("landEngineHeld")),
                                      -profiles[name]["cmc"], name))
    lands = sorted(land_names, key=land_ranks(
        ordered_unique(land_names), hand, [], [], 1, library, context, mulligan=True).__getitem__)
    return (lands + spells if len(lands) >= 5 else spells + lands)[:count]


def commander_mulligan_goldfish(decklist: list[str], context: dict) -> tuple[list[str], list[str]]:
    """Run the Commander mulligan and return library + kept hand.

    The first mulligan is free (a new seven); the second is paid: the third
    seven is kept and one card goes to the bottom (goldfish_bottom_cards).
    Draws pop the library's end, so the
    card goes in at index 0: ordinary draws leave it under the rest of the
    library, but a land search can still take it and a cascade or hatch dig
    can reach it (the goldfish does not shuffle after a search, as a real
    game would).
    """
    for attempt in range(mana_engine_lib.MAX_MULLIGANS + 1):
        library = list(decklist)
        random.shuffle(library)
        hand = [library.pop() for _ in range(7)]
        if not should_goldfish_mulligan(hand, library, context):
            break
    if attempt > 1:
        for card in goldfish_bottom_cards(hand, attempt - 1, library, context):
            hand.remove(card)
            library.insert(0, card)
    return library, hand


def crack_target_tapped(crack: dict, target: str, battlefield_lands: list[dict],
                        permanents: list[dict], profiles: dict, hand: list[str]) -> bool:
    """Whether the land a fetch land finds enters tapped (M6): by its own
    entry rule when the search puts it onto the battlefield untapped; when the
    search puts it tapped, untapped only by the search's own rule ("if you
    control four or more lands, untap that land", "behold an Elf").
    ``battlefield_lands`` is the battlefield without the fetch land."""
    if not crack["entersTapped"]:
        return land_enters_tapped(profiles[target]["landEntry"], battlefield_lands, permanents,
                                  profiles, hand)
    rule = crack["untapIf"]
    if rule is None:
        return True
    if rule[0] == "landsAtLeast":
        return len(battlefield_lands) + 1 < rule[1]
    return land_enters_tapped(rule, battlefield_lands, permanents, profiles, hand)


def crack_target(name: str, turn: int, library: list[str], profiles: dict, commander_colors: list[str],
                 battlefield_lands: list[dict], permanents: list[dict], hand: list[str], out: int,
                 mulligan: bool = False) -> LandPlace | None:
    """The place of the land that fetch land ``name`` finds in the library, or
    for a paid ``mulligan`` would, the first of those it may take (land_place;
    LandPlace.found: of the usable ones that bring as many new colours, one that
    costs no life first), beside lands that make the colours ``out``
    (colours_out); None with nothing legal left."""
    crack = profiles[name]["landCrack"]
    legal = [target for target in set(library) if search_may_take(profiles[target], crack, crack["allowedSubtypes"])]
    return max((land_place(target, turn, crack_target_tapped(
        crack, target, battlefield_lands, permanents, profiles, hand), out, permanents, profiles, commander_colors,
        found=True, mulligan=mulligan) for target in legal),
        key=lambda place: place.found(bool(profiles[place.name].get("paysLife"))), default=None)


def colours_held(turn: int, library: list[str], hand: list[str], permanents: list[dict], battlefield_lands: list[dict],
                 profiles: dict, context: dict) -> list[int]:
    """The bits of the colours that the order of lands counts for each land of
    the ``hand`` that the goldfish may play: those it would make now, of a fetch
    land those of its find, and none for one placed as colourless."""
    commander_colors, held = context["commanderColors"], []
    out = colours_out(permanents, profiles, turn, commander_colors)
    for name in hand:
        profile = profiles[name]
        if not profile["isLand"] or profile.get("neverPlayed") or name in context["handOnlyPieces"]:
            continue
        if profile["landCrack"]:
            rest = list(hand)
            rest.remove(name)
            find = crack_target(name, turn, library, profiles, commander_colors, battlefield_lands, permanents, rest,
                                out)
            if find is None:
                continue
            name = find.name
        held.append(0 if profiles[name].get("placedAsColourless") else COLOURED & land_would_make(
            name, turn, permanents, profiles, commander_colors, found=bool(profile["landCrack"])))
    return held


def takes_enough(name: str, turn: int, permanents: list[dict], profiles: dict) -> bool:
    """Whether the lands out that land ``name`` may take as it enters are as
    many as it takes (lands_to_give_up, the selection that pays it)."""
    cost = profiles[name]["landEntryCost"]
    return not cost or cost["count"] <= len(lands_to_give_up(cost, turn, permanents))


def choose_land_to_play(hand: list[str], battlefield_lands: list[dict], permanents: list[dict], turn: int,
                        library: list[str], context: dict, keep: frozenset) -> str | None:
    """Pick the land in hand that land_ranks ranks highest on this board.

    A land that sacrifices or returns N lands as it enters (Scorched Ruins,
    Lotus Field, Simic Growth Chamber) is played only with N lands out that
    it may take (takes_enough).
    A card in ``keep`` (the deck's handOnlyPieces: a combo-line or assembly
    piece with a land face, Agadeem's Awakening) stays in the hand for the
    combo checks; a land the goldfish never plays (``neverPlayed``: Glacial
    Chasm) stays there too.
    """
    profiles = context["profiles"]
    land_names = ordered_unique(
        name for name in hand if profiles[name]["isLand"] and name not in keep
        and not profiles[name].get("neverPlayed") and takes_enough(name, turn, permanents, profiles))
    if len(land_names) < 2:
        return land_names[0] if land_names else None

    ranks = land_ranks(land_names, hand, battlefield_lands, permanents, turn, library, context)
    return max(land_names, key=ranks.__getitem__)


def lands_make_with(name: str, hand: list[str], battlefield_lands: list[dict], permanents: list[dict], turn: int,
                    library: list[str], context: dict) -> int:
    """The mana that all our lands make this turn once land ``name`` is played
    from ``hand``: the drop is made (drop_land) on copies, so each land makes
    what the goldfish's games read it to make."""
    hand, board = list(hand), list(permanents)
    drop_land(name, turn, list(library), hand, board, list(battlefield_lands), context["profiles"], context, False,
              set(), [])
    others = {id(permanent) for permanent in board if permanent["kind"] != "land"}
    return len(board_mana(board, turn, context["profiles"], others))


def land_ranks(names: Collection[str], hand: list[str], battlefield_lands: list[dict], permanents: list[dict],
               turn: int, library: list[str], context: dict, mulligan: bool = False) -> dict[str, tuple]:
    """The place of each of the lands ``names`` of the ``hand``, the higher
    first: the one order that the mana simulations rank lands by too
    (mana_engine_lib.LandPlace), read off the goldfish's own board (land_place).
    The land drop plays the highest (choose_land_to_play); a paid ``mulligan``
    that bottoms a land bottoms the lowest (goldfish_bottom_cards), where every
    real land comes before a spell // land card and none is asked whether it
    would make mana. A fetch land takes the place of the land it would find
    (crack_target), as a real land of its own name.

    A deck that plays its own turns (mana_engine_lib.OwnTurns) goes by its own
    order instead: the mana all the lands then make this turn (lands_make_with),
    then its declaration's ``land_place``, then the name; a land that cannot be
    played now comes last."""
    profiles, commander_colors, declared = context["profiles"], context["commanderColors"], context["manaDeclaration"]
    if declared is not None and declared.land_place is not None:
        lands_out = [land["name"] for land in battlefield_lands]
        return {name: (lands_make_with(name, hand, battlefield_lands, permanents, turn, library, context),
                       declared.land_place(name, declared.lands[name], lands_out), name)
                if takes_enough(name, turn, permanents, profiles) else (-1, -1, name) for name in names}
    out, ranks = colours_out(permanents, profiles, turn, commander_colors), {}
    for name in names:
        rest = list(hand)
        rest.remove(name)
        if profiles[name]["landCrack"]:
            found = crack_target(name, turn, library, profiles, commander_colors, battlefield_lands, permanents, rest,
                                 out, mulligan)
            place = LandPlace(False, -1, True, 0, 0, name) if found is None else found._replace(name=name)
        else:
            place = land_place(name, turn, land_enters_tapped(
                profiles[name]["landEntry"], battlefield_lands, permanents, profiles, rest), out, permanents,
                profiles, commander_colors, mulligan=mulligan)
        ranks[name] = place.bottomed() if mulligan else place
    return ranks


def proactive_cast_priority(name: str, profile: dict, commander_name: str,
                            commander_cast: bool,
                            line_members: frozenset = frozenset(),
                            early: frozenset = frozenset(), dearer: frozenset = frozenset()) -> tuple:
    """Sort order for proactive solitaire decisions.

    DEC-944 — ``line_members`` are the cards named by the deck's combo gate
    (``winConditions[] kind:'combo'``) and KEY_COMBOS assembly slots, not a
    card named only in a list entry of a line's pieces or in a slot flagged
    noPriority (owner decision 27, build_goldfish_context). A piece
    outranks the generic threat/draw/filler tiers because it is the cast that
    advances the turn's line. The order: mana sources first (they add mana,
    this turn or later, and the line needs it), then the commander
    (most of the fleet's engines gate on the commander being on the
    battlefield), then the line's pieces, then threats, draw, other
    permanents and the rest; interaction last. For a deck with no combo
    configuration ``line_members`` is empty and the relative order is exactly
    as before. ``early`` (SPELL_COST_REDUCERS, owner decision 7, kept on
    2026-12-02: reducers are setup): a card the deck's entry credits that
    this order would put after threats and draw spells is cast with the mana
    sources, by mana value, after a mana source of the same mana value (its
    ramp value is 0), so before the commander, even on a turn whose mana
    pays for only one of the two; the cast loop still makes it keep the
    DEC-944 holds, and when they block it the commander is cast.
    ``dearer`` (owner decision 2026-12-22: a mana source that costs more than
    the uncast commander waits for it): the cards of the hand whose cost as
    the goldfish would pay it now is above the commander's, both less the
    SPELL_COST_REDUCERS reductions (dearer_than_commander); empty while the
    commander cannot be paid for, so then every source keeps its place. While
    the commander is uncast, a mana source among them is ranked right after
    the commander: after the other mana sources, before the line's pieces,
    threats and the rest, by mana value among themselves; it is cast for mana
    that turn only if the mana left pays for it (Darksteel Monolith's
    once-a-turn {0} may still take it: free_cast_choice). An ``early`` card does not wait:
    a credited reducer moved up among the mana sources goes before the
    commander whatever it costs. A credited reducer that is a line piece, a
    threat or a draw spell keeps its place after the commander, and one that
    reduces only its own cost (The Great Henge) is not in ``early``: a mana
    source, it waits like any other.
    """
    key = _proactive_cast_key(name, profile, commander_name, commander_cast, line_members)
    if name in early and key[0] >= 5:
        return (0, profile["cmc"], 0, name)
    if not commander_cast and name in dearer and name not in early and key[0] == 0:
        return (1, *key[1:])
    return key


def dearer_than_commander(costs: dict[str, dict], commander_cost: dict) -> frozenset:
    """The cards whose cost as the goldfish would pay it now (``costs``: the
    printed cost less the reductions, cast_cost) is above the commander's
    (``commander_cost``, read the same way), in total mana. What convoke or
    improvise would tap toward a spell is part of its cost here, on both
    sides."""
    return frozenset(name for name, cost in costs.items() if cost["total"] > commander_cost["total"])


def _proactive_cast_key(name: str, profile: dict, commander_name: str, commander_cast: bool,
                        line_members: frozenset) -> tuple:
    """proactive_cast_priority's order before the ``early`` rule. Mana sources
    go by printed mana value, lowest first, whatever they cost this turn; at
    the same one, the source with the higher static count first (its mana
    atoms plus the lands it ramps or fetches; a board-dependent source such
    as Circle of Dreams Druid counts as its printed one)."""
    if profile["isInteraction"]:
        return (99, 99, 99, name)
    if is_mana_source(profile):
        ramp_value = (len(paid_atoms(profile))
                      + (profile["landRamp"]["count"] if profile["landRamp"] else 0)
                      + (profile["landFetch"]["count"] if profile["landFetch"] else 0))
        return (0, profile["cmc"], -ramp_value, name)
    if name == commander_name and not commander_cast:
        return (1, 0, -profile["impact"], name)
    if name in line_members:
        return (2, profile["cmc"], -profile["impact"], name)
    if profile["isThreat"]:
        return (3, -profile["impact"], -profile["cmc"], name)
    if profile["isDraw"]:
        return (4, profile["cmc"], -profile["immediateDraw"], name)
    if profile["isPermanent"]:
        return (5, -profile["impact"], -profile["cmc"], name)
    return (6, profile["cmc"], 0, name)


def board_has_type(permanent: dict, word: str, profiles: dict, granted: set) -> bool:
    """Whether a permanent on the goldfish battlefield has a type word: a land
    its land types (with a type another land gives every land), any card its
    type line (a changeling every creature type)."""
    profile = profiles[permanent["name"]]
    if permanent["kind"] == "land" and (word in profile["landTypes"] or word in granted):
        return True
    return word in profile["typeWords"] or (
        permanent["kind"] != "land" and profile["changeling"] and word not in CARD_TYPE_WORDS
        and word not in LAND_SUBTYPE_COLORS)


def board_condition(test: tuple, permanents: list[dict], profiles: dict, granted: set, entered: bool = False) -> bool:
    """A mana condition (mana_condition) read on the goldfish battlefield, of a
    land that ``entered`` this turn or not."""
    if test[0] == "enteredOr":
        return entered or board_condition(test[1], permanents, profiles, granted)
    if test[0] == "anyType":
        return any(board_has_type(p, word, profiles, granted)
                   for p in permanents if p["kind"] == "land" for word in test[1])
    if test[0] == "atLeast":
        return sum(1 for p in permanents if board_has_type(p, test[1], profiles, granted)) >= test[2]
    # "landTypes": every one of these land types is on the battlefield (Tron).
    return all(any(p["kind"] == "land" and board_has_type(p, word, profiles, granted)
                   for p in permanents) for word in test[1])


def land_grant(permanents: list[dict], profiles: dict) -> frozenset:
    """Colours every land can make from a permanent on the battlefield (F2):
    Urborg ("Each land is a Swamp": {B}), Chromatic Lantern ("Lands you
    control have "{T}: Add one mana of any color."")."""
    return frozenset().union(*(profiles[p["name"]]["landGrant"] or frozenset() for p in permanents))


def with_grant(atoms: list, grant: frozenset) -> list:
    """A land's mana with a granted mana ability: a land still taps once, so
    at one mana (or none) the granted colours join its own (M4); a land that
    makes more keeps its own."""
    if not grant or len(atoms) > 1:
        return atoms
    return [(atoms[0] if atoms else frozenset()) | grant]


def land_could_produce(land: dict, permanents: list[dict], profiles: dict, turn: int) -> frozenset:
    """The colours a land on the battlefield could produce (Reflecting Pool,
    G4): its mana as played (a Pathway's face, whose other face is not
    read), what each of its mana abilities' effects would make on this
    board, read before the ability's cost is netted and whatever its
    activation condition or cost (``landOutputs``: The Mycosynth Gardens'
    "{1}, {T}: any color", Spire of Industry's any colour with no artifact
    out; Cabal Coffers makes black only with a Swamp out), and a grant to
    every land."""
    profile = profiles[land["name"]]
    colours = set().union(*land["manaAtoms"]) if land["manaAtoms"] else set()
    for kind, output in ([] if profile["landFaces"] else profile.get("landOutputs", ())):
        if kind == "fixed":
            colours |= output
        elif output[0] == "count":
            colours.update(*board_term_atoms(("count", output[1], output[2], 0, None), [], permanents,
                                             profiles, turn, land))
        elif output[0] != "landColors":  # another Reflecting Pool copies nothing
            colours.update(*board_term_atoms(output, [], permanents, profiles, turn, land))
    for atom in record_atoms(land, permanents, profiles, turn):
        colours |= atom
    return frozenset(colours)


def board_term_atoms(term: tuple, atoms: list[frozenset], permanents: list[dict],
                     profiles: dict, turn: int, owner: dict | None = None) -> list[frozenset]:
    """A permanent's mana this turn: ``atoms`` with one board term read on the
    goldfish's own battlefield (M5). A term that makes more mana replaces the
    floor; one of equal size, one mana, joins its colours (M4). ``owner`` is
    the permanent the term belongs to (Reflecting Pool reads the other
    lands; Gathering Place, the turn it entered)."""
    granted = {profiles[p["name"]]["eachLandIs"] for p in permanents if p["kind"] == "land"} - {None}
    kind, entered = term[0], owner is not None and owner.get("landedTurn") == turn
    if kind == "gate":
        if not board_condition(term[1], permanents, profiles, granted, entered):
            return atoms
        candidate = list(term[2])
    elif kind == "count":
        _, key, colours, cost, gate = term
        if gate is not None and not board_condition(gate, permanents, profiles, granted, entered):
            return atoms
        if key[0] == "devotion":
            # Each colour with its own devotion (devotion_to). The k-th mana
            # is every colour with devotion k or more past the cost; the
            # activation is one colour (manaOneColour), so a colour pays only
            # the mana it makes (GoldfishManaPool._left).
            devotion = {colour: devotion_to(frozenset(colour), permanents, profiles)
                        for colour in "WUBRG" if colour in colours}
            top = max(devotion.values(), default=0) - cost
            candidate = [frozenset(c for c, n in devotion.items() if n - cost >= k)
                         for k in range(1, top + 1)]
            if len(candidate) > len(atoms):
                return candidate
            if len(candidate) == len(atoms) == 1:
                return [atoms[0] | candidate[0]]
            return atoms
        if key[0] == "idleArtifacts":
            # Its own artifact token (Urza's Construct): his own mana. Each
            # other eligible artifact taps for its own {U} (board_mana,
            # urza_eligible): it is the permanent that gets tapped (G5).
            count = key[1]
        else:
            count = sum(1 for p in permanents if board_has_type(p, key[1], profiles, granted))
        candidate = [colours] * (count - cost)
    elif kind == "vivid":
        colours = frozenset().union(*(profiles[p["name"]]["colors"] for p in permanents))
        candidate = [frozenset({colour}) for colour in "WUBRG" if colour in colours]
    elif kind == "landColors":
        # Reflecting Pool: what the other lands could produce (land_could_produce:
        # the face a Pathway was played as, every colour their mana abilities
        # make whatever their activation conditions, a grant to every land);
        # another Pool makes nothing of its own to copy.
        colours = frozenset().union(*(
            land_could_produce(p, permanents, profiles, turn) for p in permanents
            if p["kind"] == "land" and p is not owner
            and not any(t[0] == "landColors" for t in profiles[p["name"]]["manaBoard"])))
        candidate = [colours] if colours else []
    else:  # legendColors: colours among legendary permanents (of these types)
        colours = frozenset().union(*(
            profiles[p["name"]]["colors"] for p in permanents
            if "Legendary" in profiles[p["name"]]["typeWords"]
            and (not term[1] or set(term[1]) & profiles[p["name"]]["typeWords"])))
        candidate = [colours] if colours else []
    if len(candidate) > len(atoms):
        return candidate
    if len(candidate) == len(atoms) == 1:
        return [atoms[0] | candidate[0]]
    return atoms


def mana_bits(atoms: Iterable[Iterable[str]]) -> int:
    """The kinds of mana among ``atoms``, as the mana engine's bits."""
    return bits_of(BIT[symbol] for atom in atoms for symbol in atom)


def land_makes(land: dict, permanents: list[dict], profiles: dict, turn: int, commander_colors: list[str]) -> int:
    """The bits of the mana that a land among ``permanents`` makes as the board
    stands (record_atoms): the commander's colours, {C} for mana of another
    colour alone, and {C}, which beside a colour that a land out grants, and
    none that the land itself can make, is no kind of mana more
    (mana_engine_lib.LandPlace). Of a land that turns a mana into others, those
    too while a mana that the other permanents out make pays for them
    (conversion_paid): one already tapped this turn pays for none here, as in
    the mana simulations (mana_engine_lib, Game.land_makes)."""
    atoms = record_atoms(land, permanents, profiles, turn)
    if land.get("manaConverts"):
        paid, (made, converters) = paid_atoms(land, atoms), board_sources(permanents, turn, profiles, {id(land)})
        converters[id(land)] = Converter(land["manaConverts"], paid)
        if conversion_paid(id(land), conversion_payers(made, converters)):
            atoms = paid
    made = mana_bits(atoms)
    if made & COLOURED and made & COLOURLESS and not COLOURED & mana_bits(
            paid_atoms(land, record_atoms(land, permanents, profiles, turn, frozenset()))):
        made &= COLOURED
    return made & (mana_bits([commander_colors]) | COLOURLESS) or COLOURLESS * (made != 0)


def colours_out(permanents: list[dict], profiles: dict, turn: int, commander_colors: list[str]) -> int:
    """The bits of the commander's colours that the lands out make, but for one
    that the deck's mana declaration places as colourless."""
    out = 0
    for permanent in permanents:
        if permanent["kind"] == "land" and not profiles[permanent["name"]].get("placedAsColourless"):
            out |= land_makes(permanent, permanents, profiles, turn, commander_colors)
    return out & COLOURED


def land_would_make(name: str, turn: int, permanents: list[dict], profiles: dict, commander_colors: list[str],
                    found: bool = False) -> int:
    """The bits of the mana that a land would make now if it came out
    (land_makes): of a Pathway either face, or its front where it is ``found``
    by a fetch land."""
    profile, kinds = profiles[name], 0
    faces = profile["landFaces"] or [profile["manaAtoms"]]
    for atoms in faces[:1] if found else faces:
        land = {"name": name, "kind": "land", "manaAtoms": atoms, "manaConverts": profile["manaConverts"],
                "manaBoard": profile["manaBoard"], "manaActiveTurn": turn, "landedTurn": turn}
        kinds |= land_makes(land, [*permanents, land], profiles, turn, commander_colors)
    return kinds


def land_place(name: str, turn: int, tapped: bool, out: int, permanents: list[dict], profiles: dict,
               commander_colors: list[str], found: bool = False, mulligan: bool = False) -> LandPlace:
    """The place (mana_engine_lib.LandPlace) of a land that would come out now,
    ``tapped`` or not, beside lands that make the colours ``out``
    (colours_out), by the mana it would then make (land_would_make). For a paid
    ``mulligan``, usable whether or not it would make any."""
    profile, kinds = profiles[name], land_would_make(name, turn, permanents, profiles, commander_colors, found)
    return LandPlace.of(kinds, (kinds != 0 or mulligan) and usable_this_turn(profile, tapped), out,
                        profile["libraryLand"], bool(profile.get("placedAsColourless")), name)


class KindOfSpell(NamedTuple):
    """Mana for one kind of spell, as ONE_KIND_MANA writes it."""
    kind: str                   # the kind, in words
    others: str                 # what the card makes for any other spell and for an ability, one word a mana
    types: tuple[str, ...]      # a spell of the kind is one of these (mana_engine_lib.CardFacts.is_a)


# Mana for one kind of spell ("Spend this mana only to cast ...") that a deck's
# mana declaration does not state, read by the goldfish's games alone: its
# mulligan takes it for any source (owner decision 2027-01-01). Every other
# card's is in its deck's declaration (OnlyFor, Creature.spent_on).
ONE_KIND_MANA = {
    # "{T}: Add {C}. {T}: Add {C}{C}. Spend this mana only to cast colorless
    # Eldrazi spells or activate abilities of colorless Eldrazi." Every card of
    # the deck is colorless, and the goldfish pays for no ability of an Eldrazi.
    "titan-convergence": {"Eldrazi Temple": KindOfSpell("colorless Eldrazi", "C", ("Eldrazi",))},
    # "{T}: Add {U}. Spend this mana only to cast an instant or sorcery
    # spell." Its second ability ("{1}, {T}: Add one mana of any color.", for
    # the same spells) is not read.
    "tidal-legion": {"Hydro-Channeler": KindOfSpell("Instant or Sorcery", "", ("Instant", "Sorcery"))},
}


class OneKind(NamedTuple):
    """Mana that a card makes for one kind of spell."""
    kind: str                       # the kind, in words
    spells: frozenset[str]          # the deck's spells of that kind
    if_every_type: frozenset[str]   # those, while every creature spell is every creature type (Maskwood Nexus)
    others: tuple[frozenset, ...]   # what it makes instead for any other spell and for an ability, one a mana


class Limit(NamedTuple):
    """What limits one mana for one kind of spell (OneKind)."""
    spells: frozenset[str]  # the spells it pays for as all that it can be
    others: frozenset       # what it is for anything else; nothing where it is not made then
    activation: int         # the one of all the mana that its card makes at once


def one_kind_mana(deck_id: str, declared: GoldfishDeclaration, profiles: dict,
                  metadata: dict) -> tuple[dict[str, OneKind], dict[str, OneKind]]:
    """The cards of a deck that make mana for one kind of spell: those that its
    mana declaration states, and those of ONE_KIND_MANA. The one place that
    reads either; the pool pays by it (permanent_mana, PayingPool)."""
    facts = mana_engine_lib.CardFacts(metadata, set())

    def spells(holds, words) -> tuple[frozenset[str], frozenset[str]]:
        """The spells of which ``holds`` (all, any) of the ``words`` are true,
        and those with every creature spell every creature type."""
        return tuple(frozenset(name for name in profiles if name in metadata and holds(
            facts.is_a(name, word) or every_type and word not in mana_engine_lib.CARD_TYPES
            and facts.is_a(name, "Creature") for word in words)) for every_type in (False, True))

    def made(words: str) -> tuple[frozenset, ...]:
        return tuple(frozenset(word) for word in words.split())

    stated, by_hand = {}, {}
    for card, mana in {**declared.lands, **declared.creatures}.items():
        match mana:
            case Land(only_for=OnlyFor(kind=kind)) | Creature(only_for=OnlyFor(kind=kind)):
                others = made(mana.makes)
            case Creature(spent_on=kind) if kind:
                others = ()
            case _:
                continue
        if card in profiles:
            stated[card] = OneKind(kind, *spells(all, kind.split()), others)
    for card, kind in ONE_KIND_MANA.get(deck_id, {}).items():
        if card in profiles:
            by_hand[card] = OneKind(kind.kind, *spells(any, kind.types), made(kind.others))
    return stated, by_hand


class ManaAtom(frozenset):
    """One mana from one permanent: its colours, the permanent's record
    (``source``), whether it is one-shot mana (``once``), its spend order
    (``order``, spend_order), whether its permanent has a {T} ability the
    turn uses later (``reserve``), whether spending it taps that permanent
    (``taps``: an ability with {T}, an extra a {T} ability fires) and, for
    mana that is all one colour as it is made (Lotus Field, Nykthos, a
    source that makes {C} or a colour beside Forsaken Monument), its
    activation (``group``), and for mana for one kind of spell what it is for
    any other (``limit``). GoldfishManaPool.rank reads them: a turn taps a
    creature for mana only when its spending needs it."""
    source = None
    order = 0
    once = False
    group = None
    reserve = False
    taps = False
    limit: Limit | None = None


def tag_atoms(atoms, source: dict, order: int, once: bool = False, group=None,
              reserve: bool = False, taps: bool = False) -> list:
    """Tag a permanent's mana atoms for the turn's pool (ManaAtom)."""
    tagged = []
    for atom in atoms:
        mana = ManaAtom(atom)
        mana.source, mana.order, mana.once, mana.group = source, order, once, group
        mana.reserve, mana.taps = reserve, taps
        tagged.append(mana)
    return tagged


def spend_order(record: dict, profiles: dict, turn: int) -> int:
    """When the goldfish spends a permanent's mana (GoldfishManaPool.rank): 0
    for lands, noncreature permanents and every creature whose mana does not
    tap it, that could not attack anyway (summoning sick, no combat) or that
    attacks anyway (vigilance, M9: the pilot attacks first and taps it for
    mana after combat); 2 plus its combat for a creature that taps for mana
    instead of attacking, so the least combat is given up first. One-shot
    mana is at least 1 (permanent_mana)."""
    profile = profiles[record["name"]]
    if ("Creature" not in profile["typeWords"] or not profile["manaTapsSelf"] or profile["vigilance"]
            or record["combat"] <= 0 or record["combatReadyTurn"] > turn):
        return 0
    return 2 + record["combat"]


def record_atoms(permanent: dict, permanents: list[dict], profiles: dict, turn: int,
                 grant: frozenset | None = None) -> list:
    """A permanent's lasting mana this turn: its floor with its board terms
    read (board_term_atoms) and, for a land, the colours a permanent grants
    every land (with_grant). ``grant``: those colours when the caller has
    read them off these same ``permanents`` (land_grant), else None."""
    atoms = permanent["manaAtoms"]
    for term in permanent.get("manaBoard", ()):
        if term[0] != "extra":
            atoms = board_term_atoms(term, atoms, permanents, profiles, turn, permanent)
    if permanent["kind"] == "land":
        atoms = with_grant(atoms, land_grant(permanents, profiles) if grant is None else grant)
    return atoms


def mana_conversion(cost: str, atoms: list[frozenset], taps: bool) -> Conversion | None:
    """An ability's printed ``cost`` and the mana it makes (parse_mana_effect),
    as the mana engine's Conversion; None for a cost in mana that it does not
    state (two mana, or one of one colour)."""
    takes = "".join(symbol for symbol in re.findall(r"\{[^}]+\}", cost) if symbol != "{T}")
    if not re.fullmatch(r"\{(1|[WUBRG]/[WUBRG])\}", takes):
        return None
    return Conversion(takes, " ".join("".join(c for c in COLOR_SYMBOLS if c in atom) for atom in atoms), taps)


def paid_atoms(card: dict, atoms: list | None = None) -> list:
    """The lasting mana of a card (its profile or its record), or the
    ``atoms`` it is read to make, once the {T} ability of its own that turns a
    mana into others (``manaConverts``) is paid for: as many mana as the turn
    then nets, each of any colour the card makes."""
    atoms, converts = card["manaAtoms"] if atoms is None else atoms, card.get("manaConverts")
    if not converts or not converts.taps:
        return atoms
    makes = converts.makes.split()
    return [frozenset().union(*atoms, *makes)] * max(len(atoms), len(makes) - 1)


def pays_conversion(converts: Conversion, atom) -> bool:
    """Whether one mana pays what a conversion takes: any mana {1}, one that
    may be of either colour a hybrid symbol; but mana for one kind of spell
    (``limit``: Cavern of Souls' colours) pays for no ability."""
    if limit := getattr(atom, "limit", None):
        atom = limit.others
    return bool(atom) if converts.takes == "{1}" else not atom.isdisjoint(converts.takes)


class Converter(NamedTuple):
    """A card out that turns a mana into others."""
    converts: Conversion
    mana: list      # what it makes once paid, tagged (paid_atoms); empty for an ability with no {T}


class Turned(NamedTuple):
    """The mana that an ability with no {T} turns, as its source made it and as
    the pool holds it."""
    own: "ManaAtom"
    mana: "ManaAtom"


def mana_to_turn(mana: list, converts: Conversion, colours=lambda atom: atom) -> int | None:
    """The place of the one mana that an ability with no {T} turns: of those
    that pay for it the one of the fewest colours, as ``colours`` reads it,
    then of the fewest in all, the first."""
    return min((i for i, atom in enumerate(mana) if pays_conversion(converts, atom)),
               key=lambda i: (len(colours(mana[i])), len(mana[i])), default=None)


def turned_mana(atom, converts: Conversion) -> Turned:
    """One mana and what an ability with no {T} makes of it."""
    limit, makes = atom.limit, frozenset().union(*converts.makes.split())
    return Turned(atom, retag(atom, atom | makes, group=None,
                              limit=limit and limit._replace(others=limit.others | makes)))


class Conversions(NamedTuple):
    """What the turn's pool last read of a board with a card that turns a mana
    into others, each source by the id of its record. Replaced, never changed."""
    made: dict          # each unused source's mana, a converter's as with nothing paid
    converters: dict    # {id: Converter} of those
    payers: dict        # conversion_payers
    turned: dict        # for each converter with no {T}, the mana it turns (Turned); None once that was spent


def conversion_payers(made: dict, converters: dict, floating=(), before: dict | None = None,
                      used=frozenset()) -> dict:
    """For each converter with {T}, the sources with a mana that pays for it
    (pays_conversion), each with whether it does as it is or only once it is
    paid for itself: of the sources unused (``made``) and the mana ``floating``
    (None), which can only be spent as mana; and, from the turn's reading
    ``before``, of those ``used`` since, so a source spent as mana goes on
    paying for what was out with it, and pays for nothing that comes later. A
    source gone or tapped for anything else pays for nothing."""
    payers = {card: {source: free for source, free in by.items() if source is None or source in used
                     or source in made and card not in converters} for card, by in (before or {}).items()}
    for card, (converts, _) in converters.items():
        if converts.taps:
            by = payers.setdefault(card, {})
            if any(pays_conversion(converts, atom) for atom in floating):
                by[None] = True
            for source, atoms in made.items():
                if source != card:
                    if any(pays_conversion(converts, atom) for atom in atoms):
                        by[source] = True
                    elif source in converters and any(
                            pays_conversion(converts, atom) for atom in converters[source].mana):
                        by[source] = False
    return payers


def conversion_paid(card: int, payers: dict, asking: tuple = ()) -> bool:
    """Whether the ability of ``card`` that turns a mana into others is paid
    for: the one place that says so, off the whole turn's ``payers``
    (conversion_payers). A mana of another source pays for it, or one that
    another converter makes once it is paid for itself, never through a card
    ``asking`` for its own. One mana pays for a chain, since each converter
    gives one back.

    Which mana pays is not settled: it stays as it is, and the converter makes
    what the turn nets (paid_atoms). A turn's total is never above what the
    cards make in it, but for a source kept though its mana alone paid: the
    converter's mana spent, a Lotus Petal stays for a later turn, and a
    creature can still attack or a permanent be tapped for another cost
    (high). The colours read low where the mana that pays could come back as
    another colour, and high where it could also be a third colour, or is
    another converter's: it pays, and keeps a colour that the cards would have
    it give up."""
    asking = (*asking, card)
    return any(source not in asking and (free or conversion_paid(source, payers, asking))
               for source, free in payers.get(card, {}).items())


def converted_mana(made: dict, converters: dict, payers: dict) -> dict:
    """Each source's mana (``made``), a converter's as it is paid for
    (conversion_paid)."""
    return {source: converters[source].mana if source in converters and conversion_paid(source, payers) else atoms
            for source, atoms in made.items()} if converters else made


def urza_grant(present: list[dict]) -> frozenset:
    """The colours Urza, Lord High Artificer's "Tap an untapped artifact you
    control: Add {U}" gives each eligible artifact (an ``idleArtifacts``
    count term on a permanent whose mana is online)."""
    return frozenset().union(*(term[2] for p in present for term in p.get("manaBoard", ())
                               if term[0] == "count" and term[1][0] == "idleArtifacts"))


def urza_eligible(permanent: dict, profiles: dict) -> bool:
    """An artifact Urza taps for {U}: noncreature, with no mana of its own
    (tapping it loses nothing), and not one the goldfish needs untapped for
    something else: a combo-line or assembly-line member whose line needs it
    untapped, one with an activated ability of its own with {T} in its cost
    (``urzaKeep``, build_goldfish_context: Isochron Scepter; an Equipment
    such as Sword of Feast and Famine is tapped). One whose own {T} ability was
    used (The One Ring's draw) is tapped, so it offers nothing (board_mana)."""
    profile = profiles[permanent["name"]]
    words = profile["typeWords"]
    return (permanent["kind"] != "land" and "Artifact" in words and "Creature" not in words
            and not profile.get("urzaKeep") and not own_mana(permanent))


def own_mana(permanent: dict) -> bool:
    """Whether a permanent has mana of its own (lasting, one-shot, read on the
    battlefield or made of another's), as opposed to mana only a grant gives
    it."""
    return bool(permanent["manaAtoms"] or permanent.get("manaConverts") or permanent.get("manaOnce")
                or permanent.get("manaBoard"))


def mana_taps_it(permanent: dict, profiles: dict) -> bool:
    """Whether using the permanent's own mana taps it: an ability with {T},
    or a land's mana from a grant to every land when it has none of its own
    (Maze of Ith beside Urborg: the granted ability is "{T}: Add")."""
    return bool(profiles[permanent["name"]]["manaTapsSelf"]) or (
        permanent["kind"] == "land" and not own_mana(permanent))


def extra_fires(term: tuple, permanent: dict, atoms: list, profiles: dict, granted: set) -> str | None:
    """Whether a triggered "add an additional" term (mana_trigger) fires for
    one activation of ``permanent`` making ``atoms``: "always", "colourless"
    (Forsaken Monument on an activation that makes {C} or a colour: only when
    it makes {C}) or None."""
    source = term[1]
    profile = profiles[permanent["name"]]
    if not atoms:
        return None
    if source == "swampsTapped":
        return "always" if (permanent["kind"] == "land"
                            and board_has_type(permanent, "Swamp", profiles, granted)) else None
    if not profile["manaTapsSelf"]:
        return None
    if source == "creatureSources":
        return "always" if "Creature" in profile["typeWords"] else None
    # colorlessSources: "Whenever you tap a permanent for {C}".
    if any(atom == frozenset({"C"}) for atom in atoms):
        return "always"
    if len(atoms) == 1 and "C" in atoms[0]:
        return "colourless"
    return None


def permanent_mana(permanent: dict, permanents: list[dict], profiles: dict, turn: int,
                   extras: list, urza: frozenset, granted: set, grant: frozenset, paid: bool = False) -> list:
    """One untapped permanent's mana for the pool, tagged: its lasting mana
    (record_atoms; one activation's mana shares a group when it is all one
    colour; mana for one kind of spell, ``oneKind``, has its limit, and what an
    extra adds has none; ``paid``: with what it makes of another permanent's,
    paid_atoms), its one-shot mana unless spent, the {U} Urza gives it, and the
    extras the active triggers add for it (``extras``: (term, owner)). An
    extra that fires only on the colourless choice of an activation joins
    that activation's group, so it is made only when the activation makes
    {C}. ``grant``: the colours every land can make (land_grant), the same
    for each permanent of one board, so board_mana reads them once."""
    profile = profiles[permanent["name"]]
    order = spend_order(permanent, profiles, turn)
    reserve = bool(profile.get("manaReserve"))
    taps = mana_taps_it(permanent, profiles)
    group = id(permanent) if profile["manaOneColour"] else None
    lasting = list(record_atoms(permanent, permanents, profiles, turn, grant))
    if paid:
        lasting = paid_atoms(permanent, lasting)
    once = [] if permanent.get("onceSpent") else list(permanent.get("manaOnce", ()))
    once_group = group
    lasting_extra, once_extra = [], []
    for term, _owner in extras:
        fires = extra_fires(term, permanent, lasting, profiles, granted)
        if fires:
            lasting_extra.append(term[2])
            if fires == "colourless":
                group = group or id(permanent)
        # Monument also fires on one-shot {C} (Basalt Monolith): that extra
        # is one-shot too.
        fires_once = (extra_fires(term, permanent, once, profiles, granted)
                      if term[1] == "colorlessSources" else None)
        if fires_once:
            once_extra.append(term[2])
            if fires_once == "colourless":
                once_group = once_group or id(permanent)
    tagged = tag_atoms(lasting + lasting_extra, permanent, order, group=group, reserve=reserve, taps=taps)
    if kind := profile.get("oneKind"):
        others = record_atoms({**permanent, "manaAtoms": kind.others}, permanents, profiles, turn, grant)
        every_type = any(profiles[p["name"]].get("everyCreatureType") for p in permanents)
        spells = kind.if_every_type if every_type else kind.spells
        for atom, other in itertools.zip_longest(tagged[:len(lasting)], others[:len(lasting)], fillvalue=frozenset()):
            atom.limit = Limit(spells, other, id(permanent))
    tagged += tag_atoms(once + once_extra, permanent, max(order, 1), once=True, group=once_group,
                        taps=taps)
    if permanent.get("tapped"):
        # Tapped (it attacked, or a {T} ability of its own was used): only a
        # permanent whose mana does not tap it gets here (board_mana: Urza's
        # own {U}, which taps his Construct), and Urza taps only untapped
        # artifacts.
        return tagged
    if urza and urza_eligible(permanent, profiles):
        tagged += tag_atoms([urza], permanent, 0, reserve=reserve, taps=True)
    return tagged


def board_mana(permanents: list[dict], turn: int, profiles: dict, used=frozenset()) -> list:
    """The mana the goldfish battlefield offers (board_sources), a converter's
    as it is paid for (converted_mana) with nothing spent or floating."""
    made, converters = board_sources(permanents, turn, profiles, used)
    payers = conversion_payers(made, converters)
    return [atom for atoms in converted_mana(made, converters, payers).values() for atom in atoms]


def board_sources(permanents: list[dict], turn: int, profiles: dict, used=frozenset()) -> tuple[dict, dict]:
    """(each source's mana by its id, {id: Converter} of the permanents that
    turn a mana into others, whose own mana is as with nothing paid). The mana
    the goldfish battlefield offers now, tagged (ManaAtom): each
    permanent whose mana is online (a Saga's only while it lasts) and not yet
    used this turn (``used``: GoldfishManaPool.tapped), untapped or with mana
    that does not tap it (Urza's own {U}, after he attacked), with the extras
    the active triggers add for it (Crypt Ghast, Badgermole Cub, Forsaken
    Monument; the Cub's earthbent land as a source of its own), the {U}
    Urza gives each untapped eligible artifact, and a grant to every land on
    a land with no mana of its own (Maze of Ith beside Urborg or Chromatic
    Lantern; a fetch land left with nothing to find). GoldfishManaPool's
    unspent mana is always this, as converted, plus mana already floating
    (refresh_pool)."""
    present = [p for p in permanents
               if p["manaActiveTurn"] <= turn and p.get("manaLastTurn", turn) >= turn]
    extras = [(term, owner) for owner in present for term in owner.get("manaBoard", ())
              if term[0] == "extra"]
    urza = urza_grant(present)
    grant = land_grant(permanents, profiles)
    sources = [p for p in present
               if id(p) not in used
               and (not p.get("tapped") or not mana_taps_it(p, profiles))
               and (own_mana(p) or (urza and urza_eligible(p, profiles))
                    or (grant and p["kind"] == "land"))]
    granted = ({profiles[p["name"]]["eachLandIs"] for p in permanents if p["kind"] == "land"} - {None}
               if sources else set())
    out = {id(permanent): permanent_mana(permanent, permanents, profiles, turn, extras, urza, granted, grant)
           for permanent in sources}
    for term, owner in extras:
        if term[3]:
            # The earthbent land: a land creature, tapped for mana, that the
            # goldfish does not keep a record of.
            land = owner.setdefault("earthbentLand", {"name": f"{owner['name']} (earthbent land)"})
            if id(land) not in used:
                out[id(land)] = tag_atoms([term[2]] * term[3], land, 0, taps=True)
    return out, {id(permanent): Converter(converts, permanent_mana(
        permanent, permanents, profiles, turn, extras, urza, granted, grant, paid=True) if converts.taps else [])
        for permanent in sources if (converts := permanent.get("manaConverts"))}


def board_key(permanents: list[dict], used) -> tuple:
    """What board_mana reads that can change during a turn: which permanents
    are on the battlefield, which are tapped or spent other than by this
    turn's spending, their imprinted mana, readiness, combat and online
    turn."""
    return tuple([(id(p), bool(p.get("tapped")) and id(p) not in used,
                   bool(p.get("onceSpent")) and id(p) not in used, id(p["manaAtoms"]),
                   p.get("combatReadyTurn"), p.get("combat"), p["manaActiveTurn"]) for p in permanents])


def refresh_pool(pool: "GoldfishManaPool", permanents: list[dict], profiles: dict,
                 turn: int) -> "GoldfishManaPool":
    """Read the pool's unspent mana from the board again (invariant I1): it is
    the mana already floating (no source, or a source this turn has used)
    plus board_mana for every permanent not yet used. Called after every
    resolution (a cast, a land put onto the battlefield, a permanent leaving,
    a trigger or grant source entering); mana new to the pool counts as
    added (availableMana, GoldfishManaPool.convert). Returns the pool, changed
    in place."""
    if pool.turn is None:
        pool.turn = turn
    key = board_key(permanents, pool.tapped)
    if key == pool.board_key:
        return pool
    made, converters = board_sources(permanents, turn, profiles, pool.tapped)
    if pool.lasting_only:
        made = {source: [atom for atom in atoms if not atom.once] for source, atoms in made.items()}
    pool.convert(made, converters)
    pool.board_key = key
    # Every record the pool has read stays alive for the turn (records): the
    # ids board_key, tapped and tapping hold stay unique, a source that
    # sacrificed itself included.
    pool.records.update({id(p): p for p in permanents})
    return pool


def cost_vector(cost: dict) -> tuple:
    """A cost's mana, one count per kind (generic, then W, U, B, R, G, C, then
    each of the ten two-colour hybrid pairs, gate_tags_lib.HYBRID_PAIRS)."""
    hybrid = cost.get("hybrid", ())
    return (tuple(cost.get(key, 0) for key in COST_KEYS)
            + tuple(sum(1 for pip in hybrid if pip == pair) for pair in HYBRID_PIPS))


def payable_assignments(fixed: list[dict], options: list[list[dict]], leaf_ok) -> list[dict]:
    """The costs of every way to fill each entry of ``options`` with a
    different choice (rule B7), keeping only the cheapest (Pareto-minimal:
    no other cost is at most as much in every kind of mana).

    ``options[i]`` lists the ways to supply the i-th missing piece or open
    slot, each a dict with ``uses`` (the cards it takes; no two choices of
    one assignment share one) and
    ``cost``. ``fixed`` is paid by every assignment. ``leaf_ok(chosen)``
    decides whether a full assignment's extra costs find their objects. A
    check is ready when any returned cost is payable, so the cost a dearer
    assignment would add is never needed.
    """
    frontier: list[tuple[tuple, dict]] = []

    def covered(vector: tuple) -> bool:
        return any(all(a <= b for a, b in zip(other, vector)) for other, _ in frontier)

    def search(index: int, used: frozenset, parts: list[dict], chosen: list[dict]) -> None:
        cost = combine_mana_costs(fixed + parts)
        vector = cost_vector(cost)
        if covered(vector):
            return  # every completion costs at least as much as a cost already kept
        if index == len(options):
            if leaf_ok(chosen):
                frontier[:] = [(other, kept) for other, kept in frontier
                               if not all(a <= b for a, b in zip(vector, other))]
                frontier.append((vector, cost))
            return
        for option in options[index]:
            if option["uses"] & used:
                continue
            search(index + 1, used | option["uses"], parts + [option["cost"]], chosen + [option])

    search(0, frozenset(), [], [])
    return [cost for _, cost in frontier]


def creature_now(profile: dict, permanents: list[dict], profiles: dict) -> bool:
    """Whether a permanent on the goldfish battlefield is a creature: its
    battlefield face's type line says so, and one that is a creature only
    while a condition holds (``conditionalCreature``) is one only when that
    condition is a devotion (``creatureDevotion``) met on ``permanents``
    (devotion_to, its own mana cost included)."""
    devotion = profile["creatureDevotion"]
    return "Creature" in profile["typeWords"] and (not profile["conditionalCreature"] or (
        devotion is not None and devotion_to(devotion[0], permanents, profiles) >= devotion[1]))


def extra_cost_objects(permanents: list[dict], hand: list[str], profiles: dict, commander_name: str,
                       excluded: set[str]) -> list[tuple]:
    """The objects that can pay an extra cost (rule B5), as (key, card name,
    the kinds it pays): a non-land permanent to sacrifice (a creature, a
    green creature, an artifact) or as the bargain object (an artifact or an
    enchantment), read on its battlefield face; a creature card in hand to
    discard (its front face). Never the commander, a card named in
    ``excluded``, or a permanent whose mana comes from sacrificing it (Lotus
    Petal: its mana is already in the pool). A land permanent and a token
    never pay one: the goldfish keeps tokens as counts, not objects. A
    creature only while a condition holds (``conditionalCreature``) is a
    creature to sacrifice only when that condition is a devotion
    (``creatureDevotion``) met on this battlefield, the god's own mana cost
    included (devotion_to): Mogis, God of Slaughter at devotion to black and
    red of seven or more. Below it, it is still the bargain object as an
    enchantment, and in the hand a creature card to discard. The devotion is
    read once, from ``permanents`` as the check starts: a cast that would add
    to it this turn is not counted (reads too little), nor a sacrifice that
    would lower it (reads too much: two gods whose creature status depends on
    devotion, both at their thresholds, both count, though sacrificing one
    could turn the other off; no deck holds two such gods)."""
    objects = []
    for index, record in enumerate(permanents):
        name = record["name"]
        if record["kind"] == "land" or name == commander_name or name in excluded:
            continue
        profile = profiles[name]
        if profile["onceLeaves"]:
            continue
        words = profile["typeWords"]
        kinds = set()
        if creature_now(profile, permanents, profiles):
            kinds.add("sacrifice-creature")
            if "G" in profile["colors"]:
                kinds.add("sacrifice-green-creature")
        if "Artifact" in words:
            kinds |= {"sacrifice-artifact", "bargain"}
        if "Enchantment" in words:
            kinds.add("bargain")
        if kinds:
            objects.append((("battlefield", index), name, frozenset(kinds)))
    for index, name in enumerate(hand):
        if name != commander_name and name not in excluded and "Creature" in profiles[name]["libraryTypeWords"]:
            objects.append((("hand", index), name, frozenset({"discard-creature"})))
    return objects


def objects_found(kinds: list[str], objects: list[tuple], used_names: set[str],
                  keeps=lambda taken: True) -> bool:
    """Whether every extra cost in ``kinds`` takes its own object (one object
    per cost) that is not a card the assignment uses, such that
    ``keeps(the keys taken)`` holds."""
    candidates = [[obj for obj in objects if kind in obj[2] and obj[1] not in used_names] for kind in kinds]

    def search(index: int, taken: frozenset) -> bool:
        if index == len(kinds):
            return keeps(taken)
        return any(search(index + 1, taken | {obj[0]}) for obj in candidates[index] if obj[0] not in taken)

    return search(0, frozenset())


def combo_ready_this_turn(turn: int, hand: list[str], permanents: list[dict], library: list[str],
                          exiled: set[str], combo_lines: list[dict], profiles: dict,
                          pool: "GoldfishManaPool", commander_name: str = "") -> bool:
    """Whether any combo line is fully assembled and payable this turn: one of
    combo_line_costs is payable from ``pool``, the mana still unspent this
    turn after the main-phase casts (DEC-937), not a fresh turn pool."""
    return any(pool.can_cast(cost) for cost in combo_line_costs(
        turn, hand, permanents, library, exiled, combo_lines, profiles, commander_name))


def combo_line_costs(turn: int, hand: list[str], permanents: list[dict], library: list[str], exiled: set[str],
                     combo_lines: list[dict], profiles: dict, commander_name: str = "") -> list[dict]:
    """The costs that put each combo line together this turn, the cheapest
    (payable_assignments) of every way to supply its missing pieces: the
    costs a spend keeps the combo gate by keeping one of payable.

    A piece on the non-land battlefield costs nothing; one in hand costs its
    cost (a ``minX`` piece at its line's minX: Walking Ballista beside
    Heliod, Sun-Crowned is priced at X = 2). A missing piece is supplied by a
    substitute in hand, as the line's ``deliveries`` (combo_deliveries) say:
    a tutor or recursion card whose tags allow the piece, paying its use and,
    when the piece goes to the hand or is cast from the graveyard, the piece;
    onto the battlefield it is not paid and never supplies a minX piece, the
    startPiece or a castFromHand piece; bargained Beseech the Mirror casts a
    piece of mana value 4 or less free (not a minX or castFromHand piece);
    nothing supplies the commander. Where the piece is (card_zone, off
    ``library``, ``hand``, ``permanents`` and ``exiled``) decides which of
    them count (piece_supply): a tutor for a piece in the library; a recursion
    card for one in the graveyard, or, with one of its ``feeders`` in the hand
    and paid too, for one in the library (one use of both cards, one piece;
    where the recursion card needs a second card in the graveyard, only while
    the library holds one). A piece in the graveyard is also cast from there,
    its cost paid, when another piece of the line allows it
    (GRAVEYARD_CAST_PIECES: Underworld Breach) and the graveyard
    (graveyard_size) holds that many other cards, none of them a piece of the
    line, for each of the line's pieces there: the escapes that put the line
    together; those of its later loops are not counted. Every assignment of the missing pieces to different cards
    is tried (rule B7). One use per card (B6): a card that is a piece in hand
    supplies another piece only if it is a permanent, paying only its
    ``*_cost`` on top of the cast already counted (Sun Titan cast as a piece
    returns Kaya's Ghostform); an instant or sorcery piece is never also a
    substitute. Each extra cost takes its own object (extra_cost_objects),
    never a piece of the line.

    A line's ``startPiece`` is the piece its loop starts by casting (Sensei's
    Divining Top tapped onto the library and recast through Mystic Forge, or
    redrawn and cast with Echoes of Eternity). On the battlefield it is free
    only if it was the last of the line's pieces to enter, this turn (its
    record has ``enteredTurn == turn`` and every other piece's record comes
    before it in ``permanents``); out since an earlier turn its cost is paid
    again (a minX piece at its minX); entered this turn before a partner, the
    line is not ready this turn. Missing, it is supplied only by a route that
    casts it. A line whose loop recasts the piece from the battlefield
    (Mystic Forge) pays its cost again, a one-mana restart; a line that needs
    it cast from the hand (Echoes of Eternity) also lists it in castFromHand,
    so on the battlefield it never counts there. The goldfish does not plan its casts
    around the start piece: it casts line pieces cheapest first, so a start
    piece cast in the same turn as its last partner lands first and the line
    waits a turn.

    A minX piece already on the battlefield counts whatever X it entered
    with. Walking Ballista, the only such piece in the fleet, is reserved as
    a line piece with {X} (decision C, build_goldfish_context), so the cast
    loop never casts it, a cascade declines it and a deploy never takes it;
    the hatch, the other free put the goldfish models, is in no deck that
    holds it.

    The combo-line corrections' fields (owner decision 27, 2026-11-25;
    extract_combo_lines):

    - ``needsCreature``: the line is ready only with that many creatures on
      the battlefield that are not its pieces (creature_now: a land creature
      counts, a Theros god at its devotion), and an extra cost never takes
      one of them below that many; tokens are not objects here, so they are
      not seen.
    - ``castFromHand``: such a piece counts in the hand (its cost paid) or
      supplied by a route that casts it (combo_deliveries); on the
      battlefield the line is not ready.
    - ``readyPieces``: such a piece counts once its record shows it entered
      on an earlier turn (whether it is untapped is not checked). One that
      entered this turn, is in the hand or is supplied takes one of the
      line's ``readyHaste`` sources, chosen with the rest of the assignment,
      so the cheapest payable is kept: a static grant on the battlefield,
      free, for any number of pieces; an Equipment on the battlefield, its
      equip added, or an instant in the hand, its cost added, each for one
      piece. A source an assignment relies on is never an extra cost's
      object. With no source the line is not ready.
    - ``extraCost`` is added to the line's cost each time it is counted.
    """
    costs = []
    if not combo_lines:
        return costs
    battlefield_names = {permanent["name"] for permanent in permanents if permanent["kind"] != "land"}
    hand_names = set(hand)
    # The latest record of each non-land permanent, for the readyPieces rule.
    records = {permanent["name"]: permanent for permanent in permanents if permanent["kind"] != "land"}
    # Entry position of each non-land permanent (latest copy), for the startPiece rule.
    entry_index = (
        {p["name"]: idx for idx, p in enumerate(permanents) if p["kind"] != "land"}
        if any(line["startPiece"] for line in combo_lines) else {}
    )
    for line in combo_lines:
        # The creatures the line may target (needsCreature), by their keys in
        # extra_cost_objects: those on the battlefield, a land creature
        # included, that are not its pieces. No extra cost may take them below
        # the count (leaf_ok).
        targets = frozenset(("battlefield", index) for index, permanent in enumerate(permanents)
                            if permanent["name"] not in line["pieces"]
                            and creature_now(profiles[permanent["name"]], permanents, profiles)
                            ) if line["needsCreature"] else frozenset()
        if len(targets) < line["needsCreature"]:
            continue  # no creature to target
        start_piece = line["startPiece"]
        start_recast = False
        if start_piece in entry_index:
            start_idx = entry_index[start_piece]
            if permanents[start_idx].get("enteredTurn") != turn:
                start_recast = True  # out since an earlier turn: cast it again
            elif not all(other in entry_index and entry_index[other] < start_idx
                         for other in line["pieces"] if other != start_piece):
                continue  # entered this turn before a partner: no restart this turn
        fixed, missing, ready = [], [], True
        for piece, piece_cost in zip(line["pieces"], line["costs"]):
            if piece in battlefield_names:
                if piece in line["castFromHand"]:
                    ready = False  # on the battlefield it is not cast during the combo
                    break
                if piece == start_piece and start_recast:
                    fixed.append(piece_cost)
                continue
            if piece in hand_names:
                fixed.append(piece_cost)
                continue
            missing.append(piece)
        # Every option below for a missing piece takes a delivery whose card is
        # in the hand or whose role needs no card there. A piece with no such
        # delivery gets none, whatever its zone, and the line then adds no
        # cost: leave it before the haste sources and zones are read.
        if not all(any(delivery["card"] in hand_names or delivery["role"] in ROLES_FROM_NO_CARD
                       for delivery in line["deliveries"][piece]) for piece in missing):
            continue
        # Each ready piece not out since the turn began takes one of the line's
        # haste sources, chosen with the rest of the assignment (the cheapest
        # payable is kept): a static grant on the battlefield, free and for any
        # number of pieces; an Equipment on the battlefield at its equip, or an
        # instant in the hand at its cost, one piece each. A source an option
        # relies on is no object for an extra cost (leaf_ok: it is a card the
        # assignment uses).
        haste = line["readyHaste"]
        options = []
        for piece in line["readyPieces"] if ready else ():
            if piece in records and records[piece].get("enteredTurn", turn) < turn:
                continue  # on the battlefield since the turn began
            grants = ([{"uses": frozenset(), "card": name, "kinds": (), "cost": combine_mana_costs([])}
                       for name in haste["static"] if name in battlefield_names]
                      + [{"uses": frozenset({name}), "card": name, "kinds": (), "cost": cost}
                         for name, cost in haste["equip"].items() if name in battlefield_names]
                      + [{"uses": frozenset({name}), "card": name, "kinds": (), "cost": cost}
                         for name, cost in haste["instant"].items() if name in hand_names])
            if not grants:
                ready = False  # a piece not ready and nothing to haste it
                break
            options.append(sorted(grants, key=lambda option: option["cost"]["total"]))
        if not ready:
            continue
        if line["extraCost"] is not None:
            fixed.append(line["extraCost"])
        hand_pieces = {piece for piece in line["pieces"]
                       if piece in hand_names and piece not in battlefield_names}
        supplied = []
        zones = {piece: card_zone(piece, library, hand, permanents, exiled, commander_name) for piece in missing}
        in_graveyard = sum(zone is Zone.GRAVEYARD for zone in zones.values())
        for piece in missing:
            piece_options = []
            for delivery in line["deliveries"][piece]:
                card, use = delivery["card"], delivery["use"]
                supply = piece_supply(zones[piece], delivery["role"])
                if supply is Supply.NO:
                    continue
                if supply is Supply.WITH_OTHER_CARDS:
                    others = graveyard_size(line["deckCards"], library, hand, permanents, exiled,
                                            commander_name) - in_graveyard
                    if others >= delivery["others"] * in_graveyard:
                        # Uses no card: ``card`` is a piece, counted and paid as one.
                        piece_options.append({"uses": frozenset(), "card": card, "kinds": delivery["kinds"],
                                              "cost": combine_mana_costs(delivery["parts"])})
                    continue
                if card not in hand_names:
                    continue
                if card in hand_pieces:
                    if not use["frontPermanent"]:
                        continue  # an instant or sorcery piece is not also a substitute
                    base = use["abilityCost"]  # its cast is already paid as the piece
                else:
                    base = use["useCost"]
                cost = combine_mana_costs([base] + delivery["parts"])
                if supply is Supply.READY:
                    piece_options.append({"uses": frozenset({card}), "card": card, "kinds": delivery["kinds"],
                                          "cost": cost})
                    continue
                for feeder in delivery["feeders"]:
                    if (feeder["card"] in hand_names and feeder["card"] not in hand_pieces
                            and sum(name in feeder["others"] for name in library) >= feeder["othersNeeded"]):
                        piece_options.append({"uses": frozenset({card, feeder["card"]}), "card": card,
                                              "kinds": delivery["kinds"] + feeder["kinds"],
                                              "cost": combine_mana_costs([cost, feeder["cost"]])})
            if not piece_options:
                break
            supplied.append(sorted(piece_options, key=lambda option: option["cost"]["total"]))
        if len(supplied) < len(missing):
            continue
        options += supplied
        if not options:
            costs.append(combine_mana_costs(fixed))
            continue
        line_objects = []

        def leaf_ok(chosen: list[dict], pieces=frozenset(line["pieces"]), line_objects=line_objects,
                    targets=targets, need=line["needsCreature"]) -> bool:
            kinds = [kind for option in chosen for kind in option["kinds"]]
            if not kinds:
                return True
            if not line_objects:
                line_objects.append(extra_cost_objects(permanents, hand, profiles, commander_name, set(pieces)))
            used = {name for option in chosen for name in option["uses"] | {option["card"]}}
            return objects_found(kinds, line_objects[0], used, lambda taken: len(targets - taken) >= need)

        costs.extend(payable_assignments(fixed, options, leaf_ok))
    return costs


def combo_assembled_this_turn(turn: int, hand: list[str], permanents: list[dict],
                              library: list[str], assembly_line: dict, profiles: dict,
                              pool: "GoldfishManaPool", commander_name: str = "") -> bool:
    """Whether every slot of one combo can be filled this turn (DEC-363): one
    of assembly_tutor_cost is payable from ``pool``, the mana still unspent
    this turn after the main-phase casts (DEC-937)."""
    return any(pool.can_cast(cost) for cost in assembly_tutor_cost(
        hand, permanents, library, assembly_line, profiles, commander_name))


def assembly_tutor_cost(hand: list[str], permanents: list[dict], library: list[str],
                        assembly_line: dict, profiles: dict, commander_name: str = "") -> list[dict]:
    """The costs of the tutors that fill a combo's open slots, the cheapest
    of every way to fill them (payable_assignments): ``[nothing]`` when every
    slot is filled, ``[]`` when the slots cannot be filled this turn whatever
    the mana.

    A slot is filled by a drawn member (in hand or on the battlefield, lands
    included); the commander slot fills itself from the command zone. An
    open slot is filled by a tutor in hand, as the line's ``fetches``
    (assembly_fetches) say: one whose tags allow a member still in the
    library, paying the tutor's use and the X paid, never the piece; each
    tutor fills one slot (and each member belongs to one slot only,
    build_combo_assembly_lines). Recursion cards fill none. Extra
    costs each take their own object (extra_cost_objects), and every filled
    slot keeps one drawn member that pays nothing: a member may be sacrificed,
    discarded or bargained, or, as a tutor that is an instant or sorcery,
    cast, only if another drawn member of its slot is left. A member that is
    a permanent tutor stays when cast (B6: it pays its cast).
    """
    slots = assembly_line["slots"]
    drawn = {permanent["name"] for permanent in permanents} | set(hand)
    open_slots = [index for index, slot in enumerate(slots)
                  if not slot["isCommander"] and not any(member in drawn for member in slot["members"])]
    if not open_slots:
        return [combine_mana_costs([])]
    hand_names, library_set = set(hand), set(library)
    options = []
    for index in open_slots:
        slot_options = [{"uses": frozenset({fetch["card"]}), "card": fetch["card"],
                         "use": fetch["use"], "kinds": fetch["kinds"], "cost": fetch["cost"]}
                        for fetch in assembly_line["fetches"][index]
                        if fetch["card"] in hand_names and fetch["member"] in library_set]
        if not slot_options:
            return []
        options.append(sorted(slot_options, key=lambda option: option["cost"]["total"]))
    # The drawn members of each filled slot, as object keys.
    filled = [{("battlefield", i) for i, permanent in enumerate(permanents) if permanent["name"] in slot["members"]}
              | {("hand", i) for i, card in enumerate(hand) if card in slot["members"]}
              for index, slot in enumerate(slots) if not slot["isCommander"] and index not in open_slots]
    line_objects = []

    def leaf_ok(chosen: list[dict]) -> bool:
        spent = {("hand", hand.index(option["card"])) for option in chosen if not option["use"]["frontPermanent"]}
        kinds = [kind for option in chosen for kind in option["kinds"]]
        if kinds and not line_objects:
            line_objects.append(extra_cost_objects(permanents, hand, profiles, commander_name, set()))
        return objects_found(kinds, line_objects[0] if kinds else [], {option["card"] for option in chosen},
                             lambda taken: all(keys - taken - spent for keys in filled))

    return payable_assignments([], options, leaf_ok)


def costs_in_reach(turn: int, hand: list[str], permanents: list[dict], library: list[str], exiled: set[str],
                   context: dict, combo_lines: list[dict]) -> list[dict]:
    """combo_line_costs of the ``combo_lines`` whose every piece is in reach,
    whatever turn the line then works: a piece that waits a turn counts
    (``readyPieces``, ``startPiece``), and so does a commander still in the
    command zone, whose cost is added to the lines that name it."""
    commander_name, profiles = context["commanderName"], context["profiles"]
    lines = [dict(line, readyPieces=[], startPiece=None) for line in combo_lines]
    waiting = ([] if any(permanent["name"] == commander_name for permanent in permanents)
               else [line for line in lines if commander_name in line["pieces"]])
    costs = combo_line_costs(turn, hand, permanents, library, exiled,
                             [line for line in lines if line not in waiting], profiles, commander_name)
    if waiting:
        cost = profiles[commander_name]["manaCost"]
        costs += combo_line_costs(
            turn, hand, permanents + [{"name": commander_name, "kind": "spell", "enteredTurn": 0}], library, exiled,
            [dict(line, extraCost=combine_mana_costs([cost] + ([line["extraCost"]] if line["extraCost"] else [])))
             for line in waiting], profiles, commander_name)
    return costs


def top_tutor_choice(finds: frozenset, turn: int, hand: list[str], permanents: list[dict], library: list[str],
                     exiled: set[str], context: dict, combo_ready: bool, assembled: bool,
                     tutor: str | None = None) -> str | None:
    """The card a tutor that can find ``finds`` puts on top of the library at
    the end of the last opponent's turn, or None when it is not worth a cast
    (owner-approved 2027-01-01). It changes nothing: the game as it stands is
    read only. ``turn`` is the turn whose draw takes the card;
    ``combo_ready`` and ``assembled``: whether a combo line was ready, and an
    assembly line assembled, on an earlier turn. ``tutor``: its name before
    its cast, while ``hand`` still holds it: what is complete already is read
    with it there, and what the card completes with it spent, a graveyard
    card (GRAVEYARD_CAST_PIECES); a line that the spent tutor completes with
    no card drawn is not the card's. None after its cast.

    The card must complete a line: with it in the hand, every piece is on
    the battlefield, in the hand or supplied by another card of the hand
    (costs_in_reach, assembly_tutor_cost), whether or not the next turn's mana
    pays for it. None once a combo line is complete already or was ready
    before, and while a DRAW_STOPPERS permanent is out. A combo line comes
    before an assembly line, and an assembly line is completed only while none
    is complete and none was assembled before. Between combo lines, the card
    that leaves the least mana to pay; between assembly lines, a combo line's
    piece first, then the least mana, the card's own cost counted. A tie goes
    by name."""
    found = sorted(finds.intersection(library))
    if not found or combo_ready or any(permanent["name"] in DRAW_STOPPERS for permanent in permanents):
        return None
    combo_lines = context["comboLines"]
    if costs_in_reach(turn, hand, permanents, library, exiled, context, combo_lines):
        return None

    def least(costs: list[dict]) -> int:
        return min(cost["total"] for cost in costs)

    spent = list(hand)
    if tutor is not None:
        spent.remove(tutor)
        combo_lines = [line for line in combo_lines
                       if not costs_in_reach(turn, spent, permanents, library, exiled, context, [line])]
    drawn = [(card, spent + [card], [other for other in library if other != card]) for card in found]
    combo = [(least(costs), card) for card, cards, rest in drawn
             if (costs := costs_in_reach(turn, cards, permanents, rest, exiled, context, combo_lines))]
    if combo:
        return min(combo)[1]
    profiles = context["profiles"]

    def fills(line: dict, cards: list[str], rest: list[str]) -> list[dict]:
        return assembly_tutor_cost(cards, permanents, rest, line, profiles, context["commanderName"])

    lines = context["assemblyLines"]
    if assembled or any(fills(line, hand, library) for line in lines):
        return None
    combo_pieces = {piece for line in context["comboLines"] for piece in line["pieces"]}
    assembly = [(card not in combo_pieces, least(costs) + profiles[card]["manaCost"]["total"], card)
                for line in lines for card, cards, rest in drawn if (costs := fills(line, cards, rest))]
    return min(assembly)[2] if assembly else None


def metrics_from_board(turn: int, permanents: list[dict], profiles: dict, commander_name: str,
                       commander_in_play: bool, cumulative_damage: float,
                       meaningful_threshold: int, combo_ready_ever: bool,
                       extra_combat: float = 0.0, available_mana: int = 0,
                       table_thirds: int | None = None) -> dict:
    """Summarize goldfish board state at end of turn.

    ``extra_combat`` carries damage from sources outside the permanent list
    (the DEC-404 token ledger, which the token makers also feed).
    ``available_mana`` is the mana the pilot could have spent this turn: the
    turn's pool as it was built plus every mana added during the turn
    (GoldfishManaPool.added: cast triggers, sources and lands that came online
    untapped, mana of lands given up or a Saga leaving after it was tapped).
    The board counts (lands, ramp, threats, pressure) are read after the
    turn's end-of-turn actions (land fetches, a Saga leaving).
    ``table_thirds`` (a deck with COMMANDER_PING_ENGINE only, else None and
    left out): E in thirds of a point (new_ping_state), reported as
    tableDamage in points, and tableKill, whether E has reached 40 (120
    thirds): the average damage per opponent from pings and burn.
    """
    lands = sum(1 for permanent in permanents if permanent["kind"] == "land")
    ramp = sum(1 for permanent in permanents if permanent["kind"] == "ramp")
    threats = sum(1 for permanent in permanents if permanent["isThreat"])
    pressure = sum(permanent["impact"] for permanent in permanents if permanent["kind"] != "land")
    combat = extra_combat + sum(
        permanent["combat"] for permanent in permanents
        if permanent["combat"] > 0 and permanent["combatReadyTurn"] <= turn
    )
    meaningful = pressure >= meaningful_threshold or threats >= 2 or (commander_in_play and pressure >= meaningful_threshold - 1)
    table = {} if table_thirds is None else {
        "tableDamage": table_thirds / 3,
        "tableKill": 1 if table_thirds >= 3 * GOLDFISH_LETHAL_DAMAGE_PROXY else 0,
    }
    return {
        "lands": lands,
        "ramp": ramp,
        "threats": threats,
        "availableMana": available_mana,
        "pressure": pressure,
        "combat": combat,
        "cumulativeDamage": cumulative_damage,
        "commanderCast": 1 if commander_in_play else 0,
        "firstThreat": 1 if threats > 0 else 0,
        "meaningfulBoard": 1 if meaningful else 0,
        "lethalProxy": 1 if cumulative_damage >= GOLDFISH_LETHAL_DAMAGE_PROXY else 0,
        "comboLethal": 1 if combo_ready_ever else 0,
        **table,
    }


def put_land_onto_battlefield(land_name: str, turn: int, tapped: bool, permanents: list[dict],
                              battlefield_lands: list[dict], profiles: dict,
                              commander_colors: list[str], played: bool = True, held: Collection[int] = ()) -> dict:
    """Record a land entering the goldfish battlefield and return its record.

    A card with two land faces (a Pathway) played from the hand enters as the
    face that adds a commander colour not yet among the lands, then the one
    whose colour the fewer lands in the hand make (``held``, colours_held), then
    the front, as in the mana simulations (mana_engine_lib.face_to_play); put
    onto the battlefield (``played=False``: a land search, a fetch land's crack)
    it enters front face up. A Saga's mana lasts its ``manaTurns``; then it
    leaves (leave_battlefield).
    A land that enters tapped is tapped until the next untap step (one
    state for every own-{T} check). The record carries the land's one-shot
    and on-cast mana too.
    """
    profile = profiles[land_name]
    atoms = profile["manaAtoms"]
    if profile["landFaces"] and not played:
        atoms = profile["landFaces"][0]
    elif profile["landFaces"]:
        faces = [(mana_bits(face) & mana_bits([commander_colors]),) for face in profile["landFaces"]]
        atoms = profile["landFaces"][faces.index(face_to_play(
            faces, colours_out(permanents, profiles, turn, commander_colors), held))]
    record = {
        "name": land_name,
        "kind": "land",
        "manaAtoms": atoms,
        "manaConverts": profile["manaConverts"],
        "manaOnce": profile["manaOnce"],
        "manaBoard": profile["manaBoard"],
        "manaOnCast": profile["manaOnCast"],
        "manaLandfall": profile.get("manaLandfall", []),
        # A land creature (Dryad Arbor) is summoning sick: untapped, but its
        # {T} mana comes from the next turn.
        "manaActiveTurn": turn + (1 if tapped or "Creature" in profile["typeWords"] else 0),
        "landedTurn": turn,     # board_condition; not enteredTurn, which the combo check reads of its pieces
        "combatReadyTurn": 99,
        "impact": 0,
        "combat": 0,
        "isThreat": False,
        "tapped": tapped,
    }
    if profile["manaTurns"] is not None:
        record["manaLastTurn"] = turn + profile["manaTurns"] - 1
    permanents.append(record)
    battlefield_lands.append({
        "name": land_name,
        "colors": set().union(*atoms) if profile["landFaces"] else land_colors(profile),
        "isBasic": profile["isBasic"],
    })
    if isinstance(battlefield_lands, LandLedger):
        battlefield_lands.entered()
    return record


def leave_battlefield(record: dict, permanents: list[dict], battlefield_lands: list[dict],
                      sacrificed: bool = True) -> None:
    """A permanent leaves the battlefield: its record and, for a land, its
    entry in ``battlefield_lands``, so every later reading of the turn (land
    counts, conditions, board terms) no longer sees it. A land leaves only
    by a sacrifice, except one returned to the hand (``sacrificed`` False:
    Simic Growth Chamber's return); in a game with a land-sacrifice engine
    the sacrifice goes to its ledger (LandLedger.sacrificed)."""
    permanents[:] = [p for p in permanents if p is not record]
    if record["kind"] == "land":
        battlefield_lands.pop(next(i for i, land in enumerate(battlefield_lands)
                                   if land["name"] == record["name"]))
        if sacrificed and isinstance(battlefield_lands, LandLedger):
            battlefield_lands.sacrificed(record)


class LandLedger(list):
    """``battlefield_lands`` in a game of a deck with a LAND_SACRIFICE_ENGINE
    entry (rule 4): the same list of our lands, which also keeps our land
    cards in the graveyard (``graveyard``) and the drain (``drain``). Every
    land that enters passes put_land_onto_battlefield and every land that
    leaves passes leave_battlefield, which report here; a mill takes cards
    off the end of the library (the top) as a draw does."""

    def __init__(self, engine: dict, library: list[str], permanents: list[dict], profiles: dict,
                 commander_name: str) -> None:
        super().__init__()
        self.engine = engine
        self.library = library
        self.permanents = permanents
        self.profiles = profiles
        self.commander_name = commander_name
        self.graveyard: list[str] = []
        self.drain = 0

    def mill(self, count: int) -> None:
        """Mill ``count`` cards: the land cards among them (front face a
        land) join the graveyard."""
        for _ in range(count):
            if not self.library:
                return
            card = self.library.pop()
            if self.profiles[card]["libraryLand"]:
                self.graveyard.append(card)

    def entered(self) -> None:
        """A land of ours entered: each landfallMills card out mills."""
        for permanent in list(self.permanents):
            self.mill(self.engine["landfallMills"].get(permanent["name"], 0))

    def cast_entered(self, name: str) -> None:
        """A card cast from the hand resolved: an entryMills card mills."""
        self.mill(self.engine["entryMills"].get(name, 0))

    def sacrificed(self, record: dict) -> None:
        """A land of ours was sacrificed: a land card joins the graveyard,
        and with the commander at stationTarget counters or more the drain
        rises by drainPerLand times the drain multiplier in effect
        (land_engine_multiplier)."""
        if self.profiles[record["name"]]["libraryLand"]:
            self.graveyard.append(record["name"])
        if land_engine_counters(self.permanents, self.commander_name) >= self.engine["stationTarget"]:
            self.drain += self.engine["drainPerLand"] * land_engine_multiplier(self.engine, self.permanents)


def land_engine_context(config: dict, profiles: dict) -> dict:
    """The LAND_SACRIFICE_ENGINE entry with its costs read once: each
    station body's cost (its warp cost, else its mana cost) and power, each
    mass return's and mass sacrifice's activation (None: it counts from the
    hand only), and the commander's ability cost."""
    activations = {name: None if cost is None else parse_generic_mana_cost(cost, name)
                   for key in ("massReturns", "massSacrifices") for name, cost in config[key].items()}
    bodies = {name: {"cost": parse_generic_mana_cost(entry["warp"], name) if "warp" in entry
                     else profiles[name]["manaCost"],
                     "power": profiles[name]["printedPower"], "leaves": entry["leaves"]}
              for name, entry in config["stationBodies"].items() if name in profiles}
    triggers = {name: parse_generic_mana_cost(entry["cost"], name)
                for name, entry in config.get("drainMultipliers", {}).items() if entry["kind"] == "extraTrigger"}
    return dict(config, bodies=bodies, activations=activations, triggerCosts=triggers,
                abilityCost=parse_generic_mana_cost(config["commanderAbility"]["cost"], "commanderAbility"))


def land_engine_multiplier(engine: dict, permanents: list[dict]) -> int:
    """The drain-multiplier rule (owner-approved 2026-12-10): how many times
    each land sacrificed now drains drainPerLand. One trigger, and one more
    once the extraTrigger card is activated (``landEngineTrigger``: Lwaxana
    Troi, tapped for the game, "that ability triggers an additional time");
    each trigger doubled while the lifeLoss card is on the battlefield,
    tapped or not (Bloodletter of Aclazotz, "they lose twice that much life
    instead": the goldfish sacrifices lands only on our turn).
    check_land_sacrifice_engine allows one card of each kind."""
    kinds = engine.get("drainMultipliers", {})
    triggers = 1 + sum(1 for p in permanents if p.get("landEngineTrigger"))
    doublers = sum(1 for p in permanents if kinds.get(p["name"], {}).get("kind") == "lifeLoss")
    return triggers * 2 ** doublers


def land_engine_counters(permanents: list[dict], commander_name: str) -> int:
    """The charge counters on the commander (0 when it is not out)."""
    hull = next((p for p in permanents if p["name"] == commander_name), None)
    return 0 if hull is None else hull.get("chargeCounters", 0)


def land_engine_station(engine: dict, permanents: list[dict], profiles: dict, commander_name: str) -> bool:
    """Rule 2: with the commander out under stationTarget counters, tap our
    untapped creature cards with printed power 1 or more, the highest power
    first (then by name), each adding its printed power, until the counters
    reach stationTarget or none is left. Returns whether any was tapped."""
    hull = next((p for p in permanents if p["name"] == commander_name), None)
    if hull is None or hull.get("chargeCounters", 0) >= engine["stationTarget"]:
        return False
    tapped = False
    for record in sorted((p for p in permanents if p is not hull and not p.get("tapped")
                          and profiles[p["name"]]["printedPower"] >= 1
                          and creature_now(profiles[p["name"]], permanents, profiles)),
                         key=lambda p: (-profiles[p["name"]]["printedPower"], p["name"])):
        if hull.get("chargeCounters", 0) >= engine["stationTarget"]:
            break
        record["tapped"] = True
        hull["chargeCounters"] = hull.get("chargeCounters", 0) + profiles[record["name"]]["printedPower"]
        tapped = True
    return tapped


def land_engine_drops(engine: dict, permanents: list[dict]) -> int:
    """Part 3: the land drops this turn allows now: one, and landDrops'
    count for each such card on the battlefield."""
    return 1 + sum(engine["landDrops"].get(p["name"], 0) for p in permanents)


def land_engine_body(engine: dict, hand: list[str], counters: int, pool: "GoldfishManaPool") -> str | None:
    """Rule 3: the station body in the hand to cast now, or None. Of those
    the pool pays, the cheapest that brings the counters to stationTarget
    (of two at one cost, the one with more power); if none does, the one
    with the most power. Ties go by name."""
    bodies = engine["bodies"]
    payable = [name for name in sorted(set(hand) & set(bodies)) if pool.paying_for(name).can_cast(bodies[name]["cost"])]
    reaching = [name for name in payable if counters + bodies[name]["power"] >= engine["stationTarget"]]
    if reaching:
        return min(reaching, key=lambda name: (bodies[name]["cost"]["total"], -bodies[name]["power"], name))
    return min(payable, key=lambda name: (-bodies[name]["power"], name)) if payable else None


def land_engine_leave(when: str, permanents: list[dict], battlefield_lands: list[dict]) -> None:
    """Rule 3: the station bodies that leave the model now, at the end step
    ("end": a warp card exiled) or at our upkeep ("upkeep": a body with
    cumulative upkeep, left unpaid)."""
    for record in [p for p in permanents if p.get("landEngineLeaves") == when]:
        leave_battlefield(record, permanents, battlefield_lands)


def land_engine_saga(engine: dict, saga: str, turn: int, library: list[str], hand: list[str],
                     permanents: list[dict], battlefield_lands: list[dict], profiles: dict,
                     commander_colors: list[str]) -> None:
    """Part 2: as a Saga's last chapter resolves (before it is sacrificed),
    sagaFinds puts the first of its cards the library holds onto the
    battlefield (Urza's Saga: "Search your library for an artifact card with
    mana cost {0} or {1}, put it onto the battlefield"; Zuran Orb, else Sol
    Ring). The card is not cast: its board record is the cast path's
    (resolve_cast_effects), read against a pool of its own, since the turn's
    pool is built after the land drop and reads the card from the board."""
    found = next((card for card in engine["sagaFinds"].get(saga, ()) if card in library), None)
    if found is None:
        return
    library.remove(found)
    resolve_cast_effects(found, profiles[found], turn, GoldfishManaPool([], turn=turn), library, hand, permanents,
                         battlefield_lands, profiles, commander_colors)


def land_engine_pieces(engine: dict, names, hand: list[str], on_board: set[str], library: list[str],
                       profiles: dict, activations: bool) -> list[tuple[str, dict, str | None]]:
    """The pieces of one kind within reach, as (card, its cost in the line,
    the tutor that supplies it or None): on the battlefield its activation
    (with ``activations`` False, an outlet, free; a return or a mass
    sacrifice with none does not count there), in the hand its mana cost
    and its activation. Part 1: a piece still in the library, once for each
    tutor in the hand whose ``finds`` hold it: the tutor's mana cost (an {X}
    paid at the piece's mana value), then, put into the hand, the piece's
    mana cost; then its activation (put onto the battlefield, a return with
    none counts: Lumra's return is its entering)."""
    pieces = []
    for name in names:
        activation = engine["activations"].get(name) if activations else None
        if name in on_board:
            if not activations or activation is not None:
                pieces.append((name, activation or {}, None))
        elif name in hand:
            pieces.append((name, combine_mana_costs([profiles[name]["manaCost"]]
                                                    + ([activation] if activation else [])), None))
        elif name in library:
            for tutor, entry in engine["tutors"].items():
                if tutor in hand and (entry["finds"] == "any" or name in entry["finds"]):
                    cost = x_spell_cost(profiles[tutor]["manaCost"], profiles[name]["cmc"])
                    pieces.append((name, combine_mana_costs(
                        [cost] + ([profiles[name]["manaCost"]] if entry["to"] == "hand" else [])
                        + ([activation] if activation else [])), tutor))
    return pieces


def land_line_payable(pool: "GoldfishManaPool", costs: list[dict], last: dict | None = None,
                      sacrificed: list = ()) -> bool:
    """Rule 5, condition 3: whether the unspent pool pays every cost of the
    line together, each once, colours respected. ``last`` (one of ``costs``,
    the cost of the line's last spell, return_costs) may also take,
    for each land ``sacrificed`` to Squandered Resources before it, one mana
    of a colour that land makes (their colour sets; a land with none gives
    nothing): every split of its one-colour pips between those mana and the
    pool is tried, those mana paying what generic they can after their pips
    (a hybrid pip is left to the pool: no cost it may pay has one)."""
    if pool.can_cast(combine_mana_costs(costs)):
        return True
    mana = [colours for colours in sacrificed if colours]
    if last is None or not mana:
        return False
    others = list(costs)
    others.remove(last)
    pips = [colour for colour in COLOR_SYMBOLS for _ in range(last.get(colour, 0))]
    for size in range(min(len(pips), len(mana)), -1, -1):
        for chosen in itertools.combinations(range(len(pips)), size):
            taken = [pips[i] for i in chosen]
            if not _plain_payable(mana, taken):
                continue
            rest = dict(last)
            for pip in taken:
                rest[pip] -= 1
            generic = min(len(mana) - size, rest["generic"])
            rest["generic"] -= generic
            rest["total"] -= size + generic
            if pool.can_cast(combine_mana_costs(others + [rest])):
                return True
    return False


def land_engine_ready(engine: dict, pool: "GoldfishManaPool", hand: list[str], permanents: list[dict],
                      ledger: "LandLedger", library: list[str], profiles: dict, commander_name: str) -> bool:
    """Rule 5: whether a line is ready now: the commander out with
    stationTarget counters or more, and a line whose lands sacrificed,
    each draining drainPerLand (d), total (A: an outlet and a mass return,
    2L + g lands, 4L + 2g at d = 2; B: a mass sacrifice and an outlet or the
    other mass sacrifice, L + F, 2L + 2F; A+B: an outlet, a mass sacrifice
    and a mass return, 2L + 2F + g, 4L + 4F + 2g) whose pieces are in reach (land_engine_pieces), whose
    arithmetic reaches 40 - drain and whose costs the unspent pool pays
    together (land_line_payable). manaOutlet as the outlet adds the mana of
    the lands sacrificed to it before the line's last spell toward that
    spell (return_costs: the return cast from the hand, also after a tutor
    put it there; the tutor that puts it onto the battlefield; none when it
    is already there): in line A the lands on the battlefield, in A+B the F
    land cards fetched, those that make mana first and a {G} maker first,
    which suffices because every cost that mana may pay has only green
    coloured pips (Splendid Reclamation {3}{G}, Will of the Sultai {4}{G},
    Lumra {4}{G}{G}, Aftermath Analyst {1}{G}, Green Sun's Zenith {X}{G},
    Finale of Devastation {X}{G}{G}). A line's tutors are different cards, and one whose entry
    has ``sacrificesCreature`` needs a creature of ours on the battlefield
    that is not the commander and not one of the line's pieces, one for
    each such tutor. With drainMultipliers, d is drainPerLand times the
    multiplier in effect (land_engine_multiplier), doubled again by an
    extraTrigger card that could be activated now and by a lifeLoss card in
    the hand cast in the line, each tried with and without, their costs paid
    by the pool beside the line's (never by manaOutlet's mana); a tutor's
    creature is not a multiplier card the option counts. It changes
    nothing."""
    if land_engine_counters(permanents, commander_name) < engine["stationTarget"]:
        return False
    lands = len(ledger)
    graveyard = len(ledger.graveyard)
    library_lands = [card for card in library if profiles[card]["libraryLand"]]
    fetched = min(lands, len(library_lands))
    need = GOLDFISH_LETHAL_DAMAGE_PROXY - ledger.drain
    # The drain-multiplier rule: the multiplier cards in effect (an
    # activated extraTrigger card, a lifeLoss card on the battlefield), and
    # the cards the line may add: an extraTrigger card untapped on the
    # battlefield since the turn began (its activation added to the costs
    # the pool pays), a lifeLoss card in the hand (cast in the line before
    # any land is sacrificed: its mana cost, likewise). Each combination is
    # tried, every card in effect counted or not (one not counted may be
    # the creature a tutor sacrifices). Each option is (drain per land, its
    # costs, the multiplier cards it counts, which a tutor does not
    # sacrifice, the pool that pays: without the extraTrigger card's own
    # mana when it is activated, {T} being in its cost, as find_payment's
    # ``taps``). check_land_sacrifice_engine allows one card of each kind.
    kinds = engine.get("drainMultipliers", {})
    in_effect = sorted(p["name"] for p in permanents if p.get("landEngineTrigger")
                       or kinds.get(p["name"], {}).get("kind") == "lifeLoss")
    triggers = [None] + [p for p in permanents if p["name"] in engine["triggerCosts"]
                         and not p.get("tapped") and not p.get("landEngineTrigger")
                         and p.get("enteredTurn", pool.turn) < pool.turn]
    cast = [None] + sorted({name for name in hand if kinds.get(name, {}).get("kind") == "lifeLoss"})
    options = []
    for size in range(len(in_effect) + 1):
        for counted in itertools.combinations(in_effect, size):
            for trigger, doubler in itertools.product(triggers, cast):
                kept = set(counted) | {trigger and trigger["name"], doubler} - {None}
                extra_triggers = sum(1 for name in kept if kinds[name]["kind"] == "extraTrigger")
                doublers = sum(1 for name in kept if kinds[name]["kind"] == "lifeLoss")
                options.append((engine["drainPerLand"] * (1 + extra_triggers) * 2 ** doublers,
                                ([engine["triggerCosts"][trigger["name"]]] if trigger else [])
                                + ([profiles[doubler]["manaCost"]] if doubler else []), kept,
                                pool if trigger is None
                                else pool.without(lambda atom, t=trigger: getattr(atom, "source", None) is not t)))
    # Line A+B's total is the largest of the three: below the target at the
    # largest drain per land, no line is ready.
    if max(option[0] for option in options) * (2 * lands + 2 * fetched + graveyard) < need:
        return False
    on_board = {p["name"] for p in permanents}
    outlets = land_engine_pieces(engine, engine["outlets"], hand, on_board, library, profiles, False)
    returns = land_engine_pieces(engine, sorted(engine["massReturns"]), hand, on_board, library, profiles, True)
    sacrifices = land_engine_pieces(engine, sorted(engine["massSacrifices"]), hand, on_board, library, profiles,
                                    True)

    def squandered(outlet: str, lands_sacrificed) -> list:
        """The lands whose mana Squandered Resources gives toward the
        return, when it is the outlet."""
        return list(lands_sacrificed) if outlet == engine["manaOutlet"] else []

    def return_costs(ret) -> tuple[list, dict | None]:
        """The mass return's costs in the line, and the line's last spell
        among them, the one Squandered Resources' mana may pay (rule 5): the
        return's mana cost when it is cast from the hand, also after a tutor
        put it there (whose cost the pool pays); the tutor's cost when the
        tutor puts it onto the battlefield; None for a return already on the
        battlefield (the line casts no spell after the sacrifice). An
        activation (Aftermath Analyst's) comes after the spell: the pool
        pays it."""
        name, _, tutor = ret
        activation = engine["activations"].get(name)
        after = [activation] if activation else []
        if name in on_board:
            return after, None
        spell = profiles[name]["manaCost"]
        if tutor is None:
            return [spell] + after, spell
        tutor_cost = x_spell_cost(profiles[tutor]["manaCost"], profiles[name]["cmc"])
        if engine["tutors"][tutor]["to"] == "hand":
            return [tutor_cost, spell] + after, spell
        return [tutor_cost] + after, tutor_cost

    def tutors_ok(kept: set, *chosen) -> bool:
        """Whether the line's tutors are different cards and each that
        sacrifices a creature has one the line does not use and that is not
        one of the multiplier cards ``kept``."""
        tutors = [tutor for _, _, tutor in chosen if tutor is not None]
        if len(tutors) != len(set(tutors)):
            return False
        sacrificed = sum(1 for tutor in tutors if engine["tutors"][tutor].get("sacrificesCreature"))
        if not sacrificed:
            return True
        used = {name for name, _, _ in chosen} | kept
        return sacrificed <= sum(1 for p in permanents if p["name"] != commander_name and p["name"] not in used
                                 and creature_now(profiles[p["name"]], permanents, profiles))

    for per_land, extra, kept, payer in options:
        if outlets and returns and per_land * (2 * lands + graveyard) >= need:
            on_battlefield = [land["colors"] for land in ledger]
            for outlet, ret in itertools.product(outlets, returns):
                costs, spell = return_costs(ret)
                if tutors_ok(kept, outlet, ret) and land_line_payable(
                        payer, [outlet[1]] + costs + extra, spell, squandered(outlet[0], on_battlefield)):
                    return True
        if sacrifices and per_land * (lands + fetched) >= need:
            for sacrifice, partner in itertools.product(sacrifices, outlets + sacrifices):
                if partner[0] != sacrifice[0] and tutors_ok(kept, sacrifice, partner) \
                        and land_line_payable(payer, [sacrifice[1], partner[1]] + extra):
                    return True
        if outlets and sacrifices and returns and per_land * (2 * lands + 2 * fetched + graveyard) >= need:
            found = sorted((land_colors(profiles[card], played=False) for card in library_lands),
                           key=lambda colours: (not colours, "G" not in colours))[:fetched]
            for outlet, sacrifice, ret in itertools.product(outlets, sacrifices, returns):
                costs, spell = return_costs(ret)
                if tutors_ok(kept, outlet, sacrifice, ret) and land_line_payable(
                        payer, [outlet[1], sacrifice[1]] + costs + extra, spell, squandered(outlet[0], found)):
                    return True
    return False


def fetch_lands(search: dict, count: int, turn: int, pool: "GoldfishManaPool",
                library: list[str], hand: list[str], permanents: list[dict], battlefield_lands: list[dict],
                profiles: dict, commander_colors: list[str]) -> int:
    """Put `count` lands a land search finds onto the battlefield (M8); a land
    enters tapped when the search or the land's own text says so, read
    against the cards in ``hand`` (a Snarl's reveal), and front face up (a
    Pathway); the lands are chosen by that state and that face. Each gives
    up the lands its entry takes as a land that is played does (Simic Growth
    Chamber returns one to ``hand``; give_up_lands: the mana of a land tapped
    first and not yet used this turn floats). The pool is read from the
    board again (refresh_pool: an untapped land's mana joins this turn's
    pool, with the extras and grants already out). Returns how many
    entered."""
    def enters_tapped(land_name: str) -> bool:
        return search["entersTapped"] or land_enters_tapped(
            profiles[land_name]["landEntry"], battlefield_lands, permanents, profiles, hand)

    fetched = select_ramp_targets(library, profiles, commander_colors, battlefield_lands,
                                  permanents, search, count, tapped_test=enters_tapped, to_hand=False)
    for land_name in fetched:
        if profiles[land_name]["landEntryCost"]:
            give_up_into_pool(profiles[land_name]["landEntryCost"], turn, pool, hand, permanents,
                              battlefield_lands, profiles)
        record = put_land_onto_battlefield(land_name, turn, enters_tapped(land_name), permanents,
                                           battlefield_lands, profiles, commander_colors, played=False)
        # Each land that enters adds the landfall mana out (Lotus Cobra).
        pool.add(landfall_mana(permanents, record, profiles))
    refresh_pool(pool, permanents, profiles, turn)
    return len(fetched)


def give_up_into_pool(cost: dict, turn: int, pool: "GoldfishManaPool", hand: list[str],
                      permanents: list[dict], battlefield_lands: list[dict], profiles: dict) -> None:
    """Give up lands during the turn (give_up_lands): a land a search puts
    onto the battlefield takes them as it enters, or a spell's additional
    cost does (Harrow). Their unused mana is already in the pool (and in
    availableMana): it stays, floating, as they leave."""
    pool.sources += tuple(give_up_lands(cost, turn, hand, permanents, battlefield_lands, profiles, pool))
    refresh_pool(pool, permanents, profiles, turn)


def landfall_mana(permanents: list[dict], land: dict, profiles: dict) -> list:
    """The mana the landfall triggers out add as ``land``, a land of ours
    (its record on the battlefield), enters (``manaLandfall``: Lotus Cobra,
    Nissa, Resurgent Animist for any land; Koth, the Geomancer only when the
    land is a Mountain: its own land types, or one a land gives every land,
    as board_has_type reads them; "every basic land type" granted by Dryad
    of the Ilysian Grove or Prismatic Omen is not applied), floating: a
    trigger taps nothing. Every land entry passes put_land_onto_battlefield;
    its callers add this for it (the land drop, crack_fetch_land,
    fetch_lands)."""
    granted = {profiles[p["name"]]["eachLandIs"] for p in permanents if p["kind"] == "land"} - {None}
    return tag_atoms([atom for permanent in permanents for land_type, atom in permanent.get("manaLandfall", ())
                      if land_type is None or board_has_type(land, land_type, profiles, granted)], None, 0)


def land_cost_payable(profile: dict, turn: int, permanents: list[dict]) -> bool:
    """Whether a spell whose additional cost gives up a land (``givesUp``:
    Harrow) has one to give up: any land of ours, tapped or not, the turn it
    entered included (lands_to_give_up, the selection give_up_lands pays
    from). Any other spell needs none, and the lands are not read."""
    need = (profile.get("landRamp") or {}).get("givesUp", 0)
    return not need or need <= len(lands_to_give_up({"count": need, "now": False, "toHand": False}, turn,
                                                    permanents))


def pay_land_cost(profile: dict, turn: int, pool: "GoldfishManaPool", hand: list[str],
                  permanents: list[dict], battlefield_lands: list[dict], profiles: dict) -> None:
    """Give up the lands a spell's additional cost takes as it is cast
    (``givesUp``: Harrow), with its mana: the ones that make the least mana,
    tapped for mana first, so what they did not pay floats (give_up_into_pool).
    A copy pays no cost: resolve_cast_effects never calls this."""
    need = (profile.get("landRamp") or {}).get("givesUp", 0)
    if need:
        give_up_into_pool({"count": need, "now": False, "toHand": False}, turn, pool, hand, permanents,
                          battlefield_lands, profiles)


def crack_fetch_land(name: str, turn: int, library: list[str], hand: list[str],
                     permanents: list[dict], battlefield_lands: list[dict], profiles: dict,
                     commander_colors: list[str], landfall: list | None = None) -> dict | None:
    """Play a fetch land and crack it at once (M6): the fetch land enters,
    the legal land it finds leaves the library, the fetch land is sacrificed
    (leave_battlefield) and the land found enters with its own types,
    colours and entry rule (crack_target_tapped, read on the battlefield
    without the fetch land). With nothing legal left in the library the
    fetch land stays on the battlefield with no mana of its own, unless its
    own entering trigger sacrifices it (``onEntry``: Riveteers Overlook), which
    leaves no land. ``landfall``: the turn's floating mana, to which each of
    the two entries adds the landfall mana out (landfall_mana). Returns the
    record of the land now on the battlefield, or None."""
    found = crack_target(name, turn, library, profiles, commander_colors, battlefield_lands, permanents, hand,
                         colours_out(permanents, profiles, turn, commander_colors))
    if found is not None:
        library.remove(found.name)
        tapped = crack_target_tapped(profiles[name]["landCrack"], found.name, battlefield_lands, permanents,
                                     profiles, hand)
    record = put_land_onto_battlefield(name, turn, False, permanents, battlefield_lands, profiles,
                                       commander_colors)
    if landfall is not None:
        landfall += landfall_mana(permanents, record, profiles)
    if found is None and not profiles[name]["landCrack"].get("onEntry"):
        return record
    leave_battlefield(record, permanents, battlefield_lands)
    if found is None:
        return None
    record = put_land_onto_battlefield(found.name, turn, tapped, permanents, battlefield_lands, profiles,
                                       commander_colors, played=False)
    if landfall is not None:
        landfall += landfall_mana(permanents, record, profiles)
    return record


def resolve_cast_effects(name: str, profile: dict, turn: int, pool: "GoldfishManaPool",
                         library: list[str], hand: list[str], permanents: list[dict],
                         battlefield_lands: list[dict], profiles: dict,
                         commander_colors: list[str]) -> None:
    """Apply the on-resolution effects of a cast spell (ramp fetch, board record, draw).

    Shared by the paid main-phase cast path and the cascade free-cast path (DEC-385)
    so both credit identical board impact.
    """
    if profile["landRamp"]:
        ramp = profile["landRamp"]
        fetch_lands(ramp, ramp["count"], turn, pool, library, hand, permanents, battlefield_lands,
                    profiles, commander_colors)
        # Lands put into the hand are played later: either face counts.
        hand.extend(select_ramp_targets(library, profiles, commander_colors, battlefield_lands,
                                        permanents, ramp, ramp["toHand"], to_hand=True))

    if profile["isPermanent"]:
        record = {
            "name": name,
            "kind": "ramp" if is_mana_source(profile) else "spell",
            "manaAtoms": profile["manaAtoms"],
            "manaConverts": profile["manaConverts"],
            "manaOnce": profile["manaOnce"],
            "manaBoard": profile["manaBoard"],
            "manaOnCast": profile["manaOnCast"],
            "manaLandfall": profile.get("manaLandfall", []),
            "manaActiveTurn": turn + (profile["manaSourceDelay"] or 0),
            "combatReadyTurn": turn + (1 if profile["combat"] > 0 else 99),
            "impact": profile["impact"],
            "combat": profile["combat"],
            "isThreat": profile["isThreat"],
            "enteredTurn": turn,
            # The X it was cast with (x_cast_profile), for The Great Henge's
            # power (SPELL_COST_REDUCERS); 0 for any other entry.
            "xPaid": profile.get("xPaid", 0),
            # Tapped until the next untap step: it enters tapped (Nevinyrral's
            # Disk), or its {T} draw is activated the turn it enters (The One
            # Ring, CAST_TURN_ACTIVATION_DRAW).
            "tapped": bool(profile.get("entersTapped")
                           or (profile.get("drawTapsSelf") and CAST_TURN_ACTIVATION_DRAW.get(name))),
        }
        if profile["manaTurns"] is not None:
            record["manaLastTurn"] = turn + profile["manaTurns"] - 1
        permanents.append(record)
        # The Great Henge (CREATURE_ENTRY_TRIGGERS): every creature card
        # entering passes here (a cast, the commander, a hatch).
        creature_entry_triggers(record, profile, permanents, profiles, library, hand)

    for _ in range(profile["immediateDraw"]):
        if library:
            hand.append(library.pop())
    # The pool is read from the board again (refresh_pool, invariant I1): a
    # permanent whose mana comes online this turn adds it, as its text gives
    # it on the battlefield it enters (Urza: his Construct, and a {U} for each
    # idle artifact), with the extras and grants already out; a grant or
    # trigger source entering changes the untapped sources' mana.
    refresh_pool(pool, permanents, profiles, turn)


def count_creature_permanents(permanents: list[dict], profiles: dict) -> int:
    """Creature cards on the goldfish battlefield (commander included)."""
    return sum(1 for permanent in permanents if "Creature" in profiles[permanent["name"]]["typeLine"])


def copy_engine_copy_count(copy_engine: dict, profile: dict, creature_count: int,
                           gate_uses: int) -> int:
    """Copies the commander's copy-trigger engine produces for one cast (DEC-393).

    ``creature_count`` is battlefield creatures + the token ledger at trigger
    time (before the spell itself resolves — a token-maker can't feed its own
    trigger). tap_gate uses tap ``tapCost`` creatures for the rest of the turn,
    so ``gate_uses`` throttles repeat casts; summoning sickness doesn't block
    the gate (tapping via an effect is not a {T} cost).
    """
    if copy_engine["mode"] == "per_other_creature":
        if not profile["targetsOnlyCreature"]:
            return 0
        return max(0, creature_count - 1)
    if copy_engine["mode"] == "tap_gate":
        untapped = creature_count - copy_engine["tapCost"] * gate_uses
        return 1 if untapped >= copy_engine["tapCost"] else 0
    return 0


def new_ping_state() -> dict:
    """One game's COMMANDER_PING_ENGINE state: the commander's +1/+1
    counters, each copy's counters (rule G), the mana activations used this
    turn, the Equipment attached to the commander and E, the damage dealt to
    each opponent (rule D), kept exactly in thirds of a point
    (``tableThirds``: damage to each opponent 3 a point, damage to one target
    1 a point), so E reaches 40 at exactly 120. ``questCounters``: each
    spellDrawers card's triggers so far, for its noCardTriggers (rule E)."""
    return {"counters": 0, "copies": [], "activated": set(), "equipped": set(), "tableThirds": 0,
            "questCounters": {}}


def ping_trigger_count(config: dict, types: frozenset, instant_sorcery: bool, board: Counter,
                       equipped: int = 0) -> int:
    """How many times one source's cast trigger triggers (rule B): once, plus
    one per typeDoublers permanent on the battlefield sharing a type with the
    source, one per Equipment attached to it, and for an instant or sorcery
    one per instantSorceryDoublers permanent."""
    count = 1 + equipped
    for name, doubled in sorted(config["typeDoublers"].items()):
        if types & doubled:
            count += board[name]
    if instant_sorcery:
        count += sum(board[name] for name in config["instantSorceryDoublers"])
    return count


def ping_damage(config: dict, amount: float, red: bool, board: Counter) -> float:
    """One source's damage to an opponent. A red source's is raised by each
    damageAdders permanent on the battlefield (Torbran, Thane of Red Fell:
    "If a red source you control would deal damage to an opponent ..., it
    deals that much damage plus 2 instead.") and is at least each
    damageFloors permanent's value (Ojer Axonil: "If a red source you control
    would deal an amount of noncombat damage less than Ojer Axonil's power to
    an opponent, that source deals damage equal to Ojer Axonil's power
    instead."). With both, the damaged opponent orders the replacements
    (CR 616.1) and takes the less: min(max(d + 2, 4), max(d, 4) + 2), which
    is max(d + 2, 4)."""
    if not red:
        return amount
    added = amount + sum(board[name] * value for name, value in config["damageAdders"].items())
    return max([added] + [value for name, value in config["damageFloors"].items() if board[name]])


def ping_cast_damage(config: dict, state: dict, spell_profile: dict, board: Counter, profiles: dict,
                     commander_name: str, commander_in_play: bool) -> dict | None:
    """What casting a spell triggers (rules B, C), read before it resolves
    and changing nothing: None for a creature spell (by its front face);
    else the triggers of the commander and of each copy, and the damage they
    and the pingers deal to each opponent. ``board`` counts the names on the
    battlefield as the spell is cast."""
    front = type_words(spell_profile["typeLine"].split(" // ")[0])
    if "Creature" in front:
        return None
    instant_sorcery = bool({"Instant", "Sorcery"} & front)
    commander = profiles[commander_name]
    ping = ping_damage(config, config["commanderPing"], "R" in commander["colors"], board)
    commander_triggers = (ping_trigger_count(config, commander["typeWords"], instant_sorcery, board,
                                             len(state["equipped"])) if commander_in_play else 0)
    copy_triggers = ping_trigger_count(config, commander["typeWords"], instant_sorcery, board)
    each = (commander_triggers + copy_triggers * len(state["copies"])) * ping
    for name, entry in sorted(config["pingers"].items()):
        if board[name] and (entry["spells"] == "noncreature" or instant_sorcery):
            each += (board[name] * ping_trigger_count(config, entry["types"], instant_sorcery, board)
                     * ping_damage(config, entry["damage"], "R" in profiles[name]["colors"], board))
    return {"instantSorcery": instant_sorcery, "commanderTriggers": commander_triggers,
            "copyTriggers": copy_triggers, "eachOpponent": each}


def ping_cast_effect(config: dict, state: dict, spell_profile: dict, board: Counter, profiles: dict,
                     commander_name: str, commander_in_play: bool, library_size: int) -> dict | None:
    """Everything casting a spell does through the engine (rules B, C, E),
    read before it resolves and changing nothing; the one calculation the
    cast (ping_on_cast) and a finisher's preview (rule F) both use. None for
    a creature spell. Over ping_cast_damage: ``drawn``, the cards its
    triggers draw from a library of ``library_size`` cards (drawsPerTrigger
    per attached Aura and paired creature for each commander trigger, not
    while the library holds drawStopLibrary cards or fewer; then one per
    trigger of each spellDrawers permanent whose spells the cast is (an
    instant or sorcery, or any noncreature spell), while a card is left);
    ``looted``, the cards a drawer's first noCardTriggers triggers draw and
    do not keep; ``questCounters``, each drawer's triggers so far after the
    cast; ``singleTarget``, the drawPingName permanent's damage to one
    target, 1 per card drawn here, the looted ones included; and
    ``thirds``, what the cast adds to E in thirds of a point (rule D: damage
    to each opponent 3 a point, damage to one target 1)."""
    cast = ping_cast_damage(config, state, spell_profile, board, profiles, commander_name, commander_in_play)
    if cast is None:
        return None
    left, drawn = library_size, 0
    per_trigger = config["drawsPerTrigger"] * sum(
        board[name] for name in config["attachedDrawNames"] | config["pairedDrawNames"])
    for _ in range(cast["commanderTriggers"]):
        for _ in range(per_trigger):
            if left == 0 or left <= config["drawStopLibrary"]:
                break
            left, drawn = left - 1, drawn + 1
    looted, counters = 0, dict(state["questCounters"])
    for name, entry in sorted(config["spellDrawers"].items()):
        if not board[name] or not (entry["spells"] == "noncreature" or cast["instantSorcery"]):
            continue
        for _ in range(board[name] * ping_trigger_count(config, entry["types"], cast["instantSorcery"], board)):
            if entry["noCardTriggers"]:
                counters[name] = counters.get(name, 0) + 1
            if left == 0:
                if entry["noCardTriggers"]:
                    continue
                break
            left -= 1
            if entry["noCardTriggers"] and counters[name] <= entry["noCardTriggers"]:
                looted += 1
            else:
                drawn += 1
    pinger = config["drawPingName"]
    single = (board[pinger] * (drawn + looted) * ping_damage(config, 1, "R" in profiles[pinger]["colors"], board)
              if pinger and board[pinger] else 0)
    return {**cast, "drawn": drawn, "looted": looted, "questCounters": counters, "singleTarget": single,
            "thirds": 3 * cast["eachOpponent"] + single}


def ping_on_cast(config: dict, state: dict, spell_profile: dict, permanents: list[dict], profiles: dict,
                 commander_name: str, commander_in_play: bool, hand: list[str],
                 library: list[str]) -> dict | None:
    """Resolve a cast spell's triggers before the spell (rules B, C, E), as
    ping_cast_effect reads them: counters on the commander and each copy,
    the cards drawn into the hand, and E (in thirds); the caller adds
    ``eachOpponent`` and ``singleTarget`` to cumulative damage (rule D).
    None for a creature spell."""
    board = Counter(permanent["name"] for permanent in permanents)
    effect = ping_cast_effect(config, state, spell_profile, board, profiles, commander_name,
                              commander_in_play, len(library))
    if effect is None:
        return None
    state["counters"] += effect["commanderTriggers"]
    state["copies"] = [counters + effect["copyTriggers"] for counters in state["copies"]]
    state["questCounters"] = effect["questCounters"]
    for _ in range(effect["drawn"]):
        hand.append(library.pop())
    # A trigger that draws and keeps no card (rule E): the card drawn leaves
    # the library and the hand is unchanged.
    for _ in range(effect["looted"]):
        library.pop()
    state["tableThirds"] += effect["thirds"]
    return {"commanderTriggers": effect["commanderTriggers"], "eachOpponent": effect["eachOpponent"],
            "singleTarget": effect["singleTarget"], "drawn": effect["drawn"]}


def ping_commander_mana(config: dict, state: dict, commander_in_play: bool) -> list:
    """One mana activation (rule A): the commander or a copy not yet
    activated this turn, the one with the most counters first (the
    commander on a tie), adds mana equal to its counters in manaColours;
    [] when none with power is left."""
    ready = ([(state["counters"], 1, ("commander",))] if commander_in_play else []) + [
        (counters, 0, ("copy", index)) for index, counters in enumerate(state["copies"])]
    ready = [entry for entry in ready if entry[0] > 0 and entry[2] not in state["activated"]]
    if not ready:
        return []
    power, _, key = max(ready)
    state["activated"].add(key)
    return [frozenset(config["manaColours"])] * power


def ping_finisher_damage(config: dict, name: str, profiles: dict, commander_name: str, counters: int,
                         x: int, board: Counter) -> tuple[int, float]:
    """(toward E in thirds of a point, toward cumulative damage) of a
    finisher resolving (rule F), with the commander's ``counters`` after its
    own cast's triggers and X = ``x``: "commanderPower" deals the
    commander's power to each opponent; "fiveXUpToX" deals 5X to each of up
    to X targets: to each opponent at X >= 3, else 5X·X/3 toward E (5X·X
    thirds). One opponent's share counts toward cumulative damage. The
    finisher's preview and its resolution both read this."""
    if config["finishers"][name] == "commanderPower":
        commander = profiles[commander_name]
        damage = ping_damage(config, commander["printedPower"] + counters, "R" in commander["colors"], board)
        return 3 * damage, damage
    damage = ping_damage(config, 5 * x, "R" in profiles[name]["colors"], board)
    return (3 * damage if x >= 3 else damage * x), damage


def deploy_engine_choice(deploy_engine: dict, hand: list[str], profiles: dict,
                         attached: set[str]) -> str | None:
    """Pick the artifact to free-deploy at combat (DEC-405).

    Scores each artifact in hand: an Equipment by its attach bonus in the
    table (0 when the table does not list it; one listed in the table's
    doubleStrikeNames, while none of those is attached, adds the commander's
    whole current swing to its bonus, since it doubles it; an Equipment that
    grants double strike but is not listed there, such as Genji Glove, scores
    0 and loses to The Reaver Cleaver's 1), an
    artifact creature by its combat score, another artifact by its impact
    (pressure) score, which adds no combat damage: Nexus of Becoming (8) is
    chosen over Kaldra Compleat (bonus 5), though Kaldra would add 5 to the
    commander's damage. The highest score wins; ties
    go to the higher mana value, so the deploy leans toward the biggest mana
    cheat, then to the name later in alphabetical order. An Equipment's own
    pressure score plays no part in the choice; it applies once the
    Equipment is on the battlefield.

    The caller passes the hand without the reserved cards (reservedPieces,
    in a deck with a combo or KEY_COMBOS line: the line pieces kept in the
    hand, a Walking Ballista, and the tutor and recursion cards held for the
    combo checks, held_for_combo_checks), which stay
    in the hand, where the combo checks read the ones that can supply a
    piece (Wishclaw Talisman).
    """
    equipment_power = deploy_engine["equipmentPower"]
    ds_names = deploy_engine["doubleStrikeNames"]
    has_ds = bool(attached & ds_names)
    attach_sum = sum(equipment_power.get(n, 0) for n in attached)
    best_name = None
    best_score = None
    for name in ordered_unique(hand):
        profile = profiles[name]
        if profile["isLand"] or "Artifact" not in profile["typeLine"]:
            continue
        if "Equipment" in profile["typeLine"]:
            gain = equipment_power.get(name, 0)
            if name in ds_names and not has_ds:
                gain += deploy_engine["transformedPower"] + attach_sum
        elif "Creature" in profile["typeLine"]:
            gain = profile["combat"]
        else:
            gain = profile["impact"]
        score = (gain, profile["cmc"], name)
        if best_score is None or score > best_score:
            best_score = score
            best_name = name
    return best_name


def spell_qualifies_for_cascade(profile: dict, cascade: dict) -> bool:
    """Whether a cast spell triggers the commander-granted cascade model (DEC-385)."""
    if profile["cmc"] < cascade["minValue"]:
        return False
    if cascade.get("colorlessOnly") and not profile["isColorless"]:
        return False
    return True


def aura_land_out(profile: dict, permanents: list[dict], profiles: dict) -> bool:
    """Whether a mana Aura on a land type (Utopia Sprawl, ``enchantsLandType``)
    has a land of that type to enchant on the battlefield (a type every land
    is given counts); True for any other card. Neither the cast loop nor a
    cascade puts one out without such a land."""
    land_type = profile.get("enchantsLandType")
    if not land_type:
        return True
    granted = {profiles[p["name"]]["eachLandIs"] for p in permanents if p["kind"] == "land"} - {None}
    return board_condition(("anyType", frozenset({land_type})), permanents, profiles, granted)


def resolve_cascade_triggers(spell_profile: dict, cascade: dict, turn: int,
                             pool: "GoldfishManaPool", library: list[str], hand: list[str],
                             permanents: list[dict], battlefield_lands: list[dict],
                             profiles: dict, commander_colors: list[str],
                             reserved_pieces: set[str], exiled: set[str], context: dict | None = None,
                             commander_in_play: bool = True) -> None:
    """Resolve commander-granted cascade off a qualifying cast (DEC-385).

    Each trigger digs the library top-down: the first nonland card with lesser
    mana value, read as the card is in the library (its front face: a modal
    DFC whose front is a spell is a nonland card there), is free-cast via
    ``resolve_cast_effects``; the cards dug past it go to the bottom (library
    order is already random, so no reshuffle needed). "May cast" is declined
    for a card held back as interaction (goldfish_holds_back), for a
    combo-line or assembly piece the goldfish keeps in the hand
    (handOnlyPieces: one whose front face is not a permanent, one with {X}
    in its cost, decision C: a free cast pays X = 0, or a castFromHand
    piece), for a reserved tutor or
    recursion card whose front face is not a permanent, for a card the
    goldfish plays as its land face (it does not cast the spell face) and for
    a Chrome Mox with no card in hand to imprint (can_imprint_from_hand), for
    a mana Aura with no land of its type out (aura_land_out), for a spell the
    goldfish never casts because it nets no land (``landSwap``) and for one
    whose additional cost gives up a land with none to give up
    (land_cost_payable) — those are bottomed instead; a cascaded Mox imprints
    as a paid one does (imprint_on_entry), and a cascaded Harrow gives up its
    land (pay_land_cost).
    With ``fromHandOnly`` (Zhulodok-style grants) free-casts never re-trigger;
    without it, qualifying free-casts recurse, bounded because every hit costs
    strictly less than its parent.
    """
    for _ in range(cascade["triggers"]):
        passed = []
        hit = None
        while library:
            card = library.pop()
            if not profiles[card]["libraryLand"] and profiles[card]["cmc"] < spell_profile["cmc"]:
                hit = card
                break
            passed.append(card)
        library[:0] = passed
        if hit is None:
            return
        hit_profile = profiles[hit]
        imprints = context is not None and hit_profile["imprint"] and not hit_profile["isLand"]
        hand_only = context["handOnlyPieces"] if context is not None else frozenset()
        if (hit_profile["isInteraction"] or hit in hand_only or hit_profile["isLand"]
                or hit_profile.get("landSwap")
                or (hit in reserved_pieces and not is_front_permanent(hit_profile))
                or (imprints and not can_imprint_from_hand(hit, hit_profile, hand, profiles, context,
                                                           commander_in_play))
                or not aura_land_out(hit_profile, permanents, profiles)
                or not land_cost_payable(hit_profile, turn, permanents)):
            library.insert(0, hit)
            continue
        # A free cast still pays an additional cost (Harrow's land).
        pay_land_cost(hit_profile, turn, pool, hand, permanents, battlefield_lands, profiles)
        resolve_cast_effects(hit, hit_profile, turn, pool, library, hand, permanents,
                             battlefield_lands, profiles, commander_colors)
        if imprints:
            imprint_on_entry(hit, hit_profile, turn, pool, hand, permanents, profiles, context,
                             commander_in_play, exiled)
        if not cascade.get("fromHandOnly") and spell_qualifies_for_cascade(hit_profile, cascade):
            resolve_cascade_triggers(hit_profile, cascade, turn, pool, library, hand,
                                     permanents, battlefield_lands, profiles,
                                     commander_colors, reserved_pieces, exiled, context, commander_in_play)


def set_entry_ready_turn(permanents: list[dict], name: str, ready_turn: int) -> None:
    """Pull a just-entered creature's combat readiness forward (DEC-938).

    Finds the most recently appended record with this name and lowers its
    ``combatReadyTurn``; non-combat permanents (``combat`` 0) are left alone.
    """
    for permanent in reversed(permanents):
        if permanent["name"] != name:
            continue
        if permanent["combat"] > 0:
            permanent["combatReadyTurn"] = min(permanent["combatReadyTurn"], ready_turn)
        return


def static_haste_active(haste_sources: dict, permanents: list[dict]) -> bool:
    """Whether a continuous team-haste grant is on the battlefield (DEC-938).

    Static grants ("Creatures you control have haste") also cover creatures that
    were already on the battlefield when the source landed, so a permanent that
    needs to be unsick *this* turn can read them live.
    """
    names = {permanent["name"] for permanent in permanents}
    if haste_sources["staticNames"] & names:
        return True
    return any(set(pair) <= names for pair in haste_sources["staticPairs"])


def team_haste_active(haste_sources: dict, permanents: list[dict]) -> bool:
    """Whether any team-haste source covers a creature entering now (DEC-938).

    Entry-gated sources (Rhythm of the Wild's riot) count here but not in
    ``static_haste_active`` — riot applies only as the creature enters.
    """
    if static_haste_active(haste_sources, permanents):
        return True
    names = {permanent["name"] for permanent in permanents}
    return bool(haste_sources["entryGatedNames"] & names)


def hatch_from_library(turn: int, pool: "GoldfishManaPool", library: list[str],
                       hand: list[str], permanents: list[dict],
                       battlefield_lands: list[dict], profiles: dict,
                       commander_colors: list[str],
                       ready_turn: int | None = None) -> str | None:
    """Put the top creature card of the library onto the battlefield free (DEC-938).

    The DEC-385 cascade dig without the mana-value filter: reveal from the top
    until a creature card is found, resolve it through the DEC-405 free
    put-onto-battlefield path (``resolve_cast_effects``, so it credits impact,
    combat and draw exactly like a cast) and bottom the cards revealed past it.
    A put is not a cast, so it never re-triggers a cast-gated model. Returns the
    hatched card name, or ``None`` when the library holds no creature card.

    Deliberately free of deck-specific names so other reveal-and-put engines
    (e.g. Eladamri, Korvecdal) can reuse it from their own config block.
    """
    passed = []
    hit = None
    while library:
        card = library.pop()
        if "Creature" in profiles[card]["typeLine"]:
            hit = card
            break
        passed.append(card)
    library[:0] = passed
    if hit is None:
        return None
    resolve_cast_effects(hit, profiles[hit], turn, pool, library, hand, permanents,
                         battlefield_lands, profiles, commander_colors)
    if ready_turn is not None:
        set_entry_ready_turn(permanents, hit, ready_turn)
    return hit


def hatch_egg_multiplier(hatch_engine: dict, permanents: list[dict]) -> int:
    """Token-doubling multiplier applied to every Egg created (DEC-938)."""
    names = {permanent["name"] for permanent in permanents}
    return 2 ** len(hatch_engine["tokenDoublerNames"] & names)


def hatch_entry_eggs(hatch_engine: dict, name: str, permanents: list[dict]) -> int:
    """Eggs a just-entered permanent creates (DEC-938).

    Palani's Hatcher's "create two Egg tokens" ETB; Elesh Norn doubles the
    trigger itself (two triggers, two Eggs each) and the token doublers then
    multiply the tokens.
    """
    base = hatch_engine["entryEggNames"].get(name, 0)
    if not base:
        return 0
    base *= entry_trigger_times(permanents, hatch_engine["entryEggDoublerName"])
    return base * hatch_egg_multiplier(hatch_engine, permanents)


def entry_trigger_times(permanents: list[dict], doubler: str = ENTRY_TRIGGER_DOUBLER) -> int:
    """How many times a permanent entering makes an entering trigger of a
    permanent of ours trigger: twice while ``doubler`` (Elesh Norn, Mother of
    Machines) is on ``permanents``, her own entry included (she is on them
    when the permanent that entered is her), else once."""
    return 2 if any(permanent["name"] == doubler for permanent in permanents) else 1


def creature_entry_triggers(record: dict, profile: dict, permanents: list[dict], profiles: dict,
                            library: list[str], hand: list[str]) -> None:
    """CREATURE_ENTRY_TRIGGERS as ``record`` (just put on ``permanents``)
    enters: when it is a creature (creature_now: its battlefield face, a god
    only at its devotion), each card of the table on the battlefield other
    than it triggers entry_trigger_times times; each time adds its counters
    to the record's combat value and draws its cards while the library has
    one. A creature token is a count, never a record, so it never triggers
    it; the Lotus record is an artifact."""
    sources = [CREATURE_ENTRY_TRIGGERS[source["name"]] for source in permanents
               if source["name"] in CREATURE_ENTRY_TRIGGERS and source is not record]
    if not sources or not creature_now(profile, permanents, profiles):
        return
    times = entry_trigger_times(permanents)
    for entry in sources:
        record["combat"] += entry["counters"] * times
        for _ in range(entry["draws"] * times):
            if library:
                hand.append(library.pop())


def settle_tapped(pool: "GoldfishManaPool", before: "GoldfishManaPool", permanents: list[dict],
                  battlefield_lands: list[dict], profiles: dict) -> "GoldfishManaPool":
    """Record on each permanent what one payment did (R1: one tapped state
    per permanent per turn), reading only the sources it newly used (the
    payment's pool less ``before``, the pool it was made from): a source
    whose own {T} paid (``tapping``: a {T} mana ability, an artifact Urza
    tapped for {U}; not Urza himself) is tapped, except a vigilant creature
    (M9: it attacks first and taps for mana after combat); a one-shot source
    (Mana Vault, Basalt Monolith, Lotus Petal) is spent, and one that
    sacrifices itself for its mana leaves the battlefield at once (its mana
    stays in the pool). Returns the pool."""
    newly_used = pool.tapped - before.tapped
    newly_tapping = pool.tapping - before.tapping
    for record in list(permanents):
        if id(record) in newly_tapping:
            profile = profiles[record["name"]]
            if not (profile["vigilance"] and "Creature" in profile["typeWords"]):
                record["tapped"] = True
        if id(record) not in newly_used:
            continue
        if record.get("manaOnce") and not record["manaAtoms"] and not record.get("onceSpent"):
            record["onceSpent"] = True
            if profiles[record["name"]]["onceLeaves"]:
                leave_battlefield(record, permanents, battlefield_lands)
    return pool


def find_payment(pool: "GoldfishManaPool", cost: dict, keep=(), strict: bool = True,
                 taps: dict | None = None, spell: str | None = None) -> "GoldfishManaPool | None":
    """The pool a payment of ``cost`` leaves (GoldfishManaPool.pay), or None:
    of ``spell``, or of an ability (None), for which mana for one kind of spell
    is what its card makes for any (GoldfishManaPool.paying_for).

    ``keep``: the requirements the payment must leave payable (the turn's
    held activation and reachable gates, checked jointly with it); with
    ``strict`` False a cast that is never held back (the commander, a line
    piece, a mana source) takes the preferred payment when none keeps them.
    ``taps``: the permanent whose own {T} is part of the cost (Castle
    Ardenvale, Myriad Landscape, High Market, the hatch commander): it must
    be untapped, and its own mana cannot pay (it is tapped for the
    ability)."""
    if taps is not None:
        if taps.get("tapped"):
            return None
        pool = pool.without(lambda atom: getattr(atom, "source", None) is not taps)
    pool = pool.paying_for(spell)
    paid = pool.pay(cost, keep)
    if paid is None and keep and not strict:
        paid = pool.pay(cost)
    return paid


def max_x_payment(pool: "GoldfishManaPool", spell: str, cost: dict, keep, reduction: dict,
                  taps=None) -> tuple | None:
    """(X, the payment, the tap way) for ``spell``, an X spell cast now: the
    largest X >= X_SPELL_MIN_X whose cost, less ``reduction`` (spell_cost_reduction's
    mapping, taken after X is chosen: CR 601.2f) and less what the
    permanents convoke or improvise tap pay (``taps``: a cost -> tap_payments
    function, None for none), the pool pays while keeping ``keep``; or
    None. The tap way is (the records tapped, the tokens tapped, the cost the
    pool pays)."""
    most = sum(reduction.values())
    # The permanents that could tap: as many as pay toward a very large X.
    tappable = 0
    if taps is not None:
        big = reduced_cost(x_spell_cost(cost, 99), reduction)
        tappable = big["total"] - taps(big)[0][0]["total"]
    top = (pool.total - cost["total"] + most + tappable) // cost["X"]
    for x in range(top, X_SPELL_MIN_X - 1, -1):
        left = reduced_cost(x_spell_cost(cost, x), reduction)
        for rest, records, tokens in ([(left, [], 0)] if taps is None else taps(left)):
            paid = find_payment(pool, rest, keep, spell=spell)
            if paid is not None:
                return x, paid, (records, tokens, rest)
    return None


def spend_mana(pool: "GoldfishManaPool", cost: dict, permanents: list[dict],
               battlefield_lands: list[dict], profiles: dict, keep=(), strict: bool = True,
               taps: dict | None = None,
               paid: "GoldfishManaPool | None" = None) -> "GoldfishManaPool | None":
    """Every spend of the turn's mana (casts, X, activations, the end of the
    turn's untaps and land fetches): finds the payment (find_payment, as of an
    ability, or ``paid``, the payment find_payment already found for this same
    cost, as for every spell),
    commits that same payment and settles it before the next one
    (settle_tapped: exactly the permanents whose own {T} paid are tapped;
    ``taps`` is tapped for its ability). Returns the pool left, or None
    (nothing changes) when the cost cannot be paid."""
    if paid is None:
        paid = find_payment(pool, cost, keep, strict, taps)
    if paid is None:
        return None
    settle_tapped(paid, pool, permanents, battlefield_lands, profiles)
    if taps is not None:
        taps["tapped"] = True
    return paid


def rearm_once_sources(permanents: list[dict], pool: "GoldfishManaPool", battlefield_lands: list[dict],
                       profiles: dict) -> "GoldfishManaPool":
    """A spent one-shot source with its own "{N}: Untap this" (Basalt
    Monolith), spent this turn or an earlier one, is untapped at the end of
    the turn with N of the lasting mana the turn left (M3), each payment
    settled before the next (spend_mana). Returns the pool left."""
    for permanent in list(permanents):
        cost = profiles[permanent["name"]]["onceRearm"]
        if cost is None or not permanent.get("onceSpent"):
            continue
        left = spend_mana(pool, cost, permanents, battlefield_lands, profiles)
        if left is not None:
            pool = left
            permanent["onceSpent"] = False
            permanent["tapped"] = False
    return pool


def least_mana_first(record: dict) -> tuple:
    """The order lands are given up in (give_up_lands): the least mana a
    turn first, then the fewest colours, then by name."""
    atoms = paid_atoms(record)
    return len(atoms) + len(record.get("manaBoard", ())), len(frozenset().union(*atoms)), record["name"]


def lands_to_give_up(cost: dict, turn: int, permanents: list[dict]) -> list[dict]:
    """The lands of ours a cost that gives up lands may take, in the order
    they are given up (least_mana_first): the one selection that says
    whether the cost can be paid (choose_land_to_play, land_cost_payable,
    the land-sacrifice engine's commander ability) and pays it
    (give_up_lands). "Sacrifice a land" or "two lands" (Lotus Field's and
    Glacial Chasm's entering triggers, Harrow's additional cost, Hearthhull's
    ability) and Simic Growth Chamber's "return a land you control" take
    any land of ours, tapped or not, the turn it entered included; lands
    sacrificed "instead" of entering (``now``: Scorched Ruins' "two untapped
    lands") only lands whose mana is on this turn."""
    return sorted((p for p in permanents
                   if p["kind"] == "land" and (not cost["now"] or p["manaActiveTurn"] <= turn)),
                  key=least_mana_first)


def give_up_lands(cost: dict, turn: int, hand: list[str], permanents: list[dict],
                  battlefield_lands: list[dict], profiles: dict, pool: "GoldfishManaPool") -> list:
    """Give up the lands a land takes as it enters (``landEntryCost``, M6),
    or a spell's or an ability's cost takes: the first ``count`` of
    lands_to_give_up. They leave at once, so every condition the land
    reads as it enters, and every later one, counts fewer lands. Lands
    sacrificed "instead" of entering (Scorched Ruins) go untapped; lands an
    entering trigger takes (Lotus Field, Simic Growth Chamber) are tapped in
    response first, and that mana is returned, floating, for this turn's
    pool: what ``pool``, the mana of the turn so far, reads it to make
    (GoldfishManaPool.given_up). A land returned to the hand (Growth
    Chamber) can be played again."""
    chosen = lands_to_give_up(cost, turn, permanents)[:cost["count"]]
    floating = [] if cost["now"] else refresh_pool(pool, permanents, profiles, turn).given_up(set(map(id, chosen)))
    for record in chosen:
        leave_battlefield(record, permanents, battlefield_lands, sacrificed=not cost["toHand"])
        if cost["toHand"]:
            hand.append(record["name"])
    return floating


def imprint_choice(profile: dict, hand: list[str], profiles: dict, context: dict,
                   commander_in_play: bool) -> str | None:
    """The card an imprint would exile from ``hand`` (imprint_from_hand), or
    None when no card can be exiled for it."""
    rule = profile["imprint"]

    def eligible(card: str) -> bool:
        card_profile = profiles[card]
        front = card_profile["typeLine"].split(" // ")[0]
        return not (card_profile["isLand"] or "Land" in front or card in context["imprintKeep"]
                    or (rule.get("colorless") and not card_profile["isColorless"])
                    or (rule.get("nonartifact") and "Artifact" in front)
                    or card_profile["cmc"] < rule.get("minValue", 0)
                    or (rule["atoms"] is None and not card_profile["colors"]))

    cards = [card for card in ordered_unique(hand) if eligible(card)]
    # Never cast from the hand, so exiled first, ranked together: a card held
    # back as interaction, and an alternative a combo line or a table slot
    # keeps in the hand and no line names plainly (heldAlternatives, decision
    # 6b: no imprint protection).
    idle = [card for card in cards if (profiles[card]["isInteraction"] and card not in context["reservedPieces"])
            or card in context["heldAlternatives"]]
    castable = [card for card in cards if not goldfish_never_casts(card, profiles[card], context)]
    if idle:
        return max(idle, key=lambda c: (len(profiles[c]["colors"]), profiles[c]["cmc"], c))
    if castable:
        return max(castable, key=lambda c: (
            proactive_cast_priority(c, profiles[c], context["commanderName"], commander_in_play,
                                    context["lineMembers"], context["earlyCasts"])[:-1], profiles[c]["cmc"], c))
    return None


def imprint_from_hand(record: dict, profile: dict, hand: list[str], profiles: dict,
                      context: dict, commander_in_play: bool, exiled: set[str]) -> str | None:
    """Imprint as the permanent enters (owner-approved 2026-11-19): exile the
    eligible card from the hand that the goldfish gets least from and set the
    permanent's mana. Ugin's Labyrinth: a colourless card with mana value 7
    or greater, then {C}{C} instead of {C}. Chrome Mox: a nonartifact,
    nonland card, then one mana of its colours (a colourless one gives
    nothing, so it is never chosen); with no such card the Mox gives nothing.

    The card chosen is one held back as interaction (goldfish_holds_back) or
    an alternative a combo line or a table slot keeps in the hand and no line
    names plainly (``heldAlternatives``, owner decision 27, 6b), ranked
    together ahead of the castable cards (both are never cast; the most
    colours, then the highest mana value, then the name latest in the alphabet, goes first), if the
    hand has any, else the castable card last in its own cast order (ties:
    the higher mana value). Never exiled, in every deck: tutor and
    recursion cards (by their roles), every combo-line and assembly-line
    member (``imprintKeep``), the other reserved combo pieces and the deploy
    engine's Equipment; nor a land (a Pathway included) or a modal card with a spell
    front and a land back, played as its land or kept in the hand as a line
    piece (handOnlyPieces). A transforming card with a land back (Growing
    Rites of Itlimoc, an enchantment on its front) can be exiled. Returns the
    card exiled, or None; it joins ``exiled``, the game's exile (card_zone).
    """
    card = imprint_choice(profile, hand, profiles, context, commander_in_play)
    if card is None:
        return None
    hand.remove(card)
    exiled.add(card)
    rule = profile["imprint"]
    record["manaAtoms"] = (list(rule["atoms"]) if rule["atoms"] is not None
                           else [frozenset(profiles[card]["colors"])])
    return card


def can_imprint_from_hand(name: str, profile: dict, hand: list[str], profiles: dict, context: dict,
                          commander_in_play: bool) -> bool:
    """Whether a cast of a non-land permanent whose mana an imprint sets
    (Chrome Mox: nothing without one) has a card in hand to exile, besides
    the card itself: the paid cast and a cascade's free cast are declined
    without one."""
    if not profile["imprint"] or profile["isLand"] or profile["imprint"]["atoms"] is not None:
        return True
    rest = list(hand)
    if name in rest:
        rest.remove(name)
    return imprint_choice(profile, rest, profiles, context, commander_in_play) is not None


def imprint_on_entry(name: str, profile: dict, turn: int, pool: "GoldfishManaPool", hand: list[str],
                     permanents: list[dict], profiles: dict, context: dict,
                     commander_in_play: bool, exiled: set[str]) -> None:
    """A cast non-land imprint permanent (Chrome Mox) as it enters, paid or
    cascaded: the card it exiles from the hand sets its mana, usable at once
    (it is an artifact). A put that is not a cast (a hatch, the deploy
    engine) imprints nothing: a floor."""
    if not profile["imprint"] or profile["isLand"]:
        return
    record = next(p for p in reversed(permanents) if p["name"] == name)
    imprint_from_hand(record, profile, hand, profiles, context, commander_in_play, exiled)
    refresh_pool(pool, permanents, profiles, turn)


def drop_land(land_name: str, turn: int, library: list[str], hand: list[str], permanents: list[dict],
              battlefield_lands: list[dict], profiles: dict, context: dict, commander_in_play: bool,
              exiled: set[str], floating: list | None, pool: "GoldfishManaPool | None" = None) -> dict | None:
    """One land drop, from the hand: the lands it takes as it enters, its
    crack, its entry and its imprint. Mana made on the way joins this turn
    only: ``floating``, the list the turn's pool will be built from, or, with
    None there, the ``pool`` that exists, as it does for a land a spell puts
    onto the battlefield: the mana of lands given up as give_up_into_pool adds
    it, landfall mana as fetch_lands adds it, the land's own on the next
    refresh. Returns the record of the land that is out for it (None: a fetch
    land that found nothing)."""
    profile = profiles[land_name]
    hand.remove(land_name)
    if profile["landEntryCost"]:
        # Mana of lands given up that was tapped first (a Lotus Field
        # or Growth Chamber trigger) joins this turn's pool only.
        if floating is None:
            give_up_into_pool(profile["landEntryCost"], turn, pool, hand, permanents, battlefield_lands, profiles)
        else:
            floating += give_up_lands(profile["landEntryCost"], turn, hand, permanents, battlefield_lands, profiles,
                                      GoldfishManaPool(floating, turn=turn))
    # Each land that enters adds the landfall mana out (Lotus Cobra)
    # to this turn's pool: a cracked fetch land enters, then the land
    # it finds.
    landfall = [] if floating is None else floating
    if profile["landCrack"]:
        record = crack_fetch_land(land_name, turn, library, hand, permanents, battlefield_lands, profiles,
                                  context["commanderColors"], landfall)
    else:
        record = put_land_onto_battlefield(
            land_name, turn, land_enters_tapped(profile["landEntry"], battlefield_lands, permanents, profiles, hand),
            permanents, battlefield_lands, profiles, context["commanderColors"],
            held=colours_held(turn, library, hand, permanents, battlefield_lands, profiles, context)
            if len(profile["landFaces"] or ()) > 1 else ())
        landfall += landfall_mana(permanents, record, profiles)
    if floating is None:
        pool.add(landfall)
        refresh_pool(pool, permanents, profiles, turn)
    if profile["imprint"]:
        imprint_from_hand(record, profile, hand, profiles, context, commander_in_play, exiled)
    return record


def untap_step(permanents: list[dict]) -> None:
    """Untap step (R1): every permanent untaps, except a one-shot source
    that does not untap (its ``onceSpent`` stays until it re-arms) and
    a LAND_SACRIFICE_ENGINE extraTrigger card once activated
    (``landEngineTrigger``: "You may choose not to untap")."""
    for permanent in permanents:
        permanent["tapped"] = (bool(permanent.get("onceSpent")) and not permanent["manaAtoms"]) \
            or bool(permanent.get("landEngineTrigger"))


def end_sagas(turn: int, permanents: list[dict], battlefield_lands: list[dict], profiles: dict,
              chapter=lambda name: None) -> list:
    """A Saga's last chapter resolves after the draw step, before the land
    drop: it is tapped for its mana in response (that mana joins this
    turn's pool) and leaves the battlefield (F4). ``chapter``: called with
    its name as the chapter resolves (LAND_SACRIFICE_ENGINE part 2: what it
    finds). Returns that mana, floating, with the extras the triggers out add
    for it."""
    floating = []
    for permanent in list(permanents):
        if permanent.get("manaLastTurn") == turn:
            floating += [floated(atom) for atom in board_mana(permanents, turn, profiles)
                         if atom.source is permanent]
            chapter(permanent["name"])
            leave_battlefield(permanent, permanents, battlefield_lands)
    return floating


def land_fetch_payment(permanent: dict, turn: int, pool: "GoldfishManaPool", library: list[str],
                       permanents: list[dict], battlefield_lands: list[dict], profiles: dict,
                       commander_colors: list[str], keep=()) -> "GoldfishManaPool | None":
    """The payment of a land-fetching permanent's activation out of ``pool``
    (find_payment, leaving ``keep`` payable), or None when it cannot be
    activated: a creature's own {T} ability is summoning sick the turn it
    enters (Embodiment of Spring; a fetch without {T} is not: Sakura-Tribe
    Elder), the search must put more lands onto the battlefield than it takes
    away, and with {T} in the cost the permanent must be untapped and its own
    mana cannot pay. activate_land_fetches pays it; the attack declaration
    keeps a fetch creature home by the same test (fetches_instead)."""
    search = profiles[permanent["name"]]["landFetch"]
    if (search["tapsSelf"] and "Creature" in profiles[permanent["name"]]["typeWords"]
            and permanent.get("enteredTurn") == turn):
        return None
    found = len(select_ramp_targets(list(library), profiles, commander_colors, battlefield_lands,
                                    permanents, search, search["count"], to_hand=False))
    if found - (1 if permanent["kind"] == "land" else 0) < 1:
        return None
    return find_payment(pool, search["cost"], keep, taps=permanent if search["tapsSelf"] else None)


def activate_land_fetches(turn: int, pool: "GoldfishManaPool", library: list[str], hand: list[str],
                          permanents: list[dict], battlefield_lands: list[dict], profiles: dict,
                          commander_colors: list[str]) -> "GoldfishManaPool":
    """Land-fetching permanents (M8): Wayfarer's Bauble, Sakura-Tribe Elder,
    Myriad Landscape. Each is sacrificed at the end of the turn when ``pool``
    (the mana the turn left) pays its cost and it puts more lands onto the
    battlefield than it takes away; one whose cost has {T} must be untapped
    (a creature also not summoning sick), and its own mana cannot pay
    (spend_mana ``taps``). Each payment is settled before the next: a land
    that paid the Bauble is tapped and cannot pay its own {T}. The lands
    enter as the search says. Returns the pool left."""
    for permanent in list(permanents):
        search = profiles[permanent["name"]]["landFetch"]
        if search is None or not any(p is permanent for p in permanents):
            continue
        refresh_pool(pool, permanents, profiles, turn)
        paid = land_fetch_payment(permanent, turn, pool, library, permanents, battlefield_lands, profiles,
                                  commander_colors)
        if paid is None:
            continue
        pool = spend_mana(pool, search["cost"], permanents, battlefield_lands, profiles,
                          taps=permanent if search["tapsSelf"] else None, paid=paid)
        leave_battlefield(permanent, permanents, battlefield_lands)
        fetch_lands(search, search["count"], turn, pool, library, hand, permanents, battlefield_lands,
                    profiles, commander_colors)
    return pool


def mana_left_over(turn: int, left: "GoldfishManaPool", tapped: set[int], permanents: list[dict],
                   profiles: dict) -> "GoldfishManaPool":
    """The mana our turn ``turn`` left for the end of the last opponent's
    turn, read from the board again and not carried over: of the permanents
    that were untapped and unused as our turn ended (``tapped``: the ids of
    those that were not untapped; ``left``: the pool the turn left, which
    knows what it used), what each makes by tapping itself. No land entered
    "this turn" any more, one that entered tapped and a creature that entered
    this turn still make nothing, and no one-shot mana counts. Leaves the
    permanents tapped as they were then."""
    for permanent in permanents:
        permanent["landedTurn"] = None  # board_condition's "entered this turn" is over
        permanent["tapped"] = bool(permanent.get("tapped")) or id(permanent) in tapped
    pool = GoldfishManaPool(turn=turn, tapped=left.tapped, tapping=left.tapping, records=left.records,
                            lasting_only=True, post_combat=True)
    refresh_pool(pool, permanents, profiles, turn)
    return pool.without(lambda atom: atom.taps)


def simulate_goldfish_game(decklist: list[str], context: dict,
                           meaningful_threshold: int) -> dict:
    """Simulate one solitaire game with heuristic sequencing."""
    profiles = context["profiles"]
    commander_name = context["commanderName"]
    commander_colors = context["commanderColors"]
    combo_lines = context.get("comboLines", [])
    assembly_lines = context.get("assemblyLines", [])

    cascade = context.get("cascade")
    copy_engine = context.get("copyEngine")
    token_engine = context.get("tokenEngine")
    deploy_engine = context.get("deployEngine")
    draw_engines = context.get("drawEngines")
    amass_engine = context.get("amassEngine")
    hatch_engine = context.get("hatchEngine")
    token_makers = context.get("tokenMakers")
    haste_sources = context.get("hasteSources")
    combat_modifiers = context.get("combatModifiers")
    # COMMANDER_PING_ENGINE: the commander's counters, its copies, the turn's
    # mana activations, the attached Equipment and E (new_ping_state).
    ping_engine = context.get("pingEngine")
    ping_state = new_ping_state() if ping_engine is not None else None
    # SPELL_COST_REDUCERS: None for a deck with no entry (printed costs).
    cost_reducers = context.get("spellCostReducers")
    # LAND_SACRIFICE_ENGINE: None for a deck with no entry. With one, the
    # lands are kept in a LandLedger (rule 4: the land graveyard and the
    # drain).
    land_engine = context.get("landEngine")
    # DEC-472 activated-draw bookkeeping: activations so far per engine name.
    # The cast-turn activation is credited by immediateDraw, so it seeds at 1.
    draw_engine_activations: dict[str, int] = {}
    # The game's exile: the cards an imprint took from the hand (card_zone).
    exiled: set[str] = set()
    library, hand = commander_mulligan_goldfish(decklist, context)
    permanents = []
    battlefield_lands = ([] if land_engine is None
                         else LandLedger(land_engine, library, permanents, profiles, commander_name))
    commander_in_play = False
    commander_play_turn = None
    cumulative_damage = 0.0
    # DEC-393 copy-engine bookkeeping: stat-less creature-token ledger (feeds
    # engine gates only) and per-turn tap_gate usage.
    token_creatures = 0
    copy_gate_uses = 0
    # DEC-404 token-swarm ledger: tokens minted this turn are summoning-sick;
    # they migrate to the ready pool at the start of the next turn.
    swarm_tokens_ready = 0
    swarm_tokens_new = 0
    # TOKEN_MAKER_ENGINE bookkeeping beside that ledger: the Food on the
    # battlefield, the Food that entered tapped this turn, and the +1/+1
    # counters on each growing attack maker.
    food_tokens = 0
    food_entered_tapped = 0
    attack_maker_counters: dict[str, int] = {}
    # SPELL_COST_REDUCERS step 2: the turn's first-spell marks, the counters
    # a countersOnFirst entry has put on its card, the token power for The
    # Great Henge, and the free-cast entries (Darksteel Monolith) whose use
    # this turn is spent.
    reducer_state = {"castThisTurn": set(), "counters": {}, "tokenPower": 0, "freeUsed": set(),
                     "convokeTokens": 0}
    free_entries = ({name: entry for name, entry in cost_reducers["reducers"].items() if entry["amount"] == "free"}
                    if cost_reducers is not None else {})

    def make_tokens(creatures: int, food: int, attacking: bool = False) -> None:
        """One TOKEN_MAKER_ENGINE creation event of creature tokens and Food.

        extraFoodName adds one Food; under artifactTokensReplacedBy the Food
        would be creatures the engine does not credit, so none is credited;
        then each doubler doubles every token. Tokens made tapped and
        attacking join the ready pool (they deal damage this turn); the Food
        made with them enters tapped.
        """
        nonlocal swarm_tokens_ready, swarm_tokens_new, food_tokens, food_entered_tapped
        if token_makers is None or creatures + food <= 0:
            return
        board = {permanent["name"] for permanent in permanents}
        if token_makers["extraFoodName"] in board:
            food += 1
        if token_makers["artifactTokensReplacedBy"] in board:
            food = 0
        multiplier = 2 ** len(token_makers["doublerNames"] & board)
        creatures *= multiplier
        food *= multiplier
        if attacking:
            swarm_tokens_ready += creatures
            food_entered_tapped += food
        else:
            swarm_tokens_new += creatures
        food_tokens += food
    # DEC-533 amass-Army ledger: one Army creature as a counter total. The
    # Army is combat-ready the turn after it was first created (the same turn
    # when the start-of-turn opponent-cast amass created it); amassing onto
    # an existing Army never resets readiness. amass_perm_entry records when a
    # repeatable amass permanent landed (its trigger starts the next turn).
    army_counters = 0
    army_ready_turn = None
    amass_perm_entry: dict[str, int] = {}
    amass_ping_damage = 0.0

    def apply_amass(n: int, current_turn: int, ready_turn: int | None = None) -> None:
        """Credit one amass batch of n counters (Mauhur adds 1 per batch).

        An Army this batch creates can attack from `ready_turn`, by default
        the turn after `current_turn` (summoning sickness).
        """
        nonlocal army_counters, army_ready_turn, amass_ping_damage
        if amass_engine is None or n <= 0:
            return
        names_on_board = {permanent["name"] for permanent in permanents}
        if amass_engine["batchBonusName"] in names_on_board:
            n += 1
        if army_ready_turn is None:
            army_ready_turn = current_turn + 1 if ready_turn is None else ready_turn
        army_counters += n
        if amass_engine["batchDamageName"] in names_on_board:
            amass_ping_damage += amass_engine["batchDamage"]
    # DEC-938 hatch-engine bookkeeping: Eggs are a counter (they have no power
    # and never block in a goldfish), carried across turns until an outlet eats
    # them. Two counters, because Skullclamp's +1/-1 only kills the 0/1 Eggs the
    # commander and Palani's Hatcher make — Nesting Dragon's Dragon Egg is 0/2
    # and survives the equip as a 1/1, so those sit in `tough_eggs_on_board` and
    # only the free/limited sacrifice outlets eat them. `landfall_entry` records
    # when a per-land-drop Egg maker landed (its trigger starts the next turn)
    # and `untapper_attached` locks in whether the Staff was already on the
    # battlefield when the commander entered.
    eggs_on_board = 0
    tough_eggs_on_board = 0
    landfall_entry: dict[str, int] = {}
    untapper_attached = False

    def on_permanent_entered(name: str, current_turn: int) -> None:
        """Post-entry bookkeeping for the hatch engine and team-haste rule."""
        nonlocal eggs_on_board
        if haste_sources is not None:
            if (name in haste_sources["printedHasteNames"]
                    or team_haste_active(haste_sources, permanents)):
                set_entry_ready_turn(permanents, name, current_turn)
        if hatch_engine is None:
            return
        eggs_on_board += hatch_entry_eggs(hatch_engine, name, permanents)
        if name in hatch_engine["landfallEggNames"]:
            landfall_entry.setdefault(name, current_turn)
    # DEC-940 — hatch budget and the hatch runner live at turn scope so the
    # combat-phase loop can fire the per-combat hatch triggers again at each
    # extra combat. Reset at the top of each turn's hatch block.
    hatches_left = 0

    def mark_combat_entry(name: str, phase_index: int) -> None:
        """Record which combat phase a creature entered during (DEC-940).

        Xenagos cannot target a creature that was not on the battlefield when
        its beginning-of-combat trigger went on the stack, and Zopandrel's
        doubling only compounds over the triggers a creature was present for.
        """
        for permanent in reversed(permanents):
            if permanent["name"] == name:
                permanent["combatEntryPhase"] = phase_index
                return

    def run_hatches(count: int, ready_turn: int | None,
                    combat_phase: int | None = None) -> None:
        """Resolve `count` hatches (capped), applying entry bookkeeping."""
        nonlocal hatches_left
        for _ in range(count):
            if hatches_left <= 0:
                return
            hatched = hatch_from_library(
                turn, pool, library, hand, permanents, battlefield_lands,
                profiles, commander_colors, ready_turn=ready_turn)
            hatches_left -= 1
            if hatched is None:
                return
            on_permanent_entered(hatched, turn)
            if combat_phase is not None:
                mark_combat_entry(hatched, combat_phase)

    def run_combat_phase_hatches(phase_index: int) -> None:
        """Per-combat hatch triggers at an extra combat's beginning of combat.

        Palani's Hatcher sacrifices one Egg for free at the beginning of combat
        on your turn, and Raph & Mikey hatch whenever they attack — both fire
        again in every extra combat phase. Their first-combat instances are
        already credited by the DEC-938 block above. The Hatcher keeps DEC-938's
        gate: it adds capacity but never opens the engine on its own, so an
        altar or High Market still has to be on the battlefield.
        """
        nonlocal eggs_on_board, tough_eggs_on_board
        if hatch_engine is None:
            return
        board = {permanent["name"] for permanent in permanents}
        outlet_online = bool((hatch_engine["instantOutletNames"]
                              | hatch_engine["limitedOutletNames"]) & board)
        hatches_per_egg = 1 + len(hatch_engine["extraHatchNames"] & board)
        if (hatch_engine["combatOutletNames"] & board
                and commander_in_play and outlet_online
                and eggs_on_board + tough_eggs_on_board > 0):
            if tough_eggs_on_board > 0:
                tough_eggs_on_board -= 1
            else:
                eggs_on_board -= 1
            run_hatches(hatches_per_egg, turn, combat_phase=phase_index)
        for name in sorted(hatch_engine["combatHatchNames"] & board):
            record = next((permanent for permanent in permanents
                           if permanent["name"] == name), None)
            if record is None or record["combatReadyTurn"] > turn:
                continue
            triggers = 1 + (1 if hatch_engine["legendaryTriggerDoublerName"]
                            in board else 0)
            run_hatches(triggers, turn, combat_phase=phase_index)
    # DEC-405 transform/free-deploy bookkeeping: the back face comes online
    # when the transform activation is paid; every engine-deployed Equipment
    # counts as attached from then on, adding its configured bonus (0 when
    # unlisted).
    commander_transformed = False
    attached_equipment: set[str] = set()
    # DEC-940 — the turn Combat Celebrant last exerted. It does not untap during
    # the next untap step, so it can attack (and exert) only every other turn.
    celebrant_exert_turn: int | None = None
    combo_ready_ever = False
    assembly_turn = [None] * len(assembly_lines)
    reserved_combo_pieces = context["reservedPieces"]
    line_members = context["lineMembers"]
    has_gates = bool(combo_lines or assembly_lines)

    def hatch_engine_state() -> dict:
        """Is the DEC-938 Egg engine online right now, and on which outlets?

        Single source of truth for the hatch block below and for the DEC-944
        activation hold, so the mana the pilot keeps and the mana the engine
        actually spends are decided by the same predicate. The commander's
        {2},{T} needs her unsick *now*, which is a different question from
        "does a creature entering now get haste": a static grant covers her
        retroactively, Rhythm's riot only if it was already out when she
        entered (recorded on her own permanent by `on_permanent_entered`).
        """
        board = {permanent["name"] for permanent in permanents}
        commander_record = next(
            (permanent for permanent in permanents
             if permanent["name"] == commander_name), None)
        commander_hasted_on_entry = (
            commander_record is not None
            and commander_record["combat"] > 0
            and commander_record["combatReadyTurn"] <= turn)
        commander_ready = (
            commander_in_play and commander_play_turn is not None
            and commander_record is not None and not commander_record.get("tapped")
            and (commander_play_turn < turn
                 or commander_hasted_on_entry
                 or (haste_sources is not None
                     and static_haste_active(haste_sources, permanents))))
        instant_outlet = bool(hatch_engine["instantOutletNames"] & board)
        limited_outlet = bool(hatch_engine["limitedOutletNames"] & board)
        return {
            "board": board,
            "commander": commander_record,
            "instantOutlet": instant_outlet,
            "limitedOutlet": limited_outlet,
            "outletOnline": instant_outlet or limited_outlet,
            "online": commander_ready and (instant_outlet or limited_outlet),
        }

    def engine_hold_cost() -> dict | None:
        """Mana to keep back for this deck's configured paid activations (DEC-944).

        One commander Egg activation (DEC-938) while the hatch engine is online,
        and one Aggravated Assault combat (DEC-940) while the enchantment is on
        the battlefield and something can attack. One of each: a real pilot
        protects the activation that converts a turn, not an open-ended budget,
        and holding for more than the deck can convert would starve development.
        """
        costs = []
        if hatch_engine is not None and hatch_engine_state()["online"]:
            costs.append(hatch_engine["activationCost"])
        if combat_modifiers is not None:
            board = {permanent["name"] for permanent in permanents}
            if (combat_modifiers["paidCombatName"] in board
                    and ready_attackers(permanents, turn)):
                costs.append(combat_modifiers["paidCombatCost"])
        return combine_mana_costs(costs) if costs else None

    def assault_hold(current_pool: "GoldfishManaPool") -> dict | None:
        """The held Aggravated Assault (DEC-940) the hatch engine's payments
        keep (the Egg activation, Skullclamp, High Market's {T}): its cost
        while it is on the battlefield with an attacker and the pool can pay
        it, else None."""
        if combat_modifiers is None:
            return None
        board = {permanent["name"] for permanent in permanents}
        cost = combat_modifiers["paidCombatCost"]
        if (combat_modifiers["paidCombatName"] in board and ready_attackers(permanents, turn)
                and current_pool.can_cast(cost)):
            return cost
        return None

    def gate_costs(cast: str | None = None) -> list[list[dict]]:
        """The still-open gates (DEC-944), each as the costs any one of which
        reaches it: the comboLethal gate (the cheapest costs of each line
        whose pieces resolve, combo_line_costs), then one per unassembled
        KEY_COMBOS line (the cheapest costs of its tutors,
        assembly_tutor_cost; none when no tutor can fill its slots). Hand and
        battlefield are read as they stand; with ``cast``, a line piece being
        cast, as they will stand once it is on the battlefield (G1: the rest
        of the line)."""
        board, in_hand = permanents, hand
        if cast is not None:
            in_hand = list(hand)
            if cast in in_hand:
                in_hand.remove(cast)
            board = permanents + [{"name": cast, "kind": "spell", "enteredTurn": turn}]
        gates = []
        if combo_lines and not combo_ready_ever:
            gates.append(combo_line_costs(turn, in_hand, board, library, exiled, combo_lines, profiles,
                                          commander_name))
        for idx, line in enumerate(assembly_lines):
            if assembly_turn[idx] is not None:
                continue
            gates.append(assembly_tutor_cost(in_hand, board, library, line, profiles, commander_name))
        return gates

    def holds(current_pool: "GoldfishManaPool", held: dict | None = None,
              cast: str | None = None) -> list[list[dict]]:
        """What a spend must leave payable (DEC-944), for find_payment: each
        gate `current_pool` reaches now, and the held activation `held`. Where
        the held activation and a gate can be paid together now, they are kept
        together, from the same mana (G2: the activation plus each of the
        gate's lines); a gate it cannot be paid with is kept on its own, and
        the activation alone when it goes with no gate. A gate it cannot reach
        holds nothing back."""
        gates = ([costs for costs in gate_costs(cast)
                  if any(current_pool.can_cast(cost) for cost in costs)] if has_gates else [])
        if held is None:
            return gates
        keep, joined = [], False
        for costs in gates:
            together = [combine_mana_costs([held, cost]) for cost in costs]
            if any(current_pool.can_cast(cost) for cost in together):
                keep.append(together)
                joined = True
            else:
                keep.append(costs)
        return keep if joined else [[held]] + keep

    def refresh() -> None:
        """Read the pool's unspent mana from the board again (refresh_pool)."""
        refresh_pool(pool, permanents, profiles, turn)

    def spend(cost: dict, keep=(), strict: bool = True, taps: dict | None = None,
              paid: "GoldfishManaPool | None" = None) -> bool:
        """Pay `cost` out of the turn's pool through spend_mana (the one
        payment path) and keep what it leaves, read from the board again (a
        source that sacrificed itself is gone). False, with nothing paid, when
        no payment keeps `keep`."""
        nonlocal pool
        left = spend_mana(pool, cost, permanents, battlefield_lands, profiles, keep, strict, taps, paid)
        if left is None:
            return False
        pool = left
        refresh()
        return True

    def play_land(land_name: str, floating: list | None) -> None:
        """Play ``land_name`` from the hand as a land drop (drop_land), and
        what the deck's engines make of it. ``floating`` is the list the
        turn's pool is built from, for the turn's first drop (the pool does
        not exist yet); None for a land drop once the pool exists
        (LAND_SACRIFICE_ENGINE parts 3 and 4), whose mana joins that pool."""
        nonlocal tough_eggs_on_board
        drop_land(land_name, turn, library, hand, permanents, battlefield_lands, profiles, context,
                  commander_in_play, exiled, floating, None if floating is not None else pool)
        # TOKEN_MAKER_ENGINE landfall makers: one token per natural land
        # drop (one creation event each); lands a fetch land or a ramp
        # spell puts onto the battlefield are a floor.
        if token_makers is not None:
            for maker in sorted(token_makers["landfallMakers"]):
                if any(permanent["name"] == maker for permanent in permanents):
                    make_tokens(1, 0)
        # DEC-938 — landfall Egg makers (Nesting Dragon) mint one Egg per
        # land drop, from the turn after the maker landed. Only the natural
        # land drop counts; lands fetched by ramp spells are a floor. These
        # Eggs are 0/2, so they go to the Skullclamp-proof counter.
        if hatch_engine is not None:
            for maker, entry_turn in landfall_entry.items():
                if turn > entry_turn and any(
                        permanent["name"] == maker for permanent in permanents):
                    tough_eggs_on_board += hatch_egg_multiplier(
                        hatch_engine, permanents)

    def land_engine_check() -> None:
        """LAND_SACRIFICE_ENGINE rule 5 on the board and the unspent pool
        now: once a line is ready, comboLethal stays true for the game."""
        nonlocal combo_ready_ever
        if not combo_ready_ever and land_engine_ready(land_engine, pool, hand, permanents, battlefield_lands,
                                                      library, profiles, commander_name):
            combo_ready_ever = True

    def land_engine_step() -> None:
        """LAND_SACRIFICE_ENGINE rule 1, step 2, with readiness checked first
        and after each action, in this order, repeated until none applies:
        station (rule 2); a station body while the commander is under
        stationTarget (rule 3), paid from the pool, tapped for station at
        once and leaving the model later (land_engine_leave); a land drop
        the turn has left (part 3: one a turn and one more for each landDrops
        count on the battlefield, a permanent cast this turn counting from
        then; the land is choose_land_to_play's on the board as it is, played
        as the turn's first drop is, play_land)."""
        nonlocal land_drops_used
        land_engine_check()
        while True:
            if land_engine_station(land_engine, permanents, profiles, commander_name):
                refresh()
                land_engine_check()
            hull = next((p for p in permanents if p["name"] == commander_name), None)
            if hull is not None and hull.get("chargeCounters", 0) < land_engine["stationTarget"]:
                body = land_engine_body(land_engine, hand, hull.get("chargeCounters", 0), pool)
                if body is not None and spend(
                        cost := land_engine["bodies"][body]["cost"], paid=find_payment(pool, cost, spell=body)):
                    hand.remove(body)
                    resolve_cast_effects(body, profiles[body], turn, pool, library, hand, permanents,
                                         battlefield_lands, profiles, commander_colors)
                    record = next(p for p in reversed(permanents) if p["name"] == body)
                    record["tapped"] = True
                    record["landEngineLeaves"] = land_engine["bodies"][body]["leaves"]
                    hull["chargeCounters"] = hull.get("chargeCounters", 0) + land_engine["bodies"][body]["power"]
                    refresh()
                    land_engine_check()
                    continue
            if land_drops_used < land_engine_drops(land_engine, permanents):
                land_name = choose_land_to_play(hand, battlefield_lands, permanents, turn, library, context,
                                                context["handOnlyPieces"])
                if land_name:
                    land_drops_used += 1
                    play_land(land_name, None)
                    land_engine_check()
                    continue
            if hull is not None and land_engine_ability(hull):
                land_engine_check()
                continue
            return

    def land_engine_trigger(hull: dict) -> None:
        """The drain-multiplier rule, at the end of the main phase (after the
        engine's actions and the ordinary casts, before combat): with the
        commander at stationTarget counters or more, the drainMultipliers
        extraTrigger card, untapped, not yet activated and on the battlefield
        since the turn began, is activated when the mana left pays its cost
        ({T} in it: spend's ``taps``, so its own mana cannot pay). It stays
        tapped for the game (``landEngineTrigger``: Lwaxana Troi is not
        untapped), so it no longer stations or attacks, and its combat value
        is 0; each land sacrificed from then on drains once more
        (land_engine_multiplier)."""
        if hull.get("chargeCounters", 0) < land_engine["stationTarget"]:
            return
        for record in permanents:
            if (record["name"] in land_engine["triggerCosts"] and not record.get("landEngineTrigger")
                    and record.get("enteredTurn", turn) < turn
                    and spend(land_engine["triggerCosts"][record["name"]], taps=record)):
                record.update(landEngineTrigger=True, combat=0)
                land_engine_check()
                return

    def land_engine_ability(hull: dict) -> bool:
        """LAND_SACRIFICE_ENGINE part 4, the commander's ability ("2+ | {1},
        {T}, Sacrifice a land: Draw two cards. You may play an additional
        land this turn."): once a turn, with commanderAbility's counters or
        more, when the pool pays its cost, no land drop is left, and the
        hand holds a land choose_land_to_play would play on the board as it
        will be without the land sacrificed. The cost is paid; the first land
        of lands_to_give_up (the least mana first; tapped or not, the turn it
        entered included) is sacrificed, its unused mana floating
        (give_up_into_pool); the cards are drawn; that land is played with
        the extra drop (play_land). Returns whether it was used."""
        ability = land_engine["commanderAbility"]
        cost = {"count": 1, "now": False, "toHand": False}
        lands = lands_to_give_up(cost, turn, permanents)
        if (hull.get("chargeCounters", 0) < ability["counters"] or hull.get("landEngineAbilityTurn") == turn
                or land_drops_used < land_engine_drops(land_engine, permanents) or not lands
                or not pool.can_cast(land_engine["abilityCost"])):
            return False
        gone = lands[0]
        lands_after = list(battlefield_lands)
        lands_after.pop(next(i for i, land in enumerate(lands_after) if land["name"] == gone["name"]))
        land_name = choose_land_to_play(hand, lands_after, [p for p in permanents if p is not gone], turn, library,
                                        context, context["handOnlyPieces"])
        if land_name is None or not spend(land_engine["abilityCost"]):
            return False
        hull["landEngineAbilityTurn"] = turn
        give_up_into_pool(cost, turn, pool, hand, permanents, battlefield_lands, profiles)
        for _ in range(ability["draws"]):
            if library:
                hand.append(library.pop())
        play_land(land_name, None)
        return True

    def x_payment(profile: dict, keep) -> tuple | None:
        """(X, the payment, the tap way) for an X spell: the largest X >=
        X_SPELL_MIN_X the pool pays while keeping the DEC-944 holds, the
        cost less the SPELL_COST_REDUCERS reduction on the battlefield now
        and what convoke or improvise taps pay (tap_ways), or None."""
        return max_x_payment(pool, profile["name"], profile["manaCost"], keep, reduction(profile),
                             lambda cost: tap_ways(profile, cost))

    def tap_ways(profile: dict, cost: dict) -> list[tuple]:
        """SPELL_COST_REDUCERS step 3 (tap_payments): the ways the
        permanents convoke or improvise may tap now pay part of ``cost``
        for this spell, best first. Not the pool's mana: the availableMana
        figure never sees it. The tokens: those made this turn and not yet
        tapped, where the deck's convokeTokens counts them."""
        made = (swarm_tokens_new - reducer_state["convokeTokens"], cost_reducers["convokeTokens"]["colour"]) \
            if cost_reducers is not None and "convokeTokens" in cost_reducers else None
        return tap_payments(cost_reducers, profile, cost, permanents, profiles, turn,
                            {atom_source_id(atom) for atom in pool.sources}, made)

    def payable(profile: dict, cost: dict) -> bool:
        """Whether the pool pays ``cost`` (the reduced cost) for this spell
        now, with what convoke or improvise taps pay (tap_ways)."""
        paying = pool.paying_for(profile["name"])
        return any(paying.can_cast(rest) for rest, _, _ in tap_ways(profile, cost))

    def reduction(profile: dict) -> dict:
        """SPELL_COST_REDUCERS: the mana taken off this spell, cast now, by
        the reducers on the battlefield (the lands among the permanents) and
        in the command zone, the turn's marks and counters, and the token
        power the deck's token engine records (its tokenPower while any of
        its creature tokens is on the battlefield, for The Great Henge)."""
        swarm = token_engine if token_engine is not None else token_makers
        reducer_state["tokenPower"] = (swarm["tokenPower"] if swarm is not None
                                       and swarm_tokens_ready + swarm_tokens_new > 0 else 0)
        return spell_cost_reduction(cost_reducers, profile, permanents, commander_name, profiles, reducer_state)

    def cast_payment(name: str, profile: dict, cost: dict, keep, held) -> tuple | None:
        """The payment the cast loop takes for this spell now, with the tap
        way (tap_payments: the records and tokens convoke or improvise tap,
        the first way the pool pays), or None
        (DEC-944): the commander, a line piece and a mana source are never
        held back (they take a payment that keeps the holds when there is
        one); a line piece keeps the rest of its line (G1); anything else
        pays only keeping the holds."""
        never_held = name == commander_name or name in line_members or is_mana_source(profile)
        for rest, records, tokens in tap_ways(profile, cost):
            paid = find_payment(pool, rest, holds(pool, held, cast=name) if name in line_members else keep,
                                strict=not never_held, spell=name)
            if paid is not None:
                return paid, (records, tokens, rest)
        return None

    def free_cast_choice(options: list[tuple]) -> str | None:
        """Darksteel Monolith (decision 5): called once nothing else in the
        hand can be paid this turn, the spell its once-a-turn {0} goes to,
        its use then spent, or None: the dearest eligible spell left
        (unpayable, or blocked by the mana held back). ``options``: (name,
        profile, the cost the goldfish would pay) for each card in the hand
        the loop may cast now."""
        source = next((name for name in sorted(free_entries) if name not in reducer_state["freeUsed"]
                       and any(permanent["name"] == name for permanent in permanents)), None)
        if source is None:
            return None
        entry = free_entries[source]
        eligible = [option for option in options if free_cast_eligible(entry, option[1], option[2])]
        pick = free_cast_pick(entry, eligible)
        if pick is not None:
            reducer_state["freeUsed"].add(source)
        return pick

    def cast_cost(profile: dict) -> dict:
        """The cost the goldfish pays to cast this spell now: its printed cost
        less the reduction (reduced_cost). The profile keeps its printed cost
        (mana value)."""
        return reduced_cost(profile["manaCost"], reduction(profile))

    # LIFE_GAIN_ENGINE bookkeeping: the turns in which the Lotus maker has
    # made its Lotus (this turn, or an opponent's turn before it).
    life_gain = context.get("lifeGainEngine")
    lotus_turns: set = set()

    def gain_life(events: int, opponent: int | None = None) -> None:
        """``events`` gain events (LIFE_GAIN_ENGINE) in this turn, or with
        ``opponent`` on that opponent's turn before it. With the Lotus maker
        on the battlefield the first one in each turn makes a Lotus, which
        enters as an artifact of ours (life_gain_entry_events): on this turn
        it joins the turn's pool; on an opponent's turn, this turn's pool is
        not built yet, and the pool built after the land drop reads it. Then
        each event puts its +1/+1 counters (life_gain_counters)."""
        if life_gain is None:
            return
        key = turn if opponent is None else (turn, opponent)
        while events > 0:
            events -= 1
            if key not in lotus_turns and any(permanent["name"] == life_gain["lotusMaker"]
                                              for permanent in permanents):
                lotus_turns.add(key)
                resolve_cast_effects(LOTUS_TOKEN, profiles[LOTUS_TOKEN], turn,
                                     pool if opponent is None else GoldfishManaPool(turn=turn),
                                     library, hand, permanents, battlefield_lands, profiles, commander_colors)
                events += life_gain_entry_events(permanents[-1], permanents, profiles, life_gain)
            life_gain_counters(permanents, profiles, life_gain, turn)

    def cast_triggers(spell_profile: dict, used_sources: list[str], opponent: int | None = None) -> None:
        """What casting and paying for a spell triggers, before it resolves:
        mana, life and the ping engine's counters, draws and damage.
        ``used_sources``: the names of the permanents whose mana the payment
        spent first this turn (life_gain_cast_events). ``opponent``: cast on
        that opponent's turn before this one (gain_life), where the mana is
        lost."""
        nonlocal cumulative_damage
        # "Whenever you cast a spell, add ..." (Birgi): each such permanent
        # already out adds its mana as the spell is cast (M2).
        for permanent in permanents if opponent is None else ():
            pool.add(tag_atoms(permanent.get("manaOnCast", ()), None, 0))  # a trigger taps nothing
        # LIFE_GAIN_ENGINE: the gains made as the spell is cast and paid
        # for come before it resolves.
        if life_gain is not None:
            gain_life(life_gain_cast_events(used_sources, permanents, life_gain), opponent)
        # COMMANDER_PING_ENGINE rules B, C, E: the cast's triggers resolve
        # before the spell; their damage counts toward cumulative damage
        # (rule D: to each opponent once, to one target in full).
        if ping_engine is not None:
            ping_event = ping_on_cast(ping_engine, ping_state, spell_profile, permanents, profiles,
                                      commander_name, commander_in_play, hand, library)
            if ping_event is not None:
                cumulative_damage += ping_event["eachOpponent"] + ping_event["singleTarget"]

    def cast_top_tutors(mana: "GoldfishManaPool") -> None:
        """The end of the last opponent's turn: cast the first held tutor that
        puts a card on top of the library (``topTutors``) where ``mana``
        (mana_left_over) pays for it and the card completes a line
        (top_tutor_choice); one tutor a turn, whatever comes of it. The
        cast's triggers come first, so the tutor chooses again as it
        resolves; when nothing completes a line any more it is spent and the
        library stays as it is. The library's order is kept otherwise (no
        shuffle). What paid is not tapped: our untap step follows."""
        for tutor in [name for name in ordered_unique(hand) if name in top_tutors]:
            paid = find_payment(mana, profiles[tutor]["manaCost"], spell=tutor)
            choice = partial(top_tutor_choice, top_tutors[tutor], turn, hand, permanents, library, exiled, context,
                             combo_ready_ever, any(earliest is not None for earliest in assembly_turn))
            if paid is None or choice(tutor=tutor) is None:
                continue
            hand.remove(tutor)
            cast_triggers(profiles[tutor], [permanent["name"] for permanent in permanents
                                            if id(permanent) in paid.tapped - mana.tapped], LAST_OPPONENT)
            resolve_cast_effects(tutor, profiles[tutor], turn, GoldfishManaPool(turn=turn), library, hand,
                                 permanents, battlefield_lands, profiles, commander_colors)
            card = choice()
            if card is not None:
                library.remove(card)
                library.append(card)
            return

    def add_commander_mana() -> bool:
        """COMMANDER_PING_ENGINE rule A: one commander or copy activation
        not yet used this turn adds its mana to the pool, floating (no
        source to tap). False when none is left."""
        atoms = ping_commander_mana(ping_engine, ping_state, commander_in_play)
        if not atoms:
            return False
        pool.add(tag_atoms(atoms, None, 0))
        return True

    def finisher_cast(name: str, profile: dict) -> tuple | None:
        """COMMANDER_PING_ENGINE rule F: (X or None, the payment, the tap way
        of tap_payments) when the finisher, cast now (X by the X rule), with
        its own cast's triggers
        brings E to 40; else None. It is paid without the DEC-944 holds (a
        combo gate, a held activation): a cast that brings E to 40 is the
        kill, so no mana is kept back from it and X is not shrunk for them.
        Once E has reached 40 the table is dead and no finisher is cast."""
        if ping_state["tableThirds"] >= 3 * GOLDFISH_LETHAL_DAMAGE_PROXY:
            return None
        x = None
        if profile["manaCost"]["X"]:
            found = x_payment(profile, ())
            if found is None:
                return None
            x, paid, tapped = found
        else:
            found = next(((paid, (records, tokens, rest))
                          for rest, records, tokens in tap_ways(profile, cast_cost(profile))
                          for paid in (find_payment(pool, rest, spell=name),) if paid is not None), None)
            if found is None:
                return None
            paid, tapped = found
        # The same calculation the cast and the resolution make (ping_on_cast,
        # ping_finisher_damage): the cast's triggers with their draws and
        # drawPingName's pings, then the finisher's damage.
        board = Counter(permanent["name"] for permanent in permanents)
        effect = ping_cast_effect(ping_engine, ping_state, profile, board, profiles, commander_name,
                                  commander_in_play, len(library))
        thirds, _ = ping_finisher_damage(ping_engine, name, profiles, commander_name,
                                         ping_state["counters"] + effect["commanderTriggers"], x or 0, board)
        if ping_state["tableThirds"] + effect["thirds"] + thirds < 3 * GOLDFISH_LETHAL_DAMAGE_PROXY:
            return None
        return x, paid, tapped

    by_turn = {}
    top_tutors = context["topTutors"]
    left_mana: "GoldfishManaPool | None" = None  # what our last turn left of its pool

    for turn in range(1, NUM_TURNS + 1):
        copy_gate_uses = 0
        reducer_state["castThisTurn"] = set()
        reducer_state["freeUsed"] = set()
        reducer_state["convokeTokens"] = 0
        if ping_state is not None:
            ping_state["activated"] = set()  # once each turn (rule A)
        # Our untap comes before the opponents' turns below, whose rules read
        # every permanent untapped; what was tapped as our turn ended is
        # recorded for the mana of a tutor cast there (mana_left_over).
        tapped_then = {id(permanent) for permanent in permanents if permanent.get("tapped")} if top_tutors else set()
        untap_step(permanents)
        # TOKEN_MAKER_ENGINE commander draw: the tokens untapped at the last
        # opponent's end step are every Food except any that entered tapped on
        # your last turn, and the creature tokens made then, which could not
        # attack.
        commander_draw_tokens = 0
        if token_makers is not None and commander_in_play:
            commander_draw_tokens = food_tokens - food_entered_tapped + swarm_tokens_new
        food_entered_tapped = 0
        swarm_tokens_ready += swarm_tokens_new
        swarm_tokens_new = 0

        # Turn order, as the game runs it: the opponents' turns since your
        # last turn (recurring draw triggers, the token makers' commander
        # draw at the last end step, opponent-cast amass), then your
        # upkeep (the Ring tempt), then your draw step, then your main phase
        # (The One Ring's activation, the land drop, casts). So the tempt
        # reads the hand before the draw step's card arrives.
        #
        # Recurring draw triggers (owner-approved 2026-11-17): their cards
        # come in the opponents' draw steps, so they are in hand before this
        # turn's upkeep tempt below.
        if draw_engines:
            for permanent in permanents:
                engine = draw_engines.get(permanent["name"])
                if engine is None or "drawsPerTurn" not in engine:
                    continue
                for _ in range(engine["drawsPerTurn"]):
                    if library:
                        hand.append(library.pop())
        # TOKEN_MAKER_ENGINE commander draw, at the last opponent's end step.
        if token_makers is not None:
            for _ in range(commander_draw_tokens // token_makers["commanderDrawTokens"]):
                if library:
                    hand.append(library.pop())
        # LIFE_GAIN_ENGINE opponents' turns: one spell on each opponent's turn
        # since your last turn. Everything on the battlefield now was there
        # before this turn.
        if life_gain is not None:
            for opponent in range(life_gain["opponentCastsPerTurn"]):
                casters = [permanent for permanent in permanents
                           if permanent["name"] in life_gain["opponentCastCounters"]]
                for record in casters:
                    record["combat"] += 1
                gain_life(len(casters), opponent)
        # The end of the last opponent's turn, after all of the above and
        # before our untap step, which then untaps what was tapped.
        if left_mana is not None and any(name in top_tutors for name in hand):
            mana = mana_left_over(turn - 1, left_mana, tapped_then, permanents, profiles)
            untap_step(permanents)
            cast_top_tutors(mana)

        # DEC-533 — opponent-cast amass floor (3 opponent spells per turn
        # cycle) plus the Call of the Ring upkeep tempt. A tempt converts to
        # Sauron's discard-hand-draw-four only at hand size <= temptDrawHandMax,
        # read at upkeep, before the draw step below.
        if amass_engine is not None and commander_in_play:
            # These spells were cast on the opponents' turns since your last
            # turn, so an Army they create has been under your control since
            # before this turn began: it can attack this turn.
            for _ in range(amass_engine["opponentCastsPerTurn"]):
                apply_amass(1, turn, ready_turn=turn)
            has_tempt_permanent = any(
                permanent["name"] in amass_engine["temptPermanents"]
                for permanent in permanents
            )
            if (has_tempt_permanent
                    and len(hand) <= amass_engine["temptDrawHandMax"]):
                hand.clear()
                for _ in range(4):
                    if library:
                        hand.append(library.pop())

        # LAND_SACRIFICE_ENGINE rule 3: a station body with cumulative upkeep
        # leaves at our upkeep, its upkeep unpaid.
        if land_engine is not None:
            land_engine_leave("upkeep", permanents, battlefield_lands)

        # Draw step: after the upkeep tempt, before the main-phase activations.
        # Turn 1 draws too: the goldfish models a four-player free-for-all
        # Commander game, in which no player skips the draw step of their
        # first turn (CR 103.8c).
        if library:
            hand.append(library.pop())

        # DEC-472 activated draw engines: an engine cast on an earlier turn
        # activates again — counter total +1, draw that many — until its
        # maxActivations stopping rule (life-loss proxy) is reached.
        if draw_engines:
            for permanent in permanents:
                engine = draw_engines.get(permanent["name"])
                if engine is None or "maxActivations" not in engine:
                    continue
                activations = draw_engine_activations.setdefault(permanent["name"], 1)
                if activations >= engine["maxActivations"]:
                    continue
                activations += 1
                draw_engine_activations[permanent["name"]] = activations
                if profiles[permanent["name"]].get("drawTapsSelf"):
                    permanent["tapped"] = True  # its {T}: no mana for Urza this turn
                for _ in range(activations):
                    if library:
                        hand.append(library.pop())

        floating_mana = end_sagas(
            turn, permanents, battlefield_lands, profiles,
            lambda name: None if land_engine is None else land_engine_saga(
                land_engine, name, turn, library, hand, permanents, battlefield_lands, profiles, commander_colors))
        # The turn's land drops played so far (LAND_SACRIFICE_ENGINE part 3
        # plays more than one).
        land_drops_used = 0
        land_name = choose_land_to_play(hand, battlefield_lands, permanents, turn, library, context,
                                        context["handOnlyPieces"])
        if land_name:
            land_drops_used = 1
            play_land(land_name, floating_mana)

        # DEC-937 — one pool per turn. It is built once, after the land drop,
        # and carried through every cast: each payment (spend, spend_mana)
        # removes the mana it used, and after every resolution its unspent
        # mana is read from the board again (refresh_pool, invariant I1: the
        # mana already floating plus what the untapped permanents not yet
        # used give). Rebuilding it per cast from every permanent (the
        # pre-DEC-937 behaviour) let the goldfish spend the same lands again
        # for every spell in the turn. Mana already floating (a Saga's, lands
        # given up) has no source left to tap: it is spent first.
        pool = GoldfishManaPool(floating_mana, turn=turn)
        refresh()

        while True:
            refresh()
            # LAND_SACRIFICE_ENGINE rule 1: after the land drop, and after
            # each ordinary cast, the engine's own actions, with readiness
            # checked before the next cast.
            if land_engine is not None:
                land_engine_step()
            # COMMANDER_PING_ENGINE rule B: an Equipment that doubles the
            # commander's trigger is attached once, the first time both are
            # out and the pool pays its equip keeping the holds.
            if ping_engine is not None and commander_in_play:
                on_board = {permanent["name"] for permanent in permanents}
                for name, cost in sorted(ping_engine["equipDoublers"].items()):
                    if (name in on_board and name not in ping_state["equipped"]
                            and spend(cost, holds(pool))):
                        ping_state["equipped"].add(name)
            candidates = []
            # Every card in the hand the loop may cast now, payable or not,
            # with its cost: Darksteel Monolith's options.
            options = []
            for name in ordered_unique(hand):
                profile = profiles[name]
                if goldfish_never_casts(name, profile, context) and not ping_finisher_tried(name, profile,
                                                                                            context):
                    continue
                # Chrome Mox is not cast while nothing can be exiled for it.
                if not can_imprint_from_hand(name, profile, hand, profiles, context, commander_in_play):
                    continue
                # A mana Aura on a land type (Utopia Sprawl) is not cast while
                # no land of that type is out: it would enchant nothing.
                if not aura_land_out(profile, permanents, profiles):
                    continue
                # A spell whose additional cost gives up a land (Harrow) is
                # not cast with no land of ours to give up.
                if not land_cost_payable(profile, turn, permanents):
                    continue
                # COMMANDER_PING_ENGINE: a copy of the commander, an Aura
                # counted attached to it and a finisher that needs it wait
                # for it (rules E, F, G).
                if ping_engine is not None and not commander_in_play and (
                        name in ping_engine["copyNames"] or name in ping_engine["attachedDrawNames"]
                        or name in ping_engine["finishersNeedCommander"]):
                    continue
                # DEC-393 — hold per_other_creature engine fuel (spells that
                # target only the commander) until the commander is online;
                # casting Expedite into an empty board is a goldfish-only
                # misplay a real pilot never makes.
                if (copy_engine is not None
                        and copy_engine["mode"] == "per_other_creature"
                        and not commander_in_play
                        and not profile["isPermanent"]
                        and profile["targetsOnlyCreature"]
                        and ("Instant" in profile["typeLine"]
                             or "Sorcery" in profile["typeLine"])):
                    continue
                cost = cast_cost(profile)
                options.append((name, profile, cost))
                if not payable(profile, cost):
                    continue
                candidates.append(name)
            dearer: frozenset = frozenset()
            if not commander_in_play:
                commander_cost = cast_cost(profiles[commander_name])
                if payable(profiles[commander_name], commander_cost):
                    candidates.append(commander_name)
                    dearer = dearer_than_commander({name: cost for name, _, cost in options}, commander_cost)

            free_pick = None
            if not candidates:
                # Darksteel Monolith: nothing is payable, so its {0} goes to
                # the dearest colourless spell it may take.
                free_pick = free_cast_choice(options)
                if free_pick is None:
                    # COMMANDER_PING_ENGINE rule A: nothing more is payable,
                    # so a commander activation left this turn adds its mana.
                    if ping_engine is not None and add_commander_mana():
                        continue
                    break

            candidates.sort(key=lambda name: proactive_cast_priority(
                name, profiles[name], commander_name, commander_in_play,
                line_members, context["earlyCasts"], dearer))
            # COMMANDER_PING_ENGINE rule F: a finisher is tried before every
            # other candidate, so one that brings E to 40 is cast first.
            if ping_engine is not None:
                candidates.sort(key=lambda name: name not in ping_engine["finishers"])
            # DEC-944 — cast priority. The commander, mana sources and the
            # line's own pieces go first and are never held back. Anything
            # else is filler, and filler only gets cast if a payment leaves
            # (b) the turn's reachable combo/assembly gates and (c) the deck's
            # configured paid activations payable (holds, checked jointly
            # with the payment). The casts never held back take a payment
            # that keeps them when there is one. A hold the pool cannot
            # afford in the first place is dropped rather than left to block
            # development for nothing.
            held = engine_hold_cost()
            if held is not None and not pool.can_cast(held):
                held = None
            keep = holds(pool, held)
            chosen = None
            chosen_x = None
            paid = None
            tapped = ((), 0, None)
            for name in candidates:
                profile = profiles[name]
                # COMMANDER_PING_ENGINE rule F: a finisher (first in the order
                # above) is cast only when it brings E to 40 (X by the X rule
                # below), paid without the holds; otherwise the next
                # candidate is tried.
                if ping_engine is not None and name in ping_engine["finishers"]:
                    found = finisher_cast(name, profile)
                    if found is None:
                        continue
                    chosen_x, paid, tapped = found
                    chosen = name
                    break
                # An X spell (X_SPELL_MIN_X) takes the mana left after the
                # holds as X, or stays in hand. A line piece with {X} in the
                # hand is kept there (decision C), never a candidate; a
                # commander named in a combo line's pieces, cast from the
                # command zone, can be one, and is cast below at X = 0 with
                # the line pieces (one named only in a KEY_COMBOS slot is no
                # line member: the X rule; none in the fleet has {X}). An X
                # spell is never a mana source (its profile
                # says so), so nothing else exempts it from the holds.
                if profile["manaCost"]["X"] and name not in line_members:
                    found = x_payment(profile, keep)
                    if found is None:
                        continue
                    chosen_x, paid, tapped = found
                    chosen = name
                    break
                # G1: a line piece keeps the rest of its line, priced with the
                # piece on the battlefield, not the piece's own cost again
                # (cast_payment).
                found = cast_payment(name, profile, cast_cost(profile), keep, held)
                if found is None:
                    continue
                paid, tapped = found
                chosen = name
                break
            if chosen is None and free_pick is None:
                # Darksteel Monolith, as above: nothing is payable keeping the
                # holds.
                free_pick = free_cast_choice(options)
                if free_pick is None:
                    # COMMANDER_PING_ENGINE rule A, as above.
                    if ping_engine is not None and add_commander_mana():
                        continue
                    break
            if free_pick is not None:
                chosen, chosen_x, paid, tapped = free_pick, None, None, ((), 0, None)
            chosen_profile = profiles[chosen]
            if chosen_x is not None:
                chosen_profile = x_cast_profile(
                    chosen_profile, chosen_x,
                    0 if commander_play_turn is None else 1)
            # LIFE_GAIN_ENGINE: the permanents whose mana this payment spends
            # first this turn (The Great Henge's tap, Forbidden Orchard's).
            used_sources = ([permanent["name"] for permanent in permanents
                             if id(permanent) in paid.tapped - pool.tapped]
                            if life_gain is not None and paid is not None else [])
            # The cost paid (SPELL_COST_REDUCERS taken off: cast_cost, or the X
            # spell's reduced cost at its X, less what convoke or improvise
            # taps pay: the tap way's cost); chosen_profile keeps the printed
            # cost.
            # A Darksteel Monolith cast pays nothing.
            if free_pick is None:
                spend(tapped[2], paid=paid)
            if chosen in hand:
                hand.remove(chosen)
            # An additional cost that gives up a land (Harrow) is paid with
            # the mana, before the cast triggers.
            pay_land_cost(profiles[chosen], turn, pool, hand, permanents, battlefield_lands, profiles)
            # SPELL_COST_REDUCERS steps 2 and 3: the turn's marks, Zimone's
            # counters and the permanents convoke or improvise tapped change
            # only now, once the spell is paid for.
            record_spell_cost_cast(cost_reducers, profiles[chosen], permanents, reducer_state, tapped)
            if tapped[0]:
                refresh()
            cast_triggers(chosen_profile, used_sources)

            # Zhulodok-style cascade fires on cast, so eligibility is checked
            # before resolution; commander CZ casts are not "from hand".
            cascade_fires = (
                cascade is not None
                and commander_in_play
                and chosen != commander_name
                and spell_qualifies_for_cascade(chosen_profile, cascade)
            )

            # DEC-393 — copy-trigger engines also fire on cast: lock the copy
            # count from the board state at trigger time, before the original
            # resolves (its own tokens can't feed its own trigger).
            engine_copies = 0
            if (copy_engine is not None and commander_in_play
                    and chosen != commander_name
                    and not chosen_profile["isPermanent"]
                    and ("Instant" in chosen_profile["typeLine"]
                         or "Sorcery" in chosen_profile["typeLine"])):
                creature_count = (count_creature_permanents(permanents, profiles)
                                  + token_creatures)
                engine_copies = copy_engine_copy_count(
                    copy_engine, chosen_profile, creature_count, copy_gate_uses)
                if engine_copies and copy_engine["mode"] == "tap_gate":
                    copy_gate_uses += 1

            resolve_cast_effects(chosen, chosen_profile, turn, pool, library, hand,
                                 permanents, battlefield_lands, profiles,
                                 commander_colors)
            # LAND_SACRIFICE_ENGINE rule 4: a card that mills as it enters
            # (Aftermath Analyst).
            if land_engine is not None:
                battlefield_lands.cast_entered(chosen)
            imprint_on_entry(chosen, chosen_profile, turn, pool, hand, permanents, profiles, context,
                             commander_in_play, exiled)
            # LIFE_GAIN_ENGINE: the gains of a permanent entering come after
            # it resolves.
            if life_gain is not None and chosen_profile["isPermanent"]:
                gain_life(life_gain_entry_events(
                    next(permanent for permanent in reversed(permanents) if permanent["name"] == chosen),
                    permanents, profiles, life_gain))
            if copy_engine is not None:
                token_creatures += chosen_profile["tokenCreatures"]
            # COMMANDER_PING_ENGINE: a copy of the commander starts with its
            # counters (rule G); a finisher deals its damage (rule F).
            if ping_engine is not None:
                if chosen in ping_engine["copyNames"] and commander_in_play:
                    ping_state["copies"].append(ping_engine["copyStartCounters"])
                if chosen in ping_engine["finishers"]:
                    thirds, damage = ping_finisher_damage(
                        ping_engine, chosen, profiles, commander_name, ping_state["counters"], chosen_x or 0,
                        Counter(permanent["name"] for permanent in permanents))
                    ping_state["tableThirds"] += thirds
                    cumulative_damage += damage

            # DEC-533 — cast/ETB amass credits (an amass X spell amasses the X
            # paid), Saruman's per-noncreature-cast amass X (X = the spell's
            # mana value, X paid included), and entry tracking for the
            # repeatable amass permanents (their triggers start the next turn).
            if amass_engine is not None:
                on_resolve = (chosen_x if chosen in amass_engine["amassXNames"]
                              else amass_engine["amassOnResolve"].get(chosen, 0))
                if on_resolve:
                    apply_amass(on_resolve, turn)
                saruman = amass_engine["perNoncreatureCastMV"]
                if (chosen != commander_name
                        and "Creature" not in chosen_profile["typeLine"]
                        and any(permanent["name"] == saruman
                                for permanent in permanents)):
                    apply_amass(chosen_profile["manaCost"].get("total", 0), turn)
                if chosen in amass_engine["amassPerTurn"]:
                    amass_perm_entry.setdefault(chosen, turn)

            # DEC-404 — token-swarm engine fires on cast (commander already on
            # the battlefield; the commander's own cast never triggers). Mint
            # one token per configured pip in the spell's printed mana cost.
            if (token_engine is not None and commander_in_play
                    and chosen != commander_name
                    and not (token_engine["nonCreatureOnly"]
                             and "Creature" in chosen_profile["typeLine"])):
                swarm_tokens_new += chosen_profile["manaCost"].get(
                    token_engine["pipColor"], 0)

            # TOKEN_MAKER_ENGINE — tokens the cast card makes as it resolves
            # or enters; an X spell makes them at the X paid.
            if token_makers is not None:
                if chosen in token_makers["onResolve"]:
                    make_tokens(*token_makers["onResolve"][chosen])
                if chosen in token_makers["perX"] and chosen_x:
                    make_tokens(token_makers["perX"][chosen] * chosen_x, 0)

            if hatch_engine is not None or haste_sources is not None:
                on_permanent_entered(chosen, turn)

            if chosen == commander_name:
                commander_in_play = True
                if commander_play_turn is None:
                    commander_play_turn = turn
                    # DEC-938 — Thornbite Staff's free attach is "whenever a
                    # Shaman creature enters"; with no equip path in the sim it
                    # only lands if the Staff was already on the battlefield.
                    if hatch_engine is not None:
                        untapper_attached = any(
                            permanent["name"] == hatch_engine["untapperName"]
                            for permanent in permanents
                        )

            if cascade_fires:
                resolve_cascade_triggers(chosen_profile, cascade, turn, pool, library,
                                         hand, permanents, battlefield_lands, profiles,
                                         commander_colors, reserved_combo_pieces, exiled, context,
                                         commander_in_play)

            # Copies are not cast (CR 707.10): they re-credit resolution effects
            # (draw, land-ramp, ledger tokens) but never re-trigger the engine.
            for _ in range(engine_copies):
                resolve_cast_effects(chosen, chosen_profile, turn, pool, library, hand,
                                     permanents, battlefield_lands, profiles,
                                     commander_colors)
                token_creatures += chosen_profile["tokenCreatures"]

        # LAND_SACRIFICE_ENGINE drain-multiplier rule: the extraTrigger card's
        # standing activation, from the mana the main phase left.
        if land_engine is not None:
            hull = next((p for p in permanents if p["name"] == commander_name), None)
            if hull is not None:
                land_engine_trigger(hull)

        # DEC-405 — transform, then free-deploy at the beginning of combat.
        # The activation ({4}{U}{R}, no {T}) is sorcery-speed and paid out of
        # the turn pool like every other cast in this engine; it is never
        # held back, and takes a payment that keeps the gates when one does.
        deploy_combat = 0.0
        if (deploy_engine is not None and commander_in_play
                and not commander_transformed):
            reducer_on_board = any(
                permanent["name"] == deploy_engine["reducerName"]
                for permanent in permanents
            )
            transform_cost = (deploy_engine["reducedTransformCost"]
                              if reducer_on_board
                              else deploy_engine["transformCost"])
            if spend(transform_cost, holds(pool), strict=False):
                commander_transformed = True
                for permanent in permanents:
                    if permanent["name"] == commander_name:
                        # Commander damage moves to the engine ledger below —
                        # zero the record so it isn't double-counted.
                        permanent["combat"] = 0
        if deploy_engine is not None and commander_transformed:
            # Every reserved card (reservedPieces: a line piece kept in the
            # hand, a Walking Ballista, or a tutor or recursion card held for
            # the combo checks) is left in the hand, where the combo checks
            # read the ones that can supply a piece (Wishclaw Talisman).
            deploy_name = deploy_engine_choice(
                deploy_engine, [card for card in hand if card not in reserved_combo_pieces], profiles,
                attached_equipment)
            if deploy_name is not None:
                hand.remove(deploy_name)
                deploy_profile = profiles[deploy_name]
                # Free put-onto-battlefield, not a cast: it re-credits
                # resolution effects but never triggers cast-gated models.
                resolve_cast_effects(deploy_name, deploy_profile, turn, pool,
                                     library, hand, permanents, battlefield_lands,
                                     profiles, commander_colors)
                if "Equipment" in deploy_profile["typeLine"]:
                    attached_equipment.add(deploy_name)
            # Back face is 5/5 flying haste — it swings from the transform
            # turn, pumped by attached bonuses, doubled by double strike.
            attack = deploy_engine["transformedPower"] + sum(
                deploy_engine["equipmentPower"].get(name, 0)
                for name in attached_equipment
            )
            if attached_equipment & deploy_engine["doubleStrikeNames"]:
                attack *= 2
            deploy_combat = float(attack)
            cumulative_damage += deploy_combat

        # DEC-533 — repeatable amass triggers fire from the turn after their
        # permanent landed; March from the Black Gate also needs a combat-ready
        # Army (its trigger is "whenever an Army you control attacks"). Then
        # the Army swings for its counter total, and a connecting Army tempts
        # once more (converted under the same hand-size gate).
        army_combat = 0.0
        if amass_engine is not None:
            army_attacks = (army_ready_turn is not None
                            and turn >= army_ready_turn
                            and army_counters > 0)
            for name, entry_turn in amass_perm_entry.items():
                if turn <= entry_turn:
                    continue
                if name == "March from the Black Gate" and not army_attacks:
                    continue
                if any(permanent["name"] == name for permanent in permanents):
                    apply_amass(amass_engine["amassPerTurn"][name], turn)
            if army_attacks:
                army_combat = float(army_counters)
                cumulative_damage += army_combat
                if (commander_in_play
                        and len(hand) <= amass_engine["temptDrawHandMax"]):
                    hand.clear()
                    for _ in range(4):
                        if library:
                            hand.append(library.pop())
            cumulative_damage += amass_ping_damage
            amass_ping_damage = 0.0

        # DEC-938 — hatch engine. Eggs are made (commander activations, entry
        # and landfall makers), an outlet kills them, and every death reveals
        # the top creature card of the library onto the battlefield free.
        if hatch_engine is not None:
            hatches_left = hatch_engine["maxHatchesPerTurn"]  # noqa: F841 (nonlocal)
            haste_now = (haste_sources is not None
                         and team_haste_active(haste_sources, permanents))
            # `hatch_engine_state` holds the commander-readiness and outlet
            # rules (DEC-944 moved them there so the activation hold and the
            # activations themselves agree). Skullclamp and Palani's Hatcher add
            # own-turn capacity once an instant-speed outlet is online but do
            # not open the engine on their own (board scope, DEC-938) — Eggs
            # they would eat with no altar out are a floor.
            refresh()
            engine_state = hatch_engine_state()
            board = engine_state["board"]
            instant_outlet = engine_state["instantOutlet"]
            outlet_online = engine_state["outletOnline"]
            engine_online = engine_state["online"]
            commander_record = engine_state["commander"]
            # Thornbite Staff, attached as she entered, untaps her whenever a
            # creature dies (an Egg, to any outlet).
            staff_attached = untapper_attached and hatch_engine["untapperName"] in board

            # Own-turn commander activations: {2}, {T} each out of what the
            # casts left, keeping the reachable gates and a held Aggravated
            # Assault (assault_hold). Her {T} taps her, so one
            # per untap and she does not attack after it — unless Thornbite
            # Staff untaps her per creature death: only with Ashnod's Altar out
            # does the Egg it just ate pay ({C}{C}) for the next activation.
            # The Eggs' deaths below untap her (staff_attached).
            if engine_online:
                thornbite = (untapper_attached
                             and hatch_engine["untapperName"] in board
                             and hatch_engine["untapperRequiresName"] in board)
                untaps = hatch_engine["maxEggsPerTurn"] if thornbite else 1
                egg_multiplier = hatch_egg_multiplier(hatch_engine, permanents)
                for activation in range(min(untaps, hatch_engine["maxEggsPerTurn"])):
                    if activation > 0 and thornbite:
                        pass  # the Altar's {C}{C} from the last Egg pays for it
                    elif not spend(hatch_engine["activationCost"], holds(pool, assault_hold(pool)),
                                   taps=commander_record):
                        break
                    eggs_on_board += egg_multiplier

            # Own-turn sacrifice outlets, in mana order: Skullclamp equips
            # ({1} each, two cards per Egg) first because they are the only
            # outlet that pays the deck back, then the free/limited ones.
            # The dies-trigger only needs the commander on the battlefield, not
            # untapped or unsick — an Egg dying on her cast turn still hatches.
            if (commander_in_play and outlet_online
                    and eggs_on_board + tough_eggs_on_board > 0):
                clamp_deaths = 0
                # +1/-1 kills a 0/1 Egg; the 0/2 Dragon Eggs survive as 1/1s.
                if hatch_engine["sorceryOutletName"] in board:
                    while (eggs_on_board > clamp_deaths
                           and spend(hatch_engine["sorceryOutletCost"], holds(pool, assault_hold(pool)))):
                        clamp_deaths += 1
                        for _ in range(hatch_engine["sorceryOutletDraw"]):
                            if library:
                                hand.append(library.pop())
                eggs_on_board -= clamp_deaths
                free_deaths = eggs_on_board + tough_eggs_on_board
                # DEC-944 — Palani's Hatcher sacrifices at the *beginning of
                # combat*, so the Egg it eats and the creature that reveals
                # belong to combat phase 0, not to the precombat main phase.
                # That matters for the DEC-940 multipliers: Xenagos cannot
                # target a creature that was not on the battlefield when his
                # beginning-of-combat trigger went on the stack, and Zopandrel's
                # doubling had already resolved. Split the free deaths so only
                # the Hatcher's share carries the `combat_phase=0` mark. With an
                # instant-speed outlet (Ashnod's Altar) the main phase has
                # already eaten every Egg, so the Hatcher gets none.
                combat_outlet_deaths = 0
                if not instant_outlet:
                    # High Market ({T}, Sacrifice a creature) sacrifices one
                    # Egg while one is untapped (its mana unspent): its {T}
                    # is paid like any cost, keeping the reachable gates and a
                    # held Aggravated Assault
                    # (G3), and the sacrifice counts only when it is paid.
                    market = next((permanent for permanent in permanents
                                   if permanent["name"] in hatch_engine["limitedOutletNames"]
                                   and not permanent.get("tapped")), None)
                    limited_capacity = 1 if (
                        market is not None and free_deaths > 0
                        and spend(combine_mana_costs([]), holds(pool, assault_hold(pool)),
                                  taps=market)) else 0
                    combat_capacity = (
                        1 if hatch_engine["combatOutletNames"] & board else 0)
                    free_deaths = min(free_deaths,
                                      limited_capacity + combat_capacity)
                    combat_outlet_deaths = max(0, free_deaths - limited_capacity)
                # Spend the Clamp-proof Eggs on the free outlets first so the
                # 0/1s stay as Clamp fuel for the next turn.
                from_tough = min(free_deaths, tough_eggs_on_board)
                tough_eggs_on_board -= from_tough
                eggs_on_board -= free_deaths - from_tough
                hatches_per_egg = 1 + len(hatch_engine["extraHatchNames"] & board)
                main_deaths = clamp_deaths + free_deaths - combat_outlet_deaths
                run_hatches(main_deaths * hatches_per_egg,
                            turn if haste_now else None)
                run_hatches(combat_outlet_deaths * hatches_per_egg,
                            turn if haste_now else None, combat_phase=0)
                if staff_attached and commander_record is not None and main_deaths + combat_outlet_deaths > 0:
                    commander_record["tapped"] = False

            # Attack-triggered hatches (Raph & Mikey): the creature enters
            # tapped and attacking, so it is combat-ready this turn. Annie Joins
            # Up doubles the trigger (they are legendary). Independent of the
            # Egg engine — no commander and no outlet needed.
            for name in sorted(hatch_engine["combatHatchNames"] & board):
                record = next((permanent for permanent in permanents
                               if permanent["name"] == name), None)
                if record is None or record["combatReadyTurn"] > turn:
                    continue
                triggers = 1 + (1 if hatch_engine["legendaryTriggerDoublerName"]
                                in board else 0)
                run_hatches(triggers, turn, combat_phase=0)

            # Seedborn Muse untaps the commander (and the lands) on each of the
            # three opponents' untap steps: three free activations after your
            # combat. Only instant-speed outlets serve them, and the creatures
            # they put down are ready on your next turn regardless of haste.
            board = {permanent["name"] for permanent in permanents}
            if (engine_online and hatch_engine["untapStepName"] in board
                    and (hatch_engine["instantOutletNames"] & board
                         or hatch_engine["limitedOutletNames"] & board)):
                activations = hatch_engine["untapStepActivations"]
                eggs = activations * hatch_egg_multiplier(hatch_engine, permanents)
                # High Market alone still sacrifices one Egg per opponent untap.
                deaths = eggs if (hatch_engine["instantOutletNames"] & board) \
                    else min(eggs, activations)
                eggs_on_board += eggs - deaths
                hatches_per_egg = 1 + len(hatch_engine["extraHatchNames"] & board)
                run_hatches(deaths * hatches_per_egg, None)

        # DEC-940 — combat phases. A deck with no COMBAT_MODIFIERS entry runs
        # exactly one phase and `combat_phase_damage` returns the unmodified sum
        # of ready attackers, so this is the behaviour the goldfish has always
        # had. For a configured deck each phase re-applies the multipliers
        # (Zopandrel -> Xenagos -> Raphael), the per-combat hatch triggers fire
        # again at every extra combat, and extra phases come from the trigger
        # queue first, then from Aggravated Assault paid out of what the turn's
        # casts and Egg activations left in the pool.
        combat_total = 0.0
        phase_index = 0
        max_phases = combat_modifiers["maxCombatPhases"] if combat_modifiers else 1
        trigger_extras = 0
        excluded_attackers: set[str] = set()
        if combat_modifiers is not None and celebrant_exert_turn == turn - 1:
            # An exerted creature does not untap during your next untap step.
            excluded_attackers |= combat_modifiers["exertCombatNames"]
        # R1 — attackers are declared after the gates' reachability is
        # checked, on the mana the cast loop held for them (the gates are read
        # after combat, below). A creature tapped this turn (by its own {T}
        # for mana or an ability) does not attack; a creature whose mana a
        # reachable gate, or a held Aggravated Assault, needs is kept back (the
        # most combat attacks first); a creature that attacked pays for nothing
        # afterwards with mana its own {T} makes (Urza's mana taps other
        # artifacts: it stays); a creature whose {T} land fetch the turn can
        # pay stays home to fetch (fetches_instead).
        refresh()
        board_now = {permanent["name"] for permanent in permanents}
        paid_combat = (combat_modifiers is not None
                       and combat_modifiers["paidCombatName"] in board_now)
        # What the attackers must leave payable: the reachable gates and a
        # held Aggravated Assault, together where they can be paid together
        # (holds, G2).
        combat_keep = (holds(pool, combat_modifiers["paidCombatCost"] if paid_combat else None)
                       if (has_gates or paid_combat) else [])

        def taps_to_attack(permanent: dict) -> bool:
            """Attacking taps it and its mana needs it untapped."""
            profile = profiles[permanent["name"]]
            return not profile["vigilance"] and profile["manaTapsSelf"]

        def after_attack(attacking: list[dict]) -> "GoldfishManaPool":
            gone = {id(p) for p in attacking if taps_to_attack(p)}
            return pool.without(lambda atom: atom_source_id(atom) not in gone)

        def held_reach(test_pool: "GoldfishManaPool") -> tuple:
            return (tuple(any(test_pool.can_cast(cost) for cost in costs) for costs in combat_keep)
                    + tuple(test_pool.lasting().can_cast(cost) for cost in fetch_keep))

        def loses_hold(baseline: tuple, attacking: list[dict]) -> bool:
            return any(was and not now for was, now in zip(baseline, held_reach(after_attack(attacking))))

        def fetches_instead(permanent: dict) -> bool:
            """A creature with a {T} land fetch (Embodiment of Spring) stays
            home when the end of the turn can activate it: by the test the
            activation itself uses (land_fetch_payment), on the lasting mana it
            is paid from (one-shot mana such as Lotus Petal's is not), leaving
            the holds payable (the reachable gates and a held Aggravated
            Assault). An attack would leave it tapped. A creature with
            vigilance attacks and fetches."""
            profile = profiles[permanent["name"]]
            search = profile["landFetch"]
            return bool(search and search["tapsSelf"] and not profile["vigilance"]
                        and land_fetch_payment(permanent, turn, pool.lasting(), library, permanents,
                                               battlefield_lands, profiles, commander_colors, combat_keep)
                        is not None)

        fetch_home = {id(p) for p in ready_attackers(permanents, turn) if fetches_instead(p)}
        # The fetch of a creature kept home joins what the attackers must leave
        # payable, as the holds do, read on the lasting mana the end of the
        # turn pays it from (held_reach): a mana creature whose {T} mana it
        # needs (Llanowar Elves) stays home too.
        fetch_keep = [profiles[p["name"]]["landFetch"]["cost"]
                      for p in ready_attackers(permanents, turn) if id(p) in fetch_home]
        candidates_to_attack = [permanent for permanent in attack_candidates(permanents, turn)
                                if permanent["name"] not in excluded_attackers and id(permanent) not in fetch_home]
        first_attackers = candidates_to_attack
        hold_baseline = held_reach(pool)
        if any(hold_baseline) and loses_hold(hold_baseline, candidates_to_attack):
            kept = {id(p) for p in candidates_to_attack}
            for permanent in sorted(candidates_to_attack, key=lambda p: (-p["combat"], p["name"])):
                trial = [p for p in candidates_to_attack if id(p) not in kept or p is permanent]
                if not loses_hold(hold_baseline, trial):
                    kept.discard(id(permanent))
            first_attackers = [p for p in candidates_to_attack if id(p) not in kept]
        # The gates are read after combat (below) on the mana kept for them:
        # what was reachable before attackers were declared still is.
        attacked: set = set()
        any_attacker = False
        while True:
            if phase_index > 0:
                run_combat_phase_hatches(phase_index)
            board_now = {permanent["name"] for permanent in permanents}
            if phase_index == 0:
                attackers = [p for p in first_attackers if p["name"] not in excluded_attackers]
            else:
                # Every extra combat follows an effect that untaps the
                # creatures (Aggravated Assault, Aurelia, Tifa, Combat
                # Celebrant's "all other creatures"), so creatures tapped for
                # mana attack in it too; the mana they would make after the
                # untap is not credited (a floor). A creature kept home whose
                # mana is still held for a gate stays home.
                held_home = {atom_source_id(atom) for atom in pool.sources} & {
                    id(p) for p in candidates_to_attack if p not in first_attackers}
                attackers = [p for p in ready_attackers(permanents, turn)
                             if p["name"] not in excluded_attackers and id(p) not in held_home
                             and id(p) not in fetch_home]
            any_attacker = any_attacker or bool(attackers)
            for permanent in attackers:
                if not profiles[permanent["name"]]["vigilance"]:
                    permanent["tapped"] = True
                if taps_to_attack(permanent):
                    attacked.add(id(permanent))
            pool = pool.without(lambda atom: atom_source_id(atom) not in attacked)
            refresh()
            combat_total += combat_phase_damage(
                attackers, combat_modifiers, board_now, phase_index)
            # LIFE_GAIN_ENGINE: each lifelink attacker's combat damage is one
            # gain event, after the damage.
            if life_gain is not None:
                gain_life(sum(1 for permanent in attackers if permanent["name"] in life_gain["lifelinkNames"]))
            if combat_modifiers is None:
                break
            if phase_index == 0:
                # Aurelia and Tifa both trigger off the first combat only, and
                # both are legendary creatures, so Annie Joins Up doubles them.
                annie = (2 if combat_modifiers["legendaryTriggerDoublerName"]
                         in board_now else 1)
                attacker_names = {permanent["name"] for permanent in attackers}
                if combat_modifiers["extraCombatAttackerNames"] & attacker_names:
                    trigger_extras += annie
                if (combat_modifiers["powerGatedCombatNames"] & attacker_names
                        and any(profiles[permanent["name"]]["printedPower"]
                                >= combat_modifiers["powerGateThreshold"]
                                for permanent in attackers)):
                    trigger_extras += annie
                celebrant = combat_modifiers["exertCombatNames"] & attacker_names
                if celebrant:
                    celebrant_exert_turn = turn
                    trigger_extras += 1
                    # It untaps all *other* creatures, so it sits out the rest
                    # of this turn's combats.
                    excluded_attackers |= celebrant
            if phase_index + 1 >= max_phases:
                break
            if trigger_extras > 0:
                trigger_extras -= 1
            elif (combat_modifiers["paidCombatName"] in board_now
                  and spend(combat_modifiers["paidCombatCost"], holds(pool))):
                pass
            else:
                break
            phase_index += 1
        cumulative_damage += combat_total
        # Combat is over: no creature attacks again this turn, so its mana
        # costs what a land's does (GoldfishManaPool.rank).
        pool = pool.after_combat()
        refresh()
        # TOKEN_MAKER_ENGINE attack makers: from the turn after the maker was
        # cast it attacks, its trigger makes tokens tapped and attacking, and
        # they join the ready tokens that swing below.
        if token_makers is not None:
            out_before_this_turn = {permanent["name"] for permanent in permanents
                                    if permanent.get("enteredTurn", turn) < turn}
            for maker, count in sorted(token_makers["attackMakers"].items()):
                if maker in out_before_this_turn:
                    make_tokens(count, 0, attacking=True)
            for maker in sorted(token_makers["growingAttackMakers"]):
                if maker in out_before_this_turn:
                    attack_maker_counters[maker] = attack_maker_counters.get(maker, 0) + 1
                    make_tokens(attack_maker_counters[maker], 0, attacking=True)
        # DEC-404 — token-swarm combat: ready tokens swing every turn, each
        # pumped by battlefield anthems; the commander's variable power adds
        # commanderPowerPerToken per ready token once he can attack himself.
        # TOKEN_MAKER_ENGINE tokens swing on the same ledger and convention.
        swarm_combat = 0.0
        swarm_config = token_engine if token_engine is not None else token_makers
        if swarm_config is not None and swarm_tokens_ready > 0:
            anthem_count = sum(
                1 for permanent in permanents
                if permanent["name"] in swarm_config["anthemNames"]
            )
            swarm_combat = swarm_tokens_ready * (
                swarm_config["tokenPower"] + anthem_count)
            if (token_engine is not None
                    and commander_in_play and commander_play_turn is not None
                    and commander_play_turn < turn):
                swarm_combat += (token_engine["commanderPowerPerToken"]
                                 * swarm_tokens_ready)
            cumulative_damage += swarm_combat
        if not combo_ready_ever and combo_lines:
            combo_ready_ever = combo_ready_this_turn(
                turn=turn,
                hand=hand,
                permanents=permanents,
                library=library,
                exiled=exiled,
                combo_lines=combo_lines,
                profiles=profiles,
                pool=pool,
                commander_name=commander_name,
            )
        for idx, line in enumerate(assembly_lines):
            if assembly_turn[idx] is not None:
                continue
            if combo_assembled_this_turn(
                turn=turn,
                hand=hand,
                permanents=permanents,
                library=library,
                assembly_line=line,
                profiles=profiles,
                pool=pool,
                commander_name=commander_name,
            ):
                assembly_turn[idx] = turn
        # TOKEN_MAKER_ENGINE activated makers, once per turn each in name
        # order, paid out of the mana the turn's casts left after the gates
        # above have read the pool. Each cost has the maker's own {T}: it
        # must be untapped (a land that entered tapped is tapped) and is
        # tapped for the ability, so a land maker's own mana cannot pay (spend
        # ``taps``). A cost that untaps a tapped creature needs one (G7): a
        # creature that attacked, was tapped for mana or was tapped for convoke
        # (SPELL_COST_REDUCERS; no spell is cast after this), or a token that
        # attacked (stampede-acres' one vigilance creature, Adeline, makes
        # tapped tokens when she attacks).
        if token_makers is not None:
            tapped_creature = swarm_tokens_ready > 0 or any(
                permanent.get("tapped") and "Creature" in profiles[permanent["name"]]["typeWords"]
                for permanent in permanents)
            for maker, cost in sorted(token_makers["activatedMakers"].items()):
                record = next((permanent for permanent in permanents
                               if permanent["name"] == maker), None)
                if record is None or (
                        maker in token_makers["needsTappedCreature"] and not tapped_creature):
                    continue
                if spend(cost, taps=record):
                    make_tokens(1, 0)
                    if maker in token_makers["needsTappedCreature"]:
                        # Its cost untaps the tapped creature (the first in
                        # board order; a token that attacked otherwise).
                        untapped = next((permanent for permanent in permanents if permanent.get("tapped")
                                         and "Creature" in profiles[permanent["name"]]["typeWords"]), None)
                        if untapped is not None:
                            untapped["tapped"] = False
                            refresh()
        # End of turn, out of the lasting mana the turn left (one-shot mana not
        # spent is kept): a spent Basalt Monolith re-arms, then the land
        # fetches are activated, each payment settled before the next
        # (spend_mana). The board, and availableMana (a land a fetch puts
        # onto the battlefield untapped adds its mana), are read after these.
        lasting_left = rearm_once_sources(permanents, pool.lasting(), battlefield_lands, profiles)
        left_mana = activate_land_fetches(turn, lasting_left, library, hand, permanents, battlefield_lands,
                                          profiles, commander_colors)
        available_mana = left_mana.added
        # LAND_SACRIFICE_ENGINE rule 3: a warp body is exiled at the end step.
        if land_engine is not None:
            land_engine_leave("end", permanents, battlefield_lands)
        # `metrics_from_board` re-sums one unmodified combat from the board, so
        # hand it the difference the extra phases, the multipliers and the
        # creatures that did not attack made — exactly 0.0 for a deck with no
        # COMBAT_MODIFIERS entry whose ready creatures all attacked.
        combat_modifier_bonus = combat_total - sum(
            permanent["combat"] for permanent in ready_attackers(permanents, turn))
        by_turn[turn] = metrics_from_board(
            turn=turn,
            permanents=permanents,
            profiles=profiles,
            commander_name=commander_name,
            commander_in_play=commander_in_play,
            cumulative_damage=cumulative_damage,
            meaningful_threshold=meaningful_threshold,
            combo_ready_ever=combo_ready_ever,
            extra_combat=(swarm_combat + deploy_combat + army_combat
                          + combat_modifier_bonus),
            available_mana=available_mana,
            table_thirds=None if ping_state is None else ping_state["tableThirds"],
        )

    return by_turn, assembly_turn


def _run_goldfish_chunk(args):
    """Worker chunk for multiprocessing goldfish simulation."""
    decklist, context, num_games, meaningful_threshold, seed = args
    # Seed per chunk so the whole run is reproducible regardless of how the games
    # are split across workers (fixed chunk count + fixed per-chunk seed). (DEC-363)
    random.seed(seed)
    num_combos = len(context.get("assemblyLines", []))
    aggregate = {
        "lands": {turn: [] for turn in range(1, NUM_TURNS + 1)},
        "ramp": {turn: [] for turn in range(1, NUM_TURNS + 1)},
        "threats": {turn: [] for turn in range(1, NUM_TURNS + 1)},
        "available_mana": {turn: [] for turn in range(1, NUM_TURNS + 1)},
        "pressure": {turn: [] for turn in range(1, NUM_TURNS + 1)},
        "combat": {turn: [] for turn in range(1, NUM_TURNS + 1)},
        "cumulative_damage": {turn: [] for turn in range(1, NUM_TURNS + 1)},
        "commander_cast": Counter(),
        "first_threat": Counter(),
        "meaningful_board": Counter(),
        "lethal_proxy": Counter(),
        "combo_lethal": Counter(),
        # COMMANDER_PING_ENGINE only (empty for every other deck): the games
        # whose E has reached 40, per turn.
        "table_kill": Counter(),
        # Per-combo cumulative "assembled by turn T" game counts.
        "combo_assembled": [{turn: 0 for turn in range(1, NUM_TURNS + 1)} for _ in range(num_combos)],
    }

    for _ in range(num_games):
        by_turn, assembly_turn = simulate_goldfish_game(
            decklist, context, meaningful_threshold)
        for turn in range(1, NUM_TURNS + 1):
            metrics = by_turn[turn]
            if "tableKill" in metrics:
                aggregate["table_kill"][turn] += metrics["tableKill"]
            aggregate["lands"][turn].append(metrics["lands"])
            aggregate["ramp"][turn].append(metrics["ramp"])
            aggregate["threats"][turn].append(metrics["threats"])
            aggregate["available_mana"][turn].append(metrics["availableMana"])
            aggregate["pressure"][turn].append(metrics["pressure"])
            aggregate["combat"][turn].append(metrics["combat"])
            aggregate["cumulative_damage"][turn].append(metrics["cumulativeDamage"])
            aggregate["commander_cast"][turn] += metrics["commanderCast"]
            aggregate["first_threat"][turn] += metrics["firstThreat"]
            aggregate["meaningful_board"][turn] += metrics["meaningfulBoard"]
            aggregate["lethal_proxy"][turn] += metrics["lethalProxy"]
            aggregate["combo_lethal"][turn] += metrics["comboLethal"]
        for idx, earliest in enumerate(assembly_turn):
            if earliest is None:
                continue
            for turn in range(earliest, NUM_TURNS + 1):
                aggregate["combo_assembled"][idx][turn] += 1

    return aggregate


def merge_goldfish_stats(chunks: list[dict]) -> dict:
    """Merge multiprocessing goldfish chunk results."""
    num_combos = len(chunks[0]["combo_assembled"]) if chunks else 0
    merged = {
        "lands": {turn: [] for turn in range(1, NUM_TURNS + 1)},
        "ramp": {turn: [] for turn in range(1, NUM_TURNS + 1)},
        "threats": {turn: [] for turn in range(1, NUM_TURNS + 1)},
        "available_mana": {turn: [] for turn in range(1, NUM_TURNS + 1)},
        "pressure": {turn: [] for turn in range(1, NUM_TURNS + 1)},
        "combat": {turn: [] for turn in range(1, NUM_TURNS + 1)},
        "cumulative_damage": {turn: [] for turn in range(1, NUM_TURNS + 1)},
        "commander_cast": Counter(),
        "first_threat": Counter(),
        "meaningful_board": Counter(),
        "lethal_proxy": Counter(),
        "combo_lethal": Counter(),
        "table_kill": Counter(),
        "combo_assembled": [{turn: 0 for turn in range(1, NUM_TURNS + 1)} for _ in range(num_combos)],
    }

    for chunk in chunks:
        for key in ("lands", "ramp", "threats", "available_mana", "pressure", "combat", "cumulative_damage"):
            for turn in range(1, NUM_TURNS + 1):
                merged[key][turn].extend(chunk[key][turn])
        for key in ("commander_cast", "first_threat", "meaningful_board", "lethal_proxy", "combo_lethal",
                    "table_kill"):
            merged[key].update(chunk[key])
        for idx in range(num_combos):
            for turn in range(1, NUM_TURNS + 1):
                merged["combo_assembled"][idx][turn] += chunk["combo_assembled"][idx][turn]
    return merged


GOLDFISH_MANA_METHODOLOGY = (
    " Mana model (owner-approved 2026-11-19, review rounds 1 to 5 2026-11-20): a permanent gives the "
    "mana its own text gives a pilot on a normal turn, using only itself and what the goldfish has on"
    " its own battlefield; a wording the parser is known not to read stops the export. The face on "
    "the battlefield is read (a modal DFC with a spell front and a land back is on the battlefield "
    "as its land face, played as a land unless it is a combo-line or assembly piece the goldfish "
    "keeps in the hand; a Pathway "
    "played from the hand enters as the face that adds a commander colour the lands lack, one a "
    "search or a fetch land puts onto the battlefield front face up), without reminder text; an "
    "ability granted to a group the card belongs to counts for the card itself, the grant's subject "
    "read in full (\"Other creatures you control have\" gives the card nothing); basic land types make "
    "their colour, and a land that gives every land a type (Urborg, Tomb of Yawgmoth) or a permanent "
    "that gives every land exactly \"{T}: Add\" one mana (Chromatic Lantern) lets every land make that "
    "colour too (one mana a land, a land with no mana ability of its own included: Maze of Ith), from"
    " the moment it enters. A permanent taps once a turn: its best single ability, and at one mana "
    "the union of the colours of the abilities it could use instead; mana \"of any one color\" (Lotus "
    "Field, Wirewood Channeler, Nykthos) is all one colour, Nykthos each colour as much as its own "
    "devotion. Mana in an ability's cost is netted, but an ability that turns one mana into others (a"
    " filter land's, a Signet's) needs a mana that another permanent makes that turn (owner-approved "
    "2026-12-31); mana for spells of a kind alone (Cavern of Souls' colours) pays for none. Which mana "
    "pays is not settled: one of a creature that attacks all the same, or of a one-shot source kept for "
    "later, can (reads high). A permanent that sacrifices itself for mana, or "
    "does not untap, gives that mana once, kept until a turn needs it; one that sacrifices itself "
    "leaves the battlefield as its mana is spent; one with \"{N}: Untap this\" (Basalt Monolith) is "
    "untapped at the end of the turn it was spent or any later turn with N of the lasting mana left. "
    "A cost that taps or sacrifices another permanent gives nothing, even \"Sacrifice an artifact\" on "
    "an artifact (Krark-Clan Ironworks), except Urza, Lord High Artificer's \"Tap an untapped "
    "artifact\": his Construct token's {U} is his, and each other untapped noncreature artifact with "
    "no mana of its own taps for its own {U} (it is the permanent tapped, and then cannot pay its own"
    " {T} cost), from the turn he enters or it does; never a combo-line or assembly-line member whose"
    " line needs it untapped, one with an activated ability of its own with {T} in its cost (Isochron"
    " Scepter; an Equipment such as Sword of Feast and Famine can be tapped), nor an artifact that "
    "entered tapped (Nevinyrral's Disk) or whose own {T} ability was used (The One Ring's draw, as it"
    " is cast and each later activation). Conditions on the goldfish's own battlefield are read as "
    "each turn's pool is built and as a permanent enters (land types; land and artifact counts; "
    "Elves; Swamps; Tron; devotion; colours among permanents; a legendary creature; Reflecting Pool's"
    " colours: what the other lands could produce, the face a Pathway was played as and what each of "
    "their mana abilities would make on this board, read before the ability's cost is netted and "
    "whatever its condition or cost (The Mycosynth Gardens' {1}, {T} any colour; Cabal Coffers makes "
    "black only with a Swamp out)). After every resolution (a cast, a land put onto the battlefield, "
    "a permanent leaving, a grant or trigger source entering) the turn's unspent mana is read from "
    "the board again: the mana already made (floating) plus what the untapped permanents not yet used"
    " give, with the triggers and grants out at that moment. Variable amounts count what the card "
    "alone guarantees. A creature's {T} mana (a land creature's too: Dryad Arbor enters untapped and "
    "summoning sick) and a permanent that enters tapped (a rider after it included: Noble's Purse) "
    "make mana from the next turn, and a creature's other {T} abilities wait too (Embodiment of "
    "Spring's land fetch; Sakura-Tribe Elder's has no {T}). "
    "Each permanent is tapped or untapped for the turn: tapped as it "
    "enters tapped, when its own {T} makes mana that is spent (Urza taps other artifacts, not "
    "himself; a vigilant creature is not: M9, the pilot attacks first and casts after combat, so a "
    "vigilant mana creature both attacks and pays), when it attacks (not with vigilance) and when one"
    " of its own {T} abilities is used (the hatch commander's Egg, until Thornbite Staff untaps her "
    "as an Egg dies to any outlet; High Market's sacrifice, which counts only when paid; Castle "
    "Ardenvale's token; a land fetch). Every spend (casts, X, activations, the end of the turn's "
    "untaps and land fetches) is one exact payment, settled before the next: a payment is found "
    "whenever the cost and what the turn holds can be paid together, never otherwise, and of the "
    "payments that keep the holds the most preferred is taken (a one-colour activation is made as one"
    " colour, and its other mana is that colour). The holds: each reachable gate, and the held "
    "activation, the two kept together from the same mana where they can be paid together; a line "
    "piece being cast keeps the rest of its line, priced with the piece on the battlefield; the hatch"
    " engine's payments (the Egg activation, Skullclamp's equip, High Market's {T}) keep the "
    "reachable gates and a held Aggravated Assault the pool can still pay. A hold is checked against "
    "the pool as it stands before a source that sacrifices itself for the payment leaves (Lotus Petal"
    " as the only artifact beside Spire of Industry), an over-credit. Spend order: mana already made "
    "(floating) first; then lands, noncreature mana and creatures that could not attack (the "
    "narrowest colours first; a land with a {T} ability the turn uses later, as Castle Ardenvale, "
    "High Market and a Myriad Landscape whose fetch can net a land in this deck, last among them); "
    "then one-shot mana (the fewest sources); then creatures that could attack and are not vigilant "
    "(the fewest, then the least combat, then the fewest one-shot sources beside them). After combat "
    "a creature's mana costs what a land's does. The combo and assembly gates' reachability is "
    "checked before attackers are declared, and the gates are read after combat on the mana kept for "
    "them: a creature whose mana a reachable gate, or a held Aggravated Assault, needs stays home; a "
    "tapped creature does not attack, and one that attacked pays for nothing afterwards with mana its"
    " own {T} makes. An extra combat follows an effect that untaps the creatures, so creatures tapped"
    " for mana attack in it too; the mana they would make after that untap is not credited. \"Whenever"
    " you cast a spell, add\" (Birgi) adds as each spell is cast and taps nothing; \"Whenever a land "
    "you control enters, add one mana of any color\" (Lotus Cobra, Nissa, Resurgent Animist, whose "
    "second sentence is not credited) adds one mana of the commander's colours for each land of ours "
    "that enters while it is out, in the main phase the land enters in, and taps nothing: the land "
    "drop, a fetch land and then the land it finds (two entries), and each land a spell, an entering "
    "trigger or a land-fetching permanent puts onto the battlefield; \"add an additional\""
    " triggers (Crypt Ghast, Badgermole Cub, Forsaken Monument) add one per permanent tapped that "
    "fires them, also for mana that comes online during the turn (a source entering, a Saga's last "
    "chapter); Forsaken Monument's extra belongs to the colourless choice of an activation: a "
    "permanent that makes {C} always gets it (one-shot {C} included: that extra is one-shot too), one"
    " that makes {C} or a colour (Nykthos, a pain land) gets it only when it makes {C}. Halo "
    "Fountain's token needs a tapped creature to untap (one that attacked, was tapped for mana or was tapped"
    " for convoke, not"
    " one only waiting out the turn it entered), and that creature is untapped: one that attacked can"
    " then make its mana; one already tapped for mana is not credited again. Lands: how a land enters"
    " is read against the lands, permanents and hand at that moment (a Snarl reveals from the hand; "
    "\"two or more opponents\" is always met; \"your opponents control eight or more lands\" is met from "
    "the fourth land drop, DEC-688 / DEC-929); a fetch land is cracked as it is played for the legal land "
    "left in the library that the order of land drops (below) puts first, which enters with its own types, "
    "colours and entry rule (tapped "
    "when the search says so, untapped by the search's own condition), and the fetch land leaves; "
    "with nothing to find it stays and makes no mana of its own. A land whose own entering trigger "
    "sacrifices it for one land of the library (Riveteers Overlook) is cracked as it is played in the "
    "same way, but leaves even with nothing to find. A land that sacrifices or returns "
    "lands as it enters waits for them, and they leave at once (the fewest mana first; any land of ours, "
    "tapped or not, the turn it entered included, but Scorched Ruins, which sacrifices two untapped lands "
    "instead of entering, only lands whose mana is on that turn), so later land"
    " counts fall: sacrificed instead of entering (Scorched Ruins) they are lost untapped, taken by "
    "its entering trigger (Lotus Field, Simic Growth Chamber) they are tapped first and that mana, "
    "floating, is spent first that turn, and a returned land goes back to the hand. A land with no "
    "mana whose entering trigger sacrifices a land and which stops our creatures attacking (Glacial "
    "Chasm) is never played, and the mulligan does not count it as a land. A Saga makes its "
    "mana for as many turns as it has chapters, is tapped as its last chapter resolves (that mana "
    "floats) and leaves. Imprint (owner-approved): Ugin's Labyrinth exiles a colourless card of mana "
    "value 7 or more from the hand and makes {C}{C}, else {C}; Chrome Mox exiles a coloured "
    "nonartifact, nonland card and makes one mana of its colours, and is not cast, paid or by "
    "cascade, while no card can be exiled for it; the card exiled is one the goldfish holds back as "
    "interaction or an alternative a combo line or a table slot keeps in the hand and no line names "
    "plainly, ranked together (the most colours, then the highest mana value, then the name latest in the "
    "alphabet, first), "
    "if the hand holds one, else the castable card last in its cast order, and it leaves the hand; "
    "never exiled, in every deck: tutor and recursion cards (by their roles), combo-line "
    "and assembly-line members, the other reserved combo pieces, "
)
# The rest of GOLDFISH_MANA_METHODOLOGY; goldfish_mana_methodology puts the
# deploy engine's Equipment between the two only for a deck that has one.
GOLDFISH_MANA_METHODOLOGY_REST = (
    "a land, and a modal "
    "card with a spell front and a land back (played as its land, or kept in the hand as a line "
    "piece); a transforming card with a land back (Growing Rites of Itlimoc, an enchantment on its "
    "front) can be exiled. Land-ramp spells move the lands their text says, each destination "
    "as written (an untapped land's mana joins the turn); one whose additional cost sacrifices a land "
    "(Harrow) is cast only with a land of ours to give up (tapped or not, the turn it entered included), "
    "and gives up the one that makes the least mana, tapped for mana first (the unused mana of a land "
    "whose mana is on that turn floats); a spell that puts no more lands "
    "onto the battlefield than it gives up (Scapeshift, Crop Rotation) is never cast; \"a basic land "
    "card or Planet card\" (Genesis Device) is read as a basic land card (no deck that holds it has a Planet "
    "card), and a "
    "permanent's {T} abilities beside its entering search are not read (Genesis Device's); a search "
    "looks at a card as it is in the "
    "library, its front face (a modal DFC whose front is a spell is not a land card there); a land a "
    "search puts onto the battlefield gives up the lands its entry takes, as one that is played does "
    "(Simic Growth Chamber), and a search of a spell or an ability chooses its land by an order of its "
    "own, not by that of land drops: one usable that turn (a land creature is not), then the most of the "
    "commander's colours that the lands out lack, the most of them that it makes, the most colours and the "
    "last name; land-fetching permanents (Wayfarer's Bauble, Sakura-Tribe Elder, Myriad "
    "Landscape) are cracked at the end of the turn with mana the turn left when they net a land, a "
    "{T} cost needing them untapped, and \"share a land type\" finds the most lands of one type. Mana "
    "sources for the cast order and the holds (the mulligan counts its own: the paragraph that begins "
    "\"Mulligan\"): a permanent with mana every turn, a "
    "land-ramp spell, a land-fetching permanent, an imprint permanent. "
    "While the commander is uncast, at any point of a turn whose mana can pay for it, a mana source "
    "that costs more than the commander waits for it (owner decision 2026-12-22), both read at the "
    "cost the goldfish would pay at that point, the reductions credited below taken off (what "
    "convoke or improvise would tap is still part of the cost): it is ranked right after the "
    "commander, after the other mana sources and before combo pieces, threats and the rest, and is "
    "cast for mana that turn only if the mana left pays for it (Darksteel Monolith's once-a-turn "
    "free cast may still take it). One that costs the same or less goes first, and while the mana "
    "cannot pay for the commander every mana source keeps its place. One whose own mana would have "
    "paid for the commander that turn (Skyshroud Claim's Forests, The Great Henge's {G}{G}, Ugin, "
    "Eye of the Storms' {C}{C}{C}) waits all the same (reads low). A credited cost reducer that the "
    "order would otherwise put after threats and draw spells is cast with the mana sources, before "
    "the commander whatever it costs, unless that would spend mana held back; one ranked as a combo "
    "piece, a threat or a draw spell comes after the commander, and The Great Henge, which reduces "
    "only its own cost, waits like any other source. "
    "availableMana is the mana the "
    "pilot could have spent that turn: the turn's pool plus every mana added during the turn (cast "
    "triggers, landfall triggers, sources and lands that came online untapped, the end of the turn's land fetches "
    "included, mana of lands given up or of a Saga leaving after it was tapped). The other per-turn "
    "counts (lands, ramp, threats, pressure) are read after the end-of-turn actions. Not read (the "
    "export stops): a nonland card with no mana cost (suspend), a card that gives up a land as it "
    "acts or enters other than as read above (Mox Diamond, Coral Atoll, Roiling Regrowth), a land that "
    "sacrifices, returns or exiles itself in a trigger other than as read above (City of Traitors), a "
    "land search whose count or filter no rule places (\"up to X\", \"four\", \"that many\" other than "
    "Scapeshift's, a snow land, a qualification after \"card\": \"with "
    "different names\", \"that each have a basic land type\", \"or Planet card\" after anything but \"a "
    "basic land card\"; a list of cards; a "
    "destination other than the battlefield, the hand, or the two split as written; a later "
    "\"instead\") or behind a cost that keeps the permanent (Thawing Glaciers), lasting mana beside an "
    "ability that sacrifices the permanent for more (Crystal Vein), exhaust abilities, a land whose "
    "type or copy is chosen as it enters, a fetch land with its own entry rule, a non-land permanent "
    "that grants or sets land types (Realmwright's chosen type, Blood Moon beside other colours) other "
    "than the named floors below, a grant to every land of anything but \"{T}: Add\" one mana, and "
    "triggered mana other than the landfall mana above and the named floors below. Convention: Exotic "
    "Orchard and Fellwar Stone make the "
    "commander's colours (opponents' lands are not modelled). Named floors (not credited): Treasure "
    "and other mana tokens"
)
# The end of the mana paragraph; goldfish_mana_methodology names a life-gain
# engine's Lotus (LIFE_GAIN_ENGINE) before it only for a deck that has one.
GOLDFISH_MANA_METHODOLOGY_END = (
    "; rituals and other instants and sorceries that add mana; cost reducers and"
    " commander cost reductions; mana from tapping or sacrificing other creatures (Heritage Druid, "
    "Elven Chorus, Cryptolith Rite, Sliver grants to other Slivers, Ashnod's Altar, Phyrexian Tower's"
    " second ability); Crime Novelist's mana when an artifact is sacrificed; untappers (Dramatic "
    "Reversal, Seedborn Muse, Quirion Ranger, Wirewood Symbiote, Wirewood Lodge's untap); mana that "
    "needs the graveyard, the hand or opponents; Three Tree City's chosen type; growth past printed "
    "power (Marwyn, the Nurturer, Vivi Ornitier and Kami of Whispered Hopes are credited at their "
    "printed power); Rubble Rouser; Mutable Explorer's token; Extraplanar Lens (the goldfish casts "
    "it and exiles no land to it, so it adds no mana); Emrakul, the Exigent Doom's untap and hand "
    "ability; Growing Rites of Itlimoc's transformation (cast as its front); Urza's Saga's chapter "
    "III search; \"Nonbasic lands are\" a type in a deck of that type's one colour (Harbinger of the "
    "Seas' Islands in a mono-blue deck), not applied to the goldfish's own lands; \"Lands you control "
    "are every basic land type in addition to their other types\" (Prismatic Omen, Dryad of the "
    "Ilysian Grove), not applied to the goldfish's own lands; an Aura that makes "
    "another permanent a colourless land (Imprisoned in the Moon). Dryad Arbor is a land and never "
    "attacks. Mana for one kind of spell (\"Spend this mana only ...\") pays for a spell of that "
    "kind, and for any other spell or an ability is what its card makes for any. Where the spend order goes by "
    "colours it counts with all that it can be, whatever it pays for, and goes before other mana of as many; but a "
    "card that makes some of its mana for its kind alone goes last of its rank for anything else. Such mana "
    "counts in full in the available mana and in the summed cost of a combo line (reads high), and in what mana held back for an "
    "activation could pay (either way: the activation itself is paid without it)."
)

# card_mana_model verdicts that name a floor in this deck's own words
# ("printed power": a variable amount counted at the card's printed power,
# its growth not credited).
MANA_FLOOR_VERDICTS = MANA_FLOORS + ("trigger floor", "needs another resource", "minus loyalty",
                                     "grant floor", "printed power", "land types set, not applied",
                                     "counter floor", "land types granted, not applied")


# How the goldfish's land drops go (land_ranks): by the one order of lands, or in
# a deck that plays its own turns by that deck's, with its limits there.
GOLDFISH_LAND_ORDER = (
    " Land drops go by the one order of lands of the mana simulations, read on the goldfish's own board: first a "
    "land with mana to make that turn (not one that enters tapped, a land creature, or one that makes none as the "
    "board stands), then the most of the commander's colours that no land out makes, a land before a modal card "
    "with a spell front, the most of the commander's colours, the most kinds of mana ({C} is one, but not "
    "where the land makes a colour only because a land out gives every land one) and the last name. "
    "A fetch land goes by the land it finds: the first by this order, but of lands with mana to make that turn that "
    "bring as many new colours, one that costs no life."
)
GOLDFISH_LAND_DROPS = {
    "titan-convergence": " Land drops go by the order of the deck's mana simulation: first the land with which all the "
                         "lands make the most mana that turn. A known limit: Eye of Ugin makes no mana, so it waits "
                         "for a land with which the lands make more that turn, and on a tie for Mirrorpool, which "
                         "enters tapped (on a tie with Scorched Ruins it goes first), though the {2} it takes off a "
                         "colorless Eldrazi spell can be worth more (reads low; the mana simulation credits no such "
                         "reduction). Of the 5,015 land drops in 10,000 games "
                         "(2026-12-31) at which the hand held it and another land was played, at 583, 40 of them for "
                         "Mirrorpool, playing it would have cast the commander or a colorless Eldrazi spell of the "
                         "hand that was not cast that turn.",
}


def goldfish_land_drops_methodology(context: dict, deck_id: str) -> str:
    """The paragraph on land drops: the order, how the deck's lands of two
    faces are played, and its lands that its mana declaration places as
    colourless."""
    profiles = context["profiles"]
    placed, two_faces = (", ".join(sorted(name for name, profile in profiles.items() if profile.get(key)))
                         for key in ("placedAsColourless", "landFaces"))
    return GOLDFISH_LAND_DROPS.get(deck_id, GOLDFISH_LAND_ORDER) + (
        f" {two_faces}, a land on both faces, goes by the colours of either and enters as the face whose colour no "
        "land out makes; of both or neither, as the one whose colour fewer lands of the hand make; else as its front."
        if two_faces else "") + (
        f" Placed as a land that makes no colour, as in the mana simulation: {placed}." if placed else "")


# What the games read otherwise than a deck's own cards, by hand, where the
# paragraph above does not say it. For the cards that turn a mana into others:
# what the reading moves against a payment found exactly, card by card, where
# that was measured (of those that conversion_paid reads, and of the lands
# kept at {C} alone).
MANA_READINGS = {
    "perpetual-bloom": " Within one payment the rest of a source already in use (a Lotus, Somberwald Sage) goes before "
                       "another source, the {C} of Plaza of Heroes too, though the next spell may need it (reads low).",
    "exponential-growth": " Flooded Grove, Overflowing Basin and Simic Signet, read as above and not off a payment "
                          "found exactly, card by card, move no share of games by turn by more than 0.1 points "
                          "(100,000 games of each, 2026-12-31). Opal Palace and Hall of Oracles, kept at {C} alone, "
                          "read low against such a payment: up to 1.0 points on the commander cast by a turn and 0.7 "
                          "on lethal by turn 8 (a trial of 100,000 games, 2026-12-31).",
    "hidden-legion": " Hatchery Sliver's replicate is not modelled (reads low).",
    "tidal-legion": " Hydro-Channeler's other ability, {1} and its {T} for one mana of any color for the same spells, "
                    "is not read and would pay for nothing more: every cost of the deck is paid with {U}, which the "
                    "first ability makes for no mana.",
    "titan-convergence": " The second {C} of Shrine of the Forsaken Gods, for colorless spells alone, pays for an "
                         "ability too (reads high).",
}

# In how many of its 10,000 published games the order of payment left a spell
# of the hand unpaid, for each deck with mana for one kind of spell
# (one_kind_mana). A measurement of 2027-01-01, not computed here: a counter
# played each deck's published games and, after each payment for a spell from
# a pool with such mana, looked for a spell of the hand that what was left did
# not pay for, that another payment of the same cost would have left payable,
# and that was not cast later that turn. The counter and its output are in
# the owner's private notes.
PAYMENT_ORDER_GAMES = {
    "chain-ignition": 139,
    "creeping-corruption": 289,
    "hidden-legion": 222,
    "perpetual-bloom": 765,
    "stampede-acres": 390,
    "tidal-legion": 219,
    "titan-convergence": 0,
    "verdant-tide": 256,
    "zada-hedron-grinder": 512,
}


def payment_order_methodology(deck_id: str) -> str:
    """What the order of payment costs a deck of PAYMENT_ORDER_GAMES."""
    games = PAYMENT_ORDER_GAMES.get(deck_id)
    if games is None:
        return ""
    return (" A payment follows the spend order and does not look at the rest of the hand, so it can leave unpaid a "
            "spell that another payment of the same cost, legal by the cards' text, would have left payable (low on "
            "what can be cast; which way each figure reads is not known). For payments made while mana for one kind "
            f"of spell was there, and a spell not cast later that turn, that was so in {games or 'none'} of this "
            "deck's 10,000 published games (counted 2027-01-01, over the turns alone, not the mulligan's tests of an "
            "opening hand). The count reads high, since it does not ask whether the goldfish would have cast that "
            "spell, and low, since it changes one payment at a time and misses a gain that needs two; it is not a "
            "number of points on any figure.")


def symbols(atoms: Iterable[frozenset]) -> str:
    """The mana of ``atoms`` as a method text writes it."""
    return "".join(f"{{{colour}}}" for atom in atoms for colour in sorted(atom)) or "no mana"


def goldfish_mana_methodology(context: dict, decklist: list[str], deck_id: str = "") -> str:
    """The mana paragraph of the goldfish methodology: the fleet-wide rules
    (GOLDFISH_MANA_METHODOLOGY), then this deck's own cards in each modelled
    class and the ones whose mana is a named floor, read from its profiles
    and the verdicts card_mana_model left on them. A class the deck has no
    card in is left out."""
    profiles = context["profiles"]
    names = sorted(set(decklist) | {context["commanderName"]})

    def having(test) -> str:
        return ", ".join(name for name in names if test(profiles[name]))

    classes = [
        ("fetch lands, cracked as they are played",
         having(lambda p: p["landCrack"] and not p["landCrack"].get("onEntry"))),
        ("lands sacrificed by their own entering trigger for a land of the library, even with none left",
         having(lambda p: p["landCrack"] and p["landCrack"].get("onEntry"))),
        ("lands never played", having(lambda p: p.get("neverPlayed"))),
        ("mana as each land of ours enters",
         having(lambda p: any(land_type is None for land_type, _ in p.get("manaLandfall", ())))),
        # Koth, the Geomancer (LANDFALL_TYPE_MANA; landfall_mana).
        ("one mana of the colour its text names as each land of ours of the land type its text names "
         "enters, every entry counted as for the mana above (the land's printed land types and a type a land "
         "gives every land, as Urborg's; every basic land type that Dryad of the Ilysian Grove or Prismatic "
         "Omen grants is not applied)",
         having(lambda p: any(land_type is not None for land_type, _ in p.get("manaLandfall", ())))),
        ("land-ramp spells that sacrifice a land as they are cast",
         having(lambda p: (p["landRamp"] or {}).get("givesUp"))),
        ("spells that put no more lands onto the battlefield than they give up, never cast",
         having(lambda p: p.get("landSwap"))),
        ("one-shot mana", having(lambda p: p["manaOnce"])),
        ("untapped with mana left", having(lambda p: p["onceRearm"])),
        ("imprint", having(lambda p: p["imprint"])),
        ("lands that take lands as they enter", having(lambda p: p["landEntryCost"] and not p.get("neverPlayed"))),
        ("land-fetching permanents", having(lambda p: p["landFetch"])),
        ("mana read on the battlefield", having(lambda p: p["manaBoard"])),
        ("all of one activation's mana one colour", having(lambda p: p["manaOneColour"])),
        ("colours granted to every land", having(lambda p: p["landGrant"])),
        ("mana as spells are cast", having(lambda p: p["manaOnCast"])),
        # manaConverts (conversion_paid), by what it asks for; and the lands whose
        # one mana for a mana card_mana_model leaves out.
        ("lands that turn a mana of either of two colours into two of them, read as {C} and, while another "
         "permanent makes a mana of either, as {C} or one mana of either, that other's mana left as it is (low: two "
         "mana of the one colour that the other does not make are not read; high where the mana that pays could also be a "
         "third colour, or is another such card's: it pays, and still counts as a colour that it could not then be; "
         "high where only a one-shot's or a creature's mana pays: it is kept)",
         having(lambda p: p["manaConverts"] and p["manaConverts"].takes != "{1}")),
        ("cards that turn a mana into one of each of two colours, read as one mana of either while another "
         "permanent makes a mana, from the turn they enter, that other's mana left as it is (high: the mana that "
         "pays still counts, so beside one of the two colours both can be that colour, and beside a third that colour "
         "is there too; high where only a one-shot's or a creature's mana pays: it is kept; low: beside that third "
         "they are not one of each)",
         having(lambda p: p["manaConverts"] and p["manaConverts"].takes == "{1}" and p["manaConverts"].taps)),
        ("a mana turned into one of any colour once each turn, with no {T}: one mana of the permanent whose mana has "
         "the fewest colours (for the spell paid for), or one left floating, counts as any of the commander's "
         "colours: once a turn, the mana "
         "it turns is fixed once it is spent, and pays for other such cards in its own colours alone (reads low)",
         having(lambda p: p["manaConverts"] and not p["manaConverts"].taps)),
        ("lands that make {C} alone, their colour for a mana not credited (reads low)", having(
            lambda p: p["isLand"] and any(verdict == "filter" for _, verdict in p["manaVerdicts"])
            and context["commanderColors"] != ["C"])),
        # Jadzia Dax's first-main-phase trigger (mana_trigger "lasting").
        ("mana from a first-main-phase counter trigger, one mana a turn from the turn after it enters "
         "(its growth with the counters is not credited), beside any {T} ability",
         having(lambda p: any(verdict == "counter floor" for _, verdict in p["manaVerdicts"]))),
        # Utopia Sprawl (mana_trigger "enchantedLand").
        ("Auras whose enchanted land makes more mana, read as mana sources: one mana of either commander "
         "colour (not the one colour chosen as it enters) while a land of the type it enchants is out, "
         "which land it enchants and whether that land is tapped not tracked, and not cast while none is out",
         having(lambda p: p["enchantsLandType"])),
        ("mana creatures that tap instead of attacking", having(
            lambda p: (p["manaAtoms"] or any(t[0] != "extra" for t in p["manaBoard"]))
            and p["manaTapsSelf"] and "Creature" in p["typeWords"] and not p["isLand"]
            and not p["vigilance"])),
        ("vigilant mana creatures, which attack and pay (M9)", having(
            lambda p: (p["manaAtoms"] or any(t[0] != "extra" for t in p["manaBoard"]))
            and p["manaTapsSelf"] and "Creature" in p["typeWords"] and not p["isLand"]
            and p["vigilance"])),
    ]
    # A life-gain engine's Lotus maker (LIFE_GAIN_ENGINE): its Lotus, the
    # token its text grants (a grant floor here), is credited there.
    life_gain = context.get("lifeGainEngine")
    one_kind = [f"{name} ({mana.kind}; for anything else {symbols(mana.others)}"
                + (" or a colour of a legendary permanent out" if any(
                    term[0] == "legendColors" for term in profiles[name]["manaBoard"]) else "") + ")"
                for name in names if (mana := profiles[name].get("oneKind"))]
    floors = []
    for name in names:
        verdicts = sorted({verdict for _, verdict in profiles[name]["manaVerdicts"]
                           if verdict in MANA_FLOOR_VERDICTS}
                          - ({"grant floor"} if life_gain and name == life_gain["lotusMaker"] else set()))
        if verdicts:
            floors.append(f"{name} ({', '.join(verdicts)})")
    parts = [f"{label}: {cards}" for label, cards in classes if cards]
    if one_kind:
        parts.append("mana for one kind of spell, as above: " + ", ".join(one_kind))
    if floors:
        parts.append("abilities not credited: " + ", ".join(floors))
    end = GOLDFISH_MANA_METHODOLOGY_END
    if (context.get("spellCostReducers") or {}).get("reducers"):
        end = end.replace("; cost reducers and commander cost reductions;",
                          "; cost reducers and commander cost reductions, except the spell cost reductions below;", 1)
    rest = GOLDFISH_MANA_METHODOLOGY_REST
    # LAND_SACRIFICE_ENGINE part 2 reads the chapter in its deck.
    if "Urza's Saga" in (context.get("landEngine") or {}).get("sagaFinds", {}):
        end = end.replace("Urza's Saga's chapter III search;",
                          "Urza's Saga's chapter III search, except in this deck's land-sacrifice engine (below);", 1)
    if (context.get("landEngine") or {}).get("massSacrifices", {}).get("Genesis Device") is not None:
        rest = rest.replace("are not read (Genesis Device's);",
                            "are not read (Genesis Device's, except in this deck's land-sacrifice engine, below);", 1)
    return (GOLDFISH_MANA_METHODOLOGY + ("deploy-engine Equipment, " if context.get("deployEngine") else "")
            + rest
            + (" (the life-gain engine's Lotus is credited, below)" if life_gain else "")
            + end
            + (" In this deck, " + "; ".join(parts) + "." if parts else "") + payment_order_methodology(deck_id)
            + MANA_READINGS.get(deck_id, ""))


# What the mulligan reads otherwise than the card, or than the deck's mana
# simulation, and no declaration says: each deck's own cards, by hand.
MULLIGAN_READINGS = {
    "exponential-growth": "Opal Palace and Hall of Oracles make {C} alone here, where they can also turn a mana into "
                          "{G} or {U}, for a source or for Flooded Grove's ability (reads low).",
    "eternal-agony": "Beside Urborg, Tomb of Yawgmoth alone Cabal Coffers makes {B} as a Swamp: it is still no source "
                     "there (reads low, as in the mana simulation), though its {B} pays for a rock.",
    "hidden-legion": "Neither this mulligan nor the mana simulation's casts Three Tree Mascot, whose ability turns a "
                     "mana into one of any colour, so a source whose cost requires a colour that the hand's lands and "
                     "its other castable sources do not make, or make too little of, is one that it cannot cast "
                     "(reads low: Plains, Plains, the Mascot and Priest of Titania). Manaweft Sliver is read for its "
                     "own mana alone here, and the mana simulation's mulligan counts no other source that is a Sliver "
                     "creature. Neither decides whether a hand is kept, only which card a paid mulligan bottoms.",
    "hoard-and-bleed": "The Mycosynth Gardens makes {C} alone here, where the card and the mana simulation can also "
                       "turn a mana into one of any colour: no source of the deck costs a coloured mana, so no hand "
                       "reads otherwise for it.",
    "tidal-legion": "Hydro-Channeler's mana, for instants and sorceries alone, pays for any source here (reads high), "
                    "unlike in the games.",
    "titan-convergence": "Beside Eye of Ugin and one other land Scorched Ruins makes four mana on turn 3, and is "
                         "still no source (reads low, as in the mana simulation). Eldrazi Temple's second {C}, for "
                         "colorless Eldrazi alone, pays for any source here (reads high), unlike in the games, and "
                         "for none in the mana simulation (low beside its games). Ugin's Labyrinth makes {C}{C} "
                         "here only where the hand has a card it can exile, and Urza's Workshop one {C} for each "
                         "Urza's land only with three artifacts out, as the cards do; the mana simulation asks for "
                         "neither (it reads high). The "
                         "card the Labyrinth exiles here can be Ugin, Eye of the Storms, who is then no source "
                         "(reads low where the mana is enough without the exile). Both play the hand's lands, and "
                         "rank the one that a paid mulligan bottoms, in one order: first the land with which all the "
                         "lands make the most mana that turn, each land read as above. A known limit here, in "
                         "the games too: choosing the two lands Scorched Ruins takes, the goldfish counts the "
                         "further mana of an Urza's land or Shrine of the Forsaken Gods also while the land makes "
                         "one, so it can give up Ugin's Labyrinth or Eldrazi Temple and keep that land (reads low; "
                         "28 of the 1,677 times it played the Ruins in 10,000 games gave up more mana than needed), "
                         "and by that choice either can cast Ugin where the other cannot. "
                         "Which spell a paid mulligan of fewer than five lands bottoms is by an order of its own here "
                         "(above); the mana simulation bottoms the dearest that is no source the hand can cast, or "
                         "with none the dearest source. These are the differences that a sweep of 200,000 hands on "
                         "2026-12-31 found, not a proof that there is no other.",
    "verdant-tide": "Nykthos, Shrine to Nyx makes {C} alone before the deck has the devotion, as the card does, and "
                    "{G} in the mana simulation (reads low beside it).",
}


def goldfish_mulligan_methodology(context: dict, deck_id: str) -> str:
    """The mulligan paragraph of the goldfish methodology: the rule with its
    numbers (mana_engine_lib), then this deck's own cards: what its mana
    declaration takes out and where the goldfish reads a hand otherwise than
    its mana simulation does (goldfish_castable_sources)."""
    profiles, declared = context["profiles"], context["manaDeclaration"]
    lands, sources = context["mulliganLands"], context["mulliganSources"]
    own = [MULLIGAN_READINGS[deck_id]] if deck_id in MULLIGAN_READINGS else []
    no_sources = lands - context["mulliganSourceLands"]
    if declared is not None:
        def named(text, names):
            if names:
                own.append(text.format(", ".join(sorted(names))))
        there = declared.counted_sources & profiles.keys()
        takes = {name: profiles[name]["landEntryCost"] for name in lands if profiles[name]["landEntryCost"]}
        for card, profile in sorted(context["mulliganProfiles"].items()):
            if (mana := profile.get("oneKind")) and sources - mana.spells:
                own.append(f"{card} makes {symbols(mana.others)} for a source that is not a {mana.kind} card, as in "
                           "the mana simulation.")
        named("Never counted: {}.", [f"{name} ({reason})" for name, reason in declared.never_counted.items()
                                     if name in profiles])
        named("No land for the mulligan, though the goldfish plays it: {}.",
              [name for name, profile in profiles.items() if profile["isLand"] and not profile["neverPlayed"]
               and name not in context["handOnlyPieces"] and name not in lands])
        no_mana = {name for name in no_sources if not declared.lands[name].makes}
        named("A land that is no source, as in the mana simulation, since it makes no mana: {}.", no_mana)
        # Where another land is no source either, two others are not always two sources without this one.
        named("A land that is no source, as in the mana simulation, since beside one other land it makes no mana of "
              "its own, " + ("though its mana pays for a source once two others are there" if no_mana else
                             "and two others are two sources without it") + ": {}.", no_sources - no_mana)
        named("Makes no mana as the only land, since it returns itself, where the mana simulation counts its mana (the "
              "mana simulation reads high): {}.",
              [name for name, cost in takes.items() if cost["toHand"]])
        named("A source here alone, since the mana simulation does not count it as one: {}.", sources - there)
        named("Counts here only with a card in the hand that it can exile, where the mana simulation asks for none "
              "(the mana simulation reads high): {}.",
              [name for name in sources if profiles[name]["imprint"] and profiles[name]["imprint"]["atoms"] is None])
        named("A source in the mana simulation alone, since it only adds to the mana of others: {}.",
              there - sources)
        reducers = context["spellCostReducers"]["reducers"]
        named("Costs less by its own ability, read off the sources already cast alone, no other creature (reads "
              "low): {}.", [name for name in sources if reducers.get(name, {}).get("self")])
        named("Costs less from the first, by the commander's reduction from the command zone, as in the mana "
              "simulation: {}.", [name for name in sources for entry in reducers.values()
                                  if entry.get("commandZone") and spell_matches_reducer(entry, profiles[name])])
    return (
        " Mulligan (owner decisions 2026-12-27 and 2026-12-29): a first or "
        f"second hand of seven is kept with {mana_engine_lib.LEAST_SOURCES} mana sources or more that it can cast, "
        f"{mana_engine_lib.LEAST_LANDS} or more of them a land, and with {mana_engine_lib.MOST_LANDS} lands at most; "
        "the third is kept whatever it holds. The sources are the lands the goldfish plays ("
        "each counts" + ("" if not no_sources else ", but for the one named below" if len(no_sources) == 1
                         else ", but for those named below")
        + ", whether or not it makes mana beside the rest of the hand, as in the mana simulation; a modal card with a "
        "spell front and a land back is one, and never counts toward the most lands) and, where the hand can cast "
        "them with no card drawn, the permanents it casts that make mana of their own, one-shot mana included, or "
        "fetch a land. Each is judged alone, on the line of play best for it: a land a turn, as the goldfish plays "
        "them, with any land a fetch land can find and either face of a Pathway, then any of the sources the "
        "turn's mana pays for, in any order. A credited cost reduction counts where it is the spell's own or its card "
        "is in the command zone or is a source already cast. Not seen, each reading low: a card drawn, a land that a "
        "card in the hand would find, the commander out, and a reducer or a creature out that is no source."
        + (" In this deck: " + " ".join(own) if own else ""))


PING_FINISHER_WORDS = {
    "commanderPower": "the commander's power after its own cast's triggers, to each opponent",
    "fiveXUpToX": "5X to each opponent at X 3 or more, else 5X to each of X targets, 5X·X/3 toward E",
}


def reducer_spell_words(entry: dict) -> str:
    """The spells a SPELL_COST_REDUCERS entry reduces, in words: "a white
    spell", "a Dwarf creature spell", "another Dragon spell", "a colourless
    spell with mana value 7 or more"."""
    spells = entry.get("spells")
    adjective = ("colourless" if spells in ("colourless", "colourless7")
                 else spells if spells in SPELL_COST_REDUCER_COLOURS else None)
    noun = {"creature": "creature spell", "artifact": "artifact spell", "noncreature": "noncreature spell",
            "nonartifact": "nonartifact spell", "instantSorcery": "instant and sorcery spell"}.get(spells, "spell")
    words = " ".join(word for word in (adjective, entry.get("creatureType"), noun) if word)
    if spells == "colourless7":
        words += " with mana value 7 or more"
    if spells == "x":
        words = "spell with {X}"
    if entry.get("firstEachTurn"):
        return f"the first {words} each turn"
    if entry.get("other"):
        return f"another {words}"
    return f"{'an' if words[0].lower() in 'aeiou' else 'a'} {words}"


NUMBER_WORDS = {1: "one", 2: "two", 3: "three", 4: "four"}


def reducer_own_words(name: str, entry: dict, token_power: int | None, life_gain_names=frozenset(),
                      every=(), convoke_tokens: dict | None = None) -> str | None:
    """The credited words of a step 2 entry that reduces only itself or is
    a free cast (None for any other entry): Metalwork Colossus, The Great
    Henge (with the deck's token power, None when no token engine records
    one, and what of its other text is credited: its mana through the
    goldfish mana table, its life only where the deck's life-gain engine
    names it, ``life_gain_names``; its card and counter on a creature's
    entry nowhere), Darksteel Monolith; and of a step 3 entry: affinity
    (``every``: the deck's allCreatureTypes cards), improvise and convoke
    (the tokens it taps: the deck's convokeTokens, else none, the reason
    read off ``token_power``)."""
    amount = entry["amount"]
    if amount == "affinity":
        counted = {"Forest": "Forest among the lands",
                   "Sliver": "Sliver on the battlefield: a changeling is one"
                             + (f", and so is every creature while {' and '.join(every)} is out" if every else ""),
                   "creatures": "creature on the battlefield"}[entry["count"]]
        spells = ("each instant and sorcery spell" if entry.get("spells") == "instantSorcery"
                  else reducer_spell_words(entry))
        where = ("on itself" if "spells" not in entry
                 else f"while it is on the battlefield, on {spells}" if not entry.get("self")
                 else f"on itself, and, while it is on the battlefield, on {spells}")
        return (f"{where}, 1 less per {counted}"
                + ("" if entry["count"] == "Forest" else "; creature tokens are not counted"))
    if amount == "improvise":
        return (f"on each {reducer_spell_words(entry).split(' ', 1)[1]}: each untapped artifact that has no mana of "
                "its own and could not attack this turn pays {1}, tapped for that spell")
    if amount == "convoke":
        return ("convoke: each untapped creature that could not attack this turn and whose mana is not in the pool "
                "pays {1} or one mana of its colour, tapped for that spell; "
                + (f"the tokens made this turn too, each a {{{convoke_tokens['colour']}}} creature"
                   if convoke_tokens is not None else
                   "creature cards only: the goldfish records no tokens in this deck, a floor" if token_power is None
                   else "creature cards only: the deck's token engine taps its tokens, a floor"))
    if amount == "noncreatureArtifactMV":
        return "on itself, less the total mana value of the noncreature artifacts on the battlefield"
    if amount == "greatestPower":
        return ("on itself, less the greatest power among the creatures on the battlefield: printed power (a `*` "
                "power reads as 0) plus the X a creature was cast with; counters, Equipment and anthems are not read"
                + (", nor are creature tokens" if token_power is None else
                   f"; creature tokens are read at the power the deck's token engine gives them ({token_power})")
                + ". Of its other text, its {G}{G} is credited as mana, and its +1/+1 counter and card when a "
                  "nontoken creature enters are credited by its entering trigger (above)"
                + ("; its 2 life is credited by the life-gain engine when its mana pays for a spell"
                   if name in life_gain_names else "; its 2 life is not credited"))
    if amount == "free":
        return ("once each turn, a colourless spell cast from the hand for {0}: once nothing else in the hand can "
                "be paid that turn, the dearest one left, unpayable or blocked by the mana held back for a combo "
                "line or a paid activation; never an X spell, whose X would be 0, nor one the reductions already "
                "make free")
    return None


# The floors of the Henge's entering trigger (the Henge plan, "Stated as
# floors, not built"): each a kind of card, named in a deck's method text
# with, as examples, at most CREATURE_ENTRY_EXAMPLES of the deck's cards of
# its tuple, in the tuple's order (creature_entry_methodology). The tuples
# hold examples from the Henge's decks, not every such card.
CREATURE_ENTRY_FLOORS = (
    ("cards that double, add, remove or react to +1/+1 counters do not see its counter",
     ("Hardened Scales", "Kalonian Hydra", "Simic Ascendancy", "Walking Ballista", "Exemplar of Light",
      "Mikey & Leo, Chaos & Order", "Scurry Oak", "Doubling Season", "Kami of Whispered Hopes",
      "Zegana, Utopian Speaker")),
    ("cards and checks that read power do not see its counter",
     ("Kami of Whispered Hopes", "Overwhelming Stampede", "Lifeblood Hydra", "Kutzil, Malamet Exemplar",
      "Ghalta and Mavren", "Tifa, Martial Artist", "Marwyn, the Nurturer", "Tyvar, the Pummeler")),
    ("the draw other cards make when another creature enters or is cast is not credited, owner decision 1, "
     "though a card's own draw as it enters is",
     ("Garruk's Uprising", "Guardian Project", "Vaultborn Tyrant", "Champions of the Perfect",
      "Glimpse of Nature", "Leaf-Crowned Visionary", "Enduring Innocence")),
)
CREATURE_ENTRY_EXAMPLES = 3


def creature_entry_methodology(cards: set, hatch: bool) -> str:
    """The Great Henge's paragraph of the goldfish methodology
    (CREATURE_ENTRY_TRIGGERS), for a deck whose ``cards`` (the decklist and
    the commander) hold it, else "": the rule, the hatch sentences where the
    deck has a hatch engine (``hatch``: a drawn card waits; each hatch's
    trigger resolves before the next hatch, a limit that reads low), Elesh
    Norn's doubling where the deck runs her, the hand-size clause (it reads
    high), and the floors, each with a few of the deck's own cards as
    examples (CREATURE_ENTRY_FLOORS)."""
    if "The Great Henge" not in cards:
        return ""
    text = (" The Great Henge's entering trigger (owner decisions of 2026-12-02): while it is on the battlefield, "
            "each creature card that enters under your control (cast from the hand or the command zone"
            + (", or put onto the battlefield by a hatch" if hatch else "")
            + ") draws a card, while one is left in the library, and adds 1 to that creature's combat value, its "
              "+1/+1 counter. A creature that entered before the Henge gets nothing; creature tokens are counts and "
              "never trigger it; what is a creature is read on the battlefield (a god below its devotion is none). "
              "A card drawn off a creature that was cast can be cast later that turn"
            + ("; one drawn off a hatch is not cast until the next turn, though the combo check sees it" if hatch
               else "")
            + ".")
    if ENTRY_TRIGGER_DOUBLER in cards:
        text += (f" {ENTRY_TRIGGER_DOUBLER} doubles it: two counters and two draws, her own entry included.")
    if hatch:
        text += (" A stated limit that reads low: each hatch's trigger resolves before the next hatch, though with "
                 "an instant-speed sacrifice outlet a pilot could sacrifice the next Egg in response and hatch "
                 "first; creatures the Henge draws are then no longer found by later hatches and can stay in the "
                 "hand, so combat reads low in the long tail.")
    text += " The simulator does not discard down to seven, so no draw is lost to hand size: this reads high."
    floors = []
    for reason, group in CREATURE_ENTRY_FLOORS:
        examples = [card for card in group if card in cards][:CREATURE_ENTRY_EXAMPLES]
        if examples:
            # Semicolons: a name can hold "and" or a comma (Ghalta and Mavren).
            floors.append(f"{reason} (for example {'; '.join(sorted(examples))})")
    return text + (" Floors: " + "; ".join(floors) + "." if floors else "")


def card_names_text(cards: list[str]) -> str:
    """Card names in a sentence: "A", "A and B", "A, B and C"."""
    return cards[0] if len(cards) == 1 else ", ".join(cards[:-1]) + " and " + cards[-1]


def card_list_text(cards) -> str:
    """A list of cards as the Credited sentence gives them: card_names_text,
    or, for three or more with a comma in a name (Longshot, Rebel Bowman),
    one by one in name order, joined by semicolons."""
    cards = list(cards)
    if len(cards) >= 3 and any("," in card for card in cards):
        return "; ".join(sorted(cards))
    return card_names_text(cards)


def spell_cost_reducer_methodology(config: dict | None, early=(), token_power: int | None = None,
                                   life_gain_names=frozenset()) -> str:
    """The SPELL_COST_REDUCERS sentence of the goldfish methodology, for a
    deck with an entry only ("" otherwise): the rule, the cards credited
    (grouped by amount, spells and source), changelings and Maskwood Nexus,
    the cards cast with the mana sources, before the commander (``early``:
    the context's earlyMoved), the cards not modeled and the combo-gate
    floor. Step 2's entries in their own words (reducer_own_words;
    ``token_power``: the power the deck's token engine gives its creature
    tokens, None without one; ``life_gain_names``: the cards whose life
    the deck's life-gain engine credits on a tap) and the first-each-turn
    rule."""
    if config is None:
        return ""
    if not config["reducers"]:
        head = " Spell cost reductions (owner decisions of 2026-12-01 and 2026-12-02): "
        if not config["notModeled"]:
            return head + "no card in this deck changes what a spell costs."
        return (head + "no card in this deck is credited. Not modeled: "
                + "; ".join(f"{card_list_text(cards)} ({reason})" for reason, cards in config["notModeled"]) + ".")
    text = (" Spell cost reductions modeled (owner decision 2026-12-01): a reducer on the battlefield (a land "
            "too) or, where named, in the command zone takes its amount off each spell its filter matches, "
            "wherever the goldfish pays for a spell it casts from the hand or the command zone (the commander's "
            "cast, the X rule's X and the finishers included): a generic amount off the generic part, a "
            "coloured amount off that colour's pips, never below zero; reducers stack; {C} and hybrid pips stay, "
            "and abilities and free casts are not reduced.")
    groups: dict = {}
    own: dict = {}
    for name, entry in config["reducers"].items():
        amount = entry["amount"]
        words = reducer_own_words(name, entry, token_power, life_gain_names, config.get("allCreatureTypes", ()),
                                  config.get("convokeTokens"))
        if words is not None:
            own.setdefault(words, []).append(name)
            continue
        if amount == "perCounter":
            amount_text = "1 less per +1/+1 counter on it,"
            suffix = (f"; that spell puts {NUMBER_WORDS.get(entry['countersOnFirst'], entry['countersOnFirst'])} "
                      "+1/+1 counters on it, the only counters counted")
        else:
            amount_text = (f"{amount} less" if not isinstance(amount, dict) else
                           "".join(f"{{{colour}}}" * amount.get(colour, 0) for colour in "WUBRG") + " less")
            suffix = ", from the command zone or the battlefield" if entry.get("commandZone") else ""
            suffix += ", coloured mana only" if isinstance(amount, dict) else ""
        groups.setdefault((amount_text, reducer_spell_words(entry), suffix), []).append(name)
    if groups:
        # The amount in brackets: a card name with a comma (Longshot, Rebel
        # Bowman) would otherwise read as two cards; a group of three or more
        # in which a name has a comma is given card by card.
        parts = []
        for key, cards in groups.items():
            cards = sorted(cards)
            if len(cards) >= 3 and any("," in card for card in cards):
                parts += [(key, [card]) for card in cards]
            else:
                parts.append((key, cards))
        credited = [f"{card_names_text(cards)} "
                    f"({amount_text} {'each ' if len(cards) > 1 else ''}on {words}{suffix})"
                    for (amount_text, words, suffix), cards in sorted(parts, key=lambda part: (part[0], part[1]))]
    else:
        credited = []
    # Cards with the same own words (convoke spells) are named together, but
    # three or more with a comma in a name one by one, as above.
    own_parts = []
    for words, cards in own.items():
        cards = sorted(cards)
        own_parts += ([(card, words) for card in cards] if len(cards) >= 3 and any("," in card for card in cards)
                      else [(card_names_text(cards), words)])
    credited += [f"{cards} ({words})" for cards, words in sorted(own_parts)]
    text += " Credited: " + "; ".join(credited) + "."
    if any(entry["amount"] in ("convoke", "improvise") for entry in config["reducers"].values()):
        text += (" Convoke and improvise (owner decisions 3 and 6) are read when the goldfish pays for the spell, "
                 "before combat: a creature that could not attack is one the simulator's combat test leaves out at "
                 "that point (it entered this turn and no haste source the simulator models gives it haste; printed "
                 "haste is read only where the deck's haste table lists the card), the commander included; a "
                 "permanent whose {T} the goldfish uses for something else (a token maker, an outlet, a land fetch, "
                 "the hatch commander's Egg, a combo-line member) is never tapped. "
                 "What they tap is not mana: the goldfish first takes off the spell's cost what the tapped "
                 "permanents pay (each {1}, or with convoke one mana of the creature's colour; where a creature of "
                 "two colours could pay either, the first choice the pool can complete), then the pool pays the "
                 "rest, so the mana held back for combo lines and paid activations is checked against the pool "
                 "alone; it is never in the available-mana figure, and the permanent stays tapped for the rest of "
                 "the turn.")
        amounts = {entry["amount"] for entry in config["reducers"].values()}
        if {"convoke", "improvise"} <= amounts:
            text += (" A spell with convoke cast while an improvise card is out taps creatures only, never also "
                     "artifacts (a floor).")
    if any(entry.get("firstEachTurn") for entry in config["reducers"].values()):
        text += (" A first-each-turn reduction goes to the first spell of its kind cast that turn; any spell of "
                 "that kind cast that turn uses the turn's first, the reducer's own cast and the commander's "
                 "included.")
    if any("creatureType" in entry for entry in config["reducers"].values()):
        every = config.get("allCreatureTypes", ())
        text += (" A changeling is every creature type"
                 + (f", and while {' and '.join(every)} is on the battlefield every creature spell is too."
                    if every else "."))
    if early:
        cards = sorted(early)
        one = len(cards) == 1
        text += (f" Reducers are setup (owner decision 2026-12-02): the credited {'card' if one else 'cards'} "
                 "the cast order would otherwise put after threats and draw spells ("
                 + card_list_text(cards)
                 + f") {'is' if one else 'are'} cast with the mana sources, by mana value (after a mana source "
                 "of the same mana value), before the commander, even on a turn whose mana pays for only one of "
                 f"the two, except when paying for {'it' if one else 'one'} would spend mana the goldfish holds "
                 "back for a combo line or a paid activation: then it waits and the commander is cast.")
    if config["notModeled"]:
        text += " Not modeled: " + "; ".join(f"{card_list_text(cards)} ({reason})"
                                              for reason, cards in config["notModeled"]) + "."
    text += (" Floor: combo lines and the mana kept back for them are priced at printed costs, so they read high "
             "where a reducer is out.")
    return text


def land_engine_methodology(config: dict, commander_name: str) -> str:
    """The LAND_SACRIFICE_ENGINE paragraph of the goldfish methodology: rules
    1 to 6 and the optional parts in plain words from the deck's entry, then
    what it credits, does not credit and does not model, as the table lists
    them."""
    target = config["stationTarget"]
    per_land = config["drainPerLand"]
    ability = config["commanderAbility"]

    def costs(entries: dict) -> str:
        return "; ".join(f"{name} {cost}" for name, cost in sorted(entries.items()) if cost is not None)

    bodies = "; ".join(f"{name} ({'warp ' + entry['warp'] if 'warp' in entry else 'its mana cost'})"
                       for name, entry in sorted(config["stationBodies"].items()))
    drops = "; ".join(f"{count} more while {name} is on the battlefield"
                      for name, count in sorted(config["landDrops"].items()))
    sagas = "".join(f" {saga}'s last chapter puts onto the battlefield the first of {card_list_text(cards)} the "
                    "library holds, as the chapter resolves and before the Saga is sacrificed."
                    for saga, cards in sorted(config["sagaFinds"].items()))
    tutors = "; ".join(
        f"{name} ({'onto the battlefield' if entry['to'] == 'battlefield' else 'into the hand'}: "
        + ("any piece" if entry["finds"] == "any" else card_list_text(entry["finds"]))
        + (", with a creature of ours on the battlefield sacrificed that is neither "
           f"{commander_name} nor a piece of the line" if entry.get("sacrificesCreature") else "") + ")"
        for name, entry in sorted(config["tutors"].items()))
    tutor_text = (
        f" A tutor in the hand supplies one piece of a line still in the library (a milled piece is not there), "
        f"each tutor once, so two tutors can supply two pieces: {tutors}. It costs its mana cost, {{X}} paid at "
        "the piece's mana value; a piece put onto the battlefield then costs its activation (a mass return "
        "whose return is its entering counts there), one put into the hand its mana cost and its activation. "
        "Costs are paid in the line's order: the outlet, the mass sacrifice and the tutors that find them "
        "from the pool before any land is sacrificed; then the mass return (or the tutor that puts it onto "
        "the battlefield), its activation after it. The tutors' other effects are not read: the check assumes "
        "the card Gamble finds is not the one discarded at random (reads high), and Summoner's Pact's upkeep "
        "cost is not paid (the line wins that turn)." if config["tutors"] else "")
    return_spells = card_list_text(sorted(config["massReturns"]))
    placing_tutors = card_list_text(sorted(name for name, entry in config["tutors"].items()
                                           if entry["to"] == "battlefield"))
    activations = costs(config["massReturns"])
    mills = ([f"{name} mills {count} as it enters" for name, count in sorted(config["entryMills"].items())]
             + [f"{name} mills {count} for each land of ours that enters"
                for name, count in sorted(config["landfallMills"].items())])
    credited = "; ".join(f"{name}: {ability}" for name, ability, _ in config["credited"])
    not_credited = " ".join(f"Not credited ({reason}): " + "; ".join(ability for _, ability, _ in group) + "."
                            for reason, group in config["notCredited"])
    # The drain-multiplier rule (owner-approved 2026-12-10), for the kinds the
    # key holds (check_land_sacrifice_engine: one card of each at most).
    kinds = config.get("drainMultipliers") or {}
    doubler = next((name for name, entry in kinds.items() if entry["kind"] == "lifeLoss"), None)
    trigger = next((name for name, entry in kinds.items() if entry["kind"] == "extraTrigger"), None)
    outlet = config["manaOutlet"]
    outlet_mana = f"{outlet}' mana" if outlet and outlet.endswith("s") else f"{outlet}'s mana"
    doubled = f"({2 * per_land} a land, not {per_land})"
    readiness = ([f"{trigger} if it could be activated now (its cost added to the line's; none of its own mana "
                  "pays it)"] if trigger else []) + (
        [f"{doubler} in the hand, cast in the line before any land is sacrificed (its mana cost added to the "
         "line's)"] if doubler else [])
    multipliers = "" if not kinds else (
        " Drain multipliers (owner-approved 2026-12-10): the line totals above are the unmultiplied values; a "
        "multiplier multiplies the drain per land in them and in the drain."
        + (f" {doubler} doubles each drain on our turn while it is on the battlefield, tapped or not {doubled}."
           if doubler else "")
        + (f" {trigger} ({kinds[trigger]['cost']}, {{T}}) is activated at the end of our main phase, after the "
           "engine's actions and the ordinary casts, from the mana left, once "
           f"{commander_name} has {target} or more counters, when {trigger} is untapped and has been on the "
           "battlefield since the turn began; from then on it stays tapped for the game (it neither stations, "
           "attacks nor counts in the combat value), and each land sacrificed triggers the drain once more "
           f"{doubled}. Station taps it like any creature when the creatures tapped before it fall short of "
           f"{target} counters, and it then cannot be activated that turn." if trigger else "")
        + (f" With both, {4 * per_land} a land." if doubler and trigger else "")
        + " The readiness check counts the multiplier in effect" + ("," if len(readiness) > 1 else " and")
        + f" {' and '.join(readiness)}, each combination tried; these costs are paid from the pool"
        + (f", never by {outlet_mana}" if outlet else "")
        + ". A multiplier card the line counts is not the creature a tutor sacrifices. No tutor supplies a "
        "multiplier card (reads low).")
    sacrificing = sorted(name for name, entry in config["tutors"].items() if entry.get("sacrificesCreature"))
    reads_low = [] if not kinds else (
        ["a land sacrificed in our main phase before "
         + " or ".join([f"{trigger}'s activation"] * bool(trigger) + [f"{doubler}'s cast"] * bool(doubler))
         + " that turn (a fetch land played at the turn's land drop or an extra one, "
         f"{commander_name}'s ability) drains unmultiplied by it"]
        + [f"a haste source such as Need for Speed could let {trigger} be activated the turn it is "
           "cast"] * bool(trigger)
        + [f"a multiplier card sacrificed to {card_list_text(sacrificing)} after the line's first wave of "
           "sacrifices is not credited for that wave"] * bool(sacrificing)
        + [f"{doubler} also doubles the life lost to combat damage and other life loss on our turn, which the "
           "lethal proxy does not count"] * bool(doubler))
    # The multiplier items join the first "reads low" group (a group of its
    # own when there is none); every group keeps its place and its items.
    groups = list(config["notModelled"])
    if reads_low:
        first = next((index for index, (reason, _) in enumerate(groups) if reason == "reads low"), None)
        if first is None:
            groups.append(("reads low", tuple(reads_low)))
        else:
            groups[first] = ("reads low", tuple(groups[first][1]) + tuple(reads_low))
    not_modelled = " ".join(f"Not modelled ({reason}): " + "; ".join(items) + "." for reason, items in groups)
    return (
        " Land-sacrifice engine (owner-approved plan of 2026-12-09, rules 1 to 6 and optional parts 1 to 6): in "
        "this deck Combo lethal "
        f"is true from the first turn on which, at a check, {commander_name} is on the battlefield with "
        f"{target} or more charge counters and a line is ready: its pieces in reach, their costs paid "
        "together from the mana not yet spent (each once, colours respected), and its total reaching "
        f"{GOLDFISH_LETHAL_DAMAGE_PROXY} minus the drain. L is our lands on the battlefield, tapped or not; g "
        "our land cards in the graveyard; F the land cards in the library, at most L. Line A, a free outlet "
        f"and a mass return: {2 * per_land}L + {per_land}g. Line B, a mass sacrifice and a free outlet or the "
        f"other mass sacrifice: {per_land}L + {per_land}F. Line A+B, an outlet, a mass sacrifice and a mass "
        f"return, in that order: {2 * per_land}L + {2 * per_land}F + {per_land}g ({per_land} for each land the "
        "line sacrifices). "
        f"Outlets: {card_list_text(config['outlets'])}; mass returns: "
        f"{card_list_text(sorted(config['massReturns']))}; mass sacrifices: "
        f"{card_list_text(sorted(config['massSacrifices']))}. A piece on the battlefield costs its "
        f"activation (an outlet nothing; {costs(dict(config['massReturns'], **config['massSacrifices']))}; "
        "any other return or mass sacrifice on the battlefield does not count), and from the hand its mana "
        "cost and "
        f"that activation. {config['manaOutlet']} as the outlet: each land sacrificed to it before the line's "
        "last spell gives one mana toward that spell, of a colour that land makes (a land that makes no mana "
        "gives none). The line's last spell is the last spell cast in the line's order (an activation is not a "
        f"spell): a mass return cast from the hand, also after a tutor put it there ({return_spells}); the "
        f"tutor that puts the mass return onto the battlefield ({placing_tutors}), {{X}} at the return's mana "
        "value; none when the mass return is already on the battlefield. The lands: in line A those on the "
        "battlefield, in line A+B those the mass sacrifice fetched (land cards that make mana first, one that "
        "makes {G} first). The pool pays the rest: the outlet, the mass sacrifice and the tutors that find "
        f"them, a tutor that puts a card into the hand, and every activation ({activations}). The mana model "
        "above does not credit that mana anywhere else."
        f"{tutor_text} The check plays nothing: the cards a return in "
        "the line would mill, the basic a Genesis Device cast in the line would fetch and the landfall mana of "
        "the lands it returns are not counted. It runs in our main phase, "
        "after the land drop, after each of the engine's actions and before each ordinary cast, on the "
        "mana not yet spent; it holds no mana back and keeps nothing for a later turn, and once true it "
        "stays true. The engine's actions, repeated until none applies, come after the land drop and after "
        f"each ordinary cast: station, which taps our untapped creature cards with printed power 1 or more "
        f"(a * power is 0), the highest first, then by name, until {target} counters (a creature that entered "
        "this turn "
        f"can be tapped; a tapped creature does not attack; {commander_name} never attacks); then, still "
        f"under {target}, one station body the pool pays, tapped for station at once: the cheapest that "
        f"reaches {target} (of two at one cost, the one with more power), else the one with the most power, "
        "ties going by name; "
        f"then, while a land drop is left (one a turn, and {drops}, from the moment it is there), the land "
        "the land choice picks from the hand, played as the turn's land drop is (its landfall mana and mills "
        f"included); then {commander_name}'s ability ({ability['cost']}, {{T}}, sacrifice a land: draw "
        f"{ability['draws']} cards, and one more land drop), once a turn with {ability['counters']} or more "
        f"counters, when the pool pays {ability['cost']}, no land drop is left and the hand holds a land the "
        "land choice would play once the land is sacrificed: the land of ours that makes the least mana goes "
        "(tapped or not; its unused mana floats), the cards are drawn and that land is played. "
        f"The station bodies, never cast otherwise: {bodies}; a warp body leaves at the end step"
        + (", one with cumulative upkeep at our next upkeep" if any(
            entry["leaves"] == "upkeep" for entry in config["stationBodies"].values()) else "")
        + f".{sagas} Each land of ours sacrificed (a fetch land "
        "cracked, a land's own entering trigger, Lotus Field's, Harrow's cost, Urza's Saga after its last "
        f"chapter, {commander_name}'s ability) joins g if it is a land card (its front face a land)"
        + (f"; {'; '.join(mills)}: the cards leave the library and the land cards among them join g." if mills
           else ".")
        + " Each land sacrificed while "
        f"{commander_name} has {target} or more counters adds {config['drainPerLand']} to the drain, which is "
        f"life loss, not damage: the lethal proxy does not count it.{multipliers} Never cast: "
        f"{card_list_text(config['held'])}; a paid mulligan bottoms them first, as held interaction, except "
        f"the kill cards{' and the tutors' if config['tutors'] else ''}, {card_list_text(config['mulliganKeep'])}, "
        f"bottomed last of the spells as a combo line's pieces are. Credited: {credited}. {not_credited} "
        f"{not_modelled}"
    )


def ping_engine_methodology(config: dict, context: dict, decklist: list[str]) -> str:
    """The COMMANDER_PING_ENGINE paragraph of the goldfish methodology,
    rules A-G in plain words from the deck's config, and what it leaves
    out: the config's exclusions and notModeled, and the deck's cards the
    goldfish never casts from the hand (goldfish_never_casts), whose casts
    would trigger the engine."""
    commander_name = context["commanderName"]

    def names(cards) -> str:
        return ", ".join(sorted(cards))

    ping = config["commanderPing"]
    colours = " and/or ".join("{" + colour + "}" for colour in config["manaColours"])
    doublers = [f"one for each {name} on the battlefield when the source is a {' or '.join(sorted(types))}"
                for name, types in sorted(config["typeDoublers"].items())]
    doublers += [f"one for {name} attached to the commander (its equip, {cost['generic']} generic, paid once, "
                 "the first time both are out and the turn's mana pays it keeping the holds)"
                 for name, cost in sorted(config["equipDoublers"].items())]
    doublers += [f"for an instant or sorcery one for each {name} on the battlefield"
                 for name in sorted(config["instantSorceryDoublers"])]
    text = (
        " Commander ping engine modeled (decisions A to J of 2026-11-27); every rule "
        f"is a floor. Mana: once per own turn {commander_name} adds mana equal to its power, counted "
        f"as its +1/+1 counters (no until-end-of-turn pumps), in any combination of {colours}, from "
        "the turn it is cast; the goldfish activates it when the cast loop finds nothing more it can "
        "pay for, so the spells cast before it that turn have grown it, and the mana floats until "
        "spent (this replaces the printed-power reading the mana model above gives it). Triggers: "
        "each noncreature spell the cast loop casts while the commander is on the "
        "battlefield, those cast after it on its cast turn included, "
        + (f"and {names(context['topTutors'])} cast at the end of an opponent's turn (above), "
           if context["topTutors"] else "")
        + "triggers it once"
        + "".join(f", plus {part}" for part in doublers)
        + f"; each trigger puts a +1/+1 counter on it and deals {ping} damage to each opponent.")
    for name, value in sorted(config["damageAdders"].items()):
        text += (f" While {name} is on the battlefield a red source's damage to an opponent is that "
                 f"much plus {value}.")
    for name, value in sorted(config["damageFloors"].items()):
        text += (f" While {name} is on the battlefield a red source's damage to an opponent is at "
                 f"least {value}.")
    if config["damageAdders"] and config["damageFloors"]:
        text += (" With both, the damaged opponent orders the replacements and takes the less: the "
                 "larger of the damage plus the addition and the floor.")
    if config["pingers"]:
        text += " Other pingers, with the same doublers but no Equipment: " + "; ".join(
            f"{name} {entry['damage']} to each opponent per "
            + ("noncreature spell" if entry["spells"] == "noncreature" else "instant or sorcery")
            + (f" ({', '.join(sorted(entry['types']))})" if entry["types"] else "")
            for name, entry in sorted(config["pingers"].items())) + "."
    text += (
        " Damage: damage to each opponent counts once toward cumulative damage, the damage one "
        "opponent takes, as combat damage and The Great Goblin's damage to one opponent do, so the "
        "lethal proxy keeps the fleet's scale; damage to one target counts in full. tableKill (per "
        "turn and in speed) is the share of games whose E, the average damage per opponent from pings "
        "and burn (damage to each opponent once, damage to one target one third, combat damage not at "
        "all; kept exactly, in thirds of a point), has reached 40 by that turn.")
    drawers = []
    if config["attachedDrawNames"]:
        drawers.append(f"{names(config['attachedDrawNames'])} "
                       f"{'is' if len(config['attachedDrawNames']) == 1 else 'are'} cast only while the "
                       "commander is on the battlefield and counted attached to it")
    if config["pairedDrawNames"]:
        drawers.append(f"{names(config['pairedDrawNames'])} "
                       f"{'is' if len(config['pairedDrawNames']) == 1 else 'are'} paired with it while both "
                       "are out")
    if drawers:
        text += (f" Draws: {', and '.join(drawers)}; each draws {config['drawsPerTrigger']} cards (one per "
                 f"opponent) per commander trigger, not while the library holds {config['drawStopLibrary']} "
                 "cards or fewer.")
    for scope, words in (("instantSorcery", "instant or sorcery"), ("noncreature", "noncreature spell")):
        plain = [name for name, entry in config["spellDrawers"].items()
                 if entry["spells"] == scope and not entry["noCardTriggers"]]
        if plain:
            text += (f" {names(plain)} draw{'s' if len(plain) == 1 else ''} one card per {words} cast, with "
                     "the doublers.")
        for name, entry in sorted(config["spellDrawers"].items()):
            if entry["spells"] == scope and entry["noCardTriggers"]:
                text += (f" {name} draws one card per {words} cast, with the doublers; its first "
                         f"{entry['noCardTriggers']} triggers in a game keep no card (the card drawn is counted as "
                         "the one discarded; which card a pilot would discard is not modeled)"
                         + (f", and {config['drawPingName']}'s damage still counts them"
                            if config["drawPingName"] else "") + ".")
    if config["drawPingName"]:
        text += (f" {config['drawPingName']} deals 1 damage to one target per card these rules draw "
                 "while it is on the battlefield (not per card drawn otherwise).")
    text += " Cards drawn join the hand and can be cast that turn."
    if config["finishers"]:
        text += (" Finishers, tried before every other castable spell and cast only on a turn where "
                 "their damage, with their own cast's triggers (their draws and the pings on those draws "
                 "included), brings E to 40, never once E has reached 40, paid without keeping mana back "
                 "for a combo line or a held activation, else left in the hand while the next spell is "
                 "tried (X by the X rule): "
                 + "; ".join(
                     f"{name} ({PING_FINISHER_WORDS[kind]}"
                     + ("; only while the commander is on the battlefield"
                        if name in config["finishersNeedCommander"] else "") + ")"
                     for name, kind in sorted(config["finishers"].items())) + ".")
    if config["copyNames"]:
        text += (f" Copies: {names(config['copyNames'])}, cast only while the commander is on the "
                 "battlefield, enters as a copy of it: another commander for the mana and the triggers, "
                 f"with its own counters ({config['copyStartCounters']} to start), no Equipment and no "
                 "draws from the Auras.")
    profiles = context["profiles"]
    tried = sorted({name for name in decklist if ping_finisher_tried(name, profiles[name], context)})
    if tried:
        text += (f" {', '.join(tried)}, a combo-line piece kept in the hand, "
                 f"{'is' if len(tried) == 1 else 'are'} cast only as a finisher.")
    never = sorted({name for name in decklist
                    if not profiles[name]["isLand"]
                    and "Creature" not in type_words(profiles[name]["typeLine"].split(" // ")[0])
                    and goldfish_never_casts(name, profiles[name], context) and name not in context["topTutors"]
                    and not ping_finisher_tried(name, profiles[name], context)})
    if never:
        text += (" Floor: the noncreature cards the goldfish never casts from the hand (held back as "
                 "interaction, and in a deck with a combo line the reserved tutor and recursion cards"
                 + (f", but for {names(context['topTutors'])}," if context["topTutors"] else "")
                 + " and the line pieces kept in the hand; cards played as lands are left out) trigger nothing: "
                 + ", ".join(never) + ".")
    excluded = "; ".join(f"{', '.join(cards)} ({reason})" for reason, cards in config["excluded"])
    if excluded:
        text += f" Not credited: {excluded}."
    if config["notModeled"]:
        text += f" Not modeled: {'; '.join(config['notModeled'])}."
    return text


def cast_substitutes_text(names: tuple, profiles: dict) -> str:
    """The method text's sentence on the deck's tutor and recursion cards
    that held_for_combo_checks does not hold (``castSubstitutes``: cast like
    any other card), with which way the reading errs, and on Ugin, Eye of the
    Storms in the deck that casts him; "" when the deck has no such tutor or
    recursion card."""
    if not names:
        return ""
    return (f"In this deck: {'; '.join(names)}. Their own searches and returns are not performed (reads low)"
            + ("; a creature among them attacks, as any creature does, for its mana value (at least 1, at most 8), "
               "plus 1 for Flying, Trample, Menace, Double strike or First strike in its text (reads high where "
               "that is above its printed power)"
               if any(profiles[name]["combat"] for name in names) else "")
            + ("; Ugin, Eye of the Storms makes his {C}{C}{C} and draws his card on the turn he is cast, though only "
               "one of his loyalty abilities can be activated each turn (reads high)"
               if "Ugin, Eye of the Storms" in profiles else "")
            + ". ")


def top_tutors_text(top_tutors: dict[str, frozenset]) -> str:
    """The method text's sentences on the deck's tutors that the goldfish
    casts at the end of the last opponent's turn (``topTutors``,
    top_tutor_choice); "" in a deck with none."""
    if not top_tutors:
        return ""
    return ("Cast at the end of the last opponent's turn, for the next draw (owner-approved 2027-01-01): "
            + "; ".join(f"{tutor}, which can find {', '.join(sorted(cards))}"
                        for tutor, cards in sorted(top_tutors.items()))
            + ". It is cast when the card it finds completes a line: with that card in the hand, every piece is on "
            "the battlefield, in the hand or supplied by another card of the hand, a piece that must wait a turn and "
            "a commander not cast yet counted, whether or not the next turn's mana pays for the line. A combo line "
            "comes before a table line. Between combo lines it takes the card that leaves the least mana to pay; "
            "between table lines a combo line's piece first, then the least mana, the card's own cost counted; a tie "
            "goes by name. It is not cast once a combo line is complete or was ready on an earlier turn, nor for a "
            "table line once one is complete or was assembled, nor while Necropotence or Theater of Horrors is on "
            "the battlefield (the draw would not take the card). One tutor is cast a turn. "
            "Only mana our turn left pays: of the permanents "
            "left untapped and unused, what each makes by tapping itself, with no one-shot mana and no mana for "
            "another kind of spell. The cast's triggers are those of a cast from the hand, but for mana, which is "
            "lost; then the tutor, a card in the graveyard from its cast on, chooses again, and when nothing "
            "completes a line any more, or one is complete by then, it is spent and the library stays as it is. "
            "Reads low: that tutor spent for nothing, where a pilot would take a good card; no mana held back for "
            "it on our own turn; no cast in our upkeep, none for a land or for a card that completes no line, none "
            "for a cheaper combo line once one is complete, and none only to put the tutor into the graveyard, where "
            "a pilot might want it for Underworld Breach's escape; no mana of Utopia Sprawl or of what Seedborn Muse "
            "or Drumbellower would untap on that turn; and where The Great Henge or Forbidden Orchard pays through "
            "Wooded Bastion, neither the Henge's life nor the life off the Orchard's Spirit. Reads high: no opponent "
            "makes us shuffle, discard or mill, the mana is never kept for a counterspell instead, and the library "
            "is not shuffled, so cards known to be at its bottom stay there. ")


def no_credit_exception_text(deck_data: dict) -> str:
    """The method text's sentence on Overlord of the Balemurk in a deck that
    tags it recursion_mode 'none' (owner decision 2026-12-23), against the
    rule stated just before it; "" in any other deck."""
    if not any(entry["name"] == "Overlord of the Balemurk" and entry.get("recursion_mode") == "none"
               for entry in deck_data["decklist"]):
        return ""
    return ("One exception in this deck, by the owner's decision of 2026-12-23: Overlord of the Balemurk, whose "
            "return cannot take an Avatar card, is a no-credit card. Credited, it would be held in the hand here "
            "(Entomb and Buried Alive give it a route to the lines' creature pieces), while in play the deck casts "
            "it early for its mill; the goldfish casts it at its full cost and performs neither the mill nor the "
            "return (reads low). ")


def compute_goldfish_section(decklist: list[str], deck_data: dict, metadata: dict,
                             commander_name: str, commander_colors: list[str],
                             deck_id: str = "", made_up: bool = False) -> tuple[dict, dict]:
    """Compute solitaire goldfish metrics + tutor-aware combo assembly for a deck
    (``made_up``: build_goldfish_context).

    Returns ``(goldfish_section, combo_assembly)``; the assembly curves are
    derived from the same Monte-Carlo run (DEC-363), not a separate closed form.
    """
    context = build_goldfish_context(decklist, deck_data, metadata, commander_name,
                                     commander_colors, deck_id, made_up)
    meaningful_threshold = max(
        GOLDFISH_MEANINGFUL_PRESSURE_FLOOR,
        int(round(compute_avg_cmc(decklist, metadata) * 2)),
    )
    import multiprocessing
    # Fixed chunk count (independent of CPU count) keeps the seeded run identical
    # across machines: GOLDFISH_CHUNKS deterministic chunks, each with its own seed.
    base, remainder = divmod(GOLDFISH_GAMES, GOLDFISH_CHUNKS)
    chunk_sizes = [base + (1 if i < remainder else 0) for i in range(GOLDFISH_CHUNKS)]
    chunk_args = [
        (decklist, context, games, meaningful_threshold, GOLDFISH_SEED + i)
        for i, games in enumerate(chunk_sizes) if games > 0
    ]
    n_workers = min(GOLDFISH_CHUNKS, os.cpu_count() or 4)
    with multiprocessing.Pool(n_workers) as pool:
        chunk_results = pool.map(_run_goldfish_chunk, chunk_args)
    stats = merge_goldfish_stats(chunk_results)

    by_turn = {}
    commander_curve = {}
    threat_curve = {}
    meaningful_curve = {}
    lethal_curve = {}
    combo_curve = {}
    # COMMANDER_PING_ENGINE: the share of games whose E (damage dealt to each
    # opponent) has reached 40 by each turn.
    ping_engine = context.get("pingEngine")
    table_curve = {}
    # LAND_SACRIFICE_ENGINE: the deck's comboLethal is its readiness (rule
    # 5); the stock sentences that say otherwise are qualified for it alone.
    land_engine = context.get("landEngine")

    for turn in range(1, NUM_TURNS + 1):
        commander_curve[str(turn)] = pct(stats["commander_cast"][turn], GOLDFISH_GAMES)
        threat_curve[str(turn)] = pct(stats["first_threat"][turn], GOLDFISH_GAMES)
        meaningful_curve[str(turn)] = pct(stats["meaningful_board"][turn], GOLDFISH_GAMES)
        lethal_curve[str(turn)] = pct(stats["lethal_proxy"][turn], GOLDFISH_GAMES)
        combo_curve[str(turn)] = pct(stats["combo_lethal"][turn], GOLDFISH_GAMES)
        by_turn[str(turn)] = {
            "lands": mana_stats(stats["lands"][turn]),
            "rampPermanents": mana_stats(stats["ramp"][turn]),
            "threats": mana_stats(stats["threats"][turn]),
            "availableMana": mana_stats(stats["available_mana"][turn]),
            "pressureScore": mana_stats(stats["pressure"][turn]),
            "combatPressure": mana_stats(stats["combat"][turn]),
            "cumulativeDamageProxy": mana_stats(stats["cumulative_damage"][turn]),
            "commanderCast": commander_curve[str(turn)],
            "firstThreat": threat_curve[str(turn)],
            "meaningfulBoard": meaningful_curve[str(turn)],
            "lethalProxy": lethal_curve[str(turn)],
            "comboLethal": combo_curve[str(turn)],
        }
        if ping_engine is not None:
            table_curve[str(turn)] = pct(stats["table_kill"][turn], GOLDFISH_GAMES)
            by_turn[str(turn)]["tableKill"] = table_curve[str(turn)]

    combo_lines = context.get("comboLines", [])
    combo_assembly = combo_assembly_from_goldfish(
        context.get("assemblyLines", []), stats["combo_assembled"])
    # The deck's X spells the cast loop casts under the X rule (X_SPELL_MIN_X):
    # every X card it can cast from hand (a line piece with {X} is reserved,
    # decision C, unless it is a ping-engine finisher still tried as one,
    # ping_finisher_tried). They decide the X wording of the methodology below.
    x_spells = sorted(
        name for name, profile in context["profiles"].items()
        if profile["manaCost"]["X"] and (not goldfish_never_casts(name, profile, context)
                                         or ping_finisher_tried(name, profile, context)))
    x_creature_score = ", MV + X for an X creature cast with X paid" if x_spells else ""
    # The deploy engine (COMMANDER_DEPLOY_ENGINE, DEC-405) is named in the
    # methodology only for a deck that has one; its own note follows below.
    deploy = bool(context.get("deployEngine"))
    # So is the life-gain engine (LIFE_GAIN_ENGINE), whose +1/+1 counters add
    # to combat values.
    life_gain = context.get("lifeGainEngine")
    # And the cards CREATURE_ENTRY_TRIGGERS credits that the deck runs (The
    # Great Henge), whose counters add to combat values too; their paragraph
    # (creature_entry_methodology) comes after these sentences, as the
    # life-gain engine's does.
    entry_cards = sorted(set(CREATURE_ENTRY_TRIGGERS) & (set(decklist) | {commander_name}))
    counter_putters = (["the life-gain engine"] if life_gain else []) + entry_cards
    counter_score = (f", plus one per +1/+1 counter {' or '.join(counter_putters)} puts (below)"
                     if counter_putters else "")
    counters_credited = (["the life-gain engine's counters"] if life_gain else []) \
        + [f"{card}'s counter" for card in entry_cards]
    section = {
        "numGames": GOLDFISH_GAMES,
        "byTurn": by_turn,
        "comboLines": [
            {"pieces": line["pieces"]} for line in combo_lines
        ],
        "speed": {
            "commanderCast": {
                "byTurn": commander_curve,
                "medianTurn": median_turn_from_cumulative(commander_curve),
            },
            "firstThreat": {
                "byTurn": threat_curve,
                "medianTurn": median_turn_from_cumulative(threat_curve),
            },
            "meaningfulBoard": {
                "byTurn": meaningful_curve,
                "medianTurn": median_turn_from_cumulative(meaningful_curve),
            },
            "lethalProxy": {
                "byTurn": lethal_curve,
                "medianTurn": median_turn_from_cumulative(lethal_curve),
            },
            "comboLethal": {
                "byTurn": combo_curve,
                "medianTurn": median_turn_from_cumulative(combo_curve),
            },
        },
        "methodology": (
            f"{GOLDFISH_GAMES:,}-game solitaire heuristic. Every turn draws a card, turn 1 "
            "included: the simulation models a four-player free-for-all Commander game, in which "
            "no player skips the draw step of their first turn (CR 103.8c). Sequencing: land "
            "drop, mana sources by printed mana value, lowest first (one that costs more than the "
            "commander waits for it, below), commander on affordability, combo/assembly pieces, biggest affordable threat, then "
            "other proactive spells. "
            "Mana is spent once per turn: the turn's pool is built after the land drop and each "
            "cast removes the sources it paid with, so the whole turn's casts (plus the combo and "
            "engine-activation gates, which are checked against what is left) never exceed the "
            "available mana (DEC-937). Sources that come online untapped mid-turn join the pool. "
            "Cast priority holds mana for the line instead of emptying the pool into filler "
            "(DEC-944). The commander, mana sources and the castable cards named by the deck's "
            "combo gate or KEY_COMBOS assembly slots (not a card named only in a list of a combo "
            "line's pieces or in a slot flagged noPriority) are cast freely — a mana source adds mana, this "
            "turn or later, and a piece cast advances a line rather than spending it. Every other cast "
            "is filler, and filler is skipped when the pool it would leave behind no longer pays "
            "for (a) a combo or assembly line that was reachable this turn before the cast, or "
            "(b) the deck's configured paid activations: one commander Egg activation while the "
            "hatch engine is online (DEC-938) and one Aggravated Assault combat while the "
            "enchantment is out with an attacker (DEC-940). The gate outranks the activations: "
            "an Egg activation, a Skullclamp equip or an extra combat is itself skipped when "
            "paying for it would lose a reachable gate. A hold the pool cannot afford at all is "
            "dropped rather than left blocking development. One activation of each kind is held, "
            "not an open-ended budget. Decks with no combo win condition, no KEY_COMBOS entry and "
            "no configured engine have no holds and sequence exactly as before. "
            f"Meaningful board = pressure score >= {meaningful_threshold} or 2+ threats. "
            f"Lethal proxy = cumulative combat-pressure proxy >= {GOLDFISH_LETHAL_DAMAGE_PROXY}; "
            "combat pressure uses mana-value-based creature scoring ("
            # The life-gain engine's own sentence states the floor of 1
            # (mana_value_combat); the fleet-wide one is left as it stands.
            + ("max(1, min(8, MV))" if life_gain else "min(8, MV)") + " plus one for a "
            "listed combat keyword" + x_creature_score + counter_score + ") so the curve stays comparable "
            "across the fleet — printed "
            "power/toughness is in the card metadata since DEC-940 but is deliberately not used "
            "for the damage sum, only for the combat modifiers' power gates. "
            + ("In this deck the commander ping engine also adds its noncombat damage to the "
               "cumulative total (below), so the lethal proxy is not combat-only. "
               if ping_engine is not None else "")
            + ("In this deck Combo lethal is the land-sacrifice engine's readiness (below), not the check "
               "this sentence describes; the deck has no kind:'combo' entry. " if land_engine is not None else "")
            + "Combo lethal = at least one winConditions[] entry tagged kind:'combo' has all pieces "
            "present (hand, battlefield, supplied by a substitute, or cast from the graveyard where the "
            "line's own Underworld Breach allows it, below) and the combined mana cost "
            "payable. A substitute is a tutor or recursion card in hand (decklist[] role tutor or "
            "recursion), read by its tags (combo-check step 1, owner-approved 2026-11-24): the card "
            "types, subtypes, colours and mana value it may find or return, read on the piece's front "
            "face and printed mana value, and where it puts the card. Into the hand (a tutor; Final "
            "Parting's hand half), back to the hand or castable from the graveyard (a recursion "
            "card): the card and the piece are paid. Onto the battlefield (a tutor or a recursion "
            "card): the card is paid, not the piece, and it never supplies a piece the line's minX "
            "lists or its start piece. Beseech the Mirror, bargained, casts a piece of mana value 4 "
            "or less that the line's minX does not list free, sacrificing an artifact or "
            "enchantment; otherwise the piece goes to the hand. A "
            "card with {X} in its cost pays X = the piece's mana value. A card with a separate search "
            "or return cost (tutor_cost, recursion_cost) pays its cast and that cost if its front face "
            "is a permanent, that cost alone otherwise (cycling, transmute). Each extra cost (a "
            "creature, a green creature or an artifact sacrificed, a creature card discarded, the "
            "bargain object) takes its own object: never the commander, a piece of the line, a card "
            "the assignment uses or a permanent whose mana comes from sacrificing it (Lotus Petal); "
            "a land or a token is never sacrificed or bargained, but a land creature card in hand "
            "(Dryad Arbor) can be discarded. A Theros god is a creature to sacrifice only once its "
            "devotion (the colours and number its text names, counted as for Nykthos over the mana "
            "costs of the non-land permanents as the check starts, its own included; a Room counts "
            "only its first door, the door the goldfish casts, as it never unlocks the other, which "
            "reads too little) is met: a cast that would add devotion that turn is not counted "
            "(reads too little), nor a sacrifice that would remove it (reads too much; no deck "
            "holds two gods whose creature status depends on devotion); below "
            "it, it is still the bargain object as an enchantment and, in the hand, a creature card "
            "to discard. Each tutor or recursion card supplies one piece; a permanent "
            "piece cast from the hand may also supply one other piece with its own ability (Sun "
            "Titan returning Kaya's Ghostform), paying only that ability's cost. Every assignment of "
            "the missing pieces to different cards is tried. "
            "Where a missing piece is decides what can supply it (owner-approved 2026-12-22), read off "
            "the game as it stands: a tutor supplies one from the library; a recursion card one from the "
            "graveyard, or one from the library together with an instant or sorcery tutor in the same "
            "hand that puts it into the graveyard (Entomb, Buried Alive), both cards paid and used for "
            "that one piece; nothing supplies a piece in exile or one on the battlefield as a land. "
            "Victimize, which needs two creature cards in the graveyard, pairs with Buried Alive only, "
            "while the library holds a second creature card. A combo line that names Underworld Breach "
            "(chain-ignition's, the only one today) also takes a piece of its own from the graveyard, at "
            "that card's mana cost, while the graveyard holds three other cards, no piece of the line "
            "among them, for each such piece (owner-approved 2026-12-22: Breach's escape cost); the "
            "Breach may be in the hand or supplied by a tutor, and one Breach serves each of those "
            "pieces. The graveyard is counted as the deck's cards in no other zone. "
            "A card in none of the zones the goldfish tracks (library, hand, battlefield, command zone, "
            "an imprint's exile) is read as in the graveyard. Reads low: only the spells and one-shot "
            "permanents the goldfish itself uses up, the permanents it sacrifices to fetch a land "
            "(Sakura-Tribe Elder, Wayfarer's Bauble) and the lands it sacrifices get there; other "
            "deaths, and the discards and mills of the cards it plays, are not performed "
            "(gathering-shadow's tempt discards and scorched-orbit's mills are, in decks with no combo "
            "line); Buried Alive counts one card of three; Entomb with Victimize is not counted; Goblin "
            "Engineer's search is not performed; zada-hedron-grinder's Underworld Breach counts only for "
            "a piece that reached the graveyard, which none does today; Finale of Devastation's "
            "graveyard search is not read; where Underworld Breach's own line casts a piece from the "
            "graveyard, the three other cards for each such piece must be there before the line starts, "
            "though in play Brain Freeze, cast first on yourself, mills three a copy, and a tutor that "
            "finds Breach, in the graveyard once it is cast, is not counted as one of them. Reads high: "
            "Victimize for a piece already in the graveyard with no second creature card there; "
            "Victimize's second creature card in the library, which another card used in the same check "
            "(a tutor alone, or one paired with a recursion card) may take too; the escape of "
            "zada-hedron-grinder's Underworld Breach, whose three exiled cards are not charged; "
            "Underworld Breach's own line, whose later loops' escapes are not charged and whose count of "
            "the graveyard includes a spell that exiled itself (slightly); a card that goes to exile and "
            "is read as in the graveyard: a spell that exiles itself as it resolves (such as Spirit "
            "Water Revival), and scorched-orbit's warp cards at the end step (no combo line names one "
            "today). Reads either way: a ping engine's draw-and-discard trigger, which puts the card it "
            "drew into the graveyard, not the one a pilot would discard (chain-ignition's Anthropological "
            "Mission, the only one today). "
            "Not modelled as supplies, by the owner's decision of 2026-12-22: tutor and recursion "
            "abilities of permanents on the battlefield and of lands, equip costs other than a line's "
            "listed haste Equipment, and discard, mill and death, beyond what the goldfish itself does, "
            "as ways to fill the graveyard. Agadeem's Awakening, Pinnacle Monk and Bala Ged Recovery are "
            "played as lands; while in the hand they supply as spells. "
            "Supplying nothing: a card that puts the found card on top of the library (an instant is cast for the "
            "next draw instead, on an opponent's turn, where a line needs a card it can find), a card that puts "
            "it into the graveyard with no recursion card in the hand to return it, an ability that "
            "cannot act the turn the card is cast (tutor_timing / "
            "recursion_timing 'later'), a land in hand, a card that returns only itself or acts only "
            "after a permanent dies, and a no-credit card (tutor_mode or recursion_mode 'none': a "
            "restriction the tags cannot state, where crediting it would mostly be wrong; "
            "chain-ignition's Underworld Breach is one, except for its own line's pieces, above). Other "
            "restrictions the tags cannot state are credited, the gap a known limit: a condition not "
            "tested (Unfinished Business, Gamble, Underworld Breach as a recursion card), several cards counted "
            "as one (Agadeem's Awakening, Victimize). "
            + no_credit_exception_text(deck_data)
            + "Not counted: life paid, cards a recursion "
            "card exiles from the graveyard (the three other cards of a line's own Underworld Breach are "
            "checked, above), a random discard, "
            "equip (but a combo line's listed haste Equipment, winConditions[].readyHaste, pays its "
            "equip), improvise; a card that finds or returns several counts one, and a piece put onto "
            "the battlefield does not then supply another piece with its own ability. A split card "
            "is read by its first half's type. In a cost, a two-colour hybrid symbol is one mana that "
            "either of its colours pays, and a Phyrexian symbol is paid with 2 life (no mana; life is "
            "not tracked); devotion counts both. A generic hybrid, colourless hybrid, hybrid Phyrexian "
            "or snow symbol stops the export. "
            "Held back as interaction (owner-approved 2026-11-23): a card whose primary role in "
            "this deck is removal-spot, removal-board, counterspell or protection and that is an "
            "instant or sorcery (no permanent type on its type line) is never cast from the hand, "
            "as the goldfish has no opponents' cards or spells to answer; its secondary role, guide "
            "categories and text are not read, and the commander is never held. A permanent with "
            "one of those roles (a creature, an Aura, an Adventure creature) is cast like any other "
            "card; a modal card with a spell front and a land back is played as that land unless it "
            "is a line piece kept in the hand (below; a Pathway, a land on both faces, enters as "
            "either), and a transforming card is cast as its front (verdant-tide's Growing Rites of "
            "Itlimoc). A paid mulligan bottoms from a seven with fewer than five lands "
            "the spells that are in neither of the next two groups first (a held card or a land the goldfish never "
            "plays before the others, then the dearest; a mana source that the hand cannot cast is one of the "
            "others), "
            "then the mana sources the hand can cast (as the paragraph that begins \"Mulligan\" counts them) that "
            "are not in the third group, the dearest first, then the spells it keeps (the combo checks' cards"
            + (" and a deploy engine's configured Equipment" if deploy else "")
            + ", listed where this text says \"The spells a paid mulligan keeps\"), the dearest first, a "
            "held card or a source among them too, castable or not, then lands; from five or "
            "more, a land first. "
            "A reserved tutor or recursion card with no reachable route to a piece (below: Reanimate "
            "where nothing puts a piece into the graveyard, a tutor to the top of the library that can find no card "
            "a line needs) and whose "
            "place in that order no other rule sets (a piece of a line, such as Goblin Recruiter in "
            "zada-hedron-grinder, is kept; Bala Ged Recovery is ranked as a land; a card held back as "
            "interaction goes first) is ranked among the spells not kept by its mana value, though the "
            "goldfish never casts it, so a card it could cast may go to the bottom instead (reads low). "
            "An imprint "
            "exiles first, if it can, a held card or an alternative a combo line or a table slot keeps "
            "in the hand and no line names plainly, ranked together (the most colours, then the highest "
            "mana value, then the name latest in the alphabet, first), ahead of the castable cards; never a "
            "kept card or another "
            "reserved card. "
            "Known limits: a creature is credited by mana value, by what the general parsers read in "
            "its text (a draw as it enters: exponential-growth's Zegana, Utopian Speaker; its mana) "
            "and by what an engine table credits (The Great Goblin's damage per amass, Vodalian "
            "Hexcatcher's anthem); not credited: a removal ability as it enters, Orcish Bowmasters' "
            "ping and amass; a permanent whose text damages or "
            "destroys creatures is cast and nothing is applied to the pilot's own board "
            "(hoard-and-bleed's Spiteful Banditry, cast under the X rule, deals no damage; "
            "verdant-tide's Whiptongue Hydra destroys nothing), nor a mandatory target or a "
            "symmetric sacrifice; an Aura is cast without checking that something can be "
            "enchanted (creeping-corruption's Corrupted Conscience, as before); ordinary paid equips "
            "are not modeled: an Equipment cast from the hand stays unattached and counts by its "
            "pressure score, "
            "or, if it is also a creature, as any creature does, by its mana value, except where "
            "a table models an attachment: broodfire-hatchery's "
            "Thornbite Staff attaches to the commander when she enters after it, and its "
            "Skullclamp's {1} equip on a 0/1 Egg (the commander's or Palani's Hatcher's) draws two, "
            "while Nesting Dragon's 0/2 Dragon Egg survives the -1 and draws nothing"
            + ("; the commander's free deploy attaches the Equipment it puts out (below)" if deploy else "")
            + "; +1/+1 counter growth is not modeled"
            + (f" beyond {' and '.join(counters_credited)} (below)" if counters_credited else "")
            + (" (except the commander's own counters under the commander ping engine, below)"
               if ping_engine is not None else "")
            + ", so a counter doubler adds no damage of its own; a protection spell with a proactive "
            "use (a pump, a draw) is held; gathering-shadow's Foray of Orcs is in the amass table "
            "but held as a removal sorcery, so its amass never counts. "
            "In a deck with a combo win condition or a KEY_COMBOS line, the combo-line and assembly "
            "pieces whose front face is not a permanent, that have {X} in their cost (owner-approved "
            "2026-11-23) or that a line casts during the combo (its castFromHand pieces, owner-approved "
            "2026-11-25; Goblin Recruiter, a tutor, in zada-hedron-grinder) are reserved from "
            "filler casting from the hand, and so is a tutor or recursion "
            "card (owner-approved 2026-12-22) with a reachable route to a piece of one of the deck's "
            "lines (a tutor that can find one in the library; a recursion card that can return one that "
            "a to-graveyard tutor in the deck can put into the graveyard for it, and that tutor; a "
            "recursion card that can return a one-shot permanent the goldfish uses up, such as Lotus "
            "Petal), whose front face is not a permanent, or that would be wasted cast ahead of "
            "its use (an Aura that enchants a card in a graveyard, Animate Dead; a card that sacrifices "
            "itself at the end step, Underworld Breach); a tutor or recursion card that none of these "
            "rules reserves is a permanent with no reachable route to a piece, and is cast like any other "
            "card. "
            + cast_substitutes_text(context["castSubstitutes"], context["profiles"])
            + "In a deck with neither, "
            "no tutor or recursion card is reserved, and the other rules still apply (a held instant or "
            "sorcery stays "
            "held; a modal card with a spell front and a land back is still played as its land). "
            + ("In this deck the land-sacrifice engine holds its own cards instead (below). "
               if land_engine is not None else "")
            + "Those line pieces kept in the hand are also never played as a land, counted as a land "
            "by the mulligan, " + ("deployed free " if deploy else "") + "or cast from a cascade. "
            "A reserved tutor or recursion card is "
            + ("neither cast from the hand nor deployed free" if deploy else "not cast from the hand")
            + " on our turn (it is left in the hand), but one "
            "played as a land (a land, or a modal card with "
            "a land back) is played and counted as a land, and a cascade can free-cast any other "
            "that is a permanent. "
            + top_tutors_text(context["topTutors"])
            + "A commander with {X} named in a combo line's pieces is "
            "cast from the command zone at X = 0; one named only in a KEY_COMBOS slot waits for a "
            "positive X under the X rule (no commander in the fleet has {X}). "
            "The spells a paid mulligan keeps, bottoming them last of "
            "the spells, after the other mana sources the hand can cast, are the line "
            "pieces (not a card named only in a list of a combo line's pieces "
            "or in a slot flagged noPriority), the tutor and recursion cards with a reachable route "
            "(above) to one of the deck's line pieces from the hand"
            + (", the tutor cast at the end of an opponent's turn (above)" if context["topTutors"] else "")
            + (", and a deploy engine's configured Equipment" if deploy else "")
            + ((", and the land-sacrifice engine's kill cards" + (" and tutors" if land_engine["tutors"] else "")
                + " (below)") if land_engine is not None else "")
            + ". Other limitations: "
            "lines that do not win with the pieces they list still count, no opponent interaction, "
            "no multi-turn assembly tracking"
            + (" but for the tutor cast for the next draw (above)" if context["topTutors"] else "")
            + ", no stack-trigger ordering."
        ) + goldfish_mana_methodology(context, decklist, deck_id) + goldfish_land_drops_methodology(context, deck_id)
        + goldfish_mulligan_methodology(context, deck_id),
    }
    if ping_engine is not None:
        section["speed"]["tableKill"] = {
            "byTurn": table_curve,
            "medianTurn": median_turn_from_cumulative(table_curve),
        }
    if any(line["startPiece"] for line in combo_lines):
        section["methodology"] += (
            " A combo line's start piece (winConditions[].startPiece, the piece its loop "
            "starts by casting) is free only if it was the last of the line's pieces to "
            "enter this turn; if it has been on the battlefield since an earlier turn its "
            "cost is paid again; if it entered this turn before a partner, or could only "
            "be put onto the battlefield, the line is not ready that turn."
        )
    priced_x = ordered_unique([f"{piece} at X = {x}" for line in combo_lines for piece, x in line["minX"].items()])
    if priced_x:
        section["methodology"] += (
            " A combo line's X piece (winConditions[].minX, owner-approved 2026-11-19) is "
            "priced at the X of the cheapest direct cast with which the line's listed pieces "
            "work: " + ", ".join(priced_x) + " (each {X} in its cost is X mana). It is "
            "supplied from the hand, by a tutor that puts it into the hand (a bargain tutor by "
            "its paid route to the hand) or by a card that returns it to the hand or lets it be "
            "cast from the graveyard, cast at that X; a card that puts it onto the battlefield "
            "and a bargained free cast do not supply it. Known limit: an X piece "
            "already on the battlefield counts whatever X it entered with."
        )
    # The combo-line corrections' fields (owner decision 27, 2026-11-25), each
    # stated where one of the deck's lines uses it (extract_combo_lines).
    ready_pieces = ordered_unique([piece for line in combo_lines for piece in line["readyPieces"]])
    if ready_pieces:
        section["methodology"] += (
            " A combo line's ready pieces (winConditions[].readyPieces, owner-approved 2026-11-25: "
            + ", ".join(ready_pieces) + ", the pieces its loop taps or attacks with) count only once "
            "they have been on the battlefield since the turn began (whether they are untapped is not "
            "checked). One that entered this turn, is cast from the hand or is supplied by a tutor or "
            "recursion card counts only with one of the line's haste sources "
            "(winConditions[].readyHaste), chosen with the rest of the line's cost so that the cheapest "
            "payable one counts: a static grant on the battlefield, free; an Equipment on the "
            "battlefield, at its equip cost, or an instant in the hand, at its cost, each for one piece. "
            "A source the line relies on is never sacrificed or bargained for it. Known limits: a grant "
            "a creature gets only as it enters after the grant (riot, a trigger) is read as static, an "
            "over-read when the piece entered first; an equip is charged without checking that it can "
            "be activated (at sorcery speed, on a creature that can be targeted); a listed haste "
            "instant counts only while it is still in the hand, and the goldfish, which does not hold "
            "it for the line, may already have cast it, an under-read."
        )
    cast_pieces = ordered_unique([piece for line in combo_lines for piece in line["castFromHand"]])
    if cast_pieces:
        section["methodology"] += (
            " A combo line's cast pieces (winConditions[].castFromHand, owner-approved 2026-11-25: "
            + ", ".join(cast_pieces) + ") count only when cast during the combo: from the hand, or "
            "supplied by a tutor that puts one into the hand or a card that returns one to the hand "
            "or lets it be cast from the graveyard; one on the battlefield does not count, and a card "
            "that puts one onto the battlefield or a bargained free cast does not supply it. The "
            "goldfish keeps them in the hand, for every line of the deck, not only the line that asks "
            "for it: it never casts one from the hand, plays one as a land, "
            + ("deploys one " if deploy else "") + "or casts one from a cascade."
        )
    if any(line["needsCreature"] for line in combo_lines):
        section["methodology"] += (
            " A combo line that needs a creature to target (winConditions[].needsCreature) is ready "
            "only with that many creatures on the battlefield that are not its pieces (a land creature "
            "counts; a Theros god once its devotion is met), and no extra cost of the line takes one "
            "of them; tokens are not seen, an under-read."
        )
    if any(line["extraCost"] is not None for line in combo_lines):
        section["methodology"] += (
            " A combo line's extra cost (winConditions[].extraCost, owner-approved 2026-11-25: mana "
            "its loop pays besides casting its pieces) is added to the line's cost each time it is "
            "counted, its pieces on the battlefield or not."
        )
    commander_pieces = ordered_unique([piece for line in combo_lines for piece in line["pieces"]
                                       if piece == commander_name])
    if commander_pieces:
        section["methodology"] += (
            " A commander named as a combo line's piece (" + ", ".join(commander_pieces) + ") counts "
            "only on the battlefield: a tutor or recursion card never supplies it."
        )
    listed = any(line["alternatives"] for line in combo_lines)
    flagged = any(slot["noPriority"] for line in context.get("assemblyLines", []) for slot in line["slots"])
    if listed:
        section["methodology"] += (
            " A list in a combo line's pieces (owner-approved 2026-11-25) is a choice of one of its "
            "cards: the entry counts as one line per choice."
        )
    if listed or flagged:
        where = " or ".join(text for text, used in (("in a list of a combo line's pieces", listed),
                                                    ("in a KEY_COMBOS slot flagged noPriority", flagged)) if used)
        section["methodology"] += (
            " A card named only " + where + " (owner-approved 2026-11-25) is no line member: it is "
            "cast like any other card (no cast priority, held back for a reachable gate) and gets no "
            "paid-mulligan keep and no imprint protection from that line (an imprint may exile it: "
            "with the held cards when it is kept in the hand, else as a castable card); it is kept in the hand like a line piece when its front face is not a "
            "permanent or it has {X}."
        )
    if x_spells:
        # Only this deck's own X_SPELL_DRAW cards, in the table's words.
        draws = ", ".join(f"{name} {X_SPELL_DRAW[name][0]}"
                          for name in x_spells if name in X_SPELL_DRAW)
        x_tokens = bool(context.get("tokenMakers")
                        and set(x_spells) & set(context["tokenMakers"]["perX"]))
        x_damage = bool(ping_engine is not None and set(x_spells) & set(ping_engine["finishers"]))
        section["methodology"] += (
            " X spells modeled (owner-approved 2026-11-18): a spell with {X} in its mana "
            "cost keeps its place in the cast order (never the ramp tier) and, when "
            "reached, is cast with X = the largest value the mana left pays after its "
            "coloured pips and the holds above, with no mana-source exemption; {X}{X} "
            f"costs two per X. Below X = {X_SPELL_MIN_X} it stays in hand and the next "
            "spell is tried. Combo-line pieces and KEY_COMBOS assembly members with {X} are "
            "not cast from the hand (owner-approved 2026-11-23): they stay there for the combo "
            "checks (a commander with {X} named in a combo line's pieces is cast from the command "
            "zone at X = 0; one named only in a KEY_COMBOS slot falls under this rule), and the "
            "combo gate prices its pieces at X = 0"
            + (" except the X pieces above" if priced_x else "") + ". "
            "Credited at the paid X: a creature's combat, and a threat creature's pressure "
            "score, read mana value + X (capped at 8, keyword bonus as before)"
            + (f"; cards drawn: {draws}" if draws else "")
            + ("; amass X spells amass X, and Saruman, the White Hand's amass counts the X "
               "paid" if context.get("amassEngine") else "")
            + ("; X token spells make their tokens at the X paid (token makers below)"
               if x_tokens else "")
            + ("; the X damage finishers deal their damage at the X paid, and are cast only when "
               "it wins (commander ping engine below)" if x_damage else "")
            + ". Every other X effect (" + ("" if x_tokens else "tokens, ")
            + "life loss, " + ("" if x_damage else "damage, ") + "tutoring, pumps, "
            "proliferate, recursion, manifest) is not credited: those spells are only "
            "re-timed. "
            + ("Floors: convoke, improvise and cost reducers are not modeled."
               if not (context.get("spellCostReducers") or {}).get("reducers") else
               "Floors: cost reducers, convoke and improvise only as the spell cost reductions below credit "
               "them.")
        )
    cascade = context.get("cascade")
    if cascade:
        section["methodology"] += (
            f" Commander-granted cascade modeled (DEC-385): with the commander on the battlefield, "
            f"each {'colorless ' if cascade.get('colorlessOnly') else ''}spell of mana value "
            f"{cascade['minValue']}+ cast from hand resolves {cascade['triggers']} cascade trigger(s) — "
            "dig the library for the first cheaper nonland card, read as it is in the library (a "
            "modal DFC whose front is a spell is one), free-cast it (a card held back as "
            "interaction, a combo-line or assembly piece whose front face is not a permanent, "
            "that has {X} in its cost or that a line casts during the combo (its castFromHand "
            "pieces), a reserved tutor or recursion card that is not a permanent, "
            "and a card the goldfish plays as its land face are declined and bottomed), bottom the "
            "rest; "
            + ("free-casts do not re-trigger (from-hand grant)."
               if cascade.get("fromHandOnly") else "qualifying free-casts re-trigger.")
        )
    copy_engine = context.get("copyEngine")
    if copy_engine:
        if copy_engine["mode"] == "per_other_creature":
            gate_text = (
                "each instant/sorcery that targets only a single creature resolves one extra "
                "copy per other creature you control (qualifying fuel is held in hand until "
                "the commander is online)"
            )
        else:
            gate_text = (
                f"each instant/sorcery cast resolves one extra copy while {copy_engine['tapCost']} "
                f"untapped creatures remain to tap (each use taps {copy_engine['tapCost']} for the "
                "turn — board-state gated, not always-on)"
            )
        section["methodology"] += (
            f" Commander copy-trigger engine modeled (DEC-393): with the commander on the "
            f"battlefield, {gate_text}. Creature counts = creature permanents + a stat-less "
            "ledger of creature tokens from resolved spells (fixed counts only; X-spells and "
            "storm credit 0, so copy counts are floors). Copies re-credit draw and land-ramp "
            "but are not cast (CR 707.10) — they never re-trigger the engine."
        )
    token_engine = context.get("tokenEngine")
    if token_engine:
        section["methodology"] += (
            f" Commander token-swarm engine modeled (DEC-404): with the commander on the "
            f"battlefield, each {'noncreature ' if token_engine['nonCreatureOnly'] else ''}"
            f"spell cast mints one {token_engine['tokenPower']}-power token per "
            f"{{{token_engine['pipColor']}}} symbol in its printed mana cost. Tokens attack "
            "from the turn after minting (summoning sickness); each contributes tokenPower "
            f"plus one per battlefield anthem ({len(token_engine['anthemNames'])} tracked), "
            "and the commander adds one damage per ready token once he can attack (variable "
            "power). A copy of a spell made on the stack is not cast (CR 707.10) and never "
            "mints. A card that lets its controller cast a copy (Harmonized Trio, prepared) does "
            "cast it, and a free cast is a cast too: either would trigger the commander (his "
            "trigger is on casting, paid or not), but the engine is credited only on the cast "
            "loop's casts from the hand, so neither mints: a limit of the model, which reads too "
            "little. "
            "Counts are floors: X pips credit printed symbols only, anthems don't pump "
            "nontoken creatures, and token-hit draw engines are not modeled."
        )
    deploy_engine = context.get("deployEngine")
    if deploy_engine:
        section["methodology"] += (
            " Commander transform/free-deploy engine modeled (DEC-405): once the "
            "commander is in play, the transform activation "
            f"({deploy_engine['transformCost']['generic']} generic + colored pips; "
            f"{deploy_engine['reducedTransformCost']['generic']} generic with "
            f"{deploy_engine['reducerName']} on the battlefield) is paid on "
            "affordability like any other cast. From the transform turn (haste) the "
            f"{deploy_engine['transformedPower']}-power back face attacks every turn, "
            "and one artifact from hand is put onto the battlefield free at each "
            "combat, never a card reserved for the combo checks (in a deck with a combo or "
            "KEY_COMBOS line, a line piece kept in the hand and the reserved tutor and recursion cards: "
            "it is left in the hand), the one with the highest score: an Equipment by its attach bonus (0 when the "
            "table does not list it; one listed in the table's double-strike names, while none of "
            "those is attached, by its bonus plus the commander's whole swing; one that grants "
            "double strike but is not listed, such as Genji Glove, scores 0 and loses to The Reaver "
            "Cleaver's 1), an artifact creature by its combat score, another artifact "
            "by its pressure score, which adds no combat damage (so Nexus of Becoming, 8, goes "
            "before Kaldra Compleat, bonus 5), ties to the higher mana value, then to the name "
            "later in alphabetical order. "
            "Deployed creatures are summoning-sick; every deployed Equipment counts as attached "
            f"and adds its attach bonus to commander damage ({len(deploy_engine['equipmentPower'])} "
            "configured), its own pressure score applying once it is out; an Equipment listed in "
            "the table's double-strike names doubles the commander's damage while attached. "
            "Configured Equipment are held in hand as deploy fuel (no equip-cost path "
            "exists in the sim). Floors: the front-face artifact dig, Nexus of "
            "Becoming's second deploy stream, backup attachers, and paid equips are "
            "not modeled."
        )
    draw_engines = context.get("drawEngines") or {}
    activated_engines = {name: cfg for name, cfg in draw_engines.items() if "maxActivations" in cfg}
    triggered_engines = {name: cfg for name, cfg in draw_engines.items() if "drawsPerTurn" in cfg}
    if activated_engines:
        engine_list = ", ".join(
            f"{name} (max {cfg['maxActivations']} activations)"
            for name, cfg in sorted(activated_engines.items())
        )
        section["methodology"] += (
            f" Activated draw engines modeled (DEC-472): {engine_list}. Each turn on the "
            "battlefield the engine activates once — its counter total grows by one and "
            "that many cards are drawn (the cast-turn draw stays on the immediateDraw "
            "path). maxActivations is the stopping rule standing in for The One Ring's "
            "upkeep life loss, which the goldfish does not track. Floors: the on-cast "
            "protection turn and opponent-dependent draw taxes (Rhystic Study / Mystic "
            "Remora class) are not modeled."
        )
    if triggered_engines:
        engine_list = ", ".join(
            f"{name} ({cfg['drawsPerTurn']} per turn)"
            for name, cfg in sorted(triggered_engines.items())
        )
        section["methodology"] += (
            f" Recurring draw triggers modeled (owner-approved 2026-11-17): {engine_list}. "
            "These stand in for draws on opponents' turns (The Theorist, Jace Beleren: one "
            "card at the beginning of each opponent's draw step), so the cards are drawn at "
            "the start of each of your turns from the turn after the permanent is cast. "
            "Assumes all three opponents stay in the game and the permanent survives; there "
            "is no stopping rule."
        )
    hatch_engine = context.get("hatchEngine")
    if hatch_engine:
        section["methodology"] += (
            " Commander hatch engine modeled (DEC-938): with the commander on the "
            "battlefield and at least one instant-speed sacrifice outlet "
            f"({len(hatch_engine['instantOutletNames'])} free/unlimited, "
            f"{len(hatch_engine['limitedOutletNames'])} once-per-untap) online, each "
            "Egg that dies reveals from the top of the library until a creature card "
            "and puts it onto the battlefield free — a put, not a cast, so it credits "
            "impact, combat and draw like a cast but never re-triggers a cast-gated "
            "model. Egg supply per own turn: commander activations paid at "
            f"{hatch_engine['activationCost']['generic']} generic out of what the "
            f"turn's casts left, one per untap and at most "
            f"{hatch_engine['maxEggsPerTurn']} before doublers (Thornbite Staff, if it "
            "was on the battlefield when she entered, untaps her as an Egg dies to any "
            "outlet; a further activation that turn only while Ashnod's Altar is out "
            "to pay it), plus entry Eggs (Palani's Hatcher's two, doubled again by Elesh "
            "Norn) and one per land drop from a landfall Egg maker the turn after it "
            f"lands. Each of {len(hatch_engine['tokenDoublerNames'])} token doublers "
            f"doubles every Egg; each of {len(hatch_engine['extraHatchNames'])} "
            "trigger doublers adds one hatch per death. Skullclamp equips own-turn "
            f"Eggs at {hatch_engine['sorceryOutletCost']['generic']} generic each and "
            f"credits {hatch_engine['sorceryOutletDraw']} cards, but only the 0/1 "
            "Eggs — its +1/-1 leaves Nesting Dragon's 0/2 Dragon Egg alive as a 1/1, "
            "so those are tracked apart and only the free/limited outlets eat them. "
            "Seedborn Muse adds "
            f"{hatch_engine['untapStepActivations']} free activations on the "
            "opponents' untap steps (instant-speed outlets only; those creatures are "
            "ready next turn regardless of haste). Attack-triggered hatches (Raph & "
            "Mikey) enter attacking and are ready the same combat. Hard cap "
            f"{hatch_engine['maxHatchesPerTurn']} hatches per turn — the Thornbite "
            "infinite is scored by the combo systems, not here. Floors: no blockers "
            "or opponents, Eggs left over never block or trade, the Dinosaur and "
            "Dragon tokens that Egg sacrifices leave behind are not credited, "
            "Skullclamp and Palani's Hatcher do not open the engine on their own, "
            "ramp-fetched lands do not trigger landfall, and Maskwood Nexus turning "
            "every creature into an Egg, the paid Zopandrel/Mondrak outlets, "
            "Thornbite Staff's equip (cast after the commander, it never attaches) and "
            "opponent-end-step hatching beyond Seedborn are unmodelled."
        )
    token_makers = context.get("tokenMakers")
    if token_makers:
        # One phrase per maker kind the config holds; an empty one is left out.
        on_resolve = sorted(token_makers["onResolve"].items())
        makers = [
            ("creature tokens as a card resolves or enters",
             ", ".join(f"{name} {creatures}" for name, (creatures, _) in on_resolve
                       if creatures)),
            ("X spells at the X paid",
             ", ".join(f"{name} {'X' if per_x == 1 else f'{per_x}X'}"
                       for name, per_x in sorted(token_makers["perX"].items()))),
            ("whenever you attack, tapped and attacking, from the turn after the maker "
             "is cast",
             ", ".join([f"{name} {count}"
                        for name, count in sorted(token_makers["attackMakers"].items())]
                       + [f"{name} one more each attack (1, 2, 3 ...)"
                          for name in sorted(token_makers["growingAttackMakers"])])),
            ("one per natural land drop while on the battlefield",
             ", ".join(sorted(token_makers["landfallMakers"]))),
            ("at most once per turn each, after combat, in this order, paid out of the "
             "mana the turn's casts left",
             ", ".join(f"{name} ("
                       + " + ".join(f"{amount} {key}" for key, amount in cost.items())
                       + ("; only with a tapped creature, one that attacked, was tapped "
                          "for mana or was tapped for convoke, which it untaps"
                          if name in token_makers["needsTappedCreature"] else "")
                       + ")"
                       for name, cost in sorted(token_makers["activatedMakers"].items()))),
            ("Food as a card resolves or enters",
             ", ".join(f"{name} {food}" for name, (_, food) in on_resolve if food)),
        ]
        text = (" Token makers modeled (owner-approved 2026-11-18): this deck's token "
                "makers feed the DEC-404 token ledger, one creation event per resolution, "
                "trigger or activation. Credited: "
                + "; ".join(f"{label}: {names}" for label, names in makers if names) + ".")
        if token_makers["activatedMakers"]:
            text += (" An activated maker must be untapped and is tapped for its ability "
                     "(its {T}, not in the costs above); a land's own mana then leaves the "
                     "pool.")
        if token_makers["extraFoodName"]:
            text += (f" {token_makers['extraFoodName']} adds one Food to each event before "
                     "any doubler (the controller orders replacement effects, so the Food "
                     "is doubled too); Food made with tokens that enter tapped enters "
                     "tapped.")
        if token_makers["doublerNames"]:
            text += (f" Each of {'; '.join(sorted(token_makers['doublerNames']))} doubles every "
                     "token of an event.")
        if token_makers["artifactTokensReplacedBy"]:
            text += (f" While {token_makers['artifactTokensReplacedBy']} is on the "
                     "battlefield no new Food is credited: it would be a creature token "
                     "the engine does not credit.")
        anthems = ", ".join(sorted(token_makers["anthemNames"]))
        text += (" Combat, the DEC-404 convention: each creature token deals "
                 f"{token_makers['tokenPower']} plus one per anthem on the battlefield"
                 + (f" ({anthems})" if anthems else "")
                 + " every turn from the turn after it is made, tokens made tapped and "
                 "attacking deal damage the turn they are made, every creature token able "
                 "to attack attacks, and no token is ever removed or spent.")
        draw_tokens = token_makers["commanderDrawTokens"]
        text += (f" Commander draw: {context['commanderName']} taps {draw_tokens} "
                 "untapped tokens to draw a card. The cost has no {T} symbol, so "
                 "summoning-sick tokens can pay, and a token that attacked stays tapped "
                 "until your untap step; so at the last opponent's end step before each of "
                 "your turns, while it is on the battlefield, the commander draws one card "
                 f"per {draw_tokens} untapped tokens: every Food except any that entered "
                 "tapped on your last turn, and the creature tokens made on your last turn. "
                 "The cards arrive before your upkeep.")
        not_credited = ["; ".join(f"{', '.join(cards)} ({reason})"
                                  for reason, cards in token_makers["excluded"]),
                        ", ".join(token_makers["notCredited"])]
        if any(not_credited):
            text += (" The maker list is a floor; not credited: "
                     + "; nor ".join(part for part in not_credited if part) + ".")
        if token_makers["notModeled"]:
            text += f" Not modeled: {', '.join(token_makers['notModeled'])}."
        section["methodology"] += text
    if life_gain:
        def names(*keys) -> str:
            return ", ".join(sorted(set().union(*(life_gain[key] for key in keys))))

        lotus_maker = life_gain["lotusMaker"]
        profiles = context["profiles"]
        engine_cards = set().union(*(value for value in life_gain.values() if isinstance(value, set)))
        # Heliod, Sun-Crowned: a creature only at his devotion (creature_now).
        conditional = ", ".join(sorted(name for name in engine_cards
                                       if name in profiles and profiles[name]["conditionalCreature"]))
        # The deck's vigilant mana creatures (M9), as the mana paragraph lists
        # them: they attack on a turn their mana paid for a spell.
        vigilant = ", ".join(sorted(
            name for name in set(decklist) | {commander_name}
            if (profiles[name]["manaAtoms"] or any(t[0] != "extra" for t in profiles[name]["manaBoard"]))
            and profiles[name]["manaTapsSelf"] and "Creature" in profiles[name]["typeWords"]
            and not profiles[name]["isLand"] and profiles[name]["vigilance"]))
        section["methodology"] += (
            " Life-gain engine modeled (owner-approved 2026-11-30): the goldfish tracks no life total; it "
            "counts gain events, each one instance of \"you gain life\", and credits what they trigger. Gain "
            "events: a creature of ours entering, one for each other card on the battlefield among "
            + names("anyCreatureEnters", "ownCreatureEnters", "ownCreatureOrPlaneswalkerEnters")
            + "; a planeswalker of ours entering, one for each of " + names("ownCreatureOrPlaneswalkerEnters")
            + " on the battlefield; a creature or an artifact of ours "
            "entering, a Lotus included, one for each of " + names("creatureOrArtifactEnters")
            + " on the battlefield, itself included; a creature entering under an opponent's control (only "
            + names("manaOpponentCreature") + "'s Spirit), one for each of "
            + names("anyCreatureEnters", "opponentCreatureEnters") + " on the battlefield; each spell cast "
            "while " + names("castGain") + " is on the battlefield, the commander cast from the command zone "
            "included; each tap of " + names("manaGain") + " for a cast's mana; each attacking lifelink "
            "creature, one per creature (" + names("lifelinkNames") + "). "
            + " and ".join(sorted(life_gain["manaGain"] | life_gain["manaOpponentCreature"]))
            + " count only when their mana is spent on a cast: the goldfish never taps them just to gain "
            "life (reads low: a pilot would tap " + names("manaGain") + " every turn), and the combo "
            "check's trial payment fires neither. A gain made by casting a spell or paying for it comes "
            "before that spell resolves, so the permanent being cast is not on the battlefield for it; a "
            "gain from entering comes after it resolves, and a lifelink gain after its combat damage. "
            + lotus_maker + " makes a Lotus (three mana of one colour, once; it is sacrificed as it pays) "
            "on the first gain event in each turn while it is on the battlefield: made before combat, the "
            "turn's remaining casts can use it; made in combat, it can pay the combo check and the "
            "combo-assembly check after combat (both read the same mana, and neither spends it) and "
            "otherwise stays for a later turn (there is no second round of casts after combat); mana left "
            "over from a Lotus sacrificed before combat can also pay those checks after combat, as other "
            "mana the turn kept does (this can read high; how often is not measured). "
            "Counters: each gain event puts a +1/+1 counter on each of " + names("selfCounters")
            + "; one on each creature for " + names("teamCounters") + "; and for "
            + names("targetCounters") + " one on the creature with the highest combat value among the "
            "untapped creatures on the battlefield since before this turn, the first on the battlefield "
            "among equals, or on itself when there is none. Before combat those are the creatures the "
            "goldfish could still declare as attackers (the test its attacker selection uses); one it picks "
            "that is tapped for mana later that turn, or kept home for a combo line's mana, does not attack "
            "(reads low). After combat damage the same test is kept by convention: the counter goes to an "
            "untapped creature (a vigilant attacker, one that stayed home), else on itself. Each "
            "counter adds one to the creature's combat value, with no cap: one placed before combat adds to "
            "that combat, and those a lifelink hit makes do not add to that same hit."
            + (" A creature with vigilance that taps for mana (" + vigilant + ") still attacks on a turn its "
               "mana paid for a spell (M9), so counters from that spell, and casts paid by a Lotus its gains "
               "make, can reach an attack it could not have joined; this reads high: two scratch measurements "
               "made on 2026-11-30, with Faeburrow Elder in the list, put the excess at about 0.2 and 1.6 points "
               "of lethal by turn 6, with the same win turn in both." if vigilant else "")
            + (" A card that is a creature only while its devotion is met (" + conditional + ") sets off "
               "no creature-entering gain below it and gets no counter from " + names("teamCounters")
               + ", though the goldfish's attack rule, which ignores devotion, still has it attack."
               if conditional else "")
            + " " + life_gain["triggerDoubler"] + " makes each of those counter triggers trigger twice, "
            "and no second Lotus (the Lotus ability triggers only once each turn; no ruling settles it). "
            "Opponents' turns, by the fleet's convention (as the amass engine's): each of "
            f"{life_gain['opponentCastsPerTurn']} opponents casts one spell per turn cycle, credited at the "
            "start of each of your turns, one on each opponent's turn since your last; for each, "
            + names("opponentCastCounters") + ", on the battlefield since before your turn, gets a +1/+1 "
            "counter and makes one gain event on that opponent's turn, so with " + lotus_maker
            + " out each of those turns can make one Lotus."
            + (f" {', '.join(sorted(context['topTutors']))}, cast at the end of the last opponent's turn (above), "
               "makes the gains of any other cast, on that turn." if context["topTutors"] else "")
            + " Not credited: "
            + "; ".join(f"{', '.join(ability for _, ability, _ in entries)} ({reason})"
                        for reason, entries in life_gain["notCredited"]) + "."
        )
    haste_sources = context.get("hasteSources")
    if haste_sources:
        section["methodology"] += (
            " Team-haste rule modeled (DEC-938): the combat profile ignores printed "
            "Haste fleet-wide, so a creature that enters — cast or hatched — while "
            f"any of {len(haste_sources['staticNames'])} continuous haste grants, "
            f"both halves of {len(haste_sources['staticPairs'])} configured pair, or "
            f"{len(haste_sources['entryGatedNames'])} entry-gated grant (riot) is on "
            "the battlefield is combat-ready the turn it entered, as are "
            f"{len(haste_sources['printedHasteNames'])} printed-haste creatures. The "
            "commander's tap ability reads the continuous grants live (they cover "
            "her retroactively) but reads riot only off her own entry record, since "
            "riot never hastes a creature already on the battlefield. Floor: the "
            "entry-time rule misses other creatures already out when a continuous "
            "source lands — at most one creature-turn each."
        )
    combat_modifiers = context.get("combatModifiers")
    if combat_modifiers:
        section["methodology"] += (
            " Combat modifiers modeled (DEC-940, DEC-935 Phase 2): the base combat "
            "proxy is unchanged — every creature still scores min(8, MV) plus one for "
            "a listed keyword" + x_creature_score + ", so this deck's per-creature "
            "values stay comparable with "
            "the rest of the fleet, and printed power is read only by the power gate "
            "below. What changes is that the turn can hold up to "
            f"{combat_modifiers['maxCombatPhases']} combat phases, and each phase "
            "applies, in this order: Zopandrel's beginning-of-combat team doubling "
            "(until end of turn, so it compounds once per phase a creature was "
            "present for), Xenagos doubling the single largest other attacker that "
            "was already on the battlefield when the trigger went on the stack, then "
            "Raphael doubling the whole phase (double strike). Extra phases come from "
            "Aurelia and Tifa (first combat only; Tifa gated on a ready attacker with "
            f"printed power >= {combat_modifiers['powerGateThreshold']}; Annie Joins "
            "Up doubles both legendary triggers), Combat Celebrant's exert (it untaps "
            "all other creatures, so it sits out the rest of the turn's combats and "
            "does not untap next turn), and Aggravated Assault paid at "
            f"{combat_modifiers['paidCombatCost']['generic']} generic + "
            f"{combat_modifiers['paidCombatCost']['R']} red out of whatever the turn's "
            "casts and Egg activations left, repeating while the pool allows. The "
            "per-combat hatch triggers (Palani's Hatcher's Egg sacrifice, Raph & "
            "Mikey's attack hatch) fire again at each extra combat, and a creature "
            "that enters during a combat phase counts in that phase but is not a legal "
            "Xenagos target until the next one. Floors, not ceilings: no blockers, no "
            "opponents and no fogs, so every phase connects; Annie also doubling "
            "Zopandrel's trigger (x4 per phase), Roaming Throne under Maskwood Nexus "
            "doubling the combat triggers again, Ghalta and Mavren's attack token, and "
            "Combat Celebrant untapping off a later untap-all effect are all "
            "unmodelled. Only this deck is configured; hidden-legion, "
            "gathering-shadow, anvil-chorus and eternal-agony carry comparable "
            "effects and can opt in later, each with its own review and a "
            "calibration re-run."
        )
    if ping_engine is not None:
        section["methodology"] += ping_engine_methodology(ping_engine, context, decklist)
    if land_engine is not None:
        section["methodology"] += land_engine_methodology(land_engine, commander_name)
    swarm = context.get("tokenEngine") or context.get("tokenMakers")
    life_gain = context.get("lifeGainEngine")
    section["methodology"] += creature_entry_methodology(set(decklist) | {commander_name},
                                                         context.get("hatchEngine") is not None)
    section["methodology"] += spell_cost_reducer_methodology(context.get("spellCostReducers"),
                                                             context.get("earlyMoved", ()),
                                                             None if swarm is None else swarm["tokenPower"],
                                                             frozenset() if life_gain is None
                                                             else frozenset(life_gain["manaGain"]))
    return section, combo_assembly


def combo_assembly_from_goldfish(assembly_lines: list[dict],
                                 combo_assembled_counts: list[dict]) -> dict:
    """Build the comboAssembly section from goldfish per-combo assembly counts.

    Replaces the old closed-form hypergeometric ``compute_combo_assembly`` (DEC-363).
    Each combo's ``byTurn`` is the % of goldfish games in which it was assembled by
    that turn (slots filled by drawn members or by tutors, assembly_tutor_cost), and
    ``bestByTurn`` is the per-turn max across the deck's combos. Output shape is
    unchanged so downstream consumers (health score, UI) need no changes.
    """
    combos = []
    best_by_turn = {str(turn): 0.0 for turn in range(1, NUM_TURNS + 1)}

    for line, counts in zip(assembly_lines, combo_assembled_counts):
        by_turn = {}
        for turn in range(1, NUM_TURNS + 1):
            pct_value = pct(counts[turn], GOLDFISH_GAMES)
            by_turn[str(turn)] = pct_value
            best_by_turn[str(turn)] = max(best_by_turn[str(turn)], pct_value)
        combos.append({
            "name": line["name"],
            "pieces": line["pieces"],
            "requiresCommander": line["requiresCommander"],
            "description": line["description"],
            "byTurn": by_turn,
            "medianAssemblyTurn": median_turn_from_cumulative(by_turn),
        })

    fastest = None
    if combos:
        fastest = min(
            combos,
            key=lambda combo: combo["medianAssemblyTurn"] if combo["medianAssemblyTurn"] is not None else 999,
        )["name"]
    # Per deck (x_members_refused): only a deck whose battlefield tutors could
    # reach a minX piece gets this clause, so no other deck's text changes.
    x_refused = sorted({member for line in assembly_lines for member in line.get("xRefused", ())})
    x_clause = (f"; a piece that every combo line of the deck naming it prices at a minimum X "
                f"({', '.join(x_refused)}) is not filled that way: it would enter with X = 0, and a board "
                "that keeps it alive at X = 0 is not read (a floor)" if x_refused else "")

    return {
        "combos": combos,
        "bestByTurn": best_by_turn,
        "fastestCombo": fastest,
        "medianAssemblyTurn": median_turn_from_cumulative(best_by_turn),
        "methodology": (
            "Tutor/redundancy-aware Monte-Carlo assembly (DEC-363): share of "
            f"{GOLDFISH_GAMES:,} seeded goldfish games in which every combo slot is filled by "
            "the given turn. A slot is filled by a drawn member (hand or battlefield) or by a "
            "tutor in hand whose tags (combo-check step 1, owner-approved 2026-11-24) allow a "
            "member still in the library: one that puts the card into the hand (Final Parting's "
            "hand half; Beseech the Mirror by its route to the hand) or onto the battlefield (a "
            f"permanent member{x_clause}). Each tutor and each member fills one slot (no card is listed in two "
            "slots of a line), every assignment is tried, and the tutors' cost must be payable: "
            "the tutor's use (its cast, plus a separate search cost when it is a permanent; that "
            "cost alone when it is used another way, such as cycling) and X = the member's mana "
            "value, never the member itself. Each extra cost takes its own object (never the "
            "commander or a permanent whose mana comes from sacrificing it; a land or a token is "
            "never sacrificed or bargained, but a land creature card in hand can be discarded; a "
            "Theros god is a creature to sacrifice only once its devotion, read as the check starts, "
            "is met: a cast that would add devotion that turn is not counted, which reads too "
            "little, nor a sacrifice that would remove it, which reads too much; below it, it is the "
            "bargain object as an enchantment), and every filled slot keeps one drawn "
            "member that pays nothing: a member may be sacrificed, discarded or bargained, or cast "
            "as an instant or sorcery tutor, only if another drawn member of its slot is left; a "
            "member that is a permanent tutor stays when cast and pays its cast. The commander slot "
            "is auto-filled from the command zone. Recursion cards fill no slot, and neither do "
            "tutors that put the card on top of the library (on the turn they are cast) or into the graveyard, "
            "abilities that "
            "cannot act the turn the card is cast, lands in hand and no-credit cards."
        ),
    }


# A land's search that puts what it finds onto the battlefield (a fetchland,
# Krosan Verge, Myriad Landscape, Riveteers Overlook, Urza's Cave): the words
# naming what it finds. Landcycling, which puts the card into the hand, is not
# one.
LAND_SEARCH = re.compile(r"search your library for (.+?), put (?:it|them) onto the battlefield", re.IGNORECASE)


def land_search_finds(meta: dict, deck_lands: dict) -> list[str]:
    """The deck's lands a land's own search can put onto the battlefield, read
    off its text: lands of a basic land type it names ("a Swamp or Mountain
    card", "a basic Swamp, Mountain, or Forest card", "a Forest card and a
    Plains card"), else any land card ("a land card"), each basic only when it
    says "basic" ("a basic land card"). ``deck_lands`` maps each land of the
    deck to its metadata; a card in the library is its front face."""
    if "Land" not in battlefield_face(meta)[0]:
        return []
    found = []
    for match in LAND_SEARCH.finditer(meta.get("oracle_text", "")):
        words = set(re.findall(r"[\w'-]+", match.group(1)))
        basic = "basic" in words
        types = {word for word in words if word in LAND_SUBTYPE_COLORS}
        if not types and not {"land", "lands"} & words:
            continue
        for name, land in deck_lands.items():
            front = type_words(land.get("type_line", "").split(" // ")[0])
            if "Land" not in front or (basic and "Basic" not in front):
                continue
            if types and not types & front:
                continue
            found.append(name)
    return found


def produced_colors_for_card(name: str, meta: dict, commander_colors: list[str],
                             deck_lands: dict | None = None) -> set[str]:
    """Best-effort color production / fixing derived from oracle text. A land
    whose own search puts a land onto the battlefield (a fetchland) also
    counts the colours of the deck's lands it can find (land_search_finds;
    mana-table fix, owner-approved 2026-11-30). A modal card with a land back
    (``back_face``) is read by the faces it can be played as: a spell // land
    card by its land face, a Pathway by both faces."""
    oracle = meta.get("oracle_text", "")
    back = meta.get("back_face")
    if back and "Land" in back.get("type_line", ""):
        front_is_land = "Land" in meta.get("type_line", "").split(" // ")[0]
        oracle = (oracle + "\n" if front_is_land else "") + back.get("oracle_text", "")
    lower = oracle.lower()
    colors = set()

    if "add one mana of any color in your commander's color identity" in lower:
        return set(commander_colors)
    if "add one mana of any color" in lower:
        return set(commander_colors)

    add_clauses = re.findall(r"Add([^.\n]+)", oracle)
    for clause in add_clauses:
        colors.update(symbol for symbol in re.findall(r"\{([WUBRG])\}", clause))

    for found in land_search_finds(meta, deck_lands or {}):
        # A land a search puts onto the battlefield enters as its front face.
        front = {key: value for key, value in deck_lands[found].items() if key != "back_face"}
        colors |= produced_colors_for_card(found, front, commander_colors)

    return colors


def is_static_source_card(meta: dict) -> bool:
    """Cards that remain on board and contribute mana after resolution (by the
    face a card is on the battlefield as: battlefield_face)."""
    type_line = battlefield_face(meta)[0]
    return "Land" in type_line or ("Artifact" in type_line or "Creature" in type_line)


def source_count_for_color(decklist: list[str], metadata: dict, commander_colors: list[str],
                           color: str, deadline_turn: int) -> int:
    """Count sources for a color by a given turn using static board sources only."""
    deck_lands = {name: metadata[name] for name in decklist
                  if name in metadata and "Land" in battlefield_face(metadata[name])[0]}
    count = 0
    for name in decklist:
        meta = metadata.get(name, {})
        if not meta or not is_static_source_card(meta):
            continue

        produces = produced_colors_for_card(name, meta, commander_colors, deck_lands)
        if color not in produces:
            continue

        cmc = int(meta.get("cmc", 0) or 0)
        if "Land" in battlefield_face(meta)[0]:
            count += 1
        elif cmc <= max(1, deadline_turn - 1):
            count += 1
    return count


def compute_probability_curve(card_pool: list[str]) -> dict[str, float]:
    """Probability of seeing at least one card from pool by each turn."""
    hit_count = len(card_pool)
    curve = {}
    for turn in range(1, NUM_TURNS + 1):
        curve[str(turn)] = r1(hypergeom_at_least(99, hit_count, cards_seen_by_turn(turn), 1) * 100)
    return curve


def compute_threat_density(threat_cards: list[str], metadata: dict,
                           mana_counts: dict[int, Counter]) -> dict:
    """Deployable threat density curve over the whole mana distribution
    (owner-approved 2026-11-25). At turn t: the sum over mana totals m of (the
    share of the mana-simulation games with m mana on turn t) x (the chance
    that at least one threat of mana value m or less is among the 7 + t cards
    seen of 99), rounded once. A cutoff at the median mana stepped by a whole
    mana when the games at or below a total crossed 50%. Colours are not read,
    and the mana and the cards seen are taken as independent.

    `mana_counts` maps each turn to its games by mana total."""
    threat_cmcs = [metadata.get(name, {}).get("cmc", 0) or 0 for name in threat_cards]
    by_turn = {}
    for turn in range(1, NUM_TURNS + 1):
        counts = mana_counts[turn]
        games = sum(counts.values())
        chance = sum(
            count / games * hypergeom_at_least(
                99, sum(1 for cmc in threat_cmcs if cmc <= mana), cards_seen_by_turn(turn), 1)
            for mana, count in sorted(counts.items())
        )
        by_turn[str(turn)] = r1(chance * 100)
    return {
        "count": len(threat_cards),
        "examples": ordered_unique(threat_cards)[:8],
        "byTurn": by_turn,
        "medianDeploymentTurn": median_turn_from_cumulative(by_turn),
    }


def compute_reliability_curve(cards: list[str], label: str) -> dict:
    """Shared schema for draw / interaction availability curves."""
    by_turn = compute_probability_curve(cards)
    return {
        "count": len(cards),
        "examples": ordered_unique(cards)[:8],
        "byTurn": by_turn,
        "medianTurn": median_turn_from_cumulative(by_turn),
        "label": label,
    }


def compute_colored_source_adequacy(decklist: list[str], metadata: dict,
                                    commander_name: str, commander_colors: list[str]) -> dict:
    """Hypergeometric colored-source adequacy by spell deadline."""
    if not commander_colors:
        return None

    score_rows = []
    by_color = {}
    candidate_spells = decklist + ([commander_name] if commander_name else [])

    for color in commander_colors:
        rows = []
        for name in candidate_spells:
            meta = metadata.get(name, {})
            if not meta or "Land" in battlefield_face(meta)[0]:
                continue
            pips = parse_generic_mana_cost(meta.get("mana_cost", ""), name)
            needed = pips.get(color, 0)
            if needed <= 0:
                continue

            deadline_turn = max(1, min(NUM_TURNS, int(meta.get("cmc", 0) or pips["total"] or 1)))
            sources = source_count_for_color(decklist, metadata, commander_colors, color, deadline_turn)
            probability = hypergeom_at_least(99, sources, cards_seen_by_turn(deadline_turn), needed)
            row = {
                "card": name,
                "pips": needed,
                "deadlineTurn": deadline_turn,
                "sources": sources,
                "probability": r1(probability * 100),
            }
            rows.append(row)
            score_rows.append((probability * 100, needed))

        rows.sort(key=lambda row: (row["probability"], row["deadlineTurn"], row["card"]))
        turn3 = source_count_for_color(decklist, metadata, commander_colors, color, 3)
        turn4 = source_count_for_color(decklist, metadata, commander_colors, color, 4)
        turn5 = source_count_for_color(decklist, metadata, commander_colors, color, 5)
        by_color[color] = {
            "turn3Sources": turn3,
            "turn4Sources": turn4,
            "turn5Sources": turn5,
            "weightedAdequacy": r1(weighted_average([(row["probability"], row["pips"]) for row in rows])),
            "weakSpells": rows[:5],
        }

    overall = r1(weighted_average(score_rows))
    return {
        "overallScore": overall,
        "byColor": by_color,
        "method": ("Hypergeometric source adequacy using cards seen by spell CMC turn (the "
                   "opening seven and one draw a turn from turn 1: the simulators model a "
                   "four-player free-for-all Commander game, in which no player skips the draw "
                   "step of their first turn, CR 103.8c) and source counts from lands plus "
                   "low-CMC mana permanents; a land that searches for a land and puts it onto "
                   "the battlefield (a fetchland) counts for the colours of the deck's lands it "
                   "can find (by their front faces); a modal card with a land back counts by the faces "
                   "it can be played as (a spell // land card by its land face, a Pathway by both). "
                   "The count is of the deck's potential sources: a modal card with a land back counts "
                   "even where the mana simulation or the goldfish does not play it as a land."),
    }


def compute_commander_dependency(deck_data: dict, commander_name: str, commander_meta: dict,
                                 combo_assembly: dict, threat_density: dict,
                                 draw_reliability: dict, interaction_availability: dict) -> dict:
    """Heuristic commander dependency. Higher means deck leans harder on commander access."""
    synergies = deck_data.get("synergies", [])
    synergy_hits = sum(1 for synergy in synergies if commander_name in synergy.get("cards", []))
    synergy_share = (synergy_hits / len(synergies) * 100) if synergies else 0.0
    combo_requires_commander = any(combo.get("requiresCommander") for combo in combo_assembly.get("combos", []))
    commander_engine = 100.0 if text_matches(commander_meta.get("oracle_text", ""), COMMANDER_ENGINE_PATTERNS) else 0.0
    self_sufficiency = weighted_average([
        (threat_density["byTurn"].get("4", 0.0), 0.35),
        (draw_reliability["byTurn"].get("4", 0.0), 0.35),
        (interaction_availability["byTurn"].get("3", 0.0), 0.30),
    ])
    dependency = clamp(
        0.45 * synergy_share +
        0.25 * (100.0 if combo_requires_commander else 0.0) +
        0.20 * commander_engine +
        0.10 * (100.0 - self_sufficiency)
    )
    if dependency >= 70:
        label = "high"
    elif dependency >= 45:
        label = "moderate"
    else:
        label = "low"
    return {
        "score": r1(dependency),
        "label": label,
        "synergyShare": r1(synergy_share),
        "comboRequiresCommander": combo_requires_commander,
        "selfSufficiency": r1(self_sufficiency),
    }


def compute_deck_health_score(result: dict, threat_density: dict, draw_reliability: dict,
                              interaction_availability: dict, combo_assembly: dict,
                              color_adequacy: dict, commander_dependency: dict,
                              wincon_style: str | None = None) -> dict:
    """Composite deck health score from mana, pressure, interaction, combo, and commander independence."""
    mana_reliability = weighted_average([
        (pct_to_score(result["commanderTiming"]["byTurn"].get(str(result["commanderTiming"]["cmc"]), 0.0)), 0.35),
        (pct_to_score(color_adequacy["overallScore"] if color_adequacy else 100.0), 0.30),
        (pct_to_score((100.0 - (result["mulliganStats"]["paidMulligan"] * 12.0))
                      - (result["mulliganStats"]["freeMulligan"] * 3.0)), 0.20),
        (pct_to_score((result["manaByTurn"]["4"]["mean"] / max(1.0, result["deckComposition"]["avgCmc"])) * 100), 0.15),
    ])
    threat_score = weighted_average([
        (threat_density["byTurn"].get("4", 0.0), 0.45),
        (threat_density["byTurn"].get("5", 0.0), 0.35),
        (threat_density["byTurn"].get("6", 0.0), 0.20),
    ])
    interaction_score = weighted_average([
        (interaction_availability["byTurn"].get("2", 0.0), 0.30),
        (interaction_availability["byTurn"].get("3", 0.0), 0.45),
        (interaction_availability["byTurn"].get("4", 0.0), 0.25),
    ])
    # DEC-362 #1: floor declared-combo decks at the neutral default (50) so declaring
    # an honest finisher can only help, never hurt. DEC-363 #2: bestByTurn now comes
    # from the tutor/redundancy-aware Monte-Carlo assembly model. The raw assembly
    # rate of a Bracket-4 precon combo peaks ~20-25% by turns 5-6 — always below the
    # 50 floor — so a literal max(50, assembly%) would leave EVERY deck at 50 and the
    # axis non-discriminating, defeating the point of this work. Instead we anchor the
    # speed-weighted assembly signal into the upper [50,100] half: combo-less decks and
    # combos that never come together stay at 50; a deck that always assembles its best
    # combo fast reaches 100. Turn-5/6 weighting keeps the speed emphasis from #2's plan.
    assembly_signal = weighted_average([
        (combo_assembly["bestByTurn"].get("5", 0.0), 0.40),
        (combo_assembly["bestByTurn"].get("6", 0.0), 0.60),
    ])
    # DEC-365: scale the assembly bonus by the deck's wincon_style confidence —
    # full for combo decks, reduced where a declared combo is a backup. The 50
    # floor is unscaled, so this can only shrink the bonus, never breach the
    # floor (combo_lambda >= 0, assembly_signal >= 0 => combo_score >= 50).
    combo_lambda = WINCON_COMBO_WEIGHT.get(wincon_style, WINCON_COMBO_WEIGHT_DEFAULT)
    combo_score = max(50.0, 50.0 + combo_lambda * assembly_signal / 2.0) if combo_assembly["combos"] else 50.0
    commander_independence = 100.0 - commander_dependency["score"]

    overall = weighted_average([
        (mana_reliability, 0.30),
        (threat_score, 0.20),
        (interaction_score, 0.20),
        (combo_score, 0.15),
        (commander_independence, 0.15),
    ])

    # The grade is decided on the exported one-decimal score, so the score and
    # the grade a deck shows always agree (owner decision 26, 2026-11-25).
    score = r1(overall)
    if score >= 75:
        grade = "A"
    elif score >= 65:
        grade = "B"
    elif score >= 55:
        grade = "C"
    else:
        grade = "D"

    return {
        "score": score,
        "grade": grade,
        "components": {
            "manaReliability": r1(mana_reliability),
            "threatDeployment": r1(threat_score),
            "interactionDensity": r1(interaction_score),
            "comboConsistency": r1(combo_score),
            "commanderIndependence": r1(commander_independence),
        },
        "methodology": "Weighted composite: mana 30%, threats 20%, interaction 20%, combo 15%, commander independence 15%. Combo term scaled by wincon_style confidence (DEC-365).",
    }


def enrich_result(result: dict, deck_id: str, deck_data: dict, decklist: list[str],
                  metadata: dict, commander_name: str, colors: list[str],
                  mana_counts: dict[int, Counter], made_up: bool = False) -> dict:
    """Attach enhanced reliability metrics and deck health score.
    `mana_counts`: the mana simulation's games by mana total, each turn.
    `made_up`: build_goldfish_context."""
    functional = classify_functional_cards(decklist, deck_data, metadata)
    threat_density = compute_threat_density(functional["threats"], metadata, mana_counts)
    draw_reliability = compute_reliability_curve(functional["draw"], "Card draw")
    interaction_availability = compute_reliability_curve(functional["interaction"], "Interaction")
    color_adequacy = compute_colored_source_adequacy(decklist, metadata, commander_name, colors)
    commander_colors = colors or ["C"]
    # Goldfish now produces the tutor-aware combo assembly (DEC-363), so it runs
    # before commander-dependency and the health score, which both consume it.
    goldfish, combo_assembly = compute_goldfish_section(
        decklist=decklist,
        deck_data=deck_data,
        metadata=metadata,
        commander_name=commander_name,
        commander_colors=commander_colors,
        deck_id=deck_id,
        made_up=made_up,
    )
    commander_dependency = compute_commander_dependency(
        deck_data=deck_data,
        commander_name=commander_name,
        commander_meta=metadata.get(commander_name, {}),
        combo_assembly=combo_assembly,
        threat_density=threat_density,
        draw_reliability=draw_reliability,
        interaction_availability=interaction_availability,
    )

    result["reliabilityMetrics"] = {
        "threatDensity": threat_density,
        "drawEngineReliability": draw_reliability,
        "interactionAvailability": interaction_availability,
        "comboAssembly": combo_assembly,
        "coloredSourceAdequacy": color_adequacy,
        "commanderDependency": commander_dependency,
    }
    result["deckHealthScore"] = compute_deck_health_score(
        result=result,
        threat_density=threat_density,
        draw_reliability=draw_reliability,
        interaction_availability=interaction_availability,
        combo_assembly=combo_assembly,
        color_adequacy=color_adequacy,
        commander_dependency=commander_dependency,
        wincon_style=deck_data.get("wincon_style"),
    )
    result["goldfish"] = goldfish
    return result


def derive_assessment(result: dict, mana_counts: dict[int, Counter]) -> dict:
    """Derive qualitative assessments from simulation data.
    `mana_counts`: the mana simulation's games by mana total, each turn."""
    # Mana adequacy (owner-approved 2026-11-25), decided on shares of games,
    # not on median mana, which steps by a whole mana when the games at or
    # below a total cross 50%. Targets: the exported one-decimal average mana
    # value on turn 4, that + 2 on turn 5, rounded up to whole mana. Each share
    # (the games with the target or more) is rounded once to one decimal (pct)
    # and the label read on that shown value. Turn 5 first: over 51.0 strong,
    # 49.0 to 51.0 inclusive near strong; below that, turn 4: over 51.0
    # adequate, 49.0 to 51.0 near adequate, below light. The share that
    # decided the label goes out with it: turn 5's for strong and near strong,
    # turn 4's otherwise.
    avg_cmc = result["deckComposition"]["avgCmc"]
    shares = {}
    for turn, target in ((4, math.ceil(avg_cmc)), (5, math.ceil(avg_cmc + 2))):
        counts = mana_counts[turn]
        shares[turn] = {
            "turn": turn,
            "manaTarget": target,
            "share": pct(sum(count for mana, count in counts.items() if mana >= target),
                         sum(counts.values())),
        }

    if shares[5]["share"] > 51.0:
        mana_adequacy, mana_share = "strong", shares[5]
    elif shares[5]["share"] >= 49.0:
        mana_adequacy, mana_share = "near strong", shares[5]
    elif shares[4]["share"] > 51.0:
        mana_adequacy, mana_share = "adequate", shares[4]
    elif shares[4]["share"] >= 49.0:
        mana_adequacy, mana_share = "near adequate", shares[4]
    else:
        mana_adequacy, mana_share = "light", shares[4]

    # Mulligan verdict
    paid_pct = result["mulliganStats"]["paidMulligan"]
    if paid_pct < 3:
        mulligan_verdict = "excellent"
    elif paid_pct < 5:
        mulligan_verdict = "acceptable"
    else:
        mulligan_verdict = "concerning"

    # Commander timing
    # For 4+ color commanders, the simultaneous multi-pip requirement makes
    # casting structurally harder than equivalent CMC with fewer colors.
    # Allow +1 turn grace for 4+ color identities.
    cmd = result["commanderTiming"]
    cmd_cmc = cmd["cmc"]
    median_turn = cmd["medianTurn"]
    cb = result.get("colorBalance") or {}
    num_colors = len(cb.get("colors", []))
    curve_grace = 2 if num_colors >= 4 else 0
    if median_turn is None:
        cmd_timing = "unreliable"
    elif median_turn <= cmd_cmc - 1:
        cmd_timing = "ahead of curve"
    elif median_turn <= cmd_cmc + curve_grace:
        cmd_timing = "on curve"
    else:
        cmd_timing = "behind curve"

    return {
        "manaAdequacy": mana_adequacy,
        "manaAdequacyShare": mana_share,
        "mulliganVerdict": mulligan_verdict,
        "commanderTiming": cmd_timing,
    }


def _run_seeded_chunk(args):
    """Worker chunk for run_parallel: seed `random`, then run one mana-sim chunk."""
    run_chunk_fn, seed, decklist, metadata, num_games = args
    # Seed at the start of each chunk, inside the worker, so a chunk's games
    # depend only on its seed and size, not on which worker runs it or what that
    # worker ran before. Every mana sim draws from the module-level `random`
    # (library shuffle; Titan's Gemstone Caverns roll). (DEC-1115)
    random.seed(seed)
    return run_chunk_fn((decklist, metadata, num_games))


def run_parallel(run_chunk_fn, merge_fn, decklist, metadata, num_games):
    """Run simulation with multiprocessing, return merged stats."""
    import multiprocessing
    # Fixed chunk count and one seed for each chunk (DEC-1115); only the worker
    # count follows the CPU count. pool.map keeps chunk order, so merge_fn sees
    # the chunks in index order on every machine.
    base, remainder = divmod(num_games, MANA_SIM_CHUNKS)
    chunk_sizes = [base + (1 if i < remainder else 0) for i in range(MANA_SIM_CHUNKS)]
    chunk_args = [
        (run_chunk_fn, MANA_SIM_SEED + i, decklist, metadata, games)
        for i, games in enumerate(chunk_sizes) if games > 0
    ]
    n_workers = min(MANA_SIM_CHUNKS, os.cpu_count() or 4)
    with multiprocessing.Pool(n_workers) as pool:
        results = pool.map(_run_seeded_chunk, chunk_args)
    return merge_fn(results)


def validate_output(result: dict, deck_id: str) -> bool:
    """Validate required top-level keys and manaByTurn entries."""
    required_keys = [
        "metadata", "deckComposition", "manaByTurn", "mulliganStats",
        "openingHand", "commanderTiming", "colorBalance", "curveEfficiency",
        "specialMetrics", "assessment", "reliabilityMetrics", "deckHealthScore",
        "goldfish",
    ]
    for key in required_keys:
        if key not in result:
            print(f"  VALIDATION FAIL [{deck_id}]: missing key '{key}'")
            return False

    for t in range(1, NUM_TURNS + 1):
        if str(t) not in result["manaByTurn"]:
            print(f"  VALIDATION FAIL [{deck_id}]: manaByTurn missing turn {t}")
            return False

    return True


# --- What a deck's export says beside every deck's ---


MINAS_TIRITH_METHOD = (
    "Minas Tirith always enters tapped in the mana simulation, where the card enters tapped \"unless you control a "
    "legendary creature\": the simulation casts neither the commander nor any other legendary creature, so no entry "
    "check reads one. Reads low from the turn one would be out, here and in the mana and colour figures.")
# commanderTiming.method, by deck: how the mana simulation reads the commander's
# turns otherwise than the cards do. A deck that is not here publishes none.
COMMANDER_TIMING_METHOD = {
    # The numbers of LessPerCreature.assumed: write both from one measurement.
    "witherbloom-the-balancer": (
        "Her cost is an estimate: {1} less for each of Llanowar Elves, Elves of Deep Shadow and Birds of Paradise "
        "the mana simulation has cast, and for a fixed number of other creatures: none on turns 1 and 2, one on "
        "turns 3 and 4, two from turn 5 on. Those are the means of the deck's own goldfish as each of turns 1 to 7 "
        "begins (0, 0.13, 0.56, 1.15, 1.62, 1.91, 2.05), rounded, over its games in which she is not cast yet; "
        "measured on 2026-12-31. One number for every game misses the spread: as turn 4 begins 22% of the "
        "goldfish's games have none and 32% two or more. The means are measured again, with "
        "scripts/measure_witherbloom_creatures.py, after a change to the decklist or one that moves the goldfish's "
        "figures."),
    "anvil-chorus": MINAS_TIRITH_METHOD,
    "the-white-forge": MINAS_TIRITH_METHOD,
}


def titan_figures(stats: dict, games: int) -> dict:
    """The mana of the cascade engine, seven at one point of a turn."""
    ready = stats["cascade_ready_turns"]
    return {"cascadeReadiness": {
        "byTurn": {str(t): cumulative_pct(ready, t, games) for t in range(1, NUM_TURNS + 1)},
        "medianTurn": median_or_null(ready),
    }}


def hidden_legion_figures(stats: dict, games: int) -> dict:
    """The Ur-Dragon beside a changeling, her cost alone, and the changelings."""
    return {
        "engineReadiness": {
            "description": (
                "Probability that, at one point of the turn, The Ur-Dragon's cost is payable from "
                "the mana spendable then ({4}{W}{U}{B}{R}{G}, less {1} while Dragonlord's Servant "
                "and {W}{U}{B}{R}{G} while Morophon is on the battlefield) and at least one "
                "changeling is on the battlefield. The simulation does not cast The Ur-Dragon; "
                "its eminence works from the command zone and needs neither."
            ),
            "byTurn": share_by_turn(stats["engine_ready_by_turn"], games),
        },
        "urDragonCastable": {
            "description": (
                "Probability The Ur-Dragon's cost ({4}{W}{U}{B}{R}{G}, less {1} while Dragonlord's "
                "Servant and {W}{U}{B}{R}{G} while Morophon is on the battlefield) is payable at one "
                "point of the turn from the mana spendable then; the simulation does not cast it. The tap "
                "for mana that Manaweft Sliver gives each Sliver creature is counted for the creatures "
                "the simulation casts, changelings among them; the other Slivers and the tokens it never "
                "casts or makes add none (reads low)"
            ),
            "byTurn": share_by_turn(stats["ur_castable_by_turn"], games),
        },
        "changelingsInPlay": {
            "description": "Changeling cards on the battlefield at the end of each turn (median and mean across "
                           "games).",
            "byTurn": {str(t): mana_stats(stats["changelings_by_turn"][t]) for t in range(1, NUM_TURNS + 1)},
        },
    }


def verdant_tide_figures(stats: dict, games: int) -> dict:
    """A creature card for Eladamri to cast off the top of the library."""
    return {"creatureTopcast": {
        "description": "Probability of creature on top of library (Eladamri free cast)",
        "byTurn": share_by_turn(stats["creature_on_top_by_turn"], games),
    }}


# The hook of a deck with figures of its own: given the record of its mana
# simulation and the number of games, the entries that its specialMetrics hold
# beside every deck's, each with its figure ``byTurn``.
OWN_FIGURES: dict[str, Callable[[dict, int], dict[str, dict]]] = {
    "titan-convergence": titan_figures,
    "hidden-legion": hidden_legion_figures,
    "verdant-tide": verdant_tide_figures,
}


def share_by_turn(counts: Mapping[int, int], games: int) -> dict[str, float]:
    """The share of the games counted on each turn, in per cent."""
    return {str(t): pct(counts[t], games) for t in range(1, NUM_TURNS + 1)}


def color_balance(stats: dict, colors: list[str], games: int) -> dict:
    """The mana of each colour by turn, and the games with none of it."""
    turns = range(1, NUM_TURNS + 1)
    return {
        "colors": colors,
        "byTurn": {str(t): {color: {
            "median": r1(statistics.median(stats[f"{color.lower()}_by_turn"][t])),
            "mean": r1(statistics.mean(stats[f"{color.lower()}_by_turn"][t])),
        } for color in colors} for t in turns},
        "colorScrewByTurn": {str(t): {color: pct(stats[f"zero_{color.lower()}_by_turn"][t], games)
                                      for color in colors} for t in turns},
    }


def check_colours(deck_id: str, commander_name: str, metadata: dict) -> None:
    """Stop, naming the deck, where data/index.json lists other colours than
    the commander has in the card data, or the card data has no readable ones:
    the row decides which colours are published."""
    listed, own = DECKS[deck_id].colours, metadata[commander_name].get("colors")
    if not are_distinct_colours(own):
        raise ValueError(f"{deck_id}: the colors of its commander, {commander_name}, in the card data, {own!r}, are "
                         "not a list of different colours out of W, U, B, R and G")
    if set(listed) != set(own):
        raise ValueError(
            f"{deck_id}: data/index.json lists {', '.join(listed) or 'no colour'}, and its commander, "
            f"{commander_name}, is {', '.join(own) or 'colourless'} in the card data. A commander whose colour "
            "identity is wider than its own colours needs this rule widened, which is the owner's decision")


def export_deck(deck_id: str, metadata: dict) -> dict:
    """One deck's simulation.json: its mana simulation run, its figures and its
    goldfish's. The same for every deck of ``DECKS`` but for what
    ``OWN_FIGURES`` and ``COMMANDER_TIMING_METHOD`` add."""
    deck_name, colors, simulation = DECKS[deck_id]
    with open(PROJECT_ROOT / "data" / "commanders" / deck_id / "deck.json") as f:
        deck_data = json.load(f)
    commander_name = deck_data["commander"]

    decklist = simulation.build_decklist(deck_data)
    check_type_lines(decklist, commander_name, metadata)
    if fault := mana_engine_lib.type_line_fault(metadata.get(commander_name)):
        raise ValueError(f"{commander_name}: {fault}")
    check_colours(deck_id, commander_name, metadata)
    classified = simulation.classify_cards(decklist, metadata)
    avg_cmc = compute_avg_cmc(decklist, metadata)

    print(f"  Running {NUM_GAMES:,} games for {deck_name}...")
    stats = run_parallel(simulation.run_chunk, simulation.merge_stats, decklist, metadata, NUM_GAMES)
    total = NUM_GAMES

    mull = stats["mulligan_attempts"]
    cmd_by_turn = share_by_turn(stats["commander_by_turn"], total)
    commander_timing = {
        "name": commander_name,
        "cmc": int(metadata[commander_name]["cmc"]),
        "byTurn": cmd_by_turn,
        "medianTurn": median_turn_from_cumulative(cmd_by_turn),
    }
    if deck_id in COMMANDER_TIMING_METHOD:
        commander_timing["method"] = COMMANDER_TIMING_METHOD[deck_id]
    special_metrics = {
        "cascadeReadiness": None,
        "etbTapped": {str(t): pct(count, total) for t, count in stats["tapped_land_turns"].items()},
    }
    if deck_id in OWN_FIGURES:
        special_metrics.update(OWN_FIGURES[deck_id](stats, total))

    result = {
        "metadata": {
            "numGames": NUM_GAMES,
            "numTurns": NUM_TURNS,
            "generatedAt": str(date.today()),
        },
        "deckComposition": {
            "totalCards": len(decklist),
            "lands": len(classified["lands"]),
            "rocks": len(classified["rocks"]),
            "spells": len(classified["spells"]),
            "avgCmc": r1(avg_cmc),
        },
        "manaByTurn": {str(t): mana_stats(stats["mana_by_turn"][t]) for t in range(1, NUM_TURNS + 1)},
        "mulliganStats": {
            "keptFirst": pct(mull.get(0, 0), total),
            "freeMulligan": pct(mull.get(1, 0), total),
            "paidMulligan": paid_mulligan_pct(mull, total),
        },
        "openingHand": {"landDistribution": {
            str(n): pct(stats["hand_land_counts"][n], total) for n in range(8)
            if stats["hand_land_counts"].get(n, 0) > 0}},
        "commanderTiming": commander_timing,
        "colorBalance": color_balance(stats, colors, total) if colors else None,
        "curveEfficiency": {
            "castableByTurn": share_by_turn(stats["castable_spell_by_turn"], total),
            "curveOutRate": pct(stats["curve_out_games"], total),
        },
        "specialMetrics": special_metrics,
        "assessment": {},
    }
    # Games by mana total each turn: the mana label and threat density read
    # the whole distribution, not the median.
    mana_counts = {t: Counter(stats["mana_by_turn"][t]) for t in range(1, NUM_TURNS + 1)}
    result["assessment"] = derive_assessment(result, mana_counts)
    return enrich_result(
        result=result,
        deck_id=deck_id,
        deck_data=deck_data,
        decklist=decklist,
        metadata=metadata,
        commander_name=commander_name,
        colors=colors,
        mana_counts=mana_counts,
    )


# --- Main ---


def resolve_decks(deck_ids: list[str] | None) -> list[str]:
    """The ids of the selected decks, all with none selected, in the order of
    ``DECKS``."""
    return [deck_id for deck_id in DECKS if not deck_ids or deck_id in deck_ids]


def output_path_for(deck_id: str, output_dir: Path | None) -> Path:
    """Resolve output path for a deck export."""
    if output_dir is None:
        return PROJECT_ROOT / "data" / "commanders" / deck_id / "simulation.json"
    return output_dir / deck_id / "simulation.json"


def export_selected_decks(metadata: dict, selected_decks: list[str], output_dir: Path | None) -> int:
    """Export selected decks. Return number of failures."""
    failures = 0

    for deck_id in selected_decks:
        deck_name = DECKS[deck_id].name
        try:
            print(f"[{deck_name}]")
            result = export_deck(deck_id, metadata)

            if not validate_output(result, deck_id):
                print(f"  SKIPPED: validation failed\n")
                failures += 1
                continue

            out_path = output_path_for(deck_id, output_dir)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            with open(out_path, "w") as f:
                json.dump(result, f, indent=2)
            print(f"  Written: {out_path}")
            print(f"  Size: {out_path.stat().st_size / 1024:.1f} KB\n")

        except Exception:
            failures += 1
            print(f"  ERROR processing {deck_name}:")
            traceback.print_exc()
            print()

    return failures


def main():
    global NUM_GAMES, GOLDFISH_GAMES

    parser = argparse.ArgumentParser(
        description="Export mana simulation results as JSON")
    parser.add_argument(
        "--deck",
        dest="deck_ids",
        action="append",
        choices=sorted(DECKS),
        help="Export only the specified deck id. Repeat to select multiple decks.",
    )
    parser.add_argument(
        "--games",
        type=int,
        default=NUM_GAMES,
        help=f"Monte Carlo games per deck (default: {NUM_GAMES})",
    )
    parser.add_argument(
        "--goldfish-games",
        type=int,
        default=GOLDFISH_GAMES,
        help=f"Goldfish games per deck (default: {GOLDFISH_GAMES})",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        help="Optional base directory for outputs; writes {output-dir}/{deck-id}/simulation.json",
    )
    args = parser.parse_args()

    if args.games <= 0:
        parser.error("--games must be > 0")
    if args.goldfish_games <= 0:
        parser.error("--goldfish-games must be > 0")

    NUM_GAMES = args.games
    GOLDFISH_GAMES = args.goldfish_games
    selected_decks = resolve_decks(args.deck_ids)

    with open(METADATA_FILE) as f:
        metadata = json.load(f)

    print(f"Loaded card metadata ({len(metadata)} cards)")
    print(f"Exporting simulation results for {len(selected_decks)} decks...")
    print(f"  Mana sim games: {NUM_GAMES:,}")
    print(f"  Goldfish games: {GOLDFISH_GAMES:,}")
    if args.output_dir:
        print(f"  Output dir: {args.output_dir}")
    print()

    failures = export_selected_decks(metadata, selected_decks, args.output_dir)

    if failures:
        print(f"Done with {failures} failure(s).")
        raise SystemExit(1)

    print("Done.")


if __name__ == "__main__":
    main()
