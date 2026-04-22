# 执行待办：codex-workbench 清理旧会话 UI 最小改造

## 1. 本轮执行目标

交付一版纯 dev-shelf 流程工作台页面。

完成后，`/home/hyc/projects/codex-workbench` 首页只保留：

- dev-shelf run 列表
- 当前任务进度
- 等待确认
- 中间产物
- 产物预览
- 最新推进建议

不再显示：

- 旧会话入口
- 当前会话
- 阶段面板
- 旧会话产物
- 历史记录
- 活动流
- Legacy / Activity / 兼容旧流程等旧 UI 文案

本轮不删除后端旧 session/chat API。

## 2. 前置条件

已满足：

- [x] 需求确认清单已通过。
- [x] 现有项目分析已通过。
- [x] spec 已通过。
- [x] 复用判断已通过。
- [x] 本轮范围已明确：优先清理前端可见区域。
- [x] 不回退能力已明确：run 浏览、artifact 预览、approve/reject。

执行前仍需遵守：

- execution_todo 人工确认前，不允许修改 `/home/hyc/projects/codex-workbench` 代码。
- 执行阶段不删除后端旧 session/chat API。

## 3. 待办分组

### 3.1 前端 HTML

- [ ] 清理旧 UI DOM
  依赖：execution_todo 人工确认通过。
  完成标准：`app/static/index.html` 中删除旧会话入口、当前会话、阶段面板、旧会话产物、历史记录、活动流对应 section。

- [ ] 保留 dev-shelf 核心 DOM
  依赖：清理旧 UI DOM。
  完成标准：`index.html` 中仍保留 `#dev-shelf-run-list`、`#refresh-runs-button`、`#dev-shelf-run-badge`、`#dev-shelf-run-id`、`#dev-shelf-run-stage`、`#dev-shelf-run-status`、`#dev-shelf-packet-target`、`#dev-shelf-router-status`、`#dev-shelf-human-gates`、`#dev-shelf-artifacts`、`#dev-shelf-artifact-preview-meta`、`#dev-shelf-artifact-preview`、`#dev-shelf-packet-meta`、`#dev-shelf-packet-content`。

- [ ] 收口页面结构
  依赖：保留 dev-shelf 核心 DOM。
  完成标准：页面结构只包含品牌说明、任务列表、当前任务进度、等待确认、中间产物、产物预览、最新推进建议。

### 3.2 前端 JavaScript

- [ ] 删除旧 session/chat state
  依赖：HTML 旧 DOM 已清理。
  完成标准：`app/static/app.js` 中删除 `sessionId`、`session`、`messages`、`artifact`、`socket`、`socketStatus`、`activity` 等旧状态。

- [ ] 删除旧 DOM 查询和事件绑定
  依赖：删除旧 session/chat state。
  完成标准：`app.js` 不再查询或绑定 `#create-session-form`、`#message-form`、`#confirm-stage-button`、`#stage-list`、`#messages`、`#activity-feed` 等旧 DOM。

- [ ] 删除旧 session/chat 函数
  依赖：删除旧 DOM 查询和事件绑定。
  完成标准：删除 `handleCreateSession`、`handleSendMessage`、`handleConfirmStage`、`restoreFromHash`、`loadSessionSnapshot`、`connectSocket`、`closeSocket`、`applyEvent`、`pushActivity`、`appendMessage`、`normalizeMessages`、`renderSessionMeta`、`renderStageList`、`renderArtifact`、`renderMessages`、`renderActivity`、`describeActivity`、`buildNextAction`、`socketStatusLabel`、`setCreateBusy`、`setMessageBusy`。

- [ ] 保留 dev-shelf 主流程
  依赖：删除旧 session/chat 函数。
  完成标准：页面启动仍调用 `loadDevShelfRuns()`；run 列表、run 详情、artifact 预览、latest packet、approve/reject 渲染函数仍存在并可用。

- [ ] 检查内部状态中文映射
  依赖：保留 dev-shelf 主流程。
  完成标准：`completed`、`no_route`、`wait_for_human`、`not ready` 等内部状态仍通过中文函数展示，不直接作为用户可见状态输出。

### 3.3 样式和文档

- [ ] 清理旧 UI 专用样式
  依赖：HTML/JS 清理完成。
  完成标准：`app/static/styles.css` 中删除或不再使用 `.stage-list`、`.messages`、`.message`、`.activity-feed`、`.activity-item`、`.legacy-block` 等旧 UI 样式。

- [ ] 调整纯 dev-shelf 布局
  依赖：清理旧 UI 专用样式。
  完成标准：`.panel-main` 不再按旧会话产物、历史记录、活动流多行布局；dev-shelf 主区在桌面和窄屏下布局稳定。

- [ ] 更新 README
  依赖：页面清理完成。
  完成标准：`README.md` 不再描述页面保留 legacy session view；改为说明旧后端 API 暂保留但页面不展示旧会话 UI。

### 3.4 验证和回归

- [ ] 静态语法检查
  依赖：JS 清理完成。
  完成标准：`node --check app/static/app.js` 通过。

- [ ] 后端与服务回归测试
  依赖：代码改动完成。
  完成标准：`.venv/bin/pytest` 通过；旧 session/chat API 测试仍通过，dev-shelf API 测试仍通过。

- [ ] 首页旧 UI 文案检查
  依赖：HTML 清理完成。
  完成标准：首页 HTML 不包含 `旧会话入口`、`当前会话`、`阶段面板`、`旧会话产物`、`历史记录`、`活动流`、`Legacy`、`Activity`、`兼容旧流程`、`旧会话消息`。

- [ ] dev-shelf 核心文案检查
  依赖：首页旧 UI 文案检查。
  完成标准：首页 HTML 仍包含 `任务列表`、`当前任务进度`、`等待确认`、`中间产物`、`产物预览`、`最新推进建议`。

- [ ] 本地 HTTP 验证
  依赖：测试通过。
  完成标准：启动或使用本地服务后，`/health` 正常，`/` 返回纯 dev-shelf 工作台页面，当前 run API 能返回 artifact 预览字段。

## 4. 执行顺序建议

1. 先改 `index.html`，删除旧 UI section，确认 dev-shelf DOM id 保留完整。
2. 再改 `app.js`，删除旧 session/chat 状态、事件绑定和渲染函数。
3. 再改 `styles.css`，删除旧样式并调整纯 dev-shelf 布局。
4. 更新 `README.md`。
5. 运行 `node --check app/static/app.js`。
6. 运行 `.venv/bin/pytest`。
7. 做首页文案检查和 dev-shelf API 检查。

## 5. 不应执行的动作

- 不删除 `/api/sessions*` 后端路由。
- 不删除 `/ws/sessions/{session_id}`。
- 不改 `app/services/workflow.py`、`app/services/store.py`、`app/services/events.py`、`app/services/adapters/*`。
- 不改 dev-shelf run-state、packet、artifact 数据结构。
- 不重写 `DevShelfReadService`。
- 不新增聊天入口、折叠旧会话区或兼容旧流程入口。

## 6. 验收标准

- 页面可见区域只剩 dev-shelf 工作台。
- 旧 UI 文案和 DOM id 从首页移除。
- `app.js` 不再引用旧 session/chat DOM。
- dev-shelf run 列表可读取。
- run 详情可展示。
- artifact 可预览。
- pending gate 可 approve/reject。
- 内部状态不直接英文展示给用户。
- 旧 session/chat 后端 API 测试仍通过。
- `node --check app/static/app.js` 通过。
- `.venv/bin/pytest` 通过。
