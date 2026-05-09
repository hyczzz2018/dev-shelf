# AI Coding 工作台开发计划 v4：单人协作工作台

更新时间：2026-04-29

说明：文件名暂时保留 `v0.1`，避免破坏已有引用；本文档内容版本已经升级为 v4。

## 0. v4 方向校准：先做单人协作工作台

2026-04-26 重新校准后的结论：

```text
下一版不要继续把 Workbench 做成“实时事件展示大屏”。
下一版要先做成一个单人协作工作台：
用户输入需求，开启 run，pi-agent 生成中间产物，用户查看后确认或提出修改意见；
如果 pi-agent 正在跑，用户可以像在 Codex CLI 中一样打断、补充需求、重新生成。
```

这次校准来自真实使用反馈。以下问题在 2026-04-29 前已经完成第一版修正，后续不要再按“待办”理解：

- 中间产物已经支持确认和提交修改意见后重新生成。
- pi-agent 运行中已经支持中止。
- 主对话已经改为筛选后的协作流，不再直接展示 packet prompt、模板全文、required context 和工具 read 的大段内容。
- 主区域已经形成“左侧产物列表 + 右侧协作聊天”的雏形。
- 产物全文已经从右侧固定预览改为点击左侧产物后预览。
- 重复的“下一步处理”已不再作为下一版计划重点。

### 0.1 当前已完成基线

截至 2026-04-29，已完成的基线能力：

Workbench 前端：

- 可以从网页创建 run。
- 左侧展示流程产物，右侧保留协作聊天框和输入框。
- 产物可以点击预览，待确认产物可以确认或提交修改意见。
- pi-agent Gateway 可以启动和中止。
- Gateway runtime event 通过 SSE 增量进入页面。
- 主聊天支持逐字显示、Markdown 渲染和工具结果摘要过滤。
- 工具 read 的源码/模板原文不再进入主聊天，只保留在执行详情。
- 页面底部保留 `pi-agent 执行详情`，用于模型配置、事件、摘要和调试。
- 模型配置面板已经支持 provider/account/model 下拉选择，DeepSeek 使用 pi 的 `auth.json`。

dev-shelf 本体：

- 已有 workspace contract，能限制真实项目读写边界。
- 已有 pi-agent Gateway、packet materializer、runtime event sink、stream normalizer。
- 已有 Gateway candidate 生成和 apply workflow action。
- 已有 `feedback_path` 链路：Workbench 提交修改意见后，下一轮 packet 能带上对应反馈。
- 已有 `execution_todo` Markdown 和 JSON companion。
- 已有基础测试覆盖：context policy、Gateway、workspace contract、runner auto stage。

当前不要再执行的旧计划：

- 不要再回滚顶部 `实时同步中` / `pi-agent 最近输出`，这类 UX 已经完成清理。
- 不要再把“移除黄色下一步处理框”作为 P0，它已经不是当前阻塞项。
- 不要把“建立右侧聊天框”作为下一步，它已经是基线；下一步是在保留聊天框的前提下增强产物审阅。

### 0.2 当前产品目标

目标：

```text
把 Workbench 做成类似 Codex CLI 协作体验的单人网页工作台：
左侧看流程产物，右侧进行对话和输入；
中间产物可以确认，也可以提出修改意见后重新生成；
pi-agent 运行中可以中止并补充需求。
```

主工作流：

1. 用户输入需求并创建 run。
2. Workbench 生成当前阶段的中间产物。
3. 用户点击左侧产物，进入产物审阅现场：边读原文，边确认或填写修改意见。
4. 如果满意，用户在审阅面板内确认产物，流程进入下一步。
5. 如果不满意，用户在审阅面板内提交修改意见，重新生成当前产物；右侧聊天框只作为辅助入口。
6. 如果 pi-agent 正在执行，用户可以中止执行并补充需求。
7. 高级事件、工具调用、raw event、模型配置仍保留在页面下方的 pi-agent 执行详情中。

### 0.3 CLI 式流式输出的产品要求

最新补充需求：

```text
Workbench 仍然需要类似 Codex CLI / Claude Code 的流式输出体验，
但不能把 pi-agent 的所有原始输出和上下文材料直接塞进主对话。
```

技术判断：

- 实现 CLI 式流式输出本身不难。
- 当前底座已经接近可用：
  - pi-agent runtime events 已落盘到 `runtime-events.jsonl`。
  - Workbench 后端已有 SSE stream endpoint。
  - 前端已有 `EventSource` 接入基础。
  - `dev_shelf_gateway` 已有 stream event normalizer。
- 真正的难点不是 streaming，而是“哪些事件进入主对话，哪些事件进入调试详情”。

主对话区应该展示筛选后的实时协作流，例如：

```text
用户：补充一个按钮展示 dev-shelf 每一步状态。
pi-agent：正在读取需求草稿。
pi-agent：已参考需求确认模板。
pi-agent：正在生成需求确认清单。
pi-agent：已写入 requirement-confirmation.md。
pi-agent：等待你确认：需求确认清单。
```

主对话区不要展示：

- packet prompt 全文。
- 模板全文。
- required context 全文。
- 工具 read 的大段内容。
- raw runtime event。
- JSONL 原始事件。
- 长工具结果。

底部 `pi-agent 执行详情` 继续保留完整信息：

- raw event。
- 工具调用参数。
- 工具结果全文。
- 模板原文。
- packet prompt。
- runtime event cursor。
- summary / debug 信息。

当前状态：

1. 右侧主对话区已经建立。
2. SSE normalized events 已接入。
3. `assistant_delta` 已能进入协作聊天，并有逐字显示效果。
4. `tool_call`、`tool_result`、`file_write` 已做短句摘要。
5. packet / template / required context / 工具 read 原文已经从主聊天过滤。
6. 中止和重新生成动作已有基础能力。

下一步保留要求：

1. 继续避免把 runtime event 当作主界面叙事。
2. 继续把完整调试信息放在底部 `pi-agent 执行详情`。
3. 继续改进“像 CLI 一样持续协作”的表达，但不要牺牲可读性。
4. 和 Artifact Review 审阅面板并存：聊天框负责持续协作，审阅面板负责产物现场确认/反馈。

完成标准：

- pi-agent 正在运行时，右侧对话区能像 CLI 一样持续出现短句进展。
- 主对话不出现模板全文和 packet prompt。
- 用户能通过底部执行详情查看完整调试材料。
- 流式输出服务于协作，不成为新的日志大屏。

### 0.3.1 最新 UX 升级：产物预览即审阅现场

2026-04-29 真实使用反馈：

```text
每次需要人工确认的时候，开发者点击左侧产物表预览，天然就会想在阅读产物的现场做确认或提出修改意见。
如果必须先关闭弹窗，再回到右侧聊天框里编辑反馈，这会打断理解上下文，也容易让反馈变得不精确。
```

新的产品判断：

- 人工确认不是单独的聊天行为，而是发生在“阅读产物”的现场。
- 产物弹窗不应只是只读预览，而应升级为 `Artifact Review` 审阅面板。
- 原来的聊天框必须保留，它仍是持续协作、补充需求、中止后说明新想法的主入口。
- 产物审阅面板是新增的“阅读现场反馈入口”，不是用来替代聊天框。
- 聊天框适合持续协作和补充讨论，但不能成为产物反馈的唯一入口。
- 产物反馈必须绑定当前 `run_id`、`artifact_id`、产物路径/版本和 feedback 文件，而不是只作为普通聊天文本。

