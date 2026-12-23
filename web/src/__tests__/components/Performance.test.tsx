import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { render, screen, within } from '@testing-library/react';
import { Performance } from '../../components/organisms/Performance';
import type { DeckCurveEntry, DeckSourceRow, RawAssessment } from '../../data/types';

// Eight chart columns with made-up counts: two pairs share a count.
const CURVE: DeckCurveEntry[] = [
  { cmc: 'Lands', n: 38, peak: true },
  { cmc: 'Ramp', n: 20, peak: false },
  { cmc: 'Engine', n: 14, peak: false },
  { cmc: 'Win-Cons', n: 10, peak: false },
  { cmc: 'Spot Removal', n: 4, peak: false },
  { cmc: 'Protection', n: 4, peak: false },
  { cmc: 'Board Wipes', n: 2, peak: false },
  { cmc: 'Recursion', n: 2, peak: false },
];

function renderChart(curve: DeckCurveEntry[]) {
  const { container } = render(
    <Performance curve={curve} func={[]} sources={[]} health={null} composition={null} assessment={null} />,
  );
  return [...container.querySelectorAll<HTMLElement>('.gv1-curve-col')];
}

function renderHead(assessment: RawAssessment | null, goldfishGames?: number, manaSimGames?: number) {
  const { container } = render(
    <Performance
      curve={[]}
      func={[]}
      sources={[]}
      health={null}
      composition={null}
      assessment={assessment}
      goldfishGames={goldfishGames}
      manaSimGames={manaSimGames}
    />,
  );
  return container;
}

// The heading note, or null when the heading has none.
const note = (container: HTMLElement) => container.querySelector('.gv1-section-head > .gv1-mono-xs');

// The heading note, which the case needs.
function requireNote(container: HTMLElement): Element {
  const found = note(container);
  if (!found) throw new Error('no heading note');
  return found;
}

// The MANA tile's lines, top to bottom.
function manaTile(container: HTMLElement): string[] {
  const tile = [...container.querySelectorAll('.gv1-kpi')].find((k) => k.firstElementChild?.textContent === 'MANA');
  if (!tile) throw new Error('no MANA tile');
  return [...tile.children].map((c) => c.textContent ?? '');
}

// A file's assessment with `share` as its manaAdequacyShare, whatever its shape:
// the app reads simulation.json as parsed, with no check of its types.
const withShare = (share: unknown): RawAssessment =>
  Object.assign(JSON.parse('{"manaAdequacy": "near adequate", "mulliganVerdict": "excellent"}'), { manaAdequacyShare: share });

describe('Performance header', () => {
  // The counts are written as approved ("10,000") whatever the browser's
  // locale. For each case a number formatted with no locale named comes out
  // German ("10.000"), so the cases fail on a count formatted in the
  // process's own locale, whichever locale the suite runs under.
  beforeEach(() => {
    const format = Number.prototype.toLocaleString;
    vi.spyOn(Number.prototype, 'toLocaleString').mockImplementation(function (
      this: number,
      locales?: Intl.LocalesArgument,
      options?: Intl.NumberFormatOptions,
    ) {
      return format.call(this, locales ?? 'de-DE', options);
    });
  });
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('names two game counts, each from its own simulation', () => {
    const counts = [...requireNote(renderHead(null, 2500, 40000)).querySelectorAll('.gv1-perf-count')].map((c) => c.textContent);
    // A no-break space after each separator keeps it beside its number.
    expect(counts).toEqual(['·\u00a02,500 goldfish games', '·\u00a040,000 mana-sim games']);
  });

  it('reads as the approved text', () => {
    expect(note(renderHead(null, 10000, 100000))).toHaveTextContent(/^· 10,000 goldfish games · 100,000 mana-sim games$/);
  });

  it('shows no count a file does not give', () => {
    expect(note(renderHead(null, undefined, 40000))).toHaveTextContent(/^· 40,000 mana-sim games$/);
    expect(note(renderHead(null, 2500, undefined))).toHaveTextContent(/^· 2,500 goldfish games$/);
    expect(note(renderHead(null))).toBeNull();
  });

  it('shows a count only when it is a whole number of 1 or more', () => {
    // A string, NaN, a negative count, zero and a fraction are each left out.
    for (const bad of [JSON.parse('"10000"'), Number.NaN, -5, 0, 2.5]) {
      expect(note(renderHead(null, bad, 40000)), String(bad)).toHaveTextContent(/^· 40,000 mana-sim games$/);
      expect(note(renderHead(null, 2500, bad)), String(bad)).toHaveTextContent(/^· 2,500 goldfish games$/);
    }
  });
});

