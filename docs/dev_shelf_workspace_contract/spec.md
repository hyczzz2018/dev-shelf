# Spec：dev-shelf workspace contract 最小改造

## 1. 项目目标

本轮改造解决的问题是：`dev-shelf` 当前没有一个机器可读的 workspace contract。run 能记录任务类型、阶段、artifact 和人工门禁，但不能稳定回答“本次任务应该在哪个项目目录执行、允许读哪里、允许写哪里、workspace 是否已经人工确认”。

面向用户：

- `dev-shelf` 维护者。
- 使用 `dev-shelf` 启动新项目或改造已有项目的开发者。
- 后续调用 `dev-shelf` 的 Agent Gateway / pi agent。

目标结果：

- `project-intake` 能表达 workspace。
- `run-state` 能记录 workspace。
- 新项目能明确 `root_path`、`project_path` 和是否允许创建项目目录。
- 已有项目能明确 existing project path，并统一映射为 `workspace.project_path`。
- run-state 能记录 `allowed_read_paths` 和 `allowed_write_paths`。
- workspace 未确认时，不允许进入会读写真实项目的阶段或 manifest。
- `execution_todo` 未人工确认前，即使 workspace 已确认，也不允许修改项目代码。
- Agent Gateway / pi agent 可以直接使用 `workspace.project_path` 作为 cwd，并用 `allowed_write_paths` 做写入权限约束。

## 2. 任务范围

### 2.1 本期要做什么

- 扩展 `schemas/project-intake.schema.json`，增加可选 `workspace` 对象。
- 扩展 `schemas/run-state.schema.json`，增加可选 `workspace` 对象。
- 扩展 `schemas/state-event.schema.json`，增加 workspace 状态事件。
- 修改 `dev_shelf_start_project.py`，把 intake 中的 workspace 传入初始 run-state。
- 修改 `dev_shelf_init_run.py`，支持构造带 workspace 的 run-state。
- 修改 `dev_shelf_state_updater.py`，支持写回 workspace 状态和确认结果。
- 修改 `dev_shelf_router.py`，增加 workspace 未确认时的阻断逻辑。
- 修改 `dev_shelf_manifest_executor.py`，让 execution packet 暴露 workspace 上下文。
- 修改 `dev_shelf_validate_run.py`，增加 workspace 基础校验。
- 更新 examples、README 和展示 label。
- 增加 focused tests 覆盖 workspace contract、router 阻断、execution_todo 写入门禁组合。

### 2.2 本期明确不做什么

- 不实现 Agent Gateway。
- 不实现 pi agent。
- 不做操作系统级沙箱。
- 不做 UI 管理页面。
- 不引入数据库。
- 不迁移历史 run 文件。
- 不支持复杂多 workspace / monorepo 策略。
- 不让模型决定路径权限。
- 不在 spec 确认前生成 reuse_decision 或 execution_todo。
- 不在 execution_todo 确认前修改项目代码。

## 3. 技术形态

### 3.1 前端

本期不做前端页面。

如后续工作台展示 workspace，应只读取 run-state 中的 `workspace` 和 `human_gates`，不要自行推断权限。

### 3.2 后端

当前项目没有常驻后端。本期改造对象是文件型流程内核：

- JSON schema。
- Python 脚本。
- run-state / event / execution packet 文件。
- 示例和测试。

### 3.3 存储

继续使用文件系统：

- intake 保存在 `docs/<project_slug>/intake.json` 或用户传入路径。
- run-state 保存在 `runs/<run_id>/run-state.json`。
- events 保存在 `runs/<run_id>/events/`。
- packets 保存在 `runs/<run_id>/packets/`。

workspace 不单独建库，直接持久化在 run-state 中。

### 3.4 LLM 集成方式

不涉及模型运行时集成。

AI 只能辅助整理 workspace 草案，不能自行确认 workspace，也不能自行扩大写权限。

### 3.5 文件处理方式

路径字段必须使用绝对路径。

程序侧在做权限判断前必须执行路径规范化：

- 展开 `~`。
- 解析相对路径为绝对路径。
- 解析 `..`。
- 尽量使用 `Path.resolve()` 得到真实路径。
- 对不存在的新项目 `project_path`，应先解析其父目录。

路径包含关系不能只做字符串前缀判断。

## 4. 业务边界

### 4.1 模型负责什么

模型可以：

- 根据用户输入整理 workspace 草案。
- 提醒缺少 `project_path`、`allowed_read_paths` 或 `allowed_write_paths`。
- 在需求、现有项目分析、spec 中列出权限风险。

### 4.2 模型不负责什么

以下内容必须由程序规则保证：

