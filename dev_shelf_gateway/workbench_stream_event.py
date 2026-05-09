from __future__ import annotations

import re
from typing import Any


WORKBENCH_STREAM_EVENT_SCHEMA_VERSION = "1.0"
WORKBENCH_STREAM_EVENT_TYPES = {
    "assistant_delta",
    "assistant_message",
    "tool_call",
    "tool_result",
    "file_write",
    "status",
    "artifact_candidate",
    "running_service",
    "error",
}

WRITE_RESULT_PATTERN = re.compile(r"^Successfully wrote (?P<bytes>\d+) bytes to (?P<path>.+)$")
MAX_TEXT_CHARS = 4000
MAX_ARG_CHARS = 300
RUNNING_SERVICE_EVENT_TYPES = {
    "running_service",
    "service_started",
    "service_report",
    "dev_server_started",
}


def normalize_runtime_event(runtime_event: dict[str, Any]) -> list[dict[str, Any]]:
    raw = runtime_event.get("raw")
    if not isinstance(raw, dict):
        raw = {}

    raw_type = _raw_type(raw)
    events: list[dict[str, Any]] = []

    def add(event_type: str, payload: dict[str, Any]) -> None:
        event_index = len(events)
        events.append(_build_event(runtime_event, raw, event_type, payload, event_index))

    if runtime_event.get("kind") == "stderr":
        add("error", {"message": _string(raw.get("line")), "source": "stderr"})
        return events

    runtime_error = _runtime_error_payload(raw)
    if runtime_error is not None:
        add("error", runtime_error)
        return events

    running_service = _running_service_payload(raw)
    if running_service is not None:
        add("running_service", running_service)
        return events

    if raw_type == "response":
        _normalize_response(raw, add)
        return events

    if raw_type in {"agent_start", "agent_end", "turn_start", "turn_end", "lifecycle_abort"}:
        add("status", _status_payload(raw_type, raw))
        return events

    if raw_type in {"artifact_candidate", "gateway_event_candidate"}:
        add("artifact_candidate", _artifact_candidate_payload(raw))
        return events

    delta = _assistant_delta(raw)
    if delta:
        add("assistant_delta", {"delta": delta})

    message = raw.get("message")
    if raw_type == "message_end" and isinstance(message, dict) and message.get("role") == "assistant":
        text = _message_text(message)
        if text:
            add("assistant_message", {"text": text, "text_truncated": False})

    if raw_type in {"tool_execution_start", "tool_execution_update", "tool_execution_end"}:
        _normalize_tool_execution(raw, add)

    return events