目标交互：

1. 点击左侧产物卡，打开“产物审阅面板”。
2. 面板主区域展示 Markdown 原文，支持滚动阅读。
3. 面板操作区直接提供：
   - `确认产物`
   - `提出修改意见`
   - 修改意见输入框
   - `提交修改意见并重新生成`
4. 用户不需要关闭弹窗就能完成确认或反馈。
5. 后续增强：支持选中文本后“一键引用到修改意见”，让反馈能指向具体段落。
6. 原右侧协作聊天框保持存在，仍可输入普通补充说明、打断意见和非产物绑定的协作消息。

事件与状态要求：

- `确认产物` 仍写标准 state event / workflow action，不直接手改 run-state。
- `提交修改意见` 必须落盘为 feedback artifact，并在下一轮 packet 的 required context 中出现。
- artifact state 应能记录 revision feedback path，后续要升级为明确的 revision history。
- 同一个产物被驳回后，当前状态应清楚显示为 `需修改` / `等待重新生成` / `重新生成中` / `待确认`。

完成标准：

- 开发者阅读待确认产物时，不离开审阅面板即可确认或反馈。
- 提交反馈后，下一轮 pi-agent 能读到这条反馈，而不是只读原始需求草稿。
- 右侧协作聊天保留，并继续承担持续协作入口；它不再是产物审阅的唯一入口。

### 0.4 当前下一步开发计划

下一步不再把重点放在“前端能不能跑起来”。单人工作台雏形已经可用，下一阶段要同时补两类能力：

1. dev-shelf 本体：让流程内核更可靠，避免同名 run、产物复用、状态越界、实现结果不可验证。
2. Workbench 前端：在保留右侧聊天框的前提下，把产物弹窗升级为可直接确认/反馈的审阅现场。

#### 本体 P0：run / docs 隔离与同名保护

问题：

- 真实测试中出现过同名 run 读取上一轮 docs 同名产物的问题。
- 只按 `docs/<project_slug>/...` 存产物，会让不同 run 之间产生隐式复用。

任务：

1. `dev_shelf_start_project.py` 在创建 run 时检查项目 slug / docs 目录冲突。
2. 明确策略二选一：
   - 默认禁止重复 project slug，提示用户换名。
   - 或把 docs 路径绑定到 `run_id`，例如 `docs/<project_slug>/<run_id>/...`。
3. runner / manifest executor / Workbench API 全部使用 state 中记录的 artifact path，不再猜测同名 docs 路径。
4. 对历史 run 做兼容：已有路径可以继续读，但新 run 必须遵守隔离规则。
5. 增加回归测试：同名项目第二次创建不能读到第一次产物。

完成标准：

- 新建同名项目时不会误读旧需求确认清单。
- 任意 artifact path 都能追溯到当前 run。
- Workbench 左侧产物列表不会显示上一轮 run 的产物。

#### 本体 P1：artifact revision / feedback 一等化

问题：

- 当前已有 `feedback_path` 链路，但还只是最小可用。
- artifact 的多版本、驳回原因、重新生成关系还没有成为清晰的数据模型。

任务：

1. 在 run-state schema 中为 artifact 增加 revision history 结构。
2. 每次产物生成、确认、驳回、重新生成都记录 revision id。
3. feedback 文件必须绑定：
   - `run_id`
   - `artifact_id`
   - `artifact_path`
   - `artifact_revision_id`
   - `created_at`
4. manifest executor 生成下一轮 packet 时，把当前 artifact 的相关 feedback 作为 required context。
5. Workbench 和 CLI 都通过同一套事件写入 feedback，不走临时字段。

完成标准：

- 用户驳回过几次、每次说了什么、哪一版产物对应哪条反馈，都能在 run-state 或 events 中追溯。
- pi-agent 重新生成时稳定读取最近反馈，不会退回只看原始需求草稿。

#### 本体 P2：状态机和动作权限收紧

问题：

- 当前 Workbench 和本体都在判断“什么时候能启动 Gateway / 确认产物 / 登记结果”。
- 长期必须让 dev-shelf 本体成为唯一流程规则来源。

任务：

1. 定义统一 action policy：
   - `can_start_gateway`
   - `can_abort_gateway`
   - `can_confirm_artifact`
   - `can_revise_artifact`
   - `can_continue_workflow`
   - `can_register_implementation_result`
2. 把判断逻辑收敛到 dev-shelf 本体模块，Workbench 只读取结果并渲染按钮。
3. 对非法动作返回稳定错误码和中文说明。
4. 增加状态机 invariant 测试：
   - 未确认 workspace 不能进入真实读写。
   - 已完成 packet 不能重复启动 Gateway。
   - 非待确认产物不能提交 revision。
   - execution result 只能在 execution Gateway 完成后登记。

完成标准：

- 前端按钮是否可点由本体 action policy 决定。
- 直接调用 API 或 CLI 也不能越过人工门禁。

#### 本体 P3：execution 结果证据化

问题：

- 实现结果不能只信 pi-agent 最后一段自然语言总结。
- 需要能回答“到底改了什么、测了什么、还有什么风险”。

任务：

1. execution 阶段登记实现结果时，尽量收集：
   - changed files
   - git diff 摘要
   - 测试命令
   - 测试结果
   - 未完成事项
2. `execution_todo_json` 中每条 todo 增加可回填字段：
   - status
   - evidence
   - changed_files
   - verification
3. `implementation_result.md` 主要来自可验证证据，不只复制 agent 总结。
4. 如果没有 git 仓库或无法读取 diff，要明确记录“证据缺失”，不要假装验证通过。

完成标准：

- 用户打开实现结果时，能看到文件级改动和验证情况。
- 复查阶段能基于证据继续，而不是重新阅读完整聊天记录。

#### 本体 P4：复查阶段落地

问题：

- 当前流程里有 review / 复查概念，但还没有足够硬的阶段产物和门禁。

任务：

1. 增加 review packet / review manifest。
2. review 必须读取：
   - implementation_result
   - execution_todo_json
   - changed files / diff 摘要
   - 测试结果
3. 产出 `review_report.md`，列出通过项、风险项、需返工项。
4. completed 前必须经过 review human gate。

完成标准：

- execution 完成不等于任务完成。
- 用户必须能看到复查报告并确认后，run 才进入 completed。

#### 本体 P5：CLI 整理与并发锁

任务：

1. 收敛脚本入口，设计统一命令形态：
   - `dev-shelf start`
   - `dev-shelf next`
   - `dev-shelf gateway run`
   - `dev-shelf confirm`
   - `dev-shelf revise`
   - `dev-shelf status`
   - `dev-shelf doctor`
2. 对 run-state 写入加锁，避免两个 Gateway / updater 同时写同一个 run。
3. 所有写入使用原子写，坏状态能恢复。

完成标准：

- 常用操作不需要记一堆脚本名。
- 同一个 run 不会被并发写坏。

#### 前端 P0：Artifact Review 审阅面板

目标：

