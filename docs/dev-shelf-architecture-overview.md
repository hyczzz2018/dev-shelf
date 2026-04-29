# dev-shelf 架构总览

## 1. 一句话定位

`dev-shelf` 不是 prompt 合集，也不是单个 coding skill。

它现在是一套面向 coding agent 的轻量开发运行框架：

```text
对话入口 + 流程约束 + 状态机 + 事件流 + 执行包 + 产物归档
```

它要解决的问题不是“AI 会不会写代码”，而是：

- 每次需求如何稳定启动
- AI 先做什么，人什么时候确认
- 当前任务跑到哪一步
- 下一轮 AI 应该读什么、产出什么
- 产物、事件和状态如何可追踪
- 一次任务如何从粗略需求走到 completed

核心理念可以压成一句：

```text
约束即生产力。
```

## 2. 当前目录分层

当前项目可以按四层理解。

| 层级 | 目录 | 职责 |
| --- | --- | --- |
| 方法层 | `catalog/`、`playbooks/`、`templates/`、`skills/` | 给 agent 提供任务分流、流程手册、输出模板和可复用技能 |
| 契约层 | `schemas/` | 把 run-state、event、manifest、intake 收成机器可读结构 |
| 运行时层 | `scripts/` | 创建 run、路由、生成 execution packet、写事件、更新状态、校验 run |
| 实例层 | `docs/`、`runs/` | 保存真实任务的文档产物和运行轨迹 |
| 展示层 | `schemas/display-labels.zh.json`、`scripts/dev_shelf_explain_state.py` | 把内部状态翻译成开发者能看懂的中文摘要 |

最重要的记法：

```text
方法在 catalog/playbooks/templates/skills
规则在 schemas
执行器在 scripts
结果在 docs/runs
```

内部字段保持英文，便于程序处理；展示给开发者时通过展示层翻译，不要求开发者理解 `run-state`、`router`、`wait_for_human` 这些内部术语。

## 3. 顶层入口

当用户说类似下面的话时：

```text
我想用 dev-shelf 创建新项目
用 dev-shelf 帮我启动一个新功能
按 dev-shelf 流程开始一个需求
我想用 dev-shelf 改造现有项目
按 dev-shelf 改一下这个老项目
用 dev-shelf 做重构/改造
```

agent 不应该先丢命令，也不应该让开发者手写 JSON。

正确行为是：

1. 先问最少必要信息：项目代号、粗略需求。
2. agent 自己判断任务类型。
3. agent 给出建议分类、判断依据、类型简介。
4. 人确认；如果还没确认，先按 `general` 启动。
5. agent 后台创建需求草稿、run-state 和第一轮 execution packet。
6. agent 只把保存路径、当前状态和下一步告诉用户。

如果用户明确是改造已有项目，入口还要额外收集：

- 现有项目路径
- 已知相关文件
- 必须保持不变的行为

这些信息如果暂时不知道，可以写“待确认”，不阻塞 run 启动。

对应入口文档：

- `SHELF-zh.md`
- `playbooks/agent-new-project-intake-zh.md`

## 4. 核心对象

### 4.1 Intake

`intake` 是 agent 从对话里整理出的新任务启动输入。

它不是完整需求文档，只是启动 run 的最小信息：

- 项目名
- 项目代号
- 一句话摘要
- 原始需求草稿
- AI 建议任务类型
- 任务类型是否已确认
- 项目上下文：新项目、已有项目或未知
- 是否需要现有项目分析

对应 schema：

- `schemas/project-intake.schema.json`

### 4.2 Run State

`run-state.json` 是一次 run 的当前状态。

它回答：

- 当前在哪个阶段
- 当前 run 是否等待人工
- 哪些 artifact 已经生成
- 哪些 gate 已通过或待确认
- 哪些问题还未解决
- 下一步允许进入哪里

对应 schema：

- `schemas/run-state.schema.json`

记住一句：

```text
run-state 是当前事实索引，不是历史流水账。
```

### 4.3 State Event

`event` 表示“刚刚发生了什么”。

例如：

- 某个 artifact 已生成
- 某个人工 gate 已确认
- 当前 run 进入新阶段
- 任务类型已确认
- 需要回退

对应 schema：

- `schemas/state-event.schema.json`

记住一句：

```text
event 是状态变更的原因和证据。
```

### 4.4 Execution Packet

`execution packet` 是当前这一轮给 AI 的任务说明书。

它告诉 agent：

- 当前要执行哪个 manifest 或 stage
- 本轮默认必须读取哪些上下文
- 哪些上下文只能按需读取
- 哪些历史材料只用于审计或默认禁止读取
- 需要先读哪些 reference
- 依赖哪些已有输入
- 这轮要产出什么 artifact
- 完成后应该生成什么 event
- 是否需要停下来等人工确认

当前 packet 会携带 `context_policy` 和 `context_inputs`。默认规则是只读取 `context_inputs.required`；`optional` 必须说明原因后按需读取；`events/` 只用于 audit/debug/rollback/复盘；旧 packets 和未列入本轮上下文的历史 docs/runs 文件默认不读。

