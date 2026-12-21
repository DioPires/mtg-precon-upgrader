#!/usr/bin/env python3
"""Validate commander deck JSON card references.

Checks that every card-name reference resolves against the local Scryfall
oracle mirror and that category/highlight/synergy/win-condition references
point at cards in the deck; the deck's `id` must be its folder name
(iter_deck_id_issues); `candidate_pins` must list objects with a non-empty
`name`, the win conditions must pass gate_tags_lib.win_conditions_errors,
and a decklist entry's roles and tutor and recursion tags must pass gate_tags_lib.entry_errors,
the checks the simulation exporter runs; no printed cost of the commander or a
decklist card may hold a symbol the goldfish does not price
(gate_tags_lib.refused_cost_error); no highlight may hold a `price` key nor the
deck a `cost` key (hand-typed prices removed on 2026-12-01); the deck's `bracket`
must be one of the strings "3", "4" and "5" (bracket_lib.parse_label); and its
`landDenialRulings` must be present and well formed (bracket_lib.land_denial_errors:
a list of {"cards", "ruling"} objects, ruling "present" or "none", each card set
non-empty, unique and in the deck; reported there too, by bracket_lib.name_errors:
a commander that is absent or not a non-empty string, a decklist that is present
and not a list, a decklist entry that is not an object or whose name is missing or
not a non-empty string, and a partner present and neither null nor a non-empty string); and its
`lastUpdatedSet` must be present, a non-empty string with no leading or trailing space, not end in
" Commander", and equal the lastUpdatedSet of the data/index.json entry whose id is the deck's folder
name (iter_last_updated_set_issues; data/index.json must load, load_index_entries). It does not check
that the value names a real set or a main set.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import asdict, dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bracket_lib
import gate_tags_lib

PROJECT_ROOT = Path(__file__).resolve().parent.parent
COMMANDERS_DIR = PROJECT_ROOT / "data" / "commanders"
MIRROR_FILE = PROJECT_ROOT / "priv_data" / "scryfall-oracle.json"
INDEX_FILE = PROJECT_ROOT / "data" / "index.json"
ROOT_CARD_FIELDS = ("commander", "partner")
DECKLIST_FIELDS = ("decklist",)
CARD_OBJECT_LIST_FIELDS = ("adds", "highlights")
CARD_ARRAY_FIELDS = (
    ("categories", "cards"),
    ("winConditions", "cards"),
    ("synergies", "cards"),
    ("guideContent.deckCategories", "cards"),
)


@dataclass(frozen=True)
class CardReference:
    deck_id: str
    deck_file: Path
    json_path: str
    name: str
    require_in_deck: bool

    def to_report_dict(self) -> dict[str, object]:
        data = asdict(self)
        data["deck_file"] = relative_path(self.deck_file)
        return data


@dataclass(frozen=True)
class ValidationIssue:
    issue_type: str
    reference: CardReference
    detail: str

    def to_report_dict(self) -> dict[str, object]:
        return {
            "issue_type": self.issue_type,
            "reference": self.reference.to_report_dict(),
            "detail": self.detail,
        }


@dataclass(frozen=True)
class ScryfallNameIndex:
    canonical_by_alias: dict[str, str]
    # Front-face mana cost by canonical name, for the win-condition combo-line
    # check and the tag checks.
    mana_cost_by_canonical: dict[str, str] = field(default_factory=dict)
    # Front-face type line by canonical name, for the tag checks.
    type_line_by_canonical: dict[str, str] = field(default_factory=dict)

    def resolve(self, name: str) -> str | None:
        return self.canonical_by_alias.get(name)

    def mana_cost(self, name: str) -> str:
        """The front-face mana cost of the card ``name`` resolves to ("" if none)."""
        return self.mana_cost_by_canonical.get(self.resolve(name) or "", "")

    def front(self, name: str) -> tuple[str, str] | None:
        """The front face of the card ``name`` resolves to, as (type line, mana
        cost), or None when the name does not resolve."""
        canonical = self.resolve(name)
        if canonical is None:
            return None
        return self.type_line_by_canonical.get(canonical, ""), self.mana_cost_by_canonical.get(canonical, "")


def available_deck_paths(commanders_dir: Path = COMMANDERS_DIR) -> list[Path]:
    """Return sorted commander deck files."""
    return sorted(commanders_dir.glob("*/deck.json"))


def deck_paths_for_ids(deck_ids: Sequence[str] | None) -> list[Path]:
    """Resolve requested deck ids to deck.json paths, or all decks when omitted."""
    if not deck_ids:
        return available_deck_paths()
    return [COMMANDERS_DIR / deck_id / "deck.json" for deck_id in deck_ids]


def relative_path(path: Path) -> str:
    try:
        return str(path.relative_to(PROJECT_ROOT))
    except ValueError:
        return str(path)


def _index_card_name(index: dict[str, str], canonical: str, alias: str | None) -> None:
    if not alias:
        return
    index[alias] = canonical
    if " // " in alias:
        index[alias.split(" // ", 1)[0]] = canonical


def load_scryfall_name_index(mirror_file: Path = MIRROR_FILE) -> ScryfallNameIndex:
    """Load exact Scryfall card names and face names, and each card's front-face
    mana cost and type line, from the local mirror."""
    cards = json.loads(mirror_file.read_text())
    canonical_by_alias: dict[str, str] = {}
    mana_cost_by_canonical: dict[str, str] = {}
    type_line_by_canonical: dict[str, str] = {}
    for card in cards:
        canonical = card.get("name")
        if not canonical:
            continue
        _index_card_name(canonical_by_alias, canonical, canonical)
        faces = card.get("card_faces") or []
        for face in faces:
            _index_card_name(canonical_by_alias, canonical, face.get("name"))
        mana_cost = card.get("mana_cost") or (faces[0].get("mana_cost") if faces else "") or ""
        mana_cost_by_canonical[canonical] = mana_cost.split(" // ")[0]
        type_line = card.get("type_line") or (faces[0].get("type_line") if faces else "") or ""
        type_line_by_canonical[canonical] = type_line.split(" // ")[0]
    return ScryfallNameIndex(canonical_by_alias, mana_cost_by_canonical, type_line_by_canonical)


def _nested_value(root: Mapping[str, object], dotted_path: str) -> object:
    value: object = root
    for part in dotted_path.split("."):
        if not isinstance(value, Mapping):
            return None
        value = value.get(part)
    return value


def iter_card_references(
    deck: Mapping[str, object],
    deck_file: Path,
) -> Iterator[CardReference]:
    """Yield card-name references from the deck schema."""
    deck_id = deck_file.parent.name

    for field in ROOT_CARD_FIELDS:
        value = deck.get(field)
        if isinstance(value, str) and value:
            yield CardReference(deck_id, deck_file, field, value, False)

    for field in DECKLIST_FIELDS:
        value = deck.get(field)
        if not isinstance(value, list):
            continue
        for index, item in enumerate(value):
            if not isinstance(item, Mapping):
                continue
            name = item.get("name")
            if isinstance(name, str) and name:
                yield CardReference(deck_id, deck_file, f"{field}[{index}].name", name, False)

    for field in CARD_OBJECT_LIST_FIELDS:
        value = deck.get(field)
        if not isinstance(value, list):
            continue
        for index, item in enumerate(value):
            if not isinstance(item, Mapping):
                continue
            name = item.get("name")
            if isinstance(name, str) and name:
                yield CardReference(deck_id, deck_file, f"{field}[{index}].name", name, True)

    for field, cards_key in CARD_ARRAY_FIELDS:
        value = _nested_value(deck, field)
        if not isinstance(value, list):
            continue
        for index, item in enumerate(value):
            if not isinstance(item, Mapping):
                continue
            cards = item.get(cards_key)
            if not isinstance(cards, list):
                continue
            for card_index, name in enumerate(cards):
                if isinstance(name, str) and name:
                    yield CardReference(
                        deck_id,
                        deck_file,
                        f"{field}[{index}].{cards_key}[{card_index}]",
                        name,
                        True,
                    )


def iter_deck_core_references(
    deck: Mapping[str, object],
    deck_file: Path,
) -> Iterator[CardReference]:
    """Yield commander/partner/decklist names that define the deck's card set."""
    for reference in iter_card_references(deck, deck_file):
        if not reference.require_in_deck:
            yield reference


