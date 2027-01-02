"""Python's goldfish on given deals, its trace and its way back to the published
figures (adapter/goldfish_reference.py, goldfish_trace.py, goldfish_merge.py).
No Blood binary is run: Python is held to itself, to what the exporter has published
and to what the interpreter sees of it.

    uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_goldfish_reference.py

BLOOD_PARITY_GAMES sets the games a deck, the export's 10,000 at most: only
those are held to the committed figures, fewer to an export of as many run now.

What an end-to-end run cannot reach is said at each test that is none.
"""

import copy
import hashlib
import json
import linecache
import os
import random
import re
import subprocess
import sys
from collections import Counter
from collections.abc import Callable
from dataclasses import asdict, fields, replace
from unittest.mock import patch

import pytest

import goldfish_merge
import goldfish_parity
import goldfish_reach
import goldfish_reference
import goldfish_trace
import python_baseline
import run
from goldfish_records import EXPORTED, GOLDFISH_GAMES, canon, games_a_deck, generator, of_names, published
from goldfish_tables import tables_of
from goldfish_wire import TURN_FIELDS, Dealt, Orders, Seeded, Start, game_fault

exporter = goldfish_reference.exporter
CALLS = ("asked", "match", "refresh_pool", "combo_line_costs", "assembly_tutor_cost")
SEARCHES = [each.name for each in fields(goldfish_trace.Searches)]


def work_of(games: list, *parts: str) -> dict[str, int]:
    """The sums of the games' counts of work: of their mulligans, of what is after them, or of both."""
    works = [getattr(game, part) for game in games for part in parts]
    return {**{name: sum(getattr(work, name) for work in works) for name in CALLS},
            **{name: sum(getattr(work.searches, name) for work in works) for name in SEARCHES}}


def untraced(games: list) -> list:
    return [replace(game, mulligan=None, work=None) for game in games]


@pytest.mark.parametrize("text", ["0", "", "1e3", "-5"])
def test_no_run_without_a_number_of_games(text, monkeypatch):
    # Not reached end to end: it is read as the tests are.
    monkeypatch.setenv("BLOOD_PARITY_GAMES", text)
    with pytest.raises(ValueError, match="the games a deck are a whole number of 1 or more"):
        games_a_deck()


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
    tables = tables_of(deck.decklist, deck.context, deck.threshold)
    for chunk in chunks:
        native = exporter._run_goldfish_chunk((deck.decklist, deck.context, chunk.games, deck.threshold, chunk.seed))
        after = generator()
        # Taking the trace and the deals leaves the games and the generator as they were.
        games, orders = goldfish_reference.play(deck, chunk, "digest")
        assert generator() == after
        assert canon(goldfish_merge.chunk_of(games)) == canon(native), f"seed {chunk.seed}"
        # Game by game too: the chunk's results do not say which game gave what.
        assert goldfish_reference.play(deck, chunk) == (untraced(games), orders), f"seed {chunk.seed}"
        # The deals alone give the same games, the same questions and the same work.
        again, used = goldfish_reference.play(deck, orders, "digest")
        assert (again, used) == (games, orders), f"seed {chunk.seed}"
        assert generator() == after                             # which no replay draws from
        # And what the port may answer is not refused.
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
    for part in ("mulligan", "work"):
        print(f"  {part}, a game:", {name: count / GOLDFISH_GAMES for name, count in work_of(
            [game for chunk in played for game in chunk], part).items()})


