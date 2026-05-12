from __future__ import annotations

import copy
from typing import Any

import pytest

from dev_shelf.router import (
    Candidate,
    build_artifact_index,
    build_gate_index,
    resolve_field,
    evaluate_condition,
    infer_next_stage,
    blocking_items_for_stage,
    workspace_gate_needed_for_current_step,
    manifest_confirmation_block,
    score_manifest,
    candidate_payload,
)


# =============================================================================
# resolve_field
# =============================================================================


def test_resolve_field_run_state(base_run_state: dict[str, Any]) -> None:
    """Deep path into run_state dict resolves correctly."""
    result = resolve_field(base_run_state, "current_stage", {}, {})
    assert result == "confirmed_requirement"


def test_resolve_field_artifact(base_run_state: dict[str, Any]) -> None:
    """artifacts.<id>.status path resolution."""
    artifact_idx = build_artifact_index(base_run_state)
    result = resolve_field(base_run_state, "artifacts.spec.status", artifact_idx, {})
    assert result == "missing"


def test_resolve_field_gate(base_run_state: dict[str, Any]) -> None:
    """human_gates.<id>.status path resolution."""
    run_state = {**base_run_state, "human_gates": [{"gate_id": "spec_approval", "status": "pending"}]}
    gate_idx = build_gate_index(run_state)
    artifact_idx = build_artifact_index(run_state)
    result = resolve_field(run_state, "human_gates.spec_approval.status", artifact_idx, gate_idx)
    assert result == "pending"


def test_resolve_field_missing(base_run_state: dict[str, Any]) -> None:
    """Non-existent path returns None."""
    result = resolve_field(base_run_state, "nonexistent.field", {}, {})
    assert result is None


def test_resolve_field_non_dict_node(base_run_state: dict[str, Any]) -> None:
    """Path through a non-dict value returns None."""
    result = resolve_field(base_run_state, "current_stage.something", {}, {})
    assert result is None


# =============================================================================
# evaluate_condition
# =============================================================================


def test_evaluate_condition_exists(base_run_state: dict[str, Any]) -> None:
    """value exists returns True."""
    condition: dict[str, Any] = {"field": "current_stage", "operator": "exists"}
    assert evaluate_condition(base_run_state, condition, {}, {}) is True


def test_evaluate_condition_not_exists(base_run_state: dict[str, Any]) -> None:
    """value missing returns True."""
    condition: dict[str, Any] = {"field": "nonexistent", "operator": "not_exists"}
    assert evaluate_condition(base_run_state, condition, {}, {}) is True


def test_evaluate_condition_eq(base_run_state: dict[str, Any]) -> None:
    """value matches expected."""
    condition: dict[str, Any] = {
        "field": "current_stage",
        "operator": "eq",
        "value": "confirmed_requirement",
    }
    assert evaluate_condition(base_run_state, condition, {}, {}) is True


def test_evaluate_condition_ne(base_run_state: dict[str, Any]) -> None:
    """value does not match expected."""
    condition: dict[str, Any] = {"field": "current_stage", "operator": "ne", "value": "execution"}
    assert evaluate_condition(base_run_state, condition, {}, {}) is True


def test_evaluate_condition_in(base_run_state: dict[str, Any]) -> None:
    """value in expected list."""
    condition: dict[str, Any] = {
        "field": "current_stage",
        "operator": "in",
        "value": ["confirmed_requirement", "execution"],
    }
    assert evaluate_condition(base_run_state, condition, {}, {}) is True


def test_evaluate_condition_not_in(base_run_state: dict[str, Any]) -> None:
    """value not in expected list."""
    condition: dict[str, Any] = {
        "field": "current_stage",
        "operator": "not_in",
        "value": ["execution", "review"],
    }
    assert evaluate_condition(base_run_state, condition, {}, {}) is True


