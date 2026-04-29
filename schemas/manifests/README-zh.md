# manifests 目录说明

这个目录放 `dev-shelf` 里真实会被调用的 manifest 实例。

约定很简单：

- `schemas/` 根目录放 schema 契约
- `schemas/examples/` 放演示样例
- `schemas/manifests/` 放当前真的在书架里生效的单元定义

当前第一批 manifest 先覆盖最小闭环：

- `template.requirements-drafting.json`
- `template.requirement-confirmation-checklist.json`
- `template.existing-project-analysis.json`
- `playbook.new-project-from-confirmed-requirement.json`
- `template.spec.json`
- `template.reuse-decision.json`
- `template.execution-todo.json`

后续如果某个 `skill`、`playbook` 或 `template` 已经稳定反复使用，就应该补一份对应 manifest。

其中 `template.existing-project-analysis.json` 用于现有项目改造场景。它要求需求确认清单已通过，并在进入 spec 前先产出 `existing_project_analysis`，避免 agent 没读懂旧系统入口、现有行为和兼容性边界就直接设计或改代码。

`template.execution-todo.json` 会同时产出人类评审用的 `execution_todo` Markdown 和机器读取用的 `execution_todo_json` companion。后者 `review_required=false`，不新增人工确认门禁。
