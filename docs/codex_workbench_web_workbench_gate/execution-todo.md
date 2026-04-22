# 执行待办：codex-workbench dev-shelf Web Workbench 第二阶段

## 1. 本轮执行目标

本轮准备把 codex-workbench 从 dev-shelf 只读 run 浏览器推进到可处理人工确认门禁的最小 Web Workbench。

交付目标：

- 在 run 详情中展示 pending human gate。
- 允许用户在 Web UI 中批准或拒绝 artifact gate。
- 确认动作写入 dev-shelf event，并通过 state updater 更新 `run-state.json`。
- 确认后重新运行 router / runner，刷新最新 execution packet。
- 保留现有 session、artifact、confirm、websocket 和 dev-shelf 只读浏览能力。

本轮不做：

- 不接数据库。
- 不自动调用 AI。
- 不做登录、权限、多用户锁。
- 不实现 artifact 内容编辑。
- 不自动执行下一步 manifest。

## 2. 前置条件

- 需求确认已通过。
- 现有项目分析已通过。
- spec 已通过。
- reuse_decision 已通过。
- 当前产物是 `execution_todo`，状态应进入人工确认。
- 在 `execution_todo` 人工确认通过前，不允许修改 `/home/hyc/projects/codex-workbench` 代码。

## 3. 待办分组

### 3.1 后端接口 / 服务层

- [ ] 扩展 dev-shelf API schema
  依赖：已确认 spec、reuse_decision。
  完成标准：`app/schemas/dev_shelf.py` 中有 pending gate、router result、decision request 和 decision response 的结构定义；现有 run 列表和 run 详情响应保持兼容。

- [ ] 扩展 dev-shelf run 详情读取
  依赖：API schema 扩展。
  完成标准：`app/services/dev_shelf.py` 能从 `run-state.json` 读取 `pending_human_gates`，并返回当前 router decision、latest packet 和 artifacts；无 pending gate 时也返回明确空列表。

- [ ] 增加 gate decision 服务方法
  依赖：run 详情读取能力。
  完成标准：服务层能校验 run id、gate id、gate pending 状态和 decision 值；只处理当前 pending gate；非法 run 返回 404，非 pending gate 返回 409。

- [ ] 复用 dev-shelf event / state_updater / runner 写回
  依赖：gate decision 服务方法。
  完成标准：批准或拒绝时不直接手写 `run-state.json`；通过 dev-shelf 当前事件和状态更新流程写入 event、更新 run-state，并重新生成下一轮 execution packet。

- [ ] 增加 gate decision API
  依赖：gate decision 服务方法。
  完成标准：`app/api/routes.py` 提供 `POST /api/dev-shelf/runs/{run_id}/human-gates/{gate_id}/decision`；请求成功后返回刷新后的 run 详情；失败时返回可诊断错误。

### 3.2 前端页面 / 交互层

- [ ] 在 run 详情中增加 pending gate 展示区
  依赖：run 详情 API 返回 pending gate。
  完成标准：`app/static/index.html` 和 `app/static/app.js` 能展示 gate label、gate id、required_for_stage、decision_note、关联 artifact 和当前状态。

- [ ] 增加批准 / 拒绝交互
  依赖：gate decision API。
  完成标准：前端能提交 `approved` 或 `rejected`；请求中包含可选 decision note；请求进行中禁用按钮；成功后刷新当前 run 详情。

- [ ] 增加错误和空态展示
  依赖：批准 / 拒绝交互。
  完成标准：无 pending gate 时展示当前没有待确认门禁和 router 状态；请求失败时显示错误信息，不误更新本地状态。

- [ ] 补最小样式
  依赖：pending gate 展示区。
  完成标准：`app/static/styles.css` 中确认区和按钮状态清晰可读；不大改现有 UI，不影响原有页面布局。

### 3.3 联调 / 验证

- [ ] 增加后端 API 测试
  依赖：后端接口 / 服务层完成。
  完成标准：`tests/test_dev_shelf_api.py` 覆盖 pending gate 详情、批准成功、拒绝或非法状态、非 pending gate 冲突、latest packet 刷新。

- [ ] 回归现有功能测试
  依赖：后端 API 测试。
  完成标准：现有 session、artifact、confirm、websocket 相关测试仍通过；dev-shelf run 列表和只读详情测试仍通过。

- [ ] 手工验证最小主流程
  依赖：前后端联通。
  完成标准：打开 codex-workbench，选择一个带 pending gate 的 dev-shelf run，能看到确认区；点击批准后 events、run-state 和 latest packet 变化符合 dev-shelf 流程。

### 3.4 收尾

- [ ] 核对文件影响范围
  依赖：所有实现项完成。
  完成标准：实际改动限制在 spec 允许范围内；未改动 adapter / runner 自动 AI 调用逻辑、session workflow 主流程和 websocket 事件机制。

- [ ] 运行项目验证命令
  依赖：测试补充完成。
  完成标准：至少运行 Python 编译检查和项目测试；如需验证 dev-shelf run，则运行对应 dev-shelf validate / explain 命令并记录结果。

## 4. 执行顺序建议

1. 先扩展后端 schema 和 run 详情读取，让 UI 能看到 pending gate。
2. 再实现 gate decision 服务方法，确保 event / state_updater / runner 流程正确。
3. 然后新增 decision API，并补后端测试覆盖写回和 router 刷新。
4. 接着更新前端确认区、批准 / 拒绝交互、错误和空态。
5. 最后跑回归测试和手工验证，确认旧功能未被破坏。

## 5. 风险控制

- gate id 到 artifact id 的映射必须由 run-state 或明确规则推导，不能误批准错误 artifact。
- API 写回前必须重新检查 gate 仍为 pending，降低重复确认造成的错误。
- 后端不得直接手写 `run-state.json`，否则会破坏 dev-shelf 可追踪性。
- 重新 runner 后只刷新 packet，不自动执行下一步 manifest。
- 拒绝动作需要保持 run 可诊断，不应让页面误以为流程已成功推进。

## 6. 当前门禁结论

本文件只是执行待办，不是实现。

在 `execution_todo` 人工确认通过前：

- 不允许进入代码实现。
- 不允许修改 `/home/hyc/projects/codex-workbench`。
- 不允许生成执行后的 review 或 completion 类产物。

等待人工确认的问题：

- 是否批准以上执行待办作为后续实现顺序。
- 是否接受本轮仍保持最小范围，不加入数据库、AI 自动调用、登录权限和 artifact 编辑。
