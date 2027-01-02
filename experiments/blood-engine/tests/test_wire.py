"""The wire contract (adapter/wire.py): what the adapter sends and refuses,
how it reads the binary's answer, and what the binary must refuse.

    uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_wire.py

The tests named test_the_binary* need every listed binary (``STAGES`` in
adapter/run.py).
"""

import json
import subprocess
import sys
from collections import Counter
from dataclasses import replace
from types import SimpleNamespace

import pytest

import run
import wire
from mana_engine_lib import (
    AtMostOtherLands, Category, Copies, Creature, CreatureColours, Fetch, Figure, FromTurn, Goes, Land, LandSearch,
    ManaDeck, ManaEngine, NeedsLand, NeedsOtherLands, PayoffsCast, Rock, Rules, ScarcestColour, Signet, Tapped)

DECK = ManaDeck(
    deck_id="anvil-chorus",
    colours="WR",
    commander_cost="{3}{W}",
    rules=Rules(most_lands=5, searches_a_turn=1, searches_are_spells=True),
    lands={
        "Plains": Land("W", 3, types="Basic Plains"),
        "Late Land": Land("C", -1, Tapped(), castable=True),
        "Castle": Land("WR", 0, NeedsLand("Plains", 2)),
        "Third": Land("W", 0, NeedsOtherLands(2)),
        "Early": Land("R", 0, AtMostOtherLands(1)),
    },
    rocks={"Sol Ring": Rock("{1}", "C C"), "Arcane Signet": Rock("{2}", "WR")},
    searches={"Map": LandSearch("Basic Plains", (Goes.HAND, Goes.WAIT, Goes.TAPPED, Goes.BATTLEFIELD))},
    creatures={"Elf": Creature("R")},
    casts_commander=True,
    payoffs=("Win", "Again"),
    figures={"ready_by_turn": PayoffsCast(2)},
)


# --- What the adapter sends ---


def test_a_request_is_the_declaration_the_cards_and_the_deals_as_written():
    # Not reached end to end: the command line sends the three decks alone, whose
    # tables hold no entry of every kind, no null and no card without an entry.
    metadata = {
        "Plains": {"type_line": "Basic Land — Plains", "mana_cost": "", "cmc": 0.0, "oracle_text": "({T}: Add {W}.)",
                   "colors": [], "usd": 0.1},
        "Two-faced": {"type_line": "Instant // Land", "mana_cost": "{1}{W}", "cmc": 2, "colors": ["W"],
                      "oracle_text": None, "layout": "modal_dfc",
                      "back_face": {"type_line": "Land", "oracle_text": "{T}: Add {W}."}},
        "Bare": {"type_line": "Sorcery"},
        "Not in the deck": {"type_line": "Sorcery"},
    }
    chunks = [wire.Chunk(games=2, deals=wire.Given(orders=[[4, 3, 2, 1, 0]])),
              wire.Chunk(games=3, deals=wire.Seeded(seed=7))]
    request = wire.build_request(ManaEngine(DECK), ["Plains", "Two-faced", "Unknown", "Bare", "Plains"], metadata,
                                 chunks, "per_game")
    land = {"types": "", "castable": False}
    assert json.loads(wire.encode(request)) == {
        "mode": "per_game",
        "deck": {
            "deck_id": "anvil-chorus", "colours": "WR", "commander_cost": "{3}{W}",
            "rules": {"most_lands": 5, "searches_a_turn": 1, "searches_are_spells": True},
            "lands": [
                {**land, "name": "Plains", "makes": "W", "rank": 3, "entry": {"kind": "untapped"},
                 "types": "Basic Plains"},
                {**land, "name": "Late Land", "makes": "C", "rank": -1, "entry": {"kind": "tapped"}, "castable": True},
                {**land, "name": "Castle", "makes": "WR", "rank": 0,
                 "entry": {"kind": "needs_land", "types": "Plains", "count": 2}},
                {**land, "name": "Third", "makes": "W", "rank": 0, "entry": {"kind": "needs_other_lands", "count": 2}},
                {**land, "name": "Early", "makes": "R", "rank": 0,
                 "entry": {"kind": "at_most_other_lands", "count": 1}}],
            "rocks": [{"name": "Sol Ring", "cost": "{1}", "makes": "C C"},
                      {"name": "Arcane Signet", "cost": "{2}", "makes": "WR"}],
            "searches": [{"name": "Map", "finds": "Basic Plains", "goes": ["hand", "wait", "tapped", "battlefield"]}],
            "creatures": [{"name": "Elf", "makes": "R"}],
            "casts_commander": True,
            "payoffs": ["Win", "Again"],
            "figures": [{"name": "ready_by_turn", "least": 2}],
        },
        "cards": [
            {"name": "Plains", "type_line": "Basic Land — Plains", "mana_cost": "", "cmc": 0.0,
             "oracle_text": "({T}: Add {W}.)", "colors": [], "layout": None, "back_face": None},
            {"name": "Two-faced", "type_line": "Instant // Land", "mana_cost": "{1}{W}", "cmc": 2.0,
             "oracle_text": None, "colors": ["W"], "layout": "modal_dfc", "back_face": {"type_line": "Land"}},
            {"name": "Bare", "type_line": "Sorcery", "mana_cost": None, "cmc": None, "oracle_text": None,
             "colors": None, "layout": None, "back_face": None}],
        "decklist": ["Plains", "Two-faced", "Unknown", "Bare", "Plains"],
        "chunks": [{"games": 2, "deals": {"kind": "given", "orders": [[4, 3, 2, 1, 0]]}},
                   {"games": 3, "deals": {"kind": "seeded", "seed": 7}}],
    }
    assert '"cmc":2.0,' in wire.encode(request)     # a whole mana value too is written as a float


