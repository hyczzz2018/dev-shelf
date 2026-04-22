#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any


NUMBERED_FILE_RE = re.compile(r"^(?P<sequence>\d{4})-(?P<slug>[a-z0-9][a-z0-9_-]*)\.(?P<ext>[a-z0-9]+)$")
FINAL_ARTIFACT_STATUSES = {"approved", "done"}


@dataclass
class Finding:
    severity: str
    check_id: str
    message: str
    path: str | None = None

    def as_dict(self) -> dict[str, Any]:
        payload = {
            "severity": self.severity,
            "check_id": self.check_id,
            "message": self.message,
        }
        if self.path:
            payload["path"] = self.path
        return payload


def load_json(path: Path) -> tuple[dict[str, Any] | None, str | None]:
    try:
        with path.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
    except OSError as exc:
        return None, str(exc)
    except json.JSONDecodeError as exc:
        return None, f"{exc.msg} at line {exc.lineno} column {exc.colno}"
    if not isinstance(data, dict):
        return None, "JSON root must be an object"
    return data, None


def parse_numbered_file(path: Path) -> tuple[int, str, str] | None:
    match = NUMBERED_FILE_RE.match(path.name)
    if not match:
        return None
    return int(match.group("sequence")), match.group("slug"), match.group("ext")


def resolve_artifact_path(run_dir: Path, raw_path: str) -> Path:
    path = Path(raw_path)
    if path.is_absolute():
        return path
    if run_dir.parent.name == "runs":
        return run_dir.parent.parent / path
    return Path.cwd() / path


def validate_required_layout(run_dir: Path, findings: list[Finding]) -> tuple[Path, Path, Path]:
    run_state_path = run_dir / "run-state.json"
    packets_dir = run_dir / "packets"
    events_dir = run_dir / "events"

    if not run_dir.exists():
        findings.append(Finding("error", "run_dir.exists", "run directory does not exist", str(run_dir)))
    elif not run_dir.is_dir():
        findings.append(Finding("error", "run_dir.is_dir", "run path is not a directory", str(run_dir)))

    if not run_state_path.exists():
        findings.append(Finding("error", "run_state.exists", "run-state.json is missing", str(run_state_path)))
    if not packets_dir.exists():
        findings.append(Finding("error", "packets.exists", "packets/ directory is missing", str(packets_dir)))
    elif not packets_dir.is_dir():
        findings.append(Finding("error", "packets.is_dir", "packets path is not a directory", str(packets_dir)))
    if not events_dir.exists():
        findings.append(Finding("error", "events.exists", "events/ directory is missing", str(events_dir)))
    elif not events_dir.is_dir():
        findings.append(Finding("error", "events.is_dir", "events path is not a directory", str(events_dir)))

    return run_state_path, packets_dir, events_dir


def validate_packet_pairs(packets_dir: Path, findings: list[Finding]) -> None:
    if not packets_dir.is_dir():
        return

    packet_files = [path for path in packets_dir.iterdir() if path.suffix in {".json", ".md"}]
    if not packet_files:
        findings.append(Finding("error", "packets.not_empty", "packets/ contains no packet .json/.md files", str(packets_dir)))
        return

    by_sequence: dict[int, dict[str, list[Path]]] = {}
    slugs_by_sequence: dict[int, set[str]] = {}
    for path in sorted(packet_files):
        parsed = parse_numbered_file(path)
        if parsed is None:
            findings.append(Finding("error", "packets.numbered_name", "packet file is not numbered as 0001-name.ext", str(path)))
            continue
        sequence, slug, ext = parsed
        if ext not in {"json", "md"}:
            findings.append(Finding("error", "packets.extension", "packet file must be .json or .md", str(path)))
            continue
        by_sequence.setdefault(sequence, {}).setdefault(ext, []).append(path)
        slugs_by_sequence.setdefault(sequence, set()).add(slug)

    for sequence, files_by_ext in sorted(by_sequence.items()):
        for ext in ["json", "md"]:
            files = files_by_ext.get(ext, [])
            if not files:
                findings.append(Finding("error", "packets.paired", f"packet sequence {sequence:04d} is missing .{ext} pair"))
            elif len(files) > 1:
                findings.append(Finding("error", "packets.duplicate_ext", f"packet sequence {sequence:04d} has duplicate .{ext} files"))
        if len(slugs_by_sequence.get(sequence, set())) > 1:
            findings.append(Finding("error", "packets.slug_match", f"packet sequence {sequence:04d} has mismatched json/md slugs"))

    if by_sequence:
        sequences = sorted(by_sequence)
        expected = list(range(1, sequences[-1] + 1))
        if sequences != expected:
            findings.append(Finding("warning", "packets.sequence_gap", "packet numbering has gaps"))


