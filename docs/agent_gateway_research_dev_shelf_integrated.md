# 自研 Agent Gateway 调研 v2：以 dev-shelf 现有实现为主轴

调研日期：2026-04-22

## 1. 修正后的核心结论

上一版研究主要从 OpenClaw 和 pi-coding-agent 的通信机制出发，容易把 Gateway 设计成“类 OpenClaw 的 agent 控制层”。结合 dev-shelf 当前实现后，结论需要调整：

> 自研 Gateway 不应该成为新的流程引擎。dev-shelf 已经有流程内核，Gateway 应该是“AI 执行适配层 + 实时事件桥 + dev-shelf 脚本编排调用方”。

当前企业环境不能直接使用 OpenClaw，所以 OpenClaw 只能作为实现方式参考。真正的产品主轴应是 dev-shelf：

- dev-shelf 负责 task/run/stage/artifact/human gate/event/packet。
- Gateway 负责把网页工作台、业务后端和 pi-coding-agent 接到 dev-shelf 的运行闭环上。
- pi-coding-agent 负责真正执行 AI coding、读写工作区、产生文本流和工具事件。
- Web 工作台负责展示 run、artifact、pending gate、agent stream，并提交人工确认。

最重要的设计边界：

- 不要在 Gateway 里重做 dev-shelf 的状态机。
- 不要让 Gateway 直接改 `run-state.json`。
- 不要让 agent 自己越过人工门禁。
- 不要把 OpenClaw 的全量 Gateway 平台能力一次性复刻进来。

## 2. dev-shelf 当前已经具备什么

dev-shelf 不是 prompt 集合，也不是单个 coding skill。当前实现已经是一套轻量开发运行框架：

```text
对话入口 + 流程约束 + 状态机 + 事件流 + 执行包 + 产物归档
```

目录分层清晰：

| 层级 | 目录 | 当前职责 |
| --- | --- | --- |
| 方法层 | `catalog/`、`playbooks/`、`templates/`、`skills/` | 给 agent 提供任务分流、流程手册、输出模板和可复用技能 |
| 契约层 | `schemas/` | 定义 run-state、state-event、manifest、intake |
| 运行时层 | `scripts/` | 创建 run、路由、生成 execution packet、写事件、更新状态、校验 run |
| 实例层 | `docs/`、`runs/` | 保存真实任务文档、运行轨迹、事件、packet、artifact |
| 展示层 | `schemas/display-labels.zh.json`、`scripts/dev_shelf_explain_state.py` | 把内部状态翻译成中文摘要 |

这说明 Gateway 的首要任务不是“定义流程”，而是“把现有流程服务化、实时化、agent 化”。

## 3. dev-shelf 的核心对象

### 3.1 Project Intake

`project-intake` 是从用户对话里整理出的新任务启动输入。

关键字段：

- `project_name`
- `project_slug`
- `request_summary`
- `requirement_draft`
- `task_type`
- `suggested_task_type`
- `task_type_status`
- `project_context`
- `requires_existing_project_analysis`
- `mode`

当前实现：

- schema: `schemas/project-intake.schema.json`
- 入口脚本: `scripts/dev_shelf_start_project.py`

Gateway 不应要求用户手填 JSON。业务后端或 agent 可以从页面表单/对话里生成 intake，再调用 dev-shelf 启动 run。

### 3.2 Run State

`run-state.json` 是一次 run 的当前事实索引。

它回答：

- 当前处于哪个 stage。
- 当前 status 是什么。
- 哪些 artifact 已生成。
- 哪些 human gate 待确认。
- 哪些 unresolved item 阻塞流程。
- 下一步允许进入哪里。

关键字段：

- `run_id`
- `task_type`
- `task_type_status`
- `project_context`
- `requires_existing_project_analysis`
- `current_stage`
- `status`
- `selected_units`
- `artifacts`
- `human_gates`
- `next_allowed`
- `history`

对应 schema：

- `schemas/run-state.schema.json`

Gateway 应只读取 run-state，用于展示和判断是否可以继续执行；写入必须通过 event/state_updater。

### 3.3 State Event

`state-event` 表示“刚刚发生了什么”，是更新 run-state 的唯一可信原因。

当前 event 类型：

- `artifact_status_changed`
- `gate_status_changed`
- `stage_entered`
- `rollback_requested`
- `task_type_classified`

对应 schema：

