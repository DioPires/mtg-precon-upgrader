"""A stand-in for what the mana engine's benchmarks time (bench/compare.py, compare_stages.py, compare_layouts.py,
shuffle_share.py, python_baseline.py) and is not on this branch: the deck modules of commit 867d9008, which they load a
deck from, and the binaries of adapter/run.py's ``STAGES``, which play those decks. With it their tests need neither.

- ``Deck`` stands for a deck's module: a deck made up here, of 40 lands and ``SPELLS``, played by the engine of this
  checkout. ``installed`` puts one in the place of each, and ``carried`` in that of ``wire.deck_of``, which reads a
  declaration of the old engine (its ``rules`` and a land's ``rank``) and can read none of this checkout's. ``carried``
  converts nothing: it gives the declaration that is written down here for the deck's id (``CARRIED``), fixed data, and
  refuses an id that has none. How ``deck_of`` converts one is not tested with it.
- A binary is this file as a program: it plays what a request declares, by the same engine, off other seeds, as a
  binary has a generator of its own. It reads the deck's id, one of the three, its colours, its lands (what each makes,
  its types, whether it enters tapped), the commander's cost, the payoffs, the figures, the cards, the decklist and each
  chunk's games and seed. All else that a request says has one value here (``ASSUMED``, and what ``engine_of`` and
  ``answer`` give ``held``). Refused, with exit code 2 and a message on stderr that names it, are: another such value; a
  deck's id that is none of the three; another way for a land to enter than tapped and untapped; a key more or less than
  the contract has in the request, its deck, a land, its entry, a figure, a card, its back face, a chunk or its deals
  (one of a table with no name is told by its place, from 0); and a name that two lands or two cards have. What today's
  engine refuses by a ``ValueError`` is too, in its words. Nothing else is looked for: not a value of another type than
  the contract's, at which the program can stop as any in Python does, and not a figure that is there twice, of which
  the second counts. The card data goes to the engine as it is sent, which does not read all of it. ``binary`` tells
  again what it has told for a request (``goldfish_stand_in.keeping``). Each label of ``STAGES`` is a file of its own,
  of a fixed text (``LABEL``), that starts it: so a label's sha1 is the same on every machine.
- ``script_of`` is a benchmark's command line in which each label of ``STAGES`` is such a file, and ``all_stand_in``
  has them so in this process.

It is there for what the benchmarks do with the answers of a binary: their order, their arithmetic, what they refuse and
what they measure. What a test expects of an answer is written in the test and not asked of this file. No figure of a
Blood binary, and none of the three decks, comes from either."""

import importlib
import json
import random
import sys
from itertools import cycle, islice
from pathlib import Path

HERE = Path(__file__).resolve()
if __name__ == "__main__":
    sys.path[:0] = [str(HERE.parents[1] / "adapter"), str(HERE.parents[1] / "bench")]

import wire         # which puts the engine's folder on the path

