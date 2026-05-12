#!/usr/bin/env python3
"""wrapper — delegates to dev_shelf.run_files for backward compatibility."""

from __future__ import annotations

import sys
from pathlib import Path

# Fallback: add project root to path if dev_shelf is not installed
_project_root = Path(__file__).resolve().parents[1]
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

from dev_shelf.run_files import *  # noqa: F401, F403, E402, W0406
