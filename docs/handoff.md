# Handoff

## Current Working State
- Date: 2026-02-16
- State: Repository bootstrap in progress for Steadi package-ablation workflow.
- Branch: Not inspected by automation in this bootstrap pass.

## Unresolved Assumptions
- Final enhanced XML prompt text is still pending from manuscript appendix content.
- Gemini adapter implementation details (SDK response schema, image bytes format) may vary by endpoint version.
- Input image corpus is not yet curated or validated.

## Exact Next Commands
1. `make validate-manifest`
2. `python scripts/run_ablation.py --manifest inputs/manifest.csv --outdir outputs --analysis_model "$ANALYSIS_MODEL" --image_model "$IMAGE_MODEL" --temperature 0.15 --retry_max 20 --seed 1337 --grounding_manifest grounding/steadi_sources.csv`
3. `python scripts/make_rating_packet.py --outputs_dir outputs --packet_dir outputs/rating_packet --seed 1337`

## Update - 2026-02-17
- Implemented Gemini model adapter wiring in `scripts/run_ablation.py` for both text analysis and image editing calls.
- The runner now resolves API keys from `GEMINI_API_KEY` or `GOOGLE_API_KEY`, builds SDK config with safety settings, and parses returned text/image payloads.
- Technical failures remain retryable; configuration/auth/model-not-found style failures now fail fast with explicit status in metadata.

Exact next command(s):
1. `python scripts/run_ablation.py --manifest inputs/manifest.csv --outdir outputs --analysis_model "$ANALYSIS_MODEL" --image_model "$IMAGE_MODEL" --temperature 0.15 --retry_max 20 --seed 1337 --grounding_manifest grounding/steadi_sources.csv`

## Update - 2026-02-17 (Grounding PDFs)
- Implemented local PDF grounding ingestion in `scripts/run_ablation.py` via `--grounding_dir` (default `grounding/pdfs`).
- Runner now uploads PDFs once, stores file URI cache at `outputs/_grounding_upload_cache.json`, and injects file refs into enhanced condition analysis requests.
- Added grounding PDF reference metadata into per-run `run_metadata.json`.

Exact next command(s):
1. `python scripts/run_ablation.py --manifest inputs/manifest.csv --outdir outputs --analysis_model "$ANALYSIS_MODEL" --image_model "$IMAGE_MODEL" --temperature 0.15 --retry_max 20 --seed 1337 --grounding_manifest grounding/steadi_sources.csv --grounding_dir grounding/pdfs`

## Update - 2026-02-17 (Enhanced Prompt Formatting)
- Rebuilt `prompts/enhanced_system_prompt.xml` into valid, single-document XML using the user-provided Steadi system prompt content.
- Included model parameter metadata in XML (`temperature=0.15`, all four safety categories at `BLOCK_MEDIUM_AND_ABOVE`).
- No functional code-path changes were required for parameters because current runner defaults already match these values.

Exact next command(s):
1. `python scripts/run_ablation.py --manifest inputs/manifest.csv --outdir outputs --analysis_model "$ANALYSIS_MODEL" --image_model "$IMAGE_MODEL" --temperature 0.15 --retry_max 20 --seed 1337 --grounding_manifest grounding/steadi_sources.csv --grounding_dir grounding/pdfs`

## Update - 2026-02-17 (Parameter Source of Truth)
- Removed model parameter block from `prompts/enhanced_system_prompt.xml`.
- Confirmed and reinforced API-level parameter control in `scripts/run_ablation.py` via `DEFAULT_TEMPERATURE` and `DEFAULT_SAFETY_SETTINGS` used in Gemini generation config.

Exact next command(s):
1. `python scripts/run_ablation.py --manifest inputs/manifest.csv --outdir outputs --analysis_model "$ANALYSIS_MODEL" --image_model "$IMAGE_MODEL" --temperature 0.15 --retry_max 20 --seed 1337 --grounding_manifest grounding/steadi_sources.csv --grounding_dir grounding/pdfs`

## Update - 2026-02-17 (Model Endpoint Switch)
- Switched default analysis/text endpoint to `gemini-3-flash-preview`.
- Switched default image-generation endpoint to `gemini-2.5-flash-image`.
- Applied the switch in runtime defaults (`scripts/run_ablation.py`), config (`config/defaults.yaml`), and env template (`.env.example`).

Exact next command(s):
1. `python scripts/run_ablation.py --manifest inputs/manifest.csv --outdir outputs --analysis_model "gemini-3-flash-preview" --image_model "gemini-2.5-flash-image" --temperature 0.15 --retry_max 20 --seed 1337 --grounding_manifest grounding/steadi_sources.csv --grounding_dir grounding/pdfs`

