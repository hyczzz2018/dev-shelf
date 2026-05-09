# dev-shelf 使用说明（中文）

`dev-shelf` 是一个面向 AI 协作开发的“能力书架”。

它不是最前置入口。

在你的工作流里，更合理的顺序应该是：

1. 开发者先描述想法或需求
2. AI 先帮助开发者梳理需求
3. AI 产出一份需求确认清单
4. 开发者拿这份确认清单去组内讨论，或自行确认这一版需求
5. 需求拍板后，再进入 `dev-shelf`
6. 由 `dev-shelf` 负责写 spec、判断复用、生成执行待办，并推进实现

换句话说，`dev-shelf` 的职责不是“帮你想需求”，而是“在需求已经被确认到当前轮次可推进之后，帮你稳定推进开发”。

## Agent 触发规则

如果用户说了类似下面的话，agent 应优先进入对话式 intake，而不是直接写代码，也不要先把内部命令抛给用户：

- “我想用 dev-shelf 创建新项目”
- “用 dev-shelf 帮我启动一个新功能”
- “按 dev-shelf 流程开始一个需求”
- “我想用 dev-shelf 改造现有项目”
- “按 dev-shelf 改一下这个老项目”
- “用 dev-shelf 做重构/改造”

这时默认参考：

- `playbooks/agent-new-project-intake-zh.md`

### 默认动作

1. 先问最少必要信息，只问项目代号和粗略需求
2. agent 自己推断任务类型
3. agent 给出：
   - 建议分类
   - 一句话判断依据
   - 该类型简介
   - 一个确认问题
4. 如果用户还没确认分类，先按 `general` 启动
5. agent 同时判断项目上下文：`new_project`、`existing_project` 或 `unknown`
6. agent 在后台创建需求草稿、run-state 和首个 execution packet
7. 只把路径、当前状态和下一步告诉用户

如果用户明确是在改造已有项目，agent 还应额外收集三类信息：

- 现有项目路径
- 已知相关文件
- 必须保持不变的行为

如果用户还不知道其中某项，可以先写“待确认”，不要阻塞启动。

现有项目改造有一个额外门禁：需求确认后不应直接进入 spec，应先产出 `existing_project_analysis`。这个节点用于防止 AI 没读懂旧系统入口、当前行为和兼容性边界就乱写 spec 或直接改代码。

注意：`task_type` 只说明任务性质，不负责决定是否进入旧项目分析。只有 run-state 中 `requires_existing_project_analysis = true` 时，才强制进入 `existing_project_analysis`。

人工确认是硬门禁，不是建议：

- `existing_project_analysis` 未确认，不允许写 spec。
- `spec` 未确认，不允许写复用判断或执行待办。
- `reuse_decision` 未确认，不允许拆执行待办。
- `execution_todo` 未确认，不允许修改项目代码。

详细规则见：

- `docs/human-confirmation-gates-zh.md`

### 返回给用户时的约束

返回内容应尽量短，只说这些：

- 需求草稿保存在哪里
- run 目录保存在哪里
- 当前任务类型是 `tentative` 还是 `confirmed`
- 下一步 agent 准备做什么，或需要用户确认什么

不要把：

- intake JSON 原样贴给用户
- 后台执行命令原样贴给用户
- 一长串参数让用户自己填

## 如何启动整套流程

第一步不需要先提模板名，也不需要先说“进入哪一层”。

更自然的启动方式，就是直接把你要做的事讲出来，再明确告诉 AI：先帮你梳理需求，不要直接写代码。

可以直接这样说：

### 场景 1：刚有一个想法

“我要做一个 XXX，请根据 `dev-shelf` 先帮我梳理一下需求。先不要写代码，也不要直接出 spec，先帮我理清这个功能是给谁用的、要解决什么问题、业务流程怎么走、这期做什么不做什么。”

### 场景 2：想拿去组内讨论

“我要做一个 XXX，请根据 `dev-shelf` 先帮我梳理需求，并整理成一版需求确认清单，方便我拿去组内讨论。先不要写代码，不要直接拆待办，也不要直接出 spec。”

### 场景 3：已经讨论过一轮

“这版需求已经基本确认了，请根据 `dev-shelf` 继续往后推进，先帮我出 spec，再拆执行待办。”

### 场景 4：改造已有项目

“我想用 `dev-shelf` 改造现有项目。先帮我梳理需求，再分析旧系统。不要直接写 spec，也不要直接改代码。”

### 一个最通用的启动句式

如果你不想每次都组织太多话，可以直接用这一句：

“我要做一个 XXX，请根据 `dev-shelf` 先帮我梳理需求，先不要写代码，也不要直接出 spec。”

在这个入口里，任务类型不需要你先自己选。更合理的方式是：

