# MTG Precon Upgrader

The Grimoire: a web app with recommended Magic: The Gathering Commander deck builds at Brackets 3 to 5, with card recommendations, synergies, combos and shopping lists. Built with the official Commander brackets in mind.

## Features

- **Interactive Web Interface** - Browse commander deck guides with card previews
- **Card Categorization** - Clear organization of additions, synergies, and their strategic purposes
- **Combo Lab** - Per-deck combos from Commander Spellbook, plus synergy and loop candidates
- **Commander Brackets Aware** - All decks are designed with the Commander Brackets format in mind
- **Shopping Lists** - Pre-formatted lists ready for deck-building sites

## Quick Start

```bash
# Clone the repository
git clone https://github.com/DioPires/mtg-precon-upgrader.git
cd mtg-precon-upgrader/web

# Install and run the app
npm install
npm run dev      # http://localhost:5173
```

Python scripts run from the repository root with `uv`; the card-pool, metrics and validator scripts need the local Scryfall mirror first: `uv run python scripts/refresh_scryfall_mirror.py`. `AGENTS.md` lists the build, test and data commands.

## Project Structure

```
mtg-precon-upgrader/
├── web/                    # The Grimoire: Vite + React + TypeScript app
├── data/
│   ├── index.json          # Deck catalog
│   ├── game-changers.json  # Official Game Changers list
│   └── commanders/{id}/    # Per-deck data: deck, simulation, metrics, candidates, Combo Lab files
├── scripts/                # Python tools: card pool, simulation, metrics, validators
├── mcp-servers/            # Local MCP servers: Scryfall, Commander Spellbook, Archidekt, YouTube
├── docs/                   # Methodology docs
└── legacy/                 # Archived vanilla-JS app from before the DEC-149 cutover
```

## Decks

`data/index.json` catalogs 19 decks: 16 built and 3 still brewing. The app lists them all.

## Commander Brackets

This project follows the official Commander brackets ([Commander Brackets Beta Update, December 14, 2026](https://magic.wizards.com/en/news/announcements/commander-brackets-beta-update-december-14-2026)). Each deck is labelled 3, 4 or 5. The label is the owner's call, never below the deck's floor: the lowest bracket whose printed limits the deck meets (`scripts/bracket_lib.py`):

- **Bracket 3** - up to 3 Game Changers, none of them fast mana; no two-card combo; no mass land denial
- **Bracket 4** - up to 6 Game Changers, up to 3 of them fast mana; two-card combos allowed; no mass land denial
- **Bracket 5** - no limit

`scripts/check_game_changers.py` reports each deck's floor. The project's bar is Bracket 4 (see [`data/bracket-philosophy.md`](data/bracket-philosophy.md)); two decks are labelled 3.

## Technical Details

- **Frontend:** React 18 + Vite + TypeScript single-page app in `web/`; global CSS with design tokens; no backend
- **Data:** static JSON under `data/`, copied into the build
- **Card Data:** Scryfall (a bulk mirror for the scripts; batched API lookups in the app)
- **Hosting:** Vercel builds the `deploy` branch, which CI fast-forwards to a commit on `main` once `web-ci` has passed on it; `web-ci` runs when `web/`, `data/` or `vercel.json` change

## Contributing

Feel free to submit issues or pull requests with additional commander deck guides or improvements to existing ones.

## License

This project is for personal and educational use. Magic: The Gathering is a trademark of Wizards of the Coast. Card data and images are provided via the Scryfall API.

---

*Built with love for the Commander community*
