# Run: codex-workbench dev-shelf 流程工作台最小改造

## 文件

- run state: `run-state.json`
- project docs: `/home/hyc/projects/dev-shelf/docs/codex_workbench_dev_shelf_workbench_mvp`
- first packet: `packets/0001-execution-packet.md`
- packets: `packets/`，保存每一轮执行包的 `.json` 与 `.md` 配对文件。
- events: `events/`，保存按递增编号落盘的 state event。
- artifacts: `artifacts/`，保存与单次 run 强绑定的运行期文件。

## 约定

- 文档类 artifact 默认保存在 `docs/<project_slug>/`，并在 `run-state.json` 中记录真实路径。
- packet 文件使用 run 内递增编号，例如 `0001-execution-packet.json`。
- event 文件使用 run 内递增编号加语义后缀，例如 `0001-spec-approved.json`。

## 下一步

读取 `packets/0001-execution-packet.md`，按里面的 references 和 outputs 推进。
产出 artifact 后，用 `dev_shelf_state_updater.py --record-event` 归档事件，再写回状态。
需要生成下一轮 packet 时，用 `dev_shelf_runner.py --write-packet-pair` 写入 `packets/`。
