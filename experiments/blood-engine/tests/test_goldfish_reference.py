"""Python's goldfish on given deals, its trace and its way back to the published
figures (adapter/goldfish_reference.py, goldfish_trace.py, goldfish_merge.py).
No Blood binary is run.

    uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_goldfish_reference.py

BLOOD_PARITY_GAMES sets the games a deck, the export's 10,000 at most: only
those are held to the committed figures, fewer to an export of as many run now.

What an end-to-end run cannot reach is said at each test that is none.
"""

import hashlib
import json
import linecache
import os
import random
import subprocess
import sys
from collections import Counter
from collections.abc import Callable
from dataclasses import asdict, fields, replace
from unittest.mock import patch

import pytest

import goldfish_merge
import goldfish_reach
import goldfish_reference
import goldfish_run
import goldfish_trace
import python_baseline
import run
from goldfish_records import EXPORTED, GOLDFISH_GAMES, canon, generator, of_names, published
from goldfish_tables import tables_of
from goldfish_wire import TURN_FIELDS, Dealt, Orders, Seeded, Start, game_fault

exporter = goldfish_reference.exporter
PLAYED = goldfish_run.PLAYS[goldfish_run.BROODFIRE]          # the decks that the port plays
CALLS = ("asked", "match", "refresh_pool", "combo_line_costs", "assembly_tutor_cost")
SEARCHES = [each.name for each in fields(goldfish_trace.Searches)]


def work_of(games: list) -> dict[str, int]:
    """The sums of the games' counts of work."""
    return {**{name: sum(getattr(game.work, name) for game in games) for name in CALLS},
            **{name: sum(getattr(game.work.searches, name) for game in games) for name in SEARCHES}}


@pytest.fixture(scope="module", params=goldfish_reference.DECKS)
def deck(request):
    return goldfish_reference.load(request.param)


@pytest.fixture(scope="module")
def anvil():
    return goldfish_reference.load("anvil-chorus")


def test_the_exports_games_recorded_replayed_and_merged_to_the_published_figures(deck, monkeypatch):
    monkeypatch.setattr(exporter, "GOLDFISH_GAMES", GOLDFISH_GAMES)     # a setting: how many games an export plays
    chunks = goldfish_reference.export_chunks(GOLDFISH_GAMES)
    assert [chunk.seed for chunk in chunks] == [14599011 + chunk for chunk in range(min(GOLDFISH_GAMES, 16))]
    assert sum(chunk.games for chunk in chunks) == GOLDFISH_GAMES
    played, shuffles = [], Counter()
    tables = tables_of(deck.decklist, deck.context, deck.threshold) if deck.deck_id in PLAYED else None
    for chunk in chunks:
        native = exporter._run_goldfish_chunk((deck.decklist, deck.context, chunk.games, deck.threshold, chunk.seed))
        after = generator()
        # Taking the trace and the deals leaves the games and the generator as they were.
        games, orders = goldfish_reference.play(deck, chunk, "digest")
        assert generator() == after
        assert canon(goldfish_merge.chunk_of(games)) == canon(native), f"seed {chunk.seed}"
        # Game by game too: the chunk's results do not say which game gave what.
        plain, untraced = goldfish_reference.play(deck, chunk)
        assert (plain, untraced) == ([replace(game, work=None) for game in games], orders), f"seed {chunk.seed}"
        # The deals alone give the same games, the same questions and the same work.
        again, used = goldfish_reference.play(deck, orders, "digest")
        assert (again, used) == (games, orders), f"seed {chunk.seed}"
        assert generator() == after                             # which no replay draws from
        if tables:      # and what the port may answer is not refused
            assert not {fault for index, game in enumerate(games)
                        if (fault := game_fault(asdict(game), tables, orders, index, "digest"))}
        played.append(games)
        shuffles.update(game.shuffles for game in games)
    expected = published(deck)
    assert json.dumps(goldfish_merge.sections(deck, played)) == expected
    if GOLDFISH_GAMES == EXPORTED:      # fewer may not show either
        assert set(shuffles) == {1, 2, 3}
        # The comparison sees one chunk of the sixteen in another's place.
        assert json.dumps(goldfish_merge.sections(deck, [*played[:15], played[14]])) != expected
    print(f"\n{deck.deck_id}: {GOLDFISH_GAMES} games, shuffles a game {dict(sorted(shuffles.items()))}")
    print("  sha256 of the games in play order, each as its answer's JSON:", hashlib.sha256(json.dumps(
        [asdict(game) for chunk in played for game in chunk]).encode()).hexdigest())
    print("  games in which a field is not 0 on some turn:",
          {field: sum(any(turn[place] for turn in game.turns) for chunk in played for game in chunk)
           for place, field in enumerate(TURN_FIELDS)})
    print("  games in which each line is assembled:",
          [sum(game.assembly[line] is not None for chunk in played for game in chunk)
           for line in range(len(deck.context["assemblyLines"]))])
    print("  work a game:", {name: count / GOLDFISH_GAMES
                             for name, count in work_of([game for chunk in played for game in chunk]).items()})


