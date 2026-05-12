from __future__ import annotations

from typing import Any

import pytest

from dev_shelf._constants import (
    ARTIFACT_STATUSES,
    GATE_STATUSES,
    HISTORY_ACTIONS,
    TASK_TYPE_STATUSES,
    TASK_TYPES,
)
from dev_shelf.state_updater import (
    StateUpdateError,
    validate_common_event,
    update_gate_status,
    request_rollback,
    update_task_type_classification,
    merge_selected_units,
    artifact_index as build_artifact_index,
    gate_index as build_gate_index,
    upsert_artifact_revision,
    artifact_revisions,
    find_artifact_revision,
)


# =============================================================================
# validate_common_event
# =============================================================================


def test_validate_common_event_valid() -> None:
    """Valid event with schema_version=1.0, actor=human, event_type=artifact_status_changed."""
    event: dict[str, Any] = {
        "schema_version": "1.0",
        "actor": "human",
        "event_type": "artifact_status_changed",
    }
    validate_common_event(event)  # should not raise


def test_validate_common_event_bad_schema() -> None:
    """schema_version != 1.0 -> StateUpdateError."""
    event: dict[str, Any] = {
        "schema_version": "2.0",
        "actor": "human",
        "event_type": "artifact_status_changed",
    }
    with pytest.raises(StateUpdateError, match="schema_version"):
        validate_common_event(event)


def test_validate_common_event_bad_actor() -> None:
    """actor not in {human, ai, system} -> StateUpdateError."""
    event: dict[str, Any] = {
        "schema_version": "1.0",
        "actor": "robot",
        "event_type": "artifact_status_changed",
    }
    with pytest.raises(StateUpdateError, match="actor"):
        validate_common_event(event)


def test_validate_common_event_bad_type() -> None:
    """unsupported event_type -> StateUpdateError."""
    event: dict[str, Any] = {
        "schema_version": "1.0",
        "actor": "human",
        "event_type": "invalid_event",
    }
    with pytest.raises(StateUpdateError, match="event_type"):
        validate_common_event(event)


# =============================================================================
# update_gate_status
# =============================================================================


def test_update_gate_status_approve(base_run_state: dict[str, Any]) -> None:
    """gate approved -> status=approved, history entry."""
    base_run_state["human_gates"] = [
        {"gate_id": "spec_approval", "status": "pending", "label": "spec 确认"}
    ]
    event: dict[str, Any] = {
        "schema_version": "1.0",
        "actor": "human",
        "event_type": "gate_status_changed",
        "gate_id": "spec_approval",
        "gate_status": "approved",
    }
    update_gate_status(base_run_state, event, "2026-01-01T12:00:00Z")
    gate = base_run_state["human_gates"][0]
    assert gate["status"] == "approved"
    assert base_run_state["history"][-1]["action"] == "approve"
    assert base_run_state["history"][-1]["to_stage"] == "confirmed_requirement"


def test_update_gate_status_reject(base_run_state: dict[str, Any]) -> None:
    """gate rejected -> status=blocked, history entry."""
    base_run_state["human_gates"] = [
        {"gate_id": "spec_approval", "status": "pending", "label": "spec 确认"}
    ]
    event: dict[str, Any] = {
        "schema_version": "1.0",
        "actor": "human",
        "event_type": "gate_status_changed",
        "gate_id": "spec_approval",
        "gate_status": "rejected",
    }
    update_gate_status(base_run_state, event, "2026-01-01T12:00:00Z")
    gate = base_run_state["human_gates"][0]
    assert gate["status"] == "rejected"
    assert base_run_state["status"] == "blocked"
    assert base_run_state["history"][-1]["action"] == "reject"


def test_update_gate_status_waived(base_run_state: dict[str, Any]) -> None:
    """gate waived -> history action=approve."""
    base_run_state["human_gates"] = [
        {"gate_id": "spec_approval", "status": "pending", "label": "spec 确认"}
    ]
    event: dict[str, Any] = {
        "schema_version": "1.0",
        "actor": "human",
        "event_type": "gate_status_changed",
        "gate_id": "spec_approval",
        "gate_status": "waived",
    }
    update_gate_status(base_run_state, event, "2026-01-01T12:00:00Z")
    gate = base_run_state["human_gates"][0]
    assert gate["status"] == "waived"
    assert base_run_state["history"][-1]["action"] == "approve"