def test_a_deal_is_the_positions_of_the_library_s_cards():
    # Not reached end to end: a record does not show which of two copies was
    # dealt, and Python records no library of other cards than the deck's.
    # The two copies of A stand at 0 and 2, B at 1.
    assert wire.given(["A", "B", "A"], [["A", "A", "B"], ["B", "A", "A"]]).orders == [[0, 2, 1], [1, 0, 2]]
    with pytest.raises(ValueError, match="does not hold the decklist's cards"):
        wire.given(["A", "B", "A"], [["A", "B", "B"]])


@pytest.mark.parametrize("seeded", [True, False])
def test_the_command_line_prints_a_request(seeded, monkeypatch, capsys):
    # The exporter seeds chunk 3 with 0xDEC1115 + 3 = 233574680.
    monkeypatch.setattr(sys, "argv", ["wire.py", "--deck", "zada-hedron-grinder", "--chunk", "3", "--games", "2",
                                      "--mode", "per_game", *["--seeded"] * seeded])
    wire.main()
    request = json.loads(capsys.readouterr().out)
    assert (request["mode"], request["deck"]["deck_id"], len(request["decklist"])) == (
        "per_game", "zada-hedron-grinder", 99)
    [chunk] = request["chunks"]
    if seeded:
        assert chunk == {"games": 2, "deals": {"kind": "seeded", "seed": 233574680}}
    else:
        assert (chunk["games"], chunk["deals"]["kind"]) == (2, "given")
        assert 2 <= len(chunk["deals"]["orders"]) <= 6      # one to three deals a game
        assert all(sorted(order) == list(range(99)) for order in chunk["deals"]["orders"])


@pytest.mark.parametrize("chunk", ["-1", "16"])
def test_the_command_line_takes_the_exporter_s_chunks_alone(chunk):
    done = subprocess.run([sys.executable, wire.__file__, "--deck", "anvil-chorus", "--chunk", chunk, "--games", "1",
                           "--mode", "chunk", "--seeded"], capture_output=True, text=True)
    assert (done.returncode, done.stdout) == (2, "")
    assert f"argument --chunk: the exporter's chunks are 0 to 15, not {chunk}" in done.stderr


# --- What the adapter refuses ---


def request_for(deck, metadata=None):
    return wire.build_request(ManaEngine(deck), ["Plains"], metadata or {}, [], "chunk")