def test_sections_are_of_the_exports_chunks_alone(anvil, monkeypatch):
    # Not reached end to end: every caller plays the export's own chunks.
    monkeypatch.setattr(exporter, "GOLDFISH_GAMES", 32)     # a setting, as above
    games, _ = goldfish_reference.play(anvil, Seeded(seed=1, games=1))
    with pytest.raises(ValueError, match="the export's chunks do not have the games of these"):
        goldfish_merge.sections(anvil, [games] * 16)


# --- The trace ---


def test_the_trace_does_not_depend_on_the_hash_seed():
    # Not reached end to end: one process has one hash seed.
    script = ("import sys; sys.path.insert(0, sys.argv[1])\n"
              "import goldfish_reference as r\n"
              "from goldfish_wire import Seeded\n"
              "for name in r.DECKS: print(r.play(r.load(name), Seeded(seed=7, games=25), 'full')[0])")
    found = [subprocess.run([sys.executable, "-c", script, str(run.EXPERIMENT / "adapter")], check=True,
                            env={**os.environ, "PYTHONHASHSEED": seed}, capture_output=True, text=True).stdout
             for seed in ("0", "12345")]
    assert found[0] == found[1]
    assert found[0].count("Game(") == 75


def mana(colours: str, source: dict | None, **tags):
    found = exporter.ManaAtom(colours)
    for tag, value in {"source": source, **tags}.items():
        setattr(found, tag, value)
    return found


def cost(generic=0, **pips) -> dict:
    return {"generic": generic, **pips}


def test_the_lines_of_a_hand_worked_trace():
    # Not reached end to end: a game's text is only compared with another run's there, and no game of the three decks
    # has a one-shot source, a reserved one and a one-colour one.
    plains, ring, dwarf, petal, lotus = ({"name": name} for name in "ABCDE")
    pool = exporter.GoldfishManaPool([
        mana("W", plains, taps=True), mana("C", ring, taps=True), mana("C", ring, taps=True),
        mana("GW", dwarf, taps=True, order=4), mana("R", None)], turn=3)
    odd = exporter.GoldfishManaPool([
        mana("RUBGW", petal, order=1, once=True), mana("WU", lotus, reserve=True, group=9)],
        turn=4, post_combat=True, lasting_only=True)
    with goldfish_trace.recorded() as recorder:
        recorder.begin()
        assert pool.can_cast(cost(2, W=1))
        # Paid by the Plains and the floating R; the Dwarf's mana still pays the hold {W}, a C the hold {1}.
        left = pool.pay(cost(1, W=1), [[cost(W=1), cost(9)], [cost(1)]])
        assert left.pay(cost(8)) is None
        assert exporter.find_payment(pool, cost(4), [[cost(5)]], strict=False).total == 1       # two tries
        assert not odd.can_cast(cost(1, hybrid=[frozenset("GR"), frozenset("WU")]))
        full = recorder.work(True)
        recorder.begin()
        assert recorder.work(False) == goldfish_trace.Work(
            asked=0, digest=0, match=0, refresh_pool=0, combo_line_costs=0, assembly_tutor_cost=0, questions=None,
            searches=goldfish_trace.Searches(**dict.fromkeys(SEARCHES, 0)))
    start = "3:m:W0t,C1t,C1t,WG2o4t,R-::"
    assert full.questions == [
        f"can {start} 2W yes",
        f"pay {start} 1W 0W/9;1 3:m:C1t,C1t,WG2o4t:0:0",
        "pay 3:m:C1t,C1t,WG2o4t:0:0 8 - no",
        f"pay {start} 4 5 no",
        f"pay {start} 4 - 3:m:WG2o4t:0,1:0,1",
        "can 4:cl:WUBRG3o1x,WU4rg:: 1(RG)(WU) no",
    ]
    assert full.asked == 6
    assert exporter.GoldfishManaPool.can_cast.__name__ == "can_cast"      # put back


