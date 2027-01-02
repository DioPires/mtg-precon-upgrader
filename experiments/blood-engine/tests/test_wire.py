"""The wire contract of the mana engine (adapter/wire.py), without a binary and without the engine that it was written
for: what the adapter sends and refuses, and how it reads a binary's answer.

    uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_wire.py

How a whole declaration is carried needs the engine at commit 867d9008 (``deck_of`` reads its ``rules`` and a land's
``rank``, which a deck of this checkout has not), and what a binary refuses needs the binary: those tests run at the
head of the old branch (bench/old_suite.py). Here ``DECLARED`` is one already carried, in the contract's own words, and
is written as it is sent. Two tests go through ``build_request``, which always asks for a whole declaration, and so
through what ``decks`` puts in the place of ``deck_of`` (mana_stand_in.py): that of the command line, and that of which
cards a request has.
"""

import json
import subprocess
import sys
from collections import Counter
from dataclasses import replace

import pytest

import mana_stand_in
import run
import wire
from mana_engine_lib import (
    Category, Copies, Creature, CreatureColours, Fetch, Figure, Goes, Land, LandSearch, ManaDeck, ManaEngine,
    NeedsInHand, Rock, Tapped)


@pytest.fixture
def decks(monkeypatch) -> None:
    mana_stand_in.installed(monkeypatch.setattr, monkeypatch.setitem)


# --- What the adapter sends ---

# A part of each kind, and an entry of each.
DECLARED = wire.ManaDeck(
    deck_id="anvil-chorus", colours="WR", commander_cost="{3}{W}",
    rules=wire.Rules(most_lands=5, searches_a_turn=1, searches_are_spells=True),
    lands=[wire.Land(name="Plains", makes="W", rank=3, entry=wire.Untapped(), types="Basic Plains", castable=False),
           wire.Land(name="Late Land", makes="C", rank=-1, entry=wire.Tapped(), types="", castable=True),
           wire.Land(name="Castle", makes="WR", rank=0, entry=wire.NeedsLand(types="Plains", count=2), types="",
                     castable=False),
           wire.Land(name="Third", makes="W", rank=0, entry=wire.NeedsOtherLands(count=2), types="", castable=False),
           wire.Land(name="Early", makes="R", rank=0, entry=wire.AtMostOtherLands(count=1), types="", castable=False)],
    rocks=[wire.Rock(name="Sol Ring", cost="{1}", makes="C C"),
           wire.Rock(name="Arcane Signet", cost="{2}", makes="WR")],
    searches=[wire.LandSearch(name="Map", finds="Basic Plains", goes=["hand", "wait", "tapped", "battlefield"])],
    creatures=[wire.Creature(name="Elf", makes="R")], casts_commander=True, payoffs=("Win", "Again"),
    figures=[wire.PayoffsCast(name="ready_by_turn", least=2)])


