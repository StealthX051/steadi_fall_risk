# Project Status

## 2026-02-16 - Bootstrap Scaffold Created
What changed:
- Initialized conda-first project scaffold for Steadi package ablation workflow.
- Added protocol, rater manual, engineering spec, methods, governance, and agent coordination docs.
- Added CLI script skeletons and deterministic utilities/tests for manifest validation, text rendering, packet generation, and ratings analysis.

Pending blockers:
- Replace placeholder `prompts/enhanced_system_prompt.xml` with final appendix-approved XML.
- Curate and ingest 20 licensed/privacy-screened images.
- Wire `scripts/run_ablation.py` model adapter functions to production Gemini endpoints.

Next 3 tasks:
1. Finalize enhanced XML prompt and grounding source manifest entries.
2. Populate `inputs/images/` and complete `inputs/manifest.csv`, then run manifest validation.
3. Implement and smoke-test API adapters in `scripts/run_ablation.py` using non-destructive dry cases.

## 2026-02-17 - Gemini Adapters Wired in run_ablation
What changed:
- Implemented `_call_analysis_model` and `_call_image_model` in `scripts/run_ablation.py` using `google-genai` client calls.
- Added API key resolution (`GEMINI_API_KEY` fallback to `GOOGLE_API_KEY`) and generation config defaults including safety settings.
- Added robust response extraction helpers for text and image bytes across common SDK response shapes.
- Added retry classification so configuration/setup errors fail fast while transient API failures remain retryable.

Pending blockers:
- Adapter behavior has not been smoke-tested against live endpoints in this pass.
- Enhanced XML prompt still uses placeholder content.
- Grounding source manifest needs real STEADI source entries.

Next 3 tasks:
1. Run one-case smoke test of `scripts/run_ablation.py` with valid API key and confirm output artifact completeness.
2. Replace `prompts/enhanced_system_prompt.xml` placeholder with appendix-finalized XML.
3. Populate `grounding/steadi_sources.csv` with retrieved STEADI source metadata and hashes.

## 2026-02-17 - Grounding PDF Drop-Folder Upload Flow Implemented
What changed:
- Added `--grounding_dir` support to `scripts/run_ablation.py` (default `grounding/pdfs`).
- Implemented one-time PDF upload + reuse using `outputs/_grounding_upload_cache.json` keyed by file SHA-256.
- Enhanced-condition analysis calls now include uploaded grounding PDF file references.
- Added grounding PDF usage details to `run_metadata.json` for reproducibility.

Pending blockers:
- Live SDK compatibility for file upload and file-part wiring has not been smoke-tested in this pass.
- Enhanced XML prompt remains placeholder content.
- Grounding source manifest still needs finalized STEADI entries.

Next 3 tasks:
1. Drop STEADI PDFs into `grounding/pdfs/` and run a one-case smoke test.
2. Verify uploaded file caching behavior across two consecutive runs.
3. Replace placeholder enhanced XML with finalized appendix text.

## 2026-02-17 - Enhanced System Prompt Formatting and Parameter Alignment
What changed:
- Replaced malformed `prompts/enhanced_system_prompt.xml` content (placeholder + pasted plain text) with one well-formed XML document.
- Preserved and structured the provided prompt sections, including an explicit `<model_parameters>` block with temperature and safety thresholds.
- Kept runtime defaults aligned with prompt parameters (temperature 0.15 and medium-and-above safety blocking already matched existing runner behavior).

Pending blockers:
- The enhanced prompt now includes broader tasks (medication, footwear, exercise) than the current image-centric ablation workflow may use.
- Live endpoint behavior with this expanded prompt has not been smoke-tested in this pass.
- Grounding document corpus still depends on user-provided PDFs and source manifest completeness.

Next 3 tasks:
1. Run a one-case ablation smoke test and inspect output quality/section compliance.
2. Decide whether to keep or trim non-image task sections in enhanced prompt for this specific protocol.
3. Populate and verify grounding PDFs plus `grounding/steadi_sources.csv` provenance entries.