def test_a_source_that_left_does_not_give_its_number_to_a_later_one():
    # Not reached end to end for certain: the interpreter gives a freed record's id to the next one made, and the
    # three decks' games may show it or not.
    with goldfish_trace.recorded() as recorder:
        for _ in range(100):
            exporter.GoldfishManaPool([mana("W", {"name": "Plains"})], turn=1).can_cast(cost(2))
        assert recorder.lines == [f"can 1:m:W{number}:: 2 no" for number in range(100)]


def test_the_digest_is_crc_32():
    # Not reached end to end: there Python's digest is only compared with itself.
    assert goldfish_trace.digest_of([]) == 0
    # The published check value of CRC-32 is of "123456789", which no line's end follows; "a\n" is python -c's.
    assert goldfish_trace.zlib.crc32(b"123456789") == 0xCBF43926
    assert goldfish_trace.digest_of(["a", "b"]) == goldfish_trace.zlib.crc32(b"a\nb\n")
    assert goldfish_trace.digest_of(["a", "b"]) != goldfish_trace.digest_of(["b", "a"])


def outcomes(text: str, *which: str, function: str, kind: str = "if", number: int = 0) -> Callable[[list[dict]], int]:
    """How often the condition of this text, the function's first or ``number``-th, had one of these outcomes."""
    def count(sites: list[dict]) -> int:
        site = [site for site in sites if (site["text"], site["function"], site["kind"]) == (text, function, kind)]
        return sum(site[number]["outcomes"][outcome] for outcome in which)
    return count


EITHER, GAME = ("true", "false"), "simulate_goldfish_game"
POWERS = ('any(profiles[permanent["name"]]["printedPower"] >= combat_modifiers["powerGateThreshold"] '
          'for permanent in attackers)')
# The counters of a place inside a function: by a condition that says how often that place is come to.
PLACES = {
    "present_colors_played": outcomes('profile["landCrack"]', *EITHER, function="land_play_score"),
    "present_colors_searched": outcomes("not candidate_indices", "false", function="choose_best_land_index"),
    "crack_target_entry": outcomes("not found", "false", function="crack_target"),
    "open_slot": outcomes('not slot["isCommander"]', *EITHER, function="assembly_tutor_cost", kind="operand"),
    "landfall_maker": outcomes("turn > entry_turn", "true", function=GAME, kind="operand"),
    "untapper": outcomes("hatch_engine is not None", "true", function=GAME, number=1),
    "engine_hold_combat": outcomes('combat_modifiers["paidCombatName"] in board', *EITHER, function=GAME,
                                   kind="operand"),
    "assault_hold_combat": outcomes('combat_modifiers["paidCombatName"] in board', *EITHER, function=GAME,
                                    kind="operand", number=1),
    "commander_out": outcomes("commander_record is not None", *EITHER, function=GAME, kind="operand"),
    "limited_outlet": outcomes("not instant_outlet", "true", function=GAME),
    "extra_hatches_main": outcomes(
        "commander_in_play and outlet_online and eggs_on_board + tough_eggs_on_board > 0", "true", function=GAME),
    "extra_hatches_untap": outcomes(
        'engine_online and hatch_engine["untapStepName"] in board and (hatch_engine["instantOutletNames"] & board or '
        'hatch_engine["limitedOutletNames"] & board)', "true", function=GAME),
    "extra_hatches_combat": outcomes("hatch_engine is None", "false", function=GAME, number=1),
    "first_attackers": outcomes("p not in first_attackers", *EITHER, function=GAME, kind="filter"),
    # Less one for each time that they were gone through: ``watch`` sees the end of it too.
    "powers_compared": lambda sites: -outcomes(POWERS, *EITHER, function=GAME, kind="operand")(sites),
}


