#!/usr/bin/env python3
from __future__ import annotations

from typing import Any


TERMINAL_RUN_STATUSES = {"completed", "cancelled"}
ACTIVE_GATEWAY_STATUSES = {"starting"}
CONFIRMATION_ARTIFACTS = {
    "existing_project_analysis",
    "spec",
    "reuse_decision",
    "execution_todo",
    "review_report",
}
FINAL_ARTIFACT_STATUSES = {"approved", "done"}


def build_action_policy(
    run_state: dict[str, Any],
    latest_packet: dict[str, Any] | None = None,
    gateway_status: dict[str, Any] | None = None,
) -> dict[str, Any]:
    latest_packet = latest_packet or {}
    gateway_status = gateway_status or {}
    context = _context(run_state, latest_packet, gateway_status)
    actions = {
        "can_start_gateway": _can_start_gateway(run_state, latest_packet, gateway_status, context),
        "can_abort_gateway": _can_abort_gateway(gateway_status),
        "can_confirm_artifact": _can_confirm_artifact(run_state, context),
        "can_revise_artifact": _can_revise_artifact(run_state, context),
        "can_continue_workflow": _can_continue_workflow(latest_packet, context),
        "can_register_implementation_result": _can_register_implementation_result(
            run_state,
            latest_packet,
            gateway_status,
            context,
        ),
    }
    return {
        "schema_version": "1.0",
        "actions": actions,
    }


def _context(
    run_state: dict[str, Any],
    latest_packet: dict[str, Any],
    gateway_status: dict[str, Any],
) -> dict[str, Any]:
    pending_gates = _pending_human_gates(run_state)
    return {
        "terminal": run_state.get("status") in TERMINAL_RUN_STATUSES,
        "runnable_status": run_state.get("status") in {"in_progress", "ready_for_next_stage"},
        "pending_gates": pending_gates,
        "gateway_active": _gateway_active(gateway_status),
    }


def _action(allowed: bool, reason: str, *, label: str, targets: list[str] | None = None) -> dict[str, Any]:
    result: dict[str, Any] = {
        "allowed": allowed,
        "reason": reason,
        "label": label,
    }
    if targets is not None:
        result["targets"] = targets
    return result


def _can_start_gateway(
    run_state: dict[str, Any],
    latest_packet: dict[str, Any],
    gateway_status: dict[str, Any],
    context: dict[str, Any],
) -> dict[str, Any]:
    label = "启动生成"
    if _is_execution_context(run_state, latest_packet, gateway_status):
        label = "开始代码实现"
    elif _is_review_context(run_state, latest_packet, gateway_status):
        label = "生成复查报告"
    retry_after_empty_gateway = False
    if context["terminal"]:
        return _action(False, "当前 run 已结束，不能启动 pi-agent。", label=label)
    if context["pending_gates"]:
        return _action(False, "存在待人工确认事项，确认前不能启动 pi-agent。", label=label)
    if not context["runnable_status"]:
        return _action(False, "当前 run 状态还不能启动 pi-agent。", label=label)
    if context["gateway_active"]:
        return _action(False, "pi-agent 已在运行中。", label=label)
    if _packet_decision(latest_packet) != "run_manifest":
        return _action(False, "当前下一步不是生成类 packet。", label=label)
    if not _packet_pending_outputs(latest_packet):
        return _action(False, "当前 packet 没有待生成产物。", label=label)
    if _gateway_completed_for_packet(latest_packet, gateway_status):
        if _is_execution_context(run_state, latest_packet, gateway_status):
            return _action(False, "当前 packet 已完成，不能重复启动。", label=label)
        if _gateway_completed_with_produced_outputs(gateway_status):
            return _action(False, "当前 packet 已完成，不能重复启动。", label=label)
        retry_after_empty_gateway = True
    if not _packet_workspace_path(latest_packet):
        return _action(False, "当前 packet 缺少 workspace 项目路径。", label=label)
    if _is_execution_context(run_state, latest_packet, gateway_status):
        runtime = _packet_content(latest_packet).get("agent_runtime_contract") or {}
        if runtime.get("can_modify_project_code") is False:
            return _action(False, "workspace 或 execution_todo 尚未确认，不能进入真实项目写入。", label=label)
    if retry_after_empty_gateway:
        return _action(True, "上一轮 pi-agent 未产出目标文件，可以重新启动。", label="重新生成")
    return _action(True, "可以启动 pi-agent。", label=label)


