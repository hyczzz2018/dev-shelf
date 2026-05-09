# 复用判断：hello-worldv0.2 — dev-shelf 工作流按钮式介绍页

> 本复用判断基于已批准的[需求确认清单](./requirement-confirmation.md)、[Spec](./spec.md)和[现有项目分析](./existing-project-analysis.md)产出。
> 按照 `reuse-decision-template-zh.md` 模板组织，明确可直接复用、只能参考和明确不能复用的部分。

## 1. 当前需求简述

- **这次要做什么**：将 hello-world 页面从"hello-world 项目自身的开发流程演示（带已完成/进行中/未开始/受阻状态标签）"改为"dev-shelf 工作流程介绍页"。核心变更：① 替换页面内容对象（site.js 中的 pageContent）的所有文案和阶段数据；② 调整渲染逻辑，从展示"项目进度状态"改为展示"dev-shelf 流程阶段说明（做什么、输入/产出、是否有硬门禁、在链路中的位置）"；③ 移除状态标签系统和对应的 CSS 状态徽章样式。
- **和历史项目最像的点是什么**：历史项目（当前 hello-world）已经有一套完整的渲染架构（site.js → main.js → DOM），其中左侧按钮列表 + 右侧详情面板的交互模式、事件委托的点击切换逻辑、结构化内容对象的校验-渲染管线，都是本次可直接复用的基础设施。

## 2. 可直接复用的部分

以下部分跨项目稳定成立，改动仅限于数据输入或局部字段调整，不涉及逻辑重写。

### 2.1 渲染架构（完整复用）

| 可复用项 | 位置 | 复用方式 | 说明 |
| --- | --- | --- | --- |
| `mount()` | `src/main.js` | **直接复用，零改动** | 校验 → 设置 title → 渲染到 `#app` → 绑定交互的完整管线不变 |
| `renderApp()` | `src/main.js` | **直接复用** | Header + Hero + Sections + Footer 的顶层 DOM 结构不变。brand 文案从 `"dev-shelf / 单页介绍"` 改为 `"dev-shelf / 工作流介绍"` 属于字符串字面量替换，不改变渲染函数结构 |
| `renderHero()` | `src/main.js` | **复用结构，替换输入** | Hero 卡片布局（kicker + h1 + subtitle + intro + highlights 网格）完全不变。仅需将硬编码的 `"首版静态介绍页"` kicker 改为从 `pageContent.intro` 或新增字段渲染 |
| `renderSection()` | `src/main.js` | **直接复用** | Section 通用渲染（eyebrow + title + description + bullets + links）和 `process-overview` 分支判断逻辑不变 |
| `renderProcessOverview()` | `src/main.js` | **结构复用，局部调整** | 左侧按钮列表的 DOM 结构（序号 + 标题 + 摘要 + 右侧标识）复用。仅需将第三步（状态徽章 `process-status-badge`）替换为门禁标识，其余不变 |
| `renderProcessDetail()` | `src/main.js` | **结构复用，模板重写** | 详情面板的挂载逻辑（条件渲染 detail、空态回退）复用。内部内容模板需要从"状态标签 + 标题 + 描述 + 当前状态区块 + 补充说明"改为"阶段序号/名称 + 做什么 + 输入/产出 + 是否有门禁 + 在链路中位置 + 补充说明" |

### 2.2 交互逻辑（完整复用）

| 可复用项 | 位置 | 复用方式 | 说明 |
| --- | --- | --- | --- |
| `bindProcessInteractions()` | `src/main.js` | **直接复用，零改动** | 事件委托的点击切换逻辑与数据结构无关，完全不变 |
| `syncProcessOverview()` | `src/main.js` | **直接复用，零改动** | 按钮高亮同步和详情面板局部更新逻辑不变。它调用 `renderProcessDetail()` 重新渲染面板，上游函数内部模板调整后无需改动本函数 |
| `getActiveProcessStep()` | `src/main.js` | **直接复用** | 根据 activeStepId 查找步骤或回退到默认步骤的逻辑不变 |
| `getDefaultProcessStep()` | `src/main.js` | **直接复用** | `isDefault` 标记查找或回退第一个步骤的逻辑不变 |

