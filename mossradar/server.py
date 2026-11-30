"""Dashboard server — stdlib http.server only, no build step.

Routes:
  GET /                 dashboard (dashboard/index.html)
  GET /app.js, /styles.css   static assets
  GET /api/status       mode (live/limited), per-endpoint probe results,
                        credits used, key presence (never the key itself)
  GET /api/scan         one fresh scan (listings -> spike ranking + explainer)
  GET /api/mood         global metrics + indices + trending
  GET /api/price        keyless live BTC/ETH price (works in limited mode)

Listings are cached 60 s (CMC data refreshes ~1 min). Every JSON payload
carries "mode" so the dashboard can show the live/degraded badge honestly.
"""
from __future__ import annotations

import json
import os
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from .alerts import send_alerts
from .cmc import CMCClient
from .explain import explain_all
from .mood import fetch_mood
from .scanner import rank_spikes
from .store import load_previous_volumes, save_snapshot

DASHBOARD_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "dashboard")
CACHE_TTL = 60


class Radar:
    """Holds one CMC client + a 60 s scan cache shared by all routes."""

    def __init__(self):
        self.client = CMCClient()
        self._cache: dict | None = None
        self._cache_at = 0.0
        self._lock = threading.Lock()

    def scan(self, limit: int = 200) -> dict:
        with self._lock:
            if self._cache and time.time() - self._cache_at < CACHE_TTL:
                return self._cache
            result = run_scan(self.client, limit=limit)
            self._cache, self._cache_at = result, time.time()
            return result

    def status(self) -> dict:
        probes = {name: self.client.probe(name) for name in
                  ("simple_price", "listings", "global_metrics",
                   "fear_greed", "cmc100", "altcoin_season", "trending")}
        return {
            "mode": self.client.mode,
            "api_key_configured": bool(self.client.api_key),
            "credits_used_this_process": self.client.credits_used,
            "endpoints": probes,
            "note": ("Limited mode: only BTC/ETH simple price is live. "
                     "Set CMC_API_KEY for the full screener."
                     if self.client.mode == "limited" else
                     "Live mode: full CMC Pro API."),
        }


def run_scan(client: CMCClient, limit: int = 200) -> dict:
    """One scan: listings -> ranking -> explainer -> snapshot. Shared by
    the CLI, the dashboard API and the MCP server so all three agree.

    In limited mode listings are attempted keyless (best effort — the
    anonymous pool sometimes answers); when that fails the scan degrades
    to live prices + whatever mood fields answered, and says so."""
    from .cmc import CMCError

    mood = fetch_mood(client)
    try:
        listings = client.listings_latest(limit=limit)
    except CMCError as exc:
        if client.mode != "limited":
            raise
        try:
            prices = client.simple_price()
        except Exception as exc2:  # noqa: BLE001 — limited mode must not crash
            return {"mode": "limited", "spikes": [], "mood": mood,
                    "error": f"Keyless price endpoint failed: {exc2}",
                    "credits_used": client.credits_used}
        live = [{"symbol": "BTC", "price_usd": prices.get("1", {}).get("price")},
                {"symbol": "ETH", "price_usd": prices.get("1027", {}).get("price")}]
        return {
            "mode": "limited",
            "spikes": [],
            "live_prices": live,
            "mood": mood,
            "note": ("Limited mode — no CMC_API_KEY. The keyless listings "
                     f"endpoint did not answer this time ({exc}), so the "
                     "spike screener is unavailable right now. Live prices "
                     "above are real, from the keyless simple/price endpoint; "
                     "mood fields above are whatever the keyless pool answered."),
            "credits_used": client.credits_used,
        }
    prev = load_previous_volumes()
    top = explain_all(rank_spikes(listings), listings, mood, prev)
    try:
        save_snapshot(listings, client.mode)
    except OSError:
        pass  # snapshot is a bonus, never breaks the scan
    return {
        "mode": "live" if client.mode == "live" else "limited",
        "spikes": top,
        "alerts": [c for c in top if c["is_alert"]],
        "mood": mood,
        "baseline": ("compared against yesterday's snapshot"
                     if prev else "no prior snapshot — volume vs yesterday unavailable"),
        "credits_used": client.credits_used,
    }


class Handler(SimpleHTTPRequestHandler):
    radar: Radar = None  # set by serve()

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=DASHBOARD_DIR, **kwargs)

    def _json(self, payload: dict, status: int = 200) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):  # noqa: N802
        path = urlparse(self.path).path
        if path == "/api/status":
            self._json(self.radar.status())
        elif path == "/api/scan":
            try:
                self._json(self.radar.scan())
            except Exception as exc:  # noqa: BLE001
                self._json({"mode": self.radar.client.mode, "spikes": [],
                            "error": str(exc)}, status=502)
        elif path == "/api/mood":
            self._json(fetch_mood(self.radar.client))
        elif path == "/api/price":
            try:
                prices = self.radar.client.simple_price()
                self._json({"mode": self.radar.client.mode,
                            "BTC": prices.get("1", {}).get("price"),
                            "ETH": prices.get("1027", {}).get("price")})
            except Exception as exc:  # noqa: BLE001
                self._json({"error": str(exc)}, status=502)
        elif path in ("/", "/index.html", "/app.js", "/styles.css"):
            super().do_GET()
        else:
            self.send_error(404, "Not found")

    def log_message(self, fmt, *args):  # keep the console quiet
        pass


def serve(port: int = 8000) -> None:
    radar = Radar()
    Handler.radar = radar
    httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"MossRadar dashboard: http://localhost:{port}  (mode: {radar.client.mode})")
    if radar.client.mode == "limited":
        print("Limited mode — set CMC_API_KEY for the full screener.")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
