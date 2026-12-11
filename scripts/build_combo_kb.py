#!/usr/bin/env python3
"""Deterministic Combo Lab knowledge-base extraction (DEC-476 Phase 1 / DEC-488).

Reads the local Scryfall mirror (priv_data/scryfall-oracle.json) and the
versioned ontology (data/combo-kb/ontology.json), and emits one KB entry per
card expressing — in the vocabulary of PRD Section 6 — provides/wants features
(with scalar magnitudes, KB-2), ambient modifiers, emitted events, triggers,
costs, and guards, and the loop qualifiers (ontology 1.2.0: extract_qualifiers on
graveyard-return items, outlet_qualifiers on each activated ability). Every
field/item carries per-field provenance (KB-4); this
pass stamps everything it derives ``deterministic``. Fields it cannot derive are
left empty and the card is flagged ``needs_llm`` for the offline classifier pass
(classify_combo_kb.py) — the LLM never runs on the query path (NF-1/KB-5).

Deterministic first (plan Phase-1 row): mechanical extraction is the cheapest
way to satisfy the Tier-B provenance gate, so we maximise its coverage before
any LLM pass.

Output: data/combo-kb/entries/{shard}.json (sharded by oracle_id[:2], stable
key order for git-delta friendliness) + data/combo-kb/meta.json.

Usage:
    uv run python scripts/build_combo_kb.py                 # full pool
    uv run python scripts/build_combo_kb.py --limit 2000    # smoke subset
    uv run python scripts/build_combo_kb.py --names-file X   # only these names
"""

from __future__ import annotations

