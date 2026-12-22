// Deck JSON loader.
//
// Fetches data/index.json, data/card-metadata.json + per-deck {deck,simulation,metrics,candidates}.json
// plus the three Combo Lab artifacts, and returns the bundle shape that
// normalize.ts expects.
//
// Persisted to localStorage: index, card-metadata and, per deck, only
// deck + simulation + metrics (DEC-942).
// The four large artifacts (candidates, spellbook-combos, synergy-candidates,
// tier-b-loops) are 11.7M chars fleet-wide against a ~5.2M browser quota, so
// caching them starved user data — an imported owned-cards map had no room and
// the write was silently dropped. They are re-fetched on every loadDeck and
// lean on HTTP caching instead.
//
// Production deploy (Phase 6) places dist/ next to data/ at the host root, so
// `/data/...` is the same origin. In dev the vite middleware in vite.config.ts
// proxies /data/* to ../data/*.

import { cardCache, type CardCache } from './cardCache';
import type {
  RawCandidates,
  RawCardMetadata,
  RawCardMetadataMeta,
  RawDeck,
  RawDeckBundle,
  RawDeckIndex,
  RawDeckIndexEntry,
  RawMetrics,
  RawSimulation,
} from './types';
import type { SpellbookDeckCombos } from './spellbook';
import type { DeckSynergyCandidates } from './synergy';
import type { DeckTierBLoops } from './tierB';

