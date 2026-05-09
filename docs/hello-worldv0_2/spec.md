# Spec：hello-worldv0.2 — dev-shelf 工作流按钮式介绍页

> 本 spec 基于已批准的[需求确认清单](./requirement-confirmation.md)和[现有项目分析](./existing-project-analysis.md)产出。
> 属于 spec 阶段（方案设计），不包含执行待办拆解。

## 1. 项目目标

- **解决什么问题**：对 dev-shelf 感兴趣的开发者需要快速理解 dev-shelf 的工作流程——它从需求出发，经历需求确认、spec、复用判断、执行待办、实现、review 到 completed 的完整治理链路，而不是一个模糊的"AI 帮你写代码"的印象。
- **面向谁**：对 dev-shelf 感兴趣但尚未深入使用的开发者或团队（潜在用户）。
- **用户最终得到什么结果**：一个可在浏览器打开的静态网页。页面核心区域是一组代表 dev-shelf 流程阶段的按钮；点击按钮后，页面展示该阶段的说明（做什么、输入什么、产出什么、是否需要人工确认、在链路中的位置）。

## 2. 任务范围

### 2.1 本期做什么

1. **dev-shelf 流程阶段按钮组（9 个阶段）**：
   - ① 需求草稿 (requirement draft)
   - ② 需求确认 (requirement confirmation) —— 含人工确认门禁
   - ③ 现有项目分析 (existing project analysis) —— 改造已有项目时必经阶段
   - ④ Spec (方案设计) —— 含人工确认门禁
   - ⑤ 复用判断 (reuse decision) —— 含人工确认门禁
   - ⑥ 执行待办 (execution todo) —— 含人工确认门禁
   - ⑦ 实现 (implementation)
   - ⑧ Review (复查)
   - ⑨ 完成 (completed / final summary)

2. **阶段说明展示**：点击按钮后，右侧详情面板展示该阶段的四类信息：
   - 该阶段做什么
   - 核心输入与产出
   - 是否需要人工确认（硬门禁）
   - 在整体链路中的位置（之前是什么、之后是什么）

3. **dev-shelf 定位概述**：页面顶部 Hero 区域用简短文案说明 dev-shelf 是什么——一个面向企业级 AI 编程的流程治理系统，负责流程约束、状态管理、人工门禁、产物归档与审计复核。

4. **剥离旧监控/项目监测语义**：移除"已完成/进行中/未开始/受阻"状态标签和项目监测叙事，替换为纯粹的流程阶段说明。

5. **更新页面标题和 Brand 文案**：
   - 页面 `<title>` 改为 `"dev-shelf 工作流介绍页"`
   - Header brand 改为 `"dev-shelf / 工作流介绍"`
   - Hero kicker 改为 dev-shelf 定位概述（见第 5 节）

### 2.2 本期不做什么

- 不接入后端或数据库（保持静态页定位）
- 不实现真实 dev-shelf 流程引擎（页面只是介绍，不是功能系统）
- 不引入登录、多用户、权限
- 不扩展为多页面站点
- 不加入复杂动画或重交互体验
- 不做中英文双语（本期只做中文）
- 不部署上线（本期按本地文件交付）
- 不增加"流程进度追踪"功能（不显示当前走到哪一步）
- 不增加 SEO、埋点、性能指标等非功能要求
- 不改动渲染架构（main.js 的 render → mount 流程保持不变）
- 不改动 CSS 布局系统和响应式断点

## 3. 技术形态

- **前端**：纯静态 HTML + CSS + vanilla JavaScript (ES module)。`index.html` 加载 `styles.css` 和 `src/main.js`，`main.js` 从 `src/content/site.js` 导入 `pageContent` 对象渲染完整 DOM。
- **后端**：无。
- **存储**：无持久化存储。所有内容内嵌在 `src/content/site.js` 的静态对象中。
- **LLM 集成方式**：无。页面运行时不需要调用任何模型——内容完全由人工确认后的静态数据驱动。
- **文件处理方式**：无文件上传或处理。页面为只读展示。

## 4. 业务边界

### 4.1 模型负责什么

