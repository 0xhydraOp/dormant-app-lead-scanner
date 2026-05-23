"""Google Play discovery and metadata extraction."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from config import DEFAULT_CACHE_PATH, DEFAULT_LANGUAGE, MAX_RETRIES
from modules.models import AppRecord
from modules.utils import parse_installs, parse_updated, rate_limit_sleep, read_json, write_json

LOGGER = logging.getLogger(__name__)

try:
    from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential
except ImportError:
    def retry(*_args: object, **_kwargs: object):  # type: ignore[no-untyped-def]
        def decorator(func):  # type: ignore[no-untyped-def]
            return func

        return decorator

    def retry_if_exception_type(_exception_type: object) -> None:
        return None

    def stop_after_attempt(_attempts: int) -> None:
        return None

    def wait_exponential(**_kwargs: object) -> None:
        return None


class PlayStoreScanner:
    """Keyword-driven scanner built on google-play-scraper."""

    def __init__(
        self,
        country: str,
        language: str = DEFAULT_LANGUAGE,
        cache_path: Path = DEFAULT_CACHE_PATH,
        use_cache: bool = True,
    ) -> None:
        self.country = country
        self.language = language
        self.cache_path = cache_path
        self.use_cache = use_cache
        self.cache = read_json(cache_path) if use_cache else {}

        try:
            from google_play_scraper import app, search
        except ImportError as exc:
            raise RuntimeError(
                "Missing dependency: install packages with `pip install -r requirements.txt`."
            ) from exc

        self._app = app
        self._search = search

    def discover_app_ids(self, keywords: list[str], limit: int) -> dict[str, str]:
        """Search keywords and return package_name -> source_keyword."""
        discovered: dict[str, str] = {}
        for keyword in keywords:
            LOGGER.info("Searching keyword: %s", keyword)
            try:
                results = self._search_with_retry(keyword, limit)
            except Exception as exc:
                LOGGER.warning("Search failed for keyword %s: %s", keyword, exc)
                continue

            for result in results:
                package_name = result.get("appId") or result.get("packageName")
                if package_name and package_name not in discovered:
                    discovered[package_name] = keyword
            rate_limit_sleep()
        return discovered

    def fetch_apps(self, app_sources: dict[str, str]) -> list[AppRecord]:
        """Fetch app details for each package name."""
        records: list[AppRecord] = []
        for index, (package_name, source_keyword) in enumerate(app_sources.items(), start=1):
            LOGGER.info("Fetching app %s/%s: %s", index, len(app_sources), package_name)
            try:
                payload = self._get_app_payload(package_name)
                if not payload:
                    continue
                records.append(self._normalize_app(payload, source_keyword))
            except Exception as exc:
                LOGGER.warning("App detail fetch failed for %s: %s", package_name, exc)
            rate_limit_sleep()

        if self.use_cache:
            write_json(self.cache_path, self.cache)
        return records

    def _get_app_payload(self, package_name: str) -> dict[str, Any] | None:
        if self.use_cache and package_name in self.cache:
            return self.cache[package_name]

        payload = self._app_with_retry(package_name)
        if self.use_cache:
            self.cache[package_name] = payload
            write_json(self.cache_path, self.cache)
        return payload

    @retry(
        retry=retry_if_exception_type(Exception),
        stop=stop_after_attempt(MAX_RETRIES),
        wait=wait_exponential(multiplier=1, min=1, max=8),
        reraise=True,
    )
    def _search_with_retry(self, keyword: str, limit: int) -> list[dict[str, Any]]:
        return self._search(keyword, lang=self.language, country=self.country, n_hits=limit)

    @retry(
        retry=retry_if_exception_type(Exception),
        stop=stop_after_attempt(MAX_RETRIES),
        wait=wait_exponential(multiplier=1, min=1, max=8),
        reraise=True,
    )
    def _app_with_retry(self, package_name: str) -> dict[str, Any]:
        return self._app(package_name, lang=self.language, country=self.country)

    def _normalize_app(self, payload: dict[str, Any], source_keyword: str) -> AppRecord:
        package_name = payload.get("appId") or payload.get("packageName") or ""
        developer_id = payload.get("developerId") or payload.get("developer") or ""
        app_url = payload.get("url") or f"https://play.google.com/store/apps/details?id={package_name}"
        developer_profile_url = ""
        if developer_id:
            developer_profile_url = f"https://play.google.com/store/apps/developer?id={developer_id}"

        installs_text = str(payload.get("installs") or payload.get("realInstalls") or "")
        return AppRecord(
            package_name=package_name,
            app_name=payload.get("title") or "",
            developer_name=payload.get("developer") or "",
            developer_email=payload.get("developerEmail") or "",
            developer_website=payload.get("developerWebsite") or "",
            developer_id=str(developer_id),
            installs=parse_installs(payload.get("realInstalls") or payload.get("installs")),
            installs_text=installs_text,
            updated=parse_updated(payload.get("updated")),
            category=payload.get("genreId") or payload.get("genre") or "",
            rating=payload.get("score"),
            reviews=int(payload.get("reviews") or 0),
            source_keyword=source_keyword,
            app_url=app_url,
            developer_profile_url=developer_profile_url,
            raw=payload,
        )
