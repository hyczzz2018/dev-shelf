# 现有项目分析：codex-workbench 清理旧会话 UI 最小改造

## 1. 改造目标

本次改造目标是清理 `/home/hyc/projects/codex-workbench` 网页上的旧会话相关 UI，让页面只保留 dev-shelf 工作台需要的区域：

- dev-shelf run 列表
- 当前任务进度
- 等待确认
- 中间产物
- 产物预览
- 最新推进建议

改造原因是：上一轮已经把页面主体验改为 dev-shelf 流程工作台，但页面仍保留旧会话入口、当前会话、阶段面板、旧会话产物、历史记录和活动流。这些旧区域会让开发人员误以为网页仍承担旧 session/chat 工作流。

成功后，开发人员打开页面时只看到 dev-shelf run 浏览和确认工作台，不再看到旧 session/chat 入口或旧会话状态。

## 2. 当前项目路径

- 项目根目录：`/home/hyc/projects/codex-workbench`
- 本次分析基于当前工作区文件状态；该目录当前不是 Git 仓库，无法通过 `git status` 判断分支或改动来源。
- 当前不应改动 dev-shelf 仓库之外的流程产物；在 execution_todo 人工确认前，不应修改 codex-workbench 代码。
- 后端旧 session/chat API 是否删除暂不决定，本轮优先清理前端可见区域。

## 3. 相关入口文件

前端入口：

- `/home/hyc/projects/codex-workbench/app/static/index.html`
- `/home/hyc/projects/codex-workbench/app/static/app.js`
- `/home/hyc/projects/codex-workbench/app/static/styles.css`

后端入口：

- `/home/hyc/projects/codex-workbench/app/main.py`
- `/home/hyc/projects/codex-workbench/app/api/routes.py`

dev-shelf 服务与 schema：

- `/home/hyc/projects/codex-workbench/app/services/dev_shelf.py`
- `/home/hyc/projects/codex-workbench/app/schemas/dev_shelf.py`

旧 session/chat 相关服务：

- `/home/hyc/projects/codex-workbench/app/services/workflow.py`
- `/home/hyc/projects/codex-workbench/app/services/store.py`
- `/home/hyc/projects/codex-workbench/app/services/events.py`
- `/home/hyc/projects/codex-workbench/app/schemas/session.py`
- `/home/hyc/projects/codex-workbench/app/services/adapters/*`

测试入口：

- `/home/hyc/projects/codex-workbench/tests/test_dev_shelf_api.py`
- `/home/hyc/projects/codex-workbench/tests/test_api.py`
- `/home/hyc/projects/codex-workbench/tests/test_codex_adapter.py`

## 4. 相关模块

### 4.1 当前承载旧 UI 的模块

`index.html` 当前仍包含这些旧区域：

- `旧会话入口`：`#create-session-form`、`#session-title`、`#session-input`、`#create-session-button`
- `当前会话`：`#session-badge`、`#session-name`、`#session-stage`、`#session-waiting`、`#connection-status`、`#next-action`、`#confirm-stage-button`
- `阶段面板`：`#stage-list`
- `旧会话产物`：`#artifact-stage`、`#artifact-updated-at`、`#artifact-content`
- `历史记录`：`#messages`、隐藏的 `#message-form`
- `活动流`：`#activity-feed`

`app.js` 当前仍包含旧 session/chat 状态、事件绑定和渲染逻辑：

- `state.sessionId`、`state.session`、`state.messages`、`state.artifact`、`state.socket`、`state.activity`
- `handleCreateSession`
- `handleSendMessage`
- `handleConfirmStage`
- `restoreFromHash`
- `loadSessionSnapshot`
- `connectSocket` / `closeSocket`
- `applyEvent`
- `pushActivity`
- `appendMessage`
- `normalizeMessages`
- `renderSessionMeta`
- `renderStageList`
- `renderArtifact`
- `renderMessages`
- `renderActivity`
- `describeActivity`
- `buildNextAction`
- `socketStatusLabel`
- `setCreateBusy`
- `setMessageBusy`

这些逻辑在旧 DOM 删除后会产生空引用风险，因此不能只改 HTML。需要同步精简 JS 初始化和 render 链路。

