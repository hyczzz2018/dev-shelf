# Spec：codex-workbench 只读监控台与自动刷新最小改造

## 1. 项目目标

本轮改造解决的问题是：`/home/hyc/projects/codex-workbench` 当前页面仍提供网页端人工确认/退回入口，和“确认、继续执行统一在终端完成”的单智能体阶段边界不一致；同时页面缺少自动刷新，终端推进 dev-shelf run 后需要手动刷新浏览器才能看到最新状态。

面向用户：

- 使用 codex-workbench 查看 dev-shelf run 状态的开发人员。
- 在终端中推进 dev-shelf 流程，同时需要网页查看进度、中间产物和最新 packet 的开发人员。

目标结果：

- 页面明确成为 dev-shelf 只读监控台。
- 页面不再提供 approve / reject / 确认 / 驳回等流程推进入口。
- 等待确认项仍展示，但文案提示开发者回到工作终端完成确认和执行。
- 页面定时刷新 run 列表、当前 run 详情、待确认项、中间产物、当前预览内容和最新 execution packet。

## 2. 任务范围

### 2.1 本期要做什么

- 调整页面定位文案，明确“只读监控台”和“确认、执行请回到工作终端完成”。
- 移除或隐藏网页端人工确认操作入口：
  - 备注输入框。
  - `确认通过` 按钮。
  - `退回修改` 按钮。
  - 前端 `handleDevShelfGateDecision()` 调用链。
- 修改等待确认区域：
  - 展示 gate 标题、状态、目标阶段或关联产物。
  - 展示只读提示，不提供网页操作。
- 增加最小可用轮询自动刷新：
  - 页面启动后定时刷新。
  - 手动选择 run 后保持选中 run。
  - 当前选中 artifact 存在时保持选中。
  - 当前选中 artifact 内容变化时，预览区随详情刷新更新。
  - latest execution packet 变化时，最新推进建议随详情刷新更新。
- 保留手动刷新按钮，作为轮询之外的显式刷新入口。
- 更新 README 中对页面职责的描述。
- 补充轻量测试或静态检查，验证前端不再暴露确认/退回操作入口，后端读取和预览能力不回退。

### 2.2 本期明确不做什么

- 不做 WebSocket。
- 不做 SSE。
- 不做网页驱动终端 agent。
- 不做网页 approve/reject。
- 不引入数据库。
- 不重构后端整体架构。
- 不恢复旧聊天框。
- 不重新引入旧会话工作流。
- 不删除后端旧 session/chat API。
- 不删除后端 dev-shelf gate decision API；本轮只保证前端可见区域和前端调用链只读化。
- 不做多标签页同步。
- 不做复杂 diff 协议或增量同步。

## 3. 技术形态

### 3.1 前端

继续使用当前静态 HTML/CSS/JavaScript。

主要改造文件：

- `app/static/index.html`
- `app/static/app.js`
- `app/static/styles.css`
- `README.md`

自动刷新采用浏览器端 `setInterval` 轮询现有 HTTP GET API。第一轮建议间隔为 5 秒。

### 3.2 后端

第一轮不新增后端接口，不改变响应结构。

继续复用：

- `GET /api/dev-shelf/runs`
- `GET /api/dev-shelf/runs/{run_id}`

暂时保留但前端不再调用：

- `POST /api/dev-shelf/runs/{run_id}/human-gates/{gate_id}/decision`

### 3.3 存储

不新增存储。继续从 dev-shelf 文件系统读取：

- `runs/*/run-state.json`
- `runs/<run_id>/packets/*-execution-packet.json`
- artifact 指向的 dev-shelf root 内文本文件

### 3.4 LLM 集成方式

本轮页面运行时不集成 LLM。AI 交流、确认、执行仍发生在终端里的 coding agent。

### 3.5 文件处理方式

继续复用当前后端 artifact 预览逻辑：

- 只允许预览 dev-shelf root 内文件。
- 单个 artifact 最多读取 64KiB。
- 只支持 UTF-8 文本预览。
- `.md` / `.markdown` 按 markdown 展示，`.json` 和其他文本按代码块展示。

## 4. 业务边界

