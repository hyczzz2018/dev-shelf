#!/usr/bin/env python3
from __future__ import annotations

import argparse
import copy
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import dev_shelf_init_run as init_run
import dev_shelf_run_files as run_files
import dev_shelf_workspace as workspace_contract


ARTIFACT_STATUSES = {"missing", "draft", "in_review", "approved", "rejected", "done"}
GATE_STATUSES = {"pending", "approved", "rejected", "waived"}
TASK_TYPES = init_run.TASK_TYPES
TASK_TYPE_STATUSES = init_run.TASK_TYPE_STATUSES
PROJECT_CONTEXTS = init_run.PROJECT_CONTEXTS
RUN_STATUSES = {
    "in_progress",
    "awaiting_human",
    "blocked",
    "ready_for_next_stage",
    "completed",
    "rolled_back",
    "cancelled",
}
CONFIRMATION_GATES = {
    "existing_project_analysis": {
        "label": "现有项目分析人工确认",
        "required_for_stage": "spec_drafting",
    },
    "spec": {
        "label": "spec 人工确认",
        "required_for_stage": "reuse_decision",
    },
    "reuse_decision": {
        "label": "复用判断人工确认",
        "required_for_stage": "implementation_planning",
    },
    "execution_todo": {
        "label": "执行待办人工确认",
        "required_for_stage": "execution",
    },
    "review_report": {
        "label": "复查报告人工确认",
        "required_for_stage": "completed",
    },
}
HISTORY_ACTIONS = {
    "artifact_status_changed": {
        "approved": "approve",
        "rejected": "reject",
        "missing": "emit_artifact",
        "draft": "emit_artifact",
        "in_review": "emit_artifact",
        "done": "emit_artifact",
    },
    "gate_status_changed": {
        "approved": "approve",
        "waived": "approve",
        "rejected": "reject",
        "pending": "block",
    },
}


class StateUpdateError(ValueError):
    pass


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def dump_json(data: dict[str, Any], pretty: bool) -> str:
    kwargs: dict[str, Any] = {"ensure_ascii": False}
    if pretty:
        kwargs["indent"] = 2
    return json.dumps(data, **kwargs)


def require_event_fields(event: dict[str, Any], fields: list[str]) -> None:
    missing = [field for field in fields if not event.get(field)]
    if missing:
        raise StateUpdateError(f"missing required event field(s): {', '.join(missing)}")


def validate_common_event(event: dict[str, Any]) -> None:
    if event.get("schema_version") != "1.0":
        raise StateUpdateError("event schema_version must be 1.0")
    if event.get("actor") not in {"human", "ai", "system"}:
        raise StateUpdateError("event actor must be one of: human, ai, system")
    if event.get("event_type") not in {
        "artifact_status_changed",
        "gate_status_changed",
        "stage_entered",
        "rollback_requested",
        "task_type_classified",
        "workspace_status_changed",
    }:
        raise StateUpdateError("unsupported event_type")


def artifact_index(state: dict[str, Any]) -> dict[str, int]:
    return {
        item["artifact_id"]: index
        for index, item in enumerate(state.get("artifacts", []))
        if isinstance(item, dict) and "artifact_id" in item
    }


def artifact_revisions(artifact: dict[str, Any]) -> list[dict[str, Any]]:
    revisions = artifact.setdefault("revisions", [])
    if not isinstance(revisions, list):
        revisions = []
        artifact["revisions"] = revisions
    return revisions


def artifact_feedback_records(artifact: dict[str, Any]) -> list[dict[str, Any]]:
    records = artifact.setdefault("feedback_records", [])
    if not isinstance(records, list):
        records = []
        artifact["feedback_records"] = records
    return records


def next_artifact_revision_id(artifact: dict[str, Any]) -> str:
    return f"rev_{len(artifact_revisions(artifact)) + 1:04d}"


def next_artifact_feedback_id(artifact: dict[str, Any]) -> str:
    return f"fb_{len(artifact_feedback_records(artifact)) + 1:04d}"


