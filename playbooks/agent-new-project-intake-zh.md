# Agent 项目启动与现有项目改造流程

当用户说类似下面的话时，进入这个流程：

- “我想用 dev-shelf 创建新项目”
- “用 dev-shelf 帮我启动一个新功能”
- “按 dev-shelf 流程开始一个需求”
- “我想用 dev-shelf 改造现有项目”
- “按 dev-shelf 改一下这个老项目”
- “用 dev-shelf 做重构/改造”

这个流程的目标是：让开发者只回答问题，不需要手动拼命令。

## 1. Agent 先问的最小问题

先只问 2 个必要问题，不要一次性问太多。

1. 项目代号是什么？建议用英文、数字、下划线或短横线，例如 `dev_shelf_runs`
2. 这个项目最初想解决什么问题？可以很粗糙，不需要一次说清

如果用户已经说清了其中某些项，不要重复问。任务类型不要在第一轮就要求用户自己选择。

如果用户明确是在改造已有项目，除了上面 2 个问题，还要额外询问 3 个上下文问题：

1. 现有项目路径是什么？
2. 你已知哪些相关文件、入口或模块？
3. 哪些现有行为必须保持不变？

如果用户还不知道，可以先写“待确认”，不要阻塞启动。不要因为这三项不完整就直接跳过流程，但后续在进入 spec 前必须补 `existing_project_analysis`。

## 2. Agent 先自己推断任务类型，再向用户确认

Agent 应基于需求草稿和 `catalog/task-routing-zh.md`，先做一次任务类型初判。

返回给用户时，至少包含四件事：

1. 当前建议分类，例如 `feature`
2. 一句话判断依据
3. 这一类任务的简短说明
4. 一个确认问题，例如“如果你认可，我就按这个类型继续；如果拿不准，我也可以先按 general 启动”

如果用户确认了：

- `task_type_status = confirmed`
- `task_type = 建议分类`

如果用户还没确认，或者只想先继续：

- `task_type_status = tentative`
- `suggested_task_type = 建议分类`
- `task_type = general`

这样做的原因是：

- AI 可以先给出方向判断
- 人保留最终拍板
- 分类不阻塞启动
- 在分类未确认前，run 先按 `general` 路由，避免过早绑定错误流程

如果用户表达的是“现有项目改造”“老项目重构”“在已有项目上修 bug 或加功能”，优先在 `feature`、`refactor`、`bugfix`、`automation` 中判断。当前信息不足时，可以先建议 `general`，但要在 notes 中记录这是现有项目改造信号。

同时要把“任务类型”和“项目上下文”分开记录：

- `task_type` 回答这次要做什么，例如 `feature`、`bugfix`、`refactor`
- `project_context` 回答这是新项目还是已有项目，例如 `new_project`、`existing_project`、`unknown`
- `requires_existing_project_analysis` 回答进入 spec 前是否必须先分析旧项目

不要只因为 `task_type = feature` 就自动进入现有项目分析。只有用户语义明确是改造已有项目，或 agent 已建议并得到用户认可时，才把 `requires_existing_project_analysis` 设为 `true`。

## 3. Agent 生成 intake JSON

把用户回答整理成一份临时 JSON，字段如下：

```json
{
  "schema_version": "1.0",
  "project_name": "用户可读项目名",
  "project_slug": "machine_readable_slug",
  "request_summary": "一句话摘要",
  "requirement_draft": "用户原始想法和补充回答整理后的草稿",
  "task_type": "general",
  "suggested_task_type": "feature",
  "task_type_status": "tentative",
  "task_type_reason": "这是在现有项目上扩展一段能力，更像 feature。",
  "task_type_description": "feature 适合在现有项目中新增能力、扩展流程或补齐一段功能链路。",
  "project_context": "existing_project",
  "requires_existing_project_analysis": true,
  "mode": "standard",
  "constraints": [],
  "notes": [
    "现有项目路径：待确认",
    "已知相关文件：待确认",
    "必须保持不变的行为：待确认"
  ]
}
```

注意：

- `request_summary` 只是一句话索引
- 完整需求必须放进 `requirement_draft`
- 不要要求用户自己写 JSON
- 不要让用户自己运行初始化命令
- `task_type` 是当前生效分类；如果任务分类还没确认，应该先写成 `general`
- `suggested_task_type` 记录 AI 的建议分类
- `task_type_status` 用来标记当前只是“暂定”还是“已确认”
- `project_context` 记录项目上下文，不能用 `task_type` 代替
- `requires_existing_project_analysis` 是现有项目分析门禁，只有它为 `true` 时才强制走 `existing_project_analysis`
- 现有项目改造的路径、相关文件和保持不变的行为可以先放入 `notes`
- “不破坏现有行为”这类硬约束应放入 `constraints`

## 4. Agent 后台执行

Agent 应把 intake JSON 写到临时文件，然后后台运行：

```bash
python3 scripts/dev_shelf_start_project.py --intake /tmp/dev-shelf-intake.json --pretty
```

脚本会自动创建：

- `docs/<project_slug>/<run_id>/requirement-draft.md`
- `runs/<run_id>/run-state.json`
- `runs/<run_id>/packets/0001-execution-packet.json`
- `runs/<run_id>/packets/0001-execution-packet.md`
- `runs/<run_id>/events/`
- `runs/<run_id>/artifacts/`

现有项目改造启动后，需求确认清单通过之前仍按常规需求确认流程推进。需求确认清单通过之后，不应直接进入 spec，应先按 `template.existing-project-analysis` 产出 `existing_project_analysis`。

产出 `existing_project_analysis` 后必须停止等待人工确认。人工确认通过前，不允许继续生成 spec、todo 或修改代码。后续同样遵守：

- `spec` 产出后必须等待人工确认
- `reuse_decision` 产出后必须等待人工确认
- `execution_todo` 产出后必须等待人工确认
- `execution_todo` 确认前禁止代码实现

## 5. Agent 返回给用户的内容

不要把内部命令原样丢给用户。

只返回：

- 需求草稿保存在哪里
- 本次 run 保存在哪里
- 当前任务分类是已确认还是暂定
- 下一步需要用户确认什么，或者 AI 准备执行什么

示例：

```text
已创建 dev-shelf run。

最初需求草稿已保存到：
docs/dev_shelf_runs/requirement-draft.md

本次运行目录：
runs/run_dev_shelf_runs_20260413000000

AI 初步建议任务类型为：
feature

当前先按 general 启动，后续你确认后我再切到对应类型。

下一步我会根据 execution packet 生成需求确认清单，生成后再给你确认。
如果这是现有项目改造，需求确认后会先做 existing_project_analysis，再决定是否进入 spec。
```

## 6. 后续推进

后续 agent 应按这个循环工作：

1. 运行 `dev_shelf_runner.py`
2. 读取 execution packet
3. 加载 packet 里要求的 references
4. 生成指定 artifact
5. 生成 state event
6. 用 runner 或 state updater 写回状态
7. 给用户展示需要确认的内容

开发者只负责回答问题和确认关键节点。

对于现有项目改造，agent 在 `existing_project_analysis` 阶段必须先读用户给出的项目路径和相关文件，并把未知项明确写成“待确认”。如果分析结论不是“可以进入 spec”，不要继续生成 spec 或执行代码修改。
