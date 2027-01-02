"""edits.py: the edits of what step 3 wrote in the Blood source, which mutate.py builds: (file, text, in its
place). By itself, it says how many there are and which has no one place in the source. From the repository root."""
from pathlib import Path

SOURCE = Path("experiments/blood-engine/goldfish")
HOLD = "    game.find_holds(tables, .None, held)\n"
NEW = [
    # hatch.blood: what is carried from turn to turn.
    ("hatch", "    eggs.small = 0\n", ""),
    ("hatch", "    eggs.tough = 0\n", ""),
    ("hatch", "    eggs.layers.clear()\n", ""),
    ("hatch", "    eggs.untapper_attached = false\n", ""),
    # The engine's state.
    ("hatch", "if game.commander_out && commander is .Some(she) && !she.tapped {", "if commander is .Some(she) && "
     "!she.tapped {"),
    ("hatch", "commander is .Some(she) && !she.tapped {", "commander is .Some(she) {"),
    ("hatch", "game.eggs.commander_since < game.pool.turn || she",
     "game.eggs.commander_since <= game.pool.turn || she"),
    ("hatch", " || she.is_ready(game.pool.turn)\n", "\n"),
    ("hatch", "\n            || game.has_static_haste(tables)", ""),
    ("hatch", "game.eggs.commander_since < game.pool.turn || she.is_ready(game.pool.turn)\n            || "
     "game.has_static_haste(tables)", "game.has_static_haste(tables)"),
    ("hatch", "instant_outlet || engine.limited_outlets.meets(out)\n    EngineState",
     "instant_outlet\n    EngineState"),
    ("hatch", "online: ready && outlet", "online: ready"),
    ("hatch", "online: ready && outlet", "online: ready && instant_outlet"),
    # Haste.
    ("hatch", "out.contains(pair.0) && out.contains(pair.1)", "out.contains(pair.0) || out.contains(pair.1)"),
    ("hatch", "game.has_static_haste(tables) || sources", "sources"),
    ("hatch", "game.has_static_haste(tables) || sources.entering.meets(game.board.cards())",
     "sources.entering.meets(game.board.cards()) || game.has_static_haste(tables)"),
    ("hatch", "game.has_static_haste(tables) || sources.entering.meets(game.board.cards())",
     "game.has_static_haste(tables)"),
    ("hatch", "if sources.printed.contains(card) || game.gives_haste(tables) {", "if game.gives_haste(tables) {"),
    ("hatch", "if sources.printed.contains(card) || game.gives_haste(tables) {", "if sources.printed.contains(card) {"),
    ("hatch", "if sources.printed.contains(card) || game.gives_haste(tables) {",
     "if game.gives_haste(tables) || sources.printed.contains(card) {"),
    # What enters.
    ("hatch", "        if maker.0 != card { continue }\n", ""),
    ("hatch", "game.eggs.small += maker.1.to_u64() * times.to_u64()", "game.eggs.small += times.to_u64()"),
    ("hatch", "game.eggs.small += maker.1.to_u64() * times.to_u64()", "game.eggs.small += maker.1.to_u64()"),
    ("hatch", "times.to_u64() * game.egg_multiplier(engine)", "times.to_u64()"),
    ("hatch", "times.to_u64() * game.egg_multiplier(engine)", "times.to_u64() * game.egg_multiplier(engine) * 0 + 1"),
    ("hatch", "        game.eggs.small += maker.1", "        game.eggs.tough += maker.1"),
    ("hatch", " && !game.eggs.layers.any({ layer => layer.0 == card })", ""),
    ("hatch", "if engine.landfall_eggs.contains(card) && ", "if "),
    ("hatch", "    game.eggs.commander_since = game.pool.turn\n", ""),
    ("hatch", "game.board.looks_for(engine.untapper, mut game.trace.searches.untappers)",
     "game.board.looks_for(engine.untapper, mut game.trace.searches.untappers) || true"),
    ("hatch", "if turn > since && game", "if turn >= since && game"),
    ("hatch", "if turn > since && game.board.looks_for(goldfish.ids.CardSet.of(maker), mut "
     "game.trace.searches.egg_layers) {", "if turn > since {"),
    ("hatch", "            game.eggs.tough += game.egg_multiplier",
     "            game.eggs.small += game.egg_multiplier"),
    ("hatch", "game.eggs.tough += game.egg_multiplier(engine)", "game.eggs.tough += 1"),
    # What is held for the abilities.
    ("hatch", "if tables.hatch_engine is .Some(engine) && game.engine_state(tables, engine).online {",
     "if tables.hatch_engine is .Some(engine) {"),
    ("hatch", "if held is .Some(egg) { egg.plus(cost) } else { cost }", "cost"),
    ("hatch", " || board.ready(turn) == 0 { return", " { return"),
    ("hatch", "!modifiers.paid_combat.meets(board.cards()) || board.ready", "board.ready"),
    ("hatch", "    if held is .Some(cost) && !game.can_cast(cost) { held = .None }\n    game.find", "    game.find"),
    ("hatch", HOLD, "    game.find_holds(tables, .None, .None)\n"),
    # The Eggs of a turn.
    ("hatch", "    game.eggs.hatches_left = engine.most_hatches\n",
     "    game.eggs.hatches_left += engine.most_hatches\n"),
    ("hatch", "if game.gives_haste(tables) { .Some(turn) } else { .None }", ".Some(turn)"),
    ("hatch", "if game.gives_haste(tables) { .Some(turn) } else { .None }", ".None"),
    ("hatch", "    game.refresh(tables)\n    let state", "    let state"),
    ("hatch", "let untaps = game.eggs.untapper_attached && engine", "let untaps = engine"),
    ("hatch", "game.eggs.untapper_attached && engine.untapper.meets(state.out)", "game.eggs.untapper_attached"),
    ("hatch", "untaps && engine.untapper_requires.meets(state.out)", "untaps"),
    ("hatch", "untaps && engine.untapper_requires.meets(state.out)",
     "engine.untapper_requires.meets(state.out)"),
    ("hatch", "if game.commander_out && state.outlet && game", "if state.outlet && game"),
    ("hatch", "state.outlet && game.eggs.small + game.eggs.tough > 0 {", "state.outlet {"),
    ("hatch", "let each = engine.hatches_for_each(state.out, mut game.trace.searches.extra_main)",
     "let each: u64 = 1"),
    ("hatch", "deaths.main * each, ready_from, .None", "deaths.main * each, .None, .None"),
    ("hatch", "deaths.in_combat * each, ready_from, .Some(0)", "deaths.in_combat * each, ready_from, .None"),
    ("hatch", "        game.run_hatches(tables, engine, deaths.in_combat * each, ready_from, .Some(0))\n", ""),
    ("hatch", "if untaps && deaths.main + deaths.in_combat > 0 && state", "if untaps && state"),
    ("hatch", "deaths.main + deaths.in_combat > 0 && state", "deaths.main > 0 && state"),
    ("hatch", "    game.hatch_by_attack(tables, engine, state.out, 0)\n", ""),
    ("hatch", "    game.hatch_by_attack(tables, engine, state.out, 0)\n",
     "    game.hatch_by_attack(tables, engine, game.board.cards(), 0)\n"),
    ("hatch", "if state.online && engine.untap_step", "if engine.untap_step"),
    ("hatch", "\n        && (engine.instant_outlets.meets(out) || engine.limited_outlets.meets(out)) {", " {"),
    ("hatch", "let eggs = activations * game.egg_multiplier(engine)", "let eggs = activations"),
    ("hatch", "{ eggs } else { std.num.min(eggs, activations) }", "{ eggs } else { eggs }"),
    ("hatch", "        game.eggs.small += eggs - deaths\n", ""),
    ("hatch", "deaths * each, .None, .None)", "deaths, .None, .None)"),
    ("hatch", "deaths * each, .None, .None)", "deaths * each, .Some(turn), .None)"),
    # Her own Eggs.
    ("hatch", "    let multiplier = game.egg_multiplier(engine)\n", "    let multiplier: u64 = 1\n"),
    ("hatch", "{ engine.most_activations } else { std.num.min(1, engine.most_activations) }",
     "{ engine.most_activations } else { 1 }"),
    ("hatch", "{ engine.most_activations } else { std.num.min(1, engine.most_activations) }",
     "{ std.num.min(1, engine.most_activations) } else { std.num.min(1, engine.most_activations) }"),
    ("hatch", "        if activation == 0 {\n", "        if true {\n"),
    ("hatch", "            game.hold_for_engine(tables)\n            if !game.pay_with",
     "            if !game.pay_with"),
    ("hatch", "        game.eggs.small += multiplier\n", "        game.eggs.tough += multiplier\n"),
    # What dies.
    ("hatch", "        while game.eggs.small > clamped {\n            game.hold_for_engine(tables)\n",
     "        while game.eggs.small > clamped {\n"),
    ("hatch", "while game.eggs.small > clamped {", "while game.eggs.small + game.eggs.tough > clamped {"),
    ("hatch", "            game.refresh(tables)\n            clamped += 1\n", "            clamped += 1\n"),
    ("hatch", "            for _ in 0..engine.sorcery_outlet_draws { game.draw() }\n", ""),
    ("hatch", "    game.eggs.small -= clamped\n", ""),
    ("hatch", "    if !state.instant_outlet {\n", "    if true {\n"),
    ("hatch", "&& free > 0 && game.taps", "&& game.taps"),
    ("hatch", "if engine.combat_outlets.meets(state.out) { 1 } else { 0 }", "0"),
    ("hatch", "in_combat = free - std.num.min(free, limited)", "in_combat = 0"),
    ("hatch", "in_combat = free - std.num.min(free, limited)", "in_combat = std.num.min(free, at_combat)"),
    ("hatch", "    let tough = std.num.min(free, game.eggs.tough)\n",
     "    let tough = free - std.num.min(free, game.eggs.small)\n"),
    ("hatch", "&& !permanent.tapped { return .Some", "{ return .Some"),
    ("hatch", "    for permanent in game.board.permanents {\n        if engine.limited_outlets.contains("
     "permanent.card) && !permanent.tapped { return .Some(permanent.id) }\n    }\n    .None\n",
     "    let last: Option<goldfish.ids.PermanentId> = .None\n    for permanent in game.board.permanents {\n        if "
     "engine.limited_outlets.contains(permanent.card) && !permanent.tapped { last = .Some(permanent.id) }\n    }\n"
     "    last\n"),
    ("hatch", "    game.hold_for_engine(tables)\n    game.pay_with_tap(tables, Cost",
     "    game.pay_with_tap(tables, Cost"),
    # Hatching.
    ("hatch", "        game.eggs.hatches_left -= 1\n        let .Some(card) = hatched else { return }\n",
     "        let .Some(card) = hatched else { return }\n        game.eggs.hatches_left -= 1\n"),
    ("hatch", "let .Some(card) = hatched else { return }", "let .Some(card) = hatched else { continue }"),
    ("hatch", "        game.on_entered(tables, card)\n        if combat", "        if combat"),
    ("hatch", "        if combat is .Some(phase) { game.board.mark_combat(card, phase, mut game.trace) }\n", ""),
    ("hatch", "        passed.push(card)\n", ""),
    ("hatch", "    passed.append_copy(game.library)\n    game.library = move passed\n",
     "    game.library.append_copy(passed)\n"),
    ("hatch", "    game.resolve(tables, card)\n    if ready_from is .Some(turn) { game.board.make_ready(card, turn, "
     "mut game.trace) }\n",
     "    if ready_from is .Some(turn) { game.board.make_ready(card, turn, mut game.trace) }\n    "
     "game.resolve(tables, card)\n"),
    ("hatch", "    if ready_from is .Some(turn) { game.board.make_ready(card, turn, mut game.trace) }\n", ""),
    ("hatch", "        if !out.contains(card) { continue }\n", ""),
    ("hatch", "        if attacker.attacks_from > turn { continue }\n", ""),
    ("hatch", "if engine.legendary_doubler.meets(out) { 2 } else { 1 }", "1"),
    ("hatch", "game.run_hatches(tables, engine, times, .Some(turn), .Some(combat))",
     "game.run_hatches(tables, engine, times, .Some(turn), .None)"),
    ("hatch", "game.run_hatches(tables, engine, times, .Some(turn), .Some(combat))",
     "game.run_hatches(tables, engine, times, .None, .Some(combat))"),
    # In a combat.
    ("hatch", "if engine.combat_outlets.meets(out) && game", "if game"),
    ("hatch", "game.commander_out && outlet && game.eggs.small", "game.commander_out && game.eggs.small"),
    ("hatch", "game.commander_out && outlet && game.eggs.small", "outlet && game.eggs.small"),
    ("hatch", "if game.eggs.tough > 0 { game.eggs.tough -= 1 } else { game.eggs.small -= 1 }",
     "if game.eggs.small > 0 { game.eggs.small -= 1 } else { game.eggs.tough -= 1 }"),
    ("hatch", "game.run_hatches(tables, engine, each, .Some(game.pool.turn), .Some(combat))",
     "game.run_hatches(tables, engine, 1, .Some(game.pool.turn), .Some(combat))"),
    ("hatch", "    game.hatch_by_attack(tables, engine, out, combat)\n", ""),
    # combat.blood
    ("combat", "modifiers.sells_combat(game.board.cards()) {", "game.pool.turn == 0 {"),
    ("combat", "    game.find_holds(tables, .None, paid)\n", "    game.find_holds(tables, .None, .None)\n"),
    ("combat", "if !permanent.tapped && permanent.is_ready(turn) {", "if permanent.is_ready(turn) {"),
    ("combat", "    game.combat = 0\n", ""),
    ("combat", "            game.hatch_in_combat(tables, combat)\n", ""),
    ("combat", "if permanent.is_ready(turn) && !home.contains(permanent.id) {", "if permanent.is_ready(turn) {"),
    ("combat", "if game.pool.mana.any({ mana => mana.source == .Some(id) }) { home.push(id) }", "home.push(id)"),
    ("combat", "if !tables.cards.at(game.board.at(id).card).vigilance { game", "{ game"),
    ("combat", "            if !spent.contains(id) { spent.push(id) }\n", "            spent.push(id)\n"),
    ("combat", "        game.pool.without(spent)\n        game.refresh(tables)\n",
     "        game.pool.without(spent)\n"),
    ("combat", "        game.pool.without(spent)\n", ""),
    ("combat", "if combat == 0 { more = ", "if combat == 0 || more == 0 { more = "),
    ("combat", "if combat + 1 >= modifiers", "if combat + 1 > modifiers"),
    ("combat", "            more -= 1\n", ""),
    ("combat", "            if !modifiers.sells_combat(out) { break }\n", ""),
    ("combat", "if !modifiers.sells_combat(out) { break }", "if !modifiers.sells_combat(game.board.cards()) { break }"),
    ("combat", "            game.find_holds(tables, .None, .None)\n", ""),
    ("combat", "if !game.pay(tables, modifiers.paid_combat_cost, .Turn)", "if !game.pay(tables, "
     "modifiers.paid_combat_cost, .Nothing)"),
    ("combat", "{ break }\n            game.refresh(tables)\n", "{ break }\n"),
    ("combat", ".power >= modifiers.gate_power", ".power > modifiers.gate_power"),
    ("combat", "if modifiers.legendary_doubler.meets(out) { 2 } else { 1 }",
     "if modifiers.legendary_doubler.common(modifiers.legendary_doubler) > 0 { 2 } else { 1 }"),
    ("combat", "    if modifiers.extra_combats.meets(attacking) { added += each }\n", ""),
    ("combat", "extra_combats.meets(attacking) {", "extra_combats.meets(out) {"),
    ("combat", "gated_combats.meets(attacking) && modifiers.has_power(tables, board, attackers, mut trace) {",
     "gated_combats.meets(attacking) {"),
    ("combat", "gated_combats.meets(attacking) &&", "gated_combats.meets(out) &&"),
    ("combat", "if doubled && permanent.combats_missed <= combat {", "if doubled {"),
    ("combat", "if doubled && permanent.combats_missed <= combat {",
     "if doubled && permanent.combats_missed < combat {"),
    ("combat", "deals *= 1u64 << (combat + 1 - permanent.combats_missed).to_u64()", "deals *= 2"),
    ("combat", " && !modifiers.largest_doublers.contains(permanent.card)\n", "\n"),
    ("combat", "\n            && permanent.combats_missed <= combat {\n            largest", " {\n            largest"),
    ("combat", "largest = std.num.max(largest, deals)", "largest = std.num.max(largest, permanent.combat.to_u64())"),
    ("combat", "largest = std.num.max(largest, deals)", "largest += deals"),
    ("combat", "    damage += largest\n    if modifiers.double_strikes.meets(out) { damage *= 2 }\n",
     "    if modifiers.double_strikes.meets(out) { damage *= 2 }\n    damage += largest\n"),
    ("combat", "    if !any_kept || !game", "    if !game"),
    ("combat", "        return\n    }\n    let kept_now", "    }\n    let kept_now"),
    ("combat", "{ let _ = going.try_pop() }", "{ }"),
    ("combat", "if kept_now[hold] && !kept[hold] {", "if !kept[hold] {"),
    ("combat", "(0 - permanent.combat.to_i64(), ", "(permanent.combat.to_i64(), "),
    ("combat", "        if first.any({ each => candidate.is_as(game.board.at(each)) }) { continue }\n", ""),
    ("combat", "candidate.is_as(game.board.at(each))", "candidate.card == game.board.at(each).card"),
    # board.blood
    ("board", "    board.permanents[place].combat += counters\n", ""),
    ("board", "    if permanent.combat == 0 { return }\n", ""),
    ("board", "std.num.min(permanent.attacks_from, turn)", "turn"),
    ("board", "combats_missed = phase + 1", "combats_missed = phase"),
    ("board", "        place -= 1\n        if board.permanents[place].card == card { return .Some(place) }",
     "        place -= 1\n        if board.permanents[board.permanents.len() - 1 - place].card == card { "
     "return .Some(board.permanents.len() - 1 - place) }"),
    ("board", "        if permanent.is_ready(turn) { ready += 1 }", "        if permanent.is_ready(turn) && "
     "!permanent.tapped { ready += 1 }"),
    ("board", "at_once: 0, new_colours: 0, our_colours: 0, colours: 0, land",
     "at_once: 1, new_colours: 0, our_colours: "
     "0, colours: 0, land"),
    ("board", "LandScore { land, ..score }", "score"),
    ("board", "    if !card.is_creature { return false }\n    let", "    let"),
    ("board", ">= devotion.least.to_u64()", "> devotion.least.to_u64()"),
    ("board", "        if permanent.kind is .Land { continue }\n        for symbol", "        for symbol"),
    ("board", "            if symbol.meets(colours) { devotion += 1 }", "            devotion += 1"),
    ("board", "if board.is_creature(tables, card, mut trace) { greatest = ", "if card.is_creature { greatest = "),
    # mana.blood and pool.blood
    ("mana", "[1, 2, 4, 8, 16, 32, 24]", "[1, 2, 4, 8, 16, 32, 8]"),
    ("mana", "[1, 2, 4, 8, 16, 32, 24]", "[1, 2, 4, 8, 16, 32, 16]"),
    ("mana", "pub const PIPS: u64 = 7", "pub const PIPS: u64 = 6"),
    ("pool", "if mana.reserve { 3 } else { 2 }", "2"),
    ("pool", "if mana.reserve { 3 } else { 2 }", "if mana.reserve { 7 } else { 2 }"),
    ("pool", "return if pool.after_combat { 2 } else",
     "return if pool.after_combat { if mana.reserve { 3 } else { 2 } } "
     "else"),
    ("pool", "2 * mana.order.to_u64() + 2", "mana.order.to_u64() + 1"),
    ("pool", "priv const ATTACKER: u64 = 6", "priv const ATTACKER: u64 = 3"),
    ("pool", "    if found {\n        found = pool.keeps",
     "    if found && holds.len() > 0 {\n        found = pool.keeps"),
    ("pool", "tapped << 63 | permanent.combat.to_u64() << 31 | permanent", "tapped << 63 | permanent"),
    ("pool", "tapped << 63 | permanent.combat.to_u64() << 31 | permanent.attacks_from.to_u64()",
     "tapped << 63 | permanent.combat.to_u64() << 31 | 1"),
    ("pool", "tapped << 63 | ", "1u64 << 63 | "),
    ("pool", "    if holds.is_empty() { return true }     // the pool left is made once, in `Pool.spend`\n", ""),
    # game.blood
    ("game", "    game.eggs.clear()\n", ""),
    ("game", "    if tables.hatch_engine is .Some(engine) { game.hatch(tables, engine, turn) }\n", ""),
    ("game", "    if tables.hatch_engine is .Some(engine) { game.lay_landfall_eggs(engine, turn) }\n", ""),
    ("game", "        let fetch_land = game.board.put_land(tables, land, false, turn)\n",
     "        let fetch_land = game.board.put_land(tables, land, true, turn)\n"),
    ("game", "            let _ = game.library.try_remove(target.place)\n", ""),
    ("game", "            game.board.leave_last(fetch_land)?\n", ""),
    ("game", "tables, target.land, target.tapped, turn)", "tables, target.land, false, turn)"),
    ("game", "target.tapped).of(land)", "target.tapped)"),
    ("game", "else { return LandScore.nothing(land) }",
     "else { return land_score(tables, present, land, false) }"),
    ("game", "    let held = game.engine_hold_cost(tables)\n    if held is .Some(cost) && !game.can_cast(cost) { "
     "held = .None }\n", "    let held = game.engine_hold_cost(tables)\n"),
    ("game", HOLD, "    game.find_holds(tables, .None, .None)\n"),
    ("game", "        game.on_entered(tables, spell)\n", ""),
    ("game", "engine) && !game.commander_out {", "engine) {"),
    ("game", "game.find_holds(tables, .Some(spell), held)", "game.find_holds(tables, .Some(spell), .None)"),
    ("game", "    if game.board.at(source).tapped { return false }\n", ""),
    ("game", "    game.pool.without([source])\n", ""),
    ("game", "        game.pool = move whole\n", ""),
    ("game", "    game.board.tap(source)\n", ""),
    ("game", "    game.board.tap(source)\n    game.refresh(tables)\n", "    game.board.tap(source)\n"),
    ("game", "contains(permanent.card) || permanent.id == entered {", "contains(permanent.card) {"),
    ("game", "seeing.is_empty() || !game.board.is_creature(tables, card, mut game.trace)", "seeing.is_empty()"),
    ("game", "seeing.is_empty() || !game.board.is_creature(tables, card, mut game.trace)",
     "!game.board.is_creature(tables, card, mut game.trace) || seeing.is_empty()"),
    ("game", "game.board.grow(entered, each.counters * times)", "game.board.grow(entered, each.counters)"),
    ("game", "in 0..each.draws * times {", "in 0..each.draws {"),
    ("game", "mut game.trace.searches.trigger_times) {",
     "mut game.trace.searches.trigger_times) || doubler.common(doubler) > 0 {"),
    ("game", "        for cost in game.reached.at(line) { game.costs.push(held.plus(cost)) }\n",
     "        for cost in game.reached.at(line) { game.costs.push(cost) }\n"),
    ("game", "            joined = true\n", ""),
    ("game", "    if !joined { game.reached.add([held]) }\n", ""),
    ("game", "    if !joined { game.reached.add([held]) }\n    for line in 0..game.gates.len() { "
     "game.reached.add(game.gates.at(line)) }\n", "    for line in 0..game.gates.len() { "
     "game.reached.add(game.gates.at(line)) }\n    if !joined { game.reached.add([held]) }\n"),
    ("game", "            game.gates.add(game.reached.at(line))\n", "            let _ = line\n"),
    # casts.blood and lines.blood
    ("casts", "costs_less_by_power { taken += ", "costs_less_by_power { taken = "),
    ("casts", "        if !board.is_creature(tables, card, mut trace) { continue }\n",
     "        if !card.is_creature { continue }\n"),
    ("lines", "        for equipment in line.haste_equip {\n            if "
     "zones.out_as_spell.contains(equipment.card) {",
     "        for equipment in line.haste_equip {\n            if true {"),
    ("lines", "Way { cost: equipment.cost, card: .Some(equipment.card) }", "Way { cost: equipment.cost, card: .None }"),
    ("lines", "Way { cost: equipment.cost, card", "Way { cost: Cost.nothing(), card"),
    ("lines", "    if lacking.ends.is_empty() {\n        costs.push(fixed)\n        return\n    }\n", ""),
    # tables.blood
    ("tables", "            whole(god.least)?\n", ""),
    ("tables", "        if powers.len() != rows.len() {", "        if powers.len() < rows.len() {"),
    ("tables", "            whole(powers[place])?\n", ""),
    ("tables", "        whole(each.counters)?\n", ""),
    ("tables", "        whole(each.draws)?\n", ""),
    ("tables", "        if pair.len() != 2 {", "        if pair.len() < 2 {"),
    ("tables", "        engine.most_hatches,\n", ""),
    ("tables", "        whole(maker.eggs)?\n", ""),
    ("tables", "    whole(modifiers.most_phases)?\n", ""),
    ("tables", "    whole(modifiers.gate_power)?\n", ""),
    ("tables", "enters_tapped: false,\n            })", "enters_tapped: true,\n            })"),
    ("tables", "basic_only: crack.basic_only", "basic_only: false"),
    ("tables", "given.RG.unwrap_or(0)", "0"),
]


