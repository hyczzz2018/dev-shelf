from __future__ import annotations

import json
import re
import subprocess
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
QUICK_DEPLOY_GUIDE_ARTIFACT_ID = "quick_deploy_guide"
EVIDENCE_SCHEMA_VERSION = "1.0"
EVIDENCE_TIMEOUT_SECONDS = 5.0
EVIDENCE_MAX_LINES = 120
EVIDENCE_MAX_CHARS = 12000
RUNNING_SERVICE_EVENT_TYPES = {
    "running_service",
    "service_started",
    "service_report",
    "dev_server_started",
}
TEST_COMMAND_RE = re.compile(
    r"(?P<command>\b(?:npm|pnpm|yarn|bun|pytest|ruff|mypy|tox|uv|python|python3|go|cargo|make|pytest)\b"
    r"[^\n`]*\b(?:test|pytest|build|lint|check|run|vet|fmt|clippy)[^\n`]*)",
    re.IGNORECASE,
)
NO_TEST_RE = re.compile(r"(未运行|未执行|没有运行|not run|not executed|skipped).{0,16}(测试|test)", re.IGNORECASE)
UNFINISHED_RE = re.compile(r"(未完成|遗留|风险|待办|TODO|follow[- ]?up)", re.IGNORECASE)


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
    execution_evidence: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        payload = {
            "schema_version": self.schema_version,
            "generated_at": self.generated_at,
            "run_id": self.run_id,
            "gateway_session_id": self.gateway_session_id,
            "status": self.status,
            "packet_path": self.packet_path,
            "summary": self.summary,
            "outputs": [item.to_dict() for item in self.outputs],
        }
        if self.execution_evidence is not None:
            payload["execution_evidence"] = self.execution_evidence
        return payload


def collect_execution_evidence(
    packet: dict[str, Any],
    *,
    final_reply: str | None = None,
) -> dict[str, Any]:
    project_path = _project_path_from_packet(packet)
    verification = _verification_from_text(final_reply)
    unfinished = _unfinished_from_text(final_reply)
    evidence: dict[str, Any] = {
        "schema_version": EVIDENCE_SCHEMA_VERSION,
        "project_path": str(project_path) if project_path else None,
        "status": "missing_project_path",
        "changed_files": [],
        "git": {
            "available": False,
            "inside_work_tree": False,
            "status_short": [],
            "diff_stat": "",
            "cached_diff_stat": "",
            "error": None,
        },
        "verification": verification,
        "unfinished": unfinished,
        "notes": [],
    }
    notes = evidence["notes"]
    if project_path is None:
        notes.append("证据缺失：packet 未提供 workspace.project_path 或 agent_runtime_contract.cwd。")
        return evidence
    if not project_path.exists() or not project_path.is_dir():
        evidence["status"] = "project_path_missing"
        notes.append(f"证据缺失：project_path 不存在或不是目录：{project_path}")
        return evidence

    git_probe = _run_git(project_path, "rev-parse", "--is-inside-work-tree")
    if git_probe["status"] == "missing_git":
        evidence["status"] = "git_unavailable"
        evidence["git"]["error"] = git_probe["error"]
        notes.append("证据缺失：当前环境无法执行 git。")
        return evidence
    if git_probe["returncode"] != 0 or git_probe["stdout"].strip() != "true":
        evidence["status"] = "no_git_repository"
        evidence["git"]["available"] = True
        evidence["git"]["error"] = git_probe["stderr"] or git_probe["stdout"] or git_probe["error"]
        notes.append("证据缺失：project_path 不是 git work tree，无法读取 diff。")
        return evidence

    evidence["git"]["available"] = True
    evidence["git"]["inside_work_tree"] = True
    status_result = _run_git(project_path, "status", "--short")
    diff_result = _run_git(project_path, "diff", "--stat", "--")
    cached_diff_result = _run_git(project_path, "diff", "--cached", "--stat", "--")
    if status_result["returncode"] != 0:
        evidence["status"] = "git_status_failed"
        evidence["git"]["error"] = status_result["stderr"] or status_result["stdout"] or status_result["error"]
        notes.append("证据缺失：git status 读取失败。")
        return evidence

    status_lines = _limited_lines(status_result["stdout"])
    evidence["git"]["status_short"] = status_lines
    evidence["changed_files"] = [_parse_status_line(line) for line in status_lines if line.strip()]
    evidence["git"]["diff_stat"] = _limit_text(diff_result["stdout"]) if diff_result["returncode"] == 0 else ""
    evidence["git"]["cached_diff_stat"] = (
        _limit_text(cached_diff_result["stdout"]) if cached_diff_result["returncode"] == 0 else ""
    )
    if diff_result["returncode"] != 0:
        notes.append("git diff --stat 读取失败。")
    if cached_diff_result["returncode"] != 0:
        notes.append("git diff --cached --stat 读取失败。")
    if evidence["changed_files"]:
        evidence["status"] = "collected"
    else:
        evidence["status"] = "collected_no_changes"
        notes.append("git status 未发现文件级改动。")
    return evidence


