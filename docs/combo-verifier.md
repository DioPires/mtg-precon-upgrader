# Combo Lab — Tier-B loop verifier (closure model)

DEC-501 (DEC-476 Phase 3). The deterministic loop verifier is the Combo Lab's
Tier-B layer: it decides whether a small candidate loop **closes** under an
explicit semantic model, classifies the closing loop, computes its prerequisites
and (on failure) its deficit vector, and records a full provenance chain. It is the
single most soundness-sensitive component in the product — a false Tier-B positive
is the worst failure class (PRD QE-4.1) — so this document states the model, the
per-template soundness argument, and the measured recall, in full.

Source of truth: [`scripts/combo_verifier_lib.py`](../scripts/combo_verifier_lib.py).
Fleet precompute: [`scripts/build_tier_b_candidates.py`](../scripts/build_tier_b_candidates.py)
→ `data/commanders/{id}/tier-b-loops.json`. Regression + calibration:
[`scripts/qe1_regression.py`](../scripts/qe1_regression.py). Tests:
[`tests/test_combo_verifier.py`](../tests/test_combo_verifier.py).

## 1. The closure model (PRD 6.1–6.5)

A **candidate loop** is a small set of cards (2–3 cycle pieces plus any number of
ambient modifiers, DB-3) intended to return to a re-executable state. The verifier
models each member from its **Tier-B knowledge-base view** — the deterministic /
human-reviewed items only (see §4) — as:

- **mana produced** per activation (from `mana_add` magnitude, a deterministic pip
  count);
- **priced costs** (activated-ability mana costs, parsed strictly: see §3);
- **events emitted** (`etb`, `dies`, `untap`, `sacrifice`, …);
- **triggers** consumed (event-pattern → effect);
- **guards** (zone / timing / control / summoning-sickness);
- **feature roles** (`untap_permanent`, `blink`, `sac_outlet`, …).

A candidate **closes under the model** (PRD 6.5) when, over one iteration:

1. **Piece recurrence** — every cycle piece returns to an executable state;
2. **Resource solvency** — every consumed resource has net delta ≥ 0;
3. **Strict gain** — at least one accumulator has net delta > 0;
4. **Finite-zone soundness** — a finite zone (library/graveyard/exile) that is
   net-consumed makes the loop **bounded** with a derived iteration count, not
   infinite.

A loop that closes under the model is **verified** only where Commander Spellbook
lists it (§5); otherwise it is a computed loop, not verified.

### Classification: the pair (k, finite-zone bound)

Per the plan's recorded clarification, classification is the pair
**(turn-cost k, finite-zone bound)**, not three exclusive classes:

- **k = 0** → **infinite** loop (executable arbitrarily many times in a turn);
- **k > 0** → **per-turn value engine**;
- the **finite-zone bound** is an *attribute* reported on either class (an infinite
  loop that self-mills is still bound by the library), never a third class.

## 2. Closure templates and their soundness arguments

The verifier recognises a small, closed set of loop templates. Each is a precise
structural matcher over the modelled economies with an encoded closure argument.
**Only templates whose closure is fully derivable from the coarse features may
assert a closed loop** (`CLOSE_SAFE`); the rest detect structure and abstain. This
single backstop is the primary guard against QE-4.1.

Closing is not verifying. No template may assert a loop Commander Spellbook does not
list: the novel gate `NOVEL_SAFE` is empty (§5). A closing loop Spellbook lists is
verified; one it does not list is a computed loop, not verified.