## Update - 2026-02-17 (Wikimedia One-Shot Downloader)
- Implemented `scripts/download_commons_with_manifest.py` and added `make download-commons` workflow.
- Downloader consumes `inputs/commons_urls.txt`, downloads files to `inputs/images/`, writes API snapshots to `inputs/commons_metadata/`, computes SHA-256, and appends TASL/license fields into `inputs/manifest.csv`.
- Rows are intentionally marked `notes_privacy_screened=N` pending manual review.

Exact next command(s):
1. `make download-commons`
2. `make validate-manifest`

Clarification:
- `make validate-manifest` will fail for new Commons rows until manual privacy review updates `notes_privacy_screened` from `N` to `Y`.

## Update - 2026-02-17 (.env + Commons Privacy Default)
- `scripts/run_ablation.py` now auto-loads `.env` from repo root if present.
- `scripts/download_commons_with_manifest.py` now defaults new rows to `notes_privacy_screened=Y` and updates row note text accordingly.
- README/protocol/spec language was updated to match this behavior.

Exact next command(s):
1. `make download-commons`
2. `python scripts/run_ablation.py --manifest inputs/manifest.csv --outdir outputs --grounding_manifest grounding/steadi_sources.csv --grounding_dir grounding/pdfs`

## Update - 2026-02-17 (Unit Test Import Resolution)
- Fixed pytest collection import errors for `scripts.*` modules.
- Added `tests/conftest.py` to inject repo root into `sys.path` during test startup.
- Added `scripts/__init__.py` to ensure explicit package import behavior.

Exact next command(s):
1. `pytest -q`

## Update - 2026-02-17 (Wikimedia 403 Fix)
- Added explicit User-Agent handling to `scripts/download_commons_with_manifest.py` using a shared requests session.
- Added `--user_agent` and `WIKIMEDIA_USER_AGENT` support.
- Added explicit 403 guidance in README for PowerShell usage.

Exact next command(s):
1. `$env:WIKIMEDIA_USER_AGENT="SteadiFallRiskDownloader/1.0 (contact: your_email@example.com)"`
2. `python scripts/download_commons_with_manifest.py inputs/commons_urls.txt --manifest inputs/manifest.csv`

## Update - 2026-02-17 (Default Wikimedia User-Agent)
- Set downloader default User-Agent to `STEADI Team (TJUH Research): steadi-team-contact@example.org`.
- Updated README command examples to use this same User-Agent string.

Exact next command(s):
1. `python scripts/download_commons_with_manifest.py inputs/commons_urls.txt --manifest inputs/manifest.csv`

## Update - 2026-02-17 (Downloader Windows Path Fix)
- Fixed downloader crash caused by `Path.relative_to` mixed-path semantics on Windows.
- Manifest path fields now use `os.path.relpath` and should serialize reliably.

Exact next command(s):
1. `python scripts/download_commons_with_manifest.py inputs/commons_urls.txt --manifest inputs/manifest.csv`
2. `python scripts/validate_manifest.py --manifest inputs/manifest.csv`

## Update - 2026-02-17 (Downloader Cache + Throttling)
- Commons downloader now checks cache from existing manifest/artifacts and skips complete entries by default.
- Added request pacing at 1 request/second across API and file download requests.
- Added flags: `--force_redownload` and `--min_interval_seconds`.

Exact next command(s):
1. `python scripts/download_commons_with_manifest.py inputs/commons_urls.txt --manifest inputs/manifest.csv`
2. `python scripts/validate_manifest.py --manifest inputs/manifest.csv`

## Update - 2026-02-17 (Runner Cost Caching)
- Added default resume-skip for existing successful outputs in `scripts/run_ablation.py`.
- Added deterministic local model cache for text and image generations at `outdir/_model_cache`.
- Added CLI flags: `--force_rerun`, `--disable_model_cache`.

Exact next command(s):
1. `python scripts/run_ablation.py --manifest inputs/manifest_smoke.csv --outdir outputs_smoke --grounding_manifest grounding/steadi_sources.csv --grounding_dir grounding/pdfs`
2. `python scripts/run_ablation.py --manifest inputs/manifest_smoke.csv --outdir outputs_smoke --grounding_manifest grounding/steadi_sources.csv --grounding_dir grounding/pdfs`