在保留右侧聊天框的前提下，把左侧产物预览升级为产物审阅现场。

任务：

1. 点击左侧产物打开审阅面板。
2. 面板展示 Markdown 原文，铺满可读区域。
3. 面板内固定展示操作区：
   - `确认产物`
   - `提出修改意见`
   - 修改意见输入框
   - `提交修改意见并重新生成`
4. 操作区不挤占正文阅读，正文滚动不影响按钮可见性。
5. 提交反馈后关闭或保持面板，需要有明确状态提示。
6. 右侧原聊天框保留，继续用于普通协作、补充需求、中止后说明新想法。

完成标准：

- 用户读产物时不需要关弹窗，就能确认或反馈。
- 反馈明确绑定当前 artifact，而不是泛泛聊天。
- 聊天框没有被取消。

#### 前端 P1：审阅反馈和聊天反馈的分工

任务：

1. 审阅面板反馈：绑定 artifact，走 artifact revision / feedback 事件。
2. 右侧聊天反馈：作为普通协作消息，可以用于补充需求、打断、解释背景。
3. 当用户在聊天框输入但当前有待确认产物时，页面可以提示：
   - “如果这是针对某份产物的修改意见，建议从产物审阅面板提交。”
4. 后续增强：从产物正文选中文本后，一键引用到修改意见。

完成标准：

- 用户知道什么时候用审阅面板，什么时候用聊天框。
- 产物修改意见不会丢失绑定关系。

#### 前端 P2：当前可执行动作统一来自本体

任务：

1. Workbench 读取 dev-shelf action policy。
2. 前端按钮只负责展示和触发，不自行复制复杂状态判断。
3. 不可执行按钮给出来自本体的原因。

完成标准：

- 前端与 CLI 对“当前能做什么”的判断一致。

#### 前端 P3：阅读位置和刷新体验继续打磨

任务：

1. 审阅面板打开时，自动刷新不能把正文滚到顶部或底部。
2. 聊天框自动刷新继续尊重用户滚动意图。
3. 新消息出现时，如果用户不在底部，显示“有新消息”提示，而不是强制滚动。
4. 弹窗 / 审阅面板关闭后，回到原页面滚动位置。

完成标准：

- 用户阅读长产物时不会被刷新打断。
- 用户可以一边读产物，一边保留右侧聊天上下文。

### 0.5 下一版不做的事

- 不做团队协作、多用户、权限、SSO。
- 不做复杂多 agent 调度。
- 不做自动 PR 合并。
- 不把 runtime event 作为主页面叙事。
- 不把产物预览继续固定占满右侧。
- 不取消原来的右侧聊天框。
- 不用 Artifact Review 审阅面板替代持续协作聊天。
- 不跳过“确认后才进入下一步”的核心流程。

## 附录 A：v3 当前状况确认

截至 2026-04-25，`dev-shelf` 和 Web Workbench 已经完成从“能启动 pi-agent”到“能跑通一个真实 hello-world 闭环”的第一轮验证。

本轮真实 run：

- run id：`run_hello-world_20260424132510`
- 当前阶段：`completed`
- 当前状态：`completed`
- workspace：已确认，真实项目目录是 `/home/hyc/projects/hello-world`
- hello-world 预览地址：`http://127.0.0.1:4173/`
- Web Workbench 地址：`http://127.0.0.1:8000/`

已确认的关键产物：

- `requirement_draft`
- `requirement_confirmation_checklist`
- `implementation_plan`
- `spec`
- `reuse_decision`
- `execution_todo`
- `execution_todo_json`
- `implementation_result`

本轮已经解决的关键问题：

- `enter_stage` 不再启动 pi-agent，而是走 workflow continue。
- `run_manifest` 只有存在待产出物时才允许启动 pi-agent。
- execution 阶段能基于 `execution_todo_json` 修改真实项目。
- pi-agent 完成真实项目修改后，Workbench 能登记 `implementation_result`。
- 页面能从 execution 继续进入 review，再进入 completed。
- Web Workbench 已补齐只读对话、runtime event 摘要、结果登记、产物优先展示、折叠式 pi-agent 执行详情。
- 当前 Workbench 静态前端测试通过：`37 passed`。
- 当前 dev-shelf 单元测试通过：`58 passed`。

当前主要体验缺口：

```text
pi-agent 运行过程仍像“执行完再汇报”，不像常见网页大模型应用那样实时出现文字和工具状态。
```

这不是模型能力问题，而是当前接法问题：

```text
普通网页大模型应用：
浏览器 -> 后端 -> 模型 streaming API -> 浏览器实时 token

当前 Workbench：
浏览器 -> Workbench 后端 -> 启动 pi-agent 子进程
pi-agent -> runtime-events.jsonl
Workbench 前端 -> 定时轮询 -> 读取 transcript / summary
```

因此 v3 的重点不是继续堆页面细节，而是把 pi-agent 的 runtime events 接成浏览器可消费的实时执行流。

### A.1 v3 产品判断

v3 的产品目标是：

```text
让用户从网页发起一个 dev-shelf 任务后，
能清楚看到当前阶段、关键产物、唯一下一步动作，
并且能像使用大模型应用一样实时看到 pi-agent 的文字输出、工具调用和文件写入。
```

v3 不再把“能跑通 hello-world”作为目标。这个目标已经完成。

v3 要解决的是可用性和可感知性：

- 用户不用理解 `run-state`、`packet`、`router_result`，也能知道下一步。
- 用户不用等执行完成，能实时看到 pi-agent 正在做什么。
- pi-agent 的文本、工具、文件写入、错误、中止、完成都应被归一化展示。
- 产物和流程仍是主叙事，runtime events 是执行详情。
- 轮询保留为兜底，实时流成为主体验。

### A.2 v3 开发计划（历史主线，底层能力仍保留）

### P0：稳定端到端 happy path

目标：确保一个新 run 可以从网页走完整流程，不需要回到终端补状态。

任务：

1. 固化唯一主动作
   - 页面任意时刻只突出一个主按钮。
   - 主按钮只可能是：`继续流程`、`启动生成`、`开始代码实现`、`登记实现结果`、`完成任务`。
   - 当前状态不可执行时，主按钮隐藏，状态卡说明原因。

2. 完成态产品化
   - completed 页面首屏明确展示“任务已完成”。
   - 置顶展示 `implementation_result`、`review_report`、`final_summary` 等关键产物。
   - 对网页项目给出“打开预览”入口。
   - 对代码实现类任务展示“文件改动 / 验证方式 / 遗留问题”。

3. 端到端回归
   - 用 mock gateway 跑一条完整流程。
   - 用 hello-world 真实项目跑一条完整流程。
   - 验证 `enter_stage -> run_manifest -> wait_for_human -> completed` 不会混淆按钮语义。

完成标准：

- 新 run 不需要人工改 run-state，也能从网页走到 completed。
- 用户刷新页面后仍能看懂任务状态和关键产物。
- hello-world 作为固定演示样例稳定可复现。

### P1：pi-agent 实时执行流

目标：让 pi-agent 像网页大模型应用一样实时显示文字，同时保留 coding agent 特有的工具和文件事件。

任务：

