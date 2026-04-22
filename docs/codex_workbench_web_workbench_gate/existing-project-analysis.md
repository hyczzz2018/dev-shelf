# 现有项目分析：codex-workbench dev-shelf Web Workbench 门禁验证

## 1. 改造目标

- 重新按 dev-shelf 现有项目改造流程推进 `/home/hyc/projects/codex-workbench`。
- 验证 `existing_project_analysis` 产出后必须停在人工确认门禁。
- 长期目标仍然是 codex-workbench 作为 dev-shelf Web Workbench。
- 本轮不做代码实现，只验证流程门禁。

## 2. 当前项目路径

- 当前项目路径：`/home/hyc/projects/codex-workbench`
- dev-shelf 路径：`/home/hyc/projects/dev-shelf`
- 本轮禁止修改 codex-workbench 代码。

## 3. 相关入口文件

已知相关文件：

- `/home/hyc/projects/codex-workbench/app/main.py`
- `/home/hyc/projects/codex-workbench/app/api/routes.py`
- `/home/hyc/projects/codex-workbench/app/services/dev_shelf.py`
- `/home/hyc/projects/codex-workbench/app/schemas/dev_shelf.py`
- `/home/hyc/projects/codex-workbench/app/static/index.html`
- `/home/hyc/projects/codex-workbench/app/static/app.js`
- `/home/hyc/projects/codex-workbench/app/static/styles.css`
- `/home/hyc/projects/codex-workbench/tests/test_dev_shelf_api.py`

## 4. 相关模块

- FastAPI 应用入口和静态文件挂载。
- 现有 session、artifact、confirm、websocket 路由。
- dev-shelf 只读 run 扫描服务。
- dev-shelf run 列表和 run 详情前端展示区。
- pytest API 测试。

## 5. 当前行为摘要

- codex-workbench 是 FastAPI + 静态前端项目。
- 现有功能包含 session 创建、阶段确认、artifact 查看、websocket 活动流。
- 已有 dev-shelf 只读雏形会读取 `/home/hyc/projects/dev-shelf/runs`。
- 当前只读雏形可以展示 run 列表、run-state 摘要、artifact 列表和最新 execution packet。
- 上一轮流程问题不是功能本身，而是 dev-shelf 门禁没有严格停住。

## 6. 必须保持不变的行为

- 在人工确认前，不允许写 spec。
- 在人工确认前，不允许生成 execution_todo。
- 在人工确认前，不允许修改 `/home/hyc/projects/codex-workbench`。
- 保留现有 codex-workbench session、artifact、confirm、websocket 功能。
- 保留第一轮 dev-shelf 只读 Web 界面雏形现状。

## 7. 可能受影响范围

本轮不改代码，因此实际影响范围应限于 dev-shelf run 文件：

- `runs/<run_id>/run-state.json`
- `runs/<run_id>/events/`
- `runs/<run_id>/packets/`
- `docs/codex_workbench_web_workbench_gate/`

后续如果人工确认后进入 spec，才可能涉及 codex-workbench 的后端 API、只读服务、前端展示和测试。

## 8. 可复用代码或结构

- 可复用已有 dev-shelf run-state、events、packets、artifacts 文件化流程。
- 可复用 `template.existing-project-analysis` 的人工确认门禁。
- 可复用 codex-workbench 已有 FastAPI + 静态前端结构。
- 可复用现有 dev-shelf 只读 API 和 UI 雏形作为后续 spec 输入。

## 9. 不建议改动的部分

本轮不建议改动任何 codex-workbench 文件。

后续也不建议在没有 spec 和 execution_todo 的情况下改动：

- `app/services/workflow.py`
- adapter / runner 相关模块
- websocket 事件机制
- 已有 session 状态机

## 10. 风险点

- 如果现有项目分析产出后继续写 spec，说明人工门禁失效。
- 如果现有项目分析产出后修改 codex-workbench 代码，说明实现阶段越界。
- 如果 router 没有返回 `wait_for_human`，说明 pending gate 或 artifact 状态没有正确写入 run-state。
- 如果 task_type 直接确认为某类任务，可能绕过本轮对“AI 建议、人确认”的验证目标。

## 11. 待确认问题

- 是否确认这份 `existing_project_analysis` 内容有效？
- 是否允许确认后进入 spec？
- 是否接受 AI 建议的 task_type 为 `feature`？
- 后续 spec 是否继续保持第一轮只读、不写回、不接数据库、不自动调用 AI 的边界？

## 12. 是否允许进入 spec

建议结论：可以进入 spec，但必须先由人工确认本分析。

当前执行结论：在人工确认前，暂不允许进入 spec。
