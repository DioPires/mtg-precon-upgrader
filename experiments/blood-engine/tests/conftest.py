import sys
from pathlib import Path

EXPERIMENT = Path(__file__).resolve().parents[1]
# The root for the test files that the shadow run loads.
sys.path[:0] = [str(EXPERIMENT / "adapter"), str(EXPERIMENT / "bench"), str(EXPERIMENT.parents[1])]