def test_a_fourth_deck_is_refused():
    # Not reached end to end: the command line itself takes no fourth deck.
    # The same declaration under another deck's id: the id alone is refused.
    with pytest.raises(ValueError, match="tidal-legion: the port plays anvil-chorus, "):
        request_for(replace(DECK, deck_id="tidal-legion"))


def with_card(table, name, card):
    return {table: {**getattr(DECK, table), name: card}}


# Not reached end to end: the command line sends the three decks' declarations,
# all of which the port plays.
PLAINS, SOL_RING, MAP = DECK.lands["Plains"], DECK.rocks["Sol Ring"], DECK.searches["Map"]
ELF = DECK.creatures["Elf"]


@pytest.mark.parametrize("changed, message", [
    ({"commander": "Fíli the Pathfinder"}, "anvil-chorus: commander='Fíli the Pathfinder'"),
    ({"discounted": "Dwarf"}, "anvil-chorus: discounted='Dwarf'"),
    ({"deploys": "Dwarf"}, "anvil-chorus: deploys='Dwarf'"),
    ({"cast_order": ("Elf", "Map", "Sol Ring", "Arcane Signet")}, r"anvil-chorus: cast_order=\('Elf'"),
    ({"figures": {"top_by_turn": Figure.CREATURE_ON_TOP}}, "top_by_turn: Figure.CREATURE_ON_TOP"),
    (with_card("lands", "Plains", replace(PLAINS, published=Category.SPELLS)), "Plains: published="),
    (with_card("lands", "Plains", replace(PLAINS, creature=True)), "Plains: creature=True"),
    (with_card("lands", "Plains", replace(PLAINS, entry=FromTurn(3))), r"Plains: FromTurn\(turn=3\)"),
    (with_card("lands", "Plains", replace(PLAINS, makes="W W")), "Plains: makes='W W'"),
    (with_card("lands", "Copy", Land(Copies(), 0)), r"Copy: makes=Copies\(\)"),
    (with_card("lands", "Heath", Fetch("Plains", 0)), "Heath: Fetch"),
    (with_card("rocks", "Sol Ring", replace(SOL_RING, tapped=True)), "Sol Ring: tapped=True"),
    (with_card("rocks", "Sol Ring", replace(SOL_RING, keeps=False)), "Sol Ring: keeps=False"),
    (with_card("rocks", "Arcane Signet", Signet("{2}", "WR")), "Arcane Signet: Signet"),
    (with_card("searches", "Map", replace(MAP, choice=ScarcestColour(()))), "Map: choice=ScarcestColour"),
    (with_card("creatures", "Elf", replace(ELF, castable=False)), "Elf: castable=False"),
    (with_card("creatures", "Elf", CreatureColours()), "Elf: CreatureColours"),
])
def test_a_declaration_the_port_does_not_play_is_refused(changed, message):
    with pytest.raises(ValueError, match=f"{message}.* is not played by the port"):
        request_for(replace(DECK, **changed))


@pytest.mark.parametrize("key", ["cmc", "colors", "back_face"])
def test_a_null_the_engine_does_not_read_as_missing_is_refused(key):
    # Not reached end to end: the repository's card data holds no such null.
    with pytest.raises(ValueError, match=f"Plains: {key} is null"):
        request_for(DECK, {"Plains": {"type_line": "Basic Land — Plains", key: None}})


# --- What the adapter reads back ---

# A white deck with one figure and no rock, search or creature, and two chunks
# of two games: the answers below are for it.
TURNS = [str(turn) for turn in range(1, 11)]
TIMED = "chunk 0 loop_ns 1200\nchunk 1 loop_ns 34\n"
WHITE = replace(DECK, colours="W", lands={"Plains": PLAINS}, rocks={}, searches={}, creatures={})


def turns(*values) -> dict:
    return dict(zip(TURNS, values, strict=True))


FROM_4 = turns(0, 0, 0, 1, 1, 1, 1, 1, 1, 1)