1. 新增后端流式接口
   - 建议优先使用 SSE，而不是 WebSocket。
   - 新增接口：`GET /api/dev-shelf/runs/{run_id}/gateway/stream`
   - 支持 `session_id`、`cursor`、`Last-Event-ID`。
   - 后端 tail 当前 session 的 `runtime-events.jsonl`。
   - 断线后可从 cursor 续接。

2. 定义浏览器事件模型
   - `assistant_delta`：模型文本增量。
   - `assistant_message`：模型完整消息快照。
   - `tool_call`：工具调用开始。
   - `tool_result`：工具调用结果。
   - `file_write`：文件写入摘要。
   - `status`：启动、完成、失败、中止。
   - `artifact_candidate`：产物候选。
   - `error`：stderr 或 Gateway 错误。

3. 前端实时展示
   - 使用 `EventSource` 订阅 stream。
   - 对话区实时追加 assistant 文本。
   - 工具调用用紧凑状态行展示。
   - 文件写入显示为“已写入 path”。
   - 流中断时自动降级到当前 5 秒轮询。

4. 保留调试详情
   - 页面主视图不展示 `message_update` 等原始字段。
   - 原始 runtime event 仍在“事件”tab 中可展开。

完成标准：

- pi-agent 开始输出后，页面能在 1 秒内出现文字或工具状态。
- 长回复不需要等执行完成才显示。
- 文件写入能实时显示。
- 刷新页面或断线重连后不会丢事件。

### P2：Gateway runtime event normalizer

目标：把 pi-agent 的底层事件整理成稳定的 Workbench 事件，而不是让前端理解所有 raw event。

任务：

1. 在 `dev_shelf_gateway` 中增加 normalizer
   - 输入：runtime event envelope。
   - 输出：Workbench stream event。
   - 保留原始 event 引用和 sequence。

2. 统一 transcript 生成
   - 同一套 normalizer 同时服务：
     - SSE 实时输出
     - transcript API
     - runtime event 摘要
     - 实现结果登记摘要

3. 文件写入识别
   - 从 tool result / assistant 文本中识别写入路径。
   - 归一化为 `file_write`。
   - 和 `allowed_write_paths` 检查结果关联。

完成标准：

- 前端不再直接解析 pi raw message。
- transcript、SSE、summary 三处显示逻辑一致。
- 新增一种 pi raw event 时，不需要大改前端。

### P3：预览与产物体验

目标：让用户更快看到“做出了什么”，而不是先看执行日志。

任务：

1. 项目预览入口
   - 对静态网页项目显示“打开预览”。
   - 记录预览命令和端口。
   - 明确禁止把 `0.0.0.0` 当浏览器访问地址，页面应提示使用 `127.0.0.1` 或 `localhost`。

2. 产物优先级
   - completed 状态优先展示最终产物。
   - execution 状态优先展示 `implementation_result`。
   - 确认阶段优先展示待确认产物。

3. 产物卡摘要
   - 每个关键产物显示：状态、路径、更新时间、是否可预览。
   - 大文档默认预览摘要，支持展开全文。

完成标准：

- 用户完成任务后第一眼能看到产物，而不是日志。
- 网页项目能从 Workbench 直接打开预览。
- 产物区始终比 pi-agent 执行详情更重要。

### P4：服务运行与恢复

目标：本地服务状态可见、可恢复，减少“网页像坏了”的错觉。

任务：

1. 固化 Workbench 启动脚本
   - 文档化 `uvicorn` 启动命令。
   - 固定日志路径 `/tmp/codex-workbench.log`。
   - 可重复启动，能处理旧进程。

2. 健康检查
   - 页面显示后端连接状态。
   - Gateway 启动失败时展示 launch log。
   - 静态预览服务不可用时展示具体端口和启动建议。

3. 中止和恢复
   - 中止 pi-agent 后页面能看到最终状态。
   - Workbench 重启后能恢复最新 Gateway session。

完成标准：

- 服务停止、端口错误、Gateway 失败时，页面给出明确原因。
- 不需要用户从终端猜测哪个进程还活着。

### P5：团队级工作台能力

P0-P4 稳定后，再继续推进团队级能力。

范围：

- 项目和任务列表。
- 多 run 归档。
- 用户和确认人。
- 审计事件搜索。
- AgentSession 持久化。
- 多模型 / 多账号策略。

暂不做：

- 企业 SSO。
- 多 agent 并发调度。
- 自动 PR 合并。
- 数据库大迁移。

### A.3 v3 最近执行顺序（历史记录，已让位于 v4）

v3 当时按下面顺序推进；其中多项已经完成。当前新开发不要从这里取下一步任务，必须以 `0.4 当前下一步开发计划` 为准：

1. 定义 Workbench stream event schema。
2. 在后端新增 SSE stream endpoint，先 tail `runtime-events.jsonl`。
3. 前端用 `EventSource` 实时显示 assistant 文本和工具状态。
4. 抽出 runtime event normalizer，统一 SSE / transcript / summary。
5. 给 hello-world completed 页面补“打开预览”和最终产物摘要。
6. 增加 mock stream 回归，验证断线续接和 cursor。
7. 再补服务健康检查和启动脚本。

这就是 v3 的历史主线：先把闭环稳定，再把 pi-agent 变成实时可感知的执行流。

## 附录 B：历史架构草案（保留参考）

注意：以下内容保留用于解释 dev-shelf、Workbench、Gateway 的长期架构思路，其中的“下一步建议”已经不是当前执行计划。当前新窗口交接时，必须优先阅读 `0.1 当前已完成基线` 和 `0.4 当前下一步开发计划`。

## 1. 文档目的

这份文档用于给新的开发上下文交接当前方向。

当前结论：

```text
不直接使用 OpenClaw。
借鉴 OpenClaw 的 Gateway / AgentSession / Event / Skill 思路。
底层 coding agent 优先使用 pi-coding-agent。
dev-shelf 继续负责 AI coding 的流程治理、阶段产物、人工门禁和审计。
最终目标是做一个多人协作的 AI Coding 工作流水线。
```

这不是当前 `dev-shelf` 小 demo 的简单扩展，而是下一阶段产品方向。

## 1.1 当前进展更新

截至 2026-04-24，方向文档里原先列为“下一步调研 / spike”的部分已经完成一轮验证：

- `dev-shelf workspace contract` 已落地：
  - `project-intake`、`run-state`、`state-event` schema 已能记录 workspace。
  - `workspace.project_path`、`allowed_read_paths`、`allowed_write_paths`、`confirmation_status` 已进入 execution packet。
  - router / validator 已能阻止 workspace 未确认时进入真实项目读写阶段。
