"""What a binary that answers with a chunk's figures does, written from the contract
(adapter/goldfish_wire.py) and plainly, apart from the adapter: a chunk's figures
from its games (``figures_of``), and a stand-in for such a binary (``main``), which
has a listed one play and makes the figures of its records. It is held against the
contract by the tests that run it, the acceptance tests of a Blood binary among them
(bench/results/goldfish_step5_scripts/figures_acceptance.py); no figure of a Blood
binary comes from it."""

import json
import subprocess
import sys
from pathlib import Path

HISTOGRAMS = ("lands", "ramp", "threats", "available_mana", "pressure", "combat", "cumulative_damage")
COUNTS = ("commander_cast", "first_threat", "meaningful_board", "lethal_proxy", "combo_lethal")


def figures_of(games: list[dict]) -> dict:
    """FIGURES of one GAME or more."""
    turns, lines = len(games[0]["turns"]), len(games[0]["assembly"])
    found = {"games": len(games)}
    for place, field in enumerate(HISTOGRAMS + COUNTS):
        by_turn = []
        for turn in range(turns):
            column = [game["turns"][turn][place] for game in games]
            if field in COUNTS:
                by_turn.append(column.count(1))
            else:
                values = sorted(set(column))
                by_turn.append({"values": values, "counts": [column.count(value) for value in values]})
        found[field] = by_turn
    found["assembled"] = []
    for line in range(lines):
        firsts = [game["assembly"][line] for game in games if game["assembly"][line] is not None]
        found["assembled"].append([len([first for first in firsts if first <= turn]) for turn in range(1, turns + 1)])
    return found


def once(pairs: list[tuple]) -> dict:
    """A JSON object, no key of which is there twice, and the names in it text."""
    for number, (key, value) in enumerate(pairs):
        if key in dict(pairs[:number]):
            raise ValueError(f"{key}: a key that is there twice")
        if key in ("trace", "role") and isinstance(value, dict):
            raise ValueError(f"{key}: a name that is an object")
    return dict(pairs)


def read(text: str) -> dict:
    """The request of a text; a ValueError says why there is none. Its version comes before all else that is wrong."""
    asked = json.loads(text)
    if not isinstance(asked, dict) or "version" not in asked:
        raise ValueError("version: not there")
    if (version := asked["version"]) != 1:
        raise ValueError(f"a request of version {version}: this binary reads version 1")
    asked = json.loads(text, object_pairs_hook=once)
    for key in ("trace", "tables", "chunks"):
        if key not in asked:
            raise ValueError(f"{key}: not there")
    return asked


def refusal(request: dict) -> str | None:
    answer = request.pop("answer", "records")
    if answer not in ("records", "figures"):
        return f"answer: {answer!r} is not one of the two"
    if answer == "figures" and request.get("trace") != "off":
        return "answer: figures with a trace"
    if "audit" in request:
        audit = request.pop("audit")
        if type(audit) is int and audit > 2**31 - 1:
            return f"audit: {audit} passes {2**31 - 1}"
        if type(audit) is not int or not 0 <= audit < len(request["chunks"]):
            return f"audit: {audit!r} is not a place in {len(request['chunks'])} chunks"
        if answer != "figures":
            return "audit: of an answer of records"
    return None


def main(plays: Path) -> int:
    """``plays``: the binary that plays the games."""
    try:
        text = sys.stdin.read()
        asked = read(text)
        figures, audit = asked.get("answer", "records") == "figures", asked.get("audit")
        message = refusal(asked)
    except ValueError as wrong:
        message = str(wrong)
    if message:
        print(message, file=sys.stderr)
        return 2
    done = subprocess.run([plays], input=json.dumps(asked), capture_output=True, encoding="utf-8")
    sys.stderr.write(done.stderr)
    if done.returncode or not figures:
        sys.stdout.write(done.stdout)
        return done.returncode
    chunks = json.loads(done.stdout)["chunks"]
    said = {"version": 1, "chunks": list(map(figures_of, chunks))}
    if audit is not None:
        said["audit"] = {"chunk": audit, "games": chunks[audit]}
    json.dump(said, sys.stdout, separators=(",", ":"))      # as each binary writes: no space
    return 0


def script(folder: Path, plays: Path) -> Path:
    """The stand-in as a program in ``folder``, which starts as a binary does."""
    made = folder / "goldfish"
    made.write_text(f"#!{sys.executable}\nimport sys\nsys.path.insert(0, {str(Path(__file__).parent)!r})\n"
                    f"import goldfish_stand_in\nsys.exit(goldfish_stand_in.main({str(plays)!r}))\n")
    made.chmod(0o755)
    return made
