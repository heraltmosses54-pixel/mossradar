# MossRadar — demo video script (~90 seconds)

Record with a real `CMC_API_KEY` in `.env` so the full screener is live.
Without a key the video can only show limited mode — do not record that as
the demo. Target: 90 s, one continuous screen recording, no editing tricks.

| Time | Shot | What to say / show |
|---|---|---|
| 0:00–0:08 | Terminal | `python3 -m mossradar.cli test-live` — all 10 endpoints report live. "MossRadar runs on live CoinMarketCap data — one command, no build step." |
| 0:08–0:25 | Terminal | `python3 -m mossradar.cli scan --dry-run` — top-10 spikes print with scores and one-line explainers. Point at one alert line. "It scores volume spikes across the top 200 and explains each one in plain language — from the numbers only." |
| 0:25–0:40 | Terminal | Show the Telegram dry-run payload, then (if configured) the real alert arriving on a phone. "Spikes above the threshold go straight to Telegram." |
| 0:40–0:65 | Browser | `python3 -m mossradar.cli serve`, open http://localhost:8000. Scroll the dashboard: live prices, mood gauges (Fear & Greed, BTC dominance, Altcoin Season), spike table with explainers. "Same data, readable on mobile." |
| 0:65–0:80 | Terminal | MCP: pipe `tools/list` into `python3 -m mossradar.cli mcp`, then call `scan_spikes` and show the JSON coming back. "And because this is the AI Agents track — the whole screener is an MCP server. Any LLM can ask it what's moving." |
| 0:80–0:90 | Browser | README spike-score formula on screen. "The score is fully documented — turnover percentile, 24h and 7d momentum, nothing hidden. MossRadar — what's moving and why." |

## Screenshots to take for the submission

1. `test-live` output (all endpoints live).
2. `scan` output (top-10 table + explainer lines).
3. Dashboard in a browser (desktop + one mobile-width shot).
4. Telegram alert on a phone.
5. MCP `scan_spikes` call/response.

Save them under `demo/` (screenshots) and `demo/evidence/` (API responses).
