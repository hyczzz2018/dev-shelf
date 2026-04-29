# 执行待办：pi-agent-gateway-spike 最小技术验证

## 1. 本轮执行目标

完成一个最小 Gateway spike 的实现与验证，使其能够：

- 读取指定 run 的最新 execution packet
- 消费 packet 中现有 workspace contract
- 启动 `pi --mode rpc`
- 发送 prompt
- 接收并独立保存 runtime events
- 触发 abort
- 验证 OpenAI / Codex 配置路径

## 2. 前置条件

- [x] 需求确认已经明确
- [x] 现有项目分析已完成
- [x] spec 已收窄为最小 CLI spike
- [x] 复用判断已完成
- [x] workspace contract 已存在且已由现有代码与测试覆盖
- [x] 当前范围明确：不做完整 Gateway 平台，不做 Web Workbench，不扩展 workspace contract

## 3. 待办分组

### 3.1 Spike 骨架

- [ ] 建立 `spikes/pi_agent_gateway_spike/` 最小目录
  依赖：无
  完成标准：目录内包含入口脚本、packet 解析、pi RPC 进程管理、runtime log 模块的最小骨架

- [ ] 编写 Spike README
  依赖：目录建立完成
  完成标准：能说明启动命令、输入输出、日志目录和非目标

### 3.2 Packet / Workspace 消费

- [ ] 实现指定 run 下 latest packet 解析
  依赖：Spike 骨架
  完成标准：给定 `run_id` 后，能稳定选出该 run 下编号最大的 `*-execution-packet.json`

- [ ] 实现 packet 基础校验
  依赖：latest packet 解析
  完成标准：校验 packet JSON、`workspace.confirmation_status`、`workspace.project_path`、`agent_runtime_contract`

- [ ] 实现 workspace contract 消费
  依赖：packet 基础校验
  完成标准：Gateway 运行时使用 `workspace.project_path` 作为 cwd，并保留 `allowed_read_paths` / `allowed_write_paths` 供 prompt 与 runtime 约束使用

### 3.3 Pi RPC 集成

- [ ] 实现 pi RPC 子进程启动
  依赖：workspace contract 消费
  完成标准：能以 `pi --mode rpc` 启动，并把 cwd 设为 `workspace.project_path`

- [ ] 实现 provider / model 启动参数
  依赖：pi RPC 子进程启动
  完成标准：支持 `--provider`、`--model`、`--thinking` 输入，不在代码中硬编码 secrets

- [ ] 实现 RPC command 收发
  依赖：pi RPC 子进程启动
  完成标准：至少支持 `get_state`、`get_available_models`、`prompt`、`abort`

### 3.4 Prompt / Runtime Event / Abort

- [ ] 实现基于 execution packet 的 prompt builder
  依赖：packet 解析完成
  完成标准：prompt 明确锚定 packet，不允许自由 chat，不新增额外 cwd / 写权限

- [ ] 实现 runtime event sink
  依赖：RPC command 收发
  完成标准：把 text/tool/lifecycle/response/stderr 统一落到 `runs/<run_id>/artifacts/pi-agent-gateway-spike/<session_id>/`

- [ ] 实现 abort
  依赖：runtime event sink
  完成标准：支持先发 RPC `abort`，超时后再 kill 子进程，并在 metadata 中记录中止结果

### 3.5 验证

- [ ] 验证 OpenAI API key 路径
  依赖：provider / model 启动参数完成
  完成标准：能在 `OPENAI_API_KEY` 或 `auth.json` 条件下成功拉起 pi，并完成一次 packet 驱动的 prompt

- [ ] 验证 Codex 登录态路径
  依赖：provider / model 启动参数完成
  完成标准：在本机已有 `/login` 登录态时，能用 `get_available_models` / `get_state` 确认可用 provider/model，并完成一次最小 prompt

- [ ] 验证 runtime event 与 dev-shelf state event 隔离
  依赖：runtime event sink 完成
  完成标准：运行后 `runs/<run_id>/events/` 不新增 runtime event，所有运行流数据只出现在独立 runtime log 下

- [ ] 验证 abort 行为
  依赖：abort 完成
  完成标准：至少完成一次中途中止测试，确认 runtime log 中能看到 abort 结果，且子进程被正确结束

### 3.6 测试

- [ ] 补最小自动化测试
  依赖：packet / workspace 消费和 pi RPC 包装完成
  完成标准：覆盖 latest packet 解析、workspace 校验、runtime log 目录选择、abort 兜底逻辑

- [ ] 保持现有 workspace contract 测试通过
  依赖：实现完成
  完成标准：`tests/test_workspace_contract.py` 继续通过

## 4. 执行顺序建议

1. 先做 packet / workspace 解析
2. 再做 pi RPC 子进程包装
3. 再做 prompt builder 和 runtime log
4. 再做 abort
5. 最后分别验证 OpenAI 和 Codex 路径，并补测试

## 5. 不应在本轮执行中做的事

- 不做 WebSocket / SSE 服务
- 不做完整 session 管理平台
- 不改写 dev-shelf run-state
- 不把 runtime event 回灌为 dev-shelf state event
- 不扩展 workspace contract
- 不把 provider 密钥落盘到项目文档或 packet
- 不把本轮 spike扩大成完整自动执行系统

## 6. 完成标准

- 能从指定 run 读取最新 packet
- 能消费现有 workspace contract
- 能成功启动 pi RPC 并完成一次 prompt
- 能接收并独立保存 runtime events
- 能执行 abort
- 能分别说明并验证 OpenAI API key 路径与 Codex 登录态路径
- 全程不污染 `runs/<run_id>/events/`
