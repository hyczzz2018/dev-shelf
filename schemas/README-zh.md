# schemas 目录说明

这个目录是 `dev-shelf` 的最小结构化层。

它的目标不是替代现有的 `catalog/`、`playbooks/`、`skills/`、`templates/`，而是把这些内容里最关键的运行信息收成机器可读对象，让后续流程编排、状态推进和自动校验有统一契约。

当前定义五类核心对象：

## 1. shelf manifest

用于描述书架里的一个可调用单元，例如：

- 一个 `skill`
- 一个 `playbook`
- 一个 `template`
- 一个 `catalog` 入口

它至少回答这些问题：

- 这个单元是什么
- 什么时候该用它
- 进入它之前需要什么
- 退出它之后应该产出什么
- 失败或分歧时应该回退到哪里

对应 schema：

- `schemas/shelf-manifest.schema.json`

## 2. run state

用于描述一次真实开发流程当前跑到哪里。

它至少回答这些问题：

- 当前是哪个项目 / 哪次运行
- 当前处于哪个阶段
- 已确认了什么
- 还有哪些阻塞项
- 哪些产物已经生成
- 哪个人工确认节点还没过
- 下一步允许进入哪些阶段

对应 schema：

- `schemas/run-state.schema.json`

## 3. state event

用于描述一次状态变更事件。

它不负责让 AI 自由推理，只负责把已经发生的事实结构化，例如：

- 某个 artifact 已生成或通过
- 某个人工确认 gate 已批准或拒绝
- 当前运行进入某个 stage
- 当前运行需要回退

对应 schema：

- `schemas/state-event.schema.json`

## 4. project intake

用于描述 agent 从用户对话里收集到的新项目启动信息。

它不是完整需求文档，而是创建项目 run 的最小输入：

- 项目名
- 项目目录代号
- 一句话摘要
- 初始需求草稿
- 当前生效任务类型
- AI 建议任务类型
- 任务类型是否已确认
- 项目上下文
- 是否需要现有项目分析
- workspace：`project_path`、允许读写路径、是否已确认
- 模式

对应 schema：

- `schemas/project-intake.schema.json`

## 5. execution todo JSON companion

用于把人工确认的 Markdown 执行待办同步成机器可读合同。

它不替代 `execution_todo` 的人工确认，只给 execution packet 和自动化工具一个更稳定的读取目标。

对应 schema：

- `schemas/execution-todo.schema.json`

## manifest 放在哪里

当前约定：

- schema 契约放在 `schemas/`
- 示例样例放在 `schemas/examples/`
- 真实会被调用的单元定义放在 `schemas/manifests/`
- 面向开发者的中文展示映射放在 `schemas/display-labels.zh.json`

## 展示映射

`schemas/display-labels.zh.json` 不改变底层 schema，也不参与 router 决策。

它只负责把内部术语翻译成人能直接理解的中文，例如：

- `run-state` -> 任务状态
- `wait_for_human` -> 等待人工确认
- `artifact` -> 阶段产物
- `execution packet` -> 下一步执行说明

脚本和 UI 应优先使用这份映射做展示，不要直接把内部字段暴露给开发者。

## 为什么要加这一层

现在仓库里的文档已经把流程讲清楚了，但规则大多还散落在自然语言里。

加上这层之后，`dev-shelf` 可以逐步从“AI 读文档推进流程”走向“AI 按状态和规则推进流程”。

也就是说：

- `catalog/`、`playbooks/`、`skills/`、`templates/` 继续负责人能读懂的说明
- `schemas/` 负责给程序和 agent 一个统一的数据契约

## 当前约定的阶段 ID

当前 v1 先收成下面这些标准阶段：

- `idea`
- `requirements_drafting`
- `requirement_confirmation`
- `discussion`
- `routing`
- `skill_selection`
- `confirmed_requirement`
- `reuse_decision`
- `spec_drafting`
- `spec_confirmation`
- `implementation_planning`
- `execution`
- `review`
- `completed`

如果后面接 LangGraph、状态机或者任务编排器，建议直接复用这些 stage id。

## 当前约定的标准产物

当前最常见的产物可以先统一成这些 `artifact_id`：

