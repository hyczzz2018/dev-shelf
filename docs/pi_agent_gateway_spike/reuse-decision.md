# 复用判断：pi-agent-gateway-spike 最小技术验证

## 1. 当前需求简述

本次要做的是：

- 不改造现有 dev-shelf 流程内核
- 直接消费已有 execution packet 和 workspace contract
- 用一个最小 Gateway spike 驱动 `pi --mode rpc`
- 验证 OpenAI / Codex 配置链路和 runtime event / abort 闭环

它最像的历史基础不是某个业务项目，而是两类已有资产的组合：

- dev-shelf 已有的 packet / workspace / gate / run 结构
- pi-coding-agent 已有的 RPC 协议和 provider 认证机制

## 2. 可直接复用的部分

- `dev-shelf` 的 `execution packet`
  - 直接复用 `packet.workspace` 与 `packet.agent_runtime_contract`
  - 不需要 Gateway 再定义第二份 workspace config

- `dev-shelf` 的 workspace 语义
  - `workspace.project_path`
  - `allowed_read_paths`
  - `allowed_write_paths`
  - `confirmation_status`
  - 这些字段已经由脚本和测试定义过，应该原样消费

- `dev-shelf` 的 run 目录结构
  - 继续复用 `runs/<run_id>/packets/`
  - 继续复用 `runs/<run_id>/artifacts/`
  - 不新增独立数据库或会话目录体系

- pi-coding-agent 的 RPC 协议
  - 直接复用 `pi --mode rpc`
  - 直接复用 JSONL command / response / event 机制
  - 直接复用 `prompt`、`abort`、`get_state`、`get_available_models`、`set_model`

- pi-coding-agent 的 provider 认证解析
  - 直接复用 `OPENAI_API_KEY`
  - 直接复用 `~/.pi/agent/auth.json`
  - 直接复用 `/login` 形成的 Codex 登录态
  - Gateway 不自建 secret storage

## 3. 只能参考思路的部分

- OpenClaw Gateway 的 request / response / event 分层
  - 可以参考“同步命令立即返回，运行结果走事件流”的思路
  - 但本轮不复用它的完整协议、连接管理和平台结构

- pi 的 `rpc-client.ts`
  - 可以参考子进程管理、stdout JSONL 解析和 request correlation 的写法
  - 但本轮不直接复用 TypeScript 客户端代码，因为 Spike 计划落在 Python CLI

- dev-shelf 的 state event 写回链路
  - 可以参考后续如何把结果接回 dev-shelf
  - 但本轮不直接把 runtime event 自动转成 state event

## 4. 明确不能复用的部分

- 不能复用 OpenClaw 的完整 Gateway 平台结构
  - 本轮不做 WebSocket server、连接鉴权、snapshot、多会话控制台

- 不能把 runtime event 复用成 dev-shelf state event
  - 两者语义不同
  - runtime event 不应写到 `runs/<run_id>/events/`

- 不能把 packet 当作 provider secret 载体
  - `execution packet` 和 `run-state` 不应该携带 API key、OAuth token 或 auth file 内容

- 不能把 Codex 个人登录态复用为生产配置方案
  - 它只适合作为本地个人开发验证路径

- 不能复用“自由 chat”输入模式
  - 本轮 Gateway 输入必须锚定 execution packet，不接受完全脱离 packet 的自由会话

## 5. 复用理由

- dev-shelf 当前最有价值的稳定资产就是 packet / workspace contract，本轮目标本来就是验证它能否被消费
- pi 当前最稳定的接入面就是 RPC mode 和其自带的 provider 认证解析，复用这条链最省实现成本
- OpenClaw 当前最大价值是帮助定义边界，而不是提供直接依赖

## 6. 本次项目的调整点

- 新增最小 Gateway CLI，而不是常驻服务
- 新增 runtime event 独立落盘目录
- 新增基于 `run_id` 的 latest packet 解析逻辑
- 新增 provider / model 自检步骤
- 新增 abort 兜底策略
- 不扩展 dev-shelf schema，不扩展 workspace contract

## 7. 最终结论

适合只复用现有 dev-shelf contract 与 pi 官方 RPC / 认证能力。

具体判断：

- 直接复用 dev-shelf 的 packet、workspace 和 run 目录结构
- 直接复用 pi 的 RPC 协议和 provider 认证链路
- 只参考 OpenClaw 的事件桥思路
- 不沿用 OpenClaw 的完整 Gateway 模式
- 不重建 dev-shelf 流程内核