### 2.3 工具函数与常量

| 可复用项 | 位置 | 复用方式 | 说明 |
| --- | --- | --- | --- |
| `escapeHtml()` | `src/main.js` | **直接复用，零改动** | HTML 转义工具函数，与数据结构无关 |
| `PROCESS_SECTION_ID = 'process-overview'` | `src/main.js` | **直接复用** | 标识流程概览区块的常量，语义稳定 |

### 2.4 校验框架

| 可复用项 | 位置 | 复用方式 | 说明 |
| --- | --- | --- | --- |
| `validateContent()` 顶层校验 | `src/main.js` | **直接复用** | 标题非空、section 数量 ≥3、id 唯一性、链接格式校验均不变 |
| `validateProcessSteps()` 中的 `detail` 类型校验 | `src/main.js` | **直接复用** | `step.detail` 为 string 或 undefined 的校验规则不变 |
| `validateProcessSteps()` 中的 `isDefault` 数量校验 | `src/main.js` | **直接复用** | 至多一个 `isDefault: true` 的校验规则不变 |
| `validateProcessSteps()` 中的 step id 唯一性校验 | `src/main.js` | **直接复用** | 步骤 id 不重复校验不变 |

### 2.5 CSS 布局系统与组件样式

| 可复用项 | 位置 | 复用方式 | 说明 |
| --- | --- | --- | --- |
| `:root` CSS 自定义属性（全部） | `styles.css` | **直接复用** | 24 个 CSS 变量（颜色、间距、圆角、阴影、最大宽度）全部保留。即使 `--success`、`--warning`、`--danger`、`--neutral` 及 soft 变体不再用于状态徽章，也保留变量定义以避免未引用变量导致的潜在问题 |
| 全局 reset 和 body 样式 | `styles.css` | **直接复用** | 盒模型、字体栈、背景渐变等基础样式不变 |
| `.app-shell` / `.container` / `.site-header` / `.nav-bar` / `.nav-links` | `styles.css` | **直接复用** | Header sticky 导航样式不变 |
| `.hero-card` / `.hero-kicker` / `.hero h1` / `.hero-subtitle` / `.hero-intro` | `styles.css` | **直接复用** | Hero 卡片样式不变 |
| `.hero-highlights` / `.highlight` | `styles.css` | **直接复用** | 三列网格高亮卡片不变 |
| `.section-card` / `.section-header` / `.section-eyebrow` | `styles.css` | **直接复用** | Section 通用样式不变 |
| `.process-overview` 网格布局 | `styles.css` | **直接复用** | `grid-template-columns: minmax(0, 1.1fr) minmax(320px, 0.9fr)` 双栏布局不变 |
| `.process-step-button` / `.process-step-order` / `.process-step-copy` / `.process-step-title` / `.process-step-summary` | `styles.css` | **直接复用** | 按钮网格结构、序号圆形、标题和摘要样式不变 |
| `.process-step-button.is-active` / `:hover` / `:focus-visible` | `styles.css` | **直接复用** | 按钮交互态样式不变 |
| `.process-detail-panel` / `.process-detail-card` / `.process-detail-meta` / `.process-detail-index` | `styles.css` | **直接复用** | 详情面板容器和元信息布局不变 |
| `.process-detail-description` / `.process-detail-extra` | `styles.css` | **直接复用** | 描述文字和补充说明区块样式不变 |
| `.process-status-block` | `styles.css` | **结构复用，语义调整** | 原用于"当前状态"区块，可复用其卡片样式承载"门禁信息"或"链路位置"区块 |
| `.bullet-list` / `.bullet-item` / `.link-list` / `.link-item` | `styles.css` | **直接复用** | 要点列表和链接列表不变 |
| `.footer-card` / `.visually-hidden` | `styles.css` | **直接复用** | 页脚和辅助类不变 |
| 响应式断点（820px、560px） | `styles.css` | **直接复用** | 两个断点下的网格折叠、间距调整、按钮布局变化逻辑不变 |

