# 现有项目分析：dev-shelf workspace contract 最小改造

## 1. 改造目标

- 这次想改什么：为 `dev-shelf` 增加最小 workspace contract，让 project-intake 和 run-state 能结构化记录项目路径、允许读写范围和代码写入门禁。
- 为什么要改：当前 run 只记录任务类型、项目上下文、产物和人工门禁，没有稳定记录真实工作目录。后续 Agent Gateway / pi agent 需要直接使用 `workspace.project_path` 作为 cwd，并用 `allowed_write_paths` 做权限约束。
- 成功结果：新项目和已有项目改造都能在 intake 和 run-state 中明确 workspace；workspace 未确认时不能进入真实项目读写阶段；`execution_todo` 未确认前不能修改项目代码。

## 2. 当前项目路径

- 项目根目录：`/home/hyc/projects/dev-shelf`
- 当前分支：`main`
- 当前版本：`c0da9cb`
- 当前工作区状态：本轮新增了 `docs/dev_shelf_workspace_contract/` 和 `runs/run_dev-shelf_workspace_contract_20260422034927/`，它们是本次 dev-shelf 流程产物，不是实现代码。
- 本分析确认前不改动 `schemas/`、`scripts/`、`tests/` 或其他项目代码。

## 3. 相关入口文件

- `schemas/project-intake.schema.json`
  - 定义启动 run 的 intake contract。
  - 当前 required 字段包括 `schema_version`、`project_name`、`project_slug`、`request_summary`、`requirement_draft`。
  - 当前没有 `workspace` 字段，且 `additionalProperties: false`，正式 schema 校验下不能接收新增 workspace 字段。

- `schemas/run-state.schema.json`
  - 定义 run-state contract。
  - 当前 required 字段包括 `run_id`、`task_type`、`current_stage`、`status`、`artifacts`、`human_gates`、`history` 等。
  - 当前没有 `workspace` 字段，且 `additionalProperties: false`。

- `schemas/state-event.schema.json`
  - 定义事件写回 contract。
  - 当前事件类型包括 artifact、gate、stage、rollback、task type。
  - 当前没有 workspace 专用事件，也没有允许携带 workspace payload 的字段。

- `scripts/dev_shelf_start_project.py`
  - 从 intake 创建 `docs/<project_slug>/requirement-draft.md`、`runs/<run_id>/run-state.json` 和首个 packet。
  - 当前 `require_intake_fields()` 只校验基础字段。
  - 当前 `build_init_args()` 不传递 workspace。
  - `--root` 参数现在表示 dev-shelf 自身工作根目录，不等同于被改造项目的 workspace root。

- `scripts/dev_shelf_init_run.py`
  - 构造初始 run-state。
  - 当前 `build_run_state()` 不接受 workspace。
  - 当前只根据 `project_context` 和 `requires_existing_project_analysis` 判断是否需要现有项目分析。

- `scripts/dev_shelf_router.py`
  - 根据 run-state 和 manifest 判断下一步。
  - 当前已有强门禁：`existing_project_analysis` 未确认不能生成 spec，spec 未确认不能进入 reuse，reuse 未确认不能拆 todo，`execution_todo` 未确认不能进入 execution。
  - 当前没有 workspace confirmed / unconfirmed 的阻断逻辑，也不区分“读取真实项目”和“修改项目代码”。

- `scripts/dev_shelf_state_updater.py`
  - 把 state event 写回 run-state。
  - 当前会根据 artifact draft/in_review 自动同步 artifact 对应人工 gate。
  - 当前没有 workspace upsert、workspace confirmation gate 或 workspace 状态写回逻辑。

- `scripts/dev_shelf_manifest_executor.py`
  - 生成 execution packet。
  - 当前 packet 会提示 `execution_todo` 未确认前不能改代码，但不包含 workspace cwd、allowed read/write paths。

- `scripts/dev_shelf_validate_run.py`
  - 校验 run 目录和 run-state 自洽。
  - 当前不会校验 workspace 是否存在、路径是否合理、allowed paths 是否包含 project path 或是否越界。

- `schemas/manifests/*.json`
  - 定义每个流程单元的触发条件、输入、输出和人工门禁。
  - 当前 `template.existing-project-analysis` 只要求需求确认清单 approved 和 `requires_existing_project_analysis = true`，不要求 workspace confirmed。

- `schemas/examples/*.json`、`docs/*`、`runs/*`
  - 保存示例 intake、示例 run-state、历史 run 和文档产物。
  - 本次 schema 变化需要考虑旧样例和历史 run 的兼容性。

## 4. 相关模块

- Intake 解析模块：
  - `dev_shelf_start_project.require_intake_fields()`
  - `dev_shelf_start_project.start_project()`
  - `dev_shelf_start_project.render_requirement_draft()`

- Run-state 初始化模块：
  - `dev_shelf_init_run.build_run_state()`
  - `dev_shelf_init_run.resolve_project_context()`
  - `dev_shelf_init_run.default_selected_units()`

