# playbooks 目录说明

这个目录用于存放流程手册。

它关注的不是某一个 skill 本身，而是**一类任务如何按顺序推进**。

## v1 收录原则

playbook 只收这类内容：

- 跨多个阶段的流程
- 需要组合 skill、模板和判断规则的任务
- 开发时经常重复出现的“推进顺序”

当前优先收录：

- `agent-new-project-intake-zh.md`
- `new-project-from-idea-zh.md`

## 使用建议

当你遇到下面这些情况时，先看 playbook：

- 想让 agent 通过对话启动一个新项目，而不是让人手动跑命令
- 想法刚出现，还没形成明确需求
- 不知道要先 spec 还是先写代码
- 想降低 AI 直接跳实现、忽略边界的风险
