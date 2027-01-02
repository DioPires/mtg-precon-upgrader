"""stand_in_records.py: what the tests of the mana engine's benchmarks write down of a stand-in's games
(tests/test_bench.py, tests/test_compare_stages.py), made without the stand-in, the adapter or a benchmark: the deck, the
seeds and the sizes of the chunks are written here again, and scripts/mana_engine_lib.py plays. From the repository
root. To be run again, and its output read, when that engine's records change."""
import hashlib, json, random, subprocess, sys
from dataclasses import replace
from itertools import cycle, islice
from pathlib import Path

sys.path.insert(0, "scripts")
from mana_engine_lib import Land, ManaDeck, ManaEngine, PayoffsCast, Tapped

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
MOUNTAINS = {"anvil-chorus": 10, "zada-hedron-grinder": 10, "broodfire-hatchery": 15}     # of 40 lands
CARDS = json.loads(Path("data/card-metadata.json").read_text())
PYTHON, BINARY = 233574677, 20261228 + 10**9        # the first of 16 seeds: 0xDEC1115, and compare.BLOOD_SEED with what
                                                    # the stand-in adds to it


def deck(deck_id: str) -> ManaDeck:
    ready = deck_id == "zada-hedron-grinder"
    return ManaDeck(
        deck_id=deck_id, colours="W", commander_cost="{3}{W}", rocks={}, searches={},
        lands={"Plains": Land("W", types="Basic Plains"), "Mountain": Land("W", Tapped())},
        payoffs=SPELLS[:3] if ready else (), figures={"engine_ready_by_turn": PayoffsCast(1)} if ready else {})


def played(of: ManaDeck, games: int, seed: int) -> dict:
    """The record of a chunk."""
    mountains = MOUNTAINS[of.deck_id]
    decklist = ["Plains"] * (40 - mountains) + ["Mountain"] * mountains + list(islice(cycle(SPELLS), 59))
    random.seed(seed)
    return ManaEngine(of).run_chunk((decklist, CARDS, games))


def chunks(deck_id: str, games: int, first: int) -> list[dict]:
    return [played(deck(deck_id), games // 16, first + chunk) for chunk in range(16)]


def sha256(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def main() -> None:
    print("Python", sys.version.split()[0], "engine",
          hashlib.sha1(Path("scripts/mana_engine_lib.py").read_bytes()).hexdigest())
    print("anvil-chorus, 32 games, Python's merged record:", sha256(
        ManaEngine(deck("anvil-chorus")).merge_stats(chunks("anvil-chorus", 32, PYTHON))))
    print("anvil-chorus, 32 games, a binary's records:", sha256([[each] for each in chunks("anvil-chorus", 32, BINARY)]))
    for deck_id in ("anvil-chorus", "zada-hedron-grinder", "broodfire-hatchery"):
        print(f"{deck_id}, 320 games, a binary's records:", sha256([[each] for each in chunks(deck_id, 320, BINARY)]))
    zada = deck("zada-hedron-grinder")
    for what, changed in (
            ("as it is", {}), ("a land that enters otherwise", {"lands": {**zada.lands, "Mountain": Land("W")}}),
            ("a dearer commander", {"commander_cost": "{6}{W}"}),
            ("another figure", {"figures": {"engine_ready_by_turn": PayoffsCast(3)}}),
            ("fewer payoffs", {"payoffs": SPELLS[:1]})):
        print(f"zada-hedron-grinder, 200 games of one chunk, a binary's records, {what}:", sha256(
            [[played(replace(zada, **changed), 200, 1 + 10**9)]]))
    shuffle, deals = random.shuffle, []
    random.shuffle = lambda library: (deals.append(1), shuffle(library))
    chunks("anvil-chorus", 160, PYTHON)
    print("anvil-chorus, 160 games, the libraries that Python deals:", len(deals))
    for label in ("stage1", "lto", "ids", "buffers", "payment", "records", "threads"):
        text = f'#!/bin/sh\n# {label}, of tests/mana_stand_in.py\nexec "$MANA_STAND_IN"\n'
        print(f"the file of {label}:", subprocess.run(["shasum"], input=text.encode(), capture_output=True,
                                                      check=True).stdout.decode().split()[0])


if __name__ == "__main__":
    main()
