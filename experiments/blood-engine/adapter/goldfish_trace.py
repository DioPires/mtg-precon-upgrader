"""The payment trace and the work counters of a goldfish game: what it asks its
mana pools, in order, and how much it does to answer. This file says how both are
counted and written, in Python and in Blood; ``recorded`` takes them from
Python's games by wrapping the exporter's functions from outside, for as long as
it is entered.

A question is a call of ``GoldfishManaPool.can_cast`` or ``pay`` made from
outside the pool. A call that the pool makes while it answers one, on itself or
on a pool it derived, is not; both tries of ``find_payment`` are.

A question's line is ASCII text, its parts parted by one blank:

    can POOL COST ANSWER            ANSWER: "yes" or "no"
    pay POOL COST KEEP ANSWER       ANSWER: "no", or the POOL that the payment leaves

- POOL: ``TURN PHASE ATOMS TAPPED TAPPING``, parted by ":".
  - TURN: the pool's turn. PHASE: "m" in the main phase, "c" after combat; then
    "l" for the end of the turn's pool (``lasting_only``).
  - ATOMS: the pool's mana in its order, parted by ",". One mana: its colours, in
    the order WUBRGC; its source's number, or "-" for one with no source; "o" and
    its spend order (``ManaAtom.order``), left out for 0; then, each only where it
    holds, "x" (one-shot, ``once``), "r" (``reserve``), "t" (``taps``), "g" (one
    of a one-colour activation's, ``group``: the group is the source's own, so its
    number is the source's). So "W3t" is one white mana of source
    3, whose {T} makes it. Floating mana is that of a source in TAPPED, or of none.
  - TAPPED and TAPPING: the numbers of the sources in the pool's two sets, from the
    smallest, parted by ",".
- COST: the generic mana, then a letter for each coloured pip in the order WUBRGC:
  "2WW", "0"; then each two-colour hybrid symbol in the cost's order: "5(RG)(RG)".
  What a cost says of its total and its {X} is not written.
- KEEP: what must stay payable, in order: the holds parted by ";", the costs of
  one, any of which keeps it, by "/". "-" for none, and a hold of no cost is "!".

A source is numbered from 0 by its first appearance in the game's trace: in the
order of the lines, and in a line that of ATOMS, of the pool asked and then of the
pool left. Every number in TAPPED and TAPPING is that of a source seen before.

A game's ``digest`` is the CRC-32 (zlib's, ISO-HDLC: "123456789" gives cbf43926)
of its lines, each ended by "\\n". It finds a difference; it proves nothing
against a forger.

The counters are a game's calls of four functions, whoever makes them: ``_match``
(the inner search), ``refresh_pool``, ``combo_line_costs`` and
``assembly_tutor_cost``; and ``Searches``.

A binary of ``goldfish_run.FEWER_TRIES`` leaves out calls of ``_match`` whose answer is
known, and counts those that it makes (results-stage2.md, "Tries of the search that the
port leaves out"): no more than Python in any game.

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
from goldfish_schema import LEFT_OUT, Each, Text, Whole

exporter = run.exporter
COLOURS = "WUBRGC"
Count = Annotated[int, Whole(most=2**63 - 1)]


@dataclass(frozen=True, kw_only=True)
class Searches:
    """What Python searches, scans or counts and the figures of a game do not show (the docstring above): the calls
    of the function of its name, or how often a place inside one is come to, where ``COUNTED`` has it so."""
    should_goldfish_mulligan: Count     # a hand looked through, the third too, which is kept anyhow
    land_play_score: Count              # a land of the hand scored on the board, an only one too
    present_colors_played: Count        # what our lands make, gone through for that
    choose_best_land_index: Count       # the lands that a search can find, scored
    present_colors_searched: Count      # what our lands make, once for all of those
    land_enters_tapped: Count           # how a land would enter, by what is out
    crack_target: Count                 # a fetch land's search, for its score and as it is played
    crack_target_entry: Count           # how the land that it found enters, asked again
    spell_cost_reduction: Count         # the board looked through for what takes mana off a spell
    tap_payments: Count                 # and for what could be tapped for one
    allocate: Count                     # the preferred payment looked for: also of a cost of nothing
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


class Place(NamedTuple):
    """Inside a function: where the one line of this text reads or sets this word."""
    function: str
    line: str
    word: str


GAME = "simulate_goldfish_game"
# What each counts in the exporter: a function, by its name as the interpreter says it, whose calls are counted, or a
# place in one, by how often it is come to.
COUNTED: dict[str, str | Place] = {
    **{name: name for name in (
        "should_goldfish_mulligan", "land_play_score", "choose_best_land_index", "land_enters_tapped", "crack_target",
        "spell_cost_reduction", "tap_payments", "card_zone", "count_creature_permanents", "devotion_to",
        "self_reduction", "creature_entry_triggers", "entry_trigger_times", "static_haste_active", "team_haste_active",
        "set_entry_ready_turn", "hatch_egg_multiplier", "hatch_from_library", "combat_phase_damage")},
    **{name: f"{GAME}.<locals>.{name}" for name in (
        "held_reach", "mark_combat_entry", "engine_hold_cost", "assault_hold", "hatch_engine_state",
        "run_combat_phase_hatches")},
    "allocate": "GoldfishManaPool._allocate", "plain_payable": "_plain_payable",
    "payable_assignments_search": "payable_assignments.<locals>.search",
    "walk": "GoldfishManaPool._payments.<locals>.walk",
    "present_colors_played": Place("land_play_score", "present_colors = set()", "present_colors"),
    "present_colors_searched": Place("choose_best_land_index", "present_colors = set()", "present_colors"),
    "crack_target_entry": Place("crack_target", "return found[0], test(found[0])", "test"),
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
    # Two stand-ins. What adds a hatch is counted by a line that this function has twice (10454, 10490), and a place is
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
    """A game's trace, as its count and digest, and its counters."""
    asked: Count                    # questions
    digest: Annotated[int, Whole(most=2**32 - 1)]
    match: Count
    refresh_pool: Count
    combo_line_costs: Count
    assembly_tutor_cost: Count
    questions: Annotated[list[str], Each(list, Text(ascii=True))] | None    # the lines, in a full trace
    searches: Annotated[Searches | None, LEFT_OUT]      # None: a binary from before they were counted


