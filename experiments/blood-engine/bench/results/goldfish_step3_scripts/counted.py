"""counted.py DECK CHUNKS GAMES: whether the counters of the searches show work that the port leaves out or adds and
that changes no figure. The binary is built from the source as it stands and once more for each edit of EDITS and of
KNOWN (edits.py), each in a new folder; each plays GAMES games off each of the export's first CHUNKS seeds, and what
differs from Python's games is printed by field. Exit code 1 if the source as it stands differs in anything. With
pytest, from the repository root."""
import collections, os, shutil, subprocess, sys, tempfile
from dataclasses import asdict
from pathlib import Path
B = "experiments/blood-engine/"; sys.path[:0] = [B + "adapter", B + "bench"]
sys.path.append(B + "bench/results/goldfish_step2_scripts")         # behind this folder, which has an edits.py too
import goldfish_reference as r, goldfish_run, goldfish_tables, goldfish_wire, outcome
from edits import KNOWN
EDITS = {
    "as it stands": None,
    # Work left out.
    "stops at a piece with no supply": (
        "lines", "        lacking.missing.push((place, whereabouts(piece, tables, zones, library)))\n    }\n"
        "    for index in 0..lacking.missing.len() {\n        let (place, there) = lacking.missing[index]\n",
        "        let there = whereabouts(piece, tables, zones, library)\n"),
    "stops at an open slot": ("lines", "            lacking.open.push(place)\n",
                              "            lacking.open.push(place)\n            break\n"),
    "counts no creatures for a spell that is not copied": (
        "game", "|| !copying.is_spell { return 0 }", "|| !copying.is_copied { return 0 }"),
    "asks for no hold where there is none": (
        "combat", "        game.trace.searches.holds_asked += 1        // asked, of no hold: no copy of the pool is "
        "needed\n", ""),
    # Work added.
    "counts creatures without the commander out (edit 153)": (
        "game", "if !game.commander_out || spell == tables.commander ||", "if spell == tables.commander ||"),
    "counts them for a permanent too (edit 155)": (
        "game", "tables.commander || !copying.is_spell { return 0 }", "tables.commander { return 0 }"),
    # What `zada-3` did (results-stage2.md, "What the counters found in the landed port").
    "zada-3: no pool is asked for a hold of no cost": (
        "pool", "    if found {\n        found = pool.keeps", "    let free = true\n    for hold in 0..holds.len() {\n"
        "        let costs = holds.at(hold)\n        if costs.is_empty() || costs[0].total != 0 { free = false }\n    }"
        "\n    if found && !free {\n        found = pool.keeps"),
    "zada-3: a search for the ways of a line that lacks nothing": (
        "lines", "    if lacking.ends.is_empty() {\n        costs.push(fixed)\n        return\n    }\n", ""),
    "looks on where too little mana is left (edit 249)": ("payments", "        room -= kind.len\n", ""),
    **KNOWN,
}


def built(folder: Path, edit) -> Path:
    shutil.copytree(B + "goldfish", folder, ignore=shutil.ignore_patterns("build"))
    if edit:
        file, old, new = edit
        path = folder / f"{file}.blood"
        text = path.read_text()
        if text.count(old) != 1:
            sys.exit(f"{file}: {text.count(old)} times: {old}")
        path.write_text(text.replace(old, new))
    env = {**os.environ, "BLOOD_CACHE_DIR": str(Path.home() / ".blood/cache"), "BLOOD_TOOLCHAIN_AUTO": "0"}
    done = subprocess.run([str(Path.home() / ".blood/bin/blood"), "build", "--lto", "thin", "-o", "variant"],
                          cwd=folder, env=env, capture_output=True, text=True)
    if done.returncode:
        sys.exit(outcome.masked(done.stdout + done.stderr))
    return folder / "variant"


def flat(record: dict, at: str = "") -> dict:
    found = {}
    for field, value in record.items():
        found |= flat(value, f"{at}{field}.") if isinstance(value, dict) else {at + field: value}
    return found


if __name__ == "__main__":
    deck, chunks, games = r.load(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
    python, orders = zip(*(r.play(deck, goldfish_wire.Seeded(seed=14599011 + chunk, games=games), "digest")
                           for chunk in range(chunks)))
    python = [flat(asdict(game)) for chunk in python for game in chunk]
    tables = goldfish_tables.tables_of(deck.decklist, deck.context, deck.threshold)
    request = goldfish_wire.request_of(tables, list(orders), "digest")
    print(f"{deck.deck_id}, {len(python)} games")
    wrong = False
    with tempfile.TemporaryDirectory() as work:
        for number, (name, edit) in enumerate(EDITS.items()):
            answer = goldfish_run.played(built(Path(work) / str(number), edit), request).answer
            found = [flat(asdict(game)) for chunk in answer.chunks for game in chunk]
            if len(found) != len(python):
                sys.exit(f"{len(found)} games")
            differ = collections.Counter(field for ours, theirs in zip(found, python) for field in theirs
                                         if ours[field] != theirs[field])
            by = {field: sum(ours[field] - theirs[field] for ours, theirs in zip(found, python)) for field in differ
                  if isinstance(python[0][field], int)}
            print(f"{name}: games that differ by field: {dict(differ)}; the binary's count less Python's, over all "
                  f"games: {by}", flush=True)
            wrong |= edit is None and bool(differ)
    sys.exit(wrong)
