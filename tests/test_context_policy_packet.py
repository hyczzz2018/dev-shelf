from __future__ import annotations

import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import dev_shelf_manifest_executor as executor  # noqa: E402


MANIFESTS_DIR = ROOT / "schemas" / "manifests"


def manifest_index() -> dict:
    return executor.load_manifest_index(MANIFESTS_DIR)


def base_state() -> dict:
    return {
        "schema_version": "1.0",
        "run_id": "run_context_demo",
        "project_name": "context-demo",
        "request_summary": "验证 context policy packet。",
        "task_type": "feature",
        "task_type_status": "confirmed",
        "project_context": "new_project",
        "requires_existing_project_analysis": False,
        "mode": "standard",
        "current_stage": "spec_drafting",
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
                "artifact_id": "discussion_notes",
                "title": "讨论结论",
                "status": "draft",
                "path": "docs/demo/discussion-notes.md",
            },
            {
                "artifact_id": "existing_project_analysis",
                "title": "现有项目分析",
                "status": "approved",
                "path": "docs/demo/existing-project-analysis.md",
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
        "metrics": {},
        "history": [],
    }


def context_artifact_ids(packet: dict, bucket: str) -> set[str]:
    return {
        item["artifact_id"]
        for item in packet["context_inputs"][bucket]
        if item.get("kind") == "artifact" and item.get("artifact_id")
    }


def context_kinds(packet: dict, bucket: str) -> set[str]:
    return {item.get("kind") for item in packet["context_inputs"][bucket]}


