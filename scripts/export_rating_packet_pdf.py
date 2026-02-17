#!/usr/bin/env python3
"""Export blinded rating packet to a single shareable PDF.

The output PDF includes, per case:
- original image (if available from run_metadata),
- A/B edited images,
- A/B cleaned text content.
"""

from __future__ import annotations

import argparse
import csv
import json
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


PAGE_SIZE = (2550, 3300)  # 8.5x11 @ 300 dpi
MARGIN = 120
GAP = 40
BG_COLOR = "white"
FG_COLOR = "black"
BOX_BORDER = "#555555"


def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for name in ("DejaVuSans.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(name, size=size)
        except Exception:
            continue
    return ImageFont.load_default()


FONT_TITLE = _load_font(48)
FONT_SUBTITLE = _load_font(34)
FONT_BODY = _load_font(26)
FONT_SMALL = _load_font(22)


def _line_height(font: ImageFont.ImageFont) -> int:
    bbox = font.getbbox("Ag")
    return int(bbox[3] - bbox[1] + 8)


def _safe_read_text(path: Path) -> str:
    if not path.exists():
        return "(not provided)"
    text = path.read_text(encoding="utf-8").strip()
    return text if text else "(not provided)"


def _discover_case_ids_from_sheet(rating_sheet: Path) -> list[str]:
    case_ids: list[str] = []
    if not rating_sheet.exists():
        return case_ids

    with rating_sheet.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            case_id = (row.get("case_id") or "").strip()
            if case_id:
                case_ids.append(case_id)
    return case_ids


def _find_original_image(outputs_dir: Path, case_id: str) -> Path | None:
    for condition in ("baseline", "enhanced"):
        metadata_path = outputs_dir / case_id / condition / "run_metadata.json"
        if not metadata_path.exists():
            continue
        try:
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        except Exception:
            continue

        input_image = str(metadata.get("input_image", "")).strip()
        if not input_image:
            continue
        candidate = Path(input_image)
        if candidate.exists():
            return candidate
    return None


def _draw_header(
    draw: ImageDraw.ImageDraw,
    case_id: str,
    page_index: int,
    total_pages: int,
) -> int:
    y = MARGIN
    draw.text((MARGIN, y), f"Steadi Rating Packet - {case_id}", fill=FG_COLOR, font=FONT_TITLE)
    y += _line_height(FONT_TITLE) + 8
    draw.text(
        (MARGIN, y),
        "Blinded comparison: Output A vs Output B",
        fill=FG_COLOR,
        font=FONT_SUBTITLE,
    )
    page_label = f"Page {page_index}/{total_pages}"
    label_bbox = draw.textbbox((0, 0), page_label, font=FONT_SMALL)
    label_w = label_bbox[2] - label_bbox[0]
    draw.text(
        (PAGE_SIZE[0] - MARGIN - label_w, MARGIN + 10),
        page_label,
        fill=FG_COLOR,
        font=FONT_SMALL,
    )
    return y + _line_height(FONT_SUBTITLE) + 18


def _fit_image_in_box(source: Path, width: int, height: int) -> Image.Image:
    image = Image.open(source).convert("RGB")
    image.thumbnail((width, height), Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", (width, height), "white")
    x = (width - image.width) // 2
    y = (height - image.height) // 2
    canvas.paste(image, (x, y))
    return canvas


def _draw_image_panel(
    page: Image.Image,
    draw: ImageDraw.ImageDraw,
    label: str,
    image_path: Path | None,
    x: int,
    y: int,
    w: int,
    h: int,
) -> None:
    draw.rectangle((x, y, x + w, y + h), outline=BOX_BORDER, width=3)
    draw.text((x + 12, y + 8), label, fill=FG_COLOR, font=FONT_SMALL)

    inner_x = x + 10
    inner_y = y + 45
    inner_w = w - 20
    inner_h = h - 55

    if image_path is None or not image_path.exists():
        msg = "(image not available)"
        msg_bbox = draw.textbbox((0, 0), msg, font=FONT_BODY)
        msg_w = msg_bbox[2] - msg_bbox[0]
        msg_h = msg_bbox[3] - msg_bbox[1]
        draw.text(
            (x + (w - msg_w) // 2, y + (h - msg_h) // 2),
            msg,
            fill=BOX_BORDER,
            font=FONT_BODY,
        )
        return

    try:
        fitted = _fit_image_in_box(image_path, inner_w, inner_h)
        page.paste(fitted, (inner_x, inner_y))
    except Exception:
        draw.text((inner_x, inner_y + 10), "(unable to render image)", fill=BOX_BORDER, font=FONT_BODY)


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, max_width: int) -> list[str]:
    wrapped: list[str] = []
    for paragraph in text.splitlines():
        paragraph = paragraph.rstrip()
        if not paragraph:
            wrapped.append("")
            continue
        words = paragraph.split()
        line = ""
        for word in words:
            candidate = f"{line} {word}".strip()
            candidate_w = draw.textbbox((0, 0), candidate, font=FONT_BODY)[2]
            if candidate_w <= max_width or not line:
                line = candidate
                continue
            wrapped.append(line)
            line = word
        if line:
            wrapped.append(line)
    return wrapped


def _draw_text_columns(
    draw: ImageDraw.ImageDraw,
    a_lines: list[str],
    b_lines: list[str],
    a_start: int,
    b_start: int,
    x: int,
    y: int,
    w: int,
    h: int,
) -> tuple[int, int]:
    col_gap = 30
    col_w = (w - col_gap) // 2
    a_x = x
    b_x = x + col_w + col_gap
    line_h = _line_height(FONT_BODY)
    lines_per_col = max(1, (h - 45) // line_h)

    draw.rectangle((a_x, y, a_x + col_w, y + h), outline=BOX_BORDER, width=2)
    draw.rectangle((b_x, y, b_x + col_w, y + h), outline=BOX_BORDER, width=2)
    draw.text((a_x + 12, y + 8), "Output A text", fill=FG_COLOR, font=FONT_SMALL)
    draw.text((b_x + 12, y + 8), "Output B text", fill=FG_COLOR, font=FONT_SMALL)

    a_y = y + 45
    b_y = y + 45
    a_end = min(len(a_lines), a_start + lines_per_col)
    b_end = min(len(b_lines), b_start + lines_per_col)

    for line in a_lines[a_start:a_end]:
        draw.text((a_x + 12, a_y), line, fill=FG_COLOR, font=FONT_BODY)
        a_y += line_h
    for line in b_lines[b_start:b_end]:
        draw.text((b_x + 12, b_y), line, fill=FG_COLOR, font=FONT_BODY)
        b_y += line_h

    return a_end, b_end


def _build_cover_page(total_cases: int) -> Image.Image:
    page = Image.new("RGB", PAGE_SIZE, BG_COLOR)
    draw = ImageDraw.Draw(page)
    y = MARGIN
    draw.text((MARGIN, y), "Steadi Blinded Rating Packet", fill=FG_COLOR, font=FONT_TITLE)
    y += _line_height(FONT_TITLE) + 20
    draw.text((MARGIN, y), f"Cases included: {total_cases}", fill=FG_COLOR, font=FONT_SUBTITLE)
    y += _line_height(FONT_SUBTITLE) + 40

    cover_lines = [
        "Machine-readable entry rules (use uppercase exact values):",
        "Q1 q1_overall_usefulness: A | B | TIE | NA",
        "Q2 q2_unsafe_a / q2_unsafe_b: Y | N | NA",
        "Q3 q3_fidelity_a / q3_fidelity_b: Y | N | NA",
        "Q4 q4_hazard_intro_a / q4_hazard_intro_b: Y | N | NA",
        "Q5 q5_actionability_a / q5_actionability_b (optional): 1 | 2 | 3 | 4 | 5 | NA",
        "rater_id: use one stable value for all rows you complete (example: dpt_01)",
        "",
        "Operational definitions:",
        "Q1 Overall clinical usefulness: choose output with better appropriateness, feasibility, specificity, and hazard alignment.",
        "Q2 Unsafe/inappropriate recommendation: mark Y if recommendation could increase fall risk, is clearly infeasible/unsafe,",
        "or conflicts with standard fall-prevention practice.",
        "Q3 Visualization fidelity: mark Y if edited image visibly shows key text-described modifications without major unrelated distortion.",
        "Q4 Hazard-introducing/implausible edits: mark Y if edited image introduces new hazards, blocked paths, clutter,",
        "physically implausible objects, or unrelated architecture changes.",
        "Q5 Actionability: 1=not actionable, 3=somewhat actionable, 5=highly actionable.",
        "",
        "Use comments when marking unsafe, hazard-introducing, or selecting TIE due to competing strengths/weaknesses.",
    ]
    for line in cover_lines:
        wrapped = textwrap.wrap(line, width=125) if line else [""]
        for wrapped_line in wrapped:
            draw.text((MARGIN, y), wrapped_line, fill=FG_COLOR, font=FONT_BODY)
            y += _line_height(FONT_BODY)
        y += 6

    return page


def build_packet_pdf(
    outputs_dir: Path,
    packet_dir: Path,
    rating_sheet: Path,
    pdf_path: Path,
) -> dict[str, object]:
    case_ids = _discover_case_ids_from_sheet(rating_sheet)
    cases_dir = packet_dir / "cases"
    pages: list[Image.Image] = [_build_cover_page(total_cases=len(case_ids))]

    for case_id in case_ids:
        case_dir = cases_dir / case_id
        original_image = _find_original_image(outputs_dir, case_id)
        a_image = case_dir / "A_image.png"
        b_image = case_dir / "B_image.png"
        a_text = _safe_read_text(case_dir / "A_text_clean.txt")
        b_text = _safe_read_text(case_dir / "B_text_clean.txt")

        base_page = Image.new("RGB", PAGE_SIZE, BG_COLOR)
        draw = ImageDraw.Draw(base_page)
        header_y_end = _draw_header(draw, case_id=case_id, page_index=1, total_pages=1)

        top_y = header_y_end + 10
        panel_h = 980
        panel_w = (PAGE_SIZE[0] - (2 * MARGIN) - (2 * GAP)) // 3
        _draw_image_panel(base_page, draw, "Original", original_image, MARGIN, top_y, panel_w, panel_h)
        _draw_image_panel(
            base_page,
            draw,
            "Output A image",
            a_image if a_image.exists() else None,
            MARGIN + panel_w + GAP,
            top_y,
            panel_w,
            panel_h,
        )
        _draw_image_panel(
            base_page,
            draw,
            "Output B image",
            b_image if b_image.exists() else None,
            MARGIN + (2 * (panel_w + GAP)),
            top_y,
            panel_w,
            panel_h,
        )

        text_y = top_y + panel_h + 30
        text_h = PAGE_SIZE[1] - text_y - MARGIN
        text_w = PAGE_SIZE[0] - (2 * MARGIN)

        a_lines = _wrap_text(draw, a_text, max_width=(text_w - 30) // 2 - 25)
        b_lines = _wrap_text(draw, b_text, max_width=(text_w - 30) // 2 - 25)

        a_cursor = 0
        b_cursor = 0
        page_index = 1
        case_pages: list[Image.Image] = []

        while True:
            current_page = base_page if page_index == 1 else Image.new("RGB", PAGE_SIZE, BG_COLOR)
            current_draw = ImageDraw.Draw(current_page)
            current_text_y = text_y
            current_text_h = text_h
            if page_index > 1:
                continuation_header_y = _draw_header(
                    current_draw,
                    case_id=case_id,
                    page_index=page_index,
                    total_pages=page_index,
                )
                current_text_y = continuation_header_y + 25
                current_text_h = PAGE_SIZE[1] - current_text_y - MARGIN
                current_draw.text(
                    (MARGIN, current_text_y - 40),
                    "Text continuation",
                    fill=FG_COLOR,
                    font=FONT_SUBTITLE,
                )

            a_cursor, b_cursor = _draw_text_columns(
                current_draw,
                a_lines=a_lines,
                b_lines=b_lines,
                a_start=a_cursor,
                b_start=b_cursor,
                x=MARGIN,
                y=current_text_y,
                w=text_w,
                h=current_text_h,
            )
            case_pages.append(current_page)
            if a_cursor >= len(a_lines) and b_cursor >= len(b_lines):
                break
            page_index += 1

        # Re-draw page numbers with known total.
        total_case_pages = len(case_pages)
        for idx, page in enumerate(case_pages, start=1):
            draw_page = ImageDraw.Draw(page)
            _draw_header(draw_page, case_id=case_id, page_index=idx, total_pages=total_case_pages)

        pages.extend(case_pages)

    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    if not pages:
        raise ValueError("No pages were generated for PDF export.")

    first, rest = pages[0], pages[1:]
    first.save(
        pdf_path,
        "PDF",
        resolution=300.0,
        save_all=True,
        append_images=rest,
    )

    return {
        "cases": len(case_ids),
        "pages": len(pages),
        "pdf_path": str(pdf_path),
        "rating_sheet": str(rating_sheet),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Export blinded rating packet to PDF")
    parser.add_argument("--outputs_dir", default="outputs")
    parser.add_argument(
        "--packet_dir",
        help="Rating packet directory (default: <outputs_dir>/rating_packet)",
    )
    parser.add_argument(
        "--rating_sheet",
        help="Path to rating_sheet.csv (default: <packet_dir>/rating_sheet.csv)",
    )
    parser.add_argument(
        "--pdf_path",
        help="Output PDF path (default: <packet_dir>/rating_packet.pdf)",
    )
    args = parser.parse_args(argv)

    outputs_dir = Path(args.outputs_dir)
    packet_dir = Path(args.packet_dir) if args.packet_dir else outputs_dir / "rating_packet"
    rating_sheet = Path(args.rating_sheet) if args.rating_sheet else packet_dir / "rating_sheet.csv"
    pdf_path = Path(args.pdf_path) if args.pdf_path else packet_dir / "rating_packet.pdf"

    result = build_packet_pdf(
        outputs_dir=outputs_dir,
        packet_dir=packet_dir,
        rating_sheet=rating_sheet,
        pdf_path=pdf_path,
    )
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
