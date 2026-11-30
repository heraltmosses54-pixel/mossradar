# MossRadar — Build Spec (Build with CMC: API Hackathon, Round 2)

## Competition (verified 2026-11-30 from the DoraHacks detail page)
- Hackathon: **Build with CMC: API Hackathon, Round 2** — https://dorahacks.io/hackathon/coinmarketcap-api-202611/detail
- Track: **AI Agents & Automation** (agent tools, MCP integrations, workflow automations, anything that puts live market data in front of an LLM)
- Submissions close: **Wed 9 Dec 2026, 23:59 UTC = Thu 10 Dec 2026, 06:59 WIB**. Judging Dec 10–25, results Dec 30.
- Prizes: Top 3 = free year of CMC API (Professional / Growth / Startup); Top 10 = CMC plushie; Top 30 = CMC keyboard. Every participant gets a free Startup-tier plan for the event (register on DoraHacks with the CMC account email → account upgraded).
- Solo entry, 18+, worldwide. AI coding assistants explicitly allowed, no declaration needed.
- Originality: work must be original and built for this hackathon.

## THE RUBRIC — this is the spec. Every feature must score on it.
Each track is scored out of 100 (same table on the DoraHacks page and CMC's own hackathon page):
| Criterion | Weight | What it means for this build |
|---|---|---|
| Does it work | 30 | Runs with ONE command, no build step, no key required to start. Real live data. Graceful on rate limits (retry/backoff, clear live-vs-degraded status). Every feature actually functions. |
| Usefulness to a real person | 25 | Answers "what's moving and why should I care?" for a crypto holder/trader: volume-spike screener + plain-language explainer + Telegram alerts for spikes above a threshold. Readable on mobile. |
| Interesting use of the API | 20 | Use MORE than listings: combine listings/latest (movers) + global-metrics (market context) + the proprietary indices no other API has (Fear & Greed, CMC100, CMC20, Altcoin Season) + trending/latest. The "why" cross-references them (e.g. BTC dominance falling + Altcoin Season rising + SOL volume 3x median = rotation into alts). PLUS an MCP server exposing the screener as tools — the track description names MCP explicitly. |
| Code quality and documentation | 15 | Clean Python, stdlib ONLY (zero dependencies — a judge runs it with just Python 3). README with architecture + setup + endpoints named explicitly. `.env.example`, `.gitignore` (never commit keys — the rules say a committed key counts against code quality). `API-EVIDENCE.md` with real request/response. Small test suite. |
| Presentation | 10 | Clean dashboard UI (single static page, no build step), demo-video script (~90 s shot list), SUBMISSION.md with the X post draft + "what the API made possible / got in the way" note, screenshots. |

## Submission requirements (all must be satisfiable from this repo)
1. Public GitHub repo (parent handles the upload — do NOT push anything yourself).
2. Working demo, deployed link, or screen recording of it running.
3. X/Twitter post with the DoraHacks submission link + demo video + #BuildwithCMC — do NOT post; prepare the exact post text in SUBMISSION.md.
4. CMC API endpoints used, named explicitly (in README + API-EVIDENCE.md).
5. Visible evidence of a real API call: code AND response (API-EVIDENCE.md).
6. Short note on what the API made possible and where it got in the way (SUBMISSION.md).
7. One track selected: AI Agents & Automation.

## API research findings (verified live from this VM, 2026-11-30)
- Base URL (keyed): `https://pro-api.coinmarketcap.com`, auth header `X-CMC_PRO_API_KEY`.
- Keyless public API: `https://pro-api.coinmarketcap.com/public-api` (no key, no account) — BUT from this VM it is mostly exhausted/blocked:
  - `/v1/simple/price?ids=1,1027` WORKS keyless — live data returned 2026-11-30T03:05:30Z: BTC $60,438.57, ETH $1,672.88.
  - `/v1/cryptocurrency/listings/latest`, `/v1/global-metrics/quotes/latest`, `/v1/altcoin-season-index/latest` → error 1022 "You've reached the limit for anonymous access" (shared-IP anonymous pool exhausted).
  - `/v1/cryptocurrency/trending/latest` → error 1005 "An API Key is required for this call" (not in the keyless set at all).
  - `/v3/fear-and-greed/latest` keyless → error 500 INTERNAL_SERVER_ERROR.
  - Sandbox API (`sandbox-api.coinmarketcap.com` + the documented demo key) returned NOTHING usable from this VM.
  - Keyed Pro API without a key → error 1002 "API key missing" (expected).
- **CONSEQUENCE — READ THIS:** there is NO usable CMC API key on this machine, and the keyless path cannot carry the full app. The app MUST read the key from the environment (`CMC_API_KEY`, optionally via a gitignored `.env` file) and MUST run in a clearly-labelled "limited mode" without a key, using only the keyless endpoints that actually respond (simple/price) and stating on screen + in CLI output which data is live and which features are degraded. NEVER bundle fake/mock data and present it as live. For development testing, use the live keyless simple/price endpoint plus the recorded real responses in `demo/evidence/` (BTC/ETH prices above, timestamped). The full live demo (listings, indices, Telegram alerts) needs Heralt's real key — he creates a free CMC account at pro.coinmarketcap.com/signup and registers on DoraHacks with that email to get the Startup tier. That step is OUTSIDE this build; flag it in your final report.
- Free Basic tier (for reference): 15,000 credits/mo, 50 req/min, ~60 endpoints, no historical data, commercial licence included. Startup ($79/mo): historical daily data from 2010, 450,000 credits/mo, 600 req/min. Credits are batch credits (1 per 250 results on most market-data endpoints).
- Endpoints to use (keyed mode):
  - `GET /v1/cryptocurrency/listings/latest` (limit 200, convert USD) — movers, volume, market cap, percent_change_24h/7d.
  - `GET /v1/cryptocurrency/quotes/latest` (ids for a single coin deep-dive).
  - `GET /v1/cryptocurrency/map` (resolve symbols to CMC IDs once, cache them).
  - `GET /v1/global-metrics/quotes/latest` — total market cap, BTC/ETH dominance.
  - `GET /v3/fear-and-greed/latest` — market mood.
  - `GET /v3/index/cmc100-latest` and `GET /v3/index/cmc20-latest` — index context.
  - `GET /v1/altcoin-season-index/latest` — rotation signal.
  - `GET /v1/cryptocurrency/trending/latest` — what's hot (keyed only).
- Rate limits: respect 429 with exponential backoff; cache listings for 60 s (data refreshes ~1 min); count credits spent per run and print them.

## What to build — "MossRadar"
An AI-agent screener that watches the market and tells a real person what's moving and why, in plain language.

### Spike score (document the formula in README + code comments — judges must see it is honest)
From ONE listings/latest call, per coin:
- turnover = quote.USD.volume_24h / quote.USD.market_cap (how much of the coin changed hands today)
- momentum = percent_change_24h and percent_change_7d
- Score 0–100 = 50 * turnover-percentile-across-the-200 + 30 * normalised 24h change + 20 * normalised 7d change (all components documented; no hidden magic). Rank top 200 by market cap, surface the top 10 spikes.
- A coin is an ALERT when score >= 70 AND percent_change_24h >= 5% (threshold configurable via env `MOSSRADAR_ALERT_SCORE` / `MOSSRADAR_ALERT_CHANGE`).

### Plain-language explainer (rule-based, no LLM key needed — be honest, never invent causes)
For each top spike, generate 1–2 sentences from the NUMBERS ONLY, e.g. "SOL is up 8.2% in 24h on turnover 3.1x the top-200 median — the strongest volume spike in the top 100. BTC dominance is falling and the Altcoin Season index is rising, which reads as rotation into alts." If the data shows no catalyst, say so: "No catalyst is visible in market data." Never claim a news event you did not fetch.

### Baseline store
`data/snapshots/` (gitignored): each scan saves a timestamped JSON snapshot of the top 200. Later scans compare current volume_24h against the most recent snapshot from a previous UTC day to add a "volume vs yesterday" line. If no prior snapshot exists, say so — do not fabricate a baseline.

### Telegram alerts (real code, optional config)
`alerts.py`: sends via Telegram Bot API `sendMessage` when `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` are set. `--dry-run` prints the exact message payload instead of sending. If not configured, the scan prints "Telegram not configured — alerts skipped (set TELEGRAM_BOT_TOKEN + TELEGRAM_CHAT_ID)" and continues. Do NOT hardcode any token.

### Components (all Python 3 stdlib only, no pip installs)
```
mossradar/
  __init__.py
  cmc.py          # CMC client: keyed + keyless fallback, retry/backoff, credit counting
  scanner.py      # spike scoring + ranking
  mood.py         # global metrics + indices (fear/greed, CMC100/20, altcoin season)
  explain.py      # plain-language explainer (rule-based)
  store.py        # JSON snapshot store
  alerts.py       # Telegram Bot API sender + dry-run
  server.py       # stdlib http.server dashboard + JSON API (/api/scan, /api/mood, /api/status)
  mcp_server.py   # stdio JSON-RPC MCP server: tools scan_spikes, explain_coin, market_mood
  cli.py          # subcommands: scan | serve | mcp | test-live
dashboard/
  index.html      # single static page (no build step), mobile-readable
  app.js          # fetches /api/*, renders spike table, explainer, mood gauges, live/degraded badge
  styles.css
tests/
  test_scanner.py # scoring logic on fixed fixtures (no network)
  test_explain.py # explainer wording on fixed fixtures
  test_live.py    # hits the LIVE keyless simple/price endpoint, asserts shape (skipped cleanly if offline)
README.md
API-EVIDENCE.md   # endpoints named explicitly + real request/response excerpts (timestamped)
demo-video-script.md  # ~90 s shot list for the screen recording
SUBMISSION.md     # X post draft (with #BuildwithCMC) + "API: what it made possible / got in the way" note
.env.example      # CMC_API_KEY= / TELEGRAM_BOT_TOKEN= / TELEGRAM_CHAT_ID= (empty placeholders only)
.gitignore        # .env, data/, __pycache__
LICENSE           # MIT
```

### CLI contract
- `python3 -m mossradar.cli scan [--limit 200] [--dry-run]` — one scan: live data (or limited mode), prints top 10 spikes with scores + explainer lines, sends Telegram alerts if configured, saves snapshot, prints credits used.
- `python3 -m mossradar.cli serve [--port 8000]` — dashboard at http://localhost:8000.
- `python3 -m mossradar.cli mcp` — MCP server on stdio.
- `python3 -m mossradar.cli test-live` — verifies each endpoint against the live API and reports live / rate-limited / key-required per endpoint (this is the "does it work" proof).
- `python3 -m unittest discover -s tests` — all offline tests pass.

## Verification before you report done (do all of these)
1. `python3 -m mossradar.cli test-live` — record the per-endpoint results in API-EVIDENCE.md.
2. `python3 -m mossradar.cli scan --dry-run` — runs end-to-end in limited mode (or full mode if a key exists in env — it will not; do not invent one).
3. `python3 -m mossradar.cli serve` + curl `http://localhost:8000/api/scan` and `/api/status` — JSON is valid and the page loads.
4. `python3 -m unittest discover -s tests` — all pass.
5. `grep -r "CMC_API_KEY\|BOT_TOKEN" --include="*.py" .` — no key value is hardcoded anywhere; `.env` is gitignored.
6. SELF-JUDGE honestly against the rubric (score each of the 5 criteria out of its weight, with one line of evidence each). Compare against the strongest visible competition: Round 1 winners were announced Oct 23 2026 with names partially obscured (Con***orge, Edy***ong, Eep***eer) and no public project details found; no Round 2 entries are publicly visible — so judge against the rubric + the track description ("anything that puts live market data in front of an LLM", MCP named). Name your WEAKEST criterion and fix it before reporting (e.g. if Presentation is weakest, improve the dashboard + demo script; if Interesting use is weakest, deepen the index cross-referencing or the MCP tools).

## Hard rules
- Author ALL code fresh in this repo. Do not copy code from ~/workspace/makefun-token-radar/ (read it for the pattern only if useful — it is a TypeScript radar; this is a fresh Python build).
- No mock/fake market data presented as live, ever. Label every degraded/limited state.
- No GitHub push, no DoraHacks registration, no X post, no messaging Heralt. Report back to the coordinator.
- Keep the build focused: HSK (Dec 3 deadline) is being built in parallel by another agent — do not gold-plate. A working, honest, well-documented screener + MCP server + dashboard beats a sprawling one.
- Deadline for THIS build: report back with a working repo. The hackathon deadline is Dec 10 06:59 WIB; leave buffer for the parent's GitHub upload, demo recording (needs Heralt's key), and submission.
