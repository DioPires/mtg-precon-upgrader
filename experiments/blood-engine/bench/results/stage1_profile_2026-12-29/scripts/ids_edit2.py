import pathlib, sys
p = pathlib.Path(sys.argv[1]) / "game.blood"; s = p.read_text()
a = s.index("    let in_hand: Vec<view str> = []"); b = s.index("/// Every copy of a mana creature in the hand")
s = s[:a] + """    let best: Option<u8> = .None
    let highest: i64 = 0
    for card in game.hand {
        if cards.is_land[card.to_u64()] {
            let rank = game.land_rank(engine, cards.names[card.to_u64()])?
            if best is .Some(land) && (rank, cards.names[card.to_u64()]) <= (highest, cards.names[land.to_u64()]) { continue }
            best = .Some(card)
            highest = rank
        }
    }
    let .Some(land) = best else { return .None }
    game.hand.index_of(land)
}

""" + s[b:]
p.write_text(s)
