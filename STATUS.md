# Status

The state of this project's work. Read it before starting, resuming or closing work; update it in the change that alters it. Rules live in [`AGENTS.md`](AGENTS.md), not here. It holds only what is current: what is done is in `git log`, and a done item that left no commit is in [`STATUS-LOG.md`](STATUS-LOG.md), opened when a question needs it.

An item marked "(not re-checked)" was carried over from older notes without being verified when this file was written. "Goldfish" is the solitaire game simulation in `scripts/export_simulation_results.py` ("the exporter"); "mana simulation" is a deck's `scripts/mana_simulation_*.py`.

Last updated: 2027-01-01.

## In progress

- A port of three decks' simulations (anvil-chorus, zada-hedron-grinder, broodfire-hatchery) to the Blood language, for a shorter run time: since 2026-12-28, not merged. From 2027-01-02 on the branch `worktree-blood-engine-2` (`experiments/blood-engine/` there; its state is in that folder's `roadmap.md`), which is being brought up to main's goldfish rules; the branch `worktree-blood-engine` is kept as the record of the work up to then. The owner asked on 2026-12-27 for shorter simulation runs, after the mana-engine migration, which is done.

## Waiting on the owner

- (optional, blocks nothing) 2027-01-01 zada-hedron-grinder: Fable of the Mirror-Breaker left the "Combo Lines" category on 2027-01-01 (it cannot stand in for Kiki-Jiki in the Conspicuous Snoop line, and no Commander Spellbook combo of the deck uses it). A review then found a loop the deck's texts do not describe: Kiki-Jiki copies Reflection of Kiki-Jiki, each copy pays {1} to copy the original again, and Skirk Prospector turns the tapped copy into the next {R}; Impact Tremors makes it lethal. Whether Fable goes back into that category and the loop gets an entry of its own. Its decklist entry keeps `secondary_role: "wincon"` and `wincon_style: "combo"` meanwhile.
- (optional, blocks nothing) 2027-01-01 Five loose wordings that the text pass of 2027-01-01 left, each needing the owner's line approval: zada-hedron-grinder's Gamble highlight calls the random discard a cost; broodfire-hatchery's "Ramp and Fixing" description omits "you control" for Rootbound Crag; tidal-legion's "Interaction" description omits that Tishana's Tidebinder strips abilities only from an artifact, creature or planeswalker; creeping-corruption's "Necrogen Rotpriest Toxic Overload" win condition omits "to a player"; titan-convergence's Planar Nexus highlight says "instant Tron assembly" where the Thespian's Stage highlight says two cards instead of three.
- (optional, blocks nothing) 2026-12-30 Whether the export-time allowance given for hidden-legion (about 8% more CPU, over the 5% limit) covers other decks too.
- (optional, blocks nothing) November 2026 Whether a deck page's header note beside PERFORMANCE, 4 to 6 short lines in a window 769 to 898 px wide, is too tall (not re-checked).

## Open, not started

Larger:

- Phase 7 of the frontend plan ([`DEC-149-plan.md`](DEC-149-plan.md)), queued since May 2026: move repeated interface parts (Sigil, MonoLabel, RuneRule, PriceChip, StatBlock, SwapRow) into shared components, a font-size token scale, replacing hex colours by tokens, and an optional service worker. None of the six components exists; `Apothecary.tsx` keeps its score ring until then.
- `legacy/` was to be deleted one release after the cutover of 2026-05-05 (`legacy/README.md`); it is still in the repository.

Small repairs, documents:

- No ruling was found on whether an effect that makes an ability trigger an additional time (Panharmonicon, Dr. Beverly Crusher) applies to one that triggers only once each turn (Kíli the Resourceful in anvil-chorus, Kwia Vigorbloom in perpetual-bloom). Both decks' texts assume it does not; correct them if a ruling says otherwise.
- `AGENTS.md`: four exporter line numbers (`:4140`, `:4336`, `:4417`, `:5421`) point at unrelated lines.
- `AGENTS.md`: says Bloodletter of Aclazotz doubles each drain "while it is on the battlefield", without "on our turn".
- `docs/archetype-recipes.md` line 3 still says "draft, pending board approval", though `AGENTS.md` uses the recipes.
- `docs/combo-synergy.md` section 6 still says to raise the loader's cache key when the bundle's shape changes; the loader keeps no Combo Lab file.
- `docs/prerelease-playbook.md`: the trap about `dump_set.py` and Scryfall's keyword field is fixed in the tool; "CEO" and "board" are roles of the earlier agent team.
- `docs/prerelease-playbook.md` lacks a lesson of November 2026: name every group that gives an ability to a whole class of creatures, and judge the format's speed. The per-card grades for Star Trek missed such a group (the Borg).

