# Run: dev_shelf_runs

## 文件

- run state: `run-state.json`
- requirement draft: `/home/hyc/projects/dev-shelf/docs/dev_shelf_runs/requirement-draft.md`
- first packet: `packets/0001-execution-packet.md`
- events: `events/`
- artifacts: `artifacts/`

## 下一步

读取 `packets/0001-execution-packet.md`，按里面的 references 和 outputs 推进。
产出 artifact 后，生成 state event，再用 runner 或 state updater 写回状态。