def test_what_the_payment_search_remembers_changes_its_tries_alone(deck):
    """Whether the exporter keeps the answers of its payment search, as it does by itself, or searches for each
    question, as it is counted by: the same games, libraries, questions, answers and counts, but for the tries."""
    def without_tries(game):
        return replace(game, mulligan=replace(game.mulligan, match=0), work=replace(game.work, match=0))
    tries = Counter()
    for chunk in goldfish_reference.export_chunks(GOLDFISH_GAMES):
        anew, orders = goldfish_reference.play(deck, chunk, "digest")
        kept, same = goldfish_reference.play(deck, chunk, "digest", remembers=True)
        assert (list(map(without_tries, kept)), same) == (list(map(without_tries, anew)), orders), f"seed {chunk.seed}"
        for one, other in zip(anew, kept):
            assert one.work.match >= other.work.match and one.mulligan.match >= other.mulligan.match
            tries.update(anew=one.work.match + one.mulligan.match, kept=other.work.match + other.mulligan.match,
                         fewer=one.work.match + one.mulligan.match > other.work.match + other.mulligan.match)
    print(f"\n{deck.deck_id}: {GOLDFISH_GAMES} games, tries a game {tries['anew'] / GOLDFISH_GAMES} with nothing "
          f"remembered and {tries['kept'] / GOLDFISH_GAMES} as the exporter does; fewer in {tries['fewer']} games")
    assert tries["fewer"] > GOLDFISH_GAMES / 2


def test_a_deck_without_its_tutors_for_the_next_draw(deck):
    """The device of steps 3 and 4 of the catch-up (``without_top_tutors``), which step 5 deletes: the step is never
    entered, the libraries and the mulligans are the deck's own, and a deck with no such tutor is as it was."""
    plain = goldfish_reference.without_top_tutors(deck)
    chunks = goldfish_reference.export_chunks(GOLDFISH_GAMES)
    tutors, cast, changed, hands, works = deck.context["topTutors"], 0, 0, 0, 0
    assert plain.context.keys() == deck.context.keys() and deck.context["mulliganKeep"] - tutors.keys() == (
        plain.context["mulliganKeep"])
    for chunk in chunks:
        with goldfish_parity.starts_of(deck) as starts:
            with_them, orders = goldfish_reference.play(deck, chunk, "digest")
        with goldfish_parity.starts_of(plain) as others:
            found, same = goldfish_reference.play(plain, chunk, "digest")
        assert same == orders and len(starts) == len(others) == len(with_them) == len(found) == chunk.games
        hands += sum(start != other for start, other in zip(starts, others))        # the hand and the library
        for game, other in zip(with_them, found):
            searches = other.work.searches
            assert (searches.mana_left_over, searches.top_tutor_choice) == (0, 0)
            changed += (game.turns, game.assembly) != (other.turns, other.assembly)
            works += game.mulligan != other.mulligan
            cast += game.work.searches.top_tutor_choice > 0
    print(f"\n{deck.deck_id}: {GOLDFISH_GAMES} games, {changed} of another result without the tutors, {hands} with "
          f"another hand or library after the mulligan, {works} with other work in it, {cast} in which a choice is "
          "asked")
    assert hands == works == 0 and (cast > 0) == bool(tutors) and (changed == 0 or tutors)
    if GOLDFISH_GAMES == EXPORTED:      # counted on the commit that brought the tutors, by a script of its own
        assert changed == {"anvil-chorus": 21, "zada-hedron-grinder": 0, "broodfire-hatchery": 796}[deck.deck_id]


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


NO_WORK = goldfish_trace.Work(
    asked=0, digest=0, match=0, refresh_pool=0, combo_line_costs=0, assembly_tutor_cost=0, questions=None,
    searches=goldfish_trace.Searches(**dict.fromkeys(SEARCHES, 0)))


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
    with goldfish_trace.recorded([]) as recorder:
        recorder.begin()
        assert pool.can_cast(cost(2, W=1))
        # Paid by the Plains and the floating R; the Dwarf's mana still pays the hold {W}, a C the hold {1}.
        left = pool.pay(cost(1, W=1), [[cost(W=1), cost(9)], [cost(1)]])
        assert left.pay(cost(8)) is None
        assert exporter.find_payment(pool, cost(4), [[cost(5)]], strict=False).total == 1       # two tries
        assert not odd.can_cast(cost(1, hybrid=[frozenset("GR"), frozenset("WU")]))
        none, full = recorder.works(True)
        recorder.begin()
        assert (none, recorder.works(False)) == (None, (None, NO_WORK))
    start = "3:m:W0t,C1t,C1t,WG2o4t,R-::"
    assert full.questions == [
        f"can - {start} 2W yes",
        f"pay - {start} 1W 0W/9;1 3:m:C1t,C1t,WG2o4t:0:0",
        "pay - 3:m:C1t,C1t,WG2o4t:0:0 8 - no",
        f"pay a {start} 4 5 no",
        f"pay a {start} 4 - 3:m:WG2o4t:0,1:0,1",
        "can - 4:cl:WUBRG3o1x,WU4rg:: 1(RG)(WU) no",
    ]
    assert full.asked == 6
    for name in ("can_cast", "pay", "paying_for", "_any_payment"):      # put back
        assert getattr(exporter.GoldfishManaPool, name).__name__ == name


