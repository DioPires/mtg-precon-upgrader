# Scorched Orbit (Hearthhull, the Worldseed): the 99, gate 3 of 3

Record of the list the user approved on 2026-12-09, built the same day as `data/commanders/scorched-orbit/`. It is the proposal they answered, with their decisions applied; "you" is the user. 99 cards, ranked on power first. Card text was read from the Scryfall mirrors of 2026-12-08 and 2026-12-09. Matters of price and ownership are not recorded in this repo: the proposal's second question, its section on them and the columns and sentences that stated them are left out.

- **B4 %:** the share of bracket-4 Hearthhull decks on EDHREC that play the card, on the research fetch of 2026-12-08: of 1,598 decks, unless another count is given (a newer card is measured against the decks built since it was printed). "Not listed" means none of the tables read holds it.
- **GC** marks a Game Changer.
- **Strategy and target** are as signed off at gates 1 and 2 (2026-12-08): land-sacrifice recursion; Hearthhull's 8+ drain as the main finish; a land loop that kills without Hearthhull as the fallback; tag `lands-matter`, win plan `combo`, label 4, Glacial Chasm lock allowed.

## Decisions (user, 2026-12-09)

Before answering, you changed the list: Demonic Tutor and Vampiric Tutor out ("lets ease up on the tutors"), and three swaps approved line by line ("yes to all four"): The One Ring and Bygone Colossus in the tutors' slots, Anticausal Vestige for Rotting Regisaur. The proposal was rebuilt for that list and asked six questions, each with a recommendation; the second concerned a matter that is not recorded in this repo. The answer: "yes to all".

1. **The list:** approved as below, with no bench card promoted.
2. **(Not recorded here.)** Answered yes.
3. **The cards you asked about:** Genesis Device, Will Riker, First in the Field and Squandered Resources in; Dal R'El, Augment Orphan and Nog, Ambitious Cadet deferred; Stable Wormhole rejected; City of Traitors left out. The three cards named on 2026-12-09 (The One Ring, Bygone Colossus, Anticausal Vestige) are in.
4. **Kill lines:** lines A to C kept, with the Glacial Chasm lock (D) and The Gitrog Monster with Dakmor Salvage as two plain cards (E); the Clock of Omens loop stays out.
5. **Label:** 4, with six Game Changers.
6. **Speed and the EDHREC closing fetch:** signed off without a speed measurement, both to be done in the build. The closing fetch ran on 2026-12-09 through the repository's fetcher (all-decks view, 228 rates): 47 cards at 40% or more are not in the list: 46 have a line in appendix B below and Planetary Annihilation is out by your rule on symmetric mass land sacrifice; 20 of the 30 most played cards are in the list; nothing new to decide. Where the text below calls the closing fetch, the speed measurement or the strategy-ceiling check pending, it describes the day of the proposal.

## At a glance

