"""The payment trace and the work counters of a goldfish game: what it asks its
mana pools, in order, and how much it does to answer. This file says how both are
counted and written, in Python and in Blood, for version 2 of the contract
(goldfish_wire.py); ``recorded`` takes them from Python's games by wrapping the
exporter's functions from outside, for as long as it is entered.

A game has two parts, each with a ``Work`` of its own: its mulligan, all of
``commander_mulligan_goldfish``, and the game from there on. Everything is counted
and numbered anew in the second, so a difference says on which side of the mulligan
it is, and the second part is that of the same game dealt from after its mulligan,
which has no first.

A question is a call of ``GoldfishManaPool.can_cast`` or ``pay`` made from
outside the pool. A call that the pool makes while it answers one, on itself or
on a pool it derived, is not; both tries of ``find_payment`` are.

A question's line is ASCII text, its parts parted by one blank:

    can PAYER POOL COST ANSWER          ANSWER: "yes" or "no"
    pay PAYER POOL COST KEEP ANSWER     ANSWER: "no", or the POOL that the payment leaves

- PAYER: who is paid for (``GoldfishManaPool.paying_for``), which says what mana for
  one kind of spell can be here. The card's number (``tables.cards``) for a spell, "a"
  for an ability, and "-" where nobody is: the whole pool is asked, and such mana
  pays as all that it can be (what is held back, the lines' costs).
- POOL: ``TURN PHASE ATOMS TAPPED TAPPING``, parted by ":".
  - TURN: the pool's turn. PHASE: "m" in the main phase, "c" after combat; then
    "l" for the end of the turn's pool (``lasting_only``).
  - ATOMS: the pool's mana in its order, parted by ",". One mana: its colours, in
    the order WUBRGC; its source's number, or "-" for one with no source; "o" and
    its spend order (``ManaAtom.order``), left out for 0; then, each only where it
    holds, "x" (one-shot, ``once``), "r" (``reserve``), "t" (``taps``), "g" (one
    of a one-colour activation's, ``group``: the group is the source's own, so its
    number is the source's), and "l" with its limit (``ManaAtom.limit``): the number
    of the card that makes it, whose entry in ``tables.limited_mana`` says for which
    spells it is, "/", and the colours that it is for anything else, none where it
    is for that kind alone. So "W3t" is one white mana of source
    3, whose {T} makes it, and "RC4tl7/C" one of source 4, card 7, red or colourless
    for its kind of spell and colourless for anything else. Floating mana is that of a
    source in TAPPED, or of none. The whole pool is written, whoever is paid for.
  - TAPPED and TAPPING: the numbers of the sources in the pool's two sets, from the
    smallest, parted by ",".
- COST: the generic mana, then a letter for each coloured pip in the order WUBRGC:
  "2WW", "0"; then each two-colour hybrid symbol in the cost's order: "5(RG)(RG)".
  What a cost says of its total and its {X} is not written.
- KEEP: what must stay payable, in order: the holds parted by ";", the costs of
  one, any of which keeps it, by "/". "-" for none, and a hold of no cost is "!".

A source is numbered from 0 by its first appearance in the part's trace: in the
order of the lines, and in a line that of ATOMS, of the pool asked and then of the
pool left. Every number in TAPPED and TAPPING is that of a source seen before. In a
mulligan a source is a permanent of one of its opening lines (``OpeningLine``): a line
that is copied has permanents, and so sources, of its own.

A part's ``digest`` is the CRC-32 (zlib's, ISO-HDLC: "123456789" gives cbf43926)
of its lines, each ended by "\\n". It finds a difference; it proves nothing
against a forger.

The counters are a part's calls of four functions, whoever makes them: ``_match``
(the inner search), ``refresh_pool``, ``combo_line_costs`` and
``assembly_tutor_cost``; and ``Searches``.

The exporter remembers what ``_any_payment`` has found for the mana as it stands
(``GoldfishManaPool.answers``) and searches once for a question that is asked again.
``recorded`` has it forget before each, unless it is told otherwise: the tries counted are
those of a search that answers every question asked of it. The port leaves out calls of
``_match`` whose answer is known, and counts those that it makes (results-stage2.md,
"Tries of the search that the port leaves out"): no more than these in any part of any game.
Nothing else that is recorded depends on it.

What needs a counter of ``Searches``: a search, a scan or a count of the game's
zones, board, lines or payments that Python makes also where what the game has already
found out says what it will give, or where nothing uses it. A port that leaves such a
one out gives the same game with less work, and only a count of it says so. So each that
is known has its own, which the port adds to in the function that makes the scan: also
where its number follows from another counter, since a port that leaves the scan out
would add to the other all the same. Some that were found since have none, and the port
makes them otherwise: results-stage2.md, "Searches the port makes differently, known".
A pass that Python makes to keep its dictionaries needs none: the port is free of those.

Functions inside others and conditions have no name to put another in the place of,
so these are counted by the interpreter (``sys.monitoring``), which plays the
exporter's own code.
"""

