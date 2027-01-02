"""The check of the catch-up's step 3 (bench/goldfish_step3.py): what it says of a binary that is right, and that it
stops at each fault of one that is not. Beside the built file it is run on programs made here: the stand-in, which plays
every game as Python does (goldfish_stand_in.py), and scripts that change what the built file says.

    uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_goldfish_step3.py
"""

import json
import sys
from dataclasses import replace
from pathlib import Path

import pytest

import goldfish_recorded
import goldfish_reference
import goldfish_run
import goldfish_stand_in
import goldfish_step3
import run
from goldfish_records import GOLDFISH_GAMES, recorded_chunks
from goldfish_wire import Seeded

ANVIL, ZADA, BROODFIRE = goldfish_reference.DECKS
KEPT = {deck: [told for _, told in recorded_chunks(deck)] for deck in goldfish_reference.DECKS}
KNOWN = KEPT[ZADA][1]                       # the export's second chunk of it, as it was recorded
LIMITED = KNOWN["limited"][0]               # its tenth game, the first with a mana for one kind of spell
CHUNK = Seeded(seed=KNOWN["seed"], games=LIMITED + 1)


@pytest.fixture(scope="module")
def binary() -> Path:
    return run.binary_of(goldfish_run.RULES, stages=goldfish_run.STEPS)


def program(folder: Path, binary: Path, script: str) -> Path:
    """A shell script with the binary as $GOLDFISH, in the place of one."""
    return goldfish_stand_in.program(folder / "goldfish", f"#!/bin/sh\nGOLDFISH='{binary}'\n{script}\n")


def noting(folder: Path) -> tuple[Path, Path]:
    """A program in the place of the binary that notes each request and refuses it as the step does, and its notes,
    which are empty."""
    (notes := folder / "notes").write_text("")
    return goldfish_stand_in.program(folder / "goldfish", f"""#!/bin/sh
cat > /dev/null; echo asked >> '{notes}'; echo '{goldfish_step3.LEFT_OUT}' >&2; exit {run.REFUSED}
"""), notes


def main(monkeypatch, *args: str) -> None:
    monkeypatch.setattr(sys, "argv", ["goldfish_step3.py", *args])
    goldfish_step3.main()


def stopped(monkeypatch, *args: str) -> str | int:
    """Why the check ends before its end. A text is exit code 1."""
    with pytest.raises(SystemExit) as fault:
        main(monkeypatch, *args)
    return fault.value.code


# --- A chunk ---


def whole_of(deck_id: str, chunk: Seeded) -> dict[str, str]:
    """What tells it where it is a whole chunk."""
    return goldfish_recorded.told(goldfish_recorded.recorded(
        goldfish_recorded.deck_of(deck_id, goldfish_step3.rules_of(deck_id)), chunk))


def test_a_chunk_that_is_right(binary):
    games = CHUNK.games
    found = goldfish_step3.held(binary, ZADA, CHUNK, KNOWN)
    assert (found.played, found.refused, found.fewer, found.whole, found.begun) == (games - 1, 1, 0, 0, 1) and 0 < found.blood == found.python
    fewer = goldfish_step3.held(binary, BROODFIRE, Seeded(seed=14599011, games=3),
                                KEPT[BROODFIRE][0])
    assert (fewer.played, fewer.refused) == (3, 0) and 0 < fewer.fewer <= 3 and fewer.blood < fewer.python
    assert found.plus(fewer) == (games + 2, 1, found.python + fewer.python, found.blood + fewer.blood, fewer.fewer,
                                 0, 2)


def test_a_chunk_of_games_that_are_all_refused(binary):
    [first] = [chunk for chunk in KEPT[ZADA] if 0 in chunk["limited"]][:1]
    assert goldfish_step3.held(binary, ZADA, Seeded(seed=first["seed"], games=1), first) == (0, 1, 0, 0, 0, 0, 1)


def test_which_rules_a_deck_is_played_by():
    assert [goldfish_step3.rules_of(deck) for deck in (ANVIL, ZADA, BROODFIRE)] == [
        "without top tutors", "as it is", "without top tutors"]


@pytest.mark.parametrize("edit", [
    lambda told: told.update(limited=told["limited"][1:]), lambda told: told.update(limited=[0, *told["limited"]]),
    lambda told: told.update(limited_mulligan=[0, *told["limited_mulligan"]]),
    lambda told: told.update(seed=told["seed"] + 1)],
    ids=["a limited game less", "one more", "one more in a mulligan", "another seed"])
