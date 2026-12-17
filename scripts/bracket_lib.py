#!/usr/bin/env python3
"""The official Commander brackets of 2026-12-14: labels, limits, floor, land-denial rulings, and the Game Changers list.

Owner-approved plan "Adopt the official Commander brackets of 2026-12-14",
steps 1 and 2. Each abstraction is declared here once:
- BRACKETS and ``parse_label``: a deck's ``bracket`` label is one of the
  strings "3", "4" and "5" (the official numbers; the old "+" and "-"
  sub-labels, integers and Roman numerals are refused).
- BRACKET_LIMITS: the printed, countable limits of each bracket (Game
  Changers, fast-mana Game Changers, two-card combos, land denial).
- ``floor_bracket``: the lowest bracket whose limits a deck's facts meet, with
  one reason per breached class.
- ``landDenialRulings`` (``land_denial_errors``, ``present_rulings``): the
  owner's stored land-denial rulings, required on every deck.
- ``name_errors``: the deck's names that are not card names (the commander,
  the partner, each decklist entry), the one report of them that
  scripts/validate_deck_json.py and scripts/check_game_changers.py print.

The Game Changers list:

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
from dataclasses import dataclass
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


# ─── labels ───────────────────────────────────────────────────────────────────

# The official bracket numbers a deck may be labelled with. Brackets 1 and 2
# are not used by any deck of this repo; a label is the owner's call, never
# below the deck's floor.
BRACKETS = (3, 4, 5)
LABELS = tuple(str(b) for b in BRACKETS)


class LabelError(ValueError):
    """A deck's ``bracket`` is not one of the strings in LABELS."""


def parse_label(value: object) -> int:
    """The bracket a deck's ``bracket`` value names: 3, 4 or 5.

    Accepts only the strings "3", "4" and "5". Raises LabelError naming the
    value on anything else: a missing or null value, an integer, a sub-label
    such as "4-" or "3+", a number outside BRACKETS, padding or a Roman numeral.
    """
    if value is None:
        raise LabelError("bracket is missing or null; it must be one of the strings " + _LABELS_TEXT)
    if not isinstance(value, str) or value not in LABELS:
        raise LabelError(f"bracket {value!r} is not one of the strings {_LABELS_TEXT}")
    return int(value)


_LABELS_TEXT = ", ".join(repr(label) for label in LABELS)


# ─── limits and floor ─────────────────────────────────────────────────────────

@dataclass(frozen=True)
class Limits:
    """A bracket's printed, countable limits. None means no limit."""

    game_changers: int | None
    fast_mana: int | None
    two_card_combos: int | None
    land_denial: bool


# The WotC announcement "Commander Brackets Beta Update, December 14, 2026":
# Bracket 3 allows up to 3 Game Changers, no fast-mana Game Changer, no
# two-card combo and no mass land denial; Bracket 4 up to 6 Game Changers, of
# which up to 3 fast mana, any two-card combo and no mass land denial; Bracket 5
# has no limit. The one place to change when a beta check-in moves a limit.
BRACKET_LIMITS: dict[int, Limits] = {
    3: Limits(game_changers=3, fast_mana=0, two_card_combos=0, land_denial=False),
    4: Limits(game_changers=6, fast_mana=3, two_card_combos=None, land_denial=False),
    5: Limits(game_changers=None, fast_mana=None, two_card_combos=None, land_denial=True),
}


@dataclass(frozen=True)
class DeckFacts:
    """The countable facts the floor reads, each as the names behind it.

    ``two_card_combos`` holds each complete two-card combo's card names;
    ``land_denial`` each "present" ruling's card names.
    """

    game_changers: tuple[str, ...] = ()
    fast_mana: tuple[str, ...] = ()
    two_card_combos: tuple[tuple[str, ...], ...] = ()
    land_denial: tuple[tuple[str, ...], ...] = ()


def _forced(count: int, limit_of) -> int:
    """The lowest bracket whose limit ``limit_of(Limits)`` admits ``count``."""
    for bracket in BRACKETS:
        limit = limit_of(BRACKET_LIMITS[bracket])
        if limit is None or count <= limit:
            return bracket
    raise AssertionError("the highest bracket must have no limit")


