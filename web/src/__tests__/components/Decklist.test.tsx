import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import {
  Decklist,
  byCmcThenName,
  groupByType,
  serializeFullList,
} from '../../components/organisms/Decklist';
import { cardCache } from '../../data/cardCache';
import { normalizeDeck } from '../../data/normalize';
import type { DeckCardTile, DeckListGroup, RawDeckBundle } from '../../data/types';

// Decklist subscribes to cardCache for cmc lookup. Reset between tests so
// background Scryfall fetches don't bleed across them; mocked fetch keeps
// jsdom from reaching the network.
beforeEach(() => {
  cardCache._reset();
  // Stall the Scryfall fetch — we don't want async cache writes to fire
  // re-renders (force()) after the test has finished asserting.
  vi.spyOn(globalThis, 'fetch').mockReturnValue(new Promise(() => {}));
});

afterEach(() => {
  vi.restoreAllMocks();
});

function tile(n: string, type: string, qty?: number, cmc?: number): DeckCardTile {
  return {
    n, mv: '—', type, gc: false,
    ...(qty ? { qty } : {}),
    ...(cmc != null ? { cmc } : {}),
  };
}

function group(name: string, cards: DeckCardTile[]): DeckListGroup {
  return { name, cards };
}

const SAMPLE_LIST: DeckListGroup[] = [
  group('Commander', [tile('Captain', 'Commander')]),
  group('Ramp (3)', [tile('Sol Ring', 'Artifact'), tile('Arcane Signet', 'Artifact')]),
  group('Removal (2)', [tile('Swords to Plowshares', 'Instant'), tile('Counterspell', 'Instant')]),
  group('Lands (4)', [
    tile('Plains', 'Land', 7),
    tile('Island', 'Land', 6),
    tile('Command Tower', 'Land'),
  ]),
  group('Threats (2)', [tile('Serra Angel', 'Creature'), tile('Bident of Thassa', 'Enchantment')]),
];

describe('byCmcThenName', () => {
  it('sorts by mana value ascending with alphabetical tiebreak', () => {
    const cards: DeckCardTile[] = [
      tile('Sol Ring', 'Artifact', undefined, 1),
      tile('Mox Diamond', 'Artifact', undefined, 0),
      tile('Black Lotus', 'Artifact', undefined, 0),
    ];
    expect([...cards].sort(byCmcThenName).map((c) => c.n)).toEqual([
      'Black Lotus', 'Mox Diamond', 'Sol Ring',
    ]);
  });

  it('treats missing cmc as 0 (collapses with lands to alpha tiebreak)', () => {
    const cards: DeckCardTile[] = [
      tile('Plains', 'Land'),
      tile('Command Tower', 'Land'),
      tile('Island', 'Land'),
    ];
    expect([...cards].sort(byCmcThenName).map((c) => c.n)).toEqual([
      'Command Tower', 'Island', 'Plains',
    ]);
  });

  it('orders mixed cmc subsection ascending', () => {
    const cards: DeckCardTile[] = [
      tile('Worldspine Wurm', 'Creature', undefined, 11),
      tile('Lightning Bolt', 'Instant', undefined, 1),
      tile('Counterspell', 'Instant', undefined, 2),
      tile('Birds of Paradise', 'Creature', undefined, 1),
    ];
    expect([...cards].sort(byCmcThenName).map((c) => c.n)).toEqual([
      'Birds of Paradise', 'Lightning Bolt', 'Counterspell', 'Worldspine Wurm',
    ]);
  });
});

