# skills 目录说明

这个目录用于存放具体 skill。

每个子目录都应该是一本文档化程度足够高、能被 AI 直接调用的“技能书”。

## 一本合格的 skill 至少应包含

- 适用场景
- 不适用场景
- 推荐工作流
- 可复用边界
- 参考文件或代码模式

## 当前收录

### `dev-shelf-project`

适用于：

- 修改 dev-shelf 自身的 workflow、manifest、packet、event、run-state、template 或测试
- 需要快速了解仓库目录、核心流程、常用命令和长期禁区

不适用于：

- 替代当前任务的 spec / execution_todo / execution packet
- 记录某次任务的临时决策或人工确认结果

### `structured-llm-app`

适用于：

- 结构化输出 LLM 应用
- 需要 schema-first 设计的项目
- 希望先出 spec 再实现的项目

不适用于：

- 纯静态页面项目
- 普通业务后台但不涉及模型结构化输出的项目
- 只有一次性脚本需求的小任务

## 后续补充建议

下一批更值得补的是：

- 技术调研与选型 skill
- 测试与回归检查 skill
- 从现有项目抽取的 API 设计范式 skill
