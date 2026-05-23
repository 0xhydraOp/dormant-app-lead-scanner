"""Run a broad keyword campaign in safe batches."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


def load_keywords(path: Path) -> list[str]:
    keywords: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        clean = line.strip()
        if clean and not clean.startswith("#"):
            keywords.append(clean)
    return keywords


def chunks(items: list[str], size: int) -> list[list[str]]:
    return [items[index : index + size] for index in range(0, len(items), size)]


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Google Play keyword batches.")
    parser.add_argument("--keywords-file", type=Path, default=Path("keyword_packs/all_sections_keywords.txt"))
    parser.add_argument("--output-dir", type=Path, default=Path("output/campaign_all_sections"))
    parser.add_argument("--country", default="us")
    parser.add_argument("--limit", type=int, default=35)
    parser.add_argument("--batch-size", type=int, default=20)
    parser.add_argument("--min-installs", type=int, default=1000)
    parser.add_argument("--score-threshold", type=int, default=60)
    parser.add_argument("--start-batch", type=int, default=1)
    parser.add_argument("--max-batches", type=int, default=0, help="0 means all remaining batches.")
    args = parser.parse_args()

    keywords = load_keywords(args.keywords_file)
    batches = chunks(keywords, args.batch_size)
    args.output_dir.mkdir(parents=True, exist_ok=True)

    selected = [
        (index, batch)
        for index, batch in enumerate(batches, start=1)
        if index >= args.start_batch
    ]
    if args.max_batches:
        selected = selected[: args.max_batches]

    for index, batch in selected:
        output_csv = args.output_dir / f"leads_{args.country}_batch_{index:03d}.csv"
        output_db = args.output_dir / f"playstore_{args.country}_batch_{index:03d}.db"
        if output_csv.exists():
            print(f"Skipping existing batch {index}: {output_csv}")
            continue

        command = [
            sys.executable,
            "main.py",
            "--keywords",
            ",".join(batch),
            "--limit",
            str(args.limit),
            "--country",
            args.country,
            "--min-installs",
            str(args.min_installs),
            "--score-threshold",
            str(args.score_threshold),
            "--skip-website-checks",
            "--no-dedupe",
            "--output",
            str(output_csv),
            "--db-path",
            str(output_db),
        ]
        print(f"Running batch {index}/{len(batches)} for country={args.country}: {', '.join(batch)}")
        result = subprocess.run(command, check=False)
        if result.returncode != 0:
            print(f"Batch {index} failed with exit code {result.returncode}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