def test_update_gate_status_new_gate(base_run_state: dict[str, Any]) -> None:
    """gate not in state -> upserted."""
    event: dict[str, Any] = {
        "schema_version": "1.0",
        "actor": "human",
        "event_type": "gate_status_changed",
        "gate_id": "new_gate",
        "gate_status": "approved",
        "label": "New Gate",
        "required_for_stage": "execution",
    }
    update_gate_status(base_run_state, event, "2026-01-01T12:00:00Z")
    assert len(base_run_state["human_gates"]) == 1
    gate = base_run_state["human_gates"][0]
    assert gate["gate_id"] == "new_gate"
    assert gate["status"] == "approved"
    assert gate["label"] == "New Gate"


# =============================================================================
# request_rollback
# =============================================================================


def test_request_rollback(base_run_state: dict[str, Any]) -> None:
    """sets current_stage to rollback_to, status=rolled_back, rollback_target recorded, history entry."""
    event: dict[str, Any] = {
        "schema_version": "1.0",
        "actor": "human",
        "event_type": "rollback_requested",
        "rollback_to": "confirmed_requirement",
        "reason": "spec needs revision",
    }
    request_rollback(base_run_state, event, "2026-01-01T12:00:00Z")
    assert base_run_state["current_stage"] == "confirmed_requirement"
    assert base_run_state["status"] == "rolled_back"
    assert base_run_state["rollback_target"]["stage_id"] == "confirmed_requirement"
    assert base_run_state["rollback_target"]["reason"] == "spec needs revision"
    assert base_run_state["history"][-1]["action"] == "rollback"
    assert base_run_state["history"][-1]["to_stage"] == "confirmed_requirement"


# =============================================================================
# update_task_type_classification
# =============================================================================


def test_update_task_type_classification_tentative(
    base_run_state: dict[str, Any],
) -> None:
    """tentative -> task_type=general, unresolved item present."""
    event: dict[str, Any] = {
        "schema_version": "1.0",
        "actor": "ai",
        "event_type": "task_type_classified",
        "task_type_status": "tentative",
        "suggested_task_type": "feature",
    }
    update_task_type_classification(base_run_state, event, "2026-01-01T12:00:00Z")
    assert base_run_state["task_type"] == "general"
    assert base_run_state["task_type_status"] == "tentative"
    unresolved_ids = [item["id"] for item in base_run_state.get("unresolved_items", [])]
    assert "task_type_confirmation" in unresolved_ids


def test_update_task_type_classification_confirmed(
    base_run_state: dict[str, Any],
) -> None:
    """confirmed -> task_type set, unresolved removed."""
    base_run_state["unresolved_items"] = [
        {"id": "task_type_confirmation", "question": "test", "severity": "low"},
    ]
    event: dict[str, Any] = {
        "schema_version": "1.0",
        "actor": "human",
        "event_type": "task_type_classified",
        "task_type_status": "confirmed",
        "task_type": "feature",
    }
    update_task_type_classification(base_run_state, event, "2026-01-01T12:00:00Z")
    assert base_run_state["task_type"] == "feature"
    assert base_run_state["task_type_status"] == "confirmed"
    unresolved_ids = [item["id"] for item in base_run_state.get("unresolved_items", [])]
    assert "task_type_confirmation" not in unresolved_ids


def test_update_task_type_classification_invalid_status(
    base_run_state: dict[str, Any],
) -> None:
    """bad task_type_status -> StateUpdateError."""
    event: dict[str, Any] = {
        "schema_version": "1.0",
        "actor": "human",
        "event_type": "task_type_classified",
        "task_type_status": "invalid",
    }
    with pytest.raises(StateUpdateError, match="task_type_status"):
        update_task_type_classification(base_run_state, event, "2026-01-01T12:00:00Z")


# =============================================================================
# merge_selected_units
# =============================================================================


def test_merge_selected_units_dedup(base_run_state: dict[str, Any]) -> None:
    """merges default + existing without duplicates."""
    state: dict[str, Any] = {
        **base_run_state,
        "requires_existing_project_analysis": False,
        "selected_units": [
            "template.spec",
            "playbook.new-project-from-confirmed-requirement",
        ],
    }
    merge_selected_units(state, "feature")
    units = state["selected_units"]
    assert len(units) == 4
    assert units == [
        "playbook.new-project-from-confirmed-requirement",
        "template.spec",
        "template.reuse-decision",
        "template.execution-todo",
    ]


