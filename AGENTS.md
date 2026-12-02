# MTG Precon Upgrader

## Tooling

The Grimoire is a Vite + React + TypeScript app in [`web/`](web). DEC-149 cutover landed 2026-05-05; the previous vanilla-JS app is archived in [`legacy/`](legacy). No build, deploy or CI file uses `legacy/`.

```bash
cd web
npm install
npm run dev      # http://localhost:5173 — vite serves /data/* via middleware
npm run build    # tsc -b && vite build → web/dist/
npm run preview  # http://127.0.0.1:4173 — serves dist/
npm run test     # vitest (unit + data layer)
npm run test:e2e # playwright; answers Scryfall from repo data (tests/support/); GRIMOIRE_E2E_PORT sets the port (default 4173)
npm run lint
npm run typecheck
```

The Python test suite runs from the repository root:

```bash
uv run --with pytest python -m pytest -q
```

`tests/test_prerelease_tools.py` and `tests/test_sealed_sim.py` are pytest modules (fixtures, `pytest.raises`), so a bare `uv run python -m unittest` run fails to import them.

Vercel builds only the `deploy` branch as production (`vercel.json` `git.deploymentEnabled`): `main` and pull request branches get no deployment. `.github/workflows/deploy-branch.yml` fast-forwards `deploy` to a commit on `main`: automatically, only after `web-ci` (lint, typecheck, unit and e2e) passed on that commit's push run; by hand, only to a commit with the same build inputs as the newest such commit (both owner-approved 2026-11-30). `web-ci` runs on each push to `main` that changes `web/`, `data/`, `vercel.json` or its own workflow file. A commit whose run fails or is cancelled does not deploy automatically; the next passing run deploys everything up to its own commit. GitHub can refuse the move when the commit's workflow files differ from `main`'s current ones (seen once, on 2026-11-30; cause inferred, evidence in the owner's private notes); a new manual run from `main` then checks `web-ci` itself and attempts the move when `main`'s build inputs are those of the newest commit whose `web-ci` push run on `main` succeeded. A pull request's run never deploys, and `deploy` never moves back. A manual run of `deploy-branch.yml` from `main` (`workflow_dispatch`) moves `deploy` to `main`'s head at dispatch only when that commit's `web/`, `data/` and `vercel.json` are the same as those of the newest commit whose `web-ci` push run on `main` succeeded (a notes commit on top of it passes), and refuses otherwise. Its input `skip_web_ci_check`, off by default, is the owner's override: it skips that check, and the run says so in its log and summary. The build (`vercel.json`) runs `npm run build` in `web/`, copies `data/` into `dist/data/`, and serves `web/dist/` as the host root.

**Python scripts: run with `uv run python`** (e.g. `uv run python scripts/refresh_card_pool.py --deck {id}`). Bare `python` is not on PATH in all shells; the project uses `uv` for env + deps.

## Project Overview

A web application that provides recommended commander deck builds for Magic: The Gathering. The app displays card recommendations, synergies, and shopping lists for building commander decks up to Bracket 4.

## Architecture

