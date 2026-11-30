"""MCP server — stdio JSON-RPC, so any LLM agent can use MossRadar.

Tools (this is the AI Agents & Automation track's core: live market data
in front of an LLM):
  scan_spikes   — top-10 volume spikes with scores + plain-language explainers
  explain_coin  — deep-dive one coin by symbol (quotes/latest + explainer)
  market_mood   — global metrics, Fear & Greed, CMC100/20, Altcoin Season, trending

Protocol: newline-delimited JSON-RPC 2.0 on stdin/stdout.
Supports initialize, tools/list, tools/call, ping. No dependencies.
"""
from __future__ import annotations

import json
import sys

from .cmc import CMCClient
from .explain import explain_all, explain_coin
from .mood import fetch_mood, rotation_reading
from .scanner import rank_spikes
from .server import run_scan
from .store import load_previous_volumes


def _tool_defs() -> list[dict]:
    return [
        {"name": "scan_spikes",
         "description": "Top 10 volume-spike coins from CMC listings/latest, "
                        "with spike scores (0-100) and plain-language explainers.",
         "inputSchema": {"type": "object",
                         "properties": {"limit": {"type": "integer",
                                                  "description": "Coins to rank (default 200)"}},
                         "additionalProperties": False}},
        {"name": "explain_coin",
         "description": "Explain one coin by symbol: live quote, spike score, "
                        "and a plain-language explanation from the numbers only.",
         "inputSchema": {"type": "object",
                         "properties": {"symbol": {"type": "string"}},
                         "required": ["symbol"], "additionalProperties": False}},
        {"name": "market_mood",
         "description": "Market context: total cap, BTC/ETH dominance, Fear & "
                        "Greed, CMC100/CMC20, Altcoin Season index, trending coins.",
         "inputSchema": {"type": "object", "properties": {},
                         "additionalProperties": False}},
    ]


def _call_tool(client: CMCClient, name: str, args: dict) -> dict:
    if name == "scan_spikes":
        result = run_scan(client, limit=int(args.get("limit") or 200))
        return {"content": [{"type": "text",
                             "text": json.dumps(result, indent=2)}]}
    if name == "market_mood":
        mood = fetch_mood(client)
        mood["rotation_reading"] = rotation_reading(mood)
        return {"content": [{"type": "text",
                             "text": json.dumps(mood, indent=2)}]}
    if name == "explain_coin":
        symbol = str(args.get("symbol", "")).upper().strip()
        if not symbol:
            raise ValueError("symbol is required")
        if client.mode == "limited":
            # Keyless fallback: resolve BTC/ETH from simple/price only.
            prices = client.simple_price()
            known = {"BTC": prices.get("1", {}).get("price"),
                     "ETH": prices.get("1027", {}).get("price")}
            if symbol not in known:
                return {"content": [{"type": "text",
                    "text": (f"Limited mode: explain_coin for {symbol} needs "
                             "CMC_API_KEY (quotes/latest is keyed). "
                             f"Live keyless prices: BTC ${known['BTC']:,.2f}, "
                             f"ETH ${known['ETH']:,.2f}.")}]}
            return {"content": [{"type": "text",
                "text": json.dumps({"symbol": symbol,
                                    "price_usd": known[symbol],
                                    "mode": "limited",
                                    "explanation": f"{symbol} is trading at "
                                    f"${known[symbol]:,.2f} (live keyless price). "
                                    "Full spike context needs CMC_API_KEY."},
                                   indent=2)}]}
        matches = client.coin_map(symbol)
        if not matches:
            raise ValueError(f"No CMC coin found for symbol {symbol}")
        coin_id = matches[0]["id"]
        quote = client.quotes_latest(str(coin_id))[0]
        listings = client.listings_latest(limit=200)
        scored = rank_spikes(listings, top_n=200)
        mine = next((c for c in scored if c["id"] == coin_id), None)
        if mine is None:
            mine = {"id": coin_id, "name": quote.get("name"), "symbol": symbol,
                    "score": 0.0, "turnover": 0.0, "turnover_percentile": 0.0,
                    "percent_change_24h": (quote.get("quote", {}).get("USD", {}) or {}).get("percent_change_24h"),
                    "percent_change_7d": (quote.get("quote", {}).get("USD", {}) or {}).get("percent_change_7d"),
                    "volume_24h_usd": (quote.get("quote", {}).get("USD", {}) or {}).get("volume_24h")}
        mood = fetch_mood(client)
        prev = load_previous_volumes()
        mine["explanation"] = explain_coin(mine, listings, mood,
                                           prev_volume=prev.get(symbol))
        return {"content": [{"type": "text",
                             "text": json.dumps(mine, indent=2)}]}
    raise ValueError(f"Unknown tool: {name}")


def _handle(client: CMCClient, msg: dict) -> dict | None:
    method = msg.get("method")
    req_id = msg.get("id")
    if method == "initialize":
        return {"jsonrpc": "2.0", "id": req_id,
                "result": {"protocolVersion": "2024-11-05",
                           "capabilities": {"tools": {}},
                           "serverInfo": {"name": "mossradar",
                                          "version": "1.0.0"}}}
    if method == "notifications/initialized":
        return None
    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id,
                "result": {"tools": _tool_defs()}}
    if method == "tools/call":
        params = msg.get("params", {})
        try:
            result = _call_tool(client, params.get("name", ""),
                                params.get("arguments") or {})
            return {"jsonrpc": "2.0", "id": req_id, "result": result}
        except Exception as exc:  # noqa: BLE001 — JSON-RPC error, not a crash
            return {"jsonrpc": "2.0", "id": req_id,
                    "error": {"code": -32603, "message": str(exc)}}
    return {"jsonrpc": "2.0", "id": req_id,
            "error": {"code": -32601, "message": f"Method not found: {method}"}}


def run_mcp() -> None:
    """Read JSON-RPC lines on stdin, write responses on stdout."""
    client = CMCClient()
    sys.stderr.write(f"mossradar MCP server ready (mode: {client.mode})\n")
    sys.stderr.flush()
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError as exc:
            sys.stdout.write(json.dumps(
                {"jsonrpc": "2.0", "id": None,
                 "error": {"code": -32700, "message": f"Parse error: {exc}"}}) + "\n")
            sys.stdout.flush()
            continue
        resp = _handle(client, msg)
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
