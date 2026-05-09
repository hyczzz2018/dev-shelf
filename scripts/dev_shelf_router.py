#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import dev_shelf_workspace as workspace_contract


FINAL_ARTIFACT_STATUSES = {"approved", "done"}
ACTIVE_ARTIFACT_STATUSES = {"draft", "in_review"}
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
IMPLEMENTATION_RESULT_ARTIFACT_ID = "implementation_result"
QUICK_DEPLOY_GUIDE_ARTIFACT_ID = "quick_deploy_guide"
REVIEW_REPORT_ARTIFACT_ID = "review_report"
STAGE_SEQUENCE = [
    "idea",
    "requirements_drafting",
    "requirement_confirmation",
    "discussion",
    "routing",
    "skill_selection",
    "confirmed_requirement",
    "spec_drafting",
    "spec_confirmation",
    "reuse_decision",
    "implementation_planning",
    "execution",
    "review",
    "completed",
]


@dataclass
class Candidate:
    manifest_id: str
    manifest_kind: str
    score: int
    reasons: list[str]
    outputs: list[str]
    recommended_next: list[str]


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def load_manifests(manifests_dir: Path) -> list[dict[str, Any]]:
    manifests: list[dict[str, Any]] = []
    for path in sorted(manifests_dir.glob("*.json")):
        manifests.append(load_json(path))
    return manifests


def build_artifact_index(run_state: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        artifact["artifact_id"]: artifact
        for artifact in run_state.get("artifacts", [])
        if isinstance(artifact, dict) and "artifact_id" in artifact
    }


def build_gate_index(run_state: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        gate["gate_id"]: gate
        for gate in run_state.get("human_gates", [])
        if isinstance(gate, dict) and "gate_id" in gate
    }


def resolve_field(
    run_state: dict[str, Any],
    field: str,
    artifact_index: dict[str, dict[str, Any]],
    gate_index: dict[str, dict[str, Any]],
) -> Any:
    parts = field.split(".")
    if not parts:
        return None

    if parts[0] == "artifacts" and len(parts) >= 3:
        node: Any = artifact_index.get(parts[1])
        for part in parts[2:]:
            if not isinstance(node, dict):
                return None
            node = node.get(part)
        return node

    if parts[0] == "human_gates" and len(parts) >= 3:
        node = gate_index.get(parts[1])
        for part in parts[2:]:
            if not isinstance(node, dict):
                return None
            node = node.get(part)
        return node

    node = run_state
    for part in parts:
        if not isinstance(node, dict):
            return None
        node = node.get(part)
    return node


def evaluate_condition(
    run_state: dict[str, Any],
    condition: dict[str, Any],
    artifact_index: dict[str, dict[str, Any]],
    gate_index: dict[str, dict[str, Any]],
) -> bool:
    value = resolve_field(run_state, condition["field"], artifact_index, gate_index)
    operator = condition["operator"]
    expected = condition.get("value")

    if operator == "exists":
        return value is not None
    if operator == "not_exists":
        return value is None
    if operator == "eq":
        return value == expected
    if operator == "ne":
        return value != expected
    if operator == "in":
        return value in (expected or [])
    if operator == "not_in":
        return value not in (expected or [])
    if operator == "contains":
        return expected in value if value is not None else False
    if operator == "not_contains":
        return expected not in value if value is not None else True
    if operator == "gte":
        return value is not None and expected is not None and value >= expected
    if operator == "lte":
        return value is not None and expected is not None and value <= expected
    if operator == "true":
        return value is True
    if operator == "false":
        return value is False
    return False


def artifact_is_final(artifact_index: dict[str, dict[str, Any]], artifact_id: str) -> bool:
    artifact = artifact_index.get(artifact_id)
    if not artifact:
        return False
    return artifact.get("status") in FINAL_ARTIFACT_STATUSES


def execution_outputs_are_final(artifact_index: dict[str, dict[str, Any]]) -> bool:
    return artifact_is_final(artifact_index, IMPLEMENTATION_RESULT_ARTIFACT_ID) and artifact_is_final(
        artifact_index,
        QUICK_DEPLOY_GUIDE_ARTIFACT_ID,
    )