def find_artifact_revision(artifact: dict[str, Any], revision_id: str | None) -> dict[str, Any] | None:
    if not revision_id:
        return None
    for revision in artifact_revisions(artifact):
        if isinstance(revision, dict) and revision.get("revision_id") == revision_id:
            return revision
    return None


def current_artifact_revision(artifact: dict[str, Any]) -> dict[str, Any] | None:
    revision = find_artifact_revision(artifact, artifact.get("current_revision_id"))
    if revision is not None:
        return revision
    revisions = [item for item in artifact_revisions(artifact) if isinstance(item, dict)]
    return revisions[-1] if revisions else None


def pending_artifact_feedback_records(artifact: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        item
        for item in artifact_feedback_records(artifact)
        if isinstance(item, dict) and item.get("status") == "pending" and item.get("path")
    ]


def record_artifact_feedback(
    artifact: dict[str, Any],
    event: dict[str, Any],
    revision: dict[str, Any],
    *,
    at: str,
) -> None:
    feedback_path = event.get("feedback_path")
    if not feedback_path:
        return

    records = artifact_feedback_records(artifact)
    record = next(
        (item for item in records if isinstance(item, dict) and item.get("path") == feedback_path),
        None,
    )
    if record is None:
        record = {
            "feedback_id": event.get("feedback_id") or next_artifact_feedback_id(artifact),
            "target_revision_id": revision["revision_id"],
            "path": feedback_path,
            "status": "pending",
            "created_at": event.get("at") or at,
            "created_by": event["actor"],
        }
        records.append(record)
    else:
        record.setdefault("feedback_id", event.get("feedback_id") or next_artifact_feedback_id(artifact))
        record["target_revision_id"] = revision["revision_id"]
        record["status"] = "pending"
        record.setdefault("created_at", event.get("at") or at)
        record.setdefault("created_by", event["actor"])
    if revision.get("path"):
        record["artifact_path"] = revision["path"]
    if event.get("note"):
        record["note"] = event["note"]


def should_start_artifact_revision(
    artifact: dict[str, Any],
    *,
    artifact_status: str,
    path: str | None,
) -> bool:
    if artifact_status not in {"draft", "in_review", "done"}:
        return False
    revision = current_artifact_revision(artifact)
    if revision is None:
        return True
    if revision.get("status") == "rejected":
        return True
    if path and revision.get("path") and revision.get("path") != path:
        return True
    return False


def upsert_artifact_revision(
    artifact: dict[str, Any],
    event: dict[str, Any],
    *,
    artifact_status: str,
    at: str,
) -> None:
    if artifact_status == "missing":
        return

    path = event.get("path") or artifact.get("path")
    revision_id = event.get("artifact_revision_id")
    revision = find_artifact_revision(artifact, revision_id)
    started_new_revision = False
    if revision is None and (revision_id or should_start_artifact_revision(artifact, artifact_status=artifact_status, path=path)):
        revision = {
            "revision_id": revision_id or next_artifact_revision_id(artifact),
            "status": artifact_status,
            "created_at": at,
        }
        artifact_revisions(artifact).append(revision)
        started_new_revision = True
    elif revision is None:
        revision = current_artifact_revision(artifact)
    if revision is None:
        revision = {
            "revision_id": next_artifact_revision_id(artifact),
            "status": artifact_status,
            "created_at": at,
        }
        artifact_revisions(artifact).append(revision)
        started_new_revision = True

    revision["status"] = artifact_status
    revision["updated_at"] = at
    revision["updated_by"] = event["actor"]
    if path:
        revision["path"] = path
    if event.get("produced_by"):
        revision["produced_by"] = event["produced_by"]
    if event.get("feedback_path"):
        feedback_paths = revision.setdefault("feedback_paths", [])
        if event["feedback_path"] not in feedback_paths:
            feedback_paths.append(event["feedback_path"])
        record_artifact_feedback(artifact, event, revision, at=at)
    if started_new_revision and artifact_status in {"draft", "in_review", "done"}:
        pending_feedback = pending_artifact_feedback_records(artifact)
        if pending_feedback:
            feedback_paths = [item["path"] for item in pending_feedback]
            feedback_ids = [item["feedback_id"] for item in pending_feedback if item.get("feedback_id")]
            revision["generated_from_feedback_paths"] = feedback_paths
            if feedback_ids:
                revision["generated_from_feedback_ids"] = feedback_ids
            for record in pending_feedback:
                record["status"] = "applied"
                record["used_by_revision_id"] = revision["revision_id"]
                record["used_at"] = at
    if artifact_status == "approved":
        revision["approved_at"] = at
        revision["approved_by"] = event["actor"]
    if artifact_status == "rejected":
        revision["rejected_at"] = at
        revision["rejected_by"] = event["actor"]
        if event.get("note"):
            revision["rejection_note"] = event["note"]

    artifact["current_revision_id"] = revision["revision_id"]