def test_who_is_paid_for_and_what_limits_a_mana():
    """Made by hand, off the cards: Cavern of Souls, "{T}: Add {C}. {T}: Add one mana of any color. Spend this mana
    only to cast a creature spell of the chosen type", beside a Mountain."""
    # Not reached end to end, as above. No deck of the three has a mana for its kind alone.
    names = ["Bolt", "Cavern", "Goblin", "Mountain", "Temple"]
    cavern, mountain, temple = ({"name": name} for name in ("Cavern", "Mountain", "Temple"))
    goblins = frozenset({"Goblin"})
    limited = exporter.Limit(goblins, frozenset("C"), id(cavern))
    alone = exporter.Limit(goblins, frozenset(), id(temple))
    pool = exporter.GoldfishManaPool([mana("RC", cavern, taps=True, limit=limited), mana("R", mountain, taps=True),
                                      mana("C", temple, taps=True, limit=alone)], turn=2)
    with goldfish_trace.recorded(names) as recorder:
        # A Goblin is paid with the Cavern's red, the Bolt is not, and nor is an ability. Asked of the whole pool, as
        # what is held back is, the Cavern is red.
        assert exporter.find_payment(pool, cost(R=2), spell="Goblin").total == 1
        assert exporter.find_payment(pool, cost(R=2), spell="Bolt") is None
        assert exporter.find_payment(pool, cost(R=2)) is None
        assert pool.can_cast(cost(R=2)) and not pool.paying_for("Bolt").can_cast(cost(1, R=2))
        # The Cavern tapped for anything else makes its colourless mana, which is then like any other's.
        left = exporter.find_payment(pool, cost(1, R=1), [[cost(9)], [cost(1)]], strict=False, spell="Bolt")
        assert left.total == 1
        _, work = recorder.works(True)
    whole = "2:m:RC0tl1/C,R1t,C2tl4/::"
    assert work.questions == [
        f"pay 2 {whole} 0RR - 2:m:C2tl4/:0,1:0,1",
        f"pay 0 {whole} 0RR - no",
        f"pay a {whole} 0RR - no",
        f"can - {whole} 0RR yes",
        f"can 0 {whole} 1RR no",
        f"pay 0 {whole} 1R 9;1 no",
        f"pay 0 {whole} 1R - 2:m:C2tl4/:0,1:0,1",
    ]
    # Each time that somebody is paid for is asked once: not what ``pay`` asks of itself, nor its second try.
    assert work.searches.paying_for == 5