def test_a_record_of_other_games_stops_it_before_the_binary_is_asked(tmp_path, edit):
    binary, notes = noting(tmp_path)
    edit(told := dict(KNOWN))
    with pytest.raises(ValueError, match=f"^{ZADA}, seed {CHUNK.seed}: not the chunk that was recorded$"):
        goldfish_step3.held(binary, ZADA, CHUNK, told)
    assert notes.read_text() == ""


@pytest.mark.parametrize("edit", [
    lambda told: told.update(games=CHUNK.games - 1, **dict.fromkeys(goldfish_recorded.PARTS, "0" * 64)),
    lambda told: told.update(games=CHUNK.games, limited=[*told["limited"][:1], CHUNK.games], limited_mulligan=[],
                             **whole_of(ZADA, CHUNK))],
    ids=["of fewer games than are played", "with a limited game past its last"])
def test_a_chunk_is_a_whole_one_or_the_beginning_of_a_longer_one(tmp_path, edit):
    binary, notes = noting(tmp_path)
    edit(told := dict(KNOWN))
    with pytest.raises(ValueError, match="not the chunk that was recorded$"):
        goldfish_step3.held(binary, ZADA, CHUNK, told)
    assert notes.read_text() == ""


@pytest.mark.parametrize("part, other", [
    *((part, "0" * 64) for part in goldfish_recorded.PARTS), ("limited", [0]), ("limited_mulligan", [0])])
def test_a_whole_chunk_is_held_to_each_part_of_its_record(binary, part, other):
    chunk = Seeded(seed=14599011, games=2)
    told = {"seed": chunk.seed, "games": 2, "limited": [], "limited_mulligan": [], **whole_of(ANVIL, chunk)}
    found = goldfish_step3.held(binary, ANVIL, chunk, told)
    assert (found.played, found.whole, found.begun) == (2, 1, 0)
    with pytest.raises(ValueError, match="not the chunk that was recorded"):
        goldfish_step3.held(binary, ANVIL, chunk, told | {part: other})


def test_a_limited_game_that_is_played_is_told(tmp_path):
    with pytest.raises(ValueError, match=f"^{ZADA}, seed {CHUNK.seed}, game {LIMITED}: played, with a mana for one "
                                         "kind of spell$"):
        goldfish_step3.held(goldfish_stand_in.script(tmp_path), ZADA, CHUNK, KNOWN)


@pytest.mark.parametrize("refusing", [
    'cat "$err" | sed "s/mana for one kind/mana of one kind/" >&2; exit $code',
    'echo "{}"; cat "$err" >&2; exit $code', 'cat "$err" >&2; exit 1'],
    ids=["in other words", "with an answer", "with another exit code"])
def test_a_limited_game_that_is_refused_otherwise_is_no_refusal_of_the_step_s(binary, tmp_path, refusing):
    # Each of the games that are to be played is played.
    path = program(tmp_path, binary, f"""err='{tmp_path}/err'
"$GOLDFISH" 2> "$err"; code=$?
if [ $code = 0 ]; then cat "$err" >&2; exit 0; fi
{refusing}""")
    with pytest.raises(ValueError, match=f"^{ZADA}, seed {CHUNK.seed}, game {LIMITED}: not refused as what the step "
                                         "leaves out is: exit [012]: (.*\n)*.*mana (for|of) one kind of spell"):
        goldfish_step3.held(path, ZADA, CHUNK, KNOWN)


def test_the_first_game_that_differs_is_told():
    deck = goldfish_recorded.deck_of(ANVIL, "without top tutors")
    games = [replace(game, mulligan=None) for game in goldfish_recorded.recorded(
        deck, Seeded(seed=14599011, games=3)).games]

    def tries(more: int):
        work = games[2].work
        return [*games[:2], replace(games[2], work=replace(work, match=work.match + more))]
    assert games[2].work.match > 1
    places = [4, 5, 7]          # each game's own in its chunk, of which the sixth is not among them
    assert goldfish_step3.difference(games, games, places) is None
    assert goldfish_step3.difference(games, tries(-1), places) is None
    for other in (tries(1), [*games[:2], replace(games[2], turns=games[0].turns)]):
        assert str(goldfish_step3.difference(games, other, places)).startswith("game 7: Python's Game(")


