# structured-llm-app 使用说明（中文）

这份文档是给人看的中文版说明，用来解释 `/home/hyc/projects/dev-shelf/skills/structured-llm-app` 这个目录是干什么的、什么时候用、怎么用。

它不是给 AI 直接加载的技能文件；真正给 AI 使用的是同目录下的 `SKILL.md`。

## 这个目录是做什么的

`structured-llm-app` 是一本聚焦“结构化输出 LLM 应用开发”的参考技能书。

它的目标不是直接给项目运行时复用，而是给后续 AI 辅助开发提供一个稳定参考，让 AI：

- 优先参考你认可的工程分层
- 优先参考你认可的配置方式
- 优先参考你认可的 LLM 结构化输出接法
- 在真正写代码前，先按你的习惯输出一份 spec

简单说，它是你自己的“AI 编程参考底座”。

## 适合在什么场景使用

这个目录适合在下面这些场景中使用：

- 要开始一个新的 LLM 项目时
- 要开始一个新功能，但还没整理清楚 spec 时
- 想让 AI 先参考既有代码风格，再输出设计文档时
- 想复用之前项目里的共性代码模式时
- 想让 AI 判断“哪些可以复用、哪些不要硬套”时

## 当前沉淀了哪些内容

### 1. `SKILL.md`

这是给 AI 使用的正式技能入口。

里面规定了一个推荐流程：

1. 先读真实需求
2. 先参考 `spec-template.md` 输出 spec
3. 再参考 `llm-project-pattern.md` 决定项目分层
4. 再参考 `settings-pattern.py` 和 `llm-client-pattern.py` 复用代码模式
5. 如果参考模式不适合当前需求，要明确指出哪些可复用、哪些不可复用

### 2. `references/spec-template.md`

这是一份通用 spec 模板。

适合让 AI 在正式写代码前，先按统一结构输出需求规格说明，包括：

- 项目目标
- 技术栈
- 业务边界
- 数据结构
- 接口设计
- 校验规则
- 模型输出 schema
- prompt 规则
- 服务层设计
- 项目结构
- 开发顺序

### 3. `references/llm-project-pattern.md`

这份文档用于说明你偏好的 LLM 项目分层方式。

重点强调：

- `config/settings.py` 负责环境变量与配置加载
- `schemas/` 负责 Pydantic 契约
- `prompts/` 负责 prompt 文本组织
- `services/llm_client.py` 负责模型调用抽象
- `services/domain_service.py` 负责业务流程
- `api/` 只负责接参数、调服务、回响应

### 4. `references/settings-pattern.py`

这是一个配置读取范例，体现了你偏好的写法：

- 用 `.env` 统一管理配置
- 用 dataclass 表达 settings
- provider 通用配置优先
- provider 专属配置做兼容回退
- 内置 MySQL URL 拼接逻辑

### 5. `references/llm-client-pattern.py`

这是结构化输出 LLM 客户端的范例。

重点体现：

- 使用 `Protocol` 约束统一接口
- 使用 `BaseStructuredLLMClient` 屏蔽 provider 差异
- 使用 `with_structured_output(schema)` 做结构化输出
- 通过工厂函数返回当前 provider 对应的客户端

## 这套参考库的核心理念

### 1. 先出 spec，再写代码

如果需求还没稳定，优先让 AI 先输出 spec，不要直接写代码。

### 2. 复用的是“基础设施层”，不是所有业务代码

优先复用这些：

- settings 读取模式
- provider 配置回退模式
- llm_client 抽象模式
- structured output 使用方式
- prompt 与 service 的分层思路

不要盲目复用这些：

- 具体业务字段
- 具体业务 service
- 具体页面布局
- 某个项目里非常业务化的 prompt 文本

### 3. 先判断是否适合复用，再决定怎么复用

不是所有项目都要照搬参考目录。

正确用法是：

- 先看真实需求
- 再看参考目录里哪些部分有价值
- 最后由 AI 明确说明：
  - 哪些可以直接参考
  - 哪些只能参考思路
  - 哪些当前不适用

## 推荐使用方式

后续你给 AI 发需求时，可以这样说：

### 用法 1：先出 spec

“请参考 `/home/hyc/projects/dev-shelf/skills/structured-llm-app` 目录，结合我的需求，先输出一份 spec，不要直接写代码。”

### 用法 2：按参考风格实现

“请参考 `/home/hyc/projects/dev-shelf/skills/structured-llm-app` 目录里的 settings 和 llm_client 分层方式，按刚确认的 spec 开始实现。”

### 用法 3：先判断哪些可复用

“请先参考 `/home/hyc/projects/dev-shelf/skills/structured-llm-app` 目录，说明哪些模式适合当前项目复用，哪些不适合，再给出实现方案。”

## 后续建议怎么演进

这份目录现在只是第一版，后续可以继续补充：

- 从 `ai-resume` 和 `photo-check` 中继续挑选高质量代码范例
- 补充更多 prompt 模板
- 补充 API 设计模式
- 补充前后端联动模式
- 补充异常处理和日志模式

如果后续沉淀足够稳定，还可以继续往下演化成更完整的私有技能库，例如：

```text
dev-style-skill/
├─ SKILL.md
├─ SKILL-zh.md
├─ references/
├─ prompts/
├─ assets/
└─ scripts/
```

## 一句话总结

这不是一个普通代码目录，而是你自己的“AI 编程参考风格库”。

它的价值不在于直接运行，而在于让 AI 在真正开始干活之前，先站到你认可的工程方法和代码风格上。
