# 现有项目分析：hello-world

> 本分析基于需求确认清单（已批准），按照 `existing-project-analysis-template-zh.md` 模板产出。
> 目标是在写 spec 前先读懂旧系统，列出入口、模块、行为约束和风险。

## 1. 改造目标

- **这次想改什么**：将 hello-world 页面从"hello-world 项目自身的开发流程演示"改为"dev-shelf 本身的工作流程介绍页"。
- **为什么要改**：当前页面用一套"已完成/进行中/未开始/受阻"的状态标签来演示 hello-world 这个项目的开发进度，但实际需求是让对 dev-shelf 感兴趣的开发者通过点击流程阶段按钮，逐步理解 dev-shelf 如何治理 AI 开发过程——从需求到完成的完整链路。
- **成功后用户或系统会得到什么结果**：用户打开页面后，看到 dev-shelf 定位概述和一组流程阶段按钮（需求草稿 → 需求确认 → 现有项目分析 → Spec → 复用判断 → 执行待办 → 实现 → Review → 完成）；点击任意按钮后，页面展示该阶段的说明（做什么、输入/产出、是否有硬门禁、在链路中的位置）。

## 2. 当前项目路径

- **项目根目录**：`/home/hyc/projects/hello-world`
- **本次分析基于哪个分支或版本**：当前工作目录最新状态，无分支管理。
- **是否有不能改动的目录或文件**：需求确认清单中未指定不可改动的文件。项目仅有 5 个文件，均为可改动范围。

## 3. 相关入口文件

| 角色 | 文件 | 说明 |
| --- | --- | --- |
| 浏览器页面入口 | `index.html` | 加载 CSS 和 main.js（ES module），提供 `#app` 挂载节点。页面标题 `<title>` 和内联 `<meta>` 描述均为硬编码。 |
| 应用逻辑入口 | `src/main.js` | 唯一 JS 入口，负责内容校验、DOM 渲染、流程步骤交互绑定。挂载到 `index.html` 的 `#app` 节点。 |
| 内容数据入口 | `src/content/site.js` | 导出 `pageContent` 对象，是页面所有文案、区块结构、流程步骤、状态标签的唯一数据源。 |
| 样式入口 | `styles.css` | 全局样式表，定义 CSS 自定义属性（颜色、间距、圆角等）、布局系统、组件样式和响应式断点。 |
| 项目说明 | `README.md` | 上一轮实现结果的摘要文档，非运行时入口，但记录了实现历史和验证步骤。 |

> 上述 5 个文件即项目的全部文件。没有 CLI 入口、后端 API 入口、配置入口或测试入口。

## 4. 相关模块

### 4.1 直接承载当前行为的模块

| 模块 | 位置 | 职责 |
| --- | --- | --- |
| 内容数据对象 | `src/content/site.js` → `pageContent` | 页面所有内容的单一数据源：标题、副标题、简介、highlights、sections（含流程步骤、bullets、links）、footerNote。 |
| 内容校验 | `src/main.js` → `validateContent()` / `validateProcessSteps()` | 启动时校验内容对象完整性（标题非空、区块 id 唯一、流程步骤至少 1 个、步骤字段完整、状态值合法、链接格式合法）。 |
| 页面渲染 | `src/main.js` → `renderApp()` / `renderHero()` / `renderSection()` / `renderProcessOverview()` / `renderProcessDetail()` | 将 pageContent 对象渲染为完整 DOM 结构，包含 header、hero、内容区块、流程概览（按钮列表 + 详情面板）、footer。 |
| 流程交互 | `src/main.js` → `bindProcessInteractions()` / `syncProcessOverview()` | 为 process-overview 区块绑定点击事件：点击流程步骤按钮时切换左侧按钮的高亮状态并更新右侧详情面板内容。 |
| 样式系统 | `styles.css` | 提供完整的视觉层：响应式布局、组件样式、状态样式（`.is-active`、`.is-completed`、`.is-in-progress`、`.is-not-started`、`.is-blocked`）、颜色语义变量。 |

### 4.2 被调用的下游模块

无。项目是纯前端静态页，不调用任何后端服务、API 或外部库。

### 4.3 会调用当前模块的上游模块

无。`index.html` 通过 `<script type="module">` 加载 `main.js`，`main.js` 通过 `import` 加载 `site.js`，无外部调用者。

### 4.4 共享工具、类型、schema 或配置

