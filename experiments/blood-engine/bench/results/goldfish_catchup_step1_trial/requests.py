"""Writes the requests: for each deck 50 dealt games (the decklist in 50 random orders, the last seven the hand) with a
full trace, and a seeded chunk of 50 games through the mulligan. Game 0 is the first hand drawn that has two different
lands and a mana source of mana value 3 or less, a fetch land among the lands where the deck has any. Arguments: the
checkout, the folder to write to."""
import random
import sys
from pathlib import Path

checkout, out = map(Path, sys.argv[1:])
for part in ("adapter", "bench"):
    sys.path.insert(0, str(checkout / "experiments/blood-engine" / part))
import goldfish_reference  # noqa: E402
from goldfish_tables import tables_of  # noqa: E402
from goldfish_wire import Dealt, Seeded, Start, encode, request_of  # noqa: E402

for deck_id in ("anvil-chorus", "zada-hedron-grinder", "broodfire-hatchery"):
    deck = goldfish_reference.load(deck_id)
    tables = tables_of(deck.decklist, deck.context, deck.threshold)
    rng, cards, starts = random.Random(20270102), list(tables.decklist), []
    while len(starts) < 50:
        rng.shuffle(cards)
        hand = cards[-7:]
        lands = {card for card in hand if tables.cards[card].is_land}
        sources = {card for card in hand if tables.cards[card].makes and not tables.cards[card].is_land
                   and tables.cards[card].mana_value <= 3}
        fetches = {crack.card for crack in tables.cracks} & lands
        if starts or len(lands) > 1 and sources and (fetches or not tables.cracks):
            starts.append(Start(hand=hand, library=cards[:-7]))
    request = request_of(tables, [Dealt(games=starts), Seeded(seed=20270102, games=50)], trace="full")
    (out / f"{deck_id}.request.json").write_text(encode(request))
    (out / f"{deck_id}.names.txt").write_text("".join(f"{n} {name}\n" for n, name in enumerate(deck.names)))
    print(deck_id, "game 0:", [deck.names[card] for card in starts[0].hand])