def whole(file: str, *parts: tuple[str, str]) -> tuple[str, str, str]:
    """One edit of several places of a file, each of a text that is there once, in their order: of the source from the
    first of them to the last."""
    source = (SOURCE / f"{file}.blood").read_text()
    if any(source.count(old) != 1 for old, _ in parts):
        raise SystemExit(f"{file}: {[source.count(old) for old, _ in parts]} times: {parts}")
    text = source[source.index(parts[0][0]):source.index(parts[-1][0]) + len(parts[-1][0])]
    new = text
    for old, other in parts:
        new = new.replace(old, other)
    return file, text, new


# What Python looks for, counts or asks though the answer is known, left out again; and what it leaves out, done again.
# No figure of a game changes by one of these: the counters alone show it (counted.py). The first eight, but for the
# fourth, are what `broodfire-1` did, by its own source with the counter put to it where today's stands.
KNOWN = {
    "an outlet looked for only with an Egg left for it": (
        "hatch", "let outlet = game.untapped_outlet(engine)\n",
        "let outlet: Option<goldfish.ids.PermanentId> = if free > 0 { game.untapped_outlet(engine) } else { .None }\n"),
    "what hatches for an Egg counted in an added combat only where one dies": whole(
        "hatch", ("    let each = engine.hatches_for_each(out, mut game.trace.searches.extra_combat)       // with no "
                  "Egg to die too\n", ""),
        ("        if game.eggs.tough > 0 { game.eggs.tough -= 1 } else { game.eggs.small -= 1 }\n",
         "        if game.eggs.tough > 0 { game.eggs.tough -= 1 } else { game.eggs.small -= 1 }\n"
         "        let each = engine.hatches_for_each(out, mut game.trace.searches.extra_combat)\n")),
    "looked for among the first attackers: only who stayed home, with its mana in the pool": whole(
        "combat", ("    game.keep_home(tables, mut attackers)\n",
                   "    game.keep_home(tables, mut attackers)\n    let stayed = candidates.clone()\n"
                   "    stayed.retain { id => !attackers.contains(id) }\n"),
        ("            if combat == 1 { first", "            if combat == 1 && !stayed.is_empty() { first"),
        ("            let home = game.held_home(candidates, first)\n", ""),
        ("                if permanent.is_ready(turn) && !home.contains(permanent.id) {",
         "                let stays = stayed.contains(permanent.id)\n"
         "                    && game.pool.mana.any({ mana => mana.source == .Some(permanent.id) })\n"
         "                if stays {\n"
         "                    game.trace.searches.first_attackers += 1\n"
         "                    stays = !first.any({ id => permanent.is_as(game.board.at(id)) })\n"
         "                }\n"
         "                if permanent.is_ready(turn) && !stays {")),
    "only those whose mana is in the pool looked for among them, not what it did": (
        "combat", "        game.trace.searches.first_attackers += 1\n",
        "        if !game.pool.mana.any({ mana => mana.source == .Some(id) }) { continue }\n"
        "        game.trace.searches.first_attackers += 1\n"),
    "every attacker's power asked for, without the card that asks too": whole(
        "combat", ("    for id in attackers { attacking.insert(board.at(id).card) }\n",
                   "    let powerful = false\n    for id in attackers {\n        let card = board.at(id).card\n"
                   "        attacking.insert(card)\n        trace.searches.powers += 1\n"
                   "        if tables.cards.at(card).power >= modifiers.gate_power { powerful = true }\n    }\n"),
        ("modifiers.has_power(tables, board, attackers, mut trace)", "powerful")),
    "how a found land enters asked again only as the fetch land is played": whole(
        "game", ("        let fetch_land = game.board.put_land(tables, land, false, turn)\n",
                 "        let tapped = if found is .Some(target) {\n"
                 "            game.found_enters_tapped(tables, target.score.land)\n        } else { false }\n"
                 "        let fetch_land = game.board.put_land(tables, land, false, turn)\n"),
        ("put_land(tables, target.land, target.tapped, turn)", "put_land(tables, target.score.land, tapped, turn)"),
        ("    land_score(tables, present, target.land, target.tapped).of(land)\n", "    target.score.of(land)\n"),
        ("    land: goldfish.ids.CardId\n    place: u64\n    tapped: bool\n",
         "    score: LandScore\n    place: u64\n"),
        ("Target { land: best.land, place, tapped: game.found_enters_tapped(tables, best.land) }",
         "Target { score: best, place }")),
    "nobody looked for who sees a creature enter in a deck without one": (
        "game", "    game.trace.searches.entries_seen += 1\n",
        "    if tables.entry_triggers.cards.is_empty() { return }\n    game.trace.searches.entries_seen += 1\n"),
    "a doubler of triggers that the deck has not is not looked for": (
        "game", "if game.board.looks_for(doubler,", "if doubler.common(doubler) > 0 && game.board.looks_for(doubler,"),
    # Of the same kind, which `broodfire-1` did as Python does or left out too.
    "what untaps her not looked for in a deck without it": (
        "hatch", "= game.board.looks_for(engine.untapper,",
        "= engine.untapper.common(engine.untapper) > 0 && game.board.looks_for(engine.untapper,"),
    "the card that sells a combat not looked for in a deck without it": (
        "hatch", "    looks += 1\n", "    if modifiers.paid_combat.common(modifiers.paid_combat) == 0 { "
        "return .None }\n    looks += 1\n"),
    "every attacker's power asked for": (
        "combat", "    for id in attackers {\n        trace.searches.powers += 1\n        if "
        "tables.cards.at(board.at(id).card).power >= modifiers.gate_power { return true }\n    }\n    false\n",
        "    let found = false\n    for id in attackers {\n        trace.searches.powers += 1\n        if "
        "tables.cards.at(board.at(id).card).power >= modifiers.gate_power { found = true }\n    }\n    found\n"),
    "an outlet looked for with an instant one out": (
        "hatch", "    let in_combat: u64 = 0\n    if !", "    let in_combat: u64 = 0\n    let _ = "
        "game.untapped_outlet(engine)\n    if !"),
    "what hatches for an Egg counted only where one has died": (
        "hatch", "let each = engine.hatches_for_each(state.out, mut game.trace.searches.extra_main)",
        "let each = if deaths.main + deaths.in_combat == 0 { 1 } else { engine.hatches_for_each(state.out, mut "
        "game.trace.searches.extra_main) }"),
    "and on the opponents' turns": (
        "hatch", "let each = engine.hatches_for_each(out, mut game.trace.searches.extra_untap)",
        "let each = if deaths == 0 { 1 } else { engine.hatches_for_each(out, mut "
        "game.trace.searches.extra_untap) }"),
    "she is looked for only once she is out": (
        "hatch", "let commander = game.commander_there(tables)",
        "let commander: Option<Permanent> = if game.commander_out { game.commander_there(tables) } else { .None }"),
    "a spell that is no permanent not looked for to give it haste": (
        "hatch", "if sources.printed.contains(card) || game.gives_haste(tables) {",
        "if (sources.printed.contains(card) || game.gives_haste(tables)) && tables.cards.at(card).is_permanent {"),
    "no combat marked in a deck where it decides nothing": (
        "hatch", "        if combat is .Some(phase) { game", "        if combat is .Some(phase) && "
        "tables.combat_modifiers is .Some(_) { game"),
    "an Egg's maker looked for in the turn it came": (
        "hatch", "if turn > since && game.board.looks_for(goldfish.ids.CardSet.of(maker), mut "
        "game.trace.searches.egg_layers) {", "if game.board.looks_for(goldfish.ids.CardSet.of(maker), mut "
        "game.trace.searches.egg_layers) && turn > since {"),
    "the lands' colours gathered for each land that could be found": (
        "game", "if present is .None {", "if present is .None || true {"),
    "how a land that enters by no condition enters is not asked": (
        "board", "    trace.searches.entries_asked += 1\n", "    if land.entry is .Some(.Untapped) { return false }\n"
        "    trace.searches.entries_asked += 1\n"),
}
NEW += KNOWN.values()
NEW += [
    # Two of the steps before, in the words of today's source.
    ("game", "to_battlefield && search.enters_tapped\n            || game", "game"),
    ("board", "ours.without(present).len()", "ours.len()"),
    # What is refused, and a permanent that leaves from between others.
    ("tables", "    if most > MOST_PIPS {", "    if most > MOST_PIPS + 1 {"),
    ("tables", "    if doublers > MOST_DOUBLERS {", "    if doublers > MOST_DOUBLERS + 1 {"),
    ("game", "            game.board.leave_last(fetch_land)?\n            let _ = game.board.put_land(tables, "
     "target.land, target.tapped, turn)\n", "            let _ = game.board.put_land(tables, target.land, "
     "target.tapped, turn)\n            game.board.leave_last(fetch_land)?\n"),
    # Another of the steps before, whose words do not build today.
    ("game", "    game.draw()\n    game.play_land(tables, turn)?\n", "    game.play_land(tables, turn)?\n    "
     "game.draw()\n"),
    # Step 2's edit 170, of a line that has moved from ``game`` since.
    ("combat", "order.sort_by { a, b => a.0", "order.sort_unstable_by { a, b => a.0"),
]

if __name__ == "__main__":
    print(len(NEW), "edits")
    for number, (file, text, new) in enumerate(NEW, 1):
        source = (SOURCE / f"{file}.blood").read_text()
        if (count := source.count(text)) != 1 or text == new:
            print(number, file, count, repr(text))