def validate_event_sequence(events_dir: Path, findings: list[Finding]) -> None:
    if not events_dir.is_dir():
        return

    event_files = [path for path in events_dir.iterdir() if path.suffix == ".json"]
    if not event_files:
        findings.append(Finding("warning", "events.not_empty", "events/ contains no event files", str(events_dir)))
        return

    by_sequence: dict[int, list[Path]] = {}
    for path in sorted(event_files):
        parsed = parse_numbered_file(path)
        if parsed is None:
            findings.append(Finding("error", "events.numbered_name", "event file is not numbered as 0001-name.json", str(path)))
            continue
        sequence, _slug, ext = parsed
        if ext != "json":
            findings.append(Finding("error", "events.extension", "event file must be .json", str(path)))
            continue
        by_sequence.setdefault(sequence, []).append(path)

    for sequence, paths in sorted(by_sequence.items()):
        if len(paths) > 1:
            findings.append(Finding("error", "events.duplicate_sequence", f"event sequence {sequence:04d} is duplicated"))

    if by_sequence:
        sequences = sorted(by_sequence)
        expected = list(range(1, sequences[-1] + 1))
        if sequences != expected:
            findings.append(Finding("error", "events.sequence_contiguous", "event numbering is not continuous from 0001"))


def validate_run_state_fields(run_state: dict[str, Any], findings: list[Finding]) -> None:
    for field in ["current_stage", "status", "next_allowed"]:
        if field not in run_state:
            findings.append(Finding("error", f"run_state.{field}", f"run-state.json is missing `{field}`"))
    if "current_stage" in run_state and not run_state.get("current_stage"):
        findings.append(Finding("error", "run_state.current_stage_value", "`current_stage` must not be empty"))
    if "status" in run_state and not run_state.get("status"):
        findings.append(Finding("error", "run_state.status_value", "`status` must not be empty"))
    if "next_allowed" in run_state and not isinstance(run_state.get("next_allowed"), list):
        findings.append(Finding("error", "run_state.next_allowed_type", "`next_allowed` must be a list"))


def validate_artifacts(run_dir: Path, run_state: dict[str, Any], findings: list[Finding]) -> None:
    artifacts = run_state.get("artifacts", [])
    if not isinstance(artifacts, list):
        findings.append(Finding("error", "artifacts.type", "`artifacts` must be a list"))
        return

    for index, artifact in enumerate(artifacts):
        if not isinstance(artifact, dict):
            findings.append(Finding("error", "artifacts.item_type", f"artifact at index {index} is not an object"))
            continue
        artifact_id = artifact.get("artifact_id") or f"artifact[{index}]"
        status = artifact.get("status")
        raw_path = artifact.get("path")

        if status in FINAL_ARTIFACT_STATUSES and not raw_path:
            findings.append(
                Finding(
                    "error",
                    "artifacts.final_path_required",
                    f"final artifact `{artifact_id}` has status `{status}` but no path",
                )
            )
            continue

        if raw_path:
            resolved = resolve_artifact_path(run_dir, str(raw_path))
            if not resolved.exists():
                findings.append(
                    Finding(
                        "error",
                        "artifacts.path_exists",
                        f"artifact `{artifact_id}` path does not exist",
                        str(resolved),
                    )
                )


