# 舆情分析平台

Windows 用户可使用桌面启动器，双击启动本机服务并打开浏览器，无需安装 Python。构建方式、数据目录和能力边界见 [Windows 启动程序](docs/WINDOWS.md)。

面试讲解、架构流程、技术选型、量化证据和高频问题见 [面试讲解与技术说明](docs/INTERVIEW_GUIDE.md)。

新增 [抖音评论与态度分析](docs/DOUYIN_ATTITUDE.md)：支持视频链接解析、评论 CSV/JSON 导入、可配置评论网关，以及异步情绪/目标态度初筛、证据列表、报告和图谱。只有视频链接时尚不能保证直接读取评论，在线采集需真实链接和数据接口验证。

## 在另一台电脑上部署

推荐使用 Python 3.12 + Docker Compose。基础模式支持 CPU 和内部示例数据，不要求 CUDA、BGE 模型或外部数据库。

```shell
git clone <你的 GitHub 仓库 HTTPS 地址> info
cd info
python tool/configure.py
docker compose up -d --build --scale worker=2
```

打开 `.env` 查看生成的管理员密码，访问 http://127.0.0.1:9000 。登录后启动整体服务，检索 `部署演示` 并只选择内部数据，检查报告和图谱。已有 `.env` 时保留它并跳过初始化。源码安装、局域网访问、模型/数据库接入、更新备份和开源发布事项见 [跨电脑部署指南](docs/DEPLOYMENT.md)。

新部署轻量依赖使用 `requirements-runtime.txt`；下方全量依赖包含可选模型和训练包。原有本机 `.env` 不会被本次调整覆盖。

这是一个分布式舆情分析平台。当前环境依赖已记录在 `requirements.txt`，覆盖 FastAPI/Uvicorn、LangGraph/LangChain、OpenAI、Milvus、MinIO、MongoDB、向量模型和数据处理组件。后端拆分为 Coordinator（控制节点）和可水平扩展的 HTTP Worker。

依赖安装：

```powershell
python -m pip install -r requirements.txt
```

真实信息采集目前直接使用已安装的 `requests`、标准库 XML/CSV/JSON 解析；不需要新增依赖。图片使用 Wikimedia API，视频需要配置 YouTube Data API key；内部数据可放入 `data/internal/`。后续如果需要网页渲染、OCR 或音视频转写，再单独安装浏览器、OCR 或 FFmpeg 工具。

豆包搜索接入已切换为官方 MCP Server。默认 stdio 模式会由平台通过 `uv run mcp-server-askecho-search-infinity` 自动拉起服务器；在 `.env` 配置 `ASK_ECHO_SEARCH_INFINITY_API_KEY`，或配置 `VOLCENGINE_ACCESS_KEY`/`VOLCENGINE_SECRET_KEY`。SSE 和 Streamable HTTP 可通过 `MCP_SEARCH_MODE`、`MCP_SEARCH_URL` 和 `MCP_SEARCH_TRANSPORT` 切换。旧的 `VOLCENGINE_API_KEY`/Responses API 不再作为搜索入口。

MCP 本地启动：

```powershell
cd <mcp-server>\server\mcp_server_askecho_search_infinity
uv run mcp-server-askecho-search-infinity
```

项目启动：

```powershell
uv run python app.py
```

代码按职责拆分为 `input/`（三类信息输入）、`processor/`（六类分析处理）、`web/`（接口）、`frontend/`（页面）、`config/`（配置）、`tool/`（Worker）、`utils/`（通用能力）和 `test/`（测试）。

## 启动

```powershell
python app.py
```

这会在本机启动 1 个 Coordinator 和 2 个 Worker。打开 http://127.0.0.1:9000 。首次启动会自动生成 `config/config.json`、`runtime/`、`outputs/`、`reports/` 和 `graphs/` 目录。

分开启动节点：

```powershell
$env:OPINION_WORKER_TOKEN = 'replace-with-a-long-random-secret'
python app.py api --host 0.0.0.0 --port 9000
python app.py worker --coordinator http://127.0.0.1:9000 --worker-id worker-1
python app.py worker --coordinator http://127.0.0.1:9000 --worker-id worker-2
```

Docker Compose：

```powershell
$env:OPINION_WORKER_TOKEN = 'replace-with-a-long-random-secret'
docker compose up --build --scale worker=3
```

主题检索现在默认异步执行：`POST /api/search` 返回 `task_id`，前端轮询 `GET /api/tasks/{task_id}`。FastAPI 是唯一 HTTP 入口：`uvicorn web.fastapi_app:app --host 0.0.0.0 --port 9000`（`python app.py api` 也启动同一服务）。