def test_evaluate_condition_contains(base_run_state: dict[str, Any]) -> None:
    """expected in value string."""
    run_state = {**base_run_state, "request_summary": "hello world"}
    condition: dict[str, Any] = {"field": "request_summary", "operator": "contains", "value": "hello"}
    assert evaluate_condition(run_state, condition, {}, {}) is True


def test_evaluate_condition_not_contains(base_run_state: dict[str, Any]) -> None:
    """expected not in value."""
    run_state = {**base_run_state, "request_summary": "hello world"}
    condition: dict[str, Any] = {
        "field": "request_summary",
        "operator": "not_contains",
        "value": "goodbye",
    }
    assert evaluate_condition(run_state, condition, {}, {}) is True


def test_evaluate_condition_gte(base_run_state: dict[str, Any]) -> None:
    """value >= expected."""
    run_state = {**base_run_state, "metrics": {"spec_revisions": 3}}
    condition: dict[str, Any] = {
        "field": "metrics.spec_revisions",
        "operator": "gte",
        "value": 2,
    }
    assert evaluate_condition(run_state, condition, {}, {}) is True


def test_evaluate_condition_lte(base_run_state: dict[str, Any]) -> None:
    """value <= expected."""
    run_state = {**base_run_state, "metrics": {"spec_revisions": 3}}
    condition: dict[str, Any] = {
        "field": "metrics.spec_revisions",
        "operator": "lte",
        "value": 5,
    }
    assert evaluate_condition(run_state, condition, {}, {}) is True


def test_evaluate_condition_true(base_run_state: dict[str, Any]) -> None:
    """value is True."""
    run_state = {**base_run_state, "flag": True}
    condition: dict[str, Any] = {"field": "flag", "operator": "true"}
    assert evaluate_condition(run_state, condition, {}, {}) is True


def test_evaluate_condition_false(base_run_state: dict[str, Any]) -> None:
    """value is False."""
    run_state = {**base_run_state, "flag": False}
    condition: dict[str, Any] = {"field": "flag", "operator": "false"}
    assert evaluate_condition(run_state, condition, {}, {}) is True


# =============================================================================
# infer_next_stage
# =============================================================================


def test_infer_next_stage_from_next_allowed(base_run_state: dict[str, Any]) -> None:
    """run state has next_allowed -> returns first entry."""
    artifact_idx = build_artifact_index(base_run_state)
    next_stage, reason = infer_next_stage(base_run_state, artifact_idx)
    assert next_stage == "spec_drafting"
    assert "显式给出" in reason


def test_infer_next_stage_spec_to_reuse(base_run_state: dict[str, Any]) -> None:
    """spec confirmed -> reuse_decision."""
    run_state = copy.deepcopy(base_run_state)
    run_state["current_stage"] = "spec_confirmation"
    run_state["next_allowed"] = []
    for artifact in run_state["artifacts"]:
        if artifact["artifact_id"] == "spec":
            artifact["status"] = "approved"
    artifact_idx = build_artifact_index(run_state)
    next_stage, reason = infer_next_stage(run_state, artifact_idx)
    assert next_stage == "reuse_decision"
    assert "spec 已确认" in reason


def test_infer_next_stage_reuse_to_implementation(base_run_state: dict[str, Any]) -> None:
    """reuse confirmed -> implementation_planning."""
    run_state = copy.deepcopy(base_run_state)
    run_state["current_stage"] = "reuse_decision"
    run_state["next_allowed"] = []
    for artifact in run_state["artifacts"]:
        if artifact["artifact_id"] == "reuse_decision":
            artifact["status"] = "approved"
    artifact_idx = build_artifact_index(run_state)
    next_stage, reason = infer_next_stage(run_state, artifact_idx)
    assert next_stage == "implementation_planning"
    assert "复用" in reason


def test_infer_next_stage_execution_to_review(base_run_state: dict[str, Any]) -> None:
    """execution outputs final -> review."""
    run_state = copy.deepcopy(base_run_state)
    run_state["current_stage"] = "execution"
    run_state["next_allowed"] = []
    run_state["artifacts"].append(
        {"artifact_id": "implementation_result", "status": "done"}
    )
    run_state["artifacts"].append(
        {"artifact_id": "quick_deploy_guide", "status": "done"}
    )
    artifact_idx = build_artifact_index(run_state)
    next_stage, reason = infer_next_stage(run_state, artifact_idx)
    assert next_stage == "review"
    assert "review" in reason


