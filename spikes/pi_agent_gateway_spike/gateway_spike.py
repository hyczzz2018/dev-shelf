#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
root_path = str(ROOT_DIR)
if root_path in sys.path:
    sys.path.remove(root_path)
sys.path.insert(0, root_path)

from dev_shelf_gateway.gateway_runner import (  # noqa: E402
    GatewayRunConfig,
    GatewayRunner,
    GatewayRunnerError,
    resolve_account_dir,
)
from dev_shelf_gateway.packet_resolver import default_root  # noqa: E402


GatewaySpikeError = GatewayRunnerError


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Legacy compatibility CLI for the dev-shelf Agent Gateway.")
    parser.add_argument("--root", default=str(default_root()), help="dev-shelf repository root.")
    parser.add_argument("--run-id", help="Target run id under runs/.")
    parser.add_argument("--packet-json", help="Explicit packet JSON path. Overrides --run-id.")
    parser.add_argument("--provider", help="pi provider name, e.g. openai.")
    parser.add_argument("--model", help="pi model pattern or id.")
    parser.add_argument("--thinking", help="pi thinking level.")
    parser.add_argument(
        "--account",
        help=(
            "Named pi account auth directory. Known names: default/main -> ~/.pi/agent. "
            "Other names map to ~/.pi/agent-codex-<name>."
        ),
    )
    parser.add_argument(
        "--account-dir",
        help="Explicit auth directory passed to pi via PI_CODING_AGENT_DIR. Overrides --account mapping.",
    )
    parser.add_argument("--session-dir", help="Optional session directory passed to pi.")
    parser.add_argument("--no-session", action="store_true", help="Run pi with --no-session.")
    parser.add_argument("--api-key", help="Optional API key forwarded to pi via --api-key.")
    parser.add_argument("--pi-program", default="pi", help="RPC executable to launch. Defaults to `pi`.")
    parser.add_argument("--pi-arg", action="append", default=[], help="Additional argument passed before --mode rpc.")
    parser.add_argument("--request-timeout-seconds", type=float, default=10.0)
    parser.add_argument("--poll-interval-seconds", type=float, default=0.2)
    parser.add_argument("--post-prompt-grace-seconds", type=float, default=0.5)
    parser.add_argument("--abort-after-seconds", type=float, help="Trigger RPC abort after N seconds.")
    parser.add_argument(
        "--required-context-max-chars-per-item",
        type=int,
        default=20_000,
        help="Maximum characters loaded from each required context artifact. Default: 20000.",
    )
    parser.add_argument("--pretty", action="store_true", help="Pretty-print result JSON.")
    return parser


def _resolve_account_dir(args: argparse.Namespace) -> tuple[str | None, Path | None]:
    return resolve_account_dir(args.account, Path(args.account_dir) if args.account_dir else None)


def _config_from_args(args: argparse.Namespace) -> GatewayRunConfig:
    return GatewayRunConfig(
        root_dir=Path(args.root).resolve(),
        run_id=args.run_id,
        packet_json=Path(args.packet_json).resolve() if args.packet_json else None,
        provider=args.provider,
        model=args.model,
        thinking=args.thinking,
        account=args.account,
        account_dir=Path(args.account_dir) if args.account_dir else None,
        session_dir=Path(args.session_dir) if args.session_dir else None,
        no_session=args.no_session,
        api_key=args.api_key,
        pi_program=args.pi_program,
        pi_args=tuple(args.pi_arg),
        request_timeout_seconds=args.request_timeout_seconds,
        poll_interval_seconds=args.poll_interval_seconds,
        post_prompt_grace_seconds=args.post_prompt_grace_seconds,
        abort_after_seconds=args.abort_after_seconds,
        required_context_max_chars_per_item=args.required_context_max_chars_per_item,
    )


def run_gateway(args: argparse.Namespace) -> dict[str, object]:
    return GatewayRunner().run(_config_from_args(args))


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if not args.run_id and not args.packet_json:
        parser.error("either --run-id or --packet-json is required")

    try:
        result = run_gateway(args)
    except GatewaySpikeError as exc:
        print(f"legacy gateway CLI failed: {exc}", file=sys.stderr)
        return 1

    dump_kwargs = {"ensure_ascii": False}
    if args.pretty:
        dump_kwargs["indent"] = 2
    print(json.dumps(result, **dump_kwargs))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
