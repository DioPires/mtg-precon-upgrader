// The Game Changer marks a deck page shows: a star and "(Game Changer)" on
// each card of the official list (data/gameChangers.ts), in the Manifest and
// in the card tiles of the other sections. The path a deck page takes:
// deck.json -> normalizeDeck -> the section. stampede-acres' highlights flag
// none of its seven Game Changers; this deck has its shape: Smothering Tithe,
// Seedborn Muse and a two-faced Tergrid are on the list and none is flagged
// true (Smothering Tithe's highlight says `isGameChanger: false`), and Sol
// Ring is flagged true in highlights but is not on the list.

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { Combos } from '../../components/organisms/Combos';
import { Decklist } from '../../components/organisms/Decklist';
import { Engine } from '../../components/organisms/Engine';
import { WinCons } from '../../components/organisms/WinCons';
import { cardCache } from '../../data/cardCache';
import { normalizeDeck } from '../../data/normalize';
import type { DeckFull, RawDeckBundle } from '../../data/types';

beforeEach(() => {
  cardCache._reset();
  // No card lookup answers: the tiles and rows render from the deck alone.
  vi.spyOn(globalThis, 'fetch').mockReturnValue(new Promise(() => {}));
});

afterEach(() => {
  vi.restoreAllMocks();
});

const TERGRID = "Tergrid, God of Fright // Tergrid's Lantern";

function deck(): DeckFull {
  const bundle: RawDeckBundle = {
    id: 'gc-shape',
    index: { id: 'gc-shape', name: 'GC Shape', commander: 'Baylen, the Haymaker', colors: ['R', 'G', 'W'], theme: 'Tokens', bracket: '4' },
    deck: {
      id: 'gc-shape',
      type: 'commander',
      name: 'GC Shape',
      commander: 'Baylen, the Haymaker',
      bracket: '4',
      gameChangers: 3,
      decklist: [
        { name: 'Smothering Tithe', type: 'Enchantment', primary_role: 'ramp' },
        { name: 'Sol Ring', type: 'Artifact', primary_role: 'ramp' },
        { name: 'Seedborn Muse', type: 'Creature', primary_role: 'engine' },
        { name: TERGRID, type: 'Creature', primary_role: 'wincon' },
        { name: 'Forest', type: 'Land', primary_role: 'land', quantity: 5 },
      ],
      highlights: [
        { name: 'Sol Ring', isGameChanger: true },
        { name: 'Smothering Tithe', isGameChanger: false },
      ],
      categories: [
        { name: 'Ramp', cards: ['Smothering Tithe', 'Sol Ring'] },
        { name: 'Threats', cards: [TERGRID, 'Seedborn Muse'] },
      ],
      winConditions: [{ title: 'Untap lock', description: '', cards: ['Seedborn Muse', 'Sol Ring'] }],
      synergies: [{ title: 'Untap step', description: '', cards: ['Seedborn Muse', 'Smothering Tithe'] }],
    },
    sim: null,
    metrics: null,
    candidates: null,
  };
  return normalizeDeck(bundle, 1);
}

/** [name, star, screen-reader label] of each element, in page order. */
function marks(els: Element[], star: string, label: string): (string | null)[][] {
  return els.map((el) => [
    el.getAttribute('data-card-name'),
    el.querySelector(star)?.textContent ?? null,
    el.querySelector(label)?.textContent ?? null,
  ]);
}

const GC = ['★', ' (Game Changer)'];
const NONE = [null, null];

describe('Game Changer marks on a deck page, from deck data', () => {
  it('stars exactly the cards on the list in the Manifest', () => {
    const d = deck();
    const { container } = render(
      <MemoryRouter initialEntries={['/deck/gc-shape']}>
        <Decklist list={d.list} commander={d.commander} />
      </MemoryRouter>,
    );
    expect(marks([...container.querySelectorAll('.gv1-dl-row')], '.gv1-dl-star', '.gv1-dl-name > .gv1-sr-only')).toEqual([
      ['Baylen, the Haymaker', ...NONE],
      ['Smothering Tithe', ...GC],
      ['Sol Ring', ...NONE],
      ['Seedborn Muse', ...GC],
      [TERGRID, ...GC],
      ['Forest', ...NONE],
    ]);
  });

  it('stars the same cards in the Engine, Win Conditions and Combos tiles', () => {
    const d = deck();
    const tiles = (root: Element) =>
      marks([...root.querySelectorAll('.gv1-card-tile')], '.gv1-card-tile-gc', '.gv1-card-tile-body > .gv1-sr-only');

    const engine = render(<Engine engine={d.engine} />);
    const engineMarks = [tiles(engine.container)];
    fireEvent.click(screen.getByRole('tab', { name: /Threats/ }));
    engineMarks.push(tiles(engine.container));
    engine.unmount();
    expect(engineMarks).toEqual([
      [['Smothering Tithe', ...GC], ['Sol Ring', ...NONE]],
      [[TERGRID, ...GC], ['Seedborn Muse', ...GC]],
    ]);

    const wincons = render(<WinCons wincons={d.wincons} />);
    expect(tiles(wincons.container)).toEqual([['Seedborn Muse', ...GC], ['Sol Ring', ...NONE]]);
    wincons.unmount();

    const combos = render(<Combos combos={d.combos} />);
    expect(tiles(combos.container)).toEqual([['Seedborn Muse', ...GC], ['Smothering Tithe', ...GC]]);
  });
});
