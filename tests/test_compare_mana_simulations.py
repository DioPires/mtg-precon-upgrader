"""The command line of scripts/compare_mana_simulations.py, run as its user
runs it, in a temporary git repository.

The repository holds this checkout's scripts, its card metadata and two decks,
with the exporter cut to 16 games of each simulation. Every expected value is
a difference planted by hand in the exporter's output or in a deck file."""

import itertools
import json
import os
import py_compile
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from tests.test_mana_engine_lib import ROOT, copied_repo

ANVIL, STAMPEDE = "anvil-chorus", "stampede-acres"
EXPORTER = "scripts/export_simulation_results.py"
# The exporter's own source, at the places the tests plant in.
TURNS = '"numTurns": NUM_TURNS,'
TODAY = "str(date.today())"
LANDS = '"lands": len(classified["lands"]),'
WRITE = "json.dump(result, f, indent=2)"
CHUNK = "return run_chunk_fn((decklist, metadata, num_games))"
MAIN = "def main():\n"
STOP_SIGNALS = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)
# Variables that point git at another repository than the current folder's, as
# git lists them.
GIT_VARIABLES = subprocess.run(["git", "rev-parse", "--local-env-vars"], capture_output=True, text=True,
                               check=True).stdout.split()
DONE = '    print("Done.")\n'
# Planted in the exporter: one simulation worker leaves its process id in the
# file $MARKER, then works for a minute.
BUSY_WORKER = ("import time; Path(os.environ['MARKER']).write_text(str(os.getpid())); time.sleep(60); " + CHUNK)