OWN = 10**9         # what the stand-in adds to a seed
LOOP_NS = 100_000   # what it says that a chunk's games took: less than any process does
PLAINS, MOUNTAIN = "Plains", "Mountain"         # of these the second enters tapped, and makes white mana too
MOUNTAINS = {"anvil-chorus": 10, "zada-hedron-grinder": 10, "broodfire-hatchery": 15}   # of 40 lands, the rest Plains
# Cards that white mana pays. Their costs are the repository's card data.
SPELLS = (
    "Kíli the Resourceful", "Dáin, Lord of the Iron Hills", "Tataru Taru", "Priest of Ancient Lore", "Stoic Farmer",
    "Fairgrounds Warden", "Deadeye Harpooner", "Ori, Plate Stacker", "Master Skald", "Aviary Mechanic",
    "Stockpiling Celebrant", "Aethergeode Miner", "Iron Hills Blacksmith", "Shattered Acolyte", "Hammers of Moradin",
    "Mirror Entity", "Appa, Steadfast Guardian", "Airbender Ascension", "Universal Automaton", "Felidar Guardian",
    "Restoration Angel", "Skyclave Apparition", "Solemn Simulacrum", "Esper Sentinel", "Bennie Bracks, Zoologist",
    "Mondrak, Glory Dominus", "Roaming Throne", "Moonshaker Cavalry", "Deep Gnome Terramancer", "Ephemerate",
    "Eerie Interlude", "The Eagles Are Coming!", "Teleportation Circle", "Conjurer's Closet", "Panharmonicon",
    "Anointed Procession", "Cathars' Crusade", "Flowering of the White Tree", "Maskwood Nexus", "Swords to Plowshares",
    "Path to Exile", "Generous Gift", "Winds of Abandon", "Austere Command", "Flawless Maneuver", "Clever Concealment",
    "The One Ring", "Tocasia's Welcome", "Caretaker's Talent", "Enlightened Tutor", "Sol Ring", "Arcane Signet",
    "Pearl Medallion", "Herald's Horn", "Smothering Tithe", "Land Tax", "Archaeomancer's Map")
STARTS = "MANA_STAND_IN"        # the variable that names the program which a label's file starts
LABEL = f"""#!/bin/sh
# {{label}}, of tests/mana_stand_in.py
exec "${STARTS}"
"""


class Deck:
    """A deck's module as python_baseline.py and run.py read one."""

    def __init__(self, deck_id: str):
        from mana_engine_lib import Land, ManaDeck, ManaEngine, PayoffsCast, Tapped
        ready, mountains = deck_id == "zada-hedron-grinder", MOUNTAINS[deck_id]
        self.lands = [PLAINS] * (40 - mountains) + [MOUNTAIN] * mountains
        self.ENGINE = ManaEngine(ManaDeck(
            deck_id=deck_id, colours="W", commander_cost="{3}{W}", rocks={}, searches={},
            lands={PLAINS: Land("W", types="Basic Plains"), MOUNTAIN: Land("W", Tapped())},
            payoffs=SPELLS[:3] if ready else (),
            figures={"engine_ready_by_turn": PayoffsCast(1)} if ready else {}))
        self._run_chunk, self.merge_stats = self.ENGINE.run_chunk, self.ENGINE.merge_stats

    def build_decklist(self, deck: dict) -> list[str]:
        return [*self.lands, *islice(cycle(SPELLS), 99 - len(self.lands))]


# What ``carried`` gives for each deck made up here, as the contract has it: written out, none of it read off ``Deck``.
LANDS = [wire.Land(name="Plains", makes="W", rank=0, entry=wire.Untapped(), types="Basic Plains", castable=False),
         wire.Land(name="Mountain", makes="W", rank=0, entry=wire.Tapped(), types="", castable=False)]
RULES = wire.Rules(most_lands=5, searches_a_turn=1, searches_are_spells=False)
CARRIED = {
    "anvil-chorus": wire.ManaDeck(
        deck_id="anvil-chorus", colours="W", commander_cost="{3}{W}", rules=RULES, lands=LANDS, rocks=[], searches=[],
        creatures=[], casts_commander=False, payoffs=(), figures=[]),
    "zada-hedron-grinder": wire.ManaDeck(
        deck_id="zada-hedron-grinder", colours="W", commander_cost="{3}{W}", rules=RULES, lands=LANDS, rocks=[],
        searches=[], creatures=[], casts_commander=False,
        payoffs=("Kíli the Resourceful", "Dáin, Lord of the Iron Hills", "Tataru Taru"),
        figures=[wire.PayoffsCast(name="engine_ready_by_turn", least=1)]),
    "broodfire-hatchery": wire.ManaDeck(
        deck_id="broodfire-hatchery", colours="W", commander_cost="{3}{W}", rules=RULES, lands=LANDS, rocks=[],
        searches=[], creatures=[], casts_commander=False, payoffs=(), figures=[])}


