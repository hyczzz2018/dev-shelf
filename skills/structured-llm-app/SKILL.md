---
name: structured-llm-app
description: Reference skill for designing and implementing structured-output LLM applications with consistent project layering, settings loading, provider-aware llm client setup, spec-first workflow, and reusable prompt/service patterns. Use when starting a new project, drafting a spec from a real requirement, or deciding what code patterns to reuse from prior projects.
---

Use this skill when the task is to create a new project or feature that should follow the same engineering style as prior structured-output LLM projects.

## Workflow

1. Read the real user requirement first.
2. Read [references/spec-template.md](references/spec-template.md) and output a spec before writing code when the project scope is new or still moving.
3. Reuse the layering described in [references/llm-project-pattern.md](references/llm-project-pattern.md).
4. Reuse code patterns from:
   - [references/settings-pattern.py](references/settings-pattern.py)
   - [references/llm-client-pattern.py](references/llm-client-pattern.py)
5. If the reference patterns do not fit the requirement, say which parts are reusable and which parts should change.
6. Do not force business-specific services into the shared pattern; only reuse infrastructure and workflow where it is genuinely common.

## What Is Reusable

Prefer reusing these parts:

- `.env` and environment loading pattern
- provider-aware LLM config resolution
- structured output client abstraction
- prompt organization pattern
- schema-driven service layering
- spec-first project planning

Do not blindly reuse these parts:

- business-specific database fields
- domain-specific services
- exact prompt wording for unrelated domains
- frontend page structure unless the product shape is clearly similar

## Reference Files

- Project layering and reuse rules: [references/llm-project-pattern.md](references/llm-project-pattern.md)
- Spec template: [references/spec-template.md](references/spec-template.md)
- Settings example: [references/settings-pattern.py](references/settings-pattern.py)
- LLM client example: [references/llm-client-pattern.py](references/llm-client-pattern.py)
