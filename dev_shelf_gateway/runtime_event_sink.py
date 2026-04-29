from __future__ import annotations

import json
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


RUNTIME_EVENT_SCHEMA_VERSION = "1.0"
RUNTIME_EVENT_KINDS = {"response", "text", "tool", "stderr", "lifecycle"}


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def normalize_event_kind(kind: str) -> str:
    return kind if kind in RUNTIME_EVENT_KINDS else "lifecycle"


class RuntimeEventSink:
    def __init__(self, session_dir: Path, metadata: dict[str, Any]) -> None:
        self.session_dir = session_dir
        self.session_dir.mkdir(parents=True, exist_ok=True)
        self.events_path = self.session_dir / "runtime-events.jsonl"
        self.metadata_path = self.session_dir / "session-metadata.json"
        self._events_handle = self.events_path.open("a", encoding="utf-8")
        self._lock = threading.Lock()
        self._sequence = 0
        self._metadata = {
            "runtime_event_schema_version": RUNTIME_EVENT_SCHEMA_VERSION,
            "event_count": 0,
            **metadata,
        }
        self._write_metadata()

    @classmethod
    def create_for_run(cls, run_dir: Path, metadata: dict[str, Any]) -> "RuntimeEventSink":
        session_id = metadata.get("gateway_session_id") or f"session-{uuid.uuid4().hex[:12]}"
        session_dir = run_dir / "artifacts" / "pi-agent-gateway" / session_id
        metadata = {**metadata, "gateway_session_id": session_id}
        return cls(session_dir, metadata)

    @property
    def gateway_session_id(self) -> str:
        return str(self._metadata.get("gateway_session_id"))

    def _write_metadata(self) -> None:
        self.metadata_path.write_text(
            json.dumps(self._metadata, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    def update_metadata(self, **updates: Any) -> None:
        with self._lock:
            self._metadata.update({key: value for key, value in updates.items() if value is not None})
            self._write_metadata()

    def append(self, kind: str, raw: Any) -> None:
        normalized_kind = normalize_event_kind(kind)
        with self._lock:
            self._sequence += 1
            envelope = {
                "schema_version": RUNTIME_EVENT_SCHEMA_VERSION,
                "ts": utc_now(),
                "run_id": self._metadata.get("run_id"),
                "gateway_session_id": self._metadata.get("gateway_session_id"),
                "pi_session_id": self._metadata.get("pi_session_id"),
                "stream": "runtime",
                "kind": normalized_kind,
                "sequence": self._sequence,
                "raw": raw,
            }
            if normalized_kind != kind:
                envelope["source_kind"] = kind
            line = json.dumps(envelope, ensure_ascii=False) + "\n"
            self._events_handle.write(line)
            self._events_handle.flush()
            self._metadata["event_count"] = self._sequence
            self._write_metadata()

    def finalize(self, *, status: str, **updates: Any) -> None:
        self.update_metadata(status=status, finished_at=utc_now(), **updates)
        with self._lock:
            self._events_handle.flush()
            self._events_handle.close()
