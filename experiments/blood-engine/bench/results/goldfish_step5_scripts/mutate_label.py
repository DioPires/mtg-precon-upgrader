"""mutate_label.py LABEL [TITLE ...]: each edit of EDITS[LABEL] by itself in a copy of goldfish/, whose source is to be
LABEL's, built as the listed binary is and put in its place, for the tests of that label at 320 games and 2 random
decks a draw: test_goldfish_figures_blood.py, test_goldfish_blood.py and test_goldfish_same_answers.py, in this order.
What they say is told, up to the first assertion that fails (step 2's outcome.py). ONLY in the environment is a name's
part that a test must have beside the label. In new temporary folders, which this run makes and takes away. With
pytest, from the repository root."""
import os, shutil, subprocess, sys, tempfile
from pathlib import Path

BASE = Path("experiments/blood-engine")
sys.path.insert(0, str(BASE / "bench/results/goldfish_step2_scripts"))
import outcome

BLOOD = Path.home() / ".blood/bin/blood"
MANA = "Ranked { key: "
CHOICES = "    search.choices.sort_by { a, b => a.combat.cmp(b.combat) }\n"
# A count of copies that goes under nothing stops the binary: here it goes round, so that a test has to tell.
NO_TRAP = (("library", "at(card).to_owned() - 1\n", "at(card).to_owned().wrapping_sub(1)\n"),)
EDITS = {
    "strict-1": {
        "no edit": (),
        "a trace by another name is off": (
            ("wire", '_ => fail goldfish.Refusal { message: "trace: neither off, digest nor full" }', "_ => .Off"),),
        "a role by another name is a tutor's": (
            ("wire", '_ => fail goldfish.Refusal { message: "role: neither tutor nor recursion" }', "_ => .Tutor"),),
        "a tutor is read as recursion": (("wire", '"tutor" => .Tutor', '"tutor" => .Recursion'),),
        "a digest is read as the whole trace": (("wire", '"digest" => .Digest', '"digest" => .Full'),),
        "the trace is an enum that the decoder reads": (
            ("wire", "@derive(Copy, Eq)\npub enum Trace {",
             '@derive(Copy, Eq, std.Json)\n@std.Json(rename_all: "snake_case")\npub enum Trace {'),
            ("wire", "    pub trace: str\n", "    pub trace: Trace\n"),
            ("wire", "    let trace = Trace.of(request.trace)?\n", "    let trace = request.trace\n")),
        "the role is an enum that the decoder reads": (
            ("wire", "@derive(Copy, Eq)\npub enum Role {",
             '@derive(Copy, Eq, std.Json)\n@std.Json(rename_all: "snake_case")\npub enum Role {'),
            ("wire", "    pub role: str\n", "    pub role: Role\n"),
            ("tables", "goldfish.wire.Role.of(supply.role)?", "supply.role")),
        "the contract's bound of an audit is not looked at": (
            ("wire", "if chunk > goldfish.MOST {", "if false {"),),
        "the contract's bound of an audit is one less": (
            ("wire", "if chunk > goldfish.MOST {", "if chunk >= goldfish.MOST {"),),
        "a figure is given under another's name": (
            ("figures", '"pressure", |turn| turn.pressure', '"pressure", |turn| turn.available_mana'),),
    },
    "insert-1": {
        "no edit": (),
        "what comes stands before its equals": (("pool", "list[at - 1].key > new.key", "list[at - 1].key >= new.key"),),
        "what comes stands last": (("pool", "while at > 0 && list[at - 1].key > new.key {", "while false {"),),
        "the greatest first": (("pool", "list[at - 1].key > new.key", "list[at - 1].key < new.key"),),
        "mana by rank alone": (("pool", MANA + "rank << 3 | mana.colours.len(), place", MANA + "rank << 3, place"),),
        "mana by its colours alone": (
            ("pool", MANA + "rank << 3 | mana.colours.len(), place", MANA + "mana.colours.len(), place"),),
        "mana in the pool's order": (("pool", "put_in_order(mut search.usable, ", "search.usable.push("),),
        "pips in a cost's order": (("pool", "key: makers[pip], place: pip", "key: 0, place: pip"),),
        "the commonest pip first": (("pool", "key: makers[pip], place: pip", "key: 999 - makers[pip], place: pip"),),
        "creatures in the pool's order": (("pool", "put_in_order(mut search.creatures, ", "search.creatures.push("),),
        "choices in the order they are made": (("pool", CHOICES, ""),),
        "choices of as much combat in any order": (
            ("pool", "search.choices.sort_by {", "search.choices.sort_unstable_by {"),),
    },
    "passes-1": {
        "no edit": (),
        "what comes stands before its equals": (("pool", "list[at - 1].key > new.key", "list[at - 1].key >= new.key"),),
        "mana by rank alone": (("pool", MANA + "rank << 3 | mana.colours.len(), place", MANA + "rank << 3, place"),),
        "mana in the pool's order": (("pool", "put_in_order(mut search.ordered, ", "search.ordered.push("),),
        "every creature's mana is for every try": (("pool", "each.key >= ATTACKER << 3 &&", "false &&"),),
        "no creature's mana is for any try": (
            ("pool", "!search.chosen.contains(source) { continue }", "true { continue }"),),
        "one mark for the paths of every pip": (
            ("pool", "mut search.seen, pip + 1, pip)", "mut search.seen, 1, pip)"),),
        "a mark for each step of a path": (("pool", "mut seen, path, paid - 1)", "mut seen, paid, paid - 1)"),),
        "a pip that is paid is never moved to other mana": (
            ("pool", "if paid == 0 || augment(mana, usable, pips, mut pays, mut seen, path, paid - 1) {",
             "if paid == 0 {"),),
        "generic by the cheapest alone": (
            ("pool", "&& is_paying(search.paying, pool.mana[each.place].source) {", "{"),),
        "generic by sources in use last": (
            ("pool", "&& is_paying(search.paying, pool.mana[each.place].source) {",
             "&& !is_paying(search.paying, pool.mana[each.place].source) {"),),
        "generic by mana that pays already": (
            ("pool", "if !search.used[each.place] {", "if search.pays[each.place] == 0 {"),),
    },
    "tries-1": {
        "no edit": (),
        "one creature is as none": (
            ("pool", "if search.creatures.is_empty() {", "if search.creatures.len() < 2 {"),),
        "the try with every creature is the answer": (("pool", "if search.creatures.is_empty() {", "if true {"),),
        "the try with no creature is made again": (("pool", "if search.creatures.is_empty() {", "if false {"),),
        "a try without creatures is left out": (
            ("pool", "for size in 0..=search.creatures.len() {", "for size in 1..=search.creatures.len() {"),),
        "what pays is tried again": (
            ("pool", "if pool.match_pips(mut search, mut trace, cost) { return true }",
             "if pool.match_pips(mut search, mut trace, cost) {\n"
             "                return pool.match_pips(mut search, mut trace, cost)\n            }"),),
        "choices in the order they are made": (("pool", CHOICES, ""),),
        "choices of as much combat in any order": (
            ("pool", "search.choices.sort_by {", "search.choices.sort_unstable_by {"),),
        "creatures in the pool's order": (("pool", "put_in_order(mut search.creatures, ", "search.creatures.push("),),
    },
    "payable-1": {
        "no edit": (),
        "the try with every creature is the payment": (("pool", "if search.creatures.is_empty() {", "if true {"),),
        "the try with no creature is made again": (("pool", "if search.creatures.is_empty() {", "if false {"),),
        "whether a cost is payable asks for the payment": (
            ("pool", "let found = pool.is_payable(mut search, mut trace, cost)\n    trace.can(",
             "let found = pool.allocate(mut search, mut trace, cost)\n    trace.can("),),
        "whether a hold is payable asks for the payment": (
            ("pool", "if pool.is_payable(mut search, mut trace, beside.plus(cost)) {",
             "if pool.allocate(mut search, mut trace, beside.plus(cost)) {"),),
        "a creature's mana does not count as payable": (
            ("pool", "            search.chosen.push(source)\n        }\n    }\n"
             "    pool.match_pips(", "        }\n    }\n    pool.match_pips("),),
        "a cost of nothing takes what was paid last": (
            ("pool", "        search.used.clear()\n        for _ in pool.mana { search.used.push(false) }\n", ""),),
        "the payment is made of no generic": (
            ("pool", "        if search.pays[each.place] == 0 && is_paying(", "        if false && is_paying("),
            ("pool", "if !search.used[each.place] {\n", "if !search.used[each.place] && { generic -= 1\n false } {\n")),
        "a choice that pays keeps the payment of the first try": (
            ("pool", "    for size in 0..=search.creatures.len() {",
             "    pool.take(mut search, cost)\n    for size in 0..=search.creatures.len() {"),
            ("pool", "                pool.take(mut search, cost)\n                return true",
             "                return true")),
        "a try that pays keeps the payment before it": (
            ("pool", "                pool.take(mut search, cost)\n                return true",
             "                return true"),),
    },
    "fetches-1": {
        "no edit": (),
        "a tutor brings what the library does not hold": (
            ("lines", "zones.hand.contains(fetch.tutor) && library.contains(fetch.member)",
             "zones.hand.contains(fetch.tutor)"),),
        "a tutor need not be in the hand": (
            ("lines", "zones.hand.contains(fetch.tutor) && library.contains(fetch.member)",
             "library.contains(fetch.member)"),),
        "a slot without a tutor is left out": (
            ("lines", "        if !lacking.close() { return }\n", "        let _ = lacking.close()\n"),),
        "a slot without a tutor ends the slots": (
            ("lines", "        if !lacking.close() { return }\n", "        if !lacking.close() { break }\n"),),
        "the fetches are those of the slot of that number": (
            ("lines", "line.slots[lacking.open[index]].fetches", "line.slots[index].fetches"),),
        "the last tutor of a slot first": (
            ("lines", "        for fetch in line.slots[lacking.open[index]].fetches {\n",
             "        let fetches: view Vec<Fetch> = line.slots[lacking.open[index]].fetches\n"
             "        for back in 1..=fetches.len() {\n            let fetch = fetches[fetches.len() - back]\n"),),
    },
    "zones-1": {
        "no edit": (),
        "the zones before the turn's attack": (
            ("game", "    game.attack(tables, turn)\n", ""),
            ("game", "game.hand, .None, turn, combo_open)\n",
             "game.hand, .None, turn, combo_open)\n    game.attack(tables, turn)\n")),
        "the zones without the spell being cast": (
            ("game", "game.hand, cast, game.pool.turn, combo_open", "game.hand, .None, game.pool.turn, combo_open"),),
        "the holds' zones as an assembly line reads them": (
            ("game", "game.hand, cast, game.pool.turn, combo_open", "game.hand, cast, game.pool.turn, false"),),
        "the turn's zones as an assembly line reads them": (
            ("game", "game.hand, .None, turn, combo_open", "game.hand, .None, turn, false"),),
        "the zones of the turn before": (
            ("game", "game.hand, .None, turn, combo_open", "game.hand, .None, turn - 1, combo_open"),),
        "a combo is asked for once it was ready": (
            ("game", "!tables.combo_lines.is_empty() && !game.combo_ready", "!tables.combo_lines.is_empty()"),),
        "the assembly lines before the combo": (
            ("game", """    if combo_open {
        game.price_combos(tables, zones)
        game.gates.add(game.costs)
    }
    for line in 0..tables.lines.len() {
        if game.assembled[line] != 0 { continue }
        game.price_assembly(tables, line, zones)
        game.gates.add(game.costs)
    }
""", """    for line in 0..tables.lines.len() {
        if game.assembled[line] != 0 { continue }
        game.price_assembly(tables, line, zones)
        game.gates.add(game.costs)
    }
    if combo_open {
        game.price_combos(tables, zones)
        game.gates.add(game.costs)
    }
"""),),
    },
    "library-1": {
        "no edit": (),
        "a card drawn is held on": (
            ("library", "else { return .None }\n    library.leaves(card)\n", "else { return .None }\n"),),
        "a card taken is held on": (("library", "is .Some(card) { library.leaves(card) }", "is .Some(card) {}"),),
        "a card that hatches is held on": (
            ("library", "            library.leaves(card)\n            break\n", "            break\n"),),
        "a card put under it is not held": (("library", "    library.held.insert(card)\n", ""),),
        "a card put under it is not counted": (
            ("library", "    library.copies.set(card, library.copies.at(card).to_owned() + 1)\n", ""),),
        "a card is gone with its first copy": (("library", "if left == 0 { library.held", "if true { library.held"),),
        "a card is never gone": (("library", "if left == 0 { library.held", "if false { library.held"),),
        "another library holds what the one before did": (("library", "    library.held = tables.deck\n", ""),),
        "another library counts on from the one before": (
            ("library", "    library.copies.become(tables.copies)\n", ""),),
        "a card put under it is not counted, and no count stops it": (
            ("library", "    library.copies.set(card, library.copies.at(card).to_owned() + 1)\n", ""), *NO_TRAP),
        "another library counts on from the one before, and no count stops it": (
            ("library", "    library.copies.become(tables.copies)\n", ""),
            ("library", "at(card).to_owned() + 1)\n", "at(card).to_owned().wrapping_add(1))\n"), *NO_TRAP),
        "the hand that is dealt is held": (("library", "    for card in out { library.leaves(card) }\n", ""),),
        "the cards passed over by a hatch are lost": (
            ("library", "    passed.append_copy(library.cards)\n    library.cards = move passed\n", ""),),
        "the cards passed over by a hatch are put back on top": (
            ("library", "    passed.append_copy(library.cards)\n    library.cards = move passed\n",
             "    for back in 1..=passed.len() { library.cards.push(passed[passed.len() - back]) }\n"),),
        "the topmost card passed over lies highest": (
            ("library", "    passed.append_copy(library.cards)\n",
             "    passed.reverse()\n    passed.append_copy(library.cards)\n"),),
        "the topmost card fills the place of one that is taken": (
            ("library", "    if library.cards.try_remove(place) is .Some(card) { library.leaves(card) }\n",
             "    let last = library.cards.len() - 1\n    library.cards.swap(place, last)\n"
             "    if library.cards.try_pop() is .Some(card) { library.leaves(card) }\n"),),
    },
    "sets-1": {
        "no edit": (),
        "a piece that is out need not be cast": (
            ("lines", "        if line.from_hand.meets(zones.out_as_spell) { continue }\n", ""),),
        "the pieces that are out are paid for too": (
            ("lines", "line.cards.among(zones.hand).without(zones.out_as_spell)", "line.cards.among(zones.hand)"),),
        "no piece in the hand is paid for": (
            ("lines", "        if to_cast.contains(piece.card) { cost = cost.plus(piece.cost) }\n", ""),),
        "a land is a piece that is there": (
            ("lines", "line.cards.without(zones.out_as_spell).without(zones.hand)",
             "line.cards.without(zones.out).without(zones.hand)"),),
        "the pieces in the hand are missing": (
            ("lines", "line.cards.without(zones.out_as_spell).without(zones.hand)",
             "line.cards.without(zones.out_as_spell)"),),
        "the missing are not counted": (("lines", "    trace.searches.zones += missing.len()\n", ""),),
        "the missing are counted after the library's": (
            ("lines", "    trace.searches.zones += missing.len()\n    let in_library = missing.among(library.held())\n",
             "    let in_library = missing.among(library.held())\n"
             "    trace.searches.zones += missing.without(in_library).len()\n"),),
        "a card in the library is in the graveyard too": (
            ("lines", "in_library.contains(piece.card) {\n            (goldfish.wire.Role.Tutor",
             "false {\n            (goldfish.wire.Role.Tutor"),
            ("lines", "missing.without(in_library).without(zones.out)", "missing.without(zones.out)")),
        "a land that is out is in the graveyard": (
            ("lines", "missing.without(in_library).without(zones.out)", "missing.without(in_library)"),),
        "the commander is in the graveyard": (("lines", "    gone.remove(tables.commander)\n", ""),),
        "a piece that nothing brings is left out": (
            ("lines", "        } else {\n            return false\n", "        } else {\n            continue\n"),),
        "a piece that no card in the hand brings is left out": (
            ("lines", "if !suppliers.meets(zones.hand) { return false }",
             "if !suppliers.meets(zones.hand) { continue }"),),
        "a tutor that is in the hand is passed over": (
            ("lines", "if !suppliers.meets(zones.hand) { return false }",
             "if suppliers.meets(zones.hand) { return false }"),),
        "a tutor returns cards, and the other way round": (
            ("lines", "(goldfish.wire.Role.Tutor, piece.tutors)",
             "(goldfish.wire.Role.Recursion, piece.recursions)"),),
        "a supply does what the other role does": (
            ("lines", "if supply.role == role && zones.hand", "if zones.hand"),),
        "a supply need not be in the hand": (
            ("lines", "if supply.role == role && zones.hand.contains(supply.card) {", "if supply.role == role {"),),
        "the last supply of a piece first": (
            ("lines", "        for supply in piece.supplies {\n",
             "        for back in 1..=piece.supplies.len() {\n"
             "            let supply = piece.supplies[piece.supplies.len() - back]\n"),),
        "the last missing piece first": (
            ("lines", "    for piece in line.pieces {\n        if !missing.contains(piece.card) { continue }\n",
             "    for back in 1..=line.pieces.len() {\n"
             "        let piece: view Piece = line.pieces[line.pieces.len() - back]\n"
             "        if !missing.contains(piece.card) { continue }\n"),),
        "the last open slot first": (
            ("lines", "line.slots[lacking.open[index]]", "line.slots[lacking.open[lacking.open.len() - 1 - index]]"),),
        "the last line of the turn's end first": (
            ("game", "    for index in 0..tables.lines.len() {\n        if game.assembled[index] != 0 { continue }\n",
             "    for back in 1..=tables.lines.len() {\n        let index = tables.lines.len() - back\n"
             "        if game.assembled[index] != 0 { continue }\n"),),
        "a slot is filled from the hand alone": (
            ("lines", "if !members.meets(zones.hand) && !members.meets(zones.out) {",
             "if !members.meets(zones.hand) {"),),
        "a slot is filled from the battlefield alone": (
            ("lines", "if !members.meets(zones.hand) && !members.meets(zones.out) {",
             "if !members.meets(zones.out) {"),),
        "a slot whose tutors are not in the hand is left out": (
            ("lines", "if !slot.tutors.meets(zones.hand) { return }",
             "if !slot.tutors.meets(zones.hand) { continue }"),),
        "the tutors are those of the slot of that number": (
            ("lines", "let slot = line.slots[lacking.open[index]]", "let slot = line.slots[index]"),),
        "a slot has its last tutor alone": (
            ("tables", "slots[place].tutors.insert(tutor)", "slots[place].tutors = goldfish.ids.CardSet.of(tutor)"),),
        "a piece has its last tutor alone": (
            ("tables", ".Tutor => tutors.insert(card)", ".Tutor => tutors = goldfish.ids.CardSet.of(card)"),),
        "a piece has its last returner alone": (
            ("tables", "recursions.insert(card)", "recursions = goldfish.ids.CardSet.of(card)"),),
        "every piece is to be cast from the hand": (
            ("tables", "if piece.cast_from_hand { from_hand.insert(card) }", "from_hand.insert(card)"),),
        "half of the cards are not met": (
            ("ids", "for word in 0..4 { common |= set.words[word]", "for word in 0..1 { common |= set.words[word]"),),
        "the others are taken out of the first half alone": (
            ("ids", "for word in 0..4 { left.words[word] &= ~", "for word in 0..1 { left.words[word] &= ~"),),
    },
}
RUNNER = """
import sys
from pathlib import Path
BASE = "experiments/blood-engine/"
sys.path[:0] = [BASE + "adapter", BASE + "bench", BASE + "tests", BASE + "bench/results/goldfish_step2_scripts"]
import pytest, goldfish_run, outcome, run
binary, label = Path(sys.argv[1]), sys.argv[2]
goldfish_run.STAGES[label] = goldfish_run.STAGES[label]._replace(binary=binary, sha1=run.sha1(binary.read_bytes()))
sys.exit(pytest.main(["-q", "-p", "no:cacheprovider", "--no-header", "-k",
                      f"{label} and not the_one_listed" + " and ".join(["", *sys.argv[3:]]),
                      *(BASE + f"tests/test_goldfish_{each}.py"
                        for each in ("figures_blood", "blood", "same_answers"))], plugins=[outcome]))
"""
ENV = {**os.environ, "BLOOD_CACHE_DIR": str(Path.home() / ".blood/cache"), "BLOOD_TOOLCHAIN_AUTO": "0",
       "BLOOD_PARITY_GAMES": "320", "BLOOD_RANDOM_DECKS": "2"}


