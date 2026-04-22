#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import dev_shelf_router as router


DEFAULT_LABELS = Path("schemas/display-labels.zh.json")
DEFAULT_MANIFESTS_DIR = Path("schemas/manifests")


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def label(labels: dict[str, Any], section: str, value: str | None, fallback: str = "-") -> str:
    if value is None:
        return fallback
    return labels.get(section, {}).get(value, value)


def artifact_label(labels: dict[str, Any], artifact_id: str | None) -> str:
    return label(labels, "artifacts", artifact_id)


def gate_label(labels: dict[str, Any], gate: dict[str, Any]) -> str:
    gate_id = gate.get("gate_id")
    if gate_id in labels.get("gate_labels", {}):
        return labels["gate_labels"][gate_id]
    if gate.get("label"):
        return str(gate["label"])
    return str(gate_id or "人工确认")


def blocked_actions_for_gate(labels: dict[str, Any], gate: dict[str, Any]) -> list[str]:
    gate_id = gate.get("gate_id")
    if gate_id in labels.get("blocked_actions", {}):
        return labels["blocked_actions"][gate_id]
    required_stage = gate.get("required_for_stage")
    if required_stage == "execution":
        return ["确认前不允许进入代码实现", "确认前不允许修改代码"]
    return ["确认前不允许进入下一阶段"]


def artifact_index(run_state: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        item["artifact_id"]: item
        for item in run_state.get("artifacts", [])
        if isinstance(item, dict) and item.get("artifact_id")
    }


def latest_history_time(run_state: dict[str, Any]) -> str | None:
    history = run_state.get("history", [])
    if not isinstance(history, list):
        return None
    for item in reversed(history):
        if isinstance(item, dict) and item.get("at"):
            return str(item["at"])
    return None


