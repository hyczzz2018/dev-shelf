"""Tests for dev_shelf/init_run.py."""
from __future__ import annotations

from typing import Any

import pytest

from dev_shelf._constants import TASK_TYPE_DESCRIPTIONS
from dev_shelf.init_run import (
    build_run_state_from_args,
    build_task_type_items,
    default_selected_units,
    infer_requirement_artifacts,
    resolve_project_context,
    resolve_task_type_context,
    slugify,
)


def test_slugify() -> None:
    """Normal strings, chinese chars, special chars, empty, leading/trailing underscores."""
    # Normal strings
    assert slugify("Hello World") == "hello_world"
    assert slugify("hello-world_foo") == "hello-world_foo"
    assert slugify("CamelCase") == "camelcase"
    assert slugify("hello   world") == "hello_world"

    # Chinese chars
    assert slugify("你好世界") == "dev_shelf_run"
    assert slugify("hello你好world") == "hello_world"

    # Special chars
    assert slugify("hello!!!world") == "hello_world"
    assert slugify("a&b^c%d") == "a_b_c_d"
    assert slugify("foo@bar#baz") == "foo_bar_baz"

    # Empty string -> default
    assert slugify("") == "dev_shelf_run"

    # Leading/trailing underscores and hyphens stripped
    assert slugify("_hello_") == "hello"
    assert slugify("__hello__world__") == "hello_world"
    assert slugify("-hello-") == "hello"
    assert slugify("_-_hello_-_") == "hello"


def test_default_selected_units_feature() -> None:
    """Without analysis -> 4 units (playbook, spec, reuse, todo)."""
    units = default_selected_units("feature")
    assert units == [
        "playbook.new-project-from-confirmed-requirement",
        "template.spec",
        "template.reuse-decision",
        "template.execution-todo",
    ]


def test_default_selected_units_structured_llm_app() -> None:
    """structured-llm-app adds skill at index 1."""
    units = default_selected_units("structured-llm-app")
    assert "skill.structured-llm-app" in units
    assert units.index("skill.structured-llm-app") == 1


def test_default_selected_units_with_existing_project_analysis() -> None:
    """requires_existing_project_analysis=True -> different units list."""
    units = default_selected_units("feature", requires_existing_project_analysis=True)
    assert units == [
        "template.existing-project-analysis",
        "template.spec",
        "template.reuse-decision",
        "template.execution-todo",
    ]


def test_resolve_project_context_known() -> None:
    """new_project, existing_project -> returns context and forces analysis=True for existing."""
    context, analysis = resolve_project_context("new_project")
    assert context == "new_project"
    assert analysis is False

    context, analysis = resolve_project_context("existing_project")
    assert context == "existing_project"
    assert analysis is True

    context, analysis = resolve_project_context("unknown")
    assert context == "unknown"
    assert analysis is False

    # Empty/None falls back to "unknown"
    context, analysis = resolve_project_context("")
    assert context == "unknown"
    assert analysis is False


def test_resolve_project_context_unknown_raises() -> None:
    """Bad context -> ValueError."""
    with pytest.raises(ValueError, match="unsupported project_context"):
        resolve_project_context("bad_context")


def test_resolve_task_type_context_confirmed() -> None:
    """Confirmed status, general with suggested -> effective becomes suggested."""
    effective, suggested, status, reason, description = resolve_task_type_context(
        effective_task_type="general",
        suggested_task_type="feature",
        task_type_status="confirmed",
    )
    assert effective == "feature"
    assert suggested == "feature"
    assert status == "confirmed"
    assert reason is None
    assert description == TASK_TYPE_DESCRIPTIONS["feature"]


def test_resolve_task_type_context_tentative() -> None:
    """Tentative status forces effective_task_type='general'."""
    effective, suggested, status, reason, description = resolve_task_type_context(
        effective_task_type="feature",
        suggested_task_type=None,
        task_type_status="tentative",
    )
    assert effective == "general"
    assert suggested == "feature"
    assert status == "tentative"
    assert reason is None
    assert description == TASK_TYPE_DESCRIPTIONS["feature"]

    # With explicit suggested, it is preserved and effective becomes general
    effective2, suggested2, _, _, _ = resolve_task_type_context(
        effective_task_type="general",
        suggested_task_type="bugfix",
        task_type_status="tentative",
    )
    assert effective2 == "general"
    assert suggested2 == "bugfix"