Small repairs, simulators and tests:

- A deck with no `SPELL_COST_REDUCERS` entry stops the export only after its mana simulation has run; an earlier stop saves that run.
- `tests/fixtures/gate_substitutes.json`: its `_about` opens with "the 15 decks with a combo check"; the file holds 13 blocks.
- titan-convergence: Conduit of Ruin's tags say that it finds any colourless creature; the card finds only mana value 7 or more, which no tag field can state. No figure reads it today: the card is a creature that puts what it finds on top of the library, cast for its body.
- `ManaEngine.rock_defs` is read only by tests, and `KEPT_NOT_PROBED` (`tests/test_mana_simulation_tables.py`) by no code.
- `GOLDFISH_LAND_DROPS` in the exporter is a table with one deck, titan-convergence.
- The exporter takes a median turn from percentages already rounded to one decimal, so 49.95% and 49.94% give different turns; `win_turn` in `metrics.json` reads the same rounded figures.
- exponential-growth's export ran close to the 5% limit on added time; an untried saving is to offer a {1} conversion only when its colour is asked for (not re-checked).
- anvil-chorus: no mana-simulation test notices when its mana simulation casts Solemn Simulacrum before Archaeomancer's Map; only Stoic Farmer's place, last of the three land searches, is tested.
- `TurnOneDrawTests` (`tests/test_export_simulation_results_helpers.py`): a comment says that an opening seven of two rocks and no land is kept because it holds two mana sources. Since 2026-12-29 a hand with no land goes back (`LEAST_LANDS`), so the game plays the third hand, which is always kept.
- The goldfish's mulligan text, in the docstring of `goldfish_castable_sources` and in every deck's method text, says that "a land that a card in the hand would find" is not seen, though the same text counts a fetch land as a land it can find. The mana engine's own text says it right: "the land a cast card would find".
- Two gaps in the mana-simulation tests: the Signet games (`tests/test_mana_simulation_exponential_growth.py`) assert each turn's totals alone, which cannot tell a joint payment from one flexible mana, and the mana table guard's opening hands can hold two of a basic land the deck has one of (not re-checked).
- The land-sacrifice engine accepts a station body that leaves at the upkeep; no deck has one. Remove the path if none returns.

Small repairs, Combo Lab and site:

- Combo knowledge base: wrong features on Mirkwood Bats, Vraska, Betrayal's Sting and Unbound Flourishing (the last not re-checked), and an `untap` event on Lwaxana Troi; 86 entries wait for a classifier run.
- Combo knowledge base: `deterministic_signal_count` is computed in two ways by its writers (nothing reads it); Corpse Hauler's entry holds its old card text, since a merge never refreshes an existing entry.
- `scripts/qe1_regression.py` looks for win results under `meta.features`, which the matcher index does not have; `scripts/combo_verifier_lib.py` says "at least" in the blink rule where the code asks for more.
- Combo Lab: the effect that recomputes completions leaves `owned` out of its dependencies.
- Combo Lab: Spellbook combos match a two-faced card by its front face only, and a pasted "Naktamun Lorespinner // Wheel of Fortune" is read as the separate card Wheel of Fortune (not re-checked).
- Shopping and the Atlas do not resolve an import that names only a back face (not re-checked).
- Scrying and Combo Lab format counts in the browser's locale, where Performance uses `en-US`.
- `CardTile.tsx`: the fallback picture's gradient id repeats when two cards share a seed.
- The Commander Spellbook export cached in the main checkout is of 2026-12-16, older than the committed files (2026-12-30), so an `--offline` sync refuses to run there until one run without it.