def floor_bracket(facts: DeckFacts) -> tuple[int, list[str]]:
    """Return (floor, reasons): the lowest bracket in BRACKETS whose printed,
    countable limits the facts meet, and one reason per class that breaches a
    lower bracket's limit.

    Each reason is worded as the highest limit its class exceeds, e.g. "7 Game
    Changers exceed Bracket 4's 6 (...)". Reasons are ordered by the bracket
    they force, highest first; ties go land denial, Game Changers, fast mana,
    two-card combos. The floor reads printed limits only: intent (a recurred
    extra-turn spell, a pilot's use of a card) is the owner's review.
    """
    classes = [
        (
            _forced(1 if facts.land_denial else 0,
                    lambda limits: None if limits.land_denial else 0),
            lambda bracket: (
                f"{_count(len(facts.land_denial), 'land-denial ruling')} present "
                f"exceed{'s' if len(facts.land_denial) == 1 else ''} Bracket {bracket}'s none "
                f"({', '.join(' + '.join(cards) for cards in facts.land_denial)})"
            ),
        ),
        (
            _forced(len(facts.game_changers), lambda limits: limits.game_changers),
            lambda bracket: _exceeds(facts.game_changers, "Game Changer", bracket,
                                     BRACKET_LIMITS[bracket].game_changers),
        ),
        (
            _forced(len(facts.fast_mana), lambda limits: limits.fast_mana),
            lambda bracket: _exceeds(facts.fast_mana, "fast-mana Game Changer", bracket,
                                     BRACKET_LIMITS[bracket].fast_mana),
        ),
        (
            _forced(len(facts.two_card_combos), lambda limits: limits.two_card_combos),
            lambda bracket: _exceeds([" + ".join(cards) for cards in facts.two_card_combos],
                                     "two-card combo", bracket, BRACKET_LIMITS[bracket].two_card_combos),
        ),
    ]
    floor = max(forced for forced, _reason in classes)
    breached = [(forced, order, reason) for order, (forced, reason) in enumerate(classes) if forced > BRACKETS[0]]
    breached.sort(key=lambda item: (-item[0], item[1]))
    # The highest limit a class exceeds is the one of the bracket just below the one it forces.
    return floor, [reason(BRACKETS[BRACKETS.index(forced) - 1]) for forced, _order, reason in breached]


def _count(n: int, noun: str) -> str:
    return f"{n} {noun}{'' if n == 1 else 's'}"


def _exceeds(names, noun: str, bracket: int, limit: int) -> str:
    verb = "exceeds" if len(names) == 1 else "exceed"
    return f"{_count(len(names), noun)} {verb} Bracket {bracket}'s {limit} ({', '.join(sorted(names))})"


# ─── land-denial rulings ──────────────────────────────────────────────────────

# Every deck.json holds ``landDenialRulings``: a list of {"cards": [...],
# "ruling": "present" | "none"}, the owner's call on whether a card or a set of
# cards in the deck is land denial in the sense of the official definition
# (an empty list where nothing is ruled). The card sets are unordered and
# unique within a deck; each card is named exactly as the deck lists it (the
# commander, the partner or a decklist entry). Each ruling's date and reason go
# into the deck's ``sources``. Land denial is never computed: a "present"
# ruling sets the floor to 5.
RULINGS_FIELD = "landDenialRulings"
RULING_KEYS = frozenset({"cards", "ruling"})
RULING_VALUES = ("present", "none")


_ABSENT = object()


@dataclass(frozen=True)
class _NotAnObject:
    """A decklist entry that is not an object, as written."""

    entry: object


def _named_cards(deck: dict) -> list[tuple[str, object]]:
    """(where, value) for the commander, the partner and each decklist entry's
    name, as written; the value is _ABSENT where the key is absent, and a
    decklist entry that is not an object is (``decklist[i]``, _NotAnObject)."""
    named = [(key, deck.get(key, _ABSENT)) for key in ("commander", "partner")]
    decklist = deck.get("decklist")
    if isinstance(decklist, list):
        named += [(f"decklist[{i}] name", entry.get("name", _ABSENT)) if isinstance(entry, dict)
                  else (f"decklist[{i}]", _NotAnObject(entry)) for i, entry in enumerate(decklist)]
    return named


