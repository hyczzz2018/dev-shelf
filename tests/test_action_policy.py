from __future__ import annotations

import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import dev_shelf_action_policy as action_policy  # noqa: E402


def base_state() -> dict:
    return {
        "schema_version": "1.0",
        "run_id": "run_policy_demo",
        "project_name": "policy-demo",
        "current_stage": "implementation_planning",
        "status": "in_progress",
        "requires_existing_project_analysis": False,
        "artifacts": [
            {
                "artifact_id": "execution_todo",
                "title": "执行待办",
                "status": "approved",
                "path": "docs/demo/execution-todo.md",
            },
            {
                "artifact_id": "execution_todo_json",
                "title": "执行待办 JSON",
                "status": "done",
                "path": "docs/demo/execution-todo.json",
            },
        ],
        "human_gates": [],
    }


def run_manifest_packet() -> dict:
    return {
        "path": "runs/run_policy_demo/packets/0001-execution-packet.json",
        "decision_type": "run_manifest",
        "target": "template.spec",
        "content": {
            "pending_outputs": [
                {
                    "artifact_id": "spec",
                    "path": "docs/demo/spec.md",
                }
            ],
            "workspace": {
                "project_path": "/tmp/policy-demo",
            },
            "agent_runtime_contract": {
                "cwd": "/tmp/policy-demo",
                "can_modify_project_code": False,
            },
        },
    }


