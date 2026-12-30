"""The tables of a goldfish request (adapter/goldfish_tables.py): that they hold
all that anvil-chorus's and zada-hedron-grinder's games read, and that what the
port does not play is refused by name. No Blood binary is run.

    uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_goldfish_tables.py
"""

import ast
import copy
import sys
import types
from dataclasses import replace

import pytest

import goldfish_fields
import goldfish_reference
from goldfish_reach import functions_of_a_game
from goldfish_schema import Only, Unread
from goldfish_tables import (COLOURS, COMBO_LINE, CONTEXT, DELIVERY, FETCH, LINE, MODULE, PROFILE, READY_HASTE, SLOT,
                             USE, Card, ComboLine, Cost, Fetch, Haste, LandSearch, ManaOnCast, NeedsLandType,
                             NeedsLegendaryCreature, OtherLandsAtMost, Piece, Supply, Tables, Tapped, Unsupported,
                             Untapped, tables_of)
from goldfish_wire import Seeded

exporter = goldfish_reference.exporter
ANVIL, ZADA = map(goldfish_reference.load, ("anvil-chorus", "zada-hedron-grinder"))
SOL_RING, STOIC, HORN = "Sol Ring", "Stoic Farmer", "Herald's Horn"


def tables(context: dict = ANVIL.context, decklist: list[str] = ANVIL.decklist,
           threshold: int = ANVIL.threshold) -> Tables:
    return tables_of(decklist, context, threshold)


def of_deck(deck: goldfish_reference.Deck) -> Tables:
    return tables_of(deck.decklist, deck.context, deck.threshold)


# --- What they hold ---


def test_cards_read_by_hand():
    # Not reached end to end: a run compares games, and a field that no game shows can be wrong in it.
    held = tables()
    cards = {card.name: card for card in held.cards}
    free = dict(generic=0, W=0, U=0, B=0, R=0, G=0, C=0)

    def card(name: str, **said) -> Card:
        plain = dict(
            name=name, mana_value=0, cost=Cost(**free), colours="", is_land=False, is_permanent=True,
            is_creature=False, is_legendary=False, is_interaction=False, is_threat=False, is_draw=False, makes=[],
            mana_delay=0, taps_for_mana=False, vigilance=False, enters_tapped=False, entry=None, land_types=[],
            library_land=False, library_basic=False, library_types=[], search=None, draws=0, impact=0, combat=0,
            tap_used=False, reserved=False, mulligan_keep=False, line_member=False, early=False)
        return Card(**plain | said)
    # From each card's text; a creature's ``combat`` is its mana value (mana_value_combat: no keyword here adds
    # to it). ``impact`` and the threat and draw flags are the goldfish's own scores, not compared here.
    for expected in (
            card(SOL_RING, mana_value=1, cost=Cost(**free | dict(generic=1)), makes=["C", "C"], taps_for_mana=True),
            card("Plains", is_land=True, makes=["W"], taps_for_mana=True, land_types=["Plains"], library_land=True,
                 library_basic=True, library_types=["Plains"], entry=Untapped()),
            card("Castle Ardenvale", is_land=True, makes=["W"], taps_for_mana=True, library_land=True,
                 entry=NeedsLandType(types=["Plains"])),
            card("Minas Tirith", is_land=True, is_legendary=True, makes=["W"], taps_for_mana=True, library_land=True,
                 entry=NeedsLegendaryCreature()),
            card(STOIC, mana_value=4, cost=Cost(**free | dict(generic=3, W=1)), colours="W", is_creature=True, combat=4,
                 search=LandSearch(to_battlefield=0, to_hand=1, basic_only=True, types=["Plains"], enters_tapped=True)),
            card("Solemn Simulacrum", mana_value=4, cost=Cost(**free | dict(generic=4)), is_creature=True, combat=4,
                 search=LandSearch(to_battlefield=1, to_hand=0, basic_only=True, types=[], enters_tapped=True)),
            card("Dáin, Lord of the Iron Hills", mana_value=2, cost=Cost(**free | dict(generic=1, W=1)), colours="W",
                 is_creature=True, is_legendary=True, combat=2, vigilance=True),
            # Its {T} draw is activated on the turn it is cast.
            card("The One Ring", mana_value=4, cost=Cost(**free | dict(generic=4)), is_legendary=True, draws=1,
                 enters_tapped=True),
            card("Cathars' Crusade", mana_value=5, cost=Cost(**free | dict(generic=3, W=2)), colours="W",
                 mulligan_keep=True, line_member=True),
            card(HORN, mana_value=3, cost=Cost(**free | dict(generic=3)), early=True)):
        found = cards[expected.name]
        assert replace(found, impact=0, is_threat=False, is_draw=False) == expected
    assert [card.name for card in held.cards if card.reserved] == ["Enlightened Tutor"]
    assert cards["Emeria's Call // Emeria, Shattered Skyclave"].is_land      # played as its land face
    assert (held.turns, held.lethal_damage, held.meaningful_pressure, held.commander_colours) == (10, 40, 6, "W")