describe('Performance MANA tile', () => {
  it('shows under the label the share that decided it, to one decimal', () => {
    expect(manaTile(renderHead(withShare({ turn: 5, manaTarget: 6, share: 50 })))).toEqual([
      'MANA',
      'near adequate',
      '50.0% of games have 6 or more mana on turn 5',
      'mulligan · excellent',
    ]);
    expect(manaTile(renderHead(withShare({ turn: 4, manaTarget: 7, share: 37.4 })))[2]).toBe(
      '37.4% of games have 7 or more mana on turn 4',
    );
    // A target of 0 is a whole number of 0 or more.
    expect(manaTile(renderHead(withShare({ turn: 4, manaTarget: 0, share: 100 })))[2]).toBe(
      '100.0% of games have 0 or more mana on turn 4',
    );
  });

  it('keeps the tile to the label and the mulligan line when a file has no share', () => {
    const container = renderHead({ manaAdequacy: 'light', mulliganVerdict: 'acceptable', commanderTiming: 'on curve' });
    expect(manaTile(container)).toEqual(['MANA', 'light', 'mulligan · acceptable']);
  });

  it('shows the share line only for turn 4 or 5, a target of 0 or more whole mana and a share from 0 to 100', () => {
    const bad: Record<string, unknown> = {
      'missing share': { turn: 4, manaTarget: 6 },
      'missing turn': { manaTarget: 6, share: 50.2 },
      'missing target': { turn: 4, share: 50.2 },
      'string share': { turn: 4, manaTarget: 6, share: '50.2' },
      'NaN share': { turn: 4, manaTarget: 6, share: Number.NaN },
      'negative share': { turn: 4, manaTarget: 6, share: -0.1 },
      'share over 100': { turn: 4, manaTarget: 6, share: 100.1 },
      'turn 6': { turn: 6, manaTarget: 6, share: 50.2 },
      'string turn': { turn: '4', manaTarget: 6, share: 50.2 },
      'fractional target': { turn: 4, manaTarget: 5.5, share: 50.2 },
      'negative target': { turn: 4, manaTarget: -1, share: 50.2 },
      'a number': 50.2,
    };
    for (const [label, share] of Object.entries(bad)) {
      expect(manaTile(renderHead(withShare(share))), label).toEqual(['MANA', 'near adequate', 'mulligan · excellent']);
    }
  });
});

