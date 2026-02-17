import csv
from pathlib import Path

from scripts.validate_manifest import REQUIRED_COLUMNS, validate_manifest


def _write_manifest(path: Path, rows: list[dict[str, str]], fieldnames: list[str] | None = None) -> None:
    columns = fieldnames or REQUIRED_COLUMNS
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def _base_row(local_path: str) -> dict[str, str]:
    return {
        "case_id": "case_001",
        "local_path": local_path,
        "source_platform": "example",
        "source_url": "https://example.com/image",
        "author_creator": "author",
        "license_name": "CC BY 4.0",
        "license_url": "https://creativecommons.org/licenses/by/4.0/",
        "attribution_text": "Author / Platform",
        "derivatives_allowed": "Y",
        "notes_privacy_screened": "Y",
        "date_accessed": "2026-02-16",
    }


def test_manifest_valid_case_passes(tmp_path: Path) -> None:
    image_path = tmp_path / "images" / "case_001.jpg"
    image_path.parent.mkdir(parents=True, exist_ok=True)
    image_path.write_bytes(b"fake")

    manifest_path = tmp_path / "manifest.csv"
    _write_manifest(manifest_path, [_base_row(str(image_path))])

    errors = validate_manifest(manifest_path)
    assert errors == []


def test_manifest_missing_required_column_fails(tmp_path: Path) -> None:
    manifest_path = tmp_path / "manifest.csv"
    row = _base_row("inputs/images/case_001.jpg")

    fieldnames = [c for c in REQUIRED_COLUMNS if c != "license_url"]
    row.pop("license_url")
    _write_manifest(manifest_path, [row], fieldnames=fieldnames)

    errors = validate_manifest(manifest_path)
    assert any("Missing required columns" in error for error in errors)


def test_manifest_nonexistent_local_file_fails(tmp_path: Path) -> None:
    manifest_path = tmp_path / "manifest.csv"
    _write_manifest(manifest_path, [_base_row("inputs/images/does_not_exist.jpg")])

    errors = validate_manifest(manifest_path)
    assert any("local_path does not exist" in error for error in errors)


def test_manifest_flag_values_must_be_y(tmp_path: Path) -> None:
    image_path = tmp_path / "case_001.jpg"
    image_path.write_bytes(b"fake")

    row = _base_row(str(image_path))
    row["derivatives_allowed"] = "N"

    manifest_path = tmp_path / "manifest.csv"
    _write_manifest(manifest_path, [row])

    errors = validate_manifest(manifest_path)
    assert any("`derivatives_allowed` must be `Y`" in error for error in errors)
