"""searches.py DECK GAMES: whether the port asks as often as Python where no counter of the trace looks, game by game:
- zones: the zones looked for of pieces that a combo line lacks (`card_zone`);
- slots: the slots of an assembly line asked whether they are open (exporter 7687);
- creatures: the counts of creatures as a spell is cast (`count_creature_permanents`).
The binary is built in a new folder of its own from the source as it stands, with three of the trace's counters put to
those instead, and then once for each edit of WITHOUT, which stops early where the source once did: that has to show;
and of UNSEEN, the edits of edits.py by number that no game shows though the work is another: whether a count here does.
GAMES games off the export's 16 seeds.
For the source of `zada-3`. Since step 3 the trace has a counter for each of the three, which every parity run holds to
Python's, and goldfish_step3_scripts/counted.py makes the edits."""
import os, shutil, subprocess, sys, tempfile
from pathlib import Path
from unittest.mock import patch
B = "experiments/blood-engine/"; sys.path[:0] = [B + "adapter", B + "bench"]
import goldfish_reach, goldfish_reference as r, goldfish_run, goldfish_tables, goldfish_trace, goldfish_wire
COUNTED = [
    ("game", "game.trace.combo_checks += 1", ""),
    ("game", "combo_costs(tables, zones, game.library, mut game.lacking, mut game.costs)",
     "combo_costs(tables, zones, game.library, mut game.lacking, mut game.costs)\n"
     "    game.trace.combo_checks += std.mem.take(mut game.lacking.asked)"),
    ("game", "game.trace.assembly_checks += 1", ""),
    ("game", "assembly_costs(tables.lines[line], zones, game.library, mut game.lacking, mut game.costs)",
     "assembly_costs(tables.lines[line], zones, game.library, mut game.lacking, mut game.costs)\n"
     "    game.trace.assembly_checks += std.mem.take(mut game.lacking.asked)"),
    ("pool", "    trace.refreshed += 1\n", ""),
    ("game", "priv fn Game.copies_of(game: Game,", "priv fn Game.copies_of(mut game: Game,"),
    ("game", "    let others = (std.num.max(", "    game.trace.refreshed += 1\n    let others = (std.num.max("),
    ("lines", "    priv missing: Vec<(u64, Whereabouts)>",
     "    pub asked: u64\n    priv missing: Vec<(u64, Whereabouts)>"),
    ("lines", "Lacking { ways: [],", "Lacking { asked: 0, ways: [],"),
    ("lines", "        lacking.missing.push((place, ",
     "        lacking.asked += 1\n        lacking.missing.push((place, "),
    ("lines", "        if !line.slots[place].members.any(",
     "        lacking.asked += 1\n        if !line.slots[place].members.any("),
]
WITHOUT = {
    "zones": ("lines", "        lacking.missing.push((place, whereabouts(piece, tables, zones, library)))\n",
              "        lacking.missing.push((place, whereabouts(piece, tables, zones, library)))\n"
              "        if !line.pieces[place].supplies.any({ supply => zones.hand.contains(supply.card) }) "
              "{ break }\n"),
    "slots": ("lines", "            lacking.open.push(place)\n",
              "            lacking.open.push(place)\n            break\n"),
    "creatures": ("game", "|| !copying.is_spell { return 0 }", "|| !copying.is_copied { return 0 }"),
}
UNSEEN = {
    "edit 153": ("game", "if !game.commander_out || spell == tables.commander ||", "if spell == tables.commander ||"),
    "edit 155": ("game", "tables.commander || !copying.is_spell { return 0 }", "tables.commander { return 0 }"),
    "edit 167": ("game", "    if game.holds.is_empty() { return }\n    let all", "    let all"),
    "edit 194": ("lines", "    if from == lacking.ways.len() { return false }\n", ""),
    "edit 249": ("payments", "        room -= kind.len\n", ""),
}
WORK = {"zones": "combo_line_costs", "slots": "assembly_tutor_cost", "creatures": "refresh_pool"}


