"""Reusable dev-shelf Agent Gateway package."""

from .gateway_runner import (
    DevShelfPacketAdapter,
    GatewayRunConfig,
    GatewayRunner,
    GatewayRunnerError,
    PiRpcAdapter,
    resolve_account_dir,
)
from .context_materializer import (
    ContextMaterializer,
    ContextMaterializerError,
    MaterializedContext,
    MaterializedContextItem,
)
from .artifact_result import (
    ARTIFACT_RESULT_SCHEMA_VERSION,
    ArtifactResultCollector,
    ArtifactResultError,
    GatewayArtifactResult,
    OutputArtifactResult,
    OutputPathResult,
    collect_execution_evidence,
    render_execution_evidence_markdown,
)
from .event_candidate import (
    EVENT_CANDIDATE_SCHEMA_VERSION,
    EventCandidateBuilder,
    EventCandidateError,
    GatewayEventCandidate,
    GatewayEventCandidates,
    GatewaySkippedCandidate,
)
from .runtime_event_sink import RUNTIME_EVENT_SCHEMA_VERSION, RuntimeEventSink
from .runtime_event_reader import (
    RUNTIME_EVENT_READ_SCHEMA_VERSION,
    RuntimeEventReadError,
    read_runtime_events,
)
from .workbench_stream_event import (
    WORKBENCH_STREAM_EVENT_SCHEMA_VERSION,
    normalize_runtime_event,
    normalize_runtime_events,
    normalize_runtime_events_page,
)
from .gateway_session_api import (
    GATEWAY_STATUS_SCHEMA_VERSION,
    GatewaySessionApiError,
    get_gateway_session_status,
    read_gateway_session_events,
    read_gateway_session_stream_events,
)
from .workflow_actions import (
    WORKFLOW_ACTION_SCHEMA_VERSION,
    WorkflowActionError,
    apply_gateway_candidate,
    continue_enter_stage,
    route_run_state,
    validate_run_dir,
    write_next_packet,
)

__all__ = [
    "ContextMaterializer",
    "ContextMaterializerError",
    "ARTIFACT_RESULT_SCHEMA_VERSION",
    "ArtifactResultCollector",
    "ArtifactResultError",
    "collect_execution_evidence",
    "DevShelfPacketAdapter",
    "EVENT_CANDIDATE_SCHEMA_VERSION",
    "EventCandidateBuilder",
    "EventCandidateError",
    "GatewayRunConfig",
    "GatewayEventCandidate",
    "GatewayEventCandidates",
    "GatewayRunner",
    "GatewayRunnerError",
    "GatewaySkippedCandidate",
    "GATEWAY_STATUS_SCHEMA_VERSION",
    "GatewaySessionApiError",
    "GatewayArtifactResult",
    "MaterializedContext",
    "MaterializedContextItem",
    "OutputArtifactResult",
    "OutputPathResult",
    "PiRpcAdapter",
    "render_execution_evidence_markdown",
    "RUNTIME_EVENT_READ_SCHEMA_VERSION",
    "RUNTIME_EVENT_SCHEMA_VERSION",
    "RuntimeEventReadError",
    "RuntimeEventSink",
    "WORKBENCH_STREAM_EVENT_SCHEMA_VERSION",
    "WORKFLOW_ACTION_SCHEMA_VERSION",
    "WorkflowActionError",
    "apply_gateway_candidate",
    "continue_enter_stage",
    "get_gateway_session_status",
    "normalize_runtime_event",
    "normalize_runtime_events",
    "normalize_runtime_events_page",
    "read_gateway_session_events",
    "read_gateway_session_stream_events",
    "read_runtime_events",
    "resolve_account_dir",
    "route_run_state",
    "validate_run_dir",
    "write_next_packet",
]
