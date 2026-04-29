#!/usr/bin/env python3
from __future__ import annotations

from pathlib import Path
from typing import Any


WORKSPACE_KINDS = {"new_project", "existing_project", "unknown"}
WORKSPACE_STATUSES = {"unconfirmed", "confirmed", "rejected"}
WORKSPACE_GATE_ID = "workspace_approval"
WORKSPACE_GATE_LABEL = "workspace 人工确认"


class WorkspaceError(ValueError):
    pass


def _normalize_path(raw: str | Path | None) -> str | None:
    if raw in {None, ""}:
        return None
    return str(Path(raw).expanduser().resolve(strict=False))


def _normalize_path_list(raw: Any) -> list[str]:
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise WorkspaceError("workspace path list must be an array")
    paths: list[str] = []
    for item in raw:
        normalized = _normalize_path(item)
        if normalized and normalized not in paths:
            paths.append(normalized)
    return paths


def _kind_from_context(project_context: str | None) -> str:
    if project_context in WORKSPACE_KINDS:
        return project_context
    return "unknown"


def normalize_workspace(raw: dict[str, Any] | None, project_context: str | None = None) -> dict[str, Any] | None:
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise WorkspaceError("workspace must be an object")

    kind = raw.get("kind") or _kind_from_context(project_context)
    if kind not in WORKSPACE_KINDS:
        raise WorkspaceError(f"unsupported workspace kind: {kind}")

    project_path = _normalize_path(raw.get("project_path") or raw.get("existing_project_path"))
    existing_project_path = _normalize_path(raw.get("existing_project_path"))
    root_path = _normalize_path(raw.get("root_path"))

    if kind == "existing_project" and not existing_project_path and project_path:
        existing_project_path = project_path
    if kind == "new_project" and not root_path and project_path:
        root_path = str(Path(project_path).parent)

    allowed_read_paths = _normalize_path_list(raw.get("allowed_read_paths"))
    allowed_write_paths = _normalize_path_list(raw.get("allowed_write_paths"))
    if project_path and not allowed_read_paths:
        allowed_read_paths = [project_path]

    confirmation_status = raw.get("confirmation_status") or raw.get("status") or "unconfirmed"
    if confirmation_status not in WORKSPACE_STATUSES:
        raise WorkspaceError(f"unsupported workspace confirmation_status: {confirmation_status}")

    workspace: dict[str, Any] = {
        "kind": kind,
        "allow_create_project_dir": bool(raw.get("allow_create_project_dir", False)),
        "allowed_read_paths": allowed_read_paths,
        "allowed_write_paths": allowed_write_paths,
        "confirmation_status": confirmation_status,
    }
    if root_path:
        workspace["root_path"] = root_path
    if project_path:
        workspace["project_path"] = project_path
    if existing_project_path:
        workspace["existing_project_path"] = existing_project_path
    for field in ["confirmed_by", "confirmed_at", "note"]:
        if raw.get(field) is not None:
            workspace[field] = raw[field]
    return workspace


def workspace_confirmation_status(run_state: dict[str, Any]) -> str:
    workspace = run_state.get("workspace")
    if not isinstance(workspace, dict):
        return "unconfirmed"
    status = workspace.get("confirmation_status") or "unconfirmed"
    return status if status in WORKSPACE_STATUSES else "unconfirmed"


def workspace_is_confirmed(run_state: dict[str, Any]) -> bool:
    return workspace_confirmation_status(run_state) == "confirmed"


def workspace_gate(required_for_stage: str = "confirmed_requirement", *, status: str = "pending", note: str | None = None) -> dict[str, Any]:
    return {
        "gate_id": WORKSPACE_GATE_ID,
        "label": WORKSPACE_GATE_LABEL,
        "required_for_stage": required_for_stage,
        "status": status,
        "owner": "developer",
        "decision_note": note or "workspace 未确认，不能读取或写入真实项目。",
    }


def manifest_requires_workspace(manifest_id: str) -> bool:
    return manifest_id == "template.existing-project-analysis"


def path_is_within(path: Path | str, roots: list[str]) -> bool:
    candidate = Path(path).expanduser().resolve(strict=False)
    for raw_root in roots:
        root = Path(raw_root).expanduser().resolve(strict=False)
        try:
            candidate.relative_to(root)
            return True
        except ValueError:
            continue
    return False


def path_is_within_allowed_read(path: Path | str, workspace: dict[str, Any]) -> bool:
    return path_is_within(path, workspace.get("allowed_read_paths") or [])


def path_is_within_allowed_write(path: Path | str, workspace: dict[str, Any]) -> bool:
    return path_is_within(path, workspace.get("allowed_write_paths") or [])


def packet_workspace(run_state: dict[str, Any]) -> dict[str, Any]:
    workspace = run_state.get("workspace")
    if not isinstance(workspace, dict):
        return {
            "confirmation_status": "unconfirmed",
            "project_path": None,
            "allowed_read_paths": [],
            "allowed_write_paths": [],
        }
    normalized = normalize_workspace(workspace, run_state.get("project_context")) or {}
    return {
        "kind": normalized.get("kind"),
        "project_path": normalized.get("project_path"),
        "root_path": normalized.get("root_path"),
        "existing_project_path": normalized.get("existing_project_path"),
        "allow_create_project_dir": normalized.get("allow_create_project_dir", False),
        "allowed_read_paths": normalized.get("allowed_read_paths", []),
        "allowed_write_paths": normalized.get("allowed_write_paths", []),
        "confirmation_status": normalized.get("confirmation_status", "unconfirmed"),
    }
