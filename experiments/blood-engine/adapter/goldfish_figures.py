"""A chunk's figures, which a binary sends in place of its games' records when it is
asked to (goldfish_wire.py, "The answer of figures"): their type, and what of them no
chunk of games can give.

No game is seen here. Each number is held to its type and bounds (``kind_of(Figures)``)
and the sums to ``RULES``: relations that hold for every chunk of games because of what
the port does with a game, so that figures which break one are of no games at all.
What passes may still be wrong: a field's histogram in another's place, a turn's or a
line's in another's, a wrong ``meaningful_board`` within its bounds, one game's error
that another's hides. Those are the audit's to find in the chunk that it is asked for,
and the parity tests' on the games that they play.

Each rule quotes the statement of goldfish/, or the line of the contract, that makes it true. When that statement
goes, the rule is to be read again; a relation that no statement makes true is none.
"""

from bisect import bisect_left
from collections.abc import Callable, Iterator
from dataclasses import dataclass, fields
from itertools import accumulate, pairwise
from operator import lt, mul
from typing import Annotated

from goldfish_schema import Row, Whole
from goldfish_tables import Tables


@dataclass(frozen=True, kw_only=True)
class Histogram:
    """What a field is on a turn in a chunk's games: each value once, rising, and
    for each the number of games that have it."""
    values: Annotated[list[int], Row(list, Whole())]
    counts: Annotated[list[int], Row(list, Whole(least=1))]

    def games_from(self, value: int) -> int:
        """The games that have ``value`` or more."""
        return sum(self.counts[bisect_left(self.values, value):])

    def total(self) -> int:
        return sum(map(mul, self.values, self.counts))


ByTurn = Annotated[list[int], Row(list, Whole())]      # a number of games for each turn


@dataclass(frozen=True, kw_only=True)
class Figures:
    """The names are those of ``_run_goldfish_chunk``'s result and of the port's ``Turn``."""
    games: Annotated[int, Whole(least=1)]
    lands: list[Histogram]
    ramp: list[Histogram]
    threats: list[Histogram]
    available_mana: list[Histogram]
    pressure: list[Histogram]
    combat: list[Histogram]
    cumulative_damage: list[Histogram]
    commander_cast: ByTurn
    first_threat: ByTurn
    meaningful_board: ByTurn
    lethal_proxy: ByTurn
    combo_lethal: ByTurn
    assembled: list[ByTurn]


HISTOGRAMS = tuple(field.name for field in fields(Figures) if field.type == list[Histogram])
COUNTS = tuple(field.name for field in fields(Figures) if field.type == ByTurn)


def figures_from(said: dict) -> Figures:
    """FIGURES off the wire, of the kind declared."""
    return Figures(**said | {field: [Histogram(**each) for each in said[field]] for field in HISTOGRAMS})


# --- The rules ---


def counts_by_turn(figures: Figures) -> Iterator[tuple[str, list[int]]]:
    yield from ((field, getattr(figures, field)) for field in COUNTS)
    yield from ((f"assembled, line {line},", by_turn) for line, by_turn in enumerate(figures.assembled))


def histograms(figures: Figures) -> Iterator[tuple[str, Histogram]]:
    """Each, with the words for where it is."""
    return ((f"{field} of turn {turn}", each) for field in HISTOGRAMS
            for turn, each in enumerate(getattr(figures, field), 1))


def after_the_first(*by_turn: list) -> Iterator[tuple]:
    """For each turn from 2: its number, and of each list the turn before's member and its own."""
    return ((turn, *pairs) for turn, pairs in enumerate(zip(*map(pairwise, by_turn)), 2))


def behind(first: Histogram, second: Histogram) -> bool:
    """Whether, each sorted, some game of ``second`` has less than the game of
    ``first`` in its place. Where no game's own value is less, none is: then no
    more games of ``second`` than of ``first`` are below any value."""
    fewer = [0, *accumulate(second.counts)]
    return any(fewer[bisect_left(second.values, value)] > games
               for value, games in zip(first.values, accumulate(first.counts, initial=0)))


# main.blood, `play`: "for _ in 0..deals.games()".
def the_games_asked_for(figures: Figures, _: Tables, games: int) -> Iterator[str]:
    if figures.games != games:
        yield f"games: {figures.games}, not the {games} asked for"


