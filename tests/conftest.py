"""Pytest bootstrap for reliable local package imports.

Ensures repository root is on sys.path so tests can import modules like
`scripts.validate_manifest` across shells/OS path behaviors.
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
