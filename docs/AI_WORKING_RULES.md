# AI Working Rules

本文件是 dev-shelf 项目的 AI 协作者入口规则。所有 AI agent（Claude、Codex、opencode 等）在进入项目时必须遵守。

## 进场检查

每次复杂改动开始前，必须先确认：

- [ ] 已读 `docs/CORE_ARCHITECTURE.md` — 当前权威架构
- [ ] 已读 `docs/DOCUMENT_INDEX.md` — 文档有效性和阅读顺序
- [ ] 确认真实入口文件（不是兼容副本，不是过时文档）
- [ ] 确认本次改动属于哪个仓库、哪个模块

## 改后汇报

每次复杂改动完成后，必须回答：

1. **入口变了吗？** 前端加载链路、CLI 入口、API 路由是否改变
2. **状态流变了吗？** run-state schema、event 类型、artifact 生命周期是否改变
3. **文档归属变了吗？** 新增/废弃/降级了哪些文档
4. **`docs/CORE_ARCHITECTURE.md` 需要更新吗？**
5. **`docs/DOCUMENT_INDEX.md` 需要更新吗？**

如果上面任何一项变了但未更新对应文档，**这次改动不算完成**。

## 红线

以下规则不可违反：

- dev-shelf 是状态和流程的权威，workbench 不得重新实现 dev-shelf 状态机
- Gateway 不得直接手改 `run-state.json`，必须通过标准 event / state updater 回写
- 浏览器真实加载链路是 `index.html → /static/js/main.js → /static/js/app.js`，`app/static/app.js` 只是兼容副本，必须同步
- 不得让"测试通过"和"浏览器实际加载"走不同的代码路径
- 旧 run 的 `docs/<project_slug>/spec.md` 不是全局项目 spec

## 测试

```bash
# dev-shelf
cd /home/hyc/projects/dev-shelf
python3 -m pytest tests/ -v

# codex-workbench
cd /home/hyc/projects/codex-workbench
.venv/bin/python -m pytest tests/ -v
```

改完代码后两个测试套件必须全绿。先跑测试再改代码，确认基线是绿的。