### 4.2 当前承载 dev-shelf 工作台的模块

`index.html` 中需要保留的 dev-shelf DOM：

- `#dev-shelf-run-list`
- `#refresh-runs-button`
- `#dev-shelf-run-badge`
- `#dev-shelf-run-id`
- `#dev-shelf-run-stage`
- `#dev-shelf-run-status`
- `#dev-shelf-packet-target`
- `#dev-shelf-router-status`
- `#dev-shelf-human-gates`
- `#dev-shelf-artifacts`
- `#dev-shelf-artifact-preview-meta`
- `#dev-shelf-artifact-preview`
- `#dev-shelf-packet-meta`
- `#dev-shelf-packet-content`

`app.js` 中需要保留的 dev-shelf 逻辑：

- `state.devShelf`
- dev-shelf 阶段、状态、decision、artifact、target 的中文映射
- `loadDevShelfRuns`
- `loadDevShelfRunDetail`
- `selectDevShelfRun`
- `handleDevShelfGateDecision`
- `refreshDevShelfRunSummaries`
- `ensureSelectedArtifact`
- `renderDevShelf`
- `renderDevShelfRuns`
- `renderDevShelfDetail`
- `renderDevShelfHumanGates`
- `renderDevShelfArtifacts`
- `renderSelectedArtifactPreview`
- `renderDevShelfPacket`
- `formatTarget`
- `labelStage`
- `labelRunStatus`
- `labelDecision`
- `labelArtifactStatus`
- `labelGateStatus`
- `labelArtifact`
- `labelTarget`
- `labelPacketReady`
- `runStatusClass`
- `buildDevShelfNextAction`
- `buildPacketSummary`
- `formatTime`
- `renderMarkdown`
- `inlineMarkdown`
- `escapeHtml`

后端 dev-shelf API：

- `GET /api/dev-shelf/runs`
- `GET /api/dev-shelf/runs/{run_id}`
- `POST /api/dev-shelf/runs/{run_id}/human-gates/{gate_id}/decision`

这些能力与本轮目标直接相关，不能回退。

## 5. 当前行为摘要

当前页面行为：

1. 页面加载后执行 `restoreFromHash()`。
2. 如果 URL hash 中有旧 session id，会请求旧 session 快照并建立 websocket。
3. 页面同时执行 `loadDevShelfRuns()`，读取 dev-shelf run 列表并自动选择一个 run。
4. `render()` 会同时渲染旧 session 元信息、旧阶段面板、dev-shelf 区域、旧会话产物、旧消息、活动流。
5. dev-shelf 区域支持选择 run、查看 run 详情、预览 artifact、展示最新推进建议。
6. 等待人工确认时，页面可点击“确认通过”或“退回修改”，调用 dev-shelf gate decision API。

当前后端行为：

1. `/api/sessions*`、`/ws/sessions/{session_id}` 旧接口仍存在。
2. `/api/dev-shelf/runs*` dev-shelf 接口独立存在。
3. `DevShelfReadService` 会读取 `/home/hyc/projects/dev-shelf/runs/*/run-state.json`。
4. artifact 预览只允许读取 dev-shelf root 内的 UTF-8 文本文件，读取上限为 64KiB。
5. approve/reject 通过 dev-shelf 事件脚本写回 event 和 run-state，并生成下一轮 packet。

## 6. 必须保持不变的行为

本轮必须保持：

- 页面能读取 dev-shelf run 列表。
- 页面能选择 run 并展示当前任务进度。
- 页面能展示 pending human gates。
- 页面能通过 approve/reject 写回 dev-shelf gate decision。
- 页面能展示 artifact 列表并预览内容。
- 页面能展示最新推进建议。
- 页面状态文案继续使用中文映射，不直接暴露关键英文内部状态。
- 后端 artifact 预览路径边界和 64KiB 限制不能回退。
- dev-shelf API 路径和响应结构不能破坏。
- 旧 session/chat API 暂不删除，以避免扩大本轮范围和破坏已有测试。

## 7. 可能受影响范围

高概率受影响：

- `app/static/index.html`
- `app/static/app.js`
- `app/static/styles.css`
- `README.md`

