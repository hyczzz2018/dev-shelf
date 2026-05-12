# dev-shelf

dev-shelf 是一套面向 AI 辅助开发的流程书架。它不负责替代 coding agent，也不负责直接写业务代码；它负责把一次开发任务拆成可确认、可复用、可追踪的流程产物。

核心目标：

- 让 AI 开发流程先确认需求，再进入 spec、复用判断、执行待办和实现。
- 把中间产物落盘，方便人和工具随时查看。
- 在关键节点保留人工确认，避免 coding agent 自行越过决策点。
- 让不同项目、不同任务类型复用同一套流程骨架。

## 当前定位

dev-shelf 当前是一个本地文件系统驱动的单人工作流骨架，并提供给网页工作台和 pi-agent Gateway 复用的运行契约。

当前核心理念见 `CORE-PHILOSOPHY-v0.3-zh.md`。旧理念版本已经归档到 `docs/archive/philosophy/`。

重新理解或修改项目架构前，先读 `docs/CORE_ARCHITECTURE.md` 和 `docs/DOCUMENT_INDEX.md`。前者是当前权威架构图，后者说明哪些文档能信、哪些只是历史流程产物。

它包含：

- 路由规则：判断当前 run 下一步应该做什么。
- 模板：需求确认、现有项目分析、spec、复用判断、执行待办等稳定输出格式。
- run-state：记录一次任务的阶段、状态、产物和人工确认门禁。
- execution packet：给 coding agent 或 pi-agent Gateway 的下一步执行包。
- workspace contract：约束读写路径、已有项目/新项目边界和人工确认状态。
- pi-agent Gateway：把 packet 转成 pi-agent 可执行上下文，并把运行事件、候选产物和结果落盘。
- 脚本：创建 run、写入事件、推进状态、等待人工确认、恢复执行、运行 Gateway。

## 目录结构

```text
dev-shelf/
  catalog/      # 任务分类与路由说明
  dev_shelf_gateway/
                # pi-agent Gateway、上下文装配、事件归一化和候选产物处理
  docs/         # 流程说明和项目中间产物
  playbooks/    # 面向 agent 的流程剧本
  runs/         # 每一次 dev-shelf run 的状态、事件、packet 和复查产物
  schemas/      # run-state、event、manifest 等 JSON schema
  scripts/      # 本地命令行工具
  skills/       # 可复用开发技能或模式
  templates/    # 需求确认、spec、执行待办等模板
  tests/        # 脚本测试
```

## 基本流程

典型现有项目改造流程：

1. 从需求输入创建 run，并记录 workspace 范围。
2. 生成需求草稿和需求确认清单。
3. 人工确认；如果清单不符合预期，提交修改意见并重新生成当前产物。
4. 做现有项目分析，产出 spec。
5. 做复用判断，拆执行待办和 JSON companion。
6. 人工确认执行边界。
7. 进入 execution 阶段，由 coding agent 或 pi-agent Gateway 修改真实项目文件。
8. 登记实现结果，进入复查和 completed。

网页工作台可以创建 run、查看和预览产物、启动/中止 pi-agent、提交产物修改意见、确认候选产物并继续流程。终端脚本仍保留同等能力，适合调试和自动化。

## 快速开始

从 intake JSON 创建一个 run：

```bash
python3 scripts/dev_shelf_start_project.py \
  --intake /path/to/project-intake.json \
  --root /home/hyc/projects/dev-shelf \
  --run-id run_demo_001 \
  --pretty
```

生成下一轮 execution packet：

```bash
python3 scripts/dev_shelf_runner.py \
  --run-state runs/run_demo_001/run-state.json \
  --write-packet-pair \
  --pretty
```

写入事件并更新 run-state：

```bash
python3 scripts/dev_shelf_state_updater.py \
  --run-state runs/run_demo_001/run-state.json \
  --event runs/run_demo_001/events/0001-example-event.json \
  --output runs/run_demo_001/run-state.json \
  --pretty
```

等待人工确认后继续：

```bash
python3 scripts/dev_shelf_resume_run.py --run-id run_demo_001
```

运行当前 packet 的 pi-agent Gateway：

```bash
python3 scripts/dev_shelf_gateway.py \
  --run-id run_demo_001 \
  --provider openai-codex \
  --model gpt-5.4 \
  --pretty
```

## 常用脚本

- `dev_shelf_init_run.py`：初始化 run-state。
- `dev_shelf_start_project.py`：从项目 intake 创建 run、需求草稿和首个 packet。
- `dev_shelf_runner.py`：根据当前 run-state 生成下一轮 execution packet。
- `dev_shelf_router.py`：只计算下一步路由，不写文件。
- `dev_shelf_state_updater.py`：把事件写回 run-state。
- `dev_shelf_emit_event.py`：生成并可选择应用结构化事件。
- `dev_shelf_resume_run.py`：人工确认后从终端侧恢复推进。
- `dev_shelf_wait_for_confirmation.py`：等待确认事件写回。
- `dev_shelf_validate_run.py`：校验 run-state。
- `dev_shelf_gateway.py`：把当前 packet 交给 pi-agent 执行并落盘运行事件。
- `dev_shelf_gateway_status.py` / `dev_shelf_gateway_events.py`：查看 Gateway session 状态和事件。
- `dev_shelf_workflow_action.py`：应用 Gateway candidate 或继续 enter_stage packet。
- `dev_shelf_workspace.py`：workspace contract 的规范化和校验辅助。

更多细节见 [scripts/README-zh.md](scripts/README-zh.md)。

## 测试

当前脚本测试使用 Python 标准库即可运行：

```bash
python3 -m unittest discover -s tests
```

也可以先做语法检查：

```bash
python3 -m py_compile scripts/*.py tests/*.py
```

## 和 codex-workbench 的关系

`codex-workbench` 是 dev-shelf 的网页观察台示例。它读取本仓库的 `runs/`、`packets/` 和 artifact 文件，在浏览器中展示：

- run 列表
- 当前任务进度
- 待确认项
- 中间产物
- 产物预览和候选产物确认
- 最新 execution packet
- pi-agent Gateway 对话、事件、摘要和模型配置

网页端面向单人本地使用，不引入数据库或多用户权限系统；所有状态仍以 dev-shelf 文件系统为准。
