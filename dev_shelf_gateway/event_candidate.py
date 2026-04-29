from __future__ import annotations

import copy
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

if __package__ in {None, ""}:
    from artifact_result import GatewayArtifactResult
    from runtime_event_sink import utc_now
else:
    from .artifact_result import GatewayArtifactResult
    from .runtime_event_sink import utc_now


EVENT_CANDIDATE_SCHEMA_VERSION = "1.0"


class EventCandidateError(ValueError):
    pass


@dataclass(frozen=True)
class GatewayEventCandidate:
    candidate_id: str
    artifact_id: str
    event: dict[str, Any]
    source_output: dict[str, Any]
    reason: str
    review_required: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "candidate_id": self.candidate_id,
            "artifact_id": self.artifact_id,
            "event": self.event,
            "source_output": self.source_output,
            "reason": self.reason,
            "review_required": self.review_required,
        }


@dataclass(frozen=True)
class GatewaySkippedCandidate:
    artifact_id: str
    reason: str
    source_output: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "artifact_id": self.artifact_id,
            "reason": self.reason,
            "source_output": self.source_output,
        }


@dataclass(frozen=True)
class GatewayEventCandidates:
    schema_version: str
    generated_at: str
    run_id: str | None
    gateway_session_id: str
    gateway_result_path: str
    candidates: tuple[GatewayEventCandidate, ...]
    skipped: tuple[GatewaySkippedCandidate, ...]
    summary: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "generated_at": self.generated_at,
            "run_id": self.run_id,
            "gateway_session_id": self.gateway_session_id,
            "gateway_result_path": self.gateway_result_path,
            "summary": self.summary,
            "candidates": [item.to_dict() for item in self.candidates],
            "skipped": [item.to_dict() for item in self.skipped],
        }


class EventCandidateBuilder:
    def build(
        self,
        *,
        packet: dict[str, Any],
        gateway_result: GatewayArtifactResult,
        gateway_result_path: Path,
    ) -> GatewayEventCandidates:
        outputs_by_id = {
            str(item.get("artifact_id")): item
            for item in (packet.get("outputs_to_produce") or [])
            if isinstance(item, dict) and item.get("artifact_id")
        }
        candidates: list[GatewayEventCandidate] = []
        skipped: list[GatewaySkippedCandidate] = []

        for output_result in gateway_result.outputs:
            source_output = outputs_by_id.get(output_result.artifact_id, {})
            candidate = self._candidate_for_output(
                index=len(candidates) + 1,
                output_result=output_result.to_dict(),
                source_output=source_output,
            )
            if isinstance(candidate, GatewayEventCandidate):
                candidates.append(candidate)
            else:
                skipped.append(candidate)

        summary = {
            "candidate_count": len(candidates),
            "skipped_count": len(skipped),
            "review_required_candidate_count": sum(1 for item in candidates if item.review_required),
        }
        return GatewayEventCandidates(
            schema_version=EVENT_CANDIDATE_SCHEMA_VERSION,
            generated_at=utc_now(),
            run_id=gateway_result.run_id,
            gateway_session_id=gateway_result.gateway_session_id,
            gateway_result_path=str(gateway_result_path),
            candidates=tuple(candidates),
            skipped=tuple(skipped),
            summary=summary,
        )

    def write(self, candidates: GatewayEventCandidates, session_dir: Path) -> dict[str, Any]:
        json_path = session_dir / "gateway-event-candidates.json"
        markdown_path = session_dir / "gateway-event-candidates.md"
        json_path.write_text(
            json.dumps(candidates.to_dict(), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        markdown_path.write_text(self.render_markdown(candidates), encoding="utf-8")
        return {
            "gateway_event_candidates_json": str(json_path),
            "gateway_event_candidates_markdown": str(markdown_path),
            "event_candidate_summary": candidates.summary,
        }

    def render_markdown(self, candidates: GatewayEventCandidates) -> str:
        lines = [
            "# Gateway Event Candidates",
            "",
            f"- schema_version: `{candidates.schema_version}`",
            f"- run_id: `{candidates.run_id}`",
            f"- gateway_session_id: `{candidates.gateway_session_id}`",
            f"- gateway_result_path: `{candidates.gateway_result_path}`",
            "",
            "## Summary",
            "",
        ]
        for key, value in candidates.summary.items():
            lines.append(f"- {key}: `{value}`")
        lines.extend(["", "## Candidates", ""])
        if not candidates.candidates:
            lines.append("- No event candidates.")
        for item in candidates.candidates:
            lines.extend(
                [
                    f"### {item.candidate_id}",
                    "",
                    f"- artifact_id: `{item.artifact_id}`",
                    f"- event_type: `{item.event.get('event_type')}`",
                    f"- artifact_status: `{item.event.get('artifact_status')}`",
                    f"- path: `{item.event.get('path')}`",
                    f"- review_required: `{item.review_required}`",
                    f"- reason: `{item.reason}`",
                    "",
                ]
            )
        lines.extend(["## Skipped", ""])
        if not candidates.skipped:
            lines.append("- No skipped outputs.")
        for item in candidates.skipped:
            lines.append(f"- `{item.artifact_id}`: {item.reason}")
        return "\n".join(lines).rstrip() + "\n"

    def _candidate_for_output(
        self,
        *,
        index: int,
        output_result: dict[str, Any],
        source_output: dict[str, Any],
    ) -> GatewayEventCandidate | GatewaySkippedCandidate:
        artifact_id = str(output_result.get("artifact_id") or "unknown")
        if output_result.get("policy_violation"):
            return GatewaySkippedCandidate(artifact_id, "policy_violation", output_result)
        if not output_result.get("produced"):
            return GatewaySkippedCandidate(artifact_id, "not_produced", output_result)

        produced_path = self._first_produced_path(output_result)
        if not produced_path:
            return GatewaySkippedCandidate(artifact_id, "no_allowed_produced_path", output_result)

        event_template = source_output.get("state_event_on_draft")
        if not isinstance(event_template, dict):
            return GatewaySkippedCandidate(artifact_id, "missing_state_event_on_draft", output_result)

        event = copy.deepcopy(event_template)
        event["path"] = produced_path
        event.setdefault("artifact_id", artifact_id)
        event.setdefault("artifact_status", output_result.get("status_on_produce") or "draft")
        event.setdefault("actor", "ai")
        event.setdefault("event_type", "artifact_status_changed")
        event.setdefault("schema_version", "1.0")

        review_required = output_result.get("review_required") is not False
        reason = "produced output requires human review" if review_required else "produced output does not require human review"
        return GatewayEventCandidate(
            candidate_id=f"candidate-{index:04d}-{artifact_id}",
            artifact_id=artifact_id,
            event=event,
            source_output=output_result,
            reason=reason,
            review_required=review_required,
        )

    @staticmethod
    def _first_produced_path(output_result: dict[str, Any]) -> str | None:
        for path_result in output_result.get("declared_paths") or []:
            if path_result.get("exists") and path_result.get("is_file") and path_result.get("allowed"):
                return path_result.get("path")
        return None
