#!/usr/bin/env python3
"""Download Wikimedia Commons files and append publication-ready metadata to manifest.

Usage:
  python scripts/download_commons_with_manifest.py inputs/commons_urls.txt
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import html
import json
import os
import re
import time
from datetime import date
from pathlib import Path
from urllib.parse import unquote, urlparse

import requests

API_ENDPOINT = "https://commons.wikimedia.org/w/api.php"
DEFAULT_WIKIMEDIA_USER_AGENT = (
    "STEADI Team (TJUH Research): steadi-team-contact@example.org"
)

REQUIRED_MANIFEST_COLUMNS = [
    "case_id",
    "local_path",
    "source_platform",
    "source_url",
    "author_creator",
    "license_name",
    "license_url",
    "attribution_text",
    "derivatives_allowed",
    "notes_privacy_screened",
    "date_accessed",
]

COMMONS_EXTRA_COLUMNS = [
    "file_page_url",
    "commons_title",
    "direct_file_url",
    "title_object_name",
    "author_creator_raw",
    "credit_line_raw",
    "attribution_tasl_suggested",
    "sha256",
    "metadata_json_path",
    "changes_made_note",
    "notes",
]

DESIRED_MANIFEST_COLUMNS = REQUIRED_MANIFEST_COLUMNS + [
    column for column in COMMONS_EXTRA_COLUMNS if column not in REQUIRED_MANIFEST_COLUMNS
]

TAG_RE = re.compile(r"<[^>]+>")
CASE_RE = re.compile(r"^case_(\d+)$", re.IGNORECASE)


def sha256_file(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def sanitize_filename(value: str) -> str:
    cleaned = re.sub(r"[^\w\-.]+", "_", value.strip())
    return cleaned[:180] or "file"


def strip_html(raw: str) -> str:
    return html.unescape(TAG_RE.sub("", raw or "")).strip()


def file_title_from_commons_url(url: str) -> str:
    parsed = urlparse(url)
    path = parsed.path
    if "/wiki/" not in path:
        raise ValueError(f"Not a Wikimedia /wiki/ file URL: {url}")

    title = unquote(path.split("/wiki/", 1)[1])
    if not title.startswith("File:"):
        raise ValueError(f"URL does not look like a Commons File page: {url}")

    return title


def build_session(user_agent: str) -> requests.Session:
    session = requests.Session()
    session.headers.update({"User-Agent": user_agent})
    return session


def query_imageinfo(title: str, request_get) -> dict:
    params = {
        "action": "query",
        "titles": title,
        "prop": "imageinfo",
        "iiprop": "url|extmetadata",
        "redirects": 1,
        "format": "json",
    }
    response = request_get(API_ENDPOINT, params=params, timeout=60)
    if response.status_code == 403:
        raise RuntimeError(
            "Wikimedia API returned 403. Set a descriptive User-Agent with contact "
            "using --user_agent or env var WIKIMEDIA_USER_AGENT."
        )
    response.raise_for_status()
    return response.json()


def get_first_imageinfo(api_json: dict) -> dict:
    pages = api_json.get("query", {}).get("pages", {})
    if not pages:
        raise ValueError("No pages found in API response.")

    page = next(iter(pages.values()))
    imageinfo = page.get("imageinfo") or []
    if not imageinfo:
        raise ValueError("No imageinfo returned. File may not exist.")

    return imageinfo[0]


def get_meta(extmetadata: dict, key: str) -> str:
    value = extmetadata.get(key, {})
    return (value.get("value") or "").strip()


def read_urls(urls_path: Path) -> list[str]:
    urls: list[str] = []
    for line in urls_path.read_text(encoding="utf-8").splitlines():
        candidate = line.strip()
        if not candidate or candidate.startswith("#"):
            continue
        urls.append(candidate)
    return urls


def load_manifest_rows(manifest_path: Path) -> tuple[list[str], list[dict[str, str]]]:
    if not manifest_path.exists() or manifest_path.stat().st_size == 0:
        return [], []

    with manifest_path.open("r", newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            return [], []
        rows = [{k: (v or "") for k, v in row.items()} for row in reader]
        return list(reader.fieldnames), rows


def ensure_manifest_schema(manifest_path: Path) -> tuple[list[str], list[dict[str, str]]]:
    existing_fields, existing_rows = load_manifest_rows(manifest_path)

    if not existing_fields:
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        with manifest_path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=DESIRED_MANIFEST_COLUMNS)
            writer.writeheader()
        return list(DESIRED_MANIFEST_COLUMNS), []

    merged = list(existing_fields)
    for column in DESIRED_MANIFEST_COLUMNS:
        if column not in merged:
            merged.append(column)

    if merged != existing_fields:
        with manifest_path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=merged)
            writer.writeheader()
            for row in existing_rows:
                writer.writerow({col: row.get(col, "") for col in merged})

    return merged, existing_rows


def next_case_index(existing_rows: list[dict[str, str]], start_index: int) -> int:
    index = max(1, start_index)
    for row in existing_rows:
        case_id = (row.get("case_id") or "").strip()
        match = CASE_RE.match(case_id)
        if match:
            index = max(index, int(match.group(1)) + 1)
    return index


def existing_source_urls(existing_rows: list[dict[str, str]]) -> set[str]:
    urls: set[str] = set()
    for row in existing_rows:
        for key in ("file_page_url", "source_url"):
            value = (row.get(key) or "").strip()
            if value:
                urls.add(value)
    return urls


def _to_absolute(base_dir: Path, path_value: str) -> Path | None:
    candidate = (path_value or "").strip()
    if not candidate:
        return None
    path = Path(candidate)
    if path.is_absolute():
        return path
    return (base_dir / path).resolve()


def build_existing_download_index(
    existing_rows: list[dict[str, str]],
    base_dir: Path,
) -> dict[str, dict[str, object]]:
    index: dict[str, dict[str, object]] = {}
    for row in existing_rows:
        file_page_url = (
            (row.get("file_page_url") or "").strip()
            or (row.get("source_url") or "").strip()
        )
        if not file_page_url:
            continue

        local_path = _to_absolute(base_dir, row.get("local_path", ""))
        metadata_path = _to_absolute(base_dir, row.get("metadata_json_path", ""))
        local_exists = bool(local_path and local_path.exists())
        metadata_exists = bool(metadata_path and metadata_path.exists())

        index[file_page_url] = {
            "case_id": (row.get("case_id") or "").strip(),
            "local_exists": local_exists,
            "metadata_exists": metadata_exists,
        }
    return index


def append_manifest_row(
    manifest_path: Path,
    fieldnames: list[str],
    row: dict[str, str],
) -> None:
    with manifest_path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writerow(row)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Download Wikimedia Commons files and append manifest metadata"
    )
    parser.add_argument(
        "urls_path",
        nargs="?",
        default="inputs/commons_urls.txt",
        help="Path to file containing Commons file-page URLs",
    )
    parser.add_argument(
        "--manifest",
        default="inputs/manifest.csv",
        help="Manifest CSV path (default: inputs/manifest.csv)",
    )
    parser.add_argument(
        "--images_dir",
        default="inputs/images",
        help="Directory for downloaded images",
    )
    parser.add_argument(
        "--metadata_dir",
        default="inputs/commons_metadata",
        help="Directory for saved API metadata JSON files",
    )
    parser.add_argument(
        "--start_index",
        type=int,
        default=1,
        help="Case numbering start index (default: 1)",
    )
    parser.add_argument(
        "--skip_existing",
        action="store_true",
        help="Skip URLs already present in manifest source fields",
    )
    parser.add_argument(
        "--force_redownload",
        action="store_true",
        help="Ignore cache checks and redownload even when existing artifacts are complete.",
    )
    parser.add_argument(
        "--user_agent",
        default=os.getenv("WIKIMEDIA_USER_AGENT", DEFAULT_WIKIMEDIA_USER_AGENT),
        help=(
            "HTTP User-Agent for Wikimedia requests. "
            "Can also be set via WIKIMEDIA_USER_AGENT."
        ),
    )
    parser.add_argument(
        "--min_interval_seconds",
        type=float,
        default=1.0,
        help="Minimum delay between Wikimedia requests (default: 1.0).",
    )
    args = parser.parse_args()

    base_dir = Path(__file__).resolve().parents[1]
    urls_path = Path(args.urls_path)
    manifest_path = Path(args.manifest)
    images_dir = Path(args.images_dir)
    metadata_dir = Path(args.metadata_dir)

    if not urls_path.exists():
        raise SystemExit(f"URL list not found: {urls_path}")

    images_dir.mkdir(parents=True, exist_ok=True)
    metadata_dir.mkdir(parents=True, exist_ok=True)

    fieldnames, existing_rows = ensure_manifest_schema(manifest_path)
    seen_urls = existing_source_urls(existing_rows)
    existing_download_index = build_existing_download_index(existing_rows, base_dir)

    case_index = next_case_index(existing_rows, args.start_index)
    urls = read_urls(urls_path)
    date_accessed = date.today().isoformat()
    changes_made_note = "Derivative edits generated for study visualizations."
    session = build_session(args.user_agent)
    min_interval = max(0.0, float(args.min_interval_seconds))
    timing_state = {"last_request_at": 0.0}

    def throttled_get(url: str, **kwargs):
        if timing_state["last_request_at"] > 0.0 and min_interval > 0.0:
            elapsed = time.monotonic() - timing_state["last_request_at"]
            if elapsed < min_interval:
                time.sleep(min_interval - elapsed)
        response = session.get(url, **kwargs)
        timing_state["last_request_at"] = time.monotonic()
        return response

    downloaded = 0
    skipped = 0

    for file_page_url in urls:
        cached_entry = existing_download_index.get(file_page_url)
        if (
            not args.force_redownload
            and cached_entry
            and cached_entry.get("local_exists")
            and cached_entry.get("metadata_exists")
        ):
            cached_case = cached_entry.get("case_id") or "unknown_case"
            print(f"[SKIP] cache hit: {file_page_url} ({cached_case})")
            skipped += 1
            continue

        if args.skip_existing and file_page_url in seen_urls and not args.force_redownload:
            print(f"[SKIP] already in manifest: {file_page_url}")
            skipped += 1
            continue

        case_id = f"case_{case_index:03d}"
        commons_title = file_title_from_commons_url(file_page_url)

        api_json = query_imageinfo(commons_title, request_get=throttled_get)
        imageinfo = get_first_imageinfo(api_json)
        ext = imageinfo.get("extmetadata") or {}

        direct_file_url = (imageinfo.get("url") or "").strip()
        if not direct_file_url:
            raise ValueError(f"No direct file URL found for: {file_page_url}")

        title_object_name_raw = get_meta(ext, "ObjectName")
        author_raw = get_meta(ext, "Artist")
        license_name_raw = get_meta(ext, "LicenseShortName")
        license_url_raw = get_meta(ext, "LicenseUrl")
        credit_raw = get_meta(ext, "Credit")

        title_object_name = strip_html(title_object_name_raw) or commons_title.replace("File:", "")
        author_clean = strip_html(author_raw) or "Unknown author"
        license_name = strip_html(license_name_raw) or "Unknown license"
        license_url = strip_html(license_url_raw) or file_page_url
        credit_line_raw = credit_raw

        file_name = sanitize_filename(Path(urlparse(direct_file_url).path).name)
        local_name = f"{case_id}__{file_name}"
        local_path = images_dir / local_name

        response = throttled_get(direct_file_url, stream=True, timeout=120)
        if response.status_code == 403:
            raise RuntimeError(
                "Wikimedia file download returned 403. Set a descriptive User-Agent "
                "with contact using --user_agent or env var WIKIMEDIA_USER_AGENT."
            )
        response.raise_for_status()
        with local_path.open("wb") as handle:
            for chunk in response.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    handle.write(chunk)

        metadata_path = metadata_dir / f"{case_id}.json"
        metadata_path.write_text(
            json.dumps(api_json, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        sha256 = sha256_file(local_path)

        attribution_tasl = (
            f'"{title_object_name}" by {author_clean}, via Wikimedia Commons '
            f"({file_page_url}); licensed under {license_name} ({license_url}). "
            f"Changes: {changes_made_note}"
        )

        manifest_row = {
            "case_id": case_id,
            "local_path": os.path.relpath(local_path, base_dir),
            "source_platform": "Wikimedia Commons",
            "source_url": file_page_url,
            "author_creator": author_clean,
            "license_name": license_name,
            "license_url": license_url,
            "attribution_text": attribution_tasl,
            "derivatives_allowed": "Y",
            "notes_privacy_screened": "Y",
            "date_accessed": date_accessed,
            "file_page_url": file_page_url,
            "commons_title": commons_title,
            "direct_file_url": direct_file_url,
            "title_object_name": title_object_name,
            "author_creator_raw": author_raw,
            "credit_line_raw": credit_line_raw,
            "attribution_tasl_suggested": attribution_tasl,
            "sha256": sha256,
            "metadata_json_path": os.path.relpath(metadata_path, base_dir),
            "changes_made_note": changes_made_note,
            "notes": "Auto-marked privacy screened from curated Commons URL list; verify before publication.",
        }

        append_manifest_row(manifest_path, fieldnames, manifest_row)
        seen_urls.add(file_page_url)
        existing_download_index[file_page_url] = {
            "case_id": case_id,
            "local_exists": True,
            "metadata_exists": True,
        }

        print(f"[OK] {case_id}: {commons_title} -> {manifest_row['local_path']}")
        case_index += 1
        downloaded += 1

    print(
        f"Done. downloaded={downloaded}, skipped={skipped}, "
        f"manifest={manifest_path}, metadata_dir={metadata_dir}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