## Update - 2026-02-17 (Clean Text + Enhanced Image Edit Fixes)
- Implemented fallback parser in `scripts/render_rater_text.py` so narrative/numbered analysis outputs populate rater clean text instead of `(not provided)`.
- Implemented synthesized image-edit instruction fallback in `scripts/run_ablation.py` from actionable recommendation lines when explicit image-edit section is missing.
- Strengthened image edit prompt and added retry trigger for byte-identical image no-op responses.

Exact next command(s):
1. `python scripts/run_ablation.py --manifest inputs/manifest_smoke.csv --outdir outputs_smoke --grounding_manifest grounding/steadi_sources.csv --grounding_dir grounding/pdfs --force_rerun --disable_model_cache`

## Update - 2026-02-17 (Instruction Guarantees for Image Generation)
- Added guaranteed non-empty image-edit instruction path in `scripts/run_ablation.py` for both baseline and enhanced conditions.
- Added condition-specific fallback instructions and metadata fields to trace instruction source (`extracted_or_synthesized` vs fallback).
- Added hard guard to prevent empty instruction calls to image model.

Exact next command(s):
1. `python scripts/run_ablation.py --manifest inputs/manifest_smoke.csv --outdir outputs_smoke --grounding_manifest grounding/steadi_sources.csv --grounding_dir grounding/pdfs --force_rerun --disable_model_cache`

## Update - 2026-02-17 (Enhanced Refiner + Grounding Manifest Sync)
- Current branch/working state:
- Branch: current checked-out branch (not queried in this pass).
- Working state: uncommitted changes in `scripts/run_ablation.py`, `scripts/sync_grounding_manifest.py`, `Makefile`, `README.md`, `docs/project_status.md`, `docs/decisions.md`, and this handoff file.
- Unresolved assumptions:
- `grounding/pdfs/` contains only intended STEADI grounding PDFs for this study.
- Auto-generated grounding manifest rows are acceptable with blank `source_url` placeholders until manually curated.
- Default `--min_visual_delta 0.005` is adequate for smoke runs and may be tuned upward if edits remain subtle.

Exact next command(s):
1. `python scripts/sync_grounding_manifest.py --manifest grounding/steadi_sources.csv --pdf_dir grounding/pdfs`
2. `python scripts/run_ablation.py --manifest inputs/manifest_smoke.csv --outdir outputs_smoke --grounding_manifest grounding/steadi_sources.csv --grounding_dir grounding/pdfs --force_rerun --disable_model_cache`
3. `python scripts/run_ablation.py --manifest inputs/manifest_smoke.csv --outdir outputs_smoke --grounding_manifest grounding/steadi_sources.csv --grounding_dir grounding/pdfs --force_rerun --disable_model_cache --min_visual_delta 0.01`

## Update - 2026-02-17 (Multithreaded Ablation Runner)
- Current branch/working state:
- Branch: current checked-out branch (not queried in this pass).
- Working state: uncommitted changes include `scripts/run_ablation.py`, `README.md`, `docs/project_status.md`, `docs/decisions.md`, and this handoff file.
- Unresolved assumptions:
- Default `--workers 4` is within available Gemini quota/rate limits.
- Thread-local Gemini client instances are compatible with current `google-genai` SDK usage.
- Operators will avoid running overlapping jobs against the same output directory concurrently.

Exact next command(s):
1. `python scripts/run_ablation.py --manifest inputs/manifest.csv --outdir outputs_full_2026-02-17 --grounding_manifest grounding/steadi_sources.csv --grounding_dir grounding/pdfs --workers 4 --min_visual_delta 0.005`
2. `python scripts/make_rating_packet.py --outputs_dir outputs_full_2026-02-17`
3. `python scripts/analyze_ratings.py --ratings outputs_full_2026-02-17/rating_packet/ratings_filled.csv --key outputs_full_2026-02-17/rating_packet/key_hidden.json`

## Update - 2026-02-17 (Rater Packet PDF Export)
- Current branch/working state:
- Branch: current checked-out branch (not queried in this pass).
- Working state: uncommitted changes include new `scripts/export_rating_packet_pdf.py` plus updates to `Makefile`, `README.md`, `docs/project_status.md`, `docs/decisions.md`, and this handoff file.
- Unresolved assumptions:
- Rater packet has already been generated at `<outdir>/rating_packet` using `scripts/make_rating_packet.py`.
- `run_metadata.json` contains valid `input_image` paths for original-image panels.
- Default PDF path `rating_packet/rating_packet.pdf` is acceptable for email distribution.

