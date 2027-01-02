"""passes.py DECK GAMES: how many elements each pass of Python's goldfish goes through in a game, and how many the port
goes through where it has a pass for the same: the difference is what it leaves out. Means of GAMES games off the
export's 16 seeds.

Python: counted at the iterable itself, what a ``for``, a comprehension or a call of set, list, tuple, frozenset,
sorted, sum, min, max or Counter takes from it, up to where it stops. The functions that a game can reach are compiled
again in memory with the counts in them (bench/goldfish_reach.py), and must play the exporter's games. A key test, a
list's copy or `index`, and what a library function does inside are no pass here. Blood: counted in the loop itself, a
list copied or sorted by its length, in a build of the source for each row in a new folder of its own, in which a
counter of the trace is put to that loop (PORT); it must play Python's games.

ROWS, SAME, OTHERWISE and SUMS are written by hand. Which loop of the port's stands beside a pass, and that none does,
is by reading; so this is an inventory by counts of elements, not a measurement of the work, and its totals are
approximate. Every pass of Python's of LEAST elements a game or more is in one of the four, or the script ends with 1; a
smaller one is looked at only where one of them has it."""
import ast, os, shutil, subprocess, sys, tempfile
from dataclasses import replace
from pathlib import Path
B = "experiments/blood-engine/"; sys.path[:0] = [B + "adapter", B + "bench"]
import goldfish_reach as reach, goldfish_reference as r, goldfish_run, goldfish_tables, goldfish_wire
TAKES, LEAST = {"set", "list", "tuple", "frozenset", "sorted", "sum", "min", "max", "Counter"}, 20

