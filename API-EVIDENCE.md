# MossRadar — API Evidence

Real requests and responses against the live CoinMarketCap API, run from
this VM on **2026-11-30** (all times UTC unless noted). No key was used —
there is no `CMC_API_KEY` on this machine, so everything below is the
keyless public API (`https://pro-api.coinmarketcap.com/public-api`) plus
the honest record of what it refused. Raw files: `demo/evidence/`.

## Endpoints used by MossRadar

| Endpoint | Used for | Keyless result on 2026-11-30 |
|---|---|---|
| `GET /v1/cryptocurrency/listings/latest` | movers, volume, market cap, 24h/7d change | **Flaky** — sometimes live (limit=50 returned 50 coins), sometimes 500 |
| `GET /v1/cryptocurrency/quotes/latest` | single-coin deep-dive | 403 — key required (1005) |
| `GET /v1/cryptocurrency/map` | resolve symbols to CMC IDs | **Flaky** — live, then 500 minutes later |
| `GET /v1/global-metrics/quotes/latest` | total cap, BTC/ETH dominance | **Flaky** — live, then 1022 minutes later |
| `GET /v3/fear-and-greed/latest` | market mood | Live (value 10, Extreme fear) |
| `GET /v3/index/cmc100-latest` | index context | **Flaky** — live (+1.62% 24h), then 500 |
| `GET /v3/index/cmc20-latest` | index context | **Flaky** — live (+1.71%), then 429 anonymous-limit |
| `GET /v1/altcoin-season-index/latest` | rotation signal | **Flaky** — live (index 59), then 500 |
| `GET /v1/cryptocurrency/trending/latest` | what's hot | 1005 — key required, always |
| `GET /v1/simple/price` | live BTC/ETH price in limited mode | **Always live** |

## 1. simple/price — always live keyless (2026-11-30T03:14:27Z)

Request: `GET /public-api/v1/simple/price?ids=1,1027`

```json
{"data":[{"id":1,"price":60439.322475872475},{"id":1027,"price":1674.593953468053}],
 "status":{"timestamp":"2026-11-30T03:14:27.624Z","error_code":"0","error_message":"","elapsed":5,"credit_count":1}}
```

Note the real shape: `{"data": [{"id": 1, "price": ...}]}` — the client
normalises this to `{"1": {"price": ...}}` (see `mossradar/cmc.py`).

## 2. listings/latest — live, then 500 (same morning)

`GET /public-api/v1/cryptocurrency/listings/latest?limit=50&convert=USD`
→ 2026-11-30T03:14: 50 coins returned, first entry BTC $60,439.32
(full response: `demo/evidence/listings-limit50.json`, 72 KB).

But `limit=200` at 03:10:08Z and `limit=1` at 03:10:17Z both returned:

```json
{"status":{"timestamp":"2026-11-30T03:10:08.448Z","error_code":500,
 "error_message":"INTERNAL_SERVER_ERROR","elapsed":"0","credit_count":0}}
```

## 3. Fear & Greed — live (2026-11-30T03:14:28Z)

```json
{"data":{"value":10,"update_time":"2026-11-30T03:08:10.033Z",
 "value_classification":"Extreme fear"},
 "status":{"timestamp":"2026-11-30T03:14:28.175Z","error_code":"0","error_message":"","elapsed":4,"credit_count":1}}
```

## 4. Altcoin Season — live, then 500

Live at 03:10:11Z:

```json
{"data":{"altcoin_index":59,"altcoin_marketcap":852606997289.19,
 "snapshot_time":"2026-11-30T03:09:03Z","yearly_high":64,"yearly_high_date":"2026-09-27",
 "yearly_low":14,"yearly_low_date":"2025-12-19"},
 "status":{"timestamp":"2026-11-30T03:10:11.248Z","error_code":0,"error_message":null,"elapsed":2,"credit_count":1}}
```

Note the real field is `altcoin_index`, not the documented
`altcoin_season_index` — the client reads both. At 03:14:28Z the same
endpoint returned error 500.

## 5. global-metrics — live, then 1022

Live at 03:10:08Z: `total_market_cap` $2,068,156,150,976.62,
`total_volume_24h` $56,710,357,987.65. At 03:10:37Z and 03:10:41Z:

```json
{"status":{"timestamp":"2026-11-30T03:10:37.175Z","error_code":1022,
 "error_message":"You've reached the limit for anonymous access. Sign in to activate a free API plan or upgrade for higher limits.","elapsed":0,"credit_count":0,"notice":null}}
```

## 6. CMC100 / CMC20 — live, then 500 / 429

CMC100 live at 03:10:10Z: `{"value":117.60,"value_24h_percentage_change":1.62,...}`
(flat shape — no `quote.USD` wrapper; the client reads both shapes).
CMC20 live at 03:10:21Z: value 122.84, +1.71% 24h. Later the same
endpoints returned 500 (CMC100, 03:14:29Z) and 429 anonymous-limit
(CMC20, in the `test-live` run).

## 7. trending — always key-required (2026-11-30T03:14:31Z)

```json
{"status":{"timestamp":"2026-11-30T03:14:31.192Z","error_code":1005,
 "error_message":"An API Key is required for this call.","elapsed":2,"credit_count":0,"notice":null}}
```

## 8. `test-live` — full probe, 2026-11-30 ~03:15 UTC

```
MossRadar test-live — mode: limited (key NOT set)
  simple_price     live           BTC $60,439.18, ETH $1,674.73
  listings         live           OK (keyless)
  quotes           key-required   HTTP 403: An API Key is required for this call.
  map              error          HTTP 500: INTERNAL_SERVER_ERROR
  global_metrics   error          HTTP 500: INTERNAL_SERVER_ERROR
  fear_greed       live           OK (keyless)
  cmc100           live           OK (keyless)
  cmc20            live           OK (keyless)
  altcoin_season   live           OK (keyless)
  trending         key-required   HTTP 403: An API Key is required for this call.
Credits used: 0
6/10 endpoints live.
```

An earlier run the same morning gave 7/10 live; another gave 1/10 (only
`simple_price`, when the pool was exhausted). **The anonymous pool's state
changes minute to minute — that is exactly why MossRadar attempts each
keyless endpoint independently and degrades per-field instead of failing
the whole scan.** Full output: `demo/evidence/test-live.txt`.

## 9. A real scan in limited mode (2026-11-30 ~03:12 UTC)

`python3 -m mossradar.cli scan --dry-run` — the keyless pool cooperated
and the full screener ran on live data (full output:
`demo/evidence/scan-dry-run.txt`):

- Mood: total market cap $2.068T, BTC dominance 58.76%, ETH dominance
  9.89%, Fear & Greed 10 (Extreme fear), Altcoin Season 59, CMC20 +1.76% 24h.
- Top spikes: PONS 79.4 (+20.0% 24h, turnover 7.6x median), TAG 78.9
  (+15.7%), ICNT 72.9 (+33.0%) — all three triggered Telegram alerts
  (dry-run payload printed, nothing sent).
- Snapshot saved to `data/snapshots/20261130T031232Z.json`.

## What this proves — and what it doesn't

- Proves: the code makes real CMC calls, parses real shapes (including
  the undocumented `altcoin_index` and flat index shapes), retries
  transient 500s, and degrades honestly when the anonymous pool refuses.
- Doesn't prove: the keyed paths (`quotes`, `trending`, reliable
  `listings` at limit 200). Those need a real `CMC_API_KEY` — the free
  Basic tier is enough — and must be verified before the demo video is
  recorded. See `SUBMISSION.md`.