### 2.6 HTML 入口

| 可复用项 | 位置 | 复用方式 | 说明 |
| --- | --- | --- | --- |
| HTML 结构（`#app` + `<script type="module">`） | `index.html` | **直接复用** | `<meta charset>`、`<meta viewport>`、`<link stylesheet>`、`<script type="module">` 全部不变。仅 `<title>` 和 `<meta description>` 需更新文案 |

### 2.7 目录结构与内容架构

| 可复用项 | 复用方式 | 说明 |
| --- | --- | --- |
| 5 文件目录结构 | **直接复用** | `index.html` / `styles.css` / `src/main.js` / `src/content/site.js` / `README.md` 结构不变，不新增文件、不新增目录 |
| `pageContent` 顶层字段结构 | **直接复用** | `title`、`subtitle`、`intro`、`highlights[]`、`sections[]`、`footerNote` 的顶层 schema 不变 |
| sections[] 通用字段 | **直接复用** | `id`、`title`、`eyebrow`、`description`、`bullets[]`、`links[]` 的字段结构不变 |
| `highlights[]` 字段结构 | **直接复用** | `{ title, description }` 不变 |
| ES module 导入导出方式 | **直接复用** | `export const pageContent` + `import { pageContent } from './content/site.js'` 不变 |
| 内容完全由静态对象驱动的模式 | **直接复用** | 无后端、无 API、无数据库、无运行时动态数据 |

## 3. 只能参考思路的部分

以下部分不能直接复用代码，但其设计思路或模式可以参考——在新实现中采用相似的抽象方式。

| 参考项 | 原位置 | 参考思路 | 不能直接复用的原因 |
| --- | --- | --- | --- |
| **steps[] 数组结构** | `src/content/site.js` | 参考其"用数组承载有序步骤、每个步骤带 id/title/摘要/详情"的抽象思路。新 steps 结构同样是有序数组，每个步骤带标识和多项说明信息 | 旧字段（`status`、`statusLabel`、`statusDescription`、`description`）语义完全不同。新字段（`what`、`inputs`、`outputs`、`hasGate`、`before`、`after`、`summary`）是全新定义 |
| **流程详情面板的"区块化"展示模式** | `src/main.js` → `renderProcessDetail()` | 参考其将详情信息拆分为多个语义区块（meta、描述、状态区块、补充说明）的分层展示思路。新详情面板也按"做什么 → 输入/产出 → 门禁 → 链路位置 → 补充说明"分层展示 | 原区块语义是"状态标签 + 当前状态描述"，新语义是"阶段说明四类信息"，模板内容完全不同 |
| **按钮右侧标识位的视觉模式** | `src/main.js` → `renderProcessOverview()` + `styles.css` → `.process-status-badge` | 参考其在按钮第三列放置一个小型标识组件（Badge）的思路。新设计中按钮第三列放置"门禁标识"：`🔒 需确认` 或 `— 无门禁` | 旧标识承载的是彩色状态徽章（completed/in-progress/not-started/blocked），颜色映射到 `--success`、`--warning`、`--neutral`、`--danger`。新标识语义是"是否需要人工确认"，颜色语义不同（建议不沿用彩色映射，改用中性标识） |
| **有序阶段列表的 UI 模式** | `src/main.js` + `styles.css` | 参考其"左侧有序按钮列表 → 点击切换右侧详情"的交互模式。如果后续改为时间线或折叠面板，该参考点将失效 | 当前 spec 按"维持左侧按钮 + 右侧面板"设计，但需求确认清单中此交互形式标记为待确认项 #3。如果确认结果推翻此假设，则连思路都不能参考 |
| **section 分组组织方式** | `src/content/site.js` | 参考其将页面内容分为"它是什么"、"流程概览"、"边界说明"、"补充信息"四个 section 的组织思路。新页面也按"dev-shelf 是什么"、"工作流阶段"、"本期边界说明"、"补充信息"分组 | section 数量和具体内容不同（spec 明确了新的 section 结构），但分组逻辑相似 |

