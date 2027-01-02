"""The tables of a goldfish request (adapter/goldfish_tables.py): that they hold
all that the three decks' games read, and that what the port does not play is refused
by name. No Blood binary is run.

    uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_goldfish_tables.py
"""

import ast
import copy
import re
import sys
import tracemalloc
import types
from collections import OrderedDict
from dataclasses import is_dataclass, replace

import pytest

import goldfish_fields
import goldfish_reference
from goldfish_reach import functions_of_a_game
from goldfish_records import GOLDFISH_GAMES
from goldfish_schema import Only, Unread
from goldfish_tables import (COLOURS, COMBAT_MODIFIERS, COMBO_LINE, CONTEXT, CRACK, DELIVERY, ENGINE, FETCH,
                             HASTE_SOURCES, LINE, MODULE, PROFILE, READY_HASTE, SLOT, USE, Card, ComboLine, Cost, Fetch,
                             Haste, LandSearch, ManaOnCast, NeedsLandType, NeedsLegendaryCreature, OtherLandsAtMost,
                             Piece, Supply, Tables, Tapped, Unsupported, Untapped, canonical, tables_of)
from goldfish_wire import Seeded

exporter = goldfish_reference.exporter
DECKS = ANVIL, ZADA, BROOD = list(map(goldfish_reference.load, goldfish_reference.DECKS))
SOL_RING, STOIC, HORN = "Sol Ring", "Stoic Farmer", "Herald's Horn"


def tables(context: dict = ANVIL.context, decklist: list[str] = ANVIL.decklist,
           threshold: int = ANVIL.threshold) -> Tables:
    return tables_of(decklist, context, threshold)


def of_deck(deck: goldfish_reference.Deck) -> Tables:
    return tables_of(deck.decklist, deck.context, deck.threshold)


