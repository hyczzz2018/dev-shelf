# scripts 目录说明

这个目录放 `dev-shelf` 的最小运行辅助脚本。

当前这批脚本包括：

- `dev_shelf_init_run.py`
- `dev_shelf_start_project.py`
- `dev_shelf_router.py`
- `dev_shelf_runner.py`
- `dev_shelf_manifest_executor.py`
- `dev_shelf_state_updater.py`
- `dev_shelf_emit_event.py`
- `dev_shelf_validate_run.py`
- `dev_shelf_run_files.py`
- `dev_shelf_explain_state.py`
- `dev_shelf_resume_run.py`
- `dev_shelf_wait_for_confirmation.py`
- `dev_shelf_gateway.py`
- `dev_shelf_gateway_status.py`
- `dev_shelf_gateway_events.py`
- `dev_shelf_apply_gateway_candidate.py`
- `dev_shelf_workflow_action.py`
- `dev_shelf_gateway_regression.py`
- `pi-account`
- `pi-a`
- `pi-b`

## dev_shelf_gateway.py 是做什么的

它是 dev-shelf 调用真实 pi/Codex 的正式命令入口。内部复用 `dev_shelf_gateway/GatewayRunner`。

默认会用当前已经验证过的本机 pi-mono 入口：

```text
node /home/hyc/projects/pi-mono/packages/coding-agent/dist/cli.js
```

默认 provider/model 是：

```text
openai-codex/gpt-5.4
```

推荐命令：

```bash
python3 scripts/dev_shelf_gateway.py \
  --run-id run_pi-agent-gateway-spike_20260422075949 \
  --account a \
  --no-session \
  --pretty
```

切换账号只改 `--account`：

```bash
python3 scripts/dev_shelf_gateway.py \
  --run-id run_pi-agent-gateway-spike_20260422075949 \
  --account c \
  --no-session \
  --pretty
```

如果要覆盖模型：

```bash
python3 scripts/dev_shelf_gateway.py \
  --run-id run_xxx \
  --account a \
  --provider openai-codex \
  --model gpt-5.4-mini \
  --no-session \
  --pretty
```

Gateway 会在调用 pi 前自动读取 `context_inputs.required` 中的必需上下文，并内联到 prompt。默认每个 required artifact 最多读取 20000 字符，超出会截断：

```bash
python3 scripts/dev_shelf_gateway.py \
  --run-id run_xxx \
  --account a \
  --required-context-max-chars-per-item 12000 \
  --no-session \
  --pretty
```

每次运行结束后，Gateway 会在 runtime session 目录生成可人工 review 的结果文件：

```text
runs/<run_id>/artifacts/pi-agent-gateway/<session_id>/gateway-result.json
runs/<run_id>/artifacts/pi-agent-gateway/<session_id>/gateway-result.md
runs/<run_id>/artifacts/pi-agent-gateway/<session_id>/gateway-event-candidates.json
runs/<run_id>/artifacts/pi-agent-gateway/<session_id>/gateway-event-candidates.md
```

`gateway-result.*` 只检查 `outputs_to_produce` 中显式声明的路径是否存在、是否位于 `allowed_write_paths` 内，并记录 summary。

`gateway-event-candidates.*` 会基于安全产物生成候选 `artifact_status_changed` event，但仍不会自动写 `runs/<run_id>/events/`，也不会自动修改 `run-state.json`。

查看最近一次 Gateway session：

```bash
python3 scripts/dev_shelf_gateway_status.py \
  --run-id run_xxx \
  --latest \
  --pretty
```

按 cursor 读取 runtime events：

```bash
python3 scripts/dev_shelf_gateway_events.py \
  --run-id run_xxx \
  --cursor 0 \
  --limit 100 \
  --pretty
```

先 dry-run 检查候选事件：

```bash
python3 scripts/dev_shelf_apply_gateway_candidate.py \
  --candidate runs/<run_id>/artifacts/pi-agent-gateway/<session_id>/gateway-event-candidates.json \
  --pretty
```

确认后应用候选事件：

