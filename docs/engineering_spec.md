# Engineering Implementation Spec

## A) What to Build
Create a Python project that:
- ingests 20 manually curated input images plus a manifest,
- runs baseline and enhanced conditions,
- saves raw text recommendations and edited images,
- renders standardized rater-facing text,
- creates blinded A/B packet plus rating sheet,
- summarizes results after ratings are completed.

## B) Key Constraints
- Inputs must exclude people/faces and identifying information.
- Preserve complete provenance and licensing in manifest.
- Preserve reproducibility through prompts and run metadata.
- Implement robust retries for technical failures only.

## C) Manual Image Ingestion (no source API)
- Manually place curated images in `inputs/images/`.
- Complete `inputs/manifest.csv` using protocol schema.
- Provide `scripts/validate_manifest.py` to verify:
- files exist,
- required columns are non-empty,
- `derivatives_allowed == Y`,
- `notes_privacy_screened == Y`.

## D) Prompts
Store prompts in:
- `prompts/enhanced_system_prompt.xml`
- `prompts/baseline_prompt.txt`

## E) Runner (`scripts/run_ablation.py`)
CLI flags:
- `--manifest inputs/manifest.csv`
- `--outdir outputs/`
- `--analysis_model gemini-3-flash-preview`
- `--image_model gemini-2.5-flash-image`
- `--temperature 0.15`
- `--retry_max 20`
- `--seed 1337`
- `--grounding_manifest grounding/steadi_sources.csv`

Baseline condition behavior:
- Send image plus baseline prompt to analysis model.
- Save `text_output_raw.txt`.
- Extract `Image edit instructions` (or generate follow-up text when missing).
- Send original image plus edit instructions to image model.
- Save `image_output.png`.

Enhanced condition behavior:
- Send image plus enhanced XML prompt plus STEADI grounding context.
- Save `text_output_raw.txt`.
- Extract explicit modification instructions.
- Send original image plus instructions to image model.
- Save `image_output.png`.

Retry behavior:
- Retry only technical failures with exponential backoff.
- Log every attempt in `run_metadata.json`.
- Emit `FAILED.txt` after max attempts.

## F) Standardization Layer (`scripts/render_rater_text.py`)
Implement deterministic renderer that:
- parses raw text into hazards, recommendations, and additional suggestions,
- removes XML tags and metadata artifacts,
- enforces section caps,
- writes `text_output_clean.txt`.

Rater-facing template:
- Hazards observed: up to 8 bullets (minimum not synthesized)
- Top recommendations: 3 bullets when present
- Additional suggestions: up to 5 bullets
- Missing sections marked `(not provided)`

## G) Rating Packet Generator (`scripts/make_rating_packet.py`)
- Randomly map baseline/enhanced to A/B per case with fixed seed.
- Copy A and B text and image artifacts into blinded packet folders.
- Write `rating_sheet.csv` and hidden decode key `key_hidden.json`.
- If one image is missing, still include text and pre-mark image endpoint cells as `NA`.

## H) Analysis (`scripts/analyze_ratings.py`)
- Join completed `ratings_filled.csv` with `key_hidden.json`.
- Compute:
- Q1 wins/losses/ties,
- Q2 unsafe rates,
- Q3 fidelity rates,
- Q4 hazard-introducing rates,
- optional Q5 medians.
- Use explicit denominators for each endpoint.
- Output manuscript-ready summary with 95% CIs.
- Optional exploratory sign test for Q1 wins vs losses, ties excluded.

## I) Manuscript Paragraph - What Is Being Ablated
This study uses a package ablation to compare a non-optimized baseline prompt with the complete engineered Steadi pipeline. The enhanced package includes a structured XML prompt defining task steps and constraints, in-context grounding with STEADI materials, and a multimodal workflow that produces both fall-prevention recommendations and edited image visualizations. By holding model endpoints and generation parameters constant when feasible and evaluating outputs via blinded A/B expert review, the ablation tests whether the engineered pipeline package meaningfully improves clinical usefulness and reduces unsafe or implausible outputs.

## Stable Data Interfaces
### `inputs/manifest.csv`
Required columns:
- `case_id`
- `local_path`
- `source_platform`
- `source_url`
- `author_creator`
- `license_name`
- `license_url`
- `attribution_text`
- `derivatives_allowed`
- `notes_privacy_screened`
- `date_accessed`

### `grounding/steadi_sources.csv`
Columns:
- `source_id`
- `title`
- `source_url`
- `publisher`
- `date_retrieved`
- `version_or_revision`
- `sha256`
- `notes`

### `rating_sheet.csv`
Core columns:
- `case_id`
- `output_a_id`
- `output_b_id`
- `a_text_available`
- `b_text_available`
- `a_image_available`
- `b_image_available`
- `q1_overall_usefulness`
- `q2_unsafe_a`
- `q2_unsafe_b`
- `q3_fidelity_a`
- `q3_fidelity_b`
- `q4_hazard_intro_a`
- `q4_hazard_intro_b`
- `q5_actionability_a`
- `q5_actionability_b`
- `comments`

Allowed response values:
- Q1: `A`, `B`, `Tie`
- Q2-Q4: `Yes`, `No`, `NA`
- Q5: `1`-`5` or blank/`NA`

## Addendum - Wikimedia Commons Downloader (2026-02-17)
In addition to manual ingestion, the repository supports scripted Wikimedia ingestion via:
- `scripts/download_commons_with_manifest.py`

Inputs:
- `inputs/commons_urls.txt` with one Commons File-page URL per line.

Behavior:
- Queries Wikimedia API (`imageinfo` + `extmetadata`) for machine-readable license/author metadata.
- Downloads original files into `inputs/images/`.
- Saves raw API metadata snapshots under `inputs/commons_metadata/`.
- Appends/extends `inputs/manifest.csv` with required study columns plus TASL-oriented attribution fields and SHA-256 hashes.

Post-step requirement:
- Downloader writes `notes_privacy_screened=Y` for curated URL lists; operators remain responsible for ensuring privacy-screening criteria are actually met.
