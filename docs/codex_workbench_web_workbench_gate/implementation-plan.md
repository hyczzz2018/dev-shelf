# 书架推进计划：codex-workbench Web Workbench 第二阶段

## 1. 目标

本轮已经完成：

- `existing_project_analysis` 人工确认。
- `spec` 人工确认。
- 继续按 dev-shelf router 指向，产出本推进计划。

后续实现目标是把 codex-workbench 从只读 run 浏览器推进到可处理 dev-shelf 人工确认门禁的 Web Workbench。

完成标准：

- Web UI 能展示 pending human gate。
- 用户能在 UI 中批准或拒绝 artifact 确认门禁。
- 后端通过 dev-shelf event / state_updater 写回 run-state。
- 后端确认后重新 router，并刷新最新 execution packet。
- 不接数据库，不自动调用 AI，不替换原有 session / websocket 流程。

## 2. 前置条件

已确认：

- 项目上下文是 `existing_project`。
- `requires_existing_project_analysis = true`。
- `existing_project_analysis` 已 approved。
- `spec` 已 approved。
- task_type 已确认为 `feature`。

仍需后续确认：

- 复用判断是否认可。
- 执行待办是否认可。
- 进入代码实现前必须完成 execution_todo 人工确认。

## 3. 分阶段计划

### 阶段 A：复用判断

目标：

- 判断现有 dev-shelf 只读服务、schema、API、静态 UI 哪些可以直接复用。
- 明确 event 写入、state updater 调用、runner 重新路由的新增边界。
- 明确哪些原有 session/workflow/websocket 模块不应改动。

产物：

- `reuse_decision`

门禁：

- `reuse_decision` 必须人工确认后才能进入 execution_todo。

### 阶段 B：执行待办拆解

目标：

- 把已确认 spec 和复用判断拆成可执行任务。
- 每个任务明确文件范围、完成标准和测试方式。
- 明确不允许直接改动的模块。

产物：

- `execution_todo`

门禁：

- `execution_todo` 必须人工确认后才能修改 codex-workbench 代码。

### 阶段 C：实现确认门禁能力

预计后续涉及：

- 扩展 dev-shelf run 详情 schema。
- 扩展只读服务为“有限写事件服务”，只写 dev-shelf event 和 run-state。
- 增加 human gate decision API。
- 前端增加 pending gate 展示和批准/拒绝交互。
- 增加后端测试和最小前端验证。

注意：

- 本阶段只有在 execution_todo 人工确认后才允许开始。

### 阶段 D：验证与收尾

验证重点：

- pending gate 展示正确。
- 批准后 event 落盘。
- run-state 更新正确。
- router 重新计算正确。
- 新 packet 写入正确。
- 原有 session 流程不回归。

## 4. 每阶段产物

| 阶段 | 产物 | 是否需要人工确认 |
| --- | --- | --- |
| 复用判断 | `reuse_decision` | 是 |
| 待办拆解 | `execution_todo` | 是 |
| 实现 | codex-workbench 代码改动 | 进入前必须确认 todo |
| 验证 | 测试结果和最终总结 | 视 run 状态确认 |

## 5. 风险点

- 如果跳过 `reuse_decision`，容易把已有只读服务误改成不可追踪的直接写状态逻辑。
- 如果跳过 `execution_todo`，容易在没有文件边界的情况下改动 session/workflow/websocket 旧功能。
- 如果确认 API 直接写 run-state 而不写 event，会破坏 dev-shelf 可追踪性。
- 如果确认后自动执行下一 manifest，会再次破坏人工门禁。

## 6. 执行顺序结论

后续应按这个顺序继续：

1. 进入 `template.reuse-decision`，产出复用判断。
2. 停止等待 `reuse_decision` 人工确认。
3. 确认后进入 `template.execution-todo`。
4. 停止等待 `execution_todo` 人工确认。
5. 只有 execution_todo 确认后，才允许修改 `/home/hyc/projects/codex-workbench` 代码。

当前结论：

- 本轮只完成推进计划。
- 不生成 execution_todo。
- 不修改 codex-workbench 代码。
