# 复用判断：codex-workbench 清理旧会话 UI 最小改造

## 1. 当前需求简述

本轮要把 `/home/hyc/projects/codex-workbench` 页面从“仍带旧会话残留区的 dev-shelf 工作台”收口成纯 dev-shelf 流程工作台。

具体目标：

- 清理旧会话入口、当前会话、阶段面板、旧会话产物、历史记录、活动流。
- 页面只保留 dev-shelf run 列表、当前任务进度、等待确认、中间产物、产物预览、最新推进建议。
- 保持 dev-shelf run 浏览、artifact 预览、approve/reject 能力不回退。
- 第一轮不删除后端旧 session/chat API。

和历史实现最像的点：

- 继续沿用上一轮已经接入的 dev-shelf run 浏览、artifact 预览和人工确认能力。
- 继续使用静态 HTML/CSS/JavaScript 的前端形态。
- 继续使用 FastAPI 提供 dev-shelf run API。

和历史实现不同的点：

- 不再让页面呈现旧 session/chat 工作流。
- 不再从前端启动旧 session、恢复旧 hash session、建立旧 websocket 或渲染旧消息/活动流。

## 2. 可直接复用的部分

### 2.1 dev-shelf 后端 API

可直接复用：

- `GET /api/dev-shelf/runs`
- `GET /api/dev-shelf/runs/{run_id}`
- `POST /api/dev-shelf/runs/{run_id}/human-gates/{gate_id}/decision`

理由：

- 这些接口正是本轮页面保留能力的后端基础。
- 现有测试已经覆盖 run 读取、pending gate、approve/reject、artifact 预览路径边界和大小限制。
- 本轮需求不要求改变 dev-shelf 数据契约。

### 2.2 `DevShelfReadService`

可直接复用：

- run 列表读取。
- run 详情读取。
- latest packet 读取。
- pending human gate 生成。
- artifact 安全预览。
- approve/reject 事件写回和 packet 刷新。

理由：

- 服务职责与本轮目标一致。
- artifact 预览已有 dev-shelf root 边界和 64KiB 限制，不能重写或绕过。
- approve/reject 已通过 dev-shelf 事件脚本写回，不应改成前端或后端手写 run-state。

### 2.3 前端 dev-shelf 状态映射和渲染函数

可直接复用：

- `state.devShelf`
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
- 中文 label 映射函数
- `renderMarkdown`
- `escapeHtml`
- `formatTime`

理由：

- 这些函数正好对应本轮保留页面能力。
- 中文状态映射已经解决了内部英文状态直出问题。
- markdown 渲染和 HTML escape 是 artifact/packet 预览的稳定工具。

### 2.4 现有测试结构

可直接复用：

- `tests/test_dev_shelf_api.py`
- `tests/test_api.py`
- `tests/test_codex_adapter.py`

理由：

- dev-shelf API 测试覆盖本轮核心不回退能力。
- 旧 API 测试可以证明本轮没有误删后端 session/chat 能力。
- 如需新增页面静态检查，可以在现有测试结构上补充，不需要引入新测试框架。

## 3. 只能参考思路的部分

### 3.1 当前 HTML 两栏布局

可以参考：

- 左侧侧栏放品牌说明和 run 列表。
- 右侧主区域放当前任务进度、等待确认、产物和建议。

需要调整：

- 侧栏必须删除旧会话入口、当前会话、阶段面板。
- 主区域必须删除旧会话产物、历史记录、活动流。
- `.panel-main` 不再需要为四个旧区块设置多行 grid。

### 3.2 当前 CSS 视觉风格

可以参考：

- 当前色彩、按钮、badge、run list、artifact list、human gate、markdown body 的样式。

需要调整：

- 删除只服务旧 UI 的 `.stage-list`、`.messages`、`.message`、`.activity-*`、`.legacy-block` 等样式。
- 删除 `#create-session-button`、`#send-message-button` 的旧按钮选择器。
- 收口主布局高度和间距，让 dev-shelf 区域成为唯一主体验。

### 3.3 structured-llm-app skill