1. 你先把需求讲出来
2. AI 自己判断这更像 `feature`、`automation`、`structured-llm-app` 还是别的类型
3. AI 给出一行判断依据和类型简介
4. AI 再问你“是不是这一类”
5. 如果你还没确认，先按 `general` 启动，后续再切换

## 当前完整链路

当前从零创建项目时，建议的完整链路是：

`原始想法 -> requirements-drafting-template -> requirement-confirmation-checklist -> 讨论/确认 -> dev-shelf -> spec -> execution-todo -> 实现`

改造已有项目时，应走这个链路：

`原始想法 -> requirements-drafting-template -> requirement-confirmation-checklist -> 讨论/确认 -> existing_project_analysis -> 人工确认 -> spec -> 人工确认 -> reuse_decision -> 人工确认 -> execution-todo -> 人工确认 -> 实现`

其中 `existing_project_analysis` 应明确“是否允许进入 spec”。如果结论是“暂不进入 spec”，应继续分析旧系统，而不是强行推进设计或代码修改。

进入实现后，建议把真实运行文件统一放进：

- `runs/<run_id>/run-state.json`
- `runs/<run_id>/packets/`
- `runs/<run_id>/events/`
- `runs/<run_id>/artifacts/`

其中项目级文档类 artifact 仍优先放在：

- `docs/<project_slug>/<run_id>/`

## 当前定位

当前版本的正确定位是：**需求确认后的开发协作入口**。

它主要解决下面这些问题：

- 需求已经拍板后，接下来应该先走哪条流程
- 现有项目改造时，先读懂旧系统再写 spec
- 当前任务适合参考哪个 skill
- 哪些模板应该先产出
- 哪些旧模式可以复用，哪些不能硬套
- spec 完成后如何再拆成执行待办

## 进入书架前的前置动作

在进入 `dev-shelf` 前，建议先完成下面两步：

- 用 `templates/requirements-drafting-template-zh.md` 梳理需求
- 用 `templates/requirement-confirmation-checklist-zh.md` 产出需求确认清单

至少应明确：

- 用户是谁
- 用户遇到了什么问题
- 想得到什么结果
- 本次范围做什么，不做什么
- 是否涉及模型判断
- 主流程是否已经说顺
- 是否已经完成组内讨论，或者开发者确认这版可直接继续

如果这些还说不清，不建议直接进入书架。

## 建议使用顺序

当需求已经被确认后，再按这个顺序使用：

1. 先看 `catalog/`，判断任务类型和推荐入口
2. 再看 `playbooks/`，确认本次任务的推进顺序
3. 再进入 `skills/`，加载当前任务对应的 skill
4. 需要产出文档时，从 `templates/` 里直接拿模板
5. 需要机器可读约束时，再看 `schemas/`
6. 如果是现有项目改造，先产出 `existing_project_analysis`
7. 再形成 spec 和复用判断
8. 再用执行待办模板拆分开发任务
9. 最后进入开发实现
10. 需要示例代码、附件或辅助资源时，再去 `assets/`

## 目录职责

### `catalog/`

书架目录区。

负责回答：

- 当前任务属于什么类型
- 当前应该优先看 skill、playbook 还是模板
- 当前需求是否已经达到可进入书架的程度

### `skills/`

技能书区。

这里放具体 skill，每个子目录相当于一本书。

每本书应该尽量明确：

- 适用场景
- 推荐流程
- 可复用边界
- 参考模板
- 参考代码或范例

### `playbooks/`

流程编排区。

这里负责两类事情：

- 进入书架前，如何从想法走到需求确认
- 进入书架后，如何从已确认需求走到 spec、待办和实现

### `templates/`

模板区。

这里包含三层模板：

- 需求梳理模板
- 需求确认清单模板
- 进入书架后的推进模板，例如现有项目分析、spec、复用判断、实施计划、执行待办

### `schemas/`

结构化契约区。

这里不负责解释流程，而是负责把流程里的关键对象收成机器可读结构，例如：

- shelf manifest
- run state
- 标准 stage id
- 标准 artifact id

### `assets/`

辅助资产区。

适合放：

- 示例输入输出
- 模板附件
- 脚本
- 截图或结构图

## 当前已收录内容

- 目录索引与任务分流说明
- 需求梳理模板
- 需求确认清单模板
- 需求阶段边界说明
- 需求确认前后的两段 playbook
- 第一批通用推进模板
- 第一本文档化 skill：`structured-llm-app`
- 第一版 machine-readable schemas：manifest 与 run state

## 维护原则

为了避免书架职责失焦，后续只建议往里放两类内容：

- 需求确认之后会稳定反复使用的流程、模板和模式
- 已经在真实项目里证明可复用的工程方法

不建议把这些直接放进书架：

- 很前置的头脑风暴记录
- 还没整理清楚的模糊想法
- 还没确认的零散需求碎片

## 一句话理解

`dev-shelf` 不是“灵感收纳盒”，而是“需求确认完成后的开发导航层”。