- 路由和门禁模块：
  - `dev_shelf_router.route_run_state()`
  - `dev_shelf_router.pending_human_gates()`
  - `dev_shelf_router.manifest_confirmation_block()`
  - `dev_shelf_router.stage_confirmation_blocks()`

- 状态写回模块：
  - `dev_shelf_state_updater.apply_event()`
  - `dev_shelf_state_updater.update_gate_status()`
  - `dev_shelf_state_updater.update_artifact_status()`

- 执行包模块：
  - `dev_shelf_runner.build_cycle_result()`
  - `dev_shelf_manifest_executor.build_packet()`
  - `dev_shelf_manifest_executor.build_manifest_packet()`

- 文件和校验模块：
  - `dev_shelf_run_files.py`
  - `dev_shelf_validate_run.py`

- 测试入口：
  - 当前主要测试是 `tests/test_wait_for_confirmation.py`。
  - 目前没有 project-intake / run-state workspace contract 的测试。

## 5. 当前行为摘要

### 5.1 新任务启动

1. agent 写入 intake JSON。
2. `dev_shelf_start_project.py` 读取 intake。
3. 脚本创建 docs 目录、需求草稿、run-state 和首个 packet。
4. 初始 run-state 记录项目名、任务类型、项目上下文、requires_existing_project_analysis、artifacts、human_gates 等。

当前缺口：

- intake 不能表达 `workspace`。
- run-state 不能保存 `workspace`。
- `--root` 是 dev-shelf 流程根，不是业务项目 root。
- 新项目要在哪个目录创建没有结构化字段。
- 已有项目路径只能写在自然语言约束或文档里。

### 5.2 现有项目改造

1. intake 把 `project_context` 设为 `existing_project`。
2. 启动逻辑自动把 `requires_existing_project_analysis` 设为 true。
3. 需求确认后 router 会选择 `template.existing-project-analysis`。
4. `existing_project_analysis` 人工确认前，router 会阻止 spec。

当前缺口：

- router 只知道“需要现有项目分析”，不知道“项目路径是否已确认”。
- `existing_project_analysis` 可能在没有结构化 workspace 的情况下读取真实项目。
- 允许读路径和允许写路径没有机器可读位置。

### 5.3 人工门禁

当前强门禁集中在 artifact 上：

- `existing_project_analysis` 未确认，不允许生成 spec。
- `spec` 未确认，不允许生成复用判断。
- `reuse_decision` 未确认，不允许拆执行待办。
- `execution_todo` 未确认，不允许进入 execution。

当前缺口：

- 没有 workspace confirmation gate。
- 没有“workspace 未确认时阻止真实项目读取”的门禁。
- `execution_todo` 的写入门禁没有和 `allowed_write_paths` 形成结构化关系。

### 5.4 Gateway / pi agent 衔接

现有 Agent Gateway 调研文档已经把 dev-shelf 定位为流程核心，Gateway 是执行适配层，不应重做状态机。

当前缺口：

- 最新 execution packet 没有稳定携带 cwd。
- run-state 没有 `workspace.project_path` 可供 Gateway 直接读取。
- run-state 没有 `allowed_write_paths` 可供 Gateway 约束工具调用。

## 6. 必须保持不变的行为

- 旧的 project-intake 和 run-state 样例应尽量继续可用；如果缺省 workspace，应有明确兼容策略。
- `project_context = existing_project` 仍应自动触发 `requires_existing_project_analysis = true`。
- 现有 artifact 人工门禁不能弱化。
- `execution_todo` 未确认前不允许进入 execution 的规则必须保留。
- `dev_shelf_start_project.py --root` 继续表示 dev-shelf 仓库根目录，不能被误改成业务 workspace root。
- 文档类 artifact 仍默认保存在 `docs/<project_slug>/`。
- run 目录结构 `runs/<run_id>/{run-state.json,packets,events,artifacts}` 不能被破坏。
- 事件写回仍应通过 state event / state updater，不应让 Gateway 或 agent 直接改 run-state。

## 7. 可能受影响范围

- Schema：
  - `schemas/project-intake.schema.json`
  - `schemas/run-state.schema.json`
  - `schemas/state-event.schema.json`
  - `schemas/display-labels.zh.json`

- 启动和状态：
  - `scripts/dev_shelf_start_project.py`
  - `scripts/dev_shelf_init_run.py`
  - `scripts/dev_shelf_state_updater.py`

- 路由和执行包：
  - `scripts/dev_shelf_router.py`
  - `scripts/dev_shelf_manifest_executor.py`
  - `scripts/dev_shelf_runner.py`

- 校验和说明：
  - `scripts/dev_shelf_validate_run.py`
  - `scripts/dev_shelf_explain_state.py`
  - `scripts/README-zh.md`
  - `schemas/README-zh.md`
  - `docs/human-confirmation-gates-zh.md`

- 示例和测试：
  - `schemas/examples/project-intake.json`
  - `schemas/examples/existing-project-intake.json`
  - `schemas/examples/standard-run-state.json`
  - `tests/`