def test_numbers_are_places_in_name_order():
    # Not reached end to end: a tie that another order would break otherwise is rare in the games.
    held = tables()
    names = [card.name for card in held.cards]
    assert names == sorted(set(ANVIL.decklist) | {"Fíli the Pathfinder"})
    assert names.index("Fíli the Pathfinder") > names.index("Felidar Guardian")
    assert [names[number] for number in held.decklist] == ANVIL.decklist     # every copy, in order
    assert held.decklist.count(names.index("Plains")) > 20
    assert names[held.commander] == "Fíli the Pathfinder"
    [line] = held.assembly_lines
    assert [[names[number] for number in slot] for slot in line.slots] == [
        ["Felidar Guardian"], ["Restoration Angel"], ["Cathars' Crusade"]]


def test_zadas_lines_read_by_hand():
    # Not reached end to end, as above: from each card's text and cost.
    held = of_deck(ZADA)
    names = [card.name for card in held.cards]
    number = names.index

    def cost(generic: int, red: int) -> Cost:
        return Cost(**dict.fromkeys(COLOURS, 0) | dict(generic=generic, R=red))

    def supplies(*of: tuple[str, str, Cost]) -> list[Supply]:
        return [Supply(card=number(card), role=role, cost=paid) for card, role, paid in of]
    # Conspicuous Snoop {R}{R} on the battlefield since an earlier turn, or with haste; Goblin Recruiter {1}{R} cast;
    # Impact Tremors {1}{R}. Goblin Matron ({2}{R}) finds a Goblin and Gamble ({R}) any card, each into the hand;
    # Underworld Breach ({1}{R}) lets a card be cast from the graveyard. Each with the piece's own cost.
    assert held.combo_lines[0] == ComboLine(
        pieces=[
            Piece(card=number("Conspicuous Snoop"), cost=cost(0, 2), cast_from_hand=False, supplies=supplies(
                ("Goblin Matron", "tutor", cost(2, 3)), ("Gamble", "tutor", cost(0, 3)),
                ("Underworld Breach", "recursion", cost(1, 3)))),
            Piece(card=number("Goblin Recruiter"), cost=cost(1, 1), cast_from_hand=True, supplies=supplies(
                ("Goblin Matron", "tutor", cost(3, 2)), ("Gamble", "tutor", cost(1, 2)),
                ("Underworld Breach", "recursion", cost(2, 2)))),
            Piece(card=number("Impact Tremors"), cost=cost(1, 1), cast_from_hand=False, supplies=supplies(
                ("Gamble", "tutor", cost(1, 2)), ("Underworld Breach", "recursion", cost(2, 2))))],
        ready=[number("Conspicuous Snoop")],
        haste_static=[number("Goblin Chieftain"), number("Howlsquad Heavy")],
        haste_instants=[Haste(card=number("Expedite"), cost=cost(0, 1)),
                        Haste(card=number("Crimson Wisps"), cost=cost(0, 1))])
    assert len(held.combo_lines) == 8 and not any(line.ready for line in held.combo_lines[2:])
    # An assembly asks for the tutor's cost alone.
    snoop = held.assembly_lines[1]
    assert [[names[card] for card in slot] for slot in snoop.slots[:2]] == [["Conspicuous Snoop"], ["Goblin Recruiter"]]
    assert snoop.fetches[0] == [
        Fetch(tutor=number(tutor), member=number("Conspicuous Snoop"), cost=paid)
        for tutor, paid in (("Goblin Matron", cost(2, 1)), ("Gamble", cost(0, 1)))]
    # "Whenever you cast a spell, add {R}."
    assert held.mana_on_cast == [ManaOnCast(card=number("Birgi, God of Storytelling // Harnfel, Horn of Bounty"),
                                            makes=["R"])]
    # "If you control two or more other lands, this land enters the battlefield tapped."
    assert held.cards[number("Den of the Bugbear")].entry == OtherLandsAtMost(lands=1)
    # Spells that target one creature and no more; Goblin Bombardment, a permanent, and Grapeshot are none.
    assert [names[card] for card in held.copy_engine.copied] == [
        "Ancestors' Aid", "Ancestral Anger", "Crimson Wisps", "Expedite", "Fists of Flame", "Witch's Mark"]
    # The creatures are counted as any instant or sorcery is cast.
    spells = {names[card] for card in held.copy_engine.spells}
    assert {"Expedite", "Witch's Mark", "Grapeshot", "Gamble", "Krenko's Command"} <= spells
    assert not spells & {"Goblin Bombardment", "Siege-Gang Commander", "Zada, Hedron Grinder", "Mountain"}
    makers = {names[each.card]: each.tokens for each in held.copy_engine.makers}
    assert (makers["Siege-Gang Commander"], makers["Krenko's Command"]) == (3, 2)
    assert {"Zada, Hedron Grinder", "Siege-Gang Commander"} <= {names[card] for card in held.copy_engine.creatures}
    assert {"Expedite", "Mountain"} & {names[card] for card in held.copy_engine.creatures} == set()