## 鉴权与角色权限

公开 API 默认启用 Bearer Token 鉴权。先在 `.env` 设置 `AUTH_SECRET`、管理员和其他角色密码，然后登录：

```powershell
$body = @{username='admin'; password='change-me-admin'} | ConvertTo-Json
Invoke-RestMethod http://127.0.0.1:9000/api/auth/login -Method Post -ContentType 'application/json' -Body $body
```

登录响应中的 `access_token` 通过 `Authorization: Bearer <token>` 发送。角色权限如下：

| 角色 | 权限 |
| --- | --- |
| `operator` 操作用户 | 发起主题分析、启停采集应用、查看任务、报告和图谱 |
| `report_viewer` 报告查看人 | 查看任务、报告、证据、论坛日志和图谱 |
| `admin` 系统管理员 | 包含上述权限，并可修改配置、整体启停、删除报告和回滚配置 |

配置、整体启停、报告删除等管理动作会写入 `runtime/audit.log`。Worker 内部接口仍使用独立的 `OPINION_WORKER_TOKEN`。本地临时调试可设置 `AUTH_ENABLED=false`，部署环境必须保持开启并更换默认密码。

浏览器访问平台时会先进入独立登录页 `/login`，登录成功后自动返回原访问地址。登录页提供“忘记密码”窗口；管理员需在服务端配置 `AUTH_PASSWORD_RESET_TOKEN`，重置请求才会生效。重置仅支持默认三个环境账号；使用 `AUTH_USERS_JSON` 的账号由管理员在用户目录中维护。

## BGE-M3 与 Milvus

`.env` 支持本地 BGE-M3：`BGE_M3_PATH`、`BGE_M3`、`BGE_DEVICE` 和 `BGE_FP16`。Milvus 连接优先读取 `MILVUS_URL`，也兼容 `MILVUS_URI` 或 `MILVUS_HOST`/`MILVUS_PORT`；服务不可达时保留规则分析，并标记向量阶段 `unavailable`。基础部署设置 `MILVUS_ENABLED=false`，不会加载模型；启用时需安装模型运行依赖并配置本机模型路径。

LLM LangGraph 由 `LLM_ENABLED=true` 和 `OPENAI_API_KEY` 显式启用；未配置时结果中的 `llm_status` 为 `unavailable`。多媒体处理位于 `processor/media_pipeline.py`，关键帧需要 FFmpeg，OCR/ASR 通过注入客户端或 OpenAI 兼容接口接入。

## 接口

已实现：`POST /api/auth/login`、`GET /api/auth/me`、`GET /api/status`、`GET/POST /api/start/{app_name}`、`GET/POST /api/stop/{app_name}`、`GET /api/output/{app_name}`、`GET /api/test_log/{app_name}`、`POST /api/search`、`GET /api/tasks/{task_id}`、`GET /api/workers`、`GET /api/events`、`GET/POST /api/forum/start`、`GET/POST /api/forum/stop`、`GET /api/forum/log`、`POST /api/forum/log/history`、`GET/POST /api/config`、`GET /api/system/status`、`POST /api/system/start`、`POST /api/system/shutdown`、`GET /api/graph/latest`、`GET /api/graph/{report_id}`、`POST /api/graph/query`、`GET /graph-viewer`。除健康检查、登录和 Worker 内部接口外，API 均需要用户 Bearer Token。

Worker 内部接口位于 `/internal/*`，必须使用 `Authorization: Bearer $OPINION_WORKER_TOKEN`，不应暴露给公网。

报告包含事件概述、时间线、传播渠道、主要观点、情绪倾向、风险判断、重点证据和结论摘要；图谱节点、关系均带来源引用。

## 可观测性

平台现在提供三类观测数据：

- `X-Trace-Id`：每次 HTTP 请求自动生成或透传，并写入任务负载，用于串联请求、任务、Worker 和分析阶段。
- `/metrics`：Prometheus 文本格式，包含请求数、请求耗时、队列任务数、Worker 数、任务成功/失败数、分析阶段耗时和重试数。
- `GET /api/observability`：管理员查看当前队列、Worker 和进程内指标快照。

结构化 JSONL 事件写入：

```text
runtime/observability.jsonl
```

事件包含 HTTP 请求、任务入队/成功/失败、Worker 执行和 LangGraph 分析阶段耗时。指标注册表是进程级的，Prometheus 应分别抓取 Coordinator；任务状态和业务结果仍以 SQLite、报告和图谱文件为准。

## 可量化性能基准

