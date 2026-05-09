#!/usr/bin/env python3
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Any

import dev_shelf_run_files as run_files
import dev_shelf_state_updater as updater
import dev_shelf_workspace as workspace_contract


class EmitEventError(ValueError):
    pass


def digits_from_timestamp(raw: str) -> str:
    digits = re.sub(r"\D", "", raw)
    return digits[:14] if digits else ""


def generated_event_id(parts: list[str], at: str) -> str:
    timestamp = digits_from_timestamp(at) or digits_from_timestamp(updater.utc_now())
    slug_parts = [run_files.slugify_fragment(part, default="event") for part in parts if part]
    slug_parts.append(timestamp or "event")
    return "evt_" + "_".join(slug_parts)


def write_json_file(path: Path, data: dict[str, Any], *, pretty: bool) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(run_files.dump_json(data, pretty) + "\n", encoding="utf-8")
    return path


def build_common_event(args: argparse.Namespace, *, event_type: str, id_parts: list[str]) -> dict[str, Any]:
    at = args.at or updater.utc_now()
    event = {
        "schema_version": "1.0",
        "event_id": args.event_id or generated_event_id(id_parts, at),
        "event_type": event_type,
        "actor": args.actor,
        "at": at,
    }
    if args.note:
        event["note"] = args.note
    return event


def build_artifact_event(args: argparse.Namespace) -> dict[str, Any]:
    event = build_common_event(
        args,
        event_type="artifact_status_changed",
        id_parts=["artifact", args.artifact_id, args.artifact_status],
    )
    event["artifact_id"] = args.artifact_id
    event["artifact_status"] = args.artifact_status
    if args.title:
        event["title"] = args.title
    if args.path:
        event["path"] = args.path
    if args.produced_by:
        event["produced_by"] = args.produced_by
    if args.feedback_path:
        event["feedback_path"] = args.feedback_path
    if args.feedback_id:
        event["feedback_id"] = args.feedback_id
    if args.artifact_revision_id:
        event["artifact_revision_id"] = args.artifact_revision_id
    return event


def build_gate_event(args: argparse.Namespace) -> dict[str, Any]:
    event = build_common_event(
        args,
        event_type="gate_status_changed",
        id_parts=["gate", args.gate_id, args.gate_status],
    )
    event["gate_id"] = args.gate_id
    event["gate_status"] = args.gate_status
    if args.label:
        event["label"] = args.label
    if args.required_for_stage:
        event["required_for_stage"] = args.required_for_stage
    if args.owner:
        event["owner"] = args.owner
    if args.decision_note:
        event["decision_note"] = args.decision_note
    return event


def build_stage_event(args: argparse.Namespace) -> dict[str, Any]:
    event = build_common_event(
        args,
        event_type="stage_entered",
        id_parts=["enter", args.stage],
    )
    event["stage"] = args.stage
    event["run_status"] = args.run_status or ("completed" if args.stage == "completed" else "in_progress")
    if args.next_allowed:
        event["next_allowed"] = args.next_allowed
    return event


def build_task_type_event(args: argparse.Namespace) -> dict[str, Any]:
    if not args.task_type and not args.suggested_task_type:
        raise EmitEventError("task-type event requires --task-type or --suggested-task-type")
    event = build_common_event(
        args,
        event_type="task_type_classified",
        id_parts=["task-type", args.task_type_status, args.task_type or args.suggested_task_type or "general"],
    )
    event["task_type_status"] = args.task_type_status
    if args.task_type:
        event["task_type"] = args.task_type
    if args.suggested_task_type:
        event["suggested_task_type"] = args.suggested_task_type
    if args.task_type_reason:
        event["task_type_reason"] = args.task_type_reason
    if args.task_type_description:
        event["task_type_description"] = args.task_type_description
    if args.project_context:
        event["project_context"] = args.project_context
    if args.requires_existing_project_analysis is not None:
        event["requires_existing_project_analysis"] = args.requires_existing_project_analysis
    return event


