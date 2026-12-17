#!/usr/bin/env python3
"""Game Changers drift check and bracket floor check (DEC-396, trigger 1 of the fleet re-audit policy).

Output has three classes. Integrity failures exit 1 at once: a Game Changers
file that bracket_lib.load_game_changers refuses (naming the defect), before
any check; and, after the fleet recount and before the floor check, a matcher
index or card-metadata file that cannot be read, or a matcher index that
sync_spellbook_combos.check_matcher_index refuses (naming the defect).
Problems exit 1 after every check has run. Advisories exit 0. The checks run
in the order below; `--offline` skips the first and runs the rest.

1. **List drift** — diff the names of `data/game-changers.json` (the union
   of its five categories) against the live Scryfall
   `format:commander is:gamechanger` search (paginated; Scryfall requires a
   User-Agent header, per DEC-370). Skip with `--offline`. Every page goes
   through scryfall_api, which keeps Scryfall's rate limit; a 429 ends the
   run with exit code 1 before the other checks (DEC-1076).
2. **Mirror sync** — the `web/src/data/gameChangers.ts` copy, a flat list,
   must contain the exact same card set as the JSON source of truth.
3. **Fleet recount** — every deck's `gameChangers` field must equal the count
   of its `commander`, `partner` and `decklist` names on the GC list (front
   face for MDFCs). A commander that is not a non-empty string (absent
   included), or a partner that is neither absent, null nor a non-empty
   string, is reported; whether a name is a real card is
   `validate_deck_json.py`'s check.
4. **Floor check** (owner-approved plan "Adopt the official Commander brackets
   of 2026-12-14", step 2) — each deck's label (bracket_lib.parse_label) must
   be at or above its floor (bracket_lib.floor_bracket) over printed,
   countable limits: its Game Changers, its fast-mana Game Changers (the
   list's `fastMana` category), its two-card combos and its "present"
   land-denial rulings (`landDenialRulings`, checked by
   bracket_lib.land_denial_errors). A two-card combo is a complete Commander
   Spellbook combo of exactly two cards, the commander counting as one,
   computed from the committed matcher index (`data/spellbook/
   matcher-index.json`) by sync_spellbook_combos.index_included, once
   check_matcher_index has passed it: no private file and no network. One floor line per deck, each saying "printed limits
   only; intent reviewed by the owner". A label under its floor, an
   unreadable label and malformed rulings are problems. Nothing is demoted:
   the label is the owner's call, never below the floor.
5. **Advisories** (exit 0) — a deck's cards whose `data/card-metadata.json`
   text (the front face, and `back_face` where the file keeps one) holds
   "extra turn", case-insensitive, listed by name for a human read (a card
   that gives an opponent the extra turn, such as Emrakul, the Promised End,
   is read out by hand); flagged as a count when a Bracket 3 deck lists more
   than one. A complete combo that produces "Mass Land Denial" in Spellbook's
   features and that no ruling covers: a "present" ruling covers a combo
   that holds all its cards, a "none" ruling only the combo whose cards are
   exactly its cards. A deck card absent from card-metadata.json, whose
   text the extra-turn read cannot see.

Policy context: AGENTS.md "Fleet Re-Audit Policy". On list drift, update the
JSON + TS copies together, then re-run for the corrected fleet recount.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bracket_lib  # noqa: E402
import scryfall_api  # noqa: E402
import sync_spellbook_combos  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parent.parent
GC_TS = PROJECT_ROOT / "web" / "src" / "data" / "gameChangers.ts"
INDEX_JSON = PROJECT_ROOT / "data" / "index.json"
COMMANDERS_DIR = PROJECT_ROOT / "data" / "commanders"
MATCHER_INDEX = PROJECT_ROOT / "data" / "spellbook" / "matcher-index.json"
CARD_METADATA = PROJECT_ROOT / "data" / "card-metadata.json"
FLOOR_NOTE = "printed limits only; intent reviewed by the owner"

SCRYFALL_SEARCH = "https://api.scryfall.com/cards/search"


def front_face(name: str) -> str:
    return name.split(" // ")[0]


def fetch_remote_gc_names() -> set[str]:
    query = urllib.parse.quote("format:commander is:gamechanger")
    url = f"{SCRYFALL_SEARCH}?q={query}"
    names: set[str] = set()
    while url:
        page = json.loads(scryfall_api.request(url))
        names.update(front_face(card["name"]) for card in page["data"])
        url = page.get("next_page")
    return names


def parse_ts_mirror() -> set[str]:
    text = GC_TS.read_text(encoding="utf-8")
    match = re.search(r"GAME_CHANGERS[^=]*=\s*\[(.*?)\]", text, re.DOTALL)
    if not match:
        raise ValueError(f"could not find GAME_CHANGERS array in {GC_TS}")
    return {
        m.group(2).replace("\\'", "'").replace('\\"', '"')
        for m in re.finditer(r"(['\"])((?:\\.|(?!\1).)*)\1", match.group(1))
    }


def fleet_decks() -> list[tuple[str, dict | None]]:
    """(id, deck or None when its deck.json is missing) for each entry of data/index.json."""
    index = json.loads(INDEX_JSON.read_text(encoding="utf-8"))
    decks = []
    for entry in index["commanders"]:
        deck_path = COMMANDERS_DIR / entry["id"] / "deck.json"
        decks.append((entry["id"], json.loads(deck_path.read_text(encoding="utf-8")) if deck_path.exists() else None))
    return decks


def root_problems(deck_id: str, deck: dict) -> list[str]:
    """The commander must be a non-empty string; a partner may also be absent
    or null. validate_deck_json.py checks that a name is a real card."""
    roots = {"commander": deck.get("commander"), "partner": deck.get("partner")}
    return [f"{deck_id}: {key} {value!r} is not a card name" for key, value in roots.items()
            if not (isinstance(value, str) and value) and not (key == "partner" and value is None)]


def deck_game_changers(deck: dict, gc_names: set[str]) -> list[str]:
    """The deck's cards on the list, sorted: the commander and a partner are
    part of the 100-card deck, and one the decklist also lists counts once
    (compared by front face)."""
    names = [card["name"] for card in deck.get("decklist", [])]
    faces = {front_face(name) for name in names}
    names += [deck.get(key) for key in ("commander", "partner")
              if deck.get(key) and front_face(deck[key]) not in faces]
    return sorted(name for name in names if front_face(name) in gc_names)


def check_fleet(gc_names: set[str]) -> list[str]:
    problems: list[str] = []
    for deck_id, deck in fleet_decks():
        if deck is None:
            problems.append(f"{deck_id}: missing deck.json")
            continue
        bad = root_problems(deck_id, deck)
        if bad:
            problems.extend(bad)
            continue
        actual = deck_game_changers(deck, gc_names)
        field = deck.get("gameChangers")
        if field != len(actual):
            problems.append(
                f"{deck_id}: gameChangers field {field} != recount {len(actual)} ({actual})"
            )
    return problems


def extra_turn_cards(deck: dict, metadata: dict) -> tuple[list[str], list[str]]:
    """(cards whose text holds "extra turn", deck cards card-metadata.json lacks), each sorted."""
    names = {card["name"] for card in deck.get("decklist", [])}
    names |= {deck[key] for key in ("commander", "partner") if deck.get(key)}
    found, unread = [], []
    for name in sorted(names):
        entry = metadata.get(name)
        if not isinstance(entry, dict):
            unread.append(name)
            continue
        texts = [entry.get("oracle_text") or "", (entry.get("back_face") or {}).get("oracle_text") or ""]
        if any("extra turn" in text.lower() for text in texts):
            found.append(name)
    return found, unread


def check_floors(
    gc_names: set[str], fast_mana: set[str], index: dict, metadata: dict,
) -> tuple[list[str], list[str], list[str]]:
    """(floor lines, problems, advisories) over the fleet. Call after
    sync_spellbook_combos.check_matcher_index has passed the index."""
    card_name = {card_id: card["n"] for card_id, card in index["cards"].items()}
    lines: list[str] = []
    problems: list[str] = []
    advisories: list[str] = []
    for deck_id, deck in fleet_decks():
        if deck is None or root_problems(deck_id, deck):
            continue  # reported by the fleet recount
        try:
            label = bracket_lib.parse_label(deck.get("bracket"))
        except bracket_lib.LabelError as e:
            problems.append(f"{deck_id}: {e}")
            continue
        ruling_errors = bracket_lib.land_denial_errors(deck)
        if ruling_errors:
            problems.extend(f"{deck_id}: {error}" for error in ruling_errors)
            continue

        game_changers = deck_game_changers(deck, gc_names)
        rows = sync_spellbook_combos.index_included(index, deck)
        pairs = tuple(tuple(sorted(card_name[str(c)] for c in row["u"])) for row in rows if len(row["u"]) == 2)
        facts = bracket_lib.DeckFacts(
            game_changers=tuple(game_changers),
            fast_mana=tuple(name for name in game_changers if front_face(name) in fast_mana),
            two_card_combos=pairs,
            land_denial=bracket_lib.present_rulings(deck),
        )
        floor, reasons = bracket_lib.floor_bracket(facts)
        detail = f": {'; '.join(reasons)}" if reasons else ""
        lines.append(f"{deck_id}: label {label}, floor {floor} ({FLOOR_NOTE}){detail}")
        if label < floor:
            problems.append(f"{deck_id}: label {label} is under its floor {floor} ({FLOOR_NOTE}){detail}")

        extra, unread = extra_turn_cards(deck, metadata)
        if extra:
            flag = (f"{len(extra)} extra-turn cards in a Bracket 3 deck"
                    if label == 3 and len(extra) > 1 else "extra-turn text")
            advisories.append(f"{deck_id}: {flag}, read by hand: {', '.join(extra)}")
        if unread:
            advisories.append(f"{deck_id}: not in card-metadata.json, extra-turn text not read: {', '.join(unread)}")

        # Cards match by name_keys. A "present" ruling covers a combo that holds
        # all its cards; a "none" ruling only the combo whose cards are its cards.
        rulings = [(entry["ruling"], [sync_spellbook_combos.name_keys(card) for card in entry["cards"]])
                   for entry in deck[bracket_lib.RULINGS_FIELD]]
        for row in rows:
            if not any(index["features"][str(f)] == sync_spellbook_combos.MASS_LAND_DENIAL for f in row["p"]):
                continue
            names = [card_name[str(c)] for c in row["u"]]
            combo = [sync_spellbook_combos.name_keys(name) for name in names]

            def holds(outer: list[set[str]], inner: list[set[str]]) -> bool:
                return all(any(keys & other for other in outer) for keys in inner)

            if not any(holds(combo, cards) and (ruling == "present" or holds(cards, combo))
                       for ruling, cards in rulings):
                advisories.append(
                    f"{deck_id}: \"{sync_spellbook_combos.MASS_LAND_DENIAL}\" combo {row['id']} "
                    f"({' + '.join(sorted(names))}) is covered by no land-denial ruling"
                )
    return lines, problems, advisories


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--offline",
        action="store_true",
        help="skip the live Scryfall diff; the mirror sync, fleet recount, floor check and advisories still run",
    )
    args = parser.parse_args()

    try:
        names, categories = bracket_lib.load_game_changers(bracket_lib.GAME_CHANGERS_FILE)
    except bracket_lib.GameChangersError as e:
        print(f"  FAIL: {e}")
        return 1
    local = {front_face(n) for n in names}
    problems: list[str] = []

    if args.offline:
        print("list drift: SKIPPED (--offline)")
    else:
        try:
            remote = fetch_remote_gc_names()
        except scryfall_api.ScryfallRateLimited as e:
            print(f"list drift: {e}")
            return 1
        added = sorted(remote - local)
        removed = sorted(local - remote)
        if added or removed:
            problems.append(f"list drift: +{added} -{removed}")
        print(f"list drift: {'DRIFT' if added or removed else 'ok'} "
              f"(local {len(local)}, scryfall {len(remote)})")

    ts_names = {front_face(n) for n in parse_ts_mirror()}
    if ts_names != local:
        problems.append(
            f"ts mirror out of sync: ts-only {sorted(ts_names - local)}, "
            f"json-only {sorted(local - ts_names)}"
        )
    print(f"ts mirror: {'OUT OF SYNC' if ts_names != local else 'ok'} ({len(ts_names)} cards)")

    fleet_problems = check_fleet(local)
    problems.extend(fleet_problems)
    print(f"fleet recount: {len(fleet_problems)} problem(s)")

    try:
        index = json.loads(MATCHER_INDEX.read_text(encoding="utf-8"))
        sync_spellbook_combos.check_matcher_index(index)
        metadata = json.loads(CARD_METADATA.read_text(encoding="utf-8"))
        fast_mana = {front_face(n) for n in categories["fastMana"]}
        lines, floor_problems, advisories = check_floors(local, fast_mana, index, metadata)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, sync_spellbook_combos.MatcherIndexError,
            KeyError, TypeError, AttributeError) as e:
        print(f"  FAIL: matcher index {MATCHER_INDEX} or card metadata {CARD_METADATA} "
              f"cannot be read ({type(e).__name__}: {e})")
        return 1
    problems.extend(floor_problems)
    print(f"floor check: {len(floor_problems)} problem(s)")
    for line in lines:
        print(f"  floor: {line}")
    print(f"advisories: {len(advisories)}")
    for advisory in advisories:
        print(f"  advisory: {advisory}")

    for problem in problems:
        print(f"  FAIL: {problem}")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
