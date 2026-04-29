from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

if __package__ in {None, ""}:
    from runtime_event_sink import utc_now
else:
    from .runtime_event_sink import utc_now


ARTIFACT_RESULT_SCHEMA_VERSION = "1.0"
PATH_FIELDS = ("path", "current_path", "output_path", "target_path")
DEV_SHELF_OUTPUT_DIRS = ("docs",)
IMPLEMENTATION_RESULT_ARTIFACT_ID = "implementation_result"


class ArtifactResultError(ValueError):
    pass


@dataclass(frozen=True)
class OutputPathResult:
    path: str
    exists: bool
    is_file: bool
    allowed: bool
    size_bytes: int | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "path": self.path,
            "exists": self.exists,
            "is_file": self.is_file,
            "allowed": self.allowed,
            "size_bytes": self.size_bytes,
        }


@dataclass(frozen=True)
class OutputArtifactResult:
    artifact_id: str
    title: str | None
    review_required: bool
    status_on_produce: str | None
    current_status: str | None
    declared_paths: tuple[OutputPathResult, ...]
    produced: bool
    missing: bool
    policy_violation: bool
    notes: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "artifact_id": self.artifact_id,
            "title": self.title,
            "review_required": self.review_required,
            "status_on_produce": self.status_on_produce,
            "current_status": self.current_status,
            "declared_paths": [item.to_dict() for item in self.declared_paths],
            "produced": self.produced,
            "missing": self.missing,
            "policy_violation": self.policy_violation,
            "notes": list(self.notes),
        }


@dataclass(frozen=True)
class GatewayArtifactResult:
    schema_version: str
    generated_at: str
    run_id: str | None
    gateway_session_id: str
    status: str
    packet_path: str
    summary: dict[str, Any]
    outputs: tuple[OutputArtifactResult, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "generated_at": self.generated_at,
            "run_id": self.run_id,
            "gateway_session_id": self.gateway_session_id,
            "status": self.status,
            "packet_path": self.packet_path,
            "summary": self.summary,
            "outputs": [item.to_dict() for item in self.outputs],
        }


