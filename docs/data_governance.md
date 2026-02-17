# Data Governance and Licensing

## Privacy Screening Checklist (per image)
- No visible faces or people.
- No identifying text (mail, addresses, full names, prescription labels, account numbers).
- No sensitive personal artifacts that could identify household members.
- `notes_privacy_screened` set to `Y` in `inputs/manifest.csv`.

## Licensing and Derivative Use Requirements
- Record source URL, creator, license name, and license URL for every image.
- Confirm derivatives are allowed before use.
- Set `derivatives_allowed` to `Y` only when derivative rights are verified.
- Do not include images with unclear or incompatible derivative licensing.

## Attribution Obligations Process
1. Capture attribution text in `inputs/manifest.csv`.
2. Maintain publication-ready attribution appendix from manifest entries.
3. Track share-alike or additional obligations in project manuscript notes before release.

## Audit Trail Requirements
- Preserve `date_accessed` in the manifest.
- Preserve run artifacts and `run_metadata.json` for each generation.
- Do not delete failed run sentinels (`FAILED.txt`) without manual rerun documentation.
