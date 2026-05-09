#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

import dev_shelf_workspace as workspace_contract


FINAL_ARTIFACT_STATUSES = {"approved", "done"}
ACTIVE_ARTIFACT_STATUSES = {"draft", "in_review"}
EXECUTION_TODO_ARTIFACT_ID = "execution_todo"
EXECUTION_TODO_JSON_ARTIFACT_ID = "execution_todo_json"
IMPLEMENTATION_RESULT_ARTIFACT_ID = "implementation_result"
QUICK_DEPLOY_GUIDE_ARTIFACT_ID = "quick_deploy_guide"
REVIEW_REPORT_ARTIFACT_ID = "review_report"
CONTEXT_POLICY = {
    "default_load_mode": "required_only",
    "allow_optional_on_demand": True,
    "events_default": "audit_only",
    "old_packets_default": "forbidden_by_default",
    "forbid_full_history_load": True,
}
EXECUTION_STAGE_OPTIONAL_ARTIFACTS = [
    "requirement_confirmation_checklist",
    "existing_project_analysis",
    "spec",
    "reuse_decision",
]
ARTIFACT_FILENAMES = {
    "requirement_confirmation_checklist": "requirement-confirmation.md",
    "existing_project_analysis": "existing-project-analysis.md",
    "implementation_plan": "implementation-plan.md",
    "spec": "spec.md",
    "reuse_decision": "reuse-decision.md",
    "execution_todo": "execution-todo.md",
    "execution_todo_json": "execution-todo.json",
    "implementation_result": "implementation-result.md",
    "quick_deploy_guide": "quick-deploy-guide.md",
    "review_report": "review-report.md",
}


class ManifestExecutorError(ValueError):
    pass


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def load_manifest_index(manifests_dir: Path) -> dict[str, dict[str, Any]]:
    manifests: dict[str, dict[str, Any]] = {}
    for path in sorted(manifests_dir.glob("*.json")):
        manifest = load_json(path)
        manifest_id = manifest.get("id")
        if not manifest_id:
            continue
        manifests[manifest_id] = manifest
    return manifests


def artifact_index(run_state: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        item["artifact_id"]: item
        for item in run_state.get("artifacts", [])
        if isinstance(item, dict) and "artifact_id" in item
    }


def gate_index(run_state: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        item["gate_id"]: item
        for item in run_state.get("human_gates", [])
        if isinstance(item, dict) and "gate_id" in item
    }


def workspace_packet_fields(run_state: dict[str, Any]) -> dict[str, Any]:
    workspace = workspace_contract.packet_workspace(run_state)
    artifacts = artifact_index(run_state)
    execution_todo_status = (artifacts.get("execution_todo") or {}).get("status")
    workspace_confirmed = workspace.get("confirmation_status") == "confirmed"
    execution_todo_confirmed = execution_todo_status in FINAL_ARTIFACT_STATUSES
    allowed_read_paths = workspace.get("allowed_read_paths", [])
    allowed_write_paths = workspace.get("allowed_write_paths", [])
    return {
        "workspace": workspace,
        "agent_runtime_contract": {
            "cwd": workspace.get("project_path") if workspace_confirmed else None,
            "workspace_confirmed": workspace_confirmed,
            "execution_todo_confirmed": execution_todo_confirmed,
            "can_read_project": workspace_confirmed and bool(allowed_read_paths),
            "can_modify_project_code": workspace_confirmed and execution_todo_confirmed and bool(allowed_write_paths),
            "allowed_read_paths": allowed_read_paths,
            "allowed_write_paths": allowed_write_paths,
        },
    }


def workspace_instructions(run_state: dict[str, Any]) -> list[str]:
    fields = workspace_packet_fields(run_state)
    workspace = fields["workspace"]
    runtime = fields["agent_runtime_contract"]
    instructions = [
        "workspace 上下文见 packet.workspace；后续 Agent Gateway / pi agent 应使用 workspace.project_path 作为 cwd。",
        "真实项目读取必须限制在 allowed_read_paths，真实项目写入必须限制在 allowed_write_paths。",
        "不要从自然语言推断额外可写路径，也不要在 packet 缺少已确认 workspace 时自行选择 cwd。",
        "dev-shelf 流程产物写入不等于真实项目代码写入。",
        "如果 Output Contract 声明了明确 path，流程产物只能写入该 path。",
    ]
    if workspace.get("confirmation_status") != "confirmed":
        instructions.append("workspace 未确认时，不读取或写入真实项目。")
    if not runtime["execution_todo_confirmed"]:
        instructions.append("execution_todo 未人工确认通过前，不修改项目代码。")
    return instructions


def context_policy() -> dict[str, Any]:
    return dict(CONTEXT_POLICY)


def run_dir_locator(run_state: dict[str, Any], packet: dict[str, Any], child: str) -> str:
    run_id = packet.get("run_id") or run_state.get("run_id") or "<run_id>"
    return f"runs/{run_id}/{child}/"


def context_item_key(item: dict[str, Any]) -> tuple[Any, Any]:
    return (
        item.get("kind"),
        item.get("artifact_id") or item.get("path") or item.get("id") or item.get("source_field"),
    )


def append_context_item(items: list[dict[str, Any]], item: dict[str, Any]) -> None:
    key = context_item_key(item)
    if key in {context_item_key(existing) for existing in items}:
        return
    items.append(item)


def input_context_item(input_item: dict[str, Any]) -> dict[str, Any]:
    return {
        "kind": "artifact",
        "artifact_id": input_item.get("artifact_id"),
        "title": input_item.get("title"),
        "path": input_item.get("current_path"),
        "path_hint": input_item.get("path_hint"),
        "available": bool(input_item.get("available")),
        "current_status": input_item.get("current_status"),
        "source_field": "inputs",
        "reason": input_item.get("description"),
    }


