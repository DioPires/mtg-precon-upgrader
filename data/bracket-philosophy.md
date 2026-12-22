# Bracket 4/5 Deckbuilding Philosophy

Source: [Command Zone Episode 731](https://www.youtube.com/watch?v=jzeTz9clIC8) (2026-03-17) — Rachel Weekes + Joe Johnson

Scale (2026-12-16): the deck labels and limits in this file are those of the official Commander brackets of 2026-12-14 ("Commander Brackets Beta Update, December 14, 2026"): Bracket 3 allows at most 3 Game Changers, none of them fast mana, no two-card combo and no mass land denial; Bracket 4 at most 6 Game Changers, at most 3 of them fast mana, two-card combos, no mass land denial; Bracket 5 has no limit (`scripts/bracket_lib.py` `BRACKET_LIMITS`; each deck's `landDenialRulings` record the owner's mass-land-denial calls). Each deck is labelled 3, 4 or 5, never below the floor `scripts/check_game_changers.py` reports, and the fleet bar is Bracket 4. CZ731 and every record below dated before 2026-12-16 used the old scale, on which old Bracket 4 and old Bracket 5 merged into the new Bracket 5, and the new Bracket 4 is the upper end of old Bracket 3; where this file restates an old-scale figure it says "old". When the fleet was relabelled on 2026-12-16, the reading of the old labels as 3 → 3, 3+ → 4, 4- → 4 and 4 → 5 was one input the owner weighed, not the outcome: each label is the owner's, never below the deck's floor (tidal-legion went from 3+ to 5, gathering-shadow from 4- to 5).

## Mana Base

- Zero tapped lands turns 1-3. Fetches, shocks, pain lands, fast lands, utility lands only.
- Acceptable tapped lands: Triomes IF fetchable in-deck (they're searchable ramp targets), Bojuka Bog (free graveyard hate from a land slot).
- Cut at Bracket 5 (CZ731's old Bracket 4 and up): Vivid lands, Thriving lands, bounce lands, Path of Ancestry, Evolving Wilds, tap duals, cycling duals (Canyon Slough etc.), Seaside Citadel-style trilands.
- Filter lands ({1},{T}: Add {C}{C}) are effectively dead on T1 — avoid at the cEDH end of Bracket 5 (CZ731's old Bracket 5).

## Fast Mana

**Bracket 5 minimum (CZ731's old Bracket 4):**
- Sol Ring (universal)
- Chrome Mox (any deck with colored spells to exile — produces colored mana)
- Ancient Tomb (any deck)
- Green: all 1-mana dorks (Birds of Paradise, Llanowar Elves, Elvish Mystic, Elves of Deep Shadow, etc.)

**The cEDH end of Bracket 5 adds (CZ731's old Bracket 5):**
- Mana Vault (any deck — strong in colorless/mono, weaker in 3+ color without untap effects)
- Mox Diamond, Lotus Petal, Jeweled Amulet (if budget allows)
- Jeska's Will (red decks — early Jeska's Will is devastating)
- Dark Ritual (black decks)

**Note:** Mana Vault ({C}{C}{C}) is weaker in 3+ color decks without untap effects. Evaluate per-deck.

### Explosive Ramp (Burst Mana)

Added from DEC-481 (2026-08-15), adopting lesson L4 (as amended) from the DEC-474 video review.

**Category definition.** Explosive ramp (burst mana) is one-shot or temporary mana acceleration, distinct from the persistent rocks and dorks above. It covers rituals, treasure bursts, cost-cheat effects, and extra turns used as mana. The definition merges two videos by Gage (@TheCommanderChallenge): V2 (*…I will change how you think about Commander Forever*, 2026-05-27) supplies the mana-doubling framing plus cost-cheat and extra turns; V1 (*How to Build a Commander Deck from Scratch*, 2026-05-11) supplies rituals and treasures.

**Count ladder (creator-sourced heuristic — cross-check only).** Every rung below is the creator's stated practice, not a validated target. Use the ladder only as a cross-check until we validate it against our mana sims.

- ~2 pieces at old Bracket 2 (his practice)
- 3–5 pieces at old Bracket 3, now Brackets 3 and 4 (his practice)
- 9 pieces at old Bracket 4, now Bracket 5 — his stated old-Bracket-4 practice, one example deck, no range given

**Source credibility cross-check.** His land counts independently corroborate our Karsten formula. He runs 38 lands; our formula (35 + 1.5×avg_cmc) gives ≈39–40 at typical curves (39.8 at the default 3.2 avg CMC), and 38 sits inside the formula's ±1–2 credit tolerance.

**No role-taxonomy change.** Burst-mana cards keep their existing role tags (`ramp` per [`docs/role-taxonomy.md`](../docs/role-taxonomy.md)); this category is descriptive only.

## Free Spells (Mandatory by Color)

**Bracket 5 (CZ731's old Bracket 4):**
- Blue: Force of Will, Fierce Guardianship
- Black: Deadly Rollick
- Red: Deflecting Swat

**The cEDH end of Bracket 5 adds (CZ731's old Bracket 5):**
- Blue: Force of Negation, Pact of Negation
- Black: Snuff Out (4 life, free instant removal)
- Blue: Misdirection (redirect spell)

## Interaction

- Instant speed only for targeted removal. Sorcery-speed spot removal is unplayable at Bracket 5 speed (CZ731's old Bracket 4 and up).
- Sorcery-speed board wipes are acceptable. Toxic Deluge is the premier Bracket 5 wipe. Blasphemous Act is, in CZ731's words, a "bracket 3 card" (old scale) — too slow, often one-sided when boards are large.
- Cultivate / Kodama's Reach are old-Bracket-3 cards (CZ731) — at Bracket 5 use creature ramp (dorks), 2-mana land tutors (Nature's Lore, Three Visits, Rampant Growth), or artifact rocks.

## Card Quality

- Every card must impact the turn it enters. Do not play expensive permanents and pass (e.g., Doubling Season on an empty board = "5 mana, lose").
- Permanent-based > instants/sorceries where possible. Bodies synergize with sacrifice engines, Gaea's Cradle, token doublers, etc.
- Creature tutors feel less threatening than spell tutors — opponents are less likely to counter them.
- Redundancy over unique effects. Multiple cards doing the same job ensures consistency.
- Plan A/B/C resilience: every card should have a role so you never draw dead.

## Tutor Quality Ladder (per bracket)

*Added from DEC-560 (2026-08-25), option B of the DEC-557 process review, on the old scale; restated on the brackets of 2026-12-14 on 2026-12-16. Tutor efficiency is a bracket signal on its own, separate from Game Changer status. This section defines three tutor classes and a per-bracket expectation, so swap proposals can name the bracket implication of a tutor add. The per-rung counts are house guidelines set by this proposal, not sim-validated targets.*

### Tutor classes

Class measures speed and freedom of search, not price.

- **T1 — Premium**: MV ≤ 3, searches for any card, puts it in hand or on top of the library. The drawback is small or irrelevant on the turn you win. Examples (Scryfall-verified): Demonic Tutor ({1}{B}, any card to hand), Vampiric Tutor ({B} instant, any card to top, lose 2 life), Imperial Seal ({B} sorcery, any card to top, lose 2 life), Grim Tutor ({1}{B}{B}, any card to hand, lose 3 life), Wishclaw Talisman ({1}{B} artifact; {1}, {T}, remove a wish counter: any card to hand, then an opponent gains control of it), Diabolic Intent ({1}{B}, sacrifice a creature as an additional cost, any card to hand), Gamble ({R}, any card to hand, discard a card at random), Beseech the Mirror (bargained: tutor plus free cast at MV ≤ 4 — see the comboLethal tags below).
- **T2 — Cheap restricted**: MV ≤ 3, search restricted by card type or destination. Examples: Mystical Tutor, Worldly Tutor, Enlightened Tutor ({U}/{G}/{W} instants, one type class, to top of library), Solve the Equation and Fabricate ({2}{U}, one type, to hand), Green Sun's Zenith and Chord of Calling (to the battlefield, but total cost scales with X).
- **T3 — Slow or taxed**: MV ≥ 4 unconditional, or cheaper with a real cost or a symmetric gift. Examples: Diabolic Tutor ({2}{B}{B}), Final Parting ({3}{B}{B}, second card to graveyard), Demonic Bargain ({2}{B}, exile your top 13), Scheming Symmetry ({B}, a chosen opponent also searches), transmute cards.

### Game Changer overlay

Seven pure tutors sit on the official GC list: Demonic Tutor, Vampiric Tutor, Imperial Seal, Enlightened Tutor, Mystical Tutor, Worldly Tutor, Gamble. Tutor-adjacent GCs also exist (Intuition, Gifts Ungiven, Survival of the Fittest, Natural Order, Crop Rotation, Entomb, Demonic Consultation, Tainted Pact). The Game Changer limits therefore bind most T1/T2 adds at Bracket 3 (at most 3 Game Changers) and Bracket 4 (at most 6); Bracket 5 has none (`scripts/bracket_lib.py` `BRACKET_LIMITS`).

Class and GC status are independent. Wishclaw Talisman, Diabolic Intent, and Grim Tutor are T1 and are not GCs. A non-GC T1 tutor raises deck power without touching the GC count — the ladder exists to catch exactly that case.

### Ladder

- **Brackets 1–2**: T3 only, 0–2 total. No GC tutors. The deck should find pieces by drawing, not searching.
- **Bracket 3**: 2–3 tutors from T2/T3. At most one T1, treated as a deliberate power statement: if it is a GC it consumes one of the deck's 3 Game Changer slots; GC or not, it concentrates the deck's best line.
- **Bracket 4** (the upper end of old Bracket 3): 3–4 tutors. One or two T1 allowed; each GC tutor counts toward the deck's 6 Game Changers. Rung set by the owner on 2026-12-16; it matches the tutor target of 4 the metrics use for Bracket 4 decks.
- **Bracket 5** (old Bracket 4): T1 expected. One to two premium tutors is the norm — Budget Tiers Y/Z below already encode this (Y = one of Demonic/Vampiric; Z = both). Add strategy-matched T2 tutors as redundancy.
- **The cEDH end of Bracket 5** (old Bracket 5): multiple T1 plus strategy-matched T2 redundancy. Tutor density must support the T4–T5 win this end expects.

### Why efficiency scales with bracket

A tutor plays as an extra copy of the best piece still in your library. The comboLethal proxy (below) models this directly: it substitutes tutors for missing combo pieces. A cheap tutor whose card reaches the hand or the battlefield the turn it is cast can therefore raise comboLethal at a given turn, when its tags let it supply a missing piece in an assignment the mana can pay, and the kill-turn thresholds convert that into bracket pressure. Since combo-check step 1 (2026-11-24) a tutor that puts the card on top of the library, or acts only on a later turn, raises nothing (cast from the hand since 2026-12-22 when it is a permanent and the hold rule, "Held or cast" below, does not keep it, it still supplies nothing: step 2), and one that puts the card into the graveyard raises nothing until the goldfish tracks the graveyard (step 3). This is why the same card is expected at Bracket 5 and is a relabel risk at Bracket 3 (and, as a Game Changer, against Bracket 4's 6). Tier R (below) is the deliberate inverse: redundancy instead of premium tutors.

### Swap-proposal rule

Any proposal that adds a T1 or T2 tutor to a deck labelled 3 or 4 must include a "bracket implication" line with three parts:

1. **GC accounting** — is the tutor a GC, and what is the deck's GC count after the add (at most 3 at Bracket 3 and 6 at Bracket 4; no deck has its own cap, DEC-687: over the limit, the label moves)?
2. **Consistency shift** — projected comboLethal/lethalProxy movement, or a stated reason the tutor does not feed a win line.
3. **Relabel exposure** — whether the add pushes the deck toward the next bracket, noting that a label never goes below the floor `scripts/check_game_changers.py` reports (Game Changers, fast-mana Game Changers, two-card combos, land-denial rulings).

## Threat Assessment

- Know when something is another player's problem. Leave Rest in Peace up if opponents need graveyard more than you.
- "You must bolt the bird" — early removal to disrupt combo setups is mandatory at Bracket 5 (CZ731's old Bracket 4 and up).
- Blue players get focused down fast at Bracket 5 (CZ731's old Bracket 4). Hard to go one-for-one with counterspells vs 3 opponents.

## Game Pacing (Bracket 5; CZ731's old Bracket 4)

- Average 45 min to 1.5 hours, 5-7 turns.
- ~50% combo wins, ~50% creature/non-creature damage.
- Turns 1-2: fast mana, dorks, early value.
- Turns 3-4: board established, 7-8 permanents.
- Attempt to kill by turn 6. Stumbling is very hard to recover from.

---

## B4 Reality Check (Operational)

Added from DEC-205 (2026-05-12). The CZ731 principles above tell you HOW to build an old-Bracket-4 deck (now Bracket 5). This section reads how fast a deck plays against that bar — a quantitative read of the `comboLethal` / `lethalProxy` curves in `data/commanders/{id}/simulation.json`. It sets no label: the floor (`scripts/bracket_lib.py`) and the owner's call do.

Scale note (2026-12-16): this section's name and the row names of both tables below were fitted on the old scale ("B4" is old Bracket 4, now part of Bracket 5; "B3" old Bracket 3, now Brackets 3 and 4; "B5" old Bracket 5, the cEDH end of Bracket 5). The rows are restated with both names; their thresholds are not re-fitted to the brackets of 2026-12-14, and the decks they name "at re-fit" carry the labels of 2026-09-30. The labels themselves ride on the floor (`scripts/check_game_changers.py`) and the owner's call, never on these rows.

### Kill-turn thresholds

Read the proxy curve from the deck's `simulation.json` → `goldfish.byTurn[T].comboLethal` (combo decks) or `lethalProxy` (combat decks):

A deck with a commander ping engine (`COMMANDER_PING_ENGINE` in `scripts/export_simulation_results.py`; chain-ignition since 2026-11-30) also has `goldfish.byTurn[T].tableKill` and `goldfish.speed.tableKill`: the share of games in which the average damage per opponent from pings and burn has reached 40 by turn T (damage to each opponent counts once, single-target damage counts one third, combat damage not at all). No table in this section, no strategy-ceiling check and no `win_turn` reads it.

| Reading | Classification |
|---|---|
| **≥ 60% at T5–T6** | Approaching the cEDH end of Bracket 5 (old B5) |
| comboLethal/lethalProxy **≥ 50% at T7** | **True B4** (old Bracket 4, now Bracket 5) — reliable T6–T8 win window (at the 2026-09-30 re-fit: gathering-shadow) |
| < 50% T7, **≥ 50% at T8** | **Fleet body** — the old labels 3, 3+ and 4- overlapped here at the 2026-09-30 re-fit; the proxy does not separate them. The new labels are the owner's, never below the floor (Game Changers, fast mana, two-card combos, land-denial rulings); tutor density and interaction quality inform the call |
| < 50% at T8 | **Below the old-B4 row on the proxy** — read the B2/B3 table below; a low reading never argues for a lower label by itself |

Re-fit note (DEC-935 / DEC-937, 2026-09-30): until DEC-937 the goldfish spent its turn's mana more than once (the pool was rebuilt before every cast). The fix moved every fast deck exactly one turn later and left the slow decks alone, so both tables in this section shifted one turn. Per-deck evidence and the row-by-row check: the DEC-937 band re-fit notes, kept privately by the owner. The Tier X/Y/Z "T6 gain" estimates above predate the fix and read one turn early.

Mana-model note (2026-11-19): the goldfish's mana model changed on 2026-11-19. Each permanent now gives the mana its own text gives a pilot on a normal turn: one ability a turn, lands by their entry rules, fetches by the lands they find, one-shot and conditional mana, mana creatures that do not attack when tapped (the goldfish methodology in each `simulation.json` states the rules). Every deck's best-of reading (the better of `comboLethal` and `lethalProxy`, the statistic both tables read) moved, so the rows of both tables in this section, and the decks they name "at re-fit", await a re-fit on the new readings. Until then the deck lists are the 2026-09-30 record, not current placements.

Turn-1 draw note (2026-11-23): the goldfish and the mana simulations now draw a card on turn 1. They model a four-player free-for-all Commander game, in which no player skips the draw step of their first turn (CR 103.8c). Fitted on simulations that skipped that draw, and not re-fitted since: the rows of both tables in this section and the strategy-ceiling reads in `scripts/validate_strategy_ceiling.py` (CL@T6, CL@T7 and LP@T8 against their floors). The win-turn thresholds in `scripts/compute_deck_metrics.py` (15% best, 50% typical, the bracket drag) are fixed definitions, unchanged; they now read curves that include the turn-1 draw. No threshold or row has changed.

Interaction-rule note (owner-approved 2026-11-23, built 2026-11-25): the goldfish holds a card back as interaction, never casting it, only when its `primary_role` in the deck is `removal-spot`, `removal-board`, `counterspell` or `protection` and it is an instant or sorcery (no permanent type on its type line); a permanent with one of those roles is cast like any other card; a modal card with a spell front and a land back is played as that land unless it is a line piece kept in the hand (a Pathway, a land on both faces, enters as either), and a transforming card is cast as its front. Before, a guide category name with a word such as "counter" or "removal", or text such as "exile target", held a card back whatever it was, so creatures, enchantments and counter doublers were never cast, and some protection spells were cast for nothing. A combo-line or assembly piece with {X} in its cost is now kept in the hand, where the combo checks read it: never cast from the hand, played as a land, counted as a land by the mulligan, deployed free or cast from a cascade (a commander with {X} named in a combo line's `pieces` is cast from the command zone at X = 0; one named only in an assembly slot waits for a positive X). A non-permanent one was already reserved (hoard-and-bleed's Exsanguinate, an assembly member); Walking Ballista is the only permanent one in the fleet, and its text held it back before, so it is cast neither before nor after. Every deck's best-of reading moved. Fitted before this change, and not re-fitted since: the rows of both tables in this section and the strategy-ceiling reads. No threshold or row has changed. Known limits: a freed creature is credited by mana value, by what the general parsers read in its text (a draw as it enters, its mana) and by what an engine table credits (The Great Goblin's damage per amass, Vodalian Hexcatcher's anthem); not credited: Orcish Bowmasters' ping and amass, a removal ability as it enters, a downside to the pilot's own permanents (Spiteful Banditry and Whiptongue Hydra are cast and apply nothing); ordinary paid equips are not modelled, so an Equipment cast from the hand stays unattached (one that is also a creature counts as a creature) except where a table models an attachment (Thornbite Staff, Skullclamp), and a commander deploy engine puts Equipment onto the battlefield attached (no deck has one since armory-protocol was removed on 2026-11-27); +1/+1 counter growth is not modelled (two exceptions: the DEC-533 Army's counters, which are its damage, and perpetual-bloom's life-gain counters since 2026-11-30, below), so a counter doubler adds no damage of its own. The methodology in each `simulation.json` lists them.

Life-gain engine note (owner-approved 2026-11-30, built 2026-11-30): perpetual-bloom's goldfish credits life gain (`LIFE_GAIN_ENGINE` in `scripts/export_simulation_results.py`): gain events on its own turn, Kwia's Lotus on the first one each turn, the +1/+1 counters gains put, added to combat values, and Sunscorch Regent under the fleet's one-spell-per-opponent convention. Cards drawn from life gain, life-total effects (Serra Ascendant, Storm Herd, Ajani's 0) and planeswalker abilities are not credited; the deck's goldfish methodology lists every ability of the deck that gains life or reacts to it that the engine does not credit, with its reason. Its readings moved (lethalProxy by turn 6 / 7 / 8: 10.5 -> 23.5, 52.7 -> 64.2, 83.1 -> 87.4; comboLethal by turn 10: 10.4 -> 20.5; best win turn 7 -> 6). Fitted before this change, and not re-fitted since: the rows of both tables in this section and the strategy-ceiling reads. No threshold or row has changed; no other deck's reading moved.

Land-sacrifice engine note (owner-approved plan of 2026-12-09, built 2026-12-09): scorched-orbit's `comboLethal` is not the `winConditions[]` combo check (the deck has no `kind: "combo"` entry) but the readiness of its land-sacrifice engine (`LAND_SACRIFICE_ENGINE` in `scripts/export_simulation_results.py`): true from the first turn on which, in our main phase, Hearthhull, the Worldseed has 8 or more charge counters and one of three lines (a free outlet and a mass return, 4L + 2g; a mass sacrifice and an outlet or the other mass sacrifice, 2L + 2F; all three, 4L + 4F + 2g) has its pieces in reach, a tutor supplying a missing one from the library, its costs payable together from the mana not yet spent (rule 5 of the approved plan: each land sacrificed to Squandered Resources before the line's last spell gives one mana toward that spell, of a type the land could produce, a land that could produce no mana giving none; the last spell is the mass return cast from the hand, or the tutor that puts it onto the battlefield; the mana not yet spent pays what the rule does not cover: the outlet, the mass sacrifice, a tutor that puts a card into the hand and every activation), and its total reaching 40 minus the drain already dealt. The table credits station, two station bodies, the land graveyard and its mills, extra land drops, Hearthhull's 2+ ability, Urza's Saga's third chapter, five tutors and landfall mana; the deck's goldfish methodology states the rules and lists what is not credited, with its reasons. It is a readiness test, checked on the mana not yet spent, not a played kill; with no opponent it reads high, and it reads low where the methodology lists what it leaves out. Both readers (the strategy-ceiling check and the metrics' win turn) take it as a combo deck's `comboLethal`. No threshold or row has changed; no other deck's reading moved. A drain-multiplier rule (owner-approved 2026-12-10) is built in the engine (`drainMultipliers`: a life-loss doubler such as Bloodletter of Aclazotz on the battlefield, and an extra-trigger card such as Lwaxana Troi, Charming Guest activated at the end of our main phase once Hearthhull has 8 or more counters, at most one of each, multiply each land's drain from 2 to 4 or 8, in the drain and in the readiness test, which counts the doubler on the battlefield or cast from the hand in the line and the extra-trigger card already activated or activated in the line, each cost paid from the pool); the live table credits Bloodletter of Aclazotz and Lwaxana Troi, Charming Guest under it since swap round 1 of 2026-12-10, when both joined the deck. The deck's readings moved with that round (a line ready by turn 7 / 10: 12.7 -> 18.1, 41.6 -> 51.2), and the strategy-ceiling check no longer warns for it (payoff 18.1% against the 15% floor). No threshold or row was re-fitted.

Threat-flag note (owner decisions 2026-12-22, built 2026-12-22): the goldfish's threat flag reads the card alone in every deck (`is_threat_card` in `scripts/export_simulation_results.py`: a creature, planeswalker or battle, by the type line of either face, of printed mana value 3 or more, or an artifact or enchantment of mana value 4 or more with one of the listed texts; the commander is one too). Before, in the eight decks with a `guideContent.deckCategories` list, a card whose groups' names all lacked a word such as "mana" or "removal" was a threat whatever it was. Those decks lost the name-made flags, so their cast order, pressure and meaningful-board figures moved; the other eleven decks' goldfish did not. Best-of readings by turn 6 / 7 / 8: anvil-chorus 2.0 / 24.3 / 65.8 -> 2.5 / 26.9 / 68.9; broodfire-hatchery 12.0 / 38.5 / 66.9 -> 12.4 / 39.3 / 67.3; exponential-growth 2.7 / 24.7 / 63.8 -> 3.0 / 27.8 / 68.1; gathering-shadow 11.6 / 45.5 / 80.9 -> 12.2 / 47.2 / 82.2; perpetual-bloom 24.5 / 65.6 / 87.7 -> 23.7 / 65.2 / 87.5; stampede-acres 4.3 / 29.4 / 68.0 -> 4.3 / 31.7 / 70.2; the-white-forge 1.1 / 9.1 / 40.1 -> 1.1 / 9.0 / 40.0; tidal-legion 5.8 / 49.3 / 86.4 -> 6.2 / 49.5 / 86.4. The meaningful board by turn 4 moved most (broodfire-hatchery 65.5 -> 23.2, exponential-growth 86.8 -> 54.2), as fewer cards count as threats. Known limit: the mana value read is the printed one, so an X creature printed at 1 or 2 is no threat however large it is cast. In the same change the health score's threat and interaction counts moved to the role tags in every deck ([`docs/role-taxonomy.md`](../docs/role-taxonomy.md)); neither table reads that score. Fitted before this change, and not re-fitted since: the rows of both tables in this section and the strategy-ceiling reads. No threshold or row has changed; no win turn and no strategy-ceiling warning moved.

Held-cards note (owner-approved 2026-12-22, built 2026-12-22): in a deck with a combo check the goldfish never cast a tutor or recursion card from the hand (one with a land back could still be played as its land); it now holds only those that can supply a piece, those that are themselves pieces kept in the hand (zada-hedron-grinder's Goblin Recruiter), those whose front face is not a permanent, and two kinds wasted if cast ahead ("Held or cast", below), and casts the rest: 24 entries in nine decks. lethalProxy by turn 6 / 7 / 8: anvil-chorus 2.5 / 26.9 / 68.9 -> 2.8 / 28.4 / 71.0; eternal-agony 1.3 / 12.1 / 41.1 -> 1.3 / 12.0 / 41.0; eternal-harvest 1.6 / 20.0 / 55.7 -> 1.7 / 22.0 / 59.7; hoard-and-bleed 2.5 / 20.5 / 61.5 -> 2.7 / 23.1 / 66.2; perpetual-bloom 23.7 / 65.2 / 87.5 -> 24.5 / 66.0 / 87.9; the-white-forge 1.1 / 9.0 / 40.0 -> 2.0 / 14.6 / 53.4; titan-convergence 1.9 / 12.1 / 40.2 -> 2.1 / 13.2 / 43.3; witherbloom-the-balancer 4.7 / 27.7 / 56.1 -> 6.4 / 35.5 / 66.8; zada-hedron-grinder 2.0 / 21.3 / 63.4 -> 2.1 / 23.5 / 65.6. comboLethal by turn 8 moved in three: hoard-and-bleed 1.7 -> 2.3, eternal-harvest 11.4 -> 11.8, titan-convergence 1.0 -> 1.1. One win turn moved: the-white-forge 8 / 9 / 10 -> 8 / 8 / 9 (best / typical / contested), which moves it from the "True B3 on the proxy" row to the "Fleet body" row below; no label depends on it. The other ten decks' figures did not move. Read high: a released creature attacks, as any creature does, for its mana value (at least 1, at most 8) plus 1 for a listed keyword (Flying, Trample, Menace, Double strike, First strike), above its printed power for several of the-white-forge's (Junk Diver 4, printed 1); Ugin, Eye of the Storms draws and makes mana on the turn he is cast (one loyalty ability a turn is legal). Read low: Ugin is a mana source, and mana sources are cast before the commander, so on a turn whose mana pays for only one of the two titan-convergence casts him and not Zhulodok, Void Gorger, which delays Zhulodok and loses the two cascades Zhulodok would give him (commander cast by turn 4 / 5 / 6: 37.8 / 71.0 / 89.4 -> 36.9 / 69.6 / 88.5); the released cards' own searches and returns, and the abilities of Birthing Pod, Nim Deathmantle (unattached), Resurrection Orb and both Portals to Phyrexia. Fitted before this change, and not re-fitted since: the rows of both tables in this section and the strategy-ceiling reads. No threshold or row has changed.

These cutoffs apply to the proxy as a *floor* (real-game readiness is higher — see caveats below).

### B2/B3 Reality Check (sub-B4 turn bands; old-scale names)

Added from DEC-559 (2026-08-25, child of DEC-557), calibrated against the fleet's own `comboLethal` / `lethalProxy` curves — not the DEC-557 chart — and re-fitted at DEC-935 / DEC-937 (2026-09-30) on the one-pool-per-turn goldfish. Same statistic as the B4 test: the better of `comboLethal` / `lethalProxy` from `data/commanders/{id}/simulation.json`. "T50" below means the first turn that statistic reaches 50%. Per-deck calibration extract: the DEC-937 fleet T50 extract (supersedes the DEC-559 one), kept privately by the owner.

| Reading | Classification |
|---|---|
| ≥ 50% at T8 (but not T7) | **Fleet body — old 3 / 3+ / 4- straddle** — the same row as in the B4 table; the new label is the owner's, never below the floor, informed by non-proxy criteria (tutor density, interaction quality). At re-fit: armory-protocol, gandalf-party-guest, hoard-and-bleed, stampede-acres, tidal-legion, slivers, verdant-tide, creeping-corruption, zada-hedron-grinder |
| < 50% at T8, ≥ 50% at T9 | **True B3 on the proxy** (old Bracket 3, now Brackets 3 and 4) — wins open at T7 (T7 reading typically 10–30%), games close ~T9. At re-fit: broodfire-hatchery, eternal-agony, eternal-harvest, titan-convergence, anvil-chorus, hidden-legion, witherbloom-the-balancer; the decks then labelled 4/4- in this row are on the blind-spot list below |
| 40–50% at T9 | **Soft B3** (old scale) — a label of 3 holds on the proxy if the T7 reading is ≥ ~5% (real wins exist from T7) |
| < 40% at T9, ≥ 50% by T10 | **B2 band** (old scale) — games run ~T10; T8–9 wins happen but are not the norm. At re-fit: exponential-growth, shield-doctrine, the-white-forge (all then labelled 4/4-, all on the blind-spot list) |
| < 50% at T10 | **Sub-B2 payoff** — precon-level; run `validate_strategy_ceiling.py` and the blind-spot audit (at re-fit: grave-dividends) |

Two mandatory caveats ship with this table:

1. **The proxy reads a lower bound on speed and sets no label.** A high reading argues the deck plays above its label, for the owner to weigh. A low reading does not argue for a lower label by itself, and no label goes below the floor `scripts/bracket_lib.py` computes. Before arguing for a lower label, audit the known blind spots: `lethalProxy` misses token combat (unless the deck has a token engine: DEC-404 token swarm, tidal-legion; DEC-533 amass Army, gathering-shadow; the 2026-11-18 token makers, stampede-acres), +1/+1 counter growth (unless the deck has the 2026-11-30 life-gain engine, perpetual-bloom, which credits the counters life gain puts; the DEC-533 Army's counters are its damage), noncombat damage (unless the deck has a commander ping engine: chain-ignition, 2026-11-30), and — unless the deck opts into the combat modifiers (DEC-935 Phase 2 / DEC-940, broodfire-hatchery only today) — extra combat phases and power multipliers, and `comboLethal` holds back tagged combo pieces and is checked only after the turn's filler casts. Six decks then labelled 4/4- read T50 ≥ 9 at the re-fit for exactly these reasons (shield-doctrine, the-white-forge, eternal-agony, eternal-harvest, grave-dividends, exponential-growth) — their labels stand. A per-commander engine in `scripts/export_simulation_results.py` (DEC-385 cascade, DEC-393 copy, DEC-404 token swarm, DEC-405 transform-deploy, DEC-472 permanent draw, DEC-533 amass, DEC-938 Atla hatch, DEC-940 combat modifiers, the 2026-11-18 token makers, the 2026-11-30 life-gain engine, the 2026-11-30 commander ping engine) is the sanctioned way to take a deck off this list.
2. **The B2 band is extrapolated.** The fleet holds zero B2 decks (the bar is ≥ Bracket 4 since 2026-12-16; it was ≥ B3+/4- on the old scale under DEC-369). The qualitative anchor from DEC-557 — games ~T10 with wins T7–8 — still places it at T10 on the re-fitted scale. Recalibrate this row if the fleet ever gains a real B2 deck.

Honesty note: the old labels 3 through 4 overlapped on T50 in our fleet — at the 2026-09-30 re-fit the old-label medians were T8 (label 3), T8 (3+), T8 (4-) and T9 (4), so this statistic does not separate the labels at all. This test is a necessary floor, not a sufficient classifier — the same framing the B4 table uses. Labels ride on the floor (Game Changers, fast mana, two-card combos, land-denial rulings) and the owner's read of tutors and interaction quality.

### comboLethal proxy schema (cross-link)

The proxy lives in `scripts/export_simulation_results.py` (`combo_line_costs` for comboLethal, `assembly_tutor_cost` for the `KEY_COMBOS` assembly). A missing piece can be supplied by a **substitute**: a tutor or recursion card in hand (a `decklist` entry with the `tutor` or `recursion` role), read by its tags (combo-check step 1, owner-approved 2026-11-24). Decks must tag the right fields to be read correctly:

- `winConditions[].kind: "combo"` + `winConditions[].pieces: [card names]` — a deck with no combo line scores 0 comboLethal, except scorched-orbit, whose comboLethal is its land-sacrifice engine's readiness (land-sacrifice engine note above); a malformed combo entry (one the check below refuses) stops the export, and the validator reports it. An entry of `pieces` may be a list of two or more cards (lists do not nest), a choice of one of them (owner decision 27, 2026-11-25): the entry counts as one line per choice. A card named only in such a list, or only in a `KEY_COMBOS` slot written `{"members": [...], "noPriority": true}`, is not a line member by it: it gets no cast priority (it is cast like any other card, held back while a reachable gate needs the mana), no paid-mulligan keep and no imprint protection from that line (an imprint may exile it: one kept in the hand ranks with the cards held back as interaction, a permanent one without {X} only as a castable card), and stays a member if any line names it plainly; it is kept in the hand like a line piece when its front face is not a permanent or it has {X}. Such a slot fills like any other in the assembly.
- One check, `gate_tags_lib.win_conditions_errors`, run by the exporter (which raises) and `scripts/validate_deck_json.py` (which reports), refuses a `winConditions` value that is not a list and an entry that is not an object; any key not in its closed list (`title`, `kind`, `description`, `cards`, `sources`, `mana_cost`, `pieces` and the fields below), on any entry; a field below on an entry whose kind is not `combo`; a card named twice in an entry's pieces or not in the deck (the cards a line may name are the decklist and the commander, named exactly as the deck lists them, `gate_tags_lib.combo_line_cards`, the definition both readers use); the partner commander, which the goldfish does not model; and each malformed value. A combo entry's pieces must be a non-empty list.
- `winConditions[].startPiece: "card name"` (optional; one of `pieces`, named outside a list) — the piece the loop starts by casting (e.g., Sensei's Divining Top recast through Mystic Forge): free only if it was the last of the line's pieces to enter this turn; if it has been on the battlefield since an earlier turn its cost is paid again; if it entered this turn before a partner, or could only be put onto the battlefield (a tutor or recursion card that puts it there), the line is not ready that turn.
- `winConditions[].minX: {"card name": N}` (optional, on a `kind: "combo"` entry; keys are cards its `pieces` name, in a list or not, with `{X}` in their mana cost, named exactly as the deck lists them, N a positive integer; a line chosen from a list carries the minX of the card it chose only) — the X the piece is priced at: the cheapest direct cast with which the line's listed pieces work (Walking Ballista beside Heliod, Sun-Crowned: 2; beside Mikaeus, the Unhallowed: 1). The gate takes that piece from the hand, through a tutor that puts it into the hand (a bargain tutor by its paid route to the hand), or through a card that returns it to the hand or lets it be cast from the graveyard (decision 5), cast at that X; a card that puts it onto the battlefield and a bargained free cast do not supply it. Known limits: a piece a card returns is assumed to be in the graveyard, which is not tracked until step 3 (an over-read that now covers `minX` pieces), and a piece already on the battlefield counts whatever X it entered with.
- `winConditions[].readyPieces: [card names]` (optional; pieces named outside a list, the ones the loop taps or attacks with, never a land: the goldfish does not track when a land entered, so a land never counts on the battlefield; owner decision 27, decision 1) — such a piece counts only once it has been on the battlefield since the turn began (its record shows it entered on an earlier turn; whether it is untapped is not checked). One that entered this turn, is in the hand or is supplied by a substitute counts only with a haste source the line lists in `winConditions[].readyHaste: {"static": [cards], "equip": {card: cost}, "instant": {card: cost}}` (decision 1b; read only with `readyPieces`; costs as the cost tags write them, with no {X}; a two-colour hybrid symbol is one mana that either of its colours pays and a Phyrexian symbol is paid with 2 life, as in a cost tag; a source may not be one of the line's pieces, an `equip` source must be an Equipment and an `instant` source an instant), chosen with the rest of the line's cost so that the cheapest payable one counts: a static grant on the battlefield, free, for any number of pieces; an Equipment on the battlefield, its equip cost added, or an instant in the hand, its cost added, each for one piece. A source the line relies on is never an extra cost's object (sacrificed or bargained) in the same check. With none, the line is not ready.
- **The commander rule** (decision 1): a commander named as a piece is never supplied by a tutor or recursion card; it counts only on the battlefield.
- `winConditions[].castFromHand: [card names]` (optional; pieces named outside a list; decision 2) — such a piece counts only when cast during the combo: from the hand (its cost paid), or supplied by a tutor that puts it into the hand or a card that returns it to the hand or lets it be cast from the graveyard (a graveyard cast counts, intended); on the battlefield the line is not ready, and a card that puts it onto the battlefield or a bargained free cast does not supply it. The goldfish keeps it in the hand all game (handOnlyPieces), for every line of the deck, not only the line that asks for it: it never casts it from the hand, plays it as a land, deploys it or casts it from a cascade.
- `winConditions[].needsCreature: {"count": N}` (optional; decision 2) — the line is ready only with N creatures on the battlefield that are not its pieces (by the face on the battlefield: a land creature counts; a Theros god once its devotion is met): the creature its spell targets. No extra cost of the line takes one of them below N.
- `winConditions[].extraCost: "{1}{W}"` (optional; a mana cost, the cost tags' check, with no {X}; a two-colour hybrid symbol is one mana that either of its colours pays and a Phyrexian symbol is paid with 2 life, as in a cost tag; decision 7) — mana the loop pays besides casting its pieces (Heliod, Sun-Crowned's lifelink), added to the line's cost each time it is counted, its pieces on the battlefield or not.
- `decklist[].primary_role: "tutor"` / `"recursion"` (or `secondary_role`) — marks a substitute. A card that tutors or recurs without the role is not read.

**Tag fields** (on a `decklist` entry; one vocabulary, `scripts/gate_tags_lib.py`, and its checks, `entry_errors`, run by both the exporter and `scripts/validate_deck_json.py`, so they fail on the same entries: a key with "tutor" or "recursion" in it (any case, so `tutorMode` too) that is not one of these fields, a value outside the field's set, a `primary_role` or `secondary_role` that is not a string or not one of the 15 roles of `docs/role-taxonomy.md`, a missing `primary_role` on a card whose front face is not a land or is not known, a `tutor_*` field on an entry without the `tutor` role or a `recursion_*` field without the `recursion` role, a missing `recursion_mode` where it is required, and an `"X"` cap on a card whose paid cost has no {X}). Restrictions are read on the found or returned card's **front face** (card type, subtype, colour) and its **printed mana value**; a Changeling card has every creature subtype.

| Field | Values | Meaning (missing: the default) |
|---|---|---|
| `tutor_targets`, `recursion_targets` | list of `artifact`, `battle`, `creature`, `enchantment`, `instant`, `land`, `planeswalker`, `sorcery`, or `any` | card types it may find or return; a permanent is written as the six permanent types, a nonland card as the seven nonland types (missing: any) |
| `tutor_subtypes`, `recursion_subtypes` | list of `Aura`, `Equipment`, `Goblin`, `Wizard` | the card must have one of these subtypes (missing: any) |
| `tutor_colors` | list of `W`, `U`, `B`, `R`, `G`, `C` (`C`: colourless) | the found card's colours include one of them (missing: any) |
| `tutor_mv_cap`, `recursion_mv_cap` | integer, or `"X"` | mana value at most N; `"X"`: at most the X paid, and X is paid as the piece's mana value (missing: no cap) |
| `tutor_mv_exact` | integer | mana value exactly N (Tribute Mage: 2; Trophy Mage: 3) |
| `recursion_mv_odd` | `true` | odd mana value only (Desecrate Reality) |
| `tutor_mode` | `to_top`, `to_battlefield`, `to_graveyard`, `split_hand_graveyard`, `none` (also `to_hand`) | where the found card goes (missing: to the hand) |
| `recursion_mode` | `to_battlefield`, `to_hand`, `cast_from_graveyard`, `self`, `on_death`, `none` | where the returned card goes, or why it supplies nothing: `self` returns only itself, `on_death` acts only after a permanent dies or leaves the battlefield, `none` no credit. **Required** on every recursion entry whose front face is not a land, in a deck with a `kind: "combo"` win condition (the validator reports it and the exporter raises) |
| `tutor_cost`, `recursion_cost` | a mana cost string (`"{1}{B}"`) of these symbols only, in the form cards print symbols: a number in ASCII digits with no leading zero, `X`, `W`, `U`, `B`, `R`, `G`, `C`, the ten two-colour hybrids in printed order (`{W/U}`, not `{U/W}`), each one mana that either of its colours pays, and the `{W/P}`-style Phyrexian symbols, paid with 2 life (no mana), as in a printed cost (owner decision 2026-11-30); any other symbol fails (`{U/W}`, `{b}`, `{W/U/G}`, `{²}`, `{01}`, `{00}`), and so do the generic hybrid (`{2/W}`), colourless hybrid (`{C/W}`), hybrid Phyrexian (`{G/U/P}`) and snow (`{S}`) symbols, which no deck card holds: a printed cost whose front half (the part before `//`) holds one is refused by the validator and stops the export | the cost of the search or return when it is not the card's own cost: a permanent pays its cast and this cost (Wishclaw Talisman {1}{B} + {1}), a spell pays this cost instead (Step Through's wizardcycling {2}) |
| `tutor_timing`, `recursion_timing` | `later` | the search or return cannot happen the turn the card is cast (a creature's {T}, an upkeep trigger, an unreachable loyalty cost) |
| `tutor_extra_cost`, `recursion_extra_cost` | `sacrifice-creature`, `sacrifice-green-creature`, `sacrifice-artifact`, `discard-creature` | an additional cost: it takes one object |
| `tutor_free_cast_via_bargain` | `true` | Beseech the Mirror: bargained (an artifact or enchantment sacrificed), a found piece of mana value 4 or less is cast free; otherwise it goes to the hand |

**What a substitute supplies, and what is paid** (combo lethal; assembly pays only the fetch, never the member, and needs the member still in the library: the card's use as the `tutor_cost` row says, which is its cast, or with a search cost a permanent's cast and that cost and a spell's that cost alone (Step Through's wizardcycling {2}), and X):

- Into the hand (a tutor; Final Parting's hand half), back to the hand or castable from the graveyard (a recursion card): the card and the piece are paid; a piece the line's `minX` lists at that X; a start piece is cast.
- Onto the battlefield (a tutor or a recursion card): the card is paid, not the piece; never a piece the line's `minX` lists (an X piece it does not list is supplied like any other), a start piece or a `castFromHand` piece; in assembly a recursion card supplies nothing, and a tutor fills no slot with a member that every one of the deck's combo lines naming it lists in `minX` (it would enter with X = 0); a member that some line naming it prices at X = 0 (no `minX` for it there), or that no combo line names, is filled like any other (2026-11-27).
- Beseech bargained: the card only, a piece of mana value 4 or less that the line's `minX` and `castFromHand` do not list, one bargain object.
- Nothing supplies a commander named as a piece.
- A card with {X} in the cost it pays (Whir of Invention, Agadeem's Awakening) pays X = the piece's mana value.
- **Supplies nothing in step 1:** on top of the library (decision 1a), into the graveyard (while the graveyard is assumed a recursion card alone covers the piece), `later` (decision 2a), a **land in hand** (decision 2b; a spell with a land on its back, Agadeem's Awakening or Pinnacle Monk, keeps its spell), `self`, `on_death`, `none`.
- **Extra costs** take real objects, one per cost: a non-land creature (green where the card says so) or a non-land artifact to sacrifice, a non-land artifact or enchantment as the bargain object, a creature card in hand to discard (a land creature card such as Dryad Arbor too). Never the commander, a card the same assignment uses, or a permanent whose mana comes from sacrificing it (Lotus Petal); a land or a token is never sacrificed or bargained. A Theros god (Heliod, Sun-Crowned; Mogis, God of Slaughter; Purphoros, God of the Forge; Xenagos, God of Revels) is a creature to sacrifice only once its devotion is met: the colours and number its own text names, counted as the mana model counts devotion for Nykthos, over the mana costs of the non-land permanents on the battlefield as the check starts (the god's own included; each symbol of those colours once, a hybrid {R/G} once, a Phyrexian {W/P} too). Below it, it is still the bargain object as an enchantment and, in the hand, a creature card to discard. In combo lethal never a piece of the line; in assembly every filled slot keeps one drawn member that pays nothing, and no card may be listed in two slots of a table line (the exporter refuses such a line).
- **One use per card:** a card with both roles serves one; a permanent that is a piece in hand may also supply one other piece of its line, paying only its ability cost in combo lethal (Sun Titan cast as a piece returns Kaya's Ghostform) and its cast in assembly; an instant or sorcery piece is never also a substitute.
- **Every assignment** of the missing pieces (or open slots) to different cards is tried, and the line is ready if any payable one exists; the mana the cast loop holds back keeps one of them payable.
- **Held or cast** (slice A of the combo-check plan, owner-approved 2026-12-22; `held_for_combo_checks`): the goldfish holds a tutor or recursion card in the hand for the checks when it can supply some piece of the deck's lines from the hand, when its front face is not a permanent, or when it would be wasted cast ahead of its use (an Aura that enchants a card in a graveyard, Animate Dead; a card that sacrifices itself at the end step, Underworld Breach); a line piece kept in the hand is held as before, a tutor or recursion card or not (zada-hedron-grinder's Goblin Recruiter, a `castFromHand` piece that supplies none). A tutor or recursion card that none of these holds is a permanent that can supply no piece, and is cast like any other card.
- **Mulligan protection** (decision 6): a paid mulligan protects only the substitutes that can supply some piece of the deck's lines from the hand, by the same routes as the hold (`route_cards`).

**Not modelled in step 1, and which way each reads:** the graveyard is not tracked (step 3): a missing piece a recursion card could return is assumed to be in the graveyard, and a tutor's target in the library, which reads too much; the goldfish never casts the tutors and recursion cards held for a combo check from the hand ("Held or cast" above; a cascade can free-cast a permanent one; in a deck with no check none is held for one, and the other rules still apply: a held instant or sorcery stays held, a modal card with a spell front and a land back is still played as its land), uses abilities from the battlefield or uses lands (step 2), so top-of-library, `later` and land cards read too little; costs not counted (life paid, cards exiled from the graveyard, a random discard, equip, improvise) read too much or too little as named on the checklist; a card that finds or returns several counts one; a piece a substitute puts onto the battlefield does not then supply another piece with its own enter trigger (Reanimate returning Sun Titan, which would return Kaya's Ghostform), which reads too little; a piece is used the turn it arrives as if untapped, unless its line lists it in `readyPieces` (whether a ready piece is untapped is still not checked; a grant a creature gets only as it enters after the grant, riot or Surrak and Goreclaw's trigger, is read as static, which reads too much when the piece entered first, and as a source the line relies on it is also kept from paying an extra cost, which reads too little; an equip is charged without checking that it can be activated, at sorcery speed on a creature that can be targeted; a listed haste instant counts only while it is still in the hand, and the goldfish, which does not hold it for the line, may already have cast it, which reads too little); stack timing is read only through `castFromHand`; a line piece that is a creature // land modal card (Witch Enchanter and Disciple of Freyalise in the fleet) is played from the hand as its land unless a line lists it in `castFromHand`; as a land on the battlefield it is not counted by a combo line, which reads too little (a tutor in hand still supplies it as if it were in the library, which reads too much), and it fills its slot in a table line, which reads too much; broodfire-hatchery's hatch puts one from the library onto the battlefield as its creature face, where it counts; `readyPieces`, which reads the front face, does not refuse one; no committed line or table names one; `needsCreature` does not see tokens (the goldfish keeps them as counts), which reads too little; a split card is read by its first half's type (no piece or slot member is one today); in a cost's front half (the part before `//`, the only half the exporter, the validator and the mana simulations read, so a back half's symbols are neither priced nor refused), a two-colour hybrid symbol is one mana that either of its colours pays and a Phyrexian symbol is paid with 2 life, no mana (devotion counts both); each deck's mana simulation with a cost parser (all but titan-convergence's, which prices a spell by its mana value) has its own parser, not gate_tags_lib: it reads a Phyrexian symbol the same way and stops on a symbol it does not read ({C}, a colour outside the parser's colours, and a two-colour hybrid symbol in the twelve other than gathering-shadow, broodfire-hatchery, eternal-harvest, creeping-corruption, perpetual-bloom and scorched-orbit), and a generic hybrid, colourless hybrid, hybrid Phyrexian or snow symbol stops the export and each of those mana simulations; the coloured-source adequacy table counts no hybrid symbol as a requirement of either colour; the source-list mana simulations (gathering-shadow, broodfire-hatchery, creeping-corruption, perpetual-bloom, scorched-orbit) pay a cost greedily, so a payable cost that mixes fixed colours and hybrid symbols, or two hybrid pairs, can be refused (no deck card has one); and a spell whose whole cost is Phyrexian reads as 0 mana and is skipped by the castable-spell check of the 18 mana simulations with a cost parser; a god's devotion is read once, from the battlefield as the check starts: a cast that would add devotion that turn is not counted (reads too little), nor a sacrifice that would remove it (reads too much: with Purphoros, God of the Forge and Xenagos, God of Revels both at their thresholds, sacrificing one would turn the other off, yet both count as objects; no deck holds two gods whose creature status depends on devotion); a Room counts only its first door's cost toward devotion, the door the goldfish casts (only unlocked doors contribute mana symbols to devotion, and the goldfish never unlocks the other, which reads devotion too low); apart from the gods, a permanent's creature status is read from its printed type line, so an effect that changes it is not read: the goldfish casts Overlord of the Balemurk for its mana cost, a creature eternal-harvest's Diabolic Intent and Victimize can sacrifice, never for its impending cost, under which it is not a creature until its last time counter is removed. After the combo-line corrections (owner decision 27, 2026-11-25), a line's conditions that no field states are not tested, and the line counts without them (reads too much): start mana and its order, library contents, an earlier commander cast, attacks and lands, as each entry's description states them (left as they were: eternal-harvest's Yawgmoth lines need another non-Human creature, life and library, titan-convergence's Mystic Forge line enough library; table lines: Heliod's {1}{W} in the-white-forge's, three other attackers in anvil-chorus's, a creature to sacrifice to start and Worldspine Wurm or Vigor in the library in broodfire-hatchery's). Not built in that round: the library check (zada-hedron-grinder's Snoop lines and table line need Kiki-Jiki still in the library when Goblin Recruiter's search resolves; a game where it was drawn also counts) and the creature-type filter (the non-Human creature above). Past in Flames and Flashback supply Reiterate, though its flashback exiles it instead of returning it with buyback (an unmeasured over-read; Underworld Breach supplies it legitimately). The table lines' assembly reads none of the deck-file fields (readiness, haste, cast pieces, creatures to target, extra costs). The single-cast exception (a permanent piece in hand that also supplies another piece) checks neither the start piece's order (a Sun Titan start piece returning its partner would enter before it) nor whether an activated permanent stays under the pilot's control (Wishclaw Talisman, given to an opponent when activated, would still count in its own slot); no line has either case today. A permanent with a cost tag is priced as cast and then used: one whose search is used from the hand (a creature with cycling) or that has {X} in its own printed cost beside a fixed search cost would be mispriced; no tutor or recursion entry of a deck with a combo check is either. A restriction the fields cannot say gets no credit where crediting it would mostly be wrong (Birthing Pod, Living Death, Dusk // Dawn, Teshar, Boonweaver Giant) and credit otherwise, the gap a known limit (decision 3): a condition not tested (Unfinished Business needs a creature card returned too; Victimize two creature cards in the graveyard; Gamble's random discard can hit the found card; Underworld Breach exiles three other cards), several cards counted as one (Agadeem's Awakening, Victimize), improvise not used (Whir of Invention), a loop the line does not list (Danitha, Benalia's Hope with Kaya's Ghostform). The accepted tags are recorded in each deck's `sources` ("User tag approval, combo-check step 1, 2026-11-24").

### Assembly consistency (combo bracket weight)

Since the official brackets of 2026-12-14, a complete two-card combo (as Commander Spellbook lists it, the commander counting as one of the two cards) sets the deck's floor at Bracket 4 on presence alone, through `scripts/bracket_lib.py`. Above that floor, a combo's weight in the owner's label is its **presence** multiplied by its **assembly consistency**: the weight comes from how often the deck actually assembles the line inside its win window. The floor reads presence alone; this principle adds, for the label above it, the consistency axis our sims measure. Both factors have metric hooks: presence is what `winConditions[]` / `KEY_COMBOS` tagging records, and assembly consistency is what the goldfish measures as `reliabilityMetrics.comboAssembly`, surfaced as `deckHealthScore.components.comboConsistency` (floor-anchored — combo-less decks read 50). The product cuts both ways. A tagged combo with no tutor or draw support has low assembly consistency, so it adds little weight. And a deliberately incomplete loop has presence near zero, so it adds almost none: this is the **retain-as-soft-combo** outcome (DEC-474 L7). Worked example (historical, old scale: tidal-legion was labelled 3+ until 2026-12-16 and is labelled 5 since): tidal-legion sat exactly at the old Bracket 3+ cap of 3 Game Changers and kept its near-miss loops — e.g., Hullbreaker Horror + Sol Ring, one cheap permanent short of infinite mana — as soft-combo value engines, because completing one would have added real assembly-backed weight and could have forced a bracket relabel.

### Tainted Pact gotcha

If you add **Tainted Pact** as a Consultation-style finisher, the deck must be singleton-name everywhere — including basics. Convention: 1 of each basic + non-basic duals. Pact's "exile two cards with the same name" stop condition fires on duplicate basics and leaves your library mostly intact, breaking the Thoracle/Jace/Lab Maniac win. The same constraint applies to Doomsday-style pile cards. Demonic Consultation does NOT have this constraint. Both are Game Changers since the official list update of 2026-12-14, so each counts toward the deck's GC total.

### Budget tiers (from DEC-205 path negotiation)

When pushing a deck toward old-B4 reliability (now Bracket 5), these are the rungs in approximate cost:

- **Tier X — Ultra-budget (~$5):** Laboratory Maniac + cantrips (Brainstorm, Ponder, Preordain, Opt). Adds a 3rd wincon-permanent + deck-thinning dig. Estimated comboLethal T6 gain: +5-10%.
- **Tier Y — Mid (~$30-40):** Tier X + ONE premium universal tutor (Demonic Tutor or Vampiric Tutor). Estimated T6 gain: +10-15%.
- **Tier Z — Premium (~$80-180):** Tier X + BOTH Demonic AND Vampiric Tutor + Tainted Pact + Lab Maniac. Estimated T6 gain: +18-22% — typically clears the 50% True-B4 row (old scale).
- **Tier W — cEDH-tier ($500+):** Tier Z + Mana Crypt, Mox Diamond, Imperial Seal, Force of Negation, Pact of Negation, Lotus Petal, Jeweled Amulet. Pushes to the cEDH end of Bracket 5 (old B5).

Higher tiers don't replace lower ones — they stack.

### Tier R — redundancy web (DEC-474 / DEC-482)

Added 2026-08-15 from the DEC-474 video review (board vote, interaction `5151f0e1`; amended framing per defect D2). Tier R is a budget path to old-B4 payoff (now Bracket 5) that sits beside the ladder above, not on it. It replaces the **premium** tutors of Tiers Y/Z (Demonic/Vampiric, $30–180) with per-slot redundancy plus budget tutors. It reduces premium-tutor dependence; it does not eliminate tutoring — the $27 source deck still runs Demonic Bargain, Final Parting, and a transmute creature.

The pattern has three parts:

1. **Command-zone assembly anchor.** The commander is a combo piece, so one slot of the combo is always available.
2. **≥5–7 interchangeable pieces per combo slot.** Each remaining slot accepts any of several cheap cards, so the deck draws into the combo instead of paying premium-tutor prices for consistency.
3. **Graveyard as second hand.** Self-mill fills the yard, and graveyard-castable recursion pieces replace tutor spend.

**Caveats (record these on any build that uses this pattern):**

- The sole performance evidence is the creator's n=10 unopposed goldfish (±~31pp CI at p=0.5). The direction is credible; the point estimate is not.
- Graveyard hate is the known failure mode.
- Any build on this pattern must get a real KEY_COMBOS-tagged 100k-sim readout before any bracket claim.
- Rules-layer verification is on record (DEC-474 second soundness pass): all 7 death-return pieces close infinite same-turn loops with Sun Titan + Bartolome del Presidio, and the payoffs verified are 4 each-opponent drains plus 1 mill converter.

### Caveats

The comboLethal proxy is a FLOOR. Real-game readiness is higher because the proxy doesn't model:

- Literal graveyard tracking (reanim assumes piece could be in GY without verifying)
- Multi-turn assembly ("tutor T3, hold piece, combo T5")
- Stack-trigger ordering (Thoracle ETB on stack + Consultation response is abstracted)
- Token-state combo enablers beyond the commander-in-play approximation
- Opponent interaction / counter-magic against your combo turn

A deck at 50% comboLethal at T6 in the proxy will typically win the actual game in the T5-T7 window in a 4-player pod where you're not the priority target. Conversely, a deck under 40% at T6 does NOT have a reliable T5-T6 plan, even accounting for these caveats.

### Case study

DEC-205 Gathering Shadow retune (commits [`4094952`](https://github.com/DioPires/mtg-precon-upgrader/commit/4094952) through [`a62d993`](https://github.com/DioPires/mtg-precon-upgrader/commit/a62d993)) — old-scale labels of the time: slow value-pile B5 (T8+ goldfish lethal, comboLethal not tracked) → tutored combo B4+ (comboLethal T6 48.2%, T7 53.3%, median combo-ready turn T7). DeckHealthScore C(65) → B(67.5), manabase_health 74 → 82, global_health 78 → 85. Six combo lines tagged (3 wincon-permanents × 2 finishers).

### Shell-vs-payoff ceiling (DEC-309)

Added 2026-05-29 from DEC-309. A deck labelled 4 or 5 has to match its **shell** (manabase + interaction) to its **payoff** (what the proxy says it can actually win with). ScryCheck downgrades brackets when these don't match: Sol Ring + Demonic Tutor + 7-mana coin-flip wincon does not play at the bracket its `bracket` field says. The thresholds below were set on the old scale and are not re-fitted.

The check lives in `scripts/validate_strategy_ceiling.py` and runs as part of `scripts/smoke_test.sh`. It is **non-blocking** — warnings to stdout, exit 0 either way. A `--deck` id with no `deck.json` is a usage error: exit 1, before any report.

**Inputs:**

- `shell = min(manabase_health, interaction_density)` — the weaker of the two. Fast mana with no countermagic is still a slow shell to defend a combo turn on.
- `payoff`: branched on the deck-root `wincon_style` (turn reads moved one turn later by DEC-939 — see below):
  - `combo` → `comboLethal@T7`
  - `combat`, `drain`, `drain-x`, `discrete-threats` → `lethalProxy@T8`
  - `value-incremental` → `max(comboLethal@T7, lethalProxy@T8)` — a value pile can win either way.
  - Multi-kind (card-level mix of `combo` + any non-combo style, or missing root style) → `max(comboLethal@T7, lethalProxy@T8)` — silverquill-style decks where the payoff is genuinely diversified.

**Detection rules (final thresholds):**

- **shell-exceeds-payoff** (downgrade signal): `shell ≥ 80` AND `payoff < 15%`.
  → "Strong shell, weak payoff. Either reduce shell investment or upgrade wincon."
- **payoff-exceeds-shell** (consistency risk): `comboLethal@T6 ≥ 50%` AND `shell < 60`.
  → "Fast wincon, weak shell — combo line exists but won't survive a contested table."

**Turn re-fit (DEC-939, 2026-09-30):** the reads above were originally `CL@T6` / `LP@T7` with the fast rule on `CL@T5`. DEC-937 fixed the goldfish's mana double-spend and every fast deck's lethal curve slid one turn later, which is why the turn-band tables in this document read True B4 (old scale) at T7 and the fleet body at T8; the ceiling check's reads moved with them. The four thresholds (`shell_floor=80`, `payoff_floor=15%`, `fast_payoff=50%`, `weak_shell=60`) are unchanged. On the new reads the only fleet warning is grave-dividends (shell 87, payoff 6.7% CL@T7 — Sub-B2 (old scale) on either read); hidden-legion, which the old reads flagged at LP@T7 13.2% after the goldfish fix, clears at LP@T8 36.5%.

**Calibration snapshot (2026-05-29):**

Historical — computed across the 15 production decks of the time, on the pre-DEC-937 goldfish and the original `CL@T6` / `LP@T7` reads. Kept as the record of how the thresholds were set; it is not a current fleet reading. Columns: manaH = manabase_health, intD = interaction_density, shell = min(manaH, intD), CL@T5/T6 = comboLethal at turn 5/6, LP@T7 = lethalProxy at turn 7, payoff per the branching rules as they stood then.

| deck | bracket | root `wincon_style` | manaH | intD | shell | CL@T5 | CL@T6 | LP@T7 | payoff | flag |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| aziza-mage-tower-captain | 3 | combat (multi) | 75 | 120 | 75 | 18.4 | 23.6 | 18.9 | 23.6 | ok |
| creeping-corruption | 3 | value-incremental | 82 | 120 | 82 | 0.0 | 0.0 | 46.8 | 46.8 | ok |
| gathering-shadow | 4+ | value-incremental | 82 | 118 | 82 | 46.2 | 57.4 | 19.0 | 57.4 | ok |
| eternal-agony | 4 | value-incremental | 75 | 120 | 75 | 5.4 | 8.2 | 42.0 | 42.0 | ok |
| eternal-harvest | 4 | value-incremental | 69 | 104 | 69 | 0.0 | 0.0 | 29.2 | 29.2 | ok |
| hidden-legion | 3 | combat (multi) | 64 | 120 | 64 | 0.1 | 0.3 | 26.6 | 26.6 | ok |
| mutant-multiplication | 4 | value-incremental | 86 | 89 | 86 | 0.0 | 0.0 | 33.3 | 33.3 | ok |
| pyre-and-panic | 3 | drain | 70 | 120 | 70 | 0.0 | 0.0 | 35.6 | 35.6 | ok |
| silverquill-the-disputant | 3 | (mixed: drain+tokens) | 85 | 120 | 85 | 1.6 | 2.8 | 22.4 | 22.4 | ok |
| superfriends-esika | 3+ | value-incremental | 62 | 120 | 62 | 3.9 | 7.0 | 5.7 | 7.0 | ok |
| the-white-forge | 4 | value-incremental | 69 | 120 | 69 | 0.0 | 0.0 | 14.0 | 14.0 | ok |
| titan-convergence | 4 | discrete-threats | 69 | 93 | 69 | 0.0 | 0.0 | 31.7 | 31.7 | ok |
| verdant-tide | 3 | discrete-threats | 71 | 80 | 71 | 0.0 | 0.0 | 58.8 | 58.8 | ok |
| witherbloom-the-balancer | 3 | drain-x | 71 | 120 | 71 | 0.0 | 0.0 | 27.0 | 27.0 | ok |
| zada-hedron-grinder | 3 | combo (multi) | 69 | 102 | 69 | 0.0 | 0.0 | 48.4 | 48.4 | ok |

**Threshold rationale** (historical, 2026-05-29, old scale: "B4" below is old Bracket 4; the bracket column above holds the labels of the time):

- `shell_floor=80` clears the four decks that earn B4-shell scores (creeping-corruption 82, gathering-shadow 82, silverquill 85, mutant-multiplication 86). Anything below isn't paying B4 tax in the first place, so shell-exceeds-payoff isn't the right diagnosis for it.
- `payoff_floor=15` leaves silverquill (22.4%) above the floor by ~7 points — the canonical multi-axis case that *should not* trigger. Mutant-multiplication (33.3%) and creeping-corruption (46.8%) are well clear.
- `fast_payoff=50%` (CL@T5 as calibrated; CL@T6 since DEC-939) and `weak_shell=60` form the opposite warning. No current deck triggers it — the closest is superfriends-esika at shell 62 / CL@T5 3.9%. The rule is forward-looking: it catches a future deck that adds a Thoracle line without strengthening its lands or interaction.

**Sanity checks (from DEC-309 acceptance; historical, old scale):**

- silverquill-the-disputant does **not** trigger (shell 85, payoff 22.4% — multi-axis case respected). ✓
- titan-convergence does **not** trigger because its shell (69) is below `shell_floor`. Reason: titan is a B4 *deck* by composition but its shell score is sub-B4. The strategy-ceiling check is specifically about decks that pay the B4 shell tax; titan's gap is "shell needs upgrading," which is a [`metrics.json gaps[]`](../docs/deck-metrics.md) finding, not a ceiling mismatch.
- mutant-multiplication does **not** trigger (tuned multi-axis B4 — shell 86, payoff 33.3%). ✓
