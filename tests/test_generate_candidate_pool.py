import contextlib
import importlib
import io
import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock


candidate_pool = importlib.import_module("scripts.generate_candidate_pool")


def write_game_changers(path, names=()):
    """Write a valid Game Changers file (bracket_lib.load_game_changers): `names`
    in disruption, and in each category a placeholder name no fixture card has."""
    categories = {key: [f"Placeholder {key}"] for key in candidate_pool.bracket_lib.CATEGORIES}
    categories["disruption"] += list(names)
    path.write_text(json.dumps({"categories": categories}))


class CandidatePoolScoringTests(unittest.TestCase):
    def _group_slug_archetype(self):
        return candidate_pool.compile_archetype(
            {
                "name": "Group Slug / Punisher",
                "oracle_patterns": [
                    "deals? \\d+ damage",
                    "each opponent loses \\d+ life",
                ],
                "type_constraints": [],
                "staples": [],
                "anti_patterns": [],
            }
        )

    def _base_context(self, asymmetric_only=False):
        return {
            "archetype_ids": {"group-slug"},
            "archetype_counts": {"Group Slug / Punisher": 0},
            "asymmetric_only": asymmetric_only,
            "creature_count": 30,
            "sac_outlet_count": 4,
        }

    def test_saturated_archetype_reduces_density_breakdown(self):
        archetype = candidate_pool.compile_archetype(
            {
                "name": "Amass / Army Tokens",
                "oracle_patterns": ["\\bamass\\b", "army you control"],
                "type_constraints": [],
                "staples": [],
                "anti_patterns": [],
            }
        )
        card = {
            "name": "Test Amass Card",
            "cmc": 3,
            "type_line": "Sorcery",
            "oracle_text": "Amass Orcs 2. Army you control gains menace until end of turn.",
        }

        score, breakdown, matched = candidate_pool.score_card(
            card,
            [archetype],
            deck_avg_cmc=3,
            decklist_names=set(),
            owned=None,
            game_changers=set(),
            bracket=4,
            context={
                "archetype_ids": {"amass-armies"},
                "archetype_counts": {"Amass / Army Tokens": 16},
                "asymmetric_only": False,
                "creature_count": 30,
                "sac_outlet_count": 4,
            },
        )

        self.assertGreater(score, 0)
        self.assertEqual(matched, ["Amass / Army Tokens"])
        self.assertEqual(breakdown["density_raw"], 40.0)
        self.assertEqual(breakdown["density"], 20.0)
        self.assertEqual(breakdown["saturation_penalty"], 20.0)

    def test_amass_token_entry_mismatch_adds_visible_penalty(self):
        archetype = candidate_pool.compile_archetype(
            {
                "name": "Tokens / Go Wide",
                "oracle_patterns": ["create (?:a |\\d+|x|that many)[^.]*token"],
                "type_constraints": [],
                "staples": [],
                "anti_patterns": [],
            }
        )
        card = {
            "name": "Redoubled Stormsinger",
            "cmc": 3,
            "type_line": "Creature — Orc Wizard",
            "oracle_text": (
                "Whenever this creature attacks, for each creature token you control "
                "that entered this turn, create a tapped and attacking token that's a copy "
                "of that token."
            ),
        }

        _score, breakdown, _matched = candidate_pool.score_card(
            card,
            [archetype],
            deck_avg_cmc=3,
            decklist_names=set(),
            owned=None,
            game_changers=set(),
            bracket=4,
            context={
                "archetype_ids": {"amass-orcs", "amass-armies"},
                "archetype_counts": {"Tokens / Go Wide": 10},
                "asymmetric_only": False,
                "creature_count": 20,
                "sac_outlet_count": 0,
            },
        )

        self.assertEqual(breakdown["anti_synergy_penalty"], 12.0)
        self.assertEqual(
            breakdown["anti_synergy_flags"],
            [{"name": "amass-token-entry-mismatch", "penalty": 12.0}],
        )

    def test_asymmetric_only_penalizes_symmetric_punisher_templates(self):
        card = {
            "name": "Test Ankh",
            "cmc": 2,
            "type_line": "Artifact",
            "oracle_text": (
                "Whenever a land enters the battlefield, Test Ankh deals 2 damage "
                "to that land's controller."
            ),
        }

        score, breakdown, _matched = candidate_pool.score_card(
            card,
            [self._group_slug_archetype()],
            deck_avg_cmc=2,
            decklist_names=set(),
            owned=None,
            game_changers=set(),
            bracket=4,
            context=self._base_context(asymmetric_only=True),
        )

        self.assertAlmostEqual(score, 30.3)
        self.assertEqual(breakdown["anti_synergy_multiplier"], 0.55)
        self.assertEqual(
            breakdown["anti_synergy_flags"],
            [
                {
                    "name": "symmetric-effect-in-asymmetric-only",
                    "multiplier": 0.55,
                    "penalty": 24.7,
                }
            ],
        )

    def test_asymmetric_only_leaves_asymmetric_punishers_unaffected(self):
        card = {
            "name": "Test Drain",
            "cmc": 2,
            "type_line": "Enchantment",
            "oracle_text": "At the beginning of your upkeep, each opponent loses 2 life.",
        }

        _score, breakdown, _matched = candidate_pool.score_card(
            card,
            [self._group_slug_archetype()],
            deck_avg_cmc=2,
            decklist_names=set(),
            owned=None,
            game_changers=set(),
            bracket=4,
            context=self._base_context(asymmetric_only=True),
        )

        self.assertNotIn("anti_synergy_penalty", breakdown)
        self.assertNotIn("anti_synergy_flags", breakdown)

    def test_symmetric_punisher_is_unaffected_without_asymmetric_only(self):
        card = {
            "name": "Test Vortex",
            "cmc": 3,
            "type_line": "Enchantment",
            "oracle_text": (
                "At the beginning of each player's upkeep, Test Vortex deals 2 damage "
                "to that player."
            ),
        }

        flagged_score, _flagged_breakdown, _matched = candidate_pool.score_card(
            card,
            [self._group_slug_archetype()],
            deck_avg_cmc=3,
            decklist_names=set(),
            owned=None,
            game_changers=set(),
            bracket=4,
            context=self._base_context(asymmetric_only=True),
        )
        unflagged_score, unflagged_breakdown, _matched = candidate_pool.score_card(
            card,
            [self._group_slug_archetype()],
            deck_avg_cmc=3,
            decklist_names=set(),
            owned=None,
            game_changers=set(),
            bracket=4,
            context=self._base_context(asymmetric_only=False),
        )

        self.assertLess(flagged_score, unflagged_score)
        self.assertNotIn("anti_synergy_penalty", unflagged_breakdown)
        self.assertNotIn("anti_synergy_flags", unflagged_breakdown)

    def test_asymmetric_only_penalizes_global_lifegain_locks(self):
        card = {
            "name": "Test Ferocidon",
            "cmc": 3,
            "type_line": "Creature — Dinosaur",
            "oracle_text": (
                "Players can't gain life. Whenever another creature enters, "
                "this creature deals 1 damage to that creature's controller."
            ),
        }

        _score, breakdown, _matched = candidate_pool.score_card(
            card,
            [self._group_slug_archetype()],
            deck_avg_cmc=3,
            decklist_names=set(),
            owned=None,
            game_changers=set(),
            bracket=4,
            context=self._base_context(asymmetric_only=True),
        )

        self.assertEqual(
            breakdown["anti_synergy_flags"][0]["name"],
            "symmetric-effect-in-asymmetric-only",
        )


class OrderedArchetypeWeightingTests(unittest.TestCase):
    def _archetypes(self):
        infect = candidate_pool.compile_archetype(
            {
                "name": "Infect / Poison",
                "oracle_patterns": ["\\binfect\\b", "poison counter"],
                "type_constraints": [],
                "staples": [],
                "anti_patterns": [],
            }
        )
        plus_one = candidate_pool.compile_archetype(
            {
                "name": "Plus-One Counters",
                "oracle_patterns": ["\\+1/\\+1 counter"],
                "type_constraints": [],
                "staples": [],
                "anti_patterns": [],
            }
        )
        return infect, plus_one

    def _context(self, ids):
        return {
            "archetype_ids": set(ids),
            "archetype_counts": {"Infect / Poison": 0, "Plus-One Counters": 0},
            "asymmetric_only": False,
            "creature_count": 30,
            "sac_outlet_count": 0,
        }

    def test_plus_one_counter_card_scores_lower_when_infect_is_position_one(self):
        infect, plus_one = self._archetypes()
        card = {
            "name": "Generic +1/+1 Doubler",
            "cmc": 3,
            "type_line": "Enchantment",
            "oracle_text": "If one or more +1/+1 counters would be put on a creature, twice that many +1/+1 counters are put on it instead.",
        }

        # Deck A: [infect-poison, plus-one-counters] — +1/+1 archetype is position 2 (0.5x)
        weights_a = candidate_pool.build_position_weights([infect, plus_one])
        score_a, bd_a, _ = candidate_pool.score_card(
            card, [infect, plus_one], deck_avg_cmc=3,
            decklist_names=set(), owned=None, game_changers=set(), bracket=4,
            context=self._context({"infect-poison", "plus-one-counters"}),
            position_weights=weights_a,
        )

        # Deck B: [plus-one-counters, infect-poison] — +1/+1 archetype is position 1 (1.0x)
        weights_b = candidate_pool.build_position_weights([plus_one, infect])
        score_b, bd_b, _ = candidate_pool.score_card(
            card, [plus_one, infect], deck_avg_cmc=3,
            decklist_names=set(), owned=None, game_changers=set(), bracket=4,
            context=self._context({"plus-one-counters", "infect-poison"}),
            position_weights=weights_b,
        )

        self.assertLess(score_a, score_b)
        self.assertEqual(bd_a["archetype_position_weights"], {"Plus-One Counters": 0.5})
        self.assertNotIn("archetype_position_weights", bd_b)

    def test_position_weights_helper_decays_with_index(self):
        self.assertEqual(candidate_pool.archetype_position_weight(0), 1.0)
        self.assertEqual(candidate_pool.archetype_position_weight(1), 0.5)
        self.assertEqual(candidate_pool.archetype_position_weight(2), 0.25)
        self.assertEqual(candidate_pool.archetype_position_weight(7), 0.25)


class QualityAwareRoleSaturationTests(unittest.TestCase):
    def _archetype(self):
        return candidate_pool.compile_archetype(
            {
                "name": "Ramp / Big Mana",
                "oracle_patterns": ["add \\{[cwubrg]\\}", "search your library for[^.]*land"],
                "type_constraints": [],
                "staples": [],
                "anti_patterns": [],
            }
        )

    def _context(self):
        return {
            "archetype_ids": {"ramp-big-mana"},
            "archetype_counts": {"Ramp / Big Mana": 0},
            "asymmetric_only": False,
            "creature_count": 30,
            "sac_outlet_count": 0,
        }

    def _ramp_card(self):
        return {
            "name": "Mediocre Rock",
            "cmc": 4,
            "type_line": "Artifact",
            "oracle_text": "{T}: Add {C}.",
            "color_identity": [],
        }

    def test_strong_roster_demotes_low_score_same_role_candidate(self):
        archetype = self._archetype()
        card = self._ramp_card()

        weights = candidate_pool.build_position_weights([archetype])
        # Score the card once to learn its un-demoted score.
        baseline, _bd, _m = candidate_pool.score_card(
            card, [archetype], deck_avg_cmc=4,
            decklist_names=set(), owned=None, game_changers=set(), bracket=4,
            context=self._context(),
            position_weights=weights,
            role_pool=None,
        )
        self.assertGreater(baseline, 0)

        # Strong roster: many ramp cards already, median above the candidate's score.
        strong_pool = {"ramp": {"count": 12, "median": baseline + 20.0}}
        demoted_score, demoted_bd, _ = candidate_pool.score_card(
            card, [archetype], deck_avg_cmc=4,
            decklist_names=set(), owned=None, game_changers=set(), bracket=4,
            context=self._context(),
            position_weights=weights,
            role_pool=strong_pool,
        )
        self.assertLess(demoted_score, baseline)
        self.assertIn("redundancy_below_roster_median", demoted_bd)
        self.assertEqual(demoted_bd["redundancy_below_roster_median"]["role"], "ramp")
        self.assertEqual(
            demoted_bd["redundancy_below_roster_median"]["multiplier"],
            candidate_pool.ROLE_REDUNDANCY_FLOOR,
        )

    def test_weak_roster_does_not_demote(self):
        archetype = self._archetype()
        card = self._ramp_card()
        weights = candidate_pool.build_position_weights([archetype])

        weak_pool = {"ramp": {"count": 3, "median": 80.0}}
        score, breakdown, _ = candidate_pool.score_card(
            card, [archetype], deck_avg_cmc=4,
            decklist_names=set(), owned=None, game_changers=set(), bracket=4,
            context=self._context(),
            position_weights=weights,
            role_pool=weak_pool,
        )
        self.assertNotIn("redundancy_below_roster_median", breakdown)

    def test_above_median_candidate_not_demoted_in_saturated_bucket(self):
        archetype = self._archetype()
        card = self._ramp_card()
        weights = candidate_pool.build_position_weights([archetype])

        # Saturated count, but median below candidate score → no demote.
        rich_pool = {"ramp": {"count": 12, "median": 1.0}}
        score, breakdown, _ = candidate_pool.score_card(
            card, [archetype], deck_avg_cmc=4,
            decklist_names=set(), owned=None, game_changers=set(), bracket=4,
            context=self._context(),
            position_weights=weights,
            role_pool=rich_pool,
        )
        self.assertNotIn("redundancy_below_roster_median", breakdown)

    def test_knobs_are_off_by_default_for_unflagged_decks(self):
        """No position_weights and no role_pool ⇒ identical behavior to pre-P10."""
        archetype = self._archetype()
        card = self._ramp_card()

        score_default, breakdown_default, _ = candidate_pool.score_card(
            card, [archetype], deck_avg_cmc=4,
            decklist_names=set(), owned=None, game_changers=set(), bracket=4,
            context=self._context(),
        )
        self.assertNotIn("archetype_position_weights", breakdown_default)
        self.assertNotIn("redundancy_below_roster_median", breakdown_default)
        self.assertGreater(score_default, 0)


