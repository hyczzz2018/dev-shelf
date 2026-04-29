from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any


PACKET_NAME_RE = re.compile(r"^(?P<sequence>\d{4})-execution-packet\.json$")


class PacketResolverError(ValueError):
    pass


@dataclass(frozen=True)
class ResolvedPacket:
    root_dir: Path
    run_id: str
    run_dir: Path
    packet_path: Path
    packet: dict[str, Any]


def default_root(from_file: Path | None = None) -> Path:
    anchor = from_file or Path(__file__).resolve()
    return anchor.parents[2]


def resolve_run_dir(root_dir: Path, run_id: str) -> Path:
    run_dir = root_dir / "runs" / run_id
    if not run_dir.exists():
        raise PacketResolverError(f"run directory not found: {run_dir}")
    if not run_dir.is_dir():
        raise PacketResolverError(f"run path is not a directory: {run_dir}")
    return run_dir


def _packet_sequence(path: Path) -> int | None:
    match = PACKET_NAME_RE.match(path.name)
    if not match:
        return None
    return int(match.group("sequence"))


def latest_packet_path(run_dir: Path) -> Path:
    packets_dir = run_dir / "packets"
    if not packets_dir.exists():
        raise PacketResolverError(f"packets directory not found: {packets_dir}")
    candidates = []
    for path in packets_dir.iterdir():
        sequence = _packet_sequence(path)
        if sequence is not None:
            candidates.append((sequence, path))
    if not candidates:
        raise PacketResolverError(f"no execution packet JSON files found in: {packets_dir}")
    return sorted(candidates, key=lambda item: item[0])[-1][1]


def load_packet(packet_path: Path) -> dict[str, Any]:
    try:
        return json.loads(packet_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise PacketResolverError(f"packet is not valid JSON: {packet_path}") from exc


def _require_dict(payload: Any, label: str) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise PacketResolverError(f"`{label}` must be an object")
    return payload


def validate_packet(packet: dict[str, Any]) -> dict[str, Any]:
    workspace = _require_dict(packet.get("workspace"), "workspace")
    runtime = _require_dict(packet.get("agent_runtime_contract"), "agent_runtime_contract")

    project_path = workspace.get("project_path")
    if not project_path:
        raise PacketResolverError("`workspace.project_path` is required")
    project_dir = Path(project_path)
    if not project_dir.exists():
        raise PacketResolverError(f"`workspace.project_path` does not exist: {project_path}")

    if workspace.get("confirmation_status") != "confirmed":
        raise PacketResolverError("workspace must be confirmed before running the Gateway")

    runtime_cwd = runtime.get("cwd")
    if runtime_cwd != project_path:
        raise PacketResolverError("`agent_runtime_contract.cwd` must match `workspace.project_path`")

    allowed_read_paths = workspace.get("allowed_read_paths") or []
    if not isinstance(allowed_read_paths, list) or not allowed_read_paths:
        raise PacketResolverError("`workspace.allowed_read_paths` must be a non-empty list")

    allowed_write_paths = workspace.get("allowed_write_paths") or []
    if not isinstance(allowed_write_paths, list):
        raise PacketResolverError("`workspace.allowed_write_paths` must be a list")

    return {
        "workspace": workspace,
        "agent_runtime_contract": runtime,
    }


def resolve_packet(root_dir: Path, *, run_id: str | None, packet_json: Path | None) -> ResolvedPacket:
    root_dir = root_dir.resolve()
    if packet_json is not None:
        packet_path = packet_json.resolve()
        if not packet_path.exists():
            raise PacketResolverError(f"packet JSON not found: {packet_path}")
        run_dir = packet_path.parents[1]
        if packet_path.parent.name != "packets" or run_dir.parent.name != "runs":
            raise PacketResolverError("`--packet-json` must point to runs/<run_id>/packets/*-execution-packet.json")
        packet = load_packet(packet_path)
        validate_packet(packet)
        return ResolvedPacket(
            root_dir=root_dir,
            run_id=run_dir.name,
            run_dir=run_dir,
            packet_path=packet_path,
            packet=packet,
        )

    if not run_id:
        raise PacketResolverError("either `run_id` or `packet_json` is required")

    run_dir = resolve_run_dir(root_dir, run_id)
    packet_path = latest_packet_path(run_dir)
    packet = load_packet(packet_path)
    validate_packet(packet)
    return ResolvedPacket(
        root_dir=root_dir,
        run_id=run_id,
        run_dir=run_dir,
        packet_path=packet_path,
        packet=packet,
    )
