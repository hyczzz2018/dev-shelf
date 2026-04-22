# Execution Packet: template.requirement-confirmation-checklist

- decision_type: `run_manifest`
- ready: `True`
- current_stage: `requirement_confirmation`
- run_status: `ready_for_next_stage`

## Manifest

- id: `template.requirement-confirmation-checklist`
- kind: `template`
- name: 需求确认清单模板
- purpose: 把需求草稿整理成可人工讨论和拍板的确认清单。

## References To Load

- `templates/requirement-confirmation-checklist-zh.md`
- `templates/requirement-vs-spec-vs-todo-zh.md`
- `playbooks/from-idea-to-confirmed-requirement-zh.md`

## Outputs To Produce

- `requirement_confirmation_checklist` (markdown): 列出当前已确认内容、风险、待确认问题和是否可进入书架的结论。

## Human Gate

- required: `True`
- label: requirement_confirmation_review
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
