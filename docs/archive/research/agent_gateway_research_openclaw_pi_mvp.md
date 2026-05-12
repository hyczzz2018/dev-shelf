# 自研 Agent Gateway 调研：OpenClaw 与 pi-coding-agent 参考

调研日期：2026-04-22

## 1. 结论

基于 `AI-CODING-WORKBENCH-DIRECTION-v0.1-zh.md` 的方向，当前大前提是各企业环境不能直接使用 OpenClaw。因此自研 Gateway 必须是独立实现，OpenClaw 只能作为本地研究样本，用来借鉴它的 Gateway / AgentSession / Event / Skill 实现方式，并用 pi-coding-agent 作为底层 coding agent 执行引擎。

建议第一版自研 Gateway 采用：

- Web 工作台与业务后端：继续以 dev-shelf 的任务、run、阶段产物、人工门禁为核心。
- 业务后端与 Agent Gateway：用明确的 task/run/session 接口连接，不让前端直接操作 agent 进程。
- Agent Gateway 与 pi-coding-agent：先走 RPC JSONL 子进程模式做 spike；闭环成立后，再评估是否切 SDK。
- 前端实时通信：MVP 优先用 REST 命令 + SSE 事件流；如果要更像 OpenClaw 的控制台体验，再升级为 WebSocket `req/res/event` 协议。

核心判断：不是 OpenClaw 技术上不适合，而是企业使用约束决定了不能把它作为依赖或运行组件接入。OpenClaw 的 Gateway 很完整，但它包含配对、设备 token、插件、多节点、会话目录、聊天体验等大量平台能力。dev-shelf 当前更需要的是“把一个任务稳定绑定到一个 agent session，并把 agent 事件、产物、人工确认接回流程治理”。因此第一版应选择最小可交付的自研子集，优先复刻通信、会话和事件这些关键机制。

## 2. 参考来源

本次调研参考了以下本地文件：

- `AI-CODING-WORKBENCH-DIRECTION-v0.1-zh.md`
- `/home/hyc/projects/openclaw/src/gateway/server.impl.ts`
- `/home/hyc/projects/openclaw/src/gateway/server/ws-connection/message-handler.ts`
- `/home/hyc/projects/openclaw/src/gateway/protocol/schema/frames.ts`
- `/home/hyc/projects/openclaw/src/gateway/server-methods.ts`
- `/home/hyc/projects/openclaw/src/gateway/server-methods-list.ts`
- `/home/hyc/projects/openclaw/src/gateway/server-methods/chat.ts`
- `/home/hyc/projects/openclaw/ui/src/ui/gateway.ts`
- `/home/hyc/projects/openclaw/ui/src/ui/app-gateway.ts`
- `/home/hyc/projects/openclaw/ui/src/ui/controllers/chat.ts`
- `/home/hyc/projects/openclaw/ui/src/ui/app-tool-stream.ts`
- `/home/hyc/projects/openclaw/src/agents/pi-embedded-runner/run/attempt.ts`
- `/home/hyc/projects/pi-mono/packages/coding-agent/docs/rpc.md`
- `/home/hyc/projects/pi-mono/packages/coding-agent/docs/sdk.md`
- `/home/hyc/projects/pi-mono/packages/coding-agent/src/modes/rpc/rpc-client.ts`

## 3. 方向文档给出的边界

方向文档已经给出清晰约束。这里的“不直接使用 OpenClaw”是企业侧使用限制，不是单纯的技术选型偏好：

- 不能直接使用 OpenClaw。
- 借鉴 OpenClaw 的 Gateway / AgentSession / Event / Skill 思路。
- 底层 coding agent 优先使用 pi-coding-agent。
- dev-shelf 继续负责流程治理、阶段产物、人工门禁和审计。
- MVP 是一个 task、一个 workspace、一个 agent session、一个 dev-shelf run 的闭环。

目标架构可以简化为：

```text
Web 工作台
  -> 业务后端
  -> 自研 Agent Gateway
  -> pi-coding-agent
  -> 模型 provider

业务后端和 Agent Gateway 同时写入/读取 dev-shelf 的 Workflow Core、run state、artifact 和 event log。
```

## 4. OpenClaw 如何让网页工作台和 AI 通信

OpenClaw 的通信链路是“浏览器 Control UI -> Gateway WebSocket -> Gateway method handler -> auto-reply/agent runner -> pi-coding-agent -> Gateway event broadcast -> 浏览器 UI”。

### 4.1 Gateway 服务启动