# game.blood, `Game.play`: "for turn in 1..=tables.turns", each with one `records.turn`;
# "for _ in tables.lines { game.assembled.push(0) }".
def the_turns_and_lines_of_the_tables(figures: Figures, tables: Tables, _: int) -> Iterator[str]:
    for field, by_turn in (*((field, getattr(figures, field)) for field in HISTOGRAMS), *counts_by_turn(figures)):
        if len(by_turn) != tables.turns:
            yield f"{field.rstrip(',')}: {len(by_turn)} turns, not {tables.turns}"
    if len(figures.assembled) != len(tables.assembly_lines):
        yield f"assembled: {len(figures.assembled)} lines, not {len(tables.assembly_lines)}"


# The contract's: what a histogram is.
def a_count_for_each_value(figures: Figures, *_) -> Iterator[str]:
    for where, each in histograms(figures):
        if len(each.values) != len(each.counts):
            yield f"{where}: {len(each.values)} values and {len(each.counts)} counts"


# The contract's, as above.
def values_that_rise(figures: Figures, *_) -> Iterator[str]:
    for where, each in histograms(figures):
        if not all(map(lt, each.values, each.values[1:])):
            yield f"{where}: values that do not rise"


# game.blood, `Game.play`: "records.turn(game.end_turn(tables, turn)?)": each game has one value of each on each turn.
def counts_of_every_game(figures: Figures, *_) -> Iterator[str]:
    for where, each in histograms(figures):
        if sum(each.counts) != figures.games:
            yield f"{where}: counts of {sum(each.counts)} games, not of {figures.games}"


# As above: a flag of `Turn` is one a game and turn, and so is a line's turn (`Records.end_game`).
def no_more_than_the_games(figures: Figures, *_) -> Iterator[str]:
    for field, by_turn in counts_by_turn(figures):
        for turn, games in enumerate(by_turn, 1):
            if games > figures.games:
                yield f"{field} of turn {turn}: {games} games of {figures.games}"


# game.blood: `cast_one` has "game.commander_out = true", `play_turn` "game.combo_ready = game.pays_one()" under
# "if combo_open", which asks for "!game.combo_ready", and "game.assembled[index] = turn" after
# "game.assembled[index] != 0 { continue }"; nothing but `Game.play`, as a game begins, puts one back.
# `meaningful_board` is of the pressure, the threats and the commander
# ("pressure >= least || threats >= 2 || game.commander_out && pressure + 1 >= least"), none of which falls
# (`never_behind_the_turn_before`).
def what_stays_true(figures: Figures, *_) -> Iterator[str]:
    for field, by_turn in counts_by_turn(figures):
        if field in ("first_threat", "lethal_proxy"):
            continue            # said exactly by the threats and the damage, below
        for turn, (before, games) in after_the_first(by_turn):
            if games < before:
                yield f"{field} of turn {turn}: {games}, after {before} the turn before"


# game.blood, `play_turn`: "if combo_open", by `Game.combo_is_open`:
# "!tables.combo_lines.is_empty() && !game.combo_ready".
def no_combo_without_a_line(figures: Figures, tables: Tables, _: int) -> Iterator[str]:
    if not tables.combo_lines and any(figures.combo_lethal):
        yield f"combo_lethal: {figures.combo_lethal}, of a deck with no combo line"


# game.blood, `end_turn`: "first_threat: threats > 0".
def a_threat_where_one_is_out(figures: Figures, *_) -> Iterator[str]:
    for turn, (threats, games) in enumerate(zip(figures.threats, figures.first_threat), 1):
        if games != threats.games_from(1):
            yield f"first_threat of turn {turn}: {games}, not the {threats.games_from(1)} games with a threat"


# game.blood, `end_turn`: "lethal_proxy: game.damage >= tables.lethal_damage.to_u64()".
def lethal_from_the_damage_on(figures: Figures, tables: Tables, _: int) -> Iterator[str]:
    for turn, (damage, games) in enumerate(zip(figures.cumulative_damage, figures.lethal_proxy), 1):
        if games != (lethal := damage.games_from(tables.lethal_damage)):
            yield f"lethal_proxy of turn {turn}: {games}, not the {lethal} games with {tables.lethal_damage} damage"


# game.blood, `Game.play`: "game.damage = 0"; combat.blood, `Game.attack`: "game.damage += game.combat", once a turn.
def the_first_combat_is_all_the_damage(figures: Figures, *_) -> Iterator[str]:
    if figures.cumulative_damage[:1] != figures.combat[:1]:
        yield "cumulative_damage of turn 1: not that of its combat"


