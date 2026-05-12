from __future__ import annotations

import logging
import re
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from artifact_result import ArtifactResultCollector, ArtifactResultError
    from context_materializer import ContextMaterializer, ContextMaterializerError, MaterializedContext
    from event_candidate import EventCandidateBuilder, EventCandidateError
    from packet_resolver import PacketResolverError, ResolvedPacket, resolve_packet
    from pi_rpc_process import PiRpcProcess, PiRpcProcessError
    from prompt_builder import build_prompt
    from runtime_event_sink import RuntimeEventSink, utc_now
else:
    from .artifact_result import ArtifactResultCollector, ArtifactResultError
    from .context_materializer import ContextMaterializer, ContextMaterializerError, MaterializedContext
    from .event_candidate import EventCandidateBuilder, EventCandidateError
    from .packet_resolver import PacketResolverError, ResolvedPacket, resolve_packet
    from .pi_rpc_process import PiRpcProcess, PiRpcProcessError
    from .prompt_builder import build_prompt
    from .runtime_event_sink import RuntimeEventSink, utc_now

logger = logging.getLogger(__name__)


from dev_shelf.config import config as _ds_config

PI_ACCOUNT_ENV_VAR = "PI_CODING_AGENT_DIR"
PI_ACCOUNT_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")


class GatewayRunnerError(RuntimeError):
    pass


@dataclass(frozen=True)
class GatewayRunConfig:
    root_dir: Path
    run_id: str | None = None
    packet_json: Path | None = None
    provider: str | None = None
    model: str | None = None
    thinking: str | None = None
    account: str | None = None
    account_dir: Path | None = None
    session_dir: Path | None = None
    no_session: bool = False
    api_key: str | None = None
    pi_program: str = "pi"
    pi_args: tuple[str, ...] = ()
    request_timeout_seconds: float = 10.0
    poll_interval_seconds: float = 0.2
    post_prompt_grace_seconds: float = 0.5
    abort_after_seconds: float | None = None
    required_context_max_chars_per_item: int = 20_000


def model_refs(models_payload: list[dict[str, Any]]) -> list[str]:
    refs: list[str] = []
    for item in models_payload:
        provider = item.get("provider")
        model_id = item.get("id")
        if provider and model_id:
            refs.append(f"{provider}/{model_id}")
    return refs


def resolve_account_dir(account: str | None, account_dir: Path | str | None) -> tuple[str | None, Path | None]:
    account_name = account.strip().lower() if account else None
    if account_name and not PI_ACCOUNT_PATTERN.fullmatch(account_name):
        raise GatewayRunnerError(f"invalid --account value: {account!r}")

    if account_dir:
        resolved_account_dir = Path(account_dir).expanduser().resolve()
        resolved_account_name = account_name or "custom"
    elif account_name:
        mapped = _ds_config.pi_account_dirs.get(account_name, f".pi/agent-codex-{account_name}")
        resolved_account_dir = (Path.home() / mapped).resolve()
        resolved_account_name = account_name
    else:
        return None, None

    if not resolved_account_dir.is_dir():
        raise GatewayRunnerError(f"pi account directory does not exist: {resolved_account_dir}")
    return resolved_account_name, resolved_account_dir


def state_data(response: dict[str, Any]) -> dict[str, Any]:
    data = response.get("data")
    return data if isinstance(data, dict) else {}


