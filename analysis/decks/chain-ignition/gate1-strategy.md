# Vivi Ornitier deck: gate 1 of 3 (strategy)

Decided on 2026-11-27: Vivi is built as a ping engine (option A). You also corrected how I read the request, and that section is rewritten below. Nothing is written to the repo. Card text was read from the Scryfall mirror on 2026-11-20 (the extra draw cards on 2026-11-27); statements by deck builders and video creators were collected by research agents, were not re-checked by me, and are each marked "reported".

## The decision (made 2026-11-27)

Your answer, as a comment on option A: "I agree with the approach". The question as it was put:

1. **Build Vivi as a ping engine (option A)?** (recommended)
   - What it is: the deck wins by damage to all three opponents at once. Vivi deals 1 to each opponent whenever you cast a noncreature spell (a "ping"). A second set of pingers does the same, and other cards make those triggers happen more than once. A finisher ends the game in one turn. The rest of the deck is card draw, counterspells, removal and protection for Vivi.
   - The alternatives are B (pump spells and commander damage) and C (one storm turn), both described below.
   - Why A over B: B's kill hits one player per attack and relies on Vivi's power. A's second pingers and its Vivi copies keep working without Vivi. Of A's finishers, only Chandra's Ignition relies on a big Vivi or Vivi copy; Crackle with Power needs only mana (14 for X=4, two of it red).
   - Why A over C: C bets the game on one turn. A spreads its damage over several turns, so it can stop and leave lands untapped for counterspells. This is my judgement; nothing measures it.
   - What I cannot show: a typical kill turn for any option. The sources give single games and builders' estimates, not a spread, and the repo's simulator cannot read this deck (see "Evidence").
   - This choice sets the main plan only. Single cards from B and C can still be considered for the 99.

## Your request, as you corrected it on 2026-11-27

- "High Bracket 3": I first read it as label `3+`, capped at 3 Game Changers. You corrected that: it was about not going overboard on expensive cards to buy, not a cap. Game Changers are not capped: the fleet rule holds, the label follows the count, and 4 or more Game Changers reads `4-`. Vivi is not a Game Changer (list of 53, checked against Scryfall on 2026-11-27).
- The deck is built as strong as possible. You strike any card that is out of scope when you see the list, or I ask first, in one batch, where a purchase looks expensive. My reading, to correct if wrong: no speed target is set any more. A measured kill turn comes only once the simulator can read this deck.
- My reading of what follows for combos, to correct if wrong: the first version left loop builds out on the Bracket 3 text, so that reason is gone. Each combo line is judged at gate 2 by your standing rule: each piece plays well on its own, the line has real odds of assembling, and the cards it replaces are not more synergistic (that last test needs the 99, so it is applied at gate 3). I propose starting with Quicksilver Elemental, which with Vivi, on your turn, turns each {U} into three mana without limit (Commander Spellbook 1369-6586; it still needs something to spend the mana on, such as Crackle with Power), and then Niv-Mizzet, Parun with Curiosity, Ophidian Eye, Tandem Lookout or Niv-Mizzet, Visionary (see "More card draw" under option A). The full list comes with gate 2 and also holds Underworld Breach lines (Underworld Breach is a Game Changer), Isochron Scepter with Dramatic Reversal, and Hullbreaker Horror with Sol Ring. Reported: one creator rates his own Vivi list Bracket 4 with no Game Changers and gives the Quicksilver Elemental line as the reason; a Bracket 3 list keeps the Parun and Curiosity loop as a late line (see "Evidence").
- Ownership and price: by your standing rule, cards are ranked on power first and price is information. Beside each card I show whether you own a free copy (owned minus every remaining deck, once the five brewing decks are removed and Gathering Shadow is marked built) and its price in EUR. Where the power pick is a purchase, I also show the strongest free alternative and the price gap. You decide what is out of scope.

## What Vivi does

Vivi Ornitier, {1}{U}{R}, 0/3 Wizard.
- {0}: add blue and/or red mana equal to Vivi's power. Only during your turn, once each turn. The cost has no tap symbol, so the ability works the turn Vivi enters and does not tap Vivi. (Attacking on that first turn would still need haste.)
- Whenever you cast a noncreature spell: a +1/+1 counter on Vivi, and Vivi deals 1 damage to each opponent. Each trigger hits all three opponents and resolves before the spell.
- How often: this trigger, and every other "whenever you cast" trigger named below, happens once for each qualifying spell you cast, before the multipliers below, on any player's turn (instants cast on the three other turns count). Storm-Kiln Artist, Veyran and Archmage Emeritus also count copies of instants and sorceries. Opponents' spells cause none of these "whenever you cast" triggers, so they are not multiplied by the opponents' turns. Niv-Mizzet, Parun and Rhystic Study do react to opponents' spells and are described where they appear.
- On your turn, each trigger that has resolved before you activate the mana ability adds one mana to it. That mana comes too late to pay for the spell that caused the trigger.

