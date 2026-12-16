#!/usr/bin/env python3
"""Game Changers drift check (DEC-396, trigger 1 of the fleet re-audit policy).

Three checks, any failure exits 1:

1. **List drift** — diff the names of `data/game-changers.json` (the union
   of its five categories, read by bracket_lib.load_game_changers, which
   refuses a malformed file: exit 1 naming the defect) against the live Scryfall
   `format:commander is:gamechanger` search (paginated; Scryfall requires a
   User-Agent header, per DEC-370). Skip with `--offline`. Every page goes
   through scryfall_api, which keeps Scryfall's rate limit; a 429 ends the
   run with exit code 1 before the other checks (DEC-1076).
2. **Mirror sync** — the `web/src/data/gameChangers.ts` copy, a flat list,
   must contain the exact same card set as the JSON source of truth.
3. **Fleet recount** — every deck's `gameChangers` field must equal the count
   of its `commander`, `partner` and `decklist` names on the GC list (front
   face for MDFCs), and the count must respect the bracket cap: brackets 1-3
   and 3+ cap at 3 GCs, 4-/4/4+/5 are uncapped. No deck has its own cap (the
   user, DEC-687, superseding DEC-369's verdant-tide <= 1): a count over the
   bracket cap means the label moves. A commander that is not a non-empty
   string (absent included), or a partner that is neither absent, null nor a
   non-empty string, is reported; whether a name is a real card is
   `validate_deck_json.py`'s check.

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

PROJECT_ROOT = Path(__file__).resolve().parent.parent
GC_TS = PROJECT_ROOT / "web" / "src" / "data" / "gameChangers.ts"
INDEX_JSON = PROJECT_ROOT / "data" / "index.json"
COMMANDERS_DIR = PROJECT_ROOT / "data" / "commanders"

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


def bracket_cap(bracket: str | None) -> int | None:
    if bracket is None:
        return None
    base = bracket.rstrip("+-")
    return 3 if base in {"1", "2", "3"} else None


def check_fleet(gc_names: set[str]) -> list[str]:
    problems: list[str] = []
    index = json.loads(INDEX_JSON.read_text(encoding="utf-8"))
    for entry in index["commanders"]:
        deck_id = entry["id"]
        deck_path = COMMANDERS_DIR / deck_id / "deck.json"
        if not deck_path.exists():
            problems.append(f"{deck_id}: missing deck.json")
            continue
        deck = json.loads(deck_path.read_text(encoding="utf-8"))
        # The commander and a partner are part of the 100-card deck; one the
        # decklist also lists is counted once. Each must be a non-empty string,
        # except that a partner may be absent or null; validate_deck_json.py
        # checks that a name is a real card.
        roots = {"commander": deck.get("commander"), "partner": deck.get("partner")}
        bad = [key for key, value in roots.items()
               if not (isinstance(value, str) and value) and not (key == "partner" and value is None)]
        if bad:
            problems.extend(f"{deck_id}: {key} {roots[key]!r} is not a card name" for key in bad)
            continue
        names = [card["name"] for card in deck.get("decklist", [])]
        faces = {front_face(name) for name in names}
        names += [name for name in roots.values() if name and front_face(name) not in faces]
        actual = sorted(name for name in names if front_face(name) in gc_names)
        field = deck.get("gameChangers")
        if field != len(actual):
            problems.append(
                f"{deck_id}: gameChangers field {field} != recount {len(actual)} ({actual})"
            )
        cap = bracket_cap(deck.get("bracket"))
        if cap is not None and len(actual) > cap:
            problems.append(
                f"{deck_id}: {len(actual)} GCs exceeds bracket cap {cap} "
                f"(bracket {deck.get('bracket')}): {actual}"
            )
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--offline",
        action="store_true",
        help="skip the live Scryfall diff (mirror sync + fleet recount only)",
    )
    args = parser.parse_args()

    try:
        names, _categories = bracket_lib.load_game_changers(bracket_lib.GAME_CHANGERS_FILE)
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

    for problem in problems:
        print(f"  FAIL: {problem}")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