EMPTY, OTHER = "over a value that the encoder refuses unless it is empty", "kept, sorted or gone through in another way"
ASKS = "a question to the pool, no pass over a dictionary"
ROWS = [                    # why; what; Python's passes (a line alone: all of it); the port's (PORT), if it has any
    (EMPTY, "ten kinds of hybrid symbol counted in each cost that is compared", "7317:72", ""),
    (EMPTY, "the lands' grants, asked over the permanents for each land that is read", "6966:88", ""),
    (EMPTY, "board terms, Urza's grant, 'each land is', at each reading of the board", "7130:48 7245:41 7254:59", ""),
    (EMPTY, "'each land is', as a land that asks for a land type enters", "4614:64", ""),
    (EMPTY, "the names out, the reducers and the pool's sources, for improvise (for convoke the port has the last too)",
     "5622:40 5623:32 5629:34 9676:62", "improvise"),
    (EMPTY, "the mana looked through for activations of one colour, at each try of a payment", "5133:17", ""),
    (EMPTY, "the groups of the mana that a payment uses, and what of it was fixed", "5277:65", ""),
    (EMPTY, "the choices of one-shot sources and of activations, the choice of none alone", "5165:25 5166:30 5231:22",
     ""),
    (EMPTY, "a reducer's amount of each of six kinds, as a cost is reduced (the port: the generic one)", "5745:16",
     "reduced"),
    (EMPTY, "first spells of a turn, creatures' entry triggers, at each cast", "5705:45 5706:23 5714:23 8820:69", ""),
    (EMPTY, "mana that ends, landfall, one-shot mana, land fetches, haste, once or twice a turn",
     "9923:25 8247:58 8248:44 8932:21 9118:21 10519:56 10584:60", ""),
    (EMPTY, "one-shot mana again, for what of a pool lasts", "5072:47", ""),
    (EMPTY, "a combo line with a start piece looked for", "7530:46", ""),
    (EMPTY, "the pieces of a line in the graveyard counted, for one cast from there", "7595:62", ""),
    (EMPTY, "the pieces in the hand as a set of their own, for a tutor that is fed", "7591:42", ""),
    (EMPTY, "a line's pieces as a set, for a card that its ways would take", "7641:57 7643:40", ""),
    (EMPTY, "what fills each slot of an assembly line, for a card that its tutors would take",
     "7702:54 7703:44 7704:33 7708:68 7709:36 7712:100 7713:80", ""),
    (OTHER, "the list, made anew, that a loop goes through, beside the loop",
     "5524:30 5706:30 5714:30 8845:23 8932:26 9118:26 9923:30", ""),
    (OTHER, "the permanents by name, for each pricing of the combo lines", "7523:60 7526:61", "names"),
    (OTHER, "the hand as a set, for each pricing of an assembly line", "7686:66 7691:34", "hand"),
    (OTHER, "the turn's record", "7738:35 7739:34 7740:37 7741:56 7743:45", "record"),
    (OTHER, "the attackers of a turn", "2921:35 2932:39 2943:58 2945:19 10534:35 10559:37 10565:31 10566:59 10571 "
     "10572 10573 10576 10586:40 10600:29 10754:49", "attackers"),
    (OTHER, "the mana that a try of a payment may use, listed and sorted, and the rest of it for generic",
     "5210:56 5210:73 5246:33 5252:27 5253:64 5267:23 5270:55 5271:38 5276:24", "try"),
    (OTHER, "the pool's mana by its source, for each payment looked for", "5154:27 5157:28 5160:56", "sources"),
    (OTHER, "what a payment uses and what it leaves", "5125:50 5126:53 5195:23", "spend"),
    (OTHER, "the board read for mana: who makes some, which, how much of it is new",
     "7090:16 7200:19 7243:26 7249:26 7257:21 7293:16 7299:30 7301:59 7302:66", "read"),
    (OTHER, "a reference to each permanent that the pool has read", "7308:44", ""),
    (OTHER, "every permanent looked at to tap those that paid", "8845:18", "tapped"),
    (OTHER, "a pool's sources and taps, listed anew for each pool made (the port: for a pool on trial)",
     "5029:28 5030:26 5031:27", "pools"),
    (OTHER, "a cost's seven kinds as a tuple, to compare it", "7316:46", ""),
    (OTHER, "the hand without its repeats, listed and gone through", "3296:16 9974:24", "distinct"),
    (OTHER, "the hand listed anew for each land that may be played, the commander's colours as a set",
     "6833:24 6847:26 6848:25", ""),
    (OTHER, "a land's colours put together from its mana (the encoder: once)", "4660:17", ""),
    (OTHER, "the hand gone through for a mulligan, and for the card to the bottom",
     "6666:30 6669:22 6715:35 6717:38", "mulligan"),
    (OTHER, "the words of a spell's type line, for a reducer's filter (the encoder: once)", "3403:21", ""),
    (OTHER, "what a land that enters asks of the lands or permanents out", "4615:70 4641:52 4644:59 4646:88", "enters"),
    (OTHER, "the card that a way uses, as a set of one", "7581:44 7621:60 7694:43", ""),
    (OTHER, "the holds that a payment has to keep", "5109:32 5119:75", "holds"),
    (ASKS, "whether the pool still pays each cost of a hold, a cost of nothing among them", "5108:83 5119:55", "kept"),
]
# What the port makes too, one element for one, and where, by reading: not counted in it.
SAME = {
    "Pool.without": "5063:47", "Pool.allocate": "5172:20 5174:29 5176:26", "augment": "5257:25",
    "Pool.pay_each_pip": "5265:50", "reduction": "5522:43 5524:23", "Dealer.shuffled": "6743:23",
    "Game.play_land": "6811:35", "Pool.read_as_it_stands": "7276:91", "Lacking.try_from": "7349:22",
    "Zones.of": "7524:21 7686:48", "combo_costs": "7532:16", "fixed_cost": "7553:33",
    "ComboLine.add_haste": "7574:21 7578:35 7582:43", "ComboLine.add_supplies": "7594:105 7596:21 7598:28",
    "Lacking.close": "7632:35 7700:30", "assembly_costs": "7687:43 7688:87 7691:45 7693:17 7696:37",
    "Board.creatures": "8367:34", "Game.find_holds": "9450:25 9465:37", "Game.is_payable": "9681:57",
    "Board.untap_all": "9819:25", "Game.cast_one": "10136:29", "Game.play_turn": "10694:25",
}
# What the port does other work for, more of it or less: by reading, and that work not counted.
OTHERWISE = {
    "the pips of a cost listed: once a question; the port, at each try of a payment": "5253:26 5383:33 5383:56",
    "the permanents counted by name for the reducers: once; the port, the permanents once for each reducer": "5521:47",
    "the lands that are out; the port, every permanent": "4692:16 6830:16",
    "the library for a land, then those found; the port, once": "4697:15 4741:43",
}
# The sums of mana costs (combine_mana_costs), each cost and its eight parts, by the line that asks.
SUMS = "5439:16 5440:19"
SUMS_LEFT = {7619}              # added up by the encoder, once
SUMS_OTHERWISE = {7339, 7637}   # the port keeps a running sum


