#!/usr/bin/env python3
"""Deterministically render raw model output into the blinded rater template."""

from __future__ import annotations

import argparse
import re
from pathlib import Path

XML_TAG_RE = re.compile(r"<[^>]+>")
BULLET_RE = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+")
MARKDOWN_BOLD_RE = re.compile(r"\*\*(.*?)\*\*")
NUMBERED_OR_BULLET_RE = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+(?P<body>.+)$")
NON_SECTION_LINE_RE = re.compile(r"^[A-Za-z0-9].+")

SECTION_PATTERNS = {
    "hazards": re.compile(
        r"^\s*(?:hazards observed|observed hazards|hazards)\s*:?\s*(?P<rest>.*)$",
        re.IGNORECASE,
    ),
    "top_recommendations": re.compile(
        r"^\s*(?:top recommendations|recommendations)\s*:?\s*(?P<rest>.*)$",
        re.IGNORECASE,
    ),
    "additional_suggestions": re.compile(
        r"^\s*(?:additional suggestions|optional|other suggestions)\s*:?\s*(?P<rest>.*)$",
        re.IGNORECASE,
    ),
}

UNKNOWN_HEADING_RE = re.compile(r"^[A-Za-z][A-Za-z\s/_-]{2,60}:\s*$")


def _normalize_text(text: str) -> str:
    text = XML_TAG_RE.sub("", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return text


def _normalize_line(line: str) -> str:
    return " ".join(line.strip().split())


def _strip_markup(text: str) -> str:
    return _normalize_line(MARKDOWN_BOLD_RE.sub(r"\1", text))


def _extract_fallback_recommendations(raw_text: str) -> list[str]:
    recommendations: list[str] = []
    for raw_line in _normalize_text(raw_text).split("\n"):
        line = _strip_markup(raw_line)
        if not line:
            continue

        if line.lower().startswith("image edit instructions"):
            continue
        if UNKNOWN_HEADING_RE.match(line):
            continue
        lower = line.lower()
        if lower.startswith(("hi, i", "for your privacy", "thank you for sharing", "would you like")):
            continue

        match = NUMBERED_OR_BULLET_RE.match(line)
        if match:
            body = _strip_markup(match.group("body"))
            if body:
                recommendations.append(body)
            continue

        # Fallback for plain narrative paragraphs with actionable language.
        if (
            NON_SECTION_LINE_RE.match(line)
            and any(token in lower for token in ("should", "please", "consider", "try to"))
            and len(line.split()) > 4
        ):
            recommendations.append(line)

    return recommendations


def _extract_hazards_from_recommendations(recommendations: list[str]) -> list[str]:
    hazards: list[str] = []
    for item in recommendations:
        if ":" in item:
            prefix = _strip_markup(item.split(":", 1)[0])
            if prefix and len(prefix.split()) <= 8:
                hazards.append(prefix)
                continue
        hazards.append(item)
    return hazards


def _parse_sections(raw_text: str) -> dict[str, list[str]]:
    sections: dict[str, list[str]] = {
        "hazards": [],
        "top_recommendations": [],
        "additional_suggestions": [],
    }

    current_section: str | None = None

    for raw_line in _normalize_text(raw_text).split("\n"):
        line = _normalize_line(raw_line)
        if not line:
            continue

        if line.lower().startswith("image edit instructions"):
            current_section = None
            continue

        matched_section = None
        matched_rest = ""
        for section_name, pattern in SECTION_PATTERNS.items():
            match = pattern.match(line)
            if match:
                matched_section = section_name
                matched_rest = _normalize_line(match.group("rest"))
                break

        if matched_section is not None:
            current_section = matched_section
            if matched_rest:
                sections[current_section].append(matched_rest)
            continue

        if UNKNOWN_HEADING_RE.match(line):
            current_section = None
            continue

        if current_section is None:
            continue

        bullet = _normalize_line(BULLET_RE.sub("", line))
        if bullet:
            sections[current_section].append(bullet)

    return sections


def _dedupe_keep_order(items: list[str]) -> list[str]:
    seen: set[str] = set()
    deduped: list[str] = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            deduped.append(item.strip())
    return deduped


def render_clean_text(raw_text: str) -> str:
    parsed = _parse_sections(raw_text)

    fallback_recommendations = _dedupe_keep_order(_extract_fallback_recommendations(raw_text))

    top_recommendations = _dedupe_keep_order(parsed["top_recommendations"])
    if not top_recommendations and fallback_recommendations:
        top_recommendations = fallback_recommendations
    if top_recommendations:
        top_recommendations = top_recommendations[:3]
        while len(top_recommendations) < 3:
            top_recommendations.append("(not provided)")

    hazards = _dedupe_keep_order(parsed["hazards"])
    if not hazards and fallback_recommendations:
        hazards = _extract_hazards_from_recommendations(fallback_recommendations)
    hazards = _dedupe_keep_order(hazards)[:8]

    additional = _dedupe_keep_order(parsed["additional_suggestions"])[:5]

    lines: list[str] = []

    lines.append("Hazards observed:")
    if hazards:
        for bullet in hazards:
            lines.append(f"- {bullet}")
    else:
        lines.append("(not provided)")

    lines.append("")
    lines.append("Top recommendations:")
    if top_recommendations:
        for bullet in top_recommendations:
            lines.append(f"- {bullet}")
    else:
        lines.append("(not provided)")

    lines.append("")
    lines.append("Additional suggestions:")
    if additional:
        for bullet in additional:
            lines.append(f"- {bullet}")
    else:
        lines.append("(not provided)")

    return "\n".join(lines).rstrip() + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Render raw model text into a standardized rater-facing template."
    )
    parser.add_argument("--input", required=True, help="Path to text_output_raw.txt")
    parser.add_argument(
        "--output",
        help="Path to text_output_clean.txt (default: sibling of input)",
    )
    args = parser.parse_args(argv)

    input_path = Path(args.input)
    output_path = (
        Path(args.output)
        if args.output
        else input_path.with_name("text_output_clean.txt")
    )

    raw_text = input_path.read_text(encoding="utf-8")
    clean_text = render_clean_text(raw_text)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(clean_text, encoding="utf-8")

    print(f"Rendered clean text: {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
