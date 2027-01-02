"""The export's games recorded for the steps of the catch-up (bench/goldfish_recorded.py): that Python plays them
again as they were recorded, and which of them have a mana for one kind of spell. No Blood binary is run.

    uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_goldfish_recorded.py
"""

import json
import subprocess
import sys

import pytest

import goldfish_recorded
import goldfish_reference
from goldfish_labels import BENCH, bench_with
from goldfish_wire import Orders, Seeded

FILE = BENCH / "results" / "goldfish_recorded_catchup_run1.json"
KEPT = json.loads(FILE.read_text())["decks"]


@pytest.mark.parametrize("deck", KEPT, ids=lambda deck: f"{deck['deck']}, {deck['rules']}")
def test_python_plays_a_chunk_again_as_it_was_recorded(deck):
    """Libraries, hands, records, questions and counts, of both parts of each game; and by the rules that the file says,
    not by the others."""
    last = deck["chunks"][-1]
    seeded = Seeded(seed=last["seed"], games=last["games"])
    assert goldfish_recorded.differs(goldfish_recorded.play((deck["deck"], deck["rules"], seeded)), last) is None
    assert (last["games"], [each["seed"] for each in deck["chunks"]]) == (625, [14599011 + n for n in range(16)])
    [other] = {goldfish_recorded.AS_IT_IS, goldfish_recorded.WITHOUT_TUTORS} - {deck["rules"]}
    same = goldfish_recorded.play((deck["deck"], other, seeded))["works"] == last["works"]
    assert same == (deck["deck"] == "zada-hedron-grinder")      # which has no such tutor


def test_what_is_recorded():
    assert [(deck["deck"], deck["rules"], deck["games"]) for deck in KEPT] == [
        ("anvil-chorus", "as it is", 10000), ("anvil-chorus", "without top tutors", 10000),
        ("zada-hedron-grinder", "as it is", 10000), ("broodfire-hatchery", "as it is", 10000),
        ("broodfire-hatchery", "without top tutors", 10000)]
    for deck in KEPT:       # none but zada-hedron-grinder has a mana for one kind of spell
        assert any(chunk["limited"] for chunk in deck["chunks"]) == (deck["deck"] == "zada-hedron-grinder")
    without, with_them = ([deck for deck in KEPT if deck["rules"] == rules] for rules in (
        "without top tutors", "as it is"))
    assert all(deck["work"]["work"]["mana_left_over"] == 0 for deck in without)
    # What the exporter has published, in percent of the games by turn 10: comboLethal, and each line's assembly.
    for deck in with_them:
        folder = goldfish_recorded.python_baseline.PROJECT_ROOT / "data" / "commanders" / deck["deck"]
        committed = json.loads((folder / "simulation.json").read_text())
        last = committed["goldfish"]["byTurn"]["10"]
        for field in ("comboLethal", "lethalProxy", "commanderCast", "firstThreat", "meaningfulBoard"):
            assert deck["games_not_zero"][field] / 100 == pytest.approx(last[field], abs=0.051), field


def test_which_games_have_a_mana_for_one_kind_of_spell():
    """By the full trace too: no question of a game that is not marked is asked of a pool with such a mana, and some
    marked games have one. And by hand: a hand of Caverns, and one of Mountains."""
    zada = goldfish_reference.load("zada-hedron-grinder")
    chunk = goldfish_recorded.recorded(zada, Seeded(seed=14599011, games=200), "full")

    def asked(work) -> bool:
        return any("/" in line.split()[2] for line in work.questions)
    # One can be there and no question asked while it is.
    assert {(marked, asked(game.work)) for marked, game in zip(chunk.limited, chunk.games)} == {
        (False, False), (True, True), (True, False)}
    assert {(marked, asked(game.mulligan)) for marked, game in zip(chunk.limited_mulligan, chunk.games)} <= {
        (False, False), (True, False), (True, True)}
    for card, marked in (("Cavern of Souls", True), ("Mountain", False)):
        # Seven lands go back twice, and the third seven is kept with one of them on the bottom.
        deck, number = zada._replace(decklist=[card] * 7), zada.names.index(card)
        with goldfish_recorded.limited_mana() as games:
            goldfish_reference.play(deck, Orders(games=[[[number] * 7] * 3]))
        assert games == [{"mulligan": False, "work": marked}]
    # Of a hand with one land, a Cavern, the mulligan asks which sources it can cast: Sol Ring, off the Cavern's mana.
    hand = ["Cavern of Souls", "Sol Ring", *["Gamble"] * 5]
    deck = zada._replace(decklist=hand)
    with goldfish_recorded.limited_mana() as games:
        goldfish_reference.play(deck, Orders(games=[[[zada.names.index(card) for card in hand]]]))
    assert games == [{"mulligan": True, "work": True}]


def test_rules_that_there_are_not_are_refused():
    for rules in ("without tutors", "As it is", "", None):
        with pytest.raises(ValueError, match="no rules that are recorded"):
            goldfish_recorded.deck_of("anvil-chorus", rules)


def without(key: str, *path):
    def edit(report: dict) -> None:
        of = report
        for each in path:
            of = of[each]
        del of[key]
    return edit


