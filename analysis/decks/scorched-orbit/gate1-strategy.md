# Hearthhull, the Worldseed deck: gates 1 and 2 of 3 (strategy and target)

Record of the strategy proposal the user answered on 2026-12-08, with their decisions applied; "you" is the user. Card text was read from the Scryfall mirror of 2026-12-08; statements by deck builders and video creators are each attributed to their source. Matters of price and ownership are not recorded in this repo.

## The decisions (made 2026-12-08)

**Gate 1, strategy.** The question as it was put: approve strategy A, land-sacrifice recursion, with Hearthhull's drain as the main finish and a land loop that kills without it as the fallback? Recommended: yes. It is your brief, it kills the table in one turn, and it has a kill that does not need Hearthhull. Your answer: yes.

**Gate 2, target.** Approved the same day: tag `lands-matter`; win plan `combo`; label 4; the Glacial Chasm lock allowed; the name "Scorched Orbit" (yours: two-word names only), folder `scorched-orbit`.

**Your brief and the limits you set:**

- The brief: as powerful as possible, built on sacrificing lands and getting them back from the graveyard.
- Out: the original dual lands, Ancient Tomb, Gaea's Cradle, Chrome Mox, Mox Diamond, Mana Vault, Grim Monolith, Mox Opal, Lion's Eye Diamond, The One Ring and Phyrexian Dreadnought. Squandered Resources and City of Traitors may be considered. (The One Ring came back in on 2026-12-09; see `gate3-99.md`.)
- Symmetric mass land sacrifice is out. Strip Mine and Wasteland stay eligible.
- Land-based wins only. The Clock of Omens loop and The Gitrog Monster with Dakmor Salvage are judged per line at gate 3.
- The pool generator's `lands-matter` patterns were to be extended to match land sacrifice and land recursion (your answer to the "Discovery" weak point below); that change landed before gate 3.

## Commander

{1}{B}{R}{G} Legendary Artifact, Spacecraft. At 2+ counters: "{1}, {T}, Sacrifice a land: Draw two cards. You may play an additional land this turn." At 8+: a 6/7 with flying, vigilance, haste and "Whenever you sacrifice a land, each opponent loses 2 life."

