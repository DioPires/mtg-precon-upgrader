"""refused.py: what of broodfire-hatchery's set-up the encoder refuses, by kind (bench/goldfish_test_inventory.py,
beyond); for a kind of a card's, the cards that hold it."""
import sys
B = "experiments/blood-engine/"; sys.path[:0] = [B + "adapter", B + "bench"]
import goldfish_reference as r
from goldfish_tables import Unsupported, tables_of
from goldfish_test_inventory import beyond
deck = r.load("broodfire-hatchery")
context = {**deck.context, "profiles": {}}
of_cards = {name: beyond({**context, "profiles": {name: profile}}) - beyond(context)
            for name, profile in deck.context["profiles"].items()}
for kind in sorted(beyond(deck.context)):
    print(kind, [name for name, kinds in of_cards.items() if kind in kinds] or "")
try:
    tables_of(deck.decklist, deck.context, deck.threshold)
except Unsupported as refusal:
    print("The encoder names the first that it meets:", refusal)
