from __future__ import annotations

import argparse
import re
from datetime import datetime, timezone
from typing import Any

from dev_shelf._constants import MODES, PROJECT_CONTEXTS, TASK_TYPE_DESCRIPTIONS, TASK_TYPE_STATUSES, TASK_TYPES
from dev_shelf._time import utc_now
from dev_shelf import workspace as workspace_contract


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


def resolve_project_context(project_context: str, requires_existing_project_analysis: bool = False) -> tuple[str, bool]:
    project_context = project_context or "unknown"
    if project_context not in PROJECT_CONTEXTS:
        raise ValueError(f"unsupported project_context: {project_context}")

    if project_context == "existing_project":
        requires_existing_project_analysis = True
    return project_context, requires_existing_project_analysis


def resolve_task_type_context(
    effective_task_type: str = "general",
    suggested_task_type: str | None = None,
    task_type_status: str = "confirmed",
    task_type_reason: str | None = None,
) -> tuple[str, str | None, str, str | None, str | None]:
    effective_task_type = effective_task_type or "general"
    task_type_status = task_type_status or "confirmed"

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

    task_type_description = task_type_description_for(suggested_task_type or effective_task_type)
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
    *,
    requirement_draft: str | None,
    requirement_confirmation: str | None,
    requirement_confirmed: bool,
    requires_existing_project_analysis: bool,
    include_implementation_plan: bool,
    now: str,
) -> tuple[list[dict[str, Any]], str, str, list[dict[str, Any]], list[str], list[dict[str, Any]]]:
    artifacts: list[dict[str, Any]] = []
    human_gates: list[dict[str, Any]] = []
    confirmed_items: list[dict[str, Any]] = []

    if requirement_draft:
        artifacts.append(
            {
                "artifact_id": "requirement_draft",
                "title": "需求拟定结果",
                "status": "draft",
                "path": requirement_draft,
                "produced_by": "template.requirements-drafting",
                "updated_at": now,
            }
        )

    if requirement_confirmation:
        artifacts.append(
            {
                "artifact_id": "requirement_confirmation_checklist",
                "title": "需求确认清单",
                "status": "approved" if requirement_confirmed else "draft",
                "path": requirement_confirmation,
                "produced_by": "template.requirement-confirmation-checklist",
                "updated_at": now,
            }
        )
        confirmed_items.append(
            {
                "id": "requirement_confirmation_checklist",
                "text": "需求确认清单已导入。",
                "status": "confirmed" if requirement_confirmed else "assumed",
                "confirmed_by": "human" if requirement_confirmed else "ai",
            }
        )
    elif requirement_draft:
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

    if requires_existing_project_analysis:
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

    if requirement_confirmed:
        current_stage = "confirmed_requirement"
        status = "ready_for_next_stage"
        next_allowed = ["skill_selection", "spec_drafting"]
    elif requirement_confirmation:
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


def build_run_state_from_args(
    *,
    project_name: str,
    project_slug: str | None,
    request_summary: str,
    task_type: str,
    task_type_status: str,
    suggested_task_type: str | None,
    task_type_reason: str | None,
    task_type_description: str | None,
    project_context: str,
    requires_existing_project_analysis: bool,
    mode: str,
    run_id: str | None,
    requirement_draft: str | None,
    requirement_confirmation: str | None,
    requirement_confirmed: bool,
    workspace_raw: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if mode not in MODES:
        raise ValueError(f"unsupported mode: {mode}")
    if not requirement_draft and not requirement_confirmation:
        raise ValueError("either requirement_draft or requirement_confirmation is required")
    if requirement_confirmed and not requirement_confirmation:
        raise ValueError("requirement_confirmed requires requirement_confirmation")

    effective_task_type, suggested_task_type, task_type_status, task_type_reason, task_type_description = (
        resolve_task_type_context(
            effective_task_type=task_type,
            suggested_task_type=suggested_task_type,
            task_type_status=task_type_status,
            task_type_reason=task_type_reason,
        )
    )
    project_context, requires_existing_project_analysis = resolve_project_context(
        project_context, requires_existing_project_analysis
    )
    workspace = workspace_contract.normalize_workspace(workspace_raw, project_context)
    now = utc_now()
    run_id = run_id or f"run_{slugify(project_name)}_{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
    selected_units = default_selected_units(
        effective_task_type,
        requires_existing_project_analysis=requires_existing_project_analysis,
    )
    artifacts, current_stage, status, human_gates, next_allowed, confirmed_items = infer_requirement_artifacts(
        requirement_draft=requirement_draft,
        requirement_confirmation=requirement_confirmation,
        requirement_confirmed=requirement_confirmed,
        requires_existing_project_analysis=requires_existing_project_analysis,
        include_implementation_plan="playbook.new-project-from-confirmed-requirement" in selected_units,
        now=now,
    )
    task_type_items, unresolved_items = build_task_type_items(
        effective_task_type=effective_task_type,
        suggested_task_type=suggested_task_type,
        task_type_status=task_type_status,
        task_type_reason=task_type_reason,
        task_type_description=task_type_description,
    )
    confirmed_items.extend(task_type_items)

    history_action = "approve" if requirement_confirmed else "emit_artifact"
    type_summary = (
        f"当前任务分类已确认为 `{effective_task_type}`。"
        if task_type_status == "confirmed"
        else f"AI 初步建议任务分类为 `{suggested_task_type or effective_task_type}`，当前 run 先按 `general` 启动。"
    )
    history_reason = (
        f"初始化运行：需求确认清单已作为已确认输入导入。{type_summary}"
        if requirement_confirmed
        else f"初始化运行：需求确认清单已导入，等待人工确认。{type_summary}"
        if requirement_confirmation
        else f"初始化运行：需求草稿已导入，进入需求拟定阶段。{type_summary}"
    )

    state = {
        "schema_version": "1.0",
        "run_id": run_id,
        "project_name": project_name,
        "project_slug": project_slug or slugify(project_name),
        "request_summary": request_summary,
        "task_type": effective_task_type,
        "task_type_status": task_type_status,
        "suggested_task_type": suggested_task_type,
        "task_type_description": task_type_description,
        "project_context": project_context,
        "requires_existing_project_analysis": requires_existing_project_analysis,
        "mode": mode,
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


# Backward-compatible alias accepting argparse.Namespace
def build_run_state(args: argparse.Namespace) -> dict[str, Any]:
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
        mode=getattr(args, "mode", "standard"),
        run_id=getattr(args, "run_id", None),
        requirement_draft=getattr(args, "requirement_draft", None),
        requirement_confirmation=getattr(args, "requirement_confirmation", None),
        requirement_confirmed=bool(getattr(args, "requirement_confirmed", False)),
        workspace_raw=workspace_raw,
    )
