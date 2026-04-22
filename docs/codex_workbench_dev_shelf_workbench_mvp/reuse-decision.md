# 复用判断：codex-workbench dev-shelf 流程工作台最小改造

## 1. 当前需求简述

这次要把 `/home/hyc/projects/codex-workbench` 从“带聊天框的网页工作台”最小改造成“dev-shelf 流程工作台”。

和历史项目最像的点是：它已经具备读取 dev-shelf run、展示 pending human gate、写回人工确认、渲染 execution packet markdown 的基础能力。本次不是新建 LLM 应用，也不是重做后端流程，而是在现有 FastAPI + 静态前端上调整产品重心和展示语义。

## 2. 可直接复用的部分

### 2.1 dev-shelf API 路由

可直接复用：

- `GET /api/dev-shelf/runs`
- `GET /api/dev-shelf/runs/{run_id}`
- `POST /api/dev-shelf/runs/{run_id}/human-gates/{gate_id}/decision`

理由：这些接口已经贴合本次目标，覆盖 run 列表、run 详情和人工确认写回，是流程工作台的核心后端能力。

### 2.2 `DevShelfReadService` 的读取和确认链路

可直接复用：

- run-state 读取。
- latest packet 读取。
- pending human gate 推断。
- approve/reject 后调用 dev-shelf 脚本写事件。
- 写回后生成下一轮 packet。

理由：这部分已经把文件系统中的 dev-shelf 状态转成浏览器可用数据，并且有 `tests/test_dev_shelf_api.py` 覆盖。第一轮只需要在此基础上补 artifact 文本预览，不应重写状态流转。

### 2.3 前端最小渲染能力

可直接复用：

- run 列表加载和选择。
- pending human gate approve/reject 交互。
- `renderMarkdown()` 的基础 markdown 渲染。
- latest packet markdown 展示能力。

理由：这些能力本身符合目标，只是当前命名、布局和状态文案偏内部化，需要中文化和重排。

### 2.4 测试结构

可直接复用：

- `tests/test_dev_shelf_api.py` 的临时 dev-shelf root 构造方式。
- 直接调用 route 函数验证响应和状态写回的测试方式。

理由：artifact 预览和路径安全边界可以沿用同一测试结构，不需要引入新的测试框架。

## 3. 只能参考思路的部分

### 3.1 旧 session/chat 流程

只能参考：

- in-memory session 的页面组织方式。
- current artifact 的 markdown 展示区。
- activity feed 的事件展示思路。

不能直接作为主流程复用。

理由：旧 session/chat 流程的业务中心是“网页里创建会话、发送消息、确认阶段”，而本次目标是“终端推进 AI 协作，网页展示 dev-shelf run”。二者入口和职责不同。

### 3.2 `CodexAdapter` / `MockCoderAdapter`

只能参考：

- 阶段变更事件如何驱动前端更新。
- artifact_updated 如何刷新当前产物。

不能直接复用为 dev-shelf 主流程。

理由：这些 adapter 在确认需求后会生成 spec、execution todo，绕过了现有项目改造需要的 `existing_project_analysis -> spec -> reuse_decision -> execution_todo` 人工确认链路。第一轮不拆它们，但也不应继续把它们放在主体验中心。

### 3.3 structured-llm-app skill

只能参考：

- “先出 spec，再判断复用，再拆执行”的流程纪律。
- “不要强行复用业务专属结构”的判断原则。

不能复用：

- LLM client 抽象。
- provider 配置模式。
- prompt/schema 服务分层。

理由：本期网页不调用模型，也不新增结构化输出 LLM 能力。

## 4. 明确不能复用的部分

### 4.1 旧聊天入口作为主屏

不能继续复用为主体验。

理由：用户已经明确网页不承担 AI 聊天功能，AI 交流和执行主要发生在终端。继续保留聊天框作为主入口会与目标冲突。

### 4.2 内部英文状态原样展示

不能复用：

- `completed`
- `no_route`
- `not ready`
- `wait_for_human`
- `run_manifest`
- `ready_for_next_stage`
- `awaiting_human`
- `missing`
- `in_review`
- `pending`

理由：需求明确要求把内部术语映射成开发者能看懂的中文状态，不能直接显示这些值。

### 4.3 任意文件路径预览

不能复用“path 字符串即可信”的做法。

理由：artifact 预览会读取文件内容，必须新增路径边界和大小限制。只能读取 dev-shelf root 内的文本文件，不能因为 run-state 写了某个路径就直接读取本机任意文件。

### 4.4 一次性大重构

不能复用“趁机重构整个项目”的思路。

理由：需求明确第一轮只做最小可用改造。旧 session API、adapter 层和测试应保持兼容，避免扩大风险。

## 5. 复用理由

- 后端 dev-shelf 读取链路已经符合业务中心：run、artifact、human gate、packet 都来自真实 dev-shelf 文件状态。
- 人工确认写回链路已有脚本和测试支撑，直接复用能避免重新实现状态机。
- 静态前端现有 JS 足够完成中文映射、布局调整和 artifact 预览选择，不需要新增框架。
- 旧 session/chat 代码虽然不适合作为主体验，但保留它可以降低第一轮兼容风险。
- structured-llm-app 的工程模式不适合本期实现，因为本期没有模型调用、prompt 编排或结构化输出 client。

## 6. 本次项目的调整点

- 在 `DevShelfArtifact` 中增加预览字段，而不是新建一套 artifact API。
- 在 `DevShelfReadService` 中补安全读取方法，只读 dev-shelf root 内文本文件。
- 在前端新增统一中文映射函数，所有用户可见状态都必须经过映射。
- 将 `Run 详情`、`Pending Human Gates`、`Artifacts`、`Latest Execution Packet` 等文案改成中文产品语义。
- 将聊天区从主操作入口降级为只读历史或兼容区域，并移除/隐藏发送补充表单。
- 保留 latest packet 内容，但改成“最新推进建议”，避免直接暴露 packet/ready/decision_type。
- 补充 API 测试覆盖 artifact 预览、路径限制、内容截断或读取失败。

## 7. 最终结论

适合按现有 dev-shelf 读取与确认链路扩展，只复用当前项目中已经稳定的后端 API、读取服务、人工确认写回和基础前端渲染能力。

不适合沿用旧网页聊天主流程，也不适合套用 structured LLM 应用的模型 client / prompt / schema 分层。本次第一轮应在现有结构上小范围扩展，完成 dev-shelf 流程工作台的最小可用改造。
