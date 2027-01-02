"""One deck, one mode, main's exporter at c68189dd, in this one process. Nothing of the exporter's file is changed.

    nice uv run --offline python -B measure.py DECK plain|memo-on|memo-off [--games N] [--control]

plain:    timers only (CPU time of this process) round each game, each mulligan and each castable-sources search.
memo-on:  counters, the exporter as it stands.
memo-off: the same counters; before each GoldfishManaPool._any_payment the pool's ``answers`` is emptied, so the
          exporter's own body builds it again and searches again. ``views`` (paying_for) stays: it keeps pools, no answer.
The games are the export's: compute_goldfish_section itself, its chunks, seeds and merge, with multiprocessing.Pool
replaced by a map in this process.
"""
import argparse, hashlib, json, multiprocessing, os, statistics, sys, time
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
MAIN = HERE / "main"
sys.path.insert(0, str(MAIN / "scripts"))
import export_simulation_results as x   # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("deck"); ap.add_argument("mode", choices=["plain", "memo-on", "memo-off"])
ap.add_argument("--games", type=int, default=x.GOLDFISH_GAMES); ap.add_argument("--control", action="store_true")
a = ap.parse_args()
cpu = time.process_time_ns
load0, wall0, cpu0 = os.getloadavg(), time.time(), cpu()
x.GOLDFISH_GAMES = a.games
P = x.GoldfishManaPool
digest = hashlib.sha256()
games = []                       # one dict a game
n = Counter()                    # running counters
timers = Counter()
searches = []                    # one dict a castable-sources call
where = {"mull": False, "search": None, "by": "rule"}


class Serial:
    def __init__(self, *_): pass
    def __enter__(self): return self
    def __exit__(self, *_): return False
    def map(self, f, args): return [f(each) for each in args]


multiprocessing.Pool = Serial

real_game, real_mull = x.simulate_goldfish_game, x.commander_mulligan_goldfish
real_search, real_bottom, real_should = x.goldfish_castable_sources, x.goldfish_bottom_cards, x.should_goldfish_mulligan


def game(*args):
    before, t = Counter(n), cpu()
    gone.clear()
    found = real_game(*args)
    timers["game"] += cpu() - t
    digest.update(repr(found).encode())
    games.append({k: n[k] - before[k] for k in n if n[k] != before[k]})
    return found


def mulligan(*args):
    t, where["mull"] = cpu(), True
    try:
        return real_mull(*args)
    finally:
        where["mull"] = False
        timers["mulligan"] += cpu() - t


def should(hand, library, context):
    n["hands"] += 1
    return real_should(hand, library, context)


def bottom(*args):
    n["bottomed"] += 1
    where["by"] = "bottom"
    try:
        return real_bottom(*args)
    finally:
        where["by"] = "rule"


def search(hand, library, context):
    n["search_" + where["by"]] += 1
    s = {"by": where["by"], "sources": len({c for c in hand if c in context["mulliganSources"]}),
         "states": 0, "peak": 0, "turns": 0, "orders": 0, "unpaid": 0, "frontier": 0, "begun": 0, "finds": 0}
    before, t, where["search"] = Counter(n), cpu(), s
    live["now"] = 0
    try:
        found = real_search(hand, library, context)
    finally:
        where["search"] = None
        ns = cpu() - t
        timers["search"] += ns
    timers["search_with_source" if s["sources"] else "search_without"] += ns
    s["found"] = len(found)
    s["questions"] = n["pay"] + n["can"] - before["pay"] - before["can"]
    s["tries"] = n["match"] - before["match"]
    s["us"] = ns / 1000
    searches.append(s)
    return found


live = {"now": 0}
gone = {}                        # this game's: (turn, source) -> its name, mana that left the pool unspent
x.simulate_goldfish_game, x.commander_mulligan_goldfish = game, mulligan
x.goldfish_castable_sources = search
x.goldfish_bottom_cards, x.should_goldfish_mulligan = bottom, should
returned = Counter()             # (phase, card, extra mana the old accounting would add) -> times
left_names = Counter()