## 4. 明确不能复用的部分

以下部分必须移除或完全替换，不能沿用任何现有代码或数据。

### 4.1 内容数据

| 不能复用项 | 位置 | 原因 | 替换方案 |
| --- | --- | --- | --- |
| **整个 `pageContent` 对象的值** | `src/content/site.js` | 当前所有文案描述的是"hello-world 项目自身的开发流程演示"，与"dev-shelf 工作流介绍"的叙事完全不符。title、subtitle、intro、highlights 中的 3 个卡片、sections 中的 4 个区块、steps 中的 5 个步骤全部需要替换 | 重写完整的 pageContent：9 个 dev-shelf 流程阶段（需求草稿 → 需求确认 → 现有项目分析 → Spec → 复用判断 → 执行待办 → 实现 → Review → 完成）、dev-shelf 定位概述、本期边界说明 |
| **steps[] 中的旧字段** | `src/content/site.js` | `status`、`statusLabel`、`statusDescription` 表达的是"项目进度状态"，与"流程阶段说明"语义冲突 | 替换为 `what`、`inputs`、`outputs`、`hasGate`、`before`、`after`，`description` 重命名为 `summary` |
| **旧步骤数据（5 个步骤）** | `src/content/site.js` | 旧步骤（确认目标与范围、整理结构化静态内容、渲染流程区与状态详情、验证点击阅读路径、记录实现结果与后续事项）是 hello-world 自身的开发流程，不是 dev-shelf 工作流 | 替换为 9 个 dev-shelf 流程阶段 |

### 4.2 渲染模板

| 不能复用项 | 位置 | 原因 | 替换方案 |
| --- | --- | --- | --- |
| **`renderProcessDetail()` 内部模板** | `src/main.js` | 当前模板渲染的是"状态标签（PROCESS_STATUS_LABELS）+ 标题 + 描述 + 当前状态区块（statusDescription）+ 补充说明"。新需求要求展示"做什么、输入/产出、是否有门禁、在链路中的位置"四类信息 | 重写模板：渲染 what / inputs / outputs / hasGate / before / after / detail |
| **`renderProcessOverview()` 中状态徽章部分** | `src/main.js` | 当前按钮第三列渲染 `.process-status-badge.is-${step.status}` 和 `step.statusLabel`。新需求中 status 字段已移除 | 替换为门禁标识：根据 `step.hasGate` 渲染 `🔒 需确认` 或 `— 无门禁` |
| **Hero kicker 硬编码文案** | `src/main.js` → `renderHero()` | 当前硬编码 `"首版静态介绍页"`，不符合 dev-shelf 定位 | 改为从 `pageContent.intro` 或新增 `pageContent.kicker` 字段渲染 |

### 4.3 校验逻辑

| 不能复用项 | 位置 | 原因 | 替换方案 |
| --- | --- | --- | --- |
| **`PROCESS_STATUS_VALUES.has(step.status)` 校验** | `src/main.js` → `validateProcessSteps()` | status 字段已移除，校验无意义 | 替换为：`step.what`、`step.inputs`、`step.outputs`、`step.before`、`step.after` 必须为非空字符串；`step.hasGate` 必须为 boolean；`step.summary` 必须为非空字符串 |
| **`step.statusLabel` 非空校验** | `src/main.js` → `validateProcessSteps()` | statusLabel 字段已移除 | 删除该校验行 |
| **`step.statusDescription` 非空校验** | `src/main.js` → `validateProcessSteps()` | statusDescription 字段已移除 | 删除该校验行 |

