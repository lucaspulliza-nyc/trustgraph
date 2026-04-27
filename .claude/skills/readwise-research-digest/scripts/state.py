"""
Minimal state management for incremental sync.

Tracks the last successful sync timestamp so subsequent runs only
pull newly-updated documents from Readwise.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone

from config import STATE_DIR, STATE_FILE


def load_last_sync() -> str | None:
    """Return the ISO-8601 timestamp of the last successful sync, or None."""
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    if STATE_FILE.exists():
        data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        return data.get("last_sync")
    return None


def save_last_sync(ts: str | None = None) -> None:
    """Persist the current UTC time (or a given timestamp) as last sync."""
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    if ts is None:
        ts = datetime.now(timezone.utc).isoformat()
    STATE_FILE.write_text(
        json.dumps({"last_sync": ts, "updated": datetime.now(timezone.utc).isoformat()}),
        encoding="utf-8",
    )


def reset_state() -> None:
    """Delete state so the next run does a full sync."""
    if STATE_FILE.exists():
        STATE_FILE.unlink()
