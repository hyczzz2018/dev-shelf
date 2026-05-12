from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest


ROOT = Path(__file__).resolve().parents[1]
MANIFESTS_DIR = ROOT / "schemas" / "manifests"


@pytest.fixture
def manifests_dir() -> Path:
    return MANIFESTS_DIR


@pytest.fixture
def tmp_run_dir(tmp_path: Path) -> Path:
    run_dir = tmp_path / "runs" / "run_test_00000000000000"
    for sub in ["events", "packets", "artifacts"]:
        (run_dir / sub).mkdir(parents=True, exist_ok=True)
    return run_dir


@pytest.fixture
def base_run_state() -> dict[str, Any]:
    return {
        "schema_version": "1.0",
        "run_id": "run_test",
        "project_name": "test-project",
        "project_slug": "test_project",
        "request_summary": "Test run.",
        "task_type": "feature",
        "task_type_status": "confirmed",
        "suggested_task_type": "feature",
        "project_context": "new_project",
        "requires_existing_project_analysis": False,
        "mode": "standard",
        "current_stage": "confirmed_requirement",
        "status": "ready_for_next_stage",
        "selected_units": ["template.spec", "template.reuse-decision", "template.execution-todo"],
        "confirmed_items": [],
        "unresolved_items": [],
        "reuse_candidates": [],
        "artifacts": [
            {"artifact_id": "spec", "title": "spec", "status": "missing"},
            {"artifact_id": "reuse_decision", "title": "复用判断", "status": "missing"},
            {"artifact_id": "execution_todo", "title": "执行待办", "status": "missing"},
            {"artifact_id": "execution_todo_json", "title": "执行待办 JSON", "status": "missing"},
        ],
        "human_gates": [],
        "next_allowed": ["spec_drafting"],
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
                "reason": "Initial run.",
                "at": "2026-01-01T00:00:00Z",
            }
        ],
    }