### 4.4 常量

| 不能复用项 | 位置 | 原因 | 替换方案 |
| --- | --- | --- | --- |
| **`PROCESS_STATUS_LABELS`** | `src/main.js` | 定义了 `not-started/in-progress/completed/blocked` 四套中文标签，与阶段说明无关 | **直接移除**。无替代常量 |
| **`PROCESS_STATUS_VALUES`** | `src/main.js` | 基于 `PROCESS_STATUS_LABELS` 的 keys 生成的 Set，用于校验步骤状态合法性 | **直接移除**。无替代常量 |

### 4.5 CSS 样式

| 不能复用项 | 位置 | 原因 | 替换方案 |
| --- | --- | --- | --- |
| **`.process-status-badge.is-not-started`** | `styles.css` | 未开始状态徽章绿色样式。旧语义已移除 | **删除**该规则 |
| **`.process-status-badge.is-in-progress`** | `styles.css` | 进行中状态徽章黄色样式。旧语义已移除 | **删除**该规则 |
| **`.process-status-badge.is-completed`** | `styles.css` | 已完成状态徽章绿色样式。旧语义已移除 | **删除**该规则 |
| **`.process-status-badge.is-blocked`** | `styles.css` | 受阻状态徽章红色样式。旧语义已移除 | **删除**该规则 |
| **`.process-status-badge` 基础样式** | `styles.css` | 状态徽章的基础形状和字体样式。虽然形状可参考，但其语义绑定了"状态"，类名也带 `status` | **保留基础样式但重命名为 `.gate-indicator`**，或新增独立的门禁标识类。旧类名在 JS 中不再被引用后自然失效 |

### 4.6 HTML 入口文案

| 不能复用项 | 位置 | 原因 | 替换方案 |
| --- | --- | --- | --- |
| **`<title>dev-shelf 首版介绍页</title>`** | `index.html` | 旧标题表达的是首版定位 | 替换为 `"dev-shelf 工作流介绍页"` |
| **`<meta name="description">` 首版静态介绍页描述** | `index.html` | 旧描述表达的是首版定位 | 替换为 dev-shelf 工作流介绍相关描述 |

### 4.7 旧版 README.md 内容

| 不能复用项 | 位置 | 原因 | 替换方案 |
| --- | --- | --- | --- |
| **README.md 中上一轮实现摘要** | `README.md` | 记录了 hello-world 首版介绍页的实现结果 | execution_todo 阶段完成后重新记录本次实现摘要和验证步骤 |

## 5. 复用理由

### 5.1 渲染架构 → 直接复用

**理由**：`renderApp()` → `renderHero()` → `renderSection()` → `renderProcessOverview()` → `renderProcessDetail()` 的渲染管线是一套纯函数组合，每个函数只负责将结构化数据转成 HTML 字符串，不依赖数据的具体语义。从"项目进度状态"到"流程阶段说明"的语义变更，只需要修改输入数据（site.js 中的 pageContent）和局部模板（renderProcessDetail 的内容区块），而不需要改动渲染管线的调用链、挂载逻辑或 DOM 构建方式。这符合"渲染框架与业务内容解耦"的设计原则。

### 5.2 交互逻辑 → 直接复用

**理由**：`bindProcessInteractions()` 的事件委托模式依赖的是 DOM 属性（`data-process-step-button`、`data-step-id`）和 CSS 类（`.is-active`），而不是步骤数据的具体字段。无论步骤数据从 status 变为 hasGate，事件委托的查找、高亮切换、局部重新渲染的机制完全不受影响。`syncProcessOverview()` 调用 `renderProcessDetail()` 重新渲染详情面板——上游函数内部模板调整后，本函数无需任何改动。

### 5.3 校验框架 → 直接复用顶层，局部重写步骤校验

