# 现有项目分析：codex-workbench 只读监控台与自动刷新最小改造

## 1. 改造目标

本次改造目标是把 `/home/hyc/projects/codex-workbench` 当前的 dev-shelf 流程工作台收口为“只读监控台 + 自动刷新”。

要解决的问题：

- 当前网页已经不再是旧聊天工作台，但仍提供 dev-shelf 人工确认/退回操作入口，会让开发者误以为网页端可以推进流程。
- 单智能体阶段的流程边界已经调整：确认、继续执行、与 coding agent 的交互统一在工作终端完成。
- 当前页面只在初次加载、手动点击刷新、或网页确认写回后局部刷新；终端推进 run 后，网页不会自动更新。

成功结果：

- 网页端只负责查看 dev-shelf run 列表、当前任务进度、待确认项、中间产物、产物预览和最新 execution packet。
- 网页端不再出现 approve / reject / 确认 / 驳回等流程操作入口。
- 页面文案明确提示确认和执行请回到工作终端完成。
- 页面通过 HTTP 轮询自动刷新核心展示数据。

## 2. 当前项目路径

- 项目根目录：`/home/hyc/projects/codex-workbench`
- 当前目录不是 Git 仓库，`git -C /home/hyc/projects/codex-workbench status --short` 返回 `fatal: not a git repository`，无法通过 Git 区分用户改动和历史改动。
- 本次分析只读取项目，不修改 codex-workbench 代码。
- 本轮暂不删除后端旧 session/chat API，也不删除后端 dev-shelf gate decision API；第一轮优先清理前端可见区域和补轮询刷新。

## 3. 相关入口文件

前端入口：

- `/home/hyc/projects/codex-workbench/app/static/index.html`
- `/home/hyc/projects/codex-workbench/app/static/app.js`
- `/home/hyc/projects/codex-workbench/app/static/styles.css`

后端入口：

- `/home/hyc/projects/codex-workbench/app/main.py`
- `/home/hyc/projects/codex-workbench/app/api/routes.py`

dev-shelf 读取服务与 schema：

- `/home/hyc/projects/codex-workbench/app/services/dev_shelf.py`
- `/home/hyc/projects/codex-workbench/app/schemas/dev_shelf.py`

旧 session/chat 兼容接口：

- `/home/hyc/projects/codex-workbench/app/services/store.py`
- `/home/hyc/projects/codex-workbench/app/services/workflow.py`
- `/home/hyc/projects/codex-workbench/app/services/events.py`
- `/home/hyc/projects/codex-workbench/app/schemas/session.py`
- `/home/hyc/projects/codex-workbench/app/services/adapters.py`
- `/home/hyc/projects/codex-workbench/app/services/adapters/*`

测试入口：

- `/home/hyc/projects/codex-workbench/tests/test_dev_shelf_api.py`
- `/home/hyc/projects/codex-workbench/tests/test_api.py`
- `/home/hyc/projects/codex-workbench/tests/test_codex_adapter.py`

## 4. 相关模块

### 4.1 当前页面结构

`index.html` 当前只保留 dev-shelf 工作台可见区域：

- 侧栏品牌说明和任务列表。
- 当前任务进度：任务 ID、阶段、状态、下一步建议。
- 等待确认区域。
- 中间产物列表。
- 产物预览。
- 最新推进建议。

旧会话入口、当前会话、阶段面板、旧会话产物、历史记录、活动流等旧 UI 已经从 HTML 中清理。

### 4.2 当前前端行为

`app/static/app.js` 当前只维护 `state.devShelf`，主要行为是：

- 页面加载时绑定刷新按钮，然后调用 `loadDevShelfRuns()`。
- `loadDevShelfRuns()` 请求 `GET /api/dev-shelf/runs`，自动选中第一个 run，并继续请求详情。
- `loadDevShelfRunDetail(runId)` 请求 `GET /api/dev-shelf/runs/{run_id}`，更新当前详情和选中 artifact。
- `selectDevShelfRun(runId)` 支持切换 run。
- `renderDevShelfHumanGates(detail)` 会渲染 pending human gate。
- `renderDevShelfArtifacts()` 支持选择中间产物。
- `renderSelectedArtifactPreview()` 根据接口返回的 `content` / `content_error` 展示预览。
- `renderDevShelfPacket()` 根据 latest packet 构建中文摘要。

当前前端仍存在与只读目标冲突的逻辑：

- `state.devShelf.decisionError` 和 `state.devShelf.decisionBusy` 专门用于网页确认写回状态。
- `handleDevShelfGateDecision()` 会调用 `POST /api/dev-shelf/runs/{run_id}/human-gates/{gate_id}/decision`。
- `renderDevShelfHumanGates()` 会渲染备注输入框、`确认通过` 按钮和 `退回修改` 按钮。
- 等待确认文案包含“确认后可继续到”和“需要人工确认后继续”，容易表达成网页确认后继续。

当前前端没有轮询自动刷新：

- 启动时只调用一次 `loadDevShelfRuns()`。
- 后续只有手动点击刷新按钮或网页确认写回后才刷新数据。
- 未发现 `setInterval`、`visibilitychange`、轮询定时器或请求取消逻辑。

