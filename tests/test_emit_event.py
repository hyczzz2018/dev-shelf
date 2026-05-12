from __future__ import annotations

import argparse
from typing import Any

import pytest

from dev_shelf.emit_event import (
    EmitEventError,
    build_artifact_event,
    build_event,
    build_gate_event,
    build_rollback_event,
    build_stage_event,
    build_task_type_event,
    build_workspace_event,
    digits_from_timestamp,
    generated_event_id,
)


def _ns(**kwargs: Any) -> argparse.Namespace:
    defaults: dict[str, Any] = {
        "actor": "system",
        "at": "2026-05-10T12:00:00Z",
        "note": None,
        "event_id": None,
        # artifact fields
        "artifact_id": None,
        "artifact_status": None,
        "title": None,
        "path": None,
        "produced_by": None,
        "feedback_path": None,
        "feedback_id": None,
        "artifact_revision_id": None,
        # gate fields
        "gate_id": None,
        "gate_status": None,
        "label": None,
        "required_for_stage": None,
        "owner": None,
        "decision_note": None,
        # stage fields
        "stage": None,
        "run_status": None,
        "next_allowed": None,
        # task-type fields
        "task_type": None,
        "suggested_task_type": None,
        "task_type_status": None,
        "task_type_reason": None,
        "task_type_description": None,
        "project_context": None,
        "requires_existing_project_analysis": None,
        # workspace fields
        "workspace_status": None,
        "workspace_json": None,
        "kind": None,
        "root_path": None,
        "project_path": None,
        "existing_project_path": None,
        "allow_create_project_dir": False,
        "allowed_read_path": None,
        "allowed_write_path": None,
        # rollback fields
        "rollback_to": None,
        "reason": None,
        # dispatch
        "command": None,
    }
    merged = {**defaults, **kwargs}
    return argparse.Namespace(**merged)


# ---------------------------------------------------------------------------
# digits_from_timestamp
# ---------------------------------------------------------------------------


class TestDigitsFromTimestamp:
    def test_iso_format(self):
        result = digits_from_timestamp("2026-05-10T12:34:56Z")
        assert result == "20260510123456"

    def test_empty_string(self):
        result = digits_from_timestamp("")
        assert result == ""

    def test_no_digits(self):
        result = digits_from_timestamp("abc-def")
        assert result == ""


# ---------------------------------------------------------------------------
# generated_event_id
# ---------------------------------------------------------------------------


class TestGeneratedEventId:
    def test_has_timestamp_and_parts(self):
        event_id = generated_event_id(["artifact", "spec", "draft"], "2026-05-10T12:00:00Z")
        assert event_id.startswith("evt_")
        assert "artifact" in event_id
        assert "spec" in event_id
        assert "draft" in event_id
        assert event_id.endswith("20260510120000")


# ---------------------------------------------------------------------------
# build_artifact_event
# ---------------------------------------------------------------------------


class TestBuildArtifactEvent:
    def test_minimal(self):
        event = build_artifact_event(
            _ns(artifact_id="spec", artifact_status="draft")
        )

        assert event["event_type"] == "artifact_status_changed"
        assert event["artifact_id"] == "spec"
        assert event["artifact_status"] == "draft"
        assert event["actor"] == "system"
        assert event["schema_version"] == "1.0"
        assert "title" not in event
        assert "path" not in event

    def test_full(self):
        event = build_artifact_event(
            _ns(
                actor="ai",
                artifact_id="spec",
                artifact_status="draft",
                title="项目 spec",
                path="docs/test/spec.md",
                produced_by="template.spec",
                feedback_path="docs/test/feedback.md",
                note="Generated spec.",
            )
        )

        assert event["artifact_id"] == "spec"
        assert event["artifact_status"] == "draft"
        assert event["title"] == "项目 spec"
        assert event["path"] == "docs/test/spec.md"
        assert event["produced_by"] == "template.spec"
        assert event["feedback_path"] == "docs/test/feedback.md"
        assert event["note"] == "Generated spec."


# ---------------------------------------------------------------------------
# build_gate_event
# ---------------------------------------------------------------------------


class TestBuildGateEvent:
    def test_minimal(self):
        event = build_gate_event(
            _ns(gate_id="spec_approval", gate_status="pending")
        )

        assert event["event_type"] == "gate_status_changed"
        assert event["gate_id"] == "spec_approval"
        assert event["gate_status"] == "pending"

    def test_full(self):
        event = build_gate_event(
            _ns(
                actor="human",
                gate_id="spec_approval",
                gate_status="approved",
                label="spec 人工确认",
                required_for_stage="reuse_decision",
                owner="developer",
                decision_note="Looks good.",
                note="Approved by PM.",
            )
        )

        assert event["gate_id"] == "spec_approval"
        assert event["gate_status"] == "approved"
        assert event["label"] == "spec 人工确认"
        assert event["required_for_stage"] == "reuse_decision"
        assert event["owner"] == "developer"
        assert event["decision_note"] == "Looks good."


# ---------------------------------------------------------------------------
# build_stage_event
# ---------------------------------------------------------------------------