def test_a_game_behind_a_limited_one_is_told_by_its_place_in_the_chunk(binary, tmp_path):
    # The binary's last game alone is another: number 11 of the chunk, which begins with 0, and 9 of those compared.
    assert KNOWN["limited"][:3] == [9, 10, 28]
    path = program(tmp_path, binary, """answer=$("$GOLDFISH" 2> /dev/null) || exit 2
echo "chunk 0 loop_ns 1" >&2; echo "$answer" | sed 's/\\(.*\\)"digest":[0-9]*/\\1"digest":0/'""")
    with pytest.raises(ValueError, match=f"^{ZADA}, seed {CHUNK.seed}: game 11: Python's Game"):
        goldfish_step3.held(path, ZADA, replace(CHUNK, games=12), KNOWN)


# --- The command line ---


BEGUN = ("Chunks: {} whole, each held to its five hashes there; {} of which the beginning was played, held to Python in "
         "this run alone")


@pytest.mark.parametrize("games, sizes, whole, begun", [
    ("700", [44] * 12 + [43] * 4, 0, 16), ("9999", [625] * 15 + [624], 15, 1)])
def test_how_many_chunks_are_held_to_their_hashes(monkeypatch, capsys, games, sizes, whole, begun):
    main(monkeypatch, "--games", games)
    _, *decks, _ = capsys.readouterr().out.splitlines()
    for line, deck in zip(decks, goldfish_reference.DECKS, strict=True):
        out = sum(place < size for size, told in zip(sizes, KEPT[deck], strict=True) for place in told["limited"])
        assert line.startswith(f"{deck}, ") and f": {int(games) - out} games equal: " in line
        assert f"; {out} refused, " in line
        assert line.endswith(" games, more in none. " + BEGUN.format(whole, begun))


def test_the_check_of_a_few_games(monkeypatch, capsys):
    main(monkeypatch, "--games", "16", "--workers", "4")        # the first of each chunk
    first, *decks, last = capsys.readouterr().out.splitlines()
    assert first.startswith(f"rules-1, sha1 {goldfish_run.STEPS['rules-1'].sha1}; ") and ", load " in last
    refused = sum(0 in chunk["limited"] for chunk in KEPT[ZADA])
    assert 0 < refused < 16
    for line, deck, out in zip(decks, (f"{ANVIL}, without top tutors", f"{ZADA}, as it is",
                                       f"{BROODFIRE}, without top tutors"), (0, refused, 0), strict=True):
        assert line.startswith(f"{deck}: {16 - out} games equal: records, questions, counts of work; {out} refused, "
                               "those that goldfish_recorded_catchup_run1.json names. Tries ")
        assert line.endswith(" games, more in none. " + BEGUN.format(0, 16))


def test_one_game_a_deck_where_one_is_refused(monkeypatch, capsys):
    # zada-hedron-grinder's first game has a mana for one kind of spell, so none of its is played by both.
    assert KEPT[ZADA][0]["limited"][0] == 0
    main(monkeypatch, "--games", "1", "--workers", "1")
    _, anvil, zada, brood, _ = capsys.readouterr().out.splitlines()
    assert zada == (f"{ZADA}, as it is: 0 games equal: records, questions, counts of work; 1 refused, those that "
                    "goldfish_recorded_catchup_run1.json names. Tries 0 for Python's 0, no ratio: fewer in 0 games, "
                    "more in none. " + BEGUN.format(0, 1))
    for deck, line in ((ANVIL, anvil), (BROODFIRE, brood)):
        assert line.startswith(f"{deck}, without top tutors: 1 games equal: ") and "%: fewer in " in line


@pytest.mark.parametrize("script, told", [
    # Of every game the digest of its questions.
    ("""answer=$("$GOLDFISH") || exit 2; echo "$answer" | sed 's/"digest":[0-9]*/"digest":0/g'""", f"{ANVIL}, seed 14599011: game 0: Python's Game("),
    (f"cat > /dev/null; echo '{goldfish_step3.LEFT_OUT}' >&2; exit 2",
     f"{ANVIL}, seed 14599011: a game is not played in which Python has no mana for one kind of spell: exit 2: ")],
    ids=["a game that differs", "a game refused that the record does not name"])
def test_a_fault_of_a_binary_ends_the_check(binary, tmp_path, monkeypatch, capsys, script, told):
    path = program(tmp_path, binary, script)
    monkeypatch.setitem(goldfish_run.STEPS, "rules-1", goldfish_run.STEPS["rules-1"]._replace(
        binary=path, sha1=run.sha1(path.read_bytes())))
    assert stopped(monkeypatch, "--games", "16", "--workers", "1").startswith(told)
    assert "equal" not in capsys.readouterr().out


