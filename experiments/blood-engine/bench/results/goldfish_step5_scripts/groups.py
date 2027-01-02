"""groups.py FOLDER: the call graphs that profile.sh left in FOLDER (plain and lto), by group of functions. A sample
belongs to the group of the innermost of the port's functions that it is inside, so the groups add up to 100% (shares.py
takes the outermost of the places it names: there the search for a payment holds what is under a line's pricing too).
Medians over the runs (least to most). Then, counted across the groups: sorting; memory (the runtime's buffers copied,
grown and freed, counts of references, the system's allocator and memmove). Then the 15 functions of the port with the
most samples in themselves and in the library's functions they call, and what of that is the library's. With --lto
thin a function that was put into its caller is not told apart, so the groups are to be read off plain. `Pool`'s
and `Library`'s functions are each filed by name, and a function of the port in no group stops the script (exit 1,
after the tables), so that a new one is not filed by the name of its type; a new function of `Game`, `Board`, `Search` or another type
that has a pattern of its own is still taken by that pattern."""
import collections, gzip, re, statistics, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "stage1_profile_2026-12-29/scripts"))
from tree import load

# The first that matches the whole name; ours alone, "goldfish_goldfish." taken off.
GROUPS = [
    ("the search for a payment",
     r"Pool\.(is_payable|allocate|match_pips|take|pay_each_pip|pays_pips)|Search\.(?!new$).*|put_in_order|augment|"
     r"is_paying"),
    ("payments round the search", r"Pool\.(pay|keeps|pays_any|find_keeping|spend|rank|can_cast|list_payments|"
     r"sort_kinds|kind_of|preference|is_from_a_used_source)|Payments\..*|Alike\..*|"
     r"Game\.(pay|pay_for|can_cast|is_payable|pay_with_tap)"),
    ("lines and assembly", r"combo_costs|assembly_costs|Zones\..*|Lacking\..*|ComboLine\..*|whereabouts|fixed_cost|"
     r"set_of|Game\.(price_.*|combo_is_open)"),
    ("holds", r"Game\.(find_holds|join|pays_one|engine_hold_cost|hold_for_engine)|Holds\..*"),
    ("hatches", r"Game\.(hatch.*|activate|kill_eggs|untapped_outlet|taps_outlet|run_hatches|engine_state|"
     r"commander_there|has_static_haste|gives_haste|on_entered|commander_entered|lay_landfall_eggs|"
     r"egg_multiplier|paid_combat)|Eggs\..*|HatchEngine\..*|paid_combat"),
    ("combat", r"Game\.(attack|held_home|damage_of|keep_home|loses_hold|holds_kept)|CombatModifiers\..*|spent_by"),
    ("casts", r"Game\.(cast_one|gather_candidates|copies_of|resolve|see_enter|trigger_times)|cast_cost|reduction|"
     r"tap_ways|tappers_out|covers_of|is_within|cover_order|way_of|cast_order|plain_cast_order|CastOrder\..*"),
    ("the board read for mana", r"Pool\.(begin|refresh|read_as_it_stands|without|add)|Source\..*|spend_order|"
     r"Game\.refresh|Mana\..*"),
    ("lands: played, searched, scored",
     r"Game\.(play_land|land_play_score|crack|found_enters_tapped|take_land|best_land)|"
     r"land_score|LandScore\..*|Board\.(enters_tapped|land_colours|put_land|looks_for)"),
    ("set-up: shuffle, hands, a chunk's state", r"Dealer\..*|Library\.(new|begin)|Game\.(new|mulligan|should_mulligan|card_to_bottom)|"
     r"(Pool|Search|Payments|Board|Trace|Records)\.new"),
    ("the answer written", r"Records\.write.*|Turn\.write"),
    ("the request read, the tables made", r"wire\..*|Tables\..*|.*\.read"),
    ("the rest of a game", r"Game\..*|Board\..*|Trace\..*|Searches\..*|Records\..*|Colours\..*|Cost\..*|Card.*|Permanent\..*|total|"
     r".*\.trace\..*|play|Library\.(draw|take|dig|put_under|leaves|cards|held)"),
]
SORTS = re.compile(r"std\.(slice\.sort|sort_|merge_|insertion_sort)")
MEMORY = re.compile(r"std\.rt\.(buf_|cache_|alloc|free)|__blood_(retain|drop)|.*(malloc|realloc|calloc)|_?free|"
                    r"_xzm|xzm_|_platform_mem|_memmove|_memcpy|std\.bytes\.Bytes\.grow|std\.push_byte_slow|"
                    r"_madvise|_bzero")
