# Good Trader — Sites online DEMO

Source: `dan40912/Tradingview-PineScript-with-NQ`, branch `claude/gracious-dijkstra-af6z9s`, commit `657b0f8691a9b7b88d19854babbe01289162b91f`.

This is the new Sites source repository. The user approved Workers + D1 + ChatGPT sign-in on 2026-12-08 instead of external Node/PostgreSQL/Google OAuth, then explicitly requested using the original real historical data instead of generated candles. The Site is Public; anonymous visitors can watch, and authenticated visitors register a globally unique nickname to trade.

## Run and verify

`npm ci`, `npm run build`, `npm test`, `npm run test:browser`.

Tests use Miniflare with a real local D1 database. Browser tests use installed Google Chrome and inject test identities only into the local test requests. Production contains no fake-login route. Production identity comes exclusively from Sites dispatch headers.

## Behavior

- `/contest/`: shared online competition. `/ladder/` opens the shared online ladder. `/practice-ladder/` retains browser-local training records.
- Each player/mode has a separate $50,000 account. All six modes share one ranking, including unrealized profit. A $3,000 single-round loss blows only that account. New accounts may be opened after blow-up.
- Fixed daily rounds at 21:00 and 22:00 Asia/Taipei; 120 one-minute bars, advanced at two seconds per bar. Join before bar 10. Hand-traded NQ max 1 / MNQ max 10; coach and AI fixed 1.
- The Worker holds the only authoritative simulation. Every one-second browser poll reads shared D1 state. It advances to server wall-clock time, simulating every intervening bar. When everyone closes their browser, the next request deterministically catches up, including coach/AI trades. There is no always-running background timer or WebSocket connection.
- D1 compare-and-swap revisions prevent concurrent requests from overwriting trades or recording duplicate orders. Clients never submit profit, rank, or future prices.
- Shared `sim.js`, `ai-traders.js`, and `ai-risk.js` retain their source trading logic. Only completed bars enter strategy decisions. Built-in AI is a rules demonstration with no proven stable profitability. External models are excluded from hosting. The original historical NQ data is now hosted at the user’s explicit request.
- Completed rounds are archived in D1. `/api/rounds/:id/replay` exposes completed market data and trades; `/api/accounts/:id/decisions?round=:id` exposes decision history. During a round, only the account owner can retrieve their decisions. A browser-local audit tool recomputes fills and net profit from the downloaded archive.

## Storage and hosting

`.openai/hosting.json` declares `DB`. Schema-only Drizzle migrations are packaged by the Sites workflow and applied by hosting. `MARKET_SEED_SECRET` is a secret production environment variable, never a source file or frontend value. Full state is private; only filtered public rankings, completed bars, and the signed-in visitor's accounts are returned.

This DEMO uses a single optimistic state document plus individual immutable round archives. It was tested with 50 concurrent ranking readers and 10 concurrent registrations locally, not production load-tested. State writes stop before the D1 row size limit (1.8 MB safety threshold); this is not an unlimited-capacity tournament service. A larger event needs normalized per-account storage and a measured concurrency target.

The platform adaptation does not include the original spec's Google OAuth, PostgreSQL, WebSocket, or administrator-created seasons. It has one DEMO season and server-time rounds. Native ChatGPT sign-in and production visitor writes require a real signed-in visitor for final live verification; test identities are never deployed.

## Publication

Use the Sites skill workflow with this checkout, `.openai/hosting.json`, build output and Drizzle migrations. Preserve project identity and the Public audience. The source helper commits and pushes to the Site's own source repository; the original GitHub repository is not changed by that operation.

## Historical data correction (2026-12-08)

The default `/replay/` now loads the original real NQ historical data, not generated scenarios: 120 trading days from 2024-02-26 through 2026-11-19, 390 one-minute RTH bars per day (09:30–16:00 New York). The 46,800 OHLCV records exactly match the original `days.json`; source hash and extraction are documented in `history/provenance.json`. Prices are decoded from the original base and quarter-point offsets, never invented or interpolated. UTC timestamps handle New York DST.

The date selector, contract, data source and NQ/MNQ simulation choice are shown in the replay UI. MNQ uses NQ historical prices with MNQ point value and commission, clearly labeled; this is not native MNQ market data. Manual, coach and built-in AI use the same selected history. Exported sessions retain `historical` provenance and original contract. Synthetic teaching scenarios remain explicit opt-in options.

Online rounds now use the first 120 real RTH bars of a selected original day. An untraded scheduled legacy round can be upgraded without changing players, accounts, bookings or trade records. Active/finished old rounds retain their original source and history. The original daily schedule and account/ranking rules are unchanged.

Historical dates are intentionally available for backtesting through `/api/history/catalog` and `/api/history/day?date=...`. They may be looked up in advance, so historical replay is not an unpredictable, cheat-proof tournament feed. The online round endpoint still sends only completed bars and the current open.

Verification: `npm run test:history-browser`; `node scripts/check-original-history.mjs <original-days.json>`; `npm test`; `npm run test:browser`.