```bash
python3 scripts/dev_shelf_apply_gateway_candidate.py \
  --candidate runs/<run_id>/artifacts/pi-agent-gateway/<session_id>/gateway-event-candidates.json \
  --candidate-id candidate-0001-execution_todo \
  --apply \
  --pretty
```

应用时会写入标准 event 文件，并通过 state updater 更新 `run-state.json`；越权产物或未产出的候选项会被拒绝。

## dev_shelf_workflow_action.py 是做什么的

它是给后端 / 网页工作台准备的动作入口，避免页面直接读写 `run-state.json` 细节。

当前支持：

```bash
python3 scripts/dev_shelf_workflow_action.py --pretty route \
  --run-state runs/<run_id>/run-state.json

python3 scripts/dev_shelf_workflow_action.py --pretty write-next-packet \
  --run-state runs/<run_id>/run-state.json

python3 scripts/dev_shelf_workflow_action.py --pretty apply-candidate \
  --candidate runs/<run_id>/artifacts/pi-agent-gateway/<session_id>/gateway-event-candidates.json

python3 scripts/dev_shelf_workflow_action.py --pretty validate \
  runs/<run_id>
```

`apply-candidate` 默认只 dry-run；只有加 `--apply` 才会写 event 并更新 run-state。

## Gateway 标准回归命令

mock 回归，不消耗订阅额度：

```bash
python3 scripts/dev_shelf_gateway_regression.py mock
```

产物闭环回归，不消耗订阅额度：

```bash
python3 scripts/dev_shelf_gateway_regression.py output-e2e
```

真实 pi 轻量回归，会消耗少量订阅额度：

```bash
python3 scripts/dev_shelf_gateway_regression.py real-light \
  --run-id run_pi-agent-gateway-spike_20260422075949 \
  --account a
```

## pi-account / pi-a / pi-b 是做什么的

这些脚本是本机 pi CLI 的账号切换包装。推荐使用通用入口：

```bash
scripts/pi-account a --list-models codex
scripts/pi-account c
scripts/pi-account d --list-models codex
```

账号目录规则：

- `scripts/pi-account a` 使用 `~/.pi/agent-codex-a`
- `scripts/pi-account c` 使用 `~/.pi/agent-codex-c`
- `scripts/pi-account d` 使用 `~/.pi/agent-codex-d`
- `scripts/pi-account default` 或 `scripts/pi-account main` 使用 `~/.pi/agent`

`pi-a` / `pi-b` 是兼容短名：

- `scripts/pi-a` 使用 `~/.pi/agent-codex-a`
- `scripts/pi-b` 使用 `~/.pi/agent-codex-b`

它们默认调用 `/home/hyc/projects/pi-mono/packages/coding-agent/dist/cli.js`。如果 pi CLI 路径变化，可以用 `PI_CLI` 覆盖：

```bash
PI_CLI=/path/to/pi/dist/cli.js scripts/pi-account c --list-models codex
```

也可以统一覆盖账号基目录：

```bash
PI_ACCOUNT_BASE_DIR=/secure/pi-accounts scripts/pi-account c --list-models codex
```

## dev_shelf_start_project.py 是做什么的

它是给 coding agent 后台调用的新项目入口。

Agent 先向用户询问项目代号和粗略需求，再自己推断任务类型并向用户确认。确认前也可以先按 `general` 启动。随后 agent 把这些信息整理成 intake JSON，调用这个脚本自动创建：

- `docs/<project_slug>/<run_id>/requirement-draft.md`
- `runs/<run_id>/run-state.json`
- `runs/<run_id>/packets/0001-execution-packet.json`
- `runs/<run_id>/packets/0001-execution-packet.md`
- `runs/<run_id>/events/`
- `runs/<run_id>/artifacts/`

其中：

- `packets/` 会保存每一轮 execution packet 的 `.json` / `.md` 配对文件
- `events/` 会保存按 run 内递增编号归档的 state event
- `artifacts/` 适合放与单次 run 强绑定的运行期文件
- 文档类 artifact 默认仍保存在 `docs/<project_slug>/<run_id>/`，并在 `run-state.json` 中记录真实路径

开发者不需要手动运行长命令。