def artifact_context_item(
    artifact_id: str,
    artifact: dict[str, Any] | None,
    *,
    source_field: str,
    reason: str,
) -> dict[str, Any]:
    artifact = artifact or {}
    status = artifact.get("status") or "missing"
    return {
        "kind": "artifact",
        "artifact_id": artifact_id,
        "title": artifact.get("title"),
        "path": artifact.get("path"),
        "available": bool(artifact.get("path")) and status != "missing",
        "current_status": status,
        "source_field": source_field,
        "reason": reason,
    }


def feedback_context_item(
    artifact_id: str,
    feedback: dict[str, Any],
    index: int,
) -> dict[str, Any]:
    path = str(feedback.get("path") or "")
    item = {
        "kind": "feedback",
        "artifact_id": feedback.get("feedback_id") or f"{artifact_id}_revision_feedback_{index}",
        "target_artifact_id": artifact_id,
        "target_revision_id": feedback.get("target_revision_id"),
        "title": f"{artifact_id} 人工修改意见 {index}",
        "path": path,
        "available": True,
        "source_field": "artifact_revision_feedback",
        "reason": f"`{artifact_id}` 被退回后的人工修改意见；重新生成该产物必须读取并落实。",
    }
    if feedback.get("feedback_id"):
        item["feedback_id"] = feedback["feedback_id"]
    if feedback.get("created_at"):
        item["created_at"] = feedback["created_at"]
    return {key: value for key, value in item.items() if value is not None}