def cost(generic: int, red: int = 0) -> Cost:
    return Cost(**dict.fromkeys((*COLOURS, "RG"), 0) | dict(generic=generic, R=red))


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
            tap_used=False, reserved=False, mulligan_keep=False, line_member=False, early=False,
            placed_as_colourless=False, pays_life=False, mulligan_source=False)
        return Card(**plain | said)
    # From each card's text; a creature's ``combat`` is its mana value (mana_value_combat: no keyword here adds
    # to it). ``impact`` and the threat and draw flags are the goldfish's own scores, not compared here.
    for expected in (
            card(SOL_RING, mana_value=1, cost=Cost(**free | dict(generic=1)), makes=["C", "C"], taps_for_mana=True,
                 mulligan_source=True),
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
    # Played as its land face: "As Emeria, Shattered Skyclave enters, you may pay 3 life. If you don't, it enters
    # tapped."
    emeria = cards["Emeria's Call // Emeria, Shattered Skyclave"]
    assert (emeria.is_land, emeria.pays_life, emeria.library_land) == (True, True, False)
    assert {card.name for card in held.cards if card.mulligan_source} == {SOL_RING, "Arcane Signet"}
    assert (held.turns, held.lethal_damage, held.meaningful_pressure, held.commander_colours) == (10, 40, 6, "W")


def test_what_came_with_version_2_read_by_hand():
    # Not reached end to end, as above: from each card's text.
    anvil, zada, brood = map(of_deck, DECKS)
    for held, sources in ((zada, {SOL_RING}), (brood, {
            SOL_RING, "Arcane Signet", "Birds of Paradise", "Llanowar Elves", "The Great Henge"})):
        assert {card.name for card in held.cards if card.mulligan_source} == sources
    for held, lands in ((anvil, 11), (zada, 10), (brood, 24)):     # the different ones of the decklist
        assert len(held.mulligan_lands) == lands and held.mulligan_source_lands == held.mulligan_lands
        assert held.mulligan_lands == [number for number, card in enumerate(held.cards) if card.is_land]
    # "{T}: Add {C}. {T}: Add one mana of any color. Spend this mana only to cast a creature spell of the chosen type,
    # and that spell can't be countered.": of a deck of red cards, a Goblin.
    names = [card.name for card in zada.cards]
    [cavern] = zada.limited_mana
    assert (names[cavern.card], zada.cards[cavern.card].makes, cavern.others) == ("Cavern of Souls", ["RC"], ["C"])
    spells = {names[card] for card in cavern.spells}
    assert {"Zada, Hedron Grinder", "Goblin Matron", "Siege-Gang Commander", "Skirk Prospector"} <= spells
    assert not spells & {"Goblin Bombardment", "Young Pyromancer", "Storm-Kiln Artist", "Roaming Throne", "Gamble"}
    assert all(zada.cards[card].is_creature for card in cavern.spells)
    assert [card.name for card in zada.cards if card.placed_as_colourless] == ["Cavern of Souls"]
    assert not anvil.limited_mana and not brood.limited_mana
    # "As this land enters, you may pay 2 life. If you don't, it enters tapped."
    assert {card.name for card in brood.cards if card.pays_life} == {"Sacred Foundry", "Stomping Ground",
                                                                     "Temple Garden"}
    # "Search your library for an artifact or enchantment card, reveal it, then shuffle and put that card on top.": of
    # the cards of each deck's lines. Worldly Tutor finds a creature, and no line has one but the commander.
    assert named(anvil, anvil.top_tutors) == [{"card": "Enlightened Tutor", "finds": ["Cathars' Crusade"]}]
    assert named(brood, brood.top_tutors) == [{"card": "Enlightened Tutor", "finds": [
        "Ashnod's Altar", "Goblin Bombardment", "Maskwood Nexus", "Phyrexian Altar", "Thornbite Staff"]}]
    assert zada.top_tutors == [] and "Worldly Tutor" in BROOD.decklist


def test_the_lists_of_the_mulligan_are_the_exporters():
    # Not reached end to end: in the three decks every land is a source, and so is every permanent that makes mana of
    # its own, which another deck's mana declaration may say otherwise.
    castle = "Castle Ardenvale"
    held = tables(changed(of_context(
        mulliganSources=frozenset({"Arcane Signet"}), mulliganSourceLands=frozenset({castle}),
        mulliganLands=frozenset({castle, "Plains"}))))
    assert [card.name for card in held.cards if card.mulligan_source] == ["Arcane Signet"]
    assert [[held.cards[card].name for card in lands] for lands in (
        held.mulligan_lands, held.mulligan_source_lands)] == [[castle, "Plains"], [castle]]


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
        haste_static=[number("Goblin Chieftain"), number("Howlsquad Heavy")], haste_equip=[],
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


def named(held: Tables, of) -> object:
    """A record of the tables as a dict, or a list of them, with each card by its name."""
    names = [card.name for card in held.cards]
    if isinstance(of, list):
        return [named(held, each) for each in of]
    if isinstance(of, Cost):
        return "".join(str(count) if kind == "generic" else f"{{{'/'.join(kind)}}}" * count
                       for kind, count in vars(of).items() if count) or "0"
    if is_dataclass(of):
        numbers = {"basic_only", "counters", "draws", "eggs", "least", "most_activations", "most_hatches",
                   "sorcery_outlet_draws", "untap_step_activations", "most_phases", "gate_power", "colours", "types"}
        return {field: value if field in numbers else named(held, value) for field, value in vars(of).items()}
    return of if of is None else names[of]


def test_broodfires_engines_read_by_hand():
    # Not reached end to end, as above: from each card's text; the most of a turn and the seven power of Tifa's gate
    # are the goldfish's own settings.
    held = of_deck(BROOD)
    assert named(held, held.cracks) == [
        {"card": name, "basic_only": False, "types": types} for name, types in (
            ("Bloodstained Mire", ["Swamp", "Mountain"]), ("Flooded Strand", ["Plains", "Island"]),
            ("Windswept Heath", ["Plains", "Forest"]), ("Wooded Foothills", ["Mountain", "Forest"]))]
    # Its {T} sacrifices a creature too.
    assert named(held, held.reserves) == ["High Market"]
    # "As long as your devotion to red and green is less than seven, Xenagos isn't a creature."
    assert named(held, held.gods) == [{"card": "Xenagos, God of Revels", "colours": "RG", "least": 7}]
    names = [card.name for card in held.cards]
    symbols = {names[each.card]: each.symbols for each in held.symbols}
    assert (symbols["Raph & Mikey, Troublemakers"], symbols["The Great Henge"]) == (["RG", "RG"], ["G", "G"])
    assert "Sol Ring" not in symbols
    raph = held.cards[names.index("Raph & Mikey, Troublemakers")]
    assert named(held, raph.cost) == "5{R/G}{R/G}"
    assert named(held, held.greatest_power) == ["The Great Henge"]
    assert [held.powers[names.index(name)] for name in ("Xenagos, God of Revels", "Birds of Paradise", "Forest")] == [
        6, 0, 0]
    # "Whenever a nontoken creature you control enters, put a +1/+1 counter on it and draw a card."
    assert named(held, held.entry_triggers) == {
        "cards": [{"card": "The Great Henge", "counters": 1, "draws": 1}],
        "doubler": "Elesh Norn, Mother of Machines"}
    # Palani's Hatcher gives other Dinosaurs haste: every creature is one with Maskwood Nexus out.
    assert named(held, held.haste_sources) == {
        "printed": ["Raph & Mikey, Troublemakers"], "entering": ["Rhythm of the Wild", "Surrak and Goreclaw"],
        "pairs": [["Maskwood Nexus", "Palani's Hatcher"]]}
    engine = named(held, held.hatch_engine)
    creatures = set(engine.pop("creatures"))
    assert {"Xenagos, God of Revels", "Birds of Paradise", "Atla Palani, Nest Tender"} <= creatures
    assert not creatures & {"Thornbite Staff", "Forest", "Annie Joins Up"}
    assert engine == {
        "activation_cost": "2", "most_activations": 4, "most_hatches": 8,
        "instant_outlets": ["Ashnod's Altar", "Goblin Bombardment", "Phyrexian Altar"],
        "limited_outlets": ["High Market"], "combat_outlets": ["Palani's Hatcher"],
        "sorcery_outlet": "Skullclamp", "sorcery_outlet_cost": "1", "sorcery_outlet_draws": 2,
        "entry_eggs": [{"card": "Palani's Hatcher", "eggs": 2}], "entry_doubler": "Elesh Norn, Mother of Machines",
        "landfall_eggs": ["Nesting Dragon"], "token_doublers": ["Elspeth, Storm Slayer", "Mondrak, Glory Dominus"],
        "extra_hatches": ["Annie Joins Up", "Roaming Throne"], "combat_hatches": ["Raph & Mikey, Troublemakers"],
        "legendary_doubler": "Annie Joins Up", "untapper": "Thornbite Staff", "untapper_requires": "Ashnod's Altar",
        "untap_step": "Seedborn Muse", "untap_step_activations": 3}
    assert named(held, held.combat_modifiers) == {
        "most_phases": 4, "team_doublers": ["Zopandrel, Hunger Dominus"],
        "largest_doublers": ["Xenagos, God of Revels"], "double_strikes": ["Raphael, the Nightwatcher"],
        "extra_combats": ["Aurelia, the Warleader"], "gated_combats": ["Tifa, Martial Artist"], "gate_power": 7,
        "legendary_doubler": "Annie Joins Up", "paid_combat": "Aggravated Assault", "paid_combat_cost": "3{R}{R}"}
    # "Equip {0}", in a combo line.
    [greaves] = {named(held, each)["card"] for line in held.combo_lines for each in line.haste_equip}
    assert greaves == "Lightning Greaves"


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


@pytest.mark.parametrize("deck", DECKS, ids=lambda deck: deck.deck_id)
def test_the_tables_alone_give_the_same_games(deck):
    """Python plays the export's games, as many as BLOOD_PARITY_GAMES says, on a context and module values made from
    the tables, off the same seeds: every library, every
    record, question and count of work is as from its own, and a read of what they
    do not hold stops the game. So they are enough, for what these games execute."""
    held = of_deck(deck)
    for chunk in (*goldfish_reference.export_chunks(GOLDFISH_GAMES), Seeded(seed=7, games=160)):
        expected = goldfish_reference.play(deck, chunk, "digest")
        with goldfish_fields.playing_from(held) as of_tables:
            assert goldfish_reference.play(of_tables, chunk, "digest") == expected, f"seed {chunk.seed}"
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
    # Not reached end to end: the deck whose games call the function has the doubler that the module names.
    functions = functions_of_a_game()
    defaults = {(name, value.id) for name, function in functions.items() for node in ast.walk(function)
                if isinstance(node, (ast.FunctionDef, ast.Lambda)) for each in (*node.args.defaults,
                                                                                 *filter(None, node.args.kw_defaults))
                for value in ast.walk(each) if isinstance(value, ast.Name) and value.id in MODULE.keys}
    assert defaults == {("entry_trigger_times", "ENTRY_TRIGGER_DOUBLER")}
    norn, dragon = ([{"name": name}] for name in ("Elesh Norn, Mother of Machines", "Nesting Dragon"))
    held = of_deck(BROOD)
    number = [card.name for card in held.cards].index("Nesting Dragon")
    with goldfish_fields.playing_from(held):
        assert [exporter.entry_trigger_times(out) for out in (norn, dragon)] == [2, 1]
    with goldfish_fields.playing_from(replace(held, entry_triggers=replace(held.entry_triggers, doubler=number))):
        assert [exporter.entry_trigger_times(out) for out in (norn, dragon)] == [1, 2]
        assert exporter.entry_trigger_times(norn, "Elesh Norn, Mother of Machines") == 2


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
    assert reads.keys() - standard - {"mana_engine_lib"} == MODULE.keys.keys()
    assert {"LOTUS_TOKEN", "CREATURE_ENTRY_TRIGGERS", "NUM_TURNS"} <= reads.keys()


def test_the_schema_names_every_number_of_the_mulligans_rule():
    # Not reached end to end: a deck's hands need not show each. What a game names of the mana engine's module, and what
    # of that module the function among it reads.
    engine = exporter.mana_engine_lib
    named_there = {node.attr for function in functions_of_a_game().values() for node in ast.walk(function)
                   if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name)
                   and node.value.id == "mana_engine_lib"}
    assert named_there == {"MAX_MULLIGANS", "goes_back"}
    read = {name for name in engine.goes_back.__code__.co_names if name in vars(engine)}
    assert read | {"MAX_MULLIGANS"} == ENGINE.keys.keys()


