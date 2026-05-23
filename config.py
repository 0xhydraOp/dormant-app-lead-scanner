"""Default configuration for the dormant app acquisition scanner."""

from __future__ import annotations

from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
LOG_DIR = BASE_DIR / "logs"
CACHE_DIR = BASE_DIR / "cache"

DEFAULT_OUTPUT = DATA_DIR / "leads.csv"
DEFAULT_DB_PATH = DATA_DIR / "playstore.db"
DEFAULT_CACHE_PATH = CACHE_DIR / "app_metadata.json"

KEYWORDS = [
    "vpn",
    "launcher",
    "photo editor",
    "video player",
    "music player",
    "file manager",
    "browser",
    "gallery",
    "qr scanner",
    "flashlight",
]

PERSONAL_EMAIL_DOMAINS = {
    "gmail.com",
    "googlemail.com",
    "yahoo.com",
    "yahoo.co.in",
    "outlook.com",
    "hotmail.com",
    "live.com",
    "icloud.com",
    "proton.me",
    "protonmail.com",
    "aol.com",
    "zoho.com",
}

RISKY_CATEGORIES = {
    "FINANCE",
    "MEDICAL",
    "HEALTH_AND_FITNESS",
    "DATING",
    "PARENTING",
}

DEFAULT_COUNTRY = "us"
DEFAULT_LANGUAGE = "en"
DEFAULT_LIMIT = 100
DEFAULT_MIN_INSTALLS = 10_000
DEFAULT_MAX_PREFERRED_INSTALLS = 500_000
DEFAULT_CUTOFF_YEAR = 2023
DEFAULT_SCORE_THRESHOLD = 60

REQUEST_DELAY_SECONDS = 1.0
REQUEST_DELAY_JITTER_SECONDS = 0.75
MAX_RETRIES = 3
WEBSITE_TIMEOUT_SECONDS = 5