def test_infer_next_stage_review_to_completed(base_run_state: dict[str, Any]) -> None:
    """review_report approved -> completed."""
    run_state = copy.deepcopy(base_run_state)
    run_state["current_stage"] = "review"
    run_state["next_allowed"] = []
    run_state["artifacts"].append(
        {"artifact_id": "implementation_result", "status": "done"}
    )
    run_state["artifacts"].append(
        {"artifact_id": "quick_deploy_guide", "status": "done"}
    )
    run_state["artifacts"].append(
        {"artifact_id": "review_report", "status": "approved"}
    )
    artifact_idx = build_artifact_index(run_state)
    next_stage, reason = infer_next_stage(run_state, artifact_idx)
    assert next_stage == "completed"
    assert "复查报告" in reason


def test_infer_next_stage_default_sequence(base_run_state: dict[str, Any]) -> None:
    """fallback to STAGE_SEQUENCE next index."""
    run_state = copy.deepcopy(base_run_state)
    run_state["current_stage"] = "skill_selection"
    run_state["next_allowed"] = []
    artifact_idx = build_artifact_index(run_state)
    next_stage, reason = infer_next_stage(run_state, artifact_idx)
    assert next_stage == "confirmed_requirement"
    assert "默认阶段顺序" in reason


def test_infer_next_stage_no_inference(base_run_state: dict[str, Any]) -> None:
    """no inference possible -> (None, None)."""
    run_state = copy.deepcopy(base_run_state)
    run_state["current_stage"] = "review"
    run_state["next_allowed"] = []
    artifact_idx = build_artifact_index(run_state)
    next_stage, reason = infer_next_stage(run_state, artifact_idx)
    assert next_stage is None
    assert reason is None


# =============================================================================
# candidate_payload
# =============================================================================


def test_candidate_payload() -> None:
    """Candidate dataclass -> dict with correct keys."""
    candidate = Candidate(
        manifest_id="test.manifest",
        manifest_kind="template",
        score=5,
        reasons=["reason a", "reason b"],
        outputs=["spec"],
        recommended_next=["template.reuse-decision"],
    )
    payload = candidate_payload(candidate)
    assert payload == {
        "id": "test.manifest",
        "kind": "template",
        "score": 5,
        "outputs": ["spec"],
        "recommended_next": ["template.reuse-decision"],
        "reasons": ["reason a", "reason b"],
    }


# =============================================================================
# blocking_items_for_stage
# =============================================================================


def test_blocking_items_for_stage_match(base_run_state: dict[str, Any]) -> None:
    """item blocks current stage -> returned."""
    run_state = {
        **base_run_state,
        "unresolved_items": [
            {"id": "item1", "blocks_stage": "confirmed_requirement", "title": "Blocking item"},
        ],
    }
    items = blocking_items_for_stage(run_state, "confirmed_requirement")
    assert len(items) == 1
    assert items[0]["id"] == "item1"


def test_blocking_items_for_stage_no_match(base_run_state: dict[str, Any]) -> None:
    """no matching blocks -> empty list."""
    run_state = {
        **base_run_state,
        "unresolved_items": [
            {"id": "item1", "blocks_stage": "execution", "title": "Blocking item"},
        ],
    }
    items = blocking_items_for_stage(run_state, "confirmed_requirement")
    assert items == []


def test_blocking_items_for_stage_none_stage(base_run_state: dict[str, Any]) -> None:
    """None stage -> empty list."""
    items = blocking_items_for_stage(base_run_state, None)
    assert items == []


# =============================================================================
# workspace_gate_needed_for_current_step
# =============================================================================