def gate_index(state: dict[str, Any]) -> dict[str, int]:
    return {
        item["gate_id"]: index
        for index, item in enumerate(state.get("human_gates", []))
        if isinstance(item, dict) and "gate_id" in item
    }


def append_history(
    state: dict[str, Any],
    *,
    action: str,
    actor: str,
    to_stage: str,
    from_stage: str | None = None,
    reason: str | None = None,
    at: str,
) -> None:
    state.setdefault("history", []).append(
        {
            "from_stage": from_stage,
            "to_stage": to_stage,
            "action": action,
            "actor": actor,
            "reason": reason,
            "at": at,
        }
    )


def pending_gate_count(state: dict[str, Any]) -> int:
    return sum(1 for item in state.get("human_gates", []) if item.get("status") == "pending")


def confirmed_item_index(state: dict[str, Any]) -> dict[str, int]:
    return {
        item["id"]: index
        for index, item in enumerate(state.get("confirmed_items", []))
        if isinstance(item, dict) and "id" in item
    }


def unresolved_item_index(state: dict[str, Any]) -> dict[str, int]:
    return {
        item["id"]: index
        for index, item in enumerate(state.get("unresolved_items", []))
        if isinstance(item, dict) and "id" in item
    }


def upsert_confirmed_item(state: dict[str, Any], item: dict[str, Any]) -> None:
    items = state.setdefault("confirmed_items", [])
    indexes = confirmed_item_index(state)
    if item["id"] in indexes:
        items[indexes[item["id"]]] = item
    else:
        items.append(item)


def upsert_unresolved_item(state: dict[str, Any], item: dict[str, Any]) -> None:
    items = state.setdefault("unresolved_items", [])
    indexes = unresolved_item_index(state)
    if item["id"] in indexes:
        items[indexes[item["id"]]] = item
    else:
        items.append(item)


def remove_unresolved_item(state: dict[str, Any], item_id: str) -> None:
    indexes = unresolved_item_index(state)
    if item_id in indexes:
        state.setdefault("unresolved_items", []).pop(indexes[item_id])


def artifact_gate_id(artifact_id: str) -> str:
    return f"{artifact_id}_approval"


def artifact_requires_confirmation(state: dict[str, Any], artifact_id: str) -> bool:
    if artifact_id == "existing_project_analysis":
        return bool(state.get("requires_existing_project_analysis", False))
    return artifact_id in CONFIRMATION_GATES


def upsert_human_gate(state: dict[str, Any], gate: dict[str, Any]) -> None:
    gates = state.setdefault("human_gates", [])
    indexes = gate_index(state)
    gate_id = gate["gate_id"]
    if gate_id in indexes:
        current = gates[indexes[gate_id]]
        current.update({key: value for key, value in gate.items() if value is not None})
    else:
        gates.append(gate)


