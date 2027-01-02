"""mutate_blood.py [TITLE ...]: each edit of EDITS by itself in a copy of adapter/, bench/, goldfish/ and tests/, for the
test named beside it: that what the catch-up's step 3 says of the Blood source and of its check is held by a test that has
been seen to fail. An edit of a .blood file is built there, by the flags of the label, and the copy's table names the file
built, so that the test runs it. In a new temporary folder, which this run makes and takes away, six at a time. With
pytest, from the repository root, BLOOD_CACHE_DIR set and the compiler at ~/.blood/bin/blood.

A line an edit: how the test ended, as goldfish_step2_scripts/outcome.py tells it, and what it said, without this
machine's paths (``masked`` of goldfish_catchup_scripts/mutate_harness.py). Right is an edit whose test fails, pytest's
own FAILED line of it among what is said, at an assertion of the test's or because the binary trapped, which is exit code
101 and no other. Exit 1 if a TITLE is none of them, if under no edit a test picks nothing or fails, if a text is not
there once, if an edit does not build, if a binary that was built ends even once with another code than 0, 2 (refused) and
101, wherever the test then fails (picked.py tells it: an error of the run says nothing of the edit), and if the test
named passes or ends otherwise: in an error of its set-up, at an assertion of the harness, at a refusal. HAND_MADE are
runs of this script's own rules, each by its title alone: all but TRAPS have to be found wrong, and end with exit 1."""
import os, re, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
CATCH_UP = HERE.parent / "goldfish_catchup_scripts"
sys.path[:0] = [str(CATCH_UP), str(HERE.parents[2] / "adapter")]
import goldfish_run
import mutate_harness
import outcome
import run

BASE, STAGE = mutate_harness.BASE, goldfish_run.STEPS["rules-1"]
BLOOD = Path.home() / ".blood/bin/blood"
BOARD, GAME, HATCH, COMBAT, LINES, POOL, TABLES, WIRE, TRACE, RECORD, LIBRARY = (f"goldfish/{name}.blood" for name in (
    "board", "game", "hatch", "combat", "lines", "pool", "tables", "wire", "trace", "record", "library"))
MAIN = "goldfish/main.blood"
CHECK, RUN = "bench/goldfish_step3.py", "adapter/goldfish_run.py"
RECORDS, HELD_TO = "tests/goldfish_records.py", "tests/test_goldfish_blood.py"


# A test by its file, without "test_" and ".py", its name, and one of its cases, as picked.py picks it, or "" for all.
def order(how: str) -> tuple[str, str, str]:
    return "goldfish_blood", "test_the_order_of_lands_at_each_of_its_terms", how


def finds(how: str) -> tuple[str, str, str]:
    return "goldfish_blood", "test_what_a_fetch_land_finds", how


def asked(deck: str) -> tuple[str, str, str]:
    return "goldfish_blood", "test_each_question_and_who_is_paid_for", deck


def refusal(how: str) -> tuple[str, str, str]:
    return "goldfish_blood", "test_a_refusal", how


def check(name: str, how: str = "") -> tuple[str, str, str]:
    return "goldfish_step3", name, how


ANVIL, ZADA, BROODFIRE = map(asked, ("anvil-chorus", "zada-hedron-grinder", "broodfire-hatchery"))
FETCH = ("goldfish_blood", "test_a_fetch_land_in_the_order_of_lands", "")
LATER = ("goldfish_blood", "test_of_two_finds_that_enter_tapped_life_says_nothing", "")
PAID = ("goldfish_blood", "test_a_spell_is_paid_for_by_its_number", "")
LIMITED = ("goldfish_blood", "test_a_game_with_mana_for_one_kind_of_spell_in_the_pool_is_refused_and_no_other", "")
BESIDE = ("goldfish_blood", "test_what_is_right_beside_the_refusals", "")
RIGHT, TOLD_FIRST = check("test_a_chunk_that_is_right"), check("test_the_first_game_that_differs_is_told")
OTHER_RECORD = check("test_a_record_of_other_games_stops_it_before_the_binary_is_asked")
BEFORE, FAULT = check("test_what_is_refused_before_a_game_is_played"), check("test_a_fault_of_a_binary_ends_the_check")
CHUNKS = check("test_a_record_of_other_chunks_than_the_export_s_is_refused")
OTHERWISE = check("test_a_limited_game_that_is_refused_otherwise_is_no_refusal_of_the_step_s")

