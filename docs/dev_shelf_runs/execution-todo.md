# 执行待办：dev_shelf_runs

## 1. 本轮执行目标

完成 `dev-shelf` 的 runs 目录规范落地，让初始化、状态推进和 packet 输出都遵守统一目录与命名约定。

## 2. 前置条件

- 需求已确认。
- `spec.md` 已确认通过。
- 复用边界已明确：复用现有基础设施，不复用过渡性的人工编号和手工落盘方式。

## 3. 待办分组

### 3.1 数据 / 契约层

- [ ] 收口 run 目录规范说明
  依赖：无
  完成标准：`schemas/README-zh.md`、`scripts/README-zh.md` 或相关说明文档能明确回答 `runs/<run_id>/` 下每类文件的职责。

- [ ] 明确 artifact 路径规则
  依赖：run 目录规范说明
  完成标准：文档中明确 `docs/<project_slug>/` 与 `runs/<run_id>/artifacts/` 的边界，并与 `run-state.json` 的 path 记录方式一致。

### 3.2 后端脚本 / 服务层

- [ ] 抽出 packet 编号分配逻辑
  依赖：run 目录规范说明
  完成标准：新增或复用统一 helper，让 packet 文件不再依赖调用方手工指定下一个编号。

- [ ] 抽出 event 文件命名逻辑
  依赖：run 目录规范说明
  完成标准：event 文件能按递增编号和语义后缀稳定落盘，不需要手工维护序号。

- [ ] 修正 packet 双格式输出的一致性
  依赖：packet 编号分配逻辑
  完成标准：同一轮 packet 的 `.json` 和 `.md` 来自同一状态快照，不再出现同编号内容不一致。

- [ ] 更新 `dev_shelf_start_project.py`
  依赖：artifact 路径规则
  完成标准：新 run 初始化后的目录结构、README 和首包输出符合新规范。

- [ ] 更新 `dev_shelf_runner.py` / `dev_shelf_manifest_executor.py`
  依赖：packet 编号分配逻辑
  完成标准：runner 能稳定写出后续 packet，并与 run state 保持一致。

### 3.3 文档 / 交互层

- [ ] 更新 run README 模板
  依赖：run 目录规范说明
  完成标准：README 不只指向首个 packet，而是能解释 run 目录内 state、events、packets、artifacts 的用途。

- [ ] 补充中文使用说明
  依赖：脚本修改完成
  完成标准：使用者读中文文档就能知道 runs 目录如何组织，以及后续脚本应该把文件写到哪里。

### 3.4 联调 / 验证

- [ ] 跑一次完整的新项目初始化
  依赖：`dev_shelf_start_project.py` 更新完成
  完成标准：初始化后目录结构与规范一致。

- [ ] 跑一次事件写回与 packet 生成循环
  依赖：runner 相关修改完成
  完成标准：连续推进两到三步后，events、packets、run-state 的编号和内容仍一致。

- [ ] 检查 artifact path 可回溯性
  依赖：artifact 路径规则完成
  完成标准：从 `run-state.json` 能定位全部已生成 artifact 的真实位置。

## 4. 执行顺序建议

1. 先收口文档和契约，定死目录边界与命名规则。
2. 再改 packet/event 编号和写盘逻辑。
3. 然后更新 start project 与 runner 的实际输出。
4. 最后跑真实 run 验证目录结构、状态推进和路径记录。

## 5. 不应写进待办的内容

- 不重新讨论 `runs` 目录是否必要。
- 不重新讨论 artifact 是否需要 path 字段。
- 不扩展到数据库、Web UI 或多机同步方案。

## 6. 最终产物

- 一份统一的 runs 目录规范
- 一组遵守该规范的脚本修改
- 一条可复现的验证路径
