"""The per-deck mana modules name only cards in their deck.

Each ``scripts/mana_simulation_{deck}.py`` keeps tables keyed by card name
(rocks, dorks, ramp, land colours, tapped lands, cast-order lists, engine
payoffs) and code that tests a card name. An entry for a card the deck no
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
"""

import ast
import json
import unittest
from pathlib import Path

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


if __name__ == "__main__":
    unittest.main()
