import sys
from pathlib import Path

EXPERIMENT = Path(__file__).resolve().parents[1]
# The root for the exporter's own tests, which test_goldfish_replayed.py loads.
sys.path[:0] = [str(EXPERIMENT / "adapter"), str(EXPERIMENT / "bench"), str(EXPERIMENT.parents[1])]

import pytest

import goldfish_stand_in
import mana_stand_in


@pytest.fixture(scope="session")
def stand_in(tmp_path_factory) -> Path:
    """What stands in for a binary that plays the exporter's rules of today."""
    return goldfish_stand_in.script(tmp_path_factory.mktemp("stand-in"))


@pytest.fixture(scope="session")
def keeping(tmp_path_factory) -> Path:
    """The same, asked once for each request."""
    return goldfish_stand_in.keeping(tmp_path_factory.mktemp("keeping"))


@pytest.fixture(scope="session")
def mana_binary(tmp_path_factory) -> Path:
    """What stands in for a binary of the mana engine (mana_stand_in.py), asked once for each request."""
    return mana_stand_in.binary(tmp_path_factory.mktemp("mana"))