本期不涉及模型判断。所有页面内容由人工编写和确认。

### 4.2 模型不负责什么

本期全部由程序规则完成，不涉及模型判断：

- 内容渲染与展示
- 按钮点击切换交互
- 数据校验（标题非空、区块 id 唯一等）
- CSS 样式与响应式布局

## 5. 页面或流程形态

### 5.1 页面整体结构（从上到下）

```
┌─────────────────────────────┐
│  Header (sticky)            │
│  brand: "dev-shelf / 工作流介绍" │
│  锚点导航链接                │
├─────────────────────────────┤
│  Hero 区域                   │
│  kicker: dev-shelf 定位概述  │
│  h1: 页面标题                │
│  subtitle: 副标题            │
│  intro: dev-shelf 简介       │
│  highlights × 3: 核心能力卡片 │
├─────────────────────────────┤
│  Section 1: "dev-shelf 是什么" │
│  简述 dev-shelf 的企业级定位  │
├─────────────────────────────┤
│  Section 2: "工作流阶段"      │
│  ┌──────────┬──────────────┐│
│  │ 左侧按钮  │  右侧详情面板  ││
│  │ 列表     │               ││
│  │ ① xxx   │  阶段名称      ││
│  │ ② xxx   │  做什么        ││
│  │ ③ xxx   │  输入/产出     ││
│  │ ...     │  人工门禁      ││
│  │         │  链路位置      ││
│  │         │  补充说明      ││
│  └──────────┴──────────────┘│
├─────────────────────────────┤
│  Section 3: "本期边界说明"    │
│  不做什么（3 条）            │
├─────────────────────────────┤
│  Section 4: "补充信息"        │
│  后续扩展说明                │
├─────────────────────────────┤
│  Footer                      │
│  页脚说明文字                │
└─────────────────────────────┘
```

### 5.2 关键交互

1. **用户打开页面** → 页面渲染完成，流程阶段区块默认选中第一个阶段（① 需求草稿），右侧展示其说明。
2. **用户点击左侧某阶段按钮** → 该按钮高亮（`.is-active`），其他按钮取消高亮；右侧详情面板切换为该阶段的说明内容。
3. **用户点击 Header 锚点链接** → 页面平滑滚动到对应 section。

交互形式维持当前"左侧按钮列表 + 右侧详情面板"模式（需求确认清单待确认项 #3 暂按现状假设，如确认后需调整形式再修改）。

### 5.3 任务流转顺序

不适用——本页是静态介绍页，不承载真实任务流转。阶段按钮仅用于展示说明，不具有实际流程推进功能。

## 6. 数据结构

### 6.1 核心实体：`pageContent`

这是页面渲染的唯一数据源，位于 `src/content/site.js`，导出为 `export const pageContent`。

**顶层字段：**

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `title` | string | ✅ | 页面标题，同时设为 `<title>` |
| `subtitle` | string | ✅ | Hero 副标题 |
| `intro` | string | ✅ | Hero 简介文字（dev-shelf 定位概述） |
| `highlights` | array | ✅ | Hero 区域的 3 个高亮卡片 |
| `sections` | array | ✅ | 页面内容区块，至少 3 个 |
| `footerNote` | string | ✅ | 页脚说明文字 |

### 6.2 核心实体：`highlights[]`

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `title` | string | ✅ | 卡片标题 |
| `description` | string | ✅ | 卡片说明文字 |

### 6.3 核心实体：`sections[]`

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `id` | string | ✅ | 唯一标识，作为锚点 id 和 CSS id。`process-overview` 为流程区块保留 id |
| `title` | string | ✅ | 区块标题 |
| `eyebrow` | string | ❌ | 区块上方小标签 |
| `description` | string | ✅ | 区块描述文字 |
| `steps` | array | ❌ | 仅 `id === 'process-overview'` 时使用 |
| `bullets` | array | ❌ | 要点列表 |
| `links` | array | ❌ | 链接列表 |

### 6.4 核心实体：`steps[]`（流程阶段——本次重点改造）

**旧结构（将被替换）：**