项目提供可重复运行的队列性能基准脚本，默认以 32 个提交线程和 64 个竞争 Worker 模拟 500 个任务。它使用临时数据目录和确定性分析产物，不访问外部搜索、LLM、Milvus 或 MongoDB，因此结果反映 Coordinator 的持久化队列能力。

```powershell
python benchmarks/performance_benchmark.py --tasks 500
```

可调节并发度：

```powershell
python benchmarks/performance_benchmark.py `
  --tasks 500 `
  --submit-workers 32 `
  --claim-workers 64 `
  --complete-workers 32
```

每次运行生成 `runtime/performance/performance_*.html`（浏览器可视化报告）、`.json`（完整机器可读结果）和 `.csv`（可导入 Excel 绘图）。报告分别统计提交、竞争领取、结果提交，并显示吞吐量、P50/P95/P99、成功率、唯一领取和最终队列状态。领取与结果提交在同一批 Worker 中并行发生，两者墙钟窗口不能相加；有效墙钟为提交窗口加 Worker 生命周期窗口。P50/P95/P99 分别表示 50%、95%、99% 请求在该延迟以内完成。

最近一次 500 任务实测（Windows 11、Python 3.14.3、32/64/32 并发）：提交、领取、完成均为 `500/500`，完成率 `100%`，唯一任务 ID `500`，唯一领取 ID `500`，重复领取 `0`，最终队列为 `succeeded=500, queued=0, running=0, failed=0`。提交吞吐 `103.504/s`，领取吞吐 `13.849/s`，结果提交吞吐 `13.849/s`；领取延迟 P50/P95/P99 为 `53.811/3535.877/13155.699 ms`，结果提交延迟 P50/P95/P99 为 `4006.552/4743.784/4790.584 ms`。有效墙钟 `40.934s`（提交窗口 `4.831s` + Worker 窗口 `36.103s`）。对应可视化文件为 `runtime/performance/performance_20261118_205544.html`。

该基准是队列与任务生命周期基准，不等同于 500 个真实联网舆情分析任务；真实分析还应单独压测采集器、向量检索和 LLM，并记录外部服务延迟、限流和失败率。

## 故障注入与容错验证

新增队列容量、持久化暂停、可终止分析子进程、执行截止时间、MCP 超时/熔断和管理员失败重放。控制台提供“故障控制”，失败任务提供“修复后重放”；详见 [失败可控机制](docs/FAILURE_CONTROL.md)。验证并生成可视报告：`python benchmarks/failure_controls.py`。

项目提供可重复的故障注入脚本，覆盖 Worker 执行中断、租约过期自动回收、重复完成任务、外部搜索超时、MongoDB 暂时不可用、Milvus 暂时不可用、Coordinator 重启和报告生成失败。注入只替换外部依赖或故障边界，队列、租约、幂等和持久化恢复使用真实实现。

```powershell
python benchmarks/fault_injection.py
```

脚本生成：

- `runtime/fault-injection/fault_injection_*.html`：可视化场景结果、通过率、单场景耗时和观测详情；
- `runtime/fault-injection/fault_injection_*.json`：完整结果；
- `runtime/fault-injection/fault_injection_*.csv`：便于汇总和绘图。

最近一次运行结果：8/8 场景符合预期，通过率 100%，总耗时 3016.399 ms。验证内容包括：Worker 中断后任务被第二个 Worker 接管并成功完成；过期租约重新入队且 token 轮换；重复完成返回 `duplicate=true`；搜索超时进入输入错误而不阻断流程；MongoDB 错误被记录；Milvus 降级为 `unavailable`；Coordinator 重启后从 SQLite 队列恢复；报告生成异常被明确抛出。最近报告：`runtime/fault-injection/fault_injection_20261118_210851.html`。

## 质量检查

GitHub Actions 工作流位于 `.github/workflows/quality.yml`，在 `main`、`dev` 分支的 push 和 pull request 上执行 Ruff、现有单元/集成测试和 Playwright Chromium 浏览器冒烟测试。CI 使用轻量的 `requirements-ci.txt`，不会下载 BGE 等本地模型依赖。

本机运行浏览器冒烟测试：

```powershell
python -m pip install -r requirements-ci.txt
python -m playwright install chromium
python test/e2e/test_login_flow.py
```

浏览器测试会在临时数据目录启动服务，验证未登录跳转、登录、报告 Markdown 新页面显示和退出登录。部署工作流 `.github/workflows/deployment.yml` 另检查三平台源码部署和 Linux Compose 持久化。工作流需推送到 GitHub 后，在 Actions 页面确认实际结果。
