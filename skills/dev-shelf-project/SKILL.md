---
name: dev-shelf-project
description: Project conventions for working inside the dev-shelf repository. Use when changing dev-shelf workflow, manifests, run-state/events, execution packets, skills, templates, or tests.
---

Use this skill as stable project background only. Current user instructions, the latest execution packet, current artifacts, and explicit task TODOs override this skill.

## Repo Map

- `schemas/`: machine contracts for manifests, run-state, events, project intake, examples, and display labels.
- `schemas/manifests/`: active workflow unit definitions consumed by the router.
- `scripts/`: runtime helpers for init/start, routing, packet generation, event emission, state updates, run validation, and resume/wait flows.
- `templates/`: human-facing artifact templates.
- `skills/`: reusable agent skills and project knowledge.
- `docs/`: human-reviewed task artifacts and architecture notes.
- `runs/<run_id>/`: run-local state, events, packets, and run-bound artifacts.
- `spikes/`: experiments that may inform future runtime or gateway integration.
- `tests/`: regression tests for routing, packet generation, workspace contracts, gateway spikes, and confirmation flows.

## Core Flow

`run-state.json` is the current fact index. State changes must be represented as events and applied through state updater helpers.

Normal loop:

1. `dev_shelf_runner.py` reads run-state.
2. `dev_shelf_router.py` chooses wait, manifest, stage enter, blocked, or no route.
3. `dev_shelf_manifest_executor.py` builds the execution packet.
4. An agent produces artifacts according to the packet.
5. `dev_shelf_emit_event.py` or `dev_shelf_state_updater.py` records events and updates run-state.
6. Runner writes the next packet pair.

## Commands

- Run tests: `python3 -m unittest discover -s tests`
- Route a run: `python3 scripts/dev_shelf_router.py --run-state runs/<run_id>/run-state.json --pretty`
- Write next packet pair: `python3 scripts/dev_shelf_runner.py --run-state runs/<run_id>/run-state.json --write-packet-pair --pretty`
- Apply an artifact event: `python3 scripts/dev_shelf_emit_event.py artifact --run-state runs/<run_id>/run-state.json --artifact-id <id> --artifact-status <status> --actor <ai|human|system> --apply --pretty`
- Validate a run: `python3 scripts/dev_shelf_validate_run.py runs/<run_id> --pretty`

## Stable Constraints

- Do not hand-edit `run-state.json` for workflow changes when an event can express the change.
- Do not bypass human gates. `spec`, `reuse_decision`, and `execution_todo` must be approved before later stages depend on them.
- Workspace confirmation controls real project read/write access. `execution_todo` approval controls code modification.
- Execution packets have two surfaces: JSON is the full machine contract; Markdown is the compact agent view.
- `context_inputs.required` is the default load set. Optional context requires a stated reason.
- Old packets, event logs, and unlisted docs/runs are audit/debug material by default, not normal execution context.
- Markdown artifacts are human review material. JSON companions may provide machine-readable execution contracts, but they do not replace human gates.

## Danger Zones

- `scripts/dev_shelf_router.py`: changes affect stage progression and gate enforcement.
- `scripts/dev_shelf_manifest_executor.py`: changes affect every agent packet.
- `scripts/dev_shelf_state_updater.py`: changes affect run-state truth and gate synchronization.
- `schemas/*.schema.json`: changes can invalidate existing runs and examples.
- `runs/`: historical evidence; avoid rewriting old run history unless the task explicitly asks for migration or repair.
