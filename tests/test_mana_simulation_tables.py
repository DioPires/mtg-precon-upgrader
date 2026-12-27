"""The per-deck mana modules name only cards in their deck.

Each ``scripts/mana_simulation_{deck}.py`` keeps tables keyed by card name
(rocks, dorks, ramp, land colours, tapped lands, cast-order lists, engine
payoffs) and code that tests a card name; anvil-chorus's, broodfire-hatchery's,
hidden-legion's and stampede-acres's each hold one, the ``DECK`` declaration, played by
``scripts/mana_engine_lib.py``, which names no card
(tests/test_mana_engine_lib.py). An entry for a card the deck no
longer runs is dead: nothing reads it, and it reads as if the card were still
modeled. This guard reads every string constant in a module's code that is a
card name and fails, naming the module, the table (the top-level assignment or
function holding it) and the card, when that card is not in the deck: neither
its commander nor a decklist card (a face of a two-faced card counts as the
card). No deck has a partner.

What it reads as a card name: a name in data/card-metadata.json, or a face of
one. That file keeps every card it ever held (its fetch script removes no
name), so a card cut from a deck from now on stays readable. Not read:
comments and docstrings; names built at runtime; basic land names (they double
as land types: "Swamp" in a Swamp-typed table); and a card the file never
held. The last covered 5 of the 39 cards the 2026-12-02 cleanup removed
(Cursed Mirror, Wood Elves, Wight of the Reliquary, Mistveil Plains, Wild
Ride), found by the same read against the Scryfall mirror.

The second guard (ManaModuleReadsTheHandReadTableTests, the mana-table fix's
step 4) plays each module's land and mana cards in fixed games and compares
its record with the hand-read mana table; its notes are above it.
"""

import ast
import dataclasses
import importlib
import json
import re
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
BASICS = {"Plains", "Island", "Swamp", "Mountain", "Forest", "Wastes", "Snow-Covered Plains",
          "Snow-Covered Island", "Snow-Covered Swamp", "Snow-Covered Mountain", "Snow-Covered Forest"}


def card_names() -> set:
    """The names this guard reads as cards: card-metadata.json's, and each face
    of a two-faced one."""
    names = set(json.loads((ROOT / "data" / "card-metadata.json").read_text()))
    return names | {face for name in names for face in name.split(" // ")}


def module_card_strings(source: str, names: set) -> list:
    """(table, line, card) for each string constant in the module's code (not
    a docstring) that is a card name, a basic land name excepted; the table is
    the top-level assignment or function that holds it."""
    tree = ast.parse(source)
    docstrings = {id(node.body[0].value) for node in ast.walk(tree)
                  if isinstance(node, (ast.Module, ast.FunctionDef, ast.ClassDef))
                  and ast.get_docstring(node, clean=False) is not None}
    found = []
    for node in tree.body:
        if isinstance(node, ast.Assign):
            table = ", ".join(target.id for target in node.targets if isinstance(target, ast.Name)) or "assignment"
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            table = node.target.id
        elif isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            table = f"{node.name}()"
        else:
            table = type(node).__name__
        for sub in ast.walk(node):
            if (isinstance(sub, ast.Constant) and isinstance(sub.value, str) and id(sub) not in docstrings
                    and sub.value in names and sub.value not in BASICS):
                found.append((table, sub.lineno, sub.value))
    return found


def deck_cards(deck: dict) -> set:
    """The deck's cards: commander and decklist, each face too."""
    cards = {deck["commander"]} | {entry["name"] for entry in deck["decklist"]}
    return cards | {face for name in cards for face in name.split(" // ")}


class ManaModuleTablesNameDeckCardsTests(unittest.TestCase):

    def test_every_card_a_mana_module_names_is_in_its_deck(self):
        names = card_names()
        modules = sorted((ROOT / "scripts").glob("mana_simulation_*.py"))
        self.assertGreater(len(modules), 0)
        problems = []
        for path in modules:
            deck_id = path.stem.removeprefix("mana_simulation_").replace("_", "-")
            deck = json.loads((ROOT / "data" / "commanders" / deck_id / "deck.json").read_text())
            in_deck = deck_cards(deck)
            problems += [f"{path.name}: {table} (line {line}) names {card}, not in {deck_id}"
                         for table, line, card in module_card_strings(path.read_text(), names)
                         if card not in in_deck]
        self.assertEqual(problems, [])

    def test_the_guard_names_a_card_outside_the_deck(self):
        # A module's table naming a card in card-metadata.json (Sol Ring), the
        # face of a two-faced card the deck runs, the back face of one it
        # does not run (a face the file holds only inside the card's full
        # name), a basic land, and a docstring that is exactly a card name:
        # only the cards the deck does not run are reported, each with its
        # table, and never the docstring.
        names = card_names()
        held = set(json.loads((ROOT / "data" / "card-metadata.json").read_text()))
        two_faced = sorted(name for name in held if " // " in name)
        face = two_faced[0].split(" // ")[0]
        cut_face = next(name.split(" // ")[1] for name in two_faced[1:] if name.split(" // ")[1] not in held)
        source = ('"""Sol Ring"""\n'
                  f'ROCK_DEFS = {{"Sol Ring": 1, {face!r}: 1}}\n'
                  f'LANDS = {{{cut_face!r}, "Swamp"}}\n'
                  'def priority():\n    return ["Sol Ring"]\n')
        found = module_card_strings(source, names)
        deck = {"commander": "Probe Commander", "decklist": [{"name": f"{face} // Probe Back"}]}
        self.assertEqual([(table, line, card) for table, line, card in found if card not in deck_cards(deck)],
                         [("ROCK_DEFS", 2, "Sol Ring"), ("LANDS", 3, cut_face), ("priority()", 5, "Sol Ring")])


# --- The mana-table guard (mana-table fix, step 4, owner-approved 2026-11-30) ---
#
# Every land and mana card of a deck against the hand-read mana table
# (tests/fixtures/goldfish_mana.json), through its module's whole simulation
# run (_run_chunk, the function the exporter calls) with the shuffle pinned.
# The guard plays fixed games and compares, per probe, selected figures of the
# module's record with the same figures read off the table: the total mana of
# each turn the probe reads, the colours of one of those turns (both turns a
# cast probe reads; per colour it reports, how many of those mana can be that
# colour), and the tapped-land-
# drop figure where the probe reads one (the list below names each probe's
# turns). A cast probe casts its card on the turn of its mana value (a
# zero-mana card on turn 1); a card the module never casts (The Great Henge,
# in five decks) is still presented, and its difference is listed in
# ACCEPTED_DIFFERENCES. The colours and the
# tapped figure compared are declared per deck (MODULE_CHANNELS), not taken
# from the module's result, so a colour the module reports outside the
# commander's is compared too. Fillers are a made-up
# colourless sorcery of mana value 15, which no module casts (on the boards
# that say so, a sorcery of the deck's colours, of the same mana value;
# white in titan-convergence, which has none).
#
# Probes, each a card in its deck:
# - "drop": a land as the first land drop on an empty battlefield: turns 1, 2
#   and 3, the colours of turn 2 and the tapped-land-drop figure of turn 1.
# - "second" and "third": a land drawn and played on turn 2 after one basic
#   and on turn 3 after two: its turn and the next, the colours of the next
#   (and the tapped-land-drop figure of turn 2, which the modules keep for
#   turns 1 and 2 only).
# - "fourth": a land drawn and played on turn 4 after three basics: turns 4
#   and 5, the colours of turn 5.
# - "fetch:<land>" and "fetch:<land>@4": a fetch land whose library holds only
#   <land>: on turn 1 (turns 1, 2, the colours of turn 2, the tapped figure of
#   turn 1) and on turn 4 after three basics (turns 4 and 5).
# - "search": a land with a search ability ("fetch" in the table), played on
#   turn 4 after three basics with its finds in the library: turns 4, 5, 6.
# - "cast": a non-land card of the table (a note-only one included) with
#   mana value M, cast on turn c = max(M, 1) from basics that pay its colours
#   (on turn 1 the hand's two lands are the same basic, so the module's choice
#   of which to play cannot move turn 1's colours), a land drop each turn up
#   to c + 1: turns c (read at its points, below) and c + 1, the colours of
#   both, and turn c + 2 when it searches for lands (its finds in the
#   library); the turns past the modules' last (NUM_TURNS, 10) are left out,
#   and a card is cast only when two turns are left to read (mana value 9 at
#   most: The Great Henge on turns 9 and 10).
# - "after <land>": a land whose mana is the colours other lands could
#   produce (Reflecting Pool), drawn and played on turn 2 after each other land
#   of the deck played on turn 1: turns 2 and 3, the colours of turn 3 and the
#   tapped-land-drop figure of turn 2.
# - EXTRA_BOARDS: named boards for single cards (a land after given lands, a
#   card cast with given lands or a coloured card in hand, or drawn and cast
#   a turn later with a land left unspent: "spare"), where the probes
#   above cannot show a card's mana or a kept reading; the table's reading of
#   each is pinned to a value worked from the card's text
#   (EXTRA_BOARD_READINGS).
#
# The guard does not see: a card cast after turn 9, the commander's own
# mana, a land beside other non-basic lands (except on EXTRA_BOARDS and
# Reflecting Pool's boards), creature cards the probe does not supply, and
# mana a spell cast after the card makes (Birgi), nor the cast turn of a card
# a module casts for less than its printed cost (the probe reads the turn of
# the printed mana value, a later turn than the module's) or, though it casts
# it in other games, never casts on the probe's game (CAST_TURN_NOT_OBSERVED
# names each; the turns the probe reads are compared). A cast probe supplies the
# creature it casts (an Elf, Llanowar Elves among them, or a legendary
# creature such as Dionus, Elvish Archdruid); a land probe supplies no
# separate creature card, but a land that is itself a creature (eternal-
# harvest's Dryad Arbor) and a commander the module casts by itself
# (tidal-legion's Namor the Sub-Mariner, cast on turn 3 off three Islands)
# can be on the board.
#
# How a turn is read off the table: the mana the permanents on the
# battlefield make that turn, a land that entered tapped making nothing on
# its turn, one-shot and landfall mana counted on the turn it is made. The
# turn a cast probe casts its card is read as the modules read a turn
# (spendable mana, 2026-12-21: the highest point of the turn): at two points,
# the turn's lands before the cast (point 0) and the board once the card is
# paid for (its cost, and its search's when used that turn, paid from those
# lands in play order, one mana each; the card and what it brings in beside
# them), the total and each colour at its own highest of the two; every
# other turn is read with all its permanents untapped. On the cast turn two
# readings come from the card's text, not the table: an Aura whose mana comes
# from tapping the land it enchants (Utopia Sprawl) adds nothing unless a land
# of that type is left untapped, and a noncreature card whose mana ability
# costs mana (a Signet's "{1}, {T}: Add {B}{R}.") makes its printed mana from
# that many lands left unspent, nothing when none is left. Each table field
# reads as its _about defines it; a board term
# that makes more mana replaces the card's own mana, one of equal size and one
# mana joins its colours (the goldfish's reading, M4 and M5). The rules the
# table leaves to the goldfish: a Pathway enters as the face that adds a
# commander colour the other lands lack, the front face on a tie; a land
# whose entering trigger sacrifices other lands (Lotus Field) is held until
# it has that many to sacrifice, one that must sacrifice them as it would
# enter (Scorched Ruins) goes to the graveyard without them, one that returns
# a land to the hand returns another land if there is one, else itself; a
# land creature's mana waits a turn; a search ability is used on the first
# turn the other lands pay for it (a creature's {T} the turn after it
# entered); "behold an Elf" is never met on a land's board (its hand holds
# fillers and no Elf is supplied); "a legendary creature" is always read
# unmet, though a module may cast its commander by itself (tidal-legion's
# Rivendell, in ACCEPTED_DIFFERENCES); an imprint exiles a filler
# when the filler qualifies (Ugin's Labyrinth: a colourless card of mana
# value 7 or more) and Chrome Mox's exiled filler gives its colours (none for
# the colourless filler, which then gives no mana); what a land "could
# produce" (Reflecting Pool) ignores the activation conditions of the other
# lands' abilities (CR 106.7).
#
# A difference is a failure unless ACCEPTED_DIFFERENCES names its deck and
# card with the module's reading and its reason; every probe of that card must
# then read as the accepted reading says. An accepted difference that no
# longer differs, or names a card no probe reads, fails too. Each card the
# table gives mana to (MANA_KEYS) must have a probe whose table reading
# changes when that mana is taken away, or be listed in NOT_PROBED with its
# reason; a listed card that a probe shows, or that left the deck, fails.
# KEPT_NOT_PROBED lists the kept readings no probe can tell from the
# table's (not checked). No probe tells mana "of any one color" from as much
# mana of any colours: one_colour_misreadings compares that word of the table
# with the declaration of each deck played by mana_engine_lib; a module with
# tables of its own is not compared.