- `schemas/state-event.schema.json`

当前脚本：

- `scripts/dev_shelf_emit_event.py`
- `scripts/dev_shelf_state_updater.py`

Gateway 的确认、产物状态、阶段推进，都应该生成标准 event，再交给 state updater。

### 3.4 Shelf Manifest

manifest 描述一个可调用单元，例如 template、playbook、skill。

它包含：

- 什么时候触发。
- 需要哪些输入。
- 应产出哪些输出。
- 是否有 human gate。
- 推荐下一步。
- references to load。

当前 manifest 位于：

- `schemas/manifests/`

已存在的真实 manifest：

- `template.requirements-drafting`
- `template.requirement-confirmation-checklist`
- `template.existing-project-analysis`
- `playbook.new-project-from-confirmed-requirement`
- `template.spec`
- `template.reuse-decision`
- `template.execution-todo`

Gateway 不需要理解每个阶段的业务细节，只需要把 runner 生成的 execution packet 交给 agent。

### 3.5 Execution Packet

execution packet 是“下一轮 AI 应该怎么做”的任务说明书。

当前由：

- `scripts/dev_shelf_runner.py`
- `scripts/dev_shelf_manifest_executor.py`

生成并写入：

- `runs/<run_id>/packets/000N-execution-packet.json`
- `runs/<run_id>/packets/000N-execution-packet.md`

packet 里包含：

- `decision_type`
- `ready`
- `target`
- `references_to_load`
- `inputs`
- `outputs_to_produce`
- `state_event_on_draft`
- `state_event_on_approved`
- `human_gate`
- `execution_instructions`

这对 Gateway 非常关键：Gateway 给 pi-coding-agent 的 prompt 不应该临时拼流程规则，而应主要围绕最新 execution packet 构造。

## 4. dev-shelf 当前运行闭环

当前从用户需求到 completed 的本地文件系统闭环：

```text
用户提出需求
-> agent 生成 intake
-> dev_shelf_start_project 创建 docs + run-state + first packet
-> dev_shelf_runner 读取 run-state
-> dev_shelf_router 判断下一步
-> dev_shelf_manifest_executor 生成 execution packet
-> agent 按 packet 产出 artifact
-> dev_shelf_emit_event / state_updater 写回 event 和 run-state
-> runner 生成下一轮 packet
-> 一直到 completed
```

更短：

```text
需求 -> run-state -> execution packet -> agent 产物 -> state event -> 新 run-state
```

这条链路里缺的是自动模型调用和实时工作台，不是状态机。

## 5. dev-shelf 当前强门禁

`docs/human-confirmation-gates-zh.md` 和脚本实现都明确：人工确认是硬门禁。

当前强制门禁：

| 产物 | 未确认前禁止进入 |
| --- | --- |
| `existing_project_analysis` | `spec_drafting` |
| `spec` | `reuse_decision` 和后续阶段 |
| `reuse_decision` | `implementation_planning` 和后续阶段 |
| `execution_todo` | `execution`、代码修改和后续阶段 |

实现细节：

- `dev_shelf_router.py` 会在 pending gate 或 active artifact 状态下返回 `wait_for_human`。
- `dev_shelf_state_updater.py` 会在 artifact 变为 `draft` / `in_review` 时创建 pending gate。
- artifact 状态变为 `approved` / `done` 后，state_updater 会同步 gate 为 approved。
- `dev_shelf_wait_for_confirmation.py` 和 `dev_shelf_resume_run.py` 支持确认写回后的自动续跑 packet。

因此 Gateway 的 agent 控制必须遵守：

- packet 出现 `stop_after_outputs = true` 时，agent 产出 artifact 后必须停止。
- Gateway 不能因为 pi 还在同一 session 中，就自动发送下一阶段 prompt。
- 只有业务后端写入 human approval event 并重新 runner 后，Gateway 才能把新 packet 发给同一个 agent session。

## 6. dev-shelf 当前边界

当前 dev-shelf 已经有：

- 本地 run 目录规范。
- run-state schema。
- state event schema。
- manifest schema。
- router。
- runner。
- manifest executor。
- event emitter。
- state updater。
- wait/resume 脚本。
- run validator。
- 已完成样例 run：`runs/run_dev_shelf_runs_20260413032613/`，校验通过。

当前 dev-shelf 还没有：

