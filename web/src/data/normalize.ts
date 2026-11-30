// Port of design_handoff_grimoire/prototype/gv1-data.js (transformDeck) into TS.
//
// Differences vs. the prototype:
//   - Strict types (see ./types.ts).
//   - Role taxonomy aligned to the canonical 15-role set in docs/role-taxonomy.md
//     (raw deck.json uses `primary_role`, e.g. `land`, `card-draw`, `removal-spot`).
//   - No `recs` field — `recommendations.json` was retired in DEC-150 reconciliation.
//   - Pure functions; no window globals.

import type {
  DeckApothecary,
  DeckCardTile,
  DeckCombo,
  DeckCurveEntry,
  DeckEngineSection,
  DeckFuncEntry,
  DeckFull,
  DeckListGroup,
  DeckPin,
  DeckSourceRow,
  DeckStub,
  DeckToken,
  DeckWincon,
  RawCandidate,
  RawCardMetadata,
  RawCardMetadataEntry,
  RawCategory,
  RawDeck,
  RawDeckBundle,
  RawDecklistCard,
  RawHighlight,
  RawSynergy,
  RawWinCondition,
  SplitTitle,
} from './types';
import { frontFace } from './cardName';
import { isGameChanger } from './gameChangers';
import { ROLE_LABEL } from './roleLabels';

const COLOR_TO_GLYPH: Record<string, string> = {
  W: '⚪',
  U: '🔵',
  B: '⚫',
  R: '🔴',
  G: '🟢',
  C: '◇',
};

const ROMAN_TO_NUMERIC: Record<string, string> = {
  I: '1',
  II: '2',
  III: '3',
  IV: '4',
  V: '5',
};

const SRC_LABEL: Record<string, string> = {
  edhrec: 'EDHREC',
  youtube: 'YouTube',
  article: 'Article',
  draftsim: 'Draftsim',
  commanderspellbook: 'Spellbook',
  'ai-inferred': 'Analysis',
  scryfall: 'Scryfall',
  reddit: 'Reddit',
  other: 'Source',
};

export function colorsToGlyphs(arr: string[] | undefined): string {
  return (arr || []).map((c) => COLOR_TO_GLYPH[c] || '◇').join('');
}

/**
 * Canonical bracket form (DEC-409): numeric base with optional modifier —
 * "3", "3+", "4-", "4", "4+". Matches deck.json and board vocabulary; Roman
 * numerals can't express the +/- modifiers, so Roman input is converted.
 */
export function normalizeBracket(b: string | number | undefined): string {
  const s = String(b ?? '').trim();
  const m = s.toUpperCase().match(/^(I{1,3}|IV|V)([+-]?)$/);
  return m ? ROMAN_TO_NUMERIC[m[1]] + m[2] : s;
}

/** Numeric base of a bracket ("4-" → 4). NaN when unparseable. */
export function bracketBase(b: string | undefined): number {
  return parseInt(normalizeBracket(b), 10);
}

/** Sort key ordering brackets by power: 3 < 3+ < 4- < 4 < 4+. Unknowns last. */
export function bracketOrder(b: string | undefined): number {
  const s = normalizeBracket(b);
  const base = parseInt(s, 10);
  if (Number.isNaN(base)) return Number.POSITIVE_INFINITY;
  return base + (s.endsWith('+') ? 0.25 : s.endsWith('-') ? -0.25 : 0);
}

/**
 * Split a heading like "Infinite Mana into Eldrazi Army" into a [head, tail] pair.
 * The tail is rendered emphasized (`<em>`) by the wincon/combo card; the trailing space
 * on the head is intentional so the tail wraps without manual whitespace fix-ups.
 */
export function splitTitle(t: string | undefined): SplitTitle {
  if (!t) return ['', ''];
  const words = t.split(/\s+/);
  if (words.length <= 1) return [t, ''];
  const mid = Math.ceil(words.length / 2);
  return [words.slice(0, mid).join(' ') + ' ', words.slice(mid).join(' ')];
}

interface DeckCtx {
  decklistByName: Map<string, RawDecklistCard>;
  highlightsByName: Map<string, RawHighlight>;
  metadataByName: Map<string, RawCardMetadataEntry>;
}

function buildCtx(deck: RawDeck, cardMetadata?: RawCardMetadata): DeckCtx {
  const decklistByName = new Map<string, RawDecklistCard>();
  (deck.decklist || []).forEach((c) => {
    if (c?.name) decklistByName.set(c.name.toLowerCase(), c);
  });
  const highlightsByName = new Map<string, RawHighlight>();
  (deck.highlights || []).forEach((h) => {
    if (h?.name) highlightsByName.set(h.name.toLowerCase(), h);
  });
  const metadataByName = new Map<string, RawCardMetadataEntry>();
  Object.entries(cardMetadata || {}).forEach(([name, meta]) => {
    metadataByName.set(name.toLowerCase(), meta);
  });
  return { decklistByName, highlightsByName, metadataByName };
}

