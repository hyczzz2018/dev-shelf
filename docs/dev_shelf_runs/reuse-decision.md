# 复用判断：dev_shelf_runs

## 1. 当前需求简述

- 这次要做的是：为 `dev-shelf` 建立统一的 `runs/<run_id>/` 目录规范，并让启动脚本、状态更新脚本和 runner 都按这一套规范落盘。
- 和历史实现最像的点是：仓库里已经有 `start_project -> run-state -> event -> runner -> packet` 这一整条最小运行链路，只是当前目录命名、编号分配和运行期文件归属还没有完全收口。

## 2. 可直接复用的部分

- `run-state.json` 作为单次 run 的状态索引。
- `events/`、`packets/`、`artifacts/` 的目录分层。
- `project-intake`、`run-state`、`state-event`、`shelf manifest` 这几份 schema 契约。
- `dev_shelf_start_project.py` 中创建 `docs/<project_slug>/` 与 `runs/<run_id>/` 的基本骨架逻辑。
- `dev_shelf_runner.py` 的“应用事件 -> 路由 -> 生成 packet”控制闭环。
- `dev_shelf_state_updater.py` 对 artifact、gate、history 的写回方式。
- `dev_shelf_router.py` 按阶段、artifact 状态和 human gate 做分流的总体模式。

## 3. 只能参考思路的部分

- 当前 `0001-execution-packet.*` 的写法只能作为首包命名示例，不能直接当作完整编号方案。
- 当前 run README 的写法可以参考，但需要从“只指向首个 packet”升级成“解释整个 run 目录约定”。
- 当前通过手工 event 驱动阶段迁移的方式可以保留，但具体哪些事件由脚本自动生成，哪些事件由人工确认触发，需要再收口。
- 当前 artifact path 都写绝对路径，这种做法可以沿用，但需要明确是不是全仓统一规则。

## 4. 明确不能复用的部分

- 不能继续把 packet 编号分配留给人工手填输出路径。
- 不能直接把这次对话里手工补的 event 文件当长期方案；后续应沉淀成脚本或明确规则。
- 不能沿用“并行生成 packet json 和 md 但基于不同状态快照”的做法，这会导致同一编号下的内容不一致。
- 不能默认 `artifacts/` 永远只是占位目录；本次规范需要明确它保存什么类型的运行期文件。

## 5. 复用理由

- 可直接复用的部分本质上都是跨项目稳定成立的运行基础设施，和具体业务字段、业务页面、模型调用无关。
- 只能参考思路的部分虽然方向正确，但当前实现还带有过渡期特征，例如首包硬编码、README 只覆盖初始化场景、事件生成依赖人工拼装。
- 不能直接复用的部分会直接影响目录规范的一致性和可审计性，继续沿用会让不同 run 的文件结构和编号策略越来越散。

## 6. 本次项目的调整点

- 增加统一的 packet/event 编号分配规则，避免每次由调用方自己猜下一个文件名。
- 把 packet 的 `.json` 与 `.md` 输出绑定到同一状态快照，避免同编号内容不一致。
- 明确 `docs/<project_slug>/` 与 `runs/<run_id>/artifacts/` 的边界，并把规则写进说明和脚本约定。
- 让 run README 不只描述初始化结果，还能说明 run 目录中每类文件的职责。
- 根据这套规范补验证步骤，确保真实 run 能稳定复现目录结构。

## 7. 最终结论

- 适合只复用基础设施。
- 现有 `dev-shelf` 的 schema、状态机和脚本分层可以直接沿用，但编号策略、运行文件归属和输出一致性需要在本次需求里专门补强，不能只靠现状自然演进。
