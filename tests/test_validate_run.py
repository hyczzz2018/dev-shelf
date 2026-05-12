from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from dev_shelf.validate_run import (
    Finding,
    validate_artifacts,
    validate_event_sequence,
    validate_gate_status,
    validate_packet_pairs,
    validate_required_layout,
    validate_run,
    validate_run_state_fields,
)
from dev_shelf._constants import FINAL_ARTIFACT_STATUSES


# ---------------------------------------------------------------------------
# Finding
# ---------------------------------------------------------------------------


class TestFinding:
    def test_as_dict(self):
        finding = Finding(severity="error", check_id="test.check", message="Something is wrong")
        d = finding.as_dict()

        assert d["severity"] == "error"
        assert d["check_id"] == "test.check"
        assert d["message"] == "Something is wrong"
        assert "path" not in d

    def test_as_dict_with_path(self):
        finding = Finding(
            severity="warning",
            check_id="test.path",
            message="Path missing",
            path="/some/path",
        )
        d = finding.as_dict()

        assert d["path"] == "/some/path"

    def test_as_dict_path_none(self):
        finding = Finding(
            severity="error",
            check_id="test.none",
            message="No path",
            path=None,
        )
        d = finding.as_dict()

        assert "path" not in d


# ---------------------------------------------------------------------------
# validate_required_layout
# ---------------------------------------------------------------------------


class TestValidateRequiredLayout:
    def test_missing_dir(self):
        findings: list[Finding] = []
        run_dir = Path("/nonexistent/path")
        validate_required_layout(run_dir, findings)

        assert len(findings) > 0
        check_ids = {f.check_id for f in findings}
        assert "run_dir.exists" in check_ids or "run_state.exists" in check_ids

    def test_complete(self, tmp_run_dir):
        (tmp_run_dir / "run-state.json").write_text("{}", encoding="utf-8")
        (tmp_run_dir / "packets" / "0001-test.json").write_text("{}", encoding="utf-8")
        (tmp_run_dir / "events" / "0001-test.json").write_text("{}", encoding="utf-8")

        findings: list[Finding] = []
        run_state_path, packets_dir, events_dir = validate_required_layout(tmp_run_dir, findings)

        assert len(findings) == 0
        assert run_state_path.exists()
        assert packets_dir.exists()
        assert events_dir.exists()


# ---------------------------------------------------------------------------
# validate_run_state_fields
# ---------------------------------------------------------------------------


class TestValidateRunStateFields:
    def test_missing_fields(self):
        findings: list[Finding] = []
        validate_run_state_fields({}, findings)

        assert len(findings) >= 3
        check_ids = {f.check_id for f in findings}
        assert "run_state.current_stage" in check_ids
        assert "run_state.status" in check_ids
        assert "run_state.next_allowed" in check_ids

    def test_complete(self):
        findings: list[Finding] = []
        run_state = {
            "current_stage": "execution",
            "status": "in_progress",
            "next_allowed": ["review"],
        }
        validate_run_state_fields(run_state, findings)

        assert len(findings) == 0


# ---------------------------------------------------------------------------
# validate_packet_pairs
# ---------------------------------------------------------------------------


class TestValidatePacketPairs:
    def test_missing_json_pair(self, tmp_path):
        pdir = tmp_path / "packets"
        pdir.mkdir()
        (pdir / "0001-test.md").write_text("# test", encoding="utf-8")

        findings: list[Finding] = []
        validate_packet_pairs(pdir, findings)

        assert len(findings) >= 1
        check_ids = {f.check_id for f in findings}
        assert "packets.paired" in check_ids

    def test_missing_md_pair(self, tmp_path):
        pdir = tmp_path / "packets"
        pdir.mkdir()
        (pdir / "0001-test.json").write_text("{}", encoding="utf-8")

        findings: list[Finding] = []
        validate_packet_pairs(pdir, findings)

        assert len(findings) >= 1
        check_ids = {f.check_id for f in findings}
        assert "packets.paired" in check_ids

    def test_complete_pair(self, tmp_path):
        pdir = tmp_path / "packets"
        pdir.mkdir()
        (pdir / "0001-test.json").write_text("{}", encoding="utf-8")
        (pdir / "0001-test.md").write_text("# test", encoding="utf-8")

        findings: list[Finding] = []
        validate_packet_pairs(pdir, findings)

        errors = [f for f in findings if f.severity == "error"]
        assert len(errors) == 0


# ---------------------------------------------------------------------------
# validate_event_sequence
# ---------------------------------------------------------------------------


