"""What the tests share: how many games a full comparison plays, how two
records are compared and what a refusal names."""

import os
import re

from python_baseline import fingerprint


def games_a_deck() -> int:
    text = os.environ.get("BLOOD_PARITY_GAMES", "100000")
    if not re.fullmatch("0*[1-9][0-9]*", text):
        raise ValueError(f"BLOOD_PARITY_GAMES={text!r}: the games a deck are a whole number of 1 or more")
    return int(text)


GAMES = games_a_deck()


def differences(expected: dict, found: dict) -> dict:
    """The keys under which two records differ, each with both values. They are
    compared as the baseline's fingerprint reads them: by their JSON, where a
    Counter's zero, a float and a bool differ from none, an int and an int
    (``==`` takes them for equal)."""
    return {key: (expected.get(key), found.get(key)) for key in {**expected, **found}
            if fingerprint(expected.get(key)) != fingerprint(found.get(key))}


def named(message: str, decklist: list[str]) -> set[str]:
    """What a refusal names: the cards of the decklist and the ``{symbols}`` in
    its message, but {X}, which stands after the symbol refused in the list of
    what is read."""
    return ({name for name in decklist if name in message} | set(re.findall(r"\{[^{}]+\}", message))) - {"{X}"}
