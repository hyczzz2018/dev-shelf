# AI Coding 工作台开发方向 v0.1

## 1. 文档目的

这份文档用于给新的开发上下文交接当前方向。

当前结论：

```text
不直接使用 OpenClaw。
借鉴 OpenClaw 的 Gateway / AgentSession / Event / Skill 思路。
底层 coding agent 优先使用 pi-coding-agent。
dev-shelf 继续负责 AI coding 的流程治理、阶段产物、人工门禁和审计。
最终目标是做一个多人协作的 AI Coding 工作流水线。
```

这不是当前 `dev-shelf` 小 demo 的简单扩展，而是下一阶段产品方向。

## 2. 背景

`dev-shelf` 当前已经证明了一个想法：

```text
AI coding 不能只是临时聊天。
它需要需求确认、阶段产物、人工门禁、状态推进和审计留痕。
```

当前单智能体版本的 `dev-shelf` 已经能表达：

- 需求草稿
- 需求确认清单
- 现有项目分析
- spec
- 复用判断
- 执行待办
- 人工确认点
- run-state
- events
- execution packet
- artifact 浏览

演示后，新的方向变成：

```text
把 dev-shelf 从单人终端流程，升级成团队级 AI Coding 工作台。
```

团队成员的主要操作入口不再是终端，而是网页工作台。

## 3. 为什么不能直接用 OpenClaw

组内已经明确：

```text
不能直接使用 OpenClaw。
```

原因可能来自企业合规、依赖控制、部署边界或内部技术选型要求。

但 OpenClaw 的架构仍然值得借鉴，尤其是：

- Gateway 层
- AgentSession 生命周期
- 页面 / 外部渠道和 coding agent 的通信方式
- agent 事件流
- 工具调用事件
- skill 机制
- workspace 绑定
- 会话持久化

所以我们的策略是：

```text
不引入 OpenClaw 作为依赖。
参考它的架构思想，自己实现面向 AI Coding 的工作台 Gateway。
```

## 4. 关键比喻

当前理解可以用这个比喻表达：

| 比喻 | 技术对应 |
| --- | --- |
| 指挥室 | 网页工作台 |
| 作战规则 | dev-shelf 流程治理 |
| 机甲 | pi-coding-agent / coding agent runtime |
| 驾驶员 | OpenAI / Anthropic / Gemini 等模型 provider |
| 手脚 | read / write / edit / bash 等工具 |
| 战场 | workspace |
| 作战记录 | events / logs / artifacts / audit |

一句话：

```text
工作台是指挥室，pi-coding-agent 是机甲，模型是驾驶员，dev-shelf 是作战规则和审计体系。
```

## 5. 总体架构

目标架构：

```text
┌────────────────────────────────────┐
│ Web 工作台                           │
│ 项目 / 任务 / 看板 / 确认 / 产物 / 日志 │
└──────────────────┬─────────────────┘
                   │
                   ▼
┌────────────────────────────────────┐
│ 业务后端                             │
│ 用户 / 项目 / 任务 / 权限 / API        │
└──────────────────┬─────────────────┘
                   │
                   ▼
┌────────────────────────────────────┐
│ 自研 Agent Gateway                   │
│ session / message / event / stream   │
│ adapter / workspace / cancellation   │
└──────────────────┬─────────────────┘
                   │
                   ▼
┌────────────────────────────────────┐
│ pi-coding-agent                      │
│ SDK / RPC / CLI                       │
│ read / write / edit / bash tools      │
└──────────────────┬─────────────────┘
                   │
                   ▼
┌────────────────────────────────────┐
│ 模型 Provider                        │
│ OpenAI Codex / OpenAI API / Claude 等 │
└────────────────────────────────────┘

同时，业务后端和 Agent Gateway 都要接入：

┌────────────────────────────────────┐
│ dev-shelf Workflow Core              │
│ run-state / artifact / gate / event  │
│ router / execution packet / audit    │
└────────────────────────────────────┘
```

## 6. 各模块职责

### 6.1 Web 工作台

工作台是团队成员的主要入口。

它负责：

- 创建项目
- 创建任务
- 查看任务看板
- 查看我的任务
- 查看等待我确认的任务
- 查看任务当前阶段
- 查看 agent 实时输出
- 查看中间产物
- 在页面确认阶段产物
- 查看审计记录
- 查看最终总结

页面应该尽量使用人能看懂的词：

- 当前阶段
- 当前状态
- 等待谁确认
- 本阶段产物
- 下一步建议
- AI 正在做什么
- 哪些代码被改了
- 谁确认过

页面不应该直接暴露太多内部词：

- run-state
- router
- packet
- manifest
- gate id

这些内部词可以存在于工程层，但不应该成为主要用户语言。

### 6.2 业务后端

业务后端负责企业协作对象。

核心对象：

```text
Project
Task
Run
Workspace
AgentSession
Artifact
Gate
Event
User
Role
```

它负责：