def test_a_request_is_written_as_the_contract_has_it():
    # Not reached end to end: the command line sends three decks alone, whose tables hold no entry of every kind, no
    # null and no card without an entry.
    nothing = dict.fromkeys(("mana_cost", "cmc", "oracle_text", "colors", "layout", "back_face"))
    request = wire.Request(
        mode="per_game", deck=DECLARED, decklist=["Plains", "Two-faced", "Unknown", "Bare", "Plains"],
        cards=[wire.Card(name="Plains", type_line="Basic Land — Plains", mana_cost="", cmc=0.0,
                         oracle_text='"Plains"', colors=[], layout=None, back_face=None),
               wire.Card(name="Two-faced", type_line="Instant // Land", mana_cost="{1}{W}", cmc=2.0, oracle_text=None,
                         colors=["W"], layout="modal_dfc", back_face=wire.BackFace(type_line="Land")),
               wire.Card(name="Bare", type_line="Sorcery", **nothing)],
        chunks=[wire.Chunk(games=2, deals=wire.Given(orders=[[4, 3, 2, 1, 0]])),
                wire.Chunk(games=3, deals=wire.Seeded(seed=7))])
    # A dataclass is an object with its fields in the order that wire.py has them; no blank, and no letter escaped.
    assert wire.encode(request) == (
        '{"mode":"per_game",'
        '"deck":{"deck_id":"anvil-chorus","colours":"WR","commander_cost":"{3}{W}",'
        '"rules":{"most_lands":5,"searches_a_turn":1,"searches_are_spells":true},'
        '"lands":['
        '{"name":"Plains","makes":"W","rank":3,"entry":{"kind":"untapped"},"types":"Basic Plains","castable":false},'
        '{"name":"Late Land","makes":"C","rank":-1,"entry":{"kind":"tapped"},"types":"","castable":true},'
        '{"name":"Castle","makes":"WR","rank":0,"entry":{"kind":"needs_land","types":"Plains","count":2},"types":"",'
        '"castable":false},'
        '{"name":"Third","makes":"W","rank":0,"entry":{"kind":"needs_other_lands","count":2},"types":"",'
        '"castable":false},'
        '{"name":"Early","makes":"R","rank":0,"entry":{"kind":"at_most_other_lands","count":1},"types":"",'
        '"castable":false}],'
        '"rocks":[{"name":"Sol Ring","cost":"{1}","makes":"C C"},{"name":"Arcane Signet","cost":"{2}","makes":"WR"}],'
        '"searches":[{"name":"Map","finds":"Basic Plains","goes":["hand","wait","tapped","battlefield"]}],'
        '"creatures":[{"name":"Elf","makes":"R"}],"casts_commander":true,"payoffs":["Win","Again"],'
        '"figures":[{"name":"ready_by_turn","least":2}]},'
        '"cards":['
        '{"name":"Plains","type_line":"Basic Land — Plains","mana_cost":"","cmc":0.0,"oracle_text":"\\"Plains\\"",'
        '"colors":[],"layout":null,"back_face":null},'
        '{"name":"Two-faced","type_line":"Instant // Land","mana_cost":"{1}{W}","cmc":2.0,"oracle_text":null,'
        '"colors":["W"],"layout":"modal_dfc","back_face":{"type_line":"Land"}},'
        '{"name":"Bare","type_line":"Sorcery","mana_cost":null,"cmc":null,"oracle_text":null,"colors":null,'
        '"layout":null,"back_face":null}],'
        '"decklist":["Plains","Two-faced","Unknown","Bare","Plains"],'
        '"chunks":[{"games":2,"deals":{"kind":"given","orders":[[4,3,2,1,0]]}},'
        '{"games":3,"deals":{"kind":"seeded","seed":7}}]}')


def test_a_card_is_its_entry_in_the_card_data():
    # Not reached end to end, as above.
    found = wire.card_of("Two-faced", {
        "type_line": "Instant // Land", "mana_cost": "{1}{W}", "cmc": 2, "colors": ["W"], "oracle_text": None,
        "layout": "modal_dfc", "back_face": {"type_line": "Land", "oracle_text": "{T}: Add {W}."}, "usd": 0.1})
    assert found == wire.Card(name="Two-faced", type_line="Instant // Land", mana_cost="{1}{W}", cmc=2.0,
                              oracle_text=None, colors=["W"], layout="modal_dfc",
                              back_face=wire.BackFace(type_line="Land"))
    assert type(found.cmc) is float         # a whole mana value too
    assert wire.card_of("Bare", {"type_line": "Sorcery"}) == wire.Card(
        name="Bare", type_line="Sorcery", mana_cost=None, cmc=None, oracle_text=None, colors=None, layout=None,
        back_face=None)


@pytest.mark.usefixtures("decks")
def test_the_cards_of_a_request_are_those_of_the_decklist_that_the_card_data_has():
    request = wire.build_request(
        run.load("anvil-chorus")[0], ["Plains", "Unknown", "Bare", "Plains"],
        {name: {"type_line": "Sorcery"} for name in ("Not in the deck", "Bare", "Plains")}, [], "per_game")
    assert [card.name for card in request.cards] == ["Plains", "Bare"]
    assert request.decklist == ["Plains", "Unknown", "Bare", "Plains"]


def test_a_deal_is_the_positions_of_the_library_s_cards():
    # Not reached end to end: a record does not show which of two copies was
    # dealt, and Python records no library of other cards than the deck's.
    # The two copies of A stand at 0 and 2, B at 1.
    assert wire.given(["A", "B", "A"], [["A", "A", "B"], ["B", "A", "A"]]).orders == [[0, 2, 1], [1, 0, 2]]
    with pytest.raises(ValueError, match="does not hold the decklist's cards"):
        wire.given(["A", "B", "A"], [["A", "B", "B"]])


@pytest.mark.usefixtures("decks")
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


DECK = ManaDeck(
    deck_id="anvil-chorus", colours="WR", commander_cost="{3}{W}", lands={"Plains": Land("W", types="Basic Plains")},
    rocks={"Sol Ring": Rock("{1}", "C C")}, searches={"Map": LandSearch("Basic Plains", (Goes.HAND,))},
    creatures={"Elf": Creature("R")})