// Bump suffix when the persisted shape or upstream data semantics change so
// returning users don't read stale bundles. v5 (DEC-206): Eternal Agony
// bracket re-tune to B4 — 6-card swap (Kederekt/Maddening Hex/Firebrand/Cursed
// Mirror/Gleeful Arsonist/Fiery Inscription -> Vampiric/Diabolic Intent/Grim
// Tutor/Mana Vault/Animate Dead/Entomb), bracket 5 -> 4, GCs 8 -> 10.
// v5 -> v6: sim-fidelity follow-up (DEC-206) — Hidetsugu+Solphim tagged as
// kind:combo, tutor_mode/extra_cost schema added; simulation.json values shift
// for eternal-agony, gathering-shadow, eternal-harvest.
// v6 -> v7 (DEC-226): added Witherbloom Balance deck + index reorder.
// v7 -> v8 (DEC-235): card-metadata.json refreshed to cover all decks (was
// missing ~80 cards including Vampiric Tutor, Demonic Consultation, Thassa's
// Oracle, Witherbloom landbase); some tiles rendered "—" mana cost waiting on
// the live-Scryfall fallback. Bump invalidates the persisted card-metadata
// envelope so returning users pick up the fresh data immediately.
// v8 -> v9 (DEC-271): added zada-hedron-grinder deck (Hedron Storm); index
// reorder placed it before Genesis Protocol. Bump invalidates cached deck
// index so returning users see the new deck without manual cache clear.
// v9 -> v10 (DEC-271): swapped Magmatic Hellkite → Spinerock Tyrant
// (board-approved); bump invalidates cached Zada decklist so returning
// users pick up the new card immediately.
// v10 -> v11 (DEC-275): swapped Sword of the Animist → Selfless Safewright
// in Verdant Tide; bump invalidates cached decklist.
// v11 -> v12 (DEC-271): swapped Swiftfoot Boots → Hexing Squelcher in Zada
// (board-approved); bump invalidates cached decklist.
// v12 -> v13 (DEC-280): four Witherbloom Balance swaps (Hidden Stockpile →
// Yawgmoth; Emeritus → Parallel Lives; Reclamation Sage → Bastion of
// Remembrance; Foulmire Knight → Reassembling Skeleton).
// v13 -> v14 (DEC-281): five Quill of Casualties swaps (Karmic Guide →
// Teysa Karlov; Fellwar Stone → Deadly Dispute; Cruel Celebrant → Dark
// Prophecy; Grim Tutor → Plumb the Forbidden; Generous Gift → Teferi's
// Protection); bracket 3 → 4 (4 GCs now).
// v14 -> v15 (DEC-281 follow-up): swap Teferi's Protection → Clever
// Concealment (instant convoke phase-out); non-GC so bracket reverts 4 → 3.
// v19 -> v20 (DEC-287 Verdant Tide swaps 2026-05-19): force-invalidate after
// Hunter's Talent/Fierce Empath -> Beastmaster Ascension/Unnatural Growth swap.
// v20 -> v21 (DEC-287 follow-up 2026-05-19): reverse Beastmaster Ascension
// (deck not combat-attack-heavy) -> Llanowar Tribe (sustained GGG + 3/3 body).
// v21 -> v22 (DEC-290 2026-05-21): Hidden Legion deck added (slot 12); r7-r10
// swaps incl. Hatchery Sliver + Thrumming Hivepool + Stinging Study + Patriarch's Bidding.
// v22 -> v23 (DEC-293 2026-05-24): Superfriends Esika deck added; Genesis Protocol removed.
// v23 -> v24 (DEC-293 follow-up 2026-05-24): Superfriends Esika swap Vraska Relic Seeker -> Leyline of the Guildpact.
// v24 -> v25 (DEC-293 follow-up 2026-05-24): walker protection swap (Magistrate's Scepter + Innkeeper's Talent -> Sphere of Safety + Heroic Intervention).
// v25 -> v26 (DEC-293 follow-up 2026-05-24): force-invalidate so deployed UI picks up the latest superfriends-esika deck.json + simulation.json immediately.
// v26 -> v27 (DEC-297 2026-05-26): "brewing" deck status added; superfriends-esika flipped to brewing.
// v27 -> v28 (DEC-297 follow-up 2026-05-26): brewing badge added to Codex + Scrying surfaces.
// v28 -> v29 (DEC-299 2026-05-27): Aziza, Mage Tower Captain (Mage Tower Brigade) deck added at slot 13 (right before first brewing entry per catalog convention); ships with simulation.json + metrics.
// v29 -> v30 (DEC-299 follow-up 2026-05-27): Aziza simulation.json regenerated via export_simulation_results.py with proper schema (deckHealthScore, goldfish, reliabilityMetrics) so Compare tab populates.
// v30 -> v31 (DEC-299 follow-up 2026-05-27): Zada (Hedron Storm) simulation.json finally written — new mana_simulation_zada_hedron_grinder.py + export_zada() wired into the pipeline; Compare row populates now.
// v31 -> v32 (DEC-299 v8 2026-05-27): Aziza Roaming Throne -> Wedding Announcement (board feedback: a narrow card swapped, partly for a non-merit reason, for a saga with anthem+draw+tokens); sim regenerated.
// v32 -> v33 (DEC-303 v9 2026-05-27): Aziza aggression pass — 7 swaps (Reforge→Imperial Recruiter, Idol→Ranger-Captain, Mentor of the Meek→Mother of Runes, Increasing Devotion→Empty the Warrens, Hour of Reckoning→Intangible Virtue, Big Score→Guttersnipe, Wrenn's Resolve→Jeska's Will), winConditions[] block added (unlocks combo lethal in sim — was reporting 0%, now 23.6% by T6 / 28.9% by T7), strategyOverview rewritten to drop 20 stale card refs. GC count 2→3, curve 2.9→2.5.
// v33 -> v34 (DEC-306 v10 2026-05-28): Aziza Magus of the Wheel → Flashback ({R} Instant, SOS). 1-mana yard recursion replaces narrow creature hand-refill; Aziza-copyable, fires Storm-Kiln Magecraft on both cast and copy, replays X-spell go-wide bombs (Empty the Warrens / Secure the Wastes / Forth Eorlingas! / Grand Crescendo) and Jeska's Will. New Aziza+Flashback+Storm-Kiln synergy entry, Card Advantage→Spell-Copy & Spellslinger Payoffs category move, v10 sources entry documenting cut rationale.
// v34 -> v35 (DEC-311 2026-05-29): metrics.json now ships a derived win_turn { best, typical, contested } triple surfaced on the Vitals card; force-invalidate so returning users see the new readout.
// v35 -> v36 (DEC-318 2026-06-01): new brewing deck "Calculated Infinity" (Zimone, Infinite Analyst). Force-invalidate so returning users see the new index entry.
// v36 -> v37 (DEC-318 2026-06-01 post-audit): Calculated Infinity board-approved swap +Hullbreaker Horror / -Paradox Surveyor.
// v37 -> v38 (DEC-327/DEC-329 2026-06-03): Mutant Multiplication board-approved swap +Kutzil, Malamet Exemplar / -Basalt Monolith.
// v38 -> v39 (DEC-331 2026-06-05): Calculated Infinity graduates from brewing — status removed and entry reordered above brewing decks in index.json.
// v39 -> v40 (DEC-332 2026-06-05): Calculated Infinity simulation.json finally written (new mana_simulation_calculated_infinity.py + export_calculated_infinity() wired in); force-invalidate so Compare tab populates for returning users.
// v40 -> v41 (DEC-331 2026-06-05 board-approved mana-base rebalance): Calculated Infinity drops LD (Strip Mine, Wasteland) + 5 fetches, adds Forest, 2× Island, Halimar Depths, Simic Growth Chamber, Path of Ancestry, Llanowar Reborn. Sim + metrics regenerated.
// v41 -> v42 (DEC-331 2026-06-05 board-approved X-density add): Calculated Infinity +Pull from Tomorrow / -Mystic Remora.
// v42 -> v43 (DEC-331 2026-06-05 board-approved swap, for a non-merit reason): Calculated Infinity Llanowar Elves -> Fyndhorn Elves (strict functional reprint).
// v43 -> v44 (DEC-331 2026-06-05 illegal-land fix): Calculated Infinity -Lush Portico (Forest/Plains, illegal in {U}{G} CI) / +Flooded Grove (filter dual). Metrics global 85 -> 86, mana 73 -> 74.
// v44 -> v45 (DEC-334 2026-06-15): tokens[] computed for 8 decks that shipped without it (Witherbloom Balance, Quill of Casualties, Hedron Storm, Pyre & Panic, Hidden Legion, Mage Tower Brigade, Calculated Infinity, Esika's Council); force-invalidate so returning users see the Tokens section.
// v45 -> v46 (DEC-334 2026-06-15 board catch): drop false-positive "Shadows Over Innistrad Checklist 2" marker from Quill of Casualties (checklist printing artifact misread as a marker; compute_tokens.py filter now excludes any "...Checklist..." name, not just trailing "Checklist").
// v46 -> v47 (DEC-334 2026-06-15 board catch): add Hanweir's 3/2 Eldrazi Horror token to Pyre & Panic; compute_tokens.py now harvests meld-result tokens (one hop past the meld pieces) when every meld piece is in the deck.
// v47 -> v48 (DEC-336 2026-06-15): new brewing deck "Hivebound Cascade" (The First Sliver, 5C Sliver tribal cascade) added at the brewing-group tail of index.json; ships with deck.json + tokens[] + metrics. Force-invalidate so returning users see the new entry.
// v48 -> v49 (DEC-337 2026-06-15): Hivebound Cascade bespoke Monte Carlo simulation.json (5C no-fetch manabase); metrics refreshed (confidence margin 15 -> 5, win-turn triple populated). Force-invalidate so returning users see the simulation-backed Compare numbers.
// v49 -> v50 (DEC-347 2026-06-22): catalog changes — Calculated Infinity marked brewing (moved to brewing group); Mutant Multiplication deck removed entirely. Force-invalidate so returning users see the updated catalog.
// v50 -> v51 (DEC-347 2026-06-22): new brewing deck "Stampede Acres" (Baylen, the Haymaker — Naya tokens go-wide) added at the brewing-group tail; ships with deck.json + tokens[] + candidates + metrics (global 83). Force-invalidate so returning users see the new entry.
// v51 -> v52 (DEC-347 2026-06-22): Stampede Acres bespoke Monte Carlo simulation.json (new mana_simulation_stampede_acres.py + export_stampede_acres wired in); metrics refreshed (confidence margin 15 -> 8, win-turn triple populated, Baylen median cast T3). Force-invalidate so Compare populates the simulation-backed numbers.
// v52 -> v53 (DEC-347 2026-06-22): project-wide MDFC policy fix. Display now buckets by the FRONT (non-land) face (classifyTypeLine split on // — Hagra Mauling / Valakut Awakening move from Lands to Instants). Metrics use front-face land detection so transform DFCs (Ojer Taq) count as their cast face, modal spell//land MDFCs stay 0.5 land + 0.5 spell, Pathways/Westvale stay full lands. Data fixes: Hagra role land->removal-spot + type (eternal-harvest/silverquill/witherbloom), Valakut type (zada), removed erroneous is_mdfc_land on Needleverge Pathway (aziza) + Hanweir Battlements (pyre). Metrics regenerated for the 7 affected decks.
// v53 -> v54 (DEC-347 2026-06-22): board renamed the new Naya tokens deck "Stampede Acres" -> "Field of Blades" (subtitle "Every Acre an Army"); id stays stampede-acres. Force-invalidate so the catalog/guide show the new name.
// v54 -> v55 (DEC-347 2026-06-22): Field of Blades graduates from brewing — status removed from deck.json + index.json, entry reordered above the brewing group (board is assembling it). Now appears in Shopping. Force-invalidate so returning users see it as a production deck.
// v55 -> v56 (DEC-347 2026-06-22): Field of Blades board-approved swap -Ivy Lane Denizen / +Mother of Runes (Ivy Lane was a redundant combo piece — Scurry Oak still goes infinite with Rosie Cotton; Mother protects the engine). Combo win-condition/synergy refs updated to Scurry Oak + Rosie Cotton; candidates + metrics + sim regenerated (global 81 -> 83).
// v56 -> v57 (DEC-347 2026-06-22): Field of Blades board-approved swap -Heroic Intervention -Skyclave Apparition / +Scute Swarm +Pest Infestation (two unconditional X/landfall token producers; Pest also doubles as artifact/enchant removal). tokens[] Illusion->Pest; candidates + metrics (global 83->81, traded interaction for producers) + sim regenerated.
// v57 -> v58 (DEC-347 2026-06-22): Field of Blades mana-base rebalance — basics 5F/4P/4M -> 5F/6P/2M to match the white-heavy pip demand (W 52% / G 30% / R 18%; lands were an even 21/21/21). White sources 21->23, red 21->19. Metrics + sim regenerated.
// v58 -> v59 (DEC-347 2026-06-22): Field of Blades basics fine-tune 5F/6P/2M -> 4F/7P/2M (board split-the-difference vs Archidekt's heavier Plains rec). White sources 23->24; green still dork-backed. Metrics + sim regenerated.
// v59 -> v60 (DEC-347 2026-06-22): Field of Blades board-approved swaps -Ojer Taq -Jetmir / +Carrot Cake +Worldly Tutor (cut a redundant 6-mana tripler + a win-more anthem for a cheap token/scry/life smoother and a {G} creature tutor that fetches Seedborn/Craterhoof/combo pieces). GCs 5->6. tokens[] +Rabbit; metrics (81->83, lower curve + consistency) + sim regenerated.
// v60 -> v61 (DEC-347 2026-06-23): Field of Blades nonbasic color fix -Castle Embereth -Rogue's Passage / +Eiganjo (W + removal channel) +Wooded Bastion (G/W filter dual). Shifts the red-skewed nonbasics toward white (nonbasic W17/R17 -> W19/R16; total W24/R19 -> W26/R18) to match the W52/R18/G30 pip demand. Metrics + sim regenerated.
// v61 -> v62 (DEC-347 2026-06-23): Field of Blades board-approved swaps -Mentor of the Meek -Bennie Bracks / +Enduring Innocence +Sylvan Library (Enduring = free power<=2 draw + lifelink + resilient enchantment recursion; Sylvan = premium top-deck selection) AND lands -Den of the Bugbear -1 Mountain / +Windswept Heath +Prismatic Vista (two fetches: landfall double-dips, thinning, Sylvan shuffle synergy). 99/38 lands held; GCs stay 6. Metrics + sim regenerated.
// v62 -> v63 (DEC-347 2026-06-23): Field of Blades board-approved swap -1 Plains / +Turbulent Steppe (RW dual, Mountain Plains types; untapped once opponents control 8+ lands ~T3 in a pod). Adds a red source back (16->17, easing Kiki's RRR) without costing white, and is fetchable by Windswept Heath. Basics 4F/6P/1M; 99/38 held. Metrics + sim regenerated.
// v63 -> v64 (DEC-351 2026-06-24): new brewing deck "Exponential Growth" — Zimone, Infinite Analyst +1/+1 counters / Hydra go-big (2nd Zimone build, distinct from Calculated Infinity). Built under a non-merit constraint.
// v64 -> v65 (DEC-351 2026-06-24): Exponential Growth protection pass — +Repulsive Mutation +Heroic Intervention / -Kinetic Ooze -Altered Ego (protection 2->4). deck.json/sim/metrics refreshed.
// v65 -> v66 (DEC-351 2026-06-24): promote Exponential Growth brewing -> non-brewing (status removed, moved into production group). Now appears in Shopping/cardAtlas.
// v66 -> v67 (DEC-351 2026-06-24): Exponential Growth tuning — +Strength of the Tajuru +Wan Shi Tong +Valgavoth's Onslaught +Fabled Passage / -Open the Way -Nature's Rhythm -Biomass Mutation -1 Forest. X-density held at 22; sim/metrics refreshed.
// v67 -> v68 (DEC-351 2026-06-24): Exponential Growth +The Great Henge / -Wildwood Scourge (board-approved — card-advantage engine fills the recurring draw gap). sim 81.0 (A); metrics refreshed.
// v68 -> v69 (DEC-351 2026-06-25): Exponential Growth green-mana fix — basics 9F/6I -> 12F/4I, -Arch of Orazca / +1 Forest (Archidekt flagged 70% green demand vs 47% green production). Green-screw T3 ~15% (was higher); 37 lands held.
// v69 -> v70 (DEC-351 2026-06-25): Exponential Growth -Reliquary Tower / +1 Forest (12F->13F). Colorless->green swap: green-screw 15%->13.5% T3 with blue unchanged (~29%); manaReliability 71->71.5, sim 81.3 (A). Strict mana improvement.
// v70 -> v71 (DEC-351 2026-06-25): Exponential Growth -Rapid Hybridization / +Repeal (flexible X-spell cantrip over redundant creature-removal). Kept Beast Within as catch-all; declined Syncopate (counter-saturation). X-density 21->22; sim 81.3 (A).
// v71 -> v72 (DEC-356 2026-06-25): Exponential Growth +Terrasymbiosis / -Cultivate. Counter->card draw engine (wrath-resilient) over redundant ramp (Kodama's Reach retains the identical tapped-fetch effect); ramp was the only over-target role. global 71; sim + candidate pool refreshed.
// v72 -> v73 (DEC-356 2026-06-25): Exponential Growth +Fierce Guardianship / -An Offer You Can't Refuse. Free noncreature counter with Zimone out (the deck's normal state); drops An Offer's 2-Treasure donation. gameChangers 1->2 (B4-legal). global 71->72; counter count unchanged.
// v73 -> v74 (DEC-358 2026-06-26): Field of Blades -Kiki-Jiki/-Zealous Conscripts/-Dictate of Heliod +Cori-Steel Cutter/+Frontline Rush/+Aligned Heart. Cut the backup combo + lowest-synergy anthem for on-theme token engines. Inevitability intact (Scurry+Rosie, Halo Fountain, Craterhoof). gameChangers unchanged at 6; global 84; strategy-ceiling ok.
// v74 -> v75 (DEC-359 2026-06-29): Exponential Growth +Turbulent Wilderness / -1 Forest (13->12). Fetchable G/U dual (Forest Island types) untapped from ~turn 3 in a pod; manabase polish, land count + colors unchanged.
// v75 -> v76 (DEC-359 2026-06-29): Exponential Growth +Mind into Matter / -Stroke of Genius. GU X-sorcery (draw X + free permanent) — Zimone trigger + copied by Unbound Flourishing; board cut Stroke over Pull after a wash-level economy comparison.
// v76 -> v77 (DEC-359 2026-06-29): Exponential Growth +Overflowing Basin / -Tangled Islet. GU dual that enters untapped (net +1 mana via {1},{T}: GU); trims a tapland per B4 manabase philosophy. Land count + colors unchanged.
// v77 -> v78 (DEC-359 2026-06-29): Exponential Growth +Owlin Spiralmancer / -Pathbreaker Ibex. {3}{U} flyer copies first X-spell each turn (any type) — extends copy engine to X-creature Hydras Unbound Flourishing can't; board cut Ibex (no counter synergy) over Master Biomancer.
// v78 -> v79 (DEC-359 2026-06-29): Exponential Growth +Nev, the Practical Dean +Lattice Library / -Warden of the Grove -Master Biomancer. Nev = team trample for countered creatures; Lattice = wipe-proof Fractal engine (resilience 54->57). Metrics-verified (worktree): global flat 72, interaction held 111.
// v84 -> v85 (DEC-367 2026-07-01): The White Forge ETB/LTB assessment 7-for-7. IN Tezzeret Cruel Captain, Ultron Artificial Malevolence, Haliya Guided by Light, White Auracite, Lembas, Aang Airbending Master, Portal to Phyrexia / OUT Mycosynth Wellspring, Mind Stone, Reprieve, Nexus of Becoming, Airbender Ascension, Ao the Dawn Sky, The Eternal Wanderer. Deepens Gandalf-doubled ETB axis + adds Aang as the blink "leave-without-dying" payoff; trims wipe-glut 5->4, keeps Wurmcoil. GC unchanged (6); deck.json/candidates/metrics/sim refreshed (health B/74.5).
// v85 -> v86 (DEC-367 2026-07-01): The White Forge manabase pass — +3 Plains (33->36 lands) / -Basalt Monolith (net-0 without an untapper, colourless), -Jhoira's Familiar (weakest cost reducer), -Urza's Ruinous Blast (per board wipe eval: most self-damaging in an artifact deck; kept engine-safe Avatar's Wrath). manaReliability 62.1->67.3, health B/74.5->A/76.3, 0-1 land keeps 10.3%->7.1%.
// v86 -> v87 (DEC-389/DEC-390 2026-07-02): metrics.json regenerated for all 18 decks with global_health_normalized (fixed-B3 ruler); Compare gains Vitals + Norm. columns reading it. Force-invalidate so returning users refetch metrics and the Norm. column populates.
// v87 -> v88 (DEC-373 2026-07-03): Hidden Legion consistency retune. OUT Conspicuous Snoop/Kiki-Jiki/Impact Tremors (phantom combo, 1.4% assembly @T7), Irregular Cohort, Universal Automaton / IN Flooded Strand, Fabled Passage (37->39 lands, Karsten U/R closed), Kindred Discovery, Esper Sentinel (draw 6->8, median online T5->T2), Graveshifter (recursion gap closed). GC unchanged (3); global 85->93, manabase 64->85, sim health 65.8->67.5.
// v88 -> v89 (DEC-401 2026-07-06): New brewing deck Tidal Legion (Namor the Sub-Mariner, mono-U spellslinger Merfolk tokens, B3+, 0 GC). Board-approved strategy A+B; index.json gains the entry — force refetch so it appears.
// v89 -> v90 (DEC-402 2026-07-06): New brewing deck Armory Protocol (Tony Stark // The Invincible Iron Man, UR Equipment Voltron + artifact deploy, B3+, 0 GC). Board-approved strategy A; index.json gains the entry — force refetch so it appears.
// v90 -> v91 (DEC-402 2026-07-06): Armory Protocol bracket 4- round. IN Aggravated Assault, Isochron Scepter, Dramatic Reversal, Mystical Tutor / OUT Resculpt, Everflowing Chalice, Worn Powerstone, Reality Shift. Bracket 3+ -> 4-, GC 0 -> 1; combo winConditions tagged; sim re-run.
// v91 -> v92 (DEC-401 2026-07-06): Tidal Legion v1.1 board-approved 5-swap package. IN Mystical Tutor, Solve the Equation, Treason of Isengard, Island #27 (35->36 lands), Faerie Mastermind / OUT Think Twice, Deduce, Brineborn Cutthroat, Mocking Sprite, Everflowing Chalice. GC 0->1; metrics 83->87, sim health 78.9 A, LP 82% @T7; recursion gap left half-open by board choice (Relearn declined).
// v92 -> v93 (DEC-402 2026-07-06): Armory Protocol final slot. IN Mana Sculpt (beats Wizard's Retort on rider + cost) / OUT Trailblazer's Boots. Counter suite at 6; deck accepted and closed at 4-.
// v93 -> v94 (DEC-402 2026-07-06): Armory Protocol mana-base round. IN Riverpyre Verge, Turbulent Springs, Fomori Vault / OUT Evolving Wilds, Terramorphic Expanse, Reliquary Tower. Always-tapped lands 3->1; LP 82.4% @T8 (was 76.4); sim 77.2/A.
// v94 -> v95 (DEC-402 2026-07-06): Armory Protocol equipment slot. IN Buster Sword (draw + free-cast MV<=damage on connect, EDHREC 43%) / OUT Mask of Memory (same role, lower ceiling).
// v95 -> v96 (DEC-401 2026-07-06): Tidal Legion v1.2 — board-approved 14-swap package from the EDHREC closing diff. IN Attuma, Harmonized Crescendo, Lullmage Mentor, Raise the Palisade, Harbinger of the Seas, Patchwork Banner, Transcendent Message, Kindred Discovery, Commander's Sphere, Archmage's Charm, Cryptic Command, Hullbreaker Horror, Sink into Stupor, Three Tree City / OUT Kiora, Treasure Cruise, Homunculus Horde, Aether Gale, Chrome Host Seedshark, Worn Powerstone, Commander's Insight, Quick Study, Basalt Monolith, Brush Off, Spellgyre, Season of Weaving, 2 Islands. Metrics 87->89, sim 78.2/A; manaRel gate missed (75.2<79, fallback proved non-functional — repair option pending board).
// v96 -> v97 (DEC-401 2026-07-06): Tidal Legion v1.2.1 board-approved mana repair. IN Island #26 (37 lands) / OUT Rite of Replication. manaReliability 75.2 -> 77.7, health 78.7/A; Finishers category folded, Burst wincon re-anchored on Message; last near-miss combo entries gone.
// v97 -> v98 (DEC-401 2026-07-06): Tidal Legion v1.3 board-approved 3-swap round. IN Roaming Throne (doubles Namor's trigger), Karn's Temporal Sundering, Champions of the Shoal / OUT Dirgur Focusmage, Leitmotif Composer, Mana Sculpt. Counters 10->9; metrics 89->90; sim 78.5/A, LP 77.2% @T7.
// v98 -> v99 (DEC-402 2026-07-07): Armory Protocol Synthesizer round. IN Simulacrum Synthesizer (24 MV3+ artifacts each mint a growing Construct; Tyrant/Cyberdrive/Kappa/Urza all feed on the tokens) / OUT Ancient Stone Idol (board's slot pick).
// v99 -> v100 (DEC-402 2026-07-07): Armory Protocol Krang round. IN Krang, Utrom Warlord (Constructs + bombs gain flying/trample/indestructible/haste) / OUT Fireshrieker (double strike superseded by Mjölnir + Genji). Kill-math prose re-anchored to Mjölnir.
// v100 -> v101 (DEC-414 2026-07-09): Tidal Legion promoted out of brewing — board confirmed the v1.6 list and is building the deck. index.json status flag removed.
// v101 -> v102 (DEC-424 2026-07-10): Shield Doctrine (Captain America, First Avenger — Jeskai equipment voltron, brewing) data artifacts landed: tokens, candidates, metrics (85±5/89), 100k sim.
// v102 -> v103 (DEC-467 2026-07-27): Titan Convergence +Wastes/-Idol of Oblivion; Tidal Legion 4-for-4 swap (IN Island x2, Arcane Denial, Spellgyre / OUT Deekah, Merrow Reejerey, Bident of Thassa, Shark Typhoon) + follow-up +Brush Off/-Arcane Denial.
// v103 -> v104 (DEC-467 round 2 2026-07-27): Tidal Legion board-approved 7-for-7 spell-dense rebuild. IN Fierce Guardianship, Hinder (board pick over Mana Drain), Cyclonic Rift, Quick Study, Commander's Insight, Aquitect's Will, Merrow Commerce / OUT Archmage Emeritus, Attuma, Curiosity Crafter, Master of Waves, Solemn Simulacrum, Merfolk Sovereign, Faerie Mastermind. GC 1->3 (at 3+ cap); metrics 95->94, sim 78.4/A; counters 11->13, draw 10->12.
// v104 -> v105 (DEC-467 2026-07-27): Titan Convergence board-approved land tune-up — OUT Cloudstone Curio, Mirage Mirror / IN Wastes x2 (11->13; 37->39 lands). Rings of Brighthearth kept.
// v108 -> v109 (DEC-487 2026-08-15): Combo Lab (DEC-476 Phase 0). Deck bundles
// now carry a `spellbookCombos` member loaded from
// data/commanders/{id}/spellbook-combos.json (precomputed Commander Spellbook
// included + near-miss combos). Bump invalidates the persisted deck envelope so
// returning users pick up the new member. (The 13 MB matcher index used by
// paste mode bypasses this localStorage cache entirely — see data/spellbook.ts.)
// v109 -> v110 (DEC-472): gandalf-party-guest (Arcane Convocation) added.
// v110 -> v111 (DEC-491 2026-08-15): Combo Lab Tier-C (DEC-476 Phase 2). Deck
// bundles now carry a `synergyCandidates` member loaded from
// data/commanders/{id}/synergy-candidates.json (precomputed heuristic synergy
// pairs/triples/4-cycles). Bump invalidates the persisted deck envelope so
// returning users pick up the new member. (The 3.3 MB feature index used by
// paste mode bypasses this localStorage cache entirely — see data/synergy.ts.)
// v111 -> v112 (DEC-501 2026-08-15): Combo Lab Tier-B (DEC-476 Phase 3). Deck
// bundles now carry a `tierBLoops` member loaded from
// data/commanders/{id}/tier-b-loops.json (precomputed deterministic loop
// verdicts: verified/corroborated loops, near-misses, provenance-gate caps).
// Bump invalidates the persisted deck envelope so returning users pick up the new
// member (guards the "no dark period" regression — see DEC-491 B1 lesson).
// v113 -> v114 (DEC-533 2026-08-16): dark-dominion renamed to gathering-shadow;
// cached envelopes under the old id would orphan the catalog entry.
// v114 -> v115 (DEC-538 2026-08-17): new deck grave-dividends (Bartolomé del Presidio
// Orzhov aristocrats sacrifice-loop) added; Quill of Casualties (silverquill-the-disputant)
// dismantled. Bump invalidates cached catalog + orphaned Quill envelope.
// v115 -> v116 (DEC-532 2026-08-17): grave-dividends manabase package — Fetid Heath,
// Tainted Field, Shineshadow Snarl, Shattered Sanctum, Agadeem's Awakening, Emeria's Call
// in; Redemption Choir, Sevinne's Reclamation, Corpse Augur out; deck moved to brewing.
// v116 -> v117 (DEC-532 2026-08-17): grave-dividends brewing status was set in
// index.json only; the web reads status from deck.json (normalize.ts) — add it there
// and bust cached copies so the BREWING pill renders.
// v117 -> v118 (DEC-541 2026-08-17): gandalf-party-guest swap round 5 — Azami, Magma Opus,
// Harmonized Crescendo, Sakashima of a Thousand Faces in; Hurkyl, Vendilion Clique,
// Dig Through Time, Blasphemous Act out.
// v120 -> v121 (DEC-547 2026-08-22): gandalf-party-guest swaps A+B — 1 Island ->
// Hydroelectric Specimen, 1 Mountain -> Pinnacle Monk (MDFC pay-life lands).
// v121 -> v122 (DEC-547 2026-08-22): gandalf-party-guest round 7 — Harmonized
// Crescendo -> Austere Command, Magma Opus -> Narset's Reversal.
// v122 -> v123 (DEC-548 2026-08-22): hoard-and-bleed round 10 — Night's Whisper ->
// Bolas's Citadel (first GC), Lotus Petal -> Fake Your Own Death.
// v123 -> v124 (DEC-544 2026-08-22): new brewing deck broodfire-hatchery (Atla
// Palani, Nest Tender) — new deck.json + index entry.
// v125 -> v126 (DEC-551 2026-08-24): board removed four decks — pyre-and-panic,
// aziza-mage-tower-captain, calculated-infinity, superfriends-esika. Bump busts
// the cached catalog and the orphaned deck envelopes.
// v127 -> v128 (DEC-686 2026-09-07): new brewing deck anvil-chorus (Fíli the
// Pathfinder) — new deck.json + index entry.
// v128 -> v129 (DEC-687 2026-09-07): freed-card placements — +Force of Will
// (gandalf-party-guest), +Chrome Mox/+Dark Ritual (gathering-shadow),
// +Lotus Petal (hoard-and-bleed).
// v129 -> v130 (DEC-929 2026-09-28): +Turbulent Crater/-Mountain (hoard-and-bleed),
// +Simulacrum Shaper/-Carrion Feeder (eternal-harvest).
// v130 -> v131 (DEC-929 2026-09-28): +Draconic Visitor/-Wedding Announcement
// (stampede-acres), +Kindred Judgment/-Telekinetic Sliver (slivers).
// v133 -> v134 (DEC-933 2026-09-29): stampede-acres prose corrections (Halo
// Fountain untaps tapped creatures; Warleader's Call named on the Scurry Oak
// line) + DEC-931 source entry.
// v135 -> v136 (DEC-933 2026-09-30): stampede-acres +Peregrin Took/-Felidar Retreat
// (board verdict card 031e35bb).
// v136 -> v137 (DEC-935 2026-09-30): broodfire-hatchery combat remake, 11 swaps
// (board verdict card 5e9a7eeb); wincon_style combo -> combat; guide rewritten.
// v137 -> v138 (DEC-935 2026-09-30): broodfire-hatchery +Raphael/-Eladamri's Call,
// +Rising of the Day/-Clever Concealment (board verdict card ad106107).
// v138 -> v139 (DEC-937 2026-09-30): goldfish mana double-spend fixed — the turn
// pool is now spent once per turn, so every deck's simulation.json speed curves
// (lethalProxy/comboLethal) and metrics.json win_turn shift. Force-invalidate so
// returning users stop reading the pre-fix curves in Compare/Vitals.
// v139 -> v140 (DEC-938 2026-09-30): Atla hatch engine + team-haste rule added to
// the shared goldfish, so broodfire-hatchery's simulation.json speed curves and
// metrics.json win_turn move (lethalProxy T7 16.1 -> 32.9, typical win T9 -> T8).
// v140 -> v141 (DEC-938 review 2026-09-30): two hatch-engine ceilings removed —
// Rhythm of the Wild's riot no longer readies a commander already on the
// battlefield, and Skullclamp no longer eats Nesting Dragon's 0/2 Dragon Eggs.
// broodfire-hatchery's simulation.json moves slightly (T8/T10 damage proxy -0.1).
// v141 -> v142 (DEC-935 2026-09-30): broodfire-hatchery brewing gate reworded to the
// turn-7 True-B4 row after the DEC-937 bracket-band re-fit (board confirmation fd5c5bc4).
// v142 -> v143 (DEC-940 2026-10-01): card-metadata.json entries gained printed
// `power`/`toughness` (additive — the web app reads neither), and the goldfish
// combat modifiers move broodfire-hatchery's simulation.json speed curves.
// v143 -> v144 (DEC-942 2026-10-01): persisted envelope shape change — the four
// large per-deck artifacts are no longer written to localStorage.
// v148 -> v149 (DEC-945 2026-10-07): eternal-harvest +Avacyn, Angel of Horror / -Harvester of Souls.
// v153 -> v154 (DEC-1000 2026-10-12): anvil-chorus deck.json gained `candidate_pins`
// (DEC-992, 649c1b2); deck.json is persisted, so a pre-pin envelope would hide the Pinned strip.
// v154 -> v155 (DEC-1102 2026-10-14): the app takes deck cards' pictures and prices from
// card-metadata.json, whose entries gained `image`, `usd` and `eur` (DEC-1075, PR #24). A
// persisted copy from before PR #24 has none of the three.
// v155 -> v156 (DEC-1085 2026-10-15): eternal-agony's simulation.json regenerated. PR #24
// filled the `oracle_text` of Blightstep Pathway // Searstep Pathway (+1 black source),
// Unholy Annex // Ritual Chamber (+1 draw) and Spiked Corridor // Torture Pit
// (+1 interaction), so reliabilityMetrics, goldfish and deckHealthScore move.
// v156 -> v157 (DEC-1079 2026-10-15): card-metadata.json takes a missing price from
// another printing (PR #32), so 49 names gain a USD price and 1,070 USD prices move.
// A persisted copy from before PR #32 would show the old prices beside the new date.
// v157 -> v158 (DEC-1127 2026-10-15): slivers and stampede-acres winConditions and
// witherbloom-the-balancer synergies gained `title` (8 renamed from `name`, 2 new).
// deck.json is persisted, so an older copy keeps the empty titles until its TTL ends.
// v158 -> v159 (DEC-1215 2026-10-20): broodfire-hatchery +Galactus, Devourer of Worlds /
// -Zacama, Primal Calamity and +Summon: Bahamut / -Blightsteel Colossus; card-metadata.json
// prices refreshed; the fleet's spellbook-combos.json re-emitted on corpus 2026-10-20.
// v159 -> v160 (DEC-1226 2026-11-10): verdant-tide +Necklace of Girion / -Patchwork Banner and
// hoard-and-bleed +Dragon-Cursed Halls / -Fountainport; card-metadata.json prices refreshed.
// v160 -> v161 (DEC-1226 2026-11-10): verdant-tide and hoard-and-bleed sources notes
// corrected.
// v161 -> v162 (2026-11-10): titan-convergence combo records and prose fixes (one new
// winCondition, three new synergies); simulation.json and metrics.json regenerated.
// v162 -> v163 (2026-11-11): fleet candidate-pool refresh on the 2026-11-10T22:02 mirror; every deck's
// metrics.json regenerated (mirror date and candidates age only).
// v163 -> v164 (2026-11-11): titan-convergence owner-approved follow-up (Artifact Storm
// pieces, Echoes Storm tagged as a combo, prose fixes); simulation.json regenerated
// (metrics.json unchanged).
// v164 -> v165 (2026-11-11): titan-convergence text corrections, infinite-mana win conditions
// untagged, startPiece on the two Top lines; simulation.json regenerated (metrics.json
// unchanged).
// v165 -> v166 (2026-11-16): hoard-and-bleed, broodfire-hatchery and anvil-chorus marked built (status removed; index reordered); broodfire-hatchery strategyOverview drops its brewing sentence.
// v166 -> v167 (2026-11-17): broodfire-hatchery +Deflecting Swat/-Smothering Tithe and +Terror of the Peaks/-Ajani's Anguish; gathering-shadow +The Theorist, Jace Beleren/-Night's Whisper; pools, sims, metrics and Combo Lab files regenerated.
// v167 -> v168 (2026-11-17): broodfire-hatchery lastUpdatedSet in the index now matches its deck.json (Reality Fracture).
// v168 -> v169 (2026-11-17): goldfish no longer counts a minus loyalty ability's draw as a cast-time draw; simulation.json regenerated for gathering-shadow and tidal-legion (metrics unchanged; tidal-legion's file also picks up the 2026-10-14 mana-sim seeding).
// v169 -> v170 (2026-11-17): index lastUpdatedSet now matches the deck file for eternal-agony, eternal-harvest, verdant-tide, creeping-corruption and stampede-acres.
// v170 -> v171 (2026-11-18): goldfish cast-time draw no longer credits activated abilities, reminder text, triggers other than the card's own entering or casting, saga chapters after I, or modes under such a trigger; The Theorist, Jace Beleren draws three cards each later turn. simulation.json regenerated for armory-protocol, broodfire-hatchery, eternal-harvest, exponential-growth, gandalf-party-guest, gathering-shadow, grave-dividends, hidden-legion, hoard-and-bleed, stampede-acres, tidal-legion, titan-convergence, verdant-tide, witherbloom-the-balancer and zada-hedron-grinder (nine of them also pick up mana-sim drift since their last export); metrics.json win_turn moves for grave-dividends and stampede-acres; gathering-shadow's Jace source note corrected.
// v171 -> v172 (2026-11-18): simulation.json regenerated for anvil-chorus, creeping-corruption, shield-doctrine, slivers and the-white-forge, last exported before the 2026-10-14 mana-sim seeding; mana-sim fields and manaReliability move, and deckHealthScore.score moves 0.1 for anvil-chorus, creeping-corruption and slivers; goldfish unchanged (metrics.json unchanged).
// v172 -> v173 (2026-11-18): goldfish cast-time draw now credits the draw in an own entering or casting trigger's first sentence and "target player draws N cards"; the upkeep Ring tempt reads the hand before the draw step. simulation.json regenerated for eternal-agony, titan-convergence, broodfire-hatchery and gathering-shadow (metrics.json unchanged).
// v173 -> v174 (2026-11-18): goldfish casts X spells with real mana (X = the mana left at the spell's place in the cast order, held in hand below X = 1; creature combat, X draws and amass X read the X paid; an X spell is not a mana source: not ramp in the cast order, the mulligan or the ramp count), and an Army made by the start-of-turn opponent-cast amass attacks that turn. simulation.json regenerated for exponential-growth, gathering-shadow, tidal-legion, witherbloom-the-balancer, hidden-legion and stampede-acres, and for eternal-agony, verdant-tide and creeping-corruption (methodology text only); metrics.json win_turn moves for exponential-growth.
// v174 -> v175 (2026-11-18): goldfish credits stampede-acres' token makers (fixed, X, attack, natural-drop landfall and activated makers, the doublers and Peregrin Took's Food) on the DEC-404 token ledger: creature tokens attack from the turn after they are made, and Baylen draws a card per three tokens that did not attack; Baylen's tap-two-tokens mana ability no longer counts as a free mana source. simulation.json regenerated for stampede-acres; its metrics.json win_turn moves to 7/8/9.
// v175 -> v176 (2026-11-19, review rounds 1 to 5 2026-11-20): goldfish mana model (owner-approved): each permanent gives the mana its own text gives (one ability a turn, land entry rules and faces, fetch lands cracked for a land of the library, one-shot and conditional mana, imprint, lands given up as a land enters, one tapped state per permanent so a creature tapped by its own {T} does not attack, one exact payment path that keeps the turn's holds); availableMana is the mana the pilot could have spent that turn; card-metadata.json gains back_face on modal DFCs with a land back. simulation.json regenerated for all 21 decks; metrics.json win_turn moves for 14 of them.
// v176 -> v177 (2026-11-20): goldfish paid mulligan puts its card on the bottom of the library (it was the next draw) and bottoms interaction first, then the most expensive other spell, after every other spell the cards the goldfish takes from the hand (mulliganKeep: combo-line and assembly-line members; with a combo line every tutor and the reanimation cards, with only assembly lines the to_hand tutors; the deploy engine's Equipment; nothing in a deck with no gate or deploy engine), a land only from a seven of five or more lands (the land the land drop ranks lowest). simulation.json regenerated for all 21 decks (the goldfish section, comboAssembly and the health score's comboConsistency move, the-white-forge's health score 76.0 -> 76.1; mana-sim sections unchanged); metrics.json win_turn moves for armory-protocol (7/9/10 -> 7/8/9).
// v177 -> v178 (2026-11-21): owner-approved tutor and recursion tag audit: tutor_targets, tutor_mv_cap and tutor_extra_cost set from card text on 33 tutor entries in 14 decks, primary and secondary roles corrected on 11 cards and two commanders (no card entered or left a list). deck.json changes for 17 decks; simulation.json regenerated for anvil-chorus, armory-protocol, broodfire-hatchery, creeping-corruption, gandalf-party-guest, grave-dividends, hoard-and-bleed and shield-doctrine (at turn 8, comboLethal or best assembly falls in each but hoard-and-bleed, whose comboLethal rises 0.1, and grave-dividends' lethalProxy rises 3.8 -> 6.6); metrics.json moves for 10 decks (global_health: broodfire-hatchery 80 -> 79, creeping-corruption 92 -> 91, exponential-growth 76 -> 75, slivers 89 -> 88; win_turn: gandalf-party-guest best 7 -> 8); candidates.json regenerated on the 2026-11-17 Scryfall mirror and owned list for creeping-corruption, exponential-growth, gandalf-party-guest, hidden-legion, shield-doctrine and slivers (role_pool changes in all six; candidate rows change in all but hidden-legion).
// v178 -> v179 (2026-11-21): X pricing for a combo line (owner-approved 2026-11-19): winConditions[].minX prices a piece with {X} at the X of the cheapest direct cast with which the line's listed pieces work (Walking Ballista at X = 2 in the-white-forge's Heliod line, X = 1 in eternal-harvest's Mikaeus line), supplied from the hand or a to-hand tutor (a bargain tutor by its paid route), not by a recursion card, a to-graveyard tutor or a bargain free cast; goldfish fixes (a land a search or a fetch land puts onto the battlefield enters front face up and is chosen by the tapped state it enters with and the hand's reveal, a land a search puts into the hand by either face; a creature with a {T} land fetch stays home only when the end of the turn can pay the fetch). deck.json changes for the-white-forge and eternal-harvest; simulation.json numbers change for those two (comboLethal at turn 8: 39.2 -> 13.1 and 27.2 -> 17.1) and for slivers, whose Farseek now picks the land by the colours it adds since every choice enters tapped (lethalProxy at turn 8 44.7 -> 44.9, commander cast by turn 4 19.7 -> 19.9), and the goldfish methodology text (the Pathway sentence) for all 21 decks; metrics.json win_turn best moves for the-white-forge (5 -> 8) and eternal-harvest (7 -> 8), global_health unchanged, slivers' metrics unchanged.
// v179 -> v180 (2026-11-23): the goldfish and the 21 mana simulations draw a card on turn 1 (they model a four-player free-for-all Commander game, in which no player skips the draw step of their first turn, CR 103.8c), and the hypergeometric curves count the opening seven plus one card a turn from turn 1 (cards seen by turn T = 7 + T). simulation.json regenerated for all 21 decks (the mana-sim, goldfish, reliability and health sections move; the mulligan, opening-hand and deck-composition sections do not: the better of comboLethal and lethalProxy at turn 8 rises by a median of 9.1 points, simulation health by 1.2 to 3.7, grade B -> A for anvil-chorus, eternal-harvest, gathering-shadow and titan-convergence, the-white-forge's commander timing reads on curve; the goldfish methodology states the turn-1 draw); metrics.json recomputed for all 21 decks, so every file changes and now records the 2026-11-23 Scryfall mirror; win_turn moves only for anvil-chorus, broodfire-hatchery, eternal-harvest, exponential-growth, gandalf-party-guest, grave-dividends, hoard-and-bleed, shield-doctrine, slivers, titan-convergence, witherbloom-the-balancer and zada-hedron-grinder, global_health unchanged.
// v180 -> v181 (2026-11-23): the 21 mana simulations put a paid mulligan's card on the bottom of the library (it was put on top, so it was drawn again on turn 1), the position the goldfish has used since 92254668. Which card is bottomed is unchanged: each mana simulation keeps its own existing selector, which differs from the goldfish's (the goldfish keeps the cards its combo checks take from the hand until last, prefers interaction, and bottoms a land from a seven of five or more lands). simulation.json regenerated for all 21 decks: only mana-simulation sections move (commanderTiming, curveEfficiency, colorBalance, manaByTurn, specialMetrics, and the health score by at most 0.1 with no grade change); the largest percentage move is 0.5 points, a tie in zada-hedron-grinder's commander timing (cast by turn 4: 66.2 -> 66.7; by turn 5: 78.3 -> 78.8); goldfish sections, win turns and metrics.json unchanged.
// v181 -> v182 (2026-11-24): a hand kept after a paid mulligan in the 21 mana simulations always bottoms a card (London mulligan). 20 simulations kept seven from a hand of only lands and mana sources, and titan-convergence only when such a hand had no land. Each module still bottoms its own candidates first; when they run out, a hand of five or more lands bottoms the land its own land drop ranks lowest on an empty battlefield, then its mana sources, and any other hand bottoms a mana source (highest mana value first) before a land. simulation.json regenerated for all 21 decks (generatedAt; the fallback fires in at most 6 of 100,000 games a deck): broodfire-hatchery, hidden-legion, shield-doctrine, slivers and stampede-acres lose the 0.0% seven-land bucket of the opening-hand distribution (1 or 2 games each, now 0); goldfish, health scores, win turns and metrics.json unchanged.
// v182 -> v183 (2026-11-24): titan-convergence's mana simulation begins the game with a Gemstone Caverns from the kept hand on the battlefield (exiling a card from the hand) with probability 0.75, not 0.5: it models a four-player free-for-all Commander game, in which a player is not the starting player in three seats of four. simulation.json regenerated for titan-convergence only (the Caverns are in 7,299 of 100,000 kept hands; 1,860 more games now begin with them on the battlefield); these 25 values change, nothing else: median mana at turn 4 5 -> 6 and at turn 7 8 -> 9, p75 at turn 8 12 -> 11; commander castable by turns 3/4/5 9.2/35.2/63.7 -> 9.5/35.6/63.8; castable spell on turns 1/2/3 29.2/56.2/84.9 -> 29.6/56.6/85.0; curve-out rate 26.4 -> 26.8; cascade ready by turns 3 to 7 4.5/21.3/44.8/63.4/75.3 -> 4.6/21.6/45.0/63.5/75.2, its median turn 6 -> 6.0 in form only; mana adequacy light -> adequate; threat density by turns 4/7 45.2/79.9 -> 57.4/88.1, its median deployment turn 5 -> 4; commander dependency 11.8 -> 11.4 (self-sufficiency 65.9 -> 70.2); health score 75.5 -> 76.6 (threat deployment 60.4 -> 65.9, commander independence 88.2 -> 88.6), grade A unchanged. The large moves do not measure the change's size: the three mana figures that step sat within 0.11 points of their cut (the share of games at or below 5 mana on turn 4 50.108% -> 49.847%, at or below 8 on turn 7 50.017% -> 49.984%, at or below 11 on turn 8, its upper quartile, 74.990% -> 75.001%), closer than one standard error of such a share over 100,000 games (0.16 points at 50%, 0.14 at 75%); mana adequacy reads the turn-4 median and threat density the turn-4 and turn-7 medians (no figure is computed from the upper quartile; only the Scrying mana chart draws it); threat density's deployment turn, self-sufficiency, commander dependency, threat deployment, commander independence and the health score follow from threat density at turn 4. Goldfish, win turns and metrics.json unchanged.
// v183 -> v184 (2026-11-24): the combo checks' tutor and recursion tags (combo-check step 1, owner-approved 2026-11-24): 113 tutor and recursion entries in 15 decks reviewed against card text and 95 of them edited, tagged with what each may find or return (card type, subtype, colour, mana value) and where it puts the card (tutor_mode, recursion_mode, required on non-land recursion entries of a deck with a combo win condition), checked by one module (scripts/gate_tags_lib.py) that the deck validator and the exporter both run; combo lethal and assembly try every payable assignment; in combo lethal a card that puts a piece onto the battlefield never supplies a piece the line's minX lists or its start piece, and a card that returns a piece to the hand supplies it cast and paid; top-of-library, to-graveyard, later, land, self, on-death and no-credit cards supply nothing in either check; extra costs take their own objects (a land or a token is never sacrificed or bargained, a land creature card in hand can be discarded; a Theros god is a creature to sacrifice only once its devotion is met, counted as the mana model counts devotion for Nykthos, which now counts a hybrid or Phyrexian symbol once and changes no Nykthos deck); and a paid mulligan keeps only the substitutes the checks can use (no card entered or left a list, no role changed). deck.json changes for 15 decks (tags and a sources record), plus an "Updated" sentence on the minX records of the-white-forge and eternal-harvest; simulation.json regenerated for all 21 decks (the 6 decks with no combo check change only the two methodology texts): comboLethal at turn 8 falls in each of the 13 decks with a deck-file line (largest: the-white-forge 18.3 -> 3.6, shield-doctrine 19.9 -> 7.0, grave-dividends 9.3 -> 0.9, eternal-harvest 22.2 -> 13.5), best assembly falls in each of the 14 decks with a table line (largest: eternal-harvest 19.1 -> 6.6, eternal-agony 39.3 -> 29.7, the-white-forge 13.2 -> 3.7, gandalf-party-guest 11.3 -> 4.1); the better of comboLethal and lethalProxy at turn 8 moves by at most 1.0 point except shield-doctrine 19.9 -> 15.6; health scores fall by at most 0.4 (eternal-agony 70.5 -> 70.1), no grade change; metrics.json moves for 4 decks: win_turn best (eternal-harvest, gandalf-party-guest, shield-doctrine 7 -> 8, grave-dividends 10 -> none), with generated_at and candidates_age_days (0.3 -> 1.2) as they are recomputed; global_health unchanged.
// v184 -> v185 (2026-11-25): the goldfish holds a card back as interaction only when its primary_role is removal-spot, removal-board, counterspell or protection and it is an instant or sorcery (owner-approved 2026-11-23): guide category names and card text no longer hold a card back (the health score's interaction count still reads them and is unchanged), so creatures, enchantments, counter doublers and other proactive cards they held are cast, and protection spells are held; the deck validator and the export refuse a role outside the 15 roles and a missing primary_role on a card whose front face is not a land or is not known (every committed deck passes); a combo-line or assembly piece with {X} stays in the hand for the combo checks, never cast from the hand, played as a land, counted as a land by the mulligan, deployed or cast from a cascade (Walking Ballista, never cast before or after; a commander with {X} named in a combo line's pieces is still cast at X = 0, none in the fleet); within the cards a paid mulligan keeps for the combo checks the dearest goes first, a held card too; armory-protocol's deploy engine holds Mjölnir, Hammer of Thor for its free deploy at a bonus of 0 (the old text classifier held it, the rule would have hard-cast it where it never attaches); stampede-acres' token makers count Elspeth, Storm Slayer as a doubler. simulation.json regenerated for all 21 decks (the goldfish methodology changes in every one): the better of comboLethal and lethalProxy at turn 8 rises in all 21 (largest: the-white-forge 22.1 -> 39.0, anvil-chorus 50.8 -> 65.4, exponential-growth 47.5 -> 61.0, eternal-harvest 45.3 -> 55.4; smallest: witherbloom-the-balancer 27.2 -> 27.6, armory-protocol 59.8 -> 60.5); interactionAvailability and every health score's interactionDensity unchanged, health scores unchanged but eternal-agony 70.1 -> 70.2 (comboConsistency); metrics.json moves for 4 decks: win_turn (eternal-harvest 8/9/10 -> 7/8/9, exponential-growth 7/9/10 -> 7/8/9, slivers best 8 -> 7, the-white-forge 8/10/11 -> 8/9/10), with generated_at and candidates_age_days as they are recomputed; global_health unchanged.
// v185 -> v186 (2026-11-25): threat density and the mana label read the whole mana distribution of the mana simulation, not its whole-number median, which stepped by a whole mana when the games at or below a total crossed 50% (owner-approved 2026-11-25). Threat density at turn t is the sum over mana totals m of (the share of games with m mana on turn t) x (the chance that at least one threat of mana value m or less is among the 7 + t cards seen of 99), rounded once. The mana label is decided on the share of games with the target mana or more (the one-decimal average mana value on turn 4, that + 2 on turn 5, rounded up), rounded to one decimal: turn 5 first, over 51.0 strong, 49.0 to 51.0 near strong; then turn 4, over 51.0 adequate, 49.0 to 51.0 near adequate, below light; assessment.manaAdequacyShare (turn, manaTarget, share) holds the deciding share, and the MANA tile shows it under the label. The Performance header names both game counts (goldfish.numGames, metadata.numGames). simulation.json regenerated for all 21 decks; only threatDensity (byTurn; medianDeploymentTurn for broodfire-hatchery, creeping-corruption, slivers and the-white-forge one turn earlier, eternal-agony and grave-dividends one later), commanderDependency score and selfSufficiency (no label change), deckHealthScore score, threatDeployment and commanderIndependence, and assessment change: turn-4 threat density falls in 20 decks and rises in creeping-corruption (67.0 -> 69.3), threat deployment falls 0.3 to 6.9, health scores fall 0.1 to 1.4 (eternal-agony 70.2 -> 68.8) with no grade change, and only titan-convergence's label changes (adequate -> near adequate: 50.2% of games have 6 or more mana on turn 4). Goldfish, win turns and metrics.json unchanged.
// v186 -> v187 (2026-11-25): the goldfish's free deploy (armory-protocol's deploy engine) never puts a card reserved for the combo checks onto the battlefield: it left out only the line pieces kept in the hand, so in a deck with a combo or KEY_COMBOS line an artifact tutor or recursion card the checks read from the hand (Wishclaw Talisman) could be deployed and stop counting; no deck with a deploy engine holds one (armory-protocol, the only one, has no artifact tutor or recursion card). simulation.json regenerated for all 21 decks: only the goldfish methodology text changes (it says a reserved card is left in the hand); no figure moves, win turns and metrics.json unchanged.
// v187 -> v188 (2026-11-26): combo-line corrections (owner decision 27, approved 2026-11-25): 38 ticks on the combo lines the goldfish counts. deck.json winConditions change in 13 decks (anvil-chorus, armory-protocol, broodfire-hatchery, creeping-corruption, eternal-agony, eternal-harvest, gandalf-party-guest, hoard-and-bleed, shield-doctrine, stampede-acres, the-white-forge, titan-convergence, zada-hedron-grinder; eternal-harvest and zada-hedron-grinder gain one entry each) and KEY_COMBOS in 10 (creeping-corruption's entry deleted); new combo-line fields readyPieces, readyHaste, castFromHand, needsCreature, extraCost and list entries in pieces, one shared check (gate_tags_lib.win_conditions_errors, a closed list of keys). simulation.json regenerated for all 21 decks (the goldfish methodology changes in every one); figures move in those 15 (comboLethal at turn 8: eternal-agony 16.9 -> 8.4, gandalf-party-guest 17.4 -> 4.9, eternal-harvest 13.8 -> 11.4, zada-hedron-grinder 1.2 -> 3.1; anvil-chorus and armory-protocol leave the check); no bracket row moves; metrics.json changes in three decks: gandalf-party-guest's win_turn (8/–/– -> –/–/–), and eternal-harvest's and zada-hedron-grinder's winConditions line count (11 and 8, redundancy score unchanged); global_health unchanged.
// v188 -> v189 (2026-11-27): owner removed the five brewing decks (grave-dividends, slivers, armory-protocol, shield-doctrine, gandalf-party-guest) and marked gathering-shadow built (status removed from its deck.json and index entry); index now 16 decks, none brewing; gathering-shadow's One Ring highlight drops its gandalf-party-guest sourcing clause. simulation.json regenerated for the 16 decks (goldfish methodology no longer names the removed decks, and names a deploy engine only in a deck that has one).
// v189 -> v190 (2026-11-27): gathering-shadow's One Ring highlight reason drops its false claim that the tempt-discard engine resets burden-counter life loss and states the cost instead (1 life per burden counter at your upkeep). deck.json changes for gathering-shadow only; simulation.json and metrics.json unchanged.
// v190 -> v191 (2026-11-27): new brewing deck perpetual-bloom (Kwia Vigorbloom; deck.json, simulation.json, metrics.json and its index entry, now 17 decks); card-metadata.json gains the new deck's cards (1,560 -> 1,598 entries) and every price is refreshed (prices_as_of 2026-11-27); stampede-acres' simulation.json is re-exported.
// v191 -> v192 (2026-11-30): the mana simulations of three decks now cast ramp cards each deck runs and lists in its rock or ramp tables but never cast (owner-approved 2026-11-30): exponential-growth's Arcane Signet, Llanowar Elves and Kodama's Reach (one basic onto the battlefield tapped; the other is the turn's land drop if no land was played, else it goes to the hand), the-white-forge's White Auracite (its {W}{W} paid with white mana) and tidal-legion's Commander's Sphere and Patchwork Banner. Names in neither the module's rock or ramp tables nor the deck's decklist leave the cast orders (Fyndhorn Elves, Brass Infiniscope, Elementalist's Palette; Mind Stone, Pearl Medallion, Basalt Monolith; Everflowing Chalice, Worn Powerstone, Basalt Monolith); Pearl Medallion stays in the-white-forge's COST_REDUCERS table, which no code reads. In the-white-forge and tidal-legion the mana spent on one rock no longer pays for the next (the pool keeps what is left plus the new rock's mana instead of being recomputed), and the-white-forge's The Mind Stone pays its {1}{W} with a white mana. exponential-growth's turn-1/2 tapped-land figure (etbTapped) judges the land played as the land drop, not the last land a search put onto the battlefield, and the untapped Forest that Three Visits or Nature's Lore finds now pays for the next ramp card that turn. simulation.json re-exported for those three decks; mana by turn, colour balance, commander timing, curve efficiency, threat density, the mana label's share, commander dependency (exponential-growth selfSufficiency 93.8 -> 93.9; tidal-legion selfSufficiency 88.4 -> 88.7, score 21.2 -> 21.1) and deckHealthScore move (commander castable by turn 4: exponential-growth 71.2 -> 76.8, the-white-forge 21.5 -> 27.0, tidal-legion 93.9 -> 94.4; by turn 1: 0.4 -> 0.9, 0.0 -> 0.0, 0.6 -> 0.6; mean mana on turn 7: 6.1 -> 6.6, 5.7 -> 5.8, 6.0 -> 6.3; health 82.6 -> 83.2, 77.1 -> 77.5, 80.2 -> 80.4, grade A in all three before and after; exponential-growth's etbTapped turn 2 4.4 -> 4.5; no mana label changes). A few the-white-forge figures get worse because rocks are no longer cast with mana already spent, nor The Mind Stone without a white mana: turn-3 p75 mana 4.0 -> 3.0, the mana label's share 76.8 -> 76.7, curve efficiency (castable spell on turns 1-4 and 6, curve-out rate) and threat density on turns 1-2 fall by 0.1 to 0.2, and the share of games with no {W} rises by 0.1 to 0.2 on turns 2-9 (2.7 -> 2.9, 1.7 -> 1.9, 1.1 -> 1.2, 0.7 -> 0.8, 0.5 -> 0.6, 0.3 -> 0.4, 0.2 -> 0.3, 0.1 -> 0.2). Mulligan rates, goldfish, win turns, metrics.json and candidates.json unchanged.
// v192 -> v193 (2026-11-30): perpetual-bloom's four owner-approved swaps (Skullclamp -> The Gaffer, Welcoming Vampire -> Dawn of Hope, Voice of the Blessed -> Mikey & Leo, Chaos & Order, Mother of Runes -> Restoration Magic): deck.json (decklist; the Card Draw, growers, Protection and Tutors categories; five synergies; the Enlightened Tutor and Bloombrute highlights; strategy text; sources, the EDHREC closing diff redone on Kwia's page of 2026-11-30; a Soldier token from Dawn of Hope); simulation.json re-exported, its mana simulation now reading a hybrid symbol ({G/W}) as one mana of either colour (castable spell on turn 1 73.2 -> 70.5, on turn 2 95.9 -> 95.7, curve-out 72.8 -> 70.1; draw engines 11 -> 12, threats 38 -> 37; goldfish lethalProxy by turn 6 / 7 / 8 11.3 -> 11.9, 54.8 -> 54.0, 84.3 -> 83.6, comboLethal by turn 6 / 7 / 10 1.5 -> 1.4, 3.0 -> 3.1, 10.5 -> 10.4; the goldfish still reads Mikey & Leo's {G/W} as free, and its lethal readings at turns 6 to 8 include that; health 65.9, grade B, mana label strong and commander castable by turn 4 46.8 unchanged); metrics.json (card-draw 9.5 -> 10.5, role coverage 95 -> 96, cohesion 37 -> 35, global health 84, normalized 93 -> 92, gaps and win turns unchanged), candidates.json, synergy-candidates.json and tier-b-loops.json. card-metadata.json gains The Gaffer, Dawn of Hope and Restoration Magic (1,598 -> 1,601 entries) and every price is refreshed (prices_as_of 2026-11-30). The Commander Spellbook corpus moves from 2026-11-27 to 2026-11-30, so every deck's spellbook-combos.json and the shared matcher index are re-emitted: no included combo is gained or lost, and near-miss totals move in nine decks.
// v193 -> v194 (2026-11-30): the goldfish prices a two-colour hybrid symbol ({G/W}) as one mana that either of its colours pays and a Phyrexian symbol as paid with 2 life (owner decision 2026-11-30); a generic hybrid, colourless hybrid, hybrid Phyrexian or snow symbol stops the export. Every deck's simulation.json is re-exported (the goldfish methodology sentence changes in all 17). Readings move in the three decks with a hybrid card the goldfish casts, lethalProxy by turn 6 / 7 / 8 / 10: gathering-shadow (The Great Goblin) 13.5 -> 11.6, 47.6 -> 45.5, 81.9 -> 80.9, 97.8 -> 97.6, first threat by turn 1 7.3 -> 0.8; broodfire-hatchery (Raph & Mikey, Troublemakers) 16.6 -> 12.1, 42.9 -> 38.6, 69.5 -> 67.2, 92.4 -> 91.7; perpetual-bloom (Mikey & Leo, Chaos & Order) 11.9 -> 10.5, 54.0 -> 52.7, 83.6 -> 83.1, 98.3 -> 98.2. comboLethal and every health score are unchanged. The mana simulations of gathering-shadow, broodfire-hatchery, eternal-harvest and creeping-corruption read hybrid symbols the same way (castable spell on turn 1: gathering-shadow 34.7 -> 29.2, curve-out 34.7 -> 29.2; on turn 2: gathering-shadow 80.2 -> 77.9, eternal-harvest 84.0 -> 85.0). metrics.json: broodfire-hatchery's best win turn 6 -> 7; fifteen other decks' files change only in generated_at, scryfall_mirror_updated_at (2026-11-23 -> 2026-11-30) and the candidate pools' age; perpetual-bloom's is unchanged.
// v194 -> v195 (2026-11-30): perpetual-bloom's goldfish gets a life-gain engine (owner-approved 2026-11-30, LIFE_GAIN_ENGINE): gain events on our turn (a creature of ours entering beside the four Wardens, Prosperous Innkeeper, Guide of Souls or Haliya, Guided by Light, Haliya also for herself and our artifacts; each spell cast with Aetherflux Reservoir out, the commander included; The Great Henge's tap for a cast's mana; Forbidden Orchard's tap for a cast's mana, only through the Spirit it gives an opponent, with a Warden or Authority of the Consuls out; each lifelink attacker), Kwia's Lotus on the first gain each turn, +1/+1 counters from gains added to combat values, and Sunscorch Regent under the fleet's one-spell-per-opponent convention. simulation.json re-exported for that deck only: goldfish lethalProxy by turn 6 / 7 / 8 / 10 10.5 -> 23.5, 52.7 -> 64.2, 83.1 -> 87.4, 98.2 -> 98.7, comboLethal by turn 8 / 10 5.1 -> 13.5, 10.4 -> 20.5, mean available mana on turn 6 / 10 7.5 -> 12.4, 10.3 -> 29.8 (Lotuses not spent carry over), mean combat pressure on turn 6 / 10 12.2 -> 15.7, 19.1 -> 44.2, combo assembly best by turn 8 11.2 -> 11.6, health 65.9 -> 66.0 (grade B); its goldfish methodology gains the engine's paragraph with the abilities not credited. metrics.json: best win turn 7 -> 6 (typical 7, contested 8, global health 84 unchanged). No other deck changes.
// v195 -> v196 (2026-11-30): perpetual-bloom's owner-approved swap round 2 (Misty Rainforest and Wooded Foothills out, a fourth Forest and a sixth Plains in; still 34 lands, four of them fetchlands): deck.json (decklist; the Lands category's cards and counts; a swap round 2 source with the owner's question, the proposal simulator's figures, the mana-base audit and the EDHREC closing diff on Kwia's page fetched again at 22:01 UTC; older sources reworded or dated: the EDHREC below-40% source dates the cut lands' rates, the per-card source and the card-draw approval drop ownership and price wording, the Restoration Magic source drops its collection sentence, the review checklist's source figures are dated to the list of 2026-11-27 with the new ones added, and the EDHREC closing diff and near-miss triage name the list after the card-draw swaps instead of a final list). simulation.json re-exported for that deck only: commander castable by turn 3 / 4 / 5 / 6 13.2 -> 12.7, 46.8 -> 46.3, 70.8 -> 70.5, 85.1 -> 84.9; no green source on turn 1 / 2 10.6 -> 13.9, 4.6 -> 5.9, no white source 5.8 -> 7.0, 2.1 -> 2.6; mean mana on turn 4 5.6 -> 5.5; castable spell on turn 1 70.5 -> 69.6, curve-out 70.1 -> 69.2; tapped land drop on turns 1 / 2 1.0, 4.9 unchanged; goldfish lethalProxy by turn 6 / 7 / 8 23.5 -> 22.8, 64.2 -> 63.6, 87.4 -> 86.9, comboLethal by turn 8 / 10 13.5 -> 13.3, 20.5 -> 20.4; health 66.0 (grade B) and the mana label strong unchanged. metrics.json: manabase health 85 -> 80 (fetch lands 6 -> 4; white sources 28.7 -> 27.7, green 25.4 -> 24.4), global health 84 -> 82, normalized 92 -> 91; win turns 6 / 7 / 8 and gaps unchanged. candidates.json and synergy-candidates.json regenerated. The Commander Spellbook corpus moves from 2026-11-30 14:13 UTC to 2026-11-30 20:18 UTC, so all 17 decks' spellbook-combos.json and the shared matcher index are re-emitted on it: only their corpus version and generation time change (no deck gains or loses an included combo, and no near-miss total moves). No other deck file changes.
// v196 -> v197 (2026-11-30, 2026-12-01): deck.json records of the 16 decks other than perpetual-bloom (cleaned in v196), owner decisions (the repository is public): 54 ownership, purchase and price sentences in sources, highlight reasons and strategy text, 44 reworded and 10 deleted, in 15 decks (all but anvil-chorus); every hand-typed highlight price removed, 299 in 12 decks (anvil-chorus 10, broodfire-hatchery 27, eternal-agony 63, eternal-harvest 41, hidden-legion 11, hoard-and-bleed 13, the-white-forge 12, tidal-legion 1, titan-convergence 56, verdant-tide 29, witherbloom-the-balancer 13, zada-hedron-grinder 23; ten of them stated ownership), and the deck cost field, 2 (anvil-chorus, hoard-and-bleed). A card tile's price is now the card cache entry's price, else a dash; the Manifest rows have no price column, and validate_deck_json.py refuses a highlight price or a deck cost. No decklist, role or game-figure changes.
// v197 -> v198 (2026-12-01): new brewing deck chain-ignition (Chain Ignition, Vivi Ornitier; the 99 the owner approved on 2026-11-30); index now 18 decks, two brewing (perpetual-bloom, chain-ignition). card-metadata.json gains the new deck's 26 cards (1,601 -> 1,627 entries); the same run (prices_as_of 2026-11-30 15:07 -> 16:35 UTC) moves three existing entries' USD price (Badgermole Cub, Basking Broodscale, Fellwar Stone) and three image addresses (Badgermole Cub, Basking Broodscale, Vampiric Tutor); no oracle text, type line, mana cost, back face or layout of an existing entry changes. The goldfish gains a commander ping engine (COMMANDER_PING_ENGINE, chain-ignition only), whose simulation.json adds tableKill (average damage per opponent from pings and burn reaches 40; single-target damage counts one third) beside comboLethal and lethalProxy. The other 17 decks' simulation.json and metrics.json are unchanged (not re-exported).
// v198 -> v199 (2026-12-01): chain-ignition's owner-approved swap round 1 (Scalding Tarn out, a third basic Mountain in; Polluted Delta stays; still 29 lands and 4 spell // land cards, now three Mountains and five Islands): deck.json (decklist; the Mana Base category; a swap round 1 source with the paired measurement and the EDHREC closing diff). simulation.json re-exported for that deck only: mana simulation no blue source on turn 1 / 2 / 3 19.0 -> 21.9, 4.9 -> 5.8, 1.8 -> 2.2, castable spell on turn 1 60.8 -> 59.0, curve-out 60.1 -> 58.3, commander castable by turn 2 / 3 28.2 -> 28.1, 83.4 -> 83.3, Scalding Tarn's fetch handling removed; goldfish commander cast by turn 3 87.7 -> 87.6, comboLethal by turn 7 / 8 22.4 -> 22.2, 32.8 -> 32.7, lethalProxy by turn 8 62.0 -> 61.9, tableKill by turn 8 16.1 -> 15.9; health 67.5 (grade B) unchanged. metrics.json: blue sources 27.5 -> 26.5 (red 23.1 unchanged), fetch lands 2 -> 1, manabase health 75 -> 72, global health 86 -> 85 (normalized 90 unchanged); win turns 7 / 8 / 9 and gaps unchanged. candidates.json and synergy-candidates.json regenerated; spellbook-combos.json changes only its generation time. No other deck file changes.
// v199 -> v200 (2026-12-01): chain-ignition's simulation.json re-exported under the spell cost reduction and noncreature-draw rules (owner decisions 2026-12-01). Only the goldfish methodology text changes: the mana floors' clause now excepts the spell cost reductions, the X paragraph's floor says cost reducers are credited only as those reductions credit them, Artist's Talent's exclusion reason names its level-1 rummage, and a new paragraph states the spell cost reduction rule (no card in this deck is credited yet; Artist's Talent not modeled; combo lines priced at printed costs). No figure moves; metrics.json is unchanged. No other deck file changes.
// v200 -> v201 (2026-12-01): chain-ignition's owner-approved swap round 2 (Geist of Saint Thalia for Samut, Tyrant of Naktamun; Lightning Bolt for Imperial Recruiter; Longshot, Rebel Bowman for Guttersnipe; Spirit Water Revival for Step Through): deck.json (decklist, categories, a highlight, a synergy, the strategy and win-condition prose; a swap round 2 source with the measurements and the EDHREC closing diff). simulation.json re-exported with Geist and Longshot credited as spell cost reducers and Longshot as a pinger: commander cast by turn 3 87.6 -> 87.8, comboLethal by turn 7 / 8 22.2 -> 24.9, 32.7 -> 35.4, lethalProxy by turn 7 / 8 30.1 -> 35.9, 61.9 -> 66.8, tableKill by turn 8 / 10 15.9 -> 19.2, 27.3 -> 31.3; health 67.5 -> 67.0 (grade B; threat deployment down, interaction up); mana simulation: a spell castable on turn 1 59.0 -> 61.3, curve-out 58.3 -> 60.6, no other mana-simulation figure moves by a point; the methodology names the two credited reducers (the amount in brackets) and lists Spirit Water Revival's waterbend as not modeled. metrics.json: role coverage 98 -> 101, curve 86 -> 85, gameplan cohesion 24 -> 21, global health 85 (normalized 90) unchanged; win turns 7 / 8 / 9 and gaps unchanged. card-metadata.json gains Geist of Saint Thalia and Longshot, Rebel Bowman (1,627 -> 1,629 entries); the same run (prices_as_of 2026-11-30 16:35 -> 2026-12-01 18:49 UTC) refreshes the prices of the whole file (1,542 entries' USD or EUR price move); no oracle text, type line, mana cost, back face, layout or image of an existing entry changes. The combo KB adds Geist of Saint Thalia (feature index and tier-B index rebuilt), and synergy-config.json now carries the idf unrounded, the numbers the Python engine scores with (paste-mode parity). candidates.json, spellbook-combos.json (two near misses now name Geist or Longshot) and synergy-candidates.json regenerated; tier-b-loops.json unchanged. The knowledge-base entry for Geist of Saint Thalia reorders near-equal pairs in gathering-shadow's and verdant-tide's synergy-candidates.json (the 35th-36th and the 72nd-74th pairs; the same pairs, order only, and generatedAt); no other file of those decks changes.
// v201 -> v202 (2026-12-01): step 1 of the fleet spell cost reducer plan (owner decisions 1-8, 2026-12-01): SPELL_COST_REDUCERS credits reducers in six more decks (anvil-chorus, hidden-legion, the-white-forge, tidal-legion, titan-convergence, zada-hedron-grinder; coloured amounts, creature types, The Ur-Dragon from the command zone, Eye of Ugin as a land counted once, changelings and Maskwood Nexus), and a credited card the cast order would put after threats and draw spells is cast with the mana sources, before the commander (owner decision 2026-12-02: reducers are setup; chain-ignition's Geist of Saint Thalia too). simulation.json re-exported for those seven decks: the goldfish figures and methodology move, and the combo-assembly figures in chain-ignition, the-white-forge, titan-convergence and zada-hedron-grinder (by at most 0.2 points); mana simulations unchanged. Largest moves: hidden-legion lethalProxy by turn 7 / 8 11.4 -> 21.1, 43.1 -> 54.3, commander cast by turn 8 47.2 -> 54.7; titan-convergence lethalProxy by turn 8 28.4 -> 34.7, commander cast by turn 4 33.4 -> 38.4; anvil-chorus commander cast by turn 3 19.3 -> 23.8, lethalProxy by turn 8 65.4 -> 65.8; zada-hedron-grinder commander cast by turn 3 12.1 -> 16.9, lethalProxy by turn 8 61.2 -> 63.4; tidal-legion lethalProxy by turn 7 47.9 -> 48.9, commander cast by turn 3 76.5 -> 75.3; the-white-forge lethalProxy by turn 8 39.1 -> 40.2; chain-ignition commander cast by turn 3 87.8 -> 85.0 (Geist of Saint Thalia cast before Vivi). Health scores unchanged in all seven; one component moves: zada-hedron-grinder's comboConsistency 51.6 -> 51.7. metrics.json changes only for hidden-legion: win turns 8 / 9 / 9 -> 7 / 8 / 8, and its generation time and the candidate pool's age input (7.2 -> 0.5 days, no penalty either side); global health 93 unchanged. No other deck file changes.
// v202 -> v203 (2026-12-02): step 2 of the fleet spell cost reducer plan (owner decisions of 2026-12-01 and 2026-12-02): SPELL_COST_REDUCERS credits costs read off the board or the turn: Radagast of Rhosgobel's first creature spell each turn (verdant-tide), Zimone, Infinite Analyst's first spell with {X} each turn, her own counters only (exponential-growth), Metalwork Colossus and The Great Henge on themselves, each card read by the face it is on the battlefield as and a Theros god as a creature only at its devotion (titan-convergence; the Henge in broodfire-hatchery, exponential-growth, perpetual-bloom, stampede-acres and verdant-tide), and Darksteel Monolith's once-a-turn {0} cast of a colourless spell from the hand once nothing else in the hand can be paid that turn (titan-convergence; cast with the mana sources, before the commander). simulation.json re-exported for those six decks: the goldfish figures and methodology move, and the combo-assembly figures in broodfire-hatchery, perpetual-bloom and stampede-acres (by at most 0.1 points); mana simulations unchanged. Moves: titan-convergence lethalProxy by turn 7 / 8 9.0 -> 12.1, 34.7 -> 40.2, comboLethal by turn 7 / 8 0.5 -> 0.6, 0.9 -> 1.0, commander cast by turn 4 / 5 38.4 -> 37.8, 72.0 -> 71.0 (the Monolith before the commander); exponential-growth lethalProxy by turn 7 / 8 21.9 -> 24.6, 61.0 -> 63.6; verdant-tide 38.0 -> 38.5, 79.0 -> 79.3; perpetual-bloom comboLethal by turn 7 / 8 9.0 -> 9.3, 13.3 -> 13.5, lethalProxy by turn 8 86.9 -> 86.7, commander cast by turn 4 / 5 41.5 -> 40.7, 69.2 -> 68.2; broodfire-hatchery lethalProxy by turn 7 / 8 38.6 -> 38.2, 67.2 -> 66.8; stampede-acres 29.3 -> 28.7, 67.5 -> 67.2 (the Henge, a mana source, cast on an earlier turn). Health scores unchanged by the goldfish change in all six; one component moves: perpetual-bloom's comboConsistency 53.3 -> 53.2. Owner decision 3 (2026-12-02), a separate correction: titan-convergence's mana simulation no longer reads Darksteel Monolith as a mana rock (the card costs {8} and makes no mana; it is now a mana value 8 spell there): health 75.6 -> 75.0 (mana reliability 88.8 -> 87.5, threat deployment 61.7 -> 60.5), commander castable by turn 3 / 4 / 5 / 6 9.5 -> 9.0, 35.6 -> 33.5, 63.8 -> 61.2, 78.5 -> 76.7, mean mana by turn 4 / 6 / 8 5.8 -> 5.6, 7.9 -> 7.7, 9.8 -> 9.5, cascade readiness by turn 5 45.0 -> 41.2, mana adequacy near adequate -> light, rocks 11 -> 10; the goldfish figures do not move. tidal-legion's simulation.json changes in the methodology text only (its Not modeled list joined as the Credited list). metrics.json unchanged (win turns too). No other deck file changes.
// v203 -> v204 (2026-12-02): step 3 of the fleet spell cost reducer plan (owner decisions 3, 6 and 7 of 2026-12-01): SPELL_COST_REDUCERS credits affinity (Witherbloom, the Balancer on herself and, while she is on the battlefield, on instants and sorceries; Sapling Nursery; Thrumming Hivepool), improvise (Inspiring Statuary, cast with the mana sources) and convoke (Bennie Bracks, Zoologist in anvil-chorus and stampede-acres; Harmonized Crescendo and Transcendent Message, with the blue Merfolk Namor made that turn; March of the Multitudes; Selfless Safewright). Convoke and improvise tap only permanents the attack test leaves out when the spell is paid, as a cost allocation that is never pool mana (not in the available-mana figure); every deck now has an entry (tidal-legion's lists Spirit Water Revival's waterbend, not read). simulation.json re-exported for all 18 decks. Largest moves: witherbloom-the-balancer commander cast by turn 4 / 5 / 6 / 8 1.3 -> 15.4, 6.2 -> 40.0, 17.0 -> 64.2, 49.6 -> 90.3, lethalProxy by turn 7 / 8 7.6 -> 27.7, 28.4 -> 56.1 (she is cast earlier: mean turn 7.66 -> 5.68 in the games she is cast in both), combo assembly best by turn 5 / 6 6.0 -> 5.8, 7.5 -> 7.4, mean available mana on turn 5 5.5 -> 5.4; the-white-forge commander cast by turn 4 / 5 23.4 -> 27.2, 72.9 -> 74.2, lethalProxy by turn 7 9.4 -> 9.1 (the Statuary cast with the mana sources), first threat by turn 3 64.6 -> 60.8; tidal-legion lethalProxy by turn 7 / 8 48.9 -> 49.3, 86.3 -> 86.4; stampede-acres 28.7 -> 28.8, 67.2 -> 67.3; anvil-chorus by turn 7 24.2 -> 24.3; verdant-tide by turn 8 79.3 -> 79.4, mean available mana on turn 6 / 8 / 9 9.3 -> 9.4, 12.0 -> 12.1, 13.2 -> 13.3 (Nykthos's devotion from a Sapling Nursery cast earlier); hidden-legion meaningfulBoard by turn 5 / 7 63.3 -> 63.4, 88.3 -> 88.4. The goldfish methodology changes in those seven; in all 18 the mana paragraph says Halo Fountain's cost finds a creature tapped for convoke too; in wording only, broodfire-hatchery, chain-ignition, creeping-corruption, eternal-agony, eternal-harvest, exponential-growth, gathering-shadow, hoard-and-bleed and perpetual-bloom (The Great Henge's `*` power reads as 0; the floors sentence; a sentence for each deck with no credited card); titan-convergence and zada-hedron-grinder change in that mana sentence only. Health scores unchanged in all. metrics.json: witherbloom-the-balancer win turns 8 / 9 / 9 -> 7 / 8 / 8, global health 94 unchanged, and its generation time and the candidate pool's age input (7.2 -> 1.2 days, no penalty either side). No other deck file changes.
// v204 -> v205 (2026-12-02): The Great Henge's entering trigger (the Henge plan, owner decisions 1-5 of 2026-12-02): while the Henge is on the battlefield, each creature card that enters (a cast, the commander, a hatch) draws a card while one is left and adds 1 to that creature's combat value, its +1/+1 counter; Elesh Norn, Mother of Machines doubles it. simulation.json re-exported for its five decks (the 13 others do not change). Moves: verdant-tide lethalProxy by turn 7 / 8 38.5 -> 39.6, 79.4 -> 80.2; perpetual-bloom lethalProxy by turn 7 / 8 63.6 -> 64.3, 86.7 -> 87.1, comboLethal by turn 7 / 8 / 10 9.3 -> 9.9, 13.5 -> 14.6, 20.6 -> 22.2; stampede-acres lethalProxy by turn 7 / 8 28.8 -> 29.4, 67.3 -> 68.0, comboLethal by turn 8 7.3 -> 7.6; broodfire-hatchery 38.2 -> 38.5, 66.8 -> 66.9, comboLethal by turn 10 2.8 -> 3.7; exponential-growth 24.6 -> 24.7, 63.6 -> 63.8; combo assembly best by turn 10: broodfire-hatchery 8.0 -> 9.6, perpetual-bloom 15.5 -> 16.4, stampede-acres 4.8 -> 5.2; mean available mana up by at most 0.7 (verdant-tide on turn 10, 14.4 -> 15.1: the permanents cast from the cards drawn). One kind of figure falls: broodfire-hatchery's mean combat pressure and cumulative damage by turn 7 to 10 (combat by turn 8 / 10 275.3 -> 264.7, 1095.0 -> 1042.9; medians 26 -> 26, 68 -> 72): the draw alone lowers them and the counter alone raises them; the cards drawn leave the library its hatches dig (games where a hatch finds no creature card by turn 10 14.0% -> 15.6%). The goldfish methodology gains the trigger's paragraph (in broodfire-hatchery, the hatch ordering as a limit that reads low; the hand-size clause, which reads high; the floors as kinds of cards with a few of the deck's cards as examples), and the Henge's own sentence says its counter and card are credited. Health scores unchanged; one component moves: perpetual-bloom's comboConsistency 53.2 -> 53.3. metrics.json unchanged (win turns too). No other deck file changes.
// v205 -> v206 (2026-12-08): Perpetual Bloom swap round 3 (owner-approved): Enlightened Confidant for Enduring Innocence and Liliana the Faultless for Guide of Souls. deck.json (decklist, the Card Draw, Life Gain and Tutors categories, four synergies, the Emiel win condition's pieces and description, the strategy text, tokens, the sources); card-metadata.json gains both cards (1,629 -> 1,631 entries) and every price is refreshed (prices_as_of 2026-12-08). The life-gain engine credits the Confidant's lifelink in Innocence's place, lists its end-step surveil as not credited, and credits Liliana's gain under a new key, ownCreatureOrPlaneswalkerEnters (another creature or planeswalker of ours entering; owner-approved 2026-12-08); Guide of Souls' uncredited energy entry is gone. simulation.json re-exported for that deck only: lethalProxy by turn 6 / 7 / 8 23.2 -> 23.3, 64.3 -> 64.2, 87.1 -> 86.9, comboLethal by turn 7 9.9 -> 10.0, by turn 9 / 10 18.6 -> 18.7, 22.2 -> 22.3, combo assembly best by turn 6 7.6 -> 7.7; firstThreat by turn 3 87.9 -> 87.1, meaningfulBoard by turn 3 / 4 50.3 -> 49.4, 86.2 -> 85.4 (its median turn 3 -> 4) and threat count 37 -> 36, because the goldfish counts a creature of the Card Draw category as a threat only at mana value 3 or more (the Confidant costs 2, Innocence cost 3); castableByTurn 2 95.3 -> 95.7, coloured-source adequacy 93.4 -> 93.6; the goldfish method text names the new cards; health score 66.0 unchanged (threatDeployment 99.5 -> 99.4, comboConsistency 53.3 -> 53.4). metrics.json: interaction density 93 -> 96 and global health 82 -> 83 (protection 5.5 -> 6.0: Liliana's hexproof ability); the other scores, the gap and the win turns unchanged; average mana value 2.36 -> 2.35. The combo KB gains both cards' entries (deterministic merge); this deck's candidates, Spellbook, Tier C and Tier B files are rebuilt (10 included combos before and after: the Guide of Souls loop out, the Liliana loop in), and hidden-legion's Tier C file is re-emitted (one pair moves from rank 9 to 11). No other deck's files change.
// v206 -> v207 (2026-12-09): Perpetual Bloom re-assessment swaps (owner-approved): Titanbones, Towering Heart for Leyline of Hope and Storm Herd for Nature's Lore. deck.json (decklist, the Mana, Growers & Early Threats and Finishers categories, a synergy retitled "Life thresholds and Storm Herd", two win-condition texts, the strategy text, the highlights (Leyline of Hope's removed), tokens: the Pegasus joins); card-metadata.json gains both cards (1,631 -> 1,633 entries) and every price is refreshed (prices_as_of 2026-12-09). The life-gain engine credits Titanbones' two counters a gain under a new key, selfTwoCounters (as selfCounters, two counters a gain event, doubled by Dr. Beverly Crusher), and lists as not credited its gain when discarded (the goldfish never discards a card) and Storm Herd's Pegasus tokens (the goldfish tracks no life total; it is cast for no effect); Leyline of Hope's entry is gone. The mana simulation drops Nature's Lore's entry. simulation.json re-exported for that deck only: commanderTiming by turn 3 / 4 / 5 / 6 12.7 -> 11.6, 46.3 -> 43.6, 70.5 -> 67.7, 84.9 -> 83.1; goldfish commanderCast by turn 4 40.7 -> 38.3; firstThreat by turn 3 / 4 87.1 -> 87.3, 96.7 -> 96.5 (median turn 2 unchanged); meaningfulBoard by turn 3 / 4 49.4 -> 50.0, 85.4 -> 84.6 (its median turn 4 -> 3); lethalProxy by turn 6 / 7 / 8 23.3 -> 25.6, 64.2 -> 66.0, 86.9 -> 87.8; comboLethal by turn 7 10.0 -> 9.5; threat count 36 -> 37; castableByTurn 1 / 2 69.7 -> 69.6, 95.7 -> 95.3; coloured-source adequacy 93.6 -> 93.9; health score 66.0 -> 65.8 (manaReliability 76.2 -> 75.7, comboConsistency 53.4 -> 53.3). metrics.json: curve 79 -> 82, gameplan cohesion 35 -> 37, global health 83 -> 84 (normalized 91 -> 92); manabase 80, role coverage 96, interaction density 96 and resilience 92 unchanged; the gap (sweepers 0.5 of 3) and the win turns (6 / 7 / 8) unchanged; average mana value 2.35 -> 2.47. The combo KB gains Titanbones' entry (deterministic merge; feature index, synergy config and Tier B index rebuilt); this deck's candidates, Spellbook, Tier C and Tier B files are rebuilt (the same 10 included combos; near-misses 278 -> 295, of which the 120 kept gain 11 Storm Herd lines); no other deck's files change.
// v207 -> v208 (2026-12-09): Chain Ignition swap round 3 (owner-approved): Prismari Charm for Rapid Hybridization. deck.json (decklist, the Removal category, tokens: the Frog Lizard leaves, the sources); card-metadata.json gains the Charm (1,633 -> 1,634 entries; prices_as_of 2026-12-09, no price moved). The Charm is tagged spot removal, so the goldfish holds it back as it held Rapid Hybridization: simulation.json re-exported for that deck only, every goldfish figure, the combo assembly and the health score unchanged. What moves reads the card's cost and text: castableByTurn 1 / 2 / 3 / 4 61.3 -> 59.4, 91.8 -> 91.5, 98.3 -> 98.2, 99.2 -> 99.1 and curveOutRate 60.6 -> 58.7 (a one-mana card became a two-mana card); draw-engine count 17 -> 18 and its reliability by turn 1 / 10 79.2 -> 81.2, 97.1 -> 97.7; coloured-source adequacy 87.4 -> 87.5; commander self-sufficiency 78.9 -> 79.4; the method text names the Charm in Rapid Hybridization's place among the spells that trigger nothing. metrics.json: average mana value 2.40 -> 2.41; the six scores, the role scores (spot removal 7.5 of 8), global health 85, the gaps and the win turns (7 / 8 / 9) unchanged. This deck's candidates, Spellbook, Tier C and Tier B files are rebuilt (the same 7 included combos). The Commander Spellbook corpus advanced (2026-11-30 -> 2026-12-09, 123,281 -> 127,124 variants), so the matcher index and every deck's spellbook-combos.json are re-emitted on it: no deck's included combos change; prices and popularity inside the combos refresh, five decks' kept near-misses update their corpus text, the near-miss totals move in eleven decks (perpetual-bloom 295 -> 337, chain-ignition 174 -> 175), eternal-agony swaps one kept near-miss and hidden-legion loses one.
// v208 -> v209 (2026-12-09): new brewing deck scorched-orbit (Scorched Orbit, Hearthhull, the Worldseed); index now 19 decks, three brewing (perpetual-bloom, chain-ignition, scorched-orbit). card-metadata.json gains 46 entries, the deck's 45 cards not yet in it and the face name Walk-In Closet, as for the fleet's other Rooms (1,634 -> 1,680 entries); the 46 were priced at 14:18 UTC on 2026-12-09, the rest keep the prices of v208's 19:14 UTC run, and prices_as_of stays 2026-12-09 19:14 UTC (prices_from_other_printing 27 -> 29, the build run's count; v208's run did not change it); no existing entry changes. The combo KB gains Will Riker, First in the Field and Genesis Device (deterministic merge; feature index, synergy config and Tier B index rebuilt). The deck gets its own mana simulation module (scripts/mana_simulation_scorched_orbit.py) and its own goldfish engine (LAND_SACRIFICE_ENGINE: comboLethal is the land-sacrifice kill's readiness), and ships with simulation.json (comboLethal by turn 7 / 8 / 9 / 10 12.7, 22.0, 31.6, 41.6; lethalProxy by turn 8 / 10 6.9, 49.1; commander cast by turn 4 76.7) and metrics.json (global health 87, normalized 95; win turn best 8 from comboLethal, typical none; gaps card-draw, removal-spot, removal-board). Its candidates.json is generated against that metrics.json (deck_gaps card-draw, removal-spot, removal-board; 22 pool cards mitigate a gap; 202 candidates, two of them removal-board gap seats after the top 200; no ownership), and its synergy-candidates.json and tier-b-loops.json are built with the deck's EDHREC rates (crowdPriorApplied true). Its spellbook-combos.json is on the Commander Spellbook corpus of 2026-12-09 20:16 UTC (29 included combos; 573 near-misses, 120 kept). That corpus is newer than v208's (18:18 UTC), so the matcher index and every deck's spellbook-combos.json are re-emitted on it: the matcher index and the other 18 decks' files change in their recorded corpus and generation time only (the same 127,124 variants and 7,493 cards; no included combo, near-miss or count changes), so no deck's tier-b-loops.json is rebuilt. The other 18 decks' simulation.json change in the goldfish method text only (the shared mana sentences now describe landfall mana (Lotus Cobra), a land that sacrifices itself as it enters (Riveteers Overlook), lands that sacrifice or return lands as they enter (Scorched Ruins, Lotus Field, Simic Growth Chamber), a land never played (Glacial Chasm), land-ramp spells that sacrifice a land (Harrow) or put no more lands onto the battlefield than they give up (Scapeshift, Crop Rotation), Genesis Device's search and the Prismatic Omen floor) and in generatedAt (all but perpetual-bloom and chain-ignition, already 2026-12-09); every figure is identical. Their metrics.json and tier-b-loops.json are unchanged. Their synergy-candidates.json are unchanged: re-emitted on the new synergy config, each matches v208's in content, so all 18 are kept as v208 wrote them.
// v209 -> v210 (2026-12-10): Trigger-2 re-assessment of chain-ignition (owner decision: the 99 holds, no swap). deck.json only: four sentences corrected (the strategy text's trigger doublers, where Wizard's Staff must be equipped to Vivi and Veyran doubles only for instants and sorceries, and its list of the seven cards that take a lock Aura off Vivi; the Underworld Breach and Ojer Axonil highlights) and the re-assessment's record in the sources. No decklist, simulation, metrics, candidates or Combo Lab file changes.
// v210 -> v211 (2026-12-10): Scorched Orbit swap round 1 (owner-approved): Lwaxana Troi, Charming Guest for Deathrite Shaman and Bloodletter of Aclazotz for Wayward Swordtooth. deck.json (decklist, the Ramp and Land Drops and Engines and Payoffs categories, the Glacial Chasm lock synergy's cards and its Spellbook record (18 -> 15 variants), a new "Drain doublers" synergy, two highlights, tokens: City's Blessing leaves, the sources) and the label 4 -> 4- (owner decision of 2026-12-10: a kill line still ready by turn 7 in under half the games), also in index.json; card-metadata.json gains Lwaxana (1,680 -> 1,681 entries), and the fetch refreshed its existing entries. The land-sacrifice engine credits both new cards under its drain-multiplier rule (Bloodletter doubles each drain on our turn; Lwaxana, activated for {2}, makes it trigger an additional time), and Swordtooth's land drop and Deathrite's listed exile leave its table. simulation.json re-exported for that deck only: comboLethal by turn 5 / 6 / 7 / 8 / 9 / 10 0.4 -> 0.7, 4.3 -> 6.6, 12.7 -> 18.1, 22.0 -> 29.8, 31.6 -> 40.9, 41.6 -> 51.2 (median turn none -> 10); lethalProxy by turn 8 / 9 / 10 6.9 -> 6.8, 25.2 -> 24.6, 49.1 -> 48.3; commander cast by turn 4 76.7 -> 76.6; health score 67.6 -> 64.7, grade B -> C (interactionDensity 63.0 -> 53.5: the two cut cards were among the nine the interaction count read; commanderIndependence 65.5 -> 61.5); coloured-source adequacy 88.4 -> 84.6; the method text states the multiplier rule and its limits. metrics.json: curve 90 -> 91, global health 87 (normalized 95 -> 96), win turn best 8 -> 7, typical none -> 10, contested none -> 11; the gaps unchanged. The combo KB gains Lwaxana's entry (deterministic merge; feature index, synergy config and Tier B index rebuilt; the Tier B index also drops three bystander cards and gains one, Ardent Dustspeaker, Kolaghan Stormsinger and Noxious Revival out and Destroy the Evidence in, 14,014 -> 14,012 records, because v209's index was stale against the matcher index; no deck holds any of the four); this deck's candidates, Spellbook, Tier C and Tier B files are rebuilt (included combos 29 -> 26: three Glacial Chasm locks needed Swordtooth; near-miss total 573 -> 585, 120 kept). No other deck's simulation, metrics or Combo Lab file changes (on the new synergy config chain-ignition's Tier C file would swap the order of two tied triples; it is kept as v209 wrote it).
// v211 -> v212 (2026-12-10): Scorched Orbit swap round 2 (owner-approved): Fraying Omnipotence for Walk-In Closet // Forgotten Cellar. deck.json (decklist: the new card tagged removal-board, wincon secondary; the Land Recursion and Interaction and Protection categories; the Glacial Chasm lock synergy's cards and its Spellbook record (15 -> 11 variants); a new "Half and double" synergy and win condition; a highlight; the root Spellbook record (26 -> 23 included variants); the sources); card-metadata.json gains Fraying Omnipotence (1,681 -> 1,682 entries); no existing entry changes. The goldfish never casts the new card (held back as interaction by its role; owner decision 2026-12-10: no rule is built for it), and the land-sacrifice engine lists it as not credited; Walk-In Closet's two listed abilities leave its table. simulation.json re-exported for that deck only: comboLethal by turn 7 / 8 / 10 18.1 -> 18.2, 29.8 -> 29.9, 51.2 -> 51.3 (turns 5, 6 and 9 unchanged at 0.7, 6.6 and 40.9; median turn 10); lethalProxy by turn 9 / 10 24.6 -> 24.7, 48.3 -> 48.5; commander cast by turn 4 76.6, unchanged; health score 64.7 -> 64.8 (commanderIndependence 61.5 -> 63.0, manaReliability 69.7 -> 69.5); coloured-source adequacy 84.6 -> 84.0; the method text lists Fraying Omnipotence as not credited and drops Walk-In Closet and Forgotten Cellar. metrics.json: removal-board 1 -> 2 (score 33 -> 67), role coverage 86 -> 91, interaction density 82 -> 96, curve 91 -> 90, global health 87 -> 90 (normalized 96 -> 98); the win turns (7 / 10 / 11) and the gaps (card-draw, removal-spot, removal-board) unchanged. This deck's candidates, Spellbook, Tier C and Tier B files are rebuilt (included combos 26 -> 23: four Glacial Chasm locks needed Walk-In Closet, and Fraying Omnipotence + Bloodletter of Aclazotz, 4794-5342, joins; near-miss total 585 -> 578, 120 kept; the Tier C file changes in its date only); the matcher index changes in its generation time only. No other deck's simulation, metrics or Combo Lab file changes.
// v212 -> v213 (2026-12-14): Broodfire Hatchery swap round 9 (owner-approved): Scroll Rack for Settle the Wreckage. deck.json (decklist: the new card tagged utility; the Tutors category, renamed Tutors and Library Setup; the Interaction and Hoser Coverage category; a new "Scroll Rack + Atla = choose the next hatch" synergy; the highlights, Scroll Rack's in Settle the Wreckage's place; the strategy text; the sources); card-metadata.json gains Scroll Rack (1,682 -> 1,683 entries), and the fetch refreshed every price (prices_as_of 2026-12-14) and eleven image paths; no card text changes. The goldfish does not model Scroll Rack's ability: it casts the card for no effect and never cast Settle the Wreckage (held back as interaction). simulation.json re-exported for that deck only: comboLethal, lethalProxy, commander cast, first threat and meaningful board unchanged at every turn; the combat figures move by at most 1.0; castableByTurn 1 / 2 / 3 30.8 -> 31.1, 69.4 -> 72.4, 92.0 -> 93.0; interaction availability by turn 6 88.1 -> 85.9 (14 -> 13 cards counted); coloured-source adequacy 82.3 -> 82.6; health score 67.2 -> 66.4, grade B (interactionDensity 79.6 -> 77.0, commanderIndependence 22.8 -> 21.2); the method text's meaningful-board threshold 9 -> 8 with the average mana value (4.26 -> 4.23). metrics.json: removal-board 3 -> 2 (score 100 -> 67), role coverage 97 -> 93, curve 41 -> 42, global health 79 -> 78 (normalized 83 -> 82); manabase 79, interaction density 120, gameplan cohesion 40, resilience 70 and the win turns unchanged; gaps: removal-board joins recursion. This deck's candidates, Spellbook, Tier C and Tier B files are rebuilt (the same 5 included combos; near-miss total 675 -> 676, 120 kept; in the Tier C file the same 80 pairs and 35 triples are kept, three pairs and one triple move from strong to speculative, one of the 30 kept cycles is replaced and the pairs total moves 456 -> 461; the Tier B file is unchanged); the matcher index changes in its generation time only. No other deck's simulation, metrics or Combo Lab file changes.
// v213 -> v214 (2026-12-14): Perpetual Bloom swap round 5 (owner-approved): Radagast of Rhosgobel for Titanbones, Towering Heart. deck.json (decklist: the new card tagged utility, ramp secondary; the Mana and Growers & Early Threats categories; the strategy text; a win-condition text; three synergies, one retitled "Tigra's flash and Radagast's flash casts make an off-turn Lotus"; the Bench note; the sources). The goldfish credits Radagast's {2} off the first creature spell each turn (SPELL_COST_REDUCERS, as in verdant-tide), not his flash; the life-gain engine's selfTwoCounters key, added for Titanbones, is removed with its card. simulation.json re-exported for that deck only: goldfish commanderCast by turn 4 / 5 38.3 -> 39.6, 66.1 -> 67.7; lethalProxy by turn 5 / 6 / 7 / 8 1.8 -> 1.6, 25.6 -> 24.5, 66.0 -> 65.6, 87.8 -> 87.7; comboLethal by turn 7 9.5 -> 9.7; meaningfulBoard by turn 3 50.0 -> 49.9 (rounded figures on either side of the 50% line, which is all the file's median turn 3 -> 4 records); mean cumulative damage by turn 8 / 9 87.5 -> 84.7, 128.5 -> 123.5; the goldfish casts a payable mana creature before the commander, and one cast first takes that turn's discount, so the commanderCast gain can read low; the mana simulation's commanderTiming unchanged (it does not cast Radagast); coloured-source adequacy 93.9 -> 93.7; health score 65.8 unchanged. metrics.json: ramp 17.0 -> 17.5; the six scores, global health 84 (normalized 92), the gap and the win turns (6 / 7 / 8) unchanged; average mana value 2.47 unchanged. This deck's candidates and Tier C files are rebuilt, and its Spellbook file on the fleet's Spellbook export of 2026-12-09 (the 10 included combos and the 120 kept near-misses unchanged, near-miss total 337 -> 336; Tier C keeps 80 pairs, 40 triples and 30 cycles, Titanbones leaving every kept row; Tier B unchanged). No other deck's file changes.
// v214 -> v215 (2026-12-14): Scorched Orbit swap round 3 (owner-approved): Sabotender for Phyrexian Soulgorger. deck.json (decklist: the new card tagged payoff; the Station Bodies and Engines and Payoffs categories; the Woodland loop win condition, the "A kill without Hearthhull" and "One tap to eight counters" synergies and the strategy text; a highlight in, a highlight out; the sources); card-metadata.json gains Sabotender (1,683 -> 1,684 entries), and the fetch refreshed 384 USD prices and 5 image links of its existing entries. The land-sacrifice engine loses Soulgorger as a station body and lists Sabotender's landfall damage as not credited (owner decision: no rule built), so simulation.json moves little: a kill line ready by turn 7 / 10 18.2 / 51.2 (18.2 / 51.3 before), the combat proxy at turn 10 48.5 -> 51.5, deck health score 64.8 -> 64.3. metrics.json: curve 90 -> 89, cohesion 48 -> 50, global health 90 unchanged. candidates.json and synergy-candidates.json regenerated (not persisted); spellbook-combos.json and tier-b-loops.json unchanged (neither card is in a combo; the Spellbook corpus stays at its 2026-12-09 version for the whole fleet).
// v215 -> v216 (2026-12-15): Scorched Orbit swap round 4 (owner-approved): Kurkesh, Onakke Ancient for Mole Man, Moloid Master; Koth, the Geomancer for Orcish Lumberjack. deck.json (decklist: the two new cards; the Ramp and Land Drops, Land Recursion and Engines and Payoffs categories; the Woodland loop win condition, the Glacial Chasm, landfall-damage and a new "Kurkesh copies Hearthhull and Genesis Device" synergies; the strategy text; the sources; tokens[]: the Moloid leaves); card-metadata.json gains both cards (1,684 -> 1,686 entries), and the fetch refreshed 1,208 USD prices, 1,420 EUR prices and 1 image link of its existing entries. The exporter reads Koth's "If that land is a Mountain, add {R}" as landfall mana for each Mountain of ours that enters (owner-approved); its damage and Kurkesh's copies are listed as not credited. simulation.json re-exported for that deck only: a kill line ready by turn 6 / 7 / 8 / 9 / 10 6.5 / 18.2 / 30.0 / 41.0 / 51.2 -> 7.0 / 18.4 / 30.2 / 41.4 / 51.5; the combat proxy by turn 8 / 9 / 10 7.9 / 27.6 / 51.5 -> 8.8 / 30.3 / 54.7; goldfish commander cast by turn 4 76.6 -> 76.8 (turn 5 88.8 unchanged); the mana simulation's commanderTiming unchanged; deck health score 64.3 -> 64.1. metrics.json: curve 89 -> 90, cohesion 50 -> 52, global health 90 -> 91 (normalized 98); manabase 97, role coverage 91, interaction density 96, resilience 106 and the three gaps unchanged. This deck's candidates and Tier C files are rebuilt, and its Spellbook file on the fleet's Spellbook export of 2026-12-09 (23 -> 19 included variants: the four Glacial Chasm locks with Mole Man leave; 120 near-misses kept); Tier B changes in its counts only. No other deck's file changes.
// v216 -> v217 (2026-12-15): Chain Ignition swap round 4 (owner-approved): The Theorist, Jace Beleren for The One Ring; Opt for Preordain; Arcane Denial for Swan Song; Into the Flood Maw for Chain of Vapor. deck.json (decklist; the Engines, Payoffs and Draw, Cantrips and Card Flow, Counterspells and Removal categories; the strategy text; the highlight, the Theorist's in The One Ring's place; gameChangers 9 -> 8; tokens[]: the Bird leaves, the Illusion and the Fish arrive; the sources). PERMANENT_DRAW_ENGINE credits the Theorist's three draws a turn cycle, as in tidal-legion and gathering-shadow, in place of the Ring's. simulation.json re-exported for that deck only: goldfish comboLethal at turns 7 / 8 24.8 / 35.4 -> 25.6 / 36.3, lethalProxy 35.8 / 66.8 -> 35.6 / 66.8; metrics.json: global health stays 85 (resilience 90 -> 87, role coverage 101 -> 100, curve 85 -> 86). candidates.json, spellbook-combos.json (the same 7 complete combos; near misses 175 -> 151, The One Ring's leave) and synergy-candidates.json rebuilt.
// v217 -> v218 (2026-12-16): official Game Changers list update of 2026-12-14 (53 -> 59 cards: Demonic Consultation, Displacer Kitten, Entomb, Gemstone Caverns, Griselbrand, Mana Drain, Mox Amber, Mox Opal, Sylvan Primordial and Tainted Pact in; Biorhythm, Coalition Victory, Consecrated Sphinx and Panoptic Mirror out) in data/game-changers.json and gameChangers.ts. deck.json gameChangers recounts: titan-convergence 2 -> 3 (Gemstone Caverns), eternal-harvest 0 -> 1 (Entomb), gathering-shadow 7 -> 8 (Mana Drain), chain-ignition 8 -> 10 (Mana Drain, Mox Amber); titan-convergence's Game Changers category gains Gemstone Caverns and its highlight's isGameChanger turns true. No bracket, decklist, simulation or metrics change.
// v218 -> v219 (2026-12-16): Eternal Harvest swap round (owner-approved 2026-12-16): Griselbrand for Colossal Grave-Reaver. deck.json (decklist: Griselbrand tagged card-draw with payoff secondary; the Death Payoffs and Card Advantage categories; the strategy text; Avacyn's highlight; the highlight, Griselbrand's in the Reaver's place; the two Reaver synergies ("Mill-to-Battlefield Engine" and "Buried Alive Reanimate") leave and two are written ("Griselbrand Reanimation" and "Griselbrand + Greater Good"); one older synergy's cost corrected; gameChangers 1 -> 2; the sources). card-metadata.json gains Griselbrand (every price refreshed); the combo KB gains its entry (feature index and synergy config rebuilt). simulation.json re-exported for that deck only: goldfish comboLethal at turns 6 / 7 / 8 stays 3.3 / 6.8 / 11.4, lethalProxy 1.6 / 20.0 / 55.8 -> 1.6 / 20.0 / 55.7, deck health 75.0 A -> 74.9 B (mana reliability 77.3 -> 76.8, Griselbrand's four black pips); metrics.json: global health stays 87 (role coverage 90 -> 91, cohesion 50 -> 48). candidates.json, spellbook-combos.json (the same 13 complete combos; the Reaver's near miss leaves) and synergy-candidates.json rebuilt (the other 18 decks' synergy-candidates.json rebuilt after the combo-KB merge too, a new timestamp only); tier-b-loops.json unchanged.
// v219 -> v220 (2026-12-16): the official Commander brackets of 2026-12-14 adopted (owner-approved plan, step 2). deck.json in all 19 decks: bracket is one of "3", "4" and "5" (3: hidden-legion, verdant-tide; 4: anvil-chorus, creeping-corruption, the-white-forge, titan-convergence, witherbloom-the-balancer, zada-hedron-grinder; 5: the other eleven); landDenialRulings added to every deck (present: tidal-legion's Harbinger of the Seas, hoard-and-bleed's Mycosynth Lattice + Vandalblast, scorched-orbit's Strip Mine package; rulings of none in hoard-and-bleed, eternal-harvest and titan-convergence; [] elsewhere), each ruling with a dated sources record; eternal-harvest's near-miss ruling (Sheoldred, the Apocalypse + Griselbrand) recorded; the prose that stated an old label rewritten. data/index.json loses bracket. metrics.json: label 5 reads the Bracket 4 targets and the two cohesion bracket penalties are gone; global health moves in 9 decks (creeping-corruption 91 -> 85, witherbloom-the-balancer 94 -> 85, zada-hedron-grinder 84 -> 77, tidal-legion 93 -> 84; anvil-chorus, chain-ignition, perpetual-bloom, scorched-orbit and the-white-forge +1). candidates.json regenerated (the label recorded; gap seats added in creeping-corruption, tidal-legion and witherbloom-the-balancer). The site shows '?' for a stored label it does not read.
// v220 -> v221 (2026-12-17): Scorched Orbit swap round 5 (owner-approved 2026-12-17): Mole Man, Moloid Master for Worldly Tutor, and Mole Man added to the Strip Mine package of the land-denial ruling. deck.json (decklist; gameChangers 6 -> 5; landDenialRulings; the Tutors and Land Recursion categories; the strategy text; Sylvan Safekeeper's highlight and a new one for Mole Man; the Glacial Chasm lock synergy; the Moloid token; sources), simulation.json and metrics.json re-exported (a kill line ready by turn 7 / 10 18.4 / 51.5 -> 18.3 / 51.6, combat proxy at turn 10 54.7 -> 58.0, deck health score 64.1 -> 64.6, global health 92 unchanged); candidates.json, spellbook-combos.json (19 -> 23 included variants), synergy-candidates.json and tier-b-loops.json regenerated.
// v221 -> v222 (2026-12-17): record corrections in deck.json; no card, role or computed figure changed. eternal-harvest: prose corrected against card text in the strategy text, three win conditions, twelve synergies and four highlights (Meren of Clan Nel Toth's end-step return and experience counters, Spore Frog, Grave Pact, Gray Merchant's and Kokusho's clocks, Yawgmoth, Emeritus of Woe, Plaguecrafter), with five retitles: "Grave Pact Board Lock" -> "Grave Pact Edict Loop", "Fog Lock" -> "Recurring Fog", "Board Lock" -> "Bloodghast Edict Loop", "Recurring Edict Lock" -> "Recurring Edict", "XP Proliferate" -> "Sac Draw and Proliferate". Ten decks: 213 ai-inferred source names renamed: 211 to "Card-text analysis" (the label accepted on 2026-12-16), verdant-tide's retune label to "Card-text analysis (DEC-83 retune)" and witherbloom-the-balancer's to "DEC-226 analysis"; type, detail and url unchanged. hidden-legion: one dated source detail now opens "Deck build", the rest of the record unchanged.
// v222 -> v223 (2026-12-18): eternal-harvest prose corrected against card text; no card, role or computed figure changed. 83 sentence corrections in the strategy text, five win conditions, nineteen synergies and twenty-eight highlights (undying's one return, the Yawgmoth loops' life and library limits, Walking Ballista's missing counter at X=0, the death-drain totals, Living Death, Braids, Avacyn, Teval's Judgment, Darklight Phoenix and others), with one retitle: "Infinite Fodder" -> "Landfall Fodder".
// v223 -> v224 (2026-12-21): lastUpdatedSet redefined (owner decision 2026-12-21) as the newest main set released at the deck's last card-pool review, never a Commander companion set; set in deck.json and data/index.json for 14 decks (broodfire-hatchery, eternal-harvest and gathering-shadow -> Star Trek; eternal-agony, hoard-and-bleed, titan-convergence and verdant-tide -> Reality Fracture; exponential-growth and tidal-legion -> The Hobbit; creeping-corruption, hidden-legion, the-white-forge and witherbloom-the-balancer -> Marvel Super Heroes; zada-hedron-grinder -> Secrets of Strixhaven); no card, role or computed figure changed.
// v224 -> v225 (2026-12-21): the mana-table fix (owner-approved 2026-11-30). Every deck's mana simulation reads each land from its own entry (an unknown land stops the run) and the reading errors the approved inventory listed are fixed; simulation.json re-exported for all 19 decks (the mana simulation's figures move in 14 decks, all but anvil-chorus, broodfire-hatchery, perpetual-bloom, scorched-orbit and tidal-legion; titan-convergence's turn-4 share 45.9 -> 46.9, still light; creeping-corruption's tapped turn-1 land drop 5.0 -> 35.1). Module changes beyond the tables: verdant-tide plays an untapped green source before Three Tree City and Rogue's Passage. The colour-source adequacy counts a fetchland for the colours of the deck's lands it can find, and reads a transforming card with a land back (Growing Rites of Itlimoc, Ojer Axonil) as a spell: scores move in 12 of the 18 decks that publish one (all but anvil-chorus, eternal-agony, eternal-harvest, the-white-forge, tidal-legion and zada-hedron-grinder), scorched-orbit's deck health 64.6 C -> 65.2 B. No goldfish figure, no metrics.json and no deck.json changed.
// v225 -> v226 (2026-12-21): spendable mana, stage 2 (legal casts; owner-approved plan of 2026-11-30, Part 1). The mana simulations of stampede-acres, broodfire-hatchery, hidden-legion, verdant-tide and anvil-chorus pay the turn's mana cards from one pool (a land or rock that paid for one card no longer pays for the next; a rock's or a found untapped land's mana joins the pool as it enters), and tidal-legion's and zada-hedron-grinder's pay Sol Ring or their rocks, the commander and the payoffs from one pool, a payoff that was cast leaving the hand. simulation.json re-exported for all 19 decks; figures move in 6 (broodfire-hatchery, hidden-legion, stampede-acres, tidal-legion, verdant-tide, zada-hedron-grinder): commander castable by turn 2 broodfire-hatchery 5.3 -> 3.6, stampede-acres 29.7 -> 28.6, hidden-legion by turn 4 2.3 -> 1.6; zada-hedron-grinder's turn-1 castable spell 68.4 -> 59.6. The turn's mana record is still the board at the end of the turn. No label, grade, goldfish figure, mulligan, opening hand, metrics.json or deck.json changed.
// v226 -> v227 (2026-12-21): spendable mana, stage 3 (the reading; owner-approved plan of 2026-11-30, Part 1, decisions 2 and 3). Every mana simulation reads a turn at its points (after the land drop, after each card paid for and each land that enters later: the mana left plus what entered that turn makes then): the turn's total and each colour are their highest point, and a cost (the commander's, a spell in the hand) is payable only from one point's mana, so the lands that paid for a rock no longer count beside it; each module's notes list the floors it keeps (mana a later play of the same turn would add to sources still unspent is not counted). The mana-table guard compares the total and each colour of a cast probe's cast turn (read at its two points) and of the next turn. hidden-legion's Ur-Dragon is checked with Dragonlord's Servant's {1} and Morophon's {W}{U}{B}{R}{G} reductions when they are out at that point. Rakdos Signet and Simic Signet make mana on their cast turn only with a mana left for their {1}, and in hoard-and-bleed Spire of Industry's any-colour ability reads its artifact lands (Great Furnace, Vault of Whispers, Treasure Vault) and no longer a spent Lotus Petal. simulation.json re-exported for all 19 decks, figures move in all 19: health grade titan-convergence A -> B (75.2 -> 74.5) and scorched-orbit B -> C (65.2 -> 64.9); titan-convergence's mana label share 46.9 -> 36.4 (still light); commander castable by turn 2 exponential-growth 34.9 -> 13.4, chain-ignition 27.9 -> 8.1, tidal-legion 22.9 -> 7.2; hidden-legion's Ur-Dragon by turn 9 53.8 -> 60.2. No mana label, commander-timing label, goldfish figure, mulligan, opening hand, metrics.json or deck.json changed.
// v227 -> v228 (2026-12-21): spell // land and Pathway faces in the colour-source adequacy (owner-approved 2026-12-21). The adequacy reads a modal card with a land back by the faces it can be played as: a spell // land card by its land face, a Pathway by both faces; a land a search finds still counts by its front face only. simulation.json re-exported for all 19 decks; figures move in 11 (anvil-chorus, chain-ignition, creeping-corruption, eternal-agony, eternal-harvest, hoard-and-bleed, perpetual-bloom, tidal-legion, verdant-tide, witherbloom-the-balancer, zada-hedron-grinder), only in coloredSourceAdequacy and the deck health score's mana-reliability term that reads it: turn-3 sources rise by 1 to 3 per colour (largest anvil-chorus W 35 -> 38, chain-ignition R 24 -> 27), overall adequacy chain-ignition 87.9 -> 90.8 and eternal-harvest 86.3 -> 88.8, health scores up 0.1 to 0.3 in five decks; the adequacy's method text names the rule and says the count is of the deck's potential sources, in the 18 decks that publish one. No grade, label, mana-simulation figure, goldfish figure, mulligan, opening hand, metrics.json or deck.json changed.
// v228 -> v229 (2026-12-22): the health score's threat and interaction counts read role tags (owner decisions 2026-12-22). A decklist entry whose primary or secondary role is threat, wincon or payoff, or engine on a creature or planeswalker, is a threat; one with removal-spot, removal-board, counterspell or protection is interaction; a card on the battlefield as a land is neither. No score or simulation reads a category name any more: before, the names in guideContent.deckCategories were read first, card text second, for both counts and for the goldfish's threat flag in the eight decks that have the field, and card text alone elsewhere. The goldfish's threat flag now reads the card's type, mana value and text in every deck. simulation.json re-exported for all 19 decks: threatDensity, interactionAvailability and the health score's components move in all 19, and the commander-dependency score that reads both in 18 (not stampede-acres); the health score moves in 17 (fleet mean 72.3 -> 73.6; largest witherbloom-the-balancer 68.7 -> 75.8, titan-convergence 74.5 -> 69.4) and the grade in nine (up: creeping-corruption, hoard-and-bleed, scorched-orbit, verdant-tide, witherbloom-the-balancer; down: anvil-chorus, broodfire-hatchery, gathering-shadow, the-white-forge); the goldfish's figures move in eight (anvil-chorus, broodfire-hatchery, exponential-growth, gathering-shadow, perpetual-bloom, stampede-acres, the-white-forge, tidal-legion; combat proxy at turn 8 by -0.2 to +4.3, combo reading by at most 0.1 at turn 7). No win turn, mana-simulation figure, metrics.json, deck.json or bracket floor changed.
// v229 -> v230 (2026-12-22): the mana simulations play the mana cards they left out and read more lands as printed (owner-approved 2026-12-22). New: verdant-tide's Llanowar Tribe, Circle of Dreams Druid, Marwyn, Badgermole Cub, Cultivate and Skyshroud Claim; hidden-legion's Firdoch Core and Manaweft Sliver; witherbloom-the-balancer's Three Visits, Badgermole Cub, Bloom Tender and Enduring Vitality; Archaeomancer's Map and Solemn Simulacrum in the-white-forge and anvil-chorus, with Forsaken Monument in the first and Stoic Farmer in the second; exponential-growth's Kami of Whispered Hopes; chain-ignition's Mox Amber; titan-convergence's Ugin, Eye of the Storms; the land faces of hoard-and-bleed's Fell the Profane and Malakir Rebirth and zada-hedron-grinder's Valakut Awakening. Read as printed: seven lands of stampede-acres, broodfire-hatchery's two check lands and creeping-corruption's The Seedcore for Phyrexian creature spells. simulation.json re-exported for those 13 decks: mean mana at turn 7 rises in ten (largest verdant-tide 6.6 -> 8.1) and falls in none; the commander-on-curve share moves in eleven (largest up hidden-legion 60.2 -> 65.5, largest down stampede-acres 81.2 -> 75.3); the health score moves in 11, by -0.6 to +0.9 (fleet mean 73.6 -> 73.8), and one grade changes (hidden-legion B -> A); labels: verdant-tide's mana adequate -> strong, hidden-legion's commander timing on curve -> ahead of curve, zada-hedron-grinder's mulligans concerning -> acceptable; land counts hoard-and-bleed 38 -> 40, zada-hedron-grinder 33 -> 34. No goldfish figure, metrics.json, deck.json or other deck's file changed.
const STORAGE_PREFIX = 'gv1-deck-data-v230:';
/**
 * Every version this loader has ever used. A prefix bump alone only orphans the
 * old keys — it does not free their bytes — so returning users would carry the
 * whole fat v143 envelope (5.2M chars, the DEC-941 quota wall) *plus* the new
 * one. Sweep anything that is not the current version.
 */