def white_request(mode, deck=WHITE):
    chunk = wire.Chunk(games=2, deals=wire.Seeded(seed=1))
    return wire.build_request(ManaEngine(deck), ["Plains"], {}, [chunk, chunk], mode)


def answer(**changed) -> dict:
    """A record of two games as the binary writes it for the mode "chunk": the
    commander payable from turn 4 in one of them."""
    nothing = {turn: 0 for turn in TURNS}
    return {"mana_by_turn": {turn: [1, 2] for turn in TURNS}, "w_by_turn": {turn: [0, 1] for turn in TURNS},
            "zero_w_by_turn": {turn: 1 for turn in TURNS}, "hand_land_counts": {"3": 1, "5": 1},
            "mulligan_attempts": {"0": 2}, "commander_castable_turn": [4], "commander_by_turn": FROM_4,
            "castable_spell_by_turn": nothing, "curve_out_games": 0, "tapped_land_turns": {"1": 0, "2": 1},
            "ready_by_turn": nothing, **changed}


def answered(*chunks) -> str:
    return json.dumps({"chunks": chunks})


WHOLE = answered([answer()], [answer()])


def without(table: dict, key: str) -> dict:
    return {name: value for name, value in table.items() if name != key}


COUNTS = {turn: 0 for turn in TURNS}
LISTS = {turn: [1, 2] for turn in TURNS}


