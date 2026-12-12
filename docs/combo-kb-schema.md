# Combo Lab Knowledge-Base Schema (DEC-476 Phase 1 / DEC-488)

The per-card semantic layer the Combo Lab's Tier-C synergy engine (Phase 2) and
Tier-B verifier (Phase 3) consume. This document is the contract those phases
build on: storage layout, field semantics, provenance encoding, and version
stamps. It implements PRD §7.2 (KB-1..KB-7), DR-1/DR-2, and the enforced Tier-B
provenance gate (build-plan decision 6b).

## 1. Storage layout

```
data/combo-kb/
  ontology.json            # versioned feature/resource/event/guard ontology (source of truth)
  meta.json                # build meta: versions, counts, provenance + feature histograms
  entries/{shard}.json     # KB entries, sharded by oracle_id[:2] (256 shards)
  ontology-gaps.json       # QE-3 gap log (written by the classifier when a mechanic is unmodelled)
```

- Committed artifacts are **plain JSON, `sort_keys=True`, `indent=2`**, one
  trailing newline — stable key order so git packs delta-compress the weekly/
  per-set diff (Phase-0 precedent). Full-pool KB is ~41 MB across 256 shards,
  well under the ~150 MB working-tree gate.
- Sharding by `oracle_id[:2]` keeps each shard ~120 cards at full coverage and
  lets later phases fetch only the shards they need (same lever as the Spellbook
  details tree).
- The KB does **not** duplicate oracle text — entries reference cards by
  `oracle_id`; full oracle data lives in `priv_data/scryfall-oracle.json`
  (DR-1) and is joined by tools that need it (QA, classifier).

## 2. Ontology (`ontology.json`)

Versioned artifact (`version`, semver; 1.2.1 since 2026-12-11). The file itself
is the source and is edited by hand (the generator script was removed in 1.2.0).
Bump the version and append to its `changelog` whenever a feature, resource,
event, guard or qualifier changes (RSK-3 ontology drift; QE-3 gap review each set
release).

| Block | Meaning | PRD |
|---|---|---|
| `resources` | Typed game-state quantities; `finite_zone` flags library/graveyard/exile | 6.1 |
| `events` | First-class typed occurrences trigger rules key on | 6.2 |
| `guards` | Non-consumable preconditions (zone, timing, control, summoning-sickness) with detection patterns | 6.3 |
| `features` | provides/wants/ambient vocabulary with regex patterns, scalar magnitude extractors, and `pairs_with` edges | 6.4, KB-1/2/3 |
| `qualifiers` | Loop qualifiers (1.2.0): per role, the closed fields and value sets the extractor writes on graveyard-return items and activated records (§3) | — |

1.2.1 removed three `pairs_with` pairings: damage ↔ ping_outlet, drain ↔
etb_trigger and dies_trigger ↔ drain (owner decision 2026-12-11; evidence in the
changelog); the same table feeds paste mode and the Add a Synergy search.

v1 covers every KB-3 mandated trigger economy: ETB, dies, LTB, cast, sacrifice
(outlet and fodder **separately**), blink/flicker, untap, tap-ability, token
creation, mill, drain/lifegain, cost reduction, trigger doubling, recursion —
plus the combo backbone (mana add/sink, draw, damage, counters/proliferate,
extra turns, anthem). Features are seeded from the 15-role taxonomy
(`docs/role-taxonomy.md`, cross-referenced via `role_hint`).

## 3. KB entry (`entries/{shard}.json`)

Each entry is one card:

