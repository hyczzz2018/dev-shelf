# Spec：codex-workbench dev-shelf 流程工作台最小改造

## 1. 项目目标

- 解决的问题：`codex-workbench` 当前页面仍以“网页会话 + 聊天补充 + 当前产物”为主要体验，不能稳定表达 dev-shelf run 的真实推进状态。
- 面向用户：使用 dev-shelf 和终端 AI agent 推进开发任务的开发者。
- 最终结果：网页首页优先展示 dev-shelf run 进度、等待确认事项、下一步建议和中间产物浏览；聊天入口被弱化为只读历史或兼容入口；内部英文状态不直接出现在用户界面。

## 2. 任务范围

### 2.1 本期要做

- 调整静态页面文案和布局，让 dev-shelf run 成为主视图。
- 弱化旧聊天区：第一轮不再显示发送补充表单，保留只读历史记录区域或兼容展示。
- 增强 run 进度展示：
  - 当前阶段
  - 当前状态
  - 等待确认事项
  - 下一步建议
  - 最新推进建议
- 支持 artifact 文本预览：
  - 在 run 详情响应中带出可预览文本。
  - 前端点击或选择 artifact 后在页面内展示内容。
- 建立前端中文映射：
  - stage
  - run status
  - router decision
  - packet ready 状态
  - artifact status
  - human gate status
  - 常见 manifest target / artifact id
- 补充后端测试，覆盖 artifact 预览和安全边界。

### 2.2 本期不做

- 不删除旧 session/chat API。
- 不重构 `app/services/adapters*`、`app/services/workflow.py`、`app/services/store.py`。
- 不新增数据库。
- 不引入前端构建链或框架。
- 不实现完整多用户、权限、历史对比、run 搜索过滤。
- 不由网页发起 AI 对话或代码执行。

## 3. 技术形态

- 前端：继续使用 `app/static/index.html`、`app/static/app.js`、`app/static/styles.css`。
- 后端：继续使用 FastAPI，扩展现有 dev-shelf 读取服务和响应模型。
- 存储：继续读取 dev-shelf 文件系统 run 目录，不新增持久化。
- LLM 集成方式：本期网页侧不调用模型；终端 AI agent 继续负责交流和执行。
- 文件处理方式：后端只读取 dev-shelf root 内的文本 artifact，并设置大小限制和错误兜底。

## 4. 业务边界

### 4.1 模型负责什么

- 本期网页不调用模型。
- 需求、spec、复用判断和执行待办仍由终端 AI agent 按 dev-shelf 流程产出。

### 4.2 模型不负责什么

- 页面状态中文展示。
- run 状态判断。
- artifact 文件路径校验。
- artifact 内容读取与截断。
- pending gate 的 approve/reject 写回。
- 页面布局和交互。

这些都必须由程序规则完成。

## 5. 页面或流程形态

### 5.1 页面结构

- 左侧：
  - 品牌区改为 `dev-shelf 流程工作台`。
  - run 列表为主要入口。
  - 旧“创建会话”区域降级为兼容入口或移到次要区域，文案说明 AI 交流主要在终端。
- 主区域：
  - 顶部为“当前任务进度”。
  - 中部为“等待确认”。
  - 中部或右侧为“中间产物”。
  - 底部为“最新推进建议”和“历史记录/旧会话产物”。

### 5.2 关键交互

- 页面加载后自动读取 dev-shelf runs，并选中最新 run。
- 点击 run 后刷新详情。
- 点击 artifact 后预览内容。
- 有 pending human gate 时，展示中文确认卡片和 approve/reject 操作。
- 无 pending human gate 时，展示下一步建议，不展示 `router` 或 `latest packet` 字样。
- latest packet 原文可以保留为“最新推进建议”的调试内容，但标题和 meta 必须中文化。

### 5.3 任务流转顺序

- 终端推进 dev-shelf run。
- 网页读取并展示 run。
- 开发者在网页查看产物和确认项。
- 人工确认写回 run-state。
- runner 生成下一轮 packet。
- 代码实现仍在 execution_todo 人工确认后由终端执行。

## 6. 数据结构

### 6.1 DevShelfArtifact

在现有字段基础上增加：

- `content: str | None`
  - 可预览文本内容。
- `content_format: str | None`
  - `markdown`、`json`、`text` 或 `unsupported`。
- `content_truncated: bool`
  - 内容是否因大小限制被截断。
- `content_error: str | None`
  - 无法预览时的中文说明。

### 6.2 前端状态

在 `state.devShelf` 下增加：

- `selectedArtifactId: string | null`

用于记录当前预览的 artifact。

### 6.3 不持久化

- 不新增数据库表。
- artifact 预览内容只来自当前 API 响应，不在前端本地持久化。

## 7. API 设计

### 7.1 GET `/api/dev-shelf/runs`

- 用途：返回 dev-shelf run 摘要列表。
- 输入：无。
- 成功响应：保持现有 `DevShelfRunList`。
- 失败场景：dev-shelf root 不存在时返回空列表，保持现有行为。
- 本期变化：不改接口结构；前端负责中文映射摘要展示。

### 7.2 GET `/api/dev-shelf/runs/{run_id}`