def test_a_source_that_left_does_not_give_its_number_to_a_later_one():
    # Not reached end to end for certain: the interpreter gives a freed record's id to the next one made, and the
    # three decks' games may show it or not.
    with goldfish_trace.recorded([]) as recorder:
        for _ in range(100):
            exporter.GoldfishManaPool([mana("W", {"name": "Plains"})], turn=1).can_cast(cost(2))
        assert recorder.part.lines == [f"can - 1:m:W{number}:: 2 no" for number in range(100)]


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
    "present_colors_searched": outcomes("not candidate_indices", "false", function="choose_best_land_index"),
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
        "GoldfishManaPool._any_payment": "any_payment", "GoldfishManaPool.paying_for": "paying_for",
        "GoldfishManaPool._payments.<locals>.walk": "walk", "_plain_payable": "plain_payable",
        "payable_assignments.<locals>.search": "payable_assignments_search",
        "goldfish_castable_sources": "castable_sources", "OpeningLine.next_turn": "opening_turn",
        "OpeningLine.casting": "opening_casts",
        **{f"{game}{name}": name for name in (
            "held_reach", "mark_combat_entry", "engine_hold_cost", "assault_hold", "hatch_engine_state",
            "run_combat_phase_hatches")},
        **{name: name for name in (
            "refresh_pool", "combo_line_costs", "assembly_tutor_cost", "should_goldfish_mulligan", "land_ranks",
            "land_place", "colours_out", "choose_best_land_index", "land_enters_tapped", "crack_target",
            "spell_cost_reduction", "tap_payments", "card_zone", "count_creature_permanents", "devotion_to",
            "self_reduction", "creature_entry_triggers", "entry_trigger_times", "static_haste_active",
            "team_haste_active", "set_entry_ready_turn", "hatch_egg_multiplier", "hatch_from_library",
            "combat_phase_damage", "mana_left_over", "top_tutor_choice")}}
    assert {*counted.values()} | PLACES.keys() == {*CALLS, *SEARCHES} - {"asked"}
    asked = {pool.can_cast.__code__, pool.pay.__code__}
    mulligan, any_payment = exporter.commander_mulligan_goldfish.__code__, pool._any_payment
    parts, deals = {"mulligan": Counter(), "work": Counter()}, Seeded(seed=10, games=60)
    now = ["work"]

    def watch(frame, event, _):
        if frame.f_code is mulligan and event in ("call", "return"):
            now[0] = "mulligan" if event == "call" else "work"
        if event == "call":
            seen = parts[now[0]]
            seen[counted.get(frame.f_code.co_qualname)] += 1
            # A question comes from a frame outside the pool's class.
            seen["asked"] += frame.f_code in asked and "GoldfishManaPool" not in frame.f_back.f_code.co_qualname
            # The expression that ``any`` goes through is called for each attacker.
            seen["powers_compared"] += frame.f_code.co_qualname == f"{game}<genexpr>" and linecache.getline(
                frame.f_code.co_filename, frame.f_code.co_firstlineno).strip() == f"and {POWERS.split(' >=')[0]}"

    def of_a_new_pool(asked_of, colours, need):
        # Nothing is remembered where a pool was asked nothing before: of a copy.
        return any_payment(copy.copy(asked_of), colours, need)
    with patch.object(pool, "_any_payment", of_a_new_pool):
        sys.setprofile(watch)
        try:
            plain, _ = goldfish_reference.play(deck, deals)
        finally:
            sys.setprofile(None)
    # What no call is made for: a condition beside it is counted in a copy of the exporter's source. It does not say
    # on which side of the mulligan: the two are counted together.
    with goldfish_reach.counted() as sites:
        assert goldfish_reference.play(deck, deals)[0] == plain
    places = {name: count(sites) for name, count in PLACES.items()}
    games, _ = goldfish_reference.play(deck, deals, "digest")
    assert untraced(games) == plain
    for part, seen in parts.items():
        found = work_of(games, part)
        assert {name: count for name, count in found.items() if name not in PLACES} == {
            name: seen[name] for name in found if name not in PLACES}, part
    both = work_of(games, *parts)
    places["powers_compared"] += sum(seen["powers_compared"] for seen in parts.values())
    assert {name: both[name] for name in PLACES} == places
    nothing = {name for name in (*CALLS, *SEARCHES) if not both[name]}
    of_broodfire = {
        "crack_target", "devotion_to", "self_reduction", "entry_trigger_times",
        "static_haste_active", "team_haste_active", "set_entry_ready_turn", "mark_combat_entry", "landfall_maker",
        "untapper", "engine_hold_combat", "assault_hold", "assault_hold_combat", "hatch_engine_state",
        "commander_out", "hatch_egg_multiplier", "limited_outlet", "extra_hatches_main", "extra_hatches_untap",
        "extra_hatches_combat", "hatch_from_library", "run_combat_phase_hatches", "first_attackers",
        "powers_compared"}
    # combo_line_costs: a tutor's choice asks for the combo lines of a deck with none too.
    assert nothing == {
        "anvil-chorus": {"card_zone", "count_creature_permanents", "plain_payable",
                         "payable_assignments_search", "walk", *of_broodfire},
        "zada-hedron-grinder": {"choose_best_land_index", "present_colors_searched",
                                "mana_left_over", "top_tutor_choice", *of_broodfire},
        # No card of the hand brings a piece of its one combo line, so a line that lacks one is left before any zone is
        # asked for.
        "broodfire-hatchery": {"count_creature_permanents", "payable_assignments_search", "card_zone"},
    }[deck.deck_id]


