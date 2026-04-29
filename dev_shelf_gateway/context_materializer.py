from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any


DEFAULT_MAX_CHARS_PER_ITEM = 20_000
DEV_SHELF_CONTEXT_DIRS = ("catalog", "docs", "templates", "playbooks", "skills", "schemas")


class ContextMaterializerError(ValueError):
    pass


@dataclass(frozen=True)
class MaterializedContextItem:
    kind: str
    artifact_id: str
    title: str | None
    path: str | None
    available: bool
    status: str | None
    reason: str | None
    content: str | None = None
    char_count: int = 0
    original_char_count: int = 0
    truncated: bool = False
    error: str | None = None

    def to_prompt_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "artifact_id": self.artifact_id,
            "title": self.title,
            "path": self.path,
            "available": self.available,
            "status": self.status,
            "reason": self.reason,
            "content": self.content,
            "char_count": self.char_count,
            "original_char_count": self.original_char_count,
            "truncated": self.truncated,
            "error": self.error,
        }

    def to_metadata_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "artifact_id": self.artifact_id,
            "title": self.title,
            "path": self.path,
            "available": self.available,
            "status": self.status,
            "reason": self.reason,
            "loaded": self.content is not None,
            "char_count": self.char_count,
            "original_char_count": self.original_char_count,
            "truncated": self.truncated,
            "error": self.error,
        }


@dataclass(frozen=True)
class MaterializedContext:
    required: tuple[MaterializedContextItem, ...]
    max_chars_per_item: int

    def to_prompt_context(self) -> dict[str, Any]:
        return {
            "required": [item.to_prompt_dict() for item in self.required],
            "max_chars_per_item": self.max_chars_per_item,
        }

    def to_metadata(self) -> dict[str, Any]:
        return {
            "required": [item.to_metadata_dict() for item in self.required],
            "required_loaded_count": sum(1 for item in self.required if item.content is not None),
            "required_truncated_count": sum(1 for item in self.required if item.truncated),
            "max_chars_per_item": self.max_chars_per_item,
        }


class ContextMaterializer:
    def __init__(self, *, root_dir: Path, max_chars_per_item: int = DEFAULT_MAX_CHARS_PER_ITEM) -> None:
        if max_chars_per_item < 1:
            raise ContextMaterializerError("max_chars_per_item must be greater than zero")
        self.root_dir = root_dir.resolve()
        self.max_chars_per_item = max_chars_per_item

    def materialize(self, packet: dict[str, Any]) -> MaterializedContext:
        context_inputs = packet.get("context_inputs") or {}
        required_inputs = context_inputs.get("required") or []
        if not isinstance(required_inputs, list):
            raise ContextMaterializerError("`context_inputs.required` must be a list")

        allowed_read_paths = self._allowed_read_paths(packet)
        items: list[MaterializedContextItem] = []
        for raw_item in required_inputs:
            if not isinstance(raw_item, dict):
                raise ContextMaterializerError("`context_inputs.required` entries must be objects")
            items.append(self._materialize_required_item(raw_item, allowed_read_paths))

        return MaterializedContext(required=tuple(items), max_chars_per_item=self.max_chars_per_item)

    def _allowed_read_paths(self, packet: dict[str, Any]) -> tuple[Path, ...]:
        workspace = packet.get("workspace") or {}
        runtime = packet.get("agent_runtime_contract") or {}
        raw_paths = runtime.get("allowed_read_paths") or workspace.get("allowed_read_paths") or []
        if not isinstance(raw_paths, list) or not raw_paths:
            raise ContextMaterializerError("workspace allowed_read_paths must be a non-empty list")
        allowed_paths = [self._resolve_path(Path(str(raw_path))) for raw_path in raw_paths]
        allowed_paths.extend((self.root_dir / dirname).resolve() for dirname in DEV_SHELF_CONTEXT_DIRS)
        return tuple(dict.fromkeys(allowed_paths))

    def _materialize_required_item(
        self,
        raw_item: dict[str, Any],
        allowed_read_paths: tuple[Path, ...],
    ) -> MaterializedContextItem:
        artifact_id = str(raw_item.get("artifact_id") or raw_item.get("kind") or "unknown")
        kind = str(raw_item.get("kind") or "artifact")
        title = raw_item.get("title")
        status = raw_item.get("current_status") or raw_item.get("status")
        reason = raw_item.get("reason")
        available = raw_item.get("available") is True
        raw_path = raw_item.get("path") or raw_item.get("current_path")

        base = {
            "kind": kind,
            "artifact_id": artifact_id,
            "title": str(title) if title is not None else None,
            "path": str(raw_path) if raw_path else None,
            "available": available,
            "status": str(status) if status is not None else None,
            "reason": str(reason) if reason is not None else None,
        }

        if not available:
            return MaterializedContextItem(**base, error="required context is not marked available")
        if not raw_path:
            return MaterializedContextItem(**base, error="required context path is missing")

        path = self._resolve_path(Path(str(raw_path)))
        if not self._is_allowed_path(path, allowed_read_paths) and not self._is_allowed_feedback_path(kind, path):
            raise ContextMaterializerError(f"required context path is outside allowed_read_paths: {path}")
        if not path.exists():
            return MaterializedContextItem(**{**base, "path": str(path)}, error="required context path does not exist")
        if not path.is_file():
            return MaterializedContextItem(**{**base, "path": str(path)}, error="required context path is not a file")

        try:
            content = path.read_text(encoding="utf-8")
        except OSError as exc:
            return MaterializedContextItem(
                **{**base, "path": str(path)},
                error=f"failed to read required context: {exc}",
            )
        except UnicodeDecodeError as exc:
            return MaterializedContextItem(
                **{**base, "path": str(path)},
                error=f"required context is not utf-8 text: {exc}",
            )

        original_char_count = len(content)
        truncated = original_char_count > self.max_chars_per_item
        if truncated:
            content = content[: self.max_chars_per_item]

        return MaterializedContextItem(
            **{**base, "path": str(path)},
            content=content,
            char_count=len(content),
            original_char_count=original_char_count,
            truncated=truncated,
        )

    def _resolve_path(self, path: Path) -> Path:
        if not path.is_absolute():
            path = self.root_dir / path
        return path.expanduser().resolve()

    @staticmethod
    def _is_allowed_path(path: Path, allowed_read_paths: tuple[Path, ...]) -> bool:
        return any(path == allowed_path or allowed_path in path.parents for allowed_path in allowed_read_paths)

    def _is_allowed_feedback_path(self, kind: str, path: Path) -> bool:
        if kind != "feedback" or path.suffix != ".md":
            return False
        try:
            relative = path.relative_to(self.root_dir)
        except ValueError:
            return False
        parts = relative.parts
        return (
            len(parts) >= 5
            and parts[0] == "runs"
            and parts[2] == "artifacts"
            and parts[3] == "workbench-feedback"
        )
