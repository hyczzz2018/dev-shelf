# Spec：dev_shelf_runs

## 1. 项目目标

- 为 `dev-shelf` 的每次任务运行建立统一的 `runs/<run_id>/` 目录规范。
- 面向 `dev-shelf` 维护者和 coding agent，让一次任务的状态、事件、执行包和运行期产物都能被稳定定位。
- 用户最终得到的结果是：任意一次 run 都有一致结构，可追踪、可恢复、可审计。

## 2. 任务范围

### 本期要做什么

- 定义 `runs/<run_id>/` 下的标准子目录和关键文件。
- 统一 `run-state.json`、`events/`、`packets/`、`artifacts/` 的职责。
- 统一 event 和 packet 的命名、编号和落盘方式。
- 定义项目级文档目录与运行级目录的边界。
- 让初始化脚本、runner 和状态更新脚本遵守同一规范。

### 本期明确不做什么

- 不做数据库持久化或外部任务编排器接入。
- 不做 UI 面板、检索后台或跨 run 汇总页。
- 不做长期归档、压缩、清理策略。

## 3. 技术形态

- 前端：无。
- 后端：仓库内 Python 脚本作为本地运行时。
- 存储：文件系统。
- LLM 集成方式：无，本需求不涉及模型调用。
- 文件处理方式：所有运行态对象由脚本按约定目录落盘；文档类 artifact 仍可保存在 `docs/<project_slug>/`，并在 `run-state.json` 中记录其路径。

## 4. 业务边界

### 4.1 模型负责什么

- 不涉及模型判断。

### 4.2 模型不负责什么

- 目录结构创建
- 文件命名与编号
- artifact 路径记录
- 状态推进
- 事件写回
- 规则校验

这些都必须由程序规则保证。

## 5. 页面或流程形态

### 运行流程

1. 用户或 agent 提供项目 intake。
2. `dev_shelf_start_project.py` 创建 `docs/<project_slug>/` 下的需求文档，并初始化 `runs/<run_id>/`。
3. 脚本在 run 目录下写入 `run-state.json`、`packets/`、`events/`、`artifacts/`。
4. 后续每次状态推进都通过 state event 写回 `run-state.json`，并生成新的 packet。
5. 需要查看当前状态时，以 `run-state.json` 为索引，以 `events/` 和 `packets/` 为过程记录，以 artifact path 为结果定位依据。

### 目录形态

```text
runs/
  <run_id>/
    run-state.json
    README.md
    events/
      0001-*.json
      0002-*.json
    packets/
      0001-execution-packet.json
      0001-execution-packet.md
      0002-execution-packet.json
      0002-execution-packet.md
    artifacts/
      .gitkeep or generated runtime artifacts
```

## 6. 数据结构

### 6.1 Run

- `run_id`: 唯一运行标识，格式 `run_<project_slug>_<utc_timestamp>`
- `project_name`: 用户可读项目名
- `task_type`
- `task_type_status`
- `current_stage`
- `status`

是否持久化：是，存于 `run-state.json`

### 6.2 Artifact Record

- `artifact_id`
- `title`
- `status`
- `path`
- `produced_by`
- `updated_at`

是否持久化：是，存于 `run-state.json`

命名约束：

- `artifact_id` 使用小写字母、数字、点、下划线、短横线
- `path` 记录产物真实位置

### 6.3 Event

- `event_id`
- `event_type`
- `actor`
- `at`
- 事件类型对应的业务字段

是否持久化：是，按单文件保存到 `events/`

命名约束：

- 文件名采用四位递增编号加语义后缀，例如 `0003-spec-draft.json`
- 文件内容必须符合 `state-event.schema.json`

### 6.4 Execution Packet

- `decision_type`
- `ready`
- `current_stage`
- `run_status`
- `target`
- `execution_instructions`

是否持久化：是，保存到 `packets/`

命名约束：

- 每轮 packet 使用同一编号输出 `.json` 和 `.md`
- 编号按 run 内生成顺序递增

### 6.5 Artifact 文件归属

