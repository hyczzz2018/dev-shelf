#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterator

import dev_shelf_manifest_executor as executor
import dev_shelf_router as router
import dev_shelf_run_files as run_files
import dev_shelf_runner as runner


PACKET_SUFFIX = "-execution-packet.json"
LOCK_NAME = ".wait-for-confirmation.lock"


class WaitForConfirmationError(ValueError):
    pass


class WaitTimeoutError(TimeoutError):
    pass


class LockBusyError(RuntimeError):
    pass


@dataclass
class PacketSnapshot:
    sequence: int
    json_path: Path
    markdown_path: Path | None
    content: dict[str, Any]
    markdown: str | None


def load_json_if_ready(path: Path) -> dict[str, Any] | None:
    try:
        with path.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def load_run_state(
    run_state_path: Path,
    *,
    retries: int = 3,
    retry_delay: float = 0.05,
) -> dict[str, Any]:
    for attempt in range(retries + 1):
        state = load_json_if_ready(run_state_path)
        if state is not None:
            return state
        if attempt < retries:
            time.sleep(retry_delay)
    raise WaitForConfirmationError(f"run state unreadable: {run_state_path}")


def latest_packet(run_dir: Path) -> PacketSnapshot | None:
    packets_dir = run_dir / "packets"
    if not packets_dir.is_dir():
        return None

    latest: tuple[int, Path] | None = None
    for path in packets_dir.glob(f"*{PACKET_SUFFIX}"):
        stem = path.name[: -len(PACKET_SUFFIX)]
        if not stem.isdigit():
            continue
        sequence = int(stem)
        if latest is None or sequence > latest[0]:
            latest = (sequence, path)

    if latest is None:
        return None

    sequence, json_path = latest
    content = load_json_if_ready(json_path)
    if content is None:
        return None

    markdown_path = json_path.with_suffix(".md")
    markdown = None
    if markdown_path.exists():
        try:
            markdown = markdown_path.read_text(encoding="utf-8")
        except OSError:
            markdown = None

    return PacketSnapshot(
        sequence=sequence,
        json_path=json_path,
        markdown_path=markdown_path if markdown_path.exists() else None,
        content=content,
        markdown=markdown,
    )


def pending_human_gates(run_state: dict[str, Any]) -> list[dict[str, Any]]:
    artifact_index = router.build_artifact_index(run_state)
    gate_index = router.build_gate_index(run_state)
    return router.pending_human_gates(run_state, artifact_index, gate_index)


def is_waiting_for_confirmation(run_state: dict[str, Any]) -> bool:
    return run_state.get("status") == "awaiting_human" or bool(pending_human_gates(run_state))


def write_next_packet(run_state_path: Path, manifests_dir: Path) -> PacketSnapshot:
    run_dir = run_files.resolve_run_dir(run_state_path)
    if run_dir is None:
        raise WaitForConfirmationError(
            "--run-state must point to runs/<run_id>/run-state.json when auto-generating the next packet"
        )

    state = load_run_state(run_state_path)
    outcome = runner.build_cycle(state, manifests_dir, applied_events=[])
    if outcome.auto_events:
        for event in outcome.auto_events:
            run_files.write_event(run_dir, event, pretty=True)
        run_state_path.write_text(runner.dump_json(outcome.run_state, True) + "\n", encoding="utf-8")
    run_files.write_packet_pair(
        run_dir,
        outcome.result["execution_packet"],
        markdown_renderer=executor.markdown_packet,
        pretty=True,
    )
    packet = latest_packet(run_dir)
    if packet is None:
        raise WaitForConfirmationError("next packet was not written")
    return packet


@contextmanager
def generation_lock(run_dir: Path) -> Iterator[None]:
    lock_path = run_dir / LOCK_NAME
    fd: int | None = None
    try:
        fd = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError as exc:
        raise LockBusyError(f"lock already exists: {lock_path}") from exc

    try:
        os.write(fd, f"{os.getpid()}\n".encode("utf-8"))
        yield
    finally:
        if fd is not None:
            os.close(fd)
        try:
            lock_path.unlink()
        except FileNotFoundError:
            pass