def manifest_output_is_complete(output: dict[str, Any], artifact: dict[str, Any] | None) -> bool:
    if not artifact:
        return False
    status = artifact.get("status")
    if status in FINAL_ARTIFACT_STATUSES:
        return True
    if (
        output.get("review_required") is False
        and status in ACTIVE_ARTIFACT_STATUSES
        and bool(artifact.get("path"))
    ):
        return True
    return False


def artifact_gate_id(artifact_id: str) -> str:
    return f"{artifact_id}_approval"


def artifact_requires_confirmation(run_state: dict[str, Any], artifact_id: str) -> bool:
    if artifact_id == "existing_project_analysis":
        return bool(run_state.get("requires_existing_project_analysis", False))
    return artifact_id in CONFIRMATION_GATES


def pending_human_gates(
    run_state: dict[str, Any],
    artifact_index: dict[str, dict[str, Any]] | None = None,
    gate_index: dict[str, dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    gates = [gate for gate in run_state.get("human_gates", []) if gate.get("status") == "pending"]
    artifact_index = artifact_index or build_artifact_index(run_state)
    gate_index = gate_index or build_gate_index(run_state)
    seen = {gate.get("gate_id") for gate in gates}

    for artifact_id, config in CONFIRMATION_GATES.items():
        if not artifact_requires_confirmation(run_state, artifact_id):
            continue
        artifact = artifact_index.get(artifact_id)
        if not artifact or artifact.get("status") not in ACTIVE_ARTIFACT_STATUSES:
            continue
        gate_id = artifact_gate_id(artifact_id)
        existing_gate = gate_index.get(gate_id)
        if existing_gate and existing_gate.get("status") in {"approved", "waived"}:
            continue
        if gate_id in seen:
            continue
        gates.append(
            {
                "gate_id": gate_id,
                "label": config["label"],
                "required_for_stage": config["required_for_stage"],
                "status": "pending",
                "owner": "developer",
            }
        )
        seen.add(gate_id)
    return gates


def manifest_confirmation_block(
    manifest_id: str,
    run_state: dict[str, Any],
    artifact_index: dict[str, dict[str, Any]],
) -> str | None:
    if (
        manifest_id == "template.spec"
        and run_state.get("requires_existing_project_analysis")
        and not artifact_is_final(artifact_index, "existing_project_analysis")
    ):
        return "现有项目分析未人工确认前，不允许生成 spec。"

    if (
        workspace_contract.manifest_requires_workspace(manifest_id)
        and not workspace_contract.workspace_is_confirmed(run_state)
    ):
        return "workspace 未人工确认前，不允许读取真实项目做现有项目分析。"

    if manifest_id == "template.reuse-decision" and not artifact_is_final(artifact_index, "spec"):
        return "spec 未人工确认前，不允许生成复用判断。"

    if manifest_id == "template.execution-todo":
        if not artifact_is_final(artifact_index, "spec"):
            return "spec 未人工确认前，不允许拆执行待办。"
        if not artifact_is_final(artifact_index, "reuse_decision"):
            return "复用判断未人工确认前，不允许拆执行待办。"

    return None


def stage_confirmation_blocks(
    run_state: dict[str, Any],
    artifact_index: dict[str, dict[str, Any]],
    stage_id: str | None,
) -> list[dict[str, Any]]:
    if not stage_id or stage_id not in STAGE_SEQUENCE:
        return []

    stage_index = STAGE_SEQUENCE.index(stage_id)
    required: list[tuple[str, str]] = []
    if (
        run_state.get("requires_existing_project_analysis")
        and stage_index >= STAGE_SEQUENCE.index("spec_drafting")
    ):
        required.append(("existing_project_analysis", "进入 spec 前必须人工确认现有项目分析。"))
    if stage_index >= STAGE_SEQUENCE.index("reuse_decision"):
        required.append(("spec", "进入复用判断或后续阶段前必须人工确认 spec。"))
    if stage_index >= STAGE_SEQUENCE.index("implementation_planning"):
        required.append(("reuse_decision", "进入实施规划或后续阶段前必须人工确认复用判断。"))
    if stage_index >= STAGE_SEQUENCE.index("execution"):
        required.append(("execution_todo", "进入代码实现前必须人工确认执行待办。"))
    if stage_index >= STAGE_SEQUENCE.index("review"):
        required.append((IMPLEMENTATION_RESULT_ARTIFACT_ID, "进入复查前必须登记实现结果。"))
        required.append((QUICK_DEPLOY_GUIDE_ARTIFACT_ID, "进入复查前必须登记快速部署文档。"))
    if stage_index >= STAGE_SEQUENCE.index("completed"):
        required.append((REVIEW_REPORT_ARTIFACT_ID, "进入完成前必须人工确认复查报告。"))

    blocks: list[dict[str, Any]] = []
    for artifact_id, reason in required:
        artifact = artifact_index.get(artifact_id)
        status = artifact.get("status") if artifact else "missing"
        if status not in FINAL_ARTIFACT_STATUSES:
            blocks.append(
                {
                    "artifact_id": artifact_id,
                    "current_status": status,
                    "required_status": sorted(FINAL_ARTIFACT_STATUSES),
                    "reason": reason,
                }
            )
    if stage_index >= STAGE_SEQUENCE.index("execution") and not workspace_contract.workspace_is_confirmed(run_state):
        blocks.append(
            {
                "gate_id": workspace_contract.WORKSPACE_GATE_ID,
                "current_status": workspace_contract.workspace_confirmation_status(run_state),
                "required_status": ["confirmed"],
                "reason": "进入代码实现前必须人工确认 workspace。",
            }
        )
    return blocks


def workspace_gate_needed_for_current_step(
    run_state: dict[str, Any],
    artifact_index: dict[str, dict[str, Any]],
) -> dict[str, Any] | None:
    if workspace_contract.workspace_is_confirmed(run_state):
        return None
    current_stage = run_state.get("current_stage")
    if (
        run_state.get("requires_existing_project_analysis")
        and current_stage in {"confirmed_requirement", "skill_selection"}
        and not artifact_is_final(artifact_index, "existing_project_analysis")
    ):
        return workspace_contract.workspace_gate(
            required_for_stage="confirmed_requirement",
            note="workspace 未确认，不能读取真实项目做现有项目分析。",
        )
    if current_stage == "implementation_planning" and artifact_is_final(artifact_index, "execution_todo"):
        return workspace_contract.workspace_gate(
            required_for_stage="execution",
            note="workspace 未确认，不能进入代码实现。",
        )
    return None


def blocking_items_for_stage(run_state: dict[str, Any], stage_id: str | None) -> list[dict[str, Any]]:
    if not stage_id:
        return []
    return [
        item
        for item in run_state.get("unresolved_items", [])
        if item.get("blocks_stage") == stage_id
    ]


def score_manifest(
    manifest: dict[str, Any],
    run_state: dict[str, Any],
    artifact_index: dict[str, dict[str, Any]],
    gate_index: dict[str, dict[str, Any]],
) -> Candidate | None:
    task_type = run_state.get("task_type")
    current_stage = run_state.get("current_stage")
    trigger = manifest.get("trigger", {})

    if task_type not in trigger.get("task_types", []):
        return None
    if current_stage not in trigger.get("current_stages", []):
        return None

    if manifest_confirmation_block(manifest["id"], run_state, artifact_index):
        return None

    reasons: list[str] = []
    for condition in manifest.get("entry_conditions", []):
        if not evaluate_condition(run_state, condition, artifact_index, gate_index):
            return None

    score = 0
    outputs: list[str] = []
    has_pending_output = False
    for output in manifest.get("outputs", []):
        artifact_id = output["artifact_id"]
        outputs.append(artifact_id)
        artifact = artifact_index.get(artifact_id)
        status = artifact.get("status") if artifact else "missing"

        if manifest_output_is_complete(output, artifact):
            continue
        has_pending_output = True
        if status in ACTIVE_ARTIFACT_STATUSES:
            score += 2
            reasons.append(f"产物 `{artifact_id}` 当前状态为 `{status}`。")
            continue
        if status == "rejected":
            score += 3
            reasons.append(f"产物 `{artifact_id}` 之前被拒绝，需要重新生成。")
            continue

        score += 4 if output.get("required") else 1
        reasons.append(f"产物 `{artifact_id}` 还不存在或仍是缺失状态。")

    if not has_pending_output:
        return None

    if manifest["id"] in run_state.get("selected_units", []):
        score += 2
        reasons.append("该单元已经被当前运行选中。")

    if manifest.get("kind") == "playbook":
        score += 1

    if score <= 0:
        return None

    return Candidate(
        manifest_id=manifest["id"],
        manifest_kind=manifest["kind"],
        score=score,
        reasons=reasons,
        outputs=outputs,
        recommended_next=manifest.get("recommended_next", []),
    )


def rank_candidates(
    manifests: list[dict[str, Any]],
    run_state: dict[str, Any],
    artifact_index: dict[str, dict[str, Any]],
    gate_index: dict[str, dict[str, Any]],
) -> list[Candidate]:
    candidates: list[Candidate] = []
    for manifest in manifests:
        candidate = score_manifest(manifest, run_state, artifact_index, gate_index)
        if candidate is not None:
            candidates.append(candidate)
    return sorted(candidates, key=lambda item: (-item.score, item.manifest_id))


def infer_next_stage(
    run_state: dict[str, Any],
    artifact_index: dict[str, dict[str, Any]],
) -> tuple[str | None, str | None]:
    current_stage = run_state.get("current_stage")

    next_allowed = [
        stage for stage in run_state.get("next_allowed", []) if stage != current_stage
    ]
    if next_allowed:
        return next_allowed[0], "run state 已显式给出允许进入的下一阶段。"

    if current_stage == "spec_confirmation" and artifact_is_final(artifact_index, "spec"):
        return "reuse_decision", "spec 已确认完成，可以进入复用判断。"

    if current_stage == "reuse_decision" and artifact_is_final(artifact_index, "reuse_decision"):
        return "implementation_planning", "复用边界已明确，可以进入待办拆解。"

    if current_stage == "implementation_planning" and artifact_is_final(artifact_index, "execution_todo"):
        return "execution", "执行待办已完成，可以进入实现阶段。"

    if current_stage == "execution" and execution_outputs_are_final(artifact_index):
        return "review", "实现阶段完成后应进入 review。"

    if current_stage == "review":
        if artifact_is_final(artifact_index, REVIEW_REPORT_ARTIFACT_ID):
            return "completed", "复查报告已确认，可以进入 completed。"
        return None, None

    if current_stage in STAGE_SEQUENCE:
        current_index = STAGE_SEQUENCE.index(current_stage)
        if current_index + 1 < len(STAGE_SEQUENCE):
            return STAGE_SEQUENCE[current_index + 1], "按默认阶段顺序推进。"

    return None, None


def candidate_payload(candidate: Candidate) -> dict[str, Any]:
    return {
        "id": candidate.manifest_id,
        "kind": candidate.manifest_kind,
        "score": candidate.score,
        "outputs": candidate.outputs,
        "recommended_next": candidate.recommended_next,
        "reasons": candidate.reasons,
    }


def route_run_state(run_state: dict[str, Any], manifests: list[dict[str, Any]]) -> dict[str, Any]:
    artifact_index = build_artifact_index(run_state)
    gate_index = build_gate_index(run_state)
    candidates = rank_candidates(manifests, run_state, artifact_index, gate_index)
    current_stage = run_state.get("current_stage")
    status = run_state.get("status")

    if status == "awaiting_human":
        gates = pending_human_gates(run_state, artifact_index, gate_index)
        return {
            "run_id": run_state.get("run_id"),
            "current_stage": current_stage,
            "status": status,
            "decision_type": "wait_for_human",
            "target": [gate.get("gate_id") for gate in gates],
            "reason": "当前运行正在等待人工确认，暂不自动推进。",
            "pending_human_gates": gates,
            "debug_candidates_before_approval": [candidate_payload(item) for item in candidates],
            "next_step_after_approval": "人工确认写回状态后，必须重新调用 router；不要直接执行调试候选项。",
        }

    gates = pending_human_gates(run_state, artifact_index, gate_index)
    if gates:
        return {
            "run_id": run_state.get("run_id"),
            "current_stage": current_stage,
            "status": status,
            "decision_type": "wait_for_human",
            "target": [gate.get("gate_id") for gate in gates],
            "reason": "存在待人工确认的流程产物，暂不自动推进。",
            "pending_human_gates": gates,
            "debug_candidates_before_approval": [candidate_payload(item) for item in candidates],
            "next_step_after_approval": "人工确认写回状态后，必须重新调用 router；不要直接执行调试候选项。",
        }

    workspace_gate = workspace_gate_needed_for_current_step(run_state, artifact_index)
    if workspace_gate:
        return {
            "run_id": run_state.get("run_id"),
            "current_stage": current_stage,
            "status": status,
            "decision_type": "wait_for_human",
            "target": [workspace_gate.get("gate_id")],
            "reason": workspace_gate.get("decision_note"),
            "pending_human_gates": [workspace_gate],
            "debug_candidates_before_approval": [candidate_payload(item) for item in candidates],
            "next_step_after_approval": "workspace 确认写回状态后，必须重新调用 router。",
        }

    blocking_now = blocking_items_for_stage(run_state, current_stage)
    if status == "blocked" or blocking_now:
        return {
            "run_id": run_state.get("run_id"),
            "current_stage": current_stage,
            "status": status,
            "decision_type": "blocked",
            "target": current_stage,
            "reason": "当前阶段存在阻塞项，应该先清理未解决问题。",
            "blocking_items": blocking_now,
            "candidates": [candidate_payload(item) for item in candidates],
        }

    if current_stage == "execution" and not execution_outputs_are_final(artifact_index):
        return {
            "run_id": run_state.get("run_id"),
            "current_stage": current_stage,
            "status": status,
            "decision_type": "run_manifest",
            "target": "stage.execution",
            "reason": "已进入代码实现阶段，应基于 execution_todo_json 启动 Gateway 修改真实项目。",
        }

    if current_stage == "review" and not artifact_is_final(artifact_index, REVIEW_REPORT_ARTIFACT_ID):
        review_blocks = stage_confirmation_blocks(run_state, artifact_index, "review")
        if review_blocks:
            return {
                "run_id": run_state.get("run_id"),
                "current_stage": current_stage,
                "status": status,
                "decision_type": "blocked",
                "target": "stage.review",
                "reason": "复查阶段需要的执行结果尚未完成，暂不允许生成复查报告。",
                "blocking_items": review_blocks,
            }
        return {
            "run_id": run_state.get("run_id"),
            "current_stage": current_stage,
            "status": status,
            "decision_type": "run_manifest",
            "target": "stage.review",
            "reason": "已进入复查阶段，应基于实现结果和快速部署文档生成复查报告。",
        }

    if candidates:
        primary = candidates[0]
        return {
            "run_id": run_state.get("run_id"),
            "current_stage": current_stage,
            "status": status,
            "decision_type": "run_manifest",
            "target": primary.manifest_id,
            "reason": "已找到满足触发条件且当前最需要运行的 manifest。",
            "candidate_count": len(candidates),
            "candidates": [candidate_payload(item) for item in candidates],
        }

    next_stage, next_reason = infer_next_stage(run_state, artifact_index)
    if next_stage:
        confirmation_blocks = stage_confirmation_blocks(run_state, artifact_index, next_stage)
        if confirmation_blocks:
            return {
                "run_id": run_state.get("run_id"),
                "current_stage": current_stage,
                "status": status,
                "decision_type": "blocked",
                "target": f"stage.{next_stage}",
                "reason": "下一阶段需要的人工确认产物尚未通过，暂不允许推进。",
                "blocking_items": confirmation_blocks,
            }
        blocking_next = blocking_items_for_stage(run_state, next_stage)
        if blocking_next:
            return {
                "run_id": run_state.get("run_id"),
                "current_stage": current_stage,
                "status": status,
                "decision_type": "blocked",
                "target": next_stage,
                "reason": "下一阶段存在阻塞项，暂不建议推进。",
                "blocking_items": blocking_next,
            }
        return {
            "run_id": run_state.get("run_id"),
            "current_stage": current_stage,
            "status": status,
            "decision_type": "enter_stage",
            "target": f"stage.{next_stage}",
            "reason": next_reason,
        }

    return {
        "run_id": run_state.get("run_id"),
        "current_stage": current_stage,
        "status": status,
        "decision_type": "no_route",
        "target": None,
        "reason": "当前没有找到可运行的 manifest，也无法推断下一阶段。",
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Route a dev-shelf run state to the next manifest or stage."
    )
    parser.add_argument(
        "--run-state",
        required=True,
        help="Path to the run state JSON file.",
    )
    parser.add_argument(
        "--manifests-dir",
        default="schemas/manifests",
        help="Directory containing active manifest JSON files.",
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

    run_state = load_json(run_state_path)
    manifests = load_manifests(manifests_dir)
    result = route_run_state(run_state, manifests)

    dump_kwargs = {"ensure_ascii": False}
    if args.pretty:
        dump_kwargs["indent"] = 2
    print(json.dumps(result, **dump_kwargs))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
