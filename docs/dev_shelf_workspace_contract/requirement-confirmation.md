# 需求确认清单：dev-shelf workspace contract 最小改造

- 任务类型：`feature`
- 项目上下文：`existing_project`
- 改造对象：`/home/hyc/projects/dev-shelf`
- 当前阶段：需求确认，等待人工确认
- 当前限制：确认前不进入 `existing_project_analysis`、spec、execution_todo 或实现

## 1. 需求名称

dev-shelf workspace contract 最小改造

项目代号：`dev-shelf-workspace-contract`

## 2. 这版需求要解决什么问题

`dev-shelf` 当前缺少结构化 workspace contract。新建项目时，run 不能明确记录项目应该创建在哪个 root 下；已有项目改造时，run 不能结构化记录真实项目路径、允许读写范围和代码写入门禁。

这版需求要把 workspace 作为 `project-intake` 和 `run-state` 的一等对象补起来，让流程系统能在 workspace 未确认时阻止真实项目读写，并让后续 Agent Gateway / pi agent 能直接使用 `workspace.project_path` 和 `allowed_write_paths`。

## 3. 目标结果是否清楚

- 用户最终会得到一个最小 workspace contract。
- `project-intake` 能表达新项目和已有项目的 workspace。
- `run-state` 能记录 workspace、允许读写路径和确认状态。
- workspace 未确认时，系统不会进入会读写真实项目的阶段。
- `execution_todo` 未人工确认前，即使 workspace 已确认，也不能修改项目代码。
- Agent Gateway / pi agent 可以使用 `workspace.project_path` 作为 cwd。
- Agent Gateway / pi agent 可以使用 `allowed_write_paths` 做写入权限约束。

当前判断：目标结果清楚，可演示、可验证，不只是技术重构。

## 4. 范围是否清楚

### 4.1 本期要做什么

- 在 `project-intake` 中表达 workspace。
- 在 `run-state` 中记录 workspace。
- 新项目 workspace 至少表达：
  - `root_path`
  - `project_path`
  - 是否允许创建项目目录
- 已有项目 workspace 至少表达：
  - existing project path
  - 可被后续 agent 作为 cwd 使用的 `workspace.project_path`
- 记录：
  - `allowed_read_paths`
  - `allowed_write_paths`
- 建立 workspace 确认门禁。
- workspace 未确认时，阻止进入会读写真实项目的阶段。
- 保留 execution_todo 人工确认作为项目代码写入门禁。
- 为 Agent Gateway / pi agent 提供稳定字段。
- 保持现有 dev-shelf 流程和旧数据尽量兼容。

### 4.2 本期不做什么

- 不实现完整 Agent Gateway。
- 不实现 pi agent。
- 不做完整沙箱。
- 不做 UI 管理页面。
- 不引入数据库。
- 不处理复杂多 workspace / monorepo 策略。
- 不绕过现有人工门禁直接写代码。

## 5. 业务流程是否清楚

### 5.1 新项目主流程

1. 开发者提交新项目需求。
2. intake 记录 `root_path`、`project_path` 和是否允许创建项目目录。
3. run-state 保存 workspace，并记录确认状态。
4. workspace 未确认时，不能创建、读取或写入真实项目目录。
5. workspace 确认后，可以进入需要项目路径的后续阶段。
6. `execution_todo` 未确认前，仍不能修改项目代码。
7. `execution_todo` 确认后，写入只能发生在 `allowed_write_paths` 内。

### 5.2 已有项目改造主流程

1. 开发者提交已有项目改造需求。
2. intake 记录 existing project path、允许读路径和允许写路径。
3. run-state 保存 workspace，并记录确认状态。
4. workspace 未确认时，不能进入会读取真实项目的 `existing_project_analysis`。
5. workspace 确认后，允许读取 `allowed_read_paths` 内内容并产出现有项目分析。
6. `existing_project_analysis`、spec、reuse_decision、execution_todo 继续走人工确认门禁。
7. `execution_todo` 未确认前，不允许修改项目代码。
8. `execution_todo` 确认后，写入仍受 `allowed_write_paths` 约束。

当前判断：主流程清楚。

## 6. 关键对象是否清楚

- `workspace`
- `workspace.project_path`
- `workspace.root_path`
- `workspace.allow_create_project_dir`
- `workspace.existing_project_path`
- `allowed_read_paths`
- `allowed_write_paths`
- workspace 确认状态
- workspace human gate
- `project-intake`
- `run-state`
- router / execution gate
- Agent Gateway / pi agent cwd 和写权限输入

当前判断：核心对象已经清楚，但字段命名和放置位置需要在 spec 阶段定稿。

## 7. 模型参与边界是否清楚

不要求模型决定权限。

AI 可以做：

- 根据用户输入整理 workspace 草案。
- 提醒哪些路径还需要确认。
- 在确认清单里列出风险和待确认项。

AI 不应该做：

- 自行确认 workspace。
- 自行扩大 `allowed_write_paths`。
- 在 `execution_todo` 未确认前修改项目代码。
- 绕过程序规则判断路径是否可写。

必须由程序规则保证：

- workspace 是否存在。
- workspace 是否已确认。
- 当前阶段是否允许真实项目读写。
- 写入路径是否落在 `allowed_write_paths` 内。
- `execution_todo` 是否已经人工确认。

## 8. 风险和待确认项是否列出

- workspace 是否作为 `run-state` 顶层字段。
- 新项目的 `project_path` 是否必须位于 `root_path` 之下。
- 是否要求 `allow_create_project_dir` 必须显式为 true 后才能创建目录。
- 已有项目是否同时记录 `existing_project_path` 和 `project_path`，还是只保留一个统一字段。
- `allowed_read_paths` 是否默认包含 `project_path`。
- `allowed_write_paths` 是否默认等于 `project_path`，还是必须在 execution_todo 阶段收窄。
- workspace 确认门禁是否独立于需求确认门禁。
- workspace 未确认时，`existing_project_analysis` 是否必须被阻止。
- 如何区分流程产物写入和真实项目代码写入。
- 如何处理相对路径、符号链接、路径穿越、不存在路径和跨平台路径。
- 旧版 intake / run-state 是否允许缺省 workspace，并通过兼容逻辑补齐为 `unknown` 或 `unconfirmed`。

## 9. 是否需要先组内讨论

建议先做一次人工确认。

重点确认：

- workspace 最小字段集合是否够用。
- workspace 确认门禁是否独立存在。
- `allowed_write_paths` 的默认策略。
- 新项目创建目录是否必须显式授权。
- 真实项目代码写入和流程产物写入是否需要分层定义。

如果开发者确认以上方向，可以进入 dev-shelf 后续流程；因为这是已有项目改造，下一步应先产出 `existing_project_analysis`，不能直接进入 spec 或实现。

## 10. 当前结论

这版需求已经足够清楚，可以提交人工确认。

人工确认通过后：

- 允许进入 `existing_project_analysis`。
- 不允许直接进入 spec。
- 不允许直接生成 execution_todo。
- 不允许修改 dev-shelf 项目代码。

人工确认未通过前：

- 当前 run 停在需求确认阶段。
- 只允许继续修改需求草稿或需求确认清单。