```js
{
  id: string,
  title: string,
  description: string,
  status: 'not-started' | 'in-progress' | 'completed' | 'blocked',
  statusLabel: string,
  statusDescription: string,
  detail: string,    // optional
  isDefault: boolean // optional
}
```

**新结构：**

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `id` | string | ✅ | 阶段唯一标识，如 `requirement-draft` |
| `title` | string | ✅ | 阶段名称（按钮标题），如"需求草稿" |
| `summary` | string | ✅ | 按钮上的简短摘要（原 `description`，一行概括） |
| `what` | string | ✅ | 该阶段做什么（详情面板主描述） |
| `inputs` | string | ✅ | 核心输入 |
| `outputs` | string | ✅ | 核心产出 |
| `hasGate` | boolean | ✅ | 是否需要人工确认（硬门禁），`true` / `false` |
| `before` | string | ✅ | 在链路中的前一阶段名称或"无" |
| `after` | string | ✅ | 在链路中的后一阶段名称或"无" |
| `detail` | string | ❌ | 补充说明（可选） |
| `isDefault` | boolean | ❌ | 是否默认选中，至多一个为 `true` |

**字段变更总结：**

| 旧字段 | 处理方式 |
| --- | --- |
| `status` | **移除**。不再表达项目进度状态 |
| `statusLabel` | **移除**。状态标签不再需要 |
| `statusDescription` | **移除**。状态描述不再需要 |
| `description` | **重命名为 `summary`**，语义改为按钮摘要（非详情面板内容） |
| （新增）`what` | 该阶段做什么 |
| （新增）`inputs` | 核心输入 |
| （新增）`outputs` | 核心产出 |
| （新增）`hasGate` | 是否含人工门禁 |
| （新增）`before` | 前序阶段 |
| （新增）`after` | 后序阶段 |

### 6.5 是否持久化

否。所有数据内嵌在 `src/content/site.js` 的静态对象中，无数据库、无 localStorage、无 sessionStorage。

### 6.6 命名约束

- `id`：小写字母 + 连字符，语义化英文
- 所有文案字段：中文
- `pageContent` 导出名不变，保持向后兼容

## 7. API 设计

无——本期为纯静态页，不涉及后端 API 或远程接口调用。

## 8. 校验规则

### 8.1 程序侧基础校验（`validateContent()`）

所有校验在 `mount()` 调用渲染前执行，校验失败直接 `throw`。

| # | 校验项 | 规则 |
| --- | --- | --- |
| 1 | 主标题非空 | `pageContent.title` 必须为非空字符串 |
| 2 | 区块数量 | `pageContent.sections` 至少 3 个 |
| 3 | 区块 id 唯一 | 每个 `section.id` 非空且全局不重复 |
| 4 | 流程区块存在 | 必须存在 `id === 'process-overview'` 的 section |
| 5 | 流程步骤数量 | `process-overview.steps` 至少 1 个 |
| 6 | 步骤字段完整 | 每个步骤的 `id`、`title`、`summary`、`what`、`inputs`、`outputs`、`before`、`after` 必须为非空字符串；`hasGate` 必须为 boolean |
| 7 | 步骤 id 唯一 | 每个 `step.id` 在步骤数组中不重复 |
| 8 | `isDefault` 数量 | 至多一个步骤标记为 `isDefault: true` |
| 9 | `detail` 类型 | 如果存在，必须为 string |
| 10 | 链接格式 | 如有 `links[]`，每个 `href` 必须以 `#` 或 `http` 开头 |
| 11 | 挂载节点存在 | `document.querySelector('#app')` 必须返回非空元素 |

**旧校验移除项：**

| 移除项 | 原因 |
| --- | --- |
| `PROCESS_STATUS_VALUES.has(step.status)` | 不再使用 status 字段 |
| 步骤 `statusLabel` 非空校验 | 不再使用 statusLabel 字段 |
| 步骤 `statusDescription` 非空校验 | 不再使用 statusDescription 字段 |

**旧常量移除项：**

| 移除项 | 原因 |
| --- | --- |
| `PROCESS_STATUS_LABELS` | 状态标签不再使用 |
| `PROCESS_STATUS_VALUES` | 状态值枚举不再使用 |

