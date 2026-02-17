#!/usr/bin/env python3
"""Create blinded A/B rating packet and hidden decode key from outputs."""

from __future__ import annotations

import argparse
import csv
import json
import random
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path

CONDITIONS = ("baseline", "enhanced")

RATING_SHEET_COLUMNS = [
    "rater_id",
    "case_id",
    "output_a_id",
    "output_b_id",
    "a_text_available",
    "b_text_available",
    "a_image_available",
    "b_image_available",
    "q1_overall_usefulness",
    "q2_unsafe_a",
    "q2_unsafe_b",
    "q3_fidelity_a",
    "q3_fidelity_b",
    "q4_hazard_intro_a",
    "q4_hazard_intro_b",
    "q5_actionability_a",
    "q5_actionability_b",
    "comments",
]


def _iso_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _discover_case_ids(outputs_dir: Path) -> list[str]:
    case_ids: list[str] = []
    if not outputs_dir.exists():
        return case_ids

    for case_dir in sorted(outputs_dir.iterdir()):
        if not case_dir.is_dir():
            continue
        if all((case_dir / condition).is_dir() for condition in CONDITIONS):
            case_ids.append(case_dir.name)
    return case_ids


def _copy_text_or_placeholder(src: Path, dst: Path) -> bool:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if src.exists():
        shutil.copyfile(src, dst)
        return True

    dst.write_text("(not provided)\n", encoding="utf-8")
    return False


def _copy_image_if_present(src: Path, dst: Path) -> bool:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if src.exists():
        shutil.copyfile(src, dst)
        return True
    return False


def _sanitize_rater_id(value: str) -> str:
    normalized = re.sub(r"[^A-Za-z0-9._-]+", "_", value.strip())
    normalized = normalized.strip("._-")
    return normalized[:80]


