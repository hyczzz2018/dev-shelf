#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import dev_shelf_manifest_executor as executor
import dev_shelf_router as router
import dev_shelf_run_files as run_files
import dev_shelf_state_updater as updater


class RunnerError(ValueError):
    pass


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def dump_json(data: dict[str, Any], pretty: bool) -> str:
    kwargs: dict[str, Any] = {"ensure_ascii": False}
    if pretty:
        kwargs["indent"] = 2
    return json.dumps(data, **kwargs)


def apply_events(run_state: dict[str, Any], event_paths: list[str]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    state = run_state
    applied_events: list[dict[str, Any]] = []
    for event_path in event_paths:
        path = Path(event_path)
        if not path.exists():
            raise RunnerError(f"event not found: {path}")
        event = load_json(path)
        state = updater.apply_event(state, event)
        applied_events.append(
            {
                "path": str(path),
                "event_id": event.get("event_id"),
                "event_type": event.get("event_type"),
                "actor": event.get("actor"),
            }
        )
    return state, applied_events


def build_cycle_result(
    run_state: dict[str, Any],
    manifests_dir: Path,
    *,
    applied_events: list[dict[str, Any]],
) -> dict[str, Any]:
    manifest_list = router.load_manifests(manifests_dir)
    manifest_index = executor.load_manifest_index(manifests_dir)
    route = router.route_run_state(run_state, manifest_list)

    target = route.get("target")
    if isinstance(target, list):
        target_for_packet = None
    else:
        target_for_packet = target

    packet = executor.build_packet(run_state, target_for_packet, route, manifest_index)
    return {
        "cycle_version": "1.0",
        "run_id": run_state.get("run_id"),
        "applied_events": applied_events,
        "state_summary": {
            "current_stage": run_state.get("current_stage"),
            "status": run_state.get("status"),
            "history_len": len(run_state.get("history", [])),
        },
        "route": route,
        "execution_packet": packet,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run one dev-shelf control cycle: apply events, route, and build an execution packet."
    )
    parser.add_argument(
        "--run-state",
        required=True,
        help="Path to the current run state JSON file.",
    )
    parser.add_argument(
        "--event",
        action="append",
        default=[],
        help="State event JSON file to apply before routing. Can be passed multiple times.",
    )
    parser.add_argument(
        "--manifests-dir",
        default="schemas/manifests",
        help="Directory containing active manifest JSON files.",
    )
    parser.add_argument(
        "--output-state",
        help="Optional path to write the updated run state after applying events.",
    )
    parser.add_argument(
        "--output-packet",
        help="Optional path to write only the execution packet.",
    )
    parser.add_argument(
        "--write-packet-pair",
        action="store_true",
        help="Write the next numbered packet JSON/Markdown pair into the run's packets/ directory.",
    )
    parser.add_argument(
        "--format",
        choices=["json", "markdown"],
        default="json",
        help="Stdout format. JSON prints the whole cycle; markdown prints only the execution packet.",
    )
    parser.add_argument(
        "--pretty",
        action="store_true",
        help="Pretty-print JSON output.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    run_state_path = Path(args.run_state)
    manifests_dir = Path(args.manifests_dir)

    if not run_state_path.exists():
        print(f"run state not found: {run_state_path}", file=sys.stderr)
        return 1
    if not manifests_dir.exists():
        print(f"manifests dir not found: {manifests_dir}", file=sys.stderr)
        return 1
    if args.write_packet_pair and run_files.resolve_run_dir(run_state_path) is None:
        print("--write-packet-pair requires --run-state to point to runs/<run_id>/run-state.json", file=sys.stderr)
        return 1

    try:
        initial_state = load_json(run_state_path)
        updated_state, applied_events = apply_events(initial_state, args.event)
        result = build_cycle_result(
            updated_state,
            manifests_dir,
            applied_events=applied_events,
        )
    except (json.JSONDecodeError, updater.StateUpdateError, executor.ManifestExecutorError, RunnerError) as exc:
        print(f"runner failed: {exc}", file=sys.stderr)
        return 1

    if args.output_state:
        Path(args.output_state).write_text(dump_json(updated_state, True) + "\n", encoding="utf-8")

    if args.output_packet:
        packet = result["execution_packet"]
        if args.format == "markdown":
            packet_text = executor.markdown_packet(packet)
        else:
            packet_text = dump_json(packet, True)
        Path(args.output_packet).write_text(packet_text + "\n", encoding="utf-8")
    if args.write_packet_pair:
        run_dir = run_files.resolve_run_dir(run_state_path)
        if run_dir is None:
            raise AssertionError("run_dir must exist after validation")
        run_files.write_packet_pair(
            run_dir,
            result["execution_packet"],
            markdown_renderer=executor.markdown_packet,
            pretty=True,
        )

    if args.format == "markdown":
        print(executor.markdown_packet(result["execution_packet"]))
    else:
        print(dump_json(result, args.pretty))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
