from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from dev_shelf.manifest_executor import (
    artifact_available_for_context,
    build_blocked_packet,
    build_manifest_packet,
    build_packet,
    build_stage_packet,
    build_wait_packet,
    load_manifest_index,
    output_is_complete,
    workspace_packet_fields,
    build_execution_work_packet,
    build_review_work_packet,
)


# ---------------------------------------------------------------------------
# output_is_complete
# ---------------------------------------------------------------------------


class TestOutputIsComplete:
    def test_final(self):
        for status in ("approved", "done"):
            item = {"current_status": status, "current_path": None, "review_required": True}
            assert output_is_complete(item) is True

    def test_review_not_required(self):
        item = {
            "current_status": "draft",
            "current_path": "docs/test/some-file.md",
            "review_required": False,
        }
        assert output_is_complete(item) is True

    def test_review_not_required_no_path(self):
        item = {
            "current_status": "draft",
            "current_path": None,
            "review_required": False,
        }
        assert output_is_complete(item) is False

    def test_missing(self):
        item = {"current_status": "missing", "current_path": None}
        assert output_is_complete(item) is False

    def test_active_with_path(self):
        item = {
            "current_status": "draft",
            "current_path": "docs/test/spec.md",
            "review_required": True,
        }
        assert output_is_complete(item) is False


# ---------------------------------------------------------------------------
# artifact_available_for_context
# ---------------------------------------------------------------------------


class TestArtifactAvailableForContext:
    def test_valid(self):
        artifact = {"artifact_id": "spec", "path": "docs/test/spec.md", "status": "draft"}
        assert artifact_available_for_context(artifact) is True

    def test_valid_approved(self):
        artifact = {"artifact_id": "spec", "path": "docs/test/spec.md", "status": "approved"}
        assert artifact_available_for_context(artifact) is True

    def test_missing_status(self):
        artifact = {"artifact_id": "spec", "path": None, "status": "missing"}
        assert artifact_available_for_context(artifact) is False

    def test_rejected(self):
        artifact = {"artifact_id": "spec", "path": "docs/test/spec.md", "status": "rejected"}
        assert artifact_available_for_context(artifact) is False

    def test_no_path(self):
        artifact = {"artifact_id": "spec", "path": None, "status": "draft"}
        assert artifact_available_for_context(artifact) is False

    def test_none(self):
        assert artifact_available_for_context(None) is False


# ---------------------------------------------------------------------------
# build_blocked_packet
# ---------------------------------------------------------------------------


class TestBuildBlockedPacket:
    def test_creates_blocked_packet(self, base_run_state):
        router_result = {
            "decision_type": "blocked",
            "target": "confirmed_requirement",
            "reason": "Missing required artifacts.",
            "blocking_items": [{"artifact_id": "spec", "reason": "spec is missing"}],
        }
        packet = build_blocked_packet(base_run_state, router_result)

        assert packet["decision_type"] == "blocked"
        assert packet["ready"] is False
        assert packet["blocking_items"] == router_result["blocking_items"]
        assert packet["reason"] == "Missing required artifacts."
        assert packet["run_id"] == base_run_state["run_id"]

    def test_has_agent_runtime_contract(self, base_run_state):
        router_result = {"decision_type": "blocked", "blocking_items": []}
        packet = build_blocked_packet(base_run_state, router_result)

        assert "agent_runtime_contract" in packet
        assert "context_inputs" in packet


# ---------------------------------------------------------------------------
# build_packet dispatch
# ---------------------------------------------------------------------------