/**
 * Flatten a decklist to one entry per physical copy. Basics like
 * `{name:'Plains',quantity:7}` become 7 entries so the shuffle pool reflects
 * actual deck composition. Strips `quantity` from emitted entries.
 */
function expandToCopies(decklist: RawDecklistCard[]): RawDecklistCard[] {
  const out: RawDecklistCard[] = [];
  for (const c of decklist) {
    const qty = Math.max(1, c.quantity ?? 1);
    for (let i = 0; i < qty; i++) {
      const copy: RawDecklistCard = { ...c };
      delete copy.quantity;
      out.push(copy);
    }
  }
  return out;
}

function metaForName(name: string, ctx: DeckCtx): RawCardMetadataEntry | undefined {
  return ctx.metadataByName.get(name.toLowerCase());
}

function isLandTypeLine(typeLine: string | undefined): boolean {
  return /^(Basic |Legendary |Snow )*Land\b/.test(typeLine || '');
}

function mvFromRow(row: RawDecklistCard | undefined, meta?: RawCardMetadataEntry): string {
  if (!row) {
    if (isLandTypeLine(meta?.type_line)) return 'LAND';
    return meta?.mana_cost || '—';
  }
  if (row.type === 'Land' || row.primary_role === 'land' || isLandTypeLine(meta?.type_line)) return 'LAND';
  if (meta?.mana_cost) return meta.mana_cost;
  return '—';
}

// Every tile's Game Changer mark (`gc`) comes from the official list
// (gameChangers.ts, a two-faced card by its front face). A highlight's
// `isGameChanger` flag is not read: it is kept by hand and missed cards.
function tileFor(name: string, ctx: DeckCtx): DeckCardTile {
  if (!name) return { n: '—', mv: '—', price: '—', type: '—', gc: false };
  const dl = ctx.decklistByName.get(name.toLowerCase());
  const hl = ctx.highlightsByName.get(name.toLowerCase());
  const meta = metaForName(name, ctx);
  const tile: DeckCardTile = {
    n: name,
    mv: mvFromRow(dl, meta),
    price: hl?.price || '—',
    type: dl?.type || meta?.type_line || '—',
    gc: isGameChanger(name),
    note: hl?.reason,
  };
  if (typeof meta?.cmc === 'number') tile.cmc = meta.cmc;
  return tile;
}

function transformWincons(deck: RawDeck, ctx: DeckCtx): DeckWincon[] {
  return (deck.winConditions || []).map((w: RawWinCondition) => ({
    title: splitTitle(w.title),
    prob: '',
    desc: w.description,
    cards: (w.cards || []).slice(0, 3).map((n) => tileFor(n, ctx)),
  }));
}

function transformEngine(deck: RawDeck, ctx: DeckCtx): DeckEngineSection[] {
  // Prefer the legacy top-level `categories`; fall back to the canonical
  // `guideContent.deckCategories` (the documented field — several decks, incl.
  // brewing builds, only populate that one). See DEC-351.
  const cats =
    deck.categories && deck.categories.length
      ? deck.categories
      : deck.guideContent?.deckCategories || [];
  return cats
    .map((cat: RawCategory): DeckEngineSection => ({
      title: cat.name,
      count: (cat.cards || []).length,
      cards: (cat.cards || []).map((n) => tileFor(n, ctx)),
      isGameChangers: !!cat.isHighlighted,
    }))
    .filter((s) => s.count > 0);
}

function transformCombos(deck: RawDeck, ctx: DeckCtx): DeckCombo[] {
  return (deck.synergies || []).map((s: RawSynergy) => {
    const srcs = s.sources || [];
    const preferred =
      srcs.find((x) => x.type === 'commanderspellbook') ||
      srcs.find((x) => x.type === 'edhrec') ||
      srcs[0];
    const srcLabel = preferred
      ? `${SRC_LABEL[preferred.type] || preferred.type} · ${preferred.name || preferred.detail || ''}`
          .trim()
          .replace(/\s*·\s*$/, '')
      : '';
    return {
      title: splitTitle(s.title),
      desc: s.description,
      cards: (s.cards || []).slice(0, 3).map((n) => tileFor(n, ctx)),
      src: srcLabel,
      tag: `${(s.cards || []).length}-CARD`,
    };
  });
}

