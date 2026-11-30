# MossRadar — submission notes

- **Hackathon:** Build with CMC: API Hackathon, Round 2
  (https://dorahacks.io/hackathon/coinmarketcap-api-202611/detail)
- **Track:** AI Agents & Automation
- **Repo:** (parent uploads to GitHub — link added at submission time)
- **Demo:** screen recording per `demo-video-script.md` (record with a real
  `CMC_API_KEY`; the build on this machine runs in limited mode without one)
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
