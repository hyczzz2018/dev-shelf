# dev-shelf 文档索引

最后更新：2026-05-11

本文件回答两个问题：

1. 现在理解项目应该先读哪些文档。
2. 哪些文档是权威、哪些只是历史产物或运行产物。

## 1. 先读顺序

重新进入项目时，按这个顺序读：

1. `docs/CORE_ARCHITECTURE.md`
   - 当前权威架构图。
   - 先看仓库边界、真实入口、状态对象、Gateway 事件模型。

2. `CORE-PHILOSOPHY-v0.3-zh.md`
   - 当前 dev-shelf 核心理念。
   - 先理解“流程治理 + 项目记忆治理”的设计前提。

3. `docs/DOCUMENT_INDEX.md`
   - 当前这份文档。
   - 用来判断哪些文档能信、哪些只能当历史参考。

4. `docs/dev-shelf-architecture-overview.md`
   - dev-shelf 流程内核的详细说明。
   - 适合理解 run-state、event、packet、artifact。

5. `docs/human-confirmation-gates-zh.md`
   - 人工确认门禁规则。
   - 适合处理 approve/reject/revise/重新生成类问题。

6. `/home/hyc/projects/codex-workbench/README.md`
   - workbench 当前功能、API、启动和测试说明。

## 2. 权威文档表

| 文档 | 状态 | 负责范围 | 维护要求 |
| --- | --- | --- | --- |
| `docs/CORE_ARCHITECTURE.md` | 权威 | dev-shelf + codex-workbench 总架构、入口、状态流 | 架构入口或状态模型变化必须更新 |
| `CORE-PHILOSOPHY-v0.3-zh.md` | 权威 | dev-shelf 当前理念：流程治理、企业级 AI 编程、项目记忆治理 | 理念或治理边界变化必须更新 |
| `docs/DOCUMENT_INDEX.md` | 权威 | 文档有效性、阅读顺序、归属 | 新增/废弃核心文档必须更新 |
| `docs/dev-shelf-architecture-overview.md` | 权威但偏详细 | dev-shelf 内核流程和对象说明 | 流程内核变化必须更新 |
| `docs/human-confirmation-gates-zh.md` | 权威 | 人工确认 gate 规则 | gate 行为变化必须更新 |
| `README.md` | 权威摘要 | dev-shelf 项目定位、快速开始、脚本列表 | 用户入口变化必须更新 |
| `docs/AI_WORKING_RULES.md` | 权威 | AI 协作者进场、改前检查和改后汇报规则 | AI 工作规则变化必须更新 |
| `AGENTS.md` / `CLAUDE.md` | 入口 shim | 指向 `docs/AI_WORKING_RULES.md`，避免各 agent 规则分叉 | 只保留最小转发内容 |
| `/home/hyc/projects/codex-workbench/README.md` | 权威摘要 | workbench 功能、API、运行和测试 | workbench API/启动/前端主链路变化必须更新 |

## 3. 设计和研究文档

这些文档可以提供背景，但不是当前实现的唯一依据。实现前必须回到 `CORE_ARCHITECTURE.md` 和代码确认。

| 文档 | 状态 | 备注 |
| --- | --- | --- |
| `docs/agent_gateway_research_dev_shelf_integrated.md` | 背景参考 | Gateway 方向判断有价值，但以当前代码为准 |
| `docs/agent_gateway_research_openclaw_pi_mvp.md` | 背景参考 | 研究材料，不代表当前架构 |
| `docs/context-policy-mvp.md` | 背景参考 | context policy 设计背景 |
| `docs/archive/philosophy/CORE-PHILOSOPHY-v0.1-zh.md` | 历史参考 | v0.1：情景化约束、流程强度 |
| `docs/archive/philosophy/CORE-PHILOSOPHY-v0.2-zh.md` | 历史参考 | v0.2：企业级 AI 编程治理 |
| `docs/archive/research/agent_gateway_research_dev_shelf_integrated.md` | 历史参考 | Gateway 集成研究，已由当前架构文档接管 |
| `docs/archive/research/agent_gateway_research_openclaw_pi_mvp.md` | 历史参考 | 早期 Gateway 研究，不代表当前实现 |
| `SHELF.md` | 旧入口参考 | 早期英文 dev-shelf agent intake 说明，已被 README、AI_WORKING_RULES 和架构文档接管 |
| `SHELF-zh.md` | 旧入口参考 | 早期中文 dev-shelf 使用说明，仍有 intake/playbook 历史价值，但不再是第一入口 |