def sync_artifact_confirmation_gate(
    state: dict[str, Any],
    *,
    artifact_id: str,
    artifact_status: str,
    actor: str,
) -> bool:
    if not artifact_requires_confirmation(state, artifact_id):
        return False

    config = CONFIRMATION_GATES[artifact_id]
    gate_id = artifact_gate_id(artifact_id)
    gate = {
        "gate_id": gate_id,
        "label": config["label"],
        "required_for_stage": config["required_for_stage"],
        "owner": "developer",
    }

    if artifact_status in {"draft", "in_review"}:
        gate["status"] = "pending"
        gate["decision_note"] = f"`{artifact_id}` 已产出，必须人工确认后才能进入下一阶段。"
        upsert_human_gate(state, gate)
        state["status"] = "awaiting_human"
        return True

    if artifact_status in {"approved", "done"}:
        gate["status"] = "approved"
        gate["decision_note"] = f"`{artifact_id}` 已由 {actor} 确认通过。"
        upsert_human_gate(state, gate)
        return True

    if artifact_status == "rejected":
        gate["status"] = "rejected"
        gate["decision_note"] = f"`{artifact_id}` 已被退回，需重新生成后再确认。"
        upsert_human_gate(state, gate)
        return True

    return False


def ensure_existing_project_analysis_artifact(state: dict[str, Any]) -> None:
    artifacts = state.setdefault("artifacts", [])
    indexes = artifact_index(state)
    if "existing_project_analysis" in indexes:
        return
    artifacts.append(
        {
            "artifact_id": "existing_project_analysis",
            "title": "现有项目分析",
            "status": "missing",
        }
    )


def sync_workspace_gate(state: dict[str, Any], status: str, actor: str, note: str | None = None) -> None:
    gate_status = {
        "unconfirmed": "pending",
        "confirmed": "approved",
        "rejected": "rejected",
    }[status]
    gate = workspace_contract.workspace_gate(
        status=gate_status,
        note=note
        or (
            "workspace 已人工确认。"
            if status == "confirmed"
            else "workspace 已被退回，需要重新确认。"
            if status == "rejected"
            else "workspace 未确认，不能读取或写入真实项目。"
        ),
    )
    if status == "confirmed":
        gate["decision_note"] = f"workspace 已由 {actor} 确认通过。"
    upsert_human_gate(state, gate)
    if status == "unconfirmed":
        state["status"] = "awaiting_human"
    elif status == "rejected":
        state["status"] = "blocked"
    else:
        maybe_mark_ready(state)


def maybe_mark_ready(state: dict[str, Any]) -> None:
    if state.get("status") == "awaiting_human" and pending_gate_count(state) == 0:
        state["status"] = "ready_for_next_stage"


def merge_selected_units(state: dict[str, Any], task_type: str) -> None:
    merged: list[str] = []
    requires_existing_project_analysis = bool(
        state.get("requires_existing_project_analysis", False)
    )
    default_units = init_run.default_selected_units(
        task_type,
        requires_existing_project_analysis=requires_existing_project_analysis,
    )
    previous_units = state.get("selected_units", [])
    if requires_existing_project_analysis:
        previous_units = [
            unit
            for unit in previous_units
            if unit != "playbook.new-project-from-confirmed-requirement"
        ]
    for unit in default_units + previous_units:
        if unit not in merged:
            merged.append(unit)
    state["selected_units"] = merged


def update_artifact_status(state: dict[str, Any], event: dict[str, Any], at: str) -> None:
    require_event_fields(event, ["artifact_id", "artifact_status"])
    artifact_status = event["artifact_status"]
    if artifact_status not in ARTIFACT_STATUSES:
        raise StateUpdateError(f"unsupported artifact_status: {artifact_status}")

    artifact_id = event["artifact_id"]
    artifacts = state.setdefault("artifacts", [])
    indexes = artifact_index(state)

    if artifact_id in indexes:
        artifact = artifacts[indexes[artifact_id]]
        if event.get("title"):
            artifact["title"] = event["title"]
    else:
        artifact = {
            "artifact_id": artifact_id,
            "title": event.get("title") or artifact_id,
            "status": "missing",
        }
        artifacts.append(artifact)

    artifact["status"] = artifact_status
    artifact["updated_at"] = event.get("at") or at

    if event.get("path"):
        artifact["path"] = event["path"]
    if event.get("produced_by"):
        artifact["produced_by"] = event["produced_by"]
    if event.get("feedback_path"):
        feedback_paths = artifact.setdefault("revision_feedback_paths", [])
        if event["feedback_path"] not in feedback_paths:
            feedback_paths.append(event["feedback_path"])
    upsert_artifact_revision(
        artifact,
        event,
        artifact_status=artifact_status,
        at=artifact["updated_at"],
    )

    gate_touched = sync_artifact_confirmation_gate(
        state,
        artifact_id=artifact_id,
        artifact_status=artifact_status,
        actor=event["actor"],
    )

    action = HISTORY_ACTIONS["artifact_status_changed"][artifact_status]
    current_stage = state.get("current_stage")
    append_history(
        state,
        action=action,
        actor=event["actor"],
        from_stage=current_stage,
        to_stage=current_stage,
        reason=event.get("note") or f"artifact `{artifact_id}` status changed to `{artifact_status}`",
        at=at,
    )
    if artifact_status not in {"draft", "in_review"} or not gate_touched:
        maybe_mark_ready(state)