def before(count: str, file: str, *lines: str) -> list[tuple]:
    """The count put before each of these lines of a file, as far in as they are."""
    return [(file, line, line[:len(line) - len(line.lstrip())] + count + "\n" + line) for line in lines]


ONE, OF_GAME, OF_SEARCH = "trace.refreshed += 1", "game.trace.refreshed += 1", "search.asked += 1"
# A count of its own among the search's lists, for what has no trace; the trace takes it up after each turn.
SEARCH = [("pool", "pub struct Search {\n", "pub struct Search {\n    pub asked: u64\n"),
          ("pool", "        used: [],\n        best: [],", "        asked: 0,\n        used: [],\n        best: [],"),
          ("game", "        game.play_turn(tables, turn)\n", "        game.play_turn(tables, turn)\n"
           "        game.trace.refreshed += std.mem.take(mut game.search.asked)\n")]
ZONES = [("lines", "    for_combo: bool,\n) ", "    for_combo: bool,\n    mut trace: Trace,\n) "),
         ("game", "game.pool.turn, true)", "game.pool.turn, true, mut game.trace)"),
         ("game", "game.pool.turn, false)", "game.pool.turn, false, mut game.trace)")]
BOTTOM = ("game", "priv fn Game.card_to_bottom(game: ", "priv fn Game.card_to_bottom(mut game: ")
IS_LAND = "        let card = tables.cards.at(id)\n        if card.is_land {\n            lands += 1\n"
USABLE = ("        let rank = pool.rank(mana)\n"
          "        if rank >= ATTACKER && mana.source is .Some(source) && !search.chosen.contains(source) {")
LACKING = [
    ("lines", "    priv missing: Vec<(u64, Whereabouts)>",
     "    pub asked: u64\n    priv missing: Vec<(u64, Whereabouts)>"),
    ("lines", "Lacking { ways: [],", "Lacking { asked: 0, ways: [],"),
    ("lines", "Lacking.cheapest(lacking: ", "Lacking.cheapest(mut lacking: "),
    ("lines", "Lacking.try_from(\n    lacking: ", "Lacking.try_from(\n    mut lacking: "),
    ("lines", "fixed_cost(line, zones)", "fixed_cost(line, zones, mut lacking)"),
    ("lines", "fixed_cost(line: ComboLine, zones: Zones)", "fixed_cost(line: ComboLine, zones: Zones, mut lacking: "
     "Lacking)"),
    *((
        "game", call, call + "\n    game.trace.refreshed += std.mem.take(mut game.lacking.asked)") for call in (
        "combo_costs(tables, zones, game.library, mut game.lacking, mut game.costs)",
        "assembly_costs(tables.lines[line], zones, game.library, mut game.lacking, mut game.costs)"))]
