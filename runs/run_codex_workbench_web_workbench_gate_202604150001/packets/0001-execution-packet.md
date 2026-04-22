# Execution Packet: template.existing-project-analysis

- decision_type: `run_manifest`
- ready: `True`
- current_stage: `confirmed_requirement`
- run_status: `ready_for_next_stage`

## Manifest

- id: `template.existing-project-analysis`
- kind: `template`
- name: 现有项目分析模板
- purpose: 在改造已有项目时，先分析旧系统入口、模块、行为约束和风险，再决定是否进入 spec。

## References To Load

- `templates/existing-project-analysis-template-zh.md`
- `templates/requirement-vs-spec-vs-todo-zh.md`
- `catalog/task-routing-zh.md`

## Outputs To Produce

- `existing_project_analysis` (markdown): 列出改造目标、项目路径、入口文件、相关模块、当前行为、保持不变的行为、影响范围、复用结构、风险和是否允许进入 spec。

## Human Gate

- required: `True`
- label: 现有项目分析人工确认
- before_exit: `True`
- stop_after_outputs: `True`

## Instructions

- 先读取 `references_to_load` 中列出的文档或参考代码。
- 只使用 `inputs` 中已确认或已生成的产物作为前提。
- 按 `outputs_to_produce` 的说明生成目标产物。
- 不要跳过 `human_gate`，需要人工确认时只产出待确认材料。
- 完成产物后，用对应的 `state_event_on_draft` 交给 state updater 写回状态。
- 人工确认通过后，再用 `state_event_on_approved` 写回状态。
- 本单元有强制人工确认门禁：产出目标 artifact 后必须停止。
- 在人工确认通过前，不允许生成下一阶段 artifact。
- 在 execution_todo 人工确认通过前，不允许修改项目代码。
- 如果命中 `rollback_to.when` 中的情况，应停止执行并发起 rollback event。
