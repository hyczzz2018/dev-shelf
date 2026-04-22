# 执行待办：codex-workbench 只读监控台与自动刷新最小改造

## 1. 本轮执行目标

本轮开发准备交付：

- codex-workbench 页面收口为 dev-shelf 只读监控台。
- 网页端不再展示或调用人工确认/退回操作。
- 页面通过 5 秒 HTTP 轮询自动刷新 run 列表、当前 run 详情、待确认项、中间产物、当前预览内容和最新 execution packet。
- 保留现有 run 浏览、artifact 预览、latest packet 展示、旧 session/chat 后端兼容接口。

## 2. 前置条件

已满足：

- 需求确认清单已确认。
- 现有项目分析已确认。
- spec 已确认。
- 复用判断已确认。
- 本轮不做 WebSocket、不做后端重构、不删除后端旧 API、不删除后端 gate decision API。

实现前仍需确认：

- 执行待办通过后，才允许修改 `/home/hyc/projects/codex-workbench` 代码。

## 3. 待办分组

### 3.1 后端接口 / 服务层

- [ ] 保持 dev-shelf GET API 不变
  依赖：无
  完成标准：`GET /api/dev-shelf/runs` 和 `GET /api/dev-shelf/runs/{run_id}` 响应结构不变，现有读取测试继续通过。

- [ ] 保持 artifact 预览安全边界不变
  依赖：现有 `DevShelfReadService`
  完成标准：dev-shelf root 外路径仍拒绝预览，超过 64KiB 的 artifact 仍截断，非 UTF-8 仍返回不可预览错误。

- [ ] 后端 decision API 暂不删除
  依赖：需求边界
  完成标准：`POST /api/dev-shelf/runs/{run_id}/human-gates/{gate_id}/decision` 后端接口和既有测试暂不因本轮前端只读化而删除。

### 3.2 前端页面 / 只读化

- [ ] 调整页面定位文案
  依赖：spec
  完成标准：页面说明明确表达“只读监控台”，并提示“确认和执行请回到工作终端完成”。

- [ ] 移除网页确认/退回操作渲染
  依赖：现有 `renderDevShelfHumanGates()`
  完成标准：等待确认区域不再出现备注输入框、`确认通过`、`退回修改`、`写入中` 等网页操作入口。

- [ ] 移除前端 gate decision 调用链
  依赖：现有 `app/static/app.js`
  完成标准：前端不再调用 `/human-gates/{gate_id}/decision`，不再保留 `handleDevShelfGateDecision()`、`decisionBusy`、`decisionError` 等只服务网页确认写回的状态。

- [ ] 调整等待确认文案
  依赖：只读化渲染
  完成标准：pending gate 卡片只展示标题、状态、关联阶段或产物，并显示“请回到工作终端完成确认和继续执行。”不出现暗示网页可推进流程的表达。

### 3.3 前端自动刷新

- [ ] 增加自动刷新状态
  依赖：`index.html` 和 `state.devShelf`
  完成标准：页面能展示自动刷新状态或上次刷新时间，不干扰任务列表和当前进度布局。

- [ ] 增加静默刷新函数
  依赖：现有 `loadDevShelfRuns()` 和 `loadDevShelfRunDetail()`
  完成标准：新增或改造统一刷新逻辑，支持手动刷新和 silent 轮询；silent 失败时不清空当前已展示数据。

- [ ] 启动 5 秒轮询
  依赖：静默刷新函数
  完成标准：页面加载后每 5 秒自动刷新一次；如果上一轮未结束，本轮跳过；不使用 WebSocket/SSE。

- [ ] 保持当前选中 run
  依赖：轮询刷新
  完成标准：自动刷新后当前 run 仍存在时保持选中；当前 run 不存在时选中列表第一项或显示空态。

- [ ] 保持当前选中 artifact
  依赖：轮询刷新
  完成标准：当前 artifact 仍存在时保持选中；不存在时按待确认、可预览、第一项的顺序重新选择。

- [ ] 刷新 latest packet 和预览内容
  依赖：当前 run 详情刷新
  完成标准：终端产生新 packet 或 artifact 内容变化后，页面下一轮轮询能更新“最新推进建议”和当前预览内容。

### 3.4 文档 / 说明

- [ ] 更新 README 页面定位
  依赖：前端只读化决策
  完成标准：README 不再描述浏览器是 confirmation surface，改为只读监控台；保留运行方式和 MVP 范围说明。

### 3.5 验证

- [ ] 运行后端测试
  依赖：代码修改完成
  完成标准：`pytest` 或项目现有测试命令通过；至少 `tests/test_dev_shelf_api.py` 通过。

- [ ] 静态检查前端确认入口已移除
  依赖：前端只读化完成
  完成标准：`app/static/app.js` 和 `app/static/index.html` 中不再出现用户可见的 `确认通过`、`退回修改`、`写入中`，且不再调用 `/human-gates/` decision API。

- [ ] 手工页面验证
  依赖：服务可启动
  完成标准：打开页面后能查看 run 列表、当前任务进度、待确认项、中间产物、产物预览、最新 packet；等待确认项无网页操作按钮；自动刷新不造成明显闪烁。

## 4. 执行顺序建议

1. 先做前端只读化，删除确认/退回按钮和调用链。
2. 再补轮询自动刷新和刷新状态展示。
3. 调整 README。
4. 运行后端测试和静态检查。
5. 启动服务做页面人工验收。

## 5. 不应写进本轮实现的内容

- 不删除后端 decision API。
- 不删除旧 session/chat API。
- 不引入 WebSocket/SSE。
- 不做网页驱动终端 agent。
- 不引入数据库。
- 不恢复旧聊天框或旧会话工作流。
- 不改 dev-shelf run-state / packet / artifact 数据结构。

## 6. 最终产物

实现完成后应得到：

- 修改后的 `app/static/index.html`。
- 修改后的 `app/static/app.js`。
- 视样式需要修改的 `app/static/styles.css`。
- 修改后的 `README.md`。
- 通过的测试或明确记录无法运行的原因。
- 页面人工验证结果。
