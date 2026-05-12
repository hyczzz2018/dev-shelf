from __future__ import annotations

from typing import Any

import pytest

from dev_shelf.explain_state import (
    build_summary,
    label,
    markdown_summary,
    next_action_text,
    pending_gates_from_router_or_state,
)


SAMPLE_LABELS: dict[str, Any] = {
    "stages": {
        "execution": "代码实现",
        "review": "复查",
        "completed": "完成",
    },
    "statuses": {
        "in_progress": "进行中",
        "awaiting_human": "等待人工",
    },
    "task_types": {
        "feature": "功能开发",
    },
    "project_contexts": {
        "new_project": "新项目",
    },
    "decision_types": {
        "run_manifest": "执行流程单元",
        "enter_stage": "进入阶段",
        "wait_for_human": "等待人工",
        "blocked": "阻塞",
    },
    "artifacts": {
        "spec": "项目 spec",
    },
}


# ---------------------------------------------------------------------------
# label
# ---------------------------------------------------------------------------


class TestLabel:
    def test_found(self):
        assert label(SAMPLE_LABELS, "stages", "execution") == "代码实现"

    def test_not_found(self):
        assert label(SAMPLE_LABELS, "stages", "nonexistent") == "nonexistent"

    def test_none_value(self):
        assert label(SAMPLE_LABELS, "stages", None) == "-"
        assert label(SAMPLE_LABELS, "stages", None, fallback="N/A") == "N/A"


# ---------------------------------------------------------------------------
# build_summary
# ---------------------------------------------------------------------------


class TestBuildSummary:
    def test_structure(self, base_run_state):
        summary = build_summary(base_run_state, None, SAMPLE_LABELS)

        assert isinstance(summary, dict)
        assert summary["run_id"] == base_run_state["run_id"]
        assert "artifacts" in summary
        assert "next_action" in summary

    def test_with_router_result(self, base_run_state):
        router_result = {
            "decision_type": "run_manifest",
            "target": "template.spec",
            "reason": "Ready to draft spec.",
        }
        summary = build_summary(base_run_state, router_result, SAMPLE_LABELS)

        assert summary["decision_type"] == "run_manifest"
        assert summary["target"] == "template.spec"
        assert summary["reason"] == "Ready to draft spec."
        assert summary["next_action"] is not None

    def test_no_router_result(self, base_run_state):
        summary = build_summary(base_run_state, None, SAMPLE_LABELS)

        assert summary["title"] is not None
        assert summary["next_action"] is not None


# ---------------------------------------------------------------------------
# build_summary - sections
# ---------------------------------------------------------------------------


class TestBuildSummarySections:
    def test_covers_all_sections(self, base_run_state):
        router_result = {"decision_type": "run_manifest", "target": "template.spec"}
        summary = build_summary(base_run_state, router_result, SAMPLE_LABELS)

        assert summary["run_id"] == "run_test"
        assert summary["project_name"] == "test-project"
        assert summary["current_stage_label"] is not None
        assert summary["status_label"] is not None
        assert summary["task_type_label"] is not None
        assert "decision_label" in summary

    def test_artifacts_list(self, base_run_state):
        summary = build_summary(base_run_state, None, SAMPLE_LABELS)

        assert "artifacts" in summary
        assert isinstance(summary["artifacts"], list)
        assert len(summary["artifacts"]) > 0
        for artifact in summary["artifacts"]:
            assert "artifact_id" in artifact
            assert "label" in artifact
            assert "status" in artifact


# ---------------------------------------------------------------------------
# markdown_summary
# ---------------------------------------------------------------------------