if a.mode != "plain":
    O = x.OpeningLine
    o_init, o_next, o_cast = O.__init__, O.next_turn, O.casting

    def init(self, *args):
        o_init(self, *args)
        self.counted = where["search"]
        self.counted["states"] += 1
        live["now"] += 1
        self.counted["peak"] = max(self.counted["peak"], live["now"])

    def gone_line(self):
        if getattr(self, "counted", None) is not None:
            live["now"] -= 1

    turn_lines = {}

    def next_turn(self):
        out, s = o_next(self), where["search"]
        turn = out[0].turn
        if s["turns"] != turn:
            s["turns"], turn_lines["in"], turn_lines["out"] = turn, 0, 0
        turn_lines["in"] += 1
        turn_lines["out"] += len(out)
        s["frontier"], s["begun"] = max(s["frontier"], turn_lines["in"]), max(s["begun"], turn_lines["out"])
        s["finds"] = max(s["finds"], len(out))
        return out

    def casting(self, names):
        out, s = o_cast(self, names), where["search"]
        s["orders"] += 1
        s["unpaid"] += out is None
        return out

    O.__init__, O.__del__, O.next_turn, O.casting = init, gone_line, next_turn, casting

    r_match, r_payment, r_any, r_alloc, r_can, r_pay, r_convert = (
        P._match, P._payment, P._any_payment, P._allocate, P.can_cast, P.pay, P.convert)
    state = {"first": False, "choices": None}

    def phase(key, by=1):
        n[key] += by
        if where["mull"]:
            n["mull_" + key] += by

    def match(self, *args):
        phase("match")
        return r_match(self, *args)

    def payment(self, *args):
        out = r_payment(self, *args)
        if not state["first"]:
            state["choices"].append(out is not None)
        return out

    def any_payment(self, *args):
        if a.mode == "memo-off":
            self.answers = (None, None, None, {}, {})
        phase("any")
        outer, state["first"] = state["first"], True
        try:
            return r_any(self, *args)
        finally:
            state["first"] = outer

    def size(pips):
        return len(x.coloured_pips(pips)) + pips.get("generic", 0)

    def classed(before, port, kind):
        """The port's tries of this question, and beside Python's."""
        phase("port", port)
        own = n["match"] - before
        n[f"q_{kind}_" + ("fewer" if port < own else "equal" if port == own else "more")] += 1

    def can(self, pips):
        phase("can")
        need, before = size(pips), n["match"]
        out = r_can(self, pips)
        classed(before, int(need > 0 and len(self.sources) >= need), "can")
        return out

    def allocate(self, pips):
        phase("allocate")
        need, before, outer, state["choices"] = size(pips), n["match"], state["choices"], []
        out = r_alloc(self, pips)
        tries, state["choices"] = state["choices"], outer
        port = int(need > 0 and len(self.sources) >= need)
        if tries:
            port += tries.index(True) + 1
        classed(before, port, "pay_choices" if tries else "pay_one")
        return out

    def pay(self, pips, keep=()):
        phase("pay")
        n["pay_keep"] += bool(keep)
        return r_pay(self, pips, keep)

    def convert(self, made, converters):
        before = Counter(map(x.atom_source_id, self.sources))
        credited, added = self.credited, self.added
        names = {}
        out = r_convert(self, made, converters)
        old = new = 0
        for source, atoms in made.items():
            had, now, most = before.get(source, 0), len(atoms), credited.get(source, 0)
            old_gain, new_gain = max(0, now - had), max(0, now - most)
            old, new = old + old_gain, new + new_gain
            if old_gain != new_gain:
                name = next((atom.source["name"] for atom in atoms), "?")
                returned[("mulligan" if where["mull"] else "game", name, old_gain - new_gain)] += 1
                n["returned"] += 1
        n["converts"] += 1
        # A source whose mana was credited, is not used and is in the pool no more.
        now = Counter(map(x.atom_source_id, self.sources))
        for source, most in credited.items():
            if source is not None and source not in self.tapped and now.get(source, 0) < most:
                if (self.turn, source) not in gone:
                    gone[(self.turn, source)] = 1
                    n["left_unspent"] += 1
                    record = self.records.get(source)
                    left_names[(record or {}).get("name", "?")] += 1
        assert self.added - added == new, (self.added - added, new)
        return out

    P._match, P._payment, P._any_payment, P._allocate, P.can_cast, P.pay, P.convert = (
        match, payment, any_payment, allocate, can, pay, convert)