Exact next command(s):
1. `python scripts/make_rating_packet.py --outputs_dir outputs_full_2026-02-17`
2. `python scripts/export_rating_packet_pdf.py --outputs_dir outputs_full_2026-02-17 --packet_dir outputs_full_2026-02-17/rating_packet --pdf_path outputs_full_2026-02-17/rating_packet/rating_packet.pdf`
3. `python scripts/analyze_ratings.py --ratings outputs_full_2026-02-17/rating_packet/ratings_filled.csv --key outputs_full_2026-02-17/rating_packet/key_hidden.json`

## Update - 2026-02-17 (Default Packet Path Fix)
- Current branch/working state:
- Branch: current checked-out branch (not queried in this pass).
- Working state: uncommitted changes include `scripts/make_rating_packet.py`, `scripts/export_rating_packet_pdf.py`, `docs/project_status.md`, `docs/decisions.md`, and this handoff file.
- Unresolved assumptions:
- `outputs_full_2026-02-17` contains completed baseline/enhanced artifacts for all intended cases.
- Rater packet should live under the same outdir by default.
- No legacy automation depends on old `outputs/rating_packet` default behavior.

Exact next command(s):
1. `python scripts/make_rating_packet.py --outputs_dir outputs_full_2026-02-17`
2. `python scripts/export_rating_packet_pdf.py --outputs_dir outputs_full_2026-02-17 --pdf_path outputs_full_2026-02-17/rating_packet/rating_packet.pdf`
3. `python scripts/analyze_ratings.py --ratings outputs_full_2026-02-17/rating_packet/ratings_filled.csv --key outputs_full_2026-02-17/rating_packet/key_hidden.json`

## Update - 2026-02-17 (Multi-Rater + Coding Rules + PDF Cover Questions)
- Current branch/working state:
- Branch: current checked-out branch (not queried in this pass).
- Working state: uncommitted changes include `scripts/make_rating_packet.py`, `scripts/analyze_ratings.py`, `scripts/export_rating_packet_pdf.py`, `docs/rater_manual.md`, `docs/project_status.md`, `docs/decisions.md`, and this handoff file.
- Unresolved assumptions:
- Rater IDs are known in advance and can be provided as short stable strings.
- Raters will use the generated templates and avoid editing column names.
- Study team wants aggregated multi-rater analysis (pooled rows) with optional per-rater Q1 snapshot.

Exact next command(s):
1. `python scripts/make_rating_packet.py --outputs_dir outputs_full_2026-02-17 --rater_ids dpt_01,dpt_02`
2. `python scripts/export_rating_packet_pdf.py --outputs_dir outputs_full_2026-02-17 --pdf_path outputs_full_2026-02-17/rating_packet/rating_packet.pdf`
3. `python scripts/analyze_ratings.py --ratings outputs_full_2026-02-17/rating_packet/ratings_dpt_01.csv outputs_full_2026-02-17/rating_packet/ratings_dpt_02.csv --key outputs_full_2026-02-17/rating_packet/key_hidden.json`

## Update - 2026-02-17 (Gitignore Best-Practice Hardening)
- Current branch/working state:
- Branch: `main`
- Working state: updated `.gitignore`, `docs/project_status.md`, `docs/decisions.md`, and this handoff file; many unrelated generated output files were already modified before this change.
- Unresolved assumptions:
- Team intends to keep key run artifacts versioned, while excluding newly generated caches and local image assets by default.
- Existing tracked generated cache files will be cleaned in a separate intentional pass if needed.
- No required docs/source image assets live under `inputs/images/`.

Exact next command(s):
1. `git status --short`
2. `git add .gitignore docs/project_status.md docs/decisions.md docs/handoff.md`
3. `git commit -m "Harden gitignore for first GitHub push"`
4. `git push`

## Update - 2026-02-17 (PII Redaction for Public Push)
- Current branch/working state:
- Branch: `main`
- Working state: redacted personal email references in `README.md`, `scripts/download_commons_with_manifest.py`, `docs/project_status.md`, `docs/decisions.md`, and this handoff file; large unrelated generated-output modifications remain in working tree from prior runs.
- Unresolved assumptions:
- `steadi-team-contact@example.org` is a temporary placeholder and should be replaced with a project-owned contact if Wikimedia requests require a reachable address.
- Team privacy requirement is focused on removing direct personal identifiers; institution names (`TJUH`, `Jefferson`) are currently retained.
- No earlier pushed commits contain the redacted email string.

Exact next command(s):
1. `rg -n --hidden --glob '!.git' -e 'jhd012@students\\.jefferson\\.edu' -e '[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\\.[A-Za-z]{2,}'`
2. `git add README.md scripts/download_commons_with_manifest.py docs/project_status.md docs/decisions.md docs/handoff.md`
3. `git commit -m "Redact personal contact identifiers before GitHub push"`
4. `git push`