# Not reached end to end: the binary writes no answer that breaks the contract.
@pytest.mark.parametrize("stdout, stderr, message", [
    pytest.param(WHOLE, "chunk 0 loop_ns 1\n", "one line for each of 2 chunks", id="a-chunk-not-timed"),
    pytest.param(WHOLE, "chunk 0 loop_ns 1\nchunk 0 loop_ns 1\n", "one line for each", id="a-chunk-timed-twice"),
    pytest.param(WHOLE, "chunk 1 loop_ns 1\nchunk 0 loop_ns 1\n", "one line for each", id="timed-out-of-order"),
    pytest.param(WHOLE, TIMED + "chunk 2 loop_ns 1\n", "one line for each", id="a-chunk-too-many-timed"),
    pytest.param(WHOLE, "a warning\n" + TIMED, "one line for each", id="another-line-before"),
    pytest.param(WHOLE, TIMED + "a warning\n", "one line for each", id="another-line-after"),
    pytest.param("[]", TIMED, "the one key 'chunks'", id="no-object"),
    pytest.param('{"chunks":[],"more":1}', TIMED, "the one key 'chunks'", id="another-key-of-the-response"),
    pytest.param(answered([answer()]), TIMED, "does not hold 2 chunks", id="a-chunk-missing"),
    pytest.param(answered([answer()], []), TIMED, "chunk 1 does not hold 1 records", id="a-record-missing"),
    pytest.param(answered([answer()] * 2, [answer()]), TIMED, "chunk 0 does not hold 1 records", id="a-record-over"),
    pytest.param(answered([answer()], [7]), TIMED, "not an object of the keys", id="a-record-no-object"),
    pytest.param(answered([answer(surplus=1)], [answer()]), TIMED, "not an object of the keys", id="key-over"),
    pytest.param(answered([without(answer(), "w_by_turn")], [answer()]), TIMED, "not an object of the keys",
                 id="key-missing"),
    pytest.param(WHOLE.replace('"2": 1', '"2": 1, "2": 1'), TIMED, "a key is there twice", id="a-turn-twice"),
    *(pytest.param(answered([answer()], [answer(**{key: value})]), TIMED, f"{key} is not what a record of 2 games",
                   id=f"{key}-{fault}") for key, fault, value in [
        ("commander_by_turn", "turn-01", {**without(COUNTS, "1"), "01": 0}),
        ("commander_by_turn", "turn-01-beside-1", {**COUNTS, "01": 0}),
        ("commander_by_turn", "turn-missing", without(COUNTS, "10")),
        ("commander_by_turn", "turn-over", {**COUNTS, "11": 0}),
        ("commander_by_turn", "no-object", [0] * 10),
        ("commander_by_turn", "a-fraction", {**COUNTS, "4": 1.0}),
        ("commander_by_turn", "a-truth", {**COUNTS, "4": True}),
        ("commander_by_turn", "below-nothing", {**COUNTS, "4": -1}),
        ("commander_by_turn", "above-the-games", {**FROM_4, "10": 3}),
        ("zero_w_by_turn", "above-the-games", {**COUNTS, "4": 3}),
        ("castable_spell_by_turn", "above-the-games", {**COUNTS, "4": 3}),
        ("ready_by_turn", "above-the-games", {**COUNTS, "10": 3}),
        ("tapped_land_turns", "above-the-games", {"1": 0, "2": 3}),
        ("tapped_land_turns", "turn-over", {"1": 0, "2": 1, "3": 0}),
        ("mana_by_turn", "a-game-missing", {**LISTS, "7": [1]}),
        ("mana_by_turn", "a-game-over", {**LISTS, "7": [1, 2, 3]}),
        ("mana_by_turn", "a-number", {**LISTS, "7": 1}),
        ("mana_by_turn", "a-text", {**LISTS, "7": [1, "2"]}),
        ("mana_by_turn", "below-nothing", {**LISTS, "7": [1, -1]}),
        ("w_by_turn", "below-nothing", {**LISTS, "7": [1, -1]}),
        ("w_by_turn", "a-game-over", {**LISTS, "7": [1, 2, 3]}),
        ("hand_land_counts", "number-03", {"03": 2}),
        ("hand_land_counts", "no-number", {"three": 2}),
        ("hand_land_counts", "no-object", [2]),
        ("hand_land_counts", "a-game-missing", {"3": 1}),
        ("hand_land_counts", "a-game-over", {"3": 1, "5": 2}),
        ("hand_land_counts", "counted-never", {"3": 2, "4": 0}),
        ("hand_land_counts", "counted-below-nothing", {"3": 2, "4": 1, "5": -1}),
        ("hand_land_counts", "seven-where-six-are-kept", {"3": 1, "7": 1}),
        ("mulligan_attempts", "a-text", {"0": "2"}),
        ("mulligan_attempts", "a-game-missing", {"0": 1}),
        ("mulligan_attempts", "counted-never", {"0": 2, "1": 0}),
        ("mulligan_attempts", "a-third", {"0": 1, "3": 1}),
        ("commander_castable_turn", "a-game-over", [1, 2, 3]),
        ("commander_castable_turn", "a-fraction", [4.0]),
        ("commander_castable_turn", "turn-0", [0]),
        ("commander_castable_turn", "turn-11", [11]),
        ("curve_out_games", "a-text", "0"),
        ("curve_out_games", "below-nothing", -1),
        ("curve_out_games", "above-the-games", 3),
        ("curve_out_games", "null", None)]),
    *(pytest.param(answered([answer()], [answer(**changed)]), TIMED, f"{key} does not agree with the rest",
                   id=f"{key}-{fault}") for key, fault, changed in [
        # The answer's w_by_turn holds one 0 a turn.
        ("zero_w_by_turn", "no-game-where-one-has-0", {"zero_w_by_turn": {**{turn: 1 for turn in TURNS}, "7": 0}}),
        # Payable from turn 4 in one game, and from no other turn.
        ("commander_by_turn", "a-turn-late", {"commander_by_turn": {**FROM_4, "4": 0}}),
        ("commander_by_turn", "a-game-never-payable", {"commander_castable_turn": []}),
        # A curve is a castable spell on each of turns 1 to 4. First no game has
        # one on turn 3; then one game alone misses one, on turn 2, so the
        # other curves out.
        ("curve_out_games", "a-turn-without", {
            "castable_spell_by_turn": turns(2, 2, 0, 2, 0, 0, 0, 0, 0, 0), "curve_out_games": 1}),
        ("curve_out_games", "a-game-left-out", {
            "castable_spell_by_turn": turns(2, 1, 2, 2, 0, 0, 0, 0, 0, 0), "curve_out_games": 0}),
        ("ready_by_turn", "falls", {"ready_by_turn": turns(0, 0, 0, 0, 2, 1, 2, 2, 2, 2)})]),
])
def test_an_answer_that_breaks_the_contract_is_refused(stdout, stderr, message):
    with pytest.raises(ValueError, match=message):
        run.decoded(stdout, stderr, 0, white_request("chunk"))