class CompareTests(unittest.TestCase):
    def setUp(self):
        self.repo = copied_repo(self, ANVIL).resolve()
        shutil.copytree(ROOT / "data/commanders" / STAMPEDE, self.repo / "data/commanders" / STAMPEDE)
        shutil.copy(ROOT / ".gitignore", self.repo)
        self.plant(EXPORTER, "NUM_GAMES = 100_000", "NUM_GAMES = 16")
        self.plant(EXPORTER, "GOLDFISH_GAMES = 10_000", "GOLDFISH_GAMES = 16")
        self.git("init", "--quiet")
        self.commit()
        (self.repo / "untracked.txt").write_text("the user's own")
        # In /tmp for a short path: that of a Unix socket below it may hold
        # 103 bytes on macOS.
        folder = tempfile.TemporaryDirectory(dir="/tmp")
        self.addCleanup(folder.cleanup)
        self.marker = Path(folder.name) / "marker"
        self.temporary = Path(folder.name) / "tmp"
        self.temporary.mkdir()

    def git(self, *arguments) -> str:
        environment = {name: value for name, value in os.environ.items() if name not in GIT_VARIABLES}
        return subprocess.run(
            ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid", *arguments], cwd=self.repo,
            env={**environment, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"},
            capture_output=True, text=True, check=True).stdout

    def commit(self) -> None:
        self.git("add", "--", "scripts", "data", ".gitignore")
        self.git("commit", "--quiet", "--message", "test")

    def plant(self, file, old, new) -> None:
        path = self.repo / file
        text = path.read_text()
        self.assertIn(old, text)
        path.write_text(text.replace(old, new))

    def state(self):
        """What a run may not change: every file of the working tree, ignored
        ones included, git's status and its registered worktrees."""
        files = {str(path): (path.stat().st_mtime_ns, path.read_bytes()) for path in self.repo.rglob("*")
                 if path.is_file() and ".git" not in path.parts}
        return files, self.git("status", "--porcelain", "--ignored"), self.git("worktree", "list")

    @staticmethod
    def heed_signals() -> None:
        """The signals' usual handling, also where the suite itself runs with
        some ignored (under nohup, or in the background of a shell)."""
        for number in STOP_SIGNALS:
            signal.signal(number, signal.SIG_DFL)

    def start(self, *arguments, before=()):
        return subprocess.Popen(
            [*before, sys.executable, str(self.repo / "scripts/compare_mana_simulations.py"), *arguments],
            cwd=self.temporary.parent, preexec_fn=self.heed_signals, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True,
            env={**os.environ, "TMPDIR": str(self.temporary), "MARKER": str(self.marker)})

    def compare(self, *arguments):
        """One run to its end, which must leave nothing behind."""
        state = self.state()
        process = self.start(*arguments)
        process.stdout_text, process.stderr_text = process.communicate()
        self.assert_nothing_left(state)
        return process

    def assert_nothing_left(self, state):
        self.assertEqual(list(self.temporary.iterdir()), [])
        (files, *git), (files_now, *git_now) = state, self.state()
        self.assertEqual([path for path in files.keys() | files_now.keys() if files.get(path) != files_now.get(path)],
                         [])
        self.assertEqual(git_now, git)

    def assert_prints(self, process, returncode, *lines):
        head, *printed = process.stdout_text.splitlines() or [""]
        self.assertEqual((printed, process.stderr_text, process.returncode), (list(lines), "", returncode))
        return head

    def test_no_difference_when_only_the_date_moved(self):
        self.plant(EXPORTER, TODAY, '"2001-01-01"')
        done = self.compare("HEAD")
        head = self.assert_prints(done, 0, "anvil-chorus: no difference", "stampede-acres: no difference",
                                  "Decks compared: 2. Decks that differ: 0 (on one side only: 0). Failed exports: 0.")
        self.assertEqual(head, f"Revision HEAD ({self.git('rev-parse', 'HEAD').strip()}) -> working tree {self.repo}")

    def test_a_planted_difference_is_listed_with_both_values(self):
        # Uncommitted, and in one of the two decks only. 10 and 10.0 are two
        # texts in the file, so a difference.
        self.plant(EXPORTER, WRITE, "result['metadata'].update({'numTurns': 11} if deck_id == 'stampede-acres' else {})"
                                    "; result['commanderTiming'].update({'cmc': 3.0} if deck_id == 'stampede-acres'"
                                    " else {}); " + WRITE)
        self.assert_prints(self.compare("HEAD"), 1, "anvil-chorus: no difference", "stampede-acres: 2 differences",
                           "  metadata.numTurns: 10 -> 11", "  commanderTiming.cmc: 3 -> 3.0",
                           "Decks compared: 2. Decks that differ: 1 (on one side only: 0). Failed exports: 0.")

    def test_a_key_on_one_side_only_is_listed_as_absent_on_the_other(self):
        self.plant(EXPORTER, WRITE, "del result['metadata']['numTurns']; result['metadata']['planted'] = ['é', {}]; "
                                    + WRITE)
        self.assert_prints(self.compare("HEAD", "--deck", ANVIL), 1, "anvil-chorus: 3 differences",
                           "  metadata.numTurns: 10 -> absent", '  metadata.planted.0: absent -> "é"',
                           "  metadata.planted.1: absent -> {}",
                           "Decks compared: 1. Decks that differ: 1 (on one side only: 0). Failed exports: 0.")

    def test_a_value_and_a_container_at_one_path_are_one_difference(self):
        # An object keyed "0" and "1" is not the list of the same values.
        held = {"shape": {"0": 1, "1": 2}, "lines": [], "combo": None, "table": ["x"]}
        holds = {"shape": [1, 2], "lines": [{"pieces": ["x"]}], "combo": {"turn": 3}, "table": 4}
        self.plant(EXPORTER, WRITE, f"result['metadata']['planted'] = {held}; " + WRITE)
        self.commit()
        self.plant(EXPORTER, str(held), str(holds))
        self.assert_prints(self.compare("HEAD", "--deck", ANVIL), 1, "anvil-chorus: 4 differences",
                           "  metadata.planted.shape: an object of 2 -> a list of 2",
                           "  metadata.planted.lines: [] -> a list of 1",
                           "  metadata.planted.combo: null -> an object of 1",
                           "  metadata.planted.table: a list of 1 -> 4",
                           "Decks compared: 1. Decks that differ: 1 (on one side only: 0). Failed exports: 0.")
        done = self.compare("HEAD", "--deck", ANVIL, "--json")
        self.assertEqual(json.loads(done.stdout_text)["decks"][0]["differences"], [
            {"path": f"metadata.planted.{key}", "revision": held[key], "workingTree": holds[key]} for key in held])

    def test_a_deck_on_one_side_only_differs_and_is_not_exported(self):
        # The exporter knows neither deck, so an export of one would fail.
        commanders = self.repo / "data/commanders"
        for deck_id in ("gone-deck", "new-deck"):
            (commanders / deck_id).mkdir()
            (commanders / deck_id / "deck.json").write_text("{}")
        self.git("add", "--", "data/commanders/gone-deck")
        self.git("commit", "--quiet", "--message", "test")
        shutil.rmtree(commanders / "gone-deck")
        self.assert_prints(self.compare("HEAD"), 1, "anvil-chorus: no difference", "gone-deck: only at the revision",
                           "new-deck: only in the working tree", "stampede-acres: no difference",
                           "Decks compared: 4. Decks that differ: 2 (on one side only: 2). Failed exports: 0.")
        self.assert_prints(self.compare("HEAD", "--deck", "new-deck", "--deck", "gone-deck", "--deck", ANVIL), 1,
                           "anvil-chorus: no difference", "gone-deck: only at the revision",
                           "new-deck: only in the working tree",
                           "Decks compared: 3. Decks that differ: 2 (on one side only: 2). Failed exports: 0.")
        done = self.compare("HEAD", "--deck", "gone-deck", "--json")
        document = json.loads(done.stdout_text)
        self.assertEqual((done.returncode, document["decks"], document["summary"]), (
            1, [{"deck": "gone-deck", "onlyIn": "revision", "differences": [], "failures": []}],
            {"compared": 1, "differ": 1, "onOneSideOnly": 1, "failedExports": 0}))

    def test_the_revision_runs_its_own_code_and_data(self):
        # The second commit changes the exporter and a deck file (a combo
        # line's first two pieces swapped, which the export repeats).
        deck_file = self.repo / "data/commanders" / STAMPEDE / "deck.json"
        deck = json.loads(deck_file.read_text())
        pieces = next(entry["pieces"] for entry in deck["winConditions"] if entry.get("kind") == "combo")
        first, second = pieces[:2]
        pieces[:2] = second, first
        deck_file.write_text(json.dumps(deck))
        self.plant(EXPORTER, TURNS, '"numTurns": 11,')
        self.commit()
        only = ("--deck", STAMPEDE, "--deck", STAMPEDE)  # Named twice, compared once
        self.assert_prints(self.compare("HEAD", *only), 0, "stampede-acres: no difference",
                           "Decks compared: 1. Decks that differ: 0 (on one side only: 0). Failed exports: 0.")
        self.assert_prints(self.compare("HEAD~1", *only), 1, "stampede-acres: 3 differences",
                           "  metadata.numTurns: 10 -> 11",
                           f'  goldfish.comboLines.0.pieces.0: "{first}" -> "{second}"',
                           f'  goldfish.comboLines.0.pieces.1: "{second}" -> "{first}"',
                           "Decks compared: 1. Decks that differ: 1 (on one side only: 0). Failed exports: 0.")

    def test_a_failed_export_is_reported_with_its_side_and_error_apart_from_a_difference(self):
        # anvil-chorus fails at the revision (its deck file is no JSON there),
        # stampede-acres in the working tree (it writes no file and exits 0,
        # as an exporter that skips a deck could).
        deck_file = self.repo / "data/commanders" / ANVIL / "deck.json"
        whole = deck_file.read_text()
        deck_file.write_text("{planted")
        self.commit()
        deck_file.write_text(whole)
        self.plant(EXPORTER, TURNS, '"numTurns": 11,')
        self.plant(EXPORTER, MAIN, MAIN + "    if 'stampede-acres' in sys.argv: return print('skipped it')\n")
        done = self.compare("HEAD")
        lines = done.stdout_text.splitlines()
        self.assertEqual((done.returncode, done.stderr_text), (2, ""))
        self.assertEqual(lines[1], "anvil-chorus: export failed at the revision")
        self.assertIn("    json.decoder.JSONDecodeError: Expecting property name enclosed in double quotes: "
                      "line 1 column 2 (char 1)", lines[2:-4])
        self.assertEqual(len(lines[2:-4]), 12)
        self.assertEqual(lines[-4:-1], ["stampede-acres: export failed in the working tree", "    skipped it",
                                        "    no readable simulation.json: No such file or directory"])
        self.assertEqual(lines[-1], "Decks compared: 0. Decks that differ: 0 (on one side only: 0). Failed exports: 2.")

    def test_a_file_written_by_a_failed_export_is_not_compared(self):
        self.plant(EXPORTER, DONE, "    sys.exit('planted')\n")
        done = self.compare("HEAD", "--deck", ANVIL)
        lines = done.stdout_text.splitlines()
        self.assertEqual((lines[1], lines[-2], done.returncode),
                         ("anvil-chorus: export failed in the working tree", "    planted", 2))

    def test_an_export_that_writes_no_json_is_a_failed_export(self):
        self.plant(EXPORTER, WRITE, "f.write('{planted')")
        done = self.compare("HEAD", "--deck", ANVIL)
        self.assertEqual((done.returncode, done.stderr_text), (2, ""))
        lines = done.stdout_text.splitlines()
        self.assertEqual((lines[1], lines[-3:]), ("anvil-chorus: export failed in the working tree", [
            "    Done.", "    no readable simulation.json: Expecting property name enclosed in double quotes: "
            "line 1 column 2 (char 1)",
            "Decks compared: 0. Decks that differ: 0 (on one side only: 0). Failed exports: 1."]))

    def test_a_deck_that_fails_on_both_sides_beside_one_that_differs(self):
        self.plant(EXPORTER, MAIN, MAIN + "    if 'anvil-chorus' in sys.argv: sys.exit('planted')\n")
        self.commit()
        self.plant(EXPORTER, TURNS, '"numTurns": 11,')
        self.assert_prints(self.compare("HEAD"), 2, "anvil-chorus: export failed at the revision", "    planted",
                           "anvil-chorus: export failed in the working tree", "    planted",
                           "stampede-acres: 1 difference", "  metadata.numTurns: 10 -> 11",
                           "Decks compared: 1. Decks that differ: 1 (on one side only: 0). Failed exports: 2.")

    def test_json_prints_the_same_as_one_document(self):
        self.plant(EXPORTER, MAIN, MAIN + "    if 'anvil-chorus' in sys.argv: sys.exit('planted')\n")
        self.plant(EXPORTER, TURNS, '"numTurns": 11, "added": None,')
        done = self.compare("HEAD", "--json")
        self.assertEqual((done.returncode, done.stderr_text), (2, ""))
        self.assertEqual(done.stdout_text[:1], "{")
        self.assertEqual(json.loads(done.stdout_text), {
            "revision": "HEAD", "commit": self.git("rev-parse", "HEAD").strip(), "workingTree": str(self.repo),
            "decks": [
                {"deck": ANVIL, "onlyIn": None, "differences": [],
                 "failures": [{"side": "workingTree", "error": ["planted"]}]},
                {"deck": STAMPEDE, "onlyIn": None, "failures": [], "differences": [
                    {"path": "metadata.numTurns", "revision": 10, "workingTree": 11},
                    {"path": "metadata.added", "workingTree": None}]}],
            "summary": {"compared": 1, "differ": 1, "onOneSideOnly": 0, "failedExports": 1}})

    def test_an_edit_the_bytecode_cache_misses_is_still_run(self):
        # A module of the same size and time as its cached bytecode: Python
        # would run the cache, which is the module before the edit.
        module = self.repo / "scripts/gate_tags_lib.py"
        py_compile.compile(str(module))
        saved = module.stat()
        module.write_bytes(b"raise ValueError('planted')\n#".ljust(saved.st_size))
        os.utime(module, ns=(saved.st_atime_ns, saved.st_mtime_ns))
        done = self.compare("HEAD", "--deck", ANVIL)
        lines = done.stdout_text.splitlines()
        self.assertEqual((lines[1], lines[-2]), ("anvil-chorus: export failed in the working tree",
                                                 "    ValueError: planted"))

    def test_a_module_the_side_lacks_is_not_taken_from_the_users_module_path(self):
        elsewhere = self.marker.parent / "elsewhere"
        elsewhere.mkdir()
        (elsewhere / "planted_module.py").write_text("")
        self.plant(EXPORTER, MAIN, MAIN + "    import planted_module\n")
        self.commit()
        with mock.patch.dict(os.environ, PYTHONPATH=str(elsewhere)):
            done = self.compare("HEAD", "--deck", ANVIL)
        self.assertEqual(done.stdout_text.count("    ModuleNotFoundError: No module named 'planted_module'\n"), 2)

    def test_wrong_arguments_are_refused_before_any_export(self):
        self.plant(EXPORTER, MAIN, MAIN + "    Path(os.environ['MARKER']).write_text('ran')\n")
        self.commit()
        for arguments, error in ((("HEAD", "--deck", ANVIL, "--deck", "no-such-deck"), "unknown deck: no-such-deck"),
                                 (("no-such-revision",), "git finds no commit for revision: no-such-revision"),
                                 (("HEAD:scripts",), "git finds no commit for revision: HEAD:scripts")):
            with self.subTest(arguments=arguments):
                done = self.compare(*arguments)
                self.assertEqual((done.returncode, done.stdout_text), (2, ""))
                self.assertEqual(done.stderr_text.splitlines()[-1], f"compare_mana_simulations.py: error: {error}")
                self.assertFalse(self.marker.exists())

    def test_the_revision_is_the_tools_own_repositorys_whatever_the_environment_says(self):
        other = self.marker.parent / "other.git"
        self.git("init", "--quiet", "--bare", str(other))
        for variable in ("GIT_DIR", "GIT_COMMON_DIR"):
            with self.subTest(variable=variable), mock.patch.dict(os.environ, {variable: str(other)}):
                done = self.compare("HEAD", "--deck", ANVIL)
                self.assertEqual((done.returncode, done.stderr_text), (0, ""))

    def test_a_revision_that_cannot_be_unpacked_is_refused(self):
        # A link to a path outside the repository is not unpacked.
        (self.repo / "data/outside").symlink_to("/planted")
        self.commit()
        done = self.compare("HEAD")
        self.assertEqual(done.returncode, 2)
        self.assertIn("compare_mana_simulations.py: error: cannot unpack revision HEAD: 'data/outside' is a link to "
                      "an absolute path", done.stderr_text)

    def wait_for_worker(self, process) -> int:
        deadline, worker = time.monotonic() + 30, ""
        while not worker:
            self.assertIsNone(process.poll())
            self.assertLess(time.monotonic(), deadline)
            time.sleep(0.02)
            worker = self.marker.read_text() if self.marker.exists() else ""
        return int(worker)

    @staticmethod
    def ends(process_id) -> bool:
        """Whether the process is gone within 5 seconds (the system reaps one
        whose parent has ended a moment after its end)."""
        for _ in range(100):
            try:
                os.kill(process_id, 0)
            except ProcessLookupError:
                return True
            time.sleep(0.05)
        return False

    def test_an_interrupted_run_ends_its_exporter_and_leaves_nothing(self):
        # Both ways Python starts a pool: spawn (macOS) and forkserver (Linux
        # from 3.14), which keeps a socket in a temporary folder of its own.
        self.plant(EXPORTER, CHUNK, BUSY_WORKER)
        self.plant(EXPORTER, MAIN, MAIN + "    __import__('multiprocessing').set_start_method(os.environ['METHOD'])\n")
        self.commit()
        for method, number in itertools.product(("spawn", "forkserver"), STOP_SIGNALS):
            with self.subTest(method=method, signal=number.name), mock.patch.dict(os.environ, METHOD=method):
                self.marker.unlink(missing_ok=True)
                state = self.state()
                process = self.start("HEAD")
                worker = self.wait_for_worker(process)
                # Repeated, as by an impatient user, until the run has ended.
                deadline = time.monotonic() + 20
                while process.poll() is None and time.monotonic() < deadline:
                    process.send_signal(number)
                    time.sleep(0.001)
                self.assertIsNotNone(process.poll())
                _, errors = process.communicate()
                self.assertEqual((process.returncode, errors), (128 + number, ""))
                self.assertTrue(self.ends(worker))
                self.assert_nothing_left(state)

    def test_a_run_under_nohup_outlives_its_terminal(self):
        self.plant(EXPORTER, CHUNK, BUSY_WORKER.replace("sleep(60)", "sleep(1)"))
        self.commit()
        process = self.start("HEAD", "--deck", ANVIL, before=["nohup"])
        self.wait_for_worker(process)
        process.send_signal(signal.SIGHUP)
        output, _ = process.communicate()
        self.assertEqual((process.returncode, output.splitlines()[1:]), (0, [
            "anvil-chorus: no difference",
            "Decks compared: 1. Decks that differ: 0 (on one side only: 0). Failed exports: 0."]))


if __name__ == "__main__":
    unittest.main()