`startGatewayServer()` 创建 HTTP server、WebSocketServer、runtime state、request context，然后挂载 WebSocket handler。HTTP 部分负责控制台静态资源和少量 bootstrap 接口，AI 通信主体在 WebSocket 上。

OpenClaw 的 runtime state 中维护：

- 当前连接 clients
- broadcast 方法
- chat run 状态
- abort controller
- tool event recipients
- agent/session/config 等上下文

### 4.2 WebSocket 帧协议

OpenClaw 的协议是三类帧：

```ts
type RequestFrame = {
  type: "req";
  id: string;
  method: string;
  params?: unknown;
};

type ResponseFrame = {
  type: "res";
  id: string;
  ok: boolean;
  payload?: unknown;
  error?: unknown;
};

type EventFrame = {
  type: "event";
  event: string;
  payload?: unknown;
  seq?: number;
  stateVersion?: number;
};
```

这套协议的关键价值不是 WebSocket 本身，而是：

- request/response 通过 `id` 相关联。
- 服务端可以异步 push event。
- 事件有 `seq`，前端可以检查事件缺口。
- `connect` 握手返回服务端支持的 methods/events/snapshot。

### 4.3 握手流程

浏览器打开 WebSocket 后，Gateway 先发：

```json
{"type":"event","event":"connect.challenge","payload":{"nonce":"...","ts":...}}
```

浏览器收到 challenge 后发送：

```json
{
  "type": "req",
  "id": "client-req-id",
  "method": "connect",
  "params": {
    "protocol": "...",
    "client": "...",
    "role": "operator",
    "scopes": ["operator.read", "operator.write"],
    "caps": ["tool-events"],
    "auth": "..."
  }
}
```

服务端校验 protocol、role、scopes、origin、token/password/device auth、pairing 等，然后返回 hello：

```json
{
  "type": "res",
  "id": "client-req-id",
  "ok": true,
  "payload": {
    "protocol": "...",
    "server": {"version": "...", "connId": "..."},
    "features": {"methods": ["chat.send"], "events": ["chat", "agent"]},
    "snapshot": {},
    "auth": {"role": "operator", "scopes": []}
  }
}
```

自研 Gateway 的 MVP 不必复制这些认证细节，但可以保留“连接后返回 capability snapshot”的思想，方便前端按能力渲染。

### 4.4 前端发送消息

OpenClaw UI 中，聊天发送逻辑本质是：

```ts
client.request("chat.send", {
  sessionKey,
  message,
  deliver: false,
  idempotencyKey: runId,
  attachments,
});
```

历史记录走：

```ts
client.request("chat.history", { sessionKey, limit: 200 });
```

终止走：

```ts
client.request("chat.abort", { sessionKey, runId });
```

也就是说，浏览器不直接接触 agent，也不直接接触模型 provider。浏览器只认 Gateway method。

### 4.5 Gateway 执行 `chat.send`

`chat.send` handler 做了几件事：

1. 校验参数，解析 sessionKey、agentId、model、attachments。
2. 做 idempotency 防重。
3. 创建 `AbortController` 并登记到 `chatAbortControllers`。
4. 立刻响应 `{runId, status: "started"}`，避免 WebSocket request 被长任务阻塞。
5. 异步调用 `dispatchInboundMessage()`。
6. agent 运行期间把文本、工具、生命周期事件广播出去。
7. 完成后写 transcript，并广播 `chat` final/error。

这一点值得直接借鉴：命令请求只表示“已受理”，运行输出一定走事件流，不把长任务结果塞进同步 response。

### 4.6 OpenClaw 如何接入 pi-coding-agent

OpenClaw 支持 CLI provider 和 embedded pi provider。嵌入式路径会调用 pi-coding-agent 的 SDK：

```ts
createAgentSession({
  cwd: resolvedWorkspace,
  agentDir,
  authStorage,
  modelRegistry,
  model,
  thinkingLevel,
  tools,
  customTools,
  sessionManager,
  settingsManager,
  resourceLoader,
});
```

随后在同一个 active session 上提交 prompt：

```ts
await activeSession.prompt(effectivePrompt, { images });
```

OpenClaw 在这层加了很多平台能力，例如 system prompt override、resource loader、custom tools、client tools、prompt cache、compaction、yield、fallback、tool result guard 等。自研 Gateway 第一版不需要照搬这些复杂能力。

## 5. pi-coding-agent 对 Gateway 的可用接口

pi-coding-agent 有两条主要集成路径。

### 5.1 RPC / JSONL

RPC 模式启动方式：

```bash
pi --mode rpc [options]
```

通信模型：