```jsonc
{
  "oracle_id": "...",          // join key to the Scryfall mirror
  "name": "Ashnod's Altar",
  "type_line": "Artifact",
  "mana_cost": "{3}", "cmc": 3.0,
  "color_identity": [],
  "is_dfc": false,

  // provides/wants/ambient: typed feature items with scalar magnitude (KB-2)
  "provides": [
    {"feature": "mana_add", "economy": "mana", "magnitude": 2,
     "provenance": "deterministic", "evidence": "Add {C}{C"},
    {"feature": "sac_outlet", "economy": "sacrifice", "magnitude": 1,
     "provenance": "deterministic", "evidence": "Sacrifice a creature:"}
  ],
  "wants": [ ... ],
  "ambient": [ ... ],          // continuous modifiers (cost reducers, doublers, anthems)

  "events_emitted": ["sacrifice"],           // PRD 6.2
  "triggers": [                               // raw When/Whenever/At clauses + guard flag
    {"trigger": "when this creature enters", "guarded": false, "provenance": "deterministic"}
  ],
  "costs": {                                  // structural + activated-ability costs
    "mana_cost": "{3}", "mana_value": 3.0,
    "activated": [                            // one record per ability (det-1.1.0)
      {"cost": "Sacrifice a creature",        // the cost prefix, as before
       "line": "Sacrifice a creature: Add {C}{C}.",
       "qualifiers": {"activation_condition": "none", "transfers_control": false,
                      "needs_untapped": false, "face": "front"},
       "provenance": "deterministic"}
    ]
  },
  "guards": [ {"guard": "control_requirement", "provenance": "deterministic"} ],

  "field_provenance": { "provides": "deterministic", "costs": "deterministic", ... },  // KB-4
  "provenance_summary": { "deterministic": 3 },
  "needs_llm": false,                          // true → awaits offline classifier
  "ontology_version": "1.2.1",
  "extractor_version": "det-1.1.0",
  "corpus_version": "2026-08-15T09:01:55.591+00:00"
}
```

DFCs (`is_dfc: true`) are extracted across **all faces** (PRD IN-5): the land
face of a modal DFC contributes `mana_add`, the spell face its triggers. Entries
are keyed by full Scryfall name; coverage matching aliases every face so a
decklist naming either face resolves (see §6).

**Activated records (det-1.1.0).** `costs.activated` holds one record per
activated ability: `cost` (the text before the colon, cut at 80 characters, as
before det-1.1.0), `line` (the whole ability, reminder text removed) and the
outlet `qualifiers`. Two abilities with the same cost are two records, which the
outlet rule reads one by one; every reader that prices costs (the untap cost, the
blink cost, the prerequisites; `MemberModel.activated` and its TS mirror) reads each
distinct cost once, compared lower-cased, in KB order, as before.

**Loop qualifiers (ontology 1.2.0).** Closed fields the deterministic extractor
(`build_combo_kb.extract_qualifiers`, `outlet_qualifiers`) reads off the oracle
text and type line by pattern, never by card name, and writes as `qualifiers` on
each deterministic item of a role's features and on each activated record. Every
value set includes `unknown` (the text does not decide the value); the verifier
never closes a loop on an unknown or missing field. The definitions of every value
are in `tests/fixtures/loop_qualifiers.json` `_about`; `ontology.json` `qualifiers`
holds the sets and `combo_kb_lib.qualifier_errors` checks them.

| Role (items) | Field | Values |
|---|---|---|
| reanimator (`etb_reanimate`, `aura_fetch`) | `returns` | list of `artifact`, `battle`, `creature`, `enchantment`, `land`, `planeswalker`, `permanent`, `nonland_permanent`, `aura`, `equipment` |
| | `condition` | `none`, `revolt`, `coven`, `kicked`, `mana_spent`, `raid`, `other` |
| | `from_zones` | list of `graveyard`, `hand` |
| | `life_cost` | `none`, `payment`, `loss` |
| death-return partner (`death_return`) | `return_on` | `dies`, `other` |
| | `creature_returns_to` | `battlefield`, `hand`, `other` |
| | `reachable_zones` | list of `battlefield`, `exile`, `graveyard`, `hand`, `library` |
| | `returns_tapped` | true, false |
| entry-exile partner (`exile_until_leaves`) | `exile_on` | `enters`, `other` |
| | `exile_subject` | `any_creature`, `own_creature`, `opponent_creature`, `restricted`, `other` |
| | `exile_excludes` | creature subtypes as printed: non-empty for `restricted`, [] (or [`unknown`]) for every other subject |
| | `return_on` | `leaves`, `other` |
| outlet (`costs.activated[]`) | `activation_condition` | `none`, `timing`, `condition` |
| | `transfers_control` | true, false (unknown: a "gain(s) control of" another object) |
| | `needs_untapped` | true, false (true on no KB card the loop reads today: the one such card, Betrothed of Fire, is an Aura, which is no loop outlet) |
| | `face` | `front`, `back_transformed`, `back_modal` |