| Template | Closure argument | May close under the model? (verified only if Spellbook lists the loop) |
|---|---|---|
| **`untap_mana`** | A self-untapping mana rock (taps for `p`, untaps for priced `u`) plus a *triggered per-tap mana amplifier* that applies to that rock (the amplifier rule below) nets `p + amp − u`. Closes iff net > 0. Recurrence is intrinsic (the rock untaps itself); no finite zone consumed ⇒ k=0 infinite mana. Worked example: **Basalt Monolith** (tap +3, untap {3}) + **Forsaken Monument** (+1 per tap-for-{C}) ⇒ net +1 ⇒ infinite colorless mana. | **Yes** (mana magnitudes + priced untap cost are deterministic). |
| **`blink_untap_mana`** | A `blink` piece + an `etb_trigger` piece whose ETB untaps more lands than `blink_cost` (strictly: break-even nets 0 mana) ⇒ infinite mana. | **Yes**, but only when both the blink cost and the untap count are priced (rare; usually abstains). |
| **`blink_value`** | `blink` + `etb_trigger` value payoff. | **No** — the blink's activation cost cannot be reliably attributed from the KB (Deadeye Navigator grants its blink to a *paired* creature). Detects structure, abstains. |
| **`sac_recursion`** | Aristocrats: `sac_outlet` + `sac_fodder` + death payoff. | **No** — the fodder's return cost and which activated ability is the outlet are not captured deterministically; pricing them fabricates numbers. Detects structure, abstains (a QE-2 diagnostic). |
| **`graveyard_return`** (DEC-526) | Death-return reanimator loop: a free creature-sac outlet + a bounded ETB reanimator (`etb_reanimate`, or `aura_fetch`) + a compatible partner (`death_return` attachment, or `exile_until_leaves` creature) with `partner.mv ≤ reanimator bound`, where the loop qualifiers of all three fit (`gr_compatible`, `outlet_fits`; below). Every return is a triggered ability (0 mana) and the free outlet (the outlet rule below) is arbitrarily repeatable ⇒ k=0 infinite death triggers; no finite zone is net-consumed. Worked example: **Sun Titan** (ETB return a permanent card, mv ≤ 3, from the graveyard) + **Necrogen Communion** (aura, mv 2; returns Sun Titan on death, self-buries) + **Viscera Seer** (free "Sacrifice a creature:") ⇒ sac Sun Titan → Necrogen returns it → Sun Titan ETB re-fetches Necrogen from the graveyard → repeat. | **Yes** — the reanimation bound (feature magnitude), the partner mana value, the aura type, the free-outlet cost (no `{…}` token) and the loop qualifiers are all deterministic. A **coven**-gated reanimator (Redemption Choir) cannot be guaranteed under the goldfish model, so it ABSTAINS (guarded engine + null-shortfall deficit → routed to the kb-gap abstention path, never a false near-miss); any other condition (kicked, mana spent, raid) closes nothing. |

### The amplifier rule

`untap_mana`'s amplifier term counts **only** a *triggered per-tap mana amplifier*.
The rule has two named parts, in both languages:

1. **Candidate** (`is_mana_amplifier_candidate`; used by both enumerators and the
   index builder): a card with `mana_add` and a trigger that reads exactly
   "Whenever you tap a permanent for …", with no further qualifier. A typed subject
   ("a Swamp", "a land creature": Crypt Ghast; Autumn Willow, Harmony) limits
   the trigger to permanents the rock is not, and `mana_add` evidence without such a
   trigger (the Mana Batteries) is no per-tap trigger: neither ever counts. One KB
   card is a candidate today: Forsaken Monument.
2. **Applies to the rock** (`amplifier_applies_to_rock`; used for pair forming and
   in the template): if the trigger names a mana symbol ("for {C}"), the rock's own
   mana text must show it. Staff of Compleation ("Add one mana of any color") shows
   no {C}, so Forsaken Monument does not apply to it.

The trace lists only the amplifiers counted. Real amplifiers worded otherwise
(Kinnan, Bonder Prodigy; Mana Reflection; Nyxbloom Ancient) are not counted, so no
loop is claimed with them.

### The Basalt + Thran non-example (the QE-4 regression guard)

A second standalone mana rock (Thran Dynamo, Mana Vault) taps **once** and is then
tapped — it is not an amplifier. Summing it would make every deck with two rocks
falsely report infinite mana. `tests/test_combo_verifier.py::
test_basalt_plus_thran_is_NOT_infinite` pins this.

### The graveyard-return family (DEC-526) and its soundness gates

The death-return reanimator archetype is the most common budget combo family, and
before v1.1 the verifier abstained on all of it (its cards carried only generic
`etb_trigger` / `dies_trigger` / `drain` features — no loop-closing signal). Ontology
v1.1 adds four deterministic provides features — `etb_reanimate` (MV-bounded ETB
graveyard→battlefield reanimation; magnitude = the bound), `aura_fetch` (ETB aura
fetch-and-attach), `death_return` (an attachment that returns the dead creature and
self-buries), `exile_until_leaves` (a creature that exiles another creature until it
leaves) — plus a `coven` guard. Ontology 1.2.0 (Combo Lab step 2, 2026-12-11) adds the
loop qualifiers: closed fields on those items and on each activated ability, read off
the card's text by the extractor (`docs/combo-kb-schema.md` §3).
`template_graveyard_return` closes on these under the gates below, each a pure function
of the KB fields, so a verified verdict stays sound. One function decides each
reanimator-partner pair, `gr_compatible(R, P)` (mirror `grCompatible`): `closes`,
`guarded` or `no`; the pair pick, the enumerator and the template all call it. A
qualifier read as `unknown`, or missing, makes the pair `no`:

