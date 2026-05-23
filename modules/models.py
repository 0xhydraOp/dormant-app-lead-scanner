"""Shared data models."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass(slots=True)
class AppRecord:
    """Normalized Google Play app metadata used throughout the scanner."""

    package_name: str
    app_name: str = ""
    developer_name: str = ""
    developer_email: str = ""
    developer_website: str = ""
    developer_id: str = ""
    installs: int = 0
    installs_text: str = ""
    updated: datetime | None = None
    category: str = ""
    rating: float | None = None
    reviews: int = 0
    score: int = 0
    website_status: str = "unknown"
    lead_reasons: list[str] = field(default_factory=list)
    risk_flags: list[str] = field(default_factory=list)
    source_keyword: str = ""
    app_url: str = ""
    developer_profile_url: str = ""
    raw: dict[str, Any] = field(default_factory=dict)

    @property
    def last_updated(self) -> str:
        """Return an ISO date string for CSV/database output."""
        return self.updated.date().isoformat() if self.updated else ""

    @property
    def last_updated_year(self) -> str:
        """Return the app update year if known."""
        return str(self.updated.year) if self.updated else ""

    @property
    def acquisition_priority(self) -> str:
        """Simple label for prioritizing manual review."""
        if self.score >= 85:
            return "high"
        if self.score >= 70:
            return "medium"
        return "low"
