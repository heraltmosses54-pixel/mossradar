# MossRadar — submission notes

- **Hackathon:** Build with CMC: API Hackathon, Round 2
  (https://dorahacks.io/hackathon/coinmarketcap-api-202611/detail)
- **Track:** AI Agents & Automation
- **Repo:** (parent uploads to GitHub — link added at submission time)
- **Demo:** `demo/mossradar-demo.mp4` — 93.3 s, 1280×720, 24 fps, narrated
  (Piper en_US-ryan-medium, −14.3 LUFS). Six shots per
  `demo-video-script.md`: test-live (9/10 endpoints live), scan top-10,
  Telegram dry-run payload, dashboard, MCP `scan_spikes`, score formula.
  No screen recorder exists on this VM, so the frames are PIL renders of the
  live keyed-server responses (same data the dashboard/CLI show) — every
  number on screen comes from the live API responses captured 30 Nov 2026
  ~10:30 WIB (saved in `demo/evidence/live-demo-data.json`). Screenshots:
  `demo/screenshots/dashboard-desktop.png` (1280×800) and
  `demo/screenshots/dashboard-mobile.png` (390×844), same live data.
  Live numbers in the demo: TAG 78.2, PONS 77.0, ICNT 72.4 (top 3 spikes);
  BTC $60,229.61, ETH $1,667.02; Fear & Greed 10 (Extreme fear); BTC
  dominance 58.7%; Altcoin Season 59; total cap $2.07T.
- **Endpoints used:** listings/latest, quotes/latest, map,
  global-metrics/quotes/latest, fear-and-greed/latest, cmc100-latest,
  cmc20-latest, altcoin-season-index/latest, trending/latest, simple/price
  (full list + evidence in `API-EVIDENCE.md` and `README.md`).

## X post draft (do NOT post — prepared for the submission step)

> I built MossRadar for #BuildwithCMC 📡 — a screener that tells you what's
> moving and why, in plain language.
>
> Volume-spike scoring across the top 200 · plain-English explainers from the
> numbers only · Telegram spike alerts · and the whole thing as an MCP server
> so any LLM can ask it what's moving.
>
> Python stdlib only. Zero dependencies. Live @CoinMarketCap data.
>
> Demo: [VIDEO LINK]
> Submission: [DORAHACKS LINK]
> #BuildwithCMC

## What the API made possible

- One `listings/latest` call carries everything the spike score needs
  (volume, market cap, 24h/7d change for 200 coins) — the whole screener is
  cheap on credits.
- The proprietary indices are the differentiator: Fear & Greed, CMC100/20
  and the Altcoin Season index let the explainer cross-reference a spike
  against market rotation — data no other API offers. That's the "why".
- `simple/price` on the keyless public API genuinely works without an
  account, so the app can always show something live, even with no key.

## Where the API got in the way

- The keyless public API is effectively exhausted from a shared-IP VM:
  `listings/latest`, `global-metrics` and `altcoin-season` all return
  error 1022 (anonymous limit), `trending` requires a key outright (1005),
  and Fear & Greed 500s keyless. So the full screener cannot be demoed
  without a real key — the app runs in a clearly-labelled limited mode
  instead, and never fakes data to fill the gap.
- The sandbox API with the documented demo key returned nothing usable
  from this environment, so there was no way to develop the keyed paths
  against live data without a real account.
- Consequence for the demo: the screen recording must be made with a real
  free-tier key (free Basic tier, 15,000 credits/mo — enough for this app).
  Done: the demo video + screenshots were built from the live keyed server
  (see Demo above); the `trending` endpoint still 403s on the free plan,
  which the demo shows honestly instead of hiding.

## Revised self-judge (rubric: Does it work 30 / Usefulness 25 /
Interesting use 20 / Code quality+docs 15 / Presentation 10)

- Does it work (30): **26** — unchanged; one command, no build/key to start;
  full screener ran live keyed; keyed paths verified (9/10 live).
- Usefulness (25): **22** — unchanged.
- Interesting use of API (20): **18** — unchanged.
- Code quality + docs (15): **14** — unchanged.
- Presentation (10): **8** (was 7) — the demo video now exists and covers all
  six scripted shots with live data + narration, and both screenshots show
  real live data (desktop + mobile). Docked: frames are PIL renders, not a
  true screen recording (no recorder/browser on this VM); no Telegram alert
  on a real phone (dry-run payload only — Telegram not configured).
- **Total: 88/100** (was 87).
