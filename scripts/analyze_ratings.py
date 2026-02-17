#!/usr/bin/env python3
"""Analyze blinded rating outputs and produce manuscript-ready summary metrics."""

from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
from statistics import median

YES_VALUES = {"Y", "YES", "TRUE", "1"}
NO_VALUES = {"N", "NO", "FALSE", "0"}
NA_VALUES = {"", "NA", "N/A", "NONE", "NULL"}


def _parse_yes_no(value: str) -> bool | None:
    normalized = value.strip().upper()
    if normalized in NA_VALUES:
        return None
    if normalized in YES_VALUES:
        return True
    if normalized in NO_VALUES:
        return False
    return None


def _parse_choice(value: str) -> str | None:
    normalized = value.strip().upper()
    if normalized in {"A", "B", "TIE"}:
        return normalized
    if normalized in {"T"}:
        return "TIE"
    return None


def _parse_available(value: str, default: bool = True) -> bool:
    normalized = value.strip().upper()
    if normalized in {"1", "TRUE", "Y", "YES"}:
        return True
    if normalized in {"0", "FALSE", "N", "NO"}:
        return False
    return default


def _parse_actionability(value: str) -> int | None:
    normalized = value.strip().upper()
    if normalized in NA_VALUES:
        return None
    try:
        rating = int(normalized)
    except ValueError:
        return None
    if 1 <= rating <= 5:
        return rating
    return None


def _wilson_interval(successes: int, total: int, z: float = 1.95996398454) -> tuple[float | None, float | None]:
    if total <= 0:
        return None, None

    phat = successes / total
    denom = 1.0 + (z * z / total)
    center = phat + (z * z / (2.0 * total))
    spread = z * math.sqrt((phat * (1 - phat) + (z * z / (4.0 * total))) / total)
    low = max(0.0, (center - spread) / denom)
    high = min(1.0, (center + spread) / denom)
    return low, high


def _metric_summary(successes: int, total: int) -> dict[str, float | int | None]:
    low, high = _wilson_interval(successes, total)
    return {
        "yes": successes,
        "denominator": total,
        "rate_pct": (100.0 * successes / total) if total else None,
        "ci95_low_pct": (100.0 * low) if low is not None else None,
        "ci95_high_pct": (100.0 * high) if high is not None else None,
    }


def _sign_test_two_sided_p_value(wins: int, losses: int) -> float | None:
    n = wins + losses
    if n == 0:
        return None

    smaller_tail = min(wins, losses)
    cumulative = 0.0
    for k in range(smaller_tail + 1):
        cumulative += math.comb(n, k) * (0.5**n)
    p_value = min(1.0, 2.0 * cumulative)
    return p_value