PORT = {                    # file, text, new text, and how often the text is there, if not once
    "improvise": [
        ("casts", "    mut ways: Vec<TapWay>,\n", "    mut ways: Vec<TapWay>,\n    mut trace: Trace,\n"),
        ("casts", "{ tappers_out(tables, board, pool) }", "{ tappers_out(tables, board, pool, mut trace) }"),
        ("casts", "tappers_out(tables: Tables, board: Board, pool: Pool)",
         "tappers_out(tables: Tables, board: Board, pool: Pool, mut trace: Trace)"),
        ("casts", "        if pool.mana.any({ mana => mana.source == .Some(permanent.id) }) { continue }\n",
         "        let there = for mana in pool.mana {\n            trace.refreshed += 1\n"
         "            if mana.source == .Some(permanent.id) { break true }\n        } else {\n            false\n"
         "        }\n        if there { continue }\n"),
        ("game", "mut game.ways)", "mut game.ways, mut game.trace)", 2)],
    "reduced": [
        ("casts", "spell: goldfish.ids.CardId) -> Cost {\n", "spell: goldfish.ids.CardId, mut trace: Trace) -> Cost {\n"
         "    trace.refreshed += 1\n"),
        ("game", "cast_cost(tables, game.board, id)", "cast_cost(tables, game.board, id, mut game.trace)"),
        ("game", "cast_cost(tables, game.board, spell)", "cast_cost(tables, game.board, spell, mut game.trace)"),
        ("game", "cast_cost(tables, game.board, tables.commander)",
         "cast_cost(tables, game.board, tables.commander, mut game.trace)")],
    "names": ZONES + before("if for_combo { trace.refreshed += 1 }", "lines",
                            "        zones.out.insert(permanent.card)"),
    "hand": ZONES + before("if !for_combo { trace.refreshed += 1 }", "lines",
                           "        // The first copy of the spell leaves."),
    "record": [("game", "priv fn Game.end_turn(game: ", "priv fn Game.end_turn(mut game: ")] + before(
        OF_GAME, "game", "        match permanent.kind {", "        combat += game.board.at(id).combat.to_u64()"),
    "attackers": [
        ("game", "    attackers: Vec<goldfish.ids.PermanentId>,\n) ",
         "    attackers: Vec<goldfish.ids.PermanentId>,\n    mut trace: Trace,\n) "),
        ("game", "spent_by(tables, game.board, game.attackers)",
         "spent_by(tables, game.board, game.attackers, mut game.trace)"),
        ("game", "spent_by(tables, game.board, attacking)", "spent_by(tables, game.board, attacking, mut game.trace)"),
        *before(ONE, "game", "        let card = tables.cards.at(board.at(id).card)"),
        *before(OF_GAME, "game", "        if !permanent.tapped && permanent.is_ready(turn) {",
                "        let id = game.attackers[index]", "        order.push((0 - ", "        going.push(each.2)"),
        *before("game.trace.refreshed += game.attackers.len()", "game", "    let all = game.attackers.clone()",
                "    order.sort_by {", "    game.attackers.retain {")],
    "try": SEARCH + before(ONE, "pool", USABLE + " continue }", "        let pays = search.pays[place] != 0",
                           "            let place = search.usable[index].place") + [
        ("pool", "    search.line_up_pips(cost, makers)\n",
         "    search.line_up_pips(cost, makers)\n    trace.refreshed += search.usable.len()\n"),
        ("pool", "    for _ in pool.mana { search.pays.push(0) }\n",
         "    for _ in pool.mana { search.pays.push(0) }\n    search.asked += pool.mana.len()\n"),
        ("pool", "        for _ in pool.mana { search.seen.push(false) }\n",
         "        for _ in pool.mana { search.seen.push(false) }\n        search.asked += pool.mana.len()\n")],
    "sources": before(ONE, "pool", USABLE + "\n"),
    "spend": SEARCH + before(OF_SEARCH, "pool", "        if !search.taken[place] {"),
    "read": before(ONE, "pool", "        if mana.source is .Some(id) && !pool.sources.at(id).used {",
                   "        let before = source.unspent.to_u64()",
                   "            pool.mana.push(Mana { colours, taps: card.taps_for_mana,"),
    "tapped": before(ONE, "pool", "            let card = tables.cards.at(board.at(id).card)"),
    "pools": [
        ("ids", "pub fn PermanentTable.clear<", "pub fn PermanentTable.len<T: std.Copy>(table: PermanentTable<T>) "
         "-> u64 {\n    table.rows.len()\n}\n\npub fn PermanentTable.clear<"),
        ("pool", "    let left = pool.clone()\n",
         "    let left = pool.clone()\n    trace.refreshed += left.mana.len() + left.sources.len()\n"),
        ("game", "    let after = game.pool.clone()\n",
         "    let after = game.pool.clone()\n    game.trace.refreshed += after.mana.len() + after.sources.len()\n")],
    "distinct": before(OF_GAME, "game", "        if seen.contains(id) { continue }"),
    "mulligan": [BOTTOM, ("game", "priv fn Game.should_mulligan(game: ", "priv fn Game.should_mulligan(mut game: ")]
    + before(OF_GAME, "game", IS_LAND + "        } else if", IS_LAND + "            let score"),
    "enters": [
        BOTTOM,
        ("board", "tables: Tables, land: Card) -> bool {", "tables: Tables, land: Card, mut trace: Trace) -> bool {"),
        ("game", "enters_tapped(tables, card)", "enters_tapped(tables, card, mut game.trace)", 3),
        ("game", "enters_tapped(tables, tables.cards.at(land))", "enters_tapped(tables, tables.cards.at(land), "
         "mut game.trace)", 2),
        *before(ONE, "board", "                let card = tables.cards.at(permanent.card)\n"
                "                if card.is_legendary", "                if permanent.kind is .Land && types.meets(")],
    "holds": before(ONE, "pool", "        if !left.pays_any(", "        if !pool.pays_any("),
    "kept": before(ONE, "pool", "        if pool.allocate(mut search, mut trace, beside.plus(cost)) { return true }"),
    # The sums of two costs as a line is priced (`Cost.plus`): what its cards in the hand cost, and the ways taken.
    "fixed": LACKING + before("lacking.asked += 1", "lines", "            fixed = fixed.plus(piece.cost)"),
    "ways": LACKING + before("lacking.asked += 1", "lines", "        lacking.try_from(index + 1,"),
}


