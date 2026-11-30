"""JSON snapshot store — the baseline for "volume vs yesterday".

Each scan saves a timestamped JSON snapshot of the top 200 under
data/snapshots/ (gitignored). A later scan compares current volume_24h
against the most recent snapshot from a previous UTC day. If no prior
snapshot exists, callers get an empty dict and say so — never fabricate
a baseline.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone

SNAPSHOT_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)),
                            "data", "snapshots")


def save_snapshot(listings: list[dict], mode: str, directory: str = SNAPSHOT_DIR) -> str:
    """Save one snapshot; returns the path written."""
    os.makedirs(directory, exist_ok=True)
    now = datetime.now(timezone.utc)
    payload = {
        "timestamp_utc": now.isoformat(),
        "mode": mode,
        "coins": [
            {"symbol": c.get("symbol"),
             "volume_24h_usd": (c.get("quote", {}).get("USD", {}) or {}).get("volume_24h")}
            for c in listings
        ],
    }
    path = os.path.join(directory, now.strftime("%Y%m%dT%H%M%SZ") + ".json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh)
    return path


def load_previous_volumes(directory: str = SNAPSHOT_DIR) -> dict[str, float]:
    """Volumes from the most recent snapshot dated a previous UTC day.

    Returns {} when there is no usable prior snapshot."""
    try:
        files = sorted(f for f in os.listdir(directory) if f.endswith(".json"))
    except FileNotFoundError:
        return {}
    today = datetime.now(timezone.utc).strftime("%Y%m%d")
    for name in reversed(files):
        if name[:8] == today:
            continue  # same-day snapshots are not a "yesterday" baseline
        try:
            with open(os.path.join(directory, name), encoding="utf-8") as fh:
                payload = json.load(fh)
            return {c["symbol"]: c["volume_24h_usd"]
                    for c in payload.get("coins", [])
                    if c.get("volume_24h_usd") is not None}
        except (OSError, json.JSONDecodeError, KeyError):
            continue
    return {}