- `dev_shelf_gateway` 已完成初步迁移：
  - Gateway CLI 能按 `run_id` 读取最新 execution packet。
  - Gateway 能消费 `workspace` 和 `agent_runtime_contract`。
  - Gateway 能启动 `pi --mode rpc`，发送 `get_state`、`get_available_models`、`prompt`、`abort`。
  - Gateway 已加入 required context materializer：只读取 `context_inputs.required`，校验 `allowed_read_paths`，并把 required artifact 内容内联进 prompt。
  - Gateway 已固化 runtime event envelope v1：`schema_version`、`sequence`、`gateway_session_id`、`pi_session_id`、`kind`、`raw`。
  - Gateway 已生成 reviewable result artifact：`gateway-result.json/md` 汇总 `outputs_to_produce` 路径存在性和 `allowed_write_paths` 检查，不写 state event。
  - Gateway 已生成 state event candidate artifact：`gateway-event-candidates.json/md` 只为安全产物生成候选 `artifact_status_changed`，仍不自动写入 state event。
  - 已增加候选事件应用命令：先 dry-run，再由 `--apply` 写入 `events/` 并通过 state updater 更新 `run-state.json`。
  - 已增加 Gateway status 命令：可读取最新或指定 Gateway session 的状态、runtime log、result 和 candidate 路径。
  - 已增加 runtime event reader：支持按 cursor 分页读取 `runtime-events.jsonl`，给网页实时日志做准备。
  - 已增加 workflow action facade：把 apply candidate、route、write next packet、validate run 包成后端 / 网页可调用动作。
  - 已增加 mock 产物闭环回归：mock agent 真实写产物文件，Gateway 生成 candidate，再显式 apply 回 run-state。
  - 已增加标准 Gateway 回归入口：mock、output-e2e、real-light 三条命令。
  - runtime events 已独立落盘到 `runs/<run_id>/artifacts/pi-agent-gateway/<session_id>/`，没有污染 dev-shelf state events。
  - 可复用核心已从 spike 目录迁移为正式包 `dev_shelf_gateway/`，旧 `spikes/pi_agent_gateway_spike/` 仅作为兼容层。
  - 本机订阅登录态已验证 `openai-codex/gpt-5.4` 真实 RPC prompt。
- 当前技术结论已经从“是否可行”变成“如何补齐受控 Gateway MVP”。

因此，后续不应继续停留在 OpenClaw/pi 调研层，也不应直接跳到完整 Web 平台。下一步应先补齐一个可被后端和工作台调用的受控 Gateway MVP。

## 2. 背景

`dev-shelf` 当前已经证明了一个想法：

```text
AI coding 不能只是临时聊天。
它需要需求确认、阶段产物、人工门禁、状态推进和审计留痕。
```

当前单智能体版本的 `dev-shelf` 已经能表达：

- 需求草稿
- 需求确认清单
- 现有项目分析
- spec
- 复用判断
- 执行待办
- 人工确认点
- run-state
- events
- execution packet
- artifact 浏览

演示后，新的方向变成：

```text
把 dev-shelf 从单人终端流程，升级成团队级 AI Coding 工作台。
```

团队成员的主要操作入口不再是终端，而是网页工作台。

## 3. 为什么不能直接用 OpenClaw

组内已经明确：

```text
不能直接使用 OpenClaw。
```

原因可能来自企业合规、依赖控制、部署边界或内部技术选型要求。

但 OpenClaw 的架构仍然值得借鉴，尤其是：

- Gateway 层
- AgentSession 生命周期
- 页面 / 外部渠道和 coding agent 的通信方式
- agent 事件流
- 工具调用事件
- skill 机制
- workspace 绑定
- 会话持久化

所以我们的策略是：

```text
不引入 OpenClaw 作为依赖。
参考它的架构思想，自己实现面向 AI Coding 的工作台 Gateway。
```

## 4. 关键比喻

当前理解可以用这个比喻表达：

| 比喻 | 技术对应 |
| --- | --- |
| 指挥室 | 网页工作台 |
| 作战规则 | dev-shelf 流程治理 |
| 机甲 | pi-coding-agent / coding agent runtime |
| 驾驶员 | OpenAI / Anthropic / Gemini 等模型 provider |
| 手脚 | read / write / edit / bash 等工具 |
| 战场 | workspace |
| 作战记录 | events / logs / artifacts / audit |

一句话：

```text
工作台是指挥室，pi-coding-agent 是机甲，模型是驾驶员，dev-shelf 是作战规则和审计体系。
```

## 5. 总体架构

目标架构：

```text
┌────────────────────────────────────┐
│ Web 工作台                           │
│ 项目 / 任务 / 看板 / 确认 / 产物 / 日志 │
└──────────────────┬─────────────────┘
                   │
                   ▼
┌────────────────────────────────────┐
│ 业务后端                             │
│ 用户 / 项目 / 任务 / 权限 / API        │
└──────────────────┬─────────────────┘
                   │
                   ▼
┌────────────────────────────────────┐
│ 自研 Agent Gateway                   │
│ session / message / event / stream   │
│ adapter / workspace / cancellation   │
└──────────────────┬─────────────────┘
                   │
                   ▼
┌────────────────────────────────────┐
│ pi-coding-agent                      │
│ SDK / RPC / CLI                       │
│ read / write / edit / bash tools      │
└──────────────────┬─────────────────┘
                   │
                   ▼
┌────────────────────────────────────┐
│ 模型 Provider                        │
│ OpenAI Codex / OpenAI API / Claude 等 │
└────────────────────────────────────┘

同时，业务后端和 Agent Gateway 都要接入：

┌────────────────────────────────────┐
│ dev-shelf Workflow Core              │
│ run-state / artifact / gate / event  │
│ router / execution packet / audit    │
└────────────────────────────────────┘
```

## 6. 各模块职责

### 6.1 Web 工作台

工作台是团队成员的主要入口。

它负责：

- 创建项目
- 创建任务
- 查看任务看板
- 查看我的任务
- 查看等待我确认的任务
- 查看任务当前阶段
- 查看 agent 实时输出
- 查看中间产物
- 在页面确认阶段产物
- 查看审计记录
- 查看最终总结

页面应该尽量使用人能看懂的词：

- 当前阶段
- 当前状态
- 等待谁确认
- 本阶段产物
- 下一步建议
- AI 正在做什么
- 哪些代码被改了
- 谁确认过

页面不应该直接暴露太多内部词：

- run-state
- router
- packet
- manifest
- gate id

这些内部词可以存在于工程层，但不应该成为主要用户语言。

### 6.2 业务后端

业务后端负责企业协作对象。

核心对象：

```text
Project
Task
Run
Workspace
AgentSession
Artifact
Gate
Event
User
Role
```

它负责：

- 保存项目
- 保存任务
- 保存任务和 run 的绑定关系
- 保存任务和 workspace 的绑定关系
- 保存任务和 agent session 的绑定关系
- 处理页面确认
- 处理权限
- 读取和展示 artifact
- 记录审计事件
- 调用 Agent Gateway

### 6.3 自研 Agent Gateway

这是我们需要重点实现的部分。

它不是 OpenClaw，但要借鉴 OpenClaw 的思想。

它负责：

- 创建 agent session
- 恢复 agent session
- 给 agent 发送消息
- 接收 agent 流式输出
- 接收 agent tool events
- 记录 agent turn
- 处理任务取消
- 处理超时
- 管理并发
- 绑定 workspace
- 限制 agent 权限
- 把 agent 结果写回 task events

第一版不要做复杂多 agent 调度。

第一版只需要支持：

```text
一个 task
一个 workspace
一个 agent session
一个 dev-shelf run
```

### 6.4 pi-coding-agent

pi-coding-agent 是底层 coding agent 执行能力。

它负责：

- 和模型 provider 交互
- 根据模型决策调用工具
- 读文件
- 写文件
- 编辑文件
- 执行命令
- 保持 session
- 输出事件

