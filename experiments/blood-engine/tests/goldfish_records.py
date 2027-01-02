"""What the goldfish tests share."""

import json
import os
import random
import re

import goldfish_reference
import python_baseline


def games_a_deck() -> int:
    text = os.environ.get("BLOOD_PARITY_GAMES", "10000")
    if not re.fullmatch("0*[1-9][0-9]*", text):
        raise ValueError(f"BLOOD_PARITY_GAMES={text!r}: the games a deck are a whole number of 1 or more")
    return int(text)


GOLDFISH_GAMES = min(games_a_deck(), goldfish_reference.exporter.GOLDFISH_GAMES)     # the export's 10,000 at most
EXPORTED = 10_000               # the games a deck of the committed figures


def canon(value) -> str:
    """A text of a value that tells an int from a float or a bool, a Counter from
    a dict, and a zero count from none; the order of the keys is kept."""
    if isinstance(value, dict):
        return f"{type(value).__name__}{{{','.join(f'{canon(key)}:{canon(each)}' for key, each in value.items())}}}"
    if isinstance(value, list):
        return f"[{','.join(map(canon, value))}]"
    return repr(value)


def generator() -> int:
    """The state of Python's generator, as one number."""
    return hash(random.getstate())


def of_names(deck: goldfish_reference.Deck, cards: list[str]) -> list[int]:
    return [deck.names.index(card) for card in cards]


def published(deck: goldfish_reference.Deck) -> str:
    """The two sections as an export of GOLDFISH_GAMES games writes them. The
    exporter's own count of games is the caller's to set."""
    if GOLDFISH_GAMES == EXPORTED:
        file = python_baseline.PROJECT_ROOT / "data" / "commanders" / deck.deck_id / "simulation.json"
        committed = json.loads(file.read_text())
        return json.dumps([committed["goldfish"], committed["reliabilityMetrics"]["comboAssembly"]])
    return json.dumps(goldfish_reference.exporter.compute_goldfish_section(*deck.section_args))
