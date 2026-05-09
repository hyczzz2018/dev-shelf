# 执行待办 JSON Companion 模板

这个模板用于把已确认的 Markdown 执行待办同步成机器可读 JSON。

它是 `execution_todo` 的 companion，不替代人工评审材料，也不新增人工确认门禁。

## 输出位置

建议与 Markdown 待办放在同一任务文档目录：

- Markdown：`docs/<project_slug>/<run_id>/execution-todo.md`
- JSON companion：`docs/<project_slug>/<run_id>/execution-todo.json`

## 输出契约

JSON 必须符合：

- `schemas/execution-todo.schema.json`

最小结构：

```json
{
  "schema_version": "1.0",
  "artifact_id": "execution_todo_json",
  "source_artifact_id": "execution_todo",
  "summary": "本轮实现目标。",
  "items": [
    {
      "id": "backend-api",
      "title": "实现后端接口",
      "group": "后端接口 / 服务层",
      "dependencies": [],
      "completion_criteria": [
        "接口可通过基础请求验证"
      ],
      "status": "pending",
      "evidence": [],
      "changed_files": [],
      "verification": {
        "status": "not_started",
        "commands": [],
        "results": [],
        "notes": []
      },
      "target_paths": [
        "app/api.py"
      ],
      "notes": []
    }
  ],
  "execution_order": [
    "backend-api"
  ],
  "verification": [
    "运行相关单元测试或手工验证主流程"
  ],
  "notes": []
}
```

## 写法约束

- `items[].id` 使用稳定短 id，只用小写字母、数字、点、下划线或连字符。
- `dependencies` 和 `execution_order` 引用 `items[].id`。
- `completion_criteria` 写可验证结果，不写方案讨论。
- `status`、`evidence`、`changed_files`、`verification` 是 execution 阶段可回填字段；生成待办时先给默认空值。
- `target_paths` 只写预计会读写的相对路径；不确定时留空数组。
- 如果 Markdown 待办和 JSON companion 冲突，以已人工确认的 Markdown 为准，并停止说明冲突。
