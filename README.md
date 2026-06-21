# MAOS — Multi-Agent Orchestration Sandbox

基于 Temporal 的持久化多 Agent 编排沙盒。接收 JSON 控制流图，为每个任务启动 Temporal workflow，按依赖/控制边调度 Agent 节点并行执行，支持条件分支和有界循环。节点后端可选 Simulator、Multica CLI、Multica Native Job API 或 Hermes。

## 架构

```text
Browser (Web UI)
  │  http://127.0.0.1:8765
  ▼
Sandbox API + Web UI
  │  starts / connects
  ▼
Temporal Server + Worker (embedded or external)
  │
  ├──▶ Simulator API          (模拟 Agent，测试用)
  ├──▶ Agent Service facade    (Multica CLI / Hermes 适配层)
  │       ├── Multica CLI
  │       └── Hermes runtime
  └──▶ Multica Native Job API  (直连 HTTP，backend=multica_job)
```

## 快速开始

### 1. 安装依赖

```bash
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt     # Windows
# .venv/bin/pip install -r requirements.txt         # Linux/macOS
```

要求 Python 3.11+。

### 2. 启动 Sandbox（内嵌 Temporal + Simulator）

```bash
.\.venv\Scripts\python sandbox_service.py
```

启动后的服务地址：

| 服务 | 地址 |
|---|---|
| Sandbox API + Web UI | http://127.0.0.1:8765 |
| Simulator API | http://127.0.0.1:8767 |
| Temporal gRPC | 127.0.0.1:7233 |
| Temporal UI | http://127.0.0.1:8233 |

Temporal 默认使用内嵌 dev server，数据持久化到 `temporal-data/temporal.db`。

### 3. 提交任务图

另开一个终端：

```bash
.\.venv\Scripts\python run_dag.py examples/order_processing.json
.\.venv\Scripts\python run_dag.py examples/content_pipeline.json
```

或直接在浏览器打开 http://127.0.0.1:8765 使用 Web UI 选择 JSON 文件批量提交。

---

## 连接 Multica 后端

系统提供三种 Agent 后端，可在任务图节点中按 `agent.backend` 选择：

| `agent.backend` | 说明 | 连接方式 |
|---|---|---|
| `simulator` | 模拟 Agent（默认） | 内嵌 Simulator，无需配置 |
| `multica` | Multica CLI | 通过 Agent Service facade → Multica CLI 子进程 |
| `multica_job` | Multica Native Job API | 直连 HTTP API，使用 Token 认证 |
| `hermes` | Hermes 本地运行时 | 直接调用 Hermes 可执行文件 |

### 方式一：Multica CLI（通过 Agent Service facade）

Agent Service facade 是一个独立的 FastAPI 服务，把 Sandbox 请求转成 Multica CLI 调用。

**启动 Agent Service：**

```bash
.\.venv\Scripts\python -m uvicorn services.agent_service.main:app --host 127.0.0.1 --port 8091
```

**配置 `.env`（放在项目根目录）：**

```env
# Multica CLI 路径与认证
MULTICA_BIN=C:\Users\<user>\AppData\Local\Programs\@multicadesktop\resources\app.asar.unpacked\resources\bin\multica.exe
MULTICA_PROFILE=desktop-api.multica.ai
MULTICA_WORKSPACE_ID=<your-workspace-id>

# Agent Service 运行参数
AGENT_SERVICE_POLL_SECONDS=2
AGENT_SERVICE_COMMAND_TIMEOUT_SECONDS=60
AGENT_SERVICE_HERMES_TIMEOUT_SECONDS=90
```

**任务图节点配置示例：**

```json
{
  "id": "architecture_review",
  "agent": {
    "backend": "multica",
    "agent_key": "architect",
    "execution_mode": "multica",
    "runtime_profile": "codex",
    "context_policy": "provided_context_only",
    "poll_seconds": 30,
    "prompt": "基于上游结果完成架构评审。"
  },
  "timeout_seconds": 7200
}
```

Sandbox 通过 `AGENT_SERVICE_API_BASE`（默认 `http://127.0.0.1:8091`）连接 Agent Service。

### 方式二：Multica Native Job API（直连）

跳过 Agent Service facade，直接通过 HTTP 调用 Multica Job API。

**配置环境变量：**

```env
MULTICA_JOB_API_BASE=http://localhost:8080
MULTICA_JOB_TOKEN=<your-api-token>
MULTICA_JOB_WORKSPACE_ID=<your-workspace-id>
# 或使用 slug：
# MULTICA_JOB_WORKSPACE_SLUG=<your-workspace-slug>
MULTICA_JOB_HTTP_TIMEOUT_SECONDS=75
```

**任务图节点配置示例：**