TERMS = {"usable": "usable: u64", "new_colours": "new_colours: i64", "free": "free: u64", "real_land": "real_land: u64",
         "colours": "our_colours: u64", "kinds": "kinds: u64", "name": "pub land: goldfish.ids.CardId"}
DECLARED = "pub struct LandPlace {\n" + BASE.joinpath(BOARD).read_text().partition("pub struct LandPlace {\n")[2].partition(
    "}\n")[0] + "}\n"


def swapped(before: str, after: str, *order: str) -> tuple:
    """``LandPlace`` with its fields declared, and so compared, in this ``order``, in which no two terms but these stand
    the other way round; and the test of the game that LOW and HIGH differ in by these two and the name alone. In two of
    the orders "free" and "real_land" stand the other way round too, which no game tells."""
    assert sorted(order) == sorted(TERMS)
    turned = {(one, two) for at, one in enumerate(TERMS) for two in list(TERMS)[at + 1:]
              if order.index(one) > order.index(two)}
    assert turned - {("free", "real_land")} == {(before, after)}
    lines = "".join(f"    {TERMS[term]}\n" for term in order)
    return ("goldfish_blood", "test_two_terms_of_the_order_beside_each_other", f"{before}-{after}"), BOARD, DECLARED, (
        f"pub struct LandPlace {{\n{lines}}}\n")


def unsaid(field: str) -> tuple[str, ...]:
    """A yes or no of a card that a request can leave out."""
    return (WIRE, f"    pub {field}: bool\n", f"    pub {field}: Option<bool>\n",
            TABLES, f"{field}: given.{field},", f"{field}: given.{field} == .Some(true),")


def lands_unsaid(field: str) -> tuple[str, ...]:
    return (WIRE, f"    pub {field}: Vec<u64>\n", f"    pub {field}: Option<Vec<u64>>\n",
            TABLES, f"{field}: card_set(numbers, given.{field})?",
            f"{field}: if given.{field} is .Some(lands) {{ card_set(numbers, lands)? }} else {{ goldfish.ids.CardSet.new() }}")


# The life of a find behind two terms and not one: for the game in which the kinds alone say otherwise than it.
LIFE_LAST = DECLARED.replace("    free: u64\n", "").replace("    kinds: u64\n", "    kinds: u64\n    free: u64\n")
SPELL = "game.paying_for(.Spell { card: spell })"
NOT_ALL = ("        if missing.contains(piece.card) && !piece.tutors.meets(zones.hand) "
           "&& !piece.recursions.meets(zones.hand) {\n")
DEALT = "if !dealer.dealt(deals, tables, mut game.hand, mut game.dealt)? { fail Unplayed.Mulligan.refused() }"
REFUSED = '(done.returncode, done.stdout, done.stderr.splitlines()[-1:]) != (run.REFUSED, "", [LEFT_OUT])'
LIMITED_FAILS = "        if card.limited is .Some(_) { fail Unplayed.LimitedMana.refused() }\n"
ASKED_FIRST = ("    if any(told[part]", "    is_refused(binary, request_of(deck, recorded.dealt.games[:1]))\n"
               "    if any(told[part]")
UNHELD = (RECORDS, "goldfish_step3.told_by(path)[deck_id, goldfish_step3.rules_of(deck_id)]",
          '[each["chunks"] for each in json.loads(path.read_text())["decks"] if each["deck"] == deck_id][-1]',
          RECORDS, "strict=True)]", "strict=False)]")
