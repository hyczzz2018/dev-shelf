from __future__ import annotations

import json
import logging
import os
import subprocess
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

logger = logging.getLogger(__name__)


class PiRpcProcessError(RuntimeError):
    pass


@dataclass
class _PendingRequest:
    event: threading.Event
    response: dict[str, Any] | None = None
    error: str | None = None


def classify_payload(payload: dict[str, Any]) -> str:
    raw_type = str(payload.get("type") or payload.get("event") or payload.get("kind") or "").lower()
    if "tool" in raw_type:
        return "tool"
    if "text" in raw_type or "message" in raw_type or "delta" in raw_type:
        return "text"
    if "response" in raw_type:
        return "response"
    return "lifecycle"


class PiRpcProcess:
    def __init__(
        self,
        *,
        pi_program: str = "pi",
        pi_args: list[str] | None = None,
        cwd: Path,
        provider: str | None = None,
        model: str | None = None,
        thinking: str | None = None,
        session_dir: Path | None = None,
        no_session: bool = False,
        api_key: str | None = None,
        env: dict[str, str] | None = None,
        event_handler: Callable[[str, Any], None] | None = None,
    ) -> None:
        self.pi_program = pi_program
        self.pi_args = list(pi_args or [])
        self.cwd = cwd
        self.provider = provider
        self.model = model
        self.thinking = thinking
        self.session_dir = session_dir
        self.no_session = no_session
        self.api_key = api_key
        self.env = dict(env or {})
        self.event_handler = event_handler
        self.process: subprocess.Popen[str] | None = None
        self._lock = threading.Lock()
        self._stdout_thread: threading.Thread | None = None
        self._stderr_thread: threading.Thread | None = None
        self._request_counter = 0
        self._pending: dict[str, _PendingRequest] = {}
        self._command: list[str] = []

    def command_preview(self) -> list[str]:
        preview = list(self._command)
        if not preview:
            preview = self._build_command()
        if "--api-key" in preview:
            index = preview.index("--api-key")
            if index + 1 < len(preview):
                preview[index + 1] = "<redacted>"
        return preview

    def _build_command(self) -> list[str]:
        command = [self.pi_program, *self.pi_args, "--mode", "rpc"]
        if self.provider:
            command.extend(["--provider", self.provider])
        if self.model:
            command.extend(["--model", self.model])
        if self.thinking:
            command.extend(["--thinking", self.thinking])
        if self.no_session:
            command.append("--no-session")
        elif self.session_dir:
            command.extend(["--session-dir", str(self.session_dir)])
        if self.api_key:
            command.extend(["--api-key", self.api_key])
        return command

    def start(self) -> None:
        if self.process is not None:
            raise PiRpcProcessError("pi RPC process already started")
        self._command = self._build_command()
        process_env = None
        if self.env:
            process_env = os.environ.copy()
            process_env.update(self.env)
        try:
            self.process = subprocess.Popen(
                self._command,
                cwd=str(self.cwd),
                env=process_env,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1,
            )
        except FileNotFoundError as exc:
            raise PiRpcProcessError(f"failed to start pi RPC process: {exc}") from exc

        self._stdout_thread = threading.Thread(target=self._read_stdout, daemon=True)
        self._stderr_thread = threading.Thread(target=self._read_stderr, daemon=True)
        self._stdout_thread.start()
        self._stderr_thread.start()
        time.sleep(0.05)
        if self.process.poll() is not None:
            raise PiRpcProcessError(f"pi RPC process exited immediately with code {self.process.returncode}")

    def _emit(self, kind: str, payload: Any) -> None:
        if self.event_handler:
            self.event_handler(kind, payload)

    def _fail_pending(self, error: str) -> None:
        with self._lock:
            pending = list(self._pending.values())
            self._pending.clear()
        for item in pending:
            item.error = error
            item.event.set()

    def _read_stdout(self) -> None:
        assert self.process is not None
        assert self.process.stdout is not None
        for line in self.process.stdout:
            line = line.rstrip("\n")
            if not line:
                continue
            try:
                payload = json.loads(line)
            except json.JSONDecodeError:
                logger.debug("pi RPC non-JSON stdout: %s", line[:200])
                self._emit("stdout_text", {"line": line})
                continue

            if payload.get("type") == "response" and payload.get("id"):
                request_id = str(payload["id"])
                with self._lock:
                    pending = self._pending.pop(request_id, None)
                if pending is not None:
                    pending.response = payload
                    pending.event.set()
                    continue
            self._emit(classify_payload(payload), payload)
        self._fail_pending("pi RPC stdout closed")

    def _read_stderr(self) -> None:
        assert self.process is not None
        assert self.process.stderr is not None
        for line in self.process.stderr:
            stripped = line.rstrip("\n")
            if stripped:
                logger.warning("pi RPC stderr: %s", stripped[:500])
            self._emit("stderr", {"line": stripped})

    def send_command(self, command: dict[str, Any], *, timeout: float) -> dict[str, Any]:
        if self.process is None or self.process.stdin is None:
            raise PiRpcProcessError("pi RPC process is not running")
        with self._lock:
            self._request_counter += 1
            request_id = command.get("id") or f"req-{self._request_counter}"
            pending = _PendingRequest(event=threading.Event())
            self._pending[str(request_id)] = pending
        payload = {**command, "id": request_id}
        try:
            self.process.stdin.write(json.dumps(payload, ensure_ascii=False) + "\n")
            self.process.stdin.flush()
        except BrokenPipeError as exc:
            with self._lock:
                self._pending.pop(str(request_id), None)
            raise PiRpcProcessError("pi RPC stdin is closed") from exc

        if not pending.event.wait(timeout):
            with self._lock:
                self._pending.pop(str(request_id), None)
            logger.error("pi RPC timeout after %.1fs for command=%s", timeout, command.get("type"))
            raise PiRpcProcessError(f"timed out waiting for response to command `{command.get('type')}`")
        if pending.error:
            raise PiRpcProcessError(pending.error)
        assert pending.response is not None
        return pending.response

    def stop(self, *, kill_after: float = 1.0) -> None:
        if self.process is None:
            return
        process = self.process
        self.process = None
        if process.poll() is None:
            process.terminate()
            deadline = time.monotonic() + kill_after
            while time.monotonic() < deadline:
                if process.poll() is not None:
                    break
                time.sleep(0.05)
            if process.poll() is None:
                process.kill()
        if process.stdin is not None:
            process.stdin.close()
        if process.stdout is not None:
            process.stdout.close()
        if process.stderr is not None:
            process.stderr.close()
        self._fail_pending("pi RPC process stopped")
