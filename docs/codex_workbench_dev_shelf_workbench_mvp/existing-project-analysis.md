# 现有项目分析：codex-workbench dev-shelf 流程工作台最小改造

## 1. 改造目标

- 这次想改什么：把 `/home/hyc/projects/codex-workbench` 从“带聊天框的网页工作台”最小改造成“dev-shelf 流程工作台”。
- 为什么要改：实际 AI 交流和执行主要发生在终端，网页应承担 run 进度、等待确认、下一步建议和中间产物浏览，而不是成为主要聊天入口。
- 成功结果：开发者打开网页后，优先看到当前 dev-shelf run 的中文流程状态、待确认事项和产物列表；聊天框被移除或明显弱化；页面不再直接展示内部英文状态。

## 2. 当前项目路径

- 项目根目录：`/home/hyc/projects/codex-workbench`
- 当前版本：当前目录不是 git 仓库，分析基于 2026-04-15 工作区文件快照。
- 暂不改动：本分析确认前不修改任何目标项目代码；第一轮实现时也不应大规模重构 `app/services/adapters*`、`app/services/store.py` 这类旧 session/chat 流程。

## 3. 相关入口文件

- 应用入口：`app/main.py`
  - 创建 FastAPI app。
  - 注册 `app.api.routes.router`。
  - 挂载 `/static`。
  - `/` 返回 `app/static/index.html`。
- API 入口：`app/api/routes.py`
  - 旧 session/chat API：`/api/sessions`、`/api/sessions/{id}`、`/messages`、`/artifact`、`/confirm`、WebSocket。
  - dev-shelf API：`/api/dev-shelf/runs`、`/api/dev-shelf/runs/{run_id}`、`/api/dev-shelf/runs/{run_id}/human-gates/{gate_id}/decision`。
- dev-shelf 读取服务：`app/services/dev_shelf.py`
  - 默认读取 `/home/hyc/projects/dev-shelf/runs`。
  - 可通过 `DEV_SHELF_ROOT` 和 `DEV_SHELF_TOOLS_ROOT` 覆盖。
  - 读取 run-state、latest execution packet、pending human gates。
  - 人工确认会调用 dev-shelf 脚本写回事件并生成下一轮 packet。
- 前端入口：`app/static/index.html`、`app/static/app.js`、`app/static/styles.css`
  - 当前页面同时包含创建会话、当前会话、阶段面板、dev-shelf runs、run 详情、当前产物、聊天区、活动流。
- 测试入口：
  - `tests/test_api.py` 覆盖旧 session 流程。
  - `tests/test_codex_adapter.py` 覆盖 Codex adapter 的旧确认到 spec/todo 流程。
  - `tests/test_dev_shelf_api.py` 覆盖 dev-shelf run 读取和人工确认写回。

## 4. 相关模块

- `app/schemas/dev_shelf.py`
  - 定义 `DevShelfRunSummary`、`DevShelfRunDetail`、`DevShelfArtifact`、`DevShelfExecutionPacket`、`DevShelfHumanGate` 等响应模型。
  - 当前 artifact 只返回 id、title、status、path、produced_by、updated_at，不返回文件内容预览。
- `app/services/dev_shelf.py`
  - 已有可复用能力：run 列表、run 详情、latest packet markdown、pending gate 推断、人工确认写回。
  - 当前安全边界：run_id 和 gate_id 有正则校验，run 目录限定在 `runs_dir` 下；但 artifact path 目前只作为字符串返回，没有读取文件内容。
- `app/static/app.js`
  - 已有可复用能力：加载 run 列表、选择 run、展示 pending human gates、approve/reject 写回、渲染 latest packet markdown。
  - 当前问题：run stage/status、router decision、packet ready、artifact status、gate 元信息多处直接展示内部值。
- `app/services/adapters/*`、`app/services/store.py`、`app/services/workflow.py`
  - 承载旧的“网页会话 + AI 消息 + 当前产物 + 阶段确认”流程。
  - 当前确认后会推进到 spec / execution_todo，不符合 dev-shelf 现有项目改造的完整人工门禁链路。

## 5. 当前行为摘要

### 5.1 页面主流程

- 页面加载后会调用 `/api/dev-shelf/runs`，选择最新 run，并拉取 `/api/dev-shelf/runs/{run_id}`。
- 左侧仍提供“创建会话”表单；创建后走旧 session 流程，启动 adapter，并通过 WebSocket 更新消息、阶段和当前产物。
- 主区域顶部展示 dev-shelf run 详情，但文案仍是 `Run 详情`、`Pending Human Gates`、`Artifacts`、`Latest Execution Packet`。
- 下方仍有 `Current Artifact` 和 `Conversation / 聊天区`，聊天区包含消息列表和发送补充表单。

### 5.2 dev-shelf run 展示

- run 列表显示 `project_name || run_id`，副标题直接拼接 `current_stage · status`。
- run 详情显示 run id、阶段、状态、latest packet target、router decision。
- pending gates 可在浏览器内批准或拒绝；写回后服务端会调用 dev-shelf 脚本并刷新 packet。
- artifact 列表只展示 title/status/path，不支持直接预览 artifact 文件内容。
- latest packet 若存在 markdown，会渲染 markdown；否则展示 JSON。

### 5.3 内部术语暴露点

- `app/static/index.html` 中仍有英文标题：`dev-shelf Runs`、`Run 详情`、`Pending Human Gates`、`Artifacts`、`Latest Execution Packet`、`Current Artifact`、`Conversation`。
- `app/static/app.js` 中直接显示：
  - `detail.status || "unknown"`
  - `detail.current_stage || "-"`
  - `detail.router?.decision_type || "-"`
  - `artifact.status || "missing"`
  - `gate.status || "pending"`
  - `gate.gate_id · required_for_stage · artifact_id`
  - `packet.decision_type`
  - `ready` / `not ready`
  - 空确认文案中的 `router：...，latest packet：...`
