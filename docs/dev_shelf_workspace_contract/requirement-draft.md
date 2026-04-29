# 需求草稿：dev-shelf workspace contract 最小改造

## 1. 需求名称

dev-shelf workspace contract 最小改造

项目代号：`dev-shelf-workspace-contract`

## 2. 背景

当前 `dev-shelf` 已经有需求确认、run-state、人工门禁、execution packet、events 等流程对象，但还缺一个明确的 workspace contract。

昨天发现的问题是：一次 run 要在哪个目录工作、能读哪些路径、能写哪些路径、什么时候允许创建或修改真实项目，这些关键边界还没有结构化记录。

这会带来两个直接风险：

- 新建项目时，agent 可能不知道应该在哪个 root 下创建项目目录。
- 已有项目改造时，agent 可能在没有明确路径和权限边界的情况下读取或修改真实项目。

这个问题需要尽早补齐，因为后续 Agent Gateway / pi agent 会依赖 `workspace.project_path` 作为 cwd，并需要用 `allowed_write_paths` 做写入约束。

## 3. 目标用户

- `dev-shelf` 维护者。
- 使用 `dev-shelf` 启动新项目或改造已有项目的开发者。
- 按 `dev-shelf` 流程执行任务的 coding agent。
- 后续接入 `dev-shelf` 的 Agent Gateway / pi agent。

非目标用户：

- 不经过 `dev-shelf` 流程的临时脚本使用者。
- 本轮不直接服务普通终端用户或业务用户界面。

## 4. 用户问题

开发者现在能用 `dev-shelf` 启动 run，但 run 没有一个明确的 workspace 事实来源。

当前问题包括：

- `project-intake` 不能表达新项目要在哪个 root 下创建，也不能表达是否允许创建项目目录。
- `project-intake` 不能结构化表达已有项目路径。
- `run-state` 不能记录本次任务绑定的 workspace。
- `allowed_read_paths` 和 `allowed_write_paths` 没有结构化位置。
- workspace 没有人类确认状态，router 无法据此阻止真实项目读写阶段。
- `execution_todo` 未确认前的代码写入门禁还没有和 workspace 写权限形成清晰关系。
- 后续 Agent Gateway / pi agent 没有稳定字段可直接取 cwd 和写权限边界。

不解决会导致流程治理失效：需求、spec、todo 即使有人工门禁，agent 仍可能在 workspace 不明确时进入真实项目读写。

## 5. 目标结果

本需求完成后，`dev-shelf` 的一次 run 应该能明确回答：

- 这是新项目还是已有项目改造。
- 新项目的 `root_path` 是什么。
- 新项目的 `project_path` 是什么。
- 新项目是否允许创建项目目录。
- 已有项目的实际项目路径是什么。
- 本次 run 允许读取哪些路径。
- 本次 run 允许写入哪些路径。
- workspace 是否已经人工确认。
- workspace 未确认时，哪些阶段必须被阻止。
- `execution_todo` 未人工确认前，项目代码写入必须被阻止。
- Agent Gateway / pi agent 可以从哪里读取 cwd 和写权限边界。

## 6. 本期范围

### 6.1 本期要做什么

- 扩展 `project-intake`，让它能表达最小 workspace 信息。
- 扩展 `run-state`，让它能记录最小 workspace 信息和确认状态。
- 支持新项目 workspace：
  - `root_path`
  - `project_path`
  - 是否允许创建项目目录
- 支持已有项目 workspace：
  - existing project path
  - 可作为 `workspace.project_path` 使用的项目路径
- 记录权限边界：
  - `allowed_read_paths`
  - `allowed_write_paths`
- 增加 workspace 未确认门禁：
  - 未确认时，不允许进入会读写真实项目的阶段。
- 明确 execution_todo 写入门禁：
  - 即使 workspace 已确认，`execution_todo` 未人工确认前，也不允许修改项目代码。
- 为 Agent Gateway / pi agent 预留稳定 contract：
  - `workspace.project_path` 可作为 cwd。
  - `allowed_write_paths` 可作为写权限约束输入。
- 保持现有 run-state、event、artifact 流程的兼容性。

### 6.2 本期不做什么

- 不直接实现完整 Agent Gateway。
- 不直接实现 pi agent。
- 不做完整沙箱或操作系统级隔离。
- 不做 UI 工作台上的 workspace 管理页面。
- 不引入数据库持久化。
- 不设计复杂多 workspace / monorepo 子模块策略，除非它是最小 contract 成立的必要条件。
- 不在本轮需求阶段直接修改实现代码。

## 7. 核心流程

### 7.1 新项目流程

1. 开发者提交新项目需求，并提供或确认 `root_path`。
2. `project-intake` 记录目标 `root_path`、`project_path` 和是否允许创建项目目录。
3. `run-state` 保存 workspace，并将 workspace 标记为待确认或已确认。
4. workspace 未确认时，router 不允许进入会创建、读取或写入真实项目目录的阶段。
5. workspace 人工确认后，agent 才能按流程进入后续需要真实项目路径的阶段。
6. 进入 execution 前，仍必须等待 `execution_todo` 人工确认。
7. `execution_todo` 确认后，代码写入仍只能发生在 `allowed_write_paths` 内。