class ArtifactResultCollector:
    def __init__(self, *, root_dir: Path) -> None:
        self.root_dir = root_dir.resolve()

    def collect(
        self,
        *,
        packet: dict[str, Any],
        packet_path: Path,
        gateway_session_id: str,
        status: str,
    ) -> GatewayArtifactResult:
        outputs = packet.get("outputs_to_produce") or []
        if not isinstance(outputs, list):
            raise ArtifactResultError("`outputs_to_produce` must be a list when present")

        allowed_write_paths = self._allowed_write_paths(packet)
        output_results = tuple(
            self._output_result(item, allowed_write_paths, gateway_status=status)
            for item in outputs
            if isinstance(item, dict)
        )
        summary = {
            "output_count": len(output_results),
            "produced_count": sum(1 for item in output_results if item.produced),
            "missing_count": sum(1 for item in output_results if item.missing),
            "policy_violation_count": sum(1 for item in output_results if item.policy_violation),
            "review_required_count": sum(1 for item in output_results if item.produced and item.review_required),
        }
        return GatewayArtifactResult(
            schema_version=ARTIFACT_RESULT_SCHEMA_VERSION,
            generated_at=utc_now(),
            run_id=packet.get("run_id"),
            gateway_session_id=gateway_session_id,
            status=status,
            packet_path=str(packet_path),
            summary=summary,
            outputs=output_results,
        )

    def materialize_implicit_outputs(
        self,
        *,
        packet: dict[str, Any],
        packet_path: Path,
        session_dir: Path,
        gateway_session_id: str,
        status: str,
    ) -> list[Path]:
        outputs = packet.get("outputs_to_produce") or []
        if not isinstance(outputs, list):
            return []

        allowed_write_paths = self._allowed_write_paths(packet)
        written: list[Path] = []
        for output in outputs:
            if not isinstance(output, dict):
                continue
            artifact_id = str(output.get("artifact_id") or output.get("id") or "")
            if artifact_id != IMPLEMENTATION_RESULT_ARTIFACT_ID:
                continue
            paths = self._declared_paths(output)
            if not paths:
                continue
            target = paths[0]
            if not self._is_allowed_path(target, allowed_write_paths):
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(
                self._render_implementation_result(
                    packet=packet,
                    packet_path=packet_path,
                    session_dir=session_dir,
                    gateway_session_id=gateway_session_id,
                    status=status,
                ),
                encoding="utf-8",
            )
            written.append(target)
        return written

    def write(
        self,
        result: GatewayArtifactResult,
        session_dir: Path,
    ) -> dict[str, Any]:
        json_path = session_dir / "gateway-result.json"
        markdown_path = session_dir / "gateway-result.md"
        json_path.write_text(
            json.dumps(result.to_dict(), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        markdown_path.write_text(self.render_markdown(result), encoding="utf-8")
        return {
            "gateway_result_json": str(json_path),
            "gateway_result_markdown": str(markdown_path),
            "artifact_result_summary": result.summary,
        }

    def render_markdown(self, result: GatewayArtifactResult) -> str:
        lines = [
            "# Gateway Result",
            "",
            f"- schema_version: `{result.schema_version}`",
            f"- run_id: `{result.run_id}`",
            f"- gateway_session_id: `{result.gateway_session_id}`",
            f"- status: `{result.status}`",
            f"- packet_path: `{result.packet_path}`",
            "",
            "## Summary",
            "",
        ]
        for key, value in result.summary.items():
            lines.append(f"- {key}: `{value}`")
        lines.extend(["", "## Outputs", ""])
        if not result.outputs:
            lines.append("- No outputs declared by this packet.")
        for item in result.outputs:
            lines.extend(
                [
                    f"### {item.artifact_id}",
                    "",
                    f"- title: `{item.title}`",
                    f"- review_required: `{item.review_required}`",
                    f"- produced: `{item.produced}`",
                    f"- missing: `{item.missing}`",
                    f"- policy_violation: `{item.policy_violation}`",
                    f"- notes: `{', '.join(item.notes) or 'none'}`",
                ]
            )
            if item.declared_paths:
                lines.append("- declared_paths:")
                for path_result in item.declared_paths:
                    lines.append(
                        f"  - `{path_result.path}` exists={path_result.exists} "
                        f"is_file={path_result.is_file} allowed={path_result.allowed}"
                    )
            lines.append("")
        return "\n".join(lines).rstrip() + "\n"

    def _render_implementation_result(
        self,
        *,
        packet: dict[str, Any],
        packet_path: Path,
        session_dir: Path,
        gateway_session_id: str,
        status: str,
    ) -> str:
        final_reply = self._final_assistant_text(session_dir / "runtime-events.jsonl")
        workspace = packet.get("workspace") if isinstance(packet.get("workspace"), dict) else {}
        runtime = (
            packet.get("agent_runtime_contract")
            if isinstance(packet.get("agent_runtime_contract"), dict)
            else {}
        )
        project_path = workspace.get("project_path") or runtime.get("cwd")
        lines = [
            "# 实现结果",
            "",
            "## 元信息",
            "",
            f"- run_id: `{packet.get('run_id')}`",
            f"- gateway_session_id: `{gateway_session_id}`",
            f"- status: `{status}`",
            f"- packet_path: `{packet_path}`",
            f"- project_path: `{project_path or '-'}`",
            f"- runtime_events: `{session_dir / 'runtime-events.jsonl'}`",
            "",
            "## Agent 最终回复",
            "",
            final_reply or "未捕获到 assistant 最终回复；请查看 runtime-events.jsonl。",
            "",
            "## 说明",
            "",
            "- 本文件由 dev-shelf Gateway 在 execution 结束时生成，用于把真实项目实现结果登记回 run-state。",
            "- 修改文件、验证方式、预览方式和遗留问题以 Agent 最终回复为准。",
        ]
        return "\n".join(lines).rstrip() + "\n"

    def _final_assistant_text(self, runtime_events_path: Path) -> str:
        if not runtime_events_path.is_file():
            return ""

        snapshots: list[str] = []
        deltas: list[str] = []
        try:
            with runtime_events_path.open("r", encoding="utf-8") as fh:
                for raw_line in fh:
                    line = raw_line.strip()
                    if not line:
                        continue
                    try:
                        event = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    raw = event.get("raw") if isinstance(event, dict) else None
                    if not isinstance(raw, dict):
                        continue
                    self._collect_assistant_text_snapshots(raw, snapshots, deltas)
        except OSError:
            return ""

        if snapshots:
            return max(snapshots, key=len).strip()
        return "".join(deltas).strip()

    def _collect_assistant_text_snapshots(self, raw: dict[str, Any], snapshots: list[str], deltas: list[str]) -> None:
        assistant_event = raw.get("assistantMessageEvent")
        has_assistant_event = isinstance(assistant_event, dict)
        if has_assistant_event and assistant_event.get("type") == "text_delta":
            assistant_delta = assistant_event.get("delta")
            if isinstance(assistant_delta, str):
                deltas.append(assistant_delta)

        if raw.get("type") == "text_delta":
            delta = raw.get("delta")
            if isinstance(delta, str):
                deltas.append(delta)

        if isinstance(assistant_event, dict):
            message = assistant_event.get("partial")
        else:
            message = raw.get("message")
        if not isinstance(message, dict):
            return
        if message.get("role") != "assistant" and not has_assistant_event:
            return

        content = message.get("content")
        if not isinstance(content, list):
            return
        text_parts = [
            item.get("text")
            for item in content
            if isinstance(item, dict)
            and item.get("type") == "text"
            and isinstance(item.get("text"), str)
        ]
        if text_parts:
            snapshots.append("\n\n".join(text_parts))

    def _output_result(
        self,
        output: dict[str, Any],
        allowed_write_paths: tuple[Path, ...],
        *,
        gateway_status: str,
    ) -> OutputArtifactResult:
        artifact_id = str(output.get("artifact_id") or output.get("id") or "unknown")
        declared_paths = tuple(self._path_result(path, allowed_write_paths) for path in self._declared_paths(output))
        notes: list[str] = []
        if not declared_paths:
            notes.append("no_path_declared")

        policy_violation = any(path.exists and not path.allowed for path in declared_paths)
        if policy_violation:
            notes.append("declared_output_exists_outside_allowed_write_paths")

        produced = any(path.exists and path.is_file and path.allowed for path in declared_paths)
        if gateway_status != "completed":
            if produced:
                notes.append("existing_output_ignored_because_gateway_not_completed")
            produced = False
        missing = bool(declared_paths) and not produced
        if missing:
            notes.append("declared_output_not_found_in_allowed_write_paths")

        return OutputArtifactResult(
            artifact_id=artifact_id,
            title=str(output.get("title")) if output.get("title") is not None else None,
            review_required=output.get("review_required", True) is not False,
            status_on_produce=str(output.get("status_on_produce")) if output.get("status_on_produce") else None,
            current_status=str(output.get("current_status")) if output.get("current_status") is not None else None,
            declared_paths=declared_paths,
            produced=produced,
            missing=missing,
            policy_violation=policy_violation,
            notes=tuple(notes),
        )

    def _declared_paths(self, output: dict[str, Any]) -> tuple[Path, ...]:
        paths: list[Path] = []
        for field in PATH_FIELDS:
            value = output.get(field)
            if isinstance(value, str) and value:
                paths.append(self._resolve_path(Path(value)))
        target_paths = output.get("target_paths")
        if isinstance(target_paths, list):
            for value in target_paths:
                if isinstance(value, str) and value:
                    paths.append(self._resolve_path(Path(value)))

        deduped: list[Path] = []
        seen: set[str] = set()
        for path in paths:
            key = str(path)
            if key not in seen:
                deduped.append(path)
                seen.add(key)
        return tuple(deduped)

    def _path_result(self, path: Path, allowed_write_paths: tuple[Path, ...]) -> OutputPathResult:
        exists = path.exists()
        is_file = path.is_file() if exists else False
        size_bytes = path.stat().st_size if is_file else None
        return OutputPathResult(
            path=str(path),
            exists=exists,
            is_file=is_file,
            allowed=self._is_allowed_path(path, allowed_write_paths),
            size_bytes=size_bytes,
        )

    def _allowed_write_paths(self, packet: dict[str, Any]) -> tuple[Path, ...]:
        workspace = packet.get("workspace") or {}
        runtime = packet.get("agent_runtime_contract") or {}
        raw_paths = runtime.get("allowed_write_paths") or workspace.get("allowed_write_paths") or []
        if not isinstance(raw_paths, list):
            raise ArtifactResultError("workspace allowed_write_paths must be a list")
        allowed_paths = [self._resolve_path(Path(str(raw_path))) for raw_path in raw_paths]
        allowed_paths.extend((self.root_dir / dirname).resolve() for dirname in DEV_SHELF_OUTPUT_DIRS)
        return tuple(dict.fromkeys(allowed_paths))

    def _resolve_path(self, path: Path) -> Path:
        if not path.is_absolute():
            path = self.root_dir / path
        return path.expanduser().resolve()

    @staticmethod
    def _is_allowed_path(path: Path, allowed_paths: tuple[Path, ...]) -> bool:
        return any(path == allowed_path or allowed_path in path.parents for allowed_path in allowed_paths)
