#!/usr/bin/env python3
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

import dev_shelf_wait_for_confirmation as wait_for_confirmation


RUN_ID_RE = re.compile(r"^run_[a-z0-9_-]+$")
DEFAULT_DEV_SHELF_ROOT = Path(__file__).resolve().parents[1]


class ResumeRunError(ValueError):
    pass


def resolve_dev_shelf_root(raw_root: str | None) -> Path:
    configured = raw_root or os.getenv("DEV_SHELF_ROOT")
    base = Path(configured).expanduser() if configured else DEFAULT_DEV_SHELF_ROOT
    return base.resolve()


def resolve_run_state_path(dev_shelf_root: Path, run_id: str) -> Path:
    if not RUN_ID_RE.fullmatch(run_id):
        raise ResumeRunError(f"invalid run id: {run_id}")
    run_state_path = dev_shelf_root / "runs" / run_id / "run-state.json"
    if not run_state_path.exists():
        raise ResumeRunError(f"run state not found: {run_state_path}")
    return run_state_path


def resolve_manifests_dir(raw_manifests_dir: str | None) -> Path:
    if raw_manifests_dir:
        path = Path(raw_manifests_dir).expanduser()
        return path if path.is_absolute() else (DEFAULT_DEV_SHELF_ROOT / path).resolve()
    return (DEFAULT_DEV_SHELF_ROOT / "schemas" / "manifests").resolve()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Resume a dev-shelf run from human confirmation using only the run id."
    )
    parser.add_argument("--run-id", required=True, help="Run id, for example run_demo_001.")
    parser.add_argument(
        "--dev-shelf-root",
        help="Optional dev-shelf root. Defaults to DEV_SHELF_ROOT or the current repository root.",
    )
    parser.add_argument(
        "--manifests-dir",
        help="Optional manifests directory. Defaults to <dev-shelf-root>/schemas/manifests.",
    )
    parser.add_argument(
        "--poll-interval",
        type=float,
        default=1.0,
        help="Polling interval in seconds while waiting for confirmation.",
    )
    parser.add_argument(
        "--settle-seconds",
        type=float,
        default=1.5,
        help="Grace period for an external writer to produce the next packet after confirmation.",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        help="Optional maximum wait time in seconds. Exits with code 124 on timeout.",
    )
    parser.add_argument(
        "--format",
        choices=["json", "markdown"],
        default="json",
        help="Stdout format after resuming.",
    )
    parser.add_argument("--pretty", action="store_true", help="Pretty-print JSON output.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        dev_shelf_root = resolve_dev_shelf_root(args.dev_shelf_root)
        run_state_path = resolve_run_state_path(dev_shelf_root, args.run_id)
        manifests_dir = resolve_manifests_dir(args.manifests_dir)
        final_state, packet, resume_source = wait_for_confirmation.wait_for_confirmation_and_resume(
            run_state_path=run_state_path,
            manifests_dir=manifests_dir,
            poll_interval=args.poll_interval,
            settle_seconds=args.settle_seconds,
            timeout=args.timeout,
        )
    except wait_for_confirmation.WaitTimeoutError as exc:
        print(f"resume run timed out: {exc}", file=sys.stderr)
        return 124
    except (ResumeRunError, wait_for_confirmation.WaitForConfirmationError) as exc:
        print(f"resume run failed: {exc}", file=sys.stderr)
        return 1

    print(
        wait_for_confirmation.render_resume_result(
            run_state=final_state,
            packet=packet,
            resume_source=resume_source,
            output_format=args.format,
            pretty=args.pretty,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