## 2026-02-17 - Model Parameters Moved Out of Enhanced Prompt
What changed:
- Removed `<model_parameters>` from `prompts/enhanced_system_prompt.xml`.
- Kept model parameter control in Gemini API request config inside `scripts/run_ablation.py`.
- Added explicit constants in runner for API-level defaults (`DEFAULT_TEMPERATURE` and `DEFAULT_SAFETY_SETTINGS`).

Pending blockers:
- Live API smoke test not run in this pass.
- Prompt content scope still includes tasks beyond image-only ablation endpoints.
- Grounding source manifest and PDF corpus completeness depends on manual curation.

Next 3 tasks:
1. Run a one-case smoke test to verify end-to-end request payload behavior.
2. Confirm final enhanced prompt scope for study-only tasks versus broader assistant behaviors.
3. Validate grounding upload cache behavior over repeated runs.

## 2026-02-17 - Default Model Endpoints Switched to Gemini 3 Flash Preview + Gemini 2.5 Flash Image
What changed:
- Updated analysis/text default model to `gemini-3-flash-preview` in `scripts/run_ablation.py`, `.env.example`, and `config/defaults.yaml`.
- Updated image-generation default model to `gemini-2.5-flash-image` in `scripts/run_ablation.py`, `.env.example`, and `config/defaults.yaml`.
- Updated explicit model references in protocol/spec/method text docs to reflect new image model endpoint.

Pending blockers:
- Live run compatibility for these endpoint names has not been verified in this pass.
- Historical documentation sections may still reference prior endpoint names in narrative contexts not tied to defaults.
- Grounding dataset readiness remains dependent on manual PDF/source curation.

Next 3 tasks:
1. Run a one-case smoke test using current endpoint defaults.
2. Inspect outputs for both conditions and confirm no endpoint/version call failures.
3. If needed, update any remaining manuscript-facing mention of old endpoint names.

## 2026-02-17 - Wikimedia One-Shot Downloader Implemented
What changed:
- Added `scripts/download_commons_with_manifest.py` to ingest Wikimedia Commons File URLs, download originals, save API metadata snapshots, compute SHA-256 hashes, and append publication-ready TASL attribution data into `inputs/manifest.csv`.
- Added `inputs/commons_urls.txt` template for URL list input.
- Added `make download-commons` target and `COMMONS_URLS` variable in `Makefile`.
- Added `requests` dependency to `environment.yml` and updated `README.md` with downloader workflow notes.

Pending blockers:
- Downloader has not been smoke-tested in this pass against live Wikimedia API/network.
- `notes_privacy_screened` is intentionally set to `N` and must be manually reviewed/updated to `Y` before validation/pipeline runs.
- Existing manifest rows from non-Wikimedia sources may require manual harmonization of newly added optional columns.

Next 3 tasks:
1. Populate `inputs/commons_urls.txt` and run `make download-commons`.
2. Manually review downloaded images for privacy and set `notes_privacy_screened` to `Y` for approved rows.
3. Run `make validate-manifest` and fix any remaining metadata gaps.

Consistency note:
- Protocol and engineering spec were updated with a Wikimedia one-shot ingestion addendum to match the implemented downloader workflow.

## 2026-02-17 - .env Auto-Load + Commons Privacy Flag Default Updated
What changed:
- Added automatic `.env` loading in `scripts/run_ablation.py` (via `python-dotenv` when available), so runner defaults now read environment variables from repository `.env` without manual export.
- Updated `scripts/download_commons_with_manifest.py` to write `notes_privacy_screened=Y` by default for newly downloaded Commons rows.
- Updated documentation language in `README.md`, `docs/study_protocol.md`, and `docs/engineering_spec.md` to match the new behavior.

Pending blockers:
- `.env` auto-load path has not been smoke-tested in this pass.
- Commons downloader still relies on user curation quality; automated `Y` does not independently verify privacy compliance.
- Live API and downloader network behavior remain unverified in this pass.

Next 3 tasks:
1. Run a quick local check that `run_ablation.py` picks up `ANALYSIS_MODEL` and keys from `.env` without shell export.
2. Execute a downloader pass on a small URL list and confirm manifest row fields are correct.
3. Run `make validate-manifest` on the updated manifest.