class TestBuildPacketDispatch:
    def test_dispatches_to_wait(self, base_run_state, manifests_dir):
        router_result = {"decision_type": "wait_for_human", "pending_human_gates": []}
        manifests = {}
        packet = build_packet(base_run_state, None, router_result, manifests)

        assert packet["decision_type"] == "wait_for_human"

    def test_dispatches_to_blocked(self, base_run_state, manifests_dir):
        router_result = {"decision_type": "blocked", "blocking_items": []}
        manifests = {}
        packet = build_packet(base_run_state, None, router_result, manifests)

        assert packet["decision_type"] == "blocked"

    def test_dispatches_to_no_route(self, base_run_state, manifests_dir):
        router_result = {"decision_type": "no_route"}
        manifests = {}
        packet = build_packet(base_run_state, None, router_result, manifests)

        assert packet["decision_type"] == "no_route"
        assert "reason" in packet

    def test_dispatches_to_execution(self, base_run_state):
        run_state = {**base_run_state, "current_stage": "execution"}
        router_result = {"decision_type": "run_manifest", "target": "stage.execution"}
        manifests = {}
        packet = build_packet(run_state, "stage.execution", router_result, manifests)

        assert packet["decision_type"] == "run_manifest"
        assert packet["target"] == "stage.execution"
        assert packet["stage"] == "execution"

    def test_dispatches_to_review(self, base_run_state):
        run_state = {**base_run_state, "current_stage": "review"}
        router_result = {"decision_type": "run_manifest", "target": "stage.review"}
        manifests = {}
        packet = build_packet(run_state, "stage.review", router_result, manifests)

        assert packet["decision_type"] == "run_manifest"
        assert packet["target"] == "stage.review"
        assert packet["stage"] == "review"

    def test_dispatches_to_stage_packet(self, base_run_state):
        router_result = {"decision_type": "enter_stage", "target": "stage.spec_drafting"}
        manifests = {}
        packet = build_packet(base_run_state, "stage.spec_drafting", router_result, manifests)

        assert packet["decision_type"] == "enter_stage"
        assert packet["target"] == "stage.spec_drafting"

    def test_dispatches_to_manifest_packet(self, base_run_state, manifests_dir):
        manifests = load_manifest_index(manifests_dir)
        router_result = {"decision_type": "run_manifest", "target": "template.spec"}
        packet = build_packet(base_run_state, "template.spec", router_result, manifests)

        assert packet["decision_type"] == "run_manifest"
        assert packet["target"] == "template.spec"

    def test_raises_on_unknown_manifest(self, base_run_state):
        manifests = {}
        router_result = {"decision_type": "run_manifest"}
        with pytest.raises(Exception):
            build_packet(base_run_state, "nonexistent.manifest", router_result, manifests)


# ---------------------------------------------------------------------------
# build_manifest_packet
# ---------------------------------------------------------------------------


class TestBuildManifestPacket:
    def test_structure(self, base_run_state, manifests_dir):
        manifests = load_manifest_index(manifests_dir)
        manifest = manifests["template.spec"]
        router_result = {"decision_type": "run_manifest", "target": "template.spec"}
        packet = build_manifest_packet(base_run_state, manifest, router_result)

        assert packet["decision_type"] == "run_manifest"
        assert packet["run_id"] == base_run_state["run_id"]
        assert packet["target"] == manifest["id"]
        assert "context_policy" in packet
        assert "workspace" in packet
        assert "agent_runtime_contract" in packet
        assert "execution_instructions" in packet

    def test_manifest_metadata(self, base_run_state, manifests_dir):
        manifests = load_manifest_index(manifests_dir)
        manifest = manifests["template.spec"]
        router_result = {"decision_type": "run_manifest", "target": "template.spec"}
        packet = build_manifest_packet(base_run_state, manifest, router_result)

        assert packet["manifest"]["id"] == "template.spec"
        assert packet["manifest"]["name"] == manifest["name"]
        assert isinstance(packet["inputs"], list)
        assert isinstance(packet["outputs_to_produce"], list)

    def test_missing_required_inputs_tracked(self, base_run_state, manifests_dir):
        manifests = load_manifest_index(manifests_dir)
        manifest = manifests["template.spec"]
        router_result = {"decision_type": "run_manifest", "target": "template.spec"}
        packet = build_manifest_packet(base_run_state, manifest, router_result)

        assert "missing_required_inputs" in packet
        assert isinstance(packet["missing_required_inputs"], list)


# ---------------------------------------------------------------------------
# build_stage_packet
# ---------------------------------------------------------------------------


class TestBuildStagePacket:
    def test_structure(self, base_run_state):
        router_result = {"decision_type": "enter_stage", "target": "stage.spec_drafting"}
        packet = build_stage_packet(base_run_state, "stage.spec_drafting", router_result)

        assert packet["decision_type"] == "enter_stage"
        assert packet["target"] == "stage.spec_drafting"
        assert packet["stage"] == "spec_drafting"
        assert packet["ready"] is True
        assert "state_event_to_emit" in packet
        state_event = packet["state_event_to_emit"]
        assert state_event["event_type"] == "stage_entered"
        assert state_event["stage"] == "spec_drafting"
        assert state_event["run_status"] == "in_progress"

    def test_completed_stage(self, base_run_state):
        router_result = {"decision_type": "enter_stage", "target": "stage.completed"}
        packet = build_stage_packet(base_run_state, "stage.completed", router_result)

        assert packet["state_event_to_emit"]["run_status"] == "completed"


# ---------------------------------------------------------------------------
# build_wait_packet
# ---------------------------------------------------------------------------