def test_the_answer_the_cases_above_break_is_read():
    # Not reached end to end as such: it shows that each case above is refused
    # for its own fault.
    [[first], [second]], loop_ns = run.decoded(WHOLE, TIMED, 0, white_request("chunk"))
    assert first == second and loop_ns == [1200, 34]
    assert (first["hand_land_counts"], first["mana_by_turn"][10]) == (Counter({3: 1, 5: 1}), [1, 2])
    # The same answer where a record a game was asked for.
    with pytest.raises(ValueError, match="chunk 0 does not hold 2 records"):
        run.decoded(WHOLE, TIMED, 0, white_request("per_game"))


def test_an_answer_at_the_ends_of_every_range_is_read():
    # Not reached end to end: no request asks for a given record. Both games curve
    # out, one pays for the commander on turn 1 and the other on turn 10, and a
    # seven of lands is kept where the deck keeps one.
    ends = answer(w_by_turn={turn: [0, 0] for turn in TURNS}, zero_w_by_turn={turn: 2 for turn in TURNS},
                  hand_land_counts={"0": 1, "7": 1}, mulligan_attempts={"0": 1, "2": 1},
                  commander_castable_turn=[10, 1], commander_by_turn=turns(1, 1, 1, 1, 1, 1, 1, 1, 1, 2),
                  castable_spell_by_turn={turn: 2 for turn in TURNS}, curve_out_games=2,
                  tapped_land_turns={"1": 2, "2": 0}, ready_by_turn=turns(0, 0, 0, 0, 0, 0, 0, 0, 1, 2))
    deck = replace(WHITE, rules=replace(WHITE.rules, most_lands=7))
    [[first], _], _ = run.decoded(answered([ends], [ends]), TIMED, 0, white_request("chunk", deck))
    assert (first["hand_land_counts"], first["commander_by_turn"][10]) == (Counter({0: 1, 7: 1}), 2)


# --- What the binary refuses ---

# Two Plains and twelve Swords, one game, dealt in the decklist's order: no
# mana source among the seven on top, so three deals, the last one kept.
SWORDS = "Swords to Plowshares"
DECKLIST = ["Plains"] * 2 + [SWORDS] * 12
ORDER = list(range(14))
CARDS = {"Plains": {"type_line": "Basic Land — Plains", "mana_cost": "", "cmc": 0.0},
         SWORDS: {"type_line": "Instant", "mana_cost": "{W}", "cmc": 1.0}}


def request(orders=(ORDER,) * 3, cards=CARDS):
    chunk = wire.Chunk(games=1, deals=wire.Given(orders=list(orders)))
    return wire.build_request(ManaEngine(DECK), DECKLIST, cards, [chunk], "chunk")


def surplus(value):
    return SimpleNamespace(**vars(value), surplus=1)


def lacking(value, key):
    return SimpleNamespace(**{name: held for name, held in vars(value).items() if name != key})


def with_land(land):
    whole = request()
    return replace(whole, deck=replace(whole.deck, lands=[land, *whole.deck.lands[1:]]))


def with_first_card(card):
    whole = request()
    return replace(whole, cards=[card, *whole.cards[1:]])


FIRST_LAND, FIRST_CARD = request().deck.lands[0], request().cards[0]


def by_turn(*values):
    return dict(zip(range(1, 11), values, strict=True))


