#!/usr/bin/env python3
"""The official Commander Game Changers list and its five categories.

``data/game-changers.json`` holds the list as a ``categories`` object with
exactly the keys of CATEGORIES, each a non-empty list of card names, as the
WotC announcement "Commander Brackets Beta Update, December 14, 2026" sorts
them (owner-approved plan "Adopt the official Commander brackets of
2026-12-14", step 1). No name sits in two categories. ``fastMana`` is the
announcement's "Permanent Fast Mana" category.

``load_game_changers`` is the one reader of that file: scripts/
check_game_changers.py and scripts/generate_candidate_pool.py both call it, and
it raises GameChangersError, naming the defect, on:
- a path where ``Path.exists`` is false: "file is missing";
- a file that exists but cannot be read (an OSError on reading, such as a
  directory at the path or a permission error) or is not UTF-8, each by name;
- text on which ``json.loads`` raises ``json.JSONDecodeError``;
- a key repeated in any JSON object (a repeated category key or ``categories``);
- a top level that is not an object, the old flat ``cards`` shape, and a
  ``categories`` that is missing or not an object;
- a missing or extra category key, and a category that is not a non-empty list;
- a name that is not a string, is blank, has leading or trailing whitespace, or
  holds " // " (the list names a two-faced card by its front face, as the
  candidate pool compares it);
- a name listed twice within or across categories, compared case-insensitively
  (casefolded); the names are returned as written.
The TypeScript mirror
(web/src/data/gameChangers.ts) keeps a flat list of the same names, which
check_game_changers.py compares by name.
"""

from __future__ import annotations

import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
GAME_CHANGERS_FILE = PROJECT_ROOT / "data" / "game-changers.json"

# The keys of the announcement's five categories: Permanent Fast Mana,
# Disruption, Tutors, Resource Advantage and Combo Pieces.
CATEGORIES = ("fastMana", "disruption", "tutors", "resourceAdvantage", "comboPieces")


class GameChangersError(ValueError):
    """The Game Changers file is missing or malformed."""


def load_game_changers(path: Path) -> tuple[frozenset[str], dict[str, frozenset[str]]]:
    """Return (every name on the list, category -> its names) from ``path``.

    Raises GameChangersError naming the defect when the file is not exactly
    the categories shape described in the module docstring.
    """
    if not path.exists():
        raise GameChangersError(f"{path}: file is missing")
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as e:
        raise GameChangersError(f"{path}: not valid UTF-8 ({e})") from e
    except OSError as e:
        raise GameChangersError(f"{path}: cannot be read ({type(e).__name__}: {e})") from e

    def unique_keys(pairs: list[tuple[str, object]]) -> dict:
        obj: dict = {}
        for key, value in pairs:
            if key in obj:
                raise GameChangersError(f"{path}: repeats the key {key!r}")
            obj[key] = value
        return obj

    try:
        data = json.loads(text, object_pairs_hook=unique_keys)
    except json.JSONDecodeError as e:
        raise GameChangersError(f"{path}: not valid JSON ({e})") from e
    if not isinstance(data, dict):
        raise GameChangersError(f"{path}: top level is {type(data).__name__}, not an object")
    if "cards" in data:
        raise GameChangersError(
            f"{path}: holds the old flat 'cards' list; the list is a 'categories' object "
            f"with the keys {', '.join(CATEGORIES)}"
        )
    categories = data.get("categories")
    if not isinstance(categories, dict):
        raise GameChangersError(f"{path}: 'categories' is missing or not an object")
    missing = [key for key in CATEGORIES if key not in categories]
    extra = sorted(key for key in categories if key not in CATEGORIES)
    if missing:
        raise GameChangersError(f"{path}: missing category key(s) {missing}")
    if extra:
        raise GameChangersError(f"{path}: unknown category key(s) {extra}")

    seen: dict[str, tuple[str, str]] = {}  # casefolded name -> (name as written, category)
    out: dict[str, frozenset[str]] = {}
    for key in CATEGORIES:
        names = categories[key]
        if not isinstance(names, list) or not names:
            raise GameChangersError(f"{path}: category {key!r} is not a non-empty list")
        for name in names:
            if not isinstance(name, str):
                raise GameChangersError(f"{path}: category {key!r} holds a non-string {name!r}")
            if not name.strip():
                raise GameChangersError(f"{path}: category {key!r} holds a blank name {name!r}")
            if name != name.strip():
                raise GameChangersError(
                    f"{path}: category {key!r} holds a name with leading or trailing whitespace {name!r}"
                )
            if " // " in name:
                raise GameChangersError(
                    f"{path}: category {key!r} holds {name!r}: the list names a two-faced card by its front face"
                )
            folded = name.casefold()
            if folded in seen:
                first, first_key = seen[folded]
                where = f"twice in {key!r}" if first_key == key else f"in both {first_key!r} and {key!r}"
                spelling = "" if first == name else f" (as {first!r})"
                raise GameChangersError(f"{path}: {name!r} is listed {where}{spelling}")
            seen[folded] = (name, key)
        out[key] = frozenset(names)
    return frozenset(name for name, _key in seen.values()), out