def test_what_each_reducer_matches():
    # Not reached end to end: few games have Maskwood Nexus out (results-stage2.md).
    held = tables()
    names = [card.name for card in held.cards]
    horn, pearl = (next(each for each in held.reducers if names[each.card] == name)
                   for name in (HORN, "Pearl Medallion"))
    assert (horn.generic, pearl.generic) == (1, 1)
    matched = {name: [names.index(name) in each for each in (horn.matches, horn.matches_every_type, pearl.matches)]
               for name in (STOIC, "Mirror Entity", "Solemn Simulacrum", "Cathars' Crusade", SOL_RING)}
    assert matched == {
        STOIC: [True, True, True],                      # a white Dwarf
        "Mirror Entity": [True, True, True],            # changeling: every type, always
        "Solemn Simulacrum": [False, True, False],      # a colourless Golem: every type beside Maskwood Nexus
        "Cathars' Crusade": [False, False, True],       # no creature
        SOL_RING: [False, False, False]}
    assert [names[number] for number in held.convoke] == ["Bennie Bracks, Zoologist"]
    assert [names[number] for number in held.every_type_cards] == ["Maskwood Nexus"]


@pytest.mark.parametrize("deck", [ANVIL, ZADA], ids=lambda deck: deck.deck_id)
def test_the_tables_alone_give_the_same_games(deck):
    """Python plays on a context and module values made from the tables: every
    record, question and count of work is as from its own, and a read of what they
    do not hold stops the game. So they are enough, for what these games execute."""
    held = of_deck(deck)
    expected = [game for seed in goldfish_fields.SEEDS
                for game in goldfish_reference.play(deck, Seeded(seed=seed, games=160), "digest")[0]]
    assert goldfish_fields.played(held, 160) == expected
    # The two values of the module that they carry are read off them, not off the exporter.
    for wrong in (dict(lethal_damage=1), dict(turns=held.turns - 1)):
        assert goldfish_fields.played(replace(held, **wrong), 20) != goldfish_fields.played(held, 20)


@pytest.mark.parametrize("use", [bool, len, iter, lambda value: value[0], lambda value: 1 in value,
                                 lambda value: value.name, lambda value: value == 1, lambda value: value()])
def test_a_value_that_the_tables_do_not_hold_cannot_be_used(use):
    # Not reached end to end: no game uses one, which is what the test above relies on this for.
    with pytest.raises(AssertionError, match="a game uses LOTUS_TOKEN, which the tables do not hold"):
        use(goldfish_fields.NotHeld("LOTUS_TOKEN"))


def test_a_key_that_the_tables_do_not_hold_cannot_be_read():
    # Not reached end to end, for the same reason.
    card = goldfish_fields.context_of(tables())["profiles"][SOL_RING]
    assert (card["cmc"], card.get("stationBody"), card.get("givesUp", 0)) == (1, False, 0)
    for read in (lambda: card["subtypes"], lambda: card.get("subtypes"), lambda: card.get("urzaKeep"),
                 lambda: card["typeLine"], lambda: card["changeling"], lambda: "cmc" in card):
        with pytest.raises(AssertionError, match="a game (reads '(subtypes|urzaKeep|typeLine|changeling)', which|"
                                                 "asks whether 'cmc')"):
            read()


def test_a_key_of_a_line_or_of_its_tutor_that_the_tables_do_not_hold_cannot_be_read():
    # Not reached end to end, for the same reason.
    context = goldfish_fields.context_of(of_deck(ZADA))
    [fetch, *_] = [each for line in context["assemblyLines"] for tutors in line["fetches"] for each in tutors]
    [supply, *_] = [each for line in context["comboLines"] for ways in line["deliveries"].values() for each in ways]
    assert not fetch["use"]["extra"] and not supply["use"]["extra"]
    for read in (lambda: fetch["use"]["mode"], lambda: supply["use"]["mode"],
                 lambda: context["comboLines"][0]["deckCards"],
                 lambda: context["assemblyLines"][0]["requiresCommander"],
                 lambda: context["assemblyLines"][0]["slots"][0]["noPriority"]):
        with pytest.raises(AssertionError, match="a game reads '(mode|deckCards|requiresCommander|noPriority)', which"):
            read()


@pytest.mark.parametrize("ask, answer", [
    (lambda words: "Creature" in words, True), (lambda words: "Land" in words, False),
    (lambda words: {"Legendary", "Creature"} <= words, True), (lambda words: {"Land", "Creature"} <= words, False),
    (lambda words: "Artifact" in words, "'Artifact'"), (lambda words: {"Artifact", "Land"} <= words, "'Artifact'"),
    (lambda words: {"Creature"} & words, "all of a card's types"), (list, "all of a card's types")])
def test_the_types_of_a_card_that_the_tables_do_not_hold_cannot_be_asked_for(ask, answer):
    # Not reached end to end, for the same reason.
    words = goldfish_fields.context_of(tables())["profiles"]["Fíli the Pathfinder"]["typeWords"]
    if isinstance(answer, bool):
        assert ask(words) is answer
        return
    with pytest.raises(AssertionError, match=f"a game asks (whether a card is of type |for ){answer}"):
        ask(words)