它当前支持两种任务分类状态：

- `confirmed`：任务类型已确认，`task_type` 直接作为当前生效分类
- `tentative`：任务类型还未确认，AI 先写入 `suggested_task_type`，当前 run 仍按 `general` 启动

## dev_shelf_init_run.py 是做什么的

它从一个需求草稿、待确认清单或已确认清单，初始化一份 `run state`。

它解决的是“每个真实任务怎么开始”的问题。`request-summary` 只是一句话索引，完整需求应放在 `requirement_draft` 或 `requirement_confirmation_checklist` 这类 artifact 文件里。

如果任务类型还只是 AI 的建议，而不是最终拍板，建议这样理解参数：

- `--task-type general`
- `--suggested-task-type feature`
- `--task-type-status tentative`

等开发者确认后，再把当前生效分类切到对应类型。

### 需求还在梳理中

```bash
python3 scripts/dev_shelf_init_run.py \
  --project-name photo-check-v2 \
  --request-summary "想为 photo-check 增加批量审核能力" \
  --requirement-draft docs/photo-check/requirement-draft.md \
  --task-type feature \
  --output /tmp/dev-shelf-run-state.json \
  --pretty
```

### 已确认需求直接进入书架

```bash
python3 scripts/dev_shelf_init_run.py \
  --project-name photo-check-v2 \
  --request-summary "基于已确认需求推进结构化输出 LLM 项目" \
  --requirement-confirmation docs/photo-check/requirement-confirmation.md \
  --task-type structured-llm-app \
  --requirement-confirmed \
  --output /tmp/dev-shelf-run-state.json \
  --pretty
```

### 需求还没确认，先停在人工 gate

```bash
python3 scripts/dev_shelf_init_run.py \
  --project-name photo-check-v2 \
  --request-summary "等待确认的结构化输出 LLM 项目" \
  --requirement-confirmation docs/photo-check/requirement-confirmation.md \
  --task-type structured-llm-app \
  --output /tmp/dev-shelf-run-state.json \
  --pretty
```

## dev_shelf_router.py 是做什么的

它读取：

- 一份 `run state`
- 一组 `schemas/manifests/*.json`

然后输出当前最合理的下一步：

- 等待人工确认
- 运行某个 manifest
- 进入某个 stage
- 或者提示当前没有可路由目标

## 当前决策顺序

router 按下面顺序判断：

1. 如果当前运行状态是 `awaiting_human`，优先返回等待人工
2. 如果当前阶段存在阻塞项，返回 blocked
3. 如果找到满足触发条件和进入条件的 manifest，返回分数最高的那个
4. 如果没有 manifest 命中，再尝试推断下一个 stage

## 用法

### 读取示例 run state

```bash
python3 scripts/dev_shelf_router.py --run-state schemas/examples/standard-run-state.json --pretty
```

### 指定 manifest 目录

```bash
python3 scripts/dev_shelf_router.py \
  --run-state path/to/run-state.json \
  --manifests-dir schemas/manifests \
  --pretty
```

## 当前边界

这个脚本还只是最小 router，不是完整工作流运行时。

它当前不负责：

- 自动改写 `run state`
- 自动执行 manifest 对应动作
- 自动调用模型
- 自动落盘产物

它先解决的是一件事：

在现有 `manifest + run state` 结构上，判断“下一步该去哪”。

## dev_shelf_runner.py 是做什么的

它把当前最小控制闭环串起来：

1. 读取一份 `run state`
2. 可选地应用一个或多个 `state event`
3. 调用 router 判断下一步
4. 自动应用可安全吞掉的 `enter_stage` 系统事件，并继续 route
5. 调用 manifest executor 生成执行包
6. 可选地把更新后的 `run state` 写回新文件
7. 可选地把当前轮 packet 自动写入 `runs/<run_id>/packets/`

它仍然不负责调用模型，也不负责生成业务产物。

runner 会自动处理普通阶段切换，例如进入 `implementation_planning` 后继续生成 `execution_todo` packet。为了避免跳过真实代码实现或验收，它不会自动吞掉 `stage.execution`、`stage.review`、`stage.completed`。