def collect_running_services(runtime_events_path: Path) -> list[dict[str, Any]]:
    if not runtime_events_path.is_file():
        return []

    services: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str]] = set()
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
                service = running_service_from_raw_event(raw)
                if service is None:
                    continue
                key = (
                    str(service.get("service_name") or ""),
                    str(service.get("url") or ""),
                    str(service.get("command") or ""),
                )
                if key in seen:
                    continue
                seen.add(key)
                services.append(service)
    except OSError:
        return []
    return services


def running_service_from_raw_event(raw: dict[str, Any]) -> dict[str, Any] | None:
    raw_type = str(raw.get("type") or raw.get("event") or raw.get("kind") or "")
    source = raw
    if raw_type not in RUNNING_SERVICE_EVENT_TYPES:
        for key in ("service", "running_service", "service_report"):
            nested = raw.get(key)
            if isinstance(nested, dict):
                source = nested
                break
        else:
            return None

    service_name = _string_field(source, "service_name", "name", "label") or "运行服务"
    kind = _string_field(source, "service_kind", "kind")
    url = _string_field(source, "url", "browser_url", "local_url", "base_url")
    command = _string_field(source, "command", "cmd", "start_command")
    cwd = _string_field(source, "cwd", "command_cwd", "working_directory")
    log_path = _string_field(source, "log_path", "log")
    port = _port_field(source.get("port"))
    if port is None and url:
        port_match = re.search(r":(\d{2,5})(?:/|$)", url)
        if port_match:
            port = _port_field(port_match.group(1))

    if not any([url, port, command]):
        return None
    return {
        "service_name": service_name,
        "kind": kind,
        "url": url,
        "port": port,
        "command": command,
        "cwd": cwd,
        "log_path": log_path,
        "source": _string_field(raw, "source") or raw_type or "runtime_event",
    }


def _string_field(source: dict[str, Any], *keys: str) -> str | None:
    for key in keys:
        value = source.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def _port_field(value: Any) -> int | None:
    if isinstance(value, int):
        return value if 1 <= value <= 65535 else None
    if isinstance(value, str) and value.isdigit():
        port = int(value)
        return port if 1 <= port <= 65535 else None
    return None


def render_execution_evidence_markdown(evidence: dict[str, Any]) -> list[str]:
    git = evidence.get("git") if isinstance(evidence.get("git"), dict) else {}
    verification = evidence.get("verification") if isinstance(evidence.get("verification"), dict) else {}
    changed_files = evidence.get("changed_files") if isinstance(evidence.get("changed_files"), list) else []
    unfinished = evidence.get("unfinished") if isinstance(evidence.get("unfinished"), list) else []
    notes = evidence.get("notes") if isinstance(evidence.get("notes"), list) else []
    lines = [
        "## 可验证证据",
        "",
        f"- evidence_status: `{evidence.get('status') or 'unknown'}`",
        f"- project_path: `{evidence.get('project_path') or '-'}`",
        "",
        "### 文件级改动",
        "",
    ]
    if changed_files:
        for item in changed_files:
            if isinstance(item, dict):
                lines.append(f"- `{item.get('path') or '-'}` ({item.get('status') or '-'})")
    else:
        lines.append("- 未从 git status 捕获到文件级改动。")

    lines.extend(["", "### Git diff 摘要", ""])
    diff_stat = str(git.get("diff_stat") or "").strip()
    cached_diff_stat = str(git.get("cached_diff_stat") or "").strip()
    if diff_stat:
        lines.extend(["未暂存改动：", "", "```text", diff_stat, "```"])
    if cached_diff_stat:
        if diff_stat:
            lines.append("")
        lines.extend(["已暂存改动：", "", "```text", cached_diff_stat, "```"])
    if not diff_stat and not cached_diff_stat:
        lines.append("- 未捕获到 git diff 摘要；未跟踪文件可能只出现在文件级改动中。")

    lines.extend(["", "### 验证情况", ""])
    lines.append(f"- verification_status: `{verification.get('status') or 'not_captured'}`")
    commands = verification.get("commands") if isinstance(verification.get("commands"), list) else []
    result_lines = verification.get("results") if isinstance(verification.get("results"), list) else []
    if commands:
        lines.append("- 测试/验证命令：")
        for command in commands:
            lines.append(f"  - `{command}`")
    else:
        lines.append("- 未从最终回复中捕获到测试/验证命令。")
    if result_lines:
        lines.append("- 测试/验证结果记录：")
        for result_line in result_lines:
            lines.append(f"  - {result_line}")
    note = verification.get("note")
    if note:
        lines.append(f"- 说明：{note}")

    lines.extend(["", "### 未完成事项 / 风险", ""])
    if unfinished:
        for item in unfinished:
            lines.append(f"- {item}")
    elif notes:
        for item in notes:
            lines.append(f"- {item}")
    else:
        lines.append("- 未捕获到明确的未完成事项；仍需结合 diff 与验收标准复查。")
    return lines