class EdhrecInclusionBoostTests(unittest.TestCase):
    """DEC-410: manually recorded EDHREC inclusion rates boost candidate scores."""

    def _archetype(self):
        return candidate_pool.compile_archetype(
            {
                "name": "Voltron",
                "oracle_patterns": ["equip\\b", "attached creature"],
                "type_constraints": [],
                "staples": [],
                "anti_patterns": [],
            }
        )

    def _context(self):
        return {
            "archetype_ids": {"voltron"},
            "archetype_counts": {"Voltron": 0},
            "asymmetric_only": False,
            "creature_count": 30,
            "sac_outlet_count": 4,
        }

    def _equipment_card(self, name="Test Blade"):
        return {
            "name": name,
            "cmc": 3,
            "type_line": "Artifact — Equipment",
            "oracle_text": "Equipped creature gets +3/+1. Equip {2}",
        }

    def _score(self, card, owned=None, edhrec_rates=None):
        """`owned=None` scores the published pool; a set scores the private ranking."""
        return candidate_pool.score_card(
            card,
            [self._archetype()],
            deck_avg_cmc=3,
            decklist_names=set(),
            owned=owned,
            game_changers=set(),
            bracket=4,
            context=self._context(),
            edhrec_rates=edhrec_rates,
        )

    def test_no_rates_leaves_score_and_breakdown_unchanged(self):
        card = self._equipment_card()
        base_score, base_bd, _ = self._score(card)
        none_score, none_bd, _ = self._score(card, edhrec_rates={})
        self.assertEqual(base_score, none_score)
        self.assertNotIn("edhrec", base_bd)
        self.assertNotIn("edhrec", none_bd)

    def test_rate_adds_scaled_boost_and_breakdown(self):
        card = self._equipment_card()
        base_score, _bd, _ = self._score(card)
        boosted_score, boosted_bd, _ = self._score(card, edhrec_rates={"Test Blade": 43})
        self.assertAlmostEqual(boosted_score - base_score, 17.2, places=1)
        self.assertEqual(boosted_bd["edhrec"], 17.2)
        self.assertEqual(boosted_bd["edhrec_rate"], 43)

    def test_boost_caps_at_max_above_saturation_rate(self):
        card = self._equipment_card()
        base_score, _bd, _ = self._score(card)
        capped_score, capped_bd, _ = self._score(card, edhrec_rates={"Test Blade": 85})
        self.assertAlmostEqual(capped_score - base_score, candidate_pool.EDHREC_MAX, places=1)
        self.assertEqual(capped_bd["edhrec"], candidate_pool.EDHREC_MAX)

    def test_forty_percent_unowned_outranks_marginal_owned_filler(self):
        """In the private ranking, 40% on EDHREC (+16) beats owned (+15)."""
        popular_unowned = self._equipment_card("Popular Blade")
        owned_filler = self._equipment_card("Owned Filler")
        owned = {"Owned Filler"}
        unowned_score, _b1, _m1 = self._score(
            popular_unowned, owned=owned, edhrec_rates={"Popular Blade": 40}
        )
        owned_score, owned_bd, _m2 = self._score(
            owned_filler, owned=owned, edhrec_rates={"Popular Blade": 40}
        )
        self.assertEqual(owned_bd["owned"], 15.0)
        self.assertGreater(unowned_score, owned_score)

    def test_published_score_has_no_ownership_term(self):
        """The 15 exists only in the private ranking: the published score of an
        owned card is its private score minus 15, and its breakdown has no key."""
        card = self._equipment_card("Owned Filler")
        public_score, public_bd, _ = self._score(card)
        private_score, private_bd, _ = self._score(card, owned={"Owned Filler"})
        self.assertNotIn("owned", public_bd)
        self.assertEqual(private_bd["owned"], 15.0)
        self.assertAlmostEqual(private_score - public_score, 15.0, places=1)

    def test_dfc_rate_lookup_falls_back_to_front_face(self):
        rate = candidate_pool.edhrec_rate_for(
            "Grave Researcher // Reanimate", {"Grave Researcher": 31}
        )
        self.assertEqual(rate, 31)
        self.assertIsNone(candidate_pool.edhrec_rate_for("Sol Ring", {"Other": 10}))
        self.assertIsNone(candidate_pool.edhrec_rate_for("Sol Ring", None))


class MultiplayerScalingBoostTests(unittest.TestCase):
    """DEC-477: flat tiebreaker boost for opponent-scaled trigger templates."""

    def _archetype(self):
        return candidate_pool.compile_archetype(
            {
                "name": "Group Slug",
                "oracle_patterns": ["loses? \\d+ life", "gain \\d+ life"],
                "type_constraints": [],
                "staples": [],
                "anti_patterns": [],
            }
        )

    def _card(self, name, oracle_text):
        return {
            "name": name,
            "cmc": 2,
            "type_line": "Enchantment",
            "oracle_text": oracle_text,
        }

    def _score(self, card):
        return candidate_pool.score_card(
            card,
            [self._archetype()],
            deck_avg_cmc=3,
            decklist_names=set(),
            owned=None,
            game_changers=set(),
            bracket=4,
        )

    def test_opponent_scaled_trigger_gets_flat_boost(self):
        plain = self._card("Plain Drain", "When this enchantment enters, you gain 2 life.")
        scaled = self._card(
            "Consuls Class",
            "Whenever a creature an opponent controls enters, you gain 1 life.",
        )
        plain_score, plain_bd, _ = self._score(plain)
        scaled_score, scaled_bd, _ = self._score(scaled)
        self.assertEqual(
            scaled_bd["multiplayer_scaled"], candidate_pool.MULTIPLAYER_SCALED_BOOST
        )
        self.assertNotIn("multiplayer_scaled", plain_bd)
        self.assertAlmostEqual(
            scaled_score - plain_score, candidate_pool.MULTIPLAYER_SCALED_BOOST, places=1
        )

    def test_templates_match_and_symmetric_variants_do_not(self):
        rx = candidate_pool.MULTIPLAYER_SCALED_TRIGGER
        for text in (
            "each opponent loses 2 life.",
            "at the beginning of each opponent's upkeep, that player mills a card.",
            "whenever an opponent casts a noncreature spell, draw a card.",
            "whenever a creature enters under an opponent's control, you gain 1 life.",
            "whenever a creature you don't control dies, draw a card.",
            "whenever a creature dies during an opponent's turn, draw a card.",
        ):
            self.assertTrue(rx.search(text), text)
        for text in (
            "at the beginning of each player's upkeep, that player loses 1 life.",
            "each opponent and you each sacrifice a creature.",
            "whenever this creature attacks, gain control of target creature an opponent controls.",
            "destroy target creature an opponent controls.",
        ):
            self.assertFalse(rx.search(text), text)

    def test_boost_stays_a_tiebreaker(self):
        self.assertLess(candidate_pool.MULTIPLAYER_SCALED_BOOST, 15.0)  # owned, private ranking
        self.assertLess(candidate_pool.MULTIPLAYER_SCALED_BOOST, candidate_pool.EDHREC_MAX)
        self.assertLessEqual(candidate_pool.MULTIPLAYER_SCALED_BOOST, 40.0 / 8.0)  # density/8


class DecklistExclusionNormalizationTests(unittest.TestCase):
    """DEC-386: mirror indexes DFCs as 'Front // Back'; decklists use front-face names."""

    def _archetype(self):
        return candidate_pool.compile_archetype(
            {
                "name": "Reanimator",
                "oracle_patterns": ["return [^.]*creature card[^.]*graveyard[^.]*battlefield"],
                "type_constraints": [],
                "staples": [],
                "anti_patterns": [],
            }
        )

    def _dfc_card(self):
        return {
            "name": "Grave Researcher // Reanimate",
            "cmc": 3,
            "type_line": "Creature — Human Wizard // Sorcery",
            "card_faces": [
                {
                    "name": "Grave Researcher",
                    "type_line": "Creature — Human Wizard",
                    "oracle_text": "When this creature enters, mill three cards.",
                },
                {
                    "name": "Reanimate",
                    "type_line": "Sorcery",
                    "oracle_text": (
                        "Return target creature card from your graveyard to the battlefield."
                    ),
                },
            ],
        }

    def _score(self, decklist_names):
        return candidate_pool.score_card(
            self._dfc_card(),
            [self._archetype()],
            deck_avg_cmc=3,
            decklist_names=decklist_names,
            owned=None,
            game_changers=set(),
            bracket=4,
            context={
                "archetype_ids": {"reanimator"},
                "archetype_counts": {"Reanimator": 0},
                "asymmetric_only": False,
                "creature_count": 30,
                "sac_outlet_count": 4,
            },
        )

    def test_front_face_strips_back_face(self):
        self.assertEqual(
            candidate_pool.front_face("Grave Researcher // Reanimate"), "Grave Researcher"
        )
        self.assertEqual(candidate_pool.front_face("Sol Ring"), "Sol Ring")

    def test_dfc_scores_normally_when_not_in_decklist(self):
        score, breakdown, _ = self._score(decklist_names=set())
        self.assertGreater(score, 5.0)
        self.assertFalse(breakdown["decklist_demoted"])

    def test_dfc_demoted_when_front_face_name_in_decklist(self):
        score, breakdown, _ = self._score(decklist_names={"Grave Researcher"})
        self.assertLessEqual(score, 5.0)
        self.assertTrue(breakdown["decklist_demoted"])


class PerArchetypeTypeConstraintTests(unittest.TestCase):
    """DEC-990: type_constraints gate their own archetype, not the whole deck."""

    def _archetypes(self):
        flicker = candidate_pool.compile_archetype(
            {
                "name": "ETB Value / Flicker",
                "oracle_patterns": ["exile [^.]*then return.*?to the battlefield", "when [^.]*enters"],
                "type_constraints": [],
                "staples": [],
                "anti_patterns": [],
            }
        )
        changeling = candidate_pool.compile_archetype(
            {
                "name": "Changeling Omnitype Tribal",
                "oracle_patterns": ["changeling", "of the chosen type"],
                "type_constraints": ["Creature — Shapeshifter"],
                "staples": [],
                "anti_patterns": [],
            }
        )
        return [flicker, changeling]

    def _score(self, card, archetypes):
        return candidate_pool.score_card(
            card,
            archetypes,
            deck_avg_cmc=3,
            decklist_names=set(),
            owned=None,
            game_changers=set(),
            bracket=4,
            context={
                "archetype_ids": {"etb-flicker", "changeling-omnitype-tribal"},
                "archetype_counts": {},
                "asymmetric_only": False,
                "creature_count": 30,
                "sac_outlet_count": 0,
            },
        )

    def test_off_type_card_still_hits_unconstrained_archetype(self):
        card = {
            "name": "Flickering Hound",
            "cmc": 4,
            "type_line": "Creature — Dog",
            "oracle_text": (
                "Whenever you cast a creature spell, exile up to one other target creature "
                "you control, then return that card to the battlefield under its owner's control."
            ),
        }
        score, breakdown, matched = self._score(card, self._archetypes())
        self.assertGreater(score, 0)
        self.assertNotIn("disqualified", breakdown)
        self.assertEqual(matched, ["ETB Value / Flicker"])

    def test_on_type_card_keeps_constrained_archetype_hit(self):
        card = {
            "name": "Test Changeling Blinker",
            "cmc": 3,
            "type_line": "Creature — Shapeshifter",
            "oracle_text": (
                "Changeling\nWhen this creature enters, exile another target creature you control, "
                "then return it to the battlefield."
            ),
        }
        score, _breakdown, matched = self._score(card, self._archetypes())
        self.assertGreater(score, 0)
        self.assertCountEqual(matched, ["ETB Value / Flicker", "Changeling Omnitype Tribal"])

    def test_off_type_card_gets_no_constrained_archetype_hit(self):
        card = {
            "name": "Test Chosen-Type Lord",
            "cmc": 3,
            "type_line": "Creature — Human",
            "oracle_text": "Creatures you control of the chosen type get +1/+1.",
        }
        score, breakdown, matched = self._score(card, self._archetypes())
        self.assertEqual(score, 0.0)
        self.assertEqual(breakdown, {"disqualified": "no archetype match"})
        self.assertEqual(matched, [])