def test_the_defaults_that_the_module_gave_at_import_are_known():
    # Not reached end to end: no game of the two decks calls the function.
    functions = functions_of_a_game()
    defaults = {(name, value.id) for name, function in functions.items() for node in ast.walk(function)
                if isinstance(node, (ast.FunctionDef, ast.Lambda)) for each in (*node.args.defaults,
                                                                                 *filter(None, node.args.kw_defaults))
                for value in ast.walk(each) if isinstance(value, ast.Name) and value.id in MODULE.keys}
    assert defaults == {("entry_trigger_times", "ENTRY_TRIGGER_DOUBLER")}
    assert {name for name, _ in defaults} == set(goldfish_fields.DEFAULTED)
    with goldfish_fields.playing_from(tables()):
        with pytest.raises(AssertionError, match="a game uses entry_trigger_times"):
            exporter.entry_trigger_times([])


# --- What the schema names ---


def module_reads(functions: dict[str, ast.AST]) -> dict[str, set[int]]:
    """The exporter's values, no functions or classes, that they name, with the lines."""
    found = {}
    for node in functions.values():
        for name in ast.walk(node):
            if isinstance(name, ast.Name) and isinstance(name.ctx, ast.Load) and name.id in vars(exporter):
                value = vars(exporter)[name.id]
                if not isinstance(value, (type, types.FunctionType)):
                    found.setdefault(name.id, set()).add(name.lineno)
    return found


def test_the_schema_names_every_module_value_a_game_can_read():
    # Not reached end to end: no game reads all that a game can.
    reads = module_reads(functions_of_a_game())
    standard = {"random", "re", "itertools", "enum"}
    assert reads.keys() - standard == MODULE.keys.keys()
    assert {"LOTUS_TOKEN", "CREATURE_ENTRY_TRIGGERS", "NUM_TURNS"} <= reads.keys()


@pytest.mark.parametrize("deck", [ANVIL, ZADA], ids=lambda deck: deck.deck_id)
def test_no_line_that_a_deck_executes_names_a_value_said_to_be_unread(deck):
    # Not reached end to end: a value can be read and change no game.
    functions = functions_of_a_game()
    executed = set()

    def line(code: types.CodeType, number: int):
        if code.co_filename == exporter.__file__:
            executed.add(number)
        return sys.monitoring.DISABLE
    tool, events = sys.monitoring.PROFILER_ID, sys.monitoring.events
    sys.monitoring.use_tool_id(tool, "goldfish lines")
    try:
        sys.monitoring.restart_events()             # those that the deck before turned off
        sys.monitoring.register_callback(tool, events.LINE, line)
        sys.monitoring.set_events(tool, events.LINE)
        goldfish_reference.play(deck, Seeded(seed=14599011, games=300))
    finally:
        sys.monitoring.set_events(tool, 0)
        sys.monitoring.free_tool_id(tool)
    read = {name for name, lines in module_reads(functions).items() if lines & executed}
    assert {"NUM_TURNS", "SPELL_COST_REDUCER_COLOURS"} <= read
    assert ({"PIECE_SUPPLY", "COST_KEYS"} if deck is ZADA else {"CAST_TURN_ACTIVATION_DRAW"}) <= read
    assert not {name for name in read if isinstance(MODULE.keys.get(name), Unread)}


# --- What is refused ---


def changed(edit, deck: goldfish_reference.Deck = ANVIL) -> dict:
    """The deck's context, a copy of its own, after ``edit``."""
    context = copy.deepcopy(deck.context)
    edit(context)
    return context


def profile(name: str, /, **values):
    return lambda context: context["profiles"][name].update(values)


def of_context(**values):
    return lambda context: context.update(values)


def reducer(entry: dict):
    return lambda context: context["spellCostReducers"]["reducers"].update({HORN: entry})


def line(**values):
    return lambda context: context["assemblyLines"][0].update(values)


def slot(**values):
    return lambda context: context["assemblyLines"][0]["slots"][0].update(values)


def of_reducers(**values):
    return lambda context: context["spellCostReducers"].update(values)


def search(**values):
    return lambda context: context["profiles"][STOIC]["landRamp"].update(values)


COST = ANVIL.context["profiles"][STOIC]["manaCost"]
ENGINES = ("cascade", "copyEngine", "tokenEngine", "deployEngine", "drawEngines", "amassEngine", "hatchEngine",
           "tokenMakers", "lifeGainEngine", "hasteSources", "combatModifiers", "pingEngine", "landEngine")
