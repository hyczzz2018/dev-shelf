# 执行待办：codex-workbench dev-shelf 流程工作台最小改造

## 1. 本轮执行目标

交付一版最小可用的 dev-shelf 流程工作台：

- 网页主体验从聊天工作台切换为 dev-shelf run 进度、等待确认和中间产物浏览。
- 后端 run 详情支持安全的 artifact 文本预览。
- 前端不直接展示内部英文状态或内部术语。
- 旧 session/chat 后端能力保持兼容，不在本轮拆除。
- 所有目标项目代码修改必须在本执行待办人工确认后才能开始。

## 2. 前置条件

- [x] 需求确认清单已确认。
- [x] 现有项目分析已确认。
- [x] spec 已确认。
- [x] 复用判断已确认。
- [x] 本期范围明确：只做最小可用改造，不重构整个项目。
- [x] 本期不新增数据库、不引入前端框架、不让网页承担 AI 聊天主入口。

## 3. 待办分组

### 3.1 数据库 / 数据层

- [ ] 确认本轮不新增数据库或持久化层
  依赖：已确认 spec。
  完成标准：代码实现阶段不新增数据库、迁移文件或持久化配置；artifact 预览只来自 dev-shelf 文件系统。

### 3.2 后端接口 / 服务层

- [ ] 扩展 `DevShelfArtifact` 响应模型
  依赖：已确认 spec。
  完成标准：`app/schemas/dev_shelf.py` 中增加 `content`、`content_format`、`content_truncated`、`content_error` 字段，并保持现有字段兼容。

- [ ] 实现 artifact 安全预览读取
  依赖：扩展 `DevShelfArtifact`。
  完成标准：`app/services/dev_shelf.py` 能读取 dev-shelf root 内的 UTF-8 文本 artifact；相对路径按 dev-shelf root 解析；绝对路径必须位于 dev-shelf root 内；超过上限时截断；读取失败只写入 artifact 级错误，不让 run 详情接口失败。

- [ ] 保持人工确认写回链路不变
  依赖：无。
  完成标准：`POST /api/dev-shelf/runs/{run_id}/human-gates/{gate_id}/decision` 仍调用 dev-shelf 脚本写事件并生成下一轮 packet；现有 approve/reject 测试继续通过。

- [ ] 补充 dev-shelf API 测试
  依赖：artifact 安全预览读取。
  完成标准：`tests/test_dev_shelf_api.py` 覆盖可预览 markdown、非 dev-shelf root 路径拒绝预览、内容截断或读取错误兜底；现有测试不回退。

### 3.3 前端页面 / 交互层

- [ ] 调整页面主结构和文案
  依赖：无。
  完成标准：`app/static/index.html` 将页面定位改为 dev-shelf 流程工作台；run 列表、当前任务进度、等待确认、中间产物、最新推进建议成为主内容；`Pending Human Gates`、`Artifacts`、`Latest Execution Packet`、`Conversation` 等英文标题不再作为用户可见主标题。

- [ ] 弱化旧聊天入口
  依赖：页面主结构调整。
  完成标准：旧消息区域变成只读历史或兼容区域；发送补充表单从主页面移除或隐藏；页面文案明确 AI 交流和执行主要在终端。

- [ ] 增加前端中文状态映射
  依赖：无。
  完成标准：`app/static/app.js` 中新增映射函数，覆盖 stage、run status、router decision、packet ready、artifact status、human gate status、常见 target；用户可见文本不直接显示 `completed`、`no_route`、`not ready`、`wait_for_human`、`run_manifest`、`missing`、`in_review`、`pending` 等内部值。

- [ ] 增强 run 进度和下一步建议
  依赖：中文状态映射。
  完成标准：run 详情显示中文阶段、中文状态、等待确认数量或下一步建议；无待确认项时不显示 `router` / `latest packet` 调试句。

- [ ] 支持 artifact 列表选择和内容预览
  依赖：后端 artifact 预览字段。
  完成标准：点击 artifact 后在页面内显示内容、截断提示或错误说明；默认选择优先级为待确认产物、已产出关键产物、列表第一个可预览产物。

- [ ] 将 latest packet 展示改为“最新推进建议”
  依赖：中文状态映射。
  完成标准：保留 markdown 内容，但 meta 显示为“第 N 轮 · 可继续 / 等待确认 / 暂不可推进”等中文状态，不直接显示 `ready` 或 `not ready`。

### 3.4 联调 / 验证

- [ ] 运行 Python 测试
  依赖：后端和前端静态文件改动完成。
  完成标准：在 `/home/hyc/projects/codex-workbench` 运行测试，现有测试和新增测试通过。

- [ ] 启动本地服务并手动检查首页
  依赖：测试通过。
  完成标准：启动 FastAPI 服务，打开浏览器确认最新 dev-shelf run 可见；页面主视觉不是聊天输入框；状态文案为中文。

- [ ] 手动检查 artifact 预览
  依赖：本地服务可访问。
  完成标准：至少打开需求确认清单、spec、复用判断、执行待办中的一个 artifact，页面能预览内容或给出中文不可预览说明。

- [ ] 手动检查人工确认区
  依赖：存在 pending gate 的 run。
  完成标准：等待确认区域展示中文确认项、备注输入和批准/拒绝按钮；确认动作仍能写回 dev-shelf run。

### 3.5 样式 / 收尾

- [ ] 调整主视图布局样式
  依赖：页面结构调整。
  完成标准：`app/static/styles.css` 支持主区域较大的 run 详情和 artifact 预览，不因内容变化明显跳动；移动端单列可读。

- [ ] 收敛用户文案
  依赖：前端渲染完成。
  完成标准：页面用户可见文案不解释内部实现，不出现英文内部状态；保留必要的 `dev-shelf` 品牌名和 run id。

- [ ] 更新 README 或保留当前说明
  依赖：实现完成。
  完成标准：如果页面定位变化明显，README 的 MVP scope 更新为 dev-shelf 流程工作台；如果改动较小，至少不新增误导性聊天主入口描述。

## 4. 执行顺序建议

1. 先做后端 schema 和 artifact 安全预览读取。
2. 补充并运行 dev-shelf API 测试，锁住文件读取边界。
3. 调整前端页面结构，弱化旧聊天入口。
4. 增加中文状态映射和下一步建议。
5. 接入 artifact 选择与预览。
6. 调整样式和用户文案。
7. 跑完整测试。
8. 启动本地服务做浏览器手动验收。

## 5. 完成标准

- 首页主视图是 dev-shelf run 进度、等待确认和产物浏览，不是聊天输入框。
- 关键内部英文状态不直接展示给用户。
- artifact 内容可在页面内预览，且文件读取有 dev-shelf root 边界和大小限制。
- 旧 session/chat API 不被删除，现有测试继续通过。
- 人工确认写回链路不回退。
- 本执行待办确认通过后，才允许修改 `/home/hyc/projects/codex-workbench` 代码。
