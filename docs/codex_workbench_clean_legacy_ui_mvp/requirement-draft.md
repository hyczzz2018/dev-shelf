# 需求草稿：codex-workbench 清理旧会话 UI 最小改造

## 一句话摘要

清理 codex-workbench 页面上所有旧会话相关 UI，让页面只保留 dev-shelf run 浏览、进度、等待确认、中间产物预览和推进建议。

## 原始需求草稿

用户希望用 dev-shelf 对 /home/hyc/projects/codex-workbench 做一轮小改造。当前页面已经是 dev-shelf 流程工作台，但仍残留旧会话入口、当前会话、阶段面板、旧会话产物、历史记录、活动流等旧功能区域。这些区域现在没有实际意义，会干扰开发人员理解。目标是清理网页上所有旧会话相关 UI，让页面只保留 dev-shelf run 列表、当前任务进度、等待确认、中间产物、产物预览、最新推进建议。第一轮优先清理前端可见区域，后端旧 session/chat API 是否删除暂不决定。必须保持 dev-shelf run 浏览、artifact 预览、人工确认 approve/reject 能力不回退。必须按 dev-shelf 现有项目改造流程推进，先生成需求确认清单和 spec，不直接改代码。

## AI 初步任务分类

- 已确认分类：feature
- 当前状态：已确认
- 分类简介：适合在现有项目中新增能力、扩展流程或补齐一段功能链路。
- 判断依据：这是在已有 codex-workbench 项目上清理旧 UI 并保留 dev-shelf 工作台能力，属于现有功能的增量改造。

## 项目上下文

- 项目上下文：existing_project
- 是否需要现有项目分析：是
- 说明：进入 spec 前必须先产出 `existing_project_analysis`。

## 补充说明

- 上一轮已经把页面主体验改为 dev-shelf 流程工作台，本轮聚焦清理剩余 legacy UI。
- 由于这是现有项目改造，进入 spec 前必须先完成 existing_project_analysis 并人工确认。

## 当前约束

- 不直接修改 /home/hyc/projects/codex-workbench 代码，先完成需求确认、现有项目分析和 spec 门禁。
- 第一轮优先清理前端可见区域，不急于删除后端旧 session/chat API。
- 保持 dev-shelf run 浏览、artifact 预览、人工确认 approve/reject 能力不回退。
- 页面最终只保留 dev-shelf run 列表、当前任务进度、等待确认、中间产物、产物预览、最新推进建议。

## 当前阶段

这还是需求草稿，尚未形成需求确认清单。
