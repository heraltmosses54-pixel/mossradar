"""Market mood — the context the explainer cross-references.

Pulls the CMC proprietary indices no other API has, plus global metrics:
  * global-metrics — total market cap, BTC/ETH dominance
  * fear-and-greed — market mood (0-100 + label)
  * CMC100 / CMC20 — index levels and 24h change
  * altcoin-season — 0-100 index (75+ = altcoin season, <25 = BTC season)
  * trending — what's hot (keyed only)

Every fetch is independent: one endpoint failing degrades only its own
field (value None + note), never the whole mood report. In limited mode
(no key) every keyed field is None and the report says so.
"""
from __future__ import annotations

from .cmc import CMCClient


def _safe(fn):
    try:
        return fn()
    except Exception as exc:  # noqa: BLE001 — degrade, don't crash the scan
        return {"error": str(exc)}


def fetch_mood(client: CMCClient) -> dict:
    """Return a dict of mood fields; missing ones are None with a note.

    Every fetch is independent and best-effort: in limited mode each
    endpoint is attempted keyless and the shared anonymous pool sometimes
    answers (Fear & Greed, Altcoin Season, CMC100/20, global metrics all
    answered at least once on 2026-11-30) and sometimes 1022/500s. A failed
    endpoint degrades only its own field, never the whole report."""
    mood: dict = {"mode": client.mode}
    gm = _safe(client.global_metrics)
    fg = _safe(client.fear_and_greed)
    c100 = _safe(client.cmc100)
    c20 = _safe(client.cmc20)
    asi = _safe(client.altcoin_season)
    tr = _safe(lambda: client.trending(limit=10))

    quote = (gm.get("quote", {}).get("USD", {}) if isinstance(gm, dict) else {}) or {}
    mood.update({
        "total_market_cap_usd": quote.get("total_market_cap"),
        "btc_dominance": gm.get("btc_dominance") if isinstance(gm, dict) else None,
        "eth_dominance": gm.get("eth_dominance") if isinstance(gm, dict) else None,
        "fear_greed_value": fg.get("value") if isinstance(fg, dict) else None,
        "fear_greed_label": fg.get("value_classification") if isinstance(fg, dict) else None,
        "cmc100_change_24h": _index_change(c100),
        "cmc20_change_24h": _index_change(c20),
        "altcoin_season_index": _altcoin_index(asi),
        "trending": [t.get("symbol") for t in tr if isinstance(t, dict)][:10]
        if isinstance(tr, list) else [],
        "note": None,
    })
    if client.mode == "limited":
        missing = [k for k in ("total_market_cap_usd", "btc_dominance",
                               "fear_greed_value", "altcoin_season_index")
                   if mood.get(k) is None]
        if missing:
            mood["note"] = ("Limited mode: some mood fields are unavailable "
                            "right now (keyless anonymous pool exhausted for "
                            f"{', '.join(missing)}). Set CMC_API_KEY for "
                            "reliable data; trending needs a key.")
    return mood


def _altcoin_index(asi) -> float | None:
    # Live shape uses "altcoin_index"; the docs name "altcoin_season_index".
    if not isinstance(asi, dict):
        return None
    return asi.get("altcoin_index", asi.get("altcoin_season_index"))


def _index_change(index_data) -> float | None:
    # Live shape: {"value": ..., "value_24h_percentage_change": ...}.
    # Keyed shape: {"quote": {"USD": {"percent_change_24h": ...}}}.
    if not isinstance(index_data, dict):
        return None
    if "value_24h_percentage_change" in index_data:
        return index_data["value_24h_percentage_change"]
    quote = index_data.get("quote", {}).get("USD", {}) or {}
    return quote.get("percent_change_24h")


def rotation_reading(mood: dict) -> str | None:
    """The cross-reference the explainer uses: dominance + altcoin season.

    Returns a plain-language sentence, or None when the data is absent.
    Never invents a cause — it only describes what the two numbers say
    together."""
    btc_dom = mood.get("btc_dominance")
    asi = mood.get("altcoin_season_index")
    if btc_dom is None and asi is None:
        return None
    parts = []
    if asi is not None:
        if asi >= 75:
            parts.append(f"the Altcoin Season index is {asi:.0f} (altcoin season)")
        elif asi <= 25:
            parts.append(f"the Altcoin Season index is {asi:.0f} (Bitcoin season)")
        else:
            parts.append(f"the Altcoin Season index is {asi:.0f} (neutral)")
    if btc_dom is not None:
        parts.append(f"BTC dominance is {btc_dom:.1f}%")
    if not parts:
        return None
    if asi is not None and asi >= 75:
        parts.append("which reads as rotation into alts")
    elif asi is not None and asi <= 25:
        parts.append("which reads as money favouring Bitcoin")
    return "; ".join(parts) + "."