TABLE_FIXTURE = ROOT / "tests" / "fixtures" / "goldfish_mana.json"
GUARD_FILLER = "Guard Filler"


def coloured_filler(colours: frozenset) -> str:
    """A filler of the deck's colours (white in a colourless deck), which the
    modules' cost parsers read: no imprint that wants a colourless card takes
    it, and Chrome Mox's takes it for its colours."""
    return "Guard Filler (" + ("".join(c for c in "WUBRG" if c in colours) or "W") + ")"


# The table fields that give a card mana (or lands): a card with any of them
# is probed where its mana shows, or listed in NOT_PROBED.
MANA_KEYS = {"mana", "once", "board", "faces", "landfall", "onCast", "landGrant", "eachLandIs", "imprint",
             "ramp", "fetch", "crack", "turns"}
BASIC_TYPES = {"Plains": "W", "Island": "U", "Swamp": "B", "Mountain": "R", "Forest": "G"}


def guard_inputs():
    """(table, metadata with the filler, deck colours by deck id)."""
    table = json.loads(TABLE_FIXTURE.read_text())
    table.pop("_about")
    metadata = json.loads((ROOT / "data" / "card-metadata.json").read_text())
    metadata[GUARD_FILLER] = {"type_line": "Sorcery", "mana_cost": "{15}", "cmc": 15.0, "colors": [],
                              "oracle_text": "", "power": None, "toughness": None}
    index = json.loads((ROOT / "data" / "index.json").read_text())
    colours = {entry["id"]: frozenset(entry["colors"]) for entry in index["commanders"]}
    for deck_colours in colours.values():
        name = coloured_filler(deck_colours)
        pips = name[len("Guard Filler ("):-1]
        metadata[name] = {"type_line": "Sorcery", "mana_cost": "{%d}" % (15 - len(pips)) + "".join(
            "{%s}" % c for c in pips), "cmc": 15.0, "colors": list(pips), "oracle_text": "", "power": None,
            "toughness": None}
    return table, metadata, colours


def pinned_run(sim, seven: list, rest: list, metadata: dict) -> dict:
    """One game of the module's run, the shuffle pinned: ``seven`` is the
    opening hand, ``rest`` the library, drawn from its end."""
    order = list(rest) + list(seven)

    def pinned(cards):
        cards[:] = order

    original = sim.random.shuffle
    sim.random.shuffle = pinned
    try:
        return sim._run_chunk((list(order), metadata, 1))
    finally:
        sim.random.shuffle = original


class TableReader:
    """A deck's cards read off the hand-read table, on a given board."""

    def __init__(self, table: dict, metadata: dict, cmd: frozenset):
        self.table, self.metadata, self.cmd = table, metadata, cmd

    def spec(self, name: str) -> dict:
        return self.table.get(name, {})

    def resolve(self, text: str) -> frozenset:
        """A table atom ('cmd', 'C+cmd', 'BGC') as a set of colours."""
        out = set()
        for part in text.split("+"):
            out |= self.cmd if part == "cmd" else set(part)
        return frozenset(out)

    def face(self, name: str) -> str:
        """The type line of the face the card is played as: a land's land face."""
        meta = self.metadata[name]
        front = meta["type_line"].split(" // ")[0]
        if "Land" not in front and "Land" in (meta.get("back_face") or {}).get("type_line", ""):
            return meta["back_face"]["type_line"]
        if "Land" not in front and " // " in meta["type_line"] and "Land" in meta["type_line"].split(" // ")[1] \
                and "entry" in self.spec(name):
            return meta["type_line"].split(" // ")[1]
        return front

    def types(self, name: str, board: list) -> set:
        """Its type words and subtypes, with the land types a land on the
        board gives every land (eachLandIs)."""
        line = self.face(name)
        words = set(line.replace("—", " ").split())
        if "Land" in words:
            words |= {self.spec(p["name"]).get("eachLandIs") for p in board} - {None}
        return words

    def is_land(self, name: str) -> bool:
        return "Land" in self.face(name).split()

    def condition(self, test: list, me: dict, board: list) -> bool:
        kind = test[0]
        if kind == "anyType":
            wanted = set(test[1].split("|"))
            return any(wanted & self.types(p["name"], board) for p in board if self.is_land(p["name"]))
        if kind == "atLeast":
            word, n = test[1], int(test[2])
            return sum(1 for p in board if word in self.types(p["name"], board)) >= n
        if kind == "landTypes":
            present = set().union(*(self.types(p["name"], board) for p in board if self.is_land(p["name"])))
            return set(test[1].split("|")) <= present
        raise AssertionError(f"guard: board test {test} is not read")

    def term(self, text: str, atoms: list, me: dict, board: list, could: bool = False) -> list:
        """One board term on ``atoms``. With ``could``, a gate is read as met:
        what a land could produce ignores its activation conditions (the
        modules' reading of Reflecting Pool)."""
        parts = text.split(":")
        kind = parts[0]
        if kind == "landColors":
            colours = frozenset().union(*(
                a for p in board if p is not me and self.is_land(p["name"])
                and "landColors" not in self.spec(p["name"]).get("board", [])
                for a in self.atoms(p, board, could=True)))
            candidate = [colours] if colours else []
        elif kind == "gate":
            atom_text = parts[-1]
            if not could and not self.condition(parts[1:-1], me, board):
                return atoms
            candidate = [self.resolve(a) for a in atom_text.split(",")]
        elif kind == "count":
            if parts[1] == "devotion":
                candidate = []  # no permanent with a coloured mana cost is counted on these boards
            else:
                word, colours, cost = parts[2], self.resolve(parts[3]), int(parts[4])
                if len(parts) > 5 and not self.condition(parts[5:], me, board):
                    return atoms
                count = sum(1 for p in board if word in self.types(p["name"], board))
                candidate = [colours] * (count - cost)
        elif kind == "vivid":
            colours = set().union(*(self.metadata[p["name"]].get("colors", []) for p in board))
            candidate = [frozenset({c}) for c in "WUBRG" if c in colours]
        elif kind == "legendColors":
            candidate = []  # no legendary permanent with a colour on these boards
        elif kind == "extra":
            return atoms  # read by board_atoms
        else:
            raise AssertionError(f"guard: board term {text} is not read")
        if len(candidate) > len(atoms):
            return candidate
        if len(candidate) == len(atoms) == 1:
            return [atoms[0] | candidate[0]]
        return atoms

    def atoms(self, me: dict, board: list, could: bool = False) -> list:
        """The lasting mana one permanent makes on the board."""
        spec = self.spec(me["name"])
        if me.get("face") is not None:
            atoms = [self.resolve(a) for a in spec["faces"][me["face"]]]
        else:
            atoms = [self.resolve(a) for a in spec.get("mana", [])]
        if me.get("imprinted"):
            rule = spec["imprint"]["atoms"]
            if rule == "colors":
                # One mana of the exiled card's colours; none for a colourless card.
                atoms = [frozenset(me["imprinted"])] if me["imprinted"] is not True else []
            else:
                atoms = [self.resolve(a) for a in rule]
        for text in spec.get("board", []):
            atoms = self.term(text, atoms, me, board, could)
        if self.is_land(me["name"]):
            for grant in {self.spec(p["name"]).get("landGrant") for p in board} - {None}:
                candidate = [self.resolve(grant)]
                if len(candidate) > len(atoms):
                    atoms = candidate
                elif len(atoms) == 1:
                    atoms = [atoms[0] | candidate[0]]
        return atoms

    def board_atoms(self, board: list) -> list:
        """The mana the battlefield makes: each untapped permanent whose mana
        is online, with the extras a permanent adds (Crypt Ghast, Forsaken
        Monument), and the turn's one-shot mana."""
        out = []
        for p in board:
            if p.get("tapped") or p.get("offline"):
                continue
            out += self.atoms(p, board)
        for owner in board:
            if owner.get("offline"):
                continue
            for text in self.spec(owner["name"]).get("board", []):
                parts = text.split(":")
                if parts[0] != "extra":
                    continue
                colours = self.resolve(parts[2])
                if parts[1] == "swampsTapped":
                    out += [colours for p in board if not p.get("tapped") and self.is_land(p["name"])
                            and "Swamp" in self.types(p["name"], board)]
                elif parts[1] == "colorlessSources":
                    out += [colours for p in board if p is not owner and not p.get("tapped")
                            and any("C" in a for a in self.atoms(p, board))]
                elif parts[1] == "creatureSources":
                    out += [colours for p in board if not p.get("tapped") and not p.get("offline")
                            and "Creature" in self.types(p["name"], board) and self.atoms(p, board)]
                else:
                    raise AssertionError(f"guard: extra {text} is not read")
                # Its own sources (Badgermole Cub's earthbent land, a land
                # creature tapped for mana), as the goldfish reads the count.
                out += [colours] * (int(parts[3]) if len(parts) > 3 else 0)
        for p in board:
            out += p.get("once", [])
        return out

    def enters_tapped(self, name: str, others: list, hand: list) -> bool:
        entry = self.spec(name).get("entry", "untapped")
        kind, _, arg = entry.partition(":")
        lands = [p for p in others if self.is_land(p["name"])]
        if kind in ("untapped", "tapped"):
            return kind == "tapped"
        if kind == "otherLandsAtMost":
            return len(lands) > int(arg)
        if kind == "otherLandsAtLeast":
            return len(lands) < int(arg)
        if kind == "basicsAtLeast":
            return sum(1 for p in lands if "Basic" in self.types(p["name"], others)) < int(arg)
        if kind == "anyType":
            return not any(set(arg.split("|")) & self.types(p["name"], others) for p in lands)
        if kind == "otherTypeAtLeast":
            land_type, n = arg.split(":")
            return sum(1 for p in lands if land_type in self.types(p["name"], others)) < int(n)
        if kind == "reveal":
            return not any(set(arg.split("|")) & set(self.metadata[c]["type_line"].replace("—", " ").split())
                           for c in hand)
        if kind == "legendaryCreature":
            return True  # read unmet: the guard supplies no legendary creature beside a land
        raise AssertionError(f"guard: entry {entry} is not read")

    def entered(self, name: str, others: list, hand: list) -> dict:
        """The permanent a land drop puts onto the battlefield beside ``others``."""
        spec = self.spec(name)
        me = {"name": name, "tapped": self.enters_tapped(name, others, hand)}
        if "faces" in spec:
            lacking = self.cmd - set().union(*(a for p in others for a in self.atoms(p, others)))
            adds = [bool(set().union(*(self.resolve(a) for a in face)) & lacking) for face in spec["faces"]]
            me["face"] = 1 if adds[1] and not adds[0] else 0
        if "imprint" in spec:
            rule = spec["imprint"]
            me["imprinted"] = next((set(self.metadata[c].get("colors") or ()) or True
                                    for c in hand if self.imprintable(c, rule)), False)
        if "Creature" in self.face(name):
            me["sick"] = True
        return me

    def imprintable(self, card: str, rule: dict) -> bool:
        meta = self.metadata[card]
        if rule.get("colorless") and meta.get("colors"):
            return False
        if rule.get("nonartifact") and "Artifact" in meta["type_line"]:
            return False
        if rule.get("nonland") and "Land" in meta["type_line"]:
            return False
        return meta.get("cmc", 0) >= rule.get("minValue", 0)


