// Official MTG Commander Game Changers list (59 cards, Dec 14 2026 update).
// Used by the Scrying Pool's Swap Analyzer to flag GC additions/removals, and by
// normalize.ts and Decklist.tsx to mark each card of the list (star and
// "(Game Changer)") in the Manifest and the card tiles.
// Source of truth: data/game-changers.json (port of legacy gv1-game-changers.js).

import { frontFace } from './cardName';

export const GAME_CHANGERS: readonly string[] = [
  'Ad Nauseam',
  'Ancient Tomb',
  'Aura Shards',
  "Bolas's Citadel",
  'Braids, Cabal Minion',
  'Chrome Mox',
  'Crop Rotation',
  'Cyclonic Rift',
  'Demonic Consultation',
  'Demonic Tutor',
  'Displacer Kitten',
  'Drannith Magistrate',
  'Enlightened Tutor',
  'Entomb',
  'Farewell',
  'Fierce Guardianship',
  'Field of the Dead',
  'Force of Will',
  "Gaea's Cradle",
  'Gamble',
  'Gemstone Caverns',
  'Gifts Ungiven',
  'Glacial Chasm',
  'Grand Arbiter Augustin IV',
  'Grim Monolith',
  'Griselbrand',
  'Humility',
  'Imperial Seal',
  'Intuition',
  "Jeska's Will",
  "Lion's Eye Diamond",
  'Mana Drain',
  'Mana Vault',
  "Mishra's Workshop",
  'Mox Amber',
  'Mox Diamond',
  'Mox Opal',
  'Mystical Tutor',
  'Narset, Parter of Veils',
  'Natural Order',
  'Necropotence',
  'Notion Thief',
  'Opposition Agent',
  'Orcish Bowmasters',
  'Rhystic Study',
  'Seedborn Muse',
  "Serra's Sanctum",
  'Smothering Tithe',
  'Survival of the Fittest',
  'Sylvan Primordial',
  'Tainted Pact',
  "Teferi's Protection",
  'Tergrid, God of Fright',
  'The One Ring',
  'The Tabernacle at Pendrell Vale',
  "Thassa's Oracle",
  'Underworld Breach',
  'Vampiric Tutor',
  'Worldly Tutor',
];

export const GAME_CHANGERS_SET: ReadonlySet<string> = new Set(
  GAME_CHANGERS.map((n) => n.toLowerCase()),
);

/** Whether a card is on the list. A two-faced card stored as `Front // Back` is read by its front face (cardName.ts). */
export function isGameChanger(name: string | undefined | null): boolean {
  if (!name) return false;
  return GAME_CHANGERS_SET.has(frontFace(name).toLowerCase());
}
