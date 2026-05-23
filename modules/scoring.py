"""Lead scoring for dormant Google Play app acquisition candidates."""

from __future__ import annotations

from datetime import datetime, timezone

from config import DEFAULT_MAX_PREFERRED_INSTALLS, RISKY_CATEGORIES
from modules.email_validator import is_personal_email
from modules.models import AppRecord


def score_app(
    app_record: AppRecord,
    cutoff_year: int,
    min_installs: int,
    max_preferred_installs: int = DEFAULT_MAX_PREFERRED_INSTALLS,
) -> AppRecord:
    """Apply weighted scoring and annotate reasons/risk flags."""
    score = 0
    reasons: list[str] = []
    risks: list[str] = []
    cutoff = datetime(cutoff_year, 1, 1, tzinfo=timezone.utc)

    if app_record.updated and app_record.updated < cutoff:
        score += 40
        reasons.append(f"not_updated_since_{cutoff_year}")

    if app_record.installs >= min_installs:
        score += 20
        reasons.append("meets_min_installs")

    if min_installs <= app_record.installs <= max_preferred_installs:
        score += 10
        reasons.append("small_to_mid_install_range")

    if app_record.developer_email:
        score += 10
        reasons.append("public_email")
        if is_personal_email(app_record.developer_email):
            score += 15
            reasons.append("personal_email")
    else:
        risks.append("missing_email")

    if app_record.website_status in {"dead", "timeout", "invalid_ssl", "missing"}:
        score += 15
        reasons.append(f"website_{app_record.website_status}")

    if app_record.category.upper() in RISKY_CATEGORIES:
        risks.append(f"sensitive_category_{app_record.category}")

    if not app_record.developer_website:
        risks.append("missing_website")

    app_record.score = score
    app_record.lead_reasons = reasons
    app_record.risk_flags = risks
    return app_record
