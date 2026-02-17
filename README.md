# Steadi Fall Risk Package Ablation

## Purpose
This project implements a reproducible multimodal package-ablation workflow for fall-prevention outputs:
- Condition B: baseline non-optimized prompt
- Condition E: enhanced Steadi pipeline (structured XML + grounding + constrained workflow)

The study target is N=20 publicly licensed, privacy-screened home interior images rated by one blinded DPT.

## Security Note
A real API key currently exists in local `.env` on this machine. Rotate any exposed keys before first run and keep only placeholders in versioned files.

## Quickstart (Conda-first)
1. `conda env create -f environment.yml`
2. `conda activate steadi_fall_risk`
3. `cp .env.example .env`
4. Fill `.env` with real credentials and model names.
5. Populate `inputs/images/` and complete `inputs/manifest.csv`.
6. Run `make validate-manifest`.

`scripts/run_ablation.py` auto-loads `.env` when present, so exported shell variables are optional.

## End-to-End Workflow
1. Curate images manually into `inputs/images/` and complete provenance/licensing in `inputs/manifest.csv`, or use the one-shot Wikimedia downloader (`make download-commons`).
2. Validate ingestion metadata:
- `make validate-manifest`
3. Sync grounding manifest from local PDFs (recommended before ablation):
- `make sync-grounding`
3. Run package ablation generation:
- `make run-ablation`
4. Standardize text outputs for blinded review (handled in pipeline or run standalone renderer).
5. Build blinded A/B packet:
- `make make-rating-packet`
6. Export a single reviewer PDF packet:
- `make export-rating-pdf OUTDIR=outputs_full_2026-02-17 PACKET_PDF=outputs_full_2026-02-17/rating_packet/rating_packet.pdf`
6. Rater fills `ratings_filled.csv`.
7. Analyze ratings:
- `make analyze-ratings`

## Command Index
- `scripts/download_commons_with_manifest.py`: one-shot Wikimedia Commons downloader that saves images, raw Commons metadata snapshots, TASL attribution fields, and manifest rows.
- `scripts/sync_grounding_manifest.py`: synchronize `grounding/steadi_sources.csv` from PDFs in `grounding/pdfs/` with file hashes and local path notes.
- `scripts/validate_manifest.py`: schema and policy checks for image manifest.
- `scripts/run_ablation.py`: baseline vs enhanced generation runner with retry logging and audit metadata.
- `scripts/render_rater_text.py`: deterministic conversion to rater-facing text template.
- `scripts/make_rating_packet.py`: blinded A/B packet and `rating_sheet.csv` generation.
- `scripts/export_rating_packet_pdf.py`: single-file PDF export for rater distribution (original image + A/B outputs per case).
- `scripts/analyze_ratings.py`: manuscript-ready endpoint summaries with explicit denominators and uncertainty.

## Expected Artifacts
- Per case and condition under `outputs/<case_id>/<condition>/`:
- `text_output_raw.txt`
- `text_output_clean.txt`
- `image_output.png` or `FAILED.txt`
- `run_metadata.json`

- Blinding and rating artifacts:
- `outputs/rating_packet/<case_id>/A_text_clean.txt`
- `outputs/rating_packet/<case_id>/A_image.png` (if available)
- `outputs/rating_packet/<case_id>/B_text_clean.txt`
- `outputs/rating_packet/<case_id>/B_image.png` (if available)
- `outputs/rating_packet/rating_sheet.csv`
- `outputs/rating_packet/key_hidden.json`

## Living Documentation
- `docs/study_protocol.md`
- `docs/rater_manual.md`
- `docs/engineering_spec.md`
- `docs/project_status.md`
- `docs/decisions.md`
- `docs/handoff.md`

Agents must keep these synchronized as development progresses.

## Grounding PDFs Drop Folder
You can provide local grounding documents by dropping PDF files into `grounding/pdfs/`.

- Run `make sync-grounding` to update `grounding/steadi_sources.csv` from local PDFs.
- `scripts/run_ablation.py` auto-syncs `grounding/steadi_sources.csv` by default from `--grounding_dir` before loading grounding rows.
- The runner uploads PDFs once and reuses cached file URIs from `outputs/_grounding_upload_cache.json`.
- PDF grounding is attached only to the enhanced condition analysis calls.
- Override location with `--grounding_dir <path>`.
- Disable auto-sync with `--no_sync_grounding_manifest`.

## Wikimedia One-Shot Downloader
Use this when sourcing input images from Wikimedia Commons file pages.

1. Put file-page URLs in `inputs/commons_urls.txt`, one per line:
- `https://commons.wikimedia.org/wiki/File:Example.jpg`
2. Download files + metadata and append manifest rows:
- `make download-commons`

What it creates:
- Downloaded originals in `inputs/images/`
- Raw API metadata snapshots in `inputs/commons_metadata/`
- Extended attribution/licensing columns in `inputs/manifest.csv`
- SHA-256 hashes and TASL attribution suggestions per image

Note:
- The downloader sets `notes_privacy_screened` to `Y` by default for curated Commons URL lists. You are still responsible for reviewing images for faces/identifying info before publication or release.

If Wikimedia returns 403, pass a descriptive User-Agent (with contact) as required by API etiquette:

```powershell
$env:WIKIMEDIA_USER_AGENT="STEADI Team (TJUH Research): steadi-team-contact@example.org"
python scripts/download_commons_with_manifest.py inputs/commons_urls.txt --manifest inputs/manifest.csv
```

You can also pass it directly:

```powershell
python scripts/download_commons_with_manifest.py inputs/commons_urls.txt --manifest inputs/manifest.csv --user_agent "STEADI Team (TJUH Research): steadi-team-contact@example.org"
```

Downloader defaults for Wikimedia rate limits and reruns:
- Automatic cache-skip is enabled: URLs with complete existing artifacts (image + metadata JSON) are skipped.
- Request pacing defaults to 1 request per second across API and file-download requests.

Optional overrides:
- `--force_redownload` to bypass cache and fetch again.
- `--min_interval_seconds <float>` to change pacing (default `1.0`).

## API Cost Caching in `run_ablation.py`
The ablation runner now includes two cost-saving behaviors by default:
- Resume skip: if `outputs/<case_id>/<condition>/` already has successful artifacts, that condition is skipped.
- Model response cache: analysis text and generated image outputs are cached under `outputs/_model_cache/` and reused when request hashes match.

Overrides:
- `--force_rerun` to ignore success-artifact resume skip.
- `--disable_model_cache` to disable response cache reads/writes.
- `--min_visual_delta <float>` to enforce a minimum visual-delta score between input and generated images (default `0.005`).
- `--workers <int>` to run cases in parallel threads (default `4`, override via `ABLATION_WORKERS` env var).