- 保存项目
- 保存任务
- 保存任务和 run 的绑定关系
- 保存任务和 workspace 的绑定关系
- 保存任务和 agent session 的绑定关系
- 处理页面确认
- 处理权限
- 读取和展示 artifact
- 记录审计事件
- 调用 Agent Gateway

### 6.3 自研 Agent Gateway

这是我们需要重点实现的部分。

它不是 OpenClaw，但要借鉴 OpenClaw 的思想。

它负责：

- 创建 agent session
- 恢复 agent session
- 给 agent 发送消息
- 接收 agent 流式输出
- 接收 agent tool events
- 记录 agent turn
- 处理任务取消
- 处理超时
- 管理并发
- 绑定 workspace
- 限制 agent 权限
- 把 agent 结果写回 task events

第一版不要做复杂多 agent 调度。

第一版只需要支持：

```text
一个 task
一个 workspace
一个 agent session
一个 dev-shelf run
```

### 6.4 pi-coding-agent

pi-coding-agent 是底层 coding agent 执行能力。

它负责：

- 和模型 provider 交互
- 根据模型决策调用工具
- 读文件
- 写文件
- 编辑文件
- 执行命令
- 保持 session
- 输出事件

重要理解：

```text
模型本身不会读写文件。
读写文件的是 pi-coding-agent 提供的工具层。
```

所以调用链是：

```text
后端 / Gateway
-> pi-coding-agent session
-> 模型决定调用 read / edit / write / bash
-> pi 在 workspace 内执行工具
-> 工具结果返回给模型
-> 继续下一轮
```

### 6.5 dev-shelf Workflow Core

dev-shelf 不负责直接和模型聊天。

dev-shelf 负责流程治理。

它应该逐步从脚本项目升级成工作台后端可调用的流程核心。

它负责：

- 判断任务情景
- 选择流程 lane
- 定义当前阶段
- 定义当前允许动作
- 生成或校验阶段产物
- 管理人工确认点
- 阻止 agent 跳过确认
- 记录事件
- 生成 execution packet
- 支持审计和复盘

核心原则仍然是：

```text
规则覆盖情景，约束服务效率。
```

## 7. 核心对象关系

建议对象关系：

```text
Project
  └── Task
        ├── Run
        ├── Workspace
        ├── AgentSession
        ├── Artifacts
        ├── Gates
        └── Events
```

解释：

- `Project`：团队项目空间
- `Task`：类似 Jira issue 的协作任务
- `Run`：dev-shelf 流程实例
- `Workspace`：该任务隔离出来的代码工作区
- `AgentSession`：该任务绑定的 pi-coding-agent 会话
- `Artifacts`：需求确认清单、现有项目分析、spec、待办等
- `Gates`：人工确认点
- `Events`：状态变更、人工确认、agent 输出、工具调用、阶段切换等

## 8. 典型任务流程

### 8.1 页面创建任务

开发者在页面输入：

```text
项目：codex-workbench
任务：把 dev-shelf 工作台改成只读监控台，并增加自动刷新
任务类型建议：feature
项目上下文：existing_project
流程强度：standard
```

页面提交到后端。

### 8.2 后端创建任务资源

后端创建：

```text
Task
Run
Workspace
AgentSession record
```

同时初始化 dev-shelf run：

```text
runs/<run_id>/run-state.json
docs/<task_slug>/requirement-draft.md
packets/0001-execution-packet.md
events/
artifacts/
```

### 8.3 Gateway 启动 agent

Gateway 调用 pi-coding-agent。

给 agent 的初始上下文应该包括：

```text
task_id
run_id
workspace_path
dev_shelf_root
current_stage
allowed_action
artifact_paths
human_gate_rules
```

Agent 必须加载 dev-shelf 规则。

### 8.4 agent 生成需求确认清单

agent 产出：

```text
docs/<task_slug>/requirement-confirmation.md
```

然后状态进入：

```text
等待人工确认
```

页面展示：

- 当前阶段：需求确认
- 待确认项：需求确认清单
- 产物预览：requirement-confirmation.md
- 操作：确认 / 驳回 / 评论

### 8.5 页面确认

开发者在页面点击确认。

后端写入 dev-shelf event：

```json
{
  "event_type": "artifact_status_changed",
  "actor": "human",
  "artifact_id": "requirement_confirmation_checklist",
  "artifact_status": "approved"
}
```

然后后端通过 Gateway 给同一个 agent session 发送：

```text
需求确认清单已人工确认通过。
请按 dev-shelf 当前 run-state 继续下一阶段。
不要跳过现有项目分析。
```

### 8.6 agent 继续下一阶段

如果是现有项目改造，agent 进入：

```text
existing-project-analysis
```

产出：

```text
docs/<task_slug>/existing-project-analysis.md
```

然后再次等待确认。

后续依次进入：

```text
spec
reuse-decision
execution-todo
execution
review
final-summary
```

## 9. dev-shelf 的流程通道

后续多人工作台不能只有一条流程。

仍然沿用 dev-shelf 的核心理念：

```text
Scenario -> Lane -> Required Artifacts -> Human Gates -> Exit Criteria
```