def test_the_binary_s_answer_is_read_in_python_s_shape(label):
    # Two chunks of one game. The first is the request that the cases below
    # break: no source in either seven, so the third is kept, a Swords goes to
    # the bottom, and the draws are five Swords, the two Plains (turns 6 and 7)
    # and a Swords; then the library is empty.
    # The second deals the two Plains on top: a seven of two sources is kept.
    # {W} pays for a Swords as soon as a Plains is out; no turn casts one, and
    # {3}{W} is never paid.
    played = request()
    kept = wire.Chunk(games=1, deals=wire.Given(orders=[ORDER[::-1]]))
    [[first], [second]], loop_ns = run.run_blood(replace(played, chunks=[*played.chunks, kept]), label)
    never = {"r_by_turn": by_turn(*[[0]] * 10), "zero_r_by_turn": by_turn(*[1] * 10), "commander_castable_turn": [],
             "commander_by_turn": by_turn(*[0] * 10), "tapped_land_turns": {1: 0, 2: 0},
             "ready_by_turn": by_turn(*[0] * 10)}
    late = by_turn(*[[0]] * 5, [1], *[[2]] * 4)
    assert first == {
        **never, "mana_by_turn": late, "w_by_turn": late, "zero_w_by_turn": by_turn(*[1] * 5, *[0] * 5),
        "hand_land_counts": {0: 1}, "mulligan_attempts": {2: 1},
        "castable_spell_by_turn": by_turn(*[0] * 5, *[1] * 5), "curve_out_games": 0}
    early = by_turn([1], *[[2]] * 9)
    assert second == {
        **never, "mana_by_turn": early, "w_by_turn": early, "zero_w_by_turn": by_turn(*[0] * 10),
        "hand_land_counts": {2: 1}, "mulligan_attempts": {0: 1}, "castable_spell_by_turn": by_turn(*[1] * 10),
        "curve_out_games": 1}
    assert [type(first[key]) for key in ("hand_land_counts", "mulligan_attempts", "mana_by_turn")] == [
        Counter, Counter, dict]
    assert len(loop_ns) == 2 and all(0 < ns < 60e9 for ns in loop_ns)


@pytest.mark.parametrize("broken, message", [
    pytest.param(surplus(request()), "surplus", id="unknown-field"),
    pytest.param(with_land(surplus(FIRST_LAND)), "surplus", id="unknown-field-of-a-land"),
    pytest.param(with_land(replace(FIRST_LAND, entry=surplus(FIRST_LAND.entry))), "surplus",
                 id="unknown-field-of-an-entry-rule"),
    pytest.param(with_first_card(surplus(FIRST_CARD)), "surplus", id="unknown-field-of-a-card"),
    pytest.param(lacking(request(), "mode"), "mode", id="missing-field"),
    pytest.param(with_land(lacking(FIRST_LAND, "rank")), "rank", id="missing-field-of-a-land"),
    pytest.param(replace(request(), cards=[FIRST_CARD, *request().cards]), "Plains", id="card-twice"),
    pytest.param(request([[*range(13), 14]] * 3), "deal", id="position-out-of-range"),
    pytest.param(request([[*range(13), 0]] * 3), "deal", id="position-twice"),
    pytest.param(request([[*range(13)]] * 3), "deal", id="position-left-out"),
    pytest.param(request([ORDER] * 4), "deal", id="deal-left-unused"),
    pytest.param(request([ORDER] * 2), "deal", id="deal-missing"),
    pytest.param(request(cards={"Plains": CARDS["Plains"]}), SWORDS, id="card-without-an-entry"),
])
def test_the_binary_refuses(broken, message, label):
    with pytest.raises(run.BloodError) as refused:
        run.run_blood(broken, label)
    assert refused.value.returncode == run.REFUSED
    assert message in refused.value.message.splitlines()[-1]


# Built before the checks below, and kept as built: they play each of these
# requests.
UNCHECKED = {"stage1", "lto", "ids", "buffers"}


def refusal(broken, label) -> str | None:
    """The binary's message; nothing of one built before the checks."""
    done = run.answered(broken, label)
    if label in UNCHECKED:
        assert done.returncode == 0
        return None
    assert (done.returncode, done.stdout) == (run.REFUSED, "")
    return done.stderr


def with_first(table, **changed):
    whole = request()
    first, *others = getattr(whole.deck, table)
    return replace(whole, deck=replace(whole.deck, **{table: [replace(first, **changed), *others]}))


