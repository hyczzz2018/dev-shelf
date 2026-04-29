#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import dev_shelf_manifest_executor as executor
import dev_shelf_router as router
import dev_shelf_run_files as run_files
import dev_shelf_state_updater as updater


class RunnerError(ValueError):
    pass


AUTO_ENTER_STAGE_STOP_STAGES = {"execution", "review", "completed"}
MAX_AUTO_STAGE_ADVANCES = 8


@dataclass
class CycleOutcome:
    result: dict[str, Any]
    run_state: dict[str, Any]
    auto_events: list[dict[str, Any]]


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


def target_for_packet(route: dict[str, Any]) -> str | None:
    target = route.get("target")
    if isinstance(target, list):
        return None
    return target


def build_packet_for_route(
    run_state: dict[str, Any],
    route: dict[str, Any],
    manifests: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    return executor.build_packet(run_state, target_for_packet(route), route, manifests)


def stage_from_route(route: dict[str, Any]) -> str | None:
    target = route.get("target")
    if not isinstance(target, str) or not target.startswith("stage."):
        return None
    return target.removeprefix("stage.")


def should_auto_enter_stage(route: dict[str, Any]) -> bool:
    if route.get("decision_type") != "enter_stage":
        return False
    stage = stage_from_route(route)
    return bool(stage and stage not in AUTO_ENTER_STAGE_STOP_STAGES)


def event_summary(event: dict[str, Any]) -> dict[str, Any]:
    return {
        "event_type": event.get("event_type"),
        "actor": event.get("actor"),
        "stage": event.get("stage"),
        "run_status": event.get("run_status"),
        "note": event.get("note"),
    }


def build_cycle(
    run_state: dict[str, Any],
    manifests_dir: Path,
    *,
    applied_events: list[dict[str, Any]],
) -> CycleOutcome:
    manifest_list = router.load_manifests(manifests_dir)
    manifest_index = {
        manifest["id"]: manifest
        for manifest in manifest_list
        if isinstance(manifest, dict) and manifest.get("id")
    }
    state = run_state
    auto_events: list[dict[str, Any]] = []
    auto_event_summaries: list[dict[str, Any]] = []

    for _ in range(MAX_AUTO_STAGE_ADVANCES):
        route = router.route_run_state(state, manifest_list)
        packet = build_packet_for_route(state, route, manifest_index)
        if not should_auto_enter_stage(route):
            return CycleOutcome(
                result={
                    "cycle_version": "1.0",
                    "run_id": state.get("run_id"),
                    "applied_events": applied_events,
                    "auto_applied_events": auto_event_summaries,
                    "state_summary": {
                        "current_stage": state.get("current_stage"),
                        "status": state.get("status"),
                        "history_len": len(state.get("history", [])),
                    },
                    "route": route,
                    "execution_packet": packet,
                },
                run_state=state,
                auto_events=auto_events,
            )

        event = packet.get("state_event_to_emit")
        if not isinstance(event, dict):
            raise RunnerError("enter_stage packet is missing state_event_to_emit")
        auto_events.append(event)
        auto_event_summaries.append(event_summary(event))
        state = updater.apply_event(state, event)

    raise RunnerError("too many automatic stage transitions; possible routing loop")


def build_cycle_result(
    run_state: dict[str, Any],
    manifests_dir: Path,
    *,
    applied_events: list[dict[str, Any]],
) -> dict[str, Any]:
    outcome = build_cycle(
        run_state,
        manifests_dir,
        applied_events=applied_events,
    )
    return outcome.result


def persist_auto_events(run_state_path: Path, outcome: CycleOutcome) -> None:
    if not outcome.auto_events:
        return
    run_dir = run_files.resolve_run_dir(run_state_path)
    if run_dir is None:
        raise RunnerError("automatic stage transitions can only be persisted for runs/<run_id>/run-state.json")
    for event in outcome.auto_events:
        run_files.write_event(run_dir, event, pretty=True)
    run_state_path.write_text(dump_json(outcome.run_state, True) + "\n", encoding="utf-8")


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
        outcome = build_cycle(
            updated_state,
            manifests_dir,
            applied_events=applied_events,
        )
        result = outcome.result
    except (json.JSONDecodeError, updater.StateUpdateError, executor.ManifestExecutorError, RunnerError) as exc:
        print(f"runner failed: {exc}", file=sys.stderr)
        return 1

    if args.output_state:
        Path(args.output_state).write_text(dump_json(outcome.run_state, True) + "\n", encoding="utf-8")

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
        persist_auto_events(run_state_path, outcome)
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