def iter_deck_id_issues(
    deck: Mapping[str, object],
    deck_file: Path,
) -> Iterator[ValidationIssue]:
    """Yield an issue when the deck's `id` is not its folder name under data/commanders/ (the id the site
    loads the deck by, and the name every report gives the deck)."""
    folder = deck_file.parent.name
    if deck.get("id") != folder:
        reference = CardReference(folder, deck_file, "id", repr(deck.get("id")), False)
        yield ValidationIssue("invalid_deck_id", reference,
                              f"Deck {folder}: id {deck.get('id')!r} is not the deck's folder name {folder!r}")


def iter_candidate_pin_issues(
    deck: Mapping[str, object],
    deck_file: Path,
) -> Iterator[ValidationIssue]:
    """Yield shape issues for `candidate_pins`: a list of objects with a non-empty string name.

    The pool generator warns and skips a bad pin (DEC-992); the validator fails it.
    """
    if "candidate_pins" not in deck:
        return
    deck_id = deck_file.parent.name
    detail = f"Deck {deck_id}: candidate_pins must be a list of objects, each with a non-empty string name."
    pins = deck["candidate_pins"]
    if not isinstance(pins, list):
        reference = CardReference(deck_id, deck_file, "candidate_pins", repr(pins), False)
        yield ValidationIssue("invalid_candidate_pins", reference, detail)
        return
    for index, item in enumerate(pins):
        name = item.get("name") if isinstance(item, Mapping) else None
        if not isinstance(name, str) or not name.strip():
            reference = CardReference(deck_id, deck_file, f"candidate_pins[{index}]", repr(item), False)
            yield ValidationIssue("invalid_candidate_pins", reference, detail)