```json
{
  "id": "code_review",
  "agent": {
    "backend": "multica_job",
    "agent_key": "code_reviewer",
    "prompt": "Review the code changes and provide feedback."
  },
  "timeout_seconds": 3600
}
```

### 方式三：Hermes 本地运行时

直接调用 Hermes 可执行文件，跳过 Multica 任务/评论流程。

**配置 `.env`：**

```env
HERMES_BIN=/path/to/hermes
HERMES_WORKDIR=/path/to/project
HERMES_GIT_BASH_PATH=/path/to/git/bin/bash.exe    # Windows 需要
```

**任务图节点配置示例：**

```json
{
  "id": "fast_review",
  "agent": {
    "backend": "hermes",
    "agent_key": "fast_reviewer",
    "runtime_profile": "hermes_oneshot",
    "prompt": "Use only the A2A payload and return the final result."
  }
}
```

---

## 环境变量完整参考

### 服务连接

| 变量 | 默认值 | 说明 |
|---|---|---|
| `AGENT_SERVICE_API_BASE` | `http://127.0.0.1:8091` | Agent Service facade 地址 |
| `SIMULATOR_API_BASE` | `http://127.0.0.1:8767` | Simulator API 地址（启动时自动设置） |
| `SANDBOX_API_BASE` | `http://127.0.0.1:8765` | Sandbox API 地址（启动时自动设置） |

### Multica CLI

| 变量 | 默认值 | 说明 |
|---|---|---|
| `MULTICA_BIN` | — | Multica CLI 可执行文件路径 |
| `MULTICA_PROFILE` | `desktop-api.multica.ai` | Multica daemon profile |
| `MULTICA_WORKSPACE_ID` | — | Multica workspace ID |

### Multica Native Job API

| 变量 | 默认值 | 说明 |
|---|---|---|
| `MULTICA_JOB_API_BASE` | `http://localhost:8080` | Job API 地址 |
| `MULTICA_JOB_TOKEN` | `""` | 认证 Token |
| `MULTICA_JOB_WORKSPACE_ID` | `""` | Workspace ID |
| `MULTICA_JOB_WORKSPACE_SLUG` | `""` | Workspace Slug（与 ID 二选一） |
| `MULTICA_JOB_HTTP_TIMEOUT_SECONDS` | `75` | HTTP 超时（秒） |

### Hermes

| 变量 | 默认值 | 说明 |
|---|---|---|
| `HERMES_BIN` | — | Hermes 可执行文件路径 |
| `HERMES_WORKDIR` | 项目根目录 | Hermes 工作目录 |
| `HERMES_GIT_BASH_PATH` | — | Git Bash 路径（Windows） |
| `HERMES_PROVIDER_TIMEOUT_SECONDS` | `300` | 单节点执行超时（秒） |
| `HERMES_PROVIDER_MAX_WORKERS` | `4` | Hermes 线程池大小 |
| `HERMES_PROVIDER_MODEL` | — | 默认模型（节点可覆盖） |
| `HERMES_PROVIDER_PROVIDER` | — | 默认 LLM provider（节点可覆盖） |
| `HERMES_PROVIDER_TOOLSETS` | `search` | 默认工具集，逗号分隔（节点可覆盖） |

### Agent Service 运行参数

| 变量 | 默认值 | 说明 |
|---|---|---|
| `AGENT_SERVICE_POLL_SECONDS` | `30` | 默认轮询间隔（秒） |
| `AGENT_SERVICE_HTTP_TIMEOUT_SECONDS` | `75` | HTTP 超时（秒） |
| `AGENT_SERVICE_COMMAND_TIMEOUT_SECONDS` | `60` | Multica CLI 子进程超时（秒） |
| `AGENT_SERVICE_HERMES_TIMEOUT_SECONDS` | `90` | Hermes 子进程超时（秒） |
| `AGENT_SERVICE_RESULT_RECENT_COMMENTS` | `3` | 节点完成时读取最近评论数 |
| `AGENT_SERVICE_RESULT_TEXT_LIMIT` | `1200` | 评论文本截断长度 |
| `AGENT_SERVICE_FETCH_RUN_MESSAGES` | `false` | 是否拉取 run messages |

### 后端策略覆盖

| 变量 | 默认值 | 说明 |
|---|---|---|
| `DEFAULT_AGENT_BACKEND` | `simulator` | 覆盖所有节点的默认后端 |
| `DEFAULT_MULTICA_CONTEXT_POLICY` | `provided_context_only` | Multica 默认上下文策略 |
| `DEFAULT_MULTICA_RUNTIME_PROFILE` | `maos_compact_agent` | Multica 默认运行时 profile |
| `DEFAULT_HERMES_CONTEXT_POLICY` | `provided_context_only` | Hermes 默认上下文策略 |
| `DEFAULT_HERMES_RUNTIME_PROFILE` | `hermes_oneshot` | Hermes 默认运行时 profile |

### 数据存储