REFUSED = {
    # An engine, and what a deck with combo lines has.
    **{f"engine {engine}": (of_context(**{engine: {"a": 1}}), engine) for engine in ENGINES},
    "a combo line of other keys": (of_context(comboLines=[{"pieces": ["Sol Ring"]}]), "context: comboLines"),
    "a land kept in the hand": (of_context(handOnlyPieces=frozenset({SOL_RING, "Plains"})),
                                "context: handOnlyPieces=['Plains'] is not cards that are never played as a land"),
    "a tutor that is a name": (lambda context: context["assemblyLines"][0]["fetches"][0].append("Enlightened Tutor"),
                               "assemblyLines: 0: fetches: 0: 0='Enlightened Tutor'"),
    "a slot the commander fills": (lambda context: context["assemblyLines"][0]["slots"][0].update(isCommander=True),
                                   "isCommander"),
    # A key or a kind of value that the schema does not have.
    "a new key of the context": (of_context(newEngine=None), "newEngine"),
    "a new key of a profile": (profile(SOL_RING, newKey=0), "Sol Ring: keys that are not known: ['newKey']"),
    "a key gone from a profile": (lambda context: context["profiles"][SOL_RING].pop("cmc"), "['cmc']"),
    "a new key of a line": (lambda context: context["assemblyLines"][0].update(newKey=0), "newKey"),
    "a new key of the reducers": (lambda context: context["spellCostReducers"].update(newKey=0), "newKey"),
    "a number for a flag": (profile(SOL_RING, isDraw=1), "Sol Ring: isDraw=1"),
    "a flag for a number": (profile(SOL_RING, impact=True), "Sol Ring: impact=True"),
    "a 0 for a false": (profile(SOL_RING, landSwap=0), "Sol Ring: landSwap=0"),
    "a 1 for a key that may be missing": (profile(SOL_RING, tapUsed=1), "Sol Ring: tapUsed=1 is not True or False"),
    "a 0 for a slot that the commander does not fill": (slot(isCommander=0), "slots: 0: isCommander=0 is not False"),
    "half a mana value": (profile(SOL_RING, cmc=0.5), "Sol Ring: cmc=0.5"),
    "a number below zero": (profile(SOL_RING, combat=-1), "Sol Ring: combat=-1"),
    "a number above 2^31 - 1": (profile(SOL_RING, combat=2**31), "Sol Ring: combat=2147483648"),
    "a letter that is no colour": (profile(SOL_RING, manaAtoms=[frozenset("S")]), "Sol Ring: manaAtoms: 0: 0='S'"),
    "a type that is no land's": (profile("Plains", landTypes=frozenset({"Gate"})), "Plains: landTypes: 0='Gate'"),
    "a name that is not the key's": (profile(SOL_RING, name=STOIC), "Sol Ring: name='Stoic Farmer' is not its key"),
    "a mana of no colour": (profile(SOL_RING, manaAtoms=[frozenset()]), "Sol Ring: manaAtoms: 0=frozenset() is not a"),
    "the commander's colours twice": (of_context(commanderColors=["W", "W"]), "context: commanderColors=['W', 'W']"),
    "no slot": (line(slots=[], fetches=[]), "assemblyLines: 0: slots=[] is not a list of 1 or more"),
    "a slot with no list of tutors": (line(fetches=[[], []]), "assemblyLines: 0: fetches=[[], []] is not a list of "
                                                              "tutors for each of 3 slots"),
    "a card's reducer for which there is no card": (of_reducers(reducers={"Absent": {}}), "reducers: Absent"),
    # What a card costs.
    "{X}": (profile(STOIC, manaCost={**COST, "X": 1}), "Stoic Farmer: manaCost"),
    "a cost that is no dict": (profile(STOIC, manaCost=4), "Stoic Farmer: manaCost=4"),
    "a False for {X}": (profile(STOIC, manaCost={**COST, "X": False}), "Stoic Farmer: manaCost: X=False"),
    "a total that is a float": (profile(STOIC, manaCost={**COST, "total": 4.0}), "Stoic Farmer: manaCost: total=4.0"),
    "a True for a pip": (profile(STOIC, manaCost={**COST, "W": True}), "Stoic Farmer: manaCost: W=True"),
    "generic mana below zero": (profile(STOIC, manaCost={**COST, "generic": -3, "total": -2}), "manaCost: "),
    "a hybrid symbol": (profile(STOIC, manaCost={**COST, "hybrid": [frozenset("GW")]}), "Stoic Farmer: manaCost"),
    "a total that is not the sum": (profile(STOIC, manaCost={**COST, "total": 9}), "Stoic Farmer: manaCost"),
    # How a land enters, and what a search finds.
    "an entry rule by a count": (profile("Plains", landEntry=("basicsAtLeast", 2)),
                                 "Plains: landEntry: 0='basicsAtLeast'"),
    "an entry rule by half a count": (profile("Plains", landEntry=("otherLandsAtMost", 0.5)),
                                      "Plains: landEntry: 1=0.5"),
    "a mana as a spell is cast of no colour": (profile(SOL_RING, manaOnCast=[1]), "Sol Ring: manaOnCast: 0=1"),
    "an entry rule with no types": (profile("Plains", landEntry=("anyType",)), "Plains: landEntry=('anyType',) is not"),
    "an entry rule in a list": (profile("Plains", landEntry=["untapped"]), "Plains: landEntry=['untapped']"),
    "an entry rule's types in a list": (profile("Plains", landEntry=("anyType", ["Plains"])),
                                        "Plains: landEntry: 1=['Plains']"),
    "an entry rule's type that is no land's": (profile("Plains", landEntry=("anyType", frozenset({"Gate"}))),
                                               "Plains: landEntry: 1: 0='Gate'"),
    "a land with no entry rule": (profile("Plains", landEntry=None), "entry=None is not how a land enters: Plains"),
    "a search that is no dict": (profile(STOIC, landRamp=[1]), "Stoic Farmer: landRamp=[1]"),
    "a flag for a search's count": (search(count=False), "Stoic Farmer: landRamp: count=False"),
    "a float for a search's hand": (search(toHand=1.0), "Stoic Farmer: landRamp: toHand=1.0"),
    "a 1 for a search's basics": (search(basicOnly=1), "Stoic Farmer: landRamp: basicOnly=1"),
    "a None for how a search's land enters": (search(entersTapped=None), "Stoic Farmer: landRamp: entersTapped=None"),
    "a search's types in a list": (search(allowedSubtypes=["Plains"]), "landRamp: allowedSubtypes=['Plains']"),
    "a search for a land of each type": (search(perType=["Plains"]), "Stoic Farmer: landRamp: perType"),
    "a search for lands that share a type": (search(sharedType=True), "Stoic Farmer: landRamp: sharedType"),
    "a search that gives up a land": (search(givesUp=1), "landRamp: keys that are not known: ['givesUp']"),
    # A list or a value of a card that the port does not read.
    **{f"{key} of a card": (profile(SOL_RING, **{key: value}), f"Sol Ring: {key}=") for key, value in {
        "manaOnce": [{"C"}], "onceLeaves": True, "onceRearm": {"generic": 3}, "manaBoard": [("extra",)],
        "manaLandfall": [{"G"}], "manaOneColour": True, "manaTurns": 3, "imprint": {"kind": "a"},
        "landEntryCost": {"count": 1}, "landFaces": [1], "landFetch": {"count": 1}, "landCrack": {"count": 1},
        "eachLandIs": "Swamp", "landGrant": {"W"}, "enchantsLandType": "Forest", "neverPlayed": True, "landSwap": True,
        "conditionalCreature": True, "creatureDevotion": ({"R"}, 5), "manaReserve": True, "landEngineHeld": True,
        "stationBody": True, "xPaid": 2}.items()},
    # A reduction of another kind.
    "a reduction of a colour": (reducer({"amount": {"W": 1}, "spells": "creature"}), "Herald's Horn: amount"),
    "affinity": (reducer({"amount": "affinity", "spells": "creature"}), "Herald's Horn: amount='affinity'"),
    "an amount that is a flag": (reducer({"amount": True, "spells": "creature"}), "Herald's Horn: amount=True"),
    "a filter that is no text": (reducer({"amount": 1, "spells": None}), "Herald's Horn: spells=None"),
    "a filter that there is not": (reducer({"amount": 1, "spells": "odd"}), "Herald's Horn: spells='odd'"),
    "a creature type that is no text": (reducer({"amount": 1, "spells": "creature", "creatureType": 5}),
                                        "Herald's Horn: creatureType=5"),
    "a reducer with no filter": (reducer({"amount": 1}), "Herald's Horn: keys that are not known: []; keys"),
    "a 1 for convoke's self": (reducer({"amount": "convoke", "self": 1}), "Herald's Horn: self=1"),
    "a first spell each turn": (reducer({"amount": 2, "spells": "creature", "firstEachTurn": True}), "firstEachTurn"),
    "a reducer of itself": (reducer({"amount": "greatestPower", "self": True}),
                            "Herald's Horn: amount='greatestPower'"),
    "a free cast": (reducer({"amount": "free", "spells": "colourless"}), "Herald's Horn: amount='free'"),
    # Numbers.
    "damage that a sum cannot hold": (profile(STOIC, combat=2**28), "cards=2684355560 is not 2147483647 or less"),
    "too many different cards": (lambda context: context["profiles"].update(
        {f"Card {number}": {**context["profiles"][SOL_RING], "name": f"Card {number}"} for number in range(185)}),
        "cards=257 is not 256 different cards or fewer"),
    "a commander with no profile": (of_context(commanderName="Nobody"), "commander=['Nobody'] is not cards with"),
}