describe('Performance source rows', () => {
  const SOURCES: DeckSourceRow[] = [
    { label: 'EDHREC', name: 'EDHREC — Kwia Vigorbloom', url: 'https://edhrec.com/commanders/kwia-vigorbloom' },
    { label: 'Analysis', name: 'Deck analysis' },
    { label: 'YouTube', name: 'The Command Zone 765', url: 'https://www.youtube.com/watch?v=8-vyTDVOOOE' },
    { label: 'Scryfall', name: '', url: 'https://scryfall.com/' },
  ];

  function renderSources(sources: DeckSourceRow[]) {
    const { container } = render(
      <Performance curve={[]} func={[]} sources={sources} health={null} composition={null} assessment={null} />,
    );
    return container;
  }

  it('makes "open" a link, opened in a new tab, for each source with a url', () => {
    renderSources(SOURCES);
    const links = screen.getAllByRole('link');
    expect(links.map((a) => a.getAttribute('href'))).toEqual([
      'https://edhrec.com/commanders/kwia-vigorbloom',
      'https://www.youtube.com/watch?v=8-vyTDVOOOE',
      'https://scryfall.com/',
    ]);
    // The name says what the link opens; a source with no name is named by its label.
    expect(links[0]).toHaveAccessibleName('Open EDHREC — Kwia Vigorbloom (opens in a new tab)');
    expect(links[1]).toHaveAccessibleName('Open The Command Zone 765 (opens in a new tab)');
    expect(links[2]).toHaveAccessibleName('Open Scryfall (opens in a new tab)');
    for (const a of links) {
      expect(a).toHaveTextContent(/^open →$/);
      expect(a.getAttribute('target')).toBe('_blank');
      expect(a.getAttribute('rel')).toBe('noreferrer');
      expect(a).toHaveClass('gv1-src-link');
    }
  });

  it('shows no "open" on a source with no url', () => {
    const rows = [...renderSources(SOURCES).querySelectorAll('.gv1-src-row')];
    expect(rows.map((r) => r.textContent)).toEqual([
      '01EDHRECEDHREC — Kwia Vigorbloomopen →',
      '02AnalysisDeck analysis',
      '03YouTubeThe Command Zone 765open →',
      '04Scryfallopen →',
    ]);
    expect(rows[1].querySelector('.gv1-src-link')).toBeNull();
    expect(within(rows[1] as HTMLElement).queryByRole('link')).toBeNull();
  });

  // the-white-forge has seven linked sources named "Scryfall card verification",
  // each on another card's page. Linked rows that share a name each name their
  // destination, the address as parsed (host with any "www." and port, path,
  // query, fragment; no decoding; a bare "/" path with nothing after it is left
  // out), in the link's name and under the source's name. A row whose name no
  // other linked row has stays as it is; so does a row with no url, and a row
  // with no url does not count as sharing a name.
  const SHARED: DeckSourceRow[] = [
    { label: 'Scryfall', name: 'Scryfall card verification', url: 'https://scryfall.com/card/msh/21/the-mind-stone' },
    { label: 'EDHREC', name: 'EDHREC — Kwia Vigorbloom', url: 'https://edhrec.com/commanders/kwia-vigorbloom' },
    { label: 'Scryfall', name: 'Scryfall card verification', url: 'https://scryfall.com/card/tla/10/appa-steadfast-guardian' },
    { label: 'Scryfall', name: 'Scryfall card verification' },
    { label: 'YouTube', name: 'Deck tech', url: 'https://www.youtube.com/watch?v=8-vyTDVOOOE' },
    { label: 'YouTube', name: 'Deck tech', url: 'https://www.youtube.com/watch?v=MRVoT72kHzg' },
    { label: 'EDHREC', name: 'Card page', url: 'https://edhrec.com/cards/s%C3%A9ance' },
    { label: 'EDHREC', name: 'Card page', url: 'https://edhrec.com/' },
    { label: 'Source', name: 'Card list', url: 'https://www.cards.example/a' },
    { label: 'Source', name: 'Card list', url: 'https://cards.example/a' },
    { label: 'Source', name: 'Card list', url: 'https://cards.example:8443/a#top' },
    { label: 'Source', name: 'Solo', url: 'https://solo.example/guide' },
    { label: 'Analysis', name: 'Solo' },
  ];

  it('names the destination of each linked row whose name another linked row shares', () => {
    renderSources(SHARED);
    const expected = [
      'Open Scryfall card verification, scryfall.com/card/msh/21/the-mind-stone (opens in a new tab)',
      'Open EDHREC — Kwia Vigorbloom (opens in a new tab)',
      'Open Scryfall card verification, scryfall.com/card/tla/10/appa-steadfast-guardian (opens in a new tab)',
      'Open Deck tech, www.youtube.com/watch?v=8-vyTDVOOOE (opens in a new tab)',
      'Open Deck tech, www.youtube.com/watch?v=MRVoT72kHzg (opens in a new tab)',
      'Open Card page, edhrec.com/cards/s%C3%A9ance (opens in a new tab)',
      'Open Card page, edhrec.com (opens in a new tab)',
      'Open Card list, www.cards.example/a (opens in a new tab)',
      'Open Card list, cards.example/a (opens in a new tab)',
      'Open Card list, cards.example:8443/a#top (opens in a new tab)',
      'Open Solo (opens in a new tab)',
    ];
    const links = screen.getAllByRole('link');
    expect(links).toHaveLength(expected.length);
    links.forEach((a, i) => expect(a).toHaveAccessibleName(expected[i]));
  });

  it('shows the destination under the name of those rows only', () => {
    const rows = [...renderSources(SHARED).querySelectorAll('.gv1-src-row')];
    expect(rows.map((r) => r.textContent)).toEqual([
      '01ScryfallScryfall card verificationscryfall.com/card/msh/21/the-mind-stoneopen →',
      '02EDHRECEDHREC — Kwia Vigorbloomopen →',
      '03ScryfallScryfall card verificationscryfall.com/card/tla/10/appa-steadfast-guardianopen →',
      '04ScryfallScryfall card verification',
      '05YouTubeDeck techwww.youtube.com/watch?v=8-vyTDVOOOEopen →',
      '06YouTubeDeck techwww.youtube.com/watch?v=MRVoT72kHzgopen →',
      '07EDHRECCard pageedhrec.com/cards/s%C3%A9anceopen →',
      '08EDHRECCard pageedhrec.comopen →',
      '09SourceCard listwww.cards.example/aopen →',
      '10SourceCard listcards.example/aopen →',
      '11SourceCard listcards.example:8443/a#topopen →',
      '12SourceSoloopen →',
      '13AnalysisSolo',
    ]);
    // The destination sits in the name's cell; a row with a unique name has the cells it had.
    expect(rows[0].children[2].querySelector('.gv1-src-dest')).toHaveTextContent('scryfall.com/card/msh/21/the-mind-stone');
    expect(rows.map((r) => r.querySelectorAll('.gv1-src-dest').length)).toEqual([1, 0, 1, 0, 1, 1, 1, 1, 1, 1, 1, 0, 0]);
    expect(rows[1].innerHTML).toBe(
      '<span class="gv1-mono-xs gv1-dim">02</span><span class="gv1-mono-xs gv1-rune">EDHREC</span>' +
        '<span class="gv1-serif-sm">EDHREC — Kwia Vigorbloom</span>' +
        '<a class="gv1-mono-xs gv1-dim gv1-src-link" href="https://edhrec.com/commanders/kwia-vigorbloom" target="_blank" rel="noreferrer" aria-label="Open EDHREC — Kwia Vigorbloom (opens in a new tab)">open<span aria-hidden="true"> →</span></a>',
    );
  });

  it('lets a destination line break after each "/" and nowhere else it adds', () => {
    const dests = [...renderSources(SHARED).querySelectorAll('.gv1-src-dest')];
    // [<wbr> count, "/" count] for each destination, in row order.
    expect(dests.map((d) => [d.querySelectorAll('wbr').length, (d.textContent ?? '').split('/').length - 1])).toEqual([
      [4, 4], [4, 4], [1, 1], [1, 1], [2, 2], [0, 0], [1, 1], [1, 1], [1, 1],
    ]);
    // Each <wbr> follows a "/".
    for (const d of dests) {
      for (const w of d.querySelectorAll('wbr')) expect(w.previousSibling?.textContent).toBe('/');
    }
  });
});