- 用途：返回单个 run 详情。
- 输入：`run_id`。
- 成功响应：保持现有 `DevShelfRunDetail`，扩展 `artifacts[]` 中的预览字段。
- 失败场景：
  - run_id 格式非法或 run 不存在：404。
  - artifact 文件无法读取：不让整个接口失败，只在 artifact 上返回 `content_error`。
- 文件读取规则：
  - 相对路径按 `DEV_SHELF_ROOT` 解析。
  - 绝对路径必须位于 `DEV_SHELF_ROOT` 内。
  - 非 dev-shelf root 内路径不读取，返回中文错误。
  - 默认最多读取 64 KiB 文本，超过后截断并设置 `content_truncated = true`。
  - 只按 UTF-8 文本读取；失败时返回中文错误。

### 7.3 POST `/api/dev-shelf/runs/{run_id}/human-gates/{gate_id}/decision`

- 用途：保留现有 approve/reject 人工确认能力。
- 输入：
  - `decision`: `approved` 或 `rejected`
  - `decision_note`: 可选备注
- 成功响应：返回刷新后的 `DevShelfRunDetail`。
- 本期变化：不改变行为；前端改中文文案。

### 7.4 旧 session/chat API

- 本期不删除。
- 前端不再把它作为主入口。
- 旧测试继续通过。

## 8. 校验规则

### 8.1 程序侧基础校验

- `run_id` 继续使用 `^run_[a-z0-9_-]+$`。
- `gate_id` 继续使用 `^[a-z0-9_-]+$`。
- artifact path 必须解析后仍在 dev-shelf root 下。
- artifact 内容读取失败不能导致 run 详情接口整体失败。
- 前端所有未知状态必须显示为中文兜底文案，例如“未知状态”或“需要查看详情”，不能直接透出原始英文值。

### 8.2 模型侧语义判断

- 本期没有模型侧判断。

## 9. 模型输出结构

不适用。本期网页不调用模型，也不定义模型输出 schema。

## 10. Prompt 约束

不适用。本期不新增 prompt。

## 11. 服务层设计

### 11.1 `DevShelfReadService`

新增或调整方法：

- `_artifact_from_state_item(run_dir, item) -> DevShelfArtifact`
  - 从 run-state artifact item 构造响应模型。
- `_preview_artifact_content(run_dir, path) -> tuple[str | None, str | None, bool, str | None]`
  - 读取文本内容，返回内容、格式、是否截断、错误说明。
- `_resolve_artifact_path(run_dir, raw_path) -> Path | None`
  - 解析 artifact 路径并校验在 dev-shelf root 内。

注意：`run_dir` 仅用于上下文和后续扩展；第一轮主要以 dev-shelf root 为边界。

### 11.2 前端状态映射

在 `app/static/app.js` 增加映射函数：

- `labelStage(value)`
- `labelRunStatus(value)`
- `labelDecision(value)`
- `labelArtifactStatus(value)`
- `labelGateStatus(value)`
- `labelTarget(value)`
- `buildDevShelfNextAction(detail)`

所有用户可见文本统一经过这些函数。

### 11.3 前端渲染

调整渲染函数：

- `renderDevShelfRuns`
  - run 摘要显示中文阶段和状态。
- `renderDevShelfDetail`
  - badge、阶段、状态、下一步建议中文化。
- `renderDevShelfHumanGates`
  - 标题改为“等待确认”。
  - gate 元信息不直接展示 gate_id、artifact_id，改为中文说明。
- `renderDevShelfArtifacts`
  - artifact 列表可点击。
  - 显示中文状态和更新时间。
- `renderDevShelfPacket`
  - 标题改为“最新推进建议”。
  - meta 显示“第 N 轮 · 可继续/等待确认/暂不可推进”。
- 新增 `renderSelectedArtifactPreview`
  - 展示当前选择的 artifact 内容或错误说明。

## 12. 项目结构

目标项目结构不大改，第一轮只涉及：

```text
app/
  schemas/
    dev_shelf.py
  services/
    dev_shelf.py
  static/
    index.html
    app.js
    styles.css
tests/
  test_dev_shelf_api.py
```

不修改或尽量不修改：

```text
app/services/adapters*
app/services/store.py
app/services/workflow.py
tests/test_api.py
tests/test_codex_adapter.py
```

## 13. 开发顺序

1. 扩展 `DevShelfArtifact` 响应模型，加入预览字段。
2. 在 `DevShelfReadService` 中实现安全的 artifact 文本预览。
3. 为 artifact 预览补充 `tests/test_dev_shelf_api.py` 测试。
4. 修改 `index.html`，把 dev-shelf run、等待确认、产物浏览放到主视图，弱化旧聊天区。
5. 修改 `app.js`，加入中文状态映射、下一步建议和 artifact 预览选择。
6. 修改 `styles.css`，适配新的主视图布局。
7. 运行测试。
8. 启动本地服务，进行浏览器手动检查。

## 14. 风险与待确认项

- Artifact 预览只允许 dev-shelf root 内文件。若后续 run-state 记录了外部项目文件路径，第一轮会拒绝预览，需要后续单独设计白名单。
- 前端状态映射第一轮覆盖常见 dev-shelf 状态；未知状态显示中文兜底，不展示原始英文。
- 旧 session/chat API 仍存在，只是在页面中弱化；如果后续要求彻底移除，需要单独处理 adapter、store、API 和测试。
- 没有前端自动化测试；本期需要手动浏览器验收确认页面不再以聊天框为中心。