### 8.2 模型侧语义判断

无——本期不涉及模型调用。

## 9. 模型输出结构

无——本期不涉及模型输出。所有内容由人工编写。

## 10. Prompt 约束

无——本期不涉及 prompt。

## 11. 服务层设计

无——本期为纯静态页，不涉及服务层。

## 12. 项目结构

### 12.1 最终目录结构

```
hello-world/
  index.html               # 浏览器入口（<title> 和 <meta> 文案更新）
  styles.css               # 全局样式（移除状态徽章样式，保留布局和变量）
  README.md                # 项目说明（execution_todo 阶段更新）
  src/
    main.js                # 应用入口：校验 → 渲染 → 交互绑定（渲染逻辑调整）
    content/
      site.js              # 内容数据对象：pageContent（内容完全替换）
```

本次改造不新增文件，不新增目录。仅在已有 5 个文件中做内容替换和局部逻辑调整。

### 12.2 各文件改动概要

| 文件 | 改动类型 | 改动说明 |
| --- | --- | --- |
| `src/content/site.js` | **内容完全替换** | `pageContent` 对象替换为新内容：标题、副标题、简介、highlights、sections（含新的 9 阶段 steps 数据） |
| `src/main.js` | **局部调整** | ① 移除 `PROCESS_STATUS_LABELS` 和 `PROCESS_STATUS_VALUES` 常量；② 调整 `validateProcessSteps()` 校验规则（移除 status 相关校验，新增新字段校验）；③ 调整 `renderProcessDetail()` 渲染模版（从"状态标签 + 当前状态区块"改为"阶段说明四类信息"）；④ 调整 `renderProcessOverview()` 按钮渲染（按钮右侧从状态徽章改为门禁标识） |
| `styles.css` | **局部调整** | ① 移除 `.process-status-badge.is-*` 四套状态徽章样式；② 新增门禁标识样式（如 `.gate-indicator`）；③ 调整 `.process-detail-meta` 和 `.process-detail-card` 内容区域样式；④ 保留所有 CSS 自定义属性变量；⑤ 保留布局系统和响应式断点 |
| `index.html` | **文案微调** | `<title>` 改为 `"dev-shelf 工作流介绍页"`；`<meta name="description">` 更新为对应文案 |
| `README.md` | **execution_todo 阶段更新** | 实现完成后更新实现摘要和验证步骤（不在 spec 阶段改动） |

## 13. 开发顺序

按从数据层到展示层、从内容到交互的顺序推进：

1. **更新 `src/content/site.js`**：编写新的 `pageContent` 对象。
   - 先确定顶层字段（title, subtitle, intro, highlights, footerNote）
   - 再编写 9 个阶段的完整说明文案（what, inputs, outputs, hasGate, before, after）
   - 最后组装完整的 pageContent 并导出

2. **调整 `src/main.js` 校验逻辑**：
   - 移除 `PROCESS_STATUS_LABELS` 和 `PROCESS_STATUS_VALUES` 常量
   - 调整 `validateProcessSteps()` 校验规则匹配新字段
   - 确保校验在渲染前可正常通过

3. **调整 `src/main.js` 渲染逻辑**：
   - 调整 `renderProcessOverview()`：按钮右侧改为门禁标识（替代状态徽章）
   - 重写 `renderProcessDetail()` 详情面板模版：展示 what / inputs / outputs / hasGate / before / after / detail
   - 调整 Hero 区域 kicker 文案从 `pageContent.intro` 或新增字段渲染
   - 确保 `renderHero()` 和其他渲染函数与新的 pageContent 结构兼容

4. **调整 `styles.css`**：
   - 移除 `.process-status-badge.is-*` 四套状态徽章样式
   - 新增门禁标识样式类
   - 调整详情面板内容区块样式以适配新字段布局
   - 在浏览器中验证响应式断点（820px、560px）下布局正常

5. **更新 `index.html`**：更新 `<title>` 和 `<meta name="description">`

6. **手工验证**：
   - 打开 `index.html`，检查页面渲染是否完整
   - 逐一点击 9 个流程阶段按钮，确认详情面板内容正确切换
   - 检查默认步骤是否正确选中（① 需求草稿）
   - 检查门禁标识是否正确显示
   - 在 820px 和 560px 断点下检查布局
   - 检查控制台无 JavaScript 异常

