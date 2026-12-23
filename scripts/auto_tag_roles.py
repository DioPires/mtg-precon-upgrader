#!/usr/bin/env python3
"""DEC-90 P7.3 heuristic role auto-tagger.

Reads decklist + the local Scryfall mirror and emits `primary_role` per card
based on oracle-text and type-line heuristics. Targets eight roles:
land, ramp, card-draw, tutor, removal-spot, removal-board, counterspell, and
(narrowly, last, DEC-1143) protection.

Other roles in the 15-role taxonomy (engine, payoff, wincon, threat, utility,
recursion, mana-fixing) require human judgment and are left untagged.

Confidence bands (per `docs/role-taxonomy.md` and DEC-117):
    >= 0.75   auto-apply primary_role
    0.5-0.75  auto-apply + set `_needs_review: true`
    < 0.5     leave primary_role untouched

Existing `primary_role` values are never overwritten unless --force.

Usage:
    python scripts/auto_tag_roles.py --deck DECK_ID [--force] [--dry-run]
    python scripts/auto_tag_roles.py --all [--force] [--dry-run]
    python scripts/auto_tag_roles.py --all --retag-tutors [--dry-run]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DECKS_DIR = PROJECT_ROOT / "data" / "commanders"
MIRROR_FILE = PROJECT_ROOT / "priv_data" / "scryfall-oracle.json"

AUTO_APPLY_THRESHOLD = 0.75
REVIEW_THRESHOLD = 0.5


def load_mirror() -> dict[str, dict]:
    if not MIRROR_FILE.exists():
        print(f"missing scryfall mirror: {MIRROR_FILE}", file=sys.stderr)
        print("run: python scripts/refresh_scryfall_mirror.py", file=sys.stderr)
        sys.exit(2)
    cards = json.loads(MIRROR_FILE.read_text())
    by_name: dict[str, dict] = {}
    for c in cards:
        by_name[c["name"]] = c
        # Index DFC front-face name too so deck.json that stores only the
        # front face (e.g. "Bala Ged Recovery") still resolves.
        for face in c.get("card_faces") or []:
            fname = face.get("name")
            if fname and fname not in by_name:
                by_name[fname] = c
    return by_name


def spell_oracle_and_type(card: dict) -> tuple[str, str]:
    """Return (oracle_text, type_line) for the spell-relevant face.

    For MDFCs whose back face is a Land, only the front face is used (the
    land back is captured separately via `is_mdfc_land`). Other DFCs
    concatenate both faces so transform creatures, etc., are detected from
    either side.
    """
    faces = card.get("card_faces") or []
    if len(faces) == 2:
        front_type = (faces[0].get("type_line") or "").lower()
        back_type = (faces[1].get("type_line") or "").lower()
        front_is_land = "land" in front_type
        back_is_land = "land" in back_type
        if back_is_land and not front_is_land:
            return faces[0].get("oracle_text") or "", faces[0].get("type_line") or ""
        if front_is_land and not back_is_land:
            return faces[0].get("oracle_text") or "", faces[0].get("type_line") or ""
        oracle = "\n".join(f.get("oracle_text", "") for f in faces if f.get("oracle_text"))
        type_line = " // ".join(f.get("type_line", "") for f in faces if f.get("type_line"))
        return oracle, type_line
    return card.get("oracle_text") or "", card.get("type_line") or ""


def is_mdfc_with_land_back(card: dict) -> bool:
    faces = card.get("card_faces") or []
    if len(faces) != 2:
        return False
    front_is_land = "land" in (faces[0].get("type_line") or "").lower()
    back_is_land = "land" in (faces[1].get("type_line") or "").lower()
    return back_is_land and not front_is_land


# ---- Heuristic detectors ----------------------------------------------------
# Each detector takes lowercased oracle text + type line and returns
# (role, confidence) or None. Detector order in DETECTORS is priority order:
# land first (definitive), then specific spell roles, with card-draw last
# because many engines/payoffs incidentally mention drawing.

def _detect_land(oracle: str, type_line: str, card: dict) -> tuple[str, float] | None:
    if is_mdfc_with_land_back(card):
        return None
    if "land" in (card.get("type_line") or "").lower():
        return ("land", 0.99)
    return None


def _detect_counterspell(oracle: str, type_line: str) -> tuple[str, float] | None:
    if re.search(r"counter target (?:[\w\-]+ )*spell", oracle):
        return ("counterspell", 0.95)
    return None


_LAND_SEARCH = re.compile(
    r"search your library for .{0,80}?(?:basic land|land cards?|plains|island|swamp|mountain|forest)",
    re.DOTALL,
)

_MANA_DEVELOPMENT_LAND_SEARCH = re.compile(
    r"search your library for .{0,80}?(?:basic land|plains|island|swamp|mountain|forest)",
    re.DOTALL,
)

_UNRESTRICTED_LAND_TUTOR = re.compile(
    r"search your library for (?:a |an |up to (?:one|two) )?land cards?",
    re.DOTALL,
)

_SEARCH_LIBRARY = re.compile(r"search your library for", re.DOTALL)

# A search for "a card named …" or "cards named …" finds one fixed card, often
# a copy of the card itself, so it is not a tutor (DEC-1143). A clause that
# also offers "or an Equipment card" stays a tutor.
_NAMED_SEARCH = re.compile(
    r"search your library for (?:a|any number of|up to \w+) cards? named "
    r"(?:(?! or an? (?!card named))[^.\n])*?(?:,| and) (?:reveal|put)"
)


def _detect_ramp(oracle: str, type_line: str) -> tuple[str, float] | None:
    if _LAND_SEARCH.search(oracle):
        return ("ramp", 0.9)
    if re.search(r"\{t\}:\s*add\s*\{", oracle) or re.search(
        r"\{t\}:\s*add\s+(?:one|two|three|x|that many)\s+mana", oracle
    ):
        return ("ramp", 0.85)
    if "instant" in type_line or "sorcery" in type_line:
        # Ritual-style: an Add-mana clause that isn't a tapped ability
        if re.search(r"(?:^|[\.\n])\s*add\s+\{", oracle):
            return ("ramp", 0.75)
    return None


def _detect_tutor(oracle: str, type_line: str) -> tuple[str, float] | None:
    if "search your library for" not in oracle:
        return None
    if _LAND_SEARCH.search(oracle):
        return None  # land searches are ramp
    if len(_NAMED_SEARCH.findall(oracle)) == len(_SEARCH_LIBRARY.findall(oracle)):
        return None  # each search names its card
    return ("tutor", 0.85)


def _detect_removal_board(oracle: str, type_line: str) -> tuple[str, float] | None:
    if re.search(
        r"destroy all (?:creatures|permanents|nonland permanents|artifacts|enchantments|"
        r"planeswalkers|nonbasic lands|attacking creatures)",
        oracle,
    ):
        return ("removal-board", 0.9)
    if re.search(
        r"exile all (?:creatures|permanents|nonland permanents|artifacts|enchantments|planeswalkers)",
        oracle,
    ):
        return ("removal-board", 0.9)
    if re.search(r"destroy each (?:other )?(?:creature|permanent|nonland)", oracle):
        return ("removal-board", 0.9)
    if re.search(
        r"return all (?:creatures|nonland permanents|permanents) to (?:their owners'|its owner's) hand",
        oracle,
    ):
        return ("removal-board", 0.9)
    # Not the creatures of one combat only: "each creature blocking it" (Ib
    # Halfheart, Goblin Tactician), "each creature it blocked this combat"
    # (Cathedral Membrane), "blocking or blocked by".
    if re.search(
        r"deals \d+ damage to each (?:creature|opponent and each creature|other creature)"
        r"(?! (?:blocking|blocked by|it blocked)\b)",
        oracle,
    ):
        return ("removal-board", 0.85)
    if "each player sacrifices" in oracle:
        return ("removal-board", 0.85)
    if re.search(r"each (?:other )?creature gets -\d+/-\d+", oracle):
        return ("removal-board", 0.85)
    return None


# "Destroy up to one target nonland permanent", "exile up to one other target creature"
# and an "up to" bounce name a target too (DEC-1191, DEC-1197). Behind "up to", a target that you
# control matches nothing here: it is neither removal nor a sac outlet, and the later
# detectors read it.
_UP_TO = (
    r"(?:up to (?:one|two|three|four|five|six|seven|eight|nine|ten|x|\d+) (?:other )?"
    r"(?!target (?:[a-z\-]+ ){1,3}?you control\b))?"
)

# A target that can be only a land is land destruction, not removal-spot; "destroy
# target artifact, enchantment, or land" matches at "artifact" (DEC-1184).
_SPOT_TARGET = re.compile(
    r"(?:destroy|exile) " + _UP_TO + r"target (?:creature|artifact|enchantment|planeswalker|"
    r"permanent|nonland permanent|nonland|battle|nontoken creature|tapped creature|"
    r"attacking creature|blocking creature)"
)

# Read just after a _SPOT_TARGET match: "exile target creature card from your
# graveyard" targets a card in a graveyard, not a permanent (DEC-1143).
# "controls" ends the target's own noun phrase ("an opponent controls"), so a
# later "return a creature card from your graveyard" is another clause (DEC-1161).
# "then" starts another clause too (DEC-1184). A target "from the battlefield and/or
# creature cards from graveyards" holds a permanent too (Angel of Serenity, DEC-1197).
_GRAVEYARD_CARD = re.compile(
    r"(?:(?!target\b|controls?\b|then\b|battlefield\b)[a-z\-/, ])*?\bcards? "
    r"(?:with [^.;\n]*? |of each card type )?(?:from|in) "
    r"(?:(?:a|your|an opponent's|target player's|that player's|their|defending player's) graveyard|graveyards)"
)

# Read in the target's own sentence: "exile target creature, then return it to
# the battlefield" is a blink, and the target stays on the battlefield (DEC-1161).
_BLINK_RETURN = re.compile(r"\breturn (?:it|that card|those cards) to the battlefield")
_SAC_OUTLET = re.compile(r"(?:destroy|exile) target (?:creature|permanent) you control")
# Read just after the sentence of an "up to" target: "exile up to one target creature. Return
# that card to the battlefield … at the beginning of the next end step" is a blink (DEC-1197).
_NEXT_RETURN = re.compile(
    r"\. (?:at the beginning of the next end step, )?return (?:it|that card|those cards) to the battlefield"
)


def _is_blink(oracle: str, t: re.Match) -> bool:
    end = min(i for i in (oracle.find(".", t.end()), oracle.find("\n", t.end()), len(oracle)) if i >= 0)
    if "up to" in t[0] and _NEXT_RETURN.match(oracle, end):
        return True
    r = _BLINK_RETURN.search(oracle, t.end(), end)
    if r and re.match(r"(?: tapped)? under your control", oracle[r.end():end]):
        # A return "under your control" is a blink only of a card that was yours;
        # of another player's card it is a steal (DEC-1184). Read from the start of
        # the target (a sac outlet's match holds "you control") to ", then".
        return bool(re.match(r"(?:[^,]|,(?! then\b))*? you (?:control|own)\b", oracle[t.start():r.start()]))
    return bool(r)


# A short qualifier may stand between "target creature" and "gets": "target creature an
# opponent controls gets", "target creature with flying gets". "you control" may not, nor
# a comma, which starts another clause ("target creature becomes black, gets +1/-1") (DEC-1191).
# "you may have target creature get -2/-2" reads too.
_TARGET_CREATURE_GETS = r"target creature(?: (?:(?!you control\b)[^.,;\n]){1,40}?)? gets? "
# A cut to toughness: "-2/-2", "-X/-X", and beside a gain to power "+3/-3", "+X/-X" (DEC-1184).
# A cut to power alone ("-3/-0") stops one attack; it is no answer (DEC-1191).
_TOUGHNESS_CUT = re.compile(_TARGET_CREATURE_GETS + r"[+-](?:\d+|x)/-(?:[1-9]\d*|x)")
# A power cut is an answer when its sentence, or the next one, then destroys the creature
# at power 0 or less (Depressurize, DEC-1191).
_POWER_CUT_KILL = re.compile(
    _TARGET_CREATURE_GETS
    + r"-(?:\d+|x)/-0\b[^.\n]*(?:\. ?)?[^.\n]*?\bpower is 0 or less, destroy (?:it|that creature)\b"
)


def _detect_removal_spot(oracle: str, type_line: str) -> tuple[str, float] | None:
    m = next(
        (
            t
            for t in _SPOT_TARGET.finditer(oracle)
            if not _GRAVEYARD_CARD.match(oracle, t.end()) and not _is_blink(oracle, t)
        ),
        None,
    )
    if m:
        # "destroy target creature you control" — that's a sac outlet, not removal.
        # A blink of your creature is neither; the later detectors read it.
        if any(not _is_blink(oracle, s) for s in _SAC_OUTLET.finditer(oracle)):
            return ("utility", 0.6)
        return ("removal-spot", 0.85)
    if re.search(
        r"return " + _UP_TO + r"target (?:creature|nonland permanent|permanent) to (?:its|their) owner['’]?s? hand",
        oracle,
    ):
        return ("removal-spot", 0.8)
    if _TOUGHNESS_CUT.search(oracle) or _POWER_CUT_KILL.search(oracle):
        return ("removal-spot", 0.65)
    return None


# "That player draws an additional card" is a draw too (Howling Mine, DEC-1197).
_DRAW = re.compile(
    r"draws? (?:a|one|two|three|four|five|six|seven|eight|nine|ten|x|that many|\d+) cards?|"
    r"draws? (?:an|one|two|three|four|five|six|seven|eight|nine|ten|x|that many|\d+) additional cards?|"
    r"draw cards equal to"
)
# Read on the draw's own line. A cost before ":" makes the draw repeatable,
# unless the cost spends the card itself: it sacrifices the card, discards it,
# or exiles it from any zone (DEC-478, DEC-1198, DEC-1197). A Saga line that names two
# or more chapters ("i, ii — ") gives its draw once for each chapter, and a draw "if an
# opponent would draw" comes on each of their draws (Notion Thief, DEC-1197).
_REPEATABLE_DRAW = re.compile(
    r"\bwhenever\b|\bat the beginning of (?!the next)|^[ivx]+(?:, [ivx]+)+ — |\bif an opponent would draw\b|"
    r"^(?:(?!sacrifice this|discard this|exile this (?:card|creature|artifact)\b)[^(\n])*:"
)
# The subject of a draw by another player, read in the draw's sentence just before the draw:
# "each opponent draws", "whenever a player draws", "if an opponent would draw", and "that
# player" after "each opponent's draw step". "You and target opponent each draw" stays yours,
# and so does "that player" after "each player's draw step" (DEC-1197).
_OTHER_DRAW = re.compile(
    r"(?<!you and )(?:(?:an|each|target|that) opponent|your opponents|defending player|each other player|"
    r"whenever (?:a|another|enchanted) player|if (?:a|another) player|"
    r"(?:an|each|target) opponent's [^,]*, (?:that player|they)) (?:would |may |each )?$"
)


def _my_draws(oracle: str) -> list[re.Match]:
    """The draws of `_DRAW` whose subject may be you."""
    draws = []
    for m in _DRAW.finditer(oracle):
        sentence = max(oracle.rfind(".", 0, m.start()), oracle.rfind("\n", 0, m.start())) + 1
        if not _OTHER_DRAW.search(oracle, sentence, m.start()):
            draws.append(m)
    return draws


def _own_names(card: dict) -> tuple[str, ...]:
    """The names by which a card's text names itself: each face, and a legend's short name ("ed-e")."""
    names = {card.get("name") or ""} | {face.get("name") or "" for face in card.get("card_faces") or []}
    names |= {name.split(",")[0] for name in names}
    return tuple(sorted({name.lower() for name in names if name}, key=len, reverse=True))


_COUNT = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5}
_COUNT_WORD = "|".join(_COUNT)
# "Draw two cards, then discard a card": the discard counts against the draw (DEC-1197).
_LOOT = re.compile(rf"draws? ({_COUNT_WORD}) (?:additional )?cards?,? then discards? ({_COUNT_WORD}) cards?")
_ONE_DRAW = re.compile(rf"draws? ({_COUNT_WORD}) (?:additional )?cards?\b(?! for each)")
# A discard just before the draw counts against it too: "discard a card, then draw a card",
# "you may discard a card. if you do, draw a card", and a cost "discard a card: draw a card",
# also in a Blood token's reminder text. "Sacrifice an artifact or discard a card" may spend no
# card from your hand, so it does not count (DEC-1197).
_RUMMAGE = re.compile(
    rf"(?<!\bor )discards? ({_COUNT_WORD}) cards?(?: at random)?(?:,? then|\. if (?:you|they) do,) "
    r"(?:you |they )?(?:may )?$"
)
_COST_DISCARD = re.compile(rf"\bdiscard ({_COUNT_WORD}) cards?\b")
# A card discarded to cast the spell counts against its draw too (Tormenting Voice, DEC-1197).
_DISCARD_COST = re.compile(rf"as an additional cost to cast this spell, discard ({_COUNT_WORD}) cards?")
# Words, outside reminder text, by which the card gives its one draw again (DEC-1198 probe P3, DEC-1197).
_DRAW_AGAIN = re.compile(
    r"\b(?:gravestorm|storm|replicate)\b|\bcopy (?:it|this spell)\b|same mode more than once|"
    r"return this card from your graveyard to your hand|becomes prepared|"
    r"\benters or (?:dies|is put into a graveyard)|"
    r"\b(?:flashback|buyback|cipher|harmonize)\b|\bescape—|\binvestigate twice\b"
)


def _draw_net(oracle: str, m: re.Match) -> int | None:
    """The cards that one use of the draw adds: N drawn less M discarded by its loot, its rummage
    or its cost. None when N is no number ("x", "that many", "a card for each")."""
    loot = _LOOT.match(oracle, m.start())
    drawn = loot or _ONE_DRAW.match(oracle, m.start())
    if not drawn:
        return None
    net = _COUNT[drawn[1]] - (_COUNT[loot[2]] if loot else 0)
    start = oracle.rfind("\n", 0, m.start()) + 1
    rummage = _RUMMAGE.search(oracle, start, m.start())
    if rummage:
        net -= _COUNT[rummage[1]]
    colon = oracle.rfind(":", start, m.start())
    if colon >= 0 and not re.search(r'[()"]', oracle[colon : m.start()]):
        cost_start = max(oracle.rfind("(", start, colon), oracle.rfind('"', start, colon), start)
        cost = _COST_DISCARD.search(oracle, cost_start, colon)
        if cost:
            net -= _COUNT[cost[1]]
    return net


def _adding_draws(oracle: str) -> list[re.Match]:
    """Your draws that add a card on each use. A loot or rummage that discards as many cards as it
    draws adds none, even when it repeats (DEC-1197)."""
    return [m for m in _my_draws(oracle) if (net := _draw_net(oracle, m)) is None or net > 0]


def _is_cantrip(oracle: str, draws: list[re.Match], names: tuple[str, ...] = ()) -> bool:
    """One draw that adds one card or none, outside a repeatable ability, nets 0 cards or fewer (DEC-478):
    a draw of N cards less the cards that its loot or its cost discards, N - M of 1 or less (DEC-1197).
    A draw that the card gives again nets N - M once more, so it must add no card (DEC-1197)."""
    if len(draws) != 1:
        return False
    net = _draw_net(oracle, draws[0])
    cost = _DISCARD_COST.search(oracle)
    again = _DRAW_AGAIN.search(re.sub(r"\([^)]*\)", "", oracle))
    if net is None or net - (_COUNT[cost[1]] if cost else 0) > (0 if again else 1):
        return False
    start = oracle.rfind("\n", 0, draws[0].start()) + 1
    while start > 0 and oracle.startswith("•", start):  # a mode: read from its header line
        start = oracle.rfind("\n", 0, start - 1) + 1
    end = oracle.find("\n", draws[0].start())
    line = oracle[start : end if end >= 0 else len(oracle)]
    for name in names:  # "sacrifice stone of erech" spends the card as "sacrifice this" does (DEC-1197)
        line = re.sub(rf"\b{re.escape(name)}\b", "this", line)
    return not _REPEATABLE_DRAW.search(line)


def _detect_card_draw(oracle: str, type_line: str, card: dict) -> tuple[str, float] | None:
    draws = _adding_draws(oracle)
    if not draws or _is_cantrip(oracle, draws, _own_names(card)):
        return None
    # Creature with an "enters" trigger that draws is more often classified
    # engine/value than pure card-draw — hand off to human review.
    if "creature" in type_line and re.search(r"when (?:this creature|\w+) enters", oracle):
        return ("card-draw", 0.65)
    return ("card-draw", 0.85)


# This classifier's `protection` is narrower than the role's definition in
# docs/role-taxonomy.md, on purpose (DEC-1143): a false tag offers a wrong
# remedy, and a missed card keeps its other role. It detects a card that
# protects your permanents. Since 2026-12-23 the role also covers protecting
# yourself ("you have hexproof"), fog effects and stopping opponents from
# casting spells during your turn: none of these is detected here. Nor is a
# grant that holds only on your turn, or a grant to the card itself, which is
# not `protection` in the role's definition either.
_PROTECTION_KEYWORD = r"(?<!with )(?:hexproof|indestructible|shroud|protection from|\bward\b)"
_PROTECTION_PATTERNS = (
    # "Permanents you control gain hexproof and indestructible until end of turn."
    re.compile(
        r"\b(?!spells\b|abilities\b|sources\b)(?:creatures|permanents|artifacts|enchantments|"
        r"planeswalkers|[a-z\-]+s) you control[^.]*? (?<!\byou )(?:gain|have|get [^.]*? and gain) "
        r"[^.]*?" + _PROTECTION_KEYWORD
    ),
    # "All Slivers have shroud."
    re.compile(r"\ball [a-z\-]+(?: creatures)? (?:gain|have) [^.]*?" + _PROTECTION_KEYWORD),
    # "Target creature you control gains indestructible until end of turn."
    re.compile(
        r"\btarget (?:[a-z\-]+ )*?(?:creature|permanent|artifact|enchantment|planeswalker)s?"
        r"(?: you control)? (?:gains?|has|gets? [^.]*? and gains?) [^.]*?" + _PROTECTION_KEYWORD
    ),
    # "Equipped creature has hexproof and haste."
    re.compile(
        r"\b(?:equipped|enchanted) (?:creature|permanent|artifact)[^.]*? (?:gains?|has) [^.]*?"
        + _PROTECTION_KEYWORD
    ),
    # "Any number of target nonland permanents you control phase out."
    re.compile(
        r"\b(?:permanents?|creatures?|planeswalkers?|artifacts?|enchantments?) you control phases? out\b"
    ),
    # "Regenerate target creature."
    re.compile(r"\bregenerate (?:target|each|all|another)\b"),
    re.compile(r"\b(?:totem|umbra) armor\b"),
    # "When enchanted creature dies, return that card to the battlefield."
    re.compile(
        r"(?:\bwhen(?:ever)? (?:enchanted|equipped) (?:creature|permanent) dies|"
        r"gains? \"when this creature dies)[^.]*?return (?:it|that card) to the battlefield"
    ),
    # "Change the target of target spell or ability with a single target."
    re.compile(r"(?:change the target of|choose new targets for) target (?:[a-z ]*?)spell"),
    # "Exile up to one target creature you control, then return it to the battlefield."
    re.compile(
        r"\bexile (?:any number of |up to \w+ )?(?:other |another )?target (?:[a-z\-/ ]*?)"
        r"(?:creatures?|permanents?)(?: and/or planeswalkers)? you control[^.]*?\.? (?:then )?return"
    ),
    # "Prevent all damage that would be dealt to creatures you control this turn."
    re.compile(
        r"damage (?:that )?would be dealt to (?:another |a )?(?:creature|permanent)s? you control"
        r"[^.]*?prevent|prevent all (?:combat )?damage that would be dealt (?:this turn )?to "
        r"(?:creatures|permanents) you control"
    ),
)
_YOUR_TURN_ONLY = re.compile(
    r"during your turn|as long as it's your turn|\bon your turn\b|\byour (?:upkeep|end step)\b|"
    r"\bwhenever you attack\b|\bwhenever [^.]*?\battacks?\b(?! or blocks?)|\battacking creatures?\b|"
    r"deals combat damage to a player"
)
_NOT_A_SAVE = re.compile(
    r"loses all (?:other )?abilities|is goaded|targets only (?:a player|this creature)|if that target is you"
)
# A sorcery, or the "enters" trigger of a card without flash, acts on your turn:
# a grant until end of turn or a blink then saves nothing on another turn.
_ENTERS_TRIGGER = re.compile(r"\bwhen(?:ever)? [^.]*?\benters\b")
_HAS_FLASH = re.compile(r"(?:^|\n|, )flash\b")
_SHORT_EFFECT = re.compile(r"until end of turn|\bthis turn\b|\breturn (?:it|that card|those cards|them)\b")


def _detect_protection(oracle: str, type_line: str) -> tuple[str, float] | None:
    if "you control enchanted creature" in oracle:
        return None  # an Aura that steals the creature
    for pattern in _PROTECTION_PATTERNS:
        for m in pattern.finditer(oracle):
            # The sentence around the match, read by the exclusions below.
            start = max(oracle.rfind(".", 0, m.start()), oracle.rfind("\n", 0, m.start())) + 1
            end = min(i for i in (oracle.find(".", m.end()), oracle.find("\n", m.end()), len(oracle)) if i >= 0)
            if _YOUR_TURN_ONLY.search(oracle, start, end) or _NOT_A_SAVE.search(oracle, start, end):
                continue
            sorcery_speed = all("sorcery" in face for face in type_line.split(" // ")) or (
                _ENTERS_TRIGGER.search(oracle, start, m.start())
                and "turned face up" not in oracle[start:end]
                and not _HAS_FLASH.search(oracle)
            )
            if sorcery_speed and _SHORT_EFFECT.search(oracle, start, end):
                continue
            return ("protection", 0.8)
    return None


DETECTORS = (
    _detect_land,
    _detect_counterspell,
    _detect_ramp,
    _detect_removal_board,
    _detect_tutor,
    _detect_removal_spot,
    _detect_card_draw,
    _detect_protection,
)


def classify(card_data: dict) -> tuple[str | None, float]:
    """Return (primary_role, confidence). (None, 0.0) when nothing matches."""
    oracle, type_line = spell_oracle_and_type(card_data)
    oracle_lc = oracle.lower()
    type_lc = type_line.lower()
    for fn in DETECTORS:
        result = (
            fn(oracle_lc, type_lc, card_data)
            if fn in (_detect_land, _detect_card_draw)
            else fn(oracle_lc, type_lc)
        )
        if result:
            return result
    return (None, 0.0)


def _is_land_card(card_data: dict) -> bool:
    if is_mdfc_with_land_back(card_data):
        return False
    return "land" in (card_data.get("type_line") or "").lower()


def _has_permanent_face(type_line: str) -> bool:
    return any(
        token in type_line
        for token in ("artifact", "creature", "enchantment", "planeswalker", "battle")
    )


def classify_tutor_roles(
    card_data: dict, existing_primary: str | None
) -> tuple[str, str | None, float] | None:
    """Return a primary/secondary tutor retag when oracle text warrants one.

    This is intentionally narrower than --force: it only changes cards with
    library-search tutor text, leaving unrelated role judgments untouched.
    """
    oracle, type_line = spell_oracle_and_type(card_data)
    oracle_lc = oracle.lower()
    type_lc = type_line.lower()
    if not _SEARCH_LIBRARY.search(oracle_lc):
        return None
    if len(_NAMED_SEARCH.findall(oracle_lc)) == len(_SEARCH_LIBRARY.findall(oracle_lc)):
        return None  # each search names its card, as in _detect_tutor (DEC-1161)

    is_mana_land_search = bool(_MANA_DEVELOPMENT_LAND_SEARCH.search(oracle_lc))
    is_unrestricted_land_tutor = bool(_UNRESTRICTED_LAND_TUTOR.search(oracle_lc))

    if is_mana_land_search and not is_unrestricted_land_tutor:
        return None

    if _is_land_card(card_data):
        return ("land", "tutor", 0.9)

    is_instant_or_sorcery = "instant" in type_lc or "sorcery" in type_lc
    has_permanent_face = _has_permanent_face(type_lc)

    if "counter target" in oracle_lc and "transmute" in oracle_lc:
        return (existing_primary or "counterspell", "tutor", 0.85)

    if "planeswalker" in type_lc:
        return (existing_primary or "engine", "tutor", 0.75)

    repeatable_or_engine_tutor = (
        re.search(r"\{t\}.{0,160}search your library", oracle_lc, re.DOTALL)
        or "becomes prepared" in oracle_lc
        or re.search(r"search your library.{0,160}activate only as a sorcery", oracle_lc, re.DOTALL)
        or re.search(r"whenever[^.]+search your library", oracle_lc, re.DOTALL)
    )
    if has_permanent_face and repeatable_or_engine_tutor:
        return ("engine", "tutor", 0.85)

    if is_unrestricted_land_tutor:
        secondary = "ramp" if "onto the battlefield" in oracle_lc else None
        return ("tutor", secondary, 0.85)

    if is_instant_or_sorcery and not has_permanent_face:
        return ("tutor", None, 0.9)

    if has_permanent_face:
        secondary = None
        if "costs {" in oracle_lc and "less to cast" in oracle_lc:
            secondary = "ramp"
        elif "untap another target permanent" in oracle_lc:
            secondary = "engine"
        return ("tutor", secondary, 0.8)

    return ("tutor", None, 0.8)


# ---- Per-deck processing ----------------------------------------------------

def process_deck(path: Path, mirror: dict, force: bool, retag_tutors: bool) -> dict:
    deck = json.loads(path.read_text())
    deck_id = deck.get("id") or path.parent.name
    proposals = []
    cards_changed = 0

    for card in deck.get("decklist", []):
        name = card.get("name", "")
        existing = card.get("primary_role")
        if not retag_tutors and existing and not force:
            continue
        scry = mirror.get(name)
        if not scry and " // " in name:
            scry = mirror.get(name.split(" // ", 1)[0])
        if not scry:
            proposals.append(
                {"name": name, "old": existing, "new": None, "confidence": 0.0, "action": "missing"}
            )
            continue

        old_secondary = card.get("secondary_role")
        if retag_tutors:
            tutor_roles = classify_tutor_roles(scry, existing)
            if not tutor_roles:
                continue
            new_role, new_secondary, conf = tutor_roles
            changed = existing != new_role or old_secondary != new_secondary
            proposals.append(
                {
                    "name": name,
                    "old": existing,
                    "old_secondary": old_secondary,
                    "new": new_role,
                    "new_secondary": new_secondary,
                    "confidence": round(conf, 2),
                    "action": "apply" if changed else "unchanged",
                    "needs_review": False,
                }
            )
            if not changed:
                continue
            card["primary_role"] = new_role
            if new_secondary:
                card["secondary_role"] = new_secondary
            elif "secondary_role" in card:
                del card["secondary_role"]
            if "_needs_review" in card:
                del card["_needs_review"]
            cards_changed += 1
            continue

        role, conf = classify(scry)
        if conf >= AUTO_APPLY_THRESHOLD:
            action, new_role, needs_review = "apply", role, False
        elif conf >= REVIEW_THRESHOLD:
            action, new_role, needs_review = "review", role, True
        else:
            action, new_role, needs_review = "low", None, False

        proposals.append(
            {
                "name": name,
                "old": existing,
                "old_secondary": old_secondary,
                "new": new_role,
                "new_secondary": None,
                "confidence": round(conf, 2),
                "action": action,
                "needs_review": needs_review,
            }
        )

        if new_role:
            card["primary_role"] = new_role
            if needs_review:
                card["_needs_review"] = True
            elif "_needs_review" in card:
                del card["_needs_review"]
            cards_changed += 1

    return {
        "deck_id": deck_id,
        "path": path,
        "deck": deck,
        "proposals": proposals,
        "cards_changed": cards_changed,
    }


def print_report(result: dict, dry_run: bool) -> None:
    deck_id = result["deck_id"]
    proposals = result["proposals"]
    by_action: dict[str, list] = {"apply": [], "review": [], "low": [], "missing": [], "unchanged": []}
    for p in proposals:
        by_action[p["action"]].append(p)
    print(f"\n[{deck_id}]")
    print(
        f"  apply: {len(by_action['apply'])}  review: {len(by_action['review'])}  "
        f"low: {len(by_action['low'])}  missing: {len(by_action['missing'])}  "
        f"unchanged: {len(by_action['unchanged'])}"
    )
    if not dry_run:
        return
    for p in by_action["apply"]:
        old_role = str(p["old"])
        old_secondary = p.get("old_secondary")
        old = f"{old_role}/{old_secondary}" if old_secondary else old_role
        new_role = p["new"]
        new_secondary = p.get("new_secondary")
        new = f"{new_role}/{new_secondary}" if new_secondary else new_role
        print(
            f"    APPLY    {p['confidence']:.2f}  {old:>22} -> {new:<22} {p['name']}"
        )
    for p in by_action["review"]:
        print(
            f"    REVIEW   {p['confidence']:.2f}  {str(p['old']):>14} -> {p['new']:<14} {p['name']}  (_needs_review)"
        )
    for p in by_action["low"]:
        print(f"    LOW      {p['confidence']:.2f}  {p['name']}")
    for p in by_action["missing"]:
        print(f"    MISSING  ----  {p['name']}")


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Heuristic primary_role auto-tagger (DEC-117)")
    target = parser.add_mutually_exclusive_group()
    target.add_argument("--deck", help="Single deck id")
    target.add_argument("--all", action="store_true", help="All decks")
    parser.add_argument(
        "--force", action="store_true", help="Overwrite existing primary_role values"
    )
    parser.add_argument(
        "--retag-tutors",
        action="store_true",
        help="Correct existing library-search cards to tutor primary/secondary roles only",
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="Print proposed diffs; don't write deck.json"
    )
    args = parser.parse_args(argv)

    if args.deck is None and not args.all:
        args.all = True

    if args.deck is not None:
        paths = [DECKS_DIR / args.deck / "deck.json"]
        if not paths[0].exists():
            print(f"Unknown deck: {args.deck} ({paths[0]})", file=sys.stderr)
            return 1
    else:
        paths = sorted(DECKS_DIR.glob("*/deck.json"))

    mirror = load_mirror()

    total_changed = 0
    for p in paths:
        result = process_deck(p, mirror, args.force, args.retag_tutors)
        print_report(result, args.dry_run)
        if not args.dry_run and result["cards_changed"] > 0:
            p.write_text(json.dumps(result["deck"], indent=2, ensure_ascii=False) + "\n")
        total_changed += result["cards_changed"]

    print(f"\nTotal cards updated: {total_changed}")
    if args.dry_run:
        print("(dry run — no files written)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