def built(folder: Path, edits) -> Path:
    shutil.copytree(B + "goldfish", folder, ignore=shutil.ignore_patterns("build"))
    for file, old, new in edits:
        path = folder / f"{file}.blood"
        text = path.read_text()
        assert text.count(old) == 1, (file, old, text.count(old))
        path.write_text(text.replace(old, new))
    env = {**os.environ, "BLOOD_CACHE_DIR": str(Path.home() / ".blood/cache"), "BLOOD_TOOLCHAIN_AUTO": "0"}
    done = subprocess.run([str(Path.home() / ".blood/bin/blood"), "build", "--lto", "thin", "-o", "variant"],
                          cwd=folder, env=env, capture_output=True, text=True)
    assert not done.returncode, done.stdout + done.stderr
    return folder / "variant"


def pythons(deck, chunks) -> list[dict]:
    """By game, how often Python makes each: card_zone's and count_creature_permanents' calls are counted from outside,
    the slots at the condition that asks them, in a copy of the exporter compiled in memory."""
    found, begin = [], goldfish_trace.Recorder.begin
    with goldfish_reach.counted() as sites:
        [slots] = [site for site in sites if site["function"] == "assembly_tutor_cost"
                   and site["text"] == 'not slot["isCommander"]' and site["line"] < 7690]
        counts = dict.fromkeys(("zones", "creatures"), 0)

        def counting(name, real):
            def call(*args, **kwargs):
                counts[name] += 1
                return real(*args, **kwargs)
            return call

        def new_game(recorder):
            found.append(counts | {"slots": sum(slots["outcomes"].values())})
            begin(recorder)
        with (patch.object(r.exporter, "card_zone", counting("zones", r.exporter.card_zone)),
              patch.object(r.exporter, "count_creature_permanents",
                           counting("creatures", r.exporter.count_creature_permanents)),
              patch.object(goldfish_trace.Recorder, "begin", new_game)):
            played = []
            for chunk in chunks:
                first = len(found)
                played.append(r.play(deck, chunk, "digest"))
                found.append(counts | {"slots": sum(slots["outcomes"].values())})
                chunk_games = found[first:]
                del found[first:]
                # The recorder begins once as it is made; the last entry is the chunk's end.
                marks = chunk_games[-chunk.games - 1:]
                found += [{name: after[name] - before[name] for name in after}
                          for before, after in zip(marks, marks[1:])]
    return found, played


if __name__ == "__main__":
    deck, chunks = r.load(sys.argv[1]), r.export_chunks(int(sys.argv[2]))
    python, played = pythons(deck, chunks)
    tables = goldfish_tables.tables_of(deck.decklist, deck.context, deck.threshold)
    request = goldfish_wire.request_of(tables, [orders for _, orders in played], "digest")
    print(f"{sys.argv[1]}, {len(python)} games; Python, a game:",
          {name: round(sum(game[name] for game in python) / len(python), 2) for name in WORK})
    wrong = False
    with tempfile.TemporaryDirectory() as work:
        for number, (name, edit) in enumerate({"as it stands": None, **WITHOUT, **UNSEEN}.items()):
            binary = built(Path(work) / str(number), COUNTED + ([edit] if edit else []))
            answer = goldfish_run.played(binary, request).answer
            games = [game for chunk in answer.chunks for game in chunk]
            assert len(games) == len(python)
            differ = {each: sum(getattr(game.work, WORK[each]) != count[each] for game, count in zip(games, python))
                      for each in WORK}
            ours = {each: round(sum(getattr(game.work, WORK[each]) for game in games) / len(games), 2) for each in WORK}
            print(f"stopping early at the {name}" if name in WITHOUT else name, ours, "games that differ:", differ,
                  flush=True)
            wrong |= edit is None and any(differ.values())
    sys.exit(wrong)