def turn_reading(reader: TableReader, board: list, keys: list) -> tuple:
    atoms = reader.board_atoms(board)
    return (len(atoms),) + tuple(sum(1 for a in atoms if colour in a) for colour in keys)


def spendable_reading(reader: TableReader, before: list, after: list, keys: list) -> tuple:
    """A turn with a cast, read as the modules read it (spendable mana): the
    board before the cast (point 0) and the board after it is paid for (its
    payers tapped, the card and what it brings in), the total and each colour
    at their own highest of the two points."""
    return tuple(max(a, b) for a, b in zip(turn_reading(reader, before, keys), turn_reading(reader, after, keys)))


def mana_paid(cost: str) -> int:
    """The mana a printed cost takes from the pool: its generic number and
    one for each coloured, hybrid or {C} symbol; {X} at 0 and a Phyrexian
    symbol (paid with 2 life) take none."""
    paid = 0
    for symbol in re.findall(r"\{([^}]+)\}", cost):
        if "/P" in symbol or symbol == "X":
            continue
        paid += int(symbol) if symbol.isdigit() else 1
    return paid


def deck_basics(deck: dict, metadata: dict) -> list:
    """The deck's basic lands, sorted."""
    return sorted({e["name"] for e in deck["decklist"] if "Basic" in metadata[e["name"]]["type_line"]})


def basic_of(colour: str, basics: list, metadata: dict):
    """The deck's basic land that makes ``colour``; None if it has none."""
    for name in basics:
        words = set(metadata[name]["type_line"].replace("—", " ").split())
        if any(BASIC_TYPES.get(w) == colour for w in words) or (colour == "C" and "Wastes" in name):
            return name
    return None


def fill(cards: list, size: int, filler: str = GUARD_FILLER) -> list:
    return list(cards) + [filler] * (size - len(cards))


def library(draws: dict, bottom: list = (), size: int = 14, filler: str = GUARD_FILLER) -> list:
    """A library whose turn-t draw is draws[t] (a filler otherwise), with
    ``bottom`` under it (a search finds them; never drawn in ten turns)."""
    rest = [filler] * size
    for t, card in draws.items():
        rest[-t] = card
    return list(bottom) + rest


# What each module's run records, read off its result (its *_by_turn and
# tapped_land_turns keys): the colours it reports, each compared with the
# table's count of that colour (a colour outside the commander's included),
# and whether it records the tapped land drop.
MODULE_CHANNELS = {
    "anvil-chorus": ("W", True), "broodfire-hatchery": ("WUBRG", True), "chain-ignition": ("UR", True),
    "creeping-corruption": ("WUBG", True), "eternal-agony": ("BR", True), "eternal-harvest": ("BG", True),
    "exponential-growth": ("UG", True), "gathering-shadow": ("UBR", True), "hidden-legion": ("WUBRG", True),
    "hoard-and-bleed": ("BR", True), "perpetual-bloom": ("WUBRG", True), "scorched-orbit": ("WUBRG", True),
    "stampede-acres": ("WUBRG", True), "the-white-forge": ("W", True), "tidal-legion": ("U", True),
    "titan-convergence": ("", False), "verdant-tide": ("G", True), "witherbloom-the-balancer": ("BG", True),
    "zada-hedron-grinder": ("R", True),
}


