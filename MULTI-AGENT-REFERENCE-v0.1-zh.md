# dev-shelf 多智能体协作设想 v0.1

## 1. 说明

这份文档是一个**参考性设想**，用于帮助后续思考 `dev-shelf` 在多智能体协作场景下应如何发挥作用。

它**不是当前实现计划**，也**不是当前版本承诺**。

当前主线仍然是：

```text
先把单智能体场景做稳。
先把情景路由、人工确认、自动继续、工作台体验做好。
```

这份文档只回答一个问题：

```text
如果未来 dev-shelf 扩展到多智能体协作，它应该如何工作，才能仍然保持可控、可审计、可复核。
```

## 2. 为什么要提前想多智能体

当前单智能体已经能覆盖很多真实开发任务，但如果未来进入更复杂的企业级 AI 编程场景，会自然出现下面这些需求：

- 一个 agent 负责总控
- 多个 agent 并行处理子任务
- 一个 agent 做旧项目分析
- 一个 agent 做前端改造
- 一个 agent 做测试或验证
- 最后由一个 agent 汇总结果、提交人工确认

一旦进入这种形态，`dev-shelf` 不能只停留在：

- 一个 `run`
- 一个执行者
- 一个确认链

它必须继续回答：

- 谁在负责当前主任务
- 谁在做哪个子任务
- 谁可以触发人工确认
- 谁可以在确认后继续推进
- 哪些结果是局部结果，哪些是全局结论
- 发生问题时，能不能回溯到具体 agent 和具体任务

所以多智能体版本的 `dev-shelf`，本质上不是“再多几个 agent 就好”，而是：

```text
让多智能体协作仍然处于企业级流程治理之下。
```

## 3. 核心原则

### 3.1 Lead-agent 持有全局上下文

多智能体场景下，必须有一个 `lead-agent` 负责主 run。

它负责：

- 解释当前任务目标
- 维护全局 `run-state`
- 决定是否拆分子任务
- 汇总 sub-agent 结果
- 触发人工确认
- 人工确认后继续推进
- 形成最终 review 和 summary

`lead-agent` 是主 run 的责任承担者。

### 3.2 Sub-agent 只处理局部任务

`sub-agent` 不应直接掌管整个 run。

它更适合做：

- 旧项目入口分析
- 某一层代码实现
- 某个模块改造
- 某组测试补齐
- 某段 UI 微调
- 某类验证或排查

`sub-agent` 的职责是：

```text
接收清晰子任务
-> 产出局部结果
-> 回交给 lead-agent
```

它不应该默认持有全局恢复权，也不应该直接把整轮任务推进到下一个全局阶段。

### 3.3 人工确认默认由 lead-agent 统一对接

多智能体下最危险的一种情况是：

- A agent 提一个确认
- B agent 再提一个确认
- C agent 又提一个确认
- 开发者被多个 agent 分别拉去确认不同局部结论

这会让流程边界迅速失控。

更合理的规则是：

```text
局部结果可以由 sub-agent 提交，
但需要人工确认的全局产物，默认由 lead-agent 统一汇总并对接。
```

也就是说：

- `sub-agent` 可以提建议
- `lead-agent` 决定哪些建议进入全局产物
- 人工确认确认的是全局结论，而不是零散局部片段

### 3.4 恢复权不应分散

单智能体时，恢复动作很简单：

```text
等待人工确认
-> 确认写回
-> 当前执行终端继续
```

多智能体时不能默认让每个 agent 都去监听同一个确认。

否则会出现：

- 多个 agent 同时等待同一个 gate
- 确认后多个 agent 同时恢复
- 状态写回互相踩踏
- 不知道谁有权继续推进主流程

更合理的规则是：

```text
人工确认后的恢复默认由 lead-agent 或调度层统一决定。
```

### 3.5 审计粒度必须从 run 扩展到 task

单智能体时，很多审计问题只要看到 run 级别就够。

多智能体时不够了，必须知道：