def carried(deck) -> wire.ManaDeck:
    """The declaration written down for the deck's id."""
    if deck.deck_id not in CARRIED:
        raise ValueError(f"{deck.deck_id}: no declaration written down for the stand-in")
    return CARRIED[deck.deck_id]


def module_of(deck_id: str) -> str:
    return f"mana_simulation_{deck_id.replace('-', '_')}"


def installed(put=setattr, put_item=dict.__setitem__) -> None:
    """In the place of each deck's module, once the exporter has read those of this checkout, and of ``wire.deck_of``.
    ``put`` and ``put_item``: pytest's, which take it back."""
    import run                  # which imports the exporter
    put(run.wire, "deck_of", carried)
    for deck_id in run.wire.DECK_IDS:
        importlib.import_module(module_of(deck_id))
        put_item(sys.modules, module_of(deck_id), Deck(deck_id))


# What ``engine_of`` does not read of a declaration: the rules are those of today's engine, which takes no others.
ASSUMED = {"rules": {"most_lands": 5, "searches_a_turn": 1, "searches_are_spells": False},
           "rocks": [], "searches": [], "creatures": [], "casts_commander": False}


def held(where: str, said: dict, read: tuple[str, ...], assumed: dict) -> None:
    """Refuses an object of other keys than these, and another value than the one ``assumed`` of a key that is not
    read."""
    if said.keys() != {*read, *assumed}:
        raise ValueError(f"{where}: the stand-in reads the keys {sorted({*read, *assumed})}, not {sorted(said)}")
    for key, value in assumed.items():
        if json.dumps(said[key], sort_keys=True) != json.dumps(value, sort_keys=True):
            raise ValueError(f"{where}: {key}={said[key]!r} is not played by the stand-in, which takes {value!r}")


def once(what: str, table: list[dict]) -> None:
    """Refuses a name that two of ``table`` have: of these a dictionary by name would hold one."""
    names = [each["name"] for each in table]
    for index, name in enumerate(names):
        if name in names[:index]:
            raise ValueError(f"{name}: there twice among the {what}")


def engine_of(deck: dict):
    """The engine of the declaration that a request holds."""
    from mana_engine_lib import Land, ManaDeck, ManaEngine, PayoffsCast, Tapped, Untapped
    held("the deck", deck, ("deck_id", "colours", "commander_cost", "lands", "payoffs", "figures"), ASSUMED)
    if deck["deck_id"] not in MOUNTAINS:
        raise ValueError(f"{deck['deck_id']}: no deck made up for the stand-in")
    entries = {"untapped": Untapped, "tapped": Tapped}
    for index, land in enumerate(deck["lands"]):
        held(land.get("name", f"land {index}"), land, ("name", "makes", "entry", "types"),
             {"rank": 0, "castable": False})
        held(f"{land['name']}'s entry", land["entry"], ("kind",), {})
        if land["entry"]["kind"] not in entries:
            raise ValueError(f"{land['name']}: entry={land['entry']['kind']!r} is not played by the stand-in")
    once("lands", deck["lands"])
    for index, figure in enumerate(deck["figures"]):
        held(figure.get("name", f"figure {index}"), figure, ("name", "least"), {})
    return ManaEngine(ManaDeck(
        deck_id=deck["deck_id"], colours=deck["colours"], commander_cost=deck["commander_cost"], rocks={}, searches={},
        lands={land["name"]: Land(land["makes"], entries[land["entry"]["kind"]](), types=land["types"])
               for land in deck["lands"]},
        payoffs=tuple(deck["payoffs"]),
        figures={figure["name"]: PayoffsCast(figure["least"]) for figure in deck["figures"]}))


CARD = ("name", "type_line", "mana_cost", "cmc", "oracle_text", "colors", "layout", "back_face")


