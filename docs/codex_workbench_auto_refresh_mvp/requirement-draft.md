# 需求草稿：codex-workbench 流程工作台最小可用自动刷新

用户希望用 dev-shelf 改造现有项目 `/home/hyc/projects/codex-workbench`，为流程工作台补一轮最小可用自动刷新。

目标是：

- 当某个 run 的 `run-state`
- 待确认项
- 最新 execution packet
- 中间产物

发生变化时，页面在不手动刷新浏览器的情况下自动更新。

当前页面已经是 dev-shelf 流程工作台，具备：

- run 列表浏览
- 当前任务进度展示
- 等待确认 approve/reject
- 中间产物列表与预览
- 最新推进建议展示

当前缺口是：

- 页面只有首次加载和手工点击“刷新”时才会重新读取数据
- 如果 run 在后台被终端推进、被网页确认、或有新的 packet / artifact 写入，当前打开的页面不会自动感知
- 开发者需要手动刷新浏览器或点击刷新按钮，体验割裂

第一轮倾向：

- 只做最小可用自动刷新
- 优先考虑 HTTP 轮询
- 不急着做 WebSocket / SSE
- 不改变现有 approve/reject、artifact 预览和 run 浏览能力
- 不顺手重做前端架构