**理由**：顶层校验（标题非空、section 数量、id 唯一性、链接格式）校验的是 pageContent 的通用结构完整性，与步骤字段的具体语义无关。步骤级校验（`validateProcessSteps()`）中的 id 唯一性和 isDefault 数量校验同样与字段语义无关。但 `status`、`statusLabel`、`statusDescription` 相关的校验直接依赖旧字段，必须替换为对新字段（`what`、`inputs`、`outputs`、`hasGate`、`before`、`after`、`summary`）的校验。这属于同一函数内部的局部替换，不涉及函数签名或调用方变化。

### 5.4 CSS 布局系统 → 直接复用

**理由**：CSS 自定义属性（`:root` 变量）、响应式断点（820px、560px）、网格布局（`.process-overview` 双栏 grid）、组件卡片样式（`.hero-card`、`.section-card`、`.process-step-button`）都是与内容语义无关的视觉基础设施。从"状态说明"到"阶段说明"的语义变更，只影响与状态徽章颜色相关的 4 套样式规则，不影响布局系统、间距系统、响应式系统和通用组件样式。保留全部 CSS 变量（包括 `--success`-soft 等不再直接使用的状态颜色变量）可以避免因删除变量导致的未预见的级联问题。

### 5.5 目录结构与内容架构 → 直接复用

**理由**：Spec 中明确指出"本次改造不新增文件，不新增目录"（spec 第 12.1 节），且"不改动渲染架构（main.js 的 render → mount 流程保持不变）"（spec 第 2.2 节）。5 文件目录结构、`pageContent` 顶层 schema、ES module 导入导出方式、内容完全由静态对象驱动的模式——这些都是当前项目的核心架构约定，也是 spec 要求保持不变的部分。

### 5.6 状态相关代码 → 不能复用

**理由**：旧系统核心叙事是"hello-world 这个项目正在走开发流程，每一步有进度状态（已完成/进行中/未开始/受阻）"。新系统核心叙事是"dev-shelf 的标准工作流程包含这 9 个阶段，每个阶段做什么、需要什么输入、产出什么、是否有硬门禁"。这不仅是文案替换，而是整个叙事方向的转变——从"项目监测"到"流程科普"。`PROCESS_STATUS_LABELS`、`PROCESS_STATUS_VALUES`、4 套状态徽章样式、`status`/`statusLabel`/`statusDescription` 字段——这些基础设施是为"项目监测"叙事服务的，在新叙事中完全没有对应物，必须彻底移除。

### 5.7 步骤数据字段模式 → 只能参考思路

**理由**：旧步骤数据采用"id + title + description(摘要) + status + statusLabel + statusDescription + detail + isDefault"的字段组合。新步骤数据需要"id + title + summary(摘要) + what + inputs + outputs + hasGate + before + after + detail + isDefault"。两种结构的共同点是：都是有序步骤数组、都有 id/title/isDefault 标识字段、都区分摘要和详情。但旧结构中 3 个状态相关字段（status/statusLabel/statusDescription）在新结构中没有对应物，新结构中 6 个业务字段（what/inputs/outputs/hasGate/before/after）在旧结构中没有对应物。因此，旧字段集合不能直接复用，但"用字段组合承载多种说明信息"的设计思路可以参考。

## 6. 本次项目的调整点

以下列出必须相对旧模式做修改的地方，按影响面从大到小排列：

