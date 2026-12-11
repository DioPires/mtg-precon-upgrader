#!/usr/bin/env python3
"""Shared Combo Lab knowledge-base helpers: provenance vocabulary + Tier-B gate.

The provenance gate (plan decision 6b, board default = ENFORCED) is the load-
bearing rule of Phase 1: a Tier-B (computed under the model)
verdict in Phase 3 may consume ONLY knowledge-base items whose provenance is
deterministic or human-reviewed. LLM- and community-tag-sourced items cap a
finding at Tier C until a human reviews them. This module is the single place
that encodes that rule so the build script, the classifier, the tests, and the
Phase-3 verifier all agree.

DEC-476 Phase 1 (DEC-488). See docs/combo-kb-schema.md.
"""

from __future__ import annotations

import json
import os
import re

# ---------------------------------------------------------------------------
# Provenance vocabulary (KB-4). Every KB field/item records which extraction
# path produced it, so any downstream claim audits back to its inputs.
# ---------------------------------------------------------------------------
PROV_DETERMINISTIC = "deterministic"   # mechanical regex over oracle/type/cost
PROV_COMMUNITY_TAG = "community-tag"   # Scryfall Tagger stream (DR-2)
PROV_LLM = "llm"                       # automated per-card classification (KB-5)
PROV_HUMAN = "human-reviewed"          # human sign-off (KB-7 elevated review)

ALL_PROVENANCES = frozenset(
    {PROV_DETERMINISTIC, PROV_COMMUNITY_TAG, PROV_LLM, PROV_HUMAN}
)

# The gate. Only these provenances may feed a Tier-B verdict. Conservative by
# construction: it can only WITHHOLD a "verified" label, never inflate one
# (QE-4 worst-failure-class ordering). Human review promotes any item into this
# set; the classifier and Tagger streams do not.
TIER_B_PROVENANCES = frozenset({PROV_DETERMINISTIC, PROV_HUMAN})

# KB fields that carry provenance-bearing item lists.
ITEM_FIELDS = ("provides", "wants", "ambient", "triggers", "guards")


def is_tier_b_eligible(provenance: str) -> bool:
    """True iff an item with this provenance may feed a Tier-B verdict."""
    return provenance in TIER_B_PROVENANCES


def tier_b_view(entry: dict) -> dict:
    """Filter a KB entry down to the items a Tier-B verdict may legally consume.

    Returns a shallow copy whose item lists retain only deterministic/
    human-reviewed items, plus a ``tier_b_capped`` set naming every field that
    had at least one dropped (llm/community-tag) item — a finding that would
    have relied on a dropped item must be capped at Tier C (PRD EI-4 / plan 6b).
    """
    view = dict(entry)
    capped = set()
    for field in ITEM_FIELDS:
        items = entry.get(field) or []
        kept = [it for it in items if is_tier_b_eligible(it.get("provenance", ""))]
        if len(kept) != len(items):
            capped.add(field)
        view[field] = kept
    # Costs: mana cost/value are structural (deterministic); activated-ability
    # costs carry their own provenance.
    costs = entry.get("costs") or {}
    if costs:
        activated = costs.get("activated") or []
        kept_cost = [c for c in activated if is_tier_b_eligible(c.get("provenance", ""))]
        if len(kept_cost) != len(activated):
            capped.add("costs")
        view["costs"] = {**costs, "activated": kept_cost}
    view["tier_b_capped"] = sorted(capped)
    return view


def provenance_summary(entry: dict) -> dict:
    """Tally item provenances across an entry (for meta histograms / QA)."""
    tally = {p: 0 for p in ALL_PROVENANCES}
    for field in ITEM_FIELDS:
        for it in entry.get(field) or []:
            p = it.get("provenance", "")
            if p in tally:
                tally[p] += 1
    for c in (entry.get("costs") or {}).get("activated") or []:
        p = c.get("provenance", "")
        if p in tally:
            tally[p] += 1
    return {p: n for p, n in tally.items() if n}


def entry_is_covered(entry: dict) -> bool:
    """A card 'covered' by the KB has an entry with at least the structural
    deterministic fields present. Coverage (stage-1/2 gate) is existence of an
    entry, not completeness of LLM enrichment."""
    return bool(entry) and "oracle_id" in entry and "field_provenance" in entry