重要理解：

```text
模型本身不会读写文件。
读写文件的是 pi-coding-agent 提供的工具层。
```

所以调用链是：

```text
后端 / Gateway
-> pi-coding-agent session
-> 模型决定调用 read / edit / write / bash
-> pi 在 workspace 内执行工具
-> 工具结果返回给模型
-> 继续下一轮
```

### 6.5 dev-shelf Workflow Core

dev-shelf 不负责直接和模型聊天。

dev-shelf 负责流程治理。

它应该逐步从脚本项目升级成工作台后端可调用的流程核心。

它负责：

- 判断任务情景
- 选择流程 lane
- 定义当前阶段
- 定义当前允许动作
- 生成或校验阶段产物
- 管理人工确认点
- 阻止 agent 跳过确认
- 记录事件
- 生成 execution packet
- 支持审计和复盘

核心原则仍然是：

```text
规则覆盖情景，约束服务效率。
```

## 7. 核心对象关系

建议对象关系：

```text
Project
  └── Task
        ├── Run
        ├── Workspace
        ├── AgentSession
        ├── Artifacts
        ├── Gates
        └── Events
```

解释：

- `Project`：团队项目空间
- `Task`：类似 Jira issue 的协作任务
- `Run`：dev-shelf 流程实例
- `Workspace`：该任务隔离出来的代码工作区
- `AgentSession`：该任务绑定的 pi-coding-agent 会话
- `Artifacts`：需求确认清单、现有项目分析、spec、待办等
- `Gates`：人工确认点
- `Events`：状态变更、人工确认、agent 输出、工具调用、阶段切换等

## 8. 典型任务流程

### 8.1 页面创建任务

开发者在页面输入：

```text
项目：codex-workbench
任务：把 dev-shelf 工作台改成只读监控台，并增加自动刷新
任务类型建议：feature
项目上下文：existing_project
流程强度：standard
```

页面提交到后端。

### 8.2 后端创建任务资源

后端创建：

```text
Task
Run
Workspace
AgentSession record
```

同时初始化 dev-shelf run：

```text
runs/<run_id>/run-state.json
docs/<task_slug>/requirement-draft.md
packets/0001-execution-packet.md
events/
artifacts/
```

### 8.3 Gateway 启动 agent

Gateway 调用 pi-coding-agent。

给 agent 的初始上下文应该包括：

```text
task_id
run_id
workspace_path
dev_shelf_root
current_stage
allowed_action
artifact_paths
human_gate_rules
```

Agent 必须加载 dev-shelf 规则。

### 8.4 agent 生成需求确认清单

agent 产出：

```text
docs/<task_slug>/requirement-confirmation.md
```

然后状态进入：

```text
等待人工确认
```

页面展示：

- 当前阶段：需求确认
- 待确认项：需求确认清单
- 产物预览：requirement-confirmation.md
- 操作：确认 / 驳回 / 评论

### 8.5 页面确认

开发者在页面点击确认。

后端写入 dev-shelf event：

```json
{
  "event_type": "artifact_status_changed",
  "actor": "human",
  "artifact_id": "requirement_confirmation_checklist",
  "artifact_status": "approved"
}
```

然后后端通过 Gateway 给同一个 agent session 发送：

```text
需求确认清单已人工确认通过。
请按 dev-shelf 当前 run-state 继续下一阶段。
不要跳过现有项目分析。
```

### 8.6 agent 继续下一阶段

如果是现有项目改造，agent 进入：

```text
existing-project-analysis
```

产出：

```text
docs/<task_slug>/existing-project-analysis.md
```

然后再次等待确认。

后续依次进入：

```text
spec
reuse-decision
execution-todo
execution
review
final-summary
```

## 9. dev-shelf 的流程通道

后续多人工作台不能只有一条流程。

仍然沿用 dev-shelf 的核心理念：

```text
Scenario -> Lane -> Required Artifacts -> Human Gates -> Exit Criteria
```

中文：

```text
开发情景 -> 流程通道 -> 必要产物 -> 人工门禁 -> 退出条件
```

建议保留这些 lane：

| Lane | 适用场景 |
| --- | --- |
| strict | 高风险改造、新模块、影响多个系统 |
| standard | 普通功能开发、已有项目中等改造 |
| light | 小功能、小范围修改 |
| patch | UI 微调、文案、小交互、高频反馈 |

多人工作台中，每个任务可以走不同 lane。

关键是：

```text
并行的是任务，受控的是流程。
```

## 10. 第一版 MVP 范围

第一版不要做完整企业平台。

只验证一个最小闭环：

```text
页面创建任务
-> 后端创建 dev-shelf run
-> 后端创建 workspace
-> Gateway 启动 pi-coding-agent session
-> agent 生成 requirement-confirmation.md
-> 页面展示产物
-> 页面点击确认
-> 后端写 event
-> Gateway 发送继续消息给同一个 session
-> agent 生成 existing-project-analysis.md 或 spec.md
```

第一版必须证明：

- 页面能创建任务
- 后端能启动 agent
- agent 能在 workspace 里工作
- agent 能产出 dev-shelf artifact
- 页面能展示 artifact
- 页面确认能推动同一个 session 继续
- 所有关键动作有 event 留痕

## 11. 第一版暂不做

第一版不要做：

- 复杂多 agent 调度
- 自动 PR 合并
- 企业 SSO
- 完整权限模型
- 多仓库大规模并发
- 自研完整 agent runtime
- 复杂报表
- 复杂 WebSocket 协议
- 自动代码合并策略
- 长期分支治理

这些是后续阶段。

## 12. 技术路线建议

### 12.1 pi-coding-agent 集成方式

优先调研两种方式：

#### SDK 方式

后端直接创建 pi AgentSession。

优点：

- 控制力强
- 事件更完整
- 更适合长期平台化

缺点：

- 后端需要适配 pi 的技术栈
- 初始集成成本较高

#### RPC / CLI 方式

后端启动 pi-coding-agent 进程，通过 RPC、JSONL 或 stdout/stderr 通信。

优点：

- 原型快
- 和主后端语言解耦
- 更适合第一版验证

缺点：

- 进程管理需要自己做
- 异常恢复和并发管理更复杂
- 事件结构可能需要二次封装

建议：

```text
第一阶段已用 RPC / CLI 完成可行性验证。
后续继续收敛为正式 Gateway 模块；如果闭环稳定，再评估 SDK 集成。
```

### 12.2 dev-shelf 服务化方向

当前 dev-shelf 以脚本和文件为主。

后续建议拆成：

```text
dev-shelf-core
  workflow rules
  lane rules
  artifact schemas
  gate rules
  event reducer
  router
  packet generator

dev-shelf-server
  REST API
  task/run/artifact/gate/event 管理

dev-shelf-skill
  给 pi-coding-agent 使用的 SKILL.md
  描述流程规则、产物路径、门禁要求
```

## 13. 安全和审计原则

企业 AI coding 不能只考虑“能不能跑”。

必须考虑：

- agent 能读哪些目录
- agent 能写哪些目录
- agent 能不能执行 shell
- shell 命令是否需要审批
- 每次文件修改是否有 diff
- 每次人工确认是否有 actor 和时间
- 每个 artifact 是谁产出的
- 每个阶段为什么能进入下一步
- 哪个 session 做了哪些操作
- 失败后如何回放和复盘

