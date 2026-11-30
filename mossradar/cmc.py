"""MossRadar CMC client — Python 3 stdlib only.

Two modes:
  * keyed  — CMC_API_KEY set (env, or a gitignored .env file): full Pro API
             at https://pro-api.coinmarketcap.com, header X-CMC_PRO_API_KEY.
  * limited — no key: only the keyless public API
             https://pro-api.coinmarketcap.com/public-api/v1/simple/price
             actually answers from this environment. Every other endpoint
             either needs a key (1005), is anonymous-limit exhausted (1022)
             or 500s. Limited mode NEVER invents data: it says so, on screen
             and in every payload (mode="limited").

Retries 429 / 5xx with exponential backoff (1s, 2s, 4s, max 3 retries).
Counts CMC credits spent per run (1 credit per call on most endpoints;
listings are batch credits, 1 per 250 results — see README).
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

KEYED_BASE = "https://pro-api.coinmarketcap.com"
KEYLESS_BASE = "https://pro-api.coinmarketcap.com/public-api"
TIMEOUT = 20

# Endpoints used by MossRadar, named explicitly (also in README + API-EVIDENCE.md).
ENDPOINTS = {
    "listings": "/v1/cryptocurrency/listings/latest",
    "quotes": "/v1/cryptocurrency/quotes/latest",
    "map": "/v1/cryptocurrency/map",
    "global_metrics": "/v1/global-metrics/quotes/latest",
    "fear_greed": "/v3/fear-and-greed/latest",
    "cmc100": "/v3/index/cmc100-latest",
    "cmc20": "/v3/index/cmc20-latest",
    "altcoin_season": "/v1/altcoin-season-index/latest",
    "trending": "/v1/cryptocurrency/trending/latest",
    "simple_price": "/v1/simple/price",  # keyless only
}


def load_dotenv(path: str = ".env") -> None:
    """Load KEY=VALUE lines from a gitignored .env file into os.environ.

    Never overwrites a variable already set in the real environment.
    """
    try:
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, _, value = line.partition("=")
                key, value = key.strip(), value.strip().strip('"').strip("'")
                if key and key not in os.environ:
                    os.environ[key] = value
    except FileNotFoundError:
        pass


class CMCError(Exception):
    """A CMC API failure, carrying the CMC status code when known."""

    def __init__(self, message: str, code: int | None = None):
        super().__init__(message)
        self.code = code


class CMCClient:
    """Thin CMC wrapper: keyed when CMC_API_KEY exists, limited otherwise."""

    def __init__(self, api_key: str | None = None):
        load_dotenv()
        self.api_key = api_key or os.environ.get("CMC_API_KEY") or None
        self.mode = "live" if self.api_key else "limited"
        self.credits_used = 0
        self.last_error: str | None = None

    # -- low level ------------------------------------------------------
    def _request(self, url: str, headers: dict | None = None) -> dict:
        """GET with retry/backoff on 429 and 5xx. Returns parsed JSON.

        CMC also reports errors inside HTTP 200 bodies (error_code != 0,
        e.g. 1022 anonymous-limit) — those raise CMCError too."""
        last_exc: Exception | None = None
        for attempt in range(4):  # 1 try + 3 retries
            req = urllib.request.Request(url, headers=headers or {})
            try:
                with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                    payload = json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError as exc:
                body = exc.read().decode("utf-8", "replace")
                try:
                    payload = json.loads(body)
                    status = payload.get("status", {})
                    code = status.get("error_code")
                    msg = status.get("error_message") or body[:200]
                except json.JSONDecodeError:
                    code, msg = None, body[:200]
                if exc.code in (429, 500, 502, 503, 504) and attempt < 3:
                    time.sleep(2 ** attempt)
                    continue
                last_exc = CMCError(f"HTTP {exc.code}: {msg}", code=code)
                break
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                if attempt < 3:
                    time.sleep(2 ** attempt)
                    continue
                last_exc = CMCError(f"Network error: {exc}")
                break
            status = payload.get("status", {}) if isinstance(payload, dict) else {}
            code = status.get("error_code")
            if code not in (0, "0", None):
                # 500-in-body is transient — retry like an HTTP 500.
                try:
                    code_int = int(code)
                except (TypeError, ValueError):
                    code_int = None
                if code_int in (429, 500, 502, 503, 504) and attempt < 3:
                    time.sleep(2 ** attempt)
                    continue
                last_exc = CMCError(
                    f"CMC error {code}: {status.get('error_message') or 'unknown'}",
                    code=code_int)
                break
            return payload
        assert last_exc is not None
        self.last_error = str(last_exc)
        raise last_exc

    def _keyed(self, path: str, params: dict | None = None) -> dict:
        if not self.api_key:
            raise CMCError("API key required for this call (CMC_API_KEY not set)",
                           code=1005)
        url = KEYED_BASE + path
        if params:
            url += "?" + urllib.parse.urlencode(params)
        self.credits_used += 1
        return self._request(url, {"X-CMC_PRO_API_KEY": self.api_key,
                                   "Accept": "application/json"})

    # -- keyless --------------------------------------------------------
    def simple_price(self, ids: str = "1,1027") -> dict:
        """Keyless public endpoint. The ONLY one that works without a key
        from this environment (verified live 2026-11-30: BTC $60,414.28,
        ETH $1,672.98 at 03:09:16Z).

        Raw shape is {"data": [{"id": 1, "price": ...}, ...], "status": ...};
        normalised here to {"1": {"price": ...}, "1027": {"price": ...}}."""
        url = KEYLESS_BASE + ENDPOINTS["simple_price"] + "?" + urllib.parse.urlencode(
            {"ids": ids})
        raw = self._request(url)
        out = {}
        for item in raw.get("data", []) if isinstance(raw, dict) else []:
            if isinstance(item, dict) and "id" in item:
                out[str(item["id"])] = {"price": item.get("price")}
        return out

    def _keyless(self, path: str, params: dict | None = None) -> dict:
        """Best-effort keyless public API call. The shared anonymous pool
        fluctuates minute to minute (1022 / 500 / 429), so callers must
        degrade gracefully when this raises."""
        url = KEYLESS_BASE + path
        if params:
            url += "?" + urllib.parse.urlencode(params)
        return self._request(url)

    def _either(self, path: str, params: dict | None = None) -> dict:
        """Keyed call when a key exists, else a best-effort keyless attempt."""
        if self.api_key:
            return self._keyed(path, params)
        return self._keyless(path, params)

    # -- keyed endpoints --------------------------------------------------
    # listings / map / global-metrics / fear-greed / cmc100 / cmc20 /
    # altcoin-season are attempted keyless in limited mode (best effort —
    # the anonymous pool sometimes answers, sometimes 1022/500s).
    # quotes and trending are keyed-only (403 keyless) and raise without a key.
    def listings_latest(self, limit: int = 200, convert: str = "USD") -> list[dict]:
        data = self._either(ENDPOINTS["listings"],
                            {"limit": limit, "convert": convert})
        return data["data"]

    def quotes_latest(self, ids: str) -> list[dict]:
        data = self._keyed(ENDPOINTS["quotes"], {"id": ids, "convert": "USD"})
        out = data["data"]
        return list(out.values()) if isinstance(out, dict) else out

    def coin_map(self, symbol: str) -> list[dict]:
        data = self._either(ENDPOINTS["map"], {"symbol": symbol})
        return data["data"]

    def global_metrics(self) -> dict:
        return self._either(ENDPOINTS["global_metrics"])["data"]

    def fear_and_greed(self) -> dict:
        return self._either(ENDPOINTS["fear_greed"])["data"]

    def cmc100(self) -> dict:
        return self._either(ENDPOINTS["cmc100"])["data"]

    def cmc20(self) -> dict:
        return self._either(ENDPOINTS["cmc20"])["data"]

    def altcoin_season(self) -> dict:
        return self._either(ENDPOINTS["altcoin_season"])["data"]

    def trending(self, limit: int = 10) -> list[dict]:
        return self._keyed(ENDPOINTS["trending"], {"limit": limit})["data"]

    # -- probing (for `test-live`) ----------------------------------------
    def probe(self, name: str) -> dict:
        """Probe one endpoint and report live / key-required / rate-limited /
        error, without raising. Used by `cli test-live` and /api/status."""
        if name == "simple_price":
            try:
                data = self.simple_price()
                return {"endpoint": name, "status": "live",
                        "detail": f"BTC ${data['1']['price']:,.2f}, "
                                  f"ETH ${data['1027']['price']:,.2f}"}
            except CMCError as exc:
                return {"endpoint": name, "status": "error", "detail": str(exc)}
        if not self.api_key:
            # No key: actually attempt the keyless public API so the probe
            # reports the REAL failure (1022 anonymous-limit, 1005
            # key-required, 500) instead of assuming one.
            path = ENDPOINTS[name]
            if name in ("listings", "trending"):
                params = {"limit": 1}
            elif name == "quotes":
                params = {"id": "1,1027", "convert": "USD"}
            else:
                params = None
            url = KEYLESS_BASE + path
            if params:
                url += "?" + urllib.parse.urlencode(params)
            try:
                self._request(url)
                return {"endpoint": name, "status": "live",
                        "detail": "OK (keyless)"}
            except CMCError as exc:
                if exc.code == 1022:
                    status = "rate-limited"
                elif exc.code in (1002, 1005):
                    status = "key-required"
                else:
                    status = "error"
                return {"endpoint": name, "status": status, "detail": str(exc)}
        path = ENDPOINTS[name]
        if name in ("listings", "trending"):
            params = {"limit": 1}
        elif name == "quotes":
            params = {"id": "1,1027", "convert": "USD"}
        else:
            params = None
        try:
            self._keyed(path, params)
            return {"endpoint": name, "status": "live", "detail": "OK"}
        except CMCError as exc:
            if exc.code == 1022 or "limit" in str(exc).lower():
                status = "rate-limited"
            elif exc.code in (1002, 1005):
                status = "key-required"
            else:
                status = "error"
            return {"endpoint": name, "status": status, "detail": str(exc)}