- `requirement_draft`
- `requirement_confirmation_checklist`
- `discussion_notes`
- `existing_project_analysis`
- `reuse_decision`
- `spec`
- `implementation_plan`
- `execution_todo`
- `execution_todo_json`
- `review_report`

这不是封死的列表，只是当前第一版默认约定。

其中 `existing_project_analysis` 用于改造已有项目时，在进入 spec 前先记录旧系统入口、相关模块、当前行为、必须保持不变的行为、影响范围和风险。`run-state.schema.json` 没有把 `artifact_id` 限死成枚举，因此新增这类稳定产物不需要修改 schema，只需要在 manifest 和文档约定里说明。

## workspace contract

`project-intake` 和 `run-state` 可以记录同一份最小 workspace：

- `workspace.project_path` 是后续 Agent Gateway / pi agent 的目标 cwd。
- `workspace.allowed_read_paths` 是真实项目读取范围。
- `workspace.allowed_write_paths` 是真实项目写入范围，允许为空。
- `workspace.confirmation_status` 缺省按 `unconfirmed` 处理。

workspace 未确认时，router 不允许进入会读取或写入真实项目的单元；进入 `execution` 前还必须同时满足 `execution_todo` 已人工确认。

现有项目改造的关键约定：

- 不应在需求确认后直接进入 spec。
- 不要只靠 `task_type` 推断是否需要旧项目分析。
- `project_context = existing_project` 或 `requires_existing_project_analysis = true` 才表示必须先走 `existing_project_analysis`。
- 应先产出 `existing_project_analysis`。
- 如果分析结论是“暂不进入 spec”，应继续补旧系统分析，而不是强行设计或改代码。

## 建议用法

1. 先为每个稳定会被反复调用的单元补一个 manifest
2. 每次新任务启动时创建一份 `run state`
3. 由 `entry_conditions`、`exit_conditions` 和 `human_gates` 控制阶段推进
4. 由 `artifacts`、`confirmed_items`、`unresolved_items` 记录当前轮次状态

当前已经补上的真实 manifest：

- `schemas/manifests/template.requirements-drafting.json`
- `schemas/manifests/template.requirement-confirmation-checklist.json`
- `schemas/manifests/template.existing-project-analysis.json`
- `schemas/manifests/playbook.new-project-from-confirmed-requirement.json`
- `schemas/manifests/template.spec.json`
- `schemas/manifests/template.reuse-decision.json`
- `schemas/manifests/template.execution-todo.json`

## 当前边界

这一层现在只是数据契约，还不是完整运行时。

也就是说，当前目录不负责：

- 直接执行图工作流
- 自动调用模型
- 自动落地到数据库

它先解决的是一件更基础的事：

把 `dev-shelf` 的“流程、规则、状态、产物”收成明确结构。

如果要在这层之上做最小路由，当前仓库已经补了一个辅助脚本：

- `scripts/dev_shelf_router.py`

如果要从真实任务创建初始 run state，当前仓库已经补了一个初始化脚本：

- `scripts/dev_shelf_init_run.py`

如果要把事件更新、路由和执行包生成串成一个控制循环，当前仓库已经补了一个 runner：

- `scripts/dev_shelf_runner.py`

如果要把 router 结果转成 AI 可执行的上下文包，当前仓库已经补了一个 manifest executor：

- `scripts/dev_shelf_manifest_executor.py`

manifest executor 生成的 execution packet 会包含：

- `context_policy`：本轮上下文加载策略，默认 `required_only`。
- `context_inputs.required`：默认必须读取的输入产物和本轮 reference。
- `context_inputs.optional`：只能说明原因后按需读取的补充材料。
- `context_inputs.audit_only`：默认只用于审计、debug、rollback 或复盘的材料，例如 `events/`。
- `context_inputs.forbidden_by_default`：默认禁止读取的历史材料，例如旧 packets 和未列入本轮上下文的 docs/runs 文件。

execution 阶段的 packet 会把 `execution_todo` 放入 required context，并把需求确认、现有项目分析、spec、复用判断降为 optional/on-demand 的补充材料。

如果要把执行结果写回运行状态，当前仓库已经补了一个状态更新脚本：

- `scripts/dev_shelf_state_updater.py`