Consistency note:
- Protocol and engineering spec were both updated to reflect the revised Commons downloader privacy-flag behavior.

## 2026-02-17 - Pytest Import Collection Fix for `scripts` Modules
What changed:
- Added `tests/conftest.py` to prepend repository root to `sys.path` during pytest collection.
- Added `scripts/__init__.py` so `scripts.*` imports resolve consistently across environments.

Pending blockers:
- Tests have not been re-run in this pass to confirm collection succeeds end-to-end.
- Any future reorganization of source directories should keep test import path assumptions in sync.
- Live API integration behavior remains outside unit-test coverage.

Next 3 tasks:
1. Re-run `pytest -q` to confirm collection/import issues are resolved.
2. If any remaining failures appear, address test logic/runtime assumptions.
3. After unit tests pass, run a one-case live smoke test for model endpoints.

## 2026-02-17 - Wikimedia 403 Handling via Explicit User-Agent
What changed:
- Updated `scripts/download_commons_with_manifest.py` to use a persistent `requests.Session` with explicit User-Agent header for both Commons API calls and file downloads.
- Added `--user_agent` CLI option and `WIKIMEDIA_USER_AGENT` env var support.
- Added clearer runtime error messages when Wikimedia responds with HTTP 403.
- Documented PowerShell usage for User-Agent override in `README.md`.

Pending blockers:
- Downloader fix has not been re-run in this pass against live Wikimedia endpoints.
- Some Wikimedia files may still fail due licensing/deletion/geo/network constraints.
- URL list quality remains user-managed (must be Commons `File:` page URLs).

Next 3 tasks:
1. Re-run downloader with explicit `WIKIMEDIA_USER_AGENT` set in PowerShell.
2. Validate resulting manifest and metadata snapshot outputs.
3. Continue with ablation smoke run once image ingestion is complete.

## 2026-02-17 - Default Wikimedia User-Agent Set to Study Contact
What changed:
- Updated `scripts/download_commons_with_manifest.py` default User-Agent to:
  `STEADI Team (TJUH Research): steadi-team-contact@example.org`
- Updated README User-Agent command examples to use the same contact string.

Pending blockers:
- Downloader has not been re-run in this pass to confirm 403 resolution with the new default header.
- Wikimedia may still block specific resources for reasons unrelated to User-Agent.
- Manifest integrity still depends on source URL quality and licensing availability.

Next 3 tasks:
1. Re-run downloader with current URL list and confirm API requests succeed.
2. Validate manifest rows and metadata snapshots after download.
3. Proceed to ablation smoke run after ingestion validation.

## 2026-02-17 - Fixed Downloader Relative Path Crash on Windows
What changed:
- Fixed `scripts/download_commons_with_manifest.py` path serialization bug that caused `ValueError` when using `Path.relative_to` with mixed relative/absolute paths.
- Replaced manifest path writes with `os.path.relpath(...)` for both `local_path` and `metadata_json_path`.

Pending blockers:
- Downloader has not been re-run in this pass to confirm full success across all URLs.
- Existing partially downloaded files from failed attempts may need manual review for duplicates.
- Commons endpoint/network/licensing issues may still occur independently of this path fix.

Next 3 tasks:
1. Re-run downloader command with the same inputs.
2. Validate resulting manifest and metadata paths.
3. Run manifest validator to confirm schema/required fields pass.

## 2026-02-17 - Downloader Cache-Skip + 1 RPS Throttling Implemented
What changed:
- Updated `scripts/download_commons_with_manifest.py` to build a download cache index from existing manifest rows and local artifacts.
- Downloader now skips URLs by default when both cached image and metadata snapshot already exist.
- Added request throttling across Wikimedia API and file-download calls with default `--min_interval_seconds 1.0`.
- Added `--force_redownload` override for bypassing cache when needed.

Pending blockers:
- Updated behavior has not been smoke-tested in this pass on current URL list.
- Existing duplicate rows already present in manifest are not auto-deduplicated by this change.
- External rate limiting can still occur if upstream policies tighten further.

