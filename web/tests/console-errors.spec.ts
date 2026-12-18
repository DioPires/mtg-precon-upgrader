// No page of the app throws or logs an error while it loads.
//
// scripts/smoke_test.sh once opened the home page and every deck page and
// failed on a JavaScript console error; that half had tested nothing since the
// React cutover and left the script on 2026-12-17. This spec takes its place.
// It opens `/` (which sends to /codex), each route of src/App.tsx that takes no
// parameter, an unknown path (the not-found page), and the deck guide
// (/deck/:id) and scrying page (/scrying/:id) of every deck in data/index.json;
// /m/:id and /mobile/:id only redirect and stay out. Each visit gets a page of
// its own in the test's context (the fixture's Scryfall stub and checks are on
// the context, so they hold for it). The visit navigates (up to READY_MS),
// waits up to READY_MS for each selector of the page's loaded signal (a
// selector another spec waits on, where one exists), then up to IDLE_MS for Playwright's
// network idle, checks that the page ended on the path it asked for, and
// closes the page. It reports, with the path, each uncaught exception
// (`pageerror`) and error-level console message the page raised until then, a
// navigation, loaded signal or network idle that never came, and a page that
// ended elsewhere, and asserts once per test, so a route that fails in one of
// those ways does not hide the others.
//
// Playwright's network idle is the document's first 500 ms with no request in
// flight. Waiting for it returns at once when it has already come, so on a
// slow render it can come before the loaded signal. A visit is therefore
// observed until both have come, with no guaranteed interval after that: an
// error raised later is not seen. Examples: a card lookup batch that the limiter
// sends 1,200 ms after the one before, the Combo Lab's completion run, and
// work a page starts on mount that outlasts both, such as the deck selector's
// smooth scroll of the active pill into view. That later work has its own
// specs, which check what it does but not the console:
// dec1131-card-batches.spec.ts for the price and lookup batches,
// combo-lab.spec.ts for the completion run, and dec1048-selector-rail.spec.ts
// and dec1008-root-overflow.spec.ts, which wait for the selector's scrolls to
// settle and check where the track and the page end.
//
// web/index.html loads the Google Fonts stylesheet. The spec answers both font
// hosts with an empty 200, so an unreachable font host logs no error; the
// fixture's `fonts: 'blocked'` aborts the requests, which would log one.

import { readFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { errors, expect, test, type BrowserContext } from './support/test';

const DATA = resolve(dirname(fileURLToPath(import.meta.url)), '..', '..', 'data');
const DECK_IDS = (
  JSON.parse(readFileSync(resolve(DATA, 'index.json'), 'utf8')) as { commanders: { id: string }[] }
).commanders.map((c) => c.id);

// A loaded signal shows in about 1 s here. 15 s is three times the 5 s that
// the suite's own expect() calls get, for CI's 2-core runner at 2 workers.
const READY_MS = 15_000;
const IDLE_MS = 15_000;
const FONT_HOSTS = ['fonts.googleapis.com', 'fonts.gstatic.com'];

interface Visit {
  path: string;
  /** The path the page must end on; the path itself when absent. */
  endsOn?: string;
  loaded: string[];
}

const CODEX_LOADED = ['.gv1-codex-grid .gv1-codex-card'];

const ROUTES: Visit[] = [
  { path: '/', endsOn: '/codex', loaded: CODEX_LOADED },
  { path: '/codex', loaded: CODEX_LOADED },
  { path: '/atlas', loaded: ['text=Start typing'] },
  { path: '/compare', loaded: ['.gv1-cmp-row'] },
  { path: '/shopping', loaded: ['.gv1-shop-row'] },
  { path: '/combos', loaded: ['.gv1-lab-summary .gv1-lab-stat'] },
  { path: '/_dev', loaded: ['.gv1-dev'] },
  { path: '/no-such-surface', loaded: ['h1#nf-title'] },
];

const deckVisits = (id: string): Visit[] => [
  // The deck guide's loaded signal, as in dec1008-root-overflow.spec.ts.
  { path: `/deck/${id}`, loaded: ['.gv1-perf-grid', '.gv1-selector-track .gv1-active'] },
  // The scrying page's, as in dec181-qa.spec.ts and dec1190-glyph-names.spec.ts.
  { path: `/scrying/${id}`, loaded: ['[data-gv1-screen="scrying"]'] },
];

/** The longest the visits can take when every wait runs to its bound, and a margin. */
const timeoutFor = (visits: Visit[]) =>
  visits.reduce((sum, v) => sum + READY_MS + v.loaded.length * READY_MS + IDLE_MS, 0) + 30_000;

/** A wait that ends in Playwright's timeout becomes a line; any other failure stops the test. */
async function waitOrNote(lines: string[], line: string, wait: () => Promise<void>): Promise<boolean> {
  try {
    await wait();
    return true;
  } catch (error) {
    if (!(error instanceof errors.TimeoutError)) throw error;
    lines.push(line);
    return false;
  }
}

/** Opens one visit on a page of its own and returns what went wrong, each line led by the path. */
async function visit(context: BrowserContext, v: Visit): Promise<string[]> {
  const lines: string[] = [];
  const page = await context.newPage();
  try {
    page.on('pageerror', (error) => lines.push(`${v.path}: uncaught ${error.name}: ${error.message}`));
    page.on('console', (message) => {
      if (message.type() !== 'error') return;
      const where = message.location().url;
      lines.push(`${v.path}: console.error: ${message.text()}${where ? ` (at ${where})` : ''}`);
    });
    // Any failure of the navigation, a timeout or not, ends the visit as a line,
    // so the lines of the earlier visits and the later visits still count.
    try {
      await page.goto(v.path, { timeout: READY_MS });
    } catch (error) {
      lines.push(`${v.path}: navigation failed: ${(error instanceof Error ? error.message : String(error)).split('\n')[0]}`);
      return lines;
    }
    let ready = true;
    for (const selector of v.loaded) {
      ready = await waitOrNote(lines, `${v.path}: loaded signal ${selector} never showed`, () =>
        page.locator(selector).first().waitFor({ timeout: READY_MS }),
      );
      if (!ready) break;
    }
    if (ready) {
      await waitOrNote(lines, `${v.path}: network idle never came`, () =>
        page.waitForLoadState('networkidle', { timeout: IDLE_MS }),
      );
    }
    const endedOn = new URL(page.url()).pathname;
    if (endedOn !== (v.endsOn ?? v.path)) lines.push(`${v.path}: ended on ${endedOn}`);
    return lines;
  } finally {
    await page.close();
  }
}

async function visitAll(context: BrowserContext, visits: Visit[]): Promise<string[]> {
  await context.route(
    (url) => FONT_HOSTS.includes(url.hostname),
    (route) => route.fulfill({ status: 200, contentType: 'text/css', body: '' }),
  );
  const lines: string[] = [];
  for (const v of visits) lines.push(...(await test.step(v.path, () => visit(context, v))));
  return lines;
}

test('every route with no parameter, and the not-found page, load with no error', async ({ context }) => {
  test.setTimeout(timeoutFor(ROUTES));
  expect(await visitAll(context, ROUTES), 'Errors, by route').toEqual([]);
});

for (const id of DECK_IDS) {
  test(`${id}: the deck guide and scrying page load with no error`, async ({ context }) => {
    const visits = deckVisits(id);
    test.setTimeout(timeoutFor(visits));
    expect(await visitAll(context, visits), 'Errors, by route').toEqual([]);
  });
}
