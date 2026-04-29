# templates 目录说明

这个目录用于存放高复用的通用模板。

模板的作用不是替代思考，而是降低 AI 输出漂移，确保每次都先把关键问题写全。

## 当前模板分层

### 需求梳理层

用于把原始想法整理成较清楚的需求输入：

- `requirements-drafting-template-zh.md`

### 需求确认层

用于在进入书库前，确认这版需求是否已经适合拿去讨论，或者已经可以继续推进：

- `requirement-confirmation-checklist-zh.md`

### 阶段边界说明

用于区分“需求确认 / spec / 待办”分别该写什么：

- `requirement-vs-spec-vs-todo-zh.md`

### 进入书架后的推进层

用于在需求确认后，继续推进开发：

- `existing-project-analysis-template-zh.md`
- `spec-template-zh.md`
- `reuse-decision-template-zh.md`
- `implementation-plan-template-zh.md`
- `execution-todo-template-zh.md`
- `execution-todo-json-template-zh.md`

## 模板使用顺序

建议按这个顺序使用：

1. 先用 `requirements-drafting-template-zh.md` 梳理原始需求
2. 再用 `requirement-confirmation-checklist-zh.md` 产出讨论用确认清单
3. 如有边界混淆，再查看 `requirement-vs-spec-vs-todo-zh.md`
4. 由开发者决定是否先组内讨论
5. 需求确认后，再进入 `dev-shelf`
6. 如果是现有项目改造，先用 `existing-project-analysis-template-zh.md` 分析旧系统
7. 再产出 spec 和复用判断
8. 再用 `execution-todo-template-zh.md` 拆执行待办，并用 `execution-todo-json-template-zh.md` 同步机器可读 companion
9. 最后再进入开发实现

## 模板使用规则

适合模板化的内容：

- 明显跨项目复用的文档结构
- 需要 AI 重复稳定输出的中间产物
- 用来约束开发顺序和边界判断的文档

不建议模板化的内容：

- 单次业务细节
- 高度依赖上下文的产品文案
- 只适用于某一个页面的实现说明
