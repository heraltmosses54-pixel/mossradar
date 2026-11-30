"""MossRadar CLI — one command to run everything.

  python3 -m mossradar.cli scan [--limit 200] [--dry-run]
  python3 -m mossradar.cli serve [--port 8000]
  python3 -m mossradar.cli mcp
  python3 -m mossradar.cli test-live
"""
from __future__ import annotations

import argparse
import json
import os
import sys

from .alerts import send_alerts
from .cmc import CMCClient, ENDPOINTS
from .mcp_server import run_mcp
from .server import run_scan, serve


def cmd_scan(args) -> int:
    client = CMCClient()
    print(f"MossRadar scan — mode: {client.mode}")
    if client.mode == "limited":
        print("LIMITED MODE: no CMC_API_KEY. Keyless endpoints are tried "
              "best-effort (availability varies minute to minute); "
              "set CMC_API_KEY for full reliable access.")
    result = run_scan(client, limit=args.limit)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    if result.get("spikes"):
        print(f"\nTop {len(result['spikes'])} spikes "
              f"(credits used: {result['credits_used']}):")
        for coin in result["spikes"]:
            flag = " 🚨 ALERT" if coin["is_alert"] else ""
            print(f"  {coin['symbol']:>6}  score {coin['score']:>5.1f}  "
                  f"{coin['percent_change_24h']:+.1f}% 24h{flag}")
            print(f"         {coin['explanation']}")
        alerts = result.get("alerts") or []
        if alerts:
            try:
                send_alerts(alerts, dry_run=args.dry_run)
            except Exception as exc:  # noqa: BLE001 — alerts never break a scan
                print(f"Telegram send failed: {exc}")
        elif args.dry_run:
            print("\n--dry-run: no alerts triggered, nothing sent.")
    else:
        live = result.get("live_prices") or []
        for p in live:
            if p.get("price_usd"):
                print(f"  {p['symbol']}: ${p['price_usd']:,.2f} (live, keyless)")
        print("Spike screener unavailable in limited mode — set CMC_API_KEY.")
    print(f"Credits used: {client.credits_used}")
    return 0


def cmd_test_live(args) -> int:
    """Probe every endpoint and report live / key-required / rate-limited."""
    client = CMCClient()
    print(f"MossRadar test-live — mode: {client.mode} "
          f"(key {'set' if client.api_key else 'NOT set'})")
    rows = []
    for name in ("simple_price", "listings", "quotes", "map",
                 "global_metrics", "fear_greed", "cmc100", "cmc20",
                 "altcoin_season", "trending"):
        probe = client.probe(name)
        rows.append(probe)
        print(f"  {name:<16} {probe['status']:<14} {probe['detail']}")
    print(f"Credits used: {client.credits_used}")
    live = sum(1 for r in rows if r["status"] == "live")
    print(f"{live}/{len(rows)} endpoints live.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="mossradar",
                                     description="What's moving and why, in plain language.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_scan = sub.add_parser("scan", help="One scan: spikes + explainer + alerts")
    p_scan.add_argument("--limit", type=int, default=200)
    p_scan.add_argument("--dry-run", action="store_true",
                        help="Print Telegram payload instead of sending")
    p_scan.set_defaults(func=cmd_scan)

    p_serve = sub.add_parser("serve", help="Dashboard at http://localhost:PORT")
    p_serve.add_argument("--port", type=int, default=8000)
    p_serve.set_defaults(func=lambda a: (serve(a.port), 0)[1])

    p_mcp = sub.add_parser("mcp", help="MCP server on stdio")
    p_mcp.set_defaults(func=lambda a: (run_mcp(), 0)[1])

    p_test = sub.add_parser("test-live", help="Probe every CMC endpoint live")
    p_test.set_defaults(func=cmd_test_live)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