| 共享元素 | 位置 | 作用 |
| --- | --- | --- |
| CSS 自定义属性 | `styles.css` → `:root` | 颜色、间距、圆角、阴影、最大宽度等全局变量，被所有组件样式引用。 |
| 流程状态常量 | `src/main.js` → `PROCESS_STATUS_LABELS` / `PROCESS_STATUS_VALUES` | 定义合法的流程状态值（`not-started`、`in-progress`、`completed`、`blocked`）及其中文标签，校验和渲染均依赖。 |
| 流程区块 ID 常量 | `src/main.js` → `PROCESS_SECTION_ID = 'process-overview'` | 标识哪个 section 需要渲染为交互式流程概览。 |

## 5. 当前行为摘要

### 主流程（用户视角）

1. 用户打开 `index.html` → 浏览器加载 CSS 和 main.js。
2. main.js 启动：校验 `pageContent` 对象完整性 → 将 `#app` 内容替换为完整的 DOM 结构。
3. 页面从上到下依次展示：
   - **Header**：sticky 导航栏，brand 为"dev-shelf / 单页介绍"，右侧为各 section 的锚点导航链接。
   - **Hero**：kicker 为"首版静态介绍页"，h1 标题，副标题，简介文字，三个 highlight 卡片。
   - **"它是什么" section**：说明当前页面是静态介绍页，附带两个要点。
   - **"流程概览" section**（交互核心）：左侧为 5 个流程步骤按钮（带序号、标题、摘要和状态徽章），右侧为当前选中步骤的详情面板（状态标签 + 标题 + 描述 + 当前状态说明 + 补充说明）。
   - **"本期边界说明" section**：三个要点说明不做什么。
   - **"补充信息" section**：带链接的扩展说明。
   - **Footer**：页脚说明文字。
4. 用户点击流程步骤按钮 → 左侧按钮高亮切换，右侧详情面板内容更新为对应步骤信息。
5. 用户点击 header 锚点链接 → 页面平滑滚动到对应 section。

### 关键分支

- **默认步骤选择**：页面加载时，流程概览自动选中 `isDefault: true` 的步骤（当前为 `align-scope`）；如果没有任何步骤标记为默认，回退到第一个步骤。如果步骤数组为空，校验阶段就会抛出异常。
- **点击无效步骤**：如果点击目标没有 `data-process-step-button` 属性（事件委托判断），不做任何响应。
- **内容校验失败**：如果 `validateContent()` 抛出异常，页面不会渲染任何内容（`mount()` 未 catch 异常，控制台抛出错误，页面保持 `#app` 空节点状态）。

### 输入输出

- **输入**：`src/content/site.js` 中的 `pageContent` 静态对象。
- **输出**：完整的 DOM 树，渲染为浏览器可见的静态介绍页。

### 错误处理

- 启动时校验覆盖：标题非空、区块 id 唯一、流程步骤至少 1 个、步骤字段完整、状态值合法、链接格式合法。校验失败直接 `throw`。
- 缺少 `#app` 挂载节点时抛出异常。
- 缺少 `process-overview` section 时跳过交互绑定（不会报错）。

### 依赖的外部服务或文件

无外部网络依赖。仅依赖本地文件：`styles.css`、`src/main.js`、`src/content/site.js`。

## 6. 必须保持不变的行为

| # | 行为 | 原因 |
| --- | --- | --- |
| 1 | 页面为纯静态页，不依赖后端、数据库或远程接口 | 需求确认清单明确："不接入后端或数据库（保持静态页定位）" |
| 2 | 内容全部来自前端数据对象（site.js 中的 pageContent），不运行时动态获取 | 当前架构的基石，也是需求确认清单的方向 |
| 3 | 单页结构（index.html），不扩展为多页面站点 | 需求确认清单明确："不扩展为多页面站点" |
| 4 | 流程概览区块保持"左侧按钮列表 + 右侧详情面板"的交互模式 | 需求确认清单中这是待人工确认项 #3，但在确认前不应擅自改交互形式；当前分析描述的是旧系统现状 |
| 5 | CSS 自定义属性系统（`:root` 中的颜色、间距变量）保持可用 | 被大量组件样式引用，任意移除会导致大面积样式失效 |
| 6 | 响应式布局行为（820px、560px 断点） | 用户可能在移动端打开页面 |
| 7 | 内容校验在渲染前执行 | 防止非法数据导致渲染异常 |
| 8 | 不使用构建工具（无 webpack/vite 等） | 项目定位为可直接打开的静态页 |
| 9 | 不做 SEO、埋点、性能指标 | 需求确认清单明确排除 |
| 10 | 不做中英文双语（本期只做中文） | 需求确认清单明确 |

