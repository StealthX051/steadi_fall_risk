#!/usr/bin/env python3
"""Sync grounding manifest rows from local PDFs.

This keeps `grounding/steadi_sources.csv` in sync with files in `grounding/pdfs/`
so enhanced runs can include a non-empty grounding manifest summary.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import re
from datetime import date
from pathlib import Path


FIELDNAMES = [
    "source_id",
    "title",
    "source_url",
    "publisher",
    "date_retrieved",
    "version_or_revision",
    "sha256",
    "notes",
]


def _sha256_file(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def _normalize_row(row: dict[str, str]) -> dict[str, str]:
    return {field: (row.get(field, "") or "").strip() for field in FIELDNAMES}


def _load_rows(manifest_path: Path) -> list[dict[str, str]]:
    if not manifest_path.exists():
        return []

    with manifest_path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        rows = [_normalize_row(row) for row in reader]
    return rows


def _next_source_id(rows: list[dict[str, str]]) -> int:
    max_id = 0
    for row in rows:
        source_id = row.get("source_id", "")
        match = re.search(r"(\d+)$", source_id)
        if not match:
            continue
        max_id = max(max_id, int(match.group(1)))
    return max_id + 1


def _safe_rel_path(path: Path) -> str:
    try:
        rel = path.resolve().relative_to(Path.cwd().resolve())
        return rel.as_posix()
    except Exception:
        return path.as_posix()


def _merge_notes(existing_notes: str, local_pdf_path: str) -> str:
    notes = existing_notes.strip()
    local_note = f"local_pdf_path={local_pdf_path}"
    if local_note in notes:
        return notes
    if not notes:
        return f"{local_note}; ingestion=auto_synced_from_grounding_pdfs"
    return f"{notes}; {local_note}"


def _write_rows(manifest_path: Path, rows: list[dict[str, str]]) -> None:
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    with manifest_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDNAMES)
        writer.writeheader()
        for row in rows:
            writer.writerow(_normalize_row(row))


def sync_grounding_manifest(
    *,
    manifest_path: Path,
    pdf_dir: Path | None,
    dry_run: bool = False,
) -> dict[str, int | str]:
    rows = _load_rows(manifest_path)
    existing_by_sha = {
        row["sha256"]: row
        for row in rows
        if row.get("sha256", "").strip()
    }
    next_id = _next_source_id(rows)
    today = date.today().isoformat()
    added = 0
    updated = 0

    if pdf_dir is None or not pdf_dir.exists():
        if not dry_run and not manifest_path.exists():
            _write_rows(manifest_path, rows)
        return {
            "manifest_path": str(manifest_path),
            "scanned": 0,
            "added": 0,
            "updated": 0,
            "total_rows": len(rows),
        }

    pdf_paths = sorted(
        path for path in pdf_dir.rglob("*") if path.is_file() and path.suffix.lower() == ".pdf"
    )

    for pdf_path in pdf_paths:
        sha = _sha256_file(pdf_path)
        local_path = _safe_rel_path(pdf_path)
        row = existing_by_sha.get(sha)

        if row is None:
            row = {
                "source_id": f"source_{next_id:03d}",
                "title": pdf_path.stem,
                "source_url": "",
                "publisher": "CDC STEADI / Local grounding upload",
                "date_retrieved": today,
                "version_or_revision": "",
                "sha256": sha,
                "notes": f"local_pdf_path={local_path}; ingestion=auto_synced_from_grounding_pdfs",
            }
            rows.append(row)
            existing_by_sha[sha] = row
            next_id += 1
            added += 1
            continue

        changed = False
        if not row.get("title", "").strip():
            row["title"] = pdf_path.stem
            changed = True
        if not row.get("date_retrieved", "").strip():
            row["date_retrieved"] = today
            changed = True
        merged_notes = _merge_notes(row.get("notes", ""), local_path)
        if merged_notes != row.get("notes", ""):
            row["notes"] = merged_notes
            changed = True
        if changed:
            updated += 1

    if not dry_run:
        _write_rows(manifest_path, rows)

    return {
        "manifest_path": str(manifest_path),
        "scanned": len(pdf_paths),
        "added": added,
        "updated": updated,
        "total_rows": len(rows),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Sync grounding/steadi_sources.csv entries from local grounding PDFs."
    )
    parser.add_argument("--manifest", default="grounding/steadi_sources.csv")
    parser.add_argument("--pdf_dir", default="grounding/pdfs")
    parser.add_argument("--dry_run", action="store_true")
    args = parser.parse_args(argv)

    summary = sync_grounding_manifest(
        manifest_path=Path(args.manifest),
        pdf_dir=Path(args.pdf_dir) if args.pdf_dir else None,
        dry_run=args.dry_run,
    )
    print(
        f"Grounding manifest sync: scanned={summary['scanned']} "
        f"added={summary['added']} updated={summary['updated']} "
        f"total_rows={summary['total_rows']} path={summary['manifest_path']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
