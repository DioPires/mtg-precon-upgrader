"""ablations.py ANVIL_REQUEST ZADA_REQUEST [NAME ...]: what this step's places of the source cost the two decks that
need none of them, in instructions of the whole process (`/usr/bin/time -l`), which the machine's load does not move:
the median of three runs of 100,000 games, and the three. Each is the source as it stands but for the edits named, built
in a new temporary folder of its own, and gives the listed answer. With names, the source as it stands and the variants
whose names hold one of them. With pytest, from the repository root."""
import hashlib, os, re, shutil, statistics, subprocess, sys, tempfile
from pathlib import Path
sys.path.insert(0, "experiments/blood-engine/bench/results/goldfish_step2_scripts")
import outcome
SOURCE = Path("experiments/blood-engine/goldfish")
KEEPS = "    if holds.is_empty() { return true }     // the pool left is made once, in `Pool.spend`\n"
HOME = ("    if game.holds.is_empty() {\n        game.trace.searches.holds_asked += 1        // asked, of no hold: "
        "no copy of the pool is needed\n        return\n    }\n")
COUNTED = ("board", "casts", "combat", "game", "hatch", "lines", "payments", "pool")
VARIANTS = {
    "as it stands": [],
    "the pool that a payment leaves made for no holds too": [("pool", KEEPS, "")],
    "the pool copied to ask who stays home for no holds too": [("combat", HOME, "")],
    "a permanent's combat and the turn it attacks from left out of the board's key": [
        ("pool", "tapped << 63 | permanent.combat.to_u64() << 31 | permanent.attacks_from.to_u64()",
         "tapped << 63 | 1")],
    "costs gone through by six pips": [("mana", "pub const PIPS: u64 = 7", "pub const PIPS: u64 = 6")],
    "the cards out not listed for a combat": [
        ("combat", "        let out = game.board.cards()\n        for id in attackers {\n",
         "        let out = goldfish.ids.CardSet.new()\n        for id in attackers {\n")],
    "no ability's cost asked for": [("game", "let held = game.engine_hold_cost(tables)",
                                     "let held: Option<Cost> = .None")],
    "nothing asked as a permanent enters": [("game", "        game.on_entered(tables, spell)\n", "")],
    "without the new counters": [
        (file, re.compile(r"^ *((game\.)?trace\.searches\.\w+|looks|counts) \+= 1\b.*\n", re.M), "")
        for file in COUNTED],
}
VARIANTS["the last six together"] = [edit for edits in list(VARIANTS.values())[3:] for edit in edits]


def build(work: Path, edits) -> Path:
    folder = work / "source"
    shutil.copytree(SOURCE, folder, ignore=shutil.ignore_patterns("build"))
    for file, old, new in edits:
        path = folder / f"{file}.blood"
        text = path.read_text()
        count = len(old.findall(text)) if isinstance(old, re.Pattern) else text.count(old)
        if count != 1 and not isinstance(old, re.Pattern) or not count:
            raise SystemExit(f"{file}: {count} places of {old}")
        path.write_text(old.sub(new, text) if isinstance(old, re.Pattern) else text.replace(old, new))
    env = {**os.environ, "BLOOD_CACHE_DIR": str(Path.home() / ".blood/cache"), "BLOOD_TOOLCHAIN_AUTO": "0"}
    done = subprocess.run([str(Path.home() / ".blood/bin/blood"), "build", "--lto", "thin", "-o",
                           str(work / "variant")], cwd=folder, env=env, capture_output=True, text=True)
    if done.returncode:
        raise SystemExit(outcome.masked(done.stdout + done.stderr)[-3000:])
    return work / "variant"


def measured(binary: Path, request: Path) -> tuple[list[int], str]:
    """The instructions of three runs, and the answer of all three."""
    counts, answers = [], set()
    for _ in range(3):
        with request.open("rb") as stdin:
            done = subprocess.run(["/usr/bin/time", "-l", str(binary)], stdin=stdin, capture_output=True, check=True)
        counts.append(int(re.search(rb"(\d+)\s+instructions retired", done.stderr)[1]))
        answers.add(hashlib.sha1(done.stdout).hexdigest())
    if len(answers) != 1:
        raise SystemExit("two runs, two answers")
    return counts, answers.pop()


def said(counts: list[int]) -> str:
    return f"{statistics.median(counts) / 1e9:.3f} G ({', '.join(f'{count:,}' for count in counts)})"


if __name__ == "__main__":
    requests = list(map(Path, sys.argv[1:3]))
    landed = [measured(SOURCE / "build/zada-3/goldfish", request) for request in requests]
    print("zada-3:", *(said(counts) for counts, _ in landed))
    listed = None
    for name, edits in VARIANTS.items():
        if sys.argv[3:] and edits and not any(word in name for word in sys.argv[3:]):
            continue
        with tempfile.TemporaryDirectory() as work:
            binary = build(Path(work), edits)
            found = [measured(binary, request) for request in requests]
        listed = listed or found
        if [answer for _, answer in found] != [answer for _, answer in landed]:
            raise SystemExit(f"{name}: another answer")
        print(f"{name}:", "; ".join(
            f"{deck} {said(now)}, {(statistics.median(now) / statistics.median(then) - 1) * 100:+.2f}% over zada-3, "
            f"{(statistics.median(now) / statistics.median(as_is) - 1) * 100:+.2f}% over the source as it stands"
            for deck, (now, _), (then, _), (as_is, _) in zip(
                ("anvil-chorus", "zada-hedron-grinder"), found, landed, listed)),
              flush=True)