> **注意**：第 4 条（交互模式）目前在需求确认清单中标记为"待人工确认项 #3"。如果最终确认需要改变交互形式，则该条应从"必须保持不变"移出。当前分析按旧系统现状记录。

## 7. 可能受影响范围

| 受影响项 | 影响说明 |
| --- | --- |
| `src/content/site.js` → `pageContent` | 整个内容对象需要替换。当前步骤描述的是 hello-world 自身开发流程，需替换为 dev-shelf 的 9 个流程阶段。`status`、`statusLabel`、`statusDescription` 等字段需重新定义语义（从"项目进度状态"转为"阶段说明内容"）。`isDefault` 字段需重新指定。 |
| `src/main.js` → 流程渲染函数 | `renderProcessOverview()` 和 `renderProcessDetail()` 当前渲染状态徽章和"当前状态"区块，这些需要替换为 dev-shelf 阶段说明内容（做什么、输入/产出、是否有门禁、在链路中的位置）。 |
| `src/main.js` → 验证逻辑 | `validateProcessSteps()` 中强制要求 `status` 字段且必须在 `PROCESS_STATUS_VALUES`（not-started/in-progress/completed/blocked）中。如果新数据结构不再使用这四个状态值，需要调整或移除该校验。 |
| `src/main.js` → 常量 | `PROCESS_STATUS_LABELS` 和 `PROCESS_STATUS_VALUES` 与新叙事方向（阶段说明）冲突，需要移除或替换。 |
| `styles.css` → 状态徽章样式 | `.process-status-badge.is-*` 四套样式（`is-not-started`、`is-in-progress`、`is-completed`、`is-blocked`）和对应的颜色变量（`--success`、`--warning`、`--danger`、`--neutral` 及其 soft 变体）在新阶段说明模式下可能不再需要。但出于避免大面积样式崩塌的考虑，建议保留颜色变量本身。 |
| `styles.css` → 流程详情面板 | `.process-status-block`、`.process-status-caption`、`.process-detail-extra` 等区块的语义可能需要从"状态展示"调整为"阶段说明展示"。 |
| `styles.css` → Hero kicker | Hero 区域 kicker 当前为"首版静态介绍页"，需改为 dev-shelf 定位概述。 |
| `styles.css` → Brand | Header brand 当前为"dev-shelf / 单页介绍"，需根据需求确认清单的待确认项 #5 决定是否调整。 |
| `index.html` | `<title>` 和 `<meta name="description">` 当前描述首版介绍页定位，可能需要调整以匹配新的 dev-shelf 工作流介绍定位。 |
| `README.md` | 记录了上一轮实现结果，改造后需更新为本次实现摘要（属于 execution_todo 阶段，不阻塞 spec）。 |

## 8. 可复用代码或结构

### 可以直接复用的函数、类、组件或脚本

| 可复用项 | 位置 | 说明 |
| --- | --- | --- |
| `escapeHtml()` | `src/main.js` | HTML 转义工具函数，无需改动。 |
| `renderHero()` | `src/main.js` | Hero 区域渲染逻辑和结构可完整复用，仅输入数据对象（highlights）需要更换文案。 |
| `renderSection()` | `src/main.js` | Section 通用渲染逻辑可复用（含 bullets 和 links 渲染），`process-overview` 的特殊处理分支需要调整但分支判断逻辑保留。 |
| `renderProcessOverview()` | `src/main.js` | 左侧按钮列表的渲染结构可复用：序号 + 标题 + 摘要 + 右侧标识。当前第三步是状态徽章，可替换为"门禁标识"或其他阶段标识。 |
| `renderProcessDetail()` | `src/main.js` | 右侧详情面板的渲染逻辑可复用，但需要调整内容模版：从"状态标签 + 标题 + 描述 + 当前状态区块 + 补充说明"改为"阶段序号/名称 + 做什么 + 输入/产出 + 是否有门禁 + 在链路中的位置 + 补充说明"。 |
| `bindProcessInteractions()` / `syncProcessOverview()` | `src/main.js` | 事件委托的点击切换逻辑完全可复用，不需要修改交互方式。 |
| `getActiveProcessStep()` / `getDefaultProcessStep()` | `src/main.js` | 激活步骤选择逻辑可复用。 |
| `validateContent()` | `src/main.js` | 顶层校验（标题非空、区块 id 唯一、section 数量）可复用。但 `validateProcessSteps()` 子函数需要调整。 |
| `mount()` | `src/main.js` | 挂载入口可复用。 |