class DevShelfPacketAdapter:
    def __init__(self, config: GatewayRunConfig) -> None:
        self.config = config

    def resolve(self) -> ResolvedPacket:
        return resolve_packet(
            self.config.root_dir.resolve(),
            run_id=self.config.run_id,
            packet_json=self.config.packet_json.resolve() if self.config.packet_json else None,
        )

    def materialize_context(self, packet: dict[str, Any]) -> MaterializedContext:
        return ContextMaterializer(
            root_dir=self.config.root_dir,
            max_chars_per_item=self.config.required_context_max_chars_per_item,
        ).materialize(packet)

    def build_prompt(self, packet: dict[str, Any], materialized_context: MaterializedContext) -> str:
        return build_prompt(packet, materialized_context=materialized_context.to_prompt_context())

    def collect_artifact_result(
        self,
        resolved: ResolvedPacket,
        *,
        gateway_session_id: str,
        status: str,
    ) -> dict[str, Any]:
        collector = ArtifactResultCollector(root_dir=self.config.root_dir)
        session_dir = resolved.run_dir / "artifacts" / "pi-agent-gateway" / gateway_session_id
        materialized_paths = collector.materialize_implicit_outputs(
            packet=resolved.packet,
            packet_path=resolved.packet_path,
            session_dir=session_dir,
            gateway_session_id=gateway_session_id,
            status=status,
        )
        result = collector.collect(
            packet=resolved.packet,
            packet_path=resolved.packet_path,
            gateway_session_id=gateway_session_id,
            status=status,
            session_dir=session_dir,
        )
        updates = collector.write(result, session_dir)
        if materialized_paths:
            updates["materialized_output_paths"] = [str(path) for path in materialized_paths]
        candidate_builder = EventCandidateBuilder()
        candidates = candidate_builder.build(
            packet=resolved.packet,
            gateway_result=result,
            gateway_result_path=Path(updates["gateway_result_json"]),
        )
        updates.update(candidate_builder.write(candidates, session_dir))
        return updates

    def starting_metadata(
        self,
        resolved: ResolvedPacket,
        prompt: str,
        *,
        account_name: str | None,
        account_dir: Path | None,
        materialized_context: MaterializedContext,
    ) -> dict[str, Any]:
        packet = resolved.packet
        workspace = packet["workspace"]
        runtime = packet["agent_runtime_contract"]
        return {
            "status": "starting",
            "started_at": utc_now(),
            "run_id": resolved.run_id,
            "packet_path": str(resolved.packet_path),
            "packet_target": packet.get("target"),
            "provider": self.config.provider,
            "model": self.config.model,
            "thinking": self.config.thinking,
            "pi_account": account_name,
            "pi_account_dir": str(account_dir) if account_dir else None,
            "workspace_project_path": workspace.get("project_path"),
            "workspace_allowed_read_paths": workspace.get("allowed_read_paths"),
            "workspace_allowed_write_paths": workspace.get("allowed_write_paths"),
            "execution_todo_confirmed": runtime.get("execution_todo_confirmed"),
            "materialized_context": materialized_context.to_metadata(),
            "prompt_preview": prompt[:800],
        }


class PiRpcAdapter:
    def __init__(self, process: PiRpcProcess) -> None:
        self.process = process

    @classmethod
    def from_config(
        cls,
        config: GatewayRunConfig,
        *,
        cwd: Path,
        account_dir: Path | None,
        event_handler: Callable[[str, Any], None],
    ) -> "PiRpcAdapter":
        return cls(
            PiRpcProcess(
                pi_program=config.pi_program,
                pi_args=list(config.pi_args),
                cwd=cwd,
                provider=config.provider,
                model=config.model,
                thinking=config.thinking,
                session_dir=config.session_dir.resolve() if config.session_dir else None,
                no_session=config.no_session,
                api_key=config.api_key,
                env={PI_ACCOUNT_ENV_VAR: str(account_dir)} if account_dir else None,
                event_handler=event_handler,
            )
        )

    def command_preview(self) -> list[str]:
        return self.process.command_preview()

    def start(self) -> None:
        self.process.start()

    def stop(self) -> None:
        self.process.stop()

    def get_state(self, *, timeout: float) -> dict[str, Any]:
        return self.process.send_command({"type": "get_state"}, timeout=timeout)

    def get_available_models(self, *, timeout: float) -> dict[str, Any]:
        return self.process.send_command({"type": "get_available_models"}, timeout=timeout)

    def prompt(self, message: str, *, timeout: float) -> dict[str, Any]:
        return self.process.send_command({"type": "prompt", "message": message}, timeout=timeout)

    def abort(self, *, timeout: float) -> dict[str, Any]:
        return self.process.send_command({"type": "abort"}, timeout=timeout)


