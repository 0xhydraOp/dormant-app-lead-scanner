"""CLI entrypoint for dormant Google Play app acquisition lead scanning."""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from config import (
    DEFAULT_COUNTRY,
    DEFAULT_CUTOFF_YEAR,
    DEFAULT_DB_PATH,
    DEFAULT_LIMIT,
    DEFAULT_MIN_INSTALLS,
    DEFAULT_OUTPUT,
    DEFAULT_SCORE_THRESHOLD,
    KEYWORDS,
)
from modules.database import init_db, upsert_records
from modules.exporter import export_leads
from modules.filters import dedupe_by_developer, is_dormant_candidate
from modules.scoring import score_app
from modules.scraper import PlayStoreScanner
from modules.utils import ensure_directories, setup_logging
from modules.website_checker import check_website

LOGGER = logging.getLogger(__name__)


def parse_args() -> argparse.Namespace:
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(
        description="Find dormant Google Play apps for manual acquisition research."
    )
    parser.add_argument("--keywords", help="Comma-separated keywords. Defaults to config.KEYWORDS.")
    parser.add_argument("--limit", type=int, default=DEFAULT_LIMIT, help="Search results per keyword.")
    parser.add_argument("--country", default=DEFAULT_COUNTRY, help="Google Play country code.")
    parser.add_argument("--language", default="en", help="Google Play language code.")
    parser.add_argument("--min-installs", type=int, default=DEFAULT_MIN_INSTALLS)
    parser.add_argument("--cutoff-year", type=int, default=DEFAULT_CUTOFF_YEAR)
    parser.add_argument("--score-threshold", type=int, default=DEFAULT_SCORE_THRESHOLD)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--db-path", type=Path, default=DEFAULT_DB_PATH)
    parser.add_argument("--no-cache", action="store_true", help="Disable app metadata cache.")
    parser.add_argument("--skip-website-checks", action="store_true", help="Do not check developer websites.")
    parser.add_argument("--no-dedupe", action="store_true", help="Keep multiple apps per developer.")
    parser.add_argument("--dry-run", action="store_true", help="Scan and print summary without writing outputs.")
    parser.add_argument("--verbose", action="store_true", help="Enable debug logging.")
    return parser.parse_args()


def split_keywords(raw_keywords: str | None) -> list[str]:
    """Return normalized keywords from CLI/config."""
    if not raw_keywords:
        return KEYWORDS
    return [keyword.strip() for keyword in raw_keywords.split(",") if keyword.strip()]


def main() -> int:
    """Run a keyword-based dormant app scan."""
    args = parse_args()
    ensure_directories()
    setup_logging(args.verbose)

    keywords = split_keywords(args.keywords)
    LOGGER.info("Starting scan: keywords=%s limit=%s country=%s", keywords, args.limit, args.country)

    scanner = PlayStoreScanner(
        country=args.country,
        language=args.language,
        use_cache=not args.no_cache,
    )
    app_sources = scanner.discover_app_ids(keywords, args.limit)
    LOGGER.info("Discovered %s unique apps", len(app_sources))

    app_records = scanner.fetch_apps(app_sources)
    LOGGER.info("Fetched %s app metadata records", len(app_records))

    candidates = [
        record
        for record in app_records
        if is_dormant_candidate(record, args.cutoff_year, args.min_installs)
    ]
    LOGGER.info("%s apps met required dormancy filters", len(candidates))

    for record in candidates:
        if args.skip_website_checks:
            record.website_status = "skipped"
        else:
            record.website_status = check_website(record.developer_website)
        score_app(record, args.cutoff_year, args.min_installs)

    leads = [record for record in candidates if record.score >= args.score_threshold]
    leads.sort(key=lambda record: record.score, reverse=True)
    if not args.no_dedupe:
        leads = dedupe_by_developer(leads)

    LOGGER.info("%s leads met score threshold", len(leads))

    if args.dry_run:
        print(f"Discovered apps: {len(app_sources)}")
        print(f"Fetched records: {len(app_records)}")
        print(f"Dormant candidates: {len(candidates)}")
        print(f"Exportable leads: {len(leads)}")
        for record in leads[:10]:
            print(
                f"{record.score:>3} | {record.developer_email or 'no email'} | "
                f"{record.app_name} | {record.package_name}"
            )
        return 0

    export_leads(leads, args.output)
    with init_db(args.db_path) as conn:
        upsert_records(conn, app_records)

    print(f"Exported {len(leads)} leads to {args.output}")
    print(f"Stored {len(app_records)} app records in {args.db_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