**The whole-ability rule** (review rounds 3 and 4, 2026-12-11). The extractor is
a text reader, not a proof: the hand-read fixture and its guard (below) are the
check. A graveyard-return block holds definite values only when the whole ability
paragraph that does the work, every sentence of it from its trigger word (or
activation cost) to its last full stop, is consumed by a template built only from
the parts listed in `build_combo_kb.LOOP_TEMPLATE_PARTS` (and the ability words
in `ABILITY_WORDS`); otherwise every field of the block is `unknown`. Words the
template does not consume include any words before a dash that are not a listed
ability word ("Max speed — "), an "if …" between a death or exile trigger and its
effect, a payment or "If you do" gate, another action before the return ("exile
this Aura, then return …"), an unlisted further sentence ("This ability triggers
only once each turn."), a return that waits for a later step, and a mana-value cap
of X. Three checks read beyond the paragraph: a reanimator's cap (a number, or
none for the feature default of 99) must equal the bound the verifier reads off
the feature's magnitude, which is taken from the first cap on the card and reads a
magnitude of 0 as 1, else the block is unknown; a death-return card's other lines
that name the card itself, other than the listed self lines, make
`reachable_zones` unknown; and a separate leaves trigger sets an exile's
`return_on` only on the face of the exiling ability. Inside a consumed paragraph,
a part the template reads but the closed values do not name is `other` where the
set has it: a reanimator's "if …" on its own enters trigger that is not one of the
listed conditions, a death trigger on another subject, a requirement on the exiled
creature ("with shadow"). Each part was read off a card in the fixture:

