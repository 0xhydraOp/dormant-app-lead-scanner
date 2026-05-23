<p align="center">
  <img src="assets/banner.svg" alt="Dormant App Lead Scanner banner" width="100%">
</p>

# Dormant App Lead Scanner

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)
![CLI](https://img.shields.io/badge/Interface-CLI-0F172A?style=for-the-badge)
![Output](https://img.shields.io/badge/Output-CSV%20%2B%20SQLite-16A34A?style=for-the-badge)
![Use](https://img.shields.io/badge/Use-Manual%20Research-F59E0B?style=for-the-badge)

A Python command-line tool for finding Google Play apps that appear dormant and may be worth manual acquisition research.

The scanner discovers apps by keyword, fetches public Google Play metadata, filters for apps that have not been updated recently, scores lead quality, checks developer websites, and exports structured CSV and SQLite results.

> This project is for legitimate app acquisition research through official app transfer workflows. It is not for buying or selling developer accounts, bypassing authentication, scraping private data, or sending spam.

## Features

- Keyword-based Google Play discovery
- Public app metadata collection
- Dormancy filtering by last update year
- Minimum-install and score-threshold filters
- Lead scoring with clear reasons and risk flags
- Optional developer website health checks
- CSV export for review workflows
- SQLite storage for fetched app metadata
- Contact enrichment helper for public developer websites
- Outreach batch helper that prevents duplicate contact attempts

## Project Structure

```text
.
├── main.py                         # CLI entrypoint
├── config.py                       # Defaults and scoring constants
├── modules/                        # Scanner, filters, scoring, exports, database
├── scripts/
│   ├── enrich_contacts.py          # Optional public contact enrichment
│   ├── outreach_campaign.py        # Prepare/mark outreach batches
│   └── run_keyword_campaign.py     # Batch keyword campaign runner
├── keyword_packs/                  # Example keyword lists
├── requirements.txt
└── README.md
```

Generated folders such as `data/`, `output/`, `cache/`, and `logs/` are intentionally ignored by Git.

## Requirements

- Python 3.10 or newer
- Windows, macOS, or Linux
- Internet access

## Installation

Clone the repository:

```bash
git clone https://github.com/YOUR_USERNAME/dormant-app-lead-scanner.git
cd dormant-app-lead-scanner
```

Create and activate a virtual environment:

```bash
python -m venv .venv
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

macOS/Linux:

```bash
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

## Quick Start

Run a small dry run first:

```bash
python main.py --keywords flashlight --limit 10 --dry-run
```

Run a real scan:

```bash
python main.py --keywords "vpn,launcher,file manager" --limit 50
```

Write output to custom paths:

```bash
python main.py ^
  --keywords "qr scanner,photo editor" ^
  --limit 50 ^
  --output data/leads.csv ^
  --db-path data/playstore.db
```

On macOS/Linux, replace `^` with `\` for multiline commands.

## CLI Options

| Option | Description | Default |
| --- | --- | --- |
| `--keywords` | Comma-separated search terms | `config.KEYWORDS` |
| `--limit` | Search results per keyword | `100` |
| `--country` | Google Play country code | `us` |
| `--language` | Google Play language code | `en` |
| `--min-installs` | Minimum install count | `10000` |
| `--cutoff-year` | Apps updated before Jan 1 of this year are treated as dormant | `2023` |
| `--score-threshold` | Minimum lead score to export | `60` |
| `--output` | CSV output path | `data/leads.csv` |
| `--db-path` | SQLite output path | `data/playstore.db` |
| `--no-cache` | Disable metadata cache | Off |
| `--skip-website-checks` | Skip developer website checks | Off |
| `--no-dedupe` | Keep multiple apps from the same developer | Off |
| `--dry-run` | Print summary without writing files | Off |
| `--verbose` | Enable debug logging | Off |

## Output Columns

The CSV export includes:

```text
developer_name, developer_email, developer_website, website_status,
app_name, package_name, app_url, developer_profile_url,
installs, installs_text, last_updated, last_updated_year,
score, acquisition_priority, category, rating, reviews,
lead_reasons, risk_flags, contact_status, notes
```

## Scoring Model

The default scoring is intentionally simple and easy to change:

| Signal | Points |
| --- | ---: |
| App updated before cutoff year | +40 |
| Meets minimum installs | +20 |
| Installs are below the max preferred range | +10 |
| Public developer email exists | +10 |
| Email uses a personal/free email domain | +15 |
| Developer website is missing, dead, timed out, or has invalid SSL | +15 |

Only leads at or above `--score-threshold` are exported.

## Contact Enrichment

After generating a lead CSV, you can enrich it with public contact details found on developer websites:

```bash
python scripts/enrich_contacts.py ^
  --input data/leads.csv ^
  --output-csv data/leads_enriched.csv ^
  --output-txt data/leads_enriched.txt
```

The enrichment script checks public webpages only and records website emails, phones, social links, privacy policy URLs, and pages checked.

## Outreach Batch Helper

The outreach helper prepares review batches and prevents duplicate contact attempts. It does not send emails by itself.

Prepare the next 20 unique unsent contacts:

```bash
python scripts/outreach_campaign.py ^
  --csv data/leads_enriched.csv ^
  --limit 20 ^
  --date 2026-05-24
```

This creates:

```text
output/outreach_batches/YYYY-MM-DD_outreach_batch.csv
output/outreach_batches/YYYY-MM-DD_outreach_preview.md
```

After messages are sent manually or by your own email workflow, mark that exact batch:

```bash
python scripts/outreach_campaign.py ^
  --csv data/leads_enriched.csv ^
  --mark-sent output/outreach_batches/YYYY-MM-DD_outreach_batch.csv
```

Rows are marked with:

```text
email_sent_successful
```

## Responsible Use

Use conservative limits and review results manually. Google Play data, app ownership, and transfer eligibility can change. Always verify a lead before contacting a developer.

Do:

- Use official Google Play app transfer workflows
- Send personalized, low-volume outreach
- Respect opt-outs and non-responses
- Keep collected contact data private

Do not:

- Publish generated CSVs, databases, outreach batches, or contact lists
- Attempt to buy, sell, or access developer accounts
- Scrape private data or bypass authentication
- Send automated bulk spam

## Troubleshooting

If imports fail:

```bash
pip install -r requirements.txt
```

If scans return few results:

- Try different keywords
- Lower `--limit`
- Change `--country`
- Wait and retry later

If website checks are slow:

```bash
python main.py --keywords "vpn,file manager" --limit 25 --skip-website-checks
```

## License

MIT License. See [LICENSE](LICENSE).