@pytest.mark.parametrize("deck", DECKS, ids=lambda deck: deck.deck_id)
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
    assert "NUM_TURNS" in read
    assert {"anvil-chorus": {"CAST_TURN_ACTIVATION_DRAW", "SPELL_COST_REDUCER_COLOURS"},
            "zada-hedron-grinder": {"PIECE_SUPPLY", "COST_KEYS", "SPELL_COST_REDUCER_COLOURS"},
            "broodfire-hatchery": {"CREATURE_ENTRY_TRIGGERS", "DRAW_STOPPERS", "LAST_OPPONENT"}}[deck.deck_id] <= read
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
PROFILES = ANVIL.context["profiles"]
LAND_PLACE = types.SimpleNamespace(**{name: {} for name in (
    "lands", "creatures", "never_counted", "counted_sources")}, land_place=len)
LIMITED = exporter.OneKind("Dwarf", frozenset({STOIC}), frozenset(), (frozenset("C"),))


def tutors(name: str = "Enlightened Tutor", finds=("Cathars' Crusade",), **more):
    return of_context(topTutors={name: frozenset(finds)}, **more)


REFUSED = {
    # What the exporter plays since version 2 of the contract, and none of the three decks has.
    "a card that turns a mana into others": (
        profile(SOL_RING, manaConverts=exporter.Conversion("{1}", "W", True)), "Sol Ring: manaConverts="),
    "mana for its kind alone": (profile("Plains", oneKind=LIMITED._replace(others=())),
                                "Plains: oneKind: 3=() is not a tuple of 1 or more"),
    "mana for its kind alone beside other mana": (
        profile(SOL_RING, oneKind=LIMITED), "Sol Ring: oneKind=(frozenset({'C'}),) is not a mana for anything else for "
                                            "each that the card makes"),
    "mana that is nothing for anything else": (
        profile("Plains", oneKind=LIMITED._replace(others=(frozenset(),))), "Plains: oneKind: 3: 0=frozenset() is not"),
    "mana for one kind beside a card of every type": (
        profile("Plains", oneKind=LIMITED), "everyCreatureType=['Maskwood Nexus'] is not an empty list of cards"),
    "mana for one kind that is a plain tuple": (profile("Plains", oneKind=tuple(LIMITED)),
                                                "Plains: oneKind=('Dwarf', frozenset({'Stoic Farmer'})"),
    "mana for a spell of no card": (
        lambda context: [profile("Plains", oneKind=LIMITED._replace(spells=frozenset({"Entomb"})))(context)],
        "Plains: oneKind: 1: 0='Entomb' is not a card with a profile"),
    "mana that the mulligan alone takes for any": (
        lambda context: context.update(mulliganProfiles={
            **context["profiles"], "Plains": {**context["profiles"]["Plains"], "oneKind": LIMITED}}),
        "mulliganProfiles=['Plains'] is not an empty list of cards that the mulligan reads otherwise"),
    "an order of lands of the deck's own": (of_context(manaDeclaration=LAND_PLACE),
                                            "manaDeclaration: land_place=<built-in function len> is not None"),
    "a declaration that is none": (of_context(manaDeclaration={}), "manaDeclaration={} is not"),
    "a tutor beside a card that takes the draw": (
        lambda context: context["profiles"].update(Necropotence={**context["profiles"][SOL_RING],
                                                                 "name": "Necropotence"}),
        "topTutors=['Necropotence'] is not an empty list of cards that take the next draw away"),
    "a tutor beside a commander who copies": (
        of_context(copyEngine={"mode": "per_other_creature"}),
        "topTutors=['Enlightened Tutor'] is not an empty list of such tutors, beside a commander who copies"),
    "a tutor that is no card": (tutors("Entomb"), "topTutors='Entomb' is not a card with a profile"),
    "a tutor that finds no card": (tutors(finds=["Entomb"]), "topTutors: Enlightened Tutor: 0='Entomb' is not a"),
    "a tutor that finds nothing": (tutors(finds=[]), "topTutors: Enlightened Tutor=frozenset() is not a"),
    "a tutor that stays out": (tutors(SOL_RING), "is not a card that is used up as it is cast"),
    "a land of the mulligan that is no card": (of_context(mulliganLands=frozenset({"Entomb"})),
                                               "mulliganLands: 0='Entomb' is not a card with a profile"),
    "a land of the mulligan that is played as none": (
        of_context(mulliganLands=frozenset({SOL_RING}), mulliganSourceLands=frozenset()),
        "is not a card that is played as a land"),
    "a source that is no land of the mulligan": (of_context(mulliganLands=frozenset()), "is not one of mulligan_lands"),
    "a land that is a source beside the lands": (of_context(mulliganSources=frozenset({"Plains"})),
                                                 "is not False, of a land or of a card that is no permanent: Plains"),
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
        "landEntryCost": {"count": 1}, "landFaces": [1], "landFetch": {"count": 1}, "landCrack": 1,
        "eachLandIs": "Swamp", "landGrant": {"W"}, "enchantsLandType": "Forest", "neverPlayed": True, "landSwap": True,
        "landEngineHeld": True, "stationBody": True, "xPaid": 2}.items()},
    "a creature on a condition that is no devotion": (profile(SOL_RING, conditionalCreature=True),
                                                      "Sol Ring: creatureDevotion=None is not a devotion"),
    "a devotion of a creature on no condition": (profile(SOL_RING, creatureDevotion=(frozenset("R"), 5)),
                                                 "Sol Ring: creatureDevotion=(frozenset({'R'}), 5) is not a devotion"),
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
    "a reducer of itself by its affinity": (reducer({"amount": "affinity", "self": True}),
                                            "Herald's Horn: amount='affinity'"),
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
# A profile of the mulligan's that Python compares equal to the game's, or whose difference no comparison of what the
# game reads would show. Cavern's mana without its class is the one that Python's own mulligan stops at: it asks it for
# ``others``.
OTHER_FOR_THE_MULLIGAN = {
    "a mana for one kind as a plain tuple of what is read": lambda card: card | {
        "oneKind": (card["oneKind"].spells, card["oneKind"].others)},
    "a mana for one kind as a plain tuple": lambda card: card | {"oneKind": tuple(card["oneKind"])},
    "a 1 for a flag": lambda card: card | {"isLand": 1},
    "a float for a number": lambda card: card | {"cmc": 0.0},
    "a tuple for a list": lambda card: card | {"manaAtoms": tuple(card["manaAtoms"])},
    "a set for a frozenset": lambda card: card | {"landTypes": set(card["landTypes"])},
    "another dict": OrderedDict,
    "a key more": lambda card: card | {"newKey": None},
    "a key less": lambda card: {key: value for key, value in card.items() if key != "combat"},
    "a key less that is not carried": lambda card: {key: value for key, value in card.items() if key != "manaVerdicts"},
}