class Passes(reach.Counting):
    """A count of its elements in each iterable; the conditions are left alone."""

    def of(self, node, whole):
        text = " ".join(ast.get_source_segment(self.source, whole).split())
        self.sites.append({"function": self.function, "line": node.lineno, "column": node.col_offset, "text": text,
                           "outcomes": {"items": 0, "passes": 0}})
        call = ast.Call(ast.Name("saw_items", ast.Load()), [ast.Constant(len(self.sites) - 1), self.visit(node)], [])
        return ast.copy_location(call, node)

    def visit_For(self, node):
        whole = node.iter
        node.iter = self.of(node.iter, whole)
        node.body, node.orelse = ([self.visit(each) for each in block] for block in (node.body, node.orelse))
        return node

    def visit_comprehension(self, node):
        node.iter = self.of(node.iter, node.iter)
        node.ifs = [self.visit(test) for test in node.ifs]
        return node

    def visit_Call(self, node):
        name = node.func.id if isinstance(node.func, ast.Name) else ""
        if name in TAKES and len(node.args) == 1 and not isinstance(node.args[0], (ast.GeneratorExp, ast.Starred)):
            node.args = [self.of(node.args[0], node)]
            node.keywords = [self.visit(each) for each in node.keywords]
            return node
        return self.generic_visit(node)

    visit_BoolOp = visit_IfExp = visit_If = visit_While = ast.NodeTransformer.generic_visit


def counted_items(sites):
    def saw_items(site, items):
        seen = sites[site]["outcomes"]
        seen["passes"] += 1
        for item in items:
            seen["items"] += 1
            yield item
    return saw_items


def pythons(deck, chunks) -> tuple[list[dict], dict, list]:
    """Its passes, its costs added up by the line that asks, and its games."""
    sites = []
    expected = [r.play(deck, chunk, "digest") for chunk in chunks]
    counting, body = Passes(reach.SOURCE, sites), []
    for name, node in sorted(reach.functions_of_a_game().items(), key=lambda item: item[1].lineno):
        if not isinstance(vars(r.exporter).get(name), reach.enum.EnumType):
            counting.function = name
            body.append(counting.visit(node))
    code = compile(ast.fix_missing_locations(ast.Module(body, [])), "a counting copy of the exporter", "exec")
    added = {}
    with reach.patch.dict(vars(r.exporter), {"saw_items": counted_items(sites)}):
        exec(code, vars(r.exporter))
        combine = r.exporter.combine_mana_costs

        def counted(costs):
            seen = added.setdefault(sys._getframe(1).f_lineno, [0, 0])
            seen[0] += 1
            seen[1] += len(costs)
            return combine(costs)
        with reach.patch.object(r.exporter, "combine_mana_costs", counted):
            assert [r.play(deck, chunk, "digest") for chunk in chunks] == expected
    return sites, added, expected


def ports(name: str, tables, played: list) -> float:
    """How many elements a game the port goes through in the loops of PORT[name]."""
    with tempfile.TemporaryDirectory() as work:
        folder = Path(work) / "goldfish"
        shutil.copytree(B + "goldfish", folder, ignore=shutil.ignore_patterns("build"))
        for file, old, new, *times in [("pool", "    trace.refreshed += 1\n", ""), *PORT[name]]:
            path = folder / f"{file}.blood"
            text = path.read_text()
            assert text.count(old) == (times or [1])[0], (name, file, old, text.count(old))
            path.write_text(text.replace(old, new))
        env = {**os.environ, "BLOOD_CACHE_DIR": str(Path.home() / ".blood/cache"), "BLOOD_TOOLCHAIN_AUTO": "0"}
        done = subprocess.run([str(Path.home() / ".blood/bin/blood"), "build", "--lto", "thin", "-o", "variant"],
                              cwd=folder, env=env, capture_output=True, text=True)
        assert not done.returncode, (name, done.stdout + done.stderr)
        request = goldfish_wire.request_of(tables, [orders for _, orders in played], "digest")
        games = [game for chunk in goldfish_run.played(folder / "variant", request).answer.chunks for game in chunk]
    for ours, theirs in zip(games, (game for chunk, _ in played for game in chunk), strict=True):
        # Python's record, trace and counters, but for the counter that is lent.
        assert replace(ours, work=replace(ours.work, refresh_pool=theirs.work.refresh_pool)) == theirs, name
    return sum(game.work.refresh_pool for game in games) / len(games)


