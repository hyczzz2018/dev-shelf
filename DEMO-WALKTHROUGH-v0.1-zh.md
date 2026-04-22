# dev-shelf 演示流程示例 v0.1

## 1. 演示目标

这份文档用一个实际开发场景说明 `dev-shelf` 如何工作：

```text
开发者提出需求
-> agent 按 dev-shelf 流程拆解
-> 每个阶段产生可查看的中间产物
-> 关键节点等待人工确认
-> 确认后才进入下一阶段
-> 最后才允许改代码
```

示例场景：

```text
把 codex-workbench 的 dev-shelf 工作台改造成只读监控台，并增加最小可用自动刷新。
```

当前单智能体阶段的边界：

- 终端负责和 agent 交流、人工确认、继续推进任务。
- 网页工作台只负责查看任务状态、任务列表、中间产物和最新执行说明。
- 网页不负责确认、不负责唤醒终端 agent、不负责推进流程。

## 2. 开发者第一次输入

开发者在终端中输入：

```text
我想用 dev-shelf 对 /home/hyc/projects/codex-workbench 做一轮现有项目改造。

目标是：把当前 dev-shelf 流程工作台收口为“只读监控台 + 自动刷新”。

背景：
单智能体阶段不再让网页端承担人工确认和流程推进。
确认、继续执行、与 coding agent 的交互都统一发生在终端。
网页工作台只负责查看任务列表、当前任务进度、待确认项、中间产物、产物预览和最新 execution packet。

本轮边界：
- 不做 WebSocket。
- 不做网页驱动终端 agent。
- 不做网页 approve/reject。
- 不引入数据库。
- 不恢复旧聊天框。
- 第一轮只做 HTTP 轮询版自动刷新。

请按 dev-shelf 现有项目改造流程推进，先产出需求确认清单，不要直接改代码。

任务分类建议：
- task_type: feature
- project_context: existing_project
- mode: standard
```

## 3. agent 第一次回复

agent 不应该直接改代码，而应该先进入需求确认。

示例回复：

```text
已按 dev-shelf 现有项目改造流程启动新 run。

当前判断：
- 任务类型：功能开发 feature
- 项目上下文：已有项目 existing_project
- 流程模式：standard

我已生成需求确认清单，当前停在第一个人工确认点。

请确认：
1. 是否接受“只读监控台 + 自动刷新”作为本轮目标？
2. 是否确认网页端不再承担 approve / reject？
3. 是否确认第一轮只做 HTTP 轮询，不做 WebSocket？
4. 是否确认代码实现前必须先完成现有项目分析、spec、复用判断和执行待办？

需求确认清单路径：
docs/codex_workbench_readonly_monitor_auto_refresh/requirement-confirmation.md

当前禁止：
- 禁止直接修改 /home/hyc/projects/codex-workbench 代码
- 禁止直接写 spec
- 禁止跳过现有项目分析
```

## 4. 后台此时产生的东西

agent 在后台会创建一组可审计文件。

典型结构：

```text
docs/
  codex_workbench_readonly_monitor_auto_refresh/
    requirement-draft.md
    requirement-confirmation.md

runs/
  run_codex_workbench_readonly_monitor_auto_refresh_202604210001/
    run-state.json
    README.md
    events/
    packets/
      0001-execution-packet.json
      0001-execution-packet.md
    artifacts/
```

这些文件的含义：

| 文件 | 作用 |
| --- | --- |
| `requirement-draft.md` | 保存开发者最初的粗略需求 |
| `requirement-confirmation.md` | 把粗略需求整理成可人工确认的清单 |
| `run-state.json` | 记录当前任务状态、阶段、待确认项和产物索引 |
| `0001-execution-packet.md` | 给 agent 的下一步执行说明 |
| `events/` | 后续保存人工确认、阶段切换等事件 |
| `artifacts/` | 保存与本次 run 强绑定的运行期产物 |

此时 `run-state.json` 中的关键状态类似：

```json
{
  "run_id": "run_codex_workbench_readonly_monitor_auto_refresh_202604210001",
  "project_name": "codex-workbench 只读监控台自动刷新",
  "task_type": "feature",
  "project_context": "existing_project",
  "current_stage": "requirement_confirmation",
  "status": "awaiting_human"
}
```

人话解释：

```text
当前任务正在等待人工确认需求。
确认前不允许进入现有项目分析，不允许写 spec，不允许改代码。
```

## 5. 开发者确认需求

开发者在终端输入：

