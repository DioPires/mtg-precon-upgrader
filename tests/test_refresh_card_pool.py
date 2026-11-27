"""scripts/refresh_card_pool.py checks a --deck id before its first step: an id with no
deck.json exits 1 and runs no step (the mirror refresh would download and write
priv_data/); a known id goes to each step.

main() runs as the command line runs it. Each step is a child process that sends network
requests (Scryfall, EDHREC) or writes deck files, so `run` records the command instead.
"""

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import refresh_card_pool as rcp  # noqa: E402


class RefreshCardPoolDeckIdTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.commanders = Path(tmp.name) / "commanders"
        (self.commanders / "known").mkdir(parents=True)
        (self.commanders / "known" / "deck.json").write_text("{}")
        self.commands: list[list[str]] = []

        def run(cmd: list[str]) -> int:
            self.commands.append(cmd)
            return 0

        for name, value in (("COMMANDERS_DIR", self.commanders), ("run", run)):
            patcher = mock.patch.object(rcp, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def run_main(self, *argv: str) -> tuple[int, str]:
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = rcp.main(list(argv))
        return code, err.getvalue()

    def test_known_deck_goes_to_each_step(self):
        code, _ = self.run_main("--deck", "known")
        self.assertEqual(code, 0)
        self.assertEqual(
            [(Path(cmd[1]).name, cmd[2:]) for cmd in self.commands],
            [
                ("refresh_scryfall_mirror.py", []),
                ("fetch_edhrec_rates.py", ["--deck", "known"]),
                ("generate_candidate_pool.py", ["--limit", "200", "--deck", "known"]),
                ("compute_deck_metrics.py", ["--deck", "known"]),
            ],
        )

    def test_unknown_deck_exits_1_and_runs_no_step(self):
        code, err = self.run_main("--deck", "slivers")
        self.assertEqual(code, 1)
        self.assertEqual(err, f"Unknown deck: slivers ({self.commanders / 'slivers' / 'deck.json'})\n")
        self.assertEqual(self.commands, [])

    def test_empty_deck_exits_1_and_runs_no_step(self):
        """--deck "" (an unset shell variable) is an unknown id, not --all."""
        code, err = self.run_main("--deck", "")
        self.assertEqual(code, 1)
        self.assertEqual(err, f"Unknown deck:  ({self.commanders / 'deck.json'})\n")
        self.assertEqual(self.commands, [])


if __name__ == "__main__":
    unittest.main()
