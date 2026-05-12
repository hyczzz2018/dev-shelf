"""Shared constants for dev-shelf.

All constants that were previously duplicated across multiple scripts
are defined once here.
"""

from __future__ import annotations

from typing import Any

# -- Artifact statuses -------------------------------------------------------
FINAL_ARTIFACT_STATUSES: set[str] = {"approved", "done"}
ACTIVE_ARTIFACT_STATUSES: set[str] = {"draft", "in_review"}
ARTIFACT_STATUSES: set[str] = {"missing", "draft", "in_review", "approved", "rejected", "done"}

# -- Run statuses ------------------------------------------------------------
RUN_STATUSES: set[str] = {
    "in_progress",
    "awaiting_human",
    "blocked",
    "ready_for_next_stage",
    "completed",
    "rolled_back",
    "cancelled",
}
TERMINAL_RUN_STATUSES: set[str] = {"completed", "cancelled"}

# -- Gate statuses -----------------------------------------------------------
GATE_STATUSES: set[str] = {"pending", "approved", "rejected", "waived"}

# -- Confirmation gates ------------------------------------------------------
CONFIRMATION_GATES: dict[str, dict[str, str]] = {
    "existing_project_analysis": {
        "label": "现有项目分析人工确认",
        "required_for_stage": "spec_drafting",
    },
    "spec": {
        "label": "spec 人工确认",
        "required_for_stage": "reuse_decision",
    },
    "reuse_decision": {
        "label": "复用判断人工确认",
        "required_for_stage": "implementation_planning",
    },
    "execution_todo": {
        "label": "执行待办人工确认",
        "required_for_stage": "execution",
    },
    "review_report": {
        "label": "复查报告人工确认",
        "required_for_stage": "completed",
    },
}
CONFIRMATION_ARTIFACTS: set[str] = {
    "existing_project_analysis",
    "spec",
    "reuse_decision",
    "execution_todo",
    "review_report",
}

# -- Stage sequence ----------------------------------------------------------
STAGE_SEQUENCE: list[str] = [
    "idea",
    "requirements_drafting",
    "requirement_confirmation",
    "discussion",
    "routing",
    "skill_selection",
    "confirmed_requirement",
    "spec_drafting",
    "spec_confirmation",
    "reuse_decision",
    "implementation_planning",
    "execution",
    "review",
    "completed",
]

# -- Task types --------------------------------------------------------------
TASK_TYPES: set[str] = {
    "new-project",
    "feature",
    "bugfix",
    "refactor",
    "automation",
    "analysis",
    "structured-llm-app",
    "general",
}
TASK_TYPE_STATUSES: set[str] = {"tentative", "confirmed"}
TASK_TYPE_DESCRIPTIONS: dict[str, str] = {
    "new-project": "适合从零启动一个新项目，先明确整体目标、范围、基础结构和首轮交付边界。",
    "feature": "适合在现有项目中新增能力、扩展流程或补齐一段功能链路。",
    "bugfix": "适合定位并修复已有功能中的错误、回归或异常行为。",
    "refactor": "适合在不改变外部行为的前提下，调整结构、分层或可维护性。",
    "automation": "适合把重复的人工作业、批处理或流程编排沉淀成脚本或工作流。",
    "analysis": "适合先做调研、排查、评估或方案比较，暂时不直接进入实现。",
    "structured-llm-app": "适合需要模型调用、结构化输出约束和工程分层的 LLM 应用或功能。",
    "general": "适合当前还无法稳定归类的任务，先按通用流程推进，后续再收敛。",
}
PROJECT_CONTEXTS: set[str] = {"new_project", "existing_project", "unknown"}
MODES: set[str] = {"lite", "standard", "strict"}

# -- Artifact IDs ------------------------------------------------------------
IMPLEMENTATION_RESULT_ARTIFACT_ID: str = "implementation_result"
QUICK_DEPLOY_GUIDE_ARTIFACT_ID: str = "quick_deploy_guide"
REVIEW_REPORT_ARTIFACT_ID: str = "review_report"
EXECUTION_TODO_ARTIFACT_ID: str = "execution_todo"
EXECUTION_TODO_JSON_ARTIFACT_ID: str = "execution_todo_json"

# -- Artifact filenames ------------------------------------------------------
ARTIFACT_FILENAMES: dict[str, str] = {
    "requirement_confirmation_checklist": "requirement-confirmation.md",
    "existing_project_analysis": "existing-project-analysis.md",
    "implementation_plan": "implementation-plan.md",
    "spec": "spec.md",
    "reuse_decision": "reuse-decision.md",
    "execution_todo": "execution-todo.md",
    "execution_todo_json": "execution-todo.json",
    "implementation_result": "implementation-result.md",
    "quick_deploy_guide": "quick-deploy-guide.md",
    "review_report": "review-report.md",
}

# -- History actions ---------------------------------------------------------
HISTORY_ACTIONS: dict[str, dict[str, str]] = {
    "artifact_status_changed": {
        "approved": "approve",
        "rejected": "reject",
        "missing": "emit_artifact",
        "draft": "emit_artifact",
        "in_review": "emit_artifact",
        "done": "emit_artifact",
    },
    "gate_status_changed": {
        "approved": "approve",
        "waived": "approve",
        "rejected": "reject",
        "pending": "block",
    },
}

# -- Execution context -------------------------------------------------------
CONTEXT_POLICY: dict[str, Any] = {
    "default_load_mode": "required_only",
    "allow_optional_on_demand": True,
    "events_default": "audit_only",
    "old_packets_default": "forbidden_by_default",
    "forbid_full_history_load": True,
}
EXECUTION_STAGE_OPTIONAL_ARTIFACTS: list[str] = [
    "requirement_confirmation_checklist",
    "existing_project_analysis",
    "spec",
    "reuse_decision",
]

# -- Gateway ----------------------------------------------------------------
ACTIVE_GATEWAY_STATUSES: set[str] = {"starting"}
