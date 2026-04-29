from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any


DEV_SHELF_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = DEV_SHELF_ROOT / "scripts"
for path in [str(DEV_SHELF_ROOT), str(SCRIPTS_DIR)]:
    if path in sys.path:
        sys.path.remove(path)
    sys.path.insert(0, path)

import dev_shelf_manifest_executor as manifest_executor  # noqa: E402
import dev_shelf_router as router  # noqa: E402
import dev_shelf_run_files as run_files  # noqa: E402
import dev_shelf_runner as runner  # noqa: E402
import dev_shelf_state_updater as state_updater  # noqa: E402
import dev_shelf_validate_run as validator  # noqa: E402


WORKFLOW_ACTION_SCHEMA_VERSION = "1.0"
EXECUTION_PACKET_NAME = "execution-packet.json"


class WorkflowActionError(ValueError):
    pass


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict):
        raise WorkflowActionError(f"JSON root must be an object: {path}")
    return data


def dump_json(data: dict[str, Any], *, pretty: bool = True) -> str:
    kwargs: dict[str, Any] = {"ensure_ascii": False}
    if pretty:
        kwargs["indent"] = 2
    return json.dumps(data, **kwargs)


def infer_run_dir(candidate_path: Path) -> Path | None:
    parts = candidate_path.resolve().parts
    for index, part in enumerate(parts):
        if part == "runs" and index + 1 < len(parts):
            run_dir = Path(*parts[: index + 2])
            if (run_dir / "run-state.json").exists():
                return run_dir
    return None


def resolve_run_state_path(candidate_path: Path, raw_run_state: str | Path | None) -> Path:
    if raw_run_state:
        path = Path(raw_run_state).expanduser().resolve()
    else:
        run_dir = infer_run_dir(candidate_path)
        if run_dir is None:
            raise WorkflowActionError("could not infer run dir; pass --run-state")
        path = run_dir / "run-state.json"
    if not path.exists():
        raise WorkflowActionError(f"run state not found: {path}")
    return path


def latest_execution_packet_path(run_dir: Path) -> Path:
    packets_dir = run_dir / "packets"
    if not packets_dir.is_dir():
        raise WorkflowActionError(f"packets dir not found: {packets_dir}")

    candidates = [
        path
        for path in packets_dir.iterdir()
        if path.is_file() and path.name.endswith(EXECUTION_PACKET_NAME) and run_files.is_numbered_file(path)
    ]
    if not candidates:
        raise WorkflowActionError(f"no execution packet found in: {packets_dir}")
    return max(candidates, key=lambda path: path.name)


def resolve_execution_packet_path(run_state_path: Path, raw_packet_path: str | Path | None) -> Path:
    if raw_packet_path:
        path = Path(raw_packet_path).expanduser().resolve()
    else:
        run_dir = run_files.resolve_run_dir(run_state_path)
        if run_dir is None:
            raise WorkflowActionError("--run-state must point to runs/<run_id>/run-state.json when --packet is omitted")
        path = latest_execution_packet_path(run_dir)
    if not path.exists():
        raise WorkflowActionError(f"execution packet not found: {path}")
    return path


def validate_enter_stage_packet(
    *,
    run_state: dict[str, Any],
    packet: dict[str, Any],
    packet_path: Path,
) -> dict[str, Any]:
    if packet.get("decision_type") != "enter_stage":
        raise WorkflowActionError(f"latest packet is not enter_stage: {packet_path}")

    event = packet.get("state_event_to_emit")
    if not isinstance(event, dict):
        raise WorkflowActionError("enter_stage packet is missing state_event_to_emit")
    if event.get("event_type") != "stage_entered":
        raise WorkflowActionError("enter_stage packet state_event_to_emit must be stage_entered")

    stage = event.get("stage")
    if not stage:
        raise WorkflowActionError("stage_entered event is missing stage")

    target = packet.get("target")
    if target and target != f"stage.{stage}":
        raise WorkflowActionError(f"enter_stage packet target does not match event stage: {target} != stage.{stage}")

    packet_run_id = packet.get("run_id")
    state_run_id = run_state.get("run_id")
    if packet_run_id and state_run_id and packet_run_id != state_run_id:
        raise WorkflowActionError(f"packet run_id does not match run-state: {packet_run_id} != {state_run_id}")

    packet_stage = packet.get("current_stage")
    state_stage = run_state.get("current_stage")
    if packet_stage and state_stage and packet_stage != state_stage:
        raise WorkflowActionError(f"packet is stale for current stage: {packet_stage} != {state_stage}")

    return event


