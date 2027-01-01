"""The tutors that put a card on top of the library (owner-approved
2027-01-01): the goldfish casts one at the end of the last opponent's turn
when the card it finds completes a line, and the next draw takes that card.

TopTutorGameTests plays whole games from a pinned order of the deck and reads
what an export publishes: combo ready by turn, lands, mana, damage so far and
the turn each assembly line is complete. Each expected value was worked by
hand from the card texts. Damage is the exporter's own combat value of a
creature (its mana value, one more for flying), not its power. The other
classes hold what a played game cannot reach: which tutors the rule covers in
each deck, the decks it refuses, and that its table of cards that take the
draw away misses none.
"""

import unittest
from unittest.mock import patch

from tests import test_export_simulation_results_helpers as helpers

exporter = helpers.exporter
FLEET_METADATA = helpers.FLEET_METADATA


def card(type_line: str, mana_cost: str, cmc: int, oracle_text: str = "", colors: str = "", **printed) -> dict:
    return {"type_line": type_line, "mana_cost": mana_cost, "cmc": float(cmc), "oracle_text": oracle_text,
            "colors": list(colors), **printed}


PROBES = {
    "Probe Boss": card("Legendary Creature — Human", "{9}", 9),
    "Probe Free": card("Artifact", "{0}", 0),
    "Probe One": card("Creature — Human", "{B}", 1, colors="B"),
    "Probe Nine": card("Artifact", "{9}", 9),
    "Probe Bear": card("Creature — Bear", "{1}{B}", 2, colors="B", power="2", toughness="2"),
    "Probe Elf": card("Creature — Elf", "{B}", 1, "{T}: Add {B}.", "B", power="1", toughness="1"),
    "Probe Guard": card("Creature — Elf", "{B}", 1, "Vigilance\n{T}: Add {B}.", "B", power="1", toughness="1"),
}
TAGS = {
    "Vampiric Tutor": {"primary_role": "tutor", "tutor_targets": ["any"], "tutor_mode": "to_top"},
    "Worldly Tutor": {"primary_role": "tutor", "tutor_targets": ["creature"], "tutor_mode": "to_top"},
    "Enlightened Tutor": {"primary_role": "tutor", "tutor_targets": ["artifact", "enchantment"],
                          "tutor_mode": "to_top"},
    "Demonic Tutor": {"primary_role": "tutor", "tutor_targets": ["any"]},
}
SWAMP, NINE, SCEPTER, ARTIST, VAMPIRIC = "Swamp", "Probe Nine", "Isochron Scepter", "Blood Artist", "Vampiric Tutor"
ENLIGHTENED = "Enlightened Tutor"


def line(*pieces: str) -> dict:
    return {"title": " + ".join(pieces), "kind": "combo", "description": "", "pieces": list(pieces),
            "cards": list(pieces)}


def metadata_of(name: str) -> dict:
    return PROBES.get(name) or helpers.CARDS.get(name) or FLEET_METADATA[name]


def made_up_deck(names: list[str], lines: list[dict]) -> dict:
    return {"decklist": [{"name": name, **TAGS.get(name, helpers.FIXTURE_ROLE)} for name in names],
            "winConditions": lines}


