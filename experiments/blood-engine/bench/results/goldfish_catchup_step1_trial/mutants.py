"""Makes a copy of the trial's source with one fault for each name below, and says how each builds and what its run says.
Argument: the folder of the trial."""
import os, re, shutil, subprocess, sys
from pathlib import Path
top = Path(sys.argv[1]).resolve()
source = top / "work/experiments/blood-engine/goldfish"
STEP = "            let cast = lines[index].play_turn(mut trial.player, tables, turn, play)?\n"
LAND = "    let before = game.dump()\n"
FAULTS = {
    "hand_not_lent": ("opening.blood", "    std.mem.swap(mut line.hand, mut player.hand)\n", ""),
    "library_not_lent": ("opening.blood", "    std.mem.swap(mut line.library, mut player.library)\n", ""),
    "board_not_lent": ("opening.blood", "    std.mem.swap(mut line.board, mut player.board)\n", ""),
    "pool_not_lent": ("opening.blood", "    std.mem.swap(mut line.pool, mut player.pool)\n", ""),
    "step_touches_the_next_line": ("trial.blood", STEP, STEP + "            lines[(index + 1) % COPIES].pool.add(Colours.none())\n"),
    "plays_on_the_game_itself": ("trial.blood", LAND, LAND + "    let code: u64 = 0\n    let play = choose(game.hand, tables, mut code)\n    let _ = game.open_turn(tables, 1, play)?\n"),
}
env = dict(os.environ, BLOOD_CACHE_DIR=str(Path.home() / ".blood/cache"), BLOOD_TOOLCHAIN_AUTO="0")
blood = str(Path.home() / ".blood/bin/blood")
def build(name, edits):
    folder = top / "mutants" / name / "goldfish"
    shutil.rmtree(folder.parent, ignore_errors=True)
    shutil.copytree(source, folder, ignore=shutil.ignore_patterns("build"))
    for file, old, new in edits:
        text = (folder / file).read_text()
        assert text.count(old) == 1, (name, file, text.count(old))
        (folder / file).write_text(text.replace(old, new))
    out = top / "bin" / name
    out.mkdir(parents=True, exist_ok=True)
    done = subprocess.run([blood, "build", "--lto", "thin", "-o", str(out / "goldfish")], cwd=folder, env=env, capture_output=True, text=True)
    print(f"== {name}: build exit {done.returncode}")
    if done.returncode:
        print((done.stdout + done.stderr).replace(str(top), "TRIAL"))
        return None
    return out / "goldfish"
def run(name, binary):
    for deck in ("anvil-chorus", "broodfire-hatchery"):
        request = (top / "requests" / f"{deck}.request.json").read_bytes()
        done = subprocess.run([binary], input=request, capture_output=True)
        base = subprocess.run([top / "bin/base/goldfish"], input=request, capture_output=True)
        lines = re.findall(r"^trial .*$", done.stderr.decode(), re.M)
        fields = [dict(zip(words[1::2], words[2::2])) for words in (("x " + line[6:]).split() for line in lines)]
        bad = lambda key, good: sum(each[key] != good for each in fields)
        print(f"{name} {deck}: exit {done.returncode}, answer equal to the unchanged binary's {done.stdout == base.stdout}, games {len(fields)}, "
              f"with a copy unlike the one alone {bad('equal_to_alone', '58')}, with another line changed {bad('others_changed', '0')}, "
              f"with a parent changed {bad('parents_changed', '0')}, with the game changed {bad('game_unchanged', 'true')}"
              + ("" if done.returncode == 0 else " | " + done.stderr.decode().strip().splitlines()[-1][:300]))
run("trial", top / "bin/trial/goldfish")
for name, fault in FAULTS.items():
    edits = [fault]
    binary = build(name, edits)
    if binary is None and name == "plays_on_the_game_itself":
        edits += [("trial.blood", "tables: Tables, game: Game) fails", "tables: Tables, mut game: Game) fails"),
                  ("game.blood", "trial.run(tables, game)?", "trial.run(tables, mut game)?")]
        name += "_by_mut"
        binary = build(name, edits)
    if binary: run(name, binary)