import dis
import inspect
import linecache
import sys
import zlib
from collections.abc import Collection, Iterator
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from operator import attrgetter
from types import CodeType
from typing import Annotated, NamedTuple
from unittest.mock import patch

import run
from goldfish_schema import Each, Text, Whole

exporter = run.exporter
COLOURS = "WUBRGC"
Count = Annotated[int, Whole(most=2**63 - 1)]


@dataclass(frozen=True, kw_only=True)
class Searches:
    """What Python searches, scans or counts and the figures of a game do not show (the docstring above): the calls
    of the function of its name, or how often a place inside one is come to, where ``COUNTED`` has it so."""
    should_goldfish_mulligan: Count     # a hand looked through, the third too, which is kept anyhow
    land_ranks: Count                   # different lands of a hand put in order: two or more to play one, or to bottom
    land_place: Count                   # a land placed in an order: one of those, or one that a fetch land can find
    colours_out: Count                  # what the lands out make, gone through for an order
    choose_best_land_index: Count       # the lands that a search can find, scored
    present_colors_searched: Count      # what our lands make, once for all of those
    land_enters_tapped: Count           # how a land would enter, by what is out
    crack_target: Count                 # a fetch land's search, for its place and as it is played
    spell_cost_reduction: Count         # the board looked through for what takes mana off a spell
    tap_payments: Count                 # and for what could be tapped for one
    paying_for: Count                   # the pool as it pays for one spell, or for an ability, asked for
    allocate: Count                     # the preferred payment looked for, by ``pay`` alone: also of a cost of nothing
    any_payment: Count                  # whether any payment there is pays: the one try of a question
    plain_payable: Count                # whether the colours of another payment pay
    payable_assignments_search: Count   # the ways to complete a line: a call for each thing that it lacks, and one
    card_zone: Count                    # where a piece is that a combo line lacks
    open_slot: Count                    # the slots of the assembly lines asked whether they are open
    count_creature_permanents: Count    # a commander who copies spells
    held_reach: Count                   # which holds are payable, asked of a pool
    walk: Count                         # the search for the payments beside the preferred one: its calls, ends too
    devotion_to: Count                  # the symbols that make a god a creature
    self_reduction: Count               # our greatest power, or what else takes mana off a card by itself
    creature_entry_triggers: Count      # the board looked through for what sees a permanent enter
    entry_trigger_times: Count          # and for what doubles such a trigger
    static_haste_active: Count          # and for what gives every creature haste
    team_haste_active: Count            # or those that enter
    set_entry_ready_turn: Count         # the card that entered looked for from the end, to attack this turn
    mark_combat_entry: Count            # and to say in which combat it entered
    landfall_maker: Count               # a card that makes an Egg for a land, looked for at each land drop
    untapper: Count                     # what untaps the commander, looked for as she enters
    engine_hold_cost: Count             # what abilities are to stay payable, before each cast
    engine_hold_combat: Count           # for it, the board looked through for what sells a combat
    assault_hold: Count                 # the same before each payment of the hatch engine
    assault_hold_combat: Count
    hatch_engine_state: Count           # whether the commander and an outlet are ready
    commander_out: Count                # for it, the board looked through for her
    hatch_egg_multiplier: Count         # what doubles tokens
    limited_outlet: Count               # the board looked through for an outlet that can be tapped
    extra_hatches_main: Count           # what adds a hatch to each death: of the turn's Eggs,
    extra_hatches_untap: Count          # of those of the others' untap steps
    extra_hatches_combat: Count         # and as a combat after the first begins
    hatch_from_library: Count           # the library gone through for a creature
    run_combat_phase_hatches: Count     # what hatches as a combat after the first begins
    first_attackers: Count              # in such a combat, the creatures looked for among the first one's attackers
    combat_phase_damage: Count          # the combats, those without an attacker too
    powers_compared: Count              # the attackers looked at for one of enough power
    castable_sources: Count             # the mulligan's search: which mana sources a hand can cast
    opening_turn: Count                 # for it, an opening line's next turn
    opening_casts: Count                # and an order of casts tried on a line, no cast too
    mana_left_over: Count               # the step of a tutor cast for the next draw: what our turn left, read
    top_tutor_choice: Count             # which card such a tutor finds, asked before its cast and as it resolves


