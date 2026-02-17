#!/usr/bin/env python3
"""Run baseline vs enhanced package ablation over manifest cases.

This runner provides:
- stable CLI interface,
- deterministic folder layout,
- technical-failure retry plumbing with attempt logs,
- run metadata and failure sentinels,
- explicit placeholders for model adapter wiring.
"""

from __future__ import annotations

import argparse
import base64
import csv
import hashlib
import io
import json
import mimetypes
import os
import random
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

try:
    from scripts.render_rater_text import render_clean_text
except Exception:
    from render_rater_text import render_clean_text

try:
    from scripts.sync_grounding_manifest import sync_grounding_manifest
except Exception:
    try:
        from sync_grounding_manifest import sync_grounding_manifest
    except Exception:
        sync_grounding_manifest = None


CONDITIONS = ("baseline", "enhanced")
DEFAULT_TEMPERATURE = 0.15
DEFAULT_SAFETY_SETTINGS = [
    {
        "category": "HARM_CATEGORY_HARASSMENT",
        "threshold": "BLOCK_MEDIUM_AND_ABOVE",
    },
    {
        "category": "HARM_CATEGORY_HATE_SPEECH",
        "threshold": "BLOCK_MEDIUM_AND_ABOVE",
    },
    {
        "category": "HARM_CATEGORY_SEXUALLY_EXPLICIT",
        "threshold": "BLOCK_MEDIUM_AND_ABOVE",
    },
    {
        "category": "HARM_CATEGORY_DANGEROUS_CONTENT",
        "threshold": "BLOCK_MEDIUM_AND_ABOVE",
    },
]
GENERIC_IMAGE_EDIT_FALLBACK = (
    "Apply visible fall-prevention edits: remove loose cords and floor clutter, "
    "clear walking pathways, and improve task/pathway lighting while preserving room layout."
)
BASELINE_IMAGE_EDIT_FALLBACK = (
    "For this image, make practical fall-prevention edits only: remove visible trip hazards "
    "(cords, loose items, obstacles), clear the main walking path, and improve lighting visibility."
)
ENHANCED_IMAGE_EDIT_FALLBACK = (
    "Using STEADI-aligned priorities, make clearly visible safety edits for older adults: "
    "remove floor clutter/cords, widen pathways, stabilize support surfaces, and improve lighting "
    "without changing room architecture."
)


class TechnicalFailure(RuntimeError):
    """Retryable technical error (transport/API/empty output)."""


class ConfigurationFailure(TechnicalFailure):
    """Non-retryable configuration/setup error."""


def _iso_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _default_workers() -> int:
    try:
        return max(1, int(os.getenv("ABLATION_WORKERS", "4")))
    except Exception:
        return 4


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _sha256_json(payload: object) -> str:
    return _sha256_text(json.dumps(payload, sort_keys=True, separators=(",", ":")))


