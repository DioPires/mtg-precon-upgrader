# Chain Ignition (Vivi Ornitier): the 99, gate 3 of 3

Record of the list the user approved on 2026-11-30, built the same day as `data/commanders/chain-ignition/`. It is the proposal they answered, with their decisions applied; "you" is the user. 99 cards, ranked on power first. Card text was read from the Scryfall mirror of 2026-11-27.

## Decisions (user, 2026-11-30)

The proposal asked six questions, each with a recommendation; the second concerned a matter that is not recorded in this repo. The answer: yes to all, except the land swap, where Turbulent Springs takes Lindblum's slot instead of Flooded Strand.

1. **The list:** approved as below.
2. **(Not recorded here.)** Answered yes.
3. **Combo lines:** all five kept: Quicksilver Elemental + Vivi; Isochron Scepter + Dramatic Reversal; Hullbreaker Horror + two cheap artifacts; Niv-Mizzet, Parun + a Curiosity effect; Underworld Breach + Brain Freeze.
4. **Lands:** Lindblum, Industrial Regency out and Turbulent Springs in. Flooded Strand, which the proposal recommended for that slot, was not taken.
5. **Land count:** 33 land slots (29 lands and 4 spell // land cards); Flusterstorm stays.
6. **Seventh mana rock:** none.

7. **Win plan tag:** `mixed`, asked during the build ("yes").

Decided earlier the same day, in a doc comment ("yes, all five are out for now"): Mana Vault, Chrome Mox, Ancient Tomb, Lion's Eye Diamond and Volcanic Island stay out, for a non-merit reason.

### The evidence behind questions 4 to 6

The user asked whether Turbulent Springs was better than some of the lands in the list. It was put in place of eleven lands, one at a time, and a third fetch land was tried, all on the same 10,000 simulated games. The measure is Vivi cast by turn 3: 87.2% on the list as first proposed.

| Variant | Vivi cast by turn 3 |
|---|---|
| List as first proposed (with Lindblum) | 87.2% |
| Turbulent Springs for Lindblum (approved) | 87.6% |
| Turbulent Springs for Frostboil Snarl | 86.8% |
| Turbulent Springs for each of nine other lands | 85.5% to 86.1% |
| Flooded Strand for Lindblum | 88.9% |
| Turbulent Springs for Lindblum and Flooded Strand for Frostboil Snarl | 88.5% |

- The nine other lands: Stormcarved Coast, Reflecting Pool, Exotic Orchard, Cascade Bluffs, Fiery Islet, Riptide Laboratory, Cavern of Souls, a basic Island and a basic Mountain. The Springs enters tapped on the first land drops, and those decide a turn-3 Vivi.
- What the simulation leaves out: Lindblum's spell side (a three-mana instant that makes a 0/1 Wizard token pinging each opponent for 1 on your noncreature spells) is never cast, so Lindblum is undervalued. Fetch lands cost no life in it. It plays the Springs tapped unless it is the fourth land or later; at a real table it is also untapped on turn 3 for the player in the third or fourth seat, if the opponents make their land drops.
- A 30th land, measured on the first proposed list with the Springs added and Flusterstorm out: games still short of three lands at the end of turn 3 fall from 9.4% to 8.4% (95% margin 0.8), and Vivi out by turn 4 rises from 95.8% to 96.4%. The turn-8 proxies rise from 60.0% to 61.9% (combo) and from 15.4% to 16.7% (burn); part of that is only that Flusterstorm is a card the simulation never casts. Cutting Spark Double instead costs a mean 2.5 mana and about 1 point of the burn proxy at turn 8.
- A seventh rock, Fellwar Stone for Swan Song on the 30-land variant: mean mana on turn 4 goes from 5.2 to 5.4, Vivi out by turn 4 from 96.4% to 96.8%, and the burn proxy at turn 8 from 16.7% to 17.9%. Swan Song is one of the two one-mana answers (with An Offer You Can't Refuse) to five of the ten hate cards named in the checks below.
- For scale: the first ten cards hold three or more lands 71% of the time at 33 slots, 74% at 34 and 76% at 35.

## At a glance

- **Label:** 4. Four or more Game Changers cannot read `3+` and read at least `4-`. With nine of them, eight spells castable for no mana and five combo families, I label it a full 4. No cap applies (your correction of 2026-11-27).
- **Game Changers (9):** Cyclonic Rift, Fierce Guardianship, Force of Will, Gamble, Jeska's Will, Mystical Tutor, Rhystic Study, The One Ring, Underworld Breach.
- **Shape:** 29 lands, 4 spell // land cards and 66 spells with an average mana value of 2.42. 19 of the 66 cost 0 or 1, and 8 can be cast without paying mana. 48 of the 66 are noncreature spells, so each of those is a Vivi trigger.
- **Metrics (the six scores do not use the simulation):** global health 86. Role coverage 98, interaction 120, resilience 90, curve 86, manabase 75, gameplan cohesion 24.
  - Cohesion is low by construction: it counts only the spells tagged payoff, engine, wincon, threat or tutor (33% of the spell weight) and takes 10 points off for carrying more than one combo finisher.
  - Manabase loses all its land-count points (31.6 effective lands against 38.7).
  - Two gaps: board wipes (1.5 of a target of 3) and recursion (2.0 of 3). The second comes with the deck-level win plan being tagged `mixed` at the build, which raises the recursion target.
- **Colour sources (Karsten):** blue 27.5 against 18 needed, red 23.1 against 18 needed. The script counts Cavern of Souls and Riverglide Pathway for both colours, which is generous by about one source each. It also counts Polluted Delta as a source of both colours, though it finds red only through Steam Vents or Turbulent Springs, and Turbulent Springs as always untapped.
- **Simulation:** 10,000 goldfish games on the Vivi ping engine added with this deck, on the list as built. The proposal the user answered quoted a higher combo figure (51.2% by turn 7). The build review found the combo check was counting lines without everything they need; the figures here are after that correction, and the user was shown the before and after.
  - Vivi is cast by turn 3 in 87.7% of games and by turn 4 in 96.0%.
  - Combo proxy: a combo line is ready in 3.9% of games by turn 5, 11.9% by turn 6, 22.4% by turn 7, 32.8% by turn 8 and 48.2% by turn 10. Each line needs its pieces: Quicksilver Elemental with Crackle with Power and {U}; Isochron Scepter and Dramatic Reversal cast from the hand, with Sol Ring or two one-mana rocks; Niv-Mizzet, Parun with a partner and Ojer Axonil; Underworld Breach cast on the combo turn and credited with no other line's pieces.
  - First kill: one opponent has taken 40 damage from pings, burn and combat in 30.2% of games by turn 7, 62.0% by turn 8 and 80.0% by turn 9.
  - Burn proxy: pings and burn alone, with no combo, bring the average damage per opponent to 40 in 3.5% of games by turn 6, 9.5% by turn 7, 16.1% by turn 8 and 27.5% by turn 10. Damage aimed at one opponent is counted as spread over the three, so a game can count with one opponent still alive.
  - Win turns: best 7, typical 8, contested 9, read from the better of the combo and first-kill curves, because the deck-level win plan is tagged `mixed` (combo lines and the ping engine with a burn finisher). That tag is the user's exception of 2026-11-30 to the line-share rule in `docs/role-taxonomy.md`: six of the seven win-condition entries are combo lines.
  - Noise between two separate runs is about 1 to 1.4 points (95%); the land comparisons above replay the same games for every variant, so their 95% margins are about 0.1 to 0.4 points.
  - What makes the figures low: the simulation never casts the counterspells, removal and protection it holds, nor the tutors and combo pieces it keeps in hand for the combo check, so none of them triggers Vivi. It ignores prowess, Artist's Talent's levels, the doubled and forced draw of Tandem Lookout, and the cards opponents give you through Rhystic Study and Mystic Remora. The Lotus Petal + Mox Amber pair for Hullbreaker Horror and the Storm-Kiln Artist version of the Breach line are not counted.
  - Where it still flatters the list: Underworld Breach + Brain Freeze is counted without checking the graveyard, and the Niv-Mizzet line counts a partner that is already on Vivi. Exotic Orchard always makes your colours; fetch lands, pain lands and Steam Vents cost no life. The mana statistics (not the goldfish) count mana spent on rocks twice, as every deck's mana module does.

## Combo lines in the list (all five kept)

Vivi's trigger turns any loop of noncreature casts into damage to every opponent. The last column is the card that was offered for a struck line's slot.

| # | Line | What it does | Needs | If struck |
|---|---|---|---|---|
| C1 | Quicksilver Elemental + Vivi | On your turn each {U} paid gives Quicksilver Elemental a fresh copy of Vivi's mana ability, worth 3 mana (its own power): mana without limit. The loop casts nothing, so the mana must go somewhere: Crackle with Power | Both in play and one {U} | Quicksilver Elemental → Lightning Bolt |
| C2 | Isochron Scepter + Dramatic Reversal | Dramatic Reversal is exiled on the Scepter from your hand. Each activation casts a copy and untaps the Scepter and your mana rocks; every copy cast is a Vivi trigger | Mana rocks that make 2 for the loop itself, 3 for mana without limit (Lotus Petal cannot pay for it) | Both leave → Opt and Sleight of Hand |
| C3 | Hullbreaker Horror + two cheap artifacts | Each cast returns the other artifact to your hand, so the two are cast again and again, each cast a Vivi trigger. Pairs in the list: Sol Ring with Lotus Petal or Mox Amber, Lotus Petal with Mox Amber, or Sol Ring with a two-mana rock. Trinket Mage fetches any of the cheap ones | Hullbreaker Horror in play (7 mana, flash), one artifact in play and one in hand | Hullbreaker Horror → Archmage of Runes |
| C4 | Niv-Mizzet, Parun + Curiosity, Ophidian Eye or Tandem Lookout on it | Each card you draw makes it deal 1 damage; each hit on an opponent draws again (optional with the Auras, forced with Tandem Lookout) | Niv-Mizzet in play (6 mana) and a first draw. The damage is capped by the cards left in your library, so from 40 life each it does not kill the table alone; with Ojer Axonil out each hit deals 4 | Niv-Mizzet, Parun → Stock Up |
| C5 | Underworld Breach + Brain Freeze | With Lotus Petal: the Petal is cast from the graveyard twice to pay for Brain Freeze, and Brain Freeze mills you to refill the graveyard; three casts per loop, each a Vivi trigger. Storm-Kiln Artist can stand in for the Petal (one cast per loop, paid by the Treasures from Brain Freeze's copies). Finite: every cast from the graveyard exiles three other cards, so the library sets the number of loops | Underworld Breach in play this turn; six other cards in the graveyard for the Petal version (ten if Brain Freeze starts there) | Underworld Breach → Past in Flames; Brain Freeze → Faithless Looting |

## The 99

Role is the repo's role tag.

### Mana (9)

| Card | Role | Here |
|---|---|---|
| Sol Ring | ramp | Two colourless for one mana |
| Arcane Signet | ramp | Either colour |
| Talisman of Creativity | ramp | Colourless, or either colour for 1 damage to you |
| Thought Vessel | ramp | Colourless, and no maximum hand size for the turns the draw engine fills your hand |
| Mox Amber | ramp | Free; makes blue or red while Vivi (a legendary creature) is in play |
| Lotus Petal | ramp | Free, one use; a piece of C3 and C5 |
| Jeska's Will | ramp | With Vivi in play you may take both modes: {R} for each card in one opponent's hand, and three cards exiled that you may play this turn. Game Changer |
| Birgi, God of Storytelling | ramp | {R} whenever you cast a spell |
| Storm-Kiln Artist | ramp | A Treasure whenever you cast or copy an instant or sorcery |

### Engine (18)

| Card | Role | Here |
|---|---|---|
| Curiosity | card-draw | On Vivi: you may draw a card each time it damages an opponent, so up to three per Vivi trigger |
| Ophidian Eye | card-draw | The same, with flash |
| Tandem Lookout | card-draw | Paired with Vivi when either enters: draw a card each time it damages an opponent. The draw is forced, and with Harmonic Prodigy out one noncreature spell forces 12 draws, so pair it with another creature when a doubler is already in play |
| Harmonic Prodigy | engine | Triggers of your Shamans and other Wizards happen an additional time. Vivi is a Wizard. Also has prowess |
| Wizard's Staff | engine | The equipped creature's triggers happen an additional time, and it gains prowess; Equip Wizard {1}. An artifact, so a creature sweeper leaves it |
| Veyran, Voice of Duality | engine | Triggers of your permanents caused by casting or copying an instant or sorcery happen an additional time |
| Ojer Axonil, Deepest Might | payoff | Noncombat damage from your red sources to an opponent that is below its power (4) becomes 4: each Vivi ping deals 4 |
| Torbran, Thane of Red Fell | payoff | Damage from your red sources to opponents is +2: each Vivi ping deals 3. {1}{R}{R}{R} |
| Artist's Talent | payoff | Level 1: on each noncreature spell you may discard a card to draw one. Level 2 ({2}{R}): noncreature spells cost {1} less. Level 3 ({2}{R}): noncombat damage to opponents is +2. An enchantment |
| Coruscation Mage | payoff | 1 damage to each opponent whenever you cast a noncreature spell. A Wizard. For {2} more it enters with a 1/1 copy |
| Guttersnipe | payoff | 2 damage to each opponent whenever you cast an instant or sorcery. A Shaman |
| Fiery Inscription | payoff | 2 damage to each opponent whenever you cast an instant or sorcery. An enchantment |
| Archmage Emeritus | card-draw | A card whenever you cast or copy an instant or sorcery |
| Mystic Remora | card-draw | You may draw whenever an opponent casts a noncreature spell unless they pay {4}; it counts all three opponents' casts on any turn. Its upkeep cost grows by {1} at each of your upkeeps |
| Rhystic Study | card-draw | You may draw whenever an opponent casts a spell unless they pay {1}; all three opponents, any turn. Game Changer |
| The One Ring | card-draw | If cast, you have protection from everything until your next turn. Tap it to add a burden counter and draw a card per counter; you lose 1 life per counter at your upkeep. Game Changer |
| Niv-Mizzet, Parun | card-draw | A card whenever any of the four players casts an instant or sorcery; 1 damage to any target per card you draw. Cannot be countered. Line C4 |
| Spark Double | engine | Enters as a nonlegendary copy of Vivi with one counter: a second trigger and a second mana ability |

### Combo pieces and recursion (6)

| Card | Role | Here |
|---|---|---|
| Quicksilver Elemental | wincon | Line C1 |
| Isochron Scepter | engine | Line C2; otherwise repeats an instant of mana value 2 or less each turn |
| Dramatic Reversal | wincon | Line C2 |
| Hullbreaker Horror | threat | Line C3; otherwise, on each spell you cast, you may return a spell you don't control or a nonland permanent to hand. Cannot be countered |
| Underworld Breach | recursion | This turn, cast nonland cards from your graveyard for their cost plus exiling three other cards. Line C5. Game Changer |
| Brain Freeze | wincon | Line C5; alone it mills |

### Counterspells (9)

| Card | Role | Here |
|---|---|---|
| Fierce Guardianship | counterspell | Free with Vivi in play; counters a noncreature spell. Game Changer |
| Force of Will | counterspell | Free by exiling a blue card and paying 1 life. Game Changer |
| Force of Negation | counterspell | Free on other players' turns by exiling a blue card; counters a noncreature spell and exiles it. That is when opponents cast the permanents that shut this deck down |
| Pact of Negation | counterspell | Free now; pay {3}{U}{U} at your next upkeep or lose the game |
| Flusterstorm | counterspell | Counters an instant or sorcery unless its controller pays {1}, with storm |
| Swan Song | counterspell | Counters an enchantment, instant or sorcery; its controller gets a 2/2 flying Bird |
| An Offer You Can't Refuse | counterspell | Counters a noncreature spell; its controller gets two Treasures |
| Mana Drain | counterspell | Counters any spell; at your next main phase you get colourless mana equal to that spell's mana value |
| Muddle the Mixture | counterspell | Counters an instant or sorcery; or, at sorcery speed for {1}{U}{U}, fetches any card with mana value 2: Harmonic Prodigy, Wizard's Staff, Isochron Scepter, Dramatic Reversal, Underworld Breach, Brain Freeze |

### Removal (6)

| Card | Role | Here |
|---|---|---|
| Cyclonic Rift | removal-board | Returns one nonland permanent you don't control, or all of them for {6}{U}. Game Changer |
| Chain of Vapor | removal-spot | Returns any nonland permanent to hand for {U}; can also save Vivi. The permanent's controller may sacrifice a land to copy it |
| Snap | removal-spot | {1}{U}: returns a creature to hand, then untaps up to two lands; can also save Vivi |
| Flame of Anor | removal-spot | Choose one, or two if you control a Wizard as you cast it: draw two, destroy an artifact, 5 damage to a creature |
| Rapid Hybridization | removal-spot | Destroys a creature; its controller gets a 3/3 |
| Chaos Warp | removal-spot | Shuffles any permanent into its owner's library; they reveal the top card and put it into play if it is a permanent |

### Protection (3)

| Card | Role | Here |
|---|---|---|
| Deflecting Swat | protection | Free with Vivi in play: choose new targets for a spell or ability |
| Slip Out the Back | protection | Puts a +1/+1 counter on Vivi and phases it out with its counters until your next turn |
| Samut, Tyrant of Naktamun | utility | Your instants and sorceries have split second: while one is on the stack nobody, you included, can cast spells or activate abilities that are not mana abilities. Triggered abilities still happen. A Wizard |

### Card flow (7)

| Card | Role | Here |
|---|---|---|
| Brainstorm | utility | Draw three, put two back |
| Ponder | utility | Look at three, may shuffle, draw one |
| Preordain | utility | Scry 2, draw one |
| Gitaxian Probe | utility | Free for 2 life: look at a hand, draw one |
| Twisted Image | utility | Switches power and toughness and draws one. On a Vivi with no counters: 1/4 after its trigger, then 4/1, so its mana ability gives 4 |
| Frantic Search | utility | Draw two, discard two, untap up to three lands |
| Expressive Iteration | card-draw | Of the top three: one to hand, one to the bottom, one exiled that you may play this turn |

### Tutors (6)

| Card | Role | Here |
|---|---|---|
| Mystical Tutor | tutor | An instant or sorcery to the top of the library. Game Changer |
| Gamble | tutor | Any card to hand, then a random discard. The only tutor for Quicksilver Elemental and Hullbreaker Horror. Game Changer |
| Spellseeker | tutor | An instant or sorcery with mana value 2 or less to hand: Brain Freeze, Dramatic Reversal, a counterspell. A Wizard |
| Step Through | tutor | For {2}, discard it to fetch a Wizard: Harmonic Prodigy, Niv-Mizzet, Parun, Archmage Emeritus, Spellseeker, Trinket Mage. An ability, so it cannot be countered like a spell and is not a Vivi trigger |
| Trinket Mage | tutor | Fetches an artifact with mana value 1 or less: Lotus Petal, Sol Ring, Mox Amber. A Wizard |
| Imperial Recruiter | tutor | Fetches a creature with power 2 or less: Tandem Lookout, Harmonic Prodigy, Spark Double, Spellseeker, Trinket Mage, Guttersnipe |

### Finishers (2)

| Card | Role | Here |
|---|---|---|
| Chandra's Ignition | wincon | Vivi deals damage equal to its power to each opponent and each other creature, yours included. It does nothing if Vivi is removed in response |
| Crackle with Power | wincon | Five times X damage to each of up to X targets, for {X}{X}{X}{R}{R}; needs only mana, so it is where C1's mana goes |

### Spell // land cards (4)

| Card | Role | Here |
|---|---|---|
| Valakut Awakening // Valakut Stoneforge | utility | Put any number of cards on the bottom and draw that many plus one; or a red land that enters tapped |
| Sink into Stupor // Soporific Springs | removal-spot | Returns a spell or nonland permanent an opponent controls to hand; or a blue land (3 life to enter untapped) |
| Pinnacle Monk // Mystic Peak | recursion | Returns an instant or sorcery from your graveyard to hand; or a red land (3 life to enter untapped) |
| Hydroelectric Specimen // Hydroelectric Laboratory | protection | Flash; you may move an instant or sorcery with a single target onto it; or a blue land (3 life to enter untapped) |

### Lands (29)

- Nonbasic (22): Command Tower, Steam Vents, Turbulent Springs (in for Lindblum on 2026-11-30; an Island Mountain that enters untapped once your opponents control eight lands between them), Shivan Reef, Sulfur Falls, Training Center, Stormcarved Coast, Cascade Bluffs, Riverglide Pathway, Frostboil Snarl, City of Brass, Mana Confluence, Reflecting Pool, Exotic Orchard, Polluted Delta, Cavern of Souls (naming Wizard: Vivi cast with its mana cannot be countered), Spirebluff Canal, Fiery Islet, Scalding Tarn, Riverpyre Verge, Riptide Laboratory ({1}{U} and tap: return a Wizard you control to hand, which saves Vivi from removal without raising its command-zone cost), Otawara, Soaring City.
- Basics: Island ×5, Mountain ×2.

## Considered and left out, on merit

- **Virtue of Courage**: the five-mana version of Curiosity. Cut for Torbran once Imperial Recruiter could fetch Tandem Lookout.
- **Niv-Mizzet, Visionary** (in 44.3% of Vivi decks): its draw is forced and scales with the damage, so with Ojer Axonil out one Vivi trigger draws 12. It would also be one more partner for C4.
- **Urza's Saga**: finds Sol Ring or a zero-cost artifact, but it is colourless and sacrifices itself on its third turn. Trinket Mage does the fetching instead.
- **Lindblum, Industrial Regency**: out for Turbulent Springs (decision 4). Of the 29 lands it was the weakest as a land: tapped and red only. Its spell side makes a pinger token that Ojer Axonil and Torbran do not boost, because the token is black.
- **Flooded Strand**: read highest in Lindblum's slot (88.9%); the user chose Turbulent Springs instead.
- **A fourth fetch land**: not tested.
- **Sigil of Sleep** (26.1%): returns a creature of each opponent Vivi damages. A tempo engine, not a way to win faster.

## EDHREC closing diff

Cards in 40% or more of the 44,798 Vivi decks on EDHREC that are not in the list (fetched 2026-11-27):

| Card | In | Verdict | Reason |
|---|---|---|---|
| Counterspell | 59.3% | Replaced | Mana Drain has the same cost and effect and adds mana |
| Lightning Bolt | 56.6% | Defer | A one-for-one at 3 damage. It is the stand-in if C1 is struck |
| Opt | 54.1% | Defer | Cut for Step Through: finding the engine is worth more than an eighth cantrip. It is a stand-in if C2 is struck |
| Reliquary Tower | 46.5% | Reject | A colourless land; Thought Vessel gives the hand size |
| Niv-Mizzet, Visionary | 44.3% | Reject | See above |
| Consider | 42.9% | Defer | Cut for Imperial Recruiter, for the same reason as Opt |
| Izzet Signet | 41.0% | Reject | A fourth two-mana rock that needs {1} to make mana |
| Faithless Looting | 40.8% | Defer | Draw two, discard two, with flashback: no card gained. It is the stand-in if Brain Freeze is struck |

Lands the manabase audit suggested and I skipped:
- Scorched Geyser: enters tapped unless you control two basics.
- Ferrous Lake and Study Hall: need {1} to make coloured mana.
- Spire of Industry: colourless until you control an artifact.
- Baxter Building: colourless; coloured mana only for {4}.
- Nykthos, Shrine to Nyx: needs devotion, and this list's permanents carry few pips.
- The Grey Havens: coloured mana only from legendary creature cards in your graveyard.
- Innovative Commons: tapped without a planeswalker, and the list has none.
- Cephalid Coliseum: blue only, at 1 damage a tap.
- Temple of Epiphany and Thundering Falls: always tapped.
- Mistrise Village: blue only, and tapped without a Mountain.
- Mystic Sanctuary: needs three other Islands; seven land cards here have the Island type.
- Gemstone Caverns: colourless unless it is in your opening hand and you are not first.
- The colourless utility lands (Reliquary Tower, Rogue's Passage and the like): the list has no room for more colourless lands.

## Checks from the review list

- **Hate this deck draws, and the answers.**
  - Effects that limit or tax spells each turn: Rule of Law and Deafening Silence (enchantments; the second limits only noncreature spells), Archon of Emeria (a creature), Damping Sphere (an artifact, a tax).
  - Locks on Vivi: Darksteel Mutation and Imprisoned in the Moon (Auras).
  - Graveyard hate: Rest in Peace stops C5 and Pinnacle Monk; Grafdigger's Cage stops C5. Artifact shutdown (Null Rod, Collector Ouphe) stops the Scepter and the mana rocks.
  - Answers: Force of Negation counters the noncreature ones for free as they are cast on an opponent's turn; Archon of Emeria and Collector Ouphe are creatures, which it cannot counter. Cyclonic Rift, Chain of Vapor, Otawara and Sink into Stupor return them to hand; Chaos Warp removes any permanent; Flame of Anor destroys an artifact; Rapid Hybridization destroys a creature. Against a lock, return the Aura: Imprisoned in the Moon turns Vivi into a land, which Snap and Chain of Vapor cannot target.
- **If Vivi is shut down.** Coruscation Mage, Guttersnipe and Fiery Inscription keep pinging. Any of the three turns C2 into a kill without Vivi; Coruscation Mage does the same for C3. C2 with three mana of rocks also pays for Crackle with Power, as long as the rocks make red (Arcane Signet, Talisman of Creativity).
- **Single points of failure.** Quicksilver Elemental and Hullbreaker Horror are found only by Gamble. Ojer Axonil is the only card that sets pings to 4; Torbran (3) and Artist's Talent's third level are the backups.
- **Permanent types.** Wizard's Staff, Fiery Inscription and Artist's Talent are not creatures, so a creature sweeper leaves them.
- **How the damage raisers combine.** They are replacement effects and the damaged opponent chooses their order, so count on the lowest result. Torbran and Artist's Talent's third level are both "+2" and add up: together a ping deals 5. Ojer Axonil's "becomes 4" does not add to them: with Ojer and one of the two, a 1- or 2-damage ping ends at 4; with Ojer and both, it ends at 5 or 6, the same as without Ojer.

## Not verified

- Kill turns beyond the simulation lines above; no line was played out.
- Combo lines come from the Commander Spellbook corpus of 2026-10-20 and from the cards' text.
- Two rules points rest on my reading, not on a ruling: the order of damage replacement effects (rule 616.1) and what split second allows (rule 702.61).
- The last corrections of 2026-11-27 (the swaps of that day) were not reviewed again.
- The EDHREC closing diff was run again at the build on a fresh fetch (2026-11-30, 45,049 decks): the same eight cards at 40% or more are not in the list.
- Not simulated as final lists: the 30-land options, a fourth fetch land, Fellwar Stone for Samut.
- Review on 2026-11-30: two rounds by two reviewers (a fresh Claude reviewer and Codex). The second round found that the land recommendation was not the best-measured option; this version follows the measurement. That switch and the second round's other fixes were not reviewed again. The built deck and the engine had their own two review rounds before the commit; they corrected the combo check as described under the simulation.