def test_merge_selected_units_existing_project(base_run_state: dict[str, Any]) -> None:
    """removes playbook for existing_project_analysis."""
    state: dict[str, Any] = {
        **base_run_state,
        "requires_existing_project_analysis": True,
        "selected_units": [
            "playbook.new-project-from-confirmed-requirement",
            "template.spec",
        ],
    }
    merge_selected_units(state, "feature")
    units = state["selected_units"]
    assert units == [
        "template.existing-project-analysis",
        "template.spec",
        "template.reuse-decision",
        "template.execution-todo",
    ]
    assert "playbook.new-project-from-confirmed-requirement" not in units


# =============================================================================
# artifact_index / gate_index
# =============================================================================


def test_artifact_index_builds_correctly(base_run_state: dict[str, Any]) -> None:
    """from artifacts list."""
    idx = build_artifact_index(base_run_state)
    expected: dict[str, int] = {
        "spec": 0,
        "reuse_decision": 1,
        "execution_todo": 2,
        "execution_todo_json": 3,
    }
    assert idx == expected


def test_gate_index_builds_correctly() -> None:
    """from human_gates list."""
    state: dict[str, Any] = {
        "human_gates": [
            {"gate_id": "gate_a", "status": "pending"},
            {"gate_id": "gate_b", "status": "approved"},
        ],
    }
    idx = build_gate_index(state)
    assert idx == {"gate_a": 0, "gate_b": 1}


# =============================================================================
# upsert_artifact_revision
# =============================================================================


def test_upsert_artifact_revision_new(base_run_state: dict[str, Any]) -> None:
    """new revision created for draft status."""
    artifact = base_run_state["artifacts"][0]
    event: dict[str, Any] = {
        "schema_version": "1.0",
        "actor": "ai",
        "event_type": "artifact_status_changed",
        "artifact_id": "spec",
        "artifact_status": "draft",
    }
    upsert_artifact_revision(artifact, event, artifact_status="draft", at="2026-01-01T12:00:00Z")
    revisions = artifact_revisions(artifact)
    assert len(revisions) == 1
    assert revisions[0]["status"] == "draft"
    assert revisions[0]["revision_id"] == "rev_0001"
    assert artifact["current_revision_id"] == "rev_0001"


def test_upsert_artifact_revision_update(base_run_state: dict[str, Any]) -> None:
    """existing revision updated, approved_at/rejected_at set."""
    artifact = base_run_state["artifacts"][0]
    draft_event: dict[str, Any] = {
        "schema_version": "1.0",
        "actor": "ai",
        "event_type": "artifact_status_changed",
        "artifact_id": "spec",
        "artifact_status": "draft",
    }
    upsert_artifact_revision(
        artifact, draft_event, artifact_status="draft", at="2026-01-01T12:00:00Z"
    )

    approve_event: dict[str, Any] = {
        "schema_version": "1.0",
        "actor": "human",
        "event_type": "artifact_status_changed",
        "artifact_id": "spec",
        "artifact_status": "approved",
    }
    upsert_artifact_revision(
        artifact,
        approve_event,
        artifact_status="approved",
        at="2026-01-01T12:30:00Z",
    )

    revisions = artifact_revisions(artifact)
    assert len(revisions) == 1
    revision = find_artifact_revision(artifact, "rev_0001")
    assert revision is not None
    assert revision["status"] == "approved"
    assert revision["approved_at"] == "2026-01-01T12:30:00Z"
    assert revision["approved_by"] == "human"


# =============================================================================
# artifact_revisions accessor
# =============================================================================


def test_artifact_revisions_accessor() -> None:
    """revisions list always returned as list."""
    # No revisions key
    artifact: dict[str, Any] = {"artifact_id": "test"}
    revs = artifact_revisions(artifact)
    assert revs == []
    assert artifact["revisions"] == []

    # Existing list
    artifact2: dict[str, Any] = {
        "artifact_id": "test2",
        "revisions": [{"revision_id": "rev_0001"}],
    }
    revs2 = artifact_revisions(artifact2)
    assert len(revs2) == 1

    # Non-list value is replaced with empty list
    artifact3: dict[str, Any] = {"artifact_id": "test3", "revisions": "not_a_list"}
    revs3 = artifact_revisions(artifact3)
    assert revs3 == []
    assert artifact3["revisions"] == []
