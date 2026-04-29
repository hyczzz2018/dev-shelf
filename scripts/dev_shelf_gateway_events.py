#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


DEV_SHELF_ROOT = Path(__file__).resolve().parents[1]
root_path = str(DEV_SHELF_ROOT)
if root_path in sys.path:
    sys.path.remove(root_path)
sys.path.insert(0, root_path)

from dev_shelf_gateway.gateway_session_api import (  # noqa: E402
    GatewaySessionApiError,
    read_gateway_session_events,
    read_gateway_session_stream_events,
    resolve_root,
)
from dev_shelf_gateway.runtime_event_reader import RuntimeEventReadError  # noqa: E402


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Read dev-shelf Gateway runtime events by cursor.")
    parser.add_argument("--run-id", required=True, help="Target run id under runs/.")
    parser.add_argument("--session", help="Gateway session id. Defaults to the latest session for the run.")
    parser.add_argument("--cursor", default="0", help="Return events whose sequence is greater than this cursor.")
    parser.add_argument("--limit", default="100", help="Maximum events to return. Hard capped at 1000.")
    parser.add_argument(
        "--format",
        choices=("runtime", "workbench"),
        default="runtime",
        help="Return raw runtime event envelopes or normalized Workbench stream events.",
    )
    parser.add_argument(
        "--dev-shelf-root",
        "--root",
        dest="dev_shelf_root",
        help="Optional dev-shelf root. Defaults to DEV_SHELF_ROOT or the current repository root.",
    )
    parser.add_argument("--pretty", action="store_true", help="Pretty-print events JSON.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        root_dir = resolve_root(args.dev_shelf_root)
        reader = read_gateway_session_stream_events if args.format == "workbench" else read_gateway_session_events
        result = reader(
            root_dir=root_dir,
            run_id=args.run_id,
            session_id=args.session,
            cursor=args.cursor,
            limit=args.limit,
        )
    except (OSError, json.JSONDecodeError, GatewaySessionApiError, RuntimeEventReadError) as exc:
        print(f"dev-shelf gateway events failed: {exc}", file=sys.stderr)
        return 1

    dump_kwargs = {"ensure_ascii": False}
    if args.pretty:
        dump_kwargs["indent"] = 2
    print(json.dumps(result, **dump_kwargs))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
