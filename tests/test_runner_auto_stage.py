from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import dev_shelf_run_files as run_files  # noqa: E402
import dev_shelf_runner as runner  # noqa: E402


MANIFESTS_DIR = ROOT / "schemas" / "manifests"


def base_state() -> dict:
    return {
        "schema_version": "1.0",
        "run_id": "run_auto_stage_demo",
        "project_name": "auto-stage-demo",
        "request_summary": "验证 runner 自动推进系统阶段。",
        "task_type": "feature",
        "task_type_status": "confirmed",
        "project_context": "new_project",
        "requires_existing_project_analysis": False,
        "mode": "standard",
        "current_stage": "reuse_decision",
        "status": "ready_for_next_stage",
        "selected_units": [
            "template.spec",
            "template.reuse-decision",
            "template.execution-todo",
        ],
        "confirmed_items": [],
        "unresolved_items": [],
        "reuse_candidates": [],
        "artifacts": [
            {
                "artifact_id": "requirement_confirmation_checklist",
                "title": "需求确认清单",
                "status": "approved",
                "path": "docs/demo/requirement-confirmation.md",
            },
            {
                "artifact_id": "spec",
                "title": "项目 spec",
                "status": "approved",
                "path": "docs/demo/spec.md",
            },
            {
                "artifact_id": "reuse_decision",
                "title": "复用判断",
                "status": "approved",
                "path": "docs/demo/reuse-decision.md",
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
        ],
        "human_gates": [],
        "next_allowed": [],
        "metrics": {},
        "history": [],
        "workspace": {
            "kind": "existing_project",
            "project_path": str(ROOT),
            "existing_project_path": str(ROOT),
            "allowed_read_paths": [str(ROOT)],
            "allowed_write_paths": [str(ROOT / "scripts")],
            "confirmation_status": "confirmed",
        },
    }


def mark_execution_prerequisites_done(state: dict) -> None:
    for artifact in state["artifacts"]:
        if artifact["artifact_id"] == "execution_todo":
            artifact["status"] = "approved"
            artifact["path"] = "docs/demo/execution-todo.md"
        if artifact["artifact_id"] == "execution_todo_json":
            artifact["status"] = "done"
            artifact["path"] = "docs/demo/execution-todo.json"


def append_execution_outputs(state: dict) -> None:
    state["artifacts"].extend(
        [
            {
                "artifact_id": "implementation_result",
                "title": "实现结果",
                "status": "done",
                "path": "docs/demo/implementation-result.md",
            },
            {
                "artifact_id": "quick_deploy_guide",
                "title": "快速部署文档",
                "status": "done",
                "path": "docs/demo/quick-deploy-guide.md",
            },
        ]
    )


class RunnerAutoStageTests(unittest.TestCase):
    def test_runner_auto_enters_intermediate_stage_before_next_manifest(self) -> None:
        state = base_state()

        outcome = runner.build_cycle(state, MANIFESTS_DIR, applied_events=[])

        self.assertEqual(outcome.run_state["current_stage"], "implementation_planning")
        self.assertEqual(outcome.result["route"]["decision_type"], "run_manifest")
        self.assertEqual(outcome.result["route"]["target"], "template.execution-todo")
        self.assertEqual(outcome.result["execution_packet"]["target"], "template.execution-todo")
        self.assertEqual([event["stage"] for event in outcome.auto_events], ["implementation_planning"])
        self.assertEqual(
            outcome.result["auto_applied_events"][0]["event_type"],
            "stage_entered",
        )

    def test_runner_does_not_auto_enter_execution_stage(self) -> None:
        state = base_state()
        state["current_stage"] = "implementation_planning"
        mark_execution_prerequisites_done(state)

        outcome = runner.build_cycle(state, MANIFESTS_DIR, applied_events=[])

        self.assertEqual(outcome.run_state["current_stage"], "implementation_planning")
        self.assertEqual(outcome.auto_events, [])
        self.assertEqual(outcome.result["route"]["decision_type"], "enter_stage")
        self.assertEqual(outcome.result["route"]["target"], "stage.execution")
        self.assertEqual(outcome.result["execution_packet"]["target"], "stage.execution")

    def test_runner_backfills_execution_todo_json_before_execution_stage(self) -> None:
        state = base_state()
        state["current_stage"] = "implementation_planning"
        for artifact in state["artifacts"]:
            if artifact["artifact_id"] == "execution_todo":
                artifact["status"] = "approved"
                artifact["path"] = "docs/demo/execution-todo.md"

        outcome = runner.build_cycle(state, MANIFESTS_DIR, applied_events=[])

        self.assertEqual(outcome.result["route"]["decision_type"], "run_manifest")
        self.assertEqual(outcome.result["route"]["target"], "template.execution-todo")
        self.assertEqual(
            [item["artifact_id"] for item in outcome.result["execution_packet"]["pending_outputs"]],
            ["execution_todo_json"],
        )
        self.assertFalse(outcome.result["execution_packet"]["stop_after_outputs"])

    def test_runner_builds_execution_work_packet_after_entering_execution(self) -> None:
        state = base_state()
        state["current_stage"] = "execution"
        state["status"] = "in_progress"
        mark_execution_prerequisites_done(state)

        outcome = runner.build_cycle(state, MANIFESTS_DIR, applied_events=[])
        packet = outcome.result["execution_packet"]

        self.assertEqual(outcome.result["route"]["decision_type"], "run_manifest")
        self.assertEqual(outcome.result["route"]["target"], "stage.execution")
        self.assertEqual(packet["decision_type"], "run_manifest")
        self.assertEqual(packet["target"], "stage.execution")
        pending_outputs = {item["artifact_id"]: item for item in packet["pending_outputs"]}
        self.assertEqual(list(pending_outputs), ["implementation_result", "quick_deploy_guide"])
        self.assertEqual(pending_outputs["implementation_result"]["path"], "docs/demo/implementation-result.md")
        self.assertEqual(pending_outputs["quick_deploy_guide"]["path"], "docs/demo/quick-deploy-guide.md")
        self.assertEqual(
            pending_outputs["implementation_result"]["state_event_on_draft"]["artifact_status"],
            "done",
        )
        self.assertEqual(
            pending_outputs["implementation_result"]["state_event_on_draft"]["path"],
            "docs/demo/implementation-result.md",
        )
        self.assertIn("docs/demo", packet["agent_runtime_contract"]["allowed_write_paths"])

    def test_runner_does_not_auto_enter_review_stage_after_execution_outputs(self) -> None:
        state = base_state()
        state["current_stage"] = "execution"
        state["status"] = "in_progress"
        mark_execution_prerequisites_done(state)
        append_execution_outputs(state)

        outcome = runner.build_cycle(state, MANIFESTS_DIR, applied_events=[])

        self.assertEqual(outcome.run_state["current_stage"], "execution")
        self.assertEqual(outcome.auto_events, [])
        self.assertEqual(outcome.result["route"]["decision_type"], "enter_stage")
        self.assertEqual(outcome.result["route"]["target"], "stage.review")
        self.assertEqual(outcome.result["execution_packet"]["target"], "stage.review")

    def test_runner_builds_review_work_packet_after_entering_review(self) -> None:
        state = base_state()
        state["current_stage"] = "review"
        state["status"] = "in_progress"
        mark_execution_prerequisites_done(state)
        append_execution_outputs(state)

        outcome = runner.build_cycle(state, MANIFESTS_DIR, applied_events=[])
        packet = outcome.result["execution_packet"]

        self.assertEqual(outcome.result["route"]["decision_type"], "run_manifest")
        self.assertEqual(outcome.result["route"]["target"], "stage.review")
        self.assertEqual(packet["decision_type"], "run_manifest")
        self.assertEqual(packet["target"], "stage.review")
        self.assertTrue(packet["stop_after_outputs"])
        self.assertFalse(packet["agent_runtime_contract"]["can_modify_project_code"])
        self.assertEqual(packet["agent_runtime_contract"]["allowed_write_paths"], ["docs/demo"])
        pending_outputs = {item["artifact_id"]: item for item in packet["pending_outputs"]}
        self.assertEqual(list(pending_outputs), ["review_report"])
        self.assertEqual(pending_outputs["review_report"]["path"], "docs/demo/review-report.md")
        self.assertTrue(pending_outputs["review_report"]["review_required"])
        self.assertEqual(
            pending_outputs["review_report"]["state_event_on_draft"]["artifact_status"],
            "draft",
        )
        required_context = {
            item["artifact_id"]
            for item in packet["context_inputs"]["required"]
            if item.get("kind") == "artifact"
        }
        self.assertIn("implementation_result", required_context)
        self.assertIn("quick_deploy_guide", required_context)
        self.assertIn("execution_todo_json", required_context)

    def test_runner_waits_for_review_report_confirmation(self) -> None:
        state = base_state()
        state["current_stage"] = "review"
        state["status"] = "in_progress"
        mark_execution_prerequisites_done(state)
        append_execution_outputs(state)
        state["artifacts"].append(
            {
                "artifact_id": "review_report",
                "title": "复查报告",
                "status": "draft",
                "path": "docs/demo/review-report.md",
            }
        )

        outcome = runner.build_cycle(state, MANIFESTS_DIR, applied_events=[])

        self.assertEqual(outcome.result["route"]["decision_type"], "wait_for_human")
        self.assertEqual(outcome.result["route"]["target"], ["review_report_approval"])
        self.assertEqual(outcome.result["execution_packet"]["decision_type"], "wait_for_human")

    def test_runner_enters_completed_after_review_report_confirmed(self) -> None:
        state = base_state()
        state["current_stage"] = "review"
        state["status"] = "ready_for_next_stage"
        mark_execution_prerequisites_done(state)
        append_execution_outputs(state)
        state["artifacts"].append(
            {
                "artifact_id": "review_report",
                "title": "复查报告",
                "status": "approved",
                "path": "docs/demo/review-report.md",
            }
        )

        outcome = runner.build_cycle(state, MANIFESTS_DIR, applied_events=[])

        self.assertEqual(outcome.run_state["current_stage"], "review")
        self.assertEqual(outcome.auto_events, [])
        self.assertEqual(outcome.result["route"]["decision_type"], "enter_stage")
        self.assertEqual(outcome.result["route"]["target"], "stage.completed")
        self.assertEqual(outcome.result["execution_packet"]["target"], "stage.completed")

    def test_persist_auto_events_records_event_and_updates_run_state(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            root = Path(tempdir)
            run_dir = root / "runs" / "run_auto_stage_demo"
            run_files.ensure_run_subdirs(run_dir)
            run_state_path = run_dir / "run-state.json"
            state = base_state()
            run_state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            outcome = runner.build_cycle(state, MANIFESTS_DIR, applied_events=[])

            runner.persist_auto_events(run_state_path, outcome)

            persisted_state = json.loads(run_state_path.read_text(encoding="utf-8"))
            events = sorted((run_dir / "events").glob("*-enter-implementation-planning.json"))

        self.assertEqual(persisted_state["current_stage"], "implementation_planning")
        self.assertEqual(len(events), 1)


if __name__ == "__main__":
    unittest.main()
