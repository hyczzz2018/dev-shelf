# dev-shelf

`dev-shelf` is a workflow shelf for AI-assisted software development.

It is not a single skill. It is the coordination layer across:

- routing rules
- playbooks
- reusable skills
- templates
- machine-readable schemas

Its job is not “generate code as fast as possible”. Its job is:

- reduce useless back-and-forth with the coding agent
- keep development output stable
- make AI follow the same workflow across runs
- preserve human approval on important decisions

## Default Agent Entry

If the user says something like:

- “I want to create a new project with dev-shelf”
- “Use dev-shelf to start a new feature”
- “Start this requirement with the dev-shelf flow”

the agent should treat that as a conversational intake trigger.

Do not start by dumping commands to the user.
Do not ask the user to manually build JSON.
Do not ask the user to classify the task first unless they already did.

The default reference for this entry is:

- `playbooks/agent-new-project-intake.md`

## Default Agent Behavior

1. Ask for the minimum required information:
   - project slug
   - rough requirement draft
2. Infer the likely task type from the requirement draft.
3. Reply with:
   - suggested task type
   - one-line reason
   - short description of that task type
   - a confirmation question
4. If task type is not confirmed yet, start the run as `general`.
5. In the background, create:
   - `docs/<project_slug>/requirement-draft.md`
   - `runs/<run_id>/run-state.json`
   - the first execution packet
6. Return only the paths, current status, and the next required confirmation.

## Core Rule

Task type inference belongs to the agent.
Task type confirmation belongs to the human.
Task type uncertainty must not block run creation.

When task type is still tentative:

- `suggested_task_type` keeps the AI guess
- `task_type` stays `general`
- the run continues without overcommitting to the wrong workflow

## Structure

- `catalog/`: routing and task-type guidance
- `playbooks/`: multi-step workflows
- `skills/`: reusable implementation patterns
- `templates/`: stable output formats
- `schemas/`: machine-readable state and contract layer

Current repository state is still an early operational skeleton, but the intended direction is already explicit: AI should follow workflow, not freestyle.
