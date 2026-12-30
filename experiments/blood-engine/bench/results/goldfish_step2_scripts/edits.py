"""edits.py OLD_RUN: the one-line edits of the Blood source that mutate.py builds: (file, text, in its place). First
those of OLD_RUN (mutations_goldfish_step1_run7.txt) whose text the source still has once, then these."""
import ast, re, sys
from pathlib import Path

NEW = [
    # Seven of step 1's that its file writes with the test they were put to.
    ("deals", "games[place].hand, mut left, mut hand", "games[place].hand, mut left, mut library"),
    ("ids", "if cards > MOST_CARDS {", "if cards >= MOST_CARDS {"),
    ("tables", "if number > MOST {", "if number >= MOST {"),
    ("tables", "if total > MOST {", "if total >= MOST {"),
    ("deals", "(dealer.game - 1, tables.decklist.len())", "(dealer.game, tables.decklist.len())"),
    ("record", "if sum > MOST {", "if sum >= MOST {"),
    ("deals", "dealer.rng.shuffle(mut library)", "let last = library[library.len() - 1]\n            library.truncate("
     "library.len() - 1)\n            dealer.rng.shuffle(mut library)\n            library.push(last)"),
    # In place of step 1's whose line has changed.
    ("game", "if game.pays_one() { game.assembled[index] = turn }", "game.assembled[index] = turn"),
    ("game", "    game.find_holds(tables, .None)\n    for index in 0..game.candidates.len() {",
     "    game.holds.clear()\n    for index in 0..game.candidates.len() {"),
    ("game", "let kept: Kept = if card.line_member { .Line } else { .Turn }", "let kept: Kept = .Turn"),
    ("game", "|| any && never_held && game.pay(tables, cost, .Nothing)", ""),
    ("game", "        if game.assembled[line] != 0 { continue }\n", ""),
    ("game", "    assert !game.loses_hold(tables, [])\n", ""),
    ("game", "    after.without(spent_by(tables, game.board, attacking))\n", ""),
    ("game", "    game.pool.without(spent_by(tables, game.board, game.attackers))\n", ""),
    ("game", "if !permanent.tapped && permanent.is_ready(turn)", "if permanent.is_ready(turn)"),
    ("pool", "if mana.source is .None || pool.is_from_a_used_source(mana) { return 0 }",
     "if mana.source is .None { return 0 }\n    if pool.is_from_a_used_source(mana) { return 1 }"),
    ("casts", "        if pool.mana.any({ mana => mana.source == .Some(permanent.id) }) { continue }\n", ""),
    # tables.blood
    ("tables", "            whole(maker.tokens)?\n", ""),
    ("tables", "            whole(lands)?\n", ""),
    ("tables", "if by_slot.len() != slots.len() {", "if false {"),
    ("tables", "mana += on_cast * tables.most_permanents()", "mana += on_cast"),
    ("tables", "        cards_at(numbers, engine.copied)?\n", ""),
    ("tables", "        cards_at(numbers, engine.creatures)?\n", ""),
    ("tables", "for place in engine.creatures { rows[place].copying.is_creature = true }", ""),
    # board.blood
    ("board", "others > lands.to_u64()", "others >= lands.to_u64()"),
    ("board", "                if permanent.kind is .Land { others += 1 }", "                others += 1"),
    ("board", "if tables.cards.at(permanent.card).copying.is_creature { creatures += 1 }",
     "if tables.cards.at(permanent.card).is_creature { creatures += 1 }"),
    # mana.blood
    ("mana", "[2, 5, 4, 3, 1, 0]", "[0, 1, 2, 3, 4, 5]"),
    ("mana", "{ .Less } else { .Greater } }", "{ .Greater } else { .Less } }"),
    ("mana", "    cost.generic <= other.generic\n", "    true\n"),
    ("mana", "        if cost.pips[symbol] > other.pips[symbol] { return false }",
     "        if cost.pips[symbol] >= other.pips[symbol] { return false }"),
    ("mana", "        if cost.pips[symbol] > other.pips[symbol] { return false }", ""),
    # game.blood
    ("game", "    game.tokens = 0\n", ""),
    ("game", "    game.combo_ready = false\n", ""),
    ("game", "    if !tables.combo_lines.is_empty() && !game.combo_ready {\n        game.price_combos(tables, .None)",
     "    if !tables.combo_lines.is_empty() {\n        game.price_combos(tables, .None)"),
    ("game", "        game.combo_ready = game.pays_one()", "        game.combo_ready = !game.costs.is_empty()"),
    ("game", "            for colours in tables.cards.at(permanent.card).on_cast { game.pool.add(colours) }\n", ""),
    ("game", "        for permanent in game.board.permanents {\n            for colours in "
     "tables.cards.at(permanent.card)"
     ".on_cast { game.pool.add(colours) }\n        }\n        // The commander sees the spell cast, so what it "
     "makes is "
     "not among what is there.\n        let copies = game.copies_of(tables, spell)\n",
     "        let copies = game.copies_of(tables, spell)\n        for permanent in game.board.permanents {\n       "
     "     "
     "for colours in tables.cards.at(permanent.card).on_cast {\n                if permanent.card != tables.commander "
     "{ game.pool.add(colours) }\n            }\n        }\n"),
    ("game", "        for _ in 0..=copies {", "        for _ in 0..copies + 0 {"),
    ("game", "            game.tokens += tables.cards.at(spell).copying.tokens.to_u64()\n", ""),
    ("game", "if !game.commander_out || spell == tables.commander ||", "if spell == tables.commander ||"),
    ("game", "if !game.commander_out || spell == tables.commander ||", "if !game.commander_out ||"),
    ("game", "tables.commander || !copying.is_spell { return 0 }", "tables.commander { return 0 }"),
    ("game", "std.num.max(game.board.creatures(tables) + game.tokens, 1) - 1",
     "game.board.creatures(tables) + game.tokens"),
    ("game", "std.num.max(game.board.creatures(tables) + game.tokens, 1) - 1",
     "std.num.max(game.board.creatures(tables), 1) - 1"),
    ("game", "        if card.copying.is_copied && !game.commander_out { continue }               // it waits for "
     "her\n", ""),
    ("game", "        .Line => game.line_holds,", "        .Line => game.holds,"),
    ("game", "        .Nothing => game.no_holds,", "        .Nothing => game.holds,"),
    ("game", "{ !game.line_holds.is_empty() }", "{ !game.holds.is_empty() }"),
    ("game", "        game.price_combos(tables, cast)\n        game.gates.add(game.costs)\n",
     "        game.price_combos(tables, cast)\n"),
    ("game", "        game.price_combos(tables, cast)", "        game.price_combos(tables, .None)"),
    ("game", "        game.price_assembly(tables, line, cast)", "        game.price_assembly(tables, line, .None)"),
    ("game", "        if !game.pays_one() { continue }\n", ""),
    ("game", "    game.keep_home(tables)\n", ""),
    ("game", "    if game.holds.is_empty() { return }\n    let all", "    let all"),
    ("game", "0 - permanent.combat.to_i64()", "permanent.combat.to_i64()"),
    ("game", ".then(a.1.cmp(b.1)) }       // stable", " }       // stable"),
    ("game", "order.sort_by { a, b => a.0", "order.sort_unstable_by { a, b => a.0"),
    ("game", "if game.loses_hold(tables, going) { let _ = going.try_pop() }",
     "if game.loses_hold(tables, going) {\n            let _ = going.try_pop()\n            break\n        }"),
    ("game", "    game.attackers.retain { id => going.contains(id) }\n", ""),
    ("game", "        if !kept { lost = true }", "        if !kept { return true }"),
    ("game", "if !card.vigilance && card.taps_for_mana { spent.push(id) }", "if card.taps_for_mana { spent.push(id) }"),
    ("game", "if !card.vigilance && card.taps_for_mana { spent.push(id) }", "if !card.vigilance { spent.push(id) }"),
    ("game", "        if game.can_cast(cost) { return true }\n    }\n    false",
     "        if game.can_cast(cost) { return true }\n        break\n    }\n    false"),
    # holds.blood
    ("holds", "if hold == 0 { 0 } else { holds.ends[hold - 1] }", "0"),
    ("holds", "    holds.costs.clear()\n", ""),
    ("holds", "if costs.is_empty() || costs[0].total != 0 { return false }", "if costs.is_empty() { return false }"),
    ("holds", "if costs.is_empty() || costs[0].total != 0 { return false }",
     "if !costs.any({ cost => cost.total == 0 }) { return false }"),
    ("holds", "if costs.is_empty() || costs[0].total != 0 { return false }",
     "if !costs.is_empty() && costs[0].total != 0 { return false }"),
    ("holds", "    for hold in 0..holds.len() {\n        let costs = holds.at(hold)",
     "    for hold in 0..holds.len() {\n"
     "        if hold > 0 { break }\n        let costs = holds.at(hold)"),
    # lines.blood
    ("lines", "        if leaving == .Some(card) {\n            leaving = .None\n        } else {\n            "
     "zones.hand.insert(card)\n        }", "        zones.hand.insert(card)"),
    ("lines", "            leaving = .None\n", ""),
    ("lines", "        if permanent.kind is .Land || !for_combo { continue }\n",
     "        if !for_combo { continue }\n"),
    ("lines", "permanent.entered < turn", "permanent.entered <= turn"),
    ("lines", "        } else {\n            zones.settled.remove(permanent.card)\n        }", "        }"),
    ("lines", "        zones.out.insert(spell)\n", ""),
    ("lines", "        zones.out_as_spell.insert(spell)\n", ""),
    ("lines", "        zones.settled.remove(spell)\n", ""),
    ("lines", "    lacking.ends.clear()\n", ""),
    ("lines", "added.sort_by { a, b => a.cost.total.cmp(b.cost.total) }",
     "added.sort_unstable_by { a, b => a.cost.total.cmp(b.cost.total) }"),
    ("lines", "a.cost.total.cmp(b.cost.total)", "b.cost.total.cmp(a.cost.total)"),
    ("lines", "    if from == lacking.ways.len() { return false }\n", ""),
    ("lines", "        if costs[place].is_within(cost) { return }", ""),
    ("lines", "            if cost.is_within(other) { continue }\n", ""),
    ("lines", "    let from = costs.len()\n    lacking.try_from", "    let from: u64 = 0\n    lacking.try_from"),
    ("lines", "            if used.contains(card) { continue }\n", ""),
    ("lines", "            now.insert(card)\n", ""),
    ("lines", "cost.plus(way.cost)", "cost"),
    ("lines", "            if piece.cast_from_hand { return .None }", ""),
    ("lines", "            fixed = fixed.plus(piece.cost)\n", ""),
    ("lines", "        if zones.settled.contains(piece) { continue }\n", ""),
    ("lines", "            if zones.out_as_spell.contains(card) { lacking.ways",
     "            if zones.hand.contains(card) { lacking.ways"),
    ("lines", "            if zones.hand.contains(instant.card) {", "            if true {"),
    ("lines", "        if zones.out_as_spell.contains(piece) || zones.hand.contains(piece) { continue }",
     "        if zones.out.contains(piece) || zones.hand.contains(piece) { continue }"),
    ("lines", "if zones.out.contains(piece) || piece == tables.commander", "if piece == tables.commander"),
    ("lines", "if zones.out.contains(piece) || piece == tables.commander", "if zones.out.contains(piece)"),
    ("lines", "                .Tutor => there == .Library,", "                .Tutor => true,"),
    ("lines", "                .Recursion => there == .Graveyard,", "                .Recursion => there != .Library,"),
    ("lines", "if reaches && zones.hand.contains(supply.card)", "if reaches"),
    ("lines", "zones.hand.contains(card) || zones.out.contains(card)", "zones.out.contains(card)"),
    ("lines", "zones.hand.contains(card) || zones.out.contains(card)", "zones.hand.contains(card)"),
    ("lines", "zones.hand.contains(fetch.tutor) && there", "there"),
    ("lines", "if zones.hand.contains(fetch.tutor) && there.contains(fetch.member)",
     "if zones.hand.contains(fetch.tutor)"),
    ("lines", "        if !lacking.close() { return }", "        if !lacking.close() { break }"),
    # pool.blood
    ("pool", "    pool.added += 1\n", ""),
    ("pool", "colours, taps: false, source: .None, order: 0", "colours, taps: true, source: .None, order: 0"),
    ("pool", "pool.keeps(mut search, mut trace, holds) || pool.find_keeping(mut search, mut trace, cost, holds)",
     "pool.keeps(mut search, mut trace, holds)"),
    ("pool", "    std.mem.swap(mut search.used, mut search.taken)\n    if found",
     "    search.taken = search.used.clone()\n"
     "    if false"),
    ("pool", "if !(card.vigilance && card.is_creature) { board.tap(id) }", "board.tap(id)"),
    ("pool", "beside.plus(cost)", "cost"),
    ("pool", "    for hold in 0..holds.len() {\n        if !pool.pays_any(mut search, mut trace, holds.at(hold), cost) "
     "{ return false }\n    }\n", ""),
    ("pool", "        if !pool.pays_pips(mut search, places, cost) { continue }\n", ""),
    ("pool", "        search.taken.clear()\n", ""),
    ("pool", "if mana.taps && !source.tapped_for_it { search.tapped.push(id) }",
     "if !source.tapped_for_it { search.tapped.push(id) }"),
    ("pool", "        source.used = true\n", ""),
    ("pool", "if mana.source is .None || pool", "if pool"),
    ("pool", "        if each == source { return true }",
     "        if each == source && source is .Some(_) { return true }"),
    # payments.blood
    ("payments", "    unused: u8\n    taps: u8", "    taps: u8\n    unused: u8"),
    ("payments", "    taps: u8\n    /// The kind's mana less that of its source.\n    fewer: u64",
     "    /// The kind's mana less that of its source.\n    fewer: u64\n    taps: u8"),
    ("payments", "unused: if pool.is_from_a_used_source(mana) { 0 } else { 1 }", "unused: 0"),
    ("payments", "taps: if mana.taps { 1 } else { 0 }", "taps: 0"),
    ("payments", "fewer: kind.len - same", "fewer: 0"),
    ("payments", "fewer: kind.len - same", "fewer: same"),
    ("payments", "    creatures: u64\n    combat: u64", "    combat: u64\n    creatures: u64"),
    ("payments", "    combat: u64\n    ranks: u64", "    ranks: u64\n    combat: u64"),
    ("payments", "    ranks: u64\n    colours: u64", "    colours: u64\n    ranks: u64"),
    ("payments", "    payments.preferred.sort()\n", ""),
    ("payments", "        payments.order.sort()\n", ""),
    ("payments", "    payments.kinds.sort_by {", "    payments.kinds.sort_unstable_by {"),
    ("payments", ".then(a.colours.len().cmp(b.colours.len()))", ""),
    ("payments", ".then(a.colours.cmp_by_letter(b.colours))", ""),
    ("payments", "        a.rank.cmp(b.rank).then(", "        b.rank.cmp(a.rank).then("),
    ("payments", " && kind.creature == other.creature", ""),
    ("payments", "kind.rank == other.rank && ", ""),
    ("payments", " && kind.colours == other.colours", ""),
    ("payments", "if other.source == mana.source && kind", "if kind"),
    ("payments", "        room -= kind.len\n", ""),
    ("payments", "payments.room[next] < left", "payments.room[next] <= left"),
    ("payments", "        if taken == 0 { break }", "        if taken <= 1 { break }"),
    ("payments", "        preference.ranks += rank.to_u64()\n", ""),
    ("payments", "        preference.colours += mana.colours.len()\n", ""),
    ("payments", "        if counted { continue }\n", ""),
    ("payments", "        preference.creatures += 1\n", ""),
    ("payments", "        preference.combat += rank.to_u64()\n", ""),
    # record.blood and trace.blood
    ("record", "        turn.combo_lethal,\n", "        turn.lethal_proxy,\n"),
    ("trace", 'if hold > 0 { trace.line.push_str(";") }', ""),
    ("trace", 'if costs.is_empty() { trace.line.push_str("!") }', ""),
    ("trace", '            if index > 0 { trace.line.push_str("/") }\n', ""),
    ("trace", '        trace.line.push_str("-")\n', '        trace.line.push_str("0")\n'),
    ("trace", "    trace.combo_checks = 0\n", ""),
    ("pool", "if pool.keeps(mut search, mut trace, holds) { break true }\n    } else {\n        false",
     "if pool.keeps(mut search, mut trace, holds) { break true }\n    } else {\n        true"),
    # What sorts equal keys in their order, turned round: a list of a few is left so by the unstable sort, too.
    ("lines", "added.sort_by {",
     "for at in 0..added.len() / 2 { added.swap(at, added.len() - 1 - at) }\n    added.sort_by {"),
    ("payments", "    payments.kinds.sort_by {", "    let many = payments.kinds.len()\n    for at in 0..many / 2 { "
     "payments.kinds.swap(at, many - 1 - at) }\n    payments.kinds.sort_by {"),
    ("game", "    order.sort_by {", "    for at in 0..order.len() / 2 { order.swap(at, order.len() - 1 - at) }\n"
     "    order.sort_by {"),
    # What the binary after "zada-2" does again, and the lists it has for it.
    ("game", "    if copying.is_copied { others } else { 0 }", "    others"),
    ("tables", "        for place in engine.spells { rows[place].copying.is_spell = true }\n", ""),
    ("tables", "        cards_at(numbers, engine.spells)?\n", ""),
    ("lines", "    lacking.missing.clear()\n", ""),
    ("lines", "    lacking.open.clear()\n", ""),
    ("lines", "    if library.contains(piece) { return .Library }\n", ""),
    ("lines", "        for supply in line.pieces[place].supplies {",
     "        for supply in line.pieces[index].supplies {"),
    ("lines", "line.slots[lacking.open[index]].fetches", "line.slots[index].fetches"),
    # Sums past what the adapter sends.
    ("mana", "Cost { generic: cost.generic + other.generic, pips, total: cost.total + other.total }",
     "Cost { generic: cost.generic.wrapping_add(other.generic), pips, total: cost.total.wrapping_add(other.total) }"),
    ("mana", "Cost { generic: cost.generic + other.generic, pips, total: cost.total + other.total }",
     "Cost { generic: std.num.min(cost.generic + other.generic, 2147483647), pips, total: cost.total + other.total }"),
]


def read(run: Path, source: Path) -> list[tuple[str, str, str]]:
    found = []
    for line in run.read_text().splitlines():
        if not (match := re.match(r"\d+ (?:fails|SURVIVES): (\w+)\.blood: (.*)$", line)):
            continue
        for arrow in re.finditer(" -> ", match[2]):
            try:
                pair = ast.literal_eval(match[2][:arrow.start()]), ast.literal_eval(match[2][arrow.end():])
                break
            except SyntaxError:
                continue
        if (source / f"{match[1]}.blood").read_text().count(pair[0]) == 1:
            found.append((match[1], *pair))
    return found


if __name__ == "__main__":
    source = Path("experiments/blood-engine/goldfish")
    old = read(Path(sys.argv[1]), source)
    print(len(old), "of step 1's,", len(NEW), "more")
    for file, text, _ in NEW:
        if (count := (source / f"{file}.blood").read_text().count(text)) != 1:
            print(file, count, repr(text))