| # | 调整点 | 涉及文件 | 调整说明 |
| --- | --- | --- | --- |
| 1 | **重写 pageContent** | `src/content/site.js` | 标题、副标题、intro、3 个 highlights、4 个 sections、5 个旧步骤 → 全部替换为 dev-shelf 工作流介绍内容。9 个新步骤采用新字段结构 |
| 2 | **重写 renderProcessDetail() 模板** | `src/main.js` | 从"状态标签 + 标题 + 描述 + 状态区块 + 补充说明"改为"阶段名称 + 做什么 + 输入/产出 + 门禁信息 + 链路位置 + 补充说明" |
| 3 | **调整 renderProcessOverview() 按钮标识位** | `src/main.js` | 第三步从 `<span class="process-status-badge is-${status}">` 改为门禁标识 `<span class="gate-indicator">` |
| 4 | **调整 validateProcessSteps()** | `src/main.js` | 移除 status/statusLabel/statusDescription 校验，新增 what/inputs/outputs/hasGate/before/after/summary 校验 |
| 5 | **移除 PROCESS_STATUS_LABELS 和 PROCESS_STATUS_VALUES** | `src/main.js` | 删除两个常量及其定义 |
| 6 | **移除 4 套状态徽章 CSS** | `styles.css` | 删除 `.process-status-badge.is-not-started`、`.is-in-progress`、`.is-completed`、`.is-blocked` |
| 7 | **新增门禁标识 CSS** | `styles.css` | 添加 `.gate-indicator` 基础样式和 `.gate-indicator.has-gate` / `.gate-indicator.no-gate` 变体 |
| 8 | **调整 Hero kicker** | `src/main.js` | 硬编码 `"首版静态介绍页"` 改为从 pageContent 字段渲染 |
| 9 | **更新页面标题和 meta** | `index.html` | `<title>` 改为 `"dev-shelf 工作流介绍页"`，meta description 同步更新 |
| 10 | **更新 Header brand** | `src/main.js` | `"dev-shelf / 单页介绍"` → `"dev-shelf / 工作流介绍"` |

## 7. 最终结论

**适合按旧模式扩展。**

理由：

- ✅ **渲染架构、交互逻辑、CSS 布局、校验框架、目录结构均可直接复用**（见第 2 节，共 7 大类 30+ 个可复用项）。
- ✅ **不需要重写的比例远大于需要重写的比例**。渲染管线（`mount` → `renderApp` → `renderHero` → `renderSection` → `renderProcessOverview` → `renderProcessDetail`）、交互逻辑（`bindProcessInteractions` → `syncProcessOverview`）、CSS 布局和响应式系统、HTML 入口结构全部保留。仅需调整：① site.js 的内容数据（完全替换）；② main.js 中 2 个函数的内部模板（`renderProcessDetail` 重写内容、`renderProcessOverview` 替换徽章为门禁标识）；③ main.js 中 1 个校验函数的部分规则（`validateProcessSteps` 替换字段校验）；④ 删除 2 个常量和 4 套 CSS 规则；⑤ 更新 3 处硬编码文案。
- ✅ **改造范围精确、影响面可控**（见 spec 第 12.2 节的 5 文件改动概要）。不新增文件，不新增目录，不改动任何函数签名，不改动渲染架构调用链。
- ✅ **符合"内容替换为主、逻辑调整为辅"的改造性质**。核心工作是重写 site.js 中的 pageContent（约 200 行文案），而非重构渲染引擎。
- ⚠️ **唯一可能推翻此结论的变量**是需求确认清单中的待确认项 #3（交互形式）。如果最终确认需要从"左侧按钮 + 右侧面板"改为时间线、折叠面板或 Tab，则 `renderProcessOverview()`、`renderProcessDetail()`、`renderSection()` 和 `bindProcessInteractions()` 均需重写，影响面将从"局部调整"升级为"渲染层重写"，此时结论应变更为"不适合沿用旧模式，需要重建结构"。

---

> **阶段说明**
>
> - 本复用判断处于"复用判断"阶段，在 spec（方案设计）之后、execution todo（执行拆解）之前产出。
> - 本判断基于已批准的 spec 和现有项目分析，明确了可直接复用的 7 大类基础设施、5 项可参考的设计思路、7 类必须完全替换的代码和数据。
> - 本判断需要人工确认通过后，方可进入 execution_todo 阶段。
> - 关于 dev-shelf 的详细定义，参见 `/home/hyc/projects/dev-shelf/CORE-PHILOSOPHY-v0.2-zh.md` 和 `/home/hyc/projects/dev-shelf/SHELF-zh.md`。
