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
``assembly_tutor_cost``.
"""

import zlib
from collections.abc import Collection, Iterator
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from typing import Annotated
from unittest.mock import patch

import run
from goldfish_schema import Each, Text, Whole

exporter = run.exporter
COLOURS = "WUBRGC"
Count = Annotated[int, Whole(most=2**63 - 1)]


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
        # By id. The source is held too, so that no later one is given its id.
        self.sources: dict[int, tuple[int, dict]] = {}
        self.answering = False

    def work(self, full: bool) -> Work:
        return Work(asked=len(self.lines), digest=digest_of(self.lines), questions=list(self.lines) if full else None,
                    **self.calls)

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


@contextmanager
def recorded() -> Iterator[Recorder]:
    """A recorder of every goldfish game that Python plays meanwhile: the caller
    calls ``begin`` before each and reads ``work`` after it."""
    recorder = Recorder()
    Pool = exporter.GoldfishManaPool
    can_cast, pay = Pool.can_cast, Pool.pay
    with ExitStack() as stack:
        for owner, name, value in (
                (Pool, "can_cast", lambda pool, pips: recorder.can_cast(can_cast, pool, pips)),
                (Pool, "pay", lambda pool, pips, keep=(): recorder.pay(pay, pool, pips, keep)),
                (Pool, "_match", recorder.counted("match", Pool._match)),
                *((exporter, name, recorder.counted(name, getattr(exporter, name)))
                  for name in ("refresh_pool", "combo_line_costs", "assembly_tutor_cost"))):
            stack.enter_context(patch.object(owner, name, value))
        yield recorder
