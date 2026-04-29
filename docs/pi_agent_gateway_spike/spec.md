# Spec：pi-agent-gateway-spike 最小技术验证

## 1. 项目目标

本轮要验证的不是一个完整 Gateway 平台，而是一条最小执行链是否成立：

`dev-shelf latest execution packet -> minimal Gateway -> pi --mode rpc -> runtime events / abort`

面向对象：

- `dev-shelf` 维护者
- 需要把 Gateway 接到 dev-shelf 的开发者
- 需要验证 Codex/OpenAI 配置接入方式的技术负责人

目标结果：

- Gateway 能消费现有 execution packet 和 workspace contract
- Gateway 能把 `workspace.project_path` 作为 pi agent cwd
- Gateway 能把 `allowed_read_paths` / `allowed_write_paths` 作为 runtime contract 输入边界
- Gateway 能启动 pi RPC、发送 prompt、接收 text/tool/lifecycle events、执行 abort
- Gateway 能验证 OpenAI API key 路径与 Codex 登录态路径
- Gateway 不重做流程治理，也不污染 dev-shelf state events

## 2. 任务范围

### 2.1 本期要做什么

- 新增一个最小 CLI 型 Gateway spike
- 读取指定 run 下最新 `*-execution-packet.json`
- 解析 packet 中的：
  - `workspace`
  - `agent_runtime_contract`
  - `execution_instructions`
  - `inputs`
  - `outputs_to_produce`
- 使用 `workspace.project_path` 作为 pi RPC cwd
- 通过 CLI 参数配置 provider / model / thinking
- 通过 pi 自身的环境变量、`auth.json` 或 `--api-key` 解析认证
- 向 pi 发送由 execution packet 约束的 prompt
- 订阅并落盘 pi 的 runtime events
- 支持 abort 当前运行
- 把 runtime event 落在独立 runtime log 目录
- 产出最小验证说明和验证步骤

### 2.2 本期明确不做什么

- 不做 Web UI
- 不做 HTTP / WebSocket 网关服务
- 不做多 session 管理
- 不做数据库
- 不做复杂认证与权限系统
- 不做完整 OpenClaw 协议兼容
- 不做 dev-shelf 自动续跑和自动回写状态
- 不修改现有 workspace contract
- 不把 provider 密钥写进 packet、run-state 或代码仓库

## 3. 技术形态

### 3.1 前端

本期不做前端。

### 3.2 后端

本期不做常驻服务。

最小形态采用单个 Python CLI，位于：

`spikes/pi_agent_gateway_spike/`

理由：

- `dev-shelf` 当前运行脚本主要是 Python
- 这轮只做本地技术验证，没必要引入 Node 服务或 WebSocket 层
- Python CLI 更容易直接消费本地 run 目录和 packet 文件

### 3.3 存储

- 输入来自现有 `runs/<run_id>/packets/*.json`
- runtime event log 输出到：
  - `runs/<run_id>/artifacts/pi-agent-gateway-spike/<session_id>/runtime-events.jsonl`
  - `runs/<run_id>/artifacts/pi-agent-gateway-spike/<session_id>/session-metadata.json`

注意：

- 这里是 `artifacts/`，不是 `events/`
- `events/` 只保留 dev-shelf state events

### 3.4 LLM 集成方式

本期采用 pi 的 RPC 模式，而不是 SDK。

启动方式：

```bash
pi --mode rpc [options]
```

最小需要支持的选项：

- `--provider <name>`
- `--model <pattern-or-id>`
- `--thinking <level>` 或 RPC `set_thinking_level`
- `--session-dir <path>` 或 `--no-session`

### 3.5 文件处理方式

Gateway 只读取已经存在的 packet / run 目录文件，不改写 schema 和 run-state。

路径规则：

- cwd 必须使用 packet 中的 `workspace.project_path`
- 真实项目读取边界来自 `allowed_read_paths`
- 真实项目写入边界来自 `allowed_write_paths`
- Gateway 本身写 runtime log 时不走 agent 写权限，而是写入 run `artifacts/`

## 4. 业务边界

### 4.1 模型负责什么

模型 / pi agent 负责：

- 消费 Gateway 发送的 prompt
- 执行工具调用与推理
- 产出 text/tool/lifecycle runtime events

### 4.2 模型不负责什么

必须由程序规则完成的部分：

- 解析最新 packet
- 解析 workspace contract
- 决定 cwd
- 决定 allowed paths
- 决定 runtime event 的落盘位置
- 决定哪些内容属于 dev-shelf state event
- 决定何时执行 abort

## 5. 页面或流程形态

### 5.1 最小执行流程