// DEC-1000 — join deck.json `candidate_pins` to the pool entries the generator
// seated for them (DEC-992). The generator resolves a pin by mirror name or by
// front face, so the join accepts both. A pin with no seated entry was skipped
// upstream (wrong colour, already in the decklist, scores 0): nothing to show.
function transformPins(deck: RawDeck, pool: RawCandidate[]): DeckPin[] {
  const raw = Array.isArray(deck.candidate_pins) ? deck.candidate_pins : [];
  const pins: DeckPin[] = [];
  raw.forEach((pin) => {
    const name = typeof pin?.name === 'string' ? pin.name.trim() : '';
    if (!name) return;
    const idx = pool.findIndex((c) => c.pinned === true && (c.name === name || frontFace(c.name) === name));
    if (idx === -1 || pins.some((p) => p.card === pool[idx])) return;
    pins.push({
      name,
      reason: typeof pin.reason === 'string' ? pin.reason : '',
      card: pool[idx],
      rank: idx + 1,
      poolSize: pool.length,
    });
  });
  return pins;
}

function transformApothecary(bundle: RawDeckBundle): DeckApothecary | null {
  const { metrics, candidates } = bundle;
  if (!metrics || !candidates) return null;
  const pool = candidates.candidates || [];
  return {
    diagnosis: {
      score: metrics.global_health,
      scoreNormalized: metrics.global_health_normalized ?? null,
      confidenceMargin: metrics.confidence_margin,
      methodology: metrics.methodology || 'deck-metrics-v1',
      generatedAt: metrics.generated_at,
      mirrorUpdatedAt: candidates.scryfall_mirror_updated_at,
      components: metrics.metrics || {},
      winTurn: metrics.win_turn ?? null,
    },
    maladies: metrics.gaps || [],
    remedies: pool,
    pins: transformPins(bundle.deck, pool),
  };
}

function transformCurveAndFunc(deck: RawDeck): { curve: DeckCurveEntry[]; func: DeckFuncEntry[] } {
  const roleCounts: Record<string, number> = {};
  (deck.decklist || []).forEach((c) => {
    const role = c.primary_role || 'other';
    roleCounts[role] = (roleCounts[role] || 0) + (c.quantity ?? 1);
  });
  const entries = Object.entries(roleCounts).sort((a, b) => b[1] - a[1]);
  const maxRole = Math.max(1, ...entries.map(([, n]) => n));
  const curve: DeckCurveEntry[] = entries.slice(0, 8).map(([role, n]) => ({
    cmc: ROLE_LABEL[role] || role,
    n,
    peak: n === maxRole,
  }));
  const func: DeckFuncEntry[] = entries.map(([role, n]) => ({
    l: ROLE_LABEL[role] || role,
    n,
    pct: Math.round((n / maxRole) * 100),
  }));
  return { curve, func };
}

function transformTokens(deck: RawDeck): DeckToken[] {
  const raw = Array.isArray(deck.tokens) ? deck.tokens : [];
  return raw
    .filter((t): t is DeckToken => !!t && typeof (t as DeckToken).name === 'string' && (t as DeckToken).name.length > 0)
    .map((t) => ({ ...t, produced_by: Array.isArray(t.produced_by) ? t.produced_by : [] }));
}

function transformList(deck: RawDeck, ctx: DeckCtx): DeckListGroup[] {
  const byRole = new Map<string, RawDecklistCard[]>();
  (deck.decklist || []).forEach((c) => {
    const role = c.primary_role || 'other';
    const arr = byRole.get(role) ?? [];
    arr.push(c);
    byRole.set(role, arr);
  });
  // A commander (and a partner) is marked from the official Game Changers
  // list, as every card is. The deck's `gameChangers` count includes a
  // commander or partner on the list (check_game_changers.py), but no mark
  // reads that count.
  const commanderMeta = metaForName(deck.commander, ctx);
  const commanderTile: DeckCardTile = {
    n: deck.commander,
    gc: isGameChanger(deck.commander),
    mv: commanderMeta?.mana_cost || '—',
    price: '—',
    type: commanderMeta?.type_line || 'Commander',
  };
  if (typeof commanderMeta?.cmc === 'number') commanderTile.cmc = commanderMeta.cmc;
  const commanderTiles: DeckCardTile[] = [commanderTile];
  if (deck.partner) {
    const partnerMeta = metaForName(deck.partner, ctx);
    const partnerTile: DeckCardTile = {
      n: deck.partner,
      gc: isGameChanger(deck.partner),
      mv: partnerMeta?.mana_cost || '—',
      price: '—',
      type: partnerMeta?.type_line || 'Commander',
    };
    if (typeof partnerMeta?.cmc === 'number') partnerTile.cmc = partnerMeta.cmc;
    commanderTiles.push(partnerTile);
  }
  const groupName = deck.partner ? 'Commanders' : 'Commander';
  const groups: DeckListGroup[] = [{ name: groupName, cards: commanderTiles }];
  const qtySum = (cs: RawDecklistCard[]) => cs.reduce((n, c) => n + (c.quantity ?? 1), 0);
  const sortedRoles = [...byRole.entries()].sort((a, b) => {
    if (a[0] === 'land') return 1;
    if (b[0] === 'land') return -1;
    return qtySum(b[1]) - qtySum(a[1]);
  });
  for (const [role, cards] of sortedRoles) {
    groups.push({
      name: `${ROLE_LABEL[role] || role} (${qtySum(cards)})`,
      cards: cards.map((c) => {
        const hl = ctx.highlightsByName.get(c.name.toLowerCase());
        const meta = metaForName(c.name, ctx);
        const qty = c.quantity ?? 1;
        const tile: DeckCardTile = {
          n: c.name,
          mv: mvFromRow(c, meta),
          price: hl?.price || '—',
          type: c.type || meta?.type_line || '—',
          gc: isGameChanger(c.name),
          note: hl?.reason,
          ...(qty > 1 ? { qty } : {}),
        };
        if (typeof meta?.cmc === 'number') tile.cmc = meta.cmc;
        return tile;
      }),
    });
  }
  return groups;
}

