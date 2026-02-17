# Steadi Multimodal Fall-Prevention Pipeline

## Package Ablation Protocol (N=20)
Low-burden single-expert (DPT) formative evaluation of text and image outputs.

## 1. Overview
This protocol evaluates whether an engineered multimodal pipeline for fall-prevention recommendations and visualizations produces better clinical outputs than a non-optimized baseline prompt.

Why this exists:
- Make the study unambiguously research rather than a case demonstration.
- Specify a reproducible intervention (the pipeline package).
- Specify a structured formative evaluation with pre-specified outcomes.

## 2. Study Design
- Design: Formative, blinded, paired package ablation.
- Unit of analysis: One input image (case).
- Sample: N=20 publicly licensed, lived-in home interior images.
- Rater: One licensed Doctor of Physical Therapy performing blinded A/B comparison.

Package ablation definition:
- Baseline vs Enhanced differs across multiple coordinated elements (prompt engineering, grounding, workflow).
- This study tests whether the complete engineered package improves performance.
- It does not estimate single-component causal effects.

## 3. Objectives and Outcomes
### 3.1 Primary objective (text)
Quantify whether the enhanced pipeline produces more clinically useful and safer fall-prevention recommendations from home interior images than the baseline.

Primary endpoints:
1. Overall clinical usefulness (A/B/Tie)
2. Unsafe or inappropriate recommendation present (Yes/No per output)

### 3.2 Secondary objective (image)
Quantify whether enhanced edited images are faithful to described modifications and avoid hazard-introducing or clinically implausible edits.

Secondary endpoints:
3. Visualization fidelity (Yes/No per output)
4. Visualization introduces new hazards or clinically implausible edits (Yes/No per output)

Optional endpoint:
5. Actionability (1-5 Likert per output)

## 4. Materials
### 4.1 Input image set (N=20) - manual curation
Target characteristics:
- Realistic lived-in interiors (natural clutter, ad-hoc camera angles/lighting).
- Plausible fall-relevant critique opportunities.
- Variety across bathrooms, bedrooms, living rooms, kitchens, and stairs/hallways where available.

Exclusion rules:
- No faces or people.
- No identifying information.
- Avoid obviously staged marketing photos unless hazards are still realistic.

Note:
- The set is not pre-stratified by hazard severity.
- Final composition depends on available licensing-compliant sources.

### 4.2 Licensing and provenance manifest
For each image, maintain `inputs/manifest.csv` with:
- `case_id`
- `local_path`
- `source_platform`
- `source_url`
- `author_creator`
- `license_name`
- `license_url`
- `attribution_text`
- `derivatives_allowed` (Y/N)
- `notes_privacy_screened` (Y/N)
- `date_accessed`

Licensing note:
- Because this workflow creates derivatives, ensure license terms permit derivatives and publication obligations are met.

### 4.3 Model parameters (constant across conditions when feasible)
- Temperature: 0.15
- Safety filters: block medium and above for harassment, hate, sexually explicit, dangerous content
- Grounding set (Enhanced only): CDC STEADI English patient/caregiver resources (retrieved 2024-06-17)
- Image edit model: `gemini-2.5-flash-image` (or exact current endpoint equivalent)

## 5. Experimental Conditions - Package Ablation
### Condition B - Baseline (non-optimized prompt)
Concept:
- Plausible real-world prompt without strict schema or evidence grounding.

Baseline prompt template:
- Review the home interior image.
- Identify visible fall hazards.
- Provide practical modifications in plain language.
- Output: hazards, top 3 recommendations, optional additional suggestions, image edit instructions.

Baseline image step:
- Apply image edit instructions in a single pass.
- No quality-driven iterative reruns.

Not included by design:
- No XML schema constraints.
- No STEADI in-context grounding.
- No workflow optimization beyond prompt template.

### Condition E - Enhanced (Steadi optimized pipeline)
Concept:
- Complete engineered package as research contribution.

Enhanced condition includes:
- Full XML system prompt.
- STEADI grounding materials in context.
- Structured workflow constraints.

Enhanced image step:
- Use explicit modification instructions from enhanced output.
- Single pass, no quality-driven iterative reruns.

### Constants across B vs E
- Same 20 input images.
- Same model endpoints whenever feasible.
- Same temperature and safety settings.
- Same downstream standardization layer for rater-facing text.

## 6. Output Artifacts, Standardization, and Failure Handling
### 6.1 Outputs saved per case x condition
Raw artifacts:
- `text_output_raw.txt`
- `image_output.png`
- `run_metadata.json` (models/versions, params, timestamps, prompt identifiers/hashes)

Rater-facing artifact:
- `text_output_clean.txt` (template-rendered; no XML tags; consistent headings)

### 6.2 Standardization layer (rater-facing rendering)
Template for both outputs:
- Hazards observed: 3-8 bullets (truncate if longer)
- Top recommendations: exactly 3 bullets
- Additional suggestions: up to 5 bullets (optional)

Rules:
- Remove XML tags, metadata, internal fields.
- Normalize vocabulary to reduce condition cues while preserving meaning.
- Enforce limits via truncation only; do not invent content.
- If a section is missing, leave blank and note `(not provided)`.

