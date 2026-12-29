"""What the goldfish tests share."""

import random

import goldfish_reference
from records import GAMES

GOLDFISH_GAMES = min(GAMES, goldfish_reference.exporter.GOLDFISH_GAMES)      # a deck; the export's 10,000 at most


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