1. **Free, arbitrarily-repeatable kill** (`free_creature_sac`). The sac outlet's
   cost must contain **no `{…}` token at all** — that single test excludes a mana
   cost (would leak mana) AND a `{T}` tap (would cap the outlet at once per turn →
   k>0, not infinite). It must sacrifice a generic creature or permanent, not only
   itself, so an artifact-only outlet (Krark-Clan Ironworks) and a self-only saccer
   are excluded. These also reject an outlet:
   - the card has the `once_per_turn` guard, read whatever its provenance (§4); the
     guard is per card, so a limit on another of its abilities drops the outlet too;
   - the cost starts with a condition word in `FREE_OUTLET_CONDITION_PREFIXES`:
     Threshold, Delirium, Corrupted or Boast (a closed list);
   - the cost names a subtype, a colour or a "with …" quality ("Sacrifice a white
     creature", "a creature with defender");
   - the cost asks for more than one creature ("Sacrifice two creatures");
   - the cost pays life (Yawgmoth, Thran Physician; Razaketh, the Foulblooded; Warren
     Soultrader).

   Every other form stays accepted ("another creature or artifact", "an artifact,
   creature, or land"). Each test reads the activation's own cost string. This is
   step 1's rule (`free_creature_sac` / `free_sac_records`), kept as a function of
   its own: the fixture guard selects its cards with it. The loop reads
   `is_loop_outlet` (`loop_outlet_records`), which adds the outlet qualifiers of the
   same ability: an activation condition ("Activate only if …": Greater Gargadon)
   refuses it, a timing restriction alone ("Activate only as a sorcery": Evereth,
   Viceroy of Plunder) does not; an ability that gives the permanent to another
   player (Jinxed Idol, Jinxed Ring) and one on a transformed back face (Jerren,
   Corrupted Bishop's Ormendahl) are refused. An Aura (its front type line) is no
   loop outlet at all (review round 1, 2026-12-11): it leaves with the creature it
   is attached to, the one the loop sacrifices or exiles each cycle (Betrothed of
   Fire, Dark Privilege, Fallen Ideal). Of the 61 cards step 1's rule accepts, 54
   are loop outlets. Greater Gargadon and Jinxed Idol are excluded by a model
   limit as well: each can be activated again while its first activation is on the
   stack, which the model cannot express (Spellbook lists such a loop for the Idol,
   448-4242-5003; neither closed a listed loop before).
   **The outlet for a core** is the first loop outlet (oracle_id order), other than
   the reanimator and the partner, that fits that core, not the first outlet in the
   list (`outlet_fits`), in the template as in the enumerator. An outlet that
   sacrifices only an untapped creature does not fit a death-return partner that
   returns the creature tapped (Ferocity of the Hunt), so with Angel of Indemnity
   and Ferocity a Goblin Bombardment listed after such an outlet is the one taken.
   No loop outlet in the KB asks for an untapped creature today (the one such card,
   Betrothed of Fire, is an Aura), so that choice is tested on a synthetic card. A
   card with no front type line is no loop outlet either: nothing shows it is not
   an Aura. A card that is not a loop outlet at all (Betrothed of Fire) does not
   hide one that is (Goblin Bombardment).
2. **Bound covers the partner.** `partner.mv ≤ reanimator bound` (Shepherd of the
   Cosmos, bound 2, does *not* close with a mv-3 Gift of Immortality).
   **The partner fits what the reanimator returns** (`returns`): one of the
   partner's front-face card types or subtypes is listed, or the list has
   `permanent`, or `nonland_permanent` and the partner is no land. Karmic Guide
   returns a creature card, so it does not loop with Ferocity of the Hunt, an Aura
   (before step 2 that loop read "Computed loop — not verified").
   **The reanimator costs no life** (`life_cost` none): Phyrexian Delver ("You lose
   life equal to that card's mana value") closes nothing (owner decision 7).
3. **Aura-fetch is Aura-restricted.** A card carrying both `etb_reanimate` and
   `aura_fetch` (Brotherhood Outcast: "return target **Aura or Equipment** card …") can
   only re-fetch an Aura, so it is treated as aura-fetch — never generic — and never
   pairs with a plain-Enchantment death-return (Angelic Renewal) or an exile creature.
4. **Conditional reanimation abstains or closes nothing.** A `coven` gate (Redemption
   Choir) cannot be guaranteed under the goldfish model, so the pair is `guarded`: the
   template returns a *guarded engine* with a null-shortfall deficit — routed to the
   kb-gap abstention path, never a verified loop and never a false near-miss. Revolt
   counts as met (the loop's own sacrifice meets it); a kicked, mana-spent, raid or
   other condition makes the pair `no`.
5. **The death-return partner returns the creature to the battlefield on its death,
   from a zone the reanimator reaches.** `return_on` is `dies` (which includes "dies
   or is put into exile"), `creature_returns_to` is `battlefield`, and the partner's
   `reachable_zones` (every zone it can be in when the reanimator's enters trigger
   resolves, whatever the trigger order) shares a zone with the reanimator's
   `from_zones`. The zone used is the first of `from_zones` the partner can be in
   (`gr_zone`), and the trace names it ("… from graveyard"). Journey to Eternity is
   back on the battlefield, transformed, before the trigger resolves, so it closes
   nothing. Fool's Demise returns to its owner's hand by its own trigger, but can still
   be in the graveyard when Danitha's or Boonweaver's trigger resolves; both take from
   the hand or the graveyard, so its listed loops close (the trace names the
   graveyard, the first zone they list).
6. **The entry-exile partner exiles the reanimator on entering and returns it on
   leaving.** `exile_on` is `enters`, `return_on` is `leaves`, and `exile_subject` is
   any creature, a creature you control, or a creature minus the subtypes in
   `exile_excludes` that the reanimator does not have (Werefox Bodyguard: "non-Fox").
   An opponent's creature (Turncoat Kunoichi) or another
   requirement closes nothing. The reanimator must take from the graveyard, where the
   sacrificed partner goes.

Not modelled (owner decision 9): whether the reanimator can legally be targeted.
Faceless Butcher is black and Karmic Guide has protection from black, so the Butcher
cannot exile her; Spellbook's corpus of 2026-12-30 no longer lists the 20 variants of
that pair (2034-3991-4681 among them). The model still closes the pair, and Hostage
Taker and Mardu Siegebreaker with Karmic Guide, as computed loops.

`exile_until_leaves` requires the exiled object to be a **creature** (the loop exiles
the reanimator, a creature), so a warder that only exiles artifacts/enchantments
(Leonin Relic-Warder) is excluded at extraction. Acceptance evidence — the 80-card
Bartolomé del Presidio deck from video `1Yusxsud5BE` — lives in
`web/src/lib/bartolomeVideo.test.ts` (41 distinct closing cores via the exact
matchDecklist + verifyDeck paste-mode pipeline; of the 171 closing findings,
Spellbook lists 130 and 41 are computed loops, the same before and after step 2).
Each of the 41 computed loops was labelled by hand from the three cards' texts
(`tests/fixtures/loop_qualifiers.json` `bartolome_loops`): all 41 are real loops,
and the test asserts that the computed loops shown are exactly those. Python unit
coverage: `tests/test_combo_verifier.py::test_graveyard_return_*`, the worked pairs
`test_gr_compatible_worked_pairs` (one or more per clause above) and the outlet
tests after them.

## 3. Mana parsing (strictly pure-mana)

`parse_mana` returns an integer **only** for a purely-mana cost (`{3}`, `{1}{B}`,
`{C}{C}`); it returns `None` for any cost with a non-mana component — a tap `{T}`,
untap `{Q}`, sacrifice/discard/life text, `{X}`, or Phyrexian. This is deliberately
strict: an unpriceable cost must never be treated as "free", which is exactly the
channel that would fabricate a closed loop. It prevents two concrete false
positives — a tap-gated blink priced as 0, and a target-untapper's `{G}{T}` priced
as 1.

## 4. Provenance gate (plan decision 6b, ENFORCED)

A Tier-B verdict may consume **only** deterministic or human-reviewed KB items
(`combo_kb_lib.tier_b_view`). LLM- and community-tag-sourced items are dropped. If a
candidate would close using a dropped item, it is **capped at Tier C** with an
explicit reason and never labelled verified. Once a human reviews the entry (KB-7)
the model may close the loop; it is verified only where Commander Spellbook lists it.
The gate can only *withhold* a "verified" label, never inflate one — the
conservative direction QE-4 demands. `test_provenance_gate_caps_llm_amplifier` pins
this via the dual gated/ungated evaluation path.

Guards are the exception: the free outlet's `once_per_turn` guard is read whatever
its provenance (`MemberModel.raw_guards`). A guard only ever withholds a loop, so
dropping an LLM-sourced guard with the gate would be the unsafe direction.

The loop qualifiers (ontology 1.2.0) ride on deterministic items and activated
records, so they pass the gate with them: the reanimator's and partners' qualifiers
are read from the gated items (`MemberModel.reanimator_q`, `death_return_q`,
`exile_q`), and an outlet's from the gated activated records. An LLM item carries
none, so a pair that rests on one closes nothing.
A loop resting on an LLM graveyard-return item therefore carries no qualifiers and
is not reported as capped either: it does not close even with the gate off (0 such
items today).

## 5. Corroboration vs. novel (DB-7 / DC-6)

- **Corroboration.** A loop already in the curated corpus is reported at **Tier A**
  (Commander Spellbook ground truth); the computed verdict is recorded as
  *corroboration* and can never inflate the tier. This is the safe path and is
  exactly what QE-1b measures.
- **Novel: the gate is closed.** A loop *not* in the corpus that the verifier closes
  would be novel only if it cleared the novel gate: a template in `NOVEL_SAFE`,
  strict resource gain, no deficit, no capped provenance. `NOVEL_SAFE` is empty in
  both languages, so no loop is novel-eligible. Such a loop is a **computed loop**:
  filed under `engines` and shown as "Computed loop — not verified". The
  `verifiedNovel` bucket and count stay in the file shape, always empty.
- **One place decides.** `build_tier_b_candidates.bucket_disposition` (mirror
  `comboVerify.ts` `bucketDisposition`) reads the verdict's novel-eligibility and
  files a closing, minimal, unlisted, uncapped, novel-eligible loop as `novel`; no
  other code decides it. Setting `NOVEL_SAFE` to `CLOSE_SAFE` makes the builder
  tests fail.
- **Reopening.** The gate was closed on 2026-12-10 (Combo Lab step 1). Step 2 (the
  loop qualifiers, 2026-12-11) leaves it closed; whether it reopens for unlisted
  loops is the owner's decision on the measured lists (owner decision 2 of the step
  2 plan).

## 6. Prerequisites (PR-3) and deficit vectors (6.6 / DB-4)

- **Minimal initial stock via ordering optimisation.** The same loop can need 3
  floating mana under one action order and 0 under another. The verifier enumerates
  every ordering of the priced actions (cycle sizes are tiny) and takes the minimal
  worst-case running deficit. Basalt + Forsaken → **0** (tap for mana before paying
  the untap).
- **Guard set (IN-4).** Zone / timing / control / summoning-sickness guards from the
  members, plus the command-zone condition when a member is the deck commander (a
  commander is reliably castable in a way a library card is not — and CR 903.3d:
  "controlling a commander" is the battlefield only).
- **Deficit vector.** On failure the verifier emits the per-iteration shortfall
  ("nets +0 mana; needs a +1 amplifier"), which drives the Tier-B near-miss surface
  (NM-1 Tier B) and the UC3 failure explanation (TX-3). A `shortfall` of `null` is a
  KB-gap abstention (the structure is present but the KB cannot price it) — a QE-2
  diagnostic, not surfaced as an actionable near-miss.
- **A listed combo the model does not close is an abstention** (an uncapped
  verdict; a capped one is filed as capped first). When Commander Spellbook lists
  the card set as a combo and the model does not close it, the listed combo is the
  better authority: only the uncapped verdict counts in `kbGapAbstentions`
  and its deficit is not shown. Example: Basalt Monolith + Mesmeric Orb is listed
  (infinite self-mill) while the model reads a 1-mana leak. A listed group that no
  template reads returns no verdict and is not counted in `kbGapAbstentions`; it
  still counts in `curatedPresent` and `candidatesConsidered` (Gravecrawler +
  Phyrexian Altar).

## 7. Ranking (RK-2 completion, RK-3/RK-4 calibration)

Phase 2 shipped a reduced-signal Tier-C ranking. Phase 3 completes RK-2 for
verified/engine findings by adding the two signals that only exist once a loop is
modelled — **mechanistic rate** (accumulator delta per turn; an infinite loop
saturates high, a k>0 engine's rate falls with k) and **startup cost** (from PR-3
minimal stock + piece count). Weights are **calibrated** by `qe1_regression.py
--calibrate` (a deterministic grid maximising the RK-3 top-decile rate) with a
hand-labelled engine set as a second source (RK-4 bias control), written to
`data/combo-kb/verifier-ranking.json`. Re-run on any KB ontology-version change
(QE-6); the run for ontology 1.2.0 (2026-12-11) left the file unchanged, and so did the run for 1.2.1 (2026-12-11). Ranking never alters tier (RK-6); no ranking scalar is shown (RK-5): Tier C
ships a coarse band, Tier B only its order.

## 8. Measured recall (QE-1b) and its diagnostics (QE-2)

Soundness is the invariant; recall is **measured, never asserted**. Here recall is
the curated 2–3 card combos the B-layer **closes** (`uv run python
scripts/qe1_regression.py`). On Spellbook corpus 2026-12-09 it closes **1,226 of
55,635** (`--sample 0`; 1 `untap_mana`, 1,225 `graveyard_return`); it was 1,230
before the amplifier and outlet rules above. The four lost are the Basalt Monolith +
Leyline of Abundance + animator variants (Leyline's trigger names "a creature"); the
outlet rule changed no closing combo, and the loop qualifiers (step 2) changed
none either: the same 1,226 variant ids, with the same templates, close in Python
(`tests/test_combo_verifier.py::test_every_baseline_closing_variant_still_closes_and_none_is_gained`)
and in the browser copy (`web/src/lib/comboVerify.test.ts`, "every Spellbook
variant the Python verifier closes closes in the browser copy"), both against
`tests/fixtures/combo_closing_variants.json`. On corpus 2026-12-30 it closes **1,207
of 56,403** (1 `untap_mana`, 1,206 `graveyard_return`): Spellbook delisted 19 of the
1,226, all Karmic Guide + Faceless Butcher with an outlet, and no new variant closes;
the fixture holds the 1,207. On the default 2,000-combo sample
(most popular first) it closes **5** (1 `untap_mana`, 4 `graveyard_return`). Across
the KB, 61 cards pass step 1's free-outlet rule (84 before it), 54 of them are loop
outlets once the outlet qualifiers and the Aura rule are read, and 1 card is an
amplifier candidate (Forsaken Monument).

Step 2 measured the graveyard-return cores (a reanimator and a partner that closed
with a free outlet before step 2): of 298, Spellbook listed 72; 104 still close (the
72 listed and 32 unlisted, which read "Computed loop — not verified") and 194 are
refused by the pair rule, so nothing is shown for them. On corpus 2026-12-30 the 104
are 71 listed and 33 unlisted (Karmic Guide + Faceless Butcher was delisted). 15 Redemption Choir pairs
stay guarded. Of the core-outlet combinations, none Spellbook lists is refused.
This is
**KB-extraction-bound, not verifier-bound**: the dominant miss classes are

- `sac-recursion return cost not priceable` (Phase-1 extraction gap),
- `no modelled loop template` (structure not represented),
- `untap-all / blink loop not in modelled templates` (out of template scope),
- `life-loop drain not extracted` (Phase-1 ontology gap — e.g. Sanguine Bond +
  Exquisite Blood: the "opponent loses life" drain is not tagged, so the loop is
  invisible to the model),

each a QE-2 diagnostic that localises future work. Recall grows only as the ontology
and extractor deepen (QE-3, DEC-488's domain) — never by loosening the closure
model, which would trade the product's core promise for a bigger number. This is the
deliberate DC-6 / QE-4 posture: "Phase 1 is the dominant cost; the knowledge base is
the real project; phases 2–4 consume it."

**DEC-526 worked example of that growth.** Ontology v1.1 (the graveyard-return family
above) closed the largest single "no modelled loop template" miss class — the
death-return reanimator archetype. On the Bartolomé del Presidio fixture the B-layer
went from 0 closing to 41 distinct closing cores, driven entirely by four new
deterministic features feeding one new closure template — recall grew by deepening the
KB, not by loosening closure. The remaining QE-3 gap classes (clone, doublers,
free-cast, type-changer, storm) are still abstained and await the same treatment.

## 9. Epistemic surface (EI-1/EI-2/EI-4)

Every Tier-B finding is computed by Laço's game model, never a rules proof (EI-2),
with a goldfish disclosure (NG1). A loop is called verified only where Commander
Spellbook lists it. One function, `findingClass` in `web/src/data/tierB.ts`, gives
every label and every "verified" count on the page and in both exports, from a
finding's `closes` and `corroboration` fields:

| Class | Meaning | Shown as |
|---|---|---|
| `verified` | closes, and Spellbook lists it | Tier A, "Also curated · Tier A" |
| `computed` | closes under the model only | Tier B, "Computed loop — not verified" |
| `nearMiss` | does not close | Tier B, "Value engine / near-miss" |

The page lists them under "Loops and near-misses". Capped loops are disclosed but
never labelled verified. Tier labels and the model-conditional qualifier survive
every export path (EI-4); `web/src/__tests__/lib/tierBReport.test.ts` and
`web/src/__tests__/lib/spellbookReport.test.ts` pin that. The verifier never claims
exhaustiveness (EI-3).

## 10. Paste-mode mirror (DEC-516, Phase 4)

Fleet mode precomputes verdicts into per-deck `tier-b-loops.json`; paste mode cannot
(the deck is unknown at build time). `web/src/lib/comboVerify.ts` re-implements this
verifier **and** the `build_tier_b_candidates.build_deck` driver (candidate
enumeration + curated corroboration + superset suppression + bucketing) in
TypeScript, run client-side on a pasted decklist. NF-1 holds — no generative call on
the query path; it is pure computation over a committed derivative.

The verifier needs loop-relevant raw KB fields the lean feature index drops
(per-item provenance, `events_emitted`, activated costs, triggers, guards). Those
ship in `data/combo-kb/tier-b-index.json` (`scripts/build_tier_b_index.py`): one
full loop-relevant record per KB card that is either a candidate-member seed
(gate=True closure-template seed) or a card that appears in a Spellbook combo (so a
curated combo resolves with its non-seed bystanders — e.g. Rings of Brighthearth /
Voltaic Construct, whose activated costs + guards the prerequisite math reads). Items
carry provenance so the TS mirror applies the provenance gate itself; the exact
`tier_b_view` cap is precomputed per card. The enumerator gates seeds by feature
exactly as Python does, so a bystander never forms a fresh candidate group — it only
ever joins a curated one.

Since det-1.1.0 the index ships the loop qualifiers as `q` on the graveyard-return
items and on the activated records step 1's free-outlet rule accepts, and one `ac`
record per activated ability (84 indexed cards repeat a cost); the mirror reads each
distinct cost once for pricing, as Python does. `web/src/data/tierBIndex.ts` declares
the record and qualifier types and fetches the index with a key of the corpus,
ontology and extractor versions.

Paste mode has no EDHREC crowd prior (decision 4); ranking is display-order only and
never shipped, so it does not affect the verdict. `web/src/lib/comboVerify.test.ts`
pins **byte-parity** of the closure verdicts against every fleet deck's committed
`tier-b-loops.json` output, plus targeted per-template unit tests over real KB cards.
The fleet decks hold no graveyard-return loop, so the same file also checks the
mirror against `web/src/lib/__fixtures__/tier-b-parity.json`: what Python finds for
every paste of a reanimator, a partner and an outlet from the KB's graveyard-return
population (532 pairs × 61 outlets), built by
`scripts/build_tier_b_parity_fixture.py` and checked against a fresh Python run by
`tests/test_combo_verifier.py::test_tier_b_parity_fixture_matches_verifier`. Re-emit
it after any change to the KB, the index or `combo_verifier_lib`.
No completion search reads Tier-B deficits: the page never says a card closes a
loop. The "Add a Synergy" panel (`web/src/lib/nearMissComplete.ts`) offers only
Tier C synergy matches: pool cards with a feature no card in this deck has, which
pairs with a feature a card in the deck has; no match is checked for closing a loop.
