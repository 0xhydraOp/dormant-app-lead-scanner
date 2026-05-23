"""CSV export for lead candidates."""

from __future__ import annotations

import csv
from pathlib import Path

from modules.models import AppRecord


CSV_COLUMNS = [
    "developer_name",
    "developer_email",
    "developer_website",
    "website_status",
    "app_name",
    "package_name",
    "app_url",
    "developer_profile_url",
    "installs",
    "installs_text",
    "last_updated",
    "last_updated_year",
    "score",
    "acquisition_priority",
    "category",
    "rating",
    "reviews",
    "lead_reasons",
    "risk_flags",
    "contact_status",
    "notes",
]


def export_leads(records: list[AppRecord], output_path: Path) -> None:
    """Write lead records to CSV."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    for record in records:
        rows.append(
            {
                "developer_name": record.developer_name,
                "developer_email": record.developer_email,
                "developer_website": record.developer_website,
                "website_status": record.website_status,
                "app_name": record.app_name,
                "package_name": record.package_name,
                "app_url": record.app_url,
                "developer_profile_url": record.developer_profile_url,
                "installs": record.installs,
                "installs_text": record.installs_text,
                "last_updated": record.last_updated,
                "last_updated_year": record.last_updated_year,
                "score": record.score,
                "acquisition_priority": record.acquisition_priority,
                "category": record.category,
                "rating": record.rating,
                "reviews": record.reviews,
                "lead_reasons": ";".join(record.lead_reasons),
                "risk_flags": ";".join(record.risk_flags),
                "contact_status": "not_contacted",
                "notes": "",
            }
        )

    with output_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
