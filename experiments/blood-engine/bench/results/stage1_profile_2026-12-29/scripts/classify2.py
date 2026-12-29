"""classify.py SAMPLE_DIR ENGINE_DIR: every sample of a deck's runs put under one cause by the function it stood in
(the leaf), and under one phase of the game by the engine call it was inside."""
import collections, pathlib, re, statistics, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from tree import load
DIRS, ENG = [pathlib.Path(d) for d in sys.argv[1].split(",")], pathlib.Path(sys.argv[2])
def files(deck): return sorted(p for d in DIRS for p in d.glob(f"{deck}_run*.txt"))
SRC = {p.name: p.read_text().splitlines() for p in ENG.glob("*.blood")}
def src(loc):
    name, _, line = loc.partition(":")
    return SRC[name][int(line) - 1] if name in SRC and int(line or 0) else ""
STR_LOOKUP = ("std.str_eq", "std.hash_bytes", "std.seek", "_platform_memcmp", "DYLD-STUB$$memcmp", "std.Vec.contains",
              "std.Vec.index_of", "std.Set.contains", "std.map_probe", "std.Map.put", "std.Map.values_view", "std.Map.keys_view",
              "std.Set.insert", "std.map_", "std.Map.", "std.reindex", "std.buf.view_of", "std.Set.")
ALLOC = ("std.rt.buf_grow", "std.rt.buf_free", "std.rt.buf_regrow", "std.rt.buf_resize", "std.rt.cache", "std.rt.str_free",
         "__blood_drop", "_tlv_get_addr", "std.buf.reserve", "xzm_", "_xzm", "malloc", "_malloc", "free", "_free", "realloc", "std.rt.slab", "std.rt.")
COPY = ("__blood_retain", "std.rt.buf_copy", "std.rt.str_clone", "_platform_memmove", "__blood_rehome", "DYLD-STUB$$mem", "_platform_memset", "std.Vec.append")
U64KEYS = re.compile(r"seek_67ec|index_of_fddd|ensure_default|seek_slow_ed62|map_probe_hashed_a014")
RECORD = ("add", "count", "std.Map.ensure_default", "std.put_u64")
INLINE = re.compile(r"\.contains\(|\bat\(|\.spell\(|get_view\(|index_of\(|printed_cost\(|table\.|\.land\(")
def cause(fr):
    names = [f[0] for f in fr]; leaf, raw, loc = fr[-1]
    if "ManaEngine.run_simulation" not in names: 
        if "answer" in names and any(x.startswith(("Record.write", "std.json", "write_")) for x in names): return "JSON written"
        return "JSON read, start, stdout, exit"
    if "Dealer.deal" in names:
        i = names.index("Dealer.deal")
        if "shuffle" in src(fr[i][2]) or any("rand" in f[2] for f in fr[i:]) : return "shuffle"
    if any(n in ("add", "count") or n.startswith("std.Map.ensure_default") for n in names): return "record keeping"
    if leaf.startswith(COPY): return "copies"
    if leaf.startswith(STR_LOOKUP): return "payment" if "index_of_fddd" in raw else "u64-keyed sets (tapped, records)" if U64KEYS.search(raw) else "name lookup"
    if leaf.startswith(ALLOC): return "allocate, free, drop"
    if "pay" in names or leaf.startswith(("priv._own.see", "Cost.total", "bit", "generic_order", "symbol_order", "Cost.less")): return "payment"
    if leaf.startswith("std.") and "sort" in "".join(names[-6:]): return "sorts (mulligan, creatures)"
    line = src(loc)
    if raw.startswith("blood$mana") and (leaf == "at" or INLINE.search(line)) and "tapped" not in line and "sick" not in line: return "name lookup, inlined"
    if leaf == "ManaEngine.run_simulation": return "record keeping"
    if raw.startswith("blood$mana") and re.search(r"clone\(\)|to_owned\(\)|append_copy|\.push\(", line): return "copies, inlined"
    return "rest: game logic and the other inlined code"
PHASES = {"ManaEngine.deal": "deal (shuffle, mulligan)", "castable": "castable (spells payable?)", "Game.best_land": "best_land",
          "Game.cast_mana_card": "cast_mana_card (rocks, searches, creatures)", "Game.mana_creatures": "mana_creatures", "Game.pool": "pool",
          "Game.point": "point", "Game.play_land": "play_land", "Game.commander_cost": "point"}
def phase(fr):
    names = [f[0] for f in fr]
    if "ManaEngine.run_simulation" not in names: return cause(fr)
    for n in names:
        if n in PHASES: return PHASES[n]
    if "Game.play_turn" in names: return "play_turn, rest"
    return "run_simulation, rest (records, commander, new and dropped games)"
if __name__ == "__main__":
    total = {}
    for title, of in (("CAUSE", cause), ("PHASE", phase)):
        table = collections.defaultdict(dict)
        for deck in ("anvil-chorus", "zada-hedron-grinder", "broodfire-hatchery"):
            c, per = collections.Counter(), []
            for p in files(deck):
                one = collections.Counter()
                for n, fr in load(p): one[of(fr)] += n
                if one: c += one; per.append(one)
            t = total[deck] = sum(c.values())
            for k in c:
                shares = [o[k] / sum(o.values()) for o in per]
                table[k][deck] = (statistics.median(shares), c[k] / t)
        print(f"\n{title}: median over runs of the share of a run's samples (share of all samples pooled); samples: " + ", ".join(f"{d} {n}" for d, n in total.items()))
        for k, row in sorted(table.items(), key=lambda kv: -sum(v[0] for v in kv[1].values())):
            print(f"  {k:66}" + "".join(f"{row.get(d,(0,0))[0]:8.1%} ({row.get(d,(0,0))[1]:5.1%})" for d in total))
    if "--rest" in sys.argv:
        for want in ("rest: game logic and the other inlined code", "name lookup, inlined", "record keeping", "JSON written","allocate, free, drop"):
            c = collections.Counter()
            for p in files("*"):
                for n, fr in load(p):
                    if cause(fr) == want: c[(fr[-1][0][:40], fr[-1][2], src(fr[-1][2]).strip()[:90])] += n
            print("\n" + want); [print("  ", n, *k) for k, n in c.most_common(22)]
