"""Enrich dormant developer leads with public contact details from websites."""

from __future__ import annotations

import argparse
import csv
import json
import re
import time
from html import unescape
from pathlib import Path
from typing import Iterable
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup


EMAIL_RE = re.compile(r"(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+(?![\w.+-])", re.I)
SOCIAL_DOMAINS = (
    "linkedin.com",
    "twitter.com",
    "x.com",
    "facebook.com",
    "instagram.com",
    "youtube.com",
    "github.com",
    "gitlab.com",
    "medium.com",
    "t.me",
    "telegram.me",
    "discord.gg",
)
CONTACT_HINTS = ("contact", "support", "about", "privacy", "legal", "terms", "help")


def normalize_url(url: str) -> str:
    clean = (url or "").strip()
    if not clean:
        return ""
    if clean.startswith(("http://", "https://")):
        return clean
    return f"https://{clean}"


def split_values(value: str) -> list[str]:
    return [item.strip() for item in (value or "").split(";") if item.strip()]


def add_unique(items: list[str], values: Iterable[str]) -> None:
    seen = {item.lower() for item in items}
    for value in values:
        clean = unescape(value or "").strip().strip(".,;:()[]{}<>\"'")
        if clean and clean.lower() not in seen:
            items.append(clean)
            seen.add(clean.lower())


def same_domain(left: str, right: str) -> bool:
    left_host = urlparse(left).netloc.lower().removeprefix("www.")
    right_host = urlparse(right).netloc.lower().removeprefix("www.")
    return bool(left_host and right_host and left_host == right_host)


def should_visit_link(href: str) -> bool:
    lowered = href.lower()
    return any(hint in lowered for hint in CONTACT_HINTS)


def fetch(session: requests.Session, url: str, timeout: int) -> tuple[str, str]:
    try:
        response = session.get(url, timeout=timeout, allow_redirects=True)
        content_type = response.headers.get("content-type", "")
        if response.status_code >= 400:
            return f"http_{response.status_code}", ""
        if "text/html" not in content_type and "application/xhtml" not in content_type:
            return "non_html", ""
        return "alive", response.text
    except requests.exceptions.SSLError:
        return "invalid_ssl", ""
    except requests.exceptions.Timeout:
        return "timeout", ""
    except requests.exceptions.RequestException:
        return "dead", ""


def extract_from_html(base_url: str, html: str) -> dict[str, list[str]]:
    soup = BeautifulSoup(html, "html.parser")
    text = soup.get_text(" ", strip=True)

    emails: list[str] = []
    phones: list[str] = []
    social_links: list[str] = []
    candidate_pages: list[str] = []

    add_unique(emails, EMAIL_RE.findall(text))
    for anchor in soup.find_all("a", href=True):
        href = anchor["href"].strip()
        lowered = href.lower()
        if lowered.startswith("mailto:"):
            add_unique(emails, EMAIL_RE.findall(href.replace("mailto:", "")))
        elif lowered.startswith("tel:"):
            add_unique(phones, [href.replace("tel:", "").strip()])

        absolute = urljoin(base_url, href)
        host = urlparse(absolute).netloc.lower()
        if any(domain in host for domain in SOCIAL_DOMAINS):
            add_unique(social_links, [absolute.split("#", 1)[0]])
        elif same_domain(base_url, absolute) and should_visit_link(absolute):
            add_unique(candidate_pages, [absolute.split("#", 1)[0]])

    return {
        "emails": emails,
        "phones": phones,
        "social_links": social_links,
        "candidate_pages": candidate_pages,
    }


