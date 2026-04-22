# Execution Packet: template.execution-todo

- decision_type: `run_manifest`
- ready: `True`
- current_stage: `implementation_planning`
- run_status: `in_progress`

## Manifest

- id: `template.execution-todo`
- kind: `template`
- name: 执行待办模板
- purpose: 把已确认的 spec 拆成可执行任务，明确依赖关系和完成标准。

## References To Load

- `templates/execution-todo-template-zh.md`
- `templates/requirement-vs-spec-vs-todo-zh.md`

## Outputs To Produce

- `execution_todo` (markdown): 按执行顺序列出任务项、依赖关系和完成标准。

## Human Gate

- required: `True`
- label: 执行待办人工确认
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