def _can_abort_gateway(gateway_status: dict[str, Any]) -> dict[str, Any]:
    if gateway_status.get("abort_requested"):
        return _action(False, "中止请求已发出，等待 pi-agent 退出。", label="中止执行")
    if gateway_status.get("status") in ACTIVE_GATEWAY_STATUSES:
        return _action(True, "pi-agent 正在运行，可以请求中止。", label="中止执行")
    return _action(False, "当前没有正在运行的 pi-agent。", label="中止执行")


def _can_confirm_artifact(run_state: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
    targets = _reviewable_artifact_ids(run_state)
    if context["terminal"]:
        return _action(False, "当前 run 已结束，不能确认产物。", label="确认产物", targets=[])
    if not targets:
        return _action(False, "当前没有待确认产物。", label="确认产物", targets=[])
    return _action(True, "可以确认待确认产物。", label="确认产物", targets=targets)


def _can_revise_artifact(run_state: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
    targets = _reviewable_artifact_ids(run_state)
    if context["terminal"]:
        return _action(False, "当前 run 已结束，不能提交修改意见。", label="提交修改意见", targets=[])
    if context["gateway_active"]:
        return _action(False, "pi-agent 正在运行，请先中止后再提交修改意见。", label="提交修改意见", targets=[])
    if not targets:
        return _action(False, "当前没有待确认产物可修改。", label="提交修改意见", targets=[])
    return _action(True, "可以对待确认产物提交修改意见。", label="提交修改意见", targets=targets)


def _can_continue_workflow(latest_packet: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
    if context["terminal"]:
        return _action(False, "当前 run 已结束，不能继续流程。", label="继续流程")
    if context["pending_gates"]:
        return _action(False, "存在待人工确认事项，确认前不能继续流程。", label="继续流程")
    if not context["runnable_status"]:
        return _action(False, "当前 run 状态还不能继续流程。", label="继续流程")
    if context["gateway_active"]:
        return _action(False, "pi-agent 正在运行，不能同时继续流程。", label="继续流程")
    if _packet_decision(latest_packet) != "enter_stage":
        return _action(False, "当前下一步不是阶段推进。", label="继续流程")
    return _action(True, "可以进入下一阶段。", label="继续流程")


def _can_register_implementation_result(
    run_state: dict[str, Any],
    latest_packet: dict[str, Any],
    gateway_status: dict[str, Any],
    context: dict[str, Any],
) -> dict[str, Any]:
    label = "登记执行结果"
    if context["terminal"]:
        return _action(False, "当前 run 已结束，不能登记执行结果。", label=label)
    if run_state.get("current_stage") != "execution" or _packet_target(latest_packet) != "stage.execution":
        return _action(False, "当前不在 execution 结果登记阶段。", label=label)
    if gateway_status.get("status") != "completed":
        return _action(False, "pi-agent 还没有完成，不能登记执行结果。", label=label)
    if gateway_status.get("packet_target") != "stage.execution":
        return _action(False, "最近 Gateway 结果不是 execution 阶段结果。", label=label)
    packet_path = latest_packet.get("path")
    if packet_path and gateway_status.get("packet_path") and gateway_status.get("packet_path") != packet_path:
        return _action(False, "最近 Gateway 结果不属于当前 packet。", label=label)
    implementation = _artifact(run_state, "implementation_result")
    quick_deploy = _artifact(run_state, "quick_deploy_guide")
    implementation_done = bool(implementation and implementation.get("status") not in {None, "missing"})
    quick_deploy_done = bool(quick_deploy and quick_deploy.get("status") not in {None, "missing"})
    if implementation_done and quick_deploy_done:
        return _action(False, "实现结果和快速部署文档已经登记。", label=label)
    if not gateway_status.get("gateway_session_id"):
        return _action(False, "Gateway session 缺失，不能登记执行结果。", label=label)
    return _action(True, "可以登记实现结果和快速部署文档。", label=label)


def _pending_human_gates(run_state: dict[str, Any]) -> list[str]:
    return [
        str(gate.get("gate_id"))
        for gate in run_state.get("human_gates", [])
        if isinstance(gate, dict) and gate.get("status") == "pending" and gate.get("gate_id")
    ]


def _reviewable_artifact_ids(run_state: dict[str, Any]) -> list[str]:
    result: list[str] = []
    for artifact in run_state.get("artifacts", []):
        if not isinstance(artifact, dict):
            continue
        artifact_id = artifact.get("artifact_id")
        if artifact_id not in CONFIRMATION_ARTIFACTS:
            continue
        if artifact_id == "existing_project_analysis" and not run_state.get("requires_existing_project_analysis"):
            continue
        if artifact.get("status") in {"draft", "in_review"}:
            result.append(str(artifact_id))
    return result


def _artifact(run_state: dict[str, Any], artifact_id: str) -> dict[str, Any] | None:
    for artifact in run_state.get("artifacts", []):
        if isinstance(artifact, dict) and artifact.get("artifact_id") == artifact_id:
            return artifact
    return None


def _packet_content(latest_packet: dict[str, Any]) -> dict[str, Any]:
    content = latest_packet.get("content")
    return content if isinstance(content, dict) else latest_packet


def _packet_decision(latest_packet: dict[str, Any]) -> str | None:
    return latest_packet.get("decision_type") or _packet_content(latest_packet).get("decision_type")


def _packet_target(latest_packet: dict[str, Any]) -> Any:
    return latest_packet.get("target") or _packet_content(latest_packet).get("target")


def _packet_pending_outputs(latest_packet: dict[str, Any]) -> list[dict[str, Any]]:
    content = _packet_content(latest_packet)
    outputs = content.get("pending_outputs") or content.get("outputs_to_produce") or []
    return [item for item in outputs if isinstance(item, dict)]


def _packet_workspace_path(latest_packet: dict[str, Any]) -> str | None:
    content = _packet_content(latest_packet)
    workspace = content.get("workspace") if isinstance(content.get("workspace"), dict) else {}
    runtime = content.get("agent_runtime_contract") if isinstance(content.get("agent_runtime_contract"), dict) else {}
    return workspace.get("project_path") or runtime.get("cwd")


def _gateway_active(gateway_status: dict[str, Any]) -> bool:
    return bool(gateway_status.get("status") in ACTIVE_GATEWAY_STATUSES or gateway_status.get("abort_requested"))


def _gateway_completed_for_packet(latest_packet: dict[str, Any], gateway_status: dict[str, Any]) -> bool:
    if gateway_status.get("status") != "completed":
        return False
    packet_path = latest_packet.get("path")
    if packet_path and gateway_status.get("packet_path"):
        return packet_path == gateway_status.get("packet_path")
    return False


def _gateway_completed_with_produced_outputs(gateway_status: dict[str, Any]) -> bool:
    summary = gateway_status.get("artifact_result_summary")
    if not isinstance(summary, dict):
        return True
    produced_count = summary.get("produced_count")
    if isinstance(produced_count, int):
        return produced_count > 0
    return True


def _is_execution_context(
    run_state: dict[str, Any],
    latest_packet: dict[str, Any],
    gateway_status: dict[str, Any],
) -> bool:
    packet_target = _packet_target(latest_packet)
    packet_stage = _packet_content(latest_packet).get("stage")
    if packet_target or packet_stage:
        return bool(packet_target == "stage.execution" or packet_stage == "execution")
    if run_state.get("current_stage"):
        return run_state.get("current_stage") == "execution"
    return bool(
        gateway_status.get("packet_target") == "stage.execution"
    )


def _is_review_context(
    run_state: dict[str, Any],
    latest_packet: dict[str, Any],
    gateway_status: dict[str, Any],
) -> bool:
    packet_target = _packet_target(latest_packet)
    packet_stage = _packet_content(latest_packet).get("stage")
    if packet_target or packet_stage:
        return bool(packet_target == "stage.review" or packet_stage == "review")
    if run_state.get("current_stage"):
        return run_state.get("current_stage") == "review"
    return bool(
        gateway_status.get("packet_target") == "stage.review"
    )
