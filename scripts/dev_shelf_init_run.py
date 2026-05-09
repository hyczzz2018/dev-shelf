#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import dev_shelf_workspace as workspace_contract


TASK_TYPES = {
    "new-project",
    "feature",
    "bugfix",
    "refactor",
    "automation",
    "analysis",
    "structured-llm-app",
    "general",
}
TASK_TYPE_STATUSES = {"tentative", "confirmed"}
PROJECT_CONTEXTS = {"new_project", "existing_project", "unknown"}
TASK_TYPE_DESCRIPTIONS = {
    "new-project": "适合从零启动一个新项目，先明确整体目标、范围、基础结构和首轮交付边界。",
    "feature": "适合在现有项目中新增能力、扩展流程或补齐一段功能链路。",
    "bugfix": "适合定位并修复已有功能中的错误、回归或异常行为。",
    "refactor": "适合在不改变外部行为的前提下，调整结构、分层或可维护性。",
    "automation": "适合把重复的人工作业、批处理或流程编排沉淀成脚本或工作流。",
    "analysis": "适合先做调研、排查、评估或方案比较，暂时不直接进入实现。",
    "structured-llm-app": "适合需要模型调用、结构化输出约束和工程分层的 LLM 应用或功能。",
    "general": "适合当前还无法稳定归类的任务，先按通用流程推进，后续再收敛。",
}
MODES = {"lite", "standard", "strict"}


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", value.strip().lower())
    slug = re.sub(r"_+", "_", slug).strip("_-")
    return slug or "dev_shelf_run"


def default_selected_units(task_type: str, requires_existing_project_analysis: bool = False) -> list[str]:
    if requires_existing_project_analysis:
        return [
            "template.existing-project-analysis",
            "template.spec",
            "template.reuse-decision",
            "template.execution-todo",
        ]

    units = [
        "playbook.new-project-from-confirmed-requirement",
        "template.spec",
        "template.reuse-decision",
        "template.execution-todo",
    ]
    if task_type == "structured-llm-app":
        units.insert(1, "skill.structured-llm-app")
    return units


def task_type_description_for(task_type: str | None) -> str | None:
    if not task_type:
        return None
    return TASK_TYPE_DESCRIPTIONS.get(task_type)


def resolve_project_context(args: argparse.Namespace) -> tuple[str, bool]:
    project_context = getattr(args, "project_context", "unknown") or "unknown"
    if project_context not in PROJECT_CONTEXTS:
        raise ValueError(f"unsupported project_context: {project_context}")

    requires_existing_project_analysis = bool(
        getattr(args, "requires_existing_project_analysis", False)
    )
    if project_context == "existing_project":
        requires_existing_project_analysis = True
    return project_context, requires_existing_project_analysis


def resolve_task_type_context(
    args: argparse.Namespace,
) -> tuple[str, str | None, str, str | None, str | None]:
    effective_task_type = args.task_type or "general"
    suggested_task_type = getattr(args, "suggested_task_type", None)
    task_type_status = getattr(args, "task_type_status", "confirmed")

    if effective_task_type not in TASK_TYPES:
        raise ValueError(f"unsupported task_type: {effective_task_type}")
    if suggested_task_type and suggested_task_type not in TASK_TYPES:
        raise ValueError(f"unsupported suggested_task_type: {suggested_task_type}")
    if task_type_status not in TASK_TYPE_STATUSES:
        raise ValueError(f"unsupported task_type_status: {task_type_status}")

    if task_type_status == "tentative":
        if not suggested_task_type and effective_task_type != "general":
            suggested_task_type = effective_task_type
        effective_task_type = "general"
    else:
        if effective_task_type == "general" and suggested_task_type:
            effective_task_type = suggested_task_type
        suggested_task_type = suggested_task_type or effective_task_type

    suggested_task_type = suggested_task_type or effective_task_type

    task_type_reason = getattr(args, "task_type_reason", None)
    task_type_description = (
        getattr(args, "task_type_description", None)
        or task_type_description_for(suggested_task_type or effective_task_type)
    )
    return (
        effective_task_type,
        suggested_task_type,
        task_type_status,
        task_type_reason,
        task_type_description,
    )


