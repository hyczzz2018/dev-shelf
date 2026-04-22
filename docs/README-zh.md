# docs 目录说明

这个目录保存 `dev-shelf` 的项目级文档和已经沉淀下来的设计说明。

## 先读什么

如果是第一次重新理解这个项目，先读：

- `docs/dev-shelf-architecture-overview.md`
- `docs/human-confirmation-gates-zh.md`

这份文档解释：

- `dev-shelf` 现在到底是什么
- 当前目录怎么分层
- `run-state`、`event`、`execution packet`、`artifact` 的关系
- 一次完整 run 如何从需求走到 completed
- 哪些 artifact 必须人工确认后才能进入下一阶段

## 当前真实 run 文档

当前已经完成闭环的样例 run 是：

- `runs/run_dev_shelf_runs_20260413032613/`

对应项目级文档在：

- `docs/dev_shelf_runs/`

其中：

- `requirement-draft.md`：原始需求草稿
- `requirement-confirmation.md`：需求确认清单
- `implementation-plan.md`：书架推进计划
- `spec.md`：项目 spec
- `reuse-decision.md`：复用判断
- `execution-todo.md`：执行待办

## 文档归属约定

- `docs/<project_slug>/` 保存项目级文档类 artifact。
- `runs/<run_id>/artifacts/` 保存和单次 run 强绑定的运行期产物。
- `run-state.json` 负责记录 artifact 的真实路径，不假设所有产物都在同一个目录。