### 4.3 当前后端行为

`app/api/routes.py` 当前提供：

- `GET /api/dev-shelf/runs`：读取 run 列表。
- `GET /api/dev-shelf/runs/{run_id}`：读取单个 run 详情。
- `POST /api/dev-shelf/runs/{run_id}/human-gates/{gate_id}/decision`：网页端写回 dev-shelf 人工确认/退回。
- `/api/sessions*` 和 `/ws/sessions/{session_id}` 旧 session/chat 兼容接口。

`app/services/dev_shelf.py` 当前负责：

- 从 `DEV_SHELF_ROOT` 或默认 `/home/hyc/projects/dev-shelf` 读取 run。
- 列出 `runs/*/run-state.json` 并按更新时间排序。
- 读取当前 run 的 artifacts、pending human gates、router 摘要和最新 execution packet。
- 预览 artifact 内容。
- 写回 human gate decision，并调用 dev-shelf 脚本生成 event 和下一轮 packet。

## 5. 当前行为摘要

页面主流程：

1. 浏览器打开 `/`。
2. 静态页面加载 `/static/app.js`。
3. JS 请求 run 列表。
4. 如果有 run，自动选择第一个 run。
5. JS 请求当前 run 详情。
6. 页面渲染任务进度、等待确认、中间产物、产物预览和最新推进建议。
7. 用户可以手动点击“刷新”重新读取 run 列表和当前 run 详情。

等待确认分支：

1. 后端根据 run-state 和 artifact 状态返回 pending human gates。
2. 前端将 pending gates 渲染为卡片。
3. 当前实现会显示备注输入框、确认通过按钮、退回修改按钮。
4. 点击按钮会调用后端 decision API。
5. 后端调用 dev-shelf 脚本写入事件、更新 run-state、生成下一轮 packet。

artifact 预览分支：

1. 后端读取 artifact 的 `path`。
2. 相对路径按 dev-shelf root 解析，绝对路径也必须位于 dev-shelf root 内。
3. 只读取普通文件。
4. 读取上限为 64KiB。
5. UTF-8 文本可预览，非 UTF-8 返回不支持预览。
6. `.md` / `.markdown` 标记为 markdown，`.json` 标记为 json，其余按 text。

latest packet 分支：

1. 后端扫描 `runs/<run_id>/packets/*-execution-packet.json`。
2. 选择序号最大的 JSON 作为 latest packet。
3. 如果同名 `.md` 存在，也一起返回。
4. 前端根据 decision、ready、target、reason、pending gates、stage 生成中文摘要。

## 6. 必须保持不变的行为

本轮必须保持：

- 页面能列出 dev-shelf run。
- 页面能选择 run。
- 页面能展示当前 run 的阶段、状态、下一步建议。
- 页面能展示 pending human gates，但只能展示，不能在网页操作。
- 页面能展示 artifact 列表。
- 页面能预览 artifact 内容。
- 页面能展示 latest execution packet。
- 用户可见状态继续使用中文映射，不直接暴露 `completed`、`no_route`、`not ready` 等内部英文状态。
- artifact 预览路径边界不能回退，不能读取 dev-shelf root 外的文件。
- artifact 预览大小限制不能回退，目前限制为 64KiB。
- 后端旧 session/chat API 暂不删除。
- 第一轮不做 WebSocket，不做网页驱动终端 agent，不引入数据库。

本轮目标要求改变：

- 网页端不再提供 dev-shelf gate approve/reject 操作。
- 网页端不再展示“网页确认后继续执行”一类暗示性文案。
- README 中“browser is a read and confirmation surface”这类描述需要调整为只读监控台定位。

## 7. 可能受影响范围

高概率受影响：

- `app/static/index.html`
  - 标题、副标题和等待确认区域文案需要表达只读定位。
  - 可能增加自动刷新状态文案。
- `app/static/app.js`
  - 移除或停用 `handleDevShelfGateDecision()`。
  - 移除 `decisionBusy` / `decisionError` 相关状态或让其不再参与渲染。
  - 修改 `renderDevShelfHumanGates()`，只显示待确认项和“请回到工作终端确认和执行”的提示。
  - 增加轮询定时器，定时刷新 run 列表和当前 run 详情。
  - 自动刷新时保留当前选中的 run 和 artifact。
  - 避免刷新失败时清空当前页面。
- `app/static/styles.css`
  - 删除或保留但不再使用 gate action / textarea 样式。
  - 可能增加只读提示和自动刷新状态样式。
- `README.md`
  - MVP scope 需要从“read and confirmation surface”调整为只读监控台。

中概率受影响：

- `tests/test_dev_shelf_api.py`
  - 当前测试覆盖网页 gate decision API；本轮若后端 API 暂不删除，则这些测试可以保留。
  - 建议新增后端只读读取能力回归不变的测试，或者至少保留现有读取、预览、安全边界测试。
- 静态页面测试
  - 当前项目没有前端自动化测试。可以用 `rg` 静态检查确认前端可见文案不再出现 `确认通过`、`退回修改`、`approve`、`reject`、decision API 调用。

