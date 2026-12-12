#!/usr/bin/env python3
"""Surgical merge — write the loop qualifiers (the current ontology
(NEW_ONT_VERSION), extractor det-1.1.0) into the committed KB entries WITHOUT a
destructive rebuild.

A plain ``build_combo_kb.py`` pass rewrites every entry, wiping the committed LLM
enrichment (1,236 llm items). This pass instead reads the current mirror, runs the
real extractor (``build_combo_kb.build_entry``) on each KB card and copies into the
existing entry only what det-1.1.0 adds (plan mtg-combo-lab-verifier-step-2, rows
1, 2 and 8):

- ``qualifiers`` on every deterministic or human-reviewed item whose feature a
  qualifier role names (etb_reanimate, aura_fetch, death_return,
  exile_until_leaves), read off the card's text by
  ``build_combo_kb.extract_qualifiers``; an llm item gets none;
- ``costs.activated``: one record per ability, each with ``line`` and the outlet
  qualifiers. The costs must be the entry's costs as they stand (each distinct cost
  once, in order); a card whose text now yields other costs stops the run before
  anything is written, and so does a deterministic graveyard-return item whose
  stored magnitude differs from the one its text yields now (the verifier reads the
  stored one; the qualifiers are checked against the fresh one);
- the stamps: ontology_version NEW_ONT_VERSION (1.2.0 when the qualifiers were
  merged; 1.2.1 since the pairing-table patch of 2026-12-11) and extractor_version
  det-1.1.0 on every entry of every shard, and in meta.json.

Every other field (llm items, features, triggers, guards, corpus_version,
needs_llm) is left as it is. meta.json's provenance and feature histograms are
recomputed over every entry. Idempotent: a second run writes the same bytes.

Then run the fixture guard (tests/test_combo_verifier.py TestLoopFixtureGuard)
and rebuild the KB derivatives (docs/combo-synergy.md §6, docs/combo-verifier.md
§10).

Usage: uv run python scripts/merge_loop_qualifiers.py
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
import combo_kb_lib as KB  # noqa: E402

ENTRIES_DIR = os.path.join(ROOT, "data", "combo-kb", "entries")
META_PATH = os.path.join(ROOT, "data", "combo-kb", "meta.json")
NEW_ONT_VERSION = "1.2.1"


def read_json(path: str):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _distinct_costs(records: list) -> list:
    """Each distinct cost once, in order (the key det-1.0.1 deduplicated on)."""
    seen, out = set(), []
    for r in records:
        key = (r.get("cost") or "").lower()
        if key not in seen:
            seen.add(key)
            out.append(r.get("cost"))
    return out


def stale_magnitudes(ce: dict, fresh: dict, role_of: dict) -> list[str]:
    """The graveyard-return features whose deterministic items' stored magnitudes
    differ from the ones the extractor reads off the card now. The verifier reads
    the stored magnitude (a reanimator's bound) while extract_qualifiers checks the
    printed cap against the fresh one, so a block written beside a stale magnitude
    could be definite for a bound the card does not print."""
    errors = []
    for field in ("provides", "wants", "ambient"):
        for feat in sorted({it.get("feature") for it in ce.get(field) or [] if it.get("feature") in role_of}):
            stored = sorted(it.get("magnitude") for it in ce[field] if it.get("feature") == feat
                            and it.get("provenance") == KB.PROV_DETERMINISTIC)
            now = sorted(it.get("magnitude") for it in fresh.get(field) or [] if it.get("feature") == feat)
            if stored and stored != now:
                errors.append(f"{ce['name']}: {field} {feat} magnitude {stored} stored, "
                              f"{now} from the current mirror")
    return errors


def merge_entry(ce: dict, card: dict, ont: dict) -> list[str]:
    """Write det-1.1.0's additions into one KB entry in place; return the reasons
    it cannot be merged (nothing is changed then)."""
    fresh = B.build_entry(card, ont, ce.get("corpus_version") or "")
    old_costs = (ce.get("costs") or {}).get("activated") or []
    if any(r.get("provenance") != KB.PROV_DETERMINISTIC for r in old_costs):
        return [f"{ce['name']}: a non-deterministic activated record"]
    if _distinct_costs(old_costs) != _distinct_costs(fresh["costs"]["activated"]):
        return [f"{ce['name']}: costs {_distinct_costs(old_costs)} != "
                f"{_distinct_costs(fresh['costs']['activated'])} from the current mirror"]
    faces = B.card_faces(card)
    role_of = KB.feature_roles(KB.qualifier_schema(ont))
    stale = stale_magnitudes(ce, fresh, role_of)
    if stale:
        return stale
    by_role: dict = {}
    for field in ("provides", "wants", "ambient"):
        for it in ce.get(field) or []:
            role = role_of.get(it.get("feature"))
            if role is None or not KB.is_tier_b_eligible(it.get("provenance", "")):
                continue
            if role not in by_role:
                by_role[role] = B.extract_qualifiers(card, faces, role, ont)
            it["qualifiers"] = json.loads(json.dumps(by_role[role]))
    ce["costs"]["activated"] = fresh["costs"]["activated"]
    ce["ontology_version"] = NEW_ONT_VERSION
    ce["extractor_version"] = B.EXTRACTOR_VERSION
    ce["provenance_summary"] = KB.provenance_summary(ce)
    return []


def main() -> int:
    ont = B.load_ontology()
    if ont["version"] != NEW_ONT_VERSION:
        print(f"ERROR: ontology {ont['version']}, expected {NEW_ONT_VERSION}", file=sys.stderr)
        return 1
    mirror: dict = {}
    for c in json.loads(B.MIRROR_FILE.read_text(encoding="utf-8")):
        if c.get("oracle_id"):
            mirror.setdefault(c["oracle_id"], c)

    shards: dict = {}
    errors: list[str] = []
    for path in sorted(glob.glob(os.path.join(ENTRIES_DIR, "*.json"))):
        entries = read_json(path)
        for ce in entries:
            card = mirror.get(ce.get("oracle_id"))
            if card is None:
                errors.append(f"{ce.get('name')}: not in the mirror")
                continue
            errors += merge_entry(ce, card, ont)
        shards[path] = entries
    if errors:
        print("ERROR: nothing written:\n  " + "\n  ".join(errors[:50]), file=sys.stderr)
        return 1

    prov_hist: Counter = Counter()
    feat_hist: Counter = Counter()
    n = n_needs_llm = n_records = 0
    for path, entries in shards.items():
        entries.sort(key=lambda e: e["oracle_id"])
        for ce in entries:
            for p, c in (ce.get("provenance_summary") or {}).items():
                prov_hist[p] += c
            for it in ce.get("provides", []) + ce.get("wants", []) + ce.get("ambient", []):
                feat_hist[it["feature"]] += 1
            n_needs_llm += int(ce.get("needs_llm", False))
            n_records += len(ce["costs"]["activated"])
            n += 1
        with open(path, "w", encoding="utf-8") as f:
            f.write(json.dumps(entries, indent=2, ensure_ascii=False, sort_keys=True) + "\n")

    meta = read_json(META_PATH)
    meta["ontology_version"] = NEW_ONT_VERSION
    meta["extractor_version"] = B.EXTRACTOR_VERSION
    meta["card_count"] = n
    meta["shard_count"] = len(shards)
    meta["needs_llm_count"] = n_needs_llm
    meta["deterministic_signal_count"] = n - n_needs_llm
    meta["provenance_histogram"] = dict(sorted(prov_hist.items()))
    meta["feature_histogram"] = dict(sorted(feat_hist.items(), key=lambda kv: -kv[1]))
    with open(META_PATH, "w", encoding="utf-8") as f:
        f.write(json.dumps(meta, indent=2, ensure_ascii=False) + "\n")

    print(f"merged {n} entries -> ontology {NEW_ONT_VERSION}, extractor {B.EXTRACTOR_VERSION}; "
          f"{n_records} activated records; corpus {meta.get('corpus_version')}; "
          f"needs_llm={n_needs_llm}; provenance={dict(prov_hist)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