class LandsMatterPlaybookTests(unittest.TestCase):
    """Owner-approved 2026-12-08: the live `lands-matter` entry admits cards that sacrifice
    your lands, return or put land cards from a graveyard, play lands from your graveyard, or
    trigger on your lands going to a graveyard. It keeps out land sacrifice that another player
    makes or chooses, sacrifices inside quotes, exiling a land card from your graveyard, and
    land-play bans on every player. Each QUALIFY card matches one of the entry's patterns and
    no other (Long Feng, Grand Secretariat: see its test), so breaking the wording named beside
    it drops the card from the pool; each STAY_OUT card would enter the pool only if the guard
    named beside it broke. Oracle text is the Scryfall mirror's of 2026-12-08."""

    DECK_ID = "lands-matter-test-deck"
    ARCHETYPE = "Lands Matter / Landfall"
    QUALIFY = {
        # return ... land cards from your graveyard
        "Splendid Reclamation": (
            "Sorcery", 4, ["G"],
            "Return all land cards from your graveyard to the battlefield tapped.",
        ),
        # return target land card (singular)
        "Cartographer": (
            "Creature — Human", 3, ["G"],
            "When this creature enters, you may return target land card from your graveyard to your "
            "hand.",
        ),
        # put ... land card from a graveyard
        "Restore": (
            "Sorcery", 2, ["G"],
            "Put target land card from a graveyard onto the battlefield under your control.",
        ),
        # from your hand or graveyard
        "Dread Tiller": (
            "Artifact Creature — Scarecrow", 3, ["B", "G"],
            "When this creature enters, put a -1/-1 counter on target creature.\nWhenever a creature "
            "with a -1/-1 counter on it dies, you may put a land card from your hand or graveyard "
            "onto the battlefield tapped.",
        ),
        # from your hand and/or graveyard
        "Worldsoul's Rage": (
            "Sorcery", 2, ["G", "R"],
            "Worldsoul's Rage deals X damage to any target. Put up to X land cards from your hand "
            "and/or graveyard onto the battlefield tapped.",
        ),
        # a land card or Elf card
        "Roots of Wisdom": (
            "Sorcery", 2, ["G"],
            "Mill three cards, then return a land card or Elf card from your graveyard to your hand. "
            "If you can't, draw a card. (To mill a card, put the top card of your library into your "
            "graveyard.)",
        ),
        # play lands from your graveyard
        "Conduit of Worlds": (
            "Artifact", 4, ["G"],
            "You may play lands from your graveyard.\n{T}: Choose target nonland permanent card in "
            "your graveyard. If you haven't cast a spell this turn, you may cast that card. If you "
            "do, you can't cast additional spells this turn. Activate only as a sorcery.",
        ),
        # play a land from your graveyard
        "Serra Paragon": (
            "Creature — Angel", 4, ["W"],
            "Flying\nOnce during each of your turns, you may play a land from your graveyard or cast a "
            "permanent spell with mana value 3 or less from your graveyard. If you do, it gains \"When "
            "this permanent is put into a graveyard from the battlefield, exile it and you gain 2 "
            "life.\"",
        ),
        # play Desert lands
        "Hazezon, Shaper of Sand": (
            "Legendary Creature — Human Warrior", 3, ["G", "R", "W"],
            "Desertwalk (This creature can't be blocked as long as defending player controls a "
            "Desert.)\nYou may play Desert lands from your graveyard.\nWhenever a Desert you control "
            "enters, create two 1/1 red, green, and white Sand Warrior creature tokens.",
        ),
        # play a historic land
        "The Eighth Doctor": (
            "Legendary Creature — Time Lord Doctor", 6, ["U", "W"],
            "When The Eighth Doctor enters, mill three cards.\nOnce during each of your turns, you may "
            "play a historic land or cast a historic permanent spell from your graveyard. If you do, "
            "it gains \"If this permanent would leave the battlefield, exile it instead of putting it "
            "anywhere else.\"",
        ),
        # play lands and cast ... spells
        "Zask, Skittering Swarmlord": (
            "Legendary Creature — Insect", 5, ["B", "G"],
            "You may play lands and cast Insect spells from your graveyard.\nWhenever another Insect "
            "you control dies, put it on the bottom of its owner's library, then mill two cards. (Put "
            "the top two cards of your library into your graveyard.)\n{1}{B/G}: Target Insect gets "
            "+1/+0 and gains deathtouch until end of turn. ({B/G} can be paid with either {B} or "
            "{G}.)",
        ),
        # play a land or cast ... from among cards in your graveyard
        "Kagha, Shadow Archdruid": (
            "Legendary Creature — Elf Druid", 4, ["B", "G"],
            "Whenever Kagha attacks, it gains deathtouch until end of turn. Mill two cards. (Put the "
            "top two cards of your library into your graveyard.)\nOnce during each of your turns, you "
            "may play a land or cast a permanent spell from among cards in your graveyard that were "
            "put there from your library this turn.",
        ),
        # sacrifice a land
        "Zuran Orb": ("Artifact", 0, [], "Sacrifice a land: You gain 2 life."),
        # sacrifice a land; "You can't play lands" bans only you, not all players
        "Aggressive Mining": (
            "Enchantment", 4, ["R"],
            "You can't play lands.\nSacrifice a land: Draw two cards. Activate only once each turn.",
        ),
        # an artifact, creature, or land
        "Greater Gargadon": (
            "Creature — Beast", 10, ["R"],
            "Suspend 10—{R}\nSacrifice an artifact, creature, or land: Remove a time counter from this "
            "card. Activate only if this card is suspended.",
        ),
        # another creature or land
        "Morkrut Necropod": (
            "Creature — Slug Horror", 6, ["B"],
            "Menace (This creature can't be blocked except by two or more creatures.)\nWhenever this "
            "creature attacks or blocks, sacrifice another creature or land.",
        ),
        # an artifact or land
        "Destructive Digger": (
            "Creature — Goblin", 3, ["R"],
            "{3}, {T}, Sacrifice an artifact or land: Draw a card.",
        ),
        # two untapped lands
        "Scorched Ruins": (
            "Land", 0, [],
            "If this land would enter, sacrifice two untapped lands instead. If you do, put this land "
            "onto the battlefield. If you don't, put it into its owner's graveyard.\n{T}: Add "
            "{C}{C}{C}{C}.",
        ),
        # three lands
        "Torpid Moloch": (
            "Creature — Lizard", 1, ["R"],
            "Defender (This creature can't attack.)\nSacrifice three lands: This creature loses "
            "defender until end of turn.",
        ),
        # five lands
        "Jokulmorder": (
            "Creature — Leviathan", 7, ["U"],
            "Trample\nThis creature enters tapped.\nWhen this creature enters, sacrifice it unless you "
            "sacrifice five lands.\nThis creature doesn't untap during your untap step.\nWhenever you "
            "play an Island, you may untap this creature.",
        ),
        # X lands
        "Copper-Leaf Angel": (
            "Artifact Creature — Angel", 5, [],
            "Flying\n{T}, Sacrifice X lands: Put X +1/+1 counters on this creature.",
        ),
        # any number of lands
        "Mana Seism": ("Sorcery", 2, ["R"], "Sacrifice any number of lands, then add that much {C}."),
        # a basic land
        "Excavator": (
            "Artifact", 2, [],
            "{T}, Sacrifice a basic land: Target creature gains landwalk of each of the land types of "
            "the sacrificed land until end of turn. (It can't be blocked as long as defending player "
            "controls a land of any of those types.)",
        ),
        # a snow land
        "Sunstone": (
            "Artifact", 3, [],
            "{2}, Sacrifice a snow land: Prevent all combat damage that would be dealt this turn.",
        ),
        # a Forest
        "Dark Heart of the Wood": ("Enchantment", 2, ["B", "G"], "Sacrifice a Forest: You gain 3 life."),
        # three Forests (plural)
        "Primeval Force": (
            "Creature — Elemental", 5, ["G"],
            "When this creature enters, sacrifice it unless you sacrifice three Forests.",
        ),
        # a Mountain
        "Thunderclap": (
            "Instant", 3, ["R"],
            "You may sacrifice a Mountain rather than pay this spell's mana cost.\nThunderclap deals 3 "
            "damage to target creature.",
        ),
        # two Mountains (plural)
        "Fireblast": (
            "Instant", 6, ["R"],
            "You may sacrifice two Mountains rather than pay this spell's mana cost.\nFireblast deals "
            "4 damage to any target.",
        ),
        # a Swamp
        "Marsh Lurker": (
            "Creature — Beast", 4, ["B"],
            "Sacrifice a Swamp: This creature gains fear until end of turn. (It can't be blocked "
            "except by artifact creatures and/or black creatures.)",
        ),
        # two Swamps (plural)
        "Mold Demon": (
            "Creature — Fungus Demon", 7, ["B"],
            "When this creature enters, sacrifice it unless you sacrifice two Swamps.",
        ),
        # an Island
        "Coral Reef": (
            "Enchantment", 2, ["U"],
            "This enchantment enters with four polyp counters on it.\nSacrifice an Island: Put two "
            "polyp counters on this enchantment.\n{U}, Tap an untapped blue creature you control, "
            "Remove a polyp counter from this enchantment: Put a +0/+1 counter on target creature.",
        ),
        # three Islands (plural)
        "Walk the Aeons": (
            "Sorcery", 6, ["U"],
            "Buyback—Sacrifice three Islands. (You may sacrifice three Islands in addition to any "
            "other costs as you cast this spell. If you do, put this card into your hand as it "
            "resolves.)\nTarget player takes an extra turn after this one.",
        ),
        # a Plains
        "Kjeldoran Outpost": (
            "Land", 0, ["W"],
            "If this land would enter, sacrifice a Plains instead. If you do, put this land onto the "
            "battlefield. If you don't, put it into its owner's graveyard.\n{T}: Add {W}.\n{1}{W}, {T}: "
            "Create a 1/1 white Soldier creature token.",
        ),
        # sacrifice this land
        "Strip Mine": ("Land", 0, [], "{T}: Add {C}.\n{T}, Sacrifice this land: Destroy target land."),
        # sacrifice this land, then a quoted token ability
        "Spawning Bed": (
            "Land", 0, [],
            "{T}: Add {C}.\n{6}, {T}, Sacrifice this land: Create three 1/1 colorless Eldrazi Scion "
            "creature tokens. They have \"Sacrifice this token: Add {C}.\"",
        ),
        # this land ... sacrifice it
        "Riveteers Overlook": (
            "Land", 0, [],
            "When this land enters, sacrifice it. When you do, search your library for a basic Swamp, "
            "Mountain, or Forest card, put it onto the battlefield tapped, then shuffle and you gain "
            "1 life.",
        ),
        # this land ... sacrifice it (no counters left)
        "Gemstone Mine": (
            "Land", 0, [],
            "This land enters with three mining counters on it.\n{T}, Remove a mining counter from "
            "this land: Add one mana of any color. If there are no mining counters on this land, "
            "sacrifice it.",
        ),
        # this land and sacrifice it (activated cost)
        "Hellion Crucible": (
            "Land", 0, ["R"],
            "{T}: Add {C}.\n{1}{R}, {T}: Put a pressure counter on this land.\n{1}{R}, {T}, Remove two "
            "pressure counters from this land and sacrifice it: Create a 4/4 red Hellion creature "
            "token with haste. (It can attack and {T} as soon as it comes under your control.)",
        ),
        # whenever you sacrifice a Desert
        "Desert Warfare": (
            "Enchantment", 4, ["G"],
            "Whenever you sacrifice a Desert and whenever a Desert card is put into your graveyard "
            "from your hand or library, put that card onto the battlefield under your control at the "
            "beginning of your next end step.\nAt the beginning of combat on your turn, if you control "
            "five or more Deserts, create that many 1/1 red, green, and white Sand Warrior creature "
            "tokens. They gain haste.",
        ),
        # a land card is put into your graveyard
        "Skola Grovedancer": (
            "Enchantment Creature — Satyr Druid", 2, ["G"],
            "Whenever a land card is put into your graveyard from anywhere, you gain 1 life.\n{2}{G}: "
            "Mill a card. (Put the top card of your library into your graveyard.)",
        ),
        # one or more land cards are put into your graveyard
        "Crawling Sensation": (
            "Enchantment", 3, ["G"],
            "At the beginning of your upkeep, you may mill two cards. (You may put the top two cards "
            "of your library into your graveyard.)\nWhenever one or more land cards are put into your "
            "graveyard from anywhere for the first time each turn, create a 1/1 green Insect creature "
            "token.",
        ),
        # a land you control is put into a graveyard (with `lands? you control`)
        "Long Feng, Grand Secretariat": (
            "Legendary Creature — Human Advisor", 3, ["B", "G"],
            "Whenever another creature you control or a land you control is put into a graveyard from "
            "the battlefield, put a +1/+1 counter on target creature you control.",
        ),
        # enchanted land dies
        "Vastwood Zendikon": (
            "Enchantment — Aura", 5, ["G"],
            "Enchant land\nEnchanted land is a 6/4 green Elemental creature. It's still a land.\nWhen "
            "enchanted land dies, return that card to its owner's hand.",
        ),
        # enchanted Island is put into a graveyard
        "Genju of the Falls": (
            "Enchantment — Aura", 1, ["U"],
            "Enchant Island\n{2}: Enchanted Island becomes a 3/2 blue Spirit creature with flying "
            "until end of turn. It's still a land.\nWhen enchanted Island is put into a graveyard, you "
            "may return this card from your graveyard to your hand.",
        ),
        # enchanted land is put into a graveyard
        "Genju of the Realm": (
            "Legendary Enchantment — Aura", 5, ["B", "G", "R", "U", "W"],
            "Enchant land\n{2}: Enchanted land becomes a legendary 8/12 Spirit creature with trample "
            "until end of turn. It's still a land.\nWhen enchanted land is put into a graveyard, you "
            "may return Genju of the Realm from your graveyard to your hand.",
        ),
        # enchanted Forest is put into a graveyard
        "Genju of the Cedars": (
            "Enchantment — Aura", 1, ["G"],
            "Enchant Forest\n{2}: Enchanted Forest becomes a 4/4 green Spirit creature until end of "
            "turn. It's still a land.\nWhen enchanted Forest is put into a graveyard, you may return "
            "this card from your graveyard to your hand.",
        ),
        # enchanted Mountain is put into a graveyard
        "Genju of the Spires": (
            "Enchantment — Aura", 1, ["R"],
            "Enchant Mountain\n{2}: Enchanted Mountain becomes a 6/1 red Spirit creature until end of "
            "turn. It's still a land.\nWhen enchanted Mountain is put into a graveyard, you may return "
            "this card from your graveyard to your hand.",
        ),
        # enchanted Plains is put into a graveyard
        "Genju of the Fields": (
            "Enchantment — Aura", 1, ["W"],
            "Enchant Plains\n{2}: Until end of turn, enchanted Plains becomes a 2/5 white Spirit "
            "creature with \"Whenever this creature deals damage, its controller gains that much "
            "life.\" It's still a land.\nWhen enchanted Plains is put into a graveyard, you may return "
            "this card from your graveyard to your hand.",
        ),
        # enchanted Swamp is put into a graveyard
        "Genju of the Fens": (
            "Enchantment — Aura", 1, ["B"],
            "Enchant Swamp\n{2}: Until end of turn, enchanted Swamp becomes a 2/2 black Spirit "
            "creature with \"{B}: This creature gets +1/+1 until end of turn.\" It's still a land.\nWhen "
            "enchanted Swamp is put into a graveyard, you may return this card from your graveyard to "
            "your hand.",
        ),
    }
    STAY_OUT = {
        # each player sacrifices
        "Wildfire": (
            "Sorcery", 6, ["R"],
            "Each player sacrifices four lands of their choice. Wildfire deals 4 damage to each "
            "creature.",
        ),
        # each player sacrifices
        "Akki Blizzard-Herder": (
            "Creature — Goblin Shaman", 2, ["R"],
            "When this creature dies, each player sacrifices a land of their choice.",
        ),
        # any player may sacrifice
        "Argothian Wurm": (
            "Creature — Wurm", 4, ["G"],
            "Trample\nWhen this creature enters, any player may sacrifice a land of their choice. If a "
            "player does, put this creature on top of its owner's library.",
        ),
        # that permanent's controller may sacrifice
        "Chain of Vapor": (
            "Instant", 1, ["U"],
            "Return target nonland permanent to its owner's hand. Then that permanent's controller "
            "may sacrifice a land of their choice. If the player does, they may copy this spell and "
            "may choose a new target for that copy.",
        ),
        # sacrifice it, not this land
        "Kiki-Jiki, Mirror Breaker": (
            "Legendary Creature — Goblin Shaman", 5, ["R"],
            "Haste\n{T}: Create a token that's a copy of target nonlegendary creature you control, "
            "except it has haste. Sacrifice it at the beginning of the next end step.",
        ),
        # this creature ... sacrifice it, not this land
        "War Elemental": (
            "Creature — Elemental", 3, ["R"],
            "When this creature enters, sacrifice it unless an opponent was dealt damage this "
            "turn.\nWhenever an opponent is dealt damage, put that many +1/+1 counters on this "
            "creature.",
        ),
        # this land ... it, no sacrifice
        "Vivid Marsh": (
            "Land", 0, ["B"],
            "This land enters tapped with two charge counters on it.\n{T}: Add {B}.\n{T}, Remove a "
            "charge counter from this land: Add one mana of any color.",
        ),
        # this land ... sacrifice each other permanent, not sacrifice it
        "Sheltered Valley": (
            "Land", 0, [],
            "If this land would enter, instead sacrifice each other permanent named Sheltered Valley "
            "you control, then put this land onto the battlefield.\nAt the beginning of your upkeep, "
            "if you control three or fewer lands, you gain 1 life.\n{T}: Add {C}.",
        ),
        # a quoted cost
        "Brutal Suppression": (
            "Enchantment", 1, ["R"],
            "Activated abilities of nontoken Rebels cost an additional \"Sacrifice a land\" to "
            "activate.",
        ),
        # a quoted granted ability
        "Custody Battle": (
            "Enchantment — Aura", 2, ["R"],
            "Enchant creature\nEnchanted creature has \"At the beginning of your upkeep, target "
            "opponent gains control of this creature unless you sacrifice a land.\"",
        ),
        # anti-pattern: players can't play lands
        "Territorial Dispute": (
            "Enchantment", 6, ["R"],
            "At the beginning of your upkeep, sacrifice this enchantment unless you sacrifice a "
            "land.\nPlayers can't play lands.",
        ),
        # anti-pattern: each player's upkeep land sacrifice
        "Mana Vortex": (
            "Enchantment", 3, ["U"],
            "When you cast this spell, counter it unless you sacrifice a land.\nAt the beginning of "
            "each player's upkeep, that player sacrifices a land of their choice.\nWhen there are no "
            "lands on the battlefield, sacrifice this enchantment.",
        ),
        # any player's land goes to a graveyard
        "Dingus Egg": (
            "Artifact", 4, [],
            "Whenever a land is put into a graveyard from the battlefield, this artifact deals 2 "
            "damage to that land's controller.",
        ),
        # enchanted land is tapped, not put into a graveyard
        "Wild Growth": (
            "Enchantment — Aura", 1, ["G"],
            "Enchant land\nWhenever enchanted land is tapped for mana, its controller adds an "
            "additional {G}.",
        ),
        # a land card goes to any graveyard
        "Centaur Vinecrasher": (
            "Creature — Plant Centaur", 4, ["G"],
            "Trample\nThis creature enters with a number of +1/+1 counters on it equal to the number "
            "of land cards in all graveyards.\nWhenever a land card is put into a graveyard from "
            "anywhere, you may pay {G}{G}. If you do, return this card from your graveyard to your "
            "hand.",
        ),
        # exile a land card from your graveyard
        "Hostile Desert": (
            "Land — Desert", 0, [],
            "{T}: Add {C}.\n{2}, Exile a land card from your graveyard: This land becomes a 3/4 "
            "Elemental creature until end of turn. It's still a land.",
        ),
        # a land card from your hand, not a graveyard
        "Sakura-Tribe Scout": (
            "Creature — Snake Shaman Scout", 1, ["G"],
            "{T}: You may put a land card from your hand onto the battlefield.",
        ),
        # play lands from the library, or from your hand, not your graveyard
        "Experimental Frenzy": (
            "Enchantment", 4, ["R"],
            "You may look at the top card of your library any time.\nYou may play lands and cast "
            "spells from the top of your library.\nYou can't play lands or cast spells from your "
            "hand.\n{3}{R}: Destroy this enchantment.",
        ),
        # nonland card from your graveyard
        "Warden of the Eye": (
            "Creature — Djinn Wizard", 5, ["R", "U", "W"],
            "When this creature enters, return target noncreature, nonland card from your graveyard "
            "to your hand.",
        ),
        # off theme
        "Lightning Bolt": ("Instant", 1, ["R"], "Lightning Bolt deals 3 damage to any target."),
        # off theme
        "Mayhem Devil": (
            "Creature — Devil", 3, ["B", "R"],
            "Whenever a player sacrifices a permanent, this creature deals 1 damage to any target.",
        ),
    }

    def _card(self, name, fields):
        type_line, cmc, color_identity, oracle_text = fields
        return {
            "name": name,
            "cmc": cmc,
            "mana_cost": "",
            "type_line": type_line,
            "oracle_text": oracle_text,
            "color_identity": color_identity,
        }

    def _pool(self):
        commander = ("Legendary Creature — Elf", 3, ["W", "U", "B", "R", "G"], "Vigilance")
        cards = [self._card("Test Commander", commander)]
        cards += [self._card(n, f) for n, f in {**self.QUALIFY, **self.STAY_OUT}.items()]
        deck = {"commander": "Test Commander", "bracket": "4", "archetypes": ["lands-matter"], "decklist": []}
        playbook = json.loads(candidate_pool.PLAYBOOK_FILE.read_text())
        with contextlib.redirect_stderr(io.StringIO()):
            out = candidate_pool.generate_for_deck(
                self.DECK_ID, deck, cards, {c["name"]: c for c in cards}, playbook,
                owned=None, game_changers=set(), mirror_updated_at="test", limit=len(cards),
            )
        return {c["name"]: c for c in out["candidates"]}

    def test_land_sacrifice_land_recursion_and_land_to_graveyard_cards_qualify(self):
        pool = self._pool()
        self.assertEqual([n for n in self.QUALIFY if n not in pool], [])
        for name in self.QUALIFY:
            self.assertEqual(pool[name]["matched_archetypes"], [self.ARCHETYPE], name)

    def test_other_players_land_sacrifice_quoted_costs_and_land_play_bans_stay_out(self):
        pool = self._pool()
        self.assertEqual(sorted(set(pool) & set(self.STAY_OUT)), [])

    def test_one_and_two_pattern_hits_score_the_approved_density(self):
        """5.7 and 11.4 are one and two pattern hits of the entry as approved on 2026-12-08. A
        pattern added that these two cards do not match lowers their density, so this test is
        where a diluted pattern list shows up. Zuran Orb hits one pattern. Long Feng, Grand
        Secretariat hits two: every text with "a land you control is put into a graveyard" also
        matches `lands? you control`, so that wording admits no card alone and shows only as a
        second hit."""
        pool = self._pool()
        self.assertEqual(pool["Zuran Orb"]["score_breakdown"]["density"], 5.7)
        self.assertEqual(pool["Long Feng, Grand Secretariat"]["score_breakdown"]["density"], 11.4)


