// DEC-568 — brewing-deck usage renders in its own section, never merged into
// the built-deck list, and never counted in USED IN.

import { describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { CardAtlas } from '../../components/organisms/CardAtlas';
import type { DeckFull } from '../../data/types';

function makeDeck(over: Partial<DeckFull>): DeckFull {
  return {
    idx: 1,
    slug: 'alpha',
    deckName: 'Alpha',
    commander: 'Commander A',
    commanderMv: '—',
    type: 'Commander · Theme',
    colors: '🔴',
    bracket: '4',
    status: 'physical',
    pt: '—',
    winTurn: '—',
    winRate: null,
    flavor: '',
    oracle: [],
    strategy: '',
    wincons: [],
    engine: [],
    combos: [],
    apothecary: null,
    curve: [],
    func: [],
    sources: [],
    list: [],
    health: null,
    assessment: null,
    composition: null,
    sim: null,
    rawDecklist: [],
    physicalDecklist: [],
    synergies: [],
    gameChangers: 0,
    tokens: [],
    ...over,
  };
}

const DECKS: DeckFull[] = [
  makeDeck({
    slug: 'physical-deck',
    deckName: 'Physical Tome',
    commander: 'Commander P',
    status: 'physical',
    rawDecklist: [{ name: 'Sol Ring', type: 'Artifact', primary_role: 'ramp' }],
  }),
  makeDeck({
    slug: 'brewing-deck',
    deckName: 'Brewing Tome',
    commander: 'Commander B',
    status: 'brewing',
    rawDecklist: [
      { name: 'Sol Ring', type: 'Artifact', primary_role: 'ramp' },
      { name: 'Teferi, Hero of Dominaria', type: 'Planeswalker', primary_role: 'engine' },
    ],
  }),
];

function renderAtlas(decks: DeckFull[] = DECKS) {
  // The suggestion list is local-first; block the Scryfall fallback so the
  // debounced fetch cannot bleed into assertions.
  vi.stubGlobal('fetch', vi.fn(async () => ({ ok: false, json: async () => ({}) })));
  return render(
    <MemoryRouter>
      <CardAtlas decks={decks} />
    </MemoryRouter>,
  );
}

function search(name: string) {
  const input = screen.getByLabelText('card name');
  fireEvent.change(input, { target: { value: name } });
  fireEvent.keyDown(input, { key: 'Enter' });
}

/** The `<div>` holding a header stat, located by its label. */
function stat(label: string): HTMLElement {
  return screen.getByText(label).parentElement as HTMLElement;
}

describe('CardAtlas brewing section (DEC-568)', () => {
  it('counts only built decks in USED IN and reports brewing separately', () => {
    renderAtlas();
    search('Sol Ring');

    expect(within(stat('USED IN')).getByText('1')).toBeTruthy();
    expect(within(stat('BREWING')).getByText('1')).toBeTruthy();

    // Both decks are listed, but in separate sections.
    expect(screen.getByText('Physical Tome')).toBeTruthy();
    const brewingSection = screen.getByRole('region', { name: /IN BREWING DECKS/i });
    expect(within(brewingSection).getByText('Brewing Tome')).toBeTruthy();
    expect(within(brewingSection).queryByText('Physical Tome')).toBeNull();
  });

  it('shows a brewing-only card with an empty built list and a brewing row', () => {
    renderAtlas();
    search('Teferi, Hero of Dominaria');

    expect(within(stat('USED IN')).getByText('0')).toBeTruthy();
    expect(within(stat('BREWING')).getByText('1')).toBeTruthy();
    expect(screen.getByText(/only appears in the brewing deck below\./i)).toBeTruthy();

    const brewingSection = screen.getByRole('region', { name: /IN BREWING DECKS/i });
    expect(within(brewingSection).getByText('Brewing Tome')).toBeTruthy();
    expect(within(brewingSection).getByText('Engine')).toBeTruthy();
  });

  it('omits the brewing section for a card no brewing deck uses', () => {
    renderAtlas();
    search('Commander P');

    expect(within(stat('USED IN')).getByText('1')).toBeTruthy();
    expect(within(stat('BREWING')).getByText('—')).toBeTruthy();
    expect(screen.queryByRole('region', { name: /IN BREWING DECKS/i })).toBeNull();
  });

  it('badges brewing-only names in the autocomplete instead of falling through to Scryfall', () => {
    renderAtlas();
    const input = screen.getByLabelText('card name');
    fireEvent.change(input, { target: { value: 'Teferi' } });

    const option = screen.getByRole('option', { name: /Teferi, Hero of Dominaria/ });
    expect(within(option).getByText('brewing')).toBeTruthy();
    expect(within(option).queryByText('scryfall')).toBeNull();

    fireEvent.change(input, { target: { value: 'Sol Ring' } });
    const built = screen.getByRole('option', { name: /Sol Ring/ });
    expect(within(built).getByText('in tomes')).toBeTruthy();
  });
});

describe('CardAtlas counts agree with their nouns', () => {
  const subtitle = (container: HTMLElement) =>
    container.querySelector('.gv1-atlas-sub')?.textContent;

  // The built and brewing counts differ in each case, so a noun that read the
  // other count would fail.
  it('reads one built tome beside two brews', () => {
    const { container } = renderAtlas([
      ...DECKS,
      makeDeck({
        slug: 'brewing-two',
        deckName: 'Second Brew',
        status: 'brewing',
        rawDecklist: [{ name: 'Teferi, Hero of Dominaria', type: 'Planeswalker', primary_role: 'engine' }],
      }),
    ]);

    expect(subtitle(container)).toBe(
      'Type any card. The Atlas charts which of your 1 built tome already uses it, ' +
        'what role it plays, and whether you own a copy — with your 2 brews listed separately.',
    );

    search('Teferi, Hero of Dominaria');
    expect(screen.getByText(/only appears in the brewing decks below\./i)).toBeTruthy();
  });

  it('reads two built tomes beside one brew', () => {
    const { container } = renderAtlas([
      ...DECKS,
      makeDeck({ slug: 'physical-two', deckName: 'Second Tome', status: 'physical' }),
    ]);

    expect(subtitle(container)).toBe(
      'Type any card. The Atlas charts which of your 2 built tomes already use it, ' +
        'what role it plays, and whether you own a copy — with your 1 brew listed separately.',
    );

    search('Teferi, Hero of Dominaria');
    expect(screen.getByText(/only appears in the brewing deck below\./i)).toBeTruthy();
  });

  // The brewing-only message counts the brewing decks that list the card, not
  // every brewing deck in the catalogue.
  it('names one brewing deck below when only one of two brews lists the card', () => {
    const { container } = renderAtlas([
      ...DECKS,
      makeDeck({
        slug: 'brewing-two',
        deckName: 'Second Brew',
        status: 'brewing',
        rawDecklist: [{ name: 'Arcane Signet', type: 'Artifact', primary_role: 'ramp' }],
      }),
    ]);

    expect(subtitle(container)).toBe(
      'Type any card. The Atlas charts which of your 1 built tome already uses it, ' +
        'what role it plays, and whether you own a copy — with your 2 brews listed separately.',
    );

    search('Teferi, Hero of Dominaria');
    expect(screen.getByText(/only appears in the brewing deck below\./i)).toBeTruthy();
  });
});
