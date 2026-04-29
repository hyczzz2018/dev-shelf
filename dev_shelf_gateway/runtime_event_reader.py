from __future__ import annotations

import json
from pathlib import Path
from typing import Any


RUNTIME_EVENT_READ_SCHEMA_VERSION = "1.0"
DEFAULT_EVENT_LIMIT = 100
MAX_EVENT_LIMIT = 1000


class RuntimeEventReadError(ValueError):
    pass


def normalize_cursor(cursor: int | str | None) -> int:
    if cursor is None or cursor == "":
        return 0
    try:
        value = int(cursor)
    except (TypeError, ValueError) as exc:
        raise RuntimeEventReadError(f"cursor must be an integer sequence: {cursor!r}") from exc
    if value < 0:
        raise RuntimeEventReadError("cursor must be >= 0")
    return value


def normalize_limit(limit: int | str | None) -> int:
    if limit is None or limit == "":
        return DEFAULT_EVENT_LIMIT
    try:
        value = int(limit)
    except (TypeError, ValueError) as exc:
        raise RuntimeEventReadError(f"limit must be an integer: {limit!r}") from exc
    if value <= 0:
        raise RuntimeEventReadError("limit must be > 0")
    return min(value, MAX_EVENT_LIMIT)


def read_runtime_events(
    runtime_events_path: Path,
    *,
    cursor: int | str | None = None,
    limit: int | str | None = None,
) -> dict[str, Any]:
    path = runtime_events_path.expanduser().resolve()
    if not path.is_file():
        raise RuntimeEventReadError(f"runtime events file not found: {path}")

    start_after = normalize_cursor(cursor)
    actual_limit = normalize_limit(limit)
    events: list[dict[str, Any]] = []
    has_more = False
    next_cursor = start_after
    total_seen = 0

    with path.open("r", encoding="utf-8") as fh:
        for line_number, raw_line in enumerate(fh, start=1):
            line = raw_line.strip()
            if not line:
                continue
            total_seen += 1
            try:
                event = json.loads(line)
            except json.JSONDecodeError as exc:
                raise RuntimeEventReadError(
                    f"invalid runtime event JSON at line {line_number}: {exc.msg}"
                ) from exc
            if not isinstance(event, dict):
                raise RuntimeEventReadError(f"runtime event at line {line_number} must be an object")
            sequence = event.get("sequence")
            if not isinstance(sequence, int):
                sequence = line_number
                event = {**event, "sequence": sequence}
            if sequence <= start_after:
                continue
            if len(events) >= actual_limit:
                has_more = True
                break
            events.append(event)
            next_cursor = max(next_cursor, sequence)

    return {
        "schema_version": RUNTIME_EVENT_READ_SCHEMA_VERSION,
        "runtime_events_path": str(path),
        "cursor": start_after,
        "next_cursor": next_cursor,
        "limit": actual_limit,
        "has_more": has_more,
        "event_count": len(events),
        "total_seen": total_seen,
        "events": events,
    }