USABLE = " && !tapped && !card.is_creature"
# By title: the test, and then a file, its text and what stands there instead, for each place that is edited.
EDITS = {
    # --- The order of lands, a term at a time ---
    "usable: a land that enters tapped is": (
        order("usable: untapped before two colours"), BOARD, USABLE, " && !card.is_creature"),
    "usable: a creature is": (order("usable: no creature"), BOARD, USABLE, " && !tapped"),
    "usable: one that makes no mana is": (
        order("usable: makes some mana"), BOARD, "let usable = kinds.len() != 0 && ", "let usable = "),
    "new colours: one that a land out makes is new": (
        order("colours that no land out makes, before all its colours"), BOARD, "ours.without(out).len()", "ours.len()"),
    "free: one that costs life is": (
        finds("of equals the one that costs no life"), BOARD, " && usable && !card.pays_life", " && usable"),
    "free: one that enters tapped is": (LATER, BOARD, "if found && usable && ", "if found && "),
    "free: a land of the hand is": (
        order("life says nothing of a land in the hand"), BOARD, "if found && usable && ", "if usable && "),
    "real land: every card is": (order("a real land, before all its colours"), BOARD,
                                 "real_land: if card.library_land { 1 } else { 0 }", "real_land: 1"),
    "our colours: not counted": (
        order("all its colours, before its kinds"), BOARD, "our_colours: ours.len(),\n        kinds: kinds.len(),",
        "our_colours: 0,\n        kinds: kinds.len(),"),
    "kinds: not counted": (order("the kinds of mana"), BOARD, "kinds: kinds.len()", "kinds: 0"),
    "kinds: a colour that is not ours is one": (
        order("the kinds: a colour that is not ours is none"), BOARD,
        "card.makes_any.among(tables.commander_colours.with(Colours.colourless()))", "card.makes_any"),
    "kinds: of other colours alone it has none": (
        order("the kinds: of another's colours alone it is {C}"), BOARD,
        "if kinds.len() == 0 && card.makes_any.len() != 0 { Colours.colourless() } else { kinds }", "kinds"),
    "the name: of two alike the first in the hand": (
        order("the name, the last"), GAME, "if best is .Some(most) && place <= most { continue }",
        "if best is .Some(most) && LandPlace.of_fetch(.Some(place), most.land) <= most { continue }"),
    "swapped: usable and the new colours": swapped(
        "usable", "new_colours", "new_colours", "usable", "free", "real_land", "colours", "kinds", "name"),
    "swapped: the new colours and no life": swapped(
        "new_colours", "free", "usable", "free", "new_colours", "real_land", "colours", "kinds", "name"),
    "swapped: the new colours and a real land": swapped(
        "new_colours", "real_land", "usable", "real_land", "new_colours", "free", "colours", "kinds", "name"),
    "swapped: no life and our colours": swapped(
        "free", "colours", "usable", "new_colours", "real_land", "colours", "free", "kinds", "name"),
    "swapped: a real land and our colours": swapped(
        "real_land", "colours", "usable", "new_colours", "free", "colours", "real_land", "kinds", "name"),
    "swapped: our colours and the kinds": swapped(
        "colours", "kinds", "usable", "new_colours", "free", "real_land", "kinds", "colours", "name"),
    "swapped: the kinds and the name": swapped(
        "kinds", "name", "usable", "new_colours", "free", "real_land", "colours", "name", "kinds"),
    "the life of a find is asked after all its kinds": (
        finds("no life, before all its kinds"), BOARD, DECLARED, LIFE_LAST),
    "a land placed as colourless is placed by its colours": (
        order("a land placed as colourless"), BOARD,
        "if card.placed_as_colourless { Colours.none() } else { kinds.without(Colours.colourless()) }",
        "kinds.without(Colours.colourless())"),
    "what a land placed as colourless makes is out": (
        order("what a land placed as colourless makes is not out"), BOARD,
        "permanent.kind is .Land && !card.placed_as_colourless", "permanent.kind is .Land"),
    "a fetch land with nothing to find is as one that brings no colour": (
        FETCH, BOARD, "new_colours: NO_FIND", "new_colours: 0"),
    "a fetch land keeps that its find costs no life": (
        FETCH, BOARD, "LandPlace { free: 0, land, ..place }", "LandPlace { land, ..place }"),
    "of a card's copies the one nearest the top is taken": (
        BROODFIRE, LIBRARY, "    for place in 0..library.cards.len() {\n        if library.cards[place] == card {\n",
        "    for down in 0..library.cards.len() {\n        let place = library.cards.len() - 1 - down\n"
        "        if library.cards[place] == card {\n"),
    "a land alone is put in order": (
        ANVIL, GAME, "if lands.len() < 2 { return only }", "if lands.len() == 0 { return only }"),
    # --- Who is paid for ---
    "a spell is asked about for nobody": (
        PAID, GAME, f"let payer = {SPELL}\n    tap_ways", "let payer = game.paying_for(.Nobody)\n    tap_ways"),
    "a spell is paid for as an ability": (
        PAID, GAME, f"let payer = {SPELL}\n        if game.pay", "let payer = game.paying_for(.Ability)\n        if game.pay"),
    "an ability is paid for as nobody": (BROODFIRE, GAME, "game.paying_for(.Ability)", "game.paying_for(.Nobody)"),
    "what a line costs is asked for an ability": (
        ZADA, GAME, "if game.can_cast(.Nobody, cost) { return true }", "if game.can_cast(.Ability, cost) { return true }"),
    "the turn's hold is asked for an ability": (
        BROODFIRE, GAME, "&& !game.can_cast(.Nobody, cost) { held = .None }",
        "&& !game.can_cast(.Ability, cost) { held = .None }"),
    "the engine's hold is asked for an ability": (
        BROODFIRE, HATCH, "&& !game.can_cast(.Nobody, cost) { held = .None }",
        "&& !game.can_cast(.Ability, cost) { held = .None }"),
    "who stays home is asked for an ability": (
        BROODFIRE, COMBAT, "mut game.trace, .Nobody, cost)", "mut game.trace, .Ability, cost)"),
    "the payer's number is another card's": (PAID, TRACE, "push_u64(card.number())", "push_u64(card.number() + 1)"),
    "who is paid for is not counted": (PAID, GAME, "    game.trace.searches.payers += 1\n", ""),
    "a second try of a payment counts its payer again": (
        BROODFIRE, GAME, "never_held && game.pay(tables, payer, cost, .Nothing)",
        "never_held && game.pay(tables, game.paying_for(payer), cost, .Nothing)"),
    # --- The early exit in the lines' costs, and the counts of a payment ---
    "the exit is taken where a tutor brings the piece": (
        ZADA, LINES, NOT_ALL, NOT_ALL.replace(" && !piece.tutors.meets(zones.hand)", "")),
    "the exit is taken where a recursion card brings the piece": (
        ZADA, LINES, NOT_ALL, NOT_ALL.replace(" && !piece.recursions.meets(zones.hand)", "")),
    "the exit is taken where no piece is missing": (
        ZADA, LINES, "    if missing.len() == 0 { return true }\n", "    if missing.len() == 0 { return false }\n"),
    "the exit is not taken": (ZADA, LINES, "        if !line.can_be_supplied(zones) { continue }\n", ""),
    "allocate is counted where a cost is only asked about": (
        PAID, POOL, "    trace.searches.payments += 1\n",
        "    trace.searches.payments += 1\n    trace.searches.allocations += 1\n"),
    "allocate is counted only where the pool pays": (
        BROODFIRE, POOL, "    trace.searches.allocations += 1\n    if !pool.is_payable(mut search, mut trace, cost) { return "
        "false }\n", "    if !pool.is_payable(mut search, mut trace, cost) { return false }\n"
        "    trace.searches.allocations += 1\n"),
    "a payment is counted where the pool is too small": (
        PAID, POOL, "    if pool.mana.len() < cost.total { return false }\n    if cost.total == 0 { return true }\n"
        "    trace.searches.payments += 1\n", "    trace.searches.payments += 1\n"
        "    if pool.mana.len() < cost.total { return false }\n    if cost.total == 0 { return true }\n"),
    "the counts of what is not played are not 0": (
        ANVIL, TRACE, "for step in NOT_TAKEN { out.field_u64(step, 0) }", "for step in NOT_TAKEN { out.field_u64(step, 1) }"),
    "the work of a mulligan is not said": (BESIDE, RECORD, '        out.field_null("mulligan")\n', ""),
    # --- What is not played yet ---
    "a seed is played with no hand": (
        refusal("a seed"), GAME, DEALT, "let _ = dealer.dealt(deals, tables, mut game.hand, mut game.dealt)?"),
    "libraries are played with no hand": (
        refusal("libraries"), GAME, DEALT, "let _ = dealer.dealt(deals, tables, mut game.hand, mut game.dealt)?"),
    "a deck with a tutor for the next draw is played": (
        refusal("a tutor for the next draw"), TABLES,
        "        if !tutors.is_empty() { fail Unplayed.TopTutors.refused() }\n", ""),
    "mana for one kind of spell is taken for any other": (LIMITED, POOL, LIMITED_FAILS, ""),
    "a game is refused for such a card that makes no mana yet": (
        LIMITED, POOL, LIMITED_FAILS, "", POOL, "        if source.used || permanent.mana_from > pool.turn",
        LIMITED_FAILS + "        if source.used || permanent.mana_from > pool.turn"),
    # --- Version 2, field by field ---
    "version 1 is read": (refusal("version 1"), WIRE, "priv const VERSION: u64 = 2", "priv const VERSION: u64 = 1"),
    "placed as colourless is read as no": (
        order("a land placed as colourless"), TABLES, "placed_as_colourless: given.placed_as_colourless",
        "placed_as_colourless: false"),
    "placed as colourless need not be said": (
        refusal("no land placed as colourless or not"), *unsaid("placed_as_colourless")),
    "what pays life is read as no": (
        finds("of equals the one that costs no life"), TABLES, "pays_life: given.pays_life", "pays_life: false"),
    "what pays life need not be said": (refusal("no life paid or not"), *unsaid("pays_life")),
    "a source of a mulligan need not be said": (refusal("no mulligan source or not"), *unsaid("mulligan_source")),
    "the mulligan's lands need not be said": (refusal("no lands of the mulligan"), *lands_unsaid("mulligan_lands")),
    "the mulligan's source lands need not be said": (
        refusal("no source lands of the mulligan"), *lands_unsaid("mulligan_source_lands")),
    "the mulligan's lands are not read": (
        refusal("a land of the mulligan that is no card"), TABLES, "card_set(numbers, given.mulligan_lands)?",
        "goldfish.ids.CardSet.new()"),
    "the mulligan's source lands are not read": (
        refusal("a source land of the mulligan that is no card"), TABLES,
        "card_set(numbers, given.mulligan_source_lands)?", "goldfish.ids.CardSet.new()"),
    "limited mana: it is not kept": (
        LIMITED, TABLES, "            rows[maker.card].limited = .Some(LimitedMana { spells: card_set(numbers, "
        "maker.spells)?, others })\n", "            card_set(numbers, maker.spells)?\n"),
    "limited mana: its card is not held": (
        refusal("limited mana of no card"), TABLES, "            card_at(numbers, maker.card)?\n            let others",
        "            let others"),
    "limited mana: what it pays for is not read": (
        refusal("limited mana for no card"), TABLES, "spells: card_set(numbers, maker.spells)?",
        "spells: goldfish.ids.CardSet.new()"),
    "limited mana: it may be less for anything else": (
        refusal("limited mana, one of it nothing else"), TABLES,
        "if others.len() != rows[maker.card].makes.len() {", "if others.len() > rows[maker.card].makes.len() {"),
    "limited mana: what it is for anything else is not read": (
        refusal("limited mana of no colour there is"), TABLES,
        "for letters in maker.others { others.push(colours_of(letters)?) }",
        "for _ in maker.others { others.push(Colours.none()) }"),
    "limited mana: a key that is not known is passed over": (
        refusal("limited mana with a key more"), WIRE, "@std.Json(deny_unknown_fields)\npub struct LimitedMana {",
        "pub struct LimitedMana {"),
    "a tutor for the next draw: its card is not held": (
        refusal("a tutor for the next draw that is no card"), TABLES, "            card_at(numbers, tutor.card)?\n", ""),
    "a tutor for the next draw: what it finds is not held": (
        refusal("a tutor for the next draw that finds no card"), TABLES, "            cards_at(numbers, tutor.finds)?\n",
        ""),
    "a tutor for the next draw: a key that is not known is passed over": (
        refusal("a tutor for the next draw with a key more"), WIRE,
        "@std.Json(deny_unknown_fields)\npub struct TopTutor {", "pub struct TopTutor {"),
    # --- What is read off the source alone ---
    "a card's number is asked for outside the trace": (
        ("goldfish_source", "test_a_number_becomes_an_id_in_one_place", ""), GAME, "            only = .Some(id)\n",
        "            only = .Some(id)\n            let _ = id.number()\n"),
    "a new early exit has no verdict": (
        ("goldfish_source", "test_every_early_exit_has_a_verdict", "none"), GAME,
        "    let lands = goldfish.ids.CardSet.new()\n",
        "    if game.hand.is_empty() { return .None }\n    let lands = goldfish.ids.CardSet.new()\n"),
    # --- The tests' own record, and the places they ask Python for ---
    "the tests read a record with a game more": (
        check("test_the_tests_record_is_refused_before_a_game_is_played", "one game more, and no hash that is right"),
        *UNHELD),
    "the tests read a record without its last chunk": (
        check("test_the_tests_record_is_refused_before_a_game_is_played", "without the last chunk"), *UNHELD),
    "a game of two terms in the hand is one of another term": (
        ("goldfish_blood", "test_two_terms_of_the_order_beside_each_other", "usable-new_colours"), HELD_TO,
        'LOW: land(LOW, "WG"), HIGH: land(HIGH, "WR", **TAPPED)}, [4, 5, 5, 7]),',
        'LOW: land(LOW, "WR"), HIGH: land(HIGH, "WR", **TAPPED)}, [4, 5, 5, 7]),'),
    "a game of two terms in the library is one of another term": (
        ("goldfish_blood", "test_two_terms_of_the_order_beside_each_other", "free-colours"), HELD_TO,
        'LOW: land(LOW, "WC"), HIGH: land(HIGH, "WR", pays_life=True)}, [4, 5, 5]),',
        'LOW: land(LOW, "WR"), HIGH: land(HIGH, "WR", pays_life=True)}, [4, 5, 5]),'),
    # --- The check, and the table of its labels ---
    "the record's limited games are not looked at": (
        OTHER_RECORD, CHECK, '{"seed": chunk.seed, **limits}',
        '{"seed": chunk.seed, "limited_mulligan": limits["limited_mulligan"]}'),
    "the record's limited games of the mulligan are not looked at": (
        check("test_a_record_of_other_games_stops_it_before_the_binary_is_asked", "one more in a mulligan"), CHECK,
        '{"seed": chunk.seed, **limits}', '{"seed": chunk.seed, "limited": limits["limited"]}'),
    "nor are those of a whole chunk": (
        check("test_a_whole_chunk_is_held_to_each_part_of_its_record", "limited_mulligan"), CHECK,
        '{"seed": chunk.seed, **limits}', '{"seed": chunk.seed, "limited": limits["limited"]}'),
    "the binary is asked before the record is looked at": (OTHER_RECORD, CHECK, *ASKED_FIRST),
    "the binary is asked before a whole chunk's record is looked at": (
        check("test_a_chunk_is_a_whole_one_or_the_beginning_of_a_longer_one"), CHECK, *ASKED_FIRST),
    "the record's seed is not looked at": (
        OTHER_RECORD, CHECK, '{"seed": chunk.seed, **limits}', '{**limits}'),
    "a whole chunk's record is not looked at": (
        check("test_a_whole_chunk_is_held_to_each_part_of_its_record"), CHECK,
        "{\"games\": chunk.games, **goldfish_recorded.told(recorded)}", '{"games": chunk.games}'),
    "a chunk that the record has fewer games of is the beginning of one": (
        check("test_a_chunk_is_a_whole_one_or_the_beginning_of_a_longer_one", "of fewer games than are played"), CHECK,
        'begun = chunk.games < told["games"]', 'begun = chunk.games != told["games"]'),
    "a limited game past a whole chunk's last is passed over": (
        check("test_a_chunk_is_a_whole_one_or_the_beginning_of_a_longer_one", "with a limited game past its last"), CHECK,
        "    else:\n        found |= ", "    told = told | {\"limited\": [place for place in told[\"limited\"] if "
        "place < chunk.games]}\n    if not begun:\n        found |= "),
    "the record's chunks are not held to the export's": (
        CHUNKS, CHECK, 'if (chunk["seed"], chunk["games"]) != (seeded.seed, seeded.games):', "if False:"),
    "the record's chunks are held by their games alone": (
        check("test_a_record_of_other_chunks_than_the_export_s_is_refused", "another seed-10000"), CHECK,
        '(chunk["seed"], chunk["games"]) != (seeded.seed, seeded.games)', 'chunk["games"] != seeded.games'),
    "the record's chunks are held by their seeds alone": (
        CHUNKS, CHECK, '(chunk["seed"], chunk["games"]) != (seeded.seed, seeded.games)', 'chunk["seed"] != seeded.seed'),
    "a limited game that the record's chunk has not is taken": (
        CHUNKS, CHECK, "if past := [game for game in chunk[part] if game >= seeded.games]:", "if past := []:"),
    "a limited game is taken that is one past the last": (
        CHUNKS, CHECK, "if game >= seeded.games]", "if game > seeded.games]"),
    "the limited games of the mulligan are not looked at": (
        CHUNKS, CHECK, "for part in LIMITED:", "for part in LIMITED[:1]:"),
    "no tries for no tries are told as all of them": (
        check("test_one_game_a_deck_where_one_is_refused"), CHECK, 'else "no ratio"', 'else "100.0%"'),
    "a game is told by its place among those compared": (
        check("test_a_game_behind_a_limited_one_is_told_by_its_place_in_the_chunk"), CHECK,
        "difference(python, blood, places):", "difference(python, blood, [*range(len(places))]):"),
    "the refused games are not counted": (
        RIGHT, CHECK, "return Held(len(python), len(limited),", "return Held(len(python), 0,"),
    "a limited game that is played is passed over": (
        check("test_a_limited_game_that_is_played_is_told"), CHECK, "        if not refused:", "        if False:"),
    "a limited game that is refused otherwise is not told by its number": (
        OTHERWISE, CHECK, "game {place}: not refused", "a game: not refused"),
    "the chunks played whole and the others are told the other way round": (
        check("test_how_many_chunks_are_held_to_their_hashes", "700"), CHECK, "int(not begun), int(begun)",
        "int(begun), int(not begun)"),
    "each chunk is told as a whole one": (
        check("test_how_many_chunks_are_held_to_their_hashes", "9999"), CHECK, "{total.whole} whole",
        "{total.whole + total.begun} whole"),
    "a refusal in other words is the step's": (
        OTHERWISE, CHECK, REFUSED, '(done.returncode, done.stdout) != (run.REFUSED, "")'),
    "a refusal with an answer is the step's": (
        OTHERWISE, CHECK, REFUSED, "(done.returncode, done.stderr.splitlines()[-1:]) != (run.REFUSED, [LEFT_OUT])"),
    "a refusal with another exit code is the step's": (
        OTHERWISE, CHECK, REFUSED, '(done.stdout, done.stderr.splitlines()[-1:]) != ("", [LEFT_OUT])'),
    "no game differs": (TOLD_FIRST, CHECK, "        if ours != theirs:\n", "        if False:\n"),
    "the tries are both the binary's": (
        RIGHT, CHECK, "sum(ours for ours, _ in tries)", "sum(theirs for _, theirs in tries)"),
    "the games with fewer tries are not counted": (RIGHT, CHECK, "sum(theirs < ours for", "sum(theirs < 0 * ours for"),
    "a deck is played with its tutors": (
        check("test_which_rules_a_deck_is_played_by"), CHECK, "goldfish_recorded.WITHOUT_TUTORS if tutors else ", ""),
    "a fault is told and the check goes on": (
        FAULT, CHECK, "                sys.exit(str(fault))\n            total",
        "                print(fault)\n                continue\n            total"),
    "more games than the record has are played": (
        BEFORE, CHECK, "if not 1 <= args.games <= goldfish_reference.exporter.GOLDFISH_GAMES:", "if args.games < 1:"),
    "no game is a number of games": (BEFORE, CHECK, "if not 1 <= args.games", "if not 0 <= args.games"),
    "a label of another table is taken": (
        BEFORE, CHECK, "def rules_of(", "goldfish_run.STEPS |= goldfish_run.STAGES\n\n\ndef rules_of("),
    "another file than the one recorded is run": (
        BEFORE, CHECK, "binary = run.binary_of(args.label, stages=goldfish_run.STEPS)",
        "binary = goldfish_run.STEPS[args.label].binary"),
    "a label of a step is one of the stages": (
        check("test_a_label_of_a_step_is_timed_by_no_benchmark"), RUN, "# The decks whose tables each reads: ",
        "STAGES |= STEPS\n# The decks whose tables each reads: "),
}
TRAPS = "made by hand: the binary traps"
HAND_MADE = {
    "made by hand: does not build": (
        ANVIL, GAME, "if lands.len() < 2 { return only }", "if lands.len() < { return only }"),
    "made by hand: changes nothing": (ANVIL, GAME, "/// Casts the next spell", "/// Casts a spell"),
    "made by hand: the set-up of the test fails": (RIGHT, RUN, STAGE.sha1, "0" * 40),
    "made by hand: the binary refuses what is right": (
        ANVIL, WIRE, "priv const VERSION: u64 = 2", "priv const VERSION: u64 = 3"),
    "made by hand: the binary plays and ends with exit 1": (
        ANVIL, MAIN, "write_out(out.finish())?\n        0\n", "write_out(out.finish())?\n        1\n"),
    "made by hand: the binary ends with exit 1 where an assertion looks at it": (
        refusal("a seed"), MAIN, "priv const REFUSED: u8 = 2", "priv const REFUSED: u8 = 1"),
    TRAPS: (ANVIL, GAME, "if lands.len() < 2 { return only }", "assert lands.len() > 99\n    return only"),
}