REMOVED_PRICE_DETAIL = (
    "hand-typed prices and price bands were removed on 2026-12-01; the site shows market prices from card data."
)


def iter_removed_price_issues(
    deck: Mapping[str, object],
    deck_file: Path,
) -> Iterator[ValidationIssue]:
    """Yield an issue for a deck-root `cost` key and for a `price` key on a highlight, whatever their value
    (owner decision 2026-12-01: deck records hold no hand-typed price)."""
    deck_id = deck_file.parent.name
    detail = f"Deck {deck_id}: {REMOVED_PRICE_DETAIL}"
    if "cost" in deck:
        reference = CardReference(deck_id, deck_file, "cost", repr(deck["cost"]), False)
        yield ValidationIssue("removed_price_field", reference, detail)
    highlights = deck.get("highlights")
    if not isinstance(highlights, list):
        return
    for index, item in enumerate(highlights):
        if isinstance(item, Mapping) and "price" in item:
            reference = CardReference(deck_id, deck_file, f"highlights[{index}].price", repr(item["price"]), False)
            yield ValidationIssue("removed_price_field", reference, detail)


def iter_bracket_issues(
    deck: Mapping[str, object],
    deck_file: Path,
) -> Iterator[ValidationIssue]:
    """Yield an issue for a `bracket` that bracket_lib.parse_label refuses (missing, null, an integer,
    an old sub-label such as "4-", or a number outside 3-5) and one per error bracket_lib.land_denial_errors
    finds in `landDenialRulings` (owner-approved plan "Adopt the official Commander brackets of
    2026-12-14", step 2). scripts/check_game_changers.py runs the same two checks."""
    deck_id = deck_file.parent.name
    try:
        bracket_lib.parse_label(deck.get("bracket"))
    except bracket_lib.LabelError as error:
        reference = CardReference(deck_id, deck_file, "bracket", repr(deck.get("bracket")), False)
        yield ValidationIssue("invalid_bracket", reference, f"Deck {deck_id}: {error}")
    for error in bracket_lib.land_denial_errors(dict(deck)):
        reference = CardReference(deck_id, deck_file, bracket_lib.RULINGS_FIELD,
                                  repr(deck.get(bracket_lib.RULINGS_FIELD)), False)
        yield ValidationIssue("invalid_land_denial_ruling", reference, f"Deck {deck_id}: {error}")


LAST_UPDATED_SET_FIELD = "lastUpdatedSet"
# A Commander companion set's name ends so (Scryfall's set list, 2026-12-21: every set whose
# name ends so is a commander set, and no expansion or core set's name holds "Commander"). The
# check reads no set list: it does not check that a value names a real set or a main set.
COMPANION_SUFFIX = " Commander"
_MISSING = object()


class DeckIndexError(ValueError):
    """data/index.json is missing or malformed."""