- Gateway 向 stdin 写 JSONL command。
- pi 从 stdout 输出 JSONL response/event。
- command 可带 `id`。
- response 通过同一个 `id` 关联。
- event 异步输出，不绑定单个 response。

常用 command：

- `prompt`：发送用户提示。
- `steer`：运行中插入 steering message。
- `follow_up`：当前 agent 完成后追加下一条消息。
- `abort`：终止当前运行。
- `new_session`：新建 session。
- `get_state` / `get_messages`：读取状态和消息。
- `set_model` / `set_thinking_level`：切模型和 thinking level。
- `compact`：压缩上下文。
- `bash` / `abort_bash`：直接运行 shell 命令。

常用 event：

- `agent_start` / `agent_end`
- `turn_start` / `turn_end`
- `message_start` / `message_update` / `message_end`
- `tool_execution_start` / `tool_execution_update` / `tool_execution_end`
- `queue_update`
- `compaction_start` / `compaction_end`
- `extension_error`

`message_update.assistantMessageEvent.type === "text_delta"` 可映射为前端的 assistant delta；`tool_execution_*` 可映射为工具卡片事件。

### 5.2 SDK

SDK 方式直接在 Node/TypeScript 中创建 `AgentSession`：

```ts
const { session } = await createAgentSession({ cwd });

session.subscribe((event) => {
  // message_update / tool_execution_start / agent_end ...
});

await session.prompt("...");
```

SDK 的优势：

- 不需要管理子进程。
- 可直接定制 `ResourceLoader`、tools、skills、sessionManager、settingsManager。
- 更适合长期平台化和深度管控。

SDK 的代价：

- Gateway 必须更深地绑定 pi-coding-agent 的运行时和 Node 生态。
- 升级 pi 版本时，内部 API 兼容性风险更高。
- 自研 Gateway 初期会被工具、resource loader、session persistence 等细节拖慢。

### 5.3 推荐路径

第一版 spike 走 RPC / JSONL。理由：

- 方向文档已经倾向“先用 RPC / CLI 做 spike”。
- RPC 足够支持 prompt、follow-up、abort、事件流、工具事件。
- 和业务后端语言解耦。
- 能更快验证 dev-shelf 的任务流程、人工门禁、产物回写是否成立。

后续当我们需要自定义 tools、resource loader、skills 注入、精细权限、会话迁移时，再切到 SDK 或做双 adapter。

## 6. 自研 Agent Gateway 的 MVP 设计

### 6.1 职责边界

Agent Gateway 只做 agent runtime 编排，不替代 dev-shelf workflow：

- 创建/恢复 agent session。
- 绑定 task、run、workspace。
- 向 pi-coding-agent 发送 prompt / follow-up / steer / abort。
- 接收 pi 的流式 message/tool/lifecycle events。
- 归一化事件并持久化。
- 把关键状态回写给业务后端或 dev-shelf run state。
- 控制超时、并发、workspace allowlist、工具权限。

业务后端继续负责：

- task 创建和权限。
- dev-shelf run 创建。
- 阶段状态机。
- 人工确认 gate。
- 页面聚合 API。

### 6.2 第一版通信形态

推荐 MVP：

```text
Browser
  -> REST: create task / send message / approve gate / abort
  -> SSE: subscribe agent events

Backend
  -> Agent Gateway REST
  -> dev-shelf event/artifact store

Agent Gateway
  -> pi RPC JSONL child process
```

为什么不是第一版就做完整 WebSocket RPC：

- 前端到 Gateway 的“命令”并不高频，REST 足够。
- 真正高频的是 agent 输出，SSE 足够承载单向流。
- Gateway 的 request/response correlation 可以先停留在服务端内部。
- 后续如果要做多客户端控制台、在线 presence、pairing、多路 session，再引入 WebSocket `req/res/event`。

如果决定直接使用 WebSocket，也建议只保留 OpenClaw 协议的最小子集：

- `connect`
- `agent_session.create`
- `agent_session.send`
- `agent_session.abort`
- `task.gate.decide`
- push event: `agent.delta` / `agent.tool` / `agent.lifecycle` / `artifact.changed` / `gate.waiting`

不要第一版一次性复刻 OpenClaw 的 pairing、device token、多节点、插件市场、session admin 全量方法；这些能力可以在通信闭环成立后按需拆分借鉴。

### 6.3 MVP API

建议业务后端暴露给前端的 API：

```http
POST /api/tasks
GET  /api/tasks/:taskId
POST /api/tasks/:taskId/agent-sessions
POST /api/agent-sessions/:sessionId/messages
POST /api/agent-sessions/:sessionId/abort
GET  /api/agent-sessions/:sessionId/events
POST /api/tasks/:taskId/gates/:gateId/decision
```