def update_gate_status(state: dict[str, Any], event: dict[str, Any], at: str) -> None:
    require_event_fields(event, ["gate_id", "gate_status"])
    gate_status = event["gate_status"]
    if gate_status not in GATE_STATUSES:
        raise StateUpdateError(f"unsupported gate_status: {gate_status}")

    gate_id = event["gate_id"]
    gates = state.setdefault("human_gates", [])
    indexes = gate_index(state)

    if gate_id in indexes:
        gate = gates[indexes[gate_id]]
    else:
        gate = {
            "gate_id": gate_id,
            "label": event.get("label") or gate_id,
            "required_for_stage": event.get("required_for_stage") or state.get("current_stage"),
            "status": "pending",
        }
        gates.append(gate)

    if event.get("label"):
        gate["label"] = event["label"]
    if event.get("required_for_stage"):
        gate["required_for_stage"] = event["required_for_stage"]
    if event.get("owner"):
        gate["owner"] = event["owner"]
    if event.get("decision_note"):
        gate["decision_note"] = event["decision_note"]

    gate["status"] = gate_status

    action = HISTORY_ACTIONS["gate_status_changed"][gate_status]
    current_stage = state.get("current_stage")
    append_history(
        state,
        action=action,
        actor=event["actor"],
        from_stage=current_stage,
        to_stage=current_stage,
        reason=event.get("decision_note") or event.get("note") or f"gate `{gate_id}` changed to `{gate_status}`",
        at=at,
    )

    if gate_status == "rejected":
        state["status"] = "blocked"
    else:
        maybe_mark_ready(state)


def enter_stage(state: dict[str, Any], event: dict[str, Any], at: str) -> None:
    require_event_fields(event, ["stage"])
    old_stage = state.get("current_stage")
    new_stage = event["stage"]
    state["current_stage"] = new_stage
    state["status"] = event.get("run_status") or ("completed" if new_stage == "completed" else "in_progress")

    if state["status"] not in RUN_STATUSES:
        raise StateUpdateError(f"unsupported run_status: {state['status']}")

    if "next_allowed" in event:
        state["next_allowed"] = event["next_allowed"]
    elif "next_allowed" in state:
        state["next_allowed"] = []

    append_history(
        state,
        action="enter",
        actor=event["actor"],
        from_stage=old_stage,
        to_stage=new_stage,
        reason=event.get("note") or f"entered stage `{new_stage}`",
        at=at,
    )


def request_rollback(state: dict[str, Any], event: dict[str, Any], at: str) -> None:
    require_event_fields(event, ["rollback_to", "reason"])
    old_stage = state.get("current_stage")
    rollback_to = event["rollback_to"]
    reason = event["reason"]

    state["current_stage"] = rollback_to
    state["status"] = "rolled_back"
    state["rollback_target"] = event.get("rollback_target") or {
        "stage_id": rollback_to,
        "reason": reason,
    }

    append_history(
        state,
        action="rollback",
        actor=event["actor"],
        from_stage=old_stage,
        to_stage=rollback_to,
        reason=reason,
        at=at,
    )