def name_errors(deck: dict) -> list[str]:
    """Each name of the deck that is not a card name, worded for a report: a
    commander that is absent or not a non-empty string (null included), a
    decklist that is present and not a list, a decklist entry that is not an
    object, a decklist entry whose name is missing or not a non-empty string
    (null included), and a partner that is neither absent, null nor a
    non-empty string. scripts/validate_deck_json.py
    reports them through land_denial_errors; scripts/check_game_changers.py
    reports them in its fleet recount and checks such a deck no further."""
    errors = []
    for where, value in _named_cards(deck):
        if isinstance(value, str) and value:
            continue
        if isinstance(value, _NotAnObject):
            errors.append(f"{where} {value.entry!r} is not an object")
        elif value is _ABSENT:
            if where != "partner":
                errors.append(f"{where} is missing")
        elif not (where == "partner" and value is None):
            errors.append(f"{where} {value!r} is not a card name")
    decklist = deck.get("decklist", [])
    if not isinstance(decklist, list):
        errors.append(f"decklist is {type(decklist).__name__}, not a list")
    return errors


def deck_card_names(deck: dict) -> set[str]:
    """The names a ruling may hold: the commander, the partner and each decklist entry, as written."""
    return {name for _where, name in _named_cards(deck) if isinstance(name, str) and name}


def land_denial_errors(deck: dict) -> list[str]:
    """Each defect of the deck's ``landDenialRulings``, worded for a report.

    Refuses a missing field, a value that is not a list, an entry that is not
    an object with exactly the keys "cards" and "ruling", a ruling other than
    "present" or "none", a "cards" value that is not a non-empty list of
    strings, a card named twice in one entry, a card not in the deck and a card
    set already ruled in an earlier entry (in any order). The names no ruling
    can name come first, whatever the field holds (``name_errors``): a
    commander that is absent or not a non-empty string (null included), a
    decklist that is present and not a list, a decklist entry that is not an
    object, a decklist entry whose name is missing, null or not a non-empty
    string, and a partner that is present and neither null nor a non-empty
    string; a null or absent partner is allowed.
    """
    errors = name_errors(deck)
    if RULINGS_FIELD not in deck:
        return [*errors, f"{RULINGS_FIELD} is missing; write [] when nothing is ruled"]
    rulings = deck[RULINGS_FIELD]
    if not isinstance(rulings, list):
        return [*errors, f"{RULINGS_FIELD} is {type(rulings).__name__}, not a list"]
    in_deck = deck_card_names(deck)
    seen: dict[frozenset[str], int] = {}
    for index, entry in enumerate(rulings):
        where = f"{RULINGS_FIELD}[{index}]"
        if not isinstance(entry, dict) or set(entry) != RULING_KEYS:
            keys = sorted(entry) if isinstance(entry, dict) else type(entry).__name__
            errors.append(f"{where} must be an object with exactly the keys 'cards' and 'ruling', not {keys}")
            continue
        if entry["ruling"] not in RULING_VALUES:
            errors.append(f"{where}: ruling {entry['ruling']!r} is not 'present' or 'none'")
        cards = entry["cards"]
        if not isinstance(cards, list) or not cards or not all(isinstance(c, str) and c for c in cards):
            errors.append(f"{where}: cards {cards!r} is not a non-empty list of card names")
            continue
        twice = sorted({c for c in cards if cards.count(c) > 1})
        if twice:
            errors.append(f"{where}: names {twice} more than once")
        missing = [c for c in cards if c not in in_deck]
        if missing:
            errors.append(f"{where}: {missing} not in the deck (commander, partner or decklist, as written)")
        key = frozenset(cards)
        if key in seen:
            errors.append(f"{where}: rules the same card set as {RULINGS_FIELD}[{seen[key]}]")
        else:
            seen[key] = index
    return errors


def present_rulings(deck: dict) -> tuple[tuple[str, ...], ...]:
    """The card sets of the deck's "present" rulings, in file order (call after land_denial_errors is empty)."""
    return tuple(tuple(entry["cards"]) for entry in deck[RULINGS_FIELD] if entry["ruling"] == "present")