def select_candidate(payload: dict[str, Any], *, index: int | None, candidate_id: str | None) -> dict[str, Any]:
    candidates = payload.get("candidates") or []
    if not isinstance(candidates, list):
        raise WorkflowActionError("candidate file `candidates` must be a list")
    if candidate_id:
        for item in candidates:
            if isinstance(item, dict) and item.get("candidate_id") == candidate_id:
                return item
        raise WorkflowActionError(f"candidate id not found: {candidate_id}")

    actual_index = 0 if index is None else index
    if actual_index < 0 or actual_index >= len(candidates):
        raise WorkflowActionError(f"candidate index out of range: {actual_index}")
    item = candidates[actual_index]
    if not isinstance(item, dict):
        raise WorkflowActionError(f"candidate at index {actual_index} must be an object")
    return item


def validate_selected_candidate(candidate: dict[str, Any]) -> dict[str, Any]:
    source_output = candidate.get("source_output") or {}
    if source_output.get("policy_violation"):
        raise WorkflowActionError("refusing to apply candidate with policy_violation")
    if not source_output.get("produced"):
        raise WorkflowActionError("refusing to apply candidate whose output was not produced")
    event = candidate.get("event")
    if not isinstance(event, dict):
        raise WorkflowActionError("candidate event must be an object")
    if event.get("event_type") != "artifact_status_changed":
        raise WorkflowActionError("only artifact_status_changed candidates are supported")
    if not event.get("path"):
        raise WorkflowActionError("candidate event is missing path")
    return event


def apply_gateway_candidate(
    *,
    candidate_path: Path,
    index: int | None = None,
    candidate_id: str | None = None,
    run_state_path: Path | str | None = None,
    apply: bool = False,
) -> dict[str, Any]:
    resolved_candidate_path = candidate_path.expanduser().resolve()
    payload = load_json(resolved_candidate_path)
    selected_candidate = select_candidate(payload, index=index, candidate_id=candidate_id)
    event = validate_selected_candidate(selected_candidate)
    resolved_run_state_path = resolve_run_state_path(resolved_candidate_path, run_state_path)
    run_state = state_updater.load_json(resolved_run_state_path)
    updated_state = state_updater.apply_event(run_state, event)

    event_path = None
    status = "dry_run"
    if apply:
        run_dir = run_files.resolve_run_dir(resolved_run_state_path)
        if run_dir is None:
            raise WorkflowActionError("--run-state must point to runs/<run_id>/run-state.json when applying")
        event_path = run_files.write_event(run_dir, event, pretty=True)
        resolved_run_state_path.write_text(state_updater.dump_json(updated_state, True) + "\n", encoding="utf-8")
        status = "applied"

    result: dict[str, Any] = {
        "schema_version": WORKFLOW_ACTION_SCHEMA_VERSION,
        "action": "apply_gateway_candidate",
        "status": status,
        "candidate_path": str(resolved_candidate_path),
        "run_state_path": str(resolved_run_state_path),
        "selected_candidate_id": selected_candidate.get("candidate_id"),
        "event": event,
    }
    if event_path is not None:
        result["event_path"] = str(event_path)
    return result


def route_run_state(*, run_state_path: Path, manifests_dir: Path | None = None) -> dict[str, Any]:
    resolved_run_state_path = run_state_path.expanduser().resolve()
    resolved_manifests_dir = (manifests_dir or DEV_SHELF_ROOT / "schemas" / "manifests").expanduser().resolve()
    if not resolved_run_state_path.exists():
        raise WorkflowActionError(f"run state not found: {resolved_run_state_path}")
    if not resolved_manifests_dir.exists():
        raise WorkflowActionError(f"manifests dir not found: {resolved_manifests_dir}")
    run_state = router.load_json(resolved_run_state_path)
    manifests = router.load_manifests(resolved_manifests_dir)
    route = router.route_run_state(run_state, manifests)
    return {
        "schema_version": WORKFLOW_ACTION_SCHEMA_VERSION,
        "action": "route",
        "run_state_path": str(resolved_run_state_path),
        "manifests_dir": str(resolved_manifests_dir),
        "route": route,
    }