- **Frontend**: React 18 + Vite + TypeScript SPA (`web/`), react-router path routes in `web/src/App.tsx`: `/` (sends to `/codex`), `/codex`, `/atlas`, `/deck/:id`, `/compare`, `/shopping`, `/combos`, `/scrying/:id`, `/_dev` and a not-found page for any other path. Every surface is fully responsive at phone widths; the iPhone-bezel `/m/:id` artboard retired per DEC-183 — `/m/:id` now sends to `/deck/:id`, and `/mobile/:id` sends to `/m/:id`.
- **Data**: JSON files in `data/commanders/{id}/`: `deck`, `simulation`, `metrics`, `candidates`, `spellbook-combos`, `synergy-candidates` and `tier-b-loops` (`.json`). `web/src/data/loader.ts` fetches all seven at runtime, with `data/index.json` and `data/card-metadata.json`; no file in a deck folder is read only by scripts. `web/src/data/normalize.ts` turns the deck bundle into the `DeckFull` shape; the Combo Lab reads the last three files
- **Card metadata**: `data/card-metadata.json` (merged in `normalize.ts`; written by `scripts/fetch_card_metadata.py`, `_entry_from_card`) holds per card `type_line`, `cmc`, `mana_cost`, `colors`, `oracle_text`, `power`, `toughness`, `image`, `usd`, `eur`; `layout` on transform and modal DFC cards; and, on a modal DFC whose back face is a land (spell // land cards, Pathways), `back_face` (`type_line`, `oracle_text`): the goldfish plays that card as its land face (a Pathway as either face; a spell // land card the goldfish keeps in the hand as a combo-line or assembly piece is not played). Scryfall via `useCard()` hook (`web/src/hooks/useCard.ts`) — it reads `web/src/data/cardCache.ts`: dedupe + 24h localStorage cache; names the file lacks go out as `POST /cards/collection` batches of up to 75 names, 1,200 ms apart, through `scryfallLimiter`
- **Styling**: global stylesheets in `web/src/styles/` (imported in `web/src/main.tsx`; no CSS modules) + tokens in `web/src/styles/tokens.css` (3-layer: primitive → semantic → component). No Tailwind, no CSS-in-JS.
- **Hosting**: Static `web/dist/` (no backend)

## Key Files

| File | Purpose |
|------|---------|
| `web/src/App.tsx` | Routing root |
| `web/src/data/loader.ts` | Deck JSON loader (1h localStorage TTL, DEC-226; persists `index`, `card-metadata` and, per deck, only deck, simulation and metrics, DEC-942) |
| `web/src/data/normalize.ts` | Raw deck bundle → `DeckFull` normalization (types in `web/src/data/types.ts`) |
| `web/src/hooks/useCard.ts` | Scryfall card cache hook |
| `web/src/components/` | Atoms / molecules / organisms / global |
| `web/src/styles/tokens.css` | Design-token system (`--gv1-*`) |
| `data/index.json` | Deck catalog (commanders) |
| `data/commanders/{id}/deck.json` | Per-commander deck data (canonical) |
| `data/game-changers.json` | Official Game Changers card list |
| `legacy/` | Archived vanilla-JS app from before the DEC-149 cutover; no build, deploy or CI file uses it |

## Commander Deck Data Structure

Each deck JSON is a flat structure with no tier/upgrade wrappers:

```json
{
  "id": "titan-convergence",
  "type": "commander",
  "name": "Titan Convergence",
  "subtitle": "Cascading Inevitability",
  "commander": "Zhulodok, Void Gorger",
  "bracket": "4-",
  "gameChangers": 2,
  "lastUpdatedSet": "Tarkir: Dragonstorm",
  "archetypes": ["eldrazi-colorless", "ramp-big-mana"],
  "commanderRoles": { "primary": "engine", "secondary": "threat" },
  "wincon_style": "discrete-threats",
  "sources": [...],
  "guideContent": { "strategyOverview": "..." },
  "categories": [{ "name": "Eldrazi Titans", "cards": [...] }, ...],
  "highlights": [{ "name": "Card Name", "reason": "...", "sources": [...] }, ...],
  "winConditions": [{ "title": "...", "description": "...", "cards": [...] }, ...],
  "synergies": [{ "title": "...", "description": "...", "cards": [...], "sources": [...] }, ...],
  "decklist": [{ "name": "Card Name", "type": "Creature", "primary_role": "ramp" }, ...],
  "tokens": [...]
}
```

**Key fields** (each field names the file that reads it; `normalize.ts` is `web/src/data/normalize.ts`, and a bare `.py` name is a file in `scripts/`):
- `id` — the deck folder name under `data/commanders/` (`validate_deck_json.py:158`)
- `type: "commander"` (required; `compute_deck_metrics.py:1065`)
- `name`, `commander` — deck display name and commander card name (`normalize.ts:415-416`; `validate_deck_json.py:31` checks `commander`)
- `subtitle` — read only by the Archidekt export (`mcp-servers/archidekt/src/archidekt_mcp/services/deck_builder.py:160`)
- `bracket` — display field indicating deck power level (`normalize.ts:421`)
- `gameChangers` — count of Game Changer cards in the deck, commander and partner included (`normalize.ts:451`; `check_game_changers.py:96-107` recounts it)
- `lastUpdatedSet` — no code reads it from `deck.json`; the UI shows the `data/index.json` copy (`normalize.ts:429`)
- `status` — optional; `"brewing"` for a deck that is not built yet, omitted for a built deck (`normalize.ts:422`)
- `asymmetric_only` — optional deck-side discovery modifier; set `true` only when symmetric punisher/resource-denial effects are strategic traps and the deck should prefer opponent-only templates (`generate_candidate_pool.py:313`)
- `archetypes` — discovery playbook IDs (`generate_candidate_pool.py:807`)
- `commanderRoles` — the commander's roles as `{primary}` with optional `secondary` (`compute_deck_metrics.py:505`)
- `wincon_style` — the deck's dominant win plan, defined in [`docs/role-taxonomy.md`](docs/role-taxonomy.md) (`compute_deck_metrics.py:520`)
- `guideContent.strategyOverview` — the strategy text (`normalize.ts:409`)
- `categories`, `guideContent.deckCategories` — optional deck theme groupings as `{name, cards}`; every deck has one or both, and `normalize.ts:200-203` reads `categories` first (`validate_deck_json.py:35`, `:38`)
- `decklist` — full 99-card list as `{name, type, primary_role}` objects with optional `secondary_role` and `quantity` fields (`normalize.ts:118`; `validate_deck_json.py:32`). An entry with the `tutor` or `recursion` role may carry the tag fields the goldfish's combo checks read (combo-check step 1, owner-approved 2026-11-24): `tutor_targets`, `tutor_subtypes`, `tutor_colors`, `tutor_mv_cap`, `tutor_mv_exact`, `tutor_mode`, `tutor_cost`, `tutor_timing`, `tutor_extra_cost`, `tutor_free_cast_via_bargain`, and the `recursion_*` set (`recursion_targets`, `recursion_subtypes`, `recursion_mv_cap`, `recursion_mv_odd`, `recursion_mode`, `recursion_cost`, `recursion_timing`, `recursion_extra_cost`). They say what the card may find or return and where it puts it; their values and meanings are in [`data/bracket-philosophy.md`](data/bracket-philosophy.md) ("comboLethal proxy schema"). One module (`gate_tags_lib.py`) defines the fields, their closed value sets and the checks on them (`entry_errors`), which `validate_deck_json.py:325` reports and `export_simulation_results.py:4336` raises on: a key with "tutor" or "recursion" in it (any case) that is not one of these fields, a value outside its set, a `primary_role` or `secondary_role` that is not a string or not one of the 15 roles of [`docs/role-taxonomy.md`](docs/role-taxonomy.md) (the set is `gate_tags_lib.ROLES`, which `compute_deck_metrics.py` reads too), a missing `primary_role` on a card whose front face is not a land or is not known, a `tutor_*` or `recursion_*` field on an entry without that role, a recursion entry with no `recursion_mode` whose front face is known and is not a land in a deck with a `kind: "combo"` win condition, and an `"X"` cap on a card whose paid cost has no {X}. For the validator and the exporter, the same module defines which symbols of a cost's front half (the part before `//`; every reader below reads that half only, so a back half's symbols are neither priced nor refused) are priced and which are refused (owner decision 2026-11-30; `MANA_SYMBOLS`, `refused_cost_error`), and the exporter's cost reader (`parse_generic_mana_cost`) prices them: a two-colour hybrid symbol is one mana that either of its colours pays, a Phyrexian symbol is paid with 2 life (no mana), and a printed cost (the commander's too) or a cost field holding a generic hybrid, colourless hybrid, hybrid Phyrexian or snow symbol is refused by the validator and stops the export. The deck mana simulations do not import it: each of the 17 with a cost parser (`parse_mana_cost`) has its own, which reads a Phyrexian symbol the same way and stops on a symbol it does not read ({C}, which the exporter prices; a colour outside the parser's colours; and a two-colour hybrid symbol in the twelve other than gathering-shadow, broodfire-hatchery, eternal-harvest, creeping-corruption and perpetual-bloom, whose reading `mana_simulation_perpetual_bloom.py` shows); titan-convergence's has no cost parser and prices a spell by its mana value
- `highlights` — optional; notable cards as `{name}` objects with optional `reason`, `isGameChanger` and `sources` (`normalize.ts:122`; `validate_deck_json.py:33`). Hand-typed prices and price bands were removed on 2026-12-01 (the site shows market prices from card data): `validate_deck_json.py:247` refuses a `price` key on a highlight and a `cost` key at the deck root. tidal-legion's highlights also carry a `type` key that no code reads. `isGameChanger` is accepted but no active code reads it (`web/`, `scripts/`, `mcp-servers/`; the archived `legacy/` app read it): each card's star and "(Game Changer)" label, in the Manifest rows and the card tiles, come from the official list (`web/src/data/gameChangers.ts`); the star on an Engine role tab and "GAME CHANGERS" in the selected panel's heading read the category's hand-kept `isHighlighted` (`normalize.ts:209`)
- `winConditions` — `{title, description, cards}` objects with optional `kind`, `pieces` and `sources` on any entry, `mana_cost` (no code reads it), and on a `kind: "combo"` entry the combo-line fields `startPiece`, `minX`, `readyPieces`, `readyHaste`, `castFromHand`, `needsCreature` and `extraCost` (`normalize.ts:188`, which reads `title`, `description` and `cards`, never `pieces`; `validate_deck_json.py:36`). No other key is accepted. On a combo entry the goldfish's combo check reads `pieces` and the combo-line fields (`export_simulation_results.py:4140`, `:5421`); on an entry of another kind `pieces` is read by no code. One check, `gate_tags_lib.win_conditions_errors` (`gate_tags_lib.py:302`), which `validate_deck_json.py:290` reports and the exporter raises on, refuses a `winConditions` value that is not a list, an entry that is not an object, a key outside its closed list (`gate_tags_lib.WINCON_KEYS`), a combo-line field on an entry whose kind is not `combo`, a card named twice in an entry's pieces or not in the deck, the partner commander (the goldfish models no partner), and each malformed value below. The cards a line may name are `gate_tags_lib.combo_line_cards`: the decklist and the commander, named exactly as the deck lists them (a face name is not the card's name), one definition for the exporter's card profiles and the validator. `pieces` is a non-empty list of card names; an entry of it may be a list of two or more cards (not nested), a choice of one of them (owner decision 27, 2026-11-25): the entry counts as one line per choice, and a card named only in such a list, or only in a `KEY_COMBOS` slot written `{"members": [...], "noPriority": True}`, is not a line member by it (no cast priority, paid-mulligan keep or imprint protection: an imprint may exile it; it is kept in the hand when its front face is not a permanent or it has {X}). `startPiece` (one of its pieces named outside a list) names the piece the loop starts by casting: free only if it was the last of the line's pieces to enter this turn; if it has been on the battlefield since an earlier turn its cost is paid again; if it entered this turn before a partner, or could only be put onto the battlefield (a tutor or recursion card that puts it there), the line is not ready that turn. `minX` (a mapping) maps a card its pieces name (in a list or not) that has `{X}` in its mana cost to the X it is priced at, a positive integer: the cheapest direct cast with which the line's listed pieces work (Walking Ballista beside Heliod, Sun-Crowned: 2; beside Mikaeus, the Unhallowed: 1); a piece with `{X}` and no `minX` key is priced at X = 0 (eternal-harvest's Walking Ballista + Mikaeus + free outlet line). The combo gate takes a `minX` piece from the hand, through a tutor that puts it into the hand (a bargain tutor by its paid route to the hand), or through a card that returns it to the hand or lets it be cast from the graveyard (decision 5, 2026-11-24), cast at that X; a card that puts it onto the battlefield and a bargained free cast do not supply it. Known limits: a piece a card returns is assumed to be in the graveyard, which the goldfish does not track until step 3 (an over-read that now covers `minX` pieces), and a piece already on the battlefield counts whatever X it entered with. The combo-line corrections' fields (owner decision 27): `readyPieces` (pieces named outside a list, the ones the loop taps or attacks with; not a land: the goldfish does not track when a land entered, so a land never counts on the battlefield) count only once on the battlefield since the turn began (untapped is not checked); one that entered this turn, is in the hand or is supplied counts only with one of the line's `readyHaste` sources (`{"static": [cards], "equip": {card: cost}, "instant": {card: cost}}`, read only with `readyPieces`; costs with no {X}; a source is not one of the line's pieces, an `equip` source is an Equipment and an `instant` source an instant), the cheapest payable one: a static grant on the battlefield, free, for any number of pieces; an Equipment on the battlefield at its equip cost, or an instant in the hand at its cost, each for one piece; the source relied on is never sacrificed or bargained for the line. A commander named as a piece is never supplied by a tutor or recursion card (`:4417`). `castFromHand` (pieces named outside a list) count only when cast during the combo: from the hand, or supplied by a card that puts them into the hand or lets them be cast from the graveyard, never on the battlefield; the goldfish keeps them in the hand, for every line of the deck. `needsCreature` (`{"count": N}`) needs N creatures on the battlefield that are not the line's pieces (a land creature counts; tokens are not seen), none of which an extra cost of the line takes. `extraCost` (a mana cost with no {X}) is added to the line's cost each time it is counted. Their limits are in [`data/bracket-philosophy.md`](data/bracket-philosophy.md) ("comboLethal proxy schema")
- `synergies` — card synergy pairs/groups (`normalize.ts:215`; `validate_deck_json.py:37`)
- `tokens` — written by `compute_tokens.py` (DEC-403); read at `normalize.ts:302`
- `candidate_pins` — optional; the user's picks that the pool generator seats below the cut, DEC-992 (`generate_candidate_pool.py:641`; `normalize.ts:241`)
- `sources` — attribution for the deck build (`normalize.ts:397`)

## Deck Rules

- **Display names should be strategic** (e.g., "Gathering Shadow", not "Sauron Deck")
- Every card recommendation must be attributed via `sources`
- **Card pool**: All Commander-legal cards printed up to and including the current date of the analysis. There is no frozen cutoff — treat "the day this deck is being designed or reviewed" as the boundary. When in doubt about a recent printing, query Scryfall rather than assuming a stale window. A session started in this repo has the card tools (`.mcp.json`) and uses `scryfall_search` (with `released<=YYYY-MM-DD` if needed). A session without them (e.g. one started in eternities-mtg-app) runs `uv run python scripts/card_lookup.py --search "QUERY"` (from eternities-mtg-app, by its absolute path `/Users/dpires/Documents/Personal/code/mtg-precon-upgrader/scripts/card_lookup.py`). QUERY takes Scryfall's search syntax, `released<=YYYY-MM-DD` included. Put single quotes around a QUERY that holds a double quote. Nobody sends `curl`, or any request outside `scripts/scryfall_api.py`, to `api.scryfall.com`.
- **Card text validation**: ALWAYS verify card names and oracle text before recommending cards. Never assume card text or abilities from memory — validate every card considered. A session started in this repo has the card tools and uses the `scryfall_card_by_name` MCP tool, and `scryfall_collection` for bulk validation. A session without them (e.g. one started in eternities-mtg-app) runs `uv run python scripts/card_lookup.py "NAME" ["NAME" ...]`, which reads `priv_data/scryfall-oracle.json` first and sends a name that the mirror lacks through the shared limiter (from eternities-mtg-app, by its absolute path `/Users/dpires/Documents/Personal/code/mtg-precon-upgrader/scripts/card_lookup.py`). Nobody sends `curl`, or any request outside `scripts/scryfall_api.py`, to `api.scryfall.com`.
- **Deck JSON validation**: After editing any `deck.json`, run `uv run python scripts/validate_deck_json.py --deck {id}`. The validator checks commander/decklist/highlight/category/win-condition/synergy card references against `priv_data/scryfall-oracle.json` and fails if reference blocks point to cards not in that deck. If the mirror is missing or stale, run `uv run python scripts/refresh_scryfall_mirror.py`.
- **Token data (DEC-403)**: `uv run python scripts/compute_tokens.py --deck {id}` regenerates a deck's `tokens[]` (tokens/emblems/game-state markers from Scryfall) and writes it into `deck.json`. Repeat `--deck` for multiple decks; **omitting `--deck` rewrites every deck** — only do that for an intentional fleet-wide token regen. Run it after decklist changes that add or cut token producers. Unknown ids exit 1 before writing anything.
- **Strategy-ceiling check (DEC-309)**: When validating a deck or deck data, also run `uv run python scripts/validate_strategy_ceiling.py [--deck {id}]`. Detects shell/payoff mismatches (B4 shell + sub-B4 payoff, or fast combo + weak shell). Non-blocking — warnings only, exit code 0; an unknown `--deck` id exits 1 before any report. Already invoked by `scripts/smoke_test.sh`. Thresholds + calibration documented in [`data/bracket-philosophy.md`](data/bracket-philosophy.md) "B4 Reality Check".
- **Bracket 4/5 deckbuilding principles**: See [`data/bracket-philosophy.md`](data/bracket-philosophy.md) for mana base, fast mana, free spells, interaction, and card quality standards. Apply when building or updating B4+ decks.
- **Combo Lab artifacts (DEC-543) — mandatory after any decklist change**: the Combo Lab route reads three committed per-deck files. A deck with none of them renders an empty Combo Lab. Regenerate all three, in this order, after **every** new deck and **every** approved swap round:

  ```bash
  uv run python scripts/sync_spellbook_combos.py --deck {id}       # spellbook-combos.json (Tier A)
  uv run python scripts/build_synergy_candidates.py --deck {id}    # synergy-candidates.json (Tier C)
  uv run python scripts/build_tier_b_candidates.py --deck {id}     # tier-b-loops.json (Tier B)
  ```

  Order matters: Tier B reads `spellbook-combos.json` `included[]` for corroboration. `sync_spellbook_combos.py` also refreshes the shared `data/spellbook/matcher-index.json`; when the upstream corpus version advances (a `--deck` run then names every deck whose file does not record its corpus and, only when it names one, prints both commands; no run moves a derivative file to an older corpus: an `--offline` run whose cached export is older than a derivative file refuses and says to run without `--offline`), re-emit the whole fleet with `--offline --force` so every deck sits on one corpus version, then re-run `build_tier_b_candidates.py` for any deck whose `included[]` set changed. Run `uv run python scripts/check_kb_coverage.py` first when the deck introduces cards the KB may not cover — it exits 1 and names the misses. The `included[]` combos and the near-miss triage from step 4 of the Research Workflow read off these files.
- **Goldfish mana table (2026-11-19)**: after a decklist change that adds a land or a card with mana text ("add", "adds", "produces", a land search, or a change to the land types of lands), `tests/test_export_simulation_results_helpers.py` `GoldfishManaTableGuardTests` fails and names the card. Read the card's text and add its entry to `tests/fixtures/goldfish_mana.json` by hand (the file's `_about` defines the fields); never copy the parser's output into it. The table is the check: the parser refuses the wordings it is known not to read (`build_goldfish_profile` raises, which stops the export and fails the same test: extend `card_mana_model` in `scripts/export_simulation_results.py`), but a wording it misreads without refusing is caught only by an entry read off the card's text. Mana the goldfish does not model at all (a token maker; a cost reducer, which it reads only in a deck whose `SPELL_COST_REDUCERS` entry credits it) is not caught: give such a card a note-only entry when you notice it. Then re-export the deck's `simulation.json` (`uv run python scripts/export_simulation_results.py --deck {id}`).
- **Life-gain engine table (owner-approved 2026-11-30)**: perpetual-bloom's goldfish credits life gain through `LIFE_GAIN_ENGINE` in `scripts/export_simulation_results.py`: gain events on our turn, Kwia's Lotus on the first one each turn, +1/+1 counters from gains added to combat values, and Sunscorch Regent under the fleet's one-spell-per-opponent convention; the deck's goldfish methodology lists what it does not credit. `tests/test_export_simulation_results_helpers.py` `LifeGainEngineTableGuardTests` reads each deck card's oracle text as `data/card-metadata.json` holds it (the commander's too): the front face, and a back face only where the metadata keeps one (a modal card with a land back); reminder text included. It fails, naming the card, when a deck card has a second face or half the metadata does not hold (a transform or modal card, or a name containing ` // `, with no `back_face`; a `//` in its mana cost) until that face is read by hand onto the test's `REVIEWED` list (empty today) with that face's ability lines, which the guard then checks like any other line of the card except that no key credits them (the goldfish plays the front face): a life line among them must be quoted by a `notCredited` fragment, and a face line identical to one of the card's metadata lines is dropped before the checks. Each line that gains life or reacts to it ("lifelink"; a gain word (gain, gains, gained, gaining) and "life" in the same sentence, in either order, "life you gained" included; "life total" or "life totals"; "life than"; "N or more life" or "N or less life"; "exactly N life"; "Pay N life:" only at the start of a line) must be the one line of its card's metadata text that a credited table key's wording occurs in, or the one line, not a credited one, that a `notCredited` fragment of that card occurs in, under a reason; otherwise it fails, naming the card and the line. It also fails when a key's wording or a fragment occurs in no line or in two lines of its card (a fragment also on a credited line), a listed or credited card left the deck, a reason is blank, an entry whose reason starts "never cast" names a card the goldfish casts, a credited non-land card is one it never casts, or one of the abilities with no life wording it keeps by hand (Forbidden Orchard's Spirit; Mikey & Leo's, Kutzil's and Exemplar of Light's draws; Prosperous Innkeeper's Treasure; Guide of Souls' energy; Castle Ardenvale's token), for a card in the deck, is no longer credited or listed on its own line. It also fails on a deck card whose cost holds a `{C}` pip: a Lotus cannot pay it, and the payment search slows sharply as one-colour Lotuses pile up; measure the export with that card, then put the measurement note on `REVIEWED`, which the check accepts. Each `REVIEWED` entry is checked too, and one that fails lifts nothing: its card is in the deck; it holds `faceLines` or `colourless` and no other key; `faceLines` is a non-empty tuple or list of non-blank strings (a bare string such as `("Lifelink")` is refused) on a card the face check would otherwise refuse; `colourless` is a non-blank note on a card whose cost holds `{C}`. It also fails on a table key the guard does not know. Its negative cases run on a fixed fixture table, so a swap never breaks them. After a swap in that deck, credit a new ability under the key whose wording it has, or list it in `notCredited` with its reason; an ability no existing key covers goes on that list until the owner approves a rule for it. Then re-export the deck's `simulation.json`.
- **Spell cost reducers (owner-approved 2026-12-01)**: `SPELL_COST_REDUCERS` in `scripts/export_simulation_results.py` credits the cards whose static ability makes the spells you cast cost less. Each entry names its amount (generic, or per colour for Morophon), a filter (by the spell's colour, card type, colourlessness or mana value, and/or a creature type, which a changeling always has and every creature spell has while Maskwood Nexus is out) and, for The Ur-Dragon, the command zone as a source; a value outside the closed lists stops the export. Step 2 (owner decisions 2026-12-01 and 2026-12-02) adds costs read off the board or the turn: Radagast of Rhosgobel's first creature spell each turn and Zimone, Infinite Analyst's first spell with {X} each turn (counting only the two counters her own trigger puts on her), each turn's first marked only once a spell is paid, the reducer's own cast and the commander's included; Metalwork Colossus and The Great Henge on themselves (the total mana value of the noncreature artifacts; the greatest power among the creatures, each read by the face it is on the battlefield as and a Theros god only at its devotion, printed power plus the X a creature was cast with, and the token power a deck's token engine records; counters, Equipment and anthems are not read); and Darksteel Monolith's once-a-turn {0} cast of a colourless spell from the hand (never the commander, an X spell or a spell the reductions already make free), given, as decision 5 reads, only once nothing else in the hand can be paid that turn, to the dearest one left (unpayable, or blocked by the mana held back for a combo line or a paid activation). A first-each-turn entry is refused in a deck with a cascade engine (its free casts would not set the marks), and a credited card the goldfish plays as its land face is refused. While a reducer is out, each spell the goldfish casts from the hand or the command zone that the filter matches costs that much less, never below zero; costs stay printed for the combo gate, the mana kept back for combo lines and held activations, abilities and free casts. A credited card the cast order would put after threats and draw spells is cast with the mana sources, by mana value (after a mana source of the same mana value), before the commander, even on a turn whose mana pays for only one of the two, except when paying for it would spend mana held back for a combo line or a paid activation: then it waits and the commander is cast (owner decision 2026-12-02: reducers are setup and are cast before the commander). Configured: anvil-chorus, chain-ignition, hidden-legion, the-white-forge, tidal-legion, titan-convergence and zada-hedron-grinder (fleet step 1, 2026-12-01); broodfire-hatchery, exponential-growth, perpetual-bloom, stampede-acres and verdant-tide (step 2, 2026-12-02); each entry lists under `notModeled`, with a reason, its other cards that change a spell's cost ("not yet modeled" for the plan's step 3, never-cast and unreadable cards). After a swap in a configured deck, `tests/test_export_simulation_results_helpers.py` `SpellCostReducerTableGuardTests` fails on a deck card whose text has "spell(s)", then "cost(s)", mana symbols and "less" in one sentence ("Creature spells of the chosen type cost {2} less", "cost {W}{U}{B}{R}{G} less", "This spell costs {X} less", "The first creature spell you cast each turn costs {2} less"), Darksteel Monolith's ("Once each turn, you may pay {0} rather than pay the mana cost for"), or Maskwood Nexus's wording ("are every creature type", then "creature spells" on the same line), that the entry neither credits (`allCreatureTypes` too) nor lists with a reason, on a credited or listed card that left the deck or is both credited and listed, and on a card listed under a "never cast" reason that the goldfish casts; `EngineTableCastGuardTests` fails on a credited card the goldfish never casts; `SpellCostReducerLiveConfigTests` holds each entry as written from the cards; and in chain-ignition `PingEngineTableGuardTests` fails on a card that draws a card when a spell is cast ("Whenever you cast" or "Whenever a player casts", then "draw a card") that `COMMANDER_PING_ENGINE` neither credits (`spellDrawers`) nor excludes. Credit the card (writing its entry from its text) or list it with its reason, then re-export the deck's `simulation.json`.
- **Deck modification workflow (user approval required)**: When asked to review, rebalance, tune, or improve any existing deck, the deliverable is a **proposal to the user in the conversation** with adds/cuts and rationale — *not* edited `deck.json` files. Do not write to `deck.json`, `candidates.json`, or `metrics.json` (even as untracked draft files) before the user has explicitly accepted each individual swap. Acceptable pre-approval work: Scryfall lookups, `scripts/refresh_card_pool.py`, reading `candidates.json`, drafting proposal text. Present swaps as a checklist (`- [ ] CardName — reason`) so the user can accept/block line-by-line. Untracked ≠ approved.

## Source Attribution Schema

Every card add, synergy, and deck must have a `sources` array for traceability.

**Source object shape:**
```json
{
  "type": "edhrec" | "youtube" | "draftsim" | "article" | "scryfall" | "commanderspellbook" | "ai-inferred" | "other",
  "name": "Human-readable label",
  "url": "https://...",
  "detail": "Extra context (timestamp, section, etc.)"
}
```
- `type` (required): determines icon shown in UI
- `name` (required): human-readable label
- `url` (optional): link to source. Omit for `ai-inferred`
- `detail` (optional): extra context

**Where sources arrays go:**
- Per-deck: `sources` (root level)
- Per-card: `highlights[].sources`
- Per-synergy: `synergies[].sources`
- Per-win-condition: `winConditions[].sources`

**When to use `ai-inferred`:** For synergy identification, strategic analysis, or card recommendations that came from Claude's analysis rather than a specific external source.

## Research Workflow

When building or updating deck guides, use all available sources and cross-reference findings:

1. **Candidate Pool (mandatory first step — DEC-90)** — Run `uv run python scripts/refresh_card_pool.py --deck {id}` before any review. This refreshes the local Scryfall mirror and regenerates `data/commanders/{id}/candidates.json`: the top-200 commander-legal cards scored against the deck's archetype tags + color identity + curve + bracket + EDHREC play rate (`candidate-pool-v8`). The published file carries no ownership (owner decision 2026-12-01: the repository and the site's `data/` are public). When `priv_data/owned_formatted.csv` exists, the same run also writes the private ranking `priv_data/candidates/{id}.json` (gitignored): the same pool scored with ownership (+15 and an `owned` flag per card, `candidate-pool-v8+owned`). A run that writes no private ranking for a deck (no owned file, or no pool for the deck) removes that deck's old one, so the private ranking exists only when the last run in this checkout had the owned file. The folder holds a `.gitignore` of `*` that the run writes, so git ignores it in any checkout. Diff the `decklist` against the top of the private ranking when it exists, else of `candidates.json`. Any high-scoring candidate that is *not* in the decklist must be explicitly considered. Read every entry flagged `seeded_for_gap` too: the gap seats sit after the top 200, and a step-2 seat can outscore the cut. Cuts require a reason captured in deck `sources` or review notes. See [`docs/discovery-playbook.md`](docs/discovery-playbook.md) for the archetype tagging contract.
   - **Re-run whenever it keeps `candidates.json` in sync**, not only before a review: **after any change to a deck's `decklist`** (scoring is decklist-dependent — keeps candidates + `gaps[]` current), when the **Scryfall mirror was just refreshed**, or when a deck's `candidates.json` is **stale** (≳7 days after its `generated_at`). Regenerating `candidates.json` *after* a committed/approved deck change is expected hygiene, not a pre-approval edit. (`metrics.json` is regenerated by its own metrics step, separate from card-pool.)
1b. **Archetype recipes (DEC-238)** — For each `archetypes` tag on the deck that has an approved recipe in `data/archetype-recipes/{id}.json` (status `live`), run the recipe's sub-recipe queries. Splice the deck's color identity (`id<=<colors>`) into each query at runtime; order by `edhrec`; cap at top-50 per sub-recipe. Post-filter results against `decklist` + the top 50 of the ranking reviewed in step 1 (the private ranking when it exists, else `candidates.json`) to surface only genuine deltas; where a recipe file's text says `candidates.json`, it means that ranking. For each delta, triage: include (with `sources: [{type: scryfall, detail: "archetype-recipe:<archetype>/<sub_recipe>"}]`), defer (with note), or reject (with reason). If the deck has no archetype tag with a `live` recipe, record a comment in `sources` and skip — do not block on missing recipes. See [`docs/archetype-recipes.md`](docs/archetype-recipes.md) for the methodology.
2. **YouTube** — Search for commander deck tech videos, fetch transcripts, extract card recommendations
3. **EDHREC** — Check commander pages for top cards, new additions from recent sets
   - **EDHREC closing diff (mandatory before handing off any new or changed decklist — DEC-402)**: after the 99 is drafted, fetch the commander's EDHREC page again and diff the final `decklist` against the top ~30 overall cards and top ~10 of each deck-relevant category (e.g. Equipment for a Voltron deck). Every high-inclusion card (≳40%) not in the list gets an explicit include/defer/reject line in the review notes. Research-stage EDHREC data does NOT satisfy this — Buster Sword (43% inclusion) was collected during DEC-402 research and still missed at build time because no closing diff existed. Inclusion rates are auto-fetched into `priv_data/edhrec/{deck-id}.json` by `refresh_card_pool.py` (via `scripts/fetch_edhrec_rates.py`, 7-day cache, gitignored; the user's informed override of the DEC-312 ToS bar, DEC-410 — keep it low-volume, see `docs/discovery-playbook.md`) and feed the candidate scorer as a 0–20 boost. The closing diff itself remains a mandatory human review gate — the scorer only surfaces candidates; include/defer/reject calls still happen here.
4. **Commander Spellbook** — Run `scripts/sync_spellbook_combos.py --deck {id}` and read `data/commanders/{id}/spellbook-combos.json`; it holds the same `included` / near-miss data from the local corpus and is what the Combo Lab ships. Use the `commanderspellbook_find_combos` MCP tool for an ad-hoc list that has no deck id yet.
   - Record `included` combos as synergies with `"type": "commanderspellbook"` source
   - **Review `almost_included` combos** (1-2 cards away) — triage each near-miss to one of four outcomes (DEC-474 L7): **complete**, **defer** (with note), **reject** (with reason), or **retain-as-soft-combo**
   - Complete: when the missing card(s) fit deck strategy, budget, and bracket target, recommend the add with `commanderspellbook` source and note it was discovered via near-miss analysis
   - Retain-as-soft-combo: keep the incomplete loop deliberately as a value engine — the inverse of completing a combo. This is the right call when completing the loop costs better cards or its assembly odds are low; a bracket relabel it causes is stated as a consequence, not a reason (DEC-687: no deck is capped). Record the choice with a reason in review notes or `sources`
   - Combo URLs: `https://commanderspellbook.com/combo/{id}/`
5. **Moxfield** — Search popular decklists for the commander
6. **Scryfall** — Verify card names, check oracle text, and look up card data. A session started in this repo has the card tools and uses the `scryfall_card_by_name`, `scryfall_search`, and `scryfall_collection` MCP tools. A session without them (e.g. one started in eternities-mtg-app) runs `uv run python scripts/card_lookup.py` with names or `--search QUERY` (from eternities-mtg-app, by its absolute path `/Users/dpires/Documents/Personal/code/mtg-precon-upgrader/scripts/card_lookup.py`). Nobody sends `curl`, or any request outside `scripts/scryfall_api.py`, to `api.scryfall.com`.
7. **Web Search** — Articles, Reddit discussions, deck tech write-ups

Attribute every recommendation to its source(s). Multiple sources for the same card strengthens the recommendation.

**Trigger frequency per turn cycle (DEC-477, from DEC-474 lesson L1)**: before citing a triggered ability in a rationale, state how often it fires per turn cycle under the vanilla 4-player model. Opponent-turn triggers fire ×3. Symmetric "each player" triggers fire ×2 versus the 1v1 read. Own-attack-gated triggers fire ×1. This keeps multiplayer value claims explicit instead of imported from 1v1 intuition. (The candidate scorer applies a matching +5 boost for opponent-scaled trigger templates — see [`docs/discovery-playbook.md`](docs/discovery-playbook.md).)

### Deck Review Checklist (DEC-90)

Before recommending changes to any deck:

1. Confirm `archetypes` is set on `data/commanders/{id}/deck.json`. If missing, tag with one or more IDs from [`data/discovery-playbook.json`](data/discovery-playbook.json).
2. Run `uv run python scripts/refresh_card_pool.py --deck {id}`.
3. Open the private ranking `priv_data/candidates/{id}.json` when it exists, which is only when the last pool run in this checkout had the owned file (the pool scored with ownership; step 1 of the Research Workflow), else `data/commanders/{id}/candidates.json` (no ownership). Scan the top 50 — each entry not already in the decklist is a potential overlook.
4. For each top candidate not in the deck, decide: include, defer (with note), or reject (with reason).
5. Verify any candidate you plan to add — never trust the playbook's pattern match without confirming the card text. A session started in this repo has the card tools and uses the `scryfall_card_by_name` MCP tool. A session without them (e.g. one started in eternities-mtg-app) runs `uv run python scripts/card_lookup.py "NAME"` (from eternities-mtg-app, by its absolute path `/Users/dpires/Documents/Personal/code/mtg-precon-upgrader/scripts/card_lookup.py`). Nobody sends `curl`, or any request outside `scripts/scryfall_api.py`, to `api.scryfall.com`.
6. Update `decklist`, `highlights`, `synergies` as needed. Always attribute via `sources`.
7. **Hoser-coverage check (DEC-474 L6)** — Name the deck's top 1–2 hate classes: the hoser effects opponents will point at its strategy (e.g., graveyard hate for a reanimator deck, artifact hate for a treasure deck). Hosers ride on permanents — identify which permanent types carry each hate class (artifact / enchantment / land) and verify the interaction suite answers every one of those types. Example: Rest in Peace needs enchantment removal; Grafdigger's Cage needs artifact removal — a suite of only creature removal and counterspells fails a resolved hoser. In decks that treat the graveyard as a resource, prefer recurable, permanent-based interaction over one-shot spells, since those decks can re-buy permanent answers but lose spells to their own engine's exile/hate exposure. Why this step exists: bracket-philosophy's interaction section is speed/quality-only, and interaction counts live in deck-metrics (`interaction_density`) — neither covers hoser classes or permanent-type coverage.
8. **Manabase audit (DEC-426)** — Run `uv run python scripts/manabase_check.py --deck {id}`. The candidate pipeline never surfaces lands (`score_card` disqualifies cards with no archetype match), so this is the only automated land-discovery step. Review the Karsten deficits, the weak-current-lands list, and the top owned fixing candidates; give each land you skip an explicit defer/reject reason, same as step 4. Ranking caveats: `RESTRICTED` marks "spend this mana only" producers; cost-gated or conditionally-gated any-color lands (extra `{1}`, devotion, graveyard gates) still rank optimistically — judge those against the deck by hand; colorless-CI decks are out of scope for the discovery ranking (no colored credit/pip census — use the audit half only and pick utility lands by hand). Unowned new land cycles still enter via the EDHREC closing diff (DEC-402).
9. **Commander-dependency check (DEC-474 L8)** — Ask whether the deck still executes its plan when the commander is neutralized rather than killed. Darksteel Mutation-class locks (Darksteel Mutation, Imprisoned in the Moon, Song of the Dryads) leave the commander on the battlefield as an inert permanent, so the command-zone return never applies — that replacement only fires on a zone change. Remember CR 903.3d: "controlling a commander" means the battlefield only. If the plan collapses under such a lock, require a backup line in the 99 or targeted protection, and name the covering cards in the review notes. This is a review heuristic only — `resilience_health` (DEC-308) keeps its current components.
10. **Permanent-type durability (DEC-474 L8)** — At equal function, prefer engine pieces on harder-to-answer permanent types: enchantment or artifact over creature. Creatures face the widest removal range plus combat and board wipes; enchantments and artifacts dodge most of it. Apply this as a tiebreaker between functionally equivalent candidates, not a veto on creature engines. Same scope note as step 9: no metric change.
11. **Win-from-this-board goldfish (DEC-474 L3)** — Run this step when `gaps[]` reports a wincon gap or `uv run python scripts/validate_strategy_ceiling.py --deck {id}` flags shell-exceeds-payoff. First, characterize the deck's typical turn 6–7 goldfish board from `data/commanders/{id}/simulation.json`: board size, counters, tokens, available mana, and damage output. Then run targeted Scryfall searches keyed on that board profile to surface single-card converters — cards that turn that exact end-state into a win. Triage each hit like any candidate: include, defer, or reject with a reason (step 4), and verify oracle text before adding (step 5). This step is a generative complement to `gaps[]`: `gaps[]` names the missing role; this search finds the card that converts the board this deck actually builds. Worked example (source V1, DEC-474): the creator's stated T7 board supported a 36-counter transfer; searching on that profile surfaced Marionette Master and Faerie Bladecrafter as clean single-card converters — for example, Faerie Bladecrafter dies with those counters and each opponent loses 36 (both cards oracle-verified).

### Role taxonomy & deck metrics (DEC-90 P7)

When tagging cards, building decks, or reading metrics output:

- **Roles**: every `decklist[]` card has `primary_role` (required; the shared check refuses a missing one on a card whose front face is not a land or is not known) and optional `secondary_role` from the closed 15-role set in [`docs/role-taxonomy.md`](docs/role-taxonomy.md). Commander has `commanderRoles` at deck root. `wincon` cards carry `wincon_style`; MDFCs are flagged `is_mdfc_land: true`. An instant or sorcery whose `primary_role` is `removal-spot`, `removal-board`, `counterspell` or `protection` is never cast by the goldfish (`goldfish_holds_back` in `scripts/export_simulation_results.py`, owner-approved 2026-11-23).
- **Metrics**: `data/commanders/{id}/metrics.json` carries 6 deterministic scores (manabase health, role coverage, curve, interaction density, gameplan cohesion, resilience health) + `global_health` + `gaps[]`. Formulas in [`docs/deck-metrics.md`](docs/deck-metrics.md).
- **Use gaps[] to drive review** — top-50 candidate review (step 3 above) should explicitly check whether each candidate addresses a `gaps[]` entry. The candidate-pool generator (P7.7) reads only the `role` entries of `gaps[]` and adds no score for them: it labels pool cards of a gap role (`mitigates_gap`) and seats cards of a gap role with fewer than 5 pool cards after the top N (`seeded_for_gap`, DEC-1078).

## Fleet Re-Audit Policy (DEC-396)

Approved by the user in DEC-369. Fleet assessments are **event-triggered**, not ad-hoc. Three triggers:

### Trigger 1 — Official Game Changers list update

- **Event**: WotC/Commander Format Panel publishes a Game Changers update (current baseline: 2026-02-09, 53 cards).
- **Detection (automated)**: `uv run python scripts/check_game_changers.py` — diffs `data/game-changers.json` against live Scryfall `format:commander is:gamechanger` (User-Agent header required, per DEC-370), verifies the `web/src/data/gameChangers.ts` mirror is in sync, recounts every deck's `gameChangers` field against its commander, partner and decklist, and checks caps. Exit 1 on any drift or violation. `--offline` skips the network diff. Run it at the start of any fleet-touching session; it is cheap (one paginated Scryfall query).
- **Response on drift**: (1) update `data/game-changers.json` **and** `web/src/data/gameChangers.ts` together — they must stay in sync; (2) re-run the script for the corrected fleet recount and fix stale `gameChangers` fields; (3) label check — brackets ≤ 3 (incl. 3+) allow at most 3 GCs; 4-/4/4+/5 are uncapped. No deck is capped (the user, DEC-687): a count above its label's limit means the label moves, stated as a consequence; propose it to the user: swap-outs or a bracket relabel (relabel floor is GC-gated — a 4+-GC deck can only drop to 4-, see DEC-374).
- **Why it matters**: the Feb-2026 refresh alone moved 7 decks' counts and created Quill's 4/3 cap violation (DEC-382).
- **Who runs what**: the session that detects the drift runs the recount and proposes the fix to the user in the conversation; deck changes still require per-swap user approval per the standard workflow.

### Trigger 2 — Deck reaches 3+ swap rounds since its last assessment

- **Event**: a deck accumulates 3 or more user-approved swap rounds (committed batches touching its `decklist`) since its last full assessment.
- **Detection**: after applying an approved swap round, count rounds since the last assessment: `git log --oneline <last-assessment-commit>.. -- data/commanders/{id}/deck.json`. The last-assessment commit is the latest commit whose message says "Trigger-2 re-assessment" and names the deck (`git log -1 -i --all-match --grep='Trigger-2 re-assessment' --grep={id}`); if there is none, the deck's row in the deck-assessment-baselines entry of this repo's Claude memory; if that is absent too, ask the user. Every re-assessment commit message says "Trigger-2 re-assessment" and names the deck; no other commit message uses that phrase.
- **Response**: propose a single-deck re-assessment to the user — same rubric as a full review: card-pool refresh, metrics, re-sim, bar check (≥ B3+/4-, `data/bracket-philosophy.md`), **plus a stale-reference sweep of prose**: `guideContent`, category descriptions, and win-condition text can reference cut cards that the validator misses (it only checks card arrays). 3+ rounds is the stale-ref breeding regime — DEC-299 accumulated 5+ stale refs over 6 rounds.
- **Who runs what**: the session applying the triggering (3rd) swap round proposes the re-assessment; the user decides when it runs.

### Trigger 3 — Quarterly backstop

- **Event**: a calendar quarter ends. Skip only if a fleet-wide pass (trigger 1 response or a full assessment cycle) already ran that quarter.
- **Response**: slim verification pass (template: DEC-395 checklist):
  1. Before/after table for all decks vs each deck's `metrics.json` and `simulation.json` at the last fleet-pass commit (the latest commit whose message says "fleet pass": `git log -1 -i --grep='fleet pass'`; if none, ask the user; every fleet-wide pass (Trigger 3, a Trigger 1 response, a full assessment cycle) ends in a commit whose message says "fleet pass", even if only its before/after table changed; no other commit message uses that phrase) — `global_health` (+ normalized), sim components, comboLethal/lethalProxy @T6–T8, `gaps[]` count.
  2. Bar check: every deck ≥ B3+/4-; flag misses with evidence.
  3. GC-cap compliance (run `scripts/check_game_changers.py`).
  4. Stale-reference sweep: `validate_deck_json` across all decks + prose grep for cut-card references.
- **Who runs what**: it runs when the user asks; there is no schedule.

## Common Tasks

### Prepare for a Sealed prerelease
Follow [`docs/prerelease-playbook.md`](docs/prerelease-playbook.md): verify the set on Scryfall, encode the WotC booster collation, grade blind, compare to two reviews, run `scripts/sealed_sim.py`, ship a phone-readable cheat sheet, self-review. Worked example: `analysis/prerelease/fra/`. Each set's files go in `analysis/prerelease/<code>/` (index: `analysis/prerelease/README.md`).

### Add a New Commander Deck
1. Create `data/commanders/{new-id}/deck.json` with flat structure (see data structure above)
2. Add entry to `data/index.json` `commanders` array (with `theme` and `colors`)
3. Include full 99-card `decklist` array
4. Use `deckCategories` in `guideContent` for deck theme groupings
5. Run `uv run python scripts/compute_tokens.py --deck {new-id}` to populate `tokens[]`
6. Generate the three Combo Lab artifacts (see "Combo Lab artifacts" under Deck Rules) — `sync_spellbook_combos.py`, then `build_synergy_candidates.py`, then `build_tier_b_candidates.py`, each with `--deck {new-id}`
7. Run `uv run python scripts/validate_deck_json.py --deck {new-id}` before handing off the change

### Card Versions / Printings (DEC-546)

ManaBox is the system of record for which printing of a card sits in which physical deck. The user keeps each built deck as a ManaBox deck; `priv_data/Owned.csv` is a ManaBox collection export and already carries Set code, Collector number, Foil and Scryfall ID per copy. The repo stores no printing data by default, and the web app shows none.

To pull printings into `deck.json` (optional — only needed when the online Archidekt copies must match the sleeved cards), export each ManaBox deck and run:

```bash
uv run python scripts/import_manabox_decks.py --dir exports/          # dry run, reports disagreements
uv run python scripts/import_manabox_decks.py --dir exports/ --apply  # writes scryfall_id/set/collector_number/finish
```

Each file stem is the deck id (`exports/titan-convergence.csv` → `data/commanders/titan-convergence/deck.json`). CSV and plain-text exports both work. Exit code 1 means the export and `deck.json` disagree; fix that before applying.

### Research Deck Updates (with YouTube MCP)
1. Search YouTube for relevant videos
2. Fetch transcripts from top results
3. Extract card recommendations
4. Compare with existing deck data
5. Update deck.json with new findings
6. Run `uv run python scripts/validate_deck_json.py --deck {id}`

## Engineering Principles (user decision DEC-475, 2026-08-15)

1. Choose the simplest implementation that fully meets the current requirement. Avoid speculative abstractions, configuration, and indirection.
2. Grow the system in layers. Start from the smallest version that works end to end, and add each capability on top of a working product. Never trade a working product for unfinished complexity.
3. Keep components modular and concerns separated.
4. Lean on dependencies already in the project before you write new code or add a package. Do not assume a library lacks a capability — check its documentation and types first.
5. Add a new dependency only when an established, well-maintained library reduces overall complexity, and only within the locked architecture decisions (no Tailwind, no CSS-in-JS, no backend; see DEC-149-plan.md).
6. Do not preserve backward compatibility by default. Remove obsolete paths instead of adding compatibility layers or fallbacks. Exception: user-approved deprecation windows (for example, `legacy/` for one release).
7. Make design decisions for the long term. A temporary path is acceptable only with a named removal trigger.
