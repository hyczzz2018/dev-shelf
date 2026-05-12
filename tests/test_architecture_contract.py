"""Architecture contract tests.

Verify that code facts match docs/architecture-contract.json.
When these tests fail, update either the code or the contract + CORE_ARCHITECTURE.md.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

with open(ROOT / "docs" / "architecture-contract.json") as f:
    CONTRACT = json.load(f)


def repo_root(name: str) -> Path:
    configured = CONTRACT["repository_boundaries"][name]
    env_name = f"{name.upper()}_ROOT"
    return Path(os.getenv(env_name, configured)).expanduser().resolve()


WB_ROOT = repo_root("codex_workbench")


# -- frontend entry -----------------------------------------------------------


def test_frontend_html_loads_module_entry():
    html_path = WB_ROOT / CONTRACT["frontend_entry"]["html"]
    html = html_path.read_text(encoding="utf-8")
    expected = CONTRACT["frontend_entry"]["module_entry"]
    assert expected in html, f"index.html must load {expected}"


def test_runtime_app_exists():
    app_path = WB_ROOT / CONTRACT["frontend_entry"]["runtime_app"]
    assert app_path.is_file(), f"runtime_app missing: {app_path}"


def test_compat_copy_synced_with_runtime_app():
    runtime = WB_ROOT / CONTRACT["frontend_entry"]["runtime_app"]
    compat = WB_ROOT / CONTRACT["frontend_entry"]["compat_copy"]
    if compat.is_file():
        assert runtime.read_bytes() == compat.read_bytes(), (
            "compat_copy must be identical to runtime_app"
        )


# -- backend entry ------------------------------------------------------------


def test_service_facade_exists():
    facade = WB_ROOT / CONTRACT["backend_entry"]["service_facade"]
    assert facade.is_file(), f"service facade missing: {facade}"


def test_all_service_modules_exist():
    for path in CONTRACT["backend_entry"]["service_modules"]:
        full = WB_ROOT / path
        assert full.is_file(), f"service module missing: {full}"


# -- dev-shelf core -----------------------------------------------------------


def test_dev_shelf_package_exists():
    pkg = ROOT / CONTRACT["dev_shelf_core"]["package_dir"]
    assert pkg.is_dir() and (pkg / "__init__.py").is_file()


def test_gateway_package_exists():
    gw = ROOT / CONTRACT["dev_shelf_core"]["gateway_dir"]
    assert gw.is_dir() and (gw / "__init__.py").is_file()


def test_config_module_exists():
    cfg = ROOT / CONTRACT["dev_shelf_core"]["config_module"]
    assert Path(cfg).is_file(), f"config module missing: {cfg}"


# -- required docs ------------------------------------------------------------


def test_all_required_core_docs_exist():
    for doc_path in CONTRACT["required_core_docs"]:
        full = ROOT / doc_path
        assert full.is_file(), f"required doc missing: {full}"


# -- schema versions ----------------------------------------------------------


def test_run_state_schema_version_matches_contract():
    schema_path = ROOT / "schemas" / "run-state.schema.json"
    schema = json.loads(schema_path.read_text())
    actual = schema["properties"]["schema_version"]["const"]
    expected = CONTRACT["schema_version_constants"]["run_state"]
    assert actual == expected, (
        f"run-state schema_version mismatch: {actual} != {expected}"
    )


def test_state_event_schema_version_matches_contract():
    schema_path = ROOT / "schemas" / "state-event.schema.json"
    schema = json.loads(schema_path.read_text())
    actual = schema["properties"]["schema_version"]["const"]
    expected = CONTRACT["schema_version_constants"]["state_event"]
    assert actual == expected


def test_project_intake_schema_version_matches_contract():
    schema_path = ROOT / "schemas" / "project-intake.schema.json"
    schema = json.loads(schema_path.read_text())
    actual = schema["properties"]["schema_version"]["const"]
    expected = CONTRACT["schema_version_constants"]["project_intake"]
    assert actual == expected


def test_shelf_manifest_schema_version_matches_contract():
    schema_path = ROOT / "schemas" / "shelf-manifest.schema.json"
    schema = json.loads(schema_path.read_text())
    actual = schema["properties"]["schema_version"]["const"]
    expected = CONTRACT["schema_version_constants"]["shelf_manifest"]
    assert actual == expected


def test_execution_todo_schema_version_matches_contract():
    schema_path = ROOT / "schemas" / "execution-todo.schema.json"
    schema = json.loads(schema_path.read_text())
    actual = schema["properties"]["schema_version"]["const"]
    expected = CONTRACT["schema_version_constants"]["execution_todo"]
    assert actual == expected


# -- cli wrapper thin-ness ----------------------------------------------------


def test_cli_wrappers_are_thin():
    """CLI wrappers should delegate to dev_shelf, not contain business logic."""
    scripts_dir = ROOT / "scripts"
    heavy_indicators = [
        "build_run_state",
        "route_run_state",
        "apply_event",
        "validate_run",
        "build_packet",
        "normalize_workspace",
    ]
    allowed_compat_adapters = {
        "dev_shelf_init_run.py": {"build_run_state"},
    }
    for script in sorted(scripts_dir.glob("dev_shelf_*.py")):
        if script.name in (
            "dev_shelf_audit_changes.py",
            "dev_shelf_gateway.py",
            "dev_shelf_gateway_regression.py",
        ):
            continue  # support tools and gateway CLI are legitimate heavier scripts
        content = script.read_text(encoding="utf-8")
        has_dev_shelf_import = "from dev_shelf" in content or "import dev_shelf" in content
        assert has_dev_shelf_import, f"{script} should delegate to dev_shelf package code"
        for indicator in heavy_indicators:
            if indicator in allowed_compat_adapters.get(script.name, set()):
                continue
            assert not re.search(rf"^def\s+{indicator}\s*\(", content, flags=re.MULTILINE), (
                f"{script} defines business logic function {indicator}; move it into dev_shelf/"
            )