class TestBuildWaitPacket:
    def test_structure(self, base_run_state):
        router_result = {
            "decision_type": "wait_for_human",
            "pending_human_gates": [
                {"gate_id": "spec_approval", "label": "spec 人工确认", "status": "pending"}
            ],
        }
        packet = build_wait_packet(base_run_state, router_result)

        assert packet["decision_type"] == "wait_for_human"
        assert packet["ready"] is False
        assert len(packet["pending_human_gates"]) == 1
        assert packet["pending_human_gates"][0]["gate_id"] == "spec_approval"

    def test_uses_run_state_gates_when_router_has_none(self, base_run_state):
        run_state = {**base_run_state}
        run_state["human_gates"] = [
            {"gate_id": "gate_1", "label": "人工确认", "status": "pending"}
        ]
        router_result = {"decision_type": "wait_for_human"}
        packet = build_wait_packet(run_state, router_result)

        assert len(packet["pending_human_gates"]) >= 1

    def test_has_confirmation_event_policy(self, base_run_state):
        router_result = {"decision_type": "wait_for_human", "pending_human_gates": []}
        packet = build_wait_packet(base_run_state, router_result)

        assert "confirmation_event_policy" in packet
        assert packet["confirmation_event_policy"]["preferred_event_type"] == "artifact_status_changed"


# ---------------------------------------------------------------------------
# workspace_packet_fields
# ---------------------------------------------------------------------------


class TestWorkspacePacketFields:
    def test_confirmed_workspace(self, base_run_state):
        run_state = {
            **base_run_state,
            "workspace": {
                "kind": "new_project",
                "project_path": "/tmp/test-project",
                "confirmation_status": "confirmed",
                "allowed_read_paths": ["/tmp/test-project"],
                "allowed_write_paths": ["/tmp/test-project"],
            },
        }
        run_state["artifacts"] = [
            {"artifact_id": "execution_todo", "status": "approved", "path": "docs/test/execution-todo.md"},
            {"artifact_id": "execution_todo_json", "status": "done", "path": "docs/test/execution-todo.json"},
        ]
        fields = workspace_packet_fields(run_state)

        runtime = fields["agent_runtime_contract"]
        assert runtime["workspace_confirmed"] is True
        assert runtime["execution_todo_confirmed"] is True
        assert runtime["can_modify_project_code"] is True

    def test_unconfirmed_workspace(self, base_run_state):
        run_state = {
            **base_run_state,
            "workspace": {
                "confirmation_status": "unconfirmed",
            },
        }
        fields = workspace_packet_fields(run_state)

        runtime = fields["agent_runtime_contract"]
        assert runtime["workspace_confirmed"] is False
        assert runtime["can_modify_project_code"] is False
        assert runtime["cwd"] is None

    def test_confirmed_workspace_pending_todo(self, base_run_state):
        run_state = {
            **base_run_state,
            "workspace": {
                "kind": "new_project",
                "project_path": "/tmp/test-project",
                "confirmation_status": "confirmed",
                "allowed_read_paths": ["/tmp/test-project"],
                "allowed_write_paths": ["/tmp/test-project"],
            },
        }
        run_state["artifacts"] = [
            {"artifact_id": "execution_todo", "status": "draft", "path": "docs/test/execution-todo.md"},
        ]
        fields = workspace_packet_fields(run_state)

        runtime = fields["agent_runtime_contract"]
        assert runtime["workspace_confirmed"] is True
        assert runtime["execution_todo_confirmed"] is False
        assert runtime["can_modify_project_code"] is False


# ---------------------------------------------------------------------------
# load_manifest_index
# ---------------------------------------------------------------------------


class TestLoadManifestIndex:
    def test_loads_manifests(self, manifests_dir):
        manifests = load_manifest_index(manifests_dir)

        assert isinstance(manifests, dict)
        assert len(manifests) > 0
        assert "template.spec" in manifests
        assert "template.execution-todo" in manifests
        assert manifests["template.spec"]["id"] == "template.spec"
        assert manifests["template.execution-todo"]["id"] == "template.execution-todo"

    def test_returns_empty_for_empty_dir(self, tmp_path):
        empty_dir = tmp_path / "empty"
        empty_dir.mkdir()
        manifests = load_manifest_index(empty_dir)

        assert manifests == {}

    def test_skips_missing_id(self, tmp_path):
        d = tmp_path / "bad"
        d.mkdir()
        (d / "no-id.json").write_text('{"name": "test"}', encoding="utf-8")
        manifests = load_manifest_index(d)

        assert manifests == {}
