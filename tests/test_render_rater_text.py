from scripts.render_rater_text import render_clean_text


def _section_bullets(clean_text: str, heading: str) -> list[str]:
    lines = clean_text.splitlines()
    start = lines.index(heading) + 1
    bullets: list[str] = []
    for line in lines[start:]:
        if line.endswith(":"):
            break
        if line.startswith("- "):
            bullets.append(line[2:])
    return bullets


def test_render_removes_xml_and_truncates_sections() -> None:
    raw = """
<xml>
Hazards observed:
- hazard 1
- hazard 2
- hazard 3
- hazard 4
- hazard 5
- hazard 6
- hazard 7
- hazard 8
- hazard 9
Top recommendations:
1. rec 1
2. rec 2
3. rec 3
4. rec 4
Additional suggestions:
- add 1
- add 2
- add 3
- add 4
- add 5
- add 6
Image edit instructions: remove rug and clear path.
</xml>
"""
    clean = render_clean_text(raw)

    assert "<xml>" not in clean
    hazards = _section_bullets(clean, "Hazards observed:")
    assert len(hazards) == 8
    assert "hazard 9" not in hazards

    recs = _section_bullets(clean, "Top recommendations:")
    assert len(recs) == 3
    assert "rec 4" not in recs

    additional = _section_bullets(clean, "Additional suggestions:")
    assert len(additional) == 5
    assert "add 6" not in additional


def test_render_missing_sections_marked_not_provided() -> None:
    raw = "Hazards observed:\n- loose rug\n"
    clean = render_clean_text(raw)

    assert "Top recommendations:\n(not provided)" in clean
    assert "Additional suggestions:\n(not provided)" in clean


def test_render_fallback_extracts_numbered_narrative_recommendations() -> None:
    raw = """
Hi, I'm Steadi.
Thank you for sharing this photo.
1. **Wires and Cords:** You should secure loose cords along the wall.
2. **Objects on the Floor:** Please remove shoes from the walkway.
3. **Lighting:** Consider adding a lamp for better visibility.
Would you like to discuss exercises?
"""
    clean = render_clean_text(raw)

    assert "- Wires and Cords" in clean
    assert "- Objects on the Floor" in clean
    assert "- Lighting" in clean
    assert "- Wires and Cords: You should secure loose cords along the wall." in clean