class DeckGuard:
    """One deck's probes: (probe, card) → (the module's reading, the table's)."""

    def __init__(self, deck_id: str, sim, table: dict, metadata: dict, cmd: frozenset):
        self.deck_id, self.sim, self.metadata = deck_id, sim, metadata
        self.deck = json.loads((ROOT / "data" / "commanders" / deck_id / "deck.json").read_text())
        self.reader = TableReader(table, metadata, cmd)
        self.basics = deck_basics(self.deck, metadata)
        self.cards = sorted({e["name"] for e in self.deck["decklist"]})
        self.keys = None
        self.flag = None

    # -- the module's side --

    def run(self, seven: list, rest: list) -> dict:
        stats = pinned_run(self.sim, seven, rest, self.metadata)
        if self.keys is None:
            colours, self.flag = MODULE_CHANNELS[self.deck_id]
            self.keys = list(colours)
            reported = ("".join(c.upper() for c in "wubrg" if f"{c}_by_turn" in stats),
                        "tapped_land_turns" in stats)
            assert reported == MODULE_CHANNELS[self.deck_id], (
                f"guard: {self.deck_id}'s module reports {reported}, MODULE_CHANNELS says "
                f"{MODULE_CHANNELS[self.deck_id]}")
        return stats

    def got(self, stats: dict, totals: tuple, colours_at, flag_at=None) -> tuple:
        """``colours_at``: the turn whose colours are read, or a tuple of them."""
        out = tuple(stats["mana_by_turn"][t][0] for t in totals)
        for t in (colours_at if isinstance(colours_at, tuple) else (colours_at,)):
            out += tuple(stats[f"{c.lower()}_by_turn"][t][0] for c in self.keys)
        if flag_at is not None and self.flag:
            out += (stats["tapped_land_turns"][flag_at],)
        return out

    def want(self, boards: dict, totals: tuple, colours_at, flag=None, spent: dict = None) -> tuple:
        """The table's reading of ``boards``; a turn in ``spent`` (turn ->
        the board after the turn's cast is paid for) is read at its two
        points: the board before the cast and that one, each figure at its
        own highest (spendable_reading)."""
        spent = spent or {}

        def reading(t, keys):
            if t in spent:
                return spendable_reading(self.reader, spent[t][0], spent[t][1], keys)
            return turn_reading(self.reader, boards[t], keys)
        out = tuple(reading(t, [])[0] for t in totals)
        for t in (colours_at if isinstance(colours_at, tuple) else (colours_at,)):
            out += reading(t, self.keys)[1:]
        if flag is not None and self.flag:
            out += (int(flag),)
        return out

    # -- boards read off the table --

    def basic_permanents(self, names: list) -> list:
        return [{"name": n, "tapped": False} for n in names]

    @staticmethod
    def settle(board: list) -> list:
        """The same permanents on a later turn: untapped, online."""
        return [dict(p, tapped=False, sick=False, offline=False) for p in board]

    def online(self, board: list) -> list:
        """A land creature's mana waits a turn."""
        return [dict(p, offline=bool(p.get("sick"))) for p in board]

    def land_turns(self, land: str, others: list, entry_turn: int, last: int, hand: list,
                   finds: list = ()) -> tuple:
        """Boards from ``entry_turn`` to ``last`` after a land drop of
        ``land`` beside ``others``, and the entry state of the land the drop
        put there (None when it put none)."""
        spec = self.reader.spec(land)
        boards, flag = {}, None
        if spec.get("neverPlayed"):
            board = list(others)
            return {t: board for t in range(entry_turn, last + 1)}, None
        cost = spec.get("entryCost")
        if cost:
            if cost["now"]:
                if len(others) < cost["count"]:
                    return {t: list(others) for t in range(entry_turn, last + 1)}, None
                kept = others[cost["count"]:]
                me = self.reader.entered(land, kept, hand)
                board = kept + [me]
                boards[entry_turn] = self.online(board)
                for t in range(entry_turn + 1, last + 1):
                    boards[t] = self.settle(board)
                return boards, me["tapped"]
            # The lands its entering trigger takes are tapped for mana first:
            # their mana counts on its turn.
            if cost["toHand"]:
                me = self.reader.entered(land, others, hand)
                if not others:
                    return {t: [] for t in range(entry_turn, last + 1)}, me["tapped"]
                boards[entry_turn] = self.online(list(others) + [me])
                for t in range(entry_turn + 1, last + 1):
                    boards[t] = self.settle(others + [me])  # the returned land is the next drop
                return boards, me["tapped"]
            if len(others) < cost["count"]:
                return {t: list(others) for t in range(entry_turn, last + 1)}, None
            me = self.reader.entered(land, others, hand)
            kept = others[cost["count"]:]
            boards[entry_turn] = self.online(list(others) + [me])
            for t in range(entry_turn + 1, last + 1):
                boards[t] = self.settle(kept + [me])
            return boards, me["tapped"]
        crack = spec.get("crack")
        if crack:
            found = [f for f in finds if self.legal_find(f, crack)]
            if not found:
                board = list(others) if crack.get("onEntry") else list(others) + [{"name": land}]
                return {t: board for t in range(entry_turn, last + 1)}, None if crack.get("onEntry") else False
            target = found[0]
            me = self.reader.entered(target, others, hand)
            tapped = crack["tapped"] or me["tapped"]
            untap = crack.get("untapIf") or ""
            if untap.startswith("landsAtLeast:") and len(others) + 1 >= int(untap.split(":")[1]):
                tapped = False
            me["tapped"] = tapped
            board = list(others) + [me]
            boards[entry_turn] = self.online(board)
            for t in range(entry_turn + 1, last + 1):
                boards[t] = self.settle(board)
            return boards, tapped
        me = self.reader.entered(land, others, hand)
        board = list(others) + [me]
        boards[entry_turn] = self.online(board)
        turns = spec.get("turns")
        for t in range(entry_turn + 1, last + 1):
            if turns and t >= entry_turn + turns:
                boards[t] = self.settle(others)
            else:
                boards[t] = self.settle(board)
        search = spec.get("fetch")
        if search and finds:
            for t in range(entry_turn, last + 1):
                untapped = t > entry_turn or not me["tapped"]
                if untapped and len(others) >= search["cost"]:
                    got = [{"name": f} for f in finds[:search["count"]]]
                    for p in got:
                        p["tapped"] = search["tapped"] or self.reader.enters_tapped(p["name"], others, hand)
                    boards[t] = self.online(list(others) + got)
                    for later in range(t + 1, last + 1):
                        boards[later] = self.settle(list(others) + got)
                    break
        return boards, me["tapped"]

    def legal_find(self, name: str, rule: dict) -> bool:
        words = self.reader.types(name, [])
        if rule["basic"] and "Basic" not in words:
            return False
        return not rule["types"] or bool(set(rule["types"].split("|")) & words)

    # -- probes --

    def probes(self) -> dict:
        out = {}
        lands = [c for c in self.cards if c in self.reader.table and self.reader.is_land(c)]
        for land in lands:
            out[(land, "drop")] = self.drop(land)
            out[(land, "second")] = self.nth(land, 1)
            out[(land, "third")] = self.nth(land, 2)
            out[(land, "fourth")] = self.fourth(land)
            crack = self.reader.spec(land).get("crack")
            if crack:
                for target in self.fetch_targets(crack):
                    out[(land, f"fetch:{target}")] = self.fetch(land, target, at_four=False)
                    out[(land, f"fetch:{target}@4")] = self.fetch(land, target, at_four=True)
            if "fetch" in self.reader.spec(land):
                out[(land, "search")] = self.search_land(land)
            if "landColors" in self.reader.spec(land).get("board", []):
                for first in lands:
                    if first != land:
                        out[(land, f"after {first}")] = self.after_one(land, first)
        for card in self.cards:
            if card in self.reader.table and not self.reader.is_land(card) and card != self.deck["commander"]:
                probe = self.cast(card)
                if probe is not None:
                    out[(card, "cast")] = probe
        for (deck, card), boards in EXTRA_BOARDS.items():
            if deck != self.deck_id or card not in self.cards:
                continue
            for board in boards:
                filler = coloured_filler(self.reader.cmd) if board.get("coloured") else GUARD_FILLER
                if self.reader.is_land(card):
                    out[(card, board["probe"])] = self.after(card, board["after"], filler,
                                                              board.get("colours") == "entry")
                else:
                    out[(card, board["probe"])] = self.cast(card, filler, board.get("padding"),
                                                            board.get("spare", 0))
        return out

    def after_one(self, land: str, first: str) -> tuple:
        """``land`` drawn and played on turn 2 after ``first`` was played
        alone on turn 1: turns 2 and 3, the colours of turn 3 and the tapped
        figure of turn 2 (Reflecting Pool beside each other land)."""
        stats = self.run(fill([first], 7), library({2: land}))

        def want():
            hand = [GUARD_FILLER] * 6
            before, _ = self.land_turns(first, [], 1, 2, hand)
            boards, flag = self.land_turns(land, before[2], 2, 3, hand)
            return self.want(boards, (2, 3), 3, flag=flag or False)
        return self.got(stats, (2, 3), 3, flag_at=2), want

    def after(self, land: str, before: list, filler: str, colours_on_entry: bool) -> tuple:
        """``land`` played after the untapped lands ``before`` (one a turn
        from turn 1; ``land`` drawn on the turn after them): its turn and the
        next, the colours of the next (or of its own turn)."""
        entry = len(before) + 1
        hand = list(before) if before else [land]
        stats = self.run(fill(hand, 7, filler), library({entry: land} if before else {}, filler=filler))
        colours_at = entry if colours_on_entry else entry + 1
        flag_at = entry if entry <= 2 else None

        def want():
            others = [self.reader.entered(name, [], []) for name in before]
            assert not any(p["tapped"] for p in others), f"guard: {before} must enter untapped"
            boards, flag = self.land_turns(land, [{"name": p["name"], "tapped": False} for p in others],
                                           entry, entry + 1, [filler] * (7 - len(hand)))
            return self.want(boards, (entry, entry + 1), colours_at,
                             flag=(flag or False) if flag_at is not None else None)
        return self.got(stats, (entry, entry + 1), colours_at, flag_at=flag_at), want

    def fetch_targets(self, rule: dict) -> list:
        return [c for c in self.cards if self.reader.is_land(c) and c in self.reader.table
                and "crack" not in self.reader.spec(c) and self.legal_find(c, rule)]

    def three_basics(self, land: str) -> list:
        if self.reader.spec(land).get("entryCost"):
            return [self.basics[0]] * 3
        return [self.basics[i % len(self.basics)] for i in range(3)]

    def drop(self, land: str) -> tuple:
        stats = self.run(fill([land], 7), library({}))

        def want():
            boards, flag = self.land_turns(land, [], 1, 3, [GUARD_FILLER] * 6)
            return self.want(boards, (1, 2, 3), 2, flag=flag or False)
        return self.got(stats, (1, 2, 3), 2, flag_at=1), want

    def nth(self, land: str, before: int) -> tuple:
        """``land`` as the land drop after ``before`` basics: drawn and played
        on turn before + 1."""
        basics = self.three_basics(land)[:before]
        entry = before + 1
        stats = self.run(fill(basics, 7), library({entry: land}))

        def want():
            boards, flag = self.land_turns(land, self.basic_permanents(basics), entry, entry + 1,
                                           [GUARD_FILLER] * (7 - before))
            # The modules record the tapped land drop on turns 1 and 2 only.
            return self.want(boards, (entry, entry + 1), entry + 1, flag=(flag or False) if entry <= 2 else None)
        return self.got(stats, (entry, entry + 1), entry + 1, flag_at=entry if entry <= 2 else None), want

    def fourth(self, land: str) -> tuple:
        basics = self.three_basics(land)
        stats = self.run(fill(basics, 7), library({4: land}))

        def want():
            boards, _ = self.land_turns(land, self.basic_permanents(basics), 4, 5, [GUARD_FILLER] * 4)
            return self.want(boards, (4, 5), 5)
        return self.got(stats, (4, 5), 5), want

    def fetch(self, land: str, target: str, at_four: bool) -> tuple:
        if at_four:
            basics = self.three_basics(land)
            stats = self.run(fill(basics, 7), library({4: land}, bottom=[target]))

            def want_four():
                boards, _ = self.land_turns(land, self.basic_permanents(basics), 4, 5, [GUARD_FILLER] * 4,
                                            finds=[target])
                return self.want(boards, (4, 5), 5)
            return self.got(stats, (4, 5), 5), want_four
        stats = self.run(fill([land], 7), library({}, bottom=[target]))

        def want():
            boards, flag = self.land_turns(land, [], 1, 2, [GUARD_FILLER] * 6, finds=[target])
            return self.want(boards, (1, 2), 2, flag=flag or False)
        return self.got(stats, (1, 2), 2, flag_at=1), want

    def search_targets(self, rule: dict) -> list:
        lands = [c for c in self.cards if self.reader.is_land(c) and c in self.reader.table
                 and "crack" not in self.reader.spec(c) and "fetch" not in self.reader.spec(c)]
        if rule.get("perType"):
            out = []
            for land_type in rule["perType"].split("|"):
                legal = [c for c in lands if self.legal_find(c, dict(rule, types=land_type))]
                legal.sort(key=lambda c: "Basic" not in self.reader.types(c, []))
                out += legal[:1]
            return out
        legal = [c for c in lands if self.legal_find(c, rule)]
        legal.sort(key=lambda c: "Basic" not in self.reader.types(c, []))
        return [legal[0]] * (rule["count"] + rule.get("toHand", 0)) if legal else []

    def search_land(self, land: str) -> tuple:
        basics = self.three_basics(land)
        finds = self.search_targets(self.reader.spec(land)["fetch"])
        stats = self.run(fill(basics, 7), library({4: land}, bottom=finds))

        def want():
            boards, _ = self.land_turns(land, self.basic_permanents(basics), 4, 6, [GUARD_FILLER] * 4,
                                        finds=finds)
            return self.want(boards, (4, 5, 6), 6)
        return self.got(stats, (4, 5, 6), 6), want

    def cast(self, card: str, filler: str = GUARD_FILLER, padding: str = None, spare: int = 0):
        """None when the deck's basics cannot pay the card's colours.
        ``padding``: the land that pays its generic mana (the deck's basics
        otherwise); ``filler``: the hand's other cards; ``spare``: lands left
        unspent on the cast turn (the card is then drawn that turn, so the
        module cannot cast it earlier)."""
        meta, spec = self.metadata[card], self.reader.spec(card)
        cost = (meta.get("mana_cost") or "").split(" // ")[0]
        pay = []
        for symbol in re.findall(r"\{([^}]+)\}", cost):
            if "/P" in symbol or symbol == "X" or symbol.isdigit():
                continue
            colours = [c for c in symbol.split("/") if c in "WUBRGC"]
            land = next((basic_of(c, self.basics, self.metadata) for c in colours
                         if basic_of(c, self.basics, self.metadata)), None)
            if land is None:
                return None
            pay.append(land)
        value = int(meta.get("cmc") or 0)
        if " // " in meta["type_line"] and meta.get("layout") == "modal_dfc":
            value = sum(int(s) if s.isdigit() else (0 if s == "X" else 1)
                        for s in re.findall(r"\{([^}]+)\}", cost))
        turn = max(value, 1) + spare
        padding = [padding] if padding else (pay or self.basics)
        lands = (pay + padding * 20)[:turn + 1]
        if turn == 1:
            # The hand holds two lands on turn 1 and the module picks which to
            # play: both the same, so the cast turn's colours do not depend
            # on that choice.
            lands[1] = lands[0]
        if spec.get("landfallIf"):
            lands[turn] = next((b for b in self.basics if spec["landfallIf"] in self.reader.types(b, [])),
                               lands[turn])
        in_hand = lands[:max(turn, 2)][:6]
        drawn = {t: lands[t - 1] for t in range(len(in_hand) + 1, turn + 2)}
        searches = spec.get("ramp") or spec.get("fetch")
        finds = self.search_targets(searches) if searches else []
        reads = tuple(t for t in ((turn, turn + 1, turn + 2) if searches else (turn, turn + 1))
                      if t <= self.sim.NUM_TURNS)
        if len(reads) < 2:
            return None
        if spare:
            assert turn not in drawn, f"guard: {card}'s spare-land probe draws a land on its cast turn"
            drawn[turn] = card
            stats = self.run(fill(in_hand, 7, filler), library(drawn, bottom=finds, filler=filler))
        else:
            stats = self.run(fill(in_hand + [card], 7, filler), library(drawn, bottom=finds, filler=filler))

        def want():
            boards = self.cast_boards(card, lands, turn, reads[-1], finds, filler)
            return self.want(boards, reads, (turn, turn + 1),
                             spent={turn: self.cast_points(card, lands, turn, boards)})
        return self.got(stats, reads, (turn, turn + 1)), want

    def cast_points(self, card: str, lands: list, turn: int, boards: dict) -> tuple:
        """The cast turn's two points, read off the table: point 0, the turn's
        lands before the cast; and the turn's board once the card is paid for,
        its cost (and, when it is used that turn, its search's) taken from the
        lands played before it, tapped in play order, one mana each (the
        deck's basics or the board's padding; a land an additional cost
        sacrifices is tapped for mana first), the card and what it brings in
        beside them. Read off the card's text on that turn only: an Aura whose
        mana comes from the land it enchants being tapped (Utopia Sprawl:
        "Enchant Forest"; its table gate) adds nothing unless a land of that
        type is left untapped; a noncreature card whose mana ability costs
        mana ("{1}, {T}: Add {B}{R}.", a Signet) makes its printed mana once,
        from that many lands left untapped, and nothing when none is left."""
        meta, spec = self.metadata[card], self.reader.spec(card)
        before = [{"name": name, "tapped": False} for name in lands[:turn]]
        paid = mana_paid((meta.get("mana_cost") or "").split(" // ")[0])
        paid -= (spec.get("ramp") or {}).get("givesUp", 0)
        search = spec.get("fetch")
        if search and not spec.get("landSwap"):
            creature = "Creature" in self.reader.face(card)
            spare = turn - int(meta.get("cmc") or 0)
            if not (search["tapsSelf"] and creature) and spare >= search["cost"]:
                paid += search["cost"]
        after = []
        for p in boards[turn]:
            p = dict(p)
            if paid > 0 and p["name"] in lands[:turn] and p.get("turn") != turn and not p.get("tapped") \
                    and self.reader.is_land(p["name"]):
                atoms = self.reader.atoms(p, boards[turn])
                assert len(atoms) == 1, f"guard: {p['name']} pays {card}'s cost with {len(atoms)} mana, not one"
                paid -= 1
                p["tapped"] = True
            after.append(p)
        mine = next((p for p in after if p["name"] == card), None)
        unspent = [p for p in after if p["name"] in lands[:turn] and not p.get("tapped")
                   and self.reader.is_land(p["name"])]
        if mine is not None and "Aura" in self.reader.face(card):
            for text in spec.get("board", []):
                parts = text.split(":")
                if parts[:2] == ["gate", "anyType"] and not any(
                        set(parts[2].split("|")) & self.reader.types(p["name"], after) for p in unspent):
                    mine["offline"] = True
        ability = re.search(r"\{(\d+)\}, \{T\}: Add ((?:\{[WUBRGC]\})+)\.", meta.get("oracle_text") or "")
        if mine is not None and ability and "Creature" not in self.reader.face(card) and mine.get("offline"):
            cost = int(ability.group(1))
            if len(unspent) >= cost:
                for p in unspent[:cost]:
                    p["tapped"] = True
                mine["once"] = [frozenset(c) for c in re.findall(r"\{([WUBRGC])\}", ability.group(2))]
        return before, after

    def cast_boards(self, card: str, lands: list, turn: int, last: int, finds: list,
                    filler: str = GUARD_FILLER) -> dict:
        spec = self.reader.spec(card)
        line = self.reader.face(card)
        permanent = any(w in line for w in ("Artifact", "Creature", "Enchantment", "Planeswalker", "Battle"))
        boards = {}
        played = []
        hand_lands = []
        me = None
        for t in range(1, last + 1):
            if t <= turn + 1 and t <= len(lands):
                played.append({"name": lands[t - 1], "tapped": False})
            elif hand_lands:
                played.append({"name": hand_lands.pop(0), "tapped": False})
            board = [dict(p, tapped=p.get("tapped") and p.get("turn") == t) for p in played]
            if t == turn and not spec.get("landSwap"):
                ramp = spec.get("ramp")
                if ramp:
                    if ramp.get("givesUp"):
                        played.pop(0)
                    got = finds[:ramp["count"]]
                    for name in got:
                        tapped = ramp["tapped"] or self.reader.enters_tapped(name, played, [])
                        played.append({"name": name, "tapped": tapped, "turn": t})
                    hand_lands += finds[ramp["count"]:ramp["count"] + ramp.get("toHand", 0)]
                if permanent:
                    me = {"name": card, "since": t}
                board = [dict(p, tapped=p.get("tapped") and p.get("turn") == t) for p in played]
            search = spec.get("fetch")
            if me is not None and search and not me.get("used"):
                creature = "Creature" in line
                ready = t > me["since"] or not (search["tapsSelf"] and creature)
                spare = len(played) - (int(self.metadata[card].get("cmc") or 0) if t == me["since"] else 0)
                if ready and spare >= search["cost"]:
                    me["used"] = True
                    for name in finds[:search["count"]]:
                        played.append({"name": name, "tapped": True, "turn": t})
                    board = [dict(p, tapped=p.get("tapped") and p.get("turn") == t) for p in played]
            if me is not None and not me.get("used"):
                online = spec.get("from") == "now" or t > me["since"]
                perm = {"name": card, "offline": not online}
                if spec.get("once") and t == me["since"] and spec.get("from") == "now":
                    perm["once"] = [self.reader.resolve(a) for a in spec["once"]]
                if spec.get("imprint"):
                    colours = set(self.metadata[filler].get("colors") or ())
                    if self.reader.imprintable(filler, spec["imprint"]) and (
                            colours or spec["imprint"]["atoms"] != "colors"):
                        perm["imprinted"] = colours or True
                    else:
                        perm["imprinted"] = False  # an exiled colourless filler gives no colour
                        perm["offline"] = True
                board = board + [perm]
                if spec.get("landfall") and t > me["since"] and t <= len(lands):
                    entering = lands[t - 1]
                    if not spec.get("landfallIf") or spec["landfallIf"] in self.reader.types(entering, []):
                        perm["once"] = perm.get("once", []) + [self.reader.resolve(a) for a in spec["landfall"]]
            boards[t] = board
        return boards

    def unshown(self, probes: dict) -> list:
        """The deck's cards the table gives mana to whose mana changes no
        probe of the card: none probes it, or none on a board where its
        mana shows."""
        out = []
        for card in self.cards:
            spec = self.reader.spec(card)
            if not MANA_KEYS & set(spec):
                continue
            mine = [want_fn for (name, _), (_, want_fn) in probes.items() if name == card]
            real = self.reader
            bare = TableReader(dict(real.table, **{card: {k: v for k, v in spec.items() if k not in MANA_KEYS}}),
                               self.metadata, real.cmd)
            shows = False
            for want_fn in mine:
                with_mana = want_fn()
                self.reader = bare
                try:
                    shows = want_fn() != with_mana
                finally:
                    self.reader = real
                if shows:
                    break
            if not shows:
                out.append(card)
        return out

    def problems(self, accepted: dict, not_probed: dict = None) -> list:
        """Each probe whose module reading differs from the table's, unless
        ``accepted`` names its deck and card and the module reads as the
        accepted reading says; and each accepted difference that names no
        card of the deck or no longer differs."""
        mine = {card: entry for (deck, card), entry in accepted.items() if deck == self.deck_id}
        real = self.reader
        stand_ins = dict(real.table, **{card: entry["reads"] for card, entry in mine.items() if "reads" in entry})
        alt = TableReader(stand_ins, self.metadata, real.cmd)
        probes = self.probes()
        problems, differs = [], set()
        for (card, probe), (got, want_fn) in sorted(probes.items()):
            want = want_fn()
            if card not in mine:
                if got != want:
                    problems.append(f"{self.deck_id}: {card}: {probe}: module {got}, table {want}")
                continue
            if got != want:
                differs.add(card)
            entry = mine[card]
            if probe in entry.get("values", {}):
                reading = tuple(entry["values"][probe])
            else:
                self.reader = alt
                try:
                    reading = want_fn()
                finally:
                    self.reader = real
            if got != reading:
                problems.append(f"{self.deck_id}: {card}: {probe}: module {got}, accepted reading {reading} "
                                f"(table {want})")
        cards = {card for card, _ in probes}
        for card in sorted(mine):
            if card not in cards:
                problems.append(f"{self.deck_id}: {card}: an accepted difference for a card no probe reads")
            elif card not in differs:
                problems.append(f"{self.deck_id}: {card}: an accepted difference that no longer differs")
        excluded = {card for (deck, card) in (NOT_PROBED if not_probed is None else not_probed)
                    if deck == self.deck_id}
        unshown = self.unshown(probes)
        for card in unshown:
            if card not in excluded:
                problems.append(f"{self.deck_id}: {card}: the table gives it mana and no probe shows it: "
                                f"probe it or list it in NOT_PROBED")
        for card in sorted(excluded):
            if card not in self.cards:
                problems.append(f"{self.deck_id}: {card}: listed in NOT_PROBED but not in the deck")
            elif card not in unshown:
                problems.append(f"{self.deck_id}: {card}: listed in NOT_PROBED but a probe shows its mana")
        return problems