def load_index_entries(index_file: Path = INDEX_FILE) -> dict[str, Mapping[str, object]]:
    """The data/index.json entries by id.

    Raises DeckIndexError naming the defect when the file is missing, cannot be read, is not
    UTF-8 or not JSON, is not an object, has no `commanders` list, or holds a row that is not an
    object, whose id is not a non-empty string, or whose id an earlier row holds.
    """
    name = relative_path(index_file)
    if not index_file.exists():
        raise DeckIndexError(f"missing deck index: {name}")
    try:
        text = index_file.read_text(encoding="utf-8")
    except UnicodeDecodeError as e:
        raise DeckIndexError(f"{name}: not valid UTF-8 ({e})") from e
    except OSError as e:
        raise DeckIndexError(f"{name}: cannot be read ({type(e).__name__}: {e})") from e
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise DeckIndexError(f"{name}: not valid JSON ({e})") from e
    if not isinstance(data, dict):
        raise DeckIndexError(f"{name}: top level is {type(data).__name__}, not an object")
    rows = data.get("commanders")
    if not isinstance(rows, list):
        raise DeckIndexError(f"{name}: 'commanders' is missing or not a list")
    entries: dict[str, Mapping[str, object]] = {}
    for position, row in enumerate(rows):
        if not isinstance(row, dict):
            raise DeckIndexError(f"{name}: commanders[{position}] {row!r} is not an object")
        deck_id = row.get("id")
        if not isinstance(deck_id, str) or not deck_id:
            raise DeckIndexError(f"{name}: commanders[{position}] id {deck_id!r} is not a non-empty string")
        if deck_id in entries:
            raise DeckIndexError(f"{name}: commanders[{position}] repeats the id {deck_id!r}")
        entries[deck_id] = row
    return entries


def iter_last_updated_set_issues(
    deck: Mapping[str, object],
    deck_file: Path,
    index_entries: Mapping[str, Mapping[str, object]],
) -> Iterator[ValidationIssue]:
    """Yield an issue for a `lastUpdatedSet` that is missing or not a non-empty string with no leading or
    trailing space; else one for a value that ends in " Commander" and one for a value that differs from
    the lastUpdatedSet of the data/index.json entry whose id is the deck's folder name (the id the site
    loads the deck by; the deck's own "id" is not read), or whose entry or entry field is missing. It does
    not check that the value names a real set or a main set (owner decision 2026-12-21: the newest main set
    released at the deck's last card-pool review, held alike by both files; the site shows the index copy
    as "Last verified")."""
    deck_id = deck_file.parent.name
    value = deck.get(LAST_UPDATED_SET_FIELD, _MISSING)
    if value is _MISSING:
        errors = [f"{LAST_UPDATED_SET_FIELD} is missing"]
    elif not isinstance(value, str) or not value or value != value.strip():
        errors = [f"{LAST_UPDATED_SET_FIELD} {value!r} is not a non-empty string with no leading or trailing space"]
    else:
        errors = []
        if value.endswith(COMPANION_SUFFIX):
            errors.append(f"{LAST_UPDATED_SET_FIELD} {value!r} ends in {COMPANION_SUFFIX!r}, the name of a "
                          "Commander companion set; name its main set")
        entry = index_entries.get(deck_id)
        if entry is None:
            errors.append("data/index.json has no entry whose id is the deck's folder name")
        elif LAST_UPDATED_SET_FIELD not in entry:
            errors.append(f"{LAST_UPDATED_SET_FIELD} {value!r} differs from its data/index.json entry's, "
                          "which is missing")
        elif entry[LAST_UPDATED_SET_FIELD] != value:
            errors.append(f"{LAST_UPDATED_SET_FIELD} {value!r} differs from its data/index.json entry's "
                          f"{entry[LAST_UPDATED_SET_FIELD]!r}")
    for message in errors:
        reference = CardReference(deck_id, deck_file, LAST_UPDATED_SET_FIELD, repr(deck.get(LAST_UPDATED_SET_FIELD)),
                                  False)
        yield ValidationIssue("invalid_last_updated_set", reference, f"Deck {deck_id}: {message}")