def digest_of(lines: Collection[str]) -> int:
    return zlib.crc32("".join(f"{line}\n" for line in lines).encode("ascii"))


class Recorder:
    """The trace of the game being played."""

    def __init__(self):
        self.begin()

    def begin(self) -> None:
        """A new game."""
        self.lines: list[str] = []
        self.calls = dict.fromkeys(("match", "refresh_pool", "combo_line_costs", "assembly_tutor_cost"), 0)
        self.searches = dict.fromkeys(COUNTED, 0)
        # By id. The source is held too, so that no later one is given its id.
        self.sources: dict[int, tuple[int, dict]] = {}
        self.answering = False

    def work(self, full: bool) -> Work:
        return Work(asked=len(self.lines), digest=digest_of(self.lines), questions=list(self.lines) if full else None,
                    searches=Searches(**self.searches), **self.calls)

    # --- The text of a question ---

    def atom(self, atom) -> str:
        source = "-"
        if atom.source is not None:
            source = self.sources.setdefault(id(atom.source), (len(self.sources), atom.source))[0]
        return "".join((*(colour for colour in COLOURS if colour in atom), str(source),
                        f"o{atom.order}" if atom.order else "", "x" if atom.once else "", "r" if atom.reserve else "",
                        "t" if atom.taps else "", "g" if atom.group is not None else ""))

    def pool(self, pool) -> str:
        atoms = ",".join(map(self.atom, pool.sources))
        tapped, tapping = (",".join(map(str, sorted(self.sources[source][0] for source in sources)))
                           for sources in (pool.tapped, pool.tapping))
        phase = ("c" if pool.post_combat else "m") + ("l" if pool.lasting_only else "")
        return f"{pool.turn}:{phase}:{atoms}:{tapped}:{tapping}"

    def cost(self, cost: dict) -> str:
        pairs = ("".join(colour for colour in COLOURS if colour in pair) for pair in cost.get("hybrid", ()))
        return "".join((str(cost.get("generic", 0)), *(colour * cost.get(colour, 0) for colour in COLOURS),
                        *(f"({pair})" for pair in pairs)))

    def keep(self, keep) -> str:
        return ";".join("/".join(map(self.cost, costs)) or "!" for costs in keep) or "-"

    # --- What is put in the exporter's place ---

    def can_cast(self, real, pool, pips):
        if self.answering:
            return real(pool, pips)
        asked = f"can {self.pool(pool)} {self.cost(pips)}"
        found = self.answer(real, pool, pips)
        self.lines.append(f"{asked} {'yes' if found else 'no'}")
        return found

    def pay(self, real, pool, pips, keep=()):
        if self.answering:
            return real(pool, pips, keep)
        asked = f"pay {self.pool(pool)} {self.cost(pips)} {self.keep(keep)}"
        left = self.answer(real, pool, pips, keep)
        self.lines.append(f"{asked} {'no' if left is None else self.pool(left)}")
        return left

    def answer(self, real, *args):
        self.answering = True
        try:
            return real(*args)
        finally:
            self.answering = False

    def counted(self, name: str, real):
        def call(*args, **kwargs):
            self.calls[name] += 1
            return real(*args, **kwargs)
        return call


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
    """Count into ``recorder.searches`` what ``COUNTED`` says while it is entered."""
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
        recorder.searches[on_entry[id(code)]] += 1

    def stepped(code: CodeType, offset: int):
        counter = on_word.get((id(code), offset))
        if counter is None:
            return sys.monitoring.DISABLE
        recorder.searches[counter] += 1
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
def recorded() -> Iterator[Recorder]:
    """A recorder of every goldfish game that Python plays meanwhile: the caller
    calls ``begin`` before each and reads ``work`` after it."""
    recorder = Recorder()
    Pool = exporter.GoldfishManaPool
    can_cast, pay = Pool.can_cast, Pool.pay
    with ExitStack() as stack:
        stack.enter_context(searched(recorder))     # first: it looks for the exporter's own functions
        for owner, name, value in (
                (Pool, "can_cast", lambda pool, pips: recorder.can_cast(can_cast, pool, pips)),
                (Pool, "pay", lambda pool, pips, keep=(): recorder.pay(pay, pool, pips, keep)),
                (Pool, "_match", recorder.counted("match", Pool._match)),
                *((exporter, name, recorder.counted(name, getattr(exporter, name)))
                  for name in ("refresh_pool", "combo_line_costs", "assembly_tutor_cost"))):
            stack.enter_context(patch.object(owner, name, value))
        yield recorder