class CandidatePinTests(unittest.TestCase):
    """DEC-992: deck.json candidate_pins seat cards below the cut, flagged pinned."""

    DECK_ID = "dec992-test-deck"

    def _playbook(self):
        return {
            "archetypes": {
                "etb-flicker": {
                    "name": "ETB Value / Flicker",
                    "oracle_patterns": ["exile [^.]*then return", "when [^.]*enters"],
                    "type_constraints": [],
                    "staples": [],
                    "anti_patterns": [],
                }
            }
        }

    def _card(self, name, oracle_text, cmc=3, color_identity=("W",)):
        return {
            "name": name,
            "cmc": cmc,
            "mana_cost": "",
            "type_line": "Creature — Dog",
            "oracle_text": oracle_text,
            "color_identity": list(color_identity),
        }

    def _cards(self):
        blink = (
            "When this creature enters, exile another target creature you control, "
            "then return it to the battlefield."
        )
        return [
            self._card("Test Commander", "Vigilance"),
            self._card("Strong Blinker A", blink),
            self._card("Strong Blinker B", blink),
            self._card("Weak Blinker", "When this creature enters, you gain 1 life.", cmc=9),
            self._card("Off-Colour Blinker", blink, color_identity=("U",)),
            self._card("Vanilla Dog", "Vigilance"),
        ]

    def _generate(self, pins=None, decklist=(), limit=2):
        cards = self._cards()
        deck = {
            "commander": "Test Commander",
            "bracket": "4",
            "archetypes": ["etb-flicker"],
            "decklist": [{"name": n, "quantity": 1} for n in decklist],
        }
        if pins is not None:
            deck["candidate_pins"] = [{"name": n, "reason": "Test pin (DEC-992)."} for n in pins]
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            out = candidate_pool.generate_for_deck(
                self.DECK_ID,
                deck,
                cards,
                {c["name"]: c for c in cards},
                self._playbook(),
                owned=None,
                game_changers=set(),
                mirror_updated_at="test",
                limit=limit,
            )
        return out, stderr.getvalue()

    def _names(self, out):
        return [c["name"] for c in out["candidates"]]

    def test_pinned_card_below_cut_is_seated_with_flag(self):
        out, _stderr = self._generate(pins=["Weak Blinker"])
        self.assertEqual(self._names(out), ["Strong Blinker A", "Strong Blinker B", "Weak Blinker"])
        self.assertEqual(out["candidate_count"], 3)
        weak = out["candidates"][2]
        self.assertIs(weak["pinned"], True)
        self.assertGreater(weak["score"], 0)
        self.assertLess(weak["score"], out["candidates"][1]["score"])
        self.assertNotIn("pinned", out["candidates"][0])
        self.assertNotIn("pinned", out["candidates"][1])

    def test_pinned_card_keeps_score_order_position(self):
        out, _stderr = self._generate(pins=["Weak Blinker"], limit=1)
        self.assertEqual(self._names(out), ["Strong Blinker A", "Weak Blinker"])

    def test_pinned_card_inside_top_n_carries_flag(self):
        out, _stderr = self._generate(pins=["Strong Blinker B"])
        self.assertEqual(self._names(out), ["Strong Blinker A", "Strong Blinker B"])
        self.assertEqual(out["candidate_count"], 2)
        self.assertNotIn("pinned", out["candidates"][0])
        self.assertIs(out["candidates"][1]["pinned"], True)

    def test_unknown_pin_is_skipped_with_warning(self):
        out, stderr = self._generate(pins=["No Such Card"])
        self.assertEqual(self._names(out), ["Strong Blinker A", "Strong Blinker B"])
        self.assertIn("'No Such Card' skipped: not in the Scryfall mirror", stderr)
        self.assertFalse(any("pinned" in c for c in out["candidates"]))

    def test_ineligible_pins_are_skipped_with_warning(self):
        cases = {
            "Off-Colour Blinker": "outside the colour identity W",
            "Vanilla Dog": "scores 0 for this deck",
            "Weak Blinker": "already in the decklist",
            "Test Commander": "is the commander",
        }
        for name, reason in cases.items():
            with self.subTest(pin=name):
                out, stderr = self._generate(pins=[name], decklist=["Weak Blinker"], limit=1)
                self.assertIn(f"{name!r} skipped: {reason}", stderr)
                self.assertEqual(self._names(out), ["Strong Blinker A"])

    def test_deck_without_pins_has_no_pinned_key(self):
        out, stderr = self._generate()
        self.assertEqual(self._names(out), ["Strong Blinker A", "Strong Blinker B"])
        self.assertEqual(out["candidate_count"], 2)
        self.assertFalse(any("pinned" in c for c in out["candidates"]))
        self.assertNotIn("candidate-pin", stderr)