describe('groupByType', () => {
  it('orders buckets per TYPE_ORDER and pins commander at top', () => {
    const out = groupByType(SAMPLE_LIST, 'Captain');
    expect(out.map((g) => g.name.split(' ')[0])).toEqual([
      'Commander', 'Creature', 'Artifact', 'Enchantment', 'Instant', 'Land',
    ]);
    expect(out[0].cards[0].n).toBe('Captain');
  });

  it('sorts cards within each bucket by mana value, alpha tiebreak', () => {
    const out = groupByType(SAMPLE_LIST, 'Captain');
    // No cmc on these tiles → all cmc=0 → alpha tiebreak.
    const artifacts = out.find((g) => g.name.startsWith('Artifact'))!;
    expect(artifacts.cards.map((c) => c.n)).toEqual(['Arcane Signet', 'Sol Ring']);
    const lands = out.find((g) => g.name.startsWith('Land'))!;
    expect(lands.cards.map((c) => c.n)).toEqual(['Command Tower', 'Island', 'Plains']);
  });

  it('ascends by cmc inside a bucket when cards expose it', () => {
    const list: DeckListGroup[] = [
      group('Commander', [tile('Captain', 'Commander')]),
      group('Threats', [
        tile('Worldspine Wurm', 'Creature', undefined, 11),
        tile('Birds of Paradise', 'Creature', undefined, 1),
        tile('Serra Angel', 'Creature', undefined, 5),
      ]),
    ];
    const out = groupByType(list, 'Captain');
    const creatures = out.find((g) => g.name.startsWith('Creature'))!;
    expect(creatures.cards.map((c) => c.n)).toEqual([
      'Birds of Paradise', 'Serra Angel', 'Worldspine Wurm',
    ]);
  });

  it('counts basics by quantity in the bucket header', () => {
    const out = groupByType(SAMPLE_LIST, 'Captain');
    const lands = out.find((g) => g.name.startsWith('Land'))!;
    // Plains x7 + Island x6 + Command Tower x1 = 14
    expect(lands.name).toBe('Land (14)');
  });

  it('pins commander + partner under "Commanders" plural (DEC-190)', () => {
    const listWithPartnerGroup: DeckListGroup[] = [
      group('Commanders', [tile('Leo', 'Commander'), tile('Don', 'Commander')]),
      group('Ramp (1)', [tile('Sol Ring', 'Artifact')]),
    ];
    const out = groupByType(listWithPartnerGroup, 'Leo', 'Don');
    expect(out[0].name).toBe('Commanders');
    expect(out[0].cards.map((c) => c.n)).toEqual(['Leo', 'Don']);
    // Commander tiles must not leak into the Artifact bucket.
    const artifacts = out.find((g) => g.name.startsWith('Artifact'))!;
    expect(artifacts.cards.map((c) => c.n)).toEqual(['Sol Ring']);
  });
});

describe('serializeFullList', () => {
  it('emits commander first, then alphabetical Nx CardName lines', () => {
    expect(serializeFullList(SAMPLE_LIST, 'Captain')).toBe(
      [
        '1x Captain',
        '1x Arcane Signet',
        '1x Bident of Thassa',
        '1x Command Tower',
        '1x Counterspell',
        '6x Island',
        '7x Plains',
        '1x Serra Angel',
        '1x Sol Ring',
        '1x Swords to Plowshares',
      ].join('\n'),
    );
  });

  it('is deterministic across calls', () => {
    expect(serializeFullList(SAMPLE_LIST, 'Captain')).toBe(
      serializeFullList(SAMPLE_LIST, 'Captain'),
    );
  });

  it('skips the synthetic Commander group cards', () => {
    const text = serializeFullList(SAMPLE_LIST, 'Captain');
    // Commander appears exactly once (as the leading "1x Captain" line).
    expect(text.match(/Captain/g)).toHaveLength(1);
  });

  it('emits partner on the second line and skips Commanders group cards (DEC-190)', () => {
    const listWithPartnerGroup: DeckListGroup[] = [
      group('Commanders', [tile('Leo', 'Commander'), tile('Don', 'Commander')]),
      group('Ramp (1)', [tile('Sol Ring', 'Artifact')]),
    ];
    const text = serializeFullList(listWithPartnerGroup, 'Leo', 'Don');
    expect(text.split('\n').slice(0, 2)).toEqual(['1x Leo', '1x Don']);
    // Each commander appears exactly once across the whole serialization.
    expect(text.match(/Leo/g)).toHaveLength(1);
    expect(text.match(/Don/g)).toHaveLength(1);
  });
});

