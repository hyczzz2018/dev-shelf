# 复用判断：codex-workbench Web Workbench 第二阶段

## 1. 当前需求简述

本次要把 codex-workbench 从 dev-shelf 只读 run 浏览器推进到可处理人工确认门禁的 Web Workbench。

核心能力：

- 展示 pending human gate。
- 允许人工批准或拒绝 artifact gate。
- 通过 dev-shelf event / state_updater 写回状态。
- 重新 router 并刷新下一轮 execution packet。

这与已有雏形最像的部分是：

- 已经能扫描 dev-shelf `runs/`。
- 已经能读取 `run-state.json`。
- 已经能展示 artifacts 和 latest packet。
- 已经有 FastAPI 路由、Pydantic schema、静态前端和 pytest API 测试结构。

## 2. 可直接复用的部分

### 2.1 codex-workbench 现有 FastAPI 结构

可直接复用：

- `app/main.py` 中的 FastAPI 应用和静态文件挂载。
- `app/api/routes.py` 中集中注册 API 的方式。
- 现有 `APIRouter` 风格。

理由：

- 第二阶段仍是 HTTP API + 静态前端，不需要引入新框架。
- 现有路由文件已经承载 dev-shelf 只读 API，扩展成本低。

### 2.2 dev-shelf 只读服务结构

可直接复用：

- `app/services/dev_shelf.py` 的 dev-shelf root 定位方式。
- run id 校验。
- `run-state.json` 读取。
- latest packet 读取。
- artifact 列表构造。

理由：

- 第二阶段需要在同一个 run 详情接口里追加 pending gate 和 router 信息。
- 已有服务已经封装了文件系统读取边界，适合继续扩展。

### 2.3 dev-shelf 事件和状态更新脚本

可直接复用：

- `scripts/dev_shelf_emit_event.py`
- `scripts/dev_shelf_state_updater.py`
- `scripts/dev_shelf_runner.py`
- `scripts/dev_shelf_router.py`

理由：

- spec 明确禁止后端直接手写 run-state。
- 这些脚本已经是 dev-shelf 当前事件、状态和 packet 的权威入口。

### 2.4 前端 run 详情展示结构

可直接复用：

- 当前 dev-shelf run 列表。
- 当前 run 详情 meta 区。
- artifact 列表样式。
- latest packet 展示区。
- `renderMarkdown` 和基础状态刷新逻辑。

理由：

- pending gate 本质上是 run 详情的一部分，不需要新页面。
- 现有 UI 已经按 run 维度组织信息。

### 2.5 测试结构

可直接复用：

- `tests/test_dev_shelf_api.py` 的临时 dev-shelf run 构造方式。
- 原有 API 函数级测试模式。

理由：

- 第二阶段核心风险在 API 行为和文件写回，适合用临时目录构造 run 来测试。

## 3. 只能参考思路的部分

### 3.1 现有 session confirm 流程

只能参考：

- confirm endpoint 的请求/响应形态。
- 前端按钮 loading 和刷新思路。

不能直接复用：

- session confirm 的业务状态机。
- `workflow_service.confirm_stage`。

理由：

- dev-shelf gate 确认必须写 event / run-state，不是 codex-workbench 内存 session 状态。

### 3.2 websocket 活动流

只能参考：

- 未来可以把 dev-shelf gate 确认结果推送到前端。

本阶段不复用：

- 不要求 dev-shelf run 详情通过 websocket 实时刷新。

理由：

- 第二阶段最小目标是 HTTP 确认后刷新，不引入实时协作复杂度。

### 3.3 structured-llm-app skill

只能参考：

- “不要硬套业务服务，只复用稳定基础设施”的判断原则。

不复用：

- LLM client、provider 配置、prompt 组织。

理由：

- 本阶段不自动调用 AI，也不是结构化输出 LLM 应用。

## 4. 明确不能复用的部分

- 不能复用 codex-workbench 的内存 session store 来保存 dev-shelf run 状态。
- 不能复用 session workflow 作为 dev-shelf 状态机。
- 不能复用 adapter / runner 的自动 AI 调用路径。
- 不能把 dev-shelf gate 确认写成普通前端本地状态。
- 不能直接修改 `run-state.json` 而不生成 event。
- 不能在确认 gate 后自动执行下一 manifest。

## 5. 复用理由

本次适合复用现有 codex-workbench 的 Web 壳和 dev-shelf 只读服务，而不适合复用旧 session 工作流。

理由：

- Web 壳、静态 UI 和 API 路由是通用基础设施。
- dev-shelf run 的权威状态在文件系统，不在 codex-workbench 内存。
- 人工确认门禁的关键是事件可追踪和 router 重新计算，必须使用 dev-shelf 当前脚本或等价调用。
- 旧 session confirm 流程服务的是 codex-workbench 自己的 MVP 状态机，和 dev-shelf run-state 不是同一个状态源。

## 6. 本次项目的调整点

后续实现时应调整：

- 在 `app/schemas/dev_shelf.py` 增加 pending gate、router result 和 decision request/response schema。
- 在 `app/services/dev_shelf.py` 增加有限写事件能力，但只写 dev-shelf event 和 run-state。
- 在 `app/api/routes.py` 增加 gate decision endpoint。
- 在 `app/static/index.html` 增加 pending gate 确认区。
- 在 `app/static/app.js` 增加确认请求、错误处理和成功后刷新逻辑。
- 在 `app/static/styles.css` 增加确认区样式。
- 在 `tests/test_dev_shelf_api.py` 增加 gate 确认写回和 router 刷新测试。

后续实现时不应调整：

- `app/services/workflow.py`
- `app/services/adapters/*`
- `app/services/runners.py`
- session websocket 主流程

## 7. 最终结论

适合按旧模式扩展，但只复用基础设施和只读 run 浏览结构。

明确结论：

- 直接复用 FastAPI 路由、dev-shelf 文件读取服务、静态 UI 布局和测试结构。
- 参考 session confirm 的交互形态，但不复用其状态机。
- dev-shelf 状态写回必须通过 event / state_updater / runner 流程。
- 在 `execution_todo` 人工确认前，不允许修改 codex-workbench 代码。
