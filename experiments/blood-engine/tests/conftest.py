import sys
from pathlib import Path

EXPERIMENT = Path(__file__).resolve().parents[1]
# The root for the test files that the shadow run loads.
sys.path[:0] = [str(EXPERIMENT / "adapter"), str(EXPERIMENT / "bench"), str(EXPERIMENT.parents[1])]

import pytest

import run


@pytest.fixture(scope="module", params=run.STAGES)
def label(request):
    """Every binary listed. A run of one that is not the one recorded raises
    (``run.binary_of``)."""
    return request.param