def wait_for_new_packet(
    run_dir: Path,
    *,
    after_sequence: int,
    poll_interval: float,
    max_wait_seconds: float,
) -> PacketSnapshot | None:
    deadline = time.monotonic() + max_wait_seconds
    while time.monotonic() < deadline:
        packet = latest_packet(run_dir)
        if packet is not None and packet.sequence > after_sequence:
            return packet
        time.sleep(min(poll_interval, max(0.0, deadline - time.monotonic())))
    return None


def ensure_resumed_packet(
    run_state_path: Path,
    manifests_dir: Path,
    *,
    baseline_sequence: int,
    poll_interval: float,
    settle_seconds: float,
) -> tuple[str, PacketSnapshot]:
    run_dir = run_files.resolve_run_dir(run_state_path)
    if run_dir is None:
        raise WaitForConfirmationError(
            "--run-state must point to runs/<run_id>/run-state.json"
        )

    packet = wait_for_new_packet(
        run_dir,
        after_sequence=baseline_sequence,
        poll_interval=poll_interval,
        max_wait_seconds=max(settle_seconds, poll_interval),
    )
    if packet is not None:
        return "existing_packet", packet

    try:
        with generation_lock(run_dir):
            packet = latest_packet(run_dir)
            if packet is not None and packet.sequence > baseline_sequence:
                return "existing_packet", packet
            packet = write_next_packet(run_state_path, manifests_dir)
            return "generated_packet", packet
    except LockBusyError:
        packet = wait_for_new_packet(
            run_dir,
            after_sequence=baseline_sequence,
            poll_interval=poll_interval,
            max_wait_seconds=max(settle_seconds, poll_interval) * 2,
        )
        if packet is not None:
            return "existing_packet", packet
        raise WaitForConfirmationError("another waiter appears to be generating the next packet, but no new packet appeared")


def build_result_payload(
    *,
    run_state: dict[str, Any],
    packet: PacketSnapshot,
    resume_source: str,
) -> dict[str, Any]:
    return {
        "status": "resumed",
        "run_id": run_state.get("run_id"),
        "current_stage": run_state.get("current_stage"),
        "run_status": run_state.get("status"),
        "resume_source": resume_source,
        "packet_sequence": packet.sequence,
        "packet_path": str(packet.json_path),
        "markdown_path": str(packet.markdown_path) if packet.markdown_path else None,
        "decision_type": packet.content.get("decision_type"),
        "target": packet.content.get("target"),
    }


def validate_runtime_args(
    *,
    run_state_path: Path,
    manifests_dir: Path,
    poll_interval: float,
    settle_seconds: float,
    timeout: float | None,
) -> None:
    if not run_state_path.exists():
        raise WaitForConfirmationError(f"run state not found: {run_state_path}")
    if not manifests_dir.exists():
        raise WaitForConfirmationError(f"manifests dir not found: {manifests_dir}")
    if poll_interval <= 0:
        raise WaitForConfirmationError("--poll-interval must be > 0")
    if settle_seconds < 0:
        raise WaitForConfirmationError("--settle-seconds must be >= 0")
    if timeout is not None and timeout <= 0:
        raise WaitForConfirmationError("--timeout must be > 0")


