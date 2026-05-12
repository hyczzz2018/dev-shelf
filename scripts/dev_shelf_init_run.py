#!/usr/bin/env python3
"""CLI wrapper — delegates to dev_shelf.init_run for backward compatibility."""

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

from dev_shelf._constants import MODES, PROJECT_CONTEXTS, TASK_TYPE_DESCRIPTIONS, TASK_TYPE_STATUSES, TASK_TYPES
from dev_shelf._json import dump_json
from dev_shelf._time import utc_now
from dev_shelf import workspace as workspace_contract
from dev_shelf.init_run import (
    add_initial_workspace_gate,
    build_run_state_from_args,
    build_task_type_items,
    default_selected_units,
    infer_requirement_artifacts as _infer_requirement_artifacts,
    resolve_project_context,
    resolve_task_type_context,
    slugify,
    task_type_description_for,
)

# Re-export for backward compatibility
# (other scripts do `import dev_shelf_init_run as init_run; init_run.TASK_TYPES`)

# -- adapter: old argparse.Namespace-based API --------


def infer_requirement_artifacts(
    args: argparse.Namespace,
    now: str,
    *,
    include_implementation_plan: bool,
) -> tuple[list[dict[str, Any]], str, str, list[dict[str, Any]], list[str], list[dict[str, Any]]]:
    return _infer_requirement_artifacts(
        requirement_draft=getattr(args, "requirement_draft", None),
        requirement_confirmation=getattr(args, "requirement_confirmation", None),
        requirement_confirmed=bool(getattr(args, "requirement_confirmed", False)),
        requires_existing_project_analysis=bool(getattr(args, "requires_existing_project_analysis", False)),
        include_implementation_plan=include_implementation_plan,
        now=now,
    )


def build_run_state(args: argparse.Namespace) -> dict[str, Any]:
    if args.mode not in MODES:
        raise ValueError(f"unsupported mode: {args.mode}")
    if not args.requirement_draft and not args.requirement_confirmation:
        raise ValueError("either --requirement-draft or --requirement-confirmation is required")
    if args.requirement_confirmed and not args.requirement_confirmation:
        raise ValueError("--requirement-confirmed requires --requirement-confirmation")

    workspace_raw = getattr(args, "workspace", None)
    return build_run_state_from_args(
        project_name=args.project_name,
        project_slug=getattr(args, "project_slug", None),
        request_summary=args.request_summary,
        task_type=getattr(args, "task_type", "general"),
        task_type_status=getattr(args, "task_type_status", "confirmed"),
        suggested_task_type=getattr(args, "suggested_task_type", None),
        task_type_reason=getattr(args, "task_type_reason", None),
        task_type_description=getattr(args, "task_type_description", None),
        project_context=getattr(args, "project_context", "unknown"),
        requires_existing_project_analysis=bool(getattr(args, "requires_existing_project_analysis", False)),
        mode=args.mode,
        run_id=getattr(args, "run_id", None),
        requirement_draft=getattr(args, "requirement_draft", None),
        requirement_confirmation=getattr(args, "requirement_confirmation", None),
        requirement_confirmed=bool(getattr(args, "requirement_confirmed", False)),
        workspace_raw=workspace_raw,
    )


# -- CLI -----------------------------------------------------


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Initialize a dev-shelf run state from a confirmed requirement."
    )
    parser.add_argument("--project-name", required=True, help="Project or task name.")
    parser.add_argument("--project-slug", help="Stable project slug used for docs/run isolation.")
    parser.add_argument("--request-summary", required=True, help="Short summary of the request.")
    parser.add_argument("--requirement-draft", help="Path to the requirement draft.")
    parser.add_argument("--requirement-confirmation", help="Path to the requirement confirmation checklist.")
    parser.add_argument("--task-type", default="general", choices=sorted(TASK_TYPES))
    parser.add_argument("--suggested-task-type", choices=sorted(TASK_TYPES))
    parser.add_argument("--task-type-status", default="confirmed", choices=sorted(TASK_TYPE_STATUSES))
    parser.add_argument("--task-type-reason", help="Reason for the current task type.")
    parser.add_argument("--task-type-description", help="Short description for this task type.")
    parser.add_argument("--project-context", default="unknown", choices=sorted(PROJECT_CONTEXTS))
    parser.add_argument("--requires-existing-project-analysis", action="store_true")
    parser.add_argument("--workspace-json", help="Optional path to a workspace JSON object.")
    parser.add_argument("--mode", default="standard", choices=sorted(MODES))
    parser.add_argument("--run-id", help="Optional explicit run id. Must start with run_.")
    parser.add_argument("--requirement-confirmed", action="store_true")
    parser.add_argument("--output", help="Path to write the initialized run state.")
    parser.add_argument("--pretty", action="store_true", help="Pretty-print JSON output.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.run_id and not args.run_id.startswith("run_"):
        print("run id must start with run_", file=sys.stderr)
        return 1
    if args.workspace_json:
        try:
            with Path(args.workspace_json).open("r", encoding="utf-8") as fh:
                args.workspace = json.load(fh)
        except (OSError, json.JSONDecodeError) as exc:
            print(f"failed to load workspace json: {exc}", file=sys.stderr)
            return 1
    else:
        args.workspace = None

    try:
        run_state = build_run_state(args)
    except (ValueError, workspace_contract.WorkspaceError) as exc:
        print(f"init run failed: {exc}", file=sys.stderr)
        return 1

    output = dump_json(run_state, pretty=args.pretty)

    if args.output:
        Path(args.output).write_text(output + "\n", encoding="utf-8")
    else:
        print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