- 哪个子任务是谁做的
- 哪个结论来自哪个 agent
- 哪个局部结果被采纳了
- 哪个局部结果被丢弃了
- 某次错误是谁引入的

所以多智能体版 `dev-shelf` 不能只有：

- `run`
- `event`
- `artifact`

还必须逐步引入：

- `task`
- `subtask`
- `agent identity`
- `ownership`

## 4. 建议的角色模型

### 4.1 Lead-agent

负责：

- 持有主 run
- 理解目标
- 进行场景判断和 lane 判断
- 派发任务
- 汇总结果
- 提交人工确认
- 确认后恢复推进
- 形成 review / final summary

### 4.2 Sub-agent

负责：

- 完成明确子任务
- 读取局部上下文
- 产出局部 artifact
- 返回结果和风险说明

不负责：

- 直接改变全局阶段
- 跳过人工确认
- 自行结束整个 run

### 4.3 Scheduler / Orchestrator

在更成熟阶段，`dev-shelf` 需要一个调度层。

它负责：

- 维护 agent 与 task 的映射
- 跟踪哪些子任务在执行
- 跟踪哪些子任务已完成
- 处理确认后的恢复路由
- 避免多个 agent 争抢同一恢复权

在早期阶段，这个角色可以先由 `lead-agent` 兼职承担。

## 5. 建议的数据层扩展

如果未来进入多智能体协作，建议在现有模型上扩展下面这些对象。

### 5.1 主 run

仍然保留：

- `run-state`
- `history`
- `artifacts`
- `human_gates`
- `metrics`

主 run 表示一次完整任务的全局事实。

### 5.2 task / subtask

建议新增任务层：

```text
run
  -> task_001
  -> task_002
  -> task_003
```

每个 task 至少应记录：

- `task_id`
- `parent_run_id`
- `title`
- `owner_agent_id`
- `status`
- `input_refs`
- `output_refs`
- `depends_on`

这样多智能体协作才真正可追踪。

### 5.3 agent identity

建议在事件和任务里显式加入：

- `agent_id`
- `agent_role`

例如：

- `lead`
- `subagent_frontend`
- `subagent_backend`
- `subagent_analysis`

否则审计里所有 AI 都只显示成 `actor = ai`，后续几乎无法复盘。

### 5.4 ownership

建议增加“任务归属”的概念：

- 哪个 task 当前由哪个 agent 持有
- 哪个 gate 的恢复权属于哪个 agent 或 lead

这件事在多智能体下非常重要，因为它直接决定：

- 谁该继续
- 谁该暂停
- 谁有权写回下一步状态

## 6. 多智能体下 dev-shelf 的推荐工作方式

建议的工作流如下：

```text
需求进入
-> lead-agent 做情景判断与 lane 判断
-> lead-agent 决定是否拆分任务
-> sub-agent 并行处理局部任务
-> 局部结果回交 lead-agent
-> lead-agent 汇总成全局产物
-> 进入人工确认
-> 确认后由 lead-agent / 调度层恢复
-> 继续下一阶段
-> review
-> completed
```

### 6.1 任务进入

由 `lead-agent` 负责：

- 判断当前任务是 `strict / standard / light / patch`
- 判断是否值得拆分
- 判断哪些部分需要并行

### 6.2 拆分阶段

如果值得拆分，`lead-agent` 不直接把整个 run 交给 sub-agent，而是拆成局部任务。

例如：

- `task_analysis_existing_project`
- `task_frontend_ui_change`
- `task_backend_api_review`
- `task_test_and_validation`

### 6.3 局部执行阶段

`sub-agent` 各自处理自己的 task，只提交局部产物，例如：

- 模块分析结果
- 局部实现方案
- 局部代码变更说明
- 局部验证结果

### 6.4 汇总阶段

`lead-agent` 把局部结果整理成全局产物。

例如：

- 统一 spec
- 统一 execution_todo
- 统一 review proposal

### 6.5 人工确认阶段

开发者面对的是 `lead-agent` 汇总后的确认项，而不是多个 sub-agent 的碎片化确认请求。