class TestValidateEventSequence:
    def test_gap_in_sequence(self, tmp_path):
        edir = tmp_path / "events"
        edir.mkdir()
        (edir / "0001-first.json").write_text("{}", encoding="utf-8")
        (edir / "0003-third.json").write_text("{}", encoding="utf-8")

        findings: list[Finding] = []
        validate_event_sequence(edir, findings)

        assert len(findings) >= 1
        check_ids = {f.check_id for f in findings}
        assert "events.sequence_contiguous" in check_ids

    def test_continuous_sequence(self, tmp_path):
        edir = tmp_path / "events"
        edir.mkdir()
        (edir / "0001-first.json").write_text("{}", encoding="utf-8")
        (edir / "0002-second.json").write_text("{}", encoding="utf-8")
        (edir / "0003-third.json").write_text("{}", encoding="utf-8")

        findings: list[Finding] = []
        validate_event_sequence(edir, findings)

        errors = [f for f in findings if f.severity == "error"]
        assert len(errors) == 0

    def test_empty_events_dir(self, tmp_path):
        edir = tmp_path / "events"
        edir.mkdir()

        findings: list[Finding] = []
        validate_event_sequence(edir, findings)

        warnings = [f for f in findings if f.severity == "warning"]
        assert len(warnings) >= 1


# ---------------------------------------------------------------------------
# validate_artifacts
# ---------------------------------------------------------------------------


class TestValidateArtifacts:
    def test_final_no_path(self, tmp_path):
        findings: list[Finding] = []
        run_state: dict[str, Any] = {
            "artifacts": [
                {"artifact_id": "spec", "status": "approved", "path": None},
            ],
        }
        validate_artifacts(tmp_path, run_state, findings)

        assert len(findings) >= 1
        check_ids = {f.check_id for f in findings}
        assert "artifacts.final_path_required" in check_ids

    def test_final_with_path(self, tmp_path):
        findings: list[Finding] = []
        # Use an absolute path so the validator finds the file
        spec_file = tmp_path / "spec.md"
        spec_file.write_text("# spec", encoding="utf-8")
        run_state: dict[str, Any] = {
            "artifacts": [
                {"artifact_id": "spec", "status": "approved", "path": str(spec_file)},
            ],
        }

        validate_artifacts(tmp_path, run_state, findings)

        errors = [f for f in findings if f.severity == "error"]
        assert len(errors) == 0


# ---------------------------------------------------------------------------
# validate_gate_status
# ---------------------------------------------------------------------------


class TestValidateGateStatus:
    def test_pending_gate_not_awaiting(self):
        findings: list[Finding] = []
        run_state: dict[str, Any] = {
            "human_gates": [{"gate_id": "spec_approval", "status": "pending"}],
            "status": "in_progress",
        }
        validate_gate_status(run_state, findings)

        assert len(findings) >= 1
        check_ids = {f.check_id for f in findings}
        assert "human_gates.pending_status" in check_ids

    def test_awaiting_no_pending_gate(self):
        findings: list[Finding] = []
        run_state: dict[str, Any] = {
            "human_gates": [],
            "status": "awaiting_human",
        }
        validate_gate_status(run_state, findings)

        assert len(findings) >= 1
        check_ids = {f.check_id for f in findings}
        assert "human_gates.awaiting_without_pending" in check_ids

    def test_valid_pending_awaiting(self):
        findings: list[Finding] = []
        run_state: dict[str, Any] = {
            "human_gates": [{"gate_id": "spec_approval", "status": "pending"}],
            "status": "awaiting_human",
        }
        validate_gate_status(run_state, findings)

        errors = [f for f in findings if f.severity == "error"]
        assert len(errors) == 0

    def test_no_pending_not_awaiting(self):
        findings: list[Finding] = []
        run_state: dict[str, Any] = {
            "human_gates": [],
            "status": "in_progress",
        }
        validate_gate_status(run_state, findings)

        assert len(findings) == 0


# ---------------------------------------------------------------------------
# validate_run complete
# ---------------------------------------------------------------------------


class TestValidateRun:
    def test_complete_run(self, tmp_run_dir):
        run_state: dict[str, Any] = {
            "current_stage": "execution",
            "status": "in_progress",
            "next_allowed": ["review"],
            "artifacts": [
                {"artifact_id": "spec", "status": "approved", "path": "docs/test/spec.md"},
                {"artifact_id": "execution_todo", "status": "approved", "path": "docs/test/execution-todo.md"},
            ],
            "human_gates": [],
            "workspace": {
                "kind": "new_project",
                "project_path": str(tmp_run_dir / "project"),
                "confirmation_status": "confirmed",
                "allowed_read_paths": [str(tmp_run_dir)],
                "allowed_write_paths": [str(tmp_run_dir)],
            },
        }
        (tmp_run_dir / "run-state.json").write_text(json.dumps(run_state), encoding="utf-8")
        (tmp_run_dir / "packets" / "0001-test.json").write_text("{}", encoding="utf-8")
        (tmp_run_dir / "packets" / "0001-test.md").write_text("# test", encoding="utf-8")
        (tmp_run_dir / "events" / "0001-test.json").write_text("{}", encoding="utf-8")

        report = validate_run(tmp_run_dir)

        assert "status" in report
        assert "summary" in report
        assert "findings" in report

    def test_missing_run_state(self, tmp_run_dir):
        report = validate_run(tmp_run_dir)

        assert report["status"] is not None