def pools_of(line: str) -> list[tuple[list[int], list[int]]]:
    """Of the pool that a question's line asks, and then of the one that a payment leaves: the sources of its mana, and
    those in its TAPPED and TAPPING."""
    found = []
    for pool in (line.split(" ")[2], line.split(" ")[-1]):
        if ":" in pool:
            _, _, atoms, tapped, tapping = pool.split(":")
            made = [re.match(r"[WUBRGC]+(\d+|-)", atom)[1] for atom in atoms.split(",") if atom]
            found.append(([int(number) for number in made if number != "-"],
                          [int(number) for number in f"{tapped},{tapping}".split(",") if number]))
    return found


def sources_seen(questions: list[str]) -> list[int]:
    """The numbers of the sources of a part's trace, each once, in the order that they are first seen in. None is in
    TAPPED or TAPPING that no mana of the lines before it, or of its own pool, has shown."""
    seen = []
    for line in questions:
        for made, sets in pools_of(line):
            seen += [number for number in dict.fromkeys(made) if number not in seen]
            assert {*sets} <= {*seen}, line
    return seen


def test_a_game_from_after_its_mulligan_has_the_work_of_the_same_game(deck):
    """The two parts of a game are counted apart, and the second from nothing: it is that of the game dealt the hand
    and the library which the mulligan gave, questions and all, and that has no first part."""
    with goldfish_parity.starts_of(deck) as starts:
        games, _ = goldfish_reference.play(deck, Seeded(seed=19, games=40), "full")
    dealt, _ = goldfish_reference.play(deck, Dealt(games=starts), "full")
    assert {game.shuffles for game in games} == {1, 2, 3}
    assert [replace(game, shuffles=0, mulligan=None) for game in games] == dealt
    for game in games:
        searches = game.mulligan.searches
        # Each hand is looked through; none is in the other part, where turns are played, which a mulligan does not do.
        assert (searches.should_goldfish_mulligan, game.work.searches.should_goldfish_mulligan) == (game.shuffles, 0)
        assert game.work.searches.combat_phase_damage >= 10 and searches.combat_phase_damage == 0
        # A source of the mulligan's is none of the game's: in each part those that there are, whatever question
        # shows them first, are numbered from 0 in the order that they are seen in.
        for part in (game.mulligan, game.work):
            seen = sources_seen(part.questions)
            assert seen == list(range(len(seen)))
        assert seen                 # of the game itself: of most mulligans nothing is asked
    assert any(sources_seen(game.mulligan.questions) for game in games)
    # There is a game that first asks of a pool with no source, and sees its first one later, and one that first asks of
    # a pool which has one; and TAPPED and TAPPING do hold sources.
    first = [pools_of(game.work.questions[0])[0][0] for game in games]
    assert [] in first and any(first)
    assert any(sets for game in games for line in game.work.questions for _, sets in pools_of(line))


