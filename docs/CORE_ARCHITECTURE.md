# dev-shelf 核心架构图

最后更新：2026-05-11

本文件是 dev-shelf + codex-workbench 当前架构的权威入口。任何涉及入口、状态模型、Gateway、packet、artifact、文档归属的改动，都必须同步更新本文件。

## 1. 一句话架构

dev-shelf 负责开发流程状态机和产物契约；codex-workbench 负责浏览器工作台；pi-agent Gateway 负责把当前 execution packet 交给 agent 执行，并把事件、候选产物和结果写回 dev-shelf 文件系统。

```text
需求 -> run-state -> router -> execution packet -> Gateway/agent
   -> runtime events / transcript / candidates -> artifact -> event -> run-state
```

## 2. 总览图

```mermaid
flowchart TD
    U[开发者] --> WB[codex-workbench 浏览器]
    U --> CLI[终端脚本 / Codex]

    WB --> API[Workbench FastAPI]
    API --> DS[dev-shelf Python package]
    CLI --> Scripts[dev-shelf scripts wrappers]
    Scripts --> DS

    DS --> State[runs/<run_id>/run-state.json]
    DS --> Events[runs/<run_id>/events/*.json]
    DS --> Packets[runs/<run_id>/packets/*-execution-packet.*]
    DS --> Docs[docs/<project_slug>/*.md]

    Packets --> GW[pi-agent Gateway]
    API --> GW
    GW --> Pi[pi-agent / provider model]
    Pi --> GW

    GW --> Runtime[runtime-events.jsonl]
    GW --> Transcript[transcript.json]
    GW --> Candidates[gateway-event-candidates.json]
    GW --> Result[gateway-result.json]

    Runtime --> API
    Transcript --> API
    Candidates --> API
    Result --> API

    API --> WB
```

如果 Mermaid 不能渲染，用下面这张文本图：

```text
Developer
  |-- browser -> codex-workbench -> app/api/routes.py
  |                              -> app/services/dev_shelf_*.py
  |
  |-- terminal -> scripts/dev_shelf_*.py wrappers

Both paths call dev_shelf package code.

dev_shelf package
  |-- reads/writes runs/<run_id>/run-state.json
  |-- appends runs/<run_id>/events/*.json
  |-- writes runs/<run_id>/packets/*-execution-packet.json|md
  |-- records artifacts under docs/<project_slug>/ or runs/<run_id>/artifacts/

pi-agent Gateway
  |-- reads latest execution packet
  |-- runs pi-agent/provider
  |-- writes runtime-events, transcript, result, candidates
  |-- never owns the workflow state machine
```

## 3. 当前仓库边界

| 仓库 | 职责 | 权威内容 |
| --- | --- | --- |
| `/home/hyc/projects/dev-shelf` | 流程内核、状态机、packet、Gateway、运行产物 | `dev_shelf/`、`dev_shelf_gateway/`、`scripts/`、`schemas/`、`templates/`、`runs/`、`docs/` |
| `/home/hyc/projects/codex-workbench` | 本地网页工作台 | FastAPI API、dev-shelf 读取/写入服务、静态前端、测试 |

重要边界：

- dev-shelf 是状态和流程的权威。
- workbench 不应该重新实现 dev-shelf 状态机。
- Gateway 不应该直接手改 `run-state.json`，应通过标准 event / state updater / workflow action 回写。
- 浏览器展示可以聚合多个来源，但必须保持 packet/session/artifact 一致性。

## 4. dev-shelf 当前代码入口

| 类型 | 当前入口 | 说明 |
| --- | --- | --- |
| Python package | `dev_shelf/` | 新的主实现位置 |
| Gateway package | `dev_shelf_gateway/` | pi-agent Gateway、事件归一化、候选产物和结果登记 |
| CLI wrappers | `scripts/dev_shelf_*.py` | 兼容命令入口，应该薄封装 package |
| 配置 | `dev_shelf/config.py` | dev-shelf root、runs、labels、模型默认值等 |
| 测试 | `tests/` | package 和脚本行为测试 |

关键脚本：

- `scripts/dev_shelf_start_project.py`：创建 run。
- `scripts/dev_shelf_runner.py`：根据状态生成下一轮 packet。
- `scripts/dev_shelf_router.py`：只计算下一步路由。
- `scripts/dev_shelf_emit_event.py`：生成并可应用事件。
- `scripts/dev_shelf_state_updater.py`：把事件折叠进 run-state。
- `scripts/dev_shelf_gateway.py`：运行当前 packet 的 pi-agent Gateway。
- `scripts/dev_shelf_workflow_action.py`：应用 Gateway candidate 或继续 enter_stage packet。

## 5. codex-workbench 当前代码入口

| 类型 | 当前入口 | 说明 |
| --- | --- | --- |
| FastAPI app | `app/main.py` | 应用入口 |
| API routes | `app/api/routes.py` | HTTP API |
| 服务 facade | `app/services/dev_shelf.py` | 对外聚合服务 |
| 服务拆分 | `app/services/dev_shelf_base.py`、`dev_shelf_read.py`、`dev_shelf_write.py`、`dev_shelf_gateway.py`、`dev_shelf_models.py`、`dev_shelf_common.py` | 真实实现分层 |
| 浏览器入口 | `app/static/index.html` -> `/static/js/main.js` -> `/static/js/app.js` | 真实前端加载链路 |
| 兼容副本 | `app/static/app.js` | 当前仍同步保留，不能和 `/static/js/app.js` 分叉 |
| 启动脚本 | `scripts/start-workbench.sh` | 停旧进程、启动 uvicorn |
| 测试 | `tests/test_dev_shelf_api.py`、`tests/test_static_workbench.py` | API 和前端静态契约 |

前端维护硬规则：

