"""rule_off.py REV off|on OUT: whether today's exporter plays the games of the exporter at REV: "off", without the tutors
for the next draw (goldfish_reference.without_top_tutors), which the last commit before that rule, c68189dd, has not;
"on", as it is. The export's 10,000 games a deck, each game's result and the library and hand that its mulligan gave, by
their sha256; both are counted either way. REV's own exporter plays, from its own data, out of a temporary folder. OUT, a
new .json.xz, keeps what tells each game: of REV's games the first 8 digits of a sha256 each, in the order played, and
those of today's that differ by their place. From the repository root. Exit 1 on a difference."""
import hashlib, json, lzma, subprocess, sys, tempfile
from pathlib import Path

B = Path(__file__).resolve().parents[3]
ROOT = B.parents[1]
DECKS = ("anvil-chorus", "zada-hedron-grinder", "broodfire-hatchery")
GAMES = 10_000
# Each in a process of its own. The deck as REV's exporter builds it, which goldfish_reference.py does not read,
OF_REV = """
import json, sys
from pathlib import Path
root, deck_id = Path(sys.argv[1]), sys.argv[2]
sys.path.insert(0, str(root / "scripts"))
import export_simulation_results as x
deck, data = x.DECKS[deck_id], json.loads((root / "data" / "commanders" / deck_id / "deck.json").read_text())
metadata = json.loads(x.METADATA_FILE.read_text())
decklist = deck.simulation.build_decklist(data)
context = x.build_goldfish_context(decklist, data, metadata, data["commander"], deck.colours, deck_id)
threshold = max(x.GOLDFISH_MEANINGFUL_PRESSURE_FLOOR, int(round(x.compute_avg_cmc(decklist, metadata) * 2)))
"""
# and this checkout's, as the tests' reference has it.
OF_TODAY = """
import sys
sys.path[:0] = [sys.argv[1] + "/adapter", sys.argv[1] + "/bench"]
import goldfish_reference
x, deck = goldfish_reference.exporter, goldfish_reference.load(sys.argv[2])
if sys.argv[3] == "off":
    deck = goldfish_reference.without_top_tutors(deck)
decklist, context, threshold = deck.decklist, deck.context, deck.threshold
"""
PLAY = """
import hashlib, json, random
found, real = [], x.commander_mulligan_goldfish
def told(value):
    return hashlib.sha256(repr(value).encode()).hexdigest()
def mulligan(*args):
    library, hand = real(*args)
    found.append([told((library, hand))])
    return library, hand
x.commander_mulligan_goldfish = mulligan
for chunk in range(16):
    random.seed(x.GOLDFISH_SEED + chunk)
    for _ in range(625):
        played = x.simulate_goldfish_game(decklist, context, threshold)
        found[-1].append(told(played))
print(json.dumps(found))
"""


def games_of(code: str, *args) -> list[list[str]]:
    """Of each game its hand and library, and its result."""
    games = json.loads(subprocess.run([sys.executable, "-B", "-c", code + PLAY, *map(str, args)],
                                      stdout=subprocess.PIPE, check=True).stdout)
    assert len(games) == GAMES and all(len(game) == 2 for game in games), len(games)
    return games


def told(game: list[str]) -> str:
    return hashlib.sha256(" ".join(game).encode()).hexdigest()[:8]


def main() -> int:
    revision, rules, out = sys.argv[1:]
    held, wrong, kept = ("off", "on").index(rules), 0, {"revision": revision, "decks": {}}
    with tempfile.TemporaryDirectory() as folder, lzma.open(out, "xt") as file:
        archive = subprocess.run(["git", "-C", ROOT, "archive", revision, "scripts", "data"], stdout=subprocess.PIPE,
                                 check=True).stdout
        subprocess.run(["tar", "-x", "-C", folder], input=archive, check=True)
        for deck_id in DECKS:
            before = games_of(OF_REV, folder, deck_id)
            today = [games_of(OF_TODAY, B, deck_id, each) for each in ("off", "on")]
            hands, results = ([sum(one[part] != other[part] for one, other in zip(before, games, strict=True))
                               for games in today] for part in (0, 1))
            kept["decks"][deck_id] = {"revision": [told(game) for game in before], **{
                f"today, {each}": {place: told(game) for place, game in enumerate(games) if game != before[place]}
                for each, games in zip(("off", "on"), today)}}
            print(f"{deck_id}: {len(before)} games of {revision}; of today's {len(today[0])} without the tutors "
                  f"{results[0]} results and {hands[0]} hands differ, of its {len(today[1])} with them {results[1]} and "
                  f"{hands[1]}", flush=True)
            wrong += results[held] + hands[held]
        json.dump(kept, file, separators=(",", ":"))
    return int(wrong > 0)


if __name__ == "__main__":
    sys.exit(main())
