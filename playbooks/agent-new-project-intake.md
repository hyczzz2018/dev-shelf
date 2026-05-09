# Agent New Project Intake

Use this playbook when the user says something like:

- “I want to create a new project with dev-shelf”
- “Use dev-shelf to start a new feature”
- “Start this requirement with the dev-shelf flow”

The goal is simple:

the developer only answers questions and confirms key decisions;
the agent handles the background setup.

## 1. Ask Only the Minimum First

Start with only two required questions:

1. What is the project slug? Prefer lowercase letters, digits, `_`, or `-`, for example `dev_shelf_runs`.
2. What problem should this project solve? Rough input is fine.

Do not require the user to choose a task type in the first round.

## 2. Infer Task Type Before Asking for Confirmation

The agent should infer the likely task type from the rough requirement draft and routing guidance.

When replying, include:

1. the suggested task type, such as `feature`
2. a one-line reason
3. a short description of that task type
4. a confirmation question

Example:

```text
My current guess is `feature`.

Reason: this looks like an extension of an existing system rather than a brand-new standalone project.

`feature` fits work that adds capability or extends an existing workflow.

If that sounds right, I will continue as `feature`. If not, I can keep going as `general` for now and confirm it later.
```

## 3. Build Intake JSON Internally

The user should not write JSON by hand.

The agent should build an intake object like this:

```json
{
  "schema_version": "1.0",
  "project_name": "Human readable project name",
  "project_slug": "machine_readable_slug",
  "request_summary": "one-line summary",
  "requirement_draft": "rough requirement draft from the conversation",
  "task_type": "general",
  "suggested_task_type": "feature",
  "task_type_status": "tentative",
  "task_type_reason": "This extends an existing workflow, so it is closer to a feature than a brand-new project.",
  "task_type_description": "feature fits capability additions or workflow extensions inside an existing project.",
  "mode": "standard",
  "constraints": []
}
```

Rules:

- `request_summary` is only a short index
- full rough requirement goes into `requirement_draft`
- if task type is still not confirmed, keep `task_type = general`
- store the AI guess in `suggested_task_type`

## 4. Run the Backend Setup

The agent should write the intake JSON to a temporary file and run the setup script in the background:

```bash
python3 scripts/dev_shelf_start_project.py --intake /tmp/dev-shelf-intake.json --pretty
```

This creates:

- `docs/<project_slug>/<run_id>/requirement-draft.md`
- `runs/<run_id>/run-state.json`
- `runs/<run_id>/packets/0001-execution-packet.json`
- `runs/<run_id>/packets/0001-execution-packet.md`
- `runs/<run_id>/events/`
- `runs/<run_id>/artifacts/`

## 5. What the Agent Should Return

Do not dump the command back to the user.

Return only:

- where the rough requirement draft was saved
- where the run directory was created
- whether task type is `tentative` or `confirmed`
- what the next step is

Example:

```text
I created the dev-shelf run.

Requirement draft:
docs/dev_shelf_runs/requirement-draft.md

Run directory:
runs/run_dev_shelf_runs_20260413000000

Current task type is still tentative. My suggestion is `feature`, but I started the run as `general` so we can confirm it later without blocking progress.

Next I will generate the requirement confirmation checklist for review.
```