def update_task_type_classification(state: dict[str, Any], event: dict[str, Any], at: str) -> None:
    require_event_fields(event, ["task_type_status"])
    task_type_status = event["task_type_status"]
    if task_type_status not in TASK_TYPE_STATUSES:
        raise StateUpdateError(f"unsupported task_type_status: {task_type_status}")

    event_task_type = event.get("task_type")
    event_suggested_task_type = event.get("suggested_task_type")
    if event_task_type and event_task_type not in TASK_TYPES:
        raise StateUpdateError(f"unsupported task_type: {event_task_type}")
    if event_suggested_task_type and event_suggested_task_type not in TASK_TYPES:
        raise StateUpdateError(f"unsupported suggested_task_type: {event_suggested_task_type}")
    event_project_context = event.get("project_context")
    if event_project_context and event_project_context not in PROJECT_CONTEXTS:
        raise StateUpdateError(f"unsupported project_context: {event_project_context}")

    current_effective_task_type = state.get("task_type") or "general"
    current_suggested_task_type = state.get("suggested_task_type")

    if task_type_status == "tentative":
        suggested_task_type = event_suggested_task_type or (
            event_task_type if event_task_type and event_task_type != "general" else current_suggested_task_type
        )
        effective_task_type = "general"
    else:
        suggested_task_type = event_suggested_task_type or event_task_type or current_suggested_task_type
        effective_task_type = event_task_type or suggested_task_type or current_effective_task_type or "general"

    suggested_task_type = suggested_task_type or effective_task_type
    task_type_reason = event.get("task_type_reason") or state.get("task_type_reason")
    task_type_description = (
        event.get("task_type_description")
        or state.get("task_type_description")
        or init_run.task_type_description_for(suggested_task_type or effective_task_type)
    )

    state["task_type"] = effective_task_type
    state["task_type_status"] = task_type_status
    state["suggested_task_type"] = suggested_task_type
    state["task_type_description"] = task_type_description
    if event_project_context:
        state["project_context"] = event_project_context
    else:
        state.setdefault("project_context", "unknown")

    if "requires_existing_project_analysis" in event:
        state["requires_existing_project_analysis"] = bool(
            event["requires_existing_project_analysis"]
        )
    else:
        state.setdefault("requires_existing_project_analysis", False)
    if state.get("project_context") == "existing_project":
        state["requires_existing_project_analysis"] = True
    if state.get("requires_existing_project_analysis"):
        ensure_existing_project_analysis_artifact(state)

    if task_type_reason is not None:
        state["task_type_reason"] = task_type_reason
    else:
        state.pop("task_type_reason", None)
    merge_selected_units(state, effective_task_type)

    display_type = suggested_task_type or effective_task_type
    note_parts: list[str] = []
    if task_type_reason:
        note_parts.append(task_type_reason)
    if task_type_description:
        note_parts.append(f"简介：{task_type_description}")

    if task_type_status == "tentative":
        note_parts.append("在任务分类确认前，当前 run 先按 general 路由。")
        confirmed_item: dict[str, Any] = {
            "id": "task_type_classification",
            "text": f"AI 已给出初步任务分类建议：{display_type}。",
            "status": "assumed",
            "confirmed_by": "ai",
        }
        if note_parts:
            confirmed_item["note"] = " ".join(note_parts)
        upsert_confirmed_item(state, confirmed_item)
        upsert_unresolved_item(
            state,
            {
                "id": "task_type_confirmation",
                "question": f"当前任务暂定为 `{display_type}`。是否确认按该类型推进？",
                "severity": "low",
            },
        )
    else:
        confirmed_item = {
            "id": "task_type_classification",
            "text": f"任务类型已确认为 `{effective_task_type}`。",
            "status": "confirmed",
            "confirmed_by": event["actor"],
        }
        if note_parts:
            confirmed_item["note"] = " ".join(note_parts)
        upsert_confirmed_item(state, confirmed_item)
        remove_unresolved_item(state, "task_type_confirmation")

    current_stage = state.get("current_stage")
    append_history(
        state,
        action="approve" if task_type_status == "confirmed" else "emit_artifact",
        actor=event["actor"],
        from_stage=current_stage,
        to_stage=current_stage,
        reason=event.get("note")
        or (
            f"任务类型已确认为 `{effective_task_type}`。"
            if task_type_status == "confirmed"
            else f"AI 初步建议任务类型为 `{display_type}`，当前 run 先按 `general` 路由。"
        ),
        at=at,
    )


