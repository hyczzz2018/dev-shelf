#!/usr/bin/env python3
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


DEV_SHELF_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REAL_RUN_ID = "run_pi-agent-gateway-spike_20260422075949"


def python_for_tests() -> str:
    venv_python = DEV_SHELF_ROOT / ".venv" / "bin" / "python"
    return str(venv_python) if venv_python.exists() else sys.executable


def run_command(command: list[str]) -> int:
    completed = subprocess.run(command, cwd=DEV_SHELF_ROOT)
    return completed.returncode


def mock_regression() -> int:
    return run_command(
        [
            python_for_tests(),
            "-m",
            "pytest",
            "tests/test_dev_shelf_gateway.py",
        ]
    )


def output_e2e_regression() -> int:
    return run_command(
        [
            python_for_tests(),
            "-m",
            "pytest",
            "tests/test_dev_shelf_gateway.py",
            "-k",
            "output_candidate_apply_e2e",
        ]
    )


def real_light_regression(args: argparse.Namespace) -> int:
    return run_command(
        [
            sys.executable,
            "scripts/dev_shelf_gateway.py",
            "--run-id",
            args.run_id,
            "--account",
            args.account,
            "--no-session",
            "--pi-arg=--no-tools",
            "--pi-arg=--no-context-files",
            "--request-timeout-seconds",
            str(args.request_timeout_seconds),
            "--poll-interval-seconds",
            str(args.poll_interval_seconds),
            "--post-prompt-grace-seconds",
            str(args.post_prompt_grace_seconds),
            "--pretty",
        ]
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run standard dev-shelf Gateway regressions.")
    subparsers = parser.add_subparsers(dest="regression", required=True)

    subparsers.add_parser("mock", help="Run the Gateway mock regression test suite.")
    subparsers.add_parser("output-e2e", help="Run the mock output -> candidate -> apply regression.")

    real_light = subparsers.add_parser("real-light", help="Run one real pi lightweight Gateway regression.")
    real_light.add_argument("--run-id", default=DEFAULT_REAL_RUN_ID, help=f"Run id. Default: {DEFAULT_REAL_RUN_ID}.")
    real_light.add_argument("--account", default="a", help="pi account name. Default: a.")
    real_light.add_argument("--request-timeout-seconds", type=float, default=120.0)
    real_light.add_argument("--poll-interval-seconds", type=float, default=0.5)
    real_light.add_argument("--post-prompt-grace-seconds", type=float, default=2.0)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.regression == "mock":
        return mock_regression()
    if args.regression == "output-e2e":
        return output_e2e_regression()
    if args.regression == "real-light":
        return real_light_regression(args)
    raise AssertionError(f"unhandled regression: {args.regression}")


if __name__ == "__main__":
    raise SystemExit(main())
