# 需求草稿：pi-agent-gateway-spike 最小技术验证

## 一句话摘要

基于当前已落地的 dev-shelf workspace contract，验证一个最小自研 Gateway 是否能读取最新 execution packet、消费 workspace contract、启动 pi-coding-agent RPC，并确认 Codex/OpenAI provider/model 配置链路。

## 原始需求草稿

我要用 dev-shelf 启动一个新的技术验证项目，项目代号是 pi-agent-gateway-spike。前置说明：dev-shelf 的 workspace contract 最小改造已经完成，本轮不要再回头扩展 workspace 设计，直接基于现有 workspace contract 做下一步技术验证。本轮目标：验证一个最小自研 Gateway 是否能基于 dev-shelf execution packet 调用 pi-coding-agent RPC，并确认 pi agent 能使用 Codex/OpenAI 侧模型配置。请按 dev-shelf 流程推进，先不要直接写代码。先生成需求草稿和需求确认清单，把本轮范围严格收窄为最小技术验证 spike。本轮只验证这些能力：确认 pi-coding-agent 的 RPC 启动方式；确认 provider/model 配置方式，尤其是 Codex/OpenAI 侧配置如何传入；实现一个最小自研 Gateway spike；读取 dev-shelf 最新 execution packet；读取并使用 execution packet 中的 workspace contract；用 workspace.project_path 作为 pi agent cwd；把 allowed_read_paths / allowed_write_paths 作为 agent runtime contract 的输入边界；启动 pi RPC 进程；发送 prompt；接收 text/tool/lifecycle events；abort 当前运行；区分 agent runtime event 和 dev-shelf state event，不污染 dev-shelf 的 events 目录。本轮非目标：完整 Web Workbench、数据库、多用户权限和并发锁、完整 Gateway 平台、OpenClaw 全量协议、dev-shelf 自动执行系统、复杂 sandbox、workspace contract 扩展、直接改写 run-state、完整产品化实现。

## AI 初步任务分类

- 已确认分类：feature
- 当前状态：已确认
- 分类简介：feature 适合在现有项目中新增能力、扩展流程或补齐一段功能链路。
- 判断依据：本轮是在现有 dev-shelf 上增加一个最小 Gateway 技术验证闭环，目标是验证 execution packet、workspace contract 与 pi-coding-agent RPC 的集成能力，属于现有项目能力扩展。

## 项目上下文

- 项目上下文：existing_project
- 是否需要现有项目分析：是
- 说明：进入 spec 前必须先产出 `existing_project_analysis`。

## Workspace

- 类型：existing_project
- root_path：`/home/hyc/projects`
- project_path：`/home/hyc/projects/dev-shelf`
- existing_project_path：`/home/hyc/projects/dev-shelf`
- 是否允许创建项目目录：否
- allowed_read_paths：/home/hyc/projects/dev-shelf, /home/hyc/projects/pi-mono, /home/hyc/projects/openclaw
- allowed_write_paths：/home/hyc/projects/dev-shelf/docs/pi_agent_gateway_spike, /home/hyc/projects/dev-shelf/spikes, /home/hyc/projects/dev-shelf/tests
- 确认状态：confirmed

## 补充说明

- Gateway 不是新的流程引擎，dev-shelf 继续负责 run-state、state-event、packet 和 human gate。
- Gateway 必须消费现有 execution packet 与 workspace contract，不得另起一套 cwd / 路径权限规则。
- agent runtime event 必须与 dev-shelf state event 强隔离，不得写入 runs/<run_id>/events/。
- 本轮优先走 pi-coding-agent RPC 子进程模式做最小闭环，不做完整平台化。
- Codex/OpenAI 配置验证以 pi 当前本地文档和本地安装能力为准，不在 packet 或 run-state 中存放密钥。

## 当前约束

- 严格收窄为最小技术验证 spike
- 不扩展 workspace contract
- 不把 Gateway 接成完整 dev-shelf 自动执行系统
- 不复刻 OpenClaw 全量协议
- 不直接改写 dev-shelf run-state，除非通过标准 event/state_updater
- 当前先产出文档，不直接进入实现

## 当前阶段

这还是需求草稿，尚未形成需求确认清单。