class TestMarkdownSummary:
    def test_format(self, base_run_state):
        summary = build_summary(base_run_state, None, SAMPLE_LABELS)
        md = markdown_summary(summary)

        assert md.startswith("#")
        assert "当前阶段" in md
        assert "当前状态" in md
        assert "任务类型" in md
        assert "## 下一步" in md

    def test_with_router_result(self, base_run_state):
        router_result = {"decision_type": "run_manifest", "target": "template.spec"}
        summary = build_summary(base_run_state, router_result, SAMPLE_LABELS)
        md = markdown_summary(summary)

        assert "下一步判断" in md

    def test_pending_confirmations(self, base_run_state):
        router_result = {
            "decision_type": "wait_for_human",
            "pending_human_gates": [{"gate_id": "spec_approval", "label": "spec 人工确认"}],
        }
        summary = build_summary(base_run_state, router_result, SAMPLE_LABELS)
        md = markdown_summary(summary)

        assert "## 等待确认" in md

    def test_blocked_actions(self, base_run_state):
        run_state = {**base_run_state, "human_gates": []}
        router_result = {
            "decision_type": "wait_for_human",
            "pending_human_gates": [
                {"gate_id": "spec_approval", "label": "spec 人工确认", "required_for_stage": "execution"},
            ],
        }
        summary = build_summary(run_state, router_result, SAMPLE_LABELS)
        md = markdown_summary(summary)

        assert "## 暂时禁止" in md or "## 等待确认" in md


# ---------------------------------------------------------------------------
# next_action_text
# ---------------------------------------------------------------------------


class TestNextActionText:
    def test_wait_for_human(self):
        labels: dict[str, Any] = {
            "gate_labels": {"spec_approval": "spec 人工确认"},
            "blocked_actions": {},
        }
        text = next_action_text(
            labels,
            {},
            None,
            [{"gate_id": "spec_approval", "label": "spec 人工确认"}],
        )

        assert "等待" in text or "人工确认" in text

    def test_run_manifest(self):
        labels: dict[str, Any] = {"gate_labels": {}, "blocked_actions": {}}
        text = next_action_text(
            labels,
            {},
            {"decision_type": "run_manifest", "target": "template.spec"},
            [],
        )

        assert "template.spec" in text

    def test_enter_stage(self):
        labels: dict[str, Any] = {
            "gate_labels": {},
            "blocked_actions": {},
            "stages": {"execution": "代码实现"},
        }
        text = next_action_text(
            labels,
            {},
            {"decision_type": "enter_stage", "target": "stage.execution"},
            [],
        )

        assert "代码实现" in text

    def test_blocked(self):
        labels: dict[str, Any] = {"gate_labels": {}, "blocked_actions": {}}
        text = next_action_text(
            labels,
            {},
            {"decision_type": "blocked"},
            [],
        )

        assert "阻塞" in text

    def test_no_route(self):
        labels: dict[str, Any] = {"gate_labels": {}, "blocked_actions": {}}
        text = next_action_text(
            labels,
            {},
            {"decision_type": "no_route"},
            [],
        )

        assert "下一步" in text

    def test_no_router_result(self):
        labels: dict[str, Any] = {"gate_labels": {}, "blocked_actions": {}}
        text = next_action_text(labels, {}, None, [])

        assert "下一步" in text


# ---------------------------------------------------------------------------
# pending_gates_from_router_or_state
# ---------------------------------------------------------------------------


class TestPendingGatesFromRouterOrState:
    def test_prefers_router_result(self, base_run_state):
        router_result = {
            "pending_human_gates": [
                {"gate_id": "spec_approval", "status": "pending"},
            ],
        }
        run_state = {
            **base_run_state,
            "human_gates": [
                {"gate_id": "old_gate", "status": "pending"},
            ],
        }
        gates = pending_gates_from_router_or_state(run_state, router_result)

        assert len(gates) == 1
        assert gates[0]["gate_id"] == "spec_approval"

    def test_falls_back_to_state(self, base_run_state):
        run_state = {
            **base_run_state,
            "human_gates": [
                {"gate_id": "spec_approval", "status": "pending"},
            ],
        }
        gates = pending_gates_from_router_or_state(run_state, None)

        assert len(gates) == 1
        assert gates[0]["gate_id"] == "spec_approval"

    def test_skips_non_pending_state_gates(self, base_run_state):
        run_state = {
            **base_run_state,
            "human_gates": [
                {"gate_id": "spec_approval", "status": "approved"},
                {"gate_id": "todo_approval", "status": "pending"},
            ],
        }
        gates = pending_gates_from_router_or_state(run_state, None)

        assert len(gates) == 1
        assert gates[0]["gate_id"] == "todo_approval"

    def test_returns_empty_when_none(self, base_run_state):
        gates = pending_gates_from_router_or_state(base_run_state, None)

        assert gates == []
