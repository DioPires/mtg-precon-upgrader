"""passes.py DECK GAMES: step 2's passes.py (goldfish_step2_scripts/, whose docstring says what is counted and how) for
the source as step 3 leaves it, in which the places that its counts are put to (PORT) have moved, and with a row for
each pass that broodfire-hatchery's engines bring. So here too: an inventory by counts of elements, what stands beside a
pass is by reading, and the totals are approximate. The script ends with 1 where a pass of 20 elements a game or more
has no row. From the repository root."""
import importlib.util, sys
from pathlib import Path
WHERE = Path("experiments/blood-engine/bench/results/goldfish_step2_scripts/passes.py")
spec = importlib.util.spec_from_file_location("step2_passes", WHERE)
spec.loader.exec_module(p := importlib.util.module_from_spec(spec))
before, ONE, OF_GAME, OTHER, EMPTY = p.before, p.ONE, p.OF_GAME, p.OTHER, p.EMPTY

TRIGGERS = "8820:69"            # what sees a creature enter: this deck has such a card
p.ROWS = [(kind, what.replace("first spells of a turn, creatures' entry triggers,", "first spells of a turn,"),
           " ".join(place for place in places.split() if place != TRIGGERS), port)
          for kind, what, places, port in p.ROWS]
p.ROWS[-1:-1] = [
    (OTHER, "the commander's colours and a land's as sets, for each land found or scored",
     "4704:30 4704:44 4708:20 4708:34", ""),
    (OTHER, "the library copied for a fetch land's search, twice for its score", "6784:42 6836:49", ""),
    (OTHER, "a pair of cards that give haste, as a set", "8733:19", ""),
    (OTHER, "the board's names for each hold of the abilities, beside whether the card is out (the port has one for "
     "both questions)", "9411:56 9424:52", "assault"),
    (OTHER, "the values of a combat's attackers: listed, doubled, summed, the largest of them",
     "2951:30 2960:38 2965:23 2968:16", "values"),
    (OTHER, "in a combat that is added, those who could attack in the first, looked for among those that did, and "
     "those who can now, asked whether they stay home", "10595:35 10596:40", "added"),
]
p.SAME |= {
    "Game.has_static_haste": "8730:48 8733:46", "Game.gives_haste": "8744:48", "Game.engine_state": "9372:52 9374:40",
    "Game.egg_multiplier": "8785:48", "Game.trigger_times": "8808:66", "Game.see_enter": TRIGGERS,
    "Game.hatch_in_combat": "9326:52 9339:54", "Game.hatch": "10480:56",
    # For a deck with combat modifiers the names out are read here, once a turn and once a combat.
    "Game.attack": "10519:56 10584:60", "CombatModifiers.added_by": "10620:69",
    "Pool.list_payments": "5174:59 5162:77"}
p.ROWS = [(kind, what, " ".join(place for place in places.split() if place not in ("10519:56", "10584:60")), port)
          for kind, what, places, port in p.ROWS]
OUT = "game.trace.refreshed += game.board.permanents.len()"
ZONES = [("lines", "    for_combo: bool,\n) ", "    for_combo: bool,\n    mut trace: Trace,\n) "),
         ("game", "game.pool.turn, true)", "game.pool.turn, true, mut game.trace)"),
         ("game", "game.pool.turn, false)", "game.pool.turn, false, mut game.trace)")]
SPENT = [
    ("combat", "    attackers: Vec<goldfish.ids.PermanentId>,\n) -> Vec<goldfish.ids.PermanentId> {\n    let spent",
     "    attackers: Vec<goldfish.ids.PermanentId>,\n    mut trace: Trace,\n) -> Vec<goldfish.ids.PermanentId> {\n"
     "    let spent"),
    ("combat", "spent_by(tables, game.board, attackers)", "spent_by(tables, game.board, attackers, mut game.trace)"),
    ("combat", "spent_by(tables, game.board, attacking)", "spent_by(tables, game.board, attacking, mut game.trace)")]