describe('Decklist Game Changer marks, from deck data', () => {
  // The path a deck page takes: deck.json -> normalizeDeck -> the Manifest.
  // With `withVault`, the 99 hold Mana Vault, a highlighted Game Changer, and
  // `gameChangers` is 1; without it the 99 hold none and the count is 0. No
  // mark reads that count, so it is kept at the 99's own number here.
  function bundle(commander: string, withVault: boolean): RawDeckBundle {
    return {
      id: 'gc-check',
      index: { id: 'gc-check', name: 'GC Check', commander, colors: ['B'], theme: 'Test', bracket: '4' },
      deck: {
        id: 'gc-check',
        type: 'commander',
        name: 'GC Check',
        commander,
        bracket: '4',
        gameChangers: withVault ? 1 : 0,
        decklist: [
          ...(withVault ? [{ name: 'Mana Vault', type: 'Artifact', primary_role: 'ramp' }] : []),
          { name: 'Sol Ring', type: 'Artifact', primary_role: 'ramp' },
        ],
        highlights: withVault ? [{ name: 'Mana Vault', isGameChanger: true }] : [],
      },
      sim: null,
      metrics: null,
      candidates: null,
    };
  }

  function marks(commander: string, withVault: boolean) {
    const deck = normalizeDeck(bundle(commander, withVault), 1);
    const { container } = render(
      <MemoryRouter initialEntries={['/deck/gc-check']}>
        <Decklist list={deck.list} commander={deck.commander} />
      </MemoryRouter>,
    );
    return [...container.querySelectorAll('.gv1-dl-row')].map((row) => [
      row.getAttribute('data-card-name'),
      row.classList.contains('gv1-dl-gc'),
      row.querySelector('.gv1-dl-star')?.textContent ?? null,
      row.querySelector('.gv1-dl-name .gv1-sr-only')?.textContent ?? null,
    ]);
  }

  it('gives a commander that is not on the list no star and no "(Game Changer)" in a deck with a Game Changer', () => {
    expect(marks('Kwia Vigorbloom', true)).toEqual([
      ['Kwia Vigorbloom', false, null, null],
      ['Mana Vault', true, '★', ' (Game Changer)'],
      ['Sol Ring', false, null, null],
    ]);
  });

  it('gives a commander that is on the list the star and "(Game Changer)", with or without one in the 99', () => {
    expect(marks('Tergrid, God of Fright', false)).toEqual([
      ['Tergrid, God of Fright', true, '★', ' (Game Changer)'],
      ['Sol Ring', false, null, null],
    ]);
    expect(marks('Tergrid, God of Fright', true)).toEqual([
      ['Tergrid, God of Fright', true, '★', ' (Game Changer)'],
      ['Mana Vault', true, '★', ' (Game Changer)'],
      ['Sol Ring', false, null, null],
    ]);
  });

  it('gives a two-faced commander stored as "Front // Back" the star when its front face is on the list', () => {
    expect(marks("Tergrid, God of Fright // Tergrid's Lantern", false)).toEqual([
      ["Tergrid, God of Fright // Tergrid's Lantern", true, '★', ' (Game Changer)'],
      ['Sol Ring', false, null, null],
    ]);
  });
});

describe('Decklist type grouping of a list with no Commander group', () => {
  // groupByType builds the commander tiles itself when the list has no
  // Commander group; they follow the Game Changers list, as normalizeDeck does.
  const NO_COMMANDER_GROUP: DeckListGroup[] = [group('Ramp (1)', [tile('Sol Ring', 'Artifact')])];

  function commanderRows(commander: string, partner?: string) {
    const { container } = render(
      <MemoryRouter initialEntries={['/deck/x?manifest=type']}>
        <Decklist list={NO_COMMANDER_GROUP} commander={commander} partner={partner} />
      </MemoryRouter>,
    );
    const group = container.querySelector('.gv1-dl-group')!;
    return [...group.querySelectorAll('.gv1-dl-row')].map((row) => [
      row.getAttribute('data-card-name'),
      row.querySelector('.gv1-dl-star')?.textContent ?? null,
      row.querySelector('.gv1-dl-name .gv1-sr-only')?.textContent ?? null,
    ]);
  }

  it('stars a commander and a partner that are on the list', () => {
    expect(commanderRows("Tergrid, God of Fright // Tergrid's Lantern", 'Braids, Cabal Minion')).toEqual([
      ["Tergrid, God of Fright // Tergrid's Lantern", '★', ' (Game Changer)'],
      ['Braids, Cabal Minion', '★', ' (Game Changer)'],
    ]);
  });

  it('does not star a commander or a partner that is not on the list', () => {
    expect(commanderRows('Kwia Vigorbloom', 'Captain')).toEqual([
      ['Kwia Vigorbloom', null, null],
      ['Captain', null, null],
    ]);
  });

  it('marks each of a mixed pair by its own card: the commander on the list, the partner not', () => {
    expect(commanderRows("Tergrid, God of Fright // Tergrid's Lantern", 'Captain')).toEqual([
      ["Tergrid, God of Fright // Tergrid's Lantern", '★', ' (Game Changer)'],
      ['Captain', null, null],
    ]);
  });
});