- 自动调用模型。
- Web UI 内置执行能力。
- 数据库存储。
- 多 run 汇总服务。
- 多人协作锁。
- 跨仓库 agent session 管理。
- 实时 agent 事件流。

这正是自研 Gateway 应填补的空白。

## 7. OpenClaw 和 pi-coding-agent 放在什么位置

### 7.1 OpenClaw 的可借鉴点

OpenClaw 证明了一条可行通信链路：

```text
Browser Control UI
-> Gateway WebSocket req/res/event
-> Gateway method handler
-> embedded pi-coding-agent
-> Gateway event broadcast
-> Browser UI
```

值得借鉴：

- WebSocket `req/res/event` 帧模型。
- connect handshake 返回 methods/events/snapshot。
- request response 只表示“已受理”，长任务结果走 event stream。
- agent text/tool/lifecycle event 归一化后广播。
- active run 使用 abort controller。
- UI 通过 sessionKey/runId 过滤事件。

不应直接照搬：

- pairing/device token/multi-node/plugin 管理。
- 完整 chat/session/admin method 表。
- OpenClaw 的自有聊天抽象替代 dev-shelf run。

### 7.2 pi-coding-agent 的接入点

第一版建议用 pi RPC JSONL：

```text
pi --mode rpc
```

Gateway 通过 stdin/stdout 交互：

- `prompt`
- `follow_up`
- `steer`
- `abort`
- `get_state`
- `get_messages`

pi 输出事件：

- `message_update`
- `tool_execution_start`
- `tool_execution_update`
- `tool_execution_end`
- `agent_start`
- `agent_end`
- `turn_start`
- `turn_end`
- `queue_update`
- `compaction_start/end`

这些事件应被 Gateway 归一化为工作台事件，但不等同于 dev-shelf state event。两类事件必须分开。

## 8. 重新定义自研 Gateway 的职责

结合 dev-shelf 当前实现后，Gateway 应拆成四层职责。

### 8.1 DevShelf Orchestrator

负责调用 dev-shelf 现有脚本或等价 Python 模块：

- 创建 run：`dev_shelf_start_project.py`
- 路由并生成 packet：`dev_shelf_runner.py --write-packet-pair`
- 写 artifact event：`dev_shelf_emit_event.py artifact --apply`
- 写 stage event：`dev_shelf_emit_event.py stage --apply`
- 等待确认后续跑：复用 `dev_shelf_resume_run.py` 的逻辑或直接调用模块函数
- 校验 run：`dev_shelf_validate_run.py`

这一层不能绕过 event 直接改 run-state。

### 8.2 Agent Session Manager

负责把一个 dev-shelf run 绑定到一个 pi session：

- `agent_session_id`
- `run_id`
- `project_slug`
- `workspace_path`
- `dev_shelf_root`
- `current_packet_path`
- `pi_rpc_process`
- `pi_session_file`
- `status`
- `active_turn_id`
- `model`
- `allowed_tools`

关键原则：

- run-state 是流程事实。
- agent session 是执行上下文。
- 两者通过 `run_id` 和 `current_packet_path` 绑定。

### 8.3 Pi Adapter

负责和 pi RPC 进程通信：

- spawn `pi --mode rpc`
- 发送 prompt/follow_up/abort。
- 解析 response/event。
- 把 pi event 转成 Gateway runtime event。
- 维护进程生命周期、stderr、timeout。

第一版不要把 pi event 直接写成 dev-shelf state event。pi event 是执行日志；dev-shelf state event 是流程状态证据。

### 8.4 Event Bridge

负责把两类事件推给 Web 工作台：

1. Agent runtime event
   - assistant delta
   - thinking delta
   - tool start/update/end
   - agent start/end
   - error/abort

2. DevShelf workflow event
   - run-state changed
   - latest packet changed
   - artifact changed
   - gate waiting
   - gate approved/rejected
   - stage entered

前端应该同时看到“agent 正在做什么”和“dev-shelf 流程推进到哪里”。

## 9. 建议的系统架构