import argparse
import copy
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from combo_kb_lib import (  # noqa: E402
    PROV_DETERMINISTIC,
    UNKNOWN,
    feature_roles,
    provenance_summary,
    qualifier_schema,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
MIRROR_FILE = PROJECT_ROOT / "priv_data" / "scryfall-oracle.json"
MIRROR_META = PROJECT_ROOT / "priv_data" / "scryfall-oracle.meta.json"
ONTOLOGY_FILE = PROJECT_ROOT / "data" / "combo-kb" / "ontology.json"
KB_DIR = PROJECT_ROOT / "data" / "combo-kb"
ENTRIES_DIR = KB_DIR / "entries"
META_FILE = KB_DIR / "meta.json"

# det-1.0.1 (DEC-489 B1): strip reminder text before pattern extraction.
# det-1.1.0 (Combo Lab verifier step 2): loop qualifiers; one activated record per
# ability, with its line.
EXTRACTOR_VERSION = "det-1.1.0"

_WORD_NUM = {
    "one": "1", "two": "2", "three": "3", "four": "4", "five": "5",
    "six": "6", "seven": "7", "eight": "8", "nine": "9", "ten": "10",
}
_WORD_NUM_RE = re.compile(
    r"\b(" + "|".join(_WORD_NUM) + r")\b", re.IGNORECASE
)

# Trigger clauses (PRD 6.2). Capture the trigger condition up to the first comma.
_TRIGGER_RE = re.compile(
    r"\b(when|whenever|at the (?:beginning|end) of)\b[^.,]{0,120}", re.IGNORECASE
)
# Activated-ability cost detection: a "COST: EFFECT" line whose cost prefix names
# a real cost token. Reminder text (parenthetical) is stripped first.
_COST_TOKEN_RE = re.compile(
    r"\{t\}|\{[wubrgcx0-9/]+\}|\bsacrifice\b|\bdiscard\b|\bpay\b|\bexile\b|\btap\b|\bremove\b",
    re.IGNORECASE,
)
_REMINDER_RE = re.compile(r"\([^)]*\)")


def normalise_numbers(text: str) -> str:
    return _WORD_NUM_RE.sub(lambda m: _WORD_NUM[m.group(1).lower()], text)


def truncate(s: str, n: int = 80) -> str:
    s = " ".join(s.split())
    return s if len(s) <= n else s[: n - 1] + "…"


def load_ontology() -> dict:
    ont = json.loads(ONTOLOGY_FILE.read_text(encoding="utf-8"))
    # Pre-compile.
    for f in ont["features"]:
        f["_patterns"] = [re.compile(p, re.IGNORECASE) for p in f["patterns"]]
        m = f.get("magnitude")
        if m:
            m["_re"] = re.compile(m["pattern"], re.IGNORECASE)
    for g in ont["guards"]:
        g["_patterns"] = [re.compile(p, re.IGNORECASE) for p in g["patterns"]]
    return ont


def card_faces(card: dict) -> list[dict]:
    """Return per-face {name,type_line,oracle_text,mana_cost}. Handles DFCs whose
    oracle_text lives in card_faces (PRD IN-5; local-mirror DFC caveat)."""
    if card.get("card_faces"):
        faces = []
        for face in card["card_faces"]:
            faces.append({
                "name": face.get("name") or "",
                "type_line": face.get("type_line") or "",
                "oracle_text": face.get("oracle_text") or "",
                "mana_cost": face.get("mana_cost") or "",
            })
        return faces
    return [{
        "name": card.get("name") or "",
        "type_line": card.get("type_line") or "",
        "oracle_text": card.get("oracle_text") or "",
        "mana_cost": card.get("mana_cost") or "",
    }]


def extract_features(text: str, text_norm: str, ontology: dict) -> tuple[list, list, list]:
    provides, wants, ambient = [], [], []
    buckets = {"provides": provides, "wants": wants, "ambient": ambient}
    for feat in ontology["features"]:
        hit = None
        for pat in feat["_patterns"]:
            m = pat.search(text)
            if m:
                hit = m
                break
        if not hit:
            continue
        item = {
            "feature": feat["id"],
            "economy": feat["economy"],
            "provenance": PROV_DETERMINISTIC,
            "evidence": truncate(hit.group(0)),
        }
        mag = feat.get("magnitude")
        if mag:
            mm = mag["_re"].search(text_norm)
            if mm and mag.get("kind") == "pip_count":
                item["magnitude"] = len(re.findall(r"\{[^}]+\}", mm.group(mag["group"])))
            elif mm:
                try:
                    item["magnitude"] = int(mm.group(mag["group"]))
                except (ValueError, IndexError):
                    item["magnitude"] = mag.get("default", 1)
            else:
                item["magnitude"] = mag.get("default", 1)
        else:
            item["magnitude"] = 1
        buckets[feat["kind"]].append(item)
    return provides, wants, ambient


def extract_triggers(text: str) -> list:
    out = []
    seen = set()
    for m in _TRIGGER_RE.finditer(text):
        clause = truncate(m.group(0), 100)
        key = clause.lower()
        if key in seen:
            continue
        seen.add(key)
        guarded = bool(re.search(r"if |as long as|only if|unless", m.group(0), re.I))
        out.append({
            "trigger": clause,
            "guarded": guarded,
            "provenance": PROV_DETERMINISTIC,
        })
    return out


def extract_events(text: str, provides: list) -> list:
    events = set()
    econ_to_event = {
        "etb": "etb", "dies": "dies", "ltb": "ltb", "cast": "cast",
        "token": "token_create", "mill": "mill", "drain": "lifeloss",
        "lifegain": "lifegain", "counters": "counter_add",
        "draw": "draw", "damage": "damage", "turn_phase_budget": "extra_turn",
    }
    for p in provides:
        ev = econ_to_event.get(p["economy"])
        if ev:
            events.add(ev)
    # Direct textual cues the features may not have surfaced.
    cues = {
        r"\benters\b": "etb", r"\bdies\b": "dies",
        r"leaves the battlefield": "ltb", r"\bsacrifices?\b": "sacrifice",
        r"\bexiles?\b": "exile", r"\btapped\b": "tap", r"\buntaps?\b": "untap",
        r"\battacks?\b": "attack", r"\bdiscards?\b": "discard",
    }
    for pat, ev in cues.items():
        if re.search(pat, text, re.I):
            events.add(ev)
    return sorted(events)


def extract_costs(card: dict, faces: list) -> dict:
    """Mana cost, mana value and one record per activated ability: `cost` (the
    cost prefix, as before), `line` (the whole ability, reminder text removed)
    and its outlet qualifiers. Two abilities with the same cost prefix are two
    records (det-1.1.0); readers that price costs count each distinct cost once."""
    mana_cost = card.get("mana_cost") or (faces[0]["mana_cost"] if faces else "")
    costs = {
        "mana_cost": mana_cost,
        "mana_value": card.get("cmc"),
        "activated": [],
    }
    name = (card.get("name") or "").split(" // ")[0]
    lines = _face_lines(faces)
    for i, (fi, line) in enumerate(lines):
        if ":" not in line:
            continue
        prefix = line.split(":", 1)[0].strip()
        # Costs are short and contain a cost token; skip "Choose one" etc.
        if len(prefix) > 60 or not _COST_TOKEN_RE.search(prefix):
            continue
        # A modal ability's modes are the "•" lines right below it on the same face,
        # whatever ends its first line ("Choose one —", "Choose one."); a mode's own
        # line holds no sibling modes.
        modes = []
        for fj, mode in ([] if line.startswith("•") else lines[i + 1:]):
            if fj != fi or not mode.startswith("•"):
                break
            modes.append(mode)
        line = " ".join([line, *modes])
        costs["activated"].append({
            "cost": truncate(prefix, 80),
            "line": line,
            "qualifiers": outlet_qualifiers(line, prefix, fi, faces, name),
            "provenance": PROV_DETERMINISTIC,
        })
    return costs


# ─── Loop qualifiers (ontology 1.2.0; plan mtg-combo-lab-verifier-step-2) ───────
# Closed fields read off the oracle text and type line, by pattern only (no card
# names): what a reanimator may return, under what condition and from which zone;
# how a death-return or entry-exile partner works; what restricts an activated
# ability used as a sacrifice outlet. A value the text does not decide is
# "unknown", which the verifier never closes on. Definitions of every value:
# tests/fixtures/loop_qualifiers.json `_about`; value sets: ontology.json
# "qualifiers".
_CARD_TYPES = ("artifact", "battle", "creature", "enchantment", "land", "planeswalker")
_RETURNS_WORDS = {
    **{t: t for t in _CARD_TYPES},
    "permanent": "permanent",
    "nonland permanent": "nonland_permanent",
    "aura": "aura",
    "equipment": "equipment",
}
# The whole-ability rule (review rounds 3 and 4, 2026-12-11). This is a text
# reader, not a proof: tests/fixtures/loop_qualifiers.json, read by hand, and its
# guard are the check, and docs/combo-kb-schema.md lists what no pattern covers. A
# graveyard-return block (reanimator, death_return, exile_until_leaves) holds
# definite values only when
# the whole ability paragraph that does the work, every sentence of it from its
# trigger word (or activation cost) to its last full stop, is consumed by a
# template built only from the parts listed in LOOP_TEMPLATE_PARTS: a trigger head,
# an optional lead ("you may "), the effect clause, its listed tails and listed
# whole sentences. A paragraph the template does not consume in full gives the
# all-unknown block: an "if ..." the condition values do not name between the
# trigger and the effect, a payment or "If you do" gate, another verb before the
# return ("exile this Aura, then return ..."), a second sentence that is not
# listed ("This ability triggers only once each turn."), a delayed return. Inside a
# consumed paragraph, a part the template reads but the closed values do not name
# (a condition on the trigger, a trigger subject, a requirement on the exiled
# creature) reads other, where the set has it. Each part below is read off the
# text of a card in tests/fixtures/loop_qualifiers.json (named in its comment);
# adding one needs such a card. Three checks read beyond the paragraph: the
# reanimator's cap against the feature's magnitude, the death-return card's other
# lines that name it, and the face of an exile's leaves trigger. An activated
# ability's outlet qualifiers follow the same rule over its sentences about
# activating it (outlet_qualifiers).
LOOP_TEMPLATE_PARTS = {
    "reanimator": {
        # "When this creature enters" (Karmic Guide), "Whenever this creature enters
        # or attacks" (Sun Titan), "When Danitha enters" (Danitha, Benalia's Hope);
        # an ability word before it ("Raid — ", Timely Hordemate) is dropped first.
        "trigger": r"(?:when|whenever) {self} enters(?: or attacks)?",
        # "When this creature enters, choose one — • Return ..." (Brotherhood Outcast)
        "modal": r"choose one — ",
        "lead": r"you may ",  # Sun Titan
        "effect": (
            # "return target permanent card with mana value 4 or less from your
            # graveyard to the battlefield" (Angel of Indemnity); "put an Aura or
            # Equipment card from your hand or graveyard onto the battlefield"
            # (Danitha, Benalia's Hope)
            r"(?:return target|put an?) (?P<what>[^.]+?) card (?P<rest>[^.]*?)(?:to|onto) the battlefield"
            # "search your graveyard, hand, and/or library for an Aura card and put
            # it onto the battlefield" (Boonweaver Giant)
            r"|search (?P<srest>[^.]+?) for an? (?P<swhat>[^.]+?) card and put it onto the battlefield"
        ),
        # "with mana value 3 or less from your graveyard" (Kami of Industry), "from
        # your graveyard" (Karmic Guide), "from your hand or graveyard" (Danitha): the
        # cap is a number ("X or less" is not consumed).
        "rest": r"(?:with mana value \d+ or less )?from your (?:graveyard|hand)(?: or (?:graveyard|hand))? ",
        "search_rest": r"your graveyard, hand, and/or library",  # Boonweaver Giant
        # "attached to Danitha" (Danitha), "attached to this creature" (Boonweaver Giant)
        "tails": (r" attached to {self}",),
        "sentences": (
            r"It gains haste",  # Balduvian Atrocity, Kami of Industry
            r"Sacrifice it at the beginning of the next end step",  # same two
            r"That creature can't attack or block for as long as you control {self}",  # Extraction Specialist
            r"You gain life equal to its mana value",  # Sister Hospitaller
            r"If you search your library this way, shuffle",  # Boonweaver Giant
        ),
        # life_cost loss: "You lose life equal to that card's mana value." (Phyrexian Delver)
        "loss_sentences": (r"You lose life equal to that card's mana value",),
    },
    "death_return": {
        # "When enchanted creature dies" (Minion's Return), "When enchanted permanent
        # dies or is put into exile" (Kaya's Ghostform), "Whenever a creature is put
        # into your graveyard from the battlefield" (Angelic Renewal). A subject
        # other than these reads return_on other.
        "trigger": (r"(?:when|whenever) (?P<subj>[^,.]+?) (?:dies|is put into your graveyard from the battlefield)"
                    r"(?P<more> or is put into exile)?"),
        "dies_subjects": (r"enchanted creature", r"enchanted permanent", r"a creature"),
        # "you may sacrifice this enchantment. If you do, " (Angelic Renewal)
        "lead": r"you may sacrifice this enchantment\. If you do, ",
        # "return that card to the battlefield" (Angelic Renewal), "return it to the
        # battlefield" (Changing Loyalty)
        "effect": r"return (?:it|that card) to the battlefield",
        "tails": (
            r"(?P<tapped> tapped)?",  # Ferocity of the Hunt
            r"(?: under (?:your|its owner's) control)?",  # False Demise; Abduction
            r"(?: with a \+1/\+1 counter on it)?",  # Unholy Indenture
            # Journey to Eternity
            r"(?P<then>, then return this card to the battlefield transformed under your control)?",
        ),
        "sentences": (
            # Gift of Immortality
            r"Return this card to the battlefield attached to that creature at the beginning of the next end step",
        ),
        # Other lines of the card that name it and leave where it goes unchanged:
        # "When this Aura enters, untap enchanted creature." (Abduction). The return
        # to its owner's hand (Fool's Demise) is read by _SELF_TO_HAND_RE.
        "self_lines": (r"When this Aura enters, untap enchanted creature",),
    },
    "exile_until_leaves": {
        # "When this creature enters" (Fiend Hunter): exile_on enters. Any other
        # trigger ("When this creature transforms into Lunarch Inquisitors", "Whenever
        # this creature becomes blocked by a creature") or an activation cost ("{2},
        # Sacrifice this artifact: ", Voyager Staff) reads other.
        "head": r"(?:(?:when|whenever) (?P<trig>[^,.]+), |(?P<cost>[^:.]+): )",
        "enters": r"{self} enters",
        "lead": r"(?:you may |sacrifice it unless you )",  # Fiend Hunter; Wormfang Drake
        # "exile another target creature", "choose target creature an opponent
        # controls" (Turncoat Kunoichi); the subject words are read by _SUBJECT_RE.
        "effect": r"(?P<clause>(?:exile|choose) [^.]+?)",
        "until": r"(?P<until> until {self} leaves the battlefield)?",  # All-Fates Stalker
        # After "choose ...": "Exile that creature until this creature leaves the
        # battlefield." (Turncoat Kunoichi)
        "after_choose": r"Exile that creature(?P<until> until {self} leaves the battlefield)?",
        "sentences": (
            # Hostage Taker
            r"You may cast that card for as long as it remains exiled, and mana of any type can be spent to cast that spell",
            r"If {self}'s sneak cost was paid, instead exile the chosen creature",  # Turncoat Kunoichi
        ),
        # return_on other: "Return the exiled card to the battlefield under its
        # owner's control at the beginning of the next end step." (Voyager Staff)
        "delayed_sentences": (
            r"Return the exiled card to the battlefield under its owner's control at the beginning of the next end step",
        ),
        # A separate ability, whole: "When this creature leaves the battlefield,
        # return the exiled card to the battlefield under its owner's control."
        # (Faceless Butcher): return_on leaves.
        "leaves_line": (r"(?:when|whenever) {self} leaves the battlefield, return the exiled card to the "
                        r"battlefield under its owner's control\."),
    },
}
_RETURNS_WORDS_SPLIT = r",\s*(?:and/or\s+|or\s+)?|\s+(?:and/or|or)\s+"
# The ability words read off the fixture's cards, each dropped before the ability
# it names ("Raid — ", Timely Hordemate; "Revolt — ", Renegade Rallier; "Coven — ",
# Redemption Choir; "Medicus Ministorum — ", Sister Hospitaller). Any other words
# before a dash ("Max speed — ", "Activate only once each turn — ") are not
# dropped, so the template does not consume the line and the block is unknown.
ABILITY_WORDS = ("Raid", "Revolt", "Coven", "Medicus Ministorum")
_ABILITY_WORD_RE = re.compile(r"^(?:" + "|".join(re.escape(w) for w in ABILITY_WORDS) + r") — ")
# Each condition's whole wording; any other "if ..." on the trigger is other.
_CONDITIONS = (
    (re.compile(r"^it was kicked$", re.I), "kicked"),  # Nullpriest of Oblivion
    (re.compile(r"^(?:\{[^}]+\})+ was spent to cast (?:it|this creature)$", re.I), "mana_spent"),  # Emptiness
    (re.compile(r"^you attacked this turn$", re.I), "raid"),  # Timely Hordemate
    (re.compile(r"^a permanent left the battlefield under your control this turn$", re.I), "revolt"),
    (re.compile(r"^you control three or more creatures with different powers$", re.I), "coven"),
)


def _ordered(values, field_values: list) -> list:
    """A list field's values in the ontology's declared order, once each."""
    return sorted(set(values), key=field_values.index)


def _face_lines(faces: list) -> list:
    """(face index, line) for each printed line, reminder text stripped."""
    out = []
    for fi, face in enumerate(faces):
        for raw in face["oracle_text"].split("\n"):
            line = " ".join(_REMINDER_RE.sub("", raw).split())
            if line:
                out.append((fi, line))
    return out


def _self_ref(name: str) -> str:
    """Regex for how a card's text names itself: "this creature/permanent/...",
    or its (front-face) name."""
    alts = [r"this (?:creature|permanent|enchantment|artifact|aura|card|vehicle)"]
    if name:
        alts.append(re.escape(name))
        short = name.split(",")[0].strip()
        if short and short != name:
            alts.append(re.escape(short))
    return "(?:" + "|".join(alts) + ")"


def _sentences(text: str) -> list:
    """The sentences of one line, without their final period (or the closing quote
    of a granted ability)."""
    parts = re.split(r"(?<=\.)\s+|(?<=\.\")\s+", text.strip())
    return [s.strip().rstrip('"').rstrip(".").strip() for s in parts if s.strip(' ."')]


def _extra_sentences(extra: str) -> list:
    """The whole sentences after the effect clause's full stop, without theirs."""
    return [s.rstrip(".") for s in re.split(r"(?<=\.) ", extra.strip()) if s]


def _whole(patterns, sentence: str, me: str) -> bool:
    """Whether one of the listed whole sentences is exactly this sentence."""
    return any(re.fullmatch(p.format(self=me), sentence, re.IGNORECASE) for p in patterns)


def _reanimator_paragraphs(texts: list) -> list:
    """Each ability paragraph a reanimation may be: a printed line (its ability word
    dropped), and for a modal ability its first line joined to each "•" mode."""
    out = []
    for i, line in enumerate(texts):
        if not line.startswith("•"):
            out.append(_ABILITY_WORD_RE.sub("", line))
            continue
        j = i - 1
        while j >= 0 and texts[j].startswith("•"):
            j -= 1
        if j >= 0:
            out.append(_ABILITY_WORD_RE.sub("", texts[j]) + " " + line.lstrip("•").strip())
    return out


def _reanimator_qualifiers(lines: list, fields: dict, name: str = "", bound=None, unbounded: int = 99) -> dict:
    """returns / condition / from_zones / life_cost of the enters-the-battlefield
    ability that puts a card onto the battlefield, under the whole-ability rule
    (see LOOP_TEMPLATE_PARTS): definite only when one paragraph is, in full, the
    card's own enters trigger, an optional "if <condition>", the optional modal
    and "you may " leads, the effect clause with its listed card words, zones and
    tails, and listed whole sentences; else every field is unknown. A condition
    the closed values do not name reads other. The mana-value cap the paragraph
    names (``unbounded`` when it names none) must be the bound the verifier reads
    off the feature's magnitude (``bound``), else every field is unknown: a cap
    elsewhere on the card, or a cap of 0, which the verifier reads as 1."""
    unknown = {"returns": [UNKNOWN], "condition": UNKNOWN,
               "from_zones": [UNKNOWN], "life_cost": UNKNOWN}
    parts = LOOP_TEMPLATE_PARTS["reanimator"]
    me = _self_ref(name)
    template = re.compile(
        parts["trigger"].format(self=me) + r"(?:, if (?P<cond>[^,.]+))?, "
        + "(?:" + parts["modal"] + ")?(?:" + parts["lead"] + ")?(?:" + parts["effect"] + ")"
        + "(?P<tail>" + "|".join("(?:" + t.format(self=me) + ")" for t in parts["tails"]) + ")?"
        + r"\.(?P<extra>(?: [^.]+\.)*)",
        re.IGNORECASE,
    )
    for para in _reanimator_paragraphs([line for _, line in lines]):
        hit = template.fullmatch(para)
        if not hit:
            continue
        extras = _extra_sentences(hit.group("extra"))
        loss = [s for s in extras if _whole(parts["loss_sentences"], s, me)]
        if any(not _whole(parts["sentences"], s, me) for s in extras if s not in loss):
            return unknown
        if hit.group("swhat") is not None:
            what, rest = hit.group("swhat"), hit.group("srest")
            if not re.fullmatch(parts["search_rest"], rest, re.IGNORECASE):
                return unknown
        else:
            what, rest = hit.group("what"), hit.group("rest")
            if not re.fullmatch(parts["rest"], rest, re.IGNORECASE):
                return unknown
        cap = re.search(r"mana value (\d+) or less", rest, re.IGNORECASE)
        if (int(cap.group(1)) if cap else unbounded) != bound:
            return unknown
        returns = [_RETURNS_WORDS.get(w.strip().lower()) for w in re.split(_RETURNS_WORDS_SPLIT, what.strip())]
        if not returns or None in returns:
            return unknown
        zones = [z for z in ("graveyard", "hand") if re.search(rf"\b{z}\b", rest, re.I)]
        cond = hit.group("cond")
        condition = (next((v for rx, v in _CONDITIONS if rx.match(cond.strip())), "other")
                     if cond else "none")
        return {"returns": _ordered(returns, fields["returns"]["values"]), "condition": condition,
                "from_zones": _ordered(zones, fields["from_zones"]["values"]),
                "life_cost": "loss" if loss else "none"}
    return unknown


# A line that triggers on a creature dying or going to a graveyard: the lines the
# death-return template is tried on.
_DEATH_TRIGGER_RE = re.compile(
    r"^(?:when|whenever) [^,]*\b(?:dies|is put into (?:a|your) graveyard from the battlefield)\b", re.IGNORECASE)
_SELF_TO_HAND_RE = re.compile(
    r"^when this (?:aura|enchantment|card|permanent) is put into a graveyard from the battlefield, "
    r"return it to its owner's hand\.?$", re.IGNORECASE
)
# A line of the card that names the card itself (not its enchanted creature).
_SELF_NAME = r"\bthis (?:aura|card|enchantment|permanent|artifact|land)\b"



def _death_return_qualifiers(lines: list, type_line: str, fields: dict, name: str = "") -> dict:
    """return_on / creature_returns_to / reachable_zones / returns_tapped of the
    trigger that returns a creature that died, under the whole-ability rule (see
    LOOP_TEMPLATE_PARTS): definite only when the trigger's paragraph is, in full, a
    death trigger, an optional listed lead, "return it/that card to the
    battlefield" with listed tails, and listed whole sentences; else every field is
    unknown. return_on is dies for the listed subjects and other for any other.
    reachable_zones also reads this card's other lines: any that names the card
    itself ("this Aura", its name) and is not a listed self line (the return to its
    owner's hand, Abduction's untap) makes it unknown."""
    unknown = {"return_on": UNKNOWN, "creature_returns_to": UNKNOWN,
               "reachable_zones": [UNKNOWN], "returns_tapped": UNKNOWN}
    parts = LOOP_TEMPLATE_PARTS["death_return"]
    template = re.compile(
        parts["trigger"] + ", (?P<after>(?P<lead>" + parts["lead"] + ")?" + parts["effect"]
        + "".join(parts["tails"]) + r"\.(?P<extra>(?: [^.]+\.)*))",
        re.IGNORECASE,
    )
    texts = [line for _, line in lines]
    for i, line in enumerate(texts):
        if not _DEATH_TRIGGER_RE.match(line) or _SELF_TO_HAND_RE.match(line):
            continue
        hit = template.fullmatch(line)
        if not hit or any(not _whole(parts["sentences"], s, "") for s in _extra_sentences(hit.group("extra"))):
            return unknown
        dies = (any(re.fullmatch(s, hit.group("subj"), re.IGNORECASE) for s in parts["dies_subjects"]))
        # Where this card is when the returned creature's enters trigger resolves.
        front_type = type_line.split("//")[0].lower()
        others = [t for k, t in enumerate(texts) if k != i]
        to_hand = any(_SELF_TO_HAND_RE.match(t) for t in others)
        own = [n for n in {name, name.split(",")[0].strip()} if n]
        names_self = re.compile("|".join([_SELF_NAME] + [r"\b" + re.escape(n) + r"\b" for n in own]), re.IGNORECASE)
        stray = [t for t in others if names_self.search(t) and not _SELF_TO_HAND_RE.match(t)
                 and not _whole(parts["self_lines"], t.rstrip("."), "")]
        if hit.group("then"):
            zones = ["battlefield"]
        elif stray:
            zones = [UNKNOWN]
        elif "aura" in front_type or hit.group("lead"):
            zones = _ordered(["graveyard"] + (["hand"] if to_hand else []), fields["reachable_zones"]["values"])
        else:
            zones = [UNKNOWN]
        return {"return_on": "dies" if dies else "other", "creature_returns_to": "battlefield",
                "reachable_zones": zones, "returns_tapped": bool(hit.group("tapped"))}
    return unknown


# The exile subject, whole: the words before the creature, its non-<Subtype>
# modifiers, a wider type ("or artifact", Hostage Taker), then the rest, which must
# be one of the forms _exile_subject reads.
_SUBJECT_RE = re.compile(
    r"^(?:exile|choose)\s+(?:up to one\s+)?(?:(?:another|other)\s+)?(?:target\s+|an?\s+)?"
    r"(?P<mods>(?:non-?[A-Za-z]+\s+)*)creature\b"
    r"(?:\s*(?:,|or)\s*(?:an?\s+)?(?:artifact|enchantment|planeswalker|land|battle))*(?P<rest>[^.]*)$",
    re.IGNORECASE,
)
_OPPONENT_RE = re.compile(r"^\s+an opponent controls$", re.IGNORECASE)  # Turncoat Kunoichi


def _exile_subject(clause: str, me: str):
    """(exile_subject, exile_excludes) of the whole exile clause, or None when its
    words are not all accounted for."""
    if re.fullmatch(r"exile that creature", clause, re.IGNORECASE):
        return "other", []  # Grasping Giant: the blocker
    subj = _SUBJECT_RE.match(clause)
    if not subj:
        return None
    mods = re.findall(r"non-?([A-Za-z]+)", subj.group("mods"))
    rest = subj.group("rest")
    if not rest:
        if not mods:
            return "any_creature", []
        if all(m[:1].isupper() for m in mods):
            return "restricted", mods
        return "other", []
    if re.match(r"^\s+(?:with|that|of|whose)\b", rest, re.I):
        return "other", []  # a requirement on the creature (Faceless Devourer)
    if re.fullmatch(rf"\s+you control(?:\s+other than {me})?", rest, re.I):
        return ("own_creature" if not mods else "other"), []  # Phantom Steed; Wormfang Drake
    if _OPPONENT_RE.match(rest):
        return ("opponent_creature" if not mods else "other"), []
    return None


def _exile_qualifiers(lines: list, name: str) -> dict:
    """exile_on / exile_subject / exile_excludes / return_on of the ability that
    exiles a creature and returns it later, under the whole-ability rule (see
    LOOP_TEMPLATE_PARTS): definite only when the exiling paragraph is, in full, a
    trigger or an activation cost, an optional listed lead, the exile (or choose)
    clause with an optional "until <this card> leaves the battlefield", and listed
    whole sentences, and the clause's subject words are all read by
    _exile_subject; else every field is unknown. exile_on is enters for this
    card's own enters trigger, else other. return_on is leaves for "until ...
    leaves" or a whole separate leaves trigger on the same face, other for the
    listed delayed return, else unknown."""
    unknown = {"exile_on": UNKNOWN, "exile_subject": UNKNOWN,
               "exile_excludes": [UNKNOWN], "return_on": UNKNOWN}
    parts = LOOP_TEMPLATE_PARTS["exile_until_leaves"]
    me = _self_ref(name)
    texts = [line for _, line in lines]
    exiling = [t for t in texts if re.search(r"\bexile\b", t, re.I) and re.search(r"\bcreature\b", t, re.I)]
    if not exiling:
        return unknown
    until_re = re.compile(r"until " + me + r" leaves the battlefield", re.IGNORECASE)
    face, line = next(((f, t) for f, t in lines if t in exiling and until_re.search(t)),
                      next((f, t) for f, t in lines if t in exiling))
    line = _ABILITY_WORD_RE.sub("", line)
    template = re.compile(
        parts["head"] + "(?:" + parts["lead"] + ")?" + parts["effect"] + parts["until"].format(self=me)
        + r"\.(?P<extra>(?: [^.]+\.)*)",
        re.IGNORECASE,
    )
    hit = template.fullmatch(line)
    if not hit:
        return unknown
    clause = hit.group("clause")
    until = bool(hit.group("until"))
    extras = _extra_sentences(hit.group("extra"))
    if clause.lower().startswith("choose"):
        follow = re.fullmatch(parts["after_choose"].format(self=me), extras[0], re.I) if extras else None
        if not follow:
            return unknown
        until, extras = until or bool(follow.group("until")), extras[1:]
        clause = re.sub(r"^choose", "exile", clause, flags=re.IGNORECASE)
    delayed = [s for s in extras if _whole(parts["delayed_sentences"], s, me)]
    if any(not _whole(parts["sentences"], s, me) for s in extras if s not in delayed):
        return unknown
    subject = _exile_subject(clause, me)
    if subject is None:
        return unknown
    trig = hit.group("trig")
    exile_on = "enters" if trig and re.fullmatch(parts["enters"].format(self=me), trig, re.I) else "other"
    leaves_line = re.compile(parts["leaves_line"].format(self=me), re.IGNORECASE)
    # A separate leaves trigger counts only on the exiling ability's face.
    if until or any(leaves_line.fullmatch(t) for f, t in lines if f == face):
        return_on = "leaves"
    elif delayed:
        return_on = "other"
    else:
        return_on = UNKNOWN
    return {"exile_on": exile_on, "exile_subject": subject[0], "exile_excludes": subject[1],
            "return_on": return_on}


# The outlet qualifiers under the whole-ability rule: every sentence of the
# ability after its cost about activating it or about the card's abilities (any
# form of "activat-", "this ability", "ability/abilities ... cost(s)") is one of
# these, whole; any other such sentence makes activation_condition unknown. Any
# "only if" is a condition.
_ONLY_IF_RE = re.compile(r"\bonly if\b", re.IGNORECASE)
_ACTIVATION_SENTENCE_RE = re.compile(
    r"\bactivat|\bthis ability\b|\babilit(?:y|ies)\b[^.]*\bcosts?\b", re.IGNORECASE)
_ACTIVATE_ONLY_RE = re.compile(r"^activate (?:this ability )?only (?P<rest>.+)$", re.IGNORECASE)
_GAIN_CONTROL_RE = re.compile(r"\bgains? control of\b(?P<obj>[^.]*)", re.IGNORECASE)
# "Activate only <timing>": the timings, each whole ("Activate only as a sorcery.",
# Defiant Salvager; "Activate only during your upkeep.", Black Carriage).
_TIMING_RE = re.compile(
    r"^(?:as a sorcery|any time you could cast a sorcery|during combat|"
    r"during (?:your|an opponent's|each opponent's) (?:turn|upkeep|draw step|end step)|"
    r"during your turn, before attackers are declared|"
    r"during the (?:declare attackers|declare blockers|end of combat) step|"
    r"before (?:attackers are declared|blockers are declared|combat damage))$", re.IGNORECASE)
# Whole sentences that only repeat who may activate it by default.
_NEUTRAL_RESTRICTION_RE = re.compile(r"^(?:any player|only you) may activate this ability$", re.IGNORECASE)


def outlet_qualifiers(line: str, prefix: str, face_index: int, faces: list, name: str) -> dict:
    """activation_condition / transfers_control / needs_untapped / face of one
    activated ability (its whole printed line, every mode included, and its cost
    prefix), under the whole-ability rule (see LOOP_TEMPLATE_PARTS). The cost is
    step 1's to read; in the rest of the ability any "only if" is a condition, and
    every other sentence about activating it or about the card's abilities (any
    form of "activat-", "this ability", an ability that costs more or less) is
    timing when it is "Activate [this
    ability] only <one of the listed timings>", nothing when it is a listed neutral
    sentence, and unknown otherwise. transfers_control is true when a "gain(s)
    control of" object is exactly "it", this permanent or a name of the card or of
    one of its faces (optionally "until end of turn"), unknown for any other
    object, and false when there is none."""
    rank = {"none": 0, "timing": 1, "condition": 2, UNKNOWN: 3}
    condition = "condition" if _ONLY_IF_RE.search(line) else "none"
    body = line[len(prefix):].lstrip().lstrip(":") if line.startswith(prefix) else line
    for sentence in _sentences(body):
        if (not _ACTIVATION_SENTENCE_RE.search(sentence) or _ONLY_IF_RE.search(sentence)
                or _NEUTRAL_RESTRICTION_RE.match(sentence)):
            continue
        m = _ACTIVATE_ONLY_RE.match(sentence)
        value = "timing" if m and _TIMING_RE.match(m.group("rest").strip()) else UNKNOWN
        condition = max(condition, value, key=rank.get)
    names = {name, " // ".join(f.get("name") or "" for f in faces), *(f.get("name") or "" for f in faces)}
    selves = [_self_ref(n)[3:-1] for n in names if n.strip(" /")]
    me = re.compile(rf"^\s*(?:it|{'|'.join(selves)})(?:\s+until end of turn)?\s*$", re.IGNORECASE)
    objects = [m.group("obj") for m in _GAIN_CONTROL_RE.finditer(line)]
    if any(me.match(o) for o in objects):
        transfers = True
    elif objects:
        transfers = UNKNOWN
    else:
        transfers = False
    untapped = bool(re.search(r"\bsacrifice (?:an?|another) untapped\b", prefix, re.IGNORECASE))
    if face_index == 0:
        face = "front"
    else:
        cost = faces[face_index].get("mana_cost") or ""
        transforms = any(re.search(r"\btransform", f["oracle_text"], re.I) for f in faces)
        if not cost and transforms:
            face = "back_transformed"
        elif cost and not transforms:
            face = "back_modal"
        else:
            face = UNKNOWN
    return {"activation_condition": condition, "transfers_control": transfers,
            "needs_untapped": untapped, "face": face}


def extract_qualifiers(card: dict, faces: list, role: str, ontology: dict) -> dict:
    """The loop qualifiers of one role (reanimator, death_return,
    exile_until_leaves) read off the card's oracle text and type line."""
    fields = ontology["qualifiers"][role]["fields"]
    lines = _face_lines(faces)
    name = (card.get("name") or "").split(" // ")[0]
    if role == "reanimator":
        # The bound the verifier reads (MemberModel.reanimate_bound): the largest
        # magnitude of the role's features, each magnitude of 0 read as 1.
        feats = [f for f, r in feature_roles(qualifier_schema(ontology)).items() if r == role]
        combined = _REMINDER_RE.sub("", "\n".join(f["oracle_text"] for f in faces))
        items = [it for kind in extract_features(combined, normalise_numbers(combined), ontology)
                 for it in kind if it["feature"] in feats]
        bound = max((int(it.get("magnitude", 1) or 1) for it in items), default=None)
        unbounded = max(f["magnitude"]["default"] for f in ontology["features"] if f["id"] in feats)
        return _reanimator_qualifiers(lines, fields, name, bound, unbounded)
    if role == "death_return":
        return _death_return_qualifiers(lines, card.get("type_line") or "", fields, name)
    if role == "exile_until_leaves":
        return _exile_qualifiers(lines, name)
    raise ValueError(f"no qualifier role {role!r}")


def extract_guards(text: str, ontology: dict) -> list:
    out = []
    for g in ontology["guards"]:
        for pat in g["_patterns"]:
            if pat.search(text):
                out.append({"guard": g["id"], "provenance": PROV_DETERMINISTIC})
                break
    return out


def is_vanilla(card: dict, combined_text: str) -> bool:
    """Cards that legitimately need no LLM enrichment: basic lands and effectively
    text-free permanents (vanilla creatures, plain-adding mana rocks the patterns
    already caught)."""
    tl = (card.get("type_line") or "").lower()
    if "basic" in tl and "land" in tl:
        return True
    stripped = _REMINDER_RE.sub("", combined_text).strip()
    return len(stripped) < 15


def build_entry(card: dict, ontology: dict, corpus_version: str) -> dict:
    faces = card_faces(card)
    raw_combined = "\n".join(f["oracle_text"] for f in faces)
    # Strip parenthetical reminder text before pattern extraction (DEC-489 B1).
    # Reminder text only restates keyword rules — it must not manufacture phantom
    # deterministic (Tier-B-eligible) features/triggers/events: e.g. Soulbond's
    # "(...when either enters...)" is not a real ETB, and parenthetical ninjutsu/
    # flashback/escape costs are not real mana sinks. extract_costs already strips
    # reminder text per line; the pattern extractors need the same treatment.
    combined = _REMINDER_RE.sub("", raw_combined)
    norm = normalise_numbers(combined)

    provides, wants, ambient = extract_features(combined, norm, ontology)
    qualifiers: dict = {}
    role_of = feature_roles(qualifier_schema(ontology))
    for item in provides + wants + ambient:
        role = role_of.get(item["feature"])
        if role is not None:
            if role not in qualifiers:
                qualifiers[role] = extract_qualifiers(card, faces, role, ontology)
            item["qualifiers"] = copy.deepcopy(qualifiers[role])
    triggers = extract_triggers(combined)
    events = extract_events(combined, provides)
    costs = extract_costs(card, faces)
    guards = extract_guards(combined, ontology)

    field_prov = {}
    for name, val in [("provides", provides), ("wants", wants),
                      ("ambient", ambient), ("triggers", triggers),
                      ("guards", guards)]:
        if val:
            field_prov[name] = PROV_DETERMINISTIC
    if events:
        field_prov["events_emitted"] = PROV_DETERMINISTIC
    field_prov["costs"] = PROV_DETERMINISTIC  # structural: always deterministic

    has_signal = bool(provides or wants or ambient or triggers)
    needs_llm = (not has_signal) and (not is_vanilla(card, combined))

    entry = {
        "oracle_id": card.get("oracle_id"),
        "name": card.get("name"),
        "type_line": card.get("type_line"),
        "mana_cost": card.get("mana_cost"),
        "cmc": card.get("cmc"),
        "color_identity": card.get("color_identity") or [],
        "is_dfc": bool(card.get("card_faces")),
        "provides": provides,
        "wants": wants,
        "ambient": ambient,
        "events_emitted": events,
        "triggers": triggers,
        "costs": costs,
        "guards": guards,
        "field_provenance": field_prov,
        "needs_llm": needs_llm,
        "ontology_version": ontology["version"],
        "extractor_version": EXTRACTOR_VERSION,
        "corpus_version": corpus_version,
    }
    entry["provenance_summary"] = provenance_summary(entry)
    return entry


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None,
                    help="cap number of cards (smoke runs)")
    ap.add_argument("--names-file", type=Path, default=None,
                    help="only build entries for card names in this file (one per line)")
    args = ap.parse_args()

    if not MIRROR_FILE.exists():
        print(f"ERROR: mirror missing at {MIRROR_FILE}. Run refresh_scryfall_mirror.py.",
              file=sys.stderr)
        return 1

    ontology = load_ontology()
    corpus_version = ""
    if MIRROR_META.exists():
        meta_src = json.loads(MIRROR_META.read_text())
        corpus_version = (meta_src.get("scryfall_updated_at")
                          or meta_src.get("downloaded_at") or "")

    cards = json.loads(MIRROR_FILE.read_text(encoding="utf-8"))
    name_filter = None
    if args.names_file:
        name_filter = {n.strip() for n in args.names_file.read_text().splitlines() if n.strip()}

    shards: dict[str, list] = defaultdict(list)
    prov_hist = Counter()
    feature_hist = Counter()
    n_needs_llm = 0
    n = 0
    for card in cards:
        if not card.get("oracle_id"):
            continue
        if name_filter is not None and card.get("name") not in name_filter \
                and card.get("name", "").split(" // ")[0] not in name_filter:
            continue
        entry = build_entry(card, ontology, corpus_version)
        shard = (entry["oracle_id"] or "00")[:2]
        shards[shard].append(entry)
        for p, c in entry["provenance_summary"].items():
            prov_hist[p] += c
        for it in entry["provides"] + entry["wants"] + entry["ambient"]:
            feature_hist[it["feature"]] += 1
        n_needs_llm += int(entry["needs_llm"])
        n += 1
        if args.limit and n >= args.limit:
            break

    ENTRIES_DIR.mkdir(parents=True, exist_ok=True)
    # Clean stale shards on a full build so removed cards don't linger.
    if name_filter is None and not args.limit:
        for old in ENTRIES_DIR.glob("*.json"):
            old.unlink()
    for shard, entries in shards.items():
        entries.sort(key=lambda e: e["oracle_id"])
        path = ENTRIES_DIR / f"{shard}.json"
        path.write_text(
            json.dumps(entries, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
            encoding="utf-8",
        )

    meta = {
        "schema": "combo-kb-meta",
        "ontology_version": ontology["version"],
        "extractor_version": EXTRACTOR_VERSION,
        "corpus_version": corpus_version,
        "card_count": n,
        "shard_count": len(shards),
        "needs_llm_count": n_needs_llm,
        "deterministic_signal_count": n - n_needs_llm,
        "provenance_histogram": dict(sorted(prov_hist.items())),
        "feature_histogram": dict(sorted(feature_hist.items(), key=lambda kv: -kv[1])),
        "note": "Deterministic extraction pass. needs_llm entries await the "
                "offline classifier (classify_combo_kb.py). Tier-B verdicts "
                "consume only deterministic/human-reviewed items (combo_kb_lib).",
    }
    META_FILE.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n",
                         encoding="utf-8")

    print(f"Built {n} entries across {len(shards)} shards.")
    print(f"  deterministic signal: {n - n_needs_llm}  needs_llm: {n_needs_llm}")
    print(f"  provenance histogram: {dict(prov_hist)}")
    print(f"  top features: {dict(list(feature_hist.most_common(8)))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