## The three options

At a glance (details follow):

| | A: ping engine | B: pump and commander damage | C: one storm turn |
|---|---|---|---|
| Wins by | Damage to all three opponents over several turns, then a finisher | 21 commander damage, one player per attack | One turn of many spells, then a finisher |
| Finisher | Chandra's Ignition or Crackle with Power | Temur Battle Rage | Grapeshot or Crackle with Power |
| If Vivi is removed | Second pingers and Vivi copies keep working | Vivi's power is lost | No new Vivi triggers that turn |
| Also weak to | Creature sweepers | A blocker | A counterspell on Past in Flames |

**A. Ping engine (recommended)**
- Pingers besides Vivi: Guttersnipe and Fiery Inscription (2 damage to each opponent whenever you cast an instant or sorcery), Coruscation Mage (1 whenever you cast a noncreature spell).
- Multipliers, of two kinds, mixed when we pick the 99:
  - Extra triggers: Harmonic Prodigy (Vivi's triggers happen twice, because Vivi is a Wizard), Wizard's Staff equipped to Vivi (the same; it also gives Vivi prowess and doubles that too), Veyran (the same, for triggers caused by casting an instant or sorcery).
  - Nonlegendary token copies of Vivi: Irenicus's Vile Duplication, and Vesuvan Duplimancy (whenever you cast a spell that targets only one creature or artifact you control). A copy enters as a 0/3 with its own trigger and its own once-per-turn mana ability, stays if Vivi is removed, and can be copied again. Both cards cost 4 mana.
- Card draw: Curiosity or Ophidian Eye on Vivi. You may draw a card each time Vivi damages an opponent, so up to three per Vivi trigger.
- More card draw (added 2026-11-27, answering your comment): yes, the deck needs much more than those two, and the 99 will carry it. There are two kinds.
  - One-mana cantrips that replace themselves; each is one more Vivi trigger: Brainstorm, Ponder, Preordain, Opt, Consider.
  - Cards that draw again and again: Archmage Emeritus (one card whenever you cast or copy an instant or sorcery); Niv-Mizzet, Parun (one card whenever any player casts an instant or sorcery, so the three opponents' spells count too); Niv-Mizzet, Visionary (one card per point of noncombat damage your sources deal to an opponent, so three per Vivi trigger); Rhystic Study (a Game Changer; you may draw whenever an opponent casts a spell unless that player pays {1}, so it works on all three opponents' turns). Windfall is a conditional refill: every player discards their hand and draws as many cards as the largest hand discarded.
  - Niv-Mizzet, Parun is also a combo piece. Each card you draw makes it deal 1 damage to any target. When that damage hits an opponent, Curiosity or Ophidian Eye on it lets you draw a card (optional); Tandem Lookout paired with it makes you draw a card, and Niv-Mizzet, Visionary in play makes you draw one card per point of damage (both mandatory, so they can deck you unless you aim a ping at something that is not an opponent). With Niv-Mizzet, Parun and one draw partner alone, each card drawn deals one damage, so the total is capped by the cards in your library (Commander Spellbook 1089-2353: "near-infinite damage"). A trigger doubler such as Harmonic Prodigy, or Ojer Axonil (each hit on an opponent then normally deals 4), raises that. Those lines are gate-2 rulings.
  - The cards and their number are set with the 99 at gate 3. The repo's draw target (10 at Bracket 4, 8 at Bracket 3; a secondary role counts half) counts cards tagged as card draw; by the repo's definition a cantrip does not qualify, so cantrips come on top of it.
- Finish: Chandra's Ignition (5 mana; Vivi deals damage equal to its power to each opponent and to each other creature, yours included; it does nothing if Vivi is removed in response) or Crackle with Power (X=4 costs 14 mana and deals 20 to each opponent, enough once they are at 20; it needs only the mana).
- Weak to: removal on Vivi (its counters and any Aura on it are lost) and creature sweepers (they take Harmonic Prodigy, Veyran, the creature pingers and the Vivi copies; Wizard's Staff and Fiery Inscription stay).
- Seen in: EDHREC's Bracket 3 page for Vivi (3,235 decks): Curiosity 78%, Harmonic Prodigy 62%, Veyran 62%, Guttersnipe 52%, Coruscation Mage 43%; the two finishers less often, Crackle with Power 29% and Chandra's Ignition 24%. The two copy cards are not listed on that page; they come from one creator's list (reported).

**B. Pump and commander damage**
- Engine: one-mana pump spells; each is also a ping and more mana. Twisted Image on a fresh Vivi: 0/3, then 1/4 from the trigger, then switched to 4/1, so the mana ability gives 4 (on your turn, if not yet used that turn).
- Finish: 21 commander damage per player. Temur Battle Rage on a 10-power Vivi: 11 power, double strike, and trample because Vivi has 4 or more power. That is 22 if unblocked; a 2/2 blocker with no abilities leaves 20, one short.
- Weak to: removal on Vivi, including in response to a pump spell; it kills one player per attack.
- Seen in: Nitpicking Nerds' build (reported): one or two hits kill a player, so 3 to 6 successful attacks for the table. On EDHREC's Bracket 3 page Twisted Image is in 13% of decks and Temur Battle Rage is not listed.

**C. One storm turn, with no infinite loop**
- Engine: mana for each spell (Storm-Kiln Artist: a Treasure whenever you cast or copy an instant or sorcery; Birgi: {R} whenever you cast a spell), cheap card draw, and Past in Flames (each instant and sorcery in your graveyard gains flashback for its mana cost this turn).
- Finish: that turn's pings, then Grapeshot (after ten other spells that turn: 11 damage in total, divided as you choose) or Crackle with Power. Storm copies are not cast, so they do not trigger Vivi.
- Weak to: removal on Vivi during the turn (no new Vivi triggers, though those already on the stack still resolve; no later use of its mana ability, and mana already made lasts only until the end of that step or phase) and a counterspell on Past in Flames (which can then be cast once more by flashback for {4}{R}).
- Seen in: EDHREC's Bracket 3 page: Storm-Kiln Artist 56%, Grapeshot 31%, Birgi 25%, Past in Flames 22%.

## Evidence, and its limits

- No source gives a spread of kill turns for any option. What exists is single games and builders' estimates, all reported:
  - A Bracket 3 spellslinger list on Archidekt ("Vivi v.2.2"; its finishes are Thousand-Year Storm with Guttersnipe, or an unblockable Vivi) wins around turns 8–9 if Vivi survives.
  - A copy-heavy list by Salty Productions, called high Bracket 3 and aiming for turns 7–8, scored two goldfish games as wins on turn 7 (from a projected board) and on his ninth turn (an extra turn taken right after his eighth).
  - Nerd Leagues' Bracket 3 list wins mainly by ping attrition, names a Past in Flames turn into Grapeshot as one finish, and keeps Niv-Mizzet, Parun with Curiosity, a two-card loop (Commander Spellbook 1089-2353), as a late line.
- Reported, about removal: five sources say Vivi draws removal.
- Arithmetic for A, not a simulation. Opponents at 40, Vivi in play throughout, counting only Vivi's own trigger: each trigger is +1 power and 1 damage to each opponent, so Chandra's Ignition kills the table once Vivi has triggered 20 times, the trigger from Ignition included. That is 20 noncreature spells, or 10 with Harmonic Prodigy in play for all of them.
- The repo's goldfish simulator cannot read this deck: it counts Vivi's mana as 0 (its printed power) and counts no ping damage.

## After this

- Gate 2 (target): colour identity (blue-red), name, archetype tags, win-condition shape (for A: a payoff spell such as Chandra's Ignition, or a Past in Flames turn on the same engine), exclusions (which combo lines go in or stay out, extra turns, any other card you rule out), and the bracket policy: no cap, with the label assigned from the finished 99.
- Gate 3: the full 99, including the multiplier mix, which Game Changers, and the last combo test (what each line's cards replace).

## Sources

- Scryfall mirror (card text). `scripts/check_game_changers.py`, run on 2026-11-27: no drift, 53 cards.
- EDHREC, Vivi Ornitier, Bracket 3 ("upgraded") page, fetched 2026-11-20: 3,235 decks.
- [Wizards brackets update, 2025-10-21](https://magic.wizards.com/en/news/announcements/commander-brackets-beta-update-october-21-2025) (the bracket definitions the first version quoted).
- Commander Spellbook [1369-6586](https://commanderspellbook.com/combo/1369-6586/) and [1089-2353](https://commanderspellbook.com/combo/1089-2353/).
- Reported: Archidekt "Vivi v.2.2"; [Salty Productions](https://www.youtube.com/watch?v=_wVoXm06OFI); [Nitpicking Nerds](https://www.youtube.com/watch?v=eAH5fSYMHKo); [Nerd Leagues, "A Bracket 3 Spellslinger"](https://www.nerdleagues.com/blog/vivi-ornitier-commander-deck) (2026-10-28); [Commander Mechanic](https://www.youtube.com/watch?v=Sg7zBGvUkKg) (the Bracket 4 rating). On removal: Nitpicking Nerds, EDH Grotto, Mana Dorks, Levi Perry (CoolStuffInc, 2025-08-26), the Archidekt builder.
