PYTHON ?= python
MANIFEST ?= inputs/manifest.csv
OUTDIR ?= outputs
RATINGS ?= outputs/rating_packet/ratings_filled.csv
KEY ?= outputs/rating_packet/key_hidden.json
COMMONS_URLS ?= inputs/commons_urls.txt
GROUNDING_MANIFEST ?= grounding/steadi_sources.csv
GROUNDING_DIR ?= grounding/pdfs
PACKET_PDF ?= outputs/rating_packet/rating_packet.pdf

.PHONY: help download-commons sync-grounding validate-manifest run-ablation make-rating-packet export-rating-pdf analyze-ratings test

help:
	@echo "Targets:"
	@echo "  download-commons   Download Wikimedia Commons files + metadata into manifest"
	@echo "  sync-grounding     Sync grounding manifest from local PDF folder"
	@echo "  validate-manifest  Validate inputs/manifest.csv"
	@echo "  run-ablation       Run baseline vs enhanced generation pipeline"
	@echo "  make-rating-packet Build blinded A/B packet and rating sheet"
	@echo "  export-rating-pdf  Export a single shareable PDF packet for raters"
	@echo "  analyze-ratings    Summarize filled ratings"
	@echo "  test               Run pytest"

download-commons:
	$(PYTHON) scripts/download_commons_with_manifest.py $(COMMONS_URLS) --manifest $(MANIFEST)

sync-grounding:
	$(PYTHON) scripts/sync_grounding_manifest.py --manifest $(GROUNDING_MANIFEST) --pdf_dir $(GROUNDING_DIR)

validate-manifest:
	$(PYTHON) scripts/validate_manifest.py --manifest $(MANIFEST)

run-ablation:
	$(PYTHON) scripts/run_ablation.py --manifest $(MANIFEST) --outdir $(OUTDIR)

make-rating-packet:
	$(PYTHON) scripts/make_rating_packet.py --outputs_dir $(OUTDIR)

export-rating-pdf:
	$(PYTHON) scripts/export_rating_packet_pdf.py --outputs_dir $(OUTDIR) --packet_dir $(OUTDIR)/rating_packet --pdf_path $(PACKET_PDF)

analyze-ratings:
	$(PYTHON) scripts/analyze_ratings.py --ratings $(RATINGS) --key $(KEY)

test:
	pytest -q