### 4.1 模型负责什么

本轮不涉及模型运行时判断。

### 4.2 模型不负责什么

以下内容必须由程序规则保证：

- 页面不渲染网页确认/退回操作。
- 前端不调用 dev-shelf gate decision API。
- run 列表和 run 详情定时刷新。
- 刷新失败不清空当前已展示数据。
- 当前选中 run 和 artifact 在刷新后尽量保持。
- 用户可见状态使用中文标签。
- artifact 路径边界和大小限制由后端保证。

## 5. 页面或流程形态

### 5.1 页面结构

页面保持当前 dev-shelf 工作台结构：

```text
app-shell
  panel-sidebar
    brand-block
      只读监控台定位文案
    section-block: 任务列表
      refresh-runs-button
      auto-refresh-status
      dev-shelf-run-list
  panel-main
    section-block dev-shelf-block
      当前任务进度
      等待确认
      dev-shelf-grid
        中间产物
        产物预览
        最新 execution packet 摘要
```

### 5.2 等待确认展示

当存在 pending human gates：

- 显示 gate 标题。
- 显示状态 badge，例如“待确认”。
- 显示目标阶段，例如“确认后终端将继续到：复用判断”。
- 显示提示：`请回到工作终端完成确认和继续执行。`

不得显示：

- 备注输入框。
- `确认通过`。
- `退回修改`。
- `写入中`。
- 任何暗示网页能推进流程的按钮或控件。

### 5.3 自动刷新流程

页面加载后：

1. 执行一次 `loadDevShelfRuns()`。
2. 启动轮询定时器。
3. 每 5 秒执行一次自动刷新。

自动刷新每轮：

1. 请求 `GET /api/dev-shelf/runs`。
2. 更新 run 列表摘要。
3. 如果当前选中 run 仍存在，请求 `GET /api/dev-shelf/runs/{selectedRunId}`。
4. 如果当前选中 run 不存在：
   - 如果列表里还有 run，自动选中第一项。
   - 如果列表为空，清空详情并显示空态。
5. 刷新完成后重渲染页面。

刷新保护：

- 如果上一轮自动刷新尚未结束，本轮跳过。
- 自动刷新失败时保留当前已展示数据，并显示轻量错误或等待下一轮恢复。
- 手动刷新按钮仍可触发完整刷新。
- 用户手动点击 run 或 artifact 时，不应被下一轮刷新重置，除非该 run 或 artifact 已不存在。

## 6. 数据结构

### 6.1 前端状态

保留并精简当前 `state.devShelf`：

```js
const state = {
  devShelf: {
    runs: [],
    selectedRunId: null,
    detail: null,
    loading: false,
    error: null,
    selectedArtifactId: null,
    polling: false,
    autoRefreshInFlight: false,
    lastRefreshedAt: null,
  },
};
```

删除或停止使用：

- `decisionError`
- `decisionBusy`

### 6.2 后端数据结构

不改后端 schema。

继续使用：

- `DevShelfRunList`
- `DevShelfRunDetail`
- `DevShelfRunSummary`
- `DevShelfArtifact`
- `DevShelfHumanGate`
- `DevShelfExecutionPacket`

## 7. API 设计

### 7.1 GET /api/dev-shelf/runs

用途：读取 dev-shelf run 列表，供任务列表和自动刷新摘要使用。

输入：无。

成功响应：`DevShelfRunList`。

失败场景：

- dev-shelf runs 目录不存在时返回空列表。
- 单个 run-state 读取失败时跳过该 run。

本轮不改该接口。

### 7.2 GET /api/dev-shelf/runs/{run_id}

用途：读取当前 run 详情，供当前任务进度、待确认项、中间产物、预览内容和 latest packet 使用。

输入：

- `run_id`：必须匹配现有后端 run id 校验规则。

成功响应：`DevShelfRunDetail`。

失败场景：

- run id 不合法或 run 不存在，返回 404。
- artifact 不可预览时在 artifact item 中返回 `content_error`，不让整体请求失败。

本轮不改该接口。

### 7.3 POST /api/dev-shelf/runs/{run_id}/human-gates/{gate_id}/decision

