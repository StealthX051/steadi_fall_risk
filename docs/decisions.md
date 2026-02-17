# Architecture Decisions (ADR)

## ADR-0001 - Conda-first environment is canonical
- Date: 2026-02-16
- Status: Accepted
- Context: The team needs reproducible setup across agents with minimal ambiguity.
- Decision: `environment.yml` is the single source of truth for environment setup.
- Consequences: Any dependency changes must be reflected in `environment.yml` first.

## ADR-0002 - External STEADI references before vendoring
- Date: 2026-02-16
- Status: Accepted
- Context: Grounding content may change and licensing/version details must stay explicit.
- Decision: Track STEADI grounding through `grounding/steadi_sources.csv` and retrieval metadata, without vendoring source files initially.
- Consequences: Runs depend on externally retrieved docs, so retrieval date/version/hash must be captured.

## ADR-0003 - Deterministic rater-facing standardization
- Date: 2026-02-16
- Status: Accepted
- Context: Blinding can be compromised by formatting variability.
- Decision: Use deterministic rendering for headings and bullet caps in `scripts/render_rater_text.py`.
- Consequences: Rendering may truncate content; no synthetic content is introduced.

## ADR-0004 - Fail-fast classification for configuration errors in ablation runner
- Date: 2026-02-17
- Status: Accepted
- Context: Retry loops should handle transient technical failures without wasting attempts on deterministic setup errors.
- Decision: `scripts/run_ablation.py` classifies API key, auth, and invalid-model style errors as configuration failures (non-retryable), while transport/timeouts/5xx style failures remain retryable.
- Consequences: Faster failure visibility and less wasted runtime when environment configuration is incorrect.

## ADR-0005 - Local grounding PDFs uploaded once and reused via cache
- Date: 2026-02-17
- Status: Accepted
- Context: Enhanced grounding should be easy for operators while avoiding repeated uploads and preserving reproducibility.
- Decision: Support a local `--grounding_dir` PDF drop folder and cache uploaded file URIs in `outputs/_grounding_upload_cache.json` keyed by file hash.
- Consequences: Faster reruns and deterministic grounding reference reuse; cache invalidates automatically when file content hash changes.

## ADR-0006 - Canonical enhanced prompt stored as well-formed XML with embedded model parameter metadata
- Date: 2026-02-17
- Status: Accepted
- Context: The enhanced prompt file contained mixed placeholder and pasted plain-text content, making it ambiguous and error-prone.
- Decision: Keep `prompts/enhanced_system_prompt.xml` as a single canonical XML document that includes both behavioral instructions and model parameter metadata.
- Consequences: Prompt provenance and reproducibility improve; runner behavior remains controlled by CLI/config defaults and should stay synchronized with prompt metadata.

## ADR-0007 - Gemini model parameters are controlled in API config, not prompt XML
- Date: 2026-02-17
- Status: Accepted
- Context: Embedding model parameters in prompt text duplicates configuration and can drift from actual runtime behavior.
- Decision: Keep temperature and safety controls in API call configuration (`scripts/run_ablation.py`) and remove parameter metadata from `prompts/enhanced_system_prompt.xml`.
- Consequences: Runtime behavior has a single source of truth in executable code and CLI defaults.

## ADR-0008 - Default runtime models set to gemini-3-flash-preview and gemini-2.5-flash-image
- Date: 2026-02-17
- Status: Accepted
- Context: Study execution needed updated default endpoint names for analysis and image generation.
- Decision: Set default analysis model to `gemini-3-flash-preview` and default image model to `gemini-2.5-flash-image` in code and environment templates.
- Consequences: Runs now use these endpoints by default unless overridden via CLI or environment.

## ADR-0009 - Wikimedia ingestion uses one-shot API downloader with manifest auto-extension
- Date: 2026-02-17
- Status: Accepted
- Context: Manual Wikimedia ingestion is error-prone for licensing and attribution metadata needed for publication.
- Decision: Add a single downloader script that pulls Commons API metadata (`imageinfo` + `extmetadata`), downloads source files, stores JSON snapshots, computes hashes, and appends TASL-ready fields to the primary manifest.
- Consequences: Better provenance/auditability and less manual transcription risk; privacy screening remains manual before final validation.