```text
┌──────────────────────────────┐
│ Web Workbench                │
│ - run list/detail            │
│ - artifact preview           │
│ - pending gate decision      │
│ - live agent stream          │
└──────────────┬───────────────┘
               │ REST + SSE 或 WebSocket
┌──────────────▼───────────────┐
│ Business Backend             │
│ - auth / team boundary       │
│ - task API                   │
│ - dev-shelf read API         │
│ - gate decision API          │
└──────────────┬───────────────┘
               │ internal API
┌──────────────▼───────────────┐
│ Agent Gateway                │
│ - DevShelf Orchestrator      │
│ - Agent Session Manager      │
│ - Pi RPC Adapter             │
│ - Event Bridge               │
└──────┬───────────────┬───────┘
       │               │
       │ scripts/modules
       │               │ JSONL
┌──────▼────────┐ ┌────▼────────────────┐
│ dev-shelf     │ │ pi-coding-agent RPC │
│ run-state     │ │ prompt/tool/events  │
│ events        │ └────┬────────────────┘
│ packets       │      │ provider API
│ artifacts     │ ┌────▼───────────────┐
└───────────────┘ │ Model Provider      │
                  └────────────────────┘
```

## 10. 关键流程设计

### 10.1 创建任务并启动 run

```text
1. 用户在 Web 工作台输入项目代号、粗略需求、项目上下文。
2. 业务后端构造 project intake。
3. DevShelf Orchestrator 调用 dev_shelf_start_project。
4. dev-shelf 生成 requirement-draft、run-state、first packet。
5. Gateway 创建 AgentSession，绑定 run_id 和 first packet。
6. Gateway 把 first packet 转成 pi prompt。
7. pi 开始执行，事件实时推给前端。
```

注意：`dev_shelf_start_project.py` 当前会生成需求草稿和第一轮 execution packet，但不会调用模型。这正好是 Gateway 接管的边界。

### 10.2 agent 按 packet 产出 artifact

Gateway 给 pi 的 prompt 应包含：

- dev-shelf root。
- run id。
- run-state 路径。
- execution packet JSON/Markdown 路径。
- 本轮必须读取的 references。
- 本轮 outputs_to_produce。
- artifact 目标路径。
- 完成后必须生成的 state event 模板。
- 如果有 human gate，明确产出 artifact 后停止。

agent 完成后，Gateway 应做两步：

1. 确认目标 artifact 文件存在。
2. 调用 `dev_shelf_emit_event.py artifact --actor ai --artifact-status draft --apply` 写回状态。

之后 runner/router 会判断是否等待人工确认。

### 10.3 命中 human gate

如果 runner 返回 `wait_for_human`：

```text
Gateway:
  - 标记 AgentSession = waiting_gate
  - 不再向 pi 发送下一阶段 prompt
  - 推送 gate.waiting 给 Web 工作台

Web:
  - 展示 artifact
  - 展示 gate label / required_for_stage / decision_note
  - 提供 approve / reject
```

这个状态下，pi session 可以保持，但不应继续跑。

### 10.4 人工确认后继续同一个 agent session

批准流程：

```text
1. Web 提交 approve。
2. 业务后端校验 gate 仍 pending。
3. DevShelf Orchestrator 写 artifact_status_changed approved event。
4. state_updater 更新 run-state。
5. runner 重新 route 并写下一轮 packet。
6. Gateway 读取新 packet。
7. Gateway 向同一个 pi session 发送 follow_up 或 prompt。
8. pi 继续执行下一阶段。
```

推荐给 pi 的继续消息：

```text
人工确认已写回。
请读取最新 run-state 和最新 execution packet。
继续执行 packet 指向的下一步。
不要复用旧 packet。
如果新 packet 仍要求等待人工确认，则只报告状态，不要推进。
```

这保留了同一 pi session 的上下文，又确保流程依据来自最新 dev-shelf 文件。

### 10.5 拒绝或退回

拒绝流程不能简单给 agent 发“继续修改”。

应该：

1. 写 `artifact_status_changed rejected` 或 gate rejected event。
2. state_updater 将 run 置为 blocked 或保留待修订状态。
3. runner 生成 blocked/rework packet。
4. Gateway 把 blocked packet 或修订指令发送给 pi。

这样退回原因会进入 dev-shelf history，而不是只留在聊天上下文里。

## 11. 事件模型：必须区分两类 event

### 11.1 Gateway Runtime Event

用于实时 UI 展示和 agent 审计，不直接改变 run-state。

建议字段：

```json
{
  "event_id": "agevt_...",
  "run_id": "run_...",
  "agent_session_id": "ags_...",
  "turn_id": "turn_...",
  "seq": 12,
  "type": "agent.tool",
  "source": "pi-rpc",
  "payload": {}
}
```

类型：