def _project_path_from_packet(packet: dict[str, Any]) -> Path | None:
    workspace = packet.get("workspace") if isinstance(packet.get("workspace"), dict) else {}
    runtime = (
        packet.get("agent_runtime_contract")
        if isinstance(packet.get("agent_runtime_contract"), dict)
        else {}
    )
    raw_path = workspace.get("project_path") or runtime.get("cwd")
    if not isinstance(raw_path, str) or not raw_path.strip():
        return None
    return Path(raw_path).expanduser().resolve()


def _run_git(project_path: Path, *args: str) -> dict[str, Any]:
    try:
        result = subprocess.run(
            ("git", *args),
            cwd=project_path,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=EVIDENCE_TIMEOUT_SECONDS,
            check=False,
        )
    except FileNotFoundError as exc:
        return {"status": "missing_git", "returncode": 127, "stdout": "", "stderr": "", "error": str(exc)}
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"status": "error", "returncode": 1, "stdout": "", "stderr": "", "error": str(exc)}
    return {
        "status": "completed",
        "returncode": result.returncode,
        "stdout": _limit_text(result.stdout),
        "stderr": _limit_text(result.stderr),
        "error": None,
    }


def _parse_status_line(line: str) -> dict[str, str]:
    status = line[:2].strip() or "?"
    path = line[3:] if len(line) > 3 else line.strip()
    if " -> " in path:
        path = path.split(" -> ", 1)[1]
    return {"status": status, "path": path.strip(), "raw": line}


def _verification_from_text(text: str | None) -> dict[str, Any]:
    if not text:
        return {
            "status": "not_captured",
            "commands": [],
            "results": [],
            "note": "未捕获到 Agent 最终回复中的验证信息；不要视为验证通过。",
        }
    commands: list[str] = []
    seen_commands: set[str] = set()
    results: list[str] = []
    for line in text.splitlines():
        stripped = line.strip().strip("-* ")
        if not stripped:
            continue
        if NO_TEST_RE.search(stripped):
            results.append(stripped)
        for match in TEST_COMMAND_RE.finditer(stripped):
            command = match.group("command").strip()
            if command and command not in seen_commands:
                seen_commands.add(command)
                commands.append(command)
        lowered = stripped.lower()
        if (
            "pass" in lowered
            or "fail" in lowered
            or "通过" in stripped
            or "失败" in stripped
            or "验证" in stripped
            or "测试" in stripped
        ):
            if stripped not in results:
                results.append(stripped)
    if commands or results:
        status = "reported_not_run" if any(NO_TEST_RE.search(item) for item in results) else "reported_by_agent"
        return {
            "status": status,
            "commands": commands[:20],
            "results": results[:20],
            "note": "验证信息来自 Agent 最终回复，未由 Gateway 独立重新执行。",
        }
    return {
        "status": "not_captured",
        "commands": [],
        "results": [],
        "note": "未从 Agent 最终回复中捕获到验证命令或结果；不要视为验证通过。",
    }


def _unfinished_from_text(text: str | None) -> list[str]:
    if not text:
        return []
    items: list[str] = []
    for line in text.splitlines():
        stripped = line.strip().strip("-* ")
        if stripped and UNFINISHED_RE.search(stripped):
            items.append(stripped)
    return items[:20]


def _limit_text(text: str) -> str:
    if len(text) <= EVIDENCE_MAX_CHARS:
        return text.strip()
    return text[:EVIDENCE_MAX_CHARS].rstrip() + "\n... truncated ..."