Next 3 tasks:
1. Re-run downloader and confirm cache hits are logged and new items download successfully.
2. Validate manifest after download pass.
3. Proceed to ablation smoke run once ingestion is complete.

## 2026-02-17 - Added API Cost Caching to Ablation Runner
What changed:
- `scripts/run_ablation.py` now skips case/condition execution when success artifacts already exist.
- Added deterministic model-response caching for analysis text and edited images under `outdir/_model_cache`.
- Added runner flags `--force_rerun` and `--disable_model_cache` for explicit cache control.
- Run metadata now records cache hit/miss status and cache keys for both text and image stages.

Pending blockers:
- New cache behavior has not been smoke-tested in this pass with live API calls.
- Existing failed/partial artifacts are not auto-cleaned and may require manual inspection.
- Cache deduplication does not span different `outdir` roots by design.

Next 3 tasks:
1. Run a smoke ablation and confirm cache miss/stored on first run.
2. Re-run the same command and confirm skip/cache-hit behavior.
3. Run full ablation after smoke validation.

## 2026-02-17 - Fixed Empty Clean Text and Weak Image-Edit Instruction Fallbacks
What changed:
- Updated `scripts/render_rater_text.py` with fallback parsing for narrative/numbered outputs when explicit section headers are absent.
- Clean-text renderer now derives top recommendations from numbered bullets and infers hazard labels from recommendation prefixes, preventing empty `text_output_clean.txt` in common narrative responses.
- Updated `scripts/run_ablation.py` image edit instruction extraction to synthesize explicit action-oriented instructions from numbered/sentence recommendations when `Image edit instructions` section is missing.
- Strengthened image-edit prompt language to request clearly visible edits.
- Added no-op guard in image generation: if output image bytes are identical to input bytes, retry as technical failure.
- Added regression coverage in `tests/test_render_rater_text.py` for narrative fallback extraction.

Pending blockers:
- Existing smoke outputs remain stale until rerun because caches/success artifacts are reused by default.
- Byte-identical no-op detection does not catch visually near-identical outputs with different encoding.
- Changes were not execution-validated in this pass.

Next 3 tasks:
1. Re-run smoke with `--force_rerun --disable_model_cache` to regenerate clean text/image outputs.
2. Inspect enhanced `run_metadata.json` for synthesized `image_edit_instructions` content.
3. If edits remain weak, add a second-pass instruction extraction call from analysis model.

## 2026-02-17 - Guaranteed Non-Empty Image Edit Instructions for Both Conditions
What changed:
- Hardened `scripts/run_ablation.py` so image generation never receives empty instructions for either baseline or enhanced conditions.
- Added condition-specific fallback instructions (`BASELINE_IMAGE_EDIT_FALLBACK`, `ENHANCED_IMAGE_EDIT_FALLBACK`) when extraction is empty, generic, or too short.
- Added `_finalize_image_edit_instructions(...)` to validate and normalize extracted instructions before image generation.
- Added explicit guard in `_call_image_model(...)` to fail fast if instructions are empty.
- Added metadata audit fields: `image_edit_instructions_source` and `image_edit_instructions_nonempty`.

Pending blockers:
- Hardened instruction path has not been re-run in this pass against live smoke outputs.
- Fallback instructions improve robustness but do not guarantee large visual deltas for every scene/model response.
- Visual-difference thresholding is still not enforced beyond byte-identical no-op detection.

Next 3 tasks:
1. Re-run smoke with `--force_rerun --disable_model_cache`.
2. Inspect enhanced and baseline `run_metadata.json` for `image_edit_instructions_source` values.
3. If visual differences remain weak, add perceptual-diff threshold retry policy.

