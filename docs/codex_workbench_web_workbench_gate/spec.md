# Spec：codex-workbench dev-shelf Web Workbench 第二阶段

## 1. 背景

codex-workbench 已有一个最小 dev-shelf 只读 Web 界面雏形：

- 后端能只读扫描 `/home/hyc/projects/dev-shelf/runs`。
- Web UI 能展示 run 列表、run-state 摘要、artifact 列表和最新 execution packet。
- 现有项目仍保留 session、artifact、confirm、websocket 等原始能力。

当前缺口是：Web UI 只能看状态，不能完成 dev-shelf 人工确认门禁。实际 dev-shelf 流程中，`existing_project_analysis`、`spec`、`reuse_decision`、`execution_todo` 等 artifact 在 `draft` 或 `in_review` 状态时必须停住，等待人工确认。第二阶段要让 codex-workbench 能在浏览器里看到 pending human gate，并允许人工批准或拒绝 artifact；确认后写回 dev-shelf event / run-state，重新 router，并刷新下一轮 execution packet。

## 2. 目标

- 在 Web UI 中展示当前 run 的 pending human gate。
- 在 run 详情中展示需要人工确认的 artifact、gate label、required_for_stage 和 decision_note。
- 允许用户在 Web UI 中批准或拒绝某个 artifact gate。
- 确认动作写回 dev-shelf 标准 event，并通过 state updater 更新 `run-state.json`。
- 确认后重新运行 router，生成并保存下一轮 execution packet。
- 页面刷新 run-state、pending gate 和最新 execution packet。

## 3. 非目标

- 不自动调用 AI。
- 不接数据库。
- 不做登录、权限、多用户锁。
- 不实现完整 dev-shelf 编辑器。
- 不在本阶段支持直接编辑 artifact 内容。
- 不自动执行 spec、reuse_decision、execution_todo 的生成。
- 不替换现有 codex-workbench session / websocket 原功能。

## 4. 用户流程

1. 用户打开 codex-workbench。
2. 用户在 dev-shelf run 列表中选择一个 run。
3. 页面展示 run 当前阶段、状态、artifact 列表、pending human gates 和最新 execution packet。
4. 如果存在 pending gate，页面显示确认区：
   - gate id
   - gate label
   - required_for_stage
   - decision_note
   - 对应 artifact 当前状态
5. 用户点击“批准”或“拒绝”。
6. 前端向后端提交确认动作和可选 decision_note。
7. 后端写入 dev-shelf event，并通过 state updater 更新 run-state。
8. 后端重新运行 router，并写入下一轮 execution packet。
9. 前端刷新 run 详情。
10. 如果 router 返回 `wait_for_human`，继续停在确认区；否则展示下一步 packet。

## 5. 后端 API 设计

### 5.1 获取 run 列表

保留现有接口：

```text
GET /api/dev-shelf/runs
```

返回当前可读 run 的摘要列表。

### 5.2 获取 run 详情

扩展现有接口：

```text
GET /api/dev-shelf/runs/{run_id}
```

在现有返回基础上增加：

```json
{
  "pending_human_gates": [
    {
      "gate_id": "spec_approval",
      "label": "spec 人工确认",
      "required_for_stage": "reuse_decision",
      "status": "pending",
      "owner": "developer",
      "decision_note": "`spec` 已产出，必须人工确认后才能进入下一阶段。"
    }
  ],
  "router": {
    "decision_type": "wait_for_human",
    "target": ["spec_approval"],
    "reason": "当前运行正在等待人工确认，暂不自动推进。"
  }
}
```

### 5.3 确认 artifact gate

新增接口：

```text
POST /api/dev-shelf/runs/{run_id}/human-gates/{gate_id}/decision
```

请求体：

```json
{
  "decision": "approved",
  "decision_note": "spec 已确认，可以进入复用判断。"
}
```

`decision` 允许值：

- `approved`
- `rejected`

后端行为：

- 校验 run id 和 gate id。
- 只允许处理当前 `pending` gate。
- 根据 gate id 推断或读取对应 artifact id。
- 写入 `gate_status_changed` event。
- 如果批准，还需要确保对应 artifact 状态已为 `approved` 或同步写入 `artifact_status_changed` approved event。
- 如果拒绝，则将 gate 标记为 rejected，并将 run 置为 blocked 或保持等待人工修订。
- 调用 dev-shelf state updater 写回 run-state。
- 重新调用 dev-shelf runner / router，写入下一轮 execution packet。
- 返回更新后的 run 详情。

## 6. 前端 UI 设计

在现有 dev-shelf run 详情区域中增加一个确认区。

### 6.1 无 pending gate

显示：

- “当前没有待确认门禁”
- 当前 router decision_type
- 当前 latest packet target

### 6.2 有 pending gate

按 gate 列表逐项显示：

- gate label
- gate id
- required_for_stage
- decision_note
- 对应 artifact id 和状态
- “批准”按钮
- “拒绝”按钮
- decision note 输入框