第一版也要保留这些字段的设计空间。

## 14. 和当前 dev-shelf 的关系

当前 dev-shelf 仍然有价值。

不要推翻。

它是未来工作台的流程内核雏形：

- `run-state.json` 可以演变成数据库里的 run state
- `events/` 可以演变成 event log 表
- `artifacts/` 可以演变成 artifact 表和文件存储
- `packets/` 可以演变成 agent 的执行指令
- `schemas/manifests/` 可以演变成 workflow rules
- `display-labels.zh.json` 可以继续作为中文术语映射基础

当前脚本可以逐步服务化，而不是一次性重写。

## 15. 下一步建议

历史说明：本节是 2026-04-24 左右的 Gateway MVP 阶段计划，保留作背景。当前下一步已经更新为顶部 `0.4 当前下一步开发计划`，不要直接照本节排期。

原先这里的建议是：

1. 研究本地 `/home/hyc/projects/openclaw` 中 Gateway / pi 集成方式，仅作参考，不引入依赖。
2. 研究 pi-coding-agent 的 SDK / RPC / CLI 哪种最适合第一版集成。
3. 设计自研 Agent Gateway 的最小接口。
4. 设计 Task / Run / AgentSession / Artifact / Event 的最小数据模型。
5. 做一个 spike：

```text
页面或后端发起任务
-> 调用 pi-coding-agent
-> 生成一个 dev-shelf requirement-confirmation.md
-> 页面或后端读取并展示
-> 模拟确认后继续生成下一阶段产物
```

截至 2026-04-24，前两项调研和最小 pi RPC 验证已完成，Gateway 核心也已迁移为 `dev_shelf_gateway/` 正式包。因此下一步计划应更新为下面的分阶段路线。

### 15.1 下一阶段总目标

下一阶段目标不是“再做一个 demo”，而是在已经抽出的 `dev_shelf_gateway` 基础上补齐可复用 Gateway MVP：

```text
dev-shelf execution packet
-> Gateway 受控上下文装配
-> pi RPC session
-> runtime events
-> gateway result / state event candidate
-> 人工或 workflow apply state event
-> Web 工作台可展示和人工确认
```

关键变化：

- Gateway 从一次性脚本变成可被后端调用的模块 / 服务。
- agent 不再只收到 artifact 路径索引，而是收到受控装配后的 required context。
- runtime event 继续和 dev-shelf state event 分离。
- 只有 dev-shelf state updater 能修改 `run-state.json`。
- Gateway 可以生成候选 state event，但默认不应用。
- 页面确认只写标准 state event，不直接改 run-state。

### 15.2 P0：补齐 Gateway 受控执行合同

优先级最高。当前真实 pi 验证已经说明：如果 Gateway 只把 `context_inputs.required` 的路径传给 agent，而真实运行又禁用了工具访问，agent 会缺少 required artifact 内容。

P0 要完成：

- `required context materializer`
  - 已完成基础版：读取 packet 的 `context_inputs.required`。
  - 已完成基础版：只加载 required 且 `available=true` 的 artifact。
  - 已完成基础版：不默认加载 optional、audit_only、old packets、未列入 docs/runs 的文件。
  - 已完成基础版：把 required artifact 内容以内联 context 形式写入 prompt。
  - 后续增强：摘要预算、结构化 context bundle、不可读 required 的失败策略。
- `prompt contract v2`
  - 明确区分：packet metadata、workspace contract、required artifact content、allowed outputs、state event rules。
  - 在 prompt 中声明 agent 不能直接写 state event，必须通过 Gateway / updater。
  - 对长文档做摘要或片段预算，避免把整个历史塞进 prompt。
- `runtime event schema`
  - 已完成基础版：固定 Gateway runtime envelope 字段：`schema_version`、`ts`、`run_id`、`gateway_session_id`、`pi_session_id`、`kind`、`sequence`、`raw`。
  - 已完成基础版：区分 `text`、`tool`、`response`、`stderr`、`lifecycle`，未知 kind 归入 `lifecycle` 并保留 `source_kind`。
  - 已完成基础版：metadata 记录 `runtime_event_schema_version` 和 `event_count`。
  - 已完成基础版：`runtime_event_reader.py` 支持按 cursor/limit 读取 runtime events。
  - 后续增强：把 cursor 读取接成 HTTP API / SSE。
- `artifact write policy`
  - 已完成基础版：Gateway 只基于 `outputs_to_produce` 中显式声明的 path 检查产物存在性。
  - 已完成基础版：检查输出路径是否位于 `allowed_write_paths` 内。
  - 已完成基础版：生成 `gateway-result.json/md` 供人工 review。
  - 已完成基础版：生成 `gateway-event-candidates.json/md`，只为安全产物生成候选 `artifact_status_changed`。
  - 已完成基础版：Gateway 运行本身不直接写 `runs/<run_id>/events/`，也不编辑 `run-state.json`。
  - 已完成基础版：提供 `dev_shelf_apply_gateway_candidate.py`，支持 dry-run 和显式 `--apply` 写回。
  - 已完成基础版：mock output-e2e 回归覆盖 `produce -> candidate -> apply -> run-state`。
  - 后续增强：把候选事件选择接入 workflow API 和页面确认。
- `abort / timeout policy`
  - 先 RPC `abort`。
  - 超时后 terminate / kill 子进程。
  - metadata 记录 abort 结果、退出码和最后状态。

P0 完成标准：

- mock pi 和真实 `openai-codex/gpt-5.4` 都能跑通 packet 驱动 prompt。
- required artifact 内容能被 agent 看到，不依赖自由读取 docs。
- runtime events 仍只落在 artifacts runtime session 下。
- Gateway 结果先进入 `gateway-result.*` 和 `gateway-event-candidates.*`，不自动污染 state events。
- 候选事件可以通过 dry-run 验证后显式 apply。
- `dev_shelf_validate_run.py` 通过。
- `pytest` / `unittest` 覆盖 materializer、prompt contract、runtime envelope、abort。

### 15.3 P1：把 Gateway 抽成可调用模块

基础抽取已完成：核心代码已迁移到 `dev_shelf_gateway/`，`spikes/pi_agent_gateway_spike/` 只保留兼容 wrapper。P1 后续重点是把当前同步 CLI 能力扩展成更完整的可调用边界。

P1 要完成：

- 抽出 `GatewayRunner`
  - `start_run(run_id, provider, model, options)`
  - `get_state(gateway_session_id)`
  - `abort(gateway_session_id)`
  - `read_runtime_events(gateway_session_id, cursor)`
- 抽出 `PiRpcAdapter`
  - 负责 pi 子进程、JSONL request/response、stdout/stderr 事件分类。
  - adapter 不理解 dev-shelf 阶段规则。
- 抽出 `DevShelfWorkflowAdapter`
  - 负责 latest packet、run-state、state updater、validator、artifact path。
  - workflow adapter 不直接管理 pi 子进程。
- 增加 session registry
  - 保存 gateway session 到 run artifact metadata。
  - 已完成 CLI 基础版：`dev_shelf_gateway_status.py` 支持读取最近或指定 session 的 metadata、runtime log、result 和 candidate 路径。
  - 已完成模块基础版：`gateway_session_api.py` 支持 session status 和 runtime event cursor 读取。
  - MVP 可以仍然用文件系统，不急着上数据库。
