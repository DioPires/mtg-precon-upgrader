#!/usr/bin/env python3
"""Surgical merge — add deterministic KB entries for cards the combo KB lacks,
WITHOUT a destructive rebuild.

A plain ``build_combo_kb.py`` pass rewrites every entry (wiping the committed LLM
enrichment and moving the corpus version), and its ``--names-file`` mode
overwrites each whole shard with only the named entries. This pass instead builds
each named card's entry from the current mirror with the real extractor
(``build_combo_kb.build_entry``), inserts it into its ``oracle_id[:2]`` shard, and
leaves every existing entry untouched. Same method as merge_dec526_features.py.

The new entry is stamped with the KB's ``corpus_version`` (``meta.json``), not the
mirror's: the KB carries one corpus version (build_tier_b_index.py refuses a
non-uniform one), and moving it is a full-rebuild decision.

Idempotent: a card whose oracle_id already has an entry is skipped. A name must be
a card's full name or, for a two-faced card, its front-face name; any other name
(a back-face name included) is an error and nothing is written. ``meta.json``
keeps its versions and LLM counts; its card, shard and signal counts and its
provenance/feature histograms are recomputed over every entry on every run, as
merge_dec526_features.py does, and the file is written only when that changes
one of its values. So a run with no new card writes nothing to a consistent KB and repairs the
counts left by a run interrupted after its shard writes.

Then rebuild the KB derivatives (docs/combo-synergy.md §6, docs/combo-verifier.md
§10): build_synergy_index.py, build_synergy_parity_fixture.py,
build_tier_b_index.py, and each affected deck's Combo Lab files.

Usage: uv run python scripts/merge_kb_new_cards.py 'FULL CARD NAME' [...]
"""
from __future__ import annotations

import glob
import json
import os
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import build_combo_kb as B  # noqa: E402

ENTRIES_DIR = os.path.join(ROOT, "data", "combo-kb", "entries")
META_PATH = os.path.join(ROOT, "data", "combo-kb", "meta.json")


def read_json(path: str):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def write_text(path: str, text: str) -> None:
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def main(argv: list[str]) -> int:
    names = {n.strip() for n in argv if n.strip()}
    if not names:
        print(__doc__, file=sys.stderr)
        return 2
    ont = B.load_ontology()
    meta = read_json(META_PATH)
    corpus_version = meta["corpus_version"]

    cards = {}
    for card in json.loads(B.MIRROR_FILE.read_text(encoding="utf-8")):
        nm = card.get("name") or ""
        if not card.get("oracle_id"):
            continue
        for key in {nm, nm.split(" // ")[0]}:
            if key in names:
                cards.setdefault(key, []).append(card)
    missing = sorted(names - set(cards))
    ambiguous = sorted(k for k, v in cards.items() if len(v) > 1)
    if missing or ambiguous:
        print(f"ERROR: not in mirror: {missing}; several mirror cards: {ambiguous}",
              file=sys.stderr)
        return 1

    present = {e["oracle_id"] for p in glob.glob(os.path.join(ENTRIES_DIR, "*.json"))
               for e in read_json(p)}
    by_shard: dict[str, list[dict]] = {}
    for key in sorted(cards):
        card = cards[key][0]
        if card["oracle_id"] in present:
            print(f"  skip (already in KB): {card['name']}")
            continue
        entry = B.build_entry(card, ont, corpus_version)
        by_shard.setdefault(entry["oracle_id"][:2], []).append(entry)
        present.add(entry["oracle_id"])
        print(f"  add {card['name']} -> entries/{entry['oracle_id'][:2]}.json")

    for shard, new in sorted(by_shard.items()):
        path = os.path.join(ENTRIES_DIR, f"{shard}.json")
        entries = read_json(path) if os.path.exists(path) else []
        entries.extend(new)
        entries.sort(key=lambda e: e["oracle_id"])
        write_text(path, json.dumps(entries, indent=2, ensure_ascii=False, sort_keys=True) + "\n")

    prov_hist: Counter = Counter()
    feat_hist: Counter = Counter()
    n = n_needs_llm = 0
    shard_paths = sorted(glob.glob(os.path.join(ENTRIES_DIR, "*.json")))
    for path in shard_paths:
        for ce in read_json(path):
            for p, c in (ce.get("provenance_summary") or {}).items():
                prov_hist[p] += c
            for it in ce.get("provides", []) + ce.get("wants", []) + ce.get("ambient", []):
                feat_hist[it["feature"]] += 1
            n_needs_llm += int(ce.get("needs_llm", False))
            n += 1
    meta["card_count"] = n
    meta["shard_count"] = len(shard_paths)
    meta["needs_llm_count"] = n_needs_llm
    meta["deterministic_signal_count"] = n - n_needs_llm
    meta["provenance_histogram"] = dict(sorted(prov_hist.items()))
    meta["feature_histogram"] = dict(sorted(feat_hist.items(), key=lambda kv: -kv[1]))
    # Recomputed even when no card is new, so a run interrupted after its shard
    # writes is repaired by a retry; a meta.json holding the same values (in any
    # formatting or key order) is left as it is.
    meta_changed = read_json(META_PATH) != meta
    if meta_changed:
        write_text(META_PATH, json.dumps(meta, indent=2, ensure_ascii=False) + "\n")

    added = sum(len(v) for v in by_shard.values())
    print(f"added {added} entries; meta.json {'updated' if meta_changed else 'unchanged'}; "
          f"KB {n} cards, corpus {corpus_version}, needs_llm={n_needs_llm}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