def update_workspace_status(state: dict[str, Any], event: dict[str, Any], at: str) -> None:
    require_event_fields(event, ["workspace_status"])
    workspace_status = event["workspace_status"]
    if workspace_status not in workspace_contract.WORKSPACE_STATUSES:
        raise StateUpdateError(f"unsupported workspace_status: {workspace_status}")
    if workspace_status == "confirmed" and event["actor"] == "ai":
        raise StateUpdateError("AI actor is not allowed to confirm workspace")

    raw_workspace = event.get("workspace")
    if raw_workspace is None:
        raw_workspace = state.get("workspace")
    workspace = workspace_contract.normalize_workspace(
        raw_workspace,
        state.get("project_context"),
    ) or {}
    workspace["confirmation_status"] = workspace_status
    if workspace_status == "confirmed" and not workspace.get("project_path"):
        raise StateUpdateError("confirmed workspace requires project_path")
    if workspace_status == "confirmed":
        workspace["confirmed_by"] = event["actor"]
        workspace["confirmed_at"] = event.get("at") or at
    if event.get("note"):
        workspace["note"] = event["note"]
    state["workspace"] = workspace

    sync_workspace_gate(
        state,
        workspace_status,
        event["actor"],
        event.get("decision_note") or event.get("note"),
    )

    upsert_confirmed_item(
        state,
        {
            "id": "workspace_contract",
            "text": (
                "workspace 已确认。"
                if workspace_status == "confirmed"
                else "workspace 尚未确认。"
                if workspace_status == "unconfirmed"
                else "workspace 已被退回。"
            ),
            "status": "confirmed" if workspace_status == "confirmed" else "rejected" if workspace_status == "rejected" else "assumed",
            "confirmed_by": event["actor"] if workspace_status == "confirmed" else "system",
            "note": event.get("decision_note") or event.get("note") or "",
        },
    )

    current_stage = state.get("current_stage")
    append_history(
        state,
        action="approve" if workspace_status == "confirmed" else "reject" if workspace_status == "rejected" else "block",
        actor=event["actor"],
        from_stage=current_stage,
        to_stage=current_stage,
        reason=event.get("decision_note") or event.get("note") or f"workspace status changed to `{workspace_status}`",
        at=at,
    )


def apply_event(run_state: dict[str, Any], event: dict[str, Any]) -> dict[str, Any]:
    validate_common_event(event)
    state = copy.deepcopy(run_state)
    at = event.get("at") or utc_now()
    event_type = event["event_type"]

    if event_type == "artifact_status_changed":
        update_artifact_status(state, event, at)
    elif event_type == "gate_status_changed":
        update_gate_status(state, event, at)
    elif event_type == "stage_entered":
        enter_stage(state, event, at)
    elif event_type == "rollback_requested":
        request_rollback(state, event, at)
    elif event_type == "task_type_classified":
        update_task_type_classification(state, event, at)
    elif event_type == "workspace_status_changed":
        update_workspace_status(state, event, at)
    else:
        raise StateUpdateError(f"unsupported event_type: {event_type}")

    return state


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Apply a structured event to a dev-shelf run state."
    )
    parser.add_argument(
        "--run-state",
        required=True,
        help="Path to the run state JSON file.",
    )
    parser.add_argument(
        "--event",
        required=True,
        help="Path to the state event JSON file.",
    )
    parser.add_argument(
        "--output",
        help="Path to write the updated run state. Defaults to stdout.",
    )
    parser.add_argument(
        "--record-event",
        action="store_true",
        help="Record the event into the run's events/ directory with the next numbered filename.",
    )
    parser.add_argument(
        "--pretty",
        action="store_true",
        help="Pretty-print JSON output.",
    )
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

    output = dump_json(updated_state, args.pretty)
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