class Place(NamedTuple):
    """Inside a function: where the one line of this text reads or sets this word."""
    function: str
    line: str
    word: str


GAME = "simulate_goldfish_game"
NO_ANSWERS = exporter.GoldfishManaPool().answers        # those of a pool that was asked nothing
# What each counts in the exporter: a function, by its name as the interpreter says it, whose calls are counted, or a
# place in one, by how often it is come to.
COUNTED: dict[str, str | Place] = {
    **{name: name for name in (
        "should_goldfish_mulligan", "land_ranks", "land_place", "colours_out", "choose_best_land_index",
        "land_enters_tapped", "crack_target", "mana_left_over", "top_tutor_choice",
        "spell_cost_reduction", "tap_payments", "card_zone", "count_creature_permanents", "devotion_to",
        "self_reduction", "creature_entry_triggers", "entry_trigger_times", "static_haste_active", "team_haste_active",
        "set_entry_ready_turn", "hatch_egg_multiplier", "hatch_from_library", "combat_phase_damage")},
    **{name: f"{GAME}.<locals>.{name}" for name in (
        "held_reach", "mark_combat_entry", "engine_hold_cost", "assault_hold", "hatch_engine_state",
        "run_combat_phase_hatches")},
    "paying_for": "GoldfishManaPool.paying_for", "allocate": "GoldfishManaPool._allocate",
    "any_payment": "GoldfishManaPool._any_payment", "plain_payable": "_plain_payable",
    "castable_sources": "goldfish_castable_sources", "opening_turn": "OpeningLine.next_turn",
    "opening_casts": "OpeningLine.casting",
    "payable_assignments_search": "payable_assignments.<locals>.search",
    "walk": "GoldfishManaPool._payments.<locals>.walk",
    "present_colors_searched": Place("choose_best_land_index", "present_colors = set()", "present_colors"),
    "open_slot": Place(
        "assembly_tutor_cost",
        'if not slot["isCommander"] and not any(member in drawn for member in slot["members"])]', "isCommander"),
    "landfall_maker": Place(f"{GAME}.<locals>.play_land", 'permanent["name"] == maker for permanent in permanents):',
                            "permanents"),
    "untapper": Place(GAME, "untapper_attached = any(", "any"),
    "engine_hold_combat": Place(f"{GAME}.<locals>.engine_hold_cost",
                                'if (combat_modifiers["paidCombatName"] in board', "paidCombatName"),
    "assault_hold_combat": Place(
        f"{GAME}.<locals>.assault_hold",
        'if (combat_modifiers["paidCombatName"] in board and ready_attackers(permanents, turn)', "paidCombatName"),
    "commander_out": Place(f"{GAME}.<locals>.hatch_engine_state", "commander_record = next(", "next"),
    "limited_outlet": Place(GAME, "market = next((permanent for permanent in permanents", "next"),
    # Two stand-ins. What adds a hatch is counted by a line that this function has twice, and a place is
    # found by a text that is there once: so each is counted at the statement after it, which is come to when it is.
    "extra_hatches_main": Place(GAME, "main_deaths = clamp_deaths + free_deaths - combat_outlet_deaths",
                                "main_deaths"),
    "extra_hatches_untap": Place(GAME, "run_hatches(deaths * hatches_per_egg, None)", "run_hatches"),
    "extra_hatches_combat": Place(f"{GAME}.<locals>.run_combat_phase_hatches",
                                  'hatches_per_egg = 1 + len(hatch_engine["extraHatchNames"] & board)',
                                  "extraHatchNames"),
    "first_attackers": Place(GAME, "id(p) for p in candidates_to_attack if p not in first_attackers}",
                             "first_attackers"),
    "powers_compared": Place(GAME, 'and any(profiles[permanent["name"]]["printedPower"]', "printedPower"),
}