# combat.blood, `Game.attack`: "game.damage += game.combat", once a turn (`play_turn`: "game.attack(tables, turn)"), and
# game.blood, `end_turn`, records both. So, over the games, the sums add up; and in each game the damage is no less than
# before, no less than the turn's combat, and from the least and to the most that the two can make together.
def damage_adds_up(figures: Figures, *_) -> Iterator[str]:
    for turn, (before, damage), (_, combat) in after_the_first(figures.cumulative_damage, figures.combat):
        if damage.total() != before.total() + combat.total():
            yield (f"cumulative_damage of turn {turn}: {damage.total()} in all, not {before.total()} and the "
                   f"{combat.total()} of its combat")


def damage_holds_its_combat(figures: Figures, *_) -> Iterator[str]:
    for turn, (_, damage), (_, combat) in after_the_first(figures.cumulative_damage, figures.combat):
        if behind(combat, damage):
            yield f"cumulative_damage of turn {turn}: a game of less than any of its combat's"


def the_least_damage(figures: Figures, *_) -> Iterator[str]:
    for turn, (before, damage), (_, combat) in after_the_first(figures.cumulative_damage, figures.combat):
        if damage.values[0] < (least := before.values[0] + combat.values[0]):
            yield (f"cumulative_damage of turn {turn}: a game of {damage.values[0]}, less than the least before and "
                   f"the least of its combat, {least}")


def the_most_damage(figures: Figures, *_) -> Iterator[str]:
    for turn, (before, damage), (_, combat) in after_the_first(figures.cumulative_damage, figures.combat):
        if damage.values[-1] > (most := before.values[-1] + combat.values[-1]):
            yield (f"cumulative_damage of turn {turn}: a game of {damage.values[-1]}, more than the most before and "
                   f"the most of its combat, {most}")


# In a game, none of these falls. The damage: above. The others are counts and a sum over the permanents that are out
# (game.blood, `end_turn`: "for permanent in game.board.permanents"), and a permanent's kind, threat and impact are what
# it entered with (board.blood, `put_spell` and `put_land`). One way leads off the battlefield, `Board.leave_last`, and
# one place takes it: `play_land`, "game.board.leave_last(fetch_land)?", for a land, which has no threat and no impact,
# and after it the land that it found enters: "game.board.put_land(tables, target.land, target.tapped, turn)".
def never_behind_the_turn_before(figures: Figures, *_) -> Iterator[str]:
    for field in ("lands", "ramp", "threats", "pressure", "cumulative_damage"):
        for turn, (before, now) in after_the_first(getattr(figures, field)):
            if behind(before, now):
                yield f"{field} of turn {turn}: a game of fewer than any the turn before, place by place"


# game.blood, `end_turn`: "pressure >= least || threats >= 2 || game.commander_out && pressure + 1 >= least". Of how
# many games have each part: those that have one of them are at least as many as have the first, as have the second,
# and as must have both halves of the third; and at most as many as have the second and, beside them, either a pressure
# of least - 1, or the first or the commander.
def meaningful_boards(figures: Figures, tables: Tables, _: int) -> Iterator[str]:
    least = tables.meaningful_pressure
    for turn, (pressure, threats, commander, games) in enumerate(zip(
            figures.pressure, figures.threats, figures.commander_cast, figures.meaningful_board), 1):
        enough, nearly, two = pressure.games_from(least), pressure.games_from(least - 1), threats.games_from(2)
        fewest = max(enough, two, nearly + commander - figures.games)
        most = min(figures.games, two + min(nearly, enough + commander))
        if not fewest <= games <= most:
            yield f"meaningful_board of turn {turn}: {games}, not {fewest} to {most}"


# In the order that they are asked: the later ones read what the first five have found to be a chunk's figures.
RULES: tuple[Callable[[Figures, Tables, int], Iterator[str]], ...] = (
    the_games_asked_for, the_turns_and_lines_of_the_tables, a_count_for_each_value, values_that_rise,
    counts_of_every_game, no_more_than_the_games, what_stays_true, no_combo_without_a_line, a_threat_where_one_is_out,
    lethal_from_the_damage_on, the_first_combat_is_all_the_damage, damage_adds_up, damage_holds_its_combat,
    the_least_damage, the_most_damage, never_behind_the_turn_before, meaningful_boards)


def figures_fault(figures: Figures, tables: Tables, games: int) -> str | None:
    """What of the figures is not what ``games`` games of these tables can give, by
    the first rule that they break; None when they break none."""
    return next((fault for rule in RULES for fault in rule(figures, tables, games)), None)
