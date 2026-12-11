#!/usr/bin/env python3
"""Regenerate the Python↔TS Tier-B graveyard-return parity fixture.

Plan mtg-combo-lab-verifier-step-2, step 3 ("TS and Python give the same verdict for
every core with every outlet"). `web/src/lib/__fixtures__/tier-b-parity.json` pins
what the Python verifier (combo_verifier_lib) finds for every three-card paste
[reanimator, partner, outlet] drawn from the KB's graveyard-return population:

  • reanimators — creatures with `etb_reanimate` or `aura_fetch`;
  • partners — cards with `death_return`, and creatures with `exile_until_leaves`;
  • outlets — the cards step 1's free-outlet rule accepts (`free_creature_sac`),
    read before any loop qualifier, so the outlets the qualifiers refuse are in it;

each read through the provenance gate, as the enumerator reads them. Every
(reanimator, partner) pair is crossed with every outlet that is neither card.

Both halves of the gate read it: `tests/test_combo_verifier.py`
(`test_tier_b_parity_fixture_matches_verifier`: Python must still emit it) and
`web/src/lib/comboVerify.test.ts` (the TS mirror must reproduce it). The fleet parity
there compares the 19 decks' files, which hold no graveyard-return loop, so this
fixture is the one place the browser copy's loop qualifiers, outlet choice and trace
are checked against Python.

Each paste runs the paste-mode path of `verifyDeck` (no Spellbook list, no
commander, no crowd prior): the enumerator's groups, `verify_candidate`, superset
suppression and `bucket_disposition`. Its result is written as a signature: the
counts and, per finding, its bucket and closure fields, with the three card names
replaced by R, P and S so that equal results share one entry of `signatures`.
`results[i]` holds two characters per outlet for reanimator-partner pair `pairs[i]`:
the index of its signature in `signatures`, written in base 62 over `digits`, or
".." when the outlet is R or P.

Run it after any change to the KB, the tier-b-index or combo_verifier_lib, after
`build_tier_b_index.py`.

Usage:  uv run python scripts/build_tier_b_parity_fixture.py
"""

from __future__ import annotations

import json
import os
import re

import build_tier_b_candidates as B
import combo_verifier_lib as V

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "web", "src", "lib", "__fixtures__", "tier-b-parity.json")

COMMENT = (
    "AUTHORITATIVE Python verifier output for every [reanimator, partner, outlet] "
    "paste of the KB's graveyard-return population (scripts/build_tier_b_parity_fixture.py). "
    "web/src/lib/comboVerify.test.ts asserts the TS mirror reproduces it."
)

# A signature index in two base-62 digits; ".." marks an outlet that is the
# reanimator or the partner.
DIGITS = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
SAME_CARD = ".."