## 2026-02-17 - Enhanced Instruction Refiner + Grounding Manifest Auto-Sync
What changed:
- Updated `scripts/run_ablation.py` to add an enhanced-only instruction-refiner call that converts analysis output into explicit, scene-editable instructions before image generation.
- Added image no-op hardening with a visual-delta threshold check (`--min_visual_delta`, default `0.005`) in addition to byte-identical detection.
- Added instruction-refiner caching under `outdir/_model_cache/instructions` and metadata logging in `run_metadata.json`.
- Added automatic grounding manifest synchronization at ablation start (unless `--no_sync_grounding_manifest`).
- Added new utility `scripts/sync_grounding_manifest.py` and `make sync-grounding` to build/update `grounding/steadi_sources.csv` from PDFs in `grounding/pdfs/`.
- Updated `README.md` with grounding sync workflow and new runner flags.

Pending blockers:
- The new visual-delta threshold may need tuning for scenes where clinically meaningful edits are small-area.
- Auto-synced grounding rows populate title/hash/local-path metadata, but source URLs/publisher details still require manual completion for publication-grade provenance.
- This pass did not execute a fresh live run after code changes.

Next 3 tasks:
1. Run `python scripts/sync_grounding_manifest.py --manifest grounding/steadi_sources.csv --pdf_dir grounding/pdfs` and inspect added rows.
2. Run a forced smoke regeneration with `--force_rerun --disable_model_cache` and inspect enhanced `run_metadata.json` for `attempts.instructions` + `image_visual_delta_score`.
3. If enhanced edits remain too subtle, increase `--min_visual_delta` incrementally (e.g., `0.0075`, `0.01`) and re-run smoke.

## 2026-02-17 - Multithreaded Case Execution in Ablation Runner
What changed:
- Added case-level multithreading to `scripts/run_ablation.py` using `ThreadPoolExecutor`.
- Added runner flag `--workers` (default `4`, or `ABLATION_WORKERS` env var) to control parallelism.
- Refactored per-case processing into `_process_case(...)`, preserving baseline/enhanced ordering within each case.
- Switched Gemini client acquisition to thread-local clients to avoid shared-client cross-thread contention.
- Added progress logging for parallel mode (`[DONE] case_id`, `[ERROR] case_id`).
- Updated `README.md` command options to include `--workers`.

Pending blockers:
- Concurrency level may need tuning to avoid API rate limiting depending on account quotas.
- Parallel writes to the same `outdir` are safe by case, but re-running overlapping jobs in separate shells can still race on shared cache files.
- This pass did not run a live benchmark comparison between `--workers 1` and higher values.

Next 3 tasks:
1. Run full ablation with explicit worker count (e.g., `--workers 4`) and monitor API error rates.
2. If rate limits appear, reduce parallelism (`--workers 2`) or increase retry/backoff settings.
3. After run completion, generate rating packet and proceed to DPT review.

## 2026-02-17 - Single-File PDF Export for Rater Packet
What changed:
- Added `scripts/export_rating_packet_pdf.py` to generate a single shareable PDF from the blinded packet.
- Export includes per-case original image (from `run_metadata.json` input image path when available), A/B images, and A/B clean text.
- Added `make export-rating-pdf` target in `Makefile`.
- Updated `README.md` workflow and command index with PDF export step.

Pending blockers:
- PDF layout depends on available system fonts; script falls back to default font if preferred fonts are unavailable.
- If `run_metadata.json` input-image paths are invalid on the current machine, original image panel will show as unavailable.
- This pass did not run the new exporter command end-to-end in the current environment.

Next 3 tasks:
1. Run `python scripts/export_rating_packet_pdf.py --outputs_dir outputs_full_2026-02-17 --packet_dir outputs_full_2026-02-17/rating_packet`.
2. Visually inspect `outputs_full_2026-02-17/rating_packet/rating_packet.pdf` for readability and page flow.
3. Email the PDF plus `ratings_filled.csv` template to the rater.

## 2026-02-17 - Packet Path Defaults Aligned to Outputs Directory
What changed:
- Updated `scripts/make_rating_packet.py` so default `packet_dir` is now derived from `--outputs_dir` as `<outputs_dir>/rating_packet`.
- Updated `scripts/export_rating_packet_pdf.py` with the same default path behavior.
- This removes the previous mismatch where packet creation defaulted to `outputs/rating_packet` while users often exported from `<custom_outdir>/rating_packet`.