class TestBuildStageEvent:
    def test_stage_entered(self):
        event = build_stage_event(
            _ns(stage="execution", run_status="in_progress")
        )

        assert event["event_type"] == "stage_entered"
        assert event["stage"] == "execution"
        assert event["run_status"] == "in_progress"

    def test_completed(self):
        event = build_stage_event(
            _ns(stage="completed", run_status=None)
        )

        assert event["stage"] == "completed"
        assert event["run_status"] == "completed"

    def test_next_allowed(self):
        event = build_stage_event(
            _ns(stage="spec_drafting", run_status="in_progress", next_allowed=["spec_confirmation"])
        )

        assert event["next_allowed"] == ["spec_confirmation"]


# ---------------------------------------------------------------------------
# build_task_type_event
# ---------------------------------------------------------------------------


class TestBuildTaskTypeEvent:
    def test_tentative(self):
        event = build_task_type_event(
            _ns(task_type_status="tentative", task_type="general")
        )

        assert event["event_type"] == "task_type_classified"
        assert event["task_type_status"] == "tentative"
        assert event["task_type"] == "general"

    def test_confirmed(self):
        event = build_task_type_event(
            _ns(task_type_status="confirmed", task_type="feature")
        )

        assert event["task_type_status"] == "confirmed"
        assert event["task_type"] == "feature"

    def test_suggested(self):
        event = build_task_type_event(
            _ns(task_type_status="tentative", suggested_task_type="bugfix", task_type_reason="It is a bug.")
        )

        assert event["task_type_status"] == "tentative"
        assert "task_type" not in event
        assert event["suggested_task_type"] == "bugfix"
        assert event["task_type_reason"] == "It is a bug."

    def test_missing_type_raises(self):
        with pytest.raises(EmitEventError, match="task-type"):
            build_task_type_event(
                _ns(task_type_status="tentative", task_type=None, suggested_task_type=None)
            )


# ---------------------------------------------------------------------------
# build_workspace_event
# ---------------------------------------------------------------------------


class TestBuildWorkspaceEvent:
    def test_minimal(self):
        event = build_workspace_event(
            _ns(workspace_status="confirmed")
        )

        assert event["event_type"] == "workspace_status_changed"
        assert event["workspace_status"] == "confirmed"
        # workspace dict only added when non-empty; minimal args produce no extra fields

    def test_with_fields(self):
        event = build_workspace_event(
            _ns(
                workspace_status="confirmed",
                kind="new_project",
                project_path="/tmp/test",
                note="Approved.",
            )
        )

        assert event["workspace"]["kind"] == "new_project"
        assert event["workspace"]["project_path"] == "/tmp/test"
        assert event["workspace"]["note"] == "Approved."

    def test_with_read_write_paths(self):
        event = build_workspace_event(
            _ns(
                workspace_status="confirmed",
                allowed_read_path=["/tmp/project"],
                allowed_write_path=["/tmp/project/src"],
            )
        )

        assert event["workspace"]["allowed_read_paths"] == ["/tmp/project"]
        assert event["workspace"]["allowed_write_paths"] == ["/tmp/project/src"]


# ---------------------------------------------------------------------------
# build_rollback_event
# ---------------------------------------------------------------------------


class TestBuildRollbackEvent:
    def test_structure(self):
        event = build_rollback_event(
            _ns(rollback_to="spec_drafting", reason="Major spec change required.")
        )

        assert event["event_type"] == "rollback_requested"
        assert event["rollback_to"] == "spec_drafting"
        assert event["reason"] == "Major spec change required."


# ---------------------------------------------------------------------------
# build_event dispatcher
# ---------------------------------------------------------------------------


class TestBuildEventDispatch:
    def test_dispatches_artifact(self):
        event = build_event(
            _ns(
                command="artifact",
                artifact_id="spec",
                artifact_status="draft",
            )
        )

        assert event["event_type"] == "artifact_status_changed"

    def test_dispatches_gate(self):
        event = build_event(
            _ns(
                command="gate",
                gate_id="spec_approval",
                gate_status="approved",
            )
        )

        assert event["event_type"] == "gate_status_changed"

    def test_dispatches_stage(self):
        event = build_event(
            _ns(command="stage", stage="execution", run_status="in_progress")
        )

        assert event["event_type"] == "stage_entered"

    def test_dispatches_task_type(self):
        event = build_event(
            _ns(
                command="task-type",
                task_type_status="confirmed",
                task_type="feature",
            )
        )

        assert event["event_type"] == "task_type_classified"

    def test_dispatches_workspace(self):
        event = build_event(
            _ns(command="workspace", workspace_status="confirmed")
        )

        assert event["event_type"] == "workspace_status_changed"

    def test_dispatches_rollback(self):
        event = build_event(
            _ns(command="rollback", rollback_to="spec_drafting", reason="Oops")
        )

        assert event["event_type"] == "rollback_requested"

    def test_raises_on_unknown_command(self):
        with pytest.raises(EmitEventError, match="unsupported"):
            build_event(_ns(command="unknown"))