### 只运行当前状态

```bash
python3 scripts/dev_shelf_runner.py \
  --run-state schemas/examples/standard-run-state.json \
  --pretty
```

### 应用事件后再运行

```bash
python3 scripts/dev_shelf_runner.py \
  --run-state schemas/examples/standard-run-state.json \
  --event schemas/examples/events/spec-approved.event.json \
  --event schemas/examples/events/spec-gate-approved.event.json \
  --output-state /tmp/dev-shelf-run-state.json \
  --pretty
```

### 输出 markdown 执行包

```bash
python3 scripts/dev_shelf_runner.py \
  --run-state /tmp/dev-shelf-run-state.json \
  --format markdown
```

### 自动写入下一轮 packet 对

如果 `--run-state` 指向 `runs/<run_id>/run-state.json`，可以直接让 runner 自动写入下一轮 packet：

```bash
python3 scripts/dev_shelf_runner.py \
  --run-state runs/run_demo_001/run-state.json \
  --write-packet-pair \
  --pretty
```

这样会基于同一份状态快照，同时写出：

- `runs/<run_id>/packets/0002-execution-packet.json`
- `runs/<run_id>/packets/0002-execution-packet.md`

不需要再手工猜下一个编号，也不会出现同编号 `.json` / `.md` 内容不一致。

如果本轮自动应用了中间 `stage_entered` 事件，runner 会先把事件写入 `events/` 并更新 `run-state.json`，再写最终需要 agent 或人工处理的 packet。

## dev_shelf_state_updater.py 是做什么的

它读取：

- 一份 `run state`
- 一份结构化 `state event`

然后输出更新后的 `run state`。

它不负责：

- 决定下一步去哪
- 执行 manifest

它现在也支持 `workspace_status_changed` 事件，用来把 `workspace.confirmation_status`、`confirmed_by`、`confirmed_at` 写回 run-state，并同步 `workspace_approval` 人工门禁。AI actor 不能确认 workspace。

推荐命令：

```bash
python3 scripts/dev_shelf_emit_event.py workspace \
  --run-state runs/<run_id>/run-state.json \
  --actor human \
  --workspace-status confirmed \
  --workspace-json /path/to/workspace.json \
  --apply \
  --pretty
```

## dev_shelf_explain_state.py 是做什么的

它把内部状态翻译成开发者能直接理解的中文摘要。

它读取：

- 一份 `run-state.json`
- 可选的一份 router result
- `schemas/display-labels.zh.json`

然后输出：

- 当前阶段的人话名称
- 当前状态的人话名称
- 是否等待人工确认
- 等待确认什么
- 确认前禁止做什么
- 确认后应该怎么继续

## dev_shelf_resume_run.py 是做什么的

它是终端侧“等待人工确认后自动继续”的推荐入口。

适用场景：

- agent 只知道当前 `run_id`
- 不想每次手工拼 `run-state` 路径和 manifest 目录
- 需要一个更稳定的终端调用入口

### 用法

```bash
python3 scripts/dev_shelf_resume_run.py \
  --run-id run_demo_001 \
  --pretty
```

如果只想直接拿下一轮 markdown packet：

```bash
python3 scripts/dev_shelf_resume_run.py \
  --run-id run_demo_001 \
  --format markdown
```

它内部会解析：

- `runs/<run_id>/run-state.json`
- `schemas/manifests`

然后复用底层等待脚本完成自动继续。

## dev_shelf_wait_for_confirmation.py 是做什么的

它是 `dev_shelf_resume_run.py` 背后的底层等待脚本。

适用场景：

- 当前 run 已进入等待人工确认
- 开发者可能在终端里确认，也可能在网页工作台里确认
- 只要确认结果已经写回 `run-state.json`，终端侧就应该自动继续，不需要开发者再补一句“继续”

它的行为分两段：

1. 等待当前 run 脱离“等待人工确认”
2. 优先复用外部已生成的新 packet；如果确认结果已经写回但还没有新 packet，就补跑一轮并写出下一轮 packet

### 直接用法

```bash
python3 scripts/dev_shelf_wait_for_confirmation.py \
  --run-state runs/run_demo_001/run-state.json \
  --pretty
```

