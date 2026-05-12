from __future__ import annotations

from typing import Any


def _format_list(values: list[str]) -> str:
    if not values:
        return "(none)"
    return "\n".join(f"- {value}" for value in values)


def _format_bool(value: Any) -> str:
    if value is True:
        return "true"
    if value is False:
        return "false"
    return str(value)


def _format_context_input(item: dict[str, Any]) -> str:
    label = item.get("artifact_id") or item.get("kind") or "(unknown)"
    status = item.get("current_status") or item.get("status")
    path = item.get("path") or item.get("current_path")
    reason = item.get("reason")
    available = item.get("available")

    parts = [str(label)]
    if status:
        parts.append(f"status={status}")
    if available is not None:
        parts.append(f"available={_format_bool(available)}")
    if path:
        parts.append(f"path={path}")
    if reason:
        parts.append(f"reason={reason}")
    return "- " + " | ".join(parts)


def _format_required_context_content(item: dict[str, Any]) -> list[str]:
    label = item.get("artifact_id") or item.get("kind") or "(unknown)"
    lines = [
        f"### {label}",
        f"- kind: {item.get('kind')}",
        f"- path: {item.get('path')}",
        f"- status: {item.get('status')}",
        f"- available: {_format_bool(item.get('available'))}",
        f"- truncated: {_format_bool(item.get('truncated'))}",
        f"- char_count: {item.get('char_count')}",
        f"- original_char_count: {item.get('original_char_count')}",
    ]
    if item.get("reason"):
        lines.append(f"- reason: {item.get('reason')}")
    if item.get("error"):
        lines.append(f"- error: {item.get('error')}")

    content = item.get("content")
    if content is not None:
        lines.extend(["", "```text", str(content).rstrip("\n"), "```"])
    return lines


def build_prompt(packet: dict[str, Any], *, materialized_context: dict[str, Any] | None = None) -> str:
    if not isinstance(packet, dict):
        raise ValueError(f"packet must be a dict, got {type(packet).__name__}")
    if materialized_context is not None and not isinstance(materialized_context, dict):
        raise ValueError(f"materialized_context must be a dict or None, got {type(materialized_context).__name__}")

    workspace = packet.get("workspace") or {}
    runtime = packet.get("agent_runtime_contract") or {}
    manifest = packet.get("manifest") or {}
    outputs = packet.get("outputs_to_produce") or []
    instructions = packet.get("execution_instructions") or []
    inputs = packet.get("inputs") or []
    context_policy = packet.get("context_policy") or {}
    context_inputs = packet.get("context_inputs") or {}

    lines = [
        "You are executing a dev-shelf packet via the dev-shelf Agent Gateway.",
        "All responses, code comments, and documentation must be written in Chinese (简体中文).",
        "",
        "Packet Context",
        f"- run_id: {packet.get('run_id')}",
        f"- current_stage: {packet.get('current_stage')}",
        f"- decision_type: {packet.get('decision_type')}",
        f"- target: {packet.get('target')}",
    ]
    if manifest:
        lines.extend(
            [
                f"- manifest_id: {manifest.get('id')}",
                f"- manifest_name: {manifest.get('name')}",
                f"- manifest_purpose: {manifest.get('purpose')}",
            ]
        )

    lines.extend(
        [
            "",
            "Workspace Contract",
            f"- cwd: {workspace.get('project_path')}",
            f"- workspace_confirmed: {workspace.get('confirmation_status')}",
            "- allowed_read_paths:",
            _format_list(runtime.get("allowed_read_paths") or workspace.get("allowed_read_paths") or []),
            "- allowed_write_paths:",
            _format_list(runtime.get("allowed_write_paths") or workspace.get("allowed_write_paths") or []),
            "",
            "Runtime Guardrails",
            "- Do not invent additional writable paths.",
            "- Do not write dev-shelf state events or edit run-state.json.",
            "- Treat runtime output as agent runtime events, not dev-shelf workflow events.",
        ]
    )

    if not runtime.get("execution_todo_confirmed", False):
        lines.append("- execution_todo is not confirmed for project-code modification, so avoid changing project code.")

    if context_policy:
        lines.extend(["", "Context Policy"])
        for key in (
            "default_load_mode",
            "allow_optional_on_demand",
            "events_default",
            "old_packets_default",
            "forbid_full_history_load",
        ):
            if key in context_policy:
                lines.append(f"- {key}: {_format_bool(context_policy[key])}")

    if context_inputs:
        context_sections = [
            ("required", "Required Context Inputs"),
            ("optional", "Optional Context Inputs"),
            ("audit_only", "Audit-only Context Inputs"),
            ("forbidden_by_default", "Forbidden-by-default Context Inputs"),
        ]
        for key, title in context_sections:
            values = context_inputs.get(key) or []
            if not values:
                continue
            lines.extend(["", title])
            for item in values:
                if isinstance(item, dict):
                    lines.append(_format_context_input(item))

    materialized_required = (materialized_context or {}).get("required") or []
    if materialized_required:
        lines.extend(["", "Required Context Contents"])
        for item in materialized_required:
            if isinstance(item, dict):
                lines.extend(_format_required_context_content(item))
                lines.append("")
        if lines[-1] == "":
            lines.pop()

    if inputs:
        lines.extend(["", "Inputs"])
        for item in inputs:
            lines.append(
                f"- {item.get('artifact_id')}: status={item.get('current_status')} path={item.get('current_path')}"
            )

    if outputs:
        lines.extend(["", "Outputs To Produce"])
        for item in outputs:
            output_path = item.get("path") or item.get("current_path") or item.get("target_path")
            suffix = f" path={output_path}" if output_path else ""
            lines.append(f"- {item.get('artifact_id')}: {item.get('description')}{suffix}")

    if instructions:
        lines.extend(["", "Execution Instructions"])
        for item in instructions:
            lines.append(f"- {item}")

    lines.extend(
        [
            "",
            "Task",
            "- Follow the packet constraints exactly.",
            "- Use the packet context instead of free-form chat.",
            "- Prefer read/analysis behavior unless the packet explicitly permits code modification.",
        ]
    )
    return "\n".join(lines).strip() + "\n"