class ContextPolicyPacketTests(unittest.TestCase):
    def test_rejected_output_revision_feedback_is_required_context(self) -> None:
        manifests = manifest_index()
        state = base_state()
        state["current_stage"] = "requirements_drafting"
        state["selected_units"] = ["template.requirement-confirmation-checklist"]
        state["artifacts"] = [
            {
                "artifact_id": "requirement_draft",
                "title": "需求拟定结果",
                "status": "draft",
                "path": "docs/demo/requirement-draft.md",
            },
            {
                "artifact_id": "requirement_confirmation_checklist",
                "title": "需求确认清单",
                "status": "rejected",
                "path": "docs/demo/requirement-confirmation.md",
                "revision_feedback_paths": [
                    "runs/run_context_demo/artifacts/workbench-feedback/20260428000100-requirement_confirmation_checklist.md"
                ],
            },
        ]

        packet = executor.build_manifest_packet(
            state,
            manifests["template.requirement-confirmation-checklist"],
            {"decision_type": "run_manifest", "target": "template.requirement-confirmation-checklist"},
        )

        feedback_items = [
            item for item in packet["context_inputs"]["required"] if item.get("kind") == "feedback"
        ]
        self.assertEqual(len(feedback_items), 1)
        self.assertEqual(feedback_items[0]["target_artifact_id"], "requirement_confirmation_checklist")
        self.assertIn("20260428000100-requirement_confirmation_checklist.md", feedback_items[0]["path"])

    def test_structured_feedback_record_is_required_context(self) -> None:
        manifests = manifest_index()
        state = base_state()
        state["current_stage"] = "requirements_drafting"
        state["selected_units"] = ["template.requirement-confirmation-checklist"]
        state["artifacts"] = [
            {
                "artifact_id": "requirement_draft",
                "title": "需求拟定结果",
                "status": "draft",
                "path": "docs/demo/requirement-draft.md",
            },
            {
                "artifact_id": "requirement_confirmation_checklist",
                "title": "需求确认清单",
                "status": "rejected",
                "path": "docs/demo/requirement-confirmation.md",
                "feedback_records": [
                    {
                        "feedback_id": "fb_0001",
                        "target_revision_id": "rev_0001",
                        "path": "runs/run_context_demo/artifacts/workbench-feedback/20260428000100-requirement_confirmation_checklist.md",
                        "status": "pending",
                        "created_at": "2026-04-28T00:01:00Z",
                        "created_by": "human",
                    }
                ],
            },
        ]

        packet = executor.build_manifest_packet(
            state,
            manifests["template.requirement-confirmation-checklist"],
            {"decision_type": "run_manifest", "target": "template.requirement-confirmation-checklist"},
        )

        feedback_items = [
            item for item in packet["context_inputs"]["required"] if item.get("kind") == "feedback"
        ]
        self.assertEqual(len(feedback_items), 1)
        self.assertEqual(feedback_items[0]["feedback_id"], "fb_0001")
        self.assertEqual(feedback_items[0]["target_revision_id"], "rev_0001")
        self.assertEqual(feedback_items[0]["created_at"], "2026-04-28T00:01:00Z")

    def test_manifest_packet_has_context_policy_and_derived_inputs(self) -> None:
        manifests = manifest_index()
        state = base_state()

        packet = executor.build_manifest_packet(
            state,
            manifests["template.spec"],
            {"decision_type": "run_manifest", "target": "template.spec"},
        )

        self.assertEqual(packet["context_policy"], executor.CONTEXT_POLICY)
        self.assertEqual(packet["context_policy"]["default_load_mode"], "required_only")
        self.assertTrue(packet["context_policy"]["allow_optional_on_demand"])
        self.assertEqual(packet["context_policy"]["events_default"], "audit_only")
        self.assertEqual(packet["context_policy"]["old_packets_default"], "forbidden_by_default")
        self.assertTrue(packet["context_policy"]["forbid_full_history_load"])

        self.assertIn("requirement_confirmation_checklist", context_artifact_ids(packet, "required"))
        self.assertIn("discussion_notes", context_artifact_ids(packet, "optional"))
        self.assertIn("existing_project_analysis", context_artifact_ids(packet, "optional"))
        self.assertIn("reference", context_kinds(packet, "required"))
        self.assertIn("event_log", context_kinds(packet, "audit_only"))
        self.assertIn("old_packets", context_kinds(packet, "forbidden_by_default"))
        self.assertIn("unlisted_context", context_kinds(packet, "forbidden_by_default"))

        instructions = "\n".join(packet["execution_instructions"])
        self.assertIn("默认只读取 `context_inputs.required`", instructions)
        self.assertIn("读取 `context_inputs.optional` 前", instructions)
        spec_output = next(item for item in packet["outputs_to_produce"] if item["artifact_id"] == "spec")
        self.assertEqual(spec_output["path"], "docs/demo/spec.md")
        self.assertEqual(spec_output["state_event_on_draft"]["path"], "docs/demo/spec.md")
        self.assertIn("docs/demo", packet["agent_runtime_contract"]["allowed_write_paths"])
        self.assertIn("audit/debug/rollback/复盘", instructions)
        self.assertIn("默认不读取旧 execution packets", instructions)
        self.assertIn("不要默认加载所有 docs/ 或 runs/", instructions)

        markdown = executor.markdown_packet(packet)
        self.assertIn("# Agent Execution Packet: template.spec", markdown)
        self.assertIn("## Workspace Contract", markdown)
        self.assertIn("## Context Rules", markdown)
        self.assertIn("## Required Context", markdown)
        self.assertIn("## Optional Context", markdown)
        self.assertIn("## Output Contract", markdown)
        self.assertIn("## Human Gate", markdown)
        self.assertIn("## Hard Instructions", markdown)
        self.assertIn("Default: read `Required Context` only.", markdown)
        self.assertIn("Do not read old packets or unlisted docs/runs by default.", markdown)
        self.assertIn("can_modify_project_code", markdown)
        self.assertIn("requirement_confirmation_checklist", markdown)
        self.assertIn("discussion_notes", markdown)
        self.assertIn("spec", markdown)
        self.assertNotIn("available:", markdown)
        self.assertNotIn("(artifact)", markdown)
        self.assertNotIn("## Context Policy", markdown)
        self.assertNotIn("## References To Load", markdown)
        self.assertNotIn("## Audit Only", markdown)
        self.assertNotIn("## Forbidden By Default", markdown)
        self.assertNotIn("state_event_on_approved", markdown)
        self.assertIn("只产出 `Output Contract` 中列出的未完成项。", markdown)
        self.assertIn("完成产物后，用对应的 `state_event_on_draft`", markdown)

    def test_execution_todo_manifest_outputs_json_companion(self) -> None:
        manifests = manifest_index()
        state = base_state()
        state["current_stage"] = "implementation_planning"
        for artifact in state["artifacts"]:
            if artifact["artifact_id"] == "spec":
                artifact["status"] = "approved"
                artifact["path"] = "docs/demo/spec.md"
            if artifact["artifact_id"] == "reuse_decision":
                artifact["status"] = "approved"
                artifact["path"] = "docs/demo/reuse-decision.md"

        packet = executor.build_manifest_packet(
            state,
            manifests["template.execution-todo"],
            {"decision_type": "run_manifest", "target": "template.execution-todo"},
        )

        outputs = {item["artifact_id"]: item for item in packet["outputs_to_produce"]}
        self.assertIn("execution_todo", outputs)
        self.assertIn("execution_todo_json", outputs)
        self.assertFalse(outputs["execution_todo_json"]["review_required"])
        self.assertEqual(outputs["execution_todo_json"]["companion_of"], "execution_todo")
        self.assertEqual(
            outputs["execution_todo_json"]["state_event_on_draft"]["artifact_status"],
            "done",
        )
        self.assertNotIn("state_event_on_approved", outputs["execution_todo_json"])
        self.assertTrue(packet["stop_after_outputs"])

        markdown = executor.markdown_packet(packet)
        self.assertIn("execution_todo_json", markdown)
        self.assertIn("review_required: `False`", markdown)

    def test_execution_todo_json_only_backfill_does_not_stop_for_human_gate(self) -> None:
        manifests = manifest_index()
        state = base_state()
        state["current_stage"] = "implementation_planning"
        for artifact in state["artifacts"]:
            if artifact["artifact_id"] == "spec":
                artifact["status"] = "approved"
                artifact["path"] = "docs/demo/spec.md"
            if artifact["artifact_id"] == "reuse_decision":
                artifact["status"] = "approved"
                artifact["path"] = "docs/demo/reuse-decision.md"
            if artifact["artifact_id"] == "execution_todo":
                artifact["status"] = "approved"
                artifact["path"] = "docs/demo/execution-todo.md"

        packet = executor.build_manifest_packet(
            state,
            manifests["template.execution-todo"],
            {"decision_type": "run_manifest", "target": "template.execution-todo"},
        )

        self.assertEqual(
            [item["artifact_id"] for item in packet["pending_outputs"]],
            ["execution_todo_json"],
        )
        self.assertFalse(packet["stop_after_outputs"])

    def test_execution_stage_context_uses_execution_todo_as_main_contract(self) -> None:
        state = base_state()
        state["current_stage"] = "implementation_planning"
        for artifact in state["artifacts"]:
            if artifact["artifact_id"] == "spec":
                artifact["status"] = "approved"
                artifact["path"] = "docs/demo/spec.md"
            if artifact["artifact_id"] == "reuse_decision":
                artifact["status"] = "approved"
                artifact["path"] = "docs/demo/reuse-decision.md"
            if artifact["artifact_id"] == "execution_todo":
                artifact["status"] = "approved"
                artifact["path"] = "docs/demo/execution-todo.md"
            if artifact["artifact_id"] == "execution_todo_json":
                artifact["status"] = "done"
                artifact["path"] = "docs/demo/execution-todo.json"

        packet = executor.build_stage_packet(
            state,
            "stage.execution",
            {"decision_type": "enter_stage", "target": "stage.execution"},
        )

        self.assertIn("execution_todo_json", context_artifact_ids(packet, "required"))
        self.assertIn("execution_todo", context_artifact_ids(packet, "optional"))
        self.assertIn("requirement_confirmation_checklist", context_artifact_ids(packet, "optional"))
        self.assertIn("existing_project_analysis", context_artifact_ids(packet, "optional"))
        self.assertIn("spec", context_artifact_ids(packet, "optional"))
        self.assertIn("reuse_decision", context_artifact_ids(packet, "optional"))
        instructions = "\n".join(packet["execution_instructions"])
        self.assertIn("优先读取 JSON companion", instructions)
        self.assertIn("默认不全文读取 requirement_confirmation", instructions)
        self.assertIn("optional/on-demand", instructions)

        markdown = executor.markdown_packet(packet)
        self.assertIn("## Required Context", markdown)
        self.assertIn("execution_todo_json", markdown)
        self.assertIn("## Optional Context", markdown)
        self.assertIn("execution_todo", markdown)
        self.assertIn("spec", markdown)
        self.assertIn("reuse_decision", markdown)
        self.assertIn("优先读取 JSON companion", markdown)
        self.assertIn("requirements/spec/reuse 等材料默认只在核对边界或排查冲突时按需读取", markdown)

    def test_execution_stage_context_falls_back_to_markdown_when_json_companion_missing(self) -> None:
        state = base_state()
        state["current_stage"] = "implementation_planning"
        for artifact in state["artifacts"]:
            if artifact["artifact_id"] == "spec":
                artifact["status"] = "approved"
                artifact["path"] = "docs/demo/spec.md"
            if artifact["artifact_id"] == "reuse_decision":
                artifact["status"] = "approved"
                artifact["path"] = "docs/demo/reuse-decision.md"
            if artifact["artifact_id"] == "execution_todo":
                artifact["status"] = "approved"
                artifact["path"] = "docs/demo/execution-todo.md"

        packet = executor.build_stage_packet(
            state,
            "stage.execution",
            {"decision_type": "enter_stage", "target": "stage.execution"},
        )

        self.assertIn("execution_todo", context_artifact_ids(packet, "required"))
        self.assertIn("execution_todo_json", context_artifact_ids(packet, "optional"))

    def test_review_stage_packet_uses_execution_evidence_as_required_context(self) -> None:
        state = base_state()
        state["current_stage"] = "review"
        state["status"] = "in_progress"
        state["workspace"] = {
            "kind": "existing_project",
            "project_path": str(ROOT),
            "existing_project_path": str(ROOT),
            "allowed_read_paths": [str(ROOT)],
            "allowed_write_paths": [str(ROOT / "scripts")],
            "confirmation_status": "confirmed",
        }
        for artifact in state["artifacts"]:
            if artifact["artifact_id"] == "spec":
                artifact["status"] = "approved"
                artifact["path"] = "docs/demo/spec.md"
            if artifact["artifact_id"] == "reuse_decision":
                artifact["status"] = "approved"
                artifact["path"] = "docs/demo/reuse-decision.md"
            if artifact["artifact_id"] == "execution_todo":
                artifact["status"] = "approved"
                artifact["path"] = "docs/demo/execution-todo.md"
            if artifact["artifact_id"] == "execution_todo_json":
                artifact["status"] = "done"
                artifact["path"] = "docs/demo/execution-todo.json"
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

        packet = executor.build_review_work_packet(
            state,
            {"decision_type": "run_manifest", "target": "stage.review"},
        )

        self.assertIn("implementation_result", context_artifact_ids(packet, "required"))
        self.assertIn("quick_deploy_guide", context_artifact_ids(packet, "required"))
        self.assertIn("execution_todo_json", context_artifact_ids(packet, "required"))
        self.assertIn("spec", context_artifact_ids(packet, "optional"))
        self.assertIn("reuse_decision", context_artifact_ids(packet, "optional"))
        self.assertFalse(packet["agent_runtime_contract"]["can_modify_project_code"])
        self.assertEqual(packet["agent_runtime_contract"]["allowed_write_paths"], ["docs/demo"])
        output = packet["pending_outputs"][0]
        self.assertEqual(output["artifact_id"], "review_report")
        self.assertEqual(output["path"], "docs/demo/review-report.md")
        self.assertTrue(packet["stop_after_outputs"])

        instructions = "\n".join(packet["execution_instructions"])
        self.assertIn("review 阶段必须读取 implementation_result", instructions)
        self.assertIn("只产出 review_report", instructions)
        markdown = executor.markdown_packet(packet)
        self.assertIn("review_report", markdown)
        self.assertIn("review 阶段只生成复查报告", markdown)

    def test_markdown_output_contract_hides_completed_outputs(self) -> None:
        packet = {
            "target": "template.demo",
            "decision_type": "run_manifest",
            "ready": True,
            "current_stage": "spec_drafting",
            "run_status": "in_progress",
            "agent_runtime_contract": {
                "cwd": None,
                "workspace_confirmed": False,
                "execution_todo_confirmed": False,
                "can_read_project": False,
                "can_modify_project_code": False,
                "allowed_read_paths": [],
                "allowed_write_paths": [],
            },
            "workspace": {
                "project_path": None,
                "allowed_read_paths": [],
                "allowed_write_paths": [],
            },
            "context_inputs": {
                "required": [],
                "optional": [],
                "audit_only": [],
                "forbidden_by_default": [],
            },
            "outputs_to_produce": [
                {
                    "artifact_id": "spec",
                    "format": "markdown",
                    "description": "已完成的 spec。",
                    "current_status": "approved",
                },
                {
                    "artifact_id": "execution_todo",
                    "format": "markdown",
                    "description": "仍需生成的执行待办。",
                    "current_status": "missing",
                },
            ],
            "pending_outputs": [
                {
                    "artifact_id": "execution_todo",
                    "format": "markdown",
                    "description": "仍需生成的执行待办。",
                    "current_status": "missing",
                }
            ],
            "execution_instructions": [],
        }

        markdown = executor.markdown_packet(packet)

        self.assertIn("## Output Contract", markdown)
        self.assertIn("execution_todo", markdown)
        self.assertNotIn("已完成的 spec", markdown)
        self.assertNotIn("`spec` (markdown)", markdown)


if __name__ == "__main__":
    unittest.main()
