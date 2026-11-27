"""priv_data/compute_purchase_list.py names every --shop or --built deck id that has no
deck.json and exits 1 before it reads the owned file or prints a buy list; known ids still
give their buy list.

Each case runs a copy of the script with python, as its user does, in a temporary project
folder: the script finds data/commanders/ from its own location, so the decks are the
folder's invented ones.
"""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class PurchaseListDeckIdTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.script = self.root / "priv_data" / "compute_purchase_list.py"
        self.script.parent.mkdir()
        shutil.copy(ROOT / "priv_data" / "compute_purchase_list.py", self.script)
        deck = self.root / "data" / "commanders" / "known"
        deck.mkdir(parents=True)
        (deck / "deck.json").write_text(json.dumps({
            "commander": "Test Commander",
            "decklist": [
                {"name": "Sol Ring"},
                {"name": "Arcane Signet"},
                {"name": "Forest", "quantity": 30},
            ],
        }))
        self.owned = self.root / "Owned.csv"
        self.owned.write_text("Name,Quantity\nSol Ring,1\n")

    def snapshot(self) -> dict[str, bytes]:
        return {p.relative_to(self.root).as_posix(): p.read_bytes()
                for p in sorted(self.root.rglob("*")) if p.is_file()}

    def run_script(self, *argv: str, owned: Path | None = None) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, "-B", str(self.script), "--owned", str(owned or self.owned), *argv],
            cwd=self.root, capture_output=True, text=True,
        )

    def unknown(self, deck_id: str) -> str:
        return f"Unknown deck: {deck_id} ({self.root / 'data' / 'commanders' / deck_id / 'deck.json'})\n"

    def test_known_shop_id_prints_its_buy_list(self):
        proc = self.run_script("--shop", "known")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout, "1x Arcane Signet\n1x Test Commander\n\nTotal: 2 cards\n")
        self.assertEqual(proc.stderr, "")

    def test_known_built_id_claims_its_cards(self):
        """The built copy of the deck holds the one Sol Ring owned, so the shop list buys one."""
        proc = self.run_script("--shop", "known", "--built", "known")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(
            proc.stdout, "1x Arcane Signet\n1x Sol Ring\n1x Test Commander\n\nTotal: 3 cards\n")

    def test_unknown_shop_id_exits_1_and_names_it(self):
        before = self.snapshot()
        proc = self.run_script("--shop", "slivers")
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(proc.stdout, "")
        self.assertEqual(proc.stderr, self.unknown("slivers"))
        self.assertEqual(self.snapshot(), before)

    def test_unknown_built_ids_exit_1_and_are_all_named(self):
        before = self.snapshot()
        proc = self.run_script("--shop", "known", "--built", "slivers", "ghosts")
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(proc.stdout, "")
        self.assertEqual(proc.stderr, self.unknown("slivers") + self.unknown("ghosts"))
        self.assertEqual(self.snapshot(), before)

    def test_unknown_id_is_named_before_the_owned_file_is_read(self):
        proc = self.run_script("--shop", "slivers", owned=self.root / "missing.csv")
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(proc.stderr, self.unknown("slivers"))


if __name__ == "__main__":
    unittest.main()
