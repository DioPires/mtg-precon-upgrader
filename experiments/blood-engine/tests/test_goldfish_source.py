"""What is read off the source of the Blood goldfish (goldfish/) alone: that every search that can end early has a
verdict, and who makes an id of a number and who changes the library. No game is played and no binary run; the
source is that of the catch-up under way, the last label of ``goldfish_run.STEPS`` (roadmap.md).

    uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_goldfish_source.py
"""

import re
import subprocess
import sys

import pytest

import run


def without_comments(source: str) -> str:
    """The source up to each line's `//`, one inside a "string" left as it is."""
    return re.sub(r'("(?:\\.|[^"\\\n])*")|//.*', lambda found: found[1] or "", source)


def times_named(name: str) -> dict[str, int]:
    """How often each file of goldfish/ has the name in its code, its strings included."""
    counts = {path.stem: len(re.findall(rf"\b{name}\b", without_comments(path.read_text())))
              for path in (run.EXPERIMENT / "goldfish").glob("*.blood")}
    return {file: count for file, count in counts.items() if count}


EXITS = run.EXPERIMENT / "bench/results/goldfish_catchup_scripts/exits.py"
# A search that ends before what Python counts of it; one fused into one loop where Python has two, with every exit line
# as it stands; and a count that the port once left out.
EARLY_STOPS = {
    "none": ("lines", "", ""),
    "at a piece that nothing brings": (
        "lines", "    trace.searches.zones += missing.len()\n",
        "    if missing.meets(zones.out) { return false }\n    trace.searches.zones += missing.len()\n"),
    "at an open slot with no tutor": (
        "lines", "            lacking.open.push(place)\n        }\n    }\n"
        "    for index in 0..lacking.open.len() {\n        let slot = line.slots[lacking.open[index]]\n",
        "            let slot = line.slots[place]\n"),
    "at a spell that is not copied": ("game", "|| !copying.is_spell { return 0 }",
                                      "|| !copying.is_copied { return 0 }")}


@pytest.mark.parametrize("back", EARLY_STOPS)
def test_every_early_exit_has_a_verdict(tmp_path, back):
    # Not reached end to end: a search that stops early gives the same game. Of these three a counter of the trace
    # would show each; not every search has one (goldfish_trace.py), so every exit keeps a verdict.
    file, text, early = EARLY_STOPS[back]
    for path in (run.EXPERIMENT / "goldfish").glob("*.blood"):
        source = path.read_text()
        assert path.stem != file or not text or source.count(text) == 1
        (tmp_path / path.name).write_text(source.replace(text, early) if path.stem == file and text else source)
    done = subprocess.run([sys.executable, "-B", str(EXITS), str(tmp_path)], capture_output=True, text=True,
                          cwd=run.EXPERIMENT.parent.parent)
    assert (done.returncode, done.stderr.startswith("no verdict: ")) == ((0, False) if back == "none" else (1, True))


def test_a_number_becomes_an_id_in_one_place():
    """A pattern check on the source: it catches an id made of a number where that is written plainly, not one hidden
    on purpose. The compiler does not enforce the rest of what is counted here."""
    # Not reached end to end: a permanent's number and its place on the board are the same until one leaves, which
    # none does but a fetch land. The compiler refuses `CardId { raw }` outside goldfish.ids and any part of `Entries`
    # outside board.blood. The rest is held by name, whatever a call of it looks like: an alias, a parameter or a
    # function kept as a value has to name one of these once more.
    assert times_named("Ordinal") == {}                                     # the trait that makes an id of a number
    assert times_named("namespace goldfish.ids") == {"ids": 1, "board": 1}  # who may write `CardId { raw }`
    # An id's number, which any file could read: the tables by id and the sets of ids; the making of a permanent's.
    # The wire's is no id's: it is the attribute of a field that is read as the text it stands in.
    assert times_named("raw") == {"ids": 14, "board": 1, "wire": 1}
    assert times_named(r"std\.Json\(raw") == {"wire": 1}
    # Who may have a card's number: its declaration, and the trace, which writes it.
    assert times_named(r"number(?=\()") == {"ids": 1, "trace": 1}
    assert times_named("mint_card") == {"ids": 1, "deals": 1, "tables": 2}  # its declaration; the cards of a request
    assert times_named("mint_permanent") == {"board": 3}                    # its declaration, a spell, a land
    assert times_named("Entries") == {"board": 9}                           # its declaration, the board's, a new game's
    # Its declaration; the tables' own and the three readings of a request's numbers.
    assert times_named("Numbers") == {"ids": 10, "tables": 14}
    # Free functions that make ids of numbers: `priv` keeps them in the namespace, not in the file. Each one's
    # declaration and calls, and every use of a `Numbers`, without which none of them can be called.
    assert times_named("card_at") == {"tables": 23}
    assert times_named("cards_at") == {"tables": 11}
    assert times_named("card_set") == {"tables": 24}
    assert times_named("numbers") == {"deals": 3, "ids": 6, "tables": 93, "trace": 6}     # trace: its own list


def test_the_library_is_changed_by_its_own_functions_alone():
    """A pattern check on the source, as the one above: it counts spellings, and a way around library.blood that is
    written otherwise passes. `priv` keeps the three fields of a `Library` in the namespace, which every file of the
    game is in, and not in library.blood, whose functions hold them equal to each other: the compiler holds nothing."""
    # Not reached end to end: a card put into the one and not into the others gives a wrong answer only where a line
    # asks for that card. A field under the name that the game has for its library, or the lines for theirs:
    assert times_named(r"library\.(?:cards|copies|held)(?!\()") == {"library": 19}
    # The library by itself, not a call of one of its functions: the two that are handed it for the lines' costs.
    assert times_named(r"\w+\.library(?![.\w])") == {"game": 2}
    # Its type, as whoever takes one or makes one names it; and who takes one to change it.
    assert times_named("Library") == {"library": 22, "game": 2, "lines": 3}
    assert times_named(r"mut \w+: Library") == {"library": 7}
    # A card that is counted out and not taken: the declaration, and the four ways that a card leaves.
    assert times_named(r"leaves(?=\()") == {"library": 5}
