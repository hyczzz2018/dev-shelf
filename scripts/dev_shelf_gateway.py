#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path


DEV_SHELF_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PROVIDER = "openai-codex"
DEFAULT_MODEL = "gpt-5.4"

root_path = str(DEV_SHELF_ROOT)
if root_path in sys.path:
    sys.path.remove(root_path)
sys.path.insert(0, root_path)

from dev_shelf_gateway import GatewayRunConfig, GatewayRunner, GatewayRunnerError  # noqa: E402


class DevShelfGatewayError(ValueError):
    pass


def resolve_root(raw_root: str | None) -> Path:
    configured = raw_root or os.getenv("DEV_SHELF_ROOT")
    return (Path(configured).expanduser() if configured else DEV_SHELF_ROOT).resolve()


def resolve_pi_cli(raw_pi_cli: str | None) -> Path:
    configured = raw_pi_cli or os.getenv("PI_CLI")
    if not configured:
        raise DevShelfGatewayError("--pi-cli requires an explicit path or PI_CLI.")
    return Path(configured).expanduser().resolve()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run a dev-shelf packet through the pi Agent Gateway.")
    parser.add_argument("--run-id", help="Target run id under runs/.")
    parser.add_argument("--packet-json", help="Explicit packet JSON path. Overrides --run-id.")
    parser.add_argument(
        "--dev-shelf-root",
        "--root",
        dest="dev_shelf_root",
        help="Optional dev-shelf root. Defaults to DEV_SHELF_ROOT or the current repository root.",
    )
    parser.add_argument("--account", help="Named pi account, e.g. a, b, c, or default.")
    parser.add_argument("--account-dir", help="Explicit pi auth directory. Overrides --account mapping.")
    parser.add_argument("--provider", default=DEFAULT_PROVIDER, help=f"pi provider. Default: {DEFAULT_PROVIDER}.")
    parser.add_argument("--model", default=DEFAULT_MODEL, help=f"pi model. Default: {DEFAULT_MODEL}.")
    parser.add_argument("--thinking", help="pi thinking level.")
    parser.add_argument("--session-dir", help="Optional session directory passed to pi.")
    parser.add_argument("--no-session", action="store_true", help="Run pi with --no-session.")
    parser.add_argument("--api-key", help="Optional API key forwarded to pi via --api-key.")
    parser.add_argument(
        "--pi-cli",
        help=(
            "Path to pi dist/cli.js used with node. Defaults to PI_CLI when set. "
            "When omitted, the gateway starts the pi executable from PATH."
        ),
    )
    parser.add_argument(
        "--pi-program",
        help=(
            "Override the executable used to start pi RPC. When omitted, uses PATH pi unless --pi-cli is set. "
            "When provided, only explicit --pi-arg values are passed."
        ),
    )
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


def config_from_args(args: argparse.Namespace) -> GatewayRunConfig:
    if not args.run_id and not args.packet_json:
        raise DevShelfGatewayError("either --run-id or --packet-json is required")

    if args.pi_program:
        pi_program = args.pi_program
        pi_args = tuple(args.pi_arg)
    elif args.pi_cli or os.getenv("PI_CLI"):
        pi_program = "node"
        pi_args = (str(resolve_pi_cli(args.pi_cli)), *args.pi_arg)
    else:
        pi_program = "pi"
        pi_args = tuple(args.pi_arg)

    api_key = args.api_key or os.getenv("PI_API_KEY")
    if not api_key and args.provider == "deepseek":
        api_key = os.getenv("DEEPSEEK_API_KEY")

    return GatewayRunConfig(
        root_dir=resolve_root(args.dev_shelf_root),
        run_id=args.run_id,
        packet_json=Path(args.packet_json).expanduser().resolve() if args.packet_json else None,
        provider=args.provider,
        model=args.model,
        thinking=args.thinking,
        account=args.account,
        account_dir=Path(args.account_dir).expanduser() if args.account_dir else None,
        session_dir=Path(args.session_dir).expanduser() if args.session_dir else None,
        no_session=args.no_session,
        api_key=api_key,
        pi_program=pi_program,
        pi_args=pi_args,
        request_timeout_seconds=args.request_timeout_seconds,
        poll_interval_seconds=args.poll_interval_seconds,
        post_prompt_grace_seconds=args.post_prompt_grace_seconds,
        abort_after_seconds=args.abort_after_seconds,
        required_context_max_chars_per_item=args.required_context_max_chars_per_item,
    )


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        config = config_from_args(args)
        result = GatewayRunner().run(config)
    except (DevShelfGatewayError, GatewayRunnerError) as exc:
        print(f"dev-shelf gateway failed: {exc}", file=sys.stderr)
        return 1

    dump_kwargs = {"ensure_ascii": False}
    if args.pretty:
        dump_kwargs["indent"] = 2
    print(json.dumps(result, **dump_kwargs))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