### 可以沿用的目录结构

当前目录结构极简，可完整沿用：

```
hello-world/
  index.html
  styles.css
  src/
    main.js
    content/
      site.js
  README.md
```

### 可以沿用的测试结构

当前没有自动化测试。需求确认清单中提到"不部署上线（本期按本地文件交付）"，保留 README.md 中建议的手工验证方式即可。

### 可以沿用的配置或 schema

- `src/content/site.js` 中的 `pageContent` 对象结构（`title`、`subtitle`、`intro`、`highlights[]`、`sections[]`、`footerNote`）可沿用，仅需要调整 sections[].steps[] 的字段定义。

## 9. 不建议改动的部分

| # | 不改动项 | 原因 |
| --- | --- | --- |
| 1 | 整体渲染架构（main.js 的 render → mount 流程） | 渲染管线稳定工作，改造范围是内容而非架构。重写渲染器超出本轮范围且引入不必要的回归风险。 |
| 2 | CSS 布局系统和响应式断点 | 布局行为与内容无关，改动可能导致移动端展示问题。 |
| 3 | CSS 自定义属性系统（`:root` 变量） | 全局依赖，移除会导致大面积样式崩塌。即使部分变量（如 `--success`-soft 等）不再使用，也应保留变量定义以避免意外。 |
| 4 | `index.html` 的脚本加载方式 | `<script type="module">` 是标准 ES module 加载，无需改为构建工具。 |
| 5 | content/site.js 的文件路径和导出方式 | 路径约定清晰，改动会增加不必要的影响面。 |
| 6 | `PROCESS_SECTION_ID = 'process-overview'` 常量 | 标识流程概览区块的机制稳定，无需改动。 |

## 10. 风险点

| # | 风险 | 说明 |
| --- | --- | --- |
| 1 | **状态字段深度耦合** | 当前 `site.js` 中每个步骤都有 `status`、`statusLabel`、`statusDescription` 三个字段，`main.js` 中有对应的常量（`PROCESS_STATUS_LABELS`、`PROCESS_STATUS_VALUES`）和校验逻辑（`validateProcessSteps`），CSS 中每个状态值对应一套独立样式类（`.is-*`）。剥离这套状态系统时，需同时改动 JS 校验、JS 渲染、CSS 样式三处，容易遗漏。 |
| 2 | **步骤字段语义变更** | 当前步骤数据结构中，`description` 用于按钮摘要、`statusDescription` 用于详情面板、`detail` 用于补充说明。改为 dev-shelf 阶段说明后，需要承载"做什么、输入/产出、是否有门禁、在链路中位置"四类信息，现有字段不足以清晰承载，需要新增或重组字段。 |
| 3 | **门禁标识的视觉设计** | 当前步骤右侧显示的是状态徽章（彩色圆形标签），改为阶段说明后，门禁信息（是否需要人工确认）需要新的视觉表达。如果沿用徽章位置，颜色语义需要重新定义（不再是 completed/in-progress 等），CSS 需要相应调整。 |
| 4 | **dev-shelf 术语稳定性** | 需求确认清单已识别此风险：dev-shelf 的阶段名称和定义仍在演进中。如果后续术语变更，页面文案需要再次同步更新。 |
| 5 | **现有代码中未完全读懂的部分** | 无。项目文件量少（5 个文件，总计约 500 行），已全部阅读完毕。 |
| 6 | **当前测试不足** | 项目无自动化测试，仅有 README.md 中的手工验证步骤。改造后回归验证只能依赖手工打开页面逐一检查。 |
| 7 | **"流程阶段"与"项目进度"的叙事混淆** | 当前页面框架天然带"步骤 + 状态"的交互模式。改为纯"阶段说明"后，如果交互形式保留但状态语义全部移除，用户可能仍残留"这是某个项目的进度"的错觉。需要在文案和视觉上明确区分"这是 dev-shelf 的标准工作流程，不是某个具体项目的执行进度"。 |

## 11. 待确认问题

