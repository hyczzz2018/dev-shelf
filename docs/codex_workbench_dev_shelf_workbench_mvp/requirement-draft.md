# 需求草稿：codex-workbench dev-shelf 流程工作台最小改造

## 一句话摘要

把 codex-workbench 从带聊天框的网页工作台最小改造成 dev-shelf 流程工作台。

## 原始需求草稿

用户希望对 /home/hyc/projects/codex-workbench 做一轮现有项目改造。目标是把它从“带聊天框的网页工作台”重构为“dev-shelf 流程工作台”。新的网页不承担 AI 聊天功能，AI 交流和执行主要发生在终端里。网页负责展示 dev-shelf 当前任务进度、等待确认事项、下一步建议，以及需求清单、待确认项、spec、复用判断、执行待办等中间产物的浏览。重点优化包括：移除或弱化聊天框；增强 run 进度展示；支持打开和预览中间产物；把 run-state、router、wait_for_human、packet、artifact 等内部术语映射成开发人员能看懂的中文状态；completed、no_route、not ready 等英文状态不能直接展示给用户；第一轮只做最小可用改造方案，不一次性重构整个项目。

## AI 初步任务分类

- 建议分类：feature
- 当前状态：待确认
- 当前生效分类：general
- 说明：在任务分类确认前，先按 general 启动，避免过早绑定流程。
- 分类简介：适合在现有项目中新增能力、扩展流程或补齐一段功能链路。
- 判断依据：这是在已有 FastAPI + 静态前端项目上新增/调整 dev-shelf 流程可视化能力，同时收敛旧聊天入口，核心目标是补齐一段产品功能链路。

## 项目上下文

- 项目上下文：existing_project
- 是否需要现有项目分析：是
- 说明：进入 spec 前必须先产出 `existing_project_analysis`。

## 补充说明

- 已知相关入口包括 FastAPI API、dev-shelf 读取服务、静态前端页面和测试。
- 必须保持现有 dev-shelf run 读取与人工确认能力的兼容性。

## 当前约束

- 目标项目路径：/home/hyc/projects/codex-workbench
- 确认链路完成前不修改目标项目代码。
- 第一轮只做最小可用改造，不进行大规模重构。
- 网页不承担主要 AI 聊天功能，AI 交流和执行主要发生在终端。
- 内部英文状态和术语不得直接展示给最终开发者用户。

## 当前阶段

这还是需求草稿，尚未形成需求确认清单。
