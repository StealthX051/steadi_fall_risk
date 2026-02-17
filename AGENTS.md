# Agent Collaboration Contract

## Purpose
This repository supports the Steadi multimodal fall-prevention package ablation study.
All agents must preserve reproducibility, provenance, and documentation continuity.

## Mandatory Living Updates
1. Every implementation task must update `docs/project_status.md` with:
- date
- what changed
- pending blockers
- next 3 concrete tasks

2. Any design decision must add an ADR-style entry in `docs/decisions.md`.

3. Any partial handoff must update `docs/handoff.md` with:
- current branch and working state
- unresolved assumptions
- exact next command(s)

4. If protocol intent changes, update both `docs/study_protocol.md` and `docs/engineering_spec.md`, then add a consistency note to the status entry.

## Reproducibility Rules
- Never commit secrets. Keep real keys in `.env` only.
- Keep `environment.yml` as canonical environment spec.
- Preserve `inputs/manifest.csv` schema and licensing/privacy guardrails.
- Preserve run artifacts and `run_metadata.json` for auditability.

## Data and Safety Guardrails
- Inputs must exclude faces/people and identifying information.
- Do not process images without `derivatives_allowed = Y` and `notes_privacy_screened = Y`.
- Retry only technical failures. Do not rerun generations based on subjective quality.

## Handoff Quality Bar
Before stopping, ensure `docs/handoff.md` includes enough detail for a new agent to continue without re-discovery.