def normalize_runtime_events(runtime_events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    for runtime_event in runtime_events:
        if isinstance(runtime_event, dict):
            events.extend(normalize_runtime_event(runtime_event))
    return events


def normalize_runtime_events_page(page: dict[str, Any]) -> dict[str, Any]:
    runtime_events = page.get("events")
    if not isinstance(runtime_events, list):
        runtime_events = []
    events = normalize_runtime_events([event for event in runtime_events if isinstance(event, dict)])
    return {
        "schema_version": "1.0",
        "workbench_stream_event_schema_version": WORKBENCH_STREAM_EVENT_SCHEMA_VERSION,
        "run_id": page.get("run_id"),
        "gateway_session_id": page.get("gateway_session_id"),
        "session_dir": page.get("session_dir"),
        "runtime_events_path": page.get("runtime_events_path"),
        "cursor": page.get("cursor"),
        "next_cursor": page.get("next_cursor"),
        "limit": page.get("limit"),
        "has_more": page.get("has_more"),
        "runtime_event_count": page.get("event_count"),
        "event_count": len(events),
        "events": events,
    }


def _build_event(
    runtime_event: dict[str, Any],
    raw: dict[str, Any],
    event_type: str,
    payload: dict[str, Any],
    event_index: int,
) -> dict[str, Any]:
    sequence = runtime_event.get("sequence")
    gateway_session_id = runtime_event.get("gateway_session_id")
    event_id = f"{gateway_session_id or 'session'}:{sequence or 0}:{event_type}:{event_index}"
    return {
        "schema_version": WORKBENCH_STREAM_EVENT_SCHEMA_VERSION,
        "event_id": event_id,
        "event_type": event_type,
        "cursor": sequence,
        "runtime_sequence": sequence,
        "ts": runtime_event.get("ts"),
        "run_id": runtime_event.get("run_id"),
        "gateway_session_id": gateway_session_id,
        "pi_session_id": runtime_event.get("pi_session_id"),
        "payload": payload,
        "source": {
            "stream": runtime_event.get("stream"),
            "kind": runtime_event.get("kind"),
            "raw_type": _raw_type(raw),
            "source_kind": runtime_event.get("source_kind"),
        },
    }


def _normalize_response(raw: dict[str, Any], add: Any) -> None:
    command = _string(raw.get("command"))
    success = raw.get("success")
    if success is False:
        add(
            "error",
            {
                "message": _string(raw.get("error")) or f"Gateway command failed: {command or 'unknown'}",
                "command": command or None,
                "source": "response",
            },
        )
    elif command == "prompt":
        add("status", {"status": "prompt_accepted", "command": command})


def _normalize_tool_execution(raw: dict[str, Any], add: Any) -> None:
    raw_type = _raw_type(raw)
    tool_name = _string(raw.get("toolName") or raw.get("tool_name"))
    tool_call_id = _string(raw.get("toolCallId") or raw.get("tool_call_id"))
    args = raw.get("args")

    if raw_type == "tool_execution_start":
        add(
            "tool_call",
            {
                "phase": "started",
                "tool_call_id": tool_call_id or None,
                "tool_name": tool_name or None,
                "arguments": _summarize_tool_args(args),
            },
        )
        return

    result_key = "partialResult" if raw_type == "tool_execution_update" else "result"
    result = raw.get(result_key)
    text, truncated = _result_text(result)
    payload = {
        "phase": "updated" if raw_type == "tool_execution_update" else "completed",
        "tool_call_id": tool_call_id or None,
        "tool_name": tool_name or None,
        "is_error": bool(raw.get("isError")),
        "text": text,
        "text_truncated": truncated,
    }
    if raw_type == "tool_execution_update":
        payload["partial"] = True
    add("tool_result", payload)

    if raw.get("isError"):
        add(
            "error",
            {
                "message": text or f"Tool failed: {tool_name or 'unknown'}",
                "tool_call_id": tool_call_id or None,
                "tool_name": tool_name or None,
                "source": "tool",
            },
        )
        return

    if raw_type == "tool_execution_end":
        file_write = _file_write_payload(tool_name, tool_call_id, text)
        if file_write:
            add("file_write", file_write)


def _status_payload(raw_type: str, raw: dict[str, Any]) -> dict[str, Any]:
    status_by_type = {
        "agent_start": "started",
        "agent_end": "completed",
        "turn_start": "turn_started",
        "turn_end": "turn_completed",
        "lifecycle_abort": "aborted",
    }
    payload = {"status": status_by_type[raw_type], "raw_status": raw_type}
    if raw_type == "lifecycle_abort":
        payload["aborted"] = bool(raw.get("aborted", True))
    return payload


def _runtime_error_payload(raw: dict[str, Any]) -> dict[str, Any] | None:
    message = _string(raw.get("errorMessage"))
    stop_reason = _string(raw.get("stopReason"))
    if not message and stop_reason == "error":
        message = "Assistant response stopped with error."
    if not message:
        return None
    return {
        "message": message,
        "stop_reason": stop_reason or None,
        "source": "assistant",
    }


def _running_service_payload(raw: dict[str, Any]) -> dict[str, Any] | None:
    raw_type = _raw_type(raw)
    source = raw
    if raw_type not in RUNNING_SERVICE_EVENT_TYPES:
        for key in ("service", "running_service", "service_report"):
            nested = raw.get(key)
            if isinstance(nested, dict):
                source = nested
                break
        else:
            return None

    service_name = _first_string(source, "service_name", "name", "label") or "运行服务"
    url = _first_string(source, "url", "browser_url", "local_url", "base_url")
    port = _port_value(source.get("port"))
    if port is None and url:
        match = re.search(r":(\d{2,5})(?:/|$)", url)
        if match:
            port = _port_value(match.group(1))
    command = _first_string(source, "command", "cmd", "start_command")
    if not any([url, port, command]):
        return None
    return {
        "service_name": service_name,
        "kind": _first_string(source, "service_kind", "kind") or None,
        "url": url or None,
        "port": port,
        "command": command or None,
        "cwd": _first_string(source, "cwd", "command_cwd", "working_directory") or None,
        "log_path": _first_string(source, "log_path", "log") or None,
        "source": _first_string(raw, "source") or raw_type or "runtime_event",
    }


def _artifact_candidate_payload(raw: dict[str, Any]) -> dict[str, Any]:
    event = raw.get("event") if isinstance(raw.get("event"), dict) else {}
    source_output = raw.get("source_output") if isinstance(raw.get("source_output"), dict) else {}
    artifact_id = (
        _string(raw.get("artifact_id"))
        or _string(event.get("artifact_id"))
        or _string(source_output.get("artifact_id"))
    )
    path = (
        _string(raw.get("path"))
        or _string(event.get("path"))
        or _first_declared_output_path(source_output)
    )
    status = (
        _string(raw.get("status") or raw.get("artifact_status"))
        or _string(event.get("artifact_status") or event.get("status"))
        or _string(source_output.get("status_on_produce"))
    )
    title = (
        _string(raw.get("title"))
        or _string(event.get("title"))
        or _string(source_output.get("title"))
    )
    return {
        "artifact_id": artifact_id or None,
        "title": title or None,
        "path": path or None,
        "status": status or None,
        "candidate_id": _string(raw.get("candidate_id")) or None,
        "produced_by": _string(raw.get("produced_by") or event.get("produced_by")) or None,
        "review_required": bool(raw.get("review_required") or source_output.get("review_required")),
    }


def _first_declared_output_path(source_output: dict[str, Any]) -> str:
    declared_paths = source_output.get("declared_paths")
    if not isinstance(declared_paths, list):
        return ""
    for item in declared_paths:
        if isinstance(item, dict):
            path = _string(item.get("path"))
            if path:
                return path
    return ""


def _assistant_delta(raw: dict[str, Any]) -> str:
    if _raw_type(raw) == "text_delta":
        return _string(raw.get("delta"))

    assistant_event = raw.get("assistantMessageEvent")
    if not isinstance(assistant_event, dict):
        return ""
    if assistant_event.get("type") != "text_delta":
        return ""
    partial = assistant_event.get("partial")
    if isinstance(partial, dict) and partial.get("role") not in {None, "assistant"}:
        return ""
    return _string(assistant_event.get("delta"))


def _message_text(message: dict[str, Any]) -> str:
    content = message.get("content")
    if not isinstance(content, list):
        return ""
    text_parts = [
        _string(item.get("text"))
        for item in content
        if isinstance(item, dict) and item.get("type") == "text"
    ]
    return "\n\n".join(part for part in text_parts if part)


def _result_text(result: Any) -> tuple[str, bool]:
    if not isinstance(result, dict):
        return "", False
    text = _content_text(result.get("content"))
    return _clip(text, MAX_TEXT_CHARS)


def _content_text(content: Any) -> str:
    if not isinstance(content, list):
        return ""
    parts = [
        _string(item.get("text"))
        for item in content
        if isinstance(item, dict) and item.get("type") == "text"
    ]
    return "\n\n".join(part for part in parts if part)


def _file_write_payload(tool_name: str, tool_call_id: str, text: str) -> dict[str, Any] | None:
    if tool_name not in {"write", "edit"}:
        return None
    match = WRITE_RESULT_PATTERN.match(text.strip())
    if not match:
        return None
    return {
        "path": match.group("path").strip(),
        "bytes": int(match.group("bytes")),
        "tool_call_id": tool_call_id or None,
        "tool_name": tool_name,
    }


def _summarize_tool_args(args: Any) -> dict[str, Any]:
    if not isinstance(args, dict):
        return {}
    summary: dict[str, Any] = {}
    for key, value in args.items():
        if key in {"content", "input"} and isinstance(value, str):
            summary[f"{key}_char_count"] = len(value)
        elif isinstance(value, str):
            summary[key] = _clip(value, MAX_ARG_CHARS)[0]
        elif isinstance(value, (int, float, bool)) or value is None:
            summary[key] = value
        elif isinstance(value, list):
            summary[key] = {"item_count": len(value)}
        elif isinstance(value, dict):
            summary[key] = {"keys": sorted(str(item_key) for item_key in value.keys())}
    return summary


def _clip(text: str, limit: int) -> tuple[str, bool]:
    if len(text) <= limit:
        return text, False
    return text[:limit].rstrip() + "\n...[truncated]", True


def _raw_type(raw: dict[str, Any]) -> str:
    return _string(raw.get("type") or raw.get("event") or raw.get("kind"))


def _first_string(source: dict[str, Any], *keys: str) -> str:
    for key in keys:
        value = _string(source.get(key)).strip()
        if value:
            return value
    return ""


def _port_value(value: Any) -> int | None:
    if isinstance(value, int):
        return value if 1 <= value <= 65535 else None
    if isinstance(value, str) and value.isdigit():
        port = int(value)
        return port if 1 <= port <= 65535 else None
    return None


def _string(value: Any) -> str:
    return value if isinstance(value, str) else ""