WRONG_FILES = {
    "no deck": (lambda report: report.update(decks=[]), "decks=[] is not a list of 5"),
    "a deck less": (lambda report: report["decks"].pop(), "is not a list of 5"),
    "a deck more": (lambda report: report["decks"].append(report["decks"][0]), "is not a list of 5"),
    "no decks": (without("decks"), "keys that are not there: ['decks']"),
    "a deck there is not": (lambda report: report["decks"][0].update(deck="anvil"), "decks: 0: deck='anvil' is not"),
    "rules there are not": (lambda report: report["decks"][1].update(rules="without tutors"),
                            "decks: 1: rules='without tutors' is not"),
    "another deck": (lambda report: report["decks"][0].update(deck="broodfire-hatchery"),
                     "the decks and rules are not those that are played"),
    "another rule": (lambda report: report["decks"][1].update(rules="as it is"),
                     "the decks and rules are not those that are played"),
    "another order": (lambda report: report["decks"].reverse(), "the decks and rules are not those that are played"),
    "a chunk less": (lambda report: report["decks"][4]["chunks"].pop(), "decks: 4: chunks="),
    "a chunk more": (lambda report: report["decks"][4]["chunks"].append(report["decks"][4]["chunks"][0]),
                     "decks: 4: chunks="),
    "no hands": (without("dealt", "decks", 2, "chunks", 15), "keys that are not there: ['dealt']"),
    "a number for a hash": (lambda report: report["decks"][2]["chunks"][15].update(works=0), "15: works=0 is not"),
    "no counts": (without("mulligan", "decks", 3, "work"), "keys that are not there: ['mulligan']"),
}


@pytest.mark.parametrize("fault", WRONG_FILES)
def test_a_file_that_is_not_such_a_run_s_is_refused_before_a_game_is_played(tmp_path, monkeypatch, fault):
    report, (edit, told) = json.loads(FILE.read_text()), WRONG_FILES[fault]
    edit(report)
    wrong, out = tmp_path / "wrong.json", tmp_path / "out.json"
    wrong.write_text(json.dumps(report))
    monkeypatch.setattr(goldfish_recorded.multiprocessing, "Pool", lambda _: pytest.fail("games are played"))
    monkeypatch.setattr(sys, "argv", ["goldfish_recorded.py", "--against", str(wrong), "--json", str(out)])
    with pytest.raises(SystemExit) as stopped:
        goldfish_recorded.main()
    assert str(stopped.value.code).startswith(f"{wrong}: ") and told in str(stopped.value.code)
    assert not out.exists()


@pytest.mark.parametrize("key, written", [
    ("decks", '"decks": ['), ("rules", '"rules": "as it is"'), ("seed", '"seed": 14599011'),
    ("mulligan", '"mulligan": {'),
    ("match", '"match": ')])
def test_a_file_with_a_key_twice_in_an_object_is_refused(key, written, tmp_path):
    """At the top and below it. The later one is the file's own, which is right."""
    wrong, text = tmp_path / "wrong.json", json.dumps(json.loads(FILE.read_text()))
    assert written in text
    wrong.write_text(text.replace(written, f'"{key}": [], {written}', 1))
    with pytest.raises(SystemExit) as stopped:
        goldfish_recorded.kept(wrong, goldfish_recorded.asked_for())
    assert str(stopped.value.code).startswith(f"{wrong}: a key is there twice in an object: ['")
    assert str(stopped.value.code).count(f"'{key}'") == 2


def test_a_run_is_held_to_an_earlier_one(tmp_path):
    bench = bench_with(tmp_path, "goldfish_recorded", "import goldfish_reference\n"
                       "goldfish_reference.exporter.GOLDFISH_GAMES = 32")

    def ran(out, *args) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, bench, "--json", tmp_path / out, *args], capture_output=True, text=True)
    first, one, two = ran("one.json"), tmp_path / "one.json", tmp_path / "two.json"
    assert (first.returncode, first.stderr) == (0, "")
    again = ran("two.json", "--against", one)
    assert (again.returncode, again.stderr) == (0, "")
    assert "every chunk and every sum is as in one.json\n" in again.stdout
    assert json.loads(two.read_text())["decks"] == json.loads(one.read_text())["decks"]
    anvil, brood = "anvil-chorus, as it is", "broodfire-hatchery, without top tutors"
    for edit, told in (
            (lambda decks: decks[2]["chunks"][5].update(works="0" * 64),
             "zada-hedron-grinder, as it is, seed 14599016: works"),
            (lambda decks: decks[4]["chunks"][15].update(games=3), f"{brood}, seed 14599026: games"),
            (lambda decks: decks[0].update(games=10000), f"{anvil}: games"),
            (lambda decks: decks[0]["work"]["work"].update(match=1), f"{anvil}: work"),
            (lambda decks: decks[4]["games_not_zero"].pop("comboLethal"), f"{brood}: games_not_zero")):
        report = json.loads(two.read_text())
        edit(report["decks"])
        one.write_text(json.dumps(report))
        other = ran("three.json", "--against", one)
        assert other.returncode == 1
        assert f"{told}, not as in {one}\n" in other.stderr
        assert not (tmp_path / "three.json").exists()