低概率受影响：

- `app/api/routes.py`
  - 本轮不要求删除 decision API。
  - 如果后续决定后端也只读化，再单独处理。
- `app/services/dev_shelf.py`
  - 当前读取、预览、latest packet 能力可复用。
  - 第一轮自动刷新可以通过现有 GET API 完成，不必改后端。
- `app/schemas/dev_shelf.py`
  - 现有响应结构已覆盖前端需要的数据。

不应受影响：

- 旧 session/chat 后端兼容 API。
- WebSocket 旧 session 通道。
- 旧 workflow/store/adapter 测试。

## 8. 可复用代码或结构

可以直接复用：

- `GET /api/dev-shelf/runs` 作为 run 列表轮询来源。
- `GET /api/dev-shelf/runs/{run_id}` 作为当前 run 状态、待确认项、artifact、预览内容、latest packet 的轮询来源。
- `DevShelfReadService.list_runs()` 和 `DevShelfReadService.get_run()`。
- `DevShelfRunDetail` 当前响应结构。
- 现有中文 label 映射：
  - `devShelfStageLabels`
  - `runStatusLabels`
  - `decisionLabels`
  - `artifactStatusLabels`
  - `artifactLabels`
  - `targetLabels`
- 现有 artifact 选择逻辑 `ensureSelectedArtifact()`。
- 现有 markdown 渲染和 HTML escape 逻辑。
- 现有手动刷新按钮逻辑，可作为轮询刷新函数的基础。

可以沿用的测试结构：

- `tests/test_dev_shelf_api.py` 中的 fake dev-shelf root 和 run-state 构造方式。
- artifact root 边界测试。
- artifact 大小截断测试。
- latest packet 测试。

## 9. 不建议改动的部分

本轮不建议改动：

- 后端旧 session/chat API：需求明确第一轮不删除。
- `/ws/sessions/{session_id}`：属于旧 session 兼容能力，网页当前不使用，不应在本轮清理。
- `workflow.py`、`store.py`、`events.py`、`adapters/*`：本轮目标是 dev-shelf 页面收口和刷新，不需要触碰旧流程内核。
- `DevShelfReadService._resolve_artifact_path()` 和 `ARTIFACT_PREVIEW_LIMIT`：当前安全边界清楚，已有测试保护，不应回退。
- 后端整体架构：现有 GET API 足够支撑轮询版自动刷新。
- dev-shelf run-state / packet 数据格式：本轮只消费，不修改格式。

## 10. 风险点

- 如果只改文案但保留按钮和 `handleDevShelfGateDecision()`，网页仍实际可以推进流程，不满足只读定位。
- 如果删除后端 decision API，会导致现有测试失败并扩大本轮范围；第一轮不建议删除。
- 如果轮询直接调用现有 `loadDevShelfRuns()` 并每次设置 `loading=true`，可能造成按钮状态、空态和列表重绘闪烁。
- 如果轮询时当前 run 已不存在，需要定义前端降级：清空详情并选择列表第一项，或显示任务已不可用。
- 如果轮询时当前 artifact 仍存在，应保持选中；如果已不存在，再自动选择可预览或待确认 artifact。
- 如果轮询失败，不应清空当前已展示数据，只应显示轻量错误或等待下次轮询。
- 如果 latest packet 和 run detail 分别刷新，可能出现短暂不一致；第一轮建议仍以单次 run detail 响应为准。
- 如果前端文案仍显示“确认后可继续到”“需要人工确认后继续”“确认备注”“确认通过”“退回修改”，会继续误导开发者。
- 当前没有浏览器端自动化测试，UI 文案和按钮移除需要通过静态检查和手动页面验证补足。

## 11. 待确认问题

当前不阻塞 spec 的问题：

- 轮询间隔取值：建议第一轮使用 5 秒左右，兼顾及时性和请求量。
- 自动刷新失败是否显示显眼错误：建议第一轮不打断页面，只在刷新状态或当前区域轻量提示。
- 手动刷新按钮是否保留：建议保留，作为轮询之外的显式刷新入口。
- 后端 decision API 是否最终删除：本轮暂不删除，后续如要彻底只读化可单独立项。

已确认或从代码事实得出的边界：

- 当前前端没有旧 session/chat 可见 UI。
- 当前前端仍有网页确认/退回操作入口。
- 当前后端 artifact 预览已有 dev-shelf root 边界和 64KiB 限制。
- 当前 run 列表和 run 详情 GET API 已足够支撑轮询刷新。

## 12. 是否允许进入 spec

可以进入 spec。

理由：

- 旧系统关键路径已读懂：静态页面、dev-shelf GET API、gate decision API、artifact 预览和 latest packet 读取链路已经明确。
- 必须保持的行为已列出：run 浏览、进度展示、待确认项展示、artifact 列表与预览、latest packet、中文状态映射、预览安全边界。
- 改造风险主要集中在前端按钮/文案清理和轮询刷新，不需要后端架构调整。
- 待确认问题不阻塞方案设计，可以在 spec 中给出第一轮保守取值。
