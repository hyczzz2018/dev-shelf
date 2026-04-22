#!/usr/bin/env python3
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any


NUMBERED_FILE_RE = re.compile(r"^(?P<sequence>\d{4})-(?P<slug>[a-z0-9][a-z0-9_-]*)\.(?P<ext>[a-z0-9]+)$")


def dump_json(data: dict[str, Any], pretty: bool = True) -> str:
    kwargs: dict[str, Any] = {"ensure_ascii": False}
    if pretty:
        kwargs["indent"] = 2
    return json.dumps(data, **kwargs)


def slugify_fragment(raw: str | None, *, default: str) -> str:
    if not raw:
        return default
    normalized = re.sub(r"[^a-z0-9]+", "-", raw.lower()).strip("-")
    return normalized or default


def is_numbered_file(path: Path) -> bool:
    return bool(NUMBERED_FILE_RE.match(path.name))


def next_sequence(directory: Path) -> int:
    directory.mkdir(parents=True, exist_ok=True)
    max_sequence = 0
    for path in directory.iterdir():
        match = NUMBERED_FILE_RE.match(path.name)
        if match:
            max_sequence = max(max_sequence, int(match.group("sequence")))
    return max_sequence + 1


def numbered_stem(directory: Path, slug: str, *, sequence: int | None = None) -> str:
    actual_sequence = sequence if sequence is not None else next_sequence(directory)
    safe_slug = slugify_fragment(slug, default="item")
    return f"{actual_sequence:04d}-{safe_slug}"


def resolve_run_dir(run_state_path: Path) -> Path | None:
    if run_state_path.name != "run-state.json":
        return None
    return run_state_path.parent


def ensure_run_subdirs(run_dir: Path) -> dict[str, Path]:
    packets_dir = run_dir / "packets"
    events_dir = run_dir / "events"
    artifacts_dir = run_dir / "artifacts"
    for path in [packets_dir, events_dir, artifacts_dir]:
        path.mkdir(parents=True, exist_ok=True)
    return {
        "packets": packets_dir,
        "events": events_dir,
        "artifacts": artifacts_dir,
    }


def write_packet_pair(
    run_dir: Path,
    packet: dict[str, Any],
    *,
    markdown_renderer,
    pretty: bool = True,
    sequence: int | None = None,
) -> tuple[Path, Path]:
    packets_dir = ensure_run_subdirs(run_dir)["packets"]
    stem = numbered_stem(packets_dir, "execution-packet", sequence=sequence)
    json_path = packets_dir / f"{stem}.json"
    md_path = packets_dir / f"{stem}.md"
    json_path.write_text(dump_json(packet, pretty) + "\n", encoding="utf-8")
    md_path.write_text(markdown_renderer(packet) + "\n", encoding="utf-8")
    return json_path, md_path


def event_slug(event: dict[str, Any]) -> str:
    event_type = event.get("event_type")
    if event_type == "artifact_status_changed":
        return "-".join(
            [
                slugify_fragment(event.get("artifact_id"), default="artifact"),
                slugify_fragment(event.get("artifact_status"), default="changed"),
            ]
        )
    if event_type == "gate_status_changed":
        return "-".join(
            [
                slugify_fragment(event.get("gate_id"), default="gate"),
                slugify_fragment(event.get("gate_status"), default="changed"),
            ]
        )
    if event_type == "stage_entered":
        return "-".join(
            [
                "enter",
                slugify_fragment(event.get("stage"), default="stage"),
            ]
        )
    if event_type == "rollback_requested":
        return "-".join(
            [
                "rollback",
                slugify_fragment(event.get("rollback_to"), default="stage"),
            ]
        )
    if event_type == "task_type_classified":
        return "-".join(
            [
                "task-type",
                slugify_fragment(event.get("task_type_status"), default="classified"),
                slugify_fragment(event.get("task_type") or event.get("suggested_task_type"), default="general"),
            ]
        )
    return slugify_fragment(event_type, default="event")


def write_event(
    run_dir: Path,
    event: dict[str, Any],
    *,
    pretty: bool = True,
    sequence: int | None = None,
) -> Path:
    events_dir = ensure_run_subdirs(run_dir)["events"]
    stem = numbered_stem(events_dir, event_slug(event), sequence=sequence)
    output_path = events_dir / f"{stem}.json"
    output_path.write_text(dump_json(event, pretty) + "\n", encoding="utf-8")
    return output_path