const STORAGE_FAMILY = /^gv1-deck-data-v\d+:/;
// TTL relaxed from 24h to 1h (DEC-226): new decks land more frequently than
// once a day; the cache is still useful for fast navigation within a session
// without making returning users wait a full day to see new content.
const TTL_MS = 60 * 60 * 1000;

interface PersistedEnvelope<T> {
  fetchedAt: number;
  payload: T;
  /** card-metadata only: `prices_as_of` of the meta file fetched with the file (DEC-1153). */
  pricesAsOf?: string;
}

/** A price date counts only when Date.parse reads it, as in `cardCache.seed()` (DEC-1170). */
function isReadableDate(value: unknown): value is string {
  return typeof value === 'string' && Number.isFinite(Date.parse(value));
}

/** The four per-deck artifacts that are fetched but never persisted (DEC-942). */
type DeckArtifacts = Pick<
  RawDeckBundle,
  'candidates' | 'spellbookCombos' | 'synergyCandidates' | 'tierBLoops'
>;

/** What actually lands in localStorage: ~1.85M chars fleet-wide, not 13.5M. */
type PersistedDeckBundle = Omit<RawDeckBundle, keyof DeckArtifacts | 'cardMetadata'>;

interface LoaderDeps {
  fetchImpl?: typeof fetch;
  storage?: Storage | null;
  now?: () => number;
  /** The card cache that card-metadata.json seeds (DEC-1102). */
  cardCache?: Pick<CardCache, 'seed'>;
}