def test_the_counters_are_the_calls_the_interpreter_sees(deck):
    # Not reached end to end: the counts are not in the published figures.
    pool, game = exporter.GoldfishManaPool, "simulate_goldfish_game.<locals>."
    counted = {
        pool._match.__code__.co_qualname: "match", "GoldfishManaPool._allocate": "allocate",
        "GoldfishManaPool._payments.<locals>.walk": "walk", "_plain_payable": "plain_payable",
        "payable_assignments.<locals>.search": "payable_assignments_search",
        **{f"{game}{name}": name for name in (
            "held_reach", "mark_combat_entry", "engine_hold_cost", "assault_hold", "hatch_engine_state",
            "run_combat_phase_hatches")},
        **{name: name for name in (
            "refresh_pool", "combo_line_costs", "assembly_tutor_cost", "should_goldfish_mulligan", "land_play_score",
            "choose_best_land_index", "land_enters_tapped", "crack_target", "spell_cost_reduction", "tap_payments",
            "card_zone", "count_creature_permanents", "devotion_to", "self_reduction", "creature_entry_triggers",
            "entry_trigger_times", "static_haste_active", "team_haste_active", "set_entry_ready_turn",
            "hatch_egg_multiplier", "hatch_from_library", "combat_phase_damage")}}
    assert {*counted.values()} | PLACES.keys() == {*CALLS, *SEARCHES} - {"asked"}
    asked = {pool.can_cast.__code__, pool.pay.__code__}
    seen, deals = Counter(), Seeded(seed=5, games=30)

    def watch(frame, event, _):
        if event == "call":
            seen[counted.get(frame.f_code.co_qualname)] += 1
            # A question comes from a frame outside the pool's class.
            seen["asked"] += frame.f_code in asked and "GoldfishManaPool" not in frame.f_back.f_code.co_qualname
            # The expression that ``any`` goes through is called for each attacker.
            seen["powers_compared"] += frame.f_code.co_qualname == f"{game}<genexpr>" and linecache.getline(
                frame.f_code.co_filename, frame.f_code.co_firstlineno).strip() == f"and {POWERS.split(' >=')[0]}"
    sys.setprofile(watch)
    try:
        plain, _ = goldfish_reference.play(deck, deals)
    finally:
        sys.setprofile(None)
    # What no call is made for: a condition beside it is counted in a copy of the exporter's source.
    with goldfish_reach.counted() as sites:
        assert goldfish_reference.play(deck, deals)[0] == plain
    # ``Counter.update`` adds.
    seen.update({name: count(sites) for name, count in PLACES.items()})
    games, _ = goldfish_reference.play(deck, deals, "digest")
    assert [replace(game, work=None) for game in games] == plain
    assert work_of(games) == {name: seen[name] for name in (*CALLS, *SEARCHES)}
    nothing = {name for name in (*CALLS, *SEARCHES) if not seen[name]}
    of_broodfire = {
        "crack_target", "crack_target_entry", "devotion_to", "self_reduction", "entry_trigger_times",
        "static_haste_active", "team_haste_active", "set_entry_ready_turn", "mark_combat_entry", "landfall_maker",
        "untapper", "engine_hold_combat", "assault_hold", "assault_hold_combat", "hatch_engine_state",
        "commander_out", "hatch_egg_multiplier", "limited_outlet", "extra_hatches_main", "extra_hatches_untap",
        "extra_hatches_combat", "hatch_from_library", "run_combat_phase_hatches", "first_attackers",
        "powers_compared"}
    assert nothing == {
        "anvil-chorus": {"combo_line_costs", "card_zone", "count_creature_permanents", "plain_payable",
                         "payable_assignments_search", "walk", *of_broodfire},
        "zada-hedron-grinder": {"choose_best_land_index", "present_colors_searched", "plain_payable", "walk",
                                *of_broodfire},
        "broodfire-hatchery": {"count_creature_permanents", "payable_assignments_search"},
    }[deck.deck_id]


# --- The deals ---


def test_an_order_too_few_and_one_too_many_are_refused(anvil):
    # Not reached end to end: recorded orders are as many as their games ask for.
    _, orders = goldfish_reference.play(anvil, Seeded(seed=14599011, games=40))
    twice = next(game for game in orders.games if len(game) == 2)
    with pytest.raises(ValueError, match="deal: game 0 asks for a library after its 1"):
        goldfish_reference.play(anvil, Orders(games=[twice[:1]]))
    with pytest.raises(ValueError, match="deal: game 0 left 1 libraries over"):
        goldfish_reference.play(anvil, Orders(games=[[*twice, twice[0]]]))


