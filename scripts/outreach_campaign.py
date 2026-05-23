"""Prepare and mark daily outreach batches for dormant developer leads."""

from __future__ import annotations

import argparse
import csv
import hashlib
import re
from datetime import datetime, timezone
from pathlib import Path


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
SENT_STATUS = "email_sent_successful"
DEFAULT_CSV = Path("output/social_scan_contact_enriched.csv")
DEFAULT_BATCH_DIR = Path("output/outreach_batches")


SUBJECT = "Question about {app_name}"
EMAIL_BODY = """Hi {developer_name},

I came across {app_name} on Google Play while researching independent Android apps, and I noticed it may not have been updated recently.

I wanted to reach out personally and ask whether you would ever consider selling or transferring the app if you are no longer actively maintaining it. I would only be interested in a proper app transfer through the official Google Play process.

If the app is still active, or if this is not something you would consider, no problem at all. I understand and will not follow up unnecessarily.

If you are open to a conversation, the price would of course be negotiable. Please let me know and I can share more context.

Best regards,
{sender_name}
"""


def normalize_email(value: str) -> str:
    return (value or "").strip().lower()


def split_emails(value: str) -> list[str]:
    emails: list[str] = []
    for part in (value or "").replace(",", ";").split(";"):
        email = normalize_email(part)
        if email and EMAIL_RE.match(email) and email not in emails:
            emails.append(email)
    return emails


def row_emails(row: dict[str, str]) -> list[str]:
    emails: list[str] = []
    for column in ("developer_email", "play_store_email", "all_emails", "website_emails"):
        for email in split_emails(row.get(column, "")):
            if email not in emails:
                emails.append(email)
    return emails


def row_is_sent(row: dict[str, str]) -> bool:
    status = (row.get("contact_status") or "").strip().lower()
    return status in {SENT_STATUS, "sent", "email_sent", "contacted"}


def first_email(row: dict[str, str]) -> str:
    return row_emails(row)[0] if row_emails(row) else ""


def batch_id_for(date: str, email: str, package_name: str) -> str:
    digest = hashlib.sha1(f"{date}:{email}:{package_name}".encode("utf-8")).hexdigest()
    return digest[:12]


def select_rows(rows: list[dict[str, str]], limit: int) -> list[dict[str, str]]:
    sent_emails = {email for row in rows if row_is_sent(row) for email in row_emails(row)}
    used_emails = set(sent_emails)
    selected: list[dict[str, str]] = []

    def score_key(row: dict[str, str]) -> tuple[int, int, int]:
        try:
            score = int(float(row.get("score") or 0))
        except ValueError:
            score = 0
        try:
            installs = int(float(row.get("installs") or 0))
        except ValueError:
            installs = 0
        try:
            year = int(float(row.get("last_updated_year") or 9999))
        except ValueError:
            year = 9999
        return (-score, -installs, year)

    for row in sorted(rows, key=score_key):
        if len(selected) >= limit:
            break
        emails = row_emails(row)
        if not emails or row_is_sent(row):
            continue
        email = emails[0]
        if email in used_emails:
            continue
        used_emails.add(email)
        prepared = dict(row)
        prepared["outreach_email"] = email
        selected.append(prepared)
    return selected


def read_rows(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        return list(reader.fieldnames or []), list(reader)


def write_rows(path: Path, fieldnames: list[str], rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def write_batch(batch_path: Path, rows: list[dict[str, str]], sender_name: str, batch_date: str) -> None:
    fieldnames = [
        "batch_id",
        "outreach_email",
        "developer_name",
        "app_name",
        "package_name",
        "app_url",
        "last_updated",
        "score",
        "subject",
        "body",
    ]
    with batch_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            email = row["outreach_email"]
            app_name = row.get("app_name") or "your app"
            developer_name = row.get("developer_name") or "there"
            writer.writerow(
                {
                    "batch_id": batch_id_for(batch_date, email, row.get("package_name", "")),
                    "outreach_email": email,
                    "developer_name": developer_name,
                    "app_name": app_name,
                    "package_name": row.get("package_name", ""),
                    "app_url": row.get("app_url", ""),
                    "last_updated": row.get("last_updated", ""),
                    "score": row.get("score", ""),
                    "subject": SUBJECT.format(app_name=app_name),
                    "body": EMAIL_BODY.format(
                        developer_name=developer_name,
                        app_name=app_name,
                        sender_name=sender_name,
                    ),
                }
            )


def write_preview(preview_path: Path, rows: list[dict[str, str]], sender_name: str) -> None:
    lines = [
        "# Daily Outreach Preview",
        "",
        f"Total selected: {len(rows)}",
        "",
    ]
    for index, row in enumerate(rows, start=1):
        app_name = row.get("app_name") or "your app"
        developer_name = row.get("developer_name") or "there"
        lines.extend(
            [
                f"## {index}. {developer_name} <{row['outreach_email']}>",
                "",
                f"Subject: {SUBJECT.format(app_name=app_name)}",
                "",
                EMAIL_BODY.format(
                    developer_name=developer_name,
                    app_name=app_name,
                    sender_name=sender_name,
                ).strip(),
                "",
            ]
        )
    preview_path.write_text("\n".join(lines), encoding="utf-8")


def load_batch_emails(batch_path: Path) -> set[str]:
    with batch_path.open(newline="", encoding="utf-8-sig") as handle:
        return {normalize_email(row["outreach_email"]) for row in csv.DictReader(handle) if row.get("outreach_email")}


def mark_sent(csv_path: Path, batch_path: Path) -> int:
    fieldnames, rows = read_rows(csv_path)
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    batch_emails = load_batch_emails(batch_path)
    changed = 0

    for extra in ("outreach_sent_at", "outreach_batch_file"):
        if extra not in fieldnames:
            fieldnames.append(extra)

    for row in rows:
        if batch_emails.intersection(row_emails(row)):
            row["contact_status"] = SENT_STATUS
            row["outreach_sent_at"] = now
            row["outreach_batch_file"] = str(batch_path)
            notes = (row.get("notes") or "").strip()
            marker = f"outreach sent {now}"
            row["notes"] = f"{notes}; {marker}" if notes else marker
            changed += 1

    write_rows(csv_path, fieldnames, rows)
    return changed


def main() -> int:
    parser = argparse.ArgumentParser(description="Prepare or mark daily email outreach batches.")
    parser.add_argument("--csv", type=Path, default=DEFAULT_CSV)
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--batch-dir", type=Path, default=DEFAULT_BATCH_DIR)
    parser.add_argument("--sender-name", default="Rohan")
    parser.add_argument("--date", default=datetime.now().strftime("%Y-%m-%d"))
    parser.add_argument("--mark-sent", type=Path, help="Mark all emails in this batch CSV as sent.")
    args = parser.parse_args()

    if args.mark_sent:
        changed = mark_sent(args.csv, args.mark_sent)
        print(f"Marked {changed} CSV row(s) as {SENT_STATUS}.")
        return 0

    fieldnames, rows = read_rows(args.csv)
    if "contact_status" not in fieldnames:
        raise SystemExit("CSV must include a contact_status column.")

    selected = select_rows(rows, args.limit)
    args.batch_dir.mkdir(parents=True, exist_ok=True)
    batch_path = args.batch_dir / f"{args.date}_outreach_batch.csv"
    preview_path = args.batch_dir / f"{args.date}_outreach_preview.md"

    write_batch(batch_path, selected, args.sender_name, args.date)
    write_preview(preview_path, selected, args.sender_name)

    print(f"Selected {len(selected)} unique unsent email(s).")
    print(f"Batch CSV: {batch_path}")
    print(f"Preview: {preview_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