- **Game Changers (6):** Crop Rotation, Worldly Tutor, Gamble, The One Ring, Field of the Dead, Glacial Chasm. Hearthhull is not one.
- **Shape:** 39 lands and 60 spells. Average mana value of the spells 2.80 (X counted as 0 on Green Sun's Zenith and Finale of Devastation; Walk-In Closet // Forgotten Cellar counted as 8 for its two halves; Bygone Colossus as 9 and Anticausal Vestige as 6, their printed costs, though from the hand the list casts them for {3} and {4} by warp). By mana value: 2 at 0, 13 at 1, 12 at 2, 18 at 3, 7 at 4, 4 at 5, 2 at 6, 2 at 7 or more. Among the spells: 25 creatures, 12 instants, 12 sorceries, 7 enchantments and 7 artifacts (Dryad of the Ilysian Grove, Phyrexian Soulgorger and Bygone Colossus count twice).
- **Hearthhull's own engine.** Station works from the turn Hearthhull arrives, at sorcery speed. Its draw ("{1}, {T}, sacrifice a land: draw two, play an additional land") needs two charge counters first, which is one tap of a creature with power 2 or more; the drain needs eight. Eight creatures have printed power 4 or more, two of them enough for 8+ in one tap (Phyrexian Soulgorger 8, Bygone Colossus 9), and Lumra's is the land count. Hearthhull loses its counters when it leaves the battlefield.
- **Lands that sacrifice themselves:** 13 of the 39 (the six fetch lands, Fabled Passage, Riveteers Overlook, Nurturing Peatland, Strip Mine, Command Beacon, Urza's Saga, Glacial Chasm). "The six fetch lands" are Verdant Catacombs, Wooded Foothills, Bloodstained Mire, Marsh Flats, Windswept Heath and Prismatic Vista.
- **Lands that give no mana the turn they are played:** 8 in an early turn (appendix F names them and their conditions). The bracket-4 standard asks for none on turns 1 to 3, with fetchable three-type lands and Bojuka Bog excepted; appendix G lists this and the other departures from that standard.
- **Metrics (projected in memory; none of the six scores uses a simulation):** global health 87. Manabase 97, role coverage 86, curve 90, interaction 82, gameplan cohesion 48, resilience 106. The One Ring is tagged card draw only: its protection covers you, not your permanents, which is what the protection role counts.
  - Three gaps. Card draw reads 4.0 against 10: the metric counts role tags, and the draw engine is Hearthhull itself, tagged engine in the command zone. The One Ring is the one card tagged for card draw first; the others that add card flow carry it as a second role or not at all (Anticausal Vestige, Spelunking, The Gitrog Monster, Korvold, Tannuk, Nissa, Valakut Exploration, Evendo Brushrazer, Life from the Loam). Spot removal reads 5.5 against 8 and board wipes 1 against 3: the list spends those slots on the plan and on protecting the kill turn.
  - Curve 90: the average, 2.80, is under the metric's default target of 3.2, which it scores as a miss.
  - Cohesion takes a 10-point penalty for holding two or more combo finishers at bracket 4 (five are tagged: Scapeshift, Genesis Device, Splendid Reclamation, Will of the Sultai and the commander). It read 53 before the three swaps: the metric counted the two tutors and Rotting Regisaur (tagged threat) as on-plan cards, 38 of the 60 spells, and counts none of the three replacements, 35 of 60.
  - Resilience counts three win lines (lines A, B and C below). Win turn is empty until a simulation exists.
- **Colour sources (Karsten):** black 21 against 13 needed, red 19 against 14, green 25 against 18. No deficit. The count treats the six fetch lands, Fabled Passage and Riveteers Overlook as a source of every colour, though Prismatic Vista, Fabled Passage and Riveteers Overlook find only basics.
- **Assembly odds (cards only):** a free outlet and a mass effect (Scapeshift, Genesis Device or one of the four mass returns), each in hand or behind a tutor in hand, are together in 30% of opening sevens, 53% of the first 11 cards and 72% of the first 15 (36%, 62% and 79% with the two tutors you took out). That is the model in which the creature tutors may fetch Sylvan Safekeeper or a mass return; if they may fetch only the Safekeeper the figures are 24%, 45% and 62%. A station body of 5 printed power or more (Wayward Swordtooth, The Gitrog Monster, Titania, Phyrexian Soulgorger, Bygone Colossus, Anticausal Vestige; Lumra is not counted): 36%, 52%, 64%. One of the two that reach 8+ in one tap (Soulgorger, Colossus): 14%, 21%, 28%. One of the five land-recursion cards: 31%, 45%, 57%. Those three figures count the cards alone, with no tutor. For the outlet and the mass effect the model counts only the tutors named: the two that find any card (Gamble, Diabolic Intent) and the four creature tutors; a tutor that puts the card on top of the library counts as having it, and Urza's Saga counts as itself, not through Crop Rotation or Elvish Reclaimer. Not counted: mana, colours, mulligans, the tutors' own costs and limits, the two cards each Hearthhull activation draws, and The One Ring's cards.
- **Commander Spellbook:** 29 variants are fully in the list, 127 more within these colours are one card away and 179 two cards away (appendix E).
- **Not measured or pending:** speed, the strategy-ceiling check and the post-draft EDHREC fetch (decision 6).

## How it wins

Opponents start at 40. Hearthhull has station from the turn it arrives (sorcery speed). From two charge counters it has "{1}, {T}, sacrifice a land: draw two cards; you may play an additional land this turn". From eight ("8+") it is a 6/7 creature with flying, vigilance and haste and "Whenever you sacrifice a land, each opponent loses 2 life". L is the number of lands you control, g the number of land cards in your graveyard.

A **free outlet** sacrifices any number of lands for no mana: Zuran Orb, Sylvan Safekeeper, Squandered Resources, Need for Speed. The Orb and the Resources need nothing else. The Safekeeper needs a creature you control to target (itself will do); Need for Speed needs any creature on the table.

The figures in the table are the baseline: every sacrificed land reaches the graveyard and stays there, no land is milled along the way, and no card but the ones named makes mana.

| # | Line | Pieces | What happens | Cost and conditions |
|---|---|---|---|---|
| A | **Two waves** | Hearthhull at 8+, a free outlet, a mass return | Tap the lands for mana, sacrifice them all (2L), return every land, sacrifice them again (2(L+g)): 4L + 2g | Lethal at 2L + g ≥ 20, for example 8 lands and 4 in the graveyard. The return costs: Splendid Reclamation {3}{G}; Aftermath Analyst's ability {3}{G} when the Analyst is already out, {1}{G} more when it is cast that turn; Will of the Sultai {4}{G}; Lumra {4}{G}{G}. With nothing else out, that mana is floated before the first wave. Squandered Resources pays it from the sacrificed lands instead: one mana per land that could make mana (a fetch land or Glacial Chasm gives none). Lumra cast with no land on the battlefield is a 0/0 and dies before its return resolves; the lands still come back, but it is then no station body |
| B | **Scapeshift** | Hearthhull at 8+, a free outlet, and Scapeshift ({2}{G}{G}) or a Genesis Device already out ({3}{G}{G}, sorcery speed) | Sacrifice L lands (2L), fetch L lands tapped, sacrifice those (2L): 4L | Lethal at 10 lands, with 10 land cards left in the library to fetch. It needs no graveyard, so it is the line under graveyard hate. Scapeshift followed by the Device needs no outlet: 9 mana, four of it green |
| A+B | **Three waves** | Line B and a mass return | Scapeshift (2L), outlet (2L), return the 2L + g lands, outlet again: 8L + 2g | Worked example with 5 lands that make mana, Squandered Resources out, Scapeshift and Splendid Reclamation in hand: tap the five (5 mana); Scapeshift (4, leaving 1) sacrifices them (opponents at 30) and fetches five mana lands; sacrifice those to Squandered Resources (5 more mana, 6 held; opponents at 20); Splendid Reclamation (4) returns ten lands; sacrifice them (opponents at 0). Green needed: two from the first five lands, one from the second five. Will of the Sultai (5) fits in the same 6 mana; so does Lumra (6) if the second five lands give both its green. With another outlet the return is paid by Lotus Cobra or Nissa (a mana for each of the five lands Scapeshift fetches), by Spelunking or Horizon Explorer (the fetched lands enter untapped and tap), or from mana floated before Scapeshift: 8 in all with the Reclamation or a ready Analyst, 9 with Will, 10 with Lumra or an Analyst cast that turn |
| C | **Woodland loop** | Shifting Woodland on the battlefield; Aftermath Analyst in the graveyard; four card types in the graveyard when Woodland's ability is activated; one of the three engines in the next cell | Each round: Woodland becomes a copy of the Analyst ({2}{G}{G}), is sacrificed ({3}{G}) and every land returns tapped, Woodland included. A round costs 8 mana, three of it green | Engines, each with the mana that repeats. (1) Squandered Resources and eight other lands that make mana, three of them green: sacrificing the eight pays the round. (2) A free outlet and Lotus Cobra or Nissa: the outlet sacrifices the other lands, and eight lands entering (Woodland among them) give eight mana of any colour for the next round; the first round is paid from the lands before they are sacrificed. (3) A free outlet and Spelunking or Horizon Explorer: the lands return untapped and tap again, so Woodland and seven others must make three green among them (any eight do with Yavimaya or the Dryad out). With Hearthhull at 8+ each other land sacrificed takes 2 from each opponent (the copied Woodland is a creature when it is sacrificed, so it does not count): 16 a round with eight. Without Hearthhull the loop needs a card that turns it into a kill: Tannuk, Memorial Ensign (1 damage to each opponent per land entering) or Mayhem Devil (1 damage to any one target per sacrifice). Commander Spellbook lists ten variants that are in the list, three of them with Need for Speed as the outlet; Horizon Explorer in Spelunking's place is my reading of the cards |
| D | **Glacial Chasm lock** | Glacial Chasm, a second land to give to its entering trigger, and one of the three ways to bring it back in the next cell | While the Chasm is out, all damage to you is prevented and your creatures cannot attack. It protects you on the opponents' turns | Three versions. Ordinary (a card that lets lands be played from the graveyard; the list has four): each upkeep let the Chasm go unpaid, which sacrifices it, then replay it as the land play, which sacrifices another land. With Hearthhull at 8+ those two sacrifices take 4 from each opponent a turn; you are open from the upkeep until the replay; a second land play brings the other land back. With Zuran Orb as well: pay 2 life at one upkeep, and at the next sacrifice the Chasm to the Orb with the upkeep trigger on the stack; the sacrifices and the open window then come every second turn. With Life from the Loam and no graveyard-play card: the Loam, dredged back each draw step, returns the Chasm to the hand for {1}{G} every turn, and the replay still takes the land play and another land |
| E | **The Gitrog Monster + Dakmor Salvage** | Both are in the list as cards | At your cleanup step with more than seven cards in hand: discard Dakmor Salvage, the Monster's draw is replaced by dredge 2, which mills two and returns the Salvage; a land among the two makes the Monster draw again; repeat. It fills the graveyard for a later mass return | Not a kill. The Monster's draw is not optional and a draw from an empty library loses, and dredge needs two cards in the library. Stop by discarding a card that is not a land at a cleanup step (no trigger, hand at seven); with four or fewer cards in the library, do that rather than dredge. The list has no repeatable discard outlet for it. My call: keep both cards for what each does alone |

**The risk in lines A to C** (named at gate 1): after the first wave, a countered return or an exiled graveyard leaves you with no lands.

- Counterspells: Veil of Summer protects a return that is a spell (Splendid Reclamation, Will of the Sultai, Lumra), not the Analyst's ability.
- Graveyard exile that targets (Tormod's Crypt, Bojuka Bog's entering trigger): Deflecting Swat sends it to another player's graveyard, the Analyst, if it is out with {3}{G} open, can return the lands in response, and neither can target you until your next turn once The One Ring has been cast and has entered.
- Graveyard exile that does not target (Relic of Progenitus, Scavenger Grounds, Soul-Guide Lantern's sacrifice ability) and Rest in Peace: only the Analyst in response, removing the permanent beforehand, or line B, which needs no graveyard.

**Clock of Omens loop: out.** Commander Spellbook's version needs Hearthhull untapped with two counters, Ancient Greenwarden (six mana: lands may be played from the graveyard and each landfall trigger happens twice), Clock of Omens, Tireless Provisioner or Tireless Tracker, and a land that enters untapped and makes mana. Each round Hearthhull sacrifices that land for {1}, the land is replayed from the graveyard and pays the next {1}, the doubled landfall makes two artifact tokens, and the Clock taps them to untap Hearthhull. Each round is a land sacrifice and two cards, so with Hearthhull at 8+ it is a third Hearthhull kill line, bounded by the library; gate 1 put that at 38 cards for a kill from 40 life. It asks for three cards the list does not hold. Outside the loop the Clock untaps Sol Ring, The One Ring (a second tap that turn, for one card more than the first) or Hearthhull by tapping two other artifacts, the Greenwarden is a fifth "lands from the graveyard" effect, and Tireless Provisioner is on the bench. Like lines A and B it needs Hearthhull, so it adds no cover for the case the fallback line exists for; three slots for a third line with the same weak point is the reason it stays out.

How often the triggers in these lines fire in a four-player turn cycle:

- Once per land you sacrifice, on any turn, with no limit: Hearthhull's drain (at 8+). On a turn with no kill line I assume two land sacrifices on your turn (a fetch land and Hearthhull's own ability) and none on the other three turns; an instant-speed sacrifice (a fetch land, Harrow, Crop Rotation, Elvish Reclaimer, a free outlet) adds to either.
- Once per permanent you sacrifice, lands or not: Korvold's draw (a creature given to Diabolic Intent counts).
- Once per land you control that goes to a graveyard from the battlefield: Titania's token.
- Once per event that puts one or more land cards into your graveyard, from anywhere: The Gitrog Monster's draw. A Scapeshift for eight lands is eight drains, eight Korvold cards and eight Titania tokens, but one Gitrog card.
- Mayhem Devil: once per permanent any player sacrifices, on any of the four turns; possibly none.
- Landfall (Lotus Cobra, Nissa, Tannuk, Valakut Exploration, Mole Man, Icetill Explorer): once per land entering under your control, on any turn. That is your own turn's land plays, and other turns through an instant-speed effect (a fetch land, Harrow, Crop Rotation, Elvish Reclaimer, the Analyst's return).
- Once per cycle, on your turn: Will Riker (the beginning of your combat), The Gitrog Monster's upkeep sacrifice, Glacial Chasm's upkeep, and Valakut Exploration's end step (only when it has exiled cards).

## The 99

Roles are the repository's role tags (the metrics read them).

### Lands (39)

| Card | Cost | Role | Job here | B4 % |
| --- | --- | --- | --- | --- |
| Command Tower | - | land | Any of the three colours, untapped | 92.0 |
| Stomping Ground | - | land | Fetchable Mountain Forest; untapped for 2 life | 71.6 |
| Overgrown Tomb | - | land | Fetchable Swamp Forest; untapped for 2 life | 65.5 |
| Blood Crypt | - | land | Fetchable Swamp Mountain; untapped for 2 life | 60.1 |
| Ziatora's Proving Ground | - | land | Fetchable land of all three types; enters tapped | 46.3 |
| City of Brass | - | land | Any colour, untapped, for 1 damage each time it taps | not listed |
| Verdant Catacombs | - | land | Fetch land: each crack is a land sacrifice and, with the drop, two landfalls; replayable from the graveyard | 61.5 |
| Wooded Foothills | - | land | Fetch land, as above | 64.3 |
| Bloodstained Mire | - | land | Fetch land, as above | 63.7 |
| Prismatic Vista | - | land | Fetch land for any basic, untapped | 24.3 |
| Fabled Passage | - | land | Fetch land for a basic; untapped from the fourth land on | 78.2 |
| Marsh Flats | - | land | Fetch land; finds the three Swamp-typed lands and basic Swamp | 23.4 |
| Windswept Heath | - | land | Fetch land; finds the three Forest-typed lands and basic Forest | 32.2 |
| Riveteers Overlook | - | land | Sacrifices itself on entering, with no tap and no mana: a sacrifice and two landfalls per drop, and again on every mass return. The basic enters tapped | 53.9 |
| Undergrowth Stadium | - | land | B/G, untapped with two or more opponents | 18.6 |
| Spire Garden | - | land | R/G, untapped with two or more opponents | 15.8 |
| Luxury Suite | - | land | B/R, untapped with two or more opponents | not listed |
| Nurturing Peatland | - | land | B/G for 1 life; {1}, {T}, sacrifice: draw a card | not listed |
| Yavimaya, Cradle of Growth | - | land | Every land is a Forest: green from any land, Shifting Woodland untapped once Yavimaya is out, Orcish Lumberjack may sacrifice any land | 40.7 |
| Shifting Woodland | - | land | Loop piece: becomes a copy of a permanent card in the graveyard (needs four card types there) | 40.9 |
| Field of the Dead **GC** | - | land | Enters tapped. A 2/2 Zombie per land entering once seven differently named lands are out: bodies for station and for Diabolic Intent | 50.6 |
| Glacial Chasm **GC** | - | land | Prevents all damage to you while it is out; with a way to replay it, its upkeep and its entering trigger are two land sacrifices a turn (line D's ordinary version) | 46.9 |
| Strip Mine | - | land | Sacrifices itself on demand; answers one utility land | 53.4 |
| Bojuka Bog | - | land | Enters tapped; exiles a graveyard on entering; replayable | 66.5 |
| Boseiju, Who Endures | - | land | Channel from the hand: destroys an opponent's artifact, enchantment or nonbasic land; a counterspell that hits spells does not stop it | 37.6 |
| Urza's Saga | - | land | Chapter III finds Zuran Orb (or Sol Ring); the Saga is then sacrificed, which is a land sacrifice | 22.8 |
| Lotus Field | - | land | Three mana of one colour; sacrifices two lands on entering (two triggers) and can be replayed | 50.8 |
| Dakmor Salvage | - | land | Enters tapped. Dredge 2 puts cards into the graveyard for the mass returns; discarding it makes The Gitrog Monster draw | 47.6 |
| Command Beacon | - | land | Puts Hearthhull into the hand, so a recast skips the commander tax; a self-sacrificing land | 7.8 |
| Forest x5 | - | land | Basic | 97.7 |
| Swamp x2 | - | land | Basic | 96.1 |
| Mountain x3 | - | land | Basic | 95.1 |

### Ramp and land drops (16)

| Card | Cost | Role | Job here | B4 % |
| --- | --- | --- | --- | --- |
| Sol Ring | {1} | ramp | Fast mana | 81.8 |
| Birds of Paradise | {G} | ramp / mana-fixing | A one-drop that makes any colour from turn 2 | 23.5 |
| Orcish Lumberjack | {R} | ramp | Sacrifice a Forest for three R/G mana: Hearthhull on turn 2 at the price of a land, and a sacrifice on demand later | 40.1 |
| Lotus Cobra | {1}{G} | ramp | A mana of any colour per landfall; loop piece | 79.0 |
| Nature's Lore | {1}{G} | ramp | A Forest-typed land for two mana, not tapped by the spell (Stomping Ground and Overgrown Tomb ask 2 life to stay untapped) | 67.0 |
| Three Visits | {1}{G} | ramp | As Nature's Lore | 25.8 |
| Farseek | {1}{G} | ramp | A Swamp- or Mountain-typed land, tapped, for two mana | 59.1 |
| Harrow | {2}{G} | ramp | Instant: sacrifice a land, two basics enter untapped | 68.8 |
| Nissa, Resurgent Animist | {2}{G} | ramp / card-draw | A mana of any colour per landfall; the second landfall each turn puts an Elf or Elemental into the hand (here: Aftermath Analyst, Lumra, Titania, Deathrite Shaman, Elvish Reclaimer) | 29.7 |
| Exploration | {G} | ramp | One extra land drop a turn for one mana | 58.5 |
| Azusa, Lost but Seeking | {2}{G} | ramp | Two extra land drops a turn | 67.0 |
| Dryad of the Ilysian Grove | {2}{G} | ramp / mana-fixing | Extra land drop; every land you control has every basic type | 47.7 |
| Wayward Swordtooth | {2}{G} | ramp / utility | Extra land drop on a 5-power body: five charge counters in one tap. It cannot attack or block without the city's blessing, but station only taps it | 14.8 |
| Spelunking | {2}{G} | ramp / card-draw | Lands enter untapped, so a mass return or Scapeshift gives its lands' mana at once; draws a card and puts a land in | 42.7 |
| Horizon Explorer | {2}{G} | ramp / engine | The second 'lands enter untapped', on a green creature the four creature tutors find | 73.1 |
| Deathrite Shaman | {B/G} | ramp / utility | Turn-1 creature. {T}: exile a land card from any graveyard for one mana of any colour. From your own graveyard that spends a land a mass return would bring back, so it eats the opponents' fetch lands first. Its other abilities exile an instant or sorcery card from any graveyard (each opponent loses 2) or a creature card (you gain 2) | not listed |

### Sacrifice outlets (5)

| Card | Cost | Role | Job here | B4 % |
| --- | --- | --- | --- | --- |
| Zuran Orb | {0} | utility | Free outlet (sacrifice a land: gain 2 life) for no mana; Urza's Saga finds it | 85.0 |
| Sylvan Safekeeper | {G} | protection / utility | Free outlet that also gives Hearthhull shroud once it is a creature (8+); four creature tutors find it | 78.0 |
| Squandered Resources | {B}{G} | utility / ramp | Free outlet that makes mana: one per land that could make mana, tapped lands included. With one mass return it pays for the next wave | 43.3 |
| Need for Speed | {R} | utility | Free outlet for {R}, on an enchantment (sacrifice a land: a creature gains haste); no limit on how many lands or how often | 5.3 |
| Evendo Brushrazer | {2}{R} | engine / ramp | Tap outlet for {R}{R}; each sacrifice of a nontoken permanent exiles a card, playable on any of your turns in which you have sacrificed a nontoken permanent | 48.3 |

### Mass sacrifice and mass return (6)

| Card | Cost | Role | Job here | B4 % |
| --- | --- | --- | --- | --- |
| Scapeshift | {2}{G}{G} | wincon | Sacrifice any number of lands, fetch that many: one card that fires Hearthhull once per land and needs no graveyard | 58.9 |
| Genesis Device | {2}{G} | ramp / wincon | A tapped basic on entering; later a second Scapeshift at sorcery speed for {3}{G}{G} | 21.3 (of 277) |
| Splendid Reclamation | {3}{G} | recursion / wincon | Returns every land from the graveyard for four mana | 85.7 |
| Aftermath Analyst | {1}{G} | recursion | Mills three; {3}{G}, sacrifice: returns every land. Loop piece with Shifting Woodland | 85.7 |
| Lumra, Bellow of the Woods | {4}{G}{G} | recursion / threat | Mills four and returns every land; its power is your land count, so with eight lands one tap charges Hearthhull to 8+. Cast with no land out it dies before the return resolves (the lands still come back) | 49.9 |
| Will of the Sultai | {4}{G} | recursion / wincon | Mills three and returns every land; with Hearthhull out it also puts a counter per land on a creature, with trample | 14.0 |

### Land recursion (5)

| Card | Cost | Role | Job here | B4 % |
| --- | --- | --- | --- | --- |
| Icetill Explorer | {2}{G}{G} | engine / recursion | Lands from the graveyard, an extra land drop, and a mill on each landfall | 80.6 (of 1,594) |
| Crucible of Worlds | {3} | recursion / engine | Lands from the graveyard, on an artifact | 60.9 |
| Mole Man, Moloid Master | {2}{G} | recursion / engine | Lands from the graveyard, and a 1/1 token per landfall: each is a station tap and fodder for Diabolic Intent and Phyrexian Soulgorger | 30.5 (of 786) |
| Walk-In Closet // Forgotten Cellar | {2}{G} // {3}{G}{G} | recursion | Lands from the graveyard, on an enchantment. The second door lets you cast spells from the graveyard for a turn but exiles whatever would go to your graveyard that turn, so it stays shut on a kill turn | 33.9 |
| Life from the Loam | {1}{G} | recursion / engine | Three lands back to the hand; dredge 3 refills the graveyard and brings it back | 39.2 |

### Engines and payoffs (8)

| Card | Cost | Role | Job here | B4 % |
| --- | --- | --- | --- | --- |
| The Gitrog Monster | {3}{B}{G} | engine / card-draw | Draws a card each time one or more land cards reach your graveyard from anywhere (one card per event, however many lands); extra land drop; 6 power for station. Its upkeep asks for a land sacrifice | 89.8 |
| Korvold, Fae-Cursed King | {2}{B}{R}{G} | engine / card-draw | Draws a card for each permanent you sacrifice, lands or not | 71.2 |
| Titania, Protector of Argoth | {3}{G}{G} | payoff / recursion | A 5/3 token whenever a land you control goes to a graveyard from the battlefield: each token is five charge counters. Returns one land on entering | 62.0 |
| Mayhem Devil | {1}{B}{R} | payoff / removal-spot | 1 damage to any target whenever any player sacrifices a permanent | 59.4 |
| Tannuk, Memorial Ensign | {1}{R}{G} | payoff / card-draw | 1 damage to each opponent per landfall; a card on the second each turn. Turns the loop into a kill without Hearthhull | 65.8 |
| Valakut Exploration | {2}{R} | engine / payoff | A card to play per landfall, on an enchantment; cards still exiled at your end step become that much damage to each opponent | 44.2 |
| Will Riker, First in the Field | {3}{R} | engine / ramp | At the beginning of each of your combats the top two land cards of the library enter (tapped only if their own text says so); those lands are sacrificed at your end step if still there. Up to two landfalls and two sacrifices a turn with no card spent; 4 power | 11.8 (of 288) |
| The One Ring **GC** | {4} | card-draw | Card flow in place of the two tutors you took out: each tap adds a burden counter and draws a card per counter (tapped once a turn cycle, from the turn it arrives: 1, then 2, then 3 cards). When it enters after being cast (not when a card puts it onto the battlefield) you gain protection from everything until your next turn. Indestructible. Each of your upkeeps costs 1 life per burden counter; Zuran Orb can offset it at 2 life a land | 11.1 |

### Station bodies (3)

| Card | Cost | Role | Job here | B4 % |
| --- | --- | --- | --- | --- |
| Phyrexian Soulgorger | {3} | utility / threat | 8 power for {3}: one tap takes Hearthhull from 0 to 8+. Its upkeep asks for one creature, then two, then three, so it is there for one or two taps | not listed |
| Bygone Colossus | {9} | utility / threat | Warp {3}, from the hand only: a 9/9 for the turn, so one tap takes Hearthhull from 0 to 8+. Exiled at the next end step and castable from exile later for {9}; or, once it has tapped, Diabolic Intent can sacrifice it, which gives up that later cast | not listed |
| Anticausal Vestige | {6} | utility / card-draw | Warp {4}, from the hand only: 7 charge counters. Each time it leaves the battlefield (the warp exile counts) you draw a card and may then put a permanent card with mana value up to your land count from your hand onto the battlefield tapped (Lumra with six lands; nothing if the hand holds no such card). Castable from exile later for {6} | not listed |

### Tutors (8)

| Card | Cost | Role | Job here | B4 % |
| --- | --- | --- | --- | --- |
| Diabolic Intent | {1}{B} | tutor | Any card for two mana and a sacrificed creature | 5.8 |
| Green Sun's Zenith | {X}{G} | tutor | A green creature onto the battlefield: Sylvan Safekeeper for {1}{G}, Aftermath Analyst for {2}{G} | 26.5 |
| Crop Rotation **GC** | {G} | tutor | Any land at instant speed; its cost is a land sacrifice | 77.2 |
| Worldly Tutor **GC** | {G} | tutor | Any creature to the top, at instant speed | 24.5 |
| Summoner's Pact | {0} | tutor | A green creature for no mana now; {2}{G}{G} at your next upkeep or you lose, so it is for the turn of the kill | not listed |
| Gamble **GC** | {R} | tutor | Any card for {R}, then a random discard; a discarded land or Life from the Loam comes back | 9.1 |
| Elvish Reclaimer | {G} | tutor / utility | {2}, {T}, sacrifice a land: any land, tapped. A repeatable land tutor from turn 2 | 32.2 |
| Finale of Devastation | {X}{G}{G} | tutor | A creature of mana value X or less from the library or the graveyard onto the battlefield | 10.6 |

### Interaction and protection (9)

| Card | Cost | Role | Job here | B4 % |
| --- | --- | --- | --- | --- |
| Assassin's Trophy | {B}{G} | removal-spot | Destroys any permanent an opponent controls, at instant speed | 46.4 |
| Beast Within | {2}{G} | removal-spot | Destroys any permanent at instant speed | 58.1 |
| Force of Vigor | {2}{G}{G} | removal-spot | Two artifacts or enchantments; on an opponent's turn, for no mana by exiling a green card from the hand | 7.8 |
| Tear Asunder | {1}{G} | removal-spot | Exiles an artifact or enchantment; any nonland permanent when kicked | 45.4 |
| Deadly Rollick | {3}{B} | removal-spot | Exiles a creature for no mana while Hearthhull is out | 23.1 |
| Toxic Deluge | {2}{B} | removal-board | Board wipe sized to keep the 6/7 Hearthhull (X up to 6) | 23.6 |
| Veil of Summer | {G} | protection | Your spells cannot be countered that turn; abilities still can | 12.6 |
| Deflecting Swat | {2}{R} | protection | New targets for a spell or ability, for no mana while Hearthhull is out: sends removal aimed at Hearthhull, or a targeted graveyard exile, elsewhere when another legal target exists. Nothing against a sweeper | 26.5 |
| Heroic Intervention | {1}{G} | protection | Hexproof and indestructible for your permanents for a turn: saves the board and the charged Hearthhull from destroy effects and targeted removal, not from a sweeper that exiles or shrinks | 33.3 |

## The cards you asked about

| Card | Call | Why |
|---|---|---|
| Genesis Device | **In** | {2}{G}: a tapped basic on entering; later {3}{G}{G}, {T}, sacrifice it: sacrifice any number of lands and fetch that many, at sorcery speed. Line B has two cards instead of one, and Urza's Saga cannot find it (mana value 3), so it is a card to draw or tutor |
| Will Riker, First in the Field | **In** | At the beginning of each of your combats (once per turn cycle) the top two land cards of the library enter under their own entry rules; you sacrifice them at your end step if they are still there. Up to two landfalls and two land sacrifices a turn with no card spent: 4 life from each opponent at 8+, two more lands in the graveyard for the next mass return, and a 4-power station tap |
| Squandered Resources | **In** | You said on 2026-12-08 it may be considered. It is the only outlet that pays for the next wave (see line A+B's worked example) and one of the four free outlets. |
| Dal R'El, Augment Orphan | **Defer** | Landfall: add {R} or {G}. {3}, sacrifice a land: draw a card. It would be the third landfall-mana card, after Lotus Cobra and Nissa (any colour; Nissa's second landfall each turn also finds an Elf or Elemental). Its green pays the Woodland loop's three green a round, so it is a real fourth engine for line C; its mana cannot be kept, and its outlet costs {3} a land. Tireless Provisioner is ahead of it for the same slot (its Treasure is any colour and can be kept) and is on the bench |
| Nog, Ambitious Cadet | **Defer** | A 2/2 for {B}{G}; {1} makes it a 3/4 that surveils 2 whenever it becomes tapped (a station tap counts); {3} more gives it "play lands from your graveyard" and an extra land drop. Six mana in all for what Icetill Explorer does for four, in a list that holds four cards of that kind and Life from the Loam. Third in line if one of them is cut, after Ramunap Excavator and Wrenn and Six (appendix A) |
| Stable Wormhole | **Reject** | {2}{G}: whenever you attack, a tapped land token. The token is a landfall and a land to sacrifice, but it comes only on a turn you attack (Hearthhull can from 8+; before that the creatures are tapped for station), one a turn, and it is not a card, so no mass return brings it back. Exploration and Azusa give more land entries for less |
| City of Traitors | **Left out** | You said on 2026-12-08 it may be considered. It makes {C}{C}. Hearthhull costs {1}{B}{R}{G}, so only one of the two pays for it and the commander comes out no earlier. It is sacrificed when you play another land: a land sacrifice, and it can tap for its two mana first, with that trigger on the stack. Lands put onto the battlefield by a fetch land, Will Riker or a mass return do not trigger it. Its best case here is beside a "lands from the graveyard" effect: replayed each turn it is two colourless mana and one land sacrifice a turn. Against it: its mana is colourless in a list whose costs are coloured (the Woodland loop alone asks three green a round), in a land slot that then makes no colour. Left out on that comparison. If you want it, it takes Luxury Suite's slot. |

**Named on 2026-12-09** (decided by you that day; shown for the record):

| Card | Call | Why |
|---|---|---|
| The One Ring | **In**, for Demonic Tutor | It had been treated as out since gate 1, so it had no line before. {4} legendary artifact, indestructible: when it enters, if you cast it, you gain protection from everything until your next turn; {T}: add a burden counter, then draw a card per counter (tapped once per turn cycle, from the turn it arrives: 1, then 2, then 3 cards); each of your upkeeps costs 1 life per counter. Card flow in place of two tutors, against the card-draw gap (2.5 of 10 before the swaps, 4.0 after). A Game Changer. Played in 177 of 1,598 bracket-4 decks (11.1%) and in 59 of 103 bracket-5 decks (57.3%). |
| Bygone Colossus | **In**, for Vampiric Tutor | {9} 9/9 artifact creature, warp {3} (from the hand only): cast for three mana of any colour it taps for 9 charge counters (Hearthhull from 0 to 8+ in one tap), is exiled at the next end step and can be cast from exile later for {9}. Only Phyrexian Soulgorger, and Lumra at eight lands, did that before. The gate 1 sweep looked for large creatures by printed cost and missed it; a rescan of alternative costs in these colours (warp, dash, blitz, unearth, evoke, prototype, emerge, spectacle and madness; power 6 or more for four mana or less) found this card, the next and three more, each rejected in appendix A: Shadowgrange Archfiend needs a discard, and Cloudthresher and Spitebellows are sacrificed as they enter. |
| Anticausal Vestige | **In**, for Rotting Regisaur | {6} 7/5, warp {4} (from the hand only): 7 charge counters; each time it leaves the battlefield (the warp exile counts) you draw a card and may then put a permanent card with mana value up to your land count from your hand onto the battlefield tapped (Lumra with six lands; nothing if the hand holds no such card); castable from exile later for {6}. Against Rotting Regisaur it costs one more mana and does not stay; it adds a card, and a permanent when the hand holds one, and has no upkeep discard. My call by a small margin, with no simulation behind it. |
| Demonic Tutor, Vampiric Tutor | **Out** | Your word: ease up on the tutors. Eight tutors stay. What it costs is in the assembly odds under "At a glance" |

## The bench: next in, not in the 99

These are the cards closest to a slot, in the order I would try them. Each names the card it would contest. None changes the list unless you say so (decision 1).

| # | Card | What it does here | Contests |
| --- | --- | --- | --- |
| 1 | Summon: Titan | {3}{G}{G}, a 7/7 Saga creature: 7 charge counters the turn it arrives, mills five, and at your next first main phase returns every land for no mana. The creature tutors find it. Against it: the return comes a turn late, in plain sight, and removal before that chapter triggers stops it | Will of the Sultai (a return held in hand for {4}{G}, with a second mode) or Anticausal Vestige (7 counters for four mana, with a card and, when the hand holds one, a permanent; no return) |
| 2 | Gerrard's Hourglass Pendant | {1} artifact with flash; {4}, {T}, exile it: every land (and artifact, creature, enchantment) that went from the battlefield to your graveyard this turn returns tapped, at instant speed. A mass return that Urza's Saga finds, so the Saga supplies either half of line A, and it needs no green. It returns only that turn's lands, so line A is 4L with it (lethal at 10 lands) where Will of the Sultai also returns the older ones | Will of the Sultai |
| 3 | Oracle of Mul Daya | {3}{G}: an extra land drop, and lands may be played off the top of the library, which is a card each time the top card is a land (39 of 99). The most played bracket-4 card the list leaves out (1,172 of 1,598 bracket-4 decks (73.3%)) | Wayward Swordtooth (the extra drop for {2}{G} on a 5-power station body; no card flow) |
| 4 | Exploration Broodship | {G} Spacecraft: an extra land drop once it holds three charge counters; at eight, once each of your turns, it casts a permanent card from the graveyard for that card's cost and a land sacrifice. Its counters come from the same taps Hearthhull needs, so it is at its best in the turns before Hearthhull is out. The second most played bracket-4 card the list leaves out (1,125 of 1,598 bracket-4 decks (70.4%)) | Azusa (two extra drops for {2}{G}, with no charge needed) |
| 5 | Lithatog | {1}{R}{G} 1/2: "Sacrifice a land: +1/+1 until end of turn". A fifth free outlet, with no target needed, on a creature that Green Sun's Zenith, Summoner's Pact, Worldly Tutor and Finale of Devastation find, and its own power grows for a station tap | Deathrite Shaman or Evendo Brushrazer (a one-land-a-turn outlet that makes {R}{R} and turns sacrifices into cards) |
| 6 | Pitiless Carnage | {3}{B} sorcery, or plot it for {1}{B}{B} and cast it free on a later turn: sacrifice any number of permanents, draw that many. A one-shot outlet for line B's second wave or line A's first, that draws a card per land. Two cards do the same: Reprocess ({2}{B}{B}; artifacts, creatures and lands only; no plot) and God-Eternal Bontu ({3}{B}{B}), which does it on entering, stays as a 5-power station body and is found by Worldly Tutor and Finale of Devastation. Carnage is first for its plot; Bontu second | Will of the Sultai or Anticausal Vestige |
| 7 | Cabaretti Courtyard | A second Riveteers Overlook: sacrifices itself on entering for a tapped basic Mountain or Forest. In a mass return it counts twice (its own sacrifice, then the basic). The cost is one more land that gives no mana the turn it is played; the list has 8 of those. Maestros Theater is the same for Swamp or Mountain, with five basics to find against eight | Luxury Suite (black has 21 sources against 13 needed, and the Courtyard's basic gives the red back) |
| 8 | Retreat to Hagra | {2}{B} enchantment: each landfall, each opponent loses 1 life and you gain 1. A third card that ends the Woodland loop without Hearthhull, after Tannuk and Mayhem Devil; it is on a permanent type that survives creature removal, and its life loss is not stopped by damage prevention. Once per land entering, on any turn | A protection slot (Heroic Intervention) |
| 9 | Tireless Provisioner | {2}{G} 3/2: a Treasure (or Food) per landfall. Third landfall-mana card, fourth engine for line C, and the mana can be kept. It is also the token maker of the Clock of Omens loop | Deathrite Shaman |
| 10 | Soul of Windgrace | {1}{B}{R}{G} 5/4: when it enters and when it attacks, a land card from any graveyard enters tapped under your control; it discards lands for a card, life or indestructible. Five charge counters and a land in one card | Anticausal Vestige |
| 11 | Rotting Regisaur, Hunted Horror, Cosmic Larva, Lupine Prototype | Station bodies: 7 power for {2}{B} that stays and discards a card at each of your upkeeps, once per turn cycle (in the list until 2026-12-09, when Anticausal Vestige took its slot), 7 power for {B}{B} (an opponent gets two 3/3s), 7 power for {1}{R}{R} (at each of your upkeeps, once per turn cycle, two land sacrifices or it dies: a cost before 8+, 4 life from each opponent a turn after), 5 power for {2} (no drawback for station; it does nothing else) | Anticausal Vestige or Phyrexian Soulgorger, if the goldfish shows 8+ arriving late |
| 12 | Tiller Engine, Amulet of Vigor | A third way to tap lands the turn they arrive, for two mana (a 1/3 artifact creature) or one (an artifact Urza's Saga finds). The lands still enter tapped and a trigger untaps them (Tiller Engine may tap an opponent's permanent instead), where Spelunking and Horizon Explorer make them enter untapped. Each adds Woodland-loop variants and makes Scapeshift's lands tap at once | A ramp slot (Farseek) |
| 13 | Mirrorpool | A land: enters tapped, makes {C}. {2}{C}, {T}, sacrifice it: copy an instant or sorcery you control; {4}{C}, {T}, sacrifice it: a token copy of a creature you control. Each use is a land sacrifice. Copying Splendid Reclamation with a free outlet and Spelunking or Horizon Explorer out is a loop made of cards in the list (four Commander Spellbook variants): with the Reclamation on the stack, sacrifice every other land and copy it; the copy returns every land untapped, Mirrorpool included; repeat. Each round needs a colourless mana from another land (Strip Mine, Command Beacon or Urza's Saga). Five more variants copy Lumra. A copy of Scapeshift is line B with no outlet: with ten lands, 1 + 9 + 9 sacrifices, 38 from each opponent, for seven mana from the other nine lands | A utility land (Command Beacon or Strip Mine) |
| 14 | Valakut, the Molten Pinnacle | Enters tapped. 3 damage to any target for each Mountain entering while five other Mountains are out. The list has six Mountain-typed lands, so a Scapeshift or a mass return that brings Valakut and those six deals 18; with Dryad of the Ilysian Grove every land counts. A kill piece that does not need Hearthhull; 18 is short of a table by itself | A utility land, after Mirrorpool |
| 15 | Sylvan Library | {1}{G} enchantment: card selection every turn and extra cards for 4 life each. The strongest plain card-flow card after The One Ring, against the card-draw gap (4.0 of 10) | An interaction slot |

## A. Considered and left out

**Out by your word:** the original dual lands, Ancient Tomb, Gaea's Cradle, Chrome Mox, Mox Diamond, Mana Vault, Grim Monolith, Mox Opal, Lion's Eye Diamond, Phyrexian Dreadnought; Demonic Tutor and Vampiric Tutor (2026-12-09: ease up on the tutors; The One Ring, out until that day, is now in); symmetric mass land sacrifice (Wildfire, Death Cloud, Pox, Tectonic Break, Planetary Annihilation); wins that are not land-based (Underworld Breach, Dualcaster Mage lines); land denial beyond single-target answers.

"Bench" means the card is in the bench table above. The classes follow the gate 1 card sweep, so every outlet, mass sacrifice and land-recursion card it found has a line here.

### Sacrifice outlets

| Cards | Call | Why |
|---|---|---|
| Lithatog | Bench 5 |  |
| Greater Gargadon | Defer | "Sacrifice an artifact, creature or land: remove a time counter", only while it is suspended. Within one wave it takes every land (the activations go on the stack before the first resolves). Between two waves split by a sorcery the counters come off, so the second wave works only if a time counter is left: not a reliable outlet for line A |
| Dark Heart of the Wood | Defer | {B}{G} enchantment: "Sacrifice a Forest: gain 3 life", free and with no target. Forests only: eight of the list's lands (five basics, Stomping Ground, Overgrown Tomb, Ziatora's Proving Ground), every land with Yavimaya or the Dryad out. Behind Lithatog |
| Fortitude, Elven Palisade, Horror of Horrors, Marsh Lurker, Rootwater Alligator, Akki Avalanchers, Fault Riders, Torpid Moloch, Ib Halfheart, Aggressive Mining | Reject | Free outlets with a limit: Forests, Swamps or Mountains only, a target that must be there (an enchanted, attacking or black creature), once a turn (Aggressive Mining, which also stops land plays), or lands in twos and threes |
| Spitting Spider | Reject | Free and takes any land, but each activation deals 1 damage to each creature with flying. The damage waits on the stack, so one wave of any size drains in full; once seven activations have resolved in a turn, Hearthhull (7 toughness) is dead, and a second wave after a mass return has no drain |
| Glacial Crevasses, Sunstone | Reject | Snow lands only; the list has none |
| Army Ants, Keldon Arsonist | Reject | Their effect destroys a land: repeatable land denial |
| Hammer of Purphoros, Grabby Giant, Seismic Monstrosaur, Slagdrill Scrapper, Akki Scrapchomper, Marwyn, the Clearcutter, Redrock Sentinel, Arcane Spyglass, She-Hulk, Ripchain Razorkin, Destructive Digger, Squirrel Wrangler, Goblin Razerunners, Sustenance, Agent of Shauku, Gruul Guildmage, Dwarven Armory, Magma Vein, Mire Shade, Fungus Elemental, Foratog, Village Elder, Tel-Jilad Lifebreather, Uktabi Wildcats, Blighted Shaman, Valleymaker, Heartwood Giant, Goblin Clearcutter, Bog Glider, Wand of the Elements, Excavator, Infernal Tribute, Claws of Gix, Tavern Scoundrel, Ragamuffyn, Sprouting Goblin | Reject | One land per activation, for mana or a tap. Hearthhull's own ability is already that, at {1} for two cards and a land drop; the kill lines need an outlet that takes every land for nothing |
| Scavenger's Talent | Reject | Its sacrifice (level 3) takes three nonland permanents: not a land outlet |
| Jarad, Earthquake Dragon, World Breaker, Akuta, Whiteout, Coffin Puppets | Reject | Their land sacrifice works only while the card is in the graveyard, to bring it back |
| Braids, Arisen Nightmare | Defer | {1}{B}{B} 3/3. At your end step (once per turn cycle) you may sacrifice a land; each opponent may then sacrifice a land of their own, and one who does not loses 2 life and you draw a card. One land sacrifice a turn (a drain at 8+ like any other), with a card for you from each opponent who keeps their land; each opponent chooses, so it is not land denial. It comes at the end step, after the main phase a kill line runs in. Played in 1,045 of 1,598 bracket-4 decks (65.4%) |
| Vraska, Golgari Queen | Defer | {2}{B}{G} planeswalker. +2: sacrifice another permanent, gain 1 and draw. One land sacrifice and a card each turn, with removal on −3. Behind Braids for the same job |
| Morkrut Necropod, Lesser Gargadon, West Wind Avatar, Infernal Denizen, Gargantuan Gorilla, Bog Elemental, Lithophage, Custody Battle, Eumidian Wastewaker, Spiked Ripsaw, Saw | Reject | A land sacrifice tied to an upkeep, to entering or to combat (an attack; a block too for the Necropod and Lesser Gargadon): one or two lands a turn at a moment the card sets, not when a kill line wants them. The Wastewaker draws a card for each land card it puts into a graveyard that way, once per attack |
| Lich's Tomb | Reject | It sacrifices a permanent for each life you lose: the opponents decide when, and it takes nonlands too |
| Souls of the Lost | Defer | See station bodies below |
| Territorial Dispute | Reject | "Players can't play lands": symmetric land denial |

### Mass sacrifice by you alone

| Cards | Call | Why |
|---|---|---|
| Pitiless Carnage, Reprocess, God-Eternal Bontu | Bench 6 |  |
| Rain of Filth | Defer | {B} instant: until end of turn your lands have "Sacrifice this land: add {B}". A one-shot Squandered Resources for one mana: it covers one wave (lands that arrive later that turn do not have the ability), makes only black, and pays for a return only if green was floated first. Behind Pitiless Carnage, which draws |
| Mana Seism | Defer | {1}{R} sorcery: sacrifice any number of lands, add that much {C}. The same one wave, colourless |
| Forbidden Ritual | Reject | {2}{B}{B} sorcery: sacrifice nontoken permanents one after another; each makes one opponent lose 2 unless they sacrifice or discard. A one-shot outlet at four mana that draws nothing |
| Nahiri's Lithoforming | Reject | {X}{R}{R}: sacrifice X lands, draw X, play X more lands this turn (they enter tapped). A mass sacrifice that draws, which is why the upgrade guides in the research name it, but it pays one mana per land where the outlets pay none: eight lands sacrifice six |
| Devastating Summons | Defer | {R} sorcery: sacrifice X lands, two X/X tokens. With four lands it is 8 charge counters over two taps the same turn, at the price of the four lands. A station card for a hand that already holds a mass return |
| Hew the Entwood | Defer | {3}{R}{R}: sacrifice any number of lands, then the lands and artifacts among that many cards off the top enter. A weaker Scapeshift: by the land count, about four lands in ten come back. |
| Tectonic Split, Overlaid Terrain | Reject | Enchantments that sacrifice half or all of your lands once, then make your lands tap for three or two mana: six and four mana for one wave that draws nothing |
| Famished Worldsire | Reject | {5}{G}{G}{G} 0/0 with ward {3}: as it enters it devours any number of lands for three +1/+1 counters each, then puts onto the battlefield tapped every land among the top X cards of the library, X being its power. A mass sacrifice, a station body of that size and a refill in one card. Eight mana is why it is out: Scapeshift does the sacrifice and a full refill for four |
| Gaea's Balance, Planar Engineering, Landslide, Wood Elemental, Firecat Blitz, Shimatsu the Bloodcloaked, Copper-Leaf Angel | Reject | A fixed number of lands, Mountains or Forests only, or a body that only grows |

### One land sacrificed for an effect

| Cards | Call | Why |
|---|---|---|
| Entish Restoration, Roiling Regrowth, Cycle of Renewal | Defer | Instants at {2}{G} that sacrifice a land for two tapped basics (three for Entish Restoration with a 4-power creature out). Harrow is the one kept because its two lands enter untapped: one mana net. Entish Restoration is first in if a second is wanted |
| Springbloom Druid, Larval Scoutlander, Cultivate | Reject | The Druid (a 1/1 the creature tutors find) and the Scoutlander (a Spacecraft; its own station is optional) each sacrifice a land as they enter for two tapped basics: one sacrifice, once, at sorcery speed, where Harrow is an instant and its lands enter untapped. Cultivate sacrifices nothing |
| Constant Mists | Defer | {1}{G} instant fog with buyback: sacrifice a land. A land sacrifice at instant speed for two mana each time, and a fog. First in if the table is combat-heavy |
| Edge of Autumn, Renewal, Highway Robbery, Merciless Resolve, Dredge, Witherbloom Charm, Excavating Anurid, Tenured Tethermage, Harvester Troll | Reject | One land, once, for a card or two, a basic, two mana tokens or counters |
| Shard Volley, Magma Rift, Fireblast, Mine Collapse, Thunderclap, Crash, Pulverize, Downhill Charge, Mogg Alarm, Lava Dart, Redcap Melee, Falling Timber, Bog Down, Magma Burst, Betrayal of Flesh, Torrent of Stone | Reject | Removal, burn or tricks that cost a land or two, once: none is a repeatable outlet, and as removal each answers less than Assassin's Trophy or Beast Within, which the list holds |
| Raze, Dwarven Landslide | Reject | Land destruction |
| Scythe Tiger, Rogue Elephant, Plant Elemental, Primeval Force, Rathi Dragon, Mold Demon, Foul Spirit, Goblin Firebug, Phyrexian War Beast, Skirk Volcanist, Skizzik Surger, Molten Man, Alpine Guide, The First Eruption, The Naked Time | Reject | A body or Saga that costs lands once, with no further use for the sacrifice (Rogue Elephant is a 3/3 and Scythe Tiger a 3/2 for {G}: short of a station body) |

### Land recursion

The list holds four "play lands from your graveyard" cards (Crucible of Worlds, Icetill Explorer, Mole Man, Walk-In Closet), Life from the Loam, four mass returns, Titania and Dakmor Salvage.

| Cards | Call | Why |
|---|---|---|
| Summon: Titan, Gerrard's Hourglass Pendant, Soul of Windgrace | Bench 1, 2 and 10 |  |
| Ramunap Excavator | Defer | The same effect as Mole Man at the same cost, on a 2/3 where Mole Man is a 1/1 that makes a 1/1 per landfall (station taps, fodder for Diabolic Intent). First in if one of the four is cut. Played in 1,026 of 1,598 bracket-4 decks (64.2%) |
| Szarel, Genesis Shepherd | Defer | {2}{B}{R}{G} 2/5 flier: lands from the graveyard, and whenever you sacrifice another nontoken permanent on your turn it puts +1/+1 counters equal to its power on another creature. Each land sacrifice so adds two power to a station body: a fifth "lands from the graveyard" card that also charges Hearthhull, at five mana. Behind Ramunap Excavator on cost. Played in 972 of 1,598 bracket-4 decks (60.8%) |
| Conduit of Worlds, Zask | Reject | The same effect at four and five mana. The Conduit also casts one nonland permanent from the graveyard on a turn you cast nothing else; Zask's other text is for Insects |
| Ancient Greenwarden, Perennial Behemoth | Reject | The same effect at six and five mana. The Greenwarden also makes each landfall trigger happen twice and is a piece of the Clock of Omens loop; the Behemoth can come back from the graveyard for one turn for {G}{G} |
| Wrenn and Six | Defer | {R}{G} planeswalker: +1 returns one land card to the hand each turn, on a type that creature removal misses. The four kept let every land drop come from the graveyard. Second in line if one of them is cut, after Ramunap Excavator |
| Scaretiller | Defer | {4} 1/4 artifact creature: whenever it becomes tapped (a station tap counts) a land returns from the graveyard tapped, or one enters from the hand. One land a turn with no land drop used, the turn it arrives. |
| Undergrowth Recon | Defer | {1}{G}{G} enchantment: each upkeep (once per turn cycle) a land returns to the battlefield tapped, without a land drop. Slower than the four kept; beside Wrenn and Six |
| Titania, Nature's Force | Reject | Six mana. It plays only Forest cards from the graveyard: eight of the list's lands, since Yavimaya and the Dryad change lands on the battlefield, not cards in the graveyard. Its 5/3 per Forest entering is every land with one of those two out |
| World Shaper | Defer | {3}{G} 3/3: when it dies, every land card returns tapped. A fifth mass return, on a creature the tutors find, that must die first: the list kills it with Diabolic Intent, Korvold's trigger, Phyrexian Soulgorger's upkeep or Toxic Deluge, none of them at instant speed. Behind the four mass returns kept and Summon: Titan |
| Hedge Shredder | Defer | {2}{G}{G} Vehicle: land cards put into your graveyard from the library enter the battlefield tapped instead of staying there. With the list's mill (Icetill Explorer, the Analyst, Lumra, the dredge cards) that is ramp and landfalls, but those lands are then not in the graveyard for a mass return. Behind the extra-drop cards kept |
| Erinis, Deeproot Wayfinder, Carnivorous Cultivator, Six | Reject | Each returns one land when it attacks or deals combat damage; before 8+ this list taps its creatures for station. Six also lets nonland permanents be cast from the graveyard for a discarded land, a different engine. |
| Worldsoul's Rage | Reject | {X}{R}{G}: X damage and up to X lands from hand or graveyard. Two mana more than the number of lands, where Splendid Reclamation returns all for four |
| Vengeful Regrowth, The Mending of Dominaria, Lord Windgrace, Pull Through the Weft, Waking the Trolls, Molderhulk, Riveteers Confluence | Reject | One to three lands, or all of them two turns late, for five mana or more |
| Yawgmoth's Will, Gaea's Will, Magus of the Will, Yawgmoth's Agenda | Reject | Lands and spells from the graveyard, limited by land drops, where a mass return brings every land; the first three last one turn, the Agenda stays but allows one spell a turn. Their best use here is recasting Scapeshift, and each exiles what would reach the graveyard while it applies |
| Petrified Field | Defer | A colourless land that sacrifices itself to return a land to the hand: a second Glacial Chasm or Shifting Woodland when one is lost. Behind the utility lands kept |
| Restore, Blossoming Tortoise, Grapple with the Past, Tilling Treefolk, Cartographer, Eccentric Farmer, Pothole Mole, Stoic Builder, Temporal Conqueror, Quarry Beetle, Harvest Wurm, Groundskeeper, Marwyn, the Preserver, Floral Evoker, Tato Farmer, Turntimber Sower, Dread Tiller, Witherbloom Command, Wreck and Rebuild, Circle of the Land Druid, Glowspore Shaman, Pulse of Murasa, The Binding of the Titans, Druidic Ritual, Crop Sigil, Roots of Wisdom, Primal Witchstalker, Grim Discovery, Say Its Name, Sudden Reclamation, Mikey & Mona, Altanak, Realmbreaker, Wrenn and Realmbreaker, Virtue of Strength, Boseiju Reaches Skyward | Reject | One or two lands, once or at a cost each time; Life from the Loam returns three for two mana and comes back by itself |
| Eternal Witness, Regrowth, Bala Ged Recovery and the other 19 "return any card" cards; the ten "mill, then take a land" cards | Reject | One card back, or one land from a mill. The tutors find a second copy faster than these return the first |

### Lands that sacrifice themselves

You asked at gate 2 why they would be left out. They are not: 13 of the 39 lands sacrifice themselves (the six fetch lands, Fabled Passage, Riveteers Overlook, Nurturing Peatland, Strip Mine, Command Beacon, Urza's Saga after its third chapter, and Glacial Chasm when its upkeep goes unpaid), and Lotus Field and Glacial Chasm sacrifice other lands as they enter. What is left out:

| Cards | Call | Why |
|---|---|---|
| Cabaretti Courtyard, Maestros Theater | Bench 7 | They sacrifice themselves on entering, with no tap, so a mass return triggers them again. That is what separates them from the next row |
| Evolving Wilds, Terramorphic Expanse | Defer | They need {T}: a mass return brings them back tapped and idle, and the basic they find enters tapped. Behind the six fetch lands and Fabled Passage. |
| Misty Rainforest, Polluted Delta, Scalding Tarn, Arid Mesa | Defer | Each finds one of the list's three basic types: three of its four typed lands (Ziatora's Proving Ground tapped, a shock land untapped for 2 life) and that type's basics. Six fetch lands are in. A seventh would replace a land that makes mana alone, and a fetch land that a mass return brings back is tapped, cannot be cracked and gives Squandered Resources nothing. First in if the goldfish shows coloured sources to spare |
| Wasteland | Defer | A second Strip Mine: a single-target answer to a utility land, which you allowed. One is enough, and it would be a fifth land that makes only colourless mana |
| Other utility lands |  | See the manabase audit (appendix F) |

### Untap pieces and animated lands (named at gate 1 for this gate)

| Cards | Call | Why |
|---|---|---|
| Voltaic Key, Manifold Key | Defer | {1} artifacts: {1}, {T}: untap Hearthhull for a second "draw two, extra land drop" each turn, at two mana for that second use; each use is also a land sacrifice. Urza's Saga finds either. Without Hearthhull at 2+ they untap Sol Ring or The One Ring (a second tap that turn, for one card more than the first), and Manifold Key can make a creature unblockable for {3} |
| Tezzeret, Cruel Captain | Defer | {3} planeswalker: untaps Hearthhull each turn for no mana, and its −3 finds Zuran Orb, Sol Ring or Gerrard's Hourglass Pendant. Without Hearthhull its 0 untaps a station body, Sol Ring or The One Ring. Ahead of the Keys |
| Clock of Omens, Ancient Greenwarden, Roaming Throne | Reject | The Clock of Omens loop: see "How it wins" |
| Kormus Bell, Living Lands | Reject | They make Swamps (the Bell) or Forests (Living Lands) 1/1 creatures, for every player: station taps of 1 each. With Yavimaya out, Living Lands does that to every land on the table, and one small sweeper then destroys them all: mass land destruction, against your rule, and your own lands go with it. The Bell reaches only Swamps here, three or four lands |
| Dark Depths | Defer | With Shifting Woodland in the list it needs one slot, not two: Woodland copies Dark Depths from the graveyard with no ice counters and is sacrificed (a land sacrifice) for Marit Lage, a 20/20 flier with indestructible. One station tap of it takes Hearthhull from 0 to 8+; as an attacker it needs two hits per opponent, and exile, a bounce or a forced sacrifice answers it. Against it: Dark Depths must be in the graveyard with four card types there, and the slot is a land that makes no mana. Behind Mirrorpool and Valakut for a utility-land slot. Thespian's Stage, the usual second piece, is not needed |

### Station bodies

| Cards | Call | Why |
|---|---|---|
| Rotting Regisaur, Hunted Horror, Cosmic Larva, Lupine Prototype | Bench 11 |  |
| Shadowgrange Archfiend, Cloudthresher, Spitebellows | Reject | The other three hits of the alternative-cost rescan of 2026-12-09. The Archfiend is an 8/4 for madness {2}{B} and 8 life (0 to 8+ in one tap, and it stays), but only when it is discarded: the list's only discards are Gamble's random one and the cleanup step with eight cards in hand. Cloudthresher (7/7, evoke {2}{G}{G}) and Spitebellows (6/1, evoke {1}{R}{R}) are sacrificed as they enter, before station's sorcery-speed tap |
| Baloth Prime | Defer | {3}{G} 10/10 that enters tapped with six stun counters; each land you sacrifice makes a tapped 4/4 and untaps it, which removes a stun counter instead. After six land sacrifices the seventh untaps it: on a wave turn it is an untapped 10-power station body the same turn, with a tapped 4/4 per land; before a wave it sits tapped |
| Tifa Lockhart, Mightform Harmonizer, Zektar Shrine Expedition, Sandman, Uurg, Spawn of Turg, Souls of the Lost | Defer | Power that depends on the turn. Tifa ({1}{G} 1/2) doubles her power per landfall; the Harmonizer ({2}{G}{G} 4/4, or {2}{G} for one turn by warp) doubles a creature's power per landfall; the Expedition makes a 7/1 for a turn after three landfalls; Sandman's power is your land count, Uurg's the land cards in your graveyard, and Souls of the Lost's ({1}{B}) the permanent cards there. Each is large on a turn with landfalls or a full graveyard and small otherwise; the bodies kept have their power printed. First of these: Souls of the Lost, two mana for 8 or more power once a wave is in the graveyard |
| Evolution Sage, Jefferies Tube | Defer | Charge counters without a creature: the Sage proliferates per landfall (one counter each, once Hearthhull has one), the Tube adds two for {2} a turn. Slow alone; first in if bodies keep dying before they tap |
| Zell Dincht | Defer | {2}{R} 0/3 with an extra land drop and +1/+0 per land you control: an extra-drop card that is a station body from the fourth land on; it returns a land to the hand at each of your end steps. Behind Wayward Swordtooth, whose 5 power needs no lands |
| Scute Swarm, Scouring Swarm, Mazirek, Rampaging Baloths, Omnath, Locus of Rage, Avenger of Zendikar | Reject | Tokens or counters for a combat plan. Scute Swarm's are 1/1s, Scouring Swarm's arrive tapped, Mazirek only grows what is there, and the other three cost six or seven mana. Omnath's Elementals also deal 3 damage to any target as they die (Titania's tokens are Elementals too); seven mana keeps it out |

### Kill pieces without Hearthhull (Tannuk's job)

| Cards | Call | Why |
|---|---|---|
| Retreat to Hagra | Bench 8 |  |
| Sabotender | Defer | {1}{R} 2/1: 1 damage to each opponent per landfall, Tannuk's trigger for two mana. Behind the Retreat, which is an enchantment and causes life loss |
| Koth, the Geomancer, Captain Michael Burnham, Tunneling Geopede | Defer | {2}{R} creatures with Tannuk's trigger (1 damage to each opponent per landfall) and without its card on the second landfall; Koth adds {R} when the land is a Mountain. Further copies of Tannuk, behind the Retreat and the Sabotender. |
| Spitfire Lagac, Ob Nixilis, the Fallen, Iridescent Vinelasher | Defer | The same trigger at four mana (the Lagac), or against one player at a time: Ob Nixilis ({3}{B}{B}) takes 3 life from a player per landfall, the Vinelasher ({B}) deals 1 to an opponent |
| Scrib Nibblers | Defer | {2}{B} 1/1: taps to exile the top card of a player's library and untaps on each landfall. With the Woodland loop it exiles the opponents' libraries, a slower finish than damage (each loses at their next draw) |
| Shadow of the Goblin | Defer | {1}{R} enchantment: 1 damage to each opponent whenever you play a land or cast a spell from anywhere but your hand. Lands played from the graveyard count; lands a return puts onto the battlefield are not played, so it does not end the Woodland loop. It also discards and draws at each first main phase |
| Valakut, the Molten Pinnacle | Bench 14 |  |

### Mana, interaction and the rest

| Cards | Call | Why |
|---|---|---|
| Llanowar Elves, Elvish Mystic, Fyndhorn Elves, Elves of Deep Shadow, Ignoble Hierarch, Delighted Halfling | Defer | The bracket-4 standard asks for the one-mana mana creatures. This list ramps with land drops, which also feed the drain; each of these adds at most one charge counter. Birds of Paradise, Deathrite Shaman and Orcish Lumberjack are the turn-1 mana kept. A stated departure from the standard |
| Arcane Signet, Lotus Petal, Skyshroud Claim, Expedition Map | Reject | Mana that is not a land; two Forests for four mana; a land to the hand for three mana in all, where Crop Rotation puts it onto the battlefield for one and Elvish Reclaimer repeats it |
| Burgeoning | Defer | {G} enchantment: a land from the hand each time an opponent plays one (three times a turn cycle when each opponent plays one land). It empties a hand of lands fast, but those lands come from the hand, and this list keeps its spare lands in the graveyard |
| Pyroblast, Red Elemental Blast, Tibalt's Trickery, Snuff Out, Infernal Grasp, Putrefy, Chaos Warp, Rakdos Charm, Binding the Old Gods, Blasphemous Act | Defer | More interaction. Each would take a slot from the plan. Of the nine kept, eight are instants, three of them free; Toxic Deluge is the one sweeper because X up to 6 spares the 6/7 Hearthhull, which Blasphemous Act kills |
| Quirion Ranger, Horn of Greed | Reject | The Ranger returns a Forest to the hand to untap a creature: neither a sacrifice nor a landfall by itself. Horn of Greed draws a card for whoever plays a land, opponents included |
| Beseech the Mirror, Entomb | Defer | Tutors. Beseech ({1}{B}{B}{B}) finds any card and, bargained, casts it for nothing at mana value four or less; Entomb ({B}) puts any card into the graveyard (a land, Life from the Loam, the Analyst). With Demonic Tutor and Vampiric Tutor out by your word, to ease up on the tutors, neither takes a slot. |

## B. EDHREC diff

Data: EDHREC's Hearthhull pages as fetched for the gate 1 research on 2026-12-08, in two views: bracket 4 (1,598 decks) and all decks (35,629 decks). This compares the list with that saved snapshot. The closing diff the review rules ask for, from a fetch made after the 99 is drafted, is pending (appendix H).

The table holds every card not in the list that is at 40% or more in the bracket-4 view (25 cards), in the top 10 of one of the twelve bracket-4 category tables (New Cards, Top Cards, High Lift Cards, Creatures, Instants, Sorceries, Utility Artifacts, Enchantments, Planeswalkers, Utility Lands, Mana Artifacts, Lands), or at 40% or more in the all-decks view: 73 cards. Six more hits are out by your word and have no line: Chrome Mox, Mana Vault, Mox Diamond, Planetary Annihilation, and Demonic Tutor and Vampiric Tutor (taken out on 2026-12-09). Of the all-decks top 30, the list holds 20.

A bench card reads "Defer" with its bench number. A dash under "All decks %" means under 40% there, or in none of that view's tables. EDHREC measures 13 of the rows against fewer than 35,629 decks in the all-decks view: 35,613 (Exploration Broodship, Vernal Fen, Eumidian Hatchery, Baloth Prime, Scouring Swarm, Festering Thicket, Eumidian Wastewaker), 35,582 (Famished Worldsire), 35,423 (Larval Scoutlander), 28,025 (Tectonic Split), 5,873 (Dal R'El), 5,255 (Nog) and 5,065 (Stable Wormhole). Sorted by bracket-4 share.

| Card | B4 % | All decks % | Call | Reason, or where it is |
|---|---|---|---|---|
| Oracle of Mul Daya | 73.3 | 82.1 | Defer | Bench 3 |
| Exploration Broodship | 70.4 | 83.3 | Defer | Bench 4 |
| Braids, Arisen Nightmare | 65.4 | 76.9 | Defer | Appendix A, sacrifice outlets |
| Ramunap Excavator | 64.2 | 59.3 | Defer | Appendix A, land recursion |
| Tireless Provisioner | 62.4 | 50.9 | Defer | Bench 9 |
| Szarel, Genesis Shepherd | 60.8 | 78.4 | Defer | Appendix A, land recursion |
| Cinder Glade | 57.6 | 74.5 | Defer | Appendix F |
| Scute Swarm | 54.1 | 52.1 | Reject | Appendix A, station bodies |
| Vernal Fen | 53.1 | 71.5 | Defer | Appendix F |
| Smoldering Marsh | 51.2 | 70.9 | Defer | Appendix F |
| Blasphemous Act | 50.9 | 71.8 | Defer | Appendix A, mana, interaction and the rest: it kills the 6/7 Hearthhull, which Toxic Deluge spares |
| Worldsoul's Rage | 47.8 | 67.9 | Reject | Appendix A, land recursion |
| Eumidian Hatchery | 47.0 | 65.8 | Defer | Appendix F |
| Moraug, Fury of Akoum | 45.1 | 63.1 | Defer | {4}{R}{R} 6/6. Each landfall in a main phase of yours adds a combat phase, and each of your combats untaps your creatures: Hearthhull, a creature at 8+, gets one more "draw two" per land (at {1} and a land each), and tapped station bodies come back. Six mana; behind the Keys and Tezzeret, which untap Hearthhull from two counters on, for one and three mana |
| Roiling Regrowth | 45.1 | 67.4 | Defer | Appendix A, one land sacrificed for an effect |
| Omnath, Locus of Rage | 44.4 | 65.8 | Reject | Appendix A, station bodies |
| Conduit of Worlds | 43.6 | 43.9 | Reject | Appendix A, land recursion |
| Famished Worldsire | 42.6 (of 1,596) | - | Reject | Appendix A, mass sacrifice by you alone: a mass sacrifice, a station body and a refill in one card, at eight mana |
| Ancient Greenwarden | 42.1 | - | Reject | Appendix A, land recursion; a piece of the Clock of Omens loop |
| Arcane Signet | 42.1 | 52.0 | Reject | Mana that is not a land: it feeds neither the drain nor the landfall cards |
| Terramorphic Expanse | 41.9 | 65.4 | Defer | Appendix A, lands that sacrifice themselves |
| Cabaretti Courtyard | 40.9 | 63.0 | Defer | Bench 7 |
| Evolving Wilds | 40.9 | 64.7 | Defer | Appendix A, lands that sacrifice themselves |
| Cultivate | 40.8 | 59.6 | Reject | Appendix A, one land sacrificed for an effect |
| Rampaging Baloths | 40.1 | 63.2 | Reject | Appendix A, station bodies |
| Maestros Theater | 39.2 | 60.9 | Defer | Bench, with Cabaretti Courtyard |
| Karplusan Forest | 38.9 | 55.3 | Defer | Appendix F |
| Llanowar Wastes | 37.5 | 55.3 | Defer | Appendix F |
| Baloth Prime | 37.3 | 63.5 | Defer | Appendix A, station bodies |
| Constant Mists | 36.8 | - | Defer | Appendix A, one land sacrificed for an effect |
| Amulet of Vigor | 36.4 | - | Defer | Bench, with Tiller Engine |
| Springbloom Druid | 34.7 | 60.2 | Reject | Appendix A, one land sacrificed for an effect |
| Sulfurous Springs | 33.7 | 52.3 | Defer | Appendix F |
| Augur of Autumn | 33.5 | 51.8 | Defer | {1}{G}{G} 2/3: lands may be played off the top of the library. The Oracle's card flow without its extra land drop, for one mana less; behind the Oracle |
| Putrefy | 32.6 | 55.7 | Defer | Appendix A, mana, interaction and the rest |
| Mazirek, Kraul Death Priest | 31.9 | 55.8 | Reject | Appendix A, station bodies |
| Nahiri's Lithoforming | 31.4 | - | Reject | Appendix A, mass sacrifice by you alone |
| Escape Tunnel | 30.9 | 54.6 | Defer | Appendix F |
| Scouring Swarm | 29.7 | 52.9 | Reject | Appendix A, station bodies |
| Skyshroud Claim | 29.2 | 44.4 | Reject | Appendix A, mana, interaction and the rest |
| Infernal Grasp | 28.8 | 50.4 | Defer | Appendix A, mana, interaction and the rest |
| Sheltered Thicket | 28.0 | 48.7 | Reject | Appendix F |
| Burgeoning | 27.8 | - | Defer | Appendix A, mana, interaction and the rest |
| Festering Thicket | 27.2 | 49.3 | Reject | Appendix F |
| Twilight Mire | 26.9 | 47.3 | Defer | Appendix F |
| Rakdos Charm | 26.5 | 49.4 | Defer | Appendix A, mana, interaction and the rest |
| Soul of Windgrace | 26.0 | 50.1 | Defer | Bench 10 |
| Canyon Slough | 24.8 | 45.8 | Reject | Appendix F |
| God-Eternal Bontu | 24.5 | 41.7 | Defer | Bench, with Pitiless Carnage |
| Lord Windgrace | 23.9 | - | Reject | Appendix A, land recursion |
| Mountain Valley | 23.6 | 44.1 | Defer | Appendix F |
| Myriad Landscape | 23.0 | 43.7 | Reject | Appendix F |
| Rocky Tar Pit | 22.0 | 41.4 | Defer | Appendix F |
| Retreat to Hagra | 21.9 | - | Defer | Bench 8 |
| Sylvan Library | 19.6 | - | Defer | Bench 15 |
| Reprocess | 14.5 | - | Defer | Bench, with Pitiless Carnage |
| Eumidian Wastewaker | 13.8 | - | Reject | Appendix A, sacrifice outlets |
| Horn of Greed | 11.6 | - | Reject | Appendix A, mana, interaction and the rest |
| Wrenn and Six | 11.6 | - | Defer | Appendix A, land recursion |
| Manifold Key | 11.3 | - | Defer | Appendix A, untap pieces and animated lands |
| Tectonic Split | 11.2 (of 1,322) | - | Reject | Appendix A, mass sacrifice by you alone |
| Quirion Ranger | 10.5 | - | Reject | Appendix A, mana, interaction and the rest |
| Dal R'El, Augment Orphan | 10.0 (of 309) | - | Defer | "The cards you asked about" |
| Tezzeret, Cruel Captain | 9.6 | - | Defer | Appendix A, untap pieces and animated lands |
| Binding the Old Gods | 9.6 | - | Defer | Appendix A, mana, interaction and the rest |
| Hammer of Purphoros | 9.2 | - | Reject | Appendix A, sacrifice outlets |
| Undergrowth Recon | 8.1 | - | Defer | Appendix A, land recursion |
| Lotus Petal | 7.1 | - | Reject | Appendix A, mana, interaction and the rest |
| Greater Gargadon | 6.3 | - | Defer | Appendix A, sacrifice outlets |
| Larval Scoutlander | 5.4 (of 1,594) | - | Reject | Appendix A, one land sacrificed for an effect |
| Expedition Map | 5.1 | - | Reject | Appendix A, mana, interaction and the rest |
| Nog, Ambitious Cadet | 5.0 (of 281) | - | Defer | "The cards you asked about" |
| Stable Wormhole | 2.9 (of 272) | - | Reject | "The cards you asked about" |

## C. Pool top 50

The repository's scorer was run with the list as the deck and all 262 bracket-4 EDHREC rates fed in. These are the 50 best-scoring cards the list does not hold. Five of them carry a role the metrics name as a gap: Tireless Tracker, Dal R'El, Soul of Windgrace and Fiery Gambit (card draw) and Lord Windgrace (spot removal). After the top 200 the pool also seats two cards for the board-wipe gap, Boiling Earth and Ib Halfheart; both are in the table.

Judged elsewhere: Ramunap Excavator (rank 1), Roiling Regrowth, Scute Swarm, Tireless Provisioner, Sabotender, Worldsoul's Rage, Oracle of Mul Daya, Exploration Broodship, Retreat to Hagra, Szarel, Conduit of Worlds, Constant Mists, Nahiri's Lithoforming, Koth, Hammer of Purphoros, Terramorphic Expanse, Evolving Wilds, Moraug, Baloth Prime, Maestros Theater, Scouring Swarm, Cabaretti Courtyard, Rampaging Baloths, Omnath, Lord Windgrace, Ancient Greenwarden, Escape Tunnel, Dal R'El, Soul of Windgrace, Misty Rainforest, Tiller Engine, Captain Michael Burnham, Tunneling Geopede, World Shaper, Iridescent Vinelasher, Polluted Delta, Mightform Harmonizer, Ob Nixilis, Famished Worldsire, Spitfire Lagac, Scalding Tarn, Rain of Filth. The other eight, then the two gap seats:

| Card | Call | Why |
|---|---|---|
| Springheart Nantuko | Defer | {1}{G}, bestow {1}{G}. Attached to a creature, each landfall may pay {1}{G} for a copy of that creature; unattached it makes a 1/1. On Lumra, beside a free outlet and Lotus Cobra or Nissa, it is a loop: each landfall may pay {1}{G} for a token copy of Lumra, which returns every land again (all four Commander Spellbook variants one card away use Lumra). Outside that it is slow |
| Tireless Tracker | Defer | {2}{G} 3/2: a Clue per landfall, a card for {2} each. It addresses the card-draw gap, behind Sylvan Library and the Oracle of Mul Daya for that job; it is also the Clock of Omens loop's token maker |
| Rydia, Summoner of Mist | Defer | {R}{G} 1/2: each landfall may discard a card to draw one (selection, not extra cards, though a discarded land can be replayed from the graveyard), and from the turn after it arrives it taps, as a sorcery, to return Urza's Saga from the graveyard for no mana (X is 0). Once per Saga: the finality counter exiles it when it next leaves. A two-mana creature the green tutors find |
| Ashaya, Soul of the Wild | Defer | {3}{G}{G}: your nontoken creatures are also Forest lands, so each one entering is a landfall and each is a land for the outlets; its own power is your land count. Five mana, behind Summon: Titan and Soul of Windgrace |
| Floral Evoker | Reject | {2}{G} 2/3 that grows per landfall; {G} and a discarded creature card put a land from the graveyard onto the battlefield tapped, at instant speed. One land per creature card (appendix A, land recursion). |
| Mossborn Hydra | Defer | {2}{G}: its +1/+1 counters double per landfall (1, 2, 4, 8). A station body that needs three landfalls first, like Tifa Lockhart (appendix A, station bodies) |
| Loot, Exuberant Explorer | Reject | An extra land drop on a 1/4 for {2}{G}; its second ability costs six mana and a tap. Of the extra-drop cards kept, Exploration costs one mana, Azusa gives two drops, and the Dryad and the Swordtooth add a second job at the same cost |
| Fiery Gambit | Reject | {2}{R} sorcery: flip coins until you stop or lose one. A lost flip and it does nothing; two wins (1 in 4) deal 6 to each opponent; three (1 in 8) also draw nine cards and untap every land. Too unreliable for a slot |
| Boiling Earth | Reject | Gap seat (board wipes; the list has one). {1}{R} sorcery: 1 damage to each creature the opponents control; for {6}{R} it also makes a land a 4/4 with haste. It clears only 1-toughness creatures; Toxic Deluge holds the role |
| Ib Halfheart, Goblin Tactician | Reject | Gap seat (board wipes). Its text makes blocked Goblins deal damage and sacrifices two Mountains for two 1/1 Goblins: no sweeper, and an outlet for the six Mountain-typed lands only, two at a time |

## D. Archetype recipe (`lands-matter`)

The recipe's twelve Scryfall queries, limited to these colours and capped at the 50 most played each, returned 236 results (162 different cards; some appear in several queries). 111 Commander-legal cards are neither in the list nor in the top 50 of the pool scored against this list (appendix C); every one is below.

| Cards | Call | Why |
|---|---|---|
| Summon: Titan | Bench 1 |  |
| Horizon of Progress, Jefferies Tube, Nog | Defer | Appendix F; appendix A, station bodies; "The cards you asked about" |
| Tifa Lockhart, Zektar Shrine Expedition, Zell Dincht | Defer | Appendix A, station bodies |
| Territorial Scythecat, Retreat to Kazandu, Retreat to Valakut | Defer | Power per landfall for a station tap: a +1/+1 counter on the Scythecat itself ({2}{G} 2/1); a counter on any creature, or 2 life (Kazandu, {2}{G}); +2/+0 for the turn, or a creature that cannot block (Valakut, {2}{R}). Like Tifa Lockhart, each needs landfalls first. Kazandu is also half of a Fertilid pair two cards away (appendix E) |
| Evolution Sage | Defer | {2}{G} 3/2: proliferate per landfall. Once Hearthhull holds a charge counter each landfall adds one, so a mass return of six lands takes it from 2 to 8 with no creature tapped. It needs the landfalls first; the bodies kept charge the turn they arrive |
| Shadow of the Goblin | Defer | Appendix A, kill pieces without Hearthhull |
| Burgeoning | Defer | Appendix A, mana, interaction and the rest |
| Return of the Mole Man | Defer | {1}{G} enchantment: each landfall may mill two, for no mana. It stocks the mass returns and the four card types Shifting Woodland needs. Behind the mill the list has (Icetill Explorer, Lumra, Aftermath Analyst, Life from the Loam's dredge) |
| Erica Ortegas, Plucky Pilot | Defer | {3}{R} 3/3 with haste: whenever it becomes tapped (a station tap counts) a land enters from the hand, and a land returns to the hand at the next end step. Three charge counters and a landfall per turn; four mana |
| Scaretiller | Defer | Appendix A, land recursion |
| Courser of Kruphix | Defer | {1}{G}{G} 2/4: lands may be played off the top of the library, with the top card revealed, and 1 life per landfall. The Oracle of Mul Daya's card flow without its extra land drop; behind the Oracle (bench) |
| Druid Class | Defer | {1}{G} Class: 1 life per landfall; level 2 ({2}{G} more) an extra land drop; level 3 ({4}{G} more) makes a land a hasty creature as large as your land count, a station tap of that size. Five mana for the extra drop, behind the four extra-drop cards kept; it also completes three more Glacial Chasm variants (appendix E) |
| Tato Farmer | Reject | {2}{G} 1/4: two rad counters per landfall if you want them (they mill you and cost life), and it taps to put a land milled this turn onto the battlefield tapped. One land a turn, tied to a mill |
| Insidious Fungus, Broken Bond | Defer | Artifact or enchantment removal. The Fungus is a {G} creature: for {2} and its own sacrifice it does one of three things (destroy an artifact; destroy an enchantment; draw a card), then may put a land in from the hand. Green Sun's Zenith, Summoner's Pact, Worldly Tutor and Finale of Devastation find it, so it is a hoser answer the creature tutors reach. Broken Bond ({1}{G} sorcery) destroys one and may put a land in. First in (the Fungus) if graveyard or artifact hate proves common |
| Sakura-Tribe Scout, Skyshroud Ranger, Llanowar Scout, Scaled Herbalist, Walking Atlas, PuPu UFO, Budoka Gardener, Krosan Wayfarer, Arboreal Grazer | Defer | They put a land from the hand onto the battlefield, by tapping or once. The list's spare lands are in the graveyard, where these do not reach, and Hearthhull's own ability already gives an extra land drop |
| Atarka's Command, Swell of Growth | Reject | Instants that put a land in from the hand beside burn or a pump: a landfall on an opponent's turn, for a card |
| Court of Bounty, Cultivator Colossus, Contaminant Grafter, Composer of Spring, On the Trail, Loam Dweller, Pendant of Prosperity, H.E.R.B.I.E. Scout Unit, White Tiger, Amulet Keeper, Braulios of Pheres Band | Reject | The same from-the-hand effect behind a condition (the monarchy, poison, enchantments or Spirits entering, a second card drawn), an attack, or four or more mana |
| Case of the Locked Hothouse, Mina and Denn, Wildborn, Hugs, Grisly Guardian, Prismatic Undercurrents, Captain Kathryn Janeway, Chani, Blade of Sietch Tabr, Ka-Zar of the Savage Land | Reject | Extra land drops or lands off the top at four mana or more. The extra-drop cards kept cost three or less or do a second job; the Oracle of Mul Daya is the one of this kind on the bench |
| Perennial Behemoth, The Mending of Dominaria | Reject | Appendix A, land recursion |
| The Endstone, Infernal Sovereign, Seer's Sundial, Exploratory Mission, Jake Sisko, War Correspondent | Reject | Cards per land played or landfall at four mana or more, at {2} a card, or (Exploratory Mission) by exiling the lands it turns over |
| Apple of Eden, Isu Relic | Reject | Plays one opponent's hand for a turn; nothing for the plan |
| Down in the Valley | Reject | A basic to the hand, then 1/1 Elves per landfall for two turns |
| Khalni Heart Expedition, Earthbender Ascension | Reject | Ramp: two tapped basics after three landfalls for {1}{G}; a tapped basic and a 2/2 land creature for {2}{G}. Harrow and the two-mana land spells are faster |
| Weather Maker, Omnath, Locus of the Void, Nissa, Worldsoul Speaker | Reject | Mana, charge counters or energy per landfall at three mana or more (seven for Omnath), behind Lotus Cobra and Nissa, Resurgent Animist |
| Nissa of Shadowed Boughs | Reject | {2}{B}{G} planeswalker: each landfall adds a loyalty counter; +1 untaps one land (and may make it a 3/3 with haste for the turn); −5 puts a creature in from the hand or graveyard. One land untapped a turn, behind the landfall-mana cards kept |
| Gladiolus Amicitia, Glacier Godmaw | Reject | Six and seven mana, 6 power each. Gladiolus finds any land on entering and gives another creature +2/+2 per landfall; the Godmaw makes a Lander token and gives your creatures +1/+1, vigilance and haste per landfall. Both serve an attack plan |
| Toggo, Goblin Weaponsmith, Eusocial Engineering | Reject | An artifact token per landfall. Toggo ({2}{R}) makes Rocks: Equipment, {1} to equip, then {1}, a tap of the creature and the Rock's sacrifice for 2 damage. Eusocial Engineering ({3}{G}{G}, or {1}{G} for one turn by warp) makes 2/2 Robots, which can tap for station. Both are token makers of other Clock of Omens variants and of Kodama pairs (appendix E) |
| Starship Enterprise, U.S.S. Farragut, Bold Explorer, Eternity Vessel, Quest for the Necropolis, Soul Stair Expedition, Bloodghast, Hidden Stag, Searing Blaze, Tomb Hex, Groundswell, Werewolf Lightning Mage, Titania, Gaea Incarnate | Reject | Off the plan: other Spacecraft at five and six mana (the Enterprise charges itself by four per landfall; the Farragut puts a creature from the hand onto the battlefield with haste per landfall, for the turn), reanimation, a recurring 2/1, tricks and burn. Werewolf Lightning Mage is a sticker sheet and Titania, Gaea Incarnate a melded card; neither can be cast |
| Bristly Bill, Spine Sower, Avenger of Zendikar, Primeval Bounty, Zendikar's Roil, Toph, Earthbending Master, Chocobo Racetrack, Greensleeves, Maro-Sorcerer, Ride the Shoopuf, Sapling Nursery, Phylath, World Sculptor, Dancing from Dark to Dawn, Roaring Earth, Adventuring Gear, Beorn's Hospitality, Strider, Ranger of the North, Scythecat Cub, Claim the Kingdom, Amanda Grayson, Logic's Link, Geode Rager, Skyclave Pick-Axe, Sazh's Chocobo, Cleveland Booker, Empath, Nesting Dragon, Sporemound, Elfsworn Giant, Jaddi Offshoot, Oran-Rief Hydra, Eumidian Terrabotanist, Kazandu Nectarpot, Sidequest: Raise a Chocobo, Embodiment of Insight | Reject | Landfall for +1/+1 counters, creature tokens, life or combat. A few make bodies that could tap for station (Greensleeves' 3/3s, Sapling Nursery's 3/4s) at five mana or more; none drains or sacrifices lands, and the one that returns a land (Toph: the land it animates comes back tapped when it dies) returns only that land |

## E. Commander Spellbook near misses

29 variants are fully in the list: ten Woodland loops (line C), eighteen Glacial Chasm locks (line D) and The Gitrog Monster + Dakmor Salvage (line E). Within these colours 127 more are one card away, through 54 different missing cards, and 179 are two cards away (the ones that pass the matcher's filters on popularity and on pieces present, of 1,588 in these colours), through 78 pairs of missing cards (61 different cards). The 54 first, by what the missing card would complete; the pairs after.

| Missing cards (variants) | Call | Why |
|---|---|---|
| Ramunap Excavator (6), Perennial Behemoth (6), Conduit of Worlds (5), Szarel (5), Oracle of Mul Daya (3), Exploration Broodship (3), Case of the Locked Hothouse (3), Mina and Denn (3), Druid Class (3), Captain Kathryn Janeway (3), Zask (2), Nog (1) | No new line | Each completes more variants of the Glacial Chasm lock (a "lands from the graveyard" card or an extra land drop beside the Chasm), which has eighteen variants in the list. Each card's own call: the bench (Oracle of Mul Daya, Exploration Broodship), "The cards you asked about" (Nog), appendix A (Ramunap Excavator, Perennial Behemoth, Conduit of Worlds, Szarel, Zask) or appendix D (Case of the Locked Hothouse, Mina and Denn, Druid Class, Captain Kathryn Janeway) |
| Rites of Flourishing (3), Storm Cauldron (3), Ghirapur Orrery (3) | Reject | The same lock through an extra land drop that every player gets |
| Tireless Provisioner (3), Tiller Engine (3), Amulet of Vigor (3), Lithatog (3) | Bench 9, 12 and 5 | Each adds three Woodland-loop variants (line C): the first three as the engine that pays for the next round (a Treasure per land, or the returned lands untapped), Lithatog as a fifth free outlet. Line C is complete without them, so none adds a line |
| Stone-Seeder Hierophant (3) | Reject | {2}{G}{G} 1/1: it untaps itself per landfall and taps to untap a land, so it untaps each returned land in turn. One more engine for line C, at four mana, and it must have been out since your turn began. Behind the bench cards above |
| Echoing Deeps (2) | Defer | A land that may enter tapped as a copy of any land card in a graveyard. Both variants need Lotus Field, Aftermath Analyst, Shifting Woodland and Spelunking or Horizon Explorer, with two more land cards and three card types besides creature in the graveyard: the Deeps enters as a second Lotus Field, and the two Fields pay for Woodland's copy of the Analyst each round. Unbounded mana and landfalls, from five cards. Appendix F |
| Mirrorpool (9) | Bench 13 | Five variants copy Lumra with its creature ability ({4}{C}). Four copy Splendid Reclamation ({2}{C}) beside Zuran Orb or Need for Speed and Spelunking or Horizon Explorer, all cards in the list |
| Springheart Nantuko (4) | Defer | All four put it on Lumra, beside Zuran Orb or Need for Speed and Lotus Cobra or Nissa (appendix C) |
| Phyrexian Reclamation (2), Strands of Night (4), Chthonian Nightmare (2) | Defer | Enchantments that bring Aftermath Analyst back each round: line C without Shifting Woodland. Phyrexian Reclamation ({B}): {1}{B} and 2 life return the Analyst to the hand; beside Zuran Orb and Spelunking or Horizon Explorer. Strands of Night ({2}{B}{B}): {B}{B}, 2 life and a sacrificed Swamp return it to the battlefield; beside Zuran Orb and Spelunking, Horizon Explorer, Lotus Cobra or Nissa. Chthonian Nightmare ({1}{B}): two energy, a sacrificed creature and its own return to the hand bring the Analyst back; beside Squandered Resources and a token per landfall (Mole Man or Field of the Dead). The outlet in every variant is Zuran Orb (its life pays the costs) or Squandered Resources (its mana does). First in: Phyrexian Reclamation, if Shifting Woodland proves the weak point of line C |
| Perilous Forays (8) | Reject | {3}{G}{G} enchantment: {1}, sacrifice a creature: a land with a basic type from the library, tapped. With a creature token per landfall (Mole Man or Field of the Dead) and the {1} back each time (Lotus Cobra, Nissa, or the land itself under Spelunking or Horizon Explorer) it puts every typed land in the library onto the battlefield, 14 here. Ramp for five mana: it sacrifices no land and kills nobody |
| Kodama of the East Tree (3) | Defer | {4}{G}{G} 6/6: when another permanent enters under your control, a permanent card of equal or lower mana value may go from your hand onto the battlefield. With The Gitrog Monster, Field of the Dead (seven differently named lands out), a free outlet and a land drop to start, Dakmor Salvage is played, sacrificed, returned to the hand by its own dredge and put back by Kodama off each Zombie: a land sacrifice and two cards milled per round. With Hearthhull at 8+ twenty rounds kill, so it would make line E a land-sacrifice kill line. Against it: six mana for the fifth card of a line whose other four must all be out. It is also half of 19 of the pairs below. First in if you want line E to kill |
| Noose Constrictor, Putrid Imp, Oblivion Crown, Skirge Familiar, Wild Mongrel, Ayula's Influence, Chains of Mephistopheles, Olivia's Dragoon, Borborygmos Enraged, Seismic Assault, Patchwork Gnomes, Oona's Prowler, Volrath's Dungeon, Trespasser il-Vec, Land's Edge, Earsplitting Rats, Grotesque Hybrid, Tunneler Wurm (1 each) | Reject | Cards that turn The Gitrog Monster + Dakmor Salvage into a loop through the library by discarding the Salvage (Chains of Mephistopheles does it by replacing the Gitrog's draws with a discard): self-mill and draws, with no land sacrificed. Each is a third card that does little else here, and the loop wins only with a fourth. Borborygmos Enraged, Seismic Assault and Land's Edge are that fourth card in one: 3 damage per discard for Borborygmos, 2 for the other two. Three opponents at 40 need 42 discards at 3 or 60 at 2, and each discard mills two cards: a library of about 80 allows about 40. A discard line, not a land-sacrifice one |
| Umbilicus (1), Blood Clock (1), Obelisk of Undoing (1) | Reject | Each returns The One Ring to the hand so that it is cast again for {4} and protects you again through the opponents' turns; the protection ends as your turn begins, so your own turn is open until the Ring is back. Umbilicus and Blood Clock return it at your upkeep, and at each player's upkeep (four times a turn cycle, once per player) have that player return a permanent or pay 2 life. The Obelisk asks {6} and a tap for each return: ten mana a turn cycle with the recast. Locks on damage and targeting with no land in them; Glacial Chasm stops the damage with lands (line D) |
| Smaug the Impenetrable, Magmatic Galleon, Silverclad Ferocidons (each with Mayhem Devil), Food Chain (with Titania and Command Beacon), Maze's End (with Scapeshift) | Reject | Not land-sacrifice lines. Smaug and the Galleon are Treasure loops; Food Chain is creature-only mana from Titania in the command zone, which this deck's Titania is not; Maze's End needs ten Gates; the Ferocidons line makes each opponent sacrifice every permanent, mass land denial |

**Two cards away: 78 pairs, 179 variants.** Each needs two slots. Grouped by the card that carries the package:

| Package (pairs, variants) | Call | Why |
|---|---|---|
| Kodama of the East Tree + a second card (19 pairs, 59 variants) | Defer, with Kodama | With Ghost Town (14 variants): on an opponent's turn, off a fetch land, Ghost Town returns to the hand for {0} and Kodama puts it back off each Mole Man or Field of the Dead token: unbounded landfalls and colourless mana, no sacrifice. With any of 18 cards that make a token per landfall (Tireless Provisioner, Tireless Tracker, Toggo, Eusocial Engineering, Springheart Nantuko, Scute Swarm, Rampaging Baloths, Omnath, Locus of Rage and ten more): the Dakmor Salvage loop above with that card in Field of the Dead's place. None is ahead of Kodama alone, which uses Field of the Dead from the list |
| Springheart Nantuko + a second card (7 pairs, 25 variants) | Defer, with the Nantuko | On Icetill Explorer with a land that returns itself or another land to the hand (Gruul Turf, Golgari Rot Farm) or Mutable Explorer: each copy of the Explorer is another land drop. With Tireless Provisioner, Stone-Seeder Hierophant or Lithatog: its Lumra loop with a different engine or outlet. With Dryad Arbor, a land that is a creature. No new line beyond the one-card Lumra loop |
| Fertilid + a counter per landfall (5 pairs, 21 variants) | Reject | Fertilid ({2}{G}) removes a +1/+1 counter and pays {1}{G} for a basic land; with Bristly Bill, Amanda Grayson, Beorn's Hospitality, Retreat to Kazandu or Roaring Earth putting the counter back, and Nissa or Lotus Cobra with Spelunking or Horizon Explorer paying, it puts every basic in the library onto the battlefield: ten here. Ramp from two slots; no land is sacrificed |
| Mirrorpool + Tiller Engine, Amulet of Vigor, Lithatog or Stone-Seeder Hierophant (4 pairs, 17 variants) | Bench, with Mirrorpool | The Mirrorpool and Splendid Reclamation loop with a different untapper or outlet. The one-card version uses cards in the list |
| Chthonian Nightmare + a token maker or a land creature (15 pairs, 15 variants) | Defer, with the Nightmare | The Nightmare's Analyst loop with another card supplying the creature to sacrifice: Scute Swarm, Rampaging Baloths, Sapling Nursery, Bloodghast, Dryad Arbor and ten more. Mole Man and Field of the Dead already do that from the list |
| Drownyard Temple + Convergence of Dominion, Tiller Engine, Amulet of Vigor or Stone-Seeder Hierophant (4 pairs, 12 variants) | Defer | The Temple returns from the graveyard for {3}. With Convergence of Dominion ({3} artifact; with Hearthhull out it makes that {1}), a free outlet and Spelunking or Horizon Explorer, the Temple returns, taps for the {1} and is sacrificed again, any number of times: a land sacrifice per round, a kill with Hearthhull at 8+. The other three pay the {3} with Squandered Resources and Lotus Cobra or Nissa, or with Lotus Field untapped by the Hierophant. Like the Altar pair below, a land-sacrifice kill line that is not a variant of line C, from two slots: a colourless land and an artifact that does nothing else here. The Temple alone is in appendix F |
| Phyrexian Reclamation or Strands of Night + Tiller Engine, Amulet of Vigor, Stone-Seeder Hierophant or Tireless Provisioner (6 pairs, 6 variants) | Defer, with the Reclamation | The one-card loops above with a different untapper |
| Takenuma, Abandoned Mire + a land that returns a land to the hand (5 pairs, 5 variants) | Reject | With the Analyst and Squandered Resources: on each mass return the second land returns Takenuma to the hand, and Takenuma's discard ability ({3}{B}) returns the Analyst. A loop from two tapped or colourless land slots, behind Phyrexian Reclamation, which does it in one |
| Lithatog + Tiller Engine, Amulet of Vigor, Stone-Seeder Hierophant or Tireless Provisioner (4 pairs, 4 variants) | Bench, with Lithatog | The Woodland loop with both the outlet and the engine swapped |
| Ashnod's Altar + Ba Sing Se or Ojer Kaslem (2 pairs, 6 variants) | Defer | Ba Sing Se (a land) makes itself a creature for {2}{G}, is sacrificed to the Altar for {C}{C} and returns; with Nissa or Lotus Cobra adding the third mana and Spelunking untapping it, that repeats on your own turn. It is a land when sacrificed, so with Hearthhull at 8+ each round drains: a kill line that is not a variant of line C. Two slots, and the Altar otherwise takes only creatures (Titania's and the Field's tokens). Ojer Kaslem is sacrificed as a creature and returns as a land: landfalls only |
| Surly Badgersaur + Soul of Windgrace or Putrid Imp; Bone Miser + Psychic Miasma (3 pairs, 3 variants) | Reject | More discard loops for The Gitrog Monster + Dakmor Salvage: the same verdict as the discard cards above |
| Mortuary + Skirk Prospector or Blood Pet (2 pairs, 2 variants) | Reject | A creature loop with Korvold and Mayhem Devil: unbounded damage with no land in it. Off the land plan you set |
| Food Chain + Lumra (1 pair, 2 variants) | Not applicable | Needs Lumra as the commander |
| Gaea's Cradle + Temur Sabertooth (1 pair, 2 variants) | Out | Gaea's Cradle is out by your word |

## F. Manabase audit

`scripts/manabase_check.py` on the list: 39 lands against a target of 39.2; no colour deficit (black 21 sources against 13 needed, red 19 against 14, green 25 against 18).

Lands in the list that give no mana the turn they are played (8): Ziatora's Proving Ground, Field of the Dead, Bojuka Bog, Lotus Field and Dakmor Salvage enter tapped; Riveteers Overlook's basic enters tapped; Fabled Passage's does while you control three or fewer lands; Glacial Chasm makes no mana. Shifting Woodland is a ninth unless a Forest is already out (eight of the lands are Forests, and Yavimaya makes every land one). Prismatic Vista, Fabled Passage and the Overlook find basics only. Why each stays: the Proving Ground is the one fetchable land of all three types, the kind of tapped land the bracket-4 standard excepts, as it does a utility land like the Bog (graveyard hate that can be replayed); Lotus Field is three mana and two land sacrifices; the rest are named in the kill lines. The script's own tapped list has four of these and misses Field of the Dead (its classifier reads "if you control" anywhere on a card as a condition on entering).

| Lands | Call | Why |
|---|---|---|
| Mana Confluence | Defer | Any colour for 1 life. City of Brass has the slot: its cost is damage, which Glacial Chasm prevents, where the Confluence's life payment is not prevented. First in if a second any-colour land is wanted |
| Plaza of Heroes | Defer | Any colour for legendary spells (Hearthhull and eleven more in the list) and, once Hearthhull is out, any of its three colours for anything; it can also give a legendary creature hexproof and indestructible once. Next after the Confluence |
| Spire of Industry | Defer | Any colour for 1 life while you control an artifact: Hearthhull is one, and seven more are in the list. Colourless before that. |
| Exotic Orchard, Reflecting Pool | Defer | Colours that depend on the opponents' lands, or on your own other lands. |
| Karplusan Forest, Llanowar Wastes, Sulfurous Springs | Defer | Untapped two-colour lands at 1 damage per coloured mana, the kind the bracket-4 standard accepts. The three multiplayer two-colour lands kept (Undergrowth Stadium, Spire Garden, Luxury Suite) are untapped in a four-player game at no cost. First in if a tapped land is cut |
| Twilight Mire, Fire-Lit Thicket, Tainted Wood | Defer | Two-colour lands that need a coloured mana or a Swamp first; behind the pain lands |
| Cinder Glade, Vernal Fen, Smoldering Marsh | Defer | Fetchable two-type lands, tapped unless two basics are out. With ten basics, that is turn 3 or later in most games. |
| Turbulent Fen, Turbulent Crater | Defer | Two-type lands that enter tapped until the opponents hold eight lands together, which is about turn 3. Behind the row above |
| Darkbore Pathway | Defer | Untapped black or green, fixed once played |
| Rootbound Crag, Rockfall Vale, Game Trail, Necroblossom Snarl | Defer | Untapped with a typed land out, two other lands out, or a typed land shown from the hand; behind the pain lands. |
| Baxter Building, Study Hall, Hall of Oracles, Opal Palace, Planar Nexus, The Mycosynth Gardens, Mossfire Valley, Viridescent Bog | Reject | Colourless unless mana is paid for the colour ({1} each; {4} for the Baxter Building's four), or no mana alone (Mossfire Valley, Viridescent Bog) |
| Nykthos, Three Tree City, The Grey Havens, Gemstone Caverns | Reject | Coloured mana from devotion, one creature type, legendary creature cards in the graveyard, or an opening hand when not going first |
| Cavern of Souls, Secluded Courtyard, Unclaimed Territory, Avengers Tower, Turtle Lair, Villainous Hideout, Voldaren Estate | Reject | Coloured mana only for spells of one creature type (Hero, Ninja or Turtle, Villain, Vampire, or a type you name). The list's largest types are Elf and Human, four cards each; Hearthhull has no creature type |
| Formidable Commons, Konstrari Annex | Reject | Tapped unless you control a planeswalker; the list has none |
| Festering Thicket, Sheltered Thicket, Canyon Slough | Reject | Always tapped, with cycling |
| Cabaretti Courtyard, Maestros Theater | Bench 7 |  |
| Mountain Valley, Rocky Tar Pit | Defer | They enter tapped, then sacrifice themselves for any Mountain or Forest (Swamp or Mountain) card, typed lands included: fetch lands a turn slow. Behind Cabaretti Courtyard |
| Escape Tunnel, Evolving Wilds, Terramorphic Expanse | Defer | {T}, sacrifice: a tapped basic. Appendix A, lands that sacrifice themselves, gives the reason for the last two; Escape Tunnel is the same land with a second ability (a creature of power 2 or less cannot be blocked) |
| Myriad Landscape | Reject | Tapped, then {2} for two basics of one type |
| Mirrorpool | Bench 13 |  |
| Echoing Deeps | Defer | It may enter tapped as a copy of any land card in a graveyard: a second Glacial Chasm, Field of the Dead or Shifting Woodland once the first is there; otherwise it makes {C}. Next after Mirrorpool and Valakut |
| Drownyard Temple | Defer | Makes {C}; {3}: returns from the graveyard tapped. A land an outlet can sacrifice again at three mana each time: with Hearthhull at 8+ and an outlet, a landfall and a drain per three mana.Its pair with Convergence of Dominion is in appendix E |
| Eumidian Hatchery | Defer | Untapped black for 1 life a tap, with a counter per tap; when it goes to the graveyard it leaves a 1/1 flier per counter. Played in 751 of 1,598 bracket-4 decks (47.0%). Fodder for Diabolic Intent and Soulgorger; no slot over the utility lands kept |
| Horizon of Progress | Defer | Any colour your other lands make, for 1 life; {3} and a tap put a land in from the hand; {1} and its sacrifice draw a card. Fixing behind Mana Confluence |
| Temporal Anomaly | Defer | Makes {C}; {3}{G}, {T}, sacrifice: mill four, take a permanent, and a land token. Colourless until then |
| Buried Ruin, Geier Reach Sanitarium | Defer | Colourless lands: one sacrifices itself to return an artifact (Zuran Orb, Crucible), the other makes each player draw and discard for {2}, a discard outlet for Dakmor Salvage that also feeds the opponents |
| Arcane Lighthouse, Arch of Orazca, Dragon-Cursed Halls, Forge of Heroes, Fountainport, Goblin Burrows, Grim Backwoods | Reject | Colourless lands whose abilities serve other plans (hexproof removal, late card draw, tokens, Goblins, creature sacrifice) |
| Wasteland, Misty Rainforest, Polluted Delta, Scalding Tarn, Arid Mesa, Petrified Field, Valakut, City of Traitors |  | Appendix A, the bench, and "The cards you asked about" |

## G. Checks from the review list

**Hate classes.** The plan leans on the graveyard, on activated abilities of artifacts, on searching the library and on nonbasic lands.

- Graveyard hate, in three kinds. Ongoing: Rest in Peace and Leyline of the Void (enchantments) and Dauthi Voidwalker (a creature) exile cards as they would reach the graveyard; they are answered by type, an artifact or enchantment by Force of Vigor, Tear Asunder, Assassin's Trophy, Beast Within and Boseiju, a creature by Deadly Rollick, Assassin's Trophy, Beast Within, kicked Tear Asunder, Toxic Deluge and Mayhem Devil. One-shot and targeted: Tormod's Crypt and Bojuka Bog target a player, so Deflecting Swat can send them to another player's graveyard, and neither can target you until your next turn once The One Ring has been cast and has entered. One-shot and untargeted: Relic of Progenitus's second ability, Soul-Guide Lantern's sacrifice and Scavenger Grounds exile every graveyard; nothing in the list stops them once activated (the Lantern and the Relic can be destroyed first). The cover for all three is to hold the mass return until the graveyard is needed that turn, or to win with line B, which needs no graveyard.
- Activated-ability hate on artifacts. Null Rod is an artifact, Stony Silence an enchantment, Collector Ouphe a creature, Karn, the Great Creator a planeswalker. It stops Hearthhull's draw ability, The One Ring's draw, Zuran Orb, the Genesis Device's second ability, Sol Ring and Lander tokens. Station is an ability of the Spacecraft, so it stops station too (my reading of the keyword; no ruling fetched). Hearthhull's drain is a triggered ability and keeps working once it is at 8+; Scapeshift with Sylvan Safekeeper, Squandered Resources or Need for Speed is the version of line B that does not care. Same answers; Assassin's Trophy, Beast Within and kicked Tear Asunder reach the planeswalker.
- Search hate. Opposition Agent (a creature) takes over the search and keeps what it finds; Aven Mindcensor (a creature) limits it to the top four cards; Stranglehold (an enchantment) and Ashiok, Dream Render (a planeswalker) stop it. All four hit the fetch lands, the tutors and Scapeshift's second half. Line A needs no search. Deadly Rollick answers the creatures for no mana while Hearthhull is out; the answers above reach the other two.
- Blood Moon and Magus of the Moon (an enchantment, a creature). Nonbasic lands become Mountains: the fetch lands, Riveteers Overlook, Shifting Woodland, Glacial Chasm, Lotus Field and the utility lands lose their abilities, and Urza's Saga, losing its chapters, is sacrificed. Green and black then come from the seven basic Forests and Swamps, and from Birds of Paradise, Lotus Cobra, Nissa and Deathrite Shaman. Sacrificing a Mountain still drains, so lines A and B work once Hearthhull is at 8+; line C and line D do not. Same answers.

**Commander neutralised, not killed.** Below 8 counters Hearthhull is not a creature, so creature removal and Auras that need a creature (Darksteel Mutation, Kenrith's Transformation) cannot target it; at 8+ they can. Imprisoned in the Moon enchants a creature, land or planeswalker, so it too needs Hearthhull at 8+; Song of the Dryads enchants any permanent, at any time. Under such a lock the list still has line C with Tannuk or Mayhem Devil, Titania's tokens and Field of the Dead. Force of Vigor, Tear Asunder, Assassin's Trophy, Beast Within and Boseiju remove the Aura. Both of those two Auras make Hearthhull a land, and then a card that sacrifices a land (the four free outlets, Evendo Brushrazer, Elvish Reclaimer, Harrow, Scapeshift) can sacrifice it back to the command zone.

**Removal resets the charge.** The counters are lost when Hearthhull leaves the battlefield. Protection: Sylvan Safekeeper (shroud, once it is a creature), Deflecting Swat (a new target for a spell or ability with one target, when another legal target exists), Heroic Intervention (hexproof and indestructible for a turn; no help against a sweeper that exiles or shrinks), Veil of Summer (your spells cannot be countered, and you and your permanents have hexproof from blue and black, for the turn); Command Beacon skips the commander tax on a recast.

**Durability.** The four free outlets are an artifact, a creature and two enchantments. The four "lands from the graveyard" cards are an artifact, an enchantment and two creatures; Life from the Loam is a sorcery that dredges back.

**Departures from the bracket-4 standards, stated.**

- 8 lands give no mana the turn they are played (appendix F); the standard asks for none on turns 1 to 3.
- Only Birds of Paradise, Deathrite Shaman and Orcish Lumberjack of the one-mana mana creatures are in.
- No one-mana answer to an opponent's turn-1 mana creature before Hearthhull is out (Deadly Rollick is free only with a commander; Mayhem Devil comes later).
- Board wipes: one. Counterspells: none in the list. Red has a few (Pyroblast and Red Elemental Blast against blue; Tibalt's Trickery against any spell, which gives its controller a random spell from their library for nothing); all are deferred with the other interaction in appendix A.

**Win-from-this-board search** (review step 11): not triggered. It runs when the metrics report a win-condition gap or the strategy-ceiling check flags the shell; the projection reports neither (win conditions 3 against a target of 1), and the ceiling check needs a simulation, which does not exist yet (decision 6): it is pending, not passed.

## H. Sources

- **Card text, legality, colour identity:** the repository's Scryfall mirror, export of 2026-12-08.
- **Play rates:** EDHREC's Hearthhull pages, bracket-4 view (1,598 decks) and all-decks view (35,629 decks), fetched 2026-12-08 for the gate 1 research. The repository's fetcher needs a deck folder, which does not exist before your approval, so no second fetch was made after drafting: the closing diff the review rules ask for (a fetch made after the 99 is drafted) is pending, and the build runs it. That fetch reads the all-decks page only, so it repeats the all-decks half of appendix B, not the bracket-4 half.
- **Combos:** the local Commander Spellbook corpus of 2026-11-30.
- **Card discovery:** the gate 1 Scryfall sweep (every outlet, mass sacrifice and land-recursion card in these colours), the pool scorer, the `lands-matter` archetype recipe, four video transcripts (three deck techs and one analysis) and the articles read at gate 1.
- **Each card's source** for the deck file: `edhrec` where an EDHREC table lists it (the bracket-4 view for most; the bracket-5 view of 103 decks for Summoner's Pact, Deathrite Shaman, City of Brass, Luxury Suite and Nurturing Peatland), `commanderspellbook` for the pieces of lines C to E, and `scryfall` (the gate 1 sweep) for Phyrexian Soulgorger, which no EDHREC table lists and which is in on my judgement. The One Ring is `edhrec` (bracket-4 Utility Artifacts table). Bygone Colossus and Anticausal Vestige are `other` (named by you on 2026-12-09), with their text from the Scryfall mirror.

## I. Not verified

- **Speed.** No simulation knows Hearthhull (decision 6). The kill lines' worked examples are arithmetic on the cards' text, not played games.
- **The odds** count cards only: no mana, colours, mulligans, tutor costs, or the cards Hearthhull draws.
- **The EDHREC closing diff** (a fetch made after drafting) is pending (appendix H). Appendix B compares the list with the research snapshot of the same day.
- **The strategy-ceiling check** needs a simulation and has not run.
- **Rules points the lines rest on,** read from card text with no ruling fetched: a creature that arrived this turn can be tapped for station (Wizards' mechanics article, cited at gate 1); station is an activated ability that Null Rod stops; the drain belongs to the 8+ band; Urza's Saga's final sacrifice, Glacial Chasm's unpaid upkeep and Riveteers Overlook's entering trigger each count as sacrificing a land; a sacrificed Shifting Woodland copying a creature is not a land sacrifice; Rain of Filth's ability does not reach lands that arrive later in the turn.
- **Research not read:** the three decklists linked from the videos (one Archidekt, two Moxfield) and ten further videos found at gate 1.
- **The two-cards-away combos** are triaged by package (appendix E), one representative variant read per pair, not variant by variant.
- **Review:** round 2 was the last under the two-round cap, and the corrections it produced were not re-reviewed. The changes of 2026-12-09 had one verifying round; the corrections that round produced have not been re-reviewed.
- **Warp:** that a warped card is cast from exile later at its printed cost is read from the reminder text; no ruling fetched.
- **The three swaps of 2026-12-09:** the Vestige over Rotting Regisaur is my judgement with no simulation; no EDHREC table read at gate 1 lists the Colossus or the Vestige.