class GatewayRunner:
    def __init__(self, packet_adapter: type[DevShelfPacketAdapter] = DevShelfPacketAdapter) -> None:
        self.packet_adapter_type = packet_adapter

    def run(self, config: GatewayRunConfig) -> dict[str, Any]:
        if not config.run_id and not config.packet_json:
            raise GatewayRunnerError("either --run-id or --packet-json is required")

        account_name, account_dir = resolve_account_dir(config.account, config.account_dir)
        logger.info("Gateway starting for run=%s provider=%s model=%s", config.run_id, config.provider, config.model)
        packet_adapter = self.packet_adapter_type(config)

        try:
            resolved = packet_adapter.resolve()
            materialized_context = packet_adapter.materialize_context(resolved.packet)
        except (PacketResolverError, ContextMaterializerError) as exc:
            raise GatewayRunnerError(str(exc)) from exc

        prompt = packet_adapter.build_prompt(resolved.packet, materialized_context)
        packet = resolved.packet
        workspace = packet["workspace"]

        sink = RuntimeEventSink.create_for_run(
            resolved.run_dir,
            metadata=packet_adapter.starting_metadata(
                resolved,
                prompt,
                account_name=account_name,
                account_dir=account_dir,
                materialized_context=materialized_context,
            ),
        )

        def handle_event(kind: str, payload: Any) -> None:
            sink.append(kind, payload)

        process = PiRpcAdapter.from_config(
            config,
            cwd=Path(workspace["project_path"]),
            account_dir=account_dir,
            event_handler=handle_event,
        )
        sink.update_metadata(pi_command=process.command_preview())

        result: dict[str, Any] | None = None
        failure_message: str | None = None

        try:
            process.start()
            initial_state = process.get_state(timeout=config.request_timeout_seconds)
            initial_state_data = state_data(initial_state)
            sink.update_metadata(
                pi_session_id=initial_state_data.get("sessionId"),
                pi_session_file=initial_state_data.get("sessionFile"),
                initial_state=initial_state_data,
            )
            self._log_response(sink, initial_state)

            available_models = process.get_available_models(timeout=config.request_timeout_seconds)
            self._log_response(sink, available_models)
            models_payload = (available_models.get("data") or {}).get("models") or []
            sink.update_metadata(
                available_model_refs=model_refs(models_payload)[:50],
                available_model_count=len(models_payload),
            )

            prompt_response = process.prompt(prompt, timeout=config.request_timeout_seconds)
            self._log_response(sink, prompt_response)
            prompt_accepted_at = time.monotonic()
            abort_requested = False
            abort_response: dict[str, Any] | None = None
            last_state_data = initial_state_data

            while True:
                if (
                    config.abort_after_seconds is not None
                    and not abort_requested
                    and time.monotonic() - prompt_accepted_at >= config.abort_after_seconds
                ):
                    abort_requested = True
                    sink.update_metadata(abort_requested=True, abort_requested_at=utc_now())
                    abort_response = process.abort(timeout=config.request_timeout_seconds)
                    self._log_response(sink, abort_response)

                time.sleep(config.poll_interval_seconds)
                state_response = process.get_state(timeout=config.request_timeout_seconds)
                last_state_data = state_data(state_response)
                sink.update_metadata(last_state=last_state_data)

                if time.monotonic() - prompt_accepted_at < config.post_prompt_grace_seconds:
                    continue
                if not last_state_data.get("isStreaming") and not last_state_data.get("pendingMessageCount", 0):
                    result = {
                        "status": "completed",
                        "run_id": resolved.run_id,
                        "packet_path": str(resolved.packet_path),
                        "runtime_dir": str(sink.session_dir),
                        "pi_session_id": last_state_data.get("sessionId") or initial_state_data.get("sessionId"),
                        "abort_requested": abort_requested,
                        "abort_response": abort_response,
                        "final_state": last_state_data,
                    }
                    return result
        except (PiRpcProcessError, OSError, ValueError) as exc:
            failure_message = str(exc)
            logger.error("Gateway run failed for run=%s: %s", config.run_id, exc)
            raise GatewayRunnerError(str(exc)) from exc
        finally:
            process.stop()
            finalize_status = "completed" if result is not None else "failed"
            artifact_result_updates: dict[str, Any] = {}
            try:
                artifact_result_updates = packet_adapter.collect_artifact_result(
                    resolved,
                    gateway_session_id=sink.gateway_session_id,
                    status=finalize_status,
                )
            except (ArtifactResultError, EventCandidateError, OSError, ValueError) as exc:
                logger.warning("Gateway artifact collection failed for run=%s: %s", config.run_id, exc)
                artifact_result_updates = {"artifact_result_error": str(exc)}

            if result is not None:
                logger.info("Gateway completed successfully for run=%s session=%s", config.run_id, sink.gateway_session_id)
                sink.finalize(
                    status="completed",
                    final_state=result.get("final_state"),
                    abort_requested=result.get("abort_requested"),
                    **artifact_result_updates,
                )
            else:
                logger.error("Gateway failed for run=%s: %s", config.run_id, failure_message)
                sink.finalize(
                    status="failed",
                    error=failure_message or "gateway run did not complete",
                    **artifact_result_updates,
                )

    @staticmethod
    def _log_response(sink: RuntimeEventSink, response: dict[str, Any]) -> None:
        sink.append("response", response)
