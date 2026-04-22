# Execution Packet: stage.implementation_planning

- decision_type: `blocked`
- ready: `False`
- current_stage: `reuse_decision`
- run_status: `in_progress`

## Instructions

- 不要继续推进执行节点。
- 先解决 blocking_items 或补齐缺失状态。
- 问题解决后，生成对应 state event 并重新调用 router。