def enrich_website(url: str, max_pages: int, timeout: int, delay: float) -> dict[str, str]:
    start_url = normalize_url(url)
    if not start_url:
        return {
            "website_status_live": "missing",
            "website_pages_checked": "",
            "website_emails": "",
            "website_phones": "",
            "social_links": "",
        }

    session = requests.Session()
    session.headers.update(
        {
            "User-Agent": "DormantAppLeadResearch/1.0 (+manual-acquisition-research)",
            "Accept": "text/html,application/xhtml+xml",
        }
    )

    to_visit = [start_url]
    visited: list[str] = []
    emails: list[str] = []
    phones: list[str] = []
    social_links: list[str] = []
    status = "unknown"

    while to_visit and len(visited) < max_pages:
        current = to_visit.pop(0)
        if current in visited:
            continue
        page_status, html = fetch(session, current, timeout)
        status = page_status if status in {"unknown", "dead", "timeout", "invalid_ssl"} else status
        visited.append(current)
        if html:
            status = "alive"
            extracted = extract_from_html(current, html)
            add_unique(emails, extracted["emails"])
            add_unique(phones, extracted["phones"])
            add_unique(social_links, extracted["social_links"])
            for candidate in extracted["candidate_pages"]:
                if candidate not in visited and candidate not in to_visit and len(to_visit) < max_pages:
                    to_visit.append(candidate)
        time.sleep(delay)

    return {
        "website_status_live": status,
        "website_pages_checked": ";".join(visited),
        "website_emails": ";".join(emails),
        "website_phones": ";".join(phones),
        "social_links": ";".join(social_links),
    }


def load_cache(path: Path) -> dict[str, dict[str, object]]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(description="Enrich lead CSV with public website contact details.")
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output-csv", type=Path, required=True)
    parser.add_argument("--output-txt", type=Path, required=True)
    parser.add_argument("--cache", type=Path, default=Path("cache/app_metadata.json"))
    parser.add_argument("--max-pages", type=int, default=5)
    parser.add_argument("--timeout", type=int, default=8)
    parser.add_argument("--delay", type=float, default=0.4)
    args = parser.parse_args()

    cache = load_cache(args.cache)
    with args.input.open(newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))

    enriched_rows: list[dict[str, str]] = []
    for index, row in enumerate(rows, start=1):
        package_name = row.get("package_name", "")
        cached = cache.get(package_name, {})
        print(f"[{index}/{len(rows)}] {row.get('developer_name', '')} - {row.get('developer_website', '')}")

        play_email = row.get("developer_email", "")
        cache_email = str(cached.get("developerEmail") or "")
        all_emails = []
        add_unique(all_emails, [play_email, cache_email])

        website_result = enrich_website(
            row.get("developer_website", ""),
            max_pages=args.max_pages,
            timeout=args.timeout,
            delay=args.delay,
        )
        add_unique(all_emails, split_values(website_result["website_emails"]))

        enriched = dict(row)
        enriched["play_store_email"] = play_email
        enriched["all_emails"] = ";".join(all_emails)
        enriched["privacy_policy_url"] = str(cached.get("privacyPolicy") or "")
        enriched["developer_address"] = str(cached.get("developerAddress") or "")
        enriched.update(website_result)
        enriched_rows.append(enriched)

    args.output_csv.parent.mkdir(parents=True, exist_ok=True)
    fieldnames: list[str] = []
    for row in enriched_rows:
        for key in row:
            if key not in fieldnames:
                fieldnames.append(key)

    with args.output_csv.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(enriched_rows)

    lines = [
        "Dormant Developer Contact-Enriched Report",
        f"Total developers: {len(enriched_rows)}",
        "Only public Play Store and developer-website contact details are included.",
        "",
    ]
    for index, row in enumerate(enriched_rows, start=1):
        lines.extend(
            [
                f"Lead #{index}",
                f"Developer: {row.get('developer_name', '')}",
                f"All emails: {row.get('all_emails', '')}",
                f"Play Store email: {row.get('play_store_email', '')}",
                f"Website emails: {row.get('website_emails', '')}",
                f"Phones found: {row.get('website_phones', '')}",
                f"Developer website: {row.get('developer_website', '')}",
                f"Live website status: {row.get('website_status_live', '')}",
                f"Pages checked: {row.get('website_pages_checked', '')}",
                f"Social/profile links: {row.get('social_links', '')}",
                f"Privacy policy: {row.get('privacy_policy_url', '')}",
                f"Developer address: {row.get('developer_address', '')}",
                f"App: {row.get('app_name', '')}",
                f"Package: {row.get('package_name', '')}",
                f"Installs: {row.get('installs', '')} ({row.get('installs_text', '')})",
                f"Last updated: {row.get('last_updated', '')}",
                f"App URL: {row.get('app_url', '')}",
                f"Developer URL: {row.get('developer_profile_url', '')}",
                "",
            ]
        )
    args.output_txt.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {args.output_csv}")
    print(f"Wrote {args.output_txt}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