# Not reached end to end: the command line itself takes no fourth deck, and sends the three decks' declarations.
@pytest.mark.parametrize("changed, message", [
    # The same declaration under another deck's id: the id alone is refused.
    ({"deck_id": "tidal-legion"}, "tidal-legion: the port plays anvil-chorus, zada-hedron-grinder, broodfire-hatchery "
                                  "and no other deck"),
    *((changed, f"anvil-chorus: {told}.* is not played by the port") for changed, told in [
        ({"commander": "Fíli the Pathfinder"}, "commander='Fíli the Pathfinder'"),
        ({"discounted": "Dwarf"}, "discounted='Dwarf'"), ({"deploys": "Dwarf"}, "deploys='Dwarf'"),
        ({"cast_order": ("Elf", "Map", "Sol Ring")}, r"cast_order=\('Elf'")])])
def test_a_deck_the_port_does_not_play_is_refused(changed, message):
    with pytest.raises(ValueError, match=message):
        wire.build_request(ManaEngine(replace(DECK, **changed)), ["Plains"], {}, [], "chunk")


PLAINS, SOL_RING, ELF = DECK.lands["Plains"], DECK.rocks["Sol Ring"], DECK.creatures["Elf"]


@pytest.mark.parametrize("refuses, message", [
    (lambda: wire.land_of("Plains", replace(PLAINS, creature=True)), "Plains: creature=True"),
    (lambda: wire.land_of("Plains", replace(PLAINS, makes="W W")), "Plains: makes='W W'"),
    (lambda: wire.land_of("Copy", Land(Copies())), r"Copy: makes=Copies\(\)"),
    (lambda: wire.land_of("Heath", Fetch("Plains")), "Heath: Fetch"),
    (lambda: wire.entry_of("Plains", NeedsInHand("Basic")), "Plains: NeedsInHand"),
    *((lambda changed=changed: wire.carried("Sol Ring", replace(SOL_RING, **changed), Rock, wire.Rock),
       f"Sol Ring: {told}") for changed, told in (
           ({"tapped": True}, "tapped=True"), ({"published": Category.SPELLS}, "published="))),
    (lambda: wire.carried("Elf", CreatureColours(), Creature, wire.Creature), "Elf: CreatureColours"),
    (lambda: wire.carried("top_by_turn", Figure.CREATURE_ON_TOP, wire.engine_lib.PayoffsCast, wire.PayoffsCast),
     "top_by_turn: Figure.CREATURE_ON_TOP"),
])
def test_a_part_of_a_deck_that_the_port_does_not_play_is_refused(refuses, message):
    with pytest.raises(ValueError, match=f"{message}.* is not played by the port"):
        refuses()


def test_the_parts_that_the_port_plays_are_carried():
    # Each by itself: a whole deck of the old engine is read at the old branch's head.
    assert wire.entry_of("Late Land", Tapped()) == wire.Tapped()
    assert wire.carried("Sol Ring", SOL_RING, Rock, wire.Rock) == {"cost": "{1}", "makes": "C C"}
    assert wire.search_of("Map", replace(DECK.searches["Map"], goes=(Goes.HAND, Goes.WAIT, Goes.TAPPED,
                                                                     Goes.BATTLEFIELD))) == wire.LandSearch(
        name="Map", finds="Basic Plains", goes=["hand", "wait", "tapped", "battlefield"])


@pytest.mark.parametrize("key", ["cmc", "colors", "back_face"])
def test_a_null_the_engine_does_not_read_as_missing_is_refused(key):
    # Not reached end to end: the repository's card data holds no such null.
    with pytest.raises(ValueError, match=f"Plains: {key} is null"):
        wire.card_of("Plains", {"type_line": "Basic Land — Plains", key: None})


# --- What the adapter reads back ---

# A white deck with one figure and no rock, search or creature, and two chunks
# of two games: the answers below are for it.
TURNS = [str(turn) for turn in range(1, 11)]
TIMED = "chunk 0 loop_ns 1200\nchunk 1 loop_ns 34\n"
WHITE = wire.ManaDeck(
    deck_id="anvil-chorus", colours="W", commander_cost="{3}{W}",
    rules=wire.Rules(most_lands=5, searches_a_turn=1, searches_are_spells=True),
    lands=[wire.Land(name="Plains", makes="W", rank=3, entry=wire.Untapped(), types="Basic Plains", castable=False)],
    rocks=[], searches=[], creatures=[], casts_commander=True, payoffs=("Win", "Again"),
    figures=[wire.PayoffsCast(name="ready_by_turn", least=2)])


def turns(*values) -> dict:
    return dict(zip(TURNS, values, strict=True))


FROM_4 = turns(0, 0, 0, 1, 1, 1, 1, 1, 1, 1)


def white_request(mode, deck=WHITE):
    chunk = wire.Chunk(games=2, deals=wire.Seeded(seed=1))
    return wire.Request(mode=mode, deck=deck, cards=[], decklist=["Plains"], chunks=[chunk, chunk])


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
