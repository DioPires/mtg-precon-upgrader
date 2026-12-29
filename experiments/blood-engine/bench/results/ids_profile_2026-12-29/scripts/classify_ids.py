"""classify_ids.py SAMPLE_DIR[,SAMPLE_DIR...] ENGINE_DIR: stage 1's causes and phases (classify2.py, whose functions
these are) for the engine with cards by number. What that script calls a name lookup is split by what is read: a text
compared or hashed; a list of ids searched; a table read by id. ENGINE_DIR is engine-1b/ as it was built."""
import collections, pathlib, statistics, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "stage1_profile_2026-12-29" / "scripts"))
import classify2
TEXT = ("std.str_eq", "std.hash_bytes", "_platform_memcmp", "DYLD-STUB$$memcmp")
MAKING = ("ManaEngine.tables_of", "Tables.new", "Names.")
def cause(fr):
    names = [f[0] for f in fr]
    if any(name.startswith(MAKING) for name in names): return "ids and tables made (and the checks beside them)"
    found = classify2.cause(fr)
    if found == "name lookup": return "names compared or hashed" if names[-1].startswith(TEXT) else "a list of ids searched"
    if found == "name lookup, inlined": return "a table read by id, inlined"
    return found
# The rows of results.md. On stage 1's samples and sources the first three are its "name lookup": there every list and
# table is one of names.
GROUPS = {"lookup: names, or lists and tables by id": ("names compared or hashed", "a list of ids searched", "a table read by id, inlined"),
          "allocate, free, drop": ("allocate, free, drop",), "copies": ("copies", "copies, inlined"), "payment": ("payment",),
          "record keeping": ("record keeping",), "shuffle": ("shuffle",), "JSON written": ("JSON written",),
          "JSON read, start, stdout, exit": ("JSON read, start, stdout, exit",)}
def phase(fr):
    return cause(fr) if cause(fr).startswith("ids and tables made") else classify2.phase(fr)
if __name__ == "__main__":
    decks = ("anvil-chorus", "zada-hedron-grinder", "broodfire-hatchery")
    print("GROUPS of causes: median over runs of the share of a run's samples (least to most)")
    for group, causes in GROUPS.items():
        row = []
        for deck in decks:
            shares = []
            for path in classify2.files(deck):
                samples = classify2.load(path)
                if samples:
                    shares.append(sum(n for n, fr in samples if cause(fr) in causes) / sum(n for n, _ in samples))
            row.append(f"{statistics.median(shares):6.1%} ({min(shares):5.1%} to {max(shares):5.1%})")
        print(f"  {group:42}" + "  ".join(row))
    for title, of in (("CAUSE", cause), ("PHASE", phase)):
        table, sizes = collections.defaultdict(dict), {}
        for deck in decks:
            runs = []
            for path in classify2.files(deck):
                one = collections.Counter()
                for n, fr in classify2.load(path): one[of(fr)] += n
                if one: runs.append(one)
            pooled = sum(runs, collections.Counter())
            sizes[deck] = (len(runs), sum(pooled.values()))
            for k in pooled:
                table[k][deck] = (statistics.median(o[k] / sum(o.values()) for o in runs), pooled[k] / sizes[deck][1])
        print(f"\n{title}: median over runs of the share of a run's samples (share of all samples pooled); runs that hold samples and samples: "
              + ", ".join(f"{deck} {runs} and {n}" for deck, (runs, n) in sizes.items()))
        for k, row in sorted(table.items(), key=lambda kv: -sum(v[0] for v in kv[1].values())):
            print(f"  {k:66}" + "".join(f"{row.get(d, (0, 0))[0]:8.1%} ({row.get(d, (0, 0))[1]:5.1%})" for d in decks))