class GapSeatTests(unittest.TestCase):
    """DEC-1078: a gap role with fewer than 5 pool cards gets cards of that role
    seated after the top N, flagged `seeded_for_gap`."""

    DECK_ID = "dec1078-test-deck"
    ROLE = "removal-spot"
    BLINK = (
        "When this creature enters, exile another target creature you control, "
        "then return it to the battlefield."
    )

    def _playbook(self):
        return CandidatePinTests._playbook(self)

    def _card(self, name, oracle_text, cmc=3, type_line="Creature — Dog"):
        return {
            "name": name,
            "cmc": cmc,
            "mana_cost": "",
            "type_line": type_line,
            "oracle_text": oracle_text,
            "color_identity": ["W"],
        }

    def _removal(self, name, cmc):
        """A removal-spot card that matches the archetype: scores 35 + cmc fit."""
        return self._card(name, "When this creature enters, exile target creature an opponent controls.", cmc=cmc)

    def _off_archetype(self, name, cmc=1):
        """A removal-spot card that matches no archetype: scores 0 behind the gate."""
        return self._card(name, "Exile target creature.", cmc=cmc, type_line="Instant")

    def _cards(self, head=3, head_removal=0, below_removal=7, off_archetype=()):
        cards = [self._card("Test Commander", "Vigilance")]
        cards += [self._card(f"Blinker {i}", self.BLINK) for i in range(head)]
        cards += [
            self._card(f"Head Removal {i}", self.BLINK + " Exile target creature an opponent controls.")
            for i in range(head_removal)
        ]
        # cmc 4..10: scores fall in index order, all below the blinkers' 75.
        cards += [self._removal(f"Removal {i}", 4 + i) for i in range(below_removal)]
        cards.append(self._card("Weak Blinker", "When this creature enters, you gain 1 life.", cmc=9))
        cards += [self._off_archetype(n) for n in off_archetype]
        return cards

    def _generate(self, cards, limit, gaps=(ROLE,), rates=None, decklist=()):
        deck = {
            "commander": "Test Commander",
            "bracket": "4",
            "archetypes": ["etb-flicker"],
            "decklist": [{"name": n, "quantity": 1} for n in decklist],
        }
        stderr = io.StringIO()
        with (
            mock.patch.object(candidate_pool, "load_gap_roles", return_value=list(gaps)),
            mock.patch.object(candidate_pool, "load_edhrec_rates", return_value=(dict(rates or {}), None)),
            contextlib.redirect_stderr(stderr),
        ):
            out = candidate_pool.generate_for_deck(
                self.DECK_ID, deck, cards, {c["name"]: c for c in cards}, self._playbook(),
                owned=None, game_changers=set(), mirror_updated_at="test", limit=limit,
            )
        return out, stderr.getvalue()

    def _names(self, out):
        return [c["name"] for c in out["candidates"]]

    def _seats(self, out):
        return [c["name"] for c in out["candidates"] if "seeded_for_gap" in c]

    def _role_count(self, out, role=ROLE):
        return sum(1 for c in out["candidates"] if c["deck_role"] == role)

    def test_floor_is_reached_from_below_the_cut(self):
        out, stderr = self._generate(self._cards(), limit=3)
        self.assertEqual(self._seats(out), [f"Removal {i}" for i in range(5)])
        self.assertEqual(self._role_count(out), 5)
        self.assertEqual(out["candidate_count"], 8)
        self.assertNotIn("Removal 5", self._names(out))
        scores = [c["score"] for c in out["candidates"][3:]]
        self.assertEqual(scores, sorted(scores, reverse=True))
        self.assertIn("gap-seat: removal-spot 0 -> 5 (5 below the cut, 0 from the EDHREC page)", stderr)

    def test_first_limit_cards_are_equal_with_and_without_seeding(self):
        cards = self._cards(below_removal=2, off_archetype=["Listed Removal"])
        rates = {"Listed Removal": 40.0}
        seeded, _ = self._generate(cards, limit=4, rates=rates)
        # A floor of 0 seats nothing; the gap list stays, so `mitigates_gap` matches.
        with mock.patch.object(candidate_pool, "GAP_SEAT_FLOOR", 0):
            plain, _ = self._generate(cards, limit=4, rates=rates)
        self.assertEqual(seeded["candidates"][:4], plain["candidates"][:4])
        self.assertEqual(self._names(plain), ["Blinker 0", "Blinker 1", "Blinker 2", "Removal 0"])
        # Step 1 seats Removal 1 (50.0), step 2 seats Listed Removal (46.0).
        self.assertEqual(self._names(seeded)[4:], ["Removal 1", "Listed Removal"])

    def test_first_limit_cards_stay_when_a_step_2_seat_outscores_the_cut(self):
        # The cut is Weak Blinker (40.0); Listed Removal scores 46.0 without the density term.
        cards = self._cards(below_removal=0, off_archetype=["Listed Removal"])
        out, _ = self._generate(cards, limit=4, rates={"Listed Removal": 40.0})
        self.assertEqual(
            self._names(out), ["Blinker 0", "Blinker 1", "Blinker 2", "Weak Blinker", "Listed Removal"],
        )
        self.assertEqual(out["candidates"][3]["score"], 40.0)
        self.assertEqual(out["candidates"][4]["score"], 46.0)

    def test_pair_with_five_or_more_gets_no_seat(self):
        cards = self._cards(head=0, head_removal=5, below_removal=3)
        out, stderr = self._generate(cards, limit=5)
        self.assertEqual(self._names(out), [f"Head Removal {i}" for i in range(5)])
        self.assertEqual(self._seats(out), [])
        self.assertNotIn("gap-seat", stderr)

    def test_pair_with_four_gets_one_seat(self):
        cards = self._cards(head=0, head_removal=4, below_removal=3)
        out, _ = self._generate(cards, limit=4)
        self.assertEqual(self._seats(out), ["Removal 0"])
        self.assertEqual(self._role_count(out), 5)

    def test_pair_with_too_few_cards_gets_what_there_is(self):
        cards = self._cards(below_removal=2, off_archetype=["Listed Removal", "Unlisted Removal"])
        out, stderr = self._generate(cards, limit=3, rates={"Listed Removal": 10.0})
        self.assertEqual(self._seats(out), ["Removal 0", "Removal 1", "Listed Removal"])
        self.assertEqual(self._role_count(out), 3)
        self.assertIn("gap-seat: removal-spot 0 -> 3 (2 below the cut, 1 from the EDHREC page)", stderr)

    def test_step_2_runs_only_when_step_1_leaves_the_pair_under_the_floor(self):
        cards = self._cards(below_removal=5, off_archetype=["Listed Removal"])
        out, _ = self._generate(cards, limit=3, rates={"Listed Removal": 40.0})
        self.assertEqual(self._seats(out), [f"Removal {i}" for i in range(5)])
        self.assertNotIn("Listed Removal", self._names(out))

        cards = self._cards(below_removal=4, off_archetype=["Listed Removal"])
        out, _ = self._generate(cards, limit=3, rates={"Listed Removal": 40.0})
        self.assertIn("Listed Removal", self._seats(out))
        self.assertEqual(self._role_count(out), 5)

    def test_step_2_card_must_be_on_the_edhrec_page(self):
        cards = self._cards(below_removal=0, off_archetype=["Unlisted Removal", "Listed Removal"])
        out, _ = self._generate(cards, limit=3, rates={"Listed Removal": 10.0})
        self.assertEqual(self._seats(out), ["Listed Removal"])
        listed = out["candidates"][-1]
        self.assertEqual(listed["edhrec_rate"], 10.0)
        self.assertEqual(listed["matched_archetypes"], [])
        self.assertEqual(listed["score_breakdown"]["density"], 0.0)

    def test_step_2_seats_by_edhrec_rate_then_name(self):
        names = ["Rate Low", "Rate High B", "Rate High A", "Rate Mid", "Rate Lower", "Rate Lowest"]
        rates = {"Rate Low": 5.0, "Rate High B": 30.0, "Rate High A": 30.0, "Rate Mid": 20.0,
                 "Rate Lower": 4.0, "Rate Lowest": 3.0}
        cards = self._cards(below_removal=0, off_archetype=names)
        out, _ = self._generate(cards, limit=3, rates=rates)
        self.assertEqual(
            sorted(self._seats(out)),
            sorted(["Rate High A", "Rate High B", "Rate Mid", "Rate Low", "Rate Lower"]),
        )

    def test_step_2_takes_the_highest_rate_before_the_highest_score(self):
        cards = self._cards(below_removal=4)
        cards.append(self._off_archetype("High Rate", cmc=9))  # cmc fit 5 + 15 + EDHREC 12 = 32.0
        cards.append(self._off_archetype("High Score", cmc=3))  # cmc fit 20 + 15 + EDHREC 8 = 43.0
        out, _ = self._generate(cards, limit=3, rates={"High Rate": 30.0, "High Score": 20.0})
        self.assertEqual(self._seats(out), [f"Removal {i}" for i in range(4)] + ["High Rate"])

    def test_step_2_breaks_a_rate_tie_by_name(self):
        cards = self._cards(below_removal=4, off_archetype=["Tie B", "Tie A"])
        out, _ = self._generate(cards, limit=3, rates={"Tie A": 10.0, "Tie B": 10.0})
        self.assertEqual(self._seats(out)[4:], ["Tie A"])
        self.assertNotIn("Tie B", self._names(out))

    def test_card_in_the_decklist_is_not_seated(self):
        cards = self._cards(below_removal=2, off_archetype=["Listed Removal"])
        out, _ = self._generate(
            cards, limit=3, rates={"Listed Removal": 10.0}, decklist=["Removal 0", "Listed Removal"],
        )
        self.assertEqual(self._seats(out), ["Removal 1"])

    def test_flag_names_the_role(self):
        cards = self._cards(below_removal=1, off_archetype=["Listed Removal"])
        out, _ = self._generate(cards, limit=3, rates={"Listed Removal": 10.0})
        seated = [c for c in out["candidates"] if "seeded_for_gap" in c]
        self.assertEqual([c["name"] for c in seated], ["Removal 0", "Listed Removal"])
        for entry in seated:
            self.assertEqual(entry["seeded_for_gap"], self.ROLE)
            self.assertEqual(entry["deck_role"], self.ROLE)
            self.assertEqual(entry["mitigates_gap"], self.ROLE)
        self.assertFalse(any("seeded_for_gap" in c for c in out["candidates"][:3]))

    def test_pinned_card_counts_and_is_not_seeded(self):
        cards = self._cards(below_removal=6)
        deck_pins = ["Removal 3"]
        stderr = io.StringIO()
        deck = {
            "commander": "Test Commander", "bracket": "4", "archetypes": ["etb-flicker"], "decklist": [],
            "candidate_pins": [{"name": n, "reason": "Test pin."} for n in deck_pins],
        }
        with (
            mock.patch.object(candidate_pool, "load_gap_roles", return_value=[self.ROLE]),
            contextlib.redirect_stderr(stderr),
        ):
            out = candidate_pool.generate_for_deck(
                self.DECK_ID, deck, cards, {c["name"]: c for c in cards}, self._playbook(),
                owned=None, game_changers=set(), mirror_updated_at="test", limit=3,
            )
        self.assertEqual(self._names(out)[3:], [f"Removal {i}" for i in range(5)])
        self.assertEqual(self._seats(out), ["Removal 0", "Removal 1", "Removal 2", "Removal 4"])
        self.assertIs(out["candidates"][6]["pinned"], True)
        self.assertNotIn("seeded_for_gap", out["candidates"][6])

    def test_step_2_skips_a_listed_card_that_scores_0(self):
        """Kills A5 (step 2 appends every listed card, with no `score > 0` check).

        A Game Changer in a label-3 deck gets 0 of 15 on the bracket term; cmc 11 is
        8 from the deck's 3.0, so its cmc fit is 0; an EDHREC rate of 0.0 lists it
        and adds 0. It scores 0 without the gate, so it is no seat.
        """
        cards = self._cards(below_removal=4)
        cards.append(self._off_archetype("Zero Removal", cmc=11))
        deck = {"commander": "Test Commander", "bracket": "3", "archetypes": ["etb-flicker"], "decklist": []}
        with (
            mock.patch.object(candidate_pool, "load_gap_roles", return_value=[self.ROLE]),
            mock.patch.object(candidate_pool, "load_edhrec_rates", return_value=({"Zero Removal": 0.0}, None)),
            contextlib.redirect_stderr(io.StringIO()),
        ):
            out = candidate_pool.generate_for_deck(
                self.DECK_ID, deck, cards, {c["name"]: c for c in cards}, self._playbook(),
                owned=None, game_changers={"Zero Removal"}, mirror_updated_at="test", limit=3,
            )
        self.assertEqual(self._seats(out), [f"Removal {i}" for i in range(4)])
        self.assertNotIn("Zero Removal", self._names(out))

    def test_step_1_skips_a_decklist_card_by_its_front_face(self):
        """Kills A7 (step 1 checks `name`, not `front_face(name)`, against the decklist).

        The mirror names a double-faced card "Front // Back"; the decklist holds
        the front face. The deck's own card scores 5 (decklist demotion) below the cut.
        """
        cards = self._cards(below_removal=2)
        cards.append(self._card(
            "Split Removal // Other Half",
            "When this creature enters, exile target creature an opponent controls.", cmc=4,
        ))
        out, _ = self._generate(cards, limit=3, decklist=["Split Removal"])
        self.assertEqual(self._seats(out), ["Removal 0", "Removal 1"])
        self.assertNotIn("Split Removal // Other Half", self._names(out))

    def test_tail_breaks_a_score_tie_by_name(self):
        """Kills A8 (the tail sorts by score only).

        Both step-2 cards cost 1 and saturate the EDHREC term (rates 60 and 55
        both give 20), so both score 50.0, as Removal 1 does. Step 2 lists them by
        rate (Tie Z first); the tail must order the tie by name.
        """
        cards = self._cards(below_removal=3, off_archetype=["Tie Z", "Tie A"])
        out, _ = self._generate(cards, limit=3, rates={"Tie Z": 60.0, "Tie A": 55.0})
        tail = out["candidates"][3:]
        self.assertEqual(
            [(c["name"], c["score"]) for c in tail],
            [("Removal 0", 52.5), ("Removal 1", 50.0), ("Tie A", 50.0), ("Tie Z", 50.0), ("Removal 2", 47.5)],
        )

    def test_step_2_seats_only_cards_of_the_gap_role(self):
        """Kills A14 (step 2 takes a gated card of any role).

        Listed Rock matches no archetype, is on the EDHREC file and reads as
        `ramp`; the gap is `removal-spot`.
        """
        cards = self._cards(below_removal=4)
        cards.append(self._card("Listed Rock", "{T}: Add {C}.", cmc=1, type_line="Artifact"))
        out, stderr = self._generate(cards, limit=3, rates={"Listed Rock": 40.0})
        self.assertEqual(self._seats(out), [f"Removal {i}" for i in range(4)])
        self.assertNotIn("Listed Rock", self._names(out))
        self.assertIn("gap-seat: removal-spot 0 -> 4 (4 below the cut, 0 from the EDHREC page)", stderr)

    def test_log_counts_only_the_cards_that_step_1_seats(self):
        """Kills A16 (`from_step1 = count`: the log counts the pool's own cards as step-1 seats)."""
        cards = self._cards(head=0, head_removal=4, below_removal=3)
        _, stderr = self._generate(cards, limit=4)
        self.assertIn("gap-seat: removal-spot 4 -> 5 (1 below the cut, 0 from the EDHREC page)", stderr)

    def test_role_listed_twice_gives_each_card_one_seat(self):
        """DEC-1121 N3: a `gaps[]` that lists a role twice seats each card once."""
        cards = self._cards(below_removal=2, off_archetype=["Listed Removal"])
        rates = {"Listed Removal": 40.0}
        once, _ = self._generate(cards, limit=3, rates=rates)
        twice, stderr = self._generate(cards, limit=3, gaps=(self.ROLE, self.ROLE), rates=rates)
        self.assertEqual(self._names(twice), self._names(once))
        self.assertEqual(self._seats(twice), ["Removal 0", "Removal 1", "Listed Removal"])
        self.assertEqual(stderr.count("gap-seat: removal-spot"), 1)


