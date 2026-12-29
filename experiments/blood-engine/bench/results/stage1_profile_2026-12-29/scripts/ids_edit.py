import pathlib, sys
root = pathlib.Path(sys.argv[1])
def edit(name, *pairs):
    p = root / name; s = p.read_text()
    for old, new in pairs:
        assert s.count(old) == 1, (name, s.count(old), old)
        s = s.replace(old, new)
    p.write_text(s)
edit("cards.blood",
 ("    priv spells: Map<str, Option<Cost>>\n}", """    priv spells: Map<str, Option<Cost>>
    /// The decklist's distinct names; a card in the library or the hand is its place here.
    pub names: Vec<str>
    pub ids: Map<str, u8>
    /// By card: whether it is a land, and `spells` once read.
    pub is_land: Vec<bool>
    priv known: Vec<bool>
    pub spell_of: Vec<Option<Cost>>
}"""),
 ("pub fn Cards.new(move land_set: Set<str>) -> Cards {\n    Cards { land_set, may_be: Map.new(), printed: Map.new(), spells: Map.new() }",
  """pub fn Cards.new(move land_set: Set<str>, decklist: Vec<str>) -> Cards {
    let names: Vec<str> = []
    let ids: Map<str, u8> = Map.new()
    let is_land: Vec<bool> = []
    let known: Vec<bool> = []
    let spell_of: Vec<Option<Cost>> = []
    for name in decklist {
        if !ids.contains(name) {
            ids.insert(name.clone(), names.len().to_u8())
            is_land.push(land_set.contains(name))
            names.push(name.clone())
            known.push(false)
            spell_of.push(.None)
        }
    }
    Cards { land_set, may_be: Map.new(), printed: Map.new(), spells: Map.new(), names, ids, is_land, known, spell_of }"""),
 ("/// The value under a name the table holds;", """/// Reads `spell` into `spell_of` the first time a hand holds the card.
pub fn Cards.read_spell(mut cards: Cards, deck: ManaDeck, metadata: Map<str, mana.wire.Card>, card: u8) fails { Refusal } {
    if !cards.known[card.to_u64()] {
        let name = cards.names[card.to_u64()].clone()
        let spell = cards.spell(deck, metadata, name)?.to_owned()
        cards.spell_of[card.to_u64()] = spell
        cards.known[card.to_u64()] = true
    }
}

/// The value under a name the table holds;"""))
edit("deals.blood",
 ("decklist: Vec<str>) -> Vec<str> fails", "decklist: Vec<u8>) -> Vec<u8> fails"),
 ("decklist[position].clone()", "decklist[position]"))
edit("engine.blood",
 ("hand: Vec<str>, land_set: Set<str>) -> bool {\n    let sources", "hand: Vec<u8>, cards: Cards) -> bool {\n    let sources"),
 ("if land_set.contains(card) || engine.mulligan_sources.contains(card) {\n            sources", "if cards.is_land[card.to_u64()] || engine.mulligan_sources.contains(cards.names[card.to_u64()]) {\n            sources"),
 ("count_lands(hand, land_set) > engine", "count_lands(hand, cards) > engine"),
 ("pub fn count_lands(hand: Vec<str>, land_set: Set<str>)", "pub fn count_lands(hand: Vec<u8>, cards: Cards)"),
 ("        if land_set.contains(card) {\n            lands += 1", "        if cards.is_land[card.to_u64()] {\n            lands += 1"),
 ("    for card in game.hand {\n        if !cards.land_set.contains(card)", "    for held in game.hand {\n        let card = cards.names[held.to_u64()]\n        if !cards.land_set.contains(card)"),
 ("        for card in game.hand {\n            if cards.land_set.contains(card) {", "        for held in game.hand {\n            let card = cards.names[held.to_u64()]\n            if cards.land_set.contains(card) {"),
 ("    Cards.new(move land_set)\n", "    Cards.new(move land_set, decklist)\n"),
 ("priv fn ManaEngine.deal(engine: ManaEngine, decklist: Vec<str>,", "priv fn ManaEngine.deal(engine: ManaEngine, decklist: Vec<u8>,"),
 ("engine.should_mulligan(game.hand, cards.land_set)", "engine.should_mulligan(game.hand, cards)"),
 ("if remove(mut game.hand, name) is", "if remove(mut game.hand, id_of(cards, name)) is"),
 ("""        let costs: Vec<(u64, Cost)> = []
        for place in 0..point.hand.len() {
            if cards.spell(engine.deck, metadata, point.hand[place])? is .Some(cost) {
                costs.push((place, price(engine.deck, point.hand[place], cost, point.offs).to_owned()))
            }
        }
        for (place, cost) in costs {
            if cards.pay(point.hand[place], point.pool, cost).is_some() {
                return true
            }
        }
""", """        assert engine.deck.discounted.is_empty()
        for card in point.hand {
            cards.read_spell(engine.deck, metadata, card)?
        }
        for card in point.hand {
            if cards.spell_of[card.to_u64()] is .Some(cost) && pay(point.pool, cost).is_some() {
                return true
            }
        }
"""),
 ("    let record = Record.new(engine.deck)\n", "    let dealt: Vec<u8> = [cards.ids.get_cloned(name) ?? 255 for name in decklist]\n    let record = Record.new(engine.deck)\n"),
 ("engine.deal(decklist, metadata, cards, mut dealer)", "engine.deal(dealt, metadata, cards, mut dealer)"),
 ("count_lands(game.hand, cards.land_set)", "count_lands(game.hand, cards)"))