# Python's declaration refuses each request below (``ManaDeck.__post_init__`` of
# mana_engine_lib.py), so it is written into the wire's.


@pytest.mark.parametrize("makes", [
    pytest.param("CC", id="colourless-twice"),      # 64 if summed: the mark of mana that is all of one colour
    pytest.param("WW", id="white-twice"),           # 2 if summed: blue
    pytest.param("C RWR", id="in-the-second-mana"),
    pytest.param("CW", id="colourless-or-white"),
    pytest.param("RC", id="red-or-colourless"),
    pytest.param("G", id="a-colour-outside-the-deck-s"),
    pytest.param("WG", id="one-of-two-outside-the-deck-s"),
    pytest.param("", id="nothing"),
    pytest.param("  ", id="blanks"),
])
@pytest.mark.parametrize("table", ["lands", "rocks", "creatures"])
def test_the_binary_refuses_what_is_no_mana_of_the_deck(table, makes, label):
    # ``ManaDeck.reads_mana``.
    message = refusal(with_first(table, makes=makes), label)
    assert message in (None, f'makes: "{makes}" is no mana\n')


@pytest.mark.parametrize("makes", ["W R", "C C C"])
def test_the_binary_refuses_a_land_of_more_than_one_mana(makes, label):
    # Python plays a land of two mana, and of no more; the adapter sends neither.
    message = refusal(with_first("lands", makes=makes), label)
    assert message in (None, f'makes: "{makes}" is more than one mana\n')


@pytest.mark.parametrize("colours", [
    pytest.param("WRW", id="white-twice"),
    pytest.param("WRR", id="red-twice-in-a-row"),
    pytest.param("RW", id="in-another-order"),
    pytest.param("", id="none"),
])
def test_the_binary_refuses_colours_that_are_no_list_in_order(colours, label):
    # No coloured symbol stands in the costs, which a deck of no colours could
    # not read.
    whole = request(cards={**CARDS, SWORDS: {**CARDS[SWORDS], "mana_cost": "{1}"}})
    message = refusal(replace(whole, deck=replace(whole.deck, colours=colours, commander_cost="{4}")), label)
    assert message in (None, f'colours: "{colours}" is no list of colours in the order WUBRG\n')


COSTS = [
    pytest.param("", "is no mana cost", id="nothing"),
    pytest.param("3W", "is no mana cost", id="no-braces"),
    pytest.param("{3} {W}", "is no mana cost", id="a-blank-between"),
    pytest.param("{3}{W", "is no mana cost", id="a-brace-left-open"),
    pytest.param("{W} // {R}", "is no mana cost", id="two-halves"),
    pytest.param("{W//R}", "is no mana cost", id="two-halves-in-a-symbol"),
    pytest.param("{X}{W}", "is no mana cost", id="x"),
    pytest.param("{G/U}", "holds a hybrid symbol of which neither colour is the deck's", id="a-hybrid-of-other-colours"),
]


@pytest.mark.parametrize("cost, message", COSTS)
@pytest.mark.parametrize("field", ["commander", "rock"])
def test_the_binary_refuses_a_declared_cost_that_is_none_of_the_deck_s(field, cost, message, label):
    # ``ManaDeck.check_typed_cost``.
    if field == "commander":
        broken = request()
        broken = replace(broken, deck=replace(broken.deck, commander_cost=cost))
    else:
        broken = with_first("rocks", cost=cost)
    assert refusal(broken, label) in (None, f'cost: "{cost}" {message}\n')


@pytest.mark.parametrize("name", [
    "w_by_turn", "zero_r_by_turn", "mana_by_turn", "hand_land_counts", "mulligan_attempts", "commander_castable_turn",
    "commander_by_turn", "castable_spell_by_turn", "curve_out_games", "tapped_land_turns"])
def test_the_binary_refuses_a_figure_named_as_a_key_of_every_record(name, label):
    # ``standard_record``, whose keys hold the deck's colours. The binaries before
    # write the key twice, which the adapter refuses to read.
    message = refusal(with_first("figures", name=name), label)
    assert message in (None, f"figures: {name} is a key of every record of the deck\n")