def test_resolve_task_type_context_invalid_raises() -> None:
    """Bad task_type or status -> ValueError."""
    with pytest.raises(ValueError, match="unsupported task_type"):
        resolve_task_type_context(effective_task_type="invalid")

    with pytest.raises(ValueError, match="unsupported suggested_task_type"):
        resolve_task_type_context(
            effective_task_type="general",
            suggested_task_type="invalid",
        )

    with pytest.raises(ValueError, match="unsupported task_type_status"):
        resolve_task_type_context(task_type_status="invalid")


def test_build_task_type_items_confirmed() -> None:
    """Confirmed status -> no unresolved items, confirmed item present."""
    confirmed, unresolved = build_task_type_items(
        effective_task_type="feature",
        suggested_task_type="feature",
        task_type_status="confirmed",
        task_type_reason="Clear feature request.",
        task_type_description=TASK_TYPE_DESCRIPTIONS["feature"],
    )
    assert len(confirmed) == 1
    assert confirmed[0]["id"] == "task_type_classification"
    assert confirmed[0]["status"] == "confirmed"
    assert confirmed[0]["confirmed_by"] == "human"
    assert "feature" in confirmed[0]["text"]
    assert "note" in confirmed[0]

    assert len(unresolved) == 0


def test_build_task_type_items_tentative() -> None:
    """Tentative status -> unresolved item present with question, effective=general message."""
    confirmed, unresolved = build_task_type_items(
        effective_task_type="general",
        suggested_task_type="feature",
        task_type_status="tentative",
        task_type_reason=None,
        task_type_description=TASK_TYPE_DESCRIPTIONS["feature"],
    )
    assert len(confirmed) == 1
    assert confirmed[0]["id"] == "task_type_classification"
    assert confirmed[0]["status"] == "assumed"
    assert confirmed[0]["confirmed_by"] == "ai"
    assert "feature" in confirmed[0]["text"]
    assert "general" in confirmed[0].get("note", "")

    assert len(unresolved) == 1
    assert unresolved[0]["id"] == "task_type_confirmation"
    assert unresolved[0]["severity"] == "low"
    assert "feature" in unresolved[0]["question"]

    # Without description and reason, note still contains the tentative routing message
    confirmed2, _ = build_task_type_items(
        effective_task_type="general",
        suggested_task_type="feature",
        task_type_status="tentative",
        task_type_reason=None,
        task_type_description=None,
    )
    assert "general" in confirmed2[0]["note"]


def test_build_run_state_from_args_minimal() -> None:
    """Minimum required params -> valid state dict with correct structure."""
    state = build_run_state_from_args(
        project_name="my-project",
        project_slug=None,
        request_summary="test request",
        task_type="general",
        task_type_status="confirmed",
        suggested_task_type=None,
        task_type_reason=None,
        task_type_description=None,
        project_context="new_project",
        requires_existing_project_analysis=False,
        mode="standard",
        run_id=None,
        requirement_draft="/tmp/draft.md",
        requirement_confirmation=None,
        requirement_confirmed=False,
        workspace_raw=None,
    )
    assert state["schema_version"] == "1.0"
    assert state["run_id"].startswith("run_")
    assert "my-project" in state["run_id"]
    assert state["project_name"] == "my-project"
    assert state["project_slug"] == "my-project"
    assert state["request_summary"] == "test request"
    assert state["task_type"] == "general"
    assert state["task_type_status"] == "confirmed"
    assert state["project_context"] == "new_project"
    assert state["mode"] == "standard"
    assert state["current_stage"] == "requirements_drafting"
    assert state["status"] == "in_progress"
    assert len(state["selected_units"]) == 4
    assert state["selected_units"][0] == "playbook.new-project-from-confirmed-requirement"
    assert "history" in state
    assert len(state["history"]) == 1
    assert state["history"][0]["action"] == "emit_artifact"
    assert state.get("workspace") is None
    assert "task_type_reason" not in state
    assert "metrics" in state
    assert state["metrics"]["requirement_rounds"] == 1
    assert len(state["artifacts"]) >= 4