@dataclass(frozen=True, kw_only=True)
class Work:
    """The trace of a part of a game, as its count and digest, and its counters."""
    asked: Count                    # questions
    digest: Annotated[int, Whole(most=2**32 - 1)]
    match: Count
    refresh_pool: Count
    combo_line_costs: Count
    assembly_tutor_cost: Count
    questions: Annotated[list[str], Each(list, Text(ascii=True))] | None    # the lines, in a full trace
    searches: Searches


def digest_of(lines: Collection[str]) -> int:
    return zlib.crc32("".join(f"{line}\n" for line in lines).encode("ascii"))


NOBODY, ABILITY = "-", "a"      # a PAYER that is no spell


class Part:
    """What is recorded of a part of a game."""

    def __init__(self):
        self.lines: list[str] = []
        self.calls = dict.fromkeys(("match", "refresh_pool", "combo_line_costs", "assembly_tutor_cost"), 0)
        self.searches = dict.fromkeys(COUNTED, 0)
        # By id. The source is held too, so that no later one is given its id.
        self.sources: dict[int, tuple[int, dict]] = {}

    def work(self, full: bool) -> Work:
        return Work(asked=len(self.lines), digest=digest_of(self.lines), questions=list(self.lines) if full else None,
                    searches=Searches(**self.searches), **self.calls)


@dataclass(frozen=True)
class PaidFor:
    """A pool as it pays for ``payer``, in the place of what ``paying_for`` gives: the two
    questions that the exporter asks of one, and no more."""
    recorder: "Recorder"
    pool: object
    payer: str

    def can_cast(self, pips: dict) -> bool:
        return self.recorder.can_cast(self.pool, pips, self.payer)

    def pay(self, pips: dict, keep=()):
        return self.recorder.pay(self.pool, pips, keep, self.payer)