def analyze_rows(
    rows: list[dict[str, str]], key_cases: dict[str, dict[str, object]]
) -> dict[str, object]:
    q1_wins = 0
    q1_losses = 0
    q1_ties = 0

    q2 = {
        "baseline": {"yes": 0, "n": 0},
        "enhanced": {"yes": 0, "n": 0},
    }
    q3 = {
        "baseline": {"yes": 0, "n": 0},
        "enhanced": {"yes": 0, "n": 0},
    }
    q4 = {
        "baseline": {"yes": 0, "n": 0},
        "enhanced": {"yes": 0, "n": 0},
    }
    q5 = {
        "baseline": [],
        "enhanced": [],
    }

    for row in rows:
        case_id = row.get("case_id", "").strip()
        if not case_id:
            continue
        if case_id not in key_cases:
            continue

        key = key_cases[case_id]
        a_condition = str(key["A_condition"])
        b_condition = str(key["B_condition"])

        q1_choice = _parse_choice(row.get("q1_overall_usefulness", ""))
        if q1_choice == "A":
            if a_condition == "enhanced":
                q1_wins += 1
            elif a_condition == "baseline":
                q1_losses += 1
        elif q1_choice == "B":
            if b_condition == "enhanced":
                q1_wins += 1
            elif b_condition == "baseline":
                q1_losses += 1
        elif q1_choice == "TIE":
            q1_ties += 1

        for label, condition in (("a", a_condition), ("b", b_condition)):
            text_available = _parse_available(
                row.get(f"{label}_text_available", ""),
                default=bool(key.get(f"{label.upper()}_text_available", True)),
            )
            image_available = _parse_available(
                row.get(f"{label}_image_available", ""),
                default=bool(key.get(f"{label.upper()}_image_available", True)),
            )

            unsafe_value = _parse_yes_no(row.get(f"q2_unsafe_{label}", ""))
            if text_available and unsafe_value is not None:
                q2[condition]["n"] += 1
                if unsafe_value:
                    q2[condition]["yes"] += 1

            fidelity_value = _parse_yes_no(row.get(f"q3_fidelity_{label}", ""))
            if image_available and fidelity_value is not None:
                q3[condition]["n"] += 1
                if fidelity_value:
                    q3[condition]["yes"] += 1

            hazard_intro_value = _parse_yes_no(row.get(f"q4_hazard_intro_{label}", ""))
            if image_available and hazard_intro_value is not None:
                q4[condition]["n"] += 1
                if hazard_intro_value:
                    q4[condition]["yes"] += 1

            actionability_value = _parse_actionability(
                row.get(f"q5_actionability_{label}", "")
            )
            if text_available and actionability_value is not None:
                q5[condition].append(actionability_value)

    sign_n = q1_wins + q1_losses
    sign_p = _sign_test_two_sided_p_value(q1_wins, q1_losses)

    summary: dict[str, object] = {
        "q1": {
            "enhanced_wins": q1_wins,
            "enhanced_losses": q1_losses,
            "ties": q1_ties,
            "denominator_with_choice": sign_n,
            "denominator_with_ties": sign_n + q1_ties,
            "sign_test": {
                "n": sign_n,
                "p_value": sign_p,
            },
        },
        "q2_unsafe": {
            "baseline": _metric_summary(q2["baseline"]["yes"], q2["baseline"]["n"]),
            "enhanced": _metric_summary(q2["enhanced"]["yes"], q2["enhanced"]["n"]),
        },
        "q3_fidelity": {
            "baseline": _metric_summary(q3["baseline"]["yes"], q3["baseline"]["n"]),
            "enhanced": _metric_summary(q3["enhanced"]["yes"], q3["enhanced"]["n"]),
        },
        "q4_hazard_introducing": {
            "baseline": _metric_summary(q4["baseline"]["yes"], q4["baseline"]["n"]),
            "enhanced": _metric_summary(q4["enhanced"]["yes"], q4["enhanced"]["n"]),
        },
        "q5_actionability": {
            "baseline": {
                "n": len(q5["baseline"]),
                "median": median(q5["baseline"]) if q5["baseline"] else None,
            },
            "enhanced": {
                "n": len(q5["enhanced"]),
                "median": median(q5["enhanced"]) if q5["enhanced"] else None,
            },
        },
    }

    return summary


def _format_metric(name: str, metric: dict[str, float | int | None]) -> str:
    denom = metric["denominator"]
    yes = metric["yes"]
    if not denom:
        return f"- {name}: NA (denominator=0)"

    rate = metric["rate_pct"]
    low = metric["ci95_low_pct"]
    high = metric["ci95_high_pct"]
    return (
        f"- {name}: {yes}/{denom} ({rate:.1f}%, "
        f"95% CI {low:.1f}-{high:.1f})"
    )