def main(deck_id: str, games: int) -> bool:
    """Prints it all. Whether a pass is in none of the four."""
    deck, chunks = r.load(deck_id), r.export_chunks(games)
    sites, added, played = pythons(deck, chunks)
    tables = goldfish_tables.tables_of(deck.decklist, deck.context, deck.threshold)
    by_place, by_line = {}, {}
    for site in sites:
        place, items = f"{site['line']}:{site['column']}", site["outcomes"]["items"] / games
        by_place[place] = items
        by_line[str(site["line"])] = by_line.get(str(site["line"]), 0) + items
    given = [place for row in ROWS for place in row[2].split()] + " ".join(
        [*SAME.values(), *OTHERWISE.values(), SUMS]).split()
    assert len(given) == len(set(given))
    print("Elements a game: Python, the port, what the port leaves out")
    group, left, gone = "", {}, []
    for kind, name, places, port in ROWS:
        if kind != group:
            print(f"  {kind}")
            group = kind
        items = [by_line[place] if ":" not in place else by_place.get(place, 0) for place in places.split()]
        gone.append(sum(items))
        ours = ports(port, tables, played) if port else 0
        left.setdefault(kind, []).append(max(sum(items) - ours, 0))
        print(f"  {sum(items):10.2f} {ours:10.2f} {left[kind][-1]:10.2f}  {name}: " + ", ".join(
            f"{place} {each:.1f}" for place, each in zip(places.split(), items)), flush=True)
    for kind, each in left.items():
        print(f"  {sum(each):32.1f}  {kind}")
    print(f"  {sum(left[EMPTY] + left[OTHER]):32.1f}  the passes together, of {sum(by_place.values()):.1f} that Python "
          "goes through")
    def of(places: str) -> float:
        return sum(by_place.get(place, 0) for place in places.split())

    def of_sums(asks) -> float:
        return sum(9 * costs / games for line, (_, costs) in added.items() if asks(line))
    others = {name: of(places) for name, places in OTHERWISE.items()}
    others["the sums of costs of which the port keeps a running one"] = of_sums(SUMS_OTHERWISE.__contains__)
    same = of(" ".join(SAME.values())) + of_sums(lambda line: line not in SUMS_LEFT | SUMS_OTHERWISE)
    encoder = of_sums(SUMS_LEFT.__contains__)
    print(f"  {encoder:32.1f}  and left out beside them: the sums of costs that the encoder makes once")
    print("Not left out, by reading")
    print(f"  {same:32.1f}  the port does the same (SAME)")
    print(f"  {sum(others.values()):32.1f}  the port does other work in its place (OTHERWISE), not counted:")
    for name, each in others.items():
        print(f"  {each:32.1f}    {name}")
    small = sum(by_place.values()) - same - sum(others.values()) - encoder - sum(gone)
    print(f"  {small:32.1f}  in passes of fewer than {LEAST} elements, not looked at")
    print("Costs added up (combine_mana_costs), a game: the line that asks, calls, costs, their 8 parts each")
    for line, (calls, costs) in sorted(added.items()):
        print(f"  {line:6} {calls / games:9.2f} {costs / games:9.2f} {8 * costs / games:10.1f}")
    print(f"  the port, sums of two costs: {ports('fixed', tables, played):.2f} of a line's cards in the hand, "
          f"{ports('ways', tables, played):.2f} of the ways taken so far and the next")
    print("Every pass: line:column, passes a game, elements a game, elements a pass, function, what is gone through")
    unread = []
    for site in sites:
        items, passes = (site["outcomes"][key] / games for key in ("items", "passes"))
        place = f"{site['line']}:{site['column']}"
        if passes:
            print(f"{place} {passes:10.2f} {items:11.2f} {items / passes:8.2f}  "
                  f"{site['function']}: {site['text'][:110]}")
        if items >= LEAST and place not in given and str(site["line"]) not in given:
            unread.append(place)
    print(f"passes of {LEAST} elements a game or more in none of the four: {unread or 'none'}")
    return bool(unread)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], int(sys.argv[2])))