class Recorder:
    """The trace of the game being played, of a deck whose cards have ``names``, each in the place of its number."""

    def __init__(self, names: list[str]):
        self.number_of = {name: number for number, name in enumerate(names)}
        Pool = exporter.GoldfishManaPool
        self.really_can_cast, self.really_pay = Pool.can_cast, Pool.pay
        self.answering = False
        self.begin()

    def begin(self) -> None:
        """A new game."""
        self.mulligan: Part | None = None
        self.part = Part()

    def mulliganed(self) -> None:
        """The hand is kept: what follows is the other part."""
        self.mulligan, self.part = self.part, Part()

    def works(self, full: bool) -> tuple[Work | None, Work]:
        """Of the mulligan, if the game had one, and of the game after it."""
        return self.mulligan and self.mulligan.work(full), self.part.work(full)

    # --- The text of a question ---

    def atom(self, atom) -> str:
        source, limit = "-", ""
        if atom.source is not None:
            source = self.part.sources.setdefault(id(atom.source), (len(self.part.sources), atom.source))[0]
        if atom.limit is not None:
            limit = f"l{self.number_of[atom.source['name']]}/{letters(atom.limit.others)}"
        return "".join((letters(atom), str(source), f"o{atom.order}" if atom.order else "", "x" if atom.once else "",
                        "r" if atom.reserve else "", "t" if atom.taps else "", "g" if atom.group is not None else "",
                        limit))

    def pool(self, pool) -> str:
        """The whole pool, of one that pays for somebody too."""
        pool = pool.whole or pool
        atoms = ",".join(map(self.atom, pool.sources))
        tapped, tapping = (",".join(map(str, sorted(self.part.sources[source][0] for source in sources)))
                           for sources in (pool.tapped, pool.tapping))
        phase = ("c" if pool.post_combat else "m") + ("l" if pool.lasting_only else "")
        return f"{pool.turn}:{phase}:{atoms}:{tapped}:{tapping}"

    def cost(self, cost: dict) -> str:
        return "".join((str(cost.get("generic", 0)), *(colour * cost.get(colour, 0) for colour in COLOURS),
                        *(f"({letters(pair)})" for pair in cost.get("hybrid", ()))))

    def keep(self, keep) -> str:
        return ";".join("/".join(map(self.cost, costs)) or "!" for costs in keep) or "-"

    # --- What is put in the exporter's place ---

    def paying_for(self, real, pool, spell: str | None) -> PaidFor:
        return PaidFor(self, real(pool, spell), ABILITY if spell is None else str(self.number_of[spell]))

    def can_cast(self, pool, pips, payer: str = NOBODY):
        if self.answering:
            return self.really_can_cast(pool, pips)
        asked = f"can {payer} {self.pool(pool)} {self.cost(pips)}"
        found = self.answer(self.really_can_cast, pool, pips)
        self.part.lines.append(f"{asked} {'yes' if found else 'no'}")
        return found

    def pay(self, pool, pips, keep=(), payer: str = NOBODY):
        if self.answering:
            return self.really_pay(pool, pips, keep)
        asked = f"pay {payer} {self.pool(pool)} {self.cost(pips)} {self.keep(keep)}"
        left = self.answer(self.really_pay, pool, pips, keep)
        self.part.lines.append(f"{asked} {'no' if left is None else self.pool(left)}")
        return left

    def answer(self, real, *args):
        self.answering = True
        try:
            return real(*args)
        finally:
            self.answering = False

    def counted(self, name: str, real):
        def call(*args, **kwargs):
            self.part.calls[name] += 1
            return real(*args, **kwargs)
        return call


def letters(colours: Collection[str]) -> str:
    return "".join(colour for colour in COLOURS if colour in colours)


def code_of(name: str) -> CodeType:
    """The code of the exporter's function that the interpreter names so; of one that another stands in the place of
    (``functools.wraps``), its own."""
    owner, *inner = name.split(".<locals>.")
    found = inspect.unwrap(attrgetter(owner)(exporter)).__code__
    for each in inner:
        [found] = [part for part in found.co_consts if isinstance(part, CodeType) and part.co_name == each]
    return found


# Each place once found, by the function that it was looked for in: by which code that is, not by one that compares as
# it, since only the code that runs reports. It is held here, so that no later one is given its id.
FOUND: dict[tuple[int, Place], tuple[CodeType, tuple[CodeType, int]]] = {}


def offset_of(place: Place) -> tuple[CodeType, int]:
    """The code of the function, or of an expression in it, and the instruction of the place. One, or the counter
    counts what nobody has read. By the exporter's own lines, which a copy of it made to count its conditions keeps
    (bench/goldfish_reach.py)."""
    whole = code_of(place.function)
    if (id(whole), place) not in FOUND:
        FOUND[id(whole), place] = whole, looked_for(whole, place)
    return FOUND[id(whole), place][1]