describe('Decklist component', () => {
  function renderWith(initialEntry = '/deck/x') {
    return render(
      <MemoryRouter initialEntries={[initialEntry]}>
        <Decklist list={SAMPLE_LIST} commander="Captain" />
      </MemoryRouter>,
    );
  }

  it('renders role grouping by default', () => {
    renderWith();
    expect(screen.getByText(/sorted by function/)).toBeTruthy();
    const roleSwitch = screen.getByRole('switch', { name: /group by role/i });
    expect(roleSwitch.getAttribute('aria-checked')).toBe('true');
  });

  it('switches to type grouping when toggle is clicked', () => {
    renderWith();
    fireEvent.click(screen.getByRole('switch', { name: /group by type/i }));
    expect(screen.getByText(/sorted by type/)).toBeTruthy();
    expect(screen.getByText('Artifact (2)')).toBeTruthy();
    expect(screen.getByText('Land (14)')).toBeTruthy();
  });

  // 2026-12-01: deck records hold no hand-typed price, and a Manifest row has no price cell.
  it('renders each row as two cells, the name (star, "(Game Changer)", quantity) and the mana cost, and no price', () => {
    const list: DeckListGroup[] = [
      group('Commander', [tile('Captain', 'Commander')]),
      group('Ramp (8)', [
        { n: 'Mana Vault', mv: '{1}', type: 'Artifact', gc: true, cmc: 1 },
        { n: 'Plains', mv: 'LAND', type: 'Land', gc: false, qty: 7, cmc: 0 },
      ]),
    ];
    const { container } = render(
      <MemoryRouter initialEntries={['/deck/x']}>
        <Decklist list={list} commander="Captain" />
      </MemoryRouter>,
    );
    const row = (name: string) => container.querySelector(`.gv1-dl-row[data-card-name="${name}"]`)!;
    for (const name of ['Captain', 'Mana Vault', 'Plains']) {
      expect([...row(name).children].map((cell) => cell.className)).toEqual(['gv1-dl-name', 'gv1-dl-mv']);
    }
    expect(row('Captain').children[0].textContent).toBe('Captain');
    expect(row('Captain').children[1].textContent).toBe('—');
    expect(row('Mana Vault').children[0].textContent).toBe('★Mana Vault (Game Changer)');
    expect(row('Mana Vault').children[1].querySelector('[role="img"]')?.getAttribute('aria-label')).toBe(
      'Mana cost: 1 generic',
    );
    expect(row('Plains').children[0].textContent).toBe('Plains ×7');
    expect(row('Plains').children[1].textContent).toBe('LAND');
    expect(container.querySelector('.gv1-dl-price')).toBeNull();
  });

  it('respects ?manifest=type from URL', () => {
    renderWith('/deck/x?manifest=type');
    expect(screen.getByText(/sorted by type/)).toBeTruthy();
    const typeSwitch = screen.getByRole('switch', { name: /group by type/i });
    expect(typeSwitch.getAttribute('aria-checked')).toBe('true');
  });

  describe('copy button', () => {
    let writeText: ReturnType<typeof vi.fn>;

    beforeEach(() => {
      writeText = vi.fn().mockResolvedValue(undefined);
      Object.defineProperty(navigator, 'clipboard', {
        value: { writeText },
        configurable: true,
        writable: true,
      });
    });

    afterEach(() => {
      vi.useRealTimers();
    });

    it('copies the serialized full list and announces success', async () => {
      renderWith();
      const btn = screen.getByRole('button', { name: /copy decklist/i });
      fireEvent.click(btn);
      const expected = serializeFullList(SAMPLE_LIST, 'Captain');
      await vi.waitFor(() => {
        expect(writeText).toHaveBeenCalledWith(expected);
      });
      // Button reflects success and live region announces it.
      await screen.findByRole('button', { name: /copied/i });
      const live = document.querySelector('[role="status"]') as HTMLElement;
      expect(within(live).getByText(/copied to clipboard/i)).toBeTruthy();
    });

    it('shows failure badge when clipboard rejects', async () => {
      writeText.mockRejectedValueOnce(new Error('denied'));
      renderWith();
      const btn = screen.getByRole('button', { name: /copy decklist/i });
      fireEvent.click(btn);
      await screen.findByText(/failed/i);
    });
  });
});