def build_workspace_event(args: argparse.Namespace) -> dict[str, Any]:
    event = build_common_event(
        args,
        event_type="workspace_status_changed",
        id_parts=["workspace", args.workspace_status],
    )
    event["workspace_status"] = args.workspace_status
    workspace: dict[str, Any] = {}
    if args.workspace_json:
        workspace = updater.load_json(Path(args.workspace_json))
    for field in ["kind", "root_path", "project_path", "existing_project_path", "note"]:
        value = getattr(args, field)
        if value is not None:
            workspace[field] = value
    if args.allow_create_project_dir:
        workspace["allow_create_project_dir"] = True
    if args.allowed_read_path:
        workspace["allowed_read_paths"] = args.allowed_read_path
    if args.allowed_write_path:
        workspace["allowed_write_paths"] = args.allowed_write_path
    if workspace:
        event["workspace"] = workspace
    if args.decision_note:
        event["decision_note"] = args.decision_note
    return event


def build_rollback_event(args: argparse.Namespace) -> dict[str, Any]:
    event = build_common_event(
        args,
        event_type="rollback_requested",
        id_parts=["rollback", args.rollback_to],
    )
    event["rollback_to"] = args.rollback_to
    event["reason"] = args.reason
    return event


def build_event(args: argparse.Namespace) -> dict[str, Any]:
    if args.command == "artifact":
        return build_artifact_event(args)
    if args.command == "gate":
        return build_gate_event(args)
    if args.command == "stage":
        return build_stage_event(args)
    if args.command == "task-type":
        return build_task_type_event(args)
    if args.command == "workspace":
        return build_workspace_event(args)
    if args.command == "rollback":
        return build_rollback_event(args)
    raise EmitEventError(f"unsupported command: {args.command}")