def write_next_packet(*, run_state_path: Path, manifests_dir: Path | None = None) -> dict[str, Any]:
    resolved_run_state_path = run_state_path.expanduser().resolve()
    resolved_manifests_dir = (manifests_dir or DEV_SHELF_ROOT / "schemas" / "manifests").expanduser().resolve()
    if not resolved_run_state_path.exists():
        raise WorkflowActionError(f"run state not found: {resolved_run_state_path}")
    if not resolved_manifests_dir.exists():
        raise WorkflowActionError(f"manifests dir not found: {resolved_manifests_dir}")

    run_dir = run_files.resolve_run_dir(resolved_run_state_path)
    if run_dir is None:
        raise WorkflowActionError("run-state must point to runs/<run_id>/run-state.json")

    run_state = runner.load_json(resolved_run_state_path)
    outcome = runner.build_cycle(run_state, resolved_manifests_dir, applied_events=[])
    runner.persist_auto_events(resolved_run_state_path, outcome)
    packet_json_path, packet_markdown_path = run_files.write_packet_pair(
        run_dir,
        outcome.result["execution_packet"],
        markdown_renderer=manifest_executor.markdown_packet,
        pretty=True,
    )
    return {
        "schema_version": WORKFLOW_ACTION_SCHEMA_VERSION,
        "action": "write_next_packet",
        "status": "written",
        "run_state_path": str(resolved_run_state_path),
        "manifests_dir": str(resolved_manifests_dir),
        "packet_json": str(packet_json_path),
        "packet_markdown": str(packet_markdown_path),
        "route": outcome.result.get("route"),
        "auto_applied_events": outcome.result.get("auto_applied_events", []),
    }


def continue_enter_stage(
    *,
    run_state_path: Path,
    packet_path: Path | str | None = None,
    manifests_dir: Path | None = None,
    apply: bool = False,
) -> dict[str, Any]:
    resolved_run_state_path = run_state_path.expanduser().resolve()
    resolved_manifests_dir = (manifests_dir or DEV_SHELF_ROOT / "schemas" / "manifests").expanduser().resolve()
    if not resolved_run_state_path.exists():
        raise WorkflowActionError(f"run state not found: {resolved_run_state_path}")
    if not resolved_manifests_dir.exists():
        raise WorkflowActionError(f"manifests dir not found: {resolved_manifests_dir}")

    resolved_packet_path = resolve_execution_packet_path(resolved_run_state_path, packet_path)
    run_state = state_updater.load_json(resolved_run_state_path)
    packet = load_json(resolved_packet_path)
    event = validate_enter_stage_packet(
        run_state=run_state,
        packet=packet,
        packet_path=resolved_packet_path,
    )
    updated_state = state_updater.apply_event(run_state, event)
    outcome = runner.build_cycle(
        updated_state,
        resolved_manifests_dir,
        applied_events=[runner.event_summary(event)],
    )

    event_path = None
    packet_json_path = None
    packet_markdown_path = None
    status = "dry_run"
    if apply:
        run_dir = run_files.resolve_run_dir(resolved_run_state_path)
        if run_dir is None:
            raise WorkflowActionError("--run-state must point to runs/<run_id>/run-state.json when applying")

        event_path = run_files.write_event(run_dir, event, pretty=True)
        if outcome.auto_events:
            runner.persist_auto_events(resolved_run_state_path, outcome)
        else:
            resolved_run_state_path.write_text(runner.dump_json(outcome.run_state, True) + "\n", encoding="utf-8")
        packet_json_path, packet_markdown_path = run_files.write_packet_pair(
            run_dir,
            outcome.result["execution_packet"],
            markdown_renderer=manifest_executor.markdown_packet,
            pretty=True,
        )
        status = "applied"

    result: dict[str, Any] = {
        "schema_version": WORKFLOW_ACTION_SCHEMA_VERSION,
        "action": "continue_enter_stage",
        "status": status,
        "run_state_path": str(resolved_run_state_path),
        "packet_path": str(resolved_packet_path),
        "event": event,
        "stage": event.get("stage"),
        "route": outcome.result.get("route"),
        "next_packet": outcome.result.get("execution_packet"),
        "auto_applied_events": outcome.result.get("auto_applied_events", []),
    }
    if event_path is not None:
        result["event_path"] = str(event_path)
    if packet_json_path is not None:
        result["packet_json"] = str(packet_json_path)
    if packet_markdown_path is not None:
        result["packet_markdown"] = str(packet_markdown_path)
    return result


def validate_run_dir(*, run_dir: Path) -> dict[str, Any]:
    resolved_run_dir = run_dir.expanduser().resolve()
    report = validator.validate_run(resolved_run_dir)
    return {
        "schema_version": WORKFLOW_ACTION_SCHEMA_VERSION,
        "action": "validate_run",
        "validation": report,
    }