def looked_for(whole: CodeType, place: Place) -> tuple[CodeType, int]:
    codes, found = [whole], []
    for code in codes:                              # which grows by those inside
        codes += [part for part in code.co_consts if isinstance(part, CodeType)]
        for each in dis.get_instructions(code):
            words = each.argval if isinstance(each.argval, tuple) else (each.argval,)
            line = linecache.getline(exporter.__file__, each.positions.lineno or 0).strip()
            if place.word in words and line == place.line:
                found.append((code, each.offset))
    [one] = found
    return one


@contextmanager
def searched(recorder: Recorder) -> Iterator[None]:
    """Count into the recorder's part what ``COUNTED`` says while it is entered."""
    events, watched, on_entry, on_word = sys.monitoring.events, {}, {}, {}
    # By the id of the code, which ``watched`` holds: a code's own hash goes through all that is in it, each time.
    for counter, site in COUNTED.items():
        if isinstance(site, Place):
            code, offset = offset_of(site)
            on_word[id(code), offset] = counter
        else:
            code = code_of(site)
            on_entry[id(code)] = counter
        _, before = watched.get(id(code), (code, events.NO_EVENTS))
        watched[id(code)] = code, before | (events.INSTRUCTION if isinstance(site, Place) else events.PY_START)

    def entered(code: CodeType, _) -> None:
        recorder.part.searches[on_entry[id(code)]] += 1

    def stepped(code: CodeType, offset: int):
        counter = on_word.get((id(code), offset))
        if counter is None:
            return sys.monitoring.DISABLE
        recorder.part.searches[counter] += 1
    tool = next(tool for tool in range(6) if sys.monitoring.get_tool(tool) is None)
    sys.monitoring.use_tool_id(tool, "the goldfish's searches")
    try:
        sys.monitoring.register_callback(tool, events.PY_START, entered)
        sys.monitoring.register_callback(tool, events.INSTRUCTION, stepped)
        for code, event in watched.values():
            sys.monitoring.set_local_events(tool, code, event)
        yield
    finally:
        for code, _ in watched.values():
            sys.monitoring.set_local_events(tool, code, events.NO_EVENTS)
        for event in (events.PY_START, events.INSTRUCTION):
            sys.monitoring.register_callback(tool, event, None)
        sys.monitoring.free_tool_id(tool)


@contextmanager
def recorded(names: list[str], remembers: bool = False) -> Iterator[Recorder]:
    """A recorder of every goldfish game that Python plays meanwhile with cards of these
    names (``goldfish_tables.card_names``): the caller calls ``begin`` before each and reads
    ``works`` after it. ``remembers``: whether the exporter keeps its answers as it does by
    itself, and so makes fewer tries."""
    recorder = Recorder(names)
    Pool = exporter.GoldfishManaPool
    paying_for, any_payment, mulligan = Pool.paying_for, Pool._any_payment, exporter.commander_mulligan_goldfish

    def asked_anew(pool, *args):
        pool.answers = NO_ANSWERS
        return any_payment(pool, *args)

    def kept_apart(*args):
        dealt = mulligan(*args)
        recorder.mulliganed()
        return dealt
    with ExitStack() as stack:
        stack.enter_context(searched(recorder))     # first: it looks for the exporter's own functions
        for owner, name, value in (
                (Pool, "can_cast", lambda pool, pips: recorder.can_cast(pool, pips)),
                (Pool, "pay", lambda pool, pips, keep=(): recorder.pay(pool, pips, keep)),
                (Pool, "paying_for", lambda pool, spell: recorder.paying_for(paying_for, pool, spell)),
                (Pool, "_any_payment", any_payment if remembers else asked_anew),
                (Pool, "_match", recorder.counted("match", Pool._match)),
                (exporter, "commander_mulligan_goldfish", kept_apart),
                *((exporter, name, recorder.counted(name, getattr(exporter, name)))
                  for name in ("refresh_pool", "combo_line_costs", "assembly_tutor_cost"))):
            stack.enter_context(patch.object(owner, name, value))
        yield recorder