- workspace 是否存在。
- workspace 是否已确认。
- 当前 manifest 是否会读取真实项目。
- 当前阶段是否允许修改项目代码。
- `execution_todo` 是否已经人工确认。
- 写入路径是否落在 `allowed_write_paths` 内。
- 新项目目录是否允许创建。

## 5. 页面或流程形态

### 5.1 新项目流程

1. intake 记录 `workspace.kind = "new_project"`。
2. intake 记录 `root_path`、`project_path`、`allow_create_project_dir`。
3. start_project 把 workspace 写入 run-state，初始 `confirmation_status` 为 `unconfirmed`，除非 intake 显式带有人工确认来源。
4. router 检查 workspace 状态。
5. workspace 未确认时，不允许进入会创建、读取或写入真实项目目录的阶段。
6. workspace 确认后，后续 agent 可以使用 `workspace.project_path`。
7. 如果 `project_path` 不存在，只有 `allow_create_project_dir = true` 时，执行适配层才允许创建该目录。
8. `execution_todo` 未确认前，不允许修改项目代码。

### 5.2 已有项目改造流程

1. intake 记录 `workspace.kind = "existing_project"`。
2. intake 记录 `existing_project_path`，并映射到 `workspace.project_path`。
3. `allowed_read_paths` 默认可包含 `project_path`，但必须展示给人工确认。
4. `allowed_write_paths` 必须显式给出，允许为空。
5. workspace 未确认时，router 不允许进入 `template.existing-project-analysis`。
6. workspace 确认后，才允许读取 `allowed_read_paths` 产出现有项目分析。
7. `existing_project_analysis`、spec、reuse_decision、execution_todo 继续走现有人工门禁。
8. `execution_todo` 确认后，项目代码写入仍必须受 `allowed_write_paths` 约束。

### 5.3 流程产物写入和项目代码写入

两类写入必须区分：

- dev-shelf 流程产物写入：`docs/`、`runs/`、`packets/`、`events/`，属于流程数据写入。
- 真实项目代码写入：目标项目 workspace 内文件修改，必须受 workspace 和 execution_todo 双重门禁约束。

本期 workspace contract 管真实项目读写，不阻止 dev-shelf 自身记录流程产物。

## 6. 数据结构

### 6.1 workspace 对象

`project-intake` 和 `run-state` 共享同一组核心字段。run-state 可额外保存确认元数据。

```json
{
  "workspace": {
    "kind": "existing_project",
    "root_path": "/home/hyc/projects",
    "project_path": "/home/hyc/projects/dev-shelf",
    "existing_project_path": "/home/hyc/projects/dev-shelf",
    "allow_create_project_dir": false,
    "allowed_read_paths": [
      "/home/hyc/projects/dev-shelf"
    ],
    "allowed_write_paths": [],
    "confirmation_status": "unconfirmed",
    "confirmed_by": null,
    "confirmed_at": null,
    "note": "等待人工确认 workspace。"
  }
}
```

### 6.2 字段定义

- `workspace.kind`
  - 枚举：`new_project`、`existing_project`、`unknown`。
  - 默认从 `project_context` 推导。

- `workspace.root_path`
  - 新项目必填。
  - 已有项目可选，通常是 `project_path` 的父目录或组织级 workspace 根。

- `workspace.project_path`
  - 统一 cwd 字段。
  - Agent Gateway / pi agent 只读这个字段作为目标 cwd。

- `workspace.existing_project_path`
  - 仅用于已有项目输入来源记录。
  - 如果存在，必须等于规范化后的 `workspace.project_path`。

- `workspace.allow_create_project_dir`
  - boolean。
  - 新项目目录不存在时，必须为 true 才能创建。
  - 已有项目默认 false。

- `workspace.allowed_read_paths`
  - 绝对路径数组。
  - 读取真实项目文件时必须落在这些路径内。

- `workspace.allowed_write_paths`
  - 绝对路径数组。
  - 修改真实项目代码时必须落在这些路径内。
  - 允许为空，表示当前不允许写真实项目。

- `workspace.confirmation_status`
  - 枚举：`unconfirmed`、`confirmed`、`rejected`。
  - 缺省 workspace 或缺省状态按 `unconfirmed` 处理。

- `workspace.confirmed_by`
  - 枚举：`human`、`system`。
  - 本期不允许 AI 确认 workspace。

- `workspace.confirmed_at`
  - ISO-8601 时间。

- `workspace.note`
  - 人类可读说明。

### 6.3 兼容策略

- 旧 intake 可以不带 `workspace`。
- 旧 run-state 可以不带 `workspace`。
- 路由和 Gateway 读取缺省 workspace 时，必须按 `confirmation_status = "unconfirmed"` 处理。
- 缺省 workspace 不影响需求确认、spec 等纯流程文档阶段。
- 缺省 workspace 会阻止真实项目读取和真实项目写入。