## 8. 可复用代码或结构

- 可复用 `project_context` / `requires_existing_project_analysis` 作为判断新项目和已有项目的基础。
- 可复用 `human_gates` 表达 workspace confirmation gate。
- 可复用 `confirmed_items` 记录 workspace 已人工确认这一事实。
- 可复用 `unresolved_items` 阻止进入特定 stage，但它目前不够表达“读真实项目”这类跨 manifest 阻断。
- 可复用 `stage_confirmation_blocks()` 增加 stage 层级阻断。
- 可复用 `manifest_confirmation_block()` 增加 manifest 层级阻断，例如阻止 `template.existing-project-analysis` 在 workspace 未确认时运行。
- 可复用 `pending_human_gates()` 生成待确认 gate 展示。
- 可复用 execution packet 的 inputs/outputs 结构，把 workspace 作为运行上下文暴露给 Gateway / agent。
- 可沿用 `dev_shelf_run_files.py` 的 run 内事件和 packet 编号机制。

## 9. 不建议改动的部分

- 不建议把 workspace root 和 `dev_shelf_start_project.py --root` 混用。`--root` 是 dev-shelf 数据根；workspace root 是目标项目工作目录。
- 不建议为了 workspace contract 引入数据库或后台服务。
- 不建议在本轮把所有历史 run 强制迁移为新格式；应允许缺省 workspace 的旧 run 继续可读。
- 不建议把路径权限完全交给模型或自然语言说明。
- 不建议只在文档层写“不要改代码”，而不在 router / execution packet / Gateway contract 中表达。
- 不建议绕过现有 artifact 门禁，把 workspace 确认当成 execution_todo 的替代品。

## 10. 风险点

- Schema 兼容风险：`project-intake` 和 `run-state` 都是 `additionalProperties: false`，新增字段必须同步更新 schema、样例和校验逻辑。
- 字段命名风险：如果同时出现 `existing_project_path` 和 `project_path`，Gateway 可能不知道哪个是 cwd。需要明确 `workspace.project_path` 是统一 cwd 字段。
- 路径安全风险：仅做字符串前缀判断可能被相对路径、`..`、符号链接或大小写差异绕过。spec 阶段需要明确路径规范化策略。
- 门禁语义风险：workspace confirmed 只表示“项目路径和允许范围确认”，不表示可以写代码；代码写入仍必须等 `execution_todo` 确认。
- 阶段边界风险：`existing_project_analysis` 是 artifact，不是 stage id。workspace gate 如果只按 stage 判断，可能漏掉 manifest 级读取行为。
- 执行包风险：如果 packet 不携带 workspace，Gateway / pi agent 可能只能从自然语言里猜 cwd。
- 测试不足风险：当前测试主要覆盖人工确认等待和继续，没有覆盖 workspace 结构、router 阻断和路径约束。

## 11. 待确认问题

- workspace 是否采用 run-state 顶层字段：建议采用顶层 `workspace`，便于 Gateway 直接读取。
- `workspace.project_path` 是否作为所有上下文下统一 cwd：建议是。
- 已有项目是否还保留 `workspace.existing_project_path`：建议可以保留作为输入来源字段，但 Gateway 使用 `workspace.project_path`。
- 新项目的 `project_path` 是否必须在 `root_path` 下：建议必须，除非后续明确允许外部路径。
- `allow_create_project_dir` 是否必须显式为 true：建议必须显式 true 才能创建。
- `allowed_read_paths` 默认值：建议默认包含 `project_path`，但仍要在 workspace 确认中展示。
- `allowed_write_paths` 默认值：建议不要在需求确认阶段自动扩大；可以最小默认 `[]` 或在 workspace 确认时显式给出，execution_todo 阶段可进一步收窄。
- workspace 确认是否独立 gate：建议独立，以免需求确认通过被误解为路径和权限也已确认。
- 流程产物写入是否受 `allowed_write_paths` 限制：建议区分。`docs/` 和 `runs/` 属于 dev-shelf 流程数据写入；真实项目代码写入才受 workspace contract 约束。
- 是否需要新增 state event 类型：待 spec 决定。可以用 `gate_status_changed` 加 `confirmed_items` 起步，也可以新增 `workspace_status_changed` 让状态更清晰。

## 12. 是否允许进入 spec

可以进入 spec，但必须先人工确认本现有项目分析。

理由：

- 本次改造的关键入口文件已经定位。
- 当前行为和主要缺口已经明确。
- 必须保持不变的门禁和 run 文件结构已经列出。
- 风险点主要集中在 schema 兼容、路径规范化、router 阻断和 Gateway contract，适合在 spec 阶段定稿。

进入 spec 时必须继续遵守：

- `existing_project_analysis` 未人工确认前，不允许写 spec。
- `spec` 未人工确认前，不允许生成复用判断或执行待办。
- `execution_todo` 未人工确认前，不允许修改 `/home/hyc/projects/dev-shelf` 项目代码。