## ADR-0010 - Auto-load .env in ablation runner and default Commons privacy flag to Y for curated URL lists
- Date: 2026-02-17
- Status: Accepted
- Context: Users are primarily conda-driven and expected simpler runtime setup; Commons ingestion workflow requested auto-marking of privacy-screened rows.
- Decision: `scripts/run_ablation.py` now auto-loads repository `.env` when available, and `scripts/download_commons_with_manifest.py` now writes `notes_privacy_screened=Y` by default.
- Consequences: Easier execution ergonomics; stronger reliance on user-side curation discipline because privacy confirmation is no longer manually toggled post-download.

## ADR-0011 - Stabilize pytest module resolution via repo-root path bootstrap
- Date: 2026-02-17
- Status: Accepted
- Context: Test collection failed with `ModuleNotFoundError: No module named 'scripts'` under environment-specific path behavior.
- Decision: Add `tests/conftest.py` to ensure repo root is present on `sys.path` during pytest startup, and add `scripts/__init__.py` for explicit package resolution.
- Consequences: Test imports are deterministic across OS/shell setups without requiring external PYTHONPATH configuration.

## ADR-0012 - Commons downloader must send explicit User-Agent and expose override
- Date: 2026-02-17
- Status: Accepted
- Context: Wikimedia requests returned HTTP 403 during API metadata retrieval from PowerShell workflow.
- Decision: Use session-based HTTP requests with explicit User-Agent by default, plus `--user_agent`/`WIKIMEDIA_USER_AGENT` override for operator-provided contact info.
- Consequences: Better compatibility with Wikimedia API policies and clearer failure diagnostics when request headers are insufficient.

## ADR-0013 - Set repository default Wikimedia User-Agent to named study contact
- Date: 2026-02-17
- Status: Accepted
- Context: User requested a specific descriptive User-Agent for Commons API/download compliance.
- Decision: Set default downloader User-Agent to `STEADI Team (TJUH Research): steadi-team-contact@example.org`.
- Consequences: Runs work out-of-the-box with the requested contact identity, while still allowing override via `--user_agent` or `WIKIMEDIA_USER_AGENT`.

## ADR-0014 - Use os.path.relpath for manifest path fields in downloader
- Date: 2026-02-17
- Status: Accepted
- Context: `Path.relative_to` failed on Windows when local paths were relative while repo root was absolute.
- Decision: Serialize `local_path` and `metadata_json_path` with `os.path.relpath(..., base_dir)`.
- Consequences: Cross-platform safe relative path output for manifest fields.

## ADR-0015 - Downloader defaults to cache-skip and 1 request/second pacing
- Date: 2026-02-17
- Status: Accepted
- Context: Repeated reruns were redownloading previously ingested files and Wikimedia rate limiting required slower request cadence.
- Decision: Commons downloader now skips URLs with complete local cached artifacts by default and enforces a minimum 1.0-second interval between requests.
- Consequences: Faster idempotent reruns and reduced rate-limit pressure; operators can still bypass with `--force_redownload`.

## ADR-0016 - Default-cost controls in runner via resume-skip and deterministic model cache
- Date: 2026-02-17
- Status: Accepted
- Context: User requested cost control before live Gemini polling.
- Decision: Add default resume-skip for successful case/condition artifacts and deterministic request-hash cache for analysis/image generations.
- Consequences: Reruns avoid duplicate API costs by default; explicit flags can force recomputation when needed.

## ADR-0017 - Resilient fallback extraction for narrative outputs and synthesized image-edit instructions
- Date: 2026-02-17
- Status: Accepted
- Context: Analysis outputs often arrived as narrative text without required section headers, causing empty rater text; missing explicit image-edit section caused generic no-op image instructions.
- Decision: Implement deterministic fallback extraction from numbered/narrative recommendations for clean-text rendering and image-edit instruction synthesis.
- Consequences: Better robustness to model output format drift, improved likelihood of visible image edits without adding extra API calls.

## ADR-0018 - Enforce non-empty image-edit instructions with condition-specific fallbacks
- Date: 2026-02-17
- Status: Accepted
- Context: User identified risk that weak/missing extracted edit instructions could cause no-op image generation.
- Decision: Add validated instruction finalization step and condition-specific fallback instructions for both baseline and enhanced pipelines; fail fast if still empty.
- Consequences: Eliminates empty-instruction path and improves auditability via metadata source tagging.

