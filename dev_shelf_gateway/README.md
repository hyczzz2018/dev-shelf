# dev_shelf_gateway

dev-shelf Agent Gateway 的可复用核心，用来：

- 从 `runs/<run_id>/packets/` 读取最新 execution packet
- 消费 packet 中现有的 `workspace` 和 `agent_runtime_contract`
- 只 materialize `context_inputs.required` 中 `available=true` 的上下文
- 校验 required context 路径必须位于 `allowed_read_paths` 或明确的 dev-shelf 流程材料目录内
- 以 `workspace.project_path` 作为 cwd 启动 `pi --mode rpc`
- 发送由 execution packet 约束的 prompt
- 把 runtime events 写到 `runs/<run_id>/artifacts/pi-agent-gateway/<session_id>/`
- 生成 `gateway-result.json/md` 和可审查的 state event 候选文件
- 支持 RPC `abort`

## 运行

日常建议使用正式入口：

```bash
python3 scripts/dev_shelf_gateway.py \
  --run-id run_pi-agent-gateway-spike_20260422075949 \
  --account a \
  --no-session \
  --pretty
```

旧 spike CLI 仍可直接运行，主要用于过渡兼容：

```bash
python3 spikes/pi_agent_gateway_spike/gateway_spike.py \
  --run-id run_pi-agent-gateway-spike_20260422075949 \
  --provider openai \
  --model gpt-5.4 \
  --no-session \
  --pretty
```

如果本机没有默认 pi-mono 入口，可以通过 `--pi-program` / `--pi-arg` 指向自定义入口：

```bash
python3 scripts/dev_shelf_gateway.py \
  --run-id run_xxx \
  --pi-program python3 \
  --pi-arg=-u \
  --pi-arg /path/to/mock_pi.py
```

## 订阅账号切换

Gateway 支持通过 `--account` 选择独立的 pi 登录目录，不需要手写 `PI_CODING_AGENT_DIR`：

```bash
python3 scripts/dev_shelf_gateway.py \
  --run-id run_pi-agent-gateway-spike_20260422075949 \
  --account a \
  --no-session \
  --pretty
```

内置映射：

- `--account a` -> `~/.pi/agent-codex-a`
- `--account b` -> `~/.pi/agent-codex-b`
- `--account c` -> `~/.pi/agent-codex-c`
- 任意合法账号名 `x` -> `~/.pi/agent-codex-x`
- `--account default` 或 `--account main` -> `~/.pi/agent`

如果要使用其它目录，可以显式传：

```bash
python3 scripts/dev_shelf_gateway.py \
  --run-id run_xxx \
  --account-dir ~/.pi/agent-codex-work \
  --provider openai-codex \
  --model gpt-5.4
```

手工调试 pi 时，也可以用仓库里的包装脚本：

```bash
scripts/pi-account a --list-models codex
scripts/pi-account c
scripts/pi-a --list-models codex
scripts/pi-b --list-models codex
```

`scripts/pi-a` / `scripts/pi-b` 只是兼容短名；新增账号时不需要再建新脚本，直接使用：

```bash
scripts/pi-account d --list-models codex
scripts/pi-account d
```

## 输出

- runtime events:
  - `runs/<run_id>/artifacts/pi-agent-gateway/<session_id>/runtime-events.jsonl`
- metadata:
  - `runs/<run_id>/artifacts/pi-agent-gateway/<session_id>/session-metadata.json`
- reviewable result:
  - `runs/<run_id>/artifacts/pi-agent-gateway/<session_id>/gateway-result.json`
  - `runs/<run_id>/artifacts/pi-agent-gateway/<session_id>/gateway-result.md`
- event candidates:
  - `runs/<run_id>/artifacts/pi-agent-gateway/<session_id>/gateway-event-candidates.json`
  - `runs/<run_id>/artifacts/pi-agent-gateway/<session_id>/gateway-event-candidates.md`

查看最近一次 Gateway session：

```bash
python3 scripts/dev_shelf_gateway_status.py \
  --run-id run_xxx \
  --latest \
  --pretty
```

按 cursor 读取 runtime events：

```bash
python3 scripts/dev_shelf_gateway_events.py \
  --run-id run_xxx \
  --cursor 0 \
  --limit 100 \
  --pretty
```

## Gateway Result Artifact

Gateway 每次运行结束后都会生成一份 reviewable result artifact。

它只做检查和汇总：

- 读取 packet 的 `outputs_to_produce`
- 只使用 output 中显式声明的 path 字段，不从自然语言猜路径
- 检查声明路径是否存在
- 检查声明路径是否位于 `allowed_write_paths` 内
- 记录哪些输出需要人工 review
- 把 summary 写回 `session-metadata.json`

