#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from argparse import Namespace
from pathlib import Path
from typing import Any

import dev_shelf_init_run as init_run
import dev_shelf_runner as runner
import dev_shelf_manifest_executor as executor
import dev_shelf_run_files as run_files
import dev_shelf_workspace as workspace_contract


class StartProjectError(ValueError):
    pass


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def dump_json(data: dict[str, Any], pretty: bool = True) -> str:
    kwargs: dict[str, Any] = {"ensure_ascii": False}
    if pretty:
        kwargs["indent"] = 2
    return json.dumps(data, **kwargs)


def require_intake_fields(intake: dict[str, Any]) -> None:
    required = ["schema_version", "project_name", "project_slug", "request_summary", "requirement_draft"]
    missing = [field for field in required if not intake.get(field)]
    if missing:
        raise StartProjectError(f"missing intake field(s): {', '.join(missing)}")
    if intake["schema_version"] != "1.0":
        raise StartProjectError("intake schema_version must be 1.0")


def resolve_intake_task_type(intake: dict[str, Any]) -> dict[str, Any]:
    raw_task_type = intake.get("task_type") or "general"
    suggested_task_type = intake.get("suggested_task_type")
    task_type_status = intake.get("task_type_status")

    if task_type_status not in init_run.TASK_TYPE_STATUSES:
        if suggested_task_type:
            task_type_status = "tentative"
        elif raw_task_type != "general":
            task_type_status = "confirmed"
        else:
            task_type_status = "tentative"

    if task_type_status == "tentative":
        if not suggested_task_type and raw_task_type != "general":
            suggested_task_type = raw_task_type
        effective_task_type = "general"
    else:
        effective_task_type = raw_task_type if raw_task_type != "general" else (suggested_task_type or "general")
        suggested_task_type = suggested_task_type or effective_task_type

    suggested_task_type = suggested_task_type or effective_task_type

    task_type_reason = intake.get("task_type_reason")
    task_type_description = (
        intake.get("task_type_description")
        or init_run.task_type_description_for(suggested_task_type or effective_task_type)
    )
    return {
        "effective_task_type": effective_task_type,
        "suggested_task_type": suggested_task_type,
        "task_type_status": task_type_status,
        "task_type_reason": task_type_reason,
        "task_type_description": task_type_description,
    }


def resolve_intake_project_context(intake: dict[str, Any]) -> dict[str, Any]:
    project_context = intake.get("project_context") or "unknown"
    if project_context not in init_run.PROJECT_CONTEXTS:
        raise StartProjectError(f"unsupported project_context: {project_context}")

    requires_existing_project_analysis = bool(
        intake.get("requires_existing_project_analysis", False)
    )
    if project_context == "existing_project":
        requires_existing_project_analysis = True

    return {
        "project_context": project_context,
        "requires_existing_project_analysis": requires_existing_project_analysis,
    }


def render_requirement_draft(intake: dict[str, Any]) -> str:
    task_type_context = resolve_intake_task_type(intake)
    project_context = resolve_intake_project_context(intake)
    workspace = workspace_contract.normalize_workspace(
        intake.get("workspace"),
        project_context["project_context"],
    )
    lines = [
        f"# 需求草稿：{intake['project_name']}",
        "",
        "## 一句话摘要",
        "",
        intake["request_summary"].strip(),
        "",
        "## 原始需求草稿",
        "",
        intake["requirement_draft"].strip(),
        "",
    ]

    lines.extend(["## AI 初步任务分类", ""])
    if task_type_context["task_type_status"] == "tentative":
        lines.append(f"- 建议分类：{task_type_context['suggested_task_type'] or 'general'}")
        lines.append("- 当前状态：待确认")
        lines.append("- 当前生效分类：general")
        lines.append("- 说明：在任务分类确认前，先按 general 启动，避免过早绑定流程。")
    else:
        lines.append(f"- 已确认分类：{task_type_context['effective_task_type']}")
        lines.append("- 当前状态：已确认")

    if task_type_context["task_type_description"]:
        lines.append(f"- 分类简介：{task_type_context['task_type_description']}")
    if task_type_context["task_type_reason"]:
        lines.append(f"- 判断依据：{task_type_context['task_type_reason']}")
    lines.append("")

    lines.extend(["## 项目上下文", ""])
    lines.append(f"- 项目上下文：{project_context['project_context']}")
    lines.append(
        "- 是否需要现有项目分析："
        + ("是" if project_context["requires_existing_project_analysis"] else "否")
    )
    if project_context["requires_existing_project_analysis"]:
        lines.append("- 说明：进入 spec 前必须先产出 `existing_project_analysis`。")
    lines.append("")

    if workspace is not None:
        lines.extend(["## Workspace", ""])
        lines.append(f"- 类型：{workspace.get('kind')}")
        if workspace.get("root_path"):
            lines.append(f"- root_path：`{workspace['root_path']}`")
        if workspace.get("project_path"):
            lines.append(f"- project_path：`{workspace['project_path']}`")
        if workspace.get("existing_project_path"):
            lines.append(f"- existing_project_path：`{workspace['existing_project_path']}`")
        lines.append(
            "- 是否允许创建项目目录："
            + ("是" if workspace.get("allow_create_project_dir") else "否")
        )
        lines.append(f"- allowed_read_paths：{', '.join(workspace.get('allowed_read_paths') or []) or '未设置'}")
        lines.append(f"- allowed_write_paths：{', '.join(workspace.get('allowed_write_paths') or []) or '未设置'}")
        lines.append(f"- 确认状态：{workspace.get('confirmation_status', 'unconfirmed')}")
        lines.append("")

    notes = intake.get("notes") or []
    if notes:
        lines.extend(["## 补充说明", ""])
        for item in notes:
            lines.append(f"- {item}")
        lines.append("")

    constraints = intake.get("constraints") or []
    if constraints:
        lines.extend(["## 当前约束", ""])
        for item in constraints:
            lines.append(f"- {item}")
        lines.append("")

    lines.extend(
        [
            "## 当前阶段",
            "",
            "这还是需求草稿，尚未形成需求确认清单。",
            "",
        ]
    )
    return "\n".join(lines)


