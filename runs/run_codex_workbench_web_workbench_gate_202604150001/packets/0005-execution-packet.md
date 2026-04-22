# Execution Packet: playbook.new-project-from-confirmed-requirement

- decision_type: `run_manifest`
- ready: `True`
- current_stage: `confirmed_requirement`
- run_status: `ready_for_next_stage`

## Manifest

- id: `playbook.new-project-from-confirmed-requirement`
- kind: `playbook`
- name: 从已确认需求到项目启动
- purpose: 把已确认需求接入书架后半段，明确后续 spec、复用判断和执行待办的推进顺序。

## References To Load

- `playbooks/new-project-from-idea-zh.md`
- `templates/implementation-plan-template-zh.md`
- `templates/spec-template-zh.md`
- `templates/reuse-decision-template-zh.md`
- `templates/execution-todo-template-zh.md`

## Outputs To Produce

- `implementation_plan` (markdown): 明确本次应按什么顺序进入 skill、spec、复用判断和执行待办。

## Human Gate

- required: `False`
- label: project_start_plan_review_optional
- before_exit: `False`
- stop_after_outputs: `False`

## Instructions

- 先读取 `references_to_load` 中列出的文档或参考代码。
- 只使用 `inputs` 中已确认或已生成的产物作为前提。
- 按 `outputs_to_produce` 的说明生成目标产物。
- 不要跳过 `human_gate`，需要人工确认时只产出待确认材料。
- 完成产物后，用对应的 `state_event_on_draft` 交给 state updater 写回状态。
- 人工确认通过后，再用 `state_event_on_approved` 写回状态。
- 如果命中 `rollback_to.when` 中的情况，应停止执行并发起 rollback event。
