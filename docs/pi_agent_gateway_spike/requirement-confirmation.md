# 需求确认清单：pi-agent-gateway-spike 最小技术验证

- 任务类型：`feature`
- 项目上下文：`existing_project`
- 改造对象：`/home/hyc/projects/dev-shelf`
- 当前阶段：需求已明确，允许继续产出 `existing_project_analysis`、`spec`、`reuse_decision`、`execution_todo`
- 当前边界：只做“最小 Gateway + pi RPC + workspace contract 消费验证”，不扩成平台

## 1. 需求名称

pi-agent-gateway-spike 最小技术验证

项目代号：`pi-agent-gateway-spike`

## 2. 这版需求要解决什么问题

`dev-shelf` 已经有最小 workspace contract 和 execution packet，但还没有验证“一个最小自研 Gateway 能否直接消费这些现有结构，去启动 pi-coding-agent RPC 并完成最小事件闭环”。

这版需求要解决到的程度是：

- 把 Gateway 的职责边界收窄到一个最小技术验证闭环
- 明确 pi RPC 启动方式、provider/model 配置方式
- 明确 runtime event 与 dev-shelf state event 的隔离方式

## 3. 目标结果是否清楚

- 有一份清晰 spec，说明最小 Gateway spike 的职责边界
- 明确 `dev-shelf -> execution packet -> Gateway -> pi RPC -> runtime events` 的最小链路
- 明确 `workspace.project_path`、`allowed_read_paths`、`allowed_write_paths` 在 Gateway 中如何被消费
- 明确 Codex/OpenAI 配置验证步骤
- 明确 abort、runtime event 隔离和不做项
- `execution_todo` 能拆成可执行小步任务

当前判断：目标结果清楚，且可以被演示、验证、失败和收口。

## 4. 范围是否清楚

### 4.1 本期要做什么

- 确认 `pi-coding-agent` 的 RPC 启动方式
- 确认 provider/model 配置方式，尤其是 Codex/OpenAI 侧配置如何传入
- 设计并拆解一个最小自研 Gateway spike
- Gateway 读取指定 run 的最新 execution packet
- Gateway 读取并使用 packet 中的 workspace contract
- Gateway 使用 `workspace.project_path` 作为 pi agent cwd
- Gateway 把 `allowed_read_paths` / `allowed_write_paths` 作为 agent runtime contract 输入边界
- Gateway 启动 pi RPC 进程
- Gateway 发送 prompt
- Gateway 接收 `text` / `tool` / `lifecycle` runtime events
- Gateway 支持 abort 当前运行
- Gateway 区分 agent runtime event 和 dev-shelf state event，不污染 `dev-shelf` 的 `events/` 目录

### 4.2 本期不做什么

- 不做完整 Web Workbench
- 不接数据库
- 不做多用户权限和并发锁
- 不实现完整 Gateway 平台
- 不复刻 OpenClaw 全量协议
- 不把 Gateway 接成完整 dev-shelf 自动执行系统
- 不做复杂 sandbox
- 不扩展 workspace contract
- 不把 provider 密钥写入 packet、run-state 或文档
- 不进入完整产品化实现

## 5. 业务流程是否清楚

1. `dev-shelf` 继续负责 run-state、packet、state-event 和 human gate。
2. Gateway 只读取最新 execution packet 和其中的 `workspace` / `agent_runtime_contract`。
3. Gateway 用 `workspace.project_path` 作为 cwd 启动 pi RPC 进程。
4. Gateway 通过本地配置向 pi 传入 provider / model，机密仍由 pi 自己从环境变量或 `auth.json` 解析。
5. Gateway 发送由 packet 约束的 prompt。
6. Gateway 接收 runtime events 并写入独立 runtime 日志。
7. Gateway 在需要时向 pi 发送 `abort`，必要时终止子进程。
8. Gateway 本轮不直接把 runtime event 写成 dev-shelf state event。

当前判断：主流程清楚，且关键边界没有和 dev-shelf 流程内核冲突。

## 6. 关键对象是否清楚

- `run-state`
- 最新 `execution packet`
- `workspace`
- `agent_runtime_contract`
- `workspace.project_path`
- `allowed_read_paths`
- `allowed_write_paths`
- Gateway session
- pi RPC 子进程
- provider / model 配置
- runtime event log
- abort 控制
- dev-shelf state event

当前判断：关键对象已清楚，具体字段和目录约定可以在 spec 中定稿。

## 7. 模型参与边界是否清楚

AI / pi agent 可以做：

- 消费 Gateway 生成的 prompt
- 在约束路径内执行工具和推理
- 输出 `text` / `tool` / `lifecycle` runtime events

AI / pi agent 不应该做：

- 代替 dev-shelf 推进 run-state
- 代替人工通过 gate
- 决定新的 cwd 或新增 allowed paths
- 把 runtime event 伪装成 dev-shelf state event

必须由程序规则保证：

- 只消费现有 packet 和 workspace contract
- workspace 未确认时不读真实项目
- runtime event 不写进 `runs/<run_id>/events/`
- `execution_todo` 未确认前不把本轮 spike 扩成项目代码自动修改器

## 8. 风险和待确认项是否列出

- `pi --mode rpc` 的真实事件结构与本地文档是否完全一致
- Codex 登录路径与 OpenAI API key 路径在本地环境里的可用性差异
- Codex provider 的实际模型列表应否在 Gateway 中硬编码
- latest packet 的解析入口是 `run_id` 还是显式 packet path
- runtime event 应落到 `runs/<run_id>/artifacts/` 的哪个固定目录
- abort 是单纯 RPC `abort` 即可，还是还要有进程级兜底
- 本轮是否需要把 runtime success 自动转换成 artifact draft event

当前判断：风险已经列出，但不阻塞本轮继续写分析、spec 和 todo。

## 9. 是否需要先组内讨论

不需要额外停在组内讨论阶段。

原因：

- 本轮目标和不做项已经被明确收窄
- workspace 边界已经由当前指令确认
- 改造对象、只读参考源和事件隔离原则已经明确
- 当前更需要的是把可执行 spec 和 execution_todo 写清楚

## 10. 当前结论

这版需求已经足够清楚，可以直接进入 `dev-shelf` 后续文档阶段。

当前允许继续：

- `existing_project_analysis`
- `spec`
- `reuse_decision`
- `execution_todo`

当前不允许擅自扩大范围：

- 不做完整 Gateway 平台
- 不改造 dev-shelf 为自动执行系统
- 不扩展 workspace contract
- 不把 runtime event 写进 `runs/<run_id>/events/`