如果只想直接拿到下一轮 markdown packet：

```bash
python3 scripts/dev_shelf_wait_for_confirmation.py \
  --run-state runs/run_demo_001/run-state.json \
  --format markdown
```

当前边界：

- 第一轮用轮询，不用 WebSocket
- 它只负责终端自动继续，不负责网页直接控制终端
- 如果网页确认链路已经写出了下一轮 packet，它不会重复生成

示例：

```bash
python3 scripts/dev_shelf_explain_state.py \
  --run-state runs/run_demo_001/run-state.json
```

输出 JSON：

```bash
python3 scripts/dev_shelf_explain_state.py \
  --run-state runs/run_demo_001/run-state.json \
  --format json \
  --pretty
```
- 调用模型
- 判断业务方案好坏

它只负责把已经发生的事情写回状态。

### 支持的事件类型

- `artifact_status_changed`
- `gate_status_changed`
- `stage_entered`
- `rollback_requested`
- `task_type_classified`

### 示例

```bash
python3 scripts/dev_shelf_state_updater.py \
  --run-state schemas/examples/standard-run-state.json \
  --event schemas/examples/events/spec-approved.event.json \
  --pretty
```

### 写入新文件

```bash
python3 scripts/dev_shelf_state_updater.py \
  --run-state schemas/examples/standard-run-state.json \
  --event schemas/examples/events/spec-approved.event.json \
  --output /tmp/dev-shelf-run-state.json \
  --pretty
```

### 归档事件到 run 目录

如果当前操作的是某个真实 run，可以在写回状态的同时，把 event 归档到 `runs/<run_id>/events/`：

```bash
python3 scripts/dev_shelf_state_updater.py \
  --run-state runs/run_demo_001/run-state.json \
  --event /tmp/spec-approved.event.json \
  --output runs/run_demo_001/run-state.json \
  --record-event \
  --pretty
```

脚本会把这个 event 复制到标准事件目录，并自动分配下一个编号，例如：

- `runs/run_demo_001/events/0003-spec-approved.json`

如果传入的 event 本身已经是该 run 目录下的标准编号文件，则不会重复归档。

## dev_shelf_emit_event.py 是做什么的

它把“手写 event JSON”这一步封装成一个小 CLI。

适合的场景是：

- 你已经知道要推进哪个状态
- 但不想再手写一份 event JSON
- 希望一次命令里完成 event 生成、状态写回和事件归档

它当前支持五类 event：

- `artifact`
- `gate`
- `stage`
- `task-type`
- `rollback`

### 示例：spec 通过

```bash
python3 scripts/dev_shelf_emit_event.py artifact \
  --run-state runs/run_demo_001/run-state.json \
  --artifact-id spec \
  --artifact-status approved \
  --actor human \
  --note "spec 通过" \
  --apply \
  --pretty
```

这条命令会做三件事：

- 自动生成合法的 `artifact_status_changed` event
- 把更新后的状态写回 `run-state.json`
- 如果是标准 run 目录，再把 event 自动归档到 `events/`

### 示例：进入 execution

```bash
python3 scripts/dev_shelf_emit_event.py stage \
  --run-state runs/run_demo_001/run-state.json \
  --stage execution \
  --actor system \
  --apply \
  --pretty
```

### 示例：只生成 event JSON，不立刻应用

```bash
python3 scripts/dev_shelf_emit_event.py gate \
  --run-state runs/run_demo_001/run-state.json \
  --gate-id spec_review_round_1 \
  --gate-status approved \
  --actor human \
  --decision-note "spec 第一轮通过"
```

如果不加 `--apply`，脚本只输出 event JSON；加上 `--output-event` 则会写到指定文件。

## dev_shelf_run_files.py 是做什么的

它是一个内部辅助模块，用来统一处理：

- run 子目录创建
- packet 编号分配
- event 编号分配
- packet pair 写盘
- event 归档写盘

正常使用 `dev-shelf` 时，一般不需要直接调用它。

## dev_shelf_validate_run.py 是做什么的

它检查一个 `runs/<run_id>/` 目录是否自洽。

