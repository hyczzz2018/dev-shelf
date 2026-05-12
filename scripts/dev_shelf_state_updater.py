#!/usr/bin/env python3
"""CLI wrapper — delegates to dev_shelf.state_updater for backward compatibility."""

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

from dev_shelf._json import dump_json, load_json
from dev_shelf import run_files
from dev_shelf.state_updater import *  # noqa: F401, F403, E402
from dev_shelf.state_updater import StateUpdateError, apply_event


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Apply a structured event to a dev-shelf run state."
    )
    parser.add_argument("--run-state", required=True, help="Path to the run state JSON file.")
    parser.add_argument("--event", required=True, help="Path to the state event JSON file.")
    parser.add_argument("--output", help="Path to write the updated run state.")
    parser.add_argument(
        "--record-event",
        action="store_true",
        help="Record the event into the run's events/ directory.",
    )
    parser.add_argument("--pretty", action="store_true", help="Pretty-print JSON output.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    run_state_path = Path(args.run_state)
    event_path = Path(args.event)

    if not run_state_path.exists():
        print(f"run state not found: {run_state_path}", file=sys.stderr)
        return 1
    if not event_path.exists():
        print(f"event not found: {event_path}", file=sys.stderr)
        return 1
    output_path = Path(args.output) if args.output else None

    record_run_dir: Path | None = None
    if args.record_event:
        record_run_dir = None
        if output_path is not None:
            record_run_dir = run_files.resolve_run_dir(output_path)
        if record_run_dir is None:
            record_run_dir = run_files.resolve_run_dir(run_state_path)
        if record_run_dir is None:
            print("--record-event requires --run-state or --output to point to runs/<run_id>/run-state.json", file=sys.stderr)
            return 1

    try:
        run_state = load_json(run_state_path)
        event = load_json(event_path)
        updated_state = apply_event(run_state, event)
    except (json.JSONDecodeError, StateUpdateError) as exc:
        print(f"state update failed: {exc}", file=sys.stderr)
        return 1

    output = dump_json(updated_state, pretty=args.pretty)
    if output_path:
        output_path.write_text(output + "\n", encoding="utf-8")
    else:
        print(output)

    if args.record_event:
        assert record_run_dir is not None
        canonical_events_dir = record_run_dir / "events"
        if event_path.parent != canonical_events_dir or not run_files.is_numbered_file(event_path):
            run_files.write_event(record_run_dir, event, pretty=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