def write_run_readme(
    run_dir: Path,
    *,
    intake: dict[str, Any],
    run_state_path: Path,
    packet_md_path: Path,
    requirement_draft_path: Path,
) -> None:
    content = "\n".join(
        [
            f"# Run: {intake['project_name']}",
            "",
            "## 文件",
            "",
            f"- run state: `{run_state_path.name}`",
            f"- project docs: `{requirement_draft_path.parent}`",
            f"- first packet: `{packet_md_path.relative_to(run_dir)}`",
            "- packets: `packets/`，保存每一轮执行包的 `.json` 与 `.md` 配对文件。",
            "- events: `events/`，保存按递增编号落盘的 state event。",
            "- artifacts: `artifacts/`，保存与单次 run 强绑定的运行期文件。",
            "",
            "## 约定",
            "",
            "- 文档类 artifact 默认保存在 `docs/<project_slug>/`，并在 `run-state.json` 中记录真实路径。",
            "- packet 文件使用 run 内递增编号，例如 `0001-execution-packet.json`。",
            "- event 文件使用 run 内递增编号加语义后缀，例如 `0001-spec-approved.json`。",
            "",
            "## 下一步",
            "",
            f"读取 `{packet_md_path.relative_to(run_dir)}`，按里面的 references 和 outputs 推进。",
            "产出 artifact 后，用 `dev_shelf_state_updater.py --record-event` 归档事件，再写回状态。",
            "需要生成下一轮 packet 时，用 `dev_shelf_runner.py --write-packet-pair` 写入 `packets/`。",
            "",
        ]
    )
    (run_dir / "README.md").write_text(content, encoding="utf-8")


def existing_project_conflict(root: Path, project_slug: str, project_name: str) -> str | None:
    docs_dir = root / "docs" / project_slug
    if docs_dir.exists():
        return f"项目 slug `{project_slug}` 已存在文档目录：{docs_dir}"

    runs_dir = root / "runs"
    if not runs_dir.is_dir():
        return None

    normalized_name = project_name.strip().lower()
    for run_state_path in sorted(runs_dir.glob("*/run-state.json")):
        try:
            state = load_json(run_state_path)
        except (OSError, json.JSONDecodeError):
            continue
        existing_name = state.get("project_name")
        if not isinstance(existing_name, str):
            continue
        if existing_name.strip().lower() == normalized_name or init_run.slugify(existing_name) == project_slug:
            run_id = state.get("run_id") or run_state_path.parent.name
            return f"项目名或 slug 已被 run `{run_id}` 使用。"
    return None


def build_init_args(
    intake: dict[str, Any],
    *,
    requirement_draft_path: Path,
    run_id: str | None,
) -> Namespace:
    task_type_context = resolve_intake_task_type(intake)
    project_context = resolve_intake_project_context(intake)
    return Namespace(
        project_name=intake["project_name"],
        request_summary=intake["request_summary"],
        requirement_draft=str(requirement_draft_path),
        requirement_confirmation=None,
        task_type=task_type_context["effective_task_type"],
        suggested_task_type=task_type_context["suggested_task_type"],
        task_type_status=task_type_context["task_type_status"],
        task_type_reason=task_type_context["task_type_reason"],
        task_type_description=task_type_context["task_type_description"],
        project_context=project_context["project_context"],
        requires_existing_project_analysis=project_context["requires_existing_project_analysis"],
        workspace=intake.get("workspace"),
        mode=intake.get("mode") or "standard",
        run_id=run_id,
        requirement_confirmed=False,
        output=None,
        pretty=True,
    )


