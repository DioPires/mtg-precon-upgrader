"""A stand-in for a Blood goldfish that plays the exporter's rules of today: a program
that reads a request of the contract (adapter/goldfish_wire.py) on stdin and writes the
answer, as a binary does. No binary plays those rules yet.

- The games are Python's own, played from the request's tables and nothing else
  (``goldfish_fields.playing_from``), off its deals. A seeded chunk's are not those that
  Python's generator gives for its seed, but for another: a binary has a generator of its own.
- What is refused, and a chunk's figures (``figures_of``), are written here from the
  contract and plainly, apart from the adapter's own.

``keeping`` is a program that asks it once for each request and then tells the answer it
had, for a benchmark's many samples. No figure of a Blood binary comes from either."""

import json
import subprocess
import sys
import typing
from dataclasses import asdict, fields, is_dataclass, replace
from pathlib import Path
from types import UnionType

OWN = 10**9         # what the stand-in adds to a seed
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
    if (version := asked["version"]) != 2:
        raise ValueError(f"a request of version {version}: this binary reads version 2")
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


def nothing(hint):
    """What a field that is not written says."""
    hint = typing.get_args(hint)[0]
    return [] if typing.get_origin(hint) is list else 0 if hint is int else None


def made(hint, said):
    """What a JSON value is, by the contract's dataclasses."""
    origin, args = typing.get_origin(hint), typing.get_args(hint)
    if origin is typing.Annotated:
        return made(args[0], said)
    if origin is list:
        return [made(args[0], each) for each in said]
    if origin in (typing.Union, UnionType) and isinstance(said, dict):
        [hint] = [each for each in args if is_dataclass(each) and ("kind" not in said or each.kind == said["kind"])]
    if not is_dataclass(hint) or said is None:
        return said
    if unknown := said.keys() - {field.name for field in fields(hint)}:
        raise ValueError(f"{', '.join(sorted(unknown))}: not known")
    return hint(**{field: made(of, said[field]) if field in said else nothing(of)
                   for field, of in typing.get_type_hints(hint, include_extras=True).items()})


def played(asked: dict) -> typing.Iterator[list[dict]]:
    """Each chunk's games, by Python, as its answer has them."""
    import goldfish_fields
    import goldfish_reference
    from goldfish_tables import Tables
    from goldfish_wire import Deals, Seeded
    with goldfish_fields.playing_from(made(Tables, asked["tables"])) as deck:
        for deals in [made(Deals, each) for each in asked["chunks"]]:
            if isinstance(deals, Seeded):
                deals = replace(deals, seed=deals.seed + OWN)
            yield list(map(asdict, goldfish_reference.play(deck, deals, asked["trace"])[0]))


def main() -> int:
    chunks = []
    try:
        asked = read(sys.stdin.read())
        figures, audit = asked.get("answer", "records") == "figures", asked.get("audit")
        if message := refusal(asked):
            raise ValueError(message)
        for index, games in enumerate(played(asked)):
            chunks.append(games)
            print(f"chunk {index} loop_ns 1000", file=sys.stderr)
    except ValueError as wrong:
        print(wrong, file=sys.stderr)
        return 2
    said = {"version": 2, "chunks": list(map(figures_of, chunks)) if figures else chunks}
    if audit is not None:
        said["audit"] = {"chunk": audit, "games": chunks[audit]}
    json.dump(said, sys.stdout, separators=(",", ":"))      # as each binary writes: no space
    return 0


def script(folder: Path) -> Path:
    """The stand-in as a program in ``folder``, which starts as a binary does."""
    here = Path(__file__).resolve().parent
    return program(folder / "goldfish", f"""#!{sys.executable}
import sys
sys.path[:0] = {[str(here), str(here.parent / "adapter"), str(here.parent / "bench")]!r}
import goldfish_stand_in
sys.exit(goldfish_stand_in.main())
""")


def keeping(folder: Path, asks: Path | None = None) -> Path:
    """``asks``, by itself the stand-in, asked once for each request: what it wrote and its exit code are kept in
    ``folder``. A shell script, which takes a sample's time as a binary does, in milliseconds."""
    asks = asks or script(folder)
    (folder / "kept").mkdir()
    return program(folder / "keeping", f"""#!/bin/sh
new='{folder}'/kept/new.$$
cat > "$new"
kept='{folder}'/kept/$(shasum < "$new" | cut -c 1-40)
[ -e "$kept.code" ] || {{ '{asks}' < "$new" > "$new.out" 2> "$new.err"; echo $? > "$new.code"
    for each in out err code; do mv "$new.$each" "$kept.$each"; done; }}
rm "$new"
cat "$kept.err" >&2
cat "$kept.out"
exit "$(cat "$kept.code")"
""")


def timed_once_answered(command: list, pairs: str = "1") -> subprocess.CompletedProcess:
    """A benchmark's command line, run a first time that nobody reads, with fewer ``pairs`` and without its file, and
    then as it is: what ``keeping`` has Python play for a request is then played before any sample that is read."""
    first = [*command]
    first[first.index("--pairs") + 1] = pairs
    del first[first.index("--json"):first.index("--json") + 2]
    done = subprocess.run(first, capture_output=True, text=True)
    return subprocess.run(command, capture_output=True, text=True) if done.returncode == 0 else done


def program(path: Path, text: str) -> Path:
    path.write_text(text)
    path.chmod(0o755)
    return path
