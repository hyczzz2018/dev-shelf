# Execution Packet: ['requirement_confirmation_review_1']

- decision_type: `wait_for_human`
- ready: `False`
- current_stage: `requirement_confirmation`
- run_status: `awaiting_human`

## Instructions

- 不要继续推进执行节点。
- 把 pending human gate 展示给人工确认。
- 如果确认对象是 artifact，人工确认通过后生成 artifact_status_changed event，artifact_status 设为 approved，并交给 state updater。
- 只有没有对应 artifact 的 gate，才生成 gate_status_changed event。
- 确认事件写回 run-state 后，必须重新调用 router；不要直接执行 router_result 中的调试候选项。