### 7.2 已有项目改造流程

1. 开发者提交已有项目改造需求，并提供 existing project path。
2. `project-intake` 记录已有项目路径、允许读路径和允许写路径。
3. `run-state` 保存 workspace，并将 workspace 标记为待确认或已确认。
4. workspace 未确认时，不能进入会读取真实项目的 `existing_project_analysis`。
5. workspace 确认后，才允许读取 `allowed_read_paths` 内的项目内容并产出现有项目分析。
6. `existing_project_analysis`、`spec`、`reuse_decision`、`execution_todo` 继续按现有人工门禁推进。
7. `execution_todo` 未确认前，即使 workspace 已确认，也不能修改项目代码。
8. `execution_todo` 确认后，写入仍必须受 `allowed_write_paths` 约束。

## 8. 模型参与判断

不要求模型决定权限。

AI 可以辅助建议 workspace 填法，例如根据 `project_context` 提醒用户确认 `project_path` 和 allowed paths。但下面这些必须由程序规则和人工门禁保证：

- workspace 是否存在。
- workspace 是否已确认。
- 当前阶段是否允许读取真实项目。
- 当前阶段是否允许修改项目代码。
- 写入路径是否落在 `allowed_write_paths` 内。
- `execution_todo` 是否已经人工确认。

## 9. 输入与输出

### 9.1 关键输入

- project intake JSON。
- 项目上下文：`new_project` / `existing_project` / `unknown`。
- 新项目 root path。
- 新项目 project path。
- 是否允许创建新项目目录。
- 已有项目路径。
- 允许读取路径列表。
- 允许写入路径列表。
- workspace 人工确认事件。
- execution_todo 人工确认事件。

### 9.2 关键输出

- 带 workspace 表达能力的 `project-intake`。
- 带 workspace 记录能力的 `run-state`。
- 可被 router 使用的 workspace 确认状态。
- 可被 Agent Gateway / pi agent 使用的 `workspace.project_path`。
- 可被权限约束使用的 `allowed_write_paths`。
- workspace 未确认时的阻断结果。
- execution_todo 未确认时的代码写入阻断结果。

## 10. 成功标准

- 新项目 intake 能明确表达 `root_path`、`project_path` 和是否允许创建项目目录。
- 已有项目 intake 能明确表达 existing project path。
- run-state 能持久记录 workspace 信息。
- run-state 能记录 workspace 的确认状态。
- run-state 能记录 `allowed_read_paths` 和 `allowed_write_paths`。
- workspace 未确认时，router 或执行入口不会进入真实项目读写阶段。
- `execution_todo` 未人工确认时，执行入口不会修改项目代码。
- Agent Gateway / pi agent 可以直接读取 `workspace.project_path` 作为 cwd。
- Agent Gateway / pi agent 可以读取 `allowed_write_paths` 作为写权限约束。
- 旧的 intake / run-state 样例和流程尽量保持兼容，必要破坏必须在 spec 中明确。

## 11. 当前约束

- 本任务是对已有项目 `/home/hyc/projects/dev-shelf` 的改造。
- 本轮只产出需求草稿和需求确认清单。
- 需求确认后，必须先进入 `existing_project_analysis`，不能直接写 spec。
- `execution_todo` 未确认前，不允许修改项目代码。
- 当前 dev-shelf 自身还没有 workspace 字段，本轮文档会先把 contract 需求说清楚。

## 12. 待确认项

- workspace 是否作为 run-state 顶层字段，还是挂在现有 project context 下。
- 新项目的 `project_path` 是否必须位于 `root_path` 之下。
- `allow_create_project_dir` 默认为 false 还是必须显式确认。
- 已有项目路径字段是否统一命名为 `project_path`，还是保留 `existing_project_path` 并映射到 `workspace.project_path`。
- `allowed_write_paths` 默认是否允许等于 `project_path`，还是必须在 execution_todo 阶段收窄。
- workspace 确认是新增独立 human gate，还是通过 requirement confirmation 一并确认。
- workspace 未确认时，哪些阶段算“会读写真实项目的阶段”。
- 是否需要把流程文档和 run-state 文件本身的写入，与真实项目代码写入区分开。
- 需要如何处理相对路径、符号链接、路径穿越和不存在路径。

## 13. 进入书架前检查

- 用户是谁：已明确，主要是 dev-shelf 维护者、开发者、coding agent、后续 gateway/agent。
- 用户问题是什么：已明确，缺少结构化 workspace 约束。
- 目标结果是什么：已明确，project-intake 和 run-state 都能表达 workspace，且门禁可执行。
- 本期做什么、不做什么：已明确。
- 是否涉及模型判断：不要求模型决定权限，权限必须由程序规则和人工门禁保证。
- 成功标准是什么：已列出。

当前判断：可以进入需求确认清单阶段，但确认清单通过前不应进入后续 `dev-shelf` 产物。
