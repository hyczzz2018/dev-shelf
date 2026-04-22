# Spec：codex-workbench 清理旧会话 UI 最小改造

## 1. 项目目标

本轮改造解决的问题是：`/home/hyc/projects/codex-workbench` 页面仍残留旧 session/chat 工作台 UI，干扰开发人员理解当前页面职责。

面向用户：

- 使用 codex-workbench 查看 dev-shelf run 进度的开发人员。
- 需要在浏览器里查看 run、处理中间产物和人工确认事项的人。

目标结果：

- 页面只呈现 dev-shelf 流程工作台。
- 页面可见区域只保留 run 列表、当前任务进度、等待确认、中间产物、产物预览、最新推进建议。
- 不再出现旧会话入口、当前会话、阶段面板、旧会话产物、历史记录、活动流。
- dev-shelf run 浏览、artifact 预览、人工确认 approve/reject 不回退。

## 2. 任务范围

### 2.1 本期要做什么

- 清理 `app/static/index.html` 中旧 session/chat 相关可见 DOM。
- 清理 `app/static/app.js` 中旧 session/chat 前端启动链路、状态、事件绑定和渲染函数。
- 清理 `app/static/styles.css` 中只服务旧 UI 的样式，并调整页面布局为纯 dev-shelf 工作台。
- 保留现有 dev-shelf 前端逻辑：
  - run 列表读取和刷新。
  - run 详情读取。
  - 等待确认事项展示。
  - approve/reject 操作。
  - artifact 列表和预览。
  - 最新推进建议展示。
  - 中文状态映射。
- 更新 README 中关于 legacy session view 的描述，避免文档继续把旧 UI 当成页面能力。
- 补充或调整测试，确保页面静态文案不再暴露旧 UI，同时 dev-shelf API 与旧后端 API 测试继续通过。

### 2.2 本期明确不做什么

- 不删除后端 `/api/sessions*`、`/ws/sessions/{session_id}`。
- 不删除 `workflow.py`、`store.py`、`events.py`、旧 adapters 或 session schema。
- 不改变 dev-shelf API 路径、请求体、响应体。
- 不改变 dev-shelf run-state、packet、artifact 数据结构。
- 不新增数据库。
- 不新增 AI 聊天能力。
- 不做 run deep link 设计；旧 session hash 恢复逻辑本轮移除，未来如需要可另起一轮设计 run id deep link。

## 3. 技术形态

### 3.1 前端

技术形态保持原有静态 HTML/CSS/JavaScript。

改造文件：

- `app/static/index.html`
- `app/static/app.js`
- `app/static/styles.css`

页面布局：

- 左侧：品牌说明、任务列表、刷新按钮。
- 右侧：当前任务进度、等待确认、中间产物、产物预览、最新推进建议。

旧 UI 区域必须从 HTML 中移除：

- `旧会话入口`
- `当前会话`
- `阶段面板`
- `旧会话产物`
- `历史记录`
- `活动流`

### 3.2 后端

本轮不改后端业务逻辑。

必须继续保留：

- `GET /api/dev-shelf/runs`
- `GET /api/dev-shelf/runs/{run_id}`
- `POST /api/dev-shelf/runs/{run_id}/human-gates/{gate_id}/decision`
- 旧 session/chat API

### 3.3 存储

不新增存储。继续读取 `/home/hyc/projects/dev-shelf/runs/*/run-state.json` 和对应 packets/artifacts。

### 3.4 LLM 集成方式

页面运行时不集成 LLM。AI 交流和执行仍发生在终端。

### 3.5 文件处理方式

artifact 预览继续复用现有后端逻辑：

- 只允许读取 dev-shelf root 内文件。
- 只预览 UTF-8 文本。
- 单个 artifact 预览最多读取 64KiB。

## 4. 业务边界

### 4.1 模型负责什么

本轮页面改造中，模型不负责运行时业务判断。

### 4.2 模型不负责什么

以下内容必须由程序规则保证：

- run 列表读取。
- run 详情读取。
- artifact 内容预览。
- approve/reject 请求发送。
- 前端中文状态映射。
- 页面不渲染旧 UI。
- 后端路径边界、文件大小限制和 run id 校验。

## 5. 页面或流程形态

### 5.1 页面结构

最终页面结构应为：

```text
app-shell
  panel-sidebar
    brand-block
    section-block: 任务列表
      refresh-runs-button
      dev-shelf-run-list
  panel-main
    section-block dev-shelf-block
      当前任务进度
      等待确认
      dev-shelf-grid
        中间产物
        产物预览
        最新推进建议
```

页面不应再包含下列 DOM id：

- `create-session-form`
- `session-title`
- `session-input`
- `create-session-button`
- `session-badge`
- `session-name`
- `session-stage`
- `session-waiting`
- `connection-status`
- `next-action`
- `confirm-stage-button`
- `stage-list`
- `artifact-stage`
- `artifact-updated-at`
- `artifact-content`
- `messages`
- `message-form`
- `message-input`
- `send-message-button`
- `activity-feed`