def test_build_run_state_from_args_missing_requirement_raises() -> None:
    """No requirement info -> ValueError."""
    with pytest.raises(ValueError, match="either requirement_draft or requirement_confirmation is required"):
        build_run_state_from_args(
            project_name="my-project",
            project_slug=None,
            request_summary="test",
            task_type="general",
            task_type_status="confirmed",
            suggested_task_type=None,
            task_type_reason=None,
            task_type_description=None,
            project_context="new_project",
            requires_existing_project_analysis=False,
            mode="standard",
            run_id=None,
            requirement_draft=None,
            requirement_confirmation=None,
            requirement_confirmed=False,
            workspace_raw=None,
        )

    # requirement_confirmed=True without confirmation also raises
    with pytest.raises(ValueError, match="requirement_confirmed requires requirement_confirmation"):
        build_run_state_from_args(
            project_name="my-project",
            project_slug=None,
            request_summary="test",
            task_type="general",
            task_type_status="confirmed",
            suggested_task_type=None,
            task_type_reason=None,
            task_type_description=None,
            project_context="new_project",
            requires_existing_project_analysis=False,
            mode="standard",
            run_id=None,
            requirement_draft="/tmp/draft.md",
            requirement_confirmation=None,
            requirement_confirmed=True,
            workspace_raw=None,
        )


def test_infer_requirement_artifacts_all_branches() -> None:
    """Test requirement_confirmed=True, requirement_confirmation only, requirement_draft only."""
    now = "2026-05-10T12:00:00Z"

    # -- Branch 1: requirement_confirmed=True --
    artifacts, stage, status, gates, next_allowed, confirmed = infer_requirement_artifacts(
        requirement_draft="/tmp/draft.md",
        requirement_confirmation="/tmp/checklist.md",
        requirement_confirmed=True,
        requires_existing_project_analysis=False,
        include_implementation_plan=True,
        now=now,
    )
    checklist = [a for a in artifacts if a["artifact_id"] == "requirement_confirmation_checklist"][0]
    assert checklist["status"] == "approved"
    assert stage == "confirmed_requirement"
    assert status == "ready_for_next_stage"
    assert next_allowed == ["skill_selection", "spec_drafting"]
    assert len(gates) == 0

    # -- Branch 2: requirement_confirmation only (not confirmed) --
    artifacts2, stage2, status2, gates2, next_allowed2, confirmed2 = infer_requirement_artifacts(
        requirement_draft="/tmp/draft.md",
        requirement_confirmation="/tmp/checklist.md",
        requirement_confirmed=False,
        requires_existing_project_analysis=False,
        include_implementation_plan=False,
        now=now,
    )
    checklist2 = [a for a in artifacts2 if a["artifact_id"] == "requirement_confirmation_checklist"][0]
    assert checklist2["status"] == "draft"
    assert stage2 == "requirement_confirmation"
    assert status2 == "awaiting_human"
    assert next_allowed2 == ["confirmed_requirement"]
    assert len(gates2) == 1
    assert gates2[0]["gate_id"] == "requirement_confirmation_review_1"
    assert gates2[0]["status"] == "pending"

    # -- Branch 3: requirement_draft only --
    artifacts3, stage3, status3, gates3, next_allowed3, confirmed3 = infer_requirement_artifacts(
        requirement_draft="/tmp/draft.md",
        requirement_confirmation=None,
        requirement_confirmed=False,
        requires_existing_project_analysis=False,
        include_implementation_plan=False,
        now=now,
    )
    assert any(a["artifact_id"] == "requirement_draft" for a in artifacts3)
    missing_checklist = [a for a in artifacts3 if a["artifact_id"] == "requirement_confirmation_checklist"][0]
    assert missing_checklist["status"] == "missing"
    assert stage3 == "requirements_drafting"
    assert status3 == "in_progress"
    assert next_allowed3 == ["requirement_confirmation"]
    assert len(gates3) == 0

    # -- requires_existing_project_analysis adds artifact --
    artifacts4, _, _, _, _, _ = infer_requirement_artifacts(
        requirement_draft="/tmp/draft.md",
        requirement_confirmation=None,
        requirement_confirmed=False,
        requires_existing_project_analysis=True,
        include_implementation_plan=False,
        now=now,
    )
    assert any(a["artifact_id"] == "existing_project_analysis" for a in artifacts4)

    # -- include_implementation_plan adds artifact --
    artifacts5, _, _, _, _, _ = infer_requirement_artifacts(
        requirement_draft="/tmp/draft.md",
        requirement_confirmation=None,
        requirement_confirmed=False,
        requires_existing_project_analysis=False,
        include_implementation_plan=True,
        now=now,
    )
    assert any(a["artifact_id"] == "implementation_plan" for a in artifacts5)