## ADR-0019 - Enhanced instruction refinement + visual delta threshold for image generation
- Date: 2026-02-17
- Status: Accepted
- Context: Enhanced outputs could still appear visually unchanged despite successful API calls and non-empty instructions.
- Decision: Add an enhanced-only instruction-refiner pass (analysis-model-assisted) before image editing, and enforce a minimum visual-delta threshold (`--min_visual_delta`) for generated images in addition to byte-identical no-op detection.
- Consequences: Better guarantee that enhanced image generation receives concrete edit directives and stronger protection against near no-op outputs; may increase retries/cost for hard cases.

## ADR-0020 - Auto-sync grounding manifest from local PDF drop folder
- Date: 2026-02-17
- Status: Accepted
- Context: Grounding PDFs were present locally but `grounding/steadi_sources.csv` remained empty, resulting in zero manifest rows in enhanced prompt context.
- Decision: Add `scripts/sync_grounding_manifest.py` and run auto-sync at ablation startup by default (unless disabled) to populate/update grounding manifest rows from `grounding/pdfs/`.
- Consequences: Grounding manifest summary is reliably non-empty when PDFs exist; publication-quality source URL/publisher metadata still requires manual completion.

## ADR-0021 - Enable multithreaded case execution in ablation runner
- Date: 2026-02-17
- Status: Accepted
- Context: Full-run throughput was limited by strictly sequential case processing and user requested faster execution.
- Decision: Add case-level threading via `ThreadPoolExecutor` with configurable `--workers` (default 4), while keeping baseline/enhanced processing sequential within each case.
- Consequences: Faster wall-clock completion on larger manifests; higher concurrency can increase API throttling risk and may require worker tuning.

## ADR-0022 - Provide single-file PDF export for blinded rating packets
- Date: 2026-02-17
- Status: Accepted
- Context: Sharing many per-case files with raters creates workflow friction and increases setup confusion.
- Decision: Add `scripts/export_rating_packet_pdf.py` and `make export-rating-pdf` to generate one consolidated PDF containing original image, A/B images, and A/B clean text per case.
- Consequences: Simpler rater distribution and review logistics; PDF rendering quality depends on local fonts and image availability paths from run metadata.

## ADR-0023 - Derive rating packet defaults from outputs directory
- Date: 2026-02-17
- Status: Accepted
- Context: Users frequently run ablations in custom output directories, and fixed default packet paths caused empty/zero-case exports.
- Decision: Make both packet generation and PDF export default to `<outputs_dir>/rating_packet` when `--packet_dir` is not provided.
- Consequences: Safer default CLI behavior and fewer path-mismatch failures for full-run workflows.

## ADR-0024 - Standardize rater input codes and support multi-rater aggregation
- Date: 2026-02-17
- Status: Accepted
- Context: Study operations need consistent machine-readable entries and support for two or more raters without manual schema edits.
- Decision: Add `rater_id` to rating sheets, generate per-rater templates via `--rater_ids`, enforce explicit coding instructions (`A/B/TIE/NA`, `Y/N/NA`, `1-5/NA`), and allow `analyze_ratings.py` to ingest multiple rating CSV files in one run.
- Consequences: Cleaner multi-rater workflows and easier analysis; raters must follow strict value coding to avoid ambiguous entries.

## ADR-0025 - Scope image ignores and ignore regenerated runtime caches
- Date: 2026-02-17
- Status: Accepted
- Context: First-time GitHub push prep exposed broad `*.png/*.jpg/*.jpeg` ignore rules that could suppress legitimate source/doc assets, while generated cache files were still noisy across runs.
- Decision: Refactor `.gitignore` to use scoped image ignores (`inputs/images/` and generated output trees), add standard Python/tooling cache ignores, and ignore regenerated model/upload cache paths under outputs.
- Consequences: Safer default tracking behavior for non-generated assets and less commit noise from reruns; previously tracked generated files remain tracked until explicitly removed with `git rm --cached`.

## ADR-0026 - Repository defaults should avoid personal contact identifiers
- Date: 2026-02-17
- Status: Accepted
- Context: Pre-push privacy review identified a personal email address embedded in README examples, script defaults, and historical docs.
- Decision: Use a non-identifying placeholder contact in repository defaults/examples and require operators to override with project-owned contact values in local environment when needed.
- Consequences: Lower risk of exposing personal identifiers in public repositories; production operators must consciously set real contact details outside committed defaults.