IS_LAND = "        let card = tables.cards.at(id)\n        if card.is_land {\n            lands += 1\n"
SCORED = "        let card = tables.cards.at(id)\n        if card.is_land {\n"
PORT = {
    "improvise": [
        ("casts", "        if pool.mana.any({ mana => mana.source == .Some(permanent.id) }) { continue }\n",
         "        let there = for mana in pool.mana {\n            trace.refreshed += 1\n"
         "            if mana.source == .Some(permanent.id) { break true }\n        } else {\n            false\n"
         "        }\n        if there { continue }\n")],
    "reduced": before(ONE, "casts", "    trace.searches.reductions += 1"),
    "names": ZONES + before("if for_combo { trace.refreshed += 1 }", "lines",
                            "        zones.out.insert(permanent.card)"),
    "hand": ZONES + before("if !for_combo { trace.refreshed += 1 }", "lines",
                           "        // The first copy of the spell leaves."),
    "record": [("game", "priv fn Game.end_turn(game: ", "priv fn Game.end_turn(mut game: ")] + before(
        OF_GAME, "game", "        match permanent.kind {"),
    "attackers": SPENT + [
        *before(ONE, "combat", "        let card = tables.cards.at(board.at(id).card)\n        if !card.vigilance"),
        *before(OF_GAME, "combat", "        if !permanent.tapped && permanent.is_ready(turn) {",
                "            if !tables.cards.at(game.board.at(id).card).vigilance", "        order.push((0 - ",
                "        going.push(each.2)"),
        *before("game.trace.refreshed += attackers.len()", "combat", "    order.sort_by {",
                "    attackers.retain {")],
    "assault": before(OUT, "hatch", "    if paid_combat(tables, game.board,",
                      "    let held = paid_combat(tables, game.board,"),
    "values": before(OF_GAME, "combat", "        let permanent = game.board.at(id)\n        let deals"),
    "added": before(OF_GAME, "combat", "        game.trace.searches.first_attackers += 1\n")
    + before("if permanent.is_ready(turn) { game.trace.refreshed += 1 }", "combat",
             "                if permanent.is_ready(turn) && !home"),
    "tapped": p.PORT["tapped"], "sources": p.PORT["sources"], "spend": p.PORT["spend"], "try": p.PORT["try"],
    "read": [each if "mana.push" not in each[1] else before(
        ONE, "pool", "            pool.mana.push(Mana {\n                colours,\n                taps: card")[0]
        for each in p.PORT["read"]],
    "pools": p.PORT["pools"][:2] + [
        ("combat", "    let after = game.pool.clone()\n",
         "    let after = game.pool.clone()\n    game.trace.refreshed += after.mana.len() + after.sources.len()\n")],
    "distinct": p.PORT["distinct"],
    "mulligan": before(OF_GAME, "game", IS_LAND + "        } else if", IS_LAND + "            let score"),
    "enters": before(ONE, "board", "                let card = tables.cards.at(permanent.card)\n"
                     "                if card.is_legendary",
                     "                if permanent.kind is .Land && types.meets("),
    "holds": p.PORT["holds"], "kept": p.PORT["kept"],
    "fixed": [("lines", "fixed_cost(line, zones)", "fixed_cost(line, zones, mut trace)"),
              ("lines", "fixed_cost(line: ComboLine, zones: Zones)",
               "fixed_cost(line: ComboLine, zones: Zones, mut trace: Trace)"),
              *before(ONE, "lines", "            fixed = fixed.plus(piece.cost)")],
    "ways": before(ONE, "lines", "        lacking.try_from(index + 1,"),
}
# A turn can end with a refusal now (`Board.leave_last`).
p.PORT = {name: [tuple(text.replace("play_turn(tables, turn)\n", "play_turn(tables, turn)?\n")
                       if isinstance(text, str) else text for text in edit) for edit in edits]
          for name, edits in PORT.items()}

if __name__ == "__main__":
    sys.exit(p.main(sys.argv[1], int(sys.argv[2])))
