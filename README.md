# MossRadar 📡

**What's moving and why, in plain language — on live CoinMarketCap data.**

A Python 3 stdlib-only screener for the **Build with CMC: API Hackathon, Round 2** — **AI Agents & Automation** track. It watches the top 200 coins, scores volume spikes, explains each one in plain language from the numbers only, alerts you on Telegram, and exposes the whole thing to any LLM via an MCP server.

## One-command demo

```bash
python3 -m mossradar.cli scan --dry-run   # one scan, no key needed
python3 -m mossradar.cli serve            # dashboard at http://localhost:8000
python3 -m mossradar.cli mcp              # MCP server on stdio
python3 -m mossradar.cli test-live        # probe every endpoint live
python3 -m unittest discover -s tests     # test suite
```

No build step, no pip installs, no key required to start. With a key it runs
the full screener; without one it runs in **clearly-labelled limited mode**
(live BTC/ETH prices only — see below).

## The spike score (honest formula)

From **one** `listings/latest` call, per coin in the top 200 by market cap:

- `turnover = volume_24h / market_cap`
- `momentum = percent_change_24h, percent_change_7d`

```
score (0–100) = 50 × turnover-percentile-across-the-200
              + 30 × normalised 24h change   (clamped to [-20%, +50%], scaled 0–1)
              + 20 × normalised 7d change    (same clamp/scale)
```

A coin is an **alert** when `score ≥ 70` AND `percent_change_24h ≥ 5%`.
Thresholds: `MOSSRADAR_ALERT_SCORE` / `MOSSRADAR_ALERT_CHANGE`.
Implementation: `mossradar/scanner.py` (every component documented in code).

## The explainer (rule-based, no LLM key needed)

Each top spike gets 1–2 sentences generated from the numbers only, e.g.:

> "SOL is up 8.2% in 24h on turnover 3.1x the top-200 median — the strongest
> volume spike in the top 100. BTC dominance is falling and the Altcoin Season
> index is rising, which reads as rotation into alts."

If the data shows no catalyst, it says so: **"No catalyst is visible in
market data."** It never claims a news event it did not fetch.
Implementation: `mossradar/explain.py`, `mossradar/mood.py`.

## Architecture

```
mossradar/
  cmc.py        CMC client: keyed + keyless fallback, retry/backoff, credit counting
  scanner.py    spike scoring + ranking (formula above)
  mood.py       global metrics + indices (Fear & Greed, CMC100/20, Altcoin Season)
  explain.py    plain-language explainer (rule-based)
  store.py      JSON snapshot store — "volume vs yesterday" baseline
  alerts.py     Telegram Bot API sender + --dry-run
  server.py     stdlib http.server dashboard + JSON API
  mcp_server.py stdio JSON-RPC MCP server
  cli.py        subcommands: scan | serve | mcp | test-live
dashboard/      index.html + app.js + styles.css (single static page, mobile-readable)
tests/          scoring + explainer fixtures (offline) + live keyless probe
```

## Endpoints used (named explicitly)

| Endpoint | Used for |
|---|---|
| `GET /v1/cryptocurrency/listings/latest` (limit 200) | movers, volume, market cap, 24h/7d change |
| `GET /v1/cryptocurrency/quotes/latest` | single-coin deep-dive (`explain_coin`) |
| `GET /v1/cryptocurrency/map` | resolve symbols to CMC IDs |
| `GET /v1/global-metrics/quotes/latest` | total market cap, BTC/ETH dominance |
| `GET /v3/fear-and-greed/latest` | market mood |
| `GET /v3/index/cmc100-latest`, `GET /v3/index/cmc20-latest` | index context |
| `GET /v1/altcoin-season-index/latest` | rotation signal |
| `GET /v1/cryptocurrency/trending/latest` | what's hot |
| `GET /v1/simple/price` (keyless public API) | live BTC/ETH price in limited mode |

See `API-EVIDENCE.md` for real request/response excerpts with timestamps.

## Setup

```bash
cp .env.example .env   # then fill in your key — .env is gitignored, never commit it
```

| Variable | Required? | Purpose |
|---|---|---|
| `CMC_API_KEY` | For full mode | Free CMC account at pro.coinmarketcap.com/signup (Basic tier: 15,000 credits/mo). Register on DoraHacks with the same email for the free event Startup tier. |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | Optional | Spike alerts via Telegram Bot API. Without them the scan prints "Telegram not configured — alerts skipped" and continues. |
| `MOSSRADAR_ALERT_SCORE`, `MOSSRADAR_ALERT_CHANGE` | Optional | Alert thresholds (defaults 70 / 5). |

## Limited mode (no key) — read this

Without `CMC_API_KEY` the app still starts and is honest about what it can do:

- **Live:** BTC/ETH prices from the keyless `simple/price` endpoint.
- **Best-effort keyless:** the screener and mood indices are *attempted*
  without a key, because the shared anonymous pool sometimes answers —
  on 2026-11-30 Fear & Greed (value 10, Extreme fear), Altcoin Season
  (index 59), CMC100 (+1.62% 24h) and global metrics all answered at least
  once, and a `listings/latest?limit=50` call succeeded. But the same
  endpoints 1022/500 minutes later, so every keyless call degrades
  gracefully per-endpoint and the dashboard labels each field live or
  unavailable. `quotes` and `trending` are keyed-only (403 without a key).
- **Never faked:** no mock data is ever presented as live.

## HTTP API (dashboard server)

| Route | Returns |
|---|---|
| `GET /` | Dashboard |
| `GET /api/status` | mode, key presence, per-endpoint probe results, credits used |
| `GET /api/scan` | top-10 spikes + explainers (cached 60 s) |
| `GET /api/mood` | global metrics + indices + trending |
| `GET /api/price` | live BTC/ETH price (keyless) |

## MCP tools (for LLM agents)

| Tool | Does |
|---|---|
| `scan_spikes` | Top-10 volume spikes with scores + explainers |
| `explain_coin` | Deep-dive one coin by symbol |
| `market_mood` | Market context + rotation reading |

Try it: `echo '{"jsonrpc":"2.0","id":1,"method":"tools/list"}' | python3 -m mossradar.cli mcp`

## Telegram alerts

```bash
python3 -m mossradar.cli scan --dry-run   # prints the exact payload, sends nothing
python3 -m mossradar.cli scan             # sends when TELEGRAM_* are set
```

## Snapshots

Each live scan saves a timestamped JSON snapshot to `data/snapshots/`
(gitignored). Later scans compare volume against the most recent snapshot
from a previous UTC day ("volume vs yesterday"). No prior snapshot → the
explainer says so; no baseline is fabricated.

## Rate limits & credits

- 429/5xx responses are retried with exponential backoff (1s, 2s, 4s).
- Listings cached 60 s (CMC refreshes ~1 min). Credits spent are printed
  after every scan and shown in `/api/status`.

## License

MIT — see `LICENSE`.