### 6.6 恢复阶段

确认写回后，应由 `lead-agent` 或调度层统一恢复主流程，而不是默认唤醒所有 sub-agent。

## 7. 多智能体下的人工确认模型

建议把 gate 分成两类：

### 7.1 全局 gate

由 `lead-agent` 汇总后发起，例如：

- 需求确认
- 现有项目分析确认
- spec 确认
- 复用判断确认
- 执行待办确认

### 7.2 局部 gate

仅在必要时由某个局部任务触发，例如：

- 单个高风险 SQL 修改
- 单个权限改动
- 单个对外接口兼容性确认

但即使存在局部 gate，也建议仍由 `lead-agent` 汇总后再对接开发者，而不是让 sub-agent 直接对人发起确认。

## 8. 审计和中间产物应该如何保留

多智能体场景下，中间产物不应减少，反而应更明确分层。

### 8.1 全局产物

仍然保留：

- `requirement_confirmation`
- `existing_project_analysis`
- `spec`
- `reuse_decision`
- `execution_todo`
- `review_report`
- `final_summary`

这些是最终需要给人阅读和确认的产物。

### 8.2 局部产物

建议新增或保留：

- `task_brief`
- `task_result`
- `task_validation`
- `task_risk_note`
- `merge_proposal`

这些不是每次都需要直接暴露给开发者，但需要留作内部审计和复盘。

### 8.3 审计目标

理想状态下，未来应能回答：

- 这个 run 中有哪些子任务
- 每个子任务归谁负责
- 哪个局部结果进入了全局 spec
- 哪个确认是基于哪些局部结果做出的
- 哪个 agent 在确认后被恢复

## 9. 多智能体工作台应展示什么

如果未来 workbench 进入多智能体阶段，建议逐步增加：

- 当前 `lead-agent`
- 当前活动 sub-agent 列表
- 子任务状态列表
- 全局 gate 与局部 gate 区分
- 每个局部产物与最终产物的关联关系
- 当前恢复权属于谁

但第一阶段不需要一次做满。

## 10. 不建议的做法

未来如果真的上多智能体，建议避免下面这些模式：

### 10.1 所有 agent 共享同一个等待逻辑

不要让多个 agent 同时监听同一个全局确认。

### 10.2 sub-agent 直接推进主流程

sub-agent 应提交结果，不应默认拥有全局阶段推进权。

### 10.3 多个 agent 直接写同一个主 run-state

主 run-state 应由 lead-agent 或调度层统一维护，避免写入冲突和审计混乱。

### 10.4 人工确认分散暴露

不要让开发者面对多个 agent 的并行确认请求。

### 10.5 审计仍然只有 `actor = ai`

多智能体下必须能区分具体 agent 身份。

## 11. 推荐演进路径

### 阶段 A：单智能体做稳

当前阶段重点：

- 情景路由
- lane 选择
- 人工确认
- 终端自动继续
- 工作台体验

### 阶段 B：Lead + Worker

下一阶段如果要扩：

- 引入 `lead-agent`
- 引入有限数量 `sub-agent`
- 但只有 lead 负责全局 gate 与恢复

这是最推荐的第一代多智能体结构。

### 阶段 C：调度层

再往后才考虑：

- task queue
- ownership lock
- selective resume
- branch cancellation
- 并行依赖图

## 12. 与当前主线的关系

这份设想不改变当前主线。

当前最重要的仍然是：

- 完成单智能体场景
- 把情景分类、lane 和路由做清楚
- 把人工确认、自动继续、自动刷新、工作台可读性做好

多智能体版本只是一个未来方向。

因此，当前的实际策略应该是：

```text
多智能体作为架构参考保留。
单智能体作为当前产品主线推进。
```

## 13. 一句话结论

如果未来 `dev-shelf` 扩展到多智能体，它最重要的作用不是“让更多 agent 一起写代码”，而是：

```text
让多智能体协作仍然处于可控、可审计、可复核的企业级开发流程之内。
```

