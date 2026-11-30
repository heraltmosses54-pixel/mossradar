"""Telegram alerts — real code, optional config.

Sends via the Telegram Bot API (sendMessage) when TELEGRAM_BOT_TOKEN and
TELEGRAM_CHAT_ID are set. --dry-run prints the exact message payload
instead of sending. If not configured, the scan prints
"Telegram not configured — alerts skipped (set TELEGRAM_BOT_TOKEN +
TELEGRAM_CHAT_ID)" and continues. No token is ever hardcoded.
"""
from __future__ import annotations

import json
import os
import urllib.request

API = "https://api.telegram.org/bot{token}/sendMessage"


def build_message(alerts: list[dict]) -> str:
    """The exact alert text, one line per alert coin + explainer."""
    lines = ["🚨 MossRadar spike alert"]
    for coin in alerts:
        price = coin.get("price_usd")
        price_txt = f"${price:,.4f}" if price else "price n/a"
        pct = coin.get("percent_change_24h")
        pct_txt = f"{pct:+.1f}% in 24h" if pct is not None else "24h change n/a"
        lines.append(f"{coin['symbol']}: score {coin['score']:.0f}/100, "
                     f"{pct_txt}, {price_txt}")
        if coin.get("explanation"):
            lines.append(coin["explanation"])
    return "\n".join(lines)


def send_alerts(alerts: list[dict], dry_run: bool = False) -> dict:
    """Send (or dry-run) the alert message. Returns a status dict."""
    if not alerts:
        return {"sent": False, "reason": "no alerts triggered"}
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID")
    message = build_message(alerts)
    if dry_run:
        print("--- Telegram payload (dry-run, NOT sent) ---")
        print(json.dumps({"chat_id": chat_id or "<not set>",
                          "text": message}, indent=2, ensure_ascii=False))
        return {"sent": False, "dry_run": True, "text": message}
    if not token or not chat_id:
        print("Telegram not configured — alerts skipped "
              "(set TELEGRAM_BOT_TOKEN + TELEGRAM_CHAT_ID)")
        return {"sent": False, "reason": "telegram not configured"}
    payload = json.dumps({"chat_id": chat_id, "text": message}).encode("utf-8")
    req = urllib.request.Request(API.format(token=token), data=payload,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        result = json.loads(resp.read().decode("utf-8"))
    if not result.get("ok"):
        raise RuntimeError(f"Telegram API error: {result}")
    return {"sent": True, "message_id": result["result"]["message_id"]}
