# dev-shelf

dev-shelf 是一套面向 AI 辅助开发的流程书架。它不负责替代 coding agent，也不负责直接写业务代码；它负责把一次开发任务拆成可确认、可复用、可追踪的流程产物。

核心目标：

- 让 AI 开发流程先确认需求，再进入 spec、复用判断、执行待办和实现。
- 把中间产物落盘，方便人和工具随时查看。
- 在关键节点保留人工确认，避免 coding agent 自行越过决策点。
- 让不同项目、不同任务类型复用同一套流程骨架。

## 当前定位

dev-shelf 当前是一个本地文件系统驱动的工作流骨架。

它包含：

- 路由规则：判断当前 run 下一步应该做什么。
- 模板：需求确认、现有项目分析、spec、复用判断、执行待办等稳定输出格式。
- run-state：记录一次任务的阶段、状态、产物和人工确认门禁。
- execution packet：给 coding agent 的下一步执行包。
- 脚本：初始化 run、写入事件、推进状态、等待人工确认、恢复执行。

## 目录结构

```text
dev-shelf/
  catalog/      # 任务分类与路由说明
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

1. 生成需求草稿和需求确认清单。
2. 等人工确认。
3. 做现有项目分析。
4. 产出 spec。
5. 等人工确认。
6. 做复用判断。
7. 拆执行待办。
8. 等人工确认。
9. 进入实现、review 和 completed。

网页工作台只负责观察这些状态；确认、继续执行和 AI 交流仍在终端完成。

## 快速开始

初始化一个 run：

```bash
python3 scripts/dev_shelf_init_run.py \
  --project-name "demo project" \
  --request-summary "为现有项目增加一个小功能" \
  --requirement-confirmation docs/demo/requirement-confirmation.md \
  --task-type feature \
  --project-context existing_project \
  --requires-existing-project-analysis \
  --mode standard \
  --run-id run_demo_001 \
  --output runs/run_demo_001/run-state.json \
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

## 常用脚本

- `dev_shelf_init_run.py`：初始化 run-state。
- `dev_shelf_runner.py`：根据当前 run-state 生成下一轮 execution packet。
- `dev_shelf_router.py`：只计算下一步路由，不写文件。
- `dev_shelf_state_updater.py`：把事件写回 run-state。
- `dev_shelf_emit_event.py`：生成并可选择应用结构化事件。
- `dev_shelf_resume_run.py`：人工确认后从终端侧恢复推进。
- `dev_shelf_wait_for_confirmation.py`：等待确认事件写回。
- `dev_shelf_validate_run.py`：校验 run-state。

更多细节见 [scripts/README-zh.md](scripts/README-zh.md)。

## 测试

当前脚本测试使用 Python 标准库即可运行：

```bash
python3 -m unittest tests/test_wait_for_confirmation.py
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
- 产物预览
- 最新 execution packet

网页端不负责确认或驱动终端 agent。
