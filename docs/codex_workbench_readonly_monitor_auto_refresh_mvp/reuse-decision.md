# 复用判断：codex-workbench 只读监控台与自动刷新最小改造

## 1. 当前需求简述

本轮要把 `/home/hyc/projects/codex-workbench` 当前 dev-shelf 流程工作台收口为“只读监控台 + 自动刷新”。

和已有实现最像的点：

- 仍然是读取 dev-shelf run 列表和 run 详情。
- 仍然展示当前任务进度、待确认项、中间产物、产物预览和最新 execution packet。
- 仍然复用当前静态 HTML/CSS/JavaScript 前端和 FastAPI 后端。

本轮和旧实现的关键差异：

- 网页端不再提供人工确认/退回操作。
- 网页端不再调用 gate decision 写回接口。
- 页面需要通过轮询自动刷新，而不是只靠手动刷新或网页确认后的局部刷新。

## 2. 可直接复用的部分

### 2.1 dev-shelf 读取 API

可直接复用：

- `GET /api/dev-shelf/runs`
- `GET /api/dev-shelf/runs/{run_id}`
- `DevShelfReadService.list_runs()`
- `DevShelfReadService.get_run()`

复用原因：

- 这两个 GET 接口已经覆盖本轮自动刷新需要的全部数据。
- run 列表、当前 run 状态、pending human gates、artifact 列表、artifact 预览内容、latest packet 都已经在现有响应中。
- 第一轮轮询不需要新增后端协议。

### 2.2 artifact 预览能力

可直接复用：

- `DevShelfReadService._preview_artifact_content()`
- `DevShelfReadService._resolve_artifact_path()`
- `ARTIFACT_PREVIEW_LIMIT`

复用原因：

- 当前已有 dev-shelf root 路径边界。
- 当前已有 64KiB 读取上限。
- 当前已有 UTF-8 文本判断和不可预览错误。
- 本轮目标要求保留产物预览，不要求扩大文件类型。

### 2.3 latest packet 读取能力

可直接复用：

- `DevShelfReadService._latest_packet()`
- `DevShelfExecutionPacket`
- 前端 `renderDevShelfPacket()`
- 前端 `buildPacketSummary()`

复用原因：

- 当前已经能选择序号最大的 execution packet。
- 当前已经能读取同名 markdown packet。
- 前端已经有中文摘要逻辑，第一轮只需继续保证刷新后重新渲染。

### 2.4 前端中文标签映射

可直接复用：

- `devShelfStageLabels`
- `runStatusLabels`
- `decisionLabels`
- `artifactStatusLabels`
- `artifactLabels`
- `targetLabels`

复用原因：

- 这些映射已经把内部状态转成开发者能看懂的中文。
- 本轮目标要求不要直接暴露 `completed`、`no_route`、`not ready` 等内部英文状态。
- 只需在文案上继续校正“推进/确认”的表达。

### 2.5 前端 run 和 artifact 选择逻辑

可直接复用并小幅调整：

- `ensureSelectedArtifact()`
- `renderDevShelfRuns()`
- `renderDevShelfArtifacts()`
- `renderSelectedArtifactPreview()`

复用原因：

- 当前已经支持 run 列表选择和 artifact 预览选择。
- 自动刷新只需要保持选中项，并在选中项消失时降级选择其他可展示项。

## 3. 只能参考思路的部分

### 3.1 手动刷新流程

当前 `loadDevShelfRuns()` 可作为自动刷新基础，但不能原样用于轮询。

原因：

- 当前函数会设置全局 `loading=true`。
- 如果每 5 秒直接复用，会造成按钮状态和页面空态闪烁。
- 自动刷新需要 silent 模式：失败时保留现有数据，不打断阅读。

建议：

- 抽出或改造为 `refreshDevShelfSnapshot({ silent })`。
- 手动刷新使用非 silent。
- 轮询刷新使用 silent。

### 3.2 等待确认展示结构

