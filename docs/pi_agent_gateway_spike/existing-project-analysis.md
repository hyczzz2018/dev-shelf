# 现有项目分析：pi-agent-gateway-spike 最小技术验证

## 1. 改造目标

- 这次想改什么：在不扩展现有 workspace contract 的前提下，新增一个最小 Gateway spike 方案，用来消费 `dev-shelf` 的最新 execution packet，并驱动 `pi-coding-agent` 的 RPC 模式。
- 为什么要改：`dev-shelf` 现在已经能提供结构化的 workspace contract 和 execution packet，但还没有一个最小执行适配层证明这组 contract 足够驱动 pi agent。
- 成功结果：明确最小实现位置、输入输出、目录边界、事件隔离方式，以及 pi RPC / provider/model 配置的最小验证步骤。

## 2. 当前项目路径

- 项目根目录：`/home/hyc/projects/dev-shelf`
- 本次分析基于当前工作区可见实现，不依赖旧聊天记忆
- 本轮只读参考：
  - `/home/hyc/projects/pi-mono`
  - `/home/hyc/projects/openclaw`
- 本轮拟写入范围：
  - `docs/pi_agent_gateway_spike/`
  - `spikes/`
  - `tests/`

## 3. 相关入口文件

- `scripts/dev_shelf_workspace.py`
  - 当前已经提供 `normalize_workspace()`、`workspace_is_confirmed()`、`path_is_within_allowed_read()`、`path_is_within_allowed_write()`、`packet_workspace()`。
  - 这说明 Gateway 不应再重写 workspace 解析规则，应直接消费 packet 中已经归一化后的字段。

- `scripts/dev_shelf_manifest_executor.py`
  - 当前 `workspace_packet_fields()` 会把 `workspace` 和 `agent_runtime_contract` 放进 execution packet。
  - 已有字段包括：
    - `workspace.project_path`
    - `allowed_read_paths`
    - `allowed_write_paths`
    - `agent_runtime_contract.cwd`
    - `can_read_project`
    - `can_modify_project_code`
  - 这已经是 Gateway 最重要的现成输入。

- `scripts/dev_shelf_router.py`
  - 当前已经阻止未确认 workspace 的现有项目分析，以及未确认 `execution_todo` 的 execution。
  - 这意味着 Gateway 不需要额外定义新的审批流，只需要尊重 packet 和 run-state 已有门禁语义。

- `scripts/dev_shelf_emit_event.py`
  - 当前支持 `workspace_status_changed` 事件。
  - 这说明 dev-shelf state event 已经有自己的更新链，Gateway 不应绕过它直接写 `run-state.json`。

- `scripts/dev_shelf_validate_run.py`
  - 当前会校验 confirmed workspace、`allowed_write_paths` 范围和 execution 阶段约束。
  - 这说明 workspace contract 已经是运行规则，不只是文档约定。

- `tests/test_workspace_contract.py`
  - 当前测试已经覆盖：
    - workspace 归一化
    - workspace gate
    - existing-project-analysis 在 workspace 未确认时被阻断
    - execution_todo 与 workspace 双重门禁
    - packet 中 `agent_runtime_contract` 的字段组合
  - 这进一步证明“Gateway 应消费现有 contract，而不是重做一套”。

- `docs/agent_gateway_research_dev_shelf_integrated.md`
  - 当前已有结论是：Gateway 不是新的流程引擎，dev-shelf 仍是流程核心。

- `docs/agent_gateway_research_openclaw_pi_mvp.md`
  - 当前已有方向是：OpenClaw 只作设计参考，自研 Gateway 第一版优先走 pi RPC 子进程模式。

- `/home/hyc/projects/pi-mono/packages/coding-agent/docs/rpc.md`
  - 当前明确：
    - 启动命令为 `pi --mode rpc [options]`
    - 支持 `--provider`、`--model`、`--session-dir`、`--no-session`
    - RPC 采用 stdin/stdout JSONL
    - 常用命令有 `prompt`、`abort`、`get_state`、`get_available_models`、`set_model`、`set_thinking_level`

- `/home/hyc/projects/pi-mono/packages/coding-agent/docs/providers.md`
  - 当前明确：
    - OpenAI API key 可从 `OPENAI_API_KEY` 或 `~/.pi/agent/auth.json` 解析
    - Codex 走 `/login` 登录态，凭据同样保存在 `~/.pi/agent/auth.json`
    - CLI `--api-key` 优先级高于 `auth.json` 和环境变量
    - Codex 个人订阅路径只适合个人使用，不是生产方案

- `/home/hyc/projects/pi-mono/packages/coding-agent/docs/sdk.md`
  - 当前说明 SDK 也可接入，但本轮最小 spike 没必要直接上 SDK。

- `/home/hyc/projects/pi-mono/packages/coding-agent/src/modes/rpc/rpc-client.ts`
  - 当前 TypeScript 参考实现已经证明 RPC 客户端核心只是：
    - 启动子进程
    - 发送 JSONL command
    - 读取 stdout event / response
    - 通过 `abort()` 发取消命令

## 4. 相关模块

- dev-shelf 流程输入层
  - `docs/<project_slug>/`
  - `runs/<run_id>/packets/`

- dev-shelf contract 层
  - `scripts/dev_shelf_workspace.py`
  - `scripts/dev_shelf_manifest_executor.py`
  - `scripts/dev_shelf_router.py`
  - `scripts/dev_shelf_validate_run.py`