def test_two_sources_of_one_colour_in_a_pool_have_two_numbers():
    # Not reached end to end: a line with both under one number is a line too, which no number before it contradicts.
    # By hand: two Plains, alike in all but that they are two. One pays {W}, the first in the pool's order.
    pool = exporter.GoldfishManaPool([mana("W", {"name": "Plains"}, taps=True) for _ in range(2)], turn=2)
    with goldfish_trace.recorded(["Plains"]) as recorder:
        assert pool.can_cast(cost(W=2))
        assert pool.pay(cost(W=1)).pay(cost(W=1)).total == 0
        assert recorder.part.lines == ["can - 2:m:W0t,W1t:: 0WW yes", "pay - 2:m:W0t,W1t:: 0W - 2:m:W1t:0:0",
                                       "pay - 2:m:W1t:0:0 0W - 2:m::0,1:0,1"]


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
    # Two hands of seven Plains, more than five lands: back. Then one Plains and six spells, which is kept as the third
    # is, with a card less. By hand off goldfish_bottom_cards: no interaction, so of the spells that are neither a mana
    # source that the hand can cast (Sol Ring for {1}, then Arcane Signet) nor of the assembly line the dearest:
    # Moonshaker Cavalry ({5}{W}{W}{W}); Cathars' Crusade ({3}{W}{W}) is the line's.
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
    assert replace(game, shuffles=0, mulligan=None) == after
    # The floods go back by their lands alone. The third hand has one land: its sources are looked for to keep it, and
    # again to bottom a card.
    assert (game.mulligan.searches.should_goldfish_mulligan, game.mulligan.searches.castable_sources) == (3, 2)
    # The Plains pays for Sol Ring, and its two mana for the Signet: the questions of one search, in full.
    plains, ring = (f"{anvil.names.index(name)}" for name in ("Plains", "Sol Ring"))
    half = len(game.mulligan.questions) // 2
    asked = [re.sub(r"(?<=[WC])[0-9]+(?=t)|(?<=:)[0-9,]+", "", line) for line in game.mulligan.questions]
    assert asked[:half] == asked[half:]
    assert asked[0] == f"pay {ring} 1:m:Wt:: 1 - 1:m:::" and plains not in asked[0].split()[1]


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
    assert goldfish_reference.play(replay, dealt)[0] == [goldfish_reference.game_of(*found, 0, None, None)]
    assert len(tables_of(cards, deck.context, deck.threshold).decklist) == 99


# --- The record ---


def record(**changed) -> dict:
    turn = dict.fromkeys(TURN_FIELDS, 0) | {"combat": 0.0, "cumulativeDamage": 0.0}
    return {number: {**turn, **(changed if number == 4 else {})} for number in range(1, 11)}


def test_a_record_that_the_wire_would_change_is_refused():
    # Not reached end to end: no game of the three decks gives one.
    game = goldfish_reference.game_of(record(combat=3.0, lands=2), [None, 4], 1, None, None)
    assert (game.turns[3], game.assembly) == ([2, 0, 0, 0, 0, 3, 0, 0, 0, 0, 0, 0], [None, 4])
    for changed in ({"combat": 1.5}, {"combat": 1}, {"cumulativeDamage": float("inf")}, {"pressure": 1.0},
                    {"lands": True}, {"lands": -1}):
        with pytest.raises(ValueError, match=f"{next(iter(changed))} of turn 4 is"):
            goldfish_reference.game_of(record(**changed), [], 1, None, None)
    # The rest as an answer's.
    for (assembly, shuffles, work), said in (
            (([True], 1, None), "assembly: 0=True"), (([0], 1, None), "assembly: 0=0"),
            (((None,), 1, None), "assembly=\\(None,\\) is not a list"), (([], 4, None), "shuffles=4"),
            (([], 1, {"asked": 1}), "work=.* is not an instance of Work")):
        with pytest.raises(ValueError, match=f"Python's game: {said}"):
            goldfish_reference.game_of(record(), assembly, shuffles, None, work)
    with pytest.raises(ValueError, match="Python's game: mulligan=.* is not an instance of Work"):
        goldfish_reference.game_of(record(), [], 1, {"asked": 1}, None)
    with pytest.raises(ValueError, match="Python's game: turns: 3: 5=2147483648 is not a whole number from 0 to"):
        goldfish_reference.game_of(record(combat=2.0**31), [], 1, None, None)
    with pytest.raises(ValueError, match="turn 4 has the fields"):
        goldfish_reference.game_of(record(tableKill=1), [], 1, None, None)
    with pytest.raises(ValueError, match="a record of the turns"):
        goldfish_reference.game_of({1: record()[1]}, [], 1, None, None)