- 因此 `completed`、`no_route`、`not ready`、`wait_for_human` 等值会直接出现在用户界面。

## 6. 必须保持不变的行为

- `/api/dev-shelf/runs` 和 `/api/dev-shelf/runs/{run_id}` 的现有读取能力不能被破坏。
- 浏览器中的 dev-shelf 人工确认能力不能回退：approve/reject 后仍应调用 dev-shelf 脚本写入事件，并生成下一轮 packet。
- `DevShelfReadService` 对 run_id/gate_id 的校验和 run 目录约束必须保留。
- latest packet markdown 渲染能力应保留，第一轮可以改文案和展示位置，但不能丢失调试价值。
- 旧 session API 和测试在第一轮不应被删除；如果弱化聊天区，应尽量前端弱化或隐藏，不直接拆后端旧流程。
- 不应在页面直接展示内部英文状态；如果 API 仍返回内部值，前端必须映射为中文展示。

## 7. 可能受影响范围

- 前端页面布局：`app/static/index.html`、`app/static/styles.css`。
- 前端状态渲染：`app/static/app.js`。
- dev-shelf API schema：如要预览 artifact 内容，可能需要扩展 `app/schemas/dev_shelf.py`。
- dev-shelf 读取服务：如要读取 artifact 文件，需要扩展 `app/services/dev_shelf.py`，并明确文件读取边界和大小限制。
- API 测试：`tests/test_dev_shelf_api.py` 需要覆盖新增的 artifact 预览字段或读取限制。
- 旧 session 测试：`tests/test_api.py`、`tests/test_codex_adapter.py` 可能不需要第一轮改动，除非后续决定禁用会话创建或改变旧流程行为。

## 8. 可复用代码或结构

- 直接复用：
  - `/api/dev-shelf/runs` 和 `/api/dev-shelf/runs/{run_id}`。
  - `DevShelfReadService._latest_packet()` 读取 packet markdown 的模式。
  - `DevShelfReadService._pending_human_gates()` 对 artifact draft/in_review 自动推断 gate 的逻辑。
  - `handleDevShelfGateDecision()` 和后端 decision API。
  - 前端 `renderMarkdown()` 的最小 markdown 渲染能力。
- 可沿用测试结构：
  - `tests/test_dev_shelf_api.py` 已经使用临时 dev-shelf root 构造 run-state 和 packet，适合补 artifact 预览测试。
- 可沿用配置：
  - `DEV_SHELF_ROOT`、`DEV_SHELF_TOOLS_ROOT` 环境变量。

## 9. 不建议改动的部分

- 第一轮不建议删除旧 session/chat 后端 API，因为现有测试依赖它，且它可能仍作为兼容入口存在。
- 第一轮不建议重写 adapter 层或引入新的运行时状态机；本次目标是网页工作台最小改造，不是后端 workflow 重构。
- 第一轮不建议引入前端框架或构建链；当前静态 HTML/CSS/JS 已足够完成最小改造。
- 第一轮不建议新增数据库或持久化层；dev-shelf 的真实状态已经在文件系统 run 目录中。
- 第一轮不建议改变 dev-shelf 脚本调用方式；人工确认写回链路已有测试覆盖。

## 10. 风险点

- Artifact 预览风险：artifact path 可能是相对路径或绝对路径。新增读取时必须限定在 dev-shelf root 或 run 目录允许范围内，并设置文本大小上限，避免任意文件读取和超大文件拖垮页面。
- 状态映射风险：stage/status/decision/artifact status 的枚举可能继续扩展。第一轮应有 fallback 中文文案，不能把未知英文值直接透出。
- 旧聊天流程风险：如果仅隐藏聊天区，后端旧 API 仍可用；如果删除旧 API，会破坏现有测试和兼容性。第一轮应以前端弱化为主。
- 布局风险：当前主区域固定四段 grid rows；把 dev-shelf 作为主视图时需要避免内容溢出和小屏排版混乱。
- 术语风险：`packet` 对开发者有调试价值，但用户需求要求内部术语映射成人话。可以展示为“下一步执行建议”或“最新推进建议”，保留必要调试内容但不直接暴露英文状态。
- 测试风险：当前没有前端自动化测试，第一轮主要靠 API 测试和手动浏览器验证。

## 11. 待确认问题

- 聊天区第一轮是否采用“完全移除表单，只保留历史记录折叠区”，还是“整个聊天区从主页面隐藏”。建议第一轮隐藏输入表单，保留只读历史入口以降低后端改动。
- Artifact 预览第一轮是否只支持文本/markdown 文件。建议第一轮只支持 UTF-8 文本，超出大小截断。
- Artifact 文件读取边界是否限定为 dev-shelf root 下文件。建议只允许 dev-shelf root 内的绝对路径，或以 dev-shelf root 为基准解析的相对路径。
- 是否需要在第一轮保留 latest packet 原文。建议保留但改名为“最新推进建议”，并把 ready/decision/target 映射为中文。

## 12. 是否允许进入 spec

可以进入 spec。

旧系统关键入口、相关模块、当前行为和主要兼容性边界已经定位清楚。第一轮改造可以聚焦在静态前端和 dev-shelf 读取服务的小范围扩展，不需要先重构旧 session/chat 后端。进入 spec 时必须继续遵守：`existing_project_analysis` 人工确认前不写 spec；`spec` 确认前不写复用判断或执行待办；`execution_todo` 确认前不修改 `/home/hyc/projects/codex-workbench` 代码。