它不会：

- 写 `runs/<run_id>/events/`
- 修改 `run-state.json`
- 自动应用 `artifact_status_changed`
- 自动批准任何 artifact

`gateway-result.json` 的核心结构：

```json
{
  "schema_version": "1.0",
  "run_id": "run_xxx",
  "gateway_session_id": "session-xxxxxxxxxxxx",
  "status": "completed",
  "summary": {
    "output_count": 1,
    "produced_count": 1,
    "missing_count": 0,
    "policy_violation_count": 0,
    "review_required_count": 1
  },
  "outputs": []
}
```

## Gateway Event Candidates

Gateway 在 `gateway-result.json` 之后还会生成候选事件文件：

```text
runs/<run_id>/artifacts/pi-agent-gateway/<session_id>/gateway-event-candidates.json
runs/<run_id>/artifacts/pi-agent-gateway/<session_id>/gateway-event-candidates.md
```

候选事件只来自安全产物：

- output 已在 `outputs_to_produce` 中声明
- 声明路径真实存在
- 声明路径位于 `allowed_write_paths` 内
- output 带有结构化 `state_event_on_draft`

如果 output 缺文件、越权、没有 `state_event_on_draft`，Gateway 只会把原因写入 `skipped`，不会生成候选事件。

候选文件仍然不会修改 dev-shelf 状态。人工或上层 workflow 可以先 dry-run：

```bash
python3 scripts/dev_shelf_apply_gateway_candidate.py \
  --candidate runs/<run_id>/artifacts/pi-agent-gateway/<session_id>/gateway-event-candidates.json \
  --pretty
```

确认后再写入标准 state event，并通过 `dev_shelf_state_updater.py` 的 reducer 更新 `run-state.json`：

```bash
python3 scripts/dev_shelf_apply_gateway_candidate.py \
  --candidate runs/<run_id>/artifacts/pi-agent-gateway/<session_id>/gateway-event-candidates.json \
  --candidate-id candidate-0001-execution_todo \
  --apply \
  --pretty
```

这个命令会：

- 拒绝 `policy_violation=true` 的候选项
- 拒绝未产出的候选项
- 只支持 `artifact_status_changed`
- 写入 `runs/<run_id>/events/<seq>-<artifact>-<status>.json`
- 更新 `runs/<run_id>/run-state.json`

## Runtime Event Schema

`runtime-events.jsonl` 每一行都是一个 runtime event envelope：

```json
{
  "schema_version": "1.0",
  "ts": "2026-04-24T00:00:00Z",
  "run_id": "run_xxx",
  "gateway_session_id": "session-xxxxxxxxxxxx",
  "pi_session_id": "019...",
  "stream": "runtime",
  "kind": "text",
  "sequence": 1,
  "raw": {}
}
```

约束：

- `schema_version` 当前为 `1.0`
- `sequence` 从 1 开始，在同一个 Gateway session 内递增
- `kind` 只允许 `response`、`text`、`tool`、`stderr`、`lifecycle`
- 未知 kind 会归入 `lifecycle`，并保留 `source_kind`
- `gateway_session_id` 对应 artifact session 目录
- `pi_session_id` 在 Gateway 拿到 pi state 后写入；启动早期事件可能为 `null`
- `session-metadata.json` 会记录 `runtime_event_schema_version` 和 `event_count`

## Workbench Stream Event Schema

Workbench 不应直接消费 pi raw event。浏览器侧实时流使用归一化后的 stream event：

```json
{
  "schema_version": "1.0",
  "event_id": "session-xxx:12:assistant_delta:0",
  "event_type": "assistant_delta",
  "cursor": 12,
  "runtime_sequence": 12,
  "ts": "2026-04-24T00:00:00Z",
  "run_id": "run_xxx",
  "gateway_session_id": "session-xxxxxxxxxxxx",
  "pi_session_id": "019...",
  "payload": {},
  "source": {
    "stream": "runtime",
    "kind": "text",
    "raw_type": "message_update"
  }
}
```

当前事件类型：

- `assistant_delta`：assistant 可展示文本增量，不包含 thinking delta。
- `assistant_message`：assistant 完整文本快照。
- `tool_call`：工具调用开始，工具参数只保留摘要，不把大文件内容推给浏览器。
- `tool_result`：工具调用更新或完成。
- `file_write`：写文件成功摘要，包含 path、bytes、tool_call_id。
- `status`：`prompt_accepted`、`started`、`completed`、`aborted` 等状态。
- `artifact_candidate`：产物候选事件，包含 artifact_id、title、path、status、candidate_id、produced_by、review_required。
- `error`：stderr、Gateway command 失败或工具失败。