- 文档类 artifact 默认保存在 `docs/<project_slug>/`
- 运行期附属产物、临时生成文件或需要与单次 run 强绑定的文件保存在 `runs/<run_id>/artifacts/`
- `run-state.json` 必须记录 artifact 的真实路径，而不是假定固定位置

## 7. API 设计

本期不涉及 HTTP API。

本期对外暴露的是脚本入口和文件约定：

- `python3 scripts/dev_shelf_start_project.py`
- `python3 scripts/dev_shelf_runner.py`
- `python3 scripts/dev_shelf_state_updater.py`
- `python3 scripts/dev_shelf_manifest_executor.py`

## 8. 校验规则

### 程序侧基础校验

- `run_id` 必须以 `run_` 开头。
- `project_slug` 必须符合 schema 中的命名规则。
- `events/` 和 `packets/` 下的编号必须递增且不冲突。
- 写入 packet 时，`.json` 和 `.md` 必须使用同一编号。
- `run-state.json` 中的 artifact path 必须与真实文件位置一致。
- 当 artifact 文件位于 `docs/` 下时，不得在 `runs/<run_id>/artifacts/` 下再无意义复制一份。
- 当 human gate 处于 `pending` 时，router 必须返回 `wait_for_human`。

### 模型侧语义判断

- 不涉及。

## 9. 模型输出结构

- 不涉及。

## 10. Prompt 约束

- 不涉及。

## 11. 服务层设计

### `dev_shelf_start_project.py`

- 创建项目初始文档
- 初始化 run 目录
- 生成首个 `run-state.json`
- 生成首个 execution packet

### `dev_shelf_state_updater.py`

- 读取结构化 event
- 更新 run state
- 维护 artifact、gate、history 等字段

### `dev_shelf_runner.py`

- 应用一组 event
- 调用 router
- 生成新的 execution packet
- 可选地写回 state 和 packet

### `dev_shelf_router.py`

- 依据当前 run state、artifact 状态和 human gate 状态决定下一步

## 12. 项目结构

```text
docs/
  <project_slug>/
    requirement-draft.md
    requirement-confirmation.md
    implementation-plan.md
    spec.md
    reuse-decision.md
    execution-todo.md

runs/
  <run_id>/
    run-state.json
    README.md
    events/
    packets/
    artifacts/
```

## 13. 开发顺序

1. 先明确 run 目录规范和 artifact 归属规则。
2. 再检查 schema 和 manifest 是否能表达这些规则。
3. 然后修改初始化、状态更新和 runner 输出逻辑。
4. 最后用真实 run 验证目录结构、事件写回和 packet 生成。

## 14. 风险与待确认项

- 当前假设文档类 artifact 继续保存在 `docs/`，run 目录负责记录路径和保存运行期文件；如果后续决定所有 artifact 必须收口到 `runs/`，脚本和说明都要调整。
- 当前假设 packet 和 event 使用独立的编号序列；如果后续要求统一流水号，需要再改命名策略。
- 当前没有定义 `artifacts/` 下必须保存哪些文件；如果后续要承载更多运行时输出，需要补更细粒度规范。

## 15. Review 阶段完成规则

- `review` 阶段以 `runs/<run_id>/artifacts/validate-run-report.md` 作为 `execution` 阶段结果输入。
- 当前 run 必须能通过 `scripts/dev_shelf_validate_run.py` 校验，且校验结果为 `passed`，`error_count` 和 `warning_count` 均为 `0`。
- `run-state.json` 中必须存在 `review_report` artifact，状态为 `done` 或 `approved`，且 `path` 指向真实存在的 `validate-run-report.md`。
- `events/` 下事件编号必须连续，且进入 `review` 阶段的 `stage_entered` event 必须已经落盘。
- `human_gates` 中不得存在 `pending` gate；如果存在，run `status` 必须为 `awaiting_human`，且 `review` 不得直接通过。
- `unresolved_items` 中不得存在会阻塞当前 `review` 阶段的事项。
- 只有以上规则全部满足，当前 run 才允许从 `review` 进入 `completed`；否则应停留在 `review`，或按问题性质回到 `execution` 修正。