进入或处于 `execution` 阶段时，`execution_todo` 是执行主合同。若 `execution_todo_json` companion 可用，packet 会优先把它放入 Required Context；若 companion 缺失，则回退读取已人工确认的 Markdown `execution_todo`。需求确认、现有项目分析、spec、复用判断和 Markdown 待办默认不全文读，只在需要核对边界或排查冲突时作为 optional 读取。

run 内 packet 现在分成两个阅读层次：

- packet `.json`：完整结构化 contract，用于审计、调试和工具消费。
- packet `.md`：给 agent 的紧凑执行视图，只保留执行必要上下文和硬规则。

人类主要评审的仍是 `docs/<project_slug>/` 下的 artifact 文档，而不是 packet markdown。

记住一句：

```text
run-state 说明现在在哪，execution packet 说明下一步怎么做。
```

### 4.5 Artifact

`artifact` 是流程产物。

当前常见 artifact：

- `requirement_draft`
- `requirement_confirmation_checklist`
- `existing_project_analysis`
- `implementation_plan`
- `spec`
- `reuse_decision`
- `execution_todo`
- `execution_todo_json`
- `review_report`
- `final_summary`

文档类 artifact 默认放在：

- `docs/<project_slug>/`

运行期强绑定 artifact 默认放在：

- `runs/<run_id>/artifacts/`

## 5. 一次 run 如何流转

当前完整闭环可以这样理解：

```text
用户提出需求
-> agent 生成 intake
-> start_project 创建 run
-> runner 读取 run-state
-> router 判断下一步
-> manifest_executor 生成 execution packet
-> agent 按 packet 产出 artifact
-> emit_event / state_updater 写回 event 和 run-state
-> runner 再生成下一轮 packet
-> 一直到 completed
```

更短的记法：

```text
需求 -> 状态 -> 执行包 -> 产物 -> 事件 -> 新状态
```

## 6. 标准阶段

当前主链路是：

```text
requirements_drafting
-> requirement_confirmation
-> confirmed_requirement
-> spec_drafting
-> spec_confirmation
-> reuse_decision
-> implementation_planning
-> execution
-> review
-> completed
```

现有项目改造有一条额外约定：

```text
confirmed_requirement
-> existing_project_analysis
-> spec_drafting / reuse_decision
```

这里的 `existing_project_analysis` 是 artifact，不是新的 stage id。它通常在 `confirmed_requirement` 或 `skill_selection` 阶段产出，用来记录旧系统入口、相关模块、当前行为、必须保持不变的行为、影响范围和风险。改造已有项目时，不应在需求确认后直接进入 spec；如果分析结论没有明确允许进入 spec，应继续补旧系统分析。

阶段含义：

| 阶段 | 含义 |
| --- | --- |
| `requirements_drafting` | 原始需求还在梳理 |
| `requirement_confirmation` | 需求确认清单等待确认 |
| `confirmed_requirement` | 当前轮需求已可推进 |
| `skill_selection` | 根据任务形态选择 skill，或在现有项目改造时补旧系统分析 |
| `spec_drafting` | 生成 spec |
| `spec_confirmation` | spec 等待确认 |
| `reuse_decision` | 判断哪些已有能力可复用 |
| `implementation_planning` | 拆 execution todo |
| `execution` | 执行实现或运行期动作 |
| `review` | 校验和验收 |
| `completed` | 当前 run 收尾完成 |

## 7. scripts 目录职责

当前运行时脚本如下。

| 脚本 | 职责 |
| --- | --- |
| `dev_shelf_start_project.py` | 从对话 intake 创建需求草稿、run-state 和首个 packet |
| `dev_shelf_init_run.py` | 从需求草稿或确认清单初始化 run-state |
| `dev_shelf_router.py` | 根据 run-state 和 manifest 判断下一步 |
| `dev_shelf_manifest_executor.py` | 把 route 结果变成带 context policy 的 execution packet |
| `dev_shelf_runner.py` | 串起应用 event、路由、自动阶段推进和生成 packet 的一轮控制循环 |
| `dev_shelf_state_updater.py` | 把结构化 event 写回 run-state |
| `dev_shelf_emit_event.py` | 生成 event，避免手写 JSON，并可选直接应用到 run-state |
| `dev_shelf_run_files.py` | 管理 event 和 packet 的递增编号与落盘 |
| `dev_shelf_validate_run.py` | 校验一个 run 目录是否自洽 |

其中最核心的运行闭环是：

```text
dev_shelf_runner.py
  -> dev_shelf_router.py
  -> 自动应用安全的 stage_entered 系统事件
  -> dev_shelf_manifest_executor.py

dev_shelf_emit_event.py
  -> dev_shelf_state_updater.py
  -> dev_shelf_run_files.py
```