# The accepted differences: (deck, card) → the module's reading, as a stand-in
# table entry ("reads", in the table's words) or, where the table's words
# cannot say it, the module's value of a probe ("values", worked out by hand
# from the module's rule), with the reason. "Kept": a stand-in plan decision
# 3 keeps (the plan's kept table, tablefix-recheck.md B and C2). "Decision
# 1": a reading the plan's decision 1 names. "Parked": left by the approved
# simulator plan. The rows of the mana cards the modules did not play, found by
# this guard's first run (2026-12-21), went when the modules came to play them
# (owner-approved 2026-12-22).
STANDING_FETCH = "kept: a standing fetch land, never cracked, one mana of the colours it can find"
NEVER_CAST_HENGE = ("the module never casts The Great Henge, so its {T}: Add {G}{G} never counts (a floor); "
                    "found by the guard, not a plan row")
THIRD_LAND = "kept: third-land rule (untapped from the third land drop; the card's opponents' eight lands)"
PAY_LIFE = "kept: the 3 life is paid only while fewer than six lands are out (DEC-471)"
ANY_COLOUR = ("any colour read as all five; the table reads one of the commander's colours (the fleet's "
              "convention: the others pay nothing in the deck), so the two differ only in colours outside them; "
              "found by the guard, not a plan row")
POOL_RESTRICTED = ("its kept {C}-only reading of a land whose coloured mana is restricted; the Pool copies those "
                   "colours, as the card reads (CR 106.7: what a land could produce)")