| # | 问题 | 状态 |
| --- | --- | --- |
| 1 | **流程阶段的最终列表**：9 个阶段（需求草稿 → 需求确认 → 现有项目分析 → Spec → 复用判断 → 执行待办 → 实现 → Review → 完成）是否为本次需要展示的完整列表？是否需要合并或调整？ | 待确认（来自需求确认清单 待确认项 #1） |
| 2 | **"现有项目分析"是否包含**：该阶段只在改造已有项目时触发，是否纳入流程展示？ | 待确认（来自需求确认清单 待确认项 #2） |
| 3 | **交互形式的确认**：维持当前"左侧按钮列表 + 右侧详情面板"的交互模式，还是改为其他形式（如时间线、折叠面板、Tab 切换等）？ | 待确认（来自需求确认清单 待确认项 #3） |
| 4 | **dev-shelf 定位表述**：页面顶部对 dev-shelf 的介绍措辞，是否需要引用 `CORE-PHILOSOPHY-v0.2-zh.md` 中的原文，还是可以自行概括？ | 待确认（来自需求确认清单 待确认项 #4） |
| 5 | **页面标题和 Brand 文案**：当前页面标题为"dev-shelf 首版介绍页"，brand 为"dev-shelf / 单页介绍"，是否需要调整？ | 待确认（来自需求确认清单 待确认项 #5） |
| 6 | **CSS 样式保留范围**：当前 styles.css 大量定义了步骤状态相关的样式类，这些是否需要保留、简化还是完全替换？ | 待确认（来自需求确认清单 待确认项 #6） |
| 7 | **步骤数据字段如何重组**：当前步骤字段（`status`、`statusLabel`、`statusDescription`、`detail`）不足以清晰承载 dev-shelf 阶段说明的四类信息（做什么、输入/产出、是否有门禁、在链路中的位置）。新增字段的命名和结构需在 spec 阶段确认。 | 待确认 |
| 8 | **门禁信息的视觉表达**：当前没有"硬门禁"的视觉表达，需在 spec 阶段设计。 | 待确认 |
| 9 | **是否需要完全移除状态相关 CSS 类**：如果不移除未使用的 CSS 类，是否有代码清洁度要求？如果需要移除，需评估是否会破坏其他依赖。 | 待确认 |

## 12. 是否允许进入 spec

**可以进入 spec。**

理由：

- ✅ 旧系统关键路径已读懂：项目共 5 个文件，已全部阅读并理解了完整的渲染管线（site.js → main.js → DOM）和交互机制（事件委托 + 局部 DOM 更新）。
- ✅ 必须保持不变的行为已列出（第 6 节 10 条）：静态页定位、纯前端数据驱动、单页结构、CSS 变量系统、响应式布局、启动校验等关键约束已明确。
- ✅ 风险和待确认问题不阻塞方案设计：虽然需求确认清单中有 6 个待人工确认项（阶段列表、交互形式、定位表述、标题文案、CSS 保留范围、"现有项目分析"是否包含），但这些属于"拍板选择"而非"技术阻塞"——无论怎么选，都有可行的实现路径。spec 阶段可以针对不同选项给出分支方案，或先基于最可能的选择（维持当前交互模式）出方案，待确认后再微调。
- ✅ 可复用结构已识别（第 8 节）：渲染管线、交互逻辑、CSS 布局、目录结构均可直接复用，改造范围集中在内容数据对象和渲染模版。
- ✅ 影响范围可评估（第 7 节）：受影响文件明确（site.js、main.js、styles.css、index.html），无隐藏依赖。
- ✅ 无外部依赖、无数据库、无 API：项目边界清晰，不会产生联动风险。

**建议 spec 阶段的起点：**

1. 先确认需求确认清单中 6 个待确认项的答案（或至少先假定一个方案推进，后续调整）。
2. 设计新的步骤数据字段结构（承载"做什么、输入/产出、门禁标识、链路位置"四类信息）。
3. 决定状态相关代码的处理策略：是移除、简化还是就地替换语义。
4. 设计门禁信息的视觉表达方案。
5. 撰写每个 dev-shelf 阶段的具体说明文案（9 个阶段 × 4 类信息）。

---

> **阶段说明**
>
> - 本分析处于"现有项目分析"阶段，只描述旧系统现状、可复用结构和风险点。
> - 本分析不包含 spec（方案设计）或 execution todo（执行拆解），这些将在后续阶段分别产出。
> - 关于 dev-shelf 的详细定义，参见 `/home/hyc/projects/dev-shelf/CORE-PHILOSOPHY-v0.2-zh.md` 和 `/home/hyc/projects/dev-shelf/SHELF-zh.md`。