```text
确认。需求确认清单通过。
本轮目标就是只读监控台 + HTTP 轮询自动刷新。
网页不做确认和流程推进，确认统一在终端完成。
继续进入现有项目分析。
```

agent 应该做两件事：

1. 把人工确认写入状态事件。
2. 重新调用下一步判断器，进入现有项目分析。

后台新增事件示例：

```text
runs/run_codex_workbench_readonly_monitor_auto_refresh_202604210001/events/
  0001-requirement-confirmation-approved.json
```

事件内容示意：

```json
{
  "event_type": "artifact_status_changed",
  "actor": "human",
  "artifact_id": "requirement_confirmation_checklist",
  "artifact_status": "approved",
  "note": "需求确认清单已人工确认通过。"
}
```

## 6. agent 进入现有项目分析

agent 示例回复：

```text
需求确认已通过。

我将进入现有项目分析阶段，先读取 /home/hyc/projects/codex-workbench 的结构和现有工作台实现。

分析目标：
- 当前工作台页面入口在哪里
- run 列表、当前 run、artifact 预览分别由哪些接口和前端逻辑支撑
- approve / reject 操作入口在哪里
- 自动刷新最小改造应落在哪些文件
- 哪些旧会话能力需要保持只读或清理

本阶段只做分析，不修改代码。
```

后台随后产生：

```text
docs/codex_workbench_readonly_monitor_auto_refresh/existing-project-analysis.md
```

这个产物应该包含：

- 现有项目目录概览
- 工作台前端入口
- 后端 API 入口
- 当前 run 数据读取方式
- 当前 approve / reject 操作位置
- 自动刷新可改造点
- 风险和不改动边界

完成后 agent 应该停下来等待确认。

示例回复：

```text
现有项目分析已完成，当前等待人工确认。

产物路径：
docs/codex_workbench_readonly_monitor_auto_refresh/existing-project-analysis.md

结论摘要：
- 当前工作台可以保留 run 列表、当前进度、artifact 预览和 packet 展示。
- approve / reject 入口应从网页交互中移除或隐藏。
- 自动刷新第一轮可用 HTTP 轮询实现。
- 不需要引入 WebSocket。
- 不需要改数据库。
- 不应恢复旧聊天框。

请确认这份现有项目分析是否通过。
确认前禁止写 spec、拆待办或修改代码。
```

## 7. 开发者确认现有项目分析

开发者输入：

```text
确认现有项目分析通过。
按这个边界继续写 spec。
```

后台新增事件：

```text
events/0002-existing-project-analysis-approved.json
```

随后 agent 进入方案设计。

## 8. agent 生成 spec

agent 示例回复：

```text
我已基于需求确认清单和现有项目分析生成 spec。

产物路径：
docs/codex_workbench_readonly_monitor_auto_refresh/spec.md

本轮 spec 核心边界：
- 工作台定位为只读监控台。
- 移除网页 approve / reject 入口。
- 页面文案明确提示：确认和执行请回到终端完成。
- 保留任务列表、当前任务进度、待确认项、中间产物列表、产物预览、最新 packet。
- 增加 HTTP 轮询自动刷新。
- 不做 WebSocket，不做网页驱动终端 agent。

请确认这份 spec 是否通过。
确认前禁止生成复用判断、执行待办或修改代码。
```

后台产生：

```text
docs/codex_workbench_readonly_monitor_auto_refresh/spec.md
packets/0003-execution-packet.json
packets/0003-execution-packet.md
```

## 9. 开发者确认 spec

开发者输入：

```text
确认 spec 通过。
继续做复用判断。
```

后台新增事件：

```text
events/0003-spec-approved.json
```

## 10. agent 生成复用判断

agent 示例回复：

```text
我已生成复用判断。

产物路径：
docs/codex_workbench_readonly_monitor_auto_refresh/reuse-decision.md

复用结论：
- 复用现有 dev-shelf run 读取 API。
- 复用现有 artifact 预览能力。
- 复用现有页面结构和状态渲染逻辑。
- 不新增数据库。
- 不引入 WebSocket。
- 自动刷新使用前端定时轮询已有接口。
- approve / reject 后端接口暂不删除，前端先移除入口，避免扩大改造范围。

请确认复用判断是否通过。
确认前禁止拆执行待办或修改代码。
```

后台产生：

```text
docs/codex_workbench_readonly_monitor_auto_refresh/reuse-decision.md
```

## 11. 开发者确认复用判断

开发者输入：

```text
确认复用判断通过。
继续拆执行待办。
```