1. 操作者传入 `--run-id <run_id>`。
2. Gateway 在 `runs/<run_id>/packets/` 中选取编号最大的 `*-execution-packet.json`。
3. Gateway 读取 packet 中的 `workspace` 与 `agent_runtime_contract`。
4. 如果 `workspace.confirmation_status != confirmed`，Gateway 直接失败退出。
5. Gateway 根据本地启动参数生成 pi 启动命令：
   - `pi --mode rpc`
   - 可选附加 `--provider`、`--model`
6. Gateway 用 `workspace.project_path` 作为子进程 cwd 启动 pi。
7. Gateway 可先发送 `get_state` / `get_available_models` 做配置自检。
8. Gateway 根据 packet 生成 prompt，并发送 `prompt`。
9. Gateway 持续接收 stdout JSONL，区分 `response` 与 runtime `event`。
10. Gateway 把 runtime event 逐条写入 runtime log。
11. 如触发 abort，Gateway 先发送 RPC `abort`。
12. 若 pi 在超时内未停止，Gateway 终止子进程并记录兜底中止结果。

### 5.2 latest packet 解析规则

本期“latest execution packet”的定义收窄为：

- 由显式 `run_id` 指定的单个 run
- 仅在该 run 的 `packets/` 目录内选择编号最大的 packet JSON

本期不做：

- 跨 run 全局选择“最新”
- 自动猜测哪个 run 是当前活跃 run

### 5.3 provider / model 配置流程

Gateway 自身只承载非敏感配置：

- `provider`
- `model`
- `thinking`

敏感配置不进入 packet，也不进入 run-state。最小支持两条验证路径：

1. OpenAI API key 路径
   - Gateway 传 `--provider openai --model <id>` 或 `--model openai/<id>`
   - 密钥由 pi 从 `OPENAI_API_KEY`、`auth.json` 或 `--api-key` 解析

2. Codex 登录态路径
   - 本机先完成 pi 的 `/login` 登录
   - 登录态由 pi 保存在 `~/.pi/agent/auth.json`
   - Gateway 不直接管理 OAuth token
   - Gateway 在启动后通过 `get_available_models` / `get_state` 验证当前 provider/model 是否已就绪

注意：

- Codex 路径只作为本地个人开发验证路径，不作为生产部署结论
- Gateway 不硬编码 Codex 的最终模型清单，优先通过 pi 当前可用模型列表自检

## 6. 数据结构

### 6.1 输入数据

Gateway 直接消费 packet 的现有字段：

```json
{
  "run_id": "run_xxx",
  "target": "template.execution-todo",
  "workspace": {
    "project_path": "/home/hyc/projects/dev-shelf",
    "allowed_read_paths": [
      "/home/hyc/projects/dev-shelf",
      "/home/hyc/projects/pi-mono"
    ],
    "allowed_write_paths": [
      "/home/hyc/projects/dev-shelf/spikes"
    ],
    "confirmation_status": "confirmed"
  },
  "agent_runtime_contract": {
    "cwd": "/home/hyc/projects/dev-shelf",
    "workspace_confirmed": true,
    "execution_todo_confirmed": false,
    "can_read_project": true,
    "can_modify_project_code": false,
    "allowed_read_paths": [
      "/home/hyc/projects/dev-shelf",
      "/home/hyc/projects/pi-mono"
    ],
    "allowed_write_paths": [
      "/home/hyc/projects/dev-shelf/spikes"
    ]
  }
}
```

### 6.2 Gateway 本地配置

```json
{
  "run_id": "run_xxx",
  "provider": "openai",
  "model": "gpt-5.4",
  "thinking": "medium",
  "session_mode": "ephemeral",
  "abort_timeout_seconds": 5
}
```

说明：

- 不存放 API key
- 不复制 workspace 到新的配置文件中
- run_id 外的 packet 路径可作为调试输入，但不是默认主入口

### 6.3 runtime event envelope

Gateway 落盘时统一包装为：

```json
{
  "ts": "2026-04-22T08:30:00Z",
  "run_id": "run_xxx",
  "session_id": "pi-session-123",
  "stream": "runtime",
  "kind": "text|tool|lifecycle|response|stderr",
  "raw": {}
}
```

说明：

- `raw` 保存 pi 原始 event / response
- `kind` 是 Gateway 自己的最小分类，不代表 dev-shelf state event

## 7. API 设计

本期不做 HTTP API，只有 CLI 和 RPC command。

### 7.1 Gateway CLI

建议入口：

```bash
python3 spikes/pi_agent_gateway_spike/gateway_spike.py \
  --run-id run_xxx \
  --provider openai \
  --model gpt-5.4 \
  --thinking medium
```