- pi agent 集成参考层
  - `pi-mono/packages/coding-agent/docs/rpc.md`
  - `pi-mono/packages/coding-agent/docs/providers.md`
  - `pi-mono/packages/coding-agent/docs/sdk.md`
  - `pi-mono/packages/coding-agent/src/modes/rpc/rpc-client.ts`

- 设计参考层
  - `openclaw/src/gateway/...`
  - `openclaw/src/agents/pi-embedded-runner/...`

## 5. 当前行为摘要

### 5.1 dev-shelf 侧当前已经能提供什么

- 能为每个 run 生成 execution packet JSON / Markdown
- packet 中已经包含 `workspace` 与 `agent_runtime_contract`
- workspace 未确认时，router 会阻止需要读取真实项目的 manifest
- `execution_todo` 未确认时，router 会阻止进入 execution
- run 验证器已经校验 workspace 与 execution 阶段约束

当前缺口不是 contract，而是“有没有一个最小 Gateway 真实消费这些字段”。

### 5.2 pi-coding-agent 侧当前已经能提供什么

- `pi --mode rpc` 启动 headless JSONL 模式
- stdin 写 command，stdout 收 response / event
- 支持：
  - `prompt`
  - `abort`
  - `get_state`
  - `get_available_models`
  - `set_model`
  - `set_thinking_level`
- 支持 provider / model CLI 参数
- 支持 `--api-key`
- 支持从环境变量和 `~/.pi/agent/auth.json` 解析认证

当前缺口是：如何把这些能力与 `dev-shelf packet` 拼起来，并且不污染 dev-shelf 事件系统。

### 5.3 OpenClaw 当前能提供的参考价值

- WebSocket request / response / event 协议的结构思路
- Gateway 侧“命令立即返回、运行输出走事件流”的设计模式
- Agent session / event bridge 的分层方式

但当前不适合作为直接依赖：

- 平台能力过重
- 包含大量本轮不需要的连接、认证、多节点和控制台逻辑
- 会把最小 spike 拉成完整平台设计

## 6. 必须保持不变的行为

- `dev-shelf` 仍负责 run-state、state-event、execution packet、human gate
- Gateway 不直接改 `run-state.json`
- Gateway 不把 runtime event 写进 `runs/<run_id>/events/`
- Gateway 消费现有 `workspace contract`，不另造 cwd / path 规则
- `execution_todo` 未确认前，不把本轮 spike 扩成真实项目代码自动修改器
- 本轮不扩展 `workspace contract` 字段

## 7. 可能受影响范围

- `docs/pi_agent_gateway_spike/`
- 后续最小实现目录，建议为 `spikes/pi_agent_gateway_spike/`
- 可能补充的验证测试，建议在 `tests/`
- 可能新增的说明文档或运行示例

本轮不建议首先改动：

- `schemas/`
- `scripts/dev_shelf_router.py`
- `scripts/dev_shelf_manifest_executor.py`
- `scripts/dev_shelf_workspace.py`

理由是：当前目标是消费这些现成 contract，而不是回头继续改 contract。

## 8. 可复用代码或结构

- 直接复用 `packet.workspace`
- 直接复用 `packet.agent_runtime_contract`
- 直接复用 `workspace.project_path`、`allowed_read_paths`、`allowed_write_paths`
- 直接复用 `tests/test_workspace_contract.py` 中已经验证过的 contract 语义
- 直接复用 pi RPC 的 JSONL command / event / response 模式
- 参考 `rpc-client.ts` 的进程管理与请求相关联思路
- 参考 OpenClaw 的“事件流与同步请求分离”思路

## 9. 不建议改动的部分

- 不建议把 Gateway 设计成新的 router / state machine
- 不建议把 provider 密钥写入 `execution packet` 或 `run-state`
- 不建议把 Codex 个人登录态路径设计成服务端正式配置机制
- 不建议要求 spike 一开始就支持 WebSocket、SSE、数据库或多会话管理
- 不建议用 OpenClaw 的协议细节绑死第一版 Spike
- 不建议让 pi agent 直接写 dev-shelf state event

## 10. 风险点

- provider / model 的真实可用列表可能依赖本机认证状态，不能完全靠硬编码
- Codex 路径与 OpenAI API key 路径的认证方式不同，最小验证必须区分
- 如果 Gateway 只信任 prompt 自然语言，而不强约束 `allowed_read_paths` / `allowed_write_paths`，会偏离当前 workspace contract
- abort 可能需要“RPC abort + 进程级兜底”双层处理
- latest packet 若按“全局最新”解析，容易拿错 run；应当收窄到指定 run
- runtime event 若无独立目录约定，后续容易被误写入 `events/`

## 11. 待确认问题

- spike 最小入口采用单个 Python CLI 是否足够
- runtime event log 最终使用 JSONL 还是 JSON array
- abort 是否要求支持独立二次命令，还是同进程控制即可
- provider / model 选择是否全部由 Gateway 启动参数提供
- 是否需要在本轮验证中加入 `get_available_models` 自检步骤，避免硬编码 Codex 模型名

## 12. 是否允许进入 spec

可以进入 spec。

理由：

- 当前 contract 和入口文件已经读清楚
- 现有项目中哪些能力已具备、哪些是本轮缺口已经明确
- 关键不变量已经列出
- 风险点不会阻塞本轮方案设计，只需要在 spec 中继续收窄和定稿