def revision_feedback_items(
    run_state: dict[str, Any],
    artifact_id: str,
    artifact: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    seen_paths: set[str] = set()

    def append_path(path: str, source: dict[str, Any] | None = None) -> None:
        if not path or path in seen_paths:
            return
        seen_paths.add(path)
        item = dict(source or {})
        item["path"] = path
        items.append(item)

    for record in (artifact or {}).get("feedback_records", []):
        if not isinstance(record, dict) or record.get("status") == "applied":
            continue
        path = record.get("path")
        if isinstance(path, str):
            append_path(path, record)
    for path in (artifact or {}).get("revision_feedback_paths", []):
        if isinstance(path, str):
            append_path(path)
    for revision in (artifact or {}).get("revisions", []):
        if not isinstance(revision, dict):
            continue
        for path in revision.get("feedback_paths", []):
            if isinstance(path, str):
                append_path(
                    path,
                    {
                        "target_revision_id": revision.get("revision_id"),
                    },
                )

    pattern = re.compile(r"反馈记录：([^。\s]+)")
    for entry in run_state.get("history", []):
        if not isinstance(entry, dict) or entry.get("action") != "reject":
            continue
        reason = str(entry.get("reason") or "")
        for match in pattern.findall(reason):
            path = match.strip()
            if Path(path).name.endswith(f"-{artifact_id}.md"):
                append_path(path)
    return items


def revision_feedback_paths(
    run_state: dict[str, Any],
    artifact_id: str,
    artifact: dict[str, Any] | None,
) -> list[str]:
    return [item["path"] for item in revision_feedback_items(run_state, artifact_id, artifact)]


def artifact_available_for_context(artifact: dict[str, Any] | None) -> bool:
    if not artifact:
        return False
    return bool(artifact.get("path")) and artifact.get("status") not in {"missing", "rejected"}


def reference_context_item(reference: Any) -> dict[str, Any]:
    if isinstance(reference, dict):
        path = reference.get("path") or reference.get("url") or reference.get("id") or str(reference)
        title = reference.get("title")
    else:
        path = str(reference)
        title = None
    return {
        "kind": "reference",
        "title": title,
        "path": path,
        "available": True,
        "source_field": "references_to_load",
        "reason": "本轮 manifest 明确列出的格式、流程或复用参考。",
    }


def is_execution_context_packet(run_state: dict[str, Any], packet: dict[str, Any]) -> bool:
    return (
        run_state.get("current_stage") == "execution"
        or packet.get("stage") == "execution"
        or packet.get("target") == "stage.execution"
    )


def is_review_context_packet(run_state: dict[str, Any], packet: dict[str, Any]) -> bool:
    return (
        run_state.get("current_stage") == "review"
        or packet.get("stage") == "review"
        or packet.get("target") == "stage.review"
    )


def build_context_inputs(run_state: dict[str, Any], packet: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    artifacts = artifact_index(run_state)
    context_inputs: dict[str, list[dict[str, Any]]] = {
        "required": [],
        "optional": [],
        "audit_only": [],
        "forbidden_by_default": [],
    }

    for input_item in packet.get("inputs", []):
        bucket = "required" if input_item.get("required") else "optional"
        append_context_item(context_inputs[bucket], input_context_item(input_item))

    for reference in packet.get("references_to_load", []):
        append_context_item(context_inputs["required"], reference_context_item(reference))

    for output_item in packet.get("pending_outputs", []):
        artifact_id = output_item.get("artifact_id")
        if not artifact_id or output_item.get("current_status") != "rejected":
            continue
        artifact = artifacts.get(str(artifact_id))
        for index, feedback in enumerate(revision_feedback_items(run_state, str(artifact_id), artifact), start=1):
            append_context_item(context_inputs["required"], feedback_context_item(str(artifact_id), feedback, index))

    if is_execution_context_packet(run_state, packet):
        execution_todo = artifacts.get(EXECUTION_TODO_ARTIFACT_ID)
        execution_todo_json = artifacts.get(EXECUTION_TODO_JSON_ARTIFACT_ID)
        if artifact_available_for_context(execution_todo_json):
            append_context_item(
                context_inputs["required"],
                artifact_context_item(
                    EXECUTION_TODO_JSON_ARTIFACT_ID,
                    execution_todo_json,
                    source_field="execution_stage_contract",
                    reason="execution 阶段机器主合同；优先读取已生成的 execution_todo JSON companion。",
                ),
            )
            append_context_item(
                context_inputs["optional"],
                artifact_context_item(
                    EXECUTION_TODO_ARTIFACT_ID,
                    execution_todo,
                    source_field="execution_stage_markdown_fallback",
                    reason="Markdown 执行待办是人工评审材料；仅在 JSON 缺失、冲突或需要核对人类语义时按需读取。",
                ),
            )
        else:
            append_context_item(
                context_inputs["required"],
                artifact_context_item(
                    EXECUTION_TODO_ARTIFACT_ID,
                    execution_todo,
                    source_field="execution_stage_contract_fallback",
                    reason="execution_todo JSON companion 缺失时，回退读取已人工确认的 Markdown 执行待办。",
                ),
            )
            append_context_item(
                context_inputs["optional"],
                artifact_context_item(
                    EXECUTION_TODO_JSON_ARTIFACT_ID,
                    execution_todo_json,
                    source_field="execution_stage_missing_companion",
                    reason="机器可读 companion 缺失或不可用；仅用于确认缺失原因，不作为执行前提。",
                ),
            )
        append_context_item(
            context_inputs["optional"],
            artifact_context_item(
                "requirement_confirmation_checklist",
                artifacts.get("requirement_confirmation_checklist"),
                source_field="execution_stage_supplement",
                reason="执行阶段默认不全文读取；仅在核对边界、排查冲突或回滚复盘时按需读取。",
            ),
        )
        for artifact_id in [item for item in EXECUTION_STAGE_OPTIONAL_ARTIFACTS if item != "requirement_confirmation_checklist"]:
            append_context_item(
                context_inputs["optional"],
                artifact_context_item(
                    artifact_id,
                    artifacts.get(artifact_id),
                    source_field="execution_stage_supplement",
                    reason="执行阶段默认不全文读取；仅在核对边界、排查冲突或回滚复盘时按需读取。",
                ),
            )

    if is_review_context_packet(run_state, packet):
        for artifact_id, reason in [
            (
                IMPLEMENTATION_RESULT_ARTIFACT_ID,
                "review 阶段主输入；包含真实项目改动、diff 摘要、验证命令和结果证据。",
            ),
            (
                QUICK_DEPLOY_GUIDE_ARTIFACT_ID,
                "review 阶段必须检查快速部署、服务地址和预览入口是否明确可执行。",
            ),
        ]:
            append_context_item(
                context_inputs["required"],
                artifact_context_item(
                    artifact_id,
                    artifacts.get(artifact_id),
                    source_field="review_stage_contract",
                    reason=reason,
                ),
            )

        execution_todo = artifacts.get(EXECUTION_TODO_ARTIFACT_ID)
        execution_todo_json = artifacts.get(EXECUTION_TODO_JSON_ARTIFACT_ID)
        if artifact_available_for_context(execution_todo_json):
            append_context_item(
                context_inputs["required"],
                artifact_context_item(
                    EXECUTION_TODO_JSON_ARTIFACT_ID,
                    execution_todo_json,
                    source_field="review_stage_contract",
                    reason="review 阶段验收主合同；按已确认的执行待办核对实现是否完成。",
                ),
            )
            append_context_item(
                context_inputs["optional"],
                artifact_context_item(
                    EXECUTION_TODO_ARTIFACT_ID,
                    execution_todo,
                    source_field="review_stage_markdown_fallback",
                    reason="仅在 JSON companion 缺失字段、冲突或需要核对人工语义时按需读取。",
                ),
            )
        else:
            append_context_item(
                context_inputs["required"],
                artifact_context_item(
                    EXECUTION_TODO_ARTIFACT_ID,
                    execution_todo,
                    source_field="review_stage_contract_fallback",
                    reason="execution_todo JSON companion 缺失时，回退读取已人工确认的 Markdown 执行待办。",
                ),
            )
            append_context_item(
                context_inputs["optional"],
                artifact_context_item(
                    EXECUTION_TODO_JSON_ARTIFACT_ID,
                    execution_todo_json,
                    source_field="review_stage_missing_companion",
                    reason="机器可读 companion 缺失或不可用；仅用于确认缺失原因。",
                ),
            )

        for artifact_id in [
            "requirement_confirmation_checklist",
            "spec",
            "reuse_decision",
            "existing_project_analysis",
        ]:
            append_context_item(
                context_inputs["optional"],
                artifact_context_item(
                    artifact_id,
                    artifacts.get(artifact_id),
                    source_field="review_stage_supplement",
                    reason="review 阶段默认不全文读取；仅在核对需求边界、方案偏差或风险归因时按需读取。",
                ),
            )

    append_context_item(
        context_inputs["audit_only"],
        {
            "kind": "event_log",
            "path": run_dir_locator(run_state, packet, "events"),
            "source_field": "events",
            "reason": "事件日志只用于 audit/debug/rollback/复盘，不进入常规执行上下文。",
        },
    )
    append_context_item(
        context_inputs["forbidden_by_default"],
        {
            "kind": "old_packets",
            "path": run_dir_locator(run_state, packet, "packets"),
            "source_field": "packets",
            "reason": "旧 execution packets 默认禁止读取；仅在 debug 最新 packet 与 run-state 不一致时按需检查。",
        },
    )
    append_context_item(
        context_inputs["forbidden_by_default"],
        {
            "kind": "unlisted_context",
            "path": "docs/ and runs/ files not listed by this packet",
            "source_field": "implicit_filesystem",
            "reason": "未列入本 packet 的 artifacts、references、context_inputs 或 workspace contract 的历史材料默认不加载。",
        },
    )
    return context_inputs


def context_policy_instructions(run_state: dict[str, Any], packet: dict[str, Any]) -> list[str]:
    instructions = [
        "上下文加载必须遵守 `context_policy` 和 `context_inputs`。",
        "默认只读取 `context_inputs.required`；本轮必须的 artifact inputs 和 references 已归入该列表。",
        "读取 `context_inputs.optional` 前，先说明本轮需要它的具体原因，再按需读取。",
        "`context_inputs.audit_only` 只用于 audit/debug/rollback/复盘，不进入常规执行上下文。",
        "默认不读取旧 execution packets；只有 debug 最新 packet 与 run-state 不一致时才可按需检查。",
        "不要默认加载所有 docs/ 或 runs/。",
    ]
    if is_execution_context_packet(run_state, packet):
        instructions.extend(
            [
                "execution_todo 是执行阶段主合同；如果 execution_todo_json 可用，优先读取 JSON companion。",
                "默认不全文读取 requirement_confirmation / requirement_confirmation_checklist / existing_project_analysis / spec / reuse_decision / execution_todo Markdown；如需核对边界或排查冲突，只能作为 optional/on-demand 读取并说明原因。",
            ]
        )
    if is_review_context_packet(run_state, packet):
        instructions.extend(
            [
                "review 阶段必须读取 implementation_result、quick_deploy_guide 和 execution_todo 合同，核对改动范围、验证证据和快速部署说明。",
                "review 阶段不修改真实项目代码；只产出 review_report 并等待人工确认。",
                "需求确认、spec、reuse_decision、existing_project_analysis 默认只作为 optional/on-demand 辅助核对材料。",
            ]
        )
    return instructions


def attach_context_fields(packet: dict[str, Any], run_state: dict[str, Any]) -> dict[str, Any]:
    packet["context_policy"] = context_policy()
    packet["context_inputs"] = build_context_inputs(run_state, packet)
    packet["execution_instructions"] = [
        *context_policy_instructions(run_state, packet),
        *packet.get("execution_instructions", []),
    ]
    return packet


def infer_target(args: argparse.Namespace) -> tuple[str | None, dict[str, Any] | None]:
    if args.target:
        return args.target, None
    if not args.router_result:
        raise ManifestExecutorError("either --target or --router-result is required")

    router_result = load_json(Path(args.router_result))
    decision_type = router_result.get("decision_type")

    if decision_type == "run_manifest":
        return router_result.get("target"), router_result
    if decision_type == "enter_stage":
        return router_result.get("target"), router_result
    if decision_type in {"wait_for_human", "blocked", "no_route"}:
        return None, router_result

    raise ManifestExecutorError(f"unsupported router decision_type: {decision_type}")


def input_payload(
    input_slot: dict[str, Any],
    artifacts: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    artifact_id = input_slot["artifact_id"]
    artifact = artifacts.get(artifact_id)
    status = artifact.get("status") if artifact else "missing"
    available = bool(artifact) and status != "missing"

    return {
        "artifact_id": artifact_id,
        "title": input_slot.get("title"),
        "required": input_slot.get("required", False),
        "expected_format": input_slot.get("format"),
        "expected_stage": input_slot.get("stage"),
        "description": input_slot.get("description"),
        "source": input_slot.get("source"),
        "path_hint": input_slot.get("path_hint"),
        "current_status": status,
        "current_path": artifact.get("path") if artifact else None,
        "available": available,
    }


def output_payload(
    output_slot: dict[str, Any],
    manifest_id: str,
    artifacts: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    artifact_id = output_slot["artifact_id"]
    artifact = artifacts.get(artifact_id)
    current_status = artifact.get("status") if artifact else "missing"
    status_on_produce = output_slot.get("status_on_produce") or "draft"
    review_required = output_slot.get("review_required", True)
    output_path = artifact_output_path(artifact_id, artifacts)

    payload = {
        "artifact_id": artifact_id,
        "title": output_slot.get("title"),
        "required": output_slot.get("required", False),
        "format": output_slot.get("format"),
        "companion_of": output_slot.get("companion_of"),
        "review_required": review_required,
        "status_on_produce": status_on_produce,
        "stage": output_slot.get("stage"),
        "description": output_slot.get("description"),
        "path_hint": output_slot.get("path_hint"),
        "path": output_path,
        "current_status": current_status,
        "current_path": artifact.get("path") if artifact else None,
        "state_event_on_draft": {
            "schema_version": "1.0",
            "event_type": "artifact_status_changed",
            "actor": "ai",
            "artifact_id": artifact_id,
            "artifact_status": status_on_produce,
            "title": output_slot.get("title") or artifact_id,
            "produced_by": manifest_id,
            "note": f"{manifest_id} produced `{artifact_id}` with status `{status_on_produce}`.",
        },
    }
    if output_path:
        payload["state_event_on_draft"]["path"] = output_path
    if review_required:
        payload["state_event_on_approved"] = {
            "schema_version": "1.0",
            "event_type": "artifact_status_changed",
            "actor": "human",
            "artifact_id": artifact_id,
            "artifact_status": "approved",
            "title": output_slot.get("title") or artifact_id,
            "produced_by": manifest_id,
            "note": f"`{artifact_id}` approved after review.",
        }
    return payload


def artifact_output_path(artifact_id: str, artifacts: dict[str, dict[str, Any]]) -> str | None:
    artifact = artifacts.get(artifact_id)
    if artifact and artifact.get("path"):
        return str(artifact["path"])

    filename = ARTIFACT_FILENAMES.get(artifact_id)
    docs_dir = infer_docs_dir(artifacts)
    if not filename or docs_dir is None:
        return None
    return str(docs_dir / filename)


def infer_docs_dir(artifacts: dict[str, dict[str, Any]]) -> Path | None:
    for artifact in artifacts.values():
        raw_path = artifact.get("path")
        if not raw_path:
            continue
        path = Path(str(raw_path))
        if "docs" in path.parts:
            return path.parent
    return None


def output_is_complete(output_item: dict[str, Any]) -> bool:
    status = output_item.get("current_status")
    if status in FINAL_ARTIFACT_STATUSES:
        return True
    if (
        output_item.get("review_required") is False
        and status in ACTIVE_ARTIFACT_STATUSES
        and bool(output_item.get("current_path"))
    ):
        return True
    return False


def build_manifest_packet(
    run_state: dict[str, Any],
    manifest: dict[str, Any],
    router_result: dict[str, Any] | None,
) -> dict[str, Any]:
    artifacts = artifact_index(run_state)
    inputs = [input_payload(item, artifacts) for item in manifest.get("inputs", [])]
    outputs = [output_payload(item, manifest["id"], artifacts) for item in manifest.get("outputs", [])]
    missing_required_inputs = [
        item
        for item in inputs
        if item["required"] and not item["available"]
    ]
    pending_outputs = [
        item
        for item in outputs
        if not output_is_complete(item)
    ]
    pending_review_outputs = [
        item for item in pending_outputs if item.get("review_required", True)
    ]
    human_gate = manifest.get("human_gate") or {}
    stop_after_outputs = bool(human_gate.get("required") and pending_review_outputs)

    instructions = [
        "按 `context_policy` 读取上下文，默认只加载 `context_inputs.required`。",
        "只使用 `inputs` 中已确认或已生成的产物作为前提。",
        "按 `outputs_to_produce` 的说明生成目标产物。",
        "不要跳过 `human_gate`，需要人工确认时只产出待确认材料。",
        "完成产物后，用对应的 `state_event_on_draft` 交给 state updater 写回状态。",
        "人工确认通过后，再用 `state_event_on_approved` 写回状态。",
    ]
    instructions.extend(workspace_instructions(run_state))
    if stop_after_outputs:
        instructions.extend(
            [
                "本单元有强制人工确认门禁：产出目标 artifact 后必须停止。",
                "在人工确认通过前，不允许生成下一阶段 artifact。",
                "在 execution_todo 人工确认通过前，不允许修改项目代码。",
            ]
        )
    elif human_gate.get("required"):
        instructions.append(
            "本单元的人工确认门禁只适用于需要评审的输出；本轮若只补 review_required=false 的 companion，产出后可继续 route。"
        )

    if manifest.get("rollback_to"):
        instructions.append("如果命中 `rollback_to.when` 中的情况，应停止执行并发起 rollback event。")

    packet = {
        "packet_version": "1.0",
        "decision_type": "run_manifest",
        "ready": not missing_required_inputs,
        "run_id": run_state.get("run_id"),
        "current_stage": run_state.get("current_stage"),
        "run_status": run_state.get("status"),
        "target": manifest["id"],
        "manifest": {
            "id": manifest.get("id"),
            "kind": manifest.get("kind"),
            "name": manifest.get("name"),
            "purpose": manifest.get("purpose"),
            "summary": manifest.get("summary"),
        },
        "inputs": inputs,
        "missing_required_inputs": missing_required_inputs,
        "outputs_to_produce": outputs,
        "pending_outputs": pending_outputs,
        "references_to_load": manifest.get("references", []),
        "reusable_assets": manifest.get("reusable_assets", []),
        "human_gate": human_gate,
        "stop_after_outputs": stop_after_outputs,
        "rollback_to": manifest.get("rollback_to"),
        "recommended_next": manifest.get("recommended_next", []),
        "router_result": router_result,
        "execution_instructions": instructions,
    }
    packet.update(workspace_packet_fields(run_state))
    extend_runtime_write_paths_for_outputs(packet, pending_outputs)
    return attach_context_fields(packet, run_state)


def extend_runtime_write_paths_for_outputs(packet: dict[str, Any], outputs: list[dict[str, Any]]) -> None:
    runtime = packet.get("agent_runtime_contract")
    if not isinstance(runtime, dict):
        return
    raw_paths = runtime.setdefault("allowed_write_paths", [])
    if not isinstance(raw_paths, list):
        return

    for output in outputs:
        raw_path = output.get("path") or output.get("current_path")
        if not raw_path:
            continue
        output_dir = str(Path(str(raw_path)).parent)
        if output_dir not in raw_paths:
            raw_paths.append(output_dir)


def build_stage_packet(
    run_state: dict[str, Any],
    target: str,
    router_result: dict[str, Any] | None,
) -> dict[str, Any]:
    stage = target.removeprefix("stage.")
    packet = {
        "packet_version": "1.0",
        "decision_type": "enter_stage",
        "ready": True,
        "run_id": run_state.get("run_id"),
        "current_stage": run_state.get("current_stage"),
        "run_status": run_state.get("status"),
        "target": target,
        "stage": stage,
        "router_result": router_result,
        "state_event_to_emit": {
            "schema_version": "1.0",
            "event_type": "stage_entered",
            "actor": "system",
            "stage": stage,
            "run_status": "in_progress" if stage != "completed" else "completed",
            "note": f"Enter stage `{stage}`.",
        },
        "execution_instructions": [
            "把 `state_event_to_emit` 交给 state updater，写回新的 current_stage。",
            "进入新 stage 后，重新调用 router 判断下一步。",
            *workspace_instructions(run_state),
        ],
    }
    packet.update(workspace_packet_fields(run_state))
    return attach_context_fields(packet, run_state)


def build_execution_work_packet(
    run_state: dict[str, Any],
    router_result: dict[str, Any] | None,
) -> dict[str, Any]:
    artifact_index_map = artifact_index(run_state)
    output_slots = [
        {
            "artifact_id": IMPLEMENTATION_RESULT_ARTIFACT_ID,
            "title": "实现结果",
            "required": True,
            "format": "markdown",
            "review_required": False,
            "status_on_produce": "done",
            "description": "真实项目文件改动、git diff 摘要、验证记录。Gateway 会写入 dev-shelf 内部登记文件，真实项目文件路径以 execution_todo_json 和实际项目结构为准。",
        },
        {
            "artifact_id": QUICK_DEPLOY_GUIDE_ARTIFACT_ID,
            "title": "快速部署文档",
            "required": True,
            "format": "markdown",
            "review_required": False,
            "status_on_produce": "done",
            "description": "本轮实现对应的环境搭建、启动/部署步骤、验证入口，以及 pi-agent 明确报告的运行服务地址。",
        },
    ]
    outputs = [output_payload(output_slot, "stage.execution", artifact_index_map) for output_slot in output_slots]
    packet = {
        "packet_version": "1.0",
        "decision_type": "run_manifest",
        "ready": True,
        "run_id": run_state.get("run_id"),
        "current_stage": run_state.get("current_stage"),
        "run_status": run_state.get("status"),
        "target": "stage.execution",
        "stage": "execution",
        "manifest": {
            "id": "stage.execution",
            "name": "代码实现阶段",
            "purpose": "基于已确认的 execution_todo_json 修改真实项目文件，并记录实现与验证结果。",
        },
        "router_result": router_result,
        "outputs_to_produce": outputs,
        "pending_outputs": outputs,
        "execution_instructions": [
            "本轮不是生成 dev-shelf 流程文档，而是进入真实项目代码实现。",
            "必须优先读取 `context_inputs.required` 中的 execution_todo_json，并按其中 execution_order 执行。",
            "cwd 必须使用 workspace.project_path。",
            "真实项目读取必须限制在 allowed_read_paths，真实项目写入必须限制在 allowed_write_paths。",
            "不要写 dev-shelf state event，不要编辑 run-state.json。",
            "完成后必须产出 quick_deploy_guide，记录环境搭建、快速启动/部署、验证入口和风险。",
            "如果你在本轮启动了后端或前端服务，必须在最终回复中明确列出服务名称、地址、端口、启动命令和工作目录；Workbench 只展示这类明确报告，不自动猜测预览地址。",
            "完成后在最终回复中列出测试/验证命令、测试结果、运行服务、未完成事项和风险；Gateway 会结合 git status/diff 生成 implementation_result。",
        ],
    }
    packet.update(workspace_packet_fields(run_state))
    extend_runtime_write_paths_for_outputs(packet, outputs)
    return attach_context_fields(packet, run_state)


def build_review_work_packet(
    run_state: dict[str, Any],
    router_result: dict[str, Any] | None,
) -> dict[str, Any]:
    artifact_index_map = artifact_index(run_state)
    output_slots = [
        {
            "artifact_id": REVIEW_REPORT_ARTIFACT_ID,
            "title": "复查报告",
            "required": True,
            "format": "markdown",
            "review_required": True,
            "status_on_produce": "draft",
            "stage": "review",
            "description": "基于 implementation_result、quick_deploy_guide 和 execution_todo 合同复查实现结果，列出通过项、风险项、需返工项、验证证据和建议下一步。",
        },
    ]
    outputs = [output_payload(output_slot, "stage.review", artifact_index_map) for output_slot in output_slots]
    pending_outputs = [item for item in outputs if not output_is_complete(item)]
    packet = {
        "packet_version": "1.0",
        "decision_type": "run_manifest",
        "ready": True,
        "run_id": run_state.get("run_id"),
        "current_stage": run_state.get("current_stage"),
        "run_status": run_state.get("status"),
        "target": "stage.review",
        "stage": "review",
        "manifest": {
            "id": "stage.review",
            "name": "复查阶段",
            "purpose": "基于实现结果和部署说明复查执行质量，产出可人工确认的复查报告。",
        },
        "router_result": router_result,
        "outputs_to_produce": outputs,
        "pending_outputs": pending_outputs,
        "human_gate": {
            "required": True,
            "label": "复查报告人工确认",
            "before_exit": "completed",
        },
        "stop_after_outputs": bool(pending_outputs),
        "execution_instructions": [
            "本轮是复查，不是继续代码实现。",
            "必须读取 `context_inputs.required` 中的 implementation_result、quick_deploy_guide 和 execution_todo 合同。",
            "核对 implementation_result 中的改动范围、git diff 摘要、验证命令和结果；证据缺失时必须明确标为风险或需返工，不得假装已验证。",
            "核对 quick_deploy_guide 中的环境搭建、快速启动/部署步骤、服务地址、端口、工作目录和预览入口是否足够让用户直接执行。",
            "按 execution_todo_json 的任务、验收标准和允许写入范围逐项检查实现是否覆盖。",
            "review_report 必须包含：结论、通过项、风险项、需返工项、验证证据、快速部署检查、建议下一步。",
            "不修改真实项目代码，不启动新的实现任务，不编辑 run-state.json。",
            "完成 review_report 后，用对应的 `state_event_on_draft` 交给 state updater 写回 draft，并停止等待人工确认。",
        ],
    }
    packet.update(workspace_packet_fields(run_state))
    runtime = packet.get("agent_runtime_contract")
    if isinstance(runtime, dict):
        runtime["can_modify_project_code"] = False
        runtime["allowed_write_paths"] = []
    extend_runtime_write_paths_for_outputs(packet, pending_outputs)
    return attach_context_fields(packet, run_state)


def build_wait_packet(run_state: dict[str, Any], router_result: dict[str, Any]) -> dict[str, Any]:
    gates = router_result.get("pending_human_gates") or [
        gate
        for gate in run_state.get("human_gates", [])
        if gate.get("status") == "pending"
    ]
    packet = {
        "packet_version": "1.0",
        "decision_type": "wait_for_human",
        "ready": False,
        "run_id": run_state.get("run_id"),
        "current_stage": run_state.get("current_stage"),
        "run_status": run_state.get("status"),
        "target": [gate.get("gate_id") for gate in gates],
        "pending_human_gates": gates,
        "confirmation_event_policy": {
            "preferred_event_type": "artifact_status_changed",
            "preferred_artifact_status": "approved",
            "workspace_event_type": "workspace_status_changed",
            "workspace_event_status": "confirmed",
            "fallback_event_type": "gate_status_changed",
            "note": "artifact 人工确认优先写 artifact_status_changed: approved；workspace_approval 必须写 workspace_status_changed: confirmed；只有没有对应 artifact 或 workspace 的独立 gate，才使用 gate_status_changed。",
        },
        "developer_message": "等待人工确认。",
        "automatic_resume": {
            "supported": True,
            "mode": "polling",
            "entry_script": "scripts/dev_shelf_resume_run.py",
            "run_id": run_state.get("run_id"),
            "preferred_command": f"python3 scripts/dev_shelf_resume_run.py --run-id {run_state.get('run_id')}",
            "note": "供终端侧内部调用。确认结果写回后，统一入口会自动读取最新推进结果并继续。",
        },
        "next_step_after_approval": "人工确认事件写回 run-state 后，必须重新调用 router 生成下一轮 packet。",
        "router_result": router_result,
        "execution_instructions": [
            "不要继续推进执行节点。",
            "把 pending human gate 展示给人工确认。",
            "如果确认对象是 workspace_approval，人工确认通过后生成 workspace_status_changed event，workspace_status 设为 confirmed，并交给 state updater。",
            "如果确认对象是 artifact，人工确认通过后生成 artifact_status_changed event，artifact_status 设为 approved，并交给 state updater。",
            "只有没有对应 artifact 或 workspace 的独立 gate，才生成 gate_status_changed event。",
            "确认事件写回 run-state 后，必须重新调用 router；不要直接执行 router_result 中的调试候选项。",
            *workspace_instructions(run_state),
        ],
    }
    packet.update(workspace_packet_fields(run_state))
    return attach_context_fields(packet, run_state)


def build_blocked_packet(run_state: dict[str, Any], router_result: dict[str, Any]) -> dict[str, Any]:
    packet = {
        "packet_version": "1.0",
        "decision_type": router_result.get("decision_type", "blocked"),
        "ready": False,
        "run_id": run_state.get("run_id"),
        "current_stage": run_state.get("current_stage"),
        "run_status": run_state.get("status"),
        "target": router_result.get("target"),
        "reason": router_result.get("reason"),
        "blocking_items": router_result.get("blocking_items", []),
        "router_result": router_result,
        "execution_instructions": [
            "不要继续推进执行节点。",
            "先解决 blocking_items 或补齐缺失状态。",
            "问题解决后，生成对应 state event 并重新调用 router。",
            *workspace_instructions(run_state),
        ],
    }
    packet.update(workspace_packet_fields(run_state))
    return attach_context_fields(packet, run_state)


def build_packet(
    run_state: dict[str, Any],
    target: str | None,
    router_result: dict[str, Any] | None,
    manifests: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    if router_result and router_result.get("decision_type") == "wait_for_human":
        return build_wait_packet(run_state, router_result)
    if router_result and router_result.get("decision_type") in {"blocked", "no_route"}:
        return build_blocked_packet(run_state, router_result)

    if not target:
        raise ManifestExecutorError("no executable target found")

    if (
        target == "stage.execution"
        and router_result
        and router_result.get("decision_type") == "run_manifest"
        and run_state.get("current_stage") == "execution"
    ):
        return build_execution_work_packet(run_state, router_result)

    if (
        target == "stage.review"
        and router_result
        and router_result.get("decision_type") == "run_manifest"
        and run_state.get("current_stage") == "review"
    ):
        return build_review_work_packet(run_state, router_result)

    if target.startswith("stage."):
        return build_stage_packet(run_state, target, router_result)

    manifest = manifests.get(target)
    if not manifest:
        raise ManifestExecutorError(f"manifest not found: {target}")

    return build_manifest_packet(run_state, manifest, router_result)


def format_context_item(item: dict[str, Any], *, include_reason: bool = False) -> str:
    kind = item.get("kind") or "context"
    label = item.get("artifact_id") or item.get("title") or item.get("path") or kind
    parts = [f"- `{label}`"]
    if kind not in {"artifact", label}:
        parts.append(f"({kind})")
    if item.get("path"):
        parts.append(f"path: `{item.get('path')}`")
    if item.get("current_status"):
        parts.append(f"status: `{item.get('current_status')}`")
    if include_reason and item.get("reason"):
        parts.append(f"- {item.get('reason')}")
    return " ".join(parts)


def extend_context_section(
    lines: list[str],
    title: str,
    items: list[dict[str, Any]],
    *,
    include_reason: bool = False,
) -> None:
    lines.extend([f"## {title}", ""])
    if not items:
        lines.append("- (none)")
    else:
        for item in items:
            lines.append(format_context_item(item, include_reason=include_reason))
    lines.append("")


def pending_output_items(packet: dict[str, Any]) -> list[dict[str, Any]]:
    outputs = packet.get("outputs_to_produce")
    if not isinstance(outputs, list):
        outputs = []

    pending = packet.get("pending_outputs")
    if isinstance(pending, list):
        outputs = pending

    filtered: list[dict[str, Any]] = []
    for item in outputs:
        if not isinstance(item, dict):
            continue
        if output_is_complete(item):
            continue
        filtered.append(item)
    return filtered


def compact_hard_instructions(packet: dict[str, Any]) -> list[str]:
    runtime = packet.get("agent_runtime_contract") or {}
    instructions: list[str] = [
        "默认只读取 `Required Context`；读取 `Optional Context` 前必须先说明原因。",
        "不要把 audit/debug/rollback 材料带入常规执行，也不要默认读取旧 packets 或未列入本轮上下文的 docs/runs。",
    ]

    instructions.append(
        "只在 `cwd`、`allowed_read_paths` 和 `allowed_write_paths` 约束内操作；不要从自然语言推断额外路径。"
    )

    if not runtime.get("can_modify_project_code"):
        instructions.append("当前 packet 不允许修改项目代码。")

    context_inputs = packet.get("context_inputs") or {}
    required_artifact_ids = {
        item.get("artifact_id")
        for item in context_inputs.get("required", [])
        if isinstance(item, dict) and item.get("kind") == "artifact"
    }
    if {EXECUTION_TODO_ARTIFACT_ID, EXECUTION_TODO_JSON_ARTIFACT_ID} & required_artifact_ids:
        instructions.append(
            "execution 阶段以 execution_todo 合同为准；优先读取 JSON companion，requirements/spec/reuse 等材料默认只在核对边界或排查冲突时按需读取。"
        )
    if packet.get("target") == "stage.review" or REVIEW_REPORT_ARTIFACT_ID in {
        item.get("artifact_id")
        for item in pending_output_items(packet)
        if isinstance(item, dict)
    }:
        instructions.append(
            "review 阶段只生成复查报告；核对实现证据和部署说明，不修改真实项目代码。"
        )

    outputs = pending_output_items(packet)
    if outputs:
        instructions.append("只产出 `Output Contract` 中列出的未完成项。")
        instructions.append("如果 Output Contract 声明了明确 path，流程产物只能写入该 path。")
        if packet.get("decision_type") == "run_manifest":
            instructions.append("完成产物后，用对应的 `state_event_on_draft` 交给 state updater 写回状态。")

    if packet.get("stop_after_outputs"):
        instructions.append("本轮命中人工门禁：产出目标 artifact 后必须停止，等待人工确认。")

    if packet.get("state_event_to_emit"):
        instructions.append("本轮是阶段推进包：把 `State Event` 交给 state updater 写回状态，然后重新 route。")

    if packet.get("decision_type") == "wait_for_human":
        instructions.append("当前只处理人工确认，不继续推进其他执行节点。")

    if packet.get("decision_type") in {"blocked", "no_route"}:
        instructions.append("先解决阻塞项或缺失状态，再重新 route。")

    return instructions


def markdown_packet(packet: dict[str, Any]) -> str:
    lines = [
        f"# Agent Execution Packet: {packet.get('target')}",
        "",
        f"- decision_type: `{packet.get('decision_type')}`",
        f"- ready: `{packet.get('ready')}`",
        f"- current_stage: `{packet.get('current_stage')}`",
        f"- run_status: `{packet.get('run_status')}`",
        "",
    ]

    if packet.get("manifest"):
        manifest = packet["manifest"]
        lines.extend(
            [
                "## Manifest",
                "",
                f"- id: `{manifest.get('id')}`",
                f"- kind: `{manifest.get('kind')}`",
                f"- name: {manifest.get('name')}",
                "",
            ]
        )

    workspace = packet.get("workspace")
    runtime = packet.get("agent_runtime_contract") or {}
    if workspace:
        lines.extend(
            [
                "## Workspace Contract",
                "",
                f"- cwd: `{runtime.get('cwd')}`",
                f"- workspace_confirmed: `{runtime.get('workspace_confirmed')}`",
                f"- execution_todo_confirmed: `{runtime.get('execution_todo_confirmed')}`",
                f"- can_read_project: `{runtime.get('can_read_project')}`",
                f"- can_modify_project_code: `{runtime.get('can_modify_project_code')}`",
                f"- project_path: `{workspace.get('project_path')}`",
                f"- allowed_read_paths: `{runtime.get('allowed_read_paths') or workspace.get('allowed_read_paths')}`",
                f"- allowed_write_paths: `{runtime.get('allowed_write_paths') or workspace.get('allowed_write_paths')}`",
                "",
            ]
        )

    context_inputs = packet.get("context_inputs")
    if context_inputs:
        lines.extend(
            [
                "## Context Rules",
                "",
                "- Default: read `Required Context` only.",
                "- Optional context requires an explicit reason before reading.",
                "- Audit/debug/rollback materials do not enter normal execution context.",
                "- Do not read old packets or unlisted docs/runs by default.",
                "",
            ]
        )
        extend_context_section(lines, "Required Context", context_inputs.get("required", []), include_reason=False)
        extend_context_section(lines, "Optional Context", context_inputs.get("optional", []), include_reason=False)

    if packet.get("missing_required_inputs"):
        lines.extend(["## Missing Required Inputs", ""])
        for item in packet["missing_required_inputs"]:
            lines.append(f"- `{item['artifact_id']}`: {item.get('description')}")
        lines.append("")

    outputs = pending_output_items(packet)
    if outputs:
        lines.extend(["## Output Contract", ""])
        for item in outputs:
            lines.append(
                f"- `{item['artifact_id']}` ({item.get('format')}): {item.get('description')}"
            )
            if item.get("review_required") is False:
                lines.append("  review_required: `False`")
            output_path = item.get("path") or item.get("current_path")
            if output_path:
                lines.append(f"  path: `{output_path}`")
            elif item.get("path_hint"):
                lines.append(f"  path_hint: `{item.get('path_hint')}`")
        lines.append("")

    if packet.get("human_gate"):
        gate = packet["human_gate"]
        lines.extend(
            [
                "## Human Gate",
                "",
                f"- required: `{gate.get('required')}`",
                f"- label: {gate.get('label')}",
                f"- before_exit: `{gate.get('before_exit')}`",
                f"- stop_after_outputs: `{packet.get('stop_after_outputs')}`",
                "",
            ]
        )

    state_event = packet.get("state_event_to_emit")
    if state_event:
        lines.extend(
            [
                "## State Event",
                "",
                f"- event_type: `{state_event.get('event_type')}`",
                f"- actor: `{state_event.get('actor')}`",
                f"- stage: `{state_event.get('stage')}`",
                f"- run_status: `{state_event.get('run_status')}`",
                "",
            ]
        )

    instructions = compact_hard_instructions(packet)
    if instructions:
        lines.extend(["## Hard Instructions", ""])
        for item in instructions:
            lines.append(f"- {item}")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build an execution packet for a dev-shelf manifest or stage target."
    )
    parser.add_argument(
        "--run-state",
        required=True,
        help="Path to the run state JSON file.",
    )
    parser.add_argument(
        "--target",
        help="Manifest id or stage target, e.g. template.spec or stage.execution.",
    )
    parser.add_argument(
        "--router-result",
        help="Path to a JSON result emitted by dev_shelf_router.py.",
    )
    parser.add_argument(
        "--manifests-dir",
        default="schemas/manifests",
        help="Directory containing active manifest JSON files.",
    )
    parser.add_argument(
        "--format",
        choices=["json", "markdown"],
        default="json",
        help="Output format.",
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
    manifests_dir = Path(args.manifests_dir)

    if not run_state_path.exists():
        print(f"run state not found: {run_state_path}", file=sys.stderr)
        return 1
    if not manifests_dir.exists():
        print(f"manifests dir not found: {manifests_dir}", file=sys.stderr)
        return 1

    try:
        run_state = load_json(run_state_path)
        manifests = load_manifest_index(manifests_dir)
        target, router_result = infer_target(args)
        packet = build_packet(run_state, target, router_result, manifests)
    except (json.JSONDecodeError, ManifestExecutorError) as exc:
        print(f"manifest executor failed: {exc}", file=sys.stderr)
        return 1

    if args.format == "markdown":
        print(markdown_packet(packet))
    else:
        kwargs: dict[str, Any] = {"ensure_ascii": False}
        if args.pretty:
            kwargs["indent"] = 2
        print(json.dumps(packet, **kwargs))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
