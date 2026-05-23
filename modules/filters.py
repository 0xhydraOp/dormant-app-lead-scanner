"""Filtering helpers for acquisition lead candidates."""

from __future__ import annotations

from datetime import datetime, timezone

from modules.models import AppRecord


def is_dormant_candidate(app_record: AppRecord, cutoff_year: int, min_installs: int) -> bool:
    """Return whether an app meets the required dormant-app conditions."""
    cutoff = datetime(cutoff_year, 1, 1, tzinfo=timezone.utc)
    return bool(app_record.updated and app_record.updated < cutoff and app_record.installs >= min_installs)


def dedupe_by_developer(records: list[AppRecord]) -> list[AppRecord]:
    """Keep the strongest app per developer email/name pair."""
    grouped: dict[tuple[str, str], AppRecord] = {}
    for record in sorted(records, key=lambda item: item.score, reverse=True):
        key = (
            (record.developer_email or "").strip().lower(),
            (record.developer_name or "").strip().lower(),
        )
        if key not in grouped:
            grouped[key] = record
    return list(grouped.values())