后台新增事件：

```text
events/0004-reuse-decision-approved.json
```

## 12. agent 生成执行待办

agent 示例回复：

```text
我已生成执行待办。

产物路径：
docs/codex_workbench_readonly_monitor_auto_refresh/execution-todo.md

待办摘要：
1. 清理网页 approve / reject 操作入口。
2. 调整文案，明确网页只负责查看，确认回终端完成。
3. 保留 run 列表、当前进度、待确认项、中间产物、预览和 packet。
4. 增加最小 HTTP 轮询自动刷新。
5. 验证 run 状态变化、artifact 变化和 packet 变化能自动反映到页面。
6. 确认旧聊天框和旧会话入口没有被重新引入。

请确认执行待办是否通过。
确认后才允许进入代码修改。
```

后台产生：

```text
docs/codex_workbench_readonly_monitor_auto_refresh/execution-todo.md
```

## 13. 开发者确认执行待办

开发者输入：

```text
确认执行待办通过。
现在可以按待办修改代码。
```

后台新增事件：

```text
events/0005-execution-todo-approved.json
```

此时才允许 agent 修改代码。

## 14. agent 开始实现

agent 示例回复：

```text
执行待办已确认。
现在进入代码实现阶段。

我会按待办进行最小改造：
- 清理前端确认操作入口
- 调整只读监控台文案
- 增加 HTTP 轮询刷新
- 保持现有 run 浏览和 artifact 预览能力不回退

实现完成后会运行可用的检查，并输出 review-report 和 final-summary。
```

代码修改完成后，后台最终产生：

```text
docs/codex_workbench_readonly_monitor_auto_refresh/review-report.md
docs/codex_workbench_readonly_monitor_auto_refresh/final-summary.md
```

也可能在 run 目录中产生：

```text
runs/run_codex_workbench_readonly_monitor_auto_refresh_202604210001/artifacts/
  review-report.md
  final-summary.md
```

## 15. 总流程图

```mermaid
flowchart TD
    A[开发者输入粗略需求] --> B[agent 创建 run]
    B --> C[生成需求草稿 requirement-draft]
    C --> D[生成需求确认清单 requirement-confirmation]
    D --> E{人工确认需求?}
    E -- 否 --> D
    E -- 是 --> F[现有项目分析 existing-project-analysis]
    F --> G{人工确认分析?}
    G -- 否 --> F
    G -- 是 --> H[方案设计 spec]
    H --> I{人工确认 spec?}
    I -- 否 --> H
    I -- 是 --> J[复用判断 reuse-decision]
    J --> K{人工确认复用判断?}
    K -- 否 --> J
    K -- 是 --> L[执行待办 execution-todo]
    L --> M{人工确认待办?}
    M -- 否 --> L
    M -- 是 --> N[代码实现]
    N --> O[检查报告 review-report]
    O --> P[最终总结 final-summary]
    P --> Q[任务完成 completed]
```

## 16. 每个阶段产物汇总

| 阶段 | 产物 | 人工确认 | 说明 |
| --- | --- | --- | --- |
| 需求输入 | `requirement-draft.md` | 否 | 保存原始粗略需求 |
| 需求确认 | `requirement-confirmation.md` | 是 | 把需求变成确认清单 |
| 现有项目分析 | `existing-project-analysis.md` | 是 | 改造旧项目之前先读懂现状 |
| 方案设计 | `spec.md` | 是 | 明确目标、边界、非目标和验收标准 |
| 复用判断 | `reuse-decision.md` | 是 | 判断复用哪些已有代码和流程 |
| 执行拆解 | `execution-todo.md` | 是 | 拆成可执行任务，确认后才能改代码 |
| 代码实现 | 代码变更 | 否 | 按已确认待办执行 |
| 检查复盘 | `review-report.md` | 可选 | 检查偏差、风险和测试结果 |
| 最终收口 | `final-summary.md` | 否 | 总结本轮产出和后续事项 |

## 17. 演示时可以强调的点

`dev-shelf` 的价值不是让 AI 更会聊天，而是让 AI 编程过程进入可控流程。

它解决的是：

- 需求没有确认就开始写代码
- 旧项目没分析就直接改
- 中间产物散落在聊天记录里
- 人工确认没有留痕
- AI 跑偏后难以复盘
- 企业场景下无法解释“为什么这么改”

一句话总结：

```text
dev-shelf 让 AI 编程从临时对话，变成有状态、有产物、有确认、有审计的开发流程。
```