页面不应再包含下列用户可见文案：

- `旧会话入口`
- `当前会话`
- `阶段面板`
- `旧会话产物`
- `历史记录`
- `活动流`
- `Legacy`
- `Activity`
- `兼容旧流程`
- `旧会话消息`

### 5.2 关键交互

1. 页面加载后直接调用 `loadDevShelfRuns()`。
2. 读取 run 列表后，如果没有选中的 run，则自动选择最新 run。
3. 点击 run 列表项后调用 `selectDevShelfRun(run_id)`。
4. 页面渲染当前 run 的阶段、状态、下一步建议。
5. 若存在 pending human gate，展示备注输入、确认通过按钮、退回修改按钮。
6. 点击确认或退回后调用 `handleDevShelfGateDecision(gate_id, decision, note)`。
7. 操作成功后刷新 run 详情和 run 列表摘要。
8. 点击中间产物后刷新右侧预览区。

### 5.3 任务流转顺序

页面只展示 dev-shelf 状态，不主动推进 dev-shelf 流程。流程推进仍由终端里的 dev-shelf run 和人工确认事件决定。

## 6. 数据结构

本轮不新增数据结构。

前端保留的状态结构：

```js
const state = {
  devShelf: {
    runs: [],
    selectedRunId: null,
    detail: null,
    loading: false,
    error: null,
    decisionError: null,
    decisionBusy: null,
    selectedArtifactId: null,
  },
};
```

前端应删除的旧状态：

- `sessionId`
- `session`
- `messages`
- `artifact`
- `socket`
- `socketStatus`
- `activity`

后端响应结构保持现状：

- `DevShelfRunList`
- `DevShelfRunDetail`
- `DevShelfArtifact`
- `DevShelfHumanGate`
- `DevShelfExecutionPacket`
- `DevShelfRouterResult`

## 7. API 设计

本轮不新增 API，不删除 API。

### 7.1 `GET /api/dev-shelf/runs`

用途：读取 dev-shelf run 列表。

输入：无。

成功响应：`DevShelfRunList`。

失败场景：服务异常时由 FastAPI 返回错误；前端展示“读取 dev-shelf 任务失败”。

### 7.2 `GET /api/dev-shelf/runs/{run_id}`

用途：读取指定 run 详情、artifact 预览、pending gates、latest packet。

输入：路径参数 `run_id`。

成功响应：`DevShelfRunDetail`。

失败场景：

- run id 格式非法或 run 不存在：404。
- 前端展示“读取 dev-shelf run 详情失败”。

### 7.3 `POST /api/dev-shelf/runs/{run_id}/human-gates/{gate_id}/decision`

用途：提交人工确认结果。

输入：

```json
{
  "decision": "approved | rejected",
  "decision_note": "string | null"
}
```

成功响应：更新后的 `DevShelfRunDetail`。

失败场景：

- run 不存在：404。
- gate 不存在或不在 pending 状态：409。
- dev-shelf 工具执行失败：500。
- 前端展示后端返回的错误说明或“确认 dev-shelf gate 失败”。

### 7.4 旧 session/chat API

本轮保留但前端不再调用：

- `POST /api/sessions`
- `GET /api/sessions/{session_id}`
- `GET /api/sessions/{session_id}/messages`
- `GET /api/sessions/{session_id}/artifact`
- `POST /api/sessions/{session_id}/messages`
- `POST /api/sessions/{session_id}/confirm`
- `WS /ws/sessions/{session_id}`

## 8. 校验规则

### 8.1 程序侧基础校验

前端：

- 不对不存在的 DOM 元素绑定事件。
- dev-shelf 请求失败时展示中文错误。
- approve/reject 进行中禁用按钮，避免重复提交。
- artifact 无内容时展示中文空态。
- artifact 预览错误时展示后端返回的中文说明。
- 未选择 run 时展示中文空态。

后端：

- 保持 run id 校验。
- 保持 gate id 校验。
- 保持 artifact 预览路径边界。
- 保持 artifact 预览大小限制。

### 8.2 模型侧语义判断

无。

## 9. 模型输出结构

本轮无运行时模型输出结构。

dev-shelf 流程产物仍按当前 dev-shelf markdown artifact 约定输出，不影响 codex-workbench 页面运行时。

## 10. Prompt 约束

本轮实现时必须遵守：

- 不在 spec 确认前写复用判断、执行待办或修改代码。
- 不在 execution_todo 确认前修改 `/home/hyc/projects/codex-workbench`。
- 不删除旧 session/chat 后端 API。
- 不破坏 dev-shelf run 浏览、artifact 预览、approve/reject。
- 不把旧 UI 改成折叠区或兼容区；本轮目标是从页面可见区域清理掉。
- 不重新暴露关键英文内部状态。