class ActionPolicyTests(unittest.TestCase):
    def test_pending_human_gate_blocks_gateway_and_continue(self) -> None:
        state = base_state()
        state["human_gates"] = [
            {
                "gate_id": "spec_approval",
                "status": "pending",
            }
        ]

        policy = action_policy.build_action_policy(state, run_manifest_packet())
        actions = policy["actions"]

        self.assertFalse(actions["can_start_gateway"]["allowed"])
        self.assertIn("待人工确认", actions["can_start_gateway"]["reason"])
        self.assertFalse(actions["can_continue_workflow"]["allowed"])

    def test_start_gateway_allowed_for_runnable_run_manifest(self) -> None:
        policy = action_policy.build_action_policy(base_state(), run_manifest_packet())

        self.assertTrue(policy["actions"]["can_start_gateway"]["allowed"])

    def test_start_gateway_uses_review_label_for_review_packet(self) -> None:
        state = base_state()
        state["current_stage"] = "review"
        packet = run_manifest_packet()
        packet["target"] = "stage.review"
        packet["content"]["pending_outputs"] = [
            {
                "artifact_id": "review_report",
                "path": "docs/demo/review-report.md",
            }
        ]

        policy = action_policy.build_action_policy(state, packet)

        self.assertTrue(policy["actions"]["can_start_gateway"]["allowed"])
        self.assertEqual(policy["actions"]["can_start_gateway"]["label"], "生成复查报告")

    def test_stale_execution_gateway_does_not_block_review_packet(self) -> None:
        state = base_state()
        state["current_stage"] = "review"
        packet = run_manifest_packet()
        packet["target"] = "stage.review"
        packet["content"]["stage"] = "review"
        packet["content"]["agent_runtime_contract"]["can_modify_project_code"] = False
        packet["content"]["pending_outputs"] = [
            {
                "artifact_id": "review_report",
                "path": "docs/demo/review-report.md",
            }
        ]

        policy = action_policy.build_action_policy(
            state,
            packet,
            {
                "status": "completed",
                "packet_target": "stage.execution",
                "packet_path": "runs/run_policy_demo/packets/old-execution-packet.json",
                "artifact_result_summary": {
                    "output_count": 2,
                    "produced_count": 2,
                },
            },
        )

        action = policy["actions"]["can_start_gateway"]
        self.assertTrue(action["allowed"])
        self.assertEqual(action["label"], "生成复查报告")

    def test_completed_gateway_for_current_packet_cannot_start_again(self) -> None:
        packet = run_manifest_packet()
        policy = action_policy.build_action_policy(
            base_state(),
            packet,
            {
                "status": "completed",
                "packet_path": packet["path"],
            },
        )

        self.assertFalse(policy["actions"]["can_start_gateway"]["allowed"])
        self.assertIn("已完成", policy["actions"]["can_start_gateway"]["reason"])

    def test_completed_gateway_without_outputs_can_start_again(self) -> None:
        packet = run_manifest_packet()
        policy = action_policy.build_action_policy(
            base_state(),
            packet,
            {
                "status": "completed",
                "packet_path": packet["path"],
                "artifact_result_summary": {
                    "output_count": 1,
                    "produced_count": 0,
                    "missing_count": 1,
                },
            },
        )

        self.assertTrue(policy["actions"]["can_start_gateway"]["allowed"])
        self.assertEqual(policy["actions"]["can_start_gateway"]["label"], "重新生成")
        self.assertIn("未产出", policy["actions"]["can_start_gateway"]["reason"])

    def test_execution_completed_gateway_without_outputs_cannot_start_again(self) -> None:
        state = base_state()
        state["current_stage"] = "execution"
        packet = run_manifest_packet()
        packet["target"] = "stage.execution"
        packet["content"]["agent_runtime_contract"]["can_modify_project_code"] = True
        policy = action_policy.build_action_policy(
            state,
            packet,
            {
                "status": "completed",
                "packet_target": "stage.execution",
                "packet_path": packet["path"],
                "artifact_result_summary": {
                    "output_count": 1,
                    "produced_count": 0,
                    "missing_count": 1,
                },
            },
        )

        self.assertFalse(policy["actions"]["can_start_gateway"]["allowed"])
        self.assertIn("已完成", policy["actions"]["can_start_gateway"]["reason"])

    def test_register_implementation_result_requires_execution_completed_gateway(self) -> None:
        state = base_state()
        state["current_stage"] = "execution"
        packet = run_manifest_packet()
        packet["target"] = "stage.execution"
        packet["content"]["agent_runtime_contract"]["can_modify_project_code"] = True
        policy = action_policy.build_action_policy(
            state,
            packet,
            {
                "status": "completed",
                "packet_target": "stage.execution",
                "packet_path": packet["path"],
                "gateway_session_id": "session-demo",
            },
        )

        self.assertTrue(policy["actions"]["can_register_implementation_result"]["allowed"])

    def test_register_execution_result_remains_allowed_when_quick_deploy_missing(self) -> None:
        state = base_state()
        state["current_stage"] = "execution"
        state["artifacts"].append(
            {
                "artifact_id": "implementation_result",
                "title": "实现结果",
                "status": "done",
                "path": "docs/demo/implementation-result.md",
            }
        )
        packet = run_manifest_packet()
        packet["target"] = "stage.execution"
        packet["content"]["agent_runtime_contract"]["can_modify_project_code"] = True
        policy = action_policy.build_action_policy(
            state,
            packet,
            {
                "status": "completed",
                "packet_target": "stage.execution",
                "packet_path": packet["path"],
                "gateway_session_id": "session-demo",
            },
        )

        action = policy["actions"]["can_register_implementation_result"]
        self.assertTrue(action["allowed"])
        self.assertEqual(action["label"], "登记执行结果")
        self.assertIn("快速部署文档", action["reason"])

    def test_non_review_artifact_cannot_be_revised(self) -> None:
        state = base_state()

        policy = action_policy.build_action_policy(state, run_manifest_packet())

        self.assertFalse(policy["actions"]["can_revise_artifact"]["allowed"])
        self.assertEqual(policy["actions"]["can_revise_artifact"]["targets"], [])

    def test_draft_confirmation_artifact_can_be_confirmed_and_revised(self) -> None:
        state = base_state()
        state["artifacts"].append(
            {
                "artifact_id": "spec",
                "title": "项目 spec",
                "status": "draft",
                "path": "docs/demo/spec.md",
            }
        )

        policy = action_policy.build_action_policy(state, run_manifest_packet())

        self.assertTrue(policy["actions"]["can_confirm_artifact"]["allowed"])
        self.assertEqual(policy["actions"]["can_confirm_artifact"]["targets"], ["spec"])
        self.assertTrue(policy["actions"]["can_revise_artifact"]["allowed"])

    def test_draft_review_report_can_be_confirmed_and_revised(self) -> None:
        state = base_state()
        state["current_stage"] = "review"
        state["artifacts"].append(
            {
                "artifact_id": "review_report",
                "title": "复查报告",
                "status": "draft",
                "path": "docs/demo/review-report.md",
            }
        )

        policy = action_policy.build_action_policy(state, run_manifest_packet())

        self.assertTrue(policy["actions"]["can_confirm_artifact"]["allowed"])
        self.assertEqual(policy["actions"]["can_confirm_artifact"]["targets"], ["review_report"])
        self.assertTrue(policy["actions"]["can_revise_artifact"]["allowed"])


if __name__ == "__main__":
    unittest.main()