class GapSeatWriteTests(unittest.TestCase):
    """DEC-1078: main() writes a pool once, and a change of a seat writes.

    DEC-1157: a change of any field but generated_at writes.
    """

    DECK_ID = GapSeatTests.DECK_ID

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="dec1078-"))
        helper = GapSeatTests()
        cards = helper._cards(below_removal=6)
        (self.tmp / "mirror.json").write_text(json.dumps(cards))
        (self.tmp / "playbook.json").write_text(json.dumps(helper._playbook()))
        deck_dir = self.tmp / "commanders" / self.DECK_ID
        deck_dir.mkdir(parents=True)
        (deck_dir / "deck.json").write_text(json.dumps({
            "commander": "Test Commander", "bracket": "4", "archetypes": ["etb-flicker"], "decklist": [],
        }))
        (deck_dir / "metrics.json").write_text(json.dumps({"gaps": [
            {"role": "removal-spot", "actual": 2, "target": 8, "score": 25},
            {"resilience_component": "protection", "score_pct": 50, "max": 25},
        ]}))
        self.out_path = deck_dir / "candidates.json"
        self.patches = [
            mock.patch.object(candidate_pool, name, self.tmp / rel)
            for name, rel in (
                ("MIRROR_FILE", "mirror.json"),
                ("MIRROR_META", "no-meta.json"),
                ("PLAYBOOK_FILE", "playbook.json"),
                ("OWNED_FILE", "no-owned.csv"),
                ("PRIVATE_POOL_DIR", "no-private"),
                ("EDHREC_RATES_DIR", "no-edhrec"),
                ("COMMANDERS_DIR", "commanders"),
            )
        ] + [mock.patch.object(candidate_pool.bracket_lib, "GAME_CHANGERS_FILE", self.tmp / "gc.json")]
        write_game_changers(self.tmp / "gc.json")
        for patch in self.patches:
            patch.start()

    def tearDown(self):
        for patch in self.patches:
            patch.stop()

    def _run(self):
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            code = candidate_pool.main(["--deck", self.DECK_ID, "--limit", "3"])
        self.assertEqual(code, 0)
        return stderr.getvalue()

    def test_second_run_writes_no_file(self):
        first = self._run()
        self.assertIn(f"[{self.DECK_ID}] wrote 8 candidates", first)
        written = self.out_path.read_bytes()
        pool = json.loads(written)
        self.assertEqual(pool["deck_gaps"], ["removal-spot"])
        self.assertEqual(sum(1 for c in pool["candidates"] if c.get("seeded_for_gap")), 5)
        second = self._run()
        self.assertIn(f"[{self.DECK_ID}] no change (8 candidates)", second)
        self.assertEqual(self.out_path.read_bytes(), written)

    def test_file_that_differs_only_in_the_flag_is_rewritten(self):
        self._run()
        pool = json.loads(self.out_path.read_text())
        for entry in pool["candidates"]:
            entry.pop("seeded_for_gap", None)
        self.out_path.write_text(json.dumps(pool))
        self.assertIn(f"[{self.DECK_ID}] wrote 8 candidates", self._run())
        pool = json.loads(self.out_path.read_text())
        self.assertEqual(sum(1 for c in pool["candidates"] if c.get("seeded_for_gap")), 5)

    def test_file_whose_flag_names_another_role_is_rewritten(self):
        """Kills A23 (the write guard compares `bool(seeded_for_gap)`, not the role).

        Same names, same pins, and a flag on the same five cards, but the flag
        names another role (a pool written before a classifier change, or edited).
        """
        self._run()
        pool = json.loads(self.out_path.read_text())
        for entry in pool["candidates"]:
            if "seeded_for_gap" in entry:
                entry["seeded_for_gap"] = "removal-board"
        self.out_path.write_text(json.dumps(pool))
        self.assertIn(f"[{self.DECK_ID}] wrote 8 candidates", self._run())
        pool = json.loads(self.out_path.read_text())
        self.assertEqual(
            [c["seeded_for_gap"] for c in pool["candidates"] if "seeded_for_gap" in c], ["removal-spot"] * 5,
        )

    # DEC-1157: the guard compares the whole file apart from generated_at.

    def _edit_pool(self, edit):
        self._run()
        pool = json.loads(self.out_path.read_text())
        before = json.loads(json.dumps(pool))
        edit(pool)
        self.assertNotEqual(pool, before)
        self.out_path.write_text(json.dumps(pool, indent=2, ensure_ascii=False) + "\n")
        return before

    def test_file_that_differs_only_in_generated_at_is_not_rewritten(self):
        def edit(pool):
            pool["generated_at"] = "2000-01-01T00:00:00+00:00"
        self._edit_pool(edit)
        edited = self.out_path.read_bytes()
        self.assertIn(f"[{self.DECK_ID}] no change (8 candidates)", self._run())
        self.assertEqual(self.out_path.read_bytes(), edited)

    def test_file_that_differs_only_in_one_deck_role_is_rewritten(self):
        def edit(pool):
            pool["candidates"][0]["deck_role"] = "stale-role"
        before = self._edit_pool(edit)
        self.assertIn(f"[{self.DECK_ID}] wrote 8 candidates", self._run())
        pool = json.loads(self.out_path.read_text())
        self.assertEqual(pool["candidates"][0]["deck_role"], before["candidates"][0]["deck_role"])

    def test_file_that_differs_only_in_one_score_is_rewritten(self):
        def edit(pool):
            pool["candidates"][0]["score"] += 0.5  # the top card stays on top
        before = self._edit_pool(edit)
        self.assertIn(f"[{self.DECK_ID}] wrote 8 candidates", self._run())
        pool = json.loads(self.out_path.read_text())
        self.assertEqual(pool["candidates"][0]["score"], before["candidates"][0]["score"])

    def test_file_that_differs_only_in_role_pool_is_rewritten(self):
        def edit(pool):
            pool["role_pool"] = {"removal-spot": {"count": 1, "median": 10.0}}
        before = self._edit_pool(edit)
        self.assertIn(f"[{self.DECK_ID}] wrote 8 candidates", self._run())
        pool = json.loads(self.out_path.read_text())
        self.assertEqual(pool["role_pool"], before["role_pool"])

    def test_file_that_is_not_valid_json_is_rewritten(self):
        """K1: a pool cut short in a write is written again, not kept and not a crash."""
        self._run()
        self.out_path.write_text('{"candidates": [\n')
        self.assertIn(f"[{self.DECK_ID}] wrote 8 candidates", self._run())
        pool = json.loads(self.out_path.read_text())
        self.assertEqual(len(pool["candidates"]), 8)

    def test_run_that_writes_nothing_prints_no_wrote_line(self):
        """K2: a skip prints the `no change` line and no `wrote` line."""
        def edit(pool):
            pool["generated_at"] = "2000-01-01T00:00:00+00:00"
        self._edit_pool(edit)
        second = self._run()
        self.assertIn(f"[{self.DECK_ID}] no change (8 candidates)", second)
        self.assertNotIn(f"[{self.DECK_ID}] wrote", second)

    def test_written_text_has_two_space_indent_utf8_and_final_newline(self):
        """K3: the file is json.dumps(indent=2, ensure_ascii=False) plus a final newline."""
        edhrec_dir = self.tmp / "no-edhrec"
        edhrec_dir.mkdir()
        source = "Invented page — Zoë"
        (edhrec_dir / f"{self.DECK_ID}.json").write_text(json.dumps(
            {"recorded_at": "2026-01-01", "source": source, "rates": {}},
        ))
        self.assertIn(f"[{self.DECK_ID}] wrote 8 candidates", self._run())
        text = self.out_path.read_text(encoding="utf-8")
        pool = json.loads(text)
        self.assertEqual(pool["edhrec_rates"]["source"], source)
        self.assertIn(source, text)
        self.assertEqual(text, json.dumps(pool, indent=2, ensure_ascii=False) + "\n")

    def test_unknown_deck_exits_1_before_the_mirror_is_read(self):
        """A --deck id with no deck.json is named and stops the run before the mirror loads;
        no file is written. The known id's runs above exit 0 and write its pool."""
        before = {p: p.read_bytes() for p in sorted(self.tmp.rglob("*")) if p.is_file()}
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            code = candidate_pool.main(["--deck", "slivers", "--limit", "3"])
        self.assertEqual(code, 1)
        self.assertEqual(
            stderr.getvalue(),
            f"Unknown deck: slivers ({self.tmp / 'commanders' / 'slivers' / 'deck.json'})\n",
        )
        after = {p: p.read_bytes() for p in sorted(self.tmp.rglob("*")) if p.is_file()}
        self.assertEqual(after, before)

    def test_empty_deck_id_exits_1_before_the_mirror_is_read(self):
        """--deck "" (an unset shell variable) is an unknown id like any other."""
        before = {p: p.read_bytes() for p in sorted(self.tmp.rglob("*")) if p.is_file()}
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            code = candidate_pool.main(["--deck", "", "--limit", "3"])
        self.assertEqual(code, 1)
        self.assertEqual(stderr.getvalue(), f"Unknown deck:  ({self.tmp / 'commanders' / 'deck.json'})\n")
        after = {p: p.read_bytes() for p in sorted(self.tmp.rglob("*")) if p.is_file()}
        self.assertEqual(after, before)