失败时回退：

- 如果删除旧 UI 后页面启动报错，应优先检查 `app.js` 中残留的旧 DOM 引用。
- 如果 dev-shelf 区域不可用，应回退本轮前端清理并缩小改动面。
- 如果旧后端 API 测试失败，应检查是否误删了 routes 或服务逻辑。

## 11. 服务层设计

### 11.1 前端服务职责

前端只承担 dev-shelf 浏览和确认交互：

- 读取 run 列表。
- 读取 run 详情。
- 渲染 run 状态。
- 渲染 pending gates。
- 提交 approve/reject。
- 渲染 artifact 预览。
- 渲染 latest packet 的中文摘要。

### 11.2 后端服务职责

本轮不改变后端服务职责。

`DevShelfReadService` 继续负责：

- 读取 runs。
- 读取 run detail。
- 读取 latest packet。
- 生成 pending human gate 视图。
- 安全读取 artifact 预览。
- 写入 human gate decision。

旧 `workflow_service`、`store`、`event_bus` 继续存在，但页面不再调用。

## 12. 项目结构

本轮预期修改范围：

```text
/home/hyc/projects/codex-workbench
  app/
    static/
      index.html      # 删除旧 UI DOM，只保留 dev-shelf 工作台
      app.js          # 删除旧前端 session/chat 逻辑，只保留 dev-shelf 逻辑
      styles.css      # 清理旧 UI 样式，调整 dev-shelf-only 布局
  tests/
    test_api.py       # 旧 API 测试继续保留
    test_dev_shelf_api.py
                      # 可补静态页面断言或保留现有 dev-shelf API 回归测试
  README.md           # 更新页面能力说明
```

不应修改：

```text
app/api/routes.py
app/services/dev_shelf.py
app/schemas/dev_shelf.py
app/services/workflow.py
app/services/store.py
app/services/events.py
app/services/adapters/
```

除非执行阶段发现测试需要最小补充，不应触碰后端。

## 13. 开发顺序

1. 清理 `index.html`
   - 删除旧会话入口、当前会话、阶段面板、旧会话产物、历史记录、活动流。
   - 保留品牌说明、任务列表和 dev-shelf 主工作区。
   - 确保保留所有 dev-shelf 相关 DOM id。

2. 清理 `app.js`
   - 删除旧 session/chat state。
   - 删除旧 session 表单、message form、confirm stage、websocket、activity 的事件绑定。
   - 删除旧 session/chat 相关函数。
   - 保留 dev-shelf 加载、选择、确认、预览、中文映射和 markdown 渲染逻辑。
   - 页面启动只执行 `loadDevShelfRuns()` 和必要的初始渲染。

3. 清理 `styles.css`
   - 删除只服务旧 UI 的样式。
   - 调整 `.panel-main` 不再按多个旧区块设定 grid 行。
   - 保留 run list、human gate、artifact list、artifact preview、packet panel、markdown 样式。

4. 更新 README
   - 删除“legacy session view kept only for compatibility” 的页面能力描述。
   - 说明旧后端 API 暂保留但页面不展示旧会话 UI。

5. 验证
   - `node --check app/static/app.js`
   - `.venv/bin/pytest`
   - 本地 HTTP 检查首页不包含旧 UI 文案。
   - 本地 HTTP 检查 dev-shelf run API 可返回 artifact 预览字段。

## 14. 风险与待确认项

风险：

- 删除旧 DOM 后残留 JS 引用会让页面启动失败。
- 删除旧 JS 时误删共用工具函数会影响 dev-shelf markdown 渲染或状态映射。
- CSS 清理过度可能影响 dev-shelf 区域布局。
- README 如果写成旧后端 API 已删除，会与实际范围冲突。

待确认项：

- 是否需要在本轮增加 run deep link。当前 spec 结论：不做。
- 是否要删除旧 session/chat 后端 API。当前 spec 结论：不做。
- 是否需要浏览器自动化截图验证。当前 spec 结论：第一轮可用静态检查、HTTP 检查和现有 pytest 覆盖；若执行阶段改动布局较大，可补手动 HTTP 页面检查。

## 15. 验收标准

- 首页 HTML 不再包含旧会话入口、当前会话、阶段面板、旧会话产物、历史记录、活动流、Legacy、Activity 等旧 UI 文案。
- 页面仍包含 dev-shelf run 列表、当前任务进度、等待确认、中间产物、产物预览、最新推进建议。
- `app.js` 不再引用旧 DOM id。
- `node --check app/static/app.js` 通过。
- `.venv/bin/pytest` 通过。
- dev-shelf run 浏览、artifact 预览、approve/reject 相关测试通过。
- 旧 session/chat API 测试仍通过，证明后端兼容能力未被误删。