def add_common_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--run-state",
        required=True,
        help="Path to the run-state.json file used for validation and optional state update.",
    )
    parser.add_argument(
        "--actor",
        required=True,
        choices=["human", "ai", "system"],
        help="Actor responsible for the event.",
    )
    parser.add_argument(
        "--event-id",
        help="Optional explicit event id. Defaults to an auto-generated evt_* id.",
    )
    parser.add_argument(
        "--at",
        help="Optional event timestamp in ISO-8601 format. Defaults to current UTC time.",
    )
    parser.add_argument(
        "--note",
        help="Optional shared note field written into the event.",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Apply the event to the run state and write the updated state back to disk.",
    )
    parser.add_argument(
        "--output-state",
        help="Optional path for the updated run state when --apply is used. Defaults to overwriting --run-state.",
    )
    parser.add_argument(
        "--output-event",
        help="Optional additional path to write the event JSON.",
    )
    parser.add_argument(
        "--pretty",
        action="store_true",
        help="Pretty-print JSON output.",
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Create a structured dev-shelf state event without hand-writing JSON."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    artifact = subparsers.add_parser("artifact", help="Emit an artifact_status_changed event.")
    add_common_arguments(artifact)
    artifact.add_argument("--artifact-id", required=True)
    artifact.add_argument("--artifact-status", required=True, choices=sorted(updater.ARTIFACT_STATUSES))
    artifact.add_argument("--title")
    artifact.add_argument("--path")
    artifact.add_argument("--produced-by")
    artifact.add_argument("--feedback-path")
    artifact.add_argument("--feedback-id")
    artifact.add_argument("--artifact-revision-id")

    gate = subparsers.add_parser("gate", help="Emit a gate_status_changed event.")
    add_common_arguments(gate)
    gate.add_argument("--gate-id", required=True)
    gate.add_argument("--gate-status", required=True, choices=sorted(updater.GATE_STATUSES))
    gate.add_argument("--label")
    gate.add_argument("--required-for-stage")
    gate.add_argument("--owner")
    gate.add_argument("--decision-note")

    stage = subparsers.add_parser("stage", help="Emit a stage_entered event.")
    add_common_arguments(stage)
    stage.add_argument("--stage", required=True)
    stage.add_argument("--run-status", choices=sorted(updater.RUN_STATUSES))
    stage.add_argument("--next-allowed", nargs="*")

    task_type = subparsers.add_parser("task-type", help="Emit a task_type_classified event.")
    add_common_arguments(task_type)
    task_type.add_argument("--task-type-status", required=True, choices=sorted(updater.TASK_TYPE_STATUSES))
    task_type.add_argument("--task-type")
    task_type.add_argument("--suggested-task-type")
    task_type.add_argument("--task-type-reason")
    task_type.add_argument("--task-type-description")
    task_type.add_argument("--project-context", choices=sorted(updater.PROJECT_CONTEXTS))
    task_type.add_argument(
        "--requires-existing-project-analysis",
        dest="requires_existing_project_analysis",
        action="store_true",
        help="Mark this run as requiring existing_project_analysis before spec/reuse planning.",
    )
    task_type.add_argument(
        "--no-requires-existing-project-analysis",
        dest="requires_existing_project_analysis",
        action="store_false",
        help="Mark this run as not requiring existing_project_analysis.",
    )
    task_type.set_defaults(requires_existing_project_analysis=None)

    workspace = subparsers.add_parser("workspace", help="Emit a workspace_status_changed event.")
    add_common_arguments(workspace)
    workspace.add_argument("--workspace-status", required=True, choices=sorted(workspace_contract.WORKSPACE_STATUSES))
    workspace.add_argument("--workspace-json", help="Path to a JSON object containing workspace fields.")
    workspace.add_argument("--kind", choices=sorted(workspace_contract.WORKSPACE_KINDS))
    workspace.add_argument("--root-path")
    workspace.add_argument("--project-path")
    workspace.add_argument("--existing-project-path")
    workspace.add_argument("--allow-create-project-dir", action="store_true")
    workspace.add_argument("--allowed-read-path", action="append")
    workspace.add_argument("--allowed-write-path", action="append")
    workspace.add_argument("--decision-note")

    rollback = subparsers.add_parser("rollback", help="Emit a rollback_requested event.")
    add_common_arguments(rollback)
    rollback.add_argument("--rollback-to", required=True)
    rollback.add_argument("--reason", required=True)

    return parser.parse_args()


def main() -> int:
    args = parse_args()
    run_state_path = Path(args.run_state)
    if not run_state_path.exists():
        print(f"run state not found: {run_state_path}", file=sys.stderr)
        return 1
    if args.output_state and not args.apply:
        print("--output-state requires --apply", file=sys.stderr)
        return 1

    try:
        run_state = updater.load_json(run_state_path)
        event = build_event(args)
        validated_state = updater.apply_event(run_state, event)
    except (EmitEventError, updater.StateUpdateError, ValueError) as exc:
        print(f"emit event failed: {exc}", file=sys.stderr)
        return 1

    custom_event_path = Path(args.output_event) if args.output_event else None

    if not args.apply:
        if custom_event_path:
            write_json_file(custom_event_path, event, pretty=True)
            print(
                run_files.dump_json(
                    {
                        "status": "written",
                        "event_id": event["event_id"],
                        "event_type": event["event_type"],
                        "event_path": str(custom_event_path),
                    },
                    args.pretty,
                )
            )
        else:
            print(run_files.dump_json(event, args.pretty))
        return 0

    output_state_path = Path(args.output_state) if args.output_state else run_state_path
    output_state_path.parent.mkdir(parents=True, exist_ok=True)
    output_state_path.write_text(updater.dump_json(validated_state, True) + "\n", encoding="utf-8")

    run_dir = run_files.resolve_run_dir(output_state_path) or run_files.resolve_run_dir(run_state_path)
    recorded_event_path: Path | None = None
    if run_dir is not None:
        recorded_event_path = run_files.write_event(run_dir, event, pretty=True)

    if custom_event_path:
        if recorded_event_path is None or custom_event_path.resolve() != recorded_event_path.resolve():
            write_json_file(custom_event_path, event, pretty=True)

    print(
        run_files.dump_json(
            {
                "status": "applied",
                "event_id": event["event_id"],
                "event_type": event["event_type"],
                "run_state_path": str(output_state_path),
                "recorded_event_path": str(recorded_event_path) if recorded_event_path else None,
                "output_event_path": str(custom_event_path) if custom_event_path else None,
                "current_stage": validated_state.get("current_stage"),
                "run_status": validated_state.get("status"),
            },
            args.pretty,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
