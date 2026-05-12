#!/usr/bin/env python3
"""CLI wrapper — delegates to dev_shelf.manifest_executor for backward compatibility."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

# Fallback: add project root to path if dev_shelf is not installed
_project_root = Path(__file__).resolve().parents[1]
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

from dev_shelf._json import load_json
from dev_shelf.manifest_executor import *  # noqa: F401, F403, E402
from dev_shelf.manifest_executor import (
    ManifestExecutorError,
    build_packet,
    infer_target,
    load_manifest_index,
    markdown_packet,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build an execution packet for a dev-shelf manifest or stage target."
    )
    parser.add_argument("--run-state", required=True, help="Path to the run state JSON file.")
    parser.add_argument("--target", help="Manifest id or stage target, e.g. template.spec or stage.execution.")
    parser.add_argument("--router-result", help="Path to a JSON result emitted by dev_shelf_router.py.")
    parser.add_argument(
        "--manifests-dir",
        default="schemas/manifests",
        help="Directory containing active manifest JSON files.",
    )
    parser.add_argument("--format", choices=["json", "markdown"], default="json", help="Output format.")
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

    try:
        run_state = load_json(run_state_path)
        manifests = load_manifest_index(manifests_dir)
        target, router_result = infer_target(args)
        packet = build_packet(run_state, target, router_result, manifests)
    except (json.JSONDecodeError, ManifestExecutorError) as exc:
        print(f"manifest executor failed: {exc}", file=sys.stderr)
        return 1

    if args.format == "markdown":
        print(markdown_packet(packet))
    else:
        kwargs: dict[str, Any] = {"ensure_ascii": False}
        if args.pretty:
            kwargs["indent"] = 2
        print(json.dumps(packet, **kwargs))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
