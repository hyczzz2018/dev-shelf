#!/usr/bin/env python3
"""CLI wrapper — delegates to dev_shelf.router for backward compatibility."""

from __future__ import annotations

import sys
from pathlib import Path

# Fallback: add project root to path if dev_shelf is not installed
_project_root = Path(__file__).resolve().parents[1]
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from dev_shelf._json import load_json
from dev_shelf.router import *  # noqa: F401, F403, E402
from dev_shelf.router import load_manifests, route_run_state


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Route a dev-shelf run state to the next manifest or stage."
    )
    parser.add_argument("--run-state", required=True, help="Path to the run state JSON file.")
    parser.add_argument(
        "--manifests-dir",
        default="schemas/manifests",
        help="Directory containing active manifest JSON files.",
    )
    parser.add_argument("--pretty", action="store_true", help="Pretty-print JSON output.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    run_state_path = Path(args.run_state)
    manifests_dir = Path(args.manifests_dir)

    if not run_state_path.exists():
        print(f"run state not found: {run_state_path}", file=sys.stderr)
        return 1

    if not manifests_dir.exists():
        print(f"manifests dir not found: {manifests_dir}", file=sys.stderr)
        return 1

    run_state = load_json(run_state_path)
    manifests = load_manifests(manifests_dir)
    result = route_run_state(run_state, manifests)

    dump_kwargs = {"ensure_ascii": False}
    if args.pretty:
        dump_kwargs["indent"] = 2
    print(json.dumps(result, **dump_kwargs))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