中低概率受影响：

- `tests/test_dev_shelf_api.py`：若增加页面静态断言或 API 回归断言。
- `tests/test_api.py`：旧 session API 应继续通过，不应因前端清理而删除。

不应受影响：

- `app/services/dev_shelf.py`
- `app/schemas/dev_shelf.py`
- `app/api/routes.py` 中的 dev-shelf API
- `app/services/workflow.py`
- `app/services/store.py`
- `app/services/events.py`
- `app/services/adapters/*`

## 8. 可复用代码或结构

可以直接复用：

- 现有 dev-shelf run 列表和详情 API。
- 现有 artifact 预览字段和安全限制。
- 现有 gate approve/reject API。
- 现有中文状态映射函数。
- 现有 markdown 渲染、HTML escape、时间格式化工具函数。
- 现有 `tests/test_dev_shelf_api.py` 中对 run 读取、artifact 预览、approve/reject 的测试结构。

可以沿用的页面结构：

- 侧栏保留品牌说明和 run 列表。
- 主区域保留当前任务进度、等待确认、中间产物、产物预览、最新推进建议。

可以删除或精简的结构：

- 旧 session 创建表单。
- 旧 session 元信息面板。
- 旧阶段面板。
- 旧会话产物区。
- 旧历史记录区。
- 旧活动流区。
- 前端旧 session/message/websocket/activity 状态和函数。

## 9. 不建议改动的部分

本轮不建议改动：

- 旧 session/chat 后端 API：需求明确“是否删除先不要急着决定”。
- 旧 workflow、store、adapter、event_bus 服务：本轮只清理前端可见区域。
- dev-shelf 后端读写逻辑：上一轮已经验证通过，本轮目标不是重构服务层。
- dev-shelf run-state、packet、artifact 数据结构：本轮不改变数据契约。
- 测试中对旧 session API 的覆盖：它们用于证明旧后端能力没有被误删。

## 10. 风险点

- 旧 DOM 删除后，如果 `app.js` 仍对缺失元素直接调用 `addEventListener` 或写 `textContent`，页面会在启动时报错，导致 dev-shelf 区域也不可用。
- `render()` 当前同时调用旧 UI 渲染和 dev-shelf 渲染；若不拆掉旧调用，删除旧 DOM 后会报错。
- `restoreFromHash()` 当前会把 URL hash 解释为旧 session id；本轮清理后如果保留该逻辑，可能继续触发旧 session 请求和错误弹窗。
- CSS 中旧 `.messages`、`.message`、`.activity-*`、`.stage-list`、`.legacy-block` 等样式如果不清理，不一定影响行为，但会增加维护噪音。
- 如果只删除前端旧 JS 而误删 `/api/sessions*` 或 websocket 后端，已有旧 API 测试会失败，也超出本轮范围。
- 如果页面布局只剩 dev-shelf 区域但 `panel-main` grid 行数仍按四个旧区块设计，可能造成空白和布局不稳定。
- 如果 run 列表区域被移动或重构，需要确保首次加载仍自动选择 run，刷新按钮仍可用。

## 11. 待确认问题

当前仍需后续 spec 明确：

- JS 清理策略：是彻底删除旧 session 前端逻辑，还是保留空保护以便将来复用。基于需求，建议彻底删除旧前端逻辑，仅保留后端 API。
- URL hash 是否继续使用。基于需求，建议不再把 hash 作为旧 session id 恢复入口；若未来需要 deep link run，可另行设计 run id hash 或 query 参数。
- README 是否需要同步删除 “legacy session view kept only for compatibility” 的表述。建议同步更新为“旧后端 API 暂保留，页面不展示旧会话 UI”。

这些问题不阻塞进入 spec。

## 12. 是否允许进入 spec

可以进入 spec。

旧系统关键入口、前端旧 UI 残留、dev-shelf 必须保留的能力、后端兼容边界、测试保护点和主要风险已经定位清楚。下一步 spec 可以聚焦前端可见区域清理，并明确不删除后端旧 session/chat API。

在本分析人工确认前，不允许写 spec；在 spec 和 execution_todo 人工确认前，不允许修改 `/home/hyc/projects/codex-workbench` 代码。