@pytest.mark.parametrize("family", REFUSED)
def test_refused(family):
    # Not reached end to end: the exporter gives one set-up a deck, and anvil-chorus's holds none of these.
    edit, message = REFUSED[family]
    with pytest.raises(Unsupported) as refusal:
        tables(changed(edit))
    assert message in str(refusal.value)


def combo(**values):
    return lambda context: context["comboLines"][0].update(values)


def delivery(use: dict = {}, **values):
    """The first way to supply Conspicuous Snoop."""
    def edit(context: dict):
        first = context["comboLines"][0]["deliveries"]["Conspicuous Snoop"][0]
        first.update(values)
        first["use"] = first["use"] | use           # an object of its own: a card's use is one in all its lines
    return edit


def fetch(use: dict = {}, **values):
    """The first way to fill the first slot of the first assembly line: Gamble's, for Reiterate."""
    def edit(context: dict):
        first = context["assemblyLines"][0]["fetches"][0][0]
        first.update(values)
        first["use"] = first["use"] | use           # an object of its own: a card's use is one in all its lines
    return edit


def haste(**values):
    return lambda context: context["comboLines"][0]["readyHaste"].update(values)


RED = {"generic": 0, **dict.fromkeys(COLOURS, 0), "R": 1, "total": 1, "X": 0}
FIRST, SECOND, WAY = "comboLines: 0: ", "comboLines: 1: ", "comboLines: 0: deliveries: Conspicuous Snoop: 0: "
LINES_REFUSED = {
    # What Python prices otherwise.
    "a line begun by one piece": (combo(startPiece="Conspicuous Snoop"), f"{FIRST}startPiece='Conspicuous Snoop'"),
    "a piece with {X}": (combo(minX={"Impact Tremors": 1}), f"{FIRST}minX="),
    "a line that needs a creature": (combo(needsCreature=1), f"{FIRST}needsCreature=1"),
    "a line with a cost of its own": (combo(extraCost=RED), f"{FIRST}extraCost="),
    "haste from an Equipment": (haste(equip={"Lightning Greaves": RED}), f"{FIRST}readyHaste: equip="),
    "a way onto the battlefield": (delivery(route="battlefield"), f"{WAY}route='battlefield' is not 'hand'"),
    "a way that takes a card of a kind": (delivery(kinds=("creature",)), f"{WAY}kinds=('creature',)"),
    "a way by a bargain": (delivery(route="bargain", parts=[], kinds=("bargain",)), f"{WAY}route='bargain' is not"),
    "a way that takes a card for a bargain": (delivery(kinds=("bargain",)), f"{WAY}kinds=('bargain',)"),
    "a way that a tutor feeds": (delivery(feeders=["Entomb"]), f"{WAY}feeders=['Entomb'] is not []"),
    "a cast from the graveyard": (delivery(role="permission"), f"{WAY}role='permission'"),
    "a way with a cost that is no mana": (delivery(use={"extra": "sacrifice"}), f"{WAY}use: extra='sacrifice'"),
    "a fetch of a kind of card": (fetch(kinds=("creature",)), "fetches: 0: 0: kinds=('creature',)"),
    "a fetch with a cost that is no mana": (fetch(use={"extra": "discard"}), "fetches: 0: 0: use: extra='discard'"),
    # What a reader of the tables relies on.
    "a way by a piece of the line": (delivery(card="Impact Tremors"), f"{WAY}card='Impact Tremors' is not a card that "
                                                                      "is no piece of the line"),
    "a tutor used up that its line needs": (fetch(card="Grapeshot", use={"frontPermanent": False}),
                                            "fetches: 0: 0: card='Grapeshot' is not a tutor that stays out"),
    "a way by no card": (delivery(card="Entomb"), f"{WAY}card='Entomb' is not a card with a profile"),
    "a fetch by no card": (fetch(card="Entomb"), "fetches: 0: 0: card='Entomb' is not a card with a profile"),
    "a fetch of no card": (fetch(member="Entomb"), "fetches: 0: 0: member='Entomb' is not a card with a profile"),
    "a cost too few": (lambda context: context["comboLines"][1]["costs"].pop(),
                       f"{SECOND}costs="),
    "deliveries too few": (lambda context: context["comboLines"][1]["deliveries"].pop("Goblin Bombardment"),
                           f"{SECOND}deliveries=['Conspicuous Snoop', 'Goblin Recruiter'] is not the line's pieces"),
    "deliveries of another": (combo(pieces=["Conspicuous Snoop", "Goblin Recruiter", "Sol Ring"]),
                              f"{FIRST}pieces: 2='Sol Ring' is not a piece with its deliveries"),
    "another to be ready": (combo(readyPieces=["Sol Ring"]), f"{FIRST}readyPieces: 0='Sol Ring' is not a piece of"),
    "another to be cast": (combo(castFromHand=["Sol Ring"]), f"{FIRST}castFromHand: 0='Sol Ring' is not a piece of"),
    "a piece twice": (combo(pieces=["Impact Tremors"] * 2), f"{FIRST}pieces="),
    "haste from no card": (haste(static=["Fervor"]), f"{FIRST}readyHaste: static: 0='Fervor' is not a card with"),
    "an instant that is no card": (haste(instant={"Fervor": RED}), f"{FIRST}readyHaste: instant: Fervor='Fervor' is"),
    "a cost that is not its sum": (haste(instant={"Expedite": {**RED, "total": 2}}),
                                   f"{FIRST}readyHaste: instant: Expedite="),
    "an engine that copies otherwise": (of_context(copyEngine={"mode": "tap_gate", "tapCost": 1}), "copyEngine="),
    # Numbers.
    "a line past 2^31 - 1": (delivery(parts=[{**RED, "R": 2**31 - 10, "total": 2**31 - 10}]),
                             "is not 2147483647 or less: a card with all that a line can cost"),
    # Each of the two pieces by an instant of its own, 2^30 mana at most.
    "haste for two pieces past 2^31 - 1": (
        lambda context: [combo(readyPieces=["Conspicuous Snoop", "Impact Tremors"])(context),
                         haste(instant={"Expedite": {**RED, "R": 2**30, "total": 2**30}})(context)],
        "is not 2147483647 or less: a card with all that a line can cost"),
    "copies past 2^31 - 1": (lambda context: [context["profiles"][card].update(tokenCreatures=2**8) for card in (
        "Expedite", "Crimson Wisps", "Fists of Flame", "Ancestral Anger")],
                             "is not 2147483647 or less: the creatures that a spell is copied for"),
}