- 统一错误模型
  - packet invalid
  - workspace unconfirmed
  - provider unavailable
  - pi startup failed
  - prompt rejected
  - timeout / abort failed

P1 完成标准：

- CLI 仍可用。
- 模块 API 能被测试直接调用。
- 一个 run 可以启动 session、查看状态、读取事件、abort。
- 代码不依赖 OpenClaw。
- 不引入完整 WebSocket 平台。

### 15.4 P2：dev-shelf core 服务化最小 API

P2 不重写 dev-shelf，而是给后端 / Gateway 一个稳定调用面。

P2 要完成：

- `start project / init run`
  - 输入 project/task/workspace 表单。
  - 输出 run id、first packet、待确认 gate。
- `route`
  - 读取 run-state，返回下一步 decision。
  - 已完成模块基础版：`workflow_actions.route_run_state`。
- `apply event`
  - 只接受标准 state event。
  - 输出新 run-state。
  - 已完成候选事件 apply 基础版：`workflow_actions.apply_gateway_candidate`。
- `write packet pair`
  - 根据当前 run-state 生成下一轮 execution packet。
  - 已完成模块基础版：`workflow_actions.write_next_packet`。
- `validate run`
  - 返回 error/warning/finding。
  - 已完成模块基础版：`workflow_actions.validate_run_dir`。
- `explain state`
  - 返回给页面展示用的中文摘要。

P2 完成标准：

- 现有脚本能力可以被 Python 模块或轻量 HTTP API 调用。
- 页面 / 后端不需要手工读写 `run-state.json` 结构。
- 人工确认和阶段推进都必须走 state event。

### 15.5 P3：只读优先的 Web 工作台 MVP

在 Gateway 和 workflow API 稳定前，不要先做复杂页面。P3 的页面先做只读监控 + 最小确认动作。

P3 要完成：

- run 列表
  - run id、项目名、当前阶段、状态、更新时间。
- run 详情
  - 当前阶段、下一步建议、pending gates、workspace、artifact 列表。
- artifact 预览
  - Markdown / JSON 只读展示。
- runtime stream
  - 按 session 展示 text/tool/lifecycle/stderr。
  - 支持按 cursor 增量刷新或 SSE。
- 人工确认动作
  - approve / reject artifact 或 gate。
  - 后端写标准 state event。
  - 写完后重新 route，生成下一轮 packet。
- Gateway 控制
  - start / abort。
  - MVP 不做多 agent 调度。

P3 完成标准：

- 用户能在页面看到 agent 正在做什么。
- 用户能在页面确认阶段产物。
- 确认后同一个 run 能继续进入下一阶段。
- 所有关键动作都有 event 留痕。

### 15.6 P4：真实执行闭环

P4 才开始验证“agent 真实读写项目代码”的闭环。

P4 要完成：

- 工具权限策略
  - 读写路径必须来自 workspace contract。
  - shell 命令按风险分级，需要时进入人工审批。
- diff capture
  - 每次文件修改关联到 agent turn。
  - 页面能展示改动摘要和 diff。
- execution 阶段 artifact
  - agent 产出实现结果、验证记录、变更摘要。
  - review 阶段生成 review report。
- failure recovery
  - pi 进程异常退出后能保留 runtime log。
  - run-state 不因 runtime failure 被污染。

P4 完成标准：

- 一个低风险 feature 可以从页面创建任务，到 agent 修改代码，再到 review/final summary。
- 所有文件修改能追溯到 run、session、turn、tool event。

### 15.7 最近一个迭代建议

最近一个迭代仍只做 P0，不做页面，不做数据库，不做多 agent。

已完成：

- `context_materializer.py`
  - 输入 packet。
  - 输出 required context bundle。
  - 测试 required / optional / audit_only / forbidden_by_default 边界。
- `prompt_builder.py` 基础升级
  - 内联 required context bundle。
  - 输出 artifact 写入规则和 state event 规则。
- runtime event envelope v1
  - 定义并测试 `schema_version`、`sequence`、`kind`、`raw`、`gateway_session_id`、`pi_session_id`。
- artifact result
  - 生成 `gateway-result.json/md`。
  - 检查产物存在性和 `allowed_write_paths`。
- event candidate
  - 生成 `gateway-event-candidates.json/md`。
  - 只为安全产物生成候选 `artifact_status_changed`。
- apply candidate
  - 支持 dry-run。
  - 支持显式 `--apply` 写 event 并更新 `run-state.json`。
- gateway status
  - 支持读取最新或指定 Gateway session。
  - 输出 result / candidate / runtime log 路径和 summary。
- runtime event reader
  - 支持按 cursor/limit 读取 runtime events。
  - 为网页 runtime stream 做好文件系统版读取接口。
- workflow actions
  - 支持 apply candidate、route、write next packet、validate。
  - 避免网页直接改 `run-state.json`。
- output-e2e regression
  - mock agent 真实写产物。
  - Gateway 生成 candidate。
  - candidate 显式 apply 后更新 run-state。
- gateway regression script
  - `mock`
  - `output-e2e`
  - `real-light`
- 账号切换
  - `scripts/pi-account <name>` 支持任意合法账号名并自动创建目录。

下一步建议进入 Web 工作台最小改造前的最后一层：轻量服务 / API 壳。

1. 定义最小 HTTP API 或本地服务边界
   - `GET /runs`
   - `GET /runs/{run_id}`
   - `GET /runs/{run_id}/gateway-sessions/latest`
   - `GET /runs/{run_id}/gateway-events?cursor=...`
   - `POST /runs/{run_id}/gateway/start`
   - `POST /runs/{run_id}/gateway/abort`
   - `POST /workflow/apply-candidate`
   - `POST /workflow/write-next-packet`

2. 做只读 run summary API
   - 汇总 run-state、latest packet、artifacts、pending gates。
   - 不直接暴露内部全量 JSON 给页面。

3. 做 Gateway start/abort API 壳
   - 第一版可以同步启动或本地后台进程。
   - 先不做复杂多 session 调度。

4. 启动 Web 工作台最小页面
   - run 列表。
   - run 详情。
   - runtime event 轮询。
   - artifact/result/candidate 预览。
   - apply candidate 按钮。

5. 保留三条回归命令作为开发门槛
   - `python3 scripts/dev_shelf_gateway_regression.py mock`
   - `python3 scripts/dev_shelf_gateway_regression.py output-e2e`
   - `python3 scripts/dev_shelf_gateway_regression.py real-light --account a`

6. Review checklist
   - 明确哪些文件可以写。
   - 明确 candidate apply 前必须检查哪些 summary。
   - 明确真实 pi 会消耗订阅额度。

这一步完成后，就可以开始真正的网页工作台最小改造，不需要等数据库和多用户权限。

## 16. 一句话总结

```text
我们不使用 OpenClaw，但借鉴它的 Gateway 架构；
用 pi-coding-agent 提供 AI 编程执行能力；
用 dev-shelf 提供企业级流程治理和审计；
最终做一个多人协作的 AI Coding 工作流水线。
```
