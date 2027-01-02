"""left.py DECK_JSON TESTS_JSON (bench/goldfish_reach.py): each condition of Python's goldfish that a game reads
and that, over both files, never takes one of its outcomes, under why. The reasons are written by hand; a condition
with none is listed as unexplained, and the exit is then 1."""
import json, re, sys

NEEDS = "one mana or more is asked for, and is there: a cost of nothing is answered before (5147)"
IMPOSSIBLE = {
    4697: "it returned before, where there is no land", 5111: "a payment is found before (5101): one is listed",
    5154: NEEDS, 5157: NEEDS, 5257: NEEDS, 5298: NEEDS, 5306: NEEDS, 5316: NEEDS, 5329: NEEDS, 5339: NEEDS,
    5341: NEEDS, 5354: NEEDS, 5361: NEEDS, 5392: NEEDS, 5400: "the mana of a payment is as many as its cost",
    5133: NEEDS,
    5165: "from 0 on: one count at least; and with every one-shot source the mana pays, as was just asked (5180)",
    5231: "of no group there is one choice, of none",
    5172: "every source together pays, asked before: one of the sizes does", 5176: "the choices of N of N or more",
    5274: "the usable are as many as the need (5250)", 5440: "a written list", 5485: "the last filter: another raises",
    5524: "it returned before, where there is no reducer", 5643: "it returned before, where nothing can tap",
    5644: "the way that taps nothing is put there first (5642)", 5653: "of the ways one is within no other",
    5745: "a written list", 6004: "only a piece that is not in the hand is asked for (7561)", 6742: "while True",
    6752: "a paid mulligan puts one card to the bottom", 7287: "the turn is given as the pool is made",
    7349: "a slot or piece with no option ends its line before", 7521: "asked only where there is a combo line (9447)",
    7532: "asked only where there is a combo line (9447)", 7693: "it returned before, where no slot is open (7689)",
    8332: "a written 0",
    9703: "of the ways one is within no other (5653): one is always given", 9954: "while True",
    10057: "the turn ends before, where nothing is payable",
    10542: "only what can be paid now is held (9466)", 10581: "while True",
    10572: "asked only where a creature that attacks would take a hold's mana"}
REFUSED = [
    ("a value of a card, a land's entry or a cost (PROFILE, ENTRY, SEARCH, COST)",
     r'landFetch|imprint|enchantsLandType|landFaces|manaBoard|landEntryCost|manaTurns|manaOnce|onceSpent|manaOneColour|'
     r'landCrack|[lL]andGrant|conditionalCreature|neverPlayed|landEngineHeld|stationBody|landSwap|sharedType|perType|'
     r'"X"|manaLastTurn|"once"|atom\.once|order == 1|hand_only|not in keep|lasting_only|"reserve"|"reveal"|other\w+At|'
     r'basicsAt|legendaryCreature|urza|group|one_colour|extras|isinstance\(pip|landEngineTrigger|fetches_instead|'
     r'fetch_home|hybrid|"kind"|rank == 2|grant|exiled|aura_land_out|land_cost_payable|takes_enough|LandLedger|'
     r'^search$|^cost is None', {5159, 5168, 5184, 5247, 5250, 6809, 8258, 8269, 8635, 8934,
                         9120}),
    ("another engine, a held activation, combat modifiers, haste sources (CONTEXT)",
     r'_engine\b|_engine\[|^engine is|modifiers|ping_|token_makers|cascade|life_gain|swarm|haste_sources|draw_engines|'
     r'paid_combat|table_thirds|tokens|held is|excluded_attackers|any_attacker|phase_index|floating is|taps is|'
     r'CREATURE_ENTRY_TRIGGERS|not sources|tap_gate|per_other_creature|celebrant|costs$', {2944, 9491, 8916, 8918}),
    ("a reducer of another kind: the port has a whole amount and convoke (REDUCER, CONVOKE, FILTERED)",
     r'"affinity"|firstEachTurn|perCounter|"self"|"other"|commandZone|"free"|free_|chosen_x|isinstance\(amount|^needs|'
     r'improvise|how == "convoke"|units\[index\]|convokeTokens|cost_reducers|config is None|^spells is not None$|'
     r'^source is None', {5557}),
    ("a combo line's start piece, extra cost, creatures, feeders or haste by an Equipment; a piece that supplies "
     "another; a slot of the commander; a tutor that sacrifices (COMBO, DELIVERY, SLOT)",
     r'isCommander|kinds|startPiece|start_piece|start_recast|needsCreature|extraCost|WITH_OTHER_CARDS|hand_pieces|'
     r'feeders|leaf_ok', set())]
# A loop whose outcomes are missing for two reasons: it is filed under what is refused.
TWO_REASONS = {5166: ("a value of a card, a land's entry or a cost (PROFILE, ENTRY, SEARCH, COST)",
                      "never empty: impossible, no more are taken than there are. Never exhausted: refused, a one-shot "
                      "source that has to pay, which the choice of none leaves out (once.py)")}
CONSTANTS = {"[]", "()", "{}", "0", "frozenset()"}


def why(site) -> tuple[str, str]:
    line, text = site["line"], site["text"]
    if text in CONSTANTS:
        return "impossible", "a written constant that is empty"
    if line in TWO_REASONS:
        return "refused", TWO_REASONS[line][0]
    if IMPOSSIBLE.get(line) and not (line in (10057, 10542) and text not in ("candidates", "was")):
        return "impossible", IMPOSSIBLE[line]
    if line == 7553:
        return "refused", "a line with no piece"
    for reason, pattern, lines in REFUSED:
        if line in lines or re.search(pattern, text):
            return "refused", reason
    return "unexplained", "no reason is written"


deck, tests = (json.load(open(path))["sites"] for path in sys.argv[1:])
left, unread, given = {}, {}, 0
for a, b in zip(deck, tests, strict=True):
    assert (a["line"], a["column"], a["text"]) == (b["line"], b["column"], b["text"])
    both = {k: a["outcomes"].get(k, 0) + b["outcomes"].get(k, 0) for k in a["outcomes"] | b["outcomes"]}
    if not any(both.values()):
        unread[a["function"]] = unread.get(a["function"], 0) + 1
        continue
    missing = [k for k, n in both.items() if not n]
    given += any(a["outcomes"].values()) and not all(a["outcomes"].values()) and not missing
    if missing:
        kind, reason = why(a)
        beside = TWO_REASONS[a["line"]][1] if a["line"] in TWO_REASONS else reason if kind == "impossible" else ""
        left.setdefault((kind, reason if kind == "refused" else ""), []).append((a, missing, beside))
print(f"{len(deck)} conditions; {len(deck) - sum(unread.values())} read; {sum(map(len, left.values()))} without every "
      f"outcome, below; {given} that the deck's own games left without one have it in the tests' games")
for (kind, reason), sites in sorted(left.items()):
    print(f"\n{kind}{': ' + reason if reason else ''} ({len(sites)})")
    for site, missing, beside in sites:
        print(f"  {site['line']}:{site['column']} {site['function']}, {site['kind']}, never {' nor '.join(missing)}: "
              f"{' '.join(site['text'].split())[:110]}" + (f"  [{beside}]" if beside else ""))
print("\nA condition that is never read stands behind one of those above, or in a function that only they call.")
print(f"never read, by function ({sum(unread.values())})")
for name, count in sorted(unread.items(), key=lambda item: -item[1]):
    print(f"  {name}: {count}")
sys.exit(any(kind == "unexplained" for kind, _ in left))