unplaced = set()
OUTSIDE = "outside: start, stdin, stdout, exit"


def ours(name: str) -> str | None:
    found = re.sub(r"^goldfish_goldfish\.|^goldfish\.", "", name)
    return found if found != name and found != "main" else None


def group(frames: list) -> str:
    for frame in reversed(frames):
        if name := ours(frame[0]):
            found = next((title for title, of in GROUPS if re.fullmatch(of, name)), f"NOT PLACED: {name}")
            if found.startswith("NOT PLACED"):
                unplaced.add(name)
            return found
    if any(frame[0].startswith("std.json.Writer") for frame in frames):
        return "the answer written"
    if any(re.match(r"std\.(json|validate)", frame[0]) for frame in frames):
        return "the request read, the tables made"
    return OUTSIDE


def across(frames: list) -> list[str]:
    names = [frame[0] for frame in frames]
    return [title for title, of in (("sorting", SORTS), ("memory", MEMORY)) if any(map(of.match, names))]


def read(path: Path) -> list:
    with tempfile.NamedTemporaryFile("wb") as file:
        file.write(gzip.decompress(path.read_bytes()) + b"\n\n")
        file.flush()
        return load(file.name)


def table(runs: list, of, most: int = 30) -> list[tuple]:
    counted = []
    for run in runs:
        count = collections.Counter()
        for number, frames in run:
            for key in of(frames):
                count[key] += number
        counted.append((count, sum(number for number, _ in run)))
    keys = set().union(*(count for count, _ in counted))
    rows = {key: [100 * count[key] / total for count, total in counted] for key in keys}
    return sorted(((key, statistics.median(row), min(row), max(row)) for key, row in rows.items()),
                  key=lambda row: -row[1])[:most]


for build in ("plain", "lto"):
    runs = [read(path) for path in sorted((Path(sys.argv[1]) / build).glob("*_run*.txt.gz"))]
    print(f"== {build}: {len(runs)} runs, {sum(number for run in runs for number, _ in run)} samples")
    print("GROUPS, by the innermost function of the port")
    for key, middle, least, most in table(runs, lambda frames: [group(frames)]):
        print(f"  {middle:5.1f}% ({least:.1f} to {most:.1f})  {key}")
    print("ACROSS THE GROUPS")
    for key, middle, least, most in table(runs, across):
        print(f"  {middle:5.1f}% ({least:.1f} to {most:.1f})  {key}")
    for title in ("sorting", "memory"):
        print(f"{title.upper()}, by the group it is in")
        for key, middle, least, most in table(runs, lambda frames: [group(frames)] * (title in across(frames)), 6):
            print(f"  {middle:5.1f}% ({least:.1f} to {most:.1f})  {key}")

    def innermost(frames: list) -> str:
        return next((name for frame in reversed(frames) if (name := ours(frame[0]))), "none of the port's")
    inside = {key: middle for key, middle, *_ in table(
        runs, lambda frames: [innermost(frames)] * (ours(frames[-1][0]) is None), 200)}
    print("FUNCTIONS OF THE PORT, with the library's under them; what of it is the library's")
    for key, middle, least, most in table(runs, lambda frames: [innermost(frames)], 15):
        print(f"  {middle:5.1f}% ({least:.1f} to {most:.1f}), {inside.get(key, 0):.1f}%  {key}")
if unplaced:
    sys.exit(f"in no group: {', '.join(sorted(unplaced))}")