Pending blockers:
- Existing previously generated packets under `outputs/rating_packet` are still valid but separate from custom outdir packets.
- This pass did not execute a fresh packet build/export after the default-path patch.
- Operators still need to pass explicit paths if they intentionally want split locations.

Next 3 tasks:
1. Rebuild packet using only `--outputs_dir outputs_full_2026-02-17`.
2. Export PDF using only `--outputs_dir outputs_full_2026-02-17`.
3. Confirm non-zero case count in exporter summary before sending to rater.

## 2026-02-17 - Multi-Rater Packet and Machine-Readable Rating Rules
What changed:
- Added `rater_id` column to packet rating-sheet schema in `scripts/make_rating_packet.py`.
- Added `--rater_ids` option to emit per-rater templates (`ratings_<rater_id>.csv`) with prefilled `rater_id`.
- Packet builder now also writes `ratings_filled.csv` template and `RATING_INSTRUCTIONS.md` with strict entry codes.
- Updated `scripts/analyze_ratings.py` to accept one or many `--ratings` files and aggregate across multiple raters.
- Analysis output now includes metadata (`rows_total`, `rater_count`, `unique_raters`) and per-rater Q1 snapshot.
- Updated `scripts/export_rating_packet_pdf.py` cover page to include Q1-Q5 machine-readable coding instructions and operational definitions.
- Updated `docs/rater_manual.md` quick reference and workflow to enforce exact coding values.

Pending blockers:
- This pass did not run end-to-end packet generation/export/analysis after schema updates.
- Existing older rating sheets without `rater_id` remain analyzable but will not contribute named per-rater summaries.
- If raters use free-text variants instead of coding rules, analysis still normalizes some values but strict compliance is preferred.

Next 3 tasks:
1. Regenerate packet with per-rater templates using `--rater_ids`.
2. Regenerate rating PDF so updated front-cover instructions are included.
3. Instruct raters to use only allowed codes and return completed per-rater CSV files.

## 2026-02-17 - Git Ignore Hardening for First GitHub Push
What changed:
- Reorganized `.gitignore` into explicit sections for secrets, Python caches, build output, IDE files, OS cruft, and runtime logs.
- Added common Python/tooling ignore patterns (`.pytest_cache`, `.mypy_cache`, `.ruff_cache`, coverage files, build directories).
- Replaced broad global image-extension ignores with scoped ignore rules for `inputs/images/` and generated output directories.
- Added ignore rules for regenerated model/upload caches under output folders while keeping audit-relevant run artifacts versionable.

Pending blockers:
- Existing already-tracked cache/output files remain tracked; `.gitignore` changes only affect new untracked files.
- Team still needs a policy decision on whether to keep large run directories in Git history versus external artifact storage.
- A follow-up cleanup commit is required if previously tracked generated caches should be removed from version control.

Next 3 tasks:
1. Run `git status --short` and confirm only intended files are staged for commit.
2. If desired, run a separate `git rm --cached ...` cleanup pass for previously tracked generated caches.
3. Commit and push `.gitignore` and documentation updates with a first-push hygiene message.

## 2026-02-17 - PII Redaction Pass for GitHub Push Safety
What changed:
- Replaced personal email references in `README.md` Wikimedia User-Agent examples with a non-identifying placeholder contact.
- Updated downloader default User-Agent in `scripts/download_commons_with_manifest.py` to the same non-identifying placeholder.
- Redacted matching personal email references in historical documentation entries (`docs/project_status.md`, `docs/decisions.md`, `docs/handoff.md`).
- Performed repository-wide email-pattern scan to confirm no remaining personal email references in tracked files.

Pending blockers:
- Placeholder contact in User-Agent should be replaced with a shared project mailbox before production distribution.
- This pass scanned for clear email-style PII; additional review may still be needed for names or institution identifiers if strict anonymization is required.
- Existing commit history (if pushed earlier) is not rewritten by this change.

Next 3 tasks:
1. If available, set an official team contact in User-Agent docs and default config.
2. Stage only intended privacy and gitignore updates before commit.
3. Push and validate the remote repository for any remaining sensitive strings.