- 浏览器真实加载的是 `app/static/js/main.js` 导入的 `app/static/js/app.js`。
- 如果保留 `app/static/app.js`，必须和 `app/static/js/app.js` 同步。
- 测试必须检查真实加载链路，不能只检查兼容副本。
- 不允许再出现“测试过了但浏览器没用那个文件”的状态。

## 6. 核心状态对象

| 对象 | 位置 | 作用 |
| --- | --- | --- |
| intake | `docs/<project_slug>/intake.json` 或临时输入 | 启动 run 的最小输入 |
| run-state | `runs/<run_id>/run-state.json` | 当前事实索引 |
| event | `runs/<run_id>/events/*.json` | 状态变化证据 |
| execution packet | `runs/<run_id>/packets/*-execution-packet.json|md` | 下一轮 agent 执行合同 |
| artifact | `docs/<project_slug>/*.md` 或 `runs/<run_id>/artifacts/` | 流程产物 |
| Gateway session | `runs/<run_id>/gateway/session-*` | 单次 pi-agent 运行记录 |
| runtime events | Gateway session 内 `runtime-events.jsonl` | 实时事件流 |
| transcript | Gateway session 内 transcript | 给聊天视图使用的消息流 |
| candidates | Gateway session 内 candidates | 待确认候选产物 |
| result | Gateway session 内 result | execution 结果登记依据 |

## 7. 工作流状态图

```mermaid
stateDiagram-v2
    [*] --> requirements_drafting
    requirements_drafting --> requirement_confirmation
    requirement_confirmation --> confirmed_requirement: human approves
    requirement_confirmation --> requirements_drafting: human rejects

    confirmed_requirement --> existing_project_analysis: existing project
    existing_project_analysis --> skill_selection: human approves
    existing_project_analysis --> existing_project_analysis: human rejects

    confirmed_requirement --> spec_drafting: new project
    skill_selection --> spec_drafting
    spec_drafting --> spec_confirmation
    spec_confirmation --> reuse_decision: human approves
    spec_confirmation --> spec_drafting: human rejects

    reuse_decision --> implementation_planning
    implementation_planning --> execution_todo_confirmation
    execution_todo_confirmation --> execution: human approves
    execution_todo_confirmation --> implementation_planning: human rejects

    execution --> review
    review --> completed
```

维护重点：

- 现有项目必须先完成人工确认的 `existing_project_analysis`，不能直接跳到后续 playbook/spec。
- artifact 被 rejected 后，router 必须重新生成当前 artifact，而不是推进到下一阶段。
- `stage.execution`、`stage.review`、`stage.completed` 不能被自动吞掉。

## 8. Gateway / 工作台事件模型

浏览器聊天区同时会看到三类来源：

| 来源 | 作用 | 风险 |
| --- | --- | --- |
| SSE stream | Gateway 运行中的实时增量 | 断线、重复事件、半截 delta |
| transcript | Gateway session 的历史消息 | 和 SSE 回放重复 |
| polling snapshot | run/detail/artifact/candidate 的兜底刷新 | 旧 session 或旧 packet 污染当前视图 |

统一规则：

- SSE 是实时体验来源，不是最终事实的唯一来源。
- transcript 是历史回放来源，必须和 SSE 做 key 去重。
- polling 是状态和产物兜底，不能把旧 packet 的 candidate 展示成当前可确认产物。
- candidate 预览必须满足：Gateway completed 且 Gateway session packet path 等于当前 latest packet path。
- 一个 human 未发送消息的 pi-agent 运行，在协作聊天主视图里应该表现为一个持续增长的 assistant turn；工具状态独立展示为 activity/chip，不应该制造多个主 assistant 气泡。

## 9. 文档和运行产物边界

| 类型 | 例子 | 是否应提交 |
| --- | --- | --- |
| 核心维护文档 | `docs/CORE_ARCHITECTURE.md`、`docs/DOCUMENT_INDEX.md`、`docs/dev-shelf-architecture-overview.md` | 应提交 |
| 需求/设计模板 | `templates/`、`schemas/`、`playbooks/` | 应提交 |
| 源码和测试 | `dev_shelf/`、`dev_shelf_gateway/`、`scripts/`、`tests/` | 应提交 |
| 示例或长期样例 run 文档 | 明确标记为样例的 `docs/<slug>/` | 谨慎提交 |
| 当前开发生成的 run 产物 | `docs/hello-worldv0_2/`、`docs/hello-worldv0_3/`、`runs/run_*` | 默认不提交，除非明确作为样例 |
| 本地环境 | `.venv*`、`.pytest_cache`、日志 | 不提交 |

## 10. 必须更新本文件的场景

发生以下任一变化时，先改代码可以，但最终提交前必须更新本文件：

- 浏览器入口、JS 文件加载链路、前端模块边界变化。
- dev-shelf package / scripts / Gateway 入口变化。
- run-state、event、packet、artifact schema 或生命周期变化。
- workbench API 或服务分层变化。
- Gateway 事件来源、transcript 合并、candidate 展示规则变化。
- 新增或废弃核心文档。
- 修复了“架构性 bug”，并且该 bug 说明旧架构图不完整。

## 11. 当前已知技术债

- workbench 前端仍保留 `app/static/app.js` 和 `app/static/js/app.js` 两份文件，当前要求同步，长期应收敛为单一权威入口。
- `app/static/js/` 中早期拆分模块若未进入 `main.js` import 链路，应视为非主路径，不能当作已生效功能。
- dev-shelf 测试环境仍可能出现 `pytest-timeout` 配置 warning，需要对齐依赖环境。
- 历史 `docs/<project_slug>/` 里混有真实流程产物、样例和过期设计，需要依赖 `DOCUMENT_INDEX.md` 管理有效性。