def validate_gate_status(run_state: dict[str, Any], findings: list[Finding]) -> None:
    gates = run_state.get("human_gates", [])
    if not isinstance(gates, list):
        findings.append(Finding("error", "human_gates.type", "`human_gates` must be a list"))
        return

    pending_gates = [gate for gate in gates if isinstance(gate, dict) and gate.get("status") == "pending"]
    run_status = run_state.get("status")
    if pending_gates and run_status != "awaiting_human":
        findings.append(
            Finding(
                "error",
                "human_gates.pending_status",
                "pending human gate exists but run status is not `awaiting_human`",
            )
        )
    if run_status == "awaiting_human" and not pending_gates:
        findings.append(
            Finding(
                "error",
                "human_gates.awaiting_without_pending",
                "run status is `awaiting_human` but no pending human gate exists",
            )
        )


def validate_unresolved_items(run_state: dict[str, Any], findings: list[Finding]) -> None:
    unresolved_items = run_state.get("unresolved_items", [])
    if not isinstance(unresolved_items, list):
        findings.append(Finding("error", "unresolved_items.type", "`unresolved_items` must be a list"))
        return

    current_stage = run_state.get("current_stage")
    for index, item in enumerate(unresolved_items):
        if not isinstance(item, dict):
            findings.append(Finding("error", "unresolved_items.item_type", f"unresolved item at index {index} is not an object"))
            continue
        if item.get("blocks_stage") == current_stage:
            item_id = item.get("id") or f"unresolved_items[{index}]"
            findings.append(
                Finding(
                    "error",
                    "unresolved_items.blocks_current_stage",
                    f"unresolved item `{item_id}` blocks current stage `{current_stage}`",
                )
            )


def validate_run(run_dir: Path) -> dict[str, Any]:
    findings: list[Finding] = []
    run_state_path, packets_dir, events_dir = validate_required_layout(run_dir, findings)

    run_state: dict[str, Any] | None = None
    if run_state_path.exists():
        run_state, error = load_json(run_state_path)
        if error:
            findings.append(Finding("error", "run_state.valid_json", f"run-state.json is invalid: {error}", str(run_state_path)))

    validate_packet_pairs(packets_dir, findings)
    validate_event_sequence(events_dir, findings)

    if run_state is not None:
        validate_run_state_fields(run_state, findings)
        validate_artifacts(run_dir, run_state, findings)
        validate_gate_status(run_state, findings)
        validate_unresolved_items(run_state, findings)

    errors = [finding for finding in findings if finding.severity == "error"]
    warnings = [finding for finding in findings if finding.severity == "warning"]
    return {
        "status": "failed" if errors else "passed",
        "run_dir": str(run_dir),
        "summary": {
            "error_count": len(errors),
            "warning_count": len(warnings),
            "finding_count": len(findings),
        },
        "findings": [finding.as_dict() for finding in findings],
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# dev-shelf Run Validation Report",
        "",
        f"- run_dir: `{report['run_dir']}`",
        f"- status: `{report['status']}`",
        f"- errors: `{report['summary']['error_count']}`",
        f"- warnings: `{report['summary']['warning_count']}`",
        "",
        "## Findings",
        "",
    ]
    if not report["findings"]:
        lines.append("- No findings.")
    else:
        for finding in report["findings"]:
            item = f"- [{finding['severity']}] `{finding['check_id']}`: {finding['message']}"
            if finding.get("path"):
                item += f" (`{finding['path']}`)"
            lines.append(item)
    lines.append("")
    return "\n".join(lines)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate whether a dev-shelf runs/<run_id>/ directory is self-consistent."
    )
    parser.add_argument("run_dir", help="Path to runs/<run_id>.")
    parser.add_argument(
        "--format",
        choices=["json", "markdown"],
        default="json",
        help="Output format.",
    )
    parser.add_argument(
        "--output",
        help="Optional output path for the validation report.",
    )
    parser.add_argument(
        "--pretty",
        action="store_true",
        help="Pretty-print JSON output.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    run_dir = Path(args.run_dir).resolve()
    report = validate_run(run_dir)

    if args.format == "markdown":
        rendered = render_markdown(report)
    else:
        kwargs: dict[str, Any] = {"ensure_ascii": False}
        if args.pretty:
            kwargs["indent"] = 2
        rendered = json.dumps(report, **kwargs)

    if args.output:
        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(rendered + "\n", encoding="utf-8")
    else:
        print(rendered)

    return 1 if report["summary"]["error_count"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