当前会检查：

- `run-state.json` 是否存在且是合法 JSON
- `packets/` 和 `events/` 是否存在
- `packets/` 下 `.json` / `.md` 是否按编号成对存在
- `events/` 下事件编号是否从 `0001` 连续
- `run-state.json` 中 artifact path 是否存在
- `approved` / `done` 的 artifact 是否有 path
- `current_stage`、`status`、`next_allowed` 是否存在
- pending human gate 是否和 run status 一致
- unresolved item 是否阻塞当前阶段

### 示例：输出 JSON

```bash
python3 scripts/dev_shelf_validate_run.py \
  runs/run_demo_001 \
  --pretty
```

### 示例：写出 Markdown 报告

```bash
python3 scripts/dev_shelf_validate_run.py \
  runs/run_demo_001 \
  --format markdown \
  --output runs/run_demo_001/artifacts/validate-run-report.md
```

## dev_shelf_manifest_executor.py 是做什么的

它读取：

- 一份 `run state`
- 一个 manifest target，或一份 router 输出
- 一组 `schemas/manifests/*.json`

然后生成一份执行包。

执行包落盘时 `.json` 保留完整结构化 contract，`.md` 是给 agent 读取的紧凑执行视图。人类评审材料仍是 `docs/<project_slug>/<run_id>/` 下的需求确认、现有项目分析、spec、复用判断和执行待办等 artifact，不依赖 packet markdown。

这份执行包会告诉 AI / agent：

- 当前要执行哪个 manifest 或 stage
- 默认必须加载哪些上下文
- 哪些上下文只能说明原因后按需加载
- 哪些材料只用于审计或默认禁止加载
- 需要加载哪些 reference
- 需要依赖哪些输入产物
- 应该产出哪些 artifact
- 完成后应该生成什么 state event

执行包里的关键字段：

- `context_policy`：默认 `required_only`，禁止全文加载历史。
- `context_inputs.required`：本轮必须读取的 artifact inputs 和 references。
- `context_inputs.optional`：可按需读取，但读取前要说明原因。
- `context_inputs.audit_only`：例如 `events/`，只用于 audit/debug/rollback/复盘。
- `context_inputs.forbidden_by_default`：旧 packets、未列入本轮上下文的 docs/runs 文件。

当 packet 进入或处于 `execution` 阶段时，`execution_todo` 是主合同。若 `execution_todo_json` companion 可用，packet 会优先把它放进 `context_inputs.required`；若 companion 缺失，则回退读取已人工确认的 Markdown `execution_todo`。需求确认、现有项目分析、spec、复用判断和 Markdown 待办默认不全文读取，只能作为 optional/on-demand 补充材料。

packet markdown 默认只展示执行必要信息：workspace contract、context rules、required/optional context、output contract、human gate、state event 摘要和 hard instructions。完整 router result、event 模板和 debug 信息仍保留在 packet JSON。

其中 `Output Contract` 只展示本轮尚未完成的输出项；`review_required=false` 的 companion 产物不会新增人工确认门禁；`Hard Instructions` 是按 packet 语义去重后的执行硬规则摘要，不再机械重复 JSON 里的原始 instruction 文案。

它不负责：

- 调用模型
- 生成最终业务文档
- 修改 `run state`
- 自动批准人工 gate

### 直接指定 target

```bash
python3 scripts/dev_shelf_manifest_executor.py \
  --run-state schemas/examples/standard-run-state.json \
  --target template.reuse-decision \
  --pretty
```

### 使用 router 输出

```bash
python3 scripts/dev_shelf_router.py \
  --run-state schemas/examples/standard-run-state.json \
  --pretty > /tmp/dev-shelf-route.json

python3 scripts/dev_shelf_manifest_executor.py \
  --run-state schemas/examples/standard-run-state.json \
  --router-result /tmp/dev-shelf-route.json \
  --pretty
```

### 输出 markdown 执行包

```bash
python3 scripts/dev_shelf_manifest_executor.py \
  --run-state schemas/examples/standard-run-state.json \
  --target template.reuse-decision \
  --format markdown
```
