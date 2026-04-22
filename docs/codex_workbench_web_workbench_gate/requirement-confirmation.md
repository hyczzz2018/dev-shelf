# 需求确认清单：codex-workbench dev-shelf Web Workbench 门禁验证

## 1. 本轮目标

- 重新启动一轮 dev-shelf 现有项目改造流程。
- 改造对象是 `/home/hyc/projects/codex-workbench`。
- 长期目标仍然是把 codex-workbench 改造成 dev-shelf 的 Web Workbench。
- 本轮不是为了马上改代码，而是验证 dev-shelf 的人工确认门禁是否生效。

## 2. 项目上下文

- project_context: `existing_project`
- requires_existing_project_analysis: `true`
- 当前已有雏形：codex-workbench 已初步具备 dev-shelf 只读 Web 界面。
- 当前问题：上一轮从现有项目分析直接跳到了代码实现，中间没有等待人工确认。

## 3. 任务类型建议

- 当前生效 task_type: `general`
- AI 建议 task_type: `feature`
- task_type_status: `tentative`
- 判断理由：本轮目标是在已有 FastAPI + 静态前端项目上继续扩展 dev-shelf Web Workbench 能力，更像在现有项目中新增或完善能力；但用户明确要求先验证门禁而不是立即实现，所以确认前先按 `general` 路由。

## 4. 本轮范围

本轮只允许：

- 创建本次 dev-shelf run，并写入 `runs/` 目录。
- 产出 `existing_project_analysis`。
- 将 `existing_project_analysis` 置为等待人工确认。
- 验证 router 当前返回 `wait_for_human`。

本轮不允许：

- 写 spec。
- 生成 execution_todo。
- 修改 `/home/hyc/projects/codex-workbench` 的任何代码。
- 写回 codex-workbench 运行状态。
- 接数据库。
- 自动调用 AI。

## 5. 必须保持不变的行为

- codex-workbench 当前代码保持不变。
- dev-shelf 的人工确认门禁必须生效。
- 在人工确认前，不允许进入 spec、execution_todo 或代码实现。

## 6. 需要人工确认的问题

- 是否确认本轮 `existing_project_analysis` 内容有效？
- 是否允许在确认后进入 spec？
- 是否接受 AI 建议的 task_type 为 `feature`？