function defaultStorage(): Storage | null {
  if (typeof window !== 'undefined' && window.localStorage) return window.localStorage;
  return null;
}

export interface DeckLoader {
  loadIndex(): Promise<RawDeckIndex>;
  loadCardMetadata(): Promise<RawCardMetadata>;
  /**
   * The meta of the card-metadata.json that the loader holds: the date stored
   * with the file, or the meta file fetched with it. Null without a file or a meta.
   */
  loadCardMetadataMeta(): Promise<RawCardMetadataMeta | null>;
  loadDeck(id: string): Promise<RawDeckBundle | null>;
  loadAll(): Promise<RawDeckBundle[]>;
  /** Test-only: drop in-memory state. */
  _reset(): void;
}

export function createDeckLoader(deps: LoaderDeps = {}): DeckLoader {
  const fetchImpl = deps.fetchImpl ?? (typeof fetch !== 'undefined' ? fetch : undefined);
  const explicitStorage = deps.storage;
  const resolveStorage = (): Storage | null =>
    explicitStorage === undefined ? defaultStorage() : explicitStorage;
  const now = deps.now ?? (() => Date.now());
  const seedCards = (metadata: RawCardMetadata, pricesAsOf: string | undefined) =>
    deps.cardCache?.seed(metadata, pricesAsOf);

  const indexInflight = new Map<string, Promise<RawDeckIndex>>();
  const metadataInflight = new Map<string, Promise<RawCardMetadata>>();
  const deckInflight = new Map<string, Promise<RawDeckBundle | null>>();
  let memIndex: RawDeckIndex | null = null;
  let memCardMetadata: RawCardMetadata | null = null;
  let memCardMetadataMeta: RawCardMetadataMeta | null = null;
  const memDecks = new Map<string, RawDeckBundle>();

  /**
   * Drop envelopes written under an earlier STORAGE_PREFIX. Runs once per
   * loader, before the first write, so a bump actually reclaims its space.
   */
  function purgeStaleVersions(): void {
    const storage = resolveStorage();
    if (!storage) return;
    try {
      const doomed: string[] = [];
      for (let i = 0; i < storage.length; i += 1) {
        const key = storage.key(i);
        if (key && STORAGE_FAMILY.test(key) && !key.startsWith(STORAGE_PREFIX)) {
          doomed.push(key);
        }
      }
      doomed.forEach((k) => storage.removeItem(k));
    } catch {
      // Storage unavailable (private mode, disabled) — nothing to reclaim.
    }
  }
  let purged = false;

  function readEnvelope<T>(key: string): PersistedEnvelope<T> | null {
    const storage = resolveStorage();
    if (!storage) return null;
    try {
      const raw = storage.getItem(STORAGE_PREFIX + key);
      if (!raw) return null;
      const env = JSON.parse(raw) as PersistedEnvelope<T>;
      if (!env.fetchedAt || now() - env.fetchedAt > TTL_MS) {
        storage.removeItem(STORAGE_PREFIX + key);
        return null;
      }
      return env;
    } catch {
      return null;
    }
  }

  function readPersisted<T>(key: string): T | null {
    return readEnvelope<T>(key)?.payload ?? null;
  }

  function writePersisted<T>(key: string, payload: T, pricesAsOf?: string): void {
    const storage = resolveStorage();
    if (!storage) return;
    if (!purged) {
      purged = true;
      purgeStaleVersions();
    }
    try {
      // JSON.stringify drops `pricesAsOf` when it is undefined.
      const env: PersistedEnvelope<T> = { fetchedAt: now(), payload, pricesAsOf };
      storage.setItem(STORAGE_PREFIX + key, JSON.stringify(env));
    } catch {
      // Quota exceeded — skip persistence; in-memory cache still works.
    }
  }

  async function fetchJson<T>(url: string): Promise<T | null> {
    if (!fetchImpl) throw new Error('fetch unavailable');
    const r = await fetchImpl(url);
    if (r.status === 404) return null;
    if (!r.ok) throw new Error(`${url}: HTTP ${r.status}`);
    return (await r.json()) as T;
  }

  async function loadIndex(): Promise<RawDeckIndex> {
    if (memIndex) return memIndex;
    const cached = readPersisted<RawDeckIndex>('index');
    if (cached) {
      memIndex = cached;
      return cached;
    }
    const existing = indexInflight.get('index');
    if (existing) return existing;
    const promise = (async () => {
      const data = await fetchJson<RawDeckIndex>('/data/index.json');
      if (!data) throw new Error('index.json missing');
      memIndex = data;
      writePersisted('index', data);
      return data;
    })().finally(() => indexInflight.delete('index'));
    indexInflight.set('index', promise);
    return promise;
  }

  // Every deck bundle waits for this, and it seeds the card cache before it
  // resolves. A page takes its card names from a bundle, so no page can ask the
  // cache for a name of the file before the seed is in (DEC-1102). The seed
  // carries the date of the file's prices, so the cache can tell a price older
  // than 24 h (DEC-1131). The loader fetches the meta file only with the file,
  // and stores the file with that date in one envelope: a stored file keeps its
  // own date, also after a deploy that changes the meta file (DEC-1153).
  // A failed or empty file is neither kept nor persisted, and a file without a
  // readable date (no meta file, a failed one, or a `prices_as_of` that
  // Date.parse cannot read) is kept in memory but not persisted: the next load
  // asks again (DEC-1131 N6, DEC-1170).
  async function loadCardMetadata(): Promise<RawCardMetadata> {
    if (memCardMetadata) return memCardMetadata;
    const existing = metadataInflight.get('card-metadata');
    if (existing) return existing;
    const promise = (async () => {
      const stored = readEnvelope<RawCardMetadata>('card-metadata');
      // An envelope from before DEC-1153 has no date, an envelope whose date
      // Date.parse cannot read has none either, and an empty file that an
      // earlier version kept has no card: each counts as none.
      if (isReadableDate(stored?.pricesAsOf) && stored.payload && Object.keys(stored.payload).length > 0) {
        memCardMetadata = stored.payload;
        memCardMetadataMeta = { prices_as_of: stored.pricesAsOf };
        seedCards(stored.payload, stored.pricesAsOf);
        return stored.payload;
      }
      const [data, meta] = await Promise.all([
        fetchJson<RawCardMetadata>('/data/card-metadata.json'),
        fetchJson<RawCardMetadataMeta>('/data/card-metadata.meta.json').catch(() => null),
      ]);
      if (!data || Object.keys(data).length === 0) return {};
      memCardMetadata = data;
      memCardMetadataMeta = meta;
      seedCards(data, meta?.prices_as_of);
      if (isReadableDate(meta?.prices_as_of)) writePersisted('card-metadata', data, meta.prices_as_of);
      return data;
    })().finally(() => metadataInflight.delete('card-metadata'));
    metadataInflight.set('card-metadata', promise);
    return promise;
  }

  async function loadCardMetadataMeta(): Promise<RawCardMetadataMeta | null> {
    try {
      await loadCardMetadata();
    } catch {
      return null;
    }
    return memCardMetadataMeta;
  }

  /**
   * Strip everything that must not reach localStorage: card-metadata (shared,
   * persisted once under its own key) and the four large per-deck artifacts
   * (DEC-942 — they alone exceed the browser quota fleet-wide).
   */
  function persistable(bundle: RawDeckBundle): PersistedDeckBundle {
    const { id, index, deck, sim, metrics } = bundle;
    return { id, index, deck, sim, metrics };
  }

  async function fetchDeckArtifacts(id: string): Promise<DeckArtifacts> {
    const base = `/data/commanders/${id}`;
    const [candidates, spellbookCombos, synergyCandidates, tierBLoops] = await Promise.all([
      fetchJson<RawCandidates>(`${base}/candidates.json`),
      fetchJson<SpellbookDeckCombos>(`${base}/spellbook-combos.json`),
      fetchJson<DeckSynergyCandidates>(`${base}/synergy-candidates.json`),
      fetchJson<DeckTierBLoops>(`${base}/tier-b-loops.json`),
    ]);
    return {
      candidates: candidates ?? null,
      spellbookCombos: spellbookCombos ?? null,
      synergyCandidates: synergyCandidates ?? null,
      tierBLoops: tierBLoops ?? null,
    };
  }

  /** Re-attach the pieces a persisted envelope deliberately omits. */
  async function rehydrate(persisted: PersistedDeckBundle): Promise<RawDeckBundle> {
    const [cardMetadata, artifacts] = await Promise.all([
      loadCardMetadata(),
      fetchDeckArtifacts(persisted.id),
    ]);
    return { ...persisted, ...artifacts, cardMetadata };
  }

  async function fetchDeckBundle(entry: RawDeckIndexEntry): Promise<RawDeckBundle> {
    const id = entry.id;
    const base = `/data/commanders/${id}`;
    const [deck, sim, metrics, artifacts, cardMetadata] = await Promise.all([
      fetchJson<RawDeck>(`${base}/deck.json`),
      fetchJson<RawSimulation>(`${base}/simulation.json`),
      fetchJson<RawMetrics>(`${base}/metrics.json`),
      fetchDeckArtifacts(id),
      loadCardMetadata(),
    ]);
    if (!deck) throw new Error(`deck.json missing for ${id}`);
    return {
      id,
      index: entry,
      deck,
      sim: sim ?? null,
      metrics: metrics ?? null,
      ...artifacts,
      cardMetadata,
    };
  }

  async function loadDeck(id: string): Promise<RawDeckBundle | null> {
    const cachedMem = memDecks.get(id);
    if (cachedMem) return cachedMem;
    const existing = deckInflight.get(id);
    if (existing) return existing;

    const promise = (async (): Promise<RawDeckBundle | null> => {
      const persisted = readPersisted<PersistedDeckBundle>(`deck:${id}`);
      if (persisted?.deck) {
        const bundle = await rehydrate(persisted);
        memDecks.set(id, bundle);
        return bundle;
      }
      const index = await loadIndex();
      const entry = index.commanders.find((c) => c.id === id);
      if (!entry) return null;
      const bundle = await fetchDeckBundle(entry);
      memDecks.set(id, bundle);
      writePersisted(`deck:${id}`, persistable(bundle));
      return bundle;
    })().finally(() => deckInflight.delete(id));

    deckInflight.set(id, promise);
    return promise;
  }

  async function loadAll(): Promise<RawDeckBundle[]> {
    const index = await loadIndex();
    const bundles = await Promise.all(index.commanders.map((c) => loadDeck(c.id)));
    return bundles.filter((b): b is RawDeckBundle => !!b);
  }

  function _reset(): void {
    purged = false;
    memIndex = null;
    memCardMetadata = null;
    memCardMetadataMeta = null;
    memDecks.clear();
    indexInflight.clear();
    metadataInflight.clear();
    deckInflight.clear();
  }

  return { loadIndex, loadCardMetadata, loadCardMetadataMeta, loadDeck, loadAll, _reset };
}

export const deckLoader: DeckLoader = createDeckLoader({ cardCache });