# ---------------------------------------------------------------------------
# Loop qualifiers (ontology 1.2.0, plan mtg-combo-lab-verifier-step-2 rows 1-2).
# Closed fields on a KB item, each with a closed value set that includes
# "unknown". The value sets live in data/combo-kb/ontology.json ("qualifiers");
# this is the one check of them, read by the tests and by build_tier_b_index.py.
# ---------------------------------------------------------------------------
ONTOLOGY_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "combo-kb", "ontology.json"
)
UNKNOWN = "unknown"
# A creature subtype as printed: "Fox", "Assassin", "Human". Lower-case or other
# shapes are refused.
_SUBTYPE_RE = re.compile(r"^[A-Z][a-z]+(?:[-'][A-Za-z]+)*$")


def qualifier_schema(ontology: dict) -> dict:
    """The ontology's `qualifiers` block: role -> {applies_to, fields}."""
    return {k: v for k, v in ontology["qualifiers"].items() if isinstance(v, dict)}


def load_qualifier_schema(path: str = ONTOLOGY_PATH) -> dict:
    with open(path, encoding="utf-8") as f:
        return qualifier_schema(json.load(f))


def feature_roles(schema: dict) -> dict:
    """Feature id -> the qualifier role its items carry (the roles' applies_to)."""
    return {f: role for role, spec in schema.items()
            for f in spec.get("applies_to", []) if f != "costs.activated"}


def qualifier_errors(role: str, q, schema: dict) -> list[str]:
    """Every way `q` breaks the role's closed fields: a missing or extra field, or
    a value outside its set (see the ontology's `qualifiers` comment for types)."""
    spec = schema.get(role)
    if spec is None:
        return [f"unknown qualifier role {role!r}"]
    if not isinstance(q, dict):
        return [f"{role}: qualifiers missing"]
    fields = spec["fields"]
    errors = [f"{role}: field {k!r} not in the ontology" for k in sorted(set(q) - set(fields))]
    for name, fspec in fields.items():
        if name not in q:
            errors.append(f"{role}: field {name!r} missing")
            continue
        v, kind = q[name], fspec["type"]
        bad = False
        if kind == "enum":
            bad = not isinstance(v, str) or v not in fspec["values"]
        elif kind == "bool":
            bad = not (isinstance(v, bool) or v == UNKNOWN)
        elif kind == "list":
            order = fspec["values"]
            bad = (
                not isinstance(v, list) or not v
                or any(not isinstance(x, str) or x not in order for x in v)
                or len(set(v)) != len(v)
                or (UNKNOWN in v and v != [UNKNOWN])
                or v != sorted(v, key=order.index)
            )
        elif kind == "subtypes":
            bad = not isinstance(v, list) or (
                v != [UNKNOWN]
                and (any(not isinstance(x, str) or not _SUBTYPE_RE.match(x) for x in v)
                     or len(set(v)) != len(v))
            )
        else:
            bad = True
        if bad:
            errors.append(f"{role}: {name}={v!r} is outside its set")
    if role == "exile_until_leaves" and not errors:
        # A restricted subject names what it excludes; no other subject excludes anything.
        subject, excludes = q["exile_subject"], q["exile_excludes"]
        if subject == "restricted" and not excludes:
            errors.append(f"{role}: exile_subject 'restricted' with no exile_excludes")
        elif subject != "restricted" and excludes not in ([], [UNKNOWN]):
            errors.append(f"{role}: exile_excludes={excludes!r} on exile_subject {subject!r}")
    return errors


def entry_qualifier_errors(entry: dict, schema: dict) -> list[str]:
    """Qualifier errors over one KB entry: every deterministic or human-reviewed
    item whose feature a role names carries that role's qualifiers, and every
    activated record carries `line` and the outlet qualifiers. An item of another
    provenance (llm) carries none; if it does, they are checked too."""
    errors: list[str] = []
    by_feature = feature_roles(schema)
    for field in ("provides", "wants", "ambient"):
        for it in entry.get(field) or []:
            role = by_feature.get(it.get("feature"))
            if role is None:
                if "qualifiers" in it:
                    errors.append(f"{it.get('feature')}: qualifiers on a feature no role names")
                continue
            if "qualifiers" in it or is_tier_b_eligible(it.get("provenance", "")):
                errors += [f"{it.get('feature')}: {m}" for m in
                           qualifier_errors(role, it.get("qualifiers"), schema)]
    for rec in (entry.get("costs") or {}).get("activated") or []:
        if not isinstance(rec.get("line"), str) or not rec.get("line"):
            errors.append(f"activated {rec.get('cost')!r}: line missing")
        errors += [f"activated {rec.get('cost')!r}: {m}" for m in
                   qualifier_errors("outlet", rec.get("qualifiers"), schema)]
    return errors
