from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from .runtime_event_reader import read_runtime_events
from .workbench_stream_event import normalize_runtime_events_page


GATEWAY_STATUS_SCHEMA_VERSION = "1.0"


class GatewaySessionApiError(ValueError):
    pass


def resolve_root(raw_root: str | Path | None = None) -> Path:
    configured = raw_root or os.getenv("DEV_SHELF_ROOT")
    if configured:
        return Path(configured).expanduser().resolve()
    return Path(__file__).resolve().parents[1]


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict):
        raise GatewaySessionApiError(f"JSON root must be an object: {path}")
    return data


def gateway_artifacts_dir(root_dir: Path, run_id: str) -> Path:
    return root_dir / "runs" / run_id / "artifacts" / "pi-agent-gateway"


def metadata_path_for_session(gateway_dir: Path, session_id: str) -> Path:
    return gateway_dir / session_id / "session-metadata.json"


def list_gateway_session_dirs(root_dir: Path, run_id: str) -> list[Path]:
    gateway_dir = gateway_artifacts_dir(root_dir, run_id)
    if not gateway_dir.is_dir():
        raise GatewaySessionApiError(f"gateway artifacts dir not found: {gateway_dir}")
    return sorted(
        [
            path
            for path in gateway_dir.iterdir()
            if path.is_dir() and (path / "session-metadata.json").is_file()
        ],
        key=lambda path: path.name,
    )


def session_sort_key(session_dir: Path) -> tuple[str, float, str]:
    metadata_path = session_dir / "session-metadata.json"
    try:
        metadata = load_json(metadata_path)
    except (OSError, json.JSONDecodeError, GatewaySessionApiError):
        metadata = {}
    timestamp = str(metadata.get("finished_at") or metadata.get("started_at") or "")
    return (timestamp, metadata_path.stat().st_mtime, session_dir.name)


def resolve_gateway_session_dir(root_dir: Path, run_id: str, session_id: str | None = None) -> Path:
    gateway_dir = gateway_artifacts_dir(root_dir, run_id)
    if session_id:
        metadata_path = metadata_path_for_session(gateway_dir, session_id)
        if not metadata_path.is_file():
            raise GatewaySessionApiError(f"session metadata not found: {metadata_path}")
        return metadata_path.parent

    sessions = list_gateway_session_dirs(root_dir, run_id)
    if not sessions:
        raise GatewaySessionApiError(f"no gateway sessions found under: {gateway_dir}")
    return max(sessions, key=session_sort_key)


def count_jsonl_lines(path: Path) -> int:
    if not path.is_file():
        return 0
    with path.open("r", encoding="utf-8") as fh:
        return sum(1 for line in fh if line.strip())


def path_or_none(path: Path) -> str | None:
    return str(path) if path.exists() else None


def summarize_gateway_session(session_dir: Path) -> dict[str, Any]:
    metadata_path = session_dir / "session-metadata.json"
    runtime_events_path = session_dir / "runtime-events.jsonl"
    metadata = load_json(metadata_path)
    gateway_result_json = Path(str(metadata.get("gateway_result_json") or session_dir / "gateway-result.json"))
    gateway_result_markdown = Path(str(metadata.get("gateway_result_markdown") or session_dir / "gateway-result.md"))
    candidates_json = Path(
        str(metadata.get("gateway_event_candidates_json") or session_dir / "gateway-event-candidates.json")
    )
    candidates_markdown = Path(
        str(metadata.get("gateway_event_candidates_markdown") or session_dir / "gateway-event-candidates.md")
    )
    event_count = metadata.get("event_count")
    if not isinstance(event_count, int):
        event_count = count_jsonl_lines(runtime_events_path)

    return {
        "schema_version": GATEWAY_STATUS_SCHEMA_VERSION,
        "run_id": metadata.get("run_id"),
        "gateway_session_id": metadata.get("gateway_session_id") or session_dir.name,
        "status": metadata.get("status"),
        "started_at": metadata.get("started_at"),
        "finished_at": metadata.get("finished_at"),
        "provider": metadata.get("provider"),
        "model": metadata.get("model"),
        "thinking": metadata.get("thinking"),
        "pi_account": metadata.get("pi_account"),
        "pi_account_dir": metadata.get("pi_account_dir"),
        "pi_session_id": metadata.get("pi_session_id"),
        "packet_path": metadata.get("packet_path"),
        "packet_target": metadata.get("packet_target"),
        "session_dir": str(session_dir),
        "metadata_path": str(metadata_path),
        "runtime_events_path": path_or_none(runtime_events_path),
        "runtime_event_schema_version": metadata.get("runtime_event_schema_version"),
        "event_count": event_count,
        "gateway_result_json": path_or_none(gateway_result_json),
        "gateway_result_markdown": path_or_none(gateway_result_markdown),
        "gateway_event_candidates_json": path_or_none(candidates_json),
        "gateway_event_candidates_markdown": path_or_none(candidates_markdown),
        "artifact_result_summary": metadata.get("artifact_result_summary"),
        "event_candidate_summary": metadata.get("event_candidate_summary"),
        "abort_requested": metadata.get("abort_requested", False),
        "error": metadata.get("error"),
    }


def get_gateway_session_status(
    *,
    root_dir: Path,
    run_id: str,
    session_id: str | None = None,
) -> dict[str, Any]:
    session_dir = resolve_gateway_session_dir(root_dir, run_id, session_id)
    return summarize_gateway_session(session_dir)


def read_gateway_session_events(
    *,
    root_dir: Path,
    run_id: str,
    session_id: str | None = None,
    cursor: int | str | None = None,
    limit: int | str | None = None,
) -> dict[str, Any]:
    session_dir = resolve_gateway_session_dir(root_dir, run_id, session_id)
    status = summarize_gateway_session(session_dir)
    runtime_events_path = status.get("runtime_events_path")
    if not runtime_events_path:
        raise GatewaySessionApiError(f"runtime events file not found for session: {session_dir}")
    events = read_runtime_events(Path(runtime_events_path), cursor=cursor, limit=limit)
    return {
        "schema_version": "1.0",
        "run_id": status.get("run_id"),
        "gateway_session_id": status.get("gateway_session_id"),
        "session_dir": status.get("session_dir"),
        **events,
    }


def read_gateway_session_stream_events(
    *,
    root_dir: Path,
    run_id: str,
    session_id: str | None = None,
    cursor: int | str | None = None,
    limit: int | str | None = None,
) -> dict[str, Any]:
    runtime_page = read_gateway_session_events(
        root_dir=root_dir,
        run_id=run_id,
        session_id=session_id,
        cursor=cursor,
        limit=limit,
    )
    return normalize_runtime_events_page(runtime_page)
