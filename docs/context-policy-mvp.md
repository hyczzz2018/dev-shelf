# dev-shelf Context Policy MVP

本轮改造目标是让 execution packet 明确说明 agent 每轮该读什么、不该读什么，先不做 token 预算、摘要压缩或 Gateway 改造。

## Packet 字段

`context_policy` 是全局加载策略：

```json
{
  "default_load_mode": "required_only",
  "allow_optional_on_demand": true,
  "events_default": "audit_only",
  "old_packets_default": "forbidden_by_default",
  "forbid_full_history_load": true
}
```

`context_inputs` 把上下文分成四类：

- `required`：默认必须读取的输入产物和本轮 references。
- `optional`：只能在说明原因后按需读取的补充材料。
- `audit_only`：只用于 audit/debug/rollback/复盘，例如 `runs/<run_id>/events/`。
- `forbidden_by_default`：默认禁止读取，例如旧 packets、未列入本轮上下文的 docs/runs 文件。

当前约定：

- packet `.json` 保留完整 contract，供审计、调试和工具消费。
- packet `.md` 输出紧凑执行视图，只保留 agent 本轮执行必须知道的内容。
- compact packet markdown 的 `Output Contract` 只展示本轮未完成输出。
- compact packet markdown 的 `Hard Instructions` 按 packet 语义去重，不重复展开原始 instruction 列表。
- 人类主要阅读的仍是需求确认、现有项目分析、spec、复用判断、执行待办等 artifact markdown。

## 派生规则

- manifest `inputs.required = true` 进入 `context_inputs.required`。
- manifest `inputs.required = false` 进入 `context_inputs.optional`。
- `references_to_load` 为兼容旧字段，进入 `context_inputs.required`。
- `events/` 默认进入 `context_inputs.audit_only`。
- 旧 packets 和未列入本轮上下文的历史材料进入 `context_inputs.forbidden_by_default`。

## Execution 阶段

进入或处于 `execution` 阶段时：

- `execution_todo` 是执行主合同。
- 如果 `execution_todo_json` 可用，优先进入 `context_inputs.required`，作为机器可读执行合同。
- 如果 `execution_todo_json` 缺失或不可用，回退把已人工确认的 `execution_todo` Markdown 放入 `context_inputs.required`。
- `execution_todo` Markdown、`requirement_confirmation_checklist`、`existing_project_analysis`、`spec`、`reuse_decision` 默认不全文读取，只作为 optional/on-demand 补充材料。
- 如果需要读取 optional，必须先说明原因，例如核对边界、排查冲突、rollback 或复盘。

## 当前不做

- 不做 token 或字符预算。
- 不生成 summary。
- 不做 section 级引用。
- 不自动压缩历史文档。
- 不改 Gateway 或 Web UI。
- 不重构 run-state；manifest schema 只补 companion 所需的最小字段。
