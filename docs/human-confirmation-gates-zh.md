# 人工确认门禁

`dev-shelf` 的流程产物不是装饰。凡是会影响后续设计、待办或代码修改的产物，都必须经过人工确认后才能继续推进。

核心规则：

- AI 可以生成阶段产物，但不能代替人工确认。
- 任何进入下一阶段的动作，都必须有明确的人类确认信号。
- 代码实现是 `execution_todo` 人工确认后的动作，不是 spec 或 todo 生成后的自动动作。

## 强制门禁

当前强制门禁如下：

| 产物 | 未确认前禁止进入 |
| --- | --- |
| `workspace_approval` | 会读取或写入真实项目的阶段 |
| `existing_project_analysis` | `spec_drafting` |
| `spec` | `reuse_decision` 和后续阶段 |
| `reuse_decision` | `implementation_planning` 和后续阶段 |
| `execution_todo` | `execution`、代码修改和后续阶段 |
| `review_report` | `completed` |

如果产物状态是 `draft` 或 `in_review`，router 必须返回 `wait_for_human`。如果产物状态不是 `approved` 或 `done`，router 不允许进入受保护阶段。

`execution_todo_json` 是 `execution_todo` 的机器可读 companion，不新增人工确认门禁；它必须跟随已确认的 Markdown 待办，不得反过来覆盖人工确认结果。`implementation_result` 和 `quick_deploy_guide` 是 execution 阶段登记结果，不新增人工确认门禁；进入 `completed` 前必须由 review 阶段生成 `review_report`，并经人工确认。

workspace 是独立门禁，不是普通 artifact。它记录在 `run-state.workspace` 中，至少包含 `project_path`、`allowed_read_paths`、`allowed_write_paths` 和 `confirmation_status`。workspace 未确认时不能读取或写入真实项目；workspace 已确认也不代表可以写代码，进入代码实现仍必须等待 `execution_todo` 人工确认。

## 事件约定

AI 产出门禁产物后，只能写入 draft 事件：

```json
{
  "schema_version": "1.0",
  "event_type": "artifact_status_changed",
  "actor": "ai",
  "artifact_id": "spec",
  "artifact_status": "draft"
}
```

人工确认通过后，才能写入 approved 事件：

```json
{
  "schema_version": "1.0",
  "event_type": "artifact_status_changed",
  "actor": "human",
  "artifact_id": "spec",
  "artifact_status": "approved"
}
```

`state_updater` 会在 draft / in_review 状态下自动创建 pending human gate，并把 run 置为 `awaiting_human`。

artifact 人工确认优先使用 `artifact_status_changed`，不要直接手写 `gate_status_changed`：

- 推荐：`artifact_status_changed` + `artifact_status = approved`
- 备用：没有对应 artifact 的独立 gate，才使用 `gate_status_changed`

`state_updater` 会根据 artifact 的 approved / done 状态同步 gate 为 approved。

workspace 确认使用独立事件：

```json
{
  "schema_version": "1.0",
  "event_type": "workspace_status_changed",
  "actor": "human",
  "workspace_status": "confirmed"
}
```

AI actor 不允许确认 workspace。

确认事件写回 `run-state.json` 后，必须重新调用 router。`wait_for_human` 返回中的候选项只能用于调试，不能作为下一步直接执行目标。

如果终端侧需要做到“确认写回后自动继续”，优先使用 `scripts/dev_shelf_resume_run.py --run-id <run_id>`。这个统一入口会解析当前 run 的状态文件并等待确认完成；如果外部链路还没有生成新的 packet，它会补跑一轮最小 router + packet 生成。`scripts/dev_shelf_wait_for_confirmation.py` 继续保留为底层脚本。

## 现有项目改造

现有项目改造必须额外遵守：

```text
需求确认
-> existing_project_analysis
-> 人工确认
-> spec
-> 人工确认
-> reuse_decision
-> 人工确认
-> execution_todo
-> 人工确认
-> 代码实现
```

如果没有这条确认链路，即使代码改造结果能跑，也不能算一次合格的 `dev-shelf` run。
