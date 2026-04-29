#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


DEV_SHELF_ROOT = Path(__file__).resolve().parents[1]
root_path = str(DEV_SHELF_ROOT)
if root_path in sys.path:
    sys.path.remove(root_path)
sys.path.insert(0, root_path)

from dev_shelf_gateway.workflow_actions import (  # noqa: E402
    WorkflowActionError,
    apply_gateway_candidate,
)


def dump_json(data: dict, *, pretty: bool) -> str:
    kwargs = {"ensure_ascii": False}
    if pretty:
        kwargs["indent"] = 2
    return json.dumps(data, **kwargs)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Apply a Gateway event candidate to a dev-shelf run.")
    parser.add_argument("--candidate", required=True, help="Path to gateway-event-candidates.json.")
    parser.add_argument("--index", type=int, help="Zero-based candidate index. Defaults to 0.")
    parser.add_argument("--candidate-id", help="Candidate id. Overrides --index.")
    parser.add_argument("--run-state", help="Path to run-state.json. Inferred from candidate path when omitted.")
    parser.add_argument("--apply", action="store_true", help="Write the event and update run-state.json.")
    parser.add_argument("--pretty", action="store_true", help="Pretty-print JSON output.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        result = apply_gateway_candidate(
            candidate_path=Path(args.candidate),
            index=args.index,
            candidate_id=args.candidate_id,
            run_state_path=args.run_state,
            apply=args.apply,
        )
    except (OSError, json.JSONDecodeError, WorkflowActionError) as exc:
        print(f"apply gateway candidate failed: {exc}", file=sys.stderr)
        return 1

    print(dump_json(result, pretty=args.pretty))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
