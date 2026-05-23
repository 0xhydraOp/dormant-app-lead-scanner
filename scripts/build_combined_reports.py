"""Build deduped dormant developer reports from all lead CSVs."""

from __future__ import annotations

import argparse
import csv
import glob
from datetime import datetime
from pathlib import Path


def collect_rows(patterns: list[str]) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for pattern in patterns:
        for file_name in glob.glob(pattern, recursive=True):
            path = Path(file_name)
            if "combined" in path.name or "contact_enriched" in path.name:
                continue
            with path.open(newline="", encoding="utf-8-sig") as handle:
                for row in csv.DictReader(handle):
                    row["_source_file"] = str(path)
                    rows.append(row)
    return rows


def dedupe_developers(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    seen: dict[tuple[str, str], dict[str, str]] = {}
    for row in rows:
        key = (
            (row.get("developer_email") or "").lower().strip(),
            (row.get("developer_name") or "").lower().strip(),
        )
        if not key[0] and not key[1]:
            continue
        current = seen.get(key)
        if current is None:
            seen[key] = row
            continue
        candidate_rank = (int(row.get("score") or 0), int(row.get("installs") or 0))
        current_rank = (int(current.get("score") or 0), int(current.get("installs") or 0))
        if candidate_rank > current_rank:
            seen[key] = row
    return sorted(
        seen.values(),
        key=lambda row: (int(row.get("score") or 0), int(row.get("installs") or 0)),
        reverse=True,
    )


def write_csv(rows: list[dict[str, str]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames: list[str] = []
    for row in rows:
        for key in row:
            if key == "_source_file":
                continue
            if key not in fieldnames:
                fieldnames.append(key)
    fieldnames.append("source_file")

    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            clean = {key: value for key, value in row.items() if key != "_source_file"}
            clean["source_file"] = row.get("_source_file", "")
            writer.writerow(clean)


def write_txt(rows: list[dict[str, str]], source_count: int, path: Path) -> None:
    lines = [
        "All-Sections Dormant Google Play Developer Lead Report",
        f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"Total unique dormant developers: {len(rows)}",
        f"Total exported app rows scanned from lead CSVs: {source_count}",
        "",
        "Rules used:",
        "- Last app update before 2023",
        "- Public developer email present",
        "- Deduped to one strongest app per developer email/name",
        "- Website checks may be skipped in scan phase; use contact enrichment for live website checks",
        "",
    ]
    for index, row in enumerate(rows, start=1):
        lines.extend(
            [
                f"Lead #{index}",
                f"Developer: {row.get('developer_name', '')}",
                f"Email: {row.get('developer_email', '')}",
                f"Website: {row.get('developer_website', '')}",
                f"App: {row.get('app_name', '')}",
                f"Package: {row.get('package_name', '')}",
                f"Installs: {row.get('installs', '')} ({row.get('installs_text', '')})",
                f"Last updated: {row.get('last_updated', '')}",
                f"Score: {row.get('score', '')}",
                f"Priority: {row.get('acquisition_priority', '')}",
                f"Category: {row.get('category', '')}",
                f"Rating: {row.get('rating', '')}",
                f"Reviews: {row.get('reviews', '')}",
                f"Lead reasons: {row.get('lead_reasons', '')}",
                f"Risk flags: {row.get('risk_flags', '')}",
                f"App URL: {row.get('app_url', '')}",
                f"Developer URL: {row.get('developer_profile_url', '')}",
                f"Source file: {row.get('_source_file', '')}",
                "",
            ]
        )
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Combine and dedupe lead CSVs.")
    parser.add_argument(
        "--patterns",
        nargs="+",
        default=["output/leads*.csv", "output/campaign_all_sections/**/*.csv"],
    )
    parser.add_argument("--output-csv", type=Path, default=Path("output/all_sections_dormant_developers.csv"))
    parser.add_argument("--output-txt", type=Path, default=Path("output/all_sections_dormant_developers.txt"))
    args = parser.parse_args()

    rows = collect_rows(args.patterns)
    unique = dedupe_developers(rows)
    write_csv(unique, args.output_csv)
    write_txt(unique, len(rows), args.output_txt)
    print(f"source_rows {len(rows)}")
    print(f"unique_developers {len(unique)}")
    print(f"csv {args.output_csv}")
    print(f"txt {args.output_txt}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
