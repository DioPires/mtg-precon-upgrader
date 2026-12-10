// Owner decision 2026-12-10: the published data holds no vendor prices. The Commander Spellbook
// derivative files hold none of Spellbook's vendor price fields (VENDOR_PRICE_KEYS: a variant's
// `prices` object and the vendor names its members had) at any depth. The files read: every
// data/commanders/*/spellbook-combos.json and every .json file under data/spellbook/, its
// subfolders included (the detail shards that sync_spellbook_combos.py --emit-details writes to
// data/spellbook/details/, which .gitignore does not ignore). The Scryfall market-price index
// data/spellbook/price-index.json, a different file with its own purpose, lies in that folder and
// is read too: it holds none of these keys (its prices are arrays under card names), so it is not
// excluded. This reads the repository tree, shard folders included, which a served site cannot
// list; it runs in web-ci, which gates deployment.

import { existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';

const here = dirname(fileURLToPath(import.meta.url));
const repoRoot = resolve(here, '..', '..', '..', '..'); // web/src/__tests__/data → repo root

const VENDOR_PRICE_KEYS = new Set(['prices', 'cardkingdom', 'cardmarket', 'tcgplayer']);

/** Every .json file under `dir`, at any depth. */
function jsonFilesUnder(dir: string): string[] {
  return readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    const path = join(dir, entry.name);
    if (entry.isDirectory()) return jsonFilesUnder(path);
    return entry.isFile() && entry.name.endsWith('.json') ? [path] : [];
  });
}

/** The path of every object member named one of VENDOR_PRICE_KEYS in `value`, at any depth. */
function keyPaths(value: unknown, path: string): string[] {
  if (Array.isArray(value)) return value.flatMap((item, i) => keyPaths(item, `${path}[${i}]`));
  if (value === null || typeof value !== 'object') return [];
  return Object.entries(value).flatMap(([key, item]) => [
    ...(VENDOR_PRICE_KEYS.has(key) ? [`${path}.${key}`] : []),
    ...keyPaths(item, `${path}.${key}`),
  ]);
}

/** The files read under `root` and, for each vendor price key found, "<file>: <key path>". */
function vendorPriceKeys(root: string): { files: string[]; found: string[] } {
  const commanders = join(root, 'data', 'commanders');
  const deckFiles = readdirSync(commanders, { withFileTypes: true })
    .filter((entry) => entry.isDirectory())
    .map((entry) => join(commanders, entry.name, 'spellbook-combos.json'))
    .filter((path) => existsSync(path));
  const files = [...deckFiles, ...jsonFilesUnder(join(root, 'data', 'spellbook'))].map((path) =>
    relative(root, path),
  );
  const found = files.flatMap((file) =>
    keyPaths(JSON.parse(readFileSync(join(root, file), 'utf-8')), '$').map((p) => `${file}: ${p}`),
  );
  return { files, found };
}

describe('Spellbook derivative files hold no vendor prices', () => {
  it('finds no vendor price key in any committed Spellbook file', () => {
    const { files, found } = vendorPriceKeys(repoRoot);

    expect(files.filter((file) => file.endsWith('spellbook-combos.json')).length).toBeGreaterThan(0);
    expect(files).toContain(join('data', 'spellbook', 'matcher-index.json'));
    expect(found.slice(0, 10)).toEqual([]);
  });

  it('names the file and key path of a vendor price key in a deck file and in a nested shard', () => {
    const root = mkdtempSync(join(tmpdir(), 'spellbook-prices-'));
    try {
      mkdirSync(join(root, 'data', 'commanders', 'deck-a'), { recursive: true });
      mkdirSync(join(root, 'data', 'spellbook', 'details'), { recursive: true });
      writeFileSync(
        join(root, 'data', 'commanders', 'deck-a', 'spellbook-combos.json'),
        JSON.stringify({ included: [{ id: '1-2', prices: { tcgplayer: 'x' } }], nearMisses: [] }),
      );
      writeFileSync(join(root, 'data', 'spellbook', 'matcher-index.json'), JSON.stringify({ meta: {} }));
      writeFileSync(
        join(root, 'data', 'spellbook', 'details', '00.json'),
        JSON.stringify({ variants: [{ id: '1-2', cardmarket: 'x' }, { id: '2-3', cardkingdom: 'x' }] }),
      );

      expect(vendorPriceKeys(root).found).toEqual([
        `${join('data', 'commanders', 'deck-a', 'spellbook-combos.json')}: $.included[0].prices`,
        `${join('data', 'commanders', 'deck-a', 'spellbook-combos.json')}: $.included[0].prices.tcgplayer`,
        `${join('data', 'spellbook', 'details', '00.json')}: $.variants[0].cardmarket`,
        `${join('data', 'spellbook', 'details', '00.json')}: $.variants[1].cardkingdom`,
      ]);
    } finally {
      rmSync(root, { recursive: true, force: true });
    }
  });
});