ACCEPTED_DIFFERENCES = {
    ("broodfire-hatchery", "Birds of Paradise"): {
        "reads": {"mana": ["WUBRG"], "from": "next", "taps": True}, "why": ANY_COLOUR},
    ("stampede-acres", "Birds of Paradise"): {
        "reads": {"mana": ["WUBRG"], "from": "next", "taps": True}, "why": ANY_COLOUR},
    ("chain-ignition", "Reflecting Pool"): {
        "values": {"after Cavern of Souls": (2, 2, 1, 1, 0), "after Cascade Bluffs": (2, 2, 2, 2, 0)},
        "why": "beside Cavern of Souls: " + POOL_RESTRICTED + "; beside the Pathway: the Pathway's kept flexible "
               "U/R reading, which the Pool copies; beside Cascade Bluffs the module reads as the table (the Pool "
               "is the coloured source the Bluffs' kept reading needs), which the Bluffs' stand-in cannot show"},
    ("creeping-corruption", "Reflecting Pool"): {
        "values": {"after The Seedcore": (2, 2, 1, 1, 1, 1, 0)},
        "why": "beside The Seedcore: the colour figures count the Seedcore as {C} (its colours pay for Phyrexian "
               "creature spells only); the Pool copies those colours without the restriction, as the card reads "
               "(CR 106.7)"},
    ("hoard-and-bleed", "Reflecting Pool"): {
        "values": {"after The Mycosynth Gardens": (2, 2, 1, 1, 0)},
        "why": "beside The Mycosynth Gardens the module reads the card (its {1}, {T}: any colour counts, CR 106.7 "
               "ignores costs); the table nets that ability away and has no field for what a land could produce"},
    ("tidal-legion", "Sink into Stupor // Soporific Springs"): {
        "values": {"after six Islands": (6, 7, 7)}, "why": PAY_LIFE},
    ("perpetual-bloom", "Witch Enchanter // Witch-Blessed Meadow"): {
        "values": {"after six Plains": (6, 7, 7, 0, 0, 0, 0)}, "why": PAY_LIFE},
    ("titan-convergence", "Ugin's Labyrinth"): {
        "values": {"drop, nothing to imprint": (2, 2)}, "why": "kept: always {C}{C} (the imprint read as met)"},
    ("titan-convergence", "Urza's Workshop"): {
        "values": {"after Urza's Mine, no artifact": (3, 3)},
        "why": "kept: {C} for each Urza's land, its metalcraft (three artifacts) not counted"},
    ("perpetual-bloom", "Gathering Place"): {
        "values": {"drop, colours the turn it enters": (1, 1, 1, 0, 0, 0, 1, 0)},
        "why": "the module reads the card ({G} or {W} on the turn it entered); the table floors it, as the "
               "goldfish does not track the turn a land entered; found by the guard, not a plan row"},
    ("broodfire-hatchery", "The Great Henge"): {"reads": {}, "why": NEVER_CAST_HENGE},
    ("exponential-growth", "The Great Henge"): {"reads": {}, "why": NEVER_CAST_HENGE},
    ("perpetual-bloom", "The Great Henge"): {"reads": {}, "why": NEVER_CAST_HENGE},
    ("stampede-acres", "The Great Henge"): {"reads": {}, "why": NEVER_CAST_HENGE},
    ("verdant-tide", "The Great Henge"): {"reads": {}, "why": NEVER_CAST_HENGE},
    ("creeping-corruption", "Turbulent Moor"): {
        "reads": {"mana": ["WB"], "entry": "otherLandsAtLeast:2"}, "why": THIRD_LAND},
    ("eternal-harvest", "Turbulent Fen"): {
        "reads": {"mana": ["BG"], "entry": "otherLandsAtLeast:2"}, "why": THIRD_LAND},
    ("anvil-chorus", "Minas Tirith"): {
        "reads": {"mana": ["W"], "entry": "otherLandsAtLeast:2"},
        "why": "kept: tapped while fewer than two lands are out (the module's proxy for a legendary creature)"},
    ("broodfire-hatchery", "Bloodstained Mire"): {"reads": {"mana": ["RGW"]}, "why": STANDING_FETCH},
    ("broodfire-hatchery", "Flooded Strand"): {"reads": {"mana": ["RGW"]}, "why": STANDING_FETCH},
    ("broodfire-hatchery", "Windswept Heath"): {"reads": {"mana": ["RGW"]}, "why": STANDING_FETCH},
    ("broodfire-hatchery", "Wooded Foothills"): {"reads": {"mana": ["RGW"]}, "why": STANDING_FETCH},
    ("chain-ignition", "Cascade Bluffs"): {
        "reads": {"mana": ["C"], "board": ["gate:atLeast:Basic:1:UR"]},
        "why": "kept: {C} alone, one mana of U or R while another coloured source is untapped (here: a basic)"},
    ("chain-ignition", "Cavern of Souls"): {"reads": {"mana": ["C"]}, "why": "kept: {C} only (restricted colours)"},
    ("chain-ignition", "Riverglide Pathway // Lavaglide Pathway"): {
        "reads": {"mana": ["UR"]}, "why": "kept: a flexible U/R source every turn"},
    ("creeping-corruption", "Agadeem's Awakening // Agadeem, the Undercrypt"): {
        "reads": {"mana": ["B"], "entry": "tapped"}, "why": "kept: the 3 life is never paid"},
    ("creeping-corruption", "The Seedcore"): {
        "reads": {"mana": ["C"]},
        "why": "kept: the colour figures count it as {C}; its any colour pays for Phyrexian creature spells only "
               "(tests/test_mana_simulation_mana_cards.py)"},
    ("eternal-agony", "Graven Cairns"): {"reads": {"mana": ["C"]}, "why": "kept: {C} only"},
    ("eternal-agony", "Mana Vault"): {"reads": {}, "why": "parked: Mana Vault is not played (simulator plan)"},
    ("eternal-agony", "Urborg, Tomb of Yawgmoth"): {
        "reads": {"mana": ["B"], "eachLandIs": "Swamp"},
        "why": "every land is a Swamp for Crypt Ghast and Cabal Coffers, but no land gains {B}; found by the guard, "
               "not a plan row"},
    ("eternal-harvest", "Agadeem's Awakening // Agadeem, the Undercrypt"): {
        "reads": {"mana": ["B"], "entry": "tapped"}, "why": "kept: the 3 life is never paid"},
    ("exponential-growth", "Simic Growth Chamber"): {
        "reads": {"mana": ["G", "U"], "entry": "tapped"}, "why": "kept: its return of a land is not played"},
    ("exponential-growth", "Turbulent Wilderness"): {
        "reads": {"mana": ["UG"], "entry": "tapped"}, "why": "kept: always enters tapped"},
    ("exponential-growth", "Vineglimmer Snarl"): {
        "reads": {"mana": ["UG"], "entry": "otherLandsAtLeast:1"},
        "why": "kept: untapped with one other land out, a stand-in for its reveal"},
    ("gathering-shadow", "Chrome Mox"): {
        "reads": {"mana": ["cmd"], "from": "now"}, "why": "kept: credited with no card exiled"},
    ("gathering-shadow", "Urborg, Tomb of Yawgmoth"): {
        "reads": {"mana": ["B"]},
        "why": "no land gains {B} beside it; found by the guard, not a plan row"},
    ("hidden-legion", "Firdoch Core"): {
        # Cast on turn 2 for {2} (The Ur-Dragon's eminence), so its mana
        # counts on turn 3, which the probe reads as its cast turn: Forest,
        # Island, Mountain and the Core: 4, W 1, U 2, B 1, R 2, G 2. Turn 4:
        # Plains too: 5, W 2, U 2, B 1, R 2, G 2.
        "values": {"cast": (4, 5, 1, 2, 1, 2, 2, 2, 2, 1, 2, 2)},
        "why": "The Ur-Dragon's eminence casts it a turn before its printed mana value"},
    ("hidden-legion", "Three Tree Mascot"): {
        # Cast on turn 1 for {1} (The Ur-Dragon's eminence) from the first
        # land; one mana of any colour from turn 2. Turn 2: Forest, Island,
        # Mascot (3): W 1, U 2, B 1, R 1, G 2; turn 3: Mountain too (4): W 1,
        # U 2, B 1, R 2, G 2.
        "values": {"cast": (3, 4, 1, 2, 1, 1, 2, 1, 2, 1, 2, 2)},
        "why": "kept: a mana creature making one mana of any colour (the card only turns {1} into one)"},
    ("hoard-and-bleed", "Shadowblood Ridge"): {
        "reads": {"board": ["gate:atLeast:Land:2:BR"]},
        "why": "kept: nothing alone, one mana of B or R beside another source"},
    ("perpetual-bloom", "Flooded Strand"): {"reads": {"mana": ["GW"]}, "why": STANDING_FETCH},
    ("perpetual-bloom", "Prismatic Vista"): {"reads": {"mana": ["GW"]}, "why": STANDING_FETCH},
    ("perpetual-bloom", "Verdant Catacombs"): {"reads": {"mana": ["GW"]}, "why": STANDING_FETCH},
    ("perpetual-bloom", "Windswept Heath"): {"reads": {"mana": ["GW"]}, "why": STANDING_FETCH},
    ("perpetual-bloom", "Utopia Sprawl"): {
        "reads": {"board": ["gate:anyType:Forest:W"], "from": "now"},
        # The module's stated floor: no {W} the turn it is cast. Turn 2: two
        # Forests before it, one after it: 2, G 2, W 0. Turn 3: three
        # Forests and the Sprawl's {W}: 4, W 1, G 3.
        "values": {"cast with a second Forest untapped": (2, 4, 0, 0, 0, 0, 2, 1, 0, 0, 0, 3)},
        "why": "the chosen colour is {W} (the module's notes), and, its stated floor, no {W} the turn it is cast "
               "(the card: the enchanted Forest's extra mana when that Forest is tapped later that turn); the "
               "table credits either commander colour"},
    ("scorched-orbit", "Bloodstained Mire"): {"reads": {"mana": ["BRG"]}, "why": STANDING_FETCH},
    ("scorched-orbit", "Marsh Flats"): {"reads": {"mana": ["BRG"]}, "why": STANDING_FETCH},
    ("scorched-orbit", "Prismatic Vista"): {"reads": {"mana": ["BRG"]}, "why": STANDING_FETCH},
    ("scorched-orbit", "Verdant Catacombs"): {"reads": {"mana": ["BRG"]}, "why": STANDING_FETCH},
    ("scorched-orbit", "Windswept Heath"): {"reads": {"mana": ["BRG"]}, "why": STANDING_FETCH},
    ("scorched-orbit", "Wooded Foothills"): {"reads": {"mana": ["BRG"]}, "why": STANDING_FETCH},
    ("scorched-orbit", "Fabled Passage"): {
        "reads": {"mana": ["BRG"], "entry": "otherLandsAtLeast:3"},
        "why": STANDING_FETCH + ", tapped unless three other lands are out"},
    ("scorched-orbit", "Riveteers Overlook"): {
        "reads": {"mana": ["BRG"], "entry": "tapped"}, "why": STANDING_FETCH + ", tapped"},
    ("scorched-orbit", "Lotus Field"): {"reads": {"neverPlayed": True}, "why": "kept: never played (a floor)"},
    ("scorched-orbit", "Urza's Saga"): {
        "reads": {"mana": ["C"], "turns": 2}, "why": "kept: {C} for two turns, chapter III's search not read"},
    ("scorched-orbit", "Lotus Cobra"): {"reads": {}, "why": "kept: no landfall mana"},
    ("scorched-orbit", "Nissa, Resurgent Animist"): {"reads": {}, "why": "kept: no landfall mana"},
    ("scorched-orbit", "Koth, the Geomancer"): {"reads": {}, "why": "kept: no landfall mana"},
    ("stampede-acres", "Fabled Passage"): {
        "reads": {"mana": ["RGW"], "entry": "tapped"}, "why": STANDING_FETCH + ", always tapped"},
    ("stampede-acres", "Prismatic Vista"): {"reads": {"mana": ["RGW"]}, "why": STANDING_FETCH},
    ("stampede-acres", "Windswept Heath"): {"reads": {"mana": ["GW"]}, "why": STANDING_FETCH + " (G/W only)"},
    ("the-white-forge", "Minas Tirith"): {"reads": {"mana": ["W"]}, "why": "kept: always untapped"},
    ("the-white-forge", "Urza's Saga"): {"reads": {"mana": ["C"], "turns": 2}, "why": "kept: {C} for two turns"},
    ("tidal-legion", "Hydro-Channeler"): {"reads": {}, "why": "parked: restricted mana (simulator plan)"},
    ("tidal-legion", "Rivendell"): {
        # Untapped once the commander is out: Namor the Sub-Mariner ({1}{U}{U})
        # is cast on turn 3 from three Islands, so Rivendell enters untapped on
        # turn 4: 4 mana on turns 4 and 5, all blue.
        "values": {"fourth": (4, 4, 4)},
        "why": "kept: the commander is its legendary creature"},
    ("titan-convergence", "Extraplanar Lens"): {
        # Turn 3: three Wastes pay the Lens, which exiles one: no Wastes is
        # left to tap that turn, 3 (point 0). Turn 4: three Wastes, each
        # {C}{C}: 6.
        "values": {"cast": (3, 6)},
        "why": "decision 1: credited when it exiles a Wastes, from the turn after it is cast (the table credits "
               "neither the exile nor the mana)"},
    ("titan-convergence", "Urza's Cave"): {
        "reads": {"mana": ["C"]}, "why": "its search is not modelled; found by the guard, not a plan row"},
    ("verdant-tide", "Elven Passage"): {"reads": {"mana": ["G"]}, "why": STANDING_FETCH + " ({G})"},
    ("verdant-tide", "Fabled Passage"): {"reads": {"mana": ["G"]}, "why": STANDING_FETCH + " ({G})"},
    ("verdant-tide", "Nykthos, Shrine to Nyx"): {"reads": {"mana": ["G"]}, "why": "kept: one {G}"},
    ("verdant-tide", "Elvish Archdruid"): {"reads": {"mana": ["G", "G"], "from": "next"}, "why": "kept: two mana"},
    ("verdant-tide", "Priest of Titania"): {"reads": {"mana": ["G", "G"], "from": "next"}, "why": "kept: two mana"},
    ("witherbloom-the-balancer", "Krosan Verge"): {
        "reads": {"mana": ["C"], "entry": "tapped"}, "why": "decision 1: its search is not modelled (a floor)"},
    ("witherbloom-the-balancer", "Myriad Landscape"): {
        "reads": {"mana": ["C"], "entry": "tapped"}, "why": "decision 1: its search is not modelled (a floor)"},
}