def _key_words(key):
    """Words of a key, lower-case: split at separators and camelCase humps."""
    return [w.lower() for w in re.findall(r"[A-Z]?[a-z0-9]+|[A-Z]+(?![a-z])", str(key))]


def _ownership_keys(node, path="$"):
    """Paths of every key at any depth with a word starting with "own" ("owned",
    "ownership", "isOwned", "owned_score"); "score_breakdown" has none."""
    found = []
    if isinstance(node, dict):
        for key, value in node.items():
            if any(word.startswith("own") for word in _key_words(key)):
                found.append(f"{path}.{key}")
            found += _ownership_keys(value, f"{path}.{key}")
    elif isinstance(node, list):
        for i, value in enumerate(node):
            found += _ownership_keys(value, f"{path}[{i}]")
    return found


# The published pool's closed schema, read off generate_for_deck, trim_card and
# score_card (candidate-pool-v8). A key outside these sets fails the guard.
POOL_KEYS = {
    "version", "methodology", "deck_id", "commander", "archetypes", "asymmetric_only",
    "deck_avg_cmc", "deck_color_identity", "bracket", "generated_at",
    "scryfall_mirror_updated_at", "deck_gaps", "deck_archetype_match_counts",
    "archetype_position_weights", "role_pool", "saturation", "role_redundancy",
    "multiplayer_scaling", "edhrec_rates", "candidate_count", "candidates",
}
POOL_OBJECT_KEYS = {
    "saturation": {"threshold", "floor"},
    "role_redundancy": {"threshold", "floor"},
    "multiplayer_scaling": {"boost"},
    "edhrec_rates": {"recorded_at", "source", "count", "max_boost", "rate_saturation"},
}
ROLE_BUCKET_KEYS = {"count", "median"}
CANDIDATE_KEYS = {
    "name", "cmc", "mana_cost", "type_line", "oracle_text", "card_faces", "score",
    "score_breakdown", "matched_archetypes", "game_changer", "deck_role", "strategy_line",
    "mitigates_gap", "edhrec_rate", "pinned", "seeded_for_gap",
}
FACE_KEYS = {"name", "mana_cost", "type_line", "oracle_text"}
BREAKDOWN_KEYS = {
    "density", "cmc_fit", "bracket_fit", "decklist_demoted", "edhrec", "edhrec_rate",
    "multiplayer_scaled", "density_raw", "saturation_penalty", "saturated_archetypes",
    "archetype_position_weights", "anti_synergy_penalty", "anti_synergy_multiplier",
    "anti_synergy_flags", "redundancy_below_roster_median",
}
SATURATED_KEYS = {"archetype", "deck_matches", "multiplier"}
FLAG_KEYS = {"name", "penalty", "multiplier"}
REDUNDANCY_KEYS = {"role", "bucket_count", "bucket_median", "multiplier", "penalty"}


def _schema_errors(pool, archetype_names, roles):
    """Paths of every key outside the published schema. Keys match exactly, so a
    case variant of an allowed key fails too. Archetype-keyed objects take the
    deck's archetype names; role_pool takes the closed role set."""
    errors = []

    def check(node, allowed, path):
        if not isinstance(node, dict):
            errors.append(f"{path} is not an object")
            return
        errors.extend(f"{path}.{key}" for key in node if key not in allowed)

    check(pool, POOL_KEYS, "$")
    for key, allowed in POOL_OBJECT_KEYS.items():
        if pool.get(key) is not None:
            check(pool[key], allowed, f"$.{key}")
    for key in ("deck_archetype_match_counts", "archetype_position_weights"):
        check(pool.get(key, {}), archetype_names, f"$.{key}")
    role_pool = pool.get("role_pool", {})
    check(role_pool, roles, "$.role_pool")
    for role, bucket in role_pool.items():
        check(bucket, ROLE_BUCKET_KEYS, f"$.role_pool.{role}")
    for i, entry in enumerate(pool.get("candidates", [])):
        path = f"$.candidates[{i}]"
        check(entry, CANDIDATE_KEYS, path)
        for j, face in enumerate(entry.get("card_faces") or []):
            check(face, FACE_KEYS, f"{path}.card_faces[{j}]")
        breakdown = entry.get("score_breakdown", {})
        check(breakdown, BREAKDOWN_KEYS, f"{path}.score_breakdown")
        for j, item in enumerate(breakdown.get("saturated_archetypes", [])):
            check(item, SATURATED_KEYS, f"{path}.score_breakdown.saturated_archetypes[{j}]")
        check(breakdown.get("archetype_position_weights", {}), archetype_names,
              f"{path}.score_breakdown.archetype_position_weights")
        for j, item in enumerate(breakdown.get("anti_synergy_flags", [])):
            check(item, FLAG_KEYS, f"{path}.score_breakdown.anti_synergy_flags[{j}]")
        if "redundancy_below_roster_median" in breakdown:
            check(breakdown["redundancy_below_roster_median"], REDUNDANCY_KEYS,
                  f"{path}.score_breakdown.redundancy_below_roster_median")
    return errors


class PublishedPoolPrivacyTests(unittest.TestCase):
    """Owner decision 2026-12-01: the published pool carries no ownership. It
    reads only checked-in files, so it needs no private data."""

    ROLES = importlib.import_module("scripts.gate_tags_lib").ROLES

    def test_every_checked_in_pool_keeps_to_the_published_schema(self):
        playbook = json.loads((Path(candidate_pool.DATA_DIR) / "discovery-playbook.json").read_text())
        paths = sorted(Path(candidate_pool.COMMANDERS_DIR).glob("*/candidates.json"))
        self.assertGreater(len(paths), 0)
        for path in paths:
            with self.subTest(deck=path.parent.name):
                pool = json.loads(path.read_text())
                names = {playbook["archetypes"][a]["name"] for a in pool["archetypes"]}
                self.assertEqual(_schema_errors(pool, names, self.ROLES), [])
                self.assertEqual(_ownership_keys(pool), [])

    def test_checker_finds_a_flag_and_a_score_component(self):
        pool = {"candidates": [{"name": "A", "owned": False, "score_breakdown": {"owned": 0.0}}]}
        self.assertEqual(
            _ownership_keys(pool),
            ["$.candidates[0].owned", "$.candidates[0].score_breakdown.owned"],
        )

    def test_schema_refuses_a_renamed_flag(self):
        entry = {"name": "A", "score": 1.0, "score_breakdown": {"density": 1.0}}
        pool = {"candidates": [entry], "role_pool": {"ramp": {"count": 1, "median": 1.0}}}
        self.assertEqual(_schema_errors(pool, set(), self.ROLES), [])
        for key in ("isOwned", "in_collection", "Owned", "Score"):
            with self.subTest(key=key):
                renamed = {"candidates": [{**entry, key: True}]}
                self.assertEqual(_schema_errors(renamed, set(), self.ROLES), [f"$.candidates[0].{key}"])
                in_breakdown = {"candidates": [{**entry, "score_breakdown": {key: 15.0}}]}
                self.assertEqual(
                    _schema_errors(in_breakdown, set(), self.ROLES),
                    [f"$.candidates[0].score_breakdown.{key}"],
                )
        self.assertEqual(
            _schema_errors({"role_pool": {"collection": {"count": 1, "median": 1.0}}}, set(), self.ROLES),
            ["$.role_pool.collection"],
        )
        self.assertEqual(_ownership_keys({"isOwned": True}), ["$.isOwned"])