中文：

```text
开发情景 -> 流程通道 -> 必要产物 -> 人工门禁 -> 退出条件
```

建议保留这些 lane：

| Lane | 适用场景 |
| --- | --- |
| strict | 高风险改造、新模块、影响多个系统 |
| standard | 普通功能开发、已有项目中等改造 |
| light | 小功能、小范围修改 |
| patch | UI 微调、文案、小交互、高频反馈 |

多人工作台中，每个任务可以走不同 lane。

关键是：

```text
并行的是任务，受控的是流程。
```

## 10. 第一版 MVP 范围

第一版不要做完整企业平台。

只验证一个最小闭环：

```text
页面创建任务
-> 后端创建 dev-shelf run
-> 后端创建 workspace
-> Gateway 启动 pi-coding-agent session
-> agent 生成 requirement-confirmation.md
-> 页面展示产物
-> 页面点击确认
-> 后端写 event
-> Gateway 发送继续消息给同一个 session
-> agent 生成 existing-project-analysis.md 或 spec.md
```

第一版必须证明：

- 页面能创建任务
- 后端能启动 agent
- agent 能在 workspace 里工作
- agent 能产出 dev-shelf artifact
- 页面能展示 artifact
- 页面确认能推动同一个 session 继续
- 所有关键动作有 event 留痕

## 11. 第一版暂不做

第一版不要做：

- 复杂多 agent 调度
- 自动 PR 合并
- 企业 SSO
- 完整权限模型
- 多仓库大规模并发
- 自研完整 agent runtime
- 复杂报表
- 复杂 WebSocket 协议
- 自动代码合并策略
- 长期分支治理

这些是后续阶段。

## 12. 技术路线建议

### 12.1 pi-coding-agent 集成方式

优先调研两种方式：

#### SDK 方式

后端直接创建 pi AgentSession。

优点：

- 控制力强
- 事件更完整
- 更适合长期平台化

缺点：

- 后端需要适配 pi 的技术栈
- 初始集成成本较高

#### RPC / CLI 方式

后端启动 pi-coding-agent 进程，通过 RPC、JSONL 或 stdout/stderr 通信。

优点：

- 原型快
- 和主后端语言解耦
- 更适合第一版验证

缺点：

- 进程管理需要自己做
- 异常恢复和并发管理更复杂
- 事件结构可能需要二次封装

建议：

```text
先用 RPC / CLI 做 spike。
如果闭环成立，再评估 SDK 集成。
```

### 12.2 dev-shelf 服务化方向

当前 dev-shelf 以脚本和文件为主。

后续建议拆成：

```text
dev-shelf-core
  workflow rules
  lane rules
  artifact schemas
  gate rules
  event reducer
  router
  packet generator

dev-shelf-server
  REST API
  task/run/artifact/gate/event 管理

dev-shelf-skill
  给 pi-coding-agent 使用的 SKILL.md
  描述流程规则、产物路径、门禁要求
```

## 13. 安全和审计原则

企业 AI coding 不能只考虑“能不能跑”。

必须考虑：

- agent 能读哪些目录
- agent 能写哪些目录
- agent 能不能执行 shell
- shell 命令是否需要审批
- 每次文件修改是否有 diff
- 每次人工确认是否有 actor 和时间
- 每个 artifact 是谁产出的
- 每个阶段为什么能进入下一步
- 哪个 session 做了哪些操作
- 失败后如何回放和复盘

第一版也要保留这些字段的设计空间。

## 14. 和当前 dev-shelf 的关系

当前 dev-shelf 仍然有价值。

不要推翻。

它是未来工作台的流程内核雏形：

- `run-state.json` 可以演变成数据库里的 run state
- `events/` 可以演变成 event log 表
- `artifacts/` 可以演变成 artifact 表和文件存储
- `packets/` 可以演变成 agent 的执行指令
- `schemas/manifests/` 可以演变成 workflow rules
- `display-labels.zh.json` 可以继续作为中文术语映射基础

当前脚本可以逐步服务化，而不是一次性重写。

## 15. 下一步建议

新上下文里优先做这几件事：

1. 研究本地 `/home/hyc/projects/openclaw` 中 Gateway / pi 集成方式，仅作参考，不引入依赖。
2. 研究 pi-coding-agent 的 SDK / RPC / CLI 哪种最适合第一版集成。
3. 设计自研 Agent Gateway 的最小接口。
4. 设计 Task / Run / AgentSession / Artifact / Event 的最小数据模型。
5. 做一个 spike：

```text
页面或后端发起任务
-> 调用 pi-coding-agent
-> 生成一个 dev-shelf requirement-confirmation.md
-> 页面或后端读取并展示
-> 模拟确认后继续生成下一阶段产物
```

## 16. 一句话总结

```text
我们不使用 OpenClaw，但借鉴它的 Gateway 架构；
用 pi-coding-agent 提供 AI 编程执行能力；
用 dev-shelf 提供企业级流程治理和审计；
最终做一个多人协作的 AI Coding 工作流水线。
```