class TopTutorGameTests(unittest.TestCase):
    """``hand`` is the opening seven and ``draws`` the cards on top of the
    library, turn 1's draw first. Unless a game says otherwise its line is
    Isochron Scepter ({2}) + Blood Artist ({1}{B}), its tutor is Vampiric
    Tutor ({B}), and Blood Artist lies under twelve Probe Nines ({9}), so only
    the tutor brings it."""

    def play(self, order: list[str], shuffle, context: dict, turns: int) -> dict:
        with patch.object(exporter.random, "shuffle", shuffle):
            by_turn, assembled = exporter.simulate_goldfish_game(order, context, 8)

        def figures(key: str) -> list:
            return [by_turn[turn][key] for turn in range(1, turns + 1)]

        return {"ready": next((turn for turn in by_turn if by_turn[turn]["comboLethal"]), None),
                "lands": figures("lands"), "mana": figures("availableMana"), "damage": figures("cumulativeDamage"),
                "assembled": dict(zip([line["name"] for line in context["assemblyLines"]], assembled))}

    def made_up(self, hand: list[str], draws: list[str], deep: list[str], colours: str = "B", turns: int = 5,
                lines: list[dict] | None = None) -> dict:
        """A game of a made-up mono-black deck; ``deep``: the cards at the
        bottom of the library."""
        library = deep + [NINE] * 12 + draws[::-1]
        names = list(dict.fromkeys(hand + library))
        order, shuffle = helpers.ComboCheckSubstituteTests.pinned_deal(hand, library)
        context = helpers.made_up_context(
            order, made_up_deck(names, lines or [line(SCEPTER, ARTIST)]),
            {name: metadata_of(name) for name in [*names, "Probe Boss"]}, "Probe Boss", list(colours), "synthetic")
        return self.play(order, shuffle, context, turns)

    def own_deck(self, deck_id: str, hand: list[str], draws: list[str], turns: int,
                 swap: tuple[str, str] | None = None, colours: str = "") -> dict:
        """A game of one of the fleet's decks, its other cards under the
        draws in alphabetical order. ``swap``: (out, in), a tutor of TAGS in
        place of a card of the deck, its commander then of ``colours``."""
        deck, context = helpers.SubstituteFleetTests().deck_context(deck_id)
        if swap is not None:
            deck = {**deck, "decklist": [{"name": swap[1], **TAGS[swap[1]]} if entry["name"] == swap[0] else entry
                                         for entry in deck["decklist"]]}
            context = exporter.build_goldfish_context(
                [entry["name"] for entry in deck["decklist"] for _ in range(entry.get("quantity", 1))], deck,
                FLEET_METADATA, deck["commander"], list(colours), deck_id)
        rest = [entry["name"] for entry in deck["decklist"] for _ in range(entry.get("quantity", 1))]
        for name in hand + draws:
            rest.remove(name)
        order, shuffle = helpers.ComboCheckSubstituteTests.pinned_deal(hand, sorted(rest) + draws[::-1])
        return self.play(order, shuffle, context, turns)

    def check(self, got: dict, assembled: dict | None = None, **expected) -> None:
        """``assembled``: {an assembly line's name: the turn it is complete}."""
        self.assertEqual({key: got[key] for key in expected}, expected)
        for name, turn in (assembled or {}).items():
            self.assertEqual(got["assembled"][name], turn, name)

    def test_01_one_piece_missing(self):
        # Cast at the end of turn 1 (one Swamp untapped); turn 2 draws Blood
        # Artist in place of Probe Free. Turn 2 casts one of the two pieces,
        # turn 3 the other.
        self.check(self.made_up([SWAMP, SWAMP, SWAMP, SCEPTER, VAMPIRIC, NINE, NINE], [NINE, "Probe Free"], [ARTIST]),
                   ready=3)

    def test_02_two_pieces_missing(self):
        # The line is the Scepter and a 2/2 for {1}{B}. No card completes it
        # until the Scepter is drawn on turn 4 and cast off three lands; the
        # tutor takes the third land's mana at that turn's end. The Bear
        # comes on turn 5 and first attacks on turn 6. A tutor cast a turn or
        # more sooner would bring the Bear first, and its damage on turn 5.
        self.check(self.made_up([SWAMP, SWAMP, VAMPIRIC, NINE, NINE, NINE, NINE], [NINE, NINE, SWAMP, SCEPTER],
                                ["Probe Bear"], turns=6, lines=[line(SCEPTER, "Probe Bear")]),
                   ready=5, lands=[1, 2, 3, 3, 3, 3], damage=[0, 0, 0, 0, 0, 2])

    def test_03_mana_our_own_turn_spent_does_not_pay(self):
        # Probe One takes turn 1's Swamp and the Scepter turn 2's two, so the
        # tutor waits for turn 3's third: two turns later than in game 1.
        self.check(self.made_up([SWAMP, SWAMP, SWAMP, SCEPTER, VAMPIRIC, "Probe One", NINE], [NINE] * 4, [ARTIST]),
                   ready=4)

    def test_04_another_tutor_in_the_hand_supplies_the_second_piece(self):
        # Demonic Tutor ({1}{B}) finds one piece, so Vampiric Tutor's card
        # completes the line with both missing: Blood Artist, first by name
        # at the same cost. Turn 4's four Swamps pay for Demonic Tutor and the
        # Scepter it finds. Blood Artist (2), cast on turn 2, attacks from
        # turn 3; the Scepter found first would leave her in the library.
        self.check(self.made_up([SWAMP, SWAMP, SWAMP, SWAMP, VAMPIRIC, "Demonic Tutor", NINE], [NINE] * 3,
                                [ARTIST, SCEPTER]), ready=4, damage=[0, 0, 2, 4, 6])

    def test_04b_one_tutor_in_one_end_step(self):
        # Blood Artist is cast on turn 2; the two tutors drawn on turns 2 and
        # 3 find three lands untapped at the end of turn 3. Vampiric Tutor
        # takes Probe One ({B}), the cheaper line's; Enlightened Tutor ({W}),
        # which finds the Scepter alone, would put it over Probe One. Turn 4
        # draws Probe One, which attacks beside Blood Artist on turn 5: 2, 2,
        # 2 + 1. A combo line is complete then, so Enlightened Tutor stays in
        # the hand. Both cast, Probe One would come on turn 5: 6.
        self.check(self.made_up([SWAMP, SWAMP, "Plains", ARTIST, NINE, NINE, NINE], [NINE, VAMPIRIC, ENLIGHTENED],
                                [SCEPTER, "Probe One"], "BW", lines=[line(SCEPTER, ARTIST), line("Probe One", ARTIST)]),
                   ready=4, damage=[0, 0, 2, 4, 7])

    def test_05_one_shot_mana_does_not_pay(self):
        # Game 3 with Lotus Petal on the battlefield, unspent: it does not pay
        # for the tutor at the end of turn 1 or 2.
        self.check(self.made_up([SWAMP, SWAMP, SWAMP, SCEPTER, VAMPIRIC, "Probe One", "Lotus Petal"], [NINE] * 4,
                                [ARTIST]), ready=4)

    def test_06_a_mana_creature_that_attacked_does_not_pay(self):
        # The Elf, cast on turn 1, attacks on turn 2 while two Swamps cast the
        # Scepter: at that turn's end it is tapped. Turn 3's Swamp pays.
        self.check(self.made_up([SWAMP, SWAMP, SWAMP, SCEPTER, VAMPIRIC, "Probe Elf", NINE], [NINE] * 4, [ARTIST]),
                   ready=4)

    def test_06b_a_vigilant_creature_whose_mana_was_spent_does_not_pay_again(self):
        # The Guard attacks untapped on turn 2, then its mana and two Swamps
        # cast the Scepter and Probe One. It lies untapped, its mana used.
        self.check(self.made_up([SWAMP, SWAMP, SWAMP, SCEPTER, VAMPIRIC, "Probe Guard", "Probe One"], [NINE] * 4,
                                [ARTIST]), ready=4)

    def test_07_the_card_goes_over_the_next_draw(self):
        # Two Swamps in the hand and one on turn 3's draw. Cast at the end of
        # turn 1, the tutor moves each later draw one turn on: the third Swamp
        # comes on turn 4. Ready on turn 3: one piece on turn 2, one on 3.
        self.check(self.made_up([SWAMP, SWAMP, SCEPTER, VAMPIRIC, NINE, NINE, NINE], [NINE, NINE, SWAMP, NINE],
                                [ARTIST]), ready=3, lands=[1, 2, 2, 3, 3])

    def test_08_no_land_entered_this_turn_any_more(self):
        # Gathering Place makes {G} only on the turn it entered (or beside a
        # basic land), so at the opponent's end step it makes {C} and Worldly
        # Tutor ({G}) waits for Mana Confluence, played on turn 3. Turn 4:
        # Blood Artist off Mana Confluence, the Scepter being out since turn 2.
        self.check(self.made_up(["Gathering Place", "Gathering Place", SCEPTER, "Worldly Tutor", NINE, NINE, NINE],
                                [NINE, NINE, "Mana Confluence", NINE], [ARTIST], "BG"),
                   ready=4, lands=[1, 2, 3, 3, 3])

    def test_08b_a_cub_s_land_creature_makes_its_mana_again(self):
        # Badgermole Cub ({1}{G}), cast on turn 1 off a Swamp and Lotus Petal,
        # makes a land a creature: "Whenever you tap a creature for mana, add
        # an additional {G}." That is the one green there is, from turn 2 on,
        # so it alone pays for Worldly Tutor ({G}) at the end of turn 2. The
        # line is Probe Free and Blood Artist, who comes on turn 3.
        self.check(self.made_up([SWAMP, SWAMP, "Lotus Petal", "Badgermole Cub", "Probe Free", "Worldly Tutor", NINE],
                                [NINE] * 4, [ARTIST], "BG", lines=[line("Probe Free", ARTIST)]),
                   ready=3, lands=[1, 2, 2, 2, 2])

    def test_09_not_cast_while_a_card_takes_the_draw_away(self):
        # Necropotence ({B}{B}{B}) comes on turn 3: "Skip your draw step." The
        # tutor is drawn on turn 4 and never cast.
        self.check(self.made_up([SWAMP, SWAMP, SWAMP, SWAMP, SCEPTER, "Necropotence", NINE], [NINE] * 3 + [VAMPIRIC],
                                [ARTIST]), ready=None)

    def test_10_the_cast_triggers_first_and_the_tutor_chooses_again(self):
        # Vivi comes on turn 3 and Curiosity on turn 4: her ping of 1 and her
        # attack for 3. Mystical Tutor, drawn on turn 4, would take Crackle
        # with Power; its cast makes her ping (1 damage), which draws three
        # cards for Curiosity, Sol Ring and the Scepter among them, so as it
        # resolves it takes Dramatic Reversal, the cheaper line's. Turn 5: Sol
        # Ring's ping 1 and her attack 3: 4 + 1 + 1 + 3 = 9. Mana: three
        # lands, Sol Ring's two and her three counters. Quicksilver Elemental
        # takes five of it, so the line is paid for on turn 6. The Scepter
        # line is assembled on turn 5, the Crackle line never.
        self.check(self.own_deck(
            "chain-ignition",
            ["Island", "Island", "Mountain", "Curiosity", "Quicksilver Elemental", "Force of Will", "Mana Drain"],
            ["Pact of Negation", "Cyclonic Rift", "Lightning Bolt", "Mystical Tutor", "Sol Ring", SCEPTER,
             "Fierce Guardianship", "Force of Negation", "Arcane Denial", "Snap", "Deflecting Swat", "Chaos Warp",
             "Slip Out the Back", "An Offer You Can't Refuse"], 5),
            ready=6, damage=[0, 0, 0, 4, 9], mana=[1, 2, 3, 4, 8],
            assembled={"Quicksilver Crackle": None, "Scepter Reversal Sol Ring": 5})

    def test_10b_the_triggers_draw_the_card_themselves(self):
        # Game 10, but Vivi's ping draws Crackle with Power itself. Its line
        # is complete then, so the tutor is spent for nothing and turn 5 draws
        # the Island that lay next. Turn 5's eight mana: Quicksilver Elemental
        # five, its copy's {U}, and Crackle with Power's {R}{R} at X = 0.
        self.check(self.own_deck(
            "chain-ignition",
            ["Island", "Island", "Mountain", "Curiosity", "Quicksilver Elemental", "Force of Will", "Mana Drain"],
            ["Pact of Negation", "Cyclonic Rift", "Lightning Bolt", "Mystical Tutor", "Sol Ring",
             "Crackle with Power", "Fierce Guardianship", "Island", "Arcane Denial", "Snap", "Deflecting Swat",
             "Chaos Warp", "Slip Out the Back", "An Offer You Can't Refuse"], 5),
            ready=5, lands=[1, 2, 3, 3, 4], assembled={"Quicksilver Crackle": 5})

    def test_10c_the_tutor_is_a_graveyard_card_only_once_it_is_cast(self):
        # Gitaxian Probe (for life) and Opt draw the Mountain and Mystical
        # Tutor on turn 1, and Lotus Petal helps to cast Vivi on turn 2. Her
        # Underworld Breach line then lacks one card: "exile three other
        # cards from your graveyard" for the Petal, with only Opt and the
        # Probe there. At the end of turn 3 that line is not complete, and
        # Crackle with Power completes the Quicksilver Elemental line, so the
        # tutor is cast. Vivi pings (1), and the tutor is the third card:
        # Breach's line is complete, so nothing goes on top and turn 4 draws
        # the Frostboil Snarl that lay next, which enters tapped with no
        # Island or Mountain card to reveal. Three lands and Vivi's one
        # counter pay for Breach {1}{R} and Brain Freeze {1}{U}. Vivi (3)
        # attacks from turn 3: 3, then 3 + 1 + 3.
        self.check(self.own_deck(
            "chain-ignition",
            ["Island", "Gitaxian Probe", "Lotus Petal", "Opt", "Underworld Breach", "Brain Freeze",
             "Quicksilver Elemental"],
            ["Island", "Mountain", "Mystical Tutor", "Force of Will", "Pact of Negation", "Frostboil Snarl"], 4),
            ready=4, lands=[1, 2, 3, 4], mana=[2, 3, 3, 4], damage=[0, 0, 3, 7],
            assembled={"Quicksilver Crackle": None})

    def test_10d_not_cast_only_to_be_a_graveyard_card(self):
        # Game 10c with Force of Negation for Quicksilver Elemental: no card
        # the tutor finds completes a line. Cast, it would be the third card
        # for Breach's line, but it stays in the hand: Vivi neither pings nor
        # grows. Turn 4: three lands untapped, and her attack makes 6.
        self.check(self.own_deck(
            "chain-ignition",
            ["Island", "Gitaxian Probe", "Lotus Petal", "Opt", "Underworld Breach", "Brain Freeze",
             "Force of Negation"],
            ["Island", "Mountain", "Mystical Tutor", "Force of Will", "Pact of Negation", "Frostboil Snarl"], 4),
            lands=[1, 2, 3, 4], mana=[2, 3, 3, 3], damage=[0, 0, 3, 6])

    def test_10e_a_failed_search_is_the_end_step_s_one_tutor(self):
        # Chain Ignition with Enlightened Tutor for Gamble, as if white too.
        # Sol Ring turn 1, Vivi turn 2, Quicksilver Elemental turn 3,
        # Anthropological Mission turn 4. That turn's end: Mystical Tutor is
        # cast for Crackle with Power. Vivi pings, and the Mission's trigger
        # draws Crackle itself and discards it, so the search finds nothing.
        # Enlightened Tutor, which finds the Scepter for Dramatic Reversal
        # and Sol Ring, waits for the end of turn 5: ready on turn 6, not 5.
        # Damage: Vivi 3 from turn 3, the Elemental 5 from turn 4, and a ping
        # each for the Mission and for Mystical Tutor: 3, 12, 21.
        self.check(self.own_deck(
            "chain-ignition",
            ["Island", "Mountain", "Sol Ring", "Quicksilver Elemental", "Dramatic Reversal", "Mystical Tutor",
             ENLIGHTENED],
            ["Pact of Negation", "Mana Confluence", "City of Brass", "Anthropological Mission", "Crackle with Power",
             "Force of Will", "Force of Negation", "Mana Drain"], 5, ("Gamble", ENLIGHTENED), "URW"),
            ready=6, damage=[0, 0, 3, 12, 21], assembled={"Scepter Reversal Sol Ring": 6})

    def test_11_a_combo_line_comes_before_an_assembly_line(self):
        # With Heartless Hidetsugu in the hand, Solphim completes the combo
        # line and any of four cards the assembly line. Solphim. The
        # commander comes on turn 4, Solphim on turn 5, Hidetsugu on turn 6,
        # and he waits a turn.
        self.check(self.own_deck(
            "eternal-agony",
            [SWAMP, SWAMP, "Mountain", "Mountain", "Heartless Hidetsugu", VAMPIRIC, "Infernal Grasp"],
            ["Bedevil", "Mountain", "Terminate", "Blasphemous Act", "Deadly Rollick", "Bolt Bend", "Toxic Deluge"],
            7), ready=7)

    def test_12_the_cast_gains_life_on_the_opponent_s_turn(self):
        # Sol Ring turn 1, Aetherflux Reservoir turn 2, Kwia turn 4, a Lotus
        # from her lifelink on turn 5. Enlightened Tutor's cast gains life by
        # the Reservoir, the first gain of that opponent's turn: a second
        # Lotus. Turn 6: four lands, Sol Ring's two and two Lotuses' six, then
        # casting Heliod gains life again: a third Lotus, 15.
        self.check(self.own_deck(
            "perpetual-bloom",
            ["Forest", "Forest", "Plains", "Plains", "Sol Ring", "Walking Ballista", "Aetherflux Reservoir"],
            ["Swords to Plowshares", "Path to Exile", "Generous Gift", "Teferi's Protection", "Enlightened Tutor",
             "Clever Concealment", "Restoration Magic"], 6), ready=6, mana=[3, 4, 5, 6, 9, 15])

    def test_12b_the_land_that_pays_gives_an_opponent_a_creature(self):
        # Sol Ring turn 1, Utopia Sprawl and Soul Warden turn 2, Kwia turn 3:
        # "Whenever another creature enters, you gain 1 life" (Soul Warden), a
        # first Lotus; her lifelink makes the second on
        # turn 4. At the end of turn 4 Forbidden Orchard's {T} mana alone pays
        # Enlightened Tutor's {W}: "target opponent creates a 1/1 colorless
        # Spirit creature token", which Soul Warden sees, a third Lotus. Turn
        # 5: three lands, Sol Ring's two and Utopia Sprawl's one make six,
        # three Lotuses nine and the fourth, off her lifelink, three: 18.
        # Heliod (3), Walking Ballista at X = 2 (4) and {1}{W}: ready.
        self.check(self.own_deck(
            "perpetual-bloom",
            ["Forest", "Forest", "Sol Ring", "Utopia Sprawl", "Soul Warden", "Walking Ballista",
             "Enlightened Tutor"],
            ["Swords to Plowshares", "Path to Exile", "Forbidden Orchard", "Generous Gift", "Teferi's Protection",
             "Clever Concealment"], 5), ready=5, lands=[1, 2, 3, 3, 3], mana=[3, 5, 9, 12, 18])

    def test_12c_mana_that_taps_no_permanent_does_not_pay(self):
        # Utopia Sprawl, cast on turn 1, makes its mana only as the Forest it
        # enchants is tapped ("Whenever enchanted Forest is tapped for
        # mana"). Beside two Forests that is the one {W}, and it pays for no
        # tutor at an end step: the tutor waits for turn 3's Plains. Heliod
        # (3) comes on turn 4 and attacks on turn 5. Paid off the Sprawl at
        # the end of turn 1, he would attack from turn 3.
        self.check(self.own_deck(
            "perpetual-bloom",
            ["Forest", "Forest", "Utopia Sprawl", "Walking Ballista", "Enlightened Tutor", "Swords to Plowshares",
             "Path to Exile"],
            ["Generous Gift", "Teferi's Protection", "Plains", "Clever Concealment", "Restoration Magic"], 5),
            lands=[1, 2, 3, 3, 3], damage=[0, 0, 0, 0, 3])

    def test_13_a_commander_still_in_the_command_zone_counts(self):
        # Ashnod's Altar in the hand, Atla Palani ({1}{R}{G}{W}) not cast yet:
        # Thornbite Staff completes her line at the end of turn 1. Staff turn
        # 2, Altar turn 3, Atla turn 4 (a Shaman: the Staff attaches as she
        # enters); she waits a turn.
        self.check(self.own_deck(
            "broodfire-hatchery",
            ["Plains", "Plains", "Forest", "Mountain", "Ashnod's Altar", "Enlightened Tutor", "Maskwood Nexus"],
            ["Path to Exile", "Forest", "Mountain", "Krosan Grip", "Force of Vigor", "Beast Within",
             "Flawless Maneuver"], 6), ready=5)

    def test_14_not_cast_once_a_combo_line_is_complete(self):
        # The Scepter + Probe Nine is complete in the hand (11 mana, never
        # paid here), so the tutor is not cast for Blood Artist's line.
        self.check(self.made_up([SWAMP, SWAMP, SWAMP, SCEPTER, VAMPIRIC, NINE, NINE], [NINE] * 4, [ARTIST],
                                lines=[line(SCEPTER, ARTIST), line(SCEPTER, NINE)]), ready=None)

    def test_15_a_complete_assembly_line_does_not_stop_a_combo_line_s_search(self):
        # Hidetsugu + Bloodletter fills the assembly line from the first; the
        # combo line lacks Solphim, and Hidetsugu would wait a turn. The tutor
        # takes Solphim at the end of turn 1. Two Swamps never cast
        # Bloodletter ({1}{B}{B}{B}). The commander (4, flying: 5) attacks
        # from turn 5, Solphim (4) from turn 6, Hidetsugu (5) on turn 7: 5,
        # 5 + 9, 14 + 14. Without Solphim, Hidetsugu would come on turn 5.
        self.check(self.own_deck(
            "eternal-agony",
            [SWAMP, SWAMP, "Mountain", "Mountain", "Heartless Hidetsugu", VAMPIRIC, "Bloodletter of Aclazotz"],
            ["Bedevil", "Mountain", "Terminate", "Blasphemous Act", "Deadly Rollick", "Bolt Bend", "Toxic Deluge"],
            7), ready=7, damage=[0, 0, 0, 0, 5, 14, 28])

    def test_16_between_assembly_cards_a_combo_piece_comes_first(self):
        # Maskwood Nexus in the hand: each of three outlets completes that
        # assembly line, Goblin Bombardment (2) the cheapest. Ashnod's Altar
        # (3) is a combo piece too. Drawn on turn 2, cast on turn 3; the Staff
        # drawn on turn 3, cast on turn 4; the Mountain of turn 5 casts Atla.
        self.check(self.own_deck(
            "broodfire-hatchery",
            ["Command Tower", "Battlefield Forge", "Brushland", "Maskwood Nexus", "Enlightened Tutor",
             "Path to Exile", "Swords to Plowshares"],
            ["Krosan Grip", "Thornbite Staff", "Force of Vigor", "Mountain", "Beast Within", "Flawless Maneuver",
             "Deflecting Swat"], 6), ready=6, lands=[1, 2, 3, 3, 4, 4])

    def test_17_the_opponents_turns_still_read_our_permanents_untapped(self):
        # No tutor. Heliod (3) comes on turn 3 and attacks from turn 4,
        # Sunscorch Regent (5, flying: 6) on turn 5. Each opponent's spell
        # puts a counter on the Regent and gains life, and Heliod's counter
        # goes to the strongest creature that could attack. Turn 6: 3 + 6 + 3
        # + 3 = 15, 21 in all. As that turn ends the Regent lies tapped and
        # Llanowar Elves untapped; the Regent still gets Heliod's counters.
        # Turn 7: the Elves' mana casts Kwia; 3 + 12 + 3 + 3 = 21, 42 in all.
        # Read tapped, the Regent would lose three of them to the Elves: 39.
        self.check(self.own_deck(
            "perpetual-bloom",
            ["Forest", "Plains", "Brushland", "Command Tower", "Heliod, Sun-Crowned", "Sunscorch Regent",
             "Swords to Plowshares"],
            ["Path to Exile", "Generous Gift", "Teferi's Protection", "Clever Concealment", "Mana Confluence",
             "Llanowar Elves", "Vigorbloom Charm"], 7), damage=[0, 0, 0, 3, 6, 21, 42])