name = x.DECKS[a.deck]
deck_data = json.loads((MAIN / "data/commanders" / a.deck / "deck.json").read_text())
metadata = json.loads(x.METADATA_FILE.read_text())
committed = json.loads((MAIN / "data/commanders" / a.deck / "simulation.json").read_text())
decklist = name.simulation.build_decklist(deck_data)
args = (decklist, deck_data, metadata, deck_data["commander"], name.colours, a.deck)

if a.control:
    # The instrument must see mana that leaves and comes back: a board of one mana creature, its mana taken out
    # of the pool as an attack does, then read again.
    ctx = x.build_goldfish_context(*args)
    card = next(c for c in ("Llanowar Elves", "Sol Ring") if c in ctx["profiles"] and c in decklist)
    board, pool = [], P(turn=3)
    x.resolve_cast_effects(card, ctx["profiles"][card], 1, P(turn=1), [], [], board, [], ctx["profiles"], args[4])
    pool = x.refresh_pool(pool, board, ctx["profiles"], 3)
    first, had = pool.added, len(pool.sources)
    pool = pool.without(lambda atom: False)
    board[0]["combat"] += 1
    pool = x.refresh_pool(pool, board, ctx["profiles"], 3)
    print("control:", card, "mana", had, "added", first, "then", pool.added, "events", dict(returned))
    sys.exit()

section = x.compute_goldfish_section(*args)
text = json.loads(json.dumps(section))
same = {k: text[i] == committed.get(k) for i, k in enumerate(("goldfish", "comboAssembly"))}


def spread(values):
    v = sorted(values)
    at = lambda q: v[min(len(v) - 1, int(q * len(v)))]
    return {"n": len(v), "mean": round(statistics.fmean(v), 3), "median": at(.5), "p95": at(.95), "max": v[-1]} if v else None


out = {"deck": a.deck, "mode": a.mode, "games": len(games), "seed": hex(x.GOLDFISH_SEED), "chunks": x.GOLDFISH_CHUNKS,
       "python": sys.version.split()[0], "digest": digest.hexdigest(), "equal_to_committed": same,
       "load_before": load0, "load_after": os.getloadavg(), "wall_s": round(time.time() - wall0, 1),
       "cpu_s": round((cpu() - cpu0) / 1e9, 1), "timers_s": {k: round(v / 1e9, 3) for k, v in timers.items()},
       "totals": dict(sorted(n.items())),
       "games_with_search": sum(1 for g in games if g.get("search_rule", 0) + g.get("search_bottom", 0)),
       "games_bottomed": sum(1 for g in games if g.get("bottomed"))}
for label, chosen in (("all", searches), ("with_source", [s for s in searches if s["sources"]]),
                      ("rule_with_source", [s for s in searches if s["sources"] and s["by"] == "rule"]),
                      ("bottom_with_source", [s for s in searches if s["sources"] and s["by"] == "bottom"])):
    keys = ("sources", "us") if a.mode == "plain" else (
        "sources", "found", "states", "peak", "turns", "frontier", "begun", "finds", "orders", "unpaid", "questions", "tries")
    out["search_" + label] = {k: spread([s[k] for s in chosen]) for k in keys}
if a.mode != "plain":
    g = lambda k: [each.get(k, 0) for each in games]
    out["per_game"] = {k: spread(g(k)) for k in ("match", "port", "can", "pay", "allocate", "any", "mull_match", "mull_port",
                                                 "mull_can", "mull_pay")}
    out["games_port_more_than_python"] = sum(p > m for p, m in zip(g("port"), g("match")))
    after = [(p - mp, m - mm) for p, mp, m, mm in zip(g("port"), g("mull_port"), g("match"), g("mull_match"))]
    out["after_mulligan"] = {"port": sum(p for p, _ in after), "python": sum(m for _, m in after),
                             "games_port_more": sum(p > m for p, m in after)}
    out["returned"] = [[*k, v] for k, v in returned.items()]
    out["left_unspent_cards"] = left_names.most_common(12)
    (HERE / f"{a.deck}_{a.mode}_searches.json").write_text(json.dumps(Counter(json.dumps({k: v for k, v in s.items() if k != "us"}) for s in searches).most_common()))
(HERE / f"{a.deck}_{a.mode}{'' if a.games == 10000 else '_' + str(a.games)}.json").write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
