#!/usr/bin/env python3
"""Validate inputs/manifest.csv schema, policy flags, and file existence."""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

REQUIRED_COLUMNS = [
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

REQUIRED_FLAG_VALUES = {
    "derivatives_allowed": "Y",
    "notes_privacy_screened": "Y",
}


def _resolve_local_path(manifest_path: Path, raw_local_path: str) -> Path:
    local_path = Path(raw_local_path.strip())
    if local_path.is_absolute():
        return local_path

    candidate_from_manifest = (manifest_path.parent / local_path).resolve()
    if candidate_from_manifest.exists():
        return candidate_from_manifest

    return (Path.cwd() / local_path).resolve()


def validate_manifest(manifest_path: Path) -> list[str]:
    errors: list[str] = []

    if not manifest_path.exists():
        return [f"Manifest not found: {manifest_path}"]

    with manifest_path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            return [f"Manifest has no header row: {manifest_path}"]

        missing_columns = [c for c in REQUIRED_COLUMNS if c not in reader.fieldnames]
        if missing_columns:
            errors.append(
                "Missing required columns: " + ", ".join(missing_columns)
            )

        row_count = 0
        for line_num, row in enumerate(reader, start=2):
            row_count += 1
            case_label = (row.get("case_id") or "").strip() or f"line_{line_num}"

            for column in REQUIRED_COLUMNS:
                value = (row.get(column) or "").strip()
                if not value:
                    errors.append(
                        f"{case_label} (line {line_num}): `{column}` is empty."
                    )

            local_path_value = (row.get("local_path") or "").strip()
            if local_path_value:
                resolved = _resolve_local_path(manifest_path, local_path_value)
                if not resolved.exists():
                    errors.append(
                        f"{case_label} (line {line_num}): local_path does not exist: {local_path_value}"
                    )

            for flag_column, expected in REQUIRED_FLAG_VALUES.items():
                observed = (row.get(flag_column) or "").strip().upper()
                if observed != expected:
                    errors.append(
                        f"{case_label} (line {line_num}): `{flag_column}` must be `{expected}`."
                    )

        if row_count == 0:
            errors.append("Manifest contains no data rows.")

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate inputs/manifest.csv")
    parser.add_argument(
        "--manifest",
        default="inputs/manifest.csv",
        help="Path to manifest CSV (default: inputs/manifest.csv)",
    )
    args = parser.parse_args(argv)

    manifest_path = Path(args.manifest)
    errors = validate_manifest(manifest_path)
    if errors:
        print("Manifest validation failed:")
        for error in errors:
            print(f"- {error}")
        return 1

    print(f"Manifest validation passed: {manifest_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
