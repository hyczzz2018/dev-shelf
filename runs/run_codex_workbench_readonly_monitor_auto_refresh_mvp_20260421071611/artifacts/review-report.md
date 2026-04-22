# Review Report: codex-workbench 只读监控台与自动刷新最小改造

## 结论

未发现阻塞问题。

## 检查结果

- 页面定位已改为 dev-shelf 只读监控台。
- 前端不再渲染网页确认/退回按钮、备注输入框或写入状态。
- 前端不再调用 `/human-gates/{gate_id}/decision`。
- 待确认项保留展示，并提示回到工作终端确认和继续执行。
- 自动刷新采用 5 秒 HTTP 轮询，复用现有 run 列表和 run 详情 GET API。
- 自动刷新失败时保留当前已展示数据。
- 当前选中 run 和 artifact 在刷新后尽量保持。
- artifact 预览后端路径边界和 64KiB 限制未改动。
- 后端旧 session/chat API 和 dev-shelf decision API 未删除。

## 验证

- `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -q -p no:cacheprovider`
  - 18 passed
- `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_static_workbench.py tests/test_dev_shelf_api.py`
  - 11 passed
- `node --check app/static/app.js`
  - passed
- 静态检查 `app/static` 和 `README.md`
  - 未发现旧网页确认入口文案或前端 decision API 调用。
- 本机服务探测
  - `GET /health` 返回 `{"status":"ok"}`
  - `/` 返回更新后的只读监控台 HTML。
  - `/api/dev-shelf/runs` 正常返回 run 列表。

## 残余风险

- 后端 decision API 仍保留，这是本轮明确边界；如果后续要彻底只读化，需要单独处理兼容测试。
- 页面人工验收仍建议在浏览器中刷新查看一次，确认自动刷新状态和布局符合预期。