当前 `renderDevShelfHumanGates()` 的卡片结构可以参考，但操作区不能复用。

原因：

- 标题、状态、目标阶段、说明文本适合保留。
- 备注输入框、确认按钮、退回按钮和点击处理必须移除。

建议：

- 保留 `human-gate-item` 作为只读卡片。
- 新增或复用 `gate-note` 显示“请回到工作终端完成确认和继续执行。”

### 3.3 手动刷新按钮

手动刷新按钮可保留，但语义需要变成“立即刷新监控数据”。

原因：

- 自动刷新失败或开发者刚切换终端后，手动刷新仍有价值。
- 保留按钮不会暗示网页能推进流程。

## 4. 明确不能复用的部分

### 4.1 网页确认/退回前端调用链

不能复用：

- `state.devShelf.decisionError`
- `state.devShelf.decisionBusy`
- `handleDevShelfGateDecision()`
- `POST /api/dev-shelf/runs/{run_id}/human-gates/{gate_id}/decision` 的前端调用
- 备注输入框
- `确认通过`
- `退回修改`
- `写入中`

原因：

- 这些逻辑直接让网页端承担流程推进。
- 本轮产品边界已经明确：确认、继续执行、与 coding agent 的交互统一发生在终端。
- 即使后端接口暂留，前端可见区域和调用链都不应继续复用。

### 4.2 暗示网页推进流程的文案

不能复用：

- “确认后可继续到”
- “需要人工确认后继续”
- “网页确认后继续执行”
- README 中“browser is a read and confirmation surface”的表达

原因：

- 这些文案会让开发者误解网页可以确认并推进 run。
- 本轮要求网页定位为只读监控台。

### 4.3 旧 session/chat UI 和 workflow

不能为本轮重新复用：

- 旧聊天框。
- 旧会话入口。
- 旧 session hash 恢复。
- 旧 WebSocket 会话 UI。

原因：

- 当前页面已经清理旧会话 UI。
- 本轮明确不恢复旧聊天框，不重新引入旧会话工作流。

## 5. 复用理由

本轮适合复用现有读取和展示能力，而不是重建结构。

理由：

- 现有后端 GET 接口已返回自动刷新所需数据，不需要新增 API。
- 现有 artifact 预览安全边界明确，并已有测试覆盖。
- 现有前端页面已经是 dev-shelf 工作台，不需要重新布局。
- 自动刷新可以作为前端状态管理增强实现，不需要后端事件推送。
- 只读化主要是删除网页确认操作和调整文案，属于小范围前端收口。

本轮不适合复用网页确认写回链路。

理由：

- 该链路与新的产品边界冲突。
- 保留后端接口只是兼容边界，不代表前端继续提供入口。
- 后续如要彻底删除后端写回接口，应另起一轮处理测试和兼容影响。

## 6. 本次项目的调整点

必须调整：

- 将页面品牌和 README 文案改成只读监控台定位。
- 删除前端网页确认/退回调用链。
- 删除等待确认区域内的输入框和按钮。
- 将等待确认文案改为“请回到工作终端完成确认和继续执行”。
- 增加前端轮询刷新状态。
- 自动刷新使用静默刷新，避免页面闪烁。
- 自动刷新失败时保留当前数据。
- 自动刷新时保持当前选中 run 和 artifact。
- 静态检查前端不再出现用户可见的确认/退回操作入口。

暂不调整：

- 后端 dev-shelf decision API。
- 后端旧 session/chat API。
- dev-shelf run-state / packet / artifact 数据结构。
- artifact 预览路径边界和 64KiB 限制。

## 7. 最终结论

适合按现有 dev-shelf 读取与展示模式扩展。

具体判断：

- 读取、预览、latest packet、中文映射、页面主体结构可以复用。
- 自动刷新应作为前端静默轮询能力补上。
- 网页确认/退回链路不能复用到新页面形态，只能作为后端暂留兼容能力。
