"""Website health checks for developer URLs."""

from __future__ import annotations

import logging

from config import WEBSITE_TIMEOUT_SECONDS
from modules.utils import normalize_url

LOGGER = logging.getLogger(__name__)


def check_website(url: str, timeout: int = WEBSITE_TIMEOUT_SECONDS) -> str:
    """Return alive, dead, timeout, invalid_ssl, or missing for a developer website."""
    try:
        import requests
    except ImportError:
        LOGGER.warning("requests is not installed; website checks are skipped")
        return "skipped"

    normalized = normalize_url(url)
    if not normalized:
        return "missing"

    try:
        response = requests.head(normalized, timeout=timeout, allow_redirects=True)
        if response.status_code in {403, 405}:
            response = requests.get(normalized, timeout=timeout, allow_redirects=True)
        return "alive" if response.status_code < 500 else "dead"
    except requests.exceptions.SSLError:
        return "invalid_ssl"
    except requests.exceptions.Timeout:
        return "timeout"
    except requests.exceptions.RequestException as exc:
        LOGGER.debug("Website check failed for %s: %s", normalized, exc)
        return "dead"