@pytest.mark.parametrize("family", OTHER_FOR_THE_MULLIGAN)
def test_a_mulligan_s_profile_that_only_looks_like_the_game_s_is_refused(family):
    deck, card = ZADA, "Cavern of Souls"
    profiles = deck.context["profiles"]
    other = profiles | {card: OTHER_FOR_THE_MULLIGAN[family](profiles[card])}
    with pytest.raises(Unsupported, match=r"mulliganProfiles=\['Cavern of Souls'\] is not an empty list of cards"):
        tables_of(deck.decklist, deck.context | {"mulliganProfiles": other}, deck.threshold)


@pytest.mark.parametrize("lacks, more, told", [
    ((), {"Ghost": None}, ["Ghost"]),
    (("Cavern of Souls",), {}, ["Cavern of Souls"]),
    (("Cavern of Souls",), {"cavern of souls": ZADA.context["profiles"]["Cavern of Souls"]},
     ["Cavern of Souls", "cavern of souls"]),
], ids=["a card of no profile more", "a card less", "a card by another name"])
def test_a_mulligan_s_profiles_of_other_cards_than_the_game_s_are_refused(lacks, more, told):
    deck = ZADA
    other = {name: card for name, card in deck.context["profiles"].items() if name not in lacks} | more
    with pytest.raises(Unsupported, match=re.escape(
            f"mulliganProfiles={told} is not an empty list of cards that one of the mulligan and the game has and the "
            "other has not")):
        tables_of(deck.decklist, deck.context | {"mulliganProfiles": other}, deck.threshold)