@pytest.mark.parametrize("family", LINES_REFUSED)
def test_what_a_deck_with_combo_lines_is_refused_for(family):
    # Not reached end to end: zada-hedron-grinder's set-up holds none of these.
    edit, message = LINES_REFUSED[family]
    with pytest.raises(Unsupported) as refusal:
        of_deck(ZADA._replace(context=changed(edit, ZADA)))
    assert message in str(refusal.value)


def test_the_mana_of_a_decks_casts_is_bounded():
    # Not reached end to end, for its size: 2^16 copies, each cast with the {R} of all the others.
    birgi = "Birgi, God of Storytelling // Harnfel, Horn of Bounty"
    with pytest.raises(Unsupported, match="is not 2147483647 or less: the mana that the deck makes at once"):
        of_deck(ZADA._replace(decklist=[birgi] * 2**16))


def test_every_value_that_the_port_plays_alone_has_a_case_that_refuses_another():
    # Not reached end to end: it is the lists of cases above that are checked.
    said = {message for _, message in (*REFUSED.values(), *LINES_REFUSED.values())}
    for schema in (CONTEXT, PROFILE, SLOT, LINE, FETCH, USE, DELIVERY, READY_HASTE, COMBO_LINE):
        for key in (key for key, rule in schema.keys.items() if isinstance(rule, Only)):
            assert any(key in message for message in said), key


