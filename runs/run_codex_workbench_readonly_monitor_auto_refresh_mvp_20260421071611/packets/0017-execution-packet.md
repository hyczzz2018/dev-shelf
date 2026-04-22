# Execution Packet: None

- decision_type: `no_route`
- ready: `False`
- current_stage: `completed`
- run_status: `completed`

## Instructions

- 不要继续推进执行节点。
- 先解决 blocking_items 或补齐缺失状态。
- 问题解决后，生成对应 state event 并重新调用 router。
