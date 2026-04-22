# Execution Packet: stage.skill_selection

- decision_type: `enter_stage`
- ready: `True`
- current_stage: `confirmed_requirement`
- run_status: `ready_for_next_stage`

## Instructions

- 把 `state_event_to_emit` 交给 state updater，写回新的 current_stage。
- 进入新 stage 后，重新调用 router 判断下一步。