只能参考：

- spec-first、复用前先判断边界的流程纪律。

不能直接复用：

- LLM client、settings、prompt、schema-driven LLM service patterns。

理由：

- 本轮不是结构化输出 LLM 应用实现。
- 页面运行时不调用 LLM，不需要引入 LLM 项目分层。

## 4. 明确不能复用的部分

### 4.1 旧 session/chat 前端工作流

不能复用：

- `handleCreateSession`
- `handleSendMessage`
- `handleConfirmStage`
- `restoreFromHash`
- `loadSessionSnapshot`
- `connectSocket`
- `closeSocket`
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

理由：

- 这些函数服务旧 session/chat UI，与本轮目标冲突。
- 如果删除旧 DOM 后继续保留这些启动和渲染调用，会造成空 DOM 引用风险。
- 旧 session/chat 工作流不再是页面主入口。

### 4.2 旧 session/chat DOM

不能复用：

- `#create-session-form`
- `#session-title`
- `#session-input`
- `#create-session-button`
- `#session-badge`
- `#session-name`
- `#session-stage`
- `#session-waiting`
- `#connection-status`
- `#next-action`
- `#confirm-stage-button`
- `#stage-list`
- `#artifact-stage`
- `#artifact-updated-at`
- `#artifact-content`
- `#messages`
- `#message-form`
- `#message-input`
- `#send-message-button`
- `#activity-feed`

理由：

- 这些 DOM 直接对应要清理的旧 UI 区域。
- 保留它们会继续干扰开发人员理解页面职责。

### 4.3 旧后端 API 作为前端能力

不能复用为本轮页面能力：

- `/api/sessions*`
- `/ws/sessions/{session_id}`

理由：

- 后端 API 本轮保留只是兼容，不再由页面调用。
- 页面继续调用这些 API 会让旧 session/chat 工作流继续存在。

## 5. 复用理由

复用 dev-shelf API 和前端 dev-shelf 渲染逻辑，是因为它们与当前需求完全同向：浏览 run、展示状态、预览产物、处理人工确认。

不复用旧 session/chat 前端逻辑，是因为它们与当前需求直接冲突：本轮目标就是把这些旧入口和状态展示从页面上清理掉。

保留但不复用旧 session/chat 后端 API，是因为需求明确第一轮“不急着决定是否删除后端旧 session/chat API”。这能降低改造风险，同时不影响页面职责收口。

## 6. 本次项目的调整点

执行阶段应做这些调整：

1. `index.html`
   - 删除旧会话相关 sections。
   - 保留品牌说明、任务列表、dev-shelf 主工作区。
   - 保证 dev-shelf DOM id 不变。

2. `app.js`
   - 删除旧 session/chat state。
   - 删除旧事件绑定。
   - 删除旧 session/chat/websocket/activity 函数。
   - 启动流程只保留 `loadDevShelfRuns()` 和 dev-shelf 渲染。
   - 保留并检查 dev-shelf 函数中没有依赖旧 DOM。

3. `styles.css`
   - 删除旧 UI 专用样式。
   - 调整主布局为纯 dev-shelf 工作台。
   - 保留 dev-shelf 列表、确认、产物、markdown 样式。

4. `README.md`
   - 删除页面保留 legacy session view 的表述。
   - 写明后端旧 API 暂保留但页面不展示旧会话 UI。

5. 测试
   - 继续运行 `node --check app/static/app.js`。
   - 继续运行 `.venv/bin/pytest`。
   - 可补充静态页面检查，断言首页不包含旧 UI 文案，仍包含 dev-shelf 核心文案。

## 7. 最终结论

适合按现有 dev-shelf 工作台能力扩展和收口。

具体判断：

- 直接复用 dev-shelf 后端 API、服务层、artifact 预览、approve/reject 和前端 dev-shelf 渲染逻辑。
- 只参考当前页面两栏布局和视觉样式。
- 不复用旧 session/chat 前端工作流和 DOM。
- 后端旧 session/chat API 本轮保留但不作为页面能力复用。
