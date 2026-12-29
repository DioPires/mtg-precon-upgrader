"""The Blood engine plays the games Python plays (plan step 1).

    uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_parity.py

BLOOD_PARITY_GAMES sets the games a deck, over the exporter's 16 chunks
(default: 100000, the run whose fingerprints the baseline recorded). The tests
named test_python_* need no binary.
"""

import json
import os
import re
import subprocess
import sys
from unittest.mock import patch

import pytest

import python_baseline
import run
import wire
from records import differences


def games_a_deck() -> int:
    text = os.environ.get("BLOOD_PARITY_GAMES", "100000")
    if not re.fullmatch("0*[1-9][0-9]*", text):
        raise ValueError(f"BLOOD_PARITY_GAMES={text!r}: the games a deck are a whole number of 1 or more")
    return int(text)


GAMES = games_a_deck()
BASELINE = json.loads((run.EXPERIMENT / "bench" / "results" / "python_baseline_867d9008.json").read_text())


@pytest.fixture(scope="module", params=wire.DECK_IDS)
def deck(request):
    return run.load(request.param)


def expected_fingerprint(engine, decklist, metadata) -> str:
    """The recorded baseline's, or, at another number of games, that of the
    exporter's own chunks run now."""
    if GAMES == BASELINE["games"]:
        return next(each["fingerprint"] for each in BASELINE["decks"] if each["deck"] == engine.deck.deck_id)
    sim = run.importlib.import_module(engine.deck.module)
    return python_baseline.fingerprint(python_baseline.run_single(run.exporter, sim, decklist, metadata, GAMES))


@pytest.mark.parametrize("games", ["0", "-16", "many", ""])
def test_no_run_without_a_number_of_games(games):
    # Collected only: were the value taken, a run would start this test again.
    done = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider", __file__],
                          env={**os.environ, "BLOOD_PARITY_GAMES": games}, capture_output=True, text=True)
    assert done.returncode == pytest.ExitCode.INTERRUPTED       # an error while collecting stops any run
    assert f"BLOOD_PARITY_GAMES={games!r}: the games a deck are a whole number of 1 or more" in done.stdout


def test_python_games_one_at_a_time_merge_to_the_chunk_and_to_the_baseline(deck):
    # Not reached end to end: that each chunk's games played one at a time are
    # those of the exporter's one run of it. The parity test below holds only
    # the 16 chunks' sum against the exporter's.
    engine, decklist, metadata = deck
    chunks = []
    for seed, games in run.seeded_chunks(GAMES):
        records, _ = run.play_one_at_a_time(engine, seed, decklist, metadata, games)
        assert len(records) == games
        whole = run.exporter._run_seeded_chunk((engine.run_chunk, seed, decklist, metadata, games))
        assert not differences(whole, engine.merge_stats(records)), f"seed {seed}"
        chunks.append(whole)
    assert len(chunks) == min(GAMES, 16)
    assert python_baseline.fingerprint(engine.merge_stats(chunks)) == expected_fingerprint(*deck)


def test_blood_plays_the_same_games(deck):
    engine, decklist, metadata = deck
    merged = []
    for seed, games in run.seeded_chunks(GAMES):
        records, libraries = run.play_one_at_a_time(engine, seed, decklist, metadata, games)
        chunk = wire.Chunk(games=games, deals=wire.given(decklist, libraries))

        [found], _ = run.run_blood(wire.build_request(engine, decklist, metadata, [chunk], "per_game"))
        assert len(found) == games, f"seed {seed}"
        for game, (expected, played) in enumerate(zip(records, found)):
            assert not differences(expected, played), f"seed {seed}, game {game}"

        [[whole]], _ = run.run_blood(wire.build_request(engine, decklist, metadata, [chunk], "chunk"))
        assert not differences(engine.merge_stats(records), whole), f"seed {seed}"
        merged.append(whole)
    assert python_baseline.fingerprint(engine.merge_stats(merged)) == expected_fingerprint(*deck)


# --- A paid mulligan of mana sources alone ---

# Anvil Chorus. Two sevens of Moonshaker Cavalries ({5}{W}{W}{W}, no mana
# source) are mulliganed; the third seven, all lands, is kept and one card goes
# to the library's bottom. A hand of five lands or more gives up the land the
# land drop ranks lowest on an empty battlefield: 10 when it enters untapped,
# 2 a colour, and its rank (scripts/mana_simulation_anvil_chorus.py):
#   Plains 10 + 2 + 3 = 15; War Room, {C}, 10 + 0 + 2 = 12;
#   Windbrisk Heights enters tapped, {W}, 0 + 2 + 1 = 3.
# So the Heights are bottomed. They are neither first nor last in the hand, nor
# the first by name, so lands left unranked give up another. The six kept lands
# are played one a turn, the five Plains, then War Room, untapped; every draw is
# a Cavalry, never castable:
#   mana 1 2 3 4 5 6 6 6 6 6, {W} 1 2 3 4 5 5 5 5 5 5.
# Were War Room bottomed instead, the Heights would come down tapped on turn 6,
# as they would were a Plains, War Room then on turn 5:
#   mana 1 2 3 4 5 5 6 6 6 6: the record shows whether the Heights were.
CAVALRY = "Moonshaker Cavalry"
LANDS = ["Plains"] * 3 + ["Windbrisk Heights", "War Room"] + ["Plains"] * 2
SMALL_DECK = LANDS + [CAVALRY] * 14
DEALS = [SMALL_DECK, SMALL_DECK, [CAVALRY] * 14 + LANDS]     # the seven is drawn from the end
HEIGHTS_BOTTOMED = ([1, 2, 3, 4, 5, 6, 6, 6, 6, 6], [1, 2, 3, 4, 5, 5, 5, 5, 5, 5])


def paid_mulligan(engine, metadata):
    deals = iter(DEALS)
    with patch.object(run.mana_engine_lib.random, "shuffle", lambda cards: cards.__setitem__(slice(None), next(deals))):
        return engine.run_simulation(SMALL_DECK, metadata, 1)


def mana_and_white(record):
    return tuple([record[key][turn][0] for turn in range(1, 11)] for key in ("mana_by_turn", "w_by_turn"))


def test_python_a_paid_mulligan_of_lands_bottoms_the_lowest():
    engine, _, metadata = run.load("anvil-chorus")
    record = paid_mulligan(engine, metadata)
    assert (dict(record["mulligan_attempts"]), dict(record["hand_land_counts"])) == ({2: 1}, {6: 1})
    assert mana_and_white(record) == HEIGHTS_BOTTOMED


def test_blood_bottoms_the_same_land():
    engine, _, metadata = run.load("anvil-chorus")
    chunk = wire.Chunk(games=1, deals=wire.given(SMALL_DECK, DEALS))
    [[found]], _ = run.run_blood(wire.build_request(engine, SMALL_DECK, metadata, [chunk], "per_game"))
    assert mana_and_white(found) == HEIGHTS_BOTTOMED
    assert not differences(paid_mulligan(engine, metadata), found)