/**
 * A source's url as parsed (`URL.href`), when it is an absolute http or https
 * address; the link uses that parsed address, so the address checked is the
 * address opened. Any other value (another scheme, a relative or malformed
 * address, a value that is not a string) is no url, so its row offers no link.
 * So is an address with a user name or password in it: the page would show them.
 */
function httpUrl(raw: unknown): string | undefined {
  if (typeof raw !== 'string') return undefined;
  let parsed: URL;
  try {
    parsed = new URL(raw);
  } catch {
    // Not an absolute address: no url.
    return undefined;
  }
  if (parsed.username || parsed.password) return undefined;
  return parsed.protocol === 'http:' || parsed.protocol === 'https:' ? parsed.href : undefined;
}

/** Normalize one raw deck bundle into the UI-facing DeckFull shape. */
export function normalizeDeck(bundle: RawDeckBundle, idx: number): DeckFull {
  const { id, index: idxEntry, deck, sim } = bundle;
  const ctx = buildCtx(deck, bundle.cardMetadata);
  const { curve, func } = transformCurveAndFunc(deck);

  const sources: DeckSourceRow[] = (deck.sources || []).map((s) => {
    const url = httpUrl(s.url);
    return {
      label: SRC_LABEL[s.type] || s.type || 'Source',
      name: s.name || s.detail || '',
      ...(url ? { url } : {}),
    };
  });

  const winRate = sim?.deckHealthScore?.score
    ? Math.round(sim.deckHealthScore.score)
    : null;
  const strategy = deck.guideContent?.strategyOverview || '';
  const flavor = strategy ? strategy.split(/(?<=[.!?])\s+/)[0] : '';

  return {
    idx,
    slug: id,
    deckName: deck.name,
    commander: deck.commander,
    partner: deck.partner || undefined,
    commanderMv: '—',
    type: `Commander · ${idxEntry.theme}`,
    colors: colorsToGlyphs(idxEntry.colors),
    bracket: normalizeBracket(deck.bracket),
    status: deck.status === 'brewing' ? 'brewing' : 'physical',
    pt: '—',
    winTurn: '—',
    winRate,
    flavor,
    oracle: [
      `Theme · ${idxEntry.theme}`,
      `Last verified · ${idxEntry.lastUpdatedSet ?? '—'}`,
    ],
    strategy,
    wincons: transformWincons(deck, ctx),
    engine: transformEngine(deck, ctx),
    combos: transformCombos(deck, ctx),
    apothecary: transformApothecary(bundle),
    curve,
    func,
    sources,
    list: transformList(deck, ctx),
    health: sim?.deckHealthScore || null,
    assessment: sim?.assessment || null,
    composition: sim?.deckComposition || null,
    sim: sim || null,
    rawDecklist: deck.decklist || [],
    physicalDecklist: expandToCopies(deck.decklist || []),
    synergies: (deck.synergies || []).map((s) => ({
      title: s.title || '',
      cards: s.cards || [],
      description: s.description || '',
    })),
    gameChangers: deck.gameChangers || 0,
    tokens: transformTokens(deck),
  };
}

/** Normalize an array of raw bundles. Filters out bundles missing a `deck`. */
export function normalizeDecks(bundles: RawDeckBundle[]): DeckFull[] {
  return bundles
    .filter((b): b is RawDeckBundle => !!b && !!b.deck)
    .map((b, i) => normalizeDeck(b, i + 1));
}

/** Build the lightweight selector list from normalized decks. */
export function buildDeckStubs(decks: DeckFull[]): DeckStub[] {
  return decks.map((d) => ({
    idx: d.idx,
    slug: d.slug,
    name: d.deckName,
    cmd: d.commander,
    partner: d.partner,
    colors: d.colors,
    bracket: d.bracket,
    hasDetail: true,
    status: d.status,
  }));
}