## 4. 流程产物目录

`docs/<project_slug>/` 下大多数文件是 dev-shelf run 生成的流程产物，不是项目全局说明书。

| 目录模式 | 状态 | 用途 | 默认提交策略 |
| --- | --- | --- | --- |
| `docs/dev_shelf_runs/` | 历史样例 | 早期完整闭环样例 | 可保留 |
| `docs/dev_shelf_workspace_contract/` | 历史样例/设计产物 | workspace contract 相关流程产物 | 谨慎修改 |
| `docs/codex_workbench_*` | 历史 workbench 改造产物 | 多轮 workbench 改造的需求/spec/todo | 只作历史参考 |
| `docs/pi_agent_gateway_spike/` | 历史 spike 产物 | Gateway spike 流程产物 | 只作历史参考 |
| `docs/hello-world*` | 当前或近期测试 run 产物 | hello-world 样例/实验 run | 默认不提交新增产物 |
| `docs/helloworld/` | 历史/实验产物 | 早期需求产物 | 只作历史参考 |

重要规则：

- 不要把 `docs/<project_slug>/spec.md` 当作全局项目 spec。
- 不要让 AI 默认全文读取历史 `docs/<project_slug>/`，除非当前 packet 明确要求。
- 当前 run 的真实 artifact 路径以 `runs/<run_id>/run-state.json` 为准。
- 文档目录里存在同名 artifact 时，优先读取当前 run-state 指向的文件。

## 5. 运行目录和本地目录

| 路径 | 状态 | 说明 | 默认提交策略 |
| --- | --- | --- | --- |
| `runs/<run_id>/` | 运行状态 | run-state、events、packets、Gateway session | 默认不提交，除非作为样例 |
| `.venv*` | 本地环境 | Python 虚拟环境 | 不提交 |
| `.opencode/` | 本地工具状态 | opencode 相关状态或插件实验 | 不提交，除非明确要版本化 |
| `/tmp/codex-workbench.log` | 本地日志 | workbench 运行日志 | 不提交 |

## 6. AI 修改前检查清单

每次让 AI 改复杂功能前，先要求它回答：

- 本次改动属于 dev-shelf 内核、Gateway、workbench 后端、workbench 前端，还是文档？
- 真实入口文件是什么？
- 代码实际运行路径和测试检查路径是否一致？
- 当前状态权威源是 run-state、execution packet、Gateway session、transcript、runtime events，还是 polling snapshot？
- 本次改动会不会影响 artifact approve/reject/revise 重新生成链路？
- 本次改动需要更新 `CORE_ARCHITECTURE.md` 或本索引吗？

## 7. AI 修改后检查清单

每次复杂改动完成后，AI 必须汇报：

- 改了哪些源码文件。
- 改了哪些文档。
- 哪些是运行产物，不准备提交。
- 跑了哪些测试。
- 没跑哪些测试，为什么。
- 架构图和文档索引是否需要更新；如果需要，是否已经更新。

## 8. 当前已废弃或降级的理解

以下说法不再作为当前架构依据：

- “workbench 前端主入口是 `app/static/app.js`。”
  - 当前真实浏览器链路是 `index.html -> /static/js/main.js -> /static/js/app.js`。
  - `app/static/app.js` 只是兼容副本，必须同步但不是唯一入口。

- “Gateway candidate 只要存在就能展示给用户确认。”
  - 必须确认 session completed，且 session packet path 等于当前 latest packet path。

- “聊天输出只需要改 DOM 流式效果。”
  - 必须同时处理 SSE、transcript、polling 三路来源的去重和归属。

- “历史 docs 里的 spec/todo 可以直接指导当前开发。”
  - 当前开发必须以最新 run-state、latest packet、核心架构文档和代码为准。

## 9. 新增文档规则

新增项目级文档时：

- 如果是长期维护文档，必须加入本索引的“权威文档表”或“设计和研究文档”。
- 如果是 run 生成的 artifact，必须放到 `docs/<project_slug>/`，不要伪装成全局说明。
- 如果是临时复盘或实验记录，文件名应体现 spike/research/history，避免被误读为当前架构。
- 如果文档已经过期，不要静默保留；在本索引里标注为历史参考或废弃。