# Boards beyond the probes every card gets ("probe": its name), each read by
# DeckGuard.after for a land ("after": the untapped lands played before it,
# one a turn from turn 1; "colours": "entry" reads the colours of its own
# turn) or DeckGuard.cast for a non-land card ("padding": the land that pays
# its generic mana); "coloured": the hand's fillers are a sorcery of the
# deck's colours (coloured_filler).
EXTRA_BOARDS = {
    # G1/G3: the kept readings' boards.
    ("tidal-legion", "Sink into Stupor // Soporific Springs"): [
        {"probe": "after six Islands", "after": ["Island"] * 6}],
    ("perpetual-bloom", "Witch Enchanter // Witch-Blessed Meadow"): [
        {"probe": "after six Plains", "after": ["Plains"] * 6}],
    ("titan-convergence", "Ugin's Labyrinth"): [
        {"probe": "drop, nothing to imprint", "after": [], "coloured": True}],
    ("titan-convergence", "Urza's Workshop"): [
        {"probe": "after Urza's Mine, no artifact", "after": ["Urza's Mine"]}],
    ("perpetual-bloom", "Gathering Place"): [
        {"probe": "drop, colours the turn it enters", "after": [], "colours": "entry"}],
    # G2: boards where the card's mana shows.
    ("eternal-agony", "Cabal Coffers"): [
        {"probe": "after three Swamps", "after": ["Swamp"] * 3}],
    ("gathering-shadow", "Chrome Mox"): [
        {"probe": "cast, a coloured card to imprint", "coloured": True}],
    ("the-white-forge", "Forsaken Monument"): [
        {"probe": "cast, paid by Buried Ruin", "padding": "Buried Ruin"}],
    # G4: what a land could produce, its activation condition unmet.
    ("chain-ignition", "Reflecting Pool"): [
        {"probe": "after Riverpyre Verge, no Island or Mountain", "after": ["Riverpyre Verge"]}],
    # A Signet's "{1}, {T}: Add" on its cast turn: nothing with no land left
    # to pay the {1}, its two colours with one left (review round 1).
    ("eternal-agony", "Rakdos Signet"): [
        {"probe": "cast from two Mountains", "padding": "Mountain"},
        {"probe": "cast from three Mountains, one spare", "padding": "Mountain", "spare": 1}],
    ("exponential-growth", "Simic Signet"): [
        {"probe": "cast from two Forests", "padding": "Forest"},
        {"probe": "cast from three Forests, one spare", "padding": "Forest", "spare": 1}],
    # Utopia Sprawl's colour on its cast turn needs a Forest left untapped to
    # enchant and tap (review round 1).
    ("perpetual-bloom", "Utopia Sprawl"): [
        {"probe": "cast with a second Forest untapped", "padding": "Forest", "spare": 1}],
}

# The deck's cards the table gives mana to that no probe shows, with the
# reason (DeckGuard.unshown).
NOT_PROBED = {
    ("chain-ignition", "Mox Amber"): "its mana needs a legendary creature or planeswalker; its cast probe (turn 1, "
                                     "basics only) holds none, and the commander (mana value 3) is not out by turn 2; "
                                     "tests/test_mana_simulation_mana_cards.py plays it beside the commander",
    ("chain-ignition", "Birgi, God of Storytelling // Harnfel, Horn of Bounty"): (
        "{R} for each spell cast; no guard board casts a spell after it and the module does not model it"),
    ("zada-hedron-grinder", "Birgi, God of Storytelling // Harnfel, Horn of Bounty"): (
        "{R} for each spell cast; no guard board casts a spell after it and the module does not model it"),
    ("titan-convergence", "Basalt Monolith"): (
        "on its cast probe (Wastes only) its {C}{C}{C} on the turn it is cast repays its {3} exactly, and it does "
        "not untap ({3}: untap) on later turns, so no point of a turn on that board holds more mana with it than "
        "without; beside other mana sources it can (with Forsaken Monument out the module nets one more), which "
        "no guard board shows"),
}

# Kept readings that no probe can tell from the table's: the guard checks
# nothing about them (no stale check). The plan's kept table
# (tablefix-recheck.md B) had 48 rows of cards still in their decks. Nine are
# kept no longer (stampede-acres' seven lands and broodfire-hatchery's two
# check lands, read as printed since 2026-12-22), and the two Signets read as
# the table on every probe; of the other 37, 29 are in ACCEPTED_DIFFERENCES and
# 8 here (the NO_LEGEND and FILTER_NETTED rows). The entries after those are
# readings of the change of 2026-12-22: tests/test_mana_simulation_mana_cards.py
# pins the Steppe's, the Farmer's, the Temple's and the Halfling's on games that
# show them; the other three are floors.
FILTER_NETTED = ("kept: one free mana of either colour, as the table nets a filter land; the two differ only in "
                 "{C}, which the module does not report")
NO_LEGEND = ("kept: always tapped; the table's 'untapped beside a legendary creature' is always read unmet (the "
             "guard supplies no legendary creature beside a land, and the deck's commander is not out when the land "
             "enters on any probe), so the two agree on every probe")
# Cast probes whose cast turn the guard does not observe (review round 2): the
# module casts the card before the turn of its printed mana value, which is
# the turn the probe reads as the cast turn, or never casts it on the probe's
# game. The guard does not model these costs; the turns it reads are still
# compared. Each was checked by running its probe (2026-12-21).
EMINENCE = ("hidden-legion's module casts it a turn early for {1} less (The Ur-Dragon's eminence: \"other Dragon "
            "spells you cast cost {1} less\", a changeling is a Dragon)")
CAST_TURN_NOT_OBSERVED = {
    ("hidden-legion", "Three Tree Mascot"): EMINENCE + ": on turn 1, not the probe's turn 2",
    ("hidden-legion", "Firdoch Core"): EMINENCE + ": on turn 2, not the probe's turn 3",
    ("hidden-legion", "Mutable Explorer"): EMINENCE + ": on turn 2, not the probe's turn 3",
    ("hidden-legion", "Morophon, the Boundless"): (
        "its probe's hand (Morophon and six basics) is mulliganed twice (the module mulligans six or more lands) "
        "and the paid mulligan bottoms Morophon, so the module never casts it on that game"),
}

KEPT_NOT_PROBED = {
    ("eternal-agony", "Crypt Ghast"): (
        "floor: its extra {B} from the turn after it is cast (the card: each Swamp tapped for mana once it is out, "
        "later that turn too); its cast probe pays its exact cost and leaves no Swamp unspent, so no guard board "
        "can show the floor (the table's 'from: next' reads the same); the deck's own test pins it on a game with "
        "a Swamp spare"),
    ("gathering-shadow", "Barad-dûr"): NO_LEGEND,
    ("hoard-and-bleed", "Mines of Moria"): NO_LEGEND,
    ("gathering-shadow", "Cascade Bluffs"): FILTER_NETTED,
    ("eternal-harvest", "Twilight Mire"): FILTER_NETTED,
    ("witherbloom-the-balancer", "Twilight Mire"): FILTER_NETTED,
    ("stampede-acres", "Fire-Lit Thicket"): FILTER_NETTED,
    ("stampede-acres", "Wooded Bastion"): FILTER_NETTED,
    ("perpetual-bloom", "Wooded Bastion"): FILTER_NETTED,
    ("stampede-acres", "Turbulent Steppe"): (
        "untapped from turn 4; the table: from the fourth land drop. A probe plays its nth land on turn n, where "
        "the two agree"),
    ("anvil-chorus", "Stoic Farmer"): (
        "its Plains goes to the hand and waits for the next turn's land drop, as the table reads it; on a turn with "
        "no land played the card allows it at once (a floor), and a cast probe plays a land every turn"),
    ("witherbloom-the-balancer", "Bloom Tender"): (
        "{G} only (a floor): a black permanent would add {B}, and its cast probe supplies none"),
    ("verdant-tide", "Circle of Dreams Druid"): (
        "counts the mana creatures only (a floor: the card counts every creature); its cast probe supplies no other "
        "creature"),
    ("the-white-forge", "Forsaken Monument"): (
        "adds nothing to a {C} source left unspent on the turn it is cast (a floor); its probes pay its exact cost "
        "and leave none"),
    ("titan-convergence", "Eldrazi Temple"): (
        "its second {C} does not pay for Ugin, Eye of the Storms, no Eldrazi, and is read in full for every other "
        "cast (reads high); a land's probe holds no Ugin"),
    ("verdant-tide", "Delighted Halfling"): (
        "its {G} does not pay the {G} of five nonlegendary cards (the module's NO_HALFLING_GREEN) and is read in "
        "full for every other cast (reads high); its probe casts none of the five"),
}

# The table's reading of each EXTRA_BOARDS board, worked from the cards' text
# (the probe's turns, then each colour MODULE_CHANNELS names for its deck, in
# WUBRG order, then the tapped-land figure where the module keeps one).
EXTRA_BOARD_READINGS = {
    # Pays 3 life to enter untapped: 7 lands, 7 mana on both turns, 7 {U}.
    ("tidal-legion", "Sink into Stupor // Soporific Springs", "after six Islands"): (7, 7, 7),
    ("perpetual-bloom", "Witch Enchanter // Witch-Blessed Meadow", "after six Plains"): (7, 7, 7, 0, 0, 0, 0),
    # Nothing exiled: "{T}: Add {C}."
    ("titan-convergence", "Ugin's Labyrinth", "drop, nothing to imprint"): (1, 1),
    # No artifact: Workshop's own {C} and the Mine's {C} (no Power-Plant or Tower).
    ("titan-convergence", "Urza's Workshop", "after Urza's Mine, no artifact"): (2, 2),
    # The table's floor ({C} only; the card also makes {G} or {W} that turn).
    ("perpetual-bloom", "Gathering Place", "drop, colours the turn it enters"): (1, 1, 0, 0, 0, 0, 0, 0),
    # {2} from two Swamps, {B}{B}{B} for three Swamps, the third Swamp's {B}.
    ("eternal-agony", "Cabal Coffers", "after three Swamps"): (4, 4, 4, 0),
    # Cast on turn 1 from an Island (the probe's second land is an Island
    # too); a U/B/R filler exiled: one mana of U, B or R. Turn 1: 2, U 2, B 1,
    # R 1. Turn 2: two Islands and the Mox: 3, U 3, B 1, R 1.
    ("gathering-shadow", "Chrome Mox", "cast, a coloured card to imprint"): (2, 3, 2, 1, 1, 3, 1, 1),
    # Turn 5: five Buried Ruins ({T}: Add {C}) pay the Monument's {5}: 5
    # before it, nothing untapped after it. Turn 6: six Ruins, each tapped
    # for {C} adding an additional {C}: 12. W 0 on both turns.
    ("the-white-forge", "Forsaken Monument", "cast, paid by Buried Ruin"): (5, 12, 0, 0),
    # Riverpyre Verge could produce {U} (an ability's activation condition is
    # not read: CR 106.7), so the Pool makes {U} or {R}: U 1, R 2 on turn 3.
    ("chain-ignition", "Reflecting Pool", "after Riverpyre Verge, no Island or Mountain"): (2, 2, 1, 2, 0),
    # Rakdos Signet ({2}; "{1}, {T}: Add {B}{R}."): turn 2, two Mountains pay
    # it and none is left for its {1}: 2, B 0, R 2. Turn 3: three Mountains
    # and the Signet's one netted mana of B or R (the table's stand-in): 4,
    # B 1, R 4.
    ("eternal-agony", "Rakdos Signet", "cast from two Mountains"): (2, 4, 0, 2, 1, 4),
    # Turn 3: two of three Mountains pay it; the third pays its {1} for
    # {B}{R}: 2 then, 3 before the cast: 3, B 1, R 3. Turn 4: four Mountains
    # and the stand-in: 5, B 1, R 5.
    ("eternal-agony", "Rakdos Signet", "cast from three Mountains, one spare"): (3, 5, 1, 3, 1, 5),
    # Simic Signet ({2}; "{1}, {T}: Add {G}{U}."), the same from Forests: U
    # then G.
    ("exponential-growth", "Simic Signet", "cast from two Forests"): (2, 4, 0, 2, 1, 4),
    ("exponential-growth", "Simic Signet", "cast from three Forests, one spare"): (3, 5, 1, 3, 1, 5),
    # Utopia Sprawl ({G}; "Enchant Forest ... Whenever enchanted Forest is
    # tapped for mana, its controller adds an additional one mana of the
    # chosen color."), the table's gate crediting a commander colour (G or
    # W): turn 2, one Forest pays it and the other, enchanted, is tapped for
    # {G} and one more: 2, W 1, G 2. Turn 3: three Forests and the Sprawl: 4,
    # W 1, G 4.
    ("perpetual-bloom", "Utopia Sprawl", "cast with a second Forest untapped"): (
        2, 4, 1, 0, 0, 0, 2, 1, 0, 0, 0, 4),
}


