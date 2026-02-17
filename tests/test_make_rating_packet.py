import csv
import json
from pathlib import Path

from scripts.make_rating_packet import build_rating_packet


def _write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _write_image(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"png-bytes")


def _build_min_outputs(root: Path) -> None:
    # Case 1: all artifacts present
    _write_text(root / "case_001" / "baseline" / "text_output_clean.txt", "baseline text")
    _write_image(root / "case_001" / "baseline" / "image_output.png")
    _write_text(root / "case_001" / "enhanced" / "text_output_clean.txt", "enhanced text")
    _write_image(root / "case_001" / "enhanced" / "image_output.png")

    # Case 2: baseline image missing
    _write_text(root / "case_002" / "baseline" / "text_output_clean.txt", "baseline text")
    _write_text(root / "case_002" / "enhanced" / "text_output_clean.txt", "enhanced text")
    _write_image(root / "case_002" / "enhanced" / "image_output.png")


def test_packet_generation_is_seed_reproducible_and_marks_missing_image_na(tmp_path: Path) -> None:
    outputs_dir = tmp_path / "outputs"
    _build_min_outputs(outputs_dir)

    packet_dir_1 = tmp_path / "packet_1"
    key_1 = packet_dir_1 / "key_hidden.json"
    sheet_1 = packet_dir_1 / "rating_sheet.csv"

    packet_dir_2 = tmp_path / "packet_2"
    key_2 = packet_dir_2 / "key_hidden.json"
    sheet_2 = packet_dir_2 / "rating_sheet.csv"

    build_rating_packet(outputs_dir, packet_dir_1, sheet_1, key_1, seed=1337)
    build_rating_packet(outputs_dir, packet_dir_2, sheet_2, key_2, seed=1337)

    key_payload_1 = json.loads(key_1.read_text(encoding="utf-8"))
    key_payload_2 = json.loads(key_2.read_text(encoding="utf-8"))

    assert key_payload_1["cases"] == key_payload_2["cases"]

    with sheet_1.open("r", encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))

    row_case_2 = next(row for row in rows if row["case_id"] == "case_002")
    mapping_case_2 = key_payload_1["cases"]["case_002"]

    missing_label = "A" if mapping_case_2["A_condition"] == "baseline" else "B"

    if missing_label == "A":
        assert row_case_2["q3_fidelity_a"] == "NA"
        assert row_case_2["q4_hazard_intro_a"] == "NA"
    else:
        assert row_case_2["q3_fidelity_b"] == "NA"
        assert row_case_2["q4_hazard_intro_b"] == "NA"