- `agent.lifecycle`
- `agent.delta`
- `agent.thinking`
- `agent.tool`
- `agent.error`
- `agent.aborted`
- `agent.idle`

### 11.2 DevShelf State Event

用于改变 run-state，必须符合 `schemas/state-event.schema.json`。

例如：

```json
{
  "schema_version": "1.0",
  "event_type": "artifact_status_changed",
  "actor": "ai",
  "artifact_id": "spec",
  "artifact_status": "draft",
  "path": "docs/project/spec.md",
  "produced_by": "template.spec"
}
```

原则：

- Gateway runtime event 可以很多、很细。
- dev-shelf state event 必须少而准，只记录流程事实。
- 页面可展示两者，但 run-state 只能由 state event 推进。

## 12. API 建议

结合 dev-shelf 当前实现，API 不应从“chat”出发，而应从 run 出发。

### 12.1 面向 Web 工作台的 API

```http
POST /api/dev-shelf/tasks
GET  /api/dev-shelf/runs
GET  /api/dev-shelf/runs/{run_id}
GET  /api/dev-shelf/runs/{run_id}/events
POST /api/dev-shelf/runs/{run_id}/agent-session
POST /api/dev-shelf/runs/{run_id}/agent-session/start
POST /api/dev-shelf/runs/{run_id}/agent-session/abort
POST /api/dev-shelf/runs/{run_id}/human-gates/{gate_id}/decision
```

`GET /events` 第一版可用 SSE：

```text
event: agent.delta
data: {"run_id":"run_x","delta":"...","seq":12}

event: agent.tool
data: {"run_id":"run_x","tool_call_id":"...","phase":"start","name":"read"}

event: dev_shelf.gate_waiting
data: {"run_id":"run_x","gate_id":"spec_approval","artifact_id":"spec"}

event: dev_shelf.packet_changed
data: {"run_id":"run_x","packet_path":"runs/.../0003-execution-packet.json"}
```

### 12.2 Gateway 内部 API

```http
POST /gateway/runs/{run_id}/sessions
POST /gateway/sessions/{agent_session_id}/run-packet
POST /gateway/sessions/{agent_session_id}/abort
GET  /gateway/sessions/{agent_session_id}/state
GET  /gateway/sessions/{agent_session_id}/events
```

`run-packet` 应只接收 packet path 或 packet id，不直接接收自由 prompt。这样 Gateway 的执行始终锚定 dev-shelf。

## 13. 数据模型建议

在 dev-shelf 现有文件模型外，Gateway 需要自己的运行期索引。

```text
AgentSession
  id
  run_id
  project_slug
  dev_shelf_root
  workspace_path
  pi_backend = rpc
  pi_pid
  pi_session_file
  current_packet_path
  status = starting | running | waiting_gate | idle | aborted | failed | closed
  model
  allowed_tools
  created_at
  updated_at

AgentTurn
  id
  agent_session_id
  run_id
  packet_path
  input_prompt_hash
  status
  started_at
  ended_at

GatewayEvent
  id
  run_id
  agent_session_id
  turn_id
  seq
  type
  source_type
  payload
  created_at
```

这些数据不替代 dev-shelf 的 run-state；它们只记录 agent runtime。

第一版可以先用文件存储：

```text
runs/<run_id>/agent/
  sessions/<agent_session_id>.json
  events/000001-agent-delta.jsonl
  turns/<turn_id>.json
```

但需要避免污染 dev-shelf 现有 `events/`，因为那是 state event 目录。建议 runtime event 放 `runs/<run_id>/agent-events/` 或 Gateway 自己的数据目录。

## 14. Prompt 生成原则

Gateway 给 pi 的 prompt 应该“窄而硬”，以 packet 为核心。

建议结构：

```text
你正在执行 dev-shelf run。

dev_shelf_root: ...
run_id: ...
run_state: runs/<run_id>/run-state.json
execution_packet_json: runs/<run_id>/packets/000N-execution-packet.json
execution_packet_md: runs/<run_id>/packets/000N-execution-packet.md

执行规则：
1. 先读取 execution packet。
2. 只执行 packet 指向的 target。
3. 只产出 outputs_to_produce 中列出的 artifact。
4. 使用 packet 中的 references_to_load。
5. 产物完成后不要自行进入下一阶段。
6. 如果 stop_after_outputs 为 true，产物完成后停止，等待人工确认。
7. 不要直接编辑 run-state.json。
8. 需要更新流程状态时，只说明应写入的 state event，由 Gateway/后端写回。
```