### 6.4 human gate

workspace 使用独立 gate：

```json
{
  "gate_id": "workspace_approval",
  "label": "workspace 人工确认",
  "required_for_stage": "confirmed_requirement",
  "status": "pending",
  "owner": "developer",
  "decision_note": "workspace 未确认，不能读取或写入真实项目。"
}
```

如果 workspace 被拒绝：

- `workspace.confirmation_status = "rejected"`。
- run `status = "blocked"`。
- router 返回 blocked，要求回到 intake / requirement confirmation 补 workspace。

## 7. API 设计

本期没有 HTTP API。这里的 API 指 schema、event 和脚本参数。

### 7.1 project-intake schema

在 `schemas/project-intake.schema.json` 增加：

```json
{
  "workspace": {
    "$ref": "#/$defs/workspace"
  }
}
```

`workspace` 第一版为可选字段，避免破坏旧 intake。

### 7.2 run-state schema

在 `schemas/run-state.schema.json` 增加：

```json
{
  "workspace": {
    "$ref": "#/$defs/workspaceState"
  }
}
```

`workspace` 第一版为可选字段，避免破坏历史 run。

### 7.3 state-event schema

新增事件类型：

```json
{
  "event_type": "workspace_status_changed",
  "workspace_status": "confirmed",
  "workspace": {
    "kind": "existing_project",
    "project_path": "/home/hyc/projects/dev-shelf",
    "allowed_read_paths": ["/home/hyc/projects/dev-shelf"],
    "allowed_write_paths": []
  },
  "decision_note": "workspace 已人工确认。"
}
```

事件处理规则：

- `workspace_status = confirmed` 时，必须 `actor = human` 或 `actor = system`。
- `actor = ai` 不允许确认 workspace。
- 写回后同步 `workspace_approval` gate 状态。

### 7.4 emit_event CLI

`dev_shelf_emit_event.py` 增加子命令：

```bash
python3 scripts/dev_shelf_emit_event.py workspace \
  --run-state runs/<run_id>/run-state.json \
  --actor human \
  --workspace-status confirmed \
  --workspace-json /path/to/workspace.json \
  --apply \
  --pretty
```

### 7.5 start_project / init_run

`dev_shelf_start_project.py`：

- 读取 intake 中的 `workspace`。
- 规范化路径。
- 调用 init_run 时传递 workspace。
- 在 requirement draft 中展示 workspace 摘要和确认状态。

`dev_shelf_init_run.py`：

- 接收 workspace 参数。
- 写入 run-state。
- 如果 workspace 存在但未确认，创建 `workspace_approval` pending gate。

## 8. 校验规则

### 8.1 程序侧基础校验

- `workspace.kind` 必须是合法枚举。
- `workspace.project_path` 必须是绝对路径。
- 新项目必须有 `root_path` 和 `project_path`。
- 新项目 `project_path` 必须位于 `root_path` 下。
- 新项目 `project_path` 不存在时，必须 `allow_create_project_dir = true` 才允许创建。
- 已有项目必须有 `project_path` 或 `existing_project_path`。
- 已有项目 `project_path` 必须存在。
- `allowed_read_paths` 和 `allowed_write_paths` 必须是绝对路径数组。
- 所有 allowed paths 必须经过规范化。
- `allowed_write_paths` 必须是 `allowed_read_paths` 的子集，或者至少位于 `project_path` 下。
- workspace 缺失或未确认时，不允许真实项目读取或写入。
- `execution_todo` 未 approved / done 时，不允许真实项目写入。

### 8.2 模型侧语义判断

不使用模型做权限判断。

## 9. 模型输出结构

不涉及模型输出结构。

如果后续让模型辅助生成 workspace 草案，模型输出只能作为 draft，不能作为 confirmed workspace。

## 10. Prompt 约束

给 coding agent 的执行包和提示必须包含：

- 使用 `workspace.project_path` 作为 cwd。
- 只读取 `allowed_read_paths`。
- 只写入 `allowed_write_paths`。
- workspace 未确认时，不读取或写入真实项目。
- `execution_todo` 未确认时，不修改项目代码。
- dev-shelf 流程产物写入不等于真实项目代码写入。

禁止：

- 从自然语言推断额外可写路径。
- 把 requirement confirmation 当作 workspace confirmation。
- 把 workspace confirmation 当作 execution_todo confirmation。
- 在 packet 缺少 workspace 时自行选择 cwd。

## 11. 服务层设计

### 11.1 workspace helper

新增或内聚一组 workspace helper，建议放在 `scripts/dev_shelf_workspace.py`，避免路径判断散落在 router、init 和 updater 中。