def sig_code(i: int) -> str:
    if i >= len(DIGITS) ** 2:
        raise SystemExit("more signatures than two base-62 digits can number")
    return DIGITS[i // len(DIGITS)] + DIGITS[i % len(DIGITS)]

BUCKETS = ("verifiedCorroborated", "verifiedNovel", "engines", "capped")


def role_coder(names: dict[str, str]):
    """Replace each card name (role → name) by its role letter, longest name first so
    that a name inside another is never replaced first."""
    order = sorted(names.items(), key=lambda kv: -len(kv[1]))
    pattern = re.compile("|".join(re.escape(n) for _, n in order))
    by_name = {n: r for r, n in order}

    def code(value):
        if isinstance(value, str):
            return pattern.sub(lambda m: by_name[m.group(0)], value)
        if isinstance(value, list):
            return [code(v) for v in value]
        if isinstance(value, dict):
            return {k: code(v) for k, v in value.items()}
        return value

    return code


def paste_result(entries: list[dict]) -> dict:
    """The paste-mode verifyDeck result for these entries (no Spellbook list, no
    commander): counts and the findings of each bucket, as build_deck files them."""
    groups = []
    seen: set[frozenset] = set()
    for grp in V.enumerate_verification_candidates(entries):
        key = frozenset(g["oracle_id"] for g in grp)
        if key not in seen:
            seen.add(key)
            groups.append(grp)
    verdicts = []
    for grp in groups:
        v = V.verify_candidate(grp, in_curated=False, commander_oids=set())
        if v is not None:
            verdicts.append((v, grp, frozenset(g["oracle_id"] for g in grp)))
    closing = sorted((k for v, _, k in verdicts if v.closes), key=len)
    minimal: list[frozenset] = []
    for k in closing:
        if not any(m < k for m in minimal):
            minimal.append(k)
    bucket_of = {"corroborated": "verifiedCorroborated", "novel": "verifiedNovel",
                 "engine": "engines", "capped": "capped"}
    buckets: dict[str, list] = {b: [] for b in BUCKETS}
    abstentions = 0
    for v, grp, key in verdicts:
        disposition = B.bucket_disposition(
            closes=v.closes,
            listed=False,
            minimal=key in minimal,
            capped=bool(v.tier_capped),
            concrete_deficit=any(d.get("shortfall") is not None for d in v.deficit),
            novel_eligible=v.novel_eligible,
        )
        if disposition == "abstention":
            abstentions += 1
        elif disposition in bucket_of:
            rec = B._render(v, [g.get("name", "") for g in grp], 0.0, False)
            rec.pop("_rank")
            buckets[bucket_of[disposition]].append(rec)
    return {
        "counts": {
            "verifiedCorroborated": len(buckets["verifiedCorroborated"]),
            "verifiedNovel": len(buckets["verifiedNovel"]),
            "engines": len(buckets["engines"]),
            "capped": len(buckets["capped"]),
            "candidatesConsidered": len(groups),
            "curatedPresent": 0,
            "kbGapAbstentions": abstentions,
        },
        **buckets,
    }


def signature(result: dict, names: dict[str, str]) -> dict:
    """The result with card names replaced by roles; the members' oracle ids, which
    the roles stand for, are dropped from the provenance."""
    code = role_coder(names)
    findings = []
    for bucket in BUCKETS:
        for f in result[bucket]:
            prov = {k: v for k, v in f["provenance"].items() if k != "members"}
            findings.append(code({**f, "bucket": bucket, "cards": sorted(code(f["cards"])),
                                  "provenance": prov}))
    findings.sort(key=lambda f: (f["bucket"], f["cards"]))
    return {"counts": result["counts"], "findings": findings}


def population(by_oid: dict[str, dict]) -> tuple[list[dict], list[dict], list[dict]]:
    """(reanimators, partners, outlets), each in oracle_id order, read as the
    enumerator reads its seeds (provenance-gated models)."""
    models = [(e, V.MemberModel(e, gate=True)) for _, e in sorted(by_oid.items())]
    reanimators = [e for e, m in models
                   if m.is_creature() and (m.has_feature("etb_reanimate") or m.has_feature("aura_fetch"))]
    partners = [e for e, m in models
                if m.has_feature("death_return") or (m.is_creature() and m.has_feature("exile_until_leaves"))]
    outlets = [e for e, m in models if m.free_creature_sac()]
    return reanimators, partners, outlets


def build() -> dict:
    by_oid, _ = V.load_raw_kb_index()
    reanimators, partners, outlets = population(by_oid)
    sig_index: dict[str, int] = {}
    signatures: list[dict] = []
    pairs: list[list[str]] = []
    results: list[str] = []
    for r in reanimators:
        for p in partners:
            if p is r:
                continue
            row = []
            for s in outlets:
                if s is r or s is p:
                    row.append(SAME_CARD)
                    continue
                names = {"R": r["name"], "P": p["name"], "S": s["name"]}
                sig = signature(paste_result([r, p, s]), names)
                key = json.dumps(sig, sort_keys=True, ensure_ascii=False)
                if key not in sig_index:
                    sig_index[key] = len(signatures)
                    signatures.append(sig)
                row.append(sig_code(sig_index[key]))
            pairs.append([r["name"], p["name"]])
            results.append("".join(row))
    return {
        "_comment": COMMENT,
        "reanimators": [e["name"] for e in reanimators],
        "partners": [e["name"] for e in partners],
        "outlets": [e["name"] for e in outlets],
        "digits": DIGITS,
        "sameCard": SAME_CARD,
        "signatures": signatures,
        "pairs": pairs,
        "results": results,
    }


def main() -> int:
    fixture = build()
    with open(OUT, "w") as f:
        json.dump(fixture, f, sort_keys=True, indent=1, ensure_ascii=False)
        f.write("\n")
    print(
        f"tier-b-parity: {len(fixture['reanimators'])} reanimators x {len(fixture['partners'])} partners "
        f"({len(fixture['pairs'])} pairs) x {len(fixture['outlets'])} outlets, "
        f"{len(fixture['signatures'])} signatures -> {OUT}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