def parts(title: str) -> tuple[tuple[str, str, str], list[tuple[str, str, str]]]:
    test, *rest = (EDITS | HAND_MADE)[title]
    return test, [tuple(rest[at:at + 3]) for at in range(0, len(rest), 3)]


def built(engine: Path) -> str | None:
    """Builds the copy's source and puts its sha1 into the copy's table, or says why not."""
    (engine / "goldfish/build").unlink()
    (engine / "goldfish/build/rules-1").mkdir(parents=True)
    binary = engine / "goldfish/build/rules-1/goldfish"
    done = subprocess.run([BLOOD, "build", *STAGE.flags, "-o", binary], cwd=engine / "goldfish", capture_output=True,
                          stdin=subprocess.DEVNULL, text=True, env=os.environ | {"BLOOD_TOOLCHAIN_AUTO": "0"})
    if done.returncode or not binary.exists():
        return mutate_harness.masked(done.stdout + done.stderr)
    table = (engine / RUN).read_text()
    assert table.count(STAGE.sha1) == 1
    (engine / RUN).write_text(table.replace(STAGE.sha1, run.sha1(binary.read_bytes())))
    return None


def ran(folder: Path, test: tuple[str, str, str]) -> tuple[int, str]:
    file, name, case = test
    plugins = (HERE, CATCH_UP, CATCH_UP.parent / "goldfish_step2_scripts")
    done = subprocess.run(
        [sys.executable, "-B", "-m", "pytest", "-q", "-rf", "-p", "outcome", "-p", "mutate_harness", "-p", "picked", "-p",
         "no:cacheprovider", f"experiments/blood-engine/tests/test_{file}.py"], cwd=folder, text=True,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=os.environ | {
            "PYTHONPATH": ":".join(map(str, plugins)), "PICKED_TEST": name, "PICKED_CASE": case,
            "BLOOD_PARITY_GAMES": "320"})
    return done.returncode, done.stdout