核心方法：

```python
normalize_workspace(raw: dict[str, Any], project_context: str) -> dict[str, Any]
workspace_confirmation_status(state: dict[str, Any]) -> str
workspace_is_confirmed(state: dict[str, Any]) -> bool
workspace_required_for_manifest(manifest_id: str) -> bool
path_is_within_allowed_write(path: Path, workspace: dict[str, Any]) -> bool
path_is_within_allowed_read(path: Path, workspace: dict[str, Any]) -> bool
```

### 11.2 start project

职责：

- 从 intake 读取 workspace。
- 将 workspace 规范化。
- 生成需求草稿中的 workspace 摘要。
- 把 workspace 传入 run-state 初始化。

### 11.3 init run

职责：

- 写入 `workspace`。
- 在 workspace 未确认时写入 `workspace_approval` pending gate。
- 对旧输入保持兼容。

### 11.4 state updater

职责：

- 支持 `workspace_status_changed`。
- 更新 run-state.workspace。
- 同步 `workspace_approval` gate。
- 拒绝 AI actor 直接确认 workspace。

### 11.5 router

职责：

- 在 `template.existing-project-analysis` 前检查 workspace confirmed。
- 在进入 `execution` 前同时检查：
  - workspace confirmed。
  - `execution_todo` approved / done。
- 对缺省 workspace 按 unconfirmed 处理。
- 返回清晰 blocking reason。

### 11.6 manifest executor

职责：

- 在 execution packet 中加入 workspace 上下文。
- 如果 workspace 未确认，packet 不应指导 agent 读取真实项目。
- 对 Gateway / pi agent 暴露稳定字段：

```json
{
  "workspace": {
    "project_path": "/home/hyc/projects/dev-shelf",
    "allowed_read_paths": ["/home/hyc/projects/dev-shelf"],
    "allowed_write_paths": [],
    "confirmation_status": "confirmed"
  }
}
```

### 11.7 validate run

职责：

- 检查 workspace 字段类型和路径形态。
- 检查 workspace gate 与 confirmation_status 是否一致。
- 检查 awaiting_human 时是否存在 pending gate。
- 对历史 run 缺省 workspace 给 warning 或保持通过，具体按兼容策略决定。

## 12. 项目结构

本期预计涉及：

```text
schemas/
  project-intake.schema.json
  run-state.schema.json
  state-event.schema.json
  display-labels.zh.json
  examples/
    project-intake.json
    existing-project-intake.json
    standard-run-state.json

scripts/
  dev_shelf_workspace.py
  dev_shelf_start_project.py
  dev_shelf_init_run.py
  dev_shelf_state_updater.py
  dev_shelf_router.py
  dev_shelf_manifest_executor.py
  dev_shelf_validate_run.py
  dev_shelf_emit_event.py
  README-zh.md

tests/
  test_workspace_contract.py
  test_wait_for_confirmation.py

docs/
  human-confirmation-gates-zh.md
  dev_shelf_workspace_contract/
    requirement-draft.md
    requirement-confirmation.md
    existing-project-analysis.md
    spec.md
```

## 13. 开发顺序

1. 增加 workspace helper，先实现路径规范化和基础判断。
2. 扩展 schema 和 examples，确保旧样例仍有兼容路径。
3. 扩展 start_project / init_run，让 workspace 从 intake 进入 run-state。
4. 扩展 state-event / state_updater / emit_event，支持 workspace 确认事件。
5. 扩展 router，阻断 workspace 未确认时的真实项目读写阶段。
6. 扩展 manifest_executor，让 packet 带 workspace 上下文。
7. 扩展 validate_run，增加 workspace 自洽校验。
8. 补测试，覆盖新项目、已有项目、旧 run 兼容、router 阻断和 execution_todo 写入门禁。
9. 更新 README、schema 说明和人工门禁文档。

## 14. 风险与待确认项

- 是否接受新增 `workspace_status_changed` event 类型。
- `allowed_write_paths` 初始默认是否应为空，还是允许默认等于 `project_path`。本 spec 建议初始为空或显式给出。
- `allowed_write_paths` 是否必须是 `allowed_read_paths` 子集。建议是。
- 新项目目录创建前，Gateway 是否能先用 `root_path` 作为 cwd。需求目标要求后续使用 `workspace.project_path`，本 spec 建议由执行适配层先创建目录，再切到 `project_path`。
- 历史 run 缺省 workspace 时，validate_run 是 warning 还是完全忽略。建议 warning，但不阻塞历史 run 浏览。
- 本期脚本层只能阻断 dev-shelf 自身路由；真正工具级写入限制还需要后续 Gateway / pi agent 落地。
