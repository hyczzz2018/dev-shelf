# 复用判断：dev-shelf workspace contract 最小改造

## 1. 当前需求简述

本次要为 `dev-shelf` 增加最小 workspace contract。

它和历史 dev-shelf 结构最像的点是：

- 都围绕 `project-intake`、`run-state`、`state-event`、manifest、execution packet 这套文件型流程内核推进。
- 都依赖 `human_gates` 做硬门禁。
- 都通过 Python 脚本读写 JSON 状态、写入事件、生成下一轮 packet。
- 都要求兼容已有 run 和示例文件。

本次不是新建 LLM 应用，也不是引入 Agent Gateway 实现；它是在现有 dev-shelf 流程内核中补齐 workspace 这一类核心运行事实。

## 2. 可直接复用的部分

- `project_context` / `requires_existing_project_analysis`
  - 继续作为判断新项目、已有项目和是否需要旧项目分析的基础。

- `human_gates`
  - 可直接复用为 workspace confirmation gate 的承载结构。
  - 建议新增 `workspace_approval` gate，而不是另造一套确认机制。

- artifact 门禁模式
  - `existing_project_analysis`、`spec`、`reuse_decision`、`execution_todo` 的门禁链路继续保留。
  - workspace gate 是新增前置门禁，不替代 artifact gate。

- state event / state updater 写回模式
  - 继续通过 event 更新 run-state。
  - 不让 Gateway、agent 或脚本调用方直接手改 run-state。

- router 阻断模式
  - 可复用 `manifest_confirmation_block()` 和 `stage_confirmation_blocks()` 的思路。
  - 新增 workspace 阻断时，应返回明确 reason，而不是静默 no_route。

- execution packet 结构
  - 可直接复用当前 packet 的 `inputs`、`outputs_to_produce`、`human_gate`、`execution_instructions`。
  - 新增 `workspace` 上下文即可给 Gateway / pi agent 稳定输入。

- run 文件组织
  - 继续复用 `runs/<run_id>/run-state.json`、`events/`、`packets/`、`artifacts/`。
  - workspace 作为 run-state 当前事实，不需要新目录。

- 展示映射
  - 继续复用 `schemas/display-labels.zh.json`，新增 workspace 相关中文 label。

## 3. 只能参考思路的部分

- `unresolved_items`
  - 可以参考它的阻断表达方式，但不建议只用 unresolved item 表达 workspace 权限。
  - workspace 是核心运行事实，应该进入 `workspace` 字段，并由 router 程序化判断。

- `confirmed_items`
  - 可以记录“workspace 已人工确认”这类事实。
  - 但它不应作为唯一可信状态；可信状态应在 `workspace.confirmation_status`。

- `artifact_requires_confirmation()`
  - 可参考自动生成 artifact gate 的逻辑。
  - workspace 不是 artifact，不应硬塞进 artifact 列表。

- `structured-llm-app` skill
  - 只参考其中“只复用基础设施，不硬套业务结构”的原则。
  - 本次不复用 LLM client、prompt、settings 等 LLM 应用代码模式。

- 历史 run 兼容策略
  - 可以参考现有 schema 未把 artifact_id 限死的做法。
  - 但 workspace 字段涉及权限，缺省不能当作已确认。

## 4. 明确不能复用的部分

- 不能把 `dev_shelf_start_project.py --root` 复用为业务 workspace root。
  - `--root` 当前表示 dev-shelf 数据根。
  - workspace root 必须是 `workspace.root_path`。

- 不能把需求确认清单通过复用为 workspace 已确认。
  - 需求确认只说明“做什么”确认。
  - workspace 确认说明“在哪里读写、允许读写什么”确认。

- 不能把 workspace confirmed 复用为 execution_todo confirmed。
  - workspace confirmed 只允许进入真实项目相关分析或准备。
  - 项目代码写入仍必须等 `execution_todo` approved / done。

- 不能只靠自然语言约束写权限。
  - `allowed_read_paths` 和 `allowed_write_paths` 必须是结构化字段。

- 不能用字符串前缀判断路径是否在 allowed paths 内。
  - 必须先规范化路径，再做路径包含判断。

- 不能让 AI actor 直接确认 workspace。
  - workspace 确认必须来自 human 或受信任 system。

- 不能把历史 run 缺省 workspace 当成 confirmed。
  - 缺省 workspace 必须按 unconfirmed 处理，尤其不能允许真实项目读写。

## 5. 复用理由

- `human_gates` 已经是 dev-shelf 的统一人工确认机制，复用它能保持 UI、runner、wait/resume 和事件流的一致性。
- `state-event -> state_updater -> run-state` 是当前唯一可信写回链路，workspace 涉及权限边界，更应该沿用这条链路。
- `router` 已经负责判断下一步能不能走，workspace 未确认时的阻断应放在 router 层，而不是散落在 prompt 中。
- `execution packet` 已经是后续 agent 的任务说明书，Gateway / pi agent 需要的 cwd 和 allowed paths 应出现在 packet 中。
- `run-state` 是当前事实索引，workspace 正是当前 run 的事实，应保存在 run-state，而不是只保存在文档 artifact。

## 6. 本次项目的调整点

- 新增 `workspace` 为独立运行事实。
- 新增 workspace schema 定义，并在 intake 和 run-state 中复用。
- 新增 workspace 状态事件，或至少新增受控的 workspace 写回路径。
- 新增 workspace confirmation gate。
- 新增 workspace 未确认时的 router 阻断。
- 新增 execution packet 中的 workspace 上下文。
- 新增路径规范化和 allowed paths 判断 helper。
- 新增 validate_run 的 workspace 自洽检查。
- 新增测试覆盖：
  - 新项目 workspace。
  - 已有项目 workspace。
  - workspace 缺省兼容。
  - workspace 未确认阻断 existing_project_analysis。
  - execution_todo 未确认阻断项目代码写入。

## 7. 最终结论

适合按 dev-shelf 现有流程内核扩展。

具体判断：

- 直接复用现有 schema / event / gate / router / packet 架构。
- 不重建流程引擎。
- 不引入 Gateway 或沙箱实现。
- workspace 作为新的核心运行事实接入现有门禁链路。
- 真实项目代码写入必须同时满足 workspace confirmed、路径在 `allowed_write_paths` 内、`execution_todo` 已人工确认。