def iter_combo_line_issues(
    deck: Mapping[str, object],
    deck_file: Path,
    scryfall_index: ScryfallNameIndex,
) -> Iterator[ValidationIssue]:
    """Yield one issue per error gate_tags_lib.win_conditions_errors finds in
    the deck's winConditions: the value and each entry's type, its keys (a
    closed list) and its combo-line fields. The cards a line may name are
    gate_tags_lib.combo_line_cards (the decklist and the commander, named as the
    deck lists them; a face name does not match; a partner is refused by name),
    read with their front faces' type lines and mana costs. The exporter
    (export_simulation_results.extract_combo_lines) raises on the same errors."""
    deck_id = deck_file.parent.name
    decklist = deck.get("decklist")
    names = [entry["name"] for entry in decklist if isinstance(entry, Mapping) and isinstance(entry.get("name"), str)
             ] if isinstance(decklist, list) else []
    commander = deck.get("commander")
    cards = {}
    for name in gate_tags_lib.combo_line_cards(commander if isinstance(commander, str) else None, names):
        front = scryfall_index.front(name)
        cards[name] = front[0] if front else ""
    x_names = {name for name in cards if "{X}" in scryfall_index.mana_cost(name)}
    wincons = deck.get("winConditions", [])
    for index, error in gate_tags_lib.win_conditions_errors(wincons, cards, x_names, deck.get("partner")):
        if index is None:
            reference = CardReference(deck_id, deck_file, "winConditions", repr(wincons), False)
        else:
            wincon = wincons[index]
            title = wincon.get("title") if isinstance(wincon, Mapping) else wincon
            reference = CardReference(deck_id, deck_file, f"winConditions[{index}]", str(title), False)
        yield ValidationIssue("invalid_combo_line", reference, f"Deck {deck_id}: {error}")


def iter_tag_issues(
    deck: Mapping[str, object],
    deck_file: Path,
    scryfall_index: ScryfallNameIndex,
) -> Iterator[ValidationIssue]:
    """Yield one issue per error gate_tags_lib.entry_errors finds in a decklist
    entry's tags: a key that names a tutor or recursion field ("tutor" or
    "recursion" in it, any case) that the vocabulary does not define, a value
    outside its field's set, a role that is not a string or not one of the
    roles (gate_tags_lib.ROLES), a missing primary_role on a card whose front
    face is not a land or is not known, a tag without its role, a missing recursion_mode
    on a recursion entry whose front face is known and is not a land, in a deck
    with a combo win condition, an "X" cap on a card that pays no
    {X}. The exporter (substitute_tables) runs the same check and raises."""
    deck_id = deck_file.parent.name
    decklist = deck.get("decklist")
    if not isinstance(decklist, list):
        return
    wincons = deck.get("winConditions")
    has_combo_line = isinstance(wincons, list) and any(
        isinstance(wincon, Mapping) and wincon.get("kind") == "combo" for wincon in wincons)
    for index, entry in enumerate(decklist):
        if not isinstance(entry, Mapping):
            continue
        front = scryfall_index.front(str(entry.get("name")))
        for error in gate_tags_lib.entry_errors(entry, has_combo_line, front):
            reference = CardReference(deck_id, deck_file, f"decklist[{index}]", str(entry.get("name")), False)
            yield ValidationIssue("invalid_tag", reference, f"Deck {deck_id}: {error}")


def iter_commander_cost_issues(
    deck: Mapping[str, object],
    deck_file: Path,
    scryfall_index: ScryfallNameIndex,
) -> Iterator[ValidationIssue]:
    """Yield an issue when the commander's printed front-face cost holds a
    symbol the goldfish does not price (gate_tags_lib.refused_cost_error); a
    decklist card's printed cost is checked with its tags (iter_tag_issues).
    The exporter's cost reader raises on the same symbols."""
    deck_id = deck_file.parent.name
    commander = deck.get("commander")
    if not isinstance(commander, str):
        return
    front = scryfall_index.front(commander)
    error = None if front is None else gate_tags_lib.refused_cost_error(front[1])
    if error is not None:
        reference = CardReference(deck_id, deck_file, "commander", commander, False)
        yield ValidationIssue("invalid_cost", reference, f"Deck {deck_id}: {commander}: {error}")


def _canonical_deck_card_names(
    deck: Mapping[str, object],
    deck_file: Path,
    scryfall_index: ScryfallNameIndex,
) -> set[str]:
    names: set[str] = set()
    for reference in iter_deck_core_references(deck, deck_file):
        canonical = scryfall_index.resolve(reference.name)
        if canonical:
            names.add(canonical)
    return names


