"""Plain-language explainer — rule-based, no LLM key needed.

Every sentence is generated from the NUMBERS ONLY. If the data shows no
catalyst, it says so: "No catalyst is visible in market data." It never
claims a news event, partnership, listing or whale move it did not fetch.
"""
from __future__ import annotations

from .mood import rotation_reading
from .scanner import median_turnover


def _fmt_pct(x: float | None) -> str:
    if x is None:
        return "n/a"
    return f"{x:+.1f}%"


def explain_coin(scored: dict, listings: list[dict], mood: dict,
                 prev_volume: float | None = None) -> str:
    """1-2 sentences explaining one scored coin from its numbers."""
    name = scored["name"]
    sym = scored["symbol"]
    pct24 = scored["percent_change_24h"]
    pct7d = scored["percent_change_7d"]
    turnover = scored["turnover"]
    med = median_turnover(listings)
    mult = (turnover / med) if med else 0.0

    direction = "up" if (pct24 or 0) >= 0 else "down"
    pct24_txt = f"{abs(pct24):.1f}%" if pct24 is not None else "n/a"
    pct7d_txt = _fmt_pct(pct7d)
    sentence = (
        f"{name} ({sym}) is {direction} {pct24_txt} in 24h "
        f"({pct7d_txt} over 7 days) on turnover "
        f"{mult:.1f}x the top-200 median"
    )
    if scored["turnover_percentile"] >= 0.9:
        sentence += " — one of the strongest volume spikes in the top 200"
    sentence += f". Spike score {scored['score']:.0f}/100."
    if prev_volume:
        change = (scored["volume_24h_usd"] - prev_volume) / prev_volume * 100
        sentence += f" Volume is {change:+.1f}% vs yesterday's snapshot."

    rotation = rotation_reading(mood)
    if rotation:
        sentence += f" Context: {rotation}"
    else:
        sentence += " No catalyst is visible in market data."
    return sentence


def explain_all(top: list[dict], listings: list[dict], mood: dict,
                prev_volumes: dict[str, float] | None = None) -> list[dict]:
    """Attach an explanation string to each ranked coin."""
    prev_volumes = prev_volumes or {}
    out = []
    for coin in top:
        item = dict(coin)
        item["explanation"] = explain_coin(
            coin, listings, mood,
            prev_volume=prev_volumes.get(coin["symbol"]))
        out.append(item)
    return out