def wait_for_confirmation_and_resume(
    *,
    run_state_path: Path,
    manifests_dir: Path,
    poll_interval: float = 1.0,
    settle_seconds: float = 1.5,
    timeout: float | None = None,
) -> tuple[dict[str, Any], PacketSnapshot, str]:
    validate_runtime_args(
        run_state_path=run_state_path,
        manifests_dir=manifests_dir,
        poll_interval=poll_interval,
        settle_seconds=settle_seconds,
        timeout=timeout,
    )

    state = load_run_state(run_state_path)
    run_dir = run_files.resolve_run_dir(run_state_path)
    if run_dir is None:
        raise WaitForConfirmationError(
            "--run-state must point to runs/<run_id>/run-state.json"
        )
    packet = latest_packet(run_dir)
    baseline_sequence = packet.sequence if packet is not None else 0

    if not is_waiting_for_confirmation(state):
        if packet is not None and packet.content.get("decision_type") != "wait_for_human":
            resume_source = "already_ready"
            resumed_packet = packet
        else:
            resume_source, resumed_packet = ensure_resumed_packet(
                run_state_path,
                manifests_dir,
                baseline_sequence=baseline_sequence,
                poll_interval=poll_interval,
                settle_seconds=settle_seconds,
            )
        final_state = load_run_state(run_state_path)
        return final_state, resumed_packet, resume_source

    print("等待人工确认。", file=sys.stderr)
    deadline = time.monotonic() + timeout if timeout is not None else None
    while True:
        if deadline is not None and time.monotonic() >= deadline:
            raise WaitTimeoutError("timed out while waiting for human confirmation")
        time.sleep(poll_interval)
        state = load_run_state(run_state_path)
        if is_waiting_for_confirmation(state):
            continue
        resume_source, resumed_packet = ensure_resumed_packet(
            run_state_path,
            manifests_dir,
            baseline_sequence=baseline_sequence,
            poll_interval=poll_interval,
            settle_seconds=settle_seconds,
        )
        final_state = load_run_state(run_state_path)
        return final_state, resumed_packet, resume_source


def render_resume_result(
    *,
    run_state: dict[str, Any],
    packet: PacketSnapshot,
    resume_source: str,
    output_format: str,
    pretty: bool,
) -> str:
    if output_format == "markdown":
        return packet.markdown or executor.markdown_packet(packet.content)

    payload = build_result_payload(
        run_state=run_state,
        packet=packet,
        resume_source=resume_source,
    )
    kwargs: dict[str, Any] = {"ensure_ascii": False}
    if pretty:
        kwargs["indent"] = 2
    return json.dumps(payload, **kwargs)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Wait for dev-shelf human confirmation and resume with the next packet."
    )
    parser.add_argument("--run-state", required=True, help="Path to runs/<run_id>/run-state.json.")
    parser.add_argument(
        "--manifests-dir",
        default="schemas/manifests",
        help="Directory containing active manifests.",
    )
    parser.add_argument(
        "--poll-interval",
        type=float,
        default=1.0,
        help="Polling interval in seconds while waiting for confirmation.",
    )
    parser.add_argument(
        "--settle-seconds",
        type=float,
        default=1.5,
        help="Grace period for an external writer to produce the next packet after confirmation.",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        help="Optional maximum wait time in seconds. Exits with code 124 on timeout.",
    )
    parser.add_argument(
        "--format",
        choices=["json", "markdown"],
        default="json",
        help="Stdout format after resuming.",
    )
    parser.add_argument("--pretty", action="store_true", help="Pretty-print JSON output.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    run_state_path = Path(args.run_state)
    manifests_dir = Path(args.manifests_dir)

    try:
        final_state, resumed_packet, resume_source = wait_for_confirmation_and_resume(
            run_state_path=run_state_path,
            manifests_dir=manifests_dir,
            poll_interval=args.poll_interval,
            settle_seconds=args.settle_seconds,
            timeout=args.timeout,
        )
    except WaitTimeoutError as exc:
        print(f"wait for confirmation timed out: {exc}", file=sys.stderr)
        return 124
    except WaitForConfirmationError as exc:
        print(f"wait for confirmation failed: {exc}", file=sys.stderr)
        return 1

    print(
        render_resume_result(
            run_state=final_state,
            packet=resumed_packet,
            resume_source=resume_source,
            output_format=args.format,
            pretty=args.pretty,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