def chunk_of(report: dict, chunk: int) -> dict:
    """Of zada-hedron-grinder."""
    return report["decks"][2]["chunks"][chunk]


# As the record's own shape allows them: each would leave a chunk, or a game of it, that is held to nothing.
OTHER_CHUNKS = {
    "fewer games, and no hash that is right": (lambda report: chunk_of(report, 0).update(
        games=624, **dict.fromkeys(goldfish_recorded.PARTS, "0" * 64)),
        "chunk 0: 624 games of seed 14599011, where the export plays 625 of seed 14599011"),
    "more games": (lambda report: chunk_of(report, 15).update(games=626),
                   "chunk 15: 626 games of seed 14599026, where the export plays 625 of seed 14599026"),
    "another seed": (lambda report: chunk_of(report, 15).update(seed=14599011),
                     "chunk 15: 625 games of seed 14599011, where the export plays 625 of seed 14599026"),
    "a game past the last": (lambda report: chunk_of(report, 0)["limited"].append(625),
                             "chunk 0: limited: there is no game 625"),
    "a game of a mulligan past the last": (lambda report: chunk_of(report, 0)["limited_mulligan"].append(700),
                                           "chunk 0: limited_mulligan: there is no game 700"),
}


# The record as the tests of the binary read it.
OTHER_RECORDS = {
    "one game more, and no hash that is right": (lambda report: chunk_of(report, 0).update(
        games=626, **dict.fromkeys(goldfish_recorded.PARTS, "0" * 64)),
        "chunk 0: 626 games of seed 14599011, where the export plays 625 of seed 14599011"),
    "without the last chunk": (lambda report: report["decks"][2]["chunks"].pop(), "is not a list of 16 ("),
}


@pytest.mark.parametrize("fault", OTHER_RECORDS)
def test_the_tests_record_is_refused_before_a_game_is_played(tmp_path, fault):
    report, (edit, told) = json.loads(goldfish_step3.RECORD.read_text()), OTHER_RECORDS[fault]
    edit(report)
    (wrong := tmp_path / "wrong.json").write_text(json.dumps(report))
    with pytest.raises(SystemExit) as refusal:
        recorded_chunks(ZADA, GOLDFISH_GAMES, wrong)
    assert told in str(refusal.value)


@pytest.mark.parametrize("games", ["10000", "16"])
@pytest.mark.parametrize("fault", OTHER_CHUNKS)
def test_a_record_of_other_chunks_than_the_export_s_is_refused(tmp_path, monkeypatch, fault, games):
    report, (edit, told) = json.loads(goldfish_step3.RECORD.read_text()), OTHER_CHUNKS[fault]
    edit(report)
    (wrong := tmp_path / "wrong.json").write_text(json.dumps(report))
    monkeypatch.setattr(goldfish_step3.multiprocessing, "get_context", lambda _: pytest.fail("games are played"))
    assert stopped(monkeypatch, "--against", str(wrong), "--games", games) == f"{wrong}: {ZADA}, as it is, {told}"


def test_what_is_refused_before_a_game_is_played(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(goldfish_step3.multiprocessing, "get_context", lambda _: pytest.fail("games are played"))
    for args, told in ((["sets-1"], "invalid choice: 'sets-1'"), (["--games", "0"], "--games: 0 is not"),
                       (["--games", "10001"], "--games: 10001 is not")):
        assert stopped(monkeypatch, *args) == 2
        assert told in capsys.readouterr().err
    (wrong := tmp_path / "wrong.json").write_text("{}")
    assert stopped(monkeypatch, "--against", str(wrong)).startswith(f"{wrong}: ")
    stage = goldfish_run.STEPS["rules-1"]
    monkeypatch.setitem(goldfish_run.STEPS, "rules-1", stage._replace(binary=tmp_path / "none"))
    assert stopped(monkeypatch).startswith("rules-1: ")
    (tmp_path / "none").write_text("another")
    assert "not the one recorded" in stopped(monkeypatch)


def test_a_label_of_a_step_is_timed_by_no_benchmark():
    """The benchmarks take a label of ``STAGES`` that plays the whole of today's rules (``of_today``)."""
    assert not goldfish_run.STEPS.keys() & (goldfish_run.STAGES.keys() | goldfish_run.PLAYS.keys())
    assert not set(goldfish_run.STEPS) & set(goldfish_run.of_today())