可通过 CLI 读取归一化事件：

```bash
python3 scripts/dev_shelf_gateway_events.py \
  --run-id run_xxx \
  --format workbench \
  --cursor 0 \
  --limit 100 \
  --pretty
```

约束：

- `cursor` 和 `runtime_sequence` 继续使用 runtime event 的 `sequence`，用于 SSE `Last-Event-ID` 续接。
- 一个 runtime event 可归一为多个 Workbench stream event，例如 `tool_result` 和 `file_write`。
- `source` 只保留定位信息，不携带完整 raw payload；原始事件仍在 runtime events 调试视图中查看。
- 归一化入口是 `dev_shelf_gateway.workbench_stream_event.normalize_runtime_event()`。

## Required Context Materializer

Gateway 会在调用 pi 前读取 packet 的 `context_inputs.required`：

- 只读取 `required`，不读取 `optional`、`audit_only`、`forbidden_by_default`
- 只读取 `available=true` 且带 path 的条目
- path 必须落在 `workspace.allowed_read_paths`、`agent_runtime_contract.allowed_read_paths` 或 dev-shelf 的 `docs/`、`templates/`、`playbooks/`、`skills/`、`schemas/` 流程材料目录内
- 每个 required artifact 默认最多内联 20000 字符
- 超长内容会截断，并在 prompt / metadata 标记 `truncated=true`
- metadata 只记录加载摘要、长度和截断状态，不重复写完整内容

可通过参数调整单个 required artifact 的最大字符数：

```bash
python3 scripts/dev_shelf_gateway.py \
  --run-id run_xxx \
  --account a \
  --required-context-max-chars-per-item 12000 \
  --no-session \
  --pretty
```

## 当前代码边界

- `scripts/dev_shelf_gateway.py`：正式 CLI，负责解析参数和打印 JSON 结果。
- `gateway_runner.py`：
  - `GatewayRunner`：一次 Gateway 运行的主流程。
  - `GatewayRunConfig`：运行输入 contract。
  - `DevShelfPacketAdapter`：读取 dev-shelf packet 并生成 prompt。
  - `PiRpcAdapter`：封装 pi RPC 命令。
- `context_materializer.py`：受控加载 required context。
- `artifact_result.py`：生成 Gateway 运行结果和 output path 检查摘要。
- `event_candidate.py`：从安全产物生成可审查的 state event 候选项。
- `gateway_session_api.py`：读取 Gateway session status 和 runtime events。
- `packet_resolver.py`：定位和校验 execution packet。
- `pi_rpc_process.py`：管理 `pi --mode rpc` 子进程。
- `runtime_event_reader.py`：按 cursor 读取 `runtime-events.jsonl`。
- `runtime_event_sink.py`：写 runtime events 和 metadata。
- `workbench_stream_event.py`：把 runtime event 归一为浏览器可消费的 Workbench stream event。
- `workflow_actions.py`：给后端 / 网页调用的 workflow action facade。
- `scripts/dev_shelf_apply_gateway_candidate.py`：把候选事件 dry-run 或应用到 run。
- `scripts/dev_shelf_gateway_events.py`：按 cursor 读取 runtime events。
- `scripts/dev_shelf_gateway_regression.py`：标准 Gateway 回归入口。
- `scripts/dev_shelf_gateway_status.py`：读取最近或指定 Gateway session 的状态摘要。
- `scripts/dev_shelf_workflow_action.py`：CLI 形式暴露 workflow actions。
- `spikes/pi_agent_gateway_spike/`：旧路径兼容层。

## 标准回归

mock 回归：

```bash
python3 scripts/dev_shelf_gateway_regression.py mock
```

产物闭环回归：

```bash
python3 scripts/dev_shelf_gateway_regression.py output-e2e
```

真实 pi 轻量回归会消耗订阅额度：

```bash
python3 scripts/dev_shelf_gateway_regression.py real-light \
  --run-id run_pi-agent-gateway-spike_20260422075949 \
  --account a
```

## 非目标

- 不写 `runs/<run_id>/events/`
- 不改 `run-state.json`
- 不自动应用 `artifact_status_changed`
- 不扩展 workspace contract
- 不实现 HTTP / WebSocket Gateway
- 不管理 provider secret；密钥仍由 pi 自己从环境变量、`auth.json` 或 `--api-key` 解析