def one_colour_misreadings(deck, table: dict) -> list:
    """The mana cards of a ManaDeck that make several mana, of which the
    table says "of any one color" and the declaration does not, though its
    mana can be of different colours, or the other way round. A card declared
    with one mana (Nykthos's {C}) cannot differ."""
    mana = {name: (card.makes, getattr(card, "per", ""), getattr(card, "one_colour", False))
            for cards in (deck.lands, deck.rocks, deck.creatures) for name, card in cards.items()
            if isinstance(getattr(card, "makes", None), str)}
    # A creature of the colours out (CreatureColours) makes one mana of each.
    mana.update({name: ("W U B R G", "", False) for name, card in deck.creatures.items() if not hasattr(card, "makes")})
    mana.update({name: (makes, "", False) for name, makes in deck.deployed_mana.items()})
    problems = []
    for name, (makes, per, marked) in mana.items():
        one_colour = table.get(name, {}).get("oneColour", False)
        several = (len(makes.split()) > 1 or per) and len(set(makes) & set("WUBRG")) > 1
        if marked and not one_colour:
            problems.append(f"{deck.deck_id}: {name}: declared of one colour; the table does not say so")
        elif one_colour and several and not marked:
            problems.append(f"{deck.deck_id}: {name}: the table says of one colour; the declaration does not")
    return problems


class ManaModuleReadsTheHandReadTableTests(unittest.TestCase):
    """The guard above, per deck, whose probes are games; the other tests here
    check the guard itself and its tables, which no game can fault."""

    @classmethod
    def setUpClass(cls):
        cls.table, cls.metadata, cls.colours = guard_inputs()

    def guard(self, deck_id: str) -> DeckGuard:
        sim = importlib.import_module("scripts.mana_simulation_" + deck_id.replace("-", "_"))
        return DeckGuard(deck_id, sim, self.table, self.metadata, self.colours[deck_id])

    def test_every_mana_card_a_module_plays_reads_as_the_table_or_an_accepted_difference(self):
        decks = sorted(p.stem.removeprefix("mana_simulation_").replace("_", "-")
                       for p in (ROOT / "scripts").glob("mana_simulation_*.py"))
        self.assertEqual(len(decks), 19)
        for deck_id in decks:
            with self.subTest(deck=deck_id):
                problems = self.guard(deck_id).problems(ACCEPTED_DIFFERENCES)
                self.assertEqual(problems, [], "\n".join(problems))

    def test_mana_of_one_colour_is_declared_where_the_table_says_so(self):
        # Read off the declaration: a probe casts a card beside basics and
        # reads counts, the same for both readings.
        decks = {deck_id: sim.DECK for deck_id in self.colours
                 if hasattr(sim := self.guard(deck_id).sim, "ENGINE")}
        self.assertLessEqual({"anvil-chorus", "broodfire-hatchery", "hidden-legion", "stampede-acres"}, set(decks))
        self.assertEqual([problem for deck in decks.values() for problem in one_colour_misreadings(deck, self.table)],
                         [])

    def test_the_one_colour_check_names_a_mark_too_few_and_one_too_many(self):
        # Of the table's "oneColour" cards: Wirewood Channeler counts Elves,
        # Transdimensional Bovine makes two, Nykthos is {C} alone. Priest of
        # Titania makes {G} for each Elf, Bloom Tender one of each colour.
        engine = self.guard("hidden-legion").sim.mana_engine_lib
        deck = self.guard("hidden-legion").sim.DECK
        cases = (
            ("as declared", {}, []),
            ("a counter not marked", {"creatures": {"Wirewood Channeler": engine.Creature("WUBRG", per="Elf")}},
             ["hidden-legion: Wirewood Channeler: the table says of one colour; the declaration does not"]),
            ("two mana not marked", {"creatures": {"Transdimensional Bovine": engine.Creature("GW GW")}},
             ["hidden-legion: Transdimensional Bovine: the table says of one colour; the declaration does not"]),
            ("one of each colour out", {"creatures": {"Wirewood Channeler": engine.CreatureColours()}},
             ["hidden-legion: Wirewood Channeler: the table says of one colour; the declaration does not"]),
            ("a rock's two mana", {"rocks": {"Transdimensional Bovine": engine.Rock("{4}", "GW GW")}},
             ["hidden-legion: Transdimensional Bovine: the table says of one colour; the declaration does not"]),
            ("a deployed card's two mana", {"deployed_mana": {"Transdimensional Bovine": "GW GW"}},
             ["hidden-legion: Transdimensional Bovine: the table says of one colour; the declaration does not"]),
            ("two mana of a set colour", {"creatures": {"Transdimensional Bovine": engine.Creature("G G")}}, []),
            ("one colourless mana", {"lands": {**deck.lands, "Nykthos, Shrine to Nyx": engine.Land("C", 0)}}, []),
            ("a mark the table lacks", {"creatures": {"Priest of Titania": engine.Creature("G", "Elf", True)}},
             ["hidden-legion: Priest of Titania: declared of one colour; the table does not say so"]),
        )
        for label, change, problems in cases:
            with self.subTest(label):
                self.assertEqual(one_colour_misreadings(dataclasses.replace(deck, **change), self.table), problems)

    def test_accepted_differences_name_decks_with_a_module(self):
        decks = {p.stem.removeprefix("mana_simulation_").replace("_", "-")
                 for p in (ROOT / "scripts").glob("mana_simulation_*.py")}
        self.assertEqual({deck for deck, _ in ACCEPTED_DIFFERENCES} - decks, set())

    def test_the_guard_names_a_misread_land(self):
        # Ketria Triome: "This land enters tapped." Read as untapped, the
        # guard names it on its own land drops and as Flooded Strand's find.
        guard = self.guard("hidden-legion")
        engine, deck = guard.sim.mana_engine_lib, guard.sim.DECK
        misread = dataclasses.replace(deck.lands["Ketria Triome"], entry=engine.Untapped())
        misread = dataclasses.replace(deck, lands={**deck.lands, "Ketria Triome": misread})
        with patch.object(guard.sim, "_run_chunk", engine.ManaEngine(misread).run_chunk):
            problems = guard.problems(ACCEPTED_DIFFERENCES)
        self.assertTrue(problems, "the guard saw nothing")
        self.assertEqual([p for p in problems if "Ketria Triome" not in p], [])
        for probe in ("hidden-legion: Ketria Triome: drop:", "hidden-legion: Flooded Strand: fetch:Ketria Triome:"):
            with self.subTest(probe):
                self.assertIn(probe, "\n".join(problems))

    def test_the_table_reads_the_extra_boards_as_the_cards_say(self):
        got = {}
        for deck_id, card in EXTRA_BOARDS:
            probes = self.guard(deck_id).probes()
            for board in EXTRA_BOARDS[(deck_id, card)]:
                got[(deck_id, card, board["probe"])] = probes[(card, board["probe"])][1]()
        self.assertEqual(got, EXTRA_BOARD_READINGS)

    def test_the_guard_names_a_mana_card_no_probe_shows(self):
        # Mox Amber and Birgi make mana no guard board shows; unlisted, the
        # guard names them.
        problems = self.guard("chain-ignition").problems(ACCEPTED_DIFFERENCES, not_probed={})
        self.assertEqual(problems, [
            "chain-ignition: Birgi, God of Storytelling // Harnfel, Horn of Bounty: the table gives it mana and no "
            "probe shows it: probe it or list it in NOT_PROBED",
            "chain-ignition: Mox Amber: the table gives it mana and no probe shows it: probe it or list it in "
            "NOT_PROBED"])

    def test_the_table_reads_a_cast_turn_at_its_highest_point(self):
        # The cast turn's total and each colour: the higher of the lands
        # before the cast and the board once the card is paid for; the next
        # turn, every permanent untapped. Each reading: the totals of both
        # turns, then the colours of the cast turn, then of the next turn.
        # Sol Ring ({1}; {T}: Add {C}{C}), zada-hedron-grinder, from
        # Mountains: turn 1, the Mountain pays {1}, then {C}{C}: 2, {R} 1
        # (before the cast). Turn 2: two Mountains and {C}{C}: 4, {R} 2.
        # Mana Vault ({1}; doesn't untap; {T}: Add {C}{C}{C}), titan-
        # convergence, from Wastes: turn 1, {C}{C}{C} after the Wastes pays
        # {1}: 3. Turn 2: two Wastes, the Vault still tapped: 2.
        # Thran Dynamo ({4}; {T}: Add {C}{C}{C}): turn 4, four Wastes before
        # it (3 after it): 4. Turn 5: five Wastes and {C}{C}{C}: 8.
        # Rakdos Signet ({2}; {1}, {T}: Add {B}{R}), eternal-agony, paid by
        # its basics in name order (Mountain, Swamp): turn 2, two lands
        # before it, nothing after it (no land left for its {1}): 2, {B} 1,
        # {R} 1. Turn 3: Mountain, Swamp, Mountain and the Signet's one mana
        # of {B} or {R} (the table nets its {1}): 4, {B} 2, {R} 3.
        # Arcane Signet ({2}; {T}: Add one mana of any color in your
        # commander's color identity), gathering-shadow (U, B, R), paid by
        # its basics in name order: turn 2, Island and Mountain before it
        # ({B} 0), the Signet after them ({B} 1): 2, {U} 1, {B} 1, {R} 1.
        # Turn 3: Island, Mountain, Swamp and the Signet: 4, {U} 2, {B} 2,
        # {R} 2. The cast turn's {B} 1 is neither point 0's nor the next
        # turn's.
        cases = {("zada-hedron-grinder", "Sol Ring"): (2, 4, 1, 2),
                 ("titan-convergence", "Mana Vault"): (3, 2),
                 ("titan-convergence", "Thran Dynamo"): (4, 8),
                 ("eternal-agony", "Rakdos Signet"): (2, 4, 1, 1, 2, 3),
                 ("gathering-shadow", "Arcane Signet"): (2, 4, 1, 1, 1, 2, 2, 2)}
        got = {key: self.guard(key[0]).probes()[(key[1], "cast")][1]() for key in cases}
        self.assertEqual(got, cases)

    def test_cast_turn_not_observed_names_cast_probes(self):
        for deck_id, card in CAST_TURN_NOT_OBSERVED:
            with self.subTest(deck=deck_id, card=card):
                self.assertIn((card, "cast"), self.guard(deck_id).probes())

    def test_the_guard_names_a_stale_accepted_difference(self):
        # An accepted difference for a card the module reads as the table
        # does (a basic) and for a card no probe reads.
        accepted = {**ACCEPTED_DIFFERENCES,
                    ("hidden-legion", "Forest"): {"reads": {"mana": ["G"]}, "why": "probe"},
                    ("hidden-legion", "Probe Card"): {"reads": {}, "why": "probe"}}
        problems = self.guard("hidden-legion").problems(accepted)
        self.assertEqual(problems, [
            "hidden-legion: Forest: an accepted difference that no longer differs",
            "hidden-legion: Probe Card: an accepted difference for a card no probe reads"])


if __name__ == "__main__":
    unittest.main()
