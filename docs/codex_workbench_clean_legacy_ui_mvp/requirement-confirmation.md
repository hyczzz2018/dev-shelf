# 需求确认清单：codex-workbench 清理旧会话 UI 最小改造

## 1. 需求名称

codex-workbench 清理旧会话 UI 最小改造。

## 2. 这版需求要解决什么问题

- 用户是使用 codex-workbench 查看 dev-shelf run 状态的开发人员。
- 当前页面虽然已经以 dev-shelf 流程工作台为主，但仍暴露旧会话入口、当前会话、阶段面板、旧会话产物、历史记录、活动流等旧功能区域。
- 这些旧区域已经不是当前工作流的主入口，会干扰开发人员理解页面职责。
- 本轮目标是只清理前端可见区域，让页面聚焦 dev-shelf run 浏览、进度、确认、产物预览和推进建议。

## 3. 目标结果是否清楚

目标结果清楚。

- 打开 `/home/hyc/projects/codex-workbench` 的网页后，开发人员看到的是 dev-shelf 流程工作台，而不是旧 session/chat 工作台。
- 页面可见主功能只围绕 dev-shelf run 展开。
- 可以通过页面继续浏览 run、查看当前任务进度、处理等待确认事项、预览中间产物、查看最新推进建议。
- 旧 session/chat 的后端 API 是否删除不在本轮决定范围内。
- 本轮结果可以通过浏览页面、检查 DOM 文案、调用 dev-shelf API、运行现有测试来验证。

## 4. 范围是否清楚

### 4.1 本期要做什么

- 清理网页上所有旧会话相关可见 UI。
- 移除或隐藏以下旧区域的用户可见入口：
  - 旧会话入口
  - 当前会话
  - 阶段面板
  - 旧会话产物
  - 历史记录
  - 活动流
- 保留并强化以下 dev-shelf 工作台区域：
  - dev-shelf run 列表
  - 当前任务进度
  - 等待确认
  - 中间产物
  - 产物预览
  - 最新推进建议
- 保持人工确认 approve/reject 链路可用。
- 保持 artifact 预览能力可用。
- 保持 run 列表刷新、选择 run、展示 run 详情的能力可用。
- 保持关键状态中文化，不重新暴露 `completed`、`no_route`、`not ready`、`wait_for_human` 等内部状态。

### 4.2 本期不做什么

- 不急于删除后端旧 session/chat API。
- 不重构 dev-shelf 后端服务层。
- 不改变 dev-shelf run-state、packet、artifact 的数据结构。
- 不新增数据库或持久化机制。
- 不新增 AI 聊天功能。
- 不调整 dev-shelf 流程规则或人工门禁规则。
- 不在需求确认、现有项目分析、spec、执行待办通过前修改 codex-workbench 代码。

## 5. 业务流程是否清楚

主流程清楚。

1. 开发人员打开 codex-workbench 页面。
2. 页面读取 dev-shelf run 列表。
3. 开发人员选择一个 run。
4. 页面展示当前任务进度、等待确认事项、中间产物和最新推进建议。
5. 如果 run 正在等待人工确认，开发人员可以在页面上确认通过或退回修改。
6. 页面刷新 run 详情，继续展示最新状态和产物预览。

本轮不再让开发人员从页面创建旧会话、查看旧会话消息、通过旧聊天框补充需求，AI 交流和执行仍主要发生在终端。

## 6. 关键对象是否清楚

关键对象清楚。

- dev-shelf run：页面的核心浏览对象。
- run 列表项：用于选择当前 run。
- run 详情：当前阶段、状态、任务摘要、下一步建议。
- pending human gate：等待确认事项，支持 approve/reject。
- artifact：中间产物，支持列表浏览和内容预览。
- latest execution packet：页面展示为“最新推进建议”。

本轮不新增数据库对象。旧 session、message、legacy artifact 仍可能存在于后端或旧代码中，但不再作为页面可见主对象。

## 7. 模型参与边界是否清楚

本轮页面改造不涉及模型判断。

- 模型不负责页面运行时判断。
- 模型不负责自动确认 gate。
- 模型不负责读取或改写 run-state。
- 页面行为必须由前端和现有 dev-shelf API 的程序逻辑保证。
- AI 交流和执行仍主要发生在终端里的 dev-shelf / Codex 流程中。

## 8. 风险和待确认项是否列出

风险：

- 如果只隐藏旧 UI 但保留旧 JS 绑定，可能出现空 DOM 查询、事件绑定报错或 websocket 逻辑异常。
- 如果删除旧 UI 时误删共享 DOM、CSS 或状态渲染逻辑，可能影响 dev-shelf run 列表和详情区域。
- 如果移除旧 activity/message 渲染逻辑不完整，可能出现浏览器控制台错误。
- 如果清理过度并删除旧 session/chat API 或旧测试，会扩大本轮风险。
- 如果只改页面不跑测试，approve/reject 或 artifact 预览可能发生回退而不被发现。

待确认项：

- 本轮是否允许彻底删除前端旧 session/chat 相关 JS 逻辑，还是只删除可见 DOM 并保留未使用逻辑？
- 页面是否需要保留任何“兼容旧流程”的入口文案？当前需求倾向于不保留。
- 后续是否另起一轮决定后端旧 session/chat API 删除策略？当前不在本轮范围内。

## 9. 是否需要先组内讨论

不需要先组内讨论，可以由开发者直接确认后进入 dev-shelf 后续流程。

原因：

- 目标明确，是对上一轮 dev-shelf 工作台的前端可见区域收口。
- 本轮边界较小，优先清理页面旧 UI，不动后端 API 删除策略。
- 关键不回退能力已经明确：run 浏览、artifact 预览、approve/reject。

## 10. 当前结论

这版需求已经足够清楚，可以直接进入 dev-shelf 后续流程。

但由于这是对 `/home/hyc/projects/codex-workbench` 的现有项目改造，必须遵守现有项目改造门禁：

- 需求确认清单通过后，先产出并确认 `existing_project_analysis`。
- `existing_project_analysis` 人工确认前，不允许写 spec。
- spec 人工确认前，不允许产出复用判断或执行待办。
- execution_todo 人工确认前，不允许修改 codex-workbench 代码。