7. **更新 `README.md`**（execution_todo 阶段）：记录实现结果和手工验证步骤

## 14. 风险与待确认项

### 14.1 当前还不确定什么

| # | 待确认项 | 来源 | 对本方案的影响 |
| --- | --- | --- | --- |
| 1 | **流程阶段的最终列表**：9 个阶段是否完整，是否需要合并或调整 | 需求确认清单 #1 | 如果阶段数量或命名变更，需同步修改 `site.js` 中的 steps 数组和每个阶段的 before/after |
| 2 | **"现有项目分析"是否纳入展示** | 需求确认清单 #2 | 本方案按"纳入"设计（作为第 ③ 阶段），如果不纳入则需从 steps 中移除并更新序号和 before/after |
| 3 | **交互形式的确认**：维持左侧按钮 + 右侧面板，还是改为时间线/折叠面板/Tab | 需求确认清单 #3 | 本方案按"维持当前模式"设计。如需改为其他形式，渲染逻辑（renderProcessOverview / renderSection）需重写 |
| 4 | **dev-shelf 定位表述**：是否引用 CORE-PHILOSOPHY 原文 | 需求确认清单 #4 | 本方案按自行概括设计，措辞基于 CORE-PHILOSOPHY-v0.2-zh.md 归纳。如需引用原文，Hero intro 文案需更换 |
| 5 | **页面标题和 Brand 文案** | 需求确认清单 #5 | 本方案暂定为 `"dev-shelf 工作流介绍页"` 和 `"dev-shelf / 工作流介绍"`。如需调整为其他表述，index.html 和 site.js 同步更新 |
| 6 | **CSS 状态样式保留范围** | 需求确认清单 #6 | 本方案按"移除状态徽章样式、保留变量和布局"设计。如需保留部分状态样式或全部清理，styles.css 改动范围需调整 |
| 7 | **门禁信息的视觉表达** | 现有项目分析 #8 | 本方案建议：按钮右侧用门禁标识图标/标签替代旧状态徽章（如 `🔒 需确认` / `— 无门禁`）。具体视觉设计需在实现阶段确认 |
| 8 | **9 个阶段的具体说明文案** | 本阶段 | 每个阶段的 what / inputs / outputs / before / after 文案需人工编写。本 spec 不包含完整文案，仅在 site.js 实现阶段产出 |

### 14.2 哪些假设可能推翻当前方案

| # | 假设 | 如果被推翻 |
| --- | --- | --- |
| 1 | **交互形式维持"左侧按钮 + 右侧面板"** | 如改为时间线、折叠面板或 Tab，`main.js` 中 `renderProcessOverview()`、`renderProcessDetail()`、`renderSection()` 和 `bindProcessInteractions()` 均需重写，CSS 中的 `.process-overview` 网格布局也需重做。影响面较大 |
| 2 | **阶段数量为 9 个** | 如果阶段合并（如 "需求草稿 + 需求确认" 合并为一个），或新增阶段，steps 数组和 before/after 链路关系需要调整 |
| 3 | **不改变渲染架构** | 如果需求要求改用框架（React/Vue）或构建工具，整个 main.js 和 index.html 的加载方式需推翻重来，远超当前范围 |
| 4 | **门禁标识不走颜色语义** | 如果最终要求门禁标识也带颜色（如红色表示有门禁、绿色表示无），需要新增 CSS 变量和样式类；这与当前"剥离状态颜色"的方向可能冲突 |

---

> **阶段说明**
>
> - 本 spec 处于"方案设计"阶段，描述了从现有代码到目标页面的完整改造方案。
> - 风险与待确认项（第 14 节）需要在进入 execution_todo 之前获得人工确认。
> - 本 spec 经人工确认通过后，方可进入复用判断和 execution_todo 阶段。
> - 关于 dev-shelf 的详细定义，参见 `/home/hyc/projects/dev-shelf/CORE-PHILOSOPHY-v0.2-zh.md`。