def start_project(intake: dict[str, Any], root: Path, run_id: str | None) -> dict[str, Any]:
    require_intake_fields(intake)
    task_type_context = resolve_intake_task_type(intake)
    project_context = resolve_intake_project_context(intake)

    project_slug = intake["project_slug"]
    docs_dir = root / "docs" / project_slug
    conflict = existing_project_conflict(root, project_slug, intake["project_name"])
    if conflict:
        raise StartProjectError(
            f"{conflict} 为避免不同 run 复用同一 docs/<project_slug>/ 目录，请换一个项目名。"
        )
    docs_dir.mkdir(parents=True, exist_ok=True)
    requirement_draft_path = docs_dir / "requirement-draft.md"
    requirement_draft_path.write_text(render_requirement_draft(intake), encoding="utf-8")

    init_args = build_init_args(intake, requirement_draft_path=requirement_draft_path, run_id=run_id)
    run_state = init_run.build_run_state(init_args)
    actual_run_id = run_state["run_id"]

    run_dir = root / "runs" / actual_run_id
    run_files.ensure_run_subdirs(run_dir)

    run_state_path = run_dir / "run-state.json"
    run_state_path.write_text(dump_json(run_state) + "\n", encoding="utf-8")

    cycle = runner.build_cycle_result(
        run_state,
        root / "schemas" / "manifests",
        applied_events=[],
    )
    packet_json_path, packet_md_path = run_files.write_packet_pair(
        run_dir,
        cycle["execution_packet"],
        markdown_renderer=executor.markdown_packet,
        pretty=True,
    )

    write_run_readme(
        run_dir,
        intake=intake,
        run_state_path=run_state_path,
        packet_md_path=packet_md_path,
        requirement_draft_path=requirement_draft_path,
    )

    message_parts = [
        f"最初需求草稿已保存在 {requirement_draft_path}。",
        f"本次 run 已创建在 {run_dir}。",
    ]
    if task_type_context["task_type_status"] == "tentative" and task_type_context["suggested_task_type"]:
        message_parts.append(
            f"AI 初步建议任务类型为 {task_type_context['suggested_task_type']}，当前先按 general 启动，等待确认。"
        )
    else:
        message_parts.append(f"任务类型已确认为 {task_type_context['effective_task_type']}。")
    if project_context["requires_existing_project_analysis"]:
        message_parts.append("该 run 已标记为需要现有项目分析，需求确认后会先产出 existing_project_analysis。")

    return {
        "status": "created",
        "project_name": intake["project_name"],
        "project_slug": project_slug,
        "run_id": actual_run_id,
        "docs_dir": str(docs_dir),
        "run_dir": str(run_dir),
        "requirement_draft": str(requirement_draft_path),
        "run_state": str(run_state_path),
        "first_execution_packet_json": str(packet_json_path),
        "first_execution_packet_markdown": str(packet_md_path),
        "effective_task_type": task_type_context["effective_task_type"],
        "suggested_task_type": task_type_context["suggested_task_type"],
        "task_type_status": task_type_context["task_type_status"],
        "project_context": project_context["project_context"],
        "requires_existing_project_analysis": project_context["requires_existing_project_analysis"],
        "next_decision_type": cycle["route"]["decision_type"],
        "next_target": cycle["route"]["target"],
        "message": " ".join(message_parts),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Create a dev-shelf project run from a conversational intake JSON."
    )
    parser.add_argument(
        "--intake",
        required=True,
        help="Path to project intake JSON generated by the agent.",
    )
    parser.add_argument(
        "--root",
        default=".",
        help="Workspace root. Defaults to current directory.",
    )
    parser.add_argument(
        "--run-id",
        help="Optional explicit run id. Must start with run_.",
    )
    parser.add_argument(
        "--pretty",
        action="store_true",
        help="Pretty-print JSON output.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    root = Path(args.root).resolve()
    intake_path = Path(args.intake)
    if args.run_id and not args.run_id.startswith("run_"):
        print("run id must start with run_", file=sys.stderr)
        return 1
    if not intake_path.exists():
        print(f"intake not found: {intake_path}", file=sys.stderr)
        return 1

    try:
        result = start_project(load_json(intake_path), root, args.run_id)
    except (json.JSONDecodeError, StartProjectError, ValueError, workspace_contract.WorkspaceError) as exc:
        print(f"start project failed: {exc}", file=sys.stderr)
        return 1

    print(dump_json(result, args.pretty))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