runner 会自动吞掉不需要 agent 参与的中间 `enter_stage`，例如进入 `implementation_planning` 后继续生成执行待办 packet。`stage.execution`、`stage.review`、`stage.completed` 不会被自动吞掉，避免跳过代码实现、验收或收尾。

## 8. 当前 completed 样例 run

当前已经完成闭环的样例是：

- `runs/run_dev_shelf_runs_20260413032613/`

它对应的项目文档是：

- `docs/dev_shelf_runs/`

最终状态：

```text
current_stage = completed
status = completed
next_allowed = []
```

当前 run 已产出：

- `requirement_draft`
- `requirement_confirmation_checklist`
- `implementation_plan`
- `spec`
- `reuse_decision`
- `execution_todo`
- `review_report`
- `final_summary`

当前 run 还保存了：

- 4 轮 execution packet
- 24 个 state event
- 1 份 run 一致性校验报告
- 1 份最终总结

校验结果：

```text
scripts/dev_shelf_validate_run.py runs/run_dev_shelf_runs_20260413032613
status = passed
errors = 0
warnings = 0
```

这条 run 是当前项目最重要的参考样本。

## 9. 设计规则

### 9.1 AI 推断，人来确认

任务类型由 AI 先推断，但最终确认属于人。

未确认时：

```text
task_type = general
suggested_task_type = AI 建议分类
task_type_status = tentative
```

确认后：

```text
task_type = 确认后的分类
task_type_status = confirmed
```

任务类型只回答“做什么”，不要拿它直接判断是否要分析旧项目。是否进入现有项目分析由两个字段显式控制：

```text
project_context = new_project | existing_project | unknown
requires_existing_project_analysis = true | false
```

只有 `requires_existing_project_analysis = true` 时，router 才应进入 `template.existing-project-analysis`。

### 9.2 命令是后台细节

开发者不应该手动拼长命令。

正确交互是：

```text
开发者回答问题
agent 后台调用脚本
agent 返回路径、状态和下一步
```

### 9.3 状态不能靠聊天记忆

状态必须写入：

- `run-state.json`
- `events/`

不要只存在于对话上下文里。

### 9.4 产物路径必须真实

`run-state.json` 中 artifact 的 `path` 必须指向真实存在的文件。

这条规则由：

- `scripts/dev_shelf_validate_run.py`

负责校验。

### 9.5 进入 completed 前必须自检

进入 `completed` 前，当前 run 应满足：

- validator 结果为 `passed`
- 没有 error
- 没有 warning
- 没有 pending gate
- 没有阻塞当前阶段的 unresolved item
- `review_report` 和 `final_summary` 已落盘

### 9.6 现有项目改造先分析

当任务是改造已有项目时，`requirement_confirmation_checklist` 通过后不应直接进入 `spec_drafting`。

运行状态应显式记录：

```text
project_context = existing_project
requires_existing_project_analysis = true
```

应先产出 `existing_project_analysis`，并至少写清：

- 当前项目路径
- 相关入口文件和模块
- 当前行为摘要
- 必须保持不变的行为
- 可能受影响范围
- 风险点和待确认问题
- 是否允许进入 spec

这个节点的作用是防止 agent 没读懂旧系统就把新项目流程硬套到旧代码上。

### 9.7 人工确认是硬门禁

`dev-shelf` 不允许 agent 生成一个阶段产物后自动进入下一阶段。

当前强制门禁：

| 产物 | 未确认前禁止进入 |
| --- | --- |
| `existing_project_analysis` | `spec_drafting` |
| `spec` | `reuse_decision` 和后续阶段 |
| `reuse_decision` | `implementation_planning` 和后续阶段 |
| `execution_todo` | `execution` 和代码实现 |

当这些 artifact 的状态是 `draft` 或 `in_review` 时，`state_updater` 会创建 pending human gate，`router` 应返回 `wait_for_human`。只有 artifact 状态变成 `approved` 或 `done` 后，后续阶段才允许继续。

`execution_todo_json` 是 `execution_todo` 的机器可读 companion，不新增人工确认门禁；它应跟随已确认的 Markdown 待办生成，用于降低 execution 阶段的上下文读取成本。

## 10. 当前边界

当前 `dev-shelf` 已经能完成一条本地文件系统 run 的闭环。

但它还没有做：

- 自动调用模型
- Web UI
- 数据库存储
- 多 run 汇总查询
- 多人协作锁
- 完整自动测试套件
- 跨仓库发布或安装机制

这些不是当前失败点，而是明确的后续边界。

## 11. 下一步建议

现在不要急着继续加大功能。

更稳的下一步是：

1. 为 `dev_shelf_validate_run.py` 补最小测试样例。
2. 给 `dev_shelf_emit_event.py` 补 2 到 3 个常用命令示例。
3. 增加 `.gitignore`，排除 `__pycache__/`。
4. 再跑第二条全新的小 run，验证这套流程不是只对 `dev_shelf_runs` 生效。

当前最重要的结论：

```text
dev-shelf 已经有了第一条 completed run。
从现在开始，它不是想法验证，而是可以继续迭代的运行框架。
```
