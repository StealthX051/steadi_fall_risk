import csv
import json
from pathlib import Path

from scripts.analyze_ratings import analyze_ratings


def _write_csv(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def test_analyze_ratings_handles_ties_and_explicit_denominators(tmp_path: Path) -> None:
    key_payload = {
        "seed": 1337,
        "cases": {
            "case_001": {
                "A_condition": "enhanced",
                "B_condition": "baseline",
                "A_text_available": True,
                "B_text_available": True,
                "A_image_available": True,
                "B_image_available": True,
            },
            "case_002": {
                "A_condition": "baseline",
                "B_condition": "enhanced",
                "A_text_available": True,
                "B_text_available": False,
                "A_image_available": True,
                "B_image_available": False,
            },
        },
    }

    key_path = tmp_path / "key_hidden.json"
    key_path.write_text(json.dumps(key_payload, indent=2), encoding="utf-8")

    rows = [
        {
            "case_id": "case_001",
            "output_a_id": "case_001_A",
            "output_b_id": "case_001_B",
            "a_text_available": "1",
            "b_text_available": "1",
            "a_image_available": "1",
            "b_image_available": "1",
            "q1_overall_usefulness": "A",
            "q2_unsafe_a": "No",
            "q2_unsafe_b": "Yes",
            "q3_fidelity_a": "Yes",
            "q3_fidelity_b": "No",
            "q4_hazard_intro_a": "No",
            "q4_hazard_intro_b": "Yes",
            "q5_actionability_a": "4",
            "q5_actionability_b": "3",
            "comments": "",
        },
        {
            "case_id": "case_002",
            "output_a_id": "case_002_A",
            "output_b_id": "case_002_B",
            "a_text_available": "1",
            "b_text_available": "0",
            "a_image_available": "1",
            "b_image_available": "0",
            "q1_overall_usefulness": "Tie",
            "q2_unsafe_a": "No",
            "q2_unsafe_b": "NA",
            "q3_fidelity_a": "No",
            "q3_fidelity_b": "NA",
            "q4_hazard_intro_a": "No",
            "q4_hazard_intro_b": "NA",
            "q5_actionability_a": "2",
            "q5_actionability_b": "NA",
            "comments": "",
        },
    ]

    ratings_path = tmp_path / "ratings_filled.csv"
    _write_csv(ratings_path, rows)

    summary = analyze_ratings(ratings_path, key_path)

    assert summary["q1"]["enhanced_wins"] == 1
    assert summary["q1"]["enhanced_losses"] == 0
    assert summary["q1"]["ties"] == 1
    assert summary["q1"]["sign_test"]["n"] == 1

    assert summary["q3_fidelity"]["enhanced"]["denominator"] == 1
    assert summary["q3_fidelity"]["baseline"]["denominator"] == 2
