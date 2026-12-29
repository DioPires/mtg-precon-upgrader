"""The hand-worked tests of the three decks, replayed through the Blood engine
(plan step 2).

    uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_shadow.py

Each of tests/test_mana_simulation_{anvil_chorus,zada_hedron_grinder,
broodfire_hatchery}.py runs unchanged, its deck module's ``run_simulation``
wrapped (``replaying``). Not covered: the tests that call
``commander_mulligan`` or step a live ``Game``, and those of
``parse_mana_cost``, ``build_decklist``, ``classify_cards`` and
``merge_stats``, which stay Python's.
"""

import importlib
import re
import unittest
from unittest.mock import patch

import pytest

import run
import wire
from records import differences

# The runs that each deck's tests held at 867d9008: how many end in a record and
# how many in a refusal. A test added or cut there changes them.
REPLAYED = {"anvil-chorus": (41, 6), "zada-hedron-grinder": (103, 1), "broodfire-hatchery": (30, 1)}
TEXTS = ("type_line", "mana_cost", "oracle_text", "layout")     # a Card's fields that hold a text or null


def named(error: Exception, request: wire.Request) -> set[str]:
    """What Python's error names: the cards of the decklist and the
    ``{symbols}`` in its message. One that holds neither (a TypeError, off card
    data of a wrong type) is read as naming the fields at fault."""
    message = str(error)
    names = {name for name in request.decklist if name in message} | set(re.findall(r"\{[^{}]+\}", message))
    names.discard("{X}")        # in the list of what is read, after the symbol refused
    return names or {field for card in request.cards for field in TEXTS
                     if not isinstance(getattr(card, field), str | None)}


def replaying(engine, replayed: list[str]):
    """Python's ``run_simulation``, each call of which is played again by the
    Blood engine on the same decklist, card data and deals: the records must be
    equal, or, where Python raises, Blood must refuse the request and name what
    Python names. A call that raises before it deals is sent the decklist's own
    order. Python's record is returned and its error raised. ``replayed`` takes
    a word for each comparison that held to its end."""
    def run_simulation(decklist, metadata, num_games=run.mana_engine_lib.NUM_GAMES):
        record = error = None
        with run.recorded_deals() as libraries:
            try:
                record = engine.run_simulation(decklist, metadata, num_games)
            except Exception as raised:
                error = raised
        if error is not None and not libraries:
            libraries = [decklist]
        chunk = wire.Chunk(games=num_games, deals=wire.given(decklist, libraries))
        request = wire.build_request(engine, decklist, metadata, [chunk], "chunk")
        try:
            result = run.run_blood(request)
        except run.BloodError as refusal:
            assert error is not None, f"Blood stops where Python plays: {refusal}"
            assert refusal.returncode == run.REFUSED, f"Blood crashes where Python raises {error!r}: {refusal}"
            names = named(error, request)
            assert names, f"Python's error names no card, symbol or field: {error!r}"
            assert not [name for name in names if name not in refusal.message], (
                f"Python names {sorted(names)}, Blood says {refusal.message!r}")
            replayed.append("refusal")
            raise error
        assert error is None, f"Blood plays what Python refuses: {error!r}"
        [[found]] = result.chunks
        assert not differences(record, found)
        replayed.append("record")
        return record
    return run_simulation


@pytest.mark.parametrize("deck_id", wire.DECK_IDS)
def test_blood_agrees_with_every_run_of_the_deck_s_tests(deck_id, capsys):
    tests = importlib.import_module(f"tests.test_mana_simulation_{deck_id.replace('-', '_')}")
    replayed = []
    result = unittest.TestResult()
    with patch.object(tests.sim, "run_simulation", replaying(tests.sim.ENGINE, replayed)):
        unittest.defaultTestLoader.loadTestsFromModule(tests).run(result)
    with capsys.disabled():
        print(f"\n{deck_id}: {result.testsRun} tests, {len(replayed)} runs replayed: {replayed.count('record')} "
              f"records, {replayed.count('refusal')} refusals")
    assert result.testsRun and not result.skipped
    assert result.wasSuccessful(), "\n".join(trace for _, trace in result.failures + result.errors)
    assert (replayed.count("record"), replayed.count("refusal")) == REPLAYED[deck_id]
