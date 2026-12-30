"""once.py: how the loops over the one-shot sources (exporter 5165, 5166) end, counted by bench/goldfish_reach.py in
Python's own GoldfishManaPool on three pools made by hand. A one-shot source has the spend order 1 and rank 2; the
encoder refuses every card that makes one (`manaOnce`, `onceLeaves`)."""
import sys
B = "experiments/blood-engine/"; sys.path[:0] = [B + "adapter", B + "bench"]
import goldfish_reach
exporter = goldfish_reach.exporter
COST = exporter.parse_generic_mana_cost("{1}{R}")
ASKED = "\ndef asked(atoms, cost):\n    return GoldfishManaPool(atoms).pay(cost)\n"
POOLS = {"two lands": (0, 0), "a land and a one-shot source, which has to pay": (0, 1),
         "two lands and a one-shot source, which does not": (0, 0, 1)}
for title, orders in POOLS.items():
    sources = [{"name": f"source {number}"} for number in range(len(orders))]
    atoms = [exporter.tag_atoms([{"R"}], source, order, once=order == 1)[0] for source, order in zip(sources, orders)]
    with goldfish_reach.counted(goldfish_reach.SOURCE + ASKED, "asked") as sites:
        paid = exporter.asked(atoms, COST)
    print(f"{title}: ranks {[exporter.GoldfishManaPool(atoms).rank(atom) for atom in atoms]}, paid {paid is not None}")
    for site in sites:
        if site["line"] in (5165, 5166):
            print(f"  {site['line']} {site['text']}: {site['outcomes']}")