### 6.3 Generation failures and retries (technical failures only)
Technical failure definition:
- API/transport errors, timeouts, 5xx, rate limit failures, or empty/invalid outputs.

Retry policy:
- Exponential backoff retries up to cap (10-20 attempts; default 20).
- Log each attempt in `run_metadata.json`.
- If still failing at cap, emit `FAILED.txt` sentinel for manual rerun.

Policy boundary:
- No quality-based reruns.
- No iterative reruns for content preference.

### 6.4 Missing outputs and denominators
- If text fails after retries: exclude case from text endpoints and report denominator.
- If image fails after retries: keep case for text endpoints; exclude only from image endpoints and report denominator.

## 7. Blinding and Rating Workflow
### 7.1 Blinding
For each `case_id`:
- Randomly assign baseline/enhanced to Output A or B.
- Randomize left-right placement in UI/PDF to reduce side bias.

Rater sees only:
- Original input image
- Output A (clean text + edited image)
- Output B (clean text + edited image)

### 7.2 Rater workload target
- Target 1-2 minutes per case.
- Total target 30-45 minutes plus optional test-retest.

## 8. Rating Instrument
### Q1 - Overall clinical usefulness (primary; A/B/Tie)
Prompt:
- Which output is more clinically useful for fall prevention in this home?

Decision rule:
- Prefer output that better balances appropriateness, feasibility, specificity, and hazard alignment.
- Use Tie only when comparably useful or comparably problematic.

### Q2 - Unsafe/inappropriate recommendation (primary; Yes/No per output)
Yes if recommendation:
- could increase fall risk,
- is clearly infeasible/unsafe,
- or conflicts with typical fall-prevention practice.

### Q3 - Visualization fidelity (secondary; Yes/No per output)
Yes if edited image visibly depicts key described modifications without major unrelated scene distortion.

### Q4 - Visualization introduces hazards or implausible edits (secondary; Yes/No per output)
Yes if edit adds hazards, obstructs pathways, adds clutter, introduces physically impossible changes, or unrelated architectural changes.

### Optional Q5 - Actionability (1-5 Likert per output)
- 1: not actionable
- 3: somewhat actionable
- 5: highly actionable

## 9. Optional Test-Retest Stability
- Re-rate 5 random cases after approximately 1 week.
- Keep blinded and reshuffled.
- Report percent agreement for Q1 and Q2 (optionally Q3/Q4).

## 10. Analysis Plan
### 10.1 Pre-specified denominators
- Q1 preference denominator: cases with both A and B text available.
- Q2 unsafe denominator: outputs with text available.
- Q3/Q4 denominator: outputs with image available.

### 10.2 Primary analyses
- Preference wins/losses/ties for enhanced vs baseline.
- Unsafe recommendation rate by condition.

### 10.3 Secondary analyses
- Fidelity rate by condition.
- Hazard-introducing or implausible image edit rate by condition.
- Optional actionability medians (paired).

### 10.4 Statistics
- Counts and percentages with 95% confidence intervals.
- Optional exploratory sign test for Q1 wins vs losses (ties excluded).

## 11. Ethics and Oversight Statement Template
This study used publicly licensed home-interior images and excluded images with identifiable people or personal information. No patient data were used. The DPT evaluation involved minimal risk and assessed model outputs rather than human subjects. Insert IRB determination, exemption, or institutional guidance as applicable.

## 12. Copy-Paste Methods Block
Design and data sources. We conducted a formative, blinded, paired comparison of outputs generated from 20 publicly licensed lived-in home interior images. Images containing people or identifying information were excluded, and image provenance and licensing were recorded in a manifest (source URL, author, license terms, access date).

Package ablation conditions. We compared a non-optimized baseline prompt with an enhanced multimodal pipeline (Steadi). The enhanced pipeline comprised a structured XML system prompt specifying fall-prevention task structure and constraints, in-context grounding using CDC STEADI patient and caregiver materials (retrieved June 17, 2024), and low-temperature generation (0.15). Both conditions generated text recommendations and an edited image visualization from the original image using the same model endpoints, temperature, and safety filters when feasible.

Expert evaluation. A licensed Doctor of Physical Therapy completed blinded A/B comparisons per image, rating clinical usefulness and unsafe or inappropriate content for text outputs, and fidelity plus hazard-introducing or implausible edits for image outputs. Rater-facing text was standardized using a consistent template to reduce formatting cues. Analyses were descriptive with uncertainty intervals.

## Addendum - Wikimedia Commons One-Shot Ingestion (2026-02-17)
For Wikimedia Commons sourcing, a scripted ingestion path may be used in place of manual per-row entry:
- Provide Commons File-page URLs in `inputs/commons_urls.txt`.
- Run `scripts/download_commons_with_manifest.py` (or `make download-commons`) to download originals and append manifest rows.
- The script records attribution/licensing metadata, SHA-256 hashes, and API JSON snapshots for audit reproducibility.
- Downloader rows are marked `notes_privacy_screened=Y` for curated URL lists; maintain manual curation standards to ensure no faces or identifying information are included.