class OwnershipPrivacyTests(unittest.TestCase):
    """Owner decision 2026-12-01: main() writes candidates.json without ownership,
    byte for byte the same whatever the owned file holds, and, when the owned file
    exists, the private ranking with ownership to PRIVATE_POOL_DIR/{deck}.json.

    Scores from the rules: Deck average mana value 3 (the decklist cards).
    A blinker matches both patterns (density 40), mana value 3 (fit 20), not a
    Game Changer (15): 75. "Removal i" matches one pattern (20), mana value 4 + i
    (fit 17.5 down to 5 at 9), 15: 52.5 down to 40. Weak Blinker: 20 + 5 + 15 = 40.
    The decklist removal cards score 55 fresh (the removal-spot median) and 5 as
    candidates. Ownership adds 15 in the private ranking only.
    """

    DECK_ID = GapSeatTests.DECK_ID
    CLOCK = "2026-01-02T03:04:05+00:00"

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="ownership-")
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.helper = GapSeatTests()
        self.deck_dir = self.tmp / "commanders" / self.DECK_ID
        self.deck_dir.mkdir(parents=True)
        (self.tmp / "playbook.json").write_text(json.dumps(self.helper._playbook()))
        self.public_path = self.deck_dir / "candidates.json"
        self.owned_path = self.tmp / "owned.csv"
        self.private_path = self.tmp / "private" / f"{self.DECK_ID}.json"
        self.limit = 3
        self.stderr = ""
        clock = mock.Mock(wraps=candidate_pool.datetime)
        clock.now.return_value = candidate_pool.datetime.fromisoformat(self.CLOCK)
        patches = [
            mock.patch.object(candidate_pool, name, self.tmp / rel)
            for name, rel in (
                ("MIRROR_FILE", "mirror.json"),
                ("MIRROR_META", "no-meta.json"),
                ("PLAYBOOK_FILE", "playbook.json"),
                ("OWNED_FILE", "owned.csv"),
                ("PRIVATE_POOL_DIR", "private"),
                ("EDHREC_RATES_DIR", "edhrec"),
                ("COMMANDERS_DIR", "commanders"),
            )
        ] + [
            mock.patch.object(candidate_pool, "datetime", clock),
            mock.patch.object(candidate_pool.bracket_lib, "GAME_CHANGERS_FILE", self.tmp / "gc.json"),
        ]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        cards = self.helper._cards(below_removal=6)
        cards += [self.helper._removal(name, 3) for name in ("Deck Removal A", "Deck Removal B")]
        self._write_fixture(
            cards,
            {
                "commander": "Test Commander", "bracket": "4", "archetypes": ["etb-flicker"],
                "decklist": [
                    {"name": "Deck Removal A", "primary_role": "removal-spot"},
                    {"name": "Deck Removal B", "primary_role": "removal-spot"},
                ],
                "candidate_pins": [{"name": "Weak Blinker", "reason": "Test pin."}],
            },
            gap="removal-spot",
        )

    def _write_fixture(self, cards, deck, gap, rates=None, game_changers=()):
        (self.tmp / "mirror.json").write_text(json.dumps(cards))
        (self.deck_dir / "deck.json").write_text(json.dumps(deck))
        (self.deck_dir / "metrics.json").write_text(json.dumps({"gaps": [
            {"role": gap, "actual": 2, "target": 8, "score": 25},
        ]}))
        write_game_changers(self.tmp / "gc.json", game_changers)
        if rates is not None:
            (self.tmp / "edhrec").mkdir(exist_ok=True)
            (self.tmp / "edhrec" / f"{self.DECK_ID}.json").write_text(json.dumps({"rates": rates}))

    def _use_rich_fixture(self):
        """Eight decklist cards of one role, so the removal-spot bucket is
        saturated (8 >= ROLE_SATURATION_THRESHOLD) at a median of 55; a ramp gap
        that only step 2 fills, from the EDHREC file.

        Published, from the rules: Mid Removal 20 + 20 + 15 + EDHREC 5 (12.5%)
        = 60, above the median, not demoted. Removal 0 52.5 is below it: x0.65 =
        34.1. Listed Rock (no archetype, mana value 1) seats in step 2 at
        0 + 15 + 15 + EDHREC 8 = 38. Zero Rock (a Game Changer in a label-3 deck,
        mana value 11, rate 0) scores 0 and is not seated.
        """
        helper = self.helper
        deck_cards = [f"Deck Removal {i}" for i in range(1, 9)]
        cards = helper._cards(below_removal=6)
        cards += [helper._removal(name, 3) for name in deck_cards + ["Mid Removal"]]
        cards += [
            helper._card("Listed Rock", "{T}: Add {C}.", cmc=1, type_line="Artifact"),
            helper._card("Zero Rock", "{T}: Add {C}.", cmc=11, type_line="Artifact"),
        ]
        self._write_fixture(
            cards,
            {
                "commander": "Test Commander", "bracket": "3", "archetypes": ["etb-flicker"],
                "decklist": [{"name": n, "primary_role": "removal-spot"} for n in deck_cards],
            },
            gap="ramp",
            rates={"Mid Removal": 12.5, "Listed Rock": 20.0, "Zero Rock": 0.0},
            game_changers=["Zero Rock"],
        )
        self.limit = 6

    def _run(self, owned, fresh=True):
        """Run main(); `owned` None means no owned file. `fresh` deletes the
        output files first. Returns the published and private bytes (None when
        absent); the run's stderr is in self.stderr."""
        if fresh:
            for path in (self.public_path, self.private_path):
                path.unlink(missing_ok=True)
        self.owned_path.unlink(missing_ok=True)
        if owned is not None:
            rows = "".join(f"{name},1\n" for name in owned)
            self.owned_path.write_text("name,quantity\n" + rows)
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            code = candidate_pool.main(["--deck", self.DECK_ID, "--limit", str(self.limit)])
        self.stderr = stderr.getvalue()
        self.assertEqual(code, 0)
        public = self.public_path.read_bytes() if self.public_path.exists() else None
        private = self.private_path.read_bytes() if self.private_path.exists() else None
        return public, private

    def _files(self):
        return {p: p.read_bytes() for p in sorted(self.tmp.rglob("*")) if p.is_file()}

    OWNED_A = ("Blinker 1", "Removal 5", "Deck Removal A")
    OWNED_B = ("Removal 0", "Weak Blinker", "Deck Removal B")

    def test_published_pool_is_byte_identical_whatever_the_owned_file_holds(self):
        self._use_rich_fixture()
        owned_a = ("Blinker 1", "Removal 5") + tuple(f"Deck Removal {i}" for i in range(1, 6))
        owned_b = ("Zero Rock", "Removal 0", "Weak Blinker", "Mid Removal")
        public_a, private_a = self._run(owned_a)
        public_b, private_b = self._run(owned_b)
        public_none, private_none = self._run(None)
        self.assertEqual(public_a, public_none)
        self.assertEqual(public_b, public_none)
        self.assertIsNone(private_none)
        pool = json.loads(public_none)
        self.assertEqual(_ownership_keys(pool), [])
        self.assertEqual(pool["generated_at"], self.CLOCK)
        # The published run goes through both branches.
        by_name = {c["name"]: c for c in pool["candidates"]}
        self.assertEqual(
            [(c["name"], c["score"]) for c in pool["candidates"]],
            [("Blinker 0", 75.0), ("Blinker 1", 75.0), ("Blinker 2", 75.0), ("Mid Removal", 60.0),
             ("Weak Blinker", 40.0), ("Removal 0", 34.1), ("Listed Rock", 38.0)],
        )
        self.assertEqual(pool["role_pool"], {"removal-spot": {"count": 8, "median": 55.0}})
        self.assertNotIn("redundancy_below_roster_median", by_name["Mid Removal"]["score_breakdown"])
        self.assertEqual(by_name["Removal 0"]["score_breakdown"]["redundancy_below_roster_median"]["bucket_median"], 55.0)
        self.assertEqual(by_name["Listed Rock"]["seeded_for_gap"], "ramp")
        # The controls: each owned set moves those branches in the private ranking.
        # A: five decklist cards owned, median (70 + 70) / 2 = 70, so Mid Removal (60) is demoted.
        # B: Mid Removal owned (75), median 55, not demoted; Zero Rock owned scores 15 and seats.
        private_a = {c["name"]: c for c in json.loads(private_a)["candidates"]}
        private_b = {c["name"]: c for c in json.loads(private_b)["candidates"]}
        self.assertIn("redundancy_below_roster_median", private_a["Mid Removal"]["score_breakdown"])
        self.assertNotIn("redundancy_below_roster_median", private_b["Mid Removal"]["score_breakdown"])
        self.assertNotIn("Zero Rock", private_a)
        self.assertEqual(private_b["Zero Rock"]["seeded_for_gap"], "ramp")
        self.assertEqual(private_b["Zero Rock"]["score"], 15.0)

    def test_published_pool_scores_without_ownership(self):
        pool = json.loads(self._run(self.OWNED_A)[0])
        self.assertEqual(
            [(c["name"], c["score"]) for c in pool["candidates"]],
            [("Blinker 0", 75.0), ("Blinker 1", 75.0), ("Blinker 2", 75.0),
             ("Removal 0", 52.5), ("Removal 1", 50.0), ("Removal 2", 47.5),
             ("Removal 3", 45.0), ("Removal 4", 42.5), ("Weak Blinker", 40.0)],
        )
        self.assertEqual(pool["role_pool"], {"removal-spot": {"count": 2, "median": 55.0}})
        self.assertEqual(pool["methodology"], "candidate-pool-v8")

    def test_private_ranking_carries_the_flag_and_the_15(self):
        _public, private = self._run(self.OWNED_A)
        self.assertIsNotNone(private)
        pool = json.loads(private)
        by_name = {c["name"]: c for c in pool["candidates"]}
        self.assertEqual(
            [(c["name"], c["score"], c["owned"]) for c in pool["candidates"]],
            [("Blinker 1", 90.0, True), ("Blinker 0", 75.0, False), ("Blinker 2", 75.0, False),
             ("Removal 5", 55.0, True), ("Removal 0", 52.5, False), ("Removal 1", 50.0, False),
             ("Removal 2", 47.5, False), ("Removal 3", 45.0, False), ("Weak Blinker", 40.0, False)],
        )
        self.assertEqual(by_name["Blinker 1"]["score_breakdown"]["owned"], 15.0)
        self.assertEqual(by_name["Blinker 0"]["score_breakdown"]["owned"], 0.0)
        self.assertEqual(by_name["Removal 5"]["seeded_for_gap"], "removal-spot")
        self.assertIs(by_name["Weak Blinker"]["pinned"], True)
        # Deck Removal A scores 55 + 15 fresh: the median of 70 and 55.
        self.assertEqual(pool["role_pool"], {"removal-spot": {"count": 2, "median": 62.5}})

    def test_private_ranking_has_the_published_shape(self):
        public, private = self._run(self.OWNED_A)
        self.assertIsNotNone(private)
        public, private = json.loads(public), json.loads(private)
        self.assertEqual(list(private), list(public))
        public_keys = {k for c in public["candidates"] for k in c}
        private_keys = {k for c in private["candidates"] for k in c}
        self.assertEqual(private_keys - public_keys, {"owned"})
        self.assertEqual(public_keys - private_keys, set())

    def test_no_owned_file_writes_no_private_file(self):
        public, private = self._run(None)
        self.assertIsNone(private)
        self.assertFalse((self.tmp / "private").exists())
        self.assertEqual(len(json.loads(public)["candidates"]), 9)

    # Trust boundary: the private ranking lands only in PRIVATE_POOL_DIR.

    def test_deck_id_must_be_a_deck_folder_name(self):
        """A path that reaches the deck folder is refused before anything runs.
        An absolute one made the private file name drop PRIVATE_POOL_DIR, so the
        ranking landed beside the published pools."""
        self.owned_path.write_text("name,quantity\nBlinker 1,1\n")
        for deck in (str(self.deck_dir), f"./{self.DECK_ID}", f"../commanders/{self.DECK_ID}", f"{self.DECK_ID}/"):
            with self.subTest(deck=deck):
                before = self._files()
                stderr = io.StringIO()
                with contextlib.redirect_stderr(stderr):
                    code = candidate_pool.main(["--deck", deck, "--limit", "3"])
                self.assertEqual(code, 1)
                self.assertTrue(stderr.getvalue().startswith(f"Unknown deck: {deck} ("), stderr.getvalue())
                self.assertEqual(self._files(), before)

    def test_writer_refuses_a_private_ranking_at_the_published_path(self):
        """A caller that hands the owned set to the published pass is stopped
        before candidates.json is written."""
        self.owned_path.write_text("name,quantity\nBlinker 1,1\n")
        real = candidate_pool.generate_for_deck

        def leaky(deck_id, deck, cards, mirror_index, playbook, _owned, *rest):
            return real(deck_id, deck, cards, mirror_index, playbook, {"Blinker 1"}, *rest)

        with (
            mock.patch.object(candidate_pool, "generate_for_deck", leaky),
            contextlib.redirect_stderr(io.StringIO()),
            self.assertRaisesRegex(ValueError, r"candidate-pool-v8\+owned.*candidates\.json"),
        ):
            candidate_pool.main(["--deck", self.DECK_ID, "--limit", "3"])
        self.assertFalse(self.public_path.exists())

    def test_writer_puts_a_private_ranking_only_in_the_private_folder(self):
        private = {"methodology": f"{candidate_pool.METHODOLOGY_VERSION}+owned", "candidates": []}
        other = {"methodology": "candidate-pool-v7", "candidates": []}
        (self.tmp / "private" / "sub").mkdir(parents=True)
        for payload, path in (
            (private, self.public_path),
            (private, self.tmp / "elsewhere.json"),
            (private, self.tmp / "private" / "sub" / "deck.json"),
            (other, self.public_path),
        ):
            with self.subTest(methodology=payload["methodology"], path=str(path.relative_to(self.tmp))):
                with self.assertRaisesRegex(ValueError, "refusing to write"):
                    candidate_pool.write_candidates(path, payload)
                self.assertFalse(path.exists())
        self.assertTrue(candidate_pool.write_candidates(self.tmp / "private" / "deck.json", private))

    def test_private_folder_ignores_itself(self):
        """The folder is ignored in any checkout, whatever its root .gitignore says."""
        self._run(self.OWNED_A)
        ignore = self.tmp / "private" / ".gitignore"
        self.assertTrue(ignore.exists())
        self.assertIn("*", ignore.read_text().splitlines())
        ignore.write_text("something-else\n")
        self._run(self.OWNED_A)
        self.assertIn("*", ignore.read_text().splitlines())

    # No stale private ranking.

    def test_a_run_without_the_owned_file_removes_the_old_private_ranking(self):
        _public, private = self._run(self.OWNED_A)
        self.assertIsNotNone(private)
        _public, private = self._run(None, fresh=False)
        self.assertIsNone(private)
        self.assertIn(f"[{self.DECK_ID}] removed {self.private_path}", self.stderr)

    def test_a_deck_with_no_pool_removes_its_old_private_ranking(self):
        _public, private = self._run(self.OWNED_A)
        self.assertIsNotNone(private)
        deck = json.loads((self.deck_dir / "deck.json").read_text())
        deck["archetypes"] = []
        (self.deck_dir / "deck.json").write_text(json.dumps(deck))
        _public, private = self._run(self.OWNED_A, fresh=False)
        self.assertIsNone(private)
        self.assertIn(f"[{self.DECK_ID}] removed {self.private_path}", self.stderr)


if __name__ == "__main__":
    unittest.main()