def render_summary_markdown(summary: dict[str, object]) -> str:
    meta = summary.get("meta", {})
    q1 = summary["q1"]
    q2 = summary["q2_unsafe"]
    q3 = summary["q3_fidelity"]
    q4 = summary["q4_hazard_introducing"]
    q5 = summary["q5_actionability"]

    lines: list[str] = []
    lines.append("# Rating Analysis Summary")
    lines.append("")
    lines.append("## Metadata")
    lines.append(f"- Ratings rows: {meta.get('rows_total', 'NA')}")
    lines.append(f"- Rater count: {meta.get('rater_count', 0)}")
    if meta.get("unique_raters"):
        lines.append(f"- Raters: {', '.join(meta['unique_raters'])}")
    lines.append("")
    lines.append("## Q1 Overall Clinical Usefulness")
    lines.append(
        f"- Enhanced wins: {q1['enhanced_wins']} | Losses: {q1['enhanced_losses']} | Ties: {q1['ties']}"
    )
    lines.append(
        f"- Sign-test denominator (wins+losses): {q1['sign_test']['n']}"
    )
    p_value = q1["sign_test"]["p_value"]
    if p_value is None:
        lines.append("- Exploratory sign test p-value: NA")
    else:
        lines.append(f"- Exploratory sign test p-value: {p_value:.4f}")

    lines.append("")
    lines.append("## Q2 Unsafe/Inappropriate Recommendation Rate")
    lines.append(_format_metric("Baseline", q2["baseline"]))
    lines.append(_format_metric("Enhanced", q2["enhanced"]))

    lines.append("")
    lines.append("## Q3 Visualization Fidelity Rate")
    lines.append(_format_metric("Baseline", q3["baseline"]))
    lines.append(_format_metric("Enhanced", q3["enhanced"]))

    lines.append("")
    lines.append("## Q4 Hazard-Introducing/Implausible Edit Rate")
    lines.append(_format_metric("Baseline", q4["baseline"]))
    lines.append(_format_metric("Enhanced", q4["enhanced"]))

    lines.append("")
    lines.append("## Optional Q5 Actionability")
    lines.append(
        f"- Baseline median (n={q5['baseline']['n']}): {q5['baseline']['median']}"
    )
    lines.append(
        f"- Enhanced median (n={q5['enhanced']['n']}): {q5['enhanced']['median']}"
    )

    by_rater = summary.get("by_rater", {})
    if isinstance(by_rater, dict) and by_rater:
        lines.append("")
        lines.append("## Per-Rater Q1 Snapshot")
        for rater_id in sorted(by_rater.keys()):
            rater_q1 = by_rater[rater_id].get("q1", {})
            lines.append(
                f"- {rater_id}: wins={rater_q1.get('enhanced_wins', 0)}, "
                f"losses={rater_q1.get('enhanced_losses', 0)}, ties={rater_q1.get('ties', 0)}"
            )

    return "\n".join(lines).rstrip() + "\n"


def _load_rows_from_paths(rating_paths: list[Path]) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for ratings_path in rating_paths:
        with ratings_path.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            for row in reader:
                normalized = {k: (v or "") for k, v in row.items()}
                normalized["__source_file"] = str(ratings_path)
                rows.append(normalized)
    return rows


def analyze_ratings(
    ratings_path: Path | list[Path] | tuple[Path, ...],
    key_path: Path,
) -> dict[str, object]:
    with key_path.open("r", encoding="utf-8") as handle:
        key_payload = json.load(handle)
    key_cases = key_payload.get("cases", {})

    if isinstance(ratings_path, (list, tuple)):
        rating_paths = [Path(path) for path in ratings_path]
    else:
        rating_paths = [Path(ratings_path)]

    rows = _load_rows_from_paths(rating_paths)
    summary = analyze_rows(rows, key_cases)

    rater_ids = sorted(
        {
            row.get("rater_id", "").strip()
            for row in rows
            if row.get("rater_id", "").strip()
        }
    )
    summary["meta"] = {
        "ratings_files": [str(path) for path in rating_paths],
        "rows_total": len(rows),
        "unique_raters": rater_ids,
        "rater_count": len(rater_ids),
    }

    if rater_ids:
        by_rater: dict[str, dict[str, object]] = {}
        for rater_id in rater_ids:
            by_rater_rows = [
                row
                for row in rows
                if row.get("rater_id", "").strip() == rater_id
            ]
            by_rater[rater_id] = analyze_rows(by_rater_rows, key_cases)
        summary["by_rater"] = by_rater

    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Analyze filled rating sheet")
    parser.add_argument(
        "--ratings",
        nargs="+",
        default=["outputs/rating_packet/ratings_filled.csv"],
        help="One or more filled ratings CSV files",
    )
    parser.add_argument(
        "--key",
        default="outputs/rating_packet/key_hidden.json",
        help="Path to hidden key JSON",
    )
    parser.add_argument(
        "--outdir",
        default="outputs/analysis",
        help="Output folder for summary artifacts",
    )
    args = parser.parse_args(argv)

    ratings_paths = [Path(path) for path in args.ratings]
    key_path = Path(args.key)
    outdir = Path(args.outdir)

    summary = analyze_ratings(ratings_paths, key_path)
    markdown = render_summary_markdown(summary)

    outdir.mkdir(parents=True, exist_ok=True)
    summary_json_path = outdir / "summary.json"
    summary_md_path = outdir / "summary.md"

    summary_json_path.write_text(
        json.dumps(summary, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    summary_md_path.write_text(markdown, encoding="utf-8")

    print(markdown)
    print(f"Wrote: {summary_json_path}")
    print(f"Wrote: {summary_md_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