def tested(binary: Path, label: str) -> str:
    done = subprocess.run(["uv", "run", "--with", "pytest", "python", "-B", "-c", RUNNER, str(binary), label,
                           *filter(None, [os.environ.get("ONLY")])],
                          env=ENV, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    said = outcome.masked(done.stdout)
    found, lines = outcome.verdict(said)
    if (found == "SURVIVES") != (done.returncode == 0):
        return f"INVALID, exit code {done.returncode}\n      {said[-600:]}"
    return "\n      ".join([found, said.splitlines()[-1], *lines[:1]])


def built(folder: Path, edits: tuple) -> Path:
    shutil.copytree(BASE / "goldfish", folder, ignore=shutil.ignore_patterns("build"))
    for file, text, new in edits:
        path = folder / f"{file}.blood"
        source = path.read_text()
        if source.count(text) != 1:
            sys.exit(f"{file}: {source.count(text)} times: {text}")
        path.write_text(source.replace(text, new))
    made = subprocess.run([BLOOD, "build", "--lto", "thin", "-o", "goldfish"], cwd=folder, env=ENV,
                          capture_output=True, text=True)
    if made.returncode:
        sys.exit(made.stdout + made.stderr)
    return folder / "goldfish"


def main():
    label, *titles = sys.argv[1:]
    with tempfile.TemporaryDirectory() as work:
        for number, (title, edits) in enumerate(EDITS[label].items()):
            if titles and title not in titles:
                continue
            print(f"{title}:", tested(built(Path(work) / str(number), edits), label), sep=" ", flush=True)


if __name__ == "__main__":
    main()
