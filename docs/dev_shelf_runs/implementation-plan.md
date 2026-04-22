# 书架推进计划：dev_shelf_runs

## 1. 目标

- 为 `dev-shelf` 建立一套统一的 `runs/<run_id>/` 目录规范。
- 让新项目启动、状态写回、事件记录和执行包生成都落到一致路径。
- 以脚本、schema、文档三层同步收口为完成标准。

## 2. 前置条件

- 需求草稿和需求确认清单已经形成。
- 当前任务已经确认为 `feature`。
- 本轮先围绕目录规范、状态记录和路径约定推进，不扩展到完整编排引擎。

## 3. 分阶段计划

### 阶段 A：规范收口

- 明确 `runs/<run_id>/` 的目录结构、命名规则和最小必备文件。
- 明确 `docs/<project_slug>/` 与 `runs/<run_id>/` 的职责边界。
- 明确 artifact 是“保存真实产物”还是“记录真实产物路径”的约定。

### 阶段 B：契约对齐

- 补齐或修订 `schemas/` 中与 run 目录规范直接相关的说明。
- 校验 `run-state`、`state-event`、`project-intake` 和 manifests 是否表达了这套目录约定。
- 明确哪些字段必须是绝对路径，哪些可以是相对路径。

### 阶段 C：脚本落地

- 调整 `dev_shelf_start_project.py`、`dev_shelf_runner.py`、`dev_shelf_state_updater.py` 等脚本，让它们稳定写入约定位置。
- 明确 packet、event、artifact 的编号和命名策略。
- 确保初始化、状态推进和 packet 输出不会互相打架。

### 阶段 D：验证与收尾

- 用一个真实 run 验证目录结构和状态迁移。
- 检查文档、脚本输出和 run state 记录是否一致。
- 补充 README 或中文说明，避免后续新增脚本绕开约定。

## 4. 每阶段产物

### 阶段 A

- `spec.md`
- `reuse-decision.md`

验证：能明确回答 run 目录下该有什么、为什么要有、与项目文档目录如何分工。

### 阶段 B

- 更新后的 schema 说明或 manifest 定义

验证：关键对象和阶段流转能落到现有 schema 契约中。

### 阶段 C

- 更新后的脚本
- 一个可复现的 run 目录样例

验证：执行脚本后，目录、状态文件、event 和 packet 都能按约定生成。

### 阶段 D

- `execution-todo.md`
- 验证结论

验证：按待办执行时，不需要再重新解释 run 目录规范。

## 5. 风险点

- 如果 artifact 本体和 artifact 路径记录的边界不清，脚本会持续出现“双写”或“找不到来源”的问题。
- 如果 event/packet 编号规则不统一，后续审计和回放会不稳定。
- 如果 `run-state.json` 的路径约定摇摆，后续 runner 和 state updater 会越来越难兼容。

## 6. 执行顺序结论

1. 先出 spec，把目录规范、边界和命名规则定清。
2. 再做复用判断，明确哪些现有脚本模式可以直接沿用。
3. 在 spec 和复用边界明确后，再拆执行待办。
4. 最后按待办修改脚本和文档，并用真实 run 验证。