def test_the_changes_are_what_is_refused():
    # Not reached end to end: the control of the cases above.
    assert tables(changed(lambda context: None)) == tables()
    assert tables(changed(profile("Plains", landEntry=("tapped",)))).cards[tables().cards.index(
        next(card for card in tables().cards if card.name == "Plains"))].entry == Tapped()
    assert tables(changed(of_context(spellCostReducers=None))).reducers == []


def test_the_later_deck_is_refused():
    with pytest.raises(Unsupported, match="High Market: manaReserve=True"):
        of_deck(goldfish_reference.load("broodfire-hatchery"))


def test_a_module_table_that_the_port_does_not_hold_is_refused(monkeypatch):
    # Not reached end to end: the exporter has one of each table, and its tables are inputs of the encoder that it
    # reads off the module: they are set there, as data.
    for name, value, message in (
            ("NUM_TURNS", 10.0, "NUM_TURNS=10.0"), ("GOLDFISH_LETHAL_DAMAGE_PROXY", True, "PROXY=True"),
            ("CAST_TURN_ACTIVATION_DRAW", {"The One Ring": True}, "CAST_TURN_ACTIVATION_DRAW: The One Ring=True"),
            ("CAST_TURN_ACTIVATION_DRAW", ["The One Ring"], "CAST_TURN_ACTIVATION_DRAW=\\['The One Ring'\\]"),
            ("SPELL_COST_REDUCER_COLOURS", {"white": "X"}, "SPELL_COST_REDUCER_COLOURS: white='X'"),
            ("SPELL_COST_REDUCER_COLOURS", {"white": "WU"}, "SPELL_COST_REDUCER_COLOURS: white='WU'"),
            ("CREATURE_ENTRY_TRIGGERS", {STOIC: 1}, "CREATURE_ENTRY_TRIGGERS: Stoic Farmer=1")):
        with monkeypatch.context() as patched:
            patched.setattr(exporter, name, value)
            with pytest.raises(Unsupported, match=message):
                tables()
    with monkeypatch.context() as patched:
        patched.setitem(exporter.CREATURE_ENTRY_TRIGGERS, STOIC, {"counters": 1, "draws": 1})
        with pytest.raises(Unsupported, match="'Stoic Farmer' is not a card that .* a trigger as a creature enters"):
            tables()
    with monkeypatch.context() as patched:
        patched.setattr(exporter, "COLOR_SYMBOLS", "WUBGRC")
        with pytest.raises(Unsupported, match="COLOR_SYMBOLS='WUBGRC'"):
            tables()
    with pytest.raises(Unsupported, match="meaningful_threshold=6.0"):
        tables(threshold=6.0)
    with pytest.raises(Unsupported, match="decklist=\\('Plains',\\) is not a list"):
        tables(decklist=("Plains",))
    with pytest.raises(Unsupported, match="context=\\[\\] is not"):
        tables(context=[])
    with pytest.raises(Unsupported, match="commander=\\['Black Lotus'\\] is not cards with a profile"):
        tables(decklist=[*ANVIL.decklist, "Black Lotus"])