def _write_rating_rows(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=RATING_SHEET_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def _write_machine_readable_instructions(path: Path) -> None:
    content = (
        "# Rating Sheet Entry Rules (Machine Readable)\n\n"
        "Use uppercase values exactly as listed.\n\n"
        "## Required coding per case row\n"
        "- `rater_id`: short stable ID (example: `dpt_01`). Keep the same ID on every row you complete.\n"
        "- `q1_overall_usefulness`: one of `A`, `B`, `TIE`, or `NA`.\n"
        "- `q2_unsafe_a`, `q2_unsafe_b`: one of `Y`, `N`, or `NA`.\n"
        "- `q3_fidelity_a`, `q3_fidelity_b`: one of `Y`, `N`, or `NA`.\n"
        "- `q4_hazard_intro_a`, `q4_hazard_intro_b`: one of `Y`, `N`, or `NA`.\n"
        "- `q5_actionability_a`, `q5_actionability_b`: integer `1` to `5`, or `NA` if not used.\n"
        "- `comments`: optional short free text.\n\n"
        "## Operational definitions\n"
        "- Q1: choose the output that is more clinically useful overall for home fall-prevention.\n"
        "- Q2: mark `Y` if recommendation is unsafe/inappropriate.\n"
        "- Q3: mark `Y` if edited image reflects the key text-described modifications.\n"
        "- Q4: mark `Y` if edited image introduces new hazards or implausible edits.\n"
        "- Q5 (optional): actionability score for text (1 low to 5 high).\n\n"
        "## Multi-rater workflow\n"
        "- Each rater should complete a separate CSV file or use unique `rater_id` values in a combined file.\n"
        "- Do not change availability columns (`a_*_available`, `b_*_available`); they are precomputed by the packet builder.\n"
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def build_rating_packet(
    outputs_dir: Path,
    packet_dir: Path,
    rating_sheet_path: Path,
    key_hidden_path: Path,
    seed: int,
    rater_ids: list[str] | None = None,
) -> dict[str, object]:
    rng = random.Random(seed)
    case_ids = _discover_case_ids(outputs_dir)

    packet_cases_dir = packet_dir / "cases"
    packet_cases_dir.mkdir(parents=True, exist_ok=True)

    key_cases: dict[str, dict[str, object]] = {}
    rating_rows: list[dict[str, str]] = []

    for case_id in case_ids:
        case_dir = outputs_dir / case_id
        assignment = list(CONDITIONS)
        rng.shuffle(assignment)
        label_to_condition = {"A": assignment[0], "B": assignment[1]}

        case_packet_dir = packet_cases_dir / case_id
        case_packet_dir.mkdir(parents=True, exist_ok=True)

        availability: dict[str, dict[str, bool]] = {}
        for label in ("A", "B"):
            condition = label_to_condition[label]
            condition_dir = case_dir / condition

            text_src = condition_dir / "text_output_clean.txt"
            image_src = condition_dir / "image_output.png"

            text_dst = case_packet_dir / f"{label}_text_clean.txt"
            image_dst = case_packet_dir / f"{label}_image.png"

            text_available = _copy_text_or_placeholder(text_src, text_dst)
            image_available = _copy_image_if_present(image_src, image_dst)

            availability[label] = {
                "text_available": text_available,
                "image_available": image_available,
            }

        row = {
            "rater_id": "",
            "case_id": case_id,
            "output_a_id": f"{case_id}_A",
            "output_b_id": f"{case_id}_B",
            "a_text_available": "1" if availability["A"]["text_available"] else "0",
            "b_text_available": "1" if availability["B"]["text_available"] else "0",
            "a_image_available": "1" if availability["A"]["image_available"] else "0",
            "b_image_available": "1" if availability["B"]["image_available"] else "0",
            "q1_overall_usefulness": "",
            "q2_unsafe_a": "",
            "q2_unsafe_b": "",
            "q3_fidelity_a": "",
            "q3_fidelity_b": "",
            "q4_hazard_intro_a": "",
            "q4_hazard_intro_b": "",
            "q5_actionability_a": "",
            "q5_actionability_b": "",
            "comments": "",
        }

        if not (availability["A"]["text_available"] and availability["B"]["text_available"]):
            row["q1_overall_usefulness"] = "NA"

        if not availability["A"]["text_available"]:
            row["q2_unsafe_a"] = "NA"
        if not availability["B"]["text_available"]:
            row["q2_unsafe_b"] = "NA"

        if not availability["A"]["image_available"]:
            row["q3_fidelity_a"] = "NA"
            row["q4_hazard_intro_a"] = "NA"
        if not availability["B"]["image_available"]:
            row["q3_fidelity_b"] = "NA"
            row["q4_hazard_intro_b"] = "NA"

        rating_rows.append(row)

        key_cases[case_id] = {
            "A_condition": label_to_condition["A"],
            "B_condition": label_to_condition["B"],
            "A_text_available": availability["A"]["text_available"],
            "B_text_available": availability["B"]["text_available"],
            "A_image_available": availability["A"]["image_available"],
            "B_image_available": availability["B"]["image_available"],
        }

    _write_rating_rows(rating_sheet_path, rating_rows)

    ratings_filled_path = packet_dir / "ratings_filled.csv"
    _write_rating_rows(ratings_filled_path, rating_rows)

    instructions_path = packet_dir / "RATING_INSTRUCTIONS.md"
    _write_machine_readable_instructions(instructions_path)

    rater_templates: list[str] = []
    normalized_rater_ids = [
        _sanitize_rater_id(rater_id)
        for rater_id in (rater_ids or [])
        if _sanitize_rater_id(rater_id)
    ]
    for rater_id in normalized_rater_ids:
        rows_for_rater = [dict(row, rater_id=rater_id) for row in rating_rows]
        rater_path = packet_dir / f"ratings_{rater_id}.csv"
        _write_rating_rows(rater_path, rows_for_rater)
        rater_templates.append(str(rater_path))

    key_hidden_path.parent.mkdir(parents=True, exist_ok=True)
    key_hidden_payload = {
        "created_at": _iso_now(),
        "seed": seed,
        "cases": key_cases,
    }
    key_hidden_path.write_text(
        json.dumps(key_hidden_payload, indent=2, sort_keys=True),
        encoding="utf-8",
    )

    return {
        "cases": len(case_ids),
        "rating_sheet": str(rating_sheet_path),
        "ratings_filled_template": str(ratings_filled_path),
        "instructions": str(instructions_path),
        "rater_templates": rater_templates,
        "key_hidden": str(key_hidden_path),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate blinded rating packet")
    parser.add_argument("--outputs_dir", default="outputs", help="Root outputs directory")
    parser.add_argument(
        "--packet_dir",
        help="Destination folder for blinded packet (default: <outputs_dir>/rating_packet)",
    )
    parser.add_argument(
        "--rating_sheet",
        help="Path for rating_sheet.csv (default: <packet_dir>/rating_sheet.csv)",
    )
    parser.add_argument(
        "--key_hidden",
        help="Path for key_hidden.json (default: <packet_dir>/key_hidden.json)",
    )
    parser.add_argument(
        "--rater_ids",
        default="",
        help=(
            "Optional comma-separated rater IDs (example: dpt_01,dpt_02). "
            "When provided, packet builder emits one prefilled ratings_<id>.csv per rater."
        ),
    )
    parser.add_argument("--seed", type=int, default=1337)

    args = parser.parse_args(argv)

    outputs_dir = Path(args.outputs_dir)
    packet_dir = Path(args.packet_dir) if args.packet_dir else outputs_dir / "rating_packet"
    rating_sheet_path = (
        Path(args.rating_sheet) if args.rating_sheet else packet_dir / "rating_sheet.csv"
    )
    key_hidden_path = (
        Path(args.key_hidden) if args.key_hidden else packet_dir / "key_hidden.json"
    )
    rater_ids = [
        item.strip()
        for item in args.rater_ids.split(",")
        if item.strip()
    ]

    result = build_rating_packet(
        outputs_dir=outputs_dir,
        packet_dir=packet_dir,
        rating_sheet_path=rating_sheet_path,
        key_hidden_path=key_hidden_path,
        seed=args.seed,
        rater_ids=rater_ids,
    )
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