def test_workspace_gate_needed_confirmed(base_run_state: dict[str, Any]) -> None:
    """workspace confirmed -> None."""
    run_state = {**base_run_state, "workspace": {"confirmation_status": "confirmed"}}
    artifact_idx = build_artifact_index(run_state)
    result = workspace_gate_needed_for_current_step(run_state, artifact_idx)
    assert result is None


def test_workspace_gate_needed_existing_project(base_run_state: dict[str, Any]) -> None:
    """requires_existing_project_analysis and current_stage confirmed_requirement -> returns gate."""
    run_state = {
        **base_run_state,
        "requires_existing_project_analysis": True,
        "workspace": {"confirmation_status": "unconfirmed"},
    }
    artifact_idx = build_artifact_index(run_state)
    result = workspace_gate_needed_for_current_step(run_state, artifact_idx)
    assert result is not None
    assert result["gate_id"] == "workspace_approval"
    assert result["status"] == "pending"


# =============================================================================
# manifest_confirmation_block
# =============================================================================


def test_manifest_confirmation_block_spec_needs_analysis(
    base_run_state: dict[str, Any],
) -> None:
    """spec manifest when requires analysis and analysis not final."""
    run_state = {
        **base_run_state,
        "requires_existing_project_analysis": True,
    }
    artifact_idx = build_artifact_index(run_state)
    result = manifest_confirmation_block("template.spec", run_state, artifact_idx)
    assert result is not None
    assert "现有项目分析" in result


def test_manifest_confirmation_block_no_block(base_run_state: dict[str, Any]) -> None:
    """no blocking condition -> None."""
    artifact_idx = build_artifact_index(base_run_state)
    result = manifest_confirmation_block("template.spec", base_run_state, artifact_idx)
    assert result is None


# =============================================================================
# score_manifest
# =============================================================================


def test_score_manifest_matching(base_run_state: dict[str, Any]) -> None:
    """manifest matches task_type and stage -> returns Candidate with score > 0."""
    manifest: dict[str, Any] = {
        "id": "template.spec",
        "kind": "template",
        "trigger": {
            "task_types": ["feature"],
            "current_stages": ["confirmed_requirement"],
        },
        "entry_conditions": [],
        "outputs": [
            {
                "artifact_id": "spec",
                "required": True,
            }
        ],
        "recommended_next": ["template.reuse-decision"],
    }
    artifact_idx = build_artifact_index(base_run_state)
    gate_idx = build_gate_index(base_run_state)
    candidate = score_manifest(manifest, base_run_state, artifact_idx, gate_idx)
    assert candidate is not None
    assert candidate.manifest_id == "template.spec"
    assert candidate.score > 0
    assert "spec" in candidate.outputs


def test_score_manifest_task_type_mismatch(base_run_state: dict[str, Any]) -> None:
    """task_type not in trigger -> None."""
    manifest: dict[str, Any] = {
        "id": "test.mismatch",
        "kind": "template",
        "trigger": {
            "task_types": ["analysis"],
            "current_stages": ["confirmed_requirement"],
        },
        "entry_conditions": [],
        "outputs": [{"artifact_id": "test", "required": True}],
    }
    artifact_idx = build_artifact_index(base_run_state)
    gate_idx = build_gate_index(base_run_state)
    candidate = score_manifest(manifest, base_run_state, artifact_idx, gate_idx)
    assert candidate is None


def test_score_manifest_stage_mismatch(base_run_state: dict[str, Any]) -> None:
    """current_stage not in trigger -> None."""
    manifest: dict[str, Any] = {
        "id": "test.mismatch",
        "kind": "template",
        "trigger": {
            "task_types": ["feature"],
            "current_stages": ["execution"],
        },
        "entry_conditions": [],
        "outputs": [{"artifact_id": "test", "required": True}],
    }
    artifact_idx = build_artifact_index(base_run_state)
    gate_idx = build_gate_index(base_run_state)
    candidate = score_manifest(manifest, base_run_state, artifact_idx, gate_idx)
    assert candidate is None
