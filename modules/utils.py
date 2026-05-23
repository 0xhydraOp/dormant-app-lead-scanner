"""Utility helpers for parsing, logging, directories, and throttling."""

from __future__ import annotations

import json
import logging
import random
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from config import CACHE_DIR, DATA_DIR, LOG_DIR, REQUEST_DELAY_JITTER_SECONDS, REQUEST_DELAY_SECONDS


def ensure_directories() -> None:
    """Create runtime directories if they do not exist."""
    for directory in (DATA_DIR, LOG_DIR, CACHE_DIR):
        directory.mkdir(parents=True, exist_ok=True)


def setup_logging(verbose: bool = False) -> None:
    """Configure file and console logging."""
    ensure_directories()
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[
            logging.FileHandler(LOG_DIR / "scraper.log", encoding="utf-8"),
            logging.StreamHandler(),
        ],
    )


def parse_installs(value: Any) -> int:
    """Convert install counts such as '10,000+' or '1M+' into integers."""
    if value is None:
        return 0
    if isinstance(value, int):
        return value
    text = str(value).strip().upper().replace(",", "").replace("+", "")
    if not text:
        return 0

    multiplier = 1
    if text.endswith("B"):
        multiplier = 1_000_000_000
        text = text[:-1]
    elif text.endswith("M"):
        multiplier = 1_000_000
        text = text[:-1]
    elif text.endswith("K"):
        multiplier = 1_000
        text = text[:-1]

    match = re.search(r"\d+(?:\.\d+)?", text)
    if not match:
        return 0
    return int(float(match.group(0)) * multiplier)


def parse_updated(value: Any) -> datetime | None:
    """Normalize Google Play updated values to a timezone-aware datetime."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, (int, float)):
        timestamp = value / 1000 if value > 10_000_000_000 else value
        return datetime.fromtimestamp(timestamp, tz=timezone.utc)

    text = str(value).strip()
    for fmt in ("%b %d, %Y", "%B %d, %Y", "%Y-%m-%d", "%d %B %Y", "%d %b %Y"):
        try:
            return datetime.strptime(text, fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


def normalize_url(url: str) -> str:
    """Make user-entered/developer URLs suitable for HTTP checks."""
    clean = (url or "").strip()
    if not clean:
        return ""
    if clean.startswith(("http://", "https://")):
        return clean
    return f"https://{clean}"


def rate_limit_sleep(base: float = REQUEST_DELAY_SECONDS) -> None:
    """Sleep with jitter to avoid aggressive request bursts."""
    delay = base + random.uniform(0, REQUEST_DELAY_JITTER_SECONDS)
    time.sleep(delay)


def read_json(path: Path) -> dict[str, Any]:
    """Read a JSON object from disk, returning an empty object on missing/invalid data."""
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        logging.getLogger(__name__).warning("Could not read cache file: %s", path)
        return {}


def write_json(path: Path, payload: dict[str, Any]) -> None:
    """Write JSON data atomically enough for single-process CLI use."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    tmp_path.write_text(json.dumps(payload, ensure_ascii=True, indent=2, default=str), encoding="utf-8")
    tmp_path.replace(path)