def pending_gates_from_router_or_state(
    run_state: dict[str, Any],
    router_result: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    if router_result and router_result.get("pending_human_gates"):
        return [
            item
            for item in router_result.get("pending_human_gates", [])
            if isinstance(item, dict)
        ]
    return [
        item
        for item in run_state.get("human_gates", [])
        if isinstance(item, dict) and item.get("status") == "pending"
    ]


def next_action_text(
    labels: dict[str, Any],
    run_state: dict[str, Any],
    router_result: dict[str, Any] | None,
    pending_gates: list[dict[str, Any]],
) -> str:
    if pending_gates:
        names = "、".join(gate_label(labels, gate) for gate in pending_gates)
        return f"请先处理人工确认：{names}。"

    if not router_result:
        return "请运行下一步判断器，确认当前任务下一步。"

    decision_type = router_result.get("decision_type")
    target = router_result.get("target")
    if decision_type == "run_manifest":
        manifest_label = str(target or "流程单元")
        return f"可以进入下一步：{manifest_label}。"
    if decision_type == "enter_stage":
        stage = str(target or "").removeprefix("stage.")
        return f"可以进入阶段：{label(labels, 'stages', stage)}。"
    if decision_type == "blocked":
        return "当前被阻塞，请先处理阻塞项。"
    if decision_type == "no_route":
        return "当前没有可执行下一步，请检查任务状态或补充产物。"
    return "请根据当前状态继续推进。"


def title_for(
    labels: dict[str, Any],
    run_state: dict[str, Any],
    router_result: dict[str, Any] | None,
    pending_gates: list[dict[str, Any]],
) -> str:
    if pending_gates:
        return "等待人工确认"
    if router_result:
        return label(labels, "decision_types", router_result.get("decision_type"))
    return label(labels, "statuses", run_state.get("status"))


def build_summary(
    run_state: dict[str, Any],
    router_result: dict[str, Any] | None,
    labels: dict[str, Any],
) -> dict[str, Any]:
    pending_gates = pending_gates_from_router_or_state(run_state, router_result)
    artifact_map = artifact_index(run_state)
    pending_confirmations = [gate_label(labels, gate) for gate in pending_gates]
    blocked_actions: list[str] = []
    for gate in pending_gates:
        for action in blocked_actions_for_gate(labels, gate):
            if action not in blocked_actions:
                blocked_actions.append(action)

    decision_type = router_result.get("decision_type") if router_result else None
    target = router_result.get("target") if router_result else None

    summary = {
        "title": title_for(labels, run_state, router_result, pending_gates),
        "run_id": run_state.get("run_id"),
        "project_name": run_state.get("project_name"),
        "request_summary": run_state.get("request_summary"),
        "task_type_label": label(labels, "task_types", run_state.get("task_type")),
        "project_context_label": label(labels, "project_contexts", run_state.get("project_context")),
        "current_stage_label": label(labels, "stages", run_state.get("current_stage")),
        "status_label": label(labels, "statuses", run_state.get("status")),
        "decision_label": label(labels, "decision_types", decision_type) if decision_type else None,
        "decision_type": decision_type,
        "target": target,
        "pending_confirmations": pending_confirmations,
        "next_action": next_action_text(labels, run_state, router_result, pending_gates),
        "blocked_actions": blocked_actions,
        "updated_at": latest_history_time(run_state),
        "artifacts": [
            {
                "artifact_id": artifact_id,
                "label": artifact_label(labels, artifact_id),
                "status": artifact.get("status"),
                "path": artifact.get("path"),
            }
            for artifact_id, artifact in artifact_map.items()
        ],
    }

    if router_result and router_result.get("reason"):
        summary["reason"] = router_result["reason"]
    if router_result and router_result.get("next_step_after_approval"):
        summary["next_step_after_approval"] = router_result["next_step_after_approval"]
    return summary


def markdown_summary(summary: dict[str, Any]) -> str:
    lines = [
        f"# {summary['title']}",
        "",
        f"- 任务：{summary.get('project_name') or summary.get('run_id')}",
        f"- 当前阶段：{summary.get('current_stage_label')}",
        f"- 当前状态：{summary.get('status_label')}",
        f"- 任务类型：{summary.get('task_type_label')}",
        f"- 项目上下文：{summary.get('project_context_label')}",
    ]
    if summary.get("decision_label"):
        lines.append(f"- 下一步判断：{summary['decision_label']}")
    if summary.get("updated_at"):
        lines.append(f"- 最近更新：{summary['updated_at']}")

    lines.extend(["", "## 下一步", "", summary["next_action"], ""])

    if summary.get("pending_confirmations"):
        lines.extend(["## 等待确认", ""])
        for item in summary["pending_confirmations"]:
            lines.append(f"- {item}")
        lines.append("")

    if summary.get("blocked_actions"):
        lines.extend(["## 暂时禁止", ""])
        for item in summary["blocked_actions"]:
            lines.append(f"- {item}")
        lines.append("")

    if summary.get("next_step_after_approval"):
        lines.extend(["## 确认后", "", summary["next_step_after_approval"], ""])

    if summary.get("artifacts"):
        lines.extend(["## 阶段产物", ""])
        for artifact in summary["artifacts"]:
            path = f" -> {artifact['path']}" if artifact.get("path") else ""
            lines.append(f"- {artifact['label']}：{artifact.get('status')}{path}")
        lines.append("")

    return "\n".join(lines)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Explain a dev-shelf run state in human-readable Chinese."
    )
    parser.add_argument("--run-state", required=True, help="Path to run-state.json.")
    parser.add_argument("--router-result", help="Optional precomputed router result JSON.")
    parser.add_argument(
        "--manifests-dir",
        default=str(DEFAULT_MANIFESTS_DIR),
        help="Manifest directory used when router-result is not provided.",
    )
    parser.add_argument(
        "--labels",
        default=str(DEFAULT_LABELS),
        help="Display labels JSON.",
    )
    parser.add_argument(
        "--format",
        choices=["json", "markdown"],
        default="markdown",
        help="Output format.",
    )
    parser.add_argument("--pretty", action="store_true", help="Pretty-print JSON.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    run_state_path = Path(args.run_state)
    labels_path = Path(args.labels)
    if not run_state_path.exists():
        print(f"run state not found: {run_state_path}", file=sys.stderr)
        return 1
    if not labels_path.exists():
        print(f"labels not found: {labels_path}", file=sys.stderr)
        return 1

    try:
        run_state = load_json(run_state_path)
        labels = load_json(labels_path)
        if args.router_result:
            router_result = load_json(Path(args.router_result))
        else:
            manifests = router.load_manifests(Path(args.manifests_dir))
            router_result = router.route_run_state(run_state, manifests)
        summary = build_summary(run_state, router_result, labels)
    except (json.JSONDecodeError, OSError) as exc:
        print(f"explain state failed: {exc}", file=sys.stderr)
        return 1

    if args.format == "json":
        kwargs: dict[str, Any] = {"ensure_ascii": False}
        if args.pretty:
            kwargs["indent"] = 2
        print(json.dumps(summary, **kwargs))
    else:
        print(markdown_summary(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
