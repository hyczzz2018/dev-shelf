from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import dev_shelf_manifest_executor as executor  # noqa: E402
import dev_shelf_run_files as run_files  # noqa: E402
import dev_shelf_runner as runner  # noqa: E402


WAIT_SCRIPT = SCRIPTS_DIR / "dev_shelf_wait_for_confirmation.py"
RESUME_SCRIPT = SCRIPTS_DIR / "dev_shelf_resume_run.py"
RUNNER_SCRIPT = SCRIPTS_DIR / "dev_shelf_runner.py"
EMIT_EVENT_SCRIPT = SCRIPTS_DIR / "dev_shelf_emit_event.py"
MANIFESTS_DIR = ROOT / "schemas" / "manifests"


def build_waiting_run_state(run_id: str) -> dict:
    return {
        "schema_version": "1.0",
        "run_id": run_id,
        "project_name": "wait-demo",
        "request_summary": "验证人工确认后终端自动继续。",
        "task_type": "feature",
        "task_type_status": "confirmed",
        "suggested_task_type": "feature",
        "task_type_description": "适合在现有项目中新增能力、扩展流程或补齐一段功能链路。",
        "project_context": "new_project",
        "requires_existing_project_analysis": False,
        "mode": "lite",
        "current_stage": "spec_confirmation",
        "status": "awaiting_human",
        "selected_units": [
            "template.spec",
            "template.reuse-decision",
        ],
        "confirmed_items": [
            {
                "id": "task_type_classification",
                "text": "任务类型已确认为 `feature`。",
                "status": "confirmed",
                "confirmed_by": "human",
            }
        ],
        "unresolved_items": [],
        "reuse_candidates": [],
        "artifacts": [
            {
                "artifact_id": "requirement_confirmation_checklist",
                "title": "需求确认清单",
                "status": "approved",
                "path": "docs/demo/requirement-confirmation.md",
                "produced_by": "template.requirement-confirmation-checklist",
                "updated_at": "2026-04-21T02:00:00Z",
            },
            {
                "artifact_id": "spec",
                "title": "项目 spec",
                "status": "in_review",
                "path": "docs/demo/spec.md",
                "produced_by": "template.spec",
                "updated_at": "2026-04-21T02:01:00Z",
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
        ],
        "human_gates": [
            {
                "gate_id": "spec_approval",
                "label": "spec 人工确认",
                "required_for_stage": "reuse_decision",
                "status": "pending",
                "owner": "developer",
            }
        ],
        "next_allowed": [],
        "metrics": {
            "requirement_rounds": 1,
            "spec_revisions": 0,
            "todo_revisions": 0,
            "reuse_hit_count": 0,
        },
        "history": [
            {
                "from_stage": "spec_drafting",
                "to_stage": "spec_confirmation",
                "action": "emit_artifact",
                "actor": "ai",
                "reason": "spec 初稿已生成，等待人工确认。",
                "at": "2026-04-21T02:01:00Z",
            }
        ],
    }


class WaitForConfirmationTests(unittest.TestCase):
    def make_run(self) -> tuple[tempfile.TemporaryDirectory[str], Path, Path]:
        tempdir = tempfile.TemporaryDirectory()
        root = Path(tempdir.name)
        run_dir = root / "runs" / "run_wait_demo"
        run_dir.mkdir(parents=True, exist_ok=True)
        run_files.ensure_run_subdirs(run_dir)
        run_state_path = run_dir / "run-state.json"
        run_state = build_waiting_run_state("run_wait_demo")
        run_state_path.write_text(json.dumps(run_state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        cycle = runner.build_cycle_result(run_state, MANIFESTS_DIR, applied_events=[])
        run_files.write_packet_pair(
            run_dir,
            cycle["execution_packet"],
            markdown_renderer=executor.markdown_packet,
            pretty=True,
        )
        return tempdir, run_dir, run_state_path

    def run_emit_approval(self, run_state_path: Path) -> None:
        completed = subprocess.run(
            [
                sys.executable,
                str(EMIT_EVENT_SCRIPT),
                "artifact",
                "--run-state",
                str(run_state_path),
                "--actor",
                "human",
                "--artifact-id",
                "spec",
                "--artifact-status",
                "approved",
                "--note",
                "spec 已人工确认通过。",
                "--apply",
                "--pretty",
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr or completed.stdout)

    def test_reuses_packet_written_by_external_confirmation_chain(self) -> None:
        tempdir, run_dir, run_state_path = self.make_run()
        self.addCleanup(tempdir.cleanup)

        process = subprocess.Popen(
            [
                sys.executable,
                str(WAIT_SCRIPT),
                "--run-state",
                str(run_state_path),
                "--manifests-dir",
                str(MANIFESTS_DIR),
                "--poll-interval",
                "0.05",
                "--settle-seconds",
                "0.2",
                "--timeout",
                "5",
                "--pretty",
            ],
            cwd=ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )

        time.sleep(0.2)
        self.run_emit_approval(run_state_path)
        packet_write = subprocess.run(
            [
                sys.executable,
                str(RUNNER_SCRIPT),
                "--run-state",
                str(run_state_path),
                "--manifests-dir",
                str(MANIFESTS_DIR),
                "--write-packet-pair",
                "--pretty",
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(packet_write.returncode, 0, packet_write.stderr or packet_write.stdout)

        stdout, stderr = process.communicate(timeout=5)
        self.assertEqual(process.returncode, 0, stderr)

        payload = json.loads(stdout)
        self.assertEqual(payload["resume_source"], "existing_packet")
        self.assertEqual(payload["packet_sequence"], 2)
        self.assertIn("等待人工确认。", stderr)
        self.assertTrue((run_dir / "packets" / "0002-execution-packet.json").exists())

    def test_generates_packet_when_confirmation_chain_only_updates_state(self) -> None:
        tempdir, run_dir, run_state_path = self.make_run()
        self.addCleanup(tempdir.cleanup)

        process = subprocess.Popen(
            [
                sys.executable,
                str(WAIT_SCRIPT),
                "--run-state",
                str(run_state_path),
                "--manifests-dir",
                str(MANIFESTS_DIR),
                "--poll-interval",
                "0.05",
                "--settle-seconds",
                "0.2",
                "--timeout",
                "5",
                "--pretty",
            ],
            cwd=ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )

        time.sleep(0.2)
        self.run_emit_approval(run_state_path)

        stdout, stderr = process.communicate(timeout=5)
        self.assertEqual(process.returncode, 0, stderr)

        payload = json.loads(stdout)
        self.assertEqual(payload["resume_source"], "generated_packet")
        self.assertEqual(payload["packet_sequence"], 2)
        self.assertIn("等待人工确认。", stderr)
        self.assertTrue((run_dir / "packets" / "0002-execution-packet.json").exists())

    def test_resume_run_uses_run_id_entrypoint(self) -> None:
        tempdir, run_dir, run_state_path = self.make_run()
        self.addCleanup(tempdir.cleanup)

        process = subprocess.Popen(
            [
                sys.executable,
                str(RESUME_SCRIPT),
                "--run-id",
                "run_wait_demo",
                "--dev-shelf-root",
                tempdir.name,
                "--poll-interval",
                "0.05",
                "--settle-seconds",
                "0.2",
                "--timeout",
                "5",
                "--pretty",
            ],
            cwd=ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )

        time.sleep(0.2)
        self.run_emit_approval(run_state_path)
        packet_write = subprocess.run(
            [
                sys.executable,
                str(RUNNER_SCRIPT),
                "--run-state",
                str(run_state_path),
                "--manifests-dir",
                str(MANIFESTS_DIR),
                "--write-packet-pair",
                "--pretty",
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(packet_write.returncode, 0, packet_write.stderr or packet_write.stdout)

        stdout, stderr = process.communicate(timeout=5)
        self.assertEqual(process.returncode, 0, stderr)

        payload = json.loads(stdout)
        self.assertEqual(payload["resume_source"], "existing_packet")
        self.assertEqual(payload["packet_sequence"], 2)
        self.assertIn("等待人工确认。", stderr)
        self.assertTrue((run_dir / "packets" / "0002-execution-packet.json").exists())


if __name__ == "__main__":
    unittest.main()
