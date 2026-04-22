#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


FINAL_ARTIFACT_STATUSES = {"approved", "done"}
ACTIVE_ARTIFACT_STATUSES = {"draft", "in_review"}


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

    return {
        "artifact_id": artifact_id,
        "title": output_slot.get("title"),
        "required": output_slot.get("required", False),
        "format": output_slot.get("format"),
        "stage": output_slot.get("stage"),
        "description": output_slot.get("description"),
        "path_hint": output_slot.get("path_hint"),
        "current_status": current_status,
        "current_path": artifact.get("path") if artifact else None,
        "state_event_on_draft": {
            "schema_version": "1.0",
            "event_type": "artifact_status_changed",
            "actor": "ai",
            "artifact_id": artifact_id,
            "artifact_status": "draft",
            "title": output_slot.get("title") or artifact_id,
            "produced_by": manifest_id,
            "note": f"{manifest_id} produced `{artifact_id}` draft.",
        },
        "state_event_on_approved": {
            "schema_version": "1.0",
            "event_type": "artifact_status_changed",
            "actor": "human",
            "artifact_id": artifact_id,
            "artifact_status": "approved",
            "title": output_slot.get("title") or artifact_id,
            "produced_by": manifest_id,
            "note": f"`{artifact_id}` approved after review.",
        },
    }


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
        if item["current_status"] not in FINAL_ARTIFACT_STATUSES
    ]

    instructions = [
        "先读取 `references_to_load` 中列出的文档或参考代码。",
        "只使用 `inputs` 中已确认或已生成的产物作为前提。",
        "按 `outputs_to_produce` 的说明生成目标产物。",
        "不要跳过 `human_gate`，需要人工确认时只产出待确认材料。",
        "完成产物后，用对应的 `state_event_on_draft` 交给 state updater 写回状态。",
        "人工确认通过后，再用 `state_event_on_approved` 写回状态。",
    ]
    human_gate = manifest.get("human_gate") or {}
    if human_gate.get("required"):
        instructions.extend(
            [
                "本单元有强制人工确认门禁：产出目标 artifact 后必须停止。",
                "在人工确认通过前，不允许生成下一阶段 artifact。",
                "在 execution_todo 人工确认通过前，不允许修改项目代码。",
            ]
        )

    if manifest.get("rollback_to"):
        instructions.append("如果命中 `rollback_to.when` 中的情况，应停止执行并发起 rollback event。")

    return {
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
        "stop_after_outputs": bool(human_gate.get("required")),
        "rollback_to": manifest.get("rollback_to"),
        "recommended_next": manifest.get("recommended_next", []),
        "router_result": router_result,
        "execution_instructions": instructions,
    }


def build_stage_packet(
    run_state: dict[str, Any],
    target: str,
    router_result: dict[str, Any] | None,
) -> dict[str, Any]:
    stage = target.removeprefix("stage.")
    return {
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
        ],
    }


def build_wait_packet(run_state: dict[str, Any], router_result: dict[str, Any]) -> dict[str, Any]:
    gates = router_result.get("pending_human_gates") or [
        gate
        for gate in run_state.get("human_gates", [])
        if gate.get("status") == "pending"
    ]
    return {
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
            "fallback_event_type": "gate_status_changed",
            "note": "artifact 人工确认优先写 artifact_status_changed: approved；state_updater 会同步 gate 状态。只有没有对应 artifact 时才使用 gate_status_changed。",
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
            "如果确认对象是 artifact，人工确认通过后生成 artifact_status_changed event，artifact_status 设为 approved，并交给 state updater。",
            "只有没有对应 artifact 的 gate，才生成 gate_status_changed event。",
            "确认事件写回 run-state 后，必须重新调用 router；不要直接执行 router_result 中的调试候选项。",
        ],
    }


def build_blocked_packet(run_state: dict[str, Any], router_result: dict[str, Any]) -> dict[str, Any]:
    return {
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
        ],
    }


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

    if target.startswith("stage."):
        return build_stage_packet(run_state, target, router_result)

    manifest = manifests.get(target)
    if not manifest:
        raise ManifestExecutorError(f"manifest not found: {target}")

    return build_manifest_packet(run_state, manifest, router_result)


def markdown_packet(packet: dict[str, Any]) -> str:
    lines = [
        f"# Execution Packet: {packet.get('target')}",
        "",
        f"- decision_type: `{packet.get('decision_type')}`",
        f"- ready: `{packet.get('ready')}`",
        f"- current_stage: `{packet.get('current_stage')}`",
        f"- run_status: `{packet.get('run_status')}`",
        "",
    ]

    manifest = packet.get("manifest")
    if manifest:
        lines.extend(
            [
                "## Manifest",
                "",
                f"- id: `{manifest.get('id')}`",
                f"- kind: `{manifest.get('kind')}`",
                f"- name: {manifest.get('name')}",
                f"- purpose: {manifest.get('purpose')}",
                "",
            ]
        )

    if packet.get("references_to_load"):
        lines.extend(["## References To Load", ""])
        for ref in packet["references_to_load"]:
            lines.append(f"- `{ref}`")
        lines.append("")

    if packet.get("missing_required_inputs"):
        lines.extend(["## Missing Required Inputs", ""])
        for item in packet["missing_required_inputs"]:
            lines.append(f"- `{item['artifact_id']}`: {item.get('description')}")
        lines.append("")

    if packet.get("outputs_to_produce"):
        lines.extend(["## Outputs To Produce", ""])
        for item in packet["outputs_to_produce"]:
            lines.append(f"- `{item['artifact_id']}` ({item.get('format')}): {item.get('description')}")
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

    lines.extend(["## Instructions", ""])
    for item in packet.get("execution_instructions", []):
        lines.append(f"- {item}")

    return "\n".join(lines)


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