其中 `/events` 用 SSE：

```text
event: agent.delta
data: {"session_id":"...","turn_id":"...","delta":"...","seq":12}

event: agent.tool
data: {"session_id":"...","tool_call_id":"...","phase":"start","name":"read","args":{}}

event: gate.waiting
data: {"task_id":"...","gate_id":"requirement_confirmation","artifact":"docs/.../requirement-confirmation.md"}
```

Gateway 内部可以有更窄的 API：

```http
POST /gateway/sessions
POST /gateway/sessions/:sessionId/prompt
POST /gateway/sessions/:sessionId/follow-up
POST /gateway/sessions/:sessionId/steer
POST /gateway/sessions/:sessionId/abort
GET  /gateway/sessions/:sessionId/events
GET  /gateway/sessions/:sessionId/state
```

### 6.4 数据模型

最小数据模型：

```text
Task
  id
  title
  status
  current_run_id

DevShelfRun
  id
  task_id
  run_path
  state

Workspace
  id
  task_id
  path
  allow_write_paths

AgentSession
  id
  task_id
  run_id
  workspace_id
  backend = "pi-rpc"
  pi_session_file?
  pi_pid?
  status = starting | idle | running | waiting_gate | aborted | failed | closed
  model
  allowed_tools
  created_at
  updated_at

AgentTurn
  id
  session_id
  input_message
  status
  started_at
  ended_at

AgentEvent
  id
  session_id
  turn_id
  seq
  type
  source_type
  payload
  created_at

HumanGate
  id
  task_id
  run_id
  stage
  artifact_path
  status = pending | approved | rejected
```

### 6.5 事件归一化

pi RPC event 到 Gateway event 的映射：

| pi event | Gateway event | 用途 |
| --- | --- | --- |
| `agent_start` | `agent.lifecycle` phase=start | 标记 session running |
| `agent_end` | `agent.lifecycle` phase=end | 标记 session idle，触发产物扫描 |
| `turn_start` | `agent.turn` phase=start | 记录 turn |
| `turn_end` | `agent.turn` phase=end | 结束 turn |
| `message_update` + `text_delta` | `agent.delta` | 前端追加 assistant 文本 |
| `message_update` + `thinking_delta` | `agent.thinking` | 可选展示 thinking 摘要或仅审计 |
| `tool_execution_start` | `agent.tool` phase=start | 展示工具调用卡片 |
| `tool_execution_update` | `agent.tool` phase=update | 展示工具输出增量 |
| `tool_execution_end` | `agent.tool` phase=end | 工具调用完成 |
| `queue_update` | `agent.queue` | 展示 follow-up / steer 队列 |
| `compaction_start/end` | `agent.compaction` | 展示上下文压缩状态 |
| `extension_error` | `agent.error` | 记录错误 |

注意：前端不要直接依赖 pi 的原始 event shape。Gateway 需要保留 `source_type` 和 `payload_raw` 以便排错，但前端消费稳定的 Gateway event。

## 7. dev-shelf 闭环方式

第一版任务流：

```text
1. 页面创建任务
2. 业务后端创建 dev-shelf run 和 workspace
3. 业务后端请求 Gateway 创建 AgentSession
4. Gateway 启动 pi RPC session，cwd 指向 workspace
5. Gateway 发送初始 prompt
6. agent 生成 requirement-confirmation.md
7. Gateway 在 agent_end 后扫描关键 artifact，发 artifact.changed / gate.waiting
8. 页面展示产物和确认按钮
9. 用户确认
10. 业务后端写 dev-shelf gate decision event
11. 业务后端请求 Gateway 给同一个 AgentSession 发 follow-up
12. agent 继续下一阶段
```

初始 prompt 应包含：

- task_id
- run_id
- workspace_path
- dev_shelf_root
- 当前阶段
- 要写入的 artifact 路径
- 人工门禁规则
- 明确要求到 gate 时停止，不要自行越过人工确认

人工确认后的 follow-up 示例：

```text
需求确认已通过。
请读取最新 dev-shelf run state 和 artifacts，继续进入下一阶段。
保持同一个 task/run/session 上下文，不要重建需求确认。
```

## 8. 安全和治理要求

MVP 也需要保留以下底线：

