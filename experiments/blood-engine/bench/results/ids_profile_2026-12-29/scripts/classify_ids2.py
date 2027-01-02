"""classify_ids2.py SAMPLE_DIR[,SAMPLE_DIR...] ENGINE_DIR: each sample of an engine's runs put under one cause and one
phase. It takes the place of classify_ids.py, whose mistakes shares.txt names. ENGINE_DIR holds the sources as they were
built: engine-1b/ for `ids`, engine/ for stage 1.

The causes are stage 1's (classify2.py, whose functions these are) but for the lookups, which are told apart by what the
source does. A sample that stood in a library function is told by that function, one in an engine function by its source
line; a line that reads a table and does something else besides counts as the read. This is their one definition:"""
import collections, pathlib, re, statistics, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "stage1_profile_2026-12-29" / "scripts"))
import classify2
NAME, LIST, TABLE = "a name looked up", "a list of cards searched", "a table read"
MADE = "ids and tables made"
LOOKUPS = {
    NAME: "a text compared or hashed, or a map or set with texts for keys searched. For `ids`: a record's figure by its key",
    LIST: "`contains`, `index_of` or `remove` of a card on a zone. Not told apart in stage 1's samples",
    TABLE: "a card's row in a table or a cost memo. For stage 1: every lookup that is inlined, its searches of lists too",
    MADE: "the type lines checked, the ids and the tables made and the decklist numbered, before a run's first game",
}
SETS = "u64-keyed sets (tapped, records)"      # classify2.py's
# Library functions. What classify2.py takes for a name lookup is one in stage 1, whatever the function (but for a few
# samples of the sets of places in play, as below, which it leaves there). In `ids` a Vec searched holds cards, and of the
# maps and sets those that a game touches hold places in play; the ones that hold names are read by the run itself.
VEC = ("std.Vec.contains", "std.Vec.index_of", "std.buf.view_of")
TEXT = ("std.str_eq", "std.hash_bytes", "_platform_memcmp", "DYLD-STUB$$memcmp")
OF_NAMES = ("ManaEngine.run_simulation", "ManaEngine.is_land")
MAKING = ("ManaEngine.tables_of", "Tables.new", "ids.Names.")
# Source lines of engine-1b/.
ROW = re.compile(r"\b(tables\.\w+|types|table\.rows|cards\.(printed|spells))\.(at|row|at_view)\(|\bcards\.(spell|printed_cost)\(")
SEARCH = re.compile(r"\b(hand|library|found|payoffs|cards)\.(contains|index_of)\(")
def cause(fr):
    if any(frame[0].startswith(MAKING) for frame in fr): return MADE
    found, (leaf, raw, loc) = classify2.cause(fr), fr[-1]
    if "tables.blood" not in classify2.SRC: return {"name lookup": NAME, "name lookup, inlined": TABLE}.get(found, found)
    if found == "name lookup":
        if leaf.startswith(VEC): return LIST
        caller = next(frame[0] for frame in reversed(fr) if frame[1].startswith("blood$mana"))
        return NAME if leaf.startswith(TEXT) or caller in OF_NAMES else SETS
    if raw.startswith("blood$mana") and found.startswith(("name lookup", "rest", "copies, inlined", "record")):
        line = classify2.src(loc)
        if ROW.search(line): return TABLE
        if SEARCH.search(line): return LIST
        if found.startswith("name lookup"): return "rest: game logic and the other inlined code"
    return found
# The rows of results.md. The first is stage 1's "name lookup".
GROUPS = {"lookup: the three below": (NAME, LIST, TABLE), "  " + NAME: (NAME,), "  " + LIST: (LIST,), "  " + TABLE: (TABLE,), MADE: (MADE,),
          "allocate, free, drop": ("allocate, free, drop",), "copies": ("copies", "copies, inlined"), "payment": ("payment",),
          "record keeping": ("record keeping",), "shuffle": ("shuffle",), "JSON written": ("JSON written",),
          "JSON read, start, stdout, exit": ("JSON read, start, stdout, exit",)}
def phase(fr):
    return MADE if cause(fr) == MADE else classify2.phase(fr)
if __name__ == "__main__":
    decks = ("anvil-chorus", "zada-hedron-grinder", "broodfire-hatchery")
    print("What the lookups are:"); [print(f"  {name}: {what}") for name, what in LOOKUPS.items()]
    runs = {deck: [samples for path in classify2.files(deck) if (samples := classify2.load(path))] for deck in decks}
    print("\nRuns that hold samples, and samples: "
          + ", ".join(f"{deck} {len(runs[deck])} and {sum(n for run in runs[deck] for n, _ in run)}" for deck in decks))
    def shares(deck, of):
        """A counter of shares for each run, and one for all samples pooled."""
        counters = []
        for run in runs[deck]:
            one = collections.Counter()
            for n, fr in run: one[of(fr)] += n
            counters.append(one)
        pooled = sum(counters, collections.Counter())
        return [{k: n / one.total() for k, n in one.items()} for one in counters], {k: n / pooled.total() for k, n in pooled.items()}
    causes, phases = {deck: shares(deck, cause) for deck in decks}, {deck: shares(deck, phase) for deck in decks}
    print("\nGROUPS of causes: median over runs of the share of a run's samples (least to most)")
    for group, of in GROUPS.items():
        row = []
        for deck in decks:
            each = [sum(run.get(k, 0) for k in of) for run in causes[deck][0]]
            row.append(f"{statistics.median(each):6.1%} ({min(each):5.1%} to {max(each):5.1%})")
        print(f"  {group:32}" + "  ".join(row))
    for title, table in (("CAUSE", causes), ("PHASE", phases)):
        print(f"\n{title}: median over runs of the share of a run's samples (share of all samples pooled)")
        rows = {k: [(statistics.median(run.get(k, 0) for run in table[deck][0]), table[deck][1].get(k, 0)) for deck in decks]
                for deck in decks for k in table[deck][1]}
        for k, row in sorted(rows.items(), key=lambda kv: -sum(median for median, _ in kv[1])):
            print(f"  {k:66}" + "".join(f"{median:8.1%} ({pooled:5.1%})" for median, pooled in row))