def test_a_paid_mulligan_puts_the_dearest_spell_that_no_line_needs_on_the_bottom(anvil):
    # Not reached end to end: no published figure says which card goes to the bottom.
    # Two hands of seven Plains, then one land and six spells: kept, as the third is, with a card less.
    # Worked by hand off goldfish_bottom_cards: no interaction, so of the spells outside the assembly line
    # the dearest: Moonshaker Cavalry ({5}{W}{W}{W}); Cathars' Crusade ({3}{W}{W}) is the line's.
    hand = ["Plains", "Sol Ring", "Moonshaker Cavalry", "Cathars' Crusade", "Stoic Farmer", "Mirror Entity",
            "Arcane Signet"]
    rest = list((Counter(anvil.decklist) - Counter(hand)).elements())
    flood = ["Plains"] * 7
    others = list((Counter(anvil.decklist) - Counter(flood)).elements())
    # The top is a library's end, so the hand is drawn from it backwards.
    orders = Orders(games=[[of_names(anvil, others + flood)] * 2 + [of_names(anvil, rest + hand[::-1])]])
    dealt = Dealt(games=[Start(hand=of_names(anvil, [card for card in hand if card != "Moonshaker Cavalry"]),
                               library=of_names(anvil, ["Moonshaker Cavalry"] + rest))])
    [game], used = goldfish_reference.play(anvil, orders, "full")
    [after], none = goldfish_reference.play(anvil, dealt, "full")
    assert (game.shuffles, after.shuffles, used, none) == (3, 0, orders, None)
    # The one given its hand differs in what the mulligans count: three hands looked through, and the land of the
    # third scored, which is the one land it has: our lands' colours gathered, and asked how it enters.
    searches = replace(after.work.searches, should_goldfish_mulligan=3, **{
        name: getattr(after.work.searches, name) + 1
        for name in ("land_play_score", "present_colors_played", "land_enters_tapped")})
    assert replace(game, shuffles=0) == replace(after, work=replace(after.work, searches=searches))


def test_a_deal_of_other_cards_is_replayed_with_them_as_the_decklist(deck):
    # Not reached end to end: the export deals its decklist. As an exporter's test deals, the mulligan's function, its
    # seam, gives cards that are not the decklist, which stays the game's argument.
    order = random.Random(5).sample(deck.decklist, len(deck.decklist))
    cards = order[:40] + [order[0]] * 59
    hand, library = cards[:7], cards[7:]
    dealt = Dealt(games=[Start(hand=of_names(deck, hand), library=of_names(deck, library))])
    with patch.object(exporter, "commander_mulligan_goldfish", lambda *_: (list(library), list(hand))):
        # That is the test's own way to deal, which the replay is held to.
        found = exporter.simulate_goldfish_game(deck.decklist, deck.context, deck.threshold)
    assert Counter(cards) != Counter(deck.decklist)
    with pytest.raises(ValueError, match="deal: game 0 is not a permutation of the decklist"):
        goldfish_reference.play(deck, dealt)
    replay = deck._replace(decklist=cards)              # the context stays the deck's own
    assert goldfish_reference.play(replay, dealt)[0] == [goldfish_reference.game_of(*found, 0, None)]
    if deck.deck_id in PLAYED:
        assert len(tables_of(cards, deck.context, deck.threshold).decklist) == 99


# --- The record ---


def record(**changed) -> dict:
    turn = dict.fromkeys(TURN_FIELDS, 0) | {"combat": 0.0, "cumulativeDamage": 0.0}
    return {number: {**turn, **(changed if number == 4 else {})} for number in range(1, 11)}


def test_a_record_that_the_wire_would_change_is_refused():
    # Not reached end to end: no game of the three decks gives one.
    game = goldfish_reference.game_of(record(combat=3.0, lands=2), [None, 4], 1, None)
    assert (game.turns[3], game.assembly) == ([2, 0, 0, 0, 0, 3, 0, 0, 0, 0, 0, 0], [None, 4])
    for changed in ({"combat": 1.5}, {"combat": 1}, {"cumulativeDamage": float("inf")}, {"pressure": 1.0},
                    {"lands": True}, {"lands": -1}):
        with pytest.raises(ValueError, match=f"{next(iter(changed))} of turn 4 is"):
            goldfish_reference.game_of(record(**changed), [], 1, None)
    # The rest as an answer's.
    for (assembly, shuffles, work), said in (
            (([True], 1, None), "assembly: 0=True"), (([0], 1, None), "assembly: 0=0"),
            (((None,), 1, None), "assembly=\\(None,\\) is not a list"), (([], 4, None), "shuffles=4"),
            (([], 1, {"asked": 1}), "work=.* is not an instance of Work")):
        with pytest.raises(ValueError, match=f"Python's game: {said}"):
            goldfish_reference.game_of(record(), assembly, shuffles, work)
    with pytest.raises(ValueError, match="Python's game: turns: 3: 5=2147483648 is not a whole number from 0 to"):
        goldfish_reference.game_of(record(combat=2.0**31), [], 1, None)
    with pytest.raises(ValueError, match="turn 4 has the fields"):
        goldfish_reference.game_of(record(tableKill=1), [], 1, None)
    with pytest.raises(ValueError, match="a record of the turns"):
        goldfish_reference.game_of({1: record()[1]}, [], 1, None)