| Role | Part | Wording (card) |
|---|---|---|
| reanimator, exile_until_leaves | ability words | "Raid — " (Timely Hordemate), "Revolt — " (Renegade Rallier), "Coven — " (Redemption Choir), "Medicus Ministorum — " (Sister Hospitaller), dropped before the ability |
| reanimator | trigger | "When/Whenever this creature (or its name) enters [or attacks]" (Karmic Guide, Sun Titan, Danitha, Benalia's Hope) |
| | condition | "if it was kicked", "if {W}{W} was spent to cast it", "if you attacked this turn", the revolt and coven wordings (Nullpriest of Oblivion, Emptiness, Timely Hordemate, Renegade Rallier, Redemption Choir) |
| | lead | "choose one — " with a "•" mode (Brotherhood Outcast); "you may " (Sun Titan) |
| | effect | "return target … card [with mana value N or less] from your graveyard to the battlefield" (Angel of Indemnity); "put an … card from your hand or graveyard onto the battlefield" (Danitha); "search your graveyard, hand, and/or library for an … card and put it onto the battlefield" (Boonweaver Giant) |
| | tail | " attached to <this card>" (Danitha, Boonweaver Giant) |
| | sentences | "It gains haste." and "Sacrifice it at the beginning of the next end step." (Balduvian Atrocity, Kami of Industry); "That creature can't attack or block for as long as you control this creature." (Extraction Specialist); "You gain life equal to its mana value." (Sister Hospitaller); "If you search your library this way, shuffle." (Boonweaver Giant); "You lose life equal to that card's mana value." (Phyrexian Delver; `life_cost` `loss`) |
| death_return | trigger | "When enchanted creature dies" (Minion's Return), "When enchanted permanent dies or is put into exile" (Kaya's Ghostform), "Whenever a creature is put into your graveyard from the battlefield" (Angelic Renewal) |
| | lead | "you may sacrifice this enchantment. If you do, " (Angelic Renewal) |
| | effect | "return it/that card to the battlefield" (Changing Loyalty, Angelic Renewal) |
| | tails | " tapped" (Ferocity of the Hunt); " under your/its owner's control" (False Demise, Abduction); " with a +1/+1 counter on it" (Unholy Indenture); ", then return this card to the battlefield transformed under your control" (Journey to Eternity) |
| | sentences | "Return this card to the battlefield attached to that creature at the beginning of the next end step." (Gift of Immortality) |
| | self lines | "When this Aura is put into a graveyard from the battlefield, return it to its owner's hand." (Fool's Demise; `reachable_zones` adds hand); "When this Aura enters, untap enchanted creature." (Abduction) |
| exile_until_leaves | head | "When this creature enters, " (Fiend Hunter, `exile_on` `enters`); any other trigger or an activation cost (Lunarch Inquisitors, Grasping Giant, Voyager Staff: `other`) |
| | lead | "you may " (Fiend Hunter); "sacrifice it unless you " (Wormfang Drake) |
| | effect | "exile [up to one] [another/other] [target] [non-<Subtype>] creature [or artifact]" with "you control [other than this creature]", "an opponent controls" (after "choose", Turncoat Kunoichi) or a requirement; " until this creature leaves the battlefield" (All-Fates Stalker) |
| | sentences | "Exile that creature until this creature leaves the battlefield." after "choose" and "If this creature's sneak cost was paid, instead exile the chosen creature." (Turncoat Kunoichi); "You may cast that card for as long as it remains exiled, and mana of any type can be spent to cast that spell." (Hostage Taker); "Return the exiled card to the battlefield under its owner's control at the beginning of the next end step." (Voyager Staff; `return_on` `other`) |
| | leaves line | a separate whole ability on the same face, "When this creature leaves the battlefield, return the exiled card to the battlefield under its owner's control." (Faceless Butcher; `return_on` `leaves`) |
| outlet | sentences | after the cost, each sentence about activating the ability or about the card's abilities (any form of "activat-", "this ability", an ability that costs more or less) must be "Activate [this ability] only <timing>" with a listed timing (`timing`), "Any player may / Only you may activate this ability" (neutral) or hold "only if" (`condition`); any other makes `activation_condition` unknown |

`transfers_control` reads every "gain(s) control of" in the whole ability (true
only when the object is the card itself, unknown for another object), and `line`
holds the whole ability, every "•" mode below it whatever ends its first line.
`tests/test_combo_kb.py` appends an unlisted sentence to every line of each of the
110 fixture cards (their text is in `tests/fixtures/loop_qualifier_texts.json`)
and checks that every graveyard-return block turns unknown and the
`activation_condition` of every ability step 1's free-outlet rule accepts does too;
as printed, each card must read its hand-read block.

**Known limits.** No field or pattern covers these; a hand reader adding a card
must look for them (the fixture's `_about` lists the same):

- An Enchant restriction on a death-return Aura ("Enchant creature you control", "Enchant non-Zombie creature"): whether it can be attached to the reanimator is not checked.
- A restriction on the outlet printed on a line of its own other than a once-a-turn limit ("This creature's activated abilities can't be activated more than twice each turn.", "... can be activated only if you control an artifact."): only the ability's own sentences are read. A once-a-turn limit is covered anywhere on the card: "once each turn", "once per turn" or "for the first time each turn" gives the card the `once_per_turn` guard, and step 1's free-outlet rule accepts no ability of a card with it, whatever the guard's provenance.
- A replacement or trigger on another permanent (another card in the deck, or one an opponent controls) that changes where the returned creature or the Aura goes.
- A line that moves the death-return card without naming it as "this Aura", "this card", "this enchantment", "this permanent", "this artifact", "this land" or its name.


Their provenance is the item's (deterministic), so Tier B may read them (§4).
`build_tier_b_index.py` checks every KB entry's qualifiers
(`combo_kb_lib.entry_qualifier_errors`) and version stamps before it chooses the
cards it ships, and stops on a value outside its set, a `restricted` subject with
no exclusion or an exclusion on another subject, a Tier-B-eligible (deterministic
or human-reviewed) graveyard-return item with no block, an entry with no
`oracle_id` or a blank one, a graveyard-return card with no mana value (`cmc`) or one that is not a finite, non-negative number, more than one ontology, extractor or corpus version across the KB,
and a card with an ability step 1's free-outlet rule accepts whose type line has
no front face. It ships them as `q` on the graveyard-return items and on the
activated records step 1's free-outlet rule accepts, with the type line of a card
that has such a record (the loop refuses an Aura outlet by its type line) and the
type line and mana value of a card with a graveyard-return item in `provides`,
`wants` or `ambient`. Who reads them: `docs/combo-verifier.md` §2 (the
graveyard-return family). Outlet qualifiers are checked against hand-read values
only for the abilities step 1's free-outlet rule accepts, and the index ships `q`
only on those; on every other activated record they are unverified extractor
output that no code reads.

**The fixture guard.** `tests/fixtures/loop_qualifiers.json` holds the values read
by hand off each card's text for every KB card with a Tier-B-eligible
graveyard-return feature (on a deterministic or human-reviewed item; an llm item
alone selects no card) or that step 1's free-outlet rule accepts (110 cards on
2026-12-11).
`tests/test_combo_verifier.py` compares the KB with it card by card
(`test_kb_qualifiers_equal_the_hand_read_fixture`): every role the KB card has and
every role block the entry has, and for an outlet every ability step 1's rule
accepts. An entry holds one `outlet` block: no KB card has two abilities that rule
accepts, so a card that gains a second one fails the check until its fixture form
is decided. `TestLoopFixtureGuard` fails, naming the card, when such a KB card has
no fixture entry, when its entry lacks the block of a role the card has, or when a
fixture entry names a card the KB no longer holds. The rule for whoever adds a card
is in `AGENTS.md` (Deck Rules).

## 4. Provenance encoding (KB-4) and the Tier-B gate

Every provenance-bearing item records **which extraction path produced it**, so
any downstream claim audits back to its inputs. Vocabulary
(`scripts/combo_kb_lib.py`):

| Provenance | Source | Tier-B eligible? |
|---|---|---|
| `deterministic` | Mechanical regex over oracle/type/cost | **Yes** |
| `human-reviewed` | Human sign-off (KB-7 elevated review) | **Yes** |
| `llm` | Offline per-card classifier (KB-5) | No — caps finding at Tier C until reviewed |
| `community-tag` | Scryfall Tagger stream (DR-2) | No — community-maintained, incomplete |

**The gate (build-plan decision 6b, board default = ENFORCED):** a Tier-B
verdict (Phase 3) may consume **only** `deterministic` or `human-reviewed`
items. `combo_kb_lib.tier_b_view(entry)` returns the filtered, Tier-B-legal view
of an entry plus a `tier_b_capped` list naming every field that had an
llm/community-tag item dropped — a finding relying on a dropped item must be
presented at Tier C, never Tier B. This is conservative by construction: it can
only withhold a "verified" label, never inflate one (QE-4 worst-failure-class
ordering; EI-4 tier inflation is release-blocking). The verifier reads the
`once_per_turn` guard whatever its provenance, because a guard only withholds a
loop. The rule is unit-tested in
`tests/test_combo_kb.py`.

## 5. Build pipeline & version stamps

| Step | Script | Output |
|---|---|---|
| 1. Author ontology | edit `ontology.json` by hand | `ontology.json` (v1.2.1) |
| 2. Deterministic extraction | `build_combo_kb.py` | `entries/*.json`, `meta.json` |
| 3. Offline LLM enrichment (`needs_llm`) | `classify_combo_kb.py --emit-batch [--names-file wave.txt]` / `--apply` | enriched entries + `ontology-gaps.json` + refreshed `meta.json` |
| 4. Sampling QA | `kb_sampling_qa.py` | pass rates + human-review worksheet |
| 5. Coverage gate | `check_kb_coverage.py` | stage-1 / stage-full pass/fail |

Two merge scripts add to the committed entries without a full rebuild (which would
wipe the LLM enrichment): `merge_kb_new_cards.py` inserts new cards, and
`merge_loop_qualifiers.py` wrote the det-1.1.0 additions (the qualifiers, one
activated record per ability, `line`) and the 1.2.0 / det-1.1.0 stamps into every
existing entry (2026-12-11).

**Stage-2 wave enrichment (`--names-file`).** Full-coverage LLM enrichment runs
in reviewable waves: `--names-file` restricts `--emit-batch` to a targeted set
(card names — front-face or full DFC name — or oracle_ids; `#` comments and
blanks ignored), fleet-first then by Spellbook variant-membership rank. `--apply`
merges responses, then:
- clears `needs_llm` for **every processed card** — an empty (no-feature) result
  is a valid "no combo-economy features" verdict (pure removal/counter/ramp), so
  waves converge toward `needs_llm` = 0. `classifier_version` is the audit stamp.
- refreshes `meta.json` dynamic counts (`needs_llm_count`,
  `deterministic_signal_count`, `llm_classified_count`, provenance/feature
  histograms) so meta never lies about coverage after enrichment.
- merges (de-duplicated) into `ontology-gaps.json` so prior waves' gaps persist.

llm-provenance items remain **not Tier-B eligible** until human-reviewed
(§Provenance); their `evidence` is model rationale, not a verbatim oracle
snippet, so the auto-QA grounding check (which requires verbatim snippets) scopes
to deterministic items only.

Three version stamps travel on every entry and in `meta.json`:
`ontology_version` (semantic model), `extractor_version` (deterministic pass),
and `corpus_version` (Scryfall mirror timestamp, DR-1/DR-7). Tier-B verdicts in
Phase 3 record the entry versions they consumed (DB-6 provenance chain: verdict
→ entry → extraction path). Since 2026-12-11 every entry is stamped 1.2.1 /
det-1.1.0 and so are the files built from them (`tier-b-index.json`,
`feature-index.meta.json`, `synergy-config.json`, each deck's `tier-b-loops.json`
and `synergy-candidates.json`); `build_tier_b_index.py` refuses a KB of mixed
versions. The browser's fetch keys for `feature-index.json` and `tier-b-index.json`
carry all three stamps (from `feature-index.meta.json`), so a rebuild that changes
only the ontology or extractor version is fetched afresh.

## 6. Coverage (`check_kb_coverage.py`) — the two-stage Phase-1 gate

"Covered" = a KB entry exists for the card (existence, not LLM completeness).

- **Stage 1 (Phase-2 entry gate, deterministic):** every fleet-decklist card +
  the top-2,000 cards by Spellbook variant-membership count (computed from
  `data/spellbook/matcher-index.json`).
- **Stage full (Phase-4 entry gate):** every Commander-legal card in the mirror
  (32,652 in the mirror of 2026-12-09).

The check aliases every DFC face, so a decklist line naming either face (e.g.
"The Invincible Iron Man" for `Tony Stark // The Invincible Iron Man`) resolves.
Coverage is existence only: a face several cards share (`Omit Variables`, the
back face of three) counts as covered as soon as one KB entry carries it, though
the Combo Lab engines resolve that face alone to no card (`docs/combo-synergy.md`
§2). The full stage also requires each card's full name, so every card with the
face needs its own entry there.

## 7. Extending per set release (QE-3 / RSK-3)

1. Refresh the mirror (`refresh_scryfall_mirror.py`) → new `corpus_version`.
2. Gap review: run the classifier over new cards; anything unmodelled lands in
   `ontology-gaps.json`. Extend `ontology.json` (bump version + changelog) to
   cover new mechanics; log residual blind spots as user-visible at the
   corpus-version level.
3. Rebuild deterministic entries, re-run sampling QA, re-run the coverage gate.
4. Re-calibrate ranking when the ontology version changes (QE-6, Phase 3).

A full `build_combo_kb.py` run wipes the committed LLM enrichment. To add only
the cards the coverage gate names, run
`uv run python scripts/merge_kb_new_cards.py 'FULL CARD NAME' ...`: it inserts
each card's deterministic entry into its shard, leaves every existing entry as it
is, and recomputes the `meta.json` counts. Each name is a card's full name or, for
a two-faced card, its front-face name (`Bloodline Recollector // Ancestral
Craving` or `Bloodline Recollector`); a back-face name such as `Ancestral
Craving`, which `check_kb_coverage.py` can print for a two-faced commander, is
refused and nothing is written. Entries merged this way are extracted from the
current mirror but carry the KB's existing `corpus_version`, because
`build_tier_b_index.py` requires a single corpus version across the KB. Then
rebuild the derivatives (`docs/combo-synergy.md` §6, and `build_tier_b_index.py`).