| 变量 | 默认值 | 说明 |
|---|---|---|
| `A2A_INVOCATION_REGISTRY_FILE` | `temporal-data/a2a-invocations.json` | A2A 幂等注册表路径 |

---

## Sandbox 命令行参数

```bash
python sandbox_service.py [OPTIONS]
```

| 参数 | 默认值 | 说明 |
|---|---|---|
| `--host` | `127.0.0.1` | Sandbox 绑定地址 |
| `--port` | `8765` | Sandbox 绑定端口 |
| `--simulator-host` | `127.0.0.1` | Simulator 绑定地址 |
| `--simulator-port` | `8767` | Simulator 绑定端口 |
| `--temporal-address` | — | 外部 Temporal 地址（设置后不启动内嵌 dev server） |
| `--temporal-namespace` | `default` | Temporal namespace |
| `--temporal-host` | `127.0.0.1` | 内嵌 Temporal 绑定地址 |
| `--temporal-port` | `7233` | 内嵌 Temporal gRPC 端口 |
| `--temporal-ui-port` | `8233` | 内嵌 Temporal UI 端口 |
| `--temporal-db-file` | `temporal-data/temporal.db` | 内嵌 Temporal SQLite 数据库 |
| `--no-temporal-ui` | `false` | 禁用内嵌 Temporal UI |

### 连接外部 Temporal Server

不启动内嵌 dev server，连接已有的 Temporal：

```bash
python sandbox_service.py --temporal-address 127.0.0.1:7233
```

---

## 部署示例

### 最小部署（仅 Simulator）

不需要 Multica 或 Hermes，所有节点使用 simulator 后端：

```bash
python sandbox_service.py
```

### 完整部署（Sandbox + Agent Service + Multica）

终端 1 — Agent Service：

```bash
# 先配好 .env 中的 MULTICA_BIN、MULTICA_PROFILE、MULTICA_WORKSPACE_ID
python -m uvicorn services.agent_service.main:app --host 127.0.0.1 --port 8091
```

终端 2 — Sandbox：

```bash
python sandbox_service.py --host 127.0.0.1 --port 8765
```

### 自动化部署脚本

**Windows：**

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\deploy_windows.ps1
# 自定义路径：
.\scripts\deploy_windows.ps1 -MulticaBin "..." -MulticaWorkspaceId "..." -HermesBin "..."
# 跳过 Agent Service：
.\scripts\deploy_windows.ps1 -SkipAgentService
```

**Linux/macOS：**

```bash
bash scripts/deploy_unix.sh
# 跳过 Agent Service：
SKIP_AGENT_SERVICE=1 bash scripts/deploy_unix.sh
```

---

## 健康检查

| 端点 | 说明 |
|---|---|
| `GET http://127.0.0.1:8765/api/health` | Sandbox 健康状态 |
| `GET http://127.0.0.1:8091/health` | Agent Service（含 Multica daemon 状态） |
| `http://127.0.0.1:8233` | Temporal UI |

---

## Sandbox API

```http
POST /api/tasks              # 创建任务图（批量）
GET  /api/tasks              # 查询所有任务
GET  /api/tasks/{task_id}    # 查询单个任务
POST /api/agent-callbacks    # Simulator 回调（内部使用）
GET  /api/examples           # 列出内置示例
GET  /api/health             # 健康检查
```

### 创建任务

```http
POST /api/tasks
Content-Type: application/json

{
  "graphs": [
    { "id": "graph-id", "name": "My Graph", "input": {}, "nodes": [] }
  ]
}
```

---

## 任务图 JSON 格式

详见 [`docs/task_graph_json_format.md`](docs/task_graph_json_format.md)。

顶层字段：

```json
{
  "id": "graph-id",
  "name": "Graph Name",
  "graph_type": "control_flow",
  "input": {},
  "start": "first_node",
  "nodes": [],
  "edges": []
}
```

节点中 `agent.backend` 决定执行后端：`simulator`（默认）、`multica`、`multica_job`、`hermes`。

内置示例在 `examples/` 目录下，包括 `order_processing.json`、`content_pipeline.json`、`mixed_multica_simulator.json` 等。

---

## 项目结构

| 目录/文件 | 说明 |
|---|---|
| `maos_runtime/` | Temporal workflow、A2A runtime、provider registry、task store |
| `web/` | Sandbox HTTP handlers、Web UI |
| `simulator/` | Simulator 微服务 |
| `services/sandbox_service.py` | 主入口，组装 Web API + Temporal + Simulator |
| `services/agent_service/` | Multica Agent Service facade |
| `scripts/` | CLI 工具（`run_dag.py`、`visualize_execution.py`） |
| `examples/` | 内置任务图 JSON 示例 |
| `docs/` | API 文档、部署指南、集成说明 |
| `.env.example` | 环境变量模板 |