按钮规则：

- 请求进行中时禁用按钮。
- 请求失败时显示错误信息，不修改页面状态。
- 请求成功后重新加载 run 详情。

## 7. 事件写入策略

后端不直接手写 run-state。

确认动作必须通过 dev-shelf event / state_updater 写回：

- 批准 artifact 时写入 `artifact_status_changed`：

```json
{
  "schema_version": "1.0",
  "event_type": "artifact_status_changed",
  "actor": "human",
  "artifact_id": "spec",
  "artifact_status": "approved",
  "title": "项目 spec",
  "produced_by": "template.spec",
  "note": "spec 已人工确认通过。"
}
```

- 必要时写入 `gate_status_changed`：

```json
{
  "schema_version": "1.0",
  "event_type": "gate_status_changed",
  "actor": "human",
  "gate_id": "spec_approval",
  "gate_status": "approved",
  "decision_note": "spec 已确认，可以进入复用判断。"
}
```

优先复用 dev-shelf 现有脚本或等价 Python 调用：

- `scripts/dev_shelf_emit_event.py`
- `scripts/dev_shelf_state_updater.py`
- `scripts/dev_shelf_runner.py`

## 8. Router 重新计算策略

确认写回后必须重新计算 router。

后端流程：

1. 根据 run id 定位 `runs/<run_id>/run-state.json`。
2. 应用确认 event，更新 run-state。
3. 调用 runner 生成新 cycle。
4. 将新 execution packet 写入 `runs/<run_id>/packets/`。
5. 返回最新 run-state、router_result 和 latest_packet。

如果 router 返回：

- `wait_for_human`：页面继续显示 pending gate。
- `run_manifest`：页面展示下一步 manifest packet。
- `enter_stage`：页面展示待进入 stage 的 packet。
- `blocked`：页面展示阻塞原因。

## 9. 文件影响范围

预计后续实现会涉及：

- `/home/hyc/projects/codex-workbench/app/schemas/dev_shelf.py`
- `/home/hyc/projects/codex-workbench/app/services/dev_shelf.py`
- `/home/hyc/projects/codex-workbench/app/api/routes.py`
- `/home/hyc/projects/codex-workbench/app/static/index.html`
- `/home/hyc/projects/codex-workbench/app/static/app.js`
- `/home/hyc/projects/codex-workbench/app/static/styles.css`
- `/home/hyc/projects/codex-workbench/tests/test_dev_shelf_api.py`

不应改动：

- adapter / runner 自动 AI 调用逻辑
- session workflow 主流程
- websocket 事件机制

## 10. 风险点

- 多人同时确认同一个 gate 时可能产生事件竞争。本阶段先不解决并发锁，只在 API 中校验 gate 仍为 pending。
- gate id 到 artifact id 的映射必须可靠，不能误批准错误 artifact。
- 如果直接改 run-state 而不写 event，会破坏 dev-shelf 可追踪性。
- runner 生成 packet 时可能暴露下一步为 `template.reuse-decision`，但前端不应自动执行该 manifest。
- 拒绝动作的状态策略需要明确，避免 run 卡在无法恢复的状态。

## 11. 验收标准

- 当 run 存在 pending human gate 时，Web UI 能显示该 gate。
- 点击批准后，dev-shelf `events/` 中新增对应确认事件。
- `run-state.json` 中对应 artifact 或 gate 状态变为 approved。
- router 不再返回同一个 `wait_for_human` gate。
- `packets/` 中新增下一轮 execution packet。
- 页面刷新后能看到最新 run-state 和 latest packet。
- 在没有人工点击前，不自动生成后续 artifact。
- 不接数据库，不自动调用 AI。

## 12. 测试计划

### 12.1 后端单元测试

- 构造临时 dev-shelf run，包含 pending `spec_approval` gate。
- 调用 run 详情 API，断言返回 pending gate 和 router decision。
- 调用批准 API，断言新增 event、run-state 更新、latest packet 更新。
- 调用不存在的 run id，返回 404。
- 调用非 pending gate，返回 409。
- 调用非法 decision，返回 422 或 400。

### 12.2 前端最小验证

- 打开页面后选择一个有 pending gate 的 run。
- 能看到确认区。
- 点击批准后按钮进入 loading 状态。
- 请求成功后 run 详情刷新，pending gate 消失或进入下一轮 gate。
- 请求失败时显示错误，不误更新本地状态。

### 12.3 回归测试

- 原有 session 创建流程仍通过。
- 原有 artifact 展示仍通过。
- 原有 confirm endpoint 行为不变。
- 原有 dev-shelf 只读 run 列表和详情仍通过。

## 13. 当前门禁结论

本 spec 仅描述第二阶段能力，不允许直接进入实现。

在本 spec 人工确认前：

- 不允许生成 reuse_decision。
- 不允许生成 execution_todo。
- 不允许修改 `/home/hyc/projects/codex-workbench` 代码。
