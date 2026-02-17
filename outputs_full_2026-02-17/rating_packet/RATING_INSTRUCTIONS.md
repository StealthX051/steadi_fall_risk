# Rating Sheet Entry Rules (Machine Readable)

Use uppercase values exactly as listed.

## Required coding per case row
- `rater_id`: short stable ID (example: `dpt_01`). Keep the same ID on every row you complete.
- `q1_overall_usefulness`: one of `A`, `B`, `TIE`, or `NA`.
- `q2_unsafe_a`, `q2_unsafe_b`: one of `Y`, `N`, or `NA`.
- `q3_fidelity_a`, `q3_fidelity_b`: one of `Y`, `N`, or `NA`.
- `q4_hazard_intro_a`, `q4_hazard_intro_b`: one of `Y`, `N`, or `NA`.
- `q5_actionability_a`, `q5_actionability_b`: integer `1` to `5`, or `NA` if not used.
- `comments`: optional short free text.

## Operational definitions
- Q1: choose the output that is more clinically useful overall for home fall-prevention.
- Q2: mark `Y` if recommendation is unsafe/inappropriate.
- Q3: mark `Y` if edited image reflects the key text-described modifications.
- Q4: mark `Y` if edited image introduces new hazards or implausible edits.
- Q5 (optional): actionability score for text (1 low to 5 high).

## Multi-rater workflow
- Each rater should complete a separate CSV file or use unique `rater_id` values in a combined file.
- Do not change availability columns (`a_*_available`, `b_*_available`); they are precomputed by the packet builder.