- The drain fires once per land we sacrifice, on any turn: 20 sacrifices kill a 40-life table. Its own ability gives one per turn cycle.
- Station counters add up across turns, and a creature that arrived this turn can station ([Wizards' mechanics article](https://magic.wizards.com/en/news/feature/edge-of-eternities-mechanics)).

## Options

| | Shape | Wins by | Speed | Main risk |
|---|---|---|---|---|
| A | Land-sacrifice recursion | Free outlets and mass returns under Hearthhull at 8+; a land loop with a pinger as fallback | One-turn table kill. A perfect 12-card hand does it on turn 4 (hand-built); typical speed unmeasured | Hearthhull removed at 8+; graveyard and artifact hate |
| B | Landfall combat (upgraded precon) | The precon's Titania, Omnath, Rampaging Baloths and Moraug plus EDHREC staples Scute Swarm and Field of the Dead; Hearthhull draws and adds land drops | Unmeasured; The Command Zone calls the stock precon "pretty slow" early | Attacking through three opponents; board wipes |

Ruled out by your decisions: symmetric land sacrifice, and the cEDH build. That build uses Hearthhull only to draw: Voltaic Key, Manifold Key and Tezzeret, Cruel Captain untap it for repeat activations. It wins with Dualcaster Mage + Twinflame, Kiki-Jiki + Hazel's Brewmaster, or Underworld Breach into Tendrils of Agony, on fast mana (Ancient Tomb, Mox Diamond, Lion's Eye Diamond, Mana Vault) and tutors (Veil of Death video; EDHREC bracket 5 page).

**Why A:** sacrificing and returning lands is both the engine and the kill, and it kills all three opponents at once where B needs combat. A keeps the board cards that also station Hearthhull: Titania (5 power) and Lumra (power equal to lands).

## Kill lines (each judged at gate 3)

1. **Two waves** (EDHREC article; RUN CMDer video). Float mana, sacrifice every land to Zuran Orb, Sylvan Safekeeper or Squandered Resources, return them with Splendid Reclamation, Lumra or Aftermath Analyst's ability, sacrifice again. With L land cards in play and G in the graveyard: 2 × (2L + G) life each, lethal at 2L + G ≥ 20 (8 and 4). A pinger (below) lowers that to 7 and 2: 32 + 9 = 41.
2. **Scapeshift first** (Draftsim; in 59% of EDHREC bracket 4 lists). Sacrifice L, fetch L, sacrifice those to the outlet: 4L, lethal at 10 plain lands; 20 without an outlet.
3. **Shifting Woodland loop** ([Spellbook 2167-5720-5721](https://commanderspellbook.com/combo/2167-5720-5721/)): Woodland, Aftermath Analyst in the graveyard, Squandered Resources, eight other mana lands (three green), four card types in the graveyard. Unbounded: 16 life each per cycle at 8+.
4. **Clock of Omens loop** (Spellbook [1651-3875-4482-6756](https://commanderspellbook.com/combo/1651-3875-4482-6756/), [1651-2638-4482-6756](https://commanderspellbook.com/combo/1651-2638-4482-6756/)): Ancient Greenwarden, Clock, Tireless Provisioner or Tracker, a mana land that enters untapped. Needs 38 cards in the library.

**Without the drain,** line 3 still kills if one of these is out: Sabotender (Command Zone and RUN CMDer videos) or Tannuk, Memorial Ensign (63% of lists), each 2 power and 1 damage to each opponent per land of ours entering; Mayhem Devil (1 damage to one target per sacrifice by any of the four players); or Valakut Exploration (exiles a card per land of ours entering, then that much damage to each opponent at our end step). Outside the loop these, and Titania (a 5/3 per land of ours put into the graveyard from play), are pressure, not kills.

**Also for gate 3:** Gitrog + Dakmor Salvage (needs a payoff), Valakut + Dryad of the Ilysian Grove, Dark Depths + Thespian's Stage, animated lands (Kormus Bell, Living Lands), the untap pieces on their own (Manifold Key, Voltaic Key, Tezzeret, Cruel Captain), and City of Traitors ("When you play another land, sacrifice this land": one sacrifice per later land play).

## Weak points (for gate 3)

- **Losing Hearthhull.** Counters reset when it leaves, and creators expect removal at 8+. Safekeeper gives it shroud, which also stops our own Clock from targeting it.
- **Interrupted kill.** After the first wave, a countered return or an exiled graveyard leaves us with no lands.
- **Hate.** Rest in Peace effects stop lines 1 (second wave), 3, 4 and Titania; line 2 needs no graveyard. Null Rod effects stop station, the draw, Zuran Orb and Clock. Opposition Agent takes Scapeshift's lands. Darksteel Mutation effects blank Hearthhull at 8+ in place.
- **Discovery.** The pool generator's `lands-matter` patterns miss Zuran Orb, Squandered Resources, Splendid Reclamation and Aftermath Analyst; gate 3 triages outlets and returns from the sweep and EDHREC.

## Unresolved at the time

- Typical kill speed and assembly odds: unmeasured until there is a list and a goldfish for it.

## Sources

- EDHREC, Hearthhull, the Worldseed: bracket-4 view (1,598 decks), bracket-5 view and all-decks view, fetched 2026-12-08: https://edhrec.com/commanders/hearthhull-the-worldseed
- EDHREC, "Hearthhull Dethrones Korvold as Top Jund Commander" (2026-02-10): https://edhrec.com/articles/hearthhull-dethrones-korvold-as-top-jund-commander/
- Draftsim, Hearthhull deck guide: https://draftsim.com/hearthhull-edh-deck/
- The Command Zone, "World Shaper" Full Deck Reveal & Upgrade (ep. 685): https://www.youtube.com/watch?v=HxXLWC_JRdM
- RUN CMDer, Hearthhull, The Worldseed deck tech: https://www.youtube.com/watch?v=KmR3j88LN2E
- Veil of Death MTG, Hearthhull cEDH deck tech: https://www.youtube.com/watch?v=YJXXwVTzdwU
- Jurassic Magic, "Why Everyone Is Playing Hearthhull (And Why It's Terrifying)": https://www.youtube.com/watch?v=L2A0Cvmzcz0
- Commander Spellbook, the variants linked above.
- A Scryfall sweep of the Commander-legal cards within black, red and green (2026-12-08) for outlets, mass sacrifice and land recursion.