edit("game.blood",
 ("    pub pool: Vec<u64>\n    pub hand: Vec<str>", "    pub pool: Vec<u64>\n    pub hand: Vec<u8>"),
 ("    pub library: Vec<str>\n    pub hand: Vec<str>", "    pub library: Vec<u8>\n    pub hand: Vec<u8>"),
 ("Game.new(decklist: Vec<str>,", "Game.new(decklist: Vec<u8>,"),
 ("game.best_land(engine, cards.land_set)?", "game.best_land(engine, cards)?"),
 ("game.play_land(engine, move land)?\n        }\n    }", "game.play_land(engine, cards.names[land.to_u64()].clone())?\n        }\n    }"),
 ("    for name in game.hand.clone() {\n        if engine.deck.payoffs.contains(name) && !game.payoffs.contains(name) {\n",
  "    for card in game.hand.clone() {\n        if engine.deck.payoffs.contains(cards.names[card.to_u64()]) && !game.payoffs.contains(cards.names[card.to_u64()]) {\n            let name = cards.names[card.to_u64()].clone()\n"),
 ("Game.best_land(game: Game, engine: ManaEngine, land_set: Set<str>)", "Game.best_land(game: Game, engine: ManaEngine, cards: Cards)"),
 ("        if land_set.contains(card) {\n            let name: view str = card\n", "        if cards.is_land[card.to_u64()] {\n            let name: view str = cards.names[card.to_u64()]\n"),
 (".Some(game.hand.index_of(land) ?? game.hand.len())", ".Some(game.hand.index_of(id_of(cards, land)) ?? game.hand.len())"),
 ("    for name in game.hand {\n        if engine.deck.creatures.contains(name) {\n", "    for card in game.hand {\n        if engine.deck.creatures.contains(cards.names[card.to_u64()]) {\n            let name = cards.names[card.to_u64()].clone()\n"),
 ("    if !game.hand.contains(name) {", "    let .Some(card) = cards.ids.get_cloned(name) else { return }\n    if !game.hand.contains(card) {"),
 ("let _ = remove(mut game.hand, name)", "let _ = remove(mut game.hand, id_of(cards, name))"),
 ("holds_any(game.library, at(", "holds_any(game.library, cards, at("),
 ("game.search(engine, search)?", "game.search(engine, cards, search)?"),
 ("Game.search(mut game: Game, engine: ManaEngine, search", "Game.search(mut game: Game, engine: ManaEngine, cards: Cards, search"),
 ("game.find(engine, search.finds)?", "game.find(engine, cards, search.finds)?"),
 ("game.hand.push(move found)", "game.hand.push(id_of(cards, found))"),
 ("Game.find(mut game: Game, engine: ManaEngine, types", "Game.find(mut game: Game, engine: ManaEngine, cards: Cards, types"),
 ("    for card in game.library {\n        if at(engine.of_types, types)", "    for held in game.library {\n        let card = cards.names[held.to_u64()]\n        if at(engine.of_types, types)"),
 ("    remove(mut game.library, names[best])\n", "    let _ = remove(mut game.library, id_of(cards, names[best]))\n    .Some(names[best].clone())\n"),
 ("pub fn remove(mut cards: Vec<str>, name: str) -> Option<str> {\n    let place = cards.index_of(name)", "pub fn remove(mut cards: Vec<u8>, card: u8) -> Option<u8> {\n    let place = cards.index_of(card)"),
 ("priv fn holds_any(library: Vec<str>, names: Set<str>) -> bool {\n    for card in library {\n        if names.contains(card)", "/// The card of a name in the decklist.\npub fn id_of(cards: Cards, name: str) -> u8 {\n    at(cards.ids, name)\n}\n\npriv fn holds_any(library: Vec<u8>, cards: Cards, names: Set<str>) -> bool {\n    for card in library {\n        if names.contains(cards.names[card.to_u64()])"))