def answer(asked: dict) -> dict:
    held("the request", asked, ("deck", "cards", "decklist", "chunks"), {"mode": "chunk"})
    for index, card in enumerate(asked["cards"]):
        held(card.get("name", f"card {index}"), card, CARD, {})
        if card["back_face"] is not None:
            held(f"{card['name']}'s back face", card["back_face"], ("type_line",), {})
    once("cards", asked["cards"])
    for index, chunk in enumerate(asked["chunks"]):
        held(f"chunk {index}", chunk, ("games", "deals"), {})
        held(f"the deals of chunk {index}", chunk["deals"], ("seed",), {"kind": "seeded"})
    engine, decklist = engine_of(asked["deck"]), asked["decklist"]
    cards = {card["name"]: {key: value for key, value in card.items() if value is not None} for card in asked["cards"]}
    chunks = []
    for chunk in asked["chunks"]:
        random.seed(chunk["deals"]["seed"] + OWN)
        chunks.append([engine.run_chunk((decklist, cards, chunk["games"]))])
    return {"chunks": chunks}


def binary(folder: Path) -> Path:
    """The program in ``folder``, which starts as a binary does, and the file of each label beside it."""
    import run
    from goldfish_stand_in import keeping, program
    (folder / "labels").mkdir()
    for label in run.STAGES:
        program(folder / "labels" / label, LABEL.format(label=label))
    return keeping(folder, program(folder / "mana-engine", f"#!/bin/sh\nexec '{sys.executable}' '{HERE}'\n"))


def stages_of(path: Path, **others: Path) -> dict:
    """``STAGES`` with its file beside the program ``path`` under every label, and each of ``others`` under its own."""
    import run
    stages = {label: stage._replace(binary=path.parent / "labels" / label) for label, stage in run.STAGES.items()} | {
        label: run.Stage("0" * 8, other.parent, (), other, "") for label, other in others.items()}
    return {label: stage._replace(sha1=run.sha1(stage.binary.read_bytes())) for label, stage in stages.items()}


def script_of(folder: Path, bench: str, stages: dict) -> Path:
    """The command line of a benchmark, by its module's name, with the decks of this file and these binaries; so are
    what it starts itself."""
    path, sides = (folder / f"{name}_with_stand_ins.py" for name in (bench, "compare"))
    if bench != "compare":
        script_of(folder, "compare", stages)
    told = {label: (stage.commit, str(stage.folder), stage.flags, str(stage.binary), stage.sha1, stage.threaded)
            for label, stage in stages.items()}
    path.write_text(f"""import sys
from pathlib import Path
sys.path[:0] = {[str(HERE.parents[1] / "adapter"), str(HERE.parents[1] / "bench"), str(HERE.parent)]!r}
import compare, mana_stand_in, run
import {bench} as bench
mana_stand_in.installed()
run.STAGES.update({{label: run.Stage(commit, Path(folder), flags, Path(binary), sha1, threaded)
                   for label, (commit, folder, flags, binary, sha1, threaded) in {told!r}.items()}})
compare.__file__ = {str(sides)!r}
if __name__ == "__main__":
    bench.main()
""")
    return path


def all_stand_in(monkeypatch, folder: Path, path: Path | None, *benches) -> None:
    """In this process: ``installed``, the program ``path`` under every label, or without one the binaries that are
    listed, and the command line of each of ``benches``, modules, in the place of its file."""
    import run
    installed(monkeypatch.setattr, monkeypatch.setitem)
    monkeypatch.setenv(STARTS, str(path))
    stages = stages_of(path) if path else dict(run.STAGES)
    for label, stage in stages.items():
        monkeypatch.setitem(run.STAGES, label, stage)
    for bench in benches:
        monkeypatch.setattr(bench, "__file__", str(script_of(folder, bench.__name__, stages)))


def main() -> int:
    try:
        said = answer(json.load(sys.stdin))
    except ValueError as refusal:
        print(refusal, file=sys.stderr)
        return 2
    for index in range(len(said["chunks"])):
        print(f"chunk {index} loop_ns {LOOP_NS}", file=sys.stderr)
    json.dump(said, sys.stdout, separators=(",", ":"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
