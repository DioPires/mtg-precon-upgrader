"""line_work.py [GAMES]: how much there is to do for the deck's lines in a game of each deck, Python's own counts off
its own shuffles, 10,000 games unless GAMES says otherwise: how often the combo lines and an assembly line are priced,
the ways tried to have what lacks, the pieces looked for in the zones, the slots asked whether they are open, and the
payments asked. And, off the functions wrapped here: how often an assembly line has an open slot, and has a tutor in the
hand for one; how many cards the library, the hand and the battlefield hold then; and how often the lines are priced
again with the hand, the library and the battlefield (with the spell being cast on it) as they were at an earlier time
that those lines were priced in the same chunk. From the repository root."""
import collections, sys
B = "experiments/blood-engine/"; sys.path[:0] = [B + "adapter", B + "bench"]
import goldfish_reference, goldfish_run

GAMES = int(sys.argv[1]) if len(sys.argv) > 1 else 10_000
for deck_id in goldfish_run.PLAYS["payable-1"]:
    deck = goldfish_reference.load(deck_id)
    module = goldfish_reference.exporter
    seen, priced = collections.Counter(), set()
    assembly, combo = module.assembly_tutor_cost, module.combo_line_costs

    def again(key, state):
        seen[f"{key[0]} asked"] += 1
        seen[f"{key[0]} as before"] += (key, state) in priced
        priced.add((key, state))

    def state_of(hand, permanents, library):
        return (tuple(hand), tuple(library), tuple((each["name"], each["kind"], each.get("enteredTurn"))
                                                   for each in permanents))

    def assembly_told(hand, permanents, library, line, profiles, commander_name=""):
        drawn = {each["name"] for each in permanents} | set(hand)
        lacks = [place for place, slot in enumerate(line["slots"])
                 if not slot["isCommander"] and not any(member in drawn for member in slot["members"])]
        seen["assembly with an open slot"] += bool(lacks)
        seen["assembly with a tutor in the hand for one"] += any(
            fetch["card"] in hand for place in lacks for fetch in line["fetches"][place])
        for name, cards in (("library", library), ("hand", hand), ("battlefield", permanents)):
            seen[f"cards: {name}"] += len(cards)
        again(("assembly", id(line)), state_of(hand, permanents, library))
        return assembly(hand, permanents, library, line, profiles, commander_name)

    def combo_told(turn, hand, permanents, library, exiled, lines, profiles, commander_name=""):
        if lines:
            again(("combo",), (turn, state_of(hand, permanents, library)))
        return combo(turn, hand, permanents, library, exiled, lines, profiles, commander_name)

    work = collections.Counter()
    for chunk in goldfish_reference.export_chunks(GAMES):
        for game in goldfish_reference.play(deck, chunk, "digest")[0]:
            for name in ("combo_line_costs", "assembly_tutor_cost", "asked"):
                work[name] += getattr(game.work, name)
            for name in ("payable_assignments_search", "card_zone", "open_slot"):
                work[name] += getattr(game.work.searches, name)
    # The trace looks for the exporter's own functions, so they are wrapped for a second play of the same games.
    module.assembly_tutor_cost, module.combo_line_costs = assembly_told, combo_told
    try:
        for chunk in goldfish_reference.export_chunks(GAMES):
            priced.clear()
            goldfish_reference.play(deck, chunk)
    finally:
        module.assembly_tutor_cost, module.combo_line_costs = assembly, combo
    print(deck_id, flush=True)
    for name, count in work.items():
        print(f"  {name}: {count / GAMES:.1f} a game")
    for name, count in seen.items():
        each = seen["assembly asked"] if name.startswith("cards") else GAMES
        print(f"  {name}: {count / each:.1f} {'each time' if name.startswith('cards') else 'a game'}", flush=True)
