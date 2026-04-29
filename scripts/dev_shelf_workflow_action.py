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
    continue_enter_stage,
    route_run_state,
    validate_run_dir,
    write_next_packet,
)


def dump_json(data: dict, *, pretty: bool) -> str:
    kwargs = {"ensure_ascii": False}
    if pretty:
        kwargs["indent"] = 2
    return json.dumps(data, **kwargs)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run dev-shelf workflow actions for Gateway/UI integration.")
    parser.add_argument("--pretty", action="store_true", help="Pretty-print JSON output.")
    subparsers = parser.add_subparsers(dest="action", required=True)

    apply_parser = subparsers.add_parser("apply-candidate", help="Dry-run or apply a Gateway event candidate.")
    apply_parser.add_argument("--candidate", required=True, help="Path to gateway-event-candidates.json.")
    apply_parser.add_argument("--index", type=int, help="Zero-based candidate index. Defaults to 0.")
    apply_parser.add_argument("--candidate-id", help="Candidate id. Overrides --index.")
    apply_parser.add_argument("--run-state", help="Path to run-state.json. Inferred from candidate path when omitted.")
    apply_parser.add_argument("--apply", action="store_true", help="Write the event and update run-state.json.")

    route_parser = subparsers.add_parser("route", help="Route a run-state to the next workflow decision.")
    route_parser.add_argument("--run-state", required=True, help="Path to run-state.json.")
    route_parser.add_argument("--manifests-dir", help="Directory containing active manifest JSON files.")

    packet_parser = subparsers.add_parser("write-next-packet", help="Write the next numbered packet pair.")
    packet_parser.add_argument("--run-state", required=True, help="Path to runs/<run_id>/run-state.json.")
    packet_parser.add_argument("--manifests-dir", help="Directory containing active manifest JSON files.")

    continue_parser = subparsers.add_parser(
        "continue-enter-stage",
        help="Apply the current enter_stage packet state event and write the next packet pair.",
    )
    continue_parser.add_argument("--run-state", required=True, help="Path to runs/<run_id>/run-state.json.")
    continue_parser.add_argument("--packet", help="Path to an enter_stage execution packet. Defaults to latest.")
    continue_parser.add_argument("--manifests-dir", help="Directory containing active manifest JSON files.")
    continue_parser.add_argument("--apply", action="store_true", help="Write the stage event, run-state, and packet pair.")

    validate_parser = subparsers.add_parser("validate", help="Validate a runs/<run_id> directory.")
    validate_parser.add_argument("run_dir", help="Path to runs/<run_id>.")

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.action == "apply-candidate":
            result = apply_gateway_candidate(
                candidate_path=Path(args.candidate),
                index=args.index,
                candidate_id=args.candidate_id,
                run_state_path=args.run_state,
                apply=args.apply,
            )
        elif args.action == "route":
            result = route_run_state(
                run_state_path=Path(args.run_state),
                manifests_dir=Path(args.manifests_dir) if args.manifests_dir else None,
            )
        elif args.action == "write-next-packet":
            result = write_next_packet(
                run_state_path=Path(args.run_state),
                manifests_dir=Path(args.manifests_dir) if args.manifests_dir else None,
            )
        elif args.action == "continue-enter-stage":
            result = continue_enter_stage(
                run_state_path=Path(args.run_state),
                packet_path=Path(args.packet) if args.packet else None,
                manifests_dir=Path(args.manifests_dir) if args.manifests_dir else None,
                apply=args.apply,
            )
        elif args.action == "validate":
            result = validate_run_dir(run_dir=Path(args.run_dir))
        else:
            raise AssertionError(f"unhandled action: {args.action}")
    except (OSError, json.JSONDecodeError, WorkflowActionError) as exc:
        print(f"dev-shelf workflow action failed: {exc}", file=sys.stderr)
        return 1

    print(dump_json(result, pretty=args.pretty))
    validation = result.get("validation")
    if isinstance(validation, dict) and validation.get("summary", {}).get("error_count"):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