describe('Performance role chart', () => {
  it('renders each role with its count and its label', () => {
    const cols = renderChart(CURVE);

    expect(cols).toHaveLength(CURVE.length);
    cols.forEach((col, i) => {
      expect(col.querySelector('.gv1-curve-n')).toHaveTextContent(new RegExp(`^${CURVE[i].n}$`));
      expect(col.querySelector('.gv1-curve-l')).toHaveTextContent(CURVE[i].cmc);
    });
  });

  // The count is positioned from the top of its own bar (DEC-1064). Outside
  // the bar it has no positioned ancestor in the chart and lands at the top
  // of the page, under the topbar. It is set in the 11px mono type of the
  // labels (DEC-1074): the spec reads its line's height, not its face.
  it('puts each count inside its bar', () => {
    for (const col of renderChart(CURVE)) {
      const bar = col.querySelector('.gv1-curve-bar')!;
      const count = col.querySelector<HTMLElement>('.gv1-curve-n');
      expect(bar).toContainElement(count);
      expect(count).toHaveClass('gv1-mono-xs');
    }
  });

  it('sizes each bar by its share of the largest count and marks the peak', () => {
    const cols = renderChart(CURVE);
    const bar = (i: number) => cols[i].querySelector<HTMLElement>('.gv1-curve-bar')!;

    expect(bar(0).style.height).toBe('100%');
    expect(parseFloat(bar(1).style.height)).toBeCloseTo((20 / 38) * 100, 5);
    expect(bar(4).style.height).toBe(bar(5).style.height);
    expect(cols.map((c) => c.classList.contains('gv1-peak'))).toEqual(CURVE.map((c) => c.peak));
  });

  it('keeps a role with no cards: a 0 count on a bar of no height', () => {
    const cols = renderChart([...CURVE.slice(0, 7), { cmc: 'Tutors', n: 0, peak: false }]);
    const empty = cols[7];

    expect(empty.querySelector('.gv1-curve-n')).toHaveTextContent(/^0$/);
    expect(empty.querySelector<HTMLElement>('.gv1-curve-bar')!.style.height).toBe('0%');
  });
});