def test_a_mulligan_s_profiles_may_be_a_copy():
    deck = ZADA
    copied = copy.deepcopy(deck.context["profiles"])
    copied["Cavern of Souls"]["manaVerdicts"] = "another word"      # which no game reads
    assert tables_of(deck.decklist, deck.context | {"mulliganProfiles": copied}, deck.threshold) == tables_of(
        deck.decklist, deck.context, deck.threshold)
    with pytest.raises(Unsupported, match="mulliganProfiles=OrderedDict"):
        tables_of(deck.decklist, deck.context | {"mulliganProfiles": OrderedDict(copied)}, deck.threshold)


LINES_REFUSED = {
    # What Python prices otherwise.
    "a line begun by one piece": (combo(startPiece="Conspicuous Snoop"), f"{FIRST}startPiece='Conspicuous Snoop'"),
    "a piece with {X}": (combo(minX={"Impact Tremors": 1}), f"{FIRST}minX="),
    "a line that needs a creature": (combo(needsCreature=1), f"{FIRST}needsCreature=1"),
    "a line with a cost of its own": (combo(extraCost=RED), f"{FIRST}extraCost="),
    "haste from an Equipment that is no card": (haste(equip={"Lightning Greaves": RED}),
                                                f"{FIRST}readyHaste: equip: Lightning Greaves='Lightning Greaves' is"),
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
    "a line past 2^31 - 1": (delivery(parts=[{**RED, "R": 0, "generic": 2**31 - 10, "total": 2**31 - 10}]),
                             "is not 2147483647 or less: a card with all that a line can cost"),
    # Each of the two pieces by an instant of its own, 2^30 mana at most.
    "haste for two pieces past 2^31 - 1": (
        lambda context: [combo(readyPieces=["Conspicuous Snoop", "Impact Tremors"])(context),
                         haste(instant={"Expedite": {**RED, "R": 0, "generic": 2**30, "total": 2**30}})(context)],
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


def engine(name: str, /, **values):
    return lambda context: context[name].update(values)


def crack(**values):
    return lambda context: context["profiles"]["Windswept Heath"]["landCrack"].update(values)


HATCH_REFUSED = {
    # What Python plays otherwise.
    "a fetch land that finds two": (crack(count=2), "Windswept Heath: landCrack: count=2"),
    "one that finds a land for the hand": (crack(toHand=1), "Windswept Heath: landCrack: toHand=1"),
    "one whose land enters tapped": (crack(entersTapped=True), "Windswept Heath: landCrack: entersTapped=True"),
    "one whose land untaps on a condition": (crack(untapIf=("lands", 4)), "Windswept Heath: landCrack: untapIf="),
    "one that is given up as it enters": (crack(onEntry=True), "landCrack: keys that are not known: ['onEntry']"),
    "one that finds a land of each type": (crack(perType=["Plains"]), "Windswept Heath: landCrack: perType="),
    "one that finds lands of one type": (crack(sharedType=True), "Windswept Heath: landCrack: sharedType=True"),
    "haste for all from one card": (engine("hasteSources", staticNames={"Fervor"}), "hasteSources: staticNames="),
    "a creature that exerts": (engine("combatModifiers", exertCombatNames={"Combat Celebrant"}),
                               "combatModifiers: exertCombatNames="),
    "an ability that costs {X}": (engine("hatchEngine", activationCost={"X": 1}), "hatchEngine: activationCost: "),
    "an engine with a key more": (engine("hatchEngine", newKey=1), "hatchEngine: keys that are not known: ['newKey']"),
    "a hybrid symbol of other colours": (
        lambda context: context["profiles"]["Raph & Mikey, Troublemakers"]["manaCost"].update(
            hybrid=[frozenset("GW")] * 2), "Troublemakers: manaCost: hybrid: 0: "),
    "a hybrid symbol of one colour": (
        lambda context: context["profiles"]["Raph & Mikey, Troublemakers"]["manaCost"].update(
            hybrid=[frozenset("R")] * 2), "Troublemakers: manaCost: hybrid: 0"),
    # Python writes out each symbol, and so does the trace.
    "101 hybrid symbols": (lambda context: context["profiles"]["Raph & Mikey, Troublemakers"]["manaCost"].update(
        hybrid=[frozenset("RG")] * 101), "is not a list of 1 to 100 (a frozenset of 2"),
    "101 symbols of a colour": (lambda context: context["profiles"]["Raph & Mikey, Troublemakers"]["manaCost"].update(
        W=101), "Troublemakers: manaCost: W=101 is not a whole number from 0 to 100"),
    "an ability with 101 symbols": (engine("hatchEngine", activationCost={"W": 101}),
                                    "activationCost: W=101 is not a whole number from 1 to 100"),
    "an ability's cost with a part of nothing": (engine("hatchEngine", activationCost={"generic": 0}),
                                                 "hatchEngine: activationCost: generic=0"),
    # Numbers.
    "Eggs past 2^31 - 1": (engine("hatchEngine", entryEggNames={"Palani's Hatcher": 2**30}),
                           "is not 2147483647 or less: the cards that its Eggs could hatch"),
    "a damage past it, by combats": (engine("combatModifiers", maxCombatPhases=2**20),
                                     "is not 2147483647 or less: the deck's damage over 10 turns"),
}


@pytest.mark.parametrize("family", HATCH_REFUSED)
def test_what_a_deck_with_a_hatch_engine_is_refused_for(family):
    # Not reached end to end: broodfire-hatchery's set-up holds none of these.
    edit, message = HATCH_REFUSED[family]
    with pytest.raises(Unsupported) as refusal:
        of_deck(BROOD._replace(context=changed(edit, BROOD)))
    assert message in str(refusal.value)


def test_a_pair_that_gives_haste_with_a_card_that_is_not_in_the_deck_is_left_out():
    # Not reached end to end: the deck has both cards of its one pair.
    edit = engine("hasteSources", staticPairs=[("Fires of Yavimaya", "Mountain"), ("Mountain", "Forest")])
    names = [card.name for card in of_deck(BROOD).cards]
    assert "Fires of Yavimaya" not in names
    assert of_deck(BROOD._replace(context=changed(edit, BROOD))).haste_sources.pairs == [
        sorted([names.index("Mountain"), names.index("Forest")])]


def test_a_deck_that_copies_and_hatches_has_one_list_of_creatures():
    # Not reached through the exporter's set-up: a card's type line says there what both read.
    held = of_deck(BROOD)
    held = replace(held, top_tutors=[])
    copying = replace(of_deck(ZADA).copy_engine, spells=[], copied=[], makers=[], creatures=held.hatch_engine.creatures)
    assert canonical(replace(held, copy_engine=copying)).copy_engine == copying
    with pytest.raises(ValueError, match="creatures=.* is not the creatures of the copy engine"):
        canonical(replace(held, copy_engine=replace(copying, creatures=[])))


def of_engine(name: str, **changes) -> dict:
    return {name: replace(getattr(of_deck(BROOD), name), **changes)}


@pytest.mark.parametrize("change, most, past", [
    # The Great Henge's counters alone do damage: 10 turns x 100 cards x 2 x the counters x 2 combats, and doubled by
    # the largest's, by double strike and by the team's at each combat: 64,000 for each counter.
    pytest.param(lambda counters: dict(
        cards=[replace(card, combat=0) for card in of_deck(BROOD).cards],
        **of_engine("entry_triggers", cards=[replace(of_deck(BROOD).entry_triggers.cards[0], counters=counters)]),
        **of_engine("combat_modifiers", most_phases=2)), 33554, 2147520000, id="damage"),
    # (10 turns x (1,000 activations + those of the untap steps + a land's Egg) + a maker's 5, twice) x 2 x 2 for the
    # two that double tokens, x 3 for the two that hatch one more: 120 for each activation, and 120,240.
    pytest.param(lambda activations: of_engine(
        "hatch_engine", most_activations=1000, untap_step_activations=activations,
        entry_eggs=[replace(of_deck(BROOD).hatch_engine.entry_eggs[0], eggs=5)]), 17894695, 2147483760, id="Eggs"),
    # 2^30 tokens for one, and 2^31, in a deck that can make no Egg: the bound above is of none then.
    pytest.param(lambda doublers: of_engine(
        "hatch_engine", token_doublers=[*range(doublers)], most_activations=0, untap_step_activations=0,
        landfall_eggs=[], entry_eggs=[]), 30, 2147483648, id="token doublers"),
    # Worldspine Wurm's 11, the line's 2 + 3 + 4, the abilities' 2 + 1 + 5, and the Equipment's.
    pytest.param(lambda equip: dict(combo_lines=[
        replace(line, haste_equip=[replace(line.haste_equip[0], cost=cost(equip))])
        for line in of_deck(BROOD).combo_lines]), 2147483619, 2147483648, id="an Equipment"),
    # A combat of {R}{R} and so much more: that, the line's 9, and all three abilities, 2 + 1 + that.
    pytest.param(lambda generic: of_engine("combat_modifiers", paid_combat_cost=cost(generic, red=2)),
                 1073741815, 2147483648, id="an ability")])
def test_the_most_that_the_engines_of_a_deck_add_up_to(change, most, past):
    # Not reached end to end: no deck comes near. The sums are worked out by hand, above.
    held = of_deck(BROOD)
    assert canonical(replace(held, **change(most)))
    with pytest.raises(ValueError, match=f"={past} is not 2147483647 or less"):
        canonical(replace(held, **change(most + 1)))


def most_held(call) -> int:
    """The most memory that the call holds beyond what is held as it begins. Tracing is on or off after it as before; a
    caller that traces already loses the peak it had up to this call."""
    tracing = tracemalloc.is_tracing()
    if not tracing:
        tracemalloc.start()
    try:
        tracemalloc.reset_peak()
        before = tracemalloc.get_traced_memory()[0]
        call()
        return tracemalloc.get_traced_memory()[1] - before
    finally:
        if not tracing:
            tracemalloc.stop()


@pytest.mark.parametrize("kind", ["W", "C", "RG"])
def test_tables_whose_cost_has_too_many_symbols_are_refused_before_they_are_written_out(kind):
    # Not reached end to end, as above. ``set_up_of`` writes each hybrid symbol out, in a list of as many: a million of
    # them take 8 MB there, and are refused in less than 1. The binary writes those of a colour out, in a trace.
    held = of_deck(BROOD)
    first, *others = held.cards

    def with_symbols(count: int) -> Tables:
        return replace(held, cards=[replace(first, cost=replace(first.cost, **{kind: count})), *others])
    assert canonical(with_symbols(100))
    for count in (101, 10**6):
        tables = with_symbols(count)

        def refused():
            with pytest.raises(ValueError, match=f"cards: 0: cost: {kind}={count} is not a whole number from 0 to 100"):
                canonical(tables)
        assert most_held(refused) < 10**6


def test_the_mana_of_a_decks_casts_is_bounded():
    # Not reached end to end, for its size: 2^16 copies, each cast with the {R} of all the others.
    birgi = "Birgi, God of Storytelling // Harnfel, Horn of Bounty"
    with pytest.raises(Unsupported, match="is not 2147483647 or less: the mana that the deck makes at once"):
        of_deck(ZADA._replace(decklist=[birgi] * 2**16))


def test_every_value_that_the_port_plays_alone_has_a_case_that_refuses_another():
    # Not reached end to end: it is the lists of cases above that are checked.
    said = {message for _, message in (*REFUSED.values(), *LINES_REFUSED.values(), *HATCH_REFUSED.values())}
    for schema in (CONTEXT, PROFILE, SLOT, LINE, FETCH, USE, DELIVERY, READY_HASTE, COMBO_LINE, CRACK, HASTE_SOURCES,
                   COMBAT_MODIFIERS):
        for key in (key for key, rule in schema.keys.items() if isinstance(rule, Only)):
            assert any(key in message for message in said), key


def test_the_changes_are_what_is_refused():
    # Not reached end to end: the control of the cases above.
    assert tables(changed(lambda context: None)) == tables()
    assert tables(changed(profile("Plains", landEntry=("tapped",)))).cards[tables().cards.index(
        next(card for card in tables().cards if card.name == "Plains"))].entry == Tapped()
    assert tables(changed(of_context(spellCostReducers=None))).reducers == []


@pytest.mark.parametrize("name, value", [("MAX_MULLIGANS", 3), ("LEAST_LANDS", 2), ("MOST_LANDS", 4),
                                         ("LEAST_SOURCES", 3), ("LEAST_SOURCES", 2.0)])
def test_another_rule_of_the_mulligan_is_refused(monkeypatch, name, value):
    # Not reached end to end: the mana engine has one rule.
    monkeypatch.setattr(exporter.mana_engine_lib, name, value)
    with pytest.raises(Unsupported, match=f"the mana engine: {name}={value} is not [0-9]$"):
        tables()


def test_a_module_table_that_the_port_does_not_hold_is_refused(monkeypatch):
    # Not reached end to end: the exporter has one of each table, and its tables are inputs of the encoder that it
    # reads off the module: they are set there, as data.
    for name, value, message in (
            ("NUM_TURNS", 10.0, "NUM_TURNS=10.0"), ("GOLDFISH_LETHAL_DAMAGE_PROXY", True, "PROXY=True"),
            ("CAST_TURN_ACTIVATION_DRAW", {"The One Ring": True}, "CAST_TURN_ACTIVATION_DRAW: The One Ring=True"),
            ("CAST_TURN_ACTIVATION_DRAW", ["The One Ring"], "CAST_TURN_ACTIVATION_DRAW=\\['The One Ring'\\]"),
            ("SPELL_COST_REDUCER_COLOURS", {"white": "X"}, "SPELL_COST_REDUCER_COLOURS: white='X'"),
            ("SPELL_COST_REDUCER_COLOURS", {"white": "WU"}, "SPELL_COST_REDUCER_COLOURS: white='WU'"),
            ("CREATURE_ENTRY_TRIGGERS", {STOIC: 1}, "CREATURE_ENTRY_TRIGGERS: Stoic Farmer=1"),
            ("CREATURE_ENTRY_TRIGGERS", {STOIC: {"counters": 1, "draws": True}}, "Stoic Farmer: draws=True"),
            ("ENTRY_TRIGGER_DOUBLER", None, "ENTRY_TRIGGER_DOUBLER=None"),
            ("DRAW_STOPPERS", {"Necropotence"}, "DRAW_STOPPERS={'Necropotence'} is not a frozenset"),
            ("DRAW_STOPPERS", frozenset({SOL_RING}), "topTutors=\\['Sol Ring'\\] is not an empty list"),
            ("LAST_OPPONENT", 1, "LAST_OPPONENT=1 is not 2"), ("COLOURED", 63, "COLOURED=63 is not 31"),
            ("BIT", {"W": 2}, "BIT={'W': 2}"), ("ROLES_FROM_NO_CARD", frozenset(), "ROLES_FROM_NO_CARD=frozenset"),
            ("SUMMED_COST_KEYS", frozenset(), "SUMMED_COST_KEYS=frozenset")):
        with monkeypatch.context() as patched:
            patched.setattr(exporter, name, value)
            with pytest.raises(Unsupported, match=message):
                tables()
    with monkeypatch.context() as patched:
        patched.setitem(exporter.CREATURE_ENTRY_TRIGGERS, STOIC, {"counters": 3, "draws": 2})
        held = tables()
        assert named(held, held.entry_triggers) == {"cards": [{"card": STOIC, "counters": 3, "draws": 2}],
                                                    "doubler": None}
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