class TopTutorFleetTests(unittest.TestCase):
    """What a played game cannot reach: the decks the rule covers and
    refuses."""

    # Written by hand from each deck's tags, lines and the cards' texts: the
    # instants that put a card on top of the library, with the cards of the
    # deck's lines each can find. Mystical Tutor: an instant or sorcery.
    # Enlightened Tutor: an artifact or enchantment. Worldly Tutor: a
    # creature. Vampiric Tutor: any card.
    TOP_TUTORS = {
        "anvil-chorus": {"Enlightened Tutor": {"Cathars' Crusade"}},
        "broodfire-hatchery": {"Enlightened Tutor": {
            "Thornbite Staff", "Ashnod's Altar", "Maskwood Nexus", "Phyrexian Altar", "Goblin Bombardment"}},
        "chain-ignition": {"Mystical Tutor": {"Crackle with Power", "Dramatic Reversal", "Brain Freeze"}},
        "eternal-agony": {VAMPIRIC: {
            "Heartless Hidetsugu", "Solphim, Mayhem Dominus", "Twinflame Tyrant", "Bloodletter of Aclazotz",
            "Wound Reflection"}},
        "perpetual-bloom": {"Enlightened Tutor": {
            "Heliod, Sun-Crowned", "Walking Ballista", "Aetherflux Reservoir", "Case of the Uneaten Feast"}},
        "stampede-acres": {"Worldly Tutor": {"Scurry Oak", "Rosie Cotton of South Lane"}},
        "the-white-forge": {"Enlightened Tutor": {
            "Heliod, Sun-Crowned", "Walking Ballista", "Krark-Clan Ironworks", "Nim Deathmantle",
            "Myr Battlesphere"}},
    }

    def contexts(self):
        for deck_id in exporter.DECKS:
            yield deck_id, *helpers.SubstituteFleetTests().deck_context(deck_id)

    def test_the_decks_and_cards_the_rule_covers(self):
        found = {deck_id: context["topTutors"] for deck_id, _, context in self.contexts()}
        self.assertEqual({deck_id: tutors for deck_id, tutors in found.items() if tutors}, self.TOP_TUTORS)

    def test_every_card_that_takes_the_draw_away_is_in_the_table(self):
        # In the decks the rule covers, by the wordings of the two known.
        wordings = ("skip your draw step", "at the beginning of your upkeep, exile the top card")
        found = {entry["name"] for deck_id, deck, _ in self.contexts() if deck_id in self.TOP_TUTORS
                 for entry in [*deck["decklist"], {"name": deck["commander"]}]
                 if any(words in FLEET_METADATA[entry["name"]]["oracle_text"].lower() for words in wordings)}
        self.assertEqual(found, set(exporter.DRAW_STOPPERS))

    def test_a_deck_with_an_engine_such_a_cast_would_trigger_is_refused(self):
        # One made-up deck per engine table; with the tutor tagged to the
        # hand instead, which the rule does not cover, each is accepted.
        names = [SWAMP, SCEPTER, ARTIST, VAMPIRIC]
        metadata = {name: metadata_of(name) for name in [*names, "Probe Boss"]}
        deck = made_up_deck(names, [line(SCEPTER, ARTIST)])
        to_hand = {**deck, "decklist": [
            dict(entry, tutor_mode="to_hand") if entry["name"] == VAMPIRIC else entry for entry in deck["decklist"]]}
        for table in ("COMMANDER_CASCADE", "COMMANDER_COPY_ENGINE", "COMMANDER_TOKEN_ENGINE", "AMASS_ARMY_ENGINE"):
            with self.subTest(table), patch.dict(getattr(exporter, table), {"synthetic": {}}):
                with self.assertRaisesRegex(ValueError, f"^synthetic: {VAMPIRIC} .*{table}$"):
                    helpers.made_up_context(names, deck, metadata, "Probe Boss", ["B"], "synthetic")
                helpers.made_up_context(names, to_hand, metadata, "Probe Boss", ["B"], "synthetic")


if __name__ == "__main__":
    unittest.main()