用途：历史上供网页写回人工确认/退回。

本轮策略：

- 后端接口暂时保留。
- 前端页面不再调用。
- README 不再把浏览器描述为 confirmation surface。

后续如果要彻底删除，需要单独评估测试和兼容影响。

## 8. 校验规则

### 8.1 程序侧基础校验

前端：

- 自动刷新期间不得重复发起并发轮询。
- 当前 run 不存在时必须降级为空态或选中第一项。
- 当前 artifact 不存在时必须重新选择可预览或待确认 artifact。
- 自动刷新失败不得清空已有详情。
- 用户可见文案不得出现网页端操作入口。

后端：

- run id 继续校验。
- artifact path 必须限制在 dev-shelf root 内。
- artifact preview 继续限制 64KiB。
- 非 UTF-8 文件继续返回不可预览错误。

### 8.2 模型侧语义判断

无。

## 9. 模型输出结构

无运行时模型输出。

## 10. Prompt 约束

无运行时 prompt。

## 11. 服务层设计

本轮不新增后端服务。

继续复用：

- `DevShelfReadService.list_runs()`
- `DevShelfReadService.get_run()`
- `DevShelfReadService._preview_artifact_content()`
- `DevShelfReadService._latest_packet()`

前端新增或调整函数建议：

- `startDevShelfAutoRefresh()`
  - 页面初始化后启动定时器。
- `refreshDevShelfSnapshot({ silent })`
  - 统一读取 run 列表和当前 run 详情。
  - `silent=true` 时不进入全局 loading 空态，避免轮询闪烁。
- `loadDevShelfRuns(options)`
  - 可保留当前函数名，但支持静默刷新。
- `renderAutoRefreshStatus()`
  - 展示“自动刷新中”或“上次更新 HH:mm:ss”。
- 删除或停用 `handleDevShelfGateDecision()`。

## 12. 项目结构

最终仍保持当前目录结构：

```text
/home/hyc/projects/codex-workbench
  app/
    api/
      routes.py
    schemas/
      dev_shelf.py
      session.py
    services/
      dev_shelf.py
      ...
    static/
      index.html
      app.js
      styles.css
  tests/
    test_dev_shelf_api.py
    test_api.py
    test_codex_adapter.py
  README.md
```

## 13. 开发顺序

1. 前端只读化：
   - 修改 `index.html` 定位文案。
   - 增加自动刷新状态展示节点。
   - 修改 `app.js`，移除网页确认操作渲染和调用链。
   - 修改等待确认区域文案。
2. 自动刷新：
   - 增加 5 秒轮询。
   - 轮询复用现有 GET API。
   - 刷新时保持选中 run 和 artifact。
   - 刷新失败时保留当前数据。
3. 样式调整：
   - 为只读提示和自动刷新状态补充样式。
   - 清理或停用不再使用的 gate action 样式。
4. 文档更新：
   - 更新 README 页面定位。
5. 验证：
   - 运行后端测试。
   - 静态检查前端不再包含 `确认通过`、`退回修改` 和 decision API 调用。
   - 如服务可启动，手动打开页面验证 run 列表、详情、artifact 预览和自动刷新。

## 14. 风险与待确认项

风险：

- 如果只隐藏按钮但保留调用链，后续改动可能误把网页推进能力重新暴露；建议同时移除前端调用函数和相关状态。
- 如果轮询复用现有 loading 状态，页面可能每 5 秒闪烁；自动刷新应使用静默刷新。
- 如果自动刷新时重置 selectedArtifactId，会打断阅读；需要只在 artifact 不存在时重新选择。
- 后端 decision API 暂留，意味着彻底只读化只在前端层完成；这是本轮有意边界。
- 当前没有浏览器端自动化测试，UI 验收需要结合静态检查和人工页面验证。

待确认项：

- 轮询间隔是否接受 5 秒。当前建议：接受。
- 手动刷新按钮是否保留。当前建议：保留。
- 后端 decision API 是否本轮保留。当前建议：保留，只移除前端入口和调用链。

结论：

本 spec 可以进入复用判断。进入实现前仍需先确认 spec、复用判断和执行待办。