def build_task_type_items(
    *,
    effective_task_type: str,
    suggested_task_type: str | None,
    task_type_status: str,
    task_type_reason: str | None,
    task_type_description: str | None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    confirmed_items: list[dict[str, Any]] = []
    unresolved_items: list[dict[str, Any]] = []

    display_type = suggested_task_type or effective_task_type
    note_parts: list[str] = []
    if task_type_reason:
        note_parts.append(task_type_reason)
    if task_type_description:
        note_parts.append(f"简介：{task_type_description}")

    if task_type_status == "tentative":
        note_parts.append("在任务分类确认前，当前 run 先按 general 路由。")
        item: dict[str, Any] = {
            "id": "task_type_classification",
            "text": f"AI 已给出初步任务分类建议：{display_type}。",
            "status": "assumed",
            "confirmed_by": "ai",
        }
        if note_parts:
            item["note"] = " ".join(note_parts)
        confirmed_items.append(item)
        unresolved_items.append(
            {
                "id": "task_type_confirmation",
                "question": f"当前任务暂定为 `{display_type}`。是否确认按该类型推进？",
                "severity": "low",
            }
        )
        return confirmed_items, unresolved_items

    item = {
        "id": "task_type_classification",
        "text": f"任务类型已确认为 `{effective_task_type}`。",
        "status": "confirmed",
        "confirmed_by": "human",
    }
    if note_parts:
        item["note"] = " ".join(note_parts)
    confirmed_items.append(item)
    return confirmed_items, unresolved_items


def add_initial_workspace_gate(state: dict[str, Any], workspace: dict[str, Any]) -> None:
    status = workspace.get("confirmation_status") or "unconfirmed"
    if status == "unconfirmed":
        state.setdefault("human_gates", []).append(
            workspace_contract.workspace_gate(
                required_for_stage="confirmed_requirement",
                note="workspace 未确认，不能读取或写入真实项目。",
            )
        )
        state["status"] = "awaiting_human"
        return

    gate_status = "approved" if status == "confirmed" else "rejected"
    note = "workspace 已确认。" if status == "confirmed" else "workspace 已被退回。"
    state.setdefault("human_gates", []).append(
        workspace_contract.workspace_gate(
            required_for_stage="confirmed_requirement",
            status=gate_status,
            note=note,
        )
    )
    if status == "rejected":
        state["status"] = "blocked"


def infer_requirement_artifacts(
    args: argparse.Namespace,
    now: str,
    *,
    include_implementation_plan: bool,
) -> tuple[list[dict[str, Any]], str, str, list[dict[str, Any]], list[str], list[dict[str, Any]]]:
    artifacts: list[dict[str, Any]] = []
    human_gates: list[dict[str, Any]] = []
    confirmed_items: list[dict[str, Any]] = []

    if args.requirement_draft:
        artifacts.append(
            {
                "artifact_id": "requirement_draft",
                "title": "需求拟定结果",
                "status": "draft",
                "path": args.requirement_draft,
                "produced_by": "template.requirements-drafting",
                "updated_at": now,
            }
        )

    if args.requirement_confirmation:
        artifacts.append(
            {
                "artifact_id": "requirement_confirmation_checklist",
                "title": "需求确认清单",
                "status": "approved" if args.requirement_confirmed else "draft",
                "path": args.requirement_confirmation,
                "produced_by": "template.requirement-confirmation-checklist",
                "updated_at": now,
            }
        )
        confirmed_items.append(
            {
                "id": "requirement_confirmation_checklist",
                "text": "需求确认清单已导入。",
                "status": "confirmed" if args.requirement_confirmed else "assumed",
                "confirmed_by": "human" if args.requirement_confirmed else "ai",
            }
        )
    elif args.requirement_draft:
        artifacts.append(
            {
                "artifact_id": "requirement_confirmation_checklist",
                "title": "需求确认清单",
                "status": "missing",
            }
        )
        confirmed_items.append(
            {
                "id": "requirement_draft",
                "text": "需求草稿已导入，仍需要继续收敛成需求确认清单。",
                "status": "assumed",
                "confirmed_by": "ai",
            }
        )

    if getattr(args, "requires_existing_project_analysis", False):
        artifacts.append(
            {
                "artifact_id": "existing_project_analysis",
                "title": "现有项目分析",
                "status": "missing",
            }
        )

    if include_implementation_plan:
        artifacts.append(
            {
                "artifact_id": "implementation_plan",
                "title": "书架推进计划",
                "status": "missing",
            }
        )
    artifacts.extend(
        [
            {
                "artifact_id": "spec",
                "title": "项目 spec",
                "status": "missing",
            },
            {
                "artifact_id": "reuse_decision",
                "title": "复用判断",
                "status": "missing",
            },
            {
                "artifact_id": "execution_todo",
                "title": "执行待办",
                "status": "missing",
            },
            {
                "artifact_id": "execution_todo_json",
                "title": "执行待办 JSON companion",
                "status": "missing",
            },
        ]
    )

    if args.requirement_confirmed:
        current_stage = "confirmed_requirement"
        status = "ready_for_next_stage"
        next_allowed = ["skill_selection", "spec_drafting"]
    elif args.requirement_confirmation:
        current_stage = "requirement_confirmation"
        status = "awaiting_human"
        next_allowed = ["confirmed_requirement"]
        human_gates.append(
            {
                "gate_id": "requirement_confirmation_review_1",
                "label": "需求确认清单人工确认",
                "required_for_stage": "confirmed_requirement",
                "status": "pending",
                "owner": "developer",
            }
        )
    else:
        current_stage = "requirements_drafting"
        status = "in_progress"
        next_allowed = ["requirement_confirmation"]

    return artifacts, current_stage, status, human_gates, next_allowed, confirmed_items


def build_run_state(args: argparse.Namespace) -> dict[str, Any]:
    if args.mode not in MODES:
        raise ValueError(f"unsupported mode: {args.mode}")
    if not args.requirement_draft and not args.requirement_confirmation:
        raise ValueError("either --requirement-draft or --requirement-confirmation is required")
    if args.requirement_confirmed and not args.requirement_confirmation:
        raise ValueError("--requirement-confirmed requires --requirement-confirmation")

    (
        effective_task_type,
        suggested_task_type,
        task_type_status,
        task_type_reason,
        task_type_description,
    ) = resolve_task_type_context(args)
    project_context, requires_existing_project_analysis = resolve_project_context(args)
    args.project_context = project_context
    args.requires_existing_project_analysis = requires_existing_project_analysis
    workspace = workspace_contract.normalize_workspace(
        getattr(args, "workspace", None),
        project_context,
    )
    now = utc_now()
    run_id = args.run_id or f"run_{slugify(args.project_name)}_{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
    selected_units = default_selected_units(
        effective_task_type,
        requires_existing_project_analysis=requires_existing_project_analysis,
    )
    artifacts, current_stage, status, human_gates, next_allowed, confirmed_items = infer_requirement_artifacts(
        args,
        now,
        include_implementation_plan="playbook.new-project-from-confirmed-requirement" in selected_units,
    )
    task_type_items, unresolved_items = build_task_type_items(
        effective_task_type=effective_task_type,
        suggested_task_type=suggested_task_type,
        task_type_status=task_type_status,
        task_type_reason=task_type_reason,
        task_type_description=task_type_description,
    )
    confirmed_items.extend(task_type_items)

    history_action = "approve" if args.requirement_confirmed else "emit_artifact"
    type_summary = (
        f"当前任务分类已确认为 `{effective_task_type}`。"
        if task_type_status == "confirmed"
        else f"AI 初步建议任务分类为 `{suggested_task_type or effective_task_type}`，当前 run 先按 `general` 启动。"
    )
    history_reason = (
        f"初始化运行：需求确认清单已作为已确认输入导入。{type_summary}"
        if args.requirement_confirmed
        else f"初始化运行：需求确认清单已导入，等待人工确认。{type_summary}"
        if args.requirement_confirmation
        else f"初始化运行：需求草稿已导入，进入需求拟定阶段。{type_summary}"
    )

    state = {
        "schema_version": "1.0",
        "run_id": run_id,
        "project_name": args.project_name,
        "project_slug": getattr(args, "project_slug", None) or slugify(args.project_name),
        "request_summary": args.request_summary,
        "task_type": effective_task_type,
        "task_type_status": task_type_status,
        "suggested_task_type": suggested_task_type,
        "task_type_description": task_type_description,
        "project_context": project_context,
        "requires_existing_project_analysis": requires_existing_project_analysis,
        "mode": args.mode,
        "current_stage": current_stage,
        "status": status,
        "selected_units": selected_units,
        "confirmed_items": confirmed_items,
        "unresolved_items": unresolved_items,
        "reuse_candidates": [],
        "artifacts": artifacts,
        "human_gates": human_gates,
        "next_allowed": next_allowed,
        "metrics": {
            "requirement_rounds": 1,
            "spec_revisions": 0,
            "todo_revisions": 0,
            "reuse_hit_count": 0,
        },
        "history": [
            {
                "from_stage": None,
                "to_stage": current_stage,
                "action": history_action,
                "actor": "system",
                "reason": history_reason,
                "at": now,
            }
        ],
    }
    if workspace is not None:
        state["workspace"] = workspace
        add_initial_workspace_gate(state, workspace)
    if task_type_reason is not None:
        state["task_type_reason"] = task_type_reason
    return state


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Initialize a dev-shelf run state from a confirmed requirement."
    )
    parser.add_argument(
        "--project-name",
        required=True,
        help="Project or task name.",
    )
    parser.add_argument(
        "--project-slug",
        help="Stable project slug used for docs/run isolation. Defaults to a slugified project name.",
    )
    parser.add_argument(
        "--request-summary",
        required=True,
        help="Short summary of the request.",
    )
    parser.add_argument(
        "--requirement-draft",
        help="Path to the requirement draft. Use this when the requirement still needs iterative clarification.",
    )
    parser.add_argument(
        "--requirement-confirmation",
        help="Path to the requirement confirmation checklist.",
    )
    parser.add_argument(
        "--task-type",
        default="general",
        choices=sorted(TASK_TYPES),
        help="Effective task type used by router trigger matching.",
    )
    parser.add_argument(
        "--suggested-task-type",
        choices=sorted(TASK_TYPES),
        help="AI-suggested task type before human confirmation.",
    )
    parser.add_argument(
        "--task-type-status",
        default="confirmed",
        choices=sorted(TASK_TYPE_STATUSES),
        help="Whether the task type is already confirmed or still tentative.",
    )
    parser.add_argument(
        "--task-type-reason",
        help="Reason for the current task type or AI suggestion.",
    )
    parser.add_argument(
        "--task-type-description",
        help="Short description shown to humans for this task type.",
    )
    parser.add_argument(
        "--project-context",
        default="unknown",
        choices=sorted(PROJECT_CONTEXTS),
        help="Whether the run targets a new project, an existing project, or is still unknown.",
    )
    parser.add_argument(
        "--requires-existing-project-analysis",
        action="store_true",
        help="Require an existing_project_analysis artifact before spec/reuse planning.",
    )
    parser.add_argument(
        "--workspace-json",
        help="Optional path to a workspace JSON object to store in the initial run state.",
    )
    parser.add_argument(
        "--mode",
        default="standard",
        choices=sorted(MODES),
        help="Run strictness mode.",
    )
    parser.add_argument(
        "--run-id",
        help="Optional explicit run id. Must start with run_.",
    )
    parser.add_argument(
        "--requirement-confirmed",
        action="store_true",
        help="Mark the imported requirement confirmation checklist as approved.",
    )
    parser.add_argument(
        "--output",
        help="Path to write the initialized run state. Defaults to stdout.",
    )
    parser.add_argument(
        "--pretty",
        action="store_true",
        help="Pretty-print JSON output.",
    )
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

    kwargs: dict[str, Any] = {"ensure_ascii": False}
    if args.pretty:
        kwargs["indent"] = 2
    output = json.dumps(run_state, **kwargs)

    if args.output:
        Path(args.output).write_text(output + "\n", encoding="utf-8")
    else:
        print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