## Planned

- scorched-orbit: when the owner says the deck is built, remove `status: "brewing"` from its `deck.json` and its `data/index.json` entry.
- chain-ignition: the record of swap round 5 says Mistrise Village was "found and not proposed"; the owner decided on 2026-12-23 that it stays out. Write that with the next change to the deck.

## Parked

Not to be started or proposed unprompted.

Simulator items. Items 1 to 6 were parked after the ranking of 2026-12-21; items 7 to 13 keep its order.

1. What the goldfish's tutors cast on an opponent's turn (built on 2027-01-01) leave out, each reading low: a cast in our upkeep when no mana was left over, a search for a land or for a card that completes no line (a tutor whose search comes to nothing after its cast triggers is spent for nothing, and none is cast only to be a graveyard card for Underworld Breach), a search for a cheaper combo line once one is complete, mana held back for the tutor on our own turn, and the extra mana of Seedborn Muse and Drumbellower (stampede-acres) and of Utopia Sprawl (perpetual-bloom).
2. A payment that looks at the rest of the hand. Parked 2027-01-01. The goldfish pays by a fixed order and can leave another castable spell unpaid (reads low; each deck's count is in `PAYMENT_ORDER_GAMES`). First step: a trial.
3. titan-convergence: the goldfish plays Eye of Ugin when its discount casts a spell that turn. Parked 2026-12-31. At 583 of 5,015 land drops that passed over it, it would have cast one more spell. First step: a trial of the net effect.
4. The goldfish's payment follows the mana engine's for The Mycosynth Gardens, Opal Palace, Hall of Oracles (each {C} alone today) and Manaweft Sliver. Parked 2026-12-31.
5. What a land search of a spell or an ability finds in the goldfish follows the one land order. Parked 2026-12-31. First step: a trial.
6. Which two lands Scorched Ruins takes in titan-convergence's goldfish. Parked 2026-12-29. A trial fix moved two figures by 0.1.
7. Colour-source count: does not read "mana of any one color", Reflecting Pool or Urborg's effect. Worth up to 0.3 points of deck health.
8. Re-fit of the band rows in `data/bracket-philosophy.md`, which feed only the non-blocking strategy-ceiling warnings.
9. Exporter tests that pin live deck figures: a swap in those decks means a recount by hand (not re-checked).
10. Stated floors of the mana simulations (sources that do not grow from a later play of the same turn, such as Crypt Ghast and Utopia Sprawl), each put at 0.2 points or less.
11. hidden-legion's mana simulation: the payment misses some legal sequences beside Wirewood Channeler, and Mutable Explorer's Mutavault token is not counted. titan-convergence's goldfish casts Extraplanar Lens and exiles no land to it.
12. Small guard gaps: a "Lander" subtype would fool the land type check, and `land_search_finds` reads only the front text of a spell // land card (not re-checked).
13. `scripts/auto_tag_roles.py --retag-tutors` overwrites hand-set roles. Avoided by not running it; needs a classifier that tells one-shot from repeatable searches.

Simulator findings with no rank:

- In the health score's deployment curve a threat with {X} is priced at X = 0; a creature with {X} and a mana value under 3 is no threat to the goldfish (the second approved as out of scope, 2026-12-22).
- Neither simulation discards down to seven cards at the end of a turn.
- A tutor cast on an opponent's turn reads high where an opponent would make us shuffle, discard or mill before the draw, where the mana would be kept for a counterspell, and where cards known to be at the bottom of the library would have been shuffled in (the last at most 0.15 points of `comboLethal` at turn 8).
- The combat convention reads Witherbloom as 9 where her power is 5; a god below its devotion still attacks; zada-hedron-grinder's two spree cards are cast below their least cost; draw is credited only from "draw N cards" text (Expressive Iteration reads 0).
- broodfire-hatchery: creatures hatched through Seedborn Muse count in the same turn's combat (not re-checked).
- gathering-shadow: the draw of a Ring temptation discards the whole hand, combo pieces included (not re-checked for the pieces).
- perpetual-bloom: Enlightened Confidant is ordered as a draw card, Storm Herd is cast for no effect and may fit the style `tokens` better than `burst`, a printed lifelink is not read as life gain by the Combo Lab (not re-checked), and no check says that a `LIFE_GAIN_ENGINE` entry has every key.
- The colour-source count does not read Priest of Forgotten Gods ("You add {B}{B}").
- The order in which the goldfish gives up lands (`least_mana_first`), the cause of item 6, also serves Lotus Field, Harrow, Hearthhull and Simic Growth Chamber; its effect there is not measured.
- Not modelled: Treasure and other token mana outside the decks' own engines, rituals, mana from tapping other creatures, waterbend.

Roles and tags:

- Possible role lines: Reassembling Skeleton (witherbloom-the-balancer), Sinew, Predatory and Cloudshredder Sliver (hidden-legion), Goblin Chieftain (zada-hedron-grinder), Glacial Chasm (scorched-orbit), Big Score and Unexpected Windfall (hoard-and-bleed: tagged as card draw, each nets no card); Natural Order listed under "Free Sacrifice Outlets" in broodfire-hatchery; the pool classifier's `protection` detector, narrower than the role.

Combo Lab:

- Scope rules for the synergy rows: on hold since 2026-12-12. 32 false rows remain in the decks' default view; four of the six planned rules would remove real pairings too.
- Deferred 2026-12-11: real mana amplifiers that are missed (Kinnan, Mana Reflection, Nyxbloom Ancient), Restless Ridgeline as a rock that untaps itself, and 2,351 knowledge-base entries with only a trigger left unclassified (the count not re-checked).
- Left unfixed by the owner's decision of 2026-12-11: a failed load of a Tier B file other than a 404 rejects the whole deck; Analyze pressed during a deep scan can merge the old list's triples; an index failure with a stored deck shows an empty deck list and no error; a failed completion search leaves out Tier C without a word, and "Add a Synergy" shows 60 where the page says "10 of 3762" (these two not re-checked).

Decks, raised only if the owner asks:

- titan-convergence: no further deck work (owner, 2026-11-11). Left on purpose: `KEY_COMBOS` tracks only the Basalt Monolith line; Kozilek, the Great Distortion is not in the "Eldrazi Titans" category; only the two Sensei's Divining Top lines are `kind: "combo"`.
- chain-ignition, for a later round: Delayed Blast Fireball (if boards of small creatures recur), Kessig Flamebreather, Tomik, Sensei's Divining Top (with Harnfel a near-miss combo), Amphibian Downpour, Hexing Squelcher, a one-sided sweeper. The last sentence of the "Trigger doublers" synergy is true for each doubler alone.
- perpetual-bloom, for a later round: Lathiel, the Bounteous Dawn, Crested Sunmare, Ocelot Pride, Hardened Scales, Cathars' Crusade, Verdant Kraken, Heroic Intervention; a measurement of Radagast's discount.

## Deferred

- scorched-orbit: the Trigger-2 re-assessment, due by the swap rounds since the build, waits until the deck is built and played (owner, 2026-12-14). Left to it:
  - research that round 5 skipped (2026-12-18): the pool's top 50 and gap seats, the `lands-matter` recipe, tapped lands and fixing candidates, the other Spellbook near-misses, YouTube, Moxfield, a web search, the EDHREC diff by category;
  - simulator rules (owner, 2026-12-15): landfall damage of Tannuk, Sabotender and Koth, Kurkesh with Genesis Device, lands played from the graveyard; also unexplained: cutting Exploration or Azusa raises readiness, and no commander tax is read;
  - cards to judge: Retreat to Hagra, Skittering Precursor, Tireless Provisioner, Popular Egotist, Baloth Prime, Braids, Unwinding Clock, Seedborn Muse, Wound Reflection.
- broodfire-hatchery: the Trigger-2 re-assessment is due by the swap rounds since its last assessment, and deferred by the owner (2026-11-17; on 2027-01-01 both this and scorched-orbit's until the owner has played more games with the decks). Raise it with the next swap round of the deck. Left to it: 18 cards played in 40% or more of EDHREC lists and not in the 99; draw cards that rank as cuts; cards that put a creature onto the battlefield (Ilharg, Sneak Attack, Elvish Piper, Quicksilver Amulet); the near-miss combos of Approach of the Second Sun and of Terror of the Peaks (Orthion, Rionya, Devastating Onslaught, Polyraptor, Vrondiss); a synergy entry for the included combo 3750-4050-4373; loose card wording in the guide text (Aura Shards, Annie Joins Up, Palani's Hatcher, Fecund Greenshell).
- gathering-shadow: a merit check of seven EDHREC cards at 40% or more, in the deck's next proposal: Crumbling Necropolis, Blasphemous Act, Arcane Denial, Sunken Hollow, Lord of the Nazgûl, Anger, Living Death.

## Declined (not to be proposed again)

- 2026-12-22 Bottoming held tutor and recursion cards first in a paid mulligan (at most 0.4 points of `lethalProxy`).
- 2026-12-15 A goldfish rule for Kurkesh's copies of Hearthhull's abilities in scorched-orbit (under half a point).
- 2026-12-12 Changing the death-trigger tags of the combo knowledge base: they stay as they are, though some cards lack one.
- 2026-12-10 A goldfish rule for Fraying Omnipotence in scorched-orbit.
- 2026-12-02 Changing the hatch order in broodfire-hatchery: each hatch's Great Henge trigger resolves before the next hatch.
- 2026-12-02 Casting cost reducers first where the cast order treats them as threats.
- 2026-11-30 Modelling Faeburrow Elder's mana and attack in the same turn exactly: a stated limit.
- 2026-11-30 Turning the sources of deck synergies into links: left as they are.
- 2026-11-24 Modelling the shuffle after a land search in the mana simulations: a stated limit.

## Dropped

- 2026-12-21 The Star Trek back-test (DEC-1228; its plan stays in `analysis/prerelease/trk/`).
- 2026-12-21 A Smaug, the Impenetrable deck (DEC-473).
- 2026-11-27 Five brewing decks removed: grave-dividends, slivers, armory-protocol, shield-doctrine, gandalf-party-guest.
- 2026-08-24 Four decks removed and not to be considered again (DEC-551): pyre-and-panic, aziza-mage-tower-captain, calculated-infinity, superfriends-esika.

## Deck assessment baselines

From which commit a deck's swap rounds are counted, for a deck that no "Trigger-2 re-assessment" commit names (`AGENTS.md`, Trigger 2). Delete a row once one does.

| Deck | Last full assessment | Commit | Source |
|---|---|---|---|
| anvil-chorus | DEC-686 new-deck build (2026-09-07) | `1170312a` | `d33148f3`'s message and the DEC-706 and DEC-806 notes count rounds from this build |
| creeping-corruption | DEC-384 review of the DEC-369 cycle, closed by DEC-391 (2026-07-03) | `acb464fb` | commit messages (DEC-391 closes what DEC-384 left) |
| eternal-agony | DEC-464 Trigger-2 re-assessment (2026-07-23) | `9c9f572d` | issue title; the DEC-946 note "round 1 since DEC-464" |
| exponential-growth | DEC-556 Trigger-2 re-assessment, round 2 (2026-08-25) | `8f6b426f` | DEC-556 close-out: "next baseline is DEC-556 (8f6b426)" |
| hidden-legion | DEC-373 review of the DEC-369 cycle (2026-07-03) | `26594867` | commit message, issue title |
| scorched-orbit | new-deck build (2026-12-09) | `2df6edfc` | owner decision, 2027-01-01 |
| the-white-forge | DEC-374 review of the DEC-369 cycle (2026-07-02) | `e02c93f3` | commit message, issue title |
| verdant-tide | DEC-569 Trigger-2 re-assessment (2026-08-28) | `e72efb5b` | DEC-569 close-out: "future counts baseline = e72efb5" (its message says "Trigger-2 package", so the search misses it) |
| witherbloom-the-balancer | DEC-379 review of the DEC-369 cycle (2026-07-02) | `8bde4018` | commit message, issue title |
| zada-hedron-grinder | DEC-369 fleet assessment; its review DEC-372 was cancelled (2026-07-02) | `96fc241e` | inferred: the deck's last change in the DEC-369 cycle (DEC-370 combo tagging) |
