# Execution Packet: template.reuse-decision

- decision_type: `run_manifest`
- ready: `True`
- current_stage: `spec_drafting`
- run_status: `ready_for_next_stage`

## Manifest

- id: `template.reuse-decision`
- kind: `template`
- name: 复用判断模板
- purpose: 在进入实现前明确哪些基础设施可以复用、哪些只能参考、哪些必须重写。

## References To Load

- `templates/reuse-decision-template-zh.md`
- `templates/requirement-vs-spec-vs-todo-zh.md`
- `skills/structured-llm-app/SKILL.md`

## Outputs To Produce

- `reuse_decision` (markdown): 明确可直接复用、只能参考和明确不能复用的部分，并给出理由。

## Human Gate

- required: `True`
- label: 复用判断人工确认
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