为什么不让 agent 自己写 event：

- 可以降低 agent 越权推进风险。
- 可以让 Gateway 校验 artifact 真实存在后再写 event。
- 可以保持 human actor 与 ai actor 边界清晰。

## 15. 对上一版方案的修订

上一版建议“REST 命令 + SSE 事件流 + pi RPC”。这个仍然成立，但要调整出发点。

原理解：

```text
Browser -> Backend -> Gateway -> pi -> model
```

修订后：

```text
Browser
-> Backend
-> dev-shelf run API / gate API
-> Agent Gateway
-> dev-shelf runner/packet
-> pi-coding-agent
-> dev-shelf event/run-state
-> Browser
```

核心差异：

- Gateway 的输入不应是任意 chat message，而应是 dev-shelf execution packet。
- Gateway 的输出不应只是 assistant message，而应包括 artifact、state event、run-state 更新和 agent runtime event。
- 人工确认后的继续不应是“继续聊”，而应是“读取新 packet 后继续执行同一 run”。

## 16. MVP 切分

### 阶段 1：服务化 dev-shelf 控制循环

目标：

- 用后端 API 包装现有脚本能力。
- 支持创建 run、读取 run、写 gate decision、runner 生成 packet。

验收：

- 页面能创建 run。
- 页面能看到 run-state、artifact、pending gate、latest packet。
- approve 后 `events/` 新增标准 state event。
- `run-state.json` 更新。
- `packets/` 新增下一轮 packet。

这个阶段不需要 pi。

### 阶段 2：接入 pi RPC 执行 packet

目标：

- 实现 PiRpcAdapter。
- 创建 AgentSession。
- 把 latest packet 转成 prompt。
- 显示 text/tool stream。
- agent 产出 artifact 后 Gateway 写 draft event。

验收：

- 一个 run 能由 pi 产出 `requirement_confirmation_checklist` 或 `spec`。
- Gateway 写入 `artifact_status_changed draft`。
- router 返回 `wait_for_human`。
- 前端看到 gate。

### 阶段 3：人工确认后同 session 继续

目标：

- approve 写回 dev-shelf。
- runner 写新 packet。
- Gateway 给同一 pi session 发 follow_up。

验收：

- spec approved 后，同 session 进入 reuse_decision。
- execution_todo approved 前不修改代码。
- abort 可中止当前 agent turn。

### 阶段 4：运行期审计与恢复

目标：

- runtime events 持久化。
- agent session 可恢复/关闭。
- run validator 接入 completed 前检查。

验收：

- 服务重启后能看到历史 agent event。
- active session 异常退出被标记 failed。
- completed 前 `dev_shelf_validate_run.py` passed。

## 17. 关键风险和约束

- 事件目录污染：不要把 pi tool stream 写进 dev-shelf `events/`，否则会混淆 state event。
- 直接改 run-state：Gateway/后端必须通过 event/state_updater 写回。
- agent 越过门禁：prompt 约束不够，后端状态机必须阻止。
- 多进程并发：同一 run 需要 session lock，避免两个 agent 同时写 artifact。
- artifact path 安全：相对路径按 dev-shelf root 解析，绝对路径必须在允许 root 内。
- 现有项目改造：`requires_existing_project_analysis = true` 时，必须先产出并确认 `existing_project_analysis`。
- 任务类型：`task_type_status = tentative` 时先按 `general` 路由，不要过早加载特定 skill。
- UI 表达：用户界面应显示中文状态，不直接暴露内部 enum。

## 18. 最终建议

自研 Gateway 的第一性原理不是“复刻 OpenClaw”，而是：

> 把 dev-shelf 已有的文件系统流程内核，升级为可被 Web 工作台和 pi-coding-agent 共同驱动的企业级 AI Coding 运行时。

落地顺序建议：

1. 先把 dev-shelf 脚本控制循环服务化。
2. 再让 Gateway 执行最新 execution packet，而不是自由 chat。
3. 再接 pi RPC 的实时事件和工具流。
4. 人工确认后只通过 dev-shelf event/runner 生成新 packet，再让同一 agent session 继续。
5. OpenClaw 只借鉴通信协议、事件桥和 session 管理，不引入也不照搬其产品抽象。

