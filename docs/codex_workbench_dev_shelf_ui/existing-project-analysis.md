# 现有项目分析：codex-workbench dev-shelf 最小 Web 界面

## 1. 改造目标

- 在 `/home/hyc/projects/codex-workbench` 中增加 dev-shelf 只读视图。
- 打开现有 workbench 后，可以看到 dev-shelf run 列表。
- 点击某个 run 后，可以看到 `run-state.json` 中的当前阶段、状态、artifact 列表，以及最新 execution packet。
- 第一轮只做最小真实改造，不做完整产品。

## 2. 当前项目路径

- 项目根目录：`/home/hyc/projects/codex-workbench`
- dev-shelf 数据源：`/home/hyc/projects/dev-shelf`
- 当前项目没有 `.git` 目录，本次以本地文件现状为基准。
- 不应删除或重写原有 session、artifact、confirm、websocket 流程。

## 3. 相关入口文件

- 后端应用入口：`app/main.py`
- 后端 API 路由：`app/api/routes.py`
- 会话 schema：`app/schemas/session.py`
- 通用枚举与事件 schema：`app/schemas/common.py`
- 内存状态：`app/services/store.py`
- 工作流服务：`app/services/workflow.py`
- 静态页面：`app/static/index.html`
- 前端逻辑：`app/static/app.js`
- 前端样式：`app/static/styles.css`
- 现有测试：`tests/test_api.py`、`tests/test_codex_adapter.py`

## 4. 相关模块

- 直接承载当前 UI 的模块是 `app/static/index.html`、`app/static/app.js`、`app/static/styles.css`。
- 直接承载 API 的模块是 `app/api/routes.py`。
- 适合新增一个只读 dev-shelf 文件服务模块，避免把文件扫描逻辑塞进现有 session store。
- 适合新增 dev-shelf 响应 schema，避免复用 session schema 造成概念混淆。

## 5. 当前行为摘要

- `/` 返回静态 HTML。
- `/static/*` 提供 CSS 和 JS。
- `/api/sessions` 创建内存 session，并通过 mock/codex adapter 推进需求确认流程。
- `/api/sessions/{id}`、`/messages`、`/artifact`、`/confirm` 支撑旧的 session 工作台。
- `/ws/sessions/{id}` 推送 session 事件。
- 原有流程完全基于内存，不接数据库。

## 6. 必须保持不变的行为

- 保留 `/`、`/health`、`/api/sessions*`、`/ws/sessions/{session_id}` 行为。
- 不改变原有 `SessionCreate`、`SessionRead`、`ConfirmRequest` 等 schema。
- 不删除原有前端创建会话、阶段面板、当前产物、聊天区和活动流。
- 第一轮 dev-shelf 视图只读，不写 `run-state.json`、events、packets 或 artifacts。
- 不接数据库，不自动调用 AI。

## 7. 可能受影响范围

- `app/api/routes.py` 需要挂新增只读 API。
- `app/static/index.html` 需要增加 dev-shelf 面板。
- `app/static/app.js` 需要加载 run 列表和详情。
- `app/static/styles.css` 需要补少量样式，避免破坏现有布局。
- 测试需要覆盖新增只读 API，并确保原有 session 流程不回归。

## 8. 可复用代码或结构

- 复用 FastAPI `APIRouter`。
- 复用 Pydantic `APIModel`。
- 复用现有静态页面结构、`section-block`、`badge`、`artifact-content`、`renderMarkdown`。
- dev-shelf 数据源可以直接读取本地文件系统中的 `runs/<run_id>/run-state.json` 和 `packets/*-execution-packet.*`。

## 9. 不建议改动的部分

- 不改 session store 和 workflow 状态机。
- 不改 adapter/codex runner。
- 不改 websocket 机制。
- 不做 dev-shelf 写回、确认或事件应用。
- 不做跨 run 聚合数据库或持久化缓存。

## 10. 风险点

- 路径读取需要限制在 dev-shelf 根目录内，避免任意路径读取。
- run 目录或 packet 文件缺失时，API 应降级返回空列表或 `null`，不要让整个页面崩掉。
- 前端应保持现有 workbench 可用，不把主界面替换成 dev-shelf 专用页面。
- 当前项目没有 git，改动不可依赖 git diff 回滚。

## 11. 待确认问题

- dev-shelf 根路径是否未来需要从环境变量切换：本轮先支持 `DEV_SHELF_ROOT`，默认 `/home/hyc/projects/dev-shelf`。
- 是否需要展示 packet markdown 还是 JSON：本轮两者都返回，前端优先展示 markdown，没有 markdown 时展示 JSON。
- 是否需要展示 artifact 文件内容：本轮只展示 artifact 列表和 path，不读取 artifact 内容。

## 12. 是否允许进入 spec

可以进入 spec：旧系统关键路径已读懂，必须保持不变的行为已列出。本轮改造可以作为独立只读 API 与 UI 区块接入，风险可控。
