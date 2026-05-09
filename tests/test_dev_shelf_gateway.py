from __future__ import annotations

import importlib.util
import io
import json
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dev_shelf_gateway import (  # noqa: E402
    artifact_result,
    context_materializer,
    event_candidate,
    gateway_session_api,
    gateway_runner,
    packet_resolver,
    prompt_builder,
    runtime_event_reader,
    workbench_stream_event,
    workflow_actions,
)
from spikes.pi_agent_gateway_spike import gateway_spike  # noqa: E402


def load_dev_shelf_gateway_module():
    module_path = ROOT / "scripts" / "dev_shelf_gateway.py"
    spec = importlib.util.spec_from_file_location("dev_shelf_gateway_for_test", module_path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_apply_gateway_candidate_module():
    module_path = ROOT / "scripts" / "dev_shelf_apply_gateway_candidate.py"
    spec = importlib.util.spec_from_file_location("dev_shelf_apply_gateway_candidate_for_test", module_path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_gateway_status_module():
    module_path = ROOT / "scripts" / "dev_shelf_gateway_status.py"
    spec = importlib.util.spec_from_file_location("dev_shelf_gateway_status_for_test", module_path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_gateway_events_module():
    module_path = ROOT / "scripts" / "dev_shelf_gateway_events.py"
    spec = importlib.util.spec_from_file_location("dev_shelf_gateway_events_for_test", module_path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_workflow_action_module():
    module_path = ROOT / "scripts" / "dev_shelf_workflow_action.py"
    spec = importlib.util.spec_from_file_location("dev_shelf_workflow_action_for_test", module_path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_start_project_module():
    module_path = ROOT / "scripts" / "dev_shelf_start_project.py"
    spec = importlib.util.spec_from_file_location("dev_shelf_start_project_for_test", module_path)
    assert spec is not None
    assert spec.loader is not None
    sys.path.insert(0, str(ROOT / "scripts"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def minimal_run_state(run_id: str = "run_demo") -> dict:
    return {
        "schema_version": "1.0",
        "run_id": run_id,
        "project_name": "Demo",
        "task_type": "general",
        "task_type_status": "confirmed",
        "project_context": "existing_project",
        "status": "in_progress",
        "current_stage": "execution",
        "next_allowed": [],
        "artifacts": [],
        "human_gates": [],
        "history": [],
    }


def write_gateway_candidate_fixture(
    root: Path,
    *,
    produced: bool = True,
    policy_violation: bool = False,
) -> tuple[Path, Path, Path]:
    run_dir = root / "runs" / "run_demo"
    candidate_dir = run_dir / "artifacts" / "pi-agent-gateway" / "session-demo"
    output_path = root / "project" / "spikes" / "execution-todo.md"
    output_path.parent.mkdir(parents=True)
    output_path.write_text("produced\n", encoding="utf-8")
    candidate_dir.mkdir(parents=True)
    run_state_path = run_dir / "run-state.json"
    run_state_path.parent.mkdir(parents=True, exist_ok=True)
    run_state_path.write_text(json.dumps(minimal_run_state(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    payload = {
        "schema_version": "1.0",
        "run_id": "run_demo",
        "gateway_session_id": "session-demo",
        "candidates": [
            {
                "candidate_id": "candidate-0001-execution_todo",
                "artifact_id": "execution_todo",
                "event": {
                    "schema_version": "1.0",
                    "event_type": "artifact_status_changed",
                    "actor": "ai",
                    "artifact_id": "execution_todo",
                    "artifact_status": "draft",
                    "title": "Execution Todo",
                    "produced_by": "template.execution-todo",
                    "path": str(output_path),
                    "note": "test output produced",
                },
                "source_output": {
                    "produced": produced,
                    "policy_violation": policy_violation,
                },
                "reason": "safe_produced_output",
                "review_required": True,
            }
        ],
        "skipped": [],
    }
    candidate_path = candidate_dir / "gateway-event-candidates.json"
    candidate_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return candidate_path, run_state_path, run_dir


def write_packet(run_dir: Path, sequence: int, packet: dict) -> Path:
    packets_dir = run_dir / "packets"
    packets_dir.mkdir(parents=True, exist_ok=True)
    path = packets_dir / f"{sequence:04d}-execution-packet.json"
    path.write_text(json.dumps(packet, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (packets_dir / f"{sequence:04d}-execution-packet.md").write_text("# mock\n", encoding="utf-8")
    return path


def packet_fixture(project_path: Path) -> dict:
    return {
        "packet_version": "1.0",
        "decision_type": "run_manifest",
        "run_id": "run_demo",
        "current_stage": "execution",
        "target": "template.execution-todo",
        "workspace": {
            "kind": "existing_project",
            "project_path": str(project_path),
            "root_path": str(project_path.parent),
            "existing_project_path": str(project_path),
            "allow_create_project_dir": False,
            "allowed_read_paths": [str(project_path)],
            "allowed_write_paths": [str(project_path / "spikes")],
            "confirmation_status": "confirmed",
        },
        "agent_runtime_contract": {
            "cwd": str(project_path),
            "workspace_confirmed": True,
            "execution_todo_confirmed": True,
            "can_read_project": True,
            "can_modify_project_code": True,
            "allowed_read_paths": [str(project_path)],
            "allowed_write_paths": [str(project_path / "spikes")],
        },
        "execution_instructions": [
            "Use workspace.project_path as cwd.",
            "Do not write dev-shelf state events.",
        ],
        "inputs": [],
        "outputs_to_produce": [],
    }


def implementation_planning_state(project_path: Path, run_id: str = "run_demo") -> dict:
    return {
        "schema_version": "1.0",
        "run_id": run_id,
        "project_name": "Demo",
        "request_summary": "Continue into execution.",
        "task_type": "general",
        "task_type_status": "confirmed",
        "project_context": "existing_project",
        "requires_existing_project_analysis": False,
        "mode": "standard",
        "status": "ready_for_next_stage",
        "current_stage": "implementation_planning",
        "next_allowed": [],
        "artifacts": [
            {
                "artifact_id": "requirement_confirmation_checklist",
                "title": "需求确认清单",
                "status": "approved",
                "path": "docs/demo/requirement-confirmation.md",
            },
            {
                "artifact_id": "spec",
                "title": "项目 spec",
                "status": "approved",
                "path": "docs/demo/spec.md",
            },
            {
                "artifact_id": "reuse_decision",
                "title": "复用判断",
                "status": "approved",
                "path": "docs/demo/reuse-decision.md",
            },
            {
                "artifact_id": "execution_todo",
                "title": "执行待办",
                "status": "approved",
                "path": "docs/demo/execution-todo.md",
            },
            {
                "artifact_id": "execution_todo_json",
                "title": "执行待办 JSON companion",
                "status": "done",
                "path": "docs/demo/execution-todo.json",
            },
        ],
        "human_gates": [],
        "history": [],
        "workspace": {
            "kind": "existing_project",
            "project_path": str(project_path),
            "existing_project_path": str(project_path),
            "allowed_read_paths": [str(project_path)],
            "allowed_write_paths": [str(project_path)],
            "confirmation_status": "confirmed",
        },
    }


def enter_stage_packet(run_state: dict, stage: str = "execution") -> dict:
    return {
        "packet_version": "1.0",
        "decision_type": "enter_stage",
        "ready": True,
        "run_id": run_state["run_id"],
        "current_stage": run_state["current_stage"],
        "run_status": run_state["status"],
        "target": f"stage.{stage}",
        "stage": stage,
        "state_event_to_emit": {
            "schema_version": "1.0",
            "event_type": "stage_entered",
            "actor": "system",
            "stage": stage,
            "run_status": "in_progress",
            "note": f"Enter stage `{stage}`.",
        },
        "workspace": run_state["workspace"],
        "agent_runtime_contract": {
            "cwd": run_state["workspace"]["project_path"],
            "workspace_confirmed": True,
            "execution_todo_confirmed": True,
            "can_read_project": True,
            "can_modify_project_code": True,
            "allowed_read_paths": run_state["workspace"]["allowed_read_paths"],
            "allowed_write_paths": run_state["workspace"]["allowed_write_paths"],
        },
    }


def add_required_context(packet: dict, path: Path, *, artifact_id: str = "execution_todo") -> None:
    packet["context_inputs"] = {
        "required": [
            {
                "kind": "artifact",
                "artifact_id": artifact_id,
                "available": True,
                "current_status": "approved",
                "path": str(path),
                "reason": "test required context",
            }
        ],
        "optional": [
            {
                "kind": "artifact",
                "artifact_id": "spec",
                "available": True,
                "current_status": "approved",
                "path": str(path.parent / "spec.md"),
                "reason": "optional context should not be materialized",
            }
        ],
    }


def add_output(packet: dict, path: Path | None, *, artifact_id: str = "execution_todo") -> None:
    output = {
        "artifact_id": artifact_id,
        "title": "Execution Todo",
        "required": True,
        "format": "markdown",
        "review_required": True,
        "status_on_produce": "draft",
        "current_status": "missing",
        "description": "test output",
        "state_event_on_draft": {
            "schema_version": "1.0",
            "event_type": "artifact_status_changed",
            "actor": "ai",
            "artifact_id": artifact_id,
            "artifact_status": "draft",
            "title": "Execution Todo",
            "produced_by": "template.execution-todo",
            "note": "test output produced",
        },
    }
    if path is not None:
        output["path"] = str(path)
    packet["outputs_to_produce"] = [output]


def write_mock_pi(path: Path, *, mode: str) -> None:
    script = """
import json
import os
import sys

MODE = "__MODE__"
streaming = False
aborted = False

if MODE == "stderr":
    sys.stderr.write("mock warning\\n")
    sys.stderr.flush()

def response(req_id, command, data=None, success=True):
    payload = {"id": req_id, "type": "response", "command": command, "success": success}
    if data is not None:
        payload["data"] = data
    sys.stdout.write(json.dumps(payload) + "\\n")
    sys.stdout.flush()

for raw in sys.stdin:
    command = json.loads(raw)
    req_id = command.get("id")
    kind = command.get("type")
    if kind == "get_state":
        response(req_id, kind, {
            "sessionId": "mock-session",
            "sessionFile": "/tmp/mock-session.jsonl",
            "agentDir": os.environ.get("PI_CODING_AGENT_DIR"),
            "isStreaming": streaming,
            "pendingMessageCount": 0,
        })
    elif kind == "get_available_models":
        response(req_id, kind, {"models": [{"provider": "openai", "id": "gpt-5.4", "contextWindow": 1, "reasoning": True}]})
    elif kind == "prompt":
        streaming = True
        response(req_id, kind)
        sys.stdout.write(json.dumps({"type": "text_delta", "delta": "hello from mock"}) + "\\n")
        sys.stdout.flush()
        if MODE in {"normal", "stderr"}:
            streaming = False
    elif kind == "abort":
        aborted = True
        streaming = False
        response(req_id, kind)
        sys.stdout.write(json.dumps({"type": "lifecycle_abort", "aborted": True}) + "\\n")
        sys.stdout.flush()
"""
    path.write_text(textwrap.dedent(script).replace("__MODE__", mode), encoding="utf-8")


def write_mock_pi_producer(path: Path, output_path: Path) -> None:
    script = """
import json
import sys
from pathlib import Path

OUTPUT_PATH = Path("__OUTPUT_PATH__")
streaming = False

def response(req_id, command, data=None, success=True):
    payload = {"id": req_id, "type": "response", "command": command, "success": success}
    if data is not None:
        payload["data"] = data
    sys.stdout.write(json.dumps(payload) + "\\n")
    sys.stdout.flush()

for raw in sys.stdin:
    command = json.loads(raw)
    req_id = command.get("id")
    kind = command.get("type")
    if kind == "get_state":
        response(req_id, kind, {
            "sessionId": "mock-producer-session",
            "sessionFile": "/tmp/mock-producer-session.jsonl",
            "isStreaming": streaming,
            "pendingMessageCount": 0,
        })
    elif kind == "get_available_models":
        response(req_id, kind, {"models": [{"provider": "openai", "id": "gpt-5.4", "contextWindow": 1, "reasoning": True}]})
    elif kind == "prompt":
        streaming = True
        response(req_id, kind)
        OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
        OUTPUT_PATH.write_text("mock produced output\\n", encoding="utf-8")
        sys.stdout.write(json.dumps({"type": "text_delta", "delta": "produced output"}) + "\\n")
        sys.stdout.flush()
        streaming = False
    elif kind == "abort":
        streaming = False
        response(req_id, kind)
"""
    path.write_text(textwrap.dedent(script).replace("__OUTPUT_PATH__", str(output_path)), encoding="utf-8")


class PacketResolverTests(unittest.TestCase):
    def test_latest_packet_path_prefers_highest_sequence(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            run_dir = Path(tempdir) / "runs" / "run_demo"
            packet = packet_fixture(Path(tempdir) / "project")
            write_packet(run_dir, 1, packet)
            latest = write_packet(run_dir, 2, packet)

            resolved = packet_resolver.latest_packet_path(run_dir)

        self.assertEqual(resolved, latest)

    def test_validate_packet_rejects_unconfirmed_workspace(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            project_path = Path(tempdir) / "project"
            project_path.mkdir()
            packet = packet_fixture(project_path)
            packet["workspace"]["confirmation_status"] = "unconfirmed"

            with self.assertRaises(packet_resolver.PacketResolverError):
                packet_resolver.validate_packet(packet)


class GatewayCandidateApplyTests(unittest.TestCase):
    def test_apply_gateway_candidate_dry_run_validates_without_writing(self) -> None:
        script = load_apply_gateway_candidate_module()
        with tempfile.TemporaryDirectory() as tempdir:
            candidate_path, run_state_path, run_dir = write_gateway_candidate_fixture(Path(tempdir))
            before_state = run_state_path.read_text(encoding="utf-8")
            stdout = io.StringIO()

            with redirect_stdout(stdout):
                exit_code = script.main(["--candidate", str(candidate_path), "--pretty"])
            result = json.loads(stdout.getvalue())
            after_state = run_state_path.read_text(encoding="utf-8")
            events_exists = (run_dir / "events").exists()

        self.assertEqual(exit_code, 0)
        self.assertEqual(result["status"], "dry_run")
        self.assertEqual(result["selected_candidate_id"], "candidate-0001-execution_todo")
        self.assertEqual(after_state, before_state)
        self.assertFalse(events_exists)

    def test_apply_gateway_candidate_writes_event_and_updates_run_state(self) -> None:
        script = load_apply_gateway_candidate_module()
        with tempfile.TemporaryDirectory() as tempdir:
            candidate_path, run_state_path, run_dir = write_gateway_candidate_fixture(Path(tempdir))
            stdout = io.StringIO()

            with redirect_stdout(stdout):
                exit_code = script.main(["--candidate", str(candidate_path), "--apply", "--pretty"])
            result = json.loads(stdout.getvalue())
            updated_state = json.loads(run_state_path.read_text(encoding="utf-8"))
            event_path = Path(result["event_path"])
            event_path_exists = event_path.exists()
            event_path_parent = event_path.parent
            event = json.loads(event_path.read_text(encoding="utf-8"))

        self.assertEqual(exit_code, 0)
        self.assertEqual(result["status"], "applied")
        self.assertTrue(event_path_exists)
        self.assertEqual(event_path_parent, run_dir / "events")
        self.assertEqual(event["event_type"], "artifact_status_changed")
        self.assertEqual(updated_state["status"], "awaiting_human")
        self.assertEqual(updated_state["artifacts"][0]["artifact_id"], "execution_todo")
        self.assertEqual(updated_state["artifacts"][0]["status"], "draft")
        self.assertEqual(updated_state["artifacts"][0]["path"], event["path"])
        self.assertEqual(updated_state["human_gates"][0]["gate_id"], "execution_todo_approval")
        self.assertEqual(updated_state["human_gates"][0]["status"], "pending")
        self.assertEqual(len(updated_state["history"]), 1)

    def test_apply_gateway_candidate_rejects_policy_violation(self) -> None:
        script = load_apply_gateway_candidate_module()
        with tempfile.TemporaryDirectory() as tempdir:
            candidate_path, run_state_path, run_dir = write_gateway_candidate_fixture(
                Path(tempdir),
                policy_violation=True,
            )
            before_state = run_state_path.read_text(encoding="utf-8")
            stderr = io.StringIO()

            with redirect_stderr(stderr):
                exit_code = script.main(["--candidate", str(candidate_path), "--apply"])
            after_state = run_state_path.read_text(encoding="utf-8")
            events_exists = (run_dir / "events").exists()

        self.assertEqual(exit_code, 1)
        self.assertIn("policy_violation", stderr.getvalue())
        self.assertEqual(after_state, before_state)
        self.assertFalse(events_exists)

    def test_continue_enter_stage_dry_run_does_not_write_state(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            root = Path(tempdir)
            project_path = root / "project"
            project_path.mkdir()
            run_dir = root / "runs" / "run_demo"
            run_dir.mkdir(parents=True)
            run_state_path = run_dir / "run-state.json"
            state = implementation_planning_state(project_path)
            run_state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            packet_path = write_packet(run_dir, 1, enter_stage_packet(state))
            before_state = run_state_path.read_text(encoding="utf-8")

            result = workflow_actions.continue_enter_stage(
                run_state_path=run_state_path,
                packet_path=packet_path,
                manifests_dir=ROOT / "schemas" / "manifests",
            )
            after_state = run_state_path.read_text(encoding="utf-8")

        self.assertEqual(result["status"], "dry_run")
        self.assertEqual(result["stage"], "execution")
        self.assertEqual(result["event"]["event_type"], "stage_entered")
        self.assertEqual(after_state, before_state)

    def test_continue_enter_stage_applies_event_and_writes_next_packet(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            root = Path(tempdir)
            project_path = root / "project"
            project_path.mkdir()
            run_dir = root / "runs" / "run_demo"
            run_dir.mkdir(parents=True)
            run_state_path = run_dir / "run-state.json"
            state = implementation_planning_state(project_path)
            run_state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            packet_path = write_packet(run_dir, 1, enter_stage_packet(state))

            result = workflow_actions.continue_enter_stage(
                run_state_path=run_state_path,
                packet_path=packet_path,
                manifests_dir=ROOT / "schemas" / "manifests",
                apply=True,
            )
            updated_state = json.loads(run_state_path.read_text(encoding="utf-8"))
            event_path = Path(result["event_path"])
            event = json.loads(event_path.read_text(encoding="utf-8"))
            packet_json = Path(result["packet_json"])
            packet_exists = packet_json.exists()
            packet_name = packet_json.name
            next_packet = json.loads(packet_json.read_text(encoding="utf-8"))

        self.assertEqual(result["status"], "applied")
        self.assertEqual(updated_state["current_stage"], "execution")
        self.assertEqual(updated_state["status"], "in_progress")
        self.assertEqual(event["event_type"], "stage_entered")
        self.assertEqual(event["stage"], "execution")
        self.assertTrue(packet_exists)
        self.assertEqual(packet_name, "0002-execution-packet.json")
        self.assertEqual(next_packet["decision_type"], "run_manifest")
        self.assertEqual(next_packet["target"], "stage.execution")
        self.assertEqual(
            [item["artifact_id"] for item in next_packet["pending_outputs"]],
            ["implementation_result", "quick_deploy_guide"],
        )

    def test_continue_enter_stage_rejects_non_enter_stage_packet(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            root = Path(tempdir)
            project_path = root / "project"
            project_path.mkdir()
            run_dir = root / "runs" / "run_demo"
            run_dir.mkdir(parents=True)
            run_state_path = run_dir / "run-state.json"
            state = implementation_planning_state(project_path)
            run_state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            packet_path = write_packet(run_dir, 1, packet_fixture(project_path))

            with self.assertRaises(workflow_actions.WorkflowActionError):
                workflow_actions.continue_enter_stage(
                    run_state_path=run_state_path,
                    packet_path=packet_path,
                    manifests_dir=ROOT / "schemas" / "manifests",
                    apply=True,
                )


class RuntimeEventReaderTests(unittest.TestCase):
    def test_runtime_event_reader_reads_after_cursor(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            events_path = Path(tempdir) / "runtime-events.jsonl"
            events_path.write_text(
                "\n".join(
                    [
                        json.dumps({"schema_version": "1.0", "sequence": 1, "kind": "response"}),
                        json.dumps({"schema_version": "1.0", "sequence": 2, "kind": "text"}),
                        json.dumps({"schema_version": "1.0", "sequence": 3, "kind": "lifecycle"}),
                    ]
                )
                + "\n",
                encoding="utf-8",
            )

            page = runtime_event_reader.read_runtime_events(events_path, cursor=1, limit=1)

        self.assertEqual(page["cursor"], 1)
        self.assertEqual(page["next_cursor"], 2)
        self.assertTrue(page["has_more"])
        self.assertEqual(page["event_count"], 1)
        self.assertEqual(page["events"][0]["sequence"], 2)


class WorkbenchStreamEventTests(unittest.TestCase):
    def test_workbench_stream_event_normalizes_assistant_delta(self) -> None:
        event = {
            "ts": "2026-04-25T00:00:00Z",
            "run_id": "run_demo",
            "gateway_session_id": "session-demo",
            "pi_session_id": "pi-demo",
            "stream": "runtime",
            "kind": "text",
            "sequence": 12,
            "raw": {
                "type": "message_update",
                "assistantMessageEvent": {
                    "type": "text_delta",
                    "delta": "hello",
                },
            },
        }

        events = workbench_stream_event.normalize_runtime_event(event)

        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["schema_version"], "1.0")
        self.assertEqual(events[0]["event_type"], "assistant_delta")
        self.assertEqual(events[0]["cursor"], 12)
        self.assertEqual(events[0]["payload"], {"delta": "hello"})
        self.assertEqual(events[0]["source"]["raw_type"], "message_update")

    def test_workbench_stream_event_ignores_tool_result_delta(self) -> None:
        event = {
            "ts": "2026-04-25T00:00:00Z",
            "run_id": "run_demo",
            "gateway_session_id": "session-demo",
            "pi_session_id": "pi-demo",
            "stream": "runtime",
            "kind": "text",
            "sequence": 13,
            "raw": {
                "type": "message_update",
                "assistantMessageEvent": {
                    "type": "text_delta",
                    "delta": "import { pageContent } from './content/site.js';",
                    "partial": {"role": "toolResult"},
                },
            },
        }

        events = workbench_stream_event.normalize_runtime_event(event)

        self.assertEqual(events, [])

    def test_workbench_stream_event_normalizes_assistant_error_message(self) -> None:
        event = {
            "ts": "2026-04-25T00:00:00Z",
            "run_id": "run_demo",
            "gateway_session_id": "session-demo",
            "pi_session_id": "pi-demo",
            "stream": "runtime",
            "kind": "text",
            "sequence": 14,
            "raw": {
                "role": "assistant",
                "content": [],
                "stopReason": "error",
                "errorMessage": "Connection error.",
            },
        }

        events = workbench_stream_event.normalize_runtime_event(event)

        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["event_type"], "error")
        self.assertEqual(events[0]["payload"]["message"], "Connection error.")
        self.assertEqual(events[0]["payload"]["stop_reason"], "error")
        self.assertEqual(events[0]["payload"]["source"], "assistant")

    def test_workbench_stream_event_normalizes_running_service(self) -> None:
        event = {
            "ts": "2026-04-25T00:00:00Z",
            "run_id": "run_demo",
            "gateway_session_id": "session-demo",
            "pi_session_id": "pi-demo",
            "stream": "runtime",
            "kind": "text",
            "sequence": 15,
            "raw": {
                "type": "service_started",
                "service_name": "前端服务",
                "url": "http://127.0.0.1:4173/",
                "command": "npm run dev",
                "cwd": "/tmp/demo",
            },
        }

        events = workbench_stream_event.normalize_runtime_event(event)

        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["event_type"], "running_service")
        self.assertEqual(events[0]["payload"]["service_name"], "前端服务")
        self.assertEqual(events[0]["payload"]["url"], "http://127.0.0.1:4173/")
        self.assertEqual(events[0]["payload"]["port"], 4173)
        self.assertEqual(events[0]["payload"]["command"], "npm run dev")
        self.assertEqual(events[0]["payload"]["cwd"], "/tmp/demo")

    def test_workbench_stream_event_normalizes_tool_result_and_file_write(self) -> None:
        event = {
            "ts": "2026-04-25T00:00:00Z",
            "run_id": "run_demo",
            "gateway_session_id": "session-demo",
            "pi_session_id": "pi-demo",
            "stream": "runtime",
            "kind": "tool",
            "sequence": 7,
            "raw": {
                "type": "tool_execution_end",
                "toolCallId": "call-1",
                "toolName": "write",
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": "Successfully wrote 42 bytes to /tmp/demo.txt",
                        }
                    ]
                },
                "isError": False,
            },
        }

        events = workbench_stream_event.normalize_runtime_event(event)

        self.assertEqual([item["event_type"] for item in events], ["tool_result", "file_write"])
        self.assertEqual(events[0]["payload"]["tool_call_id"], "call-1")
        self.assertEqual(events[0]["payload"]["tool_name"], "write")
        self.assertEqual(events[0]["payload"]["is_error"], False)
        self.assertEqual(events[1]["payload"]["path"], "/tmp/demo.txt")
        self.assertEqual(events[1]["payload"]["bytes"], 42)

    def test_workbench_stream_event_summarizes_tool_arguments(self) -> None:
        event = {
            "ts": "2026-04-25T00:00:00Z",
            "run_id": "run_demo",
            "gateway_session_id": "session-demo",
            "pi_session_id": "pi-demo",
            "stream": "runtime",
            "kind": "tool",
            "sequence": 3,
            "raw": {
                "type": "tool_execution_start",
                "toolCallId": "call-2",
                "toolName": "write",
                "args": {
                    "path": "/tmp/demo.txt",
                    "content": "x" * 500,
                },
            },
        }

        events = workbench_stream_event.normalize_runtime_event(event)

        self.assertEqual(events[0]["event_type"], "tool_call")
        self.assertEqual(events[0]["payload"]["arguments"]["path"], "/tmp/demo.txt")
        self.assertEqual(events[0]["payload"]["arguments"]["content_char_count"], 500)
        self.assertNotIn("content", events[0]["payload"]["arguments"])

    def test_workbench_stream_event_enriches_artifact_candidate(self) -> None:
        event = {
            "ts": "2026-04-25T00:00:00Z",
            "run_id": "run_demo",
            "gateway_session_id": "session-demo",
            "pi_session_id": "pi-demo",
            "stream": "runtime",
            "kind": "artifact",
            "sequence": 8,
            "raw": {
                "type": "gateway_event_candidate",
                "candidate_id": "candidate-0001-spec",
                "event": {
                    "artifact_id": "spec",
                    "artifact_status": "draft",
                    "title": "项目 spec",
                    "produced_by": "template.spec",
                    "path": "/tmp/spec.md",
                },
                "source_output": {
                    "review_required": True,
                },
            },
        }

        events = workbench_stream_event.normalize_runtime_event(event)

        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["event_type"], "artifact_candidate")
        self.assertEqual(
            events[0]["payload"],
            {
                "artifact_id": "spec",
                "title": "项目 spec",
                "path": "/tmp/spec.md",
                "status": "draft",
                "candidate_id": "candidate-0001-spec",
                "produced_by": "template.spec",
                "review_required": True,
            },
        )

    def test_gateway_session_api_reads_workbench_stream_events(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            root = Path(tempdir)
            session_dir = root / "runs" / "run_demo" / "artifacts" / "pi-agent-gateway" / "session-demo"
            session_dir.mkdir(parents=True)
            (session_dir / "session-metadata.json").write_text(
                json.dumps(
                    {
                        "run_id": "run_demo",
                        "gateway_session_id": "session-demo",
                        "status": "completed",
                        "started_at": "2026-04-25T00:00:00Z",
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            (session_dir / "runtime-events.jsonl").write_text(
                json.dumps(
                    {
                        "schema_version": "1.0",
                        "ts": "2026-04-25T00:00:00Z",
                        "run_id": "run_demo",
                        "gateway_session_id": "session-demo",
                        "stream": "runtime",
                        "kind": "text",
                        "sequence": 1,
                        "raw": {"type": "text_delta", "delta": "hi"},
                    }
                )
                + "\n",
                encoding="utf-8",
            )

            page = gateway_session_api.read_gateway_session_stream_events(
                root_dir=root,
                run_id="run_demo",
                cursor=0,
                limit=10,
            )

        self.assertEqual(page["schema_version"], "1.0")
        self.assertEqual(page["workbench_stream_event_schema_version"], "1.0")
        self.assertEqual(page["runtime_event_count"], 1)
        self.assertEqual(page["event_count"], 1)
        self.assertEqual(page["events"][0]["event_type"], "assistant_delta")
        self.assertEqual(page["events"][0]["payload"]["delta"], "hi")


class GatewayTests(unittest.TestCase):
    def test_start_project_scopes_docs_by_run_id_when_project_slug_docs_dir_exists(self) -> None:
        module = load_start_project_module()
        with tempfile.TemporaryDirectory() as tempdir:
            root = Path(tempdir)
            (root / "docs" / "hello_world").mkdir(parents=True)
            old_artifact = root / "docs" / "hello_world" / "requirement-draft.md"
            old_artifact.write_text("old requirement", encoding="utf-8")
            intake = {
                "schema_version": "1.0",
                "project_name": "Hello World",
                "project_slug": "hello_world",
                "request_summary": "demo",
                "requirement_draft": "new requirement",
                "task_type": "feature",
                "task_type_status": "confirmed",
            }

            result = module.start_project(intake, root, run_id="run_hello_world_new")
            state = json.loads((root / "runs" / "run_hello_world_new" / "run-state.json").read_text(encoding="utf-8"))
            artifacts = {item["artifact_id"]: item for item in state["artifacts"]}

            self.assertEqual(old_artifact.read_text(encoding="utf-8"), "old requirement")
            self.assertEqual(result["docs_dir"], str(root / "docs" / "hello_world" / "run_hello_world_new"))
            requirement_draft = next(item for item in state["artifacts"] if item["artifact_id"] == "requirement_draft")
            self.assertEqual(requirement_draft["path"], str(root / "docs" / "hello_world" / "run_hello_world_new" / "requirement-draft.md"))
            self.assertIn("new requirement", Path(requirement_draft["path"]).read_text(encoding="utf-8"))
            self.assertEqual(
                module.executor.artifact_output_path("requirement_confirmation_checklist", artifacts),
                str(root / "docs" / "hello_world" / "run_hello_world_new" / "requirement-confirmation.md"),
            )

    def test_start_project_allows_duplicate_project_slug_from_existing_run_state(self) -> None:
        module = load_start_project_module()
        with tempfile.TemporaryDirectory() as tempdir:
            root = Path(tempdir)
            run_dir = root / "runs" / "run_old_demo"
            run_dir.mkdir(parents=True)
            (run_dir / "run-state.json").write_text(
                json.dumps(
                    {
                        "schema_version": "1.0",
                        "run_id": "run_old_demo",
                        "project_name": "Different Name",
                        "project_slug": "hello_world",
                    },
                    ensure_ascii=False,
                )
                + "\n",
                encoding="utf-8",
            )
            intake = {
                "schema_version": "1.0",
                "project_name": "Hello World",
                "project_slug": "hello_world",
                "request_summary": "demo",
                "requirement_draft": "demo requirement",
            }

            result = module.start_project(intake, root, run_id="run_hello_world_next")

        self.assertEqual(result["run_id"], "run_hello_world_next")
        self.assertEqual(result["docs_dir"], str(root / "docs" / "hello_world" / "run_hello_world_next"))

    def test_prompt_includes_context_policy_inputs(self) -> None:
        packet = packet_fixture(ROOT)
        packet["context_policy"] = {
            "default_load_mode": "required_only",
            "allow_optional_on_demand": True,
            "events_default": "audit_only",
            "old_packets_default": "forbidden_by_default",
            "forbid_full_history_load": True,
        }
        packet["context_inputs"] = {
            "required": [
                {
                    "kind": "artifact",
                    "artifact_id": "execution_todo",
                    "available": True,
                    "current_status": "approved",
                    "path": "/tmp/execution-todo.md",
                    "reason": "execution stage contract",
                }
            ],
            "optional": [
                {
                    "kind": "artifact",
                    "artifact_id": "spec",
                    "available": True,
                    "current_status": "approved",
                    "path": "/tmp/spec.md",
                }
            ],
            "audit_only": [{"kind": "event_log", "path": "runs/run_demo/events/"}],
            "forbidden_by_default": [{"kind": "old_packets", "path": "runs/run_demo/packets/"}],
        }

        prompt = prompt_builder.build_prompt(packet)

        self.assertIn("Context Policy", prompt)
        self.assertIn("- default_load_mode: required_only", prompt)
        self.assertIn("- allow_optional_on_demand: true", prompt)
        self.assertIn("Required Context Inputs", prompt)
        self.assertIn("execution_todo | status=approved | available=true | path=/tmp/execution-todo.md", prompt)
        self.assertIn("Optional Context Inputs", prompt)
        self.assertIn("Audit-only Context Inputs", prompt)
        self.assertIn("Forbidden-by-default Context Inputs", prompt)

    def test_materializer_loads_required_context_only(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            project_path = Path(tempdir) / "project"
            project_path.mkdir()
            required_path = project_path / "execution-todo.md"
            optional_path = project_path / "spec.md"
            required_path.write_text("required execution content\n", encoding="utf-8")
            optional_path.write_text("optional spec content\n", encoding="utf-8")
            packet = packet_fixture(project_path)
            add_required_context(packet, required_path)

            materialized = context_materializer.ContextMaterializer(root_dir=Path(tempdir)).materialize(packet)
            prompt = prompt_builder.build_prompt(packet, materialized_context=materialized.to_prompt_context())

        self.assertEqual(len(materialized.required), 1)
        self.assertEqual(materialized.required[0].content, "required execution content\n")
        self.assertIn("Required Context Contents", prompt)
        self.assertIn("required execution content", prompt)
        self.assertNotIn("optional spec content", prompt)

    def test_materializer_truncates_required_context(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            project_path = Path(tempdir) / "project"
            project_path.mkdir()
            required_path = project_path / "execution-todo.md"
            required_path.write_text("abcdef", encoding="utf-8")
            packet = packet_fixture(project_path)
            add_required_context(packet, required_path)

            materialized = context_materializer.ContextMaterializer(
                root_dir=Path(tempdir),
                max_chars_per_item=3,
            ).materialize(packet)

        item = materialized.required[0]
        self.assertEqual(item.content, "abc")
        self.assertTrue(item.truncated)
        self.assertEqual(item.char_count, 3)
        self.assertEqual(item.original_char_count, 6)

    def test_materializer_loads_packet_listed_dev_shelf_context(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            root = Path(tempdir)
            project_path = root / "project"
            project_path.mkdir()
            docs_path = root / "docs" / "demo" / "requirement-draft.md"
            docs_path.parent.mkdir(parents=True)
            docs_path.write_text("dev-shelf requirement\n", encoding="utf-8")
            packet = packet_fixture(project_path)
            add_required_context(packet, docs_path, artifact_id="requirement_draft")

            materialized = context_materializer.ContextMaterializer(root_dir=root).materialize(packet)

        self.assertEqual(materialized.required[0].content, "dev-shelf requirement\n")

    def test_materializer_loads_packet_listed_dev_shelf_schema_context(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            root = Path(tempdir)
            project_path = root / "project"
            project_path.mkdir()
            schema_path = root / "schemas" / "execution-todo.schema.json"
            schema_path.parent.mkdir(parents=True)
            schema_path.write_text('{"type":"object"}\n', encoding="utf-8")
            packet = packet_fixture(project_path)
            add_required_context(packet, schema_path, artifact_id="execution_todo_schema")

            materialized = context_materializer.ContextMaterializer(root_dir=root).materialize(packet)

        self.assertEqual(materialized.required[0].content, '{"type":"object"}\n')

    def test_materializer_loads_packet_listed_dev_shelf_catalog_context(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            root = Path(tempdir)
            project_path = root / "project"
            project_path.mkdir()
            catalog_path = root / "catalog" / "task-routing-zh.md"
            catalog_path.parent.mkdir(parents=True)
            catalog_path.write_text("catalog routing\n", encoding="utf-8")
            packet = packet_fixture(project_path)
            add_required_context(packet, catalog_path, artifact_id="task_routing_catalog")

            materialized = context_materializer.ContextMaterializer(root_dir=root).materialize(packet)

        self.assertEqual(materialized.required[0].content, "catalog routing\n")

    def test_materializer_loads_packet_listed_workbench_feedback_context(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            root = Path(tempdir)
            project_path = root / "project"
            project_path.mkdir()
            feedback_path = root / "runs" / "run_demo" / "artifacts" / "workbench-feedback" / "20260428000100-spec.md"
            feedback_path.parent.mkdir(parents=True)
            feedback_path.write_text("please revise spec\n", encoding="utf-8")
            packet = packet_fixture(project_path)
            packet["context_inputs"] = {
                "required": [
                    {
                        "kind": "feedback",
                        "artifact_id": "spec_revision_feedback_1",
                        "target_artifact_id": "spec",
                        "available": True,
                        "path": str(feedback_path),
                        "reason": "human revision feedback",
                    }
                ]
            }

            materialized = context_materializer.ContextMaterializer(root_dir=root).materialize(packet)

        self.assertEqual(materialized.required[0].content, "please revise spec\n")
        self.assertEqual(materialized.required[0].kind, "feedback")

    def test_materializer_rejects_required_context_outside_allowed_read_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            root = Path(tempdir)
            project_path = root / "project"
            project_path.mkdir()
            outside_path = root / "outside.md"
            outside_path.write_text("outside", encoding="utf-8")
            packet = packet_fixture(project_path)
            add_required_context(packet, outside_path)

            with self.assertRaises(context_materializer.ContextMaterializerError):
                context_materializer.ContextMaterializer(root_dir=root).materialize(packet)

    def test_artifact_result_collector_detects_present_missing_and_outside_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            root = Path(tempdir)
            project_path = root / "project"
            allowed_dir = project_path / "spikes"
            allowed_dir.mkdir(parents=True)
            present_path = allowed_dir / "done.md"
            present_path.write_text("done", encoding="utf-8")
            docs_path = root / "docs" / "demo" / "requirement-confirmation.md"
            docs_path.parent.mkdir(parents=True)
            docs_path.write_text("flow artifact", encoding="utf-8")
            missing_path = allowed_dir / "missing.md"
            outside_path = root / "outside.md"
            outside_path.write_text("outside", encoding="utf-8")
            packet = packet_fixture(project_path)
            packet["outputs_to_produce"] = [
                {"artifact_id": "present", "path": str(present_path), "review_required": True},
                {"artifact_id": "flow_doc", "path": str(docs_path), "review_required": True},
                {"artifact_id": "missing", "path": str(missing_path), "review_required": True},
                {"artifact_id": "outside", "path": str(outside_path), "review_required": True},
                {"artifact_id": "unresolved", "review_required": False},
            ]

            result = artifact_result.ArtifactResultCollector(root_dir=root).collect(
                packet=packet,
                packet_path=root / "runs" / "run_demo" / "packets" / "0001-execution-packet.json",
                gateway_session_id="session-demo",
                status="completed",
            )
            by_id = {item.artifact_id: item for item in result.outputs}

        self.assertTrue(by_id["present"].produced)
        self.assertFalse(by_id["present"].policy_violation)
        self.assertTrue(by_id["flow_doc"].produced)
        self.assertFalse(by_id["flow_doc"].policy_violation)
        self.assertTrue(by_id["missing"].missing)
        self.assertTrue(by_id["outside"].policy_violation)
        self.assertFalse(by_id["outside"].produced)
        self.assertIn("no_path_declared", by_id["unresolved"].notes)
        self.assertEqual(result.summary["produced_count"], 2)
        self.assertEqual(result.summary["missing_count"], 2)
        self.assertEqual(result.summary["policy_violation_count"], 1)

    def test_artifact_result_collector_ignores_existing_outputs_when_gateway_failed(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            root = Path(tempdir)
            project_path = root / "project"
            docs_path = root / "docs" / "demo" / "requirement-confirmation.md"
            docs_path.parent.mkdir(parents=True)
            docs_path.write_text("old flow artifact", encoding="utf-8")
            packet = packet_fixture(project_path)
            packet["outputs_to_produce"] = [
                {"artifact_id": "requirement_confirmation_checklist", "path": str(docs_path), "review_required": True},
            ]

            result = artifact_result.ArtifactResultCollector(root_dir=root).collect(
                packet=packet,
                packet_path=root / "runs" / "run_demo" / "packets" / "0001-execution-packet.json",
                gateway_session_id="session-demo",
                status="failed",
            )
            candidates = event_candidate.EventCandidateBuilder().build(
                packet=packet,
                gateway_result=result,
                gateway_result_path=root / "gateway-result.json",
            )

        self.assertEqual(result.summary["produced_count"], 0)
        self.assertEqual(result.summary["missing_count"], 1)
        self.assertFalse(result.outputs[0].produced)
        self.assertIn("existing_output_ignored_because_gateway_not_completed", result.outputs[0].notes)
        self.assertEqual(candidates.summary["candidate_count"], 0)
        self.assertEqual(candidates.skipped[0].reason, "not_produced")

    def test_execution_evidence_records_missing_git_repository(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            root = Path(tempdir)
            project_path = root / "project"
            project_path.mkdir(parents=True)
            packet = packet_fixture(project_path)

            evidence = artifact_result.collect_execution_evidence(packet, final_reply="未运行测试。")
            markdown = "\n".join(artifact_result.render_execution_evidence_markdown(evidence))

        self.assertEqual(evidence["status"], "no_git_repository")
        self.assertEqual(evidence["verification"]["status"], "reported_not_run")
        self.assertIn("证据缺失", markdown)
        self.assertIn("未运行测试", markdown)

    def test_execution_evidence_records_git_changed_files_and_diff_stat(self) -> None:
        if shutil.which("git") is None:
            self.skipTest("git is not available")
        with tempfile.TemporaryDirectory() as tempdir:
            root = Path(tempdir)
            project_path = root / "project"
            project_path.mkdir(parents=True)
            subprocess.run(["git", "init"], cwd=project_path, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            source_path = project_path / "src" / "main.py"
            source_path.parent.mkdir()
            source_path.write_text("print('hello')\n", encoding="utf-8")
            subprocess.run(["git", "add", "src/main.py"], cwd=project_path, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            packet = packet_fixture(project_path)

            evidence = artifact_result.collect_execution_evidence(
                packet,
                final_reply="验证命令：python -m pytest tests\n结果：测试通过。",
            )
            markdown = "\n".join(artifact_result.render_execution_evidence_markdown(evidence))

        self.assertEqual(evidence["status"], "collected")
        self.assertEqual(evidence["changed_files"][0]["path"], "src/main.py")
        self.assertIn("src/main.py", evidence["git"]["cached_diff_stat"])
        self.assertIn("python -m pytest tests", evidence["verification"]["commands"])
        self.assertIn("src/main.py", markdown)
        self.assertIn("测试通过", markdown)

    def test_event_candidate_builder_generates_only_safe_produced_events(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            root = Path(tempdir)
            project_path = root / "project"
            allowed_dir = project_path / "spikes"
            allowed_dir.mkdir(parents=True)
            present_path = allowed_dir / "done.md"
            present_path.write_text("done", encoding="utf-8")
            missing_path = allowed_dir / "missing.md"
            outside_path = root / "outside.md"
            outside_path.write_text("outside", encoding="utf-8")
            packet = packet_fixture(project_path)
            packet["outputs_to_produce"] = []
            add_output(packet, present_path, artifact_id="present")
            packet["outputs_to_produce"].append(
                {
                    "artifact_id": "missing",
                    "path": str(missing_path),
                    "review_required": True,
                    "state_event_on_draft": {
                        "schema_version": "1.0",
                        "event_type": "artifact_status_changed",
                        "actor": "ai",
                        "artifact_id": "missing",
                        "artifact_status": "draft",
                    },
                }
            )
            packet["outputs_to_produce"].append(
                {
                    "artifact_id": "outside",
                    "path": str(outside_path),
                    "review_required": True,
                    "state_event_on_draft": {
                        "schema_version": "1.0",
                        "event_type": "artifact_status_changed",
                        "actor": "ai",
                        "artifact_id": "outside",
                        "artifact_status": "draft",
                    },
                }
            )
            result = artifact_result.ArtifactResultCollector(root_dir=root).collect(
                packet=packet,
                packet_path=root / "runs" / "run_demo" / "packets" / "0001-execution-packet.json",
                gateway_session_id="session-demo",
                status="completed",
            )
            candidates = event_candidate.EventCandidateBuilder().build(
                packet=packet,
                gateway_result=result,
                gateway_result_path=root / "gateway-result.json",
            )

        self.assertEqual(candidates.summary["candidate_count"], 1)
        self.assertEqual(candidates.summary["skipped_count"], 2)
        self.assertEqual(candidates.candidates[0].artifact_id, "present")
        self.assertEqual(candidates.candidates[0].event["path"], str(present_path))
        self.assertEqual(candidates.candidates[0].event["artifact_status"], "draft")
        self.assertEqual({item.artifact_id: item.reason for item in candidates.skipped}, {
            "missing": "not_produced",
            "outside": "policy_violation",
        })

    def test_gateway_writes_runtime_logs_with_mock_pi(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            root = Path(tempdir)
            project_path = root / "project"
            (project_path / "spikes").mkdir(parents=True)
            run_dir = root / "runs" / "run_demo"
            required_path = project_path / "execution-todo.md"
            required_path.write_text("gateway required context\n", encoding="utf-8")
            packet = packet_fixture(project_path)
            add_required_context(packet, required_path)
            write_packet(run_dir, 1, packet)
            mock_pi = root / "mock_pi_normal.py"
            write_mock_pi(mock_pi, mode="normal")

            args = gateway_spike.build_parser().parse_args(
                [
                    "--root",
                    str(root),
                    "--run-id",
                    "run_demo",
                    "--pi-program",
                    sys.executable,
                    "--pi-arg=-u",
                    "--pi-arg",
                    str(mock_pi),
                    "--provider",
                    "openai",
                    "--model",
                    "gpt-5.4",
                    "--no-session",
                ]
            )
            result = gateway_spike.run_gateway(args)

            runtime_dir = Path(result["runtime_dir"])
            metadata = json.loads((runtime_dir / "session-metadata.json").read_text(encoding="utf-8"))
            events = (runtime_dir / "runtime-events.jsonl").read_text(encoding="utf-8").strip().splitlines()
            gateway_result_json_exists = Path(metadata["gateway_result_json"]).exists()
            gateway_result_markdown_exists = Path(metadata["gateway_result_markdown"]).exists()

        self.assertEqual(result["status"], "completed")
        self.assertIn("/artifacts/pi-agent-gateway/", result["runtime_dir"])
        self.assertGreaterEqual(len(events), 2)
        self.assertEqual(metadata["run_id"], "run_demo")
        self.assertFalse(metadata.get("abort_requested", False))
        self.assertIn("openai/gpt-5.4", metadata["available_model_refs"])
        self.assertEqual(metadata["materialized_context"]["required_loaded_count"], 1)
        self.assertEqual(metadata["materialized_context"]["required"][0]["artifact_id"], "execution_todo")
        self.assertEqual(metadata["artifact_result_summary"]["output_count"], 0)
        self.assertEqual(metadata["event_candidate_summary"]["candidate_count"], 0)
        self.assertTrue(gateway_result_json_exists)
        self.assertTrue(gateway_result_markdown_exists)
        self.assertEqual(metadata["runtime_event_schema_version"], "1.0")
        self.assertEqual(metadata["event_count"], len(events))

        event_payloads = [json.loads(line) for line in events]
        self.assertEqual([item["sequence"] for item in event_payloads], list(range(1, len(event_payloads) + 1)))
        self.assertTrue(all(item["schema_version"] == "1.0" for item in event_payloads))
        self.assertTrue(all(item["stream"] == "runtime" for item in event_payloads))
        self.assertTrue(all(item["gateway_session_id"] == metadata["gateway_session_id"] for item in event_payloads))
        self.assertTrue(all(item["kind"] in {"response", "text", "tool", "stderr", "lifecycle"} for item in event_payloads))
        self.assertTrue(all(item["pi_session_id"] == "mock-session" for item in event_payloads))
        self.assertIn("response", {item["kind"] for item in event_payloads})
        self.assertIn("text", {item["kind"] for item in event_payloads})

    def test_gateway_writes_reviewable_result_artifact_for_declared_output(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            root = Path(tempdir)
            project_path = root / "project"
            output_dir = project_path / "spikes"
            output_dir.mkdir(parents=True)
            output_path = output_dir / "execution-todo.md"
            output_path.write_text("produced output\n", encoding="utf-8")
            run_dir = root / "runs" / "run_demo"
            packet = packet_fixture(project_path)
            add_output(packet, output_path)
            write_packet(run_dir, 1, packet)
            mock_pi = root / "mock_pi_normal.py"
            write_mock_pi(mock_pi, mode="normal")

            result = gateway_runner.GatewayRunner().run(
                gateway_runner.GatewayRunConfig(
                    root_dir=root,
                    run_id="run_demo",
                    pi_program=sys.executable,
                    pi_args=("-u", str(mock_pi)),
                    provider="openai",
                    model="gpt-5.4",
                    no_session=True,
                )
            )
            runtime_dir = Path(result["runtime_dir"])
            metadata = json.loads((runtime_dir / "session-metadata.json").read_text(encoding="utf-8"))
            gateway_result = json.loads((runtime_dir / "gateway-result.json").read_text(encoding="utf-8"))
            gateway_result_md = (runtime_dir / "gateway-result.md").read_text(encoding="utf-8")
            event_candidates = json.loads((runtime_dir / "gateway-event-candidates.json").read_text(encoding="utf-8"))
            event_candidates_md = (runtime_dir / "gateway-event-candidates.md").read_text(encoding="utf-8")

        self.assertEqual(metadata["artifact_result_summary"]["output_count"], 1)
        self.assertEqual(metadata["artifact_result_summary"]["produced_count"], 1)
        self.assertEqual(metadata["event_candidate_summary"]["candidate_count"], 1)
        self.assertEqual(gateway_result["summary"]["review_required_count"], 1)
        self.assertTrue(gateway_result["outputs"][0]["produced"])
        self.assertEqual(gateway_result["outputs"][0]["declared_paths"][0]["path"], str(output_path))
        self.assertIn("execution_todo", gateway_result_md)
        self.assertEqual(event_candidates["candidates"][0]["event"]["path"], str(output_path))
        self.assertEqual(event_candidates["candidates"][0]["event"]["event_type"], "artifact_status_changed")
        self.assertIn("candidate-0001-execution_todo", event_candidates_md)

    def test_gateway_output_candidate_apply_e2e_with_mock_producer(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            root = Path(tempdir)
            project_path = root / "project"
            output_dir = project_path / "spikes"
            output_dir.mkdir(parents=True)
            output_path = output_dir / "execution-todo.md"
            run_dir = root / "runs" / "run_demo"
            run_dir.mkdir(parents=True)
            (run_dir / "run-state.json").write_text(
                json.dumps(minimal_run_state(), ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            packet = packet_fixture(project_path)
            add_output(packet, output_path, artifact_id="implementation_result")
            write_packet(run_dir, 1, packet)
            mock_pi = root / "mock_pi_producer.py"
            write_mock_pi_producer(mock_pi, output_path)

            result = gateway_runner.GatewayRunner().run(
                gateway_runner.GatewayRunConfig(
                    root_dir=root,
                    run_id="run_demo",
                    pi_program=sys.executable,
                    pi_args=("-u", str(mock_pi)),
                    provider="openai",
                    model="gpt-5.4",
                    no_session=True,
                )
            )
            runtime_dir = Path(result["runtime_dir"])
            candidate_path = runtime_dir / "gateway-event-candidates.json"
            dry_run = workflow_actions.apply_gateway_candidate(candidate_path=candidate_path)
            applied = workflow_actions.apply_gateway_candidate(candidate_path=candidate_path, apply=True)
            updated_state = json.loads((run_dir / "run-state.json").read_text(encoding="utf-8"))
            event_path = Path(applied["event_path"])
            output_path_exists = output_path.exists()
            event_path_exists = event_path.exists()
            validate_result = workflow_actions.validate_run_dir(run_dir=run_dir)

        self.assertEqual(result["status"], "completed")
        self.assertTrue(output_path_exists)
        self.assertEqual(dry_run["status"], "dry_run")
        self.assertEqual(applied["status"], "applied")
        self.assertTrue(event_path_exists)
        self.assertEqual(updated_state["status"], "in_progress")
        self.assertEqual(updated_state["artifacts"][0]["artifact_id"], "implementation_result")
        self.assertEqual(updated_state["artifacts"][0]["status"], "draft")
        self.assertEqual(updated_state["artifacts"][0]["path"], str(output_path))
        self.assertEqual(updated_state["human_gates"], [])
        self.assertEqual(validate_result["validation"]["summary"]["error_count"], 0)

    def test_gateway_materializes_implementation_result_from_final_reply(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            root = Path(tempdir)
            project_path = root / "project"
            project_path.mkdir(parents=True)
            output_path = root / "docs" / "demo" / "implementation-result.md"
            quick_output_path = root / "docs" / "demo" / "quick-deploy-guide.md"
            run_dir = root / "runs" / "run_demo"
            run_dir.mkdir(parents=True)
            packet = packet_fixture(project_path)
            add_output(packet, output_path, artifact_id="implementation_result")
            implementation_output = packet["outputs_to_produce"][0]
            add_output(packet, quick_output_path, artifact_id="quick_deploy_guide")
            packet["outputs_to_produce"].insert(0, implementation_output)
            for output in packet["outputs_to_produce"]:
                output["review_required"] = False
                output["status_on_produce"] = "done"
                output["state_event_on_draft"]["artifact_status"] = "done"
                output["state_event_on_draft"]["produced_by"] = "stage.execution"
            write_packet(run_dir, 1, packet)
            mock_pi = root / "mock_pi_normal.py"
            write_mock_pi(mock_pi, mode="normal")

            result = gateway_runner.GatewayRunner().run(
                gateway_runner.GatewayRunConfig(
                    root_dir=root,
                    run_id="run_demo",
                    pi_program=sys.executable,
                    pi_args=("-u", str(mock_pi)),
                    provider="openai",
                    model="gpt-5.4",
                    no_session=True,
                )
            )
            runtime_dir = Path(result["runtime_dir"])
            metadata = json.loads((runtime_dir / "session-metadata.json").read_text(encoding="utf-8"))
            gateway_result = json.loads((runtime_dir / "gateway-result.json").read_text(encoding="utf-8"))
            event_candidates = json.loads((runtime_dir / "gateway-event-candidates.json").read_text(encoding="utf-8"))
            implementation_result = output_path.read_text(encoding="utf-8")
            quick_deploy_guide = quick_output_path.read_text(encoding="utf-8")

        self.assertEqual(metadata["artifact_result_summary"]["produced_count"], 2)
        self.assertEqual(metadata["event_candidate_summary"]["candidate_count"], 2)
        self.assertEqual(metadata["materialized_output_paths"], [str(output_path), str(quick_output_path)])
        self.assertTrue(gateway_result["outputs"][0]["produced"])
        self.assertEqual(gateway_result["outputs"][0]["artifact_id"], "implementation_result")
        self.assertTrue(gateway_result["outputs"][1]["produced"])
        self.assertEqual(gateway_result["outputs"][1]["artifact_id"], "quick_deploy_guide")
        self.assertEqual(gateway_result["execution_evidence"]["status"], "no_git_repository")
        self.assertEqual(gateway_result["summary"]["execution_evidence_status"], "no_git_repository")
        self.assertEqual(event_candidates["candidates"][0]["event"]["artifact_status"], "done")
        self.assertEqual(event_candidates["candidates"][0]["event"]["path"], str(output_path))
        self.assertIn("可验证证据", implementation_result)
        self.assertIn("证据缺失", implementation_result)
        self.assertIn("hello from mock", implementation_result)
        self.assertIn("快速部署文档", quick_deploy_guide)
        self.assertIn("本轮运行服务", quick_deploy_guide)
        self.assertIn("hello from mock", quick_deploy_guide)

    def test_implementation_result_ignores_prompt_context_snapshots(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            root = Path(tempdir)
            session_dir = root / "session"
            session_dir.mkdir()
            runtime_events_path = session_dir / "runtime-events.jsonl"
            events = [
                {
                    "raw": {
                        "message": {
                            "role": "user",
                            "content": [
                                {
                                    "type": "text",
                                    "text": "Packet Context\n\n" + ("required context " * 200),
                                }
                            ],
                        }
                    }
                },
                {
                    "raw": {
                        "assistantMessageEvent": {
                            "type": "text_delta",
                            "delta": "已完成实现。",
                            "partial": {
                                "role": "assistant",
                                "content": [{"type": "text", "text": "已完成实现。"}],
                            },
                        }
                    }
                },
                {
                    "raw": {
                        "assistantMessageEvent": {
                            "type": "text_delta",
                            "delta": "\n\n修改文件\n- `src/main.js`",
                            "partial": {
                                "role": "assistant",
                                "content": [
                                    {
                                        "type": "text",
                                        "text": "已完成实现。\n\n修改文件\n- `src/main.js`",
                                    }
                                ],
                            },
                        }
                    }
                },
            ]
            runtime_events_path.write_text(
                "\n".join(json.dumps(event, ensure_ascii=False) for event in events) + "\n",
                encoding="utf-8",
            )

            final_reply = artifact_result.ArtifactResultCollector(root_dir=root)._final_assistant_text(runtime_events_path)

        self.assertIn("已完成实现", final_reply)
        self.assertIn("src/main.js", final_reply)
        self.assertNotIn("Packet Context", final_reply)

    def test_runtime_event_sink_normalizes_unknown_kind(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            sink = gateway_runner.RuntimeEventSink.create_for_run(
                Path(tempdir),
                metadata={"run_id": "run_demo", "pi_session_id": "pi-demo"},
            )
            sink.append("stdout_text", {"line": "plain output"})
            sink.finalize(status="completed")

            metadata = json.loads((sink.session_dir / "session-metadata.json").read_text(encoding="utf-8"))
            events = (sink.session_dir / "runtime-events.jsonl").read_text(encoding="utf-8").strip().splitlines()
            event = json.loads(events[0])

        self.assertEqual(metadata["event_count"], 1)
        self.assertEqual(event["schema_version"], "1.0")
        self.assertEqual(event["sequence"], 1)
        self.assertEqual(event["kind"], "lifecycle")
        self.assertEqual(event["source_kind"], "stdout_text")
        self.assertEqual(event["pi_session_id"], "pi-demo")

    def test_gateway_records_stderr_event_with_schema(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            root = Path(tempdir)
            project_path = root / "project"
            (project_path / "spikes").mkdir(parents=True)
            run_dir = root / "runs" / "run_demo"
            write_packet(run_dir, 1, packet_fixture(project_path))
            mock_pi = root / "mock_pi_stderr.py"
            write_mock_pi(mock_pi, mode="stderr")

            result = gateway_runner.GatewayRunner().run(
                gateway_runner.GatewayRunConfig(
                    root_dir=root,
                    run_id="run_demo",
                    pi_program=sys.executable,
                    pi_args=("-u", str(mock_pi)),
                    provider="openai",
                    model="gpt-5.4",
                    no_session=True,
                )
            )

            runtime_dir = Path(result["runtime_dir"])
            events = (runtime_dir / "runtime-events.jsonl").read_text(encoding="utf-8").strip().splitlines()
            event_payloads = [json.loads(line) for line in events]

        stderr_events = [item for item in event_payloads if item["kind"] == "stderr"]
        self.assertEqual(len(stderr_events), 1)
        self.assertEqual(stderr_events[0]["schema_version"], "1.0")
        self.assertEqual(stderr_events[0]["raw"]["line"], "mock warning")

    def test_gateway_runner_accepts_config_directly(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            root = Path(tempdir)
            project_path = root / "project"
            (project_path / "spikes").mkdir(parents=True)
            run_dir = root / "runs" / "run_demo"
            write_packet(run_dir, 1, packet_fixture(project_path))
            mock_pi = root / "mock_pi_normal.py"
            write_mock_pi(mock_pi, mode="normal")

            result = gateway_runner.GatewayRunner().run(
                gateway_runner.GatewayRunConfig(
                    root_dir=root,
                    run_id="run_demo",
                    pi_program=sys.executable,
                    pi_args=("-u", str(mock_pi)),
                    provider="openai",
                    model="gpt-5.4",
                    no_session=True,
                )
            )

        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["final_state"]["sessionId"], "mock-session")

    def test_gateway_account_dir_is_forwarded_to_pi(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            root = Path(tempdir)
            project_path = root / "project"
            (project_path / "spikes").mkdir(parents=True)
            run_dir = root / "runs" / "run_demo"
            write_packet(run_dir, 1, packet_fixture(project_path))
            mock_pi = root / "mock_pi_normal.py"
            write_mock_pi(mock_pi, mode="normal")
            account_dir = root / "agent-codex-a"
            account_dir.mkdir()

            args = gateway_spike.build_parser().parse_args(
                [
                    "--root",
                    str(root),
                    "--run-id",
                    "run_demo",
                    "--pi-program",
                    sys.executable,
                    "--pi-arg=-u",
                    "--pi-arg",
                    str(mock_pi),
                    "--provider",
                    "openai",
                    "--model",
                    "gpt-5.4",
                    "--account",
                    "a",
                    "--account-dir",
                    str(account_dir),
                    "--no-session",
                ]
            )
            result = gateway_spike.run_gateway(args)

            runtime_dir = Path(result["runtime_dir"])
            metadata = json.loads((runtime_dir / "session-metadata.json").read_text(encoding="utf-8"))

        self.assertEqual(result["final_state"]["agentDir"], str(account_dir))
        self.assertEqual(metadata["pi_account"], "a")
        self.assertEqual(metadata["pi_account_dir"], str(account_dir))

    def test_gateway_maps_arbitrary_account_name(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            home_dir = Path(tempdir)
            account_dir = home_dir / ".pi" / "agent-codex-c"
            account_dir.mkdir(parents=True)

            with mock.patch.object(gateway_runner.Path, "home", return_value=home_dir):
                account_name, resolved_account_dir = gateway_runner.resolve_account_dir("c", None)

        self.assertEqual(account_name, "c")
        self.assertEqual(resolved_account_dir, account_dir.resolve())

    def test_gateway_rejects_invalid_account_name(self) -> None:
        with self.assertRaises(gateway_runner.GatewayRunnerError):
            gateway_runner.resolve_account_dir("../c", None)

    def test_dev_shelf_gateway_defaults_to_path_pi_entry(self) -> None:
        script = load_dev_shelf_gateway_module()

        args = script.build_parser().parse_args(["--run-id", "run_demo", "--account", "c"])
        config = script.config_from_args(args)

        self.assertEqual(config.root_dir, ROOT)
        self.assertEqual(config.run_id, "run_demo")
        self.assertEqual(config.account, "c")
        self.assertEqual(config.provider, "openai-codex")
        self.assertEqual(config.model, "gpt-5.4")
        self.assertEqual(config.pi_program, "pi")
        self.assertEqual(config.required_context_max_chars_per_item, 20_000)
        self.assertEqual(config.pi_args, ())

    def test_dev_shelf_gateway_uses_node_entry_when_pi_cli_is_explicit(self) -> None:
        script = load_dev_shelf_gateway_module()

        args = script.build_parser().parse_args(
            ["--run-id", "run_demo", "--pi-cli", "/tmp/pi-cli.js", "--pi-arg=--offline"]
        )
        config = script.config_from_args(args)

        self.assertEqual(config.pi_program, "node")
        self.assertEqual(config.pi_args, ("/tmp/pi-cli.js", "--offline"))

    def test_dev_shelf_gateway_custom_pi_program_does_not_inject_default_cli(self) -> None:
        script = load_dev_shelf_gateway_module()

        args = script.build_parser().parse_args(
            [
                "--run-id",
                "run_demo",
                "--pi-program",
                sys.executable,
                "--pi-arg=-u",
                "--pi-arg",
                "/tmp/mock_pi.py",
            ]
        )
        config = script.config_from_args(args)

        self.assertEqual(config.pi_program, sys.executable)
        self.assertEqual(config.pi_args, ("-u", "/tmp/mock_pi.py"))

    def test_dev_shelf_gateway_main_runs_with_mock_pi(self) -> None:
        script = load_dev_shelf_gateway_module()
        with tempfile.TemporaryDirectory() as tempdir:
            root = Path(tempdir)
            project_path = root / "project"
            (project_path / "spikes").mkdir(parents=True)
            run_dir = root / "runs" / "run_demo"
            write_packet(run_dir, 1, packet_fixture(project_path))
            mock_pi = root / "mock_pi_normal.py"
            write_mock_pi(mock_pi, mode="normal")
            stdout = io.StringIO()

            with redirect_stdout(stdout):
                exit_code = script.main(
                    [
                        "--run-id",
                        "run_demo",
                        "--root",
                        str(root),
                        "--pi-program",
                        sys.executable,
                        "--pi-arg=-u",
                        "--pi-arg",
                        str(mock_pi),
                        "--provider",
                        "openai",
                        "--model",
                        "gpt-5.4",
                        "--no-session",
                    ]
                )
            result = json.loads(stdout.getvalue())

        self.assertEqual(exit_code, 0)
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["final_state"]["sessionId"], "mock-session")

    def test_dev_shelf_gateway_status_reports_latest_session(self) -> None:
        gateway_script = load_dev_shelf_gateway_module()
        status_script = load_gateway_status_module()
        events_script = load_gateway_events_module()
        with tempfile.TemporaryDirectory() as tempdir:
            root = Path(tempdir)
            project_path = root / "project"
            (project_path / "spikes").mkdir(parents=True)
            run_dir = root / "runs" / "run_demo"
            write_packet(run_dir, 1, packet_fixture(project_path))
            mock_pi = root / "mock_pi_normal.py"
            write_mock_pi(mock_pi, mode="normal")

            with redirect_stdout(io.StringIO()):
                gateway_exit_code = gateway_script.main(
                    [
                        "--run-id",
                        "run_demo",
                        "--root",
                        str(root),
                        "--pi-program",
                        sys.executable,
                        "--pi-arg=-u",
                        "--pi-arg",
                        str(mock_pi),
                        "--provider",
                        "openai",
                        "--model",
                        "gpt-5.4",
                        "--no-session",
                    ]
                )
            stdout = io.StringIO()
            with redirect_stdout(stdout):
                status_exit_code = status_script.main(
                    ["--run-id", "run_demo", "--root", str(root), "--latest", "--pretty"]
                )
            status = json.loads(stdout.getvalue())
            module_status = gateway_session_api.get_gateway_session_status(
                root_dir=root,
                run_id="run_demo",
            )
            runtime_page = gateway_session_api.read_gateway_session_events(
                root_dir=root,
                run_id="run_demo",
                cursor=0,
                limit=1,
            )
            stdout = io.StringIO()
            with redirect_stdout(stdout):
                events_exit_code = events_script.main(
                    ["--run-id", "run_demo", "--root", str(root), "--cursor", "0", "--limit", "1", "--pretty"]
                )
            cli_events = json.loads(stdout.getvalue())

        self.assertEqual(gateway_exit_code, 0)
        self.assertEqual(status_exit_code, 0)
        self.assertEqual(events_exit_code, 0)
        self.assertEqual(status["schema_version"], "1.0")
        self.assertEqual(status["run_id"], "run_demo")
        self.assertEqual(status["status"], "completed")
        self.assertEqual(module_status["gateway_session_id"], status["gateway_session_id"])
        self.assertEqual(status["provider"], "openai")
        self.assertEqual(status["model"], "gpt-5.4")
        self.assertEqual(status["pi_session_id"], "mock-session")
        self.assertGreaterEqual(status["event_count"], 2)
        self.assertIsNotNone(status["runtime_events_path"])
        self.assertIsNotNone(status["gateway_result_json"])
        self.assertIsNotNone(status["gateway_event_candidates_json"])
        self.assertEqual(status["artifact_result_summary"]["output_count"], 0)
        self.assertEqual(status["event_candidate_summary"]["candidate_count"], 0)
        self.assertEqual(runtime_page["event_count"], 1)
        self.assertEqual(runtime_page["next_cursor"], 1)
        self.assertTrue(runtime_page["has_more"])
        self.assertEqual(cli_events["event_count"], 1)
        self.assertEqual(cli_events["events"][0]["sequence"], 1)

    def test_gateway_can_abort_mock_stream(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            root = Path(tempdir)
            project_path = root / "project"
            (project_path / "spikes").mkdir(parents=True)
            run_dir = root / "runs" / "run_demo"
            write_packet(run_dir, 1, packet_fixture(project_path))
            mock_pi = root / "mock_pi_abort.py"
            write_mock_pi(mock_pi, mode="abort")

            args = gateway_spike.build_parser().parse_args(
                [
                    "--root",
                    str(root),
                    "--run-id",
                    "run_demo",
                    "--pi-program",
                    sys.executable,
                    "--pi-arg=-u",
                    "--pi-arg",
                    str(mock_pi),
                    "--provider",
                    "openai",
                    "--model",
                    "gpt-5.4",
                    "--no-session",
                    "--abort-after-seconds",
                    "0.2",
                    "--poll-interval-seconds",
                    "0.05",
                ]
            )
            result = gateway_spike.run_gateway(args)

            runtime_dir = Path(result["runtime_dir"])
            metadata = json.loads((runtime_dir / "session-metadata.json").read_text(encoding="utf-8"))
            events = (runtime_dir / "runtime-events.jsonl").read_text(encoding="utf-8").strip().splitlines()
            event_payloads = [json.loads(line) for line in events]
            gateway_result = json.loads((runtime_dir / "gateway-result.json").read_text(encoding="utf-8"))

        self.assertTrue(result["abort_requested"])
        self.assertTrue(metadata["abort_requested"])
        self.assertEqual(gateway_result["status"], "completed")
        self.assertEqual(metadata["event_count"], len(event_payloads))
        self.assertEqual([item["sequence"] for item in event_payloads], list(range(1, len(event_payloads) + 1)))
        self.assertTrue(all(item["schema_version"] == "1.0" for item in event_payloads))


if __name__ == "__main__":
    unittest.main()