def validate_deck_json(
    deck_paths: Iterable[Path],
    scryfall_index: ScryfallNameIndex,
    index_entries: Mapping[str, Mapping[str, object]],
) -> list[ValidationIssue]:
    """Return all unresolved or inconsistent deck JSON card references and field errors; ``index_entries``
    are the data/index.json entries by id (load_index_entries)."""
    issues: list[ValidationIssue] = []
    for deck_file in sorted(deck_paths):
        deck = json.loads(deck_file.read_text())
        deck_canonical_names = _canonical_deck_card_names(deck, deck_file, scryfall_index)

        for reference in iter_card_references(deck, deck_file):
            canonical = scryfall_index.resolve(reference.name)
            if not canonical:
                issues.append(
                    ValidationIssue(
                        "missing_scryfall",
                        reference,
                        "Name does not resolve in the local Scryfall oracle mirror.",
                    )
                )
                continue

            if reference.require_in_deck and canonical not in deck_canonical_names:
                issues.append(
                    ValidationIssue(
                        "not_in_decklist",
                        reference,
                        "Reference resolves in Scryfall but is not in commander/partner/decklist.",
                    )
                )

        issues.extend(iter_deck_id_issues(deck, deck_file))
        issues.extend(iter_candidate_pin_issues(deck, deck_file))
        issues.extend(iter_removed_price_issues(deck, deck_file))
        issues.extend(iter_bracket_issues(deck, deck_file))
        issues.extend(iter_last_updated_set_issues(deck, deck_file, index_entries))
        issues.extend(iter_combo_line_issues(deck, deck_file, scryfall_index))
        issues.extend(iter_tag_issues(deck, deck_file, scryfall_index))
        issues.extend(iter_commander_cost_issues(deck, deck_file, scryfall_index))

    return issues


def _print_text_report(issues: list[ValidationIssue]) -> None:
    print("Deck JSON validation failed:", file=sys.stderr)
    for issue in issues:
        reference = issue.reference
        print(
            f"  {issue.issue_type} {relative_path(reference.deck_file)} "
            f"{reference.json_path}: {reference.name} -- {issue.detail}",
            file=sys.stderr,
        )


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Fail if deck.json card references are absent from the local Scryfall "
            "mirror or point outside the decklist, if the deck's id is not its folder name, if candidate_pins, a "
            "win condition's combo-line fields or a decklist entry's "
            "tutor/recursion tags are malformed, if a highlight has a price "
            "or the deck a cost (removed on 2026-12-01), or if the bracket label "
            "or the land-denial rulings are malformed, or if lastUpdatedSet is missing, not a non-empty "
            "string with no leading or trailing space, ends in ' Commander' or differs from the copy in the "
            "data/index.json entry whose id is the deck's folder name. Exits 2 if data/index.json does not load."
        )
    )
    parser.add_argument(
        "--deck",
        dest="deck_ids",
        action="append",
        help="Validate one deck id. Repeat to validate multiple decks. Defaults to all decks.",
    )
    parser.add_argument(
        "--mirror-file",
        type=Path,
        default=MIRROR_FILE,
        help=f"Scryfall mirror path (default: {relative_path(MIRROR_FILE)})",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable validation issues.",
    )
    args = parser.parse_args(argv)

    deck_paths = deck_paths_for_ids(args.deck_ids)
    missing_deck_files = [path for path in deck_paths if not path.exists()]
    if missing_deck_files:
        for path in missing_deck_files:
            print(f"missing deck file: {relative_path(path)}", file=sys.stderr)
        return 2

    if not args.mirror_file.exists():
        print(f"missing Scryfall mirror: {relative_path(args.mirror_file)}", file=sys.stderr)
        print("run: python scripts/refresh_scryfall_mirror.py", file=sys.stderr)
        return 2

    try:
        index_entries = load_index_entries()
    except DeckIndexError as error:
        print(error, file=sys.stderr)
        return 2

    scryfall_index = load_scryfall_name_index(args.mirror_file)
    issues = validate_deck_json(deck_paths, scryfall_index, index_entries)
    if issues:
        if args.json:
            print(json.dumps([issue.to_report_dict() for issue in issues], indent=2))
        else:
            _print_text_report(issues)
        return 1

    checked = sum(
        1
        for deck_file in deck_paths
        for _ in iter_card_references(json.loads(deck_file.read_text()), deck_file)
    )
    print(
        f"Validated {checked} card references across {len(deck_paths)} deck(s) "
        f"against {relative_path(args.mirror_file)}."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