建议参数：

- `--run-id`
- `--packet-json`
- `--provider`
- `--model`
- `--thinking`
- `--session-dir`
- `--no-session`
- `--abort-after-seconds`，仅用于技术验证

规则：

- `--run-id` 与 `--packet-json` 至少一个必填
- 同时存在时，以 `--packet-json` 为准

### 7.2 需要使用的 RPC commands

- `get_state`
  - 启动后读取当前 session / model 状态

- `get_available_models`
  - 用于验证 provider/model 是否可用，尤其是 Codex 路径

- `set_model`
  - 当 CLI 启动参数无法直接满足或需二次切换时使用

- `set_thinking_level`
  - 设置 thinking level

- `prompt`
  - 发送主任务 prompt

- `abort`
  - 触发本轮中止

### 7.3 Gateway 不做的回写 API

本期 Gateway 不直接发这些 dev-shelf 写回动作：

- `artifact_status_changed`
- `stage_entered`
- `gate_status_changed`

如果后续需要把本轮结果接回 dev-shelf，应由明确的后处理步骤或人工确认决定。

## 8. 校验规则

### 8.1 程序侧基础校验

- packet 文件必须存在
- packet 必须是 JSON
- `workspace.confirmation_status` 必须为 `confirmed`
- `workspace.project_path` 必须存在
- `agent_runtime_contract.cwd` 与 `workspace.project_path` 必须一致
- 若 `allowed_read_paths` 为空，则拒绝作为真实项目读取验证运行
- Gateway 只允许把 runtime log 写到 `runs/<run_id>/artifacts/`

### 8.2 模型侧语义判断

本期不依赖模型判断权限边界。

模型只接收已经被 Gateway 包装过的任务 prompt。

## 9. 模型输出结构

本期不要求模型输出固定业务 JSON schema。

需要消费的是 pi RPC 的原生事件流，至少覆盖：

- text 类事件
- tool 类事件
- lifecycle 类事件
- response 类对象

Gateway 只做最小归档和分类，不重新定义完整协议。

## 10. Prompt 约束

Gateway 生成 prompt 时必须强调：

- 当前任务锚定于 packet，而不是自由聊天
- 当前 cwd 是 `workspace.project_path`
- 只允许读取 `allowed_read_paths`
- 只允许在 `allowed_write_paths` 内修改真实项目代码
- 若 `execution_todo_confirmed` 为 false，本轮只做验证、观察和输出，不主动修改项目代码

Gateway 生成 prompt 时必须避免：

- 让 agent 自行决定更多可写路径
- 混淆 runtime event 与 dev-shelf state event
- 让 agent 直接更新 run-state 或写 `runs/<run_id>/events/`

## 11. 服务层设计

### 11.1 Packet Resolver

职责：

- 根据 `run_id` 找到最新 packet JSON
- 读取 packet 并做基础校验

### 11.2 Prompt Builder

职责：

- 从 packet 中抽取关键信息
- 生成最小任务 prompt
- 加入 workspace / event isolation / non-goals 约束

### 11.3 Pi RPC Process

职责：

- 启动 `pi --mode rpc`
- 发送 commands
- 处理 stdout JSONL
- 处理 stderr
- 支持 abort 与兜底 kill

### 11.4 Runtime Event Sink

职责：

- 把 runtime events 写到独立 JSONL
- 记录 session metadata
- 区分 `response`、`runtime event` 和 `stderr`

## 12. 项目结构

建议最小目录结构：

```text
spikes/pi_agent_gateway_spike/
  README.md
  gateway_spike.py
  packet_resolver.py
  prompt_builder.py
  pi_rpc_process.py
  runtime_event_sink.py

docs/pi_agent_gateway_spike/
  intake.json
  requirement-draft.md
  requirement-confirmation.md
  existing-project-analysis.md
  spec.md
  reuse-decision.md
  execution-todo.md

tests/
  test_pi_agent_gateway_spike.py
```

## 13. 开发顺序

1. 先实现 packet 解析和 workspace 校验
2. 再实现 pi RPC 进程启动和 JSONL 收发
3. 再实现 prompt 组装
4. 再实现 runtime event log 落盘
5. 再实现 abort
6. 最后分别验证 OpenAI API key 路径与 Codex 登录态路径

## 14. 风险与待确认项

- 本机是否已安装可执行的 `pi`
- Codex provider 在本机登录态下的 provider/model 标识是否与文档推测一致
- `get_available_models` 返回结果是否足以作为最小自检
- 某些 lifecycle / tool event 是否需要额外兼容处理
- abort 后 pi 是否总会自然退出，还是必须显式 kill
