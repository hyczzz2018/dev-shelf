# LLM Project Pattern

Use this pattern for projects that rely on a large model to return structured objects instead of free-form prose.

## Core Layers

Recommended backend layout:

```text
project/
├─ config/
│  └─ settings.py
├─ schemas/
├─ prompts/
├─ services/
│  ├─ llm_client.py
│  └─ domain_service.py
├─ api/
└─ app.py
```

## Layer Responsibilities

### config/settings.py

Responsible for:

- loading `.env`
- reading provider-neutral LLM variables
- applying provider-specific fallback variables
- exposing database and storage config

### schemas/

Responsible for:

- Pydantic input/output contracts
- structured-output schemas returned by the model
- response contracts used by the API layer

### prompts/

Responsible for:

- prompt construction only
- explicit task boundaries
- explicit output constraints
- no provider logic

### services/llm_client.py

Responsible for:

- hiding provider differences
- exposing a stable `invoke_structured` interface
- keeping structured output logic out of business services

### services/domain_service.py

Responsible for:

- business workflow
- calling storage, llm, and persistence layers
- mapping model output into business state

### api/

Responsible for:

- receiving params
- calling services
- returning response models
- avoiding business logic accumulation

## Reuse Rule

Reuse infrastructure patterns first:

- settings loading
- provider config resolution
- structured output client abstraction
- schema-first prompt design

Do not force reuse of:

- business entities
- domain prompts
- business validation rules

## Preferred Build Order

1. Write or confirm a spec
2. Create settings
3. Create schemas
4. Create llm client abstraction
5. Create prompts
6. Create business services
7. Create API routes
8. Add tests last
