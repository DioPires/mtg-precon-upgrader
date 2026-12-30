"""ablations.py ANVIL_REQUEST ZADA_REQUEST [NAME ...]: what one place of the source at a time costs, in instructions
of the whole process (`/usr/bin/time -l`), which the machine's load does not move: the median of three runs of 100,000
games. Each is the listed binary but for that place, built in a new temporary folder of its own.
With names, the binary as it stands and the variants whose names hold one of them."""
import hashlib, os, re, shutil, statistics, subprocess, sys, tempfile
from pathlib import Path
anvil, zada = map(Path, sys.argv[1:3])
SOURCE = Path("experiments/blood-engine/goldfish")


def whole(file: str, start: str) -> str:
    """The function that starts so, as it stands."""
    text = (SOURCE / f"{file}.blood").read_text()
    begin = text.index(start)
    return text[begin:text.index("\n}\n", begin) + 3]


VARIANTS = {
    "as it stands": [],
    "Vec.contains in place of the loop over the paying sources": [
        ("pool", "is_paying(search.paying, pool.mana[place].source)",
         "search.paying.contains(pool.mana[place].source)")],
    "the zones of a combo line made for an assembly line too": [
        ("lines", "if permanent.kind is .Land || !for_combo { continue }", "if permanent.kind is .Land { continue }")],
    "pay_each_pip left to the compiler to inline": [
        ("pool", "@inline(always)\npriv fn Pool.pay_each_pip", "priv fn Pool.pay_each_pip")],
    "those three": [],
    "without the pass for mana as a spell is cast": [
        ("game", "        for permanent in game.board.permanents {\n            for colours in tables.cards.at("
         "permanent.card).on_cast { game.pool.add(colours) }\n        }\n", "")],
    "without the question who stays home": [("game", "    game.keep_home(tables)\n", "")],
    "the library made a set only where the hand has a tutor for the first open slot": [
        ("lines", "let there = set_of(library)", "let there = if line.slots[lacking.open[0]].fetches.any({ fetch => "
         "zones.hand.contains(fetch.tutor) }) { set_of(library) } else { goldfish.ids.CardSet.new() }")],
    # The three functions as zada-2 had them.
    "add_supplies as in zada-2": [("lines", whole("lines", "priv fn ComboLine.add_supplies("), """\
priv fn ComboLine.add_supplies(
    line: ComboLine,
    tables: Tables,
    zones: Zones,
    library: Vec<goldfish.ids.CardId>,
    mut lacking: Lacking,
) -> bool {
    for piece in line.pieces {
        if zones.out_as_spell.contains(piece.card) || zones.hand.contains(piece.card) { continue }
        let in_library = library.contains(piece.card)
        let in_graveyard = !in_library && !zones.out.contains(piece.card) && piece.card != tables.commander
        for supply in piece.supplies {
            let reaches = match supply.role {
                .Tutor => in_library,
                .Recursion => in_graveyard,
            }
            if reaches && zones.hand.contains(supply.card) {
                lacking.ways.push(Way { cost: supply.cost, card: .Some(supply.card) })
            }
        }
        if !lacking.close() { return false }
    }
    true
}
""")],
    "assembly_costs as in zada-2": [("lines", whole("lines", "pub fn assembly_costs("), """\
pub fn assembly_costs(
    line: AssemblyLine,
    zones: Zones,
    library: Vec<goldfish.ids.CardId>,
    mut lacking: Lacking,
    mut costs: Vec<Cost>,
) {
    lacking.clear()
    let in_library: Option<goldfish.ids.CardSet> = .None
    for slot in line.slots {
        if slot.members.any({ card => zones.hand.contains(card) || zones.out.contains(card) }) { continue }
        let there = in_library ?? set_of(library)
        in_library = .Some(there)
        for fetch in slot.fetches {
            if zones.hand.contains(fetch.tutor) && there.contains(fetch.member) {
                lacking.ways.push(Way { cost: fetch.cost, card: .Some(fetch.tutor) })
            }
        }
        if !lacking.close() { return }
    }
    lacking.cheapest(Cost.nothing(), mut costs)
}
""")],
    "copies_of as in zada-2": [
        ("game", "|| !copying.is_spell { return 0 }", "|| !copying.is_copied { return 0 }"),
        ("game", " + game.tokens, 1) - 1).black_box()", " + game.tokens, 1) - 1)")],
    "all three as in zada-2": [],
}
VARIANTS["those three"] = [edit for edits in list(VARIANTS.values())[1:4] for edit in edits]
VARIANTS["all three as in zada-2"] = [edit for edits in list(VARIANTS.values())[-4:-1] for edit in edits]


def build(work: Path, edits) -> Path:
    folder = work / "source"
    shutil.copytree(SOURCE, folder, ignore=shutil.ignore_patterns("build"))
    for file, old, new in edits:
        path = folder / f"{file}.blood"
        text = path.read_text()
        assert text.count(old) == 1, (file, old)
        path.write_text(text.replace(old, new))
    env = {**os.environ, "BLOOD_CACHE_DIR": str(Path.home() / ".blood/cache"), "BLOOD_TOOLCHAIN_AUTO": "0"}
    subprocess.run([str(Path.home() / ".blood/bin/blood"), "build", "--lto", "thin", "-o", str(work / "variant")],
                   cwd=folder, env=env, check=True, capture_output=True)
    return work / "variant"


def measured(binary: Path, request: Path) -> tuple[float, str]:
    counts, answers = [], set()
    for _ in range(3):
        with request.open("rb") as stdin:
            done = subprocess.run(["/usr/bin/time", "-l", str(binary)], stdin=stdin, capture_output=True, check=True)
        counts.append(int(re.search(rb"(\d+)\s+instructions retired", done.stderr)[1]))
        answers.add(hashlib.sha1(done.stdout).hexdigest())
    [answer] = answers
    return statistics.median(counts), answer


before = measured(SOURCE / "build/anvil-2/goldfish", anvil)
print(f"anvil-2: anvil-chorus {before[0] / 1e9:.3f} G")
listed = None
for name, edits in VARIANTS.items():
    if sys.argv[3:] and edits and not any(word in name for word in sys.argv[3:]):
        continue
    with tempfile.TemporaryDirectory() as work:
        binary = build(Path(work), edits)
        found = [measured(binary, request) for request in (anvil, zada)]
    listed = listed or found
    assert found[0][1] == before[1]
    changed = " (another answer: the games change)" if found[1][1] != listed[1][1] else ""
    shares = [(now[0] / then[0] - 1) * 100 for now, then in zip(found, listed)]
    print(f"{name}: anvil-chorus {found[0][0] / 1e9:.3f} G, {(found[0][0] / before[0] - 1) * 100:+.2f}% over anvil-2, "
          f"{shares[0]:+.2f}% over the listed; zada-hedron-grinder {found[1][0] / 1e9:.3f} G, {shares[1]:+.2f}%"
          f"{changed}", flush=True)
