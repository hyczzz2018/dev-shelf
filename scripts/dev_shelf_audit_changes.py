#!/usr/bin/env python3
"""Audit changed files for architecture-sensitive modifications.

Usage:
  python3 scripts/dev_shelf_audit_changes.py --dirty
  python3 scripts/dev_shelf_audit_changes.py --staged
  python3 scripts/dev_shelf_audit_changes.py --since HEAD~1
  python3 scripts/dev_shelf_audit_changes.py --base main

Outputs warnings only. Does not block or exit non-zero (by default).
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WB_ROOT = Path("/home/hyc/projects/codex-workbench")
CONTRACT_PATH = ROOT / "docs" / "architecture-contract.json"
EXCLUDED_CHANGE_PREFIXES = (
    ".git/",
    ".mypy_cache/",
    ".opencode/node_modules/",
    ".pytest_cache/",
    ".venv/",
    ".venv-refactor/",
    "__pycache__/",
    "dev_shelf.egg-info/",
    "codex-workbench/.pytest_cache/",
    "codex-workbench/.venv/",
    "codex-workbench/__pycache__/",
)


def load_contract():
    with open(CONTRACT_PATH) as f:
        return json.load(f)


def changed_files(args: argparse.Namespace) -> list[str]:
    cmd = ["git", "-C", str(ROOT), "diff", "--name-only"]
    include_untracked = args.dirty
    if args.staged:
        cmd.append("--staged")
        include_untracked = False
    if args.since:
        cmd = ["git", "-C", str(ROOT), "diff", "--name-only", args.since]
        include_untracked = False
    if args.base:
        cmd = ["git", "-C", str(ROOT), "diff", "--name-only", args.base + "...HEAD"]
        include_untracked = False

    # Also check workbench repo
    wb_cmd = ["git", "-C", str(WB_ROOT), "diff", "--name-only"]
    if args.staged:
        wb_cmd.append("--staged")
    if args.since:
        wb_cmd = ["git", "-C", str(WB_ROOT), "diff", "--name-only", args.since]
    if args.base:
        wb_cmd = ["git", "-C", str(WB_ROOT), "diff", "--name-only", args.base + "...HEAD"]
    if args.dirty:
        wb_cmd = ["git", "-C", str(WB_ROOT), "diff", "--name-only"]
        cmd = ["git", "-C", str(ROOT), "diff", "--name-only"]

    result = subprocess.run(cmd, capture_output=True, text=True)
    files = result.stdout.strip().split("\n") if result.stdout.strip() else []
    if include_untracked:
        untracked = subprocess.run(
            ["git", "-C", str(ROOT), "ls-files", "--others", "--exclude-standard"],
            capture_output=True,
            text=True,
        )
        files.extend(untracked.stdout.strip().split("\n") if untracked.stdout.strip() else [])

    wb_result = subprocess.run(wb_cmd, capture_output=True, text=True)
    wb_files = wb_result.stdout.strip().split("\n") if wb_result.stdout.strip() else []
    if include_untracked:
        wb_untracked = subprocess.run(
            ["git", "-C", str(WB_ROOT), "ls-files", "--others", "--exclude-standard"],
            capture_output=True,
            text=True,
        )
        wb_files.extend(
            wb_untracked.stdout.strip().split("\n") if wb_untracked.stdout.strip() else []
        )
    # Prefix workbench files
    files.extend(["codex-workbench/" + f for f in wb_files if f])

    return sorted({f for f in files if f and not is_excluded_change(f)})


def is_excluded_change(path: str) -> bool:
    return path.startswith(EXCLUDED_CHANGE_PREFIXES) or "/__pycache__/" in path


def warn(msg: str) -> None:
    print(f"  ⚠  {msg}")


def audit(files: list[str]) -> int:
    contract = load_contract()
    warnings = 0

    print("\n=== dev-shelf Architecture Audit ===\n")

    if not files:
        print("  No changes detected.")
        return 0

    # Frontend entry
    frontend_patterns = [
        "app/static/index.html",
        "app/static/js/",
        "app/static/app.js",
    ]
    for f in files:
        if any(f.endswith(p) or p in f for p in frontend_patterns):
            warn("前端文件变更：请确认真实浏览器入口是否仍与 CORE_ARCHITECTURE.md 一致")
            warn(f"  受影响文件: {f}")
            warnings += 1
            break

    # Core modules
    for f in files:
        if "dev_shelf/" in f and f.endswith(".py"):
            warn(f"dev-shelf 核心模块变更: {f}")
            warnings += 1
            break

    # Gateway
    for f in files:
        if "dev_shelf_gateway/" in f and f.endswith(".py"):
            warn(f"Gateway 模块变更: {f}")
            warnings += 1
            break

    # Workbench backend
    for f in files:
        if "app/services/" in f or "app/api/" in f:
            warn(f"workbench 服务层变更: {f}")
            warnings += 1
            break

    # Schemas
    for f in files:
        if "schemas/" in f:
            warn(f"Schema 变更: {f} — 请确认状态对象表是否需要更新")
            warnings += 1
            break

    # Docs top-level
    for f in files:
        if f.startswith("docs/") and "/" not in f[5:]:
            warn(f"docs/ 顶层新增或变更: {f} — 请更新 DOCUMENT_INDEX.md")
            warnings += 1
            break

    # New docs subdirectories
    for f in files:
        if f.startswith("docs/") and f.count("/") >= 2 and not any(
            f.startswith("docs/" + d) for d in ["archive/", "hello-world", "codex_workbench_", "dev_shelf_", "pi_agent_", "helloworld"]
        ):
            warn(f"docs/ 新目录: {f} — 请确认是否需要在 DOCUMENT_INDEX.md 中登记")
            warnings += 1
            break

    print(f"\n  共 {len(files)} 个文件变更，{warnings} 条提醒。")
    print("  请检查 docs/CORE_ARCHITECTURE.md 和 docs/DOCUMENT_INDEX.md 是否需要更新。\n")
    return 0


def parse_args():
    p = argparse.ArgumentParser(description="Audit changes for architecture impact")
    p.add_argument("--dirty", action="store_true", help="Check working tree changes")
    p.add_argument("--staged", action="store_true", help="Check staged changes")
    p.add_argument("--since", help="Changes since a specific ref, e.g. HEAD~1")
    p.add_argument("--base", help="Changes relative to base branch, e.g. main")
    return p.parse_args()


if __name__ == "__main__":
    args = parse_args()
    if not any([args.dirty, args.staged, args.since, args.base]):
        args.dirty = True  # default
    files = changed_files(args)
    raise SystemExit(audit(files))