- Workspace allowlist：agent 的 cwd 必须在允许目录内。
- 写路径限制：第一版至少限制在当前 workspace 和 dev-shelf run artifact 目录。
- shell approval：高风险 shell 命令需要人工批准或直接禁用。
- session 并发：同一 task 默认只允许一个 running turn。
- timeout / abort：每个 turn 必须可取消。
- event audit：所有 prompt、tool、delta、final、abort、gate decision 都写入事件日志。
- secret redaction：日志里避免持久化 token、env secret、认证头。
- artifact producer：关键产物记录由哪个 agent session / turn 生成。
- gate enforcement：agent 不能仅靠 prompt 自律，后端状态机必须阻止越级推进。

## 9. 第一版明确不做的事

- 不能把 OpenClaw 当依赖或运行组件接入。
- 不一次性复刻 OpenClaw 全量 WebSocket protocol、pairing、device token、plugin/node 管理。
- 不让浏览器直接连接 pi RPC 进程。
- 不把 agent 最终结果放在同步 HTTP response 里等待。
- 不在第一版自研复杂 tool/plugin 系统。
- 不让 Gateway 取代 dev-shelf 的流程状态机。

## 10. 实施建议

### 阶段 1：pi RPC adapter spike

实现 `PiRpcAdapter`：

- spawn `pi --mode rpc`
- stdin 写 command JSONL
- stdout 解析 response/event JSONL
- response 用 request id 关联
- event 进入 Gateway event bus
- 支持 `prompt`、`follow_up`、`steer`、`abort`、`get_state`

验收：

- 可以启动一个 session。
- 可以发送 prompt。
- 前端能看到 text delta。
- 能看到 tool start/end。
- abort 可用。

### 阶段 2：AgentSession registry

实现 session registry：

- task/run/workspace/session 绑定。
- session 状态机。
- pi 子进程生命周期。
- event seq。
- JSONL event log 持久化。

验收：

- 服务重启后能读到历史 event。
- active session 异常退出能标记 failed。
- 同一 task 并发提交被拒绝或排队。

### 阶段 3：dev-shelf run 接入

实现：

- 创建 run/workspace。
- 初始 prompt 生成 `requirement-confirmation.md`。
- `agent_end` 后扫描 artifact。
- 触发 `gate.waiting`。
- 页面 approve 后写 gate event。
- Gateway 给同 session 发 follow-up。

验收：

- 从页面输入需求到需求确认产物展示。
- 人工确认后 agent 自动进入下一阶段。
- run/event/artifact 可审计。

### 阶段 4：评估 SDK 化

当需要以下能力时，再考虑 SDK：

- 自定义 dev-shelf tools。
- 更强的 ResourceLoader / Skill 注入。
- 更细粒度工具权限。
- 更好的 session fork/resume/import。
- 减少子进程管理成本。

## 11. 最小架构草图

```text
┌──────────────────────────────┐
│ Web Workbench                │
│ - task form                  │
│ - artifact viewer            │
│ - live agent stream          │
│ - human gate actions         │
└──────────────┬───────────────┘
               │ REST + SSE
┌──────────────▼───────────────┐
│ Business Backend             │
│ - task/run API               │
│ - gate decision              │
│ - auth                       │
│ - dev-shelf workflow state   │
└──────────────┬───────────────┘
               │ internal REST
┌──────────────▼───────────────┐
│ Agent Gateway                │
│ - AgentSession registry      │
│ - PiRpcAdapter               │
│ - event normalization        │
│ - timeout/abort/concurrency  │
│ - artifact/gate signal       │
└──────────────┬───────────────┘
               │ JSONL stdin/stdout
┌──────────────▼───────────────┐
│ pi-coding-agent RPC process  │
│ - prompt/follow_up/abort     │
│ - tool execution             │
│ - message/tool events        │
└──────────────┬───────────────┘
               │ provider API
┌──────────────▼───────────────┐
│ Model Provider               │
└──────────────────────────────┘
```

## 12. 最终建议

第一版目标不要定义成“做一个 OpenClaw 的兼容替代品”，而应定义成：

> 做一个企业可独立使用的 dev-shelf 原生 Agent Gateway，把 task/run/workspace/human gate 与 pi-coding-agent session 串成可审计、可中断、可恢复的最小 AI Coding 工作流；OpenClaw 只作为实现方式参考。

最短路径是：

1. 先实现 pi RPC adapter。
2. 再实现 AgentSession registry 和事件归一化。
3. 用 REST + SSE 接入 Web 工作台。
4. 跑通“需求输入 -> agent 生成 requirement-confirmation.md -> 人工确认 -> 同 session 继续下一阶段”。
5. 验证闭环后，再决定是否引入 WebSocket RPC 或 SDK 深度集成。
