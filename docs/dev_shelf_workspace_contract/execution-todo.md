# 执行待办：dev-shelf workspace contract 最小改造

## 1. 本轮执行目标

为 `dev-shelf` 落地最小 workspace contract：

- intake 能接收 workspace。
- run-state 能保存 workspace。
- workspace 有人工确认状态和门禁。
- workspace 未确认时阻止真实项目读写阶段。
- execution packet 能给 Gateway / pi agent 暴露 cwd 和 allowed paths。
- execution_todo 未确认前仍不能修改项目代码。

本待办确认前，不允许修改 `schemas/`、`scripts/`、`tests/` 或其他实现代码。

## 2. 前置条件

- [x] 需求确认清单已确认。
- [x] 现有项目分析已确认。
- [x] spec 已确认。
- [x] 复用判断已确认。
- [x] 当前版本范围明确：只做最小 workspace contract，不实现 Agent Gateway / pi agent / UI / 沙箱。
- [x] 关键风险已记录：schema 兼容、路径规范化、workspace 门禁语义、execution_todo 写入门禁。

## 3. 待办分组

### 3.1 Schema / 契约层

- [ ] 扩展 `project-intake` schema，增加可选 `workspace`
  依赖：无
  完成标准：`schemas/project-intake.schema.json` 支持 `workspace` 对象；旧 intake 不带 workspace 仍合法。

- [ ] 扩展 `run-state` schema，增加可选 `workspace`
  依赖：workspace 字段结构确定
  完成标准：`schemas/run-state.schema.json` 支持 `workspace` 状态；旧 run-state 不带 workspace 仍可读。

- [ ] 扩展 `state-event` schema，增加 workspace 状态事件
  依赖：workspace 字段结构确定
  完成标准：`schemas/state-event.schema.json` 支持 `workspace_status_changed`，能表达 confirmed / rejected / unconfirmed。

- [ ] 更新 schema examples
  依赖：三份 schema 更新完成
  完成标准：`schemas/examples/project-intake.json`、`existing-project-intake.json`、`standard-run-state.json` 覆盖 workspace 示例。

### 3.2 Workspace Helper / 路径规则

- [ ] 新增 workspace helper
  依赖：schema 字段确定
  完成标准：新增 `scripts/dev_shelf_workspace.py`，包含 workspace 规范化、确认状态读取、读写路径包含判断等公共方法。

- [ ] 实现路径规范化和包含判断
  依赖：workspace helper
  完成标准：不使用简单字符串前缀判断；相对路径、`..`、不存在新项目路径父目录有明确处理。

- [ ] 实现 workspace 默认兼容策略
  依赖：workspace helper
  完成标准：缺省 workspace 按 `unconfirmed` 处理，不影响纯流程文档阶段，但阻止真实项目读写。

### 3.3 启动 / 状态写回

- [ ] 修改 `dev_shelf_start_project.py`
  依赖：workspace helper
  完成标准：从 intake 读取 workspace，写入需求草稿摘要，并传入初始 run-state。

- [ ] 修改 `dev_shelf_init_run.py`
  依赖：workspace helper
  完成标准：构造 run-state 时保存 workspace；workspace 未确认时生成 `workspace_approval` pending gate。

- [ ] 修改 `dev_shelf_state_updater.py`
  依赖：state-event schema
  完成标准：支持 `workspace_status_changed`；拒绝 AI actor 直接确认 workspace；同步 `workspace_approval` gate。

- [ ] 修改 `dev_shelf_emit_event.py`
  依赖：state updater 支持 workspace event
  完成标准：支持 `workspace` 子命令，能从 JSON 文件或参数生成 workspace confirmation event。

### 3.4 Router / Packet / 校验

- [ ] 修改 `dev_shelf_router.py`
  依赖：workspace helper
  完成标准：workspace 未确认时阻止 `template.existing-project-analysis`；进入 execution 前同时要求 workspace confirmed 和 execution_todo approved。

- [ ] 修改 `dev_shelf_manifest_executor.py`
  依赖：run-state workspace 字段
  完成标准：execution packet 包含 `workspace.project_path`、`allowed_read_paths`、`allowed_write_paths`、`confirmation_status`；未确认时不指导 agent 读取真实项目。

- [ ] 修改 `dev_shelf_validate_run.py`
  依赖：workspace helper
  完成标准：校验 workspace 字段形态、路径是否绝对、gate 与 confirmation_status 是否一致；历史 run 缺省 workspace 不报 error。

- [ ] 更新展示 label 和说明
  依赖：workspace gate 和状态字段确定
  完成标准：`schemas/display-labels.zh.json`、`schemas/README-zh.md`、`scripts/README-zh.md`、`docs/human-confirmation-gates-zh.md` 说明 workspace contract 和门禁。

### 3.5 测试

- [ ] 新增 workspace contract 测试
  依赖：schema 和 helper 初步完成
  完成标准：新增 `tests/test_workspace_contract.py`，覆盖新项目、已有项目、缺省 workspace 兼容。

- [ ] 覆盖 workspace 未确认阻断
  依赖：router 改造完成
  完成标准：workspace 未确认时，router 不会路由到 `template.existing-project-analysis` 或 execution。

- [ ] 覆盖 workspace 确认后允许现有项目分析
  依赖：state updater 和 router 改造完成
  完成标准：workspace confirmed 后，已有项目改造可路由到 `template.existing-project-analysis`。

- [ ] 覆盖 execution_todo 写入门禁组合
  依赖：router 和 packet 改造完成
  完成标准：即使 workspace confirmed，execution_todo 未 approved 时仍不能进入 execution；execution_todo approved 后才允许进入 execution。

- [ ] 跑现有测试
  依赖：实现完成
  完成标准：现有 `tests/test_wait_for_confirmation.py` 通过；新增测试通过。

## 4. 执行顺序建议

1. 先做 workspace helper，统一路径和状态判断。
2. 再改 schema 和 examples。
3. 接着改 start_project / init_run，把 workspace 写入 run-state。
4. 再改 state_event / state_updater / emit_event，补 workspace 确认链路。
5. 再改 router 和 manifest_executor，让门禁和 packet 生效。
6. 再改 validate_run 和文档。
7. 最后补测试并跑验证。

## 5. 不应在本轮执行中做的事

- 不实现 Agent Gateway。
- 不实现 pi agent。
- 不做 UI。
- 不做数据库。
- 不重构 dev-shelf 整体流程引擎。
- 不迁移历史 run。
- 不把 workspace 确认等同于 execution_todo 确认。
- 不绕过人工确认直接修改项目代码。

## 6. 完成标准

- intake / run-state schema 支持 workspace。
- run-state 能保存 workspace 和确认状态。
- workspace 未确认时，router 能阻断真实项目读写相关阶段。
- execution packet 能暴露 Gateway / pi agent 所需 workspace 字段。
- execution_todo 未确认前仍不能进入项目代码修改。
- 新增测试和现有测试通过。
- 文档说明 workspace contract、门禁关系和兼容策略。