def tried(title: str | None, work: Path) -> tuple[bool, str]:
    """Under the edit, or under none each test once: whether it is as it should be, and what to say of it."""
    if title is None:
        mutate_harness.tree(work / "none")
        tests = sorted({edit[0] for edit in EDITS.values()})
        ends = {test: ran(work / "none", test) for test in tests}
        wrong = "".join(f"\n  {test}: {code}" for test, (code, said) in ends.items() if code or " passed" not in said)
        return not wrong, f"no edit: {len(tests)} tests, exit codes {sorted({code for code, _ in ends.values()})}{wrong}"
    test, edits = parts(title)
    engine = mutate_harness.tree(folder := work / str(list(EDITS | HAND_MADE).index(title)))
    for file, text, new in edits:
        source = (engine / file).read_text()
        if source.count(text) != 1 or text == new:
            return False, f"{title}: {source.count(text)} times in {file}: {text}"
        (engine / file).write_text(source.replace(text, new))
    files = ", ".join(sorted({file for file, _, _ in edits}))
    if files.endswith(".blood") and (why := built(engine)):
        return False, f"{title} ({files}): DOES NOT BUILD\n  " + "\n  ".join(why.splitlines()[:6])
    _, said = ran(folder, test)
    shutil.rmtree(folder)
    if files.endswith(".blood") and (codes := re.findall(r"^ENDED (-?\d+)$", said, re.M)):
        return False, f"{title} ({files}): AN ERROR OF THE RUN, the binary ended with exit {', '.join(codes)}"
    how, lines = outcome.verdict(said)
    trapped = how.startswith("RAISES") and re.search(r": BloodError: exit 101:", lines[0])
    failed = re.search(rf"^FAILED \S*test_{test[0]}\.py::{test[1]}\b", said, re.M)
    lines = [line.replace("experiments/blood-engine/tests/", "")[:220] for line in lines[:1]]
    how = "the binary traps" if trapped else how
    return bool(failed) and (how == "fails at an assertion" or bool(trapped)), "\n  ".join(
        [f"{title} ({files}): {how}", *lines])


def main() -> int:
    if unknown := [title for title in sys.argv[1:] if title not in EDITS | HAND_MADE]:
        sys.exit(f"no such edit: {unknown}; those there are: {list(EDITS | HAND_MADE)}")
    titles, right = sys.argv[1:] or [None, *EDITS], True
    with tempfile.TemporaryDirectory() as folder, ThreadPoolExecutor(6) as pool:
        for good, said in pool.map(tried, titles, [Path(folder)] * len(titles)):
            right &= good
            print(said if good else f"NOT AS IT SHOULD: {said}", flush=True)
    print(f"{len([title for title in titles if title])} edits, {'each' if right else 'NOT each'} as it should be")
    return int(not right)


if __name__ == "__main__":
    sys.exit(main())
