"""for_step_4.py: what the binary of step 3 takes and step 4's has to play otherwise or refuse, each seen here. With pytest,
from the repository root; it needs the built file of rules-1 and times nothing.

1. Mana that leaves a source and returns. broodfire-hatchery's tables with a commander who makes {R} beside her ability,
   so that what untaps her gives her mana again: the first 300 games of the export's first chunk, from after their
   mulligans, by Python and by the binary, and where their records differ.
2. ``limited_mana`` of zada-hedron-grinder with a mana that is an empty text for anything else, and with two entries for
   one card: whether the binary refuses each, and whether the adapter does."""
import sys
from dataclasses import replace
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ENGINE / part) for part in ("adapter", "bench", "tests")]
import goldfish_fields
import goldfish_reference
import goldfish_run
import run
import test_goldfish_blood as made
from goldfish_schema import Refused
from goldfish_wire import TURN_FIELDS, request_of

BINARY = run.binary_of("rules-1", stages=goldfish_run.STEPS)


def returned_mana() -> None:
    tables = made.HATCHING
    tables = replace(tables, cards=[
        replace(card, makes=["R"], taps_for_mana=True) if number == tables.commander else card
        for number, card in enumerate(tables.cards)])
    deals = made.starts(made.BROODFIRE, 300)
    with goldfish_fields.playing_from(tables) as deck:
        python, _ = goldfish_reference.play(deck, deals, "off")
    [blood] = goldfish_run.played(BINARY, request_of(tables, [deals], "off")).answer.chunks
    other = [(number, turn, field, ours[place], theirs[place])
             for number, (one, two) in enumerate(zip(python, blood, strict=True))
             for turn, (ours, theirs) in enumerate(zip(one.turns, two.turns, strict=True), 1)
             for place, field in enumerate(TURN_FIELDS) if ours[place] != theirs[place]]
    print(f"a commander who makes mana: {len({number for number, *_ in other})} of {len(blood)} games have another "
          f"record; the fields: {sorted({field for _, _, field, *_ in other})}; the binary's less Python's: "
          f"{sorted({theirs - ours for *_, ours, theirs in other})}")
    print("  the first: game {}, turn {}, {}: Python {}, the binary {}".format(*other[0]))


def entries() -> None:
    right, deals = made.TABLES[made.ZADA], made.starts(made.ZADA, 2)
    [entry] = right.limited_mana
    for what, limited in (("an empty text", [replace(entry, others=[""])]), ("two entries", [entry, entry])):
        done = made.answered(BINARY, made.put(made.LIMITED, "tables", "limited_mana", [vars(each) for each in limited]))
        try:
            request_of(replace(right, limited_mana=limited), [deals], "off")
            adapter = "takes it"
        except Refused as refusal:
            adapter = f"refuses it: {refusal}"
        print(f"limited_mana with {what}: the binary ends with exit {done.returncode}; the adapter {adapter}")


returned_mana()
entries()
