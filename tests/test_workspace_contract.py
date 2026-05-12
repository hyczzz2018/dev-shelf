from __future__ import annotations

import argparse
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

import dev_shelf.init_run as init_run
import dev_shelf.manifest_executor as executor
import dev_shelf.router as router
import dev_shelf.state_updater as updater
import dev_shelf.validate_run as validate_run
import dev_shelf.workspace as workspace_contract


MANIFESTS_DIR = ROOT / "schemas" / "manifests"


def base_state(project_path: Path) -> dict:
    return {
        "schema_version": "1.0",
        "run_id": "run_workspace_demo",
        "project_name": "workspace-demo",
        "request_summary": "验证 workspace contract。",
        "task_type": "feature",
        "task_type_status": "confirmed",
        "suggested_task_type": "feature",
        "task_type_description": "适合在现有项目中新增能力、扩展流程或补齐一段功能链路。",
        "project_context": "existing_project",
        "requires_existing_project_analysis": True,
        "mode": "standard",
        "current_stage": "confirmed_requirement",
        "status": "ready_for_next_stage",
        "selected_units": [
            "template.existing-project-analysis",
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
                "artifact_id": "existing_project_analysis",
                "title": "现有项目分析",
                "status": "missing",
            },
            {
                "artifact_id": "spec",
                "title": "项目 spec",
                "status": "missing",
            },
            {
                "artifact_id": "reuse_decision",
                "title": "复用判断",
                "status": "missing",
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
        "metrics": {
            "requirement_rounds": 1,
            "spec_revisions": 0,
            "todo_revisions": 0,
            "reuse_hit_count": 0,
        },
        "history": [
            {
                "from_stage": None,
                "to_stage": "confirmed_requirement",
                "action": "approve",
                "actor": "system",
                "reason": "demo",
                "at": "2026-04-22T00:00:00Z",
            }
        ],
        "workspace": {
            "kind": "existing_project",
            "project_path": str(project_path),
            "existing_project_path": str(project_path),
            "allowed_read_paths": [str(project_path)],
            "allowed_write_paths": [str(project_path / "src")],
            "confirmation_status": "unconfirmed",
        },
    }


class WorkspaceContractTests(unittest.TestCase):
    def test_existing_project_workspace_normalizes_to_project_path(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            project_path = Path(tempdir) / "legacy-app"
            workspace = workspace_contract.normalize_workspace(
                {
                    "kind": "existing_project",
                    "existing_project_path": str(project_path),
                }
            )

        assert workspace is not None
        self.assertEqual(workspace["project_path"], str(project_path.resolve(strict=False)))
        self.assertEqual(workspace["existing_project_path"], workspace["project_path"])
        self.assertEqual(workspace["allowed_read_paths"], [workspace["project_path"]])
        self.assertEqual(workspace["confirmation_status"], "unconfirmed")

    def test_new_project_workspace_requires_create_permission_for_missing_project_path(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            root_path = Path(tempdir)
            project_path = root_path / "new-app"
            state = base_state(project_path)
            state["project_context"] = "new_project"
            state["requires_existing_project_analysis"] = False
            state["workspace"] = {
                "kind": "new_project",
                "root_path": str(root_path),
                "project_path": str(project_path),
                "allowed_read_paths": [str(project_path)],
                "allowed_write_paths": [str(project_path)],
                "confirmation_status": "confirmed",
                "confirmed_by": "human",
                "confirmed_at": "2026-04-22T00:01:00Z",
            }
            findings: list[validate_run.Finding] = []

            validate_run.validate_workspace(state, findings)

            self.assertIn(
                "workspace.new_project.allow_create_project_dir",
                {finding.check_id for finding in findings if finding.severity == "error"},
            )

    def test_init_run_records_unconfirmed_workspace_gate(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            project_path = Path(tempdir) / "demo-app"
            args = argparse.Namespace(
                project_name="workspace-demo",
                project_slug="workspace_demo_custom",
                request_summary="验证 workspace 初始化。",
                requirement_draft="docs/demo/requirement-draft.md",
                requirement_confirmation="docs/demo/requirement-confirmation.md",
                requirement_confirmed=True,
                task_type="feature",
                suggested_task_type=None,
                task_type_status="confirmed",
                task_type_reason=None,
                task_type_description=None,
                project_context="existing_project",
                requires_existing_project_analysis=False,
                workspace={
                    "kind": "existing_project",
                    "existing_project_path": str(project_path),
                    "allowed_write_paths": [str(project_path / "src")],
                },
                mode="standard",
                run_id="run_workspace_demo",
            )

            state = init_run.build_run_state(args)

        self.assertEqual(state["workspace"]["project_path"], str(project_path.resolve(strict=False)))
        self.assertEqual(state["project_slug"], "workspace_demo_custom")
        self.assertEqual(state["workspace"]["confirmation_status"], "unconfirmed")
        self.assertEqual(state["status"], "awaiting_human")
        self.assertNotIn("implementation_plan", {artifact["artifact_id"] for artifact in state["artifacts"]})
        self.assertIn(
            workspace_contract.WORKSPACE_GATE_ID,
            {gate["gate_id"] for gate in state["human_gates"]},
        )

    def test_new_project_init_still_tracks_implementation_plan(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            project_path = Path(tempdir) / "demo-app"
            args = argparse.Namespace(
                project_name="workspace-demo",
                request_summary="验证新项目初始化。",
                requirement_draft="docs/demo/requirement-draft.md",
                requirement_confirmation="docs/demo/requirement-confirmation.md",
                requirement_confirmed=True,
                task_type="feature",
                suggested_task_type=None,
                task_type_status="confirmed",
                task_type_reason=None,
                task_type_description=None,
                project_context="new_project",
                requires_existing_project_analysis=False,
                workspace={
                    "kind": "new_project",
                    "root_path": tempdir,
                    "project_path": str(project_path),
                    "allow_create_project_dir": True,
                },
                mode="standard",
                run_id="run_workspace_demo",
            )

            state = init_run.build_run_state(args)

        self.assertIn("implementation_plan", {artifact["artifact_id"] for artifact in state["artifacts"]})

    def test_artifact_status_events_track_revision_history_and_feedback(self) -> None:
        state = base_state(ROOT)
        state["artifacts"] = [
            {
                "artifact_id": "spec",
                "title": "项目 spec",
                "status": "missing",
            }
        ]

        state = updater.apply_event(
            state,
            {
                "schema_version": "1.0",
                "event_type": "artifact_status_changed",
                "actor": "ai",
                "at": "2026-04-29T00:00:00Z",
                "artifact_id": "spec",
                "artifact_status": "draft",
                "path": "docs/demo/spec.md",
                "produced_by": "template.spec",
            },
        )
        state = updater.apply_event(
            state,
            {
                "schema_version": "1.0",
                "event_type": "artifact_status_changed",
                "actor": "human",
                "at": "2026-04-29T00:01:00Z",
                "artifact_id": "spec",
                "artifact_status": "rejected",
                "path": "docs/demo/spec.md",
                "feedback_path": "runs/run_demo/artifacts/workbench-feedback/spec-feedback.md",
                "note": "需要修改。",
            },
        )
        state = updater.apply_event(
            state,
            {
                "schema_version": "1.0",
                "event_type": "artifact_status_changed",
                "actor": "ai",
                "at": "2026-04-29T00:02:00Z",
                "artifact_id": "spec",
                "artifact_status": "draft",
                "path": "docs/demo/spec-v2.md",
                "produced_by": "template.spec",
            },
        )

        artifact = state["artifacts"][0]
        self.assertEqual(artifact["current_revision_id"], "rev_0002")
        self.assertEqual(artifact["revision_feedback_paths"], ["runs/run_demo/artifacts/workbench-feedback/spec-feedback.md"])
        self.assertEqual([item["revision_id"] for item in artifact["revisions"]], ["rev_0001", "rev_0002"])
        self.assertEqual(artifact["revisions"][0]["status"], "rejected")
        self.assertEqual(artifact["revisions"][0]["feedback_paths"], ["runs/run_demo/artifacts/workbench-feedback/spec-feedback.md"])
        self.assertEqual(artifact["revisions"][1]["path"], "docs/demo/spec-v2.md")
        self.assertEqual(artifact["feedback_records"][0]["feedback_id"], "fb_0001")
        self.assertEqual(artifact["feedback_records"][0]["target_revision_id"], "rev_0001")
        self.assertEqual(artifact["feedback_records"][0]["status"], "applied")
        self.assertEqual(artifact["feedback_records"][0]["used_by_revision_id"], "rev_0002")
        self.assertEqual(
            artifact["revisions"][1]["generated_from_feedback_paths"],
            ["runs/run_demo/artifacts/workbench-feedback/spec-feedback.md"],
        )
        self.assertEqual(artifact["revisions"][1]["generated_from_feedback_ids"], ["fb_0001"])

    def test_review_report_draft_creates_completion_confirmation_gate(self) -> None:
        state = base_state(ROOT)
        state["requires_existing_project_analysis"] = False
        state["current_stage"] = "review"
        state["status"] = "in_progress"
        state["human_gates"] = []

        updated = updater.apply_event(
            state,
            {
                "schema_version": "1.0",
                "event_type": "artifact_status_changed",
                "actor": "ai",
                "artifact_id": "review_report",
                "artifact_status": "draft",
                "title": "复查报告",
                "path": "docs/demo/review-report.md",
                "produced_by": "stage.review",
            },
        )

        gate = next(gate for gate in updated["human_gates"] if gate["gate_id"] == "review_report_approval")
        self.assertEqual(updated["status"], "awaiting_human")
        self.assertEqual(gate["status"], "pending")
        self.assertEqual(gate["required_for_stage"], "completed")
        self.assertEqual(gate["label"], "复查报告人工确认")

    def test_router_blocks_existing_project_analysis_until_workspace_confirmed(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            state = base_state(Path(tempdir) / "demo-app")
            state.pop("workspace")

            result = router.route_run_state(state, router.load_manifests(MANIFESTS_DIR))

        self.assertEqual(result["decision_type"], "wait_for_human")
        self.assertEqual(result["target"], [workspace_contract.WORKSPACE_GATE_ID])
        self.assertIn("workspace", result["reason"])

    def test_router_allows_existing_project_analysis_after_workspace_confirmed(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            project_path = Path(tempdir) / "demo-app"
            project_path.mkdir()
            (project_path / "src").mkdir()
            state = base_state(project_path)
            state["workspace"]["confirmation_status"] = "confirmed"
            state["workspace"]["confirmed_by"] = "human"
            state["workspace"]["confirmed_at"] = "2026-04-22T00:01:00Z"
            state["human_gates"] = [
                workspace_contract.workspace_gate(status="approved", note="workspace 已确认。")
            ]

            result = router.route_run_state(state, router.load_manifests(MANIFESTS_DIR))

        self.assertEqual(result["decision_type"], "run_manifest")
        self.assertEqual(result["target"], "template.existing-project-analysis")

    def test_router_retries_rejected_existing_project_analysis_before_playbook(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            project_path = Path(tempdir) / "demo-app"
            project_path.mkdir()
            (project_path / "src").mkdir()
            state = base_state(project_path)
            state["workspace"]["confirmation_status"] = "confirmed"
            state["workspace"]["confirmed_by"] = "human"
            state["workspace"]["confirmed_at"] = "2026-04-22T00:01:00Z"
            state["human_gates"] = [
                workspace_contract.workspace_gate(status="approved", note="workspace 已确认。"),
                {
                    "gate_id": "existing_project_analysis_approval",
                    "label": "现有项目分析人工确认",
                    "required_for_stage": "spec_drafting",
                    "status": "rejected",
                    "owner": "developer",
                },
            ]
            for artifact in state["artifacts"]:
                if artifact["artifact_id"] == "existing_project_analysis":
                    artifact["status"] = "rejected"
                    artifact["path"] = "docs/demo/existing-project-analysis.md"

            result = router.route_run_state(state, router.load_manifests(MANIFESTS_DIR))

        self.assertEqual(result["decision_type"], "run_manifest")
        self.assertEqual(result["target"], "template.existing-project-analysis")

    def test_router_waits_for_execution_todo_even_when_workspace_confirmed(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            project_path = Path(tempdir) / "demo-app"
            project_path.mkdir()
            (project_path / "src").mkdir()
            state = base_state(project_path)
            state["requires_existing_project_analysis"] = False
            state["current_stage"] = "implementation_planning"
            state["status"] = "ready_for_next_stage"
            state["workspace"]["confirmation_status"] = "confirmed"
            state["workspace"]["confirmed_by"] = "human"
            state["workspace"]["confirmed_at"] = "2026-04-22T00:01:00Z"
            state["human_gates"] = [
                workspace_contract.workspace_gate(status="approved", note="workspace 已确认。")
            ]
            for artifact in state["artifacts"]:
                if artifact["artifact_id"] in {"spec", "reuse_decision"}:
                    artifact["status"] = "approved"
                if artifact["artifact_id"] == "execution_todo":
                    artifact["status"] = "draft"

            result = router.route_run_state(state, router.load_manifests(MANIFESTS_DIR))

        self.assertEqual(result["decision_type"], "wait_for_human")
        self.assertEqual(result["target"], ["execution_todo_approval"])

    def test_workspace_event_confirms_gate_and_rejects_ai_confirmation(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            project_path = Path(tempdir) / "demo-app"
            project_path.mkdir()
            (project_path / "src").mkdir()
            state = base_state(project_path)
            state["human_gates"] = [workspace_contract.workspace_gate()]
            event = {
                "schema_version": "1.0",
                "event_type": "workspace_status_changed",
                "actor": "human",
                "workspace_status": "confirmed",
                "workspace": state["workspace"],
                "at": "2026-04-22T00:01:00Z",
            }

            updated = updater.apply_event(state, event)

            self.assertEqual(updated["workspace"]["confirmation_status"], "confirmed")
            self.assertEqual(updated["workspace"]["confirmed_by"], "human")
            gate = next(gate for gate in updated["human_gates"] if gate["gate_id"] == workspace_contract.WORKSPACE_GATE_ID)
            self.assertEqual(gate["status"], "approved")

            ai_event = dict(event)
            ai_event["actor"] = "ai"
            with self.assertRaises(updater.StateUpdateError):
                updater.apply_event(state, ai_event)

    def test_workspace_event_uses_project_context_when_kind_is_omitted(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            project_path = Path(tempdir) / "demo-app"
            project_path.mkdir()
            state = base_state(project_path)
            event = {
                "schema_version": "1.0",
                "event_type": "workspace_status_changed",
                "actor": "human",
                "workspace_status": "confirmed",
                "workspace": {
                    "existing_project_path": str(project_path),
                    "allowed_write_paths": [str(project_path / "src")],
                },
                "at": "2026-04-22T00:01:00Z",
            }

            updated = updater.apply_event(state, event)

        self.assertEqual(updated["workspace"]["kind"], "existing_project")
        self.assertEqual(updated["workspace"]["project_path"], str(project_path.resolve(strict=False)))

    def test_confirmed_workspace_requires_project_path(self) -> None:
        state = base_state(Path("/tmp/demo-app"))
        state["workspace"] = {}
        event = {
            "schema_version": "1.0",
            "event_type": "workspace_status_changed",
            "actor": "human",
            "workspace_status": "confirmed",
        }

        with self.assertRaises(updater.StateUpdateError):
            updater.apply_event(state, event)

    def test_agent_runtime_contract_requires_workspace_and_execution_todo(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            project_path = Path(tempdir) / "demo-app"
            project_path.mkdir()
            (project_path / "src").mkdir()
            state = base_state(project_path)
            state["workspace"]["confirmation_status"] = "confirmed"
            state["workspace"]["confirmed_by"] = "human"
            state["workspace"]["confirmed_at"] = "2026-04-22T00:02:00Z"
            packet = executor.workspace_packet_fields(state)

            self.assertEqual(packet["agent_runtime_contract"]["cwd"], str(project_path))
            self.assertFalse(packet["agent_runtime_contract"]["can_modify_project_code"])

            for artifact in state["artifacts"]:
                if artifact["artifact_id"] == "execution_todo":
                    artifact["status"] = "approved"
            packet = executor.workspace_packet_fields(state)

            self.assertTrue(packet["agent_runtime_contract"]["can_modify_project_code"])

    def test_validate_flags_execution_without_confirmed_workspace(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            state = base_state(Path(tempdir) / "demo-app")
            state["current_stage"] = "execution"
            for artifact in state["artifacts"]:
                if artifact["artifact_id"] == "execution_todo":
                    artifact["status"] = "approved"
            findings: list[validate_run.Finding] = []

            validate_run.validate_workspace(state, findings)

        self.assertIn(
            "workspace.execution_confirmed",
            {finding.check_id for finding in findings if finding.severity == "error"},
        )


if __name__ == "__main__":
    unittest.main()