def _sha256_file(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def _load_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _load_dotenv_if_available(repo_root: Path) -> None:
    """Load .env automatically when python-dotenv is available."""
    try:
        from dotenv import load_dotenv
    except Exception:
        return

    dotenv_path = repo_root / ".env"
    if dotenv_path.exists():
        load_dotenv(dotenv_path=dotenv_path, override=False)


def _load_manifest_rows(manifest_path: Path) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    with manifest_path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            rows.append({k: (v or "") for k, v in row.items()})
    return rows


def _load_grounding_rows(path: Path | None) -> list[dict[str, str]]:
    if path is None or not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        return [{k: (v or "") for k, v in row.items()} for row in reader]


def _resolve_case_image(manifest_path: Path, local_path_value: str) -> Path:
    raw_path = Path(local_path_value)
    if raw_path.is_absolute():
        return raw_path

    candidate_from_manifest = (manifest_path.parent / raw_path).resolve()
    if candidate_from_manifest.exists():
        return candidate_from_manifest

    return (Path.cwd() / raw_path).resolve()


def _extract_image_edit_instructions(raw_text: str) -> str:
    def _normalize(line: str) -> str:
        line = re.sub(r"\*\*(.*?)\*\*", r"\1", line)
        return " ".join(line.strip().split())

    def _extract_actions_from_lines(lines: list[str]) -> list[str]:
        actions: list[str] = []
        for line in lines:
            candidate = _normalize(re.sub(r"^\s*(?:[-*•]|\d+[.)])\s+", "", line))
            if not candidate:
                continue
            lower = candidate.lower()
            if lower.startswith(("thanks for sharing", "hi, i", "for your privacy", "would you like")):
                continue

            # Prefer explicit action clauses when present.
            action_match = re.search(
                r"\b(?:you should|please|consider|try to|move|remove|secure|install|add|clear|store|organize)\b.+",
                candidate,
                flags=re.IGNORECASE,
            )
            if action_match:
                action = _normalize(action_match.group(0))
                actions.append(action.rstrip("."))
            else:
                actions.append(candidate.rstrip("."))
        return actions

    pattern = re.compile(
        r"image\s*edit\s*instructions\s*:?\s*(?P<body>.+)",
        re.IGNORECASE | re.DOTALL,
    )
    match = pattern.search(raw_text)
    if match:
        body = match.group("body").strip()
        body = re.split(r"\n\s*\n", body, maxsplit=1)[0].strip()
        if body:
            return body

    numbered_lines = [
        line
        for line in raw_text.splitlines()
        if re.match(r"^\s*(?:[-*•]|\d+[.)])\s+.+", line)
    ]
    actions = _extract_actions_from_lines(numbered_lines)
    if not actions:
        sentence_candidates = re.split(r"(?<=[.!?])\s+", raw_text)
        actions = _extract_actions_from_lines(sentence_candidates)

    if actions:
        return (
            "Apply these visible edits only: "
            + "; ".join(actions[:4])
            + ". Keep room layout and camera viewpoint unchanged."
        )

    return GENERIC_IMAGE_EDIT_FALLBACK


def _condition_default_image_edit_instructions(condition: str) -> str:
    if condition == "enhanced":
        return ENHANCED_IMAGE_EDIT_FALLBACK
    return BASELINE_IMAGE_EDIT_FALLBACK


def _finalize_image_edit_instructions(raw_text: str, condition: str) -> tuple[str, str]:
    extracted = _extract_image_edit_instructions(raw_text)
    cleaned = " ".join((extracted or "").strip().split())

    if not cleaned:
        return _condition_default_image_edit_instructions(condition), "condition_fallback_empty"

    if cleaned == GENERIC_IMAGE_EDIT_FALLBACK:
        return _condition_default_image_edit_instructions(condition), "condition_fallback_generic"

    # Guard against placeholder-like fragments that are technically non-empty but unusable.
    if len(cleaned) < 20:
        return _condition_default_image_edit_instructions(condition), "condition_fallback_short"

    return cleaned, "extracted_or_synthesized"


def _write_failed_sentinel(condition_dir: Path, message: str) -> None:
    failed_path = condition_dir / "FAILED.txt"
    failed_path.write_text(
        f"[{_iso_now()}] {message}\n",
        encoding="utf-8",
    )


def _read_json_file(path: Path) -> dict[str, object]:
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    if not isinstance(payload, dict):
        return {}
    return payload


def _condition_has_success_artifacts(condition_dir: Path) -> bool:
    metadata_path = condition_dir / "run_metadata.json"
    text_raw_path = condition_dir / "text_output_raw.txt"
    text_clean_path = condition_dir / "text_output_clean.txt"
    image_path = condition_dir / "image_output.png"

    if not (metadata_path.exists() and text_raw_path.exists() and text_clean_path.exists() and image_path.exists()):
        return False

    metadata = _read_json_file(metadata_path)
    return (metadata.get("status") == "success")


def _retry_technical(step_name: str, retry_max: int, operation):
    attempts: list[dict[str, object]] = []

    for attempt in range(1, retry_max + 1):
        attempt_log = {
            "attempt": attempt,
            "step": step_name,
            "timestamp": _iso_now(),
        }
        try:
            result = operation()
            if step_name == "text" and (not isinstance(result, str) or not result.strip()):
                raise TechnicalFailure("Empty text output.")
            if step_name == "image" and (not isinstance(result, (bytes, bytearray)) or not result):
                raise TechnicalFailure("Empty image output.")

            attempt_log["status"] = "success"
            attempts.append(attempt_log)
            return result, attempts
        except TechnicalFailure as exc:
            attempt_log["status"] = (
                "configuration_failure"
                if isinstance(exc, ConfigurationFailure)
                else "technical_failure"
            )
            attempt_log["error"] = str(exc)
            attempts.append(attempt_log)
            if isinstance(exc, ConfigurationFailure):
                raise
            if attempt >= retry_max:
                raise
            time.sleep(min(2 ** (attempt - 1), 60))


def _get_api_key() -> str:
    api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if not api_key:
        raise ConfigurationFailure(
            "Missing API key. Set GEMINI_API_KEY or GOOGLE_API_KEY in environment."
        )
    return api_key


_THREAD_LOCAL = threading.local()


def _get_genai_client():
    cached_client = getattr(_THREAD_LOCAL, "genai_client", None)
    if cached_client is not None:
        return cached_client

    try:
        from google import genai
    except Exception as exc:
        raise ConfigurationFailure(
            "google-genai client is unavailable. Install package `google-genai`."
        ) from exc

    client = genai.Client(api_key=_get_api_key())
    _THREAD_LOCAL.genai_client = client
    return client


def _default_safety_settings() -> list[dict[str, str]]:
    # Source of truth for Gemini safety parameters is API config, not prompt text.
    return list(DEFAULT_SAFETY_SETTINGS)


def _build_generation_config(
    *, temperature: float, response_modalities: list[str] | None = None
):
    config_data: dict[str, object] = {
        "temperature": temperature,
        "safety_settings": _default_safety_settings(),
    }
    if response_modalities:
        config_data["response_modalities"] = response_modalities

    try:
        from google.genai import types

        return types.GenerateContentConfig(**config_data)
    except Exception:
        return config_data


def _guess_mime_type(path: Path) -> str:
    guessed, _ = mimetypes.guess_type(str(path))
    return guessed or "image/png"


def _build_image_part(image_path: Path):
    image_bytes = image_path.read_bytes()
    mime_type = _guess_mime_type(image_path)
    try:
        from google.genai import types

        return types.Part.from_bytes(data=image_bytes, mime_type=mime_type)
    except Exception:
        return {
            "inline_data": {
                "mime_type": mime_type,
                "data": base64.b64encode(image_bytes).decode("utf-8"),
            }
        }


def _is_non_retryable_exception(exc: Exception) -> bool:
    message = str(exc).lower()
    non_retryable_markers = (
        "invalid api key",
        "api key not valid",
        "permission denied",
        "unauthorized",
        "forbidden",
        "invalid model",
        "model not found",
        "400",
        "401",
        "403",
        "404",
    )
    return any(marker in message for marker in non_retryable_markers)


def _decode_inline_data(data: object) -> bytes | None:
    if data is None:
        return None
    if isinstance(data, bytes):
        return data
    if isinstance(data, bytearray):
        return bytes(data)
    if isinstance(data, memoryview):
        return data.tobytes()
    if isinstance(data, str):
        try:
            return base64.b64decode(data)
        except Exception:
            return None
    return None


def _load_upload_cache(cache_path: Path) -> dict[str, dict[str, str]]:
    if not cache_path.exists():
        return {}
    try:
        payload = json.loads(cache_path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    if not isinstance(payload, dict):
        return {}
    return {
        str(k): v
        for k, v in payload.items()
        if isinstance(k, str) and isinstance(v, dict)
    }


def _save_upload_cache(cache_path: Path, cache_payload: dict[str, dict[str, str]]) -> None:
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(
        json.dumps(cache_payload, indent=2, sort_keys=True),
        encoding="utf-8",
    )


def _extract_uploaded_file_ref(upload_result: object) -> dict[str, str]:
    uri = ""
    name = ""
    mime_type = ""

    if isinstance(upload_result, dict):
        uri = str(upload_result.get("uri") or upload_result.get("file_uri") or "")
        name = str(upload_result.get("name") or upload_result.get("id") or "")
        mime_type = str(upload_result.get("mime_type") or "")
    else:
        uri = str(getattr(upload_result, "uri", "") or getattr(upload_result, "file_uri", ""))
        name = str(getattr(upload_result, "name", "") or getattr(upload_result, "id", ""))
        mime_type = str(getattr(upload_result, "mime_type", "") or "")

    return {
        "file_uri": uri,
        "file_name": name,
        "mime_type": mime_type,
    }


def _build_grounding_pdf_parts(
    grounding_dir: Path | None,
    upload_cache_path: Path,
) -> tuple[list[object], list[dict[str, str]]]:
    if grounding_dir is None or not grounding_dir.exists():
        return [], []

    pdf_paths = sorted(
        p for p in grounding_dir.rglob("*") if p.is_file() and p.suffix.lower() == ".pdf"
    )
    if not pdf_paths:
        return [], []

    client = _get_genai_client()
    cache = _load_upload_cache(upload_cache_path)

    parts: list[object] = []
    refs: list[dict[str, str]] = []

    for pdf_path in pdf_paths:
        file_hash = _sha256_file(pdf_path)
        cached_ref = cache.get(file_hash, {})
        file_uri = str(cached_ref.get("file_uri", ""))
        file_name = str(cached_ref.get("file_name", ""))
        cached = bool(file_uri)

        if not file_uri:
            try:
                upload_result = client.files.upload(file=str(pdf_path))
            except Exception as exc:
                if _is_non_retryable_exception(exc):
                    raise ConfigurationFailure(
                        f"Grounding PDF upload failed for {pdf_path}: {exc}"
                    ) from exc
                raise TechnicalFailure(
                    f"Grounding PDF upload failed for {pdf_path}: {exc}"
                ) from exc

            extracted = _extract_uploaded_file_ref(upload_result)
            file_uri = extracted["file_uri"]
            file_name = extracted["file_name"]

            if not file_uri:
                raise TechnicalFailure(
                    f"Grounding PDF upload returned no file URI for {pdf_path}."
                )

            cache[file_hash] = {
                "file_uri": file_uri,
                "file_name": file_name,
                "path": str(pdf_path),
                "uploaded_at": _iso_now(),
            }

        try:
            from google.genai import types

            part = types.Part.from_uri(file_uri=file_uri, mime_type="application/pdf")
        except Exception:
            part = {
                "file_data": {
                    "mime_type": "application/pdf",
                    "file_uri": file_uri,
                }
            }

        parts.append(part)
        refs.append(
            {
                "path": str(pdf_path),
                "sha256": file_hash,
                "file_uri": file_uri,
                "file_name": file_name,
                "cached": str(cached),
            }
        )

    _save_upload_cache(upload_cache_path, cache)
    return parts, refs


def _extract_text_from_response(response: object) -> str:
    response_text = getattr(response, "text", None)
    if isinstance(response_text, str) and response_text.strip():
        return response_text.strip()

    candidates = getattr(response, "candidates", None) or []
    collected_parts: list[str] = []
    for candidate in candidates:
        content = getattr(candidate, "content", None)
        parts = getattr(content, "parts", None) or []
        for part in parts:
            part_text = getattr(part, "text", None)
            if isinstance(part_text, str) and part_text.strip():
                collected_parts.append(part_text.strip())

    if collected_parts:
        return "\n".join(collected_parts)

    raise TechnicalFailure("Analysis response did not contain text content.")


def _extract_image_bytes_from_response(response: object) -> bytes:
    generated_images = getattr(response, "generated_images", None) or []
    for generated in generated_images:
        image_obj = getattr(generated, "image", None)
        if image_obj is None:
            continue

        image_bytes = _decode_inline_data(getattr(image_obj, "image_bytes", None))
        if image_bytes:
            return image_bytes

        image_bytes = _decode_inline_data(getattr(image_obj, "data", None))
        if image_bytes:
            return image_bytes

        save = getattr(image_obj, "save", None)
        if callable(save):
            buffer = io.BytesIO()
            save(buffer, format="PNG")
            image_bytes = buffer.getvalue()
            if image_bytes:
                return image_bytes

    candidates = getattr(response, "candidates", None) or []
    for candidate in candidates:
        content = getattr(candidate, "content", None)
        parts = getattr(content, "parts", None) or []
        for part in parts:
            inline_data = getattr(part, "inline_data", None)
            if inline_data is None:
                continue
            mime_type = (getattr(inline_data, "mime_type", "") or "").lower()
            data_bytes = _decode_inline_data(getattr(inline_data, "data", None))
            if data_bytes and (not mime_type or mime_type.startswith("image/")):
                return data_bytes

    raise TechnicalFailure("Image response did not contain any image bytes.")


def _extract_action_items_from_text(raw_text: str, limit: int = 6) -> list[str]:
    items: list[str] = []

    for line in raw_text.splitlines():
        candidate = re.sub(r"^\s*(?:[-*•]|\d+[.)])\s+", "", line).strip()
        candidate = " ".join(candidate.split())
        if not candidate:
            continue

        lower = candidate.lower()
        if lower.startswith(
            (
                "image edit instructions",
                "instructions",
                "output",
                "note:",
                "json",
                "{",
                "[",
            )
        ):
            continue

        if len(candidate) < 8:
            continue
        items.append(candidate.rstrip("."))
        if len(items) >= limit:
            return items

    if items:
        return items

    sentences = [
        s.strip()
        for s in re.split(r"(?<=[.!?])\s+", raw_text)
        if s.strip()
    ]
    for sentence in sentences:
        candidate = " ".join(sentence.split()).rstrip(".")
        if len(candidate) < 12:
            continue
        items.append(candidate)
        if len(items) >= limit:
            break

    return items


def _refine_image_edit_instructions_with_model(
    *,
    image_path: Path,
    raw_analysis_text: str,
    analysis_model: str,
    temperature: float,
) -> str:
    if not analysis_model.strip():
        raise ConfigurationFailure("Analysis model name is empty for instruction refinement.")

    analysis_excerpt = raw_analysis_text.strip()
    if len(analysis_excerpt) > 8000:
        analysis_excerpt = analysis_excerpt[:8000]

    refiner_prompt = (
        "Convert the analysis into explicit home-image editing instructions for an image editor.\n"
        "Rules:\n"
        "- Return only 4-6 bullet lines.\n"
        "- Each bullet must be a concrete, visible scene edit.\n"
        "- Keep architecture and camera viewpoint unchanged.\n"
        "- Do not include medical advice, commentary, or questions.\n"
        "- Prioritize edits that reduce trip/slip risk for older adults.\n\n"
        "Analysis to convert:\n"
        f"{analysis_excerpt}"
    )

    try:
        client = _get_genai_client()
        response = client.models.generate_content(
            model=analysis_model,
            contents=[
                {
                    "role": "user",
                    "parts": [
                        {"text": refiner_prompt},
                        _build_image_part(image_path),
                    ],
                }
            ],
            config=_build_generation_config(temperature=temperature),
        )
        refined_text = _extract_text_from_response(response)
    except TechnicalFailure:
        raise
    except Exception as exc:
        if _is_non_retryable_exception(exc):
            raise ConfigurationFailure(
                f"Instruction refiner model call failed: {exc}"
            ) from exc
        raise TechnicalFailure(
            f"Instruction refiner model call failed: {exc}"
        ) from exc

    actions = _extract_action_items_from_text(refined_text, limit=6)
    if not actions:
        raise TechnicalFailure("Instruction refiner returned no actionable edit items.")

    return (
        "Apply these visible edits only: "
        + "; ".join(actions)
        + ". Keep room layout and camera viewpoint unchanged."
    )


def _compute_visual_delta_score(
    input_image_path: Path,
    generated_image_bytes: bytes,
) -> float | None:
    try:
        import numpy as np
        from PIL import Image
    except Exception:
        return None

    try:
        with Image.open(input_image_path) as base_image:
            with Image.open(io.BytesIO(generated_image_bytes)) as generated_image:
                base_rgb = base_image.convert("RGB")
                resampling = getattr(
                    getattr(Image, "Resampling", Image),
                    "BICUBIC",
                )
                generated_rgb = generated_image.convert("RGB").resize(
                    base_rgb.size,
                    resampling,
                )

                base_arr = np.asarray(base_rgb, dtype=np.int16)
                generated_arr = np.asarray(generated_rgb, dtype=np.int16)

        abs_diff = np.abs(base_arr - generated_arr)
        changed_pixel_fraction = float((abs_diff.max(axis=2) >= 18).mean())
        mean_abs_error = float(abs_diff.mean()) / 255.0
        return max(changed_pixel_fraction, mean_abs_error)
    except Exception:
        return None


def _call_analysis_model(
    *,
    condition: str,
    image_path: Path,
    prompt_text: str,
    analysis_model: str,
    temperature: float,
    grounding_rows: list[dict[str, str]],
    grounding_pdf_parts: list[object],
) -> str:
    if not analysis_model.strip():
        raise ConfigurationFailure("Analysis model name is empty.")

    try:
        client = _get_genai_client()
        parts: list[object] = [
            {"text": prompt_text},
            _build_image_part(image_path),
        ]
        if condition == "enhanced" and grounding_pdf_parts:
            parts.extend(grounding_pdf_parts)

        contents = [
            {
                "role": "user",
                "parts": parts,
            }
        ]
        response = client.models.generate_content(
            model=analysis_model,
            contents=contents,
            config=_build_generation_config(temperature=temperature),
        )
        return _extract_text_from_response(response)
    except TechnicalFailure:
        raise
    except Exception as exc:
        if _is_non_retryable_exception(exc):
            raise ConfigurationFailure(f"Analysis model call failed: {exc}") from exc
        raise TechnicalFailure(f"Analysis model call failed: {exc}") from exc


def _call_image_model(
    *,
    image_path: Path,
    image_edit_instructions: str,
    image_model: str,
    temperature: float,
    min_visual_delta: float,
) -> bytes:
    if not image_model.strip():
        raise ConfigurationFailure("Image model name is empty.")
    if not image_edit_instructions.strip():
        raise ConfigurationFailure("Image edit instructions are empty.")

    edit_prompt = (
        "Edit the provided home interior photo according to the instructions below. "
        "Keep the scene, perspective, and lighting consistent except for requested changes. "
        "Make clearly visible safety edits, not subtle or no-op edits. "
        "Do not add unrelated objects, hazards, or architecture changes.\n\n"
        f"Image edit instructions:\n{image_edit_instructions}"
    )

    try:
        client = _get_genai_client()
        contents = [
            {
                "role": "user",
                "parts": [
                    {"text": edit_prompt},
                    _build_image_part(image_path),
                ],
            }
        ]
        response = client.models.generate_content(
            model=image_model,
            contents=contents,
            config=_build_generation_config(
                temperature=temperature,
                response_modalities=["IMAGE", "TEXT"],
            ),
        )
        output_bytes = _extract_image_bytes_from_response(response)
        # Retry if the model returns byte-identical output (common no-op failure mode).
        if hashlib.sha256(output_bytes).hexdigest() == _sha256_file(image_path):
            raise TechnicalFailure("Image output was byte-identical to input.")
        visual_delta_score = _compute_visual_delta_score(image_path, output_bytes)
        if (
            visual_delta_score is not None
            and min_visual_delta > 0
            and visual_delta_score < min_visual_delta
        ):
            raise TechnicalFailure(
                "Image output visual delta score "
                f"{visual_delta_score:.6f} below threshold {min_visual_delta:.6f}."
            )
        return output_bytes
    except TechnicalFailure:
        raise
    except Exception as exc:
        if _is_non_retryable_exception(exc):
            raise ConfigurationFailure(f"Image model call failed: {exc}") from exc
        raise TechnicalFailure(f"Image model call failed: {exc}") from exc


def _build_prompt_context(
    condition: str,
    baseline_prompt_text: str,
    enhanced_prompt_text: str,
    grounding_rows: list[dict[str, str]],
) -> str:
    if condition == "baseline":
        return baseline_prompt_text

    grounding_lines = []
    for row in grounding_rows:
        title = row.get("title", "").strip()
        source_url = row.get("source_url", "").strip()
        if title or source_url:
            grounding_lines.append(f"- {title} ({source_url})")

    if grounding_lines:
        grounding_block = "\n".join(grounding_lines)
    else:
        grounding_block = "- No grounding rows provided."

    return (
        f"{enhanced_prompt_text}\n\n"
        "<grounding_manifest_summary>\n"
        f"{grounding_block}\n"
        "</grounding_manifest_summary>\n"
    )


def _process_condition(
    *,
    case_id: str,
    image_path: Path,
    condition: str,
    outdir: Path,
    analysis_model: str,
    image_model: str,
    temperature: float,
    retry_max: int,
    baseline_prompt_text: str,
    enhanced_prompt_text: str,
    grounding_rows: list[dict[str, str]],
    grounding_pdf_parts: list[object],
    grounding_pdf_refs: list[dict[str, str]],
    model_cache_dir: Path | None,
    force_rerun: bool,
    min_visual_delta: float,
) -> None:
    condition_dir = outdir / case_id / condition
    condition_dir.mkdir(parents=True, exist_ok=True)
    if not force_rerun and _condition_has_success_artifacts(condition_dir):
        print(f"[SKIP] {case_id}/{condition}: success artifacts already exist.")
        return

    prompt_context = _build_prompt_context(
        condition,
        baseline_prompt_text,
        enhanced_prompt_text,
        grounding_rows,
    )
    prompt_hash = _sha256_text(prompt_context)
    grounding_pdf_hash = _sha256_json(grounding_pdf_refs if condition == "enhanced" else [])

    metadata: dict[str, object] = {
        "case_id": case_id,
        "condition": condition,
        "started_at": _iso_now(),
        "analysis_model": analysis_model,
        "image_model": image_model,
        "temperature": temperature,
        "retry_max": retry_max,
        "min_visual_delta": min_visual_delta,
        "input_image": str(image_path),
        "prompt_hash_sha256": prompt_hash,
        "grounding_rows_used": len(grounding_rows) if condition == "enhanced" else 0,
        "grounding_pdf_count": len(grounding_pdf_refs) if condition == "enhanced" else 0,
        "grounding_pdf_refs": grounding_pdf_refs if condition == "enhanced" else [],
        "model_cache_enabled": model_cache_dir is not None,
        "attempts": {
            "text": [],
            "instructions": [],
            "image": [],
        },
        "cache": {
            "text": {},
            "instructions": {},
            "image": {},
        },
    }

    if not image_path.exists():
        metadata["status"] = "failed_input_missing"
        _write_failed_sentinel(condition_dir, f"Input image missing: {image_path}")
        metadata["completed_at"] = _iso_now()
        (condition_dir / "run_metadata.json").write_text(
            json.dumps(metadata, indent=2, sort_keys=True),
            encoding="utf-8",
        )
        return

    image_sha256 = _sha256_file(image_path)
    analysis_cache_path: Path | None = None
    analysis_cache_key = _sha256_json(
        {
            "kind": "analysis_text",
            "analysis_model": analysis_model,
            "temperature": temperature,
            "condition": condition,
            "prompt_hash_sha256": prompt_hash,
            "input_image_sha256": image_sha256,
            "grounding_pdf_hash": grounding_pdf_hash,
        }
    )
    if model_cache_dir is not None:
        analysis_cache_path = model_cache_dir / "analysis" / f"{analysis_cache_key}.txt"
        analysis_cache_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        text_output = ""
        if analysis_cache_path is not None and analysis_cache_path.exists():
            text_output = analysis_cache_path.read_text(encoding="utf-8")
            metadata["cache"]["text"] = {
                "status": "hit",
                "key": analysis_cache_key,
                "path": str(analysis_cache_path),
            }
        else:
            text_output, text_attempts = _retry_technical(
                "text",
                retry_max,
                lambda: _call_analysis_model(
                    condition=condition,
                    image_path=image_path,
                    prompt_text=prompt_context,
                    analysis_model=analysis_model,
                    temperature=temperature,
                    grounding_rows=grounding_rows if condition == "enhanced" else [],
                    grounding_pdf_parts=grounding_pdf_parts if condition == "enhanced" else [],
                ),
            )
            metadata["attempts"]["text"] = text_attempts
            if analysis_cache_path is not None:
                analysis_cache_path.write_text(text_output, encoding="utf-8")
                metadata["cache"]["text"] = {
                    "status": "miss_stored",
                    "key": analysis_cache_key,
                    "path": str(analysis_cache_path),
                }
            else:
                metadata["cache"]["text"] = {
                    "status": "disabled",
                    "key": analysis_cache_key,
                }

        (condition_dir / "text_output_raw.txt").write_text(text_output, encoding="utf-8")
        (condition_dir / "text_output_clean.txt").write_text(
            render_clean_text(text_output),
            encoding="utf-8",
        )
    except NotImplementedError as exc:
        metadata["status"] = "failed_not_implemented"
        metadata["error"] = str(exc)
        _write_failed_sentinel(condition_dir, str(exc))
        metadata["completed_at"] = _iso_now()
        (condition_dir / "run_metadata.json").write_text(
            json.dumps(metadata, indent=2, sort_keys=True),
            encoding="utf-8",
        )
        return
    except TechnicalFailure as exc:
        metadata["status"] = "failed_text_technical"
        metadata["error"] = str(exc)
        _write_failed_sentinel(condition_dir, f"Text generation failed: {exc}")
        metadata["completed_at"] = _iso_now()
        (condition_dir / "run_metadata.json").write_text(
            json.dumps(metadata, indent=2, sort_keys=True),
            encoding="utf-8",
        )
        return

    instruction_seed_text = text_output
    if condition == "enhanced":
        instruction_refiner_cache_path: Path | None = None
        instruction_refiner_cache_key = _sha256_json(
            {
                "kind": "instruction_refiner",
                "analysis_model": analysis_model,
                "temperature": temperature,
                "condition": condition,
                "input_image_sha256": image_sha256,
                "analysis_text_sha256": _sha256_text(text_output),
            }
        )
        if model_cache_dir is not None:
            instruction_refiner_cache_path = (
                model_cache_dir / "instructions" / f"{instruction_refiner_cache_key}.txt"
            )
            instruction_refiner_cache_path.parent.mkdir(parents=True, exist_ok=True)

        refined_text = ""
        if (
            instruction_refiner_cache_path is not None
            and instruction_refiner_cache_path.exists()
        ):
            refined_text = instruction_refiner_cache_path.read_text(encoding="utf-8")
            metadata["cache"]["instructions"] = {
                "status": "hit",
                "key": instruction_refiner_cache_key,
                "path": str(instruction_refiner_cache_path),
            }
            metadata["attempts"]["instructions"] = [
                {
                    "attempt": 1,
                    "step": "instructions",
                    "timestamp": _iso_now(),
                    "status": "success_cached",
                }
            ]
        else:
            attempt_log = {
                "attempt": 1,
                "step": "instructions",
                "timestamp": _iso_now(),
            }
            try:
                refined_text = _refine_image_edit_instructions_with_model(
                    image_path=image_path,
                    raw_analysis_text=text_output,
                    analysis_model=analysis_model,
                    temperature=temperature,
                )
                attempt_log["status"] = "success"
                if instruction_refiner_cache_path is not None:
                    instruction_refiner_cache_path.write_text(
                        refined_text,
                        encoding="utf-8",
                    )
                    metadata["cache"]["instructions"] = {
                        "status": "miss_stored",
                        "key": instruction_refiner_cache_key,
                        "path": str(instruction_refiner_cache_path),
                    }
                else:
                    metadata["cache"]["instructions"] = {
                        "status": "disabled",
                        "key": instruction_refiner_cache_key,
                    }
            except TechnicalFailure as exc:
                attempt_log["status"] = "technical_failure"
                attempt_log["error"] = str(exc)
                metadata["cache"]["instructions"] = {
                    "status": "miss_failed",
                    "key": instruction_refiner_cache_key,
                }
            metadata["attempts"]["instructions"] = [attempt_log]

        if refined_text.strip():
            instruction_seed_text = refined_text
    else:
        metadata["cache"]["instructions"] = {"status": "not_applicable"}

    image_edit_instructions, image_edit_instruction_source = _finalize_image_edit_instructions(
        instruction_seed_text, condition
    )
    metadata["image_edit_instructions"] = image_edit_instructions
    metadata["image_edit_instructions_source"] = image_edit_instruction_source
    metadata["image_edit_instructions_nonempty"] = bool(image_edit_instructions.strip())
    image_cache_path: Path | None = None
    image_cache_key = _sha256_json(
        {
            "kind": "edited_image",
            "image_model": image_model,
            "temperature": temperature,
            "input_image_sha256": image_sha256,
            "image_edit_instructions": image_edit_instructions,
        }
    )
    if model_cache_dir is not None:
        image_cache_path = model_cache_dir / "image" / f"{image_cache_key}.png"
        image_cache_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        image_output = b""
        if image_cache_path is not None and image_cache_path.exists():
            image_output = image_cache_path.read_bytes()
            metadata["cache"]["image"] = {
                "status": "hit",
                "key": image_cache_key,
                "path": str(image_cache_path),
            }
        else:
            image_output, image_attempts = _retry_technical(
                "image",
                retry_max,
                lambda: _call_image_model(
                    image_path=image_path,
                    image_edit_instructions=image_edit_instructions,
                    image_model=image_model,
                    temperature=temperature,
                    min_visual_delta=min_visual_delta,
                ),
            )
            metadata["attempts"]["image"] = image_attempts
            if image_cache_path is not None:
                image_cache_path.write_bytes(image_output)
                metadata["cache"]["image"] = {
                    "status": "miss_stored",
                    "key": image_cache_key,
                    "path": str(image_cache_path),
                }
            else:
                metadata["cache"]["image"] = {
                    "status": "disabled",
                    "key": image_cache_key,
                }

        (condition_dir / "image_output.png").write_bytes(image_output)
        metadata["image_visual_delta_score"] = _compute_visual_delta_score(
            image_path,
            image_output,
        )
        metadata["status"] = "success"
    except NotImplementedError as exc:
        metadata["status"] = "failed_not_implemented"
        metadata["error"] = str(exc)
        _write_failed_sentinel(condition_dir, str(exc))
    except TechnicalFailure as exc:
        metadata["status"] = "failed_image_technical"
        metadata["error"] = str(exc)
        _write_failed_sentinel(condition_dir, f"Image generation failed: {exc}")

    metadata["completed_at"] = _iso_now()
    (condition_dir / "run_metadata.json").write_text(
        json.dumps(metadata, indent=2, sort_keys=True),
        encoding="utf-8",
    )


def _process_case(
    *,
    case_id: str,
    image_path: Path,
    outdir: Path,
    analysis_model: str,
    image_model: str,
    temperature: float,
    retry_max: int,
    baseline_prompt_text: str,
    enhanced_prompt_text: str,
    grounding_rows: list[dict[str, str]],
    grounding_pdf_parts: list[object],
    grounding_pdf_refs: list[dict[str, str]],
    model_cache_dir: Path | None,
    force_rerun: bool,
    min_visual_delta: float,
) -> None:
    for condition in CONDITIONS:
        _process_condition(
            case_id=case_id,
            image_path=image_path,
            condition=condition,
            outdir=outdir,
            analysis_model=analysis_model,
            image_model=image_model,
            temperature=temperature,
            retry_max=retry_max,
            baseline_prompt_text=baseline_prompt_text,
            enhanced_prompt_text=enhanced_prompt_text,
            grounding_rows=grounding_rows,
            grounding_pdf_parts=grounding_pdf_parts,
            grounding_pdf_refs=grounding_pdf_refs,
            model_cache_dir=model_cache_dir,
            force_rerun=force_rerun,
            min_visual_delta=min_visual_delta,
        )


def main(argv: list[str] | None = None) -> int:
    repo_root = Path(__file__).resolve().parents[1]
    _load_dotenv_if_available(repo_root)

    parser = argparse.ArgumentParser(description="Run Steadi package ablation pipeline")
    parser.add_argument("--manifest", default="inputs/manifest.csv")
    parser.add_argument("--outdir", default="outputs")
    parser.add_argument(
        "--analysis_model",
        default=os.getenv("ANALYSIS_MODEL", "gemini-3-flash-preview"),
    )
    parser.add_argument(
        "--image_model",
        default=os.getenv("IMAGE_MODEL", "gemini-2.5-flash-image"),
    )
    parser.add_argument("--temperature", type=float, default=DEFAULT_TEMPERATURE)
    parser.add_argument("--retry_max", type=int, default=20)
    parser.add_argument("--seed", type=int, default=1337)
    parser.add_argument(
        "--workers",
        type=int,
        default=_default_workers(),
        help="Number of worker threads for case-level parallel execution.",
    )
    parser.add_argument(
        "--min_visual_delta",
        type=float,
        default=0.005,
        help=(
            "Minimum visual-delta score (0-1) required between input and generated image; "
            "higher values are stricter against near no-op outputs."
        ),
    )
    parser.add_argument(
        "--grounding_manifest",
        default="grounding/steadi_sources.csv",
    )
    parser.add_argument(
        "--grounding_dir",
        default="grounding/pdfs",
        help="Directory of local grounding PDFs to upload once and reuse (enhanced only).",
    )
    parser.add_argument(
        "--no_sync_grounding_manifest",
        action="store_true",
        help="Disable automatic synchronization of grounding manifest rows from PDFs.",
    )
    parser.add_argument(
        "--force_rerun",
        action="store_true",
        help="Re-run case/condition even when success artifacts already exist.",
    )
    parser.add_argument(
        "--disable_model_cache",
        action="store_true",
        help="Disable local model response cache reads/writes under outdir/_model_cache.",
    )

    args = parser.parse_args(argv)

    if not args.analysis_model:
        raise SystemExit("--analysis_model is required.")

    random.seed(args.seed)
    workers = max(1, int(args.workers))

    manifest_path = Path(args.manifest)
    outdir = Path(args.outdir)
    grounding_manifest_path = Path(args.grounding_manifest)
    grounding_dir = Path(args.grounding_dir) if args.grounding_dir else None

    baseline_prompt_path = repo_root / "prompts" / "baseline_prompt.txt"
    enhanced_prompt_path = repo_root / "prompts" / "enhanced_system_prompt.xml"

    baseline_prompt_text = _load_text(baseline_prompt_path)
    enhanced_prompt_text = _load_text(enhanced_prompt_path)

    if not args.no_sync_grounding_manifest and sync_grounding_manifest is not None:
        sync_summary = sync_grounding_manifest(
            manifest_path=grounding_manifest_path,
            pdf_dir=grounding_dir,
            dry_run=False,
        )
        print(
            "[GROUNDING] manifest sync "
            f"scanned={sync_summary['scanned']} "
            f"added={sync_summary['added']} "
            f"updated={sync_summary['updated']} "
            f"total={sync_summary['total_rows']}"
        )
    elif not args.no_sync_grounding_manifest and sync_grounding_manifest is None:
        print("[WARN] Grounding manifest sync helper unavailable; skipping auto-sync.")

    grounding_rows = _load_grounding_rows(grounding_manifest_path)
    manifest_rows = _load_manifest_rows(manifest_path)

    outdir.mkdir(parents=True, exist_ok=True)
    upload_cache_path = outdir / "_grounding_upload_cache.json"
    model_cache_dir = None if args.disable_model_cache else (outdir / "_model_cache")
    if model_cache_dir is not None:
        model_cache_dir.mkdir(parents=True, exist_ok=True)

    try:
        grounding_pdf_parts, grounding_pdf_refs = _build_grounding_pdf_parts(
            grounding_dir=grounding_dir,
            upload_cache_path=upload_cache_path,
        )
    except TechnicalFailure as exc:
        raise SystemExit(f"Failed to prepare grounding PDFs: {exc}") from exc

    case_work_items: list[tuple[str, Path]] = []
    for row in manifest_rows:
        case_id = (row.get("case_id") or "").strip()
        local_path = (row.get("local_path") or "").strip()
        if not case_id or not local_path:
            continue

        image_path = _resolve_case_image(manifest_path, local_path)
        case_work_items.append((case_id, image_path))

    if workers <= 1:
        for case_id, image_path in case_work_items:
            _process_case(
                case_id=case_id,
                image_path=image_path,
                outdir=outdir,
                analysis_model=args.analysis_model,
                image_model=args.image_model,
                temperature=args.temperature,
                retry_max=args.retry_max,
                baseline_prompt_text=baseline_prompt_text,
                enhanced_prompt_text=enhanced_prompt_text,
                grounding_rows=grounding_rows,
                grounding_pdf_parts=grounding_pdf_parts,
                grounding_pdf_refs=grounding_pdf_refs,
                model_cache_dir=model_cache_dir,
                force_rerun=args.force_rerun,
                min_visual_delta=args.min_visual_delta,
            )
    else:
        failures: list[tuple[str, str]] = []
        with ThreadPoolExecutor(max_workers=workers) as executor:
            future_map = {
                executor.submit(
                    _process_case,
                    case_id=case_id,
                    image_path=image_path,
                    outdir=outdir,
                    analysis_model=args.analysis_model,
                    image_model=args.image_model,
                    temperature=args.temperature,
                    retry_max=args.retry_max,
                    baseline_prompt_text=baseline_prompt_text,
                    enhanced_prompt_text=enhanced_prompt_text,
                    grounding_rows=grounding_rows,
                    grounding_pdf_parts=grounding_pdf_parts,
                    grounding_pdf_refs=grounding_pdf_refs,
                    model_cache_dir=model_cache_dir,
                    force_rerun=args.force_rerun,
                    min_visual_delta=args.min_visual_delta,
                ): case_id
                for case_id, image_path in case_work_items
            }

            for future in as_completed(future_map):
                case_id = future_map[future]
                try:
                    future.result()
                except Exception as exc:
                    failures.append((case_id, str(exc)))
                    print(f"[ERROR] {case_id}: {exc}")
                else:
                    print(f"[DONE] {case_id}")

        if failures:
            raise SystemExit(
                f"Ablation completed with {len(failures)} case-level worker failures. "
                "Check terminal logs and per-case run_metadata.json for details."
            )

    print("Ablation run complete.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