def _limited_lines(text: str) -> list[str]:
    lines = text.splitlines()
    if len(lines) <= EVIDENCE_MAX_LINES:
        return lines
    return lines[:EVIDENCE_MAX_LINES] + [f"... truncated {len(lines) - EVIDENCE_MAX_LINES} more lines ..."]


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
        session_dir: Path | None = None,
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
        execution_evidence = None
        if self._should_collect_execution_evidence(packet, outputs):
            final_reply = self._final_assistant_text(session_dir / "runtime-events.jsonl") if session_dir else None
            execution_evidence = collect_execution_evidence(packet, final_reply=final_reply)
            summary["execution_evidence_status"] = execution_evidence.get("status")
            summary["changed_file_count"] = len(execution_evidence.get("changed_files") or [])
            verification = execution_evidence.get("verification")
            if isinstance(verification, dict):
                summary["verification_status"] = verification.get("status")
        return GatewayArtifactResult(
            schema_version=ARTIFACT_RESULT_SCHEMA_VERSION,
            generated_at=utc_now(),
            run_id=packet.get("run_id"),
            gateway_session_id=gateway_session_id,
            status=status,
            packet_path=str(packet_path),
            summary=summary,
            outputs=output_results,
            execution_evidence=execution_evidence,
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
        renderers = {
            IMPLEMENTATION_RESULT_ARTIFACT_ID: self._render_implementation_result,
            QUICK_DEPLOY_GUIDE_ARTIFACT_ID: self._render_quick_deploy_guide,
        }
        for output in outputs:
            if not isinstance(output, dict):
                continue
            artifact_id = str(output.get("artifact_id") or output.get("id") or "")
            renderer = renderers.get(artifact_id)
            if renderer is None:
                continue
            paths = self._declared_paths(output)
            if not paths:
                continue
            target = paths[0]
            if not self._is_allowed_path(target, allowed_write_paths):
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(
                renderer(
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
        execution_evidence = collect_execution_evidence(packet, final_reply=final_reply)
        project_path = execution_evidence.get("project_path")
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
        ]
        lines.extend(render_execution_evidence_markdown(execution_evidence))
        lines.extend(
            [
                "",
                "## Agent 最终回复（补充）",
                "",
                final_reply or "未捕获到 assistant 最终回复；请查看 runtime-events.jsonl。",
                "",
                "## 说明",
                "",
                "- 本文件由 dev-shelf Gateway 在 execution 结束时生成，用于把真实项目实现结果登记回 run-state。",
                "- 文件改动证据来自 git status/diff；验证命令与未完成事项若存在，则来自 Agent 最终回复摘录。",
                "- 如果本文件记录了证据缺失，复查阶段不能把本轮视为已验证通过。",
            ]
        )
        return "\n".join(lines).rstrip() + "\n"

    def _render_quick_deploy_guide(
        self,
        *,
        packet: dict[str, Any],
        packet_path: Path,
        session_dir: Path,
        gateway_session_id: str,
        status: str,
    ) -> str:
        runtime_events_path = session_dir / "runtime-events.jsonl"
        final_reply = self._final_assistant_text(runtime_events_path)
        project_path = _project_path_from_packet(packet)
        services = collect_running_services(runtime_events_path)
        lines = [
            "# 快速部署文档",
            "",
            "## 元信息",
            "",
            f"- run_id: `{packet.get('run_id')}`",
            f"- gateway_session_id: `{gateway_session_id}`",
            f"- status: `{status}`",
            f"- packet_path: `{packet_path}`",
            f"- project_path: `{project_path or '-'}`",
            f"- runtime_events: `{runtime_events_path}`",
            "",
            "## 环境准备",
            "",
        ]
        lines.extend(self._environment_setup_lines(project_path))
        lines.extend(["", "## 快速启动 / 部署", ""])
        lines.extend(self._quick_start_lines(project_path))
        lines.extend(["", "## 本轮运行服务", ""])
        if services:
            for service in services:
                lines.extend(self._service_lines(service))
        else:
            lines.append("- 本轮未捕获到 pi-agent 明确报告的运行服务。")
        lines.extend(
            [
                "",
                "## 验证入口",
                "",
                "- 优先按 implementation_result 中的验证命令复查。",
                "- 如本文件列出本轮运行服务，可直接访问对应 `url`；浏览器地址应使用 127.0.0.1 或 localhost。",
                "- 若服务未启动，请先在对应工作目录运行上方启动命令。",
                "",
                "## Agent 最终回复（部署相关补充）",
                "",
                final_reply or "未捕获到 assistant 最终回复；请查看 runtime-events.jsonl。",
                "",
                "## 说明",
                "",
                "- Workbench 不再根据项目目录自动猜测预览地址；只有 pi-agent 明确报告的运行服务才会展示为可直接预览入口。",
                "- 本文件由 dev-shelf Gateway 在 execution 结束时生成，用于绑定本轮 run 的部署和预览信息。",
            ]
        )
        return "\n".join(lines).rstrip() + "\n"

    def _environment_setup_lines(self, project_path: Path | None) -> list[str]:
        if project_path is None:
            return ["- 未记录 project_path；请以 execution_todo_json 和项目 README 为准。"]
        if not project_path.exists():
            return [f"- project_path 不存在：`{project_path}`"]

        lines: list[str] = [f"- 工作目录：`{project_path}`"]
        package_json = self._load_project_package_json(project_path)
        if package_json is not None:
            package_manager = self._package_manager_for_project(project_path)
            install_command = {
                "pnpm": "pnpm install",
                "yarn": "yarn install",
                "bun": "bun install",
            }.get(package_manager, "npm install")
            lines.extend(
                [
                    "- 检测到 Node.js 项目：`package.json`",
                    f"- 建议安装依赖：`{install_command}`",
                ]
            )
        if (project_path / "requirements.txt").is_file():
            lines.append("- 检测到 Python requirements：`python3 -m pip install -r requirements.txt`")
        if (project_path / "pyproject.toml").is_file():
            lines.append("- 检测到 Python pyproject：按项目工具链运行 `pip install -e .` 或对应包管理命令。")
        if len(lines) == 1:
            lines.append("- 未检测到标准依赖清单；请以项目 README 或本轮实现说明为准。")
        return lines

    def _quick_start_lines(self, project_path: Path | None) -> list[str]:
        if project_path is None or not project_path.exists():
            return ["- 未能生成启动命令；请查看项目 README 和 Agent 最终回复。"]

        lines: list[str] = []
        package_json = self._load_project_package_json(project_path)
        if package_json is not None:
            package_manager = self._package_manager_for_project(project_path)
            scripts = package_json.get("scripts") if isinstance(package_json.get("scripts"), dict) else {}
            for script_name in ["dev", "start", "preview", "build", "test"]:
                if isinstance(scripts.get(script_name), str):
                    lines.append(f"- `{self._run_script_command(package_manager, script_name)}`")
            if lines:
                return lines
        if (project_path / "index.html").is_file():
            return ["- `python3 -m http.server 4173 --bind 127.0.0.1`"]
        return ["- 未检测到标准启动脚本；请查看项目 README 和 Agent 最终回复。"]

    def _service_lines(self, service: dict[str, Any]) -> list[str]:
        lines = [f"### {service.get('service_name') or '运行服务'}", ""]
        fields = [
            ("kind", service.get("kind")),
            ("url", service.get("url")),
            ("port", service.get("port")),
            ("command", service.get("command")),
            ("cwd", service.get("cwd")),
            ("log_path", service.get("log_path")),
            ("source", service.get("source")),
        ]
        for key, value in fields:
            if value not in {None, ""}:
                lines.append(f"- {key}: `{value}`")
        lines.append("")
        return lines

    def _load_project_package_json(self, project_path: Path) -> dict[str, Any] | None:
        package_json_path = project_path / "package.json"
        if not package_json_path.is_file():
            return None
        try:
            payload = json.loads(package_json_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None
        return payload if isinstance(payload, dict) else None

    def _package_manager_for_project(self, project_path: Path) -> str:
        if (project_path / "pnpm-lock.yaml").is_file():
            return "pnpm"
        if (project_path / "yarn.lock").is_file():
            return "yarn"
        if (project_path / "bun.lockb").is_file() or (project_path / "bun.lock").is_file():
            return "bun"
        return "npm"

    def _run_script_command(self, package_manager: str, script_name: str) -> str:
        if package_manager == "yarn":
            return f"yarn run {script_name}"
        if package_manager == "bun":
            return f"bun run {script_name}"
        return f"{package_manager} run {script_name}"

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

    @staticmethod
    def _should_collect_execution_evidence(packet: dict[str, Any], outputs: Any) -> bool:
        if packet.get("stage") == "execution" or packet.get("target") == "stage.execution":
            return True
        if not isinstance(outputs, list):
            return False
        return any(
            isinstance(item, dict)
            and str(item.get("artifact_id") or item.get("id") or "") == IMPLEMENTATION_RESULT_ARTIFACT_ID
            for item in outputs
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
